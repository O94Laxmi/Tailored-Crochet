let cart = JSON.parse(localStorage.getItem("tailoredCrochetCart"))||[];
function saveCart(){
    localStorage.setItem("tailoredCrochetCart",JSON.stringify(cart));
}

// ADD PRODUCT TO CART

function addToCart(name, price) {

let existingProduct = cart.find(item => item.name === name);

if (existingProduct) {

    existingProduct.quantity++;

} else {

    cart.push({
        name: name,
        price: price,
        quantity: 1
    });

}
saveCart();
updateCart();

alert(name + " added to your cart!");

}

// UPDATE CART DISPLAY

function updateCart() {

let cartItems = document.getElementById("cartItems");

let cartCount = document.getElementById("cart-count");

let cartTotal = document.getElementById("cartTotal");

let totalQuantity = 0;

let totalPrice = 0;

cartItems.innerHTML = "";

if (cart.length === 0) {

    cartItems.innerHTML = "<p>Your cart is currently empty!</p>";

}

cart.forEach(function(item, index) {

    totalQuantity += item.quantity;

    totalPrice += item.price * item.quantity;

    cartItems.innerHTML += `

        <div class="cart-item">

            <div>
                <h3>${item.name}</h3>
                <p>Price: ₹${item.price}</p>
            </div>

            <div class="quantity-controls">

                <button onclick="changeQuantity(${index}, -1)">−</button>

                <span>${item.quantity}</span>

                <button onclick="changeQuantity(${index}, 1)">+</button>

            </div>

            <button class="remove-btn"
            onclick="removeItem(${index})">

                Remove

            </button>

        </div>

    `;

});

cartCount.innerText = totalQuantity;

cartTotal.innerText = totalPrice;

}

// CHANGE PRODUCT QUANTITY

function changeQuantity(index, change) {

cart[index].quantity += change;

if (cart[index].quantity <= 0) {

    cart.splice(index, 1);

}
saveCart();
updateCart();

}

// REMOVE PRODUCT

function removeItem(index) {

cart.splice(index, 1);
saveCart();
updateCart();

}

// CLEAR CART

function clearCart() {

cart = [];
saveCart();
updateCart();

}

// SHOW CART

function showCart() {

document.getElementById("shoppingCart").scrollIntoView({
    behavior: "smooth"
});

}

// CHECKOUT

function checkout() {

if (cart.length === 0) {

    alert("Please add products to your cart first!");

    return;

}
fetch("/checkout",{
    method: "POST",
    headers: {
        "Content-Type":
"application/json"
    },
    body:
    JSON.stringify({ cart: cart})
})
.then(response=>
    response.json())
    .then(data=>{
        if(data.login_required){
            alert("Please log in before placing an order.");
            window.location.href="/login";
            return;
        }
        if(data.success){
            alert(data.message);
            clearCart();
        }else{
            alert(data.message
                ||"Something went wrong.");
        }
    })
    .catch(error=>{
        console.error("Checkout error:",error);
        alert("Unable to process your order. Please try again.");
    });


}

// PRODUCT SEARCH

function searchProducts(scrollToResult = false) {

    let input = document.getElementById("searchInput").value.toLowerCase().trim();

    let products = document.querySelectorAll(".product-card");

    let found = 0;
    let firstMatch = null;

    products.forEach(function(product) {

        let name = product.dataset.name.toLowerCase();

        if (name.includes(input)) {

            product.style.display = "block";
            found++;

            if (!firstMatch) {
                firstMatch = product;
            }

        } else {

            product.style.display = "none";

        }
    });

    document.getElementById("noResults").style.display =
        found === 0 ? "block" : "none";

    if (scrollToResult && firstMatch) {
        firstMatch.scrollIntoView({
            behavior: "smooth",
            block: "center"
        });
    }
    else if(scrollToResult && found === 0){
        document.getElementById("noResults").scrollIntoView({
            behavior: "smooth",
            block: "center"
        });
    }
}
// GENERAL MESSAGE

function showMessage(message) {

alert(message);

}

// INITIALIZE CART

updateCart();
// CUSTOM ORDER FORM


   


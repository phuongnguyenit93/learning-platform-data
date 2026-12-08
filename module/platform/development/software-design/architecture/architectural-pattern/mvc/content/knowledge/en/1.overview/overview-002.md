# Problems When UI, Input Handling, and Business Logic Are Mixed

Imagine a web page that lets customers place an order. When the user clicks the **Place Order** button, the application must read form data, validate the data, determine the product and remaining sellable quantity, calculate the price, save the order, and return a result page. This is a simple business flow, yet it involves several different kinds of work.

If a single function or class reads the HTTP request, processes ordering rules, queries the database, and builds HTML to return to the browser, those responsibilities become tightly coupled. At first, writing it this way may seem fast because everything sits in one place. As the application grows with more forms, rules, and screens, each small change can affect many unrelated parts.

The **Model–View–Controller (MVC)** pattern helps organize an application by separating its state and business logic from presentation and interaction handling. To understand why this organization is useful, we first need to recognize the problems that arise when responsibilities are mixed together.

## 1. A Single Web Request Contains Multiple Types of Responsibilities

A request typically passes through multiple tasks. They are related within the same processing flow, but their purposes differ.

| Responsibility | Question to Answer | Example in Order Placement |
|---|---|---|
| UI and presentation | How do users see and interact with the information? | Displaying the form, error messages, total price, and confirmation page |
| Input handling | What data does the request carry and is it properly formatted? | Reading `productId`, `quantity`, `couponCode`; parsing quantity as an integer |
| Business logic | What conditions must hold for the operation to be allowed? | Quantity must be greater than 0, product in stock, coupon code still valid |
| Persistence | Where is data read and written, and in which transaction? | Reading product, creating order, updating inventory |
| Request and response coordination | What page, data, or redirect should the application respond with? | Returning the form with errors or redirecting to the order detail page |

A request flow needs to coordinate these responsibilities. Problems start when a single component has to do all the work itself, blurring the boundaries between input data, business rules, persistence, and presentation.

## 2. Example: One Servlet Doing Everything

The illustrative code below simulates a Servlet handling order creation. This is an example of an organization prone to problems, not an architectural pattern to adopt.

~~~java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response
) throws IOException {
    // 1. Read and convert data from the form.
    String productId = request.getParameter("productId");
    String quantityText = request.getParameter("quantity");
    String couponCode = request.getParameter("couponCode");

    int quantity;
    try {
        quantity = Integer.parseInt(quantityText);
        if (quantity <= 0) {
            response.sendError(400, "Invalid quantity");
            return;
        }
    } catch (NumberFormatException ex) {
        response.sendError(400, "Quantity must be an integer");
        return;
    }

    // 2. Access data and apply business rules.
    try (Connection connection = dataSource.getConnection()) {
        Product product = loadProduct(connection, productId);
        if (product == null || product.getStock() < quantity) {
            response.sendError(400, "Product unavailable");
            return;
        }

        BigDecimal total = product.getPrice()
                .multiply(BigDecimal.valueOf(quantity));

        if ("SAVE10".equals(couponCode)) {
            total = total.multiply(new BigDecimal("0.90"));
        }

        // 3. Persist data.
        saveOrder(connection, productId, quantity, total);

        // 4. Generate UI content and send response.
        response.setContentType("text/html;charset=UTF-8");
        response.getWriter().write(
                "<html><body><h1>Order placed successfully</h1>"
                + "<p>Total: " + total + "</p></body></html>"
        );
    } catch (SQLException ex) {
        response.sendError(500, "Unable to create order");
    }
}
~~~

Within the same method, there are at least four groups of responsibilities:

- Reading HTTP parameters and converting data types.
- Checking ordering conditions and calculating the price.
- Opening connections, querying, and writing data.
- Deciding the status code, generating HTML, and sending the result.

The code can run in a small scenario, but the Servlet knows too many details. It knows form parameter names, how orders are saved, discount rules, HTML structure, and how to report HTTP errors. A change in any of these parts can force editing this same class.

For example, if the application needs to add a mobile interface or an API for placing orders, the pricing and stock-checking rules remain the same. However, if those rules live inside the Servlet and are tied to an HTML response, the new API flow may have to duplicate them or call back into a component originally designed for browsers.

## 3. Consequences of Mixing Responsibilities

### 3.1. UI Changes Can Impact Business Logic

Suppose the development team wants to replace the HTML page with a new UI template. If the HTML-generating code is mixed with the pricing and order-saving code, editing the UI can inadvertently alter the business flow. Conversely, when a discount rule changes, the person making the edit may have to work inside a class primarily serving HTTP and HTML.

This is a sign of **tight coupling**: a single component has too many reasons to change and depends on many details belonging to different parts.

### 3.2. Business Logic Gets Duplicated Across Entry Points

An application may create orders from a web page, mobile app, partner API, or background job. If each entry point independently checks inventory and calculates discounts, the rule versions easily drift apart.

For instance, the web page might reject quantities exceeding stock while the API forgets to check. One channel might apply an expired coupon code because the rule has not been updated there. Bugs do not necessarily stem from complex algorithms; they often stem from placing an important rule in multiple locations.

### 3.3. Testing Becomes Harder and More Costly

To test the rule "cannot order a quantity greater than stock", the test author may have to construct an HTTP request, spin up a Servlet, configure a database connection, and inspect the response body. Such a test involves far more factors than the business condition being verified.

If the rule is placed in a separate business component, it can be tested using input data and expected results. HTTP tests are still needed, but they focus only on ensuring requests are received and responses are constructed properly.

### 3.4. Error Handling Becomes Inconsistent

A large method often handles errors in multiple ways: formatting errors return status 400, business errors return an HTML string, and database errors return status 500. As error branches grow, it becomes very easy for the same error to be displayed differently across screens.

In addition, technical errors such as losing a database connection can get mixed with user errors such as entering an invalid quantity. These two error types require different handling: input errors need to guide the user to fix the form; technical errors need to be logged and return a safe message.

### 3.5. Security Boundaries Become Hard to Control

Data from the browser must always be treated as untrusted. If the same piece of code receives data, queries the database, and builds HTML, developers easily miss a protection step:

- Concatenating input data directly into SQL queries can create SQL injection vulnerabilities. Parameterized queries help reduce this risk.
- Inserting user data into HTML without proper escaping can create cross-site scripting (XSS) vulnerabilities.
- Trusting prices, roles, statuses, or user IDs submitted by the browser can allow users to tamper with data to bypass rules.
- Merely hiding a button in the UI does not replace server-side authorization checks.

When responsibilities are clearly defined, the development team can easily identify where to validate data, where to enforce business permissions, and where to encode output. Separating layers does not automatically make an application secure; security measures must still be implemented at the right boundaries.

### 3.6. Transactions and State Become Hard to Manage

Placing an order may involve multiple related operations: checking stock, reserving items, saving the order, and recording payment. If operations are scattered inside request-handling code, it is hard to see what constitutes a single unit of work that must execute consistently.

For example, saving the order without updating inventory can produce an invalid state. The business layer or use case needs to define appropriate transaction boundaries so that related operations are handled consistently.

## 4. How Does MVC Divide Responsibilities?

MVC organizes an application around three main roles. Their names describe responsibilities, without requiring each role to be implemented by exactly one class.

| Component | Primary Responsibility | Example in Order Placement |
|---|---|---|
| **Model** | Represents application state and rules; executes or supports business operations | Product, order, inventory rules, order-creation service, persistence component |
| **View** | Presents data to the user and provides ways to interact | Order form, confirmation page, error messages |
| **Controller** | Receives interactions, converts request data into suitable inputs, calls business logic, and selects the response | Receives `POST /orders`, calls order creation, returns form with errors or redirects |

### Model: Application Data and Rules

The Model does not just mean a class holding attributes or a database record. In MVC architecture, the Model represents the state and business behavior that the application must protect.

For the order placement feature, the Model may include:

- A `Product` object representing the product and stock-related conditions.
- An `Order` object representing the order and its status.
- A service or use case that creates the order, calculates the price, and applies discount policies.
- A repository component supporting reading and persisting state.

The Model should hold important rules so that all access channels enforce them consistently. For example, whether a request comes from a web page or an API, the order quantity must still satisfy the application's rules.

### View: Focusing on Presentation

The View receives data to display and turns it into a user interface. The View can show product names, totals, field-level errors, and instructions to help the user correct the form.

The View should not decide on its own whether an order is allowed to be created, nor should it query the database itself to look up prices. Those decisions belong to the Model or business components used by the Model. The View must also escape data when inserting dynamic content into HTML.

### Controller: Coordinating Interactions

The Controller is the entry point for user requests or events. The Controller reads request data, coordinates conversion and format validation, calls business functionality, and then decides on the appropriate response.

The Controller should maintain a coordinating role. If the Controller computes prices itself, applies discount policies, updates stock, and builds SQL queries, it is absorbing the responsibilities of the Model and the persistence layer.

> In some web frameworks, the word `Model` is also used for an object holding attributes passed from the Controller to the View. This view data-transfer object is not synonymous with the entire business Model of the MVC architecture. You must distinguish the two usages of the term by context.

## 5. Request Flow When Responsibilities Are Clearly Separated

For the order form, the processing flow can proceed as follows:

1. The browser sends `GET /orders/new`. The Controller selects a View to display the form.
2. The user enters the product code, quantity, and coupon code, then submits `POST /orders`.
3. The Controller receives the request and binds the data into an input object with a clear structure.
4. The application checks formatting and basic input constraints, such as quantity being a positive integer.
5. The Controller calls the order creation function in the Model.
6. The Model checks business rules, performs necessary operations, and saves the state.
7. The Controller receives the result. If there are input errors or recoverable business errors, the Controller returns the errors to the View; if successful, the Controller redirects to the order detail page.
8. The View presents the result to the user.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant C as Controller
    participant M as Model / Business Logic
    participant DB as Data Store
    participant V as View

    User->>Browser: Submit order form
    Browser->>C: POST /orders
    C->>C: Read and validate input format
    C->>M: createOrder(command)
    M->>DB: Read product and save order
    DB-->>M: Data and save result
    M-->>C: Business result
    C->>V: Select data for response page
    V-->>Browser: HTML
    Browser-->>User: Display result
~~~

The diagram depicts a successful flow at a high level. In practice, when input validation or business logic fails, the Controller may return the form along with error messages. When order creation succeeds, web applications often use the **Post/Redirect/Get** pattern: responding to POST with a redirect, after which the browser sends a GET to load the result page. This prevents reloading the result page from accidentally resubmitting the POST form.

## 6. Outline of Separation in Java

The order creation feature can be organized into components with clear contracts. The following example uses syntax close to Spring MVC to illustrate roles; class and method names may vary by framework.

### Form Data Input Object

Browser data should not be bound directly to business objects or persistence objects by default. A dedicated input class clearly defines which fields a request is allowed to submit.

~~~java
public class CreateOrderForm {
    @NotBlank
    private String productId;

    @NotNull
    @Positive
    private Integer quantity;

    private String couponCode;

    // Getters and setters
}
~~~

This object is the form's data contract. Constraints such as required fields, data types, or positive quantity can be checked during binding and validation. When passing to business logic, the application can map it to an appropriate command.

### Controller Receiving and Coordinating

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateOrderForm form,
            BindingResult errors
    ) {
        if (errors.hasErrors()) {
            return "orders/new";
        }

        try {
            CreateOrderCommand command = new CreateOrderCommand(
                    form.getProductId(),
                    form.getQuantity(),
                    form.getCouponCode()
            );
            OrderReceipt receipt = orderService.create(command);
            return "redirect:/orders/" + receipt.id();
        } catch (OrderRuleViolation ex) {
            errors.reject(ex.getCode(), ex.getMessage());
            return "orders/new";
        }
    }
}
~~~

The Controller performs tasks belonging to the web boundary: receiving the form, checking binding errors, converting data into a command, calling the business service, and choosing the View name or redirect URL. The Controller does not calculate the total price or update stock itself.

In a real application, the `BindingResult` object must be placed immediately after the validated parameter per framework conventions. Mapping business errors to form-wide errors or field-level errors also needs to be designed consistently so the View can display them in the right place.

### Model Executing Business Rules

~~~java
public class OrderService {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final PricingPolicy pricingPolicy;

    public OrderReceipt create(CreateOrderCommand command) {
        Product product = products.getRequired(command.productId());

        if (!product.canSupply(command.quantity())) {
            throw new OrderRuleViolation("out_of_stock");
        }

        Money total = pricingPolicy.calculate(
                product,
                command.quantity(),
                command.couponCode()
        );

        Order order = Order.create(product, command.quantity(), total);
        orders.save(order);

        return new OrderReceipt(order.getId());
    }
}
~~~

This is an outline to show responsibility boundaries. In an application that updates stock or performs multiple related writes, the service needs to coordinate appropriate transactions; for instance, reserving stock and saving the order must be designed to avoid leaving partial states. Repositories and pricing policies also need clear contracts.

### View Presenting Data and Errors

The View can render an HTML form matching the input contract:

~~~html
<form method="post" action="/orders">
    <label for="productId">Product ID</label>
    <input id="productId" name="productId" type="text">

    <label for="quantity">Quantity</label>
    <input id="quantity" name="quantity" type="number" min="1">

    <label for="couponCode">Coupon code</label>
    <input id="couponCode" name="couponCode" type="text">

    <button type="submit">Place Order</button>
</form>
~~~

When using a framework with CSRF protection, the form must submit the token as configured by the application. The View also needs to re-display valid entered values and appropriate error messages while escaping dynamic data in the HTML context.

## 7. Distinguishing Input Validation and Business Rules

A common mistake when applying MVC is putting all data checks in the Controller. Not every rule is form validation.

| Check Type | Examples | Appropriate Location |
|---|---|---|
| Request format and structure | Missing `productId`, `quantity` cannot be parsed as a number, string exceeds allowed length | Binding, DTO/form, and validation at the request boundary |
| Business rules | Discontinued product, insufficient stock, expired coupon, customer ineligible to purchase | Model, domain, or business service |
| Access permissions | Is the user allowed to view this order or perform this action? | Application authentication and authorization mechanisms; server-side resource permission checks |
| Safety in presentation and storage | Is data escaped on HTML output and passed safely into SQL? | View and data access layer, along with related security controls |

For example, `quantity` not being an integer is a request format error. However, quantity exceeding stock is a business rule because it depends on the product's current state. The stock rule must be enforced on the Model side even if the Controller has already validated the form data.

Similarly, a form might not display a `price` field, yet that does not mean the server can trust a price sent by the browser. The price must be determined from trusted data sources and business policies on the server side.

## 8. Testing Is Also Divided by Responsibility

When boundaries between components are clear, each type of test can focus on a specific question:

- **Testing the Model or business service:** For a product with stock of 2, an order for 3 items must be rejected. Tests focus on business rules and outcomes.
- **Testing the Controller:** When submitting an invalid quantity, the application returns the form with appropriate errors. When data is valid, the Controller calls the business function and redirects properly.
- **Integration testing:** When an order is created successfully, the order data and related changes are persisted consistently.
- **Testing the View:** The form has the right field names, displays understandable errors, and renders dynamic data safely.

Not every application needs the same number of classes or the same test suite. The goal is to test each responsibility where it resides, making bugs easier to isolate.

## 9. Separating Responsibilities Without Mechanical Layering

MVC does not require creating many classes just to have all three words Model, View, and Controller. A small feature can use fewer components as long as responsibility boundaries remain clear.

Some signs that a Controller is doing too much:

- The Controller contains pricing formulas, discount policies, or state transition rules.
- The Controller directly orchestrates multiple database queries and updates.
- The Controller builds large HTML strings or decides UI layout details.
- Multiple Controllers duplicate the same business rule.
- Testing a business rule requires setting up a full request, response, and UI.

When you see these signs, identify which part is an application rule, which part is HTTP detail, and which part is presentation, then move each responsibility to the appropriate component. There is no need to split a simple method into multiple classes if doing so does not make boundaries clearer.

## 10. Problem Identification Checklist

When reviewing a web feature, you can ask:

1. If HTML were replaced with JSON, would the business rules have to be rewritten?
2. If a business rule changes, would multiple Controllers or pages have to be edited?
3. Can core rules be tested without creating an HTTP request and rendering a UI?
4. Is data from the browser validated and converted into a clear input contract?
5. Are prices, permissions, and critical states determined on the server side?
6. Are input errors, business errors, and technical errors handled appropriately?
7. Does the View focus on presentation, the Controller focus on coordination, and the Model hold application rules?

If many answers show that parts depend directly on one another, that is a sign to revisit the MVC organization.

## Conclusion

When UI, input handling, and business logic are mixed together, applications easily develop tight coupling, duplicated rules, hard-to-test code, and poorly controlled error handling and security. MVC clarifies three roles: the Model holds application state and rules, the View presents information, and the Controller receives interactions and coordinates the request flow. These boundaries allow each part to change and be tested within a clearer scope, while keeping business rules consistent across different ways of accessing the application.

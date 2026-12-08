# What is MVC (Model–View–Controller)

## 1. Concept

**MVC (Model–View–Controller)** is an architectural pattern used to divide an application into three parts with distinct responsibilities:

- **Model** manages state, business domain data, and business rules.
- **View** presents data to the user, typically as HTML, a user interface, or a response format.
- **Controller** receives interactions or HTTP requests, coordinates processing, and decides on the appropriate response.

The goal of MVC is to reduce dependencies between business logic, the user interface, and how users interact with the application. When these three responsibilities are clearly separated, each part can be developed, modified, and tested with fewer cascading impacts.

For example, in a product listing feature, the Controller receives a `GET /products` request, asks the Model to provide the data, and passes that data to the View to render an HTML page. The View does not query the database itself; the Model does not need to know what colors or layout are used to present the HTML page.

MVC is a **responsibility organization pattern**, not a specific library or framework. Spring MVC, ASP.NET MVC, and many other web frameworks provide mechanisms to implement the ideas of this pattern.

## 2. The Three Components of MVC

### 2.1. Model — Data and Business Logic

The Model represents the information and rules that the application needs to manage. Depending on how the system is organized, this part may include:

- Business domain objects, such as `Product`, `Order`, `Customer`.
- State and valid transitions on that state.
- Business rules, such as a product price must be greater than or equal to zero, or an order can only be canceled if it has not been shipped.
- Data access and persistence mechanisms, typically via a repository or equivalent layer.

The Model focuses on what data means to the business. For example, `Order` can provide a `cancel()` behavior and enforce the rule that prevents canceling a shipped order. This rule must be guaranteed whether the request comes from a web page, an API, or a background job.

The Model should not depend on presentation details such as template names, HTML structure, colors, or UI components. Consequently, the same business logic can be used by many different types of interfaces.

In some frameworks, the term *Model* is also used for an object carrying data passed to the View. That meaning is narrower than the Model concept at the architectural level. It is necessary to consider the context and conventions of the framework to avoid confusing a data-transfer object with the entire business domain model.

### 2.2. View — Presentation Layer

The View is responsible for turning prepared data into content that a user or client can consume. In web applications, the View is usually a template that generates HTML. In other types of applications, the View may be a screen, a page, or a UI component.

For example, a product list View receives a dataset and renders the name, price, and a link to view details. The View can decide how to format the price or display an empty-list message, but it should not perform pricing rules or query the database itself.

A well-behaved View typically:

- Uses only the data needed for presentation.
- Separates UI structure from business rules.
- Encodes output data in the proper context to prevent injecting malicious code into HTML.
- Displays appropriate states, such as empty data, input validation errors, or success messages.

### 2.3. Controller — Receiving and Coordinating

The Controller is the entry point for external actions. In web applications, such an action is typically represented by an HTTP request containing a path, method, parameters, headers, and request body.

The Controller is responsible for:

1. Receiving the request and determining the action to perform.
2. Reading input data, converting it to appropriate data types, and validating it at the request level.
3. Calling the Model or a business service layer to perform the work.
4. Selecting a View or response format while providing the necessary data.
5. Forwarding appropriate errors if the operation cannot be completed.

The Controller should maintain a coordinating role. If a Controller contains extensive business rules, queries data directly, and builds UI content at the same time, it becomes hard to read, hard to reuse, and hard to test.

## 3. Processing Flow in a Web Application

A server-side MVC flow typically proceeds as follows:

```mermaid
flowchart TD
    A[Browser sends HTTP request] --> B[Router selects Controller]
    B --> C[Controller reads and validates input]
    C --> D[Model or business service processes]
    D <--> E[(Repository / Database)]
    D --> F[Controller receives result]
    F --> G[View combines template and data]
    G --> H[HTTP response returned to browser]
```

Consider the product listing feature:

1. The browser sends `GET /products`.
2. The router maps the request to the list handler method in `ProductController`.
3. The Controller calls `ProductService` to retrieve the product list.
4. The business layer retrieves data via a repository; the repository interacts with the data store.
5. The Controller places the list into the data for the View and selects the `products/index` template.
6. The View renders HTML from the template and the product data.
7. The server returns the HTML to the browser.

In this flow, the Controller coordinates, the Model provides data and business behavior, and the View handles presentation. Some frameworks add routers, middleware, services, or repositories as separate layers. Those components supplement the implementation organization; they do not eliminate the three core responsibilities of MVC.

## 4. Implementation Example with Java and Spring MVC

The following example illustrates a Controller handling product display and creation. `ProductService` represents the class executing business logic; persistence is hidden behind this class.

```java
@Controller
@RequestMapping("/products")
public class ProductController {
    private final ProductService productService;

    public ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping
    public String list(Model viewModel) {
        viewModel.addAttribute("products", productService.findAll());
        return "products/index";
    }

    @GetMapping("/new")
    public String newForm(Model viewModel) {
        viewModel.addAttribute("form", new ProductForm());
        return "products/new";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") ProductForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "products/new";
        }

        productService.create(form.getName(), form.getPrice());
        return "redirect:/products";
    }
}
```

In this example:

- `ProductController` receives requests and coordinates calls to `ProductService`.
- `ProductForm` is the object receiving data from the form. It is the input contract of the product creation feature.
- `ProductService` handles business logic and coordinates with persistence.
- `Model` in the Spring MVC parameter is where the Controller places data for the View to use. This class name does not mean it contains the entire business domain Model.
- The strings `products/index` and `products/new` are the View template names that the framework will resolve.

A `ProductForm` can declare input constraints as follows:

```java
public class ProductForm {
    @NotBlank
    private String name;

    @NotNull
    @PositiveOrZero
    private BigDecimal price;

    // Getters and setters
}
```

When data is invalid, `BindingResult` holds the errors so the Controller can return the form along with the information to display. When data is valid, the Controller calls the business logic and then redirects to the product list. Redirecting after processing a POST is commonly called **Post/Redirect/Get (PRG)**; it causes the browser to load a new GET request after submitting the form and reduces the risk of resubmitting the create operation when the user reloads the result page.

## 5. Data Contracts Between Request, Model, and View

Separating responsibilities also requires clearly defining the data that crosses boundaries between components.

| Contract | Purpose | Example |
|---|---|---|
| Request DTO / Form | Receive data submitted by the client | `ProductForm` containing name and price |
| Domain Model | Represent state and business rules | `Product`, `Order` |
| View Model / Response DTO | Provide data needed for output | `ProductListItem` containing name, formatted price |

You should not by default use the same object for all three purposes. The request-receiving object typically needs to restrict which fields the client is allowed to submit. The Domain Model needs to protect business invariants. The View Model only needs to contain information suited for presentation or response.

For example, a client should not submit `createdAt`, `approvedBy`, or `isAdmin` in a product creation form if those are system-managed data. The Controller needs to map allowed fields from the request to a business command; the business layer continues checking conditions that the client cannot decide on its own.

## 6. Form and Error Handling

Forms are a clear example of collaboration among the three components:

- The View displays input fields, labels, messages, and corresponding errors.
- The Controller receives submitted data and performs structural and input constraint validation.
- The Model or business layer checks domain rules, such as whether a product has a duplicate code or whether an order is no longer in an updatable state.

These two types of validation serve different purposes. Input validation provides early feedback when data is missing or malformed. Business validation protects system correctness across all invocation flows, even when an action does not come from a web form.

The application also needs to translate errors into appropriate responses. Some common cases:

| Situation | Common Response | Presentation |
|---|---|---|
| Malformed request or missing required fields | `400 Bad Request` | Error messages attached to fields or request body |
| Resource not found | `404 Not Found` | Not-found page or corresponding error response |
| User not authorized to perform the action | `403 Forbidden` or `401 Unauthorized` depending on the situation | Access denied page or appropriate response |
| Unexpected server-side error | `500 Internal Server Error` | Generic message, tracking ID if available |

Do not include stack traces, queries, secrets, or internal details in messages sent to users. Log on the server side with enough information for investigation while returning safe and understandable error content.

## 7. Security at MVC Boundaries

MVC helps identify where processing takes place, but the architectural pattern itself does not automatically guarantee a secure application. The layers must still enforce appropriate controls:

- **Authentication and authorization:** identify who the user is and whether they have permission to perform an action on a specific resource. Resource ownership checks should be enforced in the business layer or an appropriate security layer, not solely by hiding a button in the View.
- **Input validation:** never trust data from the browser. Only bind allowed fields, and validate types, bounds, and business rules.
- **CSRF protection:** for forms using session cookies, apply CSRF token mechanisms according to the framework and application configuration.
- **Output encoding:** the View must escape data according to HTML, attribute, URL, or JavaScript context to mitigate XSS.
- **Sensitive data protection:** only pass necessary fields to the View or response; do not expose passwords, tokens, or internal data.
- **Safe error handling:** do not expose stack traces or internal configuration to the client.

The Controller is an important boundary for receiving requests and applying appropriate checks, yet data and business protection rules must be maintained throughout the system.

## 8. Testing the Application by MVC Responsibilities

Once responsibilities are clearly separated, each part can be tested at the appropriate level:

| Scope | What to Verify | Common Testing Approach |
|---|---|---|
| Model / Business Logic | Rules, valid states, edge cases | Unit tests for domain models and services |
| Controller | Route mapping, binding, validation, permissions, View or status selection | Web layer tests or controller tests |
| View | Data presented correctly, empty and error states displayed appropriately | Template tests or integration tests |
| Full Flow | Request passes through layers and returns the right response | Integration tests with required components |

For example, the rule forbidding creating a product with a negative price should be tested in the business layer. Controller tests can verify that a request with an invalid value returns the form with errors. Template tests can verify that error messages are placed in the right positions. Each test focuses on a specific contract, making bugs easier to isolate.

## 9. Benefits and Limitations of MVC

**Benefits**

- Separates business logic from UI and interaction handling.
- Helps multiple developers or teams work on parts with clearer boundaries.
- Allows changing the View with minimal impact on business rules.
- Enables reusing business logic across multiple communication channels.
- Supports testing by individual responsibility.

**Limitations and Considerations**

- Small applications may end up with more classes and files than necessary if applied too mechanically.
- Controllers easily become "fat controllers" if they contain business logic, queries, and presentation handling all at once.
- Model boundaries can blur if a project mixes domain entities, DTOs, framework data objects, and View Models.
- MVC does not itself decide how to split modules, transactions, persistence, authorization, or inter-service communication; those decisions require additional design.

In traditional web applications, the View typically renders HTML on the server side. For APIs, the Controller may return JSON instead of a template name, and the View can be understood as the part producing the response format. For standalone frontend applications, the client may apply a similar separation within the UI. The implementation varies by platform, but the principle of separation of responsibilities remains valuable.

## 10. Common Misconceptions

1. **Assuming the Model is only a database table.** At the architectural level, the Model also represents concepts and rules of the business domain.
2. **Putting all business logic into the Controller.** The Controller should coordinate; reusable rules belong in the Model or an appropriate business layer.
3. **Letting the View access the database.** The View should receive prepared data and focus on presentation.
4. **Using entities directly as input data.** This can allow clients to update disallowed fields and expose internal structure.
5. **Thinking that having three folders `model`, `view`, `controller` means having good MVC.** Folder names do not guarantee responsibilities are properly separated; you must examine dependency flow and the contents of each class.

## 11. Conclusion

MVC organizes an application around three responsibilities: the Model manages state and business logic, the View presents data, and the Controller receives interactions and coordinates processing. In web applications, an HTTP request typically passes through the Controller, is processed by the Model or business layer, and the result is passed to the View to produce a response.

When designing with MVC, keep business rules where they can be protected and reused, define clear input and output data contracts, handle errors at the right boundaries, apply security controls, and test each responsibility. That is how MVC helps make applications easier to understand, easier to change, and more reliable.

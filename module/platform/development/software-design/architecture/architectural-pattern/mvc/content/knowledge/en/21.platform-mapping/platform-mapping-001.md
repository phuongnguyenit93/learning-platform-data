# How to Read a Platform by Model, View, and Controller Responsibilities

When learning a web platform, beginners often look for three classes named Model, View, and Controller and assemble them into an MVC diagram. This approach is helpful when a framework uses classical terminology literally, but it easily causes confusion when names differ across platforms. Spring MVC has `Model` as the place where the Controller puts attributes for templates; Django calls the request-handling function a "view"; Rails commonly uses Active Record as the Model; ASP.NET Core MVC uses model binding to create objects from requests. Components with the same name do not necessarily share the same responsibility.

Therefore, read a platform according to **what each component does in the request/response flow**, and only then map it to the Model, View, or Controller role. This helps accurately identify where HTTP is received, where business rules live, where data is transformed, where HTML is rendered or JSON is serialized, along with the accompanying validation, security, and testing mechanisms.

This lesson belongs to the Model–View–Controller module: organizing an application to separate state/business logic, presentation, and interaction intake. When reading a platform, the goal is not memorizing annotation or folder names, but understanding how the platform supports those responsibilities and how they connect into a maintainable application.

## 1. Read by Responsibility, Not Just by Name

The three MVC roles can be described with these questions:

- **Model:** What data and rules describe the application's state, business logic, or processing result?
- **View:** How is data presented as HTML, UI, or a response representation?
- **Controller:** Where does a request or interaction enter the system, what action is it translated into, and how is the result routed/dispatched?

In real-world applications, each role may consist of multiple components. If "Model" is used in the broad sense to refer to the data and business logic behind the UI, this area may include domain entities, value objects, application services, repositories, and DTOs; in a layered architecture, those components still have distinct responsibilities. The View can be an HTML template, a UI component, or a JSON serializer. The Controller can include a router, request handler, action method, or message-receiving adapter.

Several responsibilities often sit alongside MVC and should not be arbitrarily lumped into the three roles:

| Responsibility | Question to Ask |
|---|---|
| Routing | Which URL or message type is dispatched to which handler? |
| Binding | How is request data converted into application data types? |
| Validation | Where is structurally invalid or rule-violating input detected? |
| Authentication | How does the system identify who the caller is? |
| Authorization | Is the caller permitted to perform the action or view the resource? |
| Transaction | Which data operations must succeed or fail together? |
| Serialization | How is the result converted into JSON, XML, or another format? |
| Error handling | Which error page, redirect, or HTTP status are errors converted into? |

These mechanisms may be provided by the framework, but you must determine which role and which boundary of the application they serve.

## 2. A Step-by-Step Method for Reading a Platform

When opening a framework's documentation or sample project, trace the flow from input to output. You do not need to start by looking for a class named `Model`.

### Step 1: Find the Request Entry Point

Find the mechanism that maps a URL, HTTP method, or route to a handler. Answer:

- Through which component does a request enter the application?
- Are routes declared via annotations, configuration files, conventions, or registration functions?
- Where are path variables, query parameters, headers, and the body extracted?
- Which handler decides which use case this request needs to execute?

The component that receives requests and coordinates actions usually belongs to the Controller role or input adapter.

### Step 2: Find Where Input Is Transformed

Look for model binding, form binding, request DTOs, command objects, and validation:

- Where does the framework automatically convert strings into numbers/dates/enums?
- How are missing or malformed data reported?
- Does validation only check structure, or does it include business rules as well?
- From what trusted source do identity and tenant data originate?

A request object is usually adapter data. Do not assume by default that it is the domain entity itself.

### Step 3: Find Where Business Logic Executes

Trace which component the handler calls next:

- Which service or use case performs the action?
- Do state rules and invariants live in an entity, policy, or service?
- Which component accesses the database or external services?
- Where does a transaction begin and end?

This is usually the core of the Model in the broad sense, even if the framework names it a service, manager, model, handler, or use case.

### Step 4: Find the Output Data

Determine what structure the business result is converted into:

- Is a separate ViewModel or response DTO created?
- Is there a presenter, mapper, or serializer?
- Which sensitive fields are stripped out?
- Where are status labels, currencies, and dates/times formatted?

The use case result and presentation data can differ. An application can share the same application result for HTML and JSON while creating two separate output DTOs.

### Step 5: Find Where the Response Is Produced

Check what type of result the handler returns:

- A template name or View object?
- A redirect to another URL?
- A JSON response?
- A file download or stream?
- What status codes and headers are set?

Templates or display components usually belong to the View role. Serializers can also play the View role for APIs, even though they do not produce HTML.

### Step 6: Trace Cross-Cutting Mechanisms

Finally, identify where authentication, authorization, exception handling, logging, caching, and transactions plug into the flow. Do not assume that because a framework has an annotation for a mechanism, every security or business rule is already handled.

~~~mermaid
flowchart TD
    A[Read route and entry point] --> B[Read binding and validation]
    B --> C[Trace use case and domain]
    C --> D[Trace repository and integrations]
    D --> E[Read application result]
    E --> F[Read presenter, ViewModel, or DTO]
    F --> G[Read template or serializer]
    G --> H[Check auth, errors, transactions, and tests]
~~~

## 3. Spring MVC: Mapping Components by Responsibility

Spring MVC is a common Java example of the request-driven MVC pattern. A request is typically forwarded by the Servlet container to `DispatcherServlet`. DispatcherServlet locates the matching handler, invokes it through a HandlerAdapter, and then processes the result to produce a response.

Overview flow:

~~~mermaid
sequenceDiagram
    participant B as Browser / API Client
    participant D as DispatcherServlet
    participant M as HandlerMapping
    participant C as Controller
    participant S as Application Service
    participant R as Repository
    participant V as ViewResolver / Serializer
    B->>D: HTTP Request
    D->>M: Find handler
    M-->>D: Matching handler
    D->>C: Invoke Controller via HandlerAdapter
    C->>S: Call use case/service
    S->>R: Read or write data
    R-->>S: Result
    S-->>C: Application result
    C-->>D: View name + Model or response body
    D->>V: Render View or serialize
    V-->>B: HTTP Response
~~~

Key components:

| Spring Component | Actual Responsibility | How to Read in MVC |
|---|---|---|
| `DispatcherServlet` | Front controller receiving requests and dispatching | Entry point of the Controller layer |
| `HandlerMapping` | Finds the handler matching the request | Routing |
| `HandlerAdapter` | Invokes the handler according to supported types | Controller execution mechanism |
| `@Controller` | Marks a component handling requests and capable of returning a View | Controller |
| `@RequestMapping`, `@GetMapping`, `@PostMapping` | Declares route and HTTP method | Controller routing |
| `@PathVariable`, `@RequestParam`, `@RequestHeader` | Binds data from the request | Input binding |
| `@ModelAttribute` | Binds a form or adds attributes to the model | Adapter input / data for View, depending on usage |
| `@RequestBody` | Reads the body and converts it into an object using a converter | Input binding for APIs |
| `Model` | Holds attributes passed to the View | View data carrier, not a domain model |
| `ModelAndView` | Combines a View name and model data | Navigation/rendering result |
| Thymeleaf/JSP | Renders templates into HTML | View |
| `@ResponseBody`, `@RestController` | Writes the result via HttpMessageConverter | API output/serialization |
| `@ControllerAdvice` | Handles errors and binding across Controllers | Adapter error handling |

### 3.1. Distinguishing Spring's `Model` from Domain Model

In Spring MVC, the `org.springframework.ui.Model` interface is where the Controller adds attributes for the template to use. It is not a business object and not a long-lived state store.

~~~java
@Controller
public class ProductPageController {
    private final ProductQueryService products;
    private final ProductPresenter presenter;

    public ProductPageController(
            ProductQueryService products,
            ProductPresenter presenter
    ) {
        this.products = products;
        this.presenter = presenter;
    }

    @GetMapping("/products/{id}")
    public String detail(
            @PathVariable long id,
            Model model
    ) {
        ProductDetails result = products.getDetails(id);
        ProductViewModel viewModel = presenter.toViewModel(result);
        model.addAttribute("product", viewModel);
        return "products/detail";
    }
}
~~~

Here:

- `ProductPageController` receives requests and coordinates: Controller.
- `ProductQueryService` retrieves the use case result: application/model logic.
- `ProductDetails` represents the query result: application result.
- `ProductPresenter` builds data suitable for the screen: presentation adapter.
- `ProductViewModel` holds the data to display: View data.
- Spring's `Model` only carries the `product` attribute to the template.
- `products/detail` is the View name resolved by ViewResolver.

Do not store `Model` in a Controller field or pass it into a service. Spring Controllers are typically singletons; mutable fields shared across requests can cause race conditions and data leaks between users.

### 3.2. `@Controller` and `@RestController` Do Not Return the Same Kind of View

`@Controller` is typically used for handlers returning a template name or `ModelAndView`. When a method uses `@ResponseBody`, the result is written directly to the response via `HttpMessageConverter`.

`@RestController` combines `@Controller` and `@ResponseBody`. Therefore, a REST method returning a DTO does not go through ViewResolver to render Thymeleaf. The HTTP converter can serialize the DTO into JSON.

~~~java
@RestController
@RequestMapping("/api/products")
public class ProductApiController {
    private final ProductQueryService products;

    public ProductApiController(ProductQueryService products) {
        this.products = products;
    }

    @GetMapping("/{id}")
    public ProductResponse detail(@PathVariable long id) {
        ProductDetails result = products.getDetails(id);
        return new ProductResponse(
                result.id(),
                result.name(),
                result.price(),
                result.currency()
        );
    }
}
~~~

A REST response DTO is an API contract. It is not a JPA entity and does not need to match the ViewModel of an HTML page.

### 3.3. Reading `@ModelAttribute` in the Right Context

`@ModelAttribute` can appear on a handler parameter to bind form/request parameters into an object, or on a method to prepare attributes used in the model. Because the same annotation has multiple usages, read its placement and method signature rather than inferring from the annotation name alone.

~~~java
public record CreateProductForm(
        @NotBlank String name,
        @NotNull @Positive BigDecimal price
) {
}

@Controller
public class ProductFormController {
    private final CreateProductUseCase createProduct;

    public ProductFormController(CreateProductUseCase createProduct) {
        this.createProduct = createProduct;
    }

    @PostMapping("/products")
    public String create(
            @Valid @ModelAttribute("form") CreateProductForm form,
            BindingResult errors,
            RedirectAttributes redirect
    ) {
        if (errors.hasErrors()) {
            return "products/new";
        }

        long id = createProduct.execute(
                new CreateProductCommand(form.name(), form.price())
        );
        redirect.addFlashAttribute("notice", "Product created");
        return "redirect:/products/" + id;
    }
}
~~~

A form object belongs to the web boundary. It describes user-submitted data and can use Bean Validation for structural errors. The use case still needs to enforce business rules that could be violated by another adapter or by changed data.

## 4. Distinguishing Types of Models in a Platform

When reading framework documentation, clearly identify which type "Model" refers to:

| Type | Example | Role |
|---|---|---|
| Domain model | `Order`, `Money`, `OrderStatus` | Business rules and state |
| Persistence model | `OrderEntity` mapped by JPA | Data storage |
| Request model | `CreateOrderForm`, `CreateOrderRequest` | Receiving data from clients |
| Application model | `PlaceOrderCommand`, `PlaceOrderResult` | Use case contract |
| ViewModel | `OrderDetailViewModel` | Data for a screen |
| Framework View model container | Spring `Model` | Passing attributes to a template |

A platform may use the word Model to refer to one or several types in this table. Never assume a class named `Product` is a domain model simply because it resides in a `models` folder.

### 4.1. Signs of a Domain Model

A domain model typically:

- Is named after business concepts such as Order, Invoice, Subscription, or Money.
- Protects invariants and state transition rules.
- Has business-meaningful behavior, not just getters/setters.
- Does not depend on HTTP requests, templates, or serialization formats.
- Can be unit tested without starting a web server.

### 4.2. Signs of a Persistence Model

A persistence entity typically:

- Has ORM annotations or mapping metadata.
- Has an ID, relationships, and fetch configuration.
- Is shaped by the database schema and storage strategy.
- May contain technical fields serving the database.

A JPA entity can coincide with a domain entity in simple applications. However, do not return it directly as JSON simply because the framework can serialize that object.

### 4.3. Signs of a ViewModel

A ViewModel typically:

- Contains only the fields a single screen needs.
- May include localized labels, display flags, or layout-grouped data.
- Can change when screen design changes.
- Does not itself decide business rules such as whether an order can be canceled.

If a flag such as `canCancel` is included in a ViewModel, its value should come from an authoritative policy or use case. Hiding a button in the View does not replace authorization checks at the order-cancellation endpoint.

## 5. How to Read the View and Rendering Mechanisms

A View does not necessarily have to be a class named `View`. Look for where data is transformed into the representation received by the user or client.

In server-side MVC, a View can be:

- A Thymeleaf, JSP, or FreeMarker template.
- A Razor view in ASP.NET Core.
- A template in Rails or Django.
- A server-rendered component or template.

In APIs, the output representation is typically produced by a serializer or HTTP message converter. You can regard the serializer as the component presenting the representation to the client, though it is not necessarily a View template in the classical HTML sense.

Check:

- Where does the View receive its data from?
- Does it call repositories or services directly?
- Does it recompute business rules?
- Is sensitive data exposed in HTML or JSON?
- Are escaping and output encoding applied properly?
- Where are locale, timezone, and currency formatting applied?

A good View primarily presents prepared data. If a template queries data itself or performs significant business calculations, MVC boundaries have been blurred.

### 5.1. HTML View and JSON Representation

Two outputs can use the same use case result while requiring different presentations:

| Output Data | HTML View | JSON API |
|---|---|---|
| Status | Locale-translated label | Stable status code |
| Money | User-formatted string | Numeric amount and currency code |
| Date/Time | Can be displayed in the user's timezone | Timestamp/ISO representation per contract |
| Action permissions | Can be used to show/hide buttons | Can return capabilities if the contract requires |
| Layout | Fields grouped by screen | Data structure per API contract |

Do not expose layout-only properties such as `activeTab` or `isExpanded` in a public API if clients do not need them.

## 6. Comparing Naming Across Platforms

Frameworks may use the same term while assigning it different responsibilities. The following table helps quickly read common conventions:

| Platform | Request-Receiving Component | Data/Business Component | Presentation Component |
|---|---|---|---|
| Spring MVC | `@Controller`, handler method | Domain/service/repository; Spring `Model` only carries data to the View | Thymeleaf, JSP, or JSON converter |
| ASP.NET Core MVC | Controller and action, routing | Domain/service; model binding creates input models; ViewModel varies by app | Razor View, formatter, or JSON output |
| Django | URLconf calls a "view" function/class | `models.Model` is usually an ORM model; service/domain logic can be separated | Django template |
| Ruby on Rails | Controller action | Active Record Model often combines domain and persistence | ERB/Haml template or JSON serializer |
| Jakarta Faces | Managed/backing bean and component lifecycle | CDI bean, service, and domain objects | Facelets/component tree |

This is a high-level responsibility map. A specific project may organize things differently according to conventions, framework version, or custom architecture.

### 6.1. ASP.NET Core MVC

In ASP.NET Core MVC:

- Routing selects the controller/action.
- Model binding builds parameters or objects from route, query, form, and body.
- Model validation records errors in `ModelState`.
- Controller actions return `IActionResult`, `ViewResult`, `RedirectToAction`, or JSON results.
- Razor View renders HTML from a ViewModel.

The term "Model" may refer to a request model or a ViewModel. It does not automatically mean domain model. When reading code, look for where controller actions call services and where services execute business logic.

### 6.2. Django

Django uses terminology different from classical MVC:

- URLconf maps URLs to a view function or class-based view.
- The view receives the request, coordinates processing, and returns a response; in terms of responsibility, it is usually close to a Controller.
- `models.Model` is typically an ORM class representing persisted data.
- Templates are responsible for rendering HTML.

Therefore, when reading Django, do not conclude that `views.py` is the View in MVC merely from the filename. It usually contains request handlers—the Controller-like part. Templates are the presentation part.

### 6.3. Ruby on Rails

Rails follows explicit MVC conventions:

- The router maps requests to controller actions.
- The Model is typically an Active Record class, representing both data and persistence.
- The Controller coordinates requests and selects responses.
- View templates render HTML.

A Rails application with complex business logic may still need service objects, form objects, or domain objects to avoid dumping all logic into Active Record models or controllers.

### 6.4. Jakarta Faces

Jakarta Faces is a component-based UI framework. Readers typically encounter Facelets views, managed/backing beans, CDI beans, and services. The component lifecycle handles submission, conversion, and validation differently from traditional Spring MVC request handlers.

Do not force every Jakarta Faces component into a simplistic MVC class diagram. Look for view components, action-receiving beans, services/domains handling business logic, and the response-rendering mechanism; only then compare responsibilities.

## 7. Example: Reading the Same Feature Across Two Platforms

Suppose the feature is viewing product details. Desired contract:

- Accept a product ID.
- Only return products that exist and that the user is permitted to view.
- Retrieve the data needed for the page or API.
- Return HTML or JSON depending on the adapter.

In Spring MVC, we might find:

1. `@GetMapping("/products/{id}")`: route and Controller.
2. `@PathVariable`: ID binding.
3. `ProductQueryService`: application logic.
4. `ProductRepository`: data access.
5. `ProductViewModelMapper`: mapping for the screen.
6. `return "products/detail"`: selecting the HTML View.

In Django, the same feature might appear as:

1. `path("products/<int:pk>/", product_detail)`: route.
2. `product_detail(request, pk)`: request handler, with Controller-like responsibility.
3. Service or query function: handles the use case.
4. Django ORM model/manager: persistence access.
5. Context dictionary: data passed into the template.
6. `render(request, "products/detail.html", context)`: produces the HTML response.

The names differ, but the questions about responsibility remain the same. If a Django view function contains queries, permission checks, price calculations, and HTML formatting all together, that is a sign multiple responsibilities are mixed; you can extract a use case/service and presenter as complexity grows.

## 8. Distinguishing Routing, Controller, and Middleware/Filters

Platforms often provide middleware, filters, interceptors, or a request pipeline. They can run before or after a Controller, but they are not Controllers by default.

| Component | Role |
|---|---|
| Router / HandlerMapping | Selects the handler by URL and HTTP method |
| Middleware / Filter | Cross-cutting request handling such as correlation ID, CORS, or logging |
| Authentication filter | Verifies identity before the handler runs |
| Authorization interceptor/policy | Checks permissions by endpoint or resource |
| Controller/action/view function | Coordinates a specific request and calls a use case |
| Exception handler | Converts errors into responses |
| View resolver/serializer | Produces the output representation |

Do not put business rules specific to a single use case into middleware just because middleware can run before the Controller. Middleware is suited for cross-cutting policies or protocol handling.

## 9. Reading Validation and Security by Responsibility

A platform can automatically bind and validate data, but that does not mean all business rules are protected.

Distinguish:

1. **Binding/conversion:** `"12"` is converted to the number 12; is the date properly formatted?
2. **Input validation:** is the name blank; is the quantity greater than 0?
3. **Business validation:** is the product still available for sale; can the order transition to this state?
4. **Authorization:** does the user have permission to view or modify this resource?
5. **Persistence constraint:** does the database block duplicate data or invalid relationships?

Spring example:

~~~java
public record UpdateProfileRequest(
        @NotBlank @Size(max = 80) String displayName
) {
}

@RestController
@RequestMapping("/api/profile")
public class ProfileController {
    private final UpdateProfileUseCase updateProfile;

    public ProfileController(UpdateProfileUseCase updateProfile) {
        this.updateProfile = updateProfile;
    }

    @PutMapping
    public ProfileResponse update(
            @Valid @RequestBody UpdateProfileRequest request,
            @AuthenticationPrincipal CurrentUser user
    ) {
        UpdateProfileResult result = updateProfile.execute(
                new UpdateProfileCommand(user.id(), request.displayName())
        );
        return ProfileResponse.from(result);
    }
}
~~~

The Controller takes the user ID from the authenticated principal, without trusting an arbitrary `userId` in the body. The use case still needs to check update rules and resource-level permissions if there are multiple access scopes.

When reading a framework, look for CSRF, CORS, authentication, authorization, output escaping, and error handling mechanisms. Do not infer an application is secure merely because the framework provides built-in annotations or middleware for these mechanisms.

## 10. Reading Transactions and Persistence

Transactions usually relate to a use case or application service, not a View. When tracing a write request, check:

- Where does the transaction begin?
- How many repositories or services are called?
- Which operations must be atomic?
- Which errors trigger rollback?
- Are there operations outside the transaction, such as sending email or calling a payment gateway?
- Is an outbox, idempotency, or compensation mechanism used when needed?

In Spring, `@Transactional` is commonly placed on service/use case methods. However, the annotation only takes effect according to the configured proxy mechanism and transaction manager; self-invocation may bypass the proxy in standard proxy configurations. Read the configuration and actual call paths instead of just searching for the annotation.

A repository is a data access mechanism. A domain model does not have to be a JPA entity. When a class carries both ORM annotations and business logic, assess whether that coupling fits the application's scale or makes the domain overly dependent on persistence.

## 11. Reading Error Handling and Response Contracts

The Controller usually translates results or errors into an HTTP response. Check:

- Do validation errors return the form with user-entered data or a JSON error payload?
- Do not-found errors return 404 or a generic response?
- Do permission errors return 403 or 404 according to security policy?
- Do state conflicts return 409 or another status code?
- Do unexpected exceptions leak stack traces or SQL?
- Do redirects follow Post/Redirect/Get?

In Spring MVC, `@ExceptionHandler` and `@ControllerAdvice` can convert exceptions into a View or response body. In ASP.NET Core, exception middleware or exception filters can fulfill a similar role. In Django, exception handling and middleware can produce error responses. Identify the responsibility and scope of application rather than merely memorizing API names.

The response contract is what clients observe. Renaming internal classes or services does not necessarily change the contract; changing JSON fields, status codes, or redirect URLs can be a breaking change that must be managed.

## 12. Reading Testing Across Boundaries

A platform typically provides multiple testing tools. Choose tools based on the responsibility to verify:

| Boundary | What to Verify | Example Tools in Java/Spring |
|---|---|---|
| Domain Model | Invariants, calculations, state transitions | JUnit, AssertJ |
| Application service | Use cases and port interactions | JUnit, Mockito |
| Controller/HTTP | Binding, validation, status, response | MockMvc, `@WebMvcTest` |
| View | Content and rendering capability | MVC tests, browser tests |
| Repository | Queries, mapping, transactions, constraints | `@DataJpaTest`, Testcontainers |
| Full flow | User journeys | `@SpringBootTest`, Playwright/Selenium |

Do not merely verify that the Controller called the service. Verify the HTTP response and business behavior at their respective boundaries. Domain tests do not need a Spring context; repository tests should use a suitable database to verify real ORM behavior.

Signs of tests tightly coupled to implementation details:

- Using reflection to invoke private methods.
- Verifying the call order of internal helpers that are not part of the contract.
- Mocking every class in the same flow.
- Using CSS selectors dependent on deep DOM structure.
- Comparing entire HTML documents or large objects when only a few fields matter.

Resilient tests focus on what users, clients, or business rules are entitled to expect.

## 13. Practical Exercise: Mapping a Platform

Pick an existing feature in a sample project, such as viewing product details or creating an account. Fill out the following table after reading the route, handler, service, model, and template:

| Question | Component Found | Role |
|---|---|---|
| Where does the request enter? |  | Routing / Controller |
| Where is request data bound? |  | Input adapter |
| Where is structural validation located? |  | Input validation |
| Where are business rules invoked? |  | Model / Use case |
| Where is data read/written? |  | Repository / Gateway |
| Where is the result transformed? |  | Presenter / Mapper |
| Where is HTML or JSON generated? |  | View / Serializer |
| Where are errors turned into responses? |  | Error adapter |
| Where are permissions checked? |  | Authentication / Authorization |
| Where is behavior tested? |  | Test boundary |

After filling it out, diagram the flow from request to response. Highlight places where multiple responsibilities are mixed—for example, a Controller querying the database and computing prices itself, a template calling a service, or an ORM entity being serialized directly.

### 13.1. Self-Check Questions

1. In Spring MVC, is the `Model` passed to a template a domain model? Why or why not?
2. Why does the `views.py` file in Django typically fulfill a Controller-like role?
3. How does `@RestController` differ from `@Controller` returning a template name?
4. Should a request DTO and a domain entity be shared in every case?
5. What types of responsibilities is middleware/filter typically suited for?
6. If you switch template engines while keeping the use case unchanged, which components should remain minimally affected?
7. Is a test that only verifies a Controller called a mapper enough to prove the response is correct?

## 14. Common Mistakes When Mapping a Platform

| Misreading | Why It Is Wrong | Correct Reading |
|---|---|---|
| Seeing a class named `Model` and treating it as a domain model | The framework may use that name for a View data container | Read the class's fields, behavior, and consumers |
| Seeing `views.py` and treating it as an HTML View | Django views typically receive requests and return responses | Locate templates to identify the presentation part |
| Treating a JPA entity as an API DTO | Entities have ORM relationships and internal fields | Find the response DTO or serializer contract |
| Treating all validation as business rules | Binding/Bean Validation only checks part of the input | Separate input validation from business invariants |
| Treating middleware as a Controller | Middleware typically runs across many endpoints | Find the specific handler selected by the route |
| Treating a JSON serializer as a use case | Serializers only convert objects into representations | Trace the service/use case producing the data |
| Treating a hidden button as permission protection | Clients can still call the endpoint directly | Check authorization on the server |
| Seeing an annotation and concluding the feature works | Proxies, lifecycle, or configuration can affect behavior | Trace the call flow and test behavior |
| Forcing every framework into the same folder structure | Framework conventions differ | Map by responsibility rather than folder names |

## 15. Checklist for Reading an MVC Platform

When starting with a new framework or project, verify:

- Have you found the router and request entry point?
- Have you identified the actual Controller or request handler?
- Do you understand how routes, queries, headers, and bodies are bound?
- Have you distinguished request models, application models, domain models, and persistence models?
- Have you found where use cases and business rules execute?
- Have you identified repositories/gateways and transaction boundaries?
- Have you located the View templates or JSON serializers?
- Do you understand the response contract, redirects, and error mapping?
- Have you identified where authentication and authorization are enforced?
- Have you found tests for the domain, Controller, persistence, and user flows?
- Have you identified where MVC responsibilities are currently mixed?

## 16. Conclusion

Reading a platform through MVC is most effective when starting from the request and tracing data through to the response. Locate where interactions are received to identify the Controller, where state and rules are executed to identify the Model, and where HTML or representations are generated to identify the View. Then inspect binding, validation, security, transactions, error handling, and tests as mechanisms supporting those boundaries.

Framework names are merely conventions. Spring `Model`, Django `view`, Rails Active Record, and ASP.NET Core ViewModel can carry different meanings. By understanding actual responsibilities, learners can read multiple platforms without confusing class names with architecture, while recognizing where request data, business logic, persistence, and presentation should be separated in an MVC application built to evolve over the long term.

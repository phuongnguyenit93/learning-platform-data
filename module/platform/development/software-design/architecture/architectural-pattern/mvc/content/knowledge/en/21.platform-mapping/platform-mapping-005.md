# Distinguishing Controller, Model Data, and ViewResolver in Spring MVC

In Spring MVC, a web request may pass through multiple components before the user receives HTML or JSON. The Controller receives the request and coordinates the use case; the Model carries the data the View needs; ViewResolver determines how to construct a View from a logical name; and the View renders the response content. These components work together, yet each has a distinct responsibility.

A common misconception is treating the Model in a Controller parameter as the entire business model, or thinking ViewResolver directly selects the Controller. In reality, Spring MVC also includes DispatcherServlet, HandlerMapping, HandlerAdapter, return-value handling mechanisms, and HttpMessageConverter. Understanding this chain helps design lean Controllers, pass data with clear contracts, and choose accurately between View rendering and returning JSON.

This lesson focuses on how the three roles—Controller, Model, and View—map in Spring MVC. It also clarifies Model, ModelAndView, @ModelAttribute, ViewResolver, redirect flows, and the difference between MVC view rendering and HTTP message conversion.

## 1. Three Roles in Spring MVC

### Controller: Receiving and Coordinating Requests

The Controller is an adapter at the HTTP boundary. It receives data from the path, query string, headers, or request body; performs binding and validation; calls an application service/use case; and then decides on the appropriate response.

A Controller is typically responsible for:

- Declaring routes and HTTP methods using annotations such as @GetMapping and @PostMapping.
- Accepting input data via @PathVariable, @RequestParam, @RequestBody, or @ModelAttribute.
- Triggering validation and handling binding errors.
- Calling a use case or application service.
- Placing presentation data into Model or producing a response body.
- Selecting a View name, redirect, or appropriate HTTP status.

A Controller should not become the home for all business rules, arbitrary database queries, or communication details for every external service.

### Model: Data Supplied to the View

In Spring MVC, org.springframework.ui.Model is a key/value abstraction where the Controller puts data for the View to consume. For example, the Controller adds an order list under the name orders, and the template reads that attribute to render.

This object is not synonymous with the Domain Model. The Domain Model represents business concepts, state, and rules; org.springframework.ui.Model is solely a container for presentation data during a single request handling pass.

### View: Presenting Data as a Response

The View is responsible for producing a representation, typically HTML. Spring MVC can use Thymeleaf, JSP, FreeMarker, or another View type. The View receives model attributes and renders content.

The View should focus on presentation and formatting. It should not call repositories directly, execute business rules, or decide data access permissions.

## 2. Do Not Confuse Domain Model with Spring UI Model

The term Model is used in multiple contexts:

| Concept | Meaning | Example |
|---|---|---|
| Domain Model | Business objects and rules | Order, Money, OrderStatus |
| Application data | Data returned by a use case | OrderDetail |
| View Model / DTO | Data prepared specifically for a screen | OrderDetailView |
| Spring UI Model | Key/value container passing data to a View | org.springframework.ui.Model |

Domain Model example:

~~~java
public class Order {
    private final OrderId id;
    private OrderStatus status;

    public void cancel() {
        if (status == OrderStatus.SHIPPED) {
            throw new OrderCannotBeCancelled();
        }
        status = OrderStatus.CANCELLED;
    }
}
~~~

This is a business object with behavior and invariants. The Controller should not use org.springframework.ui.Model to replace this object or dump all rules into key/value attributes.

A View Model may contain only the data to display:

~~~java
public record OrderDetailView(
        String orderNumber,
        String customerName,
        String statusLabel,
        List<OrderLineView> lines,
        BigDecimal total
) {}
~~~

The Controller adds the View Model to the Spring UI Model:

~~~java
@GetMapping("/orders/{id}")
public String detail(
        @PathVariable long id,
        Model model
) {
    OrderDetailView detail = orderQueryService.getDetail(id);
    model.addAttribute("order", detail);
    return "orders/detail";
}
~~~

In this example, OrderDetailView is presentation data; the variable model is the Spring MVC container; the string orders/detail is the logical View name. These three concepts relate to one another but are not interchangeable.

## 3. How Does DispatcherServlet Dispatch Requests?

In Spring MVC, DispatcherServlet is the front controller. It receives requests and dispatches them to the appropriate handling components. A simplified flow:

~~~mermaid
flowchart TD
    R[HTTP Request] --> D[DispatcherServlet]
    D --> HM[HandlerMapping]
    HM --> H[Handler / Controller method]
    H --> HA[HandlerAdapter]
    HA --> C[Invoke Controller]
    C --> RV[Return value handling]
    RV -->|View name / ModelAndView| VR[ViewResolver]
    VR --> V[View]
    V --> RESP[HTTP Response]
    RV -->|Response body| MC[HttpMessageConverter]
    MC --> RESP
~~~

Main components:

1. **DispatcherServlet:** receives requests and coordinates processing.
2. **HandlerMapping:** locates the matching handler based on URL, HTTP method, params, headers, and mapping conditions.
3. **HandlerAdapter:** knows how to invoke the located handler. For annotated Controllers, the adapter supports calling methods with Spring MVC annotations.
4. **Return value handling:** interprets the method's return value, such as a View name, ModelAndView, response body, or ResponseEntity.
5. **ViewResolver:** when the result is a logical View name, resolves the matching View.
6. **View:** renders content into the response.
7. **HttpMessageConverter:** reads request bodies or writes response bodies for formats such as JSON, XML, and text when using @RequestBody/@ResponseBody.

This diagram is a high-level flow. Spring also includes interceptors, argument resolvers, exception resolvers, content negotiation, and other extension points.

## 4. How Does HandlerMapping Differ from ViewResolver?

These two components are often confused because both participate in selecting something during a request.

| Component | Question It Answers | Typical Input | Result |
|---|---|---|---|
| HandlerMapping | Which handler processes this request? | URL, method, request conditions | Handler/Controller method |
| ViewResolver | Which View corresponds to this logical View name? | View name and sometimes locale | View object |

For example, the request GET /orders/42 is mapped by HandlerMapping to OrderController.detail. That method returns orders/detail. ViewResolver locates the corresponding template, such as the Thymeleaf template orders/detail.html.

ViewResolver does not select Controllers. Nor does HandlerMapping locate HTML templates.

## 5. Controller Returning a View Name and Using Model

For an HTML page, a Controller typically accepts Model, adds data, and returns the logical View name:

~~~java
@Controller
@RequestMapping("/products")
public class ProductController {

    private final ProductQueryService productQueryService;

    public ProductController(ProductQueryService productQueryService) {
        this.productQueryService = productQueryService;
    }

    @GetMapping
    public String list(Model model) {
        model.addAttribute(
                "products",
                productQueryService.findVisibleProducts()
        );
        return "products/list";
    }
}
~~~

Here:

- @Controller marks a component that handles requests and can return View names.
- Model is the container for presentation data.
- addAttribute("products", ...) creates a model attribute named products.
- return "products/list" returns a logical name, not an absolute file path.

A Thymeleaf template can consume the data:

~~~html
<h1>Product List</h1>
<ul>
    <li th:each="product : ${products}">
        <span th:text="${product.name}">Product name</span>
        <span th:text="${product.price}">0</span>
    </li>
</ul>
~~~

Attribute names must match between Controller and View. If the Controller adds items while the template reads products, the View will not receive the intended data.

## 6. A Logical View Name Is Not a Filename

When the Controller returns:

~~~java
return "products/list";
~~~

the string products/list is a logical name. ViewResolver decides which resource it maps to.

Example with JSP configuration:

~~~java
@Configuration
public class MvcViewConfiguration implements WebMvcConfigurer {

    @Bean
    public InternalResourceViewResolver jspViewResolver() {
        InternalResourceViewResolver resolver =
                new InternalResourceViewResolver();
        resolver.setPrefix("/WEB-INF/views/");
        resolver.setSuffix(".jsp");
        return resolver;
    }
}
~~~

The logical name products/list is combined into /WEB-INF/views/products/list.jsp.

With Spring Boot and Thymeleaf, the starter typically auto-configures ViewResolver by convention. Placing a template at src/main/resources/templates/products/list.html allows the Controller to return products/list without manually creating a resolver.

Do not hardcode prefixes/suffixes in the Controller:

~~~java
// Do not force the Controller to know template file locations
return "/WEB-INF/views/products/list.jsp";
~~~

Keeping View names logical allows switching template engines or resource locations with minimal impact on Controllers.

## 7. What Do ViewResolver and View Do?

ViewResolver receives a logical name and finds a View object. The View is the component that performs rendering.

Examples:

- InternalResourceViewResolver maps View names to JSP or appropriate Servlet resources.
- ThymeleafViewResolver locates Thymeleaf templates and renders them with the model.
- FreeMarkerViewResolver locates FreeMarker templates.
- ContentNegotiatingViewResolver can choose a View based on negotiated media types, typically coordinating with other resolvers.

In applications with multiple resolvers, their order and configuration matter. A resolver that matches View names too broadly or runs ahead of the intended resolver can prevent the right template from being found.

A View typically receives the model map and request/response objects to render. The Controller does not need to read HTML files or concatenate HTML strings manually inside its methods.

## 8. When to Use ModelAndView?

ModelAndView combines a View name and model attributes in a single object:

~~~java
@GetMapping("/orders/{id}/summary")
public ModelAndView summary(@PathVariable long id) {
    OrderSummaryView summary = orderQueryService.getSummary(id);

    ModelAndView result = new ModelAndView("orders/summary");
    result.addObject("summary", summary);
    return result;
}
~~~

Semantically equivalent to using Model and returning String:

~~~java
@GetMapping("/orders/{id}/summary")
public String summary(
        @PathVariable long id,
        Model model
) {
    model.addAttribute("summary", orderQueryService.getSummary(id));
    return "orders/summary";
}
~~~

Choose one style consistently according to project conventions. ModelAndView is helpful when you want to return the View and model as one bundled result; Model plus a View name is often easier to read when the method primarily coordinates data.

ModelAndView is neither a type of View nor a domain model.

## 9. @ModelAttribute Has Two Important Usages

The @ModelAttribute annotation appears both on handler method parameters and on separate methods.

### 9.1. Binding Form Data into an Object

~~~java
public record ProductSearchForm(
        String keyword,
        String category
) {}

@GetMapping("/products/search")
public String search(
        @ModelAttribute("form") ProductSearchForm form,
        Model model
) {
    model.addAttribute(
            "products",
            productQueryService.search(form.keyword(), form.category())
    );
    return "products/search";
}
~~~

Spring binds request parameters into the form object via data binding. For untrusted input, use a request/form DTO containing only fields permitted for binding. Do not bind directly to entities that have internal fields such as role, owner ID, balance, or status.

### 9.2. Adding Shared Data to Model Before Handlers

~~~java
@Controller
@RequestMapping("/products")
public class ProductController {

    @ModelAttribute("categories")
    public List<CategoryOption> categories() {
        return categoryQueryService.findVisibleCategories();
    }

    // Handlers in the controller can use categories.
}
~~~

A method annotated with @ModelAttribute can run before handlers in the Controller to populate data into the model. Avoid putting expensive queries or unnecessary data in shared methods, as they can execute across many requests.

## 10. Validation and BindingResult

Controllers often accept a form DTO with @Valid and BindingResult to check data before calling a use case:

~~~java
public record CreateProductForm(
        @NotBlank @Size(max = 120) String name,
        @NotNull @DecimalMin("0.01") BigDecimal price
) {}

@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateProductForm form,
        BindingResult bindingResult
) {
    if (bindingResult.hasErrors()) {
        return "products/create";
    }

    productCommandService.create(
            new CreateProductCommand(form.name(), form.price())
    );
    return "redirect:/products";
}
~~~

BindingResult must be placed immediately after the validated parameter to receive the corresponding errors. When errors exist, the Controller returns the form View; the template can display field-level errors. When valid, the Controller converts the form into a use case command.

Input validation does not replace business rules. For instance, price greater than 0 may be form validation, whereas the rule that a discontinued product cannot be sold must be checked in the application/domain layer.

## 11. POST-Redirect-GET Flow and RedirectAttributes

After handling a POST successfully, HTML applications typically redirect to GET to prevent users from refreshing the browser and resubmitting the form.

~~~java
@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateOrderForm form,
        BindingResult errors,
        RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        return "orders/create";
    }

    OrderId id = orderCommandService.create(form.toCommand());
    redirect.addFlashAttribute("notice", "Order created.");
    return "redirect:/orders/" + id.value();
}
~~~

RedirectAttributes supports adding query parameters or flash attributes. Flash attributes are typically stored temporarily across a redirect so the subsequent GET page can display a notice.

The redirect: prefix is a special instruction telling Spring to issue a redirect response; it is not an ordinary template name. Similarly, forward: requests an internal Servlet forward. Use redirect for PRG and understand the difference between redirect (client sends a new request) and forward (server forwards within the same request).

## 12. @Controller and @RestController Choose Two Different Response Paths

A crucial part of View mapping is distinguishing controllers that render HTML from controllers that return data directly.

### Controller Rendering a View

~~~java
@Controller
public class AccountPageController {
    @GetMapping("/account")
    public String account(Model model) {
        model.addAttribute("account", accountQueryService.getCurrentAccount());
        return "account/detail";
    }
}
~~~

Spring treats the String as a logical View name. ViewResolver is used to find the View and render it.

### REST Controller Returning JSON

~~~java
@RestController
@RequestMapping("/api/accounts")
public class AccountApiController {
    @GetMapping("/me")
    public AccountResponse currentAccount() {
        return accountQueryService.getCurrentAccountResponse();
    }
}
~~~

@RestController is equivalent to @Controller combined with @ResponseBody. The returned object is written to the HTTP response via HttpMessageConverter—for instance, Jackson serializing a DTO into JSON. No template lookup via ViewResolver happens for this response body.

You can use @ResponseBody on a single method inside a @Controller if only that method returns data directly:

~~~java
@Controller
public class ProductController {
    @ResponseBody
    @GetMapping("/api/products/{id}")
    public ProductResponse apiDetail(@PathVariable String id) {
        return productQueryService.getResponse(id);
    }
}
~~~

## 13. ViewResolver Does Not Handle JSON Serialization

Two response paths must be distinguished:

| Case | Primary Mechanism | Outcome |
|---|---|---|
| @Controller returns View name | ViewResolver then View | Renders HTML/template |
| ModelAndView with View name | ViewResolver then View | Renders View with model |
| @ResponseBody returns DTO | HttpMessageConverter | JSON/XML/text per converter |
| @RestController returns DTO | HttpMessageConverter | JSON/XML/text per converter |
| Returning ResponseEntity<DTO> | HttpMessageConverter plus status/headers | HTTP response body and metadata |

API example:

~~~java
@GetMapping("/api/orders/{id}")
public ResponseEntity<OrderResponse> detail(@PathVariable long id) {
    OrderResponse response = orderQueryService.getResponse(id);
    return ResponseEntity.ok(response);
}
~~~

ResponseEntity lets you control status and headers. It does not ask ViewResolver to find a template.

If a method returns String inside @RestController, that String is usually a text response body, not a View name. Conversely, a String in @Controller without @ResponseBody is usually treated as a View name. Read the annotations and return type together.

## 14. Content Negotiation and Representation Selection

An application may serve multiple representations, such as HTML for browsers and JSON for API clients. Spring MVC provides content negotiation mechanisms based on request headers and application configuration.

Participating components may include:

- Accept header from the client.
- produces on @RequestMapping.
- HttpMessageConverter for response bodies.
- ContentNegotiatingViewResolver when the application uses multiple View types.

Example routes distinguishing representations:

~~~java
@GetMapping(value = "/orders/{id}", produces = MediaType.TEXT_HTML_VALUE)
public String htmlDetail(@PathVariable long id, Model model) {
    model.addAttribute("order", orderQueryService.getDetail(id));
    return "orders/detail";
}

@GetMapping(value = "/orders/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
@ResponseBody
public OrderResponse jsonDetail(@PathVariable long id) {
    return orderQueryService.getResponse(id);
}
~~~

Two handlers share a path but differ in media type conditions. In real projects, verify routes are unambiguous and define behavior when clients omit Accept or send an incompatible Accept header.

Do not use content negotiation merely to hide differences between an HTML page and an API if the two responses have different security, validation, or versioning needs. Separate /api/... routes can be used when that makes the contract clearer.

## 15. Model Attributes Can Be Auto-Named

When adding an object via model.addAttribute(object) without passing a name, Spring can infer the name from the data type or attribute naming conventions. While convenient, explicit naming is usually easier to read and more stable:

~~~java
model.addAttribute("products", productList);
~~~

Attribute names are part of the contract between Controller and View. When a template uses a fixed name, favor explicit naming so changing a data type does not alter the inferred name.

## 16. Do Not Put Persistence Entities Directly into the View Unnecessarily

A Controller can add a JPA entity to the Model, but doing so can couple the View to persistence structure:

- Templates may access lazy relationships and trigger unexpected queries.
- Views may cause N+1 queries.
- Internal fields may be rendered unintentionally.
- Entity mapping changes can affect templates.
- Rendering after a transaction closes can cause LazyInitializationException.

Prefer DTOs/View Models containing only the data to display:

~~~java
public record ProductRowView(
        String code,
        String name,
        String categoryName,
        String formattedPrice
) {}
~~~

A query service can fetch data via projection or appropriate mapping and return List<ProductRowView>. The Controller simply places that list into Model.

## 17. Views Should Not Access the Database or Enforce Authorization

A template can use conditions to show or hide UI elements, but hiding a button does not protect the endpoint. Authorization must be checked in the appropriate security layer and application/service layer.

Likewise, a View should not invoke repositories to fetch data itself. When a View accesses persistence:

- Presentation and querying responsibilities get mixed.
- Performance becomes unpredictable.
- Templates become hard to test in isolation.
- Data access permissions can be bypassed.

The Controller or query service prepares an authorized model. The View simply displays the necessary fields. Hiding an action button in a template improves UX; it is not a security boundary.

## 18. Testing Controller and View Mapping

Spring MVC Test with MockMvc can verify Controllers without starting a real server.

Example verifying View name and model:

~~~java
@WebMvcTest(ProductController.class)
class ProductControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    ProductQueryService productQueryService;

    @Test
    void listUsesTheExpectedViewAndModelAttribute() throws Exception {
        given(productQueryService.findVisibleProducts())
                .willReturn(List.of(
                        new ProductRowView(
                                "P-1", "Keyboard", "Accessories", "500.000"
                        )
                ));

        mockMvc.perform(get("/products"))
                .andExpect(status().isOk())
                .andExpect(view().name("products/list"))
                .andExpect(model().attributeExists("products"));
    }
}
~~~

This test verifies that the Controller returns the right View name and attribute. It does not prove the template file actually renders cleanly. To test templates, add rendering/integration tests suited to the template engine in use.

### 18.1. Testing APIs Without ViewResolver

~~~java
@WebMvcTest(AccountApiController.class)
class AccountApiControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    AccountQueryService accountQueryService;

    @Test
    void apiReturnsJsonBody() throws Exception {
        given(accountQueryService.getCurrentAccountResponse())
                .willReturn(new AccountResponse("An", "an@example.test"));

        mockMvc.perform(get("/api/accounts/me")
                        .accept(MediaType.APPLICATION_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON
                ))
                .andExpect(jsonPath("$.displayName").value("An"));
    }
}
~~~

This test verifies the JSON response against the contract. No View name assertion is needed because the method uses @RestController and the response body is written via a message converter.

## 19. Common Mistakes Configuring Controller, Model, and ViewResolver

### Returning the Wrong View Name

The Controller returns product/list while the actual template is at products/list.html. ViewResolver cannot find the resource and the application may report a rendering error. Align logical names with template structure.

### Thinking String Is Always a Response Body

In @Controller, String is usually a View name. In @RestController or a method with @ResponseBody, String is a body. Check annotations before assuming.

### Thinking ViewResolver Handles JSON

JSON is serialized via HttpMessageConverter. ViewResolver is for finding a View from a logical name.

### Putting Full Entities into Model

This can expose internal fields, trigger lazy loading, and cause unwanted queries. Prefer View Models/DTOs.

### Placing Data in Model While the Template Reads Another Name

Model attribute names are a contract. Use explicit names and test model attributes.

### Misplacing BindingResult

BindingResult must stand immediately after the validated parameter so Spring associates errors with the right object.

### Using @ModelAttribute on Entities with Many Fields

Data binding can let clients modify unintended fields. Use field-restricted form DTOs and enforce authorization in the application layer.

### Putting Heavy Queries in Shared @ModelAttribute Methods

Such methods can run before multiple handlers. Only populate data genuinely needed across related Views and consider query cost.

### Confusing Redirect with View Rendering

redirect:/orders tells the browser to send a new request. It does not render a template named redirect:/orders.

## 20. Procedure for Tracing a Request When a View Fails to Display Properly

When a page fails to render or misses data, inspect in order:

1. **Route:** Did HandlerMapping map the request to the right Controller method?
2. **Binding:** Were path/query/form parameters bound properly?
3. **Controller:** Was the method invoked and did it populate required model attributes?
4. **View name:** Did the method return the right logical name?
5. **ViewResolver:** Which resolver processed that name, and are prefix/suffix and template location right?
6. **View rendering:** Does the template have syntax errors or invalid attribute accesses?
7. **Response:** Are status, content type, and response body correct?

If the endpoint is an API, inspect whether the method has @ResponseBody/@RestController, the Accept header, and HttpMessageConverter instead of searching for templates. Branching this way avoids wasting time tweaking ViewResolver for a response that is actually being serialized as JSON.

## 21. Checklist for Reviewing Controller, Model, and ViewResolver

- [ ] Controller focuses on HTTP, binding, validation, and calling use cases.
- [ ] Business rules are not placed in Controllers or templates.
- [ ] Domain Model, View Model, and org.springframework.ui.Model are distinguished.
- [ ] Model attributes have clear names aligned with templates.
- [ ] Controllers return logical View names instead of concrete file paths.
- [ ] HandlerMapping is understood as the component locating Controllers/handlers.
- [ ] ViewResolver is understood as the component resolving Views from logical names.
- [ ] Views only present data and do not access repositories directly.
- [ ] View Models/DTOs restrict displayed data.
- [ ] @ModelAttribute is used properly for binding or shared data.
- [ ] BindingResult is placed immediately after the validated parameter.
- [ ] Redirects and PRG are used properly for POST forms where appropriate.
- [ ] @Controller is distinguished from @RestController and @ResponseBody.
- [ ] JSON is understood to be written via HttpMessageConverter, not ViewResolver.
- [ ] Tests exist for View names, model attributes, and API responses.
- [ ] Template rendering tests exist when UI depends on a template engine.

## Conclusion

In Spring MVC, the Controller receives and coordinates requests; org.springframework.ui.Model carries presentation data; ViewResolver maps logical View names to View objects; and the View renders the content. Domain Model and View Model are data concepts distinct from Spring UI Model. DispatcherServlet, HandlerMapping, and HandlerAdapter handle routing and handler invocation, while HttpMessageConverter writes response bodies for @ResponseBody and @RestController. Mastering these boundaries keeps Controllers independent of template paths, Views free from persistence access, and JSON APIs clearly separated from HTML rendering flows.

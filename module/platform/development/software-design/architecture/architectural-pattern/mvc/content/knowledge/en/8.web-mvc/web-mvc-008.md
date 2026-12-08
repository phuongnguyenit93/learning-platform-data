# View Resolution and Server-Side HTML Rendering

In a web MVC application, the Controller usually does not generate all the HTML itself. Instead, the Controller processes the request, prepares data for the UI, and returns a logical View name. The framework uses a View resolution mechanism to find the corresponding template or presentation component, then renders HTML using data in the Model and sends the response back to the browser.

This process is called View resolution and server-side rendering (SSR). It establishes a boundary between request processing, business data, and presentation. The Controller decides which page to show; the `ViewResolver` figures out how to construct the page; the template engine combines the template with data to produce HTML.

## 1. What Are View Resolution and Server-Side Rendering?

### 1.1. View Resolution

View resolution is the process of turning a logical View name or response control directive into a `View` object capable of performing presentation.

For example, a Controller might return:

```java
return "orders/detail";
```

The string `orders/detail` is a logical name. It is not necessarily a direct file path. `ViewResolver` consults configuration to locate a matching View, such as a template named `orders/detail.html`, or a View implemented with JSP, Thymeleaf, or another technology.

The benefit of logical names is that the Controller does not depend on the physical location of templates. You can change the template folder, prefix, suffix, or presentation technology through configuration without modifying every Controller.

### 1.2. Server-Side HTML Rendering

Server-side rendering is an approach where the server produces the full HTML—or most of the HTML—for a request and sends that content to the browser.

For example:

1. The user navigates to `GET /orders/123`.
2. The Controller calls a Service to retrieve order information.
3. The Controller puts the necessary data into the Model.
4. The Controller returns the View name `orders/detail`.
5. The framework resolves the View and invokes the template engine.
6. The template engine combines the template with Model data to produce HTML.
7. The server sends the HTML along with status code and headers.
8. The browser parses the HTML and displays the page.

The browser can still execute JavaScript to handle interactions after the page loads. SSR only describes how the initial HTML is generated; it does not mean the application uses no JavaScript.

### 1.3. How SSR Differs from Returning JSON to a Frontend

| Response Style | Server Returns | UI Construction |
|---|---|---|
| Server-side rendering | Rendered HTML | Template engine on the server |
| JSON API | JSON data | Browser-side frontend or another application |
| Hybrid | Initial HTML plus data/APIs for further interaction | Combination of server and frontend |

The same business logic can serve both HTML pages and JSON APIs. Both response types can share Services and business Models, while their output contracts differ.

## 2. Roles of Components in the Rendering Process

### 2.1. DispatcherServlet and the Router

In Spring MVC, `DispatcherServlet` is the front controller that receives requests and dispatches them to appropriate handlers. `HandlerMapping` locates the Controller/action by URL, HTTP method, and mapping configuration. `HandlerAdapter` invokes the matching handler method.

Other frameworks may use different names and structures, but typically still have a central coordinator receiving requests and selecting handlers.

### 2.2. Controller

The Controller receives the request, invokes the appropriate processing layers, and decides the response type. For HTML pages, a Controller typically:

- Reads path variables, query parameters, and request data.
- Calls Services to retrieve data.
- Selects attributes to supply to the View.
- Puts data into the Model.
- Returns a logical View name or a navigation result.

A Controller should not manually concatenate HTML strings or embed complex database queries. Doing so mixes request handling and presentation together.

### 2.3. Model Used to Pass Data to the View

In Spring MVC, `org.springframework.ui.Model` is a container of attributes that the View can access when rendering.

Example:

```java
model.addAttribute("order", orderView);
model.addAttribute("pageTitle", "Order Details");
```

Distinguish the framework's `Model` from the Domain Model. The Domain Model describes business state and rules; `Model` in a Controller method is merely a mechanism for passing data to the View.

Place DTOs or ViewModels with restricted display fields into the Model. Never pass full Entities containing internal data, lazy relationships, or sensitive fields into a template.

### 2.4. ViewResolver

`ViewResolver` takes a logical View name and locates a matching `View`. In Spring MVC, one or more `ViewResolver`s can be configured. If multiple resolvers exist, priority ordering and whether a resolver handles a given View name must be configured clearly.

For example, one resolver might look up Thymeleaf templates while another handles JSP. When one resolver cannot handle a View name, the framework can try the next resolver depending on configuration.

### 2.5. Template Engine and View

The template engine reads the template, evaluates expressions, iterates over lists, applies conditionals, and generates HTML content.

Common technologies include:

- **Thymeleaf:** commonly integrated with Spring MVC, supporting expressions and `th:*` attributes.
- **JSP/JSTL:** a longstanding server-page technology in the Java ecosystem.
- **FreeMarker:** a general-purpose template engine usable for HTML and other text formats.
- **Mustache:** a template engine built around simple syntax and logic-less templates.

A View is the component that executes rendering. A template engine supplies the language and processing engine for templates; the two concepts are often mentioned together though they are not strictly identical.

## 3. View Resolution and Rendering Flow

The diagram below illustrates the common flow in Spring MVC when a Controller returns a View name:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant D as DispatcherServlet
    participant C as Controller
    participant S as Service
    participant R as ViewResolver
    participant T as Template Engine
    participant V as View

    U->>B: Open detail page
    B->>D: HTTP GET /orders/123
    D->>C: Invoke matching handler
    C->>S: Fetch order data
    S-->>C: DTO/ViewModel
    C->>C: Populate Model with data
    C-->>D: View name orders/detail
    D->>R: Resolve View name
    R-->>D: View object
    D->>V: Render with Model
    V->>T: Process template
    T-->>V: HTML
    V-->>D: HTML content
    D-->>B: HTTP response
    B-->>U: Display page
```

The flow may also include interceptors, filters, exception resolvers, content negotiation, or security components. The diagram focuses on the HTML View branch to clarify the roles of `ViewResolver` and the template engine.

### 3.1. Controller Returns Logical View Name

In a `@Controller` class, a method returning `String` is usually interpreted as a logical View name if `@ResponseBody` is absent and no other handling mechanism applies.

```java
@Controller
@RequestMapping("/orders")
public class OrderPageController {

    private final OrderQueryService orderQueryService;

    public OrderPageController(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable UUID id, Model model) {
        OrderDetailView order = orderQueryService.getDetail(id);

        model.addAttribute("order", order);
        model.addAttribute("pageTitle", "Order Details");

        return "orders/detail";
    }
}
```

The Controller returns the logical name `orders/detail`. The framework uses the `ViewResolver` configuration to locate the matching template.

### 3.2. ViewResolver Locates the Template

With Thymeleaf, Spring typically integrates a `ThymeleafViewResolver` together with a `SpringTemplateEngine` and a template resolver. Configuration can specify the template directory, file suffix, caching mode, and encoding.

Illustrative configuration example:

```yaml
spring:
  thymeleaf:
    prefix: classpath:/templates/
    suffix: .html
    mode: HTML
    encoding: UTF-8
```

With this configuration, the logical name `orders/detail` typically maps to the template:

```text
src/main/resources/templates/orders/detail.html
```

This is a common Spring Boot convention when using Thymeleaf; a project can customize the prefix, suffix, or template organization.

### 3.3. Template Engine Renders HTML

A Thymeleaf template can access attributes in the Model:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8" />
  <title th:text="${pageTitle}">Order Details</title>
</head>
<body>
  <main>
    <h1 th:text="${pageTitle}">Order Details</h1>

    <dl>
      <dt>Order Code</dt>
      <dd th:text="${order.orderNumber}">ORD-001</dd>

      <dt>Status</dt>
      <dd th:text="${order.statusLabel}">Confirmed</dd>

      <dt>Total</dt>
      <dd th:text="${order.totalText}">1,000,000 VND</dd>
    </dl>
  </main>
</body>
</html>
```

The template defines structure and presentation. Expressions like `${order.orderNumber}` read data from the Model. The `th:text` attribute replaces element text with the corresponding value and escapes text by default.

Templates should not query databases, enforce access permissions, or execute business rules. Those responsibilities belong to server-side processing layers.

## 4. Configuring and Selecting ViewResolvers

### 4.1. Logical View Name and Template Path

A logical View name is the identifier returned by the Controller. A template path is the physical location or resource identifier used by the resolver to load content.

Example:

| Component | Value |
|---|---|
| Logical View name | `orders/detail` |
| Prefix | `classpath:/templates/` |
| Suffix | `.html` |
| Template | `classpath:/templates/orders/detail.html` |

Decoupling logical names from physical paths keeps Controllers independent of directory layouts. If you switch View technologies, configuration and templates can change without rewriting business flows.

### 4.2. Multiple ViewResolvers

An application may require multiple presentation mechanisms, such as:

- Thymeleaf for HTML pages.
- JSP for a legacy area.
- `RedirectView` for navigation.
- Views generating files or specialized content.

When multiple resolvers exist, pay attention to ordering. A higher-priority resolver may claim a View name before another resolver. Unclear configuration can cause the wrong View to be chosen or templates not to be found.

Do not add multiple resolvers if the application uses only one View technology. Simpler configuration is easier to understand and maintain.

### 4.3. ViewResolver and Content Negotiation

Content negotiation determines the appropriate representation based on the request, often considering the `Accept` header, resource type, and application configuration.

For example, an endpoint might return HTML for browsers and JSON for API clients. However, in Spring MVC, choosing between HTML and JSON is usually expressed explicitly through handler types and message converters:

- A `@Controller` method returning a View name triggers View resolution.
- A method with `@ResponseBody` returns data for `HttpMessageConverter` to serialize.
- `@RestController` equals `@Controller` combined with class-level `@ResponseBody`.

Do not assume every response passes through `ViewResolver`. JSON APIs typically use message converters rather than rendering HTML templates.

Example:

```java
@Controller
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public String page(@PathVariable UUID id, Model model) {
        model.addAttribute("order", orderQueryService.getDetail(id));
        return "orders/detail";
    }

    @GetMapping("/{id}/data")
    @ResponseBody
    public OrderDetailView data(@PathVariable UUID id) {
        return orderQueryService.getDetail(id);
    }
}
```

Both handlers can share the same Service while having different response contracts: one returns an HTML page, and the other returns data serializable to JSON.

## 5. Passing Data from Controller to View

### 5.1. Using Model and ModelAndView

Spring MVC lets you pass data using a `Model` parameter:

```java
@GetMapping
public String list(Model model) {
    model.addAttribute("orders", orderQueryService.findRecent());
    return "orders/list";
}
```

Or return `ModelAndView` when bundling the View name and data in one object:

```java
@GetMapping("/recent")
public ModelAndView recent() {
    ModelAndView result = new ModelAndView("orders/list");
    result.addObject("orders", orderQueryService.findRecent());
    return result;
}
```

Both approaches support View resolution and rendering. Choose one consistent style based on project conventions.

### 5.2. Using DTO/ViewModel Instead of Passing Entities Directly

A ViewModel can hold strictly the fields the page needs:

```java
public record OrderDetailView(
    String orderNumber,
    String customerName,
    String statusLabel,
    String createdAtText,
    String totalText
) {}
```

A ViewModel can hold preformatted strings for the UI. However, data used for calculations or business checks must remain in typed domain data, never parsed back from presentation strings.

Never include internal information such as passwords, tokens, private staff notes, or unrelated personal data in the View's Model.

### 5.3. Model Attributes and Attribute Naming

Attribute names should be clear and consistent:

```java
model.addAttribute("order", orderView);
model.addAttribute("canCancel", permissions.canCancel());
model.addAttribute("pageTitle", "Order Details");
```

The template can use these attributes for display or to decide whether a UI element should appear. The `canCancel` flag only helps render the UI properly; any cancel request must still check permissions and business preconditions on the server.

## 6. Layouts, Fragments, and Template Reuse

An application typically has many pages sharing headers, navigation, footers, alerts, or repeated UI widgets. Template engines support layouts and fragments to avoid duplicating markup.

### 6.1. Fragments in Thymeleaf

Example of creating a header fragment:

```html
<!-- templates/fragments/header.html -->
<header th:fragment="siteHeader">
  <a th:href="@{/}">Home</a>
  <nav>
    <a th:href="@{/orders}">Orders</a>
    <a th:href="@{/profile}">Account</a>
  </nav>
</header>
```

Page using the fragment:

```html
<body>
  <div th:replace="~{fragments/header :: siteHeader}"></div>

  <main>
    <h1 th:text="${pageTitle}">Page</h1>
  </main>
</body>
```

Fragments allow updating shared components in one place. Keep fragments focused; if a fragment takes too many parameters or contains heavy conditional logic, split it into smaller parts with clear responsibilities.

### 6.2. Shared Layouts

A layout typically defines the overall page structure, while page-specific content is inserted into a content region. Depending on the template engine, you can use layout dialects, decorators, or include/fragment mechanisms.

Standardize across pages:

- Common HTML structure.
- Placement of headings and main content.
- Notification/alert display areas.
- Navigation components.
- How CSS and JavaScript are loaded.
- Locale context and the `lang` attribute.

Do not copy-paste full headers/footers into every page, as small changes will require updating many files.

## 7. Redirect, Forward, and Post/Redirect/Get

Not every Controller return value is a template name.

### 7.1. Redirect

A redirect asks the browser to send a new request to another URL. In Spring MVC, View names prefixed with `redirect:` are typically handled as redirects:

```java
@PostMapping
public String create(@Valid @ModelAttribute OrderForm form,
                     RedirectAttributes redirectAttributes) {
    UUID id = orderCommandService.create(form);
    redirectAttributes.addFlashAttribute(
        "notice", "Order created."
    );
    return "redirect:/orders/" + id;
}
```

Redirects usually generate a 3xx response with a `Location` header. The browser then issues a new request to the target URL.

### 7.2. Forward

A forward transfers the request internally within the server. The browser does not necessarily know the target internal URL. Forwarding is occasionally used for internal dispatch cases, though in modern Spring MVC applications returning a logical View name is usually clearer for template rendering.

### 7.3. Post/Redirect/Get

After handling a POST successfully, an application can redirect to a GET page. This pattern is called Post/Redirect/Get (PRG).

Benefits:

- Refreshing the page does not resubmit the previous POST.
- The final URL represents the resource or result page.
- Users can bookmark or share the GET URL where appropriate.
- Flash attributes can carry short notices across the redirect.

PRG does not replace idempotency or duplicate-submission prevention on the server. Users can still click submit multiple times or clients can retry requests; critical write operations need appropriate business safeguards.

## 8. Error Handling During Resolution and Rendering

Errors can occur at multiple stages:

- Template not found or invalid View name.
- Template expression referencing a non-existent attribute.
- Invalid input data.
- Service or Repository throwing an error.
- Template engine encountering syntax errors or failing to render.
- Client disconnecting while the server is writing the response.

Applications should distinguish expected business errors from technical errors. For instance, an order not found can map to `404`; template errors or unexpected server errors should be logged and return a generic error page.

In Spring MVC, `@ControllerAdvice` with `@ExceptionHandler` can centralize exception handling:

```java
@ControllerAdvice
public class WebExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ModelAndView handleNotFound(OrderNotFoundException exception) {
        ModelAndView result = new ModelAndView("errors/404");
        result.setStatus(HttpStatus.NOT_FOUND);
        return result;
    }
}
```

This is an abbreviated example. Error pages should avoid displaying stack traces, SQL statements, internal paths, or configuration details. A reference code can be shown so users can report it to support while server logs store controlled technical details.

## 9. Security When Rendering HTML

HTML rendering is a critical boundary between server data and the browser. Dynamic data can contain user-supplied content, so it must be protected contextually.

### 9.1. Output Escaping

With Thymeleaf, use `th:text` to display escaped text:

```html
<p th:text="${comment.content}">Comment content</p>
```

Do not use `th:utext` for untrusted user content, as it interprets content as HTML and can lead to XSS.

Escaping must match context: HTML text, HTML attributes, URLs, JavaScript, and CSS each have different rules. Never manually replace a few characters with string operations and assume it provides adequate protection.

### 9.2. CSRF for Data-Modifying Forms

For applications using cookies/sessions for authentication, `POST`/`PUT`/`DELETE` forms must be protected against Cross-Site Request Forgery using the framework's mechanism.

Spring Security can provide CSRF tokens to templates. Integration details depend on version and security configuration; ensure tokens are included in forms or appropriate headers when sending JavaScript requests.

### 9.3. Do Not Rely on Views for Authorization

A template can hide a "Cancel order" button if the user lacks permission. However, the Controller or Service must still check permissions every time a cancel request arrives. Hiding UI elements is not access control.

### 9.4. Additional Measures

- Set `Content-Type: text/html; charset=UTF-8` appropriately for HTML responses.
- Use Content Security Policy where suited to the application structure.
- Never inject untrusted data directly into inline scripts.
- Never put secrets in HTML, template comments, or `data-*` attributes.
- Configure appropriate caching for pages containing private data.

## 10. Locale, Content, and Page States

Views often need to display dates, times, numbers, currency, and messages in the user's language. Controllers or middleware can determine Locale and timezone; Views or presentation mappers use them for formatting.

Business data should retain strongly typed values. For example, store timestamps as `Instant`, money as `BigDecimal` plus currency code, and statuses as enums or stable codes. Only convert to display strings when preparing presentation.

Beyond main content, a page typically has several states:

- Loading or waiting for data during async interactions.
- Populated with data.
- Empty list.
- Resource not found.
- Insufficient permissions.
- Temporary or system error.

With SSR, the server usually renders the initial state. JavaScript may subsequently update UI regions. Avoid creating two unsynchronized sources of truth that cause server-rendered and client-rendered content to diverge without clear rules.

## 11. View Performance and Caching

### 11.1. Template Caching

Template engines can cache parsed templates to avoid re-reading and re-parsing files on every request. Development environments may disable caching to see edits quickly; production environments usually enable caching with appropriate configuration.

Template caching differs from data caching. Template caching stores presentation structure; data caching stores query results or responses. The two cache types have different expiration rules and risks.

### 11.2. Avoid Rendering Excessive Data

Do not dump thousands of records onto a single HTML page. Paginate, restrict fields, query projections, and render only what the user needs to see.

If a page has many sections, consider fragments or separate endpoints to load a UI region after the initial page renders.

### 11.3. HTTP Caching

HTML responses can use `ETag`, `Last-Modified`, or `Cache-Control` to reduce transfer when content permits. Personalized pages or pages with sensitive data require strict cache policies. Never mark pages with private data as public just to improve cache hit rates.

### 11.4. SSR and User Experience

SSR can allow initial content to appear quickly, assist crawlers, and reduce initial client-side UI assembly overhead. However, SSR does not guarantee performance on its own: slow queries, complex templates, or over-fetching data will still slow responses down.

Measure request processing time, data queries, template rendering time, HTML size, and additional assets loaded by the browser.

## 12. Common Mistakes

### Returning a View Name Without a Matching Template

An incorrect logical name, wrong prefix/suffix, or misplaced template file prevents the framework from finding the View. Check the View name and resolver configuration.

### Confusing View Names with URLs

`orders/detail` is a logical name used for View resolution; it is not necessarily the page's URL. URLs are defined by Controller mappings and redirects if any.

### Using @RestController While Expecting a Template to Render

`@RestController` writes response content via message converters. To render an HTML View by logical name, use `@Controller` without `@ResponseBody` on the method.

### Passing Entities Directly into Templates

Entities can expose unneeded data, trigger lazy queries, or cause serialization cycles. Use DTOs/ViewModels designed for screens.

### Putting Business Logic Inside Templates

Templates should focus on presentation and simple display conditions. Rules such as whether a user can cancel an order or whether an order is refundable must be enforced on the server.

### Failing to Escape Dynamic Data

Rendering user input as raw HTML can lead to XSS. Use default escaping mechanisms and allow only controlled HTML sanitized under an explicit policy.

### Using Redirects Without Preserving Needed Messages or State

Redirects start a new request, so Model data from the previous request does not persist automatically. Use flash attributes for short notices; durable data must be reloaded from an authoritative source.

### Disabling Template Caching in Production Without Reason

Re-parsing templates repeatedly increases processing overhead. Choose cache settings based on environment and deployment mode.

## 13. Testing View Resolution and SSR

Tests should cover both that the Controller chooses the right View and that content renders accurately.

| Test Level | What to Verify |
|---|---|
| Controller test | Request matches route, Controller returns View name and populates expected Model attributes |
| View/template test | Template resolves, expressions and fragments render properly |
| Integration test | `ViewResolver` and template engine work with real configuration |
| Security test | Dynamic content is escaped, access permissions and CSRF are enforced |
| HTTP test | Status, `Content-Type`, redirects, and cache headers are correct |
| UI/E2E test | Browser displays content, empty states, errors, and navigation properly |

Example cases to test:

- Controller returns `orders/detail` and the matching template is found.
- Model contains `order` and `pageTitle` attributes.
- Non-existent order returns an error page with status 404.
- Comment content containing malicious HTML strings renders as escaped plain text.
- Successful POST redirects to GET and flash message displays once.
- Private pages are not publicly cached.
- Missing or malformed templates trigger logged errors without leaking internal details.

In Spring MVC, `MockMvc` can verify routes, statuses, models, and View names. To verify actual rendered HTML, configure the template engine in the test context or run appropriate integration/UI tests; asserting only the View name does not prove the template renders without errors.

## 14. Checklist for Implementing View Resolution and SSR

1. Controller returns clear and consistent logical View names.
2. `ViewResolver` is configured with the right prefix, suffix, priority order, and template technology.
3. Templates exist where the resolver can locate them.
4. Model contains only DTOs/ViewModels with necessary fields.
5. Templates focus on presentation, not querying data or making business decisions.
6. HTML is contextually escaped; special HTML content is sanitized.
7. Redirect, forward, and PRG are used appropriately.
8. Resolution or rendering errors map to appropriate responses.
9. Locale, timezone, and UI states are handled consistently.
10. Template caching and HTTP caching suit the environment, especially for private data.
11. Tests cover Controllers, `ViewResolver`, templates, security, and HTTP responses.

## Conclusion

View resolution and server-side HTML rendering bridge request processing outcomes and the interface users see. The Controller supplies a logical View name and Model data; `ViewResolver` locates the matching View; the template engine combines the template with data to generate HTML; and the framework sends the response to the browser. With explicit data contracts, consistent resolution configuration, presentation-focused templates, and properly protected output, a web MVC application can deliver maintainable, secure, and effective user interfaces.

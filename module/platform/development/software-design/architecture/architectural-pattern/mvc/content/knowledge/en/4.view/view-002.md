# Receiving Presentation Data and Generating UI Output

In the **MODEL_VIEW_CONTROLLER** module, the View handles the presentation layer of a web application. The View receives prepared data, organizes it into understandable content, and generates UI output that users can read or interact with. The output is usually HTML sent to the browser; for client-side UIs, it can be a component tree rendered onto the screen.

For the View to do this well, input data needs a clear contract. The View needs to know the order number, status label, formatted total, and list of line items; the View does not need to know which tables the data came from or how total calculation rules are implemented. This separation keeps the presentation layer easy to change, easy to test, and loosely coupled to business logic.

## 1. What Data Does the View Receive?

The View receives the information needed to represent a screen or UI region. In a server-side MVC application, the Controller typically places data into the request model and selects the corresponding template. In an application with a separate frontend, an API returns data according to a contract and UI components receive it via props or state.

For example, an order detail page might need:

- Order number and order timestamp.
- User-friendly status label.
- Product list, quantities, and line subtotals.
- Total amount formatted by currency.
- Messages or errors to display.
- Information needed to construct links or subsequent forms.

The View usually receives a **view model** (presentation data model) or a response DTO. This object contains data selected and transformed into a form suited for the UI.

~~~java
public record OrderDetailViewModel(
        String orderNumber,
        String placedAtLabel,
        String statusLabel,
        List<OrderLineViewModel> lines,
        String totalLabel
) {}

public record OrderLineViewModel(
        String productName,
        String quantityLabel,
        String subtotalLabel
) {}
~~~

Fields such as **statusLabel** and **totalLabel** already express presentation formatting. The template does not have to infer the meaning of status codes or compute money amounts from entities. Depending on the project, formatting may live in a mapper, presenter, or presentation service; what matters is that the View has a stable and clear input contract.

## 2. Distinguishing Business Data from Presentation Data

The business model represents the concepts and rules of the application. The view model represents what a screen needs to display. The two structures may share some information, yet their purposes differ.

| Business data | Presentation data |
| --- | --- |
| **OrderStatus.CONFIRMED** | **statusLabel = "Confirmed"** |
| Monetary value with amount and currency | **totalLabel = "1,250,000 ₫"** |
| Order timestamp as **Instant** | **placedAtLabel = "19/11/2026 14:30"** in the chosen time zone |
| Customer ID | Customer name permitted for display |
| List of **OrderLine** | Rows containing product name, quantity, and subtotal for display |

Do not pass an entire persistence entity into a template just because it happens to be available. An entity may contain foreign keys, internal flags, sensitive data, or lazy-loaded relationships. A view model helps restrict which fields may be displayed, preventing database structure from dictating UI structure.

Not every screen needs its own dedicated view model class. For simple pages, a DTO may suffice. Create a dedicated structure when it clarifies the contract, removes excess data, or decouples the UI from Model changes.

## 3. Data Flow from Request to UI

When a user opens an order detail page, a common flow in server-side MVC proceeds as follows:

1. The browser sends a **GET /orders/{id}** request.
2. The Controller receives the request, checks parameters, and calls the appropriate use case or query service.
3. The application layer fetches business data and transforms it into a view model for the detail page.
4. The Controller places the view model into the request model and selects the **orders/detail** template.
5. The View reads the provided fields and produces HTML according to the UI structure.
6. The framework sends the HTML to the browser; the browser parses the HTML, applies CSS, and runs any needed JavaScript to display the page.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant C as Controller
    participant A as Application Service
    participant M as Model / Data Source
    participant V as View Template
    User->>Browser: Open order detail page
    Browser->>C: GET /orders/{id}
    C->>A: Request presentation data
    A->>M: Fetch order data
    M-->>A: Business data
    A-->>C: OrderDetailViewModel
    C->>V: Select template and pass data
    V-->>Browser: Rendered HTML
    Browser-->>User: Display page
~~~

This is a common organization approach. Depending on the framework, conversion to a view model can reside in the Controller, application service, or presenter. Regardless of placement, the View should receive exactly the data it needs to present and not freely query arbitrary data sources itself.

## 4. How Does the View Generate Output?

The View uses input data to construct the UI structure. In server-side MVC, a template engine combines an HTML template with request data to produce complete HTML. In frontend components, the framework combines props and state to build a UI tree and updates the DOM.

Example Controller in Spring MVC:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderPageController {
    private final OrderPageQuery orderPageQuery;

    public OrderPageController(OrderPageQuery orderPageQuery) {
        this.orderPageQuery = orderPageQuery;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable String id, Model model) {
        OrderDetailViewModel page = orderPageQuery.getDetail(id);
        model.addAttribute("page", page);
        return "orders/detail";
    }
}
~~~

The Controller provides the **page** attribute and returns the template name. A Thymeleaf template uses that data to generate HTML:

~~~html
<main>
  <h1>Order <span th:text="${page.orderNumber}">ORD-001</span></h1>
  <p>
    Status:
    <span th:text="${page.statusLabel}">Processing</span>
  </p>

  <ul>
    <li th:each="line : ${page.lines}">
      <span th:text="${line.productName}">Product name</span>
      <span th:text="${line.quantityLabel}">2</span>
      <span th:text="${line.subtotalLabel}">100,000 ₫</span>
    </li>
  </ul>

  <p>
    Total:
    <strong th:text="${page.totalLabel}">100,000 ₫</strong>
  </p>
</main>
~~~

The **th:text** expressions insert values as text content, and Thymeleaf performs HTML escaping by default. When using another template engine, make sure you understand its escaping mechanism. Never concatenate untrusted data directly into HTML.

## 5. View Handling Display States

A good UI needs to represent multiple states of the same feature. The View does not only display cases where full data is present.

| State | What the user needs to see | Example |
| --- | --- | --- |
| With data | Primary content and valid actions | Order detail page with product line items |
| Empty | Explanation of why there is no content and suggested next step | “You have no orders yet” with a shopping link |
| Loading | Indication that the operation is in progress | Spinner or loading message in client UI |
| Error | Actionable message without leaking internal details | “Unable to load order. Please try again.” |
| Unauthorized or not found | Result matching the server response | Not-found page or access-denied message |

With server-side rendering, the Controller typically selects a response or template matching the processing outcome. The View presents the supplied state. With client UIs, components can derive loading and error states from client state and render accordingly.

For example, a template can render an empty list:

~~~html
<section th:if="${#lists.isEmpty(page.lines)}">
  <p>The order has no products yet.</p>
</section>
<ul th:unless="${#lists.isEmpty(page.lines)}">
  <li th:each="line : ${page.lines}"
      th:text="${line.productName}"></li>
</ul>
~~~

Conditions in the View should focus on presentation states such as empty, populated, or displaying notices. Conditions deciding whether an order is valid or whether a user has permission to perform an action must still be checked on the server side and in the appropriate business layer.

## 6. View and Forms

Forms are where the View presents input controls and helps users construct the next request. A good form needs clear field labels, format hints, field-bound error messages, and preservation of valid input when the server returns validation errors.

Example template snippet:

~~~html
<form th:action="@{/orders}" th:object="${orderForm}" method="post">
  <label for="customerNote">Order note</label>
  <textarea id="customerNote" th:field="*{customerNote}"></textarea>
  <p th:if="${#fields.hasErrors('customerNote')}"
     th:errors="*{customerNote}"></p>
  <button type="submit">Create order</button>
</form>
~~~

The Controller receives the data, performs binding and validation at the request boundary. If errors exist, the Controller returns the form with data and errors for the View to present. If valid, the Controller invokes the handling use case and selects the next response.

Browser-side checks such as **required**, **maxlength**, or input formats help users fix mistakes early. They do not replace server-side validation because clients can be modified or bypassed. In frameworks supporting CSRF, forms submitting state-changing data must include a token according to the framework's mechanism.

## 7. Safety When Generating Output

The View often displays data entered by users or retrieved from external systems. If such data is inserted into HTML unsafely, attackers can craft content that executes scripts in other users' browsers (cross-site scripting, XSS).

Principles to apply:

- **Context-aware escaping.** Use the template engine's default escaping for HTML text and attributes. HTML, JavaScript, CSS, and URLs have different encoding rules.
- **Restrict arbitrary HTML.** Do not use raw HTML rendering for untrusted data. If the product requires user-generated HTML content, sanitize it with a dedicated library and an explicit allowlist policy.
- **Never put secrets in the view model.** Do not send passwords, session tokens, internal keys, or unnecessary personal data to the browser.
- **Do not rely on UI hiding to protect permissions.** Hiding a “Cancel order” button is only an experience adjustment. The action endpoint must still authenticate and verify permissions on the server.
- **Use safe URLs and resources.** Check how links, file download paths, and embedded content are built; avoid placing untrusted data into dangerous attributes or URLs.

The View contributes to generating safe output, but security is a cross-cutting responsibility. The Controller, authentication/authorization layer, and Model/use case must still protect requests and business state.

## 8. Accessibility and Localization

UI output must be easy to use for diverse people and match their language and formatting conventions.

- Use semantic HTML elements such as **main**, **nav**, **header**, **button**, **label**, and hierarchical headings.
- Every form field needs a label properly associated with its input; errors should be expressed in text and linked to the corresponding field.
- Important actions must be operable via keyboard; do not convey state by color alone.
- Text, date/time formatting, numbers, and currency should match the appropriate locale and time zone. Avoid concatenating dates or currency in a hardcoded format inside templates.
- Meaningful images need alternative text; page content should have clear titles and structure.

Presentation styling can be enhanced by CSS and JavaScript, yet HTML structure should still remain meaningful even when styles or scripts fail to load.

## 9. Keeping the View Focused on Presentation

The View can have simple conditions to decide which elements to render, iterate over lists, or format prepared data. However, several tasks belong in other components:

| Task | Appropriate place |
| --- | --- |
| Calculating order prices and checking confirmation conditions | Model or use case |
| Fetching data required for the page | Query service or application layer |
| Checking permissions to perform an action | Security layer and use case/server |
| Receiving requests, binding, input validation, and choosing response | Controller and web layer |
| Converting business data into screen labels, formatting, and structure | Mapper, presenter, or presentation service |
| Generating HTML, layout, labels, messages, and UI states | View |

If a template has to call the database itself, enforce numerous business rules, or contain complex calculations, the View is taking on responsibilities outside presentation. Move that processing out and supply prepared data instead.

## 10. Testing the View

Testing the View focuses on whether the output accurately reflects the supplied data and states:

- With full data, the page displays the expected headings, labels, lists, and totals.
- With an empty list, the UI renders appropriate empty content without producing broken markup.
- With data containing special characters or untrusted content, output is properly escaped.
- With form errors, messages appear next to the right fields and user-entered values are preserved as required.
- With unauthorized or not-found states, the UI displays appropriate feedback without leaking internal data.
- With different locales, dates, times, and currency amounts are presented in the chosen format.

Templates can be tested with sample data without connecting to a real database. Additional integration tests confirm that the Controller supplies the right attributes and the framework renders the right template.

## 11. Workflow for Designing a View

When creating a new screen, follow this sequence:

1. Define the purpose of the screen and the questions users need answered.
2. List the minimum data to display, actions users can perform, and states that must be supported.
3. Design a view model or DTO with presentation-meaningful field names; exclude unnecessary internal data.
4. Identify the Controller or application layer providing the data and selecting the corresponding View.
5. Build the UI structure using templates or components, applying semantic elements and proper escaping.
6. Add empty, error, loading, and form-error states aligned with the real flow.
7. Test output with normal, boundary, empty, and untrusted data.

For example, an order list page needs a view model with an order list, pagination metadata, and empty state. The View only loops over the list, presents the fields, and generates links to the detail page. Filtering orders by the current user, enforcing access control, and querying data are handled before the View receives the data.

## Conclusion

The View receives a clear presentation data contract and then uses templates or components to generate UI output. It needs to present content, states, and actions clearly, safely, and accessibly. When data is prepared in the right place and the View stays focused on presentation, the UI can evolve more independently from the MVC application's business rules and storage details.

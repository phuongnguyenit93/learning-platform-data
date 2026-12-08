# View Presents Information and Interactivity

## 1. The Role of View in MVC

In the **Model–View–Controller (MVC)** architecture, the View is the component responsible for presenting information and providing interaction points for users. The View transforms prepared data into understandable content, such as an HTML page, data table, form, notification, or UI region.

In a web application, the View is typically a server-rendered template compiled into HTML or UI components running in the browser. Users read the content and interact with the View; those interactions are translated into requests or events for the Controller to handle. Processing results are returned to the View as data, state, or feedback.

The View has three primary responsibilities:

- **Presenting information:** choosing structure, order, labels, formatting, and display layout for data.
- **Representing UI state:** displaying content, empty state, loading, error, success, or unavailable states.
- **Receiving interaction:** providing links, buttons, forms, and controls so users can request the application to perform actions.

The View does not own business rules or make the final decision on whether an operation is valid. For example, the View may display a “Cancel order” button when data indicates the order can be cancelled, but the Controller and business layer must still re-verify the user's state and permissions upon receiving the request.

## 2. How Does the View Receive Data and Return Interactions?

In server-side MVC, the Controller retrieves data from the Model or service layer, puts the required data into a contract for the View, and selects a template. The View uses that contract to generate HTML. When the user interacts, the browser sends a new request to the Controller.

```mermaid
flowchart TD
    A[Model / Service] -->|Prepared data| B[Controller]
    B -->|View Model and template name| C[View]
    C -->|HTML response| D[Browser]
    D -->|Click, submit, navigation| E[HTTP request]
    E --> B
    B --> G[Model / Service]
    G --> B
```

The basic flow consists of the following steps:

1. The Controller receives the request and invokes the required business logic.
2. The Controller prepares screen-specific data, typically via a DTO or View Model.
3. The View combines the data with a template to produce response content.
4. The browser renders the content and allows the user to interact.
5. Upon interaction, the browser sends a request; the Controller receives it and coordinates processing.

For browser-side applications, the View may be composed of components and updated when client state changes. Whether rendered on the server or in the browser, the responsibility boundary remains similar: the View presents data and dispatches user intent; the Controller or coordination layer receives that intent.

## 3. What Belongs to the View's Responsibility

### 3.1. Organizing Content and Layout

The View determines how users perceive information. A product detail page may be divided into title, images, price, description, stock status, and action area. An admin page may use tables, filters, pagination, and status messages.

Presentation decisions typically belonging to the View include:

- Choosing appropriate UI elements: headings, paragraphs, tables, lists, info cards, or forms.
- Ordering information by importance and workflow.
- Formatting dates, times, currency, or quantities according to display conventions.
- Showing or hiding a region based on server-determined data and permissions.
- Splitting pages into reusable layouts, fragments, or components.

Formatting for display is not equivalent to computing business rules. The View can display `formattedTotal` prepared by the presentation layer, but should not recalculate the order total itself using complex pricing, tax, or discount rules.

### 3.2. Displaying State

A good View clearly expresses the current state rather than handling only the happy path with data. Common states include:

| State | Meaning | How the View can represent it |
|---|---|---|
| Initial | No data yet or operation has not started | Usage guidance or intentional blank area |
| Loading | Loading or submitting a request | Spinner, skeleton, or processing message |
| Success | Valid result received | Content, completion message, or updated data |
| Empty | Loaded successfully but no items | Empty-data message and suggested next step |
| Validation error | Form data is invalid | Inline field errors and error summary |
| Request error | Request failed or could not complete | Clear message and retry action if appropriate |
| Disabled / unavailable | Action is currently unavailable | Disabled control with reason when needed |

Messages should tell the user what to do next. For example, “Could not load the order list. Please try again.” is more helpful than a generic message like “An error occurred”. Do not display internal details such as stack traces or queries.

### 3.3. Providing Interactivity

The View provides controls matching user intent:

- Links to navigate to another resource or page.
- Buttons to request performing an action.
- Forms to collect input data.
- Filters, search, pagination, or sorting to change how data is viewed.
- Controls to expand, collapse, select tabs, or reveal additional details.

Each control needs clear semantics and behavior. Links are typically used for navigation or accessing resources; buttons are typically used to trigger actions. Do not use an element solely to look clickable when it has no actual behavior.

## 4. Data Contract Between Controller and View

The View needs to know which data is available and what each field means. This contract is often represented by a View Model, Page Model, or screen-specific DTO.

For example, a product list View might receive:

```java
public record ProductListItem(
        long id,
        String name,
        String formattedPrice,
        boolean available,
        String detailUrl) {}

public record ProductListPageModel(
        List<ProductListItem> products,
        String keyword,
        int currentPage,
        int totalPages) {}
```

The View only needs to know the name, formatted price, availability status, detail link, and pagination metadata. It does not need to know how to query the database, entity structure, or pricing calculation logic.

A good data contract should:

- Contain exactly the fields needed for presentation.
- Have clear, stable field names and data types.
- Separate display data from form input data.
- Avoid exposing passwords, tokens, internal info, or fields the user is not permitted to see.
- Clearly represent optional data and missing-data states.

You should not pass ORM entities directly to the View by default. Entities may contain sensitive data, large relationships, or lazy-loading behavior. Using a DTO or View Model helps control the contract and reduces coupling between the UI and storage structure.

## 5. Server-Side View Example with Spring MVC and Thymeleaf

The Controller can prepare data and select a template:

```java
@Controller
@RequestMapping("/products")
public class ProductController {
    private final ProductQueryService queryService;

    public ProductController(ProductQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping
    public String list(
            @RequestParam(defaultValue = "") String keyword,
            Model model) {
        ProductListPageModel page = queryService.search(keyword);
        model.addAttribute("page", page);
        return "products/list";
    }
}
```

The `products/list.html` template can render the list:

```html
<main>
  <h1>Product List</h1>

  <form method="get" action="/products">
    <label for="keyword">Search products</label>
    <input id="keyword" name="keyword" type="search"
           th:value="${page.keyword}">
    <button type="submit">Search</button>
  </form>

  <p th:if="${#lists.isEmpty(page.products)}">
    No matching products found.
  </p>

  <table th:unless="${#lists.isEmpty(page.products)}">
    <thead>
      <tr><th>Name</th><th>Price</th><th>Status</th><th></th></tr>
    </thead>
    <tbody>
      <tr th:each="product : ${page.products}">
        <td th:text="${product.name}">Product name</td>
        <td th:text="${product.formattedPrice}">Price</td>
        <td th:text="${product.available ? 'In stock' : 'Out of stock'}">
          Status
        </td>
        <td><a th:href="${product.detailUrl}">View details</a></td>
      </tr>
    </tbody>
  </table>
</main>
```

In this example, the Controller prepares `page`, while the template handles presentation. `th:each` iterates over data, `th:if` and `th:unless` choose content based on state, `th:text` inserts values as text, and `th:href` builds links. These expressions serve presentation; they do not perform search business logic or permission checks.

When inserting dynamic data into HTML, use the template engine's context-aware escaping mechanism. For example, Thymeleaf's `th:text` renders content as escaped text. Avoid raw HTML insertion for user-supplied data.

## 6. Forms as a Key Interaction Interface

Forms enable the View to collect data for the Controller to process. A form typically consists of labels, input fields, guidance, error messages, and a submit button.

Example with Thymeleaf:

```html
<form th:action="@{/products}" th:object="${form}" method="post">
  <div>
    <label for="name">Product name</label>
    <input id="name" type="text" th:field="*{name}">
    <p th:if="${#fields.hasErrors('name')}"
       th:errors="*{name}">Invalid name</p>
  </div>

  <div>
    <label for="price">Price</label>
    <input id="price" type="number" step="0.01" th:field="*{price}">
    <p th:if="${#fields.hasErrors('price')}"
       th:errors="*{price}">Invalid price</p>
  </div>

  <button type="submit">Save product</button>
</form>
```

In this flow:

1. The View displays the form and initial values.
2. The user enters data and clicks Save.
3. The browser sends a POST request to the Controller.
4. The Controller binds data to the form object and performs validation.
5. If errors exist, the Controller returns the View with data and errors for display.
6. If valid, the Controller invokes the business layer to perform the operation and returns an appropriate response.

The View can use HTML attributes such as `required`, `min`, and `maxlength` to help users enter valid data. These are convenience checks in the browser. The server must still validate data because clients can bypass or alter these constraints.

For applications using session cookies, state-changing requests must be protected with an appropriate CSRF mechanism. Spring Security can automatically inject CSRF tokens into Thymeleaf forms when integrated and configured properly; verify the application's actual configuration.

## 7. Distinguishing Presentation Logic from Business Logic

The View may contain a small amount of logic to choose how to present content, but it should not become the place where business logic executes.

| Logic appropriate in the View | Logic belonging in the Model or business layer |
|---|---|
| Displaying an “In stock” label based on the `available` flag | Determining whether a product can be sold based on inventory and sales policy |
| Hiding a section with no data | Deciding which data is permitted to be accessed |
| Formatting dates or currency for readability | Calculating taxes, discounts, and totals per business rules |
| Displaying validation errors received from the Controller | Determining whether a transaction violates an invariant |
| Choosing an icon based on a provided status | Deciding whether an order status transition is valid |

A display check like `if (products.isEmpty())` is reasonable. A complex check like “which discount tier a customer qualifies for based on purchase history, membership tier, and promotions” must be handled in the business layer or an appropriate service, with the result supplied to the View.

Do not place database queries, repository calls, or transaction execution inside templates. That makes the View hard to test and causes data loading outside the Controller's orchestration flow.

## 8. Accessibility and Interaction Experience

The View needs to be usable across diverse interaction methods and abilities. Some fundamental principles include:

- Every form field must have a clearly associated label; placeholders do not replace labels.
- It must be operable via keyboard, with logical focus order and clearly visible focus states.
- Use semantic HTML elements: `button` for actions, `a` for navigation, `label` for input fields.
- Do not rely solely on color to indicate errors or status; include text or labeled icons.
- Data tables need column headers; content sections need logically ordered headings.
- Error messages should be associated with their corresponding fields and detectable by assistive technologies such as screen readers.
- Disabled buttons or controls need clear explanations if users need to know how to resolve the condition.
- Content must be readable on small screens and not depend on hover interactions.

For instance, an input error can be linked to its field via `aria-describedby`, while asynchronously updated notification regions can use an appropriate `aria-live` attribute so assistive technologies announce new content. Use ARIA attributes semantically and test with both keyboard and screen readers.

## 9. Security in the View Layer

Because the View sits at the outward presentation boundary, it carries several critical security responsibilities:

- **Output escaping:** encode data properly for HTML text, attribute, URL, or JavaScript contexts to mitigate XSS risks.
- **Do not insert untrusted HTML:** avoid rendering user-submitted strings directly as markup.
- **Limit exposed data:** display only necessary and authorized fields.
- **Do not treat UI hiding as authorization:** hiding a button or link does not stop direct requests to the server.
- **Protect forms:** use CSRF tokens where appropriate, never place secrets in hidden fields, and never trust browser-submitted values blindly.
- **Safe error messages:** do not display stack traces, internal paths, connection details, or sensitive data.

The View may receive a flag such as `canEdit` to decide whether to render an Edit button. However, the update endpoint must still authenticate the user and verify resource permissions on the server side.

## 10. Testing the View

The View can be tested independently using sample data without accessing a real database. The goal is to verify that UI content and states accurately reflect the data contract.

| Goal | Test case |
|---|---|
| Data display | Name, price, dates, and status appear in the right places |
| Empty data | Appropriate message appears when the list has no items |
| Forms | Labels, initial values, and submit button render properly |
| Validation | Errors are attached to the right fields and entered data is preserved when appropriate |
| Interactivity | Links and buttons produce the expected requests or events |
| Accessibility | Keyboard navigable, clear labels, and semantic announcements |
| Security | Data with special characters is escaped; untrusted content does not become executable HTML |

Alongside template tests, UI or end-to-end tests can verify user flows: opening the page, filling out a form, submitting a request, receiving errors, and seeing appropriate feedback. Controller and business tests still need to be run in their own scopes to ensure requests are handled properly.

## 11. Common View Design Mistakes

1. **View containing business logic:** templates calculating prices, deciding order status, or enforcing access rules themselves.
2. **View accessing the database:** data fetching hidden during rendering, making performance and execution flow hard to control.
3. **Passing entities directly:** the View becomes coupled to storage structure and may expose unnecessary fields.
4. **Missing empty or error states:** users cannot tell whether the system is loading, has no data, or failed a request.
5. **Misusing buttons and links:** confuses users and assistive technologies.
6. **Validating data only in the browser:** requests can be sent directly or data altered before reaching the server.
7. **Inserting unescaped content:** can introduce XSS vulnerabilities when rendering untrusted data.
8. **Hiding controls and treating it as security:** endpoints must still enforce authorization checks themselves.

## 12. Conclusion

The View is the presentation and interaction layer of MVC. It organizes content, formats data, represents UI states, and provides controls for users to submit requests. The Controller prepares data for the View and receives requests arising from interactions; the Model or business layer decides which states are valid.

Good View design requires a clear data contract, separation of presentation logic from business logic, thorough handling of states and errors, accessibility support, output escaping, and never substituting for server-side security checks. Maintaining this boundary keeps the UI easy to change, easy to test, and reliably coordinated with the rest of the application.

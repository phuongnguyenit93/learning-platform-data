# Limiting Conditional Logic and Loops in Views

## Objectives

The View is responsible for presenting data and reflecting application state to the user. To do so, templates or UI components often require conditionals and loops: rendering a region only when data is present, changing labels by status, or creating a UI row for each element in a list.

These constructs are necessary, yet the View becomes hard to maintain if it begins enforcing business rules, querying data, performing complex calculations, or coordinating workflows. This lesson clarifies which logic belongs in the View, which belongs in the Controller or application layer, and which belongs in the Model/domain.

After completing this lesson, learners will be able to:

- Distinguish presentation logic from business logic and orchestration logic.
- Write simple, readable conditionals and loops in templates.
- Prepare display data through an explicit contract.
- Safely handle empty states, missing data, errors, and display permissions.
- Recognize templates overloaded with logic and know how to refactor them.
- Test rendered output without turning templates into places where business rules execute.

## 1. The Role of View in MVC

In MVC, the View is responsible for producing the representation users see. In server-rendered web applications, the View is usually an HTML template combined with data provided by the Controller. In single-page applications, the View consists of UI components rendered from frontend state.

A View typically needs to perform tasks like:

- Displaying headings, descriptions, dates, monetary amounts, and statuses.
- Iterating over lists to generate tables, cards, or navigation items.
- Showing or hiding UI sections based on presentation state.
- Displaying notices when a list is empty or input validation fails.
- Formatting display values and applying appropriate CSS classes.

For instance, an order detail page can show order number, creation date, line items, total amount, and status. The View can loop over line items to emit HTML rows. The View can also display the label “Paid” when passed the status `PAID`.

The View should not decide matters such as:

- Whether a user is eligible to purchase a product.
- Whether an order can transition from `DRAFT` to `CONFIRMED`.
- Which discount policy applies.
- Whether stock is sufficient to fulfill an order.
- Which business rules govern shipping fee calculation.
- Which database tables or services to pull data from.

Those decisions belong to the Model/domain or application layer. The Controller receives requests, coordinates data retrieval, and passes appropriate results to the View.

## 2. Distinguishing Three Types of Logic

Not every conditional expression in a template is bad. What matters is the purpose of the condition and where the rule lives.

| Logic type | Examples | Appropriate place |
|---|---|---|
| Presentation logic | Should the avatar appear? Does the list have items to render? Which color matches the status badge? | View |
| Business logic | Is the order eligible for cancellation? How much discount does the customer receive? | Model/domain or domain service |
| Orchestration logic | Loading the order, invoking use cases, fetching from repositories, coordinating transactions | Controller/application service |

### Presentation Logic

Presentation logic decides how prepared data is displayed. For example:

- If the user has no avatar, display a default avatar.
- If the result list is empty, show “No results yet”.
- If status is `PAID`, display the label “Paid”.
- If a note field has no content, omit the notes block.
- For each line item, render name, quantity, and subtotal.

These conditions do not alter the business meaning of data. They merely choose an appropriate representation.

### Business Logic

Business logic decides what is allowed to happen and which outcomes are valid. For example, order cancellation rules may depend on payment status, shipping time, refund policy, and buyer permissions.

Avoid encoding that policy as a long expression inside a template:

    <button th:if="${order.status == 'DRAFT'
        or (order.status == 'CONFIRMED' and order.paymentStatus == 'UNPAID'
        and order.shipmentStatus == 'NOT_SHIPPED')}">
        Cancel order
    </button>

This expression forces the View to know cancellation policy details. When policy changes, the template and other places enforcing the same rule can drift out of sync.

A cleaner approach is having the application layer or business policy evaluate cancellation eligibility and supply presentation data:

    public record OrderDetailsView(
            UUID id,
            String orderNumber,
            String statusLabel,
            boolean cancelActionVisible,
            List<OrderLineView> lines) {
    }

    public record OrderLineView(
            String productName,
            int quantity,
            String subtotalText) {
    }

The Controller or query service prepares this object after applying the required rules. The View simply reads `cancelActionVisible` to decide whether to render the button.

Hiding a button does not replace authorization and eligibility checks on the endpoint. When a user sends a request directly, the application service/domain must still verify whether the operation is valid.

### Orchestration Logic

The View should not invoke repositories, business services, or external APIs to fetch data itself. Those calls couple rendering to infrastructure and introduce hidden queries.

The Controller or application service performs orchestration and passes ready-to-render data to the View. Templates can then be read as clean descriptions of presentation.

## 3. Using Conditionals for Simple Display Choices

Conditionals in the View are appropriate when expressions are easy to read, rely on data already present, and affect only presentation.

### Displaying Optional Fields

A profile page may show the bio section only when the user entered text:

    <section th:if="${profile.bio != null and !#strings.isEmpty(profile.bio)}">
        <h2>About</h2>
        <p th:text="${profile.bio}">Bio content</p>
    </section>

This is a presentation choice: an empty field needs no bio section. If the application has rules normalizing or validating bio content, enforce them before data reaches the View.

### Displaying Labels from a Determined Status

    <span th:if="${order.status == 'PAID'}"
          class="badge badge-success">
        Paid
    </span>
    <span th:if="${order.status == 'PENDING'}"
          class="badge badge-warning">
        Awaiting payment
    </span>
    <span th:if="${order.status == 'CANCELLED'}"
          class="badge badge-secondary">
        Cancelled
    </span>

Here the View maps an existing status value to presentation. If many statuses exist or multiple screens share the same labels, colors, and precedence, consider preparing `statusLabel` and `statusCssClass` inside the view model to avoid duplicating the mapping across templates.

### Showing Actions from a Presentation Flag

    <div class="order-actions">
        <form th:if="${page.cancelActionVisible}"
              th:action="@{/orders/{id}/cancel(id=${page.id})}"
              method="post">
            <button type="submit">Cancel order</button>
        </form>
    </div>

This flag tells the UI whether to present the action. The endpoint must still authenticate the user, check resource permissions, and enforce cancellation rules when receiving the request.

### Avoiding Deeply Nested Conditionals

Templates with multiple layers of `if/else` make it hard to trace which markup renders in each case. When conditions begin describing multiple business states, move the decision to the application layer and pass a simple display state to the View.

You can use a classification value like `pageState` with clear values: `READY`, `EMPTY`, or `ERROR`. The View simply selects the matching UI region.

## 4. Using Loops to Iterate Over Display Data

Loops are natural in a View when a list must be rendered as multiple UI elements.

For example, a Thymeleaf template displaying line items:

    <table>
        <thead>
            <tr>
                <th>Product</th>
                <th>Quantity</th>
                <th>Subtotal</th>
            </tr>
        </thead>
        <tbody>
            <tr th:each="line : ${page.lines}">
                <td th:text="${line.productName}">Product name</td>
                <td th:text="${line.quantity}">1</td>
                <td th:text="${line.subtotalText}">100,000 VND</td>
            </tr>
        </tbody>
    </table>

The template does not need to know which tables line items came from or which pricing policies computed subtotals. It receives a prepared list and renders each element.

### Keep Loops Simple

Inside loops, stick to direct operations:

- Reading existing properties.
- Formatting or displaying a value.
- Attaching a CSS class for a simple status.
- Building links from known IDs or routes.
- Showing optional content.

Avoid doing the following inside each loop iteration:

- Calling repositories or services to fetch extra data.
- Recalculating totals or applying discount policies.
- Evaluating complex multi-condition business rules.
- Mutating object state.
- Sending requests or triggering side effects.

The following example is a poor design smell:

    <tr th:each="line : ${order.lines}">
        <td th:text="${productService.findById(line.productId).name}"></td>
        <td th:text="${pricingService.calculate(line)}"></td>
    </tr>

The template is performing data access and business service calls per item. This can cause an N+1 query problem: one query for the list, plus one query per row. Rendering also becomes unpredictable due to service dependencies and external state.

Prepare display list data before rendering:

    public record OrderLineView(
            String productName,
            int quantity,
            String subtotalText) {
    }

    public record OrderDetailsView(
            String orderNumber,
            List<OrderLineView> lines) {
    }

The query service loads required data efficiently, executes business calculations, and maps to `OrderDetailsView`. The template simply loops over `page.lines`.

### Do Not Abuse Nested Loops

Nested loops can fit hierarchical data, such as categories and products within each category. However, if a template must search for matching items in another list, group data, or compute per-group totals, data was likely not prepared properly.

Instead of joining two lists inside templates via nested loops, build a data structure already grouped in the shape needed for display:

    public record CategoryView(
            String name,
            List<ProductCardView> products) {
    }

The View loops over `categories`, then over each category's `products`. Grouping belongs in the query/application layer or a presentation model preparation step.

### Sorting Data

Simple display-only sorting, such as ascending by name in a small table, can happen before rendering or via UI sorting features. However, if order reflects business priority, rankings, SLA deadlines, or allocation policies, let the domain/application layer establish that order.

For large lists, perform pagination and sorting in the query layer to avoid loading entire datasets into memory solely for rendering.

## 5. Preparing Display Data Through a Clear Contract

A View stays maintainable when it receives data structured for the screen. This contract is commonly called a view model or presentation model.

For example, an order detail page needs:

- Formatted order number and creation date.
- Status label for display.
- Line items with name, quantity, and subtotal.
- Total formatted with currency.
- Flags indicating which actions should appear.
- Page notices or states if data is not ready.

A presentation object might look like:

    public record OrderDetailsPage(
            UUID id,
            String orderNumber,
            String createdAtText,
            String statusLabel,
            String statusCssClass,
            List<OrderLineView> lines,
            String totalText,
            boolean cancelActionVisible) {
    }

The Controller coordinates with the query/application service:

    @GetMapping("/{id}")
    public String detail(@PathVariable UUID id, Model model) {
        OrderDetailsPage page = orderQueryService.getDetailsPage(id);
        model.addAttribute("page", page);
        return "orders/detail";
    }

The template reads that contract:

    <h1 th:text="'Order ' + ${page.orderNumber}">Order</h1>

    <span th:text="${page.statusLabel}"
          th:classappend="${page.statusCssClass}">
        Status
    </span>

    <p th:text="${page.createdAtText}">Created date</p>

    <table>
        <tbody>
            <tr th:each="line : ${page.lines}">
                <td th:text="${line.productName}">Product</td>
                <td th:text="${line.quantity}">1</td>
                <td th:text="${line.subtotalText}">100,000 VND</td>
            </tr>
        </tbody>
    </table>

    <strong th:text="${page.totalText}">Total</strong>

This structure makes screen requirements explicit. Changing storage or queries requires no template edits as long as the presentation contract holds.

You do not need a separate DTO for every tiny screen. On simple pages, the Controller can pass a few individual attributes. Introduce a view model when a screen has multiple related fields, display states, or needs decoupling from persistence entities.

## 6. Handling Empty, Loading, and Error States

A good View represents every state users may encounter, not just fully populated data.

### Empty Lists

Looping over an empty list emits no elements. Without a fallback region, users may assume the page broke.

    <table th:if="${!#lists.isEmpty(page.lines)}">
        <tbody>
            <tr th:each="line : ${page.lines}">
                <td th:text="${line.productName}">Product</td>
                <td th:text="${line.quantity}">1</td>
            </tr>
        </tbody>
    </table>

    <p th:if="${#lists.isEmpty(page.lines)}">
        This order has no line items yet.
    </p>

If `page.lines` could be `null`, standardize the contract so the Controller/query service always supplies an empty list instead of `null`. That simplifies templates and lowers rendering error risk.

### Loading Data

With server-side rendering, requests complete before HTML is returned, so loading indicators typically come from the browser or async loading mechanisms. In single-page applications, the View renders from frontend-managed loading state:

    if (state.loading) {
        return <LoadingIndicator />;
    }

    if (state.error) {
        return <ErrorMessage message={state.error.message} />;
    }

    return <OrderList items={state.orders} />;

This is presentation logic driven by resolved loading state. API calls, retries, and response handling belong in the frontend's data-management or application layer.

### Form Errors

The View can render validation errors placed into the model by the Controller:

    <form th:action="@{/registrations}" th:object="${registrationForm}" method="post">
        <label for="email">Email</label>
        <input id="email" type="email" th:field="*{email}">

        <p th:if="${#fields.hasErrors('email')}"
           th:errors="*{email}">
            Invalid email
        </p>

        <button type="submit">Register</button>
    </form>

The template renders existing errors. It should not submit forms itself, query accounts to check email uniqueness, or decide whether the user may register.

## 7. Security When Rendering Conditionals and Lists

The View is where data enters HTML, so rendering directly affects security.

### Escaping Output Data

When displaying user-entered data, use context-appropriate escaping. In Thymeleaf, `th:text` escapes HTML content:

    <p th:text="${comment.content}">Comment content</p>

Never use `th:utext` on untrusted content without proper HTML sanitization. Rendering raw HTML can introduce cross-site scripting (XSS) vulnerabilities.

### Hiding UI Is Not Access Control

A condition like the following only decides whether to display a button:

    <button th:if="${page.editActionVisible}">Edit</button>

Users can still send HTTP requests directly to the endpoint. The Controller, application service, or security layer must verify identity and resource permissions on the server. The Model/domain continues enforcing business invariants.

Never rely on View conditionals as the sole security boundary.

### Do Not Put Sensitive Data in the View Model

Pass only fields needed for display. Never place passwords, secret tokens, sensitive payment info, or unnecessary internal details into template models. Anything passed to the View may appear in returned HTML or browser inspection tools.

### Use Framework-Safe URL and Attribute Mechanisms

Prefer URL-building and attribute-binding mechanisms supplied by the template engine. Avoid concatenating untrusted input into HTML or JavaScript strings. When embedding data into scripts, use context-appropriate serialization and escaping rather than raw interpolation.

## 8. Splitting Large Templates into Focused Parts

When a View accumulates too many conditionals, loops, and repeated markup, split it into fragments or small components by UI region.

For example, an order page can be divided into:

- Order summary section.
- Line item list.
- Status badge.
- Action bar.
- Error or empty-state notice area.

With Thymeleaf, a fragment can be defined as:

    <div th:fragment="statusBadge(label, cssClass)">
        <span class="badge"
              th:text="${label}"
              th:classappend="${cssClass}">
            Status
        </span>
    </div>

And reused in templates:

    <div th:replace="~{fragments/status :: statusBadge(
            ${page.statusLabel}, ${page.statusCssClass})}">
    </div>

Fragments should have clear inputs and concrete presentation duties. Do not turn a fragment into a shared business logic container or a component that accesses services directly.

If a UI region handles many states, consider a dedicated component with a clear input API. Splitting should improve readability and testability; there is no need to extract fragments for single HTML tags.

## 9. Signs a View Contains Too Much Logic

Consider refactoring when you notice one or more of these signs:

- A single conditional expression combines multiple business states and rules.
- Multiple templates duplicate the same permission or policy condition.
- Loops invoke services or fetch data per element.
- Templates join multiple lists, group records, or look up related items.
- A single business change requires editing many View files.
- Templates compute prices, fees, points, limits, or state-transition conditions.
- Readers must understand database or domain internals to see why an element renders.
- Testing a template requires wiring multiple services and infrastructure dependencies.

A refactoring workflow can follow these steps:

1. Document the required UI output and which data currently drives it.
2. Separate conditions affecting display style from those representing business rules or access control.
3. Move business rules to the domain/application layer and test them there.
4. Prepare presentation data via a view model or appropriate data structure.
5. Simplify template expressions to straightforward conditionals and direct loops.
6. Test rendering with populated data, empty data, missing optional fields, and errors.
7. Test endpoints independently to ensure hiding buttons does not leave access controls unprotected.

There is no fixed line count or condition limit every View must obey. Judge by readability, number of responsibilities, and template dependencies.

## 10. Testing the View

View tests should confirm that data is rendered accurately and UI states are handled completely.

For an order list page, you can verify:

| Scenario | What to verify |
|---|---|
| Multiple orders | Each order renders exactly one display item |
| Empty list | Empty notice appears; table or list shows no placeholder data |
| Missing optional note | Notes area hides or displays an appropriate state |
| `PAID` status | “Paid” label and right presentation class appear |
| Form errors | Errors display next to the matching fields |
| Unauthorized user | Sensitive actions do not render; endpoint also rejects unauthorized requests |
| Data with HTML characters | Content is escaped and does not execute as markup or script |

With Spring MVC and Thymeleaf, MVC tests confirm the Controller supplies the right model, while template or integration tests verify rendered HTML. Business rules should have separate unit tests rather than being verified via HTML matching.

When testing loops, supply lists of varying lengths: empty, one item, and multiple items. This catches edge cases like trailing elements, item counts, and empty states.

## 11. Checklist When Writing Views

Before finishing a template, check:

- Conditionals only select presentation and contain no business policies.
- Loops only render existing data without calling repositories or services.
- Empty lists and optional fields have clear presentation.
- Displayed data is escaped for its output context.
- No unnecessary sensitive data is passed to the View.
- Hiding actions is never treated as access control.
- Expressions are clearly named and structured for readability.
- Repeated markup regions are extracted into fragments or components where helpful.
- Templates do not depend on the Model's internal storage layout.

## Conclusion

Conditionals and loops are essential tools for Views to render data based on UI state and structure. They belong in templates when expressions stay simple, only deciding what renders and iterating over prepared data.

Once a template begins evaluating policies, checking business eligibility, fetching data, or orchestrating workflows, its responsibilities have spilled beyond presentation. Move decisions back to the Model/domain or application layer, provide a clear data contract for the View, and keep templates focused on HTML, formatting, display conditions, and rendering loops. That structure keeps the UI readable, testable, and resilient to business changes.

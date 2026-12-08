# Keeping the View Changeable Without Changing Business Rules

In the Model–View–Controller (MVC) architecture, the View is responsible for presenting information and providing ways for users to interact with the application. A UI should be able to change colors, layout, language, rendering technology, or data arrangement without altering business rules. That is achievable only when the View receives data through a clear contract and does not own business decisions itself.

For instance, an order management app can render order details via an HTML page, a mobile UI, or a JSON API. Even as presentation differs, a rule like “only orders in draft state may be confirmed” must still be enforced in the Model or business layer. The View may display a confirm button when the application signals the action is available, yet direct requests must still be re-verified on the server.

## 1. The Role of View in MVC

The View takes prepared data and turns it into content users can observe or interact with. In web applications, a View can be an HTML template, a client-rendered page, a UI component, or another presentation format.

The View typically handles:

- Displaying data in a layout matching the screen's purpose.
- Formatting dates, times, monetary amounts, quantities, and statuses so users understand them easily.
- Displaying labels, notices, form errors, and empty states.
- Providing UI controls such as links, buttons, forms, and filters.
- Expressing interactive states such as loading, saved, or error.
- Supporting localization, accessibility, and varying screen sizes.

The View should not decide whether an action is valid by business rules. Nor should it query the database, mutate order status, or execute transactions itself. Those tasks belong to business components and orchestration layers.

```mermaid
flowchart TD
    U[User] --> C[Controller]
    C --> A[Model / Business Service]
    A --> C
    C -->|Presentation data| V[View]
    V -->|HTML / UI content| U
    U -->|Next action| C
```

The Controller receives requests, invokes the Model or application service, and supplies data to the View. The View merely uses that data for presentation. When users trigger a follow-up action, the request returns to the Controller and runs through the corresponding business flow.

### Distinguishing Business Model from Spring MVC's `Model`

In Spring MVC, the `org.springframework.ui.Model` parameter of a Controller method is an attribute holder for templates to read during rendering. It is not synonymous with the architectural MVC business Model.

For example:

```java
@GetMapping("/orders/{id}")
public String details(@PathVariable UUID id, Locale locale, Model model) {
    OrderDetailsView view = orderPresenter.present(orderQueryService.getDetails(id), locale);
    model.addAttribute("order", view);
    return "orders/details";
}
```

Here, Spring's `Model` simply carries the `order` attribute to the `orders/details` template. Business rules remain inside the business components invoked via `orderQueryService` and related domain objects.

## 2. Why Should the View Be Decoupled from Business Rules?

UIs change frequently due to usability needs, branding, devices, languages, or presentation technologies. Business rules usually change due to organizational policies and operational requirements. The two evolve for different reasons.

Consider an order confirmation rule:

> An order may be confirmed only if it is in `DRAFT` state and contains at least one line item.

This rule must hold whether the user triggers the action from an HTML page, mobile app, partner API, or internal tool. If the rule lives in a template, each UI must re-implement it. A new UI might omit a condition while an older UI keeps enforcing an outdated policy.

When rules reside in the Model or business services:

- All UIs share one consistent business behavior.
- Templates can be swapped or migrated from server-side to client-side rendering without rewriting rules.
- Business tests do not require spinning up UI layers.
- UI teams can evolve layouts and presentation against a stable data contract.
- Business errors are handled centrally and can be mapped differently per communication channel.

```mermaid
flowchart LR
    H[HTML View] -->|Same action contract| S[Business Service]
    M[Mobile View] -->|Same action contract| S
    J[JSON API View] -->|Same action contract| S
    S --> R[Shared Business Rules]
```

Views can present differently while invoking the same use cases. Rules are never duplicated per UI count.

## 3. Distinguishing Business Rules from Presentation Logic

Certain conditionals inside a View are completely reasonable. The key is distinguishing conditions that only control display from those deciding action validity.

| Scenario | Where does it belong? | Example |
|---|---|---|
| Formatting money by unit and locale | View or presenter | `1,250,000 ₫` |
| Displaying date in the user's time zone | View or presenter | `19/11/2026` |
| Choosing label and color for a status | View or presenter | `Processing` |
| Grouping data for visual display | View or presenter | Grouping orders by month |
| Checking if an order qualifies for confirmation | Model / business service | Status must be `DRAFT` with line items |
| Computing payable amount under discount policies | Model / business service | Applying valid discounts and tax |
| Checking whether a user may cancel an order | Security layer / business policy | Order owner or authorized staff |
| Preventing cancellation of shipped orders | Model / business service | Blocking invalid state transitions |

### Display Conditions Are Not a Security Barrier

The View can hide a “Cancel order” button when data indicates the action is unavailable. This improves usability, yet users can still send requests using other tools or hit the endpoint directly. The Controller, security layer, and business service must verify permissions and conditions before mutating data.

Likewise, disabling a submit button when fields are empty speeds up feedback, yet the server must still validate input. Never treat UI state as proof that a request is valid.

## 4. Using a ViewModel for a Stable Presentation Contract

The View should not depend directly on internal structures of entities or domain objects. Instead, the Controller or a data-conversion component can build a ViewModel (also called a presentation model) containing only information needed by the screen.

For instance, an `Order` entity may hold associations to customers, line items, audit history, payment info, and ORM technical fields. An order detail page only needs order number, customer name, total, status label, and action visibility flags.

```java
public record OrderDetailsView(
    UUID id,
    String orderNumber,
    String customerName,
    String totalText,
    String statusLabel,
    boolean showConfirmAction,
    boolean showCancelAction
) {}
```

A ViewModel is designed around presentation needs. It does not need to mirror entities or API response DTOs. When layout changes, you can adjust the ViewModel or presenter without changing domain objects.

### Who Creates the ViewModel?

Depending on application size, ViewModels can be built in the Controller, a presenter, or a mapper class. For simple screens, the Controller can convert directly. When formatting logic, multilingual labels, or screen structures grow complex, extracting a presenter keeps Controllers lean and testable.

Example query data supplied by the application service:

```java
public record OrderDetailsData(
    UUID id,
    String orderNumber,
    String customerName,
    BigDecimal total,
    OrderStatus status,
    boolean canConfirm,
    boolean canCancel
) {}
```

Example presenter:

```java
@Component
@RequiredArgsConstructor
public class OrderDetailsPresenter {
    private final MessageSource messages;

    public OrderDetailsView present(OrderDetailsData data, Locale locale) {
        NumberFormat currency = NumberFormat.getCurrencyInstance(locale);
        currency.setCurrency(Currency.getInstance("VND"));

        String statusLabel = messages.getMessage(
            "order.status." + data.status().name(), null, locale
        );

        return new OrderDetailsView(
            data.id(),
            data.orderNumber(),
            data.customerName(),
            currency.format(data.total()),
            statusLabel,
            data.canConfirm(),
            data.canCancel()
        );
    }
}
```

`OrderDetailsData` is query output supplied by the application layer. `canConfirm` and `canCancel` indicate action availability computed per current policy. The presenter merely turns data into locale-appropriate labels and formatting. When a user submits an action, the service must still re-verify conditions since state may have changed after the page loaded.

### Controller Supplies Data to the View

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/orders")
public class OrderPageController {
    private final OrderQueryService orderQueryService;
    private final OrderDetailsPresenter orderPresenter;

    @GetMapping("/{id}")
    public String details(
            @PathVariable UUID id,
            Locale locale,
            Model model) {

        OrderDetailsData data = orderQueryService.getDetails(id);
        model.addAttribute("order", orderPresenter.present(data, locale));
        return "orders/details";
    }
}
```

The Controller takes the order ID, calls the query service, builds the ViewModel, and returns the template name. It does not write order confirmation or cancellation rules itself. The View receives only the `order` object with presentation-oriented fields.

## 5. Thymeleaf View Example

The template uses the ViewModel to render content:

```html
<main>
  <h1>Order Details</h1>

  <dl>
    <dt>Order number</dt>
    <dd th:text="${order.orderNumber}">ORD-001</dd>

    <dt>Customer</dt>
    <dd th:text="${order.customerName}">Nguyen An</dd>

    <dt>Total</dt>
    <dd th:text="${order.totalText}">1,250,000 ₫</dd>

    <dt>Status</dt>
    <dd th:text="${order.statusLabel}">Processing</dd>
  </dl>

  <form th:if="${order.showConfirmAction}"
        th:action="@{/orders/{id}/confirm(id=${order.id})}"
        method="post">
    <button type="submit">Confirm order</button>
  </form>

  <form th:if="${order.showCancelAction}"
        th:action="@{/orders/{id}/cancel(id=${order.id})}"
        method="post">
    <button type="submit">Cancel order</button>
  </form>
</main>
```

Expressions in the template only read data and decide whether to render a UI element. The template does not calculate totals, query data, or mutate state. The ViewModel carries `id` separately for routing and `orderNumber` for display, since internal identifiers and user-facing order codes can differ.

An expression like `th:if="${order.showConfirmAction}"` is a display decision. It does not replace permission checks or rules in the confirm endpoint. POST requests still require authentication, authorization, appropriate CSRF protection, and business condition validation.

## 6. When the UI Changes, What Should Change?

Separating the View from business rules keeps presentation changes localized to the presentation layer and its data contracts.

| Change requirement | Usually needs to change | Should remain stable |
|---|---|---|
| Changing colors, fonts, and layout | CSS, components, or templates | Domain rules and use cases |
| Migrating from Thymeleaf to React | Views, communication adapters, and data delivery | Business behavior |
| Adding a mobile interface | ViewModels and device-oriented layouts | Order confirmation/cancellation rules |
| Adding a new language | Message bundles, labels, and locale formatting | Order states and rules |
| Displaying an extra field on a page | Query/ViewModel/template | Domain rules if the field is presentation-only |
| Changing eligibility rules for confirmation | Model or business policy, plus tests | UI structure if display content needs no change |

Not every UI change leaves the Controller or data contract completely untouched. For example, adding a chart might require extending query data or the ViewModel. What matters is that the change does not force duplicating or rewriting business rules.

### Multiple Views for the Same Business Logic

One use case can serve multiple presentations:

- HTML page displaying details for customers.
- Admin UI showing extra audit history and operational info.
- Mobile app presenting actions suited for smaller screens.
- JSON API for partner integrations.
- PDF or CSV exports for internal workflows.

Each View can have its own ViewModel or response DTO. All invoke the same use cases and obey the same domain rules. Never dump entire entities to every interface just to avoid writing mappers; doing so risks leaking internal data and coupling external contracts to storage structure.

## 7. Handling Forms and Errors Without Putting Business Logic in the View

The View can render forms, format hints, and errors so users can correct input. Distinguish two validation layers:

- **Boundary input validation:** required fields, length limits, data types, email or date formats. Use validation annotations and display errors adjacent to matching fields.
- **Business checks:** whether an order's shipping address can change after dispatch, whether the account has permission for the action, or whether order quantities satisfy inventory rules. Enforce these conditions in the business layer.

For example, a form may ask users for a confirmation note:

```java
public record ConfirmOrderForm(
    @Size(max = 300, message = "Note cannot exceed 300 characters")
    String note
) {}
```

The Controller receives and forwards the input to the use case:

```java
@PostMapping("/{id}/confirm")
public String confirm(
        @PathVariable UUID id,
        @Valid @ModelAttribute("form") ConfirmOrderForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        return "orders/confirm";
    }

    orderApplicationService.confirm(id, principal.userId(), form.note());
    redirectAttributes.addFlashAttribute("message", "Confirmation request submitted");
    return "redirect:/orders/" + id;
}
```

This snippet illustrates form structure validation and use-case orchestration. The service must still verify that the order remains confirmable at execution time. If a business rule fails, the Controller or error handler maps that failure into an appropriate message for the View to render.

Never pass technical error messages, SQL queries, or stack traces to the View. Provide clear notices for users while logging technical details server-side per application policy.

## 8. Security and Presentation Quality

Decoupling the View from business rules does not relax UI security requirements. A good View protects data and provides a clear experience:

- **Output encoding:** use template context escaping so user data cannot be interpreted as HTML or JavaScript. Avoid putting untrusted strings into raw HTML.
- **No internal data leaks:** put only display fields in ViewModels; omit passwords, tokens, sensitive details, or internal entity fields.
- **Protect state-changing actions:** apply authentication, authorization, CSRF protection for appropriate forms, and server-side rule re-validation.
- **Accessibility:** label form fields, use logical heading structure, expose errors to assistive technologies, and support keyboard operability.
- **Localization:** store labels and messages in message bundles; format dates, numbers, and money by locale rather than embedding fixed strings in domain rules.
- **Responsive design:** adapt layouts across phones, tablets, and desktops without altering business behavior.

For example, if a customer may not view internal notes, the Controller/query service must omit them from the ViewModel per access rights. Hiding elements with CSS or `th:if` does not protect data already sent to the browser.

## 9. Testing the View Independently from Business Logic

Separating responsibilities allows testing each layer for its specific purpose:

| Test type | What to verify | Example |
|---|---|---|
| Business unit tests | Rules hold without any UI | Cancelled order cannot be confirmed |
| Presenter/mapper unit tests | Data is formatted and mapped properly | Total displays per locale; status gets right label |
| Controller tests | Request routing and View/response selection | Order ID passes to query service |
| Template tests | Fields and UI states render accurately | Customer name and error notices appear |
| Integration tests | Request-to-business flow and response work together | Submitting a valid form updates state and redirects |
| UI security tests | Untrusted data is escaped and private info is hidden | HTML characters in customer name render as plain text |

A domain rule unit test needs no knowledge of whether the View uses Thymeleaf or React:

```java
@Test
void cannotConfirmCancelledOrder() {
    // Fixture helper creates an order with CANCELLED status.
    Order order = anOrderWithStatus(OrderStatus.CANCELLED);

    assertThrows(InvalidOrderStateException.class,
        () -> order.confirm(Instant.parse("2026-11-19T10:00:00Z")));
}
```

Presenters can be tested independently with sample query data. Template tests should focus on critical structure, data fields, links, and notices. Avoid brittle assertions against full rendered HTML where minor whitespace or layout adjustments do not affect user behavior.

## 10. Signs the View Holds Too Much Business Logic

| Sign | Problem | Improvement |
|---|---|---|
| Template computes prices or discounts | Rules couple to display markup | Compute in Model/business service; View only formats results |
| Template checks state to decide request validity | Rules go unprotected on direct endpoint calls | Enforce in Model or business policy |
| View queries repositories or hits the database directly | Presentation couples to infrastructure and becomes hard to test | Controller/application service supplies data |
| Multiple Views duplicate the same rule | Different UIs can yield inconsistent results | Centralize the rule in a use case or domain object |
| View receives full entities and ORM associations | Risks exposing data and coupling to storage structure | Use appropriate ViewModels/DTOs |
| Template has deeply nested expressions processing business logic | Hard to read and maintain | Move data preparation to presenter or application service |

A template with conditionals is not inherently wrong. For instance, `th:if` hiding a description when absent is presentation logic. Problems arise when templates decide permissions, transaction values, state-transition validity, or conditions that must hold across every access channel.

## 11. Checklist for Keeping the View Independent

- Does the View receive prepared data through a clear contract?
- Does the ViewModel hold only fields needed for the screen or output format?
- Are business rules enforced in the Model or business service?
- Does the Controller stay focused on receiving requests, orchestration, and choosing responses?
- Does the View avoid querying the database or mutating business state directly?
- Are display conditions treated strictly as UX aids rather than authorization mechanisms?
- Is output data escaped and restricted by access rights?
- Can labels, formatting, accessibility, and layout change without modifying business rules?
- Are there separate tests for business logic, presenters, Controllers, templates, and integration flows?

## Conclusion

Keeping the View independent means keeping it focused on presentation and interaction, receiving data via a suitable ViewModel or response contract. The Controller coordinates requests and supplies data; the Model and business services protect application rules and state. Thanks to this boundary, teams can change templates, layouts, languages, devices, or frontend frameworks without duplicating or rewriting business rules.

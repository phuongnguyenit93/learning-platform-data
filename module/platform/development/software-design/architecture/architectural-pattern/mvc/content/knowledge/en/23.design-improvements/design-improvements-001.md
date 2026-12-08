# Identifying Mixed UI and Business Logic Code

In the **MODEL_VIEW_CONTROLLER** module, the application is organized to separate presentation, interaction handling, and business state or rules. A common problem is that UI code starts containing business decisions, or the request-handling layer has to know too many details about how data is displayed. For example, a template calculates order prices on its own, JavaScript decides whether a user is eligible for a refund, or a Controller both queries the database and builds HTML by string concatenation.

This phenomenon is called **mixing presentation logic and business logic**. It causes the same rule to be implemented differently in multiple places, makes testing outside the browser difficult, and makes rules easy to bypass when a feature is invoked via an API or background job. The improvement is to clearly identify each type of logic, place business rules in the Model or use case, place presentation logic in the View, and use the Controller as an adapter for request/response.

## 1. Distinguishing Presentation Logic from Business Logic

The two types of logic are related but serve different purposes:

**Presentation logic** decides how information is presented and how the screen responds to interaction. For example:

- Formatting dates, currency, quantities, and text according to the current locale.
- Choosing colors, icons, or display styles for a status.
- Showing or hiding a UI region based on a state that has already been provided.
- Toggling a loading state, opening a dialog, or switching tabs.
- Selecting a user-friendly message corresponding to a known error code.
- Sorting or grouping data solely to make it easier for the user to read, provided it does not change business meaning.

**Business logic** decides what is allowed to happen in the system and how data must change. For example:

- Whether an order is eligible to be confirmed, cancelled, or refunded.
- Which policy is used to calculate the final price, tax, discount, or shipping fee.
- Whether a user has sufficient limits or meets the conditions to perform a transaction.
- Which rules govern reserving, deducting, or restoring inventory.
- Which state is allowed to transition to which state.
- Which ownership or tenant is allowed to read and modify a resource.

A quick test is to ask: **if the web UI is replaced with a mobile app, an API, or a background job, does this decision still need to be enforced?** If yes, it is likely a business rule and needs to be protected on the server side. If the decision only changes how something looks, it usually belongs to the presentation layer.

## 2. Signs That the Two Types of Logic Are Mixed

Watch for the following signs when reviewing templates, JavaScript, and Controllers:

- The template contains formulas for calculating totals, discounts, taxes, or fees instead of only displaying results provided by the server.
- JavaScript decides on its own whether an operation is valid under business policy and sends a request that the server does not re-check.
- The View accesses a repository, queries the database, or calls a business service directly.
- The Controller builds HTML via string concatenation or contains many UI-formatting statements.
- The same rule is rewritten across templates, JavaScript, and services.
- A form only hides an action button based on status, while the server endpoint does not check that status.
- The View has to know entity structure or persistence relationships to retrieve data.
- Unit tests for pricing rules, permissions, or state transitions have to run a browser to verify.
- Changing a business policy forces edits across multiple templates or JavaScript files.
- Another API cannot reuse the behavior because the decision only lives in the web page code.

Not every conditional expression in a View is wrong. A View needs conditionals to choose how to present data, such as displaying the label "Delivered" when the status is DELIVERED. The problem arises when the View decides which state transitions are allowed, whether a refund is permitted, or how the final price must be calculated.

## 3. Example of Mixing Business Logic in a Template

Suppose an order detail page calculates the total price and decides whether the order can be cancelled:

~~~html
<div th:object="${page}">
  <p>Order: <span th:text="*{code}">ORD-001</span></p>
  <p th:text="*{unitPrice * quantity}">0</p>

  <div th:if="*{status == 'PENDING' and paymentStatus != 'PAID'}">
    <form method="post" action="/orders/cancel">
      <input type="hidden" name="orderId" value="1">
      <button type="submit">Cancel order</button>
    </form>
  </div>
</div>
~~~

This example has two distinct problems:

1. The template calculates the total from unit price and quantity. If the total calculation policy also includes tax, discounts, shipping fees, or rounding rules, the expression in the View will quickly diverge from the server.
2. The template interprets the order cancellation condition itself. Even if the button is hidden, a user can still send the request directly. The server must re-check permissions and status before cancelling.

The View can receive `canCancel` and `formattedTotal` from the server to decide how to present the page. The `canCancel` value is only for user experience; the order cancellation use case must still verify the business conditions at execution time.

## 4. Moving Business Decisions to the Model or Use Case

A use case can compute the result and return data that is ready for the screen:

~~~java
public record OrderDetailView(
        long id,
        String code,
        String statusLabel,
        String formattedTotal,
        boolean canCancel
) {}
~~~

A query service prepares the data:

~~~java
public class GetOrderDetail {
    private final OrderRepository orders;
    private final OrderPolicy orderPolicy;
    private final MoneyFormatter moneyFormatter;

    public OrderDetailView execute(OrderId orderId, UserId viewerId) {
        Order order = orders.findByIdAndViewer(orderId, viewerId)
                .orElseThrow(OrderNotFoundException::new);

        boolean canCancel = orderPolicy.canCancel(order, viewerId);

        return new OrderDetailView(
                order.id().value(),
                order.code(),
                order.status().displayName(),
                moneyFormatter.format(order.total()),
                canCancel
        );
    }
}
~~~

Here, `OrderPolicy` is responsible for business decisions; `MoneyFormatter` handles formatting for presentation; the query service orchestrates data retrieval and prepares the view model. Depending on the architecture, the formatter may live in a presentation adapter rather than the application layer. What matters is that calculating the order amount is performed by domain/application logic, while adding thousand separators or currency symbols is display formatting.

The use case executing the cancellation action must re-check:

~~~java
public class CancelOrder {
    private final OrderRepository orders;
    private final OrderPolicy policy;

    @Transactional
    public void execute(OrderId orderId, UserId actorId) {
        Order order = orders.findByIdAndOwner(orderId, actorId)
                .orElseThrow(OrderNotFoundException::new);

        policy.ensureCanCancel(order, actorId);
        order.cancel();
        orders.save(order);
    }
}
~~~

Do not use the `canCancel` value from the browser as proof of authorization. The client can modify HTML or craft its own requests. Rules are verified in the use case/domain at the time of the operation.

## 5. Controller as a Bridge Between HTTP and the Use Case

The Controller does not need to know pricing formulas or the full UI structure. It receives the request, obtains the authenticated identity, invokes the query/use case, and returns a View:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final GetOrderDetail getOrderDetail;
    private final CancelOrder cancelOrder;

    public OrderController(
            GetOrderDetail getOrderDetail,
            CancelOrder cancelOrder) {
        this.getOrderDetail = getOrderDetail;
        this.cancelOrder = cancelOrder;
    }

    @GetMapping("/{id}")
    public String detail(
            @PathVariable long id,
            @AuthenticationPrincipal AppPrincipal principal,
            Model model) {
        model.addAttribute(
                "page",
                getOrderDetail.execute(new OrderId(id), principal.userId())
        );
        return "orders/detail";
    }

    @PostMapping("/{id}/cancel")
    public String cancel(
            @PathVariable long id,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes flash) {
        cancelOrder.execute(new OrderId(id), principal.userId());
        flash.addFlashAttribute("message", "The order has been cancelled.");
        return "redirect:/orders/" + id;
    }
}
~~~

The Controller handles routing, principal, model, and redirects. The query/use case handles business data. The template only presents the view model. If the same cancellation action is invoked from a REST API or a worker, the rules are still enforced in the use case.

## 6. What Is the View Allowed to Decide?

A View does not need to become a static HTML file. It can still contain reasonable presentation logic:

~~~html
<section th:object="${page}">
  <h1 th:text="*{code}">ORD-001</h1>
  <p th:text="*{statusLabel}">Pending</p>
  <p th:text="*{formattedTotal}">0 VND</p>

  <form th:if="*{canCancel}"
        th:action="@{/orders/{id}/cancel(id=*{id})}"
        method="post">
    <button type="submit">Cancel order</button>
  </form>
</section>
~~~

In the example, the View chooses whether to display the button based on `canCancel`, a value provided by the server. This improves user experience because users do not see inappropriate actions. However, the cancel endpoint must still check permissions and status.

Presentation decisions that generally belong in the View:

- Choosing a label, icon, or CSS class based on an already determined status.
- Showing a content section when optional data is present.
- Iterating over a list and rendering table rows.
- Formatting dates/times or currency according to locale.
- Displaying validation errors next to the corresponding fields.
- Choosing a layout for small or large screens.

Decisions that should live in business logic:

- Which state transitions are valid.
- What final amount must be charged.
- Whether a promotion or refund can be applied.
- Who has permission to operate on a resource.
- Whether limits, inventory, or credit conditions are met.
- Which actions must record an audit entry or emit an event.

## 7. Distinguishing Formatting from Business Calculation

Sometimes a calculation looks like presentation logic when it is actually business logic. Distinguish them by the meaning of the result:

| Task | Logic Type | Appropriate Location |
| --- | --- | --- |
| Display 1,250,000 VND by locale | Formatting | Presentation/formatter |
| Calculate line total from unit price and quantity per sales policy | Business | Domain/application |
| Calculate tax based on regulations and shipping destination | Business | Domain policy/use case |
| Choose green color for paid status | Presentation | View/CSS |
| Decide whether payment is considered complete | Business | Domain/application |
| Convert timestamp to the user's display timezone | Formatting | Presentation |
| Determine payment due date and overdue penalty | Business | Domain/application |
| Hide a column disabled by UI configuration | Presentation | View |
| Prevent a user from viewing data belonging to another tenant | Security/business | Server-side authorization/query |

If the result affects money, permissions, state, obligations, or data consistency, treat it as a business decision. Presenting the already-calculated result belongs to the UI.

## 8. Browser-Side JavaScript Is Not Where Rules Are Protected

JavaScript can support UX by validating data early, performing temporary calculations, or enabling/disabling buttons. For example, when a user changes the quantity, the UI can display an estimated total. However, the server must still recalculate the final value from trusted data and the current policy.

Unsafe example if the server trusts the total sent by the client:

~~~javascript
const total = Number(unitPriceInput.value) * Number(quantityInput.value);
formData.append("total", String(total));
~~~

Users can modify `unitPrice`, `total`, or the request before sending it. The server must not use these values as the source of truth for the transaction.

A better design is to send only allowed input data:

~~~javascript
const payload = {
  productId: Number(productIdInput.value),
  quantity: Number(quantityInput.value)
};

await fetch("/api/orders", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload)
});
~~~

The server loads the product, retrieves the current price, checks inventory, calculates the total, and saves the order. JavaScript can display an estimate, but the final response must come from the server.

## 9. Do Not Let the View Directly Access the Database or Entity Graph

A template calling a repository directly or accessing lazy relationships on a JPA entity can create several problems:

- The View depends on the persistence model and database attribute names.
- Rendering loops can trigger N+1 queries.
- Query logic is hidden in the template, making it hard to observe and test.
- The View can accidentally expose internal fields or sensitive data.
- It is hard to reuse the same data for an API or another UI.

Instead, the query/use case should prepare a ViewModel/DTO containing only the necessary fields:

~~~java
public record CustomerSummaryView(
        String displayName,
        String maskedEmail,
        int activeOrderCount
) {}
~~~

The query service queries and maps the data:

~~~java
public CustomerSummaryView getSummary(UserId userId) {
    Customer customer = customers.findById(userId)
            .orElseThrow(CustomerNotFoundException::new);
    int activeOrders = orders.countActiveByCustomer(userId);

    return new CustomerSummaryView(
            customer.displayName(),
            emailMasker.mask(customer.email()),
            activeOrders
    );
}
~~~

The View receives selected data. If extensive locale-dependent formatting is needed, it can be done in a presentation mapper or template formatter, without letting the template query persistence itself.

## 10. Handling Validation and Errors at the Right Layer

Validation can also become mixed if every rule is written in JavaScript or templates:

- HTML `required`, `min`, and `max` support quick feedback.
- JavaScript can check formats or cross-field relationships to improve UX.
- Request DTO/Bean Validation checks structure and format on the server.
- Use case/Model checks business rules that require current data and protect consistency.

For example, checking that quantity must be greater than 0 can be done in the DTO, but whether the quantity is still in stock must be re-checked in the use case when placing the order. The client may have kept the form open for a long time or someone else may have just bought the remaining stock.

The View should display errors mapped to safe codes or messages. Do not let the template parse stack traces itself or decide how to handle every type of exception. Controller advice or a web adapter can translate business errors into appropriate statuses/responses.

## 11. Authorization and Showing Action Buttons

Hiding a "Delete", "Edit", or "Refund" button is only presentation logic. A user can call the endpoint with `curl`, browser devtools, or another client.

A secure flow includes:

1. The server authenticates the sender.
2. The Controller retrieves the identity from the principal/security context.
3. The use case checks permissions on the specific resource.
4. The Domain Model checks whether the state permits the action.
5. The server updates data and returns the result.
6. The View uses permission info provided by the server to show or hide the corresponding button.

Access permissions must be checked on the server on every operation, even when the UI has hidden the button. Do not accept a permission list or an `isAdmin` flag self-reported by the client as a basis for decisions.

## 12. Testing Once Logic Is Separated

When UI and business logic are mixed, tests often have to run through the entire browser to verify a single rule. After separation, each type of logic can be tested in the appropriate place:

| Test Type | What to Verify |
| --- | --- |
| Domain unit test | Final price, cancellation conditions, state transitions, business limits |
| Use case unit test | Data loaded properly, permissions and policies applied, changes saved |
| Controller test | Route, principal, binding, status, redirect, and ViewModel |
| Template/UI test | Labels, formatting, visible regions, and messages rendered properly |
| Integration test | Queries, transactions, and actual state updates |
| End-to-end test | User completes the flow through the UI without errors |

Example unit test for the order cancellation policy:

~~~java
@Test
void deliveredOrderCannotBeCancelled() {
    Order delivered = OrderFixture.delivered();

    assertThrows(
            InvalidOrderStateException.class,
            delivered::cancel
    );
}
~~~

This example test verifies the rule directly in the Model. There is no need to launch a template engine or browser to prove that a delivered order cannot be cancelled.

A Controller test can verify that `canCancel` is put into the ViewModel, while a UI test verifies that the button is only shown when that value is `true`. Another integration test must send a cancellation request directly when the condition is no longer true and verify that the server rejects it.

## 13. Refactoring Code That Mixes UI and Business Logic

You do not need to rewrite the entire View or Controller at once. You can handle it screen by screen:

1. **List existing decisions:** find formulas, conditions, queries, and actions in templates, JavaScript, and Controllers.
2. **Classify each piece:** determine whether it is formatting, UI state, structural validation, a business rule, or authorization.
3. **Find the source of truth:** identify which Model/use case must own the rule and which data is allowed as input.
4. **Create a DTO/ViewModel:** provide calculated data and flags for presentation.
5. **Move rules to the server:** place invariants in entities/domain policies and orchestrate in use cases.
6. **Keep the Controller as an adapter:** receive requests, extract the principal, invoke the use case, and map the response.
7. **Reduce logic in the View:** keep formatting, list iteration, and display conditionals; remove business formulas and queries.
8. **Keep JavaScript in a UX role:** it can show estimates or do early checks, but must not replace server-side validation/authorization.
9. **Write tests along boundaries:** business unit tests, controller tests, template/UI tests, and direct endpoint tests.
10. **Remove duplicate code:** delete old formulas or conditions after confirming the new flow works properly.

In the first refactor pass, keep routes and response contracts unchanged if possible. This reduces the scope of change and makes regressions easier to spot.

## 14. Before and After Separation Examples

| Before Separation | After Separation |
| --- | --- |
| Template calculates total amount itself | Use case/domain calculates amount; View receives `formattedTotal` |
| JavaScript decides whether a refund is allowed | Server checks permissions and status; JS only improves interaction |
| Controller queries multiple tables and computes policy itself | Query/use case orchestrates queries and policy |
| View calls entity getters triggering lazy queries | Query service returns a ViewModel with necessary fields |
| Template parses exceptions itself | Adapter maps errors; View shows safe messages |
| Multiple places duplicate state transition conditions | Domain Model protects a single unified rule |

Separation does not aim to move every expression out of the View. The goal is for every decision to have a clear owner and be independently testable.

## 15. Common Incorrect Separation Patterns

| Approach | Problem | How to Handle |
| --- | --- | --- |
| Moving every expression out of the template | View becomes hard to read and needs many intermediary layers | Keep simple presentation logic in the View |
| Moving all conditions into one large service | Creates a God Service instead of a Fat Controller | Split by use case and domain responsibility |
| Letting JavaScript calculate price and trusting it on the server | Client can tamper with data | Server recalculates from trusted data sources |
| Using the `canEdit` flag to protect an endpoint | Users can call the endpoint directly | Check permissions on the server for every operation |
| Passing the entire entity to the View | Exposes data and couples View to persistence | Use a DTO/ViewModel with minimal fields |
| Putting formatters into domain entities | Domain becomes coupled to locale and display details | Separate formatters in the presentation layer |
| Creating a ViewModel containing new business rules | Rules become hidden inside mappers | ViewModel only carries already-decided data |
| Testing only through the UI | Hard to tell if a bug is business or presentation | Test domain, use case, and UI at each layer |

## 16. Checklist for Reviewing an MVC Screen

When reviewing a screen or endpoint, ask yourself:

- Does the template calculate prices, fees, taxes, or state transition conditions itself?
- Is JavaScript being treated as the sole place for validation or authorization?
- Does the Controller directly query multiple repositories and make business decisions?
- Does the View access the entity graph or persistence layer?
- Does data passed to the View go through a clear DTO/ViewModel?
- Are display flags like `canCancel` treated as UX hints rather than security barriers?
- Does the use case re-check conditions at execution time?
- Does the Domain Model protect important invariants?
- Is currency/date formatting separated from business calculations?
- Can business rules be tested without a browser?
- Is the same rule duplicated across template, JavaScript, and server?

If the answers reveal that an important decision sits in the View or only exists on the client, move it to the server before optimizing presentation.

## 17. Process for Designing a New Feature with Clear Boundaries

When building a new MVC feature:

1. Clearly specify the business action and the conditions for the action to be valid.
2. Define the input data the client is allowed to send.
3. Authenticate identity and check access permissions on the server.
4. Place rules and invariants in the Model/domain policy.
5. Create a use case to orchestrate queries, data modifications, and transactions.
6. Prepare a DTO/ViewModel containing only data needed for the screen.
7. Let the Controller handle the request, invoke the use case, and select the View/response.
8. Let the View format and present data; let JavaScript assist interaction.
9. Test business logic, HTTP protocol, and rendering separately.
10. Re-check the endpoint with direct requests to ensure clients cannot bypass rules.

## Conclusion

Mixed UI and business logic code appears when Views or JavaScript decide business values, permissions, or states on their own, or when Controllers must know too many presentation details. Let the Model/domain policy protect rules, the use case orchestrate actions, the Controller act as an HTTP adapter, and the View handle only formatting, presentation, and interaction feedback. A DTO/ViewModel establishes a clear data contract; testing each layer separately ensures rules are applied consistently whether the feature is invoked from the web, an API, or a background job.

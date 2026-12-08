# View Querying or Updating Data Directly

In the Model–View–Controller (MVC) pattern, the View is responsible for presenting data and providing UI feedback to the user. A common design mistake is letting templates, UI components, or View-layer JavaScript call repositories, ORMs, or SQL queries directly; another mistake is letting page rendering silently modify data. At first, this approach seems fast because there are fewer intermediate layers, but over time it makes queries hard to control, scatters business rules, leaves access permissions easy to overlook, and makes testing difficult.

A clearer boundary is: the Controller receives requests and orchestrates; the application/query service fetches data or executes a use case; the Model/domain protects state and rules; the repository interacts with persistence; and the View receives a prepared presentation model and only renders it. In SPA interfaces, components may initiate API requests, yet querying and mutating data on the server still go through the API adapter and application boundary.

## 1. Role of the View in MVC

The View transforms prepared data into content that the user can see or interact with. In server-rendered applications, the View is usually an HTML template; in an SPA, it is a UI component; in an API, the serializer/response mapper also belongs to the adapter's presentation area.

A View may:

- Display lists, details, messages, and statuses.
- Iterate over elements in a ViewModel.
- Show or hide UI elements based on supplied data.
- Format dates, numbers, currencies, and simple display labels.
- Collect data from forms or UI events.
- Initiate an HTTP request to an endpoint when the user performs an action.

A View should not:

- Call repositories, `EntityManager`, ORM sessions, or SQL.
- Load entities and persistence relationships itself to build a page.
- Decide or enforce business rules itself.
- Mutate domain state merely because a user opened a page.
- Open transactions or control commit/rollback.
- Send emails, charge payments, reserve items, or create data as a side effect of rendering.
- Use browser-submitted information as proof of identity or access permissions.

A View can initiate a request, but that request must be processed across the application boundary. For example, when a user clicks "Cancel Order", the View submits a POST form to the Controller; the Controller calls the cancel-order use case; the use case checks permissions and state and then persists the change. The View does not call `orderRepository.delete(...)` directly.

## 2. Why Querying in the View Is a Mistake

Example of a Thymeleaf template querying a repository directly inside an expression:

```html
<tr th:each="order : ${@orderRepository.findByCustomerId(customerId)}">
    <td th:text="${order.orderNumber}"></td>
    <td th:text="${order.total}"></td>
</tr>
```

The template is deciding where to fetch data from and calling persistence during rendering. This creates several problems:

1. **Mixed responsibilities:** The View handles presentation while also knowing about repositories and how data is stored.
2. **Hard to test:** Testing the template may require a database, transactions, and ORM configuration.
3. **Hard to optimize:** Queries live inside templates, making it difficult to see the overall query plan, invocation count, and filter conditions.
4. **Hard to reuse:** The same screen might be called from multiple Controllers, yet the template queries data in one fixed way.
5. **Hard to authorize:** Query conditions may omit tenant or owner scoping.
6. **Persistence coupling:** Changing repositories, ORM, or query approaches can force template edits.

An even more dangerous situation is when the View calls a lazy method on an entity. A loop displaying 50 orders can trigger 50 separate queries to fetch customers or order lines. This is an N+1 query bug that is often hard to spot just by looking at the final HTML.

### The View Can Trigger Queries Indirectly

Even if the template does not call a repository directly, it can still trigger queries if it receives an entity with lazy relationships:

```java
public class Order {
    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
```

```html
<span th:text="${order.customer.displayName}"></span>
```

When the template reads `order.customer.displayName`, the ORM may load `Customer` during rendering. If a list has many orders, each read can generate an extra query. As a result, performance depends on how the template accesses properties, and queries become unpredictable.

The solution is to fetch exactly the data needed for display in a query service, map it to a DTO/ViewModel, and pass flat or appropriately structured data to the View. Templates do not need to know about ORM relationships.

## 3. Why Updating Data in the View Is Even More Dangerous

A View should not modify data when rendered. For example, do not call `markAsRead`, `decreaseInventory`, `recordVisit`, or `cancelOrder` from a template expression. Opening or refreshing a page can repeat the side effect.

Common problems:

- The user refreshes the page and the operation executes again.
- Browser prefetching, crawlers, or proxy retries on GET URLs cause unintended mutations.
- Users do not understand why merely opening a page changed state.
- It is hard to determine the actor, timing, and origin of the operation.
- CSRF and authorization are difficult to enforce consistently.

Example of why GET should not be used to cancel an order:

```html
<a th:href="@{/orders/{id}/cancel(id=${order.id})}">
    Cancel order
</a>
```

If this endpoint modifies data, a GET link can be triggered when a user opens the link, a browser prefetches the URL, or an automated crawler visits paths. GET is designed for safe operations that do not cause business mutations.

Instead, the View submits a POST form:

```html
<form th:action="@{/orders/{id}/cancel(id=${order.id})}"
      method="post">
    <input type="hidden" name="reason" value="CUSTOMER_REQUEST">
    <button type="submit">Cancel order</button>
</form>
```

In applications using Spring Security with Thymeleaf integration, a CSRF token is usually added automatically to forms with `th:action`. Without automatic integration, the token must be sent according to the configured CSRF mechanism. The Controller must still authenticate the user and verify permissions; having a token does not replace authorization.

## 4. The Right Flow: Controller Prepares Data, View Only Renders

A typical read flow:

```mermaid
flowchart TD
    B["Browser sends GET /orders"] --> C["OrderController"]
    C --> Q["ListOrdersQueryService"]
    Q --> R["OrderRepository / Projection"]
    R --> DB[("Database")]
    DB --> R
    R --> Q
    Q --> VM["OrderListViewModel"]
    VM --> C
    C --> V["View / Template"]
    V --> H["HTML response"]
```

The Controller does not need to contain SQL or business rules. It converts request parameters into a query, calls the application service, and puts the result into the model for the View.

### Defining the Data Contract for the View

Instead of passing the `Order` entity, create a DTO containing only the data needed for display:

```java
public record OrderListItemView(
    UUID id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    String currencyCode,
    Instant createdAt
) {}

public record OrderListPageView(
    List<OrderListItemView> items,
    int page,
    int pageSize,
    boolean hasNext
) {}
```

This DTO has no repository, lazy relationships, or state-mutating methods. It describes the data the list screen needs.

### Query Service Fetches the Data

```java
public record ListOrdersQuery(
    OrderStatus status,
    int page,
    int size
) {}

public interface ListOrdersUseCase {
    OrderListPageView execute(ListOrdersQuery query);
}
```

The application layer receives the verified identity through a small abstraction:

```java
public record Actor(UUID id, UUID tenantId) {}

public interface CurrentActor {
    Actor get();
}
```

The repository can return a projection dedicated to the list query:

```java
public record OrderListRow(
    UUID id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    String currencyCode,
    Instant createdAt
) {}
```

Illustrative repository contract:

```java
public interface OrderRepository {
    Page<OrderListRow> findRowsVisibleTo(
        UUID actorId,
        UUID tenantId,
        OrderStatus status,
        Pageable pageable
    );
}
```

The query implementation must filter by `actorId`/`tenantId` and select only the columns in the projection; JPQL constructor expressions, Criteria API, or an appropriate query builder can be used.

The use case implementation calls the repository and maps the result:

```java
@Service
@RequiredArgsConstructor
public class ListOrdersService implements ListOrdersUseCase {
    private final CurrentActor currentActor;
    private final OrderRepository orders;

    @Override
    @Transactional(readOnly = true)
    public OrderListPageView execute(ListOrdersQuery query) {
        Actor actor = currentActor.get();
        int page = Math.max(query.page(), 0);
        int size = Math.min(Math.max(query.size(), 1), 100);

        Page<OrderListRow> result = orders.findRowsVisibleTo(
            actor.id(),
            actor.tenantId(),
            query.status(),
            PageRequest.of(page, size, Sort.by("createdAt").descending())
        );

        List<OrderListItemView> items = result.getContent().stream()
            .map(row -> new OrderListItemView(
                row.id(),
                row.orderNumber(),
                row.customerName(),
                row.status(),
                row.total(),
                row.currencyCode(),
                row.createdAt()
            ))
            .toList();

        return new OrderListPageView(
            items,
            result.getNumber(),
            result.getSize(),
            result.hasNext()
        );
    }
}
```

`OrderListRow` is a projection DTO returned by the repository. Queries must enforce user/tenant scoping on the server side; do not accept an arbitrary `customerId` from a template or query string and trust it as the permitted scope. This example illustrates the structure; field names and repositories should be adjusted to fit the real domain.

### Controller Orchestrates the Request

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/orders")
public class OrderPageController {
    private final ListOrdersUseCase listOrders;

    @GetMapping
    public String list(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) OrderStatus status,
            Model model) {

        OrderListPageView result = listOrders.execute(
            new ListOrdersQuery(status, page, size)
        );
        model.addAttribute("orders", result);
        return "orders/list";
    }
}
```

The Controller simply translates the request into a query and attaches the result to the model. The application service is responsible for resolving the actor, enforcing authorization, and fetching data. The View does not know where the repository lives.

### Template Only Displays the ViewModel

```html
<table>
  <tbody>
    <tr th:each="order : ${orders.items}">
      <td th:text="${order.orderNumber}"></td>
      <td th:text="${order.customerName}"></td>
      <td th:text="${order.status}"></td>
      <td th:text="${order.total + ' ' + order.currencyCode}"></td>
    </tr>
  </tbody>
</table>
```

The string concatenation expression uses Thymeleaf syntax and only reads fields already present in the ViewModel. The template does not call repositories, traverse entity relationships, or perform business calculations.

## 5. The Right Update Flow: View Sends a Command via Controller

When a user performs an action, the View collects input and sends a request to the Controller. The Controller invokes a use case that modifies data. The domain model checks invariants, the repository saves the state, and the Controller returns a redirect or response.

```mermaid
flowchart TD
    U["User clicks Cancel order"] --> F["Form POST /orders/{id}/cancel"]
    F --> C["OrderCommandController"]
    C --> A["CancelOrderUseCase"]
    A --> P["Authorization + Domain rule"]
    P --> R["OrderRepository"]
    R --> DB[("Database")]
    DB --> R
    R --> A
    A --> C
    C --> PRG["Redirect after POST / result page"]
    PRG --> V["View renders new state"]
```

Controller example:

Minimal command and form contracts:

```java
public record CancelOrderForm(@NotBlank String reason) {}

public record CancelOrderCommand(UUID orderId, String reason) {}

public interface CancelOrderUseCase {
    void execute(CancelOrderCommand command);
}
```

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/orders")
public class OrderCommandController {
    private final CancelOrderUseCase cancelOrder;

    @PostMapping("/{id}/cancel")
    public String cancel(
            @PathVariable UUID id,
            @Valid @ModelAttribute CancelOrderForm form,
            BindingResult errors,
            RedirectAttributes redirect) {

        if (errors.hasErrors()) {
            redirect.addFlashAttribute("error", "Invalid cancellation reason");
            return "redirect:/orders/" + id;
        }

        cancelOrder.execute(new CancelOrderCommand(id, form.reason()));
        redirect.addFlashAttribute("message", "Order has been cancelled");
        return "redirect:/orders/" + id;
    }
}
```

The use case must independently verify that the actor has permission to cancel the order and that the order is in a cancellable state. Do not rely on whether the Cancel button appeared in the View. Users can send requests directly using other tools.

### Using Post/Redirect/Get

After handling a POST successfully, the Controller can redirect to a GET page. This prevents refreshing the result page from accidentally resubmitting the form in normal browser flows. PRG does not replace idempotency or concurrency control for actions that may be submitted repeatedly due to retries or multiple tabs.

## 6. What the View Is Allowed to Compute vs. What Must Move Out

Not every expression in a View is wrong. The crucial boundary is whether the expression is purely for presentation or is accessing data or making business decisions.

| Task | Allowed in View? | Appropriate Location |
|---|---|---|
| Iterating over a list already in the ViewModel | Yes | View |
| Displaying a prepared status label | Yes | View or Presenter |
| Formatting dates/numbers by locale | Possible, if simple | Presenter/formatter or pure template helper |
| Calculating totals, taxes, or discounts | No | Domain/application service |
| Checking if a user has permission to cancel an order | No | Authorization policy/use case |
| Reading a list of orders from the database | No | Query service/repository |
| Marking an order as paid | No | Command use case/domain |
| Showing a button based on a provided permission flag | Yes, for UX | View; server must still enforce permissions |
| Sending a request to an API when a button is clicked | May initiate | View/client API layer calling an endpoint |

For example, the View can render a "Cancel Order" button if `canCancel` in the ViewModel is `true`. Yet `canCancel` only helps the UI reflect current permissions. `CancelOrderUseCase` must still recheck permissions and state at execution time.

## 7. ViewModels Help Prevent Persistence Leakage

Passing an entity directly into the View often creates coupling between the template and the database model:

```java
// Avoid: template receives an entity with ORM relationships.
model.addAttribute("order", orderEntity);
```

Templates may inadvertently access internal fields, lazy relationships, or attributes not meant for users. When the entity changes, the UI may break along with it.

Instead, create a dedicated ViewModel:

```java
public record OrderDetailsView(
    String orderNumber,
    String customerName,
    String shippingAddress,
    String statusLabel,
    String totalText,
    List<OrderLineView> lines,
    boolean canCancel
) {}
```

Query data and order lines used by the presenter can have their own contracts:

```java
public record OrderLineData(
    String productName,
    int quantity,
    BigDecimal lineTotal
) {}

public record OrderDetailsData(
    String orderNumber,
    String customerName,
    String shippingAddress,
    OrderStatus status,
    BigDecimal total,
    String currencyCode,
    List<OrderLineData> lines
) {}

public record OrderLineView(
    String productName,
    int quantity,
    String lineTotalText
) {}
```

The presenter builds the ViewModel from queried data and checked context:

```java
@Component
@RequiredArgsConstructor
public class OrderDetailsPresenter {
    private final MessageSource messages;

    public OrderDetailsView present(
            OrderDetailsData data,
            boolean canCancel,
            Locale locale) {

        String statusLabel = messages.getMessage(
            "order.status." + data.status().name(),
            null,
            locale
        );

        return new OrderDetailsView(
            data.orderNumber(),
            data.customerName(),
            data.shippingAddress(),
            statusLabel,
            formatMoney(data.total(), data.currencyCode(), locale),
            data.lines().stream().map(this::presentLine).toList(),
            canCancel
        );
    }
}
```

This is an abbreviated example; `formatMoney` and `presentLine` are pure presentation functions that must be implemented or delegated to a formatter. The presenter does not query repositories and does not mutate entities. The ViewModel contains only data suitable for the current screen.

## 8. SPA Components Should Not Access Persistence Either

In an SPA, the View is typically React, Vue, Angular, or similar components. Components can call `fetch` or an API client to load data; that does not mean components should access the database.

A maintainable structure:

```text
orders/
  components/
    OrderList.tsx
    OrderRow.tsx
  api/
    orderClient.ts
  state/
    orderQueries.ts
```

Components focus on rendering and emitting events:

```tsx
function OrderList() {
  const { data, isLoading, error } = useOrders();

  if (isLoading) return <Loading />;
  if (error) return <ErrorMessage />;

  return (
    <ul>
      {data.items.map(order => (
        <li key={order.id}>
          <span>{order.orderNumber}</span>
          <span>{order.statusLabel}</span>
        </li>
      ))}
    </ul>
  );
}
```

The API client is responsible for HTTP communication:

```typescript
export async function fetchOrders(): Promise<OrderListResponse> {
  const response = await fetch("/api/v1/orders");
  if (!response.ok) {
    throw new Error("Unable to load order list");
  }
  return response.json();
}
```

On the server side, there are still API Controllers, use cases, policies, and repositories. Components must never embed database connection strings, database credentials, or direct queries in the browser. Business rules and authorization must be verified on the server.

For small apps, calling `fetch` from a hook or component may be acceptable. As the app grows, separating the API client and state/query layer helps manage caching, retries, errors, and data synchronization more clearly. Regardless of how it is organized, components still do not own persistence logic.

## 9. Security and Access Control Consequences

Querying in the View can bypass policies that a query service normally enforces. For instance, a template might call `findById(orderId)` without filtering by owner or tenant. If a user changes the ID in the URL, the page could display someone else's data.

Principles to uphold:

- Do not let the View choose the tenant or actor from untrusted data.
- Query services apply data scoping according to the authenticated identity.
- Command use cases check permissions on resources at mutation time.
- Hiding buttons in the View is only UX, not a protection mechanism.
- Use GET only for safe operations; use appropriate HTTP methods for mutations with CSRF protection when authenticating via cookies.
- Never display exceptions, SQL, tokens, or sensitive data in templates.

A single View may be used by multiple roles. Build a ViewModel appropriate for the current permissions and avoid sending sensitive fields to the client unnecessarily.

## 10. Performance Impact

Querying inside templates often makes the query count unpredictable. A page may look simple yet trigger numerous ORM accesses while rendering.

Common issues:

- N+1 queries when iterating over entities and accessing lazy relationships.
- Overfetching when a template receives a large entity graph but displays only a few fields.
- Counts or aggregates computed by loading all records into memory.
- Repeated queries when a fragment is rendered multiple times.
- Caching becomes hard to control because data is fetched implicitly during rendering.

Solutions:

1. List the exact fields needed for display on each screen.
2. Use projections or query DTOs to fetch only the necessary data.
3. Paginate and filter at the database level.
4. Aggregate via queries when consistent with business rules.
5. Measure query count and rendering time.
6. Only add caching once permission policies, data freshness, and invalidation are understood.

Do not switch every ORM relationship to `EAGER` just so templates work. That can cause every screen to load extra data even when unnecessary. Choose fetch plans per use case and inspect the actual SQL.

## 11. Shared Fragments and Components Must Also Respect Boundaries

Template fragments, layouts, or shared components can accept a ViewModel and render part of the UI. They should not call services or repositories themselves to supplement data.

Example fragment displaying customer summary:

```html
<section th:fragment="customerSummary(customer)">
    <h2 th:text="${customer.displayName}"></h2>
    <span th:text="${customer.email}"></span>
</section>
```

The Controller or presenter supplies the already-queried and authorized `customer`. The fragment only renders fields present in its input data.

If multiple pages need the same auxiliary data, consider:

- Having each screen's query service prepare its data.
- A controller advice or model attribute provider only for shared, rarely changing reference data with no side effects.
- A dedicated component/application service if it represents a meaningful use case.

Do not turn a model attribute provider into a place that runs heavy queries on every request. Shared data also needs measurement, authorization, and a clear lifecycle.

## 12. Testing to Ensure the View Only Presents

Separating queries and commands from the View creates clear testing boundaries:

| Test Type | What to Verify |
|---|---|
| Query service unit test | Filtering, pagination, authorization, and data mapping |
| Presenter unit test | Labels, formatting, and correct ViewModel |
| Controller test | Request translated to query/command; correct model or response |
| Template test | Renders properly with sample ViewModel without needing a repository |
| Repository integration test | Accurate projections, joins, and query scoping |
| Security test | Cannot read or update unauthorized data |
| Performance test | Query count, response time, and appropriate row counts |

Example Controller test with MockMvc:

```java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .with(user("customer")))
    .andExpect(status().isOk())
    .andExpect(view().name("orders/list"))
    .andExpect(model().attributeExists("orders"));
```

This example verifies that the Controller returns the expected View and model. Separate unit tests for the query service verify the data; repository integration tests verify SQL/projections. Do not mock every layer in one test and conclude that the real query is correct.

### Detecting Queries Triggered During Rendering

In server-rendered MVC, SQL statistics or a query counter can be used in integration tests:

- Hit the endpoint to load a list.
- Count queries before and after rendering.
- Increase the dataset from a few records to many records.
- Verify that the query count does not grow linearly unexpectedly.

A well-designed template generates no new queries when simply reading ViewModel properties. If query count grows with the number of displayed rows, check for lazy entity relationships or hidden service calls inside the template.

## 13. Workflow for Refactoring a View That Accesses Data

Suppose a template is currently calling a repository to fetch an order list:

1. **Identify the data used.** List the exact columns, relationships, filters, and actions the screen needs.
2. **Create a ViewModel.** Include only fields needed for rendering; hold no entities or repositories.
3. **Create a query/use case.** Move filter conditions, user scoping, pagination, and projections into the query service.
4. **Move the query call to the Controller.** The Controller calls the use case and attaches the ViewModel to the model.
5. **Update the template.** Replace query expressions or lazy accesses with reads from ViewModel properties.
6. **Separate write operations.** Every action button sends a request to a Controller/API and invokes a command use case.
7. **Add security checks.** Enforce server-side authorization, CSRF for cookie-authenticated forms, and input validation.
8. **Test and re-measure.** Verify rendered output, query count, access permissions, and side effects.

There is no need to create a new class for every template expression. The goal is to place queries and behavior at meaningful boundaries with data contracts clear enough to test and maintain.

## 14. Common Wrong Practices

| Practice | Consequence | Fix |
|---|---|---|
| Calling repositories from Thymeleaf/JSP | View depends on persistence | Query service prepares ViewModel |
| Accessing lazy relationships in templates | N+1 queries and session errors | Flat projections/DTOs |
| Putting full entities into the model | Field leakage and ORM coupling | Screen-specific ViewModels |
| Calling mutating methods inside render expressions | Side effects when opening/refreshing a page | POST/PATCH/DELETE to command endpoints |
| Using GET to delete or cancel | Crawlers/prefetching can trigger mutations | Use appropriate mutating HTTP methods, CSRF, and authorization |
| Hiding buttons and treating it as authorization | Direct requests can still execute | Server checks permissions in the use case |
| Calculating taxes/prices in templates | Business rules become scattered | Domain/application service |
| SPA components calling the database directly | Exposes credentials and bypasses server policy | API client calls backend |
| Fragments calling services themselves | Hidden queries, hard to control | Pass data via model/ViewModel |
| Using global model providers for heavy queries | Every page pays the query cost | Query per screen's actual needs |

## 15. View Review Checklist

- Does the template/component only read passed-in data, or does it call services/repositories?
- Does the View receive ORM entities or access lazy relationships?
- Can rendering cause side effects or mutate state?
- Does GET remain safe and refrain from mutating business data?
- Do action forms submit requests to explicit endpoints with CSRF protection when needed?
- Does the Controller coordinate queries/commands rather than holding SQL and complex rules?
- Do application/domain layers check permissions and invariants on the server?
- Does the ViewModel contain only necessary data, avoiding sensitive fields?
- Are computations in the View purely presentational rather than making business decisions?
- Are queries paginated, filtered, and free of N+1 issues?
- Do shared fragments/components contain hidden queries?
- Do tests verify models, templates, authorization, and query counts?

## Conclusion

The View is for presenting data and collecting interactions, not for accessing persistence or executing business logic. For read flows, the Controller invokes a query/use case to obtain a DTO or ViewModel and passes it to the template to render. For write flows, the View sends a command via a request to the Controller/API; the application service and domain verify permissions and state and save the changes. This organization keeps queries observable and optimizable, prevents N+1 queries, protects data, and makes each part of MVC easier to test.

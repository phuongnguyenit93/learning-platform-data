# One Screen Coordinating Multiple Models and Controllers

## 1. Context: A Screen Often Needs Multiple Data Sources

In real-world applications, a screen rarely displays just a single business object. A sales dashboard page may simultaneously display revenue, new orders, inventory, and actionable alerts. Each data region can belong to a different business domain and a different Model.

Similarly, users can perform multiple kinds of actions right on the same screen: filtering a list, paginating, confirming an order, updating customer details, or refreshing a chart. Those actions do not necessarily belong to the same Controller.

MVC still applies in that situation. What is needed is defining the boundaries of each responsibility and how the parts coordinate:

- **View** is the composite screen or a collection of smaller UI regions.
- **Model** can comprise multiple domain models and data objects dedicated to the screen.
- **Controller** receives each type of interaction, coordinates business logic, and returns data or responses for the corresponding UI region.

A screen can use multiple Models and multiple Controllers without turning everything into one giant object. The design must ensure data is aggregated consistently, actions route to the right handler, and each component remains independently testable.

## 2. Distinguishing Multiple Models and Multiple Controllers

### 2.1. One View Using Multiple Models

A View may need data from multiple business models. For instance, an order detail screen needs:

- `Order`: order number, status, creation date, and line items.
- `Customer`: name, shipping address, and displayable contact information.
- `Payment`: payment method and status.
- `Shipment`: carrier and delivery status.

These Models have their own lifecycles and rules. An order can be cancelled under order rules; a payment can be refunded under payment rules; shipment status can be updated from an external system. The View aggregates their information so the user has a seamless experience.

Do not merge Models into one giant domain class just because they appear together on one screen. Instead, create a **View Model** or **Page Model** as a data contract tailored for the screen. This object aggregates the fields needed for presentation, while the business Models continue owning their own rules.

### 2.2. One View Receiving Interactions from Multiple Controllers

A screen can have multiple interactive regions, and each region can send requests to a different Controller or action. For example:

- A list filter sends a request to `OrderController`.
- An order confirmation button calls a handler action in `OrderController`.
- A customer info panel sends an update request to `CustomerController`.
- A payment widget calls an endpoint belonging to `PaymentController`.

In server-side web applications, each specific HTTP request is usually mapped by the router to one handler or action. Thus, when a user interacts with multiple regions on the same page, the browser may send different requests to multiple Controllers. Those Controllers can return a new page, a redirect, JSON, or an HTML fragment to update a UI region.

In browser-side applications, a page can also consist of multiple components. Each component manages a group of events and calls a corresponding controller, command handler, or API. A page-level controller can coordinate shared data while region-level controllers handle local interactions.

### 2.3. Do Not Equate the Business Model with View Data

The word *Model* can refer to several kinds of objects. Distinguish:

| Type | Role | Example |
|---|---|---|
| Domain Model | Protects state and rules of a business domain | `Order`, `Customer`, `Payment` |
| Data Transfer Object (DTO) | Transfers data across layers or over an API | `OrderSummaryDto` |
| View Model / Page Model | Supplies data designed for a single screen | `OrderDetailPageModel` |
| Framework Model | Attribute container Controller passes to View template | `org.springframework.ui.Model` |

A Page Model can aggregate DTOs from multiple business domains. It is not necessarily a Domain Model and should not become the place holding all business rules merely because the screen needs data from multiple sources.

## 3. Screen-Level Coordination Architecture

A common organization uses a **Page Controller** as the entry point for the page. The Page Controller calls an application layer or query service to prepare the aggregated data. This layer coordinates domain services and returns a Page Model for the View.

```mermaid
flowchart TD
    B[Browser] --> R[Router]
    R --> PC[Page Controller]
    PC --> QS[Dashboard Query / Application Service]
    QS --> OS[Order Model / Service]
    QS --> CS[Customer Model / Service]
    QS --> IS[Inventory Model / Service]
    OS --> DB1[(Order Repository)]
    CS --> DB2[(Customer Repository)]
    IS --> DB3[(Inventory Repository)]
    QS --> PM[Dashboard Page Model]
    PM --> V[Dashboard View]
    V --> B
```

This flow has the following characteristics:

1. The Router selects the Page Controller based on the request.
2. The Page Controller calls an application service responsible for preparing page data.
3. The application service retrieves data from the relevant services or Models.
4. Data is mapped into a Page Model containing only information needed for display.
5. The Controller passes the Page Model to the View to render the screen.

The Page Controller does not need to know query details of each domain. Business services also do not need to know whether they are being used by a dashboard page or another API. This boundary supports reusing business logic and changing the UI with less impact.

## 4. Example: Sales Dashboard Page with Spring MVC

Suppose a dashboard page needs to display three regions: recent orders, inventory metrics, and featured customer information. Each region is supplied by a separate business service.

### 4.1. Defining Data for the Page

```java
public record RecentOrderItem(
        String orderNumber,
        String customerName,
        String status,
        BigDecimal total) {}

public record InventorySummary(
        long lowStockCount,
        long outOfStockCount) {}

public record CustomerSummary(
        String displayName,
        int activeOrderCount) {}

public record SalesDashboardPageModel(
        List<RecentOrderItem> recentOrders,
        InventorySummary inventory,
        CustomerSummary featuredCustomer) {}
```

`SalesDashboardPageModel` is the data contract for the screen. It brings together the parts needed for presentation without exposing entire entities or storage structures of each domain.

### 4.2. Application Service Aggregating Data

```java
@Service
public class SalesDashboardQueryService {
    private final OrderService orderService;
    private final InventoryService inventoryService;
    private final CustomerService customerService;

    public SalesDashboardQueryService(
            OrderService orderService,
            InventoryService inventoryService,
            CustomerService customerService) {
        this.orderService = orderService;
        this.inventoryService = inventoryService;
        this.customerService = customerService;
    }

    public SalesDashboardPageModel loadDashboard() {
        List<RecentOrderItem> orders = orderService.findRecentForDashboard();
        InventorySummary inventory = inventoryService.getSummary();
        CustomerSummary customer = customerService.findFeaturedCustomer();

        return new SalesDashboardPageModel(orders, inventory, customer);
    }
}
```

This aggregation class coordinates reading data for a specific use case. Order creation rules still belong to `OrderService`; inventory rules belong to `InventoryService`; customer rules belong to `CustomerService`. The aggregation service is responsible for combining results and mapping them into page data.

For independent queries that do not depend on ordering, parallel execution can be considered to reduce response time. When doing so, limit resources, set timeouts, handle partial failures, and ensure calls do not cause state contention. The example above uses sequential calls to keep the presentation simple.

### 4.3. Page Controller Selects the View

```java
@Controller
@RequestMapping("/sales")
public class SalesDashboardController {
    private final SalesDashboardQueryService queryService;

    public SalesDashboardController(SalesDashboardQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/dashboard")
    public String dashboard(Model viewModel) {
        SalesDashboardPageModel page = queryService.loadDashboard();
        viewModel.addAttribute("dashboard", page);
        return "sales/dashboard";
    }
}
```

The Controller only receives the request, calls the application service, puts data into the framework Model, and selects the template. `Model` in the method signature is `org.springframework.ui.Model`, acting as an attribute container for the View. Business data is aggregated inside `SalesDashboardPageModel`.

### 4.4. View Split Into Smaller Regions

The `sales/dashboard` template can be divided into fragments or components:

```text
sales/dashboard
├── dashboard-header
├── recent-orders
├── inventory-summary
└── featured-customer
```

Each fragment receives exactly the slice of data it needs. `recent-orders` receives the order list; `inventory-summary` receives inventory metrics; `featured-customer` receives customer info. This structure keeps the View readable and allows each region to change independently.

## 5. When Are Multiple Controllers Needed for the Same Screen?

Not every screen needs multiple Controllers. Choose one of the following approaches based on the interaction style.

### 5.1. One Page Controller for Initial Page Load

When all data can be loaded together and users primarily navigate via traditional requests, a single Page Controller is usually sufficient. It aggregates the Page Model and returns a complete HTML page.

### 5.2. Multiple Endpoints for Independent Actions

If individual regions need to update separately, each action can use its own endpoint:

| Screen region | Example endpoint | Responsibility |
|---|---|---|
| Order filter | `GET /api/orders?status=OPEN` | Query list by condition |
| Confirm order | `POST /api/orders/{id}/confirm` | Execute order state transition |
| Refresh inventory | `GET /api/inventory/summary` | Fetch latest inventory metrics |
| Update contact | `PATCH /api/customers/{id}/contact` | Update permitted contact data |

These endpoints can belong to different Controllers. The View calls the corresponding endpoint and updates only the relevant UI region. Each Controller must still verify permissions, input data, and business conditions through the appropriate layer.

### 5.3. Controllers for Individual Browser-Side Components

In client-side applications, a screen can be split into independent components. For example, `RecentOrdersController` manages filters and pagination; `InventoryWidgetController` handles reloading inventory metrics; `CustomerPanelController` handles the contact form. A page-level controller can supply shared state or coordinate events across regions.

Components should communicate via explicit contracts such as props, events, commands, or shared services. Avoid letting one component's controller directly access private variables of another component, as that creates hard-to-control coupling.

## 6. Coordinating Data and State Across Multiple Regions

When a screen aggregates multiple sources, the design must handle both loading and error states. Not every region is always ready at the same time.

### 6.1. Simultaneous Loading vs. Independent Loading

There are two common options:

- **Load together on the server:** the Page Controller or query service fetches all data and returns a complete page. This is simple for pages needing consistent data and a moderate number of sources, though one slow source can slow down the entire page.
- **Load independently per region:** a skeleton page is returned first, and then each component calls its own endpoint. This lets loosely coupled regions appear early and reload individually, though it requires managing multiple requests, loading states, and errors on the client.

You can combine both: load core data with the page, while loading charts or secondary regions asynchronously.

### 6.2. Separate State per Region

Each UI region should represent at least the following states:

| State | Meaning | Suggested display |
|---|---|---|
| Loading | Fetching data | Skeleton or loading indicator |
| Success | Data available | Region content |
| Empty | Request succeeded but no data | No data message |
| Error | Failed to fetch or update data | Error notice and appropriate retry action |
| Stale | Showing old data while refreshing | Last-updated timestamp or refresh indicator |

Do not let a minor error in a chart region turn the entire page into an error screen if other regions remain usable. Conversely, if a piece of data is a mandatory prerequisite for a safe action, disable or prevent that action while the data is not ready.

### 6.3. Consistency Between Models

When a page reads multiple business domains, data may have been updated at different times. For example, order counts and inventory numbers might reflect two different read timestamps. For reporting screens, minor staleness can be acceptable if the UI displays the update timestamp. For financial actions or order confirmation, never rely on stale figures in the View to decide the final outcome.

Write operations must be handled in the authoritative business service. That service must re-verify the latest state, authorization, state transition conditions, and transactional constraints before saving. The View only presents results returned by the server.

## 7. Rules for Designing Boundaries Between Controllers

When dividing a screen across multiple Controllers or endpoints, follow business behavior and ownership:

- Each Controller handles a cohesive group of requests with a clear purpose.
- A Controller does not call another Controller directly like an internal service. When shared business logic is needed, call a service or application layer.
- One business operation should have one place responsible for checking and executing changes.
- A page-level Controller can aggregate read data, but should not become the container for all rules across every domain.
- Independent endpoints must have clear request/response contracts, including status codes and error structures.
- UI regions should share data only when genuinely necessary; avoid creating a global store holding every application state.

For example, an order confirmation button on the dashboard can call `POST /api/orders/{id}/confirm`. `OrderController` receives the request and calls `OrderService.confirm(id, currentUser)`. The service checks whether the user is permitted to confirm, whether the order is in an allowable state, and whether inventory meets conditions. `InventoryController` does not need to be called directly to perform part of the same action; if confirming requires reserving stock, `OrderService` coordinates with `InventoryService` or an appropriate application service.

## 8. Security When Coordinating Multiple Models and Controllers

A composite screen may display data from multiple domains, so access permissions must be checked for each resource type and action.

- Do not assume a user is allowed to view all data merely because they can open the dashboard page.
- Check permissions at each endpoint and within relevant business flows; hiding a button in the View is not access control.
- Restrict fields placed in the Page Model to avoid leaking sensitive information from a secondary Model.
- Validate input data and allow updating only fields covered by the request contract.
- Protect state-changing requests with appropriate mechanisms such as CSRF tokens when using session cookies.
- Avoid writing tokens, personal information, or secrets into aggregated page logs.
- Do not let an aggregation endpoint become a backdoor bypassing domain-level permissions.

If a screen issues multiple asynchronous requests, each request remains an independent security boundary. Users can call endpoints directly without going through the UI, so the server must authenticate and authorize independently.

## 9. Testing a Composite Screen

Both individual parts and their coordination should be tested:

| Scope | Test content |
|---|---|
| Domain Model / Service | Rules of each domain and conditions for state changes |
| Query / Application Service | Aggregating data from multiple services and mapping accurately to Page Model |
| Page Controller | Route, access permissions, View selection, and data passed to the View |
| Endpoint Controller | Validation, authorization, status codes, and response/error structure |
| Component / Fragment | Accurate display of data, loading, empty, and error states |
| Integration test | Full flow from request to corresponding UI regions or responses |

Scenarios that should be covered in tests:

1. All data sources succeed.
2. One data source fails while other regions still have data.
3. One source returns an empty list.
4. User has permission to view the page but lacks permission to perform a specific action.
5. Data changed after the page loaded; the write action must be re-checked on the server.
6. User sends multiple rapid requests or clicks a button repeatedly; critical operations need appropriate duplicate-execution protection.

Query service tests can mock domain services to verify aggregation. Individual Controller tests verify HTTP contracts. UI tests focus on verifying that each region accurately reflects the state it receives.

## 10. Common Design Mistakes

1. **One Page Model containing every entity in the system:** the View receives too much data, depends on internal structures, and risks leaking information.
2. **Page Controller doing everything:** the Controller queries multiple repositories, enforces business rules, and handles formatting and errors all at once; it becomes a hard-to-maintain bottleneck.
3. **Controller calling another Controller:** creates circular dependencies or ties business logic to HTTP. Move shared parts into a service or application layer.
4. **Components accessing each other's private state:** changing one component can break another component.
5. **One failed request breaking every region:** the UI becomes unusable even though other critical data is ready.
6. **Using displayed data to decide writes:** displayed data may be stale or already modified by another user; the server must re-verify.
7. **Splitting into too many Controllers and endpoints:** actions without clear boundaries become fragmented, increasing request counts and coordination overhead.

## 11. Choosing the Right Structure

Before splitting a screen, identify which data belongs to each domain, which actions mutate state, and which regions need independent loading.

- If the screen aggregates a modest amount of data for a single render, using one Page Controller with one query service is easy to manage.
- If regions have different lifecycles, update frequencies, or access permissions, consider separate components and endpoints.
- If multiple screens need the same business rules, place those rules in the domain service or Model instead of duplicating them in each Controller.
- If data sources require a consistent snapshot, design an appropriate read mechanism in the application or data layer; do not rely on the View happening to call endpoints close together in time.
- If an action spans multiple domains, clearly define the coordinating application service and the required transaction or consistency strategy.

## 12. Conclusion

An MVC screen can coordinate multiple Models to gather data from multiple business domains and multiple Controllers to handle different groups of interactions. A Page Controller with a Page Model is a common way to aggregate initial data; endpoint-level or component-level controllers fit well when individual regions must operate independently.

Keep business rules in their proper domains, use DTOs or Page Models as presentation contracts, clearly define loading and error states per region, and verify permissions and latest state on the server. As a result, a composite screen can continue growing into multiple functional regions without tightly coupling its components together.

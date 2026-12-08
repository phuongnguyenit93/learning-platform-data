# Data Reading and Display Flow

In an MVC web application, the data reading flow begins when a user opens a page or submits a search request. The application receives the request, identifies the resource to read, checks access permissions, retrieves data from the data store, transforms the data into a structure suitable for the UI, and returns a View or API response.

This flow must maintain clear boundaries: the Controller coordinates the request, the Service executes the use case and access rules, the Repository queries the data, the Model represents the data and business logic, and the View presents the results. When responsibilities are properly separated, the application is easier to test, protect data, and optimize performance.

## 1. What Is the Data Reading Flow in MVC?

The data reading flow is the process of retrieving existing information to display or return to a client. Examples:

- A user opens an order details page.
- An employee views a list of pending leave requests.
- A user searches for courses by keyword and filters by level.
- An admin page views a revenue report over a date range.

These operations typically use HTTP GET. According to HTTP semantics, GET is used to retrieve a representation of a resource and must be safe: the request must not produce intentional business state changes. GET is also considered idempotent, meaning repeating the same request does not alter the business outcome merely due to the number of calls. Writing access logs or updating internal operational metrics does not violate this design principle.

A typical reading flow can be represented as follows:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as Controller
    participant S as Service
    participant R as Repository
    participant D as Database
    participant V as View

    U->>B: Open page / submit filter
    B->>C: HTTP GET
    C->>C: Bind and validate parameters
    C->>S: Invoke read use case
    S->>S: Determine permissions and data scope
    S->>R: Query with criteria
    R->>D: SELECT
    D-->>R: Matching records
    R-->>S: Entity / projection
    S->>S: Build DTO or ViewModel
    S-->>C: Read result
    C->>V: Provide data to View
    V-->>B: HTML or response
    B-->>U: Display results
```

Class names and detailed ordering may vary across frameworks. Some frameworks use middleware, filters, interceptors, or handlers before the Controller; some API applications do not render HTML and instead serialize DTOs into JSON. The core principle is that data is queried in a controlled manner and transformed into an appropriate response contract.

## 2. Responsibilities of Each Component

### 2.1. Browser and HTTP Request

The browser sends a request to a URL, accompanied by necessary information such as:

- Path identifying the resource, e.g., `/orders/8f...`.
- Query parameters specifying filters, pagination, or sorting, e.g., `?status=PAID&page=0&size=20`.
- Headers indicating accepted content types, language, authentication credentials, or cache validators.
- Cookies or tokens identifying the login session according to the application's security mechanism.

The request should contain only the data needed to identify the content to read. Do not send the entire Model object from the browser and treat it as trusted data.

### 2.2. Controller

The Controller is the entry point for requests in the MVC layer. It typically performs:

- Mapping URLs and HTTP methods to the corresponding action.
- Reading path variables, query parameters, and request metadata.
- Validating format, data types, and basic bounds.
- Calling the appropriate Service.
- Adding results to the framework's Model for the View to use, or returning a DTO for a JSON serializer.
- Selecting the View, redirect, or appropriate HTTP status code.

Controllers should remain thin and focus on orchestration. Complex queries, business authorization rules, or large aggregation logic should not be placed directly in Controller methods.

### 2.3. Service or Use Case Handler

The Service represents a meaningful application operation, such as viewing order details or searching for a course list. In a reading flow, the Service may:

- Verify whether the user has permission to view the resource.
- Determine the data scope by user, organization, or tenant.
- Combine data from multiple Repositories or different sources.
- Apply business rules to determine which data is permitted to be displayed.
- Transform Entities or projections into DTOs/ViewModels.
- Handle cases where data is not found or not eligible to be displayed.

Not every query requires a separate Service class. In smaller applications, a query handler or use-case class can fulfill this role. What matters is that shared rules and access controls are not arbitrarily duplicated across multiple Controllers.

### 2.4. Repository and Data Source

The Repository hides data access details, allowing the Service to work with business concepts rather than specific SQL statements or storage APIs.

A Repository may return:

- Entities when object state and behavior are needed.
- Projections containing only the columns needed for the screen.
- Read DTOs constructed directly from the query.
- A page of data along with total count or pagination metadata.

For read-only screens, projections can save resources compared to loading full Entities and unnecessary associations. Queries must have explicit parameters, use parameter binding, and apply reasonable result limits.

### 2.5. Model

In MVC architecture, the Model represents the data and business rules managed by the application. The Model is not synonymous with every object passed into the View.

It is important to distinguish:

- **Domain Model/Entity:** describes the state and rules of the business domain.
- **Query model or projection:** a structure optimized for a specific read need.
- **DTO:** a data structure exchanged between layers or across an API.
- **ViewModel:** a structure prepared specifically for a screen.

Some frameworks, such as Spring MVC, also have a dedicated `Model` type used as a container of attributes for templates to read. The framework's `Model` type is a mechanism for passing data to the View; it is not the application's Domain Model.

### 2.6. View

The View receives prepared data and presents it to the user. The View is responsible for:

- Choosing the layout and UI components.
- Rendering data, empty states, and messages.
- Formatting dates, numbers, and content according to Locale.
- Creating links, forms, or navigation buttons to subsequent actions.
- Context-aware escaping of dynamic content to mitigate XSS.

The View should not access the database directly or make business authorization decisions on its own. Hiding a link in the UI does not replace server-side authorization checks.

## 3. Steps to Process a Read Request

### Step 1: Receive Request and Route

The web server or framework receives the HTTP request. The router locates the matching Controller/action based on URL, method, and route configuration.

Examples:

| Request | Purpose |
|---|---|
| `GET /orders` | View order list |
| `GET /orders/123` | View details of order 123 |
| `GET /courses?keyword=java` | Search courses by keyword |
| `GET /reports/sales?from=2026-01-01&to=2026-01-31` | View report within a date range |

Routes should clearly express the resource or reading intent. Avoid using GET for state-changing operations such as confirming an order, deleting a record, or approving a request.

### Step 2: Identify Identity and Request Context

Middleware, filters, or the framework's security mechanism can authenticate the login session before the Controller runs. The Controller and Service use the authenticated identity to determine permissions.

In addition to identity, the request may include Locale, timezone, tenant, or display preferences. This information must be obtained from an authoritative source and validated before use.

### Step 3: Bind and Validate Parameters

For example, a list request might accept:

- `status`: status to filter by.
- `keyword`: search keyword.
- `page`: page index.
- `size`: number of items per page.
- `sort`: sort field and direction.

Data types and bounds must be validated: `page` is non-negative, `size` does not exceed the maximum limit, start date is not after end date, and status belongs to the allowed list. Sort fields should be mapped through a whitelist of supported fields rather than concatenating arbitrary values directly into SQL.

### Step 4: Call Service and Apply Access Permissions

The Service must determine whether the user is permitted to view the requested resource. For multi-tenant data, the tenant scope must be enforced directly in the query or before returning data.

For instance, a detail query should filter by both order ID and the organization the user is permitted to access. Do not load an arbitrary order and rely solely on the UI not displaying a link to protect the data.

### Step 5: Query and Transform Data

The Repository retrieves only the required data. The Service transforms that data into a DTO or ViewModel with a stable structure, avoiding exposing unnecessary internal fields.

If the screen needs customer name, order code, creation date, and total amount, the query can select only those fields. It is not always necessary to load all Entity associations.

### Step 6: Build Response

For server-side rendering applications, the Controller adds the ViewModel to the framework's Model and returns the template name. The template engine renders the HTML.

For APIs, the Controller returns a DTO for the framework to serialize into JSON or the format specified by the contract.

### Step 7: Browser Renders Results

The browser receives the status code, headers, and response body. It parses the HTML, loads required UI assets, and displays the results. If the response is JSON, the frontend uses the data to update the client-side UI.

## 4. Designing the Data Contract for Read Screens

A data contract defines the inputs and outputs of a read flow. Clear contracts allow Controller, Service, Repository, and View to collaborate without depending on each other's internal structures.

### 4.1. Query Input

For an order list page, search criteria can be defined as:

```java
public record OrderSearchCriteria(
    String keyword,
    OrderStatus status,
    int page,
    int size,
    OrderSortField sortField,
    SortDirection direction
) {}
```

This object represents the supported conditions. The Controller converts HTTP parameters into typed criteria, and the Service validates them and applies appropriate defaults.

Do not accept arbitrary SQL column names or sort expressions from the client. Use an enum or mapping table from API values to permitted fields.

### 4.2. Output for View

Example ViewModel for a list:

```java
public record OrderRowView(
    UUID id,
    String orderNumber,
    String customerName,
    String statusLabel,
    String createdAtText,
    String totalText
) {}

public record OrderListView(
    List<OrderRowView> items,
    int page,
    int pageSize,
    long totalItems,
    int totalPages
) {}
```

A ViewModel may contain formatted strings specifically for display. If multiple Locales must be supported, the Service or presentation mapper receives explicit `Locale` and `ZoneId` values to generate those strings. Never reuse these formatted strings for business calculations.

For public APIs, it is generally better to return strongly typed data and stable codes, letting the client format them for presentation. If translated labels are returned, the contract must specify the applied Locale.

### 4.3. Distinguishing Not-Found Data from an Empty List

These two cases have different meanings:

- A detail page with a non-existent identifier typically returns 404.
- A valid list query with no matching records typically returns 200 with an empty list and pagination metadata.

Do not turn an empty list query result into a system error. The View can display an empty state with suggestions to clear filters or try another keyword.

## 5. Example: Reading and Displaying an Order List with Spring MVC

Suppose an application has an order list page. Users can filter by status and keyword, and paginate the results.

### 5.1. Controller Receives the Request

```java
@Controller
@RequestMapping("/orders")
public class OrderController {

    private final OrderQueryService orderQueryService;

    public OrderController(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @GetMapping
    public String list(
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            Authentication authentication,
            Model model) {

        OrderListView result = orderQueryService.search(
            new OrderSearchCriteria(
                keyword,
                status,
                page,
                size,
                OrderSortField.CREATED_AT,
                SortDirection.DESC
            ),
            authentication.getName()
        );

        model.addAttribute("orders", result);
        model.addAttribute("keyword", keyword);
        model.addAttribute("selectedStatus", status);

        return "orders/list";
    }
}
```

In Spring MVC, `@GetMapping` maps a GET request to a Controller method. `@RequestParam` binds query parameters to typed parameters. `Model` is where data is passed to the template. The name `orders/list` is the View name that the configured `ViewResolver` uses to locate the template.

The example above illustrates the orchestration flow. In a real application, page bounds checking, malformed parameter handling, and authentication/authorization via the project's unified security mechanism should be added.

### 5.2. Service Executes the Read Query

```java
@Service
public class OrderQueryService {

    private final OrderRepository orderRepository;
    private final OrderViewMapper orderViewMapper;
    private final OrderAccessPolicy orderAccessPolicy;

    public OrderListView search(
            OrderSearchCriteria criteria,
            String username) {

        int page = Math.max(criteria.page(), 0);
        int size = Math.min(Math.max(criteria.size(), 1), 100);

        OrderSearchCriteria safeCriteria =
            new OrderSearchCriteria(
                criteria.keyword(),
                criteria.status(),
                page,
                size,
                criteria.sortField(),
                criteria.direction()
            );

        UserContext viewer = orderAccessPolicy.requireViewer(username);

        Page<OrderListProjection> result =
            orderRepository.searchVisibleTo(safeCriteria, viewer);

        return orderViewMapper.toListView(result, viewer.locale());
    }
}
```

The Service enforces pagination limits, identifies the viewer, and instructs the Repository to return only orders within the scope the user is permitted to view. The mapper converts the query result into a ViewModel.

This is an architectural example; types such as `Page`, `OrderListProjection`, `UserContext`, and the repository API depend on the specific implementation.

### 5.3. View Presents the Data

With Thymeleaf, the template can display the data as follows:

```html
<h1>Order List</h1>

<p th:if="${#lists.isEmpty(orders.items)}">
    No matching orders found.
</p>

<table th:if="${!#lists.isEmpty(orders.items)}">
  <thead>
    <tr>
      <th>Order Number</th>
      <th>Customer</th>
      <th>Status</th>
      <th>Created At</th>
      <th>Total</th>
    </tr>
  </thead>
  <tbody>
    <tr th:each="order : ${orders.items}">
      <td th:text="${order.orderNumber}">ORD-001</td>
      <td th:text="${order.customerName}">Customer</td>
      <td th:text="${order.statusLabel}">Paid</td>
      <td th:text="${order.createdAtText}">19/11/2026</td>
      <td th:text="${order.totalText}">1.000.000 ₫</td>
    </tr>
  </tbody>
</table>
```

Thymeleaf's `th:text` escapes content by default, preventing dynamic data from being interpreted as HTML. Do not use `th:utext` with user-supplied content or unsanitized data. Intentional HTML content must be controlled and sanitized according to a dedicated policy.

### 5.4. Pagination Links and Preserving Filters

When the user switches pages, the View should preserve the current filters. For example, the next page URL could be:

```text
/orders?keyword=laptop&status=PAID&page=1&size=20
```

It is necessary to verify that the page number is within bounds and handle cases where deleted or modified data causes the requested page to have no results. You can redirect to a valid page or display an empty list according to product conventions.

## 6. Reading Detail Data and Handling Not Found

The detail read flow usually receives an identifier from the path:

```java
@GetMapping("/{orderId}")
public String detail(
        @PathVariable UUID orderId,
        Authentication authentication,
        Model model) {

    OrderDetailView order = orderQueryService.getDetail(
        orderId,
        authentication.getName()
    );

    model.addAttribute("order", order);
    return "orders/detail";
}
```

The Service can invoke a query scoped by the viewer:

```java
public OrderDetailView getDetail(UUID orderId, String username) {
    UserContext viewer = orderAccessPolicy.requireViewer(username);

    OrderDetailProjection order = orderRepository
        .findVisibleDetail(orderId, viewer)
        .orElseThrow(OrderNotFoundException::new);

    return orderViewMapper.toDetailView(order, viewer.locale());
}
```

This querying approach can handle two conditions simultaneously: the record must exist and must fall within the user's allowed scope. For sensitive resources, returning 404 for both non-existent and out-of-scope cases helps avoid disclosing the resource's existence. The choice between 403 and 404 must be consistent with security requirements and the API contract.

Never return the entire Entity to the View or API if it contains sensitive data such as credentials, internal notes, unnecessary personal data, or administrative metadata. DTOs/ViewModels help restrict the exact fields exposed.

## 7. Performance of the Reading Flow

The reading flow can become a bottleneck as data grows or concurrent traffic increases. Several principles are commonly helpful:

### Query Only Necessary Data

List screens typically require only a few columns. Projections or DTO queries help avoid loading entire Entities and unused associations.

### Avoid the N+1 Problem

If a View displays a list of 50 orders and each order separately queries its customer, the application may execute dozens of queries instead of a few controlled ones. Consider appropriate joins, projections, batch fetching, or association loading strategies.

Do not eagerly load every association just to avoid N+1, as doing so can load excessive data and produce massive queries. Choose strategies per screen and measure actual performance.

### Pagination and Size Limits

Never load all records when a list can grow unboundedly. Use offset pagination or cursor pagination where appropriate. Enforce page size limits on the server side; do not trust the client not to request millions of records.

For very large or rapidly changing datasets, cursor pagination based on a stable sort key can avoid certain drawbacks of offset pagination. A unique sort order must be established, such as combining creation timestamp and ID.

### Index Common Queries

Frequently used filters such as tenant, status, creation timestamp, or search keys may require indexes. Indexes should be based on actual queries and evaluated using execution plans; creating too many indexes increases write and storage costs.

### Cache When Data Is Appropriate

Caching can reduce queries for infrequently changing data or where update latency is acceptable. Cache keys must include factors that alter results such as user, tenant, Locale, filters, and access permissions where appropriate. Never share caches of private data across different users.

With HTTP, `ETag` or `Last-Modified` can be used so the browser checks whether content has changed. Responses containing private data must have appropriate cache policies, such as `private` or `no-store`, depending on sensitivity.

## 8. Security When Reading and Displaying Data

The reading flow normally does not mutate business data, yet security risks still exist:

- **Authentication:** allow requests to protected areas only when the session or token is valid.
- **Object-level authorization:** check whether the user is allowed to view the exact requested resource, not just check a broad role.
- **Tenant isolation:** every multi-tenant query must scope strictly to the user's organization or data space.
- **Data minimization:** return only the fields necessary for the screen and recipient.
- **SQL injection:** use query parameter binding or safe query APIs; never concatenate strings from query parameters into SQL.
- **XSS:** contextually escape dynamic data when rendering HTML; permitted HTML content must be sanitized.
- **Sensitive information:** do not include tokens, passwords, unnecessary personal data, or internal details in ViewModels, JSON, or logs.
- **Caching:** do not let public caches store user-dependent or permission-dependent data.

Because GET is used for reading, GET requests should not perform actions that change business state. Deletions, approvals, or confirmations must use appropriate methods and write flows, accompanied by authentication, authorization, and anti-forgery protections when cookies are used.

## 9. Error Handling and UI States

Not every read request returns data successfully. The application needs clear response conventions.

| Situation | Typical HTTP Response | UI Behavior |
|---|---|---|
| Read succeeded | `200 OK` | Display content |
| Valid list with no results | `200 OK` | Display empty state |
| Resource does not exist | `404 Not Found` | Display not-found page |
| Unauthenticated | `401 Unauthorized` or login redirect per app | Prompt to sign in |
| Insufficient permissions | `403 Forbidden` or `404` per concealment policy | Appropriate message |
| Invalid parameters | `400 Bad Request` | Report filter or parameter error |
| Unexpected server error | `500 Internal Server Error` | Generic error page, with reference ID if needed |

For server-side rendering, a centralized exception handler can map errors to error pages or status codes. For APIs, return a consistent error structure, such as an error code, displayable message, and support reference ID.

Do not expose stack traces, SQL queries, or configuration details in user responses. Log technical details in controlled logs and avoid storing unnecessary sensitive data.

## 10. Testing the Reading and Display Flow

Testing should align with responsibility boundaries:

- **Unit tests for Service:** verify that the Service applies filters, access permissions, and result transformations correctly.
- **Repository integration tests:** verify queries, joins, pagination, sort order, and tenant scoping.
- **Controller tests:** verify routes, HTTP methods, parameter binding, status codes, View names, and data placed in the Model.
- **View tests or UI tests:** verify that data renders properly, along with empty states, messages, and content escaping.
- **End-to-end tests:** test the user journey from opening the page, filtering, paginating, to viewing details.

A test matrix for the order list page:

| Case | Expected Outcome |
|---|---|
| Authorized user opens list | Returns page or JSON successfully |
| Unauthorized user | Does not leak out-of-scope data |
| No matching orders | Returns empty list, not a 500 error |
| Negative page or oversized page size | Normalized or rejected per contract |
| Unsupported sort value | Falls back to default or returns parameter error |
| Keyword with special characters | Does not cause SQL injection or query failure |
| Data containing user-entered HTML | Rendered safely without executing scripts |
| Detail resource does not exist | Returns 404 per convention |
| User accesses ID belonging to another tenant | Does not disclose data |
| Large dataset | Paginates and queries within performance bounds |

Testing goes beyond checking status codes. Verify that returned payloads contain no sensitive fields and that the View receives no objects outside the access scope.

## 11. Common Design Mistakes

### Letting the Controller Query the Database Directly

A Controller containing SQL or complex query logic is hard to reuse and test. Move queries into a Repository or query service.

### Returning Entities Directly to the View or API

Entities may contain lazy associations, internal state, or sensitive fields. Use DTOs/ViewModels to explicitly define what data is exposed.

### Enforcing Access Control Only in the View

Hiding buttons or links is merely a UI adjustment. All data queries must be protected on the server side by specific user and object permissions.

### Loading Too Much Data

Fetching entire tables or loading all associations increases response times and memory usage. Choose projections, pagination, and appropriate loading strategies.

### Using GET to Change State

GET requests can be triggered automatically by browsers, crawlers, preview bots, or caches. Actions that mutate business state must use an appropriate write flow.

### Mixing Display Strings into Business Data

Storing translated statuses, formatted dates, or currency strings with symbols as raw data makes filtering, sorting, and inter-system exchange inaccurate. Keep typed data and format only at the View boundary.

## 12. Checklist Before Finalizing a Read Flow

1. Routes use the correct HTTP method and clearly express the resource to read.
2. Path and query parameters are bound, type-checked, and bounds-checked.
3. Identity, object-level permissions, and tenant scope are verified on the server side.
4. The Service coordinates the use case; the Controller contains no complex queries or business logic.
5. The Repository retrieves only needed data and uses parameterized queries.
6. DTOs/ViewModels restrict fields exposed to the View or API.
7. Lists have pagination, controlled sorting, and empty states.
8. The View escapes dynamic data and does not access the data store directly.
9. Errors are mapped consistently; responses do not leak internal details.
10. Caching, indexing, and data-loading strategies fit the scale.
11. Tests cover access control, queries, controllers, rendering, and boundary inputs.

## Conclusion

The data reading and display flow is a coordination across HTTP, Controller, Service, Repository, Model, and View. The Controller receives and orchestrates the request, the Service enforces the use case and access permissions, the Repository queries the data, DTOs/ViewModels define the presentation contract, and the View renders results safely. When data is properly scoped, queries are efficient, and responses have clear structure, an MVC application can display information consistently, securely, and maintainably.

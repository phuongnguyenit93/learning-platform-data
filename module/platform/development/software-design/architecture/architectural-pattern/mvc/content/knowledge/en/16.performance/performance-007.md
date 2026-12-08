# Template Rendering Cost and Component Reuse

In a server-rendered MVC application, the View is typically generated from a template paired with data prepared by the Controller. A single page may compose a layout, header, navigation, forms, data tables, and many shared components. Reusing template fragments or components keeps the UI consistent and reduces code duplication, yet resolving templates, evaluating expressions, iterating over data, and assembling components each carry a cost.

Performance optimization does not mean eliminating every fragment or dumping all HTML into one giant file. Pick sensible component boundaries, keep the View focused solely on presenting prepared data, leverage caching at the appropriate layers, and measure rendering time in realistic request contexts. In MVC, the Controller coordinates requests, the Model and application services supply data, and the View generates the response content. When responsibilities stay clear, you can tell whether cost lies in queries, data mapping, templates, or response size.

## 1. View Rendering Lifecycle

A server-rendered request typically proceeds through these steps:

1. The browser sends an HTTP request.
2. The Controller calls an application service or query service to fetch data.
3. Data is shaped into a View Model tailored to the screen.
4. The View resolver locates the template to render.
5. The template engine parses the template or retrieves a parsed representation from cache.
6. The engine evaluates expressions, conditionals, loops, and referenced fragments.
7. HTML is generated, escaped according to context, and written to the response.
8. The browser receives the HTML and fetches CSS, JavaScript, images, and other assets.

```mermaid
flowchart TD
    A[HTTP Request] --> B[Controller]
    B --> C[Application Service / Query]
    C --> D[View Model]
    D --> E[View Resolver]
    E --> F{Template cache hit?}
    F -->|Yes| G[Parsed template representation]
    F -->|No| H[Read and parse template]
    H --> G
    G --> I[Evaluate expressions, loops, fragments]
    I --> J[HTML Response]
    J --> K[Browser]
```

Depending on the engine, parsing may produce an internal AST, compiled bytecode, or a reusable representation. Not every template engine compiles to bytecode. Distinguish first-time costs from steady-state rendering costs once templates are cached.

### 1.1. Components Making Up Response Time

Request time can be viewed conceptually as:

\[
T_{response} = T_{controller} + T_{service} + T_{database} + T_{mapping} + T_{render} + T_{network}
\]

This is an investigative breakdown rather than an exact additive formula across every system, because some work overlaps or gets measured at different layers. `T_render` typically covers:

- Locating and resolving the template.
- Parsing the template if not cached.
- Evaluating expressions and conditionals.
- Iterating over lists and rendering each item.
- Resolving and composing fragments or layouts.
- Escaping data and building HTML output.

HTML size also impacts network transfer and browser processing. While not purely template engine CPU cost, it directly affects user-perceived performance.

### 1.2. First Render vs. Repeated Renders

The first request after startup may need to read and parse templates. Subsequent requests reuse parsed structures if template caching is enabled. Consequently, measurements taken right after startup can be noticeably higher than steady-state load.

When measuring, record separately:

- Cold start or the first request after cache eviction.
- Warm requests after the template cache is primed.
- Behavior when editing templates in development.
- Behavior when caches are size-bounded or evicted under memory pressure.

Do not conclude a template is slow from a single initial request. Conversely, do not measure only warm caches if the system restarts frequently or has many rarely visited templates.

## 2. Factors That Slow Down Template Rendering

### 2.1. Parsing and Resolving Templates Too Often

If the engine reads and parses templates on every request, I/O and parsing costs repeat constantly. In production, enable parsed-template caching per engine recommendations.

Engines maintain their own template caches; configuration and caching behavior differ across Thymeleaf, FreeMarker, Mustache, JSP, and others. Inspect your framework's actual settings rather than assuming Spring MVC caches all templates identically out of the box.

In development, disabling cache lets edits appear immediately without restarting. Keep this configuration separate from production to avoid accidentally crippling production rendering performance.

### 2.2. Too Many Expressions and Logic Inside Templates

Templates should describe how to present data. If every HTML row invokes complex methods, repeats calculations, or embeds business branching, expression evaluation overhead grows and debugging becomes harder.

Example to avoid:

```html
<tr th:each="order : ${orders}">
  <td th:text="${order.customer.account.profile.fullName}"></td>
  <td th:text="${order.calculateTaxForCurrentRegion()}"></td>
  <td th:text="${order.loadPaymentHistory().size()}"></td>
</tr>
```

These expressions can traverse multiple lazy relationships, repeat calculations, or fire database queries during rendering. The template is also tightly coupled to domain internals.

Prepare presentation data beforehand instead:

```java
public record OrderRowViewModel(
    String orderNumber,
    String customerName,
    String formattedTax,
    int paymentCount
) {}

public record OrderListViewModel(
    List<OrderRowViewModel> rows,
    int page,
    int totalPages
) {}
```

The query service or mapper builds `OrderListViewModel` with ready-to-display data. The template simply loops over `rows` and renders existing fields. This keeps query and mapping costs controlled in the application layer while simplifying View logic.

### 2.3. N+1 Queries Triggered During Rendering

A frequent issue occurs when the Controller loads a list of entities and the template accesses a lazy relationship on each row. With N orders, the engine may trigger N extra queries to fetch customer or related data. Time that appears inside `T_render` is actually database querying.

For example, the template loops over 50 orders and reads `order.customer.name`; if customer is unloaded, the ORM may execute an extra query per order. To avoid N+1:

- Use projections or queries returning exact fields the View needs.
- Select fetch joins or entity graphs suited to the use case.
- Batch fetch relationships when needed and supported by the ORM.
- Measure request query counts, not just rendering time.
- Never call repositories or querying services from templates.

Do not apply fetch joins blindly across every relationship. Fetching multiple collections simultaneously can multiply result rows, duplicate data, or break pagination. For large lists, projections and paginated queries are easier to control.

### 2.4. Large Loops and Excessive HTML

A template may render thousands of rows in a single response. Iteration, string building, memory allocation, and HTML payload size all grow with item count. The browser must also parse and lay out a huge DOM.

For large lists, consider:

- Paginating in the database and rendering only one page of data.
- Filtering and searching on the server instead of loading everything and filtering in the template.
- Limiting displayed columns or fields.
- Using "load more" or asynchronous endpoints for secondary sections.
- For SPAs or huge client-side lists, considering virtualization to render only visible items.

Pagination needs deterministic ordering, such as appending a unique key, to avoid duplicate or skipped records when data changes between pages.

### 2.5. Overly Deep Fragment Nesting

Fragments promote layout and component reuse, yet deep template trees or frequent dynamic includes make rendering flows harder to trace. Each fragment can incur name resolution, parameter passing, and content evaluation.

No universal fragment-count threshold fits every engine. A page with many simple fragments can still render quickly when cached; a single fragment containing queries and heavy logic can be very slow. Profile by template and expensive fragments rather than counting files alone.

## 3. Right-Sizing UI Component Reuse

Component reuse shares layouts, presentation conventions, and UI behaviors across pages. In server-side templates, components may be layouts, fragments, macros, partials, or components depending on the engine.

Common candidates for reuse:

- Headers, navigation, and footers.
- Breadcrumbs and page headings.
- Success or error alerts.
- Form fields with labels, hints, and validation messages.
- Status badges, action buttons, and pagination controls.
- Consistently structured data rows or cards.

### 3.1. Split Components by UI Meaning

A component should represent a meaningful UI block with clear inputs and responsibility. For instance, `field-error` accepts an error message and renders beside an input; `pagination` accepts current page, total pages, and URLs or callbacks.

Do not extract every single HTML tag into a separate fragment file. If a fragment is used only once, lacks standalone meaning, and adds no clarity, splitting it makes rendering flows harder to follow.

### 3.2. Pass Data Explicitly

Components should accept the values they need rather than relying on the global model or reading directly from the session. Explicit inputs make components easier to test, reuse across pages, and safe from accidentally displaying another user's data.

Thymeleaf example:

```html
<!-- fragments/alerts.html -->
<div th:fragment="notice(message, kind)"
     th:class="|notice notice-${kind}|"
     role="status">
  <span th:text="${message}">Notice</span>
</div>
```

Page invoking the fragment with explicit arguments:

```html
<div th:replace="~{fragments/alerts :: notice(${successMessage}, 'success')}"></div>
```

This illustrates fragment parameter passing in Thymeleaf; exact syntax varies by version and template conventions. `kind` should come from an application-controlled set of values rather than arbitrary user-supplied CSS classes. Message text renders with `th:text` so the engine escapes it properly.

### 3.3. Use Layouts for Shared Structure

Layouts let pages share an outer shell such as header, navigation, main content area, and footer. Each page supplies its specific body under a clear contract. Updating navigation or footer requires editing only the shared layout.

```text
templates/
├── layout/
│   └── main.html
├── fragments/
│   ├── navigation.html
│   ├── alerts.html
│   └── pagination.html
└── orders/
    ├── list.html
    └── detail.html
```

Do not let layouts fetch complex data or call services directly. The Controller or a request model preparer should supply layout data, such as the authenticated username and visible navigation items. Personal data remains subject to authorization checks.

## 4. Costs and Benefits of Fragments/Components

Extracting components improves maintainability while introducing indirection. Balance reuse frequency, UI stability, and parameter-passing complexity.

| Organization | Benefits | Costs or Risks |
|---|---|---|
| One large template | Direct rendering flow, fewer includes | Duplication, harder maintenance, bloated files |
| Shared fragments | Reuse, consistency, single point of change | Fragment resolution and parameter management |
| Overly granular components | Piece-by-piece reuse | Many files, deep call stacks, harder to trace markup |
| Layouts + feature-oriented fragments | Clear separation of shared shell vs. page body | Requires data conventions and directory structure |

### 4.1. When Should You Extract a Component?

Consider extracting when:

- The same structure appears on multiple pages.
- A UI block encapsulates distinct presentation rules or behavior.
- The component has stable inputs and can be tested independently.
- Fixing in one place prevents inconsistent UI bugs.
- Extracting makes the parent page easier to read without fragmentation.

Hold off on extracting when:

- The snippet is tiny and appears only once.
- The component merely wraps one HTML tag without defining a meaningful contract.
- It requires numerous special-case parameters for a single page.
- Splitting forces readers to jump across many files to understand simple markup.

### 4.2. Avoid Implicit Component Dependencies

A fragment relying implicitly on global variables like `currentUser`, `request`, `orders`, or `errors` is brittle to reuse. Used on another page, it may break from missing keys or display unintended data from the surrounding model.

Declare required parameters, expected types, and missing-value behavior. For complex components, pass a dedicated View Model rather than an unstructured map of arbitrary keys.

## 5. Prepare Data Before Rendering

A core rule for keeping Views fast is ensuring the Controller or presenter passes already-prepared data to templates. Views should never:

- Call repositories or run database queries.
- Compute business rules like taxes, pricing, or approval eligibility.
- Call external services.
- Fetch supplemental data per item inside a loop.
- Traverse deep ORM entity graphs and trigger uncontrolled lazy loading.

Controller example:

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderListQueryService orderList;

    public OrderController(OrderListQueryService orderList) {
        this.orderList = orderList;
    }

    @GetMapping
    public String list(
            @RequestParam(defaultValue = "0") int page,
            Model model) {

        OrderListViewModel viewModel = orderList.getPage(page, 20);
        model.addAttribute("orders", viewModel);
        return "orders/list";
    }
}
```

The query service performs pagination and returns a projection/View Model containing only display data. Templates never touch entities or invoke services per row.

### 5.1. Select Data Tailored to the View

If a list page displays only order number, customer name, status, and creation date, the query should return just those fields. Skip full payment histories, shipping addresses, product lists, and undisplayed relationships.

Projections reduce read volume and avoid hydrating large entity graphs. Still, avoid creating distinct projections for trivial cards if fields match and do not evolve independently. Align data contracts with pages and use cases.

### 5.2. Paginate in the Query Layer

Never load the entire list and have the template render only the first 20 items. As records grow, database, application memory, and rendering still process unneeded rows.

Pass validated page, size, and sort parameters into the query service. Cap maximum page sizes, enforce deterministic ordering, and query total counts only when the UI genuinely needs them. For huge or fast-changing datasets, cursor/keyset pagination may outperform offset pagination.

## 6. Caching Layers Related to Views

Not all caches store rendered HTML. Distinguish template caches, data caches, rendered fragment caches, and HTTP/browser caches.

| Cache Type | Stored Content | Benefit | Primary Risk |
|---|---|---|---|
| Template cache | Parsed/compiled template structure | Avoids repeated template I/O and parsing | Misconfigured dev/prod settings; memory usage |
| Data/query cache | Query results or reference data | Reduces repeated queries and DB load | Stale data, keys omitting tenant or permissions |
| Fragment/output cache | Rendered HTML of a component or region | Avoids re-rendering slowly changing sections | Mixing personalized content, locales, or permissions |
| HTTP response cache | Full responses keyed by URL/headers/policies | Reduces server and network load | Leaking private data or serving stale pages |
| Browser/static asset cache | CSS, JavaScript, images, fonts | Reduces static asset requests | Stale assets without proper versioning |

### 6.1. Template Cache

Template caches store parsed structures so the engine skips reading and parsing files on every request. This cache is relatively safe because it stores template structure rather than personalized rendered output.

In production, follow template engine cache recommendations. In development, disable or shorten cache TTLs so edits show up quickly. Keep environment configurations separate.

Template caching does not eliminate expression evaluation, large loops, or queries triggered during rendering. If a page stays slow with a warm template cache, measure rendering steps and data access rather than tweaking template caches further.

### 6.2. Data Cache

Data caching usually lives in the service or query layer. Slowly changing country lists, product categories, or settings can be cached to avoid repeated queries. Keys must include dimensions affecting output such as tenant, locale, permissions, or data version.

Never cache `HttpServletRequest`, `ModelAndView`, or View Models holding private data without strict partitioning keys. Shared caches across users can leak sensitive information.

### 6.3. Fragment Cache

Fragment caches store rendered HTML for a UI section. They help for expensive-to-render, rarely changing components such as public announcements or shared navigation.

Cache keys must include every input affecting the HTML:

- Locale or display language.
- Tenant or organization scope.
- Roles and permissions if visibility varies.
- User ID if the component displays user-specific data.
- Active filters, page parameters, or feature flags.
- Data version or refresh timestamp.

If a safe key cannot be constructed or the fragment holds sensitive data, do not use a shared fragment cache. Short TTLs do not eliminate cross-user data leak risks.

### 6.4. HTTP Response Cache

HTTP caching is controlled via `Cache-Control`, `ETag`, `Last-Modified`, and `Vary`. Rarely changing public pages can allow proxy or browser caching. Personalized or sensitive pages typically need `private` or `no-store` per requirements.

Example:

```http
Cache-Control: public, max-age=300
ETag: "catalog-v42"
Vary: Accept-Language
```

This fits public catalog pages varying by language when application policy permits caching. Do not apply the same public policy to account pages, profiles, or forms containing per-session CSRF tokens. If locale is selected via cookie rather than request headers, ensure caches distinguish variants properly; `Vary: Accept-Language` alone is insufficient when content depends on cookies.

`ETag` lets clients or intermediary caches ask whether content has changed. It does not make private responses safe for public caching; user scope and authorization still apply.

### 6.5. Cache Invalidation After Data Updates

When users update products or orders, related caches can become stale. Use TTLs, event-driven key eviction, or versioned keys, balancing freshness against query cost.

For critical state such as account balances or order confirmation statuses, never present stale cached output as confirmed current truth. Separate use cases that tolerate eventual consistency from those requiring fresh reads.

## 7. Optimizing Rendering While Keeping Views Maintainable

Helpful practices:

- Enable template caching in production per engine guidelines.
- Use View Models/projections so templates receive exact needed data.
- Avoid database queries or service calls inside template expressions.
- Paginate large datasets before rendering.
- Keep component inputs explicit and reuse practical.
- Use layouts for shared shells and fragments for standalone blocks.
- Avoid unnecessary dynamic includes or overly deep fragment trees.
- Cache output only when keys cover every factor affecting rendered markup.
- Compress responses and cache static assets with hashed filenames at HTTP/CDN layers.
- Measure query count, rendering duration, and HTML size separately to pinpoint bottlenecks.

Do not optimize by disabling HTML escaping, skipping validation, or pushing business logic into templates. Those shortcuts shave trivial time while introducing security vulnerabilities and maintenance debt.

## 8. Measuring Rendering Cost

Optimization must start from numbers. If a request is slow mainly due to database queries, removing one template fragment makes little difference. If rendering time is high because of a massive list, tuning SQL without reducing HTML elements leaves the problem half-solved.

### 8.1. Metrics to Track

| Metric | Meaning |
|---|---|
| Total request time (p50, p95, p99) | Response experience across traffic percentiles |
| Service/query duration | Cost of data fetching and business processing |
| View rendering duration | Template engine cost to generate the response |
| Query count and query duration | Detects N+1 and slow SQL |
| Fragment resolve/include counts | Identifies overly nested or repeated templates |
| HTML response size | Memory, network transfer, and DOM parsing cost |
| CPU, allocation, and GC | Spots renders allocating many objects or huge strings |
| Template cache hit/miss | Verifies templates are not repeatedly re-parsed |

Not every template engine exposes per-fragment metrics directly. Use profilers, tracing, or instrumentation at the View rendering boundary to measure per template. Avoid logging personal data or full HTML payloads solely for performance measurement.

### 8.2. Measurement Workflow

1. Pick a page with notable traffic or slow response times.
2. Seed representative data, covering both small and large page sizes.
3. Run under production-like settings and warm up JVM and template caches.
4. Measure total request time, query time, mapping time, rendering time, and response size.
5. Check query counts for N+1 or queries fired from templates.
6. Change one variable—such as projections, pagination, or fragment structure.
7. Re-measure under identical conditions and compare p95/p99, CPU, query count, and output size.
8. Verify rendered content, permissions, and locales after optimizing to confirm correctness.

### 8.3. Distinguishing Real Optimizations from Noise

If rendering drops by 2 ms while the database takes 300 ms, overall impact is negligible. Conversely, if extracting a shared fragment prevents UI bugs while keeping rendering time flat, that remains a worthwhile maintainability gain. Evaluate both performance targets and code clarity rather than treating fragment count as a sole metric.

## 9. End-to-End Example: Order List Page

Suppose `/orders` shows 20 orders per page with status, customer, and total amount. A slow anti-pattern has the Controller load entities, the template touch lazy relationships, per-row fragments invoke formatters or services, and pagination render unbounded page links.

A cleaner design with clear boundaries:

1. Controller reads page and filters, validating input bounds.
2. Query service runs a projection query with needed fields and deterministic sort order.
3. Mapper creates `OrderRowViewModel`, including localized status labels and formatted amounts.
4. Controller puts `OrderListViewModel` into the View.
5. Template uses a shared layout plus alert and pagination fragments, iterating over 20 rows.
6. Structural template caching is enabled in production.
7. Only slowly changing reference data is cached; personalized order HTML is never cached under shared keys.
8. Query count, rendering time, and response size are monitored to guide further tuning.

```mermaid
flowchart LR
    C[OrderController] --> Q[Order Query Service]
    Q --> DB[(Database: projection + pagination)]
    Q --> M[OrderListViewModel]
    M --> V[orders/list template]
    V --> L[Shared layout]
    V --> F[Alert and pagination fragments]
    L --> R[HTML Response]
    F --> R
```

As a result, the template never touches entities or the database; fragments sit at meaningful boundaries; row count is bounded before rendering; and each layer can be measured independently.

## 10. Common Mistakes

**Assuming many fragments are always slow.** Fragment count alone does not dictate cost. Template caches, expression complexity, data size, and the engine matter. Measure real rendering times.

**Assuming template caching solves everything.** Parse caching does not eliminate huge loops, N+1 queries, or heavy logic. Measure both cache hits and warm rendering times.

**Placing queries or business logic in templates.** This makes Views unpredictable and can fire per-row queries. Prepare View Models in the application layer.

**Splitting components too finely.** Excessive fragment files and deep nesting obscure markup flow. Extract based on meaning and genuine reuse.

**Passing the entire Model into components.** Components become implicitly coupled to global keys, fragile to reuse, and prone to displaying wrong data. Pass parameters explicitly.

**Caching personalized HTML under shared keys.** Content can leak across users, tenants, or locales. Cache rendered output only when keys cover every dependency and authorization rules permit.

**Using public caching on pages with tokens or sensitive data.** CSRF tokens, account details, and private content must not enter shared caches. Use `private` or `no-store` as required.

**Loading all rows and paginating inside templates.** Query, memory, and rendering costs still grow with the full dataset. Paginate in the query layer.

**Optimizing without measuring.** Structural changes can complicate code without improving latency. Establish baselines and compare under identical conditions.

## 11. Checklist for Optimizing Templates and Components

When reviewing an MVC page, check:

1. Is template caching configured properly for production?
2. Are cold renders and warm renders distinguished during measurements?
3. Does the template purely present the View Model instead of calling repositories or business logic?
4. Are any lazy relationships accessed in loops, causing N+1 queries?
5. Are large lists paginated or bounded in the query layer?
6. Do fragments/components represent meaningful UI blocks with explicit inputs?
7. Are there overly tiny fragments, deep nesting, or unnecessary dynamic includes?
8. Do components rely implicitly on global model keys, sessions, or requests?
9. Are template caches, data caches, fragment caches, and HTTP caches kept distinct?
10. Do cache keys include user, tenant, locale, permissions, and filters whenever they affect output?
11. Are personalized responses and tokens protected from public caching?
12. Were rendering time, query count, response size, and p95/p99 measured before and after changes?

## Conclusion

View rendering cost depends on template parsing, expression and loop counts, fragment composition, data volume, and any queries triggered while accessing entities. Component reuse keeps UIs consistent and reduces duplication when components have clear boundaries and explicit inputs; splitting too finely or nesting too deeply obscures rendering flows. In MVC, prepare View Models in the application layer, keep queries out of templates, paginate large lists, enable appropriate template caching, and distinguish template caches from data, fragment, and HTTP response caches. Measure rendering time alongside query count and response size before optimizing so performance improves without sacrificing maintainable Views.

# Multiple Pageables or Sorts with @Qualifier

An admin page can display a list of invoices and a list of support tickets at the same time. The user wants to view the third page of invoices while keeping support tickets on the first page; each list also has its own page size and sort order. A single set of `page`, `size`, and `sort` query parameters is not enough to express those two independent states.

In the **Web Parameters** chapter of **Spring Data Commons**, `@Qualifier` distinguishes `Pageable` or `Sort` parameters on the same controller method. This lesson focuses on the HTTP contract and argument resolution; repositories, derived queries, projections, and individual storage module capabilities remain separate layers to design. Qualifiers select web parameter groups, while the persistence module determines what the actual query can do.

## 1. The Problem: Multiple Lists in One Request

Suppose the `/api/dashboard` endpoint returns two data regions:

| Data region | State the user wants to select | Proposed group name |
|---|---|---|
| Invoices | Third page, 20 rows, newest first | `invoice` |
| Support tickets | First page, 10 rows, highest priority first | `ticket` |

If the controller accepts two `Pageable` parameters without explicit identification, HTTP parameters cannot tell on their own which list `page=2` belongs to. Java variable names such as `invoicePage` and `ticketPage` do not automatically become query parameter prefixes.

With the default configuration of Spring Data Web argument resolvers, qualifiers produce the names:

```text
invoice_page
invoice_size
invoice_sort

ticket_page
ticket_size
ticket_sort
```

The default delimiter between the qualifier and parameter name is an underscore. This is an HTTP parameter namespace, not a nested JSON object.

## 2. Requirements for Pageable and Sort to Be Resolved

The examples below use **Spring MVC** and configured Spring Data Web infrastructure. In an appropriate Spring Boot application, auto-configuration can set up this infrastructure. In explicit Spring MVC configuration, `@EnableSpringDataWebSupport` is one way to enable Spring Data Web support:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class DataWebConfiguration {
}
```

Do not add this configuration again if the application already has suitable resolvers. Understand how the current configuration registers resolvers, and avoid manually registering multiple competing resolvers for the same argument type.

These are the distinct types and annotations:

| Component | Responsibility |
|---|---|
| `org.springframework.data.domain.Pageable` | Describes page position, size, and sorting |
| `org.springframework.data.domain.Sort` | Describes sort order |
| `org.springframework.beans.factory.annotation.Qualifier` | Provides the qualifier name so resolvers distinguish groups |
| `org.springframework.data.web.PageableDefault` | Declares default values for each `Pageable` |
| `org.springframework.data.web.SortDefault` | Declares default sorting |

`@Qualifier` is also used in dependency injection. However, when placed on a controller argument in this context, it is read by web argument resolvers to construct query parameter names. It does not require creating beans named `invoice` or `ticket`.

Do not attach `@RequestParam` to `Pageable` expecting Spring to convert a single string into the whole object. Spring Data's resolver is responsible for reading the relevant parameters and creating the corresponding argument.

## 3. Two Pageables in the Same Controller

Example endpoint with two independent data regions:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dashboard")
class DashboardController {

    private final DashboardService service;

    DashboardController(DashboardService service) {
        this.service = service;
    }

    @GetMapping
    DashboardResponse dashboard(
            @Qualifier("invoice")
            @PageableDefault(
                    size = 20,
                    sort = {"createdAt", "id"},
                    direction = Sort.Direction.DESC)
            Pageable invoicePage,

            @Qualifier("ticket")
            @PageableDefault(
                    size = 10,
                    sort = {"priority", "id"},
                    direction = Sort.Direction.DESC)
            Pageable ticketPage) {

        return service.load(invoicePage, ticketPage);
    }
}
```

`DashboardService` and `DashboardResponse` are the application's business contract and DTO. The example assumes invoices have properties `createdAt` and `id`, support tickets have `priority` and `id`, and the persistence module supports the chosen sorting.

Corresponding request:

```http
GET /api/dashboard?invoice_page=2&invoice_size=20&invoice_sort=createdAt,desc&invoice_sort=id,desc&ticket_page=0&ticket_size=10&ticket_sort=priority,desc&ticket_sort=id,desc
```

With default 0-based page numbering:

| Java argument | Page number | Size | Order |
|---|---:|---:|---|
| `invoicePage` | 2 | 20 | `createdAt DESC`, then `id DESC` |
| `ticketPage` | 0 | 10 | `priority DESC`, then `id DESC` |

`invoicePage.getOffset()` is `2 × 20 = 40`. This is the logical offset described by `Pageable`; how the module turns it into a query depends on the data store and actual repository API.

A `Pageable` already includes `Sort`. Thus, two tables needing independent pagination and sorting usually only need two `Pageable` arguments; each table already has its own `*_sort` group.

## 4. Qualifier Rules with Multiple Pageables

When a method has multiple `Pageable` arguments, place explicit and distinct qualifiers on **all** of those arguments. The infrastructure checks their distinctness; do not expect it to guess from declaration order or Java variable names.

Invalid pattern:

```java
@GetMapping("/ambiguous")
DashboardResponse ambiguous(
        Pageable invoicePage,
        Pageable ticketPage) {
    // ...
}
```

Qualifying only one argument still fails the requirement to distinguish multiple `Pageable`s:

```java
@GetMapping("/partly-qualified")
DashboardResponse partlyQualified(
        @Qualifier("invoice") Pageable invoicePage,
        Pageable ticketPage) {
    // ...
}
```

Using the same qualifier for two `Pageable`s also fails to create two separate groups:

```java
@GetMapping("/duplicate-qualifier")
DashboardResponse duplicateQualifier(
        @Qualifier("items") Pageable invoicePage,
        @Qualifier("items") Pageable ticketPage) {
    // ...
}
```

The snippets above only illustrate configurations to avoid; bodies are omitted. The right approach is to choose two values like `invoice` and `ticket`, and publish them in the API contract.

The qualifier name is used as part of the parameter names. Choose short, stable, easily distinguishable names. Changing `invoice` to `billing` can cause clients still sending `invoice_page` to stop affecting the intended argument.

## 5. Missing Parameters, or Sending Only One Group

With the controller in Section 3:

```http
GET /api/dashboard
```

Both arguments are still resolved using each argument's own defaults: invoices get size 20, tickets get size 10; both start on the default page.

If only these are sent:

```http
GET /api/dashboard?invoice_page=4&invoice_size=30
```

The invoice group changes, while the ticket group continues using its defaults. `@Qualifier` does not make every parameter in a group required.

Conversely, the following request does not target either qualified group under the default convention:

```http
GET /api/dashboard?page=4&size=30&sort=createdAt,desc
```

The resolver is looking for `invoice_page` or `ticket_page`, so unqualified parameter names do not automatically become a shared setting applied to both tables. If the application wants to support a different syntax, it must design and handle it explicitly.

Having qualifiers does not mean strict validation of every query parameter. Parameters unused by the resolver may not trigger errors automatically. A client sending the wrong prefix might receive a response using defaults instead of HTTP 400.

## 6. Two Independent Sorts Without Pagination

An endpoint previewing export ordering can accept two separate `Sort` arguments:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.SortDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ExportPreviewController {

    private final ExportPreviewService service;

    ExportPreviewController(ExportPreviewService service) {
        this.service = service;
    }

    @GetMapping("/api/export-preview")
    ExportPreviewResponse preview(
            @Qualifier("invoice")
            @SortDefault(
                    sort = {"createdAt", "id"},
                    direction = Sort.Direction.DESC)
            Sort invoiceSort,

            @Qualifier("customer")
            @SortDefault(
                    sort = {"name", "id"},
                    direction = Sort.Direction.ASC)
            Sort customerSort) {

        return service.preview(invoiceSort, customerSort);
    }
}
```

Service and response classes remain application-defined components. A request might be:

```http
GET /api/export-preview?invoice_sort=createdAt,desc&invoice_sort=id,desc&customer_sort=name,asc&customer_sort=id,asc
```

The groups now contain only sorting parameters. Sending `invoice_page` does not turn a `Sort` argument into a `Pageable`.

If there is no `@SortDefault` and no sort in the request, handle the case where `Sort` has no specified order, usually represented as `Sort.unsorted()`. That state does not guarantee the database returns rows in a stable order.

Even though multiple `Sort` arguments have their own resolution mechanism, still use distinct qualifiers so they read independent groups. Do not rely on Java variable names to create differentiation.

## 7. Combining Pageable with a Separate Sort

Some requests need one paginated list and a sort configuration for another dataset:

```java
@GetMapping("/api/customer-overview")
CustomerOverviewResponse overview(
        @Qualifier("invoice")
        @PageableDefault(size = 20)
        Pageable invoicePage,

        @Qualifier("customer")
        @SortDefault(sort = "name")
        Sort customerSort) {

    return service.loadOverview(invoicePage, customerSort);
}
```

This is a method snippet in a controller that already has an appropriate service and DTO. Request:

```http
GET /api/customer-overview?invoice_page=1&invoice_size=20&invoice_sort=createdAt,desc&customer_sort=name,asc
```

The four meaningful parameter names:

| Name | Target |
|---|---|
| `invoice_page` | Page index of invoices |
| `invoice_size` | Page size of invoices |
| `invoice_sort` | `Sort` inside `invoicePage` |
| `customer_sort` | Standalone `customerSort` argument |

If you put a `Pageable` and a separate `Sort` with the same qualifier `invoice`, both may read the same `invoice_sort`. That does not create two independent sort configurations. Only do this when sharing is an intentional design choice; normally calling `invoicePage.getSort()` suffices for the invoice list itself.

## 8. Multiple Sort Criteria and Default Values

### 8.1. Repeating the Parameter Name to Specify Precedence

Clear syntax for multiple criteria:

```text
invoice_sort=createdAt,desc
invoice_sort=id,desc
```

In an actual URL, the two pairs are joined with `&`. Criteria order matters: sort by `createdAt` first, using `id` to break ties when timestamps are equal.

With the default syntax, an expression like `createdAt,id,desc` can express multiple properties sharing the same direction. However, when each property has its own direction, repeat the parameter:

```text
invoice_sort=status,asc&invoice_sort=createdAt,desc&invoice_sort=id,desc
```

`invoice_sort[0]` or `invoice.sort` is not the default replacement for the syntax above.

### 8.2. Per-Argument Defaults

`@PageableDefault` on invoices does not change defaults on tickets. If different default directions are needed on the same argument, use `@SortDefault.SortDefaults`:

```java
@Qualifier("invoice")
@PageableDefault(size = 20)
@SortDefault.SortDefaults({
        @SortDefault(sort = "status", direction = Sort.Direction.ASC),
        @SortDefault(sort = {"createdAt", "id"},
                direction = Sort.Direction.DESC)
})
Pageable invoicePage
```

This snippet is a method parameter declaration. `@PageableDefault` supplies pagination defaults; `@SortDefault` expresses sort defaults.

Defaults are fallbacks, not mandatory rules. When the client supplies a sort resolved by the resolver, do not expect all default criteria to still be appended automatically to the client's sort. If `id` is required for stable pagination, the application must ensure that during server-side normalization.

## 9. Limits and Page Numbering

Qualifiers do not alter the nature of `Pageable`. Under the typical default configuration, page indexes are 0-based. If the application has enabled `oneIndexedParameters`, HTTP page numbers can start at 1 while the internal `Pageable` model still uses 0-based indexes.

Example when configured to accept 1-based HTTP pages:

```text
invoice_page=1  → Pageable has pageNumber = 0
invoice_page=3  → Pageable has pageNumber = 2
```

Publish the convention clearly to clients; avoid having one table use UI page numbers while another uses internal indexes and sending both directly.

Values such as negative pages, invalid sizes, or overly large sizes are handled according to the active resolver and configuration. Do not assume every invalid value automatically triggers HTTP 400. The resolver may apply fallbacks or cap values. If the API contract requires explicit rejection, design the corresponding validation step.

Global limits can be configured via customizers when the application's Spring Data Web infrastructure supports and uses these beans:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
class PagingPolicyConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pagingPolicy() {
        return resolver -> {
            resolver.setMaxPageSize(100);
            resolver.setOneIndexedParameters(false);
        };
    }
}
```

`100` is an illustrative application limit, not a default guaranteed across all versions. This configuration affects the `Pageable` arguments managed by the resolver, not just a single qualifier.

A limit of 100 per group also does not cap the total request cost at 100 records. Two groups can each request 100 records, plus counting work and related queries.

## 10. Changing Parameter Names or Qualifier Delimiter

The `invoice_page` and `invoice_sort` examples rely on default parameter names and delimiter. If the application changes the delimiter to a dot, synchronize both the `Pageable` resolver and `Sort` resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;
import org.springframework.data.web.config.SortHandlerMethodArgumentResolverCustomizer;

@Configuration
class QualifiedParameterConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableNames() {
        return resolver -> resolver.setQualifierDelimiter(".");
    }

    @Bean
    SortHandlerMethodArgumentResolverCustomizer sortNames() {
        return resolver -> resolver.setQualifierDelimiter(".");
    }
}
```

When keeping the base names `page`, `size`, and `sort`, the contract takes the form:

```http
GET /api/dashboard?invoice.page=2&invoice.size=20&invoice.sort=createdAt,desc&ticket.page=0&ticket.size=10&ticket.sort=priority,desc
```

The configuration above is an alternative naming convention option. Do not copy multiple customizer configurations of the same kind into the application expecting them to always compose as intended. When you need both limits and a changed delimiter, combine the policies intentionally in one configuration.

Pagination and sorting have related yet separate resolvers. Changing the delimiter only on `Pageable` can leave `page`/`size` names and `sort` names inconsistent. Verify the complete HTTP contract after customization.

Renaming base parameters via configuration APIs such as `setPageParameterName`, `setSizeParameterName`, and `setSortParameter` also affects the final name after combining with the qualifier. The qualifier delimiter is distinct from the delimiter separating parts inside a sort expression.

## 11. Controlling Sort Properties per Group

Resolvers know how to build `Sort`, but do not inherently know which properties should be exposed on the invoice API. A syntactically valid query parameter could point to a nonexistent field, an unsupported path, or a sensitive column.

Each group needs its own policy:

| Group | API keys that may be allowed | Policy |
|---|---|---|
| `invoice` | `createdAt`, `total`, `id` | Maps to properties of the invoice model |
| `ticket` | `priority`, `openedAt`, `id` | Maps according to the support ticket model |
| `customer` | `name`, `id` | Does not automatically reuse the invoice allowlist |

Example normalization for the invoice group, assuming the repository uses property `amount` for the API key `total`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

final class InvoicePagingPolicy {

    private static final Map<String, String> SORT_PROPERTIES = Map.of(
            "createdAt", "createdAt",
            "total", "amount",
            "id", "id");

    static Pageable normalize(Pageable input) {
        if (input.isUnpaged()) {
            throw badRequest("This endpoint requires pagination");
        }

        List<Sort.Order> orders = new ArrayList<>();

        for (Sort.Order order : input.getSort()) {
            String property = SORT_PROPERTIES.get(order.getProperty());
            if (property == null) {
                throw badRequest("Unsupported invoice sort property");
            }
            orders.add(order.withProperty(property));
        }

        if (orders.isEmpty()) {
            orders.add(Sort.Order.desc("createdAt"));
        }

        boolean hasId = orders.stream()
                .anyMatch(order -> order.getProperty().equals("id"));
        if (!hasId) {
            orders.add(Sort.Order.desc("id"));
        }

        return PageRequest.of(
                input.getPageNumber(),
                Math.min(input.getPageSize(), 100),
                Sort.by(orders));
    }

    private static ResponseStatusException badRequest(String reason) {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, reason);
    }
}
```

This function illustrates three decisions: accepting only allowed public keys, translating to persistence property names, and appending a unique tie-breaker key if the client omitted it. It processes the `Pageable` already created by the resolver rather than re-parsing every raw HTTP query parameter.

`order.withProperty(...)` preserves other attributes of the order. If the API wants to restrict ignore-case, null handling, or other options, check them against module capabilities. Allowlisting field names alone does not make every sort option compatible with every data store.

Do not concatenate sort strings from requests directly into SQL, JPQL, or a store-specific query string. Receiving `Sort` must go hand in hand with an appropriate query API and a controlled property policy.

## 12. Passing the Right Pageable to the Right Repository

A subtle bug is resolving correctly yet passing the wrong argument at the service layer:

```java
// Semantically wrong: the two groups are swapped.
var invoices = invoiceRepository.findAll(ticketPage);
var tickets = ticketRepository.findAll(invoicePage);
```

This still compiles because both are `Pageable`. Good naming and separate policy helpers reduce confusion:

```java
var safeInvoicePage = InvoicePagingPolicy.normalize(invoicePage);
var safeTicketPage = ticketPagingPolicy.normalize(ticketPage);

var invoices = invoiceRepository.findAll(safeInvoicePage);
var tickets = ticketRepository.findAll(safeTicketPage);
```

The snippet assumes the repositories provide corresponding paging methods. Do not infer that every module supports `Page`, every projection type, or every sort path identically just because they accept Spring Data Commons abstractions.

If queries need business conditions, use repository methods, fragments, or queries appropriate for the module. Qualifiers do not automatically add tenant, status, or access-permission filters.

In multi-tenant applications, both queries must receive the tenant scope from an identity source determined by the application. `@Qualifier("invoice")` only names a parameter group; it does not authenticate users, select tenants, or guarantee both lists have identical permission filtering.

If a repository returns `Page`, total element count may require extra counting work depending on how the module executes queries. Two independent data regions can produce more queries than the number of regions displayed. When totals are unnecessary, consider the `Slice` contract or another reading approach supported by the module.

## 13. Stability and Consistency Across Two Data Regions

Two `Pageable` instances only create two pagination descriptors. They do not create a shared snapshot for the entire dashboard.

If the two queries run at different times, an invoice or support ticket could be inserted between the two reads. Needs for a consistent snapshot must be handled via transactions, isolation levels, or reading mechanisms suited to the data store and business requirements.

Within each group, a tie-breaker key like `id` makes ordering more deterministic when multiple records share the same `createdAt` or `priority`. However, offset pagination can still shift when data changes between requests. Adding `id` does not turn it into a snapshot or keyset scrolling mechanism.

If a group later transitions to scrolling or cursors, design a new contract for that group. Do not assume an `invoice_` prefix automatically teaches `Pageable` to understand an arbitrary cursor.

## 14. Clients Need to Maintain Independent State per Group

An example request when changing only the invoice page:

```text
Before:
invoice_page=0&invoice_size=20&ticket_page=2&ticket_size=10

After:
invoice_page=1&invoice_size=20&ticket_page=2&ticket_size=10
```

If the client rebuilds the URL and accidentally drops `ticket_page`, the ticket group may revert to its default page. This is a client-side state management bug even though the server-side resolver works properly.

The client should maintain each group with independent components:

```text
invoice: page, size, sort[]
ticket:  page, size, sort[]
```

When changing filters or page size for one group, you usually need to reset that group's page number to the first page per the chosen contract. Do not reset all groups automatically unless business logic calls for it.

When constructing URLs, preserve repeated occurrences of the same sort key. A map structure holding only one value per name can drop the `id` criterion when adding `createdAt`. Use a query parameter mechanism that supports multiple values rather than uncontrolled string concatenation.

## 15. Scenarios to Verify During Integration

The table below describes contract verification scenarios, without requiring extra files to be written for the lesson:

| Scenario | Result to observe |
|---|---|
| No query parameters sent | Each group receives its own defaults |
| Only `invoice_page` and `invoice_size` sent | Tickets do not switch to invoice settings |
| Full parameters sent for both groups | Both arguments have their own correct page, size, and sort |
| Unqualified `page` sent | Does not automatically control qualified groups |
| Repeated `invoice_sort` sent | Preserves the order of criteria |
| Sort field outside allowlist sent | Receives response matching application's rejection policy |
| Size exceeding limit sent | Observe effective cap or designed rejection behavior |
| Changed to dot delimiter | Both pagination and sorting read the new names |
| Changed `oneIndexedParameters` | HTTP and internal indexes convert per contract |
| Two `Pageable`s missing or duplicating qualifier | Ambiguous argument configuration is detected |
| Querying two different tenants | Every group maintains proper access scope |

When diagnosing issues, inspect resolved values at the controller/service boundary first, then cross-check with the module query. If `invoicePage` is already correct while invoice results are wrong, the cause may lie in normalization, passing the wrong argument, or the repository query.

## 16. Self-Check Exercises

### Scenario 1: Two Pageables but Only One @Qualifier

A controller declares `@Qualifier("invoice") Pageable invoicePage` and an unqualified `Pageable ticketPage`.

**Analysis:** Java variable names do not provide a fallback namespace. When there are multiple `Pageable` arguments, explicit and distinct qualifiers are required for all of them, such as `invoice` and `ticket`.

### Scenario 2: Sending Sort Without a Prefix

A client calls `/api/dashboard?sort=createdAt,desc`, while the controller uses two qualifiers `invoice` and `ticket`.

**Analysis:** That parameter does not target `invoice_sort` or `ticket_sort` under the default configuration. Both groups can continue using their default sorting; do not conclude that the resolver applied the sort to both.

### Scenario 3: Wanting Two Separate Orders While Using the Same Qualifier

One `Pageable` argument and one `Sort` argument are both annotated with `@Qualifier("invoice")`.

**Analysis:** Both target the invoice sort group. If you want two independent orders, use two different group names; if they are for the same list, `Pageable.getSort()` is usually enough.

### Scenario 4: Client Changes Sort and Loses the id Key

The controller has default `createdAt DESC, id DESC`; the client sends only `invoice_sort=total,asc`.

**Analysis:** Do not treat defaults as criteria that are always appended to client requests. Server policy must append the tie-breaker key if the contract requires deterministic ordering.

### Scenario 5: One Group Has Size 100, the Other Group Also Has Size 100

The application sets a page size limit of 100 and assumes a request can read at most 100 items.

**Analysis:** The limit applies per `Pageable`. Total items, counting work, and query cost across the entire request need their own budget.

### Scenario 6: Changing Delimiter on Pageable While Forgetting Sort

The application wants to accept `invoice.page` and `invoice.sort`, but only customized the paging resolver.

**Analysis:** Check the corresponding sort resolver configuration. Pagination names and sort names may not be updated together by a single configuration call on the `Pageable` resolver.

Using `@Qualifier` effectively requires keeping three mappings clear: the HTTP parameter group name, the controller argument, and the corresponding business query. Each group has its own defaults, limits, and sort policy; access permissions, consistency, and data store capabilities must still be ensured at the appropriate layers.

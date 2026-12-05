# Providing Web Parameters and Stable Paginated JSON

## 1. Practice Objectives

In an application using Spring Data Commons, `Pageable`, `PageRequest`, `Sort`, and `Page` express pagination requests without coupling the web layer directly to a SQL statement. However, using these abstractions alone is not enough to establish a clear HTTP API contract.

A list endpoint must also decide:

- Does the client index pages from 0 or from 1?
- What are the default and maximum page sizes?
- Which fields may clients sort by?
- Is invalid input normalized or rejected?
- Which fields appear in the JSON and who owns that schema?
- How do we reduce item-order shifting between pages?
- When does the cost of counting total records become a problem?

This practice builds the contract for the `GET /api/customers` endpoint. The focus is connecting Spring Data Commons pagination abstractions with web parameters and response DTOs. Repositories, CRUD, derived queries, and projections remain within the module's scope; auditing relates through the creation timestamp used for sorting.

The examples use Spring MVC with Java records for DTOs. Persistence is provided by a specific Spring Data module; Spring Data Commons does not connect to a database on its own. The example does not require changing a project's persistence model merely to implement pagination.

Expected outcomes:

1. Requests are validated against explicit rules.
2. Repositories receive a valid `Pageable`.
3. Entities are converted to DTOs before leaving the service.
4. Paginated JSON does not depend on internal `PageImpl` structure.
5. Limits regarding ordering, total element counts, and mutating data are accurately documented.

## 2. Designing the Contract Before Writing the Controller

### 2.1. Parameter Conventions

Select the following contract for this practice exercise:

| Parameter | Default | Rule |
|---|---|---|
| `page` | `0` | Non-negative integer, may appear at most once |
| `size` | `20` | Integer from 1 to 100, may appear at most once |
| `sort` | `createdAt,desc` | Repeatable; each value has form `field,direction` |
| Sort `field` | N/A | Only `name` and `createdAt` allowed |
| `direction` | N/A | Only lowercase `asc` or `desc` accepted |

Additional decisions:

- The first page has index `0`.
- Multiple `page` or `size` values are rejected.
- The same sort field cannot appear twice.
- Parameters outside `page`, `size`, and `sort` are rejected.
- Do not silently clamp `size=500` down to 100; this request receives HTTP 400.
- Accept only numeric strings of form `0` or starting with digits 1–9; whitespace, plus signs, minus signs, and leading zeros are rejected.
- Cap offset via `page × size <= 100000` to prevent a single request from skipping excessive records.
- Always append `id ASC` as the final tie-breaker for records sharing identical primary sort values.

The 100,000 offset limit is an API choice for this exercise, not a Spring Data Commons default. In real projects, choose a bound based on datastore, indexes, and query cost.

The name `name` is the public API name, mapped to the `displayName` property in the domain model. That way, clients do not need to know internal property names.

### 2.2. Request Examples

Default page:

```http
GET /api/customers
```

Second page, 10 customers per page:

```http
GET /api/customers?page=1&size=10
```

Sort by name ascending, then creation timestamp descending:

```http
GET /api/customers?page=0&size=10&sort=name,asc&sort=createdAt,desc
```

For the last request, the effective order sent to the repository is:

```text
displayName ASC, createdAt DESC, id ASC
```

Use repeated `sort` parameters to express multiple criteria. Do not merge them into a single value like `sort=name,asc,createdAt,desc`, because this contract's parser accepts only two parts per parameter value.

### 2.3. Response Example

```json
{
  "content": [
    {
      "id": "00000000-0000-0000-0000-000000000001",
      "name": "An",
      "createdAt": "2026-01-10T08:00:00Z"
    },
    {
      "id": "00000000-0000-0000-0000-000000000002",
      "name": "Bình",
      "createdAt": "2026-01-09T08:00:00Z"
    }
  ],
  "page": {
    "number": 0,
    "size": 2,
    "totalElements": 45,
    "totalPages": 23
  }
}
```

Here:

- `content` is the DTO list for the current page.
- `number` continues using 0-based indexing, matching the request.
- `size` is the requested and accepted page size.
- `totalElements` is the total number of elements matching the query, not the item count of the current page.
- `totalPages` is the page count derived from total elements and page size.

This example corresponds to `size=2`; it is not the response of the `size=10` request above.

If the query matches no records, the API still returns HTTP 200 with `content: []`, `totalElements: 0`, and `totalPages: 0`. For a page beyond available data yet within the offset limit, the API returns an empty page rather than treating it as a syntax error.

## 3. Request Flow and Layer Responsibilities

```mermaid
sequenceDiagram
    participant C as Client
    participant W as Spring MVC Controller
    participant P as Parameter Policy
    participant S as Query Service
    participant R as Spring Data Repository
    C->>W: GET /api/customers?page=0&size=20
    W->>P: Validate and convert parameters
    P-->>W: Normalized PageRequest + Sort
    W->>S: Find page of CustomerSummary
    S->>R: findAll(Pageable)
    R-->>S: Page<Customer>
    S-->>W: Page<CustomerSummary>
    W-->>C: PageResponse<CustomerSummary>
```

Division of responsibilities:

| Component | Responsibility |
|---|---|
| Parameter policy | Validate inputs, cap size/offset, map public sort names to properties |
| Controller | Receive request, call service, construct contracted response |
| Service | Orchestrate query and convert entities to DTOs |
| Repository | Execute query with `Pageable` |
| Response DTO | Define public JSON structure |

Do not let the frontend depend on convenience fields of a `Page` implementation. Nor should you allow clients to pass arbitrary property names straight through every layer.

## 4. Converting Web Parameters into PageRequest

### 4.1. Why Does the Example Use an Explicit Parser?

Spring Data Web supports binding requests directly into a `Pageable` parameter. This is convenient for many applications. However, the resolver's defaults, fallbacks, and size limits do not equate to a contract where "every invalid input returns 400".

This practice chooses an explicit parser because it decided to:

- Reject page sizes exceeding the limit.
- Reject duplicated numeric parameters.
- Accept only a finite set of sort fields.
- Enforce an offset limit.
- Control handling of empty strings, oversized numbers, and unknown parameters.

The parser is solely an HTTP input conversion layer. Its output remains Spring Data Commons' `Pageable`.

### 4.2. Parameter Policy Code

```java
package com.example.customers.web;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.util.MultiValueMap;
import org.springframework.web.server.ResponseStatusException;

@Component
public class CustomerPageQuery {

    private static final int DEFAULT_SIZE = 20;
    private static final int MAX_SIZE = 100;
    private static final long MAX_OFFSET = 100_000L;

    private static final Set<String> ALLOWED_PARAMETERS =
            Set.of("page", "size", "sort");

    private static final Map<String, String> SORT_PROPERTIES =
            Map.of(
                    "name", "displayName",
                    "createdAt", "createdAt");

    public Pageable parse(MultiValueMap<String, String> parameters) {
        rejectUnknownParameters(parameters);

        int page = readInteger(parameters, "page", 0);
        int size = readInteger(parameters, "size", DEFAULT_SIZE);

        if (size < 1 || size > MAX_SIZE) {
            throw badRequest("size must be between 1 and 100");
        }

        long offset = (long) page * size;
        if (offset > MAX_OFFSET) {
            throw badRequest("requested offset exceeds 100000");
        }

        Sort sort = readSort(parameters.get("sort"));
        return PageRequest.of(page, size, sort);
    }

    private void rejectUnknownParameters(
            MultiValueMap<String, String> parameters) {

        for (String name : parameters.keySet()) {
            if (!ALLOWED_PARAMETERS.contains(name)) {
                throw badRequest("unknown query parameter");
            }
        }
    }

    private int readInteger(
            MultiValueMap<String, String> parameters,
            String name,
            int defaultValue) {

        List<String> values = parameters.get(name);

        if (values == null) {
            return defaultValue;
        }

        if (values.size() != 1) {
            throw badRequest(name + " must appear exactly once");
        }

        String value = values.get(0);
        if (value == null || !value.matches("0|[1-9][0-9]*")) {
            throw badRequest(name + " must be a non-negative integer");
        }

        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException exception) {
            throw badRequest(name + " is too large");
        }
    }

    private Sort readSort(List<String> values) {
        List<Sort.Order> orders = new ArrayList<>();
        Set<String> seen = new HashSet<>();

        if (values == null) {
            orders.add(Sort.Order.desc("createdAt"));
        } else {
            if (values.isEmpty() || values.size() > 2) {
                throw badRequest("sort must contain one or two orders");
            }

            for (String value : values) {
                if (value == null) {
                    throw badRequest("sort must use field,direction");
                }

                String[] parts = value.split(",", -1);
                if (parts.length != 2) {
                    throw badRequest("sort must use field,direction");
                }

                String publicName = parts[0];
                String property = SORT_PROPERTIES.get(publicName);

                if (property == null) {
                    throw badRequest("unsupported sort field");
                }

                if (!seen.add(publicName)) {
                    throw badRequest("duplicate sort field");
                }

                Sort.Direction direction = switch (parts[1]) {
                    case "asc" -> Sort.Direction.ASC;
                    case "desc" -> Sort.Direction.DESC;
                    default -> throw badRequest(
                            "sort direction must be asc or desc");
                };

                orders.add(new Sort.Order(direction, property));
            }
        }

        orders.add(Sort.Order.asc("id"));
        return Sort.by(orders);
    }

    private ResponseStatusException badRequest(String reason) {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, reason);
    }
}
```

Key details in the code:

1. `MultiValueMap` preserves multiple values for the same parameter. The parser can detect `page=0&page=1` rather than silently taking one value.
2. The list of `sort` values is split per occurrence first; only then is each value split by comma.
3. `Integer.parseInt` catches digit-only strings that overflow `int` bounds.
4. The offset calculation casts to `long` before multiplying, avoiding `int` overflow.
5. `id ASC` is always the final criterion and cannot be altered by clients.
6. Whitespace is not trimmed because the contract chooses strict syntax.
7. Public sort names are mapped through an allowlist before creating `Sort.Order`.

The allowlist controls query validity, compatibility, and cost. It does not replace datastore parameter binding. Search values in derived queries must still be bound safely rather than concatenated into query strings.

If a filter like `status` is added later, update both the contract and the parser explicitly. Do not simply add another `@RequestParam` to the controller while forgetting the parser rejects all unrecognized parameters.

## 5. Creating Response DTOs to Control JSON

### 5.1. Do Not Use PageImpl Structure as the Public Contract

`Page` is a query-result abstraction; `PageImpl` is one implementation. Just because a serializer can convert this object to JSON does not mean every JSON field it emits is a stable API contract.

Returning `Page<Customer>` directly can cause clients to depend on:

- The `pageable` object structure.
- How `sort` is represented.
- Flags or attributes derived from getters.
- Entity fields and persistence relationships.

When the framework, serializer, or entity changes, the response can change unexpectedly. Converting to application DTOs lets you decide explicitly what is exposed.

### 5.2. Item DTO

Assume the `Customer` domain has a `UUID` ID and getters `getId()`, `getDisplayName()`, and `getCreatedAt()`. This domain is mapped by the application's datastore module.

```java
package com.example.customers.api;

import java.time.Instant;
import java.util.UUID;

public record CustomerSummary(
        UUID id,
        String name,
        Instant createdAt) {
}
```

The JSON field name `name` is owned by the DTO, not forced to match `displayName` on the entity.

This example assumes the serializer is configured to output `Instant` as an ISO-8601 string as shown in the sample response. Date/time formatting is also part of the contract that must be verified; do not assume every Jackson configuration produces identical output.

### 5.3. Pagination Envelope

```java
package com.example.customers.api;

import java.util.List;
import org.springframework.data.domain.Page;

public record PageResponse<T>(
        List<T> content,
        PageMetadata page) {

    public PageResponse {
        content = List.copyOf(content);
    }

    public static <T> PageResponse<T> from(Page<T> source) {
        return new PageResponse<>(
                source.getContent(),
                new PageMetadata(
                        source.getNumber(),
                        source.getSize(),
                        source.getTotalElements(),
                        source.getTotalPages()));
    }

    public record PageMetadata(
            int number,
            int size,
            long totalElements,
            int totalPages) {
    }
}
```

`List.copyOf` creates an unmodifiable copy of the list for the response; it does not recursively make element objects immutable. When elements are records containing only value types as in this example, response structure is easier to control.

You do not need to copy every getter of `Page` into the DTO. Pick the fields clients actually need. If adding `hasNext`, `hasPrevious`, or navigation links, define their semantics and test them like any other public field.

## 6. Wiring Repository, Service, and Controller

### 6.1. Repository Reading by Pageable

Example repository declaration using two separate abstractions:

```java
package com.example.customers;

import java.util.UUID;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, UUID>,
                PagingAndSortingRepository<Customer, UUID> {
}
```

In modern Spring Data generations, do not assume the paging interface automatically extends full CRUD. Declaring both when both sets of operations are needed makes intent explicit.

`Customer` and the repository must be recognized by the datastore module. This interface does not automatically provide a query implementation when only Spring Data Commons is on the classpath.

If the endpoint includes filters, you can use a derived query method returning `Page<Customer>` and accepting `Pageable`. Pass the exact same filter and authorization predicates to both the data query and the total-count calculation performed by the implementation.

### 6.2. Service Converting Entities to DTOs

```java
package com.example.customers;

import com.example.customers.api.CustomerSummary;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

@Service
public class CustomerQueryService {

    private final CustomerRepository repository;

    public CustomerQueryService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Page<CustomerSummary> findAll(Pageable pageable) {
        return repository.findAll(pageable)
                .map(customer -> new CustomerSummary(
                        customer.getId(),
                        customer.getDisplayName(),
                        customer.getCreatedAt()));
    }
}
```

`Page.map` transforms each element while preserving the result's pagination metadata. This avoids reconstructing total counts manually in the service.

Converting entities to DTOs after reading does not automatically cause the database to select only the DTO columns. If reducing fetched data is also a goal, evaluate projections or queries supported by your datastore module. When switching to projections, the endpoint's JSON envelope can remain unchanged.

This example reads simple properties only. If a DTO needs data from lazy relations or extra queries, design transactions and fetching per the persistence implementation to avoid out-of-context errors or N+1 queries. That is the query layer's responsibility, not the pagination DTO's.

### 6.3. Controller Returning the Exact Contract

```java
package com.example.customers.web;

import com.example.customers.CustomerQueryService;
import com.example.customers.api.CustomerSummary;
import com.example.customers.api.PageResponse;

import org.springframework.data.domain.Pageable;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    private final CustomerPageQuery pageQuery;
    private final CustomerQueryService service;

    public CustomerController(
            CustomerPageQuery pageQuery,
            CustomerQueryService service) {

        this.pageQuery = pageQuery;
        this.service = service;
    }

    @GetMapping
    public PageResponse<CustomerSummary> findAll(
            @RequestParam MultiValueMap<String, String> parameters) {

        Pageable pageable = pageQuery.parse(parameters);
        return PageResponse.from(service.findAll(pageable));
    }
}
```

In Spring MVC, `@RequestParam MultiValueMap<String, String>` without a name receives all query parameters for the parser to inspect. Do not switch to `Map<String, String>` if you still need to detect duplicated parameters.

The controller returns neither entities nor `PageImpl` directly. Changing the `Page` implementation at the repository layer therefore does not automatically add new JSON fields to the API response.

Parser errors use `ResponseStatusException` to return HTTP 400. The example code does not fix the error-body JSON schema; that body still depends on the application's exception-handling configuration. If the API needs a stable error contract, add domain exceptions and a `@RestControllerAdvice` returning an error DTO or Problem Details per project policy.

## 7. If You Want to Use the Pageable Argument Resolver

### 7.1. Built-in Spring Data Web Mechanism

In an application with Spring Data Web support enabled, you can declare:

```java
public PageResponse<CustomerSummary> findAll(Pageable pageable) {
    // Validate sort and endpoint policy before calling the repository.
    // Then map Page to PageResponse.
}
```

This illustrates the method signature, not a drop-in replacement for the full controller in the previous section. `PageableHandlerMethodArgumentResolver` can construct a `Pageable` from parameters such as `page`, `size`, and `sort`.

In a Spring Boot application with the corresponding web infrastructure, you can customize the resolver via a customizer:

```java
package com.example.customers.web;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.config
        .PageableHandlerMethodArgumentResolverCustomizer;

@Configuration(proxyBeanMethods = false)
public class PageableWebConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableCustomizer() {
        return resolver -> {
            resolver.setPageParameterName("page");
            resolver.setSizeParameterName("size");
            resolver.setOneIndexedParameters(false);
            resolver.setFallbackPageable(PageRequest.of(0, 20));
            resolver.setMaxPageSize(100);
        };
    }
}
```

The customizer configures a resolver already created by the web infrastructure; this bean alone is not the complete configuration to enable Spring Data Web for all application setups.

Even with this binding approach, you still need an allowlist and sort-mapping policy. The resolver does not know the API permits only `name` and must map it to `displayName`.

### 7.2. Max Page Size Does Not Mean Validation Returning 400

Setting `setMaxPageSize(100)` caps the effective page size used by the resolver. It does not automatically express a contract where "`size=500` must receive HTTP 400". The resolver may clamp values or apply fallback values for certain inputs.

Similarly, merely placing `@Valid` before `Pageable` does not define all constraints on the raw query-parameter strings.

There are two valid choices:

| Choice | What must be documented to clients |
|---|---|
| Normalize via resolver | How missing/invalid/over-limit values are handled, and which effective size the response reflects |
| Strict input validation | Which cases return 400 and the exact limits |

This practice chose the second option. Do not replace the parser with the default resolver while leaving documentation promising every invalid input returns 400.

### 7.3. 1-Indexed Parameters

If you configure the resolver to accept 1-based page numbers, a request `page=1` can be converted into a `PageRequest` with `getPageNumber() == 0`.

Changing the request convention does not automatically change `Page.getNumber()` or DTOs built from it. If the API contract wants both request and response to use 1-based indexing, map consistently in both directions and adjust navigation links accordingly.

In this practice exercise, keep 0-based indexing for both requests and responses to avoid implicit translation confusion.

## 8. Other Stable JSON Options in the Spring Ecosystem

### 8.1. Spring Data Web's PagedModel

Since Spring Data Commons 3.3, Spring Data Web provides `org.springframework.data.web.PagedModel` as a clean page-representation model, replacing reliance on direct serialization of `PageImpl`.

Example method body in a controller using that return type:

```java
import org.springframework.data.web.PagedModel;

// Method accepts query parameters and applies the same CustomerPageQuery.
public PagedModel<CustomerSummary> findAll(
        MultiValueMap<String, String> parameters) {

    return new PagedModel<>(
            service.findAll(pageQuery.parse(parameters)));
}
```

This illustrates the alternative response option; inside an MVC controller, you still need request-mapping and parameter annotations as in section 6's complete controller.

Another configuration option in supported versions is:

```java
@EnableSpringDataWebSupport(
    pageSerializationMode =
        EnableSpringDataWebSupport.PageSerializationMode.VIA_DTO
)
```

This mode instructs serialization to convert `PageImpl` results into Spring Data's DTO representation. It does not imply that inner entities have already been converted into business DTOs.

When using Spring Boot, adding web support annotations must be evaluated alongside auto-configuration and existing customizations. Do not copy the annotation just to fix JSON while ignoring its effect on resolvers.

Choosing between the two directions:

- **Dedicated DTO like `PageResponse`**: suitable when the application wants full ownership of field names, metadata rules, or versioning strategy.
- **Spring Data Web's `PagedModel`**: suitable when adopting Spring Data's provided page model on a version that includes the API.

Whichever direction you choose, verify the JSON over HTTP with your real serializer configuration.

### 8.2. Distinguishing from Spring HATEOAS

`org.springframework.data.web.PagedModel` and `org.springframework.hateoas.PagedModel` are two distinct types in two different packages.

When an API needs hypermedia links such as first, previous, next, and last pages, you can use Spring HATEOAS with an appropriate assembler like `PagedResourcesAssembler`. In that case, the JSON shape and media type will differ from the simple envelope in this lesson.

Do not switch between a custom envelope, Spring Data Web DTO, and a HATEOAS representation while claiming the public contract has not changed.

### 8.3. JSON Stability Spans Multiple Layers

A stable envelope structure can still break if:

- Entities are exposed directly inside `content`.
- DTO field names change without compatibility management.
- Serializer configuration changes its naming strategy.
- Timestamp or enum formatting changes.
- Null-field omission policies change.
- Clients misinterpret page indexing.
- A DTO for regular users accidentally gains an admin-only field.

Stability must be tested on the final HTTP response. A unit test calling only `PageResponse.from` does not cover Jackson annotations, time modules, or the application's exception handler.

## 9. Deterministic Ordering and Offset Pagination Limits

### 9.1. Why Append the ID?

Suppose three customers share the exact same `createdAt`. Sorting solely by `createdAt DESC` allows the datastore to return those three records in non-deterministic relative order.

Appending a unique ID as the final criterion establishes a total order:

```text
createdAt DESC, id ASC
```

Similarly, when sorting by name:

```text
displayName ASC, id ASC
```

This requires `id` to be unique within the queried dataset and sortable by the datastore. If a list merges data from multiple sources that could collide on ID, choose a more suitable tie-breaker key.

### 9.2. Total Order Is Not a Snapshot Across Requests

Even with ID appended:

1. Client reads page 0.
2. A new customer is inserted at the top of the list.
3. Client reads page 1 using the new offset.
4. An item may reappear or another item may be skipped relative to the list at the time of the first request.

The secondary ID removes ambiguity among equal sort keys. It does not force the database to freeze result-set contents across multiple HTTP requests.

If business requirements demand stable traversal over a changing dataset, consider:

- Cursor or keyset pagination as supported by the datastore.
- A fixed timestamp cutoff or version filter.
- An appropriate snapshot mechanism for the system.

Those alternatives carry their own contracts and costs. Never just rename `page` to `cursor` while still running offset pagination and consider the problem solved.

### 9.3. Auditing and Timestamp Fields

If `createdAt` is populated by auditing, ensure auditing is enabled and legacy data is handled appropriately. Records with `createdAt = null` can sort differently depending on the datastore.

Additionally, multiple records may share identical timestamps due to clock or database precision. Thus, a timestamp field cannot replace a final tie-breaker like `id`.

If the API supports sorting on strings, datastore collation and case-sensitivity rules also affect ordering. Contracts should state what clients can rely on rather than promising all databases sort names identically.

## 10. Total Elements, Page, and Slice

### 10.1. Page Carries the Total-Count Requirement

`Page<T>` represents both page content and total-count metadata. Depending on the query and implementation, supplying the total may require an extra count query; some cases can optimize away a separate count.

Do not assume a `size=20` cap makes every request cheap. Counting over a large dataset with joins or complex predicates can still be resource-intensive.

Evaluate indexes matching allowed filters and sorts. Sort allowlists are a strong control point to prevent exposing arbitrary, unpredictable sorting costs.

### 10.2. When Totals Are Not Needed

If the UI only needs a "load more" button, `Slice<T>` may be more suitable for queries where the module supports it. `Slice` provides content and whether a next page exists, without `Page`'s total element count.

When switching to `Slice`, design a separate response shape, for example:

```json
{
  "content": [],
  "page": {
    "number": 0,
    "size": 20,
    "hasNext": false
  }
}
```

Never fabricate `totalElements` from the number of items read so far, and never assign a guessed `totalPages`. If clients currently depend on total counts, manage this change as a breaking contract change.

### 10.3. Authorization Must Be Applied Before Pagination

An endpoint can return clean JSON yet still have broken metadata if:

1. The repository paginates over all customers.
2. The service filters out customers the user is not authorized to view.
3. The response keeps totals from the unfiltered dataset.

In that case, pages can become underfilled, totals mismatch, and metadata can leak information about unauthorized records.

Apply tenant, permission, and filter predicates in the query before pagination, per datastore capabilities. Totals must reflect the exact dataset the user is authorized to access.

## 11. Practice Acceptance Scenarios

The scenarios below are test requirements when implementing the endpoint in an application. They define what "correct" means; they do not replace running the application against a real datastore module.

### 11.1. Request Contract Checks

| Request or parameter | Expected outcome |
|---|---|
| No query parameters | Page 0, size 20, sort `createdAt DESC, id ASC` |
| `page=1&size=10` | Second page, size 10 |
| `size=100` | Accepted |
| `size=101` | HTTP 400 |
| `size=0` | HTTP 400 |
| `page=-1` | HTTP 400 |
| `page=abc` | HTTP 400 |
| `page=01` | HTTP 400 per chosen syntax |
| `page=` | HTTP 400, not treated as missing parameter |
| `page=999999999999999999999` | HTTP 400, no unhandled overflow error |
| `page=0&page=1` | HTTP 400 |
| `size=20&size=20` | HTTP 400 even though values match |
| `sort=name,asc` | `displayName ASC, id ASC` |
| `sort=name,asc&sort=createdAt,desc` | Both public criteria in order, then `id ASC` |
| `sort=name,asc&sort=name,desc` | HTTP 400 |
| `sort=passwordHash,asc` | HTTP 400 |
| `sort=id,asc` | HTTP 400 because ID is outside the public sort set |
| `sort=name,ASC` | HTTP 400 per lowercase-only contract |
| `sort=name` or `sort=` | HTTP 400 |
| `sort=name,asc,createdAt,desc` | HTTP 400 |
| `page=1000&size=100` | Offset within limit, accepted |
| `page=1001&size=100` | HTTP 400 because offset limit exceeded |
| `Size=20` or `debug=true` | HTTP 400 due to unsupported parameter |

Also verify that the repository is never called when the parser rejects a request. This proves validation occurs before querying rather than merely turning database failures into HTTP 400.

### 11.2. Content and Metadata Checks

Seed a fixed dataset of 45 customers visible to the caller. With `size=2`:

- Page 0 has at most two DTOs, `number=0`, `size=2`, `totalElements=45`, `totalPages=23`.
- Page 22 has one DTO.
- Page 23 has `content=[]`, still reporting `totalElements=45` and `totalPages=23`.
- An empty dataset reports `content=[]`, `totalElements=0`, and `totalPages=0`.

`size` does not become `1` simply because the final page contains one item. If clients want the actual item count of a page, they can check `content` length or a separately defined field.

Also seed multiple customers sharing the same name and the same `createdAt`. Verify ID tie-breaking works accurately instead of testing only records with distinct sort keys.

### 11.3. HTTP JSON Checks

Assertions should verify:

- Root has `content` and `page`.
- `content` is an array, even when empty.
- `page.number` and `page.size` are numbers.
- `page.totalElements` is not serialized as a string.
- Each item contains only the published DTO fields.
- No `pageable`, internal `sort` object, or unintended persistence fields appear.
- `createdAt` uses the agreed timestamp format.
- Request and response page indexes both use 0-based conventions.

JSON objects have unordered keys. Do not write brittle assertions that fail because `size` appears before or after `number` unless the contract mandates exact textual formatting.

At the same time, checking only "field exists" is not enough. Detect unintended sensitive fields or internal structures—especially if someone switches a return type from DTO to entity.

### 11.4. Real Query and Environment Checks

HTTP tests with mocked services verify parameter binding, validation, and serialization. They do not prove the datastore supports every sort property or uses an adequate query plan.

Write integration tests with the real repository implementation to verify:

- `displayName`, `createdAt`, and `id` exist in mapping.
- Sorting by those properties translates properly.
- Pagination and total counting apply identical filters.
- Tenant and access-control predicates remain intact.
- No extra queries trigger unexpectedly during DTO conversion.
- Duplicate timestamps or null values are handled per chosen rules.

When upgrading Spring Data, Spring Framework, or serializer versions, prioritize re-running these HTTP contract and query tests. Do not check only that the project still compiles.

## 12. Common Design Mistakes

### 12.1. Passing Client Sort Parameters Straight to the Repository

A frequent mistake is treating client-sent property names as always valid. This couples the API to internal domain models and can expose expensive queries or unintended property paths.

The fix is mapping public names through an allowlisted property map. When renaming an internal property, you can preserve the public name if the business meaning stays unchanged.

### 12.2. Capping Size While Leaving Offset Unbounded

`size=10` does not make `page=100000000` a cheap query. Deep offsets can force the datastore to scan and discard vast numbers of rows before returning a small page.

Enforce an offset policy or adopt another suitable pagination mechanism. Document that policy in validation and API docs rather than leaving it as a hidden configuration detail.

### 12.3. Counting Items in the Page to Fabricate totalElements

`content.size()` is the number of items returned on the current page. It is not the total count matching the entire query.

Never write:

```java
long totalElements = page.getContent().size();
```

to replace `page.getTotalElements()` in a `Page`-contract response. If you want to avoid counting, change the contract to `Slice` or an appropriate cursor model.

### 12.4. Copying Every Field of PageImpl

Mirroring all accidental JSON emitted by a specific framework version into a DTO does not create a better contract. It merely shifts the burden of maintaining internal details onto the application.

Start from client needs: item list, page index, page size, and total if required. Add only fields with clear usage semantics.

### 12.5. Treating Page Numbers as Durable Positions for a Record

A record on page 3 today might sit on page 4 after new data arrives. Never store `"page=3"` as a persistent reference to a customer.

To reopen a specific record, use its ID or a stable resource link. To continue traversing a continuously changing list, evaluate cursors and query predicates.

### 12.6. Assuming a Stable DTO Implies Strictly Consistent Data

A custom envelope protects JSON shape. It does not create a transaction snapshot, synchronize count queries against concurrent writes, or guarantee data freshness.

Consistency depends on queries, transactions, isolation levels, and the datastore. Publish the interface's real guarantees rather than inferring them from the name `PageResponse`.

## 13. Extension Exercises

### Exercise 1: Adding a Status Filter

Extend the endpoint to accept `status` from a finite set of values.

Requirements:

- Allow the new parameter in the parser.
- Explicitly define missing, blank, and invalid cases.
- Use a paginated query applying the exact same status predicate to content and totals.
- Keep the response JSON structure unchanged.
- Test empty pages and final pages after filtering.

### Exercise 2: Using Projections for the List

Replace entity loading and mapping with a projection supported by the datastore module.

Requirements:

- Do not expose projection proxies or entities unintentionally in JSON.
- Preserve `CustomerSummary` or the published item shape.
- Re-verify sorting and count queries.
- Measure actual queries instead of assuming projections are always faster.

### Exercise 3: Replacing Page with Load-More

Design another endpoint without totals, using `Slice` or an appropriate module mechanism.

Requirements:

- Include a field or signal indicating whether more data remains.
- Never fabricate total element counts.
- Clearly specify how clients request the next chunk.
- Compare behavior when new data is inserted between two requests.

### Exercise 4: Managing Contract Evolution

Suppose the frontend asks to rename `page.number` to `page.index` and switch to 1-based numbering.

Analyze:

- How existing clients will be impacted?
- Is changing the resolver alone sufficient?
- Where must DTOs, documentation, and contract tests change?
- Should an endpoint version or transition period be introduced?

## 14. Completion Criteria

This practice is complete when the endpoint:

- Defines clear conventions for `page`, `size`, and `sort`.
- Bounds page size and offset depth.
- Rejects invalid inputs per the published policy.
- Maps public sort names through an allowlist and appends a unique tie-breaker key.
- Passes `Pageable` to the repository of the right datastore.
- Returns item DTOs inside an explicitly owned JSON envelope.
- Distinguishes requested page size, actual page item count, and total element count.
- Handles first page, final page, empty pages, and tied sort keys.
- Applies filters and authorization before pagination.
- Never confuses JSON stability with a cross-request data snapshot.

Spring Data Commons provides the common vocabulary for pagination and sorting. An application's HTTP contract is completed through input policies, response DTOs, and tests across real request paths.

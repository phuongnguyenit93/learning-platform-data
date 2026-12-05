# Navigation Links, Current URI, and Pagination Parameters

A useful paginated response does more than state how many elements exist. It can also provide links for the client to fetch the previous page, the next page, or return to the first page. Links are only right when they still point to the same resource, the same filters, and the same ordering, while using the exact parameter convention the server understands.

This lesson belongs to the **Web Result Representation** chapter of the **SPRING_DATA_COMMONS** module. The focus is on how Spring Data's web infrastructure collaborates with Spring HATEOAS to generate links from repository results and request URIs, while maintaining the boundary with individual store execution capabilities.

## 1. Navigation Links Are Part of the Query Contract

Suppose a client calls:

```http
GET /api/orders?status=PAID&page=1&size=20&sort=id,asc
```

Under zero-based numbering, the client is reading the second page of paid orders. If there are 55 matching orders in total, the navigation targets may be:

| Relation | Meaning | Page index in example |
| --- | --- | --- |
| `self` | The page currently being represented | 1 |
| `prev` | Previous page | 0 |
| `next` | Next page | 2 |
| `first` | First page | 0 |
| `last` | Last page based on current total | 2 |

Every link must still preserve `status=PAID`, `size=20`, and the ordering `id,asc`. A `next` link that drops `status` leads to a different result set, even if the page number looks right.

Therefore, a page link can be viewed as:

```text
Result set URI
    + filter criteria
    + sort order
    + page size
    + target page position
```

Not every relation appears in every response. On the first page, there is no previous page; on the last page, there is no next page. Clients should inspect the provided relations rather than assuming all five links are always present.

## 2. Which Component Builds the Links?

Spring Data Commons provides `PagedResourcesAssembler<T>` to convert a `Page<T>` into a **Spring HATEOAS** pagination model and append navigation links.

Distinguish clearly:

| Type | Role in this lesson |
| --- | --- |
| `org.springframework.data.domain.Page` | Paginated result and information about pages |
| `org.springframework.data.web.PagedResourcesAssembler` | Uses page, resolver, and URI to build a linked model |
| `org.springframework.hateoas.PagedModel` | Response model capable of carrying metadata and links |
| `org.springframework.data.web.PagedModel` | Commons' simple page representation; does not generate navigation links |

The assembler class resides in a Spring Data package, yet the `PagedModel` type used for links here belongs to the HATEOAS package. Do not swap the import to the Commons class and expect the same API.

Assembler conversion methods and constructors are described in [PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html).

Processing flow:

```text
HTTP Request
    -> Resolver creates Pageable
    -> Service/repository creates Page
    -> Assembler reads page state
    -> Assembler picks base URI and fills target page parameters
    -> HATEOAS model is serialized
```

The assembler does not generate query data. A store must support the corresponding query type, or the application must provide a valid paginated result beforehand.

## 3. Controller Example Using the Current Request URI

The example assumes Java 17 or later, Spring MVC, Spring Data Web Support, and Spring HATEOAS configured for HAL. `OrderQueries` is implemented by the application using the appropriate store query mechanism.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.server.core.Relation;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderQueries queries;

    OrderController(OrderQueries queries) {
        this.queries = queries;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    PagedModel<EntityModel<OrderView>> list(
            @RequestParam(name = "status", defaultValue = "PAID")
            String status,
            @PageableDefault(size = 20, sort = "id")
            Pageable pageable,
            PagedResourcesAssembler<OrderView> assembler) {

        Page<OrderView> page =
                queries.findByStatus(status, pageable);

        return assembler.toModel(page);
    }
}

interface OrderQueries {
    Page<OrderView> findByStatus(
            String status,
            Pageable pageable);
}

@Relation(collectionRelation = "orders")
record OrderView(Long id, String status) {
}
```

`OrderQueries` is a query port; Spring does not automatically generate an implementation from method names alone. The implementation must enforce `status`, data scope, and appropriate query policies. This illustrative controller also does not implement a sort validation policy.

With the request:

```http
GET https://api.example.com/api/orders?status=PAID&page=1&size=20&sort=id,asc
Accept: application/hal+json
```

and 55 total elements, the **links and metadata excerpt** might look like:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders?status=PAID&page=1&size=20&sort=id,asc"
    },
    "prev": {
      "href": "https://api.example.com/api/orders?status=PAID&page=0&size=20&sort=id,asc"
    },
    "next": {
      "href": "https://api.example.com/api/orders?status=PAID&page=2&size=20&sort=id,asc"
    },
    "first": {
      "href": "https://api.example.com/api/orders?status=PAID&page=0&size=20&sort=id,asc"
    },
    "last": {
      "href": "https://api.example.com/api/orders?status=PAID&page=2&size=20&sort=id,asc"
    }
  },
  "page": {
    "size": 20,
    "number": 1,
    "totalElements": 55,
    "totalPages": 3
  }
}
```

The order items section is omitted in this excerpt. Property order or equivalent percent-encoding in URLs may vary; compare URI semantics rather than mechanically matching character-by-character.

Passing the assembler into a handler and coordinating with resolvers is part of [hypermedia integration in Spring Data Web Support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html). Merely declaring a media type on a mapping does not replace configuring HAL infrastructure in the application.

## 4. What Does the Current URI Include?

A public URI may consist of:

```text
https://api.example.com/shop/api/orders?status=PAID&page=1&size=20
|----| |-------------| |-------------| |-----------------------------|
scheme      host             path                 query
```

The path may include a context path, servlet mapping, or prefix defined by deployment infrastructure. Do not assume every application runs at root `/`.

When no explicit base URI is specified, the assembler can use the current request's URI. At the Spring MVC level, two factory methods are easily confused:

| Factory method | Includes current query? |
| --- | --- |
| `ServletUriComponentsBuilder.fromCurrentRequest()` | Yes |
| `ServletUriComponentsBuilder.fromCurrentRequestUri()` | No |

This difference is documented in [ServletUriComponentsBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/support/ServletUriComponentsBuilder.html).

If you build a URI manually from the query-less option and only append `page` and `size`, the application can accidentally drop `status`, search keywords, or other filters.

### 4.1. Same Path Does Not Mean Same Dataset

These two URIs share the same path but represent different queries:

```http
/api/orders?status=PAID&page=0&size=20
/api/orders?status=CANCELLED&page=0&size=20
```

Navigation links must continue querying the dataset currently being represented. Do not merely take the path and increment a number.

### 4.2. Not Every Search State Exists in the URI

Criteria placed in a request body or temporary frontend state do not automatically appear in the current URI.

If results are produced from a complex search payload, design how to continue querying: put supported criteria into query parameters, create an identifiable search resource, or provide another mechanism per the API contract. A GET link will not automatically resend the previous request's body.

Server-side default values or normalized filters must also be considered. If the URI omits `status` and the controller always defaults to `PAID`, subsequent navigation may rely on the same default. If you want links to explicitly state the resolved status, the application must place that value into the appropriate base URI.

## 5. Preserving Filters, Sorting, and Proper Encoding

### 5.1. Replace Only the Target Page Position

With the request:

```http
GET /api/orders?status=PAID&page=1&size=20&sort=createdAt,desc&sort=id,asc
```

The `next` link must retain both sort keys. If only `sort=id,asc` remains, the result set's ordering has changed.

For a single-valued pagination parameter, **replace** the old value instead of appending:

```text
Correct intent:
?page=2&size=20

Prone to inconsistent handling:
?page=1&page=2&size=20
```

Spring's pagination URI builder uses the resolver to populate the right position and size. When customizing links manually, uphold the same rule to avoid unintended duplicate `page`/`size` parameters.

### 5.2. Repeated Parameters Can Be Valid and Meaningful

`sort` can repeat to express multiple priority orders. Filters such as `tag` may also be designed as multi-valued.

Do not collapse the entire query into a `Map<String, String>` and rebuild it if the contract has multi-valued parameters, because one value will overwrite another. The URI structure must preserve each parameter's full set of values.

### 5.3. Do Not Concatenate Strings Arbitrarily to Encode Values

Suppose the keyword is `A+B & C`. If concatenated directly onto `?q=`, the plus sign and `&` can be misinterpreted when the next request is parsed.

Example building a URI from a raw value via template:

```java
import java.net.URI;

import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
        .fromUriString("https://api.example.com/api/orders")
        .queryParam("q", "{keyword}")
        .queryParam("page", 1)
        .queryParam("size", 20)
        .encode()
        .buildAndExpand("A+B & C")
        .toUri();
```

This snippet only illustrates encoding a URI with default parameter names; it does not replace resolvers across all pagination configurations.

Spring explains template and URI variable encoding in the [URI building guide](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-uri-building.html). When manipulating an already-encoded URI, avoid re-encoding the entire string as if it were still raw values, which double-encodes percent signs.

## 6. Request-Reading Resolver and Link-Building Resolver Must Stay in Sync

### 6.1. Parameter Names Are Not Always page, size, sort

An application might choose the contract:

```http
GET /api/orders?p=1&limit=20&order=createdAt,desc&order=id,asc
```

If the server reads `p` while links generate `page`, clients following `next` can fall back to the default page. The link is syntactically valid yet functionally broken.

`HateoasPageableHandlerMethodArgumentResolver` both resolves page info and appends parameters to URIs. See [HATEOAS-aware resolver API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/HateoasPageableHandlerMethodArgumentResolver.html).

The sort parameter name belongs to the paired sort resolver's configuration. Renaming `page` and `size` parameters does not simultaneously rename `sort` conventions.

### 6.2. 1-Based Conventions Must Convert Consistently

When HTTP is configured to start at 1:

```text
Request page=1  -> Internal Page has page number 0
Request page=2  -> Internal Page has page number 1
```

When building links, the resolver must perform the reverse conversion exactly once. Do not add 1 manually in the controller and let the resolver add 1 a second time.

The assembler implementation cited in this lesson also aligns HATEOAS metadata `number` with the resolver's one-indexed setting. Therefore, do not infer HATEOAS model behavior from the simple `org.springframework.data.web.PagedModel` class, which reads `number` directly from the source page.

The mechanism for populating page parameters and adjusting indices is shown in [HateoasPageableHandlerMethodArgumentResolver source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/HateoasPageableHandlerMethodArgumentResolver.java).

### 6.3. Links Should Reflect the Actually Applied Pagination Result

A client may request an oversized `size` and the server normalizes it down to a smaller size. With the default assembler flow, the result's `Pageable` info is used when generating links.

Do not copy an unapplied raw size back into every link. Similarly, if the service adjusted page or sort order per a clearly published policy, metadata and links must describe that actual result.

The assembler does not decide for the application when to return 400 for invalid requests. Binding, contract validation, and result representation remain distinct responsibilities.

## 7. Specifying a Custom Base URI or Self Link

### 7.1. Fixed Base URIs Must Retain All Query Criteria

One scenario requiring a custom base URI is when the public API path differs from the URI the backend receives. The assembler constructor can accept a `UriComponents` as the base URI.

The following helper example applies to **a single unqualified paginated set**, with the public collection URI taken from trusted configuration:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.web.HateoasPageableHandlerMethodArgumentResolver;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.util.UriComponents;
import org.springframework.web.util.UriComponentsBuilder;

// Place method in a utility class or application component.
static PagedModel<EntityModel<OrderView>> publicPage(
        Page<OrderView> page,
        String status,
        String publicCollectionUri,
        HateoasPageableHandlerMethodArgumentResolver configuredResolver) {

    UriComponents baseUri = UriComponentsBuilder
            .fromUriString(publicCollectionUri)
            .queryParam("status", "{status}")
            .encode()
            .buildAndExpand(status);

    PagedResourcesAssembler<OrderView> assembler =
            new PagedResourcesAssembler<>(
                    configuredResolver,
                    baseUri);

    return assembler.toModel(page);
}
```

Assume `publicCollectionUri` is a query-less collection URI and `status` has already been validly handled by the application. If the query also has keywords, date ranges, or other filters, the helper must include them in the base URI as well. Pagination parameters are appended by the resolver from the result page.

The key point is passing a properly configured resolver. Instantiating an assembler with a default resolver while the handler uses different conventions breaks consistency.

### 7.2. The Overload Accepting Link Treats It as the Provided Self

Another option:

```java
import org.springframework.hateoas.Link;

Link selfLink = Link.of(publicSelfHref).withSelfRel();
return assembler.toModel(page, selfLink);
```

This snippet assumes `publicSelfHref` has already been built by the application as an accurate `self` link for the current result.

Distinguish a complete `self` link from a collection URI lacking a page position. In the cited current implementation, this overload preserves the application-provided `self` link and uses its `href` as the base for building navigation links. Do not rely on the overload to automatically fix a `self` link pointing to the wrong page or missing filters.

If you want the assembler to fill in `self` too via the resolver, using a base URI with `toModel(page)` has different semantics from passing an explicit `self` link. How URIs are chosen and each relation is added is shown in [PagedResourcesAssembler source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/PagedResourcesAssembler.java).

## 8. Multiple Pageables Need the Right Qualifier Context

A dashboard may contain two independent lists. Illustrative signature:

```java
import org.springframework.beans.factory.annotation.Qualifier;

void dashboard(
        @Qualifier("orders") Pageable orders,
        @Qualifier("customers") Pageable customers,
        @Qualifier("orders")
        PagedResourcesAssembler<OrderView> ordersAssembler,
        @Qualifier("customers")
        PagedResourcesAssembler<CustomerView> customersAssembler) {

    // Build a separate model from the Page of each dataset.
}
```

Here `CustomerView` represents the DTO of the customer list. The snippet illustrates parameters; an actual handler needs proper mappings, queries, and return type.

With default qualifier conventions, the URI may look like:

```http
GET /api/dashboard?orders_page=1&orders_size=20&customers_page=0&customers_size=5
```

When navigating the orders list, links must update `orders_page` and preserve the customers list's context per the dashboard contract.

The assembler must be paired with the corresponding `Pageable` parameter to know the qualified parameter names. The mechanism for matching parameters by qualifier is shown in [PageableMethodParameterUtils](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/PageableMethodParameterUtils.java).

That is why you should not replace an infrastructure-resolved assembler with a manually instantiated one lacking context and assume `orders_page` and `orders_size` will still be preserved correctly.

## 9. Current URI Behind a Reverse Proxy

Suppose the client calls:

```text
https://api.example.com/shop/api/orders
```

while the backend receives the request at an internal address:

```text
http://order-service:8080/api/orders
```

If links are generated from uncorrected internal details, the response may contain the wrong scheme, hostname, port, or lack the `/shop` prefix. Clients following those links may be unable to reach the public API.

Spring provides mechanisms to process forwarded info through filters or corresponding server infrastructure. Request-based URI builders must see the corrected info after that step. `ServletUriComponentsBuilder` does not arbitrarily read every forwarded header as a substitute for deployment configuration.

Establish a trust boundary at the proxy: edge proxies strip or overwrite forwarded headers from untrusted sources, and the application then processes system-authorized info. The mechanism and rationale are presented in [Spring Framework Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).

When verifying links in a deployed environment, test from the public client perspective. A result that looks right when calling `localhost` directly does not prove the path through the gateway works properly.

## 10. Relations Depend on Result Type and Page State

### 10.1. Do Not Fabricate Previous or Next Pages

The assembler relies on page states such as `hasPrevious()` and `hasNext()`. A content length equal to `size` does not by itself prove more data follows.

With `PagedResourcesAssembler`'s default configuration, `first` and `last` appear when previous or next navigation is possible. You can use `setForceFirstAndLastRels(true)` if the contract wants those two relations always included; this option does not create extra data or make a nonexistent page valid.

In a result set with only a single page, do not treat the absence of `next` or `prev` as a serialization bug.

### 10.2. Slice Lacks a Page-Style Total

When you only have a `Slice`, the application can know whether a next chunk exists without knowing the total number of pages. In that case, do not construct a `last` link using an assumed total.

Spring Data provides `SlicedResourcesAssembler` for the corresponding result type; see [SlicedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/SlicedResourcesAssembler.html). Choosing `Page` or `Slice` must match API needs and store capabilities.

### 10.3. Links Do Not Create Data Snapshots

For consistent navigation, queries need sufficiently deterministic ordering, such as `createdAt,desc` followed by `id,asc` to break ties among records sharing the same creation date.

However, a valid link does not prevent data from changing between two requests. Inserted, deleted, or sort-key-modified records can cause offset pagination to drift. If business rules require a different consistency level, design an appropriate query strategy; do not try to solve it solely by changing link representation.

## 11. Clients Following Relations and Scenarios to Verify

With a hypermedia contract, clients can look up the `next` relation in the response and use the provided `href`. If `next` is absent, the UI can disable moving to the next page.

Do not take `href` and append another `page` parameter, producing duplicate parameters. If a response provides a URI template, clients must process it per the template contract rather than sending literal braces as a complete URI.

Several valuable scenarios to verify in the application:

| Scenario | What to observe |
| --- | --- |
| First, middle, last page | Relations appear matching exact state |
| Adding `status` filter | All links continue within the same result set |
| Multiple `sort` parameters | All keys and precedence order are preserved |
| Values with `+`, spaces, or `&` | Follow-up request receives exact original value |
| Server-capped size | Metadata and links match effective size |
| Renamed `page`/`size`/`sort` | Links use exact names read by resolver |
| 1-based HTTP numbering | Index is not converted twice |
| Two paginated sets | Only target set updates; qualifiers preserved |
| Running under context path or gateway | Public scheme, host, port, and path are accurate |
| Empty or single-page set | Do not require meaningless relations |
| Custom base URI or self link | Preserves all filters and accurately describes current page |

A proper navigation link must take the client to the next step of the same query. Achieving that requires coordination across public URIs, filters, parameter resolvers, and the page state actually returned by the repository.

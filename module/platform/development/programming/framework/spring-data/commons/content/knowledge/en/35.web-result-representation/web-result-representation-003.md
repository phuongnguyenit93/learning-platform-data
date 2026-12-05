# org.springframework.data.web.PagedModel

`org.springframework.data.web.PagedModel<T>` is the type that represents a page of data at the web layer of Spring Data Commons. It wraps a `Page<T>` to produce JSON with clear content and pagination metadata, rather than letting clients depend directly on how the `PageImpl` implementation is serialized.

This lesson belongs to the **Web Result Representation** chapter of the **SPRING_DATA_COMMONS** module. The focus is on turning repository results into an HTTP response contract, preserving the semantics of pagination, projections, and metadata without attributing extra query capabilities to the store.

## 1. Why Do We Need a Dedicated Representation Type?

A repository may return:

```java
Page<ProductView> page = queries.findProducts(pageable);
```

`Page` is a useful abstraction in Java: it holds the current page's data, position information, and total element count. However, an HTTP response needs a structure that clients can rely on over the long term.

If a `PageImpl` is returned directly so a serializer discovers its getters, the JSON becomes coupled to the implementation class's API. Changes made for library internals can alter the response shape even when the endpoint's business logic has not changed.

`PagedModel` provides a dedicated representation layer for this job. Introduced in Spring Data Commons **3.3**, it accepts a `Page` via its constructor and does not require adding Spring HATEOAS just to use this simple wrapper. See [PagedModel API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedModel.html).

The flow of responsibilities can be illustrated as follows:

```text
Store executes query
        |
        v
Page<Entity> or Page<Projection>
        |
        v
Page<DTO> for API
        |
        v
org.springframework.data.web.PagedModel<DTO>
        |
        v
JSON response
```

Not every endpoint needs an entity-to-DTO step: the repository may already return a projection or suitable data type. What matters is choosing the public content before building the web representation.

## 2. JSON Structure: content and page

With standard JSON configuration, the response has the form:

```json
{
  "content": [
    {"id": 103, "name": "Desk"},
    {"id": 104, "name": "Desk Lamp"}
  ],
  "page": {
    "size": 2,
    "number": 1,
    "totalElements": 5,
    "totalPages": 3
  }
}
```

Meaning in this example:

| Field | Interpretation |
| --- | --- |
| `content` | The two products of the page being returned |
| `page.size` | Page size is 2 |
| `page.number` | Page index is 1, i.e., the second page when zero-indexed |
| `page.totalElements` | There are 5 total products in the result set |
| `page.totalPages` | There are 3 pages at the current page size |

This is the result set after query filtering, not necessarily all products in the database.

The order of properties in a JSON object carries no business meaning. Clients should read by field name, not rely on whether `number` appears before or after `totalPages`.

### 2.1. Java Getter Names Differ from JSON Field Names

In Java:

```java
List<ProductView> products = body.getContent();

PagedModel.PageMetadata metadata = body.getMetadata();
long number = metadata.number();
long total = metadata.totalElements();
```

In JSON, metadata resides under the **`page`** key, not `metadata`. This name mapping is declared on the representation type; see [PagedModel source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/PagedModel.java).

`PageMetadata` is a record with components `size`, `number`, `totalElements`, and `totalPages`, all of type `long`. Because it is a record, access them with `metadata.number()`, rather than assuming a `metadata.getNumber()` method. See [PageMetadata API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedModel.PageMetadata.html).

### 2.2. Does Not Include All Properties of PageImpl by Default

This simple representation does not automatically output fields such as:

```text
pageable
sort
first
last
numberOfElements
_links
```

If an existing client reads `pageable.pageNumber` or `first`, switching to `PagedModel` is a response contract change that must be managed. Do not simply change the Java return type and assume the frontend can still read the old structure.

The length of `content` indicates the actual number of elements in the response. It can be smaller than `page.size`, such as on the last page.

## 3. Minimal Example Without a Repository

The following example uses Java 17 or later and Spring Data Commons with `PagedModel`. Data is constructed in memory to clearly see the relationship between content and metadata:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.PagedModel;

record ProductView(Long id, String name) {
}

class PageRepresentationExample {

    static PagedModel<ProductView> example() {
        List<ProductView> content = List.of(
                new ProductView(103L, "Desk"),
                new ProductView(104L, "Desk Lamp"));

        Page<ProductView> page = new PageImpl<>(
                content,
                PageRequest.of(1, 2),
                5);

        return new PagedModel<>(page);
    }
}
```

When the result is serialized by appropriate JSON infrastructure, it corresponds to the structure in Section 2.

The three arguments of `PageImpl` here are page content, page request info, and total number of elements. The total of 5 is assumed for the illustrative data. In a real application, never replace the total element count with an arbitrary number just to populate metadata.

In particular, `new PageImpl<>(content)` is not equivalent to passing in the content of an arbitrary page from a larger set. That single-argument constructor treats the supplied list as the entire result set. Constructor semantics are described in [PageImpl API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/PageImpl.html).

## 4. Returning PagedModel Directly from a Controller

Assume the application already has Spring MVC, `Pageable` binding support, JSON infrastructure, and an implementation of `ProductQueries`.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedModel;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/products")
class ProductController {

    private final ProductQueries queries;

    ProductController(ProductQueries queries) {
        this.queries = queries;
    }

    @GetMapping
    PagedModel<ProductView> list(
            @PageableDefault(size = 2, sort = "id")
            Pageable pageable) {

        Page<ProductView> page = queries.findProducts(pageable);
        return new PagedModel<>(page);
    }
}

interface ProductQueries {
    Page<ProductView> findProducts(Pageable pageable);
}
```

`ProductView` reuses the record from the previous example. `ProductQueries` is an application-implemented query port; method names on this interface do not automatically make it a Spring Data repository.

The implementation can call a repository on a store that supports pagination and apply necessary query criteria. Example request:

```http
GET /api/products?page=1&size=2&sort=id,asc
```

In this flow:

- The resolver converts HTTP parameters into `Pageable`.
- The service or repository executes the query to obtain a `Page`.
- The controller wraps the page into a `PagedModel`.
- The HTTP message converter serializes the model into JSON.

The `PagedModel` constructor does not query the database, look up repositories, or create endpoints. The `/api/products` mapping is still declared by the controller.

## 5. Converting Elements to DTOs Before Wrapping

### 5.1. Page.map Preserves Pagination Structure

Suppose the service already has a `Page<Product>`, where the domain `Product` has `getId()` and `getName()` getters. Elements can be converted as follows:

```java
Page<ProductView> viewPage = productPage.map(
        product -> new ProductView(
                product.getId(),
                product.getName()));

PagedModel<ProductView> body = new PagedModel<>(viewPage);
```

`Page.map` is the operation that transforms each element to a new type, defined in [Page API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html). With `PageImpl`, this mapping preserves pagination info and the total from the source page.

You do not need to extract the list and manually reassemble a `PageImpl` just to change the element type. Doing so easily drops the page number or total record count.

### 5.2. Generics Do Not Automatically Turn Entities into DTOs

Writing `PagedModel<ProductView>` is not a command to map entity fields. The wrapped object must already have the appropriate content type.

If you wrap `Page<Product>`, the content remains `Product` objects. `PagedModel` does not strip fields, apply projections, or override the serialization policy of individual elements.

For stores that support projections, you can select a projection directly at query time. However, using `Page.map` after loading an entity does not automatically make the database select only the columns present in the DTO. Data loading cost is determined by the store's query and mapping.

### 5.3. Post-Pagination Filtering Easily Makes Metadata Misleading

An error-prone handling pattern:

```text
Fetch Page with total 100 elements
    -> Remove unauthorized elements from content
    -> Still return metadata total 100
```

At that point, the list and metadata no longer describe the same result set. If data must be restricted by tenant, read permissions, or business rules, apply the appropriate scope to the query and total calculation.

A DTO helps control element representation; it does not fix a query with the wrong data scope.

## 6. Enabling VIA_DTO to Simplify PageImpl Representation

You do not necessarily have to rewrite every handler from `Page<T>` to `PagedModel<T>`. Spring Data Web Support provides an indirect serialization mode via DTO:

```java
import static org.springframework.data.web.config
        .EnableSpringDataWebSupport.PageSerializationMode.VIA_DTO;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport(pageSerializationMode = VIA_DTO)
class PageJsonConfiguration {
}
```

This example assumes the application's Spring MVC configuration already exists. If the application already has corresponding web support configuration, integrate this option there rather than creating competing registrations.

The handler can continue declaring:

```java
@GetMapping("/api/products")
Page<ProductView> list(Pageable pageable) {
    return queries.findProducts(pageable);
}
```

This is an alternative to the handler returning `PagedModel`, not a second mapping to place concurrently in the same controller.

`VIA_DTO` mode routes `PageImpl` instances through the `PagedModel` wrapper when rendering JSON. `DIRECT` mode renders them directly. The meaning of both options is defined in [PageSerializationMode API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/config/EnableSpringDataWebSupport.PageSerializationMode.html).

### 6.1. Java Signature and JSON Shape Are Two Different Things

When using `VIA_DTO`:

```text
Java return type: Page<ProductView>
Common runtime implementation: PageImpl<ProductView>
JSON: content + page
```

Changing the serialization mode does not turn a local variable in a service into a `PagedModel`. Java code continues working with `Page`; the conversion belongs to the JSON representation layer.

API documentation or schemas used by clients must describe the actual JSON, even when schema generation tools see the Java signature as `Page<T>`.

### 6.2. Do Not Generalize to Every Return Type

The documented mechanism targets `PageImpl`. Do not assume a custom `Page` implementation, a `Slice`, a `Window`, or an arbitrary list is automatically converted to the same representation.

If you want to explicitly specify the response type at an endpoint, wrapping directly with `new PagedModel<>(page)` makes the intent clearer. If you want to apply it uniformly across handlers returning `PageImpl`, `VIA_DTO` is a shared configuration option.

Serialization configuration also depends on the application's actual JSON infrastructure. A custom `ObjectMapper` or message converter built by the application needs proper integration with the version in use; the annotation does not guarantee every standalone mapper automatically inherits the same behavior.

## 7. Understanding Metadata in Edge Cases

### 7.1. Last Page Has Fewer Elements Than Size

With 5 total elements and size 2, the page with number 2 can return:

```json
{
  "content": [
    {"id": 105, "name": "Bookshelf"}
  ],
  "page": {
    "size": 2,
    "number": 2,
    "totalElements": 5,
    "totalPages": 3
  }
}
```

`size` remains 2; the actual number of elements on this page is 1.

### 7.2. No Matching Data

An empty page with explicit request info can be represented as:

```java
Page<ProductView> emptyPage =
        Page.empty(PageRequest.of(0, 2));

PagedModel<ProductView> body = new PagedModel<>(emptyPage);
```

With this paged empty page, the typical response is:

```json
{
  "content": [],
  "page": {
    "size": 2,
    "number": 0,
    "totalElements": 0,
    "totalPages": 0
  }
}
```

Do not replace an empty page with `null` or omit the `content` field if the API contract chose a content array. The `PagedModel` constructor requires a non-null `Page`.

Also do not insist that every kind of empty page, including unpaged cases, must have metadata identical to this example. The wrapper reads values from the source page.

### 7.3. Requesting a Page Beyond Total Pages

If the result set has 3 pages and the client requests page index 8, `PagedModel` does not automatically clamp `number` back to 2. It is not a request validator and does not choose HTTP error codes.

The application needs a policy on whether to return an empty page or report an error. Response metadata must correspond to the result and that policy; do not alter the page number to pretend a different request was executed without an explicit contract.

### 7.4. One-Indexed Requests Do Not Automatically Change Output Metadata

A resolver can be configured to accept the first page as `page=1` from HTTP, yet internal `Page` objects typically still use 0-based indexing. `PagedModel` takes `number` from the source page.

If an API wants both requests and responses to be 1-based, design a corresponding output representation, such as a custom DTO. Enabling one-indexed parameters on the resolver alone does not perform that output conversion.

## 8. Distinguishing Two Classes Named PagedModel

| Characteristic | `org.springframework.data.web.PagedModel` | `org.springframework.hateoas.PagedModel` |
| --- | --- | --- |
| Module | Spring Data Commons | Spring HATEOAS |
| Purpose here | Simple page representation with content and metadata | Paginated collection model capable of carrying links |
| Common construction | `new PagedModel<>(page)` | Using HATEOAS APIs or an appropriate assembler |
| Page navigation links | Not automatically generated | Can carry built or added links |
| Need for HATEOAS | Not required for this simple wrapper | Requires Spring HATEOAS |

The HATEOAS class's ability to carry metadata and links is shown in [Spring HATEOAS PagedModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html).

A common mistake is letting the IDE auto-import the HATEOAS class, after which `new PagedModel<>(page)` no longer matches the API being studied. Check the full package name, not just the short class name.

Calls such as `PagedModel.of(...)` or `PagedModel.empty(...)` belong to the HATEOAS class API, not the Commons class covered in this lesson. With Commons, to return an empty page, create an empty `Page` and wrap it.

If `next`, `prev` links and a proper hypermedia representation are required, choose the corresponding HATEOAS infrastructure and assembler. Merely renaming an import does not build a link policy for an API.

## 9. PagedModel Does Not Change Repository Capabilities

Putting results inside a `PagedModel` does not create the following capabilities:

- Automatically adding pagination to a query or store that does not support it.
- Turning a `Slice` into a `Page` with an accurate total element count.
- Automatically executing or optimizing count queries.
- Turning a blocking access path into a non-blocking one.
- Automatically fixing invalid sorting or adding a unique sort key.
- Automatically enabling auditing or exporting repositories as REST APIs.

A `Page` with a total element count needs a valid source for that total. The store may run a count query, use available information, or optimize based on context. The wrapper does not eliminate that cost.

When an endpoint only needs data and an indicator of whether a next page exists, a `Slice`-based contract may be more sensible. Do not fabricate a total from the current page's length just to force results into `PagedModel`.

With data changing between requests, a consistent JSON representation also does not snapshot the entire dataset. Schema stability, result ordering, and consistency across reads are separate concerns.

`page` metadata is pagination metadata. It does not replace domain metadata such as creator, creation timestamp, or record version.

## 10. Incorporating This Representation into the API Contract

Before using `PagedModel`, decide on the element content and metadata semantics clients will receive. The contract can be stated as:

```text
GET /api/products

Response:
- content: array of ProductView
- page.size: page size
- page.number: zero-based page index
- page.totalElements: total elements in the same filtered set
- page.totalPages: total number of pages

Not exposed in this representation:
- internal structure of Pageable
- automatic navigation links
```

When replacing a response that directly serializes `PageImpl`, cross-check the fields the frontend currently reads. Moving from many top-level internal properties to `content` and `page` may require client updates or API versioning.

Valuable scenarios to verify in the application include:

| Scenario | What to verify |
| --- | --- |
| Middle page | Page number, size, and total match the query |
| Partial last page | `content.length` is smaller than size while metadata remains accurate |
| No results | Empty array and metadata consistent with the source page |
| Mapping entity to DTO | Element type changes, pagination info is preserved |
| Enabling `VIA_DTO` | Actual JSON switches to the expected representation |
| Importing HATEOAS class by mistake | Detect wrong package and wrong construction API |
| Authorization or tenant filtering | Content and total describe the same scope |
| Library version upgrade | HTTP schema continues to satisfy the published contract |

Using this class at the web boundary maintains clear boundaries: the repository produces data results, the application selects the element DTO, and `PagedModel` provides the page representation for clients to consume.

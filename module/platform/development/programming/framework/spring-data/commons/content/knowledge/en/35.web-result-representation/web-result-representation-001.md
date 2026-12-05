# Designing Stable Paginated JSON for Clients

## Objectives and Scope

A list API does not only return records. Clients also need to know which page they are viewing, the applied page size, and how many matching results exist. Together, this information forms a web contract that frontends, mobile apps, or integration systems can rely on over the long term.

This lesson belongs to the **Web Result Representation** chapter of the **SPRING_DATA_COMMONS** module. The content uses common abstractions such as `Page`, `Pageable`, `Slice`, and projections/DTOs to design responses. Query execution, mapping, and determining the total record count still depend on the underlying data store module.

The objectives are:

1. Decouple the public JSON structure from internal pagination implementations.
2. Clearly define the semantics of metadata fields.
3. Map page content to DTOs while preserving pagination metadata.
4. Choose between custom DTOs, Spring Data `PagedModel`, and hypermedia representations.
5. Keep the contract consistent when results are empty, inputs are constrained, or data changes.

Java examples use Java 17+ record syntax. They assume the application already has Spring MVC, an appropriate JSON message converter, and Spring Data Web Support. You do not need to pick a specific store to understand response design; an actual repository can only use the capabilities supported by its store module.

## 1. What Does Stability Mean Here?

Suppose the frontend is reading:

~~~javascript
const rows = response.content;
const currentPage = response.page.number;
const totalRows = response.page.totalElements;
~~~

A backend change might not break repository calls yet still break the frontend, for example:

- Renaming `content` to `items`.
- Moving `number` out of `page` to the top level.
- Changing the first page number from 0 to 1.
- Returning `null` instead of an empty array.
- Changing `totalElements` from a number to a string without a compatibility plan.
- Changing the meaning of `size` from page size to the actual number of returned elements.

Therefore, stability covers **structure**, **data types**, and **semantics**. Preserving field names alone is not enough.

A stable schema also does not guarantee that every read sees the exact same data. For example, a product could be added between two requests. The JSON contract and data consistency are two separate requirements that must be designed independently.

The flow of responsibilities should be clear:

~~~mermaid
flowchart LR
    A["HTTP parameters"] --> B["Pageable and query policy"]
    B --> C["Store-module repository"]
    C --> D["Domain or projection Page"]
    D --> E["Element and metadata mapping"]
    E --> F["Public JSON DTO"]
    F --> G["Client"]
~~~

Objects passed between repositories and services can change during refactoring. The DTO at the HTTP boundary serves to protect the contract published to clients.

## 2. Why Not Rely on Direct PageImpl JSON?

A controller can return `Page<Product>` and let the JSON converter serialize the returned object. However, the actual runtime type is usually `PageImpl`, which is an implementation of the data access abstraction.

When serialized directly, the response may contain details such as `pageable` or the internal representation of `sort`. That set of fields and structure can be affected by the implementation's API and serializer configuration.

Spring Data advises against relying on direct serialization of `PageImpl` as a stable JSON contract. A Java API change intended for internal purposes can alter the JSON seen by clients. See [Spring Data Commons — Creating JSON representations for Page](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html#core.web.page).

An example of what should not become a client dependency is a deep path like:

~~~javascript
const sorted = response.pageable.sort.sorted;
~~~

The issue is not the variable name `sorted`. The issue is that the client is depending on a structure that the API did not intentionally design for it.

The following approaches do not by themselves create a stable contract:

- Declaring the return type as the `Page` interface while still serializing the same implementation.
- Suppressing warnings in logs.
- Taking a snapshot of one response and treating it as a long-term schema.
- Adding a few annotations to hide certain getters without managing the full schema.

A clearer approach is to choose an intentional representation: an application-defined DTO, a paginated DTO provided by Spring Data, or an agreed-upon hypermedia media type.

## 3. Designing a Concrete JSON Contract

In the main implementation, we choose the following contract:

~~~http
GET /products?q=keyboard&page=1&size=2&sort=id,asc
Accept: application/json
~~~

~~~json
{
  "content": [
    {
      "id": "p-103",
      "name": "Mechanical Keyboard"
    },
    {
      "id": "p-104",
      "name": "Compact Keyboard"
    }
  ],
  "page": {
    "number": 1,
    "size": 2,
    "numberOfElements": 2,
    "totalElements": 5,
    "totalPages": 3
  }
}
~~~

This is an illustrative contract chosen by the application, not a claim about the default JSON of `PageImpl`.

### Exact Meaning of Each Field

| Field | Meaning in this contract |
|---|---|
| `content` | Array of DTOs for the current page, always present and non-null |
| `page.number` | Current page index, starting from 0 |
| `page.size` | Effective page size after applying policies |
| `page.numberOfElements` | Actual number of elements in `content` |
| `page.totalElements` | Total number of records matching all query criteria and access permissions |
| `page.totalPages` | Total number of pages based on total results and effective page size |

With 5 results and a page size of 2, there are 3 pages indexed 0, 1, and 2. The last page may have only one element, while `size` remains 2.

When the total is exact and the page size is positive, the expected relationships are:

~~~text
numberOfElements = content.length
0 <= numberOfElements <= size
totalPages = ceil(totalElements / size)
~~~

In this contract, if total results equal 0, then `totalPages` equals 0. This does not require changing the requested page to `null`.

Source accessors can be cross-referenced in the [Page](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html) API. Field naming and nesting in JSON remain an API design decision.

### Reflecting Effective Values

If a client sends `size=1000` but the backend enforces a cap of 100, the response must reflect the effective size of 100 under this contract.

Do not copy the raw query string directly into metadata and return `size=1000` while the data is chunked by 100. Clients could miscalculate page counts, offsets, and navigation buttons.

If HTTP input uses 1-based page numbers, perform an intentional conversion. Do not let requests follow one convention and responses follow another without explanation.

## 4. Application-Controlled Pagination DTOs

A custom DTO ensures that only the fields the API has decided to support are exposed.

### 4.1. Public Element

~~~java
import java.util.Objects;

public record ProductSummary(
    String id,
    String name
) {
    public ProductSummary {
        Objects.requireNonNull(id, "id is required");
        Objects.requireNonNull(name, "name is required");
    }
}
~~~

The example intentionally includes only product ID and name. The ID is a string per the contract, even if the storage layer uses a different type.

You do not need to expose the entire entity in the response. An entity may contain lazy relationships, internal fields, or information the client does not need. A stable pagination envelope only solves part of the problem; the schema of each element must also be managed.

### 4.2. Envelope and Metadata

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.data.domain.Page;

public record PageJson<T>(
    List<T> content,
    Metadata page
) {
    public PageJson {
        content = List.copyOf(
            Objects.requireNonNull(content, "content is required")
        );
        Objects.requireNonNull(page, "page metadata is required");
    }

    public static <T> PageJson<T> from(Page<T> source) {
        Objects.requireNonNull(source, "source page is required");

        if (source.getPageable().isUnpaged()) {
            throw new IllegalArgumentException(
                "This representation requires a paged result"
            );
        }

        Metadata metadata = new Metadata(
            source.getNumber(),
            source.getSize(),
            source.getNumberOfElements(),
            source.getTotalElements(),
            source.getTotalPages()
        );

        return new PageJson<>(
            source.getContent(),
            metadata
        );
    }

    public record Metadata(
        int number,
        int size,
        int numberOfElements,
        long totalElements,
        int totalPages
    ) {
    }
}
~~~

The Java types in this lesson are meant to be separate source units in the same application package when practicing.

The `from` factory reads existing results from `Page`. It does not execute a new count query and does not try to guess the total from the number of rows on the current page.

`List.copyOf` creates a list copy that cannot be modified through that reference and rejects null elements. It is not a deep copy of every inner object. In this example, elements are records of strings, making the data model simple and clear.

The factory rejects unpaged results because this contract requires a positive page size and meaningful pagination metadata. If the API also needs a mode to fetch everything, explicitly design that mode's representation and limits.

### 4.3. Map Domain First, Wrap Afterward

If a repository returns `Page<Product>`, a conversion step might look like:

~~~java
Page<ProductSummary> summaries = products.map(product ->
    new ProductSummary(
        product.getId().toString(),
        product.getName()
    )
);

PageJson<ProductSummary> response = PageJson.from(summaries);
~~~

This snippet assumes `products` is an already-queried domain page and `Product` has the corresponding accessors. Use `Page.map` to transform each element while preserving pagination metadata.

Do not enforce access control by removing some elements from `content` after pagination while keeping the original total. Doing so makes the counts and meaning of the response inaccurate. Access control, tenant, and search criteria must be applied properly during querying and counting.

Converting an entity to a DTO is mapping. Removing records alters the result set and requires an appropriate query design.

## 5. Controller and Boundary with Repositories

To avoid coupling the example to JPA or MongoDB, we define a query port:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface ProductCatalog {

    Page<ProductSummary> find(
        String query,
        Pageable pageable
    );
}
~~~

Implementations of `ProductCatalog` use the repository or template of the appropriate store module. It is responsible for applying query conditions, permitted policies, and returning accurate result metadata.

The controller focuses on representation:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    private final ProductCatalog catalog;

    public ProductController(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping(
        value = "/products",
        produces = "application/json"
    )
    public PageJson<ProductSummary> list(
        @RequestParam(name = "q", defaultValue = "")
        String query,

        @PageableDefault(size = 20, sort = "id")
        Pageable pageable
    ) {
        return PageJson.from(
            catalog.find(query, pageable)
        );
    }
}
~~~

The example requires an implementation bean of `ProductCatalog` to run in a real application. The controller does not provide the database, mapping, or repository itself.

The `@PageableDefault` annotation only specifies defaults. A real-world endpoint still needs to cap size, define allowed sort keys, and handle resource-intensive queries according to application requirements.

Do not fetch all results and use `subList` just to produce JSON that looks paginated. A correctly shaped representation does not prove the query was executed efficiently.

### The Total Must Belong to the Same Result Set

With `q=keyboard`, `totalElements` is the total number of products matching that condition within the data scope the caller is permitted to see.

It is not:

- The total number of all products in the system.
- The number of elements on the current page.
- The row count of a join query that has not properly handled entity semantics.
- An estimated number presented as an exact total.

Capabilities for generating queries, counts, or projections are determined by each module. Refer to [Defining Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html) to maintain a clear boundary between Commons contracts and store-specific queries.

## 6. Using Spring Data's PagedModel

When Spring Data's simple schema fits your needs, you can use `org.springframework.data.web.PagedModel`. This type has been provided since Spring Data 3.3 to create a stable JSON representation for `Page`.

An alternative controller can return:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class StandardProductController {

    private final ProductCatalog catalog;

    public StandardProductController(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping(
        value = "/standard/products",
        produces = "application/json"
    )
    public PagedModel<ProductSummary> list(
        @RequestParam(name = "q", defaultValue = "")
        String query,

        Pageable pageable
    ) {
        return new PagedModel<>(
            catalog.find(query, pageable)
        );
    }
}
~~~

The basic representation consists of `content` and metadata inside `page`:

~~~json
{
  "content": [
    {
      "id": "p-103",
      "name": "Mechanical Keyboard"
    },
    {
      "id": "p-104",
      "name": "Compact Keyboard"
    }
  ],
  "page": {
    "size": 2,
    "totalElements": 5,
    "totalPages": 3,
    "number": 1
  }
}
~~~

This is an alternative to the lesson's `PageJson` DTO: the standard metadata section does not include the `numberOfElements` field we added ourselves.

This type does not automatically add navigation links and does not require pulling in Spring HATEOAS just for a basic envelope. See [Spring Data PagedModel](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedModel.html).

Choosing a built-in envelope does not replace choosing the element type. `PagedModel<ProductEntity>` can still expose the entity schema; `PagedModel<ProductSummary>` keeps elements aligned with the designed DTO.

## 7. VIA_DTO Mode for Serialization

When you want `PageImpl` instances to be rendered through Spring Data's representation, you can configure:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

import static org.springframework.data.web.config.EnableSpringDataWebSupport.PageSerializationMode.VIA_DTO;

@Configuration
@EnableSpringDataWebSupport(
    pageSerializationMode = VIA_DTO
)
public class PageRepresentationConfiguration {
}
~~~

`VIA_DTO` mode causes `PageImpl` to be wrapped into `PagedModel` before rendering JSON. It differs from `DIRECT`, which renders the implementation directly.

Things to distinguish:

| Option | Java type at controller | Who defines the envelope? |
|---|---|---|
| Application `PageJson` DTO | `PageJson<ProductSummary>` | Application |
| Explicit wrapping with Spring Data `PagedModel` | `PagedModel<ProductSummary>` | Spring Data |
| Enabling `VIA_DTO` | Can continue returning `Page<ProductSummary>` | Configured rendering mechanism |
| Direct rendering of `PageImpl` | `Page<ProductSummary>` or implementation | Coupled to implementation serialization |

See the official description of [PageSerializationMode](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/config/EnableSpringDataWebSupport.PageSerializationMode.html).

A global configuration change can alter the JSON of multiple endpoints simultaneously. For APIs with active clients, this must be treated as a contract change requiring evaluation and planned rollout.

Snippets using annotations assume the corresponding Spring Data web configuration is active in the application. If `ObjectMapper` or JSON converters are customized separately, inspect the actual HTTP response rather than merely checking for the presence of the annotation.


## 8. When Hypermedia and Navigation Links Are Needed

Spring HATEOAS also has a type named `PagedModel`, but in a different package:

- `org.springframework.data.web.PagedModel`: Spring Data's basic representation.
- `org.springframework.hateoas.PagedModel`: representation model for hypermedia.

Do not swap these two imports just because the class names are identical.

When an application uses Spring HATEOAS, `PagedResourcesAssembler` converts a `Page` into a model with metadata and pagination links. Example method placed inside a controller that already has the `catalog` dependency:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/linked/products")
public PagedModel<EntityModel<ProductSummary>> linked(
    @RequestParam(name = "q", defaultValue = "")
    String query,

    Pageable pageable,
    PagedResourcesAssembler<ProductSummary> assembler
) {
    return assembler.toModel(
        catalog.find(query, pageable)
    );
}
~~~

This example requires Spring HATEOAS integration infrastructure. The final JSON also depends on the media type and representation configuration; with HAL, clients work with concepts like `_embedded` and `_links`.

Do not describe a HAL endpoint using the custom DTO's `content/page` schema and expect them to match. Relation names, element types, and empty collection cases must also be agreed upon.

The assembler contract is in [PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html); media types are explained in the [Spring HATEOAS Reference](https://docs.spring.io/spring-hateoas/docs/current/reference/html/).

If the API builds links manually instead of using an assembler, links must preserve search criteria, sort options, and effective page size. Do not build `next` by concatenating a page number string and dropping `q` or repeated sort parameters.

When running behind a reverse proxy, public link addresses must also be configured properly. This belongs to HTTP infrastructure deployment and is not solved by the JSON envelope alone.

## 9. Conventions for Empty and Out-of-Range Pages

### 9.1. No Matching Results

With the `PageJson` contract in this lesson, a valid request that finds no products returns `200 OK` with the body:

~~~json
{
  "content": [],
  "page": {
    "number": 0,
    "size": 20,
    "numberOfElements": 0,
    "totalElements": 0,
    "totalPages": 0
  }
}
~~~

`content` remains an array. Metadata remains present. Clients use the same data path for both populated and empty states.

In a contract with this paginated body, do not arbitrarily switch to `204 No Content` when empty. Doing so forces clients to add an extra branch that loses all metadata.

### 9.2. Partial Last Page

With 5 results and size 2, the last page can be:

~~~json
{
  "content": [
    {
      "id": "p-105",
      "name": "Wireless Keyboard"
    }
  ],
  "page": {
    "number": 2,
    "size": 2,
    "numberOfElements": 1,
    "totalElements": 5,
    "totalPages": 3
  }
}
~~~

Do not set `size=1` just because this page contains one element. If size varies with the number of returned elements, clients no longer have a consistent basis for page calculations.

### 9.3. Page Index Outside Current Range

The API must choose an explicit policy. In this example, an out-of-range page in a valid request returns `200 OK` with empty content, preserving the requested index and matching totals:

~~~json
{
  "content": [],
  "page": {
    "number": 8,
    "size": 2,
    "numberOfElements": 0,
    "totalElements": 5,
    "totalPages": 3
  }
}
~~~

In this case, `number` can be greater than or equal to `totalPages`. Therefore, do not enforce the invariant "number is always less than totalPages" for every response.

This is the example's policy, not a mandatory rule for all APIs. Another API might reject out-of-range requests if its contract specifies doing so. What to avoid is silently jumping to the last page while still reporting the old page number.

The out-of-range policy must also account for data changing between requests. A page that once existed can become empty after records are deleted.

## 10. When Total Count Is Unavailable: Use the Appropriate Contract

`Page` provides the total element count and page count. `Slice` focuses on the current chunk's content and whether a next chunk exists.

If you only have a `Slice`, do not fill `totalElements=0` or `totalPages=0` to pad fields. The number 0 states that there are no results, which is different from "total unknown".

A custom representation for a slice might look like:

~~~json
{
  "content": [
    {
      "id": "p-103",
      "name": "Mechanical Keyboard"
    },
    {
      "id": "p-104",
      "name": "Compact Keyboard"
    }
  ],
  "slice": {
    "number": 1,
    "size": 2,
    "numberOfElements": 2,
    "hasNext": true
  }
}
~~~

This is an illustrative schema for a slice API, not the default JSON of `SliceImpl`. Producing it requires a corresponding DTO and an accurate source for `hasNext`.

In particular, a page containing full `size` elements does not prove there is a next element. The query source must determine that, such as via a fetch-one-extra mechanism when supported by the module.

See [Slice](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Slice.html) to understand the source data contract.

| Client need | Contract to consider |
|---|---|
| Display total and jump to a specific page | Page with a determined total |
| Only a "load more" button | Slice with `hasNext` |
| Iterate by continuation position | Cursor/window depending on store capabilities |
| Export large datasets | Export API or job with its own lifecycle |

A cursor is a different contract from an offset page index. If you change the pagination style, you must evaluate how clients navigate, store state, and resume reading; do not merely rename a field in the response.

### Do Not Fabricate a Total from a Single Page's List

The following pattern is error-prone if `items` is only one page's content:

~~~java
new PageImpl<>(items, pageable, items.size());
~~~

The length of the current page is not the total of the entire result set. A constructor cannot infer unread records.

`PageImpl` also has a total-adaptation mechanism in certain last-page situations. Do not use that mechanism as a workaround for a fabricated total. See the constructor contract in [PageImpl](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/PageImpl.html).

## 11. Stable JSON Does Not Automatically Create Data Snapshots

Suppose the backend performs one operation to read content and another operation to determine the total. If data changes between operations, content and total may reflect different points in time depending on transactions, isolation levels, and store capabilities.

Do not assume that returning `Page` guarantees a consistent snapshot or always runs exactly two queries. Implementations may optimize or require additional work depending on the query type.

A sound design should answer:

- As of when is the total exact, or is it an estimate?
- Do content retrieval and counting share the same filter criteria and access scope?
- Is a consistent snapshot required across multiple page transitions?
- Is it acceptable if a record is deleted right as the user moves between pages?

If the total is an estimate, express that via a separate contract, such as a clearly defined field or metadata type. Do not keep the same name and promise of an "exact total" while silently changing its meaning.

### Deterministic Ordering Is Still Required

With offset pagination, sorting by an attribute with many equal values may not yield a deterministic order. A unique tie-breaker key, such as `name ASC, id ASC`, may be needed.

However, a tie-breaker key does not prevent data from shifting when a new record is inserted before the current offset. That is a limitation to evaluate when choosing between offset, cursor, or snapshot mechanisms.

Choices regarding queries, counts, indexes, and transactions belong to the store module and business requirements. The DTO only represents the results provided by that layer.

## 12. Managing Data Types and HTTP Errors

### 12.1. JSON Types Are Part of the Contract

Several decisions should be explicitly published:

| Concern | Decision in the example |
|---|---|
| Product ID | String |
| Page number | Integer starting from 0 |
| Size and element count | Non-negative integer; positive size |
| Total record count | Integer, represented in Java as `long` |
| Page with no elements | `content: []` |
| Metadata fields | Present with defined semantics |

Java `long` does not mean every JavaScript client can accurately represent that entire value range with `Number`. If totals or IDs can exceed a client's safe integer limit, agree on the range or use a string representation up front in the contract.

In the example, ID is already chosen as a string. For `totalElements`, the system must evaluate the actual value range and client requirements. Changing an already-published field from number to string later is a change that requires compatibility handling.

Do not use the order of properties in a JSON object as part of the contract. The order of elements in `content`, however, is meaningful because it represents sorted results. Rules regarding objects, arrays, and number interoperability are stated in [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html).

### 12.2. Do Not Represent Errors as Successful Empty Pages

If the database fails or the caller lacks permission, do not catch every exception and return:

~~~json
{
  "content": [],
  "page": {
    "number": 0,
    "size": 20,
    "numberOfElements": 0,
    "totalElements": 0,
    "totalPages": 0
  }
}
~~~

Although structurally valid, that JSON conveys the wrong meaning: the client will think the query succeeded and there is no data.

Invalid input, missing permissions, and system errors require appropriate HTTP status codes and error representations. Problem Details can be used to maintain a distinct error contract, for example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "Unsupported sort property"
}
~~~

This is an error design example; default resolvers may normalize certain pagination inputs rather than automatically returning 400. The application must enforce the validation policy published by the API.

The Problem Details structure is defined in [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).

## 13. Describing Schemas for Clients

OpenAPI helps publish field names, types, and required fields. Below is an illustrative `components.schemas` excerpt for the lesson's custom DTO, not a complete OpenAPI document:

~~~yaml
components:
  schemas:
    ProductSummary:
      type: object
      required:
        - id
        - name
      properties:
        id:
          type: string
        name:
          type: string

    PageMetadata:
      type: object
      required:
        - number
        - size
        - numberOfElements
        - totalElements
        - totalPages
      properties:
        number:
          type: integer
          format: int32
          minimum: 0
          description: Zero-based page index.
        size:
          type: integer
          format: int32
          minimum: 1
          description: Effective page size.
        numberOfElements:
          type: integer
          format: int32
          minimum: 0
          description: Number of elements in content in this response.
        totalElements:
          type: integer
          format: int64
          minimum: 0
          description: Total results matching all query criteria.
        totalPages:
          type: integer
          format: int32
          minimum: 0
          description: Equals 0 when there are no matching results.

    ProductPage:
      type: object
      required:
        - content
        - page
      properties:
        content:
          type: array
          items:
            $ref: '#/components/schemas/ProductSummary'
        page:
          $ref: '#/components/schemas/PageMetadata'
~~~

A schema alone cannot express or verify every business invariant through the simple constraints above. Add examples and tests for relationships like `numberOfElements = content.length`.

Also document out-of-range page policies, size limits, allowed sort keys, and numeric value ranges that clients must support. Having `format: int64` alone does not resolve every difference across client languages.

Documentation auto-generated from Java types must be verified against the actual JSON output. For instance, `VIA_DTO` configuration can affect runtime serialization; do not assume every schema generation tool understands that configuration properly.

Schema and response rules are described in [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html).

## 14. Testing the Contract at the HTTP Boundary

Comparing Java records does not prove the JSON is correct. Tests must pass through the message converter and verify the exact fields clients actually receive.

The example below uses `ProductController`, `ProductCatalog`, and the DTOs from earlier sections. The stub catalog only creates fixtures to test representation; it does not fully simulate a repository or data filtering logic.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.web.PageableHandlerMethodArgumentResolver;
import org.springframework.data.web.SortHandlerMethodArgumentResolver;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.aMapWithSize;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;

class ProductPageJsonTest {

    private MockMvc web(ProductCatalog catalog) {
        SortHandlerMethodArgumentResolver sortResolver =
            new SortHandlerMethodArgumentResolver();

        PageableHandlerMethodArgumentResolver pageableResolver =
            new PageableHandlerMethodArgumentResolver(sortResolver);

        return standaloneSetup(new ProductController(catalog))
            .setCustomArgumentResolvers(pageableResolver, sortResolver)
            .build();
    }

    @Test
    void rendersThePublicEnvelope() throws Exception {
        MockMvc mvc = web((query, pageable) ->
            new PageImpl<>(
                List.of(
                    new ProductSummary("p-103", "Mechanical Keyboard"),
                    new ProductSummary("p-104", "Compact Keyboard")
                ),
                pageable,
                5
            )
        );

        mvc.perform(get("/products")
                .param("q", "keyboard")
                .param("page", "1")
                .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$", aMapWithSize(2)))
            .andExpect(jsonPath("$.content").isArray())
            .andExpect(jsonPath("$.content.length()").value(2))
            .andExpect(jsonPath("$.content[0].id").value("p-103"))
            .andExpect(jsonPath("$.page", aMapWithSize(5)))
            .andExpect(jsonPath("$.page.number").value(1))
            .andExpect(jsonPath("$.page.size").value(2))
            .andExpect(jsonPath("$.page.numberOfElements").value(2))
            .andExpect(jsonPath("$.page.totalElements").value(5))
            .andExpect(jsonPath("$.page.totalPages").value(3))
            .andExpect(jsonPath("$.pageable").doesNotExist())
            .andExpect(jsonPath("$.sort").doesNotExist());
    }

    @Test
    void keepsTheEnvelopeWhenEmpty() throws Exception {
        MockMvc mvc = web((query, pageable) ->
            Page.<ProductSummary>empty(pageable)
        );

        mvc.perform(get("/products")
                .param("page", "0")
                .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content").isArray())
            .andExpect(jsonPath("$.content.length()").value(0))
            .andExpect(jsonPath("$.page.number").value(0))
            .andExpect(jsonPath("$.page.size").value(2))
            .andExpect(jsonPath("$.page.numberOfElements").value(0))
            .andExpect(jsonPath("$.page.totalElements").value(0))
            .andExpect(jsonPath("$.page.totalPages").value(0));
    }

    @Test
    void preservesAnOutOfRangePageNumber() throws Exception {
        MockMvc mvc = web((query, pageable) ->
            new PageImpl<ProductSummary>(
                List.of(),
                pageable,
                5
            )
        );

        mvc.perform(get("/products")
                .param("page", "8")
                .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(0))
            .andExpect(jsonPath("$.page.number").value(8))
            .andExpect(jsonPath("$.page.totalElements").value(5))
            .andExpect(jsonPath("$.page.totalPages").value(3));
    }
}
~~~

This example requires JUnit, spring-test, the corresponding JSONPath/Hamcrest libraries, and a JSON converter capable of serializing records. This is practice code for contract verification, not test results already run on your application.

Checking the number of fields in an object helps detect accidentally exposed details. When intentionally adding a public field, update the schema and tests along with the change.

Do not compare JSON strings by property order. Focus on field names, types, values, presence, and ordered elements within arrays.

If using `VIA_DTO` or Spring HATEOAS, add tests with the real application context and converter. A standalone setup for a custom DTO does not verify global serialization configuration.

## 15. Contract Changes and Library Upgrades

A clear representation layer makes Spring Data upgrades less disruptive to clients, though you still need to test what crosses the HTTP boundary.

| Change | What to evaluate |
|---|---|
| Change repository implementation | Are the schema and total count semantics preserved? |
| Change entity/projection | Does the element DTO maintain the contract? |
| Upgrade Spring Data or JSON converter | Do JSON structure and types change? |
| Enable `VIA_DTO` | Do old endpoints returning PageImpl change their envelopes? |
| Switch from Page to Slice | Are clients that need totals still supported? |
| Switch from offset to cursor | How do client navigation and state storage change? |
| Change size limits | Do clients read the effective size? |
| Change page indexing from 0 to 1 | Have requests, responses, and links changed consistently? |

Adding an optional field may be compatible with clients that ignore unknown fields. However, do not assume all clients or SDKs have that capability. Publish a compatibility policy and verify supported clients.

Renaming fields, changing types, or changing semantics usually requires a more explicit transition plan. You can use endpoint versioning, media types, or a parallel support period according to system conventions.

If an older API already exposed direct `PageImpl` JSON, switching to a DTO improves the design but can still be a breaking change for clients reading the old structure. A viable migration path is to define the new schema, check consumers, provide a transition period, and only then deprecate and remove the old format.

Do not treat the disappearance of warning logs as the completion criterion. The criterion is that clients receive the agreed-upon contract and edge cases retain their proper semantics.

## 16. Exercises and Self-Check Questions

Practice with a list endpoint on a supported store module:

1. Document the contract clients need: field names, types, and page numbering convention.
2. Create DTOs for elements and the pagination envelope rather than returning entities directly out of habit.
3. Use `Page.map` to transform content, then wrap the metadata.
4. Create fixtures for a middle page, a partial last page, and an empty result set.
5. Decide on an out-of-range page policy and verify responses match that decision.
6. Compare a custom DTO with `org.springframework.data.web.PagedModel`.
7. Test HTTP responses when changing serialization configuration.
8. Verify content and count queries apply the same filter criteria, tenant, and access permissions.
9. Evaluate whether clients truly need a total count or only continuation capability.
10. Document the schema and compatibility policy before changing an envelope that already has consumers.

Questions you should be able to answer:

- Why does the last page's size differ from the actual number of elements received?
- Why does `content: []` not mean the total is unknown?
- Why does `Page<ProductSummary>` not automatically guarantee a stable JSON envelope?
- When should you use a custom DTO and when is a built-in model sufficient?
- Why can an accurate system-wide count still be wrong for the current caller?
- Why can JSON with a valid schema still contain inconsistent pagination data?
- Which endpoints can a global configuration change affect?

The desired outcome is a contract clients can understand without knowing which `PageImpl`, repository implementation, or store module the backend uses. **The public schema is designed at the web boundary; Commons provides the abstractions; the data layer supplies results and metadata matching the store's capabilities.**

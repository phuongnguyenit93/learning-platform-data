# PagedResourcesAssembler for Page

## 1. From Paginated Query Results to a Navigable Web Representation

In the **Web Result Representation** chapter of the **SPRING_DATA_COMMONS** module, `Page` is the result at the query layer, whereas the HTTP response needs a contract that clients can read and navigate.

A paginated product list typically requires:

- Data for the elements on the current page.
- Page size and current page number.
- Total element count and total page count if the API chooses to provide them.
- Links to the current page itself and navigable pages.
- Links to individual products when the hypermedia contract requires them.

`PagedResourcesAssembler` converts a `Page` into a Spring HATEOAS pagination model. It centralizes metadata and navigation link construction instead of letting every controller assemble URLs manually.

Typical usage flow:

~~~text
HTTP request
    → resolved Pageable and filters
    → service/repository returns Page<T>
    → element assembler creates representation
    → PagedResourcesAssembler builds page model
    → HTTP message converter serializes per media type
~~~

This lesson illustrates Spring MVC and Spring Data Commons 3.5.1 APIs. Actual serialization settings, URLs, and data modules still need to be verified in the target application.

## 2. Identifying the Correct Types and Packages

The name `PagedResourcesAssembler` was retained even though the modern result type is named `PagedModel`. When reading older examples, check both the package and method names.

| Type | Package | Role in this lesson |
| --- | --- | --- |
| Page<T> | org.springframework.data.domain | Content and pagination info from the query path |
| PagedResourcesAssembler<T> | org.springframework.data.web | Converts Page to a linked representation |
| PagedModel<T> | org.springframework.hateoas | Paginated collection model supporting hypermedia |
| EntityModel<T> | org.springframework.hateoas | Wraps one element's data and that element's links |
| RepresentationModelAssembler<T, R> | org.springframework.hateoas.server | Maps an element to representation R |

A common point of confusion is that Spring Data also has **org.springframework.data.web.PagedModel<T>**. That class provides a stable JSON representation for `Page`, introduced in Spring Data Commons 3.3; it is not the hypermedia `PagedModel` returned by `PagedResourcesAssembler`. [Spring Data PagedModel](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/web/PagedModel.html), [Spring HATEOAS PagedModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)

In this lesson, whenever code imports `PagedModel`, always use:

~~~java
import org.springframework.hateoas.PagedModel;
~~~

Do not replace the import with `org.springframework.data.web.PagedModel` just because the IDE suggests the same short name.

## 3. What Does the Assembler Provide?

Simple invocation:

~~~java
PagedModel<EntityModel<ProductView>> model =
        pageAssembler.toModel(page);
~~~

Here `page` has type `Page<ProductView>`, and `pageAssembler` has type `PagedResourcesAssembler<ProductView>`.

Three parts are combined:

1. Page content is converted into representations.
2. Metadata is extracted from `Page`.
3. Pagination links are generated based on page info and appropriate URIs.

The `toModel(page)` overload wraps each element in `EntityModel`, but does not invent detail links for each `ProductView`. If item-level self links are needed, pass an element assembler as well. [PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/web/PagedResourcesAssembler.html)

### 3.1. Do Not Use the Assembler to Replace the Query Layer

The assembler does not choose stores, generate derived queries, apply Query by Example, or enforce data read permissions. Before receiving a `Page`, the service must properly determine:

- Filters and the data scope the caller is permitted to view.
- Page size and supported sort properties.
- Data type to return: entity, projection, or DTO.
- Meaning of `totalElements` for that result set.

A clean representation cannot fix a `Page` containing wrong data or a total from a different scope.

## 4. Preparing Spring Data Web and Hypermedia

The application needs the corresponding components:

- Spring MVC to handle controllers and HTTP representations.
- Spring Data Web to resolve `Pageable` and `PagedResourcesAssembler`.
- Spring HATEOAS along with the intended media type configuration.

In manual configuration, `EnableSpringDataWebSupport` enables Spring Data web components and detects HATEOAS support on the classpath. In Spring Boot, verify that the corresponding auto-configuration is active and avoid overlapping custom resolver registrations. [Spring Data Web and hypermedia support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)

`PagedResourcesAssembler` can be injected directly as a handler parameter. Its resolver binds the assembler to the method's matching `Pageable`, allowing link generation to use the same pagination parameter context. [Assembler argument resolver, 3.5.1](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PagedResourcesAssemblerArgumentResolver.java)

Adding a `produces` annotation for HAL alone does not register all necessary serializers. Message converter and media type configuration must actually support the returned model.

## 5. DTO and Item Assembler Example

Examples use Java 17 or later. The public types below are meant to be separate types within the same package.

### 5.1. Public API DTO

~~~java
package com.example.catalog;

import java.math.BigDecimal;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "product", collectionRelation = "products")
public record ProductView(Long id, String name, BigDecimal price) {
}
~~~

The DTO makes clear which fields the API exposes. The `@Relation` annotation sets the collection relation name used in the HAL example; this name must remain stable once clients depend on it.

The service provides the read contract:

~~~java
package com.example.catalog;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface ProductReadService {

    Page<ProductView> search(String name, Pageable pageable);

    ProductView get(Long id);
}
~~~

Service implementations must query the authorized scope and use the appropriate data module. The example focuses on result representation and therefore does not assume specific entity mappings or backends.

### 5.2. Element Assembler

~~~java
package com.example.catalog;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder
        .linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder
        .methodOn;

@Component
public class ProductModelAssembler
        implements RepresentationModelAssembler<
                ProductView, EntityModel<ProductView>> {

    @Override
    public EntityModel<ProductView> toModel(ProductView product) {
        return EntityModel.of(
                product,
                linkTo(methodOn(ProductController.class)
                        .detail(product.id()))
                        .withSelfRel());
    }
}
~~~

This assembler builds the product's detail link. It does not generate `first`, `prev`, `next`, or `last` for the list; that is the page assembler's responsibility.

Keep this mapping lightweight and intentional. If the mapper accesses a lazy relationship or calls a repository per item, representation building can trigger extra I/O.

## 6. Controller Receiving Page and Returning PagedModel

~~~java
package com.example.catalog;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    private final ProductReadService service;
    private final ProductModelAssembler itemAssembler;

    public ProductController(
            ProductReadService service,
            ProductModelAssembler itemAssembler) {
        this.service = service;
        this.itemAssembler = itemAssembler;
    }

    @GetMapping(
            value = "/products",
            produces = MediaTypes.HAL_JSON_VALUE)
    public PagedModel<EntityModel<ProductView>> list(
            @RequestParam(name = "name", defaultValue = "") String name,
            @PageableDefault(size = 2, sort = "id") Pageable pageable,
            PagedResourcesAssembler<ProductView> pageAssembler) {

        Page<ProductView> page = service.search(name, pageable);
        return pageAssembler.toModel(page, itemAssembler);
    }

    @GetMapping(
            value = "/products/{id}",
            produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<ProductView> detail(
            @PathVariable("id") Long id) {

        return itemAssembler.toModel(service.get(id));
    }
}
~~~

A page size of 2 is used only to keep the example short and easy to inspect. Real applications should choose appropriate defaults, size limits, and override policies.

Component generics must align:

~~~text
Page<ProductView>
    + PagedResourcesAssembler<ProductView>
    + RepresentationModelAssembler<
          ProductView, EntityModel<ProductView>>
    → PagedModel<EntityModel<ProductView>>
~~~

If you want each item to be a custom model extending `RepresentationModel`, change the item assembler's return type accordingly. Do not mechanically wrap another `EntityModel` around a model that already carries links.

## 7. Reading a Concrete HAL Response

Suppose the request is:

~~~http
GET /products?name=book&page=1&size=2&sort=id,asc
Accept: application/hal+json
~~~

The query matches 5 products, and the current page holds 2 products. With zero-based indexing and the example's HAL setup, the response may look like:

~~~json
{
  "_embedded": {
    "products": [
      {
        "id": 103,
        "name": "Java book",
        "price": 120000,
        "_links": {
          "self": {
            "href": "https://api.example.com/products/103"
          }
        }
      },
      {
        "id": 104,
        "name": "Spring book",
        "price": 150000,
        "_links": {
          "self": {
            "href": "https://api.example.com/products/104"
          }
        }
      }
    ]
  },
  "_links": {
    "first": {
      "href": "https://api.example.com/products?name=book&page=0&size=2&sort=id,asc"
    },
    "prev": {
      "href": "https://api.example.com/products?name=book&page=0&size=2&sort=id,asc"
    },
    "self": {
      "href": "https://api.example.com/products?name=book&page=1&size=2&sort=id,asc"
    },
    "next": {
      "href": "https://api.example.com/products?name=book&page=2&size=2&sort=id,asc"
    },
    "last": {
      "href": "https://api.example.com/products?name=book&page=2&size=2&sort=id,asc"
    }
  },
  "page": {
    "size": 2,
    "totalElements": 5,
    "totalPages": 3,
    "number": 1
  }
}
~~~

This is an illustrative representation, not captured output from a live run. Host, query parameter ordering, and percent-encoding details may vary by configuration.

Distinguish clearly:

- `_embedded.products`: content of the current page.
- Root-level `_links`: navigation for the paginated collection.
- `_links.self` inside an item: detail resource for the product.
- `page`: metadata of the paginated result.

HAL uses `_links` and `_embedded` structures to express relationships. Do not assume that merely having a `PagedModel` object produces HAL-structured JSON across all media types. [Spring HATEOAS and HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)

## 8. Metadata and Navigation Links Must Be Consistent

For a `Page` with internal index 1, size 2, and `totalElements` 5:

| Property | Value | Meaning |
| --- | ---: | --- |
| size | 2 | Effective page size used |
| number | 1 | Second page under zero-based numbering |
| totalElements | 5 | Total elements in the result set |
| totalPages | 3 | Number of pages given total and size |

`size` does not always equal the number of items in the response: the last page in this example has only one element.

With the default configuration of assembler 3.5.1:

| Page state | Typical navigation rels |
| --- | --- |
| First page, with next page | self, next, first, last |
| Middle page | self, prev, next, first, last |
| Last page, with previous page | self, prev, first, last |
| Single page, no prev/next | self |
| No data on first page | self |

`first` and `last` are added by default when the page has previous or next navigation. You can request always including them via `setForceFirstAndLastRels(true)`. This setting does not generate additional data or change the `Page` total. [Pagination links mechanism, 3.5.1](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PagedResourcesAssembler.java)

Do not evaluate whether `prev` exists solely by checking whether `content` is empty. A request past the last page may still carry a high page index and a link back, depending on the returned `Page`.

The application must decide on a policy for out-of-range requests. The assembler does not automatically turn an out-of-range `Page` into HTTP 404 or re-run the query for the last page.

## 9. Preserving Filters and Pageable Configuration in Links

The `next` link must continue querying the same dataset:

~~~text
Current:
    name=book, page=1, size=2, sort=id ASC

Next page:
    name=book, page=2, size=2, sort=id ASC
~~~

In flows using the current request URI, the assembler has a basis for preserving non-paging query parameters while adjusting pagination parameters. When passing a base URI or custom link, that URI itself must contain the necessary filters.

Do not verify links merely by checking for the substring `page=2`. Verify path, filters, size, sort, and numbering convention as well.

### 9.1. Custom Parameter Names and 1-Based Indexing

If the resolver uses parameter names `p` and `limit`, generated links must use `p` and `limit`. If requests use 1-based page numbers, links must follow that numbering.

`HateoasPageableHandlerMethodArgumentResolver` uses its resolver configuration to append parameters to URIs. In assembler 3.5.1, `number` metadata is also adjusted when the resolver uses one-indexed parameters. Therefore, do not assume metadata always starts at 0 in every configuration. [URI-generating resolver](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/HateoasPageableHandlerMethodArgumentResolver.java), [Assembler metadata creation](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PagedResourcesAssembler.java)

Do not manually `new` an assembler with a default resolver inside a controller and expect it to know your application's custom resolver settings. Use the assembler provided by web infrastructure or explicitly pass the matching resolver when custom configuration is needed.

### 9.2. Multiple Pageables in One Handler

When a handler has multiple paginators, use matching qualifiers for both `Pageable` and the assembler:

~~~java
public void dashboard(
        @Qualifier("featured") Pageable featured,
        @Qualifier("recent") Pageable recent,
        @Qualifier("featured")
        PagedResourcesAssembler<ProductView> featuredAssembler,
        @Qualifier("recent")
        PagedResourcesAssembler<ProductView> recentAssembler) {

    // Each assembler works with its corresponding Page.
}
~~~

`Qualifier` belongs to `org.springframework.beans.factory.annotation.Qualifier`. Following standard resolver conventions, requests can use `featured_page` and `recent_page` along with related parameters.

Do not pick an assembler solely by the `ProductView` generic: two paginators can share the same content type. Infrastructure needs to know which specific `Pageable` parameter is being represented. [Matching assembler with Pageable via qualifier](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PageableMethodParameterUtils.java)

## 10. Providing an Explicit Self Link

When the public URI must be specified explicitly, there is an overload accepting a link:

~~~java
Link self = Link.of(
        "https://api.example.com/products"
                + "?name=book&page=1&size=2&sort=id,asc")
        .withSelfRel();

PagedModel<EntityModel<ProductView>> model =
        pageAssembler.toModel(page, itemAssembler, self);
~~~

`Link` belongs to `org.springframework.hateoas.Link`. The hardcoded URL here is just to demonstrate the API; when building real URLs, use a URI/link builder and encode inputs properly.

The passed link serves as `self` and as the base for generating navigation links. If you only pass `/products` and omit the `name` filter, the assembler cannot infer `name` from `Page`.

A self-supplied link must also accurately reflect the `page` and `size` actually used. Do not rely on the assembler automatically fixing every detail of the `self` link when the request's page size was capped.

For applications behind a reverse proxy, check public scheme, host, and path in links. Forwarded header configuration must align with trusted proxy infrastructure; links pointing to internal hostnames are useless to external clients. [Forwarded headers in Spring HATEOAS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder.forwarded-headers)

## 11. Empty Pages and Collection Types

When there are no elements, the serializer may lack type info to infer the collection relation from items. If the contract requires an explicit empty relation, use `toEmptyModel`:

~~~java
@GetMapping(
        value = "/products",
        produces = MediaTypes.HAL_JSON_VALUE)
public PagedModel<?> list(
        @RequestParam(name = "name", defaultValue = "") String name,
        @PageableDefault(size = 2, sort = "id") Pageable pageable,
        PagedResourcesAssembler<ProductView> pageAssembler) {

    Page<ProductView> page = service.search(name, pageable);

    if (page.isEmpty()) {
        return pageAssembler.toEmptyModel(page, ProductView.class);
    }

    return pageAssembler.toModel(page, itemAssembler);
}
~~~

This is a variant replacing the earlier `list` method, not a second endpoint with the same mapping.

`toEmptyModel` requires a `Page` with no content and takes the element class to produce an empty embedded collection. With proper relation/HAL configuration, `products` can be represented as an empty array rather than forcing clients to guess the collection type. Test the actual JSON under your application's configuration.

Preserve the original `Page` when handling empty results. Do not arbitrarily replace an out-of-range page with a known total using `Page.empty()` and lose query metadata. [Empty model overloads](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/web/PagedResourcesAssembler.html)

The `PagedModel<?>` return type in this variant reflects that the empty branch uses an internal embedded wrapper. Do not perform unchecked casts just to keep a prettier generic signature.

## 12. Mapping Page and Preserving Metadata

If a repository returns `Page<Product>`, you can map one-to-one to DTOs with `Page.map`:

~~~java
Page<ProductView> views = products.map(product ->
        new ProductView(
                product.getId(),
                product.getName(),
                product.getPrice()));
~~~

Then pass `Page<ProductView>` to `PagedResourcesAssembler<ProductView>`.

Avoid extracting `content`, mapping it to a `List`, and constructing a new `Page` without passing proper paging/total info. That can cause links and metadata to reflect a local list rather than the full query result.

Also avoid:

~~~text
Query a Page of all data
    → remove unauthorized items in memory
    → keep the original total
    → build PagedModel
~~~

This approach can yield underfilled pages, wrong totals, or metadata leaking counts outside the caller's permissions. Authorization rules and filters belong in the appropriate query path; representation mapping should preserve the same result set.

Projections allow fetching only needed data from the store when supported by the module/query. Web-layer DTOs and query-layer projections can work together, though they remain distinct in responsibility.

## 13. The Assembler Does Not Eliminate Page Costs

`Page` carries `totalElements` and `totalPages`, so the query path typically must determine the total result count. That cost depends on the module, query, and optimizations; do not claim every `Page` always runs exactly two queries.

`PagedResourcesAssembler` does not issue a new count query in place of the repository. It consumes `Page` info and invokes the element assembler for each item. However, entity getters or mapping code can still trigger unexpected I/O.

If the API only needs to know whether a next chunk exists without needing a total count, evaluate `Slice` and an appropriate representation mechanism rather than fabricating a total just to use `Page`'s assembler.

Several limitations still require explicit handling:

- Sorting must be valid and have deterministic tie-breaking when primary values match.
- Deep offsets can be expensive depending on the store.
- Data changing between link traversals can shift element positions.
- Count and content queries must share the same filter conditions and permission scope.
- The presence of a link does not replace authorization checks on the target endpoint.

`Page` metadata describes the result of the chosen read path; it does not create an immutable snapshot across requests.

## 14. Testing the Assembler Without a Database

You can test model structure and links with a manually constructed `PageImpl`. JUnit 5 example:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.HateoasPageableHandlerMethodArgumentResolver;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.web.util.UriComponentsBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ProductPageAssemblerTest {

    @Test
    void middlePageKeepsFilterAndBuildsNextLink() {
        var resolver =
                new HateoasPageableHandlerMethodArgumentResolver();

        var base = UriComponentsBuilder.fromUriString(
                "https://api.example.com/products?name=book").build();

        var assembler =
                new PagedResourcesAssembler<ProductView>(resolver, base);

        Page<ProductView> page = new PageImpl<>(
                List.of(
                        new ProductView(
                                103L, "Java book", new BigDecimal("120000")),
                        new ProductView(
                                104L, "Spring book", new BigDecimal("150000"))),
                PageRequest.of(1, 2, Sort.by("id")),
                5);

        var model = assembler.toModel(page);

        assertEquals(2, model.getContent().size());
        assertEquals(1L, model.getMetadata().getNumber());
        assertEquals(5L, model.getMetadata().getTotalElements());
        assertEquals(3L, model.getMetadata().getTotalPages());

        String href = model.getRequiredLink(IanaLinkRelations.NEXT)
                .getHref();

        var next = UriComponentsBuilder.fromUriString(href).build();

        assertEquals("/products", next.getPath());
        assertEquals("book", next.getQueryParams().getFirst("name"));
        assertEquals("2", next.getQueryParams().getFirst("page"));
        assertEquals("2", next.getQueryParams().getFirst("size"));
        assertEquals("id,asc",
                next.getQueryParams().getFirst("sort"));

        assertTrue(model.hasLink(IanaLinkRelations.PREV));

        // toModel(page) does not automatically generate self links for each ProductView.
        var firstItem = model.getContent().iterator().next();
        assertFalse(firstItem.hasLink(IanaLinkRelations.SELF));
    }
}
~~~

The test uses an explicit base URI and therefore needs no active current request. In a real project, place the test in the appropriate package or import `ProductView`.

Code snippets illustrate test design, not confirmation of passing execution in a specific environment.

The model test above does not prove HAL JSON is correct. Add HTTP tests with real configuration:

| Test group | What to verify |
| --- | --- |
| First/middle/last page | Rels present or absent matching page state |
| Single page | No invalid next/prev links appear |
| Empty | Collection relation and metadata match contract |
| Filters | Following `next` keeps the same filters |
| Multi-order sort | Links do not drop sort order or direction |
| One-indexed | Links and metadata match configuration |
| Multiple Pageables | Query parameters carry the right qualifiers |
| HAL negotiation | `Content-Type` and `_embedded`/`_links` structure are correct |
| Proxy/public URL | Scheme, host, and context path work externally |
| DTO and permissions | No out-of-scope fields or totals leak |

Parse URIs to compare query parameters; parameter order and encoding details are not business criteria. In HTTP tests, you can follow the `next` link from the response and issue the next request to verify navigation works end-to-end.

## 15. Common Errors

| Symptom | Cause to examine |
| --- | --- |
| Imported `PagedModel` yet generics mismatch | Picked Spring Data's class instead of Spring HATEOAS's |
| Pagination links exist yet items lack `self` | Used only the `toModel(page)` overload |
| `next` link loses filters | Base URI or self-supplied link omitted filters |
| Metadata is right yet URL page numbers are off | Link-building resolver has different config from request-reading resolver |
| Request has multiple Pageables yet links use wrong prefix | Missing or mismatched qualifier on the assembler |
| JSON differs from expected HAL structure | Media type, message converter, or relation provider mismatch |
| Empty array lacks expected relation | Missing type info or empty representation not tested |
| Total changed after mapping | Built a new `Page` from content and lost metadata |
| Response building triggers extra queries | Mapper or getters load additional data |
| Link exists yet target endpoint denies access | Links are navigation hints; permissions are still enforced on access |

## 16. Self-Check

1. What input does `PagedResourcesAssembler` take, and what type does `toModel(page)` return?
2. Why does `toModel(page)` not guarantee each item has a `self` link?
3. How do the responsibilities of the two `PagedModel` classes in different packages differ?
4. If a response has 2 items while `size` equals 5, is that necessarily a bug?
5. Why must the `next` link preserve filters and sorting?
6. When two `Pageable` parameters share the same content type, what problem do qualifiers solve?
7. When is `toEmptyModel` needed, and why should the original `Page` be preserved?
8. How does testing the model differ from testing HAL serialization?
9. Does the assembler automatically enforce access limits, eliminate count queries, or guarantee snapshots across pages?

A reliable paginated response requires content, metadata, and links to describe the same result set. `PagedResourcesAssembler` helps represent `Page` in this way when combined with properly scoped queries, appropriate DTOs, consistent resolver settings, and tested media types.

# Query parameters

Query parameters are the data following the `?` mark in a URI. In a REST API, they typically describe how a client wants to filter, search, sort, or paginate a collection. When creating hypermedia links with Spring HATEOAS, query parameters allow the server to publish a URI with enough context for the client to continue accessing the exact result set.

For example, a store has a product search endpoint:

```text
GET /api/products/search?q=keyboard&status=ACTIVE&page=0&size=20
```

The values `q`, `status`, `page`, and `size` are not separate resources. They describe how to query the product collection. If the response includes a `self` link with the same parameters, the client can reload the exact current result set. If the response includes a `next` link, the server can keep the filter and sort criteria intact while updating `page` so the client moves to the next page.

## Query parameters in the REST contract

A URI typically consists of these parts:

```text
https://shop.example/api/products/search?q=keyboard&status=ACTIVE&page=0
\___________/ \____________________/ \________________________________/
   origin             path                         query
```

The path generally identifies the resource or endpoint; the query describes how to select a representation or collection from that endpoint. Common query parameters include:

| Purpose | Example | Meaning |
| --- | --- | --- |
| Search | `q=keyboard` | Keyword for searching products. |
| Filter | `status=ACTIVE` | Only retrieve active products. |
| Sort | `sort=price,asc` | Sort by ascending price. |
| Pagination | `page=1&size=20` | Retrieve the second page, up to 20 items. |
| Field selection | `fields=id,name,price` | Request a subset of fields if the API supports projections. |

Query parameters are part of the URI and typically affect GET results, cache keys, and links clients can share. Define their names, types, default values, and combination rules as an explicit contract. For instance, whether `page` is 0- or 1-based, the maximum allowed `size`, which field names `sort` accepts, and whether multi-value filters are passed by repeating keys or comma separation must all be agreed upon.

## Creating links from controller methods

`WebMvcLinkBuilder` can read controller mappings and parameters annotated with Spring MVC annotations. When a method has `@RequestParam`, values passed through `methodOn(...)` are placed into the link's query string.

Suppose the controller declares a search endpoint:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/products")
class ProductController {

    private final ProductService service;
    private final ProductModelAssembler assembler;

    ProductController(ProductService service, ProductModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/search", produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<ProductModel> search(
            @RequestParam("q") String query,
            @RequestParam("status") ProductStatus status,
            @RequestParam(name = "page", defaultValue = "0") int page,
            @RequestParam(name = "size", defaultValue = "20") int size) {
        List<ProductModel> products = service.search(query, status, page, size)
                .stream()
                .map(assembler::toModel)
                .toList();

        Link self = linkTo(methodOn(ProductController.class)
                .search(query, status, page, size))
                .withSelfRel();

        return CollectionModel.of(products, self);
    }
}
```

In this example, the parameters are explicitly declared with `@RequestParam`. Spring MVC reads them from the query string when receiving a request. When creating a link to this method, Spring HATEOAS uses the same mapping and parameters to build the URI.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;

String query = "keyboard";
ProductStatus status = ProductStatus.ACTIVE;
int page = 0;
int size = 20;

Link searchLink = linkTo(methodOn(ProductController.class)
        .search(query, status, page, size))
        .withRel("search");
```

The link is generated from the `ProductController.search(...)` mapping while including the query values. Clients can follow the `search` relation to open the exact result set advertised by the server. This avoids manual string concatenation like `"/api/products/search?q=" + query`, which breaks easily when routes change or values require URL encoding.

For a link pointing back to the current query itself, use `withSelfRel()`:

```java
Link self = linkTo(methodOn(ProductController.class)
        .search(query, status, page, size))
        .withSelfRel();
```

`self` represents the collection representation currently being returned with its active filters and page. `search` can represent a relation pointing to the search endpoint. Choose the relation based on the link's meaning in the API contract; query parameters do not dictate the relation.

## Attaching self and next links to a collection

A fuller example uses paginated results from a service to create self and next links. Suppose the service returns a `ProductPage` object with `content`, `page`, `size`, and `hasNext()`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;

CollectionModel<ProductModel> toCollectionModel(
        ProductPage result,
        String query,
        ProductStatus status,
        int page,
        int size) {

    List<ProductModel> products = result.content().stream()
            .map(assembler::toModel)
            .toList();

    Link self = linkTo(methodOn(ProductController.class)
            .search(query, status, page, size))
            .withSelfRel();

    CollectionModel<ProductModel> model = CollectionModel.of(products, self);

    if (result.hasNext()) {
        Link next = linkTo(methodOn(ProductController.class)
                .search(query, status, page + 1, size))
                .withRel("next");
        model.add(next);
    }

    return model;
}
```

This snippet illustrates assembler logic; `ProductPage` is an application-defined result type. When generating the `next` link, the `query` and `status` filters, along with `size`, are preserved; only `page` is incremented. Clients do not have to construct the next page URI themselves or guess which parameters must be retained.

If using Spring Data, you can accept `Page<Product>` and `Pageable` instead of `ProductPage`. Spring HATEOAS also provides `PagedResourcesAssembler` to convert a `Page` into a `PagedModel` and generate page navigation links. Whichever approach you use, the principle remains keeping active query filters and sort order intact when generating links to new pages.

## Optional parameters and default values

Many endpoints have optional parameters. For instance, `category` might be omitted; `page` and `size` have default values. The controller should express the contract clearly:

```java
@GetMapping("/search")
CollectionModel<ProductModel> search(
        @RequestParam(name = "q", required = false) String query,
        @RequestParam(name = "category", required = false) String category,
        @RequestParam(name = "page", defaultValue = "0") int page,
        @RequestParam(name = "size", defaultValue = "20") int size) {
    // Search using normalized parameters.
}
```

When creating links from a method, use values that genuinely belong to the response context. Absent parameters should not turn into the string `"null"` or a meaningless empty filter. Rules for handling missing parameters must stay consistent across the controller and service: omit the filter, apply defaults, or return a validation error if required.

If you want to publish a search link where clients fill in parameters later, use a URI template. For example:

```java
import org.springframework.hateoas.Link;

Link searchTemplate = Link.of(
        "/api/products/search{?q,category,page,size}",
        "search");
```

The `{?q,category,page,size}` expression is query expansion according to URI Templates. When serialized as HAL, the link can be marked `templated: true`, signaling to the client that the URI still has variables to fill in. This differs from a link with concrete values: concrete links are used when the server already knows the query; templates are used when the client needs to supply values.

Avoid constructing templates via ad-hoc string concatenation when there are multiple variables or complex encoding rules. Use standard URI Template syntax and test the actual URI templates published in responses.

## Encoding query parameters

Query values may contain spaces, `&`, `+`, Vietnamese diacritics, or URI reserved characters. These characters must be properly encoded so they are not misinterpreted as delimiters or URI syntax.

For example, the keyword:

```text
mechanical keyboard & mouse
```

must be URL-encoded before being placed into the query string. Using the Spring HATEOAS link builder lets Spring handle URI expansion through its URI components mechanism. When using `UriComponentsBuilder` directly, call `encode()` before building the URI:

```java
import java.net.URI;

import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder.fromPath("/api/products/search")
        .queryParam("q", "mechanical keyboard & mouse")
        .queryParam("page", 0)
        .build()
        .encode()
        .toUri();
```

This example is useful when a URI is built from a known base path. Inside controller code, prefer building links from mappings via `linkTo(methodOn(...))` so routes are not duplicated in multiple places.

Do not double-encode values. If a value already contains `%20` from prior encoding and the builder encodes it again, `%` can turn into `%25` and the client receives corrupted data. Also avoid manually joining query strings with `&`; use builders or link APIs to encode and separate parameters.

## Multi-value query parameters

A filter can accept multiple values, such as multiple tags or statuses. The API must clearly define the representation:

```text
?tag=sale&tag=new
```

or:

```text
?tag=sale,new
```

These two forms are not always equivalent. Spring MVC can bind repeated keys into a `List<String>` or an array. If an API chooses comma separation, it must specify how to escape values that themselves contain commas. When generating links, ensure the serialization format matches how the controller binds and how clients read them.

Do not leave clients guessing how to pass multiple values. Document whether repeated or delimited form is used in the contract and test with at least two values.

## Preserving filters and sorting during navigation

When the server generates `next`, `prev`, or `first` links, parameters affecting the results must be preserved. For example, for the query:

```text
/api/products/search?q=keyboard&status=ACTIVE&sort=price,asc&page=0&size=20
```

The `next` link should retain `q`, `status`, `sort`, and `size` and only change `page=1`. If `sort` or filters are dropped, the client may receive a different result set when navigating forward.

Normalize parameters before building links. For example, if the API accepts multiple aliases for sort order, the server can normalize to a canonical representation in the response. Preserving query semantics matters more than copying every raw client input string verbatim.

## Security and query design

Query strings can appear in browser history, access logs, proxy logs, analytics, and the `Referer` header depending on browser policy. Never put passwords, access tokens, session secrets, or sensitive data into query parameters. Use proper authentication mechanisms such as Authorization headers or secure cookies.

Query parameters are suitable for describing how to read resources: filtering, searching, sorting, paging, and projections. Never use query parameters to trigger state changes such as deletion, payment, or data updates. Mutating operations should use appropriate HTTP methods and request bodies, protected by authentication, authorization, and business validation.

Enforce bounds on `size`, keyword length, number of filters, and allowed sort values. Never accept arbitrary column names and concatenate them directly into SQL. Map allowed sort fields to predefined properties in the application.

## Testing query parameters in links

MockMvc can verify that links in HAL contain query parameters matching the current request. Example:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ProductSearchLinkTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void selfLinkPreservesSearchParameters() throws Exception {
        mockMvc.perform(get("/api/products/search")
                        .param("q", "keyboard")
                        .param("status", "ACTIVE")
                        .param("page", "0")
                        .param("size", "20")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("q=keyboard")))
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("status=ACTIVE")))
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("page=0")))
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("size=20")));
    }
}
```

The test assumes the endpoint returns a HAL collection with a self link built from the request values. If the API normalizes values before creating links, assert the normalized URI published by the server. For keywords with spaces or special characters, parse the URI and assert decoded query values rather than locking tests to one specific encoding style.

Additional cases worth testing:

- Omitted optional parameters do not produce bogus filters such as `category=null`.
- Values with spaces, `&`, `+`, or Unicode characters are encoded and decoded properly.
- Multiple values are represented according to the API convention.
- The `next` link preserves filters and sorting, changing only the page number.
- Out-of-bounds `size` values are clamped or rejected according to the contract.
- URI templates advertise the exact variable names and are marked `templated`.

## Common Mistakes

| Issue | Consequence | Fix |
| --- | --- | --- |
| Manually concatenating query strings | Broken encoding, missing separators, or bugs when values have special characters. | Use `linkTo(methodOn(...))` or `UriComponentsBuilder`. |
| Dropping filters when creating next-page links | Subsequent pages no longer reflect the same query. | Preserve filter, sort, and size when creating `next`/`prev`. |
| Passing `null` as a string | Clients receive invalid filters such as `status=null`. | Normalize and omit absent parameters. |
| Inconsistent multi-value handling | Client and server interpret queries differently. | Choose repeated or delimited format and test it. |
| Double encoding | Server receives values different from the input. | Encode only once at the URI-building boundary. |
| Putting tokens in query strings | Credentials may leak into logs or browser history. | Use appropriate headers/authentication mechanisms. |

## Design Principles

- Use query parameters for filtering, searching, sorting, paging, and resource read options.
- Declare `@RequestParam` explicitly so mappings and link builders understand parameter names properly.
- Create links with `linkTo(methodOn(...))` so queries are built from controller methods.
- Use URI templates when clients need to supply query values later.
- Encode values exactly once and test both simple inputs and special characters.
- Preserve filters/sorting when generating page navigation links.
- Never place secrets or state-mutating operations in query strings.

When query parameters are modeled clearly in controllers and links, HATEOAS responses can guide clients to the exact result set without forcing clients to manually assemble URIs. The server controls how queries are advertised, while clients rely on links and relations to continue navigating.

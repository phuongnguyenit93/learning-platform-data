# Search Relation

In a hypermedia API, clients need to discover how to search for resources through links advertised by the server. Spring HATEOAS supports the standard IANA `search` relation via the `IanaLinkRelations.SEARCH` constant. A link carrying this relation points to a resource that can be used to search within the context of the current link and its related resources.

For example, a product collection representation can contain a `search` link pointing to `/products/search`. That link can be a URI template with variables such as `q` and `category` so clients can supply keywords and filters. Clients look up the link by its standard relation rather than knowing the path or controller name in advance.

You must distinguish the relation from the search mechanism itself. The `search` relation describes the meaning of the link; by itself, it does not dictate the HTTP method, query parameter names, search expression syntax, result format, or ranking algorithm. Those details must be described using URI templates, affordances, media types, or an appropriate API contract.

This lesson focuses on the meaning of the `search` relation, how to build links in Spring HATEOAS, how to advertise query templates, how clients discover and expand links, the difference between a search endpoint and an OpenSearch Description Document, and how to test the hypermedia contract.

After this lesson, you will be able to:

- Explain the meaning of the `search` relation in the IANA Link Relation Registry.
- Use `IanaLinkRelations.SEARCH` to create standard search links.
- Distinguish the `search` relation from URIs, query parameters, and search results.
- Advertise a search link as a URI template.
- Build search links from controller mappings using `WebMvcLinkBuilder`.
- Enable clients to find and expand search links using `RepresentationModel` and `Link.expand(...)`.
- Distinguish a link to a search endpoint from a link to an OpenSearch Description Document.
- Test relations, targets, template variables, and serialized responses.
- Design a clear, secure, and evolvable search contract.

## 1. What is the search relation?

A link relation describes the semantic relationship between the current resource (context) and the target resource (target). A relation is not the name of an endpoint or a Java method.

The `search` relation is registered in the IANA Link Relation Registry with the meaning: a link to a resource that can be used to search within the context of the link and its related resources.

Example of a product collection:

~~~json
{
  "_links": {
    "self": {
      "href": "/products"
    },
    "search": {
      "href": "/products/search{?q,category}",
      "templated": true
    }
  }
}
~~~

In this example:

- `self` identifies the product collection currently being represented.
- `search` points to the search capability within the context of that collection.
- `q` is the query variable for the keyword.
- `category` is an optional query variable to narrow by category.
- `templated: true` indicates that `href` contains URI template variables.

The client can locate the link by the `search` relation, inspect its variable list, and expand the link with search values. It does not need to construct the `/products/search` path from an application-specific convention.

### 1.1. Relation is semantics, href is target

A link has two core components:

| Component | Answers the question | Example |
|---|---|---|
| Relation | What does this link mean? | `search` |
| Href | Where does the client go? | `/products/search{?q,category}` |

If only `href` is present without a relation, the client must rely on private conventions to guess the URI's purpose. If only a relation is present without an `href`, the client has no address to access the target resource.

Spring HATEOAS represents both parts using `Link` and `LinkRelation`.

### 1.2. The search relation is not the search result

A `search` link typically points to an endpoint or a resource describing how to search. It does not contain the result list itself.

For example:

- `/products` is the collection resource.
- `/products/search{?q}` is the search capability for the collection.
- `/products/search?q=spring` is a concrete query.
- The response from that query is the search result, which can be represented using `CollectionModel` or `PagedModel`.

This distinction helps clients know when to follow a link to initiate a search and when they are reading the results of an already executed query.

## 2. IanaLinkRelations.SEARCH in Spring HATEOAS

Spring HATEOAS provides the `IanaLinkRelations` class for using standard link relations registered with IANA. The `search` relation is accessed via:

~~~java
IanaLinkRelations.SEARCH
IanaLinkRelations.SEARCH_VALUE
~~~

`SEARCH` is a `LinkRelation`; `SEARCH_VALUE` is the corresponding string value.

Example:

~~~java
Link search = Link.of(
    "/products/search",
    IanaLinkRelations.SEARCH
);
~~~

Or attach the relation after creating the link:

~~~java
Link search = Link.of("/products/search")
    .withRel(IanaLinkRelations.SEARCH);
~~~

Both approaches produce a link with the `search` relation.

Imports:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
~~~

### 2.1. Why use IANA constants?

You could write directly:

~~~java
Link search = Link.of("/products/search", "search");
~~~

However, `IanaLinkRelations.SEARCH` offers several benefits:

- Clearly signals that this is a standard IANA relation.
- Prevents typos when writing string literals.
- Makes it easy to share the relation across server, client, and tests.
- Helps distinguish standard relations from custom application relations.

If the application needs a custom relationship not in the IANA registry, you can use `LinkRelation.of("...")`. For general search semantics, prefer the standard `search` relation.

### 2.2. Looking up a link by relation

Spring HATEOAS representation models store links in `RepresentationModel`. Clients can look up a link:

~~~java
Link search = model.getRequiredLink(IanaLinkRelations.SEARCH);
~~~

If the link might not exist:

~~~java
Optional<Link> search = model.getLink(IanaLinkRelations.SEARCH);

search.ifPresent(link -> {
    // Handle the advertised search capability.
});
~~~

You can check for presence first:

~~~java
if (model.hasLink(IanaLinkRelations.SEARCH)) {
    Link search = model.getRequiredLink(IanaLinkRelations.SEARCH);
}
~~~

Commonly used APIs:

| API | Meaning |
|---|---|
| `getLink(IanaLinkRelations.SEARCH)` | Returns `Optional<Link>` |
| `getRequiredLink(IanaLinkRelations.SEARCH)` | Returns the link or throws an error if missing |
| `hasLink(IanaLinkRelations.SEARCH)` | Checks whether the representation has a search link |
| `Link.hasRel(IanaLinkRelations.SEARCH)` | Checks the relation of a link |

Clients should handle the case where the link is absent. Search may be unavailable in a given context, resource state, or for a particular user.

## 3. Creating a search link pointing to an endpoint

Suppose the API has a product collection and a search endpoint:

~~~java
@RestController
@RequestMapping("/products")
class ProductController {

    @GetMapping
    CollectionModel<EntityModel<ProductRepresentation>> all() {
        // Return the product collection.
        // ...
    }

    @GetMapping("/search")
    CollectionModel<EntityModel<ProductRepresentation>> search(
            @RequestParam("q") String query,
            @RequestParam(required = false) String category) {
        // Search by keyword and category.
        // ...
    }
}
~~~

You can create a link pointing to the search endpoint:

~~~java
Link search = linkTo(
    methodOn(ProductController.class).search(null, null)
).withRel(IanaLinkRelations.SEARCH);
~~~

The link has the `search` relation and an `href` pointing to the mapping of the `search` method.

Static imports:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

`methodOn(...)` creates a proxy for the link builder to inspect the mapping. Regular parameters of a method invocation do not automatically become query template variables; an important exception is values used as `@PathVariable`. Therefore, if you want to advertise query parameters for clients to fill in, add URI template variables explicitly.

### 3.1. Creating a search link with query variables

Use `UriTemplate` and `TemplateVariable.requestParameter(...)` to advertise search variables:

~~~java
URI searchUri = linkTo(
    methodOn(ProductController.class).search(null, null)
).toUri();

UriTemplate searchTemplate = UriTemplate.of(searchUri.toString())
    .with(TemplateVariable.requestParameter("q"))
    .with(TemplateVariable.requestParameter("category"));

Link search = Link.of(
    searchTemplate,
    IanaLinkRelations.SEARCH
).withTitle("Search products");
~~~

The `href` looks like:

~~~text
/products/search{?q,category}
~~~

Imports:

~~~java
import java.net.URI;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

`linkTo(methodOn(...))` resolves the URI from the actual controller mapping. Then `UriTemplate` appends the query variables the client is allowed to provide.

### 3.2. Adding a search link to a collection representation

You can attach the search link to a `CollectionModel`:

~~~java
CollectionModel<EntityModel<ProductRepresentation>> model =
    CollectionModel.of(products)
        .add(
            Link.of(
                UriTemplate.of("/products/search")
                    .with(TemplateVariable.requestParameter("q"))
                    .with(TemplateVariable.requestParameter("category")),
                IanaLinkRelations.SEARCH
            ).withTitle("Search products")
        );
~~~

In a real application, derive the base URI from the controller mapping rather than repeating path strings. The example above highlights the link structure and relation.

When serialized as HAL, the representation can look like:

~~~json
{
  "_links": {
    "self": {
      "href": "/products"
    },
    "search": {
      "href": "/products/search{?q,category}",
      "templated": true,
      "title": "Search products"
    }
  },
  "_embedded": {
    "product": []
  }
}
~~~

The `search` relation name appears under `_links`. This is the entry point clients can discover to start searching.

## 4. URI templates describe how to supply search criteria

The `search` relation only advertises the link's semantics. The URI template provides variable names for the client to substitute into `href`.

Example:

~~~text
/products/search{?q,category,available}
~~~

Variables:

| Variable | Meaning in the example API |
|---|---|
| `q` | Search keyword |
| `category` | Category to filter by |
| `available` | Return only in-stock products |

When the client supplies:

~~~java
Map<String, Object> parameters = Map.of(
    "q", "spring",
    "category", "books",
    "available", true
);

Link expanded = search.expand(parameters);
~~~

The expanded `href` looks like:

~~~text
/products/search?q=spring&category=books&available=true
~~~

Import:

~~~java
import java.util.Map;
~~~

`Link.expand(Map)` creates a new link with the values substituted into the template. Unsupplied optional query variables do not appear in the expanded URI.

### 4.1. Searching with only a keyword

The client can pass only `q`:

~~~java
Link expanded = search.expand(Map.of("q", "spring"));
~~~

The `href` looks like:

~~~text
/products/search?q=spring
~~~

Omitted filters are ignored. The API must clearly specify how it handles requests with only a keyword, only filters, or no criteria at all.

### 4.2. Encoding search values

Do not concatenate query strings manually:

~~~java
String href = "/products/search?q=" + query;
~~~

Keywords can contain spaces, accented characters, `&`, `+`, or characters requiring percent-encoding. Use URI template expansion so values are processed according to URI rules.

For example, the keyword `spring & hateoas` must not let `&` turn into a delimiter for a new query parameter. Test both Unicode data and special characters allowed by the API.

### 4.3. URI templates do not describe the entire search contract

A template tells you variable names and how they fit into the URI. It does not necessarily describe each variable's data type, valid values, how conditions combine, keyword tokenization rules, result ranking, response structure, and pagination.

If clients need that information, provide affordance metadata, API documentation, profiles, or an appropriate search description document.

## 5. Advertising a search link from a controller

A controller can build a collection model and add a search link:

~~~java
@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductService service;
    private final ProductModelAssembler assembler;

    ProductController(
            ProductService service,
            ProductModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<ProductRepresentation>> all() {

        var products = service.findAll().stream()
            .map(assembler::toModel)
            .toList();

        Link self = linkTo(methodOn(ProductController.class).all())
            .withSelfRel();

        URI searchUri = linkTo(
            methodOn(ProductController.class).search(null, null)
        ).toUri();

        Link search = Link.of(
            UriTemplate.of(searchUri.toString())
                .with(TemplateVariable.requestParameter("q"))
                .with(TemplateVariable.requestParameter("category")),
            IanaLinkRelations.SEARCH
        ).withTitle("Search products");

        return CollectionModel.of(products, self, search);
    }

    @GetMapping("/search")
    CollectionModel<EntityModel<ProductRepresentation>> search(
            @RequestParam("q") String query,
            @RequestParam(required = false) String category) {

        var products = service.search(query, category).stream()
            .map(assembler::toModel)
            .toList();

        return CollectionModel.of(products);
    }
}
~~~

Imports for the controller (excluding application service and model types):

~~~java
import java.net.URI;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

This code illustrates the responsibilities:

1. `all()` returns the collection resource.
2. The `self` link identifies the current collection.
3. The search endpoint URI is derived from the `search(...)` mapping.
4. `UriTemplate` advertises the `q` and `category` query variables.
5. `IanaLinkRelations.SEARCH` attaches standard semantics to the link.
6. Clients can find the link via the `search` relation and expand it.

The `ProductService`, `ProductModelAssembler`, and `ProductRepresentation` types belong to the application. The example focuses on constructing and advertising the search relation.

### 5.1. Separating the search endpoint from the collection endpoint

In an API, the collection endpoint can return a default list or current resources, while the search endpoint executes criteria-based queries.

You can structure it as:

| Endpoint | Responsibility |
|---|---|
| `GET /products` | Read the default collection |
| `GET /products/search?q=...` | Search products by keyword |
| `GET /products/{id}` | Read a single product |

A separate `/search` path is not mandatory. An API can use the same collection URI with query parameters, such as `GET /products?q=spring`. The `search` relation simply needs to point to the URI matching the API design.

What matters is that the target and query template match the actual endpoint.

### 5.2. Searching based on resource state

A search link can be advertised depending on context or user permissions. For instance, a public product collection may expose a general search link, whereas an admin collection may expose additional internal filters.

The server can decide which links to include in a representation based on resource state and the current user's permissions. However, omitting a link does not replace permission checks on the search endpoint. The server must still authorize every request.

## 6. The search relation and OpenSearch Description Documents

A common use of the `search` relation is pointing to an OpenSearch Description Document (OSDD). This document describes a search engine, URL templates, result formats, and search service metadata.

When the target is an OSDD, the link typically has the following attributes:

- `rel="search"`.
- `type="application/opensearchdescription+xml"`.
- `title` describing the search engine.
- `href` pointing to the XML document describing search.

In Spring HATEOAS:

~~~java
Link openSearchDescription = Link.of(
    "/opensearch.xml",
    IanaLinkRelations.SEARCH
).withType("application/opensearchdescription+xml")
 .withTitle("Product search");
~~~

`withType(...)` sets the media type hint for the target resource. Here that value describes the XML document the client will fetch from `/opensearch.xml`; it is not the `Content-Type` of the current collection representation.

This link still uses the `search` relation, but its target is a document describing the search engine rather than an endpoint directly returning results.

### 6.1. OSDD and search endpoint are two different resources

| Component | Role |
|---|---|
| Search relation link to endpoint | Gives the client the address to perform searches |
| Search relation link to OSDD | Gives the client the address to download the search service description |
| OSDD | Describes search URL templates and result formats |
| Search endpoint | Accepts search criteria and returns results |

Not every search link has to point to an OSDD. A hypermedia API can advertise the search endpoint's URI template directly. Use an OSDD when compatibility with OpenSearch-aware clients and tools is desired.

### 6.2. Discovery example in HTML

OpenSearch commonly uses a `<link>` element in the HTML `<head>` to advertise an OSDD:

~~~html
<link
    rel="search"
    type="application/opensearchdescription+xml"
    title="Product search"
    href="/opensearch.xml" />
~~~

This is the HTML discovery approach. In Spring HATEOAS representations, the same relation semantics can be expressed inside HAL's `_links`.

## 7. How does the search relation differ from other relations?

Several relations can appear near `search` in an API while carrying different meanings.

| Relation | Meaning |
|---|---|
| `search` | Target resource can be used to search within the current context and related resources |
| `self` | Identifies the current resource |
| `collection` | Points to the collection resource containing the current resource |
| `item` | Points to a member of a collection |
| `next` | Points to the next resource in a series |
| `related` | Points to a related resource |
| `create-form` | Points to a resource providing a creation form |
| `edit-form` | Points to a resource providing an editing form |

The `search` relation is not a pagination relation. A search link can return a paginated collection, while the `next` link describes the next page in the result series.

Nor is the `search` relation synonymous with a POST affordance. If an API needs to describe a POST operation with a complex request body, use an affordance to advertise the HTTP method and input metadata; the `search` relation can still identify the semantic purpose of the search resource if that fits the contract.

## 8. Client discovery and usage of the search relation

Clients should not hardcode the `/products/search` path. Instead, the client reads the representation and finds the link by relation.

Example:

~~~java
CollectionModel<EntityModel<ProductRepresentation>> model = // deserialized response

Link search = model.getRequiredLink(IanaLinkRelations.SEARCH);

Map<String, Object> parameters = Map.of(
    "q", "spring",
    "category", "books"
);

Link requestLink = search.expand(parameters);
URI searchUri = requestLink.toUri();
~~~

Imports:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
~~~

In a real client, the next step is sending an HTTP GET request to the expanded URI using an appropriate HTTP client. Spring HATEOAS provides client utilities such as `Traverson` and `LinkDiscoverer` for working with hypermedia representations.

### 8.1. Handling the absence of the search relation

Not every representation needs a search link. For example:

- The resource does not support related searches.
- The current user lacks permission to search.
- A business state does not yet permit the operation.
- The search service is temporarily unavailable and the server omits the link.

Clients should use `getLink(...)` to handle a missing link:

~~~java
model.getLink(IanaLinkRelations.SEARCH)
    .ifPresent(search -> {
        // Show search functionality if the link is present.
    });
~~~

Do not assume the link always exists or fabricate a fallback URL when the link is absent.

### 8.2. Clients do not need to know the controller

A hypermedia client only needs to understand:

- What the `search` relation means.
- Whether the link is a URI template.
- Which variables can be expanded.
- The media types and response formats advertised by the API.

The client does not need to know controller class names, internal routes, or how the server organizes services. This is a major benefit of using standard relations and dynamic links.

## 9. Testing the search relation

Tests should verify the standard relation, URI template, and advertised search variables.

### 9.1. Unit test for the relation and template

~~~java
@Test
void createsSearchLinkWithQueryVariables() {

    Link search = Link.of(
        UriTemplate.of("/products/search")
            .with(TemplateVariable.requestParameter("q"))
            .with(TemplateVariable.requestParameter("category")),
        IanaLinkRelations.SEARCH
    );

    assertThat(search.getRel().isSameAs(IanaLinkRelations.SEARCH))
        .isTrue();

    assertThat(search.isTemplated()).isTrue();

    assertThat(search.getVariableNames())
        .containsExactly("q", "category");
}
~~~

Imports:

~~~java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

import static org.assertj.core.api.Assertions.assertThat;
~~~

This test ensures the relation has not been altered to a custom string and clients can discover the expected query variables.

### 9.2. Unit test for link expansion

~~~java
@Test
void expandsSearchLink() {

    Link search = Link.of(
        UriTemplate.of("/products/search")
            .with(TemplateVariable.requestParameter("q"))
            .with(TemplateVariable.requestParameter("category")),
        IanaLinkRelations.SEARCH
    );

    Link expanded = search.expand(Map.of(
        "q", "spring",
        "category", "books"
    ));

    assertThat(expanded.isTemplated()).isFalse();
    assertThat(expanded.getRel().isSameAs(IanaLinkRelations.SEARCH))
        .isTrue();
    assertThat(expanded.getHref())
        .contains("q=spring")
        .contains("category=books");
}
~~~

This test confirms the expanded link retains the `search` relation and contains the expected query values.

### 9.3. Testing the search link in a HAL response

~~~java
mvc.perform(get("/products")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(containsString("/products/search{?q,category}")));
~~~

Imports:

~~~java
import org.springframework.hateoas.MediaTypes;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

If the application produces absolute URIs, assert on the path and template portion instead of comparing the entire `href` against a fixed relative string.

### 9.4. Testing the search endpoint

Testing the link does not prove the endpoint executes the query correctly. Write separate tests for the endpoint:

~~~java
mvc.perform(get("/products/search")
        .param("q", "spring")
        .param("category", "books")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk());
~~~

Tests of the collection response should assert result data, pagination, and follow-up links if supported by the endpoint. Testing the `search` relation protects discovery; testing the endpoint protects search behavior.

## 10. Considerations when designing a search contract

### 10.1. Name relations and query variables according to their roles

Use the `search` relation to express search semantics. Use query variables such as `q`, `category`, `sort`, or `page` to describe concrete inputs.

Avoid naming a relation `searchByCategory` just to represent a single filter. A single `search` link with multiple query variables suffices when the API supports multiple criteria.

### 10.2. Advertise only supported variables

If the URI template includes `q` and `category`, the endpoint must actually accept and process both variables. Do not advertise variables that the server ignores or has not implemented yet.

When the search contract changes, update the controller, link template, and contract tests in sync.

### 10.3. Define query semantics clearly

API documentation should explain:

- Which fields `q` searches against.
- Whether filters combine with AND or OR.
- Whether search is case-sensitive or diacritic-sensitive.
- Whether prefix, phrase, or full-text search is supported.
- How results are ordered.
- How pagination and result limits behave.

The `search` relation does not define these business rules.

### 10.4. Protect the search endpoint

The search endpoint receives input from clients. The server must:

- Validate keyword length.
- Limit filter count and page size.
- Allowlist searchable or sortable fields.
- Never pass client-supplied field names directly into SQL or JPQL.
- Enforce authorization on the searchable dataset.
- Bound query cost and prevent abuse.

Advertising a search link does not turn the endpoint into an unauthenticated public endpoint.

### 10.5. Choose GET or POST based on query characteristics

GET suits queries with concise parameters that do not mutate server state and fit cleanly into a URI. It also supports caching and URL sharing under appropriate policies.

If filters are too large, nested, or contain data unsuitable for a URI, design a POST endpoint for the query. In that case, describe the input using an affordance or an appropriate form/schema mechanism. The `search` relation still denotes search semantics; it does not mandate the HTTP method.

## 11. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using an arbitrary relation string for search | Clients fail to recognize the standard relation | Use `IanaLinkRelations.SEARCH` |
| Treating the search relation as a fixed URL | Clients become coupled to internal routes | Advertise links from mappings or URI templates |
| Assuming the relation self-describes query parameters | Clients do not know which criteria to send | Add URI templates or affordance metadata |
| Assuming `methodOn` auto-generates query variables | Links miss expected query variables | Add `TemplateVariable.requestParameter(...)` |
| Treating the search link as the search result | Clients do not know to invoke the endpoint | Distinguish search targets from result responses |
| Using `related` instead of `search` | Loses standard search semantics | Choose relations matching target meaning |
| Confusing the search relation with `next` | Broken pagination navigation | Use pagination relations for subsequent pages |
| Treating the search link as access control | Endpoint can still be called directly | Enforce server-side authorization |
| Advertising unhandled query variables | Clients send ineffective queries | Sync templates with controller parameters |
| Failing to test relations after serialization | Links may be dropped or have the wrong rel | Test HAL responses and relations |

## 12. Workflow for implementing a search relation

When adding a search relation to a hypermedia API, follow these steps:

1. Identify the current resource and the searchable data scope.
2. Select the target endpoint or search description resource.
3. Use `IanaLinkRelations.SEARCH` to create the standard relation.
4. If clients must supply criteria, advertise URI template variables.
5. Derive the URI from the controller mapping with `WebMvcLinkBuilder` whenever possible.
6. Name query variables and define the semantics of each variable.
7. Attach the search link to the appropriate `RepresentationModel` or `CollectionModel`.
8. Enforce authorization and query limits on the endpoint.
9. Test the relation, `href`, template variables, and response serialization.
10. Separately test the endpoint and search results.
11. Update contract tests whenever search behavior or the query contract changes.

## 13. Conclusion

The `search` relation is a standard IANA link relation indicating that a target resource can be used to search within the context of the current resource and related resources. Spring HATEOAS provides `IanaLinkRelations.SEARCH` to build links with consistent semantics. Combined with `UriTemplate` and `TemplateVariable.requestParameter(...)`, the server can advertise query variables for clients to expand with `Link.expand(...)`.

A relation only describes the purpose of a link. The API still needs to define the HTTP method, query contract, search processing, and result structure. When clients discover links by standard relations, expand templates, and follow subsequent links in responses, they reduce coupling to internal URLs and can evolve alongside the server's hypermedia contract.

## References

- [IANA Link Relation Registry](https://www.iana.org/assignments/link-relations): definition of the `search` relation and other standard relations.
- [Spring HATEOAS Reference — Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links.link-relations): using standard relations and `IanaLinkRelations`.
- [Spring HATEOAS Reference — URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.uri-templates): URI template variables and link expansion.
- [Spring HATEOAS API — IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html): `SEARCH` and `SEARCH_VALUE` constants.
- [Spring HATEOAS API — Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html): creating links from `UriTemplate`, setting relations, and expanding links.
- [MDN — OpenSearch description format](https://developer.mozilla.org/en-US/docs/Web/XML/Guides/OpenSearch): discovery links and OpenSearch Description Document format.

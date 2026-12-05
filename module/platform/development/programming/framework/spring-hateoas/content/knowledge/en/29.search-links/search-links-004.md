# Keyword Parameter

A search link lets clients discover how to search for resources using one or more keywords. In Spring HATEOAS, this link typically uses the **search** relation and a URI template with a query parameter, such as **/products/search{?keyword}**. The client reads the keyword variable name from the template, fills in the search phrase, and opens the expanded URI.

The keyword parameter is part of the API contract. The server decides the parameter name, keyword normalization, search rules, and supported filters. Clients should not guess routes or concatenate query strings manually; they should follow the search link and expand the template advertised by the server.

## Search relation and keyword parameter

A link has two basic components:

- **Relation** indicates what the link is for. The `search` relation points to the search entry point.
- **Href** provides the URI or URI template that the client can access.

HAL example:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/products"
    },
    "search": {
      "href": "https://api.example.com/products/search{?keyword}",
      "templated": true
    }
  }
}
~~~

The **{?keyword}** part is an RFC 6570 URI template expression. It tells the client it can expand the URI with the `keyword` query parameter. When the client supplies the value **wireless keyboard**, the URI is expanded into a request with the corresponding query; spaces and special characters must be encoded properly.

A search link is not the search result itself. It is an entry point describing how the client requests results. After following the link, the server returns a result collection and may include related links such as `self`, `next`, filters, or item resources.

## Declaring an endpoint that accepts a keyword

Suppose a product management API provides a keyword search endpoint:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductSearchService searchService;
    private final ProductModelAssembler assembler;
    private final ProductCollectionAssembler collectionAssembler;

    ProductController(
            ProductSearchService searchService,
            ProductModelAssembler assembler,
            ProductCollectionAssembler collectionAssembler) {
        this.searchService = searchService;
        this.assembler = assembler;
        this.collectionAssembler = collectionAssembler;
    }

    @GetMapping
    CollectionModel<EntityModel<ProductRepresentation>> all() {
        return collectionAssembler.toModel(searchService.findAll());
    }

    @GetMapping("/search")
    CollectionModel<EntityModel<ProductRepresentation>> search(
            @RequestParam("keyword") String keyword) {

        List<EntityModel<ProductRepresentation>> items =
            searchService.search(keyword).stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(items);
    }
}
~~~

**Product**, **ProductSearchService**, **ProductModelAssembler**, **ProductCollectionAssembler**, and **ProductRepresentation** are types belonging to the illustrative application. The example assumes `searchService.findAll()` and `searchService.search(keyword)` return lists of `Product`. The **@RequestParam("keyword")** annotation binds the `keyword` query parameter to the method argument. Because `required = false` is not set, Spring MVC requires the client to send this parameter; if it is missing, the request is invalid and the server normally returns `400 Bad Request`.

If you want the endpoint to support queries without a keyword as well, you can declare **@RequestParam(name = "keyword", required = false)** and explicitly define the behavior when the value is `null` or empty. Do not change `required` merely to make the template look more flexible; the rules of the controller, service, and hypermedia metadata must stay consistent.

## Creating a search link from a controller mapping

Spring HATEOAS provides **WebMvcLinkBuilder** to build links from controller mappings. This ensures the URI updates automatically when routes or context paths change:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link search = linkTo(
    methodOn(ProductController.class).search("wireless keyboard")
).withRel(IanaLinkRelations.SEARCH);
~~~

The example above creates a concrete link for a known search phrase. When a method argument is annotated with **@RequestParam**, Spring HATEOAS can include the value in the query string. This is useful when the server already has the keyword, such as when building a link back to the current search results.

A search link intended for any keyword needs a URI template instead of a fixed value. You can derive the base URI from the controller mapping and then add a request parameter template variable:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

Link search = Link.of(
    UriTemplate.of(
        linkTo(methodOn(ProductController.class).search(null))
            .toUri()
            .toString()
    ).with(TemplateVariable.requestParameter("keyword")),
    IanaLinkRelations.SEARCH
);
~~~

The `methodOn` call here is solely for Spring HATEOAS to inspect the mapping of the `search` method. The `null` argument leaves the query value unfilled; `TemplateVariable.requestParameter("keyword")` adds the query variable for the client to fill in later. The result is a link with the `search` relation and a URI template `href`.

If the endpoint requires `keyword`, the client must supply a value when expanding the template. URI template syntax describes variables that can be substituted; it is not a validation mechanism and does not by itself advertise that a query parameter is required. When you need to explicitly describe `required` for UIs, use affordance metadata as shown in the HAL-FORMS section below.

## Attaching a search link to a collection representation

The search link is typically advertised on the collection resource so clients can initiate queries:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;
import org.springframework.stereotype.Component;

@Component
class ProductCollectionAssembler {

    private final ProductModelAssembler itemAssembler;

    ProductCollectionAssembler(ProductModelAssembler itemAssembler) {
        this.itemAssembler = itemAssembler;
    }

    CollectionModel<EntityModel<ProductRepresentation>> toModel(
            List<Product> products) {

        List<EntityModel<ProductRepresentation>> items = products.stream()
            .map(itemAssembler::toModel)
            .toList();

        Link self = linkTo(methodOn(ProductController.class).all())
            .withSelfRel();

        Link search = Link.of(
            UriTemplate.of(
                linkTo(methodOn(ProductController.class).search(null))
                    .toUri()
                    .toString()
            ).with(TemplateVariable.requestParameter("keyword")),
            IanaLinkRelations.SEARCH
        );

        return CollectionModel.of(items, self, search);
    }
}
~~~

The example assumes the controller has an **all()** method returning the product collection and a **search(String keyword)** method accepting the `keyword` query parameter. `ProductCollectionAssembler` converts each `Product` into an `EntityModel` via `ProductModelAssembler`, adds a `self` link for the collection, and adds a `search` link for the search operation.

The search link can be added by an assembler, controller, or `RepresentationModelProcessor`. Choose one clear place of responsibility to avoid adding the `search` relation multiple times. Even for an empty collection, the search link remains useful: clients can search for products even when the current collection has no items.

## Expanding the URI template on the client

The client reads the `search` link relation and expands the `keyword` variable with user input. Spring HATEOAS provides the **Link.expand(...)** method:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link searchLink = collection.getRequiredLink(IanaLinkRelations.SEARCH);

URI target = searchLink.expand(
    Map.of("keyword", "wireless keyboard")
).toUri();
~~~

The client does not need to know whether the path is `/products/search` or another route. It only needs to know the `search` relation and the `keyword` variable name in the template. URI template expansion is responsible for encoding values according to URI rules; do not concatenate query strings with `+` to avoid bugs with spaces, `&`, `+`, accented characters, or Unicode characters.

After expansion, the client sends a GET request to the resulting URI with an appropriate `Accept` header, such as `application/hal+json`. The response is a result collection and may contain pagination links to continue browsing.

If the client uses an HTTP client without Spring HATEOAS integration, it can use an RFC 6570-compliant URI Template library. What matters is preserving template semantics and encoding values according to the standard.

## Searching with multiple query parameters

Real-world APIs often need `keyword` alongside other filters such as `category`, `status`, or `sort`. You can add multiple template variables:

In this variant, the controller extends the `search` method to accept an additional optional `category`:

~~~java
import java.util.List;

@GetMapping("/search")
CollectionModel<EntityModel<ProductRepresentation>> search(
        @RequestParam("keyword") String keyword,
        @RequestParam(name = "category", required = false) String category) {
    List<EntityModel<ProductRepresentation>> items =
        searchService.search(keyword, category).stream()
            .map(assembler::toModel)
            .toList();

    return CollectionModel.of(items);
}
~~~

When creating the link, call `methodOn` with the matching two-argument signature to resolve the mapping:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

UriTemplate template = UriTemplate.of(
    linkTo(methodOn(ProductController.class).search(null, null)).toUri().toString()
)
    .with(TemplateVariable.requestParameter("keyword"))
    .with(TemplateVariable.requestParameter("category"));

Link search = Link.of(template.toString(), IanaLinkRelations.SEARCH);
~~~

The client can supply one or more variables:

~~~java
import java.net.URI;
import java.util.Map;

URI target = search.expand(Map.of(
    "keyword", "wireless keyboard",
    "category", "electronics"
)).toUri();
~~~

If a variable is not supplied, how it expands depends on the template variable type and the URI template expression. With request parameter templates, unsupplied variables can be omitted from the query string. However, the endpoint may still require a specific parameter; ensure metadata and server behavior are aligned.

For pagination and sorting parameters, Spring HATEOAS or `PagedResourcesAssembler` can usually build `page`/`size`/`sort` links from the current request. There is no need to put every parameter into a manual search template if the endpoint already advertises dedicated pagination links.

## Keyword in affordances and HAL-FORMS

A URI template tells the client it can substitute `keyword` in `href`. If you also need to describe the HTTP method, input properties, and whether parameters are required, Spring HATEOAS can attach an affordance to the search link. The **Affordances** API lets you declare query parameters using **QueryParameter.required(...)** or **QueryParameter.optional(...)**:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;

var searchInvocation =
    methodOn(ProductController.class).search(null, null);

Link search = Affordances.of(
        linkTo(searchInvocation).withRel(IanaLinkRelations.SEARCH)
    )
    .afford(HttpMethod.GET)
    .withOutput(ProductRepresentation.class)
    .addParameters(
        QueryParameter.required("keyword"),
        QueryParameter.optional("category")
    )
    .withName("search")
    .toLink();
~~~

This example describes a GET affordance with a required `keyword` and an optional `category`. For the metadata to match the endpoint, the `search` method must declare `keyword` as required and `category` as optional, for example:

~~~java
import java.util.List;

@GetMapping("/search")
CollectionModel<EntityModel<ProductRepresentation>> search(
        @RequestParam("keyword") String keyword,
        @RequestParam(name = "category", required = false) String category) {
    List<EntityModel<ProductRepresentation>> items =
        searchService.search(keyword, category).stream()
            .map(assembler::toModel)
            .toList();

    return CollectionModel.of(items);
}
~~~

When using the HAL-FORMS media type, the affordance can be serialized as a template with method `GET` and a list of properties. The `keyword` property has `required` metadata; `category` is `optional`. If only HAL JSON is used, clients can still follow the search link and expand the URI template, though they do not receive full form metadata as in HAL-FORMS.

`QueryParameter` describes the affordance for clients. It does not replace declaring `@RequestParam` or validating input in the controller/service. The endpoint must still validate, normalize, and check the keyword when handling requests.

## Handling keywords safely and consistently

A keyword parameter needs clear rules so different clients receive consistent results:

- **Parameter name:** use a stable name, such as `keyword` or `q`, and keep it unchanged in the URI template.
- **Empty values:** define whether an empty keyword is rejected, ignored, or returns an empty collection.
- **Whitespace:** specify whether leading/trailing whitespace is trimmed before searching.
- **Unicode:** support Vietnamese and Unicode characters; do not encode manually before URI template expansion.
- **Case sensitivity:** state clearly whether search is case-sensitive or case-insensitive.
- **Maximum length:** limit query length to prevent oversized requests.
- **Search semantics:** specify whether matching uses prefix, exact match, full-text, or multiple fields.

Never insert the keyword directly into a SQL statement via string concatenation. Use parameter binding or safe repository query APIs to prevent SQL injection. URI encoding only protects transport syntax; it does not make server-side queries safe if the server builds SQL through string concatenation.

If a keyword can contain multiple words, `&`, `+`, or Vietnamese characters, let the URI template/HTTP client encode the value. For example, the string `"bàn phím cơ"` must be sent as a single query value; do not manually replace spaces with plus signs or double-encode it.

## Search links vs. filtered collection links

The `search` relation typically points to the endpoint that accepts a keyword, whereas the `self` link of the result points to the executed view. The two links serve different purposes:

| Relation | Example href | Meaning |
| --- | --- | --- |
| self | /products/search?keyword=keyboard | Current search results |
| search | /products/search{?keyword} | Entry point to perform another search |
| next | /products/search?keyword=keyboard&page=1 | Next page of the same results |
| item self | /products/P-101 | A specific product |

Do not use the `self` relation of the current result in place of the `search` link. Clients need `search` to start a new query; `self` to reload the current view; `next` to continue paging through results.

If `search` returns a `PagedModel`, pagination links must preserve the current keyword and filters. Clients should follow the server-generated `next` href instead of manually appending `page=1` to the keyword. This preserves encoding, parameter ordering, and all query conditions.

## Testing search links with MockMvc

Integration tests should verify that the collection contains the `search` relation, its `href` is a template, and variable names are accurate. Example:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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
class ProductSearchLinkTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesKeywordSearchTemplate() throws Exception {
        mockMvc.perform(get("/products").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.search.templated").value(true))
            .andExpect(jsonPath("$._links.search.href")
                .value(org.hamcrest.Matchers.endsWith("/products/search{?keyword}")));
    }
}
~~~

The test assumes the `/products` collection endpoint returns a `CollectionModel` containing the search link created as shown earlier. If the application uses a base path or reverse proxy, assert on the suffix or configure the corresponding public URI rather than hardcoding a host.

Testing the endpoint with a keyword containing special characters:

~~~java
mockMvc.perform(get("/products/search")
        .queryParam("keyword", "bàn phím cơ"))
    .andExpect(status().isOk());
~~~

The test snippet assumes the controller accepts `keyword` and the service can handle the corresponding fixture. MockMvc `queryParam` passes the value as a query parameter; do not manually concatenate URL strings in tests.

If using HAL-FORMS affordances, add a test asserting that the `search` template has method `GET`, the `keyword` property is marked `required`, and `category` is `optional`. Also test that requests missing `keyword` are rejected if the controller declares a required `@RequestParam`.

## Common mistakes

- **Concatenating query strings manually:** appending `keyword` to a URL via string concatenation breaks encoding when special characters are present.
- **Missing templated=true:** `href` contains variables, yet the link is not marked as a URI template.
- **Using the wrong relation:** placing the search link under `self` or an arbitrary relation prevents clients from discovering search.
- **Mismatched variable names:** the link uses `keyword`, while the controller accepts `q` or `name`.
- **Confusing template variables with required metadata:** URI templates do not automatically tell clients a parameter is required; use `QueryParameter` affordances when explicit descriptions are needed.
- **Treating null placeholders as real queries:** `methodOn` with `null` is only for resolving the mapping, not for sending a search request.
- **Losing filters during pagination:** the client constructs the `next` URL manually and drops `keyword` or `category`.
- **Failing to normalize input:** clients sending whitespace or empty strings lead to unpredictable results.
- **Concatenating keywords into SQL:** URI encoding does not prevent SQL injection; always use parameter binding.
- **Advertising a link the endpoint does not support:** the search link must point to a mapping that actually accepts the exact parameters.

A keyword parameter is how clients pass search criteria via the query string. In Spring HATEOAS, build the `search` relation from the controller mapping, represent `keyword` using a URI template variable, and use `QueryParameter.required`/`optional` in affordances when detailed form metadata is needed. When parameter names, encoding, validation, and pagination links are kept consistent, clients can discover and execute searches without depending on internal URL structures.

## References

- [Spring HATEOAS – URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.uri-templates)
- [Spring HATEOAS – Building links in Spring MVC and request parameters](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder.mvc)
- [Spring HATEOAS – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS API – Affordances](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/Affordances.html)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS API – TemplateVariable](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/TemplateVariable.html)
- [Spring HATEOAS API – QueryParameter](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/QueryParameter.html)
- [RFC 6570 – URI Template](https://www.rfc-editor.org/rfc/rfc6570.html)

# Search Suggestions with Spring HATEOAS

## Learning objectives

After this lesson, you will be able to:

- Distinguish a search link from a search suggestions link.
- Advertise search and suggestions endpoints as URI templates in representations.
- Use `methodOn` and `linkTo` so Spring HATEOAS builds links from controller mappings.
- Return suggestions carrying links leading to the corresponding search results.
- Test the hypermedia contract and design a safe, extensible suggestions endpoint.

## 1. Search suggestions in a hypermedia API

A search UI often involves two steps. The user types a partial keyword, and the system presents matching suggestions; the user then selects a suggestion or submits the keyword to view full results.

The API can provide two distinct capabilities:

- **Search:** executes a query and returns the result set matching the keyword.
- **Suggestions:** accepts a partial keyword and returns matching phrases or items for the user to choose from.

In Spring HATEOAS, the server can advertise both capabilities via links in representations. Clients discover the links, read the URI templates, and fill in the required parameters. Clients do not need to assume that the search endpoint always lives at `/api/products/search` or the suggestions endpoint always lives at `/api/products/suggestions`.

A typical flow:

~~~mermaid
flowchart TD
    A[Client reads catalog representation] --> B[Discover suggestions link]
    B --> C[Expand URI template with q and limit]
    C --> D[Send request for suggestions]
    D --> E[Receive list of suggestions]
    E --> F[Select a suggestion]
    F --> G[Follow search link provided on suggestion]
    G --> H[Receive search results]
~~~

The two links serve different purposes. The `search` link leads to the full search operation. The suggestions link leads to a resource providing choices based on a partial keyword. When a suggestion is selected, the suggestion's representation can include a `search` link pre-populated with the corresponding keyword.

## 2. URI templates for search parameters

A search link typically needs parameters such as `q`, `category`, `page`, or `size`. Spring HATEOAS can generate a URI template from controller mappings. Clients receive a link with `templated: true` and expand the variables as needed.

For example, a search link can be serialized as:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.test/api/products/search{?q}",
      "templated": true
    }
  }
}
~~~

The `{?q}` portion denotes a query parameter variable named `q`. When the client supplies the keyword `laptop`, the URI expands to `/api/products/search?q=laptop`. URI template libraries must encode values according to the specification; clients should not manually concatenate strings to form query strings.

When a controller explicitly declares parameter names using `@RequestParam("q")`, Spring HATEOAS has the metadata required to build a stable template. Explicitly declaring names also avoids relying on parameter names being preserved during compilation.

## 3. Declaring search and suggestion links

Suppose a product catalog API has two endpoints:

- `GET /api/products/search?q=...` returns matching products.
- `GET /api/products/suggestions?q=...&limit=...` returns suggestions for the typed partial keyword.

The controller can advertise both links in the catalog representation:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.stream.Collectors;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/products")
class ProductSearchController {

    private static final LinkRelation SUGGESTIONS =
        LinkRelation.of("https://api.example.com/rels/suggestions");

    private final ProductSearchService searchService;
    private final ProductModelAssembler productAssembler;

    ProductSearchController(
            ProductSearchService searchService,
            ProductModelAssembler productAssembler) {
        this.searchService = searchService;
        this.productAssembler = productAssembler;
    }

    @GetMapping
    CollectionModel<EntityModel<Product>> catalog() {
        List<EntityModel<Product>> featured = searchService.featured()
            .stream()
            .map(productAssembler::toModel)
            .collect(Collectors.toList());

        Link search = linkTo(
            methodOn(ProductSearchController.class).search(null)
        ).withRel(IanaLinkRelations.SEARCH);

        Link suggestions = linkTo(
            methodOn(ProductSearchController.class).suggestions(null, null)
        ).withRel(SUGGESTIONS);

        return CollectionModel.of(featured, search, suggestions);
    }

    @GetMapping("/search")
    CollectionModel<EntityModel<Product>> search(
            @RequestParam("q") String query) {

        return CollectionModel.of(
            searchService.search(query)
                .stream()
                .map(productAssembler::toModel)
                .collect(Collectors.toList())
        );
    }

    @GetMapping("/suggestions")
    CollectionModel<EntityModel<SearchSuggestion>> suggestions(
            @RequestParam("q") String partialQuery,
            @RequestParam(name = "limit", required = false) Integer requestedLimit) {

        int limit = requestedLimit == null
            ? 5
            : Math.min(Math.max(requestedLimit, 1), 10);

        List<EntityModel<SearchSuggestion>> models =
            searchService.suggest(partialQuery, limit)
                .stream()
                .map(suggestion -> {
                    Link search = linkTo(
                        methodOn(ProductSearchController.class)
                            .search(suggestion.query())
                    ).withRel(IanaLinkRelations.SEARCH);

                    return EntityModel.of(suggestion, search);
                })
                .collect(Collectors.toList());

        return CollectionModel.of(models);
    }
}
~~~

This example illustrates how to structure the controller; `Product`, `SearchSuggestion`, `ProductSearchService`, and `ProductModelAssembler` are application types.

The key lies in these two calls:

~~~java
linkTo(methodOn(ProductSearchController.class).search(null))
    .withRel(IanaLinkRelations.SEARCH);

linkTo(methodOn(ProductSearchController.class).suggestions(null, null))
    .withRel(SUGGESTIONS);
~~~

`methodOn` creates a proxy to record the method and arguments. Spring HATEOAS inspects controller mappings and annotations to build URI templates. The `null` values in these calls represent unpopulated template parameters; the request handler method is not invoked as an actual request.

With the `@RequestParam` declarations in this example, the generated links have the general form:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.test/api/products/search{?q}",
      "templated": true
    },
    "https://api.example.com/rels/suggestions": {
      "href": "https://api.example.test/api/products/suggestions{?q,limit}",
      "templated": true
    }
  }
}
~~~

Variable names in the URI template come from controller mappings and parameter declarations. Changing public parameter names can alter the hypermedia contract; therefore, choose clear query parameter names and treat renames as API changes requiring compatibility review.

## 4. Link relations for search and suggestions

`search` is a link relation registered in the IANA relation registry. Spring HATEOAS provides the `IanaLinkRelations.SEARCH` constant, helping avoid ad-hoc relation strings.

A dedicated relation for suggestions is an API extension. In the example, the relation is declared as a URI:

~~~java
private static final LinkRelation SUGGESTIONS =
    LinkRelation.of("https://api.example.com/rels/suggestions");
~~~

Using a URI as an extension relation lets clients recognize the relation's meaning via a stable identifier. If the API configures CURIEs for HAL, this relation can be rendered in compact form such as `ex:suggestions`; clients resolve the CURIE to obtain the full URI. For public APIs, documentation for the relation should describe the HTTP method, parameters, result type, and meaning of suggestions.

Do not use an arbitrary relation without defining its semantics. If a client does not know the link provides suggestions, it cannot use it generically.

## 5. Attaching a search link to each suggestion

A suggestion should carry enough data for the client to display the choice, such as a label and the query keyword used to search:

~~~java
public record SearchSuggestion(
    String label,
    String query
) {}
~~~

Example of a suggestion item:

~~~json
{
  "label": "Laptop gaming",
  "query": "laptop gaming",
  "_links": {
    "search": {
      "href": "https://api.example.test/api/products/search?q=laptop%20gaming"
    }
  }
}
~~~

In the controller from the previous section, the link was built with:

~~~java
Link search = linkTo(
    methodOn(ProductSearchController.class).search(suggestion.query())
).withRel(IanaLinkRelations.SEARCH);
~~~

Here `suggestion.query()` is a concrete value, so the link points to a pre-filled query. The client can follow that link as soon as the user picks the suggestion. The client does not need to extract `query`, assemble a URL manually, or know the server's route layout.

You can enrich a suggestion's representation with a link to the corresponding resource if the suggestion represents an existing product, brand, or category. In that case, clearly distinguish the `search` link used to execute a query from an `item` link or dedicated relation used to open the suggested resource.

## 6. Handling suggestion parameters and results

The suggestions endpoint needs clear rules for inputs and result counts. Common design decisions include:

- Empty or whitespace-only keyword: return an empty list or a validation error according to the chosen contract.
- Too-short keyword: may return an empty list to avoid overly broad queries.
- Omitted `limit`: use a sensible default value.
- `limit` below 1 or exceeding the maximum: clamp or reject according to API policy.
- No results: return an empty collection while keeping the representation structure stable.

In the example, `limit` is bounded between 1 and 10. Limiting results protects server resources and keeps suggestion lists short and easy to display on the client. Minimum keyword thresholds and ranking algorithms depend on business requirements; handle them inside the search service rather than scattering them across assemblers.

Suggestions may come from product names, categories, brands, or search history. Keep the response model consistent and include only the fields clients need to display items and follow subsequent links.

## 7. Testing the hypermedia contract

Testing search behavior alone only confirms that the endpoint returns matching results. With search suggestions, you must test both advertised links and navigation from those links.

Checks to include:

1. The catalog representation contains the `search` relation.
2. The `search` link has `templated: true` and its template includes the `q` variable.
3. The catalog representation contains the extension relation for suggestions.
4. The suggestions link includes the required variables, such as `q` and `limit`.
5. Calling the suggestions endpoint with a partial keyword returns matching suggestions.
6. Each suggestion carries a `search` link with the corresponding keyword pre-filled and properly encoded.
7. When there are no suggestions, the API still returns a valid collection representation.
8. `limit` bounds, access control, and validation rules are enforced accurately.

Example verifying the search link with MockMvc:

~~~java
mockMvc.perform(get("/api/products"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(containsString("{?q}")));
~~~

For extension relations, parse the JSON response and verify that the declared relation key exists and its link has `templated: true`. In tests, avoid depending on absolute hosts or ports of the runtime environment; focus on relations, paths, and template variables belonging to the contract.

Also test a suggestion's link when the keyword contains spaces, Unicode characters, or special characters. The URI must be encoded properly; this test catches bugs where the application concatenates strings manually or mishandles query parameters.

## 8. Security, access control, and caching

Search suggestions can leak data if the service returns items the current user is not permitted to view. Therefore, the suggestions endpoint must enforce the same authorization policies and data scoping as the search endpoint. Never assume suggestion data is harmless enough to skip permission checks.

Important considerations:

- Do not put secrets or sensitive personal data in query parameters. URLs can appear in access logs, browser history, proxies, and monitoring systems.
- Limit keyword length, result count, and request rate to mitigate abuse.
- If suggestions depend on the user or private search history, configure caching so private responses are never shared with other users.
- If suggestion content is public and stable, consider HTTP caching, ETag, or short TTLs.
- Do not let responses reveal the existence of resources the caller is unauthorized to access.

Hypermedia links only describe navigation capabilities. Seeing a link does not replace authentication and authorization checks at the target endpoint. The server must verify permissions on every request.

## 9. Common design mistakes

| Practice | Problem | Fix |
|---|---|---|
| Client builds `/search?q=...` manually | Client depends on internal URL structure | Advertise the `search` relation and URI template |
| Returning only suggestion text without links | Client must guess the next step | Attach a pre-filled `search` link to each suggestion |
| Using the same relation for search and suggestions | Client cannot distinguish the two capabilities | Use `search` for queries and a defined extension relation for suggestions |
| Leaving `limit` unbounded | Requests may return excessive results | Set a default value and a maximum cap |
| Querying suggestions without authorization checks | May leak data outside the user's scope | Enforce the same access policies as the search endpoint |
| Building query strings via string concatenation | Can mis-encode characters and produce invalid URLs | Use URI templates and Spring HATEOAS link builders |

## 10. Practice exercise

An e-commerce API has a product catalog endpoint. The UI needs to suggest product names as the user types a keyword. The API already has a search endpoint, but the client is currently constructing URLs manually.

Design the hypermedia contract for this requirement:

1. Choose a relation for the search capability and a relation for the suggestions capability.
2. Define query parameters for both endpoints and express them as URI templates.
3. Design a suggestion representation so clients can follow a link to execute the search.
4. Propose rules for handling empty keywords, short keywords, and `limit`.
5. Write tests verifying the relations, templates, and a suggestion's search link.

Once completed, the client only needs to inspect representations, expand templates, and follow the provided links to execute the search flow. If endpoint paths change, the server can update its link builders while clients continue relying on the advertised relations.

## Conclusion

Search suggestions are a helpful navigation capability in a hypermedia API. Spring HATEOAS lets the server advertise `search` and `suggestions` links as URI templates, then attach pre-filled search links to individual suggestions.

Name relations clearly, declare query parameters explicitly, use `methodOn` and `linkTo` to derive links from mappings, test the hypermedia contract, and enforce appropriate limits, authorization, and caching policies. Clients can then discover search capabilities and continue navigating without depending on the server's internal URL structure.

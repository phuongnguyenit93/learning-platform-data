# Links for Filtering

In REST APIs, filtering is commonly performed using query parameters on a collection resource. For example, a client might request products belonging to the `books` category, priced between 100 and 500, or only products that are in stock. Spring HATEOAS helps advertise links to collections and describe filter parameters so clients can discover how to query without constructing URLs manually.

A filtering link can point to the current search result, such as `/products?category=books&available=true`. A link can also be a URI template for clients to fill in filters themselves, such as `/products{?category,minPrice,maxPrice,available}`. The latter is especially useful when clients need to know which filter criteria a collection supports.

This lesson focuses on building both link forms with Spring HATEOAS: using `WebMvcLinkBuilder` to create URLs with concrete query parameters from controller mappings, and using `UriTemplate` together with `TemplateVariable` to publish expandable filtering links. It also covers handling multi-valued filters, testing links, and key considerations when designing a query contract.

After this lesson, you will be able to:

- Explain the role of filtering links in hypermedia APIs.
- Distinguish links to filtered results from template links that let clients filter on their own.
- Create links to controller methods annotated with `@RequestParam`.
- Use `UriTemplate` and `TemplateVariable.requestParameter(...)` to publish query variables.
- Expand link templates using `Link.expand(...)`.
- Understand how Spring HATEOAS renders collection-valued request parameters.
- Use `@NonComposite` when you want comma-separated lists.
- Test hrefs, variable names, and serialized links.
- Design stable, safe, and evolvable query parameters.

## 1. Filtering in Collection Resources

Filtering restricts the result set of a collection according to criteria supplied by the client. For example, a product API exposes the endpoint:

~~~http
GET /products
~~~

A client can request a subset:

~~~http
GET /products?category=books&available=true
~~~

Or restrict the price range:

~~~http
GET /products?minPrice=100&maxPrice=500
~~~

These parameters live in the query string because they describe how to query the collection. They do not identify a sub-resource like a path variable `/products/42`.

A Spring MVC controller can declare these filters:

~~~java
@RestController
@RequestMapping("/products")
class ProductController {

    @GetMapping
    CollectionModel<EntityModel<ProductRepresentation>> search(
            @RequestParam(required = false) String category,
            @RequestParam(required = false) BigDecimal minPrice,
            @RequestParam(required = false) BigDecimal maxPrice,
            @RequestParam(required = false) Boolean available) {
        // Search for products matching the provided criteria.
        // ...
    }
}
~~~

The parameters are marked `required = false` because a client may supply only some criteria or no filters at all. The server must clearly define the semantics of each parameter and how they combine, for instance combining conditions with AND.

Relevant imports:

~~~java
import java.math.BigDecimal;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
~~~

### 1.1. Why Publish Filtering Links?

If clients have to guess endpoints and query parameters, they must know in advance:

- Which URI hosts the collection.
- The names of supported query parameters.
- Which values can be sent.
- Which parameters are optional.
- How to pass multi-valued lists.

A hypermedia link lets the server advertise the entry point for the collection. A URI template can also advertise the query variables clients can expand. When mappings change, the server updates the links generated from the controller; clients continue following published links rather than constructing URLs themselves.

Example of a collection representation with links:

~~~json
{
  "_links": {
    "self": {
      "href": "/products"
    },
    "search": {
      "href": "/products{?category,minPrice,maxPrice,available}",
      "templated": true
    }
  }
}
~~~

`self` points to the current collection. `search` indicates that the client can supply filter criteria via the query string.

### 1.2. How Filtering Differs from Pagination and Sorting

Filtering decides which records are included in the result. Pagination divides results into pages; sorting determines the order of records.

An API commonly combines these parameter groups:

| Group | Example query parameters | Purpose |
|---|---|---|
| Filtering | `category`, `available`, `minPrice` | Restrict the result set |
| Sorting | `sort`, `direction` | Order the results |
| Pagination | `page`, `size` | Split results into pages |

You can expose all of them on the same URI template if the collection supports them. However, keep separate naming and rules for each group so clients do not confuse filter criteria with pagination or sorting parameters.

## 2. Two Kinds of Links for Filtering

When building an API, distinguish between a link to a concrete query and a template link for customizable queries.

### 2.1. Link to Filtered Results

If the server is returning results for an active filter, it can expose a `self` link containing the applied values:

~~~json
{
  "_links": {
    "self": {
      "href": "/products?category=books&available=true"
    },
    "search": {
      "href": "/products{?category,minPrice,maxPrice,available}",
      "templated": true
    }
  }
}
~~~

`self` describes the collection currently represented, including the current filter context. `search` allows the client to build a different query.

This helps the client know which filters produced the current results and start a new query using the advertised link.

### 2.2. Template Link for Filters

URI templates follow RFC 6570 syntax. The `{?...}` part denotes expandable query parameters.

Example:

~~~text
/products{?category,minPrice,maxPrice,available}
~~~

When a client fills in:

~~~text
category = books
minPrice = 100
available = true
~~~

The URI can be expanded to:

~~~text
/products?category=books&minPrice=100&available=true
~~~

Variables that are not provided are omitted from the query string. This behavior fits optional filters well.

In Spring HATEOAS, `Link` can hold a URI template, indicate whether the link is templated, and provide an API to expand it.

## 3. Creating Links with Query Parameters from Controller Methods

`WebMvcLinkBuilder` builds links based on Spring MVC mappings. When a method has parameters annotated with `@RequestParam`, Spring HATEOAS can use the parameter values to build the query string.

Controller example:

~~~java
@RestController
@RequestMapping("/products")
class ProductController {

    @GetMapping
    CollectionModel<EntityModel<ProductRepresentation>> search(
            @RequestParam(required = false) String category,
            @RequestParam(required = false) BigDecimal minPrice,
            @RequestParam(required = false) BigDecimal maxPrice) {
        // ...
    }
}
~~~

Creating a link to filtered results:

~~~java
Link filteredProducts = linkTo(
    methodOn(ProductController.class).search(
        "books",
        new BigDecimal("100"),
        new BigDecimal("500")
    )
).withRel("search");
~~~

The link is built from the controller mapping and the supplied query values. With the example mapping, the href looks like:

~~~text
/products?category=books&minPrice=100&maxPrice=500
~~~

Static imports:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

`methodOn(...)` creates a proxy that records the method invocation so the link builder can analyze the mapping. It does not execute the search logic in the controller.

### 3.1. Optional Parameters Without Values

Suppose a client only filters by category:

~~~java
Link books = linkTo(
    methodOn(ProductController.class).search(
        "books",
        null,
        null
    )
).withRel("search");
~~~

The `minPrice` and `maxPrice` arguments are left empty because the client does not apply those two criteria. For optional query parameters, verify that the generated href does not include filter keys without values; do not use an empty string instead of omitting a filter.

Expected href example:

~~~text
/products?category=books
~~~

Use `@RequestParam` explicitly for query parameters. Method parameters that Spring MVC does not recognize as path variables or request parameters should not be expected to automatically become query parameters.

### 3.2. Using Link Builders Instead of String Concatenation

Do not create links by concatenating strings:

~~~java
String href = "/products?category=" + category
    + "&minPrice=" + minPrice;
~~~

This approach easily produces invalid URIs when values contain spaces, `&`, `+`, Unicode characters, or characters needing percent-encoding. It also duplicates the `/products` mapping outside the controller.

Using `WebMvcLinkBuilder` retrieves the mapping from the controller and uses Spring's URI mechanisms to handle parameters. If you must construct a URI manually, use a URI builder API or URI template instead of string concatenation.

## 4. Creating URI Templates with UriTemplate and TemplateVariable

A link to concrete results only reflects the already-selected values. If you want clients to choose filters themselves, advertise query variables.

Spring HATEOAS provides:

- `UriTemplate`: represents a URI template.
- `TemplateVariable`: represents a variable inside a URI template.
- `TemplateVariable.requestParameter(...)`: creates a query parameter variable.
- `Link.of(UriTemplate, relation)`: creates a link from a URI template and a link relation.

Example creating a search link for the product collection:

~~~java
UriTemplate template = UriTemplate.of("/products")
    .with(TemplateVariable.requestParameter("category"))
    .with(TemplateVariable.requestParameter("minPrice"))
    .with(TemplateVariable.requestParameter("maxPrice"))
    .with(TemplateVariable.requestParameter("available"));

Link search = Link.of(template, "search");
~~~

This link has an href of the form:

~~~text
/products{?category,minPrice,maxPrice,available}
~~~

Imports:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;
~~~

`TemplateVariable.requestParameter(...)` creates a variable for the query string. Use it for optional filter criteria such as category, price range, or stock availability.

### 4.1. Deriving the Collection URI from the Controller Mapping

The example above uses the path `/products` to focus on template syntax. In an application, you can derive the base URI from the controller mapping and then append variables:

~~~java
URI productsUri = linkTo(ProductController.class).toUri();

UriTemplate template = UriTemplate.of(productsUri.toString())
    .with(TemplateVariable.requestParameter("category"))
    .with(TemplateVariable.requestParameter("minPrice"))
    .with(TemplateVariable.requestParameter("maxPrice"));

Link search = Link.of(template, "search");
~~~

Additional imports:

~~~java
import java.net.URI;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
~~~

This keeps the collection path in sync with the controller's `@RequestMapping`. If the mapping changes, the link builder picks up the new mapping without updating URI strings in multiple places.

### 4.2. Adding Filtering Links to Representations

You can add a template link to a `CollectionModel`:

~~~java
CollectionModel<EntityModel<ProductRepresentation>> model =
    CollectionModel.of(products)
        .add(search);
~~~

Or add the link to a dedicated representation model:

~~~java
public class ProductCatalogModel
        extends RepresentationModel<ProductCatalogModel> {

    private final List<ProductRepresentation> products;

    public ProductCatalogModel(List<ProductRepresentation> products) {
        this.products = products;
    }

    public List<ProductRepresentation> getProducts() {
        return products;
    }
}
~~~

Then:

~~~java
ProductCatalogModel model = new ProductCatalogModel(products);
model.add(search);
~~~

Imports for the model:

~~~java
import java.util.List;

import org.springframework.hateoas.RepresentationModel;
~~~

Clients can read the `search` relation, verify that the href is a URI template, and present the corresponding filter criteria.

## 5. Expanding Link Templates with Link.expand

Once you have a templated `Link`, client or server code can expand the variables using `Link.expand(...)`.

Example:

~~~java
Link search = Link.of(
    UriTemplate.of("/products")
        .with(TemplateVariable.requestParameter("category"))
        .with(TemplateVariable.requestParameter("minPrice"))
        .with(TemplateVariable.requestParameter("available")),
    "search"
);

Map<String, Object> filters = Map.of(
    "category", "books",
    "minPrice", 100,
    "available", true
);

Link filtered = search.expand(filters);
~~~

The expanded href looks like:

~~~text
/products?category=books&minPrice=100&available=true
~~~

Imports:

~~~java
import java.util.Map;
~~~

`Link.expand(Map)` preserves the link relation and replaces variables with the provided values. Optional query variables that are not provided do not appear in the expanded URI.

You can inspect the link before expanding:

~~~java
assertThat(search.isTemplated()).isTrue();
assertThat(search.getVariableNames())
    .contains("category", "minPrice", "available");
~~~

And verify the result:

~~~java
assertThat(filtered.isTemplated()).isFalse();
assertThat(filtered.getHref())
    .contains("category=books")
    .contains("minPrice=100")
    .contains("available=true");
~~~

### 5.1. Values Must Be Properly Encoded

Do not pre-encode values before passing them to `expand(...)` unless there is a special requirement. URI template expansion is responsible for applying the appropriate encoding rules.

For example, suppose `category` has the value `home & garden`. With direct string concatenation, `&` could be interpreted as a query parameter separator. During template expansion, the value is encoded as a query value, preventing part of the content from turning into another parameter.

Test values containing spaces, Vietnamese diacritics, `&`, `+`, and special characters permitted by the API.

## 6. Filtering with Multi-Valued Parameters

A filter criterion sometimes accepts multiple values. For example, a client wants products matching one of the tags `new` or `sale`.

Controller:

~~~java
@GetMapping
CollectionModel<EntityModel<ProductRepresentation>> search(
        @RequestParam(required = false) List<String> tags) {
    // ...
}
~~~

Under the default composite representation, a collection-valued query parameter repeats its name for each value:

~~~text
/products?tags=new&tags=sale
~~~

Spring MVC can parse this format into a collection.

### 6.1. Using @NonComposite for Comma-Separated Lists

If your API prefers the form:

~~~text
/products?tags=new,sale
~~~

annotate the parameter with `@NonComposite`:

~~~java
@GetMapping
CollectionModel<EntityModel<ProductRepresentation>> search(
        @NonComposite
        @RequestParam(required = false)
        Collection<String> tags) {
    // ...
}
~~~

Imports:

~~~java
import java.util.Collection;

import org.springframework.hateoas.NonComposite;
import org.springframework.web.bind.annotation.RequestParam;
~~~

When generating a link from the controller method, Spring HATEOAS uses the declared non-composite representation:

~~~java
List<String> tags = List.of("new", "sale");

Link tagSearch = linkTo(
    methodOn(ProductController.class).search(tags)
).withRel("search");
~~~

The href takes the form:

~~~text
/products?tags=new,sale
~~~

Without `@NonComposite`, Spring HATEOAS defaults to repeating the parameter. Both formats can be parsed by Spring MVC; choose one consistent style across your API and test real clients.

### 6.2. Query Variable for a Collection Parameter

With URI templates, a query variable can be expanded with a collection:

~~~java
Link search = Link.of(
    UriTemplate.of("/products")
        .with(TemplateVariable.requestParameter("tags")),
    "search"
);

Link expanded = search.expand(
    Map.of("tags", List.of("new", "sale"))
);
~~~

How collection values are serialized depends on the template variable type and composite rules. If the contract requires comma-separated lists, specify this rule explicitly on the controller with `@NonComposite` and test the generated href.

## 7. Distinguishing URI Templates and Affordance Query Parameters

Spring HATEOAS has two abstractions that are easy to confuse:

- `TemplateVariable` describes a variable inside a link's URI template.
- `QueryParameter` describes a query parameter of an affordance built with the `Affordances` API.

For typical filtering links, `UriTemplate` and `TemplateVariable.requestParameter(...)` are sufficient to publish an expandable URI.

If you need to describe a specific operation such as a GET search inside an affordance, you can use `QueryParameter.optional(...)` when building an affordance manually:

~~~java
Link search = Affordances.of(Link.of("/products", "products"))
    .afford(HttpMethod.GET)
    .withOutput(ProductSearchResult.class)
    .addParameters(
        QueryParameter.optional("category"),
        QueryParameter.optional("minPrice"),
        QueryParameter.optional("maxPrice")
    )
    .withName("searchProducts")
    .toLink();
~~~

Imports:

~~~java
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;
~~~

`QueryParameter` belongs to the affordance model, allowing affordance-capable media types to convert operation metadata into an appropriate representation. It does not replace URI templates on regular links.

Do not add affordances just to create a simple search link. Use them only when the API needs detailed operation metadata, such as combining HTTP method, input/output metadata, and query parameters.

## 8. Organizing Filtering Links in Collection Responses

A collection response typically needs at least a `self` link and a `search` link. Example:

~~~java
@GetMapping
CollectionModel<EntityModel<ProductRepresentation>> search(
        @RequestParam(required = false) String category,
        @RequestParam(required = false) BigDecimal minPrice,
        @RequestParam(required = false) BigDecimal maxPrice) {

    List<EntityModel<ProductRepresentation>> products =
        service.search(category, minPrice, maxPrice).stream()
            .map(assembler::toModel)
            .toList();

    Link self = linkTo(
        methodOn(ProductController.class)
            .search(category, minPrice, maxPrice)
    ).withSelfRel();

    Link searchTemplate = Link.of(
        UriTemplate.of(linkTo(ProductController.class).toUri().toString())
            .with(TemplateVariable.requestParameter("category"))
            .with(TemplateVariable.requestParameter("minPrice"))
            .with(TemplateVariable.requestParameter("maxPrice")),
        "search"
    );

    return CollectionModel.of(products, self, searchTemplate);
}
~~~

This snippet demonstrates two purposes:

- `self` reflects the current query along with the applied filters.
- `search` is a template for clients to construct a different query.

If an application has many filters, encapsulate template creation in a separate method or component so the controller does not repeat the query variable list. The variable list must stay synchronized with the query contract the endpoint actually supports.

## 9. Testing Filtering Links

Link tests should verify that URI templates contain the expected variable names and concrete links preserve the expected query values.

### 9.1. Unit Test for URI Templates

~~~java
@Test
void exposesOptionalProductFilters() {

    UriTemplate template = UriTemplate.of("/products")
        .with(TemplateVariable.requestParameter("category"))
        .with(TemplateVariable.requestParameter("minPrice"))
        .with(TemplateVariable.requestParameter("available"));

    Link search = Link.of(template, "search");

    assertThat(search.isTemplated()).isTrue();
    assertThat(search.getVariableNames())
        .containsExactly("category", "minPrice", "available");
}
~~~

Imports:

~~~java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

import static org.assertj.core.api.Assertions.assertThat;
~~~

This test verifies that the link advertises the exact set of variables a client can populate.

### 9.2. Unit Test for Filter Expansion

~~~java
@Test
void expandsOnlyProvidedFilterValues() {

    Link search = Link.of(
        UriTemplate.of("/products")
            .with(TemplateVariable.requestParameter("category"))
            .with(TemplateVariable.requestParameter("minPrice"))
            .with(TemplateVariable.requestParameter("available")),
        "search"
    );

    Link filtered = search.expand(Map.of(
        "category", "books",
        "available", true
    ));

    assertThat(filtered.getHref())
        .contains("category=books")
        .contains("available=true")
        .doesNotContain("minPrice");
}
~~~

This test proves that variables not supplied do not appear in the query string after expansion.

### 9.3. Testing Serialized Links in Responses

In HAL, a template link is typically represented with `href` and a `templated` flag:

~~~java
mvc.perform(get("/products")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(containsString("{?category,minPrice,maxPrice}")));
~~~

Test imports:

~~~java
import org.springframework.hateoas.MediaTypes;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

Depending on the representation structure and media type, the JSONPath expression may differ. Verify the exact relation and response structure advertised by your API.

### 9.4. Testing Links with Current Filter Values

When a response reflects a specific query, test the `self` link:

~~~java
mvc.perform(get("/products")
        .param("category", "books")
        .param("available", "true")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(containsString("category=books")))
    .andExpect(jsonPath("$._links.self.href")
        .value(containsString("available=true")));
~~~

This catches cases where the response returns filtered results but the `self` link drops one of the criteria.

## 10. Query Contract Design Considerations

### 10.1. Use Stable Query Parameter Names

Filter names are part of the contract clients rely on. Choose clear names and keep them stable, such as `category`, `minPrice`, `maxPrice`, and `available`.

Do not rename them arbitrarily after internal variable names or database column names. If a change is necessary, consider backward compatibility and deprecation timelines for older clients.

### 10.2. Do Not Advertise Filters the Endpoint Does Not Support

URI templates must accurately reflect the query parameters the endpoint accepts. If a template advertises `supplier` but the controller has no matching parameter or ignores it, clients will send requests with no effect.

You can maintain a shared filter contract definition across the controller, link assembler, and tests to reduce drift.

### 10.3. Validate Types and Value Ranges

Query parameters arrive from outside as strings. Spring MVC converts them to Java types, but the server still needs to validate business rules.

For example:

- `minPrice` must not be negative.
- `maxPrice` must not be less than `minPrice`.
- `available` only accepts valid booleans.
- `category` must belong to allowed categories.
- The `tags` list should have a maximum element count limit.

You can use Bean Validation on request parameters with proper method validation configured, or validate in the service layer. Link metadata does not replace validation.

### 10.4. Avoid Exposing Arbitrary Internal Property Names

If you let clients pass dynamic field names such as `sortBy=...` or `filterField=...`, the server must allowlist permitted fields. Never pass query values directly into SQL column names, JPQL expressions, or reflection property lookups.

Hypermedia links advertise supported filtering capabilities; they must not open arbitrary queries into the internal data model.

### 10.5. Encoding and Length Limits

Filter values may contain Unicode, spaces, or special characters. Use URI template expansion or URI builders to encode them properly.

The server should also bound:

- Query string length.
- Number of allowed filters.
- Number of values in collection-valued parameters.
- Length of each individual value.
- Query cost and execution time.

A client could expand a template with a large number of values; the server must validate and limit requests just like any other input.

## 11. Common Pitfalls

| Pitfall | Consequence | How to Fix |
|---|---|---|
| Building query strings via string concatenation | Broken encoding or wrong delimiters | Use `WebMvcLinkBuilder`, `UriTemplate`, or a URI builder |
| Using static links when clients need to choose filters | Clients have to guess query parameter names | Publish a URI template |
| Publishing a URI template that does not match the controller | Clients send filters that are ignored | Keep the template synchronized with the query contract |
| Confusing query parameters with path variables | URI does not match the endpoint structure | Use `TemplateVariable.requestParameter(...)` |
| Using `methodOn` with parameters lacking proper annotations | Values do not appear as expected | Declare `@RequestParam` explicitly |
| Failing to handle null parameters | Query string contains invalid or unwanted values | Define filters as optional and omit empty values |
| Inconsistent collection parameter formats | Client and server parse parameters differently | Choose either composite or `@NonComposite` |
| Using `QueryParameter` instead of URI templates everywhere | Confusing affordance metadata with link templates | Pick the abstraction that fits the need |
| Skipping tests on the `self` link | Link fails to reflect active filters | Test the `self` URI against request parameters |
| Allowing arbitrary filter names | Risk of out-of-scope queries | Use an allowlist and validation |

## 12. Workflow for Implementing Filtering Links

When adding filtering links to a collection resource, follow this sequence:

1. Identify the collection endpoint and supported query parameters.
2. Declare `@RequestParam` explicitly in the controller.
3. Determine which parameters are required and which are optional.
4. Build the `self` link with `WebMvcLinkBuilder` to reflect active filters.
5. Build template links with `UriTemplate` and `TemplateVariable.requestParameter(...)`.
6. Attach the links to `CollectionModel` or an appropriate representation model.
7. If a query accepts a collection, choose composite or `@NonComposite` formatting.
8. Verify encoding and expanded values with `Link.expand(...)`.
9. Test hrefs, variable names, `self` links, and response serialization.
10. Align the query contract with validation, authorization, and query limits.

## 13. Conclusion

Filtering links help clients discover how to query collection resources through hypermedia. With Spring HATEOAS, `WebMvcLinkBuilder` can generate links to concrete queries based on controller mappings and `@RequestParam` values. When you want clients to choose filter criteria themselves, `UriTemplate` combined with `TemplateVariable.requestParameter(...)` builds links with query variables; `Link.expand(...)` resolves templates into concrete URIs.

Keep the query contract consistent with the controller, handle optional filters and collection-valued parameters properly, use URI APIs for data encoding, and test both template links and `self` links. Links advertise the filtering capabilities supported by the server, helping clients navigate and construct queries without manually assembling URL structures.

## References

- [Spring HATEOAS Reference — URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.uri-templates): URI templates, query variables, and link expansion.
- [Spring HATEOAS Reference — Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder.mvc): creating links from controller methods and request parameters.
- [Spring HATEOAS Reference — Controlling the rendering of request parameters](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder.mvc.request-parameters): rendering collection-valued request parameters and `@NonComposite`.
- [Spring HATEOAS API — TemplateVariable](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/TemplateVariable.html): creating request parameter template variables.
- [Spring HATEOAS API — UriTemplate](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/UriTemplate.html): creating, expanding, and inspecting variables of URI templates.
- [Spring HATEOAS API — Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html): creating links from URI templates and expanding links.

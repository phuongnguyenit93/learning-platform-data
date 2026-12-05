# Spring HATEOAS Concept Map

## Summary Objectives

This lesson connects the core concepts of Spring HATEOAS into a unified map. After completing it, you will be able to explain how a hypermedia response is generated, choose the right representation type, organize links and relations, advertise affordances, support HAL, as well as test and evolve REST API contracts.

Spring HATEOAS helps build REST APIs where responses contain not only data, but also describe next navigation possibilities. The server creates links attached to resources and actions; the client discovers links and then uses the provided URIs to continue interacting.

## 1. Overall Map

The components of Spring HATEOAS connect together according to the following flow:

~~~mermaid
flowchart TD
    A[Domain model or DTO] --> B[Controller and service]
    B --> C[Representation assembler]
    C --> D[RepresentationModel]
    D --> E[EntityModel / CollectionModel / PagedModel]
    E --> F[Links and relations]
    E --> G[Affordances if needed]
    F --> H[Hypermedia serialization]
    G --> H
    H --> I[HAL JSON or appropriate media type]
    I --> J[HTTP response]
    J --> K[Client discovers relation]
    K --> L[Follows href or expands URI template]
    L --> B
~~~

The diagram can be read in four layers:

1. **Data and business logic:** domain models, DTOs, repositories, and services provide the required data.
2. **Representation:** controllers and assemblers convert data into a structured response model.
3. **Hypermedia:** links, relations, and affordances describe destinations and available actions.
4. **Client exchange:** the serializer converts the representation into HAL or the configured hypermedia format; the client discovers and follows links.

Spring HATEOAS focuses on the representation and hypermedia layers, while integrating with Spring MVC, Spring Data, and Jackson to complete the HTTP flow.

## 2. Representation: how data is packaged

A representation is how the server presents a resource to the client. It can contain the resource's data, links, and navigation metadata.

Commonly used model types:

| Type | Role | When to use |
|---|---|---|
| `RepresentationModel<T>` | Base class supporting link attachment | When you need to create a custom representation type |
| `EntityModel<T>` | Wraps a single data object and links | Detailed response of a single resource |
| `CollectionModel<T>` | Represents a collection of models | Resource list without needing standard pagination metadata |
| `PagedModel<T>` | Represents a collection with page info and navigation links | Lists retrieved from a Spring Data `Page` |

For example, an order can be wrapped into an `EntityModel<Order>`:

~~~java
EntityModel<Order> model = EntityModel.of(
    order,
    selfLink,
    customerLink
);
~~~

The `Order` object is business data. `EntityModel` adds the ability to attach links without forcing the domain model to extend a Spring HATEOAS class.

If the API returns multiple orders, `CollectionModel` can be used:

~~~java
CollectionModel<EntityModel<Order>> model =
    CollectionModel.of(orderModels, catalogLink);
~~~

If the list is paginated, `PagedModel` adds information such as page number, page size, and total elements. Choose the model type according to the response shape the client needs.

A useful organizational principle is keeping domain models independent of HTTP details. Controllers or assemblers create representations at the API boundary; services stay focused on business logic.

## 3. Links and relations: how the client knows where to go next

A hypermedia link has two core parts:

- **Href:** the target URI that the client can access.
- **Relation (rel):** a name describing the relationship between the current resource and the destination.

For example, an order representation may contain:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/api/orders/42"
    },
    "customer": {
      "href": "https://api.example.test/api/customers/7"
    }
  }
}
~~~

`self` points to the order itself. `customer` points to the related customer. The client uses the relation to find the right link, then follows the href.

### 3.1. Standard relations and extension relations

For IANA-registered relations, Spring HATEOAS provides constants in `IanaLinkRelations`, for example:

~~~java
linkTo(methodOn(OrderController.class).one(order.id()))
    .withSelfRel();

linkTo(methodOn(OrderController.class).search(null))
    .withRel(IanaLinkRelations.SEARCH);
~~~

For domain-specific relationships, extension relations can be defined using a stable URI:

~~~java
private static final LinkRelation CUSTOMER =
    LinkRelation.of("https://api.example.com/rels/customer");
~~~

URI relations create unambiguous identifiers and help avoid collisions with relations from other systems. Organizations should keep relation semantics stable and publish documentation describing how to use them.

Relation names are part of the API contract. Do not change relation semantics just because internal classes or methods are refactored.

### 3.2. Building links from controller mappings

`WebMvcLinkBuilder` provides `linkTo` and `methodOn` to build URIs from Spring MVC mappings:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(order.id())
).withSelfRel();
~~~

`methodOn` records the method and arguments on a proxy. Spring HATEOAS uses the mapping information to build the corresponding URI; the controller method is not executed as a real request during link creation.

Building links from mappings ensures paths reflect controller configuration, even when path variables are present. For URLs that depend on requests, hosts, or proxies, check forwarded header configuration and how the application builds the base URI so that published hrefs are accurate.

### 3.3. URI templates

Some links require the client to supply parameters, such as search keywords or page numbers. URI templates represent those variables:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.test/api/orders/search{?q,page,size}",
      "templated": true
    }
  }
}
~~~

`templated: true` indicates that the href contains variables to be expanded. The client uses a URI template processor to fill in values and encode parameters according to the rules.

In controllers, explicitly declare public parameter names using annotations like `@RequestParam("q")`. Renaming a query parameter can alter the contract that clients rely on.

## 4. Assembler: centralizing representation creation

When a resource needs multiple links or is returned across multiple endpoints, an assembler helps consolidate conversion rules in one place.

For example:

~~~java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = linkTo(
            methodOn(OrderController.class).one(order.id())
        ).withSelfRel();

        Link customer = linkTo(
            methodOn(CustomerController.class).one(order.customerId())
        ).withRel(OrderRelations.CUSTOMER);

        return EntityModel.of(order, self, customer);
    }
}
~~~

The controller only needs to call the assembler:

~~~java
@GetMapping("/{id}")
EntityModel<Order> one(@PathVariable UUID id) {
    return assembler.toModel(orderService.findById(id));
}
~~~

For collections, `RepresentationModelAssembler` can convert each element into a model via `toCollectionModel`. For paginated data from Spring Data, `PagedResourcesAssembler` can convert a `Page<Order>` into a `PagedModel<EntityModel<Order>>`.

An assembler should focus on converting already prepared data into a representation. Avoid calling repositories per link or accessing lazy relationships inside loops. If a link needs the ID of a related resource, load the ID via a projection or appropriate query in the service layer to avoid N+1 queries.

## 5. HAL: how representations are serialized

HAL is a popular JSON format for representing hypermedia. When using HAL JSON, the media type is typically `application/hal+json`.

Common elements:

| HAL Element | Meaning |
|---|---|
| `_links` | The representation's links |
| `_embedded` | Representations embedded inside |
| `href` | Target URI of the link |
| `templated` | Indicates that the href is a URI template |
| `page` | Pagination metadata in paginated representations |

A HAL collection can have the general shape:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "_links": {
          "self": {
            "href": "https://api.example.test/api/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/api/orders"
    },
    "next": {
      "href": "https://api.example.test/api/orders?page=1"
    }
  }
}
~~~

The relation name inside `_embedded` depends on the relation provider configuration and how the application describes the collection. The example above illustrates the data shape, not a mandatory name for every collection.

In Spring Boot, hypermedia configuration is typically auto-configured when the Spring HATEOAS dependency is present. In standalone Spring MVC setups, hypermedia support can be enabled with `@EnableHypermediaSupport` and choosing the appropriate HAL type.

HAL CURIEs can be used to shorten extension relation URIs. For example, a long relation URI might appear as `ex:customer`; the client looks up the CURIE declaration to resolve the full URI. Use CURIEs when they make responses easier to read while keeping relation identifiers stable.

## 6. Affordances: describing available actions

Links describe where the client can navigate. Affordances add metadata about actions that can be performed on a resource, such as:

- Supported HTTP methods.
- Input data types.
- Fields that the client needs to send.
- Request and response representation shapes.

For example, a pending order may offer a cancel capability. Once the order has been delivered, the cancel affordance is no longer applicable.

Affordances help clients understand how to execute an action rather than only knowing the URI. To represent form information or operations in a structured way, applications can use an affordance-supporting media type such as HAL-FORMS. Basic HAL JSON mainly describes links and embedded resources; do not assume all affordance metadata automatically appears in HAL.

Affordances do not execute actions and do not replace authentication, authorization, or state checks at the endpoint. The server must verify requests every time a client submits an action.

## 7. Pagination, sorting, filtering, and search links

List endpoints often need multiple navigation capabilities:

- `first`, `prev`, `self`, `next`, `last` for moving between pages.
- `search` for keyword searching.
- Templated links with `sort`, `page`, `size`, or appropriate filters.

`PagedResourcesAssembler` helps create paginated representations from a Spring Data `Page` and adds navigation links. When building links, preserve the active search and filter parameters so clients can paginate without losing context.

For example, a response can advertise a templated search link:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.test/api/products/search{?q,category,page,size}",
      "templated": true
    }
  }
}
~~~

Search suggestions are a separate step in the search flow. The API can provide a suggestion relation with a URI template accepting a partial keyword; each suggestion then has a `search` link pre-filled with the chosen keyword. Clients discover these relations instead of manually constructing URLs.

When designing filters and sorting, clearly advertise supported variables and valid bounds. Do not generate links for parameters that the endpoint does not handle.

## 8. Clients navigating via hypermedia

A hypermedia client starts from a known root URI, reads the representation, finds the needed relation, and follows the href. For URI templates, the client expands variables based on user input.

Example flow with orders:

1. The client calls the API root URI and receives a representation containing the `orders` link.
2. The client follows the `orders` link to fetch the collection.
3. The client selects an order and follows its `self` link.
4. The client looks up the `customer` relation to open the related customer.
5. The client looks up the `order-items` relation to view the line items.
6. If the representation provides appropriate affordances, the client can render the corresponding actions.

The benefit of this approach is that the client depends on relation semantics and the URIs advertised by the server. The server can change path structures while keeping relations stable and updating the corresponding hrefs.

Hypermedia does not automatically make clients completely independent of every change. Clients still need to understand the relations, data schemas, media types, and business rules published by the API.

## 9. Testing hypermedia contracts

A HATEOAS API needs to be tested at both levels:

- **Data testing:** HTTP status, data fields, validation, and business outcomes.
- **Hypermedia testing:** relations, hrefs, URI templates, embedded resources, and affordances if present.

Example with MockMvc:

~~~java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
~~~

For extension relations using full URIs, `ObjectMapper` can be used to read JSON into a `JsonNode` and access the exact relation key. For URI templates, verify both `templated: true` and the required variables. For action links, verify that the link only appears when business conditions allow it.

In addition to checking hrefs, call the target endpoints in integration tests to confirm that links actually navigate to real resources. Avoid relying on absolute hosts or ports if the test environment uses dynamic configuration.

## 10. Performance and maintainability

Every link must be created, added to the representation, and serialized. For a single resource, the cost is usually small; for large collections, the number of links grows with the number of items and the number of relations generated per item.

Some practical principles:

- Use pagination to limit the number of items in a response.
- Only generate relationship and action links that are meaningful for the current resource.
- Avoid creating the same link multiple times during model assembly.
- Prepare related IDs and states in the service layer, avoiding N+1 queries in assemblers.
- Measure CPU, allocations, query counts, JSON size, and serialization time before optimizing.
- Be cautious when caching links or representations that depend on host, request, tenant, user, permissions, or resource state.

Do not remove important links just to reduce response size. Identify redundant links or excessive item counts, and compare performance before and after using representative data.

## 11. Evolving API contracts

Relations are part of the contract that clients use to discover server capabilities. When evolving an API:

1. Preserve the semantics of already published relations.
2. Use stable URI relations for extension relationships.
3. New relations may be added in a backwards-compatible way if older clients can ignore unknown relations.
4. Avoid deleting or repurposing relations that clients actively use.
5. Keep hrefs accurate with deployment configuration, context paths, and reverse proxies.
6. Update documentation and tests when changing media types, URI templates, or affordances.

Adding links is generally an additive change, but does not automatically guarantee compatibility. If clients rely on a specific relation or data shape, preserve that contract or provide a clear migration path.

## 12. Quick Selection Map

| Need | Component to consider |
|---|---|
| Single resource with links | `EntityModel<T>` |
| Resource collection | `CollectionModel<T>` |
| Paginated collection | `PagedModel<T>` and `PagedResourcesAssembler` |
| Attaching links to existing data | `RepresentationModelAssembler` |
| Building links from controller mappings | `linkTo(methodOn(...))` |
| Standard relationships | `IanaLinkRelations` |
| Custom business relationships | `LinkRelation` with a stable URI |
| Parameters not known ahead of time | URI template |
| Describing available actions | Affordances and supporting media types |
| Hypermedia JSON | HAL and `application/hal+json` |
| Verifying relations and hrefs | MockMvc, JsonPath, or Jackson |
| Controlling large responses | Pagination and performance measurement |

## 13. Comprehensive Exercise

A retail API manages products and orders. Sketch the representations for both resource types:

- A product has `self`, a link to its category, and a `search` link to find similar products.
- An order has `self`, a link to its customer, a link to its line items, and a cancel affordance if status permits.

In your design, answer:

1. Will you use `EntityModel`, `CollectionModel`, or `PagedModel` at each endpoint?
2. Which relations are already in IANA and which ones need to be defined as URIs?
3. Which links require URI templates?
4. What data will the assembler obtain from the service to avoid N+1 queries?
5. How will HAL JSON represent the links and collections?
6. What assertions are needed in MockMvc to protect the contract?
7. When a controller mapping changes, how can clients continue navigating?

A good design lets clients discover resources and actions from relations, while the server manages mapping those relations to actual endpoints.

## Conclusion

Spring HATEOAS bridges domain data with navigable representations. `EntityModel`, `CollectionModel`, and `PagedModel` define data shapes; `Link` and relations describe destinations; assemblers centralize model creation rules; affordances describe actions; HAL turns representations into hypermedia JSON for clients to discover and consume.

When designing APIs, keep relations stable, build hrefs from mappings, choose appropriate media types, paginate large collections, test hypermedia contracts, and enforce authorization at target endpoints. These principles help make REST APIs easy to navigate and evolve with minimal client coupling to internal URL structures.

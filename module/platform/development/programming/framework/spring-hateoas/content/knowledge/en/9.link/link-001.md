# What is a Link?

In a REST API with hypermedia, a resource not only returns data but can also point to related resources and next navigation paths. Spring HATEOAS represents these relationships using a Link. Each link provides a target URI along with a relation that describes the meaning of the relationship between the current resource and the target resource.

For example, an order response might contain a `self` link pointing to the order itself, a `customer` link leading to the customer, an `items` link to view line items, and a `cancel` link when the cancel action is available. The client reads the relation to understand what the link means and follows the `href` to navigate.

This lesson introduces the Link concept, the structure of `href` and relation, common metadata, standard and custom relations, how to create a Link with Spring HATEOAS, how to attach links to a representation model, and the limitations to understand when designing a hypermedia contract.

## 1. What is a Link in hypermedia?

A link is a published relationship from one resource to a target. In a hypermedia representation, links help the client discover the API from the current response instead of having to know every URL in advance.

A basic link has two components:

- **href**: the URI of the resource or target that the client can access.
- **rel (relation)**: the relation name describing the meaning of the link with respect to the current resource.

For example, an order resource has links:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "customer": {
      "href": "/customers/CUS-7"
    },
    "items": {
      "href": "/orders/ORD-42/items"
    }
  }
}
~~~

In the example:

- `self` points to order ORD-42 itself.
- `customer` indicates the related customer resource.
- `items` indicates the collection of line items of the order.

The client does not need to concatenate the string `"/orders/"` with the order ID or guess the customer endpoint. It reads the relation and follows the `href` provided by the server.

A link is not business data such as status, total amount, or customer name. It is navigation information and relationships between resources. A response can contain both data and links, but the two parts have different roles.

## 2. Two core components: href and rel

### 2.1. href identifies the target

`href` is the URI that the client can use to access the link target. A URI can be:

- Absolute URI, for example https://api.example.com/orders/ORD-42.
- Relative URI, for example /orders/ORD-42.
- URI template, for example /orders{?status,page,size}.

An absolute URI includes scheme and authority; a relative URI is resolved against the base URI of the response or client context. Both can appear in an API, depending on implementation and server configuration.

Do not assume every link is always an absolute URL. An application may use relative URIs, a context path, or a reverse proxy. The client needs to handle URIs according to standards and the response context rather than concatenating strings manually.

### 2.2. rel describes the meaning of the relationship

A relation tells what the link means for the resource being represented. For example:

| Relation | Common meaning |
|---|---|
| self | The current resource |
| collection | The collection containing the resource |
| item | An element of the collection |
| next | The next page or slice of results |
| prev | The previous page or slice of results |
| first | The first page |
| last | The last page |
| profile | A document describing the resource profile |
| describedby | A document describing the resource or related target |
| customer | A business relationship defined by the API |
| cancel | A cancel action published by the API |

Standard relations are registered in the IANA Link Relation Types. An API can also use extension relations tailored to the business domain. Custom relations need stable, meaningful names and should be documented in the API contract so clients can understand them consistently.

A relation is not a Java method name or an endpoint name. For example, the `customer` relation might lead to /customers/CUS-7 today and a different URI in a future deployment version. The client relies on the `customer` meaning to find the link, not on the path structure.

## 3. Standard relations and custom relations

Spring HATEOAS provides IanaLinkRelations for standard relations. Using constants instead of string literals helps avoid typos and clarifies meaning:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of(
    "/orders/ORD-42",
    IanaLinkRelations.SELF
);

Link next = Link.of(
    "/orders?page=2",
    IanaLinkRelations.NEXT
);
~~~

Some commonly used standard relations include SELF, COLLECTION, ITEM, NEXT, PREV, FIRST, LAST, PROFILE, and DESCRIBEDBY. The list of constants may depend on the Spring HATEOAS version; check the API of the version your project is using.

When an API needs its own domain-specific relation, a custom name can be used:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link customer = Link.of(
    "/customers/CUS-7",
    LinkRelation.of("customer")
);

Link cancel = Link.of(
    "/orders/ORD-42/cancellation",
    LinkRelation.of("cancel")
);
~~~

Custom relations must express a meaning understandable from the client's perspective. Choose names based on business concepts and keep them stable across implementation changes.

If an extension relation needs to be globally identifiable, a URI relation can be used according to Web Linking conventions. In HAL, CURIEs can help shorten long relation URIs into a compact relation form. A CURIE is a mechanism for mapping a short name to a URI; it does not replace the link's `href`.

## 4. Common Link metadata

Besides `href` and `rel`, a link can carry additional metadata. Depending on the hypermedia format, these attributes help the client learn more about the target or how to use the link.

| Metadata | Meaning |
|---|---|
| title | Short label or description for the link |
| type | Expected media type of the target resource |
| hreflang | Language of the target resource |
| deprecation | URI describing information about the relation or link being marked deprecated |
| name | Name distinguishing a link when multiple links share the same relation |
| profile | URI referencing a profile that describes the resource semantics |
| templated | Indicates that `href` is a URI template requiring variable substitution |

HAL example:

~~~json
{
  "_links": {
    "manual": {
      "href": "/docs/orders",
      "title": "Order guide",
      "type": "text/html",
      "hreflang": "en"
    },
    "search": {
      "href": "/orders{?status,page,size}",
      "templated": true
    }
  }
}
~~~

`title` is useful for UIs displaying the link. `type` informs the client of the expected media type of the target, though it does not guarantee the server will always return that exact format. `hreflang` describes the language of the related resource. `templated` indicates the client needs to expand the URI template with appropriate variables before sending the request.

Metadata helps clarify the contract, but it does not replace reading the actual response or handling HTTP errors. The link target can still change state or become inaccessible when the client follows the link.

## 5. Creating a Link with Spring HATEOAS

Spring HATEOAS provides the `org.springframework.hateoas.Link` class to model links. You can create a Link directly from a URI and a relation:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.IanaLinkRelations;

Link self = Link.of(
    "/orders/ORD-42",
    IanaLinkRelations.SELF
);

Link customer = Link.of(
    "/customers/CUS-7",
    "customer"
);
~~~

You can create a Link first and then set the relation:

~~~java
Link cancel = Link.of("/orders/ORD-42/cancellation")
    .withRel("cancel");
~~~

Spring HATEOAS provides Link transformation methods such as `withRel(...)`, `withSelfRel()`, `withTitle(...)`, `withType(...)`, `withHreflang(...)`, `withDeprecation(...)`, `withName(...)`, and `withProfile(...)`. These methods return a Link with updated metadata, so they can be used in a fluent style.

Example:

~~~java
Link documentation = Link.of("/docs/orders")
    .withRel("describedby")
    .withTitle("Order API documentation")
    .withType("text/html")
    .withHreflang("en");
~~~

`Link` is a value object used in representations. After creation, use the returned result from the `with...` methods when you need to keep the version of the link with added metadata.

## 6. Building URIs from controller mappings

In a Spring MVC application, you should use `WebMvcLinkBuilder` to build links from controller mappings. This reduces reliance on manually written URL strings.

Controller example:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        // Return order representation
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        // Return order collection
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        // Perform order cancellation
    }
}
~~~

Creating `self` and `orders` links:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();

Link orders = linkTo(
    methodOn(OrderController.class).all()
).withRel("orders");
~~~

Creating a `cancel` link:

~~~java
Link cancel = linkTo(
    methodOn(OrderController.class).cancel(orderId)
).withRel("cancel");
~~~

`methodOn(...)` creates a proxy controller invocation so Spring HATEOAS can read the mapping metadata and URI parameters. It does not execute the handler's business logic. `linkTo(...)` uses that mapping information to create a URI builder; `withSelfRel()` or `withRel(...)` specifies the relation.

If a mapping changes from `/orders/{id}` to a different structure, links generated from controller mappings can follow that change without having to update every manually written URL string.

For Spring WebFlux, use `WebFluxLinkBuilder` and build links within the reactive pipeline. Do not use `WebMvcLinkBuilder` in a WebFlux application just because the API name looks similar.

## 7. Attaching Links to a representation model

Links are typically attached to a class extending `RepresentationModel`, such as `EntityModel` or a custom model.

Example with `EntityModel`:

~~~java
OrderRepresentation body = new OrderRepresentation(
    order.getId(),
    order.getStatus(),
    order.getTotal()
);

EntityModel<OrderRepresentation> model = EntityModel.of(
    body,
    self,
    orders
);

if (order.canCancel()) {
    model.add(cancel);
}
~~~

`EntityModel` holds the `OrderRepresentation` content and the links. With a custom model:

~~~java
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;

    public OrderModel(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
~~~

Links can be added:

~~~java
OrderModel model = new OrderModel(order.getId(), order.getStatus());

model.add(self);
model.add(orders);

if (order.canCancel()) {
    model.add(cancel);
}
~~~

Links can be added when creating the model or afterward using `add(...)`. A resource usually has one `self` link; it can have multiple links with different relations. When there are multiple links with the same relation, set `name` or use a structure appropriate for the media type if the contract needs to distinguish them.

## 8. Links in HAL JSON

HAL is a hypermedia format supported by Spring HATEOAS. In HAL JSON, links are represented under the `_links` property.

Example:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "orders": {
      "href": "/orders"
    },
    "customer": {
      "href": "/customers/CUS-7"
    },
    "cancel": {
      "href": "/orders/ORD-42/cancellation"
    }
  }
}
~~~

Clients can look up links by relation:

- Read `_links.self.href` to determine the order's URI.
- Read `_links.customer.href` to access the customer.
- Read `_links.cancel.href` if the cancel action is published.

If the controller produces HAL JSON, clients can send `Accept: application/hal+json`. Spring HATEOAS and the message converter will serialize the representation model into the corresponding format.

HAL also supports URI templates. For example, a `search` relation can provide an `href` such as `/orders{?status,page,size}` along with the `templated: true` property. The client needs to expand the template with appropriate query variables before calling the endpoint.

## 9. Links and available actions

A basic link describes a relation and a target URI. It does not by itself fully describe the HTTP method, request body, input schema, or all conditions for executing the operation.

For example, the `cancel` relation indicates that the server publishes a cancellation path. However, from `href` and `rel` alone, the client cannot always determine with certainty whether the operation requires POST or PATCH or which fields must be sent in the request body.

If richer operation descriptions are needed, Spring HATEOAS provides the affordance mechanism. Affordances add information about operations that can be performed on a link and can be rendered by supporting media types, such as HAL-FORMS.

Even with affordances, the server must still re-check permissions and business conditions when receiving a request. A link only reflects the capability advertised at the time the response was generated; the client may be holding a stale response.

For example, the assembler only adds `cancel` when the current state permits it:

~~~java
if (order.canCancel()) {
    model.add(
        linkTo(methodOn(OrderController.class).cancel(order.getId()))
            .withRel("cancel")
    );
}
~~~

The `cancel` endpoint still needs to re-verify the state and permissions before modifying the order. The presence of a link is not an authorization to execute.

## 10. Link and HTTP Link header

It is important to distinguish the Spring HATEOAS `Link` model from the HTTP `Link` header.

- Spring HATEOAS `Link` is a Java object used to build hypermedia representations.
- The HTTP `Link` header is an HTTP message header, defined in Web Linking, with its own syntax for conveying link relationships at the header level.
- HAL JSON typically represents links in the body under `_links`.

Both express relationships between a resource and a target, but their transmission location and consumption differ. Using Spring HATEOAS `Link` in an application does not mean the response automatically emits an HTTP `Link` header. If the contract requires the header, the application must configure or construct the corresponding header explicitly.

## 11. Designing stable relations

A relation is part of the public contract. Clients can rely on the relation to find the right link even when the URI changes.

Some principles:

1. Choose relations based on business semantics or appropriate IANA standards.
2. Keep relation spelling consistent across responses and API versions.
3. Do not use Java method names, class names, or database table names as relations if they do not reflect API semantics.
4. Do not require clients to construct URLs from resource IDs.
5. Only publish action links when the action can actually be considered in the current context.
6. Document custom relations in the API documentation, especially when multiple independent clients need to understand them.
7. When an old relation needs to be replaced, have a clear migration plan and deprecation information.

For example, the `orders` relation can remain stable while the collection URI changes. The client simply looks up the `orders` relation from the current response and follows the new `href`.

## 12. Testing Links

Hypermedia tests should verify both the relation and the `href`. With Spring MVC, `MockMvc` can verify the HAL JSON structure:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
~~~

If the order cannot be canceled, verify that the `cancel` link does not appear:

~~~java
mockMvc.perform(get("/orders/{id}", deliveredOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

You can test the `Link` object directly:

~~~java
Link link = Link.of("/orders/ORD-42", IanaLinkRelations.SELF);

assertThat(link.getHref()).isEqualTo("/orders/ORD-42");
assertThat(link.getRel()).isEqualTo(IanaLinkRelations.SELF);
~~~

Prefer checking the relation and the meaningful part of the URI instead of hardcoding the absolute host in all tests. Host, scheme, context path, or reverse proxy may vary across environments. For template links, check both `href` and the `templated` attribute.

## 13. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Providing only `href` without a meaningful relation | Client struggles to understand what resource type or relationship the link points to | Choose a clear relation |
| Using unstable custom relations | Clients depend on naming that changes frequently | Treat relations as part of the API contract |
| Concatenating URL strings on the client | Client becomes coupled to endpoint structure | Follow the `href` provided by the server |
| Assuming a `cancel` link describes the HTTP method | Client may call the wrong method or omit the request body | Use an appropriate contract or affordances |
| Treating link publication as authorization | Stale or forged requests may be sent | Re-check permissions and state at the endpoint |
| Using `WebMvcLinkBuilder` for WebFlux | Incompatible with the reactive stack's request context | Use `WebFluxLinkBuilder` |
| Assuming a `Link` object automatically emits an HTTP `Link` header | Expected header contract is not produced | Configure the header separately if needed |
| Not testing optional links | Response may advertise actions in the wrong state | Test both presence and absence of links |

## 14. Link creation workflow

When designing a hypermedia representation, you can follow this sequence:

1. Identify the current resource and related resources or actions.
2. Choose standard relations or meaningful custom relations.
3. Build `href` from controller mappings or an appropriate URI builder.
4. Add metadata such as `title`, `type`, `hreflang`, or `deprecation` when required by the contract.
5. Attach links to `RepresentationModel`, `EntityModel`, or `CollectionModel`.
6. Publish optional links only when the current state and permissions allow.
7. Use affordances if clients need operation descriptions more detailed than `href` and relation.
8. Test relations, `href`, metadata, and cases where links are unavailable.

Links are the navigation foundation of a hypermedia API. When relations express clear semantics and `href` values are generated from server configuration, clients can discover resources from the response without depending on internal URL structures. Combining `Link` with representation models and affordances enables the API to publish relationships and actions under an evolvable contract.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Web Linking – RFC 8288](https://www.rfc-editor.org/rfc/rfc8288)
- [URI Template – RFC 6570](https://www.rfc-editor.org/rfc/rfc6570)

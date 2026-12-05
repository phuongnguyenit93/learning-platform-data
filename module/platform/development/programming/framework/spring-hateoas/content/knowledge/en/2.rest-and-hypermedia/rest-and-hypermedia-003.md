# Uniform Interface

The uniform interface is one of the four core constraints of the REST architecture. It defines how clients identify resources, exchange representations, understand HTTP messages, and discover the application's next steps. As a result, clients can work with an API through a stable set of rules without needing to know how the server organizes its controllers, services, or database.

Spring HATEOAS provides data types and utilities to bring hypermedia into Spring MVC resource representations. The library helps generate links from controller mappings, attach links to resources, and output representations in formats such as HAL. However, merely adding the library or adding a links field to JSON is not enough for an API to conform to REST: the remaining constraints of the uniform interface must still be designed properly.

After this lesson, you will be able to:

- Explain the four components of the uniform interface constraint in REST.
- Distinguish between a resource, a resource representation, and an HTTP operation.
- Use RepresentationModel, EntityModel, CollectionModel, and RepresentationModelAssembler to build hypermedia representations.
- Generate links from controller mappings and understand the HAL structure.
- Design stable link relations so clients can adapt when the API evolves.
- Test links and state-dependent action availability with MockMvc.

## 1. Why does REST need a uniform interface?

Imagine an order management application. The client needs to view an order, cancel an order, or open the order list. If the API only provides paths that the client must memorize, the client might end up writing logic like this:

~~~java
if (order.getStatus().equals("PENDING")) {
    httpClient.post("/api/orders/" + order.getId() + "/cancel");
}
~~~

The code above depends on two internal API details: the URI structure and the rule for inferring an action from the status. If the server changes the cancellation path, older clients must be updated and re-released. If the condition allowing cancellation changes, the client-side logic may no longer be valid.

An API with a uniform interface describes resources and currently available capabilities through a consistent protocol. The client starts from a known URI, reads the returned representation, and then uses links with appropriate semantic relations to proceed. The server can change its internal routing without forcing clients to know that structure, as long as the external contract is preserved.

Uniform interface does not mean every endpoint must have the exact same JSON shape or every operation must use a single URI. It means interactions follow the same HTTP rules and resource representations carry clear semantics.

## 2. The four components of the uniform interface

According to the REST model, this constraint consists of four interrelated components.

### 2.1. Resource identification via URI

Each resource is identified by an identifier, usually a URI. For example:

- /orders/42 identifies an order.
- /orders identifies the collection of orders.
- /customers/17 identifies a customer.

A URI identifies a resource; it does not necessarily describe how the server stores the resource or the name of a Java method. The same resource can be represented in multiple formats depending on content negotiation.

HTTP methods express the intent of interacting with a resource:

| Method | Common meaning |
|---|---|
| GET | Read the current representation; does not request a state change |
| POST | Submit data for processing or create a subordinate resource under the target resource |
| PUT | Replace the representation of the resource at the target URI |
| PATCH | Apply a partial modification to the resource |
| DELETE | Request deletion of the resource |

Do not encode actions into URI names in a way that creates a separate endpoint for every read operation. For example, GET /orders/42 is appropriate for reading an order; POST /orders/42/cancellation can represent a request to create a cancellation event or resource. Choosing URIs and methods should accurately reflect both business and HTTP semantics.

### 2.2. Manipulation of resources through representations

Clients exchange representations of resources rather than accessing internal server objects directly. A representation can contain JSON, XML, or a hypermedia format.

For example, an order can be represented as follows:

~~~json
{
  "id": "42",
  "status": "PENDING",
  "total": 125000
}
~~~

The client sends a representation or a partial representation to the server when performing an update operation. The server validates the payload, applies business rules, and returns an appropriate status code along with a representation or headers.

A representation is not synonymous with a database entity. The API should have dedicated DTOs or representation models to control exposed data, avoid accidentally leaking internal fields, and prevent persistence structures from becoming the client contract.

For operations at risk of concurrent overwrites, HTTP also provides conditional mechanisms such as ETag combined with If-Match. The client sends the version it read; the server only accepts the update if the resource is still at the matching version. This mechanism complements representations and helps prevent updates based on stale data.

### 2.3. Self-descriptive messages

An HTTP message needs to carry enough information for the recipient to understand how to process it without relying on out-of-band context. Important elements include:

- The request method indicates the client's intent.
- The URI identifies the target resource.
- Content-Type describes the format of the body being sent.
- Accept indicates the response formats the client can handle.
- The status code describes the outcome at the protocol level.
- Headers such as Location, ETag, Cache-Control, and authentication headers provide additional semantics.

For example, the server returns 201 Created when a new resource is successfully created and can send a Location header pointing to the newly created resource. For a valid request with no response body, 204 No Content may be appropriate. Clients should rely on status codes and headers per the HTTP contract, rather than checking only a custom field inside JSON.

### 2.4. Hypermedia as the engine of application state (HATEOAS)

HATEOAS is the component that directly connects the uniform interface with Spring HATEOAS. The server includes links with semantic relations in the representation. The client uses those links to discover resources or transition to the next state.

For example, when an order is in the PENDING state, the representation can provide self and cancel links. After the order is shipped, the cancel link may disappear and a receipt link may appear. The client does not need to deduce the URI of each action from an ID or status.

A link typically has two important parts:

- href: the URI the client can access.
- rel: the relation describing the link's meaning relative to the current resource, such as self, next, collection, or cancel.

Link relations are part of the contract. Clients should rely on rel to understand the link's role, then access href. Clients should not parse the href string to extract IDs or manually append path segments.

Two ideas must be kept distinct: links help clients discover available capabilities; the server must still check access permissions and business conditions when receiving a request. Knowing an href does not mean the client is authorized to perform the action.

## 3. How does Spring HATEOAS represent the uniform interface?

Spring HATEOAS adds hypermedia modeling to Spring applications. In a Spring Boot application, you can add the spring-boot-starter-hateoas dependency and let Spring Boot manage compatible versions through the project's dependency management.

Commonly used data types:

| Type | Role |
|---|---|
| RepresentationModel | Base class enabling a representation to carry links |
| EntityModel<T> | Wraps a single representation object together with links |
| CollectionModel<T> | Wraps a collection of representations together with collection links |
| PagedModel<T> | Represents a paginated collection and pagination metadata |
| Link | Describes a URI together with its relation |
| RepresentationModelAssembler<T, D> | Converts a domain object or DTO into a hypermedia representation |

EntityModel is not required to wrap a JPA entity. In practical design, you should pass a DTO or a curated representation type so the API controls exposed data.

### 3.1. Creating links from controller mappings

Spring HATEOAS provides WebMvcLinkBuilder with two commonly used methods:

- linkTo(...) resolves the path based on Spring MVC mappings.
- methodOn(...) creates a proxy invocation to the controller method so Spring HATEOAS can analyze the mapping and parameters.

For example, instead of concatenating URI strings manually, you can create a self link like this:

~~~java
linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
~~~

This approach ensures paths are generated from controller mappings. When a mapping changes, the link is derived from the new mapping metadata, reducing the risk of paths in representations drifting from actual endpoints.

Calling methodOn does not execute the controller's business logic. It is used purely to describe the method and arguments for constructing the URI.

### 3.2. Example: building an order representation

Suppose the application has domain types Order and OrderService. The query, state-checking, and update methods below are illustrative application methods; replace them with your actual domain model.

First, define the DTO exposed through the API:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

The assembler is responsible for converting an Order into an EntityModel. Link creation is centralized here so every place returning an order follows the same rules:

~~~java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        UUID id = order.getId();

        EntityModel<OrderRepresentation> model = EntityModel.of(
            new OrderRepresentation(
                id,
                order.getStatus().name(),
                order.getTotal()
            ),
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );

        if (order.canBeCancelled()) {
            model.add(
                linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel")
            );
        }

        model.add(
            linkTo(methodOn(OrderController.class).all())
                .withRel("orders")
        );

        return model;
    }
}
~~~

The key point lies in the condition for adding the cancel link. The assembler only advertises the action when the current state permits that action according to domain rules. If the order has already been shipped or canceled, this link will not appear.

The controller can directly return the hypermedia models:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(service.getRequired(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

Main imports for the example:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

Several points to note:

1. The one method returns an EntityModel instead of a plain DTO. This wrapper holds the order data and links in a single representation.
2. The all method returns a CollectionModel so the collection can include a self link, pagination, or other navigation links.
3. The assembler keeps conversion and link-building logic in one place, allowing the controller to focus on request coordination.
4. The cancel method still validates business conditions in the service. The fact that the assembler emitted a cancel link does not replace this check.
5. In larger systems, use a dedicated assembler for each resource type or group of representations sharing the same rules.

### 3.3. Organizing link relations

Relation names should be stable and meaningful to clients. Several common relations are already standardized, such as self, next, prev, first, last, and collection. When a standard relation expresses the right meaning, prefer using it.

Domain-specific relations such as cancel, approve, or submit can be used as custom relations. For widely published APIs or APIs with multiple client teams, define clear semantic documentation for these relations. Relation URIs or CURIEs can be used to avoid naming collisions and provide a way to look up definitions.

Do not use a single rel for different meanings depending on the endpoint. If the cancel rel is used to cancel an order in one place, clients must be able to rely on that same semantics across all related representations.

## 4. HAL: a widely used hypermedia representation format

HAL (Hypertext Application Language) is a JSON format for resources with links. HAL defines several standard fields:

- _links contains the resource's links.
- _embedded contains embedded resources.
- self is typically the link to the current resource.

An order representation can be serialized in the following form:

~~~json
{
  "id": "42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    }
  }
}
~~~

When an order can no longer be canceled, the server can return the same resource without the cancel link. A HAL client can look for the cancel relation in _links to decide whether to display the cancel action.

For collections, HAL can place items inside _embedded and navigation links in _links. The relation name used as the key inside _embedded depends on the application's relation configuration, so clients should rely on the published relation contract rather than guessing key names from Java class names.

Clients can request HAL using a header:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
~~~

The server responds with the appropriate Content-Type, typically application/hal+json. In Spring Boot, the HATEOAS starter provides configuration supporting hypermedia and HAL. Check the application's content negotiation configuration if the API returns plain JSON or does not match the Accept header.

HAL expresses href and rel very well, but a simple link does not fully describe every detail of an operation. For instance, looking only at a cancel link, the client cannot tell for certain whether the operation requires POST, whether a body is needed, or which payload fields are expected.

## 5. Affordances: describing how to perform actions

Affordances extend the metadata attached to a link to describe the operations a resource supports. Depending on the hypermedia format, this metadata can describe the HTTP method, content type, operation name, or input payload structure.

For example, in addition to advertising a link to update a shipping address, the server can describe that the operation uses PATCH and requires an input representation with address fields. Clients can use this metadata to build UI forms or send appropriate requests without hardcoding every operation detail in the client application.

Spring HATEOAS supports building affordances through the Affordances API and serializing these descriptions in formats that support them, such as HAL-FORMS. When choosing to use affordances, verify clearly whether target clients understand that format. If clients only support basic HAL, publish supplementary API documentation or contracts for HTTP methods and input payloads.

Affordances do not replace documentation for business rules. They describe how to interact at the protocol and payload level; the server must still authenticate, authorize, and validate state when handling requests.

## 6. Designing evolvable APIs

The uniform interface and hypermedia reduce client coupling to URI structures, but only when relations and semantics are kept stable.

### 6.1. Clients follow links instead of constructing URIs

Clients should start from a published entry point, read rel and href in the response, and follow the needed links. Clients should not concatenate /orders/ with an ID, construct /cancellation manually, or rely on the position of a field in JSON to guess endpoints.

When the server changes a mapping from /orders/{id}/cancellation to another URI, the server can update href in the representation. Clients continue working if they look up the cancel relation and do not depend on the old URI string.

### 6.2. Preserve relation semantics

New relations can be added to provide new capabilities. Older clients should ignore relations they do not understand. Conversely, do not silently change the meaning of an existing relation. If cancel previously meant requesting order cancellation and later means deleting the order, clients may execute the wrong action even though the URI remains valid.

When breaking changes are needed, publish a new contract using an appropriate versioning strategy or media type with a clear migration path.

### 6.3. Links reflect current state

The set of links can change depending on resource state, user permissions, or business conditions. A PENDING order may include cancel; a SHIPPED order may omit cancel. Clients should handle both the presence and absence of links.

Do not treat the absence of a link as the sole security mechanism. A user can send requests directly, use an outdated client, or replay a saved URL. The server must check permissions and state on every request, returning an appropriate status code if the operation is not allowed.

### 6.4. Do not advertise misleading links

Each link should help the client answer a specific question: what resource is this, where can I navigate next, or what action can I perform? Avoid adding excessive unrelated links to every representation. A purposeful set of links makes discovery easier for clients and reduces ambiguity in the contract.

If the API runs behind a reverse proxy or gateway, configure Spring so that external URIs are generated accurately. Links generated with an incorrect internal host, scheme, or context path can prevent clients from reaching endpoints even when internal controller mappings work.

## 7. Testing hypermedia with MockMvc

Controller tests should not only assert status codes or a few data fields. For hypermedia APIs, verify link relations, href values, media types, and that links appear accurately according to resource state.

The example below assumes the service is mocked to return a pending order. The pendingOrder(id) fixture is the application's test data helper:

~~~java
@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    OrderService service;

    @Test
    void includesCancelLinkForPendingOrder() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.getRequired(id)).willReturn(pendingOrder(id));

        mvc.perform(get("/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/orders/" + id)))
            .andExpect(jsonPath("$._links.cancel.href").exists());
    }
}
~~~

Common imports in the test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

For a completed order, verify that the cancel link is not present:

~~~java
.andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

In addition to the assertions above, include tests for the following:

- Collections return a self link and required navigation links.
- Links are generated accurately when the controller uses a context path or nested mappings.
- Content negotiation returns the exact media type requested by the client.
- A request attempting an invalid action receives an appropriate status code, even when the client submits the URI directly without a link.
- Relations remain stable across internal mapping changes.
- Responses creating new resources return the appropriate status code and Location header.

MockMvc tests the integration between Spring MVC, the assembler, and response serialization within the test context. With gateway, proxy, or multi-instance setups, add tests in an integration environment to confirm public links are generated accurately.

## 8. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating URIs with strings in the assembler | Links can drift when mappings change | Use linkTo and methodOn |
| Returning persistence entities directly | API becomes unintentionally coupled to database schema | Use DTOs or dedicated representation types |
| Always emitting every link regardless of state | Clients see unavailable actions | Emit links based on state and appropriate permissions |
| Assuming having a link means the operation is allowed | Direct requests can bypass client assumptions | Always check permissions and business rules on the server |
| Using unstable or ambiguous rel names | Clients struggle to understand link meaning | Define relations and keep semantics stable long-term |
| Only asserting status codes in tests | Missing links or wrong hrefs go undetected | Assert _links, href, and media type as well |
| Treating HAL as the entire API contract | Operation methods or input payloads may remain unclear | Use affordances when appropriate and publish contract documentation |

## 9. Workflow for applying to an endpoint

When adding hypermedia to a resource, you can follow this sequence:

1. Identify the resource and its public URI.
2. Choose a DTO representing the data clients are allowed to see.
3. Determine valid HTTP operations and their corresponding business conditions.
4. Choose link relations, preferring standard relations where suitable and clearly defining custom relations.
5. Use an assembler to create EntityModel or CollectionModel along with the links.
6. Return the representation from the controller and verify content negotiation for HAL.
7. Test present links, absent links, href values, media types, and the outcomes of action requests.
8. Assess compatibility impact before changing URIs, relations, or representation structures.

## 10. Conclusion

The uniform interface creates a consistent interaction contract between client and server through URIs, HTTP methods, representations, self-descriptive messages, and hypermedia. Spring HATEOAS supports the hypermedia aspect with models like EntityModel, CollectionModel, Link, and RepresentationModelAssembler, while generating links from actual controller mappings.

When designed properly, clients can discover resources and actions through relations rather than depending on internal URI structures. This makes APIs easier to evolve, provided the server keeps contract semantics stable, returns accurate representations, and always enforces permission checks and business rules on the server side.

# Testing Embedded Resources

In Spring HATEOAS, an **embedded resource** is a related resource included inside the current representation. In HAL JSON, embedded resources typically reside under `_embedded`; navigation links reside under `_links`. An order collection response can embed orders under `_embedded.orders`, while each order still carries its own `self` link.

Testing embedded resources requires verifying more than whether the response is valid JSON. Tests must check the exact relation, item count, exposed data, per-item links, media type, and behavior when the collection is empty or the related resource is not embedded. This protects the hypermedia contract when DTOs, assemblers, relations, or serialization configurations change.

## How Do Embedded Resources Differ from Links?

HAL distinguishes embedded data from links to data:

| Component | HAL Location | Meaning | What Tests Should Verify |
| --- | --- | --- | --- |
| Embedded resource | `_embedded` | Related resource content included in the current response | Relation, data, and item structure |
| Link | `_links` | URI allowing clients to navigate or access the resource | Relation, `href`, and link properties such as `templated` if present |

For example, `_embedded.orders` can contain order data, with each element having `_links.self.href` so clients can access that specific order individually. If the response only has `_links.orders`, the server is only exposing a path to the collection; the collection's content has not been embedded in the current response.

Embedding resources reduces requests when clients need related data immediately, but increases response size and creates a representation snapshot as of the server's response time. Links are suitable when clients only need to know how to reach the related resource or when that data can be fetched on demand.

## Relations Determine Names in `_embedded`

Spring HATEOAS uses `@Relation` to define relation names for a representation type. `itemRelation` is the name for a single item; `collectionRelation` is the name for a collection when multiple items are embedded.

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
```

When a collection contains `EntityModel<OrderRepresentation>`, HAL can use `orders` as the relation name in `_embedded`:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "8f2c6b0e-3f17-4c84-ae6c-8c0a7c0a6a01",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "https://api.example.com/orders/8f2c6b0e-3f17-4c84-ae6c-8c0a7c0a6a01"
          }
        }
      }
    ]
  }
}
```

The name `orders` is part of the representation contract. Changing `collectionRelation` to `purchaseOrders` also changes the JSON path clients use from `$._embedded.orders` to `$._embedded.purchaseOrders`. Thus, testing relations catches contract changes early.

Do not confuse `@Relation` with `LinkRelation`. `@Relation` defines names used for embedded items and collections; `LinkRelation` defines the meaning of a link in `_links`. An API may use `orders` in `_embedded` while also having an `orders` or `self` link in `_links`, but the two locations serve different purposes.

## Preparing the Assembler and Collection Model

An assembler typically converts a domain object into an `EntityModel` and attaches links for each item:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation body = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        return EntityModel.of(body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());
    }
}
```

The controller uses the assembler to build the collection representation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(produces = "application/hal+json")
    CollectionModel<EntityModel<OrderRepresentation>> all() {
        List<EntityModel<OrderRepresentation>> items = orderService.findAll()
            .stream()
            .map(assembler::toModel)
            .collect(Collectors.toList());

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

`Order`, `OrderService`, and the domain types are components of the illustrative application. The example uses `Collectors.toList()` for compatibility with Java versions prior to `Stream.toList()`. `CollectionModel` represents the collection; each `EntityModel` holds data and its own self link. When serialized as HAL JSON, the collection relation is resolved from the representation type's relation metadata.

## Testing with MockMvc

With Spring MVC, MockMvc tests requests and responses through the Spring MVC infrastructure without starting a real HTTP server. An integration test can use `@SpringBootTest` with `@AutoConfigureMockMvc`; when using `@WebMvcTest`, provide mocks or beans for the service, assembler, and any dependencies the controller requires.

Example testing an embedded collection:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.hamcrest.Matchers.hasSize;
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
class OrderEmbeddedResourceTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void embedsOrdersWithTheirSelfLinks() throws Exception {
        mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._embedded.orders").isArray())
            .andExpect(jsonPath("$._embedded.orders", hasSize(2)))
            .andExpect(jsonPath("$._embedded.orders[0].id").exists())
            .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
                .value(endsWith("/orders/" + FIXTURE_ORDER_ID)))
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

`FIXTURE_ORDER_ID` is an order ID constant loaded in the test fixture; the application must ensure stable fixture ordering if asserting element `[0]`. If collection ordering is unspecified, match the element by ID with JsonPath or sort the test data instead of relying on arbitrary order.

This test verifies key points: the client requests HAL JSON, the server returns the matching media type, the `orders` relation exists under `_embedded`, the item count matches, and the item has a self link pointing to the item endpoint. Additional assertions can check specific data fields and collection-level links such as `search`, `create`, or `next` depending on the contract.

## Testing Relations and Exposed Content

Tests should assert relation names explicitly, because changing the `@Relation` annotation can prevent clients from finding embedded resources even though the data is still returned.

```java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.purchaseOrders").doesNotExist());
```

In real tests, keep only assertions matching the current contract (old or new relation). The example above illustrates that the API exposes `orders` and does not expose another name outside the contract.

Verify that the response contains only permitted public fields. For instance, if an entity has `internalCost`, `supplierSecret`, or internal audit fields, tests can verify those fields do not appear in embedded items:

```java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders[0].internalCost").doesNotExist())
    .andExpect(jsonPath("$._embedded.orders[0].supplierSecret").doesNotExist());
```

This tests the data contract and lowers the risk of accidentally serializing an entity directly. Note that a field's absence from the response does not replace authorization checks in the service or endpoint.

## Testing Nested Embedded Resources

A representation can embed related resources across multiple levels, such as an order with a customer or line items. When an API intentionally exposes that structure, tests should verify both the relations at each level and the required content.

Illustrative HAL response example:

```json
{
  "id": 42,
  "_embedded": {
    "customer": {
      "id": 7,
      "displayName": "Lan Nguyen"
    },
    "items": [
      { "productCode": "BK-01", "quantity": 2 }
    ]
  }
}
```

If the application adopts a nested structure like the one above, tests can assert:

```java
mockMvc.perform(get("/orders/42?projection=detail")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.customer.displayName")
        .value("Lan Nguyen"))
    .andExpect(jsonPath("$._embedded.items").isArray())
    .andExpect(jsonPath("$._embedded.items", hasSize(2)));
```

The JSON and test above merely illustrate a nested contract an application might choose. Spring HATEOAS does not automatically embed every JPA relationship just because an entity has associations; the application must explicitly build embedded representations and control depth and exposed data. If the API only provides a `customer` link in `_links`, the right test must assert `_links.customer.href` rather than looking for data under `_embedded.customer`.

## Testing Optional Resources and Empty Collections

Related resources are not always embedded. This may happen because the relationship does not exist, permissions forbid access, the projection does not request it, or the API exposes only a link. Tests must reflect the endpoint's contract:

```java
mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.customer").doesNotExist());
```

If the API does not embed the customer in this case, tests can assert that the embedded relation is absent. If the API still exposes a link to the customer, check the link separately:

```java
mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.customer.href").exists());
```

An empty collection is still a resource. The response can retain `self`, `search`, and `create` links even with no elements. How the serializer represents an empty collection can vary by configuration and model type; do not assume `_embedded.orders` is always an empty array unless the contract or serializer guarantees it. Check collection-level links and assert empty content according to the actual format the application exposes.

## Testing with WebTestClient for WebFlux

If controllers use Spring WebFlux, `WebTestClient` is the right testing tool. It can bind directly to the application or test slice and verify HAL responses without writing MockMvc-based tests.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveOrderEmbeddedResourceTests {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void returnsEmbeddedOrders() {
        webTestClient.get()
            .uri("/orders")
            .accept(MediaTypes.HAL_JSON)
            .exchange()
            .expectStatus().isOk()
            .expectHeader().contentTypeCompatibleWith(MediaTypes.HAL_JSON)
            .expectBody()
            .jsonPath("$._embedded.orders").isArray()
            .jsonPath("$._embedded.orders[0]._links.self.href").exists();
    }
}
```

This example applies to a WebFlux application with test client configuration and a fixture containing at least one order. Use MockMvc for MVC controllers and WebTestClient for WebFlux controllers. Do not mix the two testing mechanisms when the goal is verifying the application's actual HTTP stack.

## Testing Content Negotiation and Media Types

Embedded resources are part of the representation, and serialization depends on the media type. A client may send `Accept: application/hal+json`; the server must return a compatible media type and HAL structure. If an endpoint supports multiple media types, test each format separately because a plain JSON response does not have HAL-structured `_embedded` or `_links`.

Checks to verify:

- `Content-Type` is compatible with `application/hal+json` when the client requests HAL.
- Relation names in `_embedded` match `@Relation` or the relation provider configuration.
- Links inside each embedded resource are serialized under `_links`.
- Nested embedded resources appear only when the API intentionally exposes them.
- Clients do not receive internal domain fields or unauthorized data.

If a test returns `406 Not Acceptable`, inspect the endpoint's `produces` attribute, Spring HATEOAS dependencies/configuration, and the `Accept` header. If the response returns plain JSON, inspect message converters and the actual media type rather than simply adjusting JSONPath to match.

## Testing Contract Changes for Embedded Resources

Relation names and embedded structures are part of the API contract. Renaming `orders` to `purchaseOrders`, removing a field, or replacing a nested resource with a link may require clients to update how they read responses. Treat these changes as contract changes and guard them with tests.

A solid test suite should cover:

1. Multi-item collections: correct relation, count, data, and per-item self links.
2. Empty collections: valid collection links and body conforming to the empty-collection contract.
3. Optional embedded relations: with and without the related resource present.
4. Nested embeds: expected structure and published depth.
5. Media types: HAL JSON negotiated properly.
6. Security: responses never embed data outside the caller's permissions.
7. Serialization: links and relations appear properly in actual JSON output.

Avoid asserting an entire JSON response against a long snapshot string when property ordering is not meaningful. Use JSONPath to assert meaningful parts of the contract, and use snapshots only when the overall structure truly needs to be locked down.

## Common Mistakes When Testing Embedded Resources

- **Checking `_links` instead of `_embedded`:** a link only points to a resource; it does not prove content was embedded.
- **Using the wrong relation:** tests look for `$._embedded.order` while the published collection relation is `orders`.
- **Ignoring media types:** plain JSON responses lack the HAL structure tests expect.
- **Assuming element order:** tests index `[0]` even though the collection does not guarantee ordering.
- **Assuming empty collections always emit an array:** the serializer may omit `_embedded` when there are no elements.
- **Embedding too deeply:** tests force responses to carry the entire relationship tree, increasing coupling and payload size.
- **Not checking sensitive fields:** serializing entities directly can leak internal data.
- **Testing only the assembler:** unit-testing an assembler does not verify that processors, message converters, and the HAL serializer work together in an HTTP response.

Testing embedded resources in Spring HATEOAS must verify exact relations, embedded content, per-item links, and actual media types. Combining `@Relation`, clean assemblers, MockMvc or WebTestClient, and JSONPath helps safeguard the hypermedia contract as the domain model and resource organization evolve.

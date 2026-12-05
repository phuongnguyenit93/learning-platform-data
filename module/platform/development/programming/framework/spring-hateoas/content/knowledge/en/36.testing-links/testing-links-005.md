# Testing embedded resources in Spring HATEOAS

HAL represents embedded resources inside the _embedded property, while navigation links reside in _links. When an API returns a collection, clients typically read items from _embedded and follow each item's self link or association links to reach subsequent resources. Therefore, hypermedia testing needs to verify embedded data, relation names, nested structures, and accompanying links.

A response with 200 OK and _links.self can still be wrong if the collection relation is misnamed, items are missing, ordering is unstable, or an association that should be embedded only appears as a link. This lesson focuses on verifying HAL _embedded using Spring HATEOAS, MockMvc, and JSONPath, while distinguishing embedded resources from association links and ordinary nested JSON properties.

## 1. What is an embedded resource in HAL?

In HAL, _links holds links that can be followed, whereas _embedded holds representations of resources embedded directly inside the current response.

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-101",
        "status": "PENDING",
        "_links": {
          "self": { "href": "/orders/o-101" }
        }
      },
      {
        "id": "o-102",
        "status": "SHIPPED",
        "_links": {
          "self": { "href": "/orders/o-102" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" }
  }
}
~~~

_embedded.orders contains representations of individual orders. Each item has its own payload and may have its own _links. The outer _links.self points to the collection; the _links.self inside each item points to the corresponding order.

Embedded resources allow clients to receive a collection along with its items in a single response. Clients do not need to send an extra request per item just to fetch basic collection data.

## 2. Distinguishing _embedded, _links, and ordinary JSON properties

These three forms carry different meanings:

| Form | Example | Meaning |
| --- | --- | --- |
| Link association | _links.customer.href | Publishes the URI of the customer resource for client navigation. |
| Embedded association | _embedded.customer | Includes the customer representation in the current response. |
| Nested JSON property | customer.name | Ordinary nested data; does not automatically carry HAL relation semantics. |

Do not simply check that the string customer appears in the JSON and conclude that the association is embedded. Assert the exact path $._embedded.customer if the contract requires an embedded relation, or $._links.customer.href if the contract only requires a link.

A response can contain both a link and an embedded representation for the same relation. In that case, clients can read the data immediately from the response while still having a URI to fetch the full resource or navigate further.

## 3. Determining the relation of an embedded resource

Relation names in _embedded are part of the HAL contract. With Spring HATEOAS, you can explicitly specify item and collection relation names using @Relation:

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(UUID id, String status) {}
~~~

When OrderView is used as the content of an EntityModel inside a CollectionModel, the collection relation is used to name the embedded entry, which here is orders. Each item in the collection carries the order item relation in contexts where item relations are used.

Without explicit relation configuration, Spring HATEOAS uses LinkRelationProvider to infer relation names from the content type. The result may not match what clients expect if inference rules or pluralization configuration change. For public APIs, set relations explicitly and test the actual names.

## 4. Creating a CollectionModel with embedded items

A Spring MVC controller can return CollectionModel<EntityModel<OrderView>>. Each item is wrapped in an EntityModel to hold its payload and its own links:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        List<EntityModel<OrderView>> items = orderService.findAll().stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(
                items,
                linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }
}
~~~

Assembler for each item:

~~~java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel()
        );
    }
}
~~~

The example assumes the controller has a one(UUID id) method and the Order domain object has getId() and getStatus(). When the HAL serializer writes the CollectionModel, items are placed under _embedded.orders; the collection link appears under _links.self, while each item's links appear inside its respective object.

## 5. Testing embedded collections with MockMvc

HTTP tests verify that the controller, assembler, and Jackson HAL serializer work together properly. Example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderEmbeddedLinksTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void embedsOrdersWithTheirSelfLinks() throws Exception {
        mockMvc.perform(get("/orders")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._embedded.orders").isArray())
            .andExpect(jsonPath("$._embedded.orders.length()").value(2))
            .andExpect(jsonPath("$._embedded.orders[0].id").value("o-101"))
            .andExpect(jsonPath("$._embedded.orders[0].status").value("PENDING"))
            .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
                    .value(endsWith("/orders/o-101")))
            .andExpect(jsonPath("$._embedded.orders[1].id").value("o-102"))
            .andExpect(jsonPath("$._embedded.orders[1]._links.self.href")
                    .value(endsWith("/orders/o-102")))
            .andExpect(jsonPath("$._links.self.href").value(endsWith("/orders")));
    }
}
~~~

The test requires a fixture containing exactly two orders in a deterministic order. If using a test database, seed the data before the request; if mocking the service, configure findAll() to return the list in the expected order. Do not rely on natural database order when a query has no ORDER BY.

Key assertions verify that the orders relation exists, embedded items form an array, the item count is right, each item's payload is right, and each item's self link points to its corresponding resource.

## 6. Verifying the exact embedded relation name

If the API publishes the collection relation orders, the test should assert $._embedded.orders specifically. If the relation accidentally becomes orderList, order, or ordersView, the test will fail even though the response still contains data.

~~~java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").exists())
    .andExpect(jsonPath("$._embedded.orderList").doesNotExist());
~~~

Do not check relation names by searching for a substring across the entire response body. JSONPath targets the exact location and distinguishes _embedded.orders from an ordinary orders property in the payload.

If the API uses a custom LinkRelationProvider, CURIEs, or full relation URIs, write assertions matching the exact JSON produced by the serializer. Relations are part of the client contract and should be tested just like public fields.

## 7. Testing multiple embedded relations in the same response

A resource can embed multiple groups of resources. For example, a dashboard may include recent orders and alerts:

~~~json
{
  "_embedded": {
    "orders": [
      { "id": "o-101", "status": "PENDING" }
    ],
    "alerts": [
      { "id": "a-5", "message": "Payment required" }
    ]
  },
  "_links": {
    "self": { "href": "/dashboard" }
  }
}
~~~

Tests need to verify each relation independently:

~~~java
mockMvc.perform(get("/dashboard").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.alerts").isArray())
    .andExpect(jsonPath("$._embedded.orders.length()").value(1))
    .andExpect(jsonPath("$._embedded.alerts.length()").value(1))
    .andExpect(jsonPath("$._embedded.orders[0].id").value("o-101"))
    .andExpect(jsonPath("$._embedded.alerts[0].id").value("a-5"));
~~~

Do not assert only that _embedded exists. One relation may be missing while other relations still serialize properly. For each relation, verify its name, cardinality, item content, and related links.

## 8. Testing embedded associations vs. association links

Suppose each order is associated with a customer. An API might only advertise an association link:

~~~json
{
  "id": "o-101",
  "_links": {
    "self": { "href": "/orders/o-101" },
    "customer": { "href": "/orders/o-101/customer" }
  }
}
~~~

In this case, the customer is not embedded in _embedded. The right test is:

~~~java
mockMvc.perform(get("/orders/o-101").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._embedded.customer").doesNotExist());
~~~

If the contract requires the customer to be embedded, the response should have a structure like:

~~~json
{
  "id": "o-101",
  "_embedded": {
    "customer": {
      "id": "c-7",
      "name": "An Nguyen",
      "_links": {
        "self": { "href": "/customers/c-7" }
      }
    }
  },
  "_links": {
    "self": { "href": "/orders/o-101" },
    "customer": { "href": "/orders/o-101/customer" }
  }
}
~~~

The test must check the path $._embedded.customer.name, not just $.customer.name. This verifies that the association is serialized as a HAL embedded resource rather than an ordinary nested property.

## 9. Testing embedded associations via projections in Spring Data REST

Spring Data REST can use projections to choose which properties and associations appear in a representation. For example, an order projection can expose customer details:

~~~java
@Projection(name = "orderSummary", types = Order.class)
public interface OrderSummary {
    String getOrderNumber();
    OrderStatus getStatus();
    CustomerSummary getCustomer();
}

@Projection(name = "customerSummary", types = Customer.class)
public interface CustomerSummary {
    String getName();
}
~~~

A repository can declare an excerpt projection:

~~~java
@RepositoryRestResource(excerptProjection = OrderSummary.class)
public interface OrderRepository extends JpaRepository<Order, UUID> {
}
~~~

When a collection is returned, the projection may cause association data to appear inside embedded items depending on the application's projection and association configuration. Inspect the actual response to confirm relation names and nesting structure; do not assume an association getter always produces _embedded under every configuration.

Example assertion when the contract specifies an embedded customer:

~~~java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders[0]._embedded.customer.name")
            .value("An Nguyen"));
~~~

The exact path depends on the relation name and how the exporter serializes the projection. If the response only contains _links.customer, that is an association link, not a nested embedded resource.

## 10. Testing self links inside each embedded item

Each item in a collection usually needs a self link so clients can open the detail resource. Checking only the collection's link is not sufficient.

~~~java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[1]._links.self.href").exists());
~~~

If each item has business relations such as customer, invoice, or items, verify them on the right item with the right URI. Avoid checking a link at the outer level and assuming it belongs to individual items.

You can validate specific URIs using endsWith(...) or by parsing the URI and checking its path. When the application runs behind a reverse proxy, the host and prefix may differ from the test environment; asserting paths or URIs according to test configuration is more resilient than hardcoding hostnames.

## 11. Testing order and cardinality of embedded items

HAL represents embedded collections as arrays. Array ordering should reflect the API contract. If an endpoint advertises sorting by createdAt,desc, tests should verify that newer items appear before older items.

~~~java
mockMvc.perform(get("/orders")
        .param("sort", "createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders.length()").value(3))
    .andExpect(jsonPath("$._embedded.orders[0].id").value("o-new"))
    .andExpect(jsonPath("$._embedded.orders[1].id").value("o-mid"))
    .andExpect(jsonPath("$._embedded.orders[2].id").value("o-old"));
~~~

If multiple items share the same sort value, add a stable secondary criterion in the query or fixture so tests do not depend on unguaranteed ordering. Cardinality must also be verified: missing items, duplicate items, or unexpected relation counts can break client handling.

## 12. Testing empty collections

Empty collections are an important case. The API should still return a response with the right media type and a self link so clients know the collection resource exists. However, the HAL serializer may omit empty embedded relations or represent an empty collection according to specific configuration.

With an unpaginated CollectionModel, do not assume every serializer configuration emits _embedded.orders: []. Establish your application's response contract and write tests accordingly. If the contract only requires an empty collection and a self link, you can check:

~~~java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

If the application commits to always emitting _embedded.orders with an empty array, add isArray() and isEmpty() assertions after confirming the serializer is configured to produce that structure. With PagedModel, you can additionally assert page.totalElements == 0 and pagination metadata per the contract.

## 13. Testing embedded resources with pagination

With PagedModel, responses can contain _embedded.orders, pagination links, and the page object. Tests should confirm that the current page contains only that page's items, the embedded relation has the right name, and next/prev links appear appropriately.

~~~java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders.length()").value(2))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.size").value(2))
    .andExpect(jsonPath("$._links.next.href").exists());
~~~

When following the next link, confirm that items on the next page do not duplicate items from the first page in a deterministically ordered fixture. If the endpoint supports filters or sorting, verify those query parameters are preserved in pagination links.

## 14. Testing conditional embedded resources

Some APIs only embed related resources when business conditions or access permissions are satisfied. For example, a dashboard might embed payment when an order is paid, or only embed customerDetails for authorized users.

Test both branches:

- When the condition holds, the embedded relation appears and its payload includes only permitted fields.
- When the condition does not hold, the embedded relation does not appear or only an appropriate link appears per the contract.
- Unauthorized users never receive sensitive data through _embedded.
- Calling the association URI directly still undergoes server-side authorization checks.

Never rely on hiding an embedded relation as the sole security control. Embedded data is data sent over the wire; if a user is not authorized to view it, the server must not serialize it.

## 15. Testing relation names during model refactoring

Java class names can change during refactoring, but HAL relations are part of the public contract. If OrderView is renamed to OrderSummaryView, clients still expect orders when that relation is committed.

Declare relations explicitly with @Relation and test them:

~~~java
@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderSummaryView(UUID id, String status) {}
~~~

Tests should confirm that _embedded.orders remains present after renaming the class. Avoid letting clients depend on how the framework infers relations from Java class names or collection types.

If changing a relation is unavoidable, treat it as a breaking contract change: update documentation, support a transition period if necessary, and verify clients consuming the old relation.

## 16. How do in-memory model tests differ from JSON tests?

You can inspect a CollectionModel before serialization:

~~~java
CollectionModel<EntityModel<OrderView>> model = assembler.toCollectionModel(orders);

assertThat(model.getContent()).hasSize(2);
assertThat(model.getContent())
        .allSatisfy(item ->
                assertThat(item.getLink(IanaLinkRelations.SELF)).isPresent());
~~~

This unit test checks the item count and self links at the model level. It does not verify that Jackson serializes the collection into _embedded.orders, does not verify relation naming in JSON, and does not verify content negotiation.

Therefore, combine test types:

| Test type | Verifies |
| --- | --- |
| Assembler/model unit test | Content and links exist in the object model. |
| MockMvc/WebTestClient | _embedded, _links, relation names, JSON payload, and media type. |
| Client traversal test | Clients can read embedded items and follow real links. |

Do not replace integration tests with in-memory model assertions when the goal is to verify embedded serialization.

## 17. Testing clients reading embedded resources

A consumer test can parse the response into CollectionModel<EntityModel<OrderView>> and inspect items and links:

~~~java
CollectionModel<EntityModel<OrderView>> orders =
        restTemplate.exchange(
                URI.create("https://api.example.test/orders"),
                HttpMethod.GET,
                new HttpEntity<>(headers),
                new ParameterizedTypeReference<>() {}
        ).getBody();

assertThat(orders).isNotNull();
assertThat(orders.getContent()).hasSize(2);

EntityModel<OrderView> first = orders.getContent().iterator().next();
assertThat(first.getContent().id()).isEqualTo(expectedId);
assertThat(first.getRequiredLink(IanaLinkRelations.SELF)).isNotNull();
~~~

This test verifies that the client-side HAL converter maps _embedded into CollectionModel. If a client uses raw CollectionModel.class, generic item types may not be preserved. Use ParameterizedTypeReference when you need concrete content types.

In this test, RestTemplate must be configured with a HAL-capable message converter and the Accept header must include application/hal+json. Use an absolute URI or configure a root URI on RestTemplate; do not pass a relative path to a default RestTemplate without a root URI.

## 18. Common pitfalls when testing embedded resources

**Checking only _links.** Links do not prove that a resource was embedded. Assert the exact _embedded path.

**Confusing association links with embedded associations.** _links.customer and _embedded.customer have different semantics.

**Asserting ordinary JSON properties by mistake.** $.customer is not equivalent to $._embedded.customer; use the exact JSONPath.

**Not fixing the collection relation.** Use @Relation or an explicitly configured relation provider and test the relation name.

**Checking only the collection relation and skipping item self links.** Each embedded item may need its own self link.

**Assuming array ordering is always stable.** If the contract requires ordering, queries must specify explicit sorting and test fixtures must be deterministic.

**Assuming empty collections always serialize as empty arrays.** Verify serializer behavior and assert only the structure the API commits to.

**Unit testing only the assembler.** Unit tests do not exercise the Jackson HAL serializer; use MockMvc or WebTestClient.

**Embedding sensitive data.** Verify authorization and fields included in each embedded representation.

**Not checking pagination links.** Embedded items and next/prev links must consistently reflect the current page and filter/sort context.

## 19. Hands-on exercise and completion criteria

Build an embedded test suite for the order API:

1. Create OrderView and set @Relation(itemRelation = "order", collectionRelation = "orders").
2. Use CollectionModel<EntityModel<OrderView>> to return the collection.
3. Add self links for the collection and for each item.
4. Write MockMvc tests checking application/hal+json and _embedded.orders.
5. Verify item count, payloads, and each item's self link.
6. Add a customer association link and verify it appears under _links.
7. If business rules require an embedded customer, configure the representation/projection and test _embedded.customer separately.
8. Test multiple embedded relations and verify relation names do not change when refactoring DTOs.
9. Test empty collections, first page, last page, and pagination metadata.
10. Write unit tests for the assembler, integration tests for HAL JSON, and consumer tests for CollectionModel.
11. Test conditional embedded data and confirm unauthorized fields are never exposed.

You have mastered testing embedded resources when you can accurately verify what data belongs in _embedded, distinguish it from _links and nested JSON properties, validate relation names, item counts and order, per-item self links, nested associations, empty collections, and pagination. These tests ensure clients receive the exact hypermedia representation promised by the API.

## Official references

- [Spring HATEOAS Reference Documentation – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS Reference Documentation – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS API – Relation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [Spring Framework – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)

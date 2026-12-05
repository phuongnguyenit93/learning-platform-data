# Testing models in Spring HATEOAS

In Spring HATEOAS, a representation model contains the resource's public data along with hypermedia links. Testing models therefore needs to verify both parts: the data is converted accurately and the advertised links accurately reflect the API contract. A model that has all fields yet misses `self`, emits the wrong relation, or still advertises an invalid operation can cause clients to misbehave.

This lesson walks through testing models at multiple levels: testing `RepresentationModel` directly, testing assemblers, testing HAL responses over HTTP, and testing links based on business state. Examples use an order management API with two primary relations: `self` to read the resource and `cancel` to cancel the order when conditions allow.

## 1. Identify what needs to be verified

Before writing tests, define the representation contract. For an order model, the contract might include:

- Public data fields such as `id`, `status`, `total` have the right values and data types.
- The `self` relation always points to the current resource.
- The business relation `cancel` appears only when the order can be cancelled.
- Links are generated from current controller mappings, including required path variables.
- The response is serialized in the media type requested by the client, such as HAL JSON.
- The action endpoint still validates permissions and state when receiving a request.

Testing can be divided into three levels:

| Testing level | What is verified | Common tools |
| --- | --- | --- |
| Model/assembler unit test | Data fields, relations, link-creation conditions, and conversion output. | JUnit, AssertJ, Mockito, or project fixtures. |
| Web/API integration test | HTTP status, content type, JSON structure, `href`, and relations after serialization. | MockMvc or WebTestClient. |
| Client traversal/contract test | Client locates relations and follows links without building URIs manually. | Test client, `LinkDiscoverer`, or contract testing. |

Not every test needs to assert the entire JSON payload. Unit tests should focus on model and assembler behavior; HTTP tests verify serialization output and the contract visible to clients.

## 2. Testing RepresentationModel directly

`RepresentationModel` provides methods to add, query, and remove links. When testing a model in memory, useful methods include:

- `add(...)`: adds one or more links.
- `getLinks()`: retrieves the current collection of links.
- `hasLinks()`: checks whether the model has any links.
- `hasLink("self")`: checks whether the model has a specific relation.
- `getLink("self")`: retrieves a link by relation as an `Optional`.
- `getRequiredLink("self")`: retrieves a required link; throws an error if the relation does not exist.

Example with a simple model:

```java
class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;

    OrderModel(UUID id, String status) {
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
```

A unit test can instantiate the model directly and assert its data and links:

```java
@Test
void modelStoresItsDataAndLinks() {
    UUID id = UUID.fromString("00000000-0000-0000-0000-000000000042");
    OrderModel model = new OrderModel(id, "PENDING");
    model.add(Link.of("/orders/42", "self"));
    model.add(Link.of("/orders/42/cancel", "cancel"));

    assertThat(model.getId()).isEqualTo(id);
    assertThat(model.getStatus()).isEqualTo("PENDING");
    assertThat(model.hasLink("self")).isTrue();
    assertThat(model.hasLink("cancel")).isTrue();
    assertThat(model.getRequiredLink("self").getHref())
            .isEqualTo("/orders/42");
}
```

This test exercises the model class and Spring HATEOAS's link API. It does not yet verify that the controller builds the right URI or that Jackson serializes JSON as HAL; those two aspects require testing at a higher layer.

When you only care about a single relation, assert with `hasLink` or `getRequiredLink`. If you need to inspect the full list, iterate over `getLinks()` and compare the corresponding relations and URIs. Avoid relying on link order because ordering is not always part of the API contract.

## 3. Verifying Links and relations

A `Link` contains a target URI and a relation. Tests should check both aspects according to the contract's semantics:

```java
Link self = model.getRequiredLink("self");

assertThat(self.getRel().value()).isEqualTo("self");
assertThat(self.getHref()).isEqualTo("/orders/42");
```

For standard relations, constants from `IanaLinkRelations` can reduce typos:

```java
assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
```

Business relations such as `cancel`, `approve`, or `shipment` are typically API-specific relations. Their names and semantics must be agreed upon between server and client. Tests should assert relations according to the defined contract rather than merely checking that the model has at least one link.

If a URI contains path variables, query parameters, or a URI template, assert the relevant parts accurately. For instance, a pagination link may include a query template for `page` and `size`; in that case, confirm that the link is marked as templated and the variable names are right. Do not compare an encoded URI against a hand-built string if encoding is not what the test intends to verify.

For links created with `WebMvcLinkBuilder`, verifying `href` in web tests is usually more reliable than in assembler unit tests running outside a request context. In pure unit tests, if the assembler needs request details to build URIs, set up an appropriate request context; otherwise, scope unit tests to relations and data, and verify URIs through MockMvc/WebTestClient.

## 4. Testing RepresentationModelAssembler

The assembler is responsible for converting a domain object into a representation model. Therefore, assembler unit tests should verify:

1. Data fields in the model are mapped accurately from the domain object.
2. The `self` relation is created for the right resource.
3. Business relations appear under the right conditions.
4. Relations that are no longer valid are omitted.
5. The conversion does not leak internal fields outside the API contract.

Suppose an assembler looks like this:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        UUID id = order.getId();
        OrderModel model = new OrderModel(
                id,
                order.getStatus().name()
        );

        model.add(linkTo(methodOn(OrderController.class).one(id)).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

For a pending order, the test verifies that the cancel link appears:

```java
@Test
void addsCancelLinkWhenOrderCanBeCancelled() {
    Order order = anOrderInStatus(OrderStatus.PENDING);

    OrderModel model = assembler.toModel(order);

    assertThat(model.getId()).isEqualTo(order.getId());
    assertThat(model.getStatus()).isEqualTo("PENDING");
    assertThat(model.hasLink("self")).isTrue();
    assertThat(model.hasLink("cancel")).isTrue();
}
```

For a shipped order, the test verifies that the cancel link does not appear:

```java
@Test
void omitsCancelLinkWhenOrderCannotBeCancelled() {
    Order order = anOrderInStatus(OrderStatus.SHIPPED);

    OrderModel model = assembler.toModel(order);

    assertThat(model.hasLink("self")).isTrue();
    assertThat(model.hasLink("cancel")).isFalse();
}
```

`anOrderInStatus` represents a project fixture or domain object factory. When an assembler uses `WebMvcLinkBuilder`, provide a request context in unit tests if URI construction depends on the current request. Another option is checking relations in unit tests and letting controller tests verify exact `href` values.

For collections, verify both levels: individual element links and `CollectionModel` links. A common mistake is items having the right `self` while the collection is missing `self` or `next`. If the API supports pagination, test `first`, `prev`, `self`, `next`, `last` according to the current page and actual page count.

## 5. Testing HAL responses with MockMvc

Unit tests cannot fully verify how a model is serialized. With Spring MVC, MockMvc lets you send requests to controllers and assert HTTP responses. When clients request HAL, pass `MediaTypes.HAL_JSON` in the `Accept` header:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$.status").value("PENDING"))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

The assertions above verify HTTP status, media type, data fields, and two relations. If the contract requires a specific URI, assert the `href` value:

```java
.andExpect(jsonPath("$._links.self.href")
        .value(endsWith("/orders/" + orderId)))
```

This example uses Hamcrest's `endsWith` matcher. Suffix matching works well when host or context path may vary across environments. If the contract mandates an absolute URI or full path, compare against the corresponding expected value.

For a non-cancellable order, verify that the relation does not appear:

```java
mockMvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

In real projects, tests can use `@WebMvcTest` to focus on the web layer with mocked services, or `@SpringBootTest` with `@AutoConfigureMockMvc` for broader integration coverage. Ensure the required Spring HATEOAS and Jackson configuration is loaded in the test context; if hypermedia configuration is missing, serialization results can differ from the running application.

## 6. Testing collections and embedded resources

HAL collections typically place items under `_embedded` and navigation links under `_links`. The exact structure depends on the collection relation. For example, a response might contain:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "PENDING",
        "_links": {
          "self": { "href": "/orders/42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" },
    "next": { "href": "/orders?page=1" }
  }
}
```

Collection tests should verify:

- The collection relation is named properly.
- Each element has the expected data and links.
- The collection includes the right navigation links when a next page exists.
- The first page omits `prev` if the contract does not advertise it; the last page omits `next`.
- Empty collections retain the structure and collection-level links defined by the contract.

Do not assume every collection has `next` or `_embedded` always contains at least one item. Create test data for empty collections, single-item collections, multi-item collections, first pages, middle pages, and last pages matching the scenarios the API actually supports.

If the relation or collection name is customized via `@Relation`, JSON assertions must use the configured relation name. It is part of the contract read by clients, so renaming it should be treated as an API change.

## 7. Testing media types and content negotiation

Spring HATEOAS can support multiple hypermedia formats. A client typically selects a format using the `Accept` header. Tests should verify responses for supported media types and how the application handles unsupported media types.

With HAL JSON:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON));
```

If the application advertises another media type, write dedicated tests for that media type and verify the representation structure. For unsupported media types, the outcome may be `406 Not Acceptable` depending on the application's content negotiation setup. Define the expected behavior in the contract and test that behavior.

Do not only assert that the body is valid JSON. A plain JSON response does not mean the client received HAL. Check both the content type and link placement (`_links`) to confirm the format.

## 8. Testing URIs and client link traversal

One goal of HATEOAS is for clients to obtain the next URI from the response. Therefore, in addition to verifying that `href` has a value, include a simple client traversal test:

1. Call a known entry-point URI.
2. Read the `orders` relation or appropriate navigation relation.
3. Extract `href` from that relation.
4. Call the received URI and continue reading links from the new response.
5. Confirm that the client does not need to construct URIs based on the server's internal structure.

When controller mappings change, traversal tests can catch clients still depending on old URLs. For lower-level testing, you can use a `LinkDiscoverer` matching the media type to extract links by relation from the response. This lets tests simulate how a hypermedia client locates links rather than indexing a fixed JSON path directly.

If a link includes a URI template, clients need to know how to supply variables. Tests should verify that the template includes the necessary variables and that clients expand the template with the right values. For concrete links, inspect the generated URI to ensure path variables and query parameters are encoded properly.

## 9. Testing security and state independently of links

Links are navigation metadata advertised in a representation. They are not an authorization mechanism. Omitting `cancel` for an unauthorized user keeps the UI from offering an inappropriate action, yet the server must still protect the `POST /orders/{id}/cancel` endpoint.

Write dedicated tests for action endpoints:

- Unauthenticated users receive a response matching the security policy, typically `401 Unauthorized`.
- Authenticated users lacking permission receive a response matching the policy, typically `403 Forbidden` or the resource-hiding behavior specified by the application.
- Shipped or already-cancelled orders cannot be cancelled again; the service/controller returns an appropriate business error.
- Two concurrent requests cannot both perform an invalid state transition.

Exact status codes depend on the API contract and security setup. What matters is that tests prove the endpoint re-validates permissions and state when a request arrives, even if the client holds a stale link from an earlier response.

## 10. Assertions that make tests brittle

Certain checks make tests harder to maintain as representations evolve:

- **Comparing full JSON as strings.** Property order or formatting can change without changing semantics. Prefer JSONPath or an appropriate parser.
- **Relying on link order.** Contracts specify relations and targets, not necessarily ordering. Look up links by relation.
- **Checking only HTTP `200`.** A success status does not prove the model contains the required links or media type.
- **Validating URIs by replicating production logic.** Tests may duplicate the same bug. Use independent expected URIs or assert stable contract properties.
- **Testing only happy paths.** Also test omitted links, empty collections, last pages, missing permissions, and invalid states.
- **Using one integration test for every detail.** Separate assembler unit tests from HTTP tests so failures are easier to pinpoint and suites run faster.

Test what clients are allowed to depend on: public data, media types, relations, URIs, and operation behavior. Internal attributes outside the contract should not become rigid assertions.

## 11. Workflow for building a test suite

For a new model, tests can be implemented in the following sequence:

1. **Write down the model contract.** List public fields, required relations, conditional relations, and media types.
2. **Test the basic model.** Instantiate the model, add links, and assert data and relation lookup APIs.
3. **Test the assembler.** Use fixtures for different business states; assert that the model and links are built properly.
4. **Test the controller.** Send requests with an appropriate `Accept` header; verify status, content type, and HAL structure.
5. **Test collections.** Check collection-level relations, embedded resources, pagination, and empty cases.
6. **Test client traversal.** Read links from responses and follow `href`.
7. **Test permissions and state.** Call action endpoints directly with invalid requests to confirm the server still enforces business rules.

This workflow produces well-scoped tests. When a test fails, you can tell whether the bug lies in model conversion, link creation, serialization, content negotiation, or request handling.

## 12. Hands-on exercise and completion criteria

Build a test suite for the orders API with the following requirements:

1. Verify `OrderModel` has the expected `id`, `status`, and `total`.
2. Verify the model has the `self` relation and `href` pointing to the corresponding resource.
3. Verify the assembler adds `cancel` only when the order is in an eligible state.
4. Verify the HAL response has content type `application/hal+json` and valid `_links`.
5. Verify the collection has the `orders` relation, items have `self`, and the `next` link appears only when more pages exist.
6. Verify empty collections and single-page collections.
7. Verify a client extracts `href` from the response and calls the next endpoint.
8. Verify the cancel endpoint rejects unauthorized users and orders in invalid states.
9. Change the detail endpoint mapping, re-run traversal tests, and verify clients continue working as long as relations remain stable.

You have tested a model well when you can prove the representation is accurate both in memory and over HTTP; relations reflect business state; clients can discover URIs from responses; and endpoints still guard operations when requests arrive. These tests help teams evolve model structures or URIs safely while catching hypermedia contract breakages early.

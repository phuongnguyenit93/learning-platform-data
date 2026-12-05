# Adding Relation Links in Spring HATEOAS

## Project Goals

In this hands-on exercise, you will extend the order management API so clients can discover related resources through hypermedia. You will add two relations to the order representation: a relation leading to the customer and a relation leading to the list of items in the order.

After completion, you will be able to:

- Explain the role of a relation in a hypermedia link.
- Distinguish standard relations from API-defined extension relations.
- Declare extension relations using stable URIs.
- Use Spring HATEOAS to build links from controller mappings.
- Test relations and URIs in HAL JSON.
- Assess the impact of adding relations on an existing API contract.

## 1. Context and Requirements

Suppose the store application already has an endpoint returning order details. The response currently contains order data and a self link, but clients want to open the customer who owns the order and view the order's line items.

You need to extend the representation to provide:

| Relation | Meaning | Destination |
|---|---|---|
| self | Current order | GET /api/orders/{id} |
| https://api.example.com/rels/customer | Customer owning the order | GET /api/customers/{customerId} |
| https://api.example.com/rels/order-items | Line items of the order | GET /api/orders/{id}/items |

The two URI-based relations are extension relations of the API. In a real project, replace api.example.com with a domain controlled by your organization and publish documentation explaining the meaning of each relation.

Clients will discover relations in the response and follow the corresponding href. Clients do not need to infer the customer ID from JSON structure or manually assemble the path `/api/orders/{id}/items`.

### Relation and href Play Different Roles

A link has two important components:

- **Relation (rel):** describes the relationship between the current resource and the link target.
- **Href:** the URI for the client to access the target.

For example, the customer relation indicates that the link points to the customer associated with the order. The href provides the concrete URI for that customer. If the path changes, the server can update the href while preserving the relation semantics so clients continue working.

## 2. Preparing the API Structure

This exercise assumes the application has domain types and services like the following:

The snippets below omit common Java, Spring MVC, and Spring HATEOAS imports to focus on the implementation parts.

~~~java
public record Order(
    UUID id,
    UUID customerId,
    OrderStatus status
) {}

public record Customer(
    UUID id,
    String name
) {}

public record OrderItem(
    UUID id,
    String productName,
    int quantity
) {}
~~~

The customer controller provides a detail endpoint:

~~~java
@RestController
@RequestMapping("/api/customers")
class CustomerController {

    private final CustomerService customerService;

    CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @GetMapping("/{id}")
    EntityModel<Customer> one(@PathVariable UUID id) {
        Customer customer = customerService.findById(id);

        Link self = linkTo(
            methodOn(CustomerController.class).one(id)
        ).withSelfRel();

        return EntityModel.of(customer, self);
    }
}
~~~

The order controller needs a detail endpoint and a line-items list endpoint. If the application already has equivalent endpoints, use the existing mappings instead of creating duplicate routes.

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }

    @GetMapping("/{id}/items")
    CollectionModel<OrderItem> items(@PathVariable UUID id) {
        return CollectionModel.of(orderService.findItems(id));
    }
}
~~~

The findById and findItems methods represent existing data-retrieval operations on the service. You can adjust return types to fit your project's model, as long as the target URIs exist and are accessible.

## 3. Declaring Extension Relations

Spring HATEOAS provides LinkRelation to represent relations. Registered standard relations can use constants in IanaLinkRelations, such as IanaLinkRelations.SELF.

For relationships specific to the order domain, define extension relations with URIs:

~~~java
import org.springframework.hateoas.LinkRelation;

final class OrderRelations {

    static final LinkRelation CUSTOMER =
        LinkRelation.of("https://api.example.com/rels/customer");

    static final LinkRelation ITEMS =
        LinkRelation.of("https://api.example.com/rels/order-items");

    private OrderRelations() {
    }
}
~~~

Using URIs gives relations global identifiers and avoids collisions with relations defined by standards or other systems. Relation URIs should remain stable over time. If detailed documentation is needed, the organization can host docs at that URI or on a documentation page the relation points to.

Do not name relations after Java class names or internal method names, because those names can change during refactoring without reflecting API contract semantics.

## 4. Adding Relations in OrderModelAssembler

The assembler is responsible for converting Order into EntityModel<Order>. Keep link creation rules here so both detail and list endpoints share the same representation.

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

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

        Link items = linkTo(
            methodOn(OrderController.class).items(order.id())
        ).withRel(OrderRelations.ITEMS);

        return EntityModel.of(order, self, customer, items);
    }
}
~~~

Three links are created from controller mappings:

- self points to the order itself.
- customer points to the customer using customerId.
- items points to the endpoint returning line items by order ID.

methodOn creates a proxy to record the method invocation and arguments. Spring HATEOAS uses the controller's mapping metadata to build the URI; the controller method is not executed as a real request during link construction.

When using methodOn, pass identifier values already present on the object. Avoid touching a lazy ORM relationship just to extract an ID if doing so could trigger extra queries. When needed, fetch the ID via a projection or appropriate query in the service layer.

## 5. Observing HAL JSON After Adding Relations

When calling GET /api/orders/{id}, the response may look like:

~~~json
{
  "id": "7f1f7d0c-2c91-4e65-8b6c-3e4f4d2a1001",
  "customerId": "d13e4b10-0d72-4b4a-92f7-2a9d2e3f2002",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.test/api/orders/7f1f7d0c-2c91-4e65-8b6c-3e4f4d2a1001"
    },
    "https://api.example.com/rels/customer": {
      "href": "https://api.example.test/api/customers/d13e4b10-0d72-4b4a-92f7-2a9d2e3f2002"
    },
    "https://api.example.com/rels/order-items": {
      "href": "https://api.example.test/api/orders/7f1f7d0c-2c91-4e65-8b6c-3e4f4d2a1001/items"
    }
  }
}
~~~

Relation names are used as keys inside _links. Clients can look up a relation by its known URI, extract the href, and send a request to the target.

For example, when displaying customer information, the client looks up the relation https://api.example.com/rels/customer and accesses its href. If the server changes the customer endpoint from /api/customers/{id} to another path, the client keeps working as long as the relation stays stable and the new href is advertised.

## 6. Testing Relations and Targets

Tests should verify both the relations and the generated URIs. Do not only check that the response has status 200 OK; a successful response missing the new relations fails the project requirements.

Example with MockMvc and Jackson:

~~~java
@Test
void orderRepresentationContainsCustomerAndItemsRelations()
        throws Exception {

    UUID orderId = UUID.fromString(
        "7f1f7d0c-2c91-4e65-8b6c-3e4f4d2a1001"
    );

    MvcResult result = mockMvc.perform(
            get("/api/orders/{id}", orderId)
        )
        .andExpect(status().isOk())
        .andReturn();

    JsonNode root = objectMapper.readTree(
        result.getResponse().getContentAsString()
    );

    JsonNode links = root.path("_links");

    assertThat(links.path("self").path("href").asText())
        .contains("/api/orders/" + orderId);

    assertThat(links.has(
        "https://api.example.com/rels/customer"
    )).isTrue();

    assertThat(links.path(
        "https://api.example.com/rels/customer"
    ).path("href").asText())
        .contains("/api/customers/");

    assertThat(links.has(
        "https://api.example.com/rels/order-items"
    )).isTrue();

    assertThat(links.path(
        "https://api.example.com/rels/order-items"
    ).path("href").asText())
        .contains("/api/orders/" + orderId + "/items");
}
~~~

The example above assumes the test has configured MockMvc, ObjectMapper, order data, and the necessary service dependencies. The assertions use the full relation URIs to verify the exact published contract.

In addition to checking JSON, verify the target endpoints:

~~~java
mockMvc.perform(get("/api/orders/{id}/items", orderId))
    .andExpect(status().isOk());
~~~

Similarly, test the customer endpoint using the ID associated with the order. This ensures links are not only syntactically valid but lead to accessible resources.

If the application configures a base path, reverse proxy, or dynamic host, avoid hardcoding entire absolute URLs in tests. Assert the relation and the required path segment, or use the URI returned in the response to navigate during integration tests.

## 7. Evaluating API Contract Compatibility

Adding a new relation is usually an additive change: older clients can ignore relations they do not recognize, while newer clients can use the newly advertised capabilities. However, you still need to check the following points:

- Do not change the meaning of the existing self relation.
- Do not repurpose an old relation for a different resource type.
- Do not remove relations that existing clients might rely on.
- Use the same relation URI for the same semantics across all representations.
- Ensure target endpoints have appropriate authentication and authorization policies.
- Update relation documentation if semantics or usage change.

Relations are part of the hypermedia contract. A client may rely on a relation to decide its next action, so relation names and semantics must be more stable than class or method names on the server.

## 8. Common Mistakes and Fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Relation missing in _links | Link not passed to EntityModel.of or relation declared incorrectly | Check the assembler and links added to the model |
| Href contains wrong ID | Wrong ID passed or ID read from wrong association | Use the correct identifier property of the related resource |
| Link points to non-existent endpoint | Mapping in methodOn does not match real controller | Check the mapping and referenced method |
| Client does not recognize relation | Custom relation undocumented or client searches wrong URI | Use stable relation URIs and publish their meaning |
| Response has duplicate links with same relation | Same relation added multiple times with unclear semantics | Review link-building rules and decide when multiple links share a relation |
| Link creation triggers unexpected queries | Reading a lazy relationship property to get the ID | Fetch needed IDs in the service or use a projection |

## 9. Extension Challenge

Once the customer and order-items relations work, extend the project with a cancel relation to allow cancelling an order.

Only expose the cancel link when the order state permits that action. For example, an order in PENDING state can be cancelled, while a shipped or already cancelled order cannot.

Implement:

1. Declare a dedicated relation URI for the cancel action.
2. Create an order cancellation endpoint with a clear mapping.
3. Add the cancel link to the representation when the state permits.
4. Test that a PENDING order has the cancel link.
5. Test that an ineligible order does not include that link.
6. Still verify permissions at the cancel endpoint when a client sends a request; the presence of a link does not replace authorization checks.

This challenge helps you apply the same relation principles to both resource relationships and links describing available actions.

## 10. Completion Criteria

- [ ] The self relation still points to the current order.
- [ ] The customer relation is declared with a stable URI.
- [ ] The line-items relation is declared with a stable URI.
- [ ] OrderModelAssembler creates links from controller mappings.
- [ ] HAL JSON includes all three relations with valid hrefs.
- [ ] Customer and line-items endpoints are accessible.
- [ ] Tests verify both relation names and target URIs.
- [ ] Clients can navigate based on relations without assembling URLs manually.
- [ ] Authentication and authorization policies are still enforced at target endpoints.

When finished, the order representation expresses its key relationships. Clients can discover the customer and line items from the published relations, while the server retains control over URI structure via Spring HATEOAS.

# Not testing representations

A Spring HATEOAS API can build the right `EntityModel`, `CollectionModel`, or `PagedModel` in memory and still return the wrong representation to clients. A serializer may rename a relation, drop a link, serialize embedded resources with the wrong structure, pick the wrong media type, or generate URIs that differ from the contract. If you only test services or assemblers without checking the actual HTTP response, these bugs can slip into production.

The anti-pattern appears when a team verifies only status codes, DTOs, or Java model objects returned by controllers, without validating the serialized hypermedia representation produced by Spring MVC and message converters. Clients do not receive a Java object; clients receive a status code, headers, a content type, and a serialized payload. Therefore, you must test what clients actually observe.

This lesson focuses on testing representations in Spring HATEOAS with MockMvc—checking HAL links, embedded resources, pagination, URI templates, and affordances—as well as dividing unit tests, MVC tests, and contract tests to catch bugs at the proper layer.

## Objectives

After this lesson, you will be able to:

- Explain why testing an assembler alone is insufficient to verify a hypermedia contract.
- Distinguish unit tests, MVC/integration tests, and consumer contract tests.
- Verify status, content type, and HAL structure using MockMvc.
- Assert relations, hrefs, embedded resources, and pagination metadata.
- Test conditional links based on resource state or user permissions.
- Test URI templates and affordances when published by the API.
- Avoid overly brittle assertions that break when valid routes change.
- Design fixtures and test cases for empty, error, or link-absent representations.
- Use tests to catch drift between documented contracts and runtime responses.

## Why is representation testing mandatory?

Suppose an assembler constructs a model:

~~~java
EntityModel<OrderResponse> model = EntityModel.of(
    response,
    linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel(),
    linkTo(methodOn(CustomerController.class).one(customerId))
        .withRel("customer")
);
~~~

A unit test can verify that the model holds `self` and `customer` links. Yet the HTTP response still passes through several components:

- Controller mappings and content negotiation.
- Spring HATEOAS message converters.
- Jackson modules and hypermedia serializers.
- Relation provider, CURIE, or media type configuration.
- Servlet request context used for link generation.
- Security filters and principal-dependent conditional logic.
- Proxy or forwarded header settings affecting generated URIs.

A bug in any of these layers can cause the representation sent to clients to diverge from the in-memory model. For example:

- `EntityModel` has a `customer` link, but JSON serializes the relation under a different key.
- The controller returns the right object, yet the response lacks `Content-Type: application/hal+json`.
- Links are generated with internal URIs or miss a reverse-proxy prefix.
- `PagedModel` includes page metadata yet omits the `next` relation when more pages exist.
- A `cancel` link still appears for a user without permission.
- A collection is serialized in `_embedded` under a key that does not match `@Relation` configuration.

Representation tests exercise the full path from HTTP request to serialized payload. They provide essential proof for the contract that clients consume.

## Three complementary testing layers

Not every test needs to boot the entire application. Each layer has a distinct goal:

| Testing layer | What does it check? | Best at catching |
|---|---|---|
| Assembler/model unit test | Data and links added to the in-memory model | Wrong mapping, missing relations due to assembler logic |
| MVC/integration test | HTTP status, headers, media type, and serialized hypermedia JSON | Serializer, content negotiation, relation names, URIs, and MVC config |
| Consumer/contract test | Client can locate relations and execute published flows | Mismatches between server contract and client interpretation |

Unit tests are fast and isolated. MVC tests are necessary to validate the actual serialized payload. Consumer contract tests are valuable when a server has multiple independent clients or the API is integrated by other teams.

Do not use an assembler unit test alone to conclude that the HAL representation is valid. Equally, do not turn every test case into a full end-to-end test over real infrastructure; choose the testing layer suited to the risk you want to catch.

Example of an assembler unit test that verifies only model construction:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler =
        new OrderModelAssembler();

    @Test
    void addsSelfLinkToOrderModel() {
        OrderResponse order = new OrderResponse(
            UUID.randomUUID(),
            "SUBMITTED",
            UUID.randomUUID()
        );

        EntityModel<OrderResponse> model = assembler.toModel(order);

        assertThat(model.getRequiredLink(IanaLinkRelations.SELF))
            .isNotNull();
    }
}
~~~

This test assumes the application has an `OrderModelAssembler` with a `toModel()` method. It does not invoke Jackson serializers, content negotiation, or the servlet request context, so MVC tests remain necessary for the HTTP representation.

## Setting up a sample endpoint

Suppose an API returns an order with links to itself and its customer:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.mvc.WebMvcLinkBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderResponse(UUID id, String status, UUID customerId) {
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderQueryService orders;

    OrderController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    EntityModel<OrderResponse> one(
            @PathVariable("orderId") UUID orderId) {

        OrderResponse order = orders.findById(orderId);

        return EntityModel.of(
            order,
            WebMvcLinkBuilder.linkTo(
                WebMvcLinkBuilder.methodOn(OrderController.class)
                    .one(orderId))
                .withSelfRel(),
            WebMvcLinkBuilder.linkTo(
                WebMvcLinkBuilder.methodOn(CustomerController.class)
                    .one(order.customerId()))
                .withRel("customer")
        );
    }
}
~~~

In the HAL response, the client expects a representation like this:

~~~json
{
  "id": "6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16",
  "status": "SUBMITTED",
  "customerId": "4bb3b37d-9e95-42e6-96a8-8a8e2e0bcb40",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16"
    },
    "customer": {
      "href": "https://api.example.com/customers/4bb3b37d-9e95-42e6-96a8-8a8e2e0bcb40"
    }
  }
}
~~~

This is an example contract to guide assertions. Host and prefix in hrefs can vary by application configuration, proxy, or environment. Tests should verify the exact relation and meaningful URI segment unless the absolute host itself is a contractual requirement.

## Testing HTTP responses with MockMvc

With Spring MVC, `MockMvc` lets you invoke endpoints through the MVC infrastructure and inspect responses without starting a live server. Use `@SpringBootTest` with `@AutoConfigureMockMvc` to verify the application's actual configuration and serializers:

~~~java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderRepresentationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsOrderAsHalWithSelfAndCustomerLinks() throws Exception {
        UUID orderId =
            UUID.fromString("6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16");

        mockMvc.perform(get("/orders/{orderId}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(orderId.toString()))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/orders/" + orderId)))
            .andExpect(jsonPath("$._links.customer.href")
                .exists());
    }
}
~~~

This example assumes a test fixture or test database already contains the matching order and `OrderQueryService` returns data for this ID. If the application uses a slice test such as `@WebMvcTest`, mock dependencies and ensure the hypermedia message converter configuration is loaded into the test context.

These assertions verify:

- The request succeeded.
- The client requested HAL and the server returned the matching media type.
- The payload contains the resource data.
- Both `self` and `customer` relations are present.
- The `self` link points to the requested resource.

### Checking content negotiation

Do not inspect only the JSON body. Verify that the server actually returns the media type the client asked for:

~~~java
mockMvc.perform(get("/orders/{orderId}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON));
~~~

If the API supports multiple representations, write dedicated tests for each committed media type. Never assume plain JSON and HAL share the same structure. With HAL, clients expect `_links` and possibly `_embedded`; if the server returns `application/json`, those fields may be absent.

Test error response statuses and media types separately. For example, if the API uses Problem Details, tests should assert `application/problem+json` rather than expecting HAL merely because normal endpoints return HAL.

## Testing relations and hrefs

A representation test must verify both relation names and targets. Simply checking that the JSON contains the string `/orders/` is too weak; that substring might appear in another field or under the wrong relation.

Use JSONPath to assert structure:

~~~java
mockMvc.perform(get("/orders/{orderId}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
~~~

If a relation is a custom relation or uses a CURIE, check the exact relation key clients will see after serialization. For instance, with CURIE prefix `ex`, a relation may appear under `ex:approval`; tests must reflect the published HAL contract.

### Avoiding overly rigid href assertions

The following test is brittle:

~~~java
.andExpect(jsonPath("$._links.self.href")
    .value("http://localhost/orders/" + orderId));
~~~

Host, scheme, or prefix can change due to test environments, TLS termination, or reverse proxies. When the goal is to verify the target resource, check the suffix instead:

~~~java
.andExpect(jsonPath("$._links.self.href")
    .value(endsWith("/orders/" + orderId)));
~~~

If public origin is an essential part of the contract, test it in a dedicated configuration test with explicit forwarded headers. Avoid accidentally locking every representation test to a local hostname.

## Testing embedded resources

`CollectionModel` can serialize elements inside `_embedded`. The collection or item relation depends on relation provider configuration and `@Relation`. Therefore, verify both the relation key and item contents:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "SUBMITTED",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    }
  }
}
~~~

Tests can assert:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0].id").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
        .exists());
~~~

The `orders` key in this example must match the actual relation produced by `@Relation` or `LinkRelationProvider`. If a class name or relation configuration changes, the test catches the unintended contract shift.

For empty collections, verify the exact semantics the API promises. HAL may omit `_embedded` when there are zero items; clients must rely on the collection relation and appropriate metadata rather than assuming a first element always exists.

## Testing pagination

`PagedModel` provides page metadata alongside navigation links. When multiple pages exist, responses typically include `first`, `prev`, `self`, `next`, and `last` depending on current position.

Example first-page response:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "SUBMITTED"
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders?page=0&size=1"
    },
    "next": {
      "href": "/orders?page=1&size=1"
    },
    "last": {
      "href": "/orders?page=4&size=1"
    }
  },
  "page": {
    "size": 1,
    "totalElements": 5,
    "totalPages": 5,
    "number": 0
  }
}
~~~

Tests should verify both metadata and navigation relations:

~~~java
mockMvc.perform(get("/orders?page=0&size=1")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(1))
    .andExpect(jsonPath("$.page.totalPages").value(5))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists());
~~~

On the last page, tests should verify that `next` is omitted when no further page exists. On the first page, `prev` may be absent. Conditional links like these must be verified across pagination states.

Do not assert only that a query string contains `page=1`. What matters is that the `next` relation is published and its href is usable by clients. The server could switch from page numbers to cursors while clients keep navigating via the same relation.

## Testing conditional links

Some links appear only when a resource is in an eligible state or the principal has permission. For example, the `cancel` link appears only when the order has not shipped and the user is allowed to cancel.

For ineligible cases, assert that the relation is absent:

~~~java
mockMvc.perform(get("/orders/{orderId}", shippedOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

For permitted cases, assert that the relation is present:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(get("/orders/{orderId}", cancellableOrderId)
        .with(user("order-owner").authorities(
            new SimpleGrantedAuthority("ORDER_CANCEL")))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());
~~~

The second snippet is a template for applications using Spring Security Test; import `user` from `SecurityMockMvcRequestPostProcessors` and ensure the order fixture belongs to the matching principal. If the policy checks ownership, authority alone is not enough: the fixture must have the right owner.
The variables `shippedOrderId` and `cancellableOrderId` are IDs of two fixtures created before the test; they must reference orders in the corresponding states.

Cover all four scenarios with tests:

- User has permission and resource is in an eligible state: link appears.
- User lacks permission: link is absent.
- User has permission but resource is in an ineligible state: link is absent.
- Different user from owner: link is absent when policy requires ownership.

An absent link does not replace authorization tests on the action endpoint itself. Test direct requests to the action endpoint to confirm they are rejected when the principal lacks permission or resource state is invalid.

## Testing URI templates

When an API publishes a URI template, tests should verify the `templated` attribute and the advertised variables:

~~~json
{
  "_links": {
    "search": {
      "href": "/orders{?status,createdAfter}",
      "templated": true
    }
  }
}
~~~

Example assertion:

~~~java
import static org.hamcrest.Matchers.containsString;

mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(containsString("{?status,createdAfter}")));
~~~

If clients must pass filters via the template, verify that required variables appear in the template. Do not assert only that the `search` link exists, because it could accidentally serialize as a plain URI without variable placeholders.

## Testing affordances and HAL-FORMS

When an API publishes affordances, the representation carries more information than a bare link: HTTP method, target, and input metadata. Checking only `_links.cancel.href` does not prove the client receives enough information to submit the operation.

For HAL-FORMS, tests should:

- Send `Accept` with the HAL-FORMS media type supported by the application.
- Verify the matching `Content-Type` in the response.
- Assert that the action's relation or template is published.
- Verify the HTTP method inside the template.
- Verify required input properties and their described types.
- Verify the affordance is absent when the action is unavailable.

Example compact HAL-FORMS structure:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "cancel": {
      "method": "POST",
      "target": "/order-cancellations/42",
      "properties": [
        {
          "name": "reason",
          "required": true
        }
      ]
    }
  }
}
~~~

Actual paths and template shapes depend on the HAL-FORMS serializer configured in the application. Avoid copying one rigid snapshot across every endpoint; assert essential contract attributes such as method, target relation, and input properties.

## Testing with @WebMvcTest and @SpringBootTest

Use `@WebMvcTest` when you want fast controller and MVC slice tests:

~~~java
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;

@WebMvcTest(OrderController.class)
class OrderControllerWebTest {
    // Mock OrderQueryService and the controller's collaborators.
}
~~~

Slice tests must ensure Spring HATEOAS configuration, message converters, and relevant security setup are loaded properly. If the application's hypermedia configuration sits outside the default slice, import the required configuration into the test.

Use `@SpringBootTest` with `@AutoConfigureMockMvc` when you want to verify the full application wiring, including controller advice, the security filter chain, HATEOAS configuration, and serializers. These tests are slower, making them well suited for key representation contracts.

You do not need `@SpringBootTest` for every tiny assertion. A balanced strategy combines fast assembler unit tests, MVC slice tests per representation type, and integration tests covering critical flows.

## Assertions every representation test suite should cover

A practical checklist:

| Component | Recommended assertion |
|---|---|
| HTTP status | Status matches request outcome and business rules |
| Content type | Matches the media type requested by the client |
| Payload | Key fields have expected values and types |
| `self` | Link to the current resource is present |
| Related links | Relations and hrefs appear when required by contract |
| Conditional links | Links appear or disappear by state and permissions |
| `_embedded` | Collection relation and item structure are accurate |
| Pagination | Page metadata and `next`/`prev` match position |
| URI template | `templated=true` and required variables appear |
| Affordance | Method and input schema are accurately published |
| Error response | Status, media type, problem fields, and support links are valid |
| Security | Links do not expose unauthorized actions; endpoints still enforce permissions |

Not every test needs to assert every single item. Select assertions based on each endpoint's contract and the risk of representation regressions.

## Avoiding brittle tests and oversized snapshots

Full JSON snapshots can catch broad regressions, yet they often create noise whenever field order, hosts, timestamps, or fixture data shift. Snapshots can also tempt teams into bulk-updating baselines without inspecting semantic changes.

Prefer contract-focused assertions:

- Assert relation names instead of searching for arbitrary href strings.
- Assert hrefs point to the right resource rather than pinning unnecessary hostnames.
- Assert pagination metadata instead of locking entire query strings.
- Assert affordance methods and input properties instead of snapshotting every field.
- Use deterministic fixtures for IDs and states.
- Reserve snapshots for large payloads where the full structure is truly a strict contract.

If you do use snapshots, strip or normalize volatile values such as timestamps, dynamic hosts, and random IDs before comparing.

## Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Testing only controller return objects | Misses serializer or media type bugs | Test HTTP responses via MockMvc |
| Asserting only status 200 | Links and payloads can be wrong while tests stay green | Assert content type, relations, and key fields |
| Testing only assemblers | Does not verify `_links` and `_embedded` after serialization | Add MVC/integration tests |
| Hard-coding full absolute hrefs | Tests break on valid host or proxy prefix changes | Assert relations and meaningful URI segments |
| Ignoring relation names | Wrong `@Relation` or relation provider goes undetected | Assert JSONPath by relation key |
| Skipping conditional links | Actions may appear with wrong permissions or state | Test both present and absent link cases |
| Testing only action links | Fails to verify endpoint permission enforcement | Test the action endpoint directly |
| Ignoring `_embedded` | Clients fail to read collections per contract | Assert embedded relations and item structure |
| Testing only the first page | Fails to catch broken `next` or `prev` links | Test first, middle, and last pages |
| Ignoring media types | Clients may receive plain JSON instead of HAL | Assert `Content-Type` |
| Using overly broad snapshots | Noisy tests and obscured contract changes | Assert semantics and normalize dynamic values |
| Missing HATEOAS config in MVC slices | Test setup diverges from production runtime | Import hypermedia config or use integration tests |

## Takeaways

Testing an assembler only checks in-memory objects; it does not prove clients receive the right hypermedia representation. Use MockMvc or integration tests to verify status codes, media types, serialized payloads, relations, hrefs, embedded resources, pagination, URI templates, and affordances. For conditional links, test both presence and absence, and continue testing authorization directly on action endpoints. Assertions should target contract semantics, avoiding locked hostnames or full JSON snapshots unless they are strict contractual guarantees. Strong representation tests catch early regressions whenever Spring HATEOAS configuration, serializers, or controllers change what clients actually observe.

## References

- [Spring HATEOAS – Traverson and client support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client)
- [Spring HATEOAS – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring Boot – Testing the Web Layer](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.with-mock-environment)
- [Spring Framework – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Security – Testing MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)

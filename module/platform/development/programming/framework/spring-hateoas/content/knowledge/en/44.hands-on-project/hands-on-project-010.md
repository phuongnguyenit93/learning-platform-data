# Writing Hypermedia Tests for Spring HATEOAS

An API can return HTTP 200 and valid JSON while still breaking its hypermedia contract: a missing `self` link, an accidentally renamed relation, an action still appearing after an order is cancelled, or a `next` link leading to a non-existent page. Tests that only check status codes and a few data fields will not catch these bugs.

This project asks you to build a test suite for an Orders API using Spring HATEOAS and HAL. You will test relations, hrefs, action visibility conditions, collection and pagination links, content negotiation, Problem Details errors, and follow links returned by the server to advance through workflows.

The goal is to create a test suite that describes how clients discover and use the API. When internal routes change while relations and navigation behavior stay valid, tests should continue to pass.

## 1. Project Goals

Build a test suite for the order management API with the following capabilities:

- Clients start from the API root and discover the orders collection.
- Clients open an order through the provided link.
- Order representations include `self`, a link back to the collection, and appropriate relationships.
- Action links only appear when state and permissions allow.
- Clients follow the action link to execute order cancellation.
- Collections include pagination links accurate for the current page.
- The API returns HAL representations when clients request the matching media type.
- Business errors return Problem Details with a stable `type` URI.
- Tests extract hrefs from responses and follow those links rather than constructing routes manually.

Once complete, a URL change such as `/orders/{id}` to `/api/orders/{id}` should not force you to fix every test simply because the URL string changed. Tests should focus on relations and link behavior.

## 2. Business Context

The order management API has the following states:

| State | Meaning | Action that may appear |
|---|---|---|
| `NEW` | Order was just created | `cancel` |
| `AWAITING_PAYMENT` | Awaiting payment | `pay`, optionally `cancel` |
| `PAID` | Paid | `ship` |
| `SHIPPED` | In transit | `track`, `confirm-delivery` |
| `DELIVERED` | Delivered | `request-return`, `invoice` |
| `CANCELLED` | Cancelled | No cancel action |

This is a sample workflow for the exercise. Real rules must be determined from your application's domain policy.

Endpoints used in the project:

| Endpoint | Purpose |
|---|---|
| `GET /api` | API entry point |
| `GET /api/orders` | Paginated list of orders |
| `GET /api/orders/{id}` | Single order representation |
| `POST /api/orders/{id}/cancel` | Cancel an order if conditions allow |
| `GET /api/orders/{id}/invoice` | View invoice when available |

Tests must not treat those routes as knowledge clients have to know beforehand. They are server-side mappings used to generate links. Clients start from `/api`, read relations, and then use the returned hrefs.

## 3. Hypermedia Contract to Test

### 3.1. API Root

The API root exposes a link to the collection:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/api"
    },
    "https://api.example.test/rels/orders": {
      "href": "https://api.example.test/api/orders"
    }
  }
}
~~~

`https://api.example.test/rels/orders` is an extension relation that clients use to discover the collection. The application should document the meaning of this relation in API documentation or at the relation URI itself.

The API root must use the same relation constant as the assembler so two entry points do not advertise two different names:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiRootController {

    @GetMapping("/api")
    RepresentationModel<?> root() {
        RepresentationModel<?> model = new RepresentationModel<>();
        model.add(linkTo(
            methodOn(ApiRootController.class).root()
        ).withSelfRel());
        model.add(linkTo(OrderController.class)
            .withRel(OrderModelAssembler.ORDERS_REL));
        return model;
    }
}
~~~

### 3.2. Order Representation

An order in `NEW` state where the actor has cancellation permission may return:

~~~json
{
  "id": 42,
  "number": "ORD-0042",
  "state": "NEW",
  "_links": {
    "self": {
      "href": "https://api.example.test/api/orders/42"
    },
    "https://api.example.test/rels/orders": {
      "href": "https://api.example.test/api/orders"
    },
    "https://api.example.test/rels/order-cancellation": {
      "href": "https://api.example.test/api/orders/42/cancel"
    }
  }
}
~~~

An order in `DELIVERED` state must not expose the cancellation link:

~~~json
{
  "id": 42,
  "number": "ORD-0042",
  "state": "DELIVERED",
  "_links": {
    "self": {
      "href": "https://api.example.test/api/orders/42"
    },
    "https://api.example.test/rels/orders": {
      "href": "https://api.example.test/api/orders"
    },
    "invoice": {
      "href": "https://api.example.test/api/orders/42/invoice"
    }
  }
}
~~~

Tests must assert that the `order-cancellation` link is absent in disallowed states. Testing only that the link appears in `NEW` state is insufficient; negative cases must also be tested.

### 3.3. Collection Representation

The collection includes navigation links and embedded items:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "number": "ORD-0042",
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
      "href": "https://api.example.test/api/orders?page=0&size=20"
    },
    "next": {
      "href": "https://api.example.test/api/orders?page=1&size=20"
    },
    "last": {
      "href": "https://api.example.test/api/orders?page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 87,
    "totalPages": 5,
    "number": 0
  }
}
~~~

Tests must verify that the `next` relation appears when another page exists, does not appear on the last page, and its href preserves filters affecting the result.

### 3.4. Successful Actions and Business Errors

When order cancellation succeeds, the response reflects the new state. The cancellation link no longer appears:

~~~json
{
  "id": 42,
  "number": "ORD-0042",
  "state": "CANCELLED",
  "_links": {
    "self": {
      "href": "https://api.example.test/api/orders/42"
    },
    "https://api.example.test/rels/orders": {
      "href": "https://api.example.test/api/orders"
    }
  }
}
~~~

If a client attempts to cancel an already delivered order, the API returns Problem Details:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order cannot be cancelled in its current state."
}
~~~

Tests check `type` because it is the stable problem type identifier. Do not assert the entire `detail` sentence if that text may be translated or refined without changing semantics.

## 4. Preparing Test Dependencies

The project needs Spring Boot test support, Spring MVC Test, and Spring Security Test if actions depend on permissions.

With Gradle:

~~~groovy
dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
}
~~~

If the application uses Spring Boot 3.4 or later, you can use `@MockitoBean` to replace beans with mocks in the test context. For older versions, use `@MockBean` accordingly.

No real database is needed for web-slice contract tests when the query service is mocked. You can add separate integration tests with a test database when verifying queries, transactions, or persistence mappings.

## 5. Preparing Representations and Assembler

Tests must verify a meaningful contract. First, create models and an assembler with stable relations.

Example view model:

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(
    Long id,
    String number,
    OrderState state,
    boolean invoiceAvailable
) {}
~~~

The assembler creates `self` links, collection links, and policy-driven action links:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    static final LinkRelation ORDERS_REL =
        LinkRelation.of("https://api.example.test/rels/orders");

    static final LinkRelation CANCEL_REL =
        LinkRelation.of(
            "https://api.example.test/rels/order-cancellation"
        );

    private final OrderActionPolicy actionPolicy;

    OrderModelAssembler(OrderActionPolicy actionPolicy) {
        this.actionPolicy = actionPolicy;
    }

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {

        EntityModel<OrderView> model = EntityModel.of(order);

        model.add(linkTo(
            methodOn(OrderController.class).one(order.id())
        ).withSelfRel());

        model.add(linkTo(OrderController.class)
            .withRel(ORDERS_REL));

        if (actionPolicy.canCancel(order)) {
            model.add(linkTo(
                methodOn(OrderController.class).cancel(order.id())
            ).withRel(CANCEL_REL));
        }

        if (order.invoiceAvailable()) {
            model.add(linkTo(
                methodOn(OrderController.class).invoice(order.id())
            ).withRel("invoice"));
        }

        return model;
    }

    @Override
    public CollectionModel<EntityModel<OrderView>> toCollectionModel(
            Iterable<? extends OrderView> orders) {

        CollectionModel<EntityModel<OrderView>> collection =
            RepresentationModelAssembler.super.toCollectionModel(orders);

        collection.add(linkTo(OrderController.class).withSelfRel());
        return collection;
    }
}
~~~

`OrderActionPolicy` should answer whether the current actor can perform an action in the current state. The `POST /cancel` endpoint must still check authorization and state when receiving a request. Omitting a link does not replace access control.

Small example policy for this hands-on exercise:

~~~java
@Component
class OrderActionPolicy {

    private final CurrentActor currentActor;

    OrderActionPolicy(CurrentActor currentActor) {
        this.currentActor = currentActor;
    }

    boolean canCancel(OrderView order) {
        return order.state() == OrderState.NEW
            && currentActor.hasAuthority("order:cancel");
    }
}
~~~

## 6. Organizing Web Slice Tests with MockMvc

Use `@WebMvcTest` to test controllers, assemblers, serialization, and HTTP responses without booting the entire application.

Example test skeleton:

~~~java
import static org.mockito.BDDMockito.given;
import static org.mockito.ArgumentMatchers.any;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.domain.Pageable;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import java.util.List;

@WebMvcTest(controllers = {
    ApiRootController.class,
    OrderController.class
})
@Import({
    OrderModelAssembler.class,
    OrderActionPolicy.class
})
@WithMockUser(authorities = "order:cancel")
class OrderHypermediaContractTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderQueryService queryService;

    @MockitoBean
    OrderCommandService commandService;

    @MockitoBean
    CurrentActor currentActor;

    @BeforeEach
    void setUpDefaults() {
        given(queryService.findView(42L)).willReturn(
            new OrderView(42L, "ORD-0042", OrderState.NEW, false)
        );
        given(queryService.findViews()).willReturn(List.of(
            new OrderView(42L, "ORD-0042", OrderState.NEW, false)
        ));
    }

    @Test
    void apiRootPublishesOrdersEntryPoint() throws Exception {
        mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_JSON
            ))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath(
                "$._links['https://api.example.test/rels/orders'].href"
            ).exists());
    }
}
~~~

Depending on application setup, the test slice may need to import security configuration, controller advice, or custom hypermedia configuration. Import only the components needed to test the contract; do not turn a test slice into a replica of the full application context.

If the project uses a Spring Framework version prior to `@MockitoBean`, replace it with `@MockBean` and import the corresponding annotation.

## 7. Testing the Entry Point and Navigating to the Collection

The first test verifies that the API root returns HAL and contains the `orders` relation.

~~~java
@Test
void rootExposesOrdersRelation() throws Exception {

    mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON
        ))
        .andExpect(jsonPath(
            "$._links['https://api.example.test/rels/orders'].href"
        ).exists());
}
~~~

Next, do not hardcode the collection path in the navigation step. Read the href from the root response and call that link:

~~~java
import java.net.URI;

import com.jayway.jsonpath.JsonPath;
import org.springframework.test.web.servlet.MvcResult;

@Test
void followsOrdersLinkFromApiRoot() throws Exception {

    MvcResult rootResult = mockMvc.perform(
            get("/api").accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andReturn();

    String rootJson = rootResult.getResponse().getContentAsString();

    String ordersHref = JsonPath.read(
        rootJson,
        "$._links['https://api.example.test/rels/orders'].href"
    );

    mockMvc.perform(
            get(URI.create(ordersHref))
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON
        ));
}
~~~

MockMvc supports request builders accepting a `URI`. When using absolute hrefs generated by the link builder, tests can follow that exact URI. If the application has a context path or reverse proxy, configure test requests accordingly.

This test checks discoverability: clients learn about the collection through the root relation. If the server changes mappings and the link builder emits a new href, the test still follows the published link.

## 8. Testing Item Representation and Required Relations

Create a fixture for a `NEW` order:

~~~java
@Test
void orderRepresentationContainsRequiredLinks() throws Exception {

    OrderView order = new OrderView(
        42L,
        "ORD-0042",
        OrderState.NEW,
        false
    );

    given(queryService.findView(42L)).willReturn(order);

    mockMvc.perform(
            get("/api/orders/42")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON
        ))
        .andExpect(jsonPath("$.id").value(42))
        .andExpect(jsonPath("$.number").value("ORD-0042"))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath(
            "$._links['https://api.example.test/rels/orders'].href"
        ).exists());
}
~~~

Beyond existence, verify that the href points to the right resource. Use a path-suffix matcher or parse the URI to inspect the path:

~~~java
.andExpect(jsonPath("$._links.self.href")
    .value(org.hamcrest.Matchers.endsWith("/api/orders/42")));
~~~

Avoid checking full `localhost` hosts or random ports if the test environment does not fix those values. If host handling behind a reverse proxy is part of the contract, write dedicated tests for forwarded headers and proxy configuration.

## 9. Testing Action Links by State

A new order can be cancelled:

~~~java
@Test
void exposesCancelRelationWhenOrderCanBeCancelled() throws Exception {

    given(currentActor.hasAuthority("order:cancel")).willReturn(true);

    given(queryService.findView(42L)).willReturn(
        new OrderView(
            42L,
            "ORD-0042",
            OrderState.NEW,
            false
        )
    );

    mockMvc.perform(
            get("/api/orders/42")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.test/rels/order-cancellation'].href"
        ).exists());
}
~~~

A delivered order cannot be cancelled:

~~~java
@Test
void doesNotExposeCancelRelationForDeliveredOrder() throws Exception {

    given(currentActor.hasAuthority("order:cancel")).willReturn(true);

    given(queryService.findView(42L)).willReturn(
        new OrderView(
            42L,
            "ORD-0042",
            OrderState.DELIVERED,
            true
        )
    );

    mockMvc.perform(
            get("/api/orders/42")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.test/rels/order-cancellation']"
        ).doesNotExist())
        .andExpect(jsonPath("$._links.invoice.href").exists());
}
~~~

If relations are shortened using CURIEs, the actual JSON key may be the CURIE name instead of the full URI. Tests must match the configured representation and include a test verifying the CURIE declaration is published.

Do not only assert that `cancel` appears. Negative tests protect the contract against accidentally exposing actions in invalid states.

Add a test for an unauthorized actor. For example, method-level `@WithMockUser` overrides class-level authorities:

~~~java
@Test
@WithMockUser(authorities = "order:read")
void doesNotExposeCancelRelationForReadOnlyActor() throws Exception {

    given(queryService.findView(42L)).willReturn(
        new OrderView(42L, "ORD-0042", OrderState.NEW, false)
    );

    given(currentActor.hasAuthority("order:cancel")).willReturn(false);

    mockMvc.perform(
            get("/api/orders/42").accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.test/rels/order-cancellation']"
        ).doesNotExist());
}
~~~

## 10. Testing Workflow Execution by Following Action Links

A good test does not construct the action URL itself. It reads the link from the representation and calls that URI.

~~~java
import java.net.URI;

import com.jayway.jsonpath.JsonPath;
import org.springframework.test.web.servlet.MvcResult;

@Test
void followsCancelLinkAndReceivesUpdatedRepresentation() throws Exception {

    given(currentActor.hasAuthority("order:cancel")).willReturn(true);

    OrderView newOrder = new OrderView(
        42L,
        "ORD-0042",
        OrderState.NEW,
        false
    );

    OrderView cancelledOrder = new OrderView(
        42L,
        "ORD-0042",
        OrderState.CANCELLED,
        false
    );

    given(queryService.findView(42L)).willReturn(newOrder);
    given(commandService.cancel(42L)).willReturn(cancelledOrder);

    MvcResult detailResult = mockMvc.perform(
            get("/api/orders/42")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andReturn();

    String detailJson =
        detailResult.getResponse().getContentAsString();

    String cancelHref = JsonPath.read(
        detailJson,
        "$._links['https://api.example.test/rels/order-cancellation'].href"
    );

    mockMvc.perform(
            post(URI.create(cancelHref))
                .with(csrf())
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.state").value("CANCELLED"))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath(
            "$._links['https://api.example.test/rels/order-cancellation']"
        ).doesNotExist());
}
~~~

In the test class, `@WithMockUser` establishes an authenticated principal; `.with(csrf())` attaches a CSRF token for POST. If the application uses another authentication mechanism, adjust the annotation or request post-processor accordingly.

Add a test calling the action directly with an actor lacking permission and verify the server rejects the request. This test proves the endpoint is protected independently of whether the assembler advertises the link.

~~~java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

@Test
@WithMockUser(authorities = "order:read")
void cancelEndpointRejectsReadOnlyActor() throws Exception {

    mockMvc.perform(
            post("/api/orders/42/cancel")
                .with(csrf())
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isForbidden());

    verify(commandService, never()).cancel(42L);
}
~~~

A plain HAL link does not self-describe the HTTP method or request body. The test uses POST because the action endpoint contract specifies it. If clients need to discover methods and input schemas from the representation, test affordances or a media type like HAL-FORMS; do not infer methods solely from relation names.

## 11. Testing Collections and Embedded Relations

When the API returns a collection, test both the collection relation and each item's `self` link.

~~~java
@Test
void collectionEmbedsOrdersAndEachOrderHasSelfLink() throws Exception {

    given(queryService.findViews()).willReturn(List.of(
        new OrderView(42L, "ORD-0042", OrderState.NEW, false),
        new OrderView(43L, "ORD-0043", OrderState.PAID, true)
    ));

    mockMvc.perform(
            get("/api/orders")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._embedded.orders.length()").value(2))
        .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists())
        .andExpect(jsonPath("$._embedded.orders[1]._links.self.href").exists());
}
~~~

The `orders` relation inside `_embedded` depends on the relation provider and `@Relation` configuration on the serialized type. If the test receives `orderViews` or another unexpected name, fix the relation configuration instead of editing the test to accept an arbitrary name.

Include an empty collection test:

~~~java
@Test
void emptyCollectionStillExposesNavigationLinks() throws Exception {

    given(queryService.findViews()).willReturn(List.of());

    mockMvc.perform(
            get("/api/orders")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists());
}
~~~

An empty collection still needs a `self` link and appropriate navigation links. Clients must be able to keep exploring the API even when no items exist yet.

## 12. Testing Pagination Links

For paginated endpoints, test at least three scenarios:

| Scenario | Relations to check |
|---|---|
| First page with more pages | `self`, `next`, `last`; usually `first` |
| Middle page | `self`, `prev`, `next`, `first`, `last` |
| Last page | `self`, `prev`, `first`, no `next` |

First page example:

~~~java
@Test
void firstPageContainsNextLink() throws Exception {

    given(queryService.findPage(any(Pageable.class)))
        .willReturn(pageOfOrders(0, 2, 5));

    mockMvc.perform(
            get("/api/orders")
                .param("page", "0")
                .param("size", "2")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.next.href").exists())
        .andExpect(jsonPath("$._links.last.href").exists());
}
~~~

Last page has no next:

~~~java
@Test
void lastPageDoesNotContainNextLink() throws Exception {

    given(queryService.findPage(any(Pageable.class)))
        .willReturn(pageOfOrders(2, 2, 5));

    mockMvc.perform(
            get("/api/orders")
                .param("page", "2")
                .param("size", "2")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.prev.href").exists())
        .andExpect(jsonPath("$._links.next").doesNotExist());
}
~~~

Middle page needs both prev and next:

~~~java
@Test
void middlePageContainsPreviousAndNextLinks() throws Exception {

    given(queryService.findPage(any(Pageable.class)))
        .willReturn(pageOfOrders(1, 2, 5));

    mockMvc.perform(
            get("/api/orders")
                .param("page", "1")
                .param("size", "2")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.first.href").exists())
        .andExpect(jsonPath("$._links.prev.href").exists())
        .andExpect(jsonPath("$._links.next.href").exists())
        .andExpect(jsonPath("$._links.last.href").exists());
}
~~~

In the examples, `pageOfOrders(...)` is a fixture helper creating a `Page<OrderView>` with the matching metadata. Use `PageImpl` or your project's factory to create a page with accurate `totalElements`, `totalPages`, and `number`.

If the endpoint supports filters such as `status=PAID`, test that the `next` href preserves the filter:

~~~java
.andExpect(jsonPath("$._links.next.href")
    .value(org.hamcrest.Matchers.containsString("status=PAID")));
~~~

Do not assert the entire query string in a fixed order unless parameter ordering is part of the contract. You can parse the URI and assert individual query parameters.

## 13. Testing Content Negotiation

The API must return HAL when requested by clients:

~~~java
@Test
void returnsHalWhenClientAcceptsHalJson() throws Exception {

    mockMvc.perform(
            get("/api/orders/42")
                .accept(MediaTypes.HAL_JSON)
        )
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON
        ));
}
~~~

If the API only supports HAL and does not support XML, verify that requests asking for XML are rejected:

~~~java
@Test
void rejectsUnsupportedRepresentationType() throws Exception {

    mockMvc.perform(
            get("/api/orders/42")
                .accept(MediaType.APPLICATION_XML)
        )
        .andExpect(status().isNotAcceptable());
}
~~~

The result depends on the installed message converters. If the application intentionally supports XML, do not enforce this 406 expectation. Tests must reflect the media types actually advertised in the contract.

In addition, verify that the response has the matching `Content-Type` and that relations are serialized in HAL. Plain JSON with status 200 does not prove a response is HAL.

## 14. Testing Problem Details and Error Links

When an action is invalid for the state, tests must check both the HTTP status and the problem type:

~~~java
@Test
void cancellingDeliveredOrderReturnsProblemDetails() throws Exception {

    given(commandService.cancel(42L))
        .willThrow(new OrderStateConflictException());

    mockMvc.perform(
            post("/api/orders/42/cancel")
                .with(csrf())
                .accept(MediaType.valueOf("application/problem+json"))
        )
        .andExpect(status().isConflict())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.valueOf("application/problem+json")
        ))
        .andExpect(jsonPath("$.type").value(
            "https://api.example.test/problems/order-state-conflict"
        ))
        .andExpect(jsonPath("$.status").value(409));
}
~~~

If the API exposes documentation links via the HTTP `Link` header, check the `describedby` relation:

~~~java
.andExpect(header().string(
    HttpHeaders.LINK,
    org.hamcrest.Matchers.containsString("rel=\"describedby\"")
));
~~~

Tests should distinguish validation errors, authentication errors, authorization errors, and state conflicts. Do not lump all errors into the same problem type if clients need different handling behavior.

## 15. Testing Relations Without Depending on JSON Key Order

A response may serialize links in a different order after implementation changes. Element ordering inside `_links` should not be a test assertion unless the application contract explicitly mandates it.

Avoid writing assertions like:

~~~java
.andExpect(jsonPath("$._links[0].rel").value("self"));
~~~

HAL represents `_links` as an object indexed by relation. Assert relations directly:

~~~java
.andExpect(jsonPath("$._links.self.href").exists())
.andExpect(jsonPath("$._links.next.href").exists());
~~~

For extension relation URIs containing special characters, use JSONPath bracket notation:

~~~java
.andExpect(jsonPath(
    "$._links['https://api.example.test/rels/order-cancellation'].href"
).exists());
~~~

Do not compare the entire JSON against a large literal string when only a few relations are key contract elements. Selective field assertions make tests resilient to property reordering and unrelated fields.

## 16. Writing Helpers to Keep Tests Readable

If multiple tests extract hrefs, create a helper:

~~~java
private String linkHref(
        MvcResult result,
        String relationJsonPath) throws Exception {

    return JsonPath.read(
        result.getResponse().getContentAsString(),
        relationJsonPath
    );
}
~~~

Usage:

~~~java
MvcResult result = mockMvc.perform(
        get("/api").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andReturn();

String ordersHref = linkHref(
    result,
    "$._links['https://api.example.test/rels/orders'].href"
);
~~~

Helpers should only eliminate boilerplate. Do not create an overly abstract test DSL that obscures which relation a test is checking.

You can add a helper to parse URIs:

~~~java
private URI linkUri(MvcResult result, String relationPath)
        throws Exception {

    return URI.create(linkHref(result, relationPath));
}
~~~

From that URI, tests can call the endpoint with the matching request builder.

## 17. Testing Multi-Step Client Traversal

A HATEOAS client should not know every route upfront. Traversal tests simulate how a client uses the API:

1. Call the API root.
2. Read the `orders` relation.
3. Call the collection href.
4. Pick an order inside `_embedded`.
5. Read the item's `self` relation.
6. Call the self href to fetch the detailed representation.
7. If the `order-cancellation` relation exists, follow that href to cancel.
8. Read the post-cancellation response and verify the relation is gone.

Traversal snippet example:

~~~java
given(currentActor.hasAuthority("order:cancel")).willReturn(true);
given(commandService.cancel(42L)).willReturn(
    new OrderView(42L, "ORD-0042", OrderState.CANCELLED, false)
);

MvcResult root = mockMvc.perform(
        get("/api").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andReturn();

String ordersHref = linkHref(
    root,
    "$._links['https://api.example.test/rels/orders'].href"
);

MvcResult collection = mockMvc.perform(
        get(URI.create(ordersHref)).accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andReturn();

String orderSelfHref = JsonPath.read(
    collection.getResponse().getContentAsString(),
    "$._embedded.orders[0]._links.self.href"
);

MvcResult detail = mockMvc.perform(
        get(URI.create(orderSelfHref)).accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andReturn();

String cancelHref = linkHref(
    detail,
    "$._links['https://api.example.test/rels/order-cancellation'].href"
);

mockMvc.perform(
        post(URI.create(cancelHref))
            .with(csrf())
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.state").value("CANCELLED"))
    .andExpect(jsonPath(
        "$._links['https://api.example.test/rels/order-cancellation']"
    ).doesNotExist());
~~~

At the final step, the test reads the action link from `detail` and calls that exact href. The test does not assemble `/api/orders/42` from the ID.

This is an HTTP-layer integration test. It exercises multiple components at once: controller, assembler, relation provider, serialization, and navigation. When it fails, keep smaller focused tests for each contract aspect to pinpoint the cause faster.

## 18. Distinguishing Unit Tests, Web Slices, and Integration Tests

You do not need one test type for every goal.

| Test type | Should verify | Should not be used to |
|---|---|---|
| Policy unit test | Whether state and permissions allow an action | Verify URIs or HAL serialization |
| Assembler unit test | Relations and links generated from input data | Verify HTTP content negotiation |
| `@WebMvcTest` + MockMvc | Status, headers, HAL JSON, relations, hrefs, error responses | Verify real database queries |
| `@SpringBootTest` | End-to-end flows and integrated configuration | Replace all focused tests |
| Client traversal test | Clients can discover and follow links | Check every implementation detail |

`WebMvcLinkBuilder` requires a request context when building certain URIs. If you call an assembler directly in a unit test without servlet request attributes, the test may fail even though the assembler works in real requests. You can bind a `MockHttpServletRequest` to `RequestContextHolder`, or test the assembler through MockMvc to get a natural request context.

Do not turn every assembler test into a full Spring context test. Use unit tests for policies and pure mapping, and HTTP tests to verify real links.

## 19. Minimum Test Matrix

Before finishing, the test suite must cover at least the following cases:

| Group | Case | Expectation |
|---|---|---|
| Entry point | `GET /api` | Has `self` and the orders extension relation |
| Traversal | Follow orders href | Collection returns 200 |
| Item | Existing order | Has `self` and collection relation |
| Conditional link | Order `NEW` | Has cancellation relation when actor is authorized |
| Conditional link | Order `DELIVERED` | Does not have cancellation relation |
| Action | Follow cancellation href | Order transitions to `CANCELLED` |
| Action | Cancel delivered order | 409 Problem Details |
| Collection | With items | Embedded relation is correct |
| Collection | Empty | Still has self link |
| Pagination | First page | Has next if more pages exist |
| Pagination | Last page | Does not have next |
| Filter | With query filter | Next link preserves filter |
| Media type | Accept HAL | Content-Type HAL |
| Media type | Unsupported Accept XML | 406 |
| Error | Conflict | Correct and stable type URI |
| Link integrity | Follow self href | Target resource exists |

A passing exercise must include both positive and negative tests. Tests that only assert link presence miss the common bug where an action remains after state transitions.

## 20. Extension Exercises

After completing the minimum test suite, implement the following additions:

**A. Checking permissions per actor**

- An actor with `order:cancel` sees the cancellation link when state permits.
- A read-only actor does not see action links.
- Calling the POST action with an unauthorized actor is still rejected.
- Even if a client holds an old link, the server checks permissions at execution time.

**B. Checking links and pagination**

- Change page size.
- Use a status filter.
- Follow the `next` link and verify page number increases.
- On the last page, verify `next` is absent.
- Follow the `prev` link and verify returning to the previous page.

**C. Checking URIs after changing mappings**

Change the controller's base mapping from `/api/orders` to `/api/v2/orders`. Traversal tests must not require manual edits to collection or item URLs. Tests should only change if relations or contract behavior intentionally change.

**D. Checking CURIEs**

If the API uses CURIEs for extension relations:

- Verify `_links.curies` is advertised.
- Verify shortened relations appear with expected names.
- Verify the CURIE href expands to the right relation URI.
- Do not let clients depend on CURIE order in JSON.

**E. Checking affordances**

If the API exposes HAL-FORMS:

- Verify action affordances have the right method.
- Verify templates or input properties are advertised.
- Verify unavailable actions do not appear.
- Send requests matching form metadata and verify server handling.

## 21. Grading Rubric

Evaluate work using the following criteria:

| Criterion | Points |
|---|---:|
| Entry point and relation traversal work | 15 |
| Item/collection and embedded relation tests | 15 |
| Conditional actions have positive and negative tests | 20 |
| Pagination links and filters are tested | 15 |
| Content negotiation and Problem Details | 10 |
| Client traversal uses real hrefs | 15 |
| Readable tests with low implementation coupling | 10 |
| **Total** | **100** |

The test suite passes when:

- All mandatory tests run and succeed.
- No test manually constructs routes to traverse the API.
- Action links accurately reflect state and permissions.
- Tests verify both link presence and link absence.
- Empty collection and pagination tests preserve navigation paths.
- Error tests verify stable problem types.
- Internal mapping changes do not break traversal tests as long as the contract holds.

## 22. Deliverables

Complete and store the following components in the project:

1. `OrderHypermediaContractTest` testing root, item, collection, and action.
2. Pagination link tests for first, middle, and last pages.
3. Content negotiation tests for HAL and unsupported media types.
4. Problem Details tests for state conflict errors.
5. A traversal test following links from root through action.
6. Fixtures or factories creating Orders in various states.
7. A short report listing tested relations and positive/negative cases.
8. Test suite execution results.

In your report, document one hypermedia bug discovered by the tests, its root cause, and how it was fixed. Examples: a cancellation link still appearing after an order transitions to `CANCELLED`, a collection relation serializing under an unintended name, or a pagination `next` link dropping filters.

## 23. Execution Workflow

Work through the project in order so each contract layer is verified before adding complex scenarios:

1. Create fixtures for `NEW`, `AWAITING_PAYMENT`, `DELIVERED`, and `CANCELLED`.
2. Create the web test slice with MockMvc.
3. Test the API root and relation to the collection.
4. Test item representations, self links, and basic relations.
5. Test action links by state and actor.
6. Follow action hrefs to execute workflows.
7. Test collections, embedded relations, and empty collections.
8. Test pagination links and filter preservation.
9. Test HAL content negotiation.
10. Test Problem Details and error type URIs.
11. Write a traversal test from root to action.
12. Run the full test suite and document contract bugs found.

Good hypermedia tests describe how clients use the API through relations and hrefs. They protect relation semantics, action availability rules, pagination, media types, and error representations. When tests follow links the server actually advertises, the development team can refactor routes and controller organization while keeping the navigation contract stable for clients.

## References

- [Spring HATEOAS Reference](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API — MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [Spring HATEOAS API — RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)

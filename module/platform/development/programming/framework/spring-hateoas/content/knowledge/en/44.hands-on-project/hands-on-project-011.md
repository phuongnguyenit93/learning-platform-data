# Trying Client Traversal

## Project Goals

In this project, you will build a Java client using Spring HATEOAS Traverson to navigate a REST API via links advertised by the server. The client starts from an entry point URI, looks up the `orders` relation, loads the collection, and continues by following the `self` link of the first item in the collection.

The goal is for the client to discover the API via hypermedia. The client only needs to know the initial entry point URI and the relations defined by the API contract; it never manually builds paths like `/api/orders/101` to call a specific order.

After completion, you will be able to:

- Create an API root exposing relations to collections.
- Create a HAL collection with clearly named relations.
- Use Traverson to follow one or more relations.
- Use JSONPath to select the self link of an embedded item.
- Deserialize generic representations using `ParameterizedTypeReference`.
- Test client traversal over real HTTP using a random port.
- Recognize where clients still depend on relation and media type contracts.

## Problem Statement

A store exposes an orders API. The server has collection and item read endpoints, yet clients should not know each endpoint's route in advance.

Build the following flow:

~~~text
API entry point
    |
    | relation: orders
    v
Orders collection
    |
    | self link of first item in _embedded.orders
    v
Order item
~~~

The client must execute the steps using links in responses:

1. Call the entry point URI.
2. Find the `orders` relation and follow its href.
3. Receive the collection representation.
4. Find the `self` link of the first item in the embedded `orders` relation.
5. Follow that `self` link and deserialize the order item.

If the server changes the collection or item paths while preserving the relations and entry point, the client can still continue navigating.

## Project Setup

Create a Spring Boot application using Java 17 or higher and Spring MVC. Use Spring Boot dependency management to select compatible versions:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-hateoas")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

Create an example package:

~~~text
com.example.orders
  OrderApiApplication.java
  ApiRoot.java
  ApiRootController.java
  Order.java
  OrderStatus.java
  OrderResponse.java
  OrderService.java
  OrderModelAssembler.java
  OrderController.java
  OrderTraversalClient.java
  OrderTraversalClientTest.java
~~~

The project uses one application to run the API and a client component to call the API over HTTP. The integration test boots the server on a random port and creates Traverson with the corresponding root URI. This verifies both HAL generation on the server and real link discovery and traversal by the client.

## Step 1: Create Order Data

Create the status enum:

~~~java
package com.example.orders;

public enum OrderStatus {
    PENDING,
    PAID,
    SHIPPED
}
~~~

Create the domain record:

~~~java
package com.example.orders;

import java.math.BigDecimal;

public record Order(
        Long id,
        String customerName,
        BigDecimal total,
        OrderStatus status) {
}
~~~

Create the DTO used in representations:

~~~java
package com.example.orders;

import java.math.BigDecimal;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderResponse(
        Long id,
        String customerName,
        BigDecimal total,
        OrderStatus status) {
}
~~~

The `Relation` annotation declares the relations used when embedding items into a HAL collection. In this lesson, the collection relation is `orders`, so the client can locate items via the JSONPath `$._embedded.orders`.

The service uses in-memory sample data:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final List<Order> orders = List.of(
            new Order(
                    101L,
                    "Nguyen An",
                    new BigDecimal("125000.00"),
                    OrderStatus.PAID),
            new Order(
                    102L,
                    "Tran Binh",
                    new BigDecimal("89000.00"),
                    OrderStatus.PENDING),
            new Order(
                    103L,
                    "Le Chi",
                    new BigDecimal("245000.00"),
                    OrderStatus.SHIPPED));

    public List<Order> findAll() {
        return orders;
    }

    public Optional<Order> findById(Long id) {
        return orders.stream()
                .filter(order -> order.id().equals(id))
                .findFirst();
    }
}
~~~

## Step 2: Create the Assembler for Item Resources

The assembler converts `Order` into an `EntityModel` and adds a `self` link based on controller mappings:

~~~java
package com.example.orders;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse response = new OrderResponse(
                order.id(),
                order.customerName(),
                order.total(),
                order.status());

        return EntityModel.of(
                response,
                linkTo(methodOn(OrderController.class)
                        .findById(order.id()))
                        .withSelfRel());
    }
}
~~~

The client will not call this mapping directly with a manually constructed URI. It will extract the `self` link's `href` from the representation returned by the server.

## Step 3: Create the API Root

The API root is the starting point preconfigured on the client. It does not need to list every endpoint; it only needs to advertise high-level relations that clients can discover.

Create the representation model for the root:

~~~java
package com.example.orders;

import org.springframework.hateoas.RepresentationModel;

public class ApiRoot extends RepresentationModel<ApiRoot> {
}
~~~

Create the controller:

~~~java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
public class ApiRootController {

    @GetMapping("/")
    public ApiRoot root() {
        ApiRoot model = new ApiRoot();
        model.add(linkTo(methodOn(OrderController.class)
                .findAll())
                .withRel("orders"));
        return model;
    }
}
~~~

The `orders` relation points to the collection resource. If the collection later moves from `/api/orders` to `/store/orders`, only the controller mapping and link builder update; the client still starts from the `orders` relation.

## Step 4: Create the Controller for Collection and Item

The controller provides two endpoints:

~~~java
package com.example.orders;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orders;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orders,
            OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderResponse>> findAll() {
        List<Order> result = orders.findAll();
        CollectionModel<EntityModel<OrderResponse>> collection =
                assembler.toCollectionModel(result);

        collection.add(linkTo(methodOn(OrderController.class)
                .findAll())
                .withSelfRel());

        return collection;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> findById(@PathVariable Long id) {
        Order order = orders.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Order not found"));

        return assembler.toModel(order);
    }
}
~~~

The collection has its own `self` relation. Each item produced via the assembler has its own `self` link. The `Relation` annotation on `OrderResponse` causes the embedded collection to be published under the `orders` key.

Create the startup class:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderApiApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApiApplication.class, args);
    }
}
~~~

## Step 5: Observe HAL Representations

Start the server and call the API root:

~~~bash
curl -i -H "Accept: application/hal+json" \
  http://localhost:8080/
~~~

The response looks like:

~~~http
HTTP/1.1 200
Content-Type: application/hal+json

{
  "_links": {
    "orders": {
      "href": "http://localhost:8080/api/orders"
    }
  }
}
~~~

The client only knows the root URI. It discovers the collection via the `orders` relation.

Call the collection to inspect embedded items:

~~~bash
curl -i -H "Accept: application/hal+json" \
  http://localhost:8080/api/orders
~~~

Abbreviated response:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 101,
        "customerName": "Nguyen An",
        "total": 125000.00,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/101"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders"
    }
  }
}
~~~

In the real response, the collection contains all three sample orders. Each item has its own `self` link. The client will locate this `self` link inside the embedded `orders` relation and follow the provided href.

## Step 6: Write the Client Using Traverson

Traverson takes an entry point URI and the media type the client wishes to use. It sends requests with the matching `Accept` header, looks up relations in the current representation, and follows hrefs to the next representation.

Create `OrderTraversalClient`:

~~~java
package com.example.orders;

import java.net.URI;
import java.util.Objects;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

public class OrderTraversalClient {

    private static final ParameterizedTypeReference<
            CollectionModel<EntityModel<OrderResponse>>> ORDERS_TYPE =
            new ParameterizedTypeReference<>() {
            };

    private static final ParameterizedTypeReference<
            EntityModel<OrderResponse>> ORDER_TYPE =
            new ParameterizedTypeReference<>() {
            };

    private final Traverson traverson;

    public OrderTraversalClient(URI apiRootUri) {
        this.traverson = new Traverson(apiRootUri, MediaTypes.HAL_JSON);
    }

    public CollectionModel<EntityModel<OrderResponse>> findOrders() {
        return Objects.requireNonNull(
                traverson.follow("orders").toObject(ORDERS_TYPE),
                "The orders relation did not return a collection");
    }

    public EntityModel<OrderResponse> findFirstOrder() {
        return Objects.requireNonNull(
                traverson
                        .follow("orders")
                        .follow("$._embedded.orders[0]._links.self.href")
                        .toObject(ORDER_TYPE),
                "The first embedded order could not be traversed");
    }
}
~~~

The `findOrders()` method follows the `orders` relation and deserializes the collection into `CollectionModel<EntityModel<OrderResponse>>`. `ParameterizedTypeReference` retains generic type information so the message converter knows the target structure.

The `findFirstOrder()` method performs two hops:

1. `follow("orders")` loads the collection advertised by the API root.
2. `follow("$._embedded.orders[0]._links.self.href")` reads the `self` href of the first item in the collection and fetches that item.

The JSONPath in the second hop begins with `$`. Traverson uses it to locate a URI within the current representation. It does not require the client to know that the item endpoint is `/api/orders/{id}`.

The client still knows certain parts of the contract: the `orders` relation, the embedded `orders` relation, and the HAL JSON media type. Hypermedia does not eliminate all contract knowledge; it eliminates dependence on manually assembling concrete URIs.

## Step 7: Test Traversal Over Real HTTP

Use a Spring Boot test with a random port so the server starts on a test-environment-assigned port. Traverson calls the server over real HTTP instead of invoking controllers directly:

~~~java
package com.example.orders;

import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderTraversalClientTest {

    @LocalServerPort
    private int port;

    @Test
    void discoversCollectionAndTraversesToFirstOrder() {
        URI rootUri = URI.create("http://localhost:" + port + "/");
        OrderTraversalClient client = new OrderTraversalClient(rootUri);

        var orders = client.findOrders();
        assertThat(orders.getContent()).hasSize(3);

        EntityModel<OrderResponse> firstOrder = client.findFirstOrder();

        assertThat(firstOrder.getContent()).isNotNull();
        assertThat(firstOrder.getContent().id()).isEqualTo(101L);
        assertThat(firstOrder.getRequiredLink(IanaLinkRelations.SELF)
                .getHref())
                .endsWith("/api/orders/101");
    }
}
~~~

The test only builds the entry point URI using the random port. The client finds the collection and item through links. The final assertion verifies that the received item has a `self` link pointing to the right order.

By default, Traverson uses `RestTemplate` with message converters matching the media types passed to its constructor. If an application needs authentication headers, timeouts, or custom HTTP client configuration, you can pass custom `RestOperations` via `setRestOperations(...)` and add request headers for traversal via `withHeaders(...)`.

## Step 8: Run and Observe

Start the application:

~~~bash
./gradlew bootRun
~~~

Run the integration test:

~~~bash
./gradlew test --tests "com.example.orders.OrderTraversalClientTest"
~~~

When the test passes, the client has navigated from root to collection and then to item using two server-advertised relations/hrefs. No code in `OrderTraversalClient` constructs collection or item URIs.

## Step 9: Try Changing the Route

Change the class-level mapping in `OrderController`:

~~~java
@RequestMapping("/store/orders")
~~~

Do not edit `ApiRootController`, `OrderTraversalClient`, or the JSONPath traversal. Re-run the integration test.

Expected outcome:

- The API root still exposes the `orders` relation.
- The href of the `orders` relation automatically updates to the new mapping.
- Each item's `self` link also updates to the new mapping.
- The client still locates the collection and item using the same relations.

This is the practical benefit of client traversal: clients rely on server-advertised relations rather than paths hardcoded in source code.

## Completion Criteria

- [ ] The application starts with Spring MVC and Spring HATEOAS.
- [ ] `GET /` returns the API root with the `orders` relation.
- [ ] `GET` collection returns HAL JSON with the embedded `orders` relation.
- [ ] Each item in the collection has a `self` link.
- [ ] `OrderTraversalClient` uses `Traverson` with `MediaTypes.HAL_JSON`.
- [ ] The client loads the collection with `follow("orders")`.
- [ ] The client loads the item via JSONPath to the embedded `self` href.
- [ ] Generic responses are deserialized with `ParameterizedTypeReference`.
- [ ] The integration test runs over a random HTTP port and passes.
- [ ] Changing the collection mapping requires no client traversal changes.

## Extension Challenges

After completing the basic flow, extend it:

1. Add a `customer` relation to each order and use Traverson to follow it and load the customer.
2. Add a `search` relation with a URI template, then use `Hop` and `withTemplateParameters(...)` to pass filters.
3. Add pagination and have the client follow the `next` relation until no more pages remain.
4. Pass an `Authorization` header with `withHeaders(...)` and verify traversal works against protected endpoints.
5. Replace HAL with another server-supported hypermedia media type, and configure Traverson with that media type.
6. Add a test when the collection is empty so the client handles having no embedded items without assuming index 0 always exists.

## Common Mistakes

- **Traverson cannot find the relation:** check that the API root exposes the right relation and the client requests the appropriate media type.
- **Missing embedded key `orders`:** check the `Relation` annotation and collection relation name in HAL JSON.
- **JSONPath cannot find `self` href:** check that the collection response has items and each item has a `self` link.
- **Cannot deserialize generic models:** use `ParameterizedTypeReference` instead of raw `Class`.
- **Client still builds item URIs:** use a JSONPath hop to extract `self` href from the embedded resource.
- **Test cannot connect to server:** use `RANDOM_PORT` and `LocalServerPort`; do not use MockMvc for Traverson because Traverson executes real HTTP requests.
- **Client receives an unexpected media type:** construct Traverson with `MediaTypes.HAL_JSON` and verify the server returns a compatible `Content-Type`.
- **Empty collection causes index error:** check that the collection has elements before performing a JSONPath hop to the first item.
- **Route change breaks the client:** find where the client still builds URLs manually; keep only the entry point URI as initial configuration.

## Deliverables

Complete the API root, collection, and item endpoints; the assembler generating `self` links; the Traverson client; and the random-port integration test. Capture HAL responses for the root and collection, traversal test results to the item, and one mapping change without modifying the client.

In a brief write-up, explain which relation or JSONPath each hop used, which URI the client knew from initial configuration, and why following hrefs reduces client coupling to server route structures.

Client traversal is how HATEOAS is realized on the API consumer side. By starting from an entry point and following relations to each resource, the client lets the server guide the way with hypermedia links. Traverson helps automate that request chain, while integration tests prove the navigation flow works over real HTTP.

## References

- Spring HATEOAS Reference Documentation, Traverson: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson
- Spring HATEOAS API, Traverson: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html
- Spring HATEOAS API, Traverson.TraversalBuilder: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.TraversalBuilder.html
- Spring HATEOAS API, Relation: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html
- Spring Boot Reference Documentation, Spring HATEOAS: https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html

# Adding Self Links

## Project Goals

In this hands-on exercise, you will build a small REST API to read orders and add self links using Spring HATEOAS. Clients receive a representation containing the order data along with the URI pointing back to that resource itself. For collections, the API also exposes the collection's self link and a separate self link for each item.

You will implement a complete flow: creating endpoints, writing a representation assembler, generating links from controller mappings, calling the API with an HTTP client, and testing HAL responses with MockMvc.

After completion, you will be able to:

- Build a self link for an item using WebMvcLinkBuilder.
- Use RepresentationModelAssembler to separate representation creation from the controller.
- Build a self link for a collection.
- Understand why URIs should not be hardcoded in the assembler.
- Test self links on both items and collections.
- Follow server-returned hrefs to navigate to resources.

## Problem Statement

A store has an API for reading orders. Currently, clients must assemble URIs from IDs to know each order's address. If the server changes a route or adds a context path, clients must update their URI construction logic.

Modify the API so that every response advertises the resource's address:

- GET /api/orders/{id} returns an order with a self relation.
- GET /api/orders returns a collection with a self relation.
- Each order embedded in the collection also has its own self relation.
- If the ID does not exist, the API returns 404.

Clients will use the href in the self relation as the source URI to access the resource. Clients do not need to know the rules for constructing paths from IDs.

## Project Setup

Create a Spring Boot application using Java 17 or higher and Spring MVC. Add the following dependencies; let Spring Boot dependency management select compatible versions:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-hateoas")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

If the project uses Maven, add the equivalent starters to pom.xml and use the Spring Boot parent or BOM to manage versions. Do not pick a Spring HATEOAS version separately from the Spring Boot release train.

Create an example package:

~~~text
com.example.orders
  OrderApiApplication.java
  Order.java
  OrderStatus.java
  OrderResponse.java
  OrderService.java
  OrderModelAssembler.java
  OrderController.java
  OrderControllerTest.java
~~~

## Step 1: Create the Domain Model and Sample Data

The project uses in-memory data to stay focused on hypermedia. Create the status enum:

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

Create the DTO for responses:

~~~java
package com.example.orders;

import java.math.BigDecimal;

public record OrderResponse(
        Long id,
        String customerName,
        BigDecimal total,
        OrderStatus status) {
}
~~~

The service provides two read operations:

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

In a real application, the service can call a repository or query service. The important point of this exercise is that the assembler receives an already-loaded Order; the assembler does not query data itself.

## Step 2: Create an Assembler with a Self Link

Create OrderModelAssembler:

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

Read the link-building part carefully:

- methodOn(OrderController.class).findById(order.id()) describes the controller method to link to. Spring HATEOAS uses proxy invocation to read the mapping; the controller method is not executed at this step.
- linkTo(...) turns the mapping into a URI based on the MVC configuration and request context.
- withSelfRel() attaches the standard self relation to the link.
- EntityModel.of(...) wraps the DTO and the link into a representation model.

The assembler only converts Order into OrderResponse and adds links. URIs are not constructed by concatenating strings like "/api/orders/" + order.id(), because that forces the assembler to know the route and breaks easily when routes or context paths change.

## Step 3: Create the Controller for Item and Collection

The controller calls the service to retrieve data and delegates to the assembler to create item representations:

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

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> findById(@PathVariable Long id) {
        Order order = orders.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Order not found"));

        return assembler.toModel(order);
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
}
~~~

There are two levels of self links in the API:

1. The item self link is created in OrderModelAssembler.toModel(...). It points to GET /api/orders/{id}.
2. The collection self link is added in findAll(). It points to GET /api/orders.

toCollectionModel(...) invokes the assembler for each Order, so every item in the collection gets its own self link. The collection link is added after the collection model is constructed.

Create the application startup class:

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

## Step 4: Run the API and Observe Responses

Start the application and call the item endpoint:

~~~bash
curl -i -H "Accept: application/hal+json" \
  http://localhost:8080/api/orders/101
~~~

The response looks like:

~~~http
HTTP/1.1 200
Content-Type: application/hal+json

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
~~~

Next, call the collection:

~~~bash
curl -i -H "Accept: application/hal+json" \
  http://localhost:8080/api/orders
~~~

The collection has its own self link. Each embedded item also has its own self link. The embedded relation name is inferred by Spring HATEOAS from the data type; clients should not hardcode the embedded relation name if the API advertises another relation.

Test a non-existent ID:

~~~bash
curl -i -H "Accept: application/hal+json" \
  http://localhost:8080/api/orders/999
~~~

The expected result is HTTP 404. Do not return an empty representation or a self link pointing to a non-existent order.

## Step 5: Test Self Links with MockMvc

Create an integration test using the real application with in-memory data:

~~~java
package com.example.orders;

import static org.hamcrest.Matchers.endsWith;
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
class OrderControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void itemResponseContainsSelfLink() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", 101L)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(101))
                .andExpect(jsonPath("$._links.self.href",
                        endsWith("/api/orders/101")));
    }

    @Test
    void collectionResponseContainsSelfLink() throws Exception {
        mockMvc.perform(get("/api/orders")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href",
                        endsWith("/api/orders")));
    }

    @Test
    void unknownOrderReturnsNotFound() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", 999L)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isNotFound());
    }
}
~~~

The tests verify that the self relation is present and its href ends with the expected path. Do not compare the entire absolute URL because hostname, port, and context path can differ across developer machines, test environments, and production.

If you want to inspect the self link of each item in the collection, read the JSON body and iterate over the embedded array using the response's actual relation. Verify that each item has its own href matching its ID.

## Step 6: Try Navigating via href

A HATEOAS client should obtain URIs from responses. For example, after receiving an item response:

1. Read the `_links.self.href` field.
2. Use that href for the next request when reloading the resource.
3. Do not reconstruct the URI from the ID and a hardcoded route in the client.

For collections, the client starts from the collection URI, reads embedded items, and follows the self link of the item to open. When the API changes its route while preserving the self relation, the client continues working without knowing how to assemble the new path.

Try changing the controller mapping from /api/orders to /store/orders. Re-run the tests and observe that hrefs are generated from the new mapping. Clients using links from responses can still navigate via the new URIs.

## Completion Criteria

- [ ] The application starts cleanly with Spring MVC and Spring HATEOAS.
- [ ] GET /api/orders/101 returns HTTP 200 and the HAL JSON media type.
- [ ] The item response contains a self relation.
- [ ] The self href points to the item endpoint.
- [ ] GET /api/orders returns a collection with a self relation.
- [ ] Items in the collection have their own self links.
- [ ] GET /api/orders/999 returns HTTP 404.
- [ ] MockMvc tests for item, collection, and not-found all pass.
- [ ] The assembler does not hardcode URIs and does not query repositories.
- [ ] Clients can extract hrefs from responses to navigate.

## Extension Challenges

After completing the basic requirements, try extending on your own:

1. Add a GET /api/orders/{id}/customer endpoint and a customer relation to the item. Build the URI with methodOn rather than string concatenation.
2. Add pagination to the collection and verify the self link preserves current page, size, and filters.
3. Mount the application under the /shop context path and verify self links include the proper context path.
4. Write a client test that uses only the self relation to load an item, without knowing the specific route.
5. Write a test verifying that when mappings change, hrefs in responses update to match the mapping while relations remain intact.

## Common Mistakes

- **Missing _links in JSON:** verify that the request Accept header is application/hal+json and the application includes the Spring HATEOAS starter.
- **Wrong path in self link:** check class-level and method-level RequestMapping; build URIs from methodOn to avoid hardcoded routes.
- **Collection has a self link but items do not:** ensure the assembler is used via toCollectionModel(...) and toModel(...) adds the self link.
- **Href has an unexpected host or port:** check forwarded headers, reverse proxies, and base URL configuration in the deployment environment.
- **Item endpoint returns 200 for a non-existent ID:** the service must signal not found and the controller must map it to 404.
- **Tests depend on hostname:** use endsWith or check the URI path instead of comparing the full absolute URL.
- **Clients still construct URIs:** replace that logic by reading href from the self relation.

## Deliverables

Complete the source code for the model, service, assembler, controller, and integration tests. Capture the two HAL responses for the item and the collection, along with test results for the non-existent ID case. In a short write-up, explain where the item self link is created, where the collection self link is created, and how clients follow the href advertised by the server.

The self link is the fundamental navigation point of a resource representation. Through this small project, you have let the server advertise URIs from actual mappings, delegated item representation assembly to the assembler, and enabled clients to use links instead of guessing URL structures.

## References

- Spring HATEOAS Reference Documentation, Building links in Spring MVC: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder
- Spring HATEOAS Reference Documentation, Representation models: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models
- Spring HATEOAS API, RepresentationModelAssembler: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html
- Spring Boot Reference Documentation, Spring HATEOAS: https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html

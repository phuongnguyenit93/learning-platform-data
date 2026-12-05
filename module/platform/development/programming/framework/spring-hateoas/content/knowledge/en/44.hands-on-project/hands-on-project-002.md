# Designing the API Root

In this hands-on project, you will build the entry point for an order management REST API using Spring HATEOAS. Clients only need to know the initial URI `/api`; from the API root, clients discover the orders collection, the customers collection, and then follow links on each resource to continue navigating.

The API root is a hypermedia resource that serves as the starting point of the API. It describes the entry points clients can access and lays the foundation for the server to change internal URIs without forcing clients to hardcode every path. The API root is not a page listing every endpoint or a duplicate of an OpenAPI document. It should be small, stable, and focused on high-level navigation relations.

## Expected Outcomes

After completion, the API must satisfy these requirements:

1. GET /api returns HAL JSON and includes a self link.
2. The API root exposes orders and customers links.
3. Clients follow the orders link to load the orders collection.
4. The orders collection has self and up links, and items in _embedded.orders.
5. Each order has a self link and a customer link.
6. Clients can follow the customer link to load the customer representation.
7. The customers collection also has self and up links.
8. Tests prove clients navigate using the href received from responses.

Target navigation flow:

~~~mermaid
flowchart TD
    A[GET /api] --> B[API root]
    B -->|orders| C[Orders collection]
    B -->|customers| D[Customers collection]
    C --> E[Order item]
    E -->|customer| F[Customer resource]
    C -->|up| B
    D -->|up| B
~~~

The relations orders, customers, customer, and up are part of the hypermedia contract. Keep relation names stable and document them in the API documentation. For public APIs requiring cross-organization interoperability, consider relation URIs or CURIEs instead of relying on short names meaningful only within a single API.

## Step 1: Create the Project and Add Spring HATEOAS

Create a Spring Boot application with Spring Web and Spring HATEOAS. If using Maven, add the following dependency; the version is managed by Spring Boot dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
~~~

If using Gradle:

~~~groovy
implementation 'org.springframework.boot:spring-boot-starter-hateoas'
~~~

Spring Boot automatically configures the necessary hypermedia components when the starter is added. For a Spring MVC application without Spring Boot auto-configuration, register hypermedia support matching the chosen media type.

To run integration tests in a later step, add the test starter if the project does not already have it:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

~~~groovy
testImplementation 'org.springframework.boot:spring-boot-starter-test'
~~~

You can organize the source code using this structure:

~~~text
src/main/java/com/example/orders/
  OrdersApiApplication.java
  ApiRootController.java
  OrderController.java
  CustomerController.java
  OrderView.java
  CustomerView.java
  OrderRepresentation.java
  CustomerRepresentation.java
  OrderModelAssembler.java
  DemoCatalog.java
src/test/java/com/example/orders/
  ApiRootIntegrationTests.java
~~~

Put `package com.example.orders;` at the top of each Java file in the structure above. Each top-level type in the following code snippets resides in its own corresponding file; since the types share the same package, no imports are needed for internal project classes. Minimal startup class:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApiApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApiApplication.class, args);
    }
}
~~~

In this project, the API returns HAL JSON with the media type application/hal+json. Endpoints declare produces = MediaTypes.HAL_JSON_VALUE, and clients send Accept: application/hal+json.

## Step 2: Define the API Contract Before Writing Controllers

Planned URI and relation design:

| Resource | URI in example | Relation from parent resource | Main content |
| --- | --- | --- | --- |
| API root | /api | Starting point | Links to collections |
| Orders collection | /api/orders | orders | Orders |
| Order item | /api/orders/{id} | self on item | Status, total amount |
| Customer collection | /api/customers | customers | Customers |
| Customer item | /api/customers/{id} | customer from order | Display name |

The URIs above are the application's initial mappings. Clients only need to know the configured root URI; the remaining URIs are discovered via links. If the orders collection later moves to /api/sales/orders, the server can change the mapping and the link builder will emit the new href without clients having to fix hardcoded paths.

The API root only exposes collection entry points. It does not embed all orders or customers. Collections are responsible for returning items and links to related resources.

## Step 3: Create DTOs for Representations

Do not return JPA entities or domain aggregates directly. Define small DTOs for API payloads:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

public record OrderView(
    UUID id,
    String status,
    BigDecimal total,
    UUID customerId
) {}

public record CustomerView(
    UUID id,
    String displayName
) {}

@Relation(value = "order", collectionRelation = "orders")
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}

@Relation(value = "customer", collectionRelation = "customers")
public record CustomerRepresentation(
    UUID id,
    String displayName
) {}
~~~

OrderView and CustomerView are input data for the presentation layer. OrderRepresentation and CustomerRepresentation are the body structures exposed over HTTP. The @Relation annotation sets relation names for item and collection, ensuring HAL collections have stable _embedded.orders and _embedded.customers keys rather than depending on Java class or variable names.

If using a Java version that does not support records, replace the records with immutable classes that have corresponding constructors and accessors. Place the @Relation annotation on the representation class.

## Step 4: Create Sample Data and Read Service

To stay focused on the API root, the project uses in-memory data. In a real application, replace this part with repositories and query services; the hypermedia contract remains unchanged.

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DemoCatalog {

    private static final UUID CUSTOMER_A =
        UUID.fromString("11111111-1111-4111-8111-111111111111");
    private static final UUID CUSTOMER_B =
        UUID.fromString("22222222-2222-4222-8222-222222222222");

    private final List<CustomerView> customers = List.of(
        new CustomerView(CUSTOMER_A, "Nguyen An"),
        new CustomerView(CUSTOMER_B, "Tran Binh")
    );

    private final List<OrderView> orders = List.of(
        new OrderView(
            UUID.fromString("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
            "PENDING",
            new BigDecimal("1250000.00"),
            CUSTOMER_A
        ),
        new OrderView(
            UUID.fromString("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
            "SHIPPED",
            new BigDecimal("890000.00"),
            CUSTOMER_B
        )
    );

    List<OrderView> orders() {
        return orders;
    }

    List<CustomerView> customers() {
        return customers;
    }

    OrderView requireOrder(UUID id) {
        return orders.stream()
            .filter(order -> order.id().equals(id))
            .findFirst()
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));
    }

    CustomerView requireCustomer(UUID id) {
        return customers.stream()
            .filter(customer -> customer.id().equals(id))
            .findFirst()
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));
    }
}
~~~

The sample data uses fixed UUIDs so requests and tests produce repeatable results. requireOrder and requireCustomer return 404 if the resource does not exist. In a real application, queries must enforce tenant and access permissions before returning data.

## Step 5: Create the Assembler for Orders

The assembler converts OrderView into EntityModel<OrderRepresentation> and adds links to the order itself and the customer:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<
            OrderView,
            EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(OrderView order) {
        OrderRepresentation body = new OrderRepresentation(
            order.id(),
            order.status(),
            order.total()
        );

        return EntityModel.of(
            body,
            linkTo(methodOn(OrderController.class).one(order.id()))
                .withSelfRel(),
            linkTo(methodOn(CustomerController.class).one(order.customerId()))
                .withRel("customer")
        );
    }
}
~~~

methodOn(...) creates a proxy so Spring HATEOAS can inspect the controller method mapping and build the corresponding URI. The method invoked on the proxy only describes the mapping; controller logic is not executed at link-building time.

The assembler does not call repositories itself. It receives all required data via OrderView, builds the body, and adds links. When a resource has multiple states and actions, action links can be added based on precomputed business conditions; the executing endpoint must still verify permissions and state again.

## Step 6: Create the Controller for the API Root

The API root is a RepresentationModel that needs no business body. It contains self and links to the two collections:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ApiRootController {

    @GetMapping(value = "/api", produces = MediaTypes.HAL_JSON_VALUE)
    public RepresentationModel<?> root() {
        RepresentationModel<?> model = new RepresentationModel<>();

        model.add(linkTo(
            methodOn(ApiRootController.class).root()
        ).withSelfRel());

        model.add(linkTo(
            methodOn(OrderController.class).all()
        ).withRel("orders"));

        model.add(linkTo(
            methodOn(CustomerController.class).all()
        ).withRel("customers"));

        return model;
    }
}
~~~

The key point is that links are constructed from controller mappings. Avoid concatenating strings like `/api/orders` in multiple places because when URIs change, hardcoded strings are easily missed. The API root only needs to know the method representing the collection; it does not need to know the collection's data.

The expected response has the following shape:

~~~json
{
  "_links": {
    "self": {
      "href": "http://localhost:8080/api"
    },
    "orders": {
      "href": "http://localhost:8080/api/orders"
    },
    "customers": {
      "href": "http://localhost:8080/api/customers"
    }
  }
}
~~~

The host and scheme in href are generated from the request and the application's forwarded headers configuration. In production behind a reverse proxy, configure proxy/header forwarding properly so Spring constructs accurate public URLs.

## Step 7: Create Collection and Item Controller for Orders

The controller uses the base mapping /api/orders. The collection returns a CollectionModel with self and up links; each item is converted through the assembler:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final DemoCatalog catalog;
    private final OrderModelAssembler assembler;

    OrderController(DemoCatalog catalog, OrderModelAssembler assembler) {
        this.catalog = catalog;
        this.assembler = assembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        List<EntityModel<OrderRepresentation>> content =
            catalog.orders().stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(
            content,
            linkTo(methodOn(OrderController.class).all()).withSelfRel(),
            linkTo(methodOn(ApiRootController.class).root()).withRel("up")
        );
    }

    @GetMapping(
        value = "/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(catalog.requireOrder(id));
    }
}
~~~

The collection relation is named orders thanks to @Relation on OrderRepresentation. Each item has self and customer. up is a navigation link back to the API root, helping clients avoid inferring the parent URI themselves.

## Step 8: Create the Controller for Customers

The customer collection and item complete the navigation path from order to customer:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    private final DemoCatalog catalog;

    CustomerController(DemoCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<CustomerRepresentation>> all() {
        List<EntityModel<CustomerRepresentation>> content =
            catalog.customers().stream()
                .map(this::toModel)
                .toList();

        return CollectionModel.of(
            content,
            linkTo(methodOn(CustomerController.class).all()).withSelfRel(),
            linkTo(methodOn(ApiRootController.class).root()).withRel("up")
        );
    }

    @GetMapping(
        value = "/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    public EntityModel<CustomerRepresentation> one(@PathVariable UUID id) {
        return toModel(catalog.requireCustomer(id));
    }

    private EntityModel<CustomerRepresentation> toModel(
            CustomerView customer) {
        CustomerRepresentation body = new CustomerRepresentation(
            customer.id(),
            customer.displayName()
        );

        return EntityModel.of(
            body,
            linkTo(methodOn(CustomerController.class).one(customer.id()))
                .withSelfRel()
        );
    }
}
~~~

The customer item has a self link. Clients that followed the customer relation from an order do not need to know the rules used to construct the customer URI.

## Step 9: Verify with a Browser or curl

Start the application and call the API root:

~~~bash
curl -H "Accept: application/hal+json" http://localhost:8080/api
~~~

Read the href of the orders relation, then call that URI:

~~~bash
curl -H "Accept: application/hal+json" http://localhost:8080/api/orders
~~~

The expected collection response looks like:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "status": "PENDING",
        "total": 1250000.00,
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
          },
          "customer": {
            "href": "http://localhost:8080/api/customers/11111111-1111-4111-8111-111111111111"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders"
    },
    "up": {
      "href": "http://localhost:8080/api"
    }
  }
}
~~~

Actual href values are generated based on the request. The sample response only illustrates the required structure and relations.

Next, extract the href from the item's customer relation and call that URI. The client receives the customer representation along with its self link. Try changing the class-level mapping of OrderController and verify that the orders link at the API root and the item's self link automatically update to the new mapping.

## Step 10: Write Integration Tests for the Discovery Flow

Tests should not only assert a hardcoded href. Extract links from the previous response and follow those links in subsequent requests:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.net.URI;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class ApiRootIntegrationTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void clientCanDiscoverOrdersAndFollowCustomerLink() throws Exception {
        MvcResult rootResponse = mockMvc.perform(
                get("/api").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.orders.href").exists())
            .andExpect(jsonPath("$._links.customers.href").exists())
            .andExpect(jsonPath("$._embedded").doesNotExist())
            .andReturn();

        String ordersHref = JsonPath.read(
            rootResponse.getResponse().getContentAsString(),
            "$._links.orders.href");

        String customersHref = JsonPath.read(
            rootResponse.getResponse().getContentAsString(),
            "$._links.customers.href");

        mockMvc.perform(
                get(URI.create(customersHref)).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.up.href").exists())
            .andExpect(jsonPath("$._embedded.customers[0]._links.self.href")
                .exists());

        MvcResult ordersResponse = mockMvc.perform(
                get(URI.create(ordersHref)).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.up.href").exists())
            .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
                .exists())
            .andExpect(jsonPath("$._embedded.orders[0]._links.customer.href")
                .exists())
            .andReturn();

        String customerHref = JsonPath.read(
            ordersResponse.getResponse().getContentAsString(),
            "$._embedded.orders[0]._links.customer.href");

        mockMvc.perform(
                get(URI.create(customerHref)).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").exists())
            .andExpect(jsonPath("$.displayName").exists())
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
~~~

The test uses @SpringBootTest to verify mappings, assemblers, HAL serialization, and link builders in a single flow. The spring-boot-starter-test dependency provides MockMvc and the testing framework; JsonPath is used to read hrefs returned by the server.

If the application enables Spring Security, configure a test principal or CSRF appropriately for the endpoints; GET requests in the example do not require a CSRF token. For authenticated APIs, tests need to send credentials and verify that the root only exposes links appropriate for the principal.

## Step 11: Acceptance Criteria

| Criterion | How to verify |
| --- | --- |
| API root is accessible | GET /api returns 200 |
| Correct media type | Content-Type is compatible with application/hal+json |
| Root has self | Contains _links.self.href |
| Root has collection links | Contains _links.orders.href and _links.customers.href |
| Root does not bloat into an object graph | No _embedded in root |
| Orders collection has navigation | Contains self, up, and _embedded.orders |
| Order item has relationships | Contains self and customer |
| Customer resource can be followed by link | GET customer href returns 200 and self |
| Clients do not need to hardcode child URIs | Test reads href and calls that exact href |
| Mappings can change | Links are built from controller mappings, not manual string concatenation |

## Extension Exercises

After completing the basic flow, extend the project for each requirement:

1. Add a search relation at the API root pointing to an endpoint for finding orders by status.
2. Add pagination to the orders collection and expose first, prev, self, next, and last links when appropriate.
3. Add a cancel link for PENDING orders; omit the link when the status does not allow cancellation.
4. Add a profile or describedby link so clients can locate the API contract documentation.
5. Extract custom relations into relation URIs and add CURIEs if grouping multiple relations is needed.
6. Secure collections by tenant and verify that the root does not expose resources the principal is not allowed to access.
7. Write a test that changes URI mappings to prove clients continue working when following hrefs.

For action links, remember that the presence of a link only describes capability at the time the representation was generated. The executing endpoint must still verify authorization and business state to handle concurrent requests or stale links.

## Mistakes to Avoid in the Project

- **API root contains all items:** the root should expose collection entry points, not replace collections.
- **Clients hardcode child URIs:** clients only configure the root URI and follow relations/hrefs.
- **Concatenating URL strings in assemblers:** use WebMvcLinkBuilder to stay aligned with mappings.
- **Unintentionally using Java names as relations:** define stable relations with @Relation or relation URIs.
- **Collections missing self/up:** clients struggle to refresh the collection or navigate back to the root.
- **Links pointing to non-existent endpoints:** every published relation must have a working, tested target.
- **Using entities as responses:** DTOs help control exposed fields and avoid lazy loading issues.
- **Treating links as an authorization mechanism:** target endpoints must always verify permissions.
- **Not checking Accept:** tests should verify HAL media types and content negotiation.
- **Only asserting static hrefs:** discovery tests must extract hrefs from prior responses.

## Project Summary

The API root is the high-level navigation contract of a REST API. In this project, /api provides orders and customers links; the orders collection provides links to each order; each order provides a customer link; clients traverse hrefs instead of assembling URIs themselves. Spring HATEOAS supports this approach with RepresentationModel, CollectionModel, EntityModel, RepresentationModelAssembler, and WebMvcLinkBuilder.

Once complete, you have a small API with a clear discovery flow, stable relations, and tests proving clients can start from a single URI. This provides the foundation for adding pagination, search, action links, permission-based security, and API documentation in subsequent steps.

## References

- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – Building links with Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder)
- [Spring HATEOAS – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [HAL – Hypertext Application Language](https://datatracker.ietf.org/doc/html/draft-kelly-json-hal)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)

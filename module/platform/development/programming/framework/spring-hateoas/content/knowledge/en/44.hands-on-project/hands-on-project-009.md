# Hands-on Project: Configuring HAL with Spring HATEOAS

In this project, you will configure a Spring Boot REST API to return representations in HAL JSON. The API has an entry point, an orders collection, and a single-order resource; each response exposes relations in _links, the collection uses _embedded, and clients discover URLs from responses instead of assembling paths manually.

The goal is not merely adding a dependency so JSON contains a `_links` field. You will properly configure the hypermedia infrastructure for Spring MVC, choose media types, establish stable relation names, build links from controller mappings, verify HAL content via MockMvc, and troubleshoot common configuration mistakes. The example uses an in-memory service to focus on configuration and representations; once finished, you can swap in Spring Data without changing the HAL link-building principles.

## 1. Expected Outcomes

Upon completion, the API can:

- Return an entry point at `/api` with the `orders` relation.
- Return the orders collection under the `_embedded.orders` relation.
- Return an order resource with a `self` link and a link back to the collection.
- Use `application/hal+json` when clients request HAL.
- Generate `href`s based on Spring MVC mappings using `WebMvcLinkBuilder`.
- Keep item relation and collection relation names stable.
- Test status, `Content-Type`, `_links`, and `_embedded`.

Expected discovery flow:

~~~mermaid
flowchart TD
    A[GET /api] -->|orders| B[GET /api/orders]
    B -->|item self| C[GET /api/orders/{id}]
    C -->|orders| B
~~~

Clients only need to know the entry point and documented relation names. Concrete hrefs are advertised by the server at runtime.

## 2. Project Setup and Dependencies

Create a Spring Boot project using a Java version matching the Spring Boot version your project selects. Add these dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-hateoas</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Let Spring Boot dependency management manage starter versions. Do not declare a separate Spring HATEOAS version diverging from the Spring Boot-managed dependency set, unless the project intentionally overrides it and has verified compatibility.

The hateoas starter in this example targets Spring MVC. If the application uses WebFlux, do not pair `spring-boot-starter-hateoas` with `spring-boot-starter-webflux`; use `org.springframework.hateoas:spring-hateoas` directly alongside the WebFlux starter and configure the corresponding stack.

## 3. Project Package Structure

You can organize the source code as follows:

~~~text
src/main/java/com/example/orders/
  OrdersApplication.java
  api/
    ApiRootController.java
    OrderController.java
  application/
    OrderQueryService.java
  representation/
    OrderSummary.java
    OrderModelAssembler.java

src/main/resources/
  application.yml

src/test/java/com/example/orders/
  OrderHalIntegrationTest.java
~~~

Separating representation DTOs and assemblers from the service keeps the query layer unaware of HTTP links. The controller simply coordinates requests and returns hypermedia models; Spring HATEOAS and message converters handle serializing models to HAL.

## 4. Configuring Spring Boot Auto-Configuration

With Spring Boot, the `spring-boot-starter-hateoas` dependency activates auto-configuration for Spring HATEOAS. Boot registers the infrastructure needed to serialize `RepresentationModel` in hypermedia formats, provides `LinkDiscoverers`, and configures the appropriate `JsonMapper`.

Therefore, a standard Spring Boot application does not need `@EnableHypermediaSupport`. Start with a simple application class:

~~~java
@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Do not instantiate an `ObjectMapper`/`JsonMapper` with its default constructor to serialize `EntityModel` or `CollectionModel`. A manually constructed mapper may lack the hypermedia modules and configuration registered by Boot. If Jackson customization is needed, prefer `spring.jackson.*` properties or the builder customizer matching your Spring Boot line (`JsonMapperBuilderCustomizer` in newer Boot, `Jackson2ObjectMapperBuilderCustomizer` in older Boot lines) to preserve auto-configuration.

## 5. Choosing a Media Type Policy for HAL

HAL JSON uses the `application/hal+json` media type. Spring Boot by default allows requests accepting `application/json` to receive HAL responses when the application uses Spring HATEOAS. This behavior is convenient for migration, though it can keep clients from noticing that responses include hypermedia controls.

In this hands-on project, controllers declare `produces = MediaTypes.HAL_JSON_VALUE` and example requests send `Accept: application/hal+json` to make the contract explicit. Boot's default configuration still allows a client sending only `Accept: application/json` to receive HAL.

If an API wants to disable that default behavior, set `spring.hateoas.use-hal-as-default-json-media-type` to `false`. When explicitly disabling it, supply an appropriate `HypermediaMappingInformation` or `HalConfiguration` so Spring HATEOAS knows which representation mappings to use. Do not merely set the property to `false` and assume all other HAL configuration will be inferred automatically.

If the existing API has clients depending on `application/json` returning HAL, evaluate compatibility before changing the property and run consumer tests.

## 6. Creating the Representation DTO and Naming Relations

Create `OrderSummary` containing only order data allowed to be exposed:

~~~java
package com.example.orders.representation;

import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderSummary(
        UUID id,
        String orderNumber,
        String status,
        BigDecimal total
) {}
~~~

The `Relation` annotation specifies:

- `itemRelation = order`: relation for a single item in a collection.
- `collectionRelation = orders`: relation name used for the embedded collection.

Name relations intentionally so clients do not depend on accidental pluralization or Java class names. Changing a relation name after clients rely on it is a contract change requiring compatibility review.

Do not add fields such as `selfUrl` or `cancelUrl` to the DTO. URLs will be built as `Link`s in the assembler.

## 7. Creating a Service Providing Sample Data

To keep the project self-contained, create an in-memory service:

~~~java
package com.example.orders.application;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import com.example.orders.representation.OrderSummary;

@Service
public class OrderQueryService {

    private final List<OrderSummary> orders;

    public OrderQueryService() {
        UUID firstId = UUID.fromString(
                "11111111-1111-1111-1111-111111111111");
        UUID secondId = UUID.fromString(
                "22222222-2222-2222-2222-222222222222");

        orders = List.of(
                new OrderSummary(
                        firstId, "ORD-1001", "PENDING",
                        new BigDecimal("125000")),
                new OrderSummary(
                        secondId, "ORD-1002", "SHIPPED",
                        new BigDecimal("89000"))
        );
    }

    public List<OrderSummary> findAll() {
        return orders;
    }

    public OrderSummary findById(UUID id) {
        OrderSummary order = orders.stream()
                .filter(candidate -> candidate.id().equals(id))
                .findFirst()
                .orElse(null);

        if (order == null) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Order not found");
        }

        return order;
    }
}
~~~

The service only returns data. It does not know which endpoint generates the `self` link, does not import `Link`, and does not depend on Servlet requests.

## 8. Creating RepresentationModelAssembler

The assembler converts `OrderSummary` into an `EntityModel` and adds links:

~~~java
package com.example.orders.representation;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import com.example.orders.api.OrderController;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<OrderSummary,
                EntityModel<OrderSummary>> {

    @Override
    public EntityModel<OrderSummary> toModel(OrderSummary order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .one(order.id()))
                        .withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .all())
                        .withRel("orders")
        );
    }
}
~~~

`methodOn` creates a controller method invocation proxy so Spring HATEOAS can inspect mappings and parameters. It does not send HTTP requests and does not execute controller business logic. `linkTo` uses that mapping to build the href.

Each item has a `self` relation pointing to the order itself and an `orders` relation pointing back to the collection. If you only want the collection relation at the collection level, you can omit the `orders` link from individual items; this example keeps it to illustrate bidirectional navigation.

## 9. Creating the Collection Controller

The controller declares the HAL media type and returns `CollectionModel`:

~~~java
package com.example.orders.api;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.orders.application.OrderQueryService;
import com.example.orders.representation.OrderModelAssembler;
import com.example.orders.representation.OrderSummary;

@RestController
@RequestMapping(
        path = "/api/orders",
        produces = MediaTypes.HAL_JSON_VALUE
)
public class OrderController {

    private final OrderQueryService queryService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderQueryService queryService,
            OrderModelAssembler assembler) {
        this.queryService = queryService;
        this.assembler = assembler;
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderSummary>> all() {
        return assembler.toCollectionModel(queryService.findAll())
                .add(linkTo(methodOn(OrderController.class)
                        .all())
                        .withSelfRel());
    }

    @GetMapping("/{id}")
    public EntityModel<OrderSummary> one(
            @PathVariable UUID id) {
        return assembler.toModel(queryService.findById(id));
    }
}
~~~

`CollectionModel` holds the item models in the collection and a collection-level `self` link. The embedded relation name `orders` comes from `@Relation` on `OrderSummary`. The endpoints produce HAL JSON only; clients sending an incompatible `Accept` header will not receive a HAL representation under this mapping.

## 10. Creating the API Entry Point

Clients should have a root URI to start traversal. Create an empty model with links:

~~~java
package com.example.orders.api;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(path = "/api", produces = MediaTypes.HAL_JSON_VALUE)
public class ApiRootController {

    @GetMapping
    public RepresentationModel<?> root() {
        RepresentationModel<?> model = new RepresentationModel<>();
        model.add(linkTo(methodOn(OrderController.class)
                .all())
                .withRel("orders"));
        return model;
    }
}
~~~

The root response does not need order data. It only exposes the `orders` entry relation. Clients read the `href` in this relation and then call the collection.

## 11. Inspecting Expected HAL Responses

Call the entry point:

~~~http
GET /api
Accept: application/hal+json
~~~

The response looks like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "_links": {
    "orders": {
      "href": "http://localhost:8080/api/orders"
    }
  }
}
~~~

Call the collection:

~~~http
GET /api/orders
Accept: application/hal+json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "_embedded": {
    "orders": [
      {
        "id": "11111111-1111-1111-1111-111111111111",
        "orderNumber": "ORD-1001",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/11111111-1111-1111-1111-111111111111"
          },
          "orders": {
            "href": "http://localhost:8080/api/orders"
          }
        }
      },
      {
        "id": "22222222-2222-2222-2222-222222222222",
        "orderNumber": "ORD-1002",
        "status": "SHIPPED",
        "total": 89000,
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/22222222-2222-2222-2222-222222222222"
          },
          "orders": {
            "href": "http://localhost:8080/api/orders"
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

This is an illustrative example; the host may differ depending on environment, reverse proxy, or forwarded headers configuration. Clients should not compare href strings against localhost, but instead follow the relations and hrefs received.

Call a single item using the item's self href. The single-item response has the order payload along with `_links.self` and `_links.orders`. Thus, clients can move from root to collection, from collection to item, and from item back to collection.

## 12. Verifying Content Negotiation

The following request is the clearest way for clients to request HAL:

~~~http
GET /api/orders
Accept: application/hal+json
~~~

The server returns 200 and `Content-Type` `application/hal+json`. With Spring Boot's default configuration, clients sending only `Accept: application/json` can also receive `application/hal+json`. If an API wants to disable this behavior, configure the property along with `HypermediaMappingInformation` or `HalConfiguration` and test the new policy.

If an endpoint only produces HAL and a client sends an unsupported media type, for example:

~~~http
GET /api/orders
Accept: application/xml
~~~

the endpoint can return `406 Not Acceptable`. If an API wants to support additional media types, configure the corresponding mappings/converters and representation contracts; do not merely change headers to claim support without a real serializer.

## 13. Optional: Configuring HAL Without Spring Boot

If the application uses plain Spring Framework MVC without Spring Boot auto-configuration, enable hypermedia support:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration
@EnableWebMvc
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaWebConfiguration {
}
~~~

The annotation registers the Jackson modules and infrastructure needed to render `RepresentationModel` as HAL. It can also register `LinkDiscoverer` when JSONPath is on the classpath along with the related relation providers.

Choose the configuration mechanism matching your application style. In standard Spring Boot, letting auto-configuration handle it is sufficient. When explicitly using `@EnableHypermediaSupport` to take control of configuration, note that this disables some of Boot's `JsonMapper` customizations.

## 14. Optional: Extending Relations with CURIEs

When an API has many extension relations, CURIEs help publish short names alongside a URI template so clients can resolve full relations. For example, an API may have relation `ex:cancel` and prefix `ex` pointing to a relation documentation URI template.

Spring HATEOAS supports `CurieProvider`. An application should register only one `CurieProvider` per application scope. This configuration is only needed when the API truly uses CURIEs; do not add CURIEs if the relation set is small and relation names are already clear.

If CURIEs are enabled, verify responses include the `curies` relation containing the prefix, href template, and `templated = true`. API documentation must explain how clients expand prefixes into full relation URIs.

## 15. Distinguishing HAL from HAL-FORMS

HAL provides links so clients can discover resources. HAL-FORMS extends that model with form templates describing inputs and methods for actions. The two media types are not interchangeable.

| Format | Media type | Key components |
| --- | --- | --- |
| HAL | application/hal+json | Payload, _links, and _embedded. |
| HAL-FORMS | application/prs.hal-forms+json | HAL-like links plus _templates describing forms/actions. |

If the project needs HAL-FORMS, enable the corresponding support and test the `Accept` header `application/prs.hal-forms+json`. Do not manually add `_templates` to HAL JSON and call that response HAL-FORMS.

## 16. Testing HAL Configuration with MockMvc

Create an integration test running the full Spring Boot context:

~~~java
package com.example.orders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHalIntegrationTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void rootPublishesOrdersRelation() throws Exception {
        mockMvc.perform(get("/api")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.orders.href").exists());
    }

    @Test
    void collectionUsesConfiguredHalRelations() throws Exception {
        mockMvc.perform(get("/api/orders")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._embedded.orders").isArray())
            .andExpect(jsonPath(
                    "$._embedded.orders[0]._links.self.href").exists());
    }
}
~~~

The first test verifies that the entry point serializes as HAL and contains the `orders` relation. The second test locks the collection relation to `orders` and checks `self` links on both the collection and items. If a relation name changes accidentally, the test will catch it.

## 17. Testing Content Negotiation and Errors

Because the endpoint only produces HAL JSON, you can verify that clients requesting XML are rejected:

~~~java
@Test
void rejectsUnsupportedAcceptHeader() throws Exception {
    mockMvc.perform(get("/api/orders")
            .accept(MediaType.APPLICATION_XML))
        .andExpect(status().isNotAcceptable());
}
~~~

This test verifies that the endpoint only produces HAL JSON. If the API later adds an XML representation, update the test to match the endpoint's actual content negotiation.

For non-existent resources, test status 404. If the API uses `@RestControllerAdvice` and Problem Details, add assertions for content type `application/problem+json` and `type`/`code` according to the error contract.

## 18. Running the Project and Testing with an HTTP Client

Run the application:

~~~bash
mvn spring-boot:run
~~~

Call the entry point:

~~~bash
curl -i -H "Accept: application/hal+json" http://localhost:8080/api
~~~

Call the collection:

~~~bash
curl -i -H "Accept: application/hal+json" http://localhost:8080/api/orders
~~~

Call a single resource using the href obtained from the collection response:

~~~bash
curl -i -H "Accept: application/hal+json" http://localhost:8080/api/orders/11111111-1111-1111-1111-111111111111
~~~

In practice, the last step should read the URL from `_links.self.href` rather than hardcoding it. The URL written directly here is just to illustrate testing the endpoint from a terminal.

## 19. Checklist for Confirming HAL Configuration

| Check | Expected outcome |
| --- | --- |
| Starter | `spring-boot-starter-hateoas` is present in the MVC project. |
| Auto-configuration | Spring Boot initializes hypermedia infrastructure. |
| Media type | HAL requests receive `Content-Type` `application/hal+json`. |
| Root | Contains the `orders` relation. |
| Item | Contains `_links.self.href`. |
| Collection | Contains `_embedded.orders` and `_links.self`. |
| Relation naming | Item relation and collection relation are stable. |
| Link building | `href`s are built from controller mappings. |
| Serialization | No manually created `ObjectMapper` drops HAL modules. |
| Tests | MockMvc verifies body, headers, and content negotiation. |

## 20. Common Mistakes and Troubleshooting

**Response has no _links.** Check whether the controller returns `EntityModel`/`CollectionModel`/`PagedModel` or a plain DTO. Verify dependencies and that hypermedia auto-configuration is active.

**Response has links but Content-Type is application/json.** Check the `Accept` header, `produces` mapping, and `use-hal-as-default-json-media-type`. Do not rely on guessing Content-Type from the body.

**Request returns 406.** The client may have sent an `Accept` header incompatible with `produces`. Send `application/hal+json` or configure another representation media type with a real serializer.

**Embedded relation has an unexpected name.** Check `@Relation` on the representation type and its `collectionRelation`/`itemRelation`. Lock the name with a contract test.

**Href contains the wrong host or scheme.** Check reverse proxies and forwarded headers. Do not hardcode base URLs in assemblers; use controller mappings so Spring HATEOAS builds links from the request context.

**Manually creating ObjectMapper breaks _links serialization.** Do not use `new ObjectMapper()` to replace Boot's configured mapper. Use `spring.jackson.*` or `JsonMapperBuilderCustomizer` when customization is required.

**Adding @EnableHypermediaSupport to a Boot app without understanding the impact.** This annotation enables manual configuration control but can disable Boot's `JsonMapper` customizations. Use it only when explicitly needed.

**Using the HATEOAS starter with WebFlux.** This starter is for Spring MVC. For WebFlux, use `spring-hateoas` directly alongside the WebFlux starter and configure hypermedia for that stack.

**Confusing HAL with HAL-FORMS.** Check the corresponding media types and structures. HAL does not self-describe form inputs; HAL-FORMS uses its own media type and templates.

## 21. Extending the Project After Completion

Once basic HAL works, you can extend in the following directions:

1. Replace the in-memory service with a Spring Data repository and DTO projections.
2. Use `PagedModel` with `PagedResourcesAssembler` to add pagination links.
3. Add a `search` relation and URI template for filtering/sorting.
4. Add `customer` or `items` relations and decide between links or embedded items.
5. Add affordances/HAL-FORMS for cancel or update actions.
6. Add CURIEs if the API has many extension relations.
7. Add Problem Details for errors and `help`/`describedby` links.
8. Test compatibility of relation names and media types in CI.

Each extension step should preserve the core principle: resource data stays in the payload, relationships and navigation live in links, action metadata lives in affordances when supported, and HTTP metadata belongs in status codes and headers.

## 22. Self-Assessment Exercises

1. Why doesn't a Spring Boot application with `spring-boot-starter-hateoas` normally need `@EnableHypermediaSupport`?
2. Which media type is used for HAL JSON?
3. What is the difference between `itemRelation` and `collectionRelation`?
4. Why should you use `methodOn` instead of concatenating URLs in an assembler?
5. What can happen if you instantiate an `ObjectMapper` manually?
6. Why shouldn't HAL and HAL-FORMS be treated as the same media type?
7. When should `use-hal-as-default-json-media-type` be set to `false`?
8. Which assertions prove a collection response is HAL rather than flat JSON?

## Project Completion Criteria

The project is considered complete when the application starts cleanly; `GET /api` and `GET /api/orders` return HAL JSON; the collection relation is `orders`; items have `self` links; clients can follow hrefs to open resources; content negotiation follows the chosen policy; and MockMvc tests verify media types along with HAL structure.

You have configured HAL properly when you can explain both the serialization infrastructure and the contract clients see. Proper configuration does more than make `_links` appear; it keeps relations stable, builds links from real mappings, advertises media types clearly, and allows responses to be verified automatically.

## Official References

- [Spring Boot – Spring HATEOAS auto-configuration](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – EnableHypermediaSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/EnableHypermediaSupport.html)
- [HAL – Hypertext Application Language](https://stateless.group/hal_specification.html)
- [HAL-FORMS – Specification](https://rwcbook.github.io/hal-forms/)

# Versioning in URIs

Versioning in URIs (URI path versioning) is the practice of placing the API contract version in the resource path, typically using a segment such as /api/v1 or /api/v2. Clients choose the version through the URI they call; the server routes the request to the corresponding controller and representation. This approach is easy to observe in logs, browsers, gateways, documentation, and caches because the version appears directly in the request target.

In a REST API using Spring HATEOAS, URI versioning must be applied consistently across all links published by the server. If a client is using version v1, the self link, collection link, pagination links, and action links of that representation should continue pointing to the v1 namespace. Spring HATEOAS supports this through link builders based on controller mappings, ensuring links are generated for the matching endpoint version.

## Why Put the Version in the URI?

Suppose an orders API has a v1 contract:

~~~http
GET /api/v1/orders/o-42 HTTP/1.1
Host: shop.example
Accept: application/hal+json
~~~

Over time, the API needs to change its representation structure in an incompatible way. The server can provide v2 in parallel:

~~~http
GET /api/v2/orders/o-42 HTTP/1.1
Host: shop.example
Accept: application/hal+json
~~~

Both URIs represent the same business order, but advertise two different representation contracts. Legacy clients continue using /api/v1; upgraded clients move to /api/v2.

A v1 response might look like:

~~~json
{
  "id": "o-42",
  "status": "PAID",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://shop.example/api/v1/orders/o-42"
    },
    "collection": {
      "href": "https://shop.example/api/v1/orders"
    }
  }
}
~~~

The v2 representation can change its structure according to the new contract:

~~~json
{
  "id": "o-42",
  "state": "PAID",
  "amount": {
    "value": 125000,
    "currency": "VND"
  },
  "_links": {
    "self": {
      "href": "https://shop.example/api/v2/orders/o-42"
    },
    "collection": {
      "href": "https://shop.example/api/v2/orders"
    }
  }
}
~~~

In this example, v2 renames status to state and groups the monetary value into amount. Clients that depend on the v1 structure are not forced to understand the new representation immediately.

## When Is URI Versioning Appropriate?

Putting the major version in the URI is typically appropriate when:

- There are breaking changes to requests or responses.
- Multiple client groups need to upgrade on different schedules.
- Gateways, proxies, or routing rules need to distinguish contracts clearly.
- You want to observe traffic by version via access logs and metrics.
- Two public contracts need to coexist during a migration period.

There is no need to bump the version just for adding an optional field, a new link relation, or an affordance that older clients can ignore. Additive changes should be considered first to avoid creating too many versions to maintain.

Versioning in the URI is a design choice, not a mandatory requirement of REST. It is especially practical when an organization wants explicit version selection at the routing and operations layers.

## Distinguishing API Version from Data Versions

The word version can refer to several different concepts:

| Version type | Example | Purpose |
| --- | --- | --- |
| API version | /api/v2/orders/o-42 | Selects the HTTP and representation contract. |
| Resource revision | ETag "order-o-42-r17" | Identifies a specific revision of a resource for caching or update checks. |
| Database optimistic-lock version | @Version field in an entity | Detects concurrent updates at the persistence layer. |
| Application release | shop-service 3.8.1 | Deployment version of the server software. |

These concepts do not replace one another. /api/v2 does not mean the database entity must have version equal to 2. Both v1 and v2 APIs can read the same domain model and access the same business data. Conversely, an order can change revisions many times while still being accessed via /api/v2/orders/o-42.

## Choosing the Version Scope

Usually it is best to version major contracts at the API level, such as /api/v1 and /api/v2, and place resources under that namespace:

~~~text
/api/v1
  /orders
  /orders/{id}
  /customers
  /customers/{id}

/api/v2
  /orders
  /orders/{id}
  /customers
  /customers/{id}
~~~

This organization ensures resources share a single versioning policy and link traversal does not accidentally mix contracts. If only one group of resources needs to evolve independently, an organization can choose a narrower versioning scope, but must document how resources link across that boundary.

Avoid creating URIs like /api/v1/orders-v2/{id} or versioning individual fields separately. Such structures make it difficult for clients to tell which contract a representation belongs to.

## URI Versioning vs. Other Versioning Approaches

There are several ways for clients to select a contract:

| Approach | Example | Advantages | Trade-offs |
| --- | --- | --- | --- |
| URI path | /api/v2/orders | Easy to observe, clear routing and cache keys. | Version becomes part of the resource URI; old routes must be maintained. |
| Media type | Accept: application/vnd.shop.order-v2+json | URIs can remain stable, version selected via content negotiation. | Requires clear converter configuration, documentation, and tooling. |
| Custom header | API-Version: 2 | Version separated from the URI. | Harder to see when debugging URLs; caches must inspect the header via Vary. |
| Query parameter | /orders?version=2 | Easy to test. | Easy to drop when generating links and not a strong choice for long-term contracts. |

This guide focuses on URI path versioning. Avoid encoding the same major version simultaneously in the path, media type, and custom header without a clear reason; multiple version sources can conflict. When the version is in the path, Accept: application/hal+json is still used to choose the hypermedia format—there is no need to turn the media type into a second version source.

## Mapping Versions with Spring MVC

Spring MVC can route versions via class-level @RequestMapping. Each version has its own controller and a clear base path:

| Controller | Class-level mapping | Example item URI |
| --- | --- | --- |
| OrderV1Controller | /api/v1/orders | /api/v1/orders/o-42 |
| OrderV2Controller | /api/v2/orders | /api/v2/orders/o-42 |

The complete v1 controller example below uses the /api/v1/orders mapping. The v2 controller applies the same structure with the /api/v2/orders base path and returns the v2 DTO/representation. Both controllers can call the same application service while mapping domain objects to different DTOs.

Spring MVC selects the controller based on the path. Requests to /api/v1/orders/o-42 do not automatically route to v2 just because the server has deployed v2. Clients choose the version via the URI they use.

## Sharing Domain Services, Separating Versioned Representations

Do not duplicate all business logic just because there are two API versions. You can share query/command services while keeping DTOs, assemblers, and controllers separate for each contract:

~~~text
                 HTTP request
                      |
             +--------+--------+
             |                 |
        /api/v1/...        /api/v2/...
             |                 |
       OrderV1Controller  OrderV2Controller
             |                 |
       OrderV1Assembler  OrderV2Assembler
             |                 |
             +--------+--------+
                      |
              OrderQueryService
              OrderCommandService
                      |
                 Domain model
~~~

Example DTOs for the two versions:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderV1Dto(
        UUID id,
        String status,
        BigDecimal total) {
}

public record MoneyDto(
        BigDecimal value,
        String currency) {
}

public record OrderV2Dto(
        UUID id,
        String state,
        MoneyDto amount,
        Instant createdAt) {
}
~~~

V1 and v2 can both accept the same domain Order, while mapping representations differently. Separating DTOs prevents v2 field changes from accidentally altering v1 JSON. Do not directly serialize JPA entities as public contracts across multiple versions because persistence model changes can affect every consumer.

## Generating Version-Matched Links with Spring HATEOAS

Links inside a representation must point to controllers belonging to the same version. Use WebMvcLinkBuilder to generate URIs from controller mappings instead of manually concatenating /api/v1 strings.

Assembler v1:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.stereotype.Component;

@Component
class OrderV1Assembler {

    EntityModel<OrderV1Dto> toModel(Order order) {
        OrderV1Dto dto = new OrderV1Dto(
                order.getId(),
                order.getStatus().name(),
                order.getTotal());

        return EntityModel.of(
                dto,
                linkTo(methodOn(OrderV1Controller.class)
                        .one(order.getId())).withSelfRel(),
                linkTo(methodOn(OrderV1Controller.class)
                        .all()).withRel(IanaLinkRelations.COLLECTION));
    }
}
~~~

Controller v1 using the assembler and returning a collection:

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
@RequestMapping(
        path = "/api/v1/orders",
        produces = MediaTypes.HAL_JSON_VALUE)
class OrderV1Controller {

    private final OrderQueryService orderQueryService;
    private final OrderV1Assembler assembler;

    OrderV1Controller(
            OrderQueryService orderQueryService,
            OrderV1Assembler assembler) {
        this.orderQueryService = orderQueryService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderV1Dto>> all() {
        List<EntityModel<OrderV1Dto>> items = orderQueryService.findAll()
                .stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(
                items,
                linkTo(methodOn(OrderV1Controller.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    EntityModel<OrderV1Dto> one(@PathVariable UUID id) {
        Order order = orderQueryService.findById(id);
        return assembler.toModel(order);
    }
}
~~~

Order and OrderQueryService are project-defined domain/application types; the example assumes findAll() returns a list of orders and findById() returns an order or throws a not-found exception. The v2 controller can use the same query service but requires OrderV2Assembler and v2 DTOs.

Because the assembler calls methodOn(OrderV1Controller.class), the item's self link and collection link are generated from the /api/v1/orders mapping. When creating the v2 assembler, reference OrderV2Controller; v2 links will be generated in the /api/v2 namespace. The example uses IanaLinkRelations.COLLECTION for a standard relation. If you need a domain relation such as orders, document its semantics or use an extension relation URI according to the API policy.

## API Root Can Advertise Versions

An API can provide a stable /api entry point from which links to version roots are published:

~~~json
{
  "_links": {
    "curies": [
      {
        "name": "api",
        "href": "https://shop.example/rels/{rel}",
        "templated": true
      }
    ],
    "api:v1": {
      "href": "https://shop.example/api/v1"
    },
    "api:v2": {
      "href": "https://shop.example/api/v2"
    }
  }
}
~~~

Each version root can publish an orders relation pointing to the corresponding collection:

~~~json
{
  "_links": {
    "curies": [
      {
        "name": "api",
        "href": "https://shop.example/rels/{rel}",
        "templated": true
      }
    ],
    "api:orders": {
      "href": "https://shop.example/api/v1/orders"
    }
  }
}
~~~

Clients know the /api entry point, choose a version root based on their compatibility policy, and then follow the api:orders relation. The prefix api is a CURIE declared in the response; the full extension relation URI expands from the template https://shop.example/rels/{rel}. Document the semantics of each relation. Do not automatically pick the highest version simply because it exists: clients should only use versions they understand.

If the system already publishes separate root URIs per version, clients can start directly at /api/v1 or /api/v2. A shared API root is a discovery option, not a prerequisite for URI versioning.

## Keeping All Link Traversal Within the Same Version

Once a client has selected v1, links returned in v1 representations should continue pointing to v1 resources and actions:

- An order's self points to /api/v1/orders/{id}.
- collection points to /api/v1/orders.
- next and prev keep the /api/v1 prefix.
- approve, cancel, or invoice links point to endpoints with the v1 contract.

Do not let a v1 page return next pointing to /api/v2/orders?page=1 just because code reused a shared link builder with a v2 base path. That causes a client running v1 to unexpectedly receive a v2 representation on the next step.

Separating controllers/assemblers by version is one way to enforce clear boundaries. If using a shared link-building helper, that helper must accept the right controller type or version-specific link factory; avoid passing arbitrary version strings throughout the codebase.

## Pagination and Search in Versioned URIs

Pagination links must preserve the version namespace and all active filters/sorts. For example:

~~~json
{
  "_links": {
    "self": {
      "href": "https://shop.example/api/v1/orders?page=0&size=20&sort=createdAt,desc"
    },
    "next": {
      "href": "https://shop.example/api/v1/orders?page=1&size=20&sort=createdAt,desc"
    }
  }
}
~~~

Finder or search resources also belong to their respective versions:

~~~text
/api/v1/orders/search/by-status?status=PAID
/api/v2/orders/search/by-status?state=PAID
~~~

V2 can rename a query parameter from status to state if that is a breaking change introduced in the new contract. V1 clients continue using the old name. Do not change v1's default sort, page index, or filter semantics when implementing v2.

When the server generates links, use a URI builder tied to that version's controller and preserve query parameters. Clients should follow next/prev instead of constructing paths and query strings manually.

## Error Responses Are Also Part of the Version Contract

Versioning applies not only to success responses. Requests to /api/v1 must continue receiving the error contract that v1 clients understand. Requests to /api/v2 can use a new structure if specified by the v2 contract.

Aspects to consider:

- HTTP status codes and error semantics.
- Problem Details type, title, detail, and extension code.
- Media types such as application/problem+json.
- Validation error field names.
- Support or recovery links if advertised by the API.

Do not change 404 to 200 or alter error codes that v1 clients rely on just because the v2 controller has a new handling approach. You can use version-specific exception mappers/advice or keep a shared error contract if it remains suitable for both versions.

## URI Versioning and Spring Security

Each version is a route namespace, not an authorization boundary. Spring Security configuration must protect both /api/v1/** and /api/v2/** under appropriate policies. If v2 adds new functionality, never assume a v2 endpoint is secure merely because clients must know the new URI.

Authorization should continue to rely on principals, authorities, tenants, and resource policies. When a client follows an action link in v1 or v2, the server must re-verify permissions on the execution request. Do not advertise sensitive links to unauthorized users, and do not rely on hiding links to protect endpoints.

## Deprecation and Sunset for Older Versions

When v2 replaces v1, do not remove v1 immediately after v2 is released. Clients have different upgrade schedules; mobile apps or partner integrations may continue using v1 for months.

A typical roadmap includes:

1. Release v2 and migration documentation.
2. Maintain v1 in parallel during the transition period.
3. Announce that v1 is deprecated and provide an expected sunset date.
4. Monitor traffic by version and client to identify remaining consumers.
5. Support migration and send reminders before the end-of-support date.
6. Remove v1 only after meeting the published lifecycle policy.

You can use the HTTP Deprecation header per RFC 9745 and the Sunset header per RFC 8594. The deprecation link relation can point to documentation explaining the changes and migration instructions. These headers communicate lifecycle status; they do not automatically redirect v1 requests to v2.

Example v1 response during the transition period:

~~~http
HTTP/1.1 200 OK
Deprecation: @1798761599
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
Link: <https://api.example.com/deprecations/v1>; rel="deprecation"
Content-Type: application/hal+json
~~~

The Deprecation value uses Structured Fields Date syntax; Sunset uses HTTP-date. Only publish a sunset date when the organization has an operational plan to back it up.

## Testing URI Versioning with MockMvc

Tests should verify each version's routes, corresponding representations, and links generated in the right namespace.

Example checking the v1 self link:

~~~java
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
class OrderApiVersioningTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void v1KeepsV1RepresentationAndLinks() throws Exception {
        mockMvc.perform(get("/api/v1/orders/o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.status").exists())
                .andExpect(jsonPath("$.total").exists())
                .andExpect(jsonPath("$._links.self.href")
                        .value(endsWith("/api/v1/orders/o-42")));
    }
}
~~~

For v2, tests check the state and amount fields according to the new schema, while verifying that the self link ends with /api/v2/orders/o-42. Do not check only status 200; a route could return the wrong representation or links from another version while still succeeding.

Additional tests to include:

- V1 and v2 both work against the same domain fixture.
- Collection links and pagination links do not cross versions.
- Finder/search parameters match each contract.
- Error responses preserve the right status, media type, and error code.
- Deprecated versions emit notification headers.
- Security policies are enforced consistently across both namespaces.
- Unknown versions return an appropriate error, usually 404 if no matching route exists.

## Common Pitfalls

| Issue | Consequence | How to fix |
| --- | --- | --- |
| Putting version in the controller while links still point to old routes | Client starts on v2 but traversal falls back to v1. | Use methodOn with the same-version controller. |
| Sharing a DTO between v1 and v2 | V2 field changes accidentally alter v1 responses. | Separate DTOs and assemblers per version. |
| Duplicating domain services per version | Business logic diverges over time. | Share domain/application services, separate HTTP adapters. |
| Versioning every minor change | Version count grows and maintenance costs rise. | Only create major versions for breaking changes. |
| Letting pagination links cross into another version | Clients receive an unexpected contract on the next page. | Keep all representation links in that version's namespace. |
| Treating API version as database version | Incorrectly couples API lifecycle with persistence model. | Manage API contracts independently of entity revisions and server releases. |
| Removing v1 immediately when v2 is released | Legacy clients are disrupted. | Use deprecation, sunset, and monitor consumers. |
| Testing only routes without testing hrefs | Wrong-version links slip through. | Assert self, collection, action, and pagination hrefs. |

## Design Principles

- Use major segments such as /api/v1 and /api/v2 for contracts with incompatible changes.
- Keep a version stable once published; do not reuse a version number for new semantics.
- Do not increment the version for additive changes that older clients can ignore.
- Separate controllers, DTOs, and assemblers by version; share domain/application services when business semantics have not changed.
- Build links using WebMvcLinkBuilder referencing the matching-version controller.
- Keep self, collection, action, search, and pagination links within the same version namespace.
- Use an API root for version discovery if clients need a common entry point.
- Maintain appropriate error contracts and security policies for each version.
- Announce deprecation/sunset and provide a migration path for older versions.
- Test representations along with full link traversal, not just route status codes.

Versioning in URIs helps clients explicitly choose the REST contract they understand and allows multiple major versions to coexist during transitions. Spring MVC routes by path, while Spring HATEOAS builds links from controller mappings so v1 representations continue leading to v1 resources and v2 representations lead to v2 resources. By separating DTOs/assemblers per version, sharing business logic appropriately, and managing deprecation deliberately, an API can evolve without forcing every consumer to upgrade at once.

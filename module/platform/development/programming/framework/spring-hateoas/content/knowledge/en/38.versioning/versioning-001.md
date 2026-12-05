# Versioning APIs with Hypermedia

APIs evolve over time: adding data fields, changing business rules, modifying representation structures, or retiring an old operation. When clients and servers are deployed independently, an incompatible change can break running clients. Versioning helps publish different API contracts during a transition period; hypermedia helps clients discover the URIs and capabilities of each contract through link relations.

With Spring HATEOAS, versioning is not just adding `/v2` to a controller. You need to decide which part of the contract is versioned, how clients find the new version, where links inside each representation point, and how long old versions will be maintained. A stable API root with links to versions can help clients select the appropriate contract without having to construct URIs themselves.

## API Versioning vs. Representation Versioning

An API undergoes many kinds of changes. Not every change requires creating a new version:

- **Implementation changes:** changing the database, framework, or query logic while keeping the HTTP contract unchanged. The client does not need to know.
- **Representation changes:** adding/removing fields, changing data types, or altering JSON structure.
- **Hypermedia changes:** adding relations, changing targets, updating URI templates, or modifying capability semantics.
- **Behavioral changes:** changing business rules, validation, status codes, or the meaning of an operation.

API versioning is a way to publish an identifiable and selectable contract. A version can apply to the entire API, a group of resources, or a specific representation. You should clearly define the versioning scope before choosing a mechanism.

For example, version 1 returns `fullName`:

```json
{
  "id": "ORD-1001",
  "customer": {
    "fullName": "Nguyen An"
  }
}
```

Version 2 splits the customer's name into two fields:

```json
{
  "id": "ORD-1001",
  "customer": {
    "firstName": "An",
    "lastName": "Nguyen"
  }
}
```

A version 1 client may not understand the new representation if it requires `fullName`. The two representations need to be distinguished or evolved in a deliberately compatible manner.

## Common Versioning Strategies

There are four common ways for a client to request a version:

| Strategy | Example | Advantages | Drawbacks |
|---|---|---|---|
| URI path | `/api/v1/orders` | Easy to read, route, observe, and cache | Version appears in the URI; may duplicate mappings |
| Media type | `Accept: application/vnd.acme.order-v2+json` | Resource URI can stay stable; version is tied to the representation | Requires configuring content negotiation and appropriate converters |
| Custom header | `API-Version: 2` | Clean URIs, version separated from body | Harder to observe; caches must account for the header; clients must know the header |
| Query parameter | `/api/orders?api-version=2` | Easy to test and compatible with some gateways | Version becomes part of the query; easily dropped when following links |

There is no single strategy that fits every system. For public APIs, URI versioning is usually the easiest to operate and inspect. Media type versioning is useful when the same resource URI serves multiple representations. Regardless of the choice, the API should advertise versions through an entry point and links rather than forcing clients to infer every endpoint.

### URI path versioning

Each version has its own URI namespace:

```text
/api/v1/orders
/api/v2/orders
```

The server can deploy two controllers in parallel. Links inside a v1 representation continue to point to v1 resources; v2 representations point to v2 resources. This prevents clients from accidentally switching from the old contract to the new contract mid-workflow.

### Media type versioning

The client requests a representation using the `Accept` header:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/vnd.acme.order-v2+json
```

The server returns the corresponding `Content-Type`:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.acme.order-v2+json
Vary: Accept
```

`Vary: Accept` is important when the same URI can return multiple representations. Intermediary caches need to know that the response depends on `Accept` so they do not serve the wrong representation to another client.

With Spring HATEOAS, a vendor media type does not automatically become HAL just because its name has a `+json` suffix. If you want to serialize `EntityModel`, `_links`, and `_embedded` using a custom hypermedia format, you need to register media type support and the corresponding mapping in Spring HATEOAS. Merely declaring `produces` does not automatically provide a new hypermedia converter. You can use standard HAL JSON for both versions while distinguishing versions via URI path, or implement `HypermediaMappingInformation` when you truly need a custom hypermedia media type.

### Header versioning

The client sends an agreed-upon header:

```http
GET /api/orders/ORD-1001 HTTP/1.1
API-Version: 2
Accept: application/hal+json
```

Custom headers must be included in caching policies (`Vary: API-Version`) and API documentation. Do not use an arbitrary header without clearly defining the default value, invalid version handling, and behavior when the client omits the header.

### Query parameter versioning

The client requests a version via a query parameter:

```http
GET /api/orders/ORD-1001?api-version=2
Accept: application/hal+json
```

If links advertised by the server include the version parameter, clients can follow links without manually appending the parameter. However, query parameters can be stripped when clients construct URLs or when another link does not preserve query context. Therefore, ensure that every link in a workflow preserves the version.

## How Hypermedia Helps Clients Discover Versions

An API can keep a stable entry point and publish links to supported versions. Example HAL root:

```json
{
  "_links": {
    "self": {
      "href": "https://api.acme.example/api"
    },
    "orders": {
      "href": "https://api.acme.example/api/v2/orders",
      "type": "application/hal+json"
    },
    "https://api.acme.example/rels/orders-v1": {
      "href": "https://api.acme.example/api/v1/orders",
      "type": "application/hal+json"
    },
    "version-history": {
      "href": "https://api.acme.example/api/version-history"
    },
    "profile": {
      "href": "https://api.acme.example/profiles/order-api"
    }
  }
}
```

In this example, `orders` points to the current default version; the relation URI `https://api.acme.example/rels/orders-v1` allows clients that still need the old contract to select the v1 collection. `version-history` leads to documentation or a resource describing the versions. If shortening relation URIs with CURIEs, publish the mapping via a `curies` link.

Another option is to publish multiple links with the same `orders` relation, each with a different `type` or profile. Note that HAL may serialize multiple links with the same relation into an array. Clients must handle that structure properly and select a link according to their supported capabilities. Avoid assuming a relation always has only a single link.

### Using registered versioning relations

The IANA Link Relation Registry includes relations for version navigation such as:

- `version-history`: points to a resource describing the version history.
- `latest-version`: points to the latest version of the resource.
- `predecessor-version`: points to the previous version.
- `successor-version`: points to the next version.

These relations describe the relationship between a resource and its versions. They do not dictate how the server implements versioning or how clients select versions. Use each relation according to its semantics; do not use `latest-version` if the link is only a default version for a specific group of clients.

For example, a v1 resource representation can publish a link to the next version:

```json
{
  "id": "ORD-1001",
  "status": "OPEN",
  "_links": {
    "self": {
      "href": "/api/v1/orders/ORD-1001"
    },
    "successor-version": {
      "href": "/api/v2/orders/ORD-1001",
      "type": "application/hal+json"
    },
    "version-history": {
      "href": "/api/orders/ORD-1001/versions"
    }
  }
}
```

A v1 client can surface an upgrade capability when appropriate. It is not required to follow the successor link immediately; the decision to upgrade depends on client support and deployment policies.

## Creating Versioned Endpoints in Spring MVC

With URI versioning, you can create a separate controller for each version. For example, v1 and v2 have different DTOs:

```java
import java.util.UUID;

public record OrderV1Response(
        UUID id,
        String status,
        String customerName
) {}

public record OrderV2Response(
        UUID id,
        String status,
        CustomerName customer
) {}

public record CustomerName(
        String firstName,
        String lastName
) {}
```

Controller v1:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(path = "/api/v1/orders", produces = MediaTypes.HAL_JSON_VALUE)
public class OrderV1Controller {

    private final OrderService service;
    private final OrderV1Assembler assembler;

    public OrderV1Controller(OrderService service, OrderV1Assembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderV1Response> one(@PathVariable UUID id) {
        return assembler.toModel(service.findRequired(id));
    }
}
```

Controller v2:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(path = "/api/v2/orders", produces = MediaTypes.HAL_JSON_VALUE)
public class OrderV2Controller {

    private final OrderService service;
    private final OrderV2Assembler assembler;

    public OrderV2Controller(OrderService service, OrderV2Assembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderV2Response> one(@PathVariable UUID id) {
        return assembler.toModel(service.findRequired(id));
    }
}
```

Both controllers share the same domain service while having separate DTOs and assemblers. This avoids turning persistence entities into public contracts. When changing the v2 structure, there is no need to modify the v1 DTO if old clients still must be maintained.

### Generating version-matched links

The v1 assembler needs to generate `self` and business links within the v1 namespace:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderV1Assembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderV1Response>> {

    @Override
    public EntityModel<OrderV1Response> toModel(Order order) {
        var id = order.getId();
        Link self = linkTo(methodOn(OrderV1Controller.class).one(id))
                .withSelfRel();

        OrderV1Response body = new OrderV1Response(
                id, order.getStatus().name(), order.getCustomer().getFullName());

        return EntityModel.of(body, self);
    }
}
```

The v2 assembler generates links within the v2 namespace:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderV2Assembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderV2Response>> {

    @Override
    public EntityModel<OrderV2Response> toModel(Order order) {
        var id = order.getId();
        Link self = linkTo(methodOn(OrderV2Controller.class).one(id))
                .withSelfRel();

        CustomerName customer = new CustomerName(
                order.getCustomer().getFirstName(),
                order.getCustomer().getLastName());

        return EntityModel.of(
                new OrderV2Response(id, order.getStatus().name(), customer),
                self);
    }
}
```

The important point is that links inside a v1 representation continue to lead to v1 endpoints. If the v1 assembler generated links to the v2 controller, a client could receive a v2 representation mid-workflow even though it only understands v1.

## Creating an API Root for Versions

A root controller can advertise the default version and version history:

```java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class VersionedApiRootController {

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public RepresentationModel<?> root() {
        RepresentationModel<?> model = new RepresentationModel<>();

        model.add(Link.of("/api", "self"));
        model.add(Link.of("/api/v2/orders", "orders"));
        model.add(Link.of(
                "/api/v1/orders",
                LinkRelation.of("https://api.acme.example/rels/orders-v1")
        ));
        model.add(Link.of("/api/version-history", "version-history"));

        return model;
    }
}
```

The example uses an extension relation URI for the v1 collection to avoid creating multiple links with the same `orders` relation. If you want to use standard vocabulary, you can advertise `latest-version` or `version-history` according to their semantics. The root must remain stable so clients can start from a known URI.

For links to specific resources, `WebMvcLinkBuilder` builds URIs from controller mappings. The root above uses literal paths to illustrate two versions; in a real application, you can use link builders to avoid duplicating paths and base path configuration.

## Media Type Versioning and Content Negotiation in Spring MVC

If a single URI must return multiple representations based on `Accept`, Spring MVC can select a handler via the `produces` condition. Example at the controller level:

```java
@GetMapping(
        value = "/api/orders/{id}",
        produces = "application/vnd.acme.order-v1+json"
)
public OrderV1Response oneV1(@PathVariable UUID id) {
    return service.findRequired(id).toV1Response();
}

@GetMapping(
        value = "/api/orders/{id}",
        produces = "application/vnd.acme.order-v2+json"
)
public OrderV2Response oneV2(@PathVariable UUID id) {
    return service.findRequired(id).toV2Response();
}
```

This is an example of content negotiation for JSON DTOs. To return a HAL representation with a custom vendor media type, you need additional configuration to support that hypermedia media type; do not assume `HalJacksonHttpMessageConverter` handles every `application/*+json` as a HAL structure by default.

If two versions share `application/hal+json` and only differ in payload, you can use URI path versioning instead of inventing vendor media types. If versions differ primarily in semantic profiles, you can publish a profile link or profile parameter per the client-supported contract. `profile` helps identify representation semantics, but does not completely replace a versioning policy.

## Using Link Type and Profile to Describe Representations

The `type` attribute in a link is a hint about the target resource's media type. It helps clients recognize the expected representation format:

```java
Link v2Orders = Link.of("/api/v2/orders", "orders")
        .withType(MediaTypes.HAL_JSON_VALUE);
```

`type` is not a routing or authorization mechanism. The server must still process `Accept` and return the appropriate `Content-Type`. If a URI can return multiple media types, the `type` value in a link is only a hint; clients can request a specific media type using `Accept`.

The `profile` relation can point to documentation describing the schema, semantics, or rules of the representation:

```java
Link profile = Link.of(
        "https://api.acme.example/profiles/orders-v2",
        "profile");
```

Profiles are useful for explaining v2 fields or semantics. Clients should not treat the presence of a profile link as meaning they automatically understand every change; a profile is only valuable when its documentation clearly specifies the contract.

## Keeping Link Relations Stable Across Versions

A link relation describes the meaning of the relationship, while `href` identifies the target URI. These two parts should be managed separately:

| Component | Should it change when creating v2? | Reason |
|---|---|---|
| `self` | Target URI usually changes per version namespace | The v2 resource has its own URI |
| Relation `orders` | Keep if it is still the orders collection | Semantics have not changed |
| Relation `cancel` | Keep if it still describes the same capability | Clients can reuse workflows |
| Custom relation | Only change if semantics truly change | Do not use version numbers just to distinguish payloads |
| `href` | Can change according to new routes | Clients must follow links published by the server |
| `type` | Update when representation media type changes | Clients need to know the target format |

If the `approve` action in v2 has a different meaning than in v1, do not keep the same relation solely because the name matches. Define a new relation or a new profile so clients do not misinterpret the semantics. Conversely, if the action retains the same meaning, keeping the relation stable makes clients less dependent on versions.

Good design typically keeps common relations like `self`, `collection`, `next`, `prev`, and `search` stable and only changes link targets or representations when needed. Do not mechanically embed versions into every relation.

## Compatible vs. Breaking Changes

A new version should be created when a change could cause existing clients to malfunction. The following table is a practical guideline; compatibility also depends on how clients parse payloads and the specific contract:

| Change | Usually compatible? | Notes |
|---|---|---|
| Adding an optional field | Yes, with a tolerant reader | Clients must not reject unknown fields |
| Adding a new link relation | Yes | Older clients can ignore unknown relations |
| Adding an optional query parameter | Yes | The server must preserve the old default |
| Renaming or removing a field | No | Clients reading the old field may fail |
| Changing a field's type | No | For example, string to object |
| Changing a relation's semantics | No | Clients may perform the wrong action |
| Removing a link that clients depend on | Possibly not | Depends on the workflow and capability contract |
| Changing defaults or validation | Possibly not | Behavior changes even if schema stays the same |
| Changing status codes or error bodies | Possibly not | Clients may handle errors differently |

A tolerant reader approach allows clients to ignore unknown fields or relations. However, a tolerant reader cannot fix cases where the server changes the semantics of an existing field or removes a capability required by the workflow.

## Deprecation and Sunset for Old Versions

When v2 is released, v1 does not necessarily have to be shut down immediately. A clear transition period gives clients time to upgrade:

1. Publish v2 and migration documentation.
2. Keep v1 operational during the announced transition window.
3. Mark v1 as deprecated and announce the expected end-of-service date.
4. Monitor traffic, client versions, and migration errors.
5. Retire v1 after the support period ends and notices have been sent per policy.

HTTP defines related headers:

- `Deprecation`: indicates that the resource or API has been marked as deprecated.
- `Sunset`: specifies when the resource is expected to become unavailable.
- `Link` with relation `deprecation`: points to documentation explaining the reason and migration path.

Example response for a v1 endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Deprecation: @1796083200
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
Link: <https://api.acme.example/migrations/orders-v1-to-v2>; rel="deprecation"
```

The `Deprecation` value in the example is a Structured Field date per RFC 9745; in practice, use the actual timestamp from your release policy. `Sunset` uses an HTTP-date per RFC 8594. Notification headers do not replace migration guides or direct communication with client operators.

In Spring MVC, you can attach headers to v1 responses:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

class OrderV1LifecycleHeaders {

    private static final String DEPRECATION_DATE = "@1796083200";
    private static final String SUNSET_DATE = "Thu, 31 Dec 2026 23:59:59 GMT";

    ResponseEntity<EntityModel<OrderV1Response>> addHeaders(
            EntityModel<OrderV1Response> body
    ) {
        return ResponseEntity.ok()
                .header("Deprecation", DEPRECATION_DATE)
                .header("Sunset", SUNSET_DATE)
                .header(HttpHeaders.LINK,
                        "<https://api.acme.example/migrations/orders-v1-to-v2>; rel=\"deprecation\"")
                .body(body);
    }
}
```

This snippet only illustrates how to attach headers; in a real application, read deprecation and sunset dates from deployment configuration to avoid hard-coding timestamps in controllers. If v1 does not yet have a scheduled shutdown date, do not send a fake `Sunset` header.

## Testing Versioning with MockMvc

Tests should verify that each version returns the advertised representation, links, and media type. With URI versioning:

```java
import static org.hamcrest.Matchers.containsString;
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
class OrderVersioningTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void v1KeepsLegacyRepresentationAndLinks() throws Exception {
        mockMvc.perform(get("/api/v1/orders/ORD-1001")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.customerName").exists())
            .andExpect(jsonPath("$._links.self.href")
                    .value(containsString("/api/v1/orders/")));
    }

    @Test
    void v2ReturnsNewRepresentationAndVersionedSelfLink() throws Exception {
        mockMvc.perform(get("/api/v2/orders/ORD-1001")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.customer.firstName").exists())
            .andExpect(jsonPath("$.customer.lastName").exists())
            .andExpect(jsonPath("$._links.self.href")
                    .value(containsString("/api/v2/orders/")));
    }
}
```

In the test class, you need to import `containsString` from `org.hamcrest.Matchers`. The `ORD-1001` record must be created by a fixture or test database before running.

Verifying that the root advertises version links:

```java
mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.orders.href")
            .value(containsString("/api/v2/orders")))
    .andExpect(jsonPath("$._links['https://api.acme.example/rels/orders-v1'].href")
            .value(containsString("/api/v1/orders")))
    .andExpect(jsonPath("$._links.version-history.href").exists());
```

For media type versioning, test two different `Accept` headers and assert both `Content-Type` and body. For header or query parameter versioning, test cases with a version, without a version, and with an unsupported version. If the same URI returns multiple representations based on headers, verify `Vary` so caches do not mix responses.

Testing deprecation:

```java
mockMvc.perform(get("/api/v1/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().exists("Deprecation"))
    .andExpect(header().exists("Sunset"))
    .andExpect(header().string("Link", containsString("rel=\"deprecation\"")));
```

This test requires importing `header` from `MockMvcResultMatchers` and `containsString` from Hamcrest. Only assert `Sunset` if the server has announced an end-of-service date.

## Common Pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Changing only the DTO without updating the version contract | Clients do not know which representation is being returned | Publish versions via URI, media type, or the chosen mechanism |
| Mixing v1 links with v2 endpoints | Old clients get switched onto an incompatible contract | Keep links in each representation on the matching version |
| Versioning every relation | Clients lose the ability to reuse shared relations | Keep relations stable when semantics do not change |
| Changing semantics while keeping the old relation | Clients may execute the wrong action | Create a new relation/profile when meaning changes |
| Assuming `produces` automatically registers a vendor HAL converter | May cause 406 errors or non-HAL JSON | Register the corresponding hypermedia mapping/converter |
| Media type versioning without `Vary: Accept` | Caches may serve the wrong representation | Add `Vary: Accept` |
| Header versioning without accounting for caching | Caches may ignore the version header | Add the header to `Vary` and configure caching |
| Modifying v1 directly when releasing v2 | Old clients break unexpectedly | Maintain versions in parallel with a transition window |
| Publishing `Sunset` without a realistic plan | Clients lose trust in notifications | Only publish approved, actionable schedules |
| Adding only a successor link without a migration guide | Clients do not know how to handle payload changes | Provide profiles, migration docs, and examples |

## Workflow for Designing Versioned APIs with Hypermedia

1. Determine whether the change actually breaks the existing contract or can be implemented compatibly.
2. Choose the versioning scope: entire API, resource group, or representation.
3. Choose the versioning mechanism and define the default value.
4. Maintain a stable API root that publishes links to the current version and version history.
5. Create separate DTOs, assemblers, and controllers when representations differ significantly.
6. Ensure links in v1 representations continue to point to v1 resources; v2 links point to v2 resources.
7. Keep relations stable when semantics do not change; define new relations when semantics change.
8. Use `type`, profile, and version-history links to describe representations when useful.
9. Publish deprecation, migration guides, and sunset dates according to a clear policy.
10. Test representations, relations, hrefs, media types, cache headers, and version lifecycle with MockMvc.

## Conclusion

Versioning enables multiple generations of clients to use an API simultaneously during transitions. Spring HATEOAS adds discoverability: the API root advertises versioned resources, representations contain namespace-aligned links, and relations describe stable semantics. URI paths are a simple choice for parallel deployment; media types, headers, and query parameters can fit scenarios requiring representation negotiation or gateway integration. Whichever approach you choose, keep links and relations consistent, separate DTOs by contract, manage caches properly, and announce deprecation and sunset early enough. Clients can then select a supported version and continue navigating via hypermedia instead of relying on manually constructed URIs.

## References

- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): link model, relation types, and targets.
- [RFC 5829 – Link Relation Types for Simple Version Navigation between Web Resources](https://www.rfc-editor.org/rfc/rfc5829.html): `version-history`, `latest-version`, `predecessor-version`, `successor-version`, and related relations.
- [RFC 6906 – The 'profile' Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906.html): describing representation profiles.
- [RFC 9745 – The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html): notifying deprecated resources/APIs.
- [RFC 8594 – The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html): announcing when a resource is expected to become unavailable.
- [Spring Framework – Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html): request mapping configuration and `produces`/`consumes` conditions.
- [Spring HATEOAS Reference](https://docs.spring.io/spring-hateoas/docs/current/reference/html/): RepresentationModel, Link, hypermedia media types, and Spring HATEOAS configuration.

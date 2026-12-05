# Version Transitions

## Objectives

After this lesson, you will be able to plan moving clients from an older API version to a newer one, distinguish compatible changes from breaking changes, choose an appropriate versioning strategy, maintain two hypermedia contracts during the transition period, publish deprecation/sunset information, and test cross-version navigation with Spring HATEOAS.

## 1. Version Transition Is a Process

APIs evolve with business needs, data models, security requirements, and system architecture. One change may leave existing clients unaffected, while another may prevent clients from reading representations or executing operations.

A version transition is the process of introducing a new contract while managing clients that still depend on the old contract. This process typically includes:

1. Identifying which changes are compatible and which break compatibility.
2. Designing the new contract and how clients discover that version.
3. Maintaining the old version during an announced transition window.
4. Monitoring clients using the old version and supporting their migration.
5. Marking the old version as deprecated and announcing a sunset date once determined.
6. Retiring the old version when end-of-support conditions are met.

Spring HATEOAS helps servers publish resources and navigation capabilities via links. The framework does not decide versioning policies, support durations, or how clients migrate. Those decisions belong to API contract design and application operations.

## 2. Distinguishing Compatible Changes from Breaking Changes

Not every change requires creating a new major version. Evaluate client impact across data, relations, media types, and HTTP behavior.

| Change | Typical impact | New version needed? |
|---|---|---|
| Adding an optional data field | Clients ignoring unknown fields continue working | Usually no |
| Adding a new link relation | Older clients can ignore unknown links | Usually no |
| Adding a new enum value | Clients using exhaustive switches may fail | Depends on clients and contract |
| Removing a field used by clients | Clients may fail to deserialize or process | Usually yes |
| Renaming or changing relation semantics | Clients cannot find or misinterpret the link | Usually yes |
| Changing a field's data type | Clients may fail to parse | Usually yes |
| Removing an endpoint or affordance | Clients lose a capability they rely on | Usually yes |
| Changing status code or operation semantics | Clients may handle results incorrectly | Usually yes |
| Tightening validation or authorization | Previously valid requests may be rejected | Needs compatibility evaluation |

A change is compatible only if clients conforming to the old contract continue functioning. For example, adding a `refund` link can be safe for clients that ignore unknown relations. However, if clients are required to handle every advertised relation, or adding the link alters the business flow, it is no longer harmless.

Especially with hypermedia, keep relation semantics stable. Do not change the `collection` relation from "collection containing items" to "collection of related resources" simply because both targets share an endpoint.

## 3. Common Versioning Strategies

There are multiple ways for clients to select an API version. Each impacts URIs, caching, content negotiation, and link publishing.

| Strategy | Example | Advantages | Things to manage |
|---|---|---|---|
| URI path | `/v1/orders`, `/v2/orders` | Easy to recognize, route, and observe | Maintaining multiple routes; version appears in URI |
| Media type | `Accept: application/vnd.acme.order-v2+json` | Version tied to representation | Needs appropriate converters and negotiation |
| Request header | `X-API-Version: 2` | URIs can stay unchanged | Caches must vary on the version header |
| Query parameter | `/orders?version=2` | Easy to test | Easily creates multiple cache keys and hard-to-normalize URLs |

No single strategy fits every system. For public APIs needing easy discoverability and operations, URI path versioning is often straightforward to implement. Media type versioning works well when differences lie primarily in representations, though it requires exact serialization configuration. Header versioning must ensure proxies and caches do not serve responses from the wrong version.

Do not choose a versioning strategy solely because URLs look shorter. Base the choice on compatibility, caching, gateways, client libraries, and deployment workflows.

## 4. URI Path Versioning with Spring MVC and Spring HATEOAS

A simple approach is keeping separate routes for each version:

- `/v1/orders/{id}` returns the v1 contract representation.
- `/v2/orders/{id}` returns the v2 contract representation.

Example controller:

```java
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class VersionedOrderController {

    private final OrderService orderService;
    private final OrderV1Assembler v1Assembler;
    private final OrderV2Assembler v2Assembler;

    public VersionedOrderController(
            OrderService orderService,
            OrderV1Assembler v1Assembler,
            OrderV2Assembler v2Assembler) {
        this.orderService = orderService;
        this.v1Assembler = v1Assembler;
        this.v2Assembler = v2Assembler;
    }

    @GetMapping(
            value = "/v1/orders/{id}",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public OrderV1Model getV1(@PathVariable UUID id) {
        return v1Assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping(
            value = "/v2/orders/{id}",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public OrderV2Model getV2(@PathVariable UUID id) {
        return v2Assembler.toModel(orderService.getRequired(id));
    }
}
```

This example shares `OrderService` to fetch domain objects while keeping separate assemblers and representation models for each version. V1 might expose only `id`, `status`, and `total`; v2 might add a `fulfillment` structure or change how shipping addresses are represented.

Separating representations by version prevents a DTO change from unintentionally altering legacy responses. There is no need to duplicate domain models, repositories, or business services. Only separate the public-contract layers that need to differ.

## 5. Each Version Must Generate Links in Its Own URI Namespace

A common mistake is having a v2 controller return the new model while its assembler still generates links pointing to v1 routes. Clients start on v2 and accidentally fall back to v1 when following `self`, `collection`, or action links.

An assembler should reference the controller method matching its version:

```java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderV2Assembler
        implements RepresentationModelAssembler<Order, OrderV2Model> {

    @Override
    public OrderV2Model toModel(Order order) {
        OrderV2Model model = new OrderV2Model(
                order.getId(),
                order.getStatus(),
                order.getTotal(),
                order.getFulfillment()
        );

        model.add(linkTo(methodOn(VersionedOrderController.class)
                .getV2(order.getId())).withSelfRel());

        return model;
    }
}
```

The v1 assembler must build links to `getV1(...)`. If the model has links to collection, search, update, or cancel endpoints, those links must likewise be built against the controller or route of the matching version.

A useful rule: once a client enters through a v2 entry point, default navigation links stay in v2 unless the API intentionally advertises a cross-version relationship. This keeps clients from inadvertently mixing v1 and v2 requests within a single workflow.

## 6. Using the API Entry Point to Advertise New Versions

Clients need a stable starting point to discover versions. The API root can publish the default collection alongside a dedicated relation for the new version:

```json
{
  "_links": {
    "orders": {
      "href": "/v1/orders"
    },
    "https://api.example.com/rels/orders-v2": {
      "href": "/v2/orders"
    }
  }
}
```

Legacy clients can continue following the `orders` relation. Newer clients built to support v2 can look up the extension relation `https://api.example.com/rels/orders-v2`.

Extension relations must be defined and documented as part of the API vocabulary. If using HAL CURIEs, you can publish a prefix to shorten relation URIs. Never invent an arbitrary name and assume every client knows what it means.

You can also publish a link to migration documentation. The goal is for clients to discover that the new version exists and find guidance docs, while v1 responses continue preserving old relations and semantics during the compatibility period.

## 7. Versioning with Request Headers

If URIs must stay identical while representations are selected via headers, Spring MVC can distinguish mappings with header conditions.

Example:

```java
@GetMapping(
        value = "/orders/{id}",
        headers = "X-API-Version=1",
        produces = MediaTypes.HAL_JSON_VALUE
)
public OrderV1Model getV1(@PathVariable UUID id) {
    return v1Assembler.toModel(orderService.getRequired(id));
}

@GetMapping(
        value = "/orders/{id}",
        headers = "X-API-Version=2",
        produces = MediaTypes.HAL_JSON_VALUE
)
public OrderV2Model getV2(@PathVariable UUID id) {
    return v2Assembler.toModel(orderService.getRequired(id));
}
```

Clients must send `X-API-Version` on every request:

```http
GET /orders/42 HTTP/1.1
X-API-Version: 2
Accept: application/hal+json
```

Because the same URI can return different bodies depending on the header, responses must include:

```http
Vary: X-API-Version
```

`Vary` informs caches that this header affects the representation. Without it, a shared cache could serve a v1 response to a v2 request or vice versa.

Clearly specify behavior when the header is missing or contains an unsupported version. You can select a default version or return an error per contract, but never leave selection dependent on mapping order or undocumented configuration.

## 8. Versioning with Media Types

Another option is letting clients request a media type expressing the representation version:

```http
GET /orders/42 HTTP/1.1
Accept: application/vnd.acme.order-v2+json
```

This explicitly states that the client wants the v2 representation. However, Spring HATEOAS does not automatically turn `application/hal+json` into a versioned media type family. When using vendor-specific media types, the application must configure converters and content negotiation to properly serialize the hypermedia format, including links and embedded resources.

Do not merely add a vendor media type string to `produces` and assume the default HAL converter will handle it. Test the actual converter and response `Content-Type`.

If the application uses the same HAL media type across multiple URI-versioned paths—such as `application/hal+json` on both `/v1` and `/v2`—that remains a valid choice. The version is chosen by URI, while the media type describes the hypermedia format.

## 9. Keeping Relations Stable Within a Version

During transitions, clients rely on relations to locate links. Therefore:

- Keep legacy relations and legacy semantics in v1.
- Use stable relations for the same concept in v2 when semantics remain equivalent.
- Only create a new relation when the relationship genuinely carries a different meaning or clients must distinguish a new capability.
- Do not change a relation just because a route path changed.
- Never reuse an old relation for a target with different semantics.

For example, both v1 and v2 can use `self` to point to the current representation. But if v2 changes the meaning of a `cancel` link into a workflow requiring extra confirmation, evaluate whether that relation still shares the same semantics. If not, define and document a new relation.

Hypermedia clients should ignore unknown relations and handle the absence of optional links. This allows an API to add new capabilities without forcing every legacy client to upgrade immediately.

## 10. Deprecation and Sunset for Old Versions

Once an older version has been superseded, announce its lifecycle status clearly.

**Deprecation** indicates that an API or resource has been marked deprecated. Being deprecated does not mean the endpoint stops working immediately.

**Sunset** indicates when the resource is expected to become unavailable. This is an operational milestone that must be announced early enough for clients to migrate.

RFC 9745 defines the `Deprecation` header, whose value uses a Structured Field Date to specify when deprecation takes effect. RFC 8594 defines the `Sunset` header, using an HTTP-date to announce when the resource is expected to stop being served.

Example v1 response during the transition period:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Deprecation: @1798761600
Sunset: Fri, 31 Dec 2027 23:59:59 GMT
Link: <https://api.example.com/deprecations/orders-v1>; rel="deprecation"
```

Dates in the example only illustrate formatting. In production, use actual deprecation dates and sunset dates committed by the organization.

You can add a `deprecation` link relation to the HAL representation so clients discover documentation:

```java
import org.springframework.hateoas.Link;

model.add(Link.of(
        "https://api.example.com/deprecations/orders-v1"
).withRel("deprecation"));
```

Headers let HTTP clients and tools observe lifecycle status at the response level. Hypermedia links provide a path to migration guidance. Both can be used together.

## 11. Returning Deprecation Headers with ResponseEntity

For endpoints serving v1, you can attach deprecation metadata using `ResponseEntity`:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

Instant deprecatedAt =
        Instant.parse("2027-01-01T00:00:00Z");

Instant sunsetAt =
        Instant.parse("2027-12-31T23:59:59Z");

String deprecationValue =
        "@" + deprecatedAt.getEpochSecond();

String sunsetValue =
        DateTimeFormatter.RFC_1123_DATE_TIME.format(
                sunsetAt.atZone(ZoneOffset.UTC)
        );

return ResponseEntity.ok()
        .header("Deprecation", deprecationValue)
        .header("Sunset", sunsetValue)
        .header(
                HttpHeaders.LINK,
                "<https://api.example.com/deprecations/orders-v1>; rel=\"deprecation\""
        )
        .body(model);
```

In a real application, load dates from configuration or lifecycle metadata to avoid scattering hard-coded dates across controllers. Ensure every endpoint in v1 returns consistent metadata, including collection, item, and search resources if they share the same deprecation scope.

Do not send `Sunset` if a sufficiently reliable end-of-support date does not yet exist. Deprecation notices should not fabricate fake timeline commitments.

## 12. Phased Client Migration Plan

A transition plan can be broken into stages:

```mermaid
flowchart TD
    A[Evaluate v1 contract and clients] --> B[Design v2 contract]
    B --> C[Deploy v2 alongside v1]
    C --> D[Publish migration links and docs]
    D --> E[New clients start using v2]
    E --> F[Mark v1 deprecated]
    F --> G[Monitor traffic and support migration]
    G --> H{Sunset criteria met?}
    H -->|No| G
    H -->|Yes| I[Retire v1 per plan]
```

**Evaluate the contract:** list the fields, relations, affordances, status codes, and media types used by current clients. Identify concrete breaking changes rather than merely renaming a version label.

**Deploy in parallel:** provide v2 while v1 continues running. Share domain services and business logic where appropriate, while keeping representations and link builders versioned.

**Publish migration guidance:** supply changelogs, request/response examples, and support deadlines. The API root can publish links to v2 or migration documentation.

**Mark deprecated:** add deprecation headers and documentation relations to v1 responses. Announce through API release channels agreed upon with consumers.

**Monitor:** measure requests by version, normalized client or API key identifier, route template, and timestamp. Never log access tokens or sensitive data to identify clients.

**Sunset:** retire v1 only when support conditions are satisfied, the notice window has elapsed, and remaining clients have been addressed.

## 13. Monitoring Usage of Older Versions

Before removing v1, gather metrics showing which clients still depend on it.

Metrics to track:

| Metric | Purpose |
|---|---|
| Request count by version | See v1 vs. v2 adoption |
| Unique client references | Identify how many clients remain active |
| Error rate by version | Detect clients hitting issues during migration |
| Requests by route template | Find which v1 endpoints are still called |
| Client's most recent request date | Help identify clients that have stopped calling |
| Traversal rate to v2 links | Measure discovery of the new version if instrumented |

Use normalized or pseudonymized client references. Never use tokens, cookies, or full authentication headers as metric labels.

Do not rely solely on total traffic volume. A critical integration client might only call the API a few times per month. Combine metrics with registered consumer lists and support agreements before deciding on sunset.

## 14. Testing Two Versions and Link Traversal

Tests must verify that each version returns the expected representation and that links do not point to the wrong version.

Example checking v1:

```java
mockMvc.perform(get("/v1/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.status").exists())
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/v1/orders/" + orderId)));
```

Checking v2:

```java
mockMvc.perform(get("/v2/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.fulfillment").exists())
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/v2/orders/" + orderId)));
```

These assertions assume v1 has `status`, v2 has `fulfillment`, and each assembler generates a self link on its matching route. Adjust to match your actual schema.

Verifying v1 responses advertise deprecation metadata:

```java
mockMvc.perform(get("/v1/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().exists("Deprecation"))
    .andExpect(header().exists("Sunset"))
    .andExpect(header().string(
            HttpHeaders.LINK,
            containsString("rel=\"deprecation\"")
    ));
```

If using header versioning on the same URI, verify cache variation:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .header("X-API-Version", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().string(
            HttpHeaders.VARY,
            containsString("X-API-Version")
    ));
```

In addition, test:

1. The API root advertises the v2 link under the documented relation.
2. V1 clients still receive legacy schemas and relations during the support window.
3. V2 `self`, collection, search, and affordance links stay within the v2 namespace.
4. Newly added links do not break v1 clients that ignore unknown relations.
5. Unsupported versions receive the status and error representation defined by the contract.
6. Deprecation and sunset dates are formatted validly.
7. V1 routes stop serving after sunset per the announced plan.

## 15. Common Pitfalls

**Editing the v1 schema in place and simply renaming it v2.** Legacy clients can break immediately upon deployment. Maintain separate v1 representations during the transition window.

**Sharing one assembler across all versions.** Links may point to the wrong route, or new models may accidentally change legacy responses. Separate assemblers per version when contracts differ.

**Versioning URLs without versioning generated links.** Clients start on v2 and follow a link back to v1. Test full traversal, not just self links.

**Assuming adding fields is always compatible.** Strict deserializers or exhaustive enum handlers can fail. Check how real clients process unknown data.

**Using vendor media types without configuring converters.** Spring HATEOAS does not automatically treat arbitrary custom media types as HAL. Test converters and content negotiation.

**Using header versioning without Vary.** Caches may serve responses from the wrong version. Add `Vary` for headers involved in response selection.

**Marking deprecated without providing migration instructions.** Clients know the old version is retiring but not where to go. Provide deprecation links and migration documentation.

**Confusing deprecation with sunset.** Deprecated does not mean the endpoint shuts down immediately. Announce a separate sunset date once a firm plan exists.

**Removing v1 solely because overall traffic is low.** A low-volume consumer may still be a critical integration. Check client references and support agreements before retiring.

**Changing relations alongside versions without documentation.** Clients need to learn the new vocabulary. Keep relations compatible when semantics are unchanged or publish documented new relations.

## 16. Design Principles

- Create a new version only for significant breaking changes, not for every minor tweak.
- Clearly define schemas, relations, affordances, media types, and status codes for each version.
- Maintain separate representation models and assemblers when contracts differ.
- Share domain services when business logic has not changed.
- Advertise new versions through the entry point or chosen negotiation mechanism.
- Keep link traversal within the matching version namespace.
- Use `Deprecation` and `Sunset` according to standard semantics and formats.
- Provide links to deprecation and migration documentation.
- Monitor v1 usage before sunsetting.
- Test versioned responses, links, caching, and support lifecycle headers.
- Retire older versions only after completing the transition window and criteria.

## Conclusion

Version transitions are about managing compatibility between old and new contracts. Spring HATEOAS helps each version publish appropriate representations and links, while the application must decide how versions are selected, routes maintained, deprecation announced, and sunset scheduled. Deploy new versions in parallel, use separate assemblers to keep links in the right URI namespace, provide migration guides, and track clients still using older versions. Test schemas, relations, media types, caches, and lifecycle headers before retiring an old contract.

## References

- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS Reference – Building links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder)
- [Spring Framework Reference – Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [RFC 9745 – The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html)
- [RFC 8594 – The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)

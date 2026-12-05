# Legacy Clients and New Links

A REST API often has to serve multiple generations of clients at the same time. An older client may be looking for the relation acme:approve-order while a newer client has moved to the relation acme:approve; or a client may still call /api/v1/orders/42 while the server has introduced /api/v2/orders/42. If links change without a plan, legacy clients may fail to find an action, call the wrong endpoint, or be unable to read the new representation.

Hypermedia reduces coupling to URI structure because clients discover targets via link relations. When the server changes href while preserving relation semantics, clients follow the new link without needing to know the path changed. When a relation or representation changes incompatibly, the server needs a transition period: publishing the new link, keeping the old alias for legacy clients, marking the old link as deprecated, and removing it only after a planned end-of-support schedule.

This lesson covers how to design compatible changes in Spring HATEOAS, distinguish URI changes from contract changes, maintain old and new relations, use deprecation metadata, choose a versioning strategy, and test multiple client generations.

## 1. What Breaks Legacy Clients?

A hypermedia client typically looks up a link by relation and follows its href:

~~~java
Link approve = order.getRequiredLink(OrderRelations.LEGACY_APPROVE_ORDER);
// Client sends the request to approve.getHref().
~~~

Clients can continue working when the server changes the target URI while keeping the acme:approve-order relation and the same interaction model. For example:

| Change | Impact on legacy clients |
| --- | --- |
| href changes from /api/orders/42/approve to /api/v2/orders/42/approval | Usually compatible if the client follows links and method/payload remain supported |
| Adding a new link relation | Usually compatible if clients ignore unknown relations |
| Adding a new JSON field | Usually compatible if clients ignore unknown fields |
| Removing or renaming a relation used by clients | Incompatible |
| Changing the HTTP method or request body of an action | Potentially incompatible |
| Changing the business meaning of a relation | Semantically incompatible |
| Removing a required field or changing a data type | Incompatible for clients depending on that field |

Hypermedia does not automatically make every change compatible. It gives the server control over links and helps clients discover actions, but both sides must still agree on relation semantics, media types, and data structures.

## 2. Keeping Relations Stable When Only URIs Change

A relation expresses the meaning of a link; href expresses the current address. If the action is still approving an order, the relation should stay the same even if the endpoint changes. The HAL examples below assume the application has configured a CurieProvider with the acme prefix:

Old API:

~~~json
{
    "_links": {
      "curies": {
        "name": "acme",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      },
    "acme:approve-order": {
      "href": "/api/orders/42/approve"
    }
  }
}
~~~

New API:

~~~json
{
    "_links": {
      "curies": {
        "name": "acme",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      },
    "acme:approve-order": {
      "href": "/api/v2/orders/42/approval"
    }
  }
}
~~~

Clients look up acme:approve-order in both representations and follow the target published by the server. Clients do not need to manually append /approve or /approval to the order URI.

In Spring HATEOAS, generating links from controller mappings helps the server keep href aligned with endpoints:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;

Link approve = linkTo(methodOn(OrderV2Controller.class)
        .approve(orderId))
        .withRel(OrderRelations.LEGACY_APPROVE_ORDER);
~~~

The example assumes OrderV2Controller.approve(...) maps to the new endpoint. methodOn(...) reads the mapping to build the URI; it does not invoke the order approval business logic.

Keeping relations stable is the simplest transition path when only URL structure, gateways, hosts, or controller mappings change. If the semantics of the action change, introduce a new relation rather than reusing the old relation for a different meaning.

## 3. Legacy Clients Must Ignore Unknown Links and Fields

An evolvable client should:

- Look up only the relations it understands, without requiring an exact match on the full link list.
- Ignore new relations it does not recognize.
- Ignore extra JSON fields when those fields are not part of the required contract.
- Never infer endpoints from entity names or URI structure.
- Never assume an action is always present in every state.

For example, a legacy client may only need the self and acme:approve-order relations. The server can add acme:cancel-order, acme:refund-order, or acme:audit-history; the legacy client should not fail merely because the response contains additional links.

Similarly, a new representation may add priority or lastModifiedAt fields. A legacy client using a flexible mapper that ignores unknown fields will stay compatible much more easily than a client requiring strict JSON schema equality.

This does not mean the server is free to change any field arbitrarily. If a legacy client expects status as a string with known values, changing that field to an object or altering enum semantics can still break the client.

## 4. When Is a New Relation Needed?

Create a new relation when the new action has different semantics or an incompatible interaction model. For example:

| Old relation | New relation | Reason |
| --- | --- | --- |
| acme:approve-order | acme:approve-order-with-review | The new action requires a confirmation or review step |
| acme:refund-order | acme:request-refund | Clients submit a refund request instead of issuing a refund immediately |
| acme:publish | acme:schedule-publication | The new action schedules publication rather than publishing immediately |

Custom relations should use stable absolute URIs:

~~~java
import org.springframework.hateoas.LinkRelation;

public final class OrderRelations {

    public static final LinkRelation LEGACY_APPROVE_ORDER =
            LinkRelation.of("https://api.example.com/rels/approve-order");

    public static final LinkRelation APPROVE_ORDER =
            LinkRelation.of("https://api.example.com/rels/approve");

    public static final LinkRelation REQUEST_REFUND =
            LinkRelation.of("https://api.example.com/rels/request-refund");

    private OrderRelations() {
    }
}
~~~

A relation URI is a public semantic identifier, not an endpoint. The target URI can change while the relation stays stable. Do not attach the endpoint URL version to a relation solely because the API changed its path from v1 to v2.

## 5. Maintaining Old and New Relations During Transition

If an old relation is renamed while the action semantics remain equivalent, the server can advertise both relations for a period of time:

~~~json
{
  "_links": {
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:approve-order": {
      "href": "https://api.example.com/api/v2/orders/42/approval",
      "deprecation": "https://api.example.com/deprecations/approve-order"
    },
    "acme:approve": {
      "href": "https://api.example.com/api/v2/orders/42/approval"
    }
  }
}
~~~

Legacy clients continue looking for acme:approve-order; newer clients prefer acme:approve. Both links can point to the same target if the HTTP method, payload, and outcome remain compatible.

When two actions differ in semantics or inputs, do not point both relations to the same endpoint just to preserve legacy clients. Maintain a compatibility endpoint adapter or handler for the legacy relation, translate the legacy request to the new internal model, and return a response adhering to the legacy contract.

Do not remove the old relation immediately when adding the new relation. The transition window needs enough time for clients to be updated and deployed. The end-of-support schedule must be communicated via documentation, headers, or an appropriate deprecation resource.

## 6. Marking Old Links Deprecated in Spring HATEOAS

Spring HATEOAS Link supports deprecation metadata. The deprecation URI should point to documentation explaining which link is deprecated, why, the replacement option, and the end-of-support milestone:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;

Link legacyApprove = linkTo(methodOn(OrderV1Controller.class)
        .approve(orderId))
        .withRel(OrderRelations.LEGACY_APPROVE_ORDER)
        .withDeprecation(
                "https://api.example.com/deprecations/approve-order"
        );

Link currentApprove = linkTo(methodOn(OrderV2Controller.class)
        .approve(orderId))
        .withRel(OrderRelations.APPROVE_ORDER);
~~~

withDeprecation(...) attaches the deprecation documentation URI to the link. With HAL, this metadata is serialized as the deprecation property on the link object. This metadata warns clients and developer tooling; it does not block requests or remove endpoints on its own.

A deprecation page should describe:

- The legacy relation and currently supported target.
- The recommended new relation.
- Differences in method, payload, or semantics, if any.
- Client versions that need to upgrade.
- Deprecation start date and planned end-of-support date.
- Migration instructions and how to get support.

## 7. New Clients Prefer New Relations, with a Fallback

During transition, new clients can look for the current relation first and fall back to the legacy relation:

~~~java
import java.util.Optional;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.RepresentationModel;

Optional<Link> approveLink = order.getLink(OrderRelations.APPROVE_ORDER)
        .or(() -> order.getLink(OrderRelations.LEGACY_APPROVE_ORDER));

Link selected = approveLink.orElseThrow(
        () -> new IllegalStateException("Order approval is unavailable")
);
~~~

The example above assumes order is a deserialized RepresentationModel and OrderRelations.APPROVE_ORDER is a custom LinkRelation. The client prefers the new relation and falls back to the legacy relation only when the server does not yet advertise the new relation.

Fallbacks must be time-bounded. If clients keep fallback logic indefinitely, the server can never finish the migration. Once the new client version is widely deployed, remove the fallback in a subsequent client release and monitor legacy relation usage before the server removes the alias.

If legacy clients cannot be upgraded, the server must maintain the legacy relation or adapter endpoint for the committed support duration. You cannot expect a legacy client to understand a new relation it was never programmed to recognize.

## 8. Choosing a Versioning Strategy for the API

Spring HATEOAS provides the link model and hypermedia serializers; it does not enforce a single versioning strategy. Applications must choose how to differentiate API contracts based on clients, gateways, media types, and operational requirements.

| Strategy | Example | Advantages | Costs |
| --- | --- | --- | --- |
| URI path | /api/v1/orders/42 and /api/v2/orders/42 | Easy to observe, route, and run in parallel | Can duplicate controllers or adapters |
| Media type | Accept: application/vnd.acme.order-v2+json | Version is tied to representation and content negotiation | Harder to debug; requires configuring negotiation and docs |
| Profile | application/hal+json;profile="https://api.example.com/profiles/order-v2" | Describes representation semantics/constraints | Both client and server must understand profiles; profiles do not create versioned endpoints themselves |
| Query parameter | ?api-version=2 | Easy to add at some gateways | Easily forgotten in cache keys, links, and logs |

No option guarantees compatibility automatically. With URI versioning, links in v1 representations should point to resources/actions belonging to the v1 contract; v2 representations can point to v2. With media type versioning, the same URI can return different representations per Accept, so caches must distinguish variants using Vary: Accept.

A profile describes a set of semantics or conventions for a representation. It is not a complete substitute for versioning when payload structures or HTTP behaviors change incompatibly.

## 9. Maintaining Separate Entry Points for URI Versions

With URI versioning, two entry points can be maintained during the transition period:

~~~text
https://api.example.com/api/v1
https://api.example.com/api/v2
~~~

Each entry point publishes the relations matching that version's contract. For example:

~~~json
{
  "_links": {
    "orders": {
      "href": "https://api.example.com/api/v1/orders"
    }
  }
}
~~~

V2 entry point:

~~~json
{
  "_links": {
    "orders": {
      "href": "https://api.example.com/api/v2/orders"
    }
  }
}
~~~

V1 clients start at the v1 root and only receive links belonging to the v1 contract. V2 clients start at the v2 root. This prevents an older client from calling an unversioned root and unexpectedly receiving v2 target links with new payloads or methods.

If the application has an unversioned root, clearly define which version that root represents. Do not silently switch the default root to a new version while legacy clients still depend on the old semantics.

## 10. Using the Same Relation Across Versions When Semantics Are Unchanged

The orders relation can be used in both API v1 and v2 if in both versions it still means the orders collection. Targets differ by version:

~~~java
Link ordersV1 = linkTo(methodOn(OrderV1Controller.class)
        .all())
        .withRel("orders");

Link ordersV2 = linkTo(methodOn(OrderV2Controller.class)
        .all())
        .withRel("orders");
~~~

These are two representations built in two different version contexts; each context emits links appropriate for the version the client is using. Do not return two links with the same orders relation in the same representation unless clients have explicit rules to distinguish them.

If a relation keeps the same name while its semantics have changed, a new relation is needed. For example, if orders in v1 returns all orders on an account, whereas orders in v2 returns only active orders, clients may misinterpret results. Clarify semantics through a new relation/profile or preserve the old behavior for the older version.

## 11. Representation Versioning via Media Types

Media type versioning lets clients request a specific representation via Accept:

~~~http
GET /api/orders/42
Accept: application/vnd.acme.order-v1+json
~~~

New client:

~~~http
GET /api/orders/42
Accept: application/vnd.acme.order-v2+json
~~~

The application must configure content negotiation and select the corresponding representation. Simply declaring a media type string in an annotation does not automatically convert domain models or adapt differing fields.

If using HAL and profiles to distinguish semantics, requests can use:

~~~http
GET /api/orders/42
Accept: application/hal+json;profile="https://api.example.com/profiles/order-v2"
~~~

The server must return a Content-Type matching the selected representation and handle unsupported media types, typically with 406 Not Acceptable. Clients should send a specific media type rather than assuming the server always returns the latest version.

For responses that vary by Accept, add Vary: Accept so caches distinguish representations. Do not use a URI-only cache key when the same URI serves different contracts.

## 12. Separating the Domain Model from Representation Versions

Do not force a persistence entity to change with every API version. Use separate DTOs or assemblers for each representation:

~~~java
public record OrderV1Dto(
        Long id,
        String status,
        String customerName
) {
}

public record OrderV2Dto(
        Long id,
        String state,
        CustomerSummary customer,
        boolean cancellable
) {
}
~~~

The v1 and v2 assemblers map the same domain model to the appropriate representation:

~~~java
public EntityModel<OrderV1Dto> toV1Model(Order order) {
    OrderV1Dto dto = new OrderV1Dto(
            order.getId(),
            order.getStatus().name(),
            order.getCustomer().getName()
    );

    return EntityModel.of(dto,
            linkTo(methodOn(OrderV1Controller.class)
                    .one(order.getId()))
                    .withSelfRel());
}
~~~

~~~java
public EntityModel<OrderV2Dto> toV2Model(Order order) {
    OrderV2Dto dto = new OrderV2Dto(
            order.getId(),
            order.getStatus().name(),
            new CustomerSummary(
                    order.getCustomer().getId(),
                    order.getCustomer().getName()
            ),
            order.canCancel()
    );

    return EntityModel.of(dto,
            linkTo(methodOn(OrderV2Controller.class)
                    .one(order.getId()))
                    .withSelfRel());
}
~~~

Separate DTOs/assemblers keep the legacy contract stable while new representations organize fields differently. Both can still share domain services and business policies. Ensure action links in each representation point to endpoints corresponding to that version.

## 13. Using Link Deprecation and HTTP Deprecation

Deprecation metadata on a link indicates that a specific relationship is no longer recommended. In addition, the server can emit deprecation/sunset headers per the published API lifecycle policy:

~~~http
Deprecation: @1798761600
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
Link: <https://api.example.com/deprecations/order-v1>; rel="deprecation"
~~~

The header example above only illustrates formatting; timestamps and dates must be replaced with the API's actual schedule. The Deprecation header announces that a resource/API is or will be deprecated per RFC 9745; Sunset announces when the resource is expected to become unavailable per RFC 8594. The deprecation link relation can point to explanatory documentation.

Link-level deprecation metadata and HTTP deprecation headers have different scopes:

- Link.withDeprecation: warns about a specific link relation.
- Deprecation header: communicates the deprecated status of the resource/API.
- Sunset header: communicates when the resource is expected to stop operating.
- Deprecation documentation: explains changes, impacts, and migration guidance.

Do not treat deprecation headers as an automatic replacement for endpoints. The server must still maintain compatible behavior during the announced transition period.

## 14. Migration Workflow Without Breaking Legacy Clients

A practical workflow can include these stages:

1. Audit the current contract: list the relations, target URIs, HTTP methods, payloads, status codes, and media types used by legacy clients.
2. Identify compatible changes: separate changes affecting only href from changes to relations, semantics, methods, or representations.
3. Publish new links: keep the old relation if semantics have not changed; if a relation is renamed, publish the new relation alongside the old alias.
4. Mark deprecations: attach deprecation metadata to old links, and provide documentation and a transition window.
5. Upgrade clients: new clients prefer new relations and use time-bounded fallbacks when older servers must be supported.
6. Monitor and retire support: measure usage of legacy endpoints/relations, notify consumers before removal, and keep rollback capability for an appropriate period.

When measuring legacy link usage, log safe telemetry such as route names, relation identifiers, and client versions. Do not log tokens, sensitive query strings, or payloads containing personal data.

## 15. Testing Representations Containing Old and New Links

MockMvc can verify that the server retains the legacy relation during transition while also publishing the new relation:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderV2Controller.class)
class OrderVersionCompatibilityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesCurrentAndLegacyApproveRelationsDuringMigration()
            throws Exception {
        mockMvc.perform(get("/api/v2/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links['acme:approve'].href").exists())
                .andExpect(jsonPath("$._links['acme:approve-order'].href").exists())
                .andExpect(jsonPath(
                        "$._links['acme:approve-order'].deprecation"
                ).value("https://api.example.com/deprecations/approve-order"));
    }
}
~~~

The test must set up a fixture where order 42 is approvable, policy permits publishing both links during migration, and OrderV2Controller dependencies are mocked. If the endpoint only emits one relation depending on client version, test v1 and v2 representations separately instead of expecting both relations in the same response.

## 16. Testing That Legacy Clients Can Still Follow Legacy Relations

A client contract test can use Traverson to verify that the legacy entry point still resolves to a link understood by legacy clients:

~~~java
import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

import static org.assertj.core.api.Assertions.assertThat;

class LegacyClientTraversalTest {

    @Test
    void legacyRelationStillResolvesToSupportedTarget() {
        Traverson traverson = new Traverson(
                URI.create("https://api.example.com/api/v1/orders/42"),
                MediaTypes.HAL_JSON
        );

        var legacyApprove = traverson
                .follow("acme:approve-order")
                .asLink();

        assertThat(legacyApprove.getHref())
                .contains("/approval");
    }
}
~~~

This is an illustrative test against an API test server running at the v1 entry point. In real integration tests, use RANDOM_PORT, MockWebServer, or an HTTP stub to avoid calling external systems. Assertions should check important relations and semantics; avoid hard-coding full hostnames if the test environment uses dynamic ports.

## 17. Testing Content Negotiation and Cache Variation

If the API versions via media types, test the response corresponding to each Accept header:

~~~java
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

import org.springframework.test.web.servlet.request.MockMvcRequestBuilders;

mockMvc.perform(MockMvcRequestBuilders.get("/api/orders/42")
        .accept("application/vnd.acme.order-v1+json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            "application/vnd.acme.order-v1+json"));

mockMvc.perform(get("/api/orders/42")
        .accept("application/vnd.acme.order-v2+json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            "application/vnd.acme.order-v2+json"));
~~~

The content() matchers must be imported from MockMvcResultMatchers. The example assumes the application has registered converters and configured negotiation for both media types. Add a 406 Not Acceptable test for when a client requests an unsupported version.

If the same URI returns multiple representations based on Accept, check the Vary: Accept header and cache policy. For user-personalized representations, also apply appropriate cache policies such as private or no-store.

## 18. Common Pitfalls

**Changing href and relation at the same time when semantics did not change.** Keep the old relation and update only the target URI so hypermedia clients continue functioning.

**Removing the old relation immediately when releasing a new relation.** Maintain the alias during migration and mark it as deprecated.

**Reusing an old relation for an action with different semantics.** Create a new relation so clients do not trigger the wrong business behavior.

**Assuming legacy clients automatically understand new relations.** Clients only recognize the vocabulary they were programmed or configured with. Keep aliases or upgrade clients.

**Letting clients construct URIs from versions.** Follow links published by the server; avoid concatenating /v2 or endpoint names on the client side.

**Returning a v2 representation from a v1 entry point.** Preserve the old entry point/version contract or use explicit content negotiation.

**Treating profiles as automatic versioning.** Profiles describe semantics/constraints; the application must still configure representation selection and handling.

**Confusing deprecation with sunset.** Deprecated means no longer recommended; sunset is when the resource is expected to stop operating.

**Failing to test legacy clients.** Testing only the new server response is insufficient. Test legacy client traversal and parsing against new representations.

**Caching versions solely by URI.** When responses depend on Accept, caches must differentiate variants and honor Vary properly.

## 19. Key Takeaways

Hypermedia clients can tolerate URI changes when the server preserves relation names and action semantics. When a relation must change, the server should advertise the new relation alongside the old alias during a transition period, attach deprecation metadata, and maintain compatible endpoints until the announced end-of-support date.

Spring HATEOAS helps generate links from controller mappings and attach deprecation metadata with Link.withDeprecation(...). Applications must still design versioning via URIs, media types, or profiles, separate DTOs/assemblers per contract, and select the matching representation. New clients should prefer new relations with time-bounded fallbacks; legacy clients continue using legacy relations until upgraded.

Test multiple client generations, old/new links, media types, deprecation, and cache variations before retiring old contracts. Hypermedia lets the server guide API discovery, while real-world compatibility still relies on keeping published semantics and protocols stable.

## References

- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 6906 – The profile Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906.html)
- [RFC 8594 – The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html)
- [RFC 9745 – The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html)
- [Spring HATEOAS Reference – Links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links)
- [Spring HATEOAS Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring Framework Reference – Content Negotiation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/content-negotiation.html)

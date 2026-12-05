# Relations Across Versions

An orders API might move its collection endpoint from `/api/v1/orders` to `/api/v2/orders`. Clients using hypermedia do not need to construct versioned paths themselves if the server publishes a link to the collection. However, when transitioning across versions, you must decide whether the link's relation should remain the same or receive a new identifier. The answer depends on the semantics the relation represents, not merely on whether the target URL changed.

In hypermedia design, distinguish three layers: **API version**, **representation version**, and **link relation semantics**. An API can change routes or schemas while the relation retains the same meaning. Conversely, if a relation's meaning changes incompatibly, publish a new relation so clients do not misinterpret the capability or target resource.

## Three Concepts to Separate

Web API versioning often involves multiple parts. Do not assume every version change forces you to change link relations.

| Component | Question to answer | Example |
| --- | --- | --- |
| API version | Which API contract is the client calling? | `/api/v1/orders`, `/api/v2/orders`. |
| Representation version/profile | Which structure or semantics does the returned data have? | `application/vnd.acme.order-v2+json`, profile `https://api.example.com/profiles/order-v2`. |
| Link relation | What does the target mean relative to the context? | `https://api.example.com/rels/orders`, `.../rels/approve`. |

An API version can change routes, schemas, validation, or HTTP behavior. A representation profile describes how to interpret a representation. A relation describes the relationship between a context and a target. These three can evolve independently, but must be advertised consistently.

## Keeping Relations Stable When Only the Target URI Changes

Suppose the `acme:orders` relation always means "go to the orders collection that the client can query". Initially it points to `/api/v1/orders`; later it moves to `/commerce/orders`.

```text
API root
   |
   | rel="acme:orders"
   v
v1: /api/v1/orders

After changing the route:

API root
   |
   | rel="acme:orders"
   v
v2: /commerce/orders
```

If the semantics remain the orders collection and clients can handle a compatible representation, the relation URI should stay the same. The server updates `href`; clients continue looking up the `acme:orders` relation and following the new link.

Example of two responses at two points in time:

```json
{
  "_links": {
    "self": { "href": "/api" },
    "acme:orders": { "href": "/api/v1/orders" }
  }
}
```

After changing the route:

```json
{
  "_links": {
    "self": { "href": "/api" },
    "acme:orders": { "href": "/commerce/orders" }
  }
}
```

Clients do not need to know that the route changed. This is a core benefit of hypermedia: a stable relation acts as a semantic identifier, while the target URI is provided by the server at runtime.

This does not mean every schema change is safe. If older clients cannot process the new representation, the server still needs compatibility mechanisms, media types/profiles, or separate API versions. Keeping a relation is only sensible when the relationship semantics remain valid and clients have a way to recognize representations they support.

## When Is a New Relation Needed?

A relation URI identifies semantics. If semantics change incompatibly, reusing the old URI can cause clients to misinterpret the target or perform unintended actions.

For example, the old `approve` relation meant "submit the order into the approval workflow". After a business change, the new target instead means "approve and confirm the order immediately". The two operations differ in consequences and permissions. Do not silently alter the semantics of an existing relation.

You can create new relations:

```text
https://api.example.com/rels/submit-for-approval
https://api.example.com/rels/approve-order
```

Or if an organization wants to make two versioned contracts explicit:

```text
https://api.example.com/rels/approve-v1
https://api.example.com/rels/approve-v2
```

The `v1`/`v2` suffix is not an RFC requirement; it is an application naming convention. Use it only when the two relations genuinely have different semantics or when clients must explicitly choose a capability per contract. Do not append versions to relation URIs merely because an endpoint moved from `/v1` to `/v2`.

A new relation must be documented as a distinct identifier: context, target, semantics, appearance conditions, HTTP method, media types, authorization, and possible errors. The old relation URI continues to hold its original meaning, even after the API stops serving that target.

## Relation URIs Are Not API Endpoint Versions

Keep relation URIs and target URIs separate:

| Component | Example | Role |
| --- | --- | --- |
| Relation URI | `https://api.example.com/rels/orders` | Identifies the "orders collection" semantics. |
| Target v1 | `https://api.example.com/api/v1/orders` | Concrete endpoint for API version 1. |
| Target v2 | `https://api.example.com/api/v2/orders` | Concrete endpoint for API version 2. |

A relation URI does not need to contain `/v1` or `/v2` if its semantics have not changed. Target URIs can be versioned via path, query, header, or other routing mechanisms.

Do not treat the target path as a relation. For example, a client should not infer that `/api/v2/orders` corresponds to a relation `orders-v2` if the server has not advertised those semantics. Clients should read the relation and `href` directly from the response.

## Versioning Strategies and Their Hypermedia Impact

An API can choose from several versioning strategies. Hypermedia does not mandate a specific strategy; it helps clients discover targets rather than constructing URIs themselves.

| Strategy | Example | What clients should observe |
| --- | --- | --- |
| URI path | `/api/v2/orders` | Link `href` points to the corresponding versioned path. |
| Vendor media type | `application/vnd.acme.orders-v2+json` | `type`/media type and `Accept` express the requested representation. |
| Header version | `Accept: application/json; version=2` | Client sends the documented header; links may keep the URI while representation varies by header. |
| Profile | `profile="https://api.example.com/profiles/orders-v2"` | Client recognizes representation profile/semantics per the contract. |

No single strategy fits every system. Regardless of the choice, the API must document how clients select a version, support lifecycles, and behavior when a version is unsupported.

### Version in URI path

This is the easiest approach to observe and test. The root resource can point to the current version:

```json
{
  "_links": {
    "self": { "href": "/api" },
    "acme:orders": { "href": "/api/v2/orders" }
  }
}
```

Clients follow `acme:orders` without manually appending `/v2`. When the server changes versions, it updates the target in the root response or exposes a separate versioned root.

### Version in media type

When the same URI can return multiple representations, media types allow clients to request the contract they support. A link can advertise `type` as a hint about the target's media type:

```json
{
  "_links": {
    "self": { "href": "/api/orders/ord-1042" },
    "alternate": {
      "href": "/api/v2/orders/ord-1042",
      "type": "application/vnd.acme.order-v2+json"
    }
  }
}
```

The `type` attribute is metadata hinting at the target's media type; it does not perform content negotiation on its own and does not replace sending an appropriate `Accept` header. Clients must handle `406 Not Acceptable` or negotiation errors according to the contract.

### Version via profile

A profile describes additional semantics or conventions of a representation. The `profile` relation can point to a profile document:

```json
{
  "_links": {
    "profile": {
      "href": "https://api.example.com/profiles/order-v2"
    }
  }
}
```

A profile helps clients understand which conventions a representation follows. Do not use `profile` to pretend all API changes are compatible; profile documentation must clearly state which fields, semantics, constraints, and behaviors were added or modified.

## Using Standard Relations for Version History

The IANA Link Relations Registry includes relations for navigating between versions of a resource. RFC 5829 defines several relations such as:

- `successor-version`: the next version of the context resource.
- `predecessor-version`: the previous version of the context resource.
- `version-history`: a resource providing the history of versions.

These relations are appropriate when a resource has linked versions in a history chain. They do not replace business relations such as `orders` or API version selection mechanisms. Only advertise them when the target genuinely represents the next version, previous version, or history of the same resource.

Example of a versioned document resource:

```json
{
  "id": "policy-17",
  "version": 1,
  "_links": {
    "self": { "href": "/api/policies/policy-17/versions/1" },
    "successor-version": {
      "href": "/api/policies/policy-17/versions/2"
    },
    "version-history": {
      "href": "/api/policies/policy-17/versions"
    }
  }
}
```

Version 2 can provide `predecessor-version` pointing back to version 1. If the current version has no successor yet, do not add a `successor-version` link with a placeholder or empty URI.

## Representing Version Relations in Spring HATEOAS

Spring HATEOAS provides `IanaLinkRelations` for standard relations. Use constants instead of scattering raw relation strings:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

EntityModel<PolicyVersionView> model = EntityModel.of(policyVersion);

model.add(Link.of(
    "/api/policies/policy-17/versions/2",
    IanaLinkRelations.SUCCESSOR_VERSION));

model.add(Link.of(
    "/api/policies/policy-17/versions",
    IanaLinkRelations.VERSION_HISTORY));
```

This example assumes policy version 1 has a successor at version 2. In a real application, build links with `WebMvcLinkBuilder` when targets belong to a Spring MVC controller:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

model.add(linkTo(methodOn(PolicyController.class)
        .version(policyId, 2))
    .withRel(IanaLinkRelations.SUCCESSOR_VERSION));

model.add(linkTo(methodOn(PolicyController.class)
        .versions(policyId))
    .withRel(IanaLinkRelations.VERSION_HISTORY));
```

`methodOn(...)` inspects controller mappings and parameters to construct the URI. It does not invoke the controller method. Only add the successor link when the next version exists and the caller is permitted to access it.

## Creating Custom Relations with Versioned Semantics

When standard relations do not capture the semantics, define stable extension relation URIs. For example:

```java
import org.springframework.hateoas.LinkRelation;

final class ApiRelations {

    static final LinkRelation ORDERS = LinkRelation.of(
        "https://api.example.com/rels/orders");

    static final LinkRelation ORDERS_V1 = LinkRelation.of(
        "https://api.example.com/rels/orders-v1");

    static final LinkRelation ORDERS_V2 = LinkRelation.of(
        "https://api.example.com/rels/orders-v2");

    static final LinkRelation APPROVE_V1 = LinkRelation.of(
        "https://api.example.com/rels/approve-v1");

    static final LinkRelation APPROVE_V2 = LinkRelation.of(
        "https://api.example.com/rels/approve-v2");

    private ApiRelations() {
    }
}
```

This is appropriate when `approve-v1` and `approve-v2` genuinely represent two different capabilities. If only the route changed while both initiate the same approval workflow, a single `approve` relation with the respective target URI is sufficient.

### Shortening relation URIs with CURIEs

In HAL, you can use CURIEs to shorten extension relations:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
            "acme",
            new UriTemplate("https://api.example.com/rels/{rel}"));
    }
}
```

The relation URI `https://api.example.com/rels/approve-v2` can be serialized as `acme:approve-v2`. CURIEs only compact the representation in HAL; clients still need to recognize the full URI under the published namespace.

Do not create a new prefix for every API version if the namespace does not need to be split. You can reuse the same `acme` prefix for `orders`, `approve-v1`, and `approve-v2`.

## Exposing Multiple API Versions from One Root

If an API supports v1 and v2 concurrently, the root can advertise both entry points. When clients need to select a version explicitly, use distinct documented relations:

```java
EntityModel<ApiInfo> root = EntityModel.of(apiInfo);

root.add(linkTo(methodOn(OrderV1Controller.class).all())
    .withRel(ApiRelations.ORDERS_V1));

root.add(linkTo(methodOn(OrderV2Controller.class).all())
    .withRel(ApiRelations.ORDERS_V2));
```

If both collections differ only by route while semantics and contracts are compatible, you can advertise a single `orders` relation pointing to the default version. If both are advertised for client selection, `orders-v1` and `orders-v2` must be clearly defined to avoid ambiguity.

Do not add two links with different targets under the same `orders` relation and expect every client to know which link to pick. HAL allows a relation to have multiple links, but the API must define cardinality and disambiguation rules; without clear rules, clients cannot reliably choose a version.

## Using alternate When the Same Resource Has Different Representations

The `alternate` relation is used for an alternative resource or alternative representation of the context. If two links point to the same resource in two different media types, you can use `alternate` and `type` to announce the format:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

model.add(Link.of(
    "/api/orders/ord-1042",
    IanaLinkRelations.ALTERNATE)
    .withType("application/vnd.acme.order-v2+json"));
```

Only use `alternate` if the target truly is an alternative representation according to relation semantics. If the target is a new API version with significantly different behavior or resource models, describe it explicitly with a dedicated version/capability relation or appropriate successor link. `alternate` does not inherently mean "newer API version".

## Relation Versioning and Deprecation

When v2 replaces v1, clients need a clear transition path. A process might include:

1. Publish v2 and new relations if semantics change incompatibly.
2. Keep v1 operational during the announced transition window.
3. From the root or v1 resources, provide links to successors or migration docs where appropriate.
4. Mark old endpoints/versions as deprecated using clear headers and documentation.
5. Monitor client usage, announce end-of-support dates, and provide upgrade guides.
6. Retire v1 after the support period ends; keep old relation URIs as historical identifiers without reusing them for new semantics.

The `Deprecation` header per RFC 9745 can indicate that a resource or API element has been deprecated; the `deprecation` relation can point to explanatory documentation. The `Sunset` header per RFC 8594 can announce when a resource is expected to become unavailable. These are support-lifecycle metadata; they do not replace navigation relations or migration guides.

Example v1 response during the transition period:

```http
HTTP/1.1 200 OK
Deprecation: @1796083200
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
Link: <https://api.example.com/deprecations/orders-v1>; rel="deprecation"
Content-Type: application/hal+json
```

Dates in this example only illustrate syntax and must be replaced with real milestones. Do not send `Sunset` if no retirement date has been decided and announced.

## Documenting Relations Across Versions

Every relation should have an entry in the API's relation catalog. When an API has multiple versions, specify which relation URI applies to which contract and whether semantics changed.

Example:

| Relation URI | API version | Semantics | Status |
| --- | --- | --- | --- |
| `https://api.example.com/rels/orders` | v1, v2 | Orders collection with unchanged meaning; target URI changes per root/configuration. | Stable |
| `https://api.example.com/rels/approve-v1` | v1 | Starts the two-step approval workflow. | Deprecated |
| `https://api.example.com/rels/approve-v2` | v2 | Approves immediately under the new workflow. | Current |
| `https://api.example.com/rels/version-history` | Versioned resources | Collection of the resource's version history. | Stable |

A relation reference page should describe:

- Identifier URI and CURIE if applicable.
- Context type and target meaning.
- HTTP method, request/response media types, and related schemas.
- Appearance conditions, authorization, and errors.
- Supported API versions or profiles.
- Relationship to predecessor/successor relations and deprecation timeline.
- Compatibility and migration policy.

Relation URI documentation should be maintained long-term. You can update the documentation page to add examples or compatibility history, but never alter the semantics of an old identifier in a way that misleads existing clients.

## How Should Clients Handle Versioned Relations?

Hypermedia clients should not guess versions from paths or increment `/v1` to `/v2` themselves. Instead:

1. Start from the configured entry point.
2. Look up a relation supported by the client, such as `acme:orders` or `acme:orders-v2`.
3. Follow the `href` published by the server.
4. Send an appropriate `Accept` header if API versions are selected via media type.
5. Inspect the response `Content-Type` and profile before deserializing.
6. Ignore unknown relations if allowed by the contract; do not execute a capability merely because a relation appears.
7. Handle `Deprecation`, `Sunset`, or migration links per client policy.

Older clients should not fail simply because the server adds a new relation. Conversely, the server should not change the semantics of a published relation without providing a transition path.

## Testing Relations and Versioned Targets

Tests should decouple relation semantics from specific URI paths. If a route changes while the relation stays the same, contract tests can verify that the relation is still present and the new target points to the expected versioned endpoint.

### Testing root links for API versions

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links['acme:orders'].href")
        .value("/api/v2/orders"));
```

This test assumes the root points to v2 and the `acme` CURIE is configured. If the base URI is absolute, parse the URI and check the path instead of comparing the entire URL string.

### Testing a new relation when semantics change

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links['acme:approve-v2'].href").exists())
    .andExpect(jsonPath("$._links['acme:approve-v1']").doesNotExist());
```

This example assumes the current resource only supports the new capability. During a transition period, both relations may be advertised if the user is authorized and both operations remain available; in that case, tests must verify each relation's distinct target and semantics.

### Testing version history relations

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/policies/{id}/versions/1", policyId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links['successor-version'].href")
        .exists())
    .andExpect(jsonPath("$._links['version-history'].href")
        .exists());
```

If the current version has no successor, assert that the `successor-version` relation is absent. Do not emit a dummy successor link just to make tests always find a link.

### Testing deprecation

For v1 endpoints during the transition window, verify `Deprecation`, `Sunset`, and the `deprecation` relation against the published policy. Tests should pin the clock or timestamp to avoid failing as time passes. Never let a test assume an already-expired sunset date is still in the future.

## Common Pitfalls

| Pitfall | Consequence | How to fix |
| --- | --- | --- |
| Changing a relation just because the path moved from v1 to v2 | Clients must update even though semantics did not change. | Keep the relation and update `href`. |
| Keeping a relation when semantics change incompatibly | Clients may execute the wrong capability or misinterpret the target. | Create a new relation URI and document migration. |
| Using the target path as a relation | Clients become coupled to routes. | Use a stable relation URI and read the target from `href`. |
| Publishing two differently versioned targets under the same relation without selection rules | Clients do not know which link to choose. | Use separate versioned relations or define explicit cardinality rules. |
| Using `alternate` for every API version | Clients mistake an alternate representation for a next version. | Only use when the target is a semantically valid alternative; use successor/predecessor where appropriate. |
| Using `profile` in place of versioning without defining the profile | Clients cannot tell contract differences. | Document the profile and how clients select it. |
| Reusing an old relation URI for new semantics | Legacy clients misinterpret it. | Keep old URIs semantically immutable; create new URIs. |
| Removing old endpoints immediately when publishing v2 | Un-upgraded clients are disrupted. | Provide a deprecation/sunset window and migration path. |
| Testing only routes without testing relations | Tests miss the hypermedia contract. | Assert relations, target URIs, and media types/profiles. |

## Key Takeaways

- API version, representation version/profile, and link relation semantics are three distinct concepts.
- Keep relation URIs stable when only target URIs or routes change while semantics remain intact.
- Create a new relation when semantics change incompatibly; never reuse an old URI for a new meaning.
- Use distinct relations for concurrently published versions if clients must choose explicitly; do not expose multiple targets under the same relation without selection rules.
- `alternate` is for alternative representations/resources; `profile` points to a profile document; neither replaces an API versioning policy on its own.
- `successor-version`, `predecessor-version`, and `version-history` support navigating version histories when semantically appropriate.
- Use `IanaLinkRelations` for standard relations and `LinkRelation` for extension relations.
- CURIEs shorten extension relation URIs in HAL; they do not alter semantics.
- Use `Deprecation`, `Sunset`, and the `deprecation` relation to communicate support lifecycles where appropriate.
- Test relations, target URIs, media types/profiles, migration links, and deprecation headers.

## References

- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 5829 – Link Relation Types for Simple Version Navigation between Web Resources](https://www.rfc-editor.org/rfc/rfc5829.html)
- [RFC 6906 – The 'profile' Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906.html)
- [RFC 9745 – The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html)
- [RFC 8594 – The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html)
- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)

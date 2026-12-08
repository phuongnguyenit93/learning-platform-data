# Versioning in Path, Header, or Media Type

APIs change over time: adding fields, changing validation rules, modifying the semantics of an operation, or removing old functionality. Versioning helps the server and client agree on which contract is being used. For API Security, the choice of versioning mechanism also affects routing, authorization, request signing, caching, gateways, logging, and the ability to retire a vulnerable version.

Three common ways to represent a version are placing it in the URL path, sending it via a header, or using a media type in `Accept`/`Content-Type`. Each approach has its own operational advantages, but none of them creates a security boundary on its own. A `/v1` endpoint is not more secure than `/v2` simply because of the version number; the server must still perform authentication, authorization, and validation according to the corresponding policy.

## 1. Why Does an API Need Versioning?

A version identifies the contract that the client and server mutually understand. A change can either be backward-compatible or break existing clients.

| Change | Compatibility | Example |
|---|---|---|
| Adding an optional response field | Usually compatible if clients ignore unknown fields | Adding `displayLabel` |
| Adding a new endpoint | Usually compatible | `GET /reports/summary` |
| Adding an enum value | Can break clients using closed enums | Adding status `REVERSED` |
| Changing a field's type or meaning | Usually a breaking change | Changing `amount` from integer VND to decimal by currency |
| Changing endpoint semantics | Can break clients even when the schema is unchanged | `DELETE` previously archived, now permanently deletes |
| Tightening validation or authorization | Can cause old requests to be rejected | Requiring an additional scope or verification field |
| Removing a field or endpoint | Breaking change | Removing `legacyAccountId` |

You should not bump the major version for every minor change. You need a change classification policy, compatibility rules, and a deprecation process. In particular, a security change may need to be deployed even if it causes old clients to be rejected; you should not keep a vulnerability just to preserve compatibility.

## 2. Three Locations for Representing a Version

| Approach | Example | Server determines the version from |
|---|---|---|
| URL path | `/api/v2/orders/ORD-42` | A segment in the request target |
| Custom header | `X-API-Version: 2` | A header specified by the API contract |
| Media type | `Accept: application/vnd.example.orders.v2+json` | Content negotiation in the `Accept` or `Content-Type` header |

A version should have one authoritative source per API contract. If you simultaneously allow versions in the path, header, and media type, you must define precedence and behavior when values conflict. A simpler and safer approach is usually to choose one primary mechanism per API surface.

Versions must be parsed using an allowlist. Do not use a client-supplied version string to construct arbitrary class names, file names, directory paths, table names, or internal URLs.

## 3. Version in the URL Path

Path versioning places the version directly in the URI:

```http
GET /api/v1/orders/ORD-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

A new version has its own path:

```http
GET /api/v2/orders/ORD-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

### 3.1. Advantages

- Easily visible in logs, traces, dashboards, documentation, and browser history.
- Easy to configure routes in API gateways, reverse proxies, and ingress controllers.
- Easy to distinguish cache keys because the URIs differ.
- Clients can call the desired version directly without complex content negotiation.
- Each versioned route can be deployed or rolled back relatively independently.

### 3.2. Limitations

- The version becomes part of the resource URI; the same data has multiple URIs across contracts.
- Links, callbacks, webhook destinations, and client documentation must be updated when switching versions.
- The gateway and backend must agree on route normalization; incorrect aliases or path encoding can route requests to a different handler.
- If a policy only protects `/api/v1/**` and forgets `/api/v2/**`, authorization may be missed on the new version.

### 3.3. Security Controls

Path-based version routing must use exact route matchers. Avoid ambiguous prefix rules such as `startsWith("/api/v1")` if they could mistakenly match `/api/v10` or another route. Test trailing slashes, encoded path segments, duplicate slashes, and old API versions.

Do not treat the version in the path as proof of authorization. A valid token for the API audience still needs the appropriate scope/permission for the endpoint and version. If a new version has more sensitive actions, separate permissions and object-level authorization must be defined.

For example, `GET /api/v1/users/{id}` and `GET /api/v2/users/{id}` may return different responses, but both must check the same profile read permission and the same tenant scope. Do not allow a new version to bypass checks simply because the controller or DTO was rewritten.

## 4. Version in a Custom Header

Header versioning keeps the URI stable and sends the version separately:

```http
GET /api/orders/ORD-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
X-API-Version: 2
Accept: application/json
```

The header name is part of the contract chosen by the API provider. You can use `X-API-Version`, `Api-Version`, or another name; publish a single name and handle it consistently.

### 4.1. Advantages

- The URI describing the resource remains stable and does not contain version information.
- Multiple contracts can be deployed on the same route.
- Easy to switch clients by changing the header without changing all URLs.
- Useful when the system already has a gateway or SDK that manages common headers.

### 4.2. Limitations

- The version is less visible in URLs, access logs, or during manual inspection if logs do not record normalized headers.
- Shared caches may return a response from a different version if the cache key does not account for the header.
- Some proxies, CDNs, or client libraries may strip custom headers.
- Duplicate headers or multiple values can be interpreted differently by different layers.
- CORS must allow this header in preflight requests if browser clients send it.

### 4.3. Security Controls

The server must reject missing, malformed, or unsupported versions according to the contract. Do not silently fall back to an older version or the latest version, as that behavior can cause clients to invoke the wrong semantics and policy.

For a single-valued header, reject requests if the header appears multiple times or has an ambiguous value. The gateway and backend must use the same normalized value. Do not let the gateway inspect `X-API-Version: 1` while the backend selects a second value `2`.

If browser clients need to send a version header, the CORS policy must allow the exact required header. CORS only permits the browser to send requests or read responses by origin; requests must still be authenticated and authorized.

## 5. Version via Media Type

Media type versioning uses content negotiation to determine the representation or contract. Clients typically send the desired media type via `Accept`:

```http
GET /api/orders/ORD-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/vnd.example.orders.v2+json
```

For requests with a body, `Content-Type` describes the format of the representation being sent; for example:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/vnd.example.orders.v2+json
Accept: application/vnd.example.orders.v2+json

{"reference":"WEB-42","items":[]}
```

You can use a vendor media type such as `application/vnd.example.orders.v2+json` or a media type parameter defined by the contract, such as `application/json;version=2`. Choose one format and clearly define how to parse, match, and handle quality values (`q`).

### 5.1. Advantages

- The version is tied to the representation being requested or sent.
- The same URI can provide multiple representations.
- Content negotiation is a familiar HTTP mechanism.
- Request and response versions can be versioned independently if the contract allows and clearly defines it.

### 5.2. Limitations

- Clients and intermediaries must support `Accept`/`Content-Type` accurately.
- Cache configuration must account for `Accept` or related negotiation headers.
- API gateways, WAFs, and observability tools must understand vendor media types.
- It is easy to confuse the representation version with the business behavior version if the contract is unclear.
- `Accept` can contain multiple media types and quality values, so the server needs deterministic selection rules.

### 5.3. Security Controls

Do not select a version by extracting an arbitrary substring from `Accept`. Use a standard media type parser, strictly allowlist supported types, and reject invalid values. If the client sends multiple media types, select according to published negotiation rules; if no matching representation exists, return `406 Not Acceptable`.

For request bodies, an unsupported `Content-Type` typically returns `415 Unsupported Media Type`. Do not let the server parse the body under one schema while serializing or authorizing as a different version.

If request signing is used, headers that determine the version or representation must be covered by the signature according to the protocol. Otherwise, an intermediary could alter `Accept` or `Content-Type` and cause the server to interpret the payload under a different contract.

## 6. Comparison and Mechanism Selection

| Criterion | Path | Header | Media type |
|---|---|---|---|
| Observability | High | Medium | Medium/Low |
| Gateway configuration | Usually simple | Requires header-aware routing | Requires content negotiation support |
| Caching | URI naturally distinguishes versions | Requires `Vary`/cache key by header | Requires `Vary: Accept` or appropriate header |
| Browser/CORS | Minimal extra configuration | Must allow custom header | Usually uses standard supported headers |
| One URI for multiple contracts | No | Yes | Yes |
| Distinguishing request/response representations | Limited | By custom policy | More natural via Content-Type/Accept |
| Complexity | Low to medium | Medium | Medium to high |

Choose based on client integration patterns, gateway capabilities, caching, observability, and representation requirements. Path versioning is usually easiest to operate for public REST APIs. Header or media type versioning can fit when you want to keep URIs stable or need content negotiation. More important than where the version is placed is that every layer understands the same version and applies the same policy.

## 7. Avoiding Version Ambiguity and Downgrades

Version ambiguity occurs when a request contains multiple version signals or when processing layers disagree. For example:

```http
GET /api/v1/orders/ORD-42 HTTP/1.1
X-API-Version: 2
Accept: application/vnd.example.orders.v3+json
```

If path, header, and media type appear together but only one layer checks them, the gateway might apply policy for v1 while the backend runs v3. This ambiguous state must not be accepted.

Principles:

- Choose one authoritative version source per API surface.
- If multiple sources are supported, define precedence and reject requests when sources conflict.
- Do not silently fall back when a version is missing or unsupported.
- Do not allow clients to force a downgrade to a version with weaker policies if that version has been disabled.
- Do not allow route aliases or rewrite rules to bypass version checks.
- Record the normalized version in logs/traces to reconcile routing and policy enforcement.

An old version may still exist during a migration period, but it must enforce the current security baseline. If a version has a severe vulnerability, the organization may have to block it early and require clients to upgrade.

## 8. Version Is Not an Authorization Boundary

Do not bind permissions solely to a version number, such as “all v2 requests are admin” or “v1 is only for regular users.” The version describes the contract; identity and permissions determine what the caller is allowed to do.

For every version, verify that:

- Authentication still validates issuer, audience, expiry, and token type according to the trust policy.
- Scopes/permissions map accurately to the actions in that version.
- Object-level authorization and tenant isolation are not bypassed.
- Property filtering does not return extra sensitive fields introduced by a new DTO.
- Validation and business state transitions remain enforced.
- Rate limits, quotas, and anti-abuse policies are not unintentionally reset or relaxed.
- Audit logs record the version and policy applied.

If v2 changes how roles or scopes are represented, a clear migration mapping is required. Do not trust a self-asserted version claim sent by a client if the token or credential does not bind it. An API version also does not replace the access token's `aud`: tokens must be issued for the appropriate resource server.

## 9. Versioning and Request Signatures

APIs using HMAC, HTTP Message Signatures, or custom request signing must define how the version affects the canonical request.

With path versioning, the path is typically part of the request target and can be covered by the signature. With header versioning, the version header must be included in the signed components list if it affects how the request is interpreted. With media type versioning, `Accept` and `Content-Type` may need to be signed according to the protocol.

If the signature does not cover the information that determines the version, a request can be switched from one contract to another while the signature remains valid. Conversely, if canonicalization differs between client, gateway, and backend, valid requests may be rejected or interpreted differently.

Test that:

- The signature is verified over the exact normalized path/header/media type.
- Proxies do not alter signed components after verification.
- The gateway and backend use the same version and the same canonical request.
- There are no duplicate headers or path aliases that change the version after verification.
- Key rotation and signing algorithms are applied uniformly across all supported versions.

Do not add components to a signature on your own if a provider protocol specifies a particular canonical string. For standard protocols, follow the specification and compatible libraries strictly.

## 10. Caching, CDNs, and Content Negotiation

Caching is an easy place to mix up responses across versions. If the same URL is used for v1 and v2 via a header, a shared cache must differentiate representations by the version header. Otherwise, a client may receive another version's schema or data.

Example with a custom header:

```http
Vary: X-API-Version
```

With media type negotiation:

```http
Vary: Accept
```

If the response also depends on `Accept-Language`, encoding, or other headers, `Vary` must reflect those dimensions. Do not put an Authorization token into a cache key in a way that causes credentials to be stored; for personal or sensitive responses, use appropriate cache policies such as `private` or `no-store`.

Path versioning naturally creates distinct URIs so caches differentiate them more naturally, but you still need to control query parameters, authorization context, and headers affecting the response. Do not cache private responses in a shared cache simply because the URL contains a version.

## 11. Gateways, Routing, and Observability

An API gateway can route versions to different backends and apply rate limits, TLS policies, and certain authorization controls. However, the backend still needs to protect its functionality if it can be called directly from an internal network or another route.

For every versioning mechanism, ensure that:

- The gateway and backend parse the version using the same rules.
- Unknown versions are rejected; do not route to a default backend.
- Prefix rewriting/stripping does not alter the route after authorization.
- Client-sent version headers are preserved or normalized in a controlled manner.
- Media types are not altered by a proxy without the backend's knowledge.
- OpenAPI documents and schemas match the routed version.
- Metrics, logs, and traces record the resolved version without logging credentials.

Track request counts by version, client, endpoint, status, and validation/authentication errors. Do not use raw user IDs or tokens as metric labels. Dashboards should detect old versions still in use, post-migration error spikes, versioned routes with no traffic, or versions called with unusual permissions.

## 12. Deprecation and Sunset

Versioning is only useful if it has a clear lifecycle. When a version is about to lose support, you must announce the deprecation time, sunset time, affected clients, and upgrade path.

A deprecation plan should include:

1. Identifying affected versions and endpoints.
2. Publishing the replacement version and migration documentation.
3. Notifying owners/clients using the old version.
4. Monitoring traffic by client and endpoint to track migration progress.
5. Establishing a clear support window and sunset date.
6. Sending warnings via response headers or administrative channels if supported by the contract.
7. Blocking the old version after migration completes, or earlier if there is a severe security risk.

You can use headers such as `Deprecation`, `Sunset`, and `Link` according to the conventions or standards in use. Illustrative example:

```http
HTTP/1.1 200 OK
Deprecation: true
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
Link: <https://api.example.test/docs/migrations/v1-to-v2>; rel="deprecation"
```

Specific headers and date formats must follow the specification chosen by the system. Do not send fabricated sunset dates or change them repeatedly without notice. Clients need clear guidance on how to act before the version is turned off.

### 12.1. Do Not Prolong a Vulnerable Version Just Because Clients Remain

If an old version has an authorization flaw, weak token validation, or data exposure, evaluate emergency disabling. You can provide a migration path or temporary mitigations, but you should not leave an easily exploitable version running indefinitely just because some clients have not upgraded yet.

## 13. Configuration and Testing Examples

### 13.1. Path Version Routing in Spring

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrdersV1Controller {
    @GetMapping("/{id}")
    OrderV1Response get(@PathVariable UUID id) {
        return orderService.getV1(id);
    }
}

@RestController
@RequestMapping("/api/v2/orders")
class OrdersV2Controller {
    @GetMapping("/{id}")
    OrderV2Response get(@PathVariable UUID id) {
        return orderService.getV2(id);
    }
}
```

The two controllers illustrate two response contracts. Authorization should be placed in the shared service or method security, or explicitly declared on both the controllers and the service. Do not allow v2 to call a service method that skips object/tenant checks simply because the response model differs.

### 13.2. Version Testing Matrix

| Scenario | Outcome to Verify |
|---|---|
| Supported path version | Routes to the correct contract and policy |
| Valid header version | Selects the right contract; cache differentiates by header |
| Valid media type | Negotiation selects the right representation |
| Missing version when required | Rejected or uses the published default, no silent fallback |
| Unsupported version | Returns an appropriate error, does not route to default backend |
| Path v1 but header v2 | Rejected if the two sources conflict |
| Duplicate header | Ambiguous value rejected |
| Accept with multiple media types | Selected according to published negotiation rules |
| Unsupported Content-Type | `415 Unsupported Media Type` |
| Accept with no matching representation | `406 Not Acceptable` |
| Token missing scope on v2 | Rejected; version does not grant extra permissions |
| Same token calls another tenant's resource via v1/v2 | Object authorization still denies |
| Cache receives v1 response then v2 request | Does not return the wrong representation |
| Request signature does not cover version header | Test detects that the version can be altered |
| Gateway rewrites path | Backend and gateway agree on version/route |
| Sunsetted old version | Blocked according to plan with a guiding response |

There should be contract tests for each version, authorization regression tests, cache integration tests, and routing tests through the gateway. Testing an isolated controller alone is not enough to prove requests traverse the right route and policy in the deployed environment.

## 14. Versioning Selection and Implementation Checklist

- [ ] Identified which changes are breaking changes requiring a new version.
- [ ] Each API surface has one primary versioning mechanism: path, header, or media type.
- [ ] Versions are parsed using an allowlist and unknown versions are explicitly rejected.
- [ ] No silent fallback or version ambiguity between path/header/media type.
- [ ] Gateway, proxy, and backend use the same normalization/routing rules.
- [ ] Authentication, audience, scope, and function authorization are not relaxed in new versions.
- [ ] Object authorization, tenant isolation, and property filtering are tested across all versions.
- [ ] Request signatures cover version components that affect request interpretation.
- [ ] Cache keys/`Vary` differentiate representations by version and do not leak private responses.
- [ ] OpenAPI/schemas, SDKs, and documentation are published for the correct version.
- [ ] Deprecation, sunset, migration owners, and support timelines are published.
- [ ] Tests exist for unknown versions, downgrades, conflicting signals, caching, gateways, and access permissions.
- [ ] Capability exists to shut down severely vulnerable versions and track remaining client usage.

## 15. Design Principles

Path, header, and media type can all validly represent a version. Path is easy to observe and route; header keeps URIs stable but requires cache/CORS management; media type suits content negotiation but requires proper parser and gateway support. Choose an approach that fits your client ecosystem and operations, then publish a clear contract and transition rules.

In all cases, the version only identifies the contract being applied. It does not replace authentication, authorization, validation, tenant isolation, or output filtering. The gateway and backend must agree on the selected version; caches and signatures must bind to the exact representation; old versions need deprecation/sunset plans and the ability to be disabled when vulnerabilities arise. **A secure API version is one with a clear contract, consistent routing, and the same strict security standard enforced across every other version.**

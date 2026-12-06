# Weighing Versions in URLs, Headers, and Media Types

> **Chapter:** Contract Evolution, Versioning, and Compatibility  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning objectives

A certificate-issuing system publishes `GET /certificates/{id}`. Old mobile apps expect a boolean `issued` field; new apps want a `status` field with values `DRAFT`, `ISSUED`, `REVOKED` plus `issuedAt`. If the server drops the old field immediately, installed mobile apps can fail to read responses. Conversely, keeping every old field forever bloats contracts, complicates testing, weakens security, and increases maintenance costs.

One approach is publishing **two contract versions** during transition. But where should clients select the version?

- In the **URL**: `GET /v1/certificates/cert_8245` and `GET /v2/certificates/cert_8245`.
- In a **custom request header**: `GET /certificates/cert_8245` with `Api-Version: 2`.
- Via an **HTTP media type**: `GET /certificates/cert_8245` with `Accept: application/vnd.learning.certificate.v2+json`.

All three can be designed cleanly. The difference goes beyond syntax: it impacts **observability, caching, gateway routing, resource links, SDKs, testability, retirement policies, and the risk of clients misreading contracts**.

This lesson belongs to `INTEGRATION_API_FUNDAMENTALS`, aiming to design APIs as **communication contracts between systems**, balancing data, request–response, HTTP, errors, versioning, security, reliability, performance, and compatibility. Rather than prescribing a blanket rule like "always use /v1", it builds an **evidence-based decision framework** for each integration ecosystem.

After this lesson, you will be able to:

1. Distinguish **API contract versions**, **representation/data versions**, **resource/ETag versions**, and **SDK versions**.
2. Compare three version selectors: **URL/path**, **request header**, and **media type with Accept/Content-Type**.
3. Explain how each impacts **caching**, `Vary`, content negotiation, API gateways, logging, and OpenAPI documentation.
4. Design responses for **missing, unsupported, and conflicting versions**, applying `400`, `406`, and `415` accurately.
5. Distinguish backward-compatible changes from **breaking** changes, including semantic shifts invisible in JSON Schema alone.
6. Write a migration plan: **parallel support**, deprecation notices, consumer testing, traffic monitoring, and sunset planning.
7. Avoid confusing **schema version** with access permissions, data revisions, idempotency keys, or optimistic concurrency.
8. Design an illustrative dual-version API with tests sufficient to operate safely across the transition window.

## 1. What problem does versioning solve?

An **API contract** is the agreement consumers rely on to send requests and handle responses: URIs, methods, status codes, headers, media types, schemas, field meanings, validation, pagination, errors, authorization, limits, and retry behavior.

When a provider changes a contract in ways an active client cannot keep using, the provider must consider:
- **Compatible evolution** within the same contract;
- **Opening a new version** for clients to choose;
- **Maintaining two behaviors in parallel** during migration;
- Or a specialized **rollout agreement** when one organization controls all clients.

### 1.1. Versioning is not the fix for every change

To add an optional response field, you do not automatically need `v2`. Many consumers ignore unknown fields and keep working. Yet never assume "adding fields is always compatible": tight codegen, payload signatures, strict unknown-field parsers, or fixed schema contracts may react differently.

Conversely, changing a field's meaning **without changing its name, type, or JSON shape** can be a severe breaking change:

```json
{
  "amount": 1000,
  "currency": "VND"
}
```

If `amount` previously represented **đồng** and the server switches to **1/100 đồng** while keeping `number` and the same field name, consumers can miscalculate money even though JSON still parses.

### 1.2. Goals of versioning

A sound versioning strategy must:
1. Let clients **know unambiguously** which contract they are using.
2. Let the server **route and validate** against the exact contract.
3. Support a **predictable migration experience**.
4. Let operations **measure usage by version**.
5. Enable **controlled retirement** without accidentally cutting off critical clients.
6. Avoid ambiguously altering HTTP semantics, permissions, or consistency.

**Versioning is a contract governance mechanism**, not just characters in a URL.

## 2. Four things commonly conflated as "version"

| Concept | Example | Question it answers |
| --- | --- | --- |
| **API contract version** | `/v1/...`, `Api-Version: 2` | Which request/response rules is the client speaking? |
| **Representation/media type version** | `application/vnd.learning.certificate.v2+json` | Which representation format does the client want/supply? |
| **Resource state version** | `ETag: "cert_8245-v7"` | Has the record/representation changed since last read? |
| **SDK/client release version** | `my-sdk/4.2.0` | Which software release is the consumer running? |

### 2.1. API v2 does not mean resource state version 2

```http
GET /v2/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "certificate-state-17"

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

Here:
- `v2` is the **contract version**.
- `certificate-state-17` is the HTTP **validator/ETag of the selected representation**, not "API v17".
- Callers may use SDK 4.2.0 to invoke API v2, yet SDK version is also not API version.

ETag and `If-Match` serve **conditional requests/optimistic concurrency**, not API version selection.

### 2.2. Internal data schema versions also differ

Database migration versions, event schema revisions, snapshot versions, and deployment build IDs need not appear on public APIs. One deployment can serve v1 and v2 concurrently, and one API version can span many consecutive deployments.

**Never force clients to bump API versions on every server release** unless there is an actual incompatible contract change.

## 3. Three version selectors: quick comparison table

| Criterion | Version in URL | Version in request header | Version in media type |
| --- | --- | --- | --- |
| Example | `/v2/certificates/{id}` | `Api-Version: 2` | `Accept: application/vnd.learning.certificate.v2+json` |
| Visibility in links/URL logs | **Very clear** | Must inspect headers | Must inspect Accept/Content-Type |
| Testing via browser/links/curl | Simple | Must set header | Must set Accept header |
| Gateway/CDN routing | Usually straightforward | Needs header routing rules | Needs content negotiation awareness |
| Cache separation by version | URIs naturally yield distinct keys | Needs accurate `Vary`/cache keys | Needs `Vary: Accept`/cache keys |
| Same URI for multiple representations | Usually distinct URIs | Yes | **True to negotiation semantics** |
| Common SDK/OpenAPI tooling | Relatively easy | Shared header parameter/config | More complex with custom media types |
| Links/Bookmarks | Carries version directly | URL alone is incomplete | URL alone is incomplete |
| Separating request/response media types | Usually not addressed separately | Selects contract via header | Requires designing both `Accept` and `Content-Type` |
| Misconfiguration risk | Versions spread across URLs, links, and routes | Proxies strip header; cache misses Vary | Complex Accept parsing; cache misses Vary |
| Best suited for | Public REST APIs, diverse SDKs | Controlled client/gateway infra | Multiple representations, intentional negotiation |

No single cell dictates what every system must pick. Weigh **what real consumers actually support**, operational needs, and infrastructure capabilities.

## 4. Version in URL: the most visible and straightforward approach

Common pattern:

```http
GET /v1/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
GET /v2/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Each URL identifies **a distinct contract entry point**. Gateways can route `/v1/*` to the v1 adapter and `/v2/*` to the v2 adapter; OpenAPI can publish two clear path trees.

### 4.1. Advantages of URL versioning

- Humans inspecting a URL immediately see the intended contract.
- HTTP logs, gateway metrics, WAF rules, routing, and API docs group easily.
- Links, bookmarks, and copied curl commands preserve the version choice.
- Distinct URIs naturally produce **distinct cache keys** under standard HTTP caching.
- SDKs can configure one base path, e.g., `/v2`.
- You can roll out or roll back v2 by route without inspecting headers before routing.

### 4.2. Costs and limitations

- Path changes affect **all links, client configs, callbacks, and pagination URLs**.
- When one logical resource has two URIs, keep **business IDs and identities** consistent across versions.
- Easy to duplicate docs, gateway rules, and route handlers without a shared adapter layer.
- Putting versions in every path can leave legacy URIs lingering in consumer codebases for a long time.
- Distinct URIs do not automatically share **cache invalidation, ETags, or Locations**.

**Never create two separate business records** just because `/v1/certificates/cert_8245` and `/v2/certificates/cert_8245` are two URLs. They can be two contract representations of **the same logical resource**.

### 4.3. URL versioning does not have to be a path segment everywhere

Alternatives include hostnames or query parameters, e.g., `api-v2.example.test` or `?apiVersion=2`, though this lesson focuses on **URL path, header, and media type**. Hostnames/queries have distinct DNS, routing, caching, and doc trade-offs and are not automatically equivalent to path segments.

### 4.4. URLs are part of link contracts

If a v2 response includes:

```json
{
  "id": "cert_8245",
  "links": {
    "self": "/v2/certificates/cert_8245",
    "download": "/v2/certificates/cert_8245/download"
  }
}
```

the server must emit version-consistent links or publish explicit **cross-version linking rules**. Never accidentally return `/v1/...` from v2 if v1 lacks the same schema/permissions.

## 5. Version via request header: keeping URIs stable

Another option lets clients pass a version in an **API-defined header**:

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Api-Version: 2
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Api-Version: 2
Vary: Api-Version

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

`Api-Version` is a **custom example header**, **not a standard HTTP header automatically understood by every system**. Some products use `X-API-Version`; for new designs, avoid defaulting to `X-` prefixes given historical guidance discouraging `X-` field names in new protocols.

### 5.1. Advantages

- Resource URIs can remain unchanged across contract versions.
- Clients can set the version once in a shared HTTP interceptor/middleware.
- Versioning stays outside resource hierarchies, suiting APIs wanting stable URIs.
- When provider and consumers share gateway/SDK control, headers can be governed centrally.

### 5.2. Risks

- Copying a URL alone does not tell the recipient which version header to send.
- Gateways, CDNs, reverse proxies, and HTTP clients must **forward/allowlist the header** accurately.
- If responses differ by header, shared caches must vary via **`Vary: Api-Version` or an equivalent cache-key policy**.
- Telemetry looking only at paths can mix v1/v2 traffic.
- When the header is absent, the server needs a **stable default policy** or explicit error; never silently upgrade versions.
- Clients may send duplicate or malformed values; consistent parsing and policy are required.

### 5.3. Version headers are not authorization headers

`Api-Version: 2` **does not prove the caller is allowed to use the API**. The server must still validate access tokens/sessions, check scopes/tenants/resources, run v2 contract validation, and enforce rate limits per policy.

### 5.4. Headers dropped along proxy hops

A common incident:
1. Client sends `Api-Version: 2`.
2. Gateway fails to forward the header to the service.
3. Service falls back to v1.
4. Client parses the body under v2 schema and crashes—or worse, misinterprets semantics.

Test **end-to-end across every hop**, not just router unit tests. If missing headers violate policy, reject instead of silently returning the wrong version.

## 6. Version via media type: representation negotiation

HTTP provides **content negotiation**. Clients describe acceptable representations via `Accept`; servers announce the returned representation via `Content-Type`.

An API can define:

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/vnd.learning.certificate.v2+json
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learning.certificate.v2+json
Vary: Accept

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

`application/vnd.learning.certificate.v2+json` is an **illustrative API-defined media type**; the string `vnd` does not auto-register it or make third-party libraries understand it. The `+json` structured syntax suffix signals JSON syntax when applied properly; it **does not** define field business meanings.

### 6.1. Advantages

- One URI can serve multiple **representations** of the same logical resource.
- Aligns with HTTP content negotiation rather than placing versions in an ad-hoc header without format semantics.
- Helpful when simultaneously offering multiple representations such as summary, full, or distinct schema generations.
- Fits ecosystems already utilizing `Accept`/`Content-Type` dispatch and media-type-aware tooling.

### 6.2. Disadvantages

- SDK, browser, CLI, and API gateway configuration is more complex than URL versioning.
- URI-only logs do not show which version clients received.
- Shared caches must incorporate `Accept` or an accurate variant-selection mechanism.
- Must handle multiple media ranges, wildcards, and quality (`q`) values.
- Some clients/libraries default to `Accept: application/json`, requiring explicit configuration.
- Docs/migration guides must explain how to send matching request body versions.

**Media type versioning is an intentional architectural choice**, never adopted merely because it sounds "more RESTful".

## 7. A media type can carry version via parameters

Besides putting the version in the subtype, another option uses a **media type parameter**:

```http
GET /certificates/cert_8245 HTTP/1.1
Accept: application/vnd.learning.certificate+json; version=2
```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learning.certificate+json; version=2
Vary: Accept
```

Two illustrative styles:
- **Versioned subtype**: `application/vnd.learning.certificate.v2+json`.
- **Version parameter**: `application/vnd.learning.certificate+json; version=2`.

Both require **consistent parsing/matching definition and testing**. Never assume third-party HTTP libraries treat `version` as requesting "v2" if they only check `application/json` prefixes.

### 7.1. Do not overuse media type versions for every change

If `GET /health` returns a simple stable JSON object or an empty body, media type versioning adds needless complexity. Consider **versioning scope**: one representation, a resource group, or the whole API.

### 7.2. Watch out for Accept wildcards

Clients may send:

```http
Accept: application/json, application/vnd.learning.certificate.v2+json;q=0.9
```

or `Accept: */*`. HTTP rules for media ranges, specificity, and quality values have subtleties; APIs must use a reliable parser and define **defaults, precedence, and outcomes when multiple variants match**. Never conclude "seeing `v2` in the header string means the client picked v2".

## 8. `Accept` differs from `Content-Type`: separate the two directions

A common design mistake is confusing `Accept` and `Content-Type`.

- **Request `Content-Type`:** representation of the **body sent by the client** (if present).
- **Request `Accept`:** representation **the client wants back from the server**.
- **Response `Content-Type`:** representation **the server actually returned**.

### 8.1. GET with only `Accept` still makes complete sense

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/vnd.learning.certificate.v2+json
```

Ordinary GETs have no request body, so `Content-Type` is unnecessary to "select v2"; `Accept` handles response negotiation.

### 8.2. POST may need versions for both body and response

```http
POST /certificates HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/vnd.learning.certificate-create.v2+json
Accept: application/vnd.learning.certificate.v2+json
Idempotency-Key: issue-cmp-8245

{
  "completionAttemptId": "cmp_8245",
  "template": {"id": "tmpl_default"}
}
```

In this example:
- `Content-Type` tells the server to **parse input per create-request v2**.
- `Accept` requests the v2 certificate representation in the response.
- They may be **two separate media types**, since inputs and outputs do not always share one schema.
- `Idempotency-Key` still identifies a business intent, **not a version selector**.

The provider may mandate matching request/response versions by policy, or support certain cross-combinations. Either way, document valid combinations and reject unsupported ones clearly.

### 8.3. `204`/`304` responses carry no body

When returning `204 No Content` or `304 Not Modified`, there is no normal representation body for clients to parse. Yet contract version selection still governs **operation semantics, validators, links, and cache metadata**. Never let bodyless responses turn multiple versions into silently divergent endpoints without documentation.

## 9. Version selection errors: `400`, `406`, and `415` have distinct roles

Not every version error should return `400`. Distinguish **which part is unsupported**.

| Situation | Status to consider | Reason |
| --- | --- | --- |
| Required `Api-Version` header missing | `400 Bad Request` | API input/syntax policy. |
| Malformed `Api-Version: banana` header | `400 Bad Request` | Invalid selector value. |
| Unsupported `Api-Version: 9` header | `400` or custom-defined 4xx | Custom header; no mandatory HTTP status reserved for this value. |
| `Accept` requests only media types server cannot provide | `406 Not Acceptable` | No representation satisfies negotiation. |
| Request body `Content-Type` unsupported for processing | `415 Unsupported Media Type` | Sent body format is unsupported. |
| URL `/v9/...` has no route | `404 Not Found` or published version-routing error | Depends on how provider signals non-existent endpoint/version. |
| URL `/v1/...` with `Api-Version: 2` violates policy | `400` or suitable conflict error | Contradictory selection; reject instead of guessing. |
| Invalid token or missing permission | `401`/`403` per auth contract | Never confuse version parsing with authorization. |

**Do not automatically return `406` for every header version error:** `406` has semantics tied to proactive response content negotiation; custom `Api-Version` headers need their own documented status policy.

### 9.1. Example unsupported `Accept` response

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/vnd.learning.certificate.v9+json
```

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_version_8245

{
  "type": "https://api.example.test/problems/representation-not-supported",
  "title": "Requested representation is not supported",
  "status": 406,
  "code": "UNSUPPORTED_RESPONSE_MEDIA_TYPE",
  "requestId": "req_version_8245"
}
```

`406` fits when the server is **unwilling** to supply any representation outside the media types accepted by the client. The `application/problem+json` error payload must follow the error contract; clients must not mistake it for the negotiated certificate representation.

### 9.2. Example unsupported input version

```http
POST /certificates HTTP/1.1
Content-Type: application/vnd.learning.certificate-create.v9+json
Accept: application/vnd.learning.certificate.v2+json

{"completionAttemptId":"cmp_8245"}
```

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-input-media-type",
  "title": "Request representation is not supported",
  "status": 415,
  "code": "UNSUPPORTED_REQUEST_MEDIA_TYPE"
}
```

Here, the server does not support **reading the request body** under input media type v9. Returning `406` here merely because of "v9" confuses request vs response direction.

### 9.3. Never silently fall back from v9 to v1

If a client explicitly asks for v9 and the server returns v1 JSON with `200`, the client may misparse or execute wrong business logic. **Explicit unsupported versions must be reported clearly.** Default fallbacks, if any, apply only in agreed scenarios backed by compatibility tests.

## 10. When clients omit a version, define a stable policy

An API allowing `GET /certificates/{id}` without a selector must decide:
- Return a **fixed default version**?
- Infer from credentials, app registration, or endpoint?
- Return an error requiring explicit selection?
- Negotiate via `Accept` with a published fallback?

No single choice fits all systems, yet consistency is mandatory.

### 10.1. Danger of a moving "latest" default

Today, headerless `GET /certificates/cert_8245` returns v1; after a deploy, the server defaults to v2. An old un-updated app suffers a breaking change **even though its requests did not change**.

Safer options:
- Keep the published default throughout its support window;
- Require explicit versions for consumers needing stable contracts;
- Or apply migration/default-shift policies with advance notice and compatibility testing.

### 10.2. Define duplicate/invalid header handling clearly

```http
Api-Version: 1
Api-Version: 2
```

or a comma-separated `Api-Version: 1, 2` cannot be resolved arbitrarily by "picking the first item". Custom headers need a clear grammar (single value vs list), duplicate handling, and safe error reporting. Gateways, frameworks, and backends must **parse identically** to prevent request smuggling/mismatches in permission checks or schema validation.

## 11. Caching: the biggest pitfall when versions are not in the URL

With URL versioning:

```text
GET /v1/certificates/cert_8245
GET /v2/certificates/cert_8245
```

Two distinct URIs normally create **distinct cache keys** under the HTTP cache model; clients rarely risk getting v1 served to v2 merely due to shared URIs. Still, `Vary` is needed if responses depend on other request headers, and caches must be configured accurately.

With headers/media types, one URI can return **two different bodies**. Caches must know which inputs select variants.

### 11.1. Header versioning needs matching `Vary`

```http
HTTP/1.1 200 OK
Content-Type: application/json
Api-Version: 2
Vary: Api-Version
Cache-Control: public, max-age=60

{"id":"cert_8245","status":"ISSUED"}
```

**This illustrates `Vary`, not a recommendation to publicly cache personal certificates.** For access-controlled resources, apply `private`/`no-store` or properly scoped caching.

### 11.2. Media types need `Vary: Accept`

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learning.public-course.v2+json
Vary: Accept
Cache-Control: public, max-age=60

{"courseId":"course_101","title":"API Fundamentals"}
```

When responses vary by `Accept`, `Vary: Accept` tells caches variants depend on `Accept`. If responses also vary by language, encoding, tenant, or other headers, cache keys and policies must include them too; never "forget" important dimensions just because `Accept` is listed.

### 11.3. Shared caches and authenticated data

Never set `Cache-Control: public` on personal data just to make examples appear faster in real environments. For requests carrying Authorization/sessions/tenant scopes:
- Use `private` or `no-store` per data sensitivity;
- Never let shared caches serve User A's response to User B;
- For server-side caches, keys/partitions must use verified identity and permissions;
- Verify invalidation, permission revocation, ETags, and read-after-write consistency.

**v1 and v2 may share one logical resource while needing separate cached representations**, even when ETags look syntactically similar.

### 11.4. CDNs may not honor `Vary` the way you expect

Some CDNs use custom cache-key configs or strip/normalize headers. Never rely on seeing `Vary` in a unit test to claim safety. Test **real requests through the CDN/gateway**, covering cache hits, proxy stripping, header normalization, auth, and invalidation.

## 12. Response ETags follow representations, not "API v2 globally"

An ETag validates a **selected representation** of a resource per HTTP semantics. If v1 and v2 return two different JSON payloads, never reuse one strong ETag improperly across both selected representations.

Example:

```http
GET /v1/certificates/cert_8245 HTTP/1.1
```

```http
HTTP/1.1 200 OK
ETag: "cert_8245-v1-repr-7"
Content-Type: application/json

{"certificateId":"cert_8245","issued":true}
```

and:

```http
GET /v2/certificates/cert_8245 HTTP/1.1
```

```http
HTTP/1.1 200 OK
ETag: "cert_8245-v2-repr-7"
Content-Type: application/json

{"id":"cert_8245","status":"ISSUED","issuedAt":"2026-11-27T08:00:00Z"}
```

**These ETag strings are illustrative; no standard forces ETag names to contain v1/v2.** What matters is generating and comparing validators accurately per representation and HTTP preconditions.

### 12.1. `If-Match` does not select API v1/v2

A client sends `If-Match: "cert_8245-v2-repr-7"` to request a conditional update, not to say "give me contract v2". If a request hits a v1 URL carrying a v2 ETag, the server must evaluate preconditions per representation/resource semantics under the contract, never inferring a version selector from ETag.

### 12.2. Schema migration need not bump resource state versions

Converting serialization from v1 to v2 without altering the underlying certificate is a **representation/API contract change**, not necessarily a new business mutation. Conversely, updating a certificate's `status` changes resource state even while the API stays on v1.

## 13. Gateway routing and adapters: avoid duplicating business logic

An architecture supporting two contracts:

```mermaid
flowchart LR
    C1[Client v1] --> G[API Gateway / Version Router]
    C2[Client v2] --> G
    G --> A1[Contract Adapter v1]
    G --> A2[Contract Adapter v2]
    A1 --> S[Shared Business Service]
    A2 --> S
    S --> DB[(Authoritative Data)]
    S --> EVT[Events / Outbox]
```

**Contract adapters** handle:
- Parsing and validating requests per version;
- Mapping inputs into the controlled domain model;
- Mapping responses/errors/statuses per contract;
- Preserving authorization, idempotency, and concurrency;
- Keeping v1 and v2 business behavior identical aside from published differences.

### 13.1. URL routing

Gateways route `/v1/*` and `/v2/*` fairly easily. Still, enforce strict route matching so `/v10` does not accidentally match `/v1` due to boundary-less prefixes.

### 13.2. Header routing

The gateway must:
- Read custom headers accurately;
- Apply the exact same grammar/normalization as the backend;
- Preserve headers when forwarding to services;
- Define duplicate/missing/unsupported behavior;
- Log the **resolved** version, not just untrusted raw values.

### 13.3. Media type routing

Gateways can route by `Accept`, provided the parser understands media types, parameters, q-values, and wildcards; if response versions depend on request bodies, routing must inspect `Content-Type` too.

Never use naive substring checks:

```ts
// DO NOT use as production version selection logic.
if (acceptHeader.includes("v2")) {
  return useV2();
}
```

A token inside an unrelated parameter or a media range with `q=0` can cause substring logic to choose wrongly.

### 13.4. Never let versioning bypass security controls

Dangerous mistakes:
- Gateway applies rate limits only to `/v2/*`, forgetting v1.
- v1/v2 routers use different parsers, interpreting a header differently.
- v1 keeps an export endpoint lacking new tenant checks.
- v2 enforces tighter scopes while v1 leaves a shortcut performing the same action.
- An older version leaks newly added fields because its adapter serializes internal models directly.

**Every active version must meet current baseline security standards**, even if its schema is old.

## 14. Logging, metrics, and consumer support

URL versioning makes path-based metrics easy to read; header/media-type versioning requires **normalizing the negotiated version** for measurement.

An illustrative technical audit log:

```json
{
  "timestamp": "2026-11-27T08:30:00Z",
  "requestId": "req_8245",
  "routeTemplate": "GET /certificates/{id}",
  "selectedApiVersion": "2",
  "versionSelectionMethod": "MEDIA_TYPE",
  "responseStatus": 200,
  "clientClass": "mobile",
  "result": "SUCCESS"
}
```

Never put `certificateId`, access tokens, raw PII JSON, or sensitive headers into metric labels. In logs, retain only authorized data with proper retention limits.

### 14.1. What to observe when upgrading versions

- RPS by version and client class;
- Parse/validation error rates per version;
- Rates of `406`, `415`, or `400 UNSUPPORTED_VERSION`;
- Share of SDKs/clients still calling the old version;
- p95/p99 latency, goodput, and cost per version;
- Requests relying on implicit defaults vs explicit versions;
- Cache hit/miss ratios per variant;
- Count of clients tested/passing compatibility suites.

### 14.2. Zero v1 requests does not prove zero remaining consumers

There may still be:
- Batch jobs running only at month-end;
- Offline clients that have not reconnected yet;
- Standby backup/DR systems not yet activated;
- Installed SDKs used only on rare occasions;
- Integrated partners temporarily paused.

Sunset decisions must combine telemetry **across sufficiently long business cycles**, integration owner records, notice schedules, and approved exceptions.

## 15. SDKs, API docs, and integrator experience

### 15.1. URL version: SDK uses base URL

```ts
// Illustrative client application config.
const apiV2Base = "https://api.example.test/v2";

async function getCertificate(id: string, token: string) {
  const response = await fetch(
    apiV2Base + "/certificates/" + encodeURIComponent(id),
    { headers: { Authorization: "Bearer " + token } }
  );
  if (!response.ok) throw new Error("API_REQUEST_FAILED");
  return response.json();
}
```

Pros: explicit version and easy-to-copy URLs. Trade-offs: SDKs must construct links/Location/pagination URLs cleanly and handle base URL changes during migration.

### 15.2. Header version: SDK uses interceptor

```ts
const apiBase = "https://api.example.test";

async function getCertificateWithHeader(id: string, token: string) {
  const response = await fetch(
    apiBase + "/certificates/" + encodeURIComponent(id),
    {
      headers: {
        Authorization: "Bearer " + token,
        "Api-Version": "2",
        Accept: "application/json"
      }
    }
  );
  if (!response.ok) throw new Error("API_REQUEST_FAILED");
  return response.json();
}
```

Pros: centralized configuration. Trade-offs: if any call bypasses the interceptor, the client may get a different default version. SDKs need integration tests for every call, including error paths and file downloads.

### 15.3. Media type: SDK must send explicit Accept

```ts
async function getCertificateWithMediaType(id: string, token: string) {
  const response = await fetch(
    apiBase + "/certificates/" + encodeURIComponent(id),
    {
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/vnd.learning.certificate.v2+json"
      }
    }
  );
  if (!response.ok) throw new Error("API_REQUEST_FAILED");
  return response.json();
}
```

Pros: aligns cleanly with response negotiation. Trade-offs: tooling must manage per-resource media types and request `Content-Type` when sending bodies. Never slap one certificate v2 Accept header onto all endpoints if orders, exports, or operation statuses define distinct media types.

## 16. How does OpenAPI describe the three strategies?

OpenAPI documents contracts, yet **does not automatically enforce compatibility** or routing. Each strategy has a fitting representation.

### 16.1. Version in URL: two explicit paths

```yaml
openapi: 3.1.0
info:
  title: Certificate API
  version: 2.0.0
paths:
  /v1/certificates/{certificateId}:
    get:
      summary: Read certificate under contract v1
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: V1 representation
          content:
            application/json:
              schema:
                type: object
                required: [certificateId, issued]
                properties:
                  certificateId:
                    type: string
                  issued:
                    type: boolean
  /v2/certificates/{certificateId}:
    get:
      summary: Read certificate under contract v2
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: V2 representation
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [DRAFT, ISSUED, REVOKED]
                  issuedAt:
                    type: [string, "null"]
                    format: date-time
```

Abbreviated example: omits 401/403/404, security schemes, and full constraints. `info.version: 2.0.0` is the **OpenAPI document version**; it does not auto-select `/v2` paths or configure routing. One document can hold both v1/v2, or each version can publish its own OpenAPI spec.

### 16.2. Header version: selector parameter and varying schemas

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Header Version
  version: 1.0.0
paths:
  /certificates/{certificateId}:
    get:
      summary: Read certificate by header version
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
        - name: Api-Version
          in: header
          required: true
          schema:
            type: string
            enum: ["1", "2"]
          description: Select API contract version.
      responses:
        "200":
          description: Representation matching Api-Version
          headers:
            Vary:
              schema:
                type: string
              description: Must include Api-Version when response depends on header.
          content:
            application/json:
              schema:
                oneOf:
                  - $ref: "#/components/schemas/CertificateV1"
                  - $ref: "#/components/schemas/CertificateV2"
components:
  schemas:
    CertificateV1:
      type: object
      required: [certificateId, issued]
      properties:
        certificateId: {type: string}
        issued: {type: boolean}
    CertificateV2:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status: {type: string}
```

**Limitation:** `oneOf` lists both valid shapes yet **does not bind** them to specific `Api-Version` values across tooling. You may need per-version docs, vendor extensions, or SDK generators supporting explicit mapping. Never assume codegen automatically picks the right response model from a header enum.

### 16.3. Media type: response content per representation

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Media Type
  version: 1.0.0
paths:
  /certificates/{certificateId}:
    get:
      summary: Return representation selected via Accept
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Select representation via Accept
          content:
            application/vnd.learning.certificate.v1+json:
              schema:
                $ref: "#/components/schemas/CertificateV1"
            application/vnd.learning.certificate.v2+json:
              schema:
                $ref: "#/components/schemas/CertificateV2"
        "406":
          description: No matching representation available
components:
  schemas:
    CertificateV1:
      type: object
      required: [certificateId, issued]
      properties:
        certificateId: {type: string}
        issued: {type: boolean}
    CertificateV2:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status: {type: string}
```

In OpenAPI, `Accept` is normally expressed via **response media types**, rather than declaring a header parameter named `Accept` and expecting tools to treat it as a selector: OpenAPI applies special rules to certain standard HTTP headers like Accept/Content-Type in parameter definitions.

## 17. What counts as a breaking change?

Breaking changes are not limited to field renames. Evaluate from the **active consumer's perspective**.

| Change | Compatibility outlook | What to verify |
| --- | --- | --- |
| Add **optional response field** | Usually safe for clients ignoring unknown fields. | Strict parsers/schemas, payload signing. |
| Add **response enum value** | Breaking if clients switch exhaustively on enums. | Is there an unknown/fallback branch? |
| Rename/remove required response field | Usually breaking. | Generated SDKs and UI mappings. |
| Change type number → string | Usually breaking. | Parsers/validation/currency/precision. |
| Change measurement unit or timezone | **Can break severely even with identical JSON shape.** | Semantics and existing data. |
| Turn optional request field into required | Breaking. | Existing requests will be rejected. |
| Tighten validation rules | Can be breaking. | Are previously valid payloads rejected? |
| Change default pagination/sort/filter | Can be breaking. | Consumers relying on default results. |
| Change 201 to 202 for same command | Usually breaking. | Do consumers know how to poll? |
| Change status code/error shape | Can be breaking. | Retry logic, SDKs, support. |
| Tighten permissions/revoke unsafe access | Can break old clients yet necessary for security. | Security/migration policy. |
| Add new endpoint | Usually non-breaking. | Does not affect old routes. |
| Reduce rate limit/max page size | Can be operationally breaking. | SDK pagination, quotas, retries. |
| Retire old version | Breaking for remaining callers. | Migration telemetry and sunset. |

### 17.1. Compatibility depends on both what the provider accepts and what the client reads

- **Request-side compatibility:** are requests old clients used to send still accepted with old meaning?
- **Response-side compatibility:** do old clients still understand returned responses?
- **Behavioral compatibility:** do statuses, side effects, pagination, timeouts, retries, and consistency still match expectations?
- **Security compatibility:** is required protection maintained or strengthened without opening holes via legacy adapters?

Diffing two JSON Schemas alone is insufficient. An API can keep identical shape yet change "completed" to "queued", causing business bugs.

## 18. Major/minor versions: useful conventions, not magic

Teams often use `v1`, `v2` for **major contracts**, keeping compatible changes inside the same major version. Some APIs use dates like `2026-11-27`, others semantic version strings.

Decisions needed:
- Is versioning scoped to **the whole API, resource groups, individual operations, or media types**?
- Which changes trigger a version bump?
- How long are older versions supported?
- Can clients pin exact versions or only major versions?
- Is version ever inferred from app registrations/SDKs?
- Do new versions support old data or old operation IDs?

**No HTTP standard forces APIs to follow SemVer.** `/v2` is a provider convention, not an automatic guarantee of strict SemVer compliance. Never promise "changes in v1 never break" without a real compatibility policy and tests.

### 18.1. Schema version is not a feature flag

A feature flag can toggle per tenant/user within the same version. If it alters shapes/semantics unpredictably, consumers break even without a version change. Publish capability/feature negotiation or version breaking changes rather than letting feature flags become an unbounded hidden versioning system.

### 18.2. Resource state versions and API versions stay independent on rollback

Rolling back v2 code to an earlier deployment **must not lose new business data** or leave v1 unable to process newly created resources. Storage/data migrations need their own forward/backward compatibility plan.

## 19. Choosing where to put the version based on real context

Instead of debating style, score against concrete requirements:

| System condition | URL often helps | Header often helps | Media type often helps |
| --- | --- | --- | --- |
| Public API serving diverse SDKs/partners | Yes | When SDKs support it | If partners know negotiation |
| URLs frequently copied/shared and manually tested | **Very clear** | Easy to omit selector | Easy to omit Accept |
| Gateway routes primarily by path | **Simple** | Needs extra config | Needs negotiation parser |
| CDN and shared caches key on HTTP URLs | **Simpler** | Needs `Vary`/custom keys | Needs `Vary: Accept` |
| Same URI must serve multiple representations | Not a priority | Possible | **Fits model** |
| All clients owned by one team | Possible | Often simple | Possible if tooling fits |
| Many distinct input/output media types | Possible with extra layer | Possible with extra layer | **Explicit representation** |
| Existing API already uses path versioning widely | **Staying consistent is usually better** | Changing selector is costly | Changing selector is costly |

### 19.1. Example reasoned decision

For an educational public API with external consumers, multi-language SDKs, standard gateways/CDNs, and approachable OpenAPI docs, **major URL versioning** is often easiest to operate.

For an internal system with shared HTTP client wrappers needing stable URIs, **header versioning** can fit, provided proxies/caches/telemetry handle it accurately.

For APIs serving distinct representations via deliberate content negotiation where integrators know `Accept`/`Content-Type`, **media type versioning** can be more cohesive.

These are **selection tendencies**, not mandatory standards; tie decisions to concrete requirements.

## 20. Can mechanisms be combined?

Yes, while avoiding **competing selectors**.

For example, you can use:
- URL for **major API contract**: `/v2/certificates/{id}`;
- `Accept: application/pdf` or `application/json` to pick **format representation**;
- `If-Match`/ETag for **concurrency**;
- `Idempotency-Key` for **retry safety**.

This combination is clear because each element owns **one distinct responsibility**.

Conversely, if an API simultaneously accepts:
- `/v1/` in the URL;
- `Api-Version: 2`;
- `Accept: ...v3+json`;

without defined precedence, one request has three conflicting interpretations. **Better to pick one source of truth for contract version**, or reject conflicting requests with explicit errors.

### 20.1. Format is not API major version

`GET /v2/certificates/{id}` can return JSON metadata or a PDF when endpoints/headers are designed for it. `application/pdf` is a content format, not implicitly "API v3".

### 20.2. Bounded contexts can version independently

A large platform has certificate, billing, and course APIs. Not every team must bump versions simultaneously if contract governance allows per-service/domain versioning. Still, help SDKs navigate the endpoint/version matrix to avoid confusing cross-service integrations.

## 21. Backward compatibility when two versions share the same data

Suppose v1 and v2 represent certificates differently:

**V1**

```json
{
  "certificateId": "cert_8245",
  "issued": true,
  "issuedTime": "27/11/2026 15:00"
}
```

**V2**

```json
{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

V2 uses explicit UTC/offset timestamps, while v1 preserves the legacy contract format. The domain service should own an authoritative model, with **adapters projecting the right representation** per version.

### 21.1. Do not force data into adapters by guessing

If v1 `issued: false` cannot distinguish `DRAFT` from `REVOKED`, mapping v2 to v1 can **lose information**. Decide whether v1 will:
- Return the published semantics (false for all unissued/invalidated states) if business-accurate;
- Add a compatible extension if verified safe;
- Or, for unrepresentable states, apply explicit error/constraint rules and a migration plan.

Never silently twist v1 semantics just to "cram" new states into a boolean.

### 21.2. Input changes are even harder than output changes

If v1 POST accepts `learnerId` and v2 accepts `completionAttemptId`, adapters must handle validation and authorization, not just field renaming. Conversion may need a lookup between learner and attempt; without a one-to-one mapping, safe translation is impossible. Design a migration or maintain two compatible workflows.

### 21.3. Cross-version idempotency

If the same **certificate-issuance intent** is invoked across v1 and v2, define deduplication scope:
- Do versions share an idempotency namespace?
- Is business intent normalized for comparison?
- When the same key carries payloads in different versions, what counts as equivalent?
- Are created operation/resource IDs shared across versions?

Never let two different URLs create **two side effects** for one intent due to missing dedup/reconciliation rules.

## 22. What stages should a v1 → v2 migration plan have?

A typical contract upgrade cycle:

```mermaid
flowchart LR
    D[Design v2 + compatibility analysis] --> T[Consumer/SDK testing]
    T --> L[Launch v2 in parallel]
    L --> M[Measure usage and errors by version]
    M --> N[Announce v1 deprecation]
    N --> R[Migration support + deadline]
    R --> S[Controlled v1 sunset]
    S --> V[Verify clients and data]
```

### 22.1. Stage 1 — Establish why v2 is necessary

Create a **change inventory**:
- Changed endpoints/fields/statuses/errors/validations;
- New security constraints;
- Specific impacted consumers;
- Whether changes can stay compatible inside v1;
- How long the v1 contract must remain supported.

Never create v2 solely for code refactors or DB migrations if the public contract stays identical.

### 22.2. Stage 2 — Prepare v2 and documentation

- OpenAPI/SDK examples for both versions;
- Compatibility tests against old responses;
- Mappings v1↔business model↔v2;
- Error taxonomy/migration guide;
- Gateway/cache/content negotiation tests;
- Timeout/retry/idempotency and authorization verification.

### 22.3. Stage 3 — Parallel support

Deploy v2 without immediately shutting down v1; tag client/version in metrics. Roll out to test clients first, tracking p95/p99, parse errors, rate limits, and data correctness.

### 22.4. Stage 4 — Announce and assist clients

Provide:
- Specific per-endpoint changes;
- Guides for upgrading SDKs, Accept/headers/paths;
- Data migration and reconciliation instructions;
- Support end dates;
- Support channels when clients hit blockers;
- Evidence/criteria used to announce deprecation and sunset.

### 22.5. Stage 5 — End support

Never shut off v1 simply because zero requests appeared for a few days. Verify client lifecycles, periodic batches, offline clients, and legal/business obligations. On sunset:
- Ensure docs/SDKs no longer promote v1 as supported;
- Maintain notices and status codes per deprecation policy;
- Monitor errors post-cutover;
- Have rollback/contingency ready where viable.

## 23. Deprecation and Sunset: notices are part of the contract

Providers can publish docs/changelogs and use standard HTTP lifecycle headers.

Illustrative response from a maintained v1 during the notice window:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1780000000
Sunset: Sun, 31 Dec 2028 23:59:59 GMT
Link: <https://docs.example.test/api/version-migration>; rel="deprecation"

{"certificateId":"cert_8245","issued":true}
```

Timestamps and URIs **are illustrative only**. `Deprecation` and `Sunset` carry specific semantics/formats; follow current standards and API serving rules rather than stuffing arbitrary strings in headers. `Deprecation` does not mean the API stops immediately; `Sunset` indicates when availability is expected to end per published policy.

### 23.1. Old versions still need security maintenance

Never leave v1 running with severe security flaws because "partners haven't migrated yet". Emergency patches, scope limits, or accelerated cutovers may be required, paired with communication and risk mitigation. **Backward compatibility does not mean preserving insecure behavior.**

### 23.2. Tie sunset dates to real support visibility

Setting a deadline without knowing which clients remain causes major outages on sunset. Build an ownership registry, check key integrated customers, and track infrequent batch cycles. Never rely on "v1 RPS is zero today" as sole proof.

## 24. Canary rollouts and cross-version contract testing

A safe rollout can:
1. Run provider contract tests for both v1 and v2.
2. Run consumer-driven tests with key consumers where possible.
3. Canary a slice of **v2** traffic via opt-in client cohorts.
4. Compare responses/errors/latencies, field semantics, permissions, and idempotency.
5. Ramp up v2 traffic while keeping v1 throughout the published window.
6. Monitor errors by selected version, not just code deployment.

### 24.1. Never "shadow" writes with side effects

You can shadow/mirror selected GETs to v2 to compare responses without returning them to clients, **if** side-effect-free and data-protected. **Never replay payment/certificate-issuance POSTs to v2 just to compare outputs**: that creates duplicate transactions.

To compare write behavior, use test environments/data or formalized dry-run models with business safeguards.

### 24.2. Distinguish provider tests from consumer tests

- **Provider contract tests**: v1/v2 endpoints, statuses, schemas, security, routing, Vary/caching.
- **Consumer tests**: SDK parsing/serialization per selector and fallback behavior; new errors, unknown enums.
- **End-to-end**: real gateway/CDN, tenants, tokens, idempotency, read-after-write.
- **Operational tests**: version metrics, deprecation headers, sunset policy, rollback.

Passing OpenAPI schemas alone **does not verify** end-to-end migration.

## 25. Case study: certificate-issuing API upgrading v1 to v2

**Context:** A learning platform uses a certificate API. V1 returns `issued: boolean` and local time strings. V2 needs a three-state `status`, ISO 8601 timestamps with offsets, and an asynchronous issuance flow.

### 25.1. Choosing URL versioning

```text
GET  /v1/certificates/{id}
GET  /v2/certificates/{id}

POST /v1/certificates
POST /v2/certificate-requests
GET  /v2/certificate-requests/{operationId}
```

In v1, suppose `POST /v1/certificates` returns `201` once issuance completes. In v2, `POST /v2/certificate-requests` returns `202` after **durable acceptance**, with issuance happening asynchronously.

**This is a breaking behavioral change**: v1 clients cannot treat `202` like `201`. Separating URIs/actions and publishing operation resources makes this explicit.

### 25.2. V1 response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "certificateId": "cert_8245",
  "issued": true,
  "issuedTime": "27/11/2026 15:00"
}
```

### 25.3. V2 response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v2/certificates/cert_8245"
  }
}
```

If v1 defined times in Asia/Ho_Chi_Minh, v2 can accurately convert the exact instant to UTC with suffix `Z`. Yet **never guess v1's timezone**: follow the v1 contract, and handle historical offsetless timestamps via clear migration rules.

### 25.4. Why can both still share one database?

Same certificate ID/canonical business resource, projected differently by two adapters. If v1 cannot represent `REVOKED`, make an explicit business decision on v1 behavior for revoked certificates rather than blindly serializing `issued: false` regardless of meaning.

### 25.5. What if URLs were replaced by headers or media types?

With header versioning, you could use `GET /certificates/{id}` with `Api-Version: 1` or `2`. With media types, use `Accept: application/vnd.learning.certificate.v1+json` or `...v2+json`. Still, shifting **synchronous POST to async POST** needs dedicated input/output and state contracts; swapping selectors alone does not solve it.

## 26. Real-world edge case: conflicting selectors

Suppose the gateway receives:

```http
POST /v1/certificates HTTP/1.1
Host: api.example.test
Api-Version: 2
Content-Type: application/vnd.learning.certificate-create.v2+json
Accept: application/vnd.learning.certificate.v1+json

{"completionAttemptId":"cmp_8245"}
```

If the system treats all three as **version selectors**, this request has no unambiguous meaning.

Policy should choose:
- **Option A:** URL path is the sole contract selector; out-of-scope version headers are rejected or restricted to format selection if published.
- **Option B:** Versionless URLs; single header selector; `Accept` specifies only a format compatible with the selected contract.
- **Option C:** Media type defines representation, URI carries no contract version; input/output media types pass a supported compatibility matrix.
- **Avoid:** opaque priority rules ("URL if present, else header, else Accept") unknown to clients.

**Crucial:** version/representation resolution and authorization checks must use **the exact same resolved result** across gateway, middleware, and business services; never let policy enforcement think it is v1 while the handler executes v2.

## 27. Write a decision record before choosing a strategy

A concise decision table:

| Question | Example answer for Certificate API |
| --- | --- |
| Who are consumers? | Mobile, web, partner backends; multiple languages. |
| Need to copy URLs/curl? | High; many teams debug integrations manually. |
| Where do gateway/CDN excel? | Path-based routing; URL-keyed caching is easy to inspect. |
| Need multiple response formats per resource? | JSON metadata, separate PDF download. |
| Are headers forwarded reliably? | Some partner proxies remain untested. |
| OpenAPI/codegen tooling? | Standard SDKs; clear v1/v2 declarations needed. |
| Security constraints? | Multi-tenant, object-level auth, private data. |
| Parallel versions needed? | v1 and v2 during migration. |
| Preliminary outcome | URL major versioning looks easier to operate. |
| Exception | Media types still select PDF vs JSON, not major versions. |

This is not because "URL is universally best", but because **concrete requirements** point there. In a different environment, the right choice may differ.

### 27.1. Weighting factors

If scoring options, never weight "pretty URLs" above safety, compatibility, and real operability. Evaluate:
- Consumer usability;
- Backward compatibility;
- CDN/gateway support;
- SDK/OpenAPI tooling;
- Observability;
- Security isolation;
- Migration/retirement cost;
- Testing complexity;
- Cache correctness.

For each criterion, record **evidence** or **assumptions requiring verification**.

## 28. Versioning test matrix

| Test case | Expected result |
| --- | --- |
| URL v1 receives valid request | V1 response matches v1 schema/semantics. |
| URL v2 receives valid request | V2 response matches v2 schema/semantics. |
| Header `Api-Version: 1` and `2` | Matching representation, proper `Vary` if cacheable. |
| Accept v1 and v2 | Matching `Content-Type` and body per negotiation. |
| Version omitted | Published default or error per policy; no silent change. |
| Unsupported version | Appropriate 4xx error; no arbitrary fallback. |
| Accept requests unavailable media type | `406` when server refuses other formats. |
| Unsupported request Content-Type | `415` per HTTP. |
| Conflicting URL/header/media type | Rejected or resolved per published policy; never random. |
| Header stripped by gateway | Never silently processes the wrong version. |
| Cache serves v1 then v2 requests same URI | Never returns v1 body to v2 caller. |
| Permission revoked while cached | Zero user/tenant data leakage. |
| V1/V2 share business ID | Never creates duplicate resources. |
| Retried POST across migration | Idempotency/reconciliation preserves intended operation. |
| ETag v1/v2 | Conditional requests match selected representation. |
| V2 adds new enum state | SDK v2 handles per contract; v1 preserves accurate semantics. |
| Links/Location/pagination | URIs/sequences preserve chosen version consistently. |
| Deprecation/sunset | Emitted only per policy; dates/syntax accurate. |
| Offline clients/month-end batches | Identified before retiring v1. |
| Canary v2 | Leaves v1 client behavior untouched. |

## 29. Given–When–Then acceptance criteria

### AC-01 — URL v1/v2 preserve separate contracts

```gherkin
Given provider supports /v1/certificates/{id} and /v2/certificates/{id}
When client GETs the same certificate ID via each URL
Then each response conforms to its version's schema and semantics
And the two URLs do not create two separate business certificates
```

### AC-02 — Header selects the right version

```gherkin
Given API uses Api-Version header as contract selector
When client sends valid Api-Version: 2
Then server returns v2 representation per contract
And proxies neither drop nor alter the selector in transit
```

### AC-03 — Missing header does not silently bump default

```gherkin
Given API published a default version for headerless requests
When provider deploys v2
Then requests without a selector still receive the current policy default
And response shapes do not silently change and break old clients
```

### AC-04 — Duplicate or invalid headers handled consistently

```gherkin
Given only one Api-Version value is accepted per request
When client sends conflicting versions or malformed values
Then gateway and service never resolve different versions
And API returns the appropriate contract error
```

### AC-05 — Accept v2 returns matching media type

```gherkin
Given API supports media type v2 for certificates
When client GETs with Accept application/vnd.learning.certificate.v2+json
Then successful response has Content-Type of representation v2
And body conforms to v2 schema/semantics
```

### AC-06 — Unsupported Accept returns 406 per policy

```gherkin
Given server does not support representation v9 and disallows fallback
When client sends Accept containing only media type v9
Then API rejects with 406 Not Acceptable
And does not return 200 with v1 JSON mislabeled as satisfying contract
```

### AC-07 — Unsupported input Content-Type returns 415

```gherkin
Given POST requires an input media type in the supported set
When client sends Content-Type application/vnd.learning.certificate-create.v9+json
Then server does not parse body as a different request version
And returns 415 Unsupported Media Type per contract
```

### AC-08 — CORS and version headers from browsers

```gherkin
Given browser frontend needs to send custom Api-Version cross-origin
And API allows frontend via CORS allowlist
When browser sends valid preflight and actual requests
Then Access-Control-Allow-Headers and route policy allow the selector as published
And authentication/authorization still run on the actual request
```

### AC-09 — Caches isolate responses across header versions

```gherkin
Given GET on same URI returns v1 or v2 per Api-Version
And endpoint allows caching per contract
When v1 client then v2 client GET the resource
Then cache distinguishes representations by selected version
And does not serve v1 body to the v2 request
```

### AC-10 — Caches isolate responses across media types

```gherkin
Given GET on same URI supports Accept v1 and Accept v2
And shared cache is configured for a public endpoint
When v2 request follows v1 request
Then cache obeys Vary Accept or equivalent variant key
And response Content-Type/body matches selected Accept
```

### AC-11 — Private data is never publicly cached

```gherkin
Given GET certificate returns user/tenant-scoped data
When considering response cacheability
Then policy prevents shared caches from leaking data across identities
And both v1 and v2 enforce current authorization
```

### AC-12 — ETag is not used as an API version selector

```gherkin
Given API v2 returns an ETag for certificate representation
When client sends If-Match on a conditional PATCH
Then server evaluates precondition per HTTP/representation semantics
And does not infer API major version from the ETag value
```

### AC-13 — OpenAPI documents version selection clearly

```gherkin
Given Certificate API supports v1 and v2
When developers read the contract specification
Then docs specify chosen paths/headers/media types and response schemas
And provide HTTP examples showing exact selector usage
```

### AC-14 — Version selectors never bypass permissions

```gherkin
Given user may read certificates only in tenant A
When user tries v1, v2, or another media type on tenant B's certificate
Then every version denies or hides the resource per authorization policy
And no legacy adapter allows bypassing checks
```

### AC-15 — V2 has a new business state v1 cannot represent

```gherkin
Given certificate is REVOKED in the business model
And v1 has only boolean issued
When old client GETs the certificate via v1
Then provider applies published mapping without falsifying semantics
And if unrepresentable safely, handles per error/migration policy
```

### AC-16 — Changing 201 to 202 is breaking

```gherkin
Given v1 issuance POST returns 201 upon completion
And v2 accepts request and processes asynchronously
When client v2 POSTs a certificate request
Then 202 response includes operationId and PENDING status
And consumers must not treat 202 as certificate already issued
```

### AC-17 — Idempotency across migration

```gherkin
Given the same business intent can be sent via v1 or v2 adapters
When client retries within the supported idempotency window
Then provider honors published scope and intent-matching rules
And does not create duplicate side effects solely due to differing API paths/versions
```

### AC-18 — Links and pagination preserve selector

```gherkin
Given client is using contract v2
When API returns Location, self links, or next-page links
Then links and continuation hints preserve the right contract version
And client is not silently routed back to v1
```

### AC-19 — Deprecation does not immediately kill old versions

```gherkin
Given v1 is announced deprecated yet before sunset
When a supported client makes a valid v1 call
Then provider still serves results per v1 contract
And docs/notification channels carry required migration details
```

### AC-20 — No sunset before checking infrequent clients

```gherkin
Given provider plans to retire v1
And a partner batch calls only at month-end
When evaluating usage and sunset readiness
Then team checks rare call schedules, client ownership, and data cycles
And does not rely solely on one day of zero v1 traffic
```

### AC-21 — Canary v2 does not disrupt v1

```gherkin
Given v2 is rolling out to a chosen client group
When provider deploys new v2 adapters or gateway rules
Then v1 requests continue executing under v1 contract
And resolved versions are logged to telemetry for investigation
```

### AC-22 — Media type parsing avoids naive substring matching

```gherkin
Given Accept contains multiple media ranges and quality values
When API selects representation
Then it uses a parser/negotiation policy compliant with media-type grammar
And never picks v2 just because substring v2 appears anywhere in the header
```

### AC-23 — Unsupported versions fail with stable errors

```gherkin
Given a client selects a non-existent version via a supported mechanism
When request reaches gateway and application
Then API returns status/errorCode per published taxonomy
And never silently falls back to another version
And error includes requestId without leaking secrets
```

### AC-24 — New version performance is measured separately

```gherkin
Given provider runs v1 and v2 in parallel
When collecting performance telemetry
Then p95/p99, error rates, goodput, and cache hits are segmented by selected version
And unsegmented aggregates are never used to claim v2 meets targets
```

## 30. Practice exercise: choose a versioning mechanism for Certificate API

**Context:** A learning platform has three consumer types:
- Released mobile apps users may not update immediately;
- Web portal directly managed by the organization;
- Partner backends using SDKs or raw HTTP across several languages.

Current API:
- `GET /certificates/{id}` returns `certificateId`, `issued`, and local timestamp.
- `POST /certificates` issues certificates synchronously.
- `GET /certificates` supports filtering/pagination.
- Gateway uses route-based controls; CDN serves public resources.
- Each certificate belongs to a tenant/owner; personal data must not be publicly cached.

V2 needs:
- Replace `issued` with `status` (`DRAFT/ISSUED/REVOKED`);
- Change timestamps to ISO 8601 with offset;
- Issue certificates via async operation;
- Keep v1 while old clients migrate;
- Provide metrics to know when v1 can sunset.

### 30.1. Design tasks

1. Build a decision record comparing **URL path**, **Api-Version header**, and **media type** across consumers/tooling/gateways/caching/observability.
2. Pick **one primary selector** for API major versions and justify why.
3. Write three `GET certificate` requests illustrating the three strategies side by side.
4. If choosing media type, specify request `Accept`, response `Content-Type`, `406`, and `Vary`.
5. If choosing header, define format, default, duplicate headers, unsupported errors, and gateway forwarding.
6. If choosing URL, define base paths, links/Location/next cursors, version routing, and rollback.
7. List schema changes from v1→v2 and mark which are **breaking**.
8. Define `POST` semantics: sync 201 vs async 202, and how consumers poll operations.
9. Design v1/v2 adapter mappings sharing canonical certificate IDs without duplicating records.
10. Describe `ETag` and `If-Match` independent of version selectors.
11. Propose `Cache-Control` for personal data; for a public-course endpoint, include `Vary` matching the selector.
12. Draft a migration plan, timeline, consumer owners, telemetry, and deprecation messaging.
13. Describe how to detect infrequent v1 callers before sunset.
14. Write tests for unknown versions, conflicting selectors, unknown enums, and tenant isolation.
15. Propose v2 canary/rollback criteria using error rates, p95/p99, contract tests, and security.

### 30.2. Guided solution

With diverse external consumers and a path-oriented gateway, **URL major versioning** minimizes integration friction:
- `/v1/certificates/{id}` keeps the legacy representation during the support window.
- `/v2/certificates/{id}` returns the status enum and timezone-explicit timestamp.
- `POST /v2/certificate-requests` accepts durable operations, returning 202 and status URL.
- `Accept`/`Content-Type` remain focused on JSON/PDF content formats, **not as a second major selector**.
- Shared caches apply only when permission and freshness policies allow; personal data uses restrictive caching.
- V1 and v2 share one source of truth with identical permission/tenant enforcement.

Choosing headers or media types can also work, provided you **prove** cache-key partitioning, gateway routing, SDK interoperability, and missing-selector handling.

### 30.3. Sample v2 response

```http
GET /v2/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cert_8245-v2-repr-7"
Cache-Control: private, no-store

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v2/certificates/cert_8245"
  }
}
```

Here v2 still checks certificate read permissions and representation version. Never assume knowing `cert_8245` or calling the v2 URL grants data access.

## 31. Common misconceptions

| Misconception | Consequence | Accurate understanding |
| --- | --- | --- |
| "Always using /v1 is best." | Ignores negotiation/stable-URI requirements. | Choose by consumers/infra/complexity. |
| "Media type versioning is always more RESTful." | Needless tooling and cache complexity. | It is a valid strategy, not mandatory. |
| "Header versioning is an auto-understood HTTP standard." | Proxies/caches drop the selector. | Custom headers need policies, forwarding, and Vary. |
| "URL version and ETag version are the same." | Confuses schema with concurrency. | API contracts differ from resource/representation validators. |
| "SDK version 4 must call API v4." | Couples release lifecycles wrongly. | SDK and API versions are independent. |
| "/v2 means a new database." | Data duplication and side-effect bugs. | Can be two adapters over one canonical resource. |
| "Adding response fields is always safe." | Breaks strict parsers/old clients. | Verify consumer tolerance and schemas. |
| "Keeping JSON shape means compatible." | Unit/timezone semantic shifts cause bugs. | Compatibility includes semantics/behavior. |
| "Changing 201 to 202 breaks nothing." | Clients treat accepted as completed. | Contract change requiring migration. |
| "Missing Api-Version should return latest." | Silently breaks old clients. | Fixed default or require explicit header. |
| "No Vary needed since only a header changed." | Caches serve wrong versions. | Vary/cache key by selector when cacheable. |
| "Accept is Content-Type." | Mis-parses inputs or outputs. | Accept picks response; Content-Type describes body. |
| "All version errors are 406." | Wrong HTTP semantics. | 406 for response negotiation, 415 for request media type. |
| "Just search substring v2 in Accept." | Breaks on q-values/wildcards. | Use proper media type parsers. |
| "If multiple selectors appear, server guesses." | Gateway/backend diverge; security risks. | Single source of truth or explicit conflict error. |
| "Legacy v1 can skip new permission checks." | Data leaks via old adapter. | Enforce consistent security on all active versions. |
| "Splitting paths solves all caching." | Shared/private cache issues remain. | Check tenant/auth/freshness and header variants. |
| "Canary POST by mirroring to v2." | Duplicate charges or side effects. | Shadow only safe reads; use test/dry-run for writes. |
| "Zero v1 RPS today means sunset now." | Breaks month-end batches/offline clients. | Inspect consumer lifecycles and rare cycles. |
| "OpenAPI guarantees non-breaking." | Runtime semantics and consumers differ from specs. | Contract tests + telemetry + migration plan. |
| "Deprecation means shut off now." | Cuts off clients abruptly. | Distinguish deprecated from sunset. |
| "More versions is always safer." | Higher maintenance cost, surface area, and security debt. | Version only when real contract reasons demand it. |

## 32. Pre-publication checklist for a versioning strategy

- [ ] Stated **why a new version is needed**, beyond internal code changes.
- [ ] Defined version scope: whole API, domain, operation, or media type.
- [ ] Separated API contract version, resource/ETag, SDK release, and DB schema.
- [ ] Checked request-side, response-side, behavioral, and security compatibility.
- [ ] Listed breaking changes in fields, types, enums, validation, defaults, statuses/errors, auth, and pagination.
- [ ] If using URLs, aligned URIs, gateway routes, Locations, self links, cursors, and docs.
- [ ] If using headers, defined grammar, duplicates, missing selector, defaults, unsupported errors, and forwarding.
- [ ] If using media types, defined `Accept`, `Content-Type`, input/output mappings, q-values, wildcards, and negotiation errors.
- [ ] Avoided competing major-version selectors without conflict policies.
- [ ] Applied `406` appropriately for unsatisfiable response negotiation.
- [ ] Applied `415` appropriately for unsupported request body media types.
- [ ] Disallowed silent fallbacks on unknown/unsupported versions.
- [ ] Configured `Vary`/cache keys for cacheable responses to separate versions/Accept properly.
- [ ] Tested CDN/gateway caching end-to-end, not just in unit tests.
- [ ] Applied auth-aware cache policies for private data, preventing cross-tenant/client leaks.
- [ ] Aligned ETag/If-Match/conditional requests with selected representations and concurrency contracts.
- [ ] Shared authoritative source of truth across v1/v2 adapters without duplicating business entities.
- [ ] Addressed idempotency keys/business intent on retries across versions.
- [ ] Maintained proper authentication, authorization, input validation, and rate limits across all active versions.
- [ ] Provided clear selectors and schemas in OpenAPI/SDK examples without ambiguity.
- [ ] Added consumer contract tests for both v1 and v2, including status/error semantics.
- [ ] Published endpoint-by-endpoint migration guides.
- [ ] Planned parallel v2 deployment and monitored rollout/canary.
- [ ] Tracked version resolution, error rates, p95/p99, goodput, and usage by client class.
- [ ] Audited owners/partners and rare batch schedules prior to sunset.
- [ ] Formatted and communicated Deprecation/Sunset notices accurately with adequate lead time.
- [ ] Prepared runbooks and rollback/contingency plans for migration failures.
- [ ] Refrained from unsafe write shadowing across versions.
- [ ] Verified compatibility across feature flags, default versions, and media types.
- [ ] Accounted for maintenance, security, and retirement costs of older versions.
- [ ] Defined Given–When–Then tests covering URIs, selectors, Vary, errors, auth, idempotency, canaries, and sunset.

**Key takeaway:** **URL paths**, **request headers**, and **media types** can all select API contract versions, yet bring different trade-offs in **usability, caching, gateways, documentation, SDKs, and operability**. URLs are explicit and convenient for many public APIs; headers preserve stable URIs yet demand forwarding/cache discipline; media types leverage content negotiation yet require precise `Accept` and `Content-Type` handling. More important than syntax is having a **single unambiguous contract version**, upholding committed compatibility without sacrificing security, and giving consumers transparent migration, deprecation, and sunset paths.

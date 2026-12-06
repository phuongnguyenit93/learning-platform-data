# Detecting Breaking Changes Before Release

> **Chapter:** Contract Testing and Design Quality Evaluation  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A learning platform exposes APIs to look up certificates and accept certificate issuance requests. The development team wants to rename `certificateId` to `id`, add status `REVOKED`, standardize timestamps, and move issuance from synchronous to asynchronous processing. They update the schema, run unit tests, and see everything "green". Yet a partner still decodes responses under the old structure, an SDK's exhaustive `switch` fails on the new status, and a month-end batch job was never tested.

**A new release working cleanly with new code does not mean it stays compatible with existing consumers.** Contract testing aims to catch changes beforehand that turn previously valid requests invalid, break response parsing, or let workflows keep running while producing wrong business outcomes.

This lesson belongs to `INTEGRATION_API_FUNDAMENTALS`: designing APIs as **communication contracts between systems**, spanning request–response, data, and HTTP through errors, versioning, security, reliability, performance, and compatibility. Consequently, "breaking change" must be understood more broadly than a **JSON Schema diff**.

After this lesson, you can:

1. Identify the right **contract baseline** for a release actively used by consumers.
2. Distinguish **compatible**, **conditionally compatible**, **breaking**, and **unverified** changes.
3. Evaluate changes in **both directions**: requests the provider accepts and responses/behaviors consumers expect.
4. Spot risks across **paths, methods, statuses, content types, fields, enums, nullability, defaults, errors, authentication, authorization, pagination, idempotency, and consistency**.
5. Combine **OpenAPI diffs**, provider contract tests, consumer-driven contract tests, and end-to-end tests.
6. Design **CI/CD release gates**, manage exceptions responsibly, and plan migrations and rollbacks.
7. Apply a **test matrix** and Given–When–Then criteria to stop regressions before publishing a new API.
8. Explain the limits of automated checks: a passing schema comparison alone does not prove every consumer keeps working.

**Convention:** all `example.test` URLs, certificate records, tokens, IDs, test results, and metrics here are **synthetic**, not real system resources.

## 1. What Is a Breaking Change from an Integrator's Perspective?

A change is **breaking** when it prevents a consumer on a supported version or behavior from **continuing to execute a previously valid use case** as expected, without modifying that consumer first.

Examples:
- A legacy GET calling `/v1/certificates/{id}` now gets `404` because the route was removed.
- The response renames `certificateId` to `id`, preventing old clients from reading the identifier.
- The server requires `templateId` even though POST previously allowed omitting it.
- Clients receive `202 Accepted` instead of `201 Created` and mistake "queued" for "issued".
- Units change from seconds to milliseconds on the same numeric field; parsers succeed while calculations corrupt.
- Default sorting shifts, causing clients to skip or duplicate certificates.
- Issuance permissions change; previously authorized clients start receiving `403`.

**Compatibility depends on the guarantees promised:** a strict SDK client may crash on a new enum value, whereas a client handling `UNKNOWN` survives. You must therefore combine **published contracts**, **runtime behavior**, and **consumer tolerance**.

### 1.1. Successful Releases Have Multiple Dimensions

| Check | Question | Insufficient If Only... |
| --- | --- | --- |
| **Syntax/schema** | Do requests/responses still match the shape? | JSON validation passes. |
| **Behavior/semantics** | Does the operation still mean the same thing? | Field names and types match. |
| **Protocol** | Are statuses, headers, media types, and caching right? | HTTP returns 2xx. |
| **Security** | Are identity, scopes, and tenant/object isolation intact? | The token still validates. |
| **Reliability** | Do retries, idempotency, timeouts, and async outcomes hold? | Handler unit tests pass. |
| **Consumer compatibility** | Can existing SDKs/partners still run their use cases? | Provider tests pass. |
| **Operations** | Are rollout, rollback, telemetry, and migration viable? | Deployment succeeds. |

An API can remain schema-compatible while becoming **behaviorally incompatible** or breaking security invariants.

## 2. Distinguish "Any Change" from "Guaranteed Contract Behavior"

A provider can fix undocumented bugs, add cache optimizations, or refactor internals **without** bumping a major API version. Yet if callers rely on documented legacy behavior or long-standing implicit commitments, impact can still be severe.

Inventory the following:
1. What is declared in OpenAPI and reference docs?
2. What is promised in changelogs, SLAs, and compatibility policies?
3. How do official SDKs serialize requests and parse responses?
4. Which routes, fields, and behaviors do registered consumers use?
5. Were deprecation notices or sunset dates announced?
6. Do security fixes inevitably alter existing access behavior?

Never cite "OpenAPI didn't list that field" as an excuse to break behavior that official SDKs have depended on across multiple releases.

## 3. Pick the Right Baseline Before Running a Diff

A common mistake is comparing `main` against a feature branch while production runs an older release. That diff misses changes sitting on `main` that **have not shipped yet**.

The baseline must be the **supported, released contract** matching the target consumer group/version, not necessarily the newest file in the repository.

| Baseline Source | When Appropriate | Risk |
| --- | --- | --- |
| OpenAPI published alongside running release | Comparing the next version of the same spec. | Spec can diverge from runtime if drift exists. |
| Verified contract from production deployment | Pinning actual runtime behavior in active use. | May lack rich semantic documentation. |
| Versioned/pinned contract registry | Coordinating multiple consumers and providers. | Registry demands governance and provenance. |
| Published consumer-driven contracts | Checking specific client expectations. | Misses unregistered consumers. |
| Official SDK for supported releases | Catching breaks affecting generated clients. | Does not represent custom handwritten clients. |

### 3.1. What Else Should Be Pinned?

Reproducible diffs record:
- `old_contract_id` and `candidate_contract_id`;
- Spec and server hashes/commits/build versions;
- API version/route scope;
- OpenAPI dialect (e.g., 3.1) and `$ref` resolution rules;
- Environment and feature flags if contracts vary;
- Diff tool and ruleset versions;
- Consumer group or supported SDK range.

**Never quietly swap the baseline** just to make diff output look cleaner.

## 4. Two-Way Thinking: Inputs and Outputs Are Asymmetric

Think of the old set of requests the provider accepted as \(R_{\mathrm{old}}\) and the new candidate set as \(R_{\mathrm{new}}\).

To stay backward-compatible on the request-receiving side of **the same endpoint/contract**, we typically want:

\[
R_{\mathrm{old}} \subseteq R_{\mathrm{new}}
\]

That is, **every previously valid request stays valid**. Hence:
- Making a request field required → **narrows** valid inputs → breaking risk.
- Raising max lengths or making request fields optional → **widens** valid inputs → usually safer.
- Narrowing an input enum → clients sending a previously valid value start getting rejected.

On the output side, existing consumers expect documented responses and semantics. The new release must **keep producing outputs old consumers can handle** while preserving semantics and prior fields.

### 4.1. Directional Check Table

| Change | On Requests the Provider **Accepts** | On Responses the Provider **Returns** |
| --- | --- | --- |
| Optional → required field | **Breaking** for legacy requests omitting it. | Usually a stronger guarantee, though check consumer behavior. |
| Required → optional field | Usually widens valid input. | **Breaking** if legacy clients assume presence. |
| Allow `null` where disallowed before | Usually widens input if semantics stay clear. | **Breaking** if legacy clients crash on null. |
| Disallow `null` where allowed before | **Breaking** for clients previously sending null. | Usually narrows output variants, still check semantics. |
| Expand enum | Usually widens accepted values when behavior exists. | **Potentially breaking** for exhaustive-switch clients. |
| Narrow enum | **Breaking** if removing previously valid input values. | Schema-compatible perhaps, yet drops prior behavior. |
| Change field type | Potentially breaking. | Potentially breaking. |
| Add optional field | Usually widens request if parser allows it. | Conditional: strict clients may reject unknown properties. |
| Remove field | May change validation/semantics. | Usually breaking if any consumer reads it. |

**This table is a heuristic**, not a complete theorem. It omits protocols, defaults, validation, unknown-field rules, authorization, and semantic shifts. Real checks must anchor to **concrete contracts and supported consumers**.

## 5. Running Example: An Active v1 Certificate API

Suppose an organization supports these operations:
- `GET /v1/certificates/{certificateId}`;
- `GET /v1/certificates?limit=...&cursor=...`;
- `POST /v1/certificate-requests`;
- `GET /v1/certificate-requests/{operationId}`.

Legacy GET exchange:

```http
GET /v1/certificates/cert_demo_8245 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cert-demo-repr-7"
X-Request-Id: req_demo_201

{
  "certificateId": "cert_demo_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z",
  "downloadUrl": null
}
```

Assumed contract:
- `certificateId` and `status` are required.
- `status` is one of `DRAFT`, `ISSUED`.
- `issuedAt` may be `null` before issuance.
- `downloadUrl` may be `null` when unavailable.
- GET returns `200` JSON if authorized; `401/403/404` per policy.
- Issuance POST requires `completionAttemptId`, while `templateId` is optional with a documented default.
- POST schedules issuance asynchronously and returns `202 Accepted`.

We reuse this example throughout to spot changes that genuinely affect existing consumers.

## 6. Before/After: A Seemingly Small Change Breaking Multiple Layers

A release candidate proposes this response:

```json
{
  "id": "cert_demo_8245",
  "status": "REVOKED",
  "issuedAt": 1795766400000,
  "verificationUrl": "https://sandbox.api.example.test/v1/verify/cert_demo_8245"
}
```

Compared to before:
1. `certificateId` was **renamed** to `id`.
2. `status` gains a new value `REVOKED`.
3. `issuedAt` changed from **ISO 8601 string/null** to an **epoch milliseconds integer**.
4. `downloadUrl` was **removed**.
5. `verificationUrl` is a new field.

**Both payloads are valid JSON**, yet old clients may:
- Fail to find `certificateId`;
- Crash on unhandled `REVOKED`;
- Parse epoch milliseconds as an ISO string or compute wrong dates;
- Break download UI flows;
- Reject unknown properties under strict schemas.

A diff that merely counts added/removed properties cannot gauge risk. You need **usage telemetry and semantics**.

### 6.1. Separate Valid Domain Evolution from In-Place Contract Mutation

When business needs truly demand a new model, you can:
- Preserve v1 responses under the legacy contract during support windows;
- Publish a separate **v2** representation;
- Ship migration guides and SDK updates;
- Provide compatibility adapters;
- Roll out v2 via opt-in canary.

Never silently mutate `/v1` into v2 shape without a transition plan.

## 7. Comparing OpenAPI 3.1 for Legacy vs Candidate Responses

An **abbreviated v1 baseline spec**:

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Baseline
  version: 1.0.0
paths:
  /v1/certificates/{certificateId}:
    get:
      parameters:
        - name: certificateId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Certificate detail
          content:
            application/json:
              schema:
                type: object
                required: [certificateId, status, issuedAt]
                properties:
                  certificateId: {type: string}
                  status:
                    type: string
                    enum: [DRAFT, ISSUED]
                  issuedAt:
                    type: [string, "null"]
                    format: date-time
                  downloadUrl:
                    type: [string, "null"]
                    format: uri
        "401": {description: Invalid credential}
        "403": {description: Insufficient permission}
        "404": {description: Not found}
```

An **incompatible candidate** altering the same route unversioned:

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Candidate
  version: 1.1.0
paths:
  /v1/certificates/{certificateId}:
    get:
      parameters:
        - name: certificateId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Certificate detail
          content:
            application/json:
              schema:
                type: object
                required: [id, status, issuedAt]
                properties:
                  id: {type: string}
                  status:
                    type: string
                    enum: [DRAFT, ISSUED, REVOKED]
                  issuedAt: {type: integer, format: int64}
                  verificationUrl: {type: string, format: uri}
        "401": {description: Invalid credential}
        "403": {description: Insufficient permission}
        "404": {description: Not found}
```

`info.version` tracks the **OpenAPI document version**, not whether `/v1` clients keep working. Mutating shape on `/v1/...` breaks consumers even if `info.version` reads `1.1.0`. These two snippets only illustrate diff mechanics and omit full production details.

### 7.1. A Better Migration Path

Keep `/v1/certificates/{id}` compatible per commitments; publish `/v2/certificates/{id}` with `id`, new statuses, and updated timestamps. Both can share the canonical certificate ID and underlying storage behind distinct **contract adapters**. Two URLs **do not require two duplicate domain entities**.

## 8. What Static Diff Tools Catch and What They Miss

An **OpenAPI diff tool** compares old and new specifications and flags:
- Deleted or altered routes/methods;
- Newly required request properties;
- Modified/removed path/query/header parameters;
- Types, formats, nullability, enums, and schema constraints;
- Removed response media types;
- Changed response status codes;
- Security requirement shifts;
- `requestBody` and response body changes;
- `components`/`$ref` changes per tool rules.

Yet static tools routinely **miss**:
- `issuedAt` switching from local timezone to UTC while remaining a string;
- `amount` changing from major units to cents while remaining a number;
- Default `limit` changing silently without spec updates;
- Queries previously ordered deterministically by ID switching to unstable sorting;
- `200` returning before async queue writes finish;
- Authorization policies tightening beyond spec-listed scopes;
- Caches keyed without tenant isolation;
- Retries creating duplicate certificates;
- Webhooks/events delivered repeatedly or out of order;
- `201` becoming `202` where parsers still match the envelope without polling terminal state.

**Static diffs are an early filter**, never full compatibility certification.

## 9. Classifying Diff Results: Beyond Binary PASS or FAIL

Teams can organize findings into four categories:

| Category | Meaning | Suggested Action |
| --- | --- | --- |
| **Compatible** | Proven safe for supported consumers under current contract and policy. | Proceed with standard verification. |
| **Potentially breaking** | May break depending on consumer, parser, version, or runtime. | Review consumer impact and run consumer tests. |
| **Breaking** | Violates commitments of a supported version. | Block release under that contract or require approved migration/exception. |
| **Unverified/unknown** | Insufficient semantic or consumer evidence. | Do not mark safe; investigate and add coverage. |

### 9.1. Contextual Diff Report Example

```json
{
  "baseline": "certificate-api-v1-deployed",
  "candidate": "certificate-api-v1-next",
  "findings": [
    {
      "rule": "response-required-property-removed",
      "path": "/v1/certificates/{certificateId}",
      "operation": "GET",
      "property": "certificateId",
      "severity": "BREAKING"
    },
    {
      "rule": "response-enum-expanded",
      "property": "status",
      "from": ["DRAFT", "ISSUED"],
      "to": ["DRAFT", "ISSUED", "REVOKED"],
      "severity": "POTENTIALLY_BREAKING"
    },
    {
      "rule": "response-type-changed",
      "property": "issuedAt",
      "from": "string-or-null",
      "to": "integer",
      "severity": "BREAKING"
    }
  ]
}
```

This structure and rule naming are **illustrative**, not bound to any single diff CLI. CI should record the **ruleset version** for reproducibility.

## 10. Endpoint, Method, and Status Code Changes

Renaming `/v1/certificates` to `/v1/issued-certificates` can break:
- Hardcoded URLs;
- Generated SDK methods;
- Gateway routing;
- Webhook callbacks and hypermedia links;
- Firewall/WAF policies;
- Monitoring and alerting rules.

Other high-risk protocol shifts:

| Change | Risk |
| --- | --- |
| Removing legacy GET | Clients hit 404/405 and cannot look up resources. |
| Changing POST to PUT | Alters creation/update, idempotency, and payload semantics. |
| Changing `200` to `204` | Clients expecting JSON body fail parsing. |
| Changing `201` to `202` | "Created" differs from "accepted"; clients must poll operations. |
| Changing `404` to `403` | Can leak existence or break client error handling. |
| Omitting `Location` on `201`/`202` | Clients lose resource/operation pointer. |
| Changing response `Content-Type` | Parsers or content negotiation fail. |
| Removing `ETag` and `If-Match` | Clients lose optimistic concurrency and cause lost updates. |

**Identical HTTP status numbers do not guarantee identical behavior.** A new `200` might return cached stale state, shifted timezones, or violate read-after-write guarantees.

## 11. Request Fields, Types, Nullability, and Requiredness

Suppose legacy POST looks like:

```http
POST /v1/certificate-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: demo-key-8245

{
  "completionAttemptId": "cmp_demo_8245"
}
```

The new candidate requires `templateId`:

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        type: object
        required: [completionAttemptId, templateId]
        properties:
          completionAttemptId:
            type: string
          templateId:
            type: string
```

Because `templateId` was **previously optional**, legacy clients omitting it now fail with `400`/`422` → a request-validation breaking change.

### 11.1. Easily Overlooked Input Changes

- Increasing `minLength` or decreasing `maxLength`.
- Narrowing `minimum`/`maximum` bounds.
- Removing a previously accepted request enum value.
- Changing `nullable` from allowed to disallowed.
- Newly requiring headers like `If-Match` or `Api-Version`.
- Restricting ID formats from opaque strings to strict UUIDs.
- Narrowing content type from `application/json` to a vendor media type.
- Changing defaults when optional query/body fields are omitted.
- Changing how `null`, empty strings, or omitted fields are interpreted.
- Newly requiring an idempotency key when legacy clients omit it.
- Lowering max page size, breaking previously valid `limit=100` calls.

Never assume a "stricter, cleaner" validation rule is non-breaking; it may be necessary for safety while still halting legacy clients.

## 12. Output Changes That Break Existing Clients

Under the legacy response, a consumer might expect:

```ts
type CertificateV1 = {
  certificateId: string;
  status: "DRAFT" | "ISSUED";
  issuedAt: string | null;
  downloadUrl?: string | null;
};

function renderCertificate(c: CertificateV1): string {
  switch (c.status) {
    case "DRAFT":
      return "Draft";
    case "ISSUED":
      return "Issued";
    default:
      // This client does not recognize newer statuses.
      throw new Error("UNSUPPORTED_CERTIFICATE_STATUS");
  }
}
```

If the provider starts returning `REVOKED`:
- The JSON validates cleanly against the candidate schema;
- Legacy clients still work for old records;
- Real workflows **throw** whenever `REVOKED` appears.

### 12.1. Dangerous Output Changes

- Removing or renaming a required response property.
- Turning a formerly `required` property into `optional`.
- Returning `null` for a formerly non-null field.
- Changing response types (string → integer, object → array).
- Expanding enums where consumers switch exhaustively.
- Expanding numeric precision/range beyond client runtime limits.
- Keeping date-time as string while changing timezone, precision, or parsing format.
- Adding properties that strict client decoders reject.
- Changing array ordering or default sort keys.
- Changing links, cursor structure, or resource ID semantics.
- Changing media type, charset, or encoding incompatibly.

### 12.2. Is Adding an Optional Field Always Safe?

For tolerant-reader clients ignoring unknown fields, adding `verificationUrl` is usually safe. For clients enforcing `additionalProperties: false` or strict deserializers, new fields can crash decoding. **Never assume every consumer ignores extra fields.** Test against official SDKs and registered consumer contracts.

### 12.3. Do Not "Fix" Evolution by Dropping Schema Validation

Allowing decoders to accept arbitrary JSON objects hides immediate errors while sacrificing contract safety. Instead, **design deliberate evolution**: extension points, safe enum fallbacks where appropriate, and explicit versioning when changes are truly breaking.

## 13. Semantic Shifts: Schema Diffs Stay Completely Silent

Consider identical JSON:

```json
{
  "duration": 90,
  "progress": 1
}
```

If `duration` shifts from **seconds** to **milliseconds**, or `progress=1` shifts from "100%" to "1%", field names and types stay untouched while UIs and business workflows break severely.

Semantic changes demanding review:
- Measurement units, currencies, rounding rules;
- Timezones, calendar boundaries, timestamp precision;
- Meaning of absence: `null` vs omitted vs empty;
- Whether `status=SUCCESS` means accepted or completed;
- Sorting, cursor stability, and snapshot guarantees;
- Resource ID uniqueness scope;
- Default filters and visibility rules;
- Search eventual consistency vs read-your-writes;
- Previously immutable fields becoming mutable;
- Side-effect timing and cardinality per command;
- Authorization or data-retention policy shifts.

**Semantic compatibility** requires concrete use cases, data fixtures, acceptance tests, and business-owner sign-off. Schema diffs cannot infer what "90" means beyond documentation.

## 14. Checking Changes in Headers, Media Types, and Caching

Headers are part of the contract:
- `Authorization` and token requirements;
- `Content-Type`/`Accept`;
- `ETag`, `If-Match`, `If-None-Match`;
- `Cache-Control`/`Vary`;
- `Retry-After`;
- `Location`;
- Correlation/request IDs;
- API version headers or idempotency keys.

### 14.1. `Accept` and `Content-Type` Are Not Interchangeable

Clients send `Accept: application/json` to negotiate the response format. Request `Content-Type: application/json` declares the media type of the request body **being sent**.

Switching POST input from JSON to Protobuf-only breaks old callers with `415 Unsupported Media Type`. Dropping JSON output in favor of another media type causes `406 Not Acceptable` or parse failures depending on negotiation.

### 14.2. `Vary` and Cache Keys Cause Bugs Invisible to Spec Diffs

If responses for one URI differ by `Api-Version` or `Accept`, caches must separate variants. Changing version negotiation without updating `Vary`/cache keys can serve **v1 responses to v2 clients**.

Likewise, tenant-specific responses must never sit in shared caches lacking scope isolation. **Compatibility testing preserves security and correctness**, not merely JSON shape.

### 14.3. ETag Is Not an API Version

`ETag: "cert-demo-repr-7"` identifies a version of the **selected representation** for conditional requests, not API v7. When v2 alters representations, ensure validators isolate cleanly and `If-Match` is never repurposed as a version selector.

## 15. Errors and Reliability Are Part of the Contract

Clients handle `429` with backoff, `401` with token renewal, `409` with reconciliation, and `412` by re-fetching ETags. Altering error mappings or shapes causes bad retries, duplicate side effects, or broken user recovery.

Problem Details (`application/problem+json`) example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
X-Request-Id: req_demo_rate_1

{
  "type": "https://sandbox.api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_demo_rate_1"
}
```

Replacing `429` with `500` and omitting `Retry-After` can push legacy clients into aggressive retry loops and trigger a retry storm.

### 15.1. Checklist When Error Responses Change

- Were any legacy status codes removed?
- Do error bodies retain promised `code` and `requestId` fields?
- Does `detail` accidentally expose sensitive new internals?
- Has retryability semantics shifted?
- Is `Retry-After` still valid and parseable?
- On `504`/timeout after POST, can callers still reconcile outcome?
- Do `401`/`403`/`404` preserve existence-hiding rules?
- Does the provider emit `202` only after **durable job acceptance** per contract?

## 16. Authentication and Authorization: Never Trade Security for Compatibility

Security edits can break working clients:
- Renaming scope `courses:read` to `courses:view` without migration.
- Newly requiring mTLS or extra headers.
- Changing token issuer or audience.
- Sharply shortening token lifetimes.
- Tightening object-level authorization.
- Patching v2 while leaving a permission bypass open on v1.

Key rule: **when legacy behavior is insecure, security takes precedence even if fixing it introduces a breaking change**. Never retain vulnerabilities "for backward compatibility". Instead:
1. Document impact on legitimate clients;
2. Distinguish broken contract access from genuinely unauthorized actions;
3. Plan communication and migration matching severity;
4. Enforce equivalent security across every active API version;
5. Monitor `401`/`403` rates by version and consumer post-release.

Compatibility operates **within security boundaries**, never as an excuse to bypass authorization.

## 17. Compatibility for Async Tasks, Webhooks, and Events

Integration APIs span more than synchronous request–response. When POST returns `202 Accepted`, the contract covers:
- When work is durably accepted;
- Operation URL/ID and status lookup permissions;
- States `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELED`;
- Retry/polling cadence, retention, and expiration;
- Result/error payloads and side-effect visibility timing;
- Webhook event types, payloads, signatures, retries, and ordering;
- Idempotency and duplicate-event handling.

### 17.1. A Regression Invisible in HTTP Schemas

Suppose v1 returns `202` with an operation ID and background workers issue certificates. The candidate still returns identical `202` JSON yet:
- Queues jobs only in memory;
- Process restarts wipe active jobs;
- Client status GETs fail with 404;
- Webhooks are never fired.

**The HTTP wire contract stayed untouched while durability and business workflows broke.** Lifecycle tests must cover worker restarts, not just `202` JSON schemas.

### 17.2. Webhooks Are Contracts Too

A webhook consumer may depend on `certificate.issued` carrying:
- `eventId` for deduplication;
- Explicit `occurredAt` timezone;
- `certificateId`;
- Scoped `tenantId`;
- Signature header and verification mechanics;
- At-least-once delivery allowing duplicates;
- Retry/backoff and acknowledgment rules.

Renaming `certificate.issued` to `certificate.created` or dropping `eventId` breaks **webhook consumers** even if REST GET passes cleanly. Here the API provider acts as the **HTTP client/producer** and the receiver is the **consumer**; test both communication directions and signature security.

## 18. How Provider Contract Tests Differ from Consumer-Driven Contracts

| Test Category | Typical Owner | What It Verifies | Limitation |
| --- | --- | --- | --- |
| **Schema/static diff** | Provider or platform governance. | Structural diffs between baseline and candidate OpenAPI specs. | Misses full business semantics. |
| **Provider contract tests** | API team. | Does runtime match the spec across states? | May miss specific consumer use cases. |
| **Consumer-driven contracts (CDC)** | Consumers publish expectations; provider verifies. | Are responses/behaviors relied on by concrete consumers preserved? | Unregistered consumers are unrepresented. |
| **SDK compatibility tests** | SDK/partner integration team. | Do legacy generated/handwritten clients parse/call candidates? | Covers only tested SDKs/languages. |
| **Integration/E2E tests** | Cross-team. | Do gateway, auth, DB, cache, queue, and service cooperate cleanly? | Slower, data-heavy, cannot mirror all traffic. |
| **Canary/observability** | Operations and release owners. | Are real post-rollout failures occurring in target traffic? | Post-deploy signal; needs stop/rollback controls. |

Never rely on **one** test tier and declare "zero breaking changes possible". Each layer covers another's blind spots.

### 18.1. Consumer-Driven Contracts Are Not Provider Unit Tests

Consumer A might state: "When GETting an issued certificate, response must contain string `certificateId` and `status=ISSUED`." Consumer B might state: "When `REVOKED` occurs, I need revocation metadata or a safe fallback path." The provider verifies candidates against **registered, supported expectations**.

### 18.2. Providers Can Pass All Tests While Consumers Still Break

If the provider validates only the new v2 schema against updated mocks, every suite goes green—yet SDK v1 still reads `certificateId` and mobile apps crash on new enums. Always **replay legacy requests and execute consumer compatibility tests against provider candidates**.

## 19. Turning Consumer Expectations into Concrete Tests

Consumers should express specific interactions rather than "keep the API stable":

```gherkin
Feature: Consumer reads certificates under contract v1

  Scenario: Issued certificate includes identifier and timestamp
    Given an ISSUED certificate belonging to tenant A
    And consumer A has certificates:read permission in tenant A
    When consumer A calls GET /v1/certificates/{certificateId}
    Then HTTP status is 200
    And Content-Type is application/json
    And body.certificateId is a nonempty string
    And body.status is ISSUED
    And body.issuedAt is an ISO 8601 string
```

Preconditions such as "certificate belongs to tenant A" must be created via controlled fixtures/state setup rather than hardcoded production IDs.

### 19.1. Checking Shape Alone Is Insufficient

Strong consumer contracts capture points **actually relied upon**, including:
- Required fields;
- Enums, nullability, and formats;
- Specific statuses and error codes;
- Pagination/cursor continuation;
- Authorization denials;
- Conditional GET/ETag behavior;
- `202` operations and terminal statuses;
- Data visibility timing guarantees.

### 19.2. Do Not Overclaim CDC Results

A passing CDC means **declared expectations** passed in the tested environment/version pairing. It does not guarantee every custom client is safe. Combine CDC with consumer inventories, SDK version ranges, traffic telemetry, and support policies.

## 20. Provider Contract Tests Must Verify Valid Legacy Requests Still Work

Pseudocode example using Node.js and `assert` (illustrative, not a runnable production script):

```js
import assert from "node:assert/strict";

async function getCertificate(apiBase, token, id) {
  const response = await fetch(
    apiBase + "/v1/certificates/" + encodeURIComponent(id),
    {
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json"
      }
    }
  );
  const body = await response.json();
  return { response, body };
}

// Fixture: certificate belongs to test tenant and caller is authorized.
// Use provided test base URL/token, never production tokens.
async function testV1ProviderContract(apiBase, token, certificateId) {
  const { response, body } = await getCertificate(
    apiBase, token, certificateId
  );

  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") || "",
    /application\/json/
  );
  assert.equal(typeof body.certificateId, "string");
  assert.ok(["DRAFT", "ISSUED"].includes(body.status));
  assert.ok(
    body.issuedAt === null ||
    (typeof body.issuedAt === "string" && !Number.isNaN(Date.parse(body.issuedAt)))
  );
  assert.ok(!("id" in body) || typeof body.id === "string");
}
```

**Note:** checking timestamps with `Date.parse` here merely illustrates the concept; it does not fully validate strict ISO 8601 syntax, timezones, or business semantics. Real suites use proper JSON Schema/OpenAPI validators, managed fixtures, negative cases, and explicit preconditions.

### 20.1. Why v2 Tests Cannot Replace v1 Tests

While v1 remains supported, candidates must pass **v1 tests** even after v2 launches. v2 suites verify the new contract, not legacy client survival. Run suites for **every currently supported version**.

### 20.2. Assert Status and Postconditions, Not Just JSON

For a v1 POST, verify:
- Previously valid payloads remain accepted;
- Status `201`/`202` matches contract;
- Zero duplicate side effects;
- Timeouts/retries reconcile cleanly against the business operation;
- On `202`, the operation resource is readable per permissions through terminal state.

## 21. Request-Change Test Matrix

| Previously Valid Input | Candidate Change | Pre-Release Test | Expected Result |
| --- | --- | --- | --- |
| POST omitting `templateId` | Newly required | Replay old payload | Accepted if compatibility is still claimed |
| `limit=100` | Max lowered to 50 | GET with limit 100 | Policy/migration handled; no silent break |
| Filter `status=DRAFT` | DRAFT enum removed | GET with old filter | Supported or moved to explicit new version |
| Update with `issuedAt=null` | Null disallowed | Replay old PATCH payload | Does not fail unexpectedly against contract |
| Optional `If-Match` header | Newly required | PATCH omitting header | Assess breaking impact vs security/concurrency policy |
| `application/json` body | Vendor media type only | Replay legacy JSON POST | No unexpected 415 outside announced migration |
| URI `/v1/certificates/{id}` | Route renamed | GET legacy URI | Route preserved or semantics-safe redirect/migration |
| Legacy query param | Parameter renamed | Call legacy query | Filter never silently ignored returning wrong data |
| `Idempotency-Key` per v1 rules | Scope/TTL changed | Retry same intent | No duplicate side effects violating contract |
| `certificates:read` token | Scope renamed | GET with legacy authorized client | Grant transition plan; no security bypass |

### 21.1. Distinguish Expected Error Responses from Unexpected Failures

In negative tests, a request **designed to return 403** passes when the candidate returns 403. Never classify all 4xx responses as test failures; evaluate against **expected outcomes**. Conversely, an unexpectedly rejected valid request indicates a breaking or auth regression.

## 22. Response-Change Test Matrix

| Legacy Consumer Expectation | Candidate Change | Required Test |
| --- | --- | --- |
| `certificateId` always present | Renamed to `id` | Required-field and SDK decode tests |
| `status` only DRAFT, ISSUED | Added REVOKED | Exhaustive switch and unknown-enum fallback tests |
| `issuedAt` string/null | Changed to integer | Type/format and semantic value assertions |
| Nullable `downloadUrl` | Field removed | UI download/placeholder tests |
| 200 with JSON body | 204 no content | Parser and status handling tests |
| `application/json` content type | Vendor media type | Accept/Content-Type negotiation tests |
| Collection sorted `issuedAt DESC` | Default sort changed | Stable ordering and pagination tests |
| Opaque `nextCursor` | Non-URL-safe characters | Query encoding and cursor continuity tests |
| `ETag` and 304 | Validator removed | Conditional GET and cache correctness tests |
| Error `code=RATE_LIMITED` | Code/body changed | Retry/backoff mapping tests |
| `202` with operation ID | Status URL removed | End-to-end polling to terminal completion |
| Tenant A records only | Cache leaks tenant B | Release-blocking security E2E isolation tests |

### 22.1. Test Real Runtime Responses, Not Mocks Alone

Mocks can conform cleanly to the candidate schema while real servers suffer from:
- Serializers stripping null fields;
- Gateways altering content types;
- Caches returning stale representations;
- DB mappers writing legacy fields;
- Modified auth middleware;
- Workers returning nonexistent operations;
- Error handlers skipping `application/problem+json`.

Run runtime contract tests in authorized isolated environments using production-representative synthetic data.

## 23. Criteria for Assessing Breaking Change Severity

Base triage matrices on:

| Criterion | Question | Example |
| --- | --- | --- |
| **Contract guarantee** | Does it break an explicit promise? | Removing a required field |
| **Consumer reach** | How many active clients rely on it? | Released mobile SDK v1 |
| **Business severity** | What breaks in practice? | Duplicate certificates, wrong money, data leaks |
| **Detectability** | Loud failure or silent corruption? | Parse crash vs wrong timezone |
| **Recoverability** | Can clients mitigate easily? | SDK upgrade vs data backfill |
| **Security/privacy** | Does it breach isolation or expose data? | Tenant-less cache key |
| **Version scope** | Affects v1 globally or v2 opt-in only? | Mutating v1 paths in place |
| **Operational evidence** | Are telemetry and contract suites complete? | Unrun month-end batch job |

### 23.1. Distinguish Severity from Compatibility Classification

A proven breaking change affecting few consumers is still **breaking**. Small reach adjusts **priority and migration planning**, without turning a breaking change into compatible.

### 23.2. Prioritizing Silent Corruption

"App crashes due to missing field" surfaces quickly; "app parses cleanly while misinterpreting values" hides in production. Dates, money, units, permissions, and ordering demand explicit **business assertions**.

## 24. Release Pipeline: From Spec Diff to Release Decision

Typical pipeline flow:

```mermaid
flowchart TD
    A[Pull Request / Change Proposal] --> B[Select exact deployed baseline version]
    B --> C[Lint and validate OpenAPI candidate]
    C --> D[Static diff + policy classification]
    D --> E{Breaking or unknown?}
    E -->|Yes| F[Contract owner review + consumer impact]
    E -->|No| G[Provider contract tests]
    F --> H{Version, migration, or approved exception?}
    H -->|No| X[Block merge/release]
    H -->|Yes| G
    G --> I[Consumer-driven + SDK compatibility]
    I --> J[Integration tests: gateway auth DB cache]
    J --> K[Security + async + reliability checks]
    K --> L{All gates pass?}
    L -->|No| X
    L -->|Yes| M[Canary / controlled rollout]
    M --> N[Monitor metrics, stop/rollback criteria]
    N --> O[Release + changelog + migration docs]
```

Not every team starts with full automation. Still, **changing public APIs without baselines, diffs, tests, and impact sign-off** is technical risk that should shrink steadily.

### 24.1. Catch Issues at Pull Request Time

Whenever a PR edits OpenAPI:
- Validate YAML/JSON and resolve `$ref`.
- Lint conventions: operation IDs, error schemas, security schemes, examples.
- Diff against the deployed baseline.
- Annotate findings directly on the PR.
- Require authors to explain the **business intent** of changes.
- Request review from provider, SDK/consumer, and security owners as needed.

**Never let production release candidates be the first time breaking checks run.**

## 25. CI Compatibility Gate Pseudocode

Below is an **illustrative YAML workflow sketch**. Script names, paths, and tools must be implemented per organization; it is not ready-to-run config and this lesson **runs no commands**.

```yaml
name: api-contract-compatibility
on:
  pull_request:
    paths:
      - "api/openapi.yaml"
      - "api/contract-tests/**"

jobs:
  compatibility:
    runs-on: isolated-test-runner
    steps:
      - name: Checkout candidate
        run: checkout-candidate-code

      - name: Fetch released baseline
        run: fetch-pinned-contract-baseline

      - name: Validate OpenAPI
        run: validate-openapi-candidate

      - name: Static compatibility diff
        run: generate-api-diff-report

      - name: Evaluate release policy
        run: evaluate-breaking-change-policy

      - name: Test provider contract
        run: provider-contract-tests-in-isolated-env

      - name: Verify consumer contracts
        run: verify-supported-consumer-contracts

      - name: Test security and operational semantics
        run: integration-security-reliability-tests

      - name: Publish redacted report
        run: publish-contract-evidence
```

`runs-on: isolated-test-runner` is an **illustrative runner label**, and the `run` values are placeholder step names rather than copy-paste shell commands. They illustrate **ordering and separation of responsibilities**.

### 25.1. Evidence CI Should Emit

```json
{
  "contractId": "certificate-api/v1",
  "baseline": "deployed-release-1.18.0",
  "candidate": "candidate-build-1.19.0",
  "openApiValidation": "PASS",
  "schemaDiff": {
    "breaking": 2,
    "potentiallyBreaking": 1,
    "compatible": 4
  },
  "providerTests": "PASS",
  "consumerTests": "FAIL",
  "securityTests": "PASS",
  "releaseGate": "BLOCKED",
  "reason": "v1 required response field certificateId removed"
}
```

Numbers here are **illustrative**, not real test runs. Even when provider tests PASS, if consumer tests FAIL, the **release gate blocks** per policy.

## 26. When Are Exceptions Allowed for Breaking Changes?

Unavoidable breaking changes occur when:
- Patching critical security vulnerabilities;
- Halting unsafe behavior;
- Complying with legal/regulatory mandates;
- Retiring versions whose deprecation/sunset window ended;
- All active consumers signed a migration plan and verified readiness.

However, "the diff flagged breaking yet the new code works" is **never a valid waiver reason**.

Exception records should include:
1. Specific rule and diff finding;
2. Affected versions and operations;
3. Consumer inventory and usage scope;
4. Security and business risk analysis;
5. Migration/deprecation plan or emergency rationale;
6. Accountable approver;
7. Exception expiration date;
8. CDC/E2E evidence;
9. Monitoring and rollback plan;
10. Final decision linked to issue/change request.

### 26.1. Never Whitelist an Entire Rule Class

If a tool flags "removed required field" once as a false positive and the team suppresses that entire rule globally, future legitimate removals slip through silently. Exceptions must be **narrowly scoped** to specific operations/properties/versions and carry expiration dates.

## 27. Skewed Test Data and Environments Mislead Conclusions

Contract tests seeded only with `cert_demo_1` in one small tenant miss:
- Large tenants with many records;
- Newly revoked certificates;
- Unissued certificates with `issuedAt=null`;
- Batches mixing authorized and unauthorized items;
- Multi-page pagination;
- Expiring tokens;
- Stale caches;
- Concurrent `PATCH`/`If-Match`;
- POST retries after timeout;
- Unfinished or FAILED async jobs.

### 27.1. Minimal Business-Driven Fixture Set

| Fixture | Purpose |
| --- | --- |
| `cert_draft` | Nullable fields, DRAFT behavior |
| `cert_issued` | Timestamp and download link present |
| `cert_revoked` | New enum/semantics, client fallback |
| `cert_deleted` | 404/410 per contract and privacy rules |
| Distinct Tenant A/B | Object/tenant authorization |
| Expired/wrong-audience token | 401 authentication |
| Valid token missing scope | 403 authorization |
| Multi-page collection | Cursor, filter, and sorting |
| Accepted POST, lost response | Idempotency/outcome reconciliation |
| Failing worker job and retry | Async terminal state and error schema |

Use **approved synthetic/anonymized data**; keep production PII and real secrets out of CI.

### 27.2. Mocks and Real Environments Answer Different Questions

Mocks verify the consumer understands **expected contracts**. Provider integration tests verify the **real server** upholds them. Run both whenever feasible; green mocks paired with a broken server guarantee nothing.

## 28. Tenant Isolation and Security Regressions Must Block Releases

A change might look schema-compatible—or even widen schemas—while **broadening data exposure illegally**:
- Cache keyed only on `/v1/certificates?limit=20`, ignoring tenant;
- Refactored v1 route bypassing authorization middleware;
- New projection leaking internal fields;
- Bulk endpoints skipping per-item permission checks;
- Gateway enforcing scopes on v2 while v1 skips them;
- Trusting client-supplied `X-Tenant-Id`.

### 28.1. Negative Security Contract

```gherkin
Given tenant A owns certificate A
And tenant B owns certificate B
When client A calls GET on certificate B using its known ID
Then the API returns no tenant B data
And status/error reveals nothing violating visibility policy
And all supported versions enforce identical behavior
```

Returning 200 containing tenant B's record is **not a compatibility warning you can waive for speed**; halt and patch the authorization defect.

## 29. Deployment Ordering: Avoid "Released Schema Before Adapter" Failures

Even with cleanly designed v2 APIs, out-of-order rollouts fail when:
- Gateways still route traffic to old instances;
- DB schemas lack columns new handlers already read;
- Worker queues contain legacy events;
- Caches hold old representations;
- v2 SDKs request tokens whose scopes are not provisioned yet;
- New replicas emit v2 while sibling replicas emit v1.

### 29.1. Expand–Migrate–Contract Pattern

A safe cycle for storage/event changes:
1. **Expand:** support reading both old and new schemas/fields; keep legacy fields intact.
2. **Deploy compatibility adapters:** v1/v2 adapters, handling versioned messages and legacy rows.
3. **Controlled migrate/backfill:** reconcile data without breaking backward reads.
4. **Roll out new consumers:** canary and monitor.
5. **Contract:** remove legacy paths only after support expires and telemetry confirms zero active users.

This does not guarantee zero downtime universally, yet sharply reduces client/server version skew outages.

### 29.2. Code Rollback Does Not Roll Back Persisted Data

When v2 writes state that v1 cannot interpret, rolling back the binary to v1 breaks reads. Release plans must verify **legacy compatibility with newly written rows**, bidirectional data migration, and recovery for committed side effects. Certificate issuance or payment POSTs cannot simply be "undone" by redeploying.

## 30. Canary Releases and Post-Gate Telemetry

Not every defect surfaces pre-deploy. Controlled rollouts limit blast radius:
- Canary v2 strictly to opted-in consumers;
- Never force v1 clients silently onto v2;
- Track status codes, errors, p95/p99 latency, goodput, and validation failures;
- Log the **resolved** version at gateway/service, not raw path strings alone;
- Track cache hits, authorization denials, and rate limits;
- Track async job acceptance separately from terminal completion;
- Define explicit stop/rollback thresholds and decision owners.

### 30.1. Avoid Live Shadow/Mirroring on POST Requests

Limited GET shadowing can compare outputs when privacy and side-effect safety hold. Never mirror issuance or payment POSTs to candidates just to compare responses if doing so triggers **duplicate business effects**. Use synthetic loads, dry-run modes, or isolated staging environments.

### 30.2. Illustrative Rollout Guardrails

| Metric | Example Rollout Rule | Note |
| --- | --- | --- |
| Breaking contract findings | 0 unapproved | Never average away via total pass rate |
| Consumer verification | Supported consumers pass or hold approved plan | Requires accurate version inventory |
| Unauthorized data exposure | 0 tolerated | Immediate blocker |
| Error rate | Within approved budget | Segmented by route/version |
| p95/p99 latency | Within candidate budget | Measured under representative traffic |
| New enum/shape decode failures | No spike on legacy clients | Derived from reliable telemetry |
| Duplicate side effects | 0 unintended actions | Check POST/retry/async |
| Job backlog/completion | Meets published SLO | Fast 202s never replace completion |

Organizations set exact thresholds per SLO and risk appetite; never treat this table as a **universal standard**.

## 31. Case Study: Catching Breaking Changes in the Certificate API

**Context:** A learning platform serves three consumers:
- Mobile app widely deployed and slow to upgrade all users;
- Partner LMS running nightly/month-end batch syncs;
- Provider-controlled web portal.

API v1:
- `GET /v1/certificates/{certificateId}` returns `certificateId`, `status` in DRAFT/ISSUED, and string-or-null `issuedAt`.
- `GET /v1/certificates` paginates by cursor, default sort `issuedAt DESC` with stable tie-breaker.
- `POST /v1/certificate-requests` accepts `completionAttemptId` and optional `templateId`.
- `202 Accepted` returns `operationId` and status URL.
- Operations carry idempotency keys and tenant scope.
- Detail GET requires `certificates:read` scope and object permissions.

The team prepares a release candidate proposing:
1. Rename `certificateId` → `id` in v1.
2. Add `REVOKED` status.
3. Change `issuedAt` from ISO string to epoch milliseconds.
4. Require `templateId` on POST.
5. Change `GET collection` default sort from `issuedAt DESC` to `updatedAt DESC`.
6. Remove `Retry-After` from 429.
7. Add optional `verificationUrl` to detail GET.
8. Reduce DB queries by caching responses by URL while **forgetting tenant**.
9. Back `202` jobs with an in-memory queue instead of a durable queue.
10. Add `GET /v2/certificates/{id}` for the new representation.

### 31.1. Impact Matrix Analysis

| # | Change | Initial Classification | Rationale | Evidence Needed |
| ---: | --- | --- | --- | --- |
| 1 | Rename `certificateId` in v1 | **Breaking** | Clients read required legacy field. | OpenAPI diff, SDK v1, CDC. |
| 2 | Add REVOKED to enum | **Potentially breaking** | Exhaustive switches may crash. | SDK decoding and semantic cases. |
| 3 | Timestamp changed to number | **Breaking** | Changes wire type and time semantics. | Diff, parsing and business assertions. |
| 4 | Require `templateId` in request | **Breaking** | Previously valid payloads now fail. | Legacy POST replay, provider tests. |
| 5 | Default sort changed | **Potentially breaking** | Cursor/consumer consistency degrades. | Multi-page E2E tests. |
| 6 | Remove `Retry-After` | **Potentially breaking** | Clients rely on backoff guidance. | Error contract and retry tests. |
| 7 | Add optional output field | **Conditionally compatible** | Tolerant clients ignore; strict decoders break. | CDC and SDK tests. |
| 8 | Tenant-unaware caching | **Security regression: BLOCK** | Cross-tenant data exposure. | Cache-isolation E2E tests. |
| 9 | Non-durable job queue | **Reliability regression: BLOCK** | Accepted jobs vanish on restart. | Restart/recovery tests. |
| 10 | Add separate v2 route | **Usually compatible for v1** | Safe if v1 stays unchanged and v2 is opt-in. | v1+v2 contracts, routing, auth, telemetry. |

Never use an aggregate score to "offset" a data leak with other compatible changes.

### 31.2. What OpenAPI Diff Catches

- Items 1, 3, and 4 when specs reflect code accurately.
- Items 2 and 7 depending on tool rules.
- Item 6 if `Retry-After` is declared in OpenAPI headers.
- Item 10 as a new path, normally non-breaking.

However, **items 5, 8, and 9** go unseen in static schemas without behavioral tests covering sorting, authorization/caching, and durability.

### 31.3. Release Decision

Do not ship the candidate silently into v1:
- Keep `certificateId` and the ISO timestamp shape in v1.
- Handle `REVOKED` in v1 per published behavior or isolate it in v2 if legacy clients cannot safely parse it.
- Keep `templateId` optional for valid v1 requests.
- Keep default v1 sorting or require explicit sort during migration.
- Preserve 429 error contracts and retry guidance.
- Fix cache keying/partitioning alongside authorization.
- Return 202 only after durable job persistence per contract.
- Publish v2 for genuine breaking changes alongside SDKs and migration docs.
- Re-verify all gates prior to v2 canary rollout.

## 32. Practical Exercise: Designing a Breaking-Change Release Gate

**Prompt:** You are reviewing an API team PR updating Certificate OpenAPI specs and serializers; unit tests pass in CI. Assemble **evidence sufficient for a release decision**, not merely an informal sense that "it looks okay".

### 32.1. Tasks

1. Select the **deployed baseline** rather than an arbitrary file on main; record its version/hash.
2. List supported consumers, SDK versions, and critical workflows.
3. Build an endpoint/method/schema/status/auth matrix for v1.
4. Run or simulate static diffs covering all **10 changes** from the case study.
5. Classify each as **compatible / potentially breaking / breaking / unknown** with rationale.
6. Identify three changes affecting **business semantics** that schema diffs cannot reliably detect.
7. Write provider contract tests for v1 GET covering ISSUED, DRAFT, and REVOKED.
8. Write CDC expectations for a legacy SDK requiring `certificateId` and ISO timestamps.
9. Test POST omitting `templateId` per v1 contract.
10. Test two-page collection GET verifying deterministic sorting.
11. Seed Tenant A/B fixtures confirming cache hits never cross tenants.
12. Verify `202` POST jobs survive worker/process restarts.
13. Verify POST retries sharing an idempotency key create zero duplicates.
14. Verify `429` retains legacy error semantics and retry headers where promised.
15. Draft v2 OpenAPI docs detailing field-level breaking changes.
16. Define CI release gates and time-bounded exception policies with owners.
17. Design opt-in v2 canary, stop conditions, and rollback steps.
18. Draft migration notes for mobile and partner batch teams, covering infrequent callers.
19. Document suite limitations: unregistered consumers or uncovered feature flags.
20. Issue an evidence-backed **GO / NO-GO** decision.

### 32.2. Guided Solution Outline

- **NO-GO** on the candidate due to v1 field removal, v1 timestamp shift, tightened POST validation, tenant cache leakage, and lost job durability.
- **GO** for separate v2 development only after preserving v1, fixing security/reliability regressions, and passing all gates.
- Combine OpenAPI diff for fields/types/requiredness, CDC/SDK tests for enums and strict deserializers, and E2E suites for sorting/cursors/tenants/caches/queues.
- Pin the gate to the *real deployed baseline*; disallow changing baselines to hide findings.
- Security defects like cross-tenant leaks **cannot be waived** even if "v2 has few users yet".

### 32.3. Sample Release Decision Record

```yaml
release_decision:
  service: INTEGRATION_API_FUNDAMENTALS
  contract: certificate-api/v1
  baseline: pinned-deployed-v1
  candidate: example-candidate-release
  decision: NO_GO
  blockers:
    - removed_required_response_field
    - changed_response_timestamp_type
    - newly_required_request_field
    - cross_tenant_cache_exposure
    - non_durable_accepted_jobs
  required_actions:
    - preserve_v1_contract
    - publish_v2_contract_with_migration_guide
    - fix_authorization_aware_cache
    - restore_durable_job_acceptance
    - rerun_provider_consumer_and_e2e_tests
  waiver:
    approved: false
  notes:
    - All values are illustrative.
```

## 33. Given–When–Then Acceptance Criteria

### AC-01 — Baseline Derived from Released Contract

```gherkin
Given the provider supports certificate-api v1 in production
When a PR modifies an operation under v1
Then compatibility diff compares against the pinned released v1 baseline
And never compares solely against an undeployed main branch
```

### AC-02 — Never Silently Remove Required Response Fields

```gherkin
Given GET v1 specifies certificateId as a required response property
When the candidate omits certificateId and returns only id
Then static diff or contract tests detect a breaking change
And the release gate refuses to mark the candidate v1-compatible
```

### AC-03 — Newly Required Request Fields Flagged

```gherkin
Given POST v1 permits omitting templateId
When the candidate makes templateId required
Then replaying valid legacy v1 payloads exposes the regression
And the candidate is blocked or moved to a new contract version
```

### AC-04 — Expanded Output Enums Tested Against Legacy Clients

```gherkin
Given SDK v1 only handles DRAFT and ISSUED
When the server can return REVOKED
Then consumer compatibility tests evaluate the unknown-enum path
And expanding output enums is never assumed safe by default
```

### AC-05 — Output Nullability Not Quietly Loosened

```gherkin
Given v1 guarantees status is never null
When a candidate code path can emit status as null
Then schema/provider contract tests detect the contract breach
And release is blocked even though the payload parses as valid JSON
```

### AC-06 — Timestamp Type Changes Blocked

```gherkin
Given v1 consumers parse issuedAt as an ISO 8601 string or null
When the candidate returns epoch integers on the same route
Then tests catch both type and semantic incompatibility
And the provider preserves v1 format or ships a clear migration path
```

### AC-07 — Monetary and Measurement Units Preserved

```gherkin
Given the API reports amount in documented currency units
When new code alters the unit while keeping a numeric type
Then business-contract tests verify units and rounding against the baseline
And checks do not rely solely on schema diffs
```

### AC-08 — Never Treat 202 as Terminal Creation Success

```gherkin
Given v1 POST previously returned 201 upon certificate issuance
When the candidate switches to 202 Accepted
Then behavioral compatibility tests flag the shift in completion semantics
And legacy clients are never forced to interpret 202 as 201 without migration
```

### AC-09 — Errors Retain Retry Guidance

```gherkin
Given consumers rely on 429 and Retry-After per contract
When a candidate updates the rate-limit error response
Then tests verify status, problem code, and supported retry headers
And responses are never marked compatible merely for returning any 4xx
```

### AC-10 — Content Negotiation Preserved

```gherkin
Given a v1 client sends Accept application/json
When the candidate shifts output exclusively to a v2 media type
Then tests detect 406 or unexpected payload formatting
And versioning/migration is required where needed
```

### AC-11 — Error Contract Extensions Protected

```gherkin
Given legacy SDKs read code and requestId in problem responses
When the candidate refactors error schemas
Then provider/consumer tests verify committed extension fields
And automated error handling is not silently degraded
```

### AC-12 — Collection Sorting Respects Policy

```gherkin
Given v1 declares issuedAt DESC sorting with a stable tie-breaker
When the candidate changes default sorting
Then pagination tests catch ordering shifts or duplicated/skipped items
And an explicit contract decision is required pre-release
```

### AC-13 — Cursors Preserve Filters and Tenant Scope

```gherkin
Given a v1 client traverses multiple pages within tenant A
When the candidate modifies cursor encoding or scoping
Then end-to-end tests verify pagination continuity
And cursors cannot access resources outside tenant A
```

### AC-14 — Authentication Preserved for Supported Clients

```gherkin
Given supported clients hold tokens with valid issuer, audience, and scopes
When the candidate updates auth verification
Then provider tests confirm valid traffic continues working per policy
And credential checks are never weakened to fake compatibility
```

### AC-15 — Authorization Enforced Across All Legacy Versions

```gherkin
Given caller A lacks permission to read tenant B certificates
When caller A tries GET across both v1 and v2
Then every supported version denies or hides the resource per policy
And no version adapter bypasses authorization
```

### AC-16 — Caches Isolate Identity and Tenant

```gherkin
Given a cache already holds a response for tenant A
When tenant B GETs the identical path and query
Then the API never returns tenant A's payload
And cache/invalidation policies respect permissions and freshness
```

### AC-17 — Provider Tests Target Real Runtimes

```gherkin
Given candidate OpenAPI specs and mocks validate cleanly
When provider contract tests invoke the candidate runtime in isolation
Then real responses pass status, header, and schema assertions
And passing mocks never substitute for runtime verification
```

### AC-18 — Legacy SDK Consumer Contracts Enforced

```gherkin
Given consumers published expectations for certificateId and issuedAt
When a provider candidate is built
Then CDC verification runs before release
And consumer failures block or gate the release decision
```

### AC-19 — Infrequent Consumers Accounted For

```gherkin
Given a partner integrates only at month-end
When the team plans to sunset v1
Then inventory and observation windows span rare batch schedules
And zero RPS on a single day is never treated as proof of zero users
```

### AC-20 — 202 Requires Durable Job Acceptance

```gherkin
Given POST returns 202 with an operationId
When workers or processes restart right after the response
Then the job remains recoverable and reconcilable per contract
And accepted tasks never vanish from volatile memory queues
```

### AC-21 — Retries Never Duplicate Business Actions

```gherkin
Given POST with idempotency key K created operation O
And the response was lost in transit
When the client retries the same intent within supported scope and TTL
Then the provider returns or links the original outcome per contract
And creates no unintended second certificate
```

### AC-22 — Webhook Events Remain Compatible

```gherkin
Given consumers subscribe to certificate.issued carrying eventId
When the provider edits event types or payloads
Then webhook contract tests verify schema compatibility and dedup keys
And breaking event changes are blocked even when REST GET passes
```

### AC-23 — CI Gates Never Ignore Unknown Findings

```gherkin
Given static diff flags unknown or potentially breaking items
When the PR is evaluated
Then reviewers assess business impact and consumer evidence
And unknown findings are never auto-classified as compatible
```

### AC-24 — Exceptions Are Scoped and Time-Bounded

```gherkin
Given a release requires an approved breaking-change waiver
When owners request sign-off
Then the waiver specifies version, operation, consumer impact, owner, and expiry
And never disables whole rule classes globally
```

### AC-25 — Release Gates Enforce Both Security and Performance

```gherkin
Given provider tests pass yet security E2E exposes cross-tenant leaks
When the pipeline computes release eligibility
Then the gate returns BLOCKED
And fast latency or clean schemas never offset security failures
```

### AC-26 — Rollback Plans Cover New Data State

```gherkin
Given a candidate writes a new business state unfamiliar to older code
When release engineers prepare rollback procedures
Then plans verify old/new state readability and committed data handling
And binary rollback is never assumed to roll back business side effects
```

### AC-27 — v2 Canaries Never Force v1 Clients Onto v2

```gherkin
Given v2 is canary-enabled for opted-in consumers
When the gateway routes a slice of traffic to v2
Then v1 requests still receive the v1 contract
And resolved version telemetry is recorded
```

### AC-28 — Reports Include Reproducible Evidence

```gherkin
Given a release candidate completes compatibility suites
When reviewers inspect the outcome
Then pinned baseline, candidate build, tool/rule versions, tests, and findings are documented
And GO/NO_GO carries an owner and documented limits
```

## 34. Common Misconceptions

| Misconception | Why It Fails | How to Fix It |
| --- | --- | --- |
| "Green unit tests mean zero breaking changes." | Unit tests only test mocked or local assumptions. | Add schema diffs + CDC + E2E + business assertions. |
| "OpenAPI lint passing guarantees compatibility." | Linting checks syntax, not compatibility with deployed baselines. | Pin the deployed baseline and diff against it. |
| "Diffing against main is enough." | `main` may contain unreleased changes. | Compare against deployed production contracts. |
| "One diff tool finds every breaking change." | Tools miss runtime semantics and infrastructure behavior. | Review business semantics and run behavioral tests. |
| "Adding output fields is always non-breaking." | Strict parsers reject unexpected properties. | Check unknown-field rules and SDK decoders. |
| "Expanding output enums is always safe." | Exhaustive switches can crash at runtime. | Use CDC and enum fallbacks where designed. |
| "Adding required output fields is breaking." | Usually strengthens guarantees if semantics stay intact. | Evaluate directionally for providers vs consumers. |
| "Making request fields required is harmless." | Legacy payloads suddenly fail validation. | Keep optional or introduce a new version. |
| "Nullability doesn't matter." | Clients often dereference fields assuming non-null. | Test omitted, null, and empty separately. |
| "Same JSON type means same business behavior." | Units, timezones, and defaults can drift. | Add semantic contract tests. |
| "Testing HTTP 200 is enough." | Errors, retries, and auth belong to the contract too. | Test 401/403/404/409/412/429/5xx. |
| "202 is just a faster 201." | Accepted differs fundamentally from completed. | Test full async lifecycle and terminal states. |
| "ETag is an API version." | ETag identifies representation revisions for caching/concurrency. | Separate API versioning from ETag validators. |
| "Changing default sort won't hurt anyone." | Pagination and sync clients duplicate or skip rows. | Test ordering, cursors, and tie boundaries. |
| "Raising timeouts fixes latency regressions." | Masks overload and exhausts connection pools. | Measure bottlenecks and uphold SLOs. |
| "Passing provider contract tests guarantees all clients work." | Provider tests miss uncaptured client assumptions. | Use CDC alongside consumer inventories. |
| "Passing CDC makes releases completely safe." | Unregistered clients and rare batch jobs stay uncovered. | Pair with telemetry, SDK suites, and migration plans. |
| "Faster cache hits prove a good change." | Caches can serve stale or cross-tenant records. | Enforce security/correctness gates. |
| "Keeping v1 handlers untouched guarantees v1." | Shared gateways, DBs, caches, and services also mutate. | Run full E2E checks across supported versions. |
| "Rolling back code restores prior data." | Persisted rows and external side effects remain. | Use expand–contract and data rollback plans. |
| "We can mirror live POSTs to compare v1 and v2." | Duplicates real side effects. | Use isolated or dry-run environments. |
| "Renaming OAuth scopes is purely internal." | Clients carrying existing grants start failing with 403. | Plan security-aware migrations. |
| "Insecure v1 holes must stay for compatibility." | Violates security and privacy obligations. | Patch promptly with structured client transition. |
| "Zero v1 RPS today means safe to sunset." | Infrequent batch/offline jobs haven't fired yet. | Observe across full business cycles. |
| "Doc-only edits need no testing." | Docs, schemas, and code drift easily. | Validate contract examples and review diffs. |
| "One flag ignoring all breaking rules is convenient." | Disables contract governance completely. | Enforce narrow, expiring exceptions. |
| "Adding v2 makes everything automatically non-breaking." | v1 can break indirectly through shared dependencies. | Verify every active version together. |

## 35. Pre-Release Review Checklist

- [ ] Pinned the **deployed baseline** version with exact hash/release tag.
- [ ] Candidate OpenAPI spec matches code slated for release.
- [ ] OpenAPI YAML/JSON validates cleanly with `$ref` resolved.
- [ ] Diff tool and ruleset versions recorded for reproducibility.
- [ ] Diff covers routes, methods, paths, query/headers, requiredness, types, nullability, enums, and constraints.
- [ ] Assessed changes to `Content-Type`, `Accept`, and media types.
- [ ] Checked 2xx/4xx/5xx statuses, error codes, Problem Details shapes, and `Retry-After`.
- [ ] Checked `Location`, `ETag`, `If-Match`, cache directives, and `Vary`.
- [ ] Reviewed defaults, sorting, filters, pagination, and cursor continuity.
- [ ] Reviewed units, currencies, timezones, precision, and implicit domain semantics.
- [ ] Audited authn, issuer/audience/scopes, and tenant/object authorization.
- [ ] Confirmed all active versions preserve equivalent access boundaries and privacy rules.
- [ ] Verified cache key partitioning prevents cross-tenant or cross-version leaks.
- [ ] Executed provider contract tests against the candidate runtime, not mocks alone.
- [ ] Executed consumer-driven contracts for critical registered consumers.
- [ ] Executed SDK compatibility tests across supported published releases.
- [ ] Replayed valid legacy requests including empty/null/default edge cases.
- [ ] Executed negative tests for bad inputs, wrong tokens, cross-tenant IDs, and missing scopes.
- [ ] Verified valid and error response statuses and Problem Details schemas.
- [ ] Verified POST retries, idempotency, timeouts, and zero duplicate side effects.
- [ ] Verified `202` acceptance → existing operation lookup → terminal outcome.
- [ ] Verified webhook/event schemas, signatures, duplicate deliveries, and versions where applicable.
- [ ] Verified state transitions, read-after-write, and ETag concurrency per contract.
- [ ] Used representative synthetic fixtures: DRAFT/ISSUED/REVOKED, Tenant A/B, multi-page lists.
- [ ] Built compatibility adapters or explicit new versions for breaking transitions.
- [ ] Published changelogs/migration guides detailing per-field/operation impact and before/after examples.
- [ ] Maintained consumer owner inventories, SDK ranges, and infrequent batch/offline client tracking.
- [ ] Refused to base sunset decisions solely on short-term RPS.
- [ ] Configured explicit CI release gates blocking unapproved breaking or unverified changes.
- [ ] Scoped approved exceptions with owners, expiration dates, and risk analysis.
- [ ] Never traded security/privacy invariants for backward compatibility or performance.
- [ ] Planned expand–migrate–contract sequences for storage and event evolution.
- [ ] Prepared canary/rollback plans accounting for side effects and new data states.
- [ ] Instrumented telemetry by API version, route, status, goodput, latency, auth errors, and job completion.
- [ ] Ensured reproducibility across baseline/candidate specs, fixtures, config, tool versions, and results.
- [ ] Defined GO/NO-GO criteria, owners, and release-blocking triggers.
- [ ] Professional Content QA/refactoring occurs in the next workflow phase rather than treating initial authoring as formal academic QA certification.

**Takeaway:** **Catching breaking changes before release** demands far more than comparing JSON shapes or OpenAPI files. Anchor on the **deployed baseline**, test **both request and response directions**, verify **HTTP and domain semantics**, combine **provider runtime suites, consumer contracts, and SDK/E2E tests**, validate security, caching, retries, async durability, and storage transitions, and enforce **owned release gates**. Genuine breaking changes belong outside legacy contracts behind versioned adapters, controlled migrations, or rigorously approved waivers. Reliable releases **keep supported consumers running**, leak zero data, trigger zero duplicate side effects, and remain observable, recoverable, and evolvable.

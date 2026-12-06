# Detecting Breaking Changes with Tooling and Behavioral Tests

## 1. A Small Server Change Can Break Running Clients

A mobile app reads orders through a REST API:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <dummy-access-token>
Accept: application/json
```

Contract and response prior to deployment:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord-123-v8"

{"id":"ord-123","status":"CONFIRMED","totalMinor":125000,"currency":"VND"}
```

The development team renames `totalMinor` to `amountMinor` without notice. The API still returns `200` and valid JSON, yet a client reading `order.totalMinor` receives a missing value. Other changes can also break clients:

- Turning an optional **request** field into required.
- Changing `201 Created` to `202 Accepted` when clients expect the resource to exist immediately.
- Adding enum status `ON_HOLD` that clients with exhaustive switches fail to handle.
- Requiring a new `orders:write` scope on an endpoint that previously required only `orders:read`.
- Changing default sort/pagination even while the OpenAPI schema stays unchanged.

This topic belongs to the **API Evolution** chapter of module **INTEGRATION_API_REST**: resource/URI REST design, methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and Java/Spring testing.

**Objective:** learn how to determine "breaking" *for whom*, use OpenAPI diffing tools to block risky changes, supplement specs with contract/integration tests for behaviors specs cannot express, and design safe change paths.

## 2. Clarify Compatibility Dimensions Before Diffing

There is no absolute notion of "breaking" without specifying **which client version, communication channel, and committed behavior** are being protected.

| Dimension | Question to ask | Example |
| --- | --- | --- |
| **Backward compatibility** with current clients | Do released clients keep working against the new server? | Does an old app reading `totalMinor` still work? |
| **Forward compatibility** of clients | Can current clients process future server responses containing new data? | Do apps ignore unknown fields and safely handle unknown enums? |
| **Request compatibility** | Are previously valid requests still accepted by the new server? | Was `couponCode` previously optional and now required? |
| **Response compatibility** | Does the new response preserve guarantees clients rely on? | Fields/formats, HTTP status, headers, media types |
| **Behavioral compatibility** | Do operation meanings and observable effects stay intact? | Keyed POST idempotency, page order, post-commit state |
| **Security compatibility** | Do existing client auth and permission flows keep working? | Do legacy tokens still satisfy new scope policies? |

When providers deploy ahead of clients, the primary rule is that **the new server continues serving supported clients**. With multi-version SDKs, maintain a matrix of API versions, client types, features, and support windows. Never assume "unchanged URI" guarantees compatibility.

### 2.1. Distinguish Contract Changes from Implementation Changes

A code change may leave the observable contract **unchanged** (optimizing a DB query). Conversely, changing only a gateway config, authorization policy, or default sort rule can **break** clients even when the OpenAPI YAML does not change.

Name the two baselines being compared:

```text
BASELINE: contract of the release currently serving protected clients
CANDIDATE: contract proposed for deployment

static_diff(BASELINE, CANDIDATE)
  + behavior_tests(CANDIDATE, expected_old_contract)
  + evidence_from_real_consumers
  -> release decision
```

Draw the baseline from **the actually deployed release** (a release artifact or approved spec), not merely the main branch; if main contains undeployed commits, diffs produce misleading results. When APIs vary by tenant, feature flag, or deployment region, select the matching baseline.

### 2.2. Conservatism of Contracts

Adding response fields is generally safe for tolerant clients, yet breaks clients enforcing `additionalProperties: false`. Dropping an "optional" field can still break consumers that rely on it. Therefore, combine **static rules, consumer contracts, and behavioral tests** rather than inspecting `required` alone.

## 3. Matrix for Identifying Potentially Breaking Changes

### 3.1. Resources, Methods, URIs, and Status Codes

| Change from baseline to candidate | Assessment for old clients | Reason |
| --- | --- | --- |
| Remove `GET /api/orders/{id}` or change URI without alias | **Breaking** | Clients lose the endpoint they call |
| Drop `PATCH` support or change accepted `Content-Type` | **Breaking** | Old requests receive `405`/`415` |
| Add a new operation/endpoint | Usually non-breaking | Old clients are not forced to call it |
| Change `200` to `204` on GET returning a body | **Breaking** | Clients lose the representation |
| Change `201` to `202` on POST | **Potentially severe breaking** | Synchronous completion becomes background job; alters workflow |
| Change `404` to `200` with body `"not found"` | **Breaking** | Clients branch error handling on HTTP status |
| Remove guaranteed `Location`/`ETag`/`Retry-After` | **Breaking** for dependent clients | Breaks navigation, conditional requests, and retries |
| Change internal log formatting only | Non-breaking to HTTP contract | Zero client-observable impact |

Never assume all status shifts within `2xx` are safe: **`200`, `201`, `202`, `204`, `206` have distinct semantics**. Likewise, turning error responses into `200` is never a compatibility fix.

### 3.2. JSON Requests and Responses Have Opposite Directions

| Change | Request: old client sends | Response: old client receives |
| --- | --- | --- |
| **Add required property** | **Breaking**: old client omits it | Often additive, though strict schemas/clients may break |
| **Drop required property** | Usually relaxes input requirements | **Breaking**: old clients may rely on committed field |
| **Remove optional property** | Compatible if server still accepts it; breaking if rejected | Can break real consumers even though optional |
| **Change type `integer` to `string`** | Usually breaking | Usually breaking |
| **Narrow accepted enum/range/format** | Breaking for previously valid requests | Depends on emitted values and clients |
| **Extend response enum** | Not directly applicable | Can break exhaustive parsing/switches |
| **Change `nullable`/allow null** | Inspect input validation | Can break non-null-safe clients |
| **Change `oneOf`/`discriminator`** | Can invalidate old requests | Can break deserialization |

**Pragmatic rule:** servers should **accept at least all previously valid requests** and continue **emitting legacy response guarantees** throughout the compatibility window. Still check concrete behavior: `required`, `readOnly`, `writeOnly`, `additionalProperties`, `nullable`, `enum`, `default`, and code-generator quirks can alter outcomes.

### 3.3. Changes Invisible in Schemas

Some regressions surface only at runtime:

- `GET /api/orders?sort=createdAt` previously had deterministic order, now shifts or duplicates items across pages.
- Error responses remain `409`, yet `code` changes from `ORDER_ALREADY_SHIPPED` to `UNKNOWN`.
- A POST endpoint previously replayed the same operation on `Idempotency-Key` retries and now creates a new order.
- Tokens stay unchanged, yet the server/gateway adds scopes or restricts audiences without a transition period.

OpenAPI diffs often miss these because they depend on **state, ordering, timing, caching, or side effects**.

## 4. Using OpenAPI Diffing to Screen Breaking Changes

### 4.1. Diffing a Concrete Change

Abbreviated OpenAPI 3.1 baseline:

```yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.4.0
paths:
  /api/orders/{id}:
    get:
      parameters:
        - { name: id, in: path, required: true, schema: { type: string } }
      responses:
        '200':
          description: Current order
          content:
            application/json:
              schema:
                type: object
                required: [id, status, totalMinor]
                properties:
                  id: { type: string }
                  status: { type: string, enum: [DRAFT, CONFIRMED] }
                  totalMinor: { type: integer }
```

Candidate evolving from baseline (modified excerpt only):

```yaml
paths:
  /api/orders/{id}:
    get:
      responses:
        '200':
          description: Current order
          content:
            application/json:
              schema:
                type: object
                required: [id, status, amountMinor]
                properties:
                  id: { type: string }
                  status:
                    type: string
                    enum: [DRAFT, CONFIRMED, ON_HOLD]
                  amountMinor: { type: integer }
```

In the **complete** candidate spec, retain `openapi`, `info`, path parameters, and other fields; the snippet highlights only the diff. A diff tool flags `totalMinor` removed, `amountMinor` added, and enum expansion. Clients handling only `DRAFT`/`CONFIRMED` can crash upon receiving `ON_HOLD`.

To transition safely, **retain `totalMinor`**, add `amountMinor`, track adoption, and remove the old field only after the support window closes. Both fields must share identical units and values.

### 4.2. Recommended Toolchain

Structure checks into three layers with distinct roles:

1. **Parse and validate OpenAPI**: valid YAML/JSON, `$ref`s resolve cleanly, operation IDs/schemas/security requirements exist. This verifies syntax validity only—it **does not prove compatibility**.
2. **Semantic OpenAPI diff**: compare baseline vs. candidate across paths/methods, parameters, request/response schemas, media types, status codes, and auth. Tools like [oasdiff](https://github.com/oasdiff/oasdiff) or equivalents work well; pin the tool version and rule configuration.
3. **Consumer contract and behavioral/integration tests**: execute the candidate system to prove old requests still succeed, responses keep guarantees, and workflows/security stay intact.

Illustrative CLI invocation with `oasdiff` (verify exact flags for your **pinned CLI version**):

```bash
# baseline.yaml: contract of the live release
# candidate.yaml: contract generated from the change branch
oasdiff breaking baseline.yaml candidate.yaml
```

CLI versions vary in **exit codes, reports, and rules**. CI must pin versions, configure fail-on/thresholds so severe violations **fail** the pipeline, and archive diff reports for reviewers.

### 4.3. Never Substitute Text Diffs for Semantic Diffs

A plain `git diff` creates noise from YAML reformatting, indentation changes, extracted `$ref`s, or reordered keys with zero semantic change. Conversely, it obscures subtle regressions:

```yaml
# baseline
security:
  - ordersOAuth: [orders:read]
```

```yaml
# candidate
security:
  - ordersOAuth: [orders:read, orders:write]
```

This **tightens authorization from one scope to two required scopes (AND)**, potentially causing `403` for existing client tokens. Enable security-requirement analysis in your semantic diff tool; if the tool mishandles scopes or OR/AND semantics, add a dedicated rule check.

### 4.4. Practical Limits of Static Diffing

| Case | What static diff catches | Additional evidence needed |
| --- | --- | --- |
| Remove path/method, change required request field | Detects clearly | Confirm whether clients still call that operation |
| Change response schema, enum, media type | Flags structural risk | Test real consumer parsers/SDKs |
| Change scopes in `security` | Compares metadata if rules support it | Test whether old tokens receive 403 |
| Change runtime status without updating OpenAPI | Sees nothing | HTTP contract tests |
| Change pagination order, timeouts, retry semantics | Rarely modeled adequately | Behavioral tests with realistic data/load |
| Differences across feature flags/tenants | Invisible in one static spec | Deployment/config/consumer matrix |
| Spec keeps a field the handler stopped returning | Undetected | Runtime response schema validation |

**Tool output is a signal, not an absolute verdict.** A breaking warning may affect zero active consumers; a "non-breaking" diff can still break business behavior. Keep both forms of evidence in your process.

## 5. Designing Contract Tests Around Client Expectations

### 5.1. Consumer-Driven Contracts vs. Controller Unit Tests

A simple unit test asserting `GET` returns `200` still passes after `totalMinor` disappears. A consumer contract must state **what old clients actually rely on**:

```json
{
  "id": "ord-123",
  "status": "CONFIRMED",
  "totalMinor": 125000
}
```

In **consumer-driven contracts** (such as Pact or Spring Cloud Contract, depending on ecosystem), consumers define the requests they send and the response subset they depend on; the provider verifies those contracts against candidates. Tests can use **flexible matchers** for irrelevant fields to avoid brittle assertions on JSON key order, timestamps, or random IDs. Never write contracts asserting "all fields must match" when a client reads only a few.

Contracts can cover:

- **Request:** URI, method, headers, query defaults, request media types/bodies sent by clients.
- **Response:** status, content type, fields/types/enums or business codes relied upon.
- **States:** existing vs. missing resources, orders in `DRAFT` vs. `CONFIRMED`, tokens with/without scopes.
- **Errors/headers:** `Location`, `ETag`, `Cache-Control`, `application/problem+json`, and idempotency when relevant.

Never use consumer contracts as a substitute for security tests or full business invariants. A consumer omitting a `403` test does not permit dropping authorization on that endpoint.

### 5.2. Providers Must Verify Contracts of Supported Consumers

```mermaid
flowchart TD
    A[Released Baseline OpenAPI] --> D[Semantic diff]
    B[Candidate OpenAPI] --> D
    B --> L[OpenAPI lint / validation]
    C[Consumer contracts: mobile, web, partner] --> V[Provider verification on candidate]
    E[Candidate app + fixtures] --> V
    E --> T[Behavior tests: auth, pagination, retry, errors]
    D --> G{Quality gate}
    L --> G
    V --> G
    T --> G
    G -->|Pass| R[Review, canary, and rollout]
    G -->|Fail| F[Fix or plan controlled migration]
```

In CI, consumer contracts must be **versioned and tied to currently supported consumers**. Avoid running contracts solely from the web client's main branch: users may still run older mobile builds or un-updated partner integrations. If your contract broker tracks deployed versions by environment, configure verification against live deployed releases.

## 6. Java/Spring: Testing to Preserve Legacy Response Compatibility

The **Java 17+, Spring Boot 3 / Spring MVC 6** example below lets the server add `amountMinor` while still returning `totalMinor` for un-upgraded clients. This is a **transition phase**, not an excuse to keep both fields forever.

### 6.1. Controller Serving Both Old and New Names

```java
package example.orders.api;

import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderSnapshot(
    String id, String status, long totalMinor, String currency, long version
) {}

interface OrderQueryService {
    OrderSnapshot findVisibleTo(String actor, String orderId);
}

record OrderResponse(
    String id,
    String status,
    long totalMinor,  // Legacy field: kept for compatibility.
    long amountMinor, // New field: same minor currency unit.
    String currency
) {}

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderQueryService query;

    public OrderController(OrderQueryService query) {
        this.query = query;
    }

    @GetMapping(value = "/{id}", produces = "application/json")
    public ResponseEntity<OrderResponse> get(
            @PathVariable("id") String id, Principal principal) {
        OrderSnapshot s = query.findVisibleTo(principal.getName(), id);
        // Service verifies tenant/ownership before returning data.
        OrderResponse body = new OrderResponse(
            s.id(), s.status(), s.totalMinor(), s.totalMinor(), s.currency());
        String etag = "\"order-" + s.id() + "-v" + s.version() + "\"";
        return ResponseEntity.ok().eTag(etag).body(body);
    }
}
```

Expected output:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord-123-v8"

{
  "id": "ord-123",
  "status": "CONFIRMED",
  "totalMinor": 125000,
  "amountMinor": 125000,
  "currency": "VND"
}
```

In production, never build ETags from unvalidated `id`s or a `version` that fails to reflect the full representation; if responses vary by user, locale, or media type, design validators accordingly. This controller illustrates only the **JSON contract** and omits Spring Security configuration; `findVisibleTo` must enforce object and tenant checks.

### 6.2. Contract Test Catching Removal of the Legacy Field

Test real HTTP serialization through `MockMvc` and Jackson rather than calling Java methods directly:

```java
package example.orders.api;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class OrderCompatibilityTest {

    private final OrderQueryService fixture = (actor, id) ->
        new OrderSnapshot("ord-123", "CONFIRMED", 125000, "VND", 8);

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrderController(fixture)).build();

    @Test
    void oldConsumerStillReceivesTotalMinor() throws Exception {
        mvc.perform(get("/api/orders/ord-123")
                .principal(() -> "alice")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("ord-123"))
            .andExpect(jsonPath("$.totalMinor").value(125000))
            .andExpect(jsonPath("$.currency").value("VND"))
            .andExpect(header().string(
                HttpHeaders.ETAG, "\"order-ord-123-v8\""));
    }

    @Test
    void newConsumerReceivesAmountMinor() throws Exception {
        mvc.perform(get("/api/orders/ord-123")
                .principal(() -> "alice"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.amountMinor").value(125000));
    }
}
```

If someone removes `totalMinor` from the DTO, **the legacy consumer test fails** even though the endpoint still returns `200`. If tests checked only HTTP status, this breaking change would slip through. When scheduling field removal, retire that contract test only after proving all supported consumers migrated.

**Limits of `standaloneSetup`:** it bypasses the full `SecurityFilterChain`, CDNs, gateways, and real databases. Add separate tests with Spring Security simulating tokens with/without scopes, and test services against cross-tenant data to prevent BOLA. A mock service returning the same order proves nothing about authorization.

### 6.3. Protect the Request Contract Too

Suppose the old API accepts:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: intent-123

{"productId":"p-7","quantity":2}
```

The new release wants to add `shippingOption`. Making it **required** immediately breaks old clients with `400`/`422` depending on contract. Instead, preserve a defined business default or publish a new version/operation, then test:

```text
Given a baseline-valid request omitting shippingOption
When POST /api/orders hits candidate
Then the request still succeeds or returns an expected legacy business error
And retrying with the same Idempotency-Key does not create a second order
```

Use defaults only when they **do not alter business meaning**. If no safe default exists, the change genuinely requires client migration or a new version rather than silently assigning the wrong shipping option.

## 7. Behavioral Testing: What OpenAPI Cannot Express

### 7.1. Risk-Based Regression Matrix

| Behavior | Minimum scenario | Invariant to preserve |
| --- | --- | --- |
| **HTTP statuses and bodies** | GET existing, missing, unauthorized | Baseline status/content-type/body |
| **Authorization** | Missing token, wrong scope, cross-tenant user | Proper 401/403/404 policy; zero data leaks |
| **Validation** | Legacy request missing new field; invalid field | Legacy requests accepted; errors keep structure/codes |
| **Pagination** | First page, next cursor, concurrent edits between pages | No duplicates or skipped items beyond published guarantees |
| **Sorting/filtering** | Omitted sort parameter, multi-condition filters | Stable defaults and filter semantics |
| **Idempotency** | Duplicate POST with same key/payload, post-commit error | Zero duplicate business side effects |
| **Conditional requests** | GET ETag, stale PATCH `If-Match`, GET `If-None-Match` | Accurate 304/412 and version guards |
| **Caching** | GET via cache for users A and B, TTL expiry | No privacy leaks or contract-violating stale reads |
| **Error handling** | DB conflict, rate limit, downstream timeout | Problem Details/error codes, proper `Retry-After` |
| **Media types** | Legacy `Accept`/`Content-Type`, file downloads | No unexpected 406/415 or attachment changes |

Do not cram all of these into one single-threaded unit suite: authorization requires filter chains, idempotency requires real DB transactions, caching needs proxy tests, and concurrency needs two independent transactions.

### 7.2. HTTP Regression Tests Beyond Framework Plumbing

A consumer may handle `409 Conflict` keyed off a stable error code:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED"
}
```

The candidate still returns `409` yet changes `code` to `GENERAL_CONFLICT`. An OpenAPI schema typing `code: string` **flags no breaking change**, while clients relying on `ORDER_ALREADY_SHIPPED` to pick recovery UX break. Behavioral tests must assert **business-meaningful values**, not just string types.

For errors carrying `Retry-After`, also test retry rules: clients must distinguish `429/503` from `409/412`; servers must never turn 409 into a retryable status that causes clients to replay side-effecting commands.

### 7.3. Combine Contract Tests with Live Traffic Analysis

Pair **provider verification**, **runtime HTTP schema validation**, **integration tests** for auth/transactions/paging, and **traffic analysis** to spot un-upgraded consumers. Never log tokens or PII; short-term lack of traffic **does not prove** offline apps or periodic partner jobs stopped calling.

## 8. CI Quality Gates and Release Decisions

Order checks so cheap defects fail fast and expensive defects are caught before release:

```text
1. Validate/lint candidate OpenAPI
2. Semantic diff: released baseline -> candidate
3. Evaluate breaking rules and approved exceptions
4. Verify consumer contracts for supported clients/versions
5. Run behavioral tests with DB, auth, and gateway as needed
6. Risk review, canary/rollout, and production observability
```

**Suggested gate rules:**

| Outcome | Action |
| --- | --- |
| Unparseable OpenAPI or broken `$ref` | **Block**; fix spec first |
| Removed endpoint or required field for active clients | **Block** or route through an approved version/migration plan |
| Provider verification fails for an active consumer | **Block** until fixed or consumer upgrade is proven |
| Scope change revokes access for legacy tokens | **Block** without a safe permission/migration plan |
| Diff reports added optional response field | Review strict-SDK impact; usually warn if clients tolerate it |
| Pagination, idempotency, or auth tests fail | **Block** even if OpenAPI diff is clean |
| Breaking change moves to a new version with migration | Review and approve **the new version**; do not claim legacy compatibility |

**Exceptions must never be a "disable all diff checks" button.** Accepting a breaking change requires: change ID, owner, impacted consumers, test evidence, rollback plan, target completion date, and a narrow exception scope. Pin the waived rule explicitly so unrelated errors are never silently ignored next time.

When **baseline contracts**, **candidate implementations**, and **runtime observations** disagree, never edit the baseline just to "make the diff green": investigate the root cause, review, and add a regression test.

## 9. Incompatible Changes: Expand, Migrate, Then Contract

When direct compatibility cannot hold, roll out via **expand–migrate–contract**:

1. **Expand**: add `amountMinor` while keeping `totalMinor`, old routes, and old statuses; test both.
2. **Migrate**: ship SDKs/clients reading `amountMinor`, document the old field, assist partner upgrades, and measure adoption without collecting sensitive data.
3. **Contract**: remove `totalMinor` only once the published support window expires or on a **new version**; keep tests running for old versions as long as they are served.

Security changes follow a similar arc while **never lowering security to keep legacy clients running**: when tightening scopes or audiences, coordinate token issuance, least privilege, controlled parallel policies, and firm cutoffs. When patching severe vulnerabilities, you may have to execute an emergency breaking change with urgent notice and mitigations rather than leaving unsafe behavior exposed.

**Versioning is more than swapping `/v1` for `/v2`.** URI and media type versioning both demand accurate routing, authorization, caching, and SDKs. `Deprecation`/`Sunset` headers communicate lifecycle—they **do not** migrate clients automatically.

Canary rollouts monitor latency, error rates, schema validation, status distributions, and auth paths per client cohort. If a critical client sees elevated 4xxs or missing committed fields, rollback or toggle feature flags immediately rather than waiting for aggregate traffic to drop.

## 10. Practice Exercise: Classify and Block an Unsafe Release

**Context:** Orders API v1.4 serves web, mobile, and a partner. Candidate 1.5 introduces:

1. `GET /api/orders/{id}` removes required `totalMinor` and adds `amountMinor`.
2. `status` response enum adds `ON_HOLD`.
3. `POST /api/orders` adds required request field `shippingOption`.
4. `GET /api/orders` changes default ordering from `createdAt DESC` to `id ASC`.
5. `GET /api/orders/{id}` now requires tokens to include `orders:write`.
6. Adds `GET /api/orders/{id}/events` under existing permission rules.

**Tasks:** (a) Classify which changes are likely breaking; (b) identify what static diffing catches vs. what extra tests are needed; (c) propose a plan preserving v1.4 compatibility; (d) write at least three HTTP/Spring assertions; (e) define release gate criteria.

**Suggested solution:**

- **1, 3, 5** break old clients; **2** risks crashing strict enum parsers; **4** is a potentially breaking behavioral change invisible in schemas; **6** is usually safe provided it neither weakens permissions nor alters old endpoints.
- Static diffs normally catch **1, 2, 3**; security change **5** may be flagged if security diff rules are enabled. **4** needs sort/pagination tests with out-of-order data. Never assume a tool catches everything.
- For **1**, temporarily emit both `totalMinor` and `amountMinor`. For **3**, supply a safe business default or bump versions. For **5**, run an audited permission rollout—never grant write permissions to read-only clients. For **2**, verify consumer unknown-enum handling; for **4**, keep the old default and expose new sorting via an optional parameter.
- Sample assertions: `jsonPath("$.totalMinor").isNumber()`, `status().isCreated()` on legacy POST payloads, `status().isForbidden()` for tokens lacking **genuinely required** permissions, plus list-ordering checks preserving `createdAt DESC` and idempotent retries creating at most one order.
- Release only once static diffs are reviewed, all supported consumer verifications pass, behavioral/security tests are green, exceptions carry owners/migrations, and canaries can roll back.

## 11. Conclusion

Detecting breaking changes demands **two complementary forms of evidence**: OpenAPI semantic diffing to catch structural contract shifts, and behavioral plus consumer-contract testing to prove supported clients still receive **accurate results, status codes, permissions, and business outcomes**. An unchanged OpenAPI file does not prove compatibility, and a diff warning alone does not prove every consumer breaks.

Anchor baselines to live releases, pin tool versions, enforce breaking checks in CI, keep regression suites for legacy clients, and apply expand–migrate–contract where needed. **Protecting compatibility never means preserving security bugs**: every exception requires impact analysis, deadlines, an owner, and a migration path.

### References

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.1.html): schemas, responses, parameters, and security requirements.
- [oasdiff](https://github.com/oasdiff/oasdiff): analyzing semantic differences and breaking changes between OpenAPI contracts.
- [Pact](https://docs.pact.io/): consumer-driven contract testing and provider verification.
- [Spring Cloud Contract](https://spring.io/projects/spring-cloud-contract): contract testing in the Spring ecosystem.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457): status semantics, headers, and error contracts.

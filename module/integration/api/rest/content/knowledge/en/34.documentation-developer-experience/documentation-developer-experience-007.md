# Changelog, Change Notices, and Migration Guides

An API can be deployed successfully and still cause incidents for integrators if the provider does not clearly communicate **what changed, who is affected, and how clients must be updated**. For example, a new version of `GET /orders` switches from `page/size` pagination to `cursor`; the server works properly, yet legacy mobile apps still expect `totalPages`, resulting in empty lists or duplicated orders. A vague notice like "the API has been improved" does not help partners detect and fix issues before the cutover date.

Within the **Documentation and Developer Experience** chapter of the **INTEGRATION_API_REST** module, this lesson connects REST contract design (resources, URIs, HTTP methods and status codes, OpenAPI, authentication, authorization, pagination, idempotency, and error handling) with three integrator-facing deliverables:

- **Changelog:** structured change history organized by version and scope of impact.
- **Change notice:** timely communication naming the target audience, urgency, and required action.
- **Migration guide:** a concrete procedure with request/response examples, code, tests, and completion verification.

These three deliverables complement each other. A thorough changelog does not replace a timely notice; a notice with a deadline is insufficient without instructions for migrating code and data.

## 1. Learning Objectives

After this lesson, you can:

1. Classify REST API changes by compatibility with existing clients and persisted data.
2. Write changelogs capturing impact, version, endpoints, contract deltas, lifecycle state, and documentation links.
3. Plan announcements, deprecation, and sunset timelines for different consumer groups.
4. Author migration guides with HTTP and Java/Spring examples, execution order, regression tests, cutover criteria, and rollback options.
5. Apply OpenAPI diffs, consumer contract tests, CI checks, and version-usage telemetry.
6. Distinguish **deploying a new server version** from **consumers having migrated to the new contract**.

## 2. Distinguishing the Three Documentation Artifacts

| Artifact | Question answered | Organizational unit | When to update? |
|---|---|---|---|
| **Changelog** | "From the previous release to this one, what public behavior changed?" | By release, date, and change category | On every release or meaningful contract change |
| **Change notice** | "Am I impacted? What must I do and by when?" | By change/campaign and consumer group | Before, during, and after impactful changes |
| **Migration guide** | "How do I update requests, responses, SDKs, data, and tests?" | By V1 → V2 path or replacement feature | Before asking consumers to migrate |

For example, when replacing `GET /v1/orders?page=0&size=20` with `GET /v2/orders?limit=20&cursor=...`:

- **Changelog** records that V2 adds cursor pagination, `totalPages` is absent from the V2 contract, and V1 is scheduled for retirement.
- **Change notice** identifies who is calling V1, support milestones, risks of not migrating, and the guide URL.
- **Migration guide** provides parameter mapping, before/after JSON, pagination loop examples, cursor errors, a test checklist, and dual-running guidance.

Good API documentation also includes **reference documentation** (OpenAPI/endpoint reference) describing the current state. Changelogs and migration guides explain *differences over time* that a current-state reference typically cannot convey.

### 2.1. Distinguishing Application Releases from API Releases

A new service build might only add a SQL index, speeding up responses without altering the contract. Conversely, changing an authorization rule or rate limit can alter the client experience even when URIs and JSON schemas remain unchanged.

Do not conflate:

```text
Build version:        orders-service 3.8.14
API contract version: v1 or v2
SDK version:          java-client 2.4.0
Database schema:      migration 028
Consumer version:     mobile-app 5.1
```

Integrator-facing changelogs should highlight **consumer-visible behavior and contract changes**; internal release notes can list builds, commits, deployments, and operational changes. If a project uses Semantic Versioning, specify **what is being versioned** and the product's policy. Incrementing a major version signals incompatible changes, yet does not automatically make clients safe—nor does a minor bump guarantee semantic compatibility.

## 3. Classifying Changes by Compatibility

### 3.1. "Unchanged URI" Can Still Be a Breaking Change

Evaluate **requests, responses, HTTP statuses/headers, security, semantics, and backing data** together.

| Change | Typical impact | Questions to verify |
|---|---|---|
| Add a new endpoint | Usually additive | Will new clients call it while V1 servers without it are still deployed? |
| Add an optional field to a JSON response | Potentially compatible | Do old clients ignore unknown properties or use strict decoders? |
| Add an optional request field | Potentially compatible | Do old requests' defaults retain the same meaning? |
| Turn an optional request field into required | Breaking | Will old clients omitting the field get `400/422`? |
| Remove/rename a field or change its JSON type | Breaking | Will clients fail deserialization or lose data? |
| Add enum value `RETURNING` | Breaking risk | Do SDKs use exhaustive switches, strict enums, or closed validators? |
| Change `200 OK` to `202 Accepted` | Potentially breaking | Do clients assume the synchronous request has already completed? |
| Change `GET /orders?page=...` to cursor | Breaking if changed in place | Do clients rely on page numbers, `totalElements`, `totalPages`? |
| Change `404` to `403` or alter error body | Potentially breaking | Does UI/retry logic branch on status or problem code? |
| Replace scope `orders:read` with another scope | Potentially breaking | Will old tokens remain accepted during the transition window? |
| Add `429` or tighten rate limits | May cause functional failures | Do clients handle `Retry-After`, backoff, and budgets correctly? |
| Change `Idempotency-Key` retention window | Potentially breaking | Could client retries after timeouts produce duplicate effects? |
| Change default sort or filter | Potentially breaking despite identical JSON | Did clients depend on previous ordering or result sets? |
| Change cache headers or ETag semantics | Potentially breaking | Might clients cache stale data or send mismatched `If-Match`? |
| Add a nullable DB column | Usually safe to roll out | Can V1 and V2 read/write cleanly during mixed deployment? |
| Drop column or mutate enum data immediately | Dangerous on rollback | Can old workers and binaries read records written by V2? |

"Usually" and "potentially" are deliberate: compatibility depends on **actual consumers and published contracts**. For instance, JSON allows adding fields, yet a Java client might enable `FAIL_ON_UNKNOWN_PROPERTIES`. Therefore, combine schema diffs with consumer testing.

### 3.2. Compatibility Dimensions to Publish

Evaluate each dimension separately:

```text
Client V1 ─old request─> Server V2     (backward compatibility)
Client V2 ─new request─> Server V1     (forward compatibility during mixed-version)
Server V1 ─reads─> data written by V2
Server V2 ─reads─> data written by V1
Old worker/SDK ─reads─> message emitted by new producer
```

A release can be **backward-compatible with clients** yet incompatible with data rollback: for example, server V2 still accepts V1 requests, yet begins persisting an enum V1 cannot parse. In change documentation, state the exact scope of commitment rather than slapping a generic "non-breaking" label across the whole system.

### 3.3. Security Changes Require Careful Communication

Upgrading authentication standards, changing scopes, rotating JWT/JWKS, or patching authorization flaws may force consumers to change configuration. Never delay fixing critical vulnerabilities just to follow a routine deprecation schedule; maintain a security notification channel with appropriate timelines. At the same time, avoid publishing exploit details or access secrets in a public changelog.

Actionable example: "Effective date X, the export endpoint requires scope `reports:export`; please re-grant permissions to service accounts per guide Y." Avoid putting real access tokens, secrets, or tenant-specific configs in public posts.

## 4. Minimum Data in a Change Record

Before writing prose, create a **change record** so every channel shares a single source of truth.

| Field | Purpose |
|---|---|
| `change_id` | Unique ID shared across engineering, docs, support, and operations |
| `release_date` and `release_version` | When and in which version the change ships |
| `api_version` / `environment` | V1 or V2; sandbox, staging, production |
| `change_type` | Added, Changed, Deprecated, Removed, Fixed, Security… |
| `affected_endpoints` | URI templates, methods, media types, and related components |
| `before/after` | Differences in requests, responses, statuses, headers, semantics |
| `compatibility` | Compatible or breaking, along which dimensions and conditions |
| `impacted_consumers` | SDKs, partners, tenants, application groups, or use cases |
| `required_action` | Must consumers change code, config, or data? |
| `milestones` | Announcement, deprecation, legacy lock-down, and sunset dates |
| `migration_guide` | URL for migration guide, examples, and tooling |
| `verification` | How consumers confirm their migration is complete |
| `rollout_status` | Planned, Canary, Available, Deprecated, Retired |
| `owner/support` | Responsible team, contact paths, and escalation |

Dates must include **time zones/UTC** and be formatted consistently. "Next month" or "end of quarter" misleads partners in different time zones. If a date is not yet approved, mark it "tentative" instead of presenting it as a fixed commitment.

Distinguish **the date V2 becomes available**, **the date V1 is marked deprecated**, and **the date V1 stops responding**. These may be three milestones separated by months.

## 5. Writing a Scannable and Verifiable Changelog

A reference structure groups entries by release and change category:

```markdown
# API Changelog

## [v2.0] - 2027-01-15

### Added
- GET /api/v2/orders supports cursor pagination via
  \`limit\` and \`cursor\`; responses include \`items\`, \`hasNext\`, \`nextCursor\`.

### Changed
- V2 order lists omit \`page\` and \`totalPages\`.
- V2 cursors are valid only for the exact filters and sort that produced them.

### Deprecated
- GET /api/v1/orders remains operational but will be retired
  per the published schedule.

### Action required
- Consumers relying on \`page\`/\`size\` and \`totalPages\`
  must migrate to iterating via \`nextCursor\` before 2027-07-01.

### Links
- Migration: https://docs.example.invalid/migrations/orders-v2
- OpenAPI: https://docs.example.invalid/openapi/orders-v2.yaml
- Support: https://docs.example.invalid/support
```

The `example.invalid` URLs are **illustrative addresses, not real documentation**. Public changelogs must never include tenant IDs, customer names, tokens, undisclosed internal incident details, or sensitive payloads.

### 5.1. Write by Impact Rather Than Internal Task Names

Compare:

| Vague, hard to act on | Useful to consumers |
|---|---|
| "Refactor order pagination" | "V2 replaces `page/size` with `limit/cursor`; `totalPages` is removed. Clients must iterate using `nextCursor`." |
| "Improve auth" | "Export endpoint now requires scope `reports:export`; old tokens lacking this scope receive `403`." |
| "Update errors" | "Validation errors return `application/problem+json` with `status=422` and `errors[]`; V2 drops the `message` field." |
| "Fix retry bug" | "Resending `POST /payments` with the same `Idempotency-Key` and payload returns the stored outcome; reusing the key with a different payload is rejected." |

Readers need **before/after states, remediation steps, and how to test**. Issue IDs or commits can supplement for traceability, but never replace the impact description.

### 5.2. When to Separate Release Notes from the Changelog?

A changelog is a stable version-by-version history. Release notes can elaborate on goals, migration risks, regional/tenant rollouts, SDK updates, and operational decisions. If a product exposes multiple APIs, publish a unified changelog with filters by service or endpoint group. Always maintain a single **source of truth** so the website does not say June while emails say July and HTTP headers advertise another date.

## 6. Lifecycle Policy: Available → Deprecated → Retired

Major changes need a clear lifecycle:

```mermaid
flowchart LR
    A["V2 available"] --> B["V1 deprecated"]
    B --> C["Migration window"]
    C --> D{"Consumers still on V1?"}
    D -->|"Yes"| E["Remind / assist / consider extension"]
    E --> D
    D -->|"Resolved, criteria met"| F["V1 retired"]
```

**Deprecation** signals that the legacy endpoint/behavior still works, should not be used for new integrations, and is scheduled for replacement. **Sunset/retirement** is the planned or actual point at which the legacy behavior ceases to be available per policy.

Illustrative timeline example, not a mandatory duration:

| Milestone | Sample UTC date | Activities |
|---|---|---|
| Initial announcement | 2026-12-01 | Publish impact, migration guide, sandbox, and support contacts |
| V2 available, V1 deprecated | 2027-01-15 | V2 in production; emit deprecation signals on V1 |
| Pre-sunset reminder | 2027-04-01 | Send usage reports per consumer group; resolve blockers |
| Final reminder | 2027-06-01 | Confirm remaining V1 clients; rehearse traffic cutover |
| Planned V1 sunset | 2027-07-01 00:00 UTC | Retire only after approval gates pass and runbook is ready |

When consumers are outside your direct control (external partners, un-updated mobile apps), allow an adequate transition window, multiple channels, and confirmation paths. For urgent security issues, notice timelines may differ; explain the rationale clearly.

### 6.1. HTTP Signals: Deprecation, Sunset, and Link

Beyond portals and emails, legacy endpoints can emit headers detectable by tools and SDKs:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @<unix-seconds>
Sunset: Thu, 01 Jul 2027 00:00:00 GMT
Link: <https://docs.example.invalid/migrations/orders-v2>; rel="deprecation"
Cache-Control: private, no-store

{"content":[],"page":0,"size":20}
```

The `Deprecation` line here shows **illustrative syntax**: the real value must be a Structured Field Date (`@` followed by Unix seconds, *not* a placeholder). The `Sunset` header uses HTTP-date. These are lifecycle signals; they do not shut down the endpoint automatically, force clients to print warnings, or replace direct outreach.

Keep in mind:

- `Deprecation` indicates when the resource is considered deprecated by policy, while `Sunset` indicates when it is expected to become unavailable.
- Ensure headers appear on relevant responses from the legacy endpoint, including errors when policy calls for it; make sure gateways/caches do not strip them.
- If timelines change, update the policy source, docs, emails, and headers **together**.
- `Link rel="deprecation"` points to deprecation/migration docs, which may be localized.
- Never place client/tenant identifiers or tokens inside headers or public documentation URLs.

#### Java/Spring Example Emitting Properly Formatted Headers

```java
@RestController
@RequestMapping("/api/v1/orders")
public class LegacyOrderController {
    private static final Instant DEPRECATED_AT =
            Instant.parse("2027-01-15T00:00:00Z");
    private static final Instant SUNSET_AT =
            Instant.parse("2027-07-01T00:00:00Z");

    private final OrderQueryService orders;

    public LegacyOrderController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping
    public ResponseEntity<LegacyOrderPage> list(
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            Authentication principal) {

        LegacyOrderPage result =
                orders.listLegacy(principal, page, size);

        String sunsetHttpDate = DateTimeFormatter.RFC_1123_DATE_TIME
                .format(SUNSET_AT.atZone(ZoneOffset.UTC));

        return ResponseEntity.ok()
                .header("Deprecation",
                        "@" + DEPRECATED_AT.getEpochSecond())
                .header("Sunset", sunsetHttpDate)
                .header("Link",
                        "<https://docs.example.invalid/migrations/orders-v2>"
                        + "; rel=\"deprecation\"")
                .body(result);
    }
}
```

This example assumes `OrderQueryService`, `LegacyOrderPage`, and authorization are implemented; add the corresponding Spring, Jakarta Validation, and Java Time imports. `@Min/@Max` require proper method validation configuration; matching bounds must still live in the service. Deprecation headers add metadata only and **never relax authentication/authorization obligations** on the legacy endpoint.

Once V1 is retired, the contract can return `410 Gone` for a known removed endpoint, or `404` per policy; never abuse `426 Upgrade Required` to mean "API V2 is available", as that code has protocol-upgrade semantics. Even when returning `410`, avoid leaking the existence of private resources.

## 7. Reaching the Right Consumers with Change Notices

### 7.1. What Should a Notice Include?

A notice can follow this structure:

1. **Specific subject:** "Action required: Migrate Orders List API from V1 to V2 before 2027-07-01".
2. **Who is impacted:** apps calling `GET /api/v1/orders`, legacy SDKs, or tenants/services using this contract.
3. **What is changing:** `page/size` parameters, response structure, filter/sort behavior; what remains unchanged.
4. **Deadlines and phases:** V2 availability date, deprecation date, sunset date, and time zone.
5. **Required actions:** update client, test in sandbox, verify V2 telemetry, and complete traffic cutover.
6. **Impact of inaction:** once retired, V1 requests may be rejected or no longer served per contract.
7. **Documentation and support:** migration guide, OpenAPI, SDK, test environment, contact channels.
8. **Verification:** usage metrics, checklist, or partner sign-off; ask for early feedback on blockers.

Send notices across the developer portal, registered emails, dashboards, official notification webhooks, release notes, and SDK updates. Never post to one channel alone and assume every consumer read it.

### 7.2. Segmenting Audiences to Make Notices Actionable

| Group | What they care about | Suggested channel/format |
|---|---|---|
| Direct integration developers | Before/after HTTP, code, errors, deadlines | Developer portal + technical email + SDK notes |
| Multi-environment partners | Sandbox readiness, credentials/scopes, test cases | Technical account notice and confirmation checklist |
| Legacy mobile apps (hard to force-upgrade) | Support window, feature flags, compatibility | App release plan and client-version telemetry |
| SRE/operations | Timeline, canary, rollback, V1 usage alerts | Runbook, dashboard, change review |
| Product/customer support | Customer messaging, FAQs | FAQ, rollout calendar, escalation owners |
| Security/compliance | Auth, scopes, data, retention | Risk review and targeted restricted notice |

Do not broadcast internal or sensitive details to all groups. Public notices describe the contract change; detailed per-tenant usage logs or affected customer lists require separate access control.

### 7.3. Avoid "Sent = Migrated"

Emails go unread, contacts change roles, and old SDKs linger as vendored copies inside apps. Pair notices with **version telemetry**. Measure V1/V2 requests by endpoint, environment, and consumer group where authorized; track active consumer counts and downward trends. Never conclude "safe to delete" from a single quiet hour; a monthly batch job may still rely on V1.

## 8. Sample Migration Guide: Orders Pagination V1 → V2

Suppose V1 uses `page/size` and V2 adopts cursor pagination for large lists. Both contracts **coexist** during the transition window; never mutate V1's behavior in place.

### 8.1. Before Migration

**V1 request:**

```http
GET /api/v1/orders?page=0&size=2&status=PAID HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

**V1 response:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "content": [
    {"id":"O-101","status":"PAID"},
    {"id":"O-102","status":"PAID"}
  ],
  "page": 0,
  "size": 2,
  "totalElements": 325,
  "totalPages": 163
}
```

V1 clients increment `page=1,2,3...`; total pages can shift as records are continuously inserted or deleted. Ordering must be defined in V1 docs; if V1 never defined a sort order, V2 cannot promise to preserve an order that was previously unspecified.

### 8.2. After Migration

**V2 first-page request:**

```http
GET /api/v2/orders?limit=2&status=PAID HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

**V2 first-page response (illustrative):**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"O-101","status":"PAID"},
    {"id":"O-102","status":"PAID"}
  ],
  "pageSize": 2,
  "hasNext": true,
  "nextCursor": "opaque-token-from-server"
}
```

**V2 next-page request:**

```http
GET /api/v2/orders?limit=2&status=PAID&cursor=opaque-token-from-server HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

`O-101` and `opaque-token-from-server` are illustrative only: in real systems, IDs and cursors are issued by the server. Cursors must be signed/integrity-checked and bound to tenant, filters, sort, and page size; clients must never alter cursor contents or treat cursors as proof of authorization.

### 8.3. V1 → V2 Mapping Table

| V1 | V2 | Client action |
|---|---|---|
| `page=0` | Omit `cursor` | Start from the first page |
| `page=n` | `cursor` from previous page | Iterate sequentially via `nextCursor`; cannot jump randomly to page n as before |
| `size=20` | `limit=20` | Rename parameter; obey maximum bound |
| `content[]` | `items[]` | Update mapper/deserializer |
| `totalPages` | Not provided | Change UI from page numbers to "Load more"/infinite scroll or call a separate count API if contracted |
| `totalElements` | Not present by default | Drop immediate total logic; redesign if product strictly requires totals |
| `page + 1` | `nextCursor` | Fetch next page only when `hasNext=true` and cursor is present |
| V1 errors per old contract | `application/problem+json` if V2 specifies | Update error parser; distinguish `400/401/403/429/5xx` |

These V2 examples assume a **fixed default sort** (e.g., `createdAt DESC, id DESC`) and a published `limit` cap. If V2 allows optional filters/sorts, changing filters between pages requires **restarting from the first page** rather than reusing an old cursor.

### 8.4. Java Client Changes

V1-style client:

```java
int page = 0;
while (true) {
    LegacyOrderPage result = client.get()
        .uri(uri -> uri.path("/api/v1/orders")
            .queryParam("status", "PAID")
            .queryParam("page", page)
            .queryParam("size", 50)
            .build())
        .retrieve()
        .body(LegacyOrderPage.class);

    process(result.content());

    if (page + 1 >= result.totalPages()) {
        break;
    }
    page++;
}
```

V2-style client:

```java
String cursor = null;

do {
    String currentCursor = cursor;
    OrderSlice result = client.get()
        .uri(uri -> {
            UriBuilder b = uri.path("/api/v2/orders")
                .queryParam("status", "PAID")
                .queryParam("limit", 50);
            if (currentCursor != null) {
                b.queryParam("cursor", currentCursor);
            }
            return b.build();
        })
        .retrieve()
        .body(OrderSlice.class);

    process(result.items());

    if (!result.hasNext()) {
        break;
    }
    cursor = result.nextCursor();
    if (cursor == null || cursor.isBlank()) {
        throw new IllegalStateException(
            "API returned hasNext=true without a cursor");
    }
} while (true);
```

`client` in both snippets is a configured `RestClient` with base URL, bearer auth, connect/read timeouts, and error handling; `LegacyOrderPage`/`OrderSlice` are illustrative DTOs with corresponding accessors. Add the necessary imports (Spring Web `UriBuilder`, `RestClient`, DTOs). This code illustrates migration logic rather than a standalone runnable program.

**Important:** never store cursors indefinitely or share them across tenants. The API should define cursor TTL and expiration errors; upon receiving `CURSOR_EXPIRED`, the client can restart from page one depending on the use case, paired with deduplication if an order must never be processed twice.

If the client runs side effects inside the loop (sending emails, billing), keyset paging does not guarantee exactly-once processing. Track processed business IDs idempotently and account for consistency semantics while data changes.

### 8.5. UI and Behavioral Migration Guidance

You cannot replace `page/size` with `cursor` in code while leaving a numbered page picker intact in the UI. Product must decide among options:

- "Load more" or infinite-scroll UI backed by cursors.
- If direct page jumping is essential, retain a compatible offset endpoint during transition, or design a dedicated random-access API with measured cost.
- If total order counts are needed, offer a separate count endpoint (possibly approximate, cached, or query-bounded), stating accuracy and freshness.
- If a full point-in-time export is needed, use an export job/snapshot rather than holding a cursor across hours and assuming it is a snapshot.

Guides must highlight **behavioral differences**; before/after JSON examples alone are necessary but insufficient.

### 8.6. V2 Errors Consumers Must Handle

| Scenario | Sample HTTP/behavior | What the client should do |
|---|---|---|
| `limit` out of range | `400 Bad Request` | Fix request; do not retry unchanged |
| Bad cursor signature / mismatched filter | `400 INVALID_CURSOR` per contract | Discard cursor, restart sequence if appropriate |
| Expired cursor | `400 CURSOR_EXPIRED` per contract | Alert/restart sequence, deduplicate if needed |
| Expired or invalid token | `401 Unauthorized` | Execute valid authentication flow |
| Missing tenant permissions | `403` or `404` per policy | Do not guess IDs; check membership/permissions |
| Rate limited | `429 Too Many Requests` and `Retry-After` if present | Backoff per guide, deadline, and retry budget |
| Transient upstream error | Possibly `502/503/504` | Bounded retry for safe GETs, backoff+jitter |
| V1 retired | `410` or `404` per new contract | Stop calling V1; raise migration alert |

Do not promise every API uses identical granular error codes: `INVALID_CURSOR` and `CURSOR_EXPIRED` are choices of this sample contract that must be documented in OpenAPI and tested.

## 9. Production Cutover Sequence for Consumers

A migration guide can present steps with clear exit criteria:

1. **Audit usage:** identify components calling V1, SDKs, batch jobs, mobile apps, environments, and credentials; locate logic depending on `totalPages`.
2. **Fetch V2 contract:** read the new OpenAPI, changelog, and mapping table; confirm endpoints, response DTOs, auth scopes, rate limits, and error schemas.
3. **Upgrade client in test:** update query builders, loops, UI, and error handling; test in sandbox/staging with multi-page data.
4. **Run contract/integration tests:** empty page, single page, multiple pages, expired cursor, changed filter, identical timestamps, concurrent writes, tenant isolation.
5. **Enable V2 behind a feature flag or config:** start with an authorized subset of consumers/tenants, monitor errors, latency, and business outcomes; retain V1 fallback while compatible.
6. **Reconcile output:** on a fixed dataset, compare V1 and V2 ID lists under equivalent sort and permission rules. On mutating data, evaluate against the consistency contract rather than strict equality.
7. **Shift remaining traffic:** verify SDKs, batch jobs, crons, background workers, and infrequent integrations are updated. Watch V1 traffic drop below thresholds across full usage cycles.
8. **Verify completion and clean up:** remove temporary feature flags, drop old DTOs/parsers after the rollback window closes, update internal docs and runbooks.

**Client rollback** is safe only while V1 remains supported and V2 has not produced new data/semantics that V1 cannot handle. GET pagination has minimal side effects, whereas the same rule requires much greater care for `POST /payments` or new status enums: rolling back a client cannot undo committed server mutations.

## 10. Using OpenAPI as a Testable Contract

OpenAPI specifies exact methods, paths, parameters, request/response bodies, security schemes, and status codes. It should accompany changelogs and migration guides.

Abbreviated OpenAPI 3.1 excerpt for API V2:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: "2.0"
paths:
  /api/v2/orders:
    get:
      operationId: listOrdersV2
      summary: List orders using a cursor
      security:
        - bearerAuth: []
      parameters:
        - name: status
          in: query
          schema:
            type: string
            enum: [PENDING, PAID, CANCELLED]
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          schema:
            type: string
          description: Opaque continuation token.
      responses:
        "200":
          description: A slice of authorized orders
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderSlice"
        "400":
          description: Invalid parameters or cursor
        "401":
          description: Authentication required
        "403":
          description: Insufficient permissions
        "429":
          description: Rate limited
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    OrderSlice:
      type: object
      required: [items, pageSize, hasNext]
      properties:
        items:
          type: array
          items:
            type: object
            required: [id, status]
            properties:
              id:
                type: string
              status:
                type: string
        pageSize:
          type: integer
        hasNext:
          type: boolean
        nextCursor:
          type: [string, "null"]
```

This is an abbreviated YAML example, not a production replacement: add complete item definitions, error schemas (`application/problem+json` when used), media types, scopes, and rich examples. OpenAPI 3.1 supports nullable representation via union types like `type: [string, "null"]`.

On V1 operations, set `deprecated: true` along with a description/link to the migration guide. That property helps tools detect deprecation, yet does not replace HTTP headers or direct notices.

### 10.1. What OpenAPI Diffs Catch Well

- Added or removed paths/methods, renamed/relocated/newly required parameters.
- Request/response schema type changes, new required fields, removed fields.
- Changed status codes, content types, security declarations.
- Altered enums and constraints like `minLength`, `minimum`, `maxItems`.

### 10.2. What Diffs Alone Cannot Prove

- Default sort flipped from ascending to descending while the schema looks identical.
- Rate limits or retry/idempotency semantics changed.
- Broken tenant authorization on an endpoint.
- Responses still return `200` but data is delayed or stale.
- V2 writes records that V1 workers cannot deserialize.
- Legacy clients in production use custom parsers that fail on additional fields.

Therefore, pair diffs with **live contract tests** and V1/V2 coexistence tests during rollout. Diff output is a review signal, never an absolute verdict on backward compatibility.

## 11. Integrating Documentation Checks into CI and Review

A sample pipeline:

```mermaid
flowchart TD
    PR["PR changing REST contract"] --> S["Validate OpenAPI syntax/schema"]
    S --> D["Diff against published contract"]
    D --> R{"Consumer-visible change?"}
    R -->|"No"| U["Existing tests + internal release notes"]
    R -->|"Yes"| C["Changelog + impact + migration guide"]
    C --> T["Consumer contract / integration / security tests"]
    T --> G{"Breaking? Migration window ready?"}
    G -->|"Yes"| A["Lifecycle approval + notice schedule"]
    G -->|"No"| P["Compatibility review + publish docs"]
    A --> P
    P --> O["Deploy per rollout plan and monitor usage"]
```

Practical gates to implement:

| Gate | Requirement |
|---|---|
| Spec validation | OpenAPI parses; schemas/examples are valid |
| Diff | Machine-readable delta report vs. published baseline |
| Changelog | PR includes entry for consumer-visible changes with category and impact |
| Migration | Breaking changes have a migration guide, before/after examples, and approved deadlines |
| Tests | Provider contract, consumer contract, and regression tests executed |
| Security | Scope/auth/error changes do not weaken authorization; no secrets in docs |
| Publish | Docs/changelog published alongside or ahead of impactful changes |
| Rollout | Metrics, owner, halt/rollback criteria, and usage dashboard ready |

Never let tooling declare "minor version" always non-breaking. Exceptions require documented review, justification, consumer support terms, and an owner—never blanket silencing of diff warnings.

### 11.1. Illustrative CI Rule

Pseudo-code logic independent of any specific OpenAPI diff tool:

```text
diff = compare(published_openapi, proposed_openapi)

validate(proposed_openapi)
run_provider_contract_tests()
run_consumer_contract_tests()

if diff.has_consumer_visible_change:
    require(changelog_entry_with_change_id)

if diff.has_breaking_change or change_record.semantic_break:
    require(migration_guide)
    require(approved_deprecation_or_versioning_plan)
    require(compatibility_test_matrix)

if change_record.security_impact:
    require(security_review)

publish_docs_before_or_with_release()
```

Source `published_openapi` from a versioned released artifact; never diff against the latest development branch that does not represent the live public contract. Published release notes should link to the exact matching spec/version so consumers are not pointed to unshipped future docs.

## 12. Java/Spring Testing: V1 Keeps Old Contract, V2 Enforces New Contract

A small `MockMvc` suite can verify deprecation headers, response shapes, and V2 contracts. The illustrative snippet assumes fixtures with two `PAID` orders for Alice and one order belonging to another tenant; `jwt()` uses Spring Security Test to simulate a principal and does not test real JWT signature verification.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersMigrationContractIT {
    @Autowired MockMvc mvc;

    private RequestPostProcessor alice() {
        return jwt()
            .jwt(jwt -> jwt.subject("alice"))
            .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read"));
    }

    @Test
    void v1StillHasLegacyShapeAndDeprecationSignal()
            throws Exception {
        mvc.perform(get("/api/v1/orders")
                .param("page", "0")
                .param("size", "2")
                .with(alice()))
            .andExpect(status().isOk())
            .andExpect(header().exists("Deprecation"))
            .andExpect(header().exists("Sunset"))
            .andExpect(jsonPath("$.content").isArray())
            .andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.totalPages").exists());
    }

    @Test
    void v2HasCursorContractWithoutTotalPages()
            throws Exception {
        mvc.perform(get("/api/v2/orders")
                .param("status", "PAID")
                .param("limit", "2")
                .with(alice()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items").isArray())
            .andExpect(jsonPath("$.pageSize").value(2))
            .andExpect(jsonPath("$.hasNext").isBoolean())
            .andExpect(jsonPath("$.totalPages").doesNotExist());
    }

    @Test
    void unauthenticatedConsumerCannotBypassV2Permissions()
            throws Exception {
        mvc.perform(get("/api/v2/orders")
                .param("limit", "2"))
            .andExpect(status().isUnauthorized());
    }
}
```

In a real project, add JUnit 5, Spring Test, Spring Security Test imports, and security configuration. This test is a **contract test skeleton**; populate real fixtures, services, routes, headers, and V2 logic. If V1 requires `status` or tenant in the URI, adjust the tests to match that exact published contract. `jwt()` tests do not replace integration tests verifying issuer, audience, signature, and expiry through `JwtDecoder`.

### 12.1. V1/V2 Transition Test Matrix

| Scenario | Expectation |
|---|---|
| V1 client calls V1 server | Old contract remains stable |
| V1 client calls V2 server when sharing V1 route | V2 server continues serving V1 properly during overlap |
| V2 client calls V2 endpoint | New schema, `hasNext/nextCursor` consistent |
| V1 request contains deprecated field | Documented behavior; never silently skip side effects |
| V2 response includes new field | New SDKs/consumers parse it; old clients encounter it only if compatibility verified |
| Unauthenticated request | `401`; docs never include real tokens in samples |
| Token with wrong permission/tenant | `403/404` per contract; no data leaked |
| Tampered, expired, or filter-mismatched cursor | Returns documented error; no unauthorized data |
| `429` with `Retry-After` | SDK/client applies bounded wait/backoff |
| V2 app rolls back to V1 | V1 still reads data/events written by V2 if rollback is advertised as safe |
| Consumers stop calling V1 | Telemetry shows zero meaningful calls across usage cycles |
| Link/header announces wrong date | Tests catch mismatch against official change record |

To verify real mixed-version behavior, run **V1 and V2 binaries** against compatible databases/queues; unit tests on V2 classes alone cannot prove it. For write-semantic changes, also test retries from V2 → V1 with the same idempotency key and assert no duplicate side effects.

## 13. Measuring Migration Progress with Telemetry

Instead of waiting until sunset day to discover partners haven't migrated, track:

- Request rate by `api_version`, endpoint/method, status, and environment.
- Active V1 consumer count across permitted observation windows.
- `4xx/5xx` error rates and latency as consumers shift to V2.
- Counts of `INVALID_CURSOR`, `401/403`, `429`, and deserialization/contract errors.
- Business completion rates (e.g., orders succeeded, exports completed), not just HTTP 2xx.
- Open migration-related support tickets, partners needing extensions, and pending rollouts.

Never place raw user IDs, raw API keys, request IDs, or large sets of tenant IDs into high-cardinality metric labels. If per-consumer reporting is required, use properly access-controlled reporting systems and aggregations; redact/avoid storing tokens and secrets.

A useful dashboard answers three questions: **Who is still on V1? What new errors is V2 seeing? Do we have sufficient evidence to retire?** Distinguish a consumer sending one exploratory test request from a consumer running a real weekly/monthly batch job. Never treat 0 RPS over a few minutes as proof everyone migrated.

### 13.1. Criteria for Retiring V1

A decision checklist may include:

1. No critical V1 consumers remain over an observation window long enough to capture infrequent batch/cron jobs, or approved exception plans exist.
2. Partner teams received notices and have verified migration instructions.
3. V2 meets SLO/SLI with no data/security regressions; migration progress is measured.
4. Callbacks, background workers, SDKs, mobile apps, and indirect integrations have been audited.
5. Rollback/recovery procedures are clear, even after V2 writes data.
6. `Sunset` dates match across headers, docs, changelogs, and notices.
7. Support has a runbook for clients still calling V1 after sunset.

Retirement is an evidence-based operational decision, not just deleting a controller.

## 14. Reusable Migration Guide Template

When authoring a guide for any REST API change, use this layout:

```markdown
# Migration: <API/feature> V1 → V2

## Scope and impact
- Affected endpoints, HTTP methods, SDKs/clients
- Summary of breaking changes and unchanged behaviors

## Timeline
- V2 available date
- V1 deprecation date
- Sunset date and time zone

## Prerequisites
- Credentials, scopes, SDKs, test data, and feature flags

## Before / After
- Before and after HTTP requests/responses/errors
- Mapping table for fields, enums, statuses, headers, pagination

## Migration steps
1. Update client, DTOs, auth/config
2. Test in sandbox, CI, canary rollout
3. Monitor and shift 100% of traffic

## Verification
- Test cases, metrics, "done" criteria

## Rollback and limitations
- Conditions under which V1 fallback is safe
- Data, jobs, and side effects requiring reconciliation

## Support
- Changelog, OpenAPI, FAQ, contact channels
```

Avoid guides that merely say "Change `v1` to `v2` in the URL": in most migrations, the hard issues lie in **semantics**—HTTP statuses, required fields, security, pagination, idempotency, and error handling.

## 15. Common Pitfalls

| Pitfall | Why it is dangerous | Fix |
|---|---|---|
| Changelog is just raw commit messages | Consumers cannot tell impact or required actions | Group by contract, include before/after and migration link |
| Only updating the new OpenAPI spec | Does not explain what changed from the old version | Add changelog/diff and migration guide |
| Assuming adding JSON fields is non-breaking | Strict client parsers can break | Test against real consumers/SDKs |
| Relying solely on SemVer major/minor | Fails to convey endpoint lifecycle and data compatibility | Publish explicit versioning policy |
| Announcing after deploying breaking changes | Clients break before having time to prepare | Version/dual-run, notify early, phase rollout |
| Writing only "Q3" or "soon" | No concrete deadline; hard to plan | Publish UTC dates, milestones, and owners |
| Sunset date in email differs from header | Automated tools and humans see conflicting deadlines | Derive all channels from one change record |
| Sending emails without measuring usage | Unknown which consumers are still on V1 | Track version telemetry across usage cycles |
| Happy-path-only examples | Clients fail on `401/403/429`, expired cursors, and timeouts | Add error handling and negative tests |
| Rolling back image after V2 breaks V1 schema | Old binary cannot read new data | Expand–migrate–contract and rollback matrix |
| Docs contain real tokens or customer data | Secret leak in documentation | Use placeholders and synthetic data |
| Abusing `410`/`426` | Violates HTTP semantics or leaks resources | Choose contract-appropriate statuses and check security |
| Calling `202` completed success | Clients misunderstand async work | Clearly state accepted vs. status endpoint |
| Testing only on V2 server | Fails to verify V1/V2 overlap and legacy consumers | Run contract + mixed-version integration tests |
| Marking migration "done" when code merges | Production traffic is still hitting V1 | Track usage, confirm cutover, clean up dependencies |

## 16. Practice Exercises

### Exercise 1 — Classify Changes

V2 introduces five changes: adds optional `deliveryNote` to responses; removes `totalPages`; adds status `RETURNING`; changes `POST /payments` from `201` to `202`; adds `Retry-After` on `429`. For each change, determine consumer scope, breaking risk, minimum test cases, and what to write in the changelog.

*Hint:* a schema-additive change can still break strict clients; evaluate behavioral impact, not just JSON syntax.

### Exercise 2 — Write a Notice with Deadlines

Draft a notice for partners calling `GET /v1/orders`, with V2 available on 2027-01-15 and planned V1 sunset at 00:00 UTC on 2027-07-01. Must include impacted audience, concise before/after, required actions, sandbox, guide link, and support channels. Then read the notice as an external developer unfamiliar with internal projects and check if they can plan the migration.

### Exercise 3 — Build a Migration Guide and Java Client

Based on the V1/V2 JSON in section 8, write DTOs and a new client using `RestClient`. Test page sequences of 0, 1, 2, and 3 pages, expired cursors, filter changes mid-pagination, and invalid tokens. Verify the client does not rely on `totalPages`.

### Exercise 4 — Design a CI Gate

Suppose a PR deletes `customerId` from `GET /orders/{id}` responses and tightens scope `orders:read` to `orders:read:all`. Propose OpenAPI diff rules, contract tests, security review, changelog entry, migration guide, and release-blocking criteria. Why does a schema linter alone fail to prove tenant authorization is correct?

### Exercise 5 — Data-Driven Sunset Planning

After V1 deprecation is announced, telemetry shows 95% of traffic moved to V2, yet a batch job running only on the first day of each month still calls V1. Determine an appropriate observation window, how to identify the owner, how to notify them, and criteria to delay or proceed with retirement. Explain why "95% of requests migrated" is not necessarily safe.

## 17. Checklist for a Well-Communicated API Change

- [ ] A change record exists with ID, owner, API/service version, affected endpoints, compatibility level, and UTC milestones.
- [ ] Changelog describes before/after behavior and required actions—never just commit titles.
- [ ] OpenAPI reference is updated and diffed against the published version.
- [ ] Breaking changes have a migration guide with HTTP examples, DTO/SDK mapping, error handling, and test cases.
- [ ] An appropriate deprecation/sunset plan exists, including HTTP headers where applicable and doc links.
- [ ] Notices reach the right owners early enough and across necessary channels.
- [ ] V1/V2 coexistence or compatible versioning runs during consumer transition.
- [ ] Changes to JWT/scopes, tenant permissions, enums, statuses, idempotency, rate limits, and caching are all evaluated.
- [ ] Consumer-driven contract tests, integration tests, and mixed-version tests ran as needed.
- [ ] Live telemetry tracks V1/V2 usage, V2 errors, and remaining V1 consumers.
- [ ] Dates across changelog, docs, emails, and response headers are reconciled against the same source.
- [ ] Rollback conditions and limitations are documented when the new version writes data or triggers side effects.
- [ ] V1 retirement proceeds only with evidence and a runbook for straggling consumers.

**Rule to remember:** A responsible API change lets consumers answer **what changed**, **am I affected**, **what must I do**, **what is the deadline**, and **how do I know migration succeeded**. The changelog supplies the history, notices reach the right people, and the migration guide turns the change into testable, safely deployable engineering steps.

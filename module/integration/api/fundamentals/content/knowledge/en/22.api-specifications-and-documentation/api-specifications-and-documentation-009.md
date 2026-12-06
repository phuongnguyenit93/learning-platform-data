# Managing Changelogs, Migration Guides, and Support Contacts

## 1. Why a Well-Designed API Still Struggles Without Change Documentation

Imagine commerce system A integrates with platform B's Orders API. After an update on B's side, order creation that previously returned `201 Created` can now return `202 Accepted` for asynchronous processing; error payloads changed, and a new Java SDK major version shipped. Even if the new API is cleanly designed, A still runs into incidents if they do not know:

- **What changed**, and does it apply to the endpoints A calls?
- **On which date** does the change take effect in sandbox and production?
- **Is it breaking** for existing apps, SDKs, or batch jobs?
- **Which handlers and logic must change** beyond swapping a URL?
- **How to self-verify** that the integration handles successes, errors, retries, and side effects properly?
- **Whom to contact** when sandbox results differ from docs or transactions stall?

An OpenAPI spec captures **an interface at one version**; it does not tell **change history, rationale, impact, upgrade steps, or support accountability**. Changelogs, migration guides, and support contacts provide those three capabilities.

In **INTEGRATION_API_FUNDAMENTALS**, an API is a **communication contract between systems**, spanning request–response, HTTP data, and error codes through security, reliability, performance, versioning, and compatibility. This lesson belongs to **"Specifications and Documentation for Integration"**, focusing on turning a designed contract into documentation that is **trackable, actionable, and supported throughout its lifecycle**.

### Learning Objectives

Upon completion, you will be able to:

1. Distinguish **API changelogs**, product release notes, OpenAPI diffs, SDK changelogs, and incident histories.
2. Identify minimum metadata per change: scope, effective dates, impact tier, versions, and contact channels.
3. Structure searchable changelogs with stable history linking specs to actionable guides.
4. Author **before/after migration guides** covering requests, responses, errors, auth, pagination, async tasks, and webhooks.
5. Design **migration tests and acceptance criteria** per consumer.
6. Build workflows for publishing, reviewing, releasing, and updating docs as changes roll out.
7. Clarify roles across **API owners, support engineers, security contacts, operations, and partners** with ticket/escalation paths.
8. Measure doc and support effectiveness by **actual integration completion**, not page counts.

## 2. Three Artifacts Answering Three Distinct Questions

| Artifact | Question answered | Primary audience | Useful output |
| --- | --- | --- | --- |
| **Changelog** | "What changed over time?" | Integration leads, developers, SREs | Change record with dates, scope, impact, and links |
| **Migration guide** | "What must I do to upgrade safely?" | Client, SDK, ETL, and webhook authors | Before/after steps, mappings, code, tests, rollback |
| **Support contacts** | "When stuck, who owns and resolves it?" | Developers, operators, partners | Contact channels, ticket schema, ownership, and workflow |

These three should **cross-link bidirectionally**. Every major changelog entry links to its migration guide; guides link back to exact versioned API references; troubleshooting steps link to ticket creation or self-diagnostics.

### 2.1. Changelogs Do Not Replace Reference Docs

A changelog entry might say "Added `If-Match` to PATCH," yet developers still need reference docs explaining **header syntax, where ETags come from, `412`/`428` responses, and atomicity**. Never force readers to piece together dozens of historical announcements to reconstruct the current contract.

### 2.2. Migration Guides Do Not Replace Changelogs

A guide may walk through moving from v1 to v2, yet omit **incremental changes released afterward**. Changelogs remain essential to separate already-shipped updates from upcoming changes, especially across multiple SDKs and environments.

### 2.3. Support Does Not Replace Self-Service Docs

If routine questions like "where do I get an ETag?" require opening tickets, self-service documentation is falling short. The goal is **enabling independent integration** while keeping clear contacts for incidents, ambiguities, and risky decisions.

## 3. Distinguishing Changelogs from Related Information Streams

| Source | Scope | Example |
| --- | --- | --- |
| **API changelog** | Consumer-facing API contracts | `POST /v2/orders` supports `202 Accepted` |
| **Product release notes** | User/product capabilities | "New order confirmation flow available" |
| **OpenAPI diff** | Machine-comparable spec deltas | Parameter `If-Match` changed to required |
| **SDK changelog** | Client library interfaces and runtimes | Java SDK 3.0 adds `OperationClient` |
| **Infrastructure deploy log** | Deployed code builds/artifacts | `orders-service` build `2027.04.01.5` |
| **Incident/status history** | Outages and disruptions | "Partial order-creation timeouts from 10:00–10:20" |
| **Policy/security notices** | Permissions, secrets, TLS, compliance | "Legacy API keys must rotate before Date X" |
| **Migration guide** | Concrete path from old contract to new | "Poll operation after POST and reconcile on timeout" |

**Never use backend commit hashes as API versions** unless your architecture defines that relationship explicitly. Many backend deployments leave the API contract untouched; conversely, a single deployment can change multiple operations and require several changelog entries.

### 3.1. Changelogs Serve Consumers, Not Internal Provider Teams

Notes like "refactored service into microservices" offer little value to consumers if the contract stayed identical. Consumers care about **observable behavior**, compatibility, effective dates, and required actions.

### 3.2. SDK-Only Changes Belong in Their Own Place

If an SDK fixes a retry bug while the HTTP wire protocol is unchanged, record it in the **SDK changelog** and link from the portal if impactful. Never announce "API v3" merely because an SDK bumped to major version 3.

### 3.3. Never Disguise Incidents as Planned Changes

A production bug spiking `500` responses belongs in **incident communication**. If you later formalize an error contract fix or timeout change, publish a separate API changelog entry. Support guides must separate **ongoing incidents** from **planned changes**.

## 4. What Makes a Changelog Entry Actionable?

An entry saying "Updated API performance" gives developers nothing to act on. Strong entries include:

| Attribute | Required content |
| --- | --- |
| **Change ID** | Stable identifier, e.g., `ORDERS-CHANGE-2027-014` |
| **Title** | Verb + object naming the observable difference |
| **Status** | Proposed, announced, available in sandbox, rolling out, released, deprecated... |
| **Announcement date** | Publication timestamp with timezone |
| **Effective dates** | Sandbox, canary, production, per region if staggered |
| **Scope** | API product, path/method, fields, events, SDK, version |
| **Before/after diff** | Concrete request/response/status/semantics changes |
| **Compatibility type** | Additive, breaking, behavioral, operational, security |
| **Impacted consumers** | Web, mobile, SDKs, B2B, batch, webhooks, roles/tenants |
| **Required action** | None, opt-in, code update, new scope request, testing |
| **Migration/Reference links** | Permalinks to guides and exact OpenAPI versions |
| **Risk level** | Impact on data, side effects, downtime, security |
| **Owner/support channel** | Point of contact and ticket/escalation path |
| **Reversibility** | Rollback options, legacy behavior support, sunset dates if applicable |

Minor entries need not span pages, yet **breaking or financially impactful changes** must carry enough detail for consumers to plan work.

### 4.1. Short Yet Complete Entry Example

~~~text
CHANGE ID: ORDERS-CHANGE-2027-014
Announced: 2027-03-01T09:00:00Z
Target production effective date: 2027-05-01T00:00:00Z
Status: ANNOUNCED
Scope: PATCH /v2/orders/{orderId}
Type: BREAKING for clients not sending preconditions

Changes:
  - Before: PATCH did not require If-Match
  - After: PATCH requires If-Match with the resource's strong ETag
  - Missing header: 428 Precondition Required
  - Mismatched ETag: 412 Precondition Failed

Required action:
  1. GET the resource and store its strong ETag
  2. Send PATCH with If-Match
  3. Handle 412 by re-fetching via GET and merging safely

Documentation: /guides/orders/conditional-updates
Support: Developer Support > Orders API
~~~

Dates, URIs, and channels here are **educational examples**. Timelines can shift through formal change notices and are not live commitments.

### 4.2. Entry Status Must Never Be Vague Deployment Jargon

If an entry reads `RELEASED`, specify whether it means "live in production across all regions" or "enabled for 10% of tenants." Use well-defined statuses so consumers do not see "Released" and call a feature unavailable in their region.

## 5. Classifying Changes So Readers Know How to React

A helpful taxonomy pairs **required consumer action** with **change type**.

| Type | Example | Consumer action |
| --- | --- | --- |
| **Informational** | Fixed doc typos/examples without altering contract | Usually read-only awareness |
| **Additive** | Added optional field to response | Verify strict parsers and privacy |
| **Behavioral** | Changed default collection sort order | Test pagination and reconciliation |
| **Breaking** | Changed required field, URI, status, media type | Migration required before rollout |
| **Security** | Changed OAuth scope or token audience | Update credentials/authorization |
| **Reliability/operational** | Lowered quota, altered retry/timeout rules | Adjust backoff, concurrency, SLAs |
| **Async/webhook** | Added event type, changed signature, `201` to `202` | Update receivers, dedup, polling, workflows |
| **Deprecation/sunset** | Announced v1 retirement | Plan upgrade against timelines |

### 5.1. "Additive" Does Not Guarantee Universal Compatibility

Adding a `deliveryWindow` response field can break JSON parsers configured with `additionalProperties: false` or rigid ETL schemas. Adding an enum `RETURNING` can break closed-enum SDK deserializers. State **"designed to be compatible with tolerant readers; verify strict clients"** rather than guaranteeing "100% backward compatible."

### 5.2. Scope and Impact Must Reflect Real Consumers

A parameter used solely by a monthly reconciliation batch rarely fires in UI traffic yet carries critical financial weight. Call out **critical consumers** and highlight impacts to money, data integrity, or access control.

### 5.3. Documentation Fixes Can Also Have Contract Impact

If docs fix "amounts are returned in major units" to "minor units," distinguish **whether the docs were previously wrong** or **the API actually changed data**. Fixing a sentence does not change runtime, yet consumers misled by the old error may have miscalculated totals and need explicit notices and remediation.

## 6. Versioning Identifiers: API, Spec, SDK, and Deployments Are Distinct

These can coexist simultaneously:

~~~text
Public API: Orders API v2
OpenAPI document revision: 2027-03-15-2
Java SDK version: 3.4.1
Python SDK version: 2.8.0
Backend service build: 2027.03.16.17
Webhook schema version: 1.2
~~~

**Never assume these numbers match.**

- **API version:** the public contract identifier, via path, header, or media type.
- **OpenAPI revision:** the source-of-truth spec snapshot; prose fixes can bump it without altering runtime.
- **SDK version:** library API, dependencies, and bug fixes; each language evolves on its own schedule.
- **Deployment revision:** running build in a region/environment; rarely corresponds 1:1 to contract changes.
- **Webhook schema version:** event contract, often with a distinct lifecycle and consumer set.

### 6.1. Semantic Versioning Helps, Yet Does Not Answer Compatibility Alone

Organizations can apply SemVer to SDKs or specs, yet over-the-wire changes can break old clients even when a schema change looks additive. Combine **actual impact classification with consumer tests** rather than trusting major/minor/patch labels blindly.

### 6.2. State Environments and Regions Explicitly

Entries should specify **sandbox, staging, production**, rollout dates, enabled regions/clusters, and feature flags where they differ. Never tell partners to "call the new endpoint immediately" when their production tenant still runs the old build.

### 6.3. UTC Timestamps and Precision

Notices saying "tomorrow" or "enabled at 9 AM" cause confusion across global teams. Prefer `2027-05-01T00:00:00Z` with timezone context where needed. For progressive rollouts, publish **estimated windows and live status updates** instead of false exact timestamps.

## 7. Changelogs Must Link to the Current Contract, Not Replace Docs

An API documentation portal can be organized as:

~~~text
Developer Portal
  ├─ API Reference (OpenAPI / examples)
  ├─ Guides
  │    ├─ Authentication
  │    ├─ Pagination
  │    ├─ Idempotency
  │    └─ Asynchronous Operations
  ├─ Changelog
  │    ├─ Orders API
  │    └─ Webhooks
  ├─ Migrations
  │    ├─ Orders v1 -> v2
  │    └─ Webhook event v1 -> v2
  ├─ Compatibility / Version Support
  ├─ FAQ / Troubleshooting
  └─ Support / Escalation
~~~

This layout is illustrative. What matters is **bi-directional navigation: from any API reference page to related changes, and from any changelog entry to exact versioned guides and specs**.

### 7.1. Single Source of Truth, Multiple Distribution Channels

Metadata like effective dates, statuses, scopes, change IDs, and migration URLs should come from **one governed source** so emails never say Date X while the portal says Date Y and response headers emit Date Z.

Channels may include:

- Developer portal changelog.
- RSS/Atom or webhook feeds if supported.
- Subscriber notification emails.
- Partner dashboard scoped per client ID.
- SDK release notes or deprecation warnings.
- HTTP `Deprecation`/`Sunset` headers where appropriate.
- Support knowledge base and on-call briefings.

Not every API needs all channels. Pick based on consumer types, risk level, and your team's ability to keep channels synchronized.

### 7.2. Stable Permalinks and Edit History

Every changelog entry needs a **durable permalink/anchor** and a non-reused change ID. When schedules shift or details get corrected, append an **update history** so consumers know which notice is latest—never silently rewrite a published date without explanation.

### 7.3. Avoid Pointing Historical Links to `/latest`

A `v1 → v2` migration guide must link to pinned OpenAPI v1 and v2 snapshots, not `/docs/latest`, which will later shift to v3 and break example alignment.

## 8. Docs-as-Code and Documentation Change Control

To curb documentation drift, manage docs and specs with code-grade discipline:

~~~mermaid
flowchart TD
    A["Propose API change"] --> B["Update OpenAPI, changelog, and migration guide"]
    B --> C["Review by API owner, consumer owner, security if needed"]
    C --> D["Verify schemas/links/examples and contract tests"]
    D --> E{"Reviews and checks pass?"}
    E -->|"No"| B
    E -->|"Yes"| F["Publish docs aligned with rollout"]
    F --> G["Notify consumers"]
    G --> H["Monitor feedback, usage, and errors"]
    H --> I["Correct docs with change history if discrepancies arise"]
~~~

### 8.1. Update Documentation During Design, Not Post-Deploy

Writing changelogs only after backend deploys means consumers hit live changes without guides. For breaking changes, **documentation and migration paths must be ready before rollout**, with synchronized publication notices.

### 8.2. Useful Automated Checks

- OpenAPI parse, validation, and linting.
- Schema validation of request/response examples.
- Link, anchor, and redirect verification.
- Ensuring path/query/header parameters carry descriptions.
- Diffing specs against currently supported releases.
- Requiring changelog entries on public contract PRs.
- Executing example requests in sandbox/test environments.
- Scanning docs to block leaked secrets and credentials.
- Cross-checking dates and links across publishing channels.
- Running regression tests for critical legacy clients on behavioral edits.

**Never let doc publishing depend on an unmaintained side CI pipeline.** Assign clear ownership, failure handling, and versioning.

### 8.3. Domain Review vs Consumer Experience Review

API owners verify field names; consumer owners spot when a guide omits **re-reading after `412`** or misses webhook failure samples. Always include a review pass from someone **unfamiliar with backend internals**.

## 9. Changelogs and OpenAPI Diffs Complement Each Other

A schema diff might report:

~~~yaml
# Before: PATCH /v2/orders/{orderId}
parameters: []

# After: PATCH /v2/orders/{orderId}
parameters:
  - name: If-Match
    in: header
    required: true
    schema:
      type: string
responses:
  "412":
    description: If-Match mismatch
  "428":
    description: Missing required precondition
~~~

Yet the diff does not explain:

- Which endpoint provides the ETag?
- Does `If-Match` use **strong comparison**, and is `If-Match: *` permitted?
- On precondition failure, should clients **GET and merge** or just wait?
- Did state machines or database constraints change?
- Which SDK versions support this, and what is the minimum required version?
- Do live rollout dates match announced dates?

Changelogs explain **consumer-meaningful changes**; migration guides provide **actionable procedures**; OpenAPI delivers **machine-verifiable specifications**.

### 9.1. Changes That Diffs Usually Miss

- Changing default sort orders or pagination consistency.
- Changing the meaning of status `PAID` without altering the enum string.
- Changing currency units from major to minor units.
- Altering deadlines, rate limits, or retention TTLs.
- Switching webhooks to at-least-once delivery with higher duplicate rates.
- Altering tenant-level data visibility rules.
- Fixing bugs that existing clients inadvertently depended on.

**Behavioral changes must be documented in changelogs even when OpenAPI diffs show zero deltas.**

## 10. Migration Guides Must Open with "Who Must Do What?"

A useful guide immediately answers:

- **Who is affected?** Which operations, API versions, SDKs, webhook subscriptions, or batch jobs?
- **Why change?** Compatibility, security, performance, data accuracy, or feature replacement.
- **What breaks?** Data types, methods, auth, statuses, retries, or business semantics.
- **Availability timeline:** When in sandbox? When in production? Until when does the old version run?
- **What code changes?** Before/after diffs, code snippets, and errors seen if un-upgraded.
- **How do I test?** Test cases, fixtures, and expected outcomes.
- **Can I roll back?** How far, risks to already-written data, and idempotency rules.
- **Who helps if blocked?** Ticket fields, expected response channels, and escalations.

### 10.1. Migration Guide Template

~~~text
1. Overview / upgrade objective
2. Applicability / affected consumers and operations
3. Timeline and version support conditions
4. Before/after contract (HTTP request/response/error examples)
5. Mapping of fields, statuses, units, and headers
6. Authorization, idempotency, and side-effect risks
7. Code, SDK, and configuration update steps
8. Sandbox testing and contract verification
9. Canary/rollout and monitoring
10. Rollback or forward-fix procedures
11. FAQ, known issues, support/escalation
12. Change ID and links to changelog & OpenAPI snapshots
~~~

Guides must be **self-contained**—never forcing developers to open dozens of tickets to obtain schemas or compatibility rules.

### 10.2. Cover More Than the Happy Path

Guides showing only `200` successes leave integrations fragile. Cover validation errors, `401/403`, `409/412`, `429`, `503/504`, network timeouts, duplicates/idempotency, pagination boundaries, and webhook retries **matching the real risks of the change**.

## 11. Running Example: Migrating Order Creation from Sync to Async

Suppose Partner A uses Orders API v1:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-501", "quantity": 2 }]
}
~~~

v1 response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord-501

{
  "orderId": "ord-501",
  "status": "CREATED"
}
~~~

v2 introduces background processing when inventory coordination is required:

~~~http
POST /v2/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: create-order-partner-a-781
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-501", "quantity": 2 }]
}
~~~

Illustrative v2 response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v2/operations/op-701

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v2/operations/op-701"
}
~~~

**Compatibility break:** Legacy clients expecting `orderId` immediately in the POST response now receive `operationId`. Changing only the URL without updating flow logic causes clients to treat orders as failed or resend POSTs and duplicate orders.

### 11.1. Changelog Entry for This Change

~~~yaml
changeId: ORDERS-CHANGE-2027-021
api: Orders API
category: breaking
status: announced
sandboxAvailableAt: "2027-03-01T00:00:00Z"
productionTargetAt: "2027-05-01T00:00:00Z"
scope:
  - "POST /v2/orders"
consumerActionRequired: true
summary: "Order creation may respond with 202 and process asynchronously"
migrationGuide: "/guides/migrations/orders-v1-v2"
supportCategory: "Orders API integration"
~~~

This YAML is an **illustrative changelog governance example**, not standard OpenAPI or course metadata.

### 11.2. Status Endpoint Response

~~~http
GET /v2/operations/op-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "SUCCEEDED",
  "result": {
    "orderId": "ord-501"
  }
}
~~~

A status GET can return HTTP `200` with `status=FAILED`. That means **the GET succeeded while the business job failed**. Guides must tell clients how to distinguish and handle both outcomes.

## 12. Detailed Migration Table for Order Creation

| Step | v1 client | v2 client |
| --- | --- | --- |
| Prepare request | Order body | Body plus stable `Idempotency-Key` |
| Send request | POST v1 | POST v2 |
| Handle initial response | `201` + `orderId` | `202` + `operationId`/`statusUrl` |
| Track completion | Not needed for immediate success | GET operation until terminal status |
| Use result | Use `orderId` right away | Use `orderId` only once `SUCCEEDED` |
| Validation errors | v1 error schema | v2 error schema/contract |
| Timeout after POST | Outcome potentially uncertain | Query by key/business ID; never mint new intent |
| Limits | Legacy policy | `429`, `Retry-After`, quota/poll budgets per contract |
| Cancel | v1 workflow | Operation cancel API if supported and permitted |

### 12.1. Before/After Client Pseudocode

Before:

~~~text
response = POST /v1/orders
assert response.status == 201
orderId = response.body.orderId
markOrderCreated(orderId)
~~~

After:

~~~text
intent = loadOrCreateBusinessIntent(externalOrderId)
key = stableIdempotencyKey(intent)

response = POST /v2/orders with key
if response.status == 202:
    operation = monitorById(response.body.operationId)
    if operation.status == SUCCEEDED:
        markOrderCreated(operation.result.orderId)
    else if operation.status == FAILED:
        handleDomainError(operation.error.code)
    else:
        keepPendingAndReconcile()
else if response is network timeout:
    markOutcomeUnknown()
    reconcileByIntentOrKeyBeforeRetry()
else:
    handleAccordingToNewContract()
~~~

This is **pseudocode**, not a production SDK. Real clients must also handle auth, deadlines, `404/410` status lookups, job retention, `429/503`, and cancellation.

### 12.2. Idempotency Semantics Are Mandatory

Partner A might miss the `202` response even though the server accepted the order. Resending POST under a different intent or key can create duplicate orders. The v2 contract must publish **idempotency scope, TTL, payload matching, concurrency handling, and result lookup**—never merely claim "having the header makes it safe."

### 12.3. Never Treat `202` as `CREATED`

UIs should show **"Order processing"** for `QUEUED`/`RUNNING` instead of "Order created" before a business outcome exists. Completion webhooks help, yet never replace a status endpoint when notifications drop.

## 13. Migration Guides Must Cover Errors and Recovery

API upgrades commonly adjust error contracts:

| Scenario | Typical response | Client action |
| --- | --- | --- |
| Invalid body | `400/422` | Fix request; avoid unbounded retries |
| Missing/expired token | `401` | Refresh/reacquire credentials per policy |
| Insufficient tenant/scope permission | `403/404` per policy | Stop or request valid permissions |
| Business conflict | `409` | Read state and adjust intent |
| `If-Match` mismatch | `412` | Re-fetch via GET and merge safely |
| Missing required precondition | `428` | GET ETag then send conditional request |
| Rate limited | `429` | Honor `Retry-After`/backoff if supported |
| Temporary service failure | `503` | Bounded retry avoiding duplicate side effects |
| Gateway timeout | `504` | Never assume backend rollback; reconcile |
| Lost response at client | No HTTP status | Record `UNKNOWN`, look up before resending |

### 13.1. Problem Details Example in Migration Guides

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.net/problems/idempotency-conflict",
  "title": "Idempotency key already used for another request",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "Cannot reuse the same key with a different payload."
}
~~~

`code` is an **illustrative extension** defined per RFC 9457; clients should branch on **stable error codes**, never parsing human-oriented `detail` strings.

### 13.2. Guides Must Provide a Diagnostic Path

Saying "contact support on error" is not enough. Before filing a ticket, developers should know how to:

1. Check URI/method, `Content-Type`, API/SDK version, and environment.
2. Capture `requestId`, `operationId`, and `eventId` where present.
3. Verify token scopes and audience **without pasting raw tokens into support**.
4. Inspect error codes, `Retry-After`, job states, and caller permissions.
5. Reconcile business IDs on timeouts rather than retrying with a new intent.
6. Compare against sandbox examples and documented expected responses.
7. If unresolved, submit a ticket containing a **minimal, redacted reproduction**.

## 14. Pagination and Collection Migration Guides

A list API might migrate from `offset` to `cursor`. Saying only "replace `offset` with `cursor`" is inadequate because cursors are **server-issued opaque tokens**, not arbitrary encoded offsets.

v1:

~~~http
GET /v1/orders?limit=100&offset=100&sort=createdAt HTTP/1.1
Authorization: Bearer <access-token>
~~~

v2:

~~~http
GET /v2/orders?limit=100&cursor=<cursor-from-previous-response> HTTP/1.1
Authorization: Bearer <access-token>
~~~

The guide must explain:

- How to read `nextCursor` and detect traversal completion.
- Whether cursors bind to filters, sorting, tenant, and snapshots.
- Cursor TTL, resume capabilities, and expired-cursor error handling.
- Whether records can be inserted or deleted across multi-page scans.
- How to prevent skips or duplicates via checkpoints and business keys.
- Whether default sort, `maxLimit`, date ranges, or null filtering changed.
- How to verify full batch/ETL completeness, not just `200` HTTP statuses.

### 14.1. ETL Verification Template

~~~text
Test dataset:
  - 1,005 orders with multiple records sharing identical createdAt
  - Concurrent inserts and deletes between page fetches
  - Multiple tenants with scoped permission filtering
  - Expired cursor and post-timeout retry scenarios

Expected outcomes:
  - All authorized order IDs captured per contract scope
  - Zero unintended duplicates
  - Total monetary amounts and quantities reconcile with source
  - Clean checkpoint and resume after failure
~~~

Adjust verification goals to your consistency model. If the contract promises only **eventual consistency**, align reconciliations to appropriate snapshot/watermark instants rather than demanding guarantees the API never offered.

## 15. Migration Guides for Webhooks and Async Operations

Because providers push webhooks to consumer URLs, schema or event changes often impact different teams than REST API callers.

### 15.1. Essential Webhook Migration Topics

| Item | What must be documented |
| --- | --- |
| Event types | Renamed, added, or retired event names |
| Schemas | Before/after, nullability, enums, versions, snapshot vs delta |
| Authentication | Signature calculation, raw body, timestamps, secret rotation |
| Delivery | Which HTTP `2xx` counts as ACK, timeouts, retry schedule |
| Idempotency | Whether `eventId` stays constant across retries; dedup retention |
| Ordering | Per-resource sequence/version; handling out-of-order arrivals |
| Replay | Which schema applies to old DLQ or manually replayed events |
| Subscriptions | Subscribing to v2 first; cutover schedule for v1 |
| Support | Reporting missed/double deliveries with `eventId`/`attemptId` |

### 15.2. Never Cut Over Old Events Before Consumers Are Ready

If `order.paid.v1` renames to `order.payment-confirmed.v2`, legacy consumers may listen only to `order.paid.v1`. Emitting both events in parallel eases migration yet introduces **double side-effect risks** if one consumer processes both. Guides must publish exact mappings, event correlation IDs, and deduplication rules.

### 15.3. Missed Notifications Need a Reconciliation Path

Webhooks can arrive late, repeat, or drop if receivers stay offline past the retry horizon. Guides must document **`GET` operation/business state** or event replay/listing APIs rather than letting webhooks become the sole source of truth.

## 16. Turning Migration Guides into Phased Execution Checklists

Code snippets alone do not help B2B teams measure migration progress. Provide a phased flow:

~~~mermaid
flowchart TD
    A["Inventory active clients, jobs, SDKs, and webhooks"] --> B["Read changelog + v1/v2 mapping"]
    B --> C["Update code and config on migration branch"]
    C --> D["Run contract tests + sandbox"]
    D --> E{"Data and error scenarios pass?"}
    E -->|"No"| F["Fix integration, ask support if needed"]
    F --> D
    E -->|"Yes"| G["Canary per consumer/tenant"]
    G --> H["Measure HTTP and business outcomes"]
    H --> I{"Zero regressions?"}
    I -->|"No"| J["Pause/rollback/forward-fix per runbook"]
    J --> D
    I -->|"Yes"| K["Expand production rollout"]
    K --> L["Verify v1 usage drops and close migration"]
~~~

### 16.1. "Code Updated" Does Not Mean Migration Complete

Consumers often still run legacy monthly batch jobs, offline mobile apps, old webhook subscriptions, or stale caches calling v1. **Verify every integration path**, not just one passing build.

### 16.2. Define Concrete Acceptance Criteria

Example:

~~~text
- All primary traffic runs on v2 in sandbox.
- Simulated POST timeouts create zero duplicate orders.
- 429/Retry-After avoids retry storms.
- 202 operations poll cleanly to terminal states.
- 409/412/422 errors are classified accurately.
- v2 webhooks verify signatures, deduplicate, and replay safely.
- Month-end ETL reconciles exact record counts and totals.
- Zero 4xx/5xx spikes, timeouts, or customer regressions past guardrails.
- Each consumer owner signs off migration with test evidence.
~~~

Tailor criteria to real business commitments rather than treating one sample list as universal.

## 17. Support Contacts: Named Accountability, Not an Anonymous Form

A generic "Contact Us" form fails integrations with real dependencies. Integrators need to know **which channel handles each issue type, who owns triage, when responses happen, and how progress is tracked**.

### 17.1. Separating Support Roles

| Role | Primary responsibility | What they should not absorb by default |
| --- | --- | --- |
| **API product owner** | Contract decisions, roadmap, compatibility, release schedules | Debugging individual packet traces |
| **API technical owner** | Explaining behavior, specs, limits; confirming bugs | Unilaterally changing partner business policy |
| **Developer Support / Partner Engineering** | Intake, guidance, triage, ticket tracking | Replacing missing basic documentation endlessly |
| **SRE/Operations** | Availability/latency incidents, incident response, rollbacks | Approving out-of-scope business semantics |
| **Security / IAM** | Tokens, permissions, secrets, suspected abuse or leaks | Receiving raw secrets in ordinary tickets |
| **SDK maintainers** | Library bugs, generated clients, runtime compatibility | Promising unannounced server behavior |
| **Consumer owner** | Providing reproductions, testing fixes, scheduling upgrades | Guessing provider backend internals |
| **Business escalation owner** | Prioritizing order, payment, or reconciliation risk | Bypassing technical incident triage |

Small teams can combine hats, yet **the API owner and accountable queue must always be named** even as on-call staff rotate.

### 17.2. Route Contacts by API and Issue Type

Example:

~~~text
Orders API
  - Reference / changelog: Developer Portal > Orders
  - Integration questions: Developer Support > Orders
  - Production outages: Incident channel / on-call per contract
  - Security disclosures: Dedicated restricted security channel
  - SDK issues: Java/Python SDK support category
  - Migration exceptions: API owner + partner success
~~~

Channel names are illustrative. Never invent personal emails or accounts in docs; links must be **verified and maintained by the API owner**.

### 17.3. Avoid Single-Person Bottlenecks

Writing "ping Engineer X" breaks the moment that engineer switches teams or goes on leave. Use team aliases/queues, backup owners, on-call rotations, and handoff procedures; naming leads is fine only alongside durable team channels.

## 18. Routing Support Requests: Questions, Integration Bugs, Incidents, or Security?

Not all support requests carry equal urgency.

| Category | Example | Recommended routing |
| --- | --- | --- |
| **Documentation question** | "Can `nextCursor` be null?" | KB/FAQ and Developer Support |
| **How-to / migration** | "How do I update SDK 2.x for `202` flows?" | Migration guides, code samples, partner engineering |
| **Contract ambiguity** | Docs state `409` while API returns `412` | API owner verifies spec vs implementation |
| **SDK bug** | Deserializing new enum throws exception | SDK maintainer + API owner if contract-related |
| **Production incident** | API spikes `503`, blocking orders | Incident/on-call process; never wait in FAQ queues |
| **Data correctness issue** | Batch drops orders or duplicates payments | Business-critical + engineering triage/reconciliation |
| **Access and credentials** | Token audience or scope mismatch | IAM/Security and verified owner |
| **Vulnerability report** | Apparent cross-tenant order exposure | Restricted security disclosure channel |
| **Change request** | Requesting a new filter or export format | Product backlog / feature requests |
| **Migration exception** | Requesting sunset extension for quarter close | API owner + risk/business approval |

### 18.1. Severity Tiers Must Reflect Real Business Impact

Do not mark every `500` as Sev-1, nor dismiss `200` failures as trivial. A batch returning `200` while silently dropping financial records warrants faster escalation than a sandbox `503`.

Illustrative severity tiers:

~~~text
Critical: Security, financial, or data-integrity risk, or critical business flow outage.
High: Major production integration degraded with limited workaround.
Normal: Reproducible bug with viable workaround or low impact.
Question: Clarification or documentation improvement.
~~~

**Do not invent fake response SLAs** in study examples. Real API providers publish support hours, service tiers, and incident channels **matching actual contracts**—distinguishing first-response targets from final-resolution targets.

### 18.2. Support Hours and Incident Coverage Differ

Developer Support may staff business hours, whereas payment systems demand 24/7 on-call coverage. Docs must clearly separate **general support hours, escalation criteria, time zones, and emergency channels** so production outages never land in next-day inbox forms.

## 19. High-Quality Tickets: Actionable Without Leaking Data

A ticket saying "API is broken" stalls investigation. Provide a copyable template:

~~~yaml
issueType: integration-bug
apiProduct: Orders API
apiVersion: v2
environment: production
observedAt: "2027-05-06T10:15:00Z"
routeTemplate: "POST /v2/orders"
clientApplication: "partner-a-orders"
sdkVersion: "java-sdk-3.4.1"
httpStatus: 409
errorCode: "IDEMPOTENCY_KEY_REUSED"
requestId: "req-901"
operationId: "op-701"
impact: "One order cannot confirm outcome on client"
expected: "Retrying same intent returns reconciled outcome"
actual: "Conflict raised when client sent body with different quantity"
reproduction: "Sandbox fixture ref: example-781 (contains no real data)"
knownWorkaround: "Look up operation by business reference"
~~~

This is a **sample ticket**, not a rigid schema. In real tickets, submit only fields permitted and safe to share.

### 19.1. Most Useful Details

- Timestamp with timezone plus environment and region.
- HTTP method + **route template**, API version, SDK version.
- HTTP status, error code, and `requestId` (if available).
- `operationId`/`eventId` for async/webhook flows, subject to permissions.
- Expected vs actual behavior citing the exact doc version.
- Minimal **redacted** or synthetic reproduction.
- Frequency, blast radius, business impact, and active workarounds.
- Related changelog ID or guide section.

### 19.2. Never Include in Standard Tickets

- Raw `Authorization: Bearer ...`, refresh tokens, or API keys.
- Passwords, private keys, webhook HMAC secrets, or long-lived signatures.
- Full order payloads containing customer names, phones, or street addresses.
- Payment payloads or sensitive financial data beyond diagnostic need.
- Signed download URLs granting data access to anyone holding the link.
- Other tenants' PII or unredacted screenshots.

**If sensitive data is ever needed for deep investigation, use dedicated secure support channels/policies**, never asking callers to "paste your token into the ticket."

### 19.3. Tie Reproductions to Contracts, Not Just Stack Traces

An SDK crash parsing `status=RETURNING` should attach **schema version, minimal JSON fixture, and parser config** rather than 200 lines of stack trace alone—clarifying whether the bug lies in the provider, SDK, or consumer code.

## 20. Ticket Lifecycles and Escalation Mechanics

A support workflow can be modeled as:

~~~mermaid
flowchart TD
    A["Consumer submits request with requestId/contract"] --> B["Support intakes and verifies scope"]
    B --> C{"Classify"}
    C -->|"Question"| D["Explain, link guide/FAQ"]
    C -->|"Contract/SDK bug"| E["Reproduce and route to technical owner"]
    C -->|"Incident"| F["Trigger on-call/incident process"]
    C -->|"Security"| G["Route to restricted disclosure channel"]
    E --> H["Confirm bug and mitigation"]
    F --> H
    D --> I["Consumer confirms resolution"]
    H --> J["Deploy fix, workaround, or doc update"]
    J --> K["Verify and publish status"]
    K --> I
    I --> L["Close ticket, link KB/changelog"]
~~~

### 20.1. Suggested Ticket States

~~~text
OPEN
  -> TRIAGED
  -> INVESTIGATING
  -> WAITING_FOR_CONSUMER
  -> FIX_READY
  -> VALIDATING
  -> RESOLVED
  -> CLOSED
~~~

Not every ticket passes through every state. What matters is **consumers always see who owns it, what action is expected next, and when the next update arrives**.

### 20.2. Escalations Need Clear Triggers

Examples:

- Impact to money, reconciliation, or data loss: escalate to **business + incident owners**.
- Missed commitment in support response window: escalate to **team lead / on-call per contract**.
- Suspected broken access control or cross-tenant leak: trigger dedicated **security process**.
- Multiple tickets clustering on one recent change: escalate to **API owner** to evaluate rollback or notices.
- Partner unable to meet sunset deadline: route to **migration exception review**, not generic technical triage.

### 20.3. Never Mark Tickets "Resolved" Before Verifying Business Outcomes

"Fix deployed" does not mean stuck transactions are clean. For duplicate-order bugs, support should help consumers **reconcile, clean state, and prevent recurrence** per runbook—not merely hand over a patched SDK.

## 21. Troubleshooting Docs: From Symptoms to Safe Actions

Self-service troubleshooting guides should group by **observable symptoms**.

| Symptom | Check first | Actions to avoid |
| --- | --- | --- |
| `401` | Token issuer, audience, and expiry | Sending live tokens to support |
| `403`/`404` | Scopes, tenant, resource authorization | Guessing other tenant IDs |
| `400`/`422` | Schema, types, null vs missing, media type | Tight-loop retrying identical requests |
| `409` | Domain error code and current state | Treating all `409`s as transient |
| `412`/`428` | ETag/`If-Match` and required preconditions | Swapping new ETag onto stale body without merging |
| `429` | Quotas, `Retry-After`, attempt counts | Burst-retrying without jitter |
| `503`/`504` | Service health, operation outcome, idempotency | Assuming POST rolled back |
| POST timeout | Business ID, idempotency key, operation status | Minting a new business intent immediately |
| `202` with unfinished job | `GET` operation, deadlines, terminal states | Treating `202` as `SUCCEEDED` |
| Duplicate webhooks | `eventId`, delivery ACKs, inbox dedup | Running business side effects twice |
| Invalid webhook signature | Raw body bytes, timestamp, secret version | Disabling signature verification in prod |
| Expired cursor | TTL, filter/sort scope, checkpoints | Decoding/editing opaque cursors |
| Missing data post-migration | Filters, pagination, scope, consistency | Checking `HTTP 200` only and closing ticket |

### 21.1. Decision Tree When POST Times Out

~~~mermaid
flowchart TD
    A["Order-creation POST times out"] --> B{"Received reliable HTTP response?"}
    B -->|"Yes 201/202"| C["Handle per contract and operation status"]
    B -->|"No"| D["Record UNKNOWN_OUTCOME"]
    D --> E["Look up by idempotency/business ID"]
    E --> F{"Operation/order exists?"}
    F -->|"Yes"| G["Reconcile status; never duplicate"]
    F -->|"Unclear"| H["Bounded lookup retries and escalate"]
    F -->|"Contract proves never accepted"| I["Retry same intent/key when safe"]
~~~

Never skip **`UNKNOWN_OUTCOME`** just to display a cleaner "failed" message in the UI. If the server committed before dropping the reply, submitting a new intent causes duplicate side effects.

### 21.2. Guides Must Show How to Verify Resolution

A strong KB article does not stop at "increase timeout to 10 seconds"; it instructs verifying **final business results, retry counts, p95/p99 latency, and zero duplicates**. Transport tweaks alone do not fix corrupted records.

## 22. Changelogs and Support Must Connect to Incident Communication

When an intentional change causes a production incident, three communication streams operate together:

1. **Changelog:** what changed or is rolling out, scope, and intended behavior.
2. **Incident updates:** active failure, blast radius, recovery status, and immediate mitigations.
3. **Post-incident documentation:** root cause, contract/doc updates, follow-ups, and operational lessons.

### 22.1. Never Bury Incidents Inside One Changelog Line

If v2 triggers regional `503`s, consumers need **active incident alerts stating affected regions and next update times**, not a quiet changelog note claiming "performance improvements."

### 22.2. Do Not Turn Every Bug Fix into a New API Version

A bug fix restoring documented behavior rarely needs a new major API version, though it may need a changelog/incident notice if clients relied on the buggy behavior. If a fix alters live semantics many clients depend on, evaluate compatibility and notify upfront.

### 22.3. Incident Timelines Require One Source of Truth

Publish clear timestamps for detection, impact start, mitigation, recovery, and closure. Never send conflicting timelines across status pages, portals, support, and changelogs without explanation.

## 23. Matching Notification Channels to Consumer Types

APIs serving diverse consumers cannot rely on the developer portal alone.

| Channel | Useful for | Pitfalls to avoid |
| --- | --- | --- |
| Developer portal | Canonical docs and history | Inactive readers never check back |
| Technical contact email | B2B partners and dated migrations | Stale emails missing current owners |
| Partner dashboard | Identifying client IDs still on old versions | Leaking cross-tenant metrics |
| RSS/Atom/feeds | Automated notification ingestion | Subscribers ignoring breaking notices |
| SDK warnings/changelogs | Developers upgrading libraries | Old pinned binaries never read new notes |
| HTTP metadata | Clients/gateways seeing signals inline | Developers may miss response headers |
| Incident/status channels | Urgent production outages | Mixing outages with planned changes |
| Security advisories | Credentials/vulnerabilities | Disclosing exploit details before remediation |
| Support account managers | Key partners needing upgrade help | Single-person dependencies without shared queues |

### 23.1. Scoped Notification Subscriptions

Consumers may subscribe strictly to **Orders API**, **shipment webhooks**, or **breaking/security** alerts rather than noisy internal releases. Strike a balance between missing vital notices and spamming subscribers into ignoring alerts.

### 23.2. "Notified" Differs from "Migrated"

An email open or link click does not prove a client upgraded. Even if dashboards mark `ACKNOWLEDGED`, still verify `CANARY`, `MIGRATED_VERIFIED`, or equivalent production evidence before shutting off old versions.

### 23.3. Communicate Schedule Shifts Across Every Channel

If a sunset date moves, update **the canonical calendar, changelog, migration guide, emails/dashboards, and related HTTP headers** with clear rationale. Never silently edit an old post while partners continue working toward the original deadline.

## 24. Changelogs for Retirement: Deprecation, Sunset, and Removal

Each term has a distinct meaning:

- **Deprecation:** discouraged from new use, yet still operational.
- **End of support:** change in contractual support commitments.
- **Sunset:** planned date when the resource/capability ceases availability.
- **Removal:** interface actually removed or disabled.

An API might return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://docs.example.net/migrations/orders-v2>; rel="deprecation"

{
  "id": "ord-501",
  "status": "PAID"
}
~~~

**Deprecation** per RFC 9745 uses a Structured Field Date such as `@1798761600` (illustrative `2027-01-01T00:00:00Z`). **Sunset** per RFC 8594 uses an HTTP-date. These headers are informational signals—they do not auto-shut-down servers on that date, nor replace complete migration guides.

### 24.1. Do Not Automatically Assume Removal Means `410`

`410 Gone` fits when a resource is permanently removed and that status is intended to be known. Yet there is no rule forcing every sunset endpoint to return `410`, nor should errors expose existence of cross-tenant resources. Pick `404`/`410`/error payloads per HTTP semantics and policy.

### 24.2. Deprecation Changelogs Must State Exact Scope

If only Java SDK 1.x reaches end-of-support while Orders API v1 stays active, **never emit API-wide `Sunset` headers** that trick all consumers into expecting an endpoint shutdown.

### 24.3. Handling Exceptions

Partners occasionally receive contract-approved extensions based on risk. Changelogs still reflect general policy; partner dashboards/support track exceptions **with explicit owners, scope, and expiry** without exposing one partner's terms to others.

## 25. Correction Process When Changelogs or Guides Are Wrong

Documentation is not infallible. Wrong examples or shifted rollout dates must be corrected transparently.

### 25.1. Common Mistakes

- Changelog lists a field as `optional` while production requires it.
- SDK guide promises `201`, while a feature flag returns `202`.
- HMAC example hashes parsed JSON while server signs raw request bytes.
- Docs list `RESOURCE_CONFLICT`, while live API returns `ORDER_STATE_CONFLICT`.
- Sandbox link breaks or requires a different scope.
- Production date slips relative to the announcement.

### 25.2. Documentation Bug vs Runtime Bug

If docs erred while the API executes the approved contract, fix the docs and issue a **docs correction** notice. If the API diverged from the contract, treat it as an **implementation defect or contract change**—never quietly rewrite docs to bless an unapproved breaking behavior.

### 25.3. Leave an Audit Trail for Corrections

~~~text
CHANGE ID: ORDERS-CHANGE-2027-021
Correction published at: 2027-04-05T09:00:00Z
Previous text: "GET /operations returns 201 after completion"
Corrected text: "GET /operations returns 200 with status=SUCCEEDED"
Reason: Documentation example error; no API behavior change
Action: No migration step changes required
~~~

If a correction alters consumer engineering decisions, **proactively notify** audiences who received the erroneous version rather than quietly editing the web page.

### 25.4. Preserve Important Historical Permalinks

Any permalink cited in tickets or incident reviews must stay valid or redirect cleanly to the updated entry—never returning `404` after a docs site reorganization.

## 26. Measuring Documentation Quality by Integration Completion

Page counts, example counts, and page views do not prove integrators succeed.

### 26.1. Helpful Metrics

| Metric | Question | Blind spot |
|---|---|---|
| Time to first successful API call | How quickly do newcomers make a working call? | One `200` does not prove workflow correctness |
| Time to complete integration | How long to finish end-to-end use cases? | Depends on domain complexity |
| Repeated support questions | Which topics remain unclear? | May reflect search/navigation gaps rather than missing text |
| Broken link/example failures | Are docs internally consistent? | Automated checks miss business semantics |
| Migration completion per consumer | Who finished moving v1→v2? | Self-reports may mismatch live traffic |
| `4xx`/`5xx` post-change | Did an update trigger regressions? | Silent data bugs may return `200` |
| SDK deserialization failures | Did new schemas/enums break old clients? | Visible only where client telemetry reports |
| Webhook delivery errors/DLQ | Do receivers honor the new contract? | Receivers may still duplicate after `2xx` |
| Support first response & resolution | Do queues meet SLAs? | Fast replies do not guarantee accurate fixes |
| Business reconciliation accuracy | Do records and money balance end-to-end? | Requires trusted reconciliation sources |

### 26.2. Feed Support Trends Back into Docs

If dozens of tickets ask "why did POST return `202`?", **add guidance right inside the `202` section and SDK examples** instead of pasting identical replies into tickets indefinitely.

### 26.3. Optimize Searchability

A great guide that cannot be found under searches for "timeout," "async order," "API 202," or specific error codes loses practical value. Maintain metadata, tags, redirects, tables of contents, and links from error docs.

### 26.4. Respect Privacy in Telemetry

Docs and support telemetry must follow privacy, data minimization, and retention rules. Never capture raw tokens, sensitive query strings, or individual browsing histories merely to inflate "docs adoption" metrics.

## 27. OpenAPI 3.1 and Support Links: Integration Example

OpenAPI can reference **support contacts** under `info.contact` alongside operations, statuses, and schemas. Abbreviated example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 2.0.0
  description: >
    Interface for creating and tracking orders. See changelog and
    migration guides on the service's official developer portal.
  contact:
    name: Orders API Developer Support
    url: https://docs.example.net/support/orders
servers:
  - url: https://api.example.net
paths:
  /v2/orders:
    post:
      summary: Create an order or accept an order creation operation
      operationId: createOrder
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              properties:
                externalOrderId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Order created synchronously per contract
        "202":
          description: Accepted for asynchronous processing
          headers:
            Location:
              description: Operation status URI
              schema:
                type: string
        "409":
          description: Business or idempotency conflict
        "422":
          description: Invalid payload content
        "429":
          description: Rate limit exceeded
  /v2/operations/{operationId}:
    get:
      summary: Look up operation outcome
      operationId: getOperation
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Operation state, including FAILED
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status]
                properties:
                  operationId:
                    type: string
                  status:
                    type: string
                    enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
                  result:
                    type: object
                  error:
                    type: object
        "404":
          description: Not found or undisclosed
~~~

This example **is not a production-complete OpenAPI spec**: it omits security schemes, full error response schemas, `Idempotency-Key` rules, polling, tenant policies, and descriptions. `example.net` URLs are placeholders. Support contacts must be genuinely staffed by the provider.

### 27.1. `info.contact` Alone Is Insufficient for Escalation

It links to a support portal, yet cannot capture **incident routing, security disclosure, support hours, severity tiers, or per-API ownership**. Maintain dedicated support docs instead of stuffing everything into `info.description`.

### 27.2. Changelogs Should Link to OpenAPI Snapshots

Entries should point to before/after OpenAPI snapshots or verified diffs so developers can run automated tooling. Still write **behavioral rules and migration steps** in clear prose.

### 27.3. Sample Code Needs Environment Warnings

Keep live tokens out of examples. URIs, request IDs, secrets, and idempotency keys are illustrative; interactive tutorials must use **dedicated least-privilege sandbox credentials**.

## 28. Case Study: Partner Breaks After Upgrading SDK—Would Better Changelogs Have Helped?

Partner A used Java SDK 2.x to sync orders from Provider B. Team B shipped API v2 and Java SDK 3.x adding asynchronous order creation.

### 28.1. Before Upgrading

A called POST expecting `201` + `orderId`:

~~~text
response = ordersClient.createOrder(input)
saveOrderId(response.getOrderId())
~~~

Legacy error-code retries had run smoothly for years in A's production.

### 28.2. Overly Vague Changelog

Suppose the changelog read only:

> "Orders API upgraded. Java SDK 3.0 available. Better performance."

A saw nothing about `202`, `operationId`, error changes, idempotency, or callback rules. They upgraded the SDK while keeping old logic—causing orders to be marked "failed" whenever `orderId` was absent.

### 28.3. Actionable Changelog Highlighting Differences

~~~text
Change ID: ORDERS-CHANGE-2027-021
Impact: BREAKING for synchronous create-order clients
Before: POST /v1/orders -> 201 + orderId
After:  POST /v2/orders -> 201 or 202 + operationId
Required:
  - Poll GET /v2/operations/{operationId} if 202
  - Use stable Idempotency-Key across attempts
  - Handle business status FAILED independently of HTTP 200
  - Reconcile on timeout; do not create new intent
Java SDK:
  - Min supported migration example: 3.x
Docs:
  - /guides/migrations/orders-v1-v2
  - /reference/orders-v2
Support:
  - Orders API Developer Support
~~~

If v2 exclusively returns `202`, state **"returns `202`"** rather than "`201` or `202`"; keep announcements exact per environment and feature flag.

### 28.4. Reproducible Support Ticket

A opened a ticket containing:

- `clientApplication=partner-a-order-sync`.
- SDK 3.x, production, method, and route.
- `requestId` of the creation call.
- HTTP `202` and redacted response.
- Expected "immediate `orderId`"; actual "only `operationId`."
- Potential duplicate job/order creation history.

Support matched the change ID and guide, instructing A to **look up existing operations before retrying** to halt duplicates. If the server genuinely differed from the spec, the API technical owner verified and corrected contract/docs.

### 28.5. After Remediation

A added contract tests across `201/202/409/429/504`, verified terminal job outcomes and business totals, and canaried per tenant. B updated the KB with "Why doesn't v2 POST return `orderId` immediately?" to curb repeat tickets.

### 28.6. Key Lesson

Changelogs provide **change signals**; guides provide **upgrade steps**; support provides **recovery and contract feedback**. Without all three, consumers end up guessing how changing APIs behave.

## 29. Verification Matrix for Documentation, Migration, and Support

| Scenario | Expected outcome |
| --- | --- |
| Minor typo fix | Marked as docs correction; does not invent API behavior changes |
| Optional response field added | Notes impact for strict parsers and SDKs |
| Enum value added | Documents unknown-enum safe fallbacks; old clients tested |
| Required request field changed | Changelog flags breaking with concrete migration |
| Auth scope changed | Guide explains permission/credential setup without logging tokens |
| `201` changed to `202` | Guide covers operation polling and failure handling |
| Error format changed | Full mapping across status, code, and Problem Details |
| `If-Match` made mandatory | Explains GET ETag and handling `412/428` |
| Offset switched to cursor | Examples cover `nextCursor`, checkpoints, consistency |
| Webhook signature changed | Covers raw body, timestamps, secret rotation |
| Webhooks duplicated/reordered | Guide covers dedup and event version testing |
| Sandbox/production launch dates differ | Changelog clearly separates both dates |
| Partial tenant rollout | Entry avoids claiming global availability |
| Changelog schedule slips | All channels updated with correction history |
| Old guide URL | Permalink or redirect stays working |
| `/latest` API ref advances to v3 | v1→v2 guide remains pinned to exact versions |
| Docs contain raw bearer token | Secret scanner blocks publication |
| SDK sample lacks dependency/version | Example validator catches error |
| `401/403` troubleshooting | Explains valid auth without requesting raw tokens |
| Committed POST times out | Guide requires reconciliation, never blind new POST |
| Ticket lacks timestamp/`requestId` | Support requests non-sensitive diagnostic metadata |
| Ticket includes live token | Policy triggers redaction/quarantine |
| Critical production outage | Enters incident channel instead of waiting in FAQ queue |
| Cross-tenant leak report | Routed to restricted security disclosure channel |
| Repeated identical support questions | Feeds updates to KB/guides with audit trail |
| v2 deployed while v1 batch still runs | Migration is not marked verified |
| Old SDK fails parsing new enum | Contract tests on supported legacy clients catch it |
| `info.contact` URL in OpenAPI | Points to owned, active channel |
| Incident hits outside Developer Support hours | Docs route clearly to contracted on-call channel |
| v1 retired while v1 DLQ events remain | Replay/decoder plan covers legacy events |
| Migration leaves wrong business state | End-to-end outcome tests and reconciliation catch it |
| Guide says "retry" without bounds | Review mandates deadlines, backoff, and idempotency |
| Emergency security fix | Risk-proportional notice and migration without keeping vulnerability open |
| Closing ticket post-fix | Consumer provides verified business outcome evidence |
| Multilingual translated docs | Dates, error codes, and canonical links stay synchronized |

**Documentation testing must examine consumer behavior**, not merely Markdown rendering or HTTP 200 link checks. A syntactically valid JSON snippet misstating `202` semantics is still a severe bug.

## 30. Misconceptions to Avoid

| Misconception | Accurate view |
| --- | --- |
| "Changelogs are just commit lists." | Changelogs describe consumer-observable contract changes |
| "With OpenAPI, changelogs aren't needed." | OpenAPI omits timelines, impacts, and migration steps |
| "With a changelog, migration guides aren't needed." | Guides supply step-by-step code, error, and test procedures |
| "Adding a JSON field is always safe." | Strict parsers, ETLs, and nullability can break |
| "SDK 3.0 means API v3." | SDK, API, and deployment versions follow separate lifecycles |
| "Deployed means released to all tenants." | Rollouts may be canary, regional, or feature-flagged |
| "Changelogs should list only breaking changes." | Additive, operational, security, and doc corrections also matter |
| "Announcement date suffices; no effective date needed." | Consumers need exact per-environment changeover dates |
| "Guides only need success examples." | Errors, timeouts, retries, auth, and side effects are vital |
| "Switching URLs from v1 to v2 finishes migration." | Statuses, schemas, state machines, and rules may differ |
| "HTTP `200` from operation GET means job succeeded." | `200` can return `status: FAILED` |
| "`202 Accepted` returns final `orderId`." | May return only `QUEUED`/`RUNNING` |
| "Every `409` can be retried." | Must inspect error code and business state |
| "After timeout, just submit a new intent." | Outcome is unknown; look up via idempotency first |
| "Webhook `204` means receiver finished all business work." | Often means durable event acceptance only |
| "Send every question to one individual engineer." | Need team ownership, backups, and escalations |
| "More raw data in tickets makes debugging faster." | Strip secrets/PII or use secure channels |
| "SLA response time equals fix deadline." | First-response commitment differs from resolution |
| "Fix doc bugs silently." | Corrections altering consumer actions need change history and notices |
| "Good support replaces updating docs." | Repeat tickets signal missing doc improvements |
| "Ticket volume alone measures integration quality." | Track business outcomes and time-to-integration |
| "Opening an email means migration happened." | Acknowledgement differs from verified migration |
| "`Sunset` header shuts off the API automatically." | Headers only signal; servers execute cutovers |
| "Retiring an SDK retires the entire API." | Separate SDK support scope from API endpoints |
| "Compatibility obligates preserving unsafe behavior." | Security fixes may take priority with proper notice |

## 31. Self-Check Questions

**Q1.** An API adds `deliveryWindow` to JSON responses. Should the changelog state "no client impact"?

**Answer:** Not necessarily. Check strict parsers, SDKs, ETL pipelines, nullability, and data sensitivity; publish exact compatibility assumptions.

**Q2.** Why can't a changelog replace an OpenAPI reference?

**Answer:** Changelogs summarize deltas over time; references specify current requests, responses, headers, and schemas. Consumers need both.

**Q3.** When v1 POST returns `201` and v2 POST returns `202`, what must the migration guide cover?

**Answer:** Capturing `operationId`, polling status to terminal state, distinguishing HTTP `200` from business success, idempotency, and reconciling dropped responses.

**Q4.** Java SDK 3.x ships. Does that mean the API major version must become v3?

**Answer:** No. SDK version and API version are independent identifiers.

**Q5.** If production turns on a feature one month after sandbox, which date belongs in the changelog?

**Answer:** Publish both sandbox and production effective dates plus rollout/tenant scope—never one vague date.

**Q6.** A consumer asks how to recover from `412`. Is answering "retry PATCH" sufficient?

**Answer:** No. The client must `GET` the latest state and ETag, compare/merge edits safely, and then resubmit rather than overwriting with stale payloads.

**Q7.** Why include `requestId` when opening a support ticket?

**Answer:** Enables providers to trace the exact HTTP attempt without requiring raw access tokens or sensitive full payloads.

**Q8.** A partner suspects they can view another tenant's data. Should this go into a public FAQ ticket?

**Answer:** No. Route immediately to the restricted security disclosure/incident channel per policy.

**Q9.** Support deployed a code fix, yet business reconciliation still shows mismatches. Can the ticket close?

**Answer:** Not yet. Verify final data/side effects and reconcile remaining discrepancies first.

**Q10.** An announced rollout date slips by two weeks. What must happen?

**Answer:** Update the canonical schedule, changelog, migration guide, emails/dashboards, record a correction history, and notify affected consumers.

**Q11.** If a webhook returns `2xx` and the receiver's worker fails later, should the provider resend immediately?

**Answer:** Not by default. If `2xx` acknowledges durable acceptance, internal retries belong to the receiver; follow the published delivery contract.

**Q12.** Which KPIs evaluate migration guide effectiveness better than page views?

**Answer:** Integration pass rates on error/data tests, time-to-migrate, drop in repeat questions, accurate business outcomes, and clean reconciliations.

**Q13.** Why give every changelog entry a Change ID and permalink?

**Answer:** Enables exact cross-referencing across docs, support tickets, announcements, code/tests, and edit histories.

**Q14.** Should real tokens go into cURL snippets so partners test faster?

**Answer:** No. Use placeholders and instructions for minting least-privilege sandbox credentials.

## 32. Checklist for Managing Changelogs and Integration Support

- [ ] Maintain a **public/audience-appropriate changelog** with Change IDs and stable permalinks.
- [ ] Every entry states scope: API, method/path, fields, SDKs, webhooks, version.
- [ ] Classify changes as **informational, additive, breaking, behavioral, security, or operational**.
- [ ] Announcement, sandbox availability, and production effective dates include timezones.
- [ ] Entries state explicit statuses: announced, rolling out, released, deprecated, etc.
- [ ] Keep SDK versions, API versions, and backend builds cleanly separated.
- [ ] Provide before/after diffs when changing requests, responses, statuses, or semantics.
- [ ] Changelogs link to migration guides and exact versioned OpenAPI/reference snapshots.
- [ ] Migration guides open with **who is impacted and what they must do**.
- [ ] Cover field, enum, nullability, and unit mappings when data changes.
- [ ] Document migrating HTTP errors, Problem Details, retries, and auth.
- [ ] Document `201/202`, operation statuses, idempotency, and `UNKNOWN_OUTCOME` where relevant.
- [ ] Include pagination/cursor examples and ETL checks when changing collection queries.
- [ ] Cover webhook migrations: event types, schemas, signatures, retries, dedup, replays.
- [ ] Supply sandbox test cases/fixtures and business-outcome acceptance criteria.
- [ ] Include canary, rollback/forward-fix, and committed-data cleanup plans.
- [ ] Enforce Docs-as-Code reviews plus checks for examples, links, OpenAPI, and secrets.
- [ ] Maintain one canonical schedule source so dates never diverge across channels.
- [ ] Maintain correction logs when docs err or schedules move.
- [ ] Offer scoped change subscriptions on the portal/SDK/docs.
- [ ] Staff support contacts **per API and issue type**, with backup owners and escalation paths.
- [ ] Separate developer support, incident/on-call, and security disclosure channels.
- [ ] Publish support hours, severity tiers, and response commitments matching real contracts.
- [ ] Ticket templates capture method, route, version, timestamp, `requestId`, and reproduction.
- [ ] Never collect tokens, secrets, or unnecessary PII in standard tickets.
- [ ] Tickets track owners, statuses, team handoffs, and verified resolution confirmation.
- [ ] FAQ/troubleshooting cover `401/403`, `409/412`, `429`, `503`, timeouts, and webhooks.
- [ ] Turn recurring tickets into improvements to changelogs, guides, and SDK samples.
- [ ] Measure quality via integration success and data accuracy, not raw page views.
- [ ] Publish support policy, deprecation, and sunset changes with exact scope and dates.
- [ ] Verify migrations per consumer rather than assuming one generic app represents all.
- [ ] Support onboarding newcomers alongside maintaining legacy-version clients.

## 33. Key Takeaways and References

An API can have a thorough OpenAPI specification and still frustrate integrators if consumers **cannot see what changed, cannot find safe upgrade instructions, and do not know who owns help when problems hit**. Changelogs, migration guides, and support contacts are the three pillars that keep an API contract alive and evolvable in production.

**Changelogs** communicate observable changes, timing, scope, impact, and required actions. **Migration guides** turn those notices into concrete before/after steps, code, error handling, tests, rollouts, and safe rollbacks. **Support contacts** route questions, integration bugs, outages, and security risks to the right owners using sufficient non-sensitive diagnostics.

Manage documentation like a product: **with clear owners, versions, reviews, automated checks, notification channels, audit trails, and feedback loops**. The ultimate measure is never how many changelog pages were published, but whether consumers **understand the contract accurately, migrate safely, and keep business outcomes consistent as the API evolves**.

**Suggested references:** OpenAPI Specification 3.1 (specification, examples, `info.contact`, and `deprecated`); RFC 9110 (*HTTP Semantics*, status codes and `Retry-After`); RFC 9457 (*Problem Details for HTTP APIs*); RFC 9745 (*The Deprecation HTTP Response Header Field*); RFC 8594 (*The Sunset HTTP Header Field*); JSON Schema 2020-12; RFC 7386 (*JSON Merge Patch*); consumer-driven contract testing practices, Docs-as-Code, and API lifecycle governance. URIs, Change IDs, support categories, dates, responses, and workflows in this lesson are educational examples; confirm against real contracts and live systems before use.

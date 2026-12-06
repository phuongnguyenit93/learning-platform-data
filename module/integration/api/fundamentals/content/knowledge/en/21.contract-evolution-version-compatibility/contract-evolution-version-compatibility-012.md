# Assessing Impact on SDKs, Generated Code, and Long-Lived Clients

An API can change in ways the backend considers "minor": adding a JSON field, expanding an enum, renaming `operationId` in OpenAPI, or altering error handling. Requests and responses remain valid HTTP, and all new integration tests pass. Yet an iOS app released a year ago might crash on an unfamiliar enum; a regenerated Java SDK might no longer compile against existing caller code; a factory device still sends the prior payload format and cannot update immediately.

That is why **API compatibility must be tested from the perspective of clients that actually exist**, not simply by diffing two OpenAPI documents or testing only against the newest client. Contracts encompass data syntax, semantics, error behavior, authentication, and even assumptions baked into SDKs by code generators.

This lesson belongs to the chapter **Contract Evolution, Versioning, and Compatibility** in module **INTEGRATION_API_FUNDAMENTALS**. Following the goal of establishing foundations for designing APIs as inter-system communication contracts, it bridges request–response, HTTP, data types, versioning, security, reliability, performance, and long-term integration needs.

After this lesson, learners can distinguish protocol, source-code, binary, and semantic compatibility; assess schema changes against generated SDKs; spot risks in enums, nullables, optionals, discriminators, operation IDs, and numeric types; plan releases with long-lived old clients; and design evidence-based testing, monitoring, and rollbacks.

## 1. A "Non-Breaking API" Is Insufficient to Conclude Clients Will Not Break

Suppose an API returns order status:

```http
GET /v1/orders/ord_801 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Initial version:

```json
{
  "id": "ord_801",
  "status": "pending",
  "totalMinor": 450000,
  "currency": "VND"
}
```

A new server release begins also returning `riskTier`:

```json
{
  "id": "ord_801",
  "status": "pending",
  "totalMinor": 450000,
  "currency": "VND",
  "riskTier": "medium"
}
```

Looking solely at JSON, adding one property looks safe for old clients. Yet safety depends on how each client works:

- A client using lenient decoding and ignoring unfamiliar fields: usually keeps running.
- A client validating responses against the old schema with `additionalProperties: false`: may reject the entire response.
- An SDK whose decoder configures `failOnUnknownProperties`: may throw an exception.
- A client computing a signature/hash over raw JSON assuming an unchanging payload: may fail verification.
- A client applying a rule "any unknown field is a security error": behavior shifts deliberately.
- A newly regenerated SDK whose model constructor requires an extra parameter: **application code adopting the new SDK** may fail to compile even though old clients still parse responses.

Hence an assessment must answer at least two distinct questions: **Does the new server still serve already-deployed clients?** and **Does a new SDK stay compatible with SDK callers' application code?**

## 2. Five Layers of Compatibility to Evaluate Separately

| Layer | Diagnostic Question | Risk Example |
|---|---|---|
| **Wire/HTTP compatibility** | Are old requests still accepted and responses still readable? | Changing path, method, media type, headers, status |
| **Schema/data compatibility** | Do types, structures, required/optional flags, and values still fit old decoders? | Unfamiliar enum, new null, changing integer to string |
| **Source compatibility** | Does application code using the SDK compile after upgrading the SDK? | Renaming methods, adding required params, changing constructors |
| **Binary/runtime compatibility** | Can compiled apps still load/run against an updated library or runtime? | Altering binary signatures, ABI, deserialization |
| **Semantic/behavioral compatibility** | Do identical operations preserve prior meaning and side effects? | Changing total calculation, sort order, retry rules |

A change can stay compatible at one layer while breaking another:

- Keeping the HTTP endpoint while changing `operationId` in OpenAPI: **wire unchanged**, yet generated SDK method names change.
- Keeping a JSON string while adding an enum value: **JSON type unchanged**, yet exhaustive client switches break.
- Keeping `200` and the old schema while changing `totalMinor` from "tax-inclusive" to "tax-exclusive": **schema unchanged**, semantics broken.
- SDK refactoring model shapes to handle nullability better: **API unchanged**, SDK caller code needs edits.
- Server dropping a critical rate-limit header: body unchanged, yet client retry/throttling breaks.

**Never attach a blanket "backward compatible" label without stating compatible for whom, at which layer, and across which versions.**

## 3. Two Directions of Compatibility for Every Change

When server and client do not upgrade simultaneously, verify both directions.

| Scenario | What Must Be Proven | When Common |
|---|---|---|
| **Old client → New server** | New server still accepts old requests and returns usable responses | Mobile apps, partners on older SDKs |
| **New client → Old server** | New SDK/client avoids sending features unsupported by old servers during staged rollout | Blue/green, canary, multi-region, edge |
| **Old client → Old server** | Baseline continues working | Regression / rollback |
| **New client → New server** | New capabilities work end-to-end | Target release state |

If server APIs roll out everywhere ahead of clients, **old client → new server** dominates. In multi-region deployments or independent services, **new client → old server** also matters because servers do not upgrade all at once.

APIs do not need to support every combination forever. What matters is **publishing an explicit compatibility window** and testing every committed pair.

### 3.1. Asynchronous Deployment Diagram

```mermaid
flowchart LR
  A["Legacy client v1.3"] --> G["Gateway / API"]
  B["Mobile v2.1"] --> G
  C["Partner SDK v3.0"] --> G
  D["Offline device v1.0"] --> G
  G --> E["Current server release"]
  G --> F["Server release rolling out"]
```

A single backend deployment can receive requests from multiple client generations concurrently. Publishing a new mobile release never guarantees previously installed builds vanish immediately.

## 4. How OpenAPI Becomes an SDK's Public API Surface

OpenAPI defines operations, parameters, request bodies, responses, schemas, media types, and security. Code generators turn those definitions into **data types, client methods, property names, serializers, exceptions, validators, and docs**.

Abridged OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
components:
  schemas:
    Order:
      type: object
      required: [id, status, totalMinor]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, paid, cancelled]
        totalMinor:
          type: integer
          format: int64
```

A generator might produce (depending on language and tool):

```typescript
interface Order {
  id: string;
  status: "pending" | "paid" | "cancelled";
  totalMinor: number;
}

interface OrdersApi {
  getOrder(orderId: string): Promise<Order>;
}
```

`getOrder` comes from `operationId`. `enum` may become a union, enum class, or closed lookup converter. `required` may yield non-optional fields, required constructors, or runtime validators.

**OpenAPI is the input to codegen, yet concrete outputs are not determined solely by OpenAPI.** The same spec generates different SDK shapes across TypeScript, Java, Kotlin, C#, Swift, and Go, across generators, or across versions/configurations of the same generator. Thus no change can be declared "safe for all SDKs" from a YAML diff alone.

## 5. Is "Adding an Optional Field" Truly Safe?

Adding an optional response field is often assumed low risk:

```yaml
Order:
  type: object
  required: [id, status, totalMinor]
  properties:
    id:
      type: string
    status:
      type: string
    totalMinor:
      type: integer
    discountCode:
      type: string
      description: Optional discount applied to the order.
```

Check thoroughly:

1. Do old clients ignore unfamiliar fields or perform strict response validation?
2. Does an older schema enforce `additionalProperties: false` or configure decoders to reject unknown fields?
3. Does the new property alter the business interpretation of existing fields?
4. Does the new SDK alter constructors, equals/hash, serialization, or equality checks?
5. Will old servers ignore the new field **if the new SDK sends it on requests**, or reject with `400`?
6. When data comes from caches/CDNs, do bodies or representation versions update cleanly?

Some old clients treat unfamiliar fields as errors. For those systems, adding a field **does not guarantee runtime compatibility** even though an OpenAPI diff calls it additive.

### 5.1. Distinguish Response Additions From Request Additions

A new response field **can** be ignored by old clients. Yet if a new SDK lets callers set a new request field, calling an old server with it may cause rejection because the old server does not recognize the field.

Therefore distinguish:

| Change | Old client → New server | New client → Old server |
|---|---|---|
| Add response field | Often fine with tolerant parsers | Not directly sent in requests |
| Add **optional** request field accepted by new server | Old requests usually remain valid | New clients sending the field require updated server support |
| Add **required** request field | Highly breaking | New clients may talk to old servers depending on semantics |
| Add new operation/endpoint | No impact on old operations if behavior holds | New clients cannot call undeployed endpoints |
| Add response enum value | Old clients may crash/fail to handle | New SDK handles the value when received from new server |

**Optional in a request schema does not imply every older server recognizes that field.**

## 6. Required, Optional, Missing, and Null

In JSON, an **omitted field** and a **field set to null** are distinct states:

```json
{"id":"ord_801"}
```

```json
{"id":"ord_801","closedAt":null}
```

```json
{"id":"ord_801","closedAt":"2026-11-27T10:00:00Z"}
```

OpenAPI 3.1 uses JSON Schema semantics to express the distinction:

```yaml
type: object
required: [id]
properties:
  id:
    type: string
  closedAt:
    type:
      - string
      - 'null'
    format: date-time
```

Here `closedAt` **may be absent** (not listed under `required`) and **may be null** when present (type includes `'null'`). These two properties are orthogonal.

In OpenAPI 3.0, specs widely used `nullable: true`; migrating to OpenAPI 3.1 requires checking generator behavior because schema syntax shifts and tools rarely upgrade evenly.

### 6.1. Required/Nullable Changes and Risks

| Change | Risk to Clients |
|---|---|
| Request optional → required | Old clients omit field; new server rejects |
| Request required → optional | Usually accepts old requests, though default semantics must be clear |
| Response always present → may be absent | Old clients crash / null-dereference |
| Response non-null → nullable | Strict decoders/models may fail; logic changes |
| Response nullable → non-null | Helpful for clients once all historical data is cleaned |
| Add required response field | Tolerant old clients may run; **new SDKs** may change required constructors |
| Remove response field | Old clients may depend on that field |
| Replace `null` with `""` or `0` | Alters both syntax and business meaning |

An SDK mapper might collapse absent and `null` fields into one `null`, whereas business rules separate "not provided" from "cleared." When changing contracts, test both request **serialization** and response **deserialization**.

### 6.2. PATCH Is Sensitive to Missing vs. Null

With `application/merge-patch+json`, omission and `null` usually carry different effects: omission leaves a property untouched, while `null` removes it per JSON Merge Patch semantics. If a generated SDK serializes unset fields as `null`, a PATCH intended "to rename only" can erase other attributes.

Contracts must specify media types, optional/null encoding, and actual payloads emitted by generated SDKs.

## 7. Enum Expansion Is the Most Common Risk for Long-Lived Clients

Suppose `status` initially has three values:

```json
{"status":"pending"}
```

The server adds `chargeback_pending`. The JSON wire type stays a string, yet old Kotlin/Swift/TypeScript clients may compile a closed enum:

```typescript
type PaymentStatus = "pending" | "paid" | "failed";

function label(status: PaymentStatus): string {
  switch (status) {
    case "pending": return "Processing";
    case "paid": return "Paid";
    case "failed": return "Failed";
  }
}
```

If an SDK runtime validator or enum parser rejects `chargeback_pending`, response parsing fails immediately. If the parser lets the string through while the app assumes switch branches are exhaustive, the UI falls into an undefined state.

### 7.1. Designing Open Enums

Where a value domain may grow, clients should retain the raw value for unfamiliar cases:

```typescript
type KnownStatus = "pending" | "paid" | "failed";

type ParsedStatus =
  | { kind: "known"; value: KnownStatus }
  | { kind: "unknown"; raw: string };

function parsePaymentStatus(raw: string): ParsedStatus {
  if (raw === "pending" || raw === "paid" || raw === "failed") {
    return { kind: "known", value: raw };
  }
  return { kind: "unknown", raw };
}
```

The app can display "New status; please update the app" instead of crashing, while **never mapping an unknown value to `paid` or `failed`** when financial correctness matters.

Some generators offer flags to emit an unknown/default case. Verify that the **runtime decoder actually preserves unfamiliar values** rather than merely generating a pretty enum in source code.

### 7.2. Not Every Enum Should Be "Open"

`currency` codes or security action types often require strict validation. Clients must never exercise an unfamiliar permission or action. Balanced approach:

- **Reading responses:** parse tolerantly where safe, with an explicit unknown branch.
- **Business decisions:** deny-by-default on unrecognized permissions or statuses.
- **Sending requests:** send only enum values published and supported by the server.
- **UI:** show a safe fallback or upgrade prompt without hazardous assumptions.

Schema openness and strict business decisions **do not conflict** when separated cleanly.

## 8. Numeric Types, Dates/Times, Strings, and Precision

A seemingly equivalent type change in one language can break another.

### 8.1. `int64` and JavaScript

OpenAPI might declare:

```yaml
totalMinor:
  type: integer
  format: int64
```

Many JavaScript runtimes use IEEE-754 `number`, which represents **all integers exactly** only from `-9007199254740991` to `9007199254740991`. Generators may map `int64` to `number`, `string`, `bigint`, or a wrapper depending on settings. If server values cross that precision boundary while clients use `number`, money or numeric IDs silently round.

Do not swap JSON numbers to strings assuming every client accepts both: that changes the **wire type**. Transitions require new fields, versions, or tested compatibility layers.

### 8.2. Decimals and Money

An API sending `price: 12.34` risks floating-point inaccuracies for payments. Switching to `amountMinor` + `currency` is cleaner in many domains, yet migrating from `price` to `amountMinor` has real impact:

- Units change (major vs. minor).
- Types, precision, rounding, and required flags change.
- SDK models and validation change.
- Older clients still calculate using `price`.

Evolution often demands a **parallel dual-field period** with consistent conversion rules prior to deprecation.

### 8.3. Dates, Times, and Timezones

`format: date-time` produces varying date types across languages. Watch out for:

- Presence or absence of timezone offsets.
- Preservation of millisecond/microsecond precision.
- Whether parsers accept both UTC `Z` and offsets.
- Switching date-only values to date-time altering semantics.
- Clients comparing timestamps via lexicographic string sorting.

Changing `"2026-11-27"` to `"2026-11-27T10:00:00Z"` does not just add detail; it can break old parsers and workflows.

## 9. Nested Schemas, Unions, Discriminators, and Polymorphism

OpenAPI frequently models polymorphic payloads using `oneOf`, `anyOf`, `allOf`, or `discriminator`. Codegen emits sealed classes, interfaces, union types, or class hierarchies.

Example:

```yaml
PaymentMethod:
  oneOf:
    - $ref: '#/components/schemas/CardMethod'
    - $ref: '#/components/schemas/BankTransferMethod'
  discriminator:
    propertyName: kind
    mapping:
      card: '#/components/schemas/CardMethod'
      bank_transfer: '#/components/schemas/BankTransferMethod'
```

If the server adds `wallet`, an old SDK might:

- Lack the new subtype and fail deserialization.
- Fall back to the wrong default subtype.
- Invoke incompatible logic.
- Break exhaustive pattern matching in caller code.

**Adding a union branch is rarely a safe additive change for generated clients**, especially when runtimes close subtype hierarchies.

When future growth is anticipated, consider an `UnknownVariant` representation retaining bounded raw payload while refusing sensitive actions on unrecognized subtypes.

### 9.1. `additionalProperties` and Strict Decoders

`additionalProperties: false` helps block unexpected fields on requests, yet enforcing it on **every server response** causes old clients to fail whenever a field is added.

Apply asymmetric validation when business rules allow:

- **Inbound requests to server:** validate fields, types, authorization, and limits strictly.
- **Outbound responses read by client:** tolerate extra fields while strictly checking core fields, types, and safety invariants.

"Tolerant reader" never excuses accepting malformed core types or executing unfamiliar enums. The aim is surviving additive evolution without bypassing critical validation.

## 10. `operationId`, Schema Names, and SDK Public Surface

Changing:

```yaml
# Old OpenAPI
get:
  operationId: getOrder
```

To:

```yaml
# New OpenAPI, identical path/method/response
get:
  operationId: retrieveOrder
```

might change **zero HTTP bytes**, yet generators rename the method:

```typescript
// Old SDK
await ordersApi.getOrder("ord_801");

// New SDK may emit
await ordersApi.retrieveOrder("ord_801");
```

Partners upgrading the SDK hit compilation failures. Similar surface impacts include:

| Spec / Generator Change | HTTP Wire Impact | SDK Surface Impact |
|---|---|---|
| Rename `operationId` | None | Method name changes |
| Rename schema/component | None | Model/class names change |
| Rename parameter in spec | Often none | Parameter names / named arguments change |
| Change `tags` | None | API client class / namespace grouping |
| Rename JSON property with server alias | Server may accept both | Model properties, serialization |
| Toggle `required` flag | May be schema-only | Signatures, constructors, compile/runtime checks |
| Upgrade codegen tool/version | None | Entire generated SDK surface |
| Change nullable/enum mapping config | None | Types, parsers, constructors |
| Rename package/namespace | None | Imports, dependency resolution |

**An OpenAPI diff alone misses SDK breaking changes.** Compile real sample apps against regenerated SDKs and diff the generated public API surface.

### 10.1. Stability Rules for Code Generation

- Choose `operationId` intentionally and avoid unnecessary renames.
- Keep schema/model names stable; do not casually "clean up" names in minor releases if public SDK symbols break.
- Pin generator version, templates, serialization settings, and toolchains.
- Record provenance: spec commit, generator version, artifact output, and checksums.
- Review diffs **of generated code**, not only OpenAPI diffs.
- Run compilers/typecheckers and serialization tests across supported client languages.
- When renames are unavoidable, provide SDK aliases/deprecations to keep source compatibility during transition.

## 11. SDKs Have Their Own Lifecycle Distinct From the API Server

A system maintains at least two distinct version tracks:

1. **API contract/server version:** governs wire protocol and endpoint behavior.
2. **SDK package version:** governs public methods, models, dependencies, and runtime compatibility.

These numbers **do not have to match**. API `v1` may be called by SDKs `1.x`, `2.x`, or `3.x` depending on tooling, ergonomics, and package Semantic Versioning.

Example:

| Component | Illustrative Version | Purpose |
|---|---|---|
| HTTP API | `/v1/orders` | Wire contract namespace |
| OpenAPI document | `1.8.0` | Published specification revision |
| TypeScript SDK | `3.4.1` | Package, typings, and runtime |
| Java SDK | `2.9.0` | Package and Java dependency |
| Mobile app | `5.2.0` | Released end-user client |

**Bumping an SDK major version does not require bumping the server URI major version**; conversely, changing the server URI major version does not keep legacy clients alive forever. Each requires its own release and deprecation policy.

### 11.1. Source, Binary, and Runtime Traits Across Ecosystems

- **TypeScript:** compile-time type errors can appear even when the JavaScript runtime would parse responses fine.
- **Java/Kotlin:** method/class signature or generic changes break compilation; swapping binaries without recompiling can trigger linkage errors.
- **Swift/iOS:** framework public APIs and `Codable` structures govern compilation and decoding; slow user app updates keep legacy builds alive.
- **C#/.NET:** public surface, nullable annotations, enum converters, and target frameworks affect callers.
- **Go:** struct field types, package paths, and method signatures break compilation; strict vs. tolerant JSON decoding depends on configuration.
- **Python:** dynamic runtimes skip certain compile checks yet still fail at decode/import time on renamed attributes or types.

Never assume "one OpenAPI spec generated all SDKs so every language behaves identically."

## 12. Long-Lived Deployed Clients Carry Special Constraints

Clients are not always web apps deployed the same afternoon as servers. Many persist for years:

| Client Type | Constraints | Risks |
|---|---|---|
| Mobile apps | Users disable auto-update; older devices cannot install new OS/app builds | Legacy enums/parsers stay live |
| IoT / kiosk hardware | Batch firmware rollouts; prolonged offline spans | Outdated TLS/CAs, schemas, endpoints |
| Enterprise desktop software | Long IT approval cycles; restricted update privileges | Stale SDKs/runtimes |
| B2B partner systems | Contract renewals, UAT, scheduled release windows | Cannot follow provider deploy cadence |
| Industrial embedded apps | Constrained networks; rare maintenance windows | Slow auth/schema transitions |
| Legacy scripts/batches | May lack an active owner | Silent failures when fields/errors shift |
| Offline sync clients | Local writes uploaded months later | Migration drift, schema mismatch, idempotency TTL |

A blanket "30-day deprecation then delete" policy fails partners needing next quarter's release window. Yet supporting an insecure API forever is impossible too.

**Transition windows must reflect evidence of active clients, change risk, and support obligations**, never merely version labels.

### 12.1. Offline Queues and Pre-Recorded Requests

An offline client may persist an old-format JSON command locally and flush it after the server upgrades:

```json
{
  "commandId": "cmd_2024_501",
  "type": "create_order",
  "payload": {
    "sku": "SKU-001",
    "count": 2
  }
}
```

In the newer API, the server uses `quantity` instead of `count`. Even a newly installed app may flush queued `count` items once reconnected. To stay safe:

- Version and migrate locally persisted payloads.
- Or have the server accept old aliases during a published transition window.
- Preserve intent/idempotency IDs so replaying queues never creates duplicate orders.
- Distinguish intent `createdAt` from server arrival time.
- Never silently drop or downgrade queued messages without preserving business effects.

That is why testing only "fresh app install calling new API" frequently misses production failures.

## 13. Changes That Break Contracts Even When JSON Is Unchanged

Not every breaking change shows up in OpenAPI schemas.

### 13.1. Semantic Changes

For instance, `totalMinor` remains an integer, yet the server flips it from "tax-inclusive" to "tax-exclusive." Legacy clients compute totals or invoices inaccurately even though JSON parses cleanly.

Document explicitly:

- Currency units and rounding rules.
- Timezones and timestamp interpretation.
- Null vs. missing semantics.
- Default filter and sort orders.
- Pagination stability guarantees.
- Side-effect execution counts and retry rules.
- Data freshness and caching expectations.
- Final states of asynchronous workflows.

### 13.2. HTTP Status Changes

A report endpoint previously returned `201 Created` with the result body, and now returns `202 Accepted` with a job ID:

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_81
Content-Type: application/json

{"jobId":"job_81","status":"queued"}
```

This is a major behavioral shift. Legacy clients treating any `2xx` as final completion look for `reportUrl` and crash or show broken links. Plan deliberate migration rather than converting sync to async on the same contract behind clients' backs.

### 13.3. Error Codes and Retries

Switching `409 CONFLICT` to `422 UNPROCESSABLE_CONTENT` may change generated SDK exceptions; replacing `429 Retry-After` with generic `500` corrupts client backoff. **HTTP statuses, headers, `error.type`/`code`, and retry semantics** are part of the contract alongside response schemas.

### 13.4. Authentication and Security

Changing authentication schemes, OAuth scopes, token audiences, or request-signing formats can trigger `401`/`403` for old clients. Retiring weak schemes is necessary when risk dictates, yet requires:

- Telemetry measuring which clients still rely on the legacy mechanism.
- Credential/key rotation timelines and clear notices.
- Checking TLS/CA update feasibility on long-lived devices.
- Transition policies and security enforcement cutoffs.
- Never retaining broken cryptography indefinitely solely for "compatibility."

**Compatibility must never be bought by disabling TLS verification, dropping authorization, or accepting unvalidated tokens.**

## 14. Schema and SDK Change Impact Assessment Matrix

The table below is a **review starting point**, not automated proof. Real risk depends on specific clients, serializers, generators, and semantics.

| Change | Old client → New server | Regenerated SDK | Assessment |
|---|---|---|---|
| Add new endpoint | Minimal impact on existing clients | Adds API method | Usually additive |
| Add optional response field | Can fail strict unknown-field decoders | Adds property / model change | Requires testing |
| Add required response field | Tolerant old clients may work; strict decoders fail | Constructor/model signature may change | Requires testing |
| Remove response field | Old clients may lose needed data | Property/type removed | High risk |
| Make response field nullable | Old parsers may null-dereference | Type gains nullability | High risk |
| Add optional request field | Old requests usually remain valid | Method signature / model changes | Test new client against old server |
| Add required request field | Old clients rejected | Method/request type changes | Commonly breaking |
| Tighten `minLength`, `maximum`, `pattern` | Old payloads may fail validation | Validator tightens | Breaking for legacy values |
| Expand response enum values | Old clients may fail to handle | Exhaustive switch/parser | Significant risk |
| Remove/rename enum value | Old clients fail or misread | Enum symbol disappears | Breaking |
| Change type string → integer | Old decoders fail | Type changes | Breaking |
| Change `format`, precision | Parsers/tooling diverge | Type mapping shifts | Cross-language testing needed |
| Rename schema name / `operationId` | Wire may stay identical | Public symbols change | SDK breaking |
| Add union/discriminator subtype | Old decoders lack subtype | Sealed union expands | Significant risk |
| Change default sort/filter | Old clients receive altered order | Invisible in schema diff | Semantic breaking |
| Replace `200` with `202` | Clients expecting results fail | Response types/branches shift | Breaking |
| Change OAuth scope | Old callers receive `403` | Auth config changes | Breaking yet sometimes security-mandated |
| Change `Retry-After` / `ETag` headers | Retry/cache logic changes | HTTP middleware differs | Operational testing needed |
| Remove legacy API version | Remaining clients stop working | Old SDK calls fail | Intentional breaking change |

Pay special attention to **error payloads, rate limits, timeouts, idempotency, and concurrency behavior**, as schema diffs often miss them.

## 15. Managing a Change With "Expand → Migrate → Contract"

Breaking a rollout into three phases works well—for instance, renaming request field `count` to `quantity`.

### 15.1. Expand: Server Supports Both Old and New Contracts

The server temporarily accepts both fields under explicit rules:

```json
{"sku":"SKU-001","count":2}
```

```json
{"sku":"SKU-001","quantity":2}
```

If a client sends both, the backend **must never pick arbitrarily**. Reject conflicting values or apply a documented precedence policy. For monetary or unit fields, avoid silent conversion.

Throughout expansion, ensure unified results and side effects rather than spawning two order types or divergent code paths per field name.

### 15.2. Migrate: Upgrade SDKs and Clients

- Generate an SDK supporting the new field.
- Retain a deprecated `count` alias in the SDK where feasible.
- Update docs, samples, and contract tests.
- Upgrade active clients: web, mobile, batches, partners.
- Migrate persisted offline payloads from legacy builds.
- Measure remaining requests carrying the old field by tenant/client cohort within privacy bounds.
- Monitor `400`/`422` rates, deserialization errors, abnormal retries, and side effects.

Declare migration done only when **supported clients** can operate on the new contract or hold clear compatibility coverage.

### 15.3. Contract: Retire the Old Field Under Control

Once committed exit criteria pass, stop accepting `count`. This phase requires:

- Clear notice and deadline documentation.
- Telemetry proof of remaining usage and an inventory of un-upgraded callers.
- Exception/extended-support policies where justified.
- A rollback or compatibility-adapter plan inside a safe window.
- Explicit risk acceptance for non-upgradable clients.
- Guarding against silently breaking valid offline queues still within promised support windows.

```mermaid
flowchart LR
  A["Expand: support old + new"] --> B["Migrate: SDK + clients + offline queues"]
  B --> C{"Upgrade rate / exit criteria met?"}
  C -->|Not yet| B
  C -->|Yes| D["Contract: deprecate then remove old per policy"]
  D --> E["Monitor errors and rollback readiness"]
```

Sometimes a **new API version** is better than aliasing in-place, particularly when semantics shift heavily, data cannot convert losslessly, or overlapping error rules grow unmanageable.

## 16. Versioning in URI, Header, and Media Type

An API can version via URI:

```http
GET /v1/orders/ord_801 HTTP/1.1
```

And the newer version:

```http
GET /v2/orders/ord_801 HTTP/1.1
```

Or via headers/media types per contract. No single strategy fits all cases, yet each affects SDKs, caching, routing, metrics, and upgrade mechanics.

| Choice | Benefits | Costs / Risks |
|---|---|---|
| URI version `/v1`, `/v2` | Explicit; simple routing/monitoring/caching | Operate multiple contracts concurrently |
| Media type versioning | Stable URIs | Clients/SDKs/proxies must negotiate accurately |
| Custom version header | Flexible | Easily omitted in cache keys/gateways/SDKs |
| No major bump; compatible evolution | Minimal fragmentation | Demands strict backward compatibility |

**Adding `/v2` does not magically complete migration.** Legacy v1 clients keep running under support commitments, and shared data/webhooks may need to serve two schema generations simultaneously.

### 16.1. Server Compatibility Adapter for Legacy Clients

Systems can introduce a compatibility adapter:

```text
Client v1 ---> API v1 facade ---> Current domain service
Client v2 ----------------------> Current domain service
```

The adapter translates old schemas to new internal models and maps responses back. It must preserve:

- IDs and business meaning.
- Tenant and field-level authorization.
- Monetary/numeric units and timezones.
- HTTP status/error contracts.
- Idempotency and retry semantics.
- Hiding newly sensitive fields from v1 callers.

Adapters must be a **thoroughly tested compatibility layer**, never a place that silently alters operation meaning.

## 17. Deprecation and Sunset: Notices Fail Without Measurement

Endpoints can be marked deprecated in docs or OpenAPI:

```yaml
get:
  operationId: listLegacyOrders
  deprecated: true
  responses:
    '200':
      description: Legacy order list
```

Marking `deprecated` warns developers away from new integrations; **it does not upgrade deployed apps**. Long-lived clients only talk to live endpoints and rarely re-read documentation.

A retirement program needs:

1. Identification of affected consumers and outreach contacts.
2. Published replacement paths, upgrade steps, and timelines.
3. Early delivery of SDKs, test fixtures, and migration guides.
4. Telemetry tracking legacy endpoint/version traffic and post-release errors.
5. Clear criteria to proceed with removal or grant extensions.
6. Response playbooks when a critical dependency surfaces late.

HTTP offers lifecycle headers such as `Deprecation` and `Sunset`. Follow header syntax specifications when emitting them, and never assume clients react automatically or stop calling upon receiving those headers.

### 17.1. Do Not Rely Solely on `User-Agent`

`User-Agent` or `X-SDK-Version` helps classify traffic, yet:

- Can be omitted, stripped, or spoofed.
- One SDK version can sit inside host apps with distinct release cadences.
- Proxies/gateways may overwrite headers.
- Self-reported version headers are never credentials or authorization.
- Telemetry should avoid harvesting excess user-identifying data.

Combine verified telemetry, authenticated client identities, owner registries, B2B contracts, and rollout records while protecting privacy.

## 18. Tracking Which Clients Run Which Versions

A public API rarely sees every deployed client binary cleanly, yet can monitor cohorts via:

| Data | Value | Limitation |
|---|---|---|
| Endpoint/version usage | Confirms `/v1` still receives calls | Misses offline clients dormant in window |
| SDK version header | Spots legacy SDK cohorts | Often absent or spoofable |
| Authenticated app/client identity | Identifies partner owners for outreach | Requires access control and privacy safeguards |
| `400`/`422`/deserialization stats from SDK telemetry | Detects schema-breaking changes | Not every client ships telemetry |
| Error rates by operation/client cohort | Canary regression warning | Requires baseline |
| Offline device `last-seen` | Reveals stale installed population | Unknown when devices next reconnect |
| Partner contract tests | Captures explicit customer expectations | Does not substitute for production observation |
| Integration app inventory | Guides outreach/upgrade schedules | Can grow stale without upkeep |

Zero calls from a client over 30 days **does not prove uninstallation**. Offline terminals, quarterly jobs, or disaster-recovery standbys may call months apart.

### 18.1. Measure Real Rollout "Coverage"

A dashboard boasting "95% of requests use the new SDK" overlooks that the remaining 5% might be high-value financial settlements from a strategic partner. Relying purely on raw request percentages risks cutting legacy APIs too early.

Break analysis down by:

- Critical client apps and tenants.
- Operation classes and business risk.
- Transaction cadence and SLOs.
- Online/offline sync intervals.
- Owner responsiveness and upgrade confirmation.
- Contractual, safety, and legal commitments.

No fixed percentage threshold suits every API.

## 19. Matrix Contract Testing Across Versions

Testing only **New SDK → New server** cannot prove compatibility. Maintain a test matrix:

| Client/SDK | Old server | New server | Objective |
|---|---|---|---|
| Legacy mobile | Baseline | **Required test** inside support window | Parses new enums safely? |
| Old TypeScript SDK | Baseline | **Required test** | Tolerant response decoding? |
| Old Java SDK | Baseline | **Required test** | Unknown fields/enums handled? |
| New SDK | Test during mixed rollout | Target | Stable behavior |
| Old offline payload | Sent to old server | **Replayed to new server** | Aliases, migration, idempotency |
| Old webhook consumer | Old event schema | New event schema | Unions, event types, ordering |

Suites should exercise:

1. Real request serialization produced by actual SDKs.
2. Deserializing real server JSON responses using legacy SDK builds.
3. Compiling sample applications against the new SDK to catch source breaks.
4. Binary compatibility checks where the ecosystem requires it.
5. HTTP errors, retries, backoff, pagination, auth, and caching.
6. Business cases with missing/null fields, unknown enums, and large integers.
7. Proxies/CDNs, webhooks, and cross-version interactions.
8. Offline queues captured before an SDK upgrade and replayed after.

### 19.1. Consumer-Driven Contract Tests

Consumer-driven contract testing lets clients/partners specify exact endpoint expectations: fields read, statuses handled, types expected, and interactions required. Providers re-verify those contracts on every change.

Benefits:

- Catches breaking changes close to real consumer assumptions.
- Avoids relying solely on an idealized OpenAPI document.
- Documents client owners and critical interactions.

Limitations:

- No consumer contract captures every runtime edge state.
- Fixtures lacking new enum values won't catch enum crashes automatically.
- Cannot verify performance, concurrency, or security alone.
- Must separate provider contract acceptance from client-side unit logic.

**Consumer contract tests complement rather than replace testing actual client runtimes.**

## 20. Run Both Schema Diffs and SDK Diffs

An API change pipeline might look like:

```mermaid
flowchart TD
  A["OpenAPI / server behavior change"] --> B["OpenAPI/schema diff"]
  A --> C["Generate SDK via pinned toolchain"]
  C --> D["SDK source/binary public API diff"]
  C --> E["Compile client fixtures"]
  A --> F["Provider/consumer contract tests"]
  A --> G["Semantic/regression tests"]
  B --> H["Compatibility review"]
  D --> H
  E --> H
  F --> H
  G --> H
  H --> I{"Passes policy?"}
  I -->|Yes| J["Canary / rollout + monitor"]
  I -->|No| K["Design adapter / new version / migration"]
```

### 20.1. Automated Diff Tools Miss Semantics

A diff tool may report "optional field added" as non-breaking structurally, while failing to see that:

- Old parsers enable `failOnUnknownProperties`.
- Clients execute exhaustive enum switches.
- The server altered `totalMinor`'s meaning.
- Generator template changes renamed an SDK model.
- Offline client queues still retain old payloads.
- SDK changes alter how idempotency keys are generated.

Manual review with a **risk register** or impact summary remains essential for sensitive changes rather than blindly trusting a green linter check.

### 20.2. Reproducible SDK Builds

When codegen outputs diverge across machines, distinguishing contract edits from toolchain shifts becomes painful. Record:

- OpenAPI commit/hash or artifact version.
- Generator version.
- Generator config and custom templates.
- Runtime and dependency constraints.
- Generated SDK source diff and public API diff.
- Test outputs and artifact checksums.
- Matching release notes and SDK versions.

These artifacts speed rollbacks, debugging, and explaining why an SDK generated different types even when the HTTP contract stood still.

## 21. Design Resilient Clients That Still Catch Critical Failures

Well-designed clients stay **tolerant when reading extra fields**, yet **strict when making risky decisions**.

Illustrative new payment status handling:

```typescript
type PaymentUiState =
  | { kind: "pending" }
  | { kind: "paid"; receiptId: string }
  | { kind: "failed"; reason?: string }
  | { kind: "unsupported_status"; rawStatus: string };

function mapPayment(data: {
  status: string;
  receiptId?: string;
  reason?: string;
}): PaymentUiState {
  switch (data.status) {
    case "pending":
      return { kind: "pending" };
    case "paid":
      if (!data.receiptId) {
        return { kind: "unsupported_status", rawStatus: data.status };
      }
      return { kind: "paid", receiptId: data.receiptId };
    case "failed":
      return { kind: "failed", reason: data.reason };
    default:
      return { kind: "unsupported_status", rawStatus: data.status };
  }
}
```

This code never guesses whether an unknown status means success or failure—preventing false financial displays. Upon seeing an unknown state, the client can show a neutral status, query a status capability endpoint, or prompt an app upgrade.

### 21.1. Never Mask a Breaking Change With Hazardous Fallbacks

Avoid fallbacks like:

- Mapping `unknown` status → `paid`.
- Treating unrecognized scopes/permissions as authorized.
- Defaulting missing amounts to `0` and executing transfers.
- Retrying POST with a brand-new idempotency key on an unrecognized HTTP status.
- Falling back malformed deadlines to local current time.
- Coercing an unknown union subtype to the first union variant.

**Tolerant parsing never justifies relaxing business invariants or security.**

## 22. Safe Rollouts: Canaries, Feature Gates, and Reversibility

Schema or behavioral releases benefit from staged progression:

1. **Prepare:** evaluate the change, impacted cohorts, and active legacy SDKs.
2. **Expand:** server accepts old and new inputs/behaviors when viable.
3. **Generate:** release new SDKs with aliases and deprecation warnings as needed.
4. **Test:** run the SDK matrix, consumer contracts, and offline queue replays.
5. **Canary:** roll out to controlled cohorts and track cohort-specific errors.
6. **Gradual rollout:** widen traffic as metrics hold steady.
7. **Deprecate:** announce legacy retirement schedules.
8. **Contract:** drop old behavior only once exit gates pass.
9. **Monitor and respond:** watch post-removal signals with recovery plans ready.

### 22.1. Feature Flags Do Not Replace Contracts

Feature flags can withhold new enums or response fields from older clients per API version. Yet the server must identify **which clients support what** via reliable mechanisms—never trusting a caller-supplied version header to elevate authorization.

Furthermore, turning off a flag after **new-format records were already persisted** may fail to restore prior state. Plan **data rollback**, not just code rollback.

### 22.2. Not Everything Can Roll Back

If the new server wrote resource types older SDKs do not understand, rolling back server binaries does not erase committed records. Changing monetary units mid-stream can corrupt balances if schema changes reverse.

Avoid deploying **breaking data writes** before critical readers are ready, or supply compatibility adapters across the transition window.

## 23. Practical Test Suite

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Add response field | Strict and tolerant old SDKs | Clear identification of any client rejecting extra fields |
| Add response enum value | Old SDK receives `chargeback_pending` | No crash; safe fallback or explicit blocking policy |
| Optional → required request | Old client omits field | Breaking change blocked inside active support window |
| Non-null → nullable response | Old client accesses property | Null dereference caught |
| Missing vs. `null` | Generated SDK Merge PATCH | Unset fields not accidentally deleted |
| Integer → string type shift | Legacy decoder | Wire-breaking change flagged |
| `int64` exceeding JS safe integer | TypeScript SDK | Monetary values/IDs not silently rounded |
| Date-time precision/zone shift | Java/Swift/JS parsers | Accurate parse and serialization |
| New `oneOf` subtype | Old sealed union | Handled cleanly as unknown variant |
| Rename `operationId` | Regenerate SDK | Source diff / sample compile detects method rename |
| Rename schema | Regenerate Java/TS | Legacy imports/models preserved or flagged |
| Upgrade generator version | Keep OpenAPI unchanged | Generated breaking changes caught |
| Change default sort | Offset-paginated client | No missed or duplicated items from unexpected order |
| Switch `201` → `202` | Legacy client | Accepted not misinterpreted as completed |
| Change `409` error code | Old retry logic | Avoids misdirected business retries |
| Change auth scope | Legacy token | Migration path verified; zero auth bypass |
| Two server versions live | New SDK hits old server | Controlled error or feature gate triggers |
| Legacy client hits new server | Multiple SDK generations | Supported old contracts continue working |
| Legacy offline requests | Queued pre-upgrade payloads replayed | Aliases, migration, and idempotency work |
| New SDK + legacy body | Deserialize historical records | Defaults/null handling succeed |
| New webhook event type | Legacy consumer | Quarantined/unknown policy prevents wrong side effects |
| Versioned CDN cache | Multi-version clients | No cross-version or cross-tenant body leaks |
| `Deprecation` header | Legacy client | Never assumes clients upgrade automatically |
| Server rollback | Newly written records exist | Old server reads safely or rollback policy halts |
| Canary cohort | Subset using new schema | Cohort-isolated error tracking |
| Long-offline device | Reconnects after months | Honors documented support/migration policy |
| Permission change | Old SDK still calling | Security never weakened for compatibility |
| Retry traffic spike | New SDK changes retry defaults | No traffic amplification or duplicate side effects |

### 23.1. Test With Real Payloads and Binaries

High-value tests run against:

- Real request payloads generated by **actual legacy SDK builds**.
- Shipped mobile binaries/builds where runnable.
- Partner-supplied contracts and fixtures.
- Actual runtime models and parsers (beyond TypeScript type annotations).
- Historical records, offline queues, and active session states.
- Error responses, `429`/`503`, timeouts, and idempotency edge cases.

Hand-crafted JSON mocks routinely miss generated-SDK quirks—such as thinking an optional field is omitted when an older SDK serializes it as `null`.

## 24. Reusable API Change Impact Assessment Form

Use a template like this when proposing changes:

| Assessment Field | Questions to Answer |
|---|---|
| Operation & contract | Which endpoints, methods, schemas, statuses, and headers change? |
| Change class | Additive, removal, type, semantic, auth, or performance? |
| Compatibility directions | Do both old→new and new→old server paths work? |
| SDK surface | Which methods, models, enums, nullables, constructors, or imports shift? |
| Languages/runtimes | How do TS/Java/Swift/Kotlin/C# parsers react differently? |
| Deployed clients | Which mobile, B2B, offline, IoT, or batch owners are affected? |
| Business risk | Could this duplicate transactions, miscalculate money, expose permissions, or lose data? |
| Rollout strategy | Expand/migrate/contract or API v2? |
| Observability | How are version cohorts, parse errors, 4xx, retries, and side effects tracked? |
| Test evidence | Diffs, SDK compile checks, consumer contracts, canary metrics? |
| Deprecation | When announced, who stays supported, and removal conditions? |
| Rollback | Are both code rollback and data rollback feasible? |

Every "non-breaking" conclusion needs **test evidence and explicit client coverage**, not a one-line assertion.

## 25. Exercise: Extending Order Statuses on an Existing API

Current API:

```json
{
  "id": "ord_900",
  "status": "paid",
  "totalMinor": 125000
}
```

The legacy OpenAPI spec defines `status` as enum `pending | paid | cancelled`. The backend team wants to add `chargeback_pending` and change `totalMinor` from number to string to prevent JavaScript rounding. Meanwhile, the SDK team wants to rename `getOrder` to `retrieveOrder` for clarity.

System environment:

- Web app deploys daily using the latest TS SDK.
- Older mobile apps run a Kotlin SDK with strict enum parsing.
- One partner pins a Java SDK version and upgrades quarterly only.
- A monthly batch pipeline maintains an offline queue.

**Questions:**

1. Which changes break wire/schema compatibility, and which break SDK source compatibility?
2. Can `chargeback_pending` roll out to all clients immediately?
3. Should `totalMinor` change directly to a string in-place?
4. Why is a release note needed if changing `operationId` leaves the HTTP endpoint intact?
5. How can changes roll out incrementally without forcing mobile and partners to upgrade on the same day?
6. Which offline queue cases require testing?

**Solution Guide:**

1. Expanding enums and changing number→string can break runtime/schema decoding; changing `operationId` breaks SDK source code even when HTTP stays identical.
2. Do not broadcast widely before confirming old decoders tolerate it. Gate by contract version or preserve legacy representations during transition.
3. Do not mutate the wire type in-place while legacy clients remain supported. Consider a new field such as `totalMinorText`, a new version, or a compatibility adapter with explicit semantics.
4. Generators may rename `getOrder` to `retrieveOrder`, breaking callers at compile time; provide aliases/deprecation or schedule an appropriate major SDK release.
5. Expand the API, release updated SDKs, run matrix tests, canary, measure cohort usage, execute deprecation, then contract.
6. Replay persisted pre-upgrade requests, verifying legacy field names, numeric parsing, idempotency-key semantics, deduplication, and migrations for queues delayed months offline.

Key takeaway: **a single release may combine wire breaks, SDK breaks, and semantic breaks.** Remediation must match the exact broken layers.

## 26. Checklist for Assessing Impact on SDKs and Long-Lived Clients

- [ ] Distinguished wire, schema, source, binary, and semantic compatibility.
- [ ] Checked both old client → new server and new client → old server during mixed rollouts.
- [ ] Never assumed "additive is always safe" under strict decoders or closed unions.
- [ ] Tested unknown enum values and unknown discriminator variants.
- [ ] Reviewed required/optional/missing/null across both requests and responses.
- [ ] Verified `int64`/decimal/precision/date-time handling across actual runtimes.
- [ ] Audited `operationId`, schema names, tags, parameter names, and generated public APIs.
- [ ] Pinned spec artifacts, generators, templates, configs, and SDK dependencies.
- [ ] Reviewed generated SDK diffs, compiled sample fixtures, and checked binary compatibility where needed.
- [ ] Tested HTTP statuses, error codes, auth, retries, caching, pagination, and idempotency.
- [ ] Avoided shifting units or field meanings without a version/migration plan.
- [ ] Inventoried mobile, partner, IoT, batch, offline, and long-cycle clients.
- [ ] Replayed old payloads / offline queues against the new server.
- [ ] Combined consumer-driven contract tests with runtime client tests.
- [ ] Planned expand → migrate → contract or a new version when required.
- [ ] Prepared deprecation notices, migration guides, realistic timelines, and contact owners.
- [ ] Measured client cohorts without relying solely on `User-Agent` or total request counts.
- [ ] Configured canary telemetry for parse failures, 4xx, retries, side effects, and latency.
- [ ] Verified rollback plans cover newly written data, not just server binaries.
- [ ] Ensured security is never weakened to stay compatible with outdated clients.
- [ ] Backed every backward-compatibility claim with test evidence and explicit scope.
- [ ] Documented behavioral changes affecting integrations in API/SDK release notes.

**Conclusion:** API evolution does not finish when new JSON or OpenAPI specs validate cleanly. The real contract lives inside **generated SDKs, compiled apps, queued offline payloads, and business assumptions baked into long-lived clients**. Impact assessment must inspect every compatibility layer, exercise actual client builds, observe staged migrations, and retire legacy support only upon solid evidence. An API evolves reliably only when changes are managed as **multi-generation system contracts**, not mere server edits.

### References

- **OpenAPI Specification 3.1** — `operationId`, schemas, discriminators, `deprecated`, request/response contracts: https://spec.openapis.org/oas/v3.1.1.html
- **JSON Schema Draft 2020-12** — `required`, `type`, `enum`, `additionalProperties`, schema compatibility: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics** — request/response semantics, status codes, content negotiation, methods, conditional requests: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs** — error structure and extension fields: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 8594 — Sunset HTTP Header Field** — signaling resource unavailability timing: https://www.rfc-editor.org/rfc/rfc8594
- **Semantic Versioning** — versioning conventions for software package public APIs: https://semver.org/
- **Microsoft REST API Guidelines** — guidance on API design, compatibility, and long-term evolution: https://github.com/microsoft/api-guidelines
- **Pact documentation** — consumer-driven contract testing and provider verification: https://docs.pact.io/

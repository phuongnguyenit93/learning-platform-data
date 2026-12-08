# Version schemas safely without breaking clients

An API contract describes data shapes, endpoint behavior, and guarantees that clients can rely on. When a schema changes, servers and clients may be deployed at different times: older mobile apps remain in use, a partner has not upgraded its SDK, a message worker still uses an earlier schema, or an older web build sits in cache. Therefore, even a seemingly minor change in JSON or OpenAPI can cause requests to be rejected, responses to fail parsing, or business logic to behave incorrectly.

In the `SECURITY_API_SECURITY` module, contracts and schemas are also part of the security boundary. Schemas must constrain input data, prevent mass assignment, identify sensitive response fields, and preserve business conditions. Safe versioning must coordinate data compatibility, permission controls, running multiple versions during transition periods, and usage observability before retiring older contracts.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish API versions, schema versions, and client application versions.
- Analyze which changes are backward compatible, forward compatible, or risk breaking consumers.
- Design additive changes, optional fields, enums, nullability, and error schemas in a controlled way.
- Apply expand-contract to roll out new schemas when clients and servers do not upgrade simultaneously.
- Choose an appropriate versioning strategy for REST APIs and event/message schemas.
- Use OpenAPI, consumer-driven contract tests, compatibility checks, and telemetry to manage contract lifecycles.
- Retire older versions in a planned manner without data loss or broadening access permissions.

## 1. API contracts, schemas, and compatibility

An API contract is an agreement between producer and consumer. For REST APIs, the producer is typically the server, and consumers are web apps, mobile apps, partners, or other services. A contract encompasses more than a JSON schema:

- Endpoints, HTTP methods, query/path/header parameters, and content types.
- Request schemas, response schemas, and error responses.
- Required authentication, authorization, and scopes.
- Validation rules, size limits, pagination, and rate limits.
- Business semantics: states, operation ordering, idempotency, and side effects.
- Operational guarantees such as timeouts, retries, ordering, or data retention periods.

A schema describes data structure, types, required fields, value domains, and relationships between fields. Two schemas can look nearly identical yet still be incompatible if a field's meaning changes. For example, if `amount` previously represented the smallest currency unit (cents) and now represents the main currency unit, the JSON type remains `integer`, yet older clients will miscalculate.

### 1.1. Producers and consumers read/write data in two directions

When evaluating a change, identify who writes and who reads:

| Flow | Producer | Consumer | Compatibility questions |
|---|---|---|---|
| REST request | Client | API server | Does the new server accept requests from old clients? Do new clients send requests an old server understands? |
| REST response | API server | Client | Can old clients parse and handle new responses? Can new clients handle responses from an old server? |
| Event/message | Event-emitting service | Consumer/worker | Can old consumers read new events? Can new consumers read older events still in the queue? |
| Storage | Writing application | Reading application | Can new and old application versions read/write data concurrently during rollout? |

**Backward compatibility** generally refers to a new consumer's ability to read or process data produced under an old contract, or a new server continuing to serve old clients. **Forward compatibility** generally refers to an old consumer's ability to tolerate data containing additions from a new producer. Explicitly state compatibility direction within each project, as terminology can differ across REST, schema registries, and messaging systems.

Do not conclude a change is safe simply by saying "the endpoint didn't change." Evaluate all independently deployed consumers, including background jobs and external partners.

## 2. Identifying compatible and breaking changes

### 2.1. Changes likely to be compatible

The following changes are generally safer if consumers follow the contract and tolerate extensible fields:

- Adding a new endpoint without altering existing endpoints.
- Adding an optional response field with clear meaning, a stable type, and without changing how older fields are interpreted.
- Adding an optional request field that older servers can ignore or handle with safe defaults.
- Adding metadata that does not affect business decisions made by older clients.
- Increasing limits in ways that do not degrade processing capability or overload consumers.

However, "adding a field is non-breaking" is not an absolute rule. Clients using strict decoders may reject responses with unknown fields. Servers with `additionalProperties: false` may reject requests containing new fields. Clients using exhaustive `switch` statements on enums may fail upon encountering new values. Compatibility depends on how schemas are validated and how consumers handle unexpected data.

### 2.2. Changes that typically break contracts

| Change | Risk to existing consumers | Safer approach |
|---|---|---|
| Remove or rename a field | Clients still reading the old field miss data or fail parsing | Add the new field, keep the old field during transition, then remove in a major version |
| Change type `string` to `integer` | Client decoders and logic may fail | Create a new field or new endpoint/version; migrate data cleanly |
| Change unit or field meaning | Parsing succeeds, but business calculations are wrong | Use a new field name with clear unit/meaning and migration docs |
| Add a required field to a request | Old clients omit the field, so requests are rejected | Start as optional, roll out clients, measure usage, then require in a new version |
| Tighten nullability or non-nullability | Clients/servers may fail on `null` or missing fields | Distinguish absent, null, and value states; transition in phases |
| Narrow value domain or limits | Previously valid values get rejected | Audit live data, give advance notice, and release an appropriate version |
| Remove enum values or change enum meaning | Clients may fail to recognize values or misinterpret them | Keep old values; add new values per tolerant-consumer rules or a major version |
| Change object/array structure | Clients access paths that no longer exist | Add new structure alongside old and migrate consumers gradually |
| Change status codes or error shapes | Clients retry, display errors, or handle flows incorrectly | Maintain the error contract; announce changes and test client behavior |
| Change semantics or side effects | Clients misinterpret outcomes even if schema is unchanged | Document, add a new operation, or release a new version |

### 2.3. Distinguishing absent, null, and default values

These three states can carry different meanings:

```json
{}
```

```json
{"middleName": null}
```

```json
{"middleName": "An"}
```

An omitted field may mean "client requests no change"; `null` may mean "clear the value"; a populated string means "set the value." For PATCH, clearly define behavior for each case. If a new server treats absent as deleting data while an old client expects absent to preserve existing data, that is a dangerous semantic break even though the schema still allows the same types.

Do not arbitrarily turn an optional field into a required one, or introduce a default that changes business meaning. Defaults must be defined in the contract and remain consistent across versions.

## 3. Designing extensible schemas

### 3.1. Keep existing fields stable

Once a field is published, consumers may rely on its name, type, unit, nullability, format, and semantics. Avoid reusing an old field name for a new meaning. If you must change units—such as from cents to decimal amounts—introduce a new field like `amountMinor` or a currency object containing `value` and `currency`.

Initial response example:

```json
{
  "id": "ord_1001",
  "amountMinor": 125000,
  "currency": "VND"
}
```

When a formatted amount is also needed for display, add a new field:

```json
{
  "id": "ord_1001",
  "amountMinor": 125000,
  "currency": "VND",
  "displayAmount": "125.000 ₫"
}
```

`displayAmount` is solely for display. Calculations, reconciliation, and payments must still rely on numeric values with explicit unit and currency conventions, never by parsing display strings.

### 3.2. Design new fields as optional first

When adding a field to a response, document its type, meaning, appearance conditions, and read permissions. When adding a field to a request, the server should define a default or behavior when the field is absent. Promote it to required only in a new version or after proving all necessary consumers already send it.

Abbreviated OpenAPI example:

```yaml
components:
  schemas:
    OrderResponse:
      type: object
      required:
        - id
        - amountMinor
        - currency
      properties:
        id:
          type: string
        amountMinor:
          type: integer
          format: int64
          description: Amount in the currency's smallest unit
        currency:
          type: string
          minLength: 3
          maxLength: 3
        displayAmount:
          type: string
          description: Locale-formatted value, for display only
```

In this example, `displayAmount` is not in `required`, so consumers can handle responses when the field is absent. Production contracts must specify locale rules, formatting, and read permissions if displayed values depend on the user.

### 3.3. Be careful with enums and new values

Suppose `orderStatus` initially has `PENDING`, `PAID`, and `CANCELLED`. Adding `PARTIALLY_REFUNDED` can break clients using closed enums or fallback logic that treats every unknown status as success. Before adding values:

- Check whether clients use strict enum decoders or exhaustive `switch` statements.
- Require consumers to handle unknown values via a safe fallback branch.
- Never allow an unknown status to trigger actions such as shipping, refunding, or granting access.
- If a new value alters workflows or security semantics, consider a new version and update policies.
- Add tests with unknown values to ensure clients do not crash or execute side effects.

Conceptual safe handling example:

```text
switch (order.status):
    case PENDING: showPending()
    case PAID: showPaid()
    case CANCELLED: showCancelled()
    default: showUnknownStatusAndDisableSensitiveActions()
```

### 3.4. Do not let schemas weaken validation or authorization

Schema validation checks structure and data domains; it does not decide which fields a sender is allowed to modify. A request containing `role: "ADMIN"` may be completely valid against a JSON Schema while still unauthorized for a regular user.

When versioning schemas:

- Keep `required`, enums, min/max, and formats aligned with business rules.
- Do not unconditionally open `additionalProperties` just to avoid compatibility errors; unknown fields can become mass assignment vectors if mappers bind automatically.
- Separate DTOs by use case and principal; allow only fields supported by the endpoint.
- Do not return sensitive fields merely because a shared response schema includes them.
- Maintain tenant, ownership, permission, and workflow checks in business-processing services.
- Enforce payload limits, object depth, item counts, and string sizes across every version.

Compatibility must never be traded for accepting unvalidated data or skipping security checks.

## 4. API versioning strategies

No single strategy fits every system. Choose a versioning approach so consumers can identify the contract, caches/proxies behave properly, and the server can track each version's lifecycle.

### 4.1. URI path versioning

Example:

```http
GET /api/v1/orders/ord_1001
GET /api/v2/orders/ord_1001
```

Advantages include visibility, easy routing, straightforward logging, and convenient documentation. Disadvantages are that versions appear in URLs and can create parallel routes. It usually fits major contract or semantic changes that cannot remain compatible.

### 4.2. Header or media type versioning

Example using a custom media type header:

```http
GET /api/orders/ord_1001
Accept: application/vnd.example.order-v2+json
```

Or using a contract-defined version header:

```http
GET /api/orders/ord_1001
API-Version: 2026-01-01
```

Advantages are stable resource URIs and representation separation by version. Disadvantages are reduced URL visibility, the need for proper header-based caching (`Vary`), and ensuring gateways, logs, and SDKs all understand the version. Avoid creating multiple similar headers without a unified convention.

### 4.3. Date-based or release-based versioning

Some APIs publish versions by date or release milestone so consumers can pin a stable contract. This works well when providers manage frequent changes, but requires clear support policies, upgrade schedules, and changelogs detailing differences across milestones.

### 4.4. Schema version is not necessarily API version

API `v1` can add optional fields without changing its path. An `OrderCreated` event can have its own schema version because message lifecycles differ from REST endpoints. Do not bump versions for every tiny change; conversely, do not keep the same version if semantics or structures break consumers.

Practical rules:

- Compatible and additive changes: typically keep the major API version, update schemas/documentation, and monitor consumers.
- Incompatible structural or semantic changes: release a new major version or parallel contract.
- Emergency security changes: may require revoking old behavior or forcing rapid upgrades; assess impact and communicate clearly.
- Internal changes not affecting the public contract: no API version bump needed solely for implementation changes.

## 5. Expand-contract: rolling out changes without simultaneous client upgrades

Expand-contract is a phased, compatibility-preserving rollout pattern allowing multiple application versions to operate concurrently during a transition window.

```mermaid
flowchart TD
    A[Current contract] --> B[1. Expand: server accepts both old and new data]
    B --> C[2. Expand responses or write new data in compatible mode]
    C --> D[3. Roll out new clients/consumers in waves]
    D --> E[4. Measure usage and verify old consumers migrated]
    E --> F[5. Deprecate and announce deadlines]
    F --> G[6. Contract: drop old fields/routes in major version or post-sunset]
```

Suppose `customerName` must change to `customerDisplayName`:

**Phase 1 — Expand:** the server returns both fields, backed by the same data source and identical authorization rules. New requests can send the new field while the server still reads the old field during transition. If both appear together, the contract must define precedence or reject conflicting values to prevent ambiguity.

```json
{
  "id": "ord_1001",
  "customerName": "Lan",
  "customerDisplayName": "Lan"
}
```

**Phase 2 — Migrate:** release updated SDKs/clients, update internal consumers, and guide partners. Track which requests still send `customerName` and which responses still depend on the old field. Do not rely solely on published app version counts; observe actual requests and background jobs.

**Phase 3 — Deprecate:** mark the old field as deprecated in OpenAPI, notify consumers, and provide sunset dates and migration guides. Response headers like `Deprecation`, `Sunset`, and a link to deprecation documentation can be used where infrastructure supports them.

**Phase 4 — Contract:** remove the old field only after supported consumers have moved off it or when a new major version is adopted. Retain stored data and historical readability if business requirements demand it.

For database-backed fields, do not drop old columns immediately when deploying new code. Run an expand migration first, dual-write/read under control if needed, backfill data, verify, and only then contract the schema. Avoid diverging write sources; establish one canonical source and a conflict-resolution rule.

## 6. Versioning event and message schemas

Events in queues generally live longer than HTTP requests. A message emitted today might be processed tomorrow; retry or dead-letter queues can retain old events for days. Consequently, new consumers usually must read older messages during transition periods.

### 6.1. Include schema version in metadata

Envelope example:

```json
{
  "eventId": "evt_9001",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-18T09:00:00Z",
  "data": {
    "orderId": "ord_1001",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

Version metadata lets consumers choose the right decoder or adapter. Do not use versioning to bypass validation; each version still requires an explicit schema and clear data bounds.

### 6.2. Choose compatibility modes per schema system

Schema registries often support modes such as backward, forward, full, and transitive variants. Exact semantics depend on the format and registry:

- **Backward:** the new schema can read data written with the previous schema under registry rules.
- **Forward:** older consumers/schemas can read data written with the new schema.
- **Full:** satisfies both directions.
- **Transitive:** checks compatibility across multiple prior versions, not just the immediately preceding one.

In Avro, defaults for new fields and reader/writer schema resolution directly govern compatibility. In Protocol Buffers, never reuse deleted field numbers; reserve removed field numbers and names when appropriate. In JSON Schema, test how each consumer handles unknown properties, required fields, nullability, and enums. Never apply Avro or Protobuf compatibility assumptions to REST JSON without verifying runtime semantics.

### 6.3. Keep consumers idempotent and tolerant of old data

Consumers must handle duplicate events, delayed events, and older versions. Adapters can normalize older schema versions into a stable internal model:

```text
function normalizeOrderCreated(event):
    switch event.schemaVersion:
        case 1:
            return mapV1ToInternalModel(event.data)
        case 2:
            return mapV2ToInternalModel(event.data)
        default:
            quarantine(event, reason="unsupported schema version")
            stopProcessing()
```

Do not silently drop unrecognized messages if doing so loses transactions. Route unsupported messages to a controlled dead-letter/quarantine queue, record the event ID, and raise an alert. Never perform side effects before identifying the schema and validating the payload.

## 7. Security when maintaining multiple parallel versions

Supporting older versions does not mean keeping vulnerabilities or legacy permissions alive. Every version must enforce current security standards:

- Verify tokens, issuer, audience, expiration, and scopes on every version.
- Check function, tenant, ownership, and property permissions in the owning service.
- Maintain validation and payload limits; never weaken validation just so older clients can keep sending invalid data.
- Apply rate limits, quotas, timeouts, and pagination limits on legacy routes too.
- Do not expose additional sensitive fields in compatibility responses if old clients do not need or lack permission to view them.
- Never allow a v1 route to bypass policies because the gateway only protects v2.
- Audit the version invoked, principal, endpoint, and authorization result.
- Restrict or shut down a version if a critical security risk arises, following incident response and notification procedures.

If a v1 schema previously exposed a sensitive field too broadly, do not preserve that behavior purely for compatibility. Controlled security remediation, urgent breaking-change notice, and a migration path may be required. Data protection and access control are mandatory across all versions.

## 8. Contract testing and change control in CI/CD

Do not review OpenAPI diffs by eye alone. A solid pipeline checks multiple layers:

1. **Lint contract:** verify naming, descriptions, security schemes, responses, pagination, and error conventions.
2. **Schema validation:** verify example requests/responses against published schemas.
3. **Compatibility diff:** compare new schemas against supported versions to flag removed fields, type changes, requiredness changes, enum shifts, or response code changes.
4. **Consumer-driven contract tests:** run contracts published by key consumers to verify the new producer still satisfies them.
5. **Provider integration tests:** verify the real server returns accurate schemas, status codes, headers, and semantics.
6. **Security tests:** check authorization, mass assignment, field filtering, tenant isolation, and validation on every version.
7. **Deployment gate:** block breaking changes without an approved new version or migration plan.

### 8.1. Compatibility check example

Suppose the prior schema is:

```yaml
OrderResponse:
  type: object
  required: [id, status]
  properties:
    id:
      type: string
    status:
      type: string
      enum: [PENDING, PAID, CANCELLED]
```

The new schema adds an optional field:

```yaml
OrderResponse:
  type: object
  required: [id, status]
  properties:
    id:
      type: string
    status:
      type: string
      enum: [PENDING, PAID, CANCELLED, PARTIALLY_REFUNDED]
    displayAmount:
      type: string
```

This change may be compatible with tolerant consumers, though new enum values and strict decoders still need testing. Changing `id` to integer, removing `status`, or adding `displayAmount` to `required` would signal a breaking change for many existing consumers.

### 8.2. Testing old and new consumers

For each change, test at least this matrix:

| Producer | Consumer | What to verify |
|---|---|---|
| New server | Old client | Old client parses responses, does not send requests rejected by new server, and triggers no incorrect behavior |
| New server | New client | New contract works properly and permissions are still enforced |
| Old server | New client | New client falls back safely or avoids fields/operations unsupported by old server |
| New consumer | Old message in queue | Consumer reads old messages or quarantines per policy |
| Old consumer | New message | Consumer handles unknown fields/values safely or producer holds back new messages for that group |

Not every combination must be supported indefinitely. The matrix should reflect combinations that can realistically coexist during rollout and rollback windows.

## 9. Observable deprecation and retirement

A version should be retired only when evidence shows consumers have migrated or an explicit decision has been made to disconnect remaining callers. The process should include:

- Announcing the deprecated version or field, the rationale, and the replacement option.
- Publishing the cutoff date for accepting requests or emitting old data formats.
- Notifying registered consumer owners; providing migration guides and code examples.
- Tracking requests by version, client ID, API key, or consumer identity; do not rely solely on `User-Agent`, which may be missing or spoofed.
- Alerting active consumers ahead of the sunset date and supporting pre-cutoff testing.
- Inspecting logs, queues, retries, and dead-letter queues to catch unmigrated background consumers.
- Returning helpful guidance errors after shutdown where appropriate and removing old routes/schemas per data governance procedures.

Example response headers announcing end-of-support timing:

```http
Deprecation: @1798588800
Sunset: Wed, 30 Dec 2026 00:00:00 GMT
Link: <https://developer.example.com/migrations/orders-v2>; rel="deprecation"
```

Date values in the example only illustrate header formatting; at release time, pick real timestamps, align timezones, and validate formatting against applicable standards. Never send sunset headers and then silently shut down an API earlier than announced.

## 10. Example endpoint upgrade roadmap

Suppose an older API returns `fullName`, while a new contract needs separate `givenName` and `familyName` fields to support search and personalization. Do not change types or remove `fullName` in a single deployment.

| Phase | Server/API | Consumer | Transition criteria |
|---|---|---|---|
| 0. Baseline | Document v1 contract and current usage | Old clients use `fullName` | Consumer inventory and owners identified |
| 1. Expand | Add both new fields, keep `fullName`; enforce same read permissions | Old clients need no changes | Old responses remain valid; schema tests pass |
| 2. Migrate | Accept requests per clear precedence rules for new/old fields | New clients prefer the two new fields | Consumer tests and telemetry confirm migration success |
| 3. Deprecate | Mark `fullName` deprecated, send sunset headers | Owners update SDKs/apps/jobs | No critical consumer reads only the old field or approved exceptions exist |
| 4. Contract | Remove old field in v2 or after announced sunset | Consumers adopt v2 | Monitoring, rollback, and support plans ready |

Throughout the process, never use `givenName`/`familyName` as substitutes for access control. If both fields contain personal data, read permissions and logging must still follow data policy. Schema migration must never expose previously restricted fields.

## 11. Safe versioning checklist

- [ ] Identified producers, consumers, data flow directions, and versions that may run concurrently.
- [ ] Classified changes by structure, type, requiredness/nullability, enum, and semantics.
- [ ] Avoided reusing old field names for new meanings or silently changing units.
- [ ] New fields have clear descriptions, types, default/absence semantics, and permission rules.
- [ ] Checked strict decoders, `additionalProperties`, exhaustive enums, and generated client SDKs.
- [ ] Verified request schemas do not permit mass assignment and response schemas do not leak sensitive fields.
- [ ] Chosen a versioning strategy and defined support windows for breaking changes.
- [ ] Prepared expand-contract, rollback, and legacy data/message handling plans.
- [ ] Executed schema compatibility, consumer contract, provider integration, and security tests.
- [ ] Measured usage by client/consumer identity and mapped owners for key consumers.
- [ ] Published deprecation notices, migration guides, sunset dates, and retirement procedures.
- [ ] Every version enforces authentication, authorization, validation, quotas, and auditing.

## Conclusion

Safe schema versioning requires understanding producers, consumers, and compatibility directions for every data flow. Favor additive changes with stable semantics, retain legacy fields during migration windows, apply expand-contract, and verify compatibility through contract tests and telemetry. When a change genuinely breaks the contract, release a new version with a clear migration and retirement roadmap. Every version must uphold consistent validation, authorization, data protection, and resource limits.

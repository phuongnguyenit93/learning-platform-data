# Breaking Changes and Backward Compatibility

An API is a contract between a provider and the clients that consume it. When a provider changes endpoints, request/response schemas, authentication methods, permissions, data rules, or business behavior, running clients may no longer operate as before. A seemingly small change—such as renaming a field, removing an enum value, requiring an additional scope, or reducing a quota—can break old mobile applications, partner integrations, or workers that have not yet been redeployed.

A **breaking change** is a change that causes one or more valid clients built against the old contract to stop working properly without modification. **Backward compatibility** is the ability of a new version to continue supporting clients built against the previous contract within a committed scope. For secure APIs, the contract is not limited to URLs and JSON; it also includes authentication, authorization, tenant scope, readable data, error semantics, rate limits, idempotency, and operational guarantees.

Within the scope of `SECURITY_API_SECURITY`, changes must be evaluated for their impact by endpoint, object, and business flow. The goal is to maintain controlled migration while not keeping dangerous behavior simply because old clients depend on it. When urgent security tightening is needed, incompatible changes may have to be accepted and accompanied by rollout and communication plans to reduce impact.

## 1. What Does an API Contract Include?

An API contract describes how clients interact with the provider and what results clients can rely upon. A contract typically includes:

| Component | Example | Potentially breaking change |
|---|---|---|
| Endpoint and method | `GET /v1/orders/{id}` | Removing a route, changing method, or changing path |
| Request schema | `customerId`, `items`, `pageSize` | Renaming a field, changing type, adding a required field |
| Response schema | `id`, `status`, `total` | Removing a field, changing type, changing nested structure |
| Enums and codes | `PENDING`, `PAID`, `CANCELLED` | Removing or renaming an existing value |
| Semantics | `PATCH` updates sent fields | Changing the meaning of null, defaults, or states |
| Authentication | Bearer token, API key, mTLS | Changing issuer, audience, token profile, or credential scheme |
| Authorization | Scope `orders:read` | Requiring a new permission or changing object scope |
| Error contract | `404`, `409`, `422` and error codes | Changing status/code causing client error handling to break |
| Limits | Pagination, timeouts, rate limits | Lowering caps or changing quotas so valid clients are rejected |
| Side effects | Idempotency, retries, webhooks | Changing how transactions are created or events are sent |
| Security/data policy | Field masking, tenant isolation | Changing which data clients are allowed to receive or update |

A change can be syntactically compatible yet behaviorally incompatible. For example, a response still has the same JSON fields, but `status=APPROVED` now means something different; the client can still parse it, yet may execute the wrong business workflow.

### 1.1. The Contract Includes Security Behavior

The following conditions are part of the contract:

- Which credential type the client needs and which issuer grants it.
- Which audience, scopes, claims, or certificates a token requires.
- Which actions the caller can perform on which objects/tenants.
- Which fields are returned, updated, or masked.
- Whether the API returns `403` or `404` when unauthorized according to policy.
- What size, frequency, concurrency, and time limits apply to requests.
- Whether retries are safe and how long idempotency keys are retained.
- What signature, timestamp, event ID, and retry rules apply to webhooks.

Therefore, reviewing compatibility based solely on OpenAPI schemas or JSON diffs is insufficient. Policies and business flows must also be reviewed.

## 2. Classifying Compatible and Breaking Changes

There are no absolute rules for every API, but the following categories can serve as a starting point for evaluation.

### 2.1. Usually Compatible Changes

The following changes are usually compatible if clients adhere to the contract and parsers are designed appropriately:

- Adding a new endpoint without changing old endpoints.
- Adding an optional response field without changing the semantics of existing fields.
- Adding a new error code while keeping old codes; clients must have a branch to handle unknown codes.
- Adding an optional request field with a compatible default.
- Adding a new permission for a new endpoint without changing permissions on old endpoints.
- Adding optional metadata/headers that old clients can ignore.
- Increasing limits in a controlled way without altering committed quotas or costs.

However, even adding a field can cause errors if a client uses strict deserialization, generated enums, or closed schema validation. Adding an enum value can crash an old application if its code uses an exhaustive switch. Thus, “additive” does not always mean safe; you must know how actual clients behave.

### 2.2. Usually Breaking Changes

- Removing, renaming, or changing the type of a request/response field.
- Changing a field from optional to required or changing a default with business impact.
- Removing/renaming an enum value or changing the semantics of an existing value.
- Removing an endpoint, changing its method/path, or changing the required media type.
- Changing the authentication scheme, issuer, audience, key format, or required token claims.
- Requiring a new scope/permission that causes existing clients to be rejected.
- Changing object/tenant scope or permissions to read/modify data.
- Reducing page size, body limit, rate limit, timeout, or concurrency below levels currently used by clients.
- Changing error statuses/codes that clients rely on for retries or business flow rendering.
- Changing idempotency, retry, ordering, or webhook semantics.
- Changing response field masking such that clients no longer receive previously available data.

### 2.3. Security Changes That May Need to Break Compatibility

Some changes are made to fix vulnerabilities or reduce risk:

- Blocking access to objects belonging to other tenants.
- Removing sensitive fields that were previously returned inadvertently.
- Rejecting tokens with the wrong audience or algorithms that are no longer permitted.
- Revoking default API keys or compromised credentials.
- Requiring explicit scopes for sensitive actions.
- Disabling public debug or management endpoints.
- Lowering request limits after detecting abuse.

These changes may cause old clients to fail, but vulnerabilities must not be maintained just to preserve backward compatibility. Assess urgency, identify affected clients, notify them, and support migration. If the risk is actively being exploited, prioritize blocking the attack vector and handling the incident; the transition window may have to be shortened.

## 3. Examples of Breaking Changes in Secure APIs

| Change | Why clients may break | Remediation approach |
|---|---|---|
| Adding required scope `orders:refund` | Old tokens with only `orders:write` are rejected | Grant the new scope, migrate clients, and enforce least privilege |
| Changing JWT audience | Tokens issued for the old API are no longer valid | Time-bounded token exchange/dual audience if safe |
| Requiring mTLS for integrations | Old clients lack certificates | Provision certificates, run dual support for a limited period, then enforce |
| Hiding `customerEmail` from responses | Old clients use the field to send invoices | Replace with a dedicated endpoint/permission, reducing data exposure |
| Replacing `404` with `403` for cross-tenant objects | Clients change error branches and existence may leak | Keep consistent semantics or announce intentional change |
| Reducing max `pageSize` from 500 to 100 | Clients syncing in batches of 500 fail | Announce, measure usage, and gradually transition to cursor/new pagination |
| Removing enum `PENDING_REVIEW` | Generated clients fail to parse the value | Add a deprecation phase and unknown-enum handling |
| Changing webhook signature header | Consumers cannot verify events | Support two verifiers during a bounded transition window |
| Requiring an idempotency key | Old clients receive errors when creating payments | Update SDK/clients and roll out based on risk level |

Example on authorization: if `POST /payments/{id}/refund` previously required only `payments:write`, but now requires `payments:refund`, the change can cause old integrations to receive `403`. This is a breaking change to the security contract even though the OpenAPI path and request body remain unchanged.

## 4. Assessing Compatibility Before Making Changes

Before releasing, identify who is using the old contract and what they depend on.

### 4.1. Identifying Consumers

Compile a list of:

- Web/mobile applications and currently supported versions.
- API keys/client IDs and partner integrations.
- Internal services, scheduled jobs, and asynchronous workers.
- Webhook consumers and downstream systems.
- SDKs/generated clients and library versions.
- Tenants or customers with custom configurations.

Not all consumers can upgrade simultaneously. Mobile apps may remain on user devices for months; partner integrations require approval cycles; workers may only run on a schedule.

### 4.2. Using Telemetry to Understand Which Contracts Are in Use

Record minimal metadata such as API version, client ID, SDK version if available, endpoint, method, response status, and timestamp. For permission changes, you can measure how many requests use the old scope and how many would be rejected if the new policy is run in a safe observation mode.

Do not log access tokens, API keys, or personal data to identify clients. Use authenticated IDs and non-sensitive metadata. Do not assume a client has stopped using an endpoint simply because there is no traffic for a few days; monthly jobs or disaster recovery processes may still depend on the old endpoint.

### 4.3. Impact Analysis by Endpoint and Flow

For each change, ask:

1. Which endpoints, methods, and API versions are affected?
2. Which request/response fields, enums, or error codes change?
3. Do authentication, scopes, object policies, or tenant boundaries change?
4. Which clients depend on the old behavior?
5. Are there related side effects, retries, webhooks, or asynchronous jobs?
6. Can clients migrate individually, or must they switch together?
7. Is there a safe rollback path if new clients encounter errors?
8. Is the change tied to a vulnerability requiring urgent remediation?

### 4.4. Contract Tests and Consumer-Driven Contracts

Provider tests verify that the new API still satisfies registered consumer contracts. Consumer-driven contract tests can describe the exact requests/responses clients actually use, helping detect altered fields or semantics.

Contract tests do not replace security tests. A consumer test can prove a client receives `200`, but it does not prove a caller from another tenant is denied. Add negative authorization tests, field-level access tests, token profile tests, and abuse/rate-limit tests.

## 5. API Versioning Strategies

Versioning helps providers support multiple contracts during a transition period. There are multiple ways to represent a version; the key is choosing one consistently and clearly defining what belongs to the version.

### 5.1. URI Path Versioning

Example:

```text
GET /api/v1/orders/123
GET /api/v2/orders/123
```

Advantages:

- Easy to observe in logs, gateways, and documentation.
- Easy to route to different implementations.
- Easy to check which version clients are using.

Limitations:

- Can create many routes/controllers or duplicated logic.
- If authorization policies are copied between versions, the two versions can easily drift in security.
- Not every change needs a new version; additive changes can often remain in the same version.

### 5.2. Header or Media Type Versioning

Custom header example:

```http
GET /api/orders/123
API-Version: 2026-11-01
```

Or using a versioned media type:

```http
Accept: application/vnd.example.orders-v2+json
```

The advantage is that the URI does not change and the version can be tied to the representation. The limitation is that clients, proxies, caches, and observability must handle the header/version properly; cache keys must differentiate representations by the appropriate header (`Vary`).

### 5.3. Choosing a Clear Strategy

Do not mix multiple versioning approaches arbitrarily across endpoints without reason. Documentation should state:

- Whether the version resides in the URI, header, or media type.
- Whether versioning applies to the entire API or per resource.
- If the client omits the version, which version the server selects.
- What error is returned for invalid or sunsetted versions.
- Which security policies are shared and which differ by version.
- How caches, gateways, and analytics distinguish versions.

Versioning is a contract management tool, not an authorization mechanism. Both `/v1` and `/v2` must authenticate the caller and check permissions and object scope. Old versions must never be treated as exempt from security controls.

## 6. Backward Compatibility in Request and Response Schemas

### 6.1. Adding Response Fields

Optional fields can usually be added without changing old semantics. However, clients using strict schema validation or generated models may reject unknown fields. SDKs should support unknown fields, or the provider must announce changes according to the published compatibility policy.

Do not add sensitive fields just because clients can ignore them. A field like `internalRiskScore`, `passwordResetState`, or `tenantBillingSecret` can cause data exposure even though the schema change is additive.

### 6.2. Removing or Changing Response Fields

Removing a field is breaking if clients still read it. A safe process:

1. Identify consumers using the field via telemetry or contract tests.
2. Introduce the new field in the response and mark the old field deprecated.
3. Update SDKs, documentation, and migration guides.
4. Monitor traffic reading the old field if appropriate telemetry exists.
5. Remove the field in a new version or after the announced sunset.

If a field exposes sensitive data, do not keep it just to complete a deprecation window. Balance data exposure risk against migration impact and revoke early if needed.

### 6.3. Adding Request Fields

Adding an optional field is usually compatible if old/new servers handle it properly. Adding a required field is usually breaking. If transitioning to required is necessary, deploy in phases:

- Initial phase: the server accepts missing fields and records metrics/telemetry.
- Next phase: SDKs/clients send the new field; the server still accepts the old form during a window.
- Enforce phase: reject requests missing the field after consumers have migrated.

Do not use dangerous defaults to preserve compatibility. For example, if `tenantId` is missing, the server should not silently pick a default tenant; derive the tenant from the authenticated principal or a trusted mapping.

### 6.4. Enums and Unknown Values

Adding an enum value can break old clients if parsers/generated code do not accept unknown values. Clients should have an `UNKNOWN` branch or preserve the raw string; they should not assume an enum set is immutable if the provider can extend it.

Removing or renaming an enum value is breaking. If replacement is needed, add the new value, let clients handle both during a transition period, monitor usage, and retire the old value after deprecation.

### 6.5. Defaults, Null, and Semantics

Changing from missing to `null`, from `null` to empty string, or changing defaults can alter client behavior. For PATCH, clearly define:

- Omitted field: keep the current value?
- Field sent as `null`: clear the value or treat as invalid?
- Field sent as empty string: store empty string or normalize to null?

These semantics need contract tests. Do not change them silently because they can affect validation, authorization, and business workflows.

## 7. Authorization and Authentication During Versioning

Security contract changes must be evaluated separately because a schema-compatible change can still cause requests to be rejected or expand privileges.

### 7.1. Adding Scopes or Permissions

If a new endpoint requires a new scope, clients must be granted appropriate permissions. Do not grant broader scopes just to avoid `403` errors. Follow least privilege and separate permissions by action.

If tightening permissions on an existing endpoint, identify which consumers use the old permissions, which object/tenant scopes are accessed, and the reason for the change. You can run the policy in observation mode first if there is no active exploitation risk; do not prolong observation mode indefinitely instead of enforcing.

### 7.2. Changing Issuer, Audience, or Token Profile

Changing the JWT issuer/audience or requiring new claims can invalidate old tokens. You can support old and new issuers/audiences in parallel for a limited time if both remain secure, but you must:

- Trust only configured issuers.
- Validate audience per resource server.
- Never lower signature/algorithm requirements or accept unverified tokens.
- Set a cutoff time to stop accepting the old profile.
- Monitor usage by client/issuer without logging tokens.

If the old issuer/key is compromised, revoke urgently; do not maintain dual trust just for backward compatibility.

### 7.3. Replacing API Keys or mTLS

When migrating from API keys to mTLS or workload identity, two credentials can be supported during a migration window. Each client needs its own credential, clear scopes, and an expiration deadline. Do not allow a single shared key across all customers or keep legacy credentials indefinitely.

### 7.4. Changing Object and Field Authorization

Tightening object-level authorization or field masking can cause old clients to lose read access to data. That may be a mandatory security change. Provide a legitimate replacement endpoint/permission if a valid use case exists, but do not return out-of-scope data just to preserve the old response.

### 7.5. Error Semantics and Information Hiding

Changing `403` to `404` to hide object existence can affect client error handling. When doing so, document the semantics and test both existing/non-existing objects and same-tenant/cross-tenant cases. Do not let old versions leak object existence if current security policy requires hiding it.

## 8. Rate Limits, Quotas, and Resource Contracts

Rate limits and quotas are part of API usability. Clients may rely on published page sizes, concurrency, timeouts, or quotas.

Before changing them:

- Measure actual usage per client/tenant/endpoint.
- Distinguish system-protection thresholds from commercial contract quotas.
- Announce changes and effective dates.
- Return `429` with `Retry-After` when appropriate.
- Guide clients to use pagination, batching, or asynchronous jobs instead.
- Maintain global safety limits to protect the system when needed.

If abuse or overload is detected, limits may need to be reduced immediately. When doing so, throttle by identifiable principal/tenant/action rather than necessarily blocking an entire shared IP. Protecting availability is a security requirement; unsafe quotas cannot be preserved solely for compatibility.

## 9. Webhook and Event Schema Compatibility

Webhook consumers are often deployed independently and hard to upgrade simultaneously. A webhook contract must specify:

- Event type and schema version.
- Event ID, timestamp, signature, and key ID.
- Retry, timeout, and idempotency rules.
- Event ordering or the possibility of delayed/duplicate events.
- How to handle unknown fields/enums.
- Support duration for old signature versions.

Adding an optional field can be compatible if consumers ignore unknown fields. Renaming events, removing fields, or changing canonicalization or signature headers are usually breaking. When switching signature versions, the provider can sign with both versions for a limited window or publish a new endpoint/event version; consumers must verify signatures with the right key/version and must not skip verification for compatibility.

If the old signature scheme is vulnerable or a key is compromised, it must be revoked immediately. Migration may require re-delivering events or consumer replay from an event store; ensure replay does not cause duplicate side effects using event IDs/idempotency.

## 10. Safe Migration with the Expand–Migrate–Contract Model

A common way to change a contract without requiring all consumers to switch simultaneously is a phased rollout.

```mermaid
flowchart LR
    A[Expand: add new schema/route] --> B[Migrate: move consumers step by step]
    B --> C[Observe: confirm no legacy usage remains]
    C --> D[Contract: remove old contract after sunset]
```

### 10.1. Expand

- Add new fields, endpoints, token profiles, or schemas.
- Keep the old contract working for a defined period.
- Where possible, have the server support reading both old and new formats while normalizing to a single internal model.
- Record metrics by version/client and audit changes.
- Ensure new security policies are enforced on both old and new paths.

### 10.2. Migrate

- Update SDKs and documentation.
- Notify individual consumers and responsible owners.
- Migrate clients by tenant/workload using canary or rolling deployments.
- Monitor authentication, authorization, validation errors, and business outcomes.
- For infrequently active clients, confirm schedules and DR plans.
- Stop issuing new integrations against the old contract once the announced milestone is reached.

### 10.3. Contract

- Confirm old traffic has dropped to zero or has approved exceptions.
- Send final deadline reminders and provide support guidance.
- Shut down old routes/fields/token profiles as planned.
- Verify old requests are properly rejected while new requests continue working.
- Remove unneeded legacy code/configs/secrets.
- Retain audit logs/metadata per retention policy for investigations.

Expand–Migrate–Contract is a deployment technique; it does not require keeping a legacy path if that legacy path poses severe risk. In a compromise scenario, the overlap window can be skipped and revocation performed immediately.

## 11. Deprecation and Sunset

Deprecation signals that an API/field/version still works but is scheduled for replacement or end of support. Sunset is the planned or published time when the resource/version stops serving requests.

A deprecation process should include:

1. Reason and scope of deprecation.
2. Affected version/endpoint/field/header.
3. Replacement version or alternative usage.
4. Deprecation start date and sunset date.
5. Active consumers/tenants and contact owners.
6. Migration guide, SDKs, and request/response examples.
7. Support plan for clients unable to migrate on time.
8. Conditions for shortening or extending the schedule due to security incidents.

### 11.1. HTTP Headers for Deprecation Notices

APIs can use the `Deprecation` header to signal deprecated status and `Sunset` to indicate the planned end-of-service time. A `Link` header with relation `deprecation` can point to guidance documentation.

Illustrative example:

```http
HTTP/1.1 200 OK
Deprecation: @1798761600
Sunset: Sat, 30 Jan 2027 00:00:00 GMT
Link: <https://developer.example.com/deprecations/orders-v1>; rel="deprecation"
```

The date values in the example only illustrate syntax; in implementation, generate accurate timestamps/HTTP-dates conforming to the standard and actual published schedule. Headers do not replace direct partner notifications or migration documentation. Clients may not inspect headers, so providers still need client/version telemetry.

### 11.2. Do Not Deprecate Indefinitely

If an API remains marked deprecated without a sunset date or owner, consumers have no incentive to migrate and providers must maintain multiple implementations long-term. Every deprecation needs a deadline, completion criteria, and an accountable owner. Exceptions must have a justification and a review deadline.

### 11.3. Exceptions for Security Incidents

If an old endpoint allows unauthorized data access, uses weak signatures, or has compromised credentials, the provider may need to sunset early or shut it down immediately. Record the security rationale, assess impact, notify through incident channels, and provide a safe alternative path when possible.

## 12. Managing Versions in Code and Gateways

Versioning easily creates duplicated controllers and policies. Avoid letting each version evolve separate authorization logic.

### 12.1. Separating Contract Adapters from Domain Services

Separate controllers/DTOs can be used per version, then translated into a shared internal command/query model:

```text
HTTP v1 DTO ----> v1 adapter ----+
                                 +--> Application service --> Domain model
HTTP v2 DTO ----> v2 adapter ----+
```

The adapter handles schema and semantics translation. The application service enforces shared authorization, tenant scoping, and business invariants. If a version has a different security policy due to a legitimate requirement, that policy must be explicitly declared and tested—never resulting from copy-paste.

### 12.2. Shared vs. Version-Specific Policies

Controls that must typically remain consistent across versions:

- Authentication and token validation.
- Tenant/object authorization.
- Property-level data protection.
- Auditing and data minimization.
- SSRF protections, validation, and resource limits.
- Rate limiting needed to protect infrastructure.

Some semantics may differ by version, but must never turn an old version into a bypass. For instance, `v1` may return an older response structure during a transition window, yet must still filter sensitive fields per current security policy.

### 12.3. Gateway Routing

A gateway can route `/v1` and `/v2` to corresponding adapters or services. Verify that:

- Gateway and service agree on the version.
- No route aliases bypass authentication/authorization.
- Version headers cannot be overwritten by proxies or interpreted differently across hops.
- Cache keys differentiate versions/representations.
- Rate limits and telemetry are tagged with the correct version/client.
- Unknown versions are explicitly rejected, without silently falling back to a weaker version.

## 13. Database and Internal Event Changes

New API versions often require database schema changes. Avoid deploying a breaking migration while old code is still running.

An expand–contract process for databases:

1. **Expand:** add new columns/tables/indexes while preserving old structures.
2. **Controlled dual read/write:** new code writes data needed for both forms or backfills old data.
3. **Migrate:** switch code and consumers to the new schema and verify data.
4. **Observe:** monitor queries and errors; confirm no code still reads old columns.
5. **Contract:** drop old columns/tables in a later release once certain no consumers remain.

Do not dual-write indefinitely because the two data sources can drift. Define a source of truth, backfill procedure, consistency checks, and rollback path. For event schemas, keep consumers compatible during replay/retention windows; do not remove fields that old workers still need.

## 14. Rollback and Data Compatibility

Rolling back code does not always roll back the database or side effects. If a new version has written data using a new schema, old code may fail to read it. If the API has already sent webhooks, payments, or emails, they cannot be undone simply by deploying an older image.

Before release, determine:

- Can old code read data written by new code?
- Can the migration be rolled back, or only forward-fixed?
- Is there a feature flag to stop the new behavior?
- Can emitted events/webhooks be replayed or cause duplicates?
- Are new credentials/tokens compatible with old verifiers?
- If rolling back, which security policies must still be preserved?

Do not roll back to a vulnerable configuration or compromised credentials. When necessary, keep the security fix and roll back only the faulty functional change using a feature flag or compatibility adapter.

## 15. Testing Backward Compatibility

Testing must cover schemas, semantics, security, and operations.

| Scenario | Expected Outcome |
|---|---|
| v1 client calls v1 endpoint after v2 release | Operates according to v1 contract during support window |
| v1 client sends old request to v2 | Handled or rejected clearly per contract; no ambiguous fallback |
| v2 response adds optional field | Old client handles it per published compatibility policy |
| New enum value appears | Client does not crash or handles unknown values safely |
| Old field is deprecated | Warning/documentation exists; field still works during published window if safe |
| New scope is required | Clients are granted the right scope; callers lacking permission are still denied |
| New JWT issuer/audience | Valid tokens under the new profile are accepted; wrong issuer/audience tokens are rejected |
| Object belongs to another tenant | Denied across all versions |
| Sensitive field was removed | No version inadvertently returns that field |
| Rate limit changes | `429`/`Retry-After` matches contract; tenant quotas remain accurate |
| Webhook signature switches version | Consumer verifies the right signature; no verification bypass path |
| Event is retried/replayed | Idempotency prevents duplicate side effects |
| Version is sunsetted | Returns clear error/documentation and does not route to a weak implementation |
| Code rollback | Data and security invariants remain consistent |

### 15.1. Consumer-Specific Contract Tests

Store consumer-confirmed contracts and run provider verification in CI. For each critical client, verify:

- Request headers, media types, and schemas.
- Response fields/types/enums used by the client.
- Error statuses/codes and retry behavior.
- Token scopes, audience, and object scope.
- Pagination, rate limits, and idempotency.
- Webhook signatures and event ordering.

You do not need to test every implementation detail. Contract tests should reflect the behavior consumers actually depend on.

### 15.2. Security Regression Tests

For each version, run negative tests for anonymous callers, users lacking permissions, other tenants, non-existent objects, tokens with wrong audiences, revoked API keys, and requests exceeding quotas. An old version must still comply with current security policy; versioning is never a reason to skip regression tests.

## 16. Sample Deprecation Plan

Suppose endpoint `GET /v1/reports/export` is replaced by a new job API `POST /v2/report-jobs`.

| Phase | Action | Step Exit Criteria |
|---|---|---|
| Announce | Send notices, migration guide, SDK, and sunset date | Consumers know scope and owner |
| Expand | Deploy v2, keep v1 under current policy | v2 passes contract/security tests |
| Migrate | Move tenants/clients to v2 one by one | v1 usage drops, v2 succeeds |
| Verify | Check periodic jobs, DR, and low-activity clients | No legitimate consumers still require v1, or approved exceptions exist |
| Sunset | Shut down v1 on the announced date | v1 requests clearly rejected, no fallback |
| Cleanup | Remove old code/configs/permissions | No dependencies remain and audit is complete |

If v1 has a flaw allowing cross-tenant data export, fix the policy immediately on both v1 and v2 or perform an emergency shutdown of v1. Do not wait for the normal sunset date.

## 17. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing only OpenAPI schemas | Misses breaking changes in authz, quotas, and semantics | Review security and behavioral contracts as well |
| Treating every additive field as safe | Strict clients or generated enums can fail | Test actual consumers and unknown values |
| Keeping old version with weak policy | Old version becomes a bypass path | Enforce security invariants across all versions |
| Granting broad scopes so clients don't fail | Privilege escalation | Apply least privilege and separate migration |
| Dual-trusting issuers/keys indefinitely | Old credentials remain accepted | Clear sunset deadline and revocation |
| Lacking client/version telemetry | Unknown who still uses the old contract | Metrics by client ID/version |
| Deprecation without an end date | Legacy code persists indefinitely | Sunset date, owner, and cleanup criteria |
| Removing sensitive field in v2 but keeping v1 response | Data exposure continues | Apply new security policy across versions |
| Gateway routes versions differently from service | Auth/policy drift across hops | Test routing and policy end-to-end |
| DB migration breaks old code | Rollback/rolling deploy fails | Expand–migrate–contract |
| Rolling back to weak secrets or configs | Reintroduces vulnerability | Keep security fixes, roll back features separately |

## 18. Breaking Change and Backward Compatibility Review Checklist

- [ ] Contract is defined covering routes, schemas, semantics, authn, authz, limits, and side effects.
- [ ] All affected consumers, SDKs, tenants, workers, and webhook clients are identified.
- [ ] Changes are classified as additive, breaking, or security emergencies.
- [ ] Clear versioning strategy exists with no fallback to weaker versions.
- [ ] Field, enum, default, null, and error semantics are reviewed.
- [ ] Issuer/audience/scope/key changes have migration plans and revocation deadlines.
- [ ] Object/tenant/field authorization is tested across all versions.
- [ ] Security fixes are not delayed solely to preserve backward compatibility.
- [ ] Telemetry exists by client/version without logging tokens/secrets.
- [ ] Contract tests, consumer tests, and security regression tests are in place.
- [ ] Migration uses expand–migrate–contract when appropriate; DB/event schemas are handled compatibly.
- [ ] Deprecation has a reason, owner, documentation, notice, and sunset date.
- [ ] `Deprecation`, `Sunset`, and migration docs are used consistently when applicable.
- [ ] Canary, rollback/forward-fix plans, and side-effect/idempotency checks exist.
- [ ] After sunset, old routes/credentials/permissions are revoked and cleaned up.

Backward compatibility gives clients time to transition, not a commitment to maintain every old behavior regardless of risk. When contracts are fully specified across both data and security, consumers are identified through telemetry, migrations follow clear phases, and old versions continue to enforce current security invariants, providers can evolve APIs safely without turning legacy endpoints into long-term weaknesses.

# Testing SCIM Provisioning in IAM Identity Lifecycle Management

## 1. What Is SCIM Testing and Why Is It Necessary?

**SCIM testing** verifies whether a **System for Cross-domain Identity Management (SCIM)** integration accurately exchanges and applies account, attribute, and group management operations between a **provisioning client** and a **SCIM service provider**. Testing must not stop at verifying HTTP success codes; it must prove **the right person's identity, right permission scope, right timing state, and that drift is detected**.

For example, an employee transfers from Sales to Finance. IAM/IGA computes permissions to add and revoke, then sends a SCIM PATCH to the SaaS app. The API returns `200 OK`, yet due to a broken group mapping, the user still holds `sales-export`. **A test relying only on HTTP 200 reports a false pass**; thorough SCIM testing must read back resources, inspect groups, and compare against IAM's **desired state**.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, SCIM is one link in **Joiner–Mover–Leaver (JML)** lifecycle management: preparing verified identities, creating/updating accounts, managing RBAC/ABAC access, locking or revoking accounts when relationships end, auditing, and reducing residual access. SCIM often works alongside **IdP, SSO, OAuth/OIDC, HRIS, IGA**, target apps, and **service/workload identities**; yet SCIM **is not a login authentication protocol** and does not independently decide business permissions.

**Learning outcome:** after this lesson, readers can build a SCIM v2 test matrix, determine service provider capabilities, write tests for User/Group CRUD and PATCH, filtering/pagination, JML sync, error handling, retries/idempotency, ETag, and security—and know **what evidence suffices to consider provisioning or deprovisioning complete**.

> The subject under test is the **actual behavior and state** of a configured SCIM integration, not an assumption that every service provider supports all optional parts of the standard.

## 2. Architectural Boundaries and SCIM v2 Contracts

Relevant specifications include **RFC 7643 (SCIM Core Schema)**, **RFC 7644 (SCIM Protocol)**, and **RFC 7642 (Definitions, Overview, Concepts, and Requirements)**. SCIM v2 typically runs over HTTPS with **User**, **Group**, and provider-supported extension schemas.

```mermaid
flowchart LR
    HR["HRIS / Contract / Service registry"] --> IAM["Identity registry + JML"]
    IAM --> IGA["IGA / RBAC / ABAC / approvals"]
    IGA --> C["SCIM provisioning client"]
    C -->|HTTPS: GET POST PUT PATCH DELETE| S["SCIM service provider"]
    S --> A["User / Group / application account"]
    A --> O["Observed state / reconciliation"]
    O --> IGA
    IDP["IdP / SSO / MFA"] -->|OIDC or SAML| APP["Application"]
    S --> APP
    APP --> AUTH["Runtime authorization"]
```

| Component | Responsibility | What Must Be Tested |
| --- | --- | --- |
| **Authoritative source** | HRIS decides employment status; contracts decide guests; registry decides workload owners | Events match right identity, version, effective date; never delivered to wrong person |
| **IAM/IGA** | Links identities, computes entitlements, enforces policies and approvals | Desired state, RBAC/ABAC, SoD, no unauthorized privilege grants |
| **SCIM client** | Translates decisions into provider API calls | URL, HTTP method, payload, mapping, auth, retries, and readback |
| **SCIM provider** | Manages User/Group resources per advertised schema and features | IDs, attributes, uniqueness, updates, filtering, versions, errors |
| **IdP/SSO** | Authenticates and issues login sessions/tokens | Never equate SSO success with provisioned accounts |
| **Application/API** | Enforces permissions on specific resources | Verify obsolete rights are gone; handle lingering sessions/tokens |
| **Reconciliation** | Compares desired state against observed state | Final state, residual rights, orphan accounts, exceptions |

**One SCIM User does not necessarily equal one single human worker.** A canonical identity can have multiple target accounts. In SCIM, a User's `id` is assigned by the **service provider**; `externalId` is a correlation key managed by the **client** within the integration context and is not guaranteed globally unique across every implementation.

## 3. Required Testing Layers

Combine multiple testing layers, because tests hitting SCIM endpoints alone cannot verify the entire lifecycle.

| Layer | Scope | Examples |
| --- | --- | --- |
| **Unit** | Local mapping and decision functions inside client | Converting `employeeNumber` to `externalId`, computing membership diffs |
| **Contract/conformance** | HTTP behavior, SCIM schemas, and protocol features advertised by provider | POST User, PATCH Group, `scimType` errors, `ListResponse` responses |
| **Integration** | Real connector against provider test environment | Create user, read `id`, add group, read back |
| **End-to-end JML** | HR/IGA source → SCIM → account/group → application | Joiner grants access; Mover removes old access; Leaver blocks access |
| **Security/negative** | Connector auth, authorization, invalid data, tenant isolation | Expired token, editing User in another tenant, filter injection |
| **Reliability** | Timeouts, retries, delayed events, replication, API rate limits | POST times out after target already created User |
| **Performance/operations** | Large volumes, pagination, resource limits, backlogs | Syncing thousands of accounts within quota and latency limits |
| **Reconciliation/audit** | Detecting drift between deciding source and provider | Direct SaaS grant persists despite SCIM group removal |

**Contract tests** verify conformance of a SCIM implementation within supported features; **end-to-end tests** verify business and security outcomes. Passing “schema conformance” does not prove actual application entitlements updated.

## 4. Test Pre-Work: Read Service Provider Capabilities Before Writing Assertions

Not all servers implement SCIM identically. Before building a test suite, determine **base URL**, version, endpoints, authentication requirements, extension schemas, and provider-advertised capabilities.

Common discovery endpoints:

```http
GET /scim/v2/ServiceProviderConfig HTTP/1.1
Accept: application/scim+json

GET /scim/v2/Schemas HTTP/1.1
Accept: application/scim+json

GET /scim/v2/ResourceTypes HTTP/1.1
Accept: application/scim+json
```

Illustrative **excerpt** of `ServiceProviderConfig` (not a full response):

```json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"],
  "patch": {"supported": true},
  "bulk": {"supported": false, "maxOperations": 0, "maxPayloadSize": 0},
  "filter": {"supported": true, "maxResults": 200},
  "sort": {"supported": false},
  "etag": {"supported": true},
  "changePassword": {"supported": false},
  "authenticationSchemes": [
    {"type": "oauthbearertoken", "name": "OAuth Bearer Token",
     "description": "Bearer access token", "primary": true}
  ]
}
```

This is only a **subset example** for the lesson: real endpoints may also publish `documentationUri` and additional schema fields. **Never copy illustrative configs as actual results.** For each provider, record observed capabilities and set test conditions:

- If `patch.supported=false`, **do not label the provider non-compliant solely for lacking PATCH**; test PUT or the vendor-documented supported path.
- If `filter.supported=false`, do not assume Search with filter works; another account mapping method may be needed.
- If `sort.supported=false`, do not assert sorted results.
- If `etag.supported=true`, add `If-Match` and version-conflict tests.
- For `bulk`, test `/Bulk` only when supported; enforce size/operation limits.
- Read `ResourceTypes` and `Schemas` to determine resource types, `schemaExtensions`, required/optional attributes, `mutability`, `returned`, `uniqueness`, and filtering support.
- Separately document deviations or limits **documented by the vendor**; log them as integration limits rather than silently ignoring data errors.

**Discovery may also require authentication** depending on deployment; never assume the three endpoints are publicly open.

## 5. Designing Test Data and Safe Environments

A SCIM test suite must use a **sandbox tenant or authorized staging environment**, prefixed test accounts and groups, and never rely on real employee identities or data. Any `DELETE`, `active=false`, or group removal must run strictly on **owned test fixtures that can be safely cleaned up**.

Example test data design:

| Attribute | Synthetic Value | Purpose |
| --- | --- | --- |
| IAM `identityId` | `test-identity-501` | Canonical key for JML reconciliation |
| SCIM `externalId` | `it-jml-501` | Correlation controlled by SCIM client |
| SCIM `userName` | `it.scim.501@example.test` | Dedicated sandbox username |
| Provider `id` | Returned by server after POST | Used for exact GET/PATCH/DELETE |
| Baseline Group | `it-employees-basic` | Access retained during Mover |
| Old Group | `it-sales-readers` | Tests revocation |
| New Group | `it-finance-readers` | Tests grant |
| Source version | `101`, `102`, `103` | Blocks duplicate/out-of-order events |
| Effective time | Synthetic time in test clock | Tests before/after effective date |

Maintain a **test manifest** recording `requestId`, created provider `id`s, `externalId`, group IDs, and cleanup outcomes. **Never delete resources found merely by fuzzy name matching against fixtures**: prove the resource belongs to the exact test run and right tenant.

### Seed Data and Repeatability

Each run can generate a unique namespace, e.g., `it-scim-20261123-<runId>`, to prevent collisions across workers/CI. Never embed secrets into `userName`, `displayName`, or logs. For race or event-ordering tests, use versioned events and controlled clocks so results are reproducible.

Test suites should categorize environments:

- **Mock provider:** fast mapping/validation checks, though not fully representative of real providers.
- **Provider sandbox:** checks schemas, connectors, APIs, and real behavior.
- **UAT with synthetic data:** tests JML and app permissions against near-production policies.
- **Production monitoring:** non-destructive checks, reconciliation/telemetry within granted permissions; never run destructive negative tests on live accounts.

## 6. Testing HTTP Contracts, Schemas, and Error Responses

SCIM v2 typically uses `Content-Type: application/scim+json` for JSON resources or messages; clients send `Accept: application/scim+json` as needed. Verify exact **HTTP methods, paths, statuses, headers, JSON `schemas`, attributes, and resource identifiers**.

| Command | Typically Expected Protocol Result | Additional Assertions Needed |
| --- | --- | --- |
| `POST /Users` | Creates User, typically `201 Created` and target resource/ID | `id`, `Location`/`meta.location` if applicable, correlation |
| `GET /Users/{id}` | `200 OK` with valid User | Exact target ID, no unreadable attributes leaked |
| `GET /Users?filter=...` | `200 OK` with `ListResponse` when filtering supported | `totalResults`, `Resources`, pagination |
| `PUT /Users/{id}` | Replaces representation per schema/provider conditions | Preserves readOnly/immutable fields per rules, no unintended data loss |
| `PATCH /Users/{id}` | Partial update when `patch.supported=true` | `Operations`, `op`, `path`, `value`, final state |
| `POST /Groups` | Creates Group with Group schema | Accurate Group ID and memberships |
| `PATCH /Groups/{id}` | Modifies membership when supported | Adds/removes exact user without breaking other groups |
| `DELETE /Users/{id}` | Deletes User if permitted by API and policy, typically `204 No Content` | Verify account lost access; data/retention handled separately |

**Never hardcode “every update must return HTTP 200.”** A successful operation may return a resource body or no body per protocol and provider support; consult RFC/profile/vendor docs for each operation. **Never infer final state from status codes alone** if async sync or separate permission sources exist.

### SCIM Error Schema

On invalid requests, SCIM responses may carry the error schema:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:Error"],
  "scimType": "uniqueness",
  "detail": "userName conflicts with an existing account",
  "status": "409"
}
```

Tests must confirm **HTTP status matches the scenario, error format is valid, and internal secrets are not leaked**. The `detail` text above is illustrative, not fixed required phrasing. Other `scimType` values can include `invalidSyntax`, `invalidFilter`, `mutability`, `invalidValue`, or `tooMany` under defined conditions.

## 7. Testing Create User: Adding the Right Person with Accurate Data

**Test Case U-01:** create a nonexistent User in sandbox.

```http
POST /scim/v2/Users HTTP/1.1
Content-Type: application/scim+json
Accept: application/scim+json
Authorization: Bearer <TEST_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "it-jml-501",
  "userName": "it.scim.501@example.test",
  "name": {"givenName": "Mai", "familyName": "Tran"},
  "displayName": "Mai Tran",
  "emails": [{"value": "it.scim.501@example.test", "type": "work", "primary": true}],
  "active": true
}
```

This is an **illustrative request**; use only tokens dedicated to test environments and never store live tokens in docs. When logging outcomes, redact authorization headers and PII.

**Required assertions:**

1. Provider returns User creation outcome per published contract; response payload has valid `schemas`.
2. Provider generates **`id` scoped to the service provider**; client persists `identityId → providerId` mapping.
3. `externalId` and client-writable attributes are stored/represented per agreed schema and normalization rules.
4. GET using the returned `id` retrieves **exactly one User** in the authorized tenant.
5. Server-owned attributes like `meta` and `id` cannot be arbitrarily set or overwritten by the client.
6. User has expected state: `active=true` only when the Joiner event **reached its active date** and policy permits.
7. Account appears in the target app after sync within agreed latency bounds; if testing SCIM server alone, explicitly note **runtime access not yet verified**.

**Accompanying negative tests:** missing schema-required `userName`, invalid `schemas`, duplicate `userName`, improper writes to `readOnly` attributes, values exceeding provider limits. Never rely on undocumented “auto-correction” behaviors.

## 8. Testing Read, Search, Filter, and Pagination

SCIM `ListResponse` differs structurally from a single User. Illustrative example when Search returns one match:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:ListResponse"],
  "totalResults": 1,
  "startIndex": 1,
  "itemsPerPage": 1,
  "Resources": [
    {
      "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
      "id": "sp-user-501",
      "externalId": "it-jml-501",
      "userName": "it.scim.501@example.test",
      "active": true
    }
  ]
}
```

**Test R-01 — GET by id:** use the exact `id` from POST, comparing keys and reliable fields. Testing a nonexistent ID must return an appropriate error rather than mistakenly returning the first User.

**Test R-02 — Filter:** when `filter.supported=true`, test:

```text
userName eq "it.scim.501@example.test"
externalId eq "it-jml-501"
userName sw "it.scim."
emails[type eq "work" and value co "@example.test"]
```

Filters must be **properly URL-encoded** in HTTP requests. Filter support per attribute depends on schema `filtering` settings and provider; never assume full support for every expression. If the provider rejects an operator or attribute, check for the documented error instead of silently receiving the whole list.

**Test R-03 — Pagination:** when list queries are supported, test `startIndex`, `count`, `totalResults`, and `itemsPerPage`; SCIM `startIndex` uses **1-based** indexing. Create multiple synthetic Users, fetch all pages, and verify zero omissions or duplicates by provider `id`. If data mutates mid-pagination, recognize snapshot instability rather than assuming a consistent transaction across pages.

**Test R-04 — Sorting/attribute selection:** request `sortBy`/`sortOrder` only when `sort.supported=true`; test `attributes`/`excludedAttributes` per schema and `returned` settings. Expect passwords or `returned=never` fields never to leak in responses.

## 9. Testing Updates: PUT and PATCH Differ

**PUT** and **PATCH** both modify resources yet carry different semantics. PUT normally replaces the resource representation per SCIM update rules; PATCH applies **an explicit set of intended operations**. When writing tests, never treat PUT like editing only the fields listed in the payload while ignoring others.

| What to Test | PUT | PATCH |
| --- | --- | --- |
| Update rules | Verify representation replacement per schema/provider | `Operations` with `add`, `replace`, `remove` |
| Omitted attributes | Verify behavior per SCIM mutability and provider rules | Typically leaves non-targeted attributes untouched |
| Test focus | Resource integrity, readOnly/immutable fields, multi-valued attributes | Paths, sub-attributes, value filters, atomicity, and errors |
| Retry safety | Check current state, revision, and mapping | Apply repeated ops safely; avoid cross-epoch grant/revoke bugs |
| Final check | GET/readback representation | GET/readback both modified and unrelated fields |

### Case U-02 — PATCH Changing Attributes and Status

```http
PATCH /scim/v2/Users/sp-user-501 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <TEST_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "displayName", "value": "Mai Tran (Finance)"},
    {"op": "replace", "path": "active", "value": true}
  ]
}
```

**Assertions:** when the provider supports PATCH and these paths, GETting the User must reflect the new `displayName` and accurate `active`; attributes outside the operations such as `externalId` and `userName` must persist per schema rules. If one operation violates mutability, tests must verify the entire request **was not partially applied** per SCIM PATCH atomicity semantics.

### Case U-03 — PUT with Complete Payload, Zero Attribute Loss

To test PUT, create a User with multiple attributes first, send a schema-valid representation, and confirm **the right fields are replaced, retained, or cleared per SCIM and vendor rules**. Never “assume” the server preserves every omitted field; never omit required fields and blame the backend when the client broke the contract.

## 10. Testing Groups and Memberships: Where Permission Bugs Hide

Groups are where many systems map entitlements. **SCIM Group testing must verify actual membership**, not just creation of a group record with the right name.

### Case G-01 — Create Group

```http
POST /scim/v2/Groups HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <TEST_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
  "displayName": "it-finance-readers",
  "members": [{"value": "sp-user-501"}]
}
```

`value` is the **SCIM User ID at the service provider**, not IAM `identityId` or email. If the provider allows Group creation only via console or lacks Group APIs, the test suite must reflect **the actual contract and integration limits** rather than firing G-01 unconditionally.

### Case G-02 — Add Member via PATCH

```http
PATCH /scim/v2/Groups/sp-group-finance HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <TEST_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [{"value": "sp-user-502"}]
    }
  ]
}
```

**Verification outcome:** the group adds exactly one membership for `sp-user-502` per policy, creates no duplicates, and does not drop `sp-user-501`. Providers may format `display`, `$ref`, and member ordering differently; compare **the set of member IDs** rather than raw JSON ordering.

### Case G-03 — Remove Member via PATCH

```http
PATCH /scim/v2/Groups/sp-group-finance HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <TEST_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "remove", "path": "members[value eq \"sp-user-501\"]"}
  ]
}
```

**Verification outcome:** only `sp-user-501` is removed; remaining members stay intact. This uses a filter-style SCIM PATCH **valuePath**. If the provider does not support this specific form, check its documented Group update method and tag tests by capability.

### Additional Cases Needed

- Nonexistent member or user belonging to a different tenant.
- Nonexistent group or group disallowing member edits.
- Adding the same user twice across two requests; must not produce two effective grants.
- User leaves Group A and joins Group B; **Group A permissions are genuinely gone in the app**.
- User has multiple grant paths for one right: removing from Group A **is insufficient** if granted directly or via Group C.
- Nested groups and `memberOf`: **never assume** all providers support or interpret them identically.
- Renaming `displayName` does not alter permissions if the app maps by Group ID; check exact mapping contract.

## 11. Testing Leaver: active=false, DELETE, and Deprovisioning

This test group carries high security impact because it targets **residual access**. Distinguish **account disabling** from **resource DELETE**.

### Case L-01 — Status-Based User Deactivation

```http
PATCH /scim/v2/Users/sp-user-501 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <TEST_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

Assertions:

1. Provider accepts the change if `active` is supported and writable.
2. GET/readback or reliable reconciliation confirms the User is no longer active per contract.
3. The account **cannot initiate new logins** in the app if `active=false` is properly wired into login checks.
4. Obsolete groups/permissions must be revoked per lifecycle, not assumed from `active=false`.
5. Issued **SSO sessions, access tokens, refresh tokens, PATs, and API keys** must be inspected or revoked per product capabilities; SCIM does not auto-clear them all.
6. Data retention/handover workflows remain intact per policy; disabling does not equate to deleting data.

### Case L-02 — DELETE Resource

Run `DELETE /Users/{id}` only on **dedicated test users** when the environment/target permits deletion. Verify response per contract, re-query state, observe account/permission impact, and confirm no duplicate users remain from other provisioning sources.

**Never use DELETE as a universal substitute for Leaver.** Many enterprises must disable first and retain data for retention; premature deletion can destroy documents, audits, or handover paths.

### Case L-03 — Preventing Reactivation from Stale Events

After processing Leaver `version=103`, replay a Joiner/Mover event with `version=101`. **This tests the IAM/connector orchestrator**, not a SCIM server understanding HRIS versions. The client must reject stale events or check current source state—never calling `active=true` to reopen the account.

## 12. Testing JML from Decision to Application

An E2E test does not stop at the SCIM API; it follows **business event → desired state → provisioning → observed state → enforced permissions**.

| Scenario | Event and Decision | Typical SCIM Action | Completion Criteria |
| --- | --- | --- | --- |
| **Joiner** | HRIS confirms start date, IGA approves baseline roles | Create User, update attributes, Add Group | Right-person account and least-privilege rights active on exact date |
| **Pre-hire** | Event arrives prior to start date | Stage User in restricted state or schedule | Cannot access prior to `effectiveAt` if policy disallows |
| **Mover** | Department or project change, recompute RBAC/ABAC | PATCH attributes; Remove old Group, Add new Group | Old permissions gone; zero SoD violations during transition |
| **Leaver** | HRIS/contract confirms end | PATCH `active=false`, remove Groups, handle account | Invalid logins/permissions blocked; data handled properly |
| **Rehire** | Person returns under new relationship | Link/Reactivate or create anew per policy | Unapproved legacy rights or credentials never restored |
| **Expired Guest** | Host contract/sponsor expires | Disable guest, revoke memberships | Active home IdP still cannot access host resources |
| **Service identity Mover** | Workload changes owner/environment | Update resource if provider models it; other APIs as needed | Owner, scopes, credentials, and actual rights reflect new decision |

**JML's `effectiveAt` is not a mandatory attribute in core SCIM User.** It is usually managed by IAM/orchestrators; tests must prove the orchestrator does not trigger or enable access before allowed timestamps, rather than expecting SCIM providers to parse HR schedules.

### Testing Segregation of Duties (SoD)

If a Mover shifts someone from invoice creator to approver, tests must verify there is no moment where they simultaneously hold conflicting rights **outside an approved exception**. Depending on policy, the orchestrator may have to remove Group A **before** granting Group B. This tests **policy/orchestration + SCIM observed state**, not just standalone PATCHes.

## 13. Correlation, Duplicate Accounts, and Idempotency

**Idempotency** is an essential operational requirement when networks fluctuate or JML sources replay events. If a client sends POST Create User, the provider creates the account, and the response is lost, blindly sending another POST can create a duplicate account or cause a conflict.

### Test I-01 — POST Timeout After Server Creation

1. Have the test environment simulate connection drop after the provider completes POST.
2. Client marks state **unknown**, rather than immediately picking another username.
3. Client looks up the account by known `provider id` or verified correlation keys `externalId`/`userName` per contract.
4. If a **unique** matching resource is found, client records the prior creation outcome; if ambiguous, route to review.
5. Retries must guarantee **only one final account** linked to the canonical identity.

**SCIM defines no universal mandatory idempotency-key header across all providers.** If a provider offers a proprietary feature, test that feature; otherwise implement client-side idempotency via state ledgers, stable mappings, uniqueness checks, and readback.

### Test I-02 — Duplicate Events

Replay a Mover event with the exact same `eventId` twice. The client must not create extra group grants or unintended removals/restorations. Log `eventId`, policy version, account mapping, and confirmed operations.

### Test I-03 — Rehire and Lifecycle Generations

Leaver version `105` disables an account; later, Rehire `generation=2` is approved. A retry of the old Leaver must not disable the account under the new rehire generation. Tests must check **authoritative source, version/generation, and latest state** before executing SCIM operations.

### Correlation Keys Must Not Rely on Email Alone

Emails or usernames can change or be recycled. Correlation tests should cover name changes, email changes, multi-tenant setups, shared email across two subjects, and two historical accounts tied to one person. Systems must use canonical `identityId` and verified provider resource IDs—never auto-linking two users solely because names look alike.

## 14. Testing Concurrency, ETag, and Conditional Updates

If a service provider advertises `etag.supported=true`, resource **entity tags** and HTTP conditional requests like `If-Match` help curb lost updates.

Example test flow:

```http
GET /scim/v2/Users/sp-user-501 HTTP/1.1
Accept: application/scim+json

HTTP/1.1 200 OK
ETag: W/"rev-7"

PATCH /scim/v2/Users/sp-user-501 HTTP/1.1
If-Match: W/"rev-7"
Content-Type: application/scim+json
Authorization: Bearer <TEST_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "displayName", "value": "Updated by test"}
  ]
}
```

This snippet **illustrates a two-HTTP-message sequence**; ETag values come from the provider and cannot be guessed. After GET, if another client modifies the resource, requests carrying the **stale ETag** must normally be rejected with `412 Precondition Failed` when preconditions are properly supported.

Test suite should cover:

- Matching `If-Match` version → update applied, readback accurate.
- Stale `If-Match` → appropriate error, newer version not overwritten.
- Two clients concurrently editing the same User or Group → no lost memberships/rights.
- Provider lacks ETag support → use client-side retry/readback and serialization instead of expecting unadvertised preconditions.

**ETag does not replace HRIS/JML versions.** ETag tracks resource version **at the provider**, whereas `sourceVersion` tracks business decision order; check both layers to block late events.

## 15. Testing Data, Schema, and Attribute Errors

Negative tests must prove providers and clients **reject or safely handle** bad payloads instead of silently creating invalid permissions or identifiers.

| Test Group | Input Data | Assertion |
| --- | --- | --- |
| Missing required field | User missing `userName` when required | Appropriate error; no valid account created |
| Wrong type | `active` sent as string `"true"` instead of boolean | Schema/validation error; not auto-accepted |
| Wrong schema URN | Unrecognized `schemas` or missing required schema | Appropriate error; no out-of-contract changes |
| Wrong mutability | Editing `id` or `readOnly` attribute | Server-owned identifiers unaltered |
| Wrong uniqueness | Two Users sharing `userName` in server uniqueness scope | Never creates two indistinguishable accounts |
| Bad PATCH path | Nonexistent or disallowed path | Appropriate SCIM error; no partial update |
| Multi-step PATCH with one bad step | Step 1 valid edit, step 2 violates schema | **Atomicity:** step 1 must not persist as final state |
| Bad array value | Member missing ID or wrong type | No accidental permission grant |
| Nonexistent ID | GET/PATCH unknown ID | `404` or context-appropriate error |
| Oversized value | `displayName`, `userName` exceeding limits | Controlled error; no crash or truncated write |
| Extension attribute | Unregistered vendor extension field | Handled per schema/provider; never blindly trusted |

**When a provider intentionally normalizes input per schema**, tests should verify the normalized result is **safe and explainable**, rather than treating all transformations as bugs. Avoid vague assertions like “400 is fine” everywhere; also assert **the resource was not modified unlawfully**.

### Multi-Valued Characteristics

Attributes such as `emails`, `phoneNumbers`, and `members` can be multi-valued. Test suites must check `primary`, `type`, replacing/removing one element, uniqueness constraints when enforced by schema, and integrity of remaining elements. Never compare arrays by order unless the schema/contract guarantees order preservation.

## 16. Testing Filters, Escaping, Unicode, and Injection Defense

SCIM filters use their own syntax, distinct from SQL and LDAP filters. Examples:

```text
userName eq "it.scim.501@example.test"
userName sw "it.scim."
emails[type eq "work" and value co "@example.test"]
active eq true
not (active eq false)
```

When receiving usernames from another system, **never build filter strings via unescaped/unencoded concatenation**. Clients must escape SCIM string values syntactically and URL-encode queries; never use **LDAP filter** escaping functions for **SCIM filters**, as the languages differ.

Cases to test:

1. Values containing double quotes, backslashes, `&`, `+`, `%`, accented Unicode characters, and spaces.
2. Intentionally malformed filter input → controlled error; never return all Users by ignoring the filter.
3. Filter querying accounts in another tenant → zero leakage beyond token/tenant scope.
4. Complex/deep filters or large results → enforce size/time/rate caps to avoid resource exhaustion.
5. Matching and case sensitivity per **schema matching rules/`caseExact`**, never assuming standard Java string equality.
6. Unicode inputs in different normalization forms → never conflate distinct identities; document normalization rules.
7. When filtering is unsupported, connector uses an approved fallback; never download the entire directory over-privileged and filter client-side.

**Security tests should not run on production data or accounts.** Fuzz filters and payloads in sandboxes under request caps to prevent DoS or PII leaks.

## 17. Testing SCIM Connector Authentication and Authorization

A SCIM endpoint typically holds high privilege: able to create/lock accounts and alter groups. Thus, **protecting provisioning client credentials is a critical security item**.

### Cases to Include

| Case | Objective | Expected Result |
| --- | --- | --- |
| Missing token | Check whether endpoint enforces auth per policy | Access denied; no resources exposed |
| Invalid/expired token | Check validation | Disallows out-of-scope read/write |
| Read-only token tries PATCH | Check authorization | Mutation denied; state unchanged |
| Tenant A token edits Tenant B User | Check tenant isolation | Denied without leaking sensitive info |
| Token issued for another app | Check audience/scope if supported by tech | Rejected as wrong context |
| Connector scoped to regular Groups tries admin Group | Check least privilege | Self-escalation denied |
| Unencrypted transport | Check TLS/transport policy | Never send credentials over insecure connections |
| Revoked connector credential | Check behavior after secret/token revocation | New requests rejected per contract |
| Auditing privileged ops | Trace who altered group/active | Safe trace without exposing bearer tokens |

**The SCIM RFCs do not force every service provider to use identical OAuth setups.** SCIM API authentication/authorization follows vendor policy and capabilities; tests must validate token issuance, scopes, and lifetimes per actual contract. If using OAuth bearer tokens, protect secrets, audiences, mTLS where applicable, and environment scoping.

### Preventing Cross-Tenant and Out-of-Band Grants

A token allowed to call SCIM **must not automatically edit every tenant or privileged group**. Minimal tests cover connector rights over partitioned Users/Groups, list query behavior, and rules preventing `externalId` or query filters from crossing tenant boundaries.

For `admins` groups or special privileges, IGA/owners must record approved decisions before the client sends memberships. SCIM is solely the execution channel: **connector authorization** and **user permission governance** are two distinct layers.

## 18. Testing Information Security, Logging, and PII Protection

SCIM exchanges identity data; many payloads carry personal information. Tests should prove:

- Clients never log `Authorization` headers, access tokens, client secrets, passwords, private keys, or raw reset tokens.
- Error responses never expose stack traces, backend credentials, internal queries, or out-of-scope user data.
- Logs capture `requestId`, safe target ID references, timestamps, operations, outcomes, and `sourceEventId`—traceable without dumping entire payloads.
- Transport uses **TLS with certificate and hostname verification**; never disable verification just to “pass tests.”
- Connectors avoid sending unnecessary fields; payloads obey **data minimization**, schemas, and privacy policies.
- PII in fixtures is synthetic, with defined cleanup and retention limits.
- `GET /Users`/filter queries return only attributes the client is authorized to read.
- Password fields or `returned=never` data do not leak in responses where applicable.
- Test tokens cannot accidentally hit production; endpoints are allowlisted and secrets isolated.

**SCIM does not require storing or distributing user passwords to every SaaS app.** When apps use SSO via IdP/OIDC/SAML, avoid creating a parallel local password path unnecessarily. Sign-in, MFA, and sessions must be tested at the IdP/application layers.

## 19. Testing Resilience: Timeouts, Retries, Rate Limits, and Partial Success

Provisioning integrations are distributed systems: HRIS events, IAM policies, queues, SCIM clients, providers, and apps all participate. A success response does not mean the full workflow succeeded **instantly**; nor does a timeout prove the request wasn't applied.

| Simulated Fault | How Client Should React | Assertion |
| --- | --- | --- |
| Network drop before send | Retry per policy if source remains valid | No unintended target changes |
| Lost response after POST created | Readback/correlation before retry | Zero duplicate accounts |
| `429 Too Many Requests` | Throttle/backoff; honor `Retry-After` if present | No provider flooding; backlog monitored |
| `503 Service Unavailable` | Bounded retry with jitter where appropriate | Event not dropped; alerts on SLA breach |
| `401/403` | Investigate credential/rights; do not retry endlessly like network glitches | Never swap tokens or widen rights arbitrarily |
| `409 Conflict` on Create | Check uniqueness/correlation | Never pick another username and mis-bind identity |
| `412 Precondition Failed` | Refresh ETag/observed state and recompute plan | Never overwrite concurrent edits |
| Provider applies PATCH with delayed readback | Poll within valid timeout/SLA | Never jump to wrong “unapplied” or “done” conclusions |
| One target succeeds, another fails | Workflow `PARTIAL`, retry failed target | Never declare JML complete |
| Mover arrives after Leaver | Check source version/current state | Never re-grant revoked access |

### Backoff and Resource Limits

Retries should enforce **attempt/duration bounds, exponential backoff with jitter, dead-lettering or escalation**, separating non-retryable errors (`400` bad schema, `403` missing rights) from transient ones. When `Retry-After` is present and valid, clients must honor it per policy.

**Never blindly roll back permissions.** If an old right was revoked for SoD and the new grant failed, instant rollback can restore a disallowed privilege. Recovery workflows must re-evaluate current desired state.

## 20. Test Harnesses and Automated Assertions

An automated test suite can use Postman/Newman, HTTP test frameworks, Java integration tests, or custom tooling. Regardless of tooling, **the core logic is stateful tests + readback + cleanup**.

### Pseudocode Test Runner Example

```text
runScimConformanceAndJmlTests(sandbox):
    assert sandbox.endpointIsExplicitlyAllowed()
    capabilities = scim.getServiceProviderConfig()
    resourceTypes = scim.getResourceTypes()
    schemas = scim.getSchemas()

    fixture = createUniqueSyntheticJmlIdentity()
    testLedger.record(fixture)

    try:
        user = scim.createUser(fixture.user)
        assert user.id is not empty
        testLedger.recordProviderUserId(user.id)

        observed = scim.getUser(user.id)
        assert correlatesToSameIdentity(observed, fixture)

        if capabilities.filter.supported:
            search = scim.searchUsersByEscapedFilter(fixture.externalId)
            assert exactlyOneAuthorizedMatch(search, user.id)

        if capabilities.patch.supported:
            scim.patchUser(user.id, fixture.safeAttributeChange)
            assert waitUntilObserved(user.id, fixture.expectedAttributes)

        group = createFixtureGroupIfSupported()
        if group exists and capabilities.patch.supported:
            scim.addGroupMember(group.id, user.id)
            assert waitUntilMembershipPresent(group.id, user.id)
            scim.removeGroupMember(group.id, user.id)
            assert waitUntilMembershipAbsent(group.id, user.id)

        simulateTrustedMoverEvent(fixture, version=2)
        assert desiredAccessEqualsObservedAccess(fixture)

        simulateTrustedLeaverEvent(fixture, version=3)
        assert targetAccountDisabledIfSupported(user.id)
        assertNoUnauthorizedRuntimeAccessIfE2EIsConfigured(fixture)

    finally:
        cleanupOnlyResourcesCreatedByThisTestRun(testLedger)
        reportUncleanedResourcesForManualReview()
```

The pseudocode contains illustrative functions, **not a concrete SCIM SDK**. In real deployments, some providers forbid creating Groups via API or deleting Users; the test harness must read capabilities and contracts upfront and apply **reasoned skips** instead of silently passing.

### What Assertion Helpers Should Check

- **Schema assertions:** verify `schemas`, types, resource IDs, required/returned/mutability.
- **Identity assertions:** `identityId ↔ externalId ↔ provider id` mapping, exact tenant.
- **State assertions:** conditional User/Group readback, never comparing raw JSON by field order.
- **Policy assertions:** new/old RBAC/ABAC rights, effective dates, SoD, exceptions.
- **Security assertions:** connector credentials, tenant boundaries, authorization, zero leaked secrets.
- **Operational assertions:** retries/partials/audits and time-to-converge limits.
- **Cleanup assertions:** test-created objects deleted/disabled per sandbox policy, no paid seats or stray rights left behind.

A trustworthy “pass” records **synthetic inputs, request ID, timestamps, expected state, observed state, and check outcomes**, rather than just “HTTP 2xx.”

## 21. Minimum SCIM Test Case Matrix

Below is a **starter baseline suite**. IDs and outcomes are for test organization; adapt each group to actual provider capabilities.

| ID | Group | Test Case | Pass Criteria |
| --- | --- | --- | --- |
| D-01 | Discovery | Read `ServiceProviderConfig` | Config clearly advertises schemas and capabilities |
| D-02 | Discovery | Read `Schemas`/`ResourceTypes` | Exact User/Group and supported extensions known |
| U-01 | User | Valid POST User | Right provider ID, mapping, status |
| U-02 | User | GET User by provider ID | Right User, no leaked fields |
| U-03 | User | POST missing required field | No invalid account created |
| U-04 | User | POST duplicate `userName` | No duplicate account violating uniqueness |
| U-05 | User | PATCH updating attributes | Only valid targeted fields change |
| U-06 | User | PUT valid representation | Final state matches schema/contract |
| U-07 | User | Multi-op PATCH with one error | Zero partial updates persisted |
| R-01 | Search | Filter right User | Returns exact subject and tenant |
| R-02 | Search | Malformed filter syntax | Appropriate error; filter not ignored |
| R-03 | Search | Multi-page pagination | Zero omissions/duplicates under test conditions |
| R-04 | Search | Attribute selection | Honors read rights; never returns `never` data |
| G-01 | Group | Create Group/membership | Group and members use right target IDs |
| G-02 | Group | Add member | New member added, existing members kept |
| G-03 | Group | Remove member | Only requested access removed |
| G-04 | Group | Missing/cross-tenant member | No mis-granted permissions |
| E-01 | Concurrency | Matching `If-Match` | Valid update when ETag supported |
| E-02 | Concurrency | Stale `If-Match` | Lost update rejected |
| I-01 | Idempotency | Timeout after successful POST | One final account, zero duplicates |
| I-02 | Idempotency | Duplicate JML event | Zero erroneous grants/revocations |
| I-03 | Ordering | Old Mover after Leaver | Account/rights not reopened |
| S-01 | Security | Read-only token tries PATCH | Denied; state unchanged |
| S-02 | Security | Tenant A token accesses Tenant B | No cross-tenant reads or edits |
| S-03 | Security | Expired/missing token | Unauthorized access blocked |
| L-01 | Lifecycle | Leaver sets `active=false` | Target account locked per contract |
| L-02 | Lifecycle | Leaver retains session/token | Detected and handled per non-SCIM policy |
| L-03 | Lifecycle | Mover removes old access | Zero residual entitlements in app |
| O-01 | Reliability | `429` and `Retry-After` | Backoff without flooding or dropping events |
| O-02 | Reliability | One connector fails | Reports `PARTIAL` and retries failed target |
| A-01 | Audit | Link HR event to target state | Evidence logged without leaking secrets |

**Mark `PASS`, `FAIL`, `SKIPPED_UNSUPPORTED`, or `BLOCKED_ENVIRONMENT` clearly.** Never turn `SKIPPED` into `PASS` simply because a provider lacks a feature; if that feature is a **mandatory product requirement**, missing capability is a design gap requiring resolution.

## 22. Reading Results, Troubleshooting, and Reconciliation

When tests fail, do not immediately blame “SCIM is broken.” Separate the layers:

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| `401` on POST | Wrong/expired token or missing auth | Check token issuance, issuer/audience if applicable, clock skew, and endpoint |
| `403` editing Group | Connector lacks group edit rights | Check least privilege and policy; never blindly grant admin |
| `400` with SCIM error | Invalid payload schema/path/filter | Cross-check `schemas`, `scimType`, versions, and vendor contract |
| `409` creating User | Duplicate username or uniqueness | Re-correlate; never invent a different ID |
| `412` on PATCH | Stale resource version | GET fresh ETag, recompute diff, retry safely |
| `429` under load test | Rate limit | Reduce concurrency; honor retry policy |
| Group PATCH succeeds yet entitlements unchanged | Group→role mapping differs or sync lags | Read back Group, IdP/app, direct grants, and runtime |
| `active=false` yet still signs in | Provider doesn't bind active to login or old session | Check app behavior and dedicated revocation paths |
| Filter misses newly created User | Eventual consistency or matching rule | Wait per SLA, GET by ID, check schemas and replicas |
| User duplicated on retries | Missing durable idempotency/correlation | Add ledger, readback, uniqueness, and timeout handling |
| Leaver re-enabled after sync | Stale event, wrong control source, or mapping loop | Check source version, desired state, and orchestration order |
| Unknown member in Group | Out-of-band grant or contaminated test fixture | Verify grant source, owner, and cleanup |

### Reconciling Desired vs. Observed

A JML test result needs at least three evidence layers:

1. **Decision evidence:** event source, version, effective date, IGA policy/approval.
2. **SCIM execution evidence:** request ID, target ID, operation, response, retries, and workflow state.
3. **Runtime observed evidence:** actual account/group at provider, app entitlements, current access capability, and sessions/tokens when relevant.

For instance, Mover removed the person from `sales-exporters` via SCIM, yet the app still lets them export data via a direct grant. **The SCIM group test may PASS**, while **the JML E2E test must FAIL** or `PARTIAL`. Separating both conclusions pinpoints the bug without hiding residual access risk.

### Metrics to Track

- **Conformance pass** rate by feature/provider.
- **JML E2E verified** rate across Joiner, Mover, Leaver.
- **Provisioning/deprovisioning latency** from effective time to accurate observed state.
- Count of **orphaned/duplicate accounts** and out-of-catalog group memberships.
- **Retry/partial backlogs**, auth errors, schema errors, and rate limits per connector.
- Time to remediate **Leaver still active** or residual privileged access.
- Rate of Users/Groups **not properly linked to an identity owner**.
- Rate of tests **skipped for missing capability** relative to required integration specs.

## 23. End-to-End Scenario: Testing Role Transfer and Departure

Suppose an enterprise runs HRIS → IAM/IGA → SCIM client → reporting SaaS. Test user `it.scim.501@example.test` links to `identityId=test-identity-501`.

**Phase A — Preflight.** Tests read `ServiceProviderConfig`, confirming actual provider support for Users, Groups, PATCH, and filters. Tests prepare namespace, least-privilege sandbox tokens, Sales/Finance groups, and an ID-tracking manifest.

**Phase B — Joiner.** Event `version=101` signals the user starts at the scheduled timestamp. Client POSTs User, storing the real server-assigned ID; creates/assigns baseline groups and `sales-readers`. Tests check User/Group via GET, then call the app using an authorized test session: the user holds Sales read access only, with zero Finance or admin access.

**Phase C — Mover.** Event `version=102` transfers to Finance. IGA computes `toGrant=finance-readers`, `toRevoke=sales-readers`; SoD requires removing old conflicting rights first if applicable. Client runs PATCH, reads back Groups; tests verify the app API blocks unauthorized Sales data access. Simulating a timeout after the grant step must trigger readback without adding duplicate members.

**Phase D — Leaver.** Event `version=103` requires blocking access. Client sets `active=false`, executes required revocations, verifies the provider applied them, and confirms the app rejects new logins. Tests also check old sessions/tokens within controllable scope rather than trusting the SCIM flag alone.

**Phase E — Stale Events and Recovery.** After Leaver, tests replay `version=102`. The connector must not reopen the User or Finance group because the current source is Leaver. When simulating an approved Rehire with a new generation, the system must correlate identity and grant **only current permissions**, never restoring historical grants.

**Phase F — Closure.** Tests reconcile the manifest, clean up verified-owned fixtures, and save redacted results. If a Group cannot be cleaned or app permissions persist, report `PARTIAL` with owner and deadline—**never declare full E2E PASS**.

This scenario shows that **passing SCIM tests is necessary yet insufficient for IAM security**. The ultimate goal is application access state matching authoritative sources and JML policy.

## 24. Common Test Design Pitfalls

**Mistake 1 — Asserting only HTTP 2xx.** Fails to verify resource IDs, data, groups, and runtime permissions; easily masks wrong states.

**Mistake 2 — Assuming all SCIM servers support PATCH/Bulk/filter/sort identically.** Read capabilities and define required vs. skippable test sets.

**Mistake 3 — Comparing Users/Groups by literal JSON text.** Attribute and member order is not always significant; compare schemas, stable keys, and value sets.

**Mistake 4 — Using email as the sole correlation key.** Email changes or rehires can bind the wrong person's permissions.

**Mistake 5 — Immediately re-calling POST after a timeout.** The provider may already have created the resource; read back before retrying to prevent duplicate accounts.

**Mistake 6 — Removing a Group and claiming full revocation.** Direct grants, nested groups, or app tokens/sessions can still create residual access.

**Mistake 7 — Measuring `active=false` by inspecting a User column without testing login.** The flag might not block sessions or local accounts; run E2E access checks when feasible.

**Mistake 8 — Ignoring event ordering.** An old Mover can reopen an account after Leaver; clients must track versions/generations.

**Mistake 9 — Using overly broad admin tokens in CI.** Tests risk altering production or other tenants; isolate sandboxes and least privilege.

**Mistake 10 — Forgetting cleanup.** Fixtures turn into orphan users, paid licenses, or real permission groups; maintain manifests and verified cleanup.

**Mistake 11 — Hiding `SKIPPED` tests as `PASS`.** Missing capabilities can represent design risks if the product requires those features.

**Mistake 12 — Failing to protect logs.** Payloads holding PII, connector tokens, or sensitive headers can leak through test reporting systems.

## 25. Pre-Production SCIM Testing Checklist

1. **Scope:** Have Users/Groups, source systems, providers, tenants, mandatory features, and implementation limits been defined?
2. **Discovery:** Have `ServiceProviderConfig`, `Schemas`, and `ResourceTypes` been read and real capabilities recorded?
3. **Contract:** Have requests/responses, `schemas`, statuses, errors, ID/metadata, mutability, and uniqueness been verified?
4. **User CRUD:** Have fixture create/read/update/disable/delete verified provider IDs, correlation, and states?
5. **Groups:** Have create/add/remove member, direct permissions, and nested groups (if supported) been tested?
6. **Filter/List:** Have escaping, invalidFilter, pagination, sorting, and attribute selection been tested per capability?
7. **ETag:** If supported, have stale/valid `If-Match` tests run to prevent lost updates?
8. **Atomic PATCH:** Does one failing operation fail the whole request with zero partial state?
9. **JML:** Does Joiner match person/timing, Mover prevent privilege accumulation, and Leaver block accounts and residual access?
10. **Rehire:** Are stale events blocked from overriding new lifecycle decisions, and historical grants kept un-restored?
11. **Idempotency:** Are POST timeouts, duplicate events, PATCH retries, and concurrent updates handled safely?
12. **Security:** Are token scopes, TLS, tenant isolation, connector permissions, and privileged groups restricted?
13. **Data:** Are synthetic fixtures, log redaction, retention, and non-exposure of secrets/PII verified?
14. **SSO:** Is provisioning separated from IdP/OIDC/SAML; are sessions/tokens checked separately on Leaver?
15. **Workloads:** Do service identities have owners, scopes, credentials, and deprovisioning matched to the real provider?
16. **Reliability:** Are `400/401/403/409/412/429/5xx`, timeouts, backoff, retries, and partials classified and handled?
17. **Reconciliation:** Is there evidence comparing IAM decisions, observed SCIM state, and effective app access?
18. **Cleanup:** Are only test-run fixtures deleted; are uncleaned accounts/groups/licenses tracked with owners?
19. **Reporting:** Are outcomes categorized as `PASS/FAIL/SKIPPED_UNSUPPORTED/BLOCKED_ENVIRONMENT`, stating scope and gaps clearly?
20. **Audit:** Can you trace HR/contract events, policy versions, and SCIM requests to User/Group and runtime access without leaking secrets?

**Proper SCIM testing tests both the protocol and identity lifecycle outcomes.** SCIM v2 provides mechanisms to create, search, update, and delete Users/Groups; yet organizations must still establish sources of truth, govern permissions via IGA/RBAC/ABAC, protect IdP/SSO, handle credentials and sessions, audit, and reconcile. When test suites cover schemas, CRUD/PATCH, correlation, security, retries, JML, and observed state, organizations can trust that provisioning does more than “call APIs cleanly”—it **grants the right permissions and revokes the right permissions at the right time**.

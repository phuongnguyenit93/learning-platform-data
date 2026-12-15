# SCIM Error: Diagnosing Provisioning Failures and Ensuring Accurate Access Updates

A new employee successfully signs into the Identity Provider (**IdP**) yet lacks an account in a SaaS application. An employee who transferred departments still retains old permission groups even though IAM dispatched an update command. Even worse, a departed employee can still use an application account because the **SCIM** deactivation task failed. All three incidents may be logged as a **SCIM error**, yet their root causes, risk levels, and fixes differ.

**SCIM (System for Cross-domain Identity Management)** is a set of standards helping systems exchange identity provisioning data—primarily **User** and **Group** resources—over HTTP/JSON. When errors arise, reading the HTTP code alone is not enough: the IAM team needs to know **which JML event triggered the change, which record/account is affected, how far the provider applied it, and whether residual access remains**.

This lesson belongs to the **SCIM provisioning** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, studying identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verification, account creation, entitlement assignment, review, and revocation on role changes. It links **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and residual access control.

After this lesson, learners can:

- Distinguish **SCIM protocol errors**, **schema/mapping errors**, **connector auth errors**, **JML business errors**, and **target application permission states**.
- Read SCIM error responses under **RFC 7643/7644**, understanding HTTP codes, `scimType`, `detail`, and provider implementation limits.
- Diagnose errors in User creation, identifier collisions, attribute PATCHes, manager links, Group memberships, and Leaver deactivation.
- Design retries, idempotency, version-based sync, reconciliation, and partial-failure handling without accidentally reopening old permissions.
- Build safe runbooks, audit evidence, and operational monitoring metrics for provisioning incidents.

## 1. Where Does SCIM Provisioning Sit in IAM?

SCIM is typically used when **an identity orchestration system wants to create, update, look up, or disable accounts in another system**.

- **SCIM client**: component sending provisioning requests, usually part of an IdP, IGA, or connector.
- **SCIM service provider**: target application receiving and managing SCIM resources.
- **User resource**: represents an account/user within the provider's scope.
- **Group resource**: member set/group supported by the provider.
- **Schemas and capabilities**: describe attributes, query behavior, PATCH, filtering, and supported integration features.

~~~mermaid
flowchart LR
    HR["HRIS / contracts<br/>Joiner, Mover, Leaver"] --> IGA["IAM / IGA<br/>Identity mapping + policy"]
    IGA --> CLIENT["SCIM client / connector"]
    CLIENT -->|"HTTP + JSON"| PROVIDER["SCIM service provider<br/>Users / Groups"]
    IGA --> IDP["IdP<br/>Authentication + SSO"]
    IDP -->|"OIDC / SAML"| APP["Application"]
    PROVIDER --> APP
    CLIENT --> AUD["Audit / retry / reconciliation"]
    PROVIDER --> AUD
    APP -->|"Verify effective access"| AUD
    AUD --> IGA
~~~

This diagram is a conceptual model; some platforms embed the SCIM client inside the IdP, and some do not separate the service provider from the application. **SCIM is a provisioning mechanism, not an interactive authentication protocol like OIDC/SAML.**

### 1.1. Separating Layers of Success

| Layer | Observable Result | What Is Not Proven |
| --- | --- | --- |
| **HRIS/IAM** | Employee/Contractor record has new status and IAM computed expected entitlements. | The application received the change. |
| **SCIM connector** | A request was constructed or sent successfully. | The provider processed the right resource. |
| **SCIM API** | HTTP response shows provider accepted or rejected one operation. | Dependent steps like Group updates completed. |
| **Application account** | Readback shows User/Group holds expected values. | Old sessions or tokens have expired. |
| **API authorization** | Target resources enforce RBAC/ABAC; obsolete rights are denied. | No other access paths exist outside the checked scope. |

**A successful SCIM request is part of the evidence**, not the final conclusion that the entire identity lifecycle step is complete.

## 2. Standard SCIM Error Format

Under the **SCIM 2.0 (RFC 7644)** error model, a service provider can return an HTTP error status with JSON matching the schema:

~~~text
urn:ietf:params:scim:api:messages:2.0:Error
~~~

Example when creating a user collides on a unique identifier:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:Error"
  ],
  "scimType": "uniqueness",
  "detail": "A user with the requested unique attribute already exists.",
  "status": "409"
}
~~~

In this example:

| Field | Meaning |
| --- | --- |
| **`schemas`** | Indicates this is a SCIM Error message resource. |
| **`status`** | HTTP status code as a string inside the SCIM Error resource, e.g., `"409"`. |
| **`scimType`** | More granular SCIM error type if supplied by the provider; here a uniqueness violation. |
| **`detail`** | Human-readable explanation for troubleshooting; explanatory rather than a strict machine interface. |

**Not all providers return `scimType` or identical `detail` messages.** Some apps return custom JSON, API gateways return HTML/plain text, or network failures yield no HTTP response at all. Orchestrators must separate **actual HTTP code, response type, valid body, and missing response**.

Never match verbatim on `detail` text to decide whether to delete or create accounts. Messages can change across releases and must not contain PII or credentials.

## 3. Quick-Reference HTTP Status Codes for SCIM Errors

| HTTP Status | Typical Meaning | First Investigation Step |
| --- | --- | --- |
| **400 Bad Request** | Invalid JSON request, schema, attribute, filter, or PATCH. | Check Content-Type, payload structure, attribute paths, `scimType`. |
| **401 Unauthorized** | Connector unauthenticated or credential rejected. | Inspect bearer token/credential in secret store and API auth mechanism. |
| **403 Forbidden** | Connector authenticated yet lacks permission or blocked by policy. | Check scopes, roles, tenant, and permissions on target object. |
| **404 Not Found** | Endpoint or resource ID absent/invisible per provider. | Distinguish wrong base URL from deleted user/group or stale ID mapping. |
| **409 Conflict** | Conflict, typically existing unique attribute. | Search via trusted identity keys; avoid creating duplicates or overwriting wrong person. |
| **412 Precondition Failed** | Update condition such as `If-Match` no longer matches. | Re-read current version/ETag and recompute change. |
| **413 Content Too Large** | Payload exceeds provider/gateway limit. | Inspect attribute/member count and request limits. |
| **429 Too Many Requests** | Rate limited. | Honor `Retry-After` if present; back off with jitter and pace queues. |
| **500/502/503/504** | Server, proxy, or timeout error from provider. | Check system health and **read back target before retrying** since prior request may have succeeded. |

Not every code above is emitted by all SCIM implementations. A provider might return **400 or 409** for different conflict types, or **404** to deliberately hide resource existence. Consult the **provider's API contract and SCIM capabilities** for exact interpretation.

### 3.1. `scimType` Values to Recognize

| `scimType` | Conceptual Situation | Layer to Check |
| --- | --- | --- |
| **`invalidSyntax`** | Malformed request structure. | JSON, filter/operation syntax, and encoding. |
| **`invalidFilter`** | Invalid or unsupported SCIM filter expression. | Filter syntax, operators, searchable attributes. |
| **`invalidPath`** | Invalid PATCH/filter attribute path. | Schema, extension URI, attribute paths. |
| **`invalidValue`** | Attribute value violates rules. | Data type, enum values, complex structures. |
| **`mutability`** | Attempted edit of read-only or immutable field. | `readOnly`, `immutable`, `writeOnly` rules. |
| **`uniqueness`** | Unique attribute value already exists. | ID mapping, duplicate lookup, user correlation. |
| **`noTarget`** | Operation failed to match target attribute/object in PATCH context. | Filter path and current resource state. |
| **`tooMany`** | Query returns/targets too many values for supported context. | Filter, cardinality limits, and request bounds. |
| **`invalidVers`** | Resource version or version reference issue per SCIM definition. | ETag/meta.version and conditional update rules if used by provider. |
| **`sensitive`** | Request content or condition touches sensitive data per SCIM error type. | Attribute protection rules and provider semantics. |

This list aids error reading; **it does not guarantee one code maps strictly to one HTTP status**. For version errors, verify how the provider handles ETag conditional updates and the actual HTTP code received.

## 4. Crucial Separation: Request, Mapping, or Effective Permissions?

When an error occurs, pinpoint **which system owns the issue** instead of blaming SCIM immediately:

1. **Wrong/missing HRIS source:** missing Employee ID, wrong effective date, or unverified manager.
2. **Wrong IAM mapping:** matching users by mutable email, lacking a `subjectId → scimUserId` table.
3. **Malformed connector request:** invalid filter syntax, using `PUT` instead of `PATCH`, or missing headers.
4. **Connector lacks permissions:** expired credentials, scopes insufficient to edit groups or disable Users.
5. **Provider rejection:** schema validation, uniqueness, unsupported endpoint, or missing resource.
6. **Partial target application:** User created yet Group failed; User updated yet old sessions remain.
7. **App enforces different permissions:** local roles, RBAC/ABAC, token caches, or manual overrides diverge from SCIM.

An ideal investigation output is a verifiable statement, e.g.: **“HRIS emitted an effective Leaver; IAM sent PATCH active=false to the exact User ID; provider returned 429, deactivation unverified; ticket has an owner and temporary access restriction.”**

## 5. User Creation Errors: Collisions, Wrong Identifiers, and Missing Attributes

### 5.1. `409 uniqueness` Does Not Mean Delete the Existing User

Example new Joiner:

~~~http
POST /scim/v2/Users
Content-Type: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "userName": "an.nguyen@example.test",
  "active": true,
  "name": {
    "givenName": "An",
    "familyName": "Nguyen"
  }
}
~~~

The payload above is illustrative **without real credentials**. If the provider returns 409, likely reasons include:

- The user was already created by an earlier event or manual admin action.
- `userName`/email collides under the provider's uniqueness policy.
- Connector reused an identifier reassigned from another person.
- A prior create request succeeded while its response was lost, and this is a retry.
- Data exists in another tenant/region, or a soft-deleted account still enforces uniqueness.

**Safe remediation**:

1. Search potential duplicate resources via permitted attributes; inspect `externalId`, `id`, source attributes, and correlation tables.
2. Cross-check **Person/Engagement ID** with the authoritative source; never auto-merge on email alone.
3. If it truly is **the same pre-created account**, link to the existing `scimUserId`, then run UPDATE to reach desired state.
4. If it belongs to **someone else**, halt the task and resolve the username collision/reassignment through an approval workflow.
5. Record evidence for the linking decision; never delete an account merely to make the next POST succeed.

### 5.2. Distinguishing `id`, `externalId`, and `userName`

| Attribute | Role |
| --- | --- |
| **`id`** | Resource ID assigned by the SCIM service provider; used in resource paths like `/Users/{id}`. |
| **`externalId`** | Value managed by the SCIM client to aid cross-domain data correlation. |
| **`userName`** | Name used to identify the user in the provider per schema; carries uniqueness constraints within provider scope. |
| Internal **`subjectId`** | Canonical IAM ID, not a mandatory SCIM attribute. |

Under RFC 7643, `id` is a service-provider-assigned resource attribute; `externalId` supports client correlation. **Never assume `externalId` is used by the provider as primary key or search key** without verifying the integration contract.

### 5.3. Schema Errors and Missing Fields

A request can be rejected due to missing or invalid `userName`, wrong data types, required extension fields, or app-specific rules. Check:

- `/Schemas` to view attributes and extensions advertised by the provider, if supported/accessible.
- `/ResourceTypes` to understand schemas bound to User/Group resources.
- `/ServiceProviderConfig` to learn PATCH, filtering, bulk, and ETag support as advertised.
- Vendor-specific contract: extra required fields, username limits, and update behaviors.

Discovery endpoints are **standard capabilities**, yet real providers may restrict or partially omit them. Never jump to conclusions solely because an endpoint cannot be queried.

## 6. PATCH/PUT Errors: Paths, Types, and Uneditable Attributes

### 6.1. PATCH for Selective Updates

SCIM PATCH under RFC 7644 uses the schema:

~~~text
urn:ietf:params:scim:api:messages:2.0:PatchOp
~~~

Example disabling a User account in a Leaver workflow:

~~~http
PATCH /scim/v2/Users/scim-user-8802
Content-Type: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "Replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

This is an illustrative request, **execute only in authorized systems**. `active` is the SCIM User attribute describing account status; **the provider decides exactly how it affects logins, sessions, and data**.

Common errors:

| Error | Scenario | Investigation |
| --- | --- | --- |
| **`invalidPath`** | `path` has wrong attribute name or extension URI. | Inspect schema and SCIM PATCH path rules. |
| **`invalidValue`** | Sending string `"false"` for boolean attribute or invalid value. | Check JSON types and provider validation. |
| **`mutability`** | Trying to PATCH `id`, `meta`, or read-only attribute. | Inspect `mutability`; stop writing uneditable fields. |
| **`noTarget`** | Filtered PATCH path expects matching target yet none exists. | Re-read resource and recompute update operation. |
| **404** | User ID no longer at target or wrong URL. | Check mapping and tenant before recreating. |
| **412** | Data changed between read and write. | Read ETag/version and recompute delta. |

**Never fix `invalidPath` by resending the exact same request repeatedly.** Deterministic errors from malformed requests require fixing schemas/mappings, not blind retries.

### 6.2. PUT Is Not PATCH

`PUT` **replaces the resource representation** per SCIM/provider rules, potentially affecting attributes omitted by the client or disallowed for edits. `PATCH` expresses selective changes. When a user moves and only needs department/group updates, understand the intended operation and provider behavior to avoid accidentally wiping fields you did not intend to touch.

Pay special attention to **read-only, immutable, defaulted, multi-valued attributes**, and extensions. Never send a full-User `PUT` from a stale snapshot as a “quick fix” for a PATCH error.

## 7. SCIM Group Errors: Duplicate Members, Wrong User IDs, and Authorization Failures

Adding or removing Group members typically impacts application **RBAC** directly. `members.value` in a SCIM Group usually references **the member resource ID inside that service provider**, not automatically `employeeNumber`, email, or IAM's internal ID.

### 7.1. Illustrative Membership Change

~~~http
PATCH /scim/v2/Groups/scim-group-finance-readers
Content-Type: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "Add",
      "path": "members",
      "value": [
        {
          "value": "scim-user-8802"
        }
      ]
    }
  ]
}
~~~

The example illustrates syntax only; providers may enforce custom constraints on members, Group types, and connector permissions.

### 7.2. Common Issues

| Situation | Risk | Mitigation |
| --- | --- | --- |
| User does not exist yet connector adds to Group. | Broken reference, membership error. | Ensure **User provisioned & verified** before membership. |
| Connector passes email instead of SCIM User `id`. | Membership rejected or attached to wrong person. | Map `subjectId → scimUserId` per provider. |
| Two workers edit Group concurrently. | One update overwrites the other. | Coordinate, use ETag if supported, read back and diff. |
| Group managed manually inside app. | SCIM lacks write permission or provider rejects. | Clarify Group ownership and permitted sync mechanism. |
| Membership computed from nested/dynamic groups. | User holds access outside direct SCIM membership. | Check **effective entitlements** in the application. |
| Only adding new groups, not removing old ones on Mover. | Privilege creep, risking unauthorized data access. | Compare **expected vs actual membership** and handle revocations too. |

A `PATCH Group` returning success **does not guarantee all permissions in the app change immediately** if the app uses caches, local roles, or old session tokens.

## 8. Manager and the Enterprise User Extension

Some SCIM providers support the **Enterprise User extension**:

~~~text
urn:ietf:params:scim:schemas:extension:enterprise:2.0:User
~~~

Example manager attribute inside a User representation:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "id": "scim-user-8802",
  "userName": "an.nguyen@example.test",
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "department": "FINANCE",
    "manager": {
      "value": "scim-user-2088",
      "displayName": "Binh Tran"
    }
  }
}
~~~

**`manager.value` references the manager's SCIM ID in the target provider**, not automatically an HRIS ID or internal subject ID. If the manager has not been provisioned into the SaaS app yet or the provider lacks extension support, the request can fail even when the HRIS record is valid.

Solutions:

1. Verify the manager is valid at the **effective time**.
2. Resolve the exact manager ID inside the SCIM provider; never key on displayName/email.
3. Check supported schemas/extensions and User provisioning order when dependencies exist.
4. If updating fails, open an owned exception and inspect approval workflows depending on manager.
5. Verify approval chains / subordinate data access after the update, not just the manager field.

## 9. SCIM Client Authentication and Connection Errors

SCIM clients normally use an API authentication mechanism (e.g., OAuth bearer token or provider-managed credential). This is **not an end-user interactive SSO session**.

### 9.1. 401 and 403 Are Not the Same

- **401**: request not authenticated in a manner accepted by the provider; check expired tokens, connector config, audience/issuer if OAuth token, headers, and clock skew.
- **403**: request may be authenticated yet lacks permission for the operation, e.g., connector can read Users but not edit Groups or disable accounts.
- **Timeout/TLS/DNS**: may yield no HTTP status; investigate connectivity, hostname, certificates, proxies, outbound policies, and provider status.

Never fix errors by granting tenant-wide admin rights to the connector by default, disabling TLS validation, or printing bearer tokens into logs. Use **least privilege**, secret managers, rotation, and permissions scoped strictly to provisioned resources.

### 9.2. Tenant and URL

A SCIM credential may be valid yet point to the **wrong tenant** or wrong base URL. This is especially dangerous: a request updating the wrong tenant can affect unrelated users.

Each connector config should bind:

| Field | Meaning |
| --- | --- |
| **connectorId / tenantId** | Distinguishes each application and data domain. |
| **baseUrl** | Approved SCIM endpoint using HTTPS and trusted hostname. |
| **authCredentialRef** | Credential reference in secret vault; never store raw tokens in public config. |
| **allowedOperations** | Permitted Create/Update/Disable/Group management scope. |
| **schemaMappingVersion** | Active attribute mapping version. |
| **owner, changeRef** | Accountable owner and config-change evidence. |
| **lastSuccessfulSync, lastVerifiedAt** | Last successful/reconciled timestamps, not just last send time. |

## 10. Filtering, Paging, and Discovery Errors

SCIM uses a dedicated filter syntax. A bad filter can return `400` with `invalidFilter` or another provider-specific code.

Logical lookup request:

~~~text
GET /scim/v2/Users?filter=userName%20eq%20%22an.nguyen%40example.test%22
~~~

This illustrates a **URL-encoded filter**, not building queries by concatenating raw input. Use proper encoding libraries and filter builders to prevent filter injection and avoid quote/whitespace mistakes.

### 10.1. What Does a Filter Returning 0 Results Mean?

Not necessarily that the User does not exist:

- Filter targeted a field the provider cannot search on.
- Field was normalized differently, e.g., case differences or changed email.
- Search was restricted by tenant, scope, or account state.
- Connector queried stale replica/cached data.
- Provider supports filtering, yet the link attribute lives in a non-filterable extension.

Before deciding `POST /Users`, check **source ID, `externalId`, correlation store**, and provider-permitted searches. Creating a new account off a single empty filter can duplicate people.

### 10.2. Pagination

For APIs supporting SCIM pagination, **ListResponse** carries `totalResults`, `Resources`, `startIndex`, and `itemsPerPage` in the right context; `startIndex` is 1-based per standard.

If a single GET fetches only the first page and the connector treats it as the full list, it can **miss users or groups** during reconciliation. Paginate per provider limits and never assume a user was deleted simply because they didn't appear on one specific page.

## 11. Concurrency, ETag, and Out-of-Order JML Events

SCIM provides version controls like `meta.version` and HTTP ETags when supported by the provider. This helps prevent **lost updates**: one worker overwriting data just updated by another.

Example:

~~~text
10:00  Client A reads User version = v10
10:01  Client B updates department; version = v11
10:02  Client A sends change based on v10
10:02  Provider rejects If-Match condition (if supported)
10:03  Client A reads v11, recomputes delta, sends accurate update
~~~

Upon receiving **412 Precondition Failed**, do not drop `If-Match` to force an overwrite. Re-read state, inspect change source, compute delta, and verify the task remains valid.

### 11.1. Preventing Stale Events from Restoring Leaver Accounts

Suppose a `MOVER` event arrives late after `LEAVER` took effect. Without order checks, the connector could send `active=true` or old role updates, reopening the target account.

Sound strategy:

1. Record **source event ID, record version, effectiveAt**, and relationship type.
2. Separate **received source record** from **currently effective expected state**.
3. Deduplicate by event ID alongside business keys.
4. Before sending access-impacting operations, re-read the latest authoritative state.
5. Never let stale retries overwrite newer Leaver/revocation outcomes.
6. On conflict, route to a verification queue or recompute state from source.

**Relying solely on event-arrival timestamps is insufficient**; events can be delayed in queues or effective dates can be revised.

## 12. Safe Retries, Idempotency, and Error Classification

A well-run SCIM connector **does not retry all errors identically**.

| Error Group | Auto-Retry? | Handling |
| --- | --- | --- |
| **400 bad schema/filter/PATCH** | Usually **no** until request is fixed. | Quarantine payload and mapping; open owned case. |
| **401 expired credential** | Only after credential is validly refreshed/rotated. | Never print secrets; check scopes and config. |
| **403 policy lacks rights** | No blind retry. | Ask owner to verify connector scope/roles. |
| **404 stale User ID** | Do not auto-recreate unverified. | Resolve ID; check authoritative event. |
| **409 uniqueness** | Do not loop POST infinitely. | Locate and link exact record or resolve conflict. |
| **412 version mismatch** | May retry **after re-reading and recomputing delta**. | Use new version; prevent lost update. |
| **429 rate limit** | Yes, if task remains valid. | Honor Retry-After; backoff + jitter. |
| **5xx/timeout** | Conditionally. | Re-read target because operation may have succeeded before timeout. |

### 12.1. Idempotency of Provisioning Operations

**Idempotent** means re-running the same intent neither skews final state nor creates unwanted extra accounts/groups. HTTP defines semantics for some methods, yet a full SCIM workflow **is not naturally idempotent** when creating Users, editing groups, or calling out-of-band integrations.

For example, `POST /Users` succeeded yet the client timed out. Retrying `POST` immediately may yield 409 or create a duplicate depending on provider. Run **lookup/correlation** before resending—never assume timeout guarantees failure.

For Groups, compute **expected membership** and compare against actual membership, rather than blindly appending the same member per event.

### 12.2. Backoff and Prioritization

Processing queues should:

- Use bounded retries, exponential backoff, and appropriate jitter.
- Honor **`Retry-After`** headers if supplied by provider and permitted by policy.
- Bound concurrency per tenant/provider to avoid overload.
- Prevent stale Mover requests from overtaking urgent Leaver revocations.
- Alert when errors exceed SLAs, lack owners, or fail repeatedly without progress.
- Maintain a **dead-letter queue** or exception governance with replay capability against current source state.

If a Leaver access cutoff SLA is threatened by 429/5xx, apply alternate controls per policy (IdP block, app/API policy, cut credentials) and **never mark Leaver complete** while SCIM remains unverified.

## 13. SCIM Errors in Joiner–Mover–Leaver

### 13.1. Joiner: Create Account Without Wrong Permissions

**Scenario:** An starts 01/12; HRIS verified identity, and IAM needs a SaaS user before work hours. The provider returns 409 because a local user with a similar email already exists.

Actions needed:

1. Preserve **Person ID and Engagement ID** from the authoritative source.
2. Verify whether the existing account belongs to **the exact An**; avoid email as sole key.
3. If same person, link account and update proper status/roles; if different person, open an identity collision case.
4. Never default to setting `active=true` before Start date or granting admin to “fix the error.”
5. Reconcile user, groups, and login readiness at effective time.

A Joiner SCIM error may delay day-one readiness, yet **fixing it by merging the wrong account can expose someone else's data**.

### 13.2. Mover: Grant New Permissions and Revoke Old Ones

**Scenario:** Binh transfers from Sales to Finance. IAM updates `department` successfully, yet PATCH Group gets 403. If the connector simply logs “user updated,” Binh may keep Sales access and lack Finance access.

Right flow:

1. Compute **expected entitlements** per role/ABAC and Mover effective date.
2. Compare Group members, app permissions, and any direct assignments.
3. Investigate 403 at Group API: is the connector permitted to manage membership?
4. Once permissions are fixed, apply both **add Finance** and **remove Sales** per policy.
5. Re-read Group and effective permissions; check whether tokens/sessions still hold old claims.
6. Close task only when in-scope drift is resolved or under an approved exception.

Errors confined to group membership can still cause **privilege creep**; never dismiss them as minor UI glitches.

### 13.3. Leaver: A SCIM Error Can Be a Security Incident

**Scenario:** Lan leaves at 17:00, and IdP locks new logins. The SCIM connector sends `active=false` to SaaS and receives 503.

Priority steps:

1. Verify `subjectId`, SaaS account, and Leaver timestamp from HRIS.
2. Explicitly mark SCIM action unverified; never mark deprovision successful.
3. Check whether SaaS has **local passwords, sessions, API keys, PATs, or refresh tokens**.
4. Use authorized backup administrative controls if emergency access blocking is needed.
5. Execute controlled retries or manual remediation while blocking stale events from reopening the account.
6. Re-read account and verify actual access paths; retain evidence and unverified scope.

**Disabling a SCIM User is one measure**, not automatic proof that issued sessions/tokens/API credentials stopped working. If the app cannot revoke issued bearers, document the residual access window and mitigations.

### 13.4. Rehire and Contractor-to-Employee Conversion

When someone returns, **Person** may match history yet the new **Engagement** must be verified. Never use `POST` or `PATCH active=true` based solely on email to restore all old permissions. Verify exact person mapping, issue new credentials per policy, and recompute RBAC/ABAC from the active relationship.

## 14. Distinguishing SCIM Errors from SSO/OIDC/SAML Errors

An employee may see “SSO failed” because **SCIM hasn't created the local user yet**, even though the IdP authenticated them cleanly. Conversely, SCIM may update the user cleanly while **SSO fails trust or token validation**.

| Observation | Error Layer to Prioritize |
| --- | --- |
| **IdP fails to authenticate user/MFA** | Authentication and IdP policy. |
| **Invalid OIDC issuer/audience/nonce/state** | Federation/OIDC client validation. |
| **Wrong SAML signature/ACS/audience** | Federation/SAML trust and SP validation. |
| **IdP succeeds yet SaaS lacks user** | SCIM/JIT provisioning and account mapping. |
| **SSO succeeds yet app returns 403** | RBAC/ABAC, Group membership, resource scope, or account state. |
| **SCIM 200/204 yet local session still accesses after Leaver** | Actual deprovisioning/session/token handling at app. |
| **Backend job receives `invalid_client`** | OAuth client credential or workload identity; not user SSO. |

**Never fix SCIM errors by disabling MFA or skipping SAML/OIDC validation.** Both layers serve distinct goals and must be governed independently.

## 15. Safe Order Runbook for Diagnosing SCIM Errors

### Step 1. Identify Subject and Risk Level

Record `eventId`, `subjectId`, `engagementId`, tenant, app, target user/group, JML event type, and **effectiveAt**. For Leavers or privileged access, prioritize containing residual access.

### Step 2. Inspect Request and Response

Collect **HTTP method, resource path, status, SCIM error schema, scimType, requestId, timestamp, content type**. Redact bearer tokens, sensitive HR data, and credentials. Separate genuine HTTP responses from network failures lacking responses.

### Step 3. Verify Authoritative Source State

Cross-check HRIS/IGA: must the account currently be ACTIVE or DISABLED? Which manager or department is effective? Which permissions must be granted or revoked? Never rely on stale snapshots for decisions.

### Step 4. Verify Tenant, Auth, and Capabilities

Verify base URL, credential reference, connector scopes, schemas, and PATCH/filter/ETag capabilities per provider contract. Never troubleshoot by grabbing admin tokens or disabling TLS.

### Step 5. Resolve Exact Resource ID

Check `subjectId → scimUserId` and `groupId` in the right tenant. On 404/409, query the provider via authorized lookups; avoid auto-creating/deleting users by email.

### Step 6. Classify Whether Error Is Retryable

- **Permanent/semantic**: bad request schema, invalid filter, missing rights, unverified uniqueness → fix mapping/permissions/identifiers.
- **Transient**: rate limit, 5xx, timeout, un-converged replica → conditional retry after reading state first.
- **Concurrency**: ETag/If-Match collision → read new version and recompute delta.
- **Unknown/partial**: lost response, partially applied command → reconcile per resource.

### Step 7. Check Outcome at Provider and Application

Read back User, Group, attributes, status, memberships, and **effective permissions** in the app. Check whether the app holds independent sessions/tokens or local privileges. Never mark VERIFIED just because the connector dispatched the command.

### Step 8. Close Error and Retain Evidence

Record root cause, remediation task, policy/version, per-target state, accountable owner, deadline, and remaining open risks. If a Leaver remains unverified, keep the case in exception status—never close silently.

~~~mermaid
flowchart TD
    A["SCIM error / JML drift alert"] --> B["Identify subject, tenant,<br/>event, and affected permissions"]
    B --> C["Classify HTTP / SCIM Error<br/>and source state"]
    C --> D{"Semantic<br/>or transient error?"}
    D -->|"Semantic"| E["Fix schema/mapping/permissions<br/>and verify identity"]
    D -->|"Transient"| F["Re-read provider<br/>bounded retry"]
    E --> G["Reconcile User/Group<br/>and effective permissions"]
    F --> G
    G --> H{"State accurate?"}
    H -->|"Not yet"| I["Exception with owner,<br/>deadline, and mitigations"]
    I --> G
    H -->|"Accurate"| J["Audit + verified<br/>close task"]
~~~

## 16. Designing a Fault-Tolerant Orchestrator

Conceptual processing flow:

~~~text
onTrustedLifecycleEvent(event):
    verifyTrustedSourceAndSchema(event)
    if alreadyProcessed(event.eventId):
        return

    subject = resolveSubjectAndEngagement(event)
    if subject is ambiguous:
        quarantineAndRequestIdentityVerification(event)
        return

    current = loadAuthoritativeEffectiveState(subject)
    if eventIsStaleOrSuperseded(event, current):
        recordIgnoredEvent(event)
        return

    expected = evaluateExpectedAccountsAndEntitlements(current)
    for target in registeredScimTargets(subject):
        enqueueReconciliation(subject, target, expected, event)

reconcileTarget(subject, target, expected, event):
    actual = safelyReadProviderState(target, subject)
    if actual is unknown:
        retryOrOpenException(target, event)
        return

    changes = calculateMinimalSafeDelta(expected, actual)
    result = applyAuthorizedChangesWithConcurrencyControl(changes)

    if result is uniquenessConflict:
        verifyExistingResourceIdentityBeforeLinking()
    else if result is versionConflict:
        reloadAndRecalculateDelta()
    else if result is transientOrUnknown:
        verifyActualStateBeforeRetry()
    else if result is schemaOrPermissionError:
        quarantineAndAlertOwner()

    final = safelyReadProviderState(target, subject)
    verifyAccountGroupsAndEffectivePermissions(expected, final)
    if not verified:
        openTrackedExceptionWithMitigations()
    recordAuditWithNoRawCredentials()
~~~

This pseudocode **is not a runnable implementation** and omits full async mechanics. Real systems must manage concurrency, retry budgets, secret lifecycles, event sources, effective timestamps, connector permissions, provider limits, and the fact that multi-step SCIM operations lack atomic transactions.

### 16.1. Per-Target Status Tracking

| Suggested Status | Meaning |
| --- | --- |
| **`DISCOVERED`** | Event/target requiring processing identified. |
| **`VALIDATED`** | Identity mapping, schema, and operation rights verified. |
| **`QUEUED`** | Waiting for effective time or queued for execution. |
| **`SENT`** | Request sent; final state unconfirmed. |
| **`ACKNOWLEDGED`** | Provider replied; actual permissions not yet certain. |
| **`RECONCILING`** | Reading back User/Group/entitlements to verify. |
| **`VERIFIED`** | In-scope states match with trustworthy evidence. |
| **`FAILED` / `UNKNOWN`** | Could not execute or outcome indeterminate. |
| **`EXCEPTION_TRACKED`** | Not yet accurate, but assigned owner, mitigation, and deadline. |

These statuses are a suggested operational model, not a state machine mandated by the SCIM RFC. For **Leaver**, separate `SCIM_VERIFIED` from `ACCESS_REVOKED_VERIFIED` whenever checking non-SCIM sessions/tokens is mandatory.

## 17. Security and Auditing During SCIM Errors

A SCIM connector often holds privileges to alter accounts and groups across numerous apps, making it a **privileged component**.

### 17.1. Never Leak Secrets While Debugging

Avoid putting into logs/tickets:

- Raw `Authorization: Bearer ...`, refresh tokens, client secrets, API keys, passwords.
- Full HR records unrelated to the incident.
- URLs containing tokens in query strings or unredacted request/response dumps.
- Service account credentials or SSH/certificate private keys.

Log **credential reference ID, connector ID, tenant, requestId, HTTP status, scimType, operation, resource ID, policy version, and outcome**. Logs require restricted read access, retention limits, integrity protection, and export controls.

### 17.2. Required Evidence

| Field | Helps Answer |
| --- | --- |
| **`traceId`, `eventId`** | Which IAM/JML event originated the SCIM task? |
| **`subjectId`, `engagementId`** | Who is impacted, in which employment period? |
| **`sourceSystem`, `sourceVersion`, `effectiveAt`** | Which data is authoritative and when does it take effect? |
| **`connectorId`, `targetTenant`, `resourceId`** | Which provider and target User/Group? |
| **`operation`, `httpStatus`, `scimType`** | Which operation failed and what error type? |
| **`mappingVersion`, `policyVersion`** | Which mapping/authorization rules applied? |
| **`attemptCount`, `nextRetryAt`** | How is the error being retried? |
| **`expectedState`, `verifiedState`** | Was the expected state verified? |
| **`owner`, `exceptionId`, `evidenceRef`** | Who is accountable and where is closure evidence? |

Example **redacted** log:

~~~json
{
  "eventType": "SCIM_PROVISIONING_ERROR",
  "traceId": "leaver-person-1042-20261130",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "sourceEventId": "hr-leaver-912",
  "connectorId": "finance-saas-scim",
  "targetTenant": "enterprise-primary",
  "resourceType": "User",
  "resourceId": "scim-user-8802",
  "operation": "PATCH_ACTIVE_FALSE",
  "httpStatus": 429,
  "scimType": null,
  "reconciliationState": "NOT_VERIFIED",
  "risk": "POSSIBLE_RESIDUAL_ACCESS",
  "exceptionId": "IGA-EX-741",
  "ownerTeam": "identity-operations",
  "occurredAt": "2026-11-30T10:01:00Z"
}
~~~

This is an **illustrative internal schema**, not a standard SCIM Error response. Distinguish orchestrator error records from responses sent by the service provider.

## 18. Comprehensive Scenario: SCIM Errors on Mover Day and Leaver Day

**Context:** An organization runs HRIS, IGA, IdP SSO, and a project management SaaS with SCIM User/Group.

### 18.1. Mover

On 01/12, An transfers from Sales to Finance.

| Event | Error / Result | Required Action |
| --- | --- | --- |
| HRIS confirms Mover at 08:00. | IAM holds new expected permissions. | Store effectiveAt, source version. |
| SCIM PATCH `department` succeeds. | User attribute updated. | Do not yet conclude memberships are right. |
| SCIM PATCH Group returns 403. | Connector not allowed to edit groups. | Verify Group scope/owner; process proper approval rather than grabbing full admin rights. |
| SaaS still grants An Sales data access. | Old permissions remain. | Reduce access per policy, fix membership, reconcile APIs and sessions. |
| After fixing scope, Group update succeeds. | SaaS reports new state. | Re-read membership and actual access; confirm Sales access is gone. |

### 18.2. Leaver

On 15/12, An leaves at 17:00.

| Event | Error / Result | Required Action |
| --- | --- | --- |
| HRIS emits Leaver. | IGA orchestrates revocation. | Check exact subject/engagement and timestamp. |
| IdP locks new sign-ins. | SSO issues no new sessions. | Still handle app-local sessions and tokens. |
| SCIM PATCH `active=false` times out. | Unclear if provider applied it. | Re-read User by current ID before retrying. |
| Provider returns `active=false` on check. | SCIM account state accurate. | Verify local account/session/API access per policy. |
| A PAT still works at a non-SCIM API. | Residual access. | Revoke PAT at issuer; audit usage and improve inventory. |

**Lesson:** SCIM errors must be judged **by access impact**, not just API error counts. An attribute update can succeed while old permissions persist; conversely, a timeout may occur after the provider already applied the change.

## 19. Operational Metrics and Drift Detection

| Metric | Suggested Measurement | Risk Exposed |
| --- | --- | --- |
| **Verified SCIM operation rate** | User/Group ops with matching target state ÷ total ops required. | Requests dispatched without confirmed execution. |
| **SCIM errors by HTTP and `scimType`** | Grouped across 400/401/403/404/409/412/429/5xx. | Spots mapping, auth, rate-limit, or provider outages. |
| **Joiner provisioning latency** | EffectiveAt → accurate User/Group in SaaS. | Employees lacking timely access. |
| **Mover sync latency** | EffectiveAt → accurate attributes + new/old permissions. | Privilege creep or missing access. |
| **Leaver revocation latency** | EffectiveAt → account and entitlements verified disabled. | Residual access window. |
| **Duplicate accounts or ambiguous mappings** | Users not reliably matched to authoritative source. | Mis-linking or wrong-person grants. |
| **Post-reconciliation retry success rate** | Retries resolving state without duplicates/lost updates. | Idempotency quality. |
| **Overdue exceptions count** | Unverified tasks lacking owners or past SLA. | Accumulating security debt. |
| **Provider coverage** | Required SaaS with SCIM/API & verify mechanism ÷ total in-scope SaaS. | “Success” reports hiding unintegrated apps. |
| **Post-sync drift rate** | Expected vs actual entitlement mismatches caught in reconciliation. | Manual edits, caches, or missed syncs. |
| **Events with audit trail** | JML event → SCIM request → provider outcome → verification. | Unexplainable access decisions. |

Targets and thresholds should align with each provider, sensitivity, and SLA. High HTTP success rates **never replace** reconciled permission metrics.

## 20. Common Mistakes

1. **Retrying endlessly on 409 uniqueness** without verifying the exact existing user.
2. **Auto-creating a new account after an empty GET filter**, ignoring pagination, tenant, and correlation.
3. **Using email, DN, or HR employee number as SCIM `id`**, despite provider-assigned resource IDs.
4. **Sending PATCH with wrong schema/extension** assuming every vendor supports Enterprise User manager.
5. **Deleting all Group membership** to fix one user's error without considering other members' access.
6. **Disabling TLS verification or granting global admin** just to stop SCIM 401/403 errors.
7. **Dropping ETag/If-Match conditions** after 412, losing concurrent updates from other tasks.
8. **Receiving a timeout and retrying POST immediately**, creating duplicates or account conflicts.
9. **Marking Leaver complete from HTTP 200** without checking target account, session, API keys, and permissions.
10. **Adding new permissions only in Mover** while forgetting to revoke old roles/Groups.
11. **Allowing stale Joiner/Mover retries to run after Leaver**, potentially reopening revoked access.
12. **Logging bearer tokens, PII-heavy responses, or raw secrets** during debugging.
13. **Monitoring SCIM alone**, overlooking apps without SCIM or out-of-scope service/workload accounts.

## 21. SCIM Error Troubleshooting and Design Checklist

1. Have **SCIM client, service provider, tenant, resourceType, User/Group ID, and owner** been identified?
2. Does the request use the right **HTTP method, endpoint, Content-Type, schema, PATCH Operations, and data types**?
3. On error, were **HTTP status, SCIM Error schema, `scimType`, redacted `detail`, and requestId** recorded?
4. Are 401/403 errors distinguished from TLS failures, timeouts, or provider outages?
5. Are `id`, `externalId`, `userName`, and `subjectId` properly mapped rather than matched solely by email?
6. Before handling 404/409, was the **exact person/engagement queried and verified**?
7. Does PATCH verify schema, mutability, extensions, and `active` boolean; is PUT used with proper semantics?
8. Does Group membership use **provider SCIM User IDs**, handle User-before-Group ordering, and remove old groups?
9. Does Enterprise User manager resolve to the **target provider's manager ID** and verify related workflows?
10. Were `/ServiceProviderConfig`, `/ResourceTypes`, `/Schemas`, and actual vendor behavior checked as needed?
11. Are ETag/If-Match, 412, stale events, and concurrency handled via **re-read and delta recomputation**?
12. Do retries distinguish **semantic, transient, and unknown-timeout** errors, honor Retry-After, and prevent duplicates?
13. Does **Joiner** provision the right person/date, **Mover** add new and remove old permissions, and **Leaver** block active access paths?
14. Is **SCIM provisioning** separated from **IdP authentication, SSO federation, RBAC/ABAC, and API tokens/sessions**?
15. After provider success, are **User, Group, role, and effective permission states reconciled**?
16. Do unverified exceptions carry **owners, deadlines, mitigations, alerts, and audit trails**?
17. Are logs and tickets stripped of credentials/PII, traceable from HRIS event to app state, and free of raw secrets?

**Key Takeaway:** **A SCIM error is not merely an HTTP error; it is a signal that an identity or permission change may not have reached the target system accurately.** Safe handling requires understanding **HTTP codes and SCIM Errors**, verifying **exact users/groups and schemas**, separating fixable errors from retryable ones, protecting **Joiner–Mover–Leaver** event ordering, and reconciling **effective permissions**. Only when target applications accurately reflect accounts, attributes, groups, and access states—or every exception is explicitly tracked—can IAM conclude provisioning is controlled and residual access is reduced.

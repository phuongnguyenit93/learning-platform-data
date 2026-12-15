# Deactivate Operation in SCIM Provisioning and IAM Identity Lifecycle

## Learning Objectives

After this lesson, learners can:

1. Explain **deactivate** in SCIM provisioning and distinguish account deactivation from **IdP disabling**, permission revocation, resource deletion, token revocation, and session termination.
2. Understand accurately that **SCIM 2.0 does not define an HTTP method named `DEACTIVATE`**; systems normally represent this action by updating **`User.active=false`** via `PATCH` or `PUT` when supported by the service provider.
3. Construct valid SCIM requests using the right target `User.id`, distinguish `id`, `externalId`, `userName`, and verify results via **readback**.
4. Design workflows driven by authoritative sources and effective timestamps in **Joiner–Mover–Leaver (JML)**, preventing stale events from accidentally reactivating disabled accounts.
5. Handle connector errors, duplicate requests, concurrent updates, asynchronous APIs, uncertain responses, and SCIM server capability limits.
6. Coordinate with IdP, SSO, OAuth/OIDC, SAML, RBAC/ABAC, PAM, and application systems to reduce **residual access** after Leaver.
7. Log audits, classify exceptions, measure latency, and reconcile actual state without declaring completion immediately upon dispatching an API request.

## 1. What Is Deactivate in SCIM Provisioning?

**SCIM (System for Cross-domain Identity Management)** is a protocol for managing identities/resources across domains or platforms. A common architecture pairs a **provisioning client** in an IdP/IAM/IGA with a **SCIM service provider** in a SaaS app or target system.

During **deprovisioning**, IAM may want a person's account to **stop functioning in an application** while retaining records needed for auditing, digital asset handover, or retention. Many systems support this by updating **`User.active` to `false`**.

**Core point:** in SCIM 2.0, `deactivate` is a **business intent**, not a dedicated HTTP verb/method or a standardized SCIM operation named `Deactivate`. Updates can be performed via `PATCH` or `PUT` on the `User` resource, provided the endpoint and attribute are supported by the service provider.

Scenario example: HRIS confirms Binh's contract ends at 18:00. IAM identifies `identityId`, locates Binh's exact SCIM User account in the CRM app, requests `active=false`, reads back state, and proceeds to inspect CRM sessions, tokens, roles, and local logins. **SCIM update success alone does not guarantee all CRM access paths have stopped.**

### 1.1. Why Not Delete the User Immediately?

Deactivating an account can be appropriate when the organization needs to:

- Block departed employees or expired contractors from continuing access.
- Preserve trails of who owned documents, created requests, or approved transactions.
- Retain data and audit logs under retention/legal hold requirements.
- Transfer resource ownership to authorized people/groups.
- Reconcile remaining permissions before executing further cleanup steps.
- Support rehire lifecycles per policy, **without automatically restoring old permissions**.

A service provider may support deactivate, delete, or both, with distinct semantics. Never assume `active=false` means the account was deleted, data was hidden, or all sessions were revoked.

### 1.2. Easily Confused Operations

| Concept | Goal | Key Distinction |
|---|---|---|
| **Deactivate SCIM User** | Requests target User resource become inactive | Usually updates `active=false`; semantics vary by product |
| **Disable IdP account** | Blocks authentication through the IdP | Does not automatically lock local accounts in every SaaS |
| **Revoke app entitlement** | Removes groups, roles, or permissions | A User may remain active yet hold zero app rights |
| **Remove Group membership** | Removes User from SCIM/IdP group | Does not automatically revoke direct roles, tokens, or local sessions |
| **Delete SCIM User** | Deletes User resource via `DELETE` when supported | May affect data/ownership/retention |
| **Revoke token/session** | Cuts issued credentials/sessions | Requires dedicated mechanisms in IdP, app, or API issuer |
| **Suspend per policy** | Temporary lock for leave of absence or incident | May differ from Leaver in effective basis and reactivation rules |
| **Transfer ownership** | Transfers business data/resources | Must never transfer old passwords/secrets/tokens as-is |

**Deactivate is not synonymous with completing the entire Leaver process.** It is one critical operation on one account/resource in one target system.

## 2. The SCIM 2.0 Model Related to Deactivation

SCIM 2.0 is specified by two foundational documents:

- **RFC 7643 — SCIM Core Schema:** defines resources such as `User` and `Group`, along with their attributes.
- **RFC 7644 — SCIM Protocol:** defines how to use HTTP to query, create, update, and delete resources, plus filtering, pagination, and related protocol requirements.

A `User` resource may include attributes such as `id`, `userName`, `name`, `emails`, `externalId`, `active`, and metadata depending on service provider support.

### 2.1. Meaning of `active`

`active` is a Boolean attribute representing a User's administrative state. In practice, `active=false` commonly denotes a disabled account no longer permitted access. However, **SCIM does not require every product to translate this flag identically into login blocking, session limits, entitlement revocation, or data retention**.

Verify with the service provider:

1. Is the `active` attribute supported and writable?
2. When set to `false`, which authentication paths does the app block: SSO, local login, API tokens?
3. Does it take effect immediately or via an asynchronous job?
4. Does a disabled account retain Group memberships and roles?
5. Are data and ownership preserved?
6. Are APIs or logs available to read back status and verify actual access?
7. If `active=true` is set later, can old credentials/roles reactivate?

If a system does not support `active` or does not enforce the desired behavior, use approved alternative connectors/APIs/controls rather than pretending SCIM deactivate succeeded.

### 2.2. Identifying the Exact Target Resource

| Attribute | Role | Notes |
|---|---|---|
| Internal `identityId` | Cross-system IAM identifier | Not a mandatory SCIM attribute or server path ID |
| `personId`/`contractorId` | HR/contract source key | Do not blindly use as `User.id` |
| `User.id` | Resource ID assigned by the SCIM service provider | Used in `/Users/{id}` at that exact target |
| `externalId` | Provisioning client-supplied ID for correlation | Must know source, tenant, and client assignment rules |
| `userName` | Username/identifier of the User resource | Can change or lack uniqueness across tenants |
| `meta.version` | Resource version metadata if supported by target | Can pair with `ETag/If-Match` when supported |
| `targetTenantId` | Directory/application scope | Never omit in multi-tenant mappings |
| `accountPurpose` | Account purpose such as standard, admin | One identity can hold multiple accounts |

**Never use email to guess the target resource ID.** Emails change, get recycled, or collide across systems. A deactivate request aimed at the wrong `User.id` can lock someone else's account.

### 2.3. Example User Resource

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "id": "scim-user-8021",
  "externalId": "IDN-2401",
  "userName": "binh@example.org",
  "name": {
    "givenName": "Binh",
    "familyName": "Tran"
  },
  "active": true,
  "meta": {
    "resourceType": "User",
    "version": "W/\"v12\""
  }
}
```

The data above is **illustrative**, not a real object or mandatory vendor contract. `externalId` is trustworthy for correlation only if the provisioning client manages that mapping consistently. `meta.version` is a synthetic value, and not all servers support versioning.

## 3. How to Deactivate Using SCIM PATCH

**PATCH** fits when modifying select attributes of a resource without resending the entire User. SCIM PATCH uses the `application/scim+json` media type and the PatchOp message schema.

### 3.1. Request to Update `active=false`

```http
PATCH /scim/v2/Users/scim-user-8021 HTTP/1.1
Host: provision.example.org
Authorization: Bearer <redacted>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

Meaning:

- `PATCH /Users/{id}` targets the exact User resource.
- `schemas` declares the SCIM PatchOp message type, **not the User schema**.
- `Operations` contains a `replace` operation for the `active` attribute path.
- `false` must be a **JSON Boolean**, not the string `"false"`.
- The credential in `Authorization` must be protected and least-privileged; the example uses `<redacted>` to avoid putting secrets in docs.

There is no built-in SCIM 2.0 body like `{"operation":"DEACTIVATE"}` defined for this purpose. Vendor APIs may offer proprietary extensions, which must be distinguished from the common standard.

### 3.2. API Response and Readback

If PATCH is supported and processed successfully, the service provider may return the updated resource or a bodyless success status per protocol/implementation. **Never assume a 2xx response proves all access has been revoked.**

Readback example:

```http
GET /scim/v2/Users/scim-user-8021 HTTP/1.1
Host: provision.example.org
Authorization: Bearer <redacted>
Accept: application/scim+json
```

Illustrative result:

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "id": "scim-user-8021",
  "externalId": "IDN-2401",
  "userName": "binh@example.org",
  "active": false,
  "meta": {
    "resourceType": "User",
    "version": "W/\"v13\""
  }
}
```

**Reading back `active=false`** confirms resource state. To confirm **zero effective access**, still check app-local accounts/sessions/tokens or API permissions per application architecture.

### 3.3. Using `If-Match` for Concurrent Update Control

If the service provider supports entity tags (ETags), the connector can use conditional requests to reduce the risk of overwriting state from a stale snapshot:

```http
PATCH /scim/v2/Users/scim-user-8021 HTTP/1.1
Host: provision.example.org
Authorization: Bearer <redacted>
Content-Type: application/scim+json
If-Match: W/"v12"

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

`If-Match` works only when the server supports and properly enforces version checks. If the version mismatches, the app may reject the request with **HTTP 412 Precondition Failed**. Re-read the resource, check the latest lifecycle source, and decide retry per policy.

**Never drop `If-Match` to force a write** on a genuine conflict. Before retrying, distinguish a valid change from another system from an old event trying to overwrite newer state.

## 4. Can You Deactivate Using PUT?

The SCIM Protocol also supports **PUT** to update a resource. However, **PUT carries resource-replacement semantics** and requires care with omitted attributes, required schemas, read-only attributes, extensions, and service provider rules.

Illustrative structural example (do not send directly to production):

```http
PUT /scim/v2/Users/scim-user-8021 HTTP/1.1
Host: provision.example.org
Authorization: Bearer <redacted>
Content-Type: application/scim+json
If-Match: W/"v12"

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "id": "scim-user-8021",
  "userName": "binh@example.org",
  "active": false,
  "name": {
    "givenName": "Binh",
    "familyName": "Tran"
  }
}
```

**Warning:** the payload above only illustrates format. In real deployments, never blindly send an abbreviated resource via PUT without knowing how other attributes (email, phone, extensions, roles, enterprise schema) will be preserved, replaced, or deleted. Fetch the current resource, preserve fields that must stay intact, and adhere to target schema/mutability.

| Criterion | PATCH | PUT |
|---|---|---|
| Scope of change | Only specified paths/attributes | Replaces/updates resource per PUT semantics |
| For deactivate | Usually clear: replace `active` | Must keep all other required attributes accurately |
| Risk of overwriting unrelated fields | Lower when properly implemented | Higher if sending an incomplete resource |
| Support | Must verify SCIM service provider | Must verify SCIM service provider |
| Concurrency | Can combine with `If-Match` if supported | Can combine with `If-Match` if supported |
| Readback | Always critical | Always critical |

**Prefer PATCH to change a single attribute if properly supported by the service provider.** Do not switch from a failing PATCH to a blind PUT merely to get a 2xx response.

## 5. Deactivate, Delete, and Remove Membership Differ

### 5.1. `active=false` Is Not DELETE

```http
DELETE /scim/v2/Users/scim-user-8021 HTTP/1.1
Host: provision.example.org
Authorization: Bearer <redacted>
```

This is an example **DELETE User resource**, not a deactivation method. If the app handles DELETE via hard delete, soft delete, or custom product rules, the impact on data and history can be far greater.

A Leaver policy may specify:

1. Disable the account to cut off access on time.
2. Revoke sessions, credentials, and standalone permissions.
3. Transfer valid business data/resources.
4. Enforce retention/legal hold.
5. Delete/anonymize the resource after the retention window or approved event, if needed.

Never substitute DELETE for deactivate without approval from data owners, application owners, and retention policies.

### 5.2. Group Memberships May Persist After Deactivation

A `User.active=false` user may remain a member of Groups inside the app. That can be acceptable if the app retains memberships for auditing, **yet risk emerges if the account is re-enabled**.

Example:

```text
User: scim-user-8021
active: false

Retained group memberships:
  - finance-readers
  - expense-approvers
  - legacy-report-exporters
```

If a rehire workflow flips `active=true` without reviewing groups, sensitive roles can reactivate immediately. IAM must therefore enforce explicit policies for **removing groups/roles/entitlements on Leaver and recertifying before restoration**.

### 5.3. Distinguishing Direct and Inherited Access

An account can obtain permissions from:

- SCIM `Group.members`;
- groups synced from IdP/directory;
- roles directly assigned inside the application;
- ACLs on specific resources or projects;
- nested groups if supported by the app;
- personal API tokens or service credentials;
- separate local/admin accounts with different IDs.

Never treat `Group.members` as the exhaustive inventory of all access. **Deprovisioning must inspect effective access** at each relevant layer.

## 6. Deactivate in IdP, SSO, and SCIM Architecture

The IdP typically handles authentication; the SCIM client syncs account state to apps; the SP/RP or target app enforces authorization.

```mermaid
flowchart LR
    HR["HRIS / Contractor source<br/>Leaver event"]
    IAM["IAM / IGA<br/>policy + account correlation"]
    IDP["IdP / Directory<br/>disable account, revoke session"]
    SCIM["SCIM Client / Connector"]
    APP["SCIM Service Provider<br/>User.active=false"]
    API["App-local login / API<br/>sessions, tokens, roles"]
    AUD["Audit / Reconciliation"]
    HR --> IAM
    IAM --> IDP
    IAM --> SCIM
    SCIM --> APP
    APP --> API
    IDP --> API
    IAM --> AUD
    IDP --> AUD
    APP --> AUD
    API --> AUD
```

### 6.1. Disabling an IdP Account Does Not Auto-Deactivate Every App User

An organization may disable an IdP account while a SaaS app retains `User.active=true` because:

- The SCIM connector has not run or failed.
- Only SAML/OIDC SSO is configured without SCIM.
- The app allows standalone local login.
- The `identityId → User.id` mapping was wrong.
- A tenant was never integrated.
- The app does not use IdP status to terminate existing sessions.

Therefore, a Leaver workflow normally requires **disabling the IdP account and deactivating at the target app**, plus addressing paths outside both systems.

### 6.2. Deactivating a SCIM User Does Not Auto-Invalidate All Tokens/Sessions

An application may continue honoring:

- App session cookies created before `active` changed.
- Self-contained signature-verified access tokens until `exp`.
- Refresh tokens if the issuer has not revoked them.
- Personal access tokens independent of `User.active`.
- Separate local accounts or privileged accounts.
- Credentials or API keys stored in another service.

If an app checks `active` on every request, the effect is faster. If checked only at login, old sessions continue working. **Verify actual behavior in the target application**, never infer it from the SCIM response.

### 6.3. SSO Is Not SCIM

| Component | Responsibility | Does Not Guarantee by Itself |
|---|---|---|
| **IdP** | Authentication and credential/session management at IdP | SaaS accounts deactivated |
| **SAML/OIDC SSO** | Passes authentication result to SP/RP | Clearing app-local sessions, removing entitlements |
| **SCIM** | Creates/updates Users and Groups at target | Authentication, MFA recovery, token revocation |
| **RBAC/ABAC** | Enforces effective permissions by role/attribute/context | User provisioning/disabling succeeded |
| **PAM** | Governs privileged access/sessions | Regular accounts cover all admin accounts |
| **App-local API** | Manages app-specific tokens, roles, sessions, and data | Auto-syncing back to IAM without integration |

### 6.4. Risk-Based Revocation Instead of Waiting for Natural Timeouts

If policy requires rapid revocation, you cannot simply send `active=false` and wait for every token to expire. The application may need session revocation, token introspection, denylists, federated logout, or near-request lifecycle/authorization checks.

Not every app supports these mechanisms. For systems incapable of instant revocation, document **exceptions, residual window limits, monitoring, and compensating controls** approved by owners.

## 7. JML Events Triggering Deactivation

### 7.1. Joiner

During Joiner, IAM may pre-provision Users with `active=false` to stage data before the start date. At the start timestamp, the account is activated only if HR source, identity proofing, and approvals are valid.

**Never automatically flip pre-provisioned accounts to active merely because the User already exists.**

### 7.2. Mover

When a user changes roles, you do not always deactivate the entire account. Usually you recompute roles/groups/entitlements:

- Remove app permissions no longer justified.
- Possibly deactivate a **specialized account** no longer needed.
- Keep the baseline account for an active person.
- Avoid deleting shared data or credentials that break other workflows.
- Reconcile stale permissions in app-local roles and sessions.

For example, Lan moves from Sales to Finance: the CRM account may be deactivated if unneeded, while the HR Portal stays active. Decisions must happen at the **identity × target account × purpose** level, not “person changed department → active=false everywhere.”

### 7.3. Leaver

Leaver is the central deactivation event. HRIS or contractor management emits an event with an effective timestamp; IAM must:

1. Verify authoritative source, identity correlation, and version.
2. Identify all accounts to process, including app-local and privileged accounts.
3. Compute desired state per application.
4. Disable IdP and use SCIM/connectors to deactivate target Users.
5. Revoke Groups/roles, tokens/sessions/credentials per policy.
6. Read back from target systems and manage exceptions.
7. Handle data handover and retention via separate workflows.

**Never wait for physical device return** to deactivate accounts once the access cutoff time takes effect.

### 7.4. Contractors and Guests

A contractor's agreement may expire without a standard employee HRIS record. The authoritative source may be a contractor management system or sponsor. Workflows must verify real expiration and scope rather than keeping accounts active because an HR table lacks an entry.

Guests invited via B2B or identity federation may need separate revocation flows; never assume `active=false` on one User resource disables the account in the partner's IdP.

### 7.5. Rehire

When a person returns to the organization, verify:

- Is it the exact same identity per policy and evidence?
- Is the old account disabled or deleted?
- Do old sessions/tokens/credentials remain?
- Do retained roles and Groups fit the new position?
- Are identity proofing/MFA and effective date satisfied?

**Never blindly send `active=true` based on email or an old Joiner event without evaluating current policy.** Rehire is a fresh provisioning workflow, not a blind undo of deactivate.

## 8. Example Leaver Event and Desired State

Example HRIS source:

```json
{
  "sourceSystem": "HRIS",
  "eventId": "HR-LEAVER-9421",
  "eventType": "LEAVER",
  "personId": "HR-4102",
  "sourceVersion": 72,
  "effectiveAt": "2026-12-15T17:00:00+07:00",
  "employmentStatus": "TERMINATED"
}
```

This is an **illustrative business event**, not a standard SCIM schema. HR sends employment relationship data; IAM computes target accounts per policy.

Orchestration record:

```json
{
  "identityId": "IDN-2401",
  "sourcePersonId": "HR-4102",
  "targetSystem": "CRM_SAAS",
  "targetTenant": "corp-vn",
  "targetScimUserId": "scim-user-8021",
  "desiredActive": false,
  "effectiveAt": "2026-12-15T17:00:00+07:00",
  "sourceEventId": "HR-LEAVER-9421",
  "sourceVersion": 72,
  "policyVersion": "jml-scim-deactivate-v4",
  "executionState": "READY_TO_APPLY"
}
```

`targetScimUserId` must come from a verified mapping or trusted discovery/correlation. An internal state field like `READY_TO_APPLY` **is not a SCIM field**.

### 8.1. Do Not Equate Event Time with Effective Time

A Leaver event might be submitted on 01/12 with an effective date of 15/12. IAM can stage account inventories and test connectors early; interactive account deactivation must follow **policy-approved timestamps**.

Urgent terminations may require immediate revocation. If the end date changes, the workflow must adopt the latest version instead of executing outdated commands.

### 8.2. Account State Can Be Independent of Resource Existence

An `active=false` User can still be queried in SCIM and retain `id`, `userName`, metadata, and retention-bound data. Thus:

```text
Resource exists: true
SCIM User.active: false
IdP account state: disabled
Application access: must verify separately
Session/token revocation: must verify separately
Business data retention: separate policy
```

An inventory job querying only active Users can **miss disabled Users and falsely report "missing account."** Reconciliation must understand filters and actual data.

## 9. Designing an End-to-End Deactivate Workflow

```mermaid
sequenceDiagram
    participant HR as HRIS / Contractor Source
    participant IAM as IAM / IGA
    participant IDP as IdP
    participant C as SCIM Client
    participant SP as SCIM Service Provider
    participant APP as App sessions / Local APIs
    participant AUD as Audit & Reconciliation

    HR->>IAM: Leaver event, personId, version, effectiveAt
    IAM->>IAM: Correlate and check latest lifecycle state
    IAM->>IAM: Compute desired active=false per target policy
    IAM->>IDP: Disable account and revoke IdP sessions per policy
    IAM->>C: Deactivate task with target User.id
    C->>SP: PATCH /Users/{id} active=false
    SP-->>C: HTTP result or error
    C-->>IAM: Requested/applied/error
    IAM->>SP: GET /Users/{id} to read back active
    SP-->>IAM: User.active=false or other status
    IAM->>APP: Revoke app sessions/tokens/roles when supported
    APP-->>IAM: Evidence or exception
    IAM->>AUD: Account, credentials, entitlements, outcome
```

Actual execution may run steps in parallel to meet revocation SLAs; the diagram shows the logical flow.

### 9.1. Implementation Steps

1. **Receive authoritative event:** authenticate source, process event ID, version, effective timestamp, and worker type.
2. **Correlation:** resolve HR person/source ID → identity ID → target User.id in the right tenant.
3. **Read actual state:** check User existence, active status, version metadata, and API capabilities.
4. **Compute desired state:** confirm whether account should stay active or be disabled; avoid stale states.
5. **Execute with controls:** PATCH `active=false` (or supported equivalent method).
6. **Read back:** use GET/target API, checking snapshot freshness and eventual consistency.
7. **Handle remaining access paths:** sessions, refresh/access tokens, local auth, groups, privileged accounts, credentials.
8. **Reconcile:** actual access must match desired access within verification scope.
9. **Audit:** record outcome, errors, correlation ID, owner, deadline, and exceptions.

### 9.2. Separate Workflow States Across Layers

| Illustrative Internal State | Interpretation |
|---|---|
| `WAITING_EFFECTIVE_TIME` | Effective time not yet reached |
| `READY_TO_DEACTIVATE` | Policy and mapping verified |
| `DEACTIVATE_REQUESTED` | Request dispatched to connector/server |
| `PATCH_APPLIED` | Target reported processing the update |
| `SCIM_STATE_VERIFIED` | Readback confirmed `active=false` |
| `ACCESS_REVOKE_PENDING` | App sessions, tokens, or entitlements incomplete |
| `ACCESS_REVOKED_VERIFIED` | In-scope access channels verified closed |
| `RETRYABLE_ERROR` | Timeout/429/5xx or transient retryable failure |
| `CORRELATION_REVIEW` | Unclear whether target account matches the right person |
| `POLICY_REVIEW` | Conflicting JML source, timing, or exception |
| `EXCEPTION_OPEN` | Incomplete handling; has owner and risk mitigation |
| `DEPROVISIONED_VERIFIED` | All deprovisioning policy requirements satisfied |

Never hide unverified parts behind a single Boolean `deactivated=true`. **SCIM_STATE_VERIFIED** and **DEPROVISIONED_VERIFIED** are two distinct criteria.

## 10. Idempotency and Duplicate Event Handling

A SCIM client may encounter:

- HR re-emitting a Leaver event.
- Message queues delivering duplicates during consumer retries.
- Connector sending PATCH and timing out before reading the response.
- A second worker processing the same User concurrently.
- An app admin manually disabling the account before IAM runs.

Updating `active=false` repeatedly generally converges toward **the same desired state**, yet never assume every server side effect or audit log is purely idempotent. A reliable design **reads actual state, compares against desired state, and executes only necessary changes** alongside correlation/job IDs.

### 10.1. Orchestration Keys

A logical key may include:

```text
identityId
targetSystemId
targetTenantId
accountPurpose
targetScimUserId
sourceLifecycleVersion
desiredStateVersion
```

Not all of these keys appear in the SCIM URL; they help IAM manage work, prevent duplicates, and stop replays.

### 10.2. Processing Pseudocode

```text
function deactivateTargetAccount(event, target):
    verifyTrustedEventSource(event)

    identity = correlateByStableSourceId(event.personId)
    if identity is missing or ambiguous:
        openCorrelationReview()
        return

    lifecycle = loadLatestAuthoritativeLifecycle(identity)
    if event.sourceVersion < lifecycle.version:
        auditStaleEvent(event)
        return

    desired = evaluateAccountPolicy(identity, target, lifecycle)
    if desired.active != false:
        return NO_DEACTIVATION_REQUIRED

    if not desired.effectiveNow:
        scheduleForAuthorizedEffectiveTime()
        return

    account = resolveVerifiedScimUserId(identity, target)
    if account is ambiguous:
        openCorrelationReview()
        return

    actual = readTargetUser(account.id)
    if actual is UNKNOWN:
        openConnectorException()
        return

    if actual.active == false:
        verifyAccessRevocationAndAudit()
        return

    updateActiveFalseWithConditionalWriteIfSupported(account)
    readBackScimUserAndAppAccess(account)
    recordAuditAndExceptions()
```

This is **pseudocode**, not a production implementation. Real systems need transactions, concurrency control, API authorization, retry backoff, version guards, and handling for missing resources.

### 10.3. When PATCH Times Out After Being Processed

Suppose a request goes out at 17:00 and times out after 10 seconds. You cannot conclude whether the server processed it.

Handling:

1. Re-read the User using the trusted target ID.
2. If `active=false`, verify the outcome and proceed to revoke permissions/tokens.
3. If `active=true` and policy still applies, retry within limits.
4. If unreadable, keep `UNKNOWN/RETRYABLE_ERROR`; never claim success.
5. Never create a new account to “fix” a failed deactivation.
6. Never ignore event versions if a newer lifecycle update arrived.

## 11. HTTP/SCIM Errors and Handling

| Response | Common Meaning | Appropriate Action |
|---|---|---|
| **200** with updated User | Server returns resource after operation | Inspect payload; readback if needed to confirm state |
| **204** no body | Server processed request without returning resource | GET User again to confirm |
| **400** | Invalid request/attribute/patch path | Check schema, body, Boolean type, server capabilities |
| **401** | Connector lacks valid authentication | Check connector credential/token; do not infer account is disabled |
| **403** | Connector lacks permission or denied | Escalate API rights/authorization properly |
| **404** | Resource ID not found in target scope | Check ID, tenant, soft delete, inventory; do not assume deactivated |
| **409** | Data or uniqueness conflict depending on context | Read SCIM error, check mapping/concurrency |
| **412** | `If-Match`/precondition no longer matches | Read new version, check lifecycle, retry safely |
| **429** | Rate limited | Back off per policy and `Retry-After` if present |
| **5xx / timeout** | Server/network error, uncertain outcome | Bounded retry, readback, track exceptions |

Some SCIM errors carry the `Error` schema, `status`, `detail`, and `scimType`. Protect error contents: never put tokens or sensitive PII into logs or tickets.

### 11.1. SCIM Error Example

```json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:Error"
  ],
  "status": "400",
  "scimType": "invalidPath",
  "detail": "Unsupported attribute path for PATCH"
}
```

This is an illustrative error example, not a mandatory response from all servers. If `active` cannot be PATCHed, do not try altering `userName` or deleting the resource to “achieve deactivation” without policy evaluation.

### 11.2. 404 Is Not Always Completion

If the User does not exist at the target, possibilities include:

- User was previously deleted per policy.
- Connector is querying the wrong tenant or endpoint.
- Target User.id mapping is wrong or stale.
- App recently migrated the account to another tenant.
- Resource is temporarily unobservable due to a system error.
- User was never provisioned originally.

Compare against **desired existence** and provisioning history. For Leaver, a nonexistent account can be valid, but only with evidence of accurate scope and verification of other access paths.

## 12. Concurrency, Versions, and Race Conditions

### 12.1. Stale Joiner Arriving After Leaver

```text
09:00  Joiner event (version 11) proposes active=true.
11:00  Leaver event (version 12) confirms active=false.
11:01  SCIM PATCH active=false verified.
11:02  Old worker retries Joiner version 11.
```

Without checking the latest version/lifecycle, the old worker can send `active=true` and **reactivate permissions against policy**.

Prevention:

- Compare source versions or rely on dependable event ordering.
- Recompute desired state from the latest source before every write.
- Block stale events from superseding newer decisions.
- Use appropriate locking/transactions and idempotency.
- Ensure async callbacks cannot overwrite newer final state.
- Reconcile Leaver accounts that remain active.

### 12.2. Mover Changing Permissions While Leaver Runs

Someone might transfer departments right before their contract ends. Account deactivation must take precedence per effective Leaver state, never overridden by a Mover job adding groups.

**Lifecycle guards should span every provisioning workflow**: before creating, activating, adding groups, or re-enabling, verify the identity still qualifies.

### 12.3. Overlapping Manual Admin Updates

If an admin just updated email, group, or account status inside the app, a PUT from an old payload can erase those changes. PATCH `active=false` narrows the blast radius, yet you still need:

- ETag/If-Match when supported.
- Post-write readback.
- Auditing actor and change reason.
- Defining who is the source of truth for `active`.
- Detecting drift and correcting out-of-band permissions per policy.

## 13. SCIM Connector Security Privileges

Connectors typically hold authority to modify many accounts in an application. If credentials leak or policy errs, the impact can be severe.

### 13.1. Minimum Controls

- Authenticate client to server using a vendor-supported and approved mechanism.
- Protect transport with TLS and endpoint verification.
- Grant least-privilege API scopes sufficient to read/update managed resources.
- Manage connector credentials/tokens in a secret manager; never hard-code or log them.
- Isolate production/test environments and tenants to avoid cross-wiring.
- Log correlation IDs connecting HR event → IAM job → SCIM request → app state.
- Enforce rate limits, retry backoff, kill switches, and bulk operation controls.
- Alert on sudden spikes in deactivations or impacts on privileged accounts.

### 13.2. Preventing Widespread Accidental Lockouts

A mapping bug or bad source data could cause IAM to dispatch mass `active=false` calls for active workers.

Apply risk-based guardrails:

1. Validate HR source lists and effective timestamps.
2. Check affected account counts before large batches.
3. Detect abnormal spikes against historical baselines.
4. Require change-approval workflows for broad policy updates.
5. Limit batch rates and support pausing.
6. Record desired/actual state for analysis and recovery.
7. Never mass-flip states back after an error without verifying exactly who remains eligible.

### 13.3. IdP Admins and Service Accounts

SCIM deactivation of a **human User** does not mean disabling every **service principal/workload identity** that person ever created. Services may still run under other team owners.

When a workload manager leaves:

- Revoke personal admin rights.
- Transfer service ownership to an accountable team.
- Rotate secrets/certificates per risk.
- Check dependencies before disabling service principals.
- Prefer managed identities or federation over long-lived secrets when feasible.

Never blindly send `active=false` to a service account's User resource if the product models non-human identities differently or lacks a corresponding policy.

## 14. Deactivate and RBAC/ABAC

A secure system should evaluate account state at the authorization point rather than trusting group claims inside a token alone.

```text
ALLOW(principal, action, resource) WHEN
    principal.identityLifecycle == ACTIVE
    AND principal.targetAccountState == ENABLED
    AND principal.authentication.isValid
    AND principal.hasAuthorizedRole(action, resource)
    AND request.context.meetsPolicy
```

This is pseudocode. A User who still retains role `FinanceApprover` inside an app while `active=false` must be denied per the app's policy enforcement. If the app ignores active status for legacy API tokens, a separate revocation mechanism is mandatory.

### 14.1. Combining ABAC and Time-Bound Permissions

Beyond groups/roles, an application may evaluate:

- IAM/HR-verified `employmentStatus`.
- Contract effective dates.
- Tenant/legal entity.
- Resource owner and project scope.
- Device and MFA assurance.
- Sensitivity of the action type.
- Session/token validity.

**Never rely on client-supplied lifecycle attributes** as authorization grounds. Claims and policy data must come from trusted sources with freshness controls and revocation mechanisms.

### 14.2. Least Privilege, SoD, and Privileged Access

Leaver deactivation should trigger reviews of:

- Separate privileged accounts in IdP/PAM.
- Groups carrying admin or approval rights.
- Issued JIT/JEA sessions.
- Direct roles not managed via SCIM.
- VPN/SSH/API keys and device permissions.
- Shared credentials the departed person might have known.

Never use one SCIM User record as proof for all privileged accounts when systems manage separate principals.

## 15. Reconciliation: Desired State vs. Actual State

A safe state must be verified by **reading from the target system** and, where feasible, testing actual permissions/sessions.

### 15.1. Decision Matrix

| Desired State | Actual SCIM State | Meaning | Handling |
|---|---|---|---|
| `active=false` | `active=false` | Resource reached desired state | Check related sessions/tokens/roles |
| `active=false` | `active=true` | Deactivation not effective in SCIM yet | Patch/retry or escalate |
| `active=false` | User not found, reliable inventory | May have been deleted or never provisioned | Verify mapping, other accounts, and residual access |
| `active=false` | Unreadable due to 401/403/5xx | UNKNOWN | Fix connector; do not report verified |
| `active=false` | Ambiguous mapping across multiple accounts | Risk of wrong disable | Manual review; cut clearly identified access paths |
| `active=true` | `active=false` | Account wrongly locked or pre-effective | Check policy and approval before re-enabling |
| Leaver effective | App-local token still works | Residual access | Revoke, runtime deny, or SLA-bound exception |
| `active=false` | `active=false` yet Group still holds User | Depends on retention/policy | Evaluate group removal and rehire risk |

### 15.2. Verification Layers

1. **SCIM_REQUEST_ACCEPTED:** valid request received by server.
2. **SCIM_STATE_VERIFIED:** server resource reflects `active=false`.
3. **APP_ACCESS_REVOKED_VERIFIED:** in-scope app access paths verified/revoked.
4. **JML_DEPROVISION_VERIFIED:** accounts, groups, credentials, data handover, and exceptions handled per org policy.

Never substitute level 1 for level 4. For systems unable to verify app-local sessions, explicitly document **evidence limits** and risk mitigations.

### 15.3. Reconciliation Loop

```mermaid
flowchart TD
    A["HR / IAM: desired User.active"]
    B["Identity-account correlation"]
    C["GET /Users/{id} at SCIM target"]
    D{"Sufficient actual evidence?"}
    E{"actual.active == desired?"}
    F["PATCH active per policy"]
    G["GET readback"]
    H["Handle sessions, tokens, roles, app-local access"]
    I["Audit + verified/exception"]
    X["UNKNOWN / connector incident"]
    Y["Manual mapping review"]
    A --> B
    B -->|"Clear mapping"| C
    B -->|"Ambiguous"| Y
    C --> D
    D -->|"No"| X
    D -->|"Yes"| E
    E -->|"Yes"| H
    E -->|"No"| F
    F --> G
    G --> H
    H --> I
```

Reconciliation must distinguish **stale snapshots**, eventual consistency, and querying the wrong tenant. A GET returning the old User right after PATCH may reflect sync lag, but must have a bounded timeout and retry policy—never wait forever.

## 16. Auditing and Traceability

Illustrative audit record:

```json
{
  "eventType": "SCIM_USER_DEACTIVATION",
  "identityId": "IDN-2401",
  "sourceEventId": "HR-LEAVER-9421",
  "sourceVersion": 72,
  "targetSystem": "CRM_SAAS",
  "targetTenant": "corp-vn",
  "targetUserId": "scim-user-8021",
  "desiredActive": false,
  "previousObservedActive": true,
  "requestMethod": "PATCH",
  "policyVersion": "jml-scim-deactivate-v4",
  "requestState": "APPLIED",
  "readbackState": "SCIM_STATE_VERIFIED",
  "sessionReviewState": "OPEN",
  "entitlementReviewState": "PENDING",
  "correlationId": "IAM-JOB-6012"
}
```

This is an **illustrative internal schema**, not a standard SCIM audit format. In real systems, record timestamps, actor/service principal, target response metadata, retry counts, evidence references, and exception owners.

**Never log Bearer tokens, session cookies, passwords, private keys, refresh/access tokens, or HR data beyond minimum purpose.**

### 16.1. Questions Audits Must Answer

- Who or which system decided the account must be inactive?
- Which source event, version, and effective timestamp triggered it?
- Which `User.id` in which tenant/system was modified?
- What permissions and job/correlation ID did the client use?
- Did the API return an error or success, and were there retries?
- What value did target GET readback return?
- Are any sessions/tokens/roles or app-local logins unrevoked?
- Who approved exceptions and what are the deadlines?
- Did any stale event attempt to re-enable the User?
- If rehire occurred, who approved activation and new permissions?

Audits must separate **dispatched command**, **resource state**, and **effective access**.

## 17. Deactivation Operational Metrics

| Metric | Meaning |
|---|---|
| **SCIM deactivation request count** | Volume of deactivation requests by target and time window |
| **SCIM readback success rate** | Rate of requests with accurate `active=false` readback |
| **Deactivation latency** | From policy effective time until SCIM state is verified |
| **Leaver end-to-end revocation latency** | From Leaver cutoff until target access is handled |
| **Stale active account count** | Leaver accounts still `active=true` |
| **Connector error rate** | Rate of 401/403/404/412/429/5xx by root cause |
| **Retry and timeout rate** | Uncertain states requiring re-reads/retries |
| **Correlation ambiguity rate** | Ambiguous user mappings risking wrong deactivation |
| **Unexpected reactivation count** | Accounts re-enabled against policy after deactivation |
| **Local session residual count** | Sessions/tokens remaining valid outside desired state |
| **Deprovision exception age** | Duration open discrepancies remain unresolved |
| **App capability coverage** | Share of apps supporting SCIM active and actual access checks |

KPIs must define **denominators, time boundaries, app scope, sync windows, verified states, and telemetry limits**. A system showing 100% 2xx PATCHes while tokens still work after Leaver has not controlled residual access.

### 17.1. Priority Alerts

- HR marked Leaver yet SCIM User remains active beyond SLA.
- `active=false` verified yet the app still accepts sessions/tokens that should be blocked.
- A Leaver account flips from `active=false` back to `true` without an authorized event.
- Connector suffers mass 401/403 errors causing missed deactivations.
- Unusually many users deactivated due to policy/mapping changes.
- A target tenant was skipped during a Leaver batch.
- Repeated HTTP 412 errors from workflows overwriting each other.
- API returns success yet readback fails to converge within SLA.

Every alert must carry severity, owner, case ID, and runbook; never spawn infinite PATCH loops when the root cause is bad policy.

## 18. Practical Scenario: SCIM Reports Success Yet Leaver Still Accesses CRM

**Context:** Employee Lan leaves at 17:00. HRIS emits a valid Leaver event. IAM disables the IdP account, then the SCIM client sends PATCH `active=false` to CRM and receives HTTP 204. At 17:02, GET SCIM User returns `active=false`.

However, Security discovers:

- Lan still uses CRM via an app-local session created before 17:00.
- A CRM personal access token still calls the API successfully.
- Group `crm-exporters` retains Lan as a member for historical audit.
- An old Joiner sync job could send `active=true` under a lower event version.
- A separate CRM admin account for Lan is missing from IAM mappings.

### 18.1. Questions

1. What does HTTP 204 prove, and what does it not prove?
2. Is GET returning `active=false` enough to close the entire Leaver case?
3. How should app-local sessions and personal access tokens be handled?
4. Should the User be DELETED to guarantee zero access?
5. What risk can retained Group memberships pose on rehire?
6. How do you stop an old Joiner job from auto-re-enabling the account?
7. How should the separate admin account be located and handled?
8. Which states must audit record to avoid misleading reports?

### 18.2. Solution Approach

**Step 1 — Separate two levels of success.** HTTP 204 shows the server processed the PATCH request per protocol. GET `active=false` shows the SCIM resource reflects desired administrative status. Neither **proves CRM blocked all sessions/tokens**.

**Step 2 — Address remaining access.** The app owner must revoke app-local sessions and personal access tokens via CRM APIs/procedures. If immediate revocation is impossible, apply compensating controls, monitoring, and SLA-bound exceptions.

**Step 3 — Avoid blind DELETE.** Deleting the User can impact data, audit, and ownership. Use DELETE only when allowed by retention/target policy, never as a workaround for session revocation.

**Step 4 — Evaluate retained Groups.** Keeping groups for audit isn't inherently wrong if access is blocked, yet re-enabling could revive old roles. Remove/review groups per policy and recompute permissions on rehire.

**Step 5 — Version guards.** Before sending any PATCH `active=true`, workflows must check the latest source event and current lifecycle state. Discard stale Joiner versions or require re-evaluation.

**Step 6 — Expand account inventory.** Locate separate admin accounts via evidence-backed mappings and handle through PAM/app owners. Never assume one `User.id` covers all of Lan's principals.

**Step 7 — Honest auditing.** Report `SCIM_STATE_VERIFIED` alongside `ACCESS_REVOKE_PENDING` until sessions/tokens/admin accounts are verified revoked. Open exceptions must have owners and deadlines.

### 18.3. True/False Questions

1. “SCIM 2.0 has a standard HTTP method named DEACTIVATE.”
2. “Updating `User.active=false` via PATCH is a common way to express deactivation.”
3. “`false` in JSON should be sent as the string `"false"`.”
4. “`/Users/{id}` uses the target SCIM server's resource ID, not blindly email.”
5. “PUT can overwrite other attributes if you fail to manage the entire resource.”
6. “HTTP 2xx always proves all app sessions and API keys have expired.”
7. “`active=false` can retain the User resource and data per policy.”
8. “Retained SCIM Group memberships can create risk on re-enable.”
9. “Removing one Group suffices for every Leaver with separate privileged accounts.”
10. “Old Joiner events must be version-checked so they do not re-enable after Leaver.”
11. “HTTP 401/403 proves the target account does not exist.”
12. “After a PATCH timeout, readback helps tell whether the request executed.”
13. “Rehire should restore all prior roles and tokens intact.”
14. “Deactivation in the IdP and SCIM User may be two operations requiring separate verification.”
15. “When an app lacks session revocation, report the limitation and manage residual access.”
16. “If-Match/ETag can help control concurrent updates when supported by the server.”

**Answers:** 1 False; 2 True; 3 False; 4 True; 5 True; 6 False; 7 True; 8 True; 9 False; 10 True; 11 False; 12 True; 13 False; 14 True; 15 True; 16 True.

## 19. Key Principles to Remember

1. **Deactivate is a business intent**; SCIM 2.0 normally implements it by updating `User.active=false`, with no dedicated HTTP method named `DEACTIVATE`.
2. **PATCH updating individual attributes** is generally preferable for deactivate; PUT requires full control over the resource and side effects on other fields.
3. **Accurate IDs are a prerequisite:** `User.id` belongs to the SCIM target, `externalId` is client-defined, and email is not an infallibly reliable mapping.
4. **Deactivation, DELETE, Group removal, token revocation, and IdP disabling are distinct actions** with separate completion evidence.
5. **SCIM active=false enforcement semantics depend on the application.** Verify local logins, sessions, tokens, and actual permissions after updating.
6. **Joiner/Mover/Leaver determine desired state and effective timestamps**; pre-provisioned accounts may stay inactive, Mover does not always deactivate every account, and Leaver demands prompt policy-driven execution.
7. **Prevent stale events and race conditions** with version guards, idempotency, conditional updates when supported, and readbacks.
8. **Never skip removing residual access and handling privileged/service credentials** just because a SCIM User is disabled.
9. **Audits must distinguish requested, applied, SCIM state verified, and access verified**; never declare deprovisioning complete while exceptions remain.
10. **Rehire requires recomputing permissions**, never blindly flipping the account on and restoring roles/groups/credentials from old snapshots.

Deactivation via SCIM enables consistent account lifecycle management across **IAM/IGA, IdPs, and target applications**, yet only genuinely protects the organization when paired with session/token revocation, RBAC/ABAC, auditing, and verification of remaining effective permissions. That way, the **Joiner–Mover–Leaver** model reduces orphan accounts and **residual access** while preserving necessary records.

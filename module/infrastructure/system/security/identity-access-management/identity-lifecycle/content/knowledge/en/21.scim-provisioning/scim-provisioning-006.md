# Patch Operation in SCIM Provisioning

## 1. What Is the Patch Operation?

**SCIM PATCH** is an operation to update **part of a resource** in the **System for Cross-domain Identity Management (SCIM) 2.0** protocol. Instead of resending an entire user or group record, the identity management system can explicitly describe **which attributes to add, remove, or replace**, and ask the target service to apply the changes.

In IAM, the two common SCIM resources are:

- **`User`:** account, full name, email, `active` status, and schema-defined user attributes.
- **`Group`:** group and `members` list, commonly mapped to permissions within an application.

For example, an employee leaves the organization. IAM needs to disable their account in a SaaS app. Instead of replacing the entire profile, the client sends a PATCH to set `active=false`. When a user transfers projects, the client can PATCH a `Group` to remove only the obsolete membership without deleting the entire group or affecting other members.

**Standards basis:** SCIM 2.0 defines the resource model in **RFC 7643** and protocol operations, including PATCH, in **RFC 7644**. Actual support, schema constraints, and behavior must still be verified with each SCIM service provider.

### 1.1. What Does PATCH Serve in JML?

| Phase | Event | Example PATCH Usage |
|---|---|---|
| **Joiner** | Employee starts working | Fill in attributes, activate account, add user to approved groups |
| **Mover** | Department, role, or project change | Update attributes, remove old groups, add new groups |
| **Leaver** | Resignation or contract end | Set `active=false`, remove group members, revoke SCIM-managed entitlements |
| **Reconciliation** | Target state drifts from policy | Fix discrepant data fields, then read back state |
| **Service account lifecycle** | Owner change or workload retirement | Edit provider-supported attributes/groups; coordinate separate secret lifecycle |

**PATCH is a mechanism to execute a data change, not the policy deciding who gets access.** IAM/IGA policy must determine **why** a change is authorized before the connector sends the request.

## 2. SCIM Client, Service Provider, and Resources

A SCIM architecture may include:

- **Business source:** HRIS/HCM, contract system, sponsor, or service catalog.
- **IAM/IGA:** resolves identities, applies RBAC/ABAC, checks SoD, orchestrates requests.
- **SCIM client / connector:** translates desired state into SCIM protocol requests.
- **SCIM service provider:** target service exposing `/Users`, `/Groups`, and supported SCIM capabilities.
- **Application:** uses accounts/groups/roles to allow or deny actual access.
- **Reconciliation:** reads back outcomes, detects errors, and identifies residual access.

```mermaid
flowchart LR
    HR["HRIS / VMS / Service catalog"] --> IAM["IAM / IGA: JML + policy"]
    IAM --> C["SCIM client / connector"]
    C -->|"PATCH /Users/{id}"| U["SCIM User resource"]
    C -->|"PATCH /Groups/{id}"| G["SCIM Group resource"]
    U --> APP["SaaS app / target system"]
    G --> APP
    APP -->|"GET /Users, /Groups; permission state"| R["Readback / reconciliation"]
    R --> IAM
    IAM --> AUD["Audit / escalation"]
    R --> AUD
```

IDs in the URI are **provider resource IDs**, not automatically employee numbers or email addresses. The connector must map **IAM identity IDs** to **target user IDs** and **target group IDs** within the right tenant.

### 2.1. PATCH Does Not Replace SSO

- **SCIM PATCH**: updates accounts and groups, depending on provider support.
- **IdP**: authentication, MFA, and session policy.
- **SSO/OIDC/SAML**: transfers authentication results between IdP and application.
- **RBAC/ABAC**: checks permissions based on roles, attributes, and context.
- **Target application**: enforces entitlements and data permissions.

An account added to a group via SCIM **does not automatically get a login session**. Conversely, a person with a valid SSO session does not automatically belong to every app group.

## 3. How Does PATCH Differ from POST, PUT, and DELETE?

| HTTP Method | Typical Effect in SCIM | Example | Notes |
|---|---|---|---|
| **POST** | Creates a new resource in a collection | `POST /Users` | Timeouts may have already created the user; retries must prevent duplicates |
| **GET** | Retrieves a resource or list | `GET /Groups/{id}` | Used for readback and reconciliation |
| **PUT** | Replaces/updates a resource per SCIM contract | `PUT /Users/{id}` | Must understand rules for preserving readOnly attributes and omitted fields |
| **PATCH** | Partial update via specified operations | `PATCH /Users/{id}` | Especially useful for attributes and memberships |
| **DELETE** | Deletes a resource per provider API | `DELETE /Users/{id}` | Not the same as disable; must consider data retention |

**Removing membership via PATCH is not DELETE group.** If an employee is a Leaver, normally you remove **that person** from the group—do not send `DELETE /Groups/{id}` and disrupt every other member.

### 3.1. Why Is PATCH Convenient for Provisioning?

Suppose the `finance-readers` group has 800 members. To add one person, instead of reading the entire group and sending the whole list back via PUT, the client can send an **add** operation for just that member. This reduces payload size and reduces certain list-overwrite risks from concurrent operations.

However, **PATCH does not automatically prevent all race conditions**. Check version/ETag support, per-account operation serialization, and post-change reconciliation.

## 4. Structure of a SCIM PATCH Request

A request normally targets a known resource directly:

```http
PATCH /scim/v2/Users/target-user-1042 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-access-token>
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

Where:

| Field | Meaning |
|---|---|
| `PATCH /Users/{id}` | Specifies the provider User resource to update |
| `Authorization` | Proves permission to call the SCIM API per configured mechanism |
| `Content-Type: application/scim+json` | SCIM content media type |
| `schemas` | Identifies the PATCH message via URN `...:PatchOp` |
| `Operations` | List of operations to process in order |
| `op` | Operation type: `add`, `remove`, or `replace` |
| `path` | Path selecting the attribute/value; requirement varies by operation |
| `value` | New value or set of attributes to add/replace, per schema |

The example uses **synthetic** token and hostname values; never place real tokens in documentation or logs.

### 4.1. Baseline Requirements

- Send over **HTTPS/TLS** with host and certificate verification.
- Use **reconciled target IDs**; never build URIs from self-reported names/emails.
- Apply least-privilege connector permissions to modify only managed users/groups.
- Check provider **PATCH capabilities** and schemas before using.
- Distinguish an operation **accepted by the server** from permissions **effective in the application**.

## 5. The Three Core Operations: add, remove, replace

| Operation | Purpose | Scenario |
|---|---|---|
| **`add`** | Adds attributes or values to a resource per schema | Adding a group member, adding a missing email or attribute |
| **`remove`** | Removes attributes or values selected by path | Removing a user from a project group on Mover/Leaver |
| **`replace`** | Replaces the value at the target attribute/path | Setting `active=false` or updating `department`, `name.familyName` |

A PATCH can contain **multiple operations**. Execution order matters, especially when a later operation depends on an earlier one.

### 5.1. Constraints Imposed by Schema

Not every attribute can be modified arbitrarily:

- **readOnly** attributes cannot be changed like regular mutable fields.
- **immutable** attributes may restrict modification once set.
- **required** attributes must satisfy schema constraints.
- **single-valued** attributes differ from **multi-valued** attributes.
- Values must match **data type and format**.
- Extension attributes may require specific **schema URIs** and administrative permissions.

Providers must enforce their constraints. Clients must not assume `PATCH` can edit every field returned by `GET`.

## 6. The add Operation: Adding Attributes or Values

**`add`** adds values at the specified target. On multi-valued attributes, the typical case is adding an element to a collection.

### 6.1. Adding One Person to a Group

```http
PATCH /scim/v2/Groups/group-project-p1 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        {
          "value": "target-user-1042"
        }
      ]
    }
  ]
}
```

Meaning: add `target-user-1042` to the `members` set of `group-project-p1`. The server must validate the target object, type constraints, and connector authorization.

**Do not clear or overwrite the existing member list** when the goal is simply to add one person. Verify the provider implements `members` and `add` per its published contract.

### 6.2. Add Without Specifying a Path

A PATCH can express multiple attributes in `value` when `path` is omitted, per operation rules:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "value": {
        "nickName": "linh",
        "preferredLanguage": "vi-VN"
      }
    }
  ]
}
```

This example is illustrative only. **How existing attributes and value merging behave** depends on `add` semantics, attribute type, and provider checks; never misuse `add` to overwrite disallowed fields.

### 6.3. Duplicate Members or Values

When retrying an `add` request after a timeout, the member may **already have been added in the previous attempt**. The client should re-read the group and compare **member IDs** instead of resending endlessly. Providers may normalize or deduplicate values per schema, so the safest check is **reconciling the final state**.

## 7. The remove Operation: Precisely Removing Values

**`remove`** removes an attribute or elements selected by `path`. This is a vital operation in **Mover and Leaver** because it revokes memberships.

### 7.1. Removing One Exact Group Member

```http
PATCH /scim/v2/Groups/group-project-p1 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-1042\"]"
    }
  ]
}
```

The expression `members[value eq "target-user-1042"]` targets the `members` element whose `value` matches that user ID.

**Never use `"path": "members"` when the goal is removing one person**: that targets **the entire membership attribute**, potentially wiping out all other members if the server permits it. Even worse is sending DELETE to a shared Group.

### 7.2. Removing an Unneeded Attribute

Example with an optional attribute:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "nickName"
    }
  ]
}
```

Before executing, the client must verify `nickName` belongs to a supported schema and is removable. On required fields, readOnly fields, or invalid paths, the server may return an error.

### 7.3. What If the Element Is Already Absent?

In retry/reconciliation workflows, **seeing the membership is absent** may mean **the desired state is achieved**. Yet a `404` or path error does not automatically prove that: the Group ID, tenant, user ID, or filter might be wrong. The client must verify:

- The target resource still exists and is the right object.
- The target membership is genuinely absent.
- Whether the SCIM provider supports that `valuePath` filter.
- Whether another rule or connector could **re-add** the membership.

The business goal is that **access is revoked**, not necessarily receiving one specific HTTP code.

## 8. The replace Operation: Replacing Values

**`replace`** sets a new value at the specified path. In JML, common cases include changing account status or authorized HR attributes.

### 8.1. Disabling an Account on Leaver

```http
PATCH /scim/v2/Users/target-user-1042 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

`active` is a SCIM User boolean attribute. In many integrations, setting `active=false` marks the account inactive. However, **exact enforcement semantics depend on the provider**: the app may retain active sessions, independent tokens, or local roles.

**Never declare Leaver complete solely from a successful PATCH `active=false`.**

### 8.2. Replacing a Sub-Attribute

Changing a user's family name, if the field is managed and editable:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "name.familyName",
      "value": "Nguyễn"
    }
  ]
}
```

The path `name.familyName` selects a sub-attribute of a **complex attribute**. When updating identity fields, rely on the authoritative source for that field—never let unverified self-service data overwrite HR records.

### 8.3. Replacing a Value Inside a Multi-Valued Element

Example updating an email of type `work`:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "emails[type eq \"work\"].value",
      "value": "linh@new.example.org"
    }
  ]
}
```

This combines a **valuePath** with a **sub-attribute**. Use only if the schema/provider supports this expression and a matching element exists. Changing an email does not necessarily mean changing the account ID: link identities by stable IDs rather than emails.

### 8.4. Replace Without a Path

An operation may pass an object of attribute–value pairs while omitting `path`:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "value": {
        "active": false,
        "preferredLanguage": "vi-VN"
      }
    }
  ]
}
```

Do not confuse this form with **a full-resource PUT**. It remains a PATCH operation over the supplied fields, subject to schema constraints and standard behavior. For sensitive changes, an **explicit path** is usually easier to audit for impact.

## 9. Path and valuePath Syntax

`path` indicates **the data target to modify**. SCIM PATCH defines its own path grammar, distinct from **JSONPath** and filesystem URLs.

### 9.1. Common Forms

| Path Form | Example | Meaning |
|---|---|---|
| Attribute | `active` | Top-level attribute |
| Complex sub-attribute | `name.familyName` | Sub-field of a complex attribute |
| Multi-valued attribute | `members` | Member list |
| Value filter | `members[value eq "target-user-1042"]` | Selects member by `value` |
| Value filter + sub-attribute | `emails[type eq "work"].value` | Selects work email, updates `value` |
| Extension-qualified path | `urn:...:extension:...:User:department` | Extension attribute with exact schema namespace |

Paths using `urn:...` here are **conceptual**, not complete schema strings. When operating on real extensions, use the **schema URI published by the provider**.

### 9.2. Filters Inside Square Brackets

`members[value eq "target-user-1042"]` uses `eq` comparison on the `value` sub-attribute.

Distinguish **SCIM PATCH path filters** from the `filter` query parameter used in `GET /Users?filter=...`. Both share related syntax yet **serve different contexts and purposes**.

Never take an arbitrary user-supplied filter and concatenate it into `path`. The application must validate identifiers, escape strings per SCIM and JSON rules, and restrict selectable attributes.

### 9.3. Two Layers of Escaping

Inside a JSON request, double quotes inside the path string must be escaped as `\"`. When building paths from user IDs containing special characters, apply **SCIM filter-compatible escaping** as well so the filter meaning cannot be altered.

Therefore, use a vetted **SCIM SDK or filter/path builder library**, rather than concatenating arbitrary user strings.

## 10. Multiple Operations in One PATCH: Ordering and Atomicity

An `Operations` array can contain **multiple operations in order of appearance**. Under SCIM PATCH rules, the provider must apply operations in a single PATCH in **the given order** and preserve **request atomicity**: if one operation fails, that PATCH must not leave partial changes behind as if the whole request succeeded.

Example updating status and display name on the same resource:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    },
    {
      "op": "replace",
      "path": "nickName",
      "value": "linh-archived"
    }
  ]
}
```

### 10.1. Limits of Atomicity

**Atomicity applies only within a single PATCH request to one resource under the protocol.** It does **not** create a distributed transaction across:

- `PATCH /Users/{id}` and `PATCH /Groups/{id}`.
- SCIM provider A and SCIM provider B.
- Directory, IdP, SSO sessions, and SaaS applications.
- Group-update APIs and standalone token-revocation APIs.

For example, a Leaver may have their account disabled successfully while removing a group in another app fails. Workflows must record **per-system partial success**, retry, and reconcile—never auto-roll back by re-enabling a locked account.

### 10.2. Do Not Cram Everything Into One PATCH

Each resource has its own ID and path. You cannot send a single PATCH request to one User and expect it to simultaneously update all Groups and sessions/tokens across disparate systems.

Use a **stateful JML orchestrator** that creates multiple operations with explicit dependencies and verifies each outcome.

## 11. Server Responses and Result Verification

A provider may return the **resource representation** on success or a bodyless success status, depending on the protocol contract and capabilities.

Situations to distinguish:

- `200 OK` with updated resource.
- `204 No Content` if the provider supports bodyless responses per specification and configured behavior.
- Request accepted while **in-app authorization** incurs processing or sync latency.
- Validation, authorization, version conflict, or rate-limit errors.

**Never treat HTTP `2xx` as absolute proof that permissions changed across all sessions and applications.** Verify the target state properly.

### 11.1. Distinguishing Three Completion Levels

| State in IAM | What Is Known | What Is Not Yet Proven |
|---|---|---|
| `SENT` | Connector dispatched the request | Provider applied the change |
| `APPLIED` | Provider confirmed the operation per contract | Effective permissions across apps/sessions updated |
| `VERIFIED` | Re-read/checked state within control scope | Out-of-scope systems or unobservable tokens are also safe |

Systems should explicitly record the `VERIFIED` scope: e.g., **SCIM group membership verified**, never equating it with **all sessions revoked**.

## 12. Handling SCIM PATCH Errors

The server may return an HTTP status and a **SCIM Error** with its schema, such as URN `urn:ietf:params:scim:api:messages:2.0:Error`. Error fields can include `status`, `detail`, and `scimType` depending on the situation.

Illustrative example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:Error"],
  "status": "400",
  "scimType": "invalidPath",
  "detail": "The requested PATCH path is not supported."
}
```

This is an **example message**, not a guarantee that every provider returns that exact `scimType` in all cases.

### 12.1. Error-Handling Table

| HTTP or Symptom | Possible Cause | Handling |
|---|---|---|
| `400` / `invalidPath` | Wrong path/filter or unsupported by provider | Inspect syntax, schema, and provider capabilities |
| `400` / `invalidValue` | Value violates schema | Fix source data or mapping; do not retry raw payload |
| `401` | Expired credential or failed API auth | Refresh token securely; do not loop infinitely |
| `403` | Connector lacks rights to edit resource | Investigate authz/scopes; do not bypass controls |
| `404` | Wrong User/Group ID, deleted resource, or not yet visible | Reconcile target ID and state before deciding |
| `409` | Constraint, uniqueness, or state conflict | Query target; verify exact subject |
| `412` | Version/`If-Match` condition mismatch | Re-read version and recompute change |
| `429` | Rate limit exceeded | Honor valid `Retry-After`, use backoff+jitter |
| `500/502/503/504` | Transient target error | Bounded retry; inspect unknown outcomes |
| Timeout / connection loss | Unclear whether request was applied | **Readback before retry** if operation has side effects |
| `2xx` yet permissions unchanged | App processes asynchronously or has separate roles | Reconcile effective permissions; do not mark fully complete |

Never blindly retry an `add` request when the server already added the member and only the response was lost; likewise, never fix a `403` error by giving the connector tenant-wide admin privileges.

## 13. Concurrency Control and ETag/If-Match

Two IAM workers or an application admin may edit the same resource concurrently. Without concurrency control, an operation built on stale data can overwrite newer updates.

SCIM can provide **resource versions** and support **ETag/If-Match** depending on provider capabilities.

### 13.1. Conceptual Example

1. Client reads `GET /Groups/group-project-p1`.
2. Provider returns version in `meta.version` or ETag per contract.
3. Client computes a PATCH removing one specific member based on the observed state.
4. Client sends `If-Match` with the version permitted by the provider.
5. If the resource changed and the condition fails, the provider may return `412 Precondition Failed`.
6. Client **re-reads** and recomputes the diff rather than blindly repeating the request.

**Hypothetical** header example:

```http
PATCH /scim/v2/Groups/group-project-p1 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-access-token>
Content-Type: application/scim+json
If-Match: "version-18"

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-1042\"]"
    }
  ]
}
```

The ETag value above is illustrative only; **use the exact conditional request mechanism and value published by the provider**, which may differ in format.

### 13.2. Do Not Rely Only on If-Match

Not every provider supports versioning or identical concurrency checks. Combine:

- Per-`identity_id` / `target_account_id` queues or locks where appropriate.
- HRIS/IGA `source_version` to prevent stale tasks from running after newer ones.
- API version/ETag when available.
- **Readback and reconciliation** after operations.
- Alerts when the same membership is repeatedly added/removed due to dual-source management.

## 14. Idempotency and Retries When PATCH Times Out

In distributed systems, a request may **succeed on the server while the client receives no response**. This is particularly critical for memberships and Leaver events.

### 14.1. Desired-State Instead of “Resend Until 200”

Suppose IAM must ensure a user is no longer in `project-p1-readers`:

1. Send PATCH `remove`.
2. Connection times out.
3. Re-read `Group` and memberships from the provider when possible.
4. If the user is **already absent** from the group, record target state achieved.
5. If still present, check transient error, version, and policy before retrying.
6. If the group is unreachable or outcome is ambiguous, keep `UNKNOWN/RETRY_PENDING` and alert per risk.

This expresses **ensure absent** or **ensure present**, making retries far safer than blindly replaying events.

### 14.2. Attributes Have Different Retry Safety

- `replace active=false` typically has a **clear target state**, easy to reconcile.
- `remove members[value eq "..."]` can be idempotent at the **desired-state** level, though provider responses when the element is already absent may vary.
- `add members` must avoid duplicate members, wrong mappings, and multi-source grants.
- `replace` using stale source data can become **wrong** if HRIS/IGA already published a newer version.
- Creating credentials/secrets via another API must not be assumed retry-safe merely because SCIM update steps are idempotent.

### 14.3. Backoff and Retry Budgets

When encountering `429` or transient server errors, retries should apply:

- Exponential backoff with **jitter**.
- Honoring `Retry-After` if supplied by the server with a reasonable value.
- Bounded attempt count / total duration.
- Alerts when deadlines expire, especially for Leaver revocations.
- **Dead-letter/exception queues** with an owner and replay capability after remediation.
- Checking **current desired state** before every replay attempt.

## 15. Provider SCIM Capabilities: Check Before Deploying

SCIM includes standard parts and provider-advertised/supported parts. Never write connectors assuming **every application supports full PATCH**.

### 15.1. Items to Verify

| Item | Implementation Question |
|---|---|
| **SCIM version** | Does the provider support SCIM 2.0 or a variant/vendor API? |
| **Patch support** | Does the endpoint support PATCH, and `add/remove/replace` on which attributes? |
| **Group support** | Does it support `/Groups`, `members`, and filtering by member ID? |
| **Schema discovery** | Are `/Schemas` and `/ResourceTypes` exposed, and which extensions are supported? |
| **ServiceProviderConfig** | To what extent are PATCH, filter, bulk, and ETag advertised? |
| **Versioning** | Are ETag and conditional updates supported? |
| **Readback** | Can you `GET` User/Group back and observe actual roles? |
| **Rate limits** | Are there `429`, `Retry-After`, or per-tenant quotas? |
| **Asynchronous behavior** | When do changes actually reach the app and sessions? |
| **Permissions** | Is the connector token authorized to edit the target groups, accounts, and tenant? |
| **Error behavior** | Under what contract are path, conflict, noTarget, and validation errors returned? |

`ServiceProviderConfig` is a useful discovery source when implemented; verify **evidence from the target's API or docs**, not just the product name.

### 15.2. When a Provider Does Not Support Complex Paths

Some applications support changing `active` but do not support valuePaths like `members[value eq "..."]`. In that case:

- Never convert **remove one member** into **replace the whole group** without evaluating races and correctness.
- Use the endpoints/features officially supported by the provider.
- If reading the entire group and performing a conditional update is needed, enforce appropriate version/concurrency control.
- If safe automation is impossible, route to an owned workflow with SLAs and post-action verification.

## 16. PATCH for Joiner: Granting Access at the Right Time

Example: new employee **An** has `worker_id=W-1042` and is approved to join project P1 starting 01/12.

### 16.1. Pre-PATCH Steps

1. HRIS confirms the relationship and **effective date**.
2. Identity proofing binds the right person to the IAM identity.
3. IAM/IGA computes baseline roles and entitlements from **RBAC/ABAC**.
4. Resource owners approve additional permissions if required.
5. SCIM connector locates the exact **target user ID** and **group ID**.
6. Only once effective conditions are satisfied does it dispatch the group grant command.

### 16.2. Granting a Group with add

Connector executes:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        { "value": "target-user-1042" }
      ]
    }
  ]
}
```

Target is `PATCH /Groups/group-project-p1`. Afterward, the connector must **read back** membership and, where possible, effective entitlements in app P1.

### 16.3. Pre-Provisioning Does Not Automatically Grant Access

An account can be created before the start date, but **granting business groups early** can expose documents to someone not yet active. IAM must separate **account exists** from **access enabled** per policy and effective date.

## 17. PATCH for Mover: Adding New Permissions, Revoking Old Ones

Suppose a user transfers from project P1 to P2, and the two projects use different Groups.

**Desired state** after transfer:

- Absent from `group-project-p1` unless another valid assignment exists.
- Member of `group-project-p2` if approved and past the effective date.
- Retain still-justified baseline permissions.
- No SoD conflicts with financial/administrative permissions.

### 17.1. Two PATCH Requests on Two Resources

First, remove from P1:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-1042\"]"
    }
  ]
}
```

Sent to `PATCH /Groups/group-project-p1`.

Once P2 access request is processed per policy:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [{ "value": "target-user-1042" }]
    }
  ]
}
```

Sent to `PATCH /Groups/group-project-p2`.

**These are two separate requests**, so there is no shared atomic transaction. Track each group's outcome, enforce SoD ordering, and verify effective permissions.

### 17.2. Time-Bound Overlapping Access

If the business approves keeping P1 access for two extra days for handover, require an **approved exception, owner, and expiration date**. IAM must not indefinitely skip removing P1 simply because P2 was added.

## 18. PATCH for Leaver: Disabling and Removing Membership

Leaver is sensitive because invalid permissions must be revoked within SLA and risk bounds.

### 18.1. An Offboarding Workflow

1. Receive authoritative Leaver event from HRIS/VMS/sponsor.
2. Verify identity ID, source, effective timestamp, and remaining active relationships.
3. **Disable IdP** or block sign-in per policy.
4. PATCH SaaS account `active=false` if supported by provider.
5. PATCH groups to **remove membership** as needed without deleting shared groups.
6. Revoke directly assigned roles, local accounts, PATs/API keys, and standalone credentials within scope.
7. Handle sessions and refresh/access tokens via system-supported mechanisms.
8. Read back User/Group state and entitlements at each target.
9. Record `VERIFIED` or open exceptions per application.

### 18.2. The Active Token Problem

**SCIM PATCH is not a token revocation protocol.** Setting `active=false` or removing a Group does not alter already-issued JWTs, destroy app session cookies, or revoke OAuth refresh tokens.

For sensitive permissions, coordinate IdP, SSO, token revocation, session termination, API gateways, or authorization enforcement points. Never declare **“Leaver complete”** from a single successful PATCH.

### 18.3. When Multiple Relationships Exist

If a person ends assignment P1 yet still holds contract P2, do not blindly send `active=false` to **the shared account** while that account remains justified. Recompute permissions across **all valid relationships** before selecting actions.

## 19. Preventing Stale Events: Never Re-Grant Access After Leaver

A common bug in systems with retries:

1. Joiner sends PATCH `add member` for P1, and the connector times out.
2. HRIS emits a Leaver or hire-cancellation event.
3. IAM disables the account and revokes permissions.
4. An old worker retries the Joiner `add member`.
5. The User is **re-added to membership** after their relationship ended.

Prevention:

- Tag every task with `identity_id`, `source_event_id`, `source_version`, and `effective_at`.
- Read **current authoritative state** before retrying.
- Recompute **desired groups** from valid assignments.
- Mark stale jobs `SUPERSEDED` when no longer needed.
- Never trust queue ordering alone when target APIs process asynchronously.
- After Leaver, run final reconciliation to detect re-added memberships.

```mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS
    participant IAM as IAM / IGA
    participant Q as Provisioning Queue
    participant SCIM as SCIM Provider
    HR->>IAM: Joiner approved (version 10)
    IAM->>Q: ADD member P1, source v10
    Q->>SCIM: PATCH Group ADD
    SCIM--xQ: Timeout / unknown outcome
    HR->>IAM: Leaver / cancelled (version 11)
    IAM->>SCIM: ENSURE inactive + REMOVE memberships
    IAM->>Q: Mark grant v10 obsolete
    Q->>IAM: Retry v10?
    IAM-->>Q: SUPERSEDED, do not ADD
    IAM->>SCIM: GET User / Group to reconcile
    SCIM-->>IAM: Actual state
    IAM->>IAM: VERIFIED or alert residual access
```

## 20. Multi-Valued Attributes and Nested Groups

SCIM Groups have a `members` field, yet applications may grant access in multiple ways.

### 20.1. Direct Membership

`members` typically represents direct members of a SCIM Group. PATCH removing `members[value eq "..."]` affects only that specific relationship.

### 20.2. Nested/Dynamic Groups

Depending on the platform, access can come from:

- Nested groups, where a Group is a member of another Group.
- Dynamic groups computed from account attributes.
- Group mappings from the IdP to SaaS roles.
- Roles assigned directly in the application outside SCIM Groups.
- ABAC policies based on department, project, and tenant.
- Tokens/sessions carrying claims issued before the change.

Therefore, **a PATCH removing membership may not remove every access path**. When designing Leaver or Mover, reconciliation must inspect effective entitlements per target capabilities.

### 20.3. Be Careful with Group Ownership

A group may be managed by **SCIM client A** while the app maintains internal members or roles from another source. Never PATCH to remove out-of-scope memberships unless source policy confirms ownership. Ownership conflicts must be resolved through governance.

## 21. Account Linking, externalId, and Avoiding Misidentification

A SCIM User usually has a provider-managed `id` and may have a client-used `externalId` for object correlation. These are distinct concepts:

| Field / ID | Who Assigns or Manages? | Purpose |
|---|---|---|
| `worker_id` | HRIS/HCM | Business identifier in HR source |
| `identity_id` | IAM/IGA | Links subject and accounts |
| SCIM User `id` | Service provider | Target User resource identifier |
| `externalId` | SCIM client per mapping contract | Helps correlate resources from managing side |
| `userName` | Per provider policy and schema | Account name; mutable or recyclable |
| Email | Appropriate profile source | Contact attribute, not an immutable ID |

**Never assume `externalId` is guaranteed globally unique across all tenants by every provider**, and never merge users merely because emails match. Enforce:

- Exact tenant/environment.
- Exact User ID/Group ID.
- Clear source and history for account–identity relationships.
- Workflows for rehires, email changes, legal entity transfers, and duplicate accounts.

Without confirmed target account identity, **never send a PATCH that alters permissions**.

## 22. Security in Operating SCIM PATCH

SCIM connectors typically hold permissions to create, update, or disable many users. If compromised, they can cause over-provisioning or mass outages.

### 22.1. Protecting Connections and Credentials

- Enforce properly configured HTTPS/TLS with certificate and hostname validation.
- Use OAuth bearer tokens, mTLS, or provider-supported enterprise-approved methods.
- Store secrets in a secret manager; never place tokens in source code, tickets, queues, or logs.
- Limit tokens by appropriate **scope, tenant, permissions, and lifetime**.
- Review connector permissions periodically; never grant system-wide admin roles when managing only a subset of users/groups.

### 22.2. Preventing Mis-Targeted Operations

Before every PATCH, check:

1. **Authoritative business source** and effective time.
2. **Identity mapping** and target resource ID.
3. Authorized **tenant** and URL.
4. Whether the **operation type** is allowed for automated execution.
5. **Approvals** for sensitive grants and SoD checks.
6. **Versions** of source, policy, and resource if available.
7. **Bulk change limits** to prevent a bad rule from disabling thousands of accounts.

Never let clients supply arbitrary raw SCIM paths to alter another Group or sensitive attribute. Guard against **broken object-level authorization** at the API layer.

### 22.3. Data Minimization and Auditing

Read and modify only required attributes. Never store bearer tokens, passwords, secrets, or sensitive HR records in request logs. When debugging, use `operation_id`, allowed IDs, error codes, policy versions, and redacted outcomes.

## 23. Automated Drift Remediation with PATCH and Reconciliation

In **Account reconciliation**, IAM compares:

- **Desired state:** accounts/permissions allowed by HRIS/IGA and active exceptions.
- **Observed state:** actual User/Group/role values at the SCIM provider and application.
- **Drift:** meaningful discrepancies requiring evaluation.

Example:

```text
Desired:
  User active = false
  Membership project-p1-readers = absent

Observed:
  User active = true
  Membership project-p1-readers = present

Plan:
  PATCH /Users/{id} replace active -> false
  PATCH /Groups/{id} remove members[value eq "..."]
  GET /Users/{id}, GET /Groups/{id}
  Verify target state; review remaining tokens/roles separately
```

### 23.1. Do Not Auto-Fix Every Discrepancy

An address attribute may differ because the app owns it natively; a role might be an approved exception; an account without an HR record might be a service account. Therefore, apply auto-remediation only when:

- Source, ownership, and account mapping are certain.
- Required approvals exist.
- Policy authorizes the action.
- Other people's permissions will not be altered.
- Readback and error handling are in place.

### 23.2. Controlling Oscillation

If SCIM client A removes a user from a group while connector B continuously re-adds them, the system will **oscillate**. Investigate ownership, dynamic group rules, data sources, and sync ordering—never retry removals infinitely.

## 24. End-to-End Example: Employee Transfers Departments, Then Departs

Suppose **Linh** has `worker_id=W-1042` in HRIS, `identity_id=I-1042` in IAM, and `id=target-user-1042` in the reporting SaaS.

### Phase A — Joiner

Effective 01/12, Linh is approved to use reports for project P1. IAM:

1. Verifies identity proofing and valid employment relationship.
2. Links the SaaS account to the exact ID.
3. Checks RBAC/ABAC and P1 reader role approval.
4. Sends PATCH `add` for Linh to `group-project-p1`.
5. Reads back the group; records verified outcome.

### Phase B — Mover

Linh moves to project P2. HRIS updates assignment and effective date. IAM computes P1 access has lost justification and P2 access is approved.

- PATCH `remove` Linh specifically from Group P1.
- PATCH `add` Linh to Group P2.
- Checks SoD and limits any overlapping transition window if approved.
- Reads back memberships in both groups; checks local app permissions.

### Phase C — Leaver

Linh leaves the organization. HRIS confirms the effective timestamp. IAM:

- Disables IdP login per policy.
- Sends PATCH `active=false` to SaaS.
- Removes Group P2 membership and other groups tied to the ended relationship.
- Handles standalone sessions, tokens, and credentials via separate mechanisms.
- Reconciles effective permissions across systems.

If PATCH on Group P2 times out, IAM **does not assume failure**; it re-reads the Group. If membership remains, trigger bounded retry and alert. If already absent, target state for Group P2 can be marked achieved.

### 24.1. Illustrative Audit Outcome

```json
{
  "operation_id": "scim-leaver-I-1042-group-P2",
  "identity_id": "I-1042",
  "source_event_id": "hr-leaver-2026-0154",
  "source_version": 54,
  "target_system": "reports-saas",
  "target_tenant": "tenant-company",
  "resource_type": "Group",
  "resource_id": "group-project-p2",
  "operation": "REMOVE_MEMBER",
  "member_id": "target-user-1042",
  "state": "VERIFIED",
  "observed_member": false,
  "verified_at": "2026-12-15T09:45:00Z"
}
```

This record verifies **Group membership** only; audits of sessions/tokens and other systems must be tracked separately.

## 25. Deployment Control Table for Target Applications

Before enabling automated SCIM PATCH in production, the IAM team can establish a checklist:

| Item | Must Confirm |
|---|---|
| **API capability** | Which PATCH, Users, Groups, and valuePaths does the provider support? |
| **Identity mapping** | Are target user/group IDs and tenants accurate without relying solely on email? |
| **Schema** | Are mutable, required, multi-valued, and extension attributes clear? |
| **Permissions** | Does the connector hold appropriate least-privilege permissions? |
| **Data ownership** | Who is the source of truth for each attribute/membership? |
| **JML events** | Are `effective_at`, source versions, and event cancellation flows handled? |
| **Approvals** | Are approvals and SoD checked before adding privileged access? |
| **Concurrency** | Are version/If-Match, `412` handling, and races covered? |
| **Retries** | Are readback on timeout, backoff, budgets, and escalation implemented? |
| **Observability** | Are User/Group readbacks and effective app permissions checked? |
| **Sessions/tokens** | Is there an independent revocation channel for Leaver? |
| **Partial failures** | Does each target track separate VERIFIED/PENDING/FAILED states? |
| **Change safety** | Are dry-run, batch caps, and a kill switch available? |
| **Audit/privacy** | Are logs free of bearer tokens and unnecessary PII? |

## 26. Critical Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| `replace active=false` on valid User | Account transitions to target state; readback passes |
| `add members` to Group in right tenant | Only approved user added; existing members preserved |
| `remove members[value eq "..."]` | Only exact member removed; remaining members untouched |
| Replace `name.familyName` | Attribute updated per schema; unrelated fields untouched |
| Replace `emails[type eq "work"].value` | Exact work element updated when supported by provider |
| Accidental `remove "members"` | Blocked by plan guard due to group-wide impact |
| Missing `schemas` or invalid PatchOp URN | Provider returns appropriate validation error |
| `op` outside add/remove/replace | Request rejected |
| Unsupported path or invalid syntax | No unintended resource modification |
| Writing readOnly/immutable attribute violating policy | Operation rejected per schema |
| Multiple operations, one fails | Request leaves no partial update per SCIM atomicity |
| `If-Match` stale version | No overwrite; client re-reads and recomputes diff |
| SCIM Group lacks PATCH/valuePath support | Connector switches to supported path or opens exception |
| Timeout after `add` when user already member | Readback detects presence; no duplicate side effects |
| Timeout after `remove` when user already absent | Readback confirms desired state achieved |
| `429` with `Retry-After` | Bounded retry honoring rate limit |
| `403` due to missing connector rights | No infinite retry or arbitrary privilege escalation |
| Old Joiner retries after Leaver | Does not re-grant group; job marked superseded |
| Mover with two valid assignments | Removes only permissions lacking any remaining basis |
| App retains direct role after group removal | Do not mark all entitlement revocation complete |
| `active=false` yet app session remains | Continue handling sessions/tokens per policy and target capabilities |
| Duplicate `externalId` or email change | Never auto-link wrong user |
| Service account lacks HR record | Check service catalog/CMDB; do not auto-disable |
| Two connectors managing same group | Detect oscillation and ownership conflict |
| SCIM PATCH log contains bearer token | Redact and audit log access permissions |
| App processes updates asynchronously | Wait/poll readback; do not declare VERIFIED prematurely |

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “PATCH lets you edit any field in User” | Only fields/paths permitted by schema and provider |
| “PATCH is like PUT with a smaller payload” | PATCH carries an operation list with partial-update semantics |
| “`remove members` deletes only one person” | Path `members` targets the entire membership attribute; use valuePath to select one person |
| “Having PATCH means every app supports Group membership” | Check provider-specific capabilities |
| “One multi-operation PATCH atomically updates all systems” | Atomicity applies only to one request on one resource |
| “Receiving HTTP 200 means tokens are revoked” | SCIM does not automatically manage all sessions/tokens |
| “Adding a group automatically grants valid permissions” | Requires role mapping, approvals, RBAC/ABAC, and SoD |
| “Removing a SCIM group removes all permissions” | Direct roles, nested/dynamic groups, or old sessions may remain |
| “Retrying PATCH is always safe” | Events may be stale, timeouts ambiguous, and providers behave differently |
| “Email or userName is an immutable key” | Use target IDs and trusted identity links |
| “`externalId` is guaranteed globally unique by every SaaS” | Not by default; define scope/mapping contract |
| “Leaver only needs `active=false`” | Also address IdP, SSO, sessions, tokens, credentials, and non-SCIM permissions |
| “PATCH fixes HRIS source errors” | PATCH fixes target state; authoritative sources must be fixed separately |

## 28. Principles to Remember

**SCIM PATCH is the mechanism to partially update Users/Groups via `add`, `remove`, and `replace` operations**, especially valuable when adjusting attributes and memberships in IAM systems.

To use it properly:

1. **Understand the model:** PATCH modifies SCIM resources; it does not replace authorization decisions, identity proofing, MFA, or SSO.
2. **Use exact syntax:** `PatchOp` `schemas`, `Operations` list, `op`, `path`, and `value` per schema.
3. **Target the narrowest scope:** when removing one member, use a member-selecting filter instead of clearing the entire Group attribute.
4. **Distinguish add/remove/replace:** update values per each operation's semantics; never treat them as interchangeable.
5. **Respect atomicity boundaries:** multiple operations in one PATCH execute in order and atomically; other requests and apps are outside that transaction.
6. **Inspect providers:** support for Users/Groups, PATCH, valuePath, ETag, and schema details varies.
7. **Protect concurrency and retries:** source versions, If-Match when supported, idempotency, and post-timeout readback.
8. **Apply JML properly:** Joiner grants approved access; Mover both grants and revokes; Leaver disables/revokes and checks tokens/sessions separately.
9. **Never re-grant stale permissions:** every retry must consult the latest desired state, especially once Leaver is effective.
10. **Keep connectors secure:** TLS, least privilege, tenant/account mapping, injection prevention, and redacted logs.
11. **Verify effective permissions:** `GET` back User/Group and reconcile app roles/local entitlements/sessions.
12. **Record complete evidence:** separate SENT/APPLIED/VERIFIED, track errors, exceptions, and residual access.

**Conclusion:** the value of SCIM PATCH lies in **precisely modifying only the needed portion of an account or group**, yet IAM security is achieved only when that operation stems from valid sources and policies, is guarded against concurrency/retry bugs, and **is verified against actual permission state** after every Joiner–Mover–Leaver event.

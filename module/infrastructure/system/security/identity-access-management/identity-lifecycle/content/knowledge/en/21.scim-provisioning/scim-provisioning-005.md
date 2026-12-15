# Update Operation in SCIM Provisioning

An **update operation** updates an existing resource on a target system through **System for Cross-domain Identity Management (SCIM)**. In SCIM 2.0, a client can use **HTTP PUT** to send an updated resource representation or **HTTP PATCH** to selectively modify attributes. Typical resources are `User` and `Group`, though SCIM also allows extending schemas and resource types depending on implementation capabilities.

In **Identity and Access Management (IAM)** lifecycle governance, update operations help bring target systems to the **desired state** following **Joiner–Mover–Leaver (JML)** events: updating a name/department, changing groups, updating manager information, or setting `active=false` to disable an account on Leaver. However, **a SCIM update is not an SSO sign-in operation**, does not automatically revoke all sessions/tokens, and does not by itself guarantee that **RBAC/ABAC** permissions in the application are actually correct.

## 1. Role of Updates in SCIM

SCIM defines an HTTP-based resource lifecycle management protocol and a schema-backed data model. In a typical integration, the **SCIM client** is the IAM/IdP/connector component sending requests; the **SCIM service provider** is the target application receiving, validating, and updating the resource.

| Activity | Illustrative HTTP and URI | Goal |
| --- | --- | --- |
| Create user | `POST /scim/v2/Users` | Provision a new account |
| Read a user | `GET /scim/v2/Users/{id}` | Observe actual state |
| Full update | `PUT /scim/v2/Users/{id}` | Modify the resource according to the sent representation |
| Partial update | `PATCH /scim/v2/Users/{id}` | Add, replace, or remove specified attributes |
| Delete resource | `DELETE /scim/v2/Users/{id}` | Delete according to the service provider's contract |
| Update group | `PATCH /scim/v2/Groups/{id}` | Add or remove group members |

The URIs above are examples; the actual base path depends on the provider. When designing an integration, distinguish the **SCIM resource ID** managed by the service provider from the **`externalId`** supplied by the client to support correlation. **Do not use email as the sole unique key** because email addresses can change or be recycled.

## 2. PUT vs. PATCH: Differing in Scope of Change

| Criterion | PUT | PATCH |
| --- | --- | --- |
| Intent | Replace/update resource state via a full representation per contract | Apply explicitly described changes |
| Body | Resource object following the SCIM schema | PatchOp with a list of operations |
| Risk | Omitting attributes in the body may cause loss of writable data | Choosing the wrong `path` may modify the wrong attribute/element |
| Best fit | Syncing a client-managed attribute set when schema and replace rules are well understood | Adjusting `active`, `department`, groups, or specific multi-valued elements |
| Consistency | Should coordinate with version/ETag when supported | Same; requires conflict handling and readback |
| Support | Depends on resource type configuration and provider | Depends on `patch.supported` and implementation details |

With **SCIM PUT**, do not blindly apply the intuition that every omitted field is deleted. Attribute behavior is also governed by **mutability** constraints, `readOnly` attributes, default values, provider specifics, and protocol rules. Before replacing a resource, understand the schema and integration contract; do not send a PUT missing application data if there is a risk of overwriting attributes the client does not actually own.

**PATCH** is usually better suited for narrow lifecycle updates. Even so, providers may only support a subset of `path` expressions or group operations; read the documentation and verify the outcome.

## 3. SCIM PATCH Structure

Under SCIM 2.0 (RFC 7644), a PATCH request uses the `application/scim+json` media type, the `PatchOp` schema, and an `Operations` field containing one or more operations.

```http
PATCH /scim/v2/Users/2819c223-7f76-453a-919d-413861904646 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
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

**This is an illustrative request only**; do not use real tokens in examples. The account in the body is updated via the **resource ID in the URL**; `active=false` signals deactivation under the SCIM User state when supported and enforced properly by the provider. It **does not immediately guarantee** that all SSO sessions, access tokens, or standalone credentials are revoked.

Attributes of each operation:

- `op`: operation type, one of `add`, `replace`, `remove`.
- `path`: attribute path or multi-valued element filter; may be omitted in cases where `add`/`replace` acts on a set of resource attributes.
- `value`: value used when adding or replacing; `remove` typically does not require `value`.

Operation names are case-insensitive under SCIM rules. When a request has multiple operations, the service provider must apply them in order and treat the PATCH request **atomically**: if one operation fails, partial updates must not be persisted as if the entire request succeeded.

## 4. The Three Operations: add, replace, remove

### 4.1. `add`: Adding Attributes or Values

Example adding a member to a group:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        {"value": "user-782", "display": "Lan Nguyen"}
      ]
    }
  ]
}
```

When updating a **Group**, `members[].value` references the member ID as managed by the provider. Do not assume SCIM will immediately update every role in the application; a group may only serve as input data for the application to compute permissions.

For multi-valued attributes, `add` must follow SCIM rules for adding elements and avoiding duplicates as controlled by the provider. The client should test repeating requests in a test environment to ensure the connector does not produce unexpected results on retry.

### 4.2. `replace`: Replacing Values

Example after a **Mover** event, where IAM updates `department` in the enterprise extension:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:department",
      "value": "Analytics"
    }
  ]
}
```

Extension paths must use the exact URN and attribute in a supported schema. If the provider does not declare the enterprise extension or does not allow writing `department`, do not assume the request will succeed. Regarding **attribute mutability**, `readOnly` attributes cannot be arbitrarily modified, and `immutable` attributes carry specific constraints.

### 4.3. `remove`: Removing Values or Elements

Example removing a specific user from a group using a SCIM filter in `path`:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"user-782\"]"
    }
  ]
}
```

In some systems, support for **filtered paths** is limited. Verify whether the provider supports this expression and confirm that **the user has left the group** afterward. Do not run `remove` on the entire `members` attribute if the goal is only to remove one member: doing so can strip permissions from everyone in the group.

## 5. Multi-Attribute Update Scenarios

A single PATCH request can contain multiple operations executed sequentially, such as changing department and job title:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:department",
      "value": "Customer Success"
    },
    {
      "op": "replace",
      "path": "title",
      "value": "Support Specialist"
    }
  ]
}
```

**Do not equate updating an attribute with granting or removing a role.** An application may use SCIM groups, separate role mappings, or **ABAC** evaluating `department`. Therefore, after PATCH, verify the **effective permission state**, not just read back the `department` field.

If one operation in a request is invalid, the service provider must report an error per the protocol and must not persist partial success for the remaining operations. Even so, multiple independent HTTP PATCH requests within a workflow **do not form a distributed transaction**; if cross-application consistency is needed, IAM must design compensation, retry, and reconciliation.

## 6. Reading Capabilities and Schemas Before Updating

SCIM provides capability discovery resources, including **ServiceProviderConfig**, **ResourceTypes**, and **Schemas**.

| Configuration | Purpose |
| --- | --- |
| `/ServiceProviderConfig` | Check support for PATCH, bulk, filter, etag, and related settings |
| `/ResourceTypes` | Identify `User`, `Group` resource types, and extension schemas |
| `/Schemas` | Understand attributes, data types, `mutability`, `returned`, `required`, and constraints |
| Provider documentation | Identify implementation limits beyond basic descriptions |

For example, a capability response might indicate `patch.supported=true`, yet **does not prove** the provider supports every filtered path or every extension. The client must test against a test resource and manage version differences.

In particular, **`id`** is an identifier assigned by the service provider and must not be modified via updates; **`externalId`** is a client-supplied identifier whose mapping must be governed and kept free of duplicates. Metadata attributes such as `meta.version` or `meta.lastModified` are maintained by the provider, not fields for the client to overwrite to make reports look clean.

## 7. Versions, ETag, and Avoiding Concurrent Overwrites

When multiple systems update the same resource, a **lost update** can occur: client A reads an old state, client B makes a change first, and client A writes later, accidentally erasing B's update.

A provider that supports versioning may supply an **ETag** via headers and/or `meta.version`. The client can use an `If-Match` condition to update only when the version still matches:

```http
PATCH /scim/v2/Users/user-782 HTTP/1.1
If-Match: W/"v17"
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "title", "value": "Senior Analyst"}
  ]
}
```

ETag and `W/"v17"` are illustrative only. The target system decides whether ETag/conditional updates are supported, along with the value format and conflict status code. Upon receiving **412 Precondition Failed**, the client should re-read the resource, recompute the desired state, and resolve the conflict instead of looping endlessly with the same stale request.

**PATCH does not automatically eliminate all race conditions.** Concurrent updates still require coordinating attribute ownership, versioning, and reconciliation.

## 8. Handling Responses, Retries, and Errors

A successful update may return **200 OK** with a resource body or **204 No Content**, depending on the operation and protocol rules/implementation. The client must handle responses according to the contract rather than assuming a JSON body is always present.

| Code/Status | Common Meaning | Handling |
| --- | --- | --- |
| `200` / `204` | Request accepted/processed successfully | Readback per IAM verification requirements |
| `400` | Invalid payload or PATCH expression | Check path, schema, mutability, and SCIM error response |
| `401` / `403` | Unauthenticated or lacking permission to call SCIM API | Check connector credentials, scopes, and authorization |
| `404` | Resource ID does not exist or cannot be found | Reconcile mapping; avoid accidentally creating an account |
| `409` | Conflict under uniqueness/state rules | Inspect detailed error code and resolve data issue |
| `412` | Version condition mismatch | Re-read and recompute changes |
| `429` | Rate limit (if enforced by provider) | Back off per guidance; do not create retry storms |
| `5xx` / timeout | System error or unclear whether request was applied | Check target state before retrying |

A timeout can occur **after the provider has applied the update but before the client receives the response**. Thus, retries must be designed safely around operation idempotency and observed state. In particular, a PATCH `add` on a multi-valued attribute should be reconciled before resending.

A reliable flow:

```mermaid
flowchart TD
    A[JML event / policy change] --> B[Compute desired state]
    B --> C[Read target account and version]
    C --> D[Compare observed vs. desired]
    D --> E{Drift detected?}
    E -->|No| F[Record reconciliation result]
    E -->|Yes| G[Build schema-compliant PUT/PATCH]
    G --> H[Send update with concurrency guard if supported]
    H --> I{Clear outcome?}
    I -->|No| C
    I -->|Yes| J[Readback from target]
    J --> D
```

This flow needs loop limits, classification of non-retryable errors, and alerts when deadlines are exceeded. Every iteration should carry a correlation ID and a trail explaining **why** the resource was updated.

## 9. Update Operations in Joiner–Mover–Leaver

### Joiner: Completing Details After Provisioning

A newly created account may need `title`, `department`, `manager`, or groups populated after HR/policy data is finalized. Update operations allow syncing these attributes without deleting and recreating the user.

Note: **creating an account before the start date does not mean sign-in is permitted before the effective date**. IAM must coordinate the `active` status and application permissions under the Joiner policy.

### Mover: Updating Groups, Titles, and Permissions

For example, Ha transfers from Finance to Analytics. IAM recomputes the desired state: remove the `invoice-approver` role, add `analytics-reader`, and change `department`. One PATCH on the User can update `department`, while other PATCHes on Groups update membership.

If the ERP application still has an `invoice-approver` permission **assigned directly via its internal UI**, updating the SCIM Group is not enough. You must read effective entitlements in the ERP and remove it through the mechanism supported by the application.

**Mover must not merely add new permissions.** Prioritize detecting residual old permissions and verifying that new permissions match the right project/data scope under RBAC/ABAC.

### Leaver: Setting Inactive Status

When an employee leaves, a SCIM client may send a PATCH `replace active=false` or an equivalent update per the contract. The goal is to prevent the target account from continuing to be used after termination.

However, distinguish carefully:

- **SCIM account `active=false`**: account status in the SCIM model; actual enforcement depends on the provider.
- **IdP disable**: typically blocks new sign-ins through the IdP.
- **Application sessions**: may persist independently of IdP or SCIM state.
- **Refresh/access tokens**: have their own revocation policies and lifetimes.
- **Roles, ACLs, API keys**: may need to be deprovisioned or revoked via separate APIs.

**Do not mark a Leaver as complete merely because SCIM returned 200/204.** Re-read the account at the target and, where appropriate, verify that the departed user cannot perform actions against policy.

## 10. IdP, SSO, and SCIM Updates Are Not a Single Operation

| Component | Job | What It Does Not Guarantee |
| --- | --- | --- |
| **IdP** | Authentication, MFA, sign-in state | Does not change all local roles in applications |
| **SSO/OIDC/SAML** | Delivers authentication results to RP/SP | Does not create/revoke target accounts in all cases |
| **SCIM UPDATE** | Syncs user/group state and attributes | Does not automatically revoke all sessions/tokens |
| **RBAC/ABAC** | Defines action permissions and data scope | Does not replace identity verification |
| **IAM/IGA** | Computes desired state, approvals, reconciliation, and JML handling | Has no proof of completion without readback |

For example, the IdP sends a SCIM PATCH removing the `finance` group, yet the CRM has already issued a session cookie with the old group claims. If the CRM relies on cached data without checking permission changes, the user can still view old data for a period of time. The solution must combine **updates, access-time authorization checks, and session management**.

## 11. Attribute Ownership and Source of Truth

A syntactically valid update can still be wrong for the business. For example:
- HRIS is authoritative for `department`, `manager`, and employment status.
- IAM/IGA computes roles based on policy and time-bound approvals.
- Target applications manage certain local attributes such as preferences, local settings, or permissions granted by data owners.
- A workload catalog manages service account owners, rather than HRIS managing every non-human account.

If a SCIM client overwrites application-managed attributes, users can lose settings or business permissions. Establish an **attribute ownership matrix**: which source may modify which field, sync frequency, exception conditions, and how conflicts between two sources are resolved.

Do not use `replace` on a multi-valued attribute if the intent is only to update a single element without understanding the impact on the remaining values.

## 12. Service Accounts and Workload Identities

Some applications allow managing technical accounts via SCIM, but you should not assume every workload uses the User schema or follows HR logic. These accounts need their own **owner, environment, consuming application, API permissions, credential lifecycle, and expiration date**.

When the human owner of a workload changes roles or leaves, IAM can update the owner, administrative group, or entitlements of the technical account. **Do not immediately delete a running service account** just because its creator became a Leaver. Verify dependencies, transfer ownership, rotate exposed/risky secrets, and revoke associated personal permissions.

SCIM PATCH does not replace secret, private key, or token rotation. Credential operations must use platform-specific mechanisms and leave an appropriate audit trail.

## 13. Securing the SCIM Update API

The SCIM API can alter access on a broad scale and must be treated as a **sensitive administrative API**.

Key controls:

1. Use **HTTPS/TLS** and strong client authentication, typically via scoped, time-bound tokens.
2. Enforce **least privilege** for the connector: do not allow modifying all resources if it only manages a subset of accounts.
3. Enforce **tenant isolation** and authorization to modify the right resource, preventing a tenant A client from updating tenant B users.
4. Reject paths/attributes outside the schema or attempts to bypass mutability constraints.
5. Apply rate limiting, backoff retries, error monitoring, and detection of anomalous bulk updates.
6. Protect provisioning credentials in a vault/secret manager; never put access tokens in logs or tickets.
7. Audit which actor/connector updated which resource, before/after values, JML reason, and readback results.
8. For broad deletions or permission removals, require approval policies and appropriate recoverability.

**A SCIM API must not trust `userName` or `externalId` from the client to bypass access checks.** The provider must identify the resource by ID/path and validate the caller's administrative scope.

## 14. Implementation and Testing Checklist

| Check | Expected Outcome |
| --- | --- |
| PATCH support per ServiceProviderConfig | Client knows actual capabilities |
| PUT/PATCH respects schema and mutability | Does not modify `readOnly`/`id` |
| PATCH `replace active=false` | Target account disabled per policy |
| PATCH changing department | Attribute accurate and reflected in appropriate policy |
| PATCH adding/removing membership | Does not affect other members |
| Multiple operations, one fails | No partial update persisted |
| ETag/If-Match when supported | Does not overwrite concurrent changes |
| Timeout/retry | No unexpected duplicate permissions or values |
| Invalid tenant and credentials | Rejected with no data leakage |
| Leaver with existing session | No unauthorized actions after supplemental controls |
| Reconciliation after Mover | Old permissions gone, new permissions properly scoped |

An important test is sending `remove members[value eq "..."]` for **one** member and verifying that other members are **not deleted**. Another test is changing a group in SCIM and then checking actual entitlements in the application, because a group attribute update can succeed while the application's role mapping remains broken.

## 15. Self-Check Questions

**Scenario A:** You need to change one person's `department`, while other attributes are managed by the application. Should you consider PUT or PATCH? **PATCH** is usually more appropriate because it limits which fields change, though you must still verify schema and provider support.

**Scenario B:** You want to remove one user from a Group, but send `remove path=members`. What is the risk? **It can delete the entire membership.** Use a filtered path targeting the exact element when supported, followed by readback.

**Scenario C:** PATCH `active=false` succeeds, yet an old access token can still call the API. Is the Leaver complete? **No.** A SCIM update does not by itself resolve tokens and sessions.

**Scenario D:** The client receives 412 after using `If-Match`. Should it immediately retry with the same ETag? **No.** Re-read the resource and resolve the conflict/version.

**Scenario E:** The client times out while adding a group member. Should it send `add` infinitely? **No.** Check the state first and apply bounded retries appropriately.

## Key Takeaways

**Update operations in SCIM** allow IAM to synchronize existing accounts and groups via **PUT** or **PATCH**; PATCH provides three operations—**add, replace, remove**—on schema-defined attributes. Safe updates require understanding **mutability, resource IDs, filtered paths, ETag/versioning, retries, atomicity, and readback**. In **Joiner–Mover–Leaver**, SCIM works alongside **IdP/SSO, RBAC/ABAC, service identity management, and audit**, but does not by itself revoke all sessions/tokens or prove target permissions are accurate without reconciliation.

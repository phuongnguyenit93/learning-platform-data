# SCIM and Version-Specific User and Group Synchronization Capabilities

A centralized login system needs to know which accounts are created, who changed departments, who recently left the organization, and whose group memberships changed. When these updates are performed only manually across individual systems, data drifts out of sync and permissions can persist longer than actually needed.

**SCIM — System for Cross-domain Identity Management** standardizes an interface for managing identity data, especially users and groups. In Keycloak, distinguish the SCIM standard from the specific capabilities of the running version: which endpoints exist, which operations are supported, which system acts as client, and which is the authoritative source of data.

This lesson focuses on provisioning, synchronization, and permission revocation across the account lifecycle. Applications integrating with Keycloak may use any programming platform.

## 1. What Problem Does SCIM Solve?

SCIM defines an identity schema along with an HTTP protocol for exchanging and managing resources. The two core resource types are **User** and **Group**. The schema is specified in [RFC 7643](https://www.rfc-editor.org/rfc/rfc7643.html); the protocol is specified in [RFC 7644](https://www.rfc-editor.org/rfc/rfc7644.html).

A deployment model:

```text
HR lifecycle source or identity governance platform
                         │
                         │ SCIM client performs provisioning
                         ▼
                  SCIM service provider
                         │
                         ▼
                  Target users and groups
```

The HR source does not necessarily call SCIM directly. An identity governance platform or connector may ingest HR data, apply policies, and then call the target API.

SCIM provides a mechanism to exchange data. It does not determine on its own which employee should hold which permissions, which group maps to which role, or when an account must be locked immediately. Those decisions belong to policy and operational procedures.

## 2. Distinguishing SCIM, Federation, and Federated Login

| Mechanism | Primary purpose | Typical question |
|---|---|---|
| SCIM provisioning | Create, update, deactivate, or delete identity data via API per supported capability | Do target accounts and group memberships reflect the source? |
| User federation such as LDAP | Connects and interacts with external user stores per configuration | From which source does Keycloak look up and authenticate users? |
| OIDC/SAML identity brokering | Delegates authentication to an external IdP and processes returned identity | Which provider did the user sign in with? |
| Admin REST API | Administers resources through Keycloak's proprietary interface | Which administrative operations do automation tools perform? |

Successful login through an IdP does not prove a terminated employee's account has been disabled in every system. Similarly, provisioning an account does not automatically prove the user has a password, MFA, and a working login flow.

Mechanisms can coexist, but ownership must be cleanly assigned. If both LDAP and SCIM are allowed to overwrite the same attribute without rules, values can ping-pong back and forth.

## 3. Keycloak Support Varies by Version

### 3.1. Do Not Apply an Old Conclusion to Every Version

Keycloak 26.8.0 announced the SCIM API moving from preview to supported for managing users and groups in a realm. The release also noted improvements around multi-valued attributes, User Profile permissions, and searching under fine-grained admin permissions. This information should not be back-applied to older versions. [Keycloak 26.8.0 Release Notes](https://www.keycloak.org/2026/10/keycloak-2680-released).

When assessing an environment, record completely:

- Running Keycloak version and distribution.
- Whether SCIM is the built-in API, a preview feature in that version, or a third-party extension.
- How the mechanism is enabled at server and realm levels.
- Provisioning direction: external system pushing into Keycloak or Keycloak pushing to external systems.
- Limits on schemas, filters, pagination, permissions, and user sources.

Do not assume having a SCIM service provider implies a complete outbound provisioning engine as well. Both roles must be verified separately.

### 3.2. Pre-Integration Capability Matrix

| Capability | What to confirm on the version/provider |
|---|---|
| Users | Create, read, full replace, PATCH, delete, and deactivate |
| Groups | Create, read, update, delete, and membership changes |
| Discovery | Schemas, resource types, and capability metadata |
| Filter | Operators, attributes, compound expressions, and practical limits |
| Pagination | Parameters, max page size, and behavior while data changes |
| Extensions | Enterprise User and required custom attributes |
| External stores | Reading/writing federated users and corresponding limits |
| Permissions | Authorization per operation, resource, and tenant |
| Concurrency | ETag/version or overwrite-prevention mechanisms if present |
| Bulk/incremental sync | Whether genuinely supported, never inferred from spec names |
| Auditing | Which events are logged and whether the connector is identified |

An endpoint returning responses does not prove connector compatibility. Two parties can differ on filters the connector sends, PATCH formats, or required attributes.

### 3.3. When Using Extensions

For third-party SCIM extensions, evaluate version compatibility, attribute mapping, required admin permissions, support lifecycle, and error behavior. Never treat capabilities of an external provider as commitments of built-in Keycloak.

When migrating from an extension to the built-in API, prepare an identifier and reconciliation plan. If the new target generates different IDs, a connector might interpret every account as new and create duplicates or issue wrong deletions.

## 4. Built-In SCIM API: Enabling and Scoping Permissions Properly

Current Keycloak documentation describes the per-realm API at `/realms/<realm>/scim/v2`, with discovery, `/Users`, and `/Groups` endpoints. SCIM must be enabled for the realm once server capability is ready. Access uses an appropriate client, token, and required admin permissions; documentation also specifies the audience for the SCIM API. [Managing Users and Groups via SCIM](https://www.keycloak.org/docs/latest/server_admin/#_scim).

When applying, consult the guide for your exact running version. Never grant platform-wide super-admin privileges just so a connector can search or update a subset of users when narrower scoping mechanisms exist.

A sensible rollout sequence:

1. Create a dedicated client identity for the connector and manage credentials in a secrets vault.
2. Define required operations: read-only, create/update users, group management, or full lifecycle.
3. Configure matching permissions and token scopes, verifying with allow and deny test cases.
4. Confirm public URL, audience, and proxy path for the environment.
5. Enable and verify discovery under required permissions.
6. Create a test resource and read back its state.

Never put client secrets or access tokens into shared configuration files, command history, or HTTP logs. A connector often holds high-impact authority over account lifecycles, making it a sensitive component in its own right.

## 5. Data Model and Identity Mapping

### 5.1. Distinguishing `id`, `externalId`, and `userName`

| Attribute | Conceptual role | Notes |
|---|---|---|
| `id` | Resource identifier assigned by the service provider | Do not set it to email or assume it equals an ID in another system |
| `externalId` | Reference from the provisioning client side | Needs an explicit source namespace; not globally unique by default |
| `userName` | Username per schema and policy | Can change; collisions must be handled |
| `active` | Account administrative status as interpreted by the provider | Verify how it maps to login capability and permissions |
| `emails` | Multi-valued email attribute per schema | Do not use email as sole proof of identity linking |
| Group `members` | Group membership relationships | Must use exact provider identifiers and supported operations |

Core attributes and schema rules belong to [SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643.html). The deployment contract must specify how they map to Keycloak data.

A synchronization link table might use:

```text
(source_system, source_subject_id, target_realm)
    → target_scim_user_id
```

This table lets repeated operations update the right account even when email or username changes. Protect it as identity data and maintain a recovery strategy consistent with target state.

### 5.2. Custom Attributes Do Not Automatically Share Meaning

Fields such as department, employee ID, tenant, or business unit need a contract covering name, type, cardinality, nullability, and edit permissions. Supporting an extension schema does not mean every internal attribute should be exposed or writable by the connector.

In particular, attributes affecting permissions must come from a trusted source. Never let a self-service profile source arbitrarily set attributes that mappers or APIs treat as administrative rights.

### 5.3. Passwords and MFA Are a Separate Concern

Synchronizing profiles and groups does not equate to synchronizing all credentials. Do not assume hashed passwords, passkeys, TOTP, or MFA states can be transferred via SCIM in the same way.

Identify the actual authentication method: whether users sign in via an external IdP, a federation source, or credentials stored in Keycloak. Any credential schema fields or operations supported by a provider must be evaluated separately; never read or write secrets just to check whether a user exists.

## 6. Establishing Authoritative Data Sources

### 6.1. Attribute-Level Ownership

Example policy:

| Data | Authoritative source | What may other targets do? |
|---|---|---|
| Employee ID and employment status | HR / identity governance system | Read and apply changes |
| Display name | Per organizational policy | May allow local edits if defined |
| Business groups | Approved provisioning source | Do not automatically derive admin rights from group names |
| Platform admin roles | Dedicated governance workflow | Routine connectors do not self-grant |
| MFA and account recovery | Authentication system per design | Not overwritten by out-of-scope profile sync |

Ownership must cover deleted or empty values. If the source removes an attribute, should the target keep it, clear it, or apply a default? Never leave this to chance based on how requests happen to be built.

### 6.2. One-Way or Two-Way?

One-way synchronization makes accountability clearer: the source decides, and the connector delivers the desired state to the target. Two-way synchronization adds conflict detection, loop prevention, and concurrent-change resolution rules.

"Latest value wins" is meaningful only when timestamps, trusted sources, and processing order are well defined. For account locking or permission revocation, a stale profile update arriving late must never accidentally reactivate an account.

## 7. Joiner, Mover, Leaver Lifecycle

### 7.1. Joiner: Creating a New User

The workflow should:

1. Validate source data and stable identifiers.
2. Look up existing links per supported rules.
3. Create the account if absent, recording the target ID.
4. Assign minimal approved groups.
5. Prepare activation/login and MFA per design.
6. Read back, reconcile state, and test a representative flow.

Never auto-merge accounts merely because they share an email address. On collision, route to an exception workflow with clear ownership instead of granting permissions to the "closest-looking" account.

### 7.2. Mover: Changing Departments or Roles

Group changes must cover both additions and removals. Adding new groups without revoking old ones leads to permission accumulation.

If operation order matters, decide whether holding both groups briefly during transition is allowed. If not, design an appropriate workflow and verify final state rather than assuming multiple SCIM requests form a single atomic transaction.

Effective permissions can come from nested groups, composite roles, direct assignments, and mappers. Removing one group alone does not prove every permission path has been removed.

### 7.3. Leaver: Deactivation and Access Revocation

Departing accounts require a clear, time-bounded workflow:

```text
Source confirms termination or emergency lock
→ connector applies status at target
→ reconcile groups/permissions per policy
→ handle sessions and tokens as required
→ verify new logins and resource access are blocked
→ record completion evidence
```

`active=false` must be verified against the provider: which state it maps to, how it affects new logins, and what impact it has on existing sessions. Do not assume a single PATCH makes every API immediately reject previously issued access tokens.

Deleting an account and deactivating it are two different operations. Policy must weigh application data links, auditing, recoverability, and organizational retention duties. Never use bulk deletion as a fix for a source feed temporarily missing records.

## 8. Protocol Examples with Dummy Data

The requests below illustrate SCIM 2.0 conceptually. Base URL, extension schemas, permissions, and supported operations must be checked against the actual provider.

### 8.1. Creating an Account

```http
POST /realms/workforce/scim/v2/Users HTTP/1.1
Host: login.example.test
Authorization: Bearer <PROVISIONING_ACCESS_TOKEN>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "hr-employee-1042",
  "userName": "employee1042",
  "active": true,
  "name": {
    "givenName": "Lan",
    "familyName": "Nguyen"
  },
  "emails": [
    {"value": "lan1042@example.test", "type": "work", "primary": true}
  ]
}
```

Save the ID returned by the target and verify the resource was created accurately. Do not treat the request payload as proof that all fields were accepted and stored intact.

### 8.2. Deactivating Based on Source Status

```http
PATCH /realms/workforce/scim/v2/Users/<TARGET_USER_ID> HTTP/1.1
Host: login.example.test
Authorization: Bearer <PROVISIONING_ACCESS_TOKEN>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

Afterward, read back the status and run appropriate access verification. Do not log authentication headers or sensitive requests to prove the job ran.

### 8.3. Choosing PUT and PATCH Deliberately

SCIM uses PUT for full resource replacement and PATCH for partial updates when supported. PATCH defines operations such as add, remove, or replace according to SCIM rules; do not treat it as arbitrary JSON Patch. [SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644.html).

In particular, a connector sending PUT with a partial set of fields may unintentionally alter or drop data under replacement semantics. Know which fields the connector owns and test against resources carrying attributes outside that set.

## 9. Group Synchronization and Permission Impact

### 9.1. Groups Are Not Automatically Equivalent to Roles

SCIM standardizes groups and memberships; how Keycloak groups attach to roles or emit claims into tokens is a separate configuration. Never map group names into special privileges without an approved policy table.

Example:

| Source group | Target group | Expected effective permissions |
|---|---|---|
| hr-sales | workforce/sales | Defined sales business permissions |
| hr-sales-leads | workforce/sales-leads | Additional approval permissions within allowed scope |
| hr-platform-admins | Not auto-transferred | Administrative permissions granted via separate workflow |

Test users being added, removed, and moved between groups, including cases where direct roles or other inherited relationships remain.

### 9.2. Group Identifiers and Membership

Use stable IDs in the link table rather than display names alone. When a group is renamed, the connector should update the existing group instead of creating a new group while leaving old permissions behind.

Check nested-group support, multi-group membership, and provider limits. Do not assume that because the schema allows a relationship, Keycloak or your connector fully implements it.

### 9.3. Protecting Sensitive Groups

Groups carrying administrative rights or belonging to special models require dedicated boundaries. Current APIs may enforce protections or restrictions on certain resources; integrations must verify actual behavior rather than endlessly retrying permission errors.

A request rejected by resource protection should never be "fixed" by granting the connector full permissions or switching to direct database edits.

## 10. Retries, Ordering, and Reconciliation

### 10.1. Do Not Treat POST as Automatically Safe to Repeat

If an account creation request times out, the target may have already created the account without the connector receiving the response. Retrying immediately can cause conflicts or duplicates depending on data and provider.

Implement lookup/reconciliation by source identifier and link table, clear conflict handling, and job state tracking. Never conclude "no 2xx received" guarantees no change occurred.

### 10.2. Handling Errors by Category

| Error category | Handling approach |
|---|---|
| Network loss/timeout/transient error | Bounded retries with backoff, then reconcile state |
| Invalid data | Fix data/schema; do not retry infinitely |
| Identifier collision | Investigate mapping; never auto-merge accounts |
| Insufficient permission or invalid token | Check credentials, permissions, audience, and configuration |
| Resource no longer exists | Reconcile source/target and decide whether to recreate or end link |
| Unsupported operation | Adapt integration to capabilities; avoid risky workarounds |

Always read SCIM responses and provider docs in context. HTTP status codes help classify errors, not replace actual state inspection.

### 10.3. Periodic Reconciliation Remains Necessary

An event feed can drop messages, process out of order, or suffer prolonged failures. Periodically compare desired state against target state, especially locked accounts and revoked permissions.

Pagination must traverse the entire result set per server capabilities. Never fetch only the first page and treat it as complete. If data changes while scanning, design reconciliation to avoid misses or wrongful deletions.

Incremental sync using timestamps, filters, or change feeds must be genuinely supported by the provider. Do not assume every server provides a tombstone feed for deleted accounts or accepts arbitrary `meta.lastModified` filters.

### 10.4. Guarding Against Unintended Mass Impact

Operational safety thresholds can include: abnormal counts of deactivations/deletions, empty source feeds, or error rates exceeding limits. When triggered, pause destructive actions and investigate via runbook instead of wiping the target.

Thresholds must fit scale and business scenarios; they must not block emergency locking of accounts that truly require revocation. Distinguish a feed failure from an approved, planned bulk change.

## 11. Observability and Synchronization Evidence

Useful metrics include:

- Latency from source change to confirmed target state.
- Count of succeeded and failed resource creates/updates/deactivations/deletions.
- Identifier conflicts and pending queue items.
- Backlog, retries, processing duration, and errors by category.
- Drift detected by reconciliation.
- Time to complete permission revocation for critical accounts.

Distinguish "request sent," "API returned success," "state read back accurately," and "access actually blocked as required." These are separate milestones.

Logs should include job ID, client/source, realm, operation type, resource ID per policy, and normalized result. Never log tokens, secrets, passwords, or entire user profiles when only operation outcome is needed.

## 12. Pre-Operations Test Matrix

| Case | What to prove |
|---|---|
| Create new user | No missing required attributes; source/target IDs linked properly |
| Re-run after timeout | No duplicate accounts or unintended overwrites |
| Rename/email change | Still updates the right user via stable identifier |
| Duplicate email/userName | Collision handled safely, no wrong merge |
| Multi-valued attributes | No dropped values or out-of-contract type changes |
| PATCH/PUT | Impacts only owned scope, does not drop unowned data |
| Add/remove group | Permissions granted and revoked accurately in tokens/APIs |
| Group rename | Does not create extra groups or leave old permissions intact |
| Federated users | Read/write/delete stay within limits without unexpected source recreation |
| Deactivation | New logins, sessions, and tokens behave as defined |
| Wrong realm/tenant | Connector cannot read or modify out-of-scope resources |
| Missing permission/wrong audience | API rejects with safe diagnostic errors |
| Multi-page datasets | No skipped resources, accurate reconciliation under concurrent change |
| Source failure/empty response | No unintended mass deletions or lockouts |
| Concurrent/late changes | Never reactivates accounts or restores revoked permissions |
| Provider/Keycloak upgrade | Capabilities, schemas, filters, and identifiers remain compatible |

## 13. Readiness Criteria

- Exact version, provider, and provisioning direction are defined.
- Discovery and capabilities used by the connector are verified.
- Stable source identifiers and a recoverable link table are in place.
- Ownership of attributes, groups, and account status is clear.
- Connector has least privilege, proper audience, and managed secrets.
- Joiner/mover/leaver flows cover both granting and revoking permissions.
- Retries, reconciliation, and mass-impact thresholds are operational.
- Test cases cover federated accounts, tenant isolation, and denied permissions.
- Post-deactivation session/token behavior is understood and meets requirements.
- Latency monitoring and owners for failed items are assigned.

SCIM standardizes delivering identity state to a target system. Reliable synchronization comes only from combining protocol standards with exact version support, authoritative data sources, identifier mapping, and procedures verifying that permissions were truly granted or revoked.
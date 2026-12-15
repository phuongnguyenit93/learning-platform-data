# SCIM Group: Synchronizing Groups and Memberships in the IAM Identity Lifecycle

> **Chapter: SCIM provisioning.** SCIM (**System for Cross-domain Identity Management**) is a set of schemas and an HTTP protocol for managing identities across system domains. **SCIM Group** represents a group and its members, helping IAM synchronize User objects and group relationships from governance sources to target applications. In the **Joiner–Mover–Leaver** model, Group synchronization is vital for granting baseline access, updating groups on role changes, and revoking permissions when users depart. However, **Group membership does not automatically equal effective permissions**, and a successful SCIM update does not guarantee login sessions, tokens, or local permissions have changed immediately.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **SCIM Group** is and distinguish Group resources from IdP groups, business roles, entitlements, and RBAC/ABAC policies.
2. Read the **Core Group schema** structure, including id, externalId, displayName, members, $ref, type, and meta; understand keys across different namespaces.
3. Describe **GET, POST, PUT, PATCH, DELETE** operations for Groups and member relationships; handle filters, pagination, resource versions, and API errors.
4. Design group synchronization from authoritative sources through IdP/IGA/SCIM to applications without mis-assigning Users or groups.
5. Apply Group provisioning across **Joiner–Mover–Leaver**, governing privileged groups, residual access, service accounts, and approvals.
6. Build reconciliation workflows, retry/idempotency handling, negative testing, audit logs, and operational metrics.

## 1. What Is a SCIM Group?

In an organization, departments or roles may correspond to groups: Finance-Readers, CRM-Support, Developers, OnCall-Operators. Groups enable centralized membership governance instead of assigning individual permissions one by one to every account.

A **SCIM Group** is **a resource** defined in SCIM 2.0. It holds group identifying information and a list of members, typically accessed via the **/Groups** endpoint of a SCIM Service Provider. The SCIM Client may be part of an IdP, IAM/IGA, or another authorized provisioning system.

Example: when employee Lan joins the Engineering team, IAM determines Lan needs the Engineering-Reader group. The provisioning engine can create or locate the corresponding Group in the source-code repository app, then add Lan's **local SCIM User ID** to the Group. When Lan transfers to Finance, old Group memberships must be removed and new memberships granted per policy.

### How Do Groups Differ from Roles and Permissions?

| Concept | Meaning | Example |
| --- | --- | --- |
| **SCIM Group resource** | Group record in an application, with an ID and member list. | Engineering-Reader Group in the Git system. |
| **IdP/directory group** | Administrative group in the source IdP or directory. | Group object in the enterprise authentication platform. |
| **Business role** | Role defined by the business, potentially mapping to multiple groups/permissions. | Accountant allowed to view income/expense reports. |
| **Application role** | Role understood and enforced by the application. | CRM Viewer, Project Editor. |
| **Entitlement** | A granted permission, membership, license, role, or privilege. | Allowed to read repository project-a. |
| **RBAC** | Role-based access control. | SupportAgent permitted to handle assigned tickets. |
| **ABAC** | Attribute- and context-based access control. | View data only within the matching tenant, unit, and active status. |

**A Group is not a standardized permission grant across all applications.** A SCIM Service Provider might use Groups solely to organize Users, or map Groups internally to roles, licenses, and local permissions via custom configuration. Sharing a group name across two apps does not guarantee identical permissions.

### SCIM Is for Provisioning, Not Signing In

SCIM supports User/Group synchronization; **OIDC/SAML/SSO** handles federated authentication. Adding someone to a SCIM Group does not prove they underwent identity proofing, signed in with MFA, or were authorized by a Resource Server for an action.

Conversely, a User succeeding at SSO login does not prove Group memberships in CRM or Git are accurate. Separate **authentication**, **account provisioning**, and **authorization**.

## 2. Components in the SCIM Group Model

SCIM 2.0 uses **SCIM Client**, **Service Provider**, **User resource**, **Group resource**, and schemas defining data types.

~~~mermaid
flowchart LR
    HR["HR / contract source<br/>Joiner–Mover–Leaver"] --> IAM["IAM / IGA<br/>identity + policy"]
    IAM --> IDP["IdP / directory<br/>source groups"]
    IDP --> SCIM["SCIM Client / connector"]
    IAM --> SCIM
    SCIM --> SP["SCIM Service Provider<br/>/Users and /Groups"]
    SP --> APP["Target application<br/>app roles / resource policy"]
    APP --> API["Resource/API<br/>enforce effective permissions"]
    SCIM --> AUD["Audit / reconciliation"]
    SP --> AUD
~~~

**The authority deciding who belongs to a group** is typically IAM/IGA policy or an authoritative IdP group. **The SCIM Service Provider** stores target account and group state. The target application determines how that Group affects business permissions.

### Never Assume All Providers Offer Identical Support

Before designing a connector, verify:

- Whether the app exposes a **/Groups** endpoint and Group ResourceType.
- Whether it supports reading, creating, updating, PATCHing, deleting Groups, and modifying members.
- Whether it supports **filters, pagination, ETag, concurrency control**, and required PATCH operations.
- Whether it supports **nested Groups** or **Group-type members**, or only Users.
- Whether Group membership maps to roles/licenses/access in the app, or is strictly directory data.
- Who owns the Group at the target? If the app also allows manual admin edits, who has overwrite authority?
- Any published tenant limits, member caps, API rate limits, and sync latencies.

SCIM standardizes the API layer; **it does not compel every product to implement permission models or group relationships identically**.

## 3. Core Group Schema and Attributes

SCIM 2.0 defines the Group resource with schema URN:

~~~text
urn:ietf:params:scim:schemas:core:2.0:Group
~~~

An illustrative Group resource:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "id": "group-git-301",
  "externalId": "IAM:ENGINEERING_READER",
  "displayName": "Engineering-Reader",
  "members": [
    {
      "value": "user-git-102",
      "$ref": "https://git.example.org/scim/v2/Users/user-git-102",
      "type": "User",
      "display": "Lan Nguyen"
    },
    {
      "value": "user-git-245",
      "$ref": "https://git.example.org/scim/v2/Users/user-git-245",
      "type": "User",
      "display": "Minh Tran"
    }
  ],
  "meta": {
    "resourceType": "Group",
    "location": "https://git.example.org/scim/v2/Groups/group-git-301",
    "version": "W/\"group-v8\""
  }
}
~~~

This uses synthetic data to illustrate the schema; these are not real Group IDs or endpoints. `meta.version` values and ETag mechanisms depend on the provider.

### Field Meanings

| Attribute | Meaning | Key Notes |
| --- | --- | --- |
| **schemas** | List of schema URNs describing the Group resource. | Core Group uses its own URN, distinct from Core User. |
| **id** | Resource identifier assigned by the Service Provider. | Meaningful only within the Service Provider/tenant; not equal to the IdP group ID. |
| **externalId** | Identifier supplied by the SCIM Client to link to the source. | Needs namespacing and uniqueness governance; not guaranteed unique by all targets. |
| **displayName** | Group display name. | Primary Group attribute, but should not be used as the sole correlation key. |
| **members** | Set of references to Group members. | Must compare by ID/reference, not display name. |
| **members[].value** | ID of member User or Group resource at the same Service Provider. | Usually the **local SCIM resource ID**, not HR employeeId. |
| **members[].$ref** | URI referencing the member resource. | Must match accepted namespace and resource; never trust arbitrary URLs. |
| **members[].type** | Reference type, typically User or Group. | Group-typed members only apply if the target supports nesting. |
| **members[].display** | Human-readable display label. | Never use as proof of identity or account correlation. |
| **meta** | Metadata such as resourceType, location, version. | Can use version/ETag to help prevent concurrent overwrites. |

**Distinguish IDs:** HR has EMP-2041; IAM has identityId ID-2041; IdP has User ID idp-u-82; Git SCIM has User ID user-git-102. When adding Lan to a Git Group, use **the User ID recognized by the Git SCIM Service Provider**, never blindly pass EMP-2041 or idp-u-82 as members.value.

### Can a Group Contain Another Group?

SCIM Group members can reference a User or a Group in the data model. However, **not every Service Provider supports nested groups**, and permission inheritance through nested groups is not guaranteed merely by having a Group-type reference.

If the target platform supports nested groups, clarify:

- Are permissions inherited through nesting, or is only the relationship displayed?
- Are self-references or cycles A → B → A prevented?
- Are there depth and member-count limits?
- When a user leaves a child group, do parent-group permissions disappear within the required SLA?
- Does the API return direct members or effective flattened members through nested groups?

**Never assume Group.members automatically reflects a User's complete effective entitlements.**

## 4. Mapping Groups Across HR, IAM, IdP, and Applications

A group may exist across multiple systems under different IDs and names:

| Layer | Example Identifier | Role |
| --- | --- | --- |
| Org/policy source | BUSINESS_ROLE:ENGINEERING_READER | Business authorization rule. |
| IAM/IGA | IAM-GROUP-18 | Governed group/entitlement object. |
| IdP/directory | idp-group-919 | IdP group supplying data to apps/connectors. |
| Git SCIM tenant A | group-git-301 | Group resource ID in Git. |
| CRM SCIM tenant B | crm-group-225 | Group resource ID in CRM, possibly mapping different permissions. |

Maintain an explicit mapping table:

~~~json
{
  "sourceGroupKey": "IAM:ENGINEERING_READER",
  "targetSystem": "GIT",
  "targetTenant": "tenant-a",
  "targetGroupId": "group-git-301",
  "targetDisplayName": "Engineering-Reader",
  "lastObservedAt": "2026-12-01T08:00:00+07:00",
  "ownership": "IAM_MANAGED"
}
~~~

This is an internal mapping table model, not a SCIM schema. When a Group changes displayName, its ID and mapping relationship must remain traceable. Never recreate a new Group simply because displayName changed.

### Choosing the Authoritative Source by Group Type

| Group Type | Appropriate Governance Source | Required Controls |
| --- | --- | --- |
| **Birthright** | IAM policy based on employment relationship, department, and worker type. | Automatic add/remove per effective date and least privilege. |
| **Approved business role** | IGA workflow and resource owner. | Approval, SoD, time bounds, and periodic review. |
| **Project group** | Project owner or delegated project management system. | Project scope, end date, owner changes. |
| **Privileged group** | PAM/IGA and security owner. | Strong MFA, JIT where needed, independent approval, audit. |
| **Application-owned group** | Target application. | Connector must not overwrite outside delegated scope. |
| **Workload group** | Service registry/technical owner. | Workload purpose, environment, scope, and expiration. |

**A Group may have attributes managed by multiple parties**, but exact field ownership and membership ownership must be defined. If an IdP and an application both edit members without clear rules, they may continuously add and remove the same person.

## 5. Creating, Querying, and Listing SCIM Groups

The HTTP examples below use hypothetical endpoints, redacted tokens, and primarily illustrate SCIM 2.0 behavior. Always use HTTPS/TLS, dedicated connector credentials, and least-privilege API permissions in real environments.

### Discovering Service Provider Capabilities

Before manipulating Groups, inspect discovery metadata:

~~~http
GET /scim/v2/ServiceProviderConfig HTTP/1.1
Host: app.example.org
Accept: application/scim+json
Authorization: Bearer [REDACTED]
~~~

~~~http
GET /scim/v2/ResourceTypes HTTP/1.1
Host: app.example.org
Accept: application/scim+json
Authorization: Bearer [REDACTED]
~~~

Providers may also expose **/Schemas**. Check whether Group is actually declared, which attributes are readable/writable, and whether PATCH/filters are supported. Never infer that ServiceProviderConfig allowing PATCH means every Group path or group nesting model shares identical semantics.

### Creating a Group with POST

~~~http
POST /scim/v2/Groups HTTP/1.1
Host: app.example.org
Content-Type: application/scim+json
Accept: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "externalId": "IAM:ENGINEERING_READER",
  "displayName": "Engineering-Reader",
  "members": []
}
~~~

Successful creation typically returns **201 Created**, the Group resource ID, location, and metadata per capabilities. The connector must **persist the target local Group ID** for future updates.

**Never treat POST as automatically idempotent.** If a request times out after the Service Provider created the Group, sending POST a second time may create a duplicate group or return a conflict error. Search by mapping/externalId and verify the exact resource before retrying creation.

### Reading a Group by ID

~~~http
GET /scim/v2/Groups/group-git-301 HTTP/1.1
Host: app.example.org
Accept: application/scim+json
Authorization: Bearer [REDACTED]
~~~

Reading by ID checks displayName, members, and version when the provider returns full data. A nonexistent Group ID may yield 404; however, if the connection failed or the connector lacks read permission, **never infer the Group was deleted**.

### Searching Groups by Filter

SCIM supports filtering; example querying by externalId:

~~~http
GET /scim/v2/Groups?filter=externalId%20eq%20%22IAM%3AENGINEERING_READER%22 HTTP/1.1
Host: app.example.org
Accept: application/scim+json
Authorization: Bearer [REDACTED]
~~~

Example ListResponse:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:ListResponse"
  ],
  "totalResults": 1,
  "startIndex": 1,
  "itemsPerPage": 1,
  "Resources": [
    {
      "schemas": [
        "urn:ietf:params:scim:schemas:core:2.0:Group"
      ],
      "id": "group-git-301",
      "externalId": "IAM:ENGINEERING_READER",
      "displayName": "Engineering-Reader"
    }
  ]
}
~~~

Depending on the filter and API capabilities, a target may return **0, 1, or multiple Groups**. If multiple Groups share the same externalId, the connector must flag a **group identity conflict** instead of arbitrarily picking the first element to update.

### Pagination and Incomplete Data

When reading the /Groups inventory, check result counts, **startIndex**, **count**, **totalResults**, **itemsPerPage**, and provider limits. Never read only the first page and conclude:

- “No orphan groups exist.”
- “All Users have been removed from the Group.”
- “All existing Groups match the desired state.”

If the API errors out, misses pages, lacks permissions, or does not support filtering, mark observed state as **INCOMPLETE/UNKNOWN** instead of defaulting to an empty Group set.

## 6. Adding, Removing, and Modifying Members with SCIM PATCH

**Group.members** is a multi-valued attribute. To change one or a few members, SCIM PATCH is generally safer than overwriting the entire Group because it reduces the risk of dropping other memberships from a stale snapshot.

SCIM PATCH uses the message schema:

~~~text
urn:ietf:params:scim:api:messages:2.0:PatchOp
~~~

Each Operation typically contains **op**, **path** (when needed), and **value** (when required by the operation).

### Adding an Existing User to a Group

Assuming Lan is already verified as User **user-git-102** in the same SCIM Service Provider/tenant:

~~~http
PATCH /scim/v2/Groups/group-git-301 HTTP/1.1
Host: app.example.org
Content-Type: application/scim+json
Accept: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        {
          "value": "user-git-102",
          "type": "User"
        }
      ]
    }
  ]
}
~~~

Before this operation, verify the **local User ID** belongs to the right person and right tenant. Never rely solely on email or display name. For sensitive access, verify role/approval/SoD before adding membership.

### Removing a User from a Group

Instead of clearing all members, target the specific member using a valuePath filter when supported by the target:

~~~http
PATCH /scim/v2/Groups/group-git-301 HTTP/1.1
Host: app.example.org
Content-Type: application/scim+json
Accept: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"user-git-102\"]"
    }
  ]
}
~~~

This command shows how to remove only an explicitly identified member. Check whether the SCIM implementation supports filter paths and how it behaves if the member is already absent. If a member was already removed, it may count as **desired state achieved**, but the connector must confirm via readback rather than retrying blindly.

### Updating Group Attributes

Example changing displayName without losing members:

~~~http
PATCH /scim/v2/Groups/group-git-301 HTTP/1.1
Host: app.example.org
Content-Type: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "displayName",
      "value": "Engineering-ReadOnly"
    }
  ]
}
~~~

**Renaming a Group does not automatically update business roles or member permissions.** If the app maps permissions by Group name, renaming can break or alter authorization; review the design and test before changing active groups.

### PUT Replacing the Entire Group

SCIM also supports **PUT** to replace a resource under protocol update semantics. For a Group with members, PUTting from an incomplete snapshot can drop members omitted from the payload.

Prefer narrow-scoped PATCH when simply adding/removing a member; if PUT is unavoidable:

1. GET the full Group and appropriate version.
2. Compute desired state with **all memberships actually owned by the connector**.
3. Verify current sourceVersion, approvals, and Group ownership.
4. Use version control such as **If-Match/ETag** if supported by the target.
5. PUT the valid payload, then perform readback; on conflict, re-read, recompute, and decide handling.

### DELETE Group Differs from Removing One Member

**DELETE /Groups/{id}** acts on **the entire Group resource**, not on revoking a single User's permission. It can wipe out access broadly, alter role mappings, or affect audit/licensing.

When a person is a Leaver, normally you **remove that person from relevant groups** and deactivate their account—do not delete every Group they belonged to. Only delete a Group after ownership decisions, dependency checks, and retention policy reviews.

## 7. Comparing Group Membership vs. Effective Permissions

The members set read from SCIM reflects **membership exposed by the Service Provider's API**. It is not necessarily the actual permission set the user holds in the application.

Example:

| Subject | Desired State | Observed State | Conclusion |
| --- | --- | --- | --- |
| Lan in Group Finance-Reader | Present | Present | Membership matches; still verify access if group controls permissions. |
| Lan in Group SupportAdmin after Mover | Absent | Present | Excess membership, risking residual privilege. |
| Minh in Group Git-Reader after Joiner | Present | Absent | Missing membership; onboarding may be incomplete. |
| Leaver in Group CRM-User | Absent | Present | Must remove and inspect sessions/account/tokens. |
| Admin role assigned directly | Absent | Present even if SCIM Group matches | Entitlement drift outside SCIM; must query app permission API. |
| Large Group with API missing pages | Insufficient evidence | UNKNOWN | Cannot conclude membership is accurate. |

### Desired and Observed Must Use the Same Frame of Reference

A safe diff algorithm typically:

1. Loads **desired membership** from authorized sources and active policy.
2. Resolves each IAM identityId to a valid **SCIM User ID** in the target tenant.
3. Locates the exact **SCIM Group ID** to reconcile.
4. Collects complete **observed membership**, capturing timestamp, pagination, and API status.
5. Normalizes into sets of local User IDs; never compare displayNames or list order.
6. Computes **missing members** and **unexpected members** within connector-managed scope.
7. Applies grant/revoke decisions per ownership, approvals, and risk level.
8. Performs post-operation readback and evaluates **effective permissions** where required.

Set-operation example:

~~~text
desiredMembers  = { user-git-102, user-git-245 }
observedMembers = { user-git-102, user-git-999 }

toAdd    = desiredMembers - observedMembers
         = { user-git-245 }

toRemove = observedMembers - desiredMembers
         = { user-git-999 }
~~~

**Warning:** Only auto-remove toRemove if policy confirms the connector **owns the entire membership** of that Group. If the Group legitimately holds members managed by the app or another source, never treat every observed member outside the IAM source as wrong.

### Avoid Confusing Empty Sets with Unknown Data

Distinguish:

- **Desired empty:** policy states the Group must have zero members within the defined scope.
- **Observed empty (verified):** API read completely and confirmed the Group has no members.
- **Observed missing:** members field omitted due to projection, permissions, or lack of API support.
- **Observed unknown:** connection error, missing pages, stale cache, or Group not uniquely resolved.

Turning **unknown** into **empty** can trigger unsafe mass re-provisioning or mass deletion.

## 8. Group Provisioning in Joiner–Mover–Leaver

HR sources, contracts, and identity proofing establish employment relationships and identity assurance. **SCIM Group** is one mechanism to enforce memberships/permissions computed from policy.

### Joiner: Adding the Right User to Baseline Groups

Reference workflow:

1. HR emits Joiner with source personId and effective date.
2. IAM checks verified identity, performs deduplication, and creates a durable identityId.
3. Policy computes baseline groups by role, department, location, tenant, and duration; separates groups requiring distinct approvals.
4. IdP/SCIM client creates or locates target User, storing **local SCIM User ID**.
5. Connector finds exact target Group using namespaced mapping and Group ownership.
6. Adds User to Group per policy effective time; if pre-provisioned, business permissions must remain blocked before activation date.
7. Runs GET on Group/application after update to verify membership and required permissions.

**Pre-provisioning** prepares accounts early, yet a Group may immediately grant real privileges inside the app. If a group is added before start date, enforce reliable access blocking or defer effective membership rather than merely labeling it PENDING_ACTIVATION in IAM.

### Mover: Removing Old Groups, Granting New Groups

Lan moves from Support to Finance. IAM must not merely **add Finance-Reader**; it must recompute the **entire desired membership** and detect that **SupportAdmin** has become excess access.

~~~mermaid
flowchart LR
    M["HR Mover<br/>Support → Finance"] --> P["Re-evaluate IAM policy<br/>roles/attributes/approvals"]
    P --> D["Desired groups<br/>Finance-Reader"]
    D --> C["SCIM Group reconciliation"]
    C --> A["ADD Finance-Reader<br/>if approved"]
    C --> R["REMOVE SupportAdmin<br/>no longer valid"]
    A --> V["Readback membership"]
    R --> V
    V --> E["Check effective permissions<br/>app role / ABAC / session"]
~~~

If a Group carries high privilege, evaluate **Segregation of Duties (SoD)**, approvers, and role change controls. Adding a new group can wait if approvals are pending, yet invalid old permissions must still be revoked per policy.

### Leaver: Removing Group Membership Does Not Replace Locking the Account

When a Leaver takes effect, IAM must:

- Disable the account and block new logins per IdP/app capabilities.
- Remove the individual's membership from IAM-governed Groups.
- Revoke app roles/local permissions, privileges, PATs, API keys, and standalone credentials as needed.
- Handle issued sessions/tokens; removing a Group does not necessarily invalidate existing JWTs or app cookies.
- Reconcile Groups at every Service Provider and verify effective permissions.
- Prevent old Joiner/Mover jobs from retrying and **re-adding the User to Groups** after Leaver.

If Groups are the sole source of roles in an app, removing members may revoke business permissions; still verify **propagation lag, sessions/caches, and non-Group access paths**.

### Rehires, Contractors, and Expiring Groups

- **Rehire:** never auto-restore all prior memberships; verify the person and compute permissions for the new job.
- **Contractor:** every Group/entitlement needs an owner, contract scope, and valid endAt; membership must not persist indefinitely simply because the connector missed a Leaver event.
- **Temporary/JIT role:** privileged or temporary project Groups must have expiration mechanisms and post-expiration reconciliation.
- **Orphan accounts:** if a SCIM Group contains a User with no IAM mapping/owner, open an investigation case or revoke per workflow—never guess the subject by email.

## 9. SCIM Groups, IdP SSO, and RBAC/ABAC

In enterprise deployments, three layers commonly operate together with distinct responsibilities:

| Layer | Role | What Must Not Be Assumed |
| --- | --- | --- |
| **IdP / SSO (OIDC, SAML)** | Authenticates subject and delivers assertion to app. | That the User has accurate memberships in every SCIM Service Provider. |
| **SCIM User/Group** | Creates/updates accounts and syncs group relationships. | That all local permissions, sessions, or tokens are revoked. |
| **RBAC/ABAC/PAM** | Decides and enforces access by roles, attributes, conditions, and privilege. | That Group presence alone suffices to permit every action. |

Example pseudo-policy:

~~~text
ALLOW repository.read WHEN
    identity.lifecycleState = ACTIVE
    AND user belongs to effective role "EngineeringReader"
    AND identity.tenantId = repository.tenantId
    AND repository.projectId in identity.approvedProjects
    AND session meets requiredAuthenticationAssurance
ELSE DENY
~~~

The application can translate the SCIM Group Engineering-Reader into effective role EngineeringReader. However, **Group → role mapping is an application rule**, not a mandatory attribute in the Core Group schema. Project scope, tenant, and assurance must still be evaluated separately.

### Groups Inside Tokens Do Not Auto-Update When Membership Changes

If an IdP issues an access token or ID token with a `groups` claim at 08:00, and IAM removes the Group at 09:00, existing tokens/sessions may continue carrying the stale group list until refreshed or blocked.

Therefore:

1. Determine whether the app reads permissions from direct Group membership, token claims, or a policy service.
2. Check token lifetimes, group caches, sessions, and invalidation mechanisms.
3. For Mover/Leaver, apply appropriate controls like policy updates, session revocation, or fresh entitlement checks at the Resource Server.
4. Test actual permissions after changes, not only GET /Groups.

**SCIM PATCH 200/204 does not prove application sessions lost access immediately.** This is especially critical for administrative groups and sensitive data access.

## 10. API Errors, Idempotency, and Concurrency

SCIM Group provisioning is a distributed system; connectors, IdPs, networks, and target apps can face retries, timeouts, rate limits, or concurrent edits.

### HTTP Statuses to Handle

| Response | Common Meaning | Appropriate Handling |
| --- | --- | --- |
| **200 OK / 201 Created** | Read/update succeeded or resource created per operation. | Inspect payload, local ID, and readback as needed. |
| **204 No Content** | Operation succeeded with no body. | GET Group again to verify members/state. |
| **400 Bad Request** | Invalid payload/path/schema. | Fix mapping; do not blindly retry the same request. |
| **401 Unauthorized** | Missing or invalid connector credential. | Check token/issuer and connector auth setup. |
| **403 Forbidden** | Connector lacks permission. | Check API scopes, least privilege, and ownership. |
| **404 Not Found** | Resource ID/path nonexistent in target context. | Check mapping and tenant; do not auto-create Group unverified. |
| **409 Conflict** | Conflict such as uniqueness per provider rules. | Locate exact existing resource, then decide link/review. |
| **412 Precondition Failed** | Version/If-Match condition no longer matches when supported. | Readback, recompute desired state, avoid overwriting concurrent edits. |
| **429 Too Many Requests** | API rate limit hit. | Bounded backoff; honor provider retry guidance. |
| **5xx / timeout** | Target error or unclear whether request was applied. | Do not assume definitive failure; read back before retrying. |

Actual error codes/details vary by operation, standard, and implementation; analyze the error response rather than forcing all errors into one handler.

### Common Race Condition

**Scenario:** two workers update a Group concurrently:

1. Worker A reads the Group containing Lan and Minh.
2. Worker B adds Chi and saves.
3. Worker A sends PUT from its stale snapshot after removing Lan, accidentally dropping Chi.

Solutions:

- Prefer **PATCH modifying specific members** when supported.
- Use **If-Match/ETag** on write operations if supported by the Service Provider to avoid overwriting newer versions.
- Re-read the resource and **recompute desired state** on version conflicts.
- Use **per-group serialization/queues** or consistent synchronization when running multiple workers.
- Never treat a success response as proof that final membership remains right after concurrent updates.

### Idempotency and Retries

When **adding a User to a Group**, the connector should inspect current members, check whether addition is needed, send the update, and read back. If a timeout occurs after sending, retries must check whether the User is already in the group rather than sending unlimited duplicate requests.

When **removing a member**, confirming the member is absent from the Group is the desired state; if the member was already absent, it can conclude safely depending on API semantics. However, never treat a Group read failure as proof of successful removal.

### Out-of-Order JML Events

~~~text
sourceVersion=51: JOINER -> ADD Engineering-Reader
sourceVersion=52: MOVER  -> REMOVE Engineering-Reader
sourceVersion=53: LEAVER -> DISABLE + REMOVE all managed groups

Actual delivery order:
  v53 processed first
  old v51 retried later

Required:
  v51 must NOT re-add membership after v53
~~~

Every provisioning task should carry identityId, sourceVersion, effectiveAt, and correlation ID. Before any **grant** operation, verify current lifecycle/policy state and prevent stale jobs from overriding Leaver decisions.

## 11. End-to-End SCIM Group Reconciliation Workflow

~~~mermaid
flowchart TD
    E["JML event / periodic scan"] --> A["Compute desired groups/members<br/>policy + approval + owner"]
    A --> B["Resolve IAM identity ↔ SCIM User<br/>and IAM group ↔ SCIM Group"]
    B --> C{"Mapping reliable?"}
    C -->|No| X["IDENTITY/GROUP_CONFLICT<br/>manual review"]
    C -->|Yes| D["GET /Groups, filter & pagination<br/>collect observed membership"]
    D --> F{"Data complete?"}
    F -->|No| U["OBSERVATION_INCOMPLETE<br/>retry, alert"]
    F -->|Yes| G["Normalize and diff<br/>member IDs, scope, ownership"]
    G --> H{"Drift detected?"}
    H -->|No| V["VERIFIED<br/>store evidence"]
    H -->|Yes| J["Evaluate add/remove<br/>risk, SoD, approvals"]
    J --> K{"Auto-remediation allowed?"}
    K -->|No| M["MANUAL_REVIEW / EXCEPTION"]
    K -->|Yes| P["Controlled PATCH/PUT<br/>idempotency + version guard"]
    P --> R["Readback Group & permissions<br/>at application"]
    R --> Q{"Matches current desired?"}
    Q -->|Yes| V
    Q -->|No| Z["PARTIAL_FAILURE<br/>retry, owner, audit"]
~~~

### Useful Operational States

| State | Meaning |
| --- | --- |
| **MAPPED** | Source Group reliably linked to target Group with evidence. |
| **PENDING_PROVISIONING** | Not yet created or updated successfully at target. |
| **PENDING_VERIFICATION** | Command sent, target data not yet verified. |
| **MATCH/VERIFIED** | In-scope membership matches source and was read back. |
| **DRIFT_DETECTED** | Missing or unexpected members compared to desired state. |
| **MAPPING_CONFLICT** | Group/User identity conflict; cannot write safely. |
| **OBSERVATION_INCOMPLETE** | API or snapshot insufficient to draw conclusions. |
| **PARTIAL_FAILURE** | One or more operations/targets did not succeed. |
| **EXCEPTION_TRACKED** | Approved exception with owner and expiration. |

State names are illustrative design labels, not mandatory enums in the SCIM standard.

### Reconcile Pseudocode

~~~text
reconcileGroup(sourceGroupKey, targetSystem, tenant):
    rule = loadApprovedGroupMapping(sourceGroupKey, targetSystem, tenant)
    currentPolicy = loadLatestAuthoritativeJMLAndApprovals()
    desiredIdentities = calculateDesiredMembers(rule, currentPolicy)

    targetGroup = resolveUniqueGroupByTrustedMapping(rule)
    if targetGroup is ambiguous:
        openGroupMappingCase(rule)
        return MAPPING_CONFLICT

    desiredTargetUserIds = []
    for identity in desiredIdentities:
        targetUser = resolveUniqueScimUser(identity, targetSystem, tenant)
        if targetUser is ambiguous or absent:
            recordUnresolvedMember(identity)
            continue
        desiredTargetUserIds.add(targetUser.id)

    observed = readFullGroupMembership(targetGroup.id)
    if not observed.complete or observed.stale:
        return OBSERVATION_INCOMPLETE

    delta = compareSets(
        desiredTargetUserIds,
        observed.memberUserIds
    )
    for change in delta:
        if not rule.ownsMembership(change):
            routeToResourceOwner(change)
            continue
        if change.isGrant:
            assert currentJMLAllowsGrant(change.identity)
            assert validApprovalAndSoD(change)
        applyChangeIdempotentlyWithVersionGuard(change, targetGroup)

    verified = readBackGroupAndRequiredEffectivePermissions(targetGroup)
    recordAudit(rule, delta, verified)

    if verified.allMandatoryChecksPass:
        return VERIFIED
    return PARTIAL_FAILURE
~~~

**Important note:** the example above includes **recordUnresolvedMember**; when not all Users can be resolved, never auto-remove or overwrite the entire Group based on an incomplete desired set. Real systems should mark incomplete coverage and restrict remediation per policy.

## 12. Securing Group Provisioning

Group membership frequently governs access. A single connector bug can grant privileges to hundreds of Users, so SCIM APIs must be protected as a security administration surface.

### Control Principles

1. **TLS/HTTPS:** protect data and credentials in transit.
2. **Connector authentication:** use dedicated credentials/tokens stored in a secret store; rotate and revoke per lifecycle.
3. **Least privilege for API tokens:** grant read/write scopes only for required Users/Groups in the right tenant, avoiding global system admin credentials where avoidable.
4. **Authorization for Group mutations:** a profile-sync source does not automatically have rights to edit production admin Groups.
5. **SoD and approvals:** sensitive group memberships require independent checks, time bounds, and auditability.
6. **Input validation:** validate local User IDs, Group IDs, namespaces, tenants, and schemas; never follow untrusted `$ref` URLs for arbitrary network calls.
7. **Tenant isolation:** a User from tenant A cannot be added to a Group in tenant B unless explicitly permitted by model and policy.
8. **Concurrency and tamper detection:** enforce versions/ETags when available and detect out-of-band membership changes.
9. **Privacy:** limit personal data in Group displays and logs; never embed proofing evidence or credentials inside members.
10. **Auditing and alerting:** monitor sensitive Group changes and detect anomalous mass grants or post-Leaver re-provisioning.

### Do Not Confuse Group.members with Proofing

Belonging to an HR-Verified group or a group named Employee does not prove **identity proofing** reached the required assurance level. If access requires high identity assurance, verify the proofing source and policy result—never infer it from a group name.

### Exercise Caution with Administrative Groups

Suppose Group CloudAdmins maps to a privileged role. If a connector automatically adds Users simply because department=IT, that is a design flaw even when the PATCH Group request is technically valid.

Safe workflows require:

- Granting decisions aligned with the exact role and scope.
- Approvals and SoD evaluation where mandatory.
- MFA/step-up/PAM/JIT at time of use.
- Membership expiration, alerts, and periodic access reviews.
- Evidence of removal after Mover/Leaver, including active sessions/tokens.

**SCIM does not enforce all these security policies**; it merely transports and updates objects via API. Authorization controls must sit in policy/workflows and the enforcing application.

## 13. Group Deletion, Renaming, and Group Lifecycle Governance

A Group's lifecycle differs from a User's lifecycle. A Group may remain in active system use even after its first member or original administrator leaves.

| Event | Action | Notes |
| --- | --- | --- |
| New role/project created | Create Group with approved mapping. | Avoid name and externalId collisions within tenant. |
| Group renamed | PATCH displayName if owned by connector. | Check whether role mapping depends on name. |
| Owner changed | Update external or custom-schema governance metadata per design. | Owner must be a valid accountable identity/person. |
| User added/removed | PATCH members in exact Group. | Operate per current entitlements and JML state. |
| Zero members left | May keep empty Group if policy/project remains active. | Empty Groups do not have to be deleted immediately. |
| Project cancelled | Evaluate deleting Group and dependent permissions. | Check owner, APIs, audit, retention, role mappings. |
| Group owner Leaver | Transfer ownership and remove departed person's access. | Do not blindly DELETE an active Group. |

If a Group is manually managed inside the target application, do not automatically place it in the list of Groups IAM is allowed to delete. Maintain an **ownership model** and out-of-band drift detection.

## 14. Service Accounts, Workload Groups, and Non-HR Users

Groups are not only for human employees. An organization may use Groups to organize service principals, workloads, or integration accounts, though **whether SCIM Groups can reference these principals depends on the target schema and application**.

Questions to answer:

1. Is the workload represented as a SCIM User at the target, or via a different resource/API?
2. Who is the service owner and authoritative source for the service?
3. What production permissions does membership grant, in which tenant and environment?
4. When the owner leaves, must we **transfer ownership and rotate credentials** rather than accidentally deleting a live service?
5. When a workload is decommissioned, how are Group memberships, roles, tokens, trust relationships, and secrets revoked?

For machine identities, **never mechanically use an HR manager** to decide membership; rely instead on service registries, workload policies, owners, and service expiration. A Group named “ServiceAccounts” does not prove service accounts are securely governed.

## 15. Testing SCIM Group Provisioning

Use a mock Service Provider or test tenant, synthetic Users/Groups, and least-privilege connector credentials. Tests must verify **both the API response and actual state after readback**.

### Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| GROUP-01 | POST Group with valid schema and displayName. | Creates exactly one Group; persists local Group ID. |
| GROUP-02 | POST times out after server created Group. | Connector searches and avoids duplicate creation. |
| GROUP-03 | Filter by externalId returns two Groups. | MAPPING_CONFLICT; does not arbitrarily edit a Group. |
| GROUP-04 | Add User to members via PATCH. | Only exact User/tenant added; readback matches. |
| GROUP-05 | Re-add User already in Group. | Connector reaches desired state without creating duplicates outside semantics. |
| GROUP-06 | Remove one User via valuePath. | User removed; remaining members intact. |
| GROUP-07 | Remove already-absent User. | Handled per API; readback verifies desired state. |
| GROUP-08 | PUT Group with stale snapshot. | ETag/If-Match or other control prevents overwriting newer edits. |
| GROUP-09 | GET Group omits members due to projection. | OBSERVATION_INCOMPLETE; do not treat Group as empty. |
| GROUP-10 | Scan many Groups with pagination. | Fetches all pages before concluding drift. |
| GROUP-11 | Tenant A User requested in Tenant B Group. | Rejected or handled per approved tenant model; no cross-tenant mis-assignment. |
| GROUP-12 | Joiner pre-provisioned before start date. | Business permissions remain closed despite Group membership. |
| GROUP-13 | Mover from Support to Finance. | Old Group removed, new Group granted per approval, permissions verified. |
| GROUP-14 | Leaver with User in multiple Groups. | In-scope memberships removed, account locked, sessions/tokens checked. |
| GROUP-15 | Stale Joiner retry after Leaver. | Does not re-add User to revoked Groups. |
| GROUP-16 | Sensitive Group lacking approval/SoD. | Membership not auto-granted. |
| GROUP-17 | Connector receives 429 or timeout. | Bounded backoff/retry and readback; no blind delete/overwrite. |
| GROUP-18 | Target does not support nested Groups. | Does not send Group-typed members or assume inheritance. |
| GROUP-19 | Group manually modified out-of-band. | Drift detected; source of truth and owner verified before modifying. |
| GROUP-20 | SCIM updated yet app session still holds old role. | Residual access detected; appropriate session/authorization controls applied. |

### Given–When–Then Examples

~~~gherkin
Feature: SCIM Group membership follows IAM lifecycle

  Scenario: Joiner joins only approved group
    Given an authoritative Joiner event for identity ID-2041
    And an approved EngineeringReader entitlement
    And the target SCIM User mapping is verified
    When the provisioning workflow runs
    Then only the mapped User is added to EngineeringReader
    And the group membership is verified by reading the target
    And no unapproved privileged group is granted

  Scenario: Mover removes an obsolete group
    Given identity ID-2041 previously belonged to SupportAdmin
    And an effective Mover event removes SupportAdmin
    When SCIM reconciliation runs
    Then the User is removed from SupportAdmin
    And unrelated members remain unchanged
    And effective permissions are evaluated after convergence

  Scenario: Leaver rejects stale membership retry
    Given identity ID-2041 has an effective Leaver event at version 53
    And an old Joiner task at version 51 is waiting for retry
    When the old task is retried
    Then it does not re-add the User to any managed group
    And the target account and membership are reconciled
~~~

### Test Behavior Instead of HTTP Codes Alone

A passing Group PATCH test must verify:

- Group ID and User ID are exact **local SCIM IDs**.
- Tenant and data ownership were not confused.
- Other members were not lost during the update operation.
- Privileged groups/roles were not granted without approval.
- API reported success and subsequent readback actually matches desired state.
- If the app caches/stores sessions, resource-level access is tested after convergence.
- Timeouts, network errors, and duplicate events do not produce duplicate accounts/groups.

## 16. Auditing and Operational Metrics

Any membership change affecting permissions must be traceable across **HR/IGA source → connector → SCIM provider → application**.

### Evidence to Retain

| Field | Purpose |
| --- | --- |
| identityId, source personId | Links the right subject. |
| sourceGroupKey, targetGroupId | Links source Group and target Group. |
| targetUserId, tenant | Pinpoints exact member added/removed. |
| action (ADD/REMOVE/REPLACE) | Distinguishes change operation. |
| JML event, effectiveAt, sourceVersion | Verifies active permission and guards against stale job overwrites. |
| policy version, approval, owner | Proves authorization basis for grant/removal. |
| HTTP operation/status, retry count | Investigates connector errors and contention. |
| observedAt, verifiedAt, result | Proves reconciliation and convergence latency. |
| correlationId | Traces across IAM, IdP, SCIM, and app. |

Example internal event:

~~~json
{
  "eventType": "SCIM_GROUP_MEMBER_REMOVED",
  "identityId": "ID-LAN-2041",
  "sourceGroupKey": "IAM:SUPPORT_ADMIN",
  "target": {
    "system": "CRM",
    "tenant": "tenant-b",
    "groupId": "crm-group-22",
    "userId": "crm-user-98"
  },
  "lifecycleEvent": "MOVER",
  "sourceVersion": 52,
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "policyVersion": "iam-group-v8",
  "action": "REMOVE_MEMBER",
  "result": "VERIFIED",
  "verifiedAt": "2026-12-01T08:01:12+07:00",
  "correlationId": "mover-2041-v52"
}
~~~

This is an illustrative schema, **not a standard SCIM event**. Never store connector bearer tokens, passwords, private keys, session cookies, or unnecessary PII. Logs must have restricted access, integrity protection, and defined retention periods.

### Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| **Provisioning latency** | From JML effectiveAt until Group membership is verified. |
| **Missing members** | Count of Users missing policy-required memberships. |
| **Unexpected members** | Count of Users still in Groups without valid authorization. |
| **Privileged group drift** | Discrepancies involving privileged groups or SoD. |
| **Orphan groups / members** | Groups lacking owners; members unresolved to valid identities. |
| **Duplicate group mappings** | Multiple target Groups unintentionally mapped to one source Group. |
| **SCIM PATCH failure rate** | Schema, connector, API permission, or rate-limit errors. |
| **Retry and version conflicts** | Concurrent update collisions, out-of-order events. |
| **Residual access after Leaver** | Memberships/roles/sessions/tokens still active after offboarding. |
| **Unverified changes** | Dispatched commands whose target Group and actual permissions remain unconfirmed. |

Monitoring thresholds and full reconciliation cadences should reflect each Group's risk level. Administrative groups, financial data access, and production groups typically need faster drift remediation than ordinary display or collaboration groups.

## 17. Practical Scenarios

### Scenario A — Department Change Only Adds a Group

**Context:** HR transfers Lan from Support to Finance. The connector adds Lan to Finance-Reader without removing SupportAdmin.

**Question:** Why can “provisioning succeeded” still be a security bug?

**Hint:** Desired state must reflect complete valid membership after Mover. Adding a new Group does not auto-remove old Groups; diff and remove the exact User/Group, and check SoD and residual access.

### Scenario B — Duplicate Group Names

**Context:** Two Groups in the same tenant share displayName “Developers”. One grants read access; the other grants admin access. The connector searches solely by displayName.

**Question:** What is the biggest risk and how do you prevent it?

**Hint:** Permissions may be granted to the wrong group. Map using verified local Group IDs and externalId/source keys combined with tenant and ownership; on conflict, halt auto-edits for review.

### Scenario C — PUT Drops a New Member

**Context:** Two admins update a Group simultaneously. One adds Chi; the connector then PUTs the whole Group from an old snapshot, wiping Chi out.

**Question:** How should the architecture be fixed?

**Hint:** PATCH the specific member, use If-Match/ETag when supported, handle 412, and re-read before recomputing desired state. Avoid full overwrites from stale snapshots.

### Scenario D — SCIM Reports User Removed, Yet CRM Retains Old Role

**Context:** Lan is removed from SupportAdmin in SCIM, yet the CRM session still holds support permissions and a local admin role persists.

**Question:** Can Leaver/Mover be marked complete from Group membership alone?

**Hint:** No. SCIM Groups do not automatically revoke app sessions, tokens, or local roles. Verify effective permissions, caches, credentials, and app revocation mechanisms.

### Scenario E — Leaver Followed by Joiner Retry

**Context:** HR emits Leaver version 53; IAM removes the User from Groups. A Joiner job version 51 retries and adds them back to CRM-Users.

**Question:** What control is needed?

**Hint:** At grant time, check the latest sourceVersion and lifecycle state; stale operations must never re-add memberships. Reconciliation detects and remediates drift if it already occurred.

### Scenario F — Application-Managed Group

**Context:** IAM wants to sync all members of Group Project-X, yet two members are vendor accounts approved directly inside the app by the resource owner.

**Question:** Should those two people be auto-deleted because they aren't in HR?

**Hint:** Only if IAM owns the entire Group and has verified each subject's permissions/relationships. Define field/membership ownership, vendor contracts, sponsors, expiration dates, and approval workflows. Never treat a different source as automatically wrong.

## 18. Self-Check Questions

**1. Must a SCIM Group ID match the IdP group ID?**

No. Each SCIM Service Provider assigns resource ids within its own namespace; connectors must maintain clear tenant- and source-aware mappings.

**2. Why shouldn't Users be added to Groups solely by email?**

Emails can change, collide, or be recycled; resolve the exact local SCIM User ID and trusted source identity.

**3. Does accurate Group.members prove all roles, ACLs, and sessions are right?**

No. SCIM Groups may only be part of authorization data; direct application roles, ABAC, tokens, and sessions must be verified separately.

**4. When only one member needs removal, why is PATCH usually safer than full PUT?**

PATCH scopes changes narrowly and reduces the risk of overwriting other members from stale snapshots. Concurrency checks and readback remain necessary per target capabilities.

**5. If the API returns 204 No Content after PATCH, is that enough proof membership is gone?**

Not in workflows requiring verification. Perform GET/readback on the Group and verify actual permissions per policy.

**6. Must a Group with zero members always be DELETED?**

No. The Group may still hold role mappings, settings, owners, or planned use; deletion belongs to a separate Group lifecycle decision.

**7. Is a Group containing Group-type members guaranteed to inherit permissions?**

Not by default. Check whether the provider supports nested groups and how effective membership/authorization semantics work.

**8. Why check Leaver sourceVersion before retrying adding a member?**

To prevent stale Joiner/Mover jobs from re-granting access to a departed or ineligible User.

**9. If GET /Groups returns incomplete pages, how should observed membership be interpreted?**

As incomplete or unverified data; never treat unlisted Groups/members as nonexistent.

**10. Should Group CloudAdmins be auto-granted merely because department=IT?**

No, not without permission justification, approval, SoD, time bounds, and privileged-access policy. SCIM only executes authorized changes; it does not replace policy decisions.

## Key Takeaways

- **SCIM Group** is a group resource under schema **urn:ietf:params:scim:schemas:core:2.0:Group**; it uses displayName, members, and IDs to manage member relationships at a Service Provider.
- **Target SCIM id, client externalId, and source group/employee codes are not interchangeable.** Always verify User/Group mappings, tenant, and ownership before writing.
- **POST/GET/PATCH/PUT/DELETE** perform distinct changes. For membership, prefer narrow updates, version checks when supported, idempotent retries, and **readback**.
- **Joiner** needs the right User, right Group, and right effective date; **Mover** must remove old Groups and add new Groups per permissions; **Leaver** must remove memberships while also addressing accounts, sessions, tokens, and credentials.
- **Group membership does not by itself prove effective permissions.** IdP/SSO, SCIM provisioning, RBAC/ABAC, and PAM hold separate responsibilities; local roles and caches/tokens can persist after updates.
- **Authoritative sources, least privilege, SoD, approvals, drift reconciliation, stale-event protection, and auditing** keep Group provisioning secure, explainable, and effective at reducing residual access across the identity lifecycle.

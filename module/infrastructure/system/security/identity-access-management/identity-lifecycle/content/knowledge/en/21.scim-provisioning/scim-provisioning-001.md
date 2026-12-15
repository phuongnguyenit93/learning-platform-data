# What Is SCIM? Standardizing Identity Provisioning in IAM

> **Chapter:** SCIM provisioning  
> **Lesson:** What is SCIM  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Managing the identity lifecycle under **Joiner–Mover–Leaver (JML)**, from identity verification, account creation, and entitlement assignment to role updates, revocation, and auditing. SCIM connects the identity system with target applications while coordinating with the IdP, SSO, RBAC/ABAC, and service account management to reduce residual access.

## 1. The Practical Problem: Creating Accounts Is Easier Than Keeping Them in the Right State

An enterprise uses an Identity Provider (IdP), a Human Resources Information System (HRIS), and multiple applications: email, CRM, project management, and finance systems. When employee An starts working, the IT team must create accounts and assign appropriate groups/permissions in each application. Three months later, An transfers from Hanoi to Da Nang; permissions in the old branch must be removed while new permissions are added. When An leaves the organization, the applications must stop allowing An access.

If every application exposes its own custom API, the IAM team has to maintain many different connectors, which makes the following errors common:

- An account is locked in the IdP but remains `active` in a SaaS application.
- An employee transfers departments yet retains groups/roles from the old department.
- An email address changes, and the connector creates a second account instead of updating the existing one.
- A revocation request is sent successfully, yet the target system still has directly granted permissions.
- There is no evidence that the application received and executed the change.

**SCIM (System for Cross-domain Identity Management)** was created to standardize **exchanging and managing identity data across domains/systems**. Instead of each application inventing a completely different User/Group API, SCIM provides an **interoperable resource model and HTTP protocol** for provisioning.

**Key takeaway:** SCIM helps synchronize **identities, accounts, attributes, and memberships**. It does not replace SSO/OIDC authentication, does not guarantee all SaaS permissions are removed, and does not automatically terminate all active sessions/tokens.

## 2. SCIM in One Sentence and Related Standards

SCIM 2.0 consists of key components standardized by the IETF:

| Document | Topic | Purpose |
|---|---|---|
| **RFC 7642** | Definitions, Overview, Concepts, and Requirements | Explains the architecture, goals, and usage of SCIM |
| **RFC 7643** | Core Schema | Defines standard resources and attributes such as User, Group, and schema extensions |
| **RFC 7644** | Protocol | Defines resource access over HTTP: GET, POST, PUT, PATCH, DELETE; filtering, search, pagination, errors, and discovery |

In an implementation, a system can act as:

- **SCIM client:** the party initiating provisioning requests, such as an IdP or an Identity Governance and Administration (IGA) system.
- **SCIM service provider:** the target application/connector that implements SCIM endpoints and stores/manages its User/Group objects.
- **Authoritative source (source of truth):** an HRIS, workload catalog, or other system responsible for deciding business status. The source of truth does not necessarily call SCIM directly.

An example routing flow:

~~~text
HRIS / HR source
      |
      | Joiner / Mover / Leaver
      v
IAM / IGA / IdP  -- SCIM 2.0 HTTPS --> SaaS CRM
      |                                  | /Users
      |                                  | /Groups
      |                                  | local account / group state
      +-- SCIM / other API ------------> Project management app
~~~

Here, **SCIM is the identity management interface**, not the SSO session that An performs when signing into the application.

### 2.1. What Does “Cross-Domain” Mean?

Two systems may have different account databases, group IDs, tenants, and permission models. SCIM allows them to exchange identity data using a common format and protocol without forcing all systems to share a single database or use the same email address as a key.

“Having a common standard” does not mean two systems support the exact same set of attributes, extensions, operations, or lifecycle semantics. You must **inspect the capabilities of each SCIM provider** and the integration contract.

## 3. SCIM and Five Easily Confused IAM Concepts

| Component | Primary Question It Answers | What Not to Assume |
|---|---|---|
| **Identity proofing / HRIS** | Who is this person and is their employment relationship valid? | That the HRIS automatically grants all technical roles |
| **IdP / Authentication** | Who is signing in and how did they prove their identity? | That signing in validly means having permissions on all resources |
| **SSO / OIDC / SAML** | Which protocol delivers the authentication/session result to the app? | That SSO automatically creates/deletes all SaaS accounts |
| **SCIM** | How do we create, read, update, disable, or delete User/Group resources at the target? | That SCIM automatically revokes all access tokens, API keys, and local roles |
| **RBAC / ABAC** | What may a subject do, on which resources, and under what conditions? | That membership in a SCIM group automatically permits every action |

**OAuth 2.0** also appears in this picture: a SCIM API can use an OAuth access token to authenticate and authorize the **SCIM client** calling administrative endpoints. However, passing an access token to a SCIM API and using SCIM to synchronize Users/Groups serve **two different purposes**.

An application can use **SSO for sign-in**, **SCIM for account provisioning/revocation**, and **RBAC/ABAC to enforce per-request permissions**.

## 4. The SCIM Resource Model

SCIM defines two foundational resource types:

1. **User:** represents a user/account within the scope of a SCIM service provider.
2. **Group:** represents a set of members, commonly used to coordinate permissions, assignments, or organizational units.

There are also **schema extensions**, such as the Enterprise User extension, which supports organization-related attributes like employee number, department, manager, or division.

Key attributes:

| Attribute | Meaning | Governance Notes |
|---|---|---|
| `schemas` | List of resource schema URNs conformed to | Must match User/Group types and extensions |
| `id` | Resource ID assigned by the service provider | Not generated or changed by the client on updates |
| `externalId` | Reference ID managed by the provisioning client | Useful for source correlation; not guaranteed globally unique |
| `userName` | Schema-defined user identifier, required and unique per provider scope | Do not assume it equals email or is immutable |
| `name` | Structured name, e.g., `givenName`, `familyName` | Primarily for profile and display |
| `emails` | Array of email addresses with sub-attributes | Should not serve as the sole account correlation key |
| `active` | Administrative status flag for the User | Semantics for blocking login/sessions depend on the target app |
| `groups` on User | Schema-defined group membership references | Typically read-only; manage membership via Group |
| `displayName` on Group | Group display name | Mutable; should not be used as a unique key |
| `members` on Group | Member list, each element referencing a resource | `value` references the resource ID in the **target provider** |
| `meta` | Metadata such as resource type, resource location, version | May support optimistic concurrency depending on provider |

### 4.1. Distinguishing `id`, `externalId`, and `userName`

Suppose in the IAM system, An has `employeeId=emp-1042`. The SaaS CRM has internal User ID `f9ab-12` and username `an@corp.example`.

~~~text
Source identity ID (HR/IAM):  emp-1042
SCIM externalId (client):     emp-1042
SCIM id (provider CRM):       f9ab-12
SCIM userName (CRM):          an@corp.example
OIDC subject (IdP):          u-4792
~~~

These values **can differ without anything being wrong**. SCIM `id` is assigned by the provider; `externalId` is supplied by the client and helps with correlation; `userName` may change per policy; `sub` belongs to the OIDC issuer's context.

To prevent mis-linking, IAM must maintain a **controlled mapping table** linking the source identity, SCIM resource ID, tenant/provider, and linked account. Do not assume identical email addresses mean the same person, especially when emails are recycled.

## 5. Example User Resource in SCIM 2.0

A sample User resource:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "id": "f9ab-12",
  "externalId": "emp-1042",
  "userName": "an@corp.example",
  "name": {
    "givenName": "An",
    "familyName": "Nguyen",
    "formatted": "Nguyen An"
  },
  "displayName": "Nguyen An",
  "emails": [
    {
      "value": "an@corp.example",
      "type": "work",
      "primary": true
    }
  ],
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "1042",
    "department": "customer-support",
    "manager": {
      "value": "mgr-301"
    }
  },
  "meta": {
    "resourceType": "User",
    "location": "https://crm.example/scim/v2/Users/f9ab-12"
  }
}
~~~

This is **illustrative JSON**. Some fields, extensions, or attributes may not be supported by a provider; the client must rely on discovery, schemas, and the integration contract. Do not assume you can write `id`, `meta`, or any provider-managed attribute.

### 5.1. SCIM Attributes Have Distinct Characteristics

The Core Schema defines attribute metadata such as:

- **Type:** string, boolean, number, complex, and other types.
- **Multi-valued:** single or multiple values, e.g., `emails`, `phoneNumbers`.
- **Mutability:** readOnly, readWrite, immutable, or writeOnly as defined by the schema.
- **Required / uniqueness:** mandatory values or uniqueness rules.
- **Case exact:** case sensitivity rules for matching as defined per attribute.

Do not treat all attributes as arbitrary strings. For example, `active` is a boolean; sending `"false"` as a string may be invalid or handled unexpectedly by the provider.

### 5.2. Extensions Expand Data Without Guaranteeing Absolute Compatibility

Enterprises can use the enterprise extension or custom extensions for cost center, contract type, or tenant code. However:

- Client and provider must agree on schema URNs, attribute names, types, and mutability.
- Do not push unnecessary sensitive data into every SaaS application.
- Application-specific roles/permissions do not automatically become standard SCIM attributes.
- When an extension changes, versioning/migration and mapping tests are required.

## 6. Example Group Resource and Membership

Groups represent who belongs to a group for provisioning or role assignment.

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "id": "g-support-hn",
  "externalId": "grp-corp-support-hn",
  "displayName": "crm-support-hanoi",
  "members": [
    {
      "value": "f9ab-12",
      "$ref": "https://crm.example/scim/v2/Users/f9ab-12",
      "type": "User",
      "display": "Nguyen An"
    }
  ],
  "meta": {
    "resourceType": "Group"
  }
}
~~~

Notes:

1. `members[].value` must be the member resource ID **within the target SCIM provider**, not blindly the source employee ID.
2. Providers may support or restrict creating/syncing Groups; some apps only accept Users.
3. Group membership **does not automatically** grant permissions. The application may require a separate group-to-role mapping table.
4. SCIM can represent nested groups via Group-typed members, but **support and interpretation of nested groups across providers/connectors must not be assumed identical**.
5. When removing a member, target the exact member ID and group state on the destination system to avoid accidentally deleting the entire group.

### 6.1. Groups for Provisioning Selection vs. Groups for Role Assignment

Two mechanisms within an IdP ecosystem may differ:

- **Assignment group:** determines which users are in scope to have an account in the SaaS app.
- **Group push/synchronization:** pushes group objects and memberships to the SaaS app.
- **Role mapping:** configuration in the SaaS app or connector that translates membership into entitlements.

A user in an assignment group might get an account created without receiving business permissions yet. A group synced to the SaaS app likewise does not guarantee members are permitted to export data.

## 7. SCIM Endpoints and Discovery

A SCIM 2.0 service provider typically exposes relevant resources and endpoints such as:

| Endpoint | Purpose |
|---|---|
| `/Users` | List, search, or create Users |
| `/Users/{id}` | Read/update/replace/delete a specific User |
| `/Groups` | List, search, or create Groups |
| `/Groups/{id}` | Read/update/replace/delete a specific Group |
| `/ServiceProviderConfig` | Advertises provider capabilities, e.g., PATCH, bulk, filter, etag |
| `/ResourceTypes` | Lists resource types and associated schemas/extensions |
| `/Schemas` | Queries supported attribute schema definitions |
| `/.search` per resource if supported | Search via POST when required by profile |

Base paths like `https://crm.example/scim/v2` are only examples. Some apps place endpoints under a tenant or different path. Clients must use **configured/trusted addresses**.

### 7.1. Discovery Before Syncing

Before deploying, verify:

- Does the provider support `PATCH`?
- Are `filter` and `sort` supported as needed?
- Are `etag` and conditional requests supported?
- Is `bulk` supported and what are the operation limits?
- Which attributes/extensions exist, and which fields are readOnly or immutable?
- How do groups, nested groups, and `members` operations behave?
- What HTTP status and error contract does the provider use?
- What credentials/scopes are needed to call the SCIM API?

**Never build a connector assuming every capability is enabled.** SCIM standardizes representation and protocol; providers may advertise optional capabilities.

## 8. Core HTTP Operations

| Method | Common Meaning | Notes |
|---|---|---|
| `POST /Users` | Create a new User | Must handle `userName`/mapping collisions to prevent duplicates |
| `GET /Users/{id}` | Read a User | Verify real ID at target |
| `GET /Users?filter=...` | Search Users by filter | Check provider support and syntax |
| `PUT /Users/{id}` | Replace representation per provider/SCIM PUT semantics | Avoid unintentionally dropping attributes if policy is unclear |
| `PATCH /Users/{id}` | Partial update, e.g., changing `active` | Must use SCIM PatchOp, not arbitrary JSON Patch |
| `DELETE /Users/{id}` | Delete User per supported behavior | May affect data; not automatically the optimal Leaver action |
| `PATCH /Groups/{id}` | Add/remove membership | Must verify member IDs and actual role mappings |
| `POST /Groups` | Create a Group | Not all applications allow creating groups via SCIM |

### 8.1. Creating a User

Abbreviated request example:

~~~http
POST /scim/v2/Users HTTP/1.1
Host: crm.example
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "emp-1042",
  "userName": "an@corp.example",
  "name": {
    "givenName": "An",
    "familyName": "Nguyen"
  },
  "active": true
}
~~~

The token in the example is a placeholder; **never use real secrets in lessons or logs**. A successful response may return `201 Created` along with the provider-assigned resource/ID. The client must store the target `id` to update the right object in subsequent calls.

### 8.2. Reading a User and Verifying the ID

~~~http
GET /scim/v2/Users/f9ab-12 HTTP/1.1
Host: crm.example
Authorization: Bearer <provisioning-access-token>
Accept: application/scim+json
~~~

If the provider returns `404 Not Found`, **you cannot yet conclude** the user has been completely revoked: you might be querying the wrong tenant/ID, the user might have another account, or the endpoint might not reflect actual state yet.

### 8.3. Filtering Resources

SCIM defines filter operators such as `eq`, `co`, `sw`, `pr`, and logical combinators within supported scope. Illustrative expressions:

~~~text
userName eq "an@corp.example"
active eq true
department eq "customer-support"
~~~

The client must URL-encode filters in query strings and verify which attributes/conditions the provider advertises as supported. Do not query by email and assume the returned account belongs to the right identity without source/target ID correlation.

### 8.4. Pagination

When results span many accounts, SCIM supports `startIndex`, `count`, `totalResults`, and the `ListResponse` return format. Example:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:ListResponse"
  ],
  "totalResults": 230,
  "startIndex": 1,
  "itemsPerPage": 2,
  "Resources": [
    { "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"], "id": "u-1", "userName": "user1@corp.example" },
    { "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"], "id": "u-2", "userName": "user2@corp.example" }
  ]
}
~~~

In practice, **never assume a single GET returns the full inventory**. Proper pagination is essential for Leaver reconciliation, detecting orphan accounts, and avoiding missed accounts.

## 9. PATCH in SCIM: Updating Individual Attributes

SCIM PATCH uses the schema `urn:ietf:params:scim:api:messages:2.0:PatchOp` with operations such as `add`, `replace`, and `remove`.

### 9.1. Disabling a User via PATCH

~~~http
PATCH /scim/v2/Users/f9ab-12 HTTP/1.1
Host: crm.example
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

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
~~~

If the provider supports `active`, this request expresses the intent to transition the account to an inactive state according to target semantics. **Do not conclude it has revoked all access tokens, sessions, local passwords, or API keys.** This is a provisioning action, not complete deprovisioning evidence.

### 9.2. Adding a Member to a Group

~~~http
PATCH /scim/v2/Groups/g-support-hn HTTP/1.1
Host: crm.example
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        { "value": "f9ab-12", "type": "User" }
      ]
    }
  ]
}
~~~

SCIM PATCH has specific rules for operation paths, value paths, and removing values; removing membership must select the exact member resource. Clients should test against provider capabilities to avoid accidentally removing the entire Group or other members.

### 9.3. When to Use PUT Instead of PATCH

`PUT` replaces the resource representation according to defined semantics. If a body omits attributes, the provider may handle missing attributes per its schema/mutability rules and contract. Therefore, for small updates like `active`, `department`, or membership, **PATCH is usually more convenient** when supported.

If the provider does not support PATCH, the connector must handle PUT carefully: read the state, rebuild a valid representation, manage concurrency, and perform readback afterward. Never send a body missing multiple fields assuming the provider will preserve all existing fields.

## 10. Joiner: How SCIM Helps Provision New Accounts

**Joiner** is the phase when an individual is verified and joins the organization. SCIM coordinates creating the account in the target application, but the decision of **who gets provisioned and when** must come from IAM/HRIS/application owners.

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / IdP Provisioning
    participant CRM as SCIM Provider CRM
    participant A as Audit / Reconciliation
    HR->>IAM: New employee, identity ID, effective date
    IAM->>IAM: Verify identity, group/role policies
    IAM->>CRM: POST /Users with externalId and required data
    CRM-->>IAM: Resource ID or error to handle
    IAM->>CRM: PATCH /Groups when policy requires
    CRM-->>IAM: Update result
    IAM->>CRM: GET /Users/{id} and check membership
    CRM-->>IAM: Actual state
    IAM->>A: Record mapping, timestamp, approval, and readback
~~~

### 10.1. Required Joiner Steps

1. Authoritative source confirms identity, worker type, start date, and stable ID.
2. IAM determines which SaaS apps **need to be provisioned**, rather than creating accounts everywhere automatically.
3. Compute groups/roles by job function and obtain approvals for sensitive permissions.
4. Search for existing target accounts via the correlation table/trusted ID to prevent duplicates.
5. Send `POST /Users` or update the resource if it already exists per verified workflow.
6. Store target `id` alongside `externalId`/identity ID and tenant/provider.
7. Sync memberships and verify role mappings according to SaaS capabilities.
8. Respect the effective date; accounts may be staged early, but access must follow policy.
9. **Readback:** verify actual account/membership state rather than trusting the dispatched command alone.
10. Log the event, outcome, and owner; never store raw SCIM admin tokens.

### 10.2. JIT Provisioning Differs from SCIM Provisioning

Some applications use **Just-In-Time (JIT) provisioning**: creating a user when they first sign in via SSO. Unlike proactive SCIM, JIT depends on a login event.

Enterprises can use both, but must avoid:

- SCIM and JIT creating **two accounts** for the same person.
- JIT automatically assigning admin privileges from unapproved claims.
- Accounts being created only on login, with **no way to revoke on time during Leaver** when the user stops logging in.

Do not assume SCIM automatically performs JIT or vice versa.

## 11. Mover: Updating Attributes and Revoking Old Permissions

**Mover** can involve changing department, branch, project, role, manager, or contract term. This is where residual access easily accumulates if the system only adds new permissions.

Example of An transferring from Hanoi to Da Nang:

| State | Hanoi Group | Da Nang Group | Correct Data Access |
|---|---|---|---|
| Before Mover | Yes | No | Hanoi data only |
| Target state | No | Yes | Da Nang data only |
| Incorrect execution | Yes | Yes | Could view both locations |

### 11.1. Mover Workflow

1. Confirm the Mover event, user ID, effective time, and source of new attributes.
2. Compute expected group/role state under RBAC/ABAC.
3. Read current target state, including nested groups if used by the product.
4. Remove obsolete memberships/permissions; add required memberships for the new scope.
5. Update User `department`, `manager`, `active`, or relevant attributes if supported by the provider.
6. Check SoD: do not retain two conflicting roles without approval/controls.
7. Reconcile that permissions in the SaaS app are accurate; do not compare source groups alone.
8. Evaluate whether tokens/sessions/local roles still retain old privileges.

**Important:** SCIM may update group membership successfully while roles granted by a local administrator or direct grants remain. Those permissions must be governed separately.

### 11.2. Do Not Ignore Latency and Caching

If an employee changes department at 09:00 while the connector runs hourly, the SaaS app may hold stale data. IAM policy must specify **maximum latency for permission changes** based on risk. For production access or sensitive data, immediate restriction measures may be required instead of waiting for batch provisioning.

### 11.3. Changing Manager Does Not Change Identity

Changing `manager`, `department`, `userName`, or email does not automatically require deleting a User and creating a new one. Prefer updating the same resource ID when policy allows, to preserve audit history and avoid orphaned permissions in an old account.

## 12. Leaver: SCIM Participates in Revocation Without Replacing Full Deprovisioning

During **Leaver**, the organization wants to block all access paths for someone whose relationship has ended. SCIM is commonly used to send `active=false`, remove memberships, or process the account per application policy.

~~~mermaid
flowchart TD
    A[HRIS reports Leaver and effective time] --> B[IAM verifies identity + target]
    B --> C[IdP blocks new authentication]
    B --> D[SCIM disables User and updates Groups]
    B --> E[Revoke roles/credentials outside SCIM scope]
    C --> F[Reconcile logins and sessions/tokens]
    D --> G[Read back User / Group at SaaS]
    E --> H[Check direct grants, local accounts, API keys]
    F --> I{All access paths per policy blocked?}
    G --> I
    H --> I
    I -- Not yet / unclear --> J[PARTIAL, containment and escalation]
    I -- Verified --> K[VERIFIED, record audit]
    J --> G
~~~

### 12.1. Disable, Delete, and Remove Membership Are Three Different Actions

| Action | Can Achieve | Does Not Guarantee by Itself |
|---|---|---|
| `active=false` | Updates User status in SCIM provider per contract | That all sessions/refresh tokens/API keys are invalidated |
| Remove Group membership | User is no longer in that target group | No direct grants or roles from other groups remain |
| `DELETE /Users/{id}` | Deletes resource per provider semantics | Related data/accounts were properly handed over |
| Lock IdP/SSO | Blocks new sign-ins or token issuance via IdP | SaaS has no existing old sessions left |
| Revoke app credentials/sessions | Blocks corresponding access paths | All other systems have also been revoked |

**Do not assume `DELETE` is always the best choice for Leaver.** Some systems must retain disabled accounts for document handover, history preservation, or retention compliance.

### 12.2. Failed Revocation Must Be Visibly Tracked

If a SCIM endpoint is unavailable or there is no evidence of target state, never mark `COMPLETED`. Keep it `PENDING_VERIFICATION`, `PARTIAL`, or `ESCALATED` per workflow and trigger compensating controls if sensitive access remains open.

### 12.3. Prevent Stale Events from Re-Granting Access After Leaver

A delayed Mover job could send `active=true` and add groups right after Leaver disabled the user. Workflows must evaluate **current** HR status, event version, and effective date before applying retries. Never trust “last event received” as truth if queues can deliver out of order.

## 13. SCIM Groups and RBAC/ABAC Models

SCIM provides Groups/memberships, yet **does not prescribe a single unified RBAC semantics for every application**.

### 13.1. Mapping Groups to Roles

| IAM-Managed Group | SCIM Action | SaaS Role/Permission (per Target Config) |
|---|---|---|
| `app-crm-users` | Create/keep User in provisioning scope | Allowed to sign in if other conditions are valid |
| `crm-support-hn` | Sync members of corresponding Group | Handle Hanoi tickets |
| `crm-report-viewer` | Sync membership | View reports per policy |
| `crm-export-approved` | Sync group after approval | Export data within approved time/scope |

The mapping above is **only a business example**. SaaS apps may require separate configuration or role APIs. Never assume a group named `admins` grants admin, nor trust a partner-named group as internal administrative privilege.

### 13.2. ABAC Still Evaluates Specific Resources

A User with role `crm.support-agent` cannot automatically read every customer record. The API must check branch, tenant, owner, classification, and action per resource.

~~~text
function canReadCustomer(user, customer):
    if user.status != ACTIVE:
        return DENY
    if not user.hasRole("crm.support-agent"):
        return DENY
    if user.tenantId != customer.tenantId:
        return DENY
    if user.region != customer.region:
        return DENY
    return ALLOW
~~~

This is pseudocode. Attributes must come from trusted sources; never trust a client sending `region=ALL` or `role=admin`.

### 13.3. Computing Effective Permissions Matters More Than Source Groups

A User may receive permissions from:

- Synced SCIM Groups.
- Nested groups, if implemented by the application.
- Roles granted directly by an application admin.
- Resource or document sharing permissions.
- Roles in cloud, database, or separate local accounts.
- Tokens/sessions issued under an older state.

Therefore, **removing a member from a Group does not prove all effective permissions are gone**. IAM must read back target entitlements or run checks commensurate with risk.

## 14. Event Sync and Reconciliation

SCIM provides a protocol for clients to manipulate resources. **It does not force every provider to emit HR change events, nor does it mandate a real-time sync queue**.

An operational system may combine:

- Events from HRIS/IGA triggering provisioning.
- Scheduled batches for targets lacking event notifications.
- Retries when APIs experience transient failures.
- Periodic reconciliation to detect drift, orphan accounts, and residual access.
- Manual tickets for targets lacking full SCIM support.

### 14.1. Desired State vs. Observed State

Separate:

- **Desired state:** account/group state **permitted** by the authoritative source and JML policy.
- **Observed state:** account/group state **currently seen** when reading from the SCIM provider.
- **Effective access:** permissions the user/workload **can actually exercise** across roles, sessions, and resource policies.

Reading `active=false` from a SCIM provider is evidence of **one account attribute state**, but may not suffice to prove **effective access** across all access paths.

### 14.2. Example Reconciliation Algorithm

~~~text
function reconcileScimAccount(identity, provider):
    desired = computeDesiredState(identity, currentLifecyclePolicy)

    targetId = resolveMappedProviderId(identity, provider)
    observed = provider.readUser(targetId)

    if observed is NOT_FOUND:
        if desired.accountShouldExist:
            createApprovedAccount(identity, provider)
        else:
            markTargetVerifiedIfNoOtherMappedAccountExists()
        return

    if not matchesDesiredAccountState(observed, desired):
        applySafeScimPatchOrUpdate(observed, desired)

    latest = provider.readUser(targetId)
    verifyUserAndGroupState(latest, desired)

    if hasUnverifiedEffectiveAccess(identity, provider):
        markTarget("PENDING_VERIFICATION")
        escalateIfDeadlineOrRiskRequires()
    else:
        markTarget("VERIFIED")
~~~

This pseudocode does not solve all race conditions, eventual consistency, or real-world revocation policies. In particular, handling `NOT_FOUND` must verify **the right tenant and ID**, never assuming “deletion succeeded” when querying the wrong account.

## 15. Error Handling, Retries, and Idempotency

A safe SCIM connector must distinguish between **dispatched command**, **technical response**, and **verified target state**.

| Situation | Risk | Appropriate Action |
|---|---|---|
| Timeout after POST to create User | Provider may have created the account while response was lost | Readback by ID/correlation; do not blindly create duplicates |
| HTTP 401 | Invalid or expired SCIM admin token | Check credential/rotation; do not endlessly retry a bad token |
| HTTP 403 | Connector lacks permissions/scopes | Investigate API permissions and approving owner |
| HTTP 404 | Wrong ID, tenant, or missing resource | Check mapping; avoid concluding deprovisioning succeeded |
| HTTP 409 | Uniqueness conflict/collision depending on endpoint | Inspect existing account; avoid mis-linking by email |
| HTTP 412 | Can occur when conditional update fails | Read latest version and reconcile before writing again |
| HTTP 429 | Rate-limited per service policy | Backoff, respect quota, `Retry-After` when provided |
| HTTP 5xx | Provider error or uncertain execution state | Bounded retry and readback |
| HTTP 2xx / 204 | API responded per operation semantics | Readback; do not assume app permissions disappeared |
| Out-of-order events | Old Mover could re-grant after Leaver | Rely on lifecycle version and authoritative source |

Status codes must be interpreted according to **HTTP, SCIM error responses, and the provider's actual contract**, rather than assigning one single cause to every situation.

### 15.1. Idempotency to Prevent Duplicate Provisioning

A Joiner event may be redelivered. If `POST /Users` creates a new user every time it runs, the organization ends up with duplicate accounts and won't know which one to disable on Leaver.

Measures:

1. Use **event ID** and stable identity ID to detect duplicate events.
2. Persist **source identity → provider resource ID** mappings per tenant.
3. Before creating, search for existing accounts via reliable correlation.
4. For updates, use operations targeting desired state rather than unchecked “append permission”.
5. On timeout, read back before deciding to retry.
6. Never re-provision a User already marked Leaver because an old Joiner job ran late.

### 15.2. Concurrency and ETag

If the provider supports `meta.version`/ETag per contract, the client can use conditional requests like `If-Match` to avoid overwriting a newer update with stale data.

On precondition failures, fetch the current version and recompute the operation—never disable version checks just to make requests “succeed” quickly.

### 15.3. Error Queues and Ownership

When retries exceed thresholds or permanent errors occur, place the task into a state with an **accountable owner, risk level, deadline, and evidence**. Never let failed jobs vanish from dashboards; for Leaver, that can mean an account stays active for days.

## 16. Securing SCIM APIs and Connectors

SCIM APIs often hold bulk User/Group management privileges. Compromised credentials can allow attackers to create accounts, reactivate departed users, or add users to high-privilege groups.

### 16.1. Baseline Controls

- Use **HTTPS/TLS** with verified endpoints.
- Protect API tokens/OAuth client credentials in an appropriate secret manager.
- Grant SCIM admin scopes/roles under **least privilege**; separate connectors across environments/tenants where appropriate.
- Restrict source IP/network paths and apply additional protections if supported by the provider.
- Never log access tokens, secrets, passwords, or unnecessary raw HR data.
- Verify the exact tenant, issuer/provider, and resource ID before updating.
- Apply approval/change control for privileged groups.
- Monitor for unusual user additions, `active` re-enables, or group changes.
- Revoke/rotate credentials when connectors or administrators change.
- Reconcile all sensitive creation, update, and deactivation operations.

### 16.2. SCIM Does Not Determine Connector Permissions by Itself

The SCIM RFCs do not replace authentication/authorization for the SCIM API itself. A provider may use OAuth 2.0 bearer access tokens, mTLS, or other supported mechanisms; clients must follow the service contract.

**Operator MFA** may be required when signing into a console to alter provisioning settings. However, an automated connector typically uses **machine authentication** and should not require an employee to tap TOTP for every job run.

### 16.3. Preventing Mass Assignment and Unauthorized Attribute Changes

Clients/proxies must not allow regular users to self-select `department`, `active`, `manager`, or attributes used for authorization. Providers must also restrict writable fields per schema, mutability, and client permissions.

If a self-service form lets a user change `department=finance` and a dynamic group grants export permissions, **a successful SCIM sync still results in an authorization vulnerability**. The flaw lies in **attribute source and authority**, not whether the HTTP PATCH was valid.

## 17. SCIM for Service Accounts and Non-Human Identities

SCIM is most commonly used to provision human user accounts and Groups. It is **not the default standard for managing every service principal, API key, certificate, workload identity, or cloud role**.

For a bot such as `invoice-exporter-prod`, the organization needs to know:

- Stable principal/workload ID, technical owner, and business owner.
- Required API/data permissions; audience, scope, tenant, and environment.
- Workload authentication mechanism, such as certificates, workload federation, or protected secrets.
- Secret/trust lifetime and rotation schedule.
- Which permissions are managed by SCIM/Groups (if any) and which by other APIs/cloud IAM.
- How to handle team transfers, environment changes, or decommissioning.

### 17.1. Workload Joiner–Mover–Leaver

- **Joiner:** create service principal, grant least privilege, register owner, scope, and trust.
- **Mover:** change API, tenant, owning team, secret, or role; revoke obsolete permissions.
- **Leaver:** revoke credentials, roles, trust, API grants, and secrets; verify at every target.

If a bot's owner is an employee who leaves, **do not automatically delete a bot serving valid operations**. First determine whether to hand over the workload to another owner or retire it, then revoke the departed individual's personal permissions and rotate/manage credentials per policy.

## 18. Auditing, Privacy, and Operational Metrics

### 18.1. Minimum Audit Record

A SCIM event should be traceable for:

- Internal identity ID and target provider/tenant.
- SCIM resource ID, `externalId`, or appropriate correlation; without exposing excess sensitive data.
- JML source/event ID, policy version, and effective timestamp.
- Operation type: `CREATE`, `UPDATE`, `GROUP_MEMBERSHIP_CHANGE`, `DISABLE`.
- Authoritative person or system requesting/approving.
- Dispatch time, response, errors/retries, and correlation ID.
- **Readback:** actual account/group state observed at the target.
- Non-SCIM permissions requiring handling and exception status.
- Owner of incomplete tickets, SLA deadline, and closure time.

Example audit record:

~~~json
{
  "eventId": "scim-jml-2026-001",
  "sourceIdentityId": "emp-1042",
  "targetProvider": "crm-tenant-a",
  "targetScimResourceId": "f9ab-12",
  "lifecycleEvent": "MOVER_REGION_CHANGE",
  "operation": "GROUP_MEMBERSHIP_RECONCILIATION",
  "desiredGroups": ["g-support-dn"],
  "removedGroups": ["g-support-hn"],
  "executionStatus": "SUCCESS",
  "verificationStatus": "PENDING_TARGET_READBACK",
  "policyVersion": "iam-scim-v3",
  "correlationId": "CHG-01204"
}
~~~

The data above is **illustrative only**. `executionStatus=SUCCESS` does not prove `verificationStatus=VERIFIED`. Never log SCIM bearer tokens, passwords, private keys, session cookies, or unnecessary raw PII.

### 18.2. Metrics to Track

| Metric | Meaning | Crucial Distinction |
|---|---|---|
| Time from Joiner to account ready | Supports day-one readiness | Account creation differs from accurate permissions |
| Time from Mover to new/old permissions accurate | Role-change synchronization quality | Attribute update alone is insufficient |
| Time from Leaver to verified revocation | Reduces residual access window | API response differs from effective access |
| Orphan or duplicate account count | Account correlation quality | Verify before deleting |
| Connector error rate and oldest pending | Detects backlogs or outages | Separate transient errors from permanent failures |
| Percentage of cases with readback | Ability to confirm target state | Never treat unverified cases as VERIFIED |
| Unowned groups/mappings count | Ungoverned access risk | Do not bulk-delete when dependencies exist |
| Residual access count after Mover/Leaver | Real security exposure | Are direct grants/local roles/tokens included? |
| Overdue exceptions count | Control debt requiring remediation | Every exception needs an owner/TTL |

## 19. Case Study: Deploying SCIM for a CRM Across Three JML Phases

An enterprise uses HRIS → IAM/IdP → SaaS CRM. The CRM exposes SCIM 2.0 User/Group and authenticates users via OIDC SSO. Both serve **two distinct flows**.

### 19.1. Joiner — An's First Day in Support

1. HRIS creates ID `emp-1042`, active from effective date, department `support`, region `HN`.
2. IAM determines An needs CRM, mapped to group `crm-support-hn`.
3. SCIM client creates the User, saving `id=f9ab-12`, `externalId=emp-1042`.
4. SCIM client adds the CRM Group member using the provider ID.
5. CRM configures role mapping for handling Hanoi tickets.
6. IdP supports An's SSO login under MFA policy, yet **CRM API must still authorize per specific ticket**.
7. IAM performs readback on account and group; audit logs the result.

**Negative test:** An must not read Da Nang tickets merely because they have an account and succeeded at SSO login.

### 19.2. Mover — Transferring to Da Nang

1. HRIS emits new region `DN` with effective time.
2. IAM computes target state: remove HN group, add DN group.
3. Connector updates support attributes and memberships in CRM.
4. IAM verifies HN Group removed An and DN Group added An.
5. CRM verifies data role/tenant, handles local grants and old sessions per policy.
6. If HN role persists via another source, workflow stays **PARTIAL** to remediate residual access.

**Negative test:** API blocks access to Hanoi records after the effective transfer time per policy.

### 19.3. Leaver — Contract Termination

1. HRIS confirms An's departure.
2. IdP blocks new SSO logins.
3. SCIM sends PATCH `active=false` and removes memberships per policy, or runs the SaaS-supported deprovision action.
4. Application revokes sessions/tokens and direct grants via its own mechanisms.
5. IAM performs readback of target User/groups and checks effective access appropriately.
6. If any target remains unconfirmed, open a ticket with an owner rather than marking complete.

**Takeaway:** SCIM automates User/Group data changes, but **actually blocking access** requires coordinating IdP, apps/APIs, sessions, and entitlement reviews.

## 20. Common Misconceptions About SCIM

**“SCIM is a sign-in protocol like OIDC.”** No. OIDC/SAML handle federated authentication; SCIM is primarily for identity resource provisioning and management over HTTP.

**“Enabling SCIM means SaaS automatically revokes all sessions on Leaver.”** Not by default. `active=false` does not equate to wiping all tokens/cookies, local logins, API keys, and direct roles.

**“`externalId`, `id`, and `sub` are always identical.”** No. They belong to different identifier/ownership domains and must be mapped safely.

**“A SCIM Group equals an RBAC role in every app.”** No. Providers may require separate role mappings; resource authorization remains the target system's responsibility.

**“Searching target accounts by email alone is safe.”** No. Emails change or get recycled; prevent mis-linking and account takeover.

**“SCIM requires every provider to support PATCH, Bulk, and all filters.”** No. Check capability discovery and contract documentation.

**“HTTP 200/204 means all permissions are gone.”** No. Reconcile resources and effective access at the target.

**“Deleting a group in the IdP guarantees SaaS permissions are gone.”** Not if local roles, direct grants, nested memberships, or old tokens remain valid.

**“For Leaver, just DELETE the User.”** No. Deletion can impact required historical records, and sessions/tokens may still need separate handling.

**“Every service account uses SCIM.”** No. Service principals and workloads often have separate APIs/trust/credential lifecycles and must be governed as technical principals.

## 21. Self-Check Scenarios

### Scenario A: Duplicate Account After Timeout

IAM sends `POST /Users`, and the request times out. The worker plans to retry immediately without checking.

**Analysis:** The provider may have created the User. Search for the right resource via trusted mapping/correlation and read state before retrying to avoid creating duplicates.

### Scenario B: Mover Only Adds the New Group

An transfers HN → DN. The connector adds DN Group but leaves HN Group intact.

**Analysis:** Old permissions persist; compute desired membership, remove HN, inspect actual CRM roles/permissions, and govern any approved transition window.

### Scenario C: Leaver Marked Completed Too Early

SCIM returns `204 No Content` after PATCH `active=false`, yet the SaaS app still accepts a valid session cookie.

**Analysis:** The SCIM task succeeded within the scope of updating the User, but Leaver still requires session and app permission handling. Do not declare full revocation.

### Scenario D: User Self-Changes Department

An employee changes `department` to `finance` in a portal; the attribute syncs via SCIM, and the target grants data export access.

**Analysis:** Wrong authoritative source and permission mapping. Attributes driving permissions must be controlled/approved; SCIM only transports data and does not judge legitimacy.

### Scenario E: `externalId` Set to Old Email

When a user changes email, the connector fails to find the account and creates a new one while the old one stays active.

**Analysis:** Never use mutable email as the sole identity key; maintain a stable correlation ID, detect stale accounts, and deprovision per policy.

### Scenario F: Service Account Owned by a Departed Employee

A production bot still needs to run, but its owner is a Leaver employee. IT plans to delete the entire bot to be safe.

**Analysis:** First confirm business need and hand over ownership, then revoke personal credentials and manage the service principal separately; do not disrupt valid workloads uncontrollably.

## 22. SCIM Provisioning Implementation Checklist

When integrating an application into IAM via SCIM, answer:

1. **Identity source:** Which HRIS/IGA/IdP is authoritative and which source ID is stable?
2. **Scope:** Which Users/Groups require provisioning; who approves sensitive permissions?
3. **SCIM version/capabilities:** Which SCIM 2.0 endpoints and discovery resources does the provider implement?
4. **Schema:** Which attributes/extensions are required, readOnly, mutable, or unique?
5. **Correlation:** Is there a per-tenant mapping between source identity ↔ provider `id`/`externalId`?
6. **Deduplication:** Do POST/retries detect existing accounts and prevent email mis-linking?
7. **Connector authentication:** Are API tokens/credentials protected, least-scoped, and rotated?
8. **Joiner:** Are accounts created on the effective date with baseline permissions and role owners?
9. **Groups:** Are assignment groups, group sync, and role mappings clearly distinguished?
10. **Mover:** Are both new additions and old removals handled, including nested groups and SoD?
11. **Leaver:** Are `active=false`, disable/delete, groups, roles, and sessions/tokens handled separately?
12. **SSO/OIDC:** Is authentication sign-in properly separated from SCIM provisioning?
13. **RBAC/ABAC:** Do target APIs enforce permissions by tenant, resource, and action rather than group presence alone?
14. **Provider limits:** Are PATCH/filter/bulk/etag supported, and are quotas/pagination handled properly?
15. **Retries:** Are timeouts, 409/412, 429, and permanent errors classified and idempotent?
16. **Stale events:** Are old Mover/Joiner jobs blocked from reactivating access after Leaver?
17. **Reconciliation:** Are desired/observed/effective access compared periodically?
18. **Non-human identities:** Do service accounts, certificates, and workload trusts have separate owners/lifecycles?
19. **Audit:** Are event IDs, mappings, policies, approvals, commands, and readback states fully logged?
20. **Privacy:** Is data shared via SCIM minimized and protected?
21. **Incomplete errors:** Are PENDING/PARTIAL/ESCALATED states, owners, SLAs, and alerts defined?
22. **Completion evidence:** Is actual state verified at the SaaS app instead of trusting API responses alone?

---

**Key Takeaway:** **SCIM is the standard for exchanging and managing identity resources over HTTP**, especially **Users, Groups, and memberships** between provisioning systems and target applications. It automates **Joiner–Mover–Leaver**, but it is not an SSO protocol, does not replace RBAC/ABAC, and does not automatically revoke all tokens/sessions or out-of-band permissions. Effective SCIM deployment requires **stable identifiers, authoritative mappings, secure connectors, idempotent retries, state reconciliation, and auditing** to reduce orphan accounts and **residual access**.

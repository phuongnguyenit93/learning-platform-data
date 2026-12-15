# Partner Access Scope: Defining Partner Access Boundaries in IAM

## 1. What is partner access scope?

In **Identity and Access Management (IAM)**, **partner access scope** is the set of **access boundaries approved by a resource-owning organization for a partner and the principals representing that partner**. Scope does not merely state "partner B is allowed into application A," but must answer specifically:

- **Who** represents B: employees, guest accounts, user groups, API clients, or workloads?
- **Under which relationship**: which contract, service, project, or data-sharing agreement between A and B?
- **Where**: which tenant, sub-organization, project, staging/production environment, application, data store, or resource group?
- **Doing what**: reading, creating, updating, approving, deleting, exporting data, or administering?
- **For how long**: when does access begin, when does it end, and does it need renewal and review?
- **Under what conditions**: strong authentication, approved ticket, trusted device, usage purpose, and data policy?

**Example:** Company A provides an order management platform for multiple distributors. Company B collaborates on project P42 under `tenant-B`; three B employees need to view reports, while one B integration updates order statuses. Proper scope means **humans hold read-only access to P42 reports; the client updates status only for orders assigned to B; any access to `tenant-C` or system administration must be denied**.

Partner access scope is part of the **Joiner–Mover–Leaver identity lifecycle**:

1. **Joiner:** verify the relationship with B, define least-privilege scope, provision identity and matching permissions.
2. **Mover:** when work, contract, or role changes, recalculate scope; revoke old limits that are no longer valid.
3. **Leaver:** when a user leaves a project or the partner ends the relationship, revoke the exact permission set and verify no residual access remains.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, scope bridges **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual access governance**.

### Distinguishing authentication from access boundaries

A B employee signing in successfully via SSO through B's IdP only gives A a basis to **verify identity**. That user holding a `viewer` role is also insufficient to know **which tenant's reports** they may view. Resource owner A must decide and enforce permissions per specific object.

| Concept | Question answered | What it does not guarantee |
|---|---|---|
| Authentication | Who proved identity via which source? | Does not grant resource permissions |
| Federation trust | Which IdP's evidence does A accept? | Does not allow all users of that IdP into A |
| Partner membership | Does the principal belong to an approved relationship/partner? | Does not grant all roles inside the tenant |
| RBAC role | Which group of actions may be granted? | Does not always specify objects, tenant, expiry |
| ABAC policy | Which context and attributes must hold? | Needs trusted attribute sources and backend enforcement |
| Partner access scope | What can the principal do, on what scope, until when? | Does not replace authentication or session management |

**Key rule:** never infer that resource access is permitted solely from an email domain, a validly signed token, a generic "partner" role, or an unhidden UI link.

## 2. Dimensions of access scope

Scope in B2B environments is typically the **intersection of multiple constraints**, not a single "partner active" flag.

| Scope dimension | Practical question | Illustrative value |
|---|---|---|
| Organization / partner | Which partner owns this access? | `partner-B` |
| Relationship / contract | Which contract forms the basis for access? | CTR-2026-042 |
| Principal | Which human or system? | `user-U`, `api-client-B1` |
| Tenant / account | Which data space? | `tenant-B` |
| Project / service | Which work item? | `project-P42` |
| Resource | Which specific object is permitted? | `report-845`, `order-332` |
| Action | Which specific operation? | `report.read`, `order.status.update` |
| Environment | Staging, sandbox, or production? | staging |
| Data classification / field | Which data may be used or exported? | Only reports stripped of sensitive fields |
| Purpose / workflow | Does it match collaboration purpose? | Order fulfillment |
| Time | Is it still within the approved window? | 30 days |
| Context / assurance | Requires MFA, privileged session, ticket? | MFA + ticket for production support |

### 2.1. Organization- and contract-level scope

Before granting permissions to an individual, IAM must confirm **partner B is a verified organization** and which contracts/relationships remain active. One partner may hold two contracts—for instance, logistics support P42 and software deployment P51. When P42 ends, locking B completely is unnecessary if P51 remains valid; however, **zero permissions derived from P42 may persist simply because B stays active on P51**.

Partner status, per-relationship status, and per-grant status should be separated. Checking only `partner.status = active` ignores whether a specific contract expired.

### 2.2. Tenant- and project-level scope

In **multi-tenant** applications, the tenant is usually a critical data boundary. A principal may hold access in `tenant-B` yet be barred from `tenant-C`, even with identically named roles. If a partner legitimately operates multiple tenants, IAM must model per-tenant memberships and never blindly merge grants.

Project scope can be narrower than tenant: B holds rights inside `tenant-B` yet may only read P42, with zero rights to P51. Project status and scope still require API-level validation.

### 2.3. Resource- and action-level scope

A `partner_viewer` role should not implicitly permit viewing every object. For example, user U is only permitted to:

- read project P42 reports;
- not read P51 reports;
- not download restricted-class data if policy forbids it;
- not update or delete reports;
- not edit membership lists or alter their own scope.

A resource could be a data row, order, folder, repository, API endpoint, or service. Define **resource ownership rules**: which tenant/project owns that resource, who holds decision authority, and what sensitivity level its contents carry.

### 2.4. Environment- and time-level scope

Staging operational permissions must not silently extend to production. For sensitive support privileges, **Privileged Access Management (PAM)** can grant **Just-in-Time (JIT)** elevation scoped by ticket, environment, and duration.

Distinguish:

- **Contract expiry:** end date of the collaboration relationship;
- **Membership expiry:** when a principal leaves the tenant/project;
- **Grant expiry:** when permissions on a resource/action expire;
- **Session lifetime:** lifetime of the application session;
- **Token expiry:** lifetime of an issued token;
- **Review due date:** deadline to reconfirm business need, not automatically identical to expiry.

Example: The contract has three months left, yet a production grant lasts only two hours. Extending the contract does not automatically extend the two-hour grant; conversely, terminating the contract must force re-evaluation of all dependent grants even if grant expiries have not elapsed.

## 3. Architecture for enforcing partner access scope

~~~mermaid
flowchart LR
    subgraph B["Partner Organization B"]
      HU["User B"]
      IDP["IdP B"]
      CLIENT["Workload B / API Client"]
      HU --> IDP
    end
    subgraph A["A's Platform"]
      RP["B2B Portal / RP / SP"]
      API["API Gateway / Resource Server"]
      REG["Partner, Contract, Membership Registry"]
      POL["Authorization Policy: RBAC + ABAC"]
      RES["Tenant / Project Resources"]
      AUD["Audit / Review / Reconciliation"]
      RP --> POL
      API --> POL
      POL --> REG
      POL --> RES
      RP --> AUD
      API --> AUD
      REG --> AUD
    end
    IDP -->|"OIDC / SAML when trusted"| RP
    CLIENT -->|"OAuth access token / mTLS if used"| API
    OWNER["Sponsor + Resource Owner A"] -->|"Approve scope and expiry"| REG
    SYNC["Provisioning Service"] -->|"SCIM if supported"| REG
~~~

Decisions must sit at the right layer:

1. **IdP and federation:** authenticate human identity via a trusted source; OIDC ID tokens/SAML assertions do not self-grant access to A's data.
2. **Partner/relationship registry:** bind principal to verified partner and contract.
3. **Membership and grant store:** hold approved permissions, expiries, owners, specific resources, and actions.
4. **Policy decision:** RBAC/ABAC combines principal, relationship, resource ownership, action, and context to produce allow/deny.
5. **Policy enforcement:** API/backend/resource server actively blocks invalid actions.
6. **Lifecycle and auditing:** update permissions on Joiner–Mover–Leaver events; reconcile expected permissions against actual target-system rights.

### 3.1. Principal, partner, and resource are three distinct keys

Do not equate **`partner_id`** with **IdP issuer**: one partner may switch IdPs or run multiple issuers, while multiple partners may share an IdP vendor. Use a stable internal `partner_id`, then map verified identity sources to partner/memberships.

With OIDC, external human principals are typically linked via the **(iss, sub) pair** after protocol-compliant token validation. For workloads, use a verified client or workload identity; never trust a caller-supplied `client_id` in the payload.

### 3.2. Recording resource ownership

A report might contain:

~~~json
{
  "resource_id": "report-845",
  "tenant_id": "tenant-B",
  "project_id": "P42",
  "classification": "internal-partner",
  "resource_owner_id": "owner-A-9"
}
~~~

The backend must fetch these attributes from system-managed storage, rather than relying solely on `tenant_id` or `project_id` submitted by an untrusted request. That forms the foundation for denying cross-tenant and cross-object access.

## 4. Relationship-bound authorization model

### 4.1. Proposed entities

| Entity | Meaning |
|---|---|
| Partner organization | Verified partner with stable `partner_id` identifier |
| Partner relationship | Contract, project, data scope, owner, and duration |
| Federated principal | Human or workload, origin identifier, and local ID |
| Membership | Principal bound to partner/tenant/project, status, and expiry |
| Entitlement / grant | Permitted actions/resources with conditions |
| Sponsor / resource owner | Who attests business need, who approves resource permissions |
| Audit/review record | Event source, approvals, changes, revocations, outcomes |

Sometimes a **role assignment** already embeds scope; other times scope is modeled as a separate grant. What matters is **traceability along grant -> principal -> partner -> contract -> resource owner**, enabling selective revocation when one relationship ends.

### 4.2. Permission record example

The YAML sample below is an explanatory model, not a standard SCIM/OAuth schema:

~~~yaml
grant:
  grant_id: "grant-P42-U"
  principal_id: "external-user-U"
  principal_kind: "human"
  partner_id: "partner-B"
  relationship_id: "CTR-2026-042"
  tenant_id: "tenant-B"
  project_ids:
    - "P42"
  resource_types:
    - "order-report"
  allowed_actions:
    - "reports.read"
  environments:
    - "staging"
  sponsor_id: "sponsor-A-17"
  approved_by: "owner-A-9"
  status: "active"
  valid_until: "2026-12-31T00:00:00Z"
  review_due: "2026-12-01T00:00:00Z"
~~~

Principal and partner identifiers must be verified at provisioning and during authorization decisions. A caller cannot pick another `partner_id` to borrow that partner's grants.

### 4.3. Permission matrix: same partner, different purposes

| Principal | Partner | Tenant / project | Action | Environment | Duration |
|---|---|---|---|---|---|
| Employee U | B | `tenant-B` / P42 | `reports.read` | staging | 30 days |
| Engineer V | B | `tenant-B` / P42 | `support.ticket.read` | staging | 14 days |
| Client W | B | `tenant-B` / P42 | `orders.status.update` | approved production API | Per contract, with review |
| Employee X | C | `tenant-C` / P51 | `reports.read` | production | 30 days |

U cannot use the viewer role to access C's reports; V cannot write orders; W cannot use its machine token to access admin consoles or C's resources. Denied actions must be logged appropriately.

## 5. Relationship among OAuth scope, RBAC/ABAC, and partner scope

Systems often overload the word **scope**, yet meanings differ.

### 5.1. OAuth scope is not full business authorization

In OAuth 2.0, scope describes boundaries requested/issued for an **access token** per authorization server and resource server rules. For example, a token carrying scope `orders.read` may permit a class of order-reading operations.

However, seeing `orders.read` alone does not tell you:

- which partner or tenant owns the order;
- whether the caller holds an active contract;
- whether the principal holds rights on the exact requested order;
- whether the data/order is restricted by classification or project;
- whether access was suspended before the token expired.

Therefore, **the resource server must combine token validation, applicable OAuth scope, and partner/tenant/object authorization decisions**. Never use a scope string as global authorization across all tenants.

### 5.2. RBAC for action groups, ABAC for context

RBAC may define:

| Role | Basic actions |
|---|---|
| `partner_report_viewer` | `reports.read` |
| `partner_order_operator` | `orders.read`, `orders.status.update` |
| `partner_project_editor` | `documents.read`, `documents.update` |
| `partner_delegated_admin` | `members.read`, `members.manage` within delegated limits |

ABAC further constrains roles by `partner.status`, `relationship.status`, `resource.tenant_id`, `project_id`, resource classification, `valid_until`, authentication conditions, and environment.

**Example:** `partner_order_operator` may update status on P42 orders, but cannot alter pricing, payment info, ownership, or status on P51 orders unless those actions/resources were explicitly granted.

### 5.3. Delegated administration with permission ceilings

A partner may need to manage its own users: invite new B staff, remove departed B staff, or assign low-level roles. A may permit **delegated admin**, provided:

1. it operates only on memberships/tenants belonging to B;
2. it assigns only roles from an A-approved list;
3. it cannot self-grant global admin or exceed ceilings;
4. it cannot alter A's sponsor/resource owner without authorization;
5. every operation is audited and subject to review/expiry rules.

Member management rights do **not** automatically include reading all business data belonging to those members.

## 6. Designing backend authorization decisions

**The ultimate enforcement point of partner access scope is where the resource is consumed**, typically the API/resource server, database access layer, or target application. A UI hiding `tenant-C` menus does not stop user B from sending an HTTP request straight to a `tenant-C` endpoint.

### 6.1. Inputs to evaluate

| Category | Where to obtain attributes? | Example |
|---|---|---|
| Subject | Authenticated token/session and internal mapping | `principal_id`, `kind`, `partner membership` |
| Relationship | Trusted partner/contract registry | `partner.status`, `relationship.expires_at` |
| Permission | Governed grant store or policy engine | role, action, project, resource |
| Resource | Backend/database returning true ownership | `tenant_id`, `project_id`, classification |
| Context | Policy-trusted sources | timestamp, assurance, JIT approval |
| Request | Action caller attempts to perform | `reports.read` or `orders.update` |

**Never treat `project_id`, `tenant_id`, or `role` inside a request body as trusted truth**, because clients can tamper with those fields. The resource server must check against resource metadata and active grants.

### 6.2. Scope-checking pseudocode

~~~text
authorize(subject, action, resourceId, context):
    if not context.authentication_valid: DENY
    if subject.status != "active": DENY

    resource = load_resource_from_trusted_store(resourceId)
    if resource is missing: DENY

    membership = load_effective_membership(
        subject.principal_id, resource.tenant_id
    )
    if membership is missing or membership.status != "active": DENY

    partner = load_partner(membership.partner_id)
    if partner.status != "active": DENY

    relationship = load_relationship(
        membership.partner_id, resource.project_id
    )
    if relationship is missing: DENY
    if relationship.status != "active": DENY
    if now >= relationship.expires_at: DENY

    grant = load_grant(subject.principal_id, resource, action)
    if grant is missing or grant.status != "active": DENY
    if now >= grant.expires_at: DENY
    if action not in grant.actions: DENY
    if resource.tenant_id != grant.tenant_id: DENY
    if resource.project_id not in grant.project_ids: DENY
    if resource.environment not in grant.environments: DENY
    if not satisfies_data_and_risk_policy(subject, resource, context): DENY

    ALLOW
~~~

This is an illustrative model, not configuration for a specific framework. Real products may use RBAC, ABAC, a centralized policy engine, or a combination. Decisions must reflect **current relationships, permissions, and resources**; when required evidence is missing, deny by default per security policy.

### 6.3. Authentication before authorization

For humans using OIDC, the relying app must verify signature, issuer, audience, expiration, and protocol conditions, then bind the `(issuer, subject)` pair to a local principal. For SAML, verify assertion, issuer, audience, recipient, timing, and login flow bindings.

For APIs using OAuth access tokens, the resource server verifies trusted issuer/authorization server, signature or introspection depending on token type, audience/resource, expiry, and appropriate scope. These steps **do not replace** resource ownership checks.

### 6.4. Sample decisions

| Request | Conditions | Outcome |
|---|---|---|
| U reads P42 report of `tenant-B` | Valid identity, active B membership, active `reports.read` P42 grant | ALLOW |
| U reads P51 report of `tenant-C` | U only has B membership | DENY |
| U updates P42 report | U only has `reports.read` | DENY |
| U reads P42 report after grant expiry | Session alive yet grant no longer active | DENY |
| Client W calls `orders.status.update` for B | Valid audience/scope token, client belongs to B, matching order | ALLOW |
| Client W calls A's account admin API | Token lacks matching permission/entitlement | DENY |
| Delegated admin B assigns `global-admin` | Exceeds B's role ceiling | DENY |

### 6.5. Caution with caches, lifetimes, and inconsistent state

If policies are cached too long, a revoked grant may continue being allowed until cache expiry. Define consistency needs by resource sensitivity and design TTLs, invalidation, or status checks accordingly. Never claim "instant revocation" if self-contained tokens or downstream apps do not support it.

For sensitive access, consider re-checking rights before write operations and avoiding stale authorization outcomes when resource ownership just changed. Every optimization must be tested against **revoke, Mover, and tenant-change** cases.

## 7. Joiner: creating initial partner access scope

Partner-level and principal-level Joiner may not occur at the same time. Organization B being verified by A does not mean every employee of B gains access. Conversely, creating a guest record does not automatically create a role.

### 7.1. Relationship verification phase

Before granting scope:

1. Verify B's legal entity/organization, representative, and A's sponsor.
2. Identify shared contracts, services, tenants, and projects.
3. Classify data, actions, and environments needing access.
4. Designate a resource owner authorized to approve entitlements.
5. Define expiry, access review criteria, and revocation triggers.
6. Establish notification channels when B's staff resign or switch roles.

**Business trust, identity trust, and authorization must be handled independently.** A valid contract is the business basis; a trusted IdP authenticates humans; the resource owner/IAM decides permissions.

### 7.2. Identity creation and authorization phase

~~~mermaid
sequenceDiagram
    participant S as Sponsor A
    participant O as Resource Owner A
    participant IAM as IAM + Partner Registry
    participant IDP as IdP B
    participant API as App / API A
    actor U as User B
    S->>IAM: Request U for P42, reports.read, 30 days
    IAM->>O: Check tenant, data, scope, reason
    O-->>IAM: Approve bounded P42 permission
    IAM-->>U: Invitation or login instructions
    U->>IDP: Authenticate via trusted method
    IDP-->>IAM: Authentication result via federation flow
    IAM->>IAM: Link principal to partner/membership
    IAM->>API: Provision grant if integrated
    API-->>IAM: Confirm applied
    U->>API: Request P42 report
    API->>IAM: Check status and entitlement
    IAM-->>API: Allow or deny decision
~~~

The diagram is a logical flow; depending on architecture, the RP/SP app may directly receive and validate the ID token/assertion before calling IAM. Not every IdP/app shares the same roles or provisioning protocols.

### 7.3. Initial scope should follow least privilege

A good request includes: principal, `partner_id`, `relationship_id`, sponsor, resource owner, action, tenant, project, resource, environment, expiry, `review_due`, and justification.

**Good example:** Employee U of B only views P42 reports belonging to `tenant-B` for 30 days.

**Unsafe example:** Employee U of B is added to an `external-all-access` group with no expiry and no tenant checks.

For sensitive permissions like production admin, use separate approval workflows, ticket binding, and temporary privileges via PAM/JIT when appropriate.

### 7.4. Post-provisioning testing

- User from B can access exact P42 resources.
- Another B user without a grant gains no permissions despite successful SSO.
- User B cannot access resources belonging to C.
- Client W only holds approved actions and endpoints.
- Switching grant/contract status to suspended causes new requests to deny as designed.
- Logs record principal, tenant, resource, action, policy decision, and correlation ID.

## 8. Mover: updating scope when work changes

Mover is the stage most prone to **privilege accumulation**: old rights stay behind while new rights keep getting added.

| Event | Scope to re-evaluate | Action |
|---|---|---|
| U moves from P42 to P51 | Current projects, resources, and grants | Revoke unneeded P42, approve P51 |
| B receives an additional contract | Which relationship grants access; any tenant overlap? | Create separate relationship/grant; do not auto-extend old roles |
| B discontinues a service | Which grants depend on the stopped service? | Revoke exact portion, retain active relationships |
| U moves from viewer to editor | Do write/delete rights need fresh approval? | Review SoD, least privilege, and expiry |
| B changes IdP | Do new issuer/subject map safely? | Verified migration, never merge by email |
| Sponsor or resource owner changes | Who holds ongoing responsibility and authority? | Handover, recertification |
| Adding production environment | Does risk differ from staging? | Separate approval, optionally JIT/PAM |
| Workload switches APIs or endpoints | Do scope/audience/tokens need updates? | Register and test new rights, revoke old rights |

### 8.1. Revoke before accumulating permissions

Suppose U previously read P42 and moves to P51. Merely adding a P51 role allows the user to keep reading P42 if old grants stay unremoved. You must:

1. List effective grants on P42, including groups, roles, and direct shares.
2. Have sponsor confirm U no longer needs P42.
3. Have P51's resource owner approve the new permission scope.
4. Have IAM delete old rights and apply time-bound new rights.
5. Verify on backend: P42 returns DENY, P51 returns ALLOW within exact scope.
6. Record before/after permission evidence and target-app outcomes.

Revoking the entire principal is not always needed when a person changes projects: **grant/relationship-level Leaver** can occur alongside **new-project-level Joiner**.

### 8.2. Organizational or IdP changes

If B merges with C or switches issuers, re-verify relationships and identities. Never transfer all of B's entitlements to C merely by editing `partner_id` or email domain. Require approved migration, reliable subject mapping, and tenant/resource impact review.

### 8.3. Preventing drift from late events

A late-arriving SCIM/HR event can conflict with a just-applied Mover decision. Workflows should check current state, versions, or ordered events, validate before writing, and process idempotently. Prevent stale jobs from re-granting permissions revoked under a new contract.

## 9. Leaver: revoking scope accurately

Leaver's objective is not just deleting an account, but **returning the principal/partner's actual permissions to a state matching the ended relationship**.

### 9.1. Leaver layers

| Scenario | Revocation scope | Should not affect |
|---|---|---|
| U stops P42 yet continues P51 | P42 membership/grant and related privileged sessions | Valid P51 grants |
| U leaves company B | All U memberships no longer valid under B | Other B users |
| API client W stops P42 integration | W's scopes, client, keys, certificates, and API grants | Other active B clients |
| Contract CTR-042 ends | All grants dependent on CTR-042 | Other active contracts |
| Entire B offboarded | Users, workloads, federation/provisioning, and shares tied to B | Partner C on same platform |

### 9.2. Relationship-based revocation workflow

1. **Confirm cause:** expiry, resignation, Mover, suspension, contract reduction, or security risk.
2. **Trace scope backward:** locate principals, memberships, grants, sessions, and workloads tied to the ending relationship/tenant/project.
3. **Block new issuance:** disable relationship/grants or principal per scope; block old workflows, JIT, or SCIM from recreating rights.
4. **Revoke permissions:** remove groups, roles, project memberships, ACLs, document shares, SaaS grants, and API rights.
5. **Handle sessions/tokens:** invalidate sessions/refresh tokens where supported; check access token validity and API revalidation mechanisms.
6. **Revoke workloads:** disable clients, keys, certificates, webhooks, and service accounts dependent on the ended relationship.
7. **Reconcile actual state:** compare actual access in target apps against expected post-revocation access; fix drifts and re-verify.
8. **Store audit and handle data:** retain evidence per policy; revoking access does not necessarily require deleting all contractual data immediately.

### 9.3. An unexpired token does not prove a grant remains valid

Suppose U's token lasts one hour yet U's grant is revoked after 10 minutes. If the API trusts only token signature and role claims, access may continue until token expiry. Designs requiring rapid revocation need suitable mechanisms: session invalidation, reference tokens/introspection, policy re-checks, short token TTLs, or other resource-server-supported solutions.

Never assert SCIM deactivation or deleting a user at IdP B automatically kills all tokens across all of A's apps. Revocation must be verified at the corresponding enforcement layer.

### 9.4. State transition diagram

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Sponsor requests access
    Requested --> Approved: Resource owner approves scope
    Requested --> Rejected: Does not qualify
    Approved --> Active: Provision + verify
    Active --> Active: Valid Review/Mover
    Active --> Suspended: Risk or verification needed
    Suspended --> Active: Re-approved
    Active --> Revoking: Expired or Leaver
    Suspended --> Revoking: Relationship ended
    Revoking --> Revoked: Downstream verified
    Rejected --> [*]
    Revoked --> [*]
~~~

A system may separate grant, principal, relationship, and token states instead of using one state machine. What matters is that revoked scope becomes **disallowed** on the backend, not merely changing badge colors in an admin table.

## 10. How do federation and SCIM support scope?

### 10.1. SSO authenticates the identity source

With **B2B federation**, user B can use IdP B to log into app A via OIDC or SAML. A must verify the right issuer/entityID, signature, audience, and protocol conditions. Authentication results serve to link the external subject to a local principal/partner membership.

Yet an IdP may authenticate every employee at B. A must not therefore auto-grant permissions across the entire tenant to all employees. **Resource owner A decides entitlements**, typically via invitations, sponsors, approved group mappings, or time-bound requests.

### 10.2. Group claims are inputs, not permission ceilings

For example, IdP B sends group `B-Order-Operators`. A can define a mapping:

| Group claim from B | Approved permission at A | Additional scope |
|---|---|---|
| `B-Report-Readers` | `partner_report_viewer` | Only assigned projects in `tenant-B` |
| `B-Order-Operators` | `partner_order_operator` | Only B's orders under contract |
| `B-Delegated-Admins` | `partner_delegated_admin` | Manage B memberships within permission ceiling |
| `B-Global-Admins` | Do not auto-grant `global-admin` | Requires separate privileged workflow if ever needed |

Any arbitrary group from B must not self-determine permissions on A's data. A must control mappings and monitor changes when partners add/remove groups.

### 10.3. SCIM is provisioning, not global authorization

**SCIM** can sync users/groups and active status between source and receiving systems when integrated. Example: B signals U is no longer employed:

~~~http
PATCH /scim/v2/Users/external-user-U HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "Replace", "path": "active", "value": false}
  ]
}
~~~

Example illustrates syntax only; not every system supports it. SCIM clients must be authenticated, scoped to the right partner, and checked for sync outcomes. This event can trigger revoking memberships, sessions, and grants at A per workflow, yet **SCIM alone does not guarantee all sessions, OAuth tokens, and target-app rights vanish**.

### 10.4. Scope-controlled JIT provisioning

**Just-in-Time (JIT) provisioning** creates a local principal on first login. Never equate successful user creation with auto-granting data access. Without a valid invitation/sponsor/relationship/grant, the user may be created as `pending` or `no-access` per policy.

If a principal was already revoked, JIT flows must not silently create a new broad-role record from the same email. Check account-linking state, source identity, and re-invitation eligibility.

## 11. Scope for partner workloads and service accounts

Partners do not have human users only. Non-interactive workloads—such as order syncing or sending webhooks—need separate identities bound to contracts and API boundaries.

### 11.1. Separating user scope and machine scope

| Factor | Human external user | Partner workload / service account |
|---|---|---|
| Identity | Local guest/federated principal | OAuth client, workload subject, certificate identity |
| Authentication | OIDC/SAML/guest login, risk-based MFA | Client authentication, mTLS, or machine federation |
| Authorization | Role, membership, project, data | API scope, resource entitlement, tenant, action |
| Owner | Sponsor A and B contact | Technical owner and business sponsor |
| Lifecycle | Person changes job/leaves project, contract ends | Integration changes or stops, credential rotation, contract end |
| Revocation | Groups, grants, sessions, tokens | Disable client, keys/certificates, API grants, webhooks |

**Never use an individual guest's password to run long-lived automated jobs.** This obscures attribution, misaligns with HR lifecycles, and creates risk once the account holder resigns.

### 11.2. Partner-scoped OAuth client credentials

~~~mermaid
sequenceDiagram
    participant C as Workload B
    participant AS as Authorization Server
    participant API as Resource Server A
    participant IAM as Partner Policy A
    C->>AS: Client authentication + client_credentials
    AS-->>C: Access token (audience, scope, expiry)
    C->>API: Request to update B's order
    API->>API: Validate token / client identity
    API->>IAM: Check partner B, contract, action, order owner
    IAM-->>API: ALLOW or DENY
    API-->>C: Response
~~~

With client credentials, the access token proves permissions issued by the authorization server to the client within matching boundaries; the resource server must still check business permissions and object ownership. Register **dedicated clients per partner, purpose, and environment**, never sharing one credential across multiple vendors/partners.

### 11.3. How should machine scope be protected and revoked?

- Use access tokens with appropriate audience, scope, and TTL; grant only machine actions genuinely needed.
- Use secure client authentication such as `private_key_jwt`, mTLS, or client secrets protected in a secret manager depending on environment; prefer mechanisms avoiding long-lived secrets where possible.
- Bind the client to `partner_id`, `relationship_id`, owner, tenant, and contract.
- Separate production credentials from sandbox/staging; rotate keys per policy.
- Log audits per client/principal to distinguish multiple integrations from the same partner.
- When retiring one integration, revoke that specific client/credential; when a contract ends, find every remaining dependent workload.

A valid mTLS certificate only supports technical key/trust authentication per config. It does not replace policy deciding which tenant's orders the client may read or write.

## 12. Scope governance: access reviews, auditing, and reconciliation

### 12.1. Access reviews must inspect each relationship and grant

Asking only "is partner B still active?" lets reviewers miss permissions exceeding actual need. Inspect each principal, role, resource scope, and contract:

- **Partner and relationship:** is the contract still valid, matching legal entity and service?
- **Humans:** do B's employees still join the project, confirmed by IdP and sponsor?
- **Workloads:** does the client still call APIs for approved purposes, with a technical owner?
- **Roles/actions:** are granted permissions broader than the task, holding unneeded write/delete actions?
- **Tenants/projects:** has scope spilled into out-of-contract projects or customers?
- **Environments:** do production permissions persist past support sessions or exceed scope?
- **Durations:** which grants are overdue or repeatedly renewed without justification?
- **Downstream access:** do ACLs, data shares, and SaaS apps retain rights outside the registry?

The sponsor confirms **business need**; the resource owner confirms resource permissions; IAM/app owners update and reconcile actual permissions. Approvers should not rely blindly on a list showing only email and last login.

### 12.2. Evidence to store in audits

| Event | Information to store |
|---|---|
| Partner/contract onboarding | Partner ID, relationship ID, verification state, sponsor |
| Access request | Principal, tenant, project, resource, action, expiry, reason |
| Grant approval | Approver, policy, scope, timestamp |
| Federation or group mapping change | Issuer/source, before–after mapping, approver |
| Provisioning/JIT/SCIM | Source, changed permissions, application outcome |
| Access/API request | Principal, partner, resource, action, allow/deny, correlation ID |
| Mover/review | Before–after grants, reviewer, outcome |
| Leaver | Scope to remove, timestamp, confirmed systems, exceptions |
| Credential rotation/revocation | Client/secret reference, owner, outcome |

Audits must have restricted read access, integrity protection, and appropriate retention periods. Never store passwords, private keys, session cookies, or usable access tokens in logs.

### 12.3. Reconciling expected and actual access

A grant revoked in IAM can still linger in a target application if that system manages its own ACLs, provisioning failed, or manual grants exist. That is **residual access**.

~~~text
for relationship in all_partner_relationships:
    expected = compute_access_from(
        relationship.status,
        approved_memberships,
        active_grants,
        contract_and_resource_policy
    )
    actual = collect_access_from_target_systems(
        relationship.partner_id,
        relationship.id
    )
    differences = compare(expected, actual)
    if differences:
        alert_sponsor_and_resource_owner(differences)
        remediate_with_system_owners(differences)
        verify_and_record_results()
~~~

This is governance pseudocode. Not every system offers permission-export APIs; clearly document **coverage level**, alternative verification methods, and discrepancies not yet resolvable. Never mark Leaver "complete" solely because a revoke request was sent while the target app has not confirmed.

### 12.4. Valuable KPIs

| KPI | Observation target |
|---|---|
| Active grants with expired relationships | Detects scope outliving contract lifecycle |
| Partner principals without sponsor/resource owner | Detects orphan rights |
| Grants past expiry or overdue for review | Checks enforcement of expiries and governance |
| Time from Leaver to verified revoke | Measures cross-app revocation latency |
| Active special production rights | Detects unclosed JIT/PAM |
| Cross-tenant denials | Monitors controls and anomalous behavior |
| Ownerless API clients or overdue credentials | Detects residual workloads |
| Open IAM–downstream mismatches | Measures reconciliation and remediation capability |

Thresholds and frequencies depend on sensitivity, regulations, contracts, and operational capability. High counts of denied requests **do not automatically prove an attack**: they may reflect application bugs or user mistakes.

## 13. Design risks and common anti-patterns

| Mistake | Risk | Prevention |
|---|---|---|
| Checking role only, skipping tenant | User B can read C's data | Verify resource ownership and membership at API |
| Treating OAuth scope as full entitlement | `orders.read` token reads orders of every partner | Bind scope to partner, contract, resource |
| Trusting client-sent `tenant_id` as truth | Caller can swap tenant arbitrarily | Backend confirms from principal and resource metadata |
| A `partner-all-access` group | Overly broad rights without project separation | Least-privilege roles and scoped grants |
| Trusting `Global-Admin` group from partner IdP | Partner self-elevates at A | A-controlled role mapping with ceilings |
| Auto-merging users by email | Newcomer may inherit old grants | Stable subject from verified issuer |
| Sharing same OAuth client across B and C | Hard to trace/selectively revoke | Separate clients per partner, app, environment |
| Enforcing scope on frontend only | API remains directly accessible | Backend authorization per object/action |
| Removing source grant without checking app | Direct ACLs survive | Reconciliation and downstream verification |
| Contract expired yet JIT still auto-creates guests | Access reactivates | Check relationship status before provisioning |
| Disabling only IdP on Leaver | Sessions, tokens, and grants at A stay active | Session/token handling and revocation at A |
| Renewing contract equates to renewing all roles | Unjustified permissions linger | Per-entitlement access review |
| Ignoring sensitive data scope | Guest reads unnecessary data fields | Data classification, masking, field-level policy if appropriate |
| Fail-open on policy engine failure | Infrastructure fault becomes unchecked access | Risk-based fail-safe/deny-by-default rules |

### 13.1. Cross-tenant reading (BOLA/IDOR)

An example API has endpoint:

~~~http
GET /api/orders/332 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Suppose order 332 belongs to `tenant-C`, while caller U only holds an `orders.read` grant in `tenant-B`. If the API checks only token validity and `orders.read` permission, U can read C's order by swapping the order ID. This is missing **object-level authorization**, commonly categorized as BOLA/IDOR flaws.

Proper control: the resource server loads order 332 from a trusted source, determines its owning tenant/project, matches against active memberships/grants, and returns **DENY** on mismatch. Using hard-to-guess UUIDs does not replace authorization checks.

### 13.2. Export rights differ from read rights

Someone permitted to view a report in the UI should not necessarily be allowed to export thousands of records. For sensitive data, scope should consider a separate `reports.export` action, export quotas, data minimization, masking, and auditing. Depending on the system, column/field-level permissions or processing-purpose checks may be required.

### 13.3. How is scope combined across multiple grants?

A principal may hold multiple valid grants. The system may permit an action if **at least one explicit grant authorizes the exact action + resource in question**, **while** all global guardrails—such as partner status, tenant isolation, data policy, expiries, and explicit denies—also pass.

Never unconditionally combine attributes across two grants to invent new rights. For example, one grant for `reports.read` on P42 and another for `reports.update` on P51 must never combine into `reports.update` on P42.

## 14. Case study: B2B system with two partners and three permission types

Company A provides a logistics platform for B and C. B handles Southern orders; C handles the North. Each partner has SSO employees and dedicated API clients.

### 14.1. Context

| Principal | Relationship | Valid scope |
|---|---|---|
| B employee U | B–A contract, project P42 | Read P42 reports, `tenant-B`, through Dec 31 |
| B engineer V | Ticket INC-2048 | P42 staging support; production only via approved JIT |
| B client W | Order sync integration | Update B's order status via API |
| C employee X | C–A contract, project P51 | Read P51 reports, `tenant-C` |

### 14.2. Lifecycle events

| Milestone | Event | Required scope changes |
|---|---|---|
| Day 1 | A signs contracts with B and C | Create separate partners/relationships; partition tenants |
| Day 2 | U logs in via IdP B | Link local principal, grant only P42 |
| Day 3 | W integrates with A's API | Register dedicated client for B, appropriate audience/scope/API entitlements |
| Day 15 | V must resolve production incident | Resource owner approves time-bound JIT elevation for host/ticket |
| Day 30 | U moves from P42 to P53 | Revoke P42, approve new P53 if covered by contract |
| Day 40 | B narrows contract, drops W integration | Disable client W, keys/secrets, and API grants |
| Day 60 | B–A contract ends | Offboard all permissions derived from B's relationship; keep C running |

### 14.3. Analyzing three requests

**Request A — Valid:** U reads P42 report while grant is active. Backend checks user U belongs to B, right relationship, `reports.read` grant, report belongs to `tenant-B`/P42, and policy conditions hold. Outcome ALLOW.

**Request B — Wrong tenant:** U swaps the report ID to a report belonging to C. U's token stays valid and the viewer role unchanged, yet `resource.tenant_id` is `tenant-C` while membership/grant permits only `tenant-B`. Outcome DENY, audit logged.

**Request C — Machine scope exceeded:** Client W sends a request to delete one of C's orders using a token carrying scope `orders.status.update`. The resource server denies because the token/entitlement lacks delete action, the resource belongs to C, and the client belongs to B. Multiple independent DENY reasons apply; **do not leak details of C's data in the response**.

### 14.4. Leaver testing

On Day 60, if A locks only B's human SSO without disabling client W, a workload can keep calling APIs. Conversely, disabling only W fails to strip document groups or user sessions. Ending a relationship requires tracing all **grants by relationship** backward and reconciling across APIs, apps, SaaS, and sharing channels.

### 14.5. Implementation lessons

Three states can differ: **partner still valid**, **principal still authenticated**, and **grant for the resource still active**. Every ALLOW decision requires matching all three layers alongside object- and action-level scope; audits must show which grant and which relationship justified the decision.

## 15. Exercise: designing policy for partner access scope

### 15.1. Requirements

Design a document management API with two tenants B and C:

1. B employees may read P42 documents but cannot write.
2. C employees may read and comment in P51; cannot access P42.
3. A B-side auditor may read audit documents marked `audit-approved` in P42, and cannot read other restricted documents.
4. B's sync client may only update status on orders belonging to B, never payment info.
5. All permissions become ineffective when the corresponding relationship is revoked, even if sessions or tokens have not expired.

Identify:

- Roles/actions needed;
- Partner, relationship, tenant, and project of each grant;
- Resource attributes the backend must load from a trusted source;
- Duration, sponsor, and resource owner conditions;
- Requests that must be DENIED and how to verify results.

### 15.2. A reference solution

| Principal | Role/action | Resource scope | Conditions |
|---|---|---|---|
| U of B | `documents.read` | `tenant-B`, P42 | Active contract, unexpired grant |
| X of C | `documents.read`, `comments.create` | `tenant-C`, P51 | Active contract, unexpired grant |
| B Auditor | `audit.documents.read` | `tenant-B`, P42, `audit-approved` only | Audit timeframe, data classification |
| B Client W | `orders.status.update` | orders belonging to `tenant-B` | Active client, valid audience/scope and contract |

The backend fetches resource ownership and classification, authenticates principal/token, finds a grant matching **the exact action and exact resource**, and checks relationship status and security conditions. Design tests:

- U reads P42 doc: ALLOW; edits P42 doc: DENY.
- U reads P51 doc: DENY.
- X comments in P51: ALLOW; reads P42: DENY.
- Auditor B reads `audit-approved` P42: ALLOW; reads restricted P42 doc: DENY.
- W updates B's order status: ALLOW; updates payment or C's order: DENY.
- All above requests return DENY after the corresponding relationship is revoked.

To avoid overfitting tests to one user, create fixtures with multiple principals and cross-assigned resources, including resources changing tenants or rights expiring mid-session.

## 16. Partner access scope deployment checklist

### Relationship and permission design

- [ ] Stable `partner_id` and `relationship_id`, clear contract status and expiry.
- [ ] Human/workload principals verified, linked to right partner and memberships.
- [ ] Scope includes tenant, project, resource, action, environment, expiry, and needed conditions.
- [ ] Sponsor and resource owner accountable, approving rights within authority.
- [ ] RBAC roles are action bundles only; ABAC/entitlements restrict data, tenant, and context.
- [ ] Delegated admin rights have explicit role and tenant ceilings.

### Technical enforcement

- [ ] OIDC/SAML trust verifies issuer/signature/audience/user identifier accurately.
- [ ] OAuth access tokens are verified yet do not replace resource checks.
- [ ] API/backend validates ownership and scope per object/action, never trusting self-asserted `tenant_id`.
- [ ] Tests cover cross-tenant, wrong action, expired grant, and suspended relationship.
- [ ] Workloads have dedicated client identities/credentials, separated scopes and environments.
- [ ] JIT/SCIM do not auto-grant broad access or resurrect revoked grants.

### Lifecycle and verification

- [ ] Joiner defines least-privilege scope and verifies provisioning applied.
- [ ] Mover compares before/after permissions and revokes unneeded rights.
- [ ] Leaver revokes exact relationship/grants and handles related sessions/tokens/workloads.
- [ ] Risk-based access reviews have expiries and valid owners.
- [ ] Audits cover grants, identity linking, API decisions, and revocation outcomes.
- [ ] Reconciliation compares IAM registry against actual target-system permissions.

## 17. Self-check

**Question 1.** User B has a valid OIDC token and viewer role. Can they view all reports on system A?

**Answer:** No. The token authenticates identity, while the role must be bounded by tenant/project/resource, contract, and duration. The backend must verify the exact report lies within granted scope.

**Question 2.** An OAuth access token carries scope `orders.read`. Is that enough to read `tenant-C` orders when the client belongs to `partner-B`?

**Answer:** No. The API must verify client/principal, partner relationship, and permissions on the specific order. Token scope is one condition, not full business authorization.

**Question 3.** Why should a P42 grant not be combined with a P51 grant to create new permissions?

**Answer:** Grant attributes cannot be mixed arbitrarily. Systems permit an action only when a single grant fully covers the right resource while satisfying guardrails like tenant isolation and relationship validity.

**Question 4.** Someone transfers from P42 to P51—can we just add the P51 role and leave P42 for convenience?

**Answer:** Not if P42 permissions are no longer needed. Revoke old grants to avoid privilege accumulation, then grant P51 via appropriate approval.

**Question 5.** When a partner holds two contracts and one expires, should the entire partner be disabled?

**Answer:** Depends on event scope. If only one relationship ends, revoke grants originating from that relationship and keep remaining valid access. If all relationships end or an incident requires locking the whole partner, act per policy.

**Question 6.** SCIM reports a user inactive. Can sessions and downstream ACLs be ignored?

**Answer:** No. SCIM updates records/groups within integration scope; sessions, access tokens, or other app shares may survive. Revocation and reconciliation are required.

**Question 7.** How do we stop user B from viewing C's document by changing the ID in the URL?

**Answer:** The backend loads document metadata from a trusted source, verifies tenant/project ownership alongside the principal's membership/grant, and returns DENY on mismatch; do not merely hide documents on the frontend.

**Question 8.** When client B's contract ends, what actions beyond locking human users are needed?

**Answer:** Locate and disable OAuth clients/service accounts, revoke API keys, credentials/certificates, grants, webhooks, and related downstream rights; verify actual access.

**Question 9.** Why distinguish contract, grant, session, and token expiries?

**Answer:** They belong to different layers. An unexpired token does not make a revoked grant valid again; an active contract does not automatically extend a short-lived production grant.

**Question 10.** Is an access review showing only account name and last login sufficient?

**Answer:** No. You need partner/relationship, sponsor, resource, action, tenant, expiry, data classification, and actual permissions in target apps to confirm business need remains valid.

## Conclusion

**Partner access scope** turns the requirement "the partner has access" into permissions for **the right human or workload, right relationship, right tenant/project, right resource, right action, and right time**. IdP and SSO authenticate identities; SCIM/JIT assist provisioning; **RBAC/ABAC and resource servers** constrain and enforce permissions on actual data; sponsors/resource owners approve purpose and scope. When scope is designed along **Joiner–Mover–Leaver**, reviewed, audited, and reconciled against target systems, organizations reduce cross-partner access risks and **residual access** after roles or contracts change.

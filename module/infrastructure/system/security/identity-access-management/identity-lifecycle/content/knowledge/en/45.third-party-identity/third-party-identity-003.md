# Vendor Identity: Managing Supplier Identities in the IAM Lifecycle

## 1. What is vendor identity?

In **Identity and Access Management (IAM)**, **vendor identity** is the set of identities, trust attributes, contractual relationships, and access rights used to identify a **vendor/supplier** along with the humans and systems representing them when working with an organization's resources.

A vendor may develop software, deploy products, maintain infrastructure, operate outsourced services, supply equipment, manage supply chains, or process data under contract. To get work done, a vendor may need access to procurement portals, source code repositories, ticketing systems, staging/production environments, dashboards, or APIs. Those permissions must be managed across **Joiner–Mover–Leaver**, from identity verification, account creation, and provisioning to reviews, updates, and revocation.

A vendor relationship typically involves three identity layers:

1. **Supplying organization:** business or legal entity, contract, service type, collaboration status, and internal accountable person.
2. **Humans:** support engineers, consultants, implementation staff, outsourced auditors, subcontractor personnel.
3. **Workloads/integrations:** OAuth clients, service accounts, workload identities, digital certificates, data-sync jobs, and CI/CD pipelines used by the vendor.

**End-to-end example:** Company A hires B to maintain its order system. B has two engineers allowed to view logs in staging, one on-call engineer who can request production access per ticket, and one API client sending diagnostic results to A. Both human identities and the client must be tied to the contract and revoked when no longer needed.

### How do vendor, partner, and external user differ?

| Concept | Focus | Example |
|---|---|---|
| External user | An external individual needing system access | B's engineer logging into A's support portal |
| Partner identity | Trust relationship with a collaborating organization, possibly co-business or integrated | Reseller B distributing A's products |
| **Vendor identity** | Service/product supply relationship; permissions derive from contract and scope of work | B hired by A to maintain servers |
| Workload identity | Process/application identity, operated either by a vendor or internally | Client B calling A's API |

These concepts overlap but are not identical. A vendor employee is an external user; a vendor can simultaneously be a partner. The emphasis of vendor identity is **managing access risk in supply relationships**, including technical support privileges, subcontractors, and machine credentials.

## 2. Why is vendor identity complex?

For internal staff, HR systems typically emit hire, transfer, and termination events. For vendors, organization A does not always know when B's employee switches projects, leaves the company, or loses representative authority. Signals may come from procurement, legal, contract systems, sponsors, B's IdP, or email from a vendor contact.

Common risks:

- **Lack of timely Leaver signals:** vendor accounts can remain active after a user leaves a project.
- **Sensitive technical privileges:** support staff sometimes need access to production, logs containing customer data, or deployment tools.
- **Infrequent access:** accounts used only during incidents are easily forgotten for months.
- **Multiple tiers of contractors:** B may subcontract C for part of the work, yet C does not implicitly gain access to A's resources.
- **Long-lived machine integrations:** API tokens, certificates, and service accounts typically sit outside HR workflows.
- **Fragmented permissions:** one person may hold groups in the IdP, roles in SaaS, repo rights, and direct ACLs in applications.
- **Contract scope changes:** the vendor remains active while one project or environment loses eligibility.

**IAM goal:** every permission must have a justification, owner, scope, expiry, and evidence; when the purpose ends, permissions must be revoked and verified on target systems.

## 3. Data model for vendor identity

### 3.1. Organization-level record

| Attribute | Meaning | Example |
|---|---|---|
| `vendor_id` | Stable internal key | VEN-2084 |
| `legal_entity_ref` | Verified legal entity | Corporate profile B |
| `relationship_id` / `contract_ref` | Contractual relationship generating access | SUP-2026-093 |
| `vendor_status` | `requested`, `active`, `suspended`, `offboarded`... | active |
| `sponsor` / `vendor owner` | Accountable person at A | Operations team lead |
| `verified_vendor_contact` | Verified contact at B | Technical administrator B |
| `resource_scope` | Applications, projects, environments, data | staging / project-F1 |
| `valid_from` / `expires_at` | Relationship timeframe | Expires 2026-12-31 |
| `trust_profile` | Approved IdP, issuer, certificate, or client | OIDC issuer B |
| `review_date` | Next review date | Risk-based |

**Vendor ID, tenant ID, and IdP issuer are three distinct entities.** A vendor may have multiple contracts, tenants, or IdPs; one IdP may also be shared by multiple organizations. Explicit mappings must be managed rather than inferring organizational identity solely from display names or email suffixes.

### 3.2. Principal record

Each human or workload requires:

1. Internal Principal ID and identity type (human/workload);
2. Stable identifier and verified authentication source;
3. `Vendor ID`, corresponding relationship/contract, and membership;
4. Sponsor, application owner, and approver;
5. Roles, entitlements, tenant/project/environment scope;
6. Expiration date, `active`/`suspended`/`revoked` status, and review schedule;
7. History of creation, updates, access, and revocation.

With **OIDC**, user binding keys should generally rely on the **(issuer, subject)** pair after token verification. With **SAML**, an agreed stable identifier bound to a trusted issuer is needed. Email can change or be recycled and is insufficient for automatic account merging. For workloads, identifiers can be an OAuth client bound to an authorization server, a verified certificate, or a workload federation subject.

### 3.3. Responsibilities of involved parties

| Role | Responsibility |
|---|---|
| Procurement / vendor manager | Verify supply relationship, contract, duration, and B's contact |
| Business sponsor A | Confirm business need, sponsor account, request revocation when work ends |
| Resource owner A | Approve specific permissions on applications and data |
| IAM / Security A | Configure trust, policies, provisioning, risk controls, and auditing |
| App owner A | Enforce authorization and verify revocation at target systems |
| Vendor admin B | Verify B's staff, report changes, and operate per agreement |
| Incident responder | Coordinate cutting off access when suspicion or an incident arises |

A delegating management of certain users to B does not mean B can grant itself global admin rights. **Permission ceilings and authorization decisions for A's resources are managed by A.**

## 4. Trust architecture in vendor access

Every access request must answer three independent questions:

1. **Valid relationship?** Are the vendor, contract, and service scope still valid?
2. **Verified identity?** Did the human or workload prove identity via a trusted source?
3. **Permitted action?** Do the role, scope, and conditions of the requested resource match?

~~~mermaid
flowchart LR
    subgraph V["Vendor B"]
      U["Engineer B"] --> IDP["IdP B"]
      C["Workload/API client B"]
    end
    subgraph A["Organization A"]
      SSO["SSO / vendor portal / ZTNA"]
      API["API Gateway"]
      IAM["Vendor registry + IAM"]
      POL["RBAC / ABAC / PAM policy"]
      RES["Applications, logs, infrastructure"]
      AUD["Audit + access review"]
      SSO --> POL
      API --> POL
      POL --> IAM
      POL --> RES
      IAM --> AUD
      RES --> AUD
    end
    IDP -->|"OIDC or SAML"| SSO
    C -->|"OAuth/mTLS when appropriate"| API
    OWN["Sponsor / Resource owner A"] -->|"Approve, review"| IAM
    SCIM["Provisioning system"] -->|"SCIM if available"| IAM
~~~

**IdP/SSO** handles authentication, **SCIM** can synchronize record lifecycles, **RBAC/ABAC** decides permissions, **PAM** controls privileges, and the backend/resource server must enforce the result. A valid token or successful VPN connection does not automatically grant access to every system.

## 5. Joiner: onboarding a vendor and provisioning access

Joiner happens at the **vendor relationship level** first, then for **each human/workload principal**. This sequence lets IAM tie permissions to contracts and proactively revoke them when contracts change.

### 5.1. Verify enterprise, contract, and representatives

Before opening access, clarify:

- Which vendor provides the service, and who are the legal entity and official contacts?
- Which work must be performed, and which data/resources are contractually permitted?
- Who at A serves as sponsor and resource owner?
- Are there subcontractors, and has A approved them?
- Which IdP, MFA, devices, and connectivity methods does the vendor use?
- Who notifies A when employees resign, change roles, or when incidents occur?
- Does access have explicit start and end dates?

Supply chain risk assessments may add security and privacy requirements. However, **a vetted vendor does not mean all of its employees are granted access**; each principal still requires a valid need and approval.

### 5.2. Accountable access request

| Request field | Content |
|---|---|
| Requester / sponsor | Who requests and sponsors |
| Principal | Specific human or workload |
| Business justification | Contract, ticket, project, or work item |
| Resources | Applications, hosts, APIs, repositories, environments |
| Permissions | Read logs, write status, deploy, administer... |
| Scope | Tenant, project, environment, data type |
| Validity | Start and expiration timestamps |
| Approval | Resource owner; additional approvals for sensitive permissions |
| Security conditions | MFA, device, ZTNA, PAM, session recording if required |

Example: B gets permission to read staging logs to handle ticket F42 for 14 days. There is no basis to auto-grant indefinite production admin permissions.

### 5.3. Identity initialization and authentication setup

Options include:

- **OIDC/SAML federation:** B's staff authenticate via IdP B; A checks issuer and token/assertion while maintaining local memberships and authorization policies.
- **Guest account at A:** A manages guest accounts and invitations, applying appropriate access controls.
- **SCIM/pre-provisioning:** user/group records are created, updated, and deactivated through a controlled sync channel.
- **Just-in-time (JIT) user provisioning:** creates local users on first login, but still requires an approved sponsor, invitation, or membership condition.
- **Workload onboarding:** creates dedicated clients, certificates, or workload identities with an owner, scope, and review date.

**JIT account creation** differs from **JIT elevation granting short-lived privileges**. Explicitly select and document which mechanism is used.

### 5.4. Testing before opening access

1. User B reads approved staging logs properly but cannot read production.
2. Another user from the same IdP B without a grant does not automatically gain access.
3. Viewer role cannot update data or grant permissions to others.
4. Tokens with invalid issuer, audience, signature, or expired are rejected.
5. Cross-tenant/cross-vendor requests are denied at the backend.
6. When contract/grant expires, all new requests must be denied per policy.
7. API client can only call endpoints with matching audience/scope and resource.

## 6. Mover: managing changes during the supply engagement

Mover can stem from **changes in personnel, contracts, projects, contacts, IdPs, or integrations**. Most important is recalculating permission needs and revoking permissions that are no longer appropriate.

| Event | Permissions to re-evaluate | Handling |
|---|---|---|
| Engineer B moves from deployment to support | Repos/CI/CD and support tools | Remove old permissions, approve new role |
| Urgent ticket requires fixing production | Ticket-scoped privileges | Grant time-bound JIT/PAM with session monitoring |
| Contract renewed with narrowed scope | Permissions outside the new scope | Update expiry for active portion, revoke excluded portion |
| B switches subcontractors | Permissions of old and new personnel/entities | Offboard old party, verify and approve new party |
| B changes IdP or signing certificate | Authentication source trusted by A | Vet change, perform controlled transition |
| Sponsor at A leaves position | Who remains accountable? | Assign new owner and review grants |
| B retires an API integration | Related client/credentials | Disable old client and keys |

**Do not only add roles:** proper Mover checks before–after permissions, removes old permissions, and verifies state on target systems. If engineer B transfers to project F51, F42 permissions must not remain simply because they were once approved.

When B changes IdP, do not automatically merge the new account with the old account by email. Verify the request from an authenticated B contact, register the new issuer/keys, link old–new identities with reliable evidence, check memberships, and deactivate old trust according to plan.

## 7. Leaver: revoking access when work ends

Vendor Leaver has three scopes:

| Scope | Must revoke | Should not affect |
|---|---|---|
| One B employee resigns | Guest/local principal, groups, grants, individual sessions/tokens | Other valid B employees |
| One B integration stops operating | OAuth client, API keys, service account, certs, webhooks, grants | Other still-valid integrations of B |
| Entire contract or vendor terminates | All permissions stemming from the relationship, human and machine | Audit evidence/data retained per policy |

### Verifiable Leaver workflow

1. **Receive and verify event:** from vendor manager, contract, sponsor, IdP/SCIM, or incident; confirm exact scope.
2. **Block new provisioning:** set principal or relationship to suspended/revoked per policy.
3. **Remove permissions in IAM and target apps:** roles, groups, SaaS ACLs, repositories, VPN/ZTNA, cloud IAM, dashboards, data shares, CI/CD permissions.
4. **Handle sessions/tokens:** revoke sessions and refresh tokens where supported; for issued access tokens, use short TTLs, token introspection, resource-server status checks, or appropriate revocation mechanisms.
5. **Revoke machine credentials:** disable clients/service accounts, revoke API keys/certificates, rotate shared secrets if needed.
6. **Prevent unintended re-provisioning:** prevent delayed SCIM syncs, JIT auto-recreation, or old workflows from reactivating revoked grants.
7. **Reconcile:** compare IAM state against actual accounts and permissions in applications, logging remaining errors and completion evidence.
8. **Handle data:** return, retain, or delete per contract, policy, and legal obligations; preserve necessary audit trails.

**Note:** Locking an account at the vendor's IdP does not automatically invalidate all live sessions or JWTs at A. SCIM deactivation also does not guarantee systems outside sync scope have revoked permissions.

~~~mermaid
flowchart TD
    E["Vendor Leaver event"] --> S{"Scope?"}
    S -->|"One person"| U["Disable principal and user grants"]
    S -->|"One workload"| W["Disable client and credentials"]
    S -->|"Entire vendor/contract"| V["Suspend relationship and related grants"]
    U --> R["Handle sessions/tokens"]
    W --> R
    V --> R
    R --> A["Revoke in target systems"]
    A --> C{"Fully reconciled?"}
    C -->|"No"| F["Resolve errors, re-check"]
    F --> C
    C -->|"Yes"| D["Save evidence and close request"]
~~~

## 8. Vendor authentication: IdP, SSO, and federation

### 8.1. OIDC and SAML

If B has its own IdP, A can accept authentication via **OIDC** or **SAML** under a registered trust relationship. Applications on A's side must verify protocol-relevant conditions:

- With **OIDC**: signature, issuer, audience, validity window, nonce/flow binding where applicable, and mapping `(issuer, subject)` to the approved principal.
- With **SAML**: signature, issuer, audience, recipient/destination, time conditions, InResponseTo/anti-replay where applicable.
- With both: partner identifier, session policy, trust rotation handling, MFA requirements, and A-approved permissions.

If IdP B sends a role claim with value `admin`, A **does not automatically grant admin permissions**. Every role mapping must follow an A-controlled mapping list and be scoped to tenant/project/contract.

### 8.2. MFA, ZTNA, and session management

MFA, prioritizing phishing-resistant methods in sensitive positions, helps reduce account takeover risk. Device conditions, access context, risk level, and ZTNA/VPN can be combined depending on architecture. However, **internal network connectivity is insufficient to grant network-wide access**; applications and backends must still authorize by resource.

Vendor sessions should have timeouts and re-authentication rules matched to risk. Production support privileges can be granted per ticket and timeboxed, then auto-revoked; they should not turn into standing admin rights.

## 9. Provisioning via SCIM and drift control

**SCIM** is a mechanism to manage user/group records via standardized APIs; apply only when systems genuinely support it with trusted configuration. SCIM differs from SSO and does not replace authorization checks at the resource server.

| Event | Desired handling | Control |
|---|---|---|
| Create user | Create/link user to right vendor | Anti-duplication, verify sponsor |
| Add group | Grant access per approved mapping | Prevent vendor from self-elevating to admin |
| Change attributes | Update valid attributes | Verify source and scope |
| Remove group | Remove dependent grants | Check in-app ACLs |
| Deactivate user | Lock account, trigger revocation | Handle sessions and non-SCIM apps |
| Sync failure | Retry and alert | Reconcile desired/actual state |

Example SCIM PATCH to deactivate a user:

~~~http
PATCH /scim/v2/Users/7841 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "Replace", "path": "active", "value": false}
  ]
}
~~~

Provisioning APIs must authenticate sources, restrict permissions, and check outcomes at target systems. When a contract ends, IAM policy must prevent records from old sync sources from re-granting permissions. **SCIM does not automatically kill all sessions, machine credentials, or permissions outside integration scope.**

## 10. RBAC, ABAC, and Zero Trust for vendors

### 10.1. RBAC: job-based roles

A generic role named `vendor` only indicates user-source classification, not enough for safe authorization. Design roles by action and responsibility.

| Illustrative role | Allowed actions | Additional constraints |
|---|---|---|
| `vendor_ticket_viewer` | View assigned tickets | Vendor, project, contract |
| `vendor_staging_operator` | Read logs and operate staging for approved apps | Staging and specific resources only |
| `vendor_release_assistant` | Support release process | Cannot self-approve own sensitive changes |
| `vendor_prod_support_jit` | Operate production during incidents | Ticket, approval, short duration |
| `vendor_api_reader` | Read data via API | Audience, scope, tenant/resource |

The **Separation of Duties (SoD)** principle is critical for releases and payments. If processes require two independent people to approve and deploy, a vendor must not be permitted to create, self-approve, and deploy a sensitive change.

### 10.2. ABAC: relationship-based conditions

**Attribute-Based Access Control (ABAC)** also evaluates vendor status, contract expiry, membership, environment, tenant, data, ticket, and sensitivity level. Pseudocode:

~~~text
authorize(principal, request, context):
    if not context.authentication_valid: DENY
    if principal.status != "active": DENY

    vendor = load_vendor(principal.vendor_id)
    if vendor.status != "active": DENY

    relationship = load_relationship(vendor.id, request.project_id)
    if relationship.status != "active": DENY
    if now >= relationship.expires_at: DENY

    grant = load_effective_grant(principal, request.resource_id)
    if grant is missing: DENY
    if now >= grant.expires_at: DENY
    if request.action not in grant.actions: DENY
    if request.tenant_id != grant.tenant_id: DENY
    if request.environment not in grant.environments: DENY

    if request.requires_privilege:
        if not context.approved_jit_session: DENY

    ALLOW
~~~

This is illustrative logic. Real implementations must handle policy conflicts, trusted attribute sources, time validity, permission caching, and behavior when IAM components are unavailable. APIs holding sensitive data should enforce **deny by default** when required evidence is missing.

### 10.3. Cross-tenant and direct object access traps

Suppose B maintains data for project F42 while C maintains F51. If the API only checks the `vendor_ticket_viewer` role without verifying **`ticket.project_id` and vendor membership**, B's employee can alter the ID in the URL to read F51 tickets. The backend must authorize against the **actual requested object/resource**, rather than relying on the UI hiding links.

In a **Zero Trust** mindset, each request is evaluated by identity, status, and appropriate context; users do not gain network-wide permissions simply by connecting to VPN, previously authenticating, or holding a contract with the organization.

## 11. PAM and JIT elevation for vendor production support

**Privileged Access Management (PAM)** focuses on managing special privileges such as server access, administrative accounts, or production operations. **Just-in-Time elevation** elevates privileges only upon a valid request and for a limited duration.

### Ticket-based access flow

~~~mermaid
sequenceDiagram
    participant V as Vendor Engineer B
    participant P as Support Portal A
    participant O as Resource Owner A
    participant PAM as PAM / JIT
    participant S as Production System
    V->>P: Request to handle INC-2048
    P->>O: Submit scope, reason, duration
    O-->>P: Approve per policy
    P->>PAM: Activate temporary ticket-scoped access
    PAM->>S: Establish bounded session/credential
    V->>S: Perform permitted operations
    S-->>PAM: Events and session trail
    PAM->>S: Revoke access on expiry/completion
    PAM->>P: Confirmation and evidence
~~~

Operational elements:

1. Strong authentication, verifying user and vendor remain active.
2. Bind request to ticket, resources, actions, and justification.
3. Approval by authorized personnel; apply least privilege.
4. Explicit time limit; credentials are not exposed directly when supported by the system.
5. Logging, monitoring, or recording per security and privacy policies.
6. Auto-revocation and re-checking when the session ends or ticket closes.

Emergencies may require pre-designed **break-glass** access with time limits, accountable owners, monitoring, and post-incident review. Break-glass is not an excuse to grant vendors standing admin rights.

## 12. Vendor-operated workloads and service accounts

Vendors may need monitoring agents, data syncs, status-receiving APIs, or CI/CD pipelines. These tasks have no user logging in at runtime and need **dedicated workload identities** bound to the vendor, service owner, contract, and purpose.

### 12.1. OAuth 2.0 client credentials for machine integrations

~~~mermaid
sequenceDiagram
    participant C as Workload B
    participant AS as Authorization Server
    participant API as A's API
    participant IAM as Vendor IAM/policy
    C->>AS: Client authentication + client_credentials
    AS-->>C: Access token (audience, scope, expiry)
    C->>API: HTTPS request + access token
    API->>API: Validate issuer/signature/audience/expiry
    API->>IAM: Check vendor, client, contract, tenant, scope
    IAM-->>API: ALLOW or DENY
    API-->>C: Response
~~~

The token must be properly validated by the resource server and the client bound to a valid vendor. Merely reading a caller-supplied `client_id` is not authentication. **OIDC ID tokens are for user authentication; do not substitute them for access tokens when calling APIs.**

### 12.2. How should credentials be managed?

- Create dedicated workload identities/clients per vendor, application, environment, and purpose; never share across vendors.
- Prefer suitable machine authentication methods such as `private_key_jwt`, mTLS, or workload federation where architecture supports it; if client secrets must be used, protect them in a secret manager.
- Restrict access token scope/audience/TTL and verify resource entitlements at the API.
- Never put secrets, private keys, or live access tokens into tickets, repositories, or logs.
- Assign an owner, review cadence, and plans for rotation, emergency replacement, and revocation.
- On Leaver, check all related clients, service accounts, keys, webhooks, certificate trusts, and CI/CD permissions.

**mTLS does not decide business permissions on its own.** A verified certificate can prove key possession and configured trust; the application still needs to verify which vendor owns the client, what data it may access, and whether the contract remains active.

### 12.3. Shared support accounts

Accounts like `vendor_support` used by multiple engineers destroy individual attribution. Prefer individual identities and PAM with requester/session trails. If a legacy system forces a shared technical account, vault credentials, issue per session, rotate, log access, and plan gradual replacement.

## 13. Access review, auditing, and reconciliation

### 13.1. Risk-based access review

Reviewers must check permissions against **current work and contractual conditions**, not merely whether accounts are active:

- Are the vendor, contract, and project still valid?
- Are the sponsor and resource owner still serving in the right roles?
- Does the user still belong to the permitted vendor group, including subcontractors?
- Are production, CI/CD, database, repo, cloud, and SaaS permissions still needed?
- Have any temporary grants accidentally become permanent?
- Which clients/workloads are inactive, ownerless, or unrotated/unreviewed?
- Do IAM and target systems match in permission state?

Review cadence depends on sensitivity: privileged permissions need stricter criteria than low-sensitivity ticket reading. Besides scheduled reviews, events like contract updates, sponsor changes, roster changes, or incidents must trigger reviews when appropriate.

### 13.2. Audit evidence

| Event type | Must record |
|---|---|
| Vendor/contract onboarding | `vendor_id`, contract, sponsor, duration, verifier |
| Principal creation | ID, identity source, owner, role, scope |
| Federation/credential change | Before–after issuer/certificate/client reference, approver |
| Grant/change/revoke access | Reason, request/ticket, approver, before–after state |
| Privileged access | Actor, ticket, session, resources, duration |
| Application/API request | Vendor, principal, tenant, resource, action, allow/deny |
| SCIM/reconciliation | Sync source, result, retries, unresolved drift |
| Leaver/access review | Event, revoked systems, verification, errors |

Audit logs need integrity protection and restricted read access, a retention policy, and correlation IDs linking IAM requests to resource-server actions. Do not log passwords, private keys, access tokens, or unnecessary personal data.

### 13.3. Desired state and actual state

When IAM removes a group, a BI application may still hold an independent ACL. When a vendor disables a user at the IdP, valid tokens or open sessions may persist. **Reconciliation** detects discrepancies between expected and actual permissions.

~~~text
for each vendor in registry:
    expected = compute_approved_access(
        vendor.status, active_contracts, approved_grants
    )
    actual = collect_access_from_target_systems(vendor.id)
    differences = compare(expected, actual)
    if differences:
        notify_responsible_owner(vendor.id, differences)
        remediate_and_verify(differences)
~~~

This is operational pseudocode. Systems lacking permission-read APIs may require alternative verification methods and must clearly document coverage limitations.

### 13.4. Useful metrics

| Metric | What it shows |
|---|---|
| Active users/vendors after contract expiry | Residual access risk |
| Percentage of principals with owner, scope, and expiry | Governance completeness |
| Time from Leaver event to verified revocation | Revocation capability per SLA/risk |
| Overdue grant reviews | Blind spots in access need |
| Standing production admin rights | Third-party privilege risk |
| Workloads without owner or overdue credentials | Machine identity risk |
| Open sync errors/permission mismatches | Drift between desired and actual state |

Alert thresholds and review schedules are set by the organization based on sensitivity and contractual requirements. Do not assume one number fits every vendor.

## 14. Practical scenario: vendor maintaining a payment platform

Suppose A operates a payment platform; B provides maintenance services for six months. Two engineers of B need ticket and staging access; an API client of B submits diagnostic results; occasionally an approved production support session is needed.

| Milestone | Event | IAM handling |
|---|---|---|
| Day 1 | Contract signed | Verify B, create `vendor_id` and `contract_ref`, assign sponsor, scope, and expiry |
| Day 2 | Two engineers need access | Bind OIDC/guest identities, MFA, assign project-scoped ticket/staging roles |
| Day 3 | API sends diagnostics | Create dedicated client, grant write-results scope within the right tenant |
| Day 15 | Production incident | Grant ticket-based PAM/JIT, resource owner approves, log events and timebox |
| Day 30 | One B engineer resigns | Revoke memberships, roles, and sessions; verify at target systems |
| Day 60 | B changes subcontractor | Verify/approve new principal and remove old permissions |
| Day 150 | Support scope narrowed | Revoke repo and CI/CD permissions no longer needed |
| Day 180 | Contract ends | Suspend relationship, revoke users/workloads, trust, and applicable grants, reconcile |

**Test case 1:** Engineer B has `staging_operator` role but sends a request to read production logs. OIDC login remains valid, yet the backend must **DENY** due to out-of-scope environment.

**Test case 2:** During an approved incident, engineer B receives a temporary grant for host X. When the session ends, PAM revokes the grant while the guest account can continue viewing assigned tickets. This allows revoking **temporary privileges** without wiping out all valid permissions.

**Test case 3:** On Day 180, A locks the two users but leaves B's diagnostic client active. This is an incomplete Leaver: a workload still retains API access. IAM must link both users and clients to the vendor relationship for complete tracking and revocation.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sharing one support account across all engineers | Cannot attribute actions to individuals | Individual accounts, MFA, PAM sessions |
| Granting permanent admin for incident convenience | Residual privileged access | Ticket-based JIT elevation, automatic expiration |
| Trusting email domain as enough to identify vendor | Identity mis-linking and bypassed approvals | Verified Vendor ID and identity source |
| Treating vendor-IdP roles as admin rights at A | Vendor can self-elevate | A-managed role mapping |
| Processing Leaver only at IdP/SCIM | Sessions, tokens, and ACLs survive | Cross-system revocation and reconciliation |
| Forgetting API clients, keys, and service accounts | Machine integrations keep running post-contract | Workload identities with owner and expiry |
| Skipping backend tenant/resource checks | Cross-customer access | ABAC scope at enforcement point |
| Ignoring subcontractors | Unapproved subjects enter systems | Verify and approve subcontractors |
| Letting old sync sources reactivate users | Revoked permissions return | Check partner/contract state before provisioning |
| Wiping all audit logs on contract end | Unable to investigate/reconcile | Retention per contract and policy |

## 16. Deployment checklist

1. Vendor has a stable organizational identity, verified legal entity/contacts, sponsor, and valid contract.
2. Each human/workload has a dedicated principal, owner, scope, status, and expiration date.
3. Joiner specifies resources, justification, approvals, and security conditions.
4. OIDC/SAML federation or guest access is configured and verified per protocol.
5. RBAC/ABAC permissions enforce tenant, project, environment, and contract status on the backend.
6. PAM/JIT is applied for risk-based privileged tasks.
7. API/service account credentials are protected, reviewed, rotated, and revocable.
8. Mover evaluates before–after permissions on staff, IdP, contract, or scope changes.
9. Leaver revokes users, workloads, sessions, tokens, and target app permissions; verified.
10. Access reviews, auditing, SCIM monitoring, and reconciliation detect residual access.

## 17. Self-check

**Question 1.** B has an active contract and B's employee logs in successfully via SSO. Can production admin permissions be granted?

**Answer:** Not yet. There must be a specific need, resource owner approval, scope, duration, and risk controls; PAM/JIT can be used instead of standing admin access.

**Question 2.** SCIM has deactivated an engineer. Does that mean all of their permissions have been revoked?

**Answer:** No. You must check sessions/tokens, grants at target applications, ACLs, and systems outside SCIM; reconcile outcomes.

**Question 3.** Why not use the same OAuth client for two vendors?

**Answer:** Sharing blurs accountability, permissions, and usage logs, while making selective revocation hard when only one vendor's contract ends. Separate clients and scopes per relationship are needed.

**Question 4.** A vendor viewer swaps a ticket ID to read another customer's ticket. Which control prevents this?

**Answer:** The backend must simultaneously verify principal, vendor membership, project/tenant ownership, entitlement, and contract status for **each resource**, not just the viewer role.

**Question 5.** Vendor B switches subcontractors from C to D; how should IAM handle this?

**Answer:** Verify D is authorized to participate and verify the actor's identity, have sponsor/resource owner approve new permissions; revoke C's no-longer-valid permissions and verify at target systems.

## Conclusion

**Vendor identity** connects identity management of **suppliers, humans, and workloads** with the scope of the supply relationship. The **Joiner–Mover–Leaver** model helps govern initial verification and provisioning, duty changes, contract renewals or reductions, and revocation when no longer needed. Coordinating **IdP, SSO, SCIM, RBAC/ABAC, PAM, service accounts, access reviews, auditing, and reconciliation** enables organizations to control third-party access, reduce residual permissions, and maintain clear evidence when contracts or support engagements conclude.

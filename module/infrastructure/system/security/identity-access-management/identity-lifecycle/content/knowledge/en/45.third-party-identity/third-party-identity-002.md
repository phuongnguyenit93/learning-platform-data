# Partner Identity: Managing Partner Identities in IAM

## 1. What is partner identity?

In **Identity and Access Management (IAM)**, *partner identity* is how a system **identifies, verifies, establishes trust relationships with, and manages access associated with a partner organization**. A partner can be a distributor, supplier, implementation firm, logistics company, reseller, co-operating service business, or an organization exchanging data via API.

The managed subject is not just a single user. A partner relationship typically has three identity layers:

1. **Partner organization identity:** organization B's record, stable identifier, contract status, point of contact, trust conditions, and collaboration scope with organization A.
2. **Partner human identities:** accounts of B's employees logging into A's applications, through B's IdP or guest accounts managed by A.
3. **Partner application or workload identities:** clients, service accounts, digital certificates, or workload identities representing an automated integration of B calling A's APIs.

Example: Company A provides an order management platform for multiple resellers. Company B signs a contract to act as A's reseller. A creates a partner record for B with a stable ID, verifies B's administrative contact, enables federated login (federation) from B's IdP, and registers an OAuth client for B to sync orders via API. B's employees and clients may only view data belonging to the B–A collaboration.

Partner identity helps answer the questions:

- **Which partner is this?** Is it a verified organization permitted to collaborate with A?
- **Who or which system is representing the partner?** Is the user or workload properly bound to that partner?
- **Under what conditions is the trust relationship established?** Which IdP, certificates, clients, and provisioning channels have been approved?
- **What scope is the partner permitted to access?** What are the permissions by tenant, contract, project, environment, and data type?
- **What happens when the relationship changes or terminates?** Are associated identities, keys, sessions, and permissions updated, revoked, and verified?

**Distinction:** *Partner identity* describes partner-level identity and trust relationships; an *external user* is a specific human principal accessing from outside. One partner may contain hundreds of external users, multiple integration clients, and different permission relationships. A successful SSO login by someone from B **does not mean** everyone at B automatically gets access to all of A's resources.

## 2. Conceptual model: partner, identity, and permissions

### 2.1. Entities to separate clearly

| Entity | Purpose | Example |
|---|---|---|
| Partner organization | Represents the partner organization in system A | `partner_id = P-2048` |
| Partner relationship | Collaboration relationship and business scope between A and B | 2026 distribution contract, valid until 2026-12-31 |
| Identity trust configuration | Authentication source and trust conditions | Allowed OIDC issuer, SAML entityID, trusted key set |
| External human principal | Specific human user bound to B | `(OIDC issuer, subject)`, local user ID |
| Workload principal | Application or service of B | OAuth `client_id`, mTLS certificate identity |
| Partner membership | Association of principal with partner and status | User U belongs to P-2048, active |
| Entitlement/grant | Permissions granted over a specific scope | `orders.read` on tenant B, project F1 |
| Sponsor / partner owner | Person at A accountable for the relationship and permissions | Partner operations team lead |
| Review/revocation record | Audit evidence of review and revocation | Who approved, timestamp, and outcome |

**Partner organization differs from tenant.** In many B2B systems, each partner is mapped to a separate tenant, but this mapping is not always one-to-one. A single partner may operate multiple regional tenants, or multiple legal entities with separate contracts may share a platform. Explicit mapping rules are needed instead of assuming organization name, email domain, and tenant ID are identical.

**Partner organization also differs from IdP.** Multiple partners may share the same IdP provider; a single partner may use multiple IdPs after a merger or by region. Trusting an IdP only allows evaluating authentication from that source; it does not automatically prove a principal belongs to the right partner or has access permissions.

### 2.2. Stable identifiers

A design typically requires an **internal, immutable `partner_id`** issued by A and one or more verified external identifiers:

| Level | Suitable identifier | Should not be used alone |
|---|---|---|
| Organization | Internal `partner_id`; verified external organization ID bound to source | Display name, email domain |
| OIDC user | Validated `(issuer, subject)` pair in ID token | Email or display name |
| SAML user | Stable identifier from `issuer`/`entityID` with agreed `NameID`/attribute | Email, which can change or be recycled |
| SCIM user | ID at target system; namespaced `externalId` with defined source | Unqualified `externalId` |
| API client | Client identifier with authorization server/`issuer` and partner mapping | Self-asserted client ID in request body |
| Workload certificate | Trusted public key/certificate and vetted identity binding | Unverified common name alone |

Do not automatically merge two partners because they share a domain, and do not automatically transfer permissions when a partner renames or changes IdP. Changes involving identifier keys must have a verification, mapping, testing, and audit-logging process.

### 2.3. Reference partner relationship record

The following data sample is only a conceptual model to explain relationships, not a mandatory API standard:

~~~yaml
partner:
  id: "P-2048"
  display_name: "Cong ty B"
  legal_entity_ref: "verified-entity-B"
  state: "active"
  owner_team: "partner-operations"
  sponsor_id: "internal-owner-17"
  relationship:
    contract_ref: "CTR-2026-042"
    valid_until: "2026-12-31"
    purposes:
      - "order-fulfillment"
  tenants:
    - "tenant-b-vn"
  federation:
    protocol: "oidc"
    allowed_issuers:
      - "https://idp.partner.example/organization-b"
  access_review:
    next_review_at: "2026-12-01"
~~~

In real systems, secret keys, sensitive contact details, and credentials should not be stored directly in plain configuration or logs. Contract references and verification evidence must be governed under data security policies.

## 3. Three layers of trust in B2B collaboration

A secure design separates three decisions that are commonly conflated:

1. **Business trust:** Has organization B been verified and approved by A to join the ecosystem? Are the contract, data-sharing purpose, and accountable points of contact still valid?
2. **Identity trust:** Does A accept authentication proof from B's IdP, authorization server, or certificate? Are keys, issuer, audience, verification rules, and change workflows securely configured?
3. **Authorization:** What can B's specific principal do, on which resources, under what conditions, and until when?

An **allow** decision requires satisfying appropriate conditions across all three layers simultaneously. A valid contract does not replace authentication; a valid token does not replace authorization; previously granted permissions must not persist indefinitely when the contract ends.

### Architecture diagram

~~~mermaid
flowchart LR
    subgraph B["Partner Organization B"]
      USER["Employee B"]
      IDP["IdP B"]
      CLIENT["Integration App B"]
      PROV["Provisioning source"]
      USER --> IDP
    end
    subgraph A["Platform A"]
      SP["Partner portal / SSO"]
      IAM["Partner registry + IAM"]
      API["API gateway / Resource server"]
      POLICY["Policy engine: RBAC + ABAC"]
      DATA["Tenant / project data"]
      AUDIT["Audit + review + reconciliation"]
      SP --> POLICY
      API --> POLICY
      POLICY --> IAM
      POLICY --> DATA
      IAM --> AUDIT
      SP --> AUDIT
      API --> AUDIT
    end
    IDP -->|"OIDC / SAML federation"| SP
    PROV -->|"SCIM if available"| IAM
    CLIENT -->|"OAuth access token, optionally with mTLS"| API
    OWNER["Sponsor / resource owner A"] -->|"Approve and review"| IAM
~~~

Note: **SCIM is not an SSO protocol**. SCIM supports synchronizing user and group records when integrated; OIDC/SAML handles federated authentication; OAuth 2.0 grants API access permissions; RBAC/ABAC decides permissions over A's resources.

## 4. Joiner: onboarding a new partner into the system

Unlike an employee Joiner, **Partner Joiner** begins with verifying and approving the **relationship between two organizations**. Only then are users and integrations brought into the approved scope.

### 4.1. Step 1 — Verify the organization and representative authority

The partner-management team must determine:

- Which legal entity or collaborating unit it is, legal name, and corporate identifier if needed;
- Who the authorized representative and technical/security contacts are, and whether they have been verified through a trusted channel;
- Which contract, service, project, region, and data-usage purposes are approved;
- What data can be shared, with what retention period and processing obligations;
- Who at A serves as sponsor/resource owner, and who is accountable for decisions during an incident.

When verifying a request to update contact emails, IdP, or integration keys, confirm via an independently established channel. An email claiming to be "B's IT admin" alone is insufficient to alter a trust relationship.

### 4.2. Step 2 — Create the partner record and access scope

IAM issues a unique internal partner ID, linking the contract, owner, tenant, data classification, validity period, and initial state. Possible states include:

| Illustrative state | Meaning | Access impact |
|---|---|---|
| requested | Collaboration request submitted, under review | No resource access granted yet |
| verified | Identity and representative authority verified | Controlled technical configuration may begin |
| active | Relationship and trust conditions are valid | Permits authorized principals to access |
| restricted | Partially limited due to changes or risk | Only remaining approved permissions allowed |
| suspended | Relationship temporarily suspended, pending verification or incident handling | Blocks access per suspension policy |
| offboarded | Access relationship terminated, revocation processed | No active permissions granted |
| archived | Record retained per policy | For auditing, grants no access |

These are suggested design states. An organization may name them differently, but must clearly define **which states allow or deny access** and how state transitions are recorded.

### 4.3. Step 3 — Establish federation with the partner IdP

If A permits B's employees to sign in with B's IdP, the parties must lock down:

1. **Protocol and endpoints:** OIDC or SAML, relying client/application, issuer or entityID, and required metadata.
2. **Trust anchors:** Signatures, valid keys/certificates, and key rotation process; accept only approved configurations.
3. **Authentication requirements:** MFA based on sensitivity, risky sign-in handling, sessions, logout where supported, and incident reporting channels.
4. **Attribute mapping:** How subject, organization/tenant, groups, and roles are interpreted; which attributes are authoritative and which are display-only.
5. **Provisioning and deprovisioning:** Using SCIM, invitations, JIT provisioning, or controlled manual processes; responsibility for reporting departures/role changes.
6. **Transition scenarios:** Changing IdP, changing domain, organization merge/split, rotating signing keys, or revoking trust.

#### Token/assertion validation is mandatory

With OIDC, the relying application must validate the signature and applicable claims such as **issuer, audience, expiration, nonce, and login flow validity**. User identity should be bound to the **(iss, sub)** pair. With multiple IdPs/tenants, map the verified issuer to the approved partner. Never look up a partner solely from a user-supplied email domain.

With SAML, validate signature, issuer, audience, recipient/destination, time conditions, InResponseTo where applicable, and replay protection. Even an assertion validly signed by an IdP is insufficient to grant access if that IdP is not mapped to the right partner and application.

**Do not trust partner-sent roles by default.** If A accepts B's group/role claims, there must be an A-managed mapping list—for example, group "B-Order-Read" maps only to the "orders.read" permission for tenant B—and sensitive privilege elevation requires approval.

### 4.4. Step 4 — Provision users and workloads

The two principal types are typically created via two flows:

| Human users | Workloads / machine integrations |
|---|---|
| Bind external subject to `partner_id` and local user ID | Register OAuth client or workload identity bound to `partner_id` |
| Invite, SCIM, or JIT constrained by sponsor and scope | Verify owner, application, environment, purpose, and expiry |
| Grant roles and memberships per tenant/project | Grant least-privilege scopes/API permissions, separate production and sandbox |
| MFA, SSO, and user session management | Credentials/certificates in secret manager, planned rotation |
| Revoke upon resignation or role change | Revoke upon integration retirement, incident, or contract end |

**JIT provisioning** can create a local user on first login, but should not auto-grant broad permissions solely because authentication succeeded. Valid grounds such as an invitation/sponsor, membership, and approved provisioning rules must exist.

### 4.5. Step 5 — Test before activation

At minimum, test positive flows and denial cases:

- Employee B can view tenant B's data but cannot read tenant C;
- An unapproved user from the same IdP B does not automatically gain access;
- Read-only roles cannot perform write operations;
- Tokens with wrong issuer/audience, expired, or invalid signature are rejected;
- Expired users, suspended partners, or inactive contracts are denied;
- Client B cannot call APIs outside its scope or access other environments;
- Logs accurately reflect `partner_id`, `principal_id`, resource, action, and outcome.

## 5. Mover: when the partner organization changes

Mover in Partner IAM refers to changes in organizational structure, collaboration relationship, or technical trust. It can affect hundreds of users and multiple workloads simultaneously.

| Mover event | Decisions to review | Execution and evidence |
|---|---|---|
| B expands to a new project | Is the new access within the contract and approved data scope? | Approve project, new grant with scope and expiry |
| B discontinues a service | Which permissions no longer have justification? | Revoke related grants, keep other services if permitted |
| B changes IdP or IdP tenant | Which source is trusted? How to prove this is still B? | Out-of-band verification, controlled federation config change, migrate subject mapping |
| B merges/splits legal entities | Are `partner_id`, contract, owner, and tenant still valid? | Evaluate new relationship, split/migrate memberships per approval |
| Sponsor at A changes | Who is accountable for permissions and reviews? | Assign new owner, leave no orphan accounts |
| B changes operations team | Who has permission to manage users/grants? | Review delegated admins, revoke old admin rights |
| B rotates certificates, secrets, or signing keys | Any outage or trust in unverified keys? | Configure key versioning, test, monitor, and remove old keys |

Mover principle: **re-evaluate existing permissions, revoke excess ones, and only then finalize new permissions**. Avoid accumulating all past roles, especially when projects have different sensitivity levels or tenants.

### Example: partner changes IdP

Suppose B migrates from IdP-Old to IdP-New:

1. A verifies the change request through B's verified point of contact.
2. A registers IdP-New and checks issuer, certificates/keys, clients, callbacks, and authentication policies.
3. For each principal, A confirms old–new identity binding via a trustworthy procedure; **do not auto-merge by email**.
4. A re-verifies memberships and grants, tests logins, and reconciles unmapped users.
5. A revokes IdP-Old trust after cutover completes per approved plan and logs the change.

An attacker controlling an email domain or another IdP might attempt to impersonate B. Thus an issuer change must be treated as a trust-boundary change, not a simple config string edit.

## 6. Leaver: terminating a partner relationship

Leaver may result from contract expiration, the partner discontinuing service, supplier termination, security breach, a dispute requiring suspension, or transition to another legal entity. The objective is to **revoke all permissions dependent on the ended relationship** while preserving data and evidence per policy.

### 6.1. Reference processing order

1. **Confirm termination scope:** the entire partner or only one contract/tenant/project? Identify effective time, approver, and handover obligations.
2. **Block new provisioning:** update partner/relationship to suspended or offboarded per workflow; block auto-creation of users, memberships, and new tokens/grants for the terminated scope.
3. **Revoke user permissions:** disable memberships/grants, groups, delegated administration rights, and shares at target applications.
4. **Revoke workload permissions:** disable OAuth clients, credentials, keys, certificate trusts, webhook subscriptions, or tokens generated by the integration; rotate previously shared secrets as needed.
5. **Handle sessions and tokens:** sign out/destroy sessions, refresh tokens, and curtail issued access tokens via supported system mechanisms. Do not assume locking the partner immediately expires JWTs.
6. **Stop trust and provisioning:** disable federation/SCIM configs when no remaining relationship uses them; ensure delayed sync jobs do not recreate revoked users/grants.
7. **Check related systems:** auxiliary apps, test environments, data shares, BI tools, document stores, and manually provisioned accounts.
8. **Handle data and evidence:** retain, return, delete, or anonymize data per contract and regulation; keep audit evidence per policy. Complete reconciliation and revocation sign-off.

Exact order may vary by security crisis, architecture, and contract. In an incident requiring immediate containment, **blocking access capability** takes priority over administrative steps.

### 6.2. Do not equate locking the IdP with revoking at A

Even if B deletes an employee's account from IdP B, A may still retain local users, live sessions, refresh tokens, data shares, or API credentials. Terminating a relationship must also handle B's workload identities, because workloads do not follow an employee's HR lifecycle.

### 6.3. Distinguishing offboarding one person, one integration, and an entire partner

| Termination scope | Intended impact | Should not erroneously revoke |
|---|---|---|
| One B employee leaves a project | That person's memberships, grants, and sessions in the project | Other eligible B employees |
| One B workload is replaced | Client, tokens, certificates, and permissions of the old workload | Other valid integrations of B |
| One contract or tenant ends | All permissions originating from the corresponding relationship | Other active contracts if separated |
| Entire A–B collaboration ends | All grants, federation, provisioning, and workloads serving only B | Data and logs under retention obligations |

## 7. RBAC/ABAC: separating partner identity from authorization decisions

A person or client belonging to B must be evaluated by **relationship with B, principal status, resource scope, and current conditions**.

### RBAC

RBAC maps roles to permissions, for example:

- `partner_order_viewer`: `orders.read`, `reports.read`;
- `partner_operator`: `orders.read`, `orders.update_status` on assigned projects;
- `partner_integration_client`: `orders.read` or `orders.create` per API contract;
- `partner_admin_delegated`: manage B's members within the ceiling delegated by A.

Delegated admin rights do not implicitly include granting oneself global administrator or accessing other tenants. A still controls the permission ceiling and audits every action performed by a partner admin.

### ABAC and scope

ABAC further evaluates partner, relationship, action, and resource attributes: `partner.status`, `contract_validity`, `principal.kind`, `membership.status`, tenant, project, sensitive data, time, and security context.

~~~text
authorize(subject, action, resource, context):
    if not context.authentication_valid: deny

    partner = load_partner(subject.partner_id)
    if partner.status != "active": deny

    relationship = load_relationship(subject.partner_id, resource.context_id)
    if relationship.status != "active": deny
    if now >= relationship.valid_until: deny

    if not subject.active: deny
    if not has_valid_partner_membership(subject, partner.id): deny
    if not resource_in_allowed_scope(subject, relationship, resource): deny
    if not entitlement_allows(subject, action, resource): deny
    if not satisfies_data_policy(subject, resource, context): deny

    allow
~~~

This is **policy pseudocode**, not a specific engine. In real applications, authorization checks must occur at the resource server/backend for each sensitive operation; hiding buttons in the UI does not protect an API.

### Cross-tenant access trap

Suppose user U of B has the "viewer" role. If the API only checks that U has the viewer role without verifying that **`resource.tenant_id` belongs to B's membership/grant**, U can read C's orders by changing the ID in the path. This is an object-level/cross-tenant authorization bug.

Better: the authorization decision must combine **role + `partner_id`/tenant + resource ownership + contract scope**. When U has multiple memberships across multiple partners, the system must explicitly select the access context and avoid mixing permission sets across partners.

## 8. Federation, SSO, and provisioning in partner identity management

### 8.1. OIDC/SAML answers the authentication question

Federation enables A to trust login evidence from B's IdP when meeting agreed configurations. A must handle:

- **Issuer pinning:** accept only the `issuer`/`entityID` registered for the corresponding partner;
- **Audience/client binding:** tokens meant for other apps cannot be reused;
- **Signature/key validation:** check trusted keys and metadata, handle key rotation;
- **Subject mapping:** `(issuer, subject)` pair or stable SAML identifier;
- **Token/session security:** validity times, anti-replay, allowed redirects/callbacks;
- **Authorization mapping:** include only permissions approved by A.

Some IdPs support groups, tenant identifiers, or organization claims; those claims can help map memberships **when agreed upon and verified**, but do not automatically become authorization decisions.

### 8.2. SCIM manages record lifecycles

When A integrates SCIM with B, the provisioning system can create, update, or deactivate users/groups at A. Changes must be controlled:

| Provisioning event | Desired action at A | What to verify |
|---|---|---|
| Create user | Create missing local principal, bind to right partner | Anti-duplication/mis-linking, invitation state |
| Change attributes | Update valid attributes | Prevent arbitrary attributes from elevating privilege |
| Add group membership | Map to approved entitlements | Group scope and administrative rights |
| Remove group membership | Revoke grants derived from the group | Do residual permissions remain in other apps? |
| Deactivate user | Lock access and handle sessions/grants per policy | Confirm at resource server |
| Sync failure | Controlled retry and alerting | Detect mismatch between desired and actual state |

**SCIM does not replace owner approval, access reviews, or session revocation.** Periodic reconciliation is needed between the identity source, IAM records, and actual permissions in applications. Especially ensure records from old sync flows cannot reactivate permissions after a partner has been offboarded.

### 8.3. JIT provisioning and invitation constraints

JIT is convenient when B has many infrequent users: a local user is created only upon first login. Still, JIT requires explicit eligibility conditions such as an unexpired invitation, approved sponsor, active partner, and matching issuer mapping. If an app pre-grants access to every account on domain B, any user at B could bypass the approval workflow.

## 9. Partner workload identity: APIs and automated integrations

Partner relationships often involve non-interactive tasks: inventory syncing, sending webhooks, delivery reporting, and invoice processing. Such tasks require **dedicated workload identities** bound to the partner.

### 9.1. An OAuth 2.0 client credentials pattern

A client operated by B obtains an access token from an authorization server accepted by A and calls A's API. Reference flow:

~~~mermaid
sequenceDiagram
    participant C as B's Workload
    participant AS as Authorization Server
    participant API as A's API
    participant P as Policy / Partner Registry
    C->>AS: Client authentication + client_credentials grant
    AS-->>C: Access token (audience, scope, expiry)
    C->>API: HTTPS + access token
    API->>API: Validate token (issuer, audience, signature, expiry)
    API->>P: Check partner, client, scope, tenant, relationship
    P-->>API: Allow or deny
    API-->>C: Permitted result or access error
~~~

For secure deployment:

1. A issues/registers **dedicated clients per partner, application, environment, and purpose**; binds the client to the verified `partner_id`.
2. The client authenticates to the authorization server using an appropriate method such as `private_key_jwt`, mTLS, or a properly protected client secret.
3. The access token has an appropriate audience, scope, and lifetime; the resource server must validate the token properly before processing.
4. Policy verifies specific permissions and the partner's current state; never use a generic "admin" scope for all integrations.
5. Secrets, private keys, and certificates are stored in a secret manager, with an owner, usage logs, and a rotation/revocation plan.

**OIDC ID tokens describe user authentication; do not substitute them for access tokens when calling APIs.** Every API containing partner data must authorize on the backend even when the token is valid.

### 9.2. mTLS and certificates

mTLS can authenticate both ends of a connection and, in some designs, bind an access token to the client certificate. However, **a valid certificate only proves key possession and configured trust**; the API still needs to verify the partner, client, action, tenant, and contract scope. Certificate expiration or rotation must be coordinated to avoid outages and avoid keeping old keys too long.

### 9.3. Principles for service accounts

If a system does not support workload federation/OAuth and requires a service account, that account must still have:

- An owner at A and an operational contact at B;
- Purpose, resources, least-privilege permissions, and expiration or review schedule;
- Centrally managed credentials, rotation, and environment separation;
- Independent disable capability, logged under the workload's identity;
- Explicit binding to the partner relationship for automatic revocation when collaboration ends.

Do not use an employee's human account at B as a long-lived robot and do not share a single credential across multiple partners; doing so breaks traceability and selective revocation.

## 10. Reducing residual access and detecting drift

A system managing only *desired state* in IAM can miss actual permissions in applications or data stores. Especially for partners with many applications, **reconciliation** is required across:

1. Active relationships and contracts;
2. Synchronized/provisioned identities;
3. Configured groups, roles, grants, and resource shares;
4. Active sessions/credentials/tokens within system-supported limits;
5. Actual accounts and permissions on target systems.

Example: partner B completes project F1, IAM removes group F1, yet the BI app copied read permissions into a standalone ACL. Without reconciling the BI ACL, residual access persists.

**Risk-based access reviews:** sponsors and resource owners periodically confirm: "Is B still a valid partner?", "Who needs which permissions?", "Which machine permissions are still used?", "Which integrations are inactive?", "Are any delegated admins exceeding scope?". When major changes occur—such as a new contract, owner change, or incident—trigger an out-of-band review.

### Useful metrics

| Metric | Operational meaning |
|---|---|
| Active partners without a valid owner/sponsor | Risk of an unaccountable relationship |
| Number of expired-contract partners with active principals | Direct residual access risk |
| Number of overdue or unreviewed grants | Weak validity and approval evidence |
| Time from Leaver event to revocation at target systems | Measures revocation latency against risk-based SLA |
| Unreconciled SCIM/provisioning errors | Likelihood of IAM and app state drift |
| Workloads without an owner/rotation | Risk of forgotten credentials |
| Cross-tenant authorization denials | Signal requiring investigation, not automatically an attack |

Alert thresholds and review frequencies must fit application sensitivity, contracts, and operational needs; no single cadence fits all partners.

## 11. Auditing: who granted, who used, and who revoked permissions?

Auditing does not just record logins. For partner identity, the trail must cover the **organization**, **principal**, **grant**, and **access request** levels.

| Event type | Information to record |
|---|---|
| Partner creation/approval | `partner_id`, request, verifier, sponsor, contract/scope |
| Federation trust change | Before–after issuer/entityID, approver, effective time |
| User/client provisioning | Principal, event source, method, status, owner |
| Grant/change/revoke access | Requester/approver, role, tenant, resource, expiry, outcome |
| Login and API calls | Partner, principal/client, resource, action, timestamp, allow/deny |
| Credential rotation/revocation | Client, key/certificate reference, timestamp, status |
| Review and offboarding | Before–after permissions, confirmed systems, unresolved errors |

Illustrative log example, omitting sensitive data:

~~~json
{
  "event_type": "partner.grant.revoked",
  "timestamp": "2026-11-20T09:00:00Z",
  "partner_id": "P-2048",
  "principal_id": "user-835",
  "tenant_id": "tenant-b-vn",
  "resource": "project-F1",
  "grant": "orders.read",
  "reason": "contract_scope_changed",
  "requested_by": "partner-owner-17",
  "approved_by": "resource-owner-3",
  "result": "applied",
  "correlation_id": "change-82f3"
}
~~~

Avoid logging access tokens, passwords, private keys, or personal data beyond investigative needs. Audit logs must have restricted read access, integrity protection, and a retention policy. For permissions affecting sensitive data, maintain correlation IDs sufficient to trace requests from IAM to target applications.

## 12. Common design mistakes

| Mistake | Why it is dangerous | How to fix |
|---|---|---|
| Using email domain to identify a partner | Domains can change, be shared, or be hijacked; says nothing about authorization | Bind `partner_id` to verified sources and explicit memberships |
| Treating a valid token as authorization | A token only proves certain authentication/delegation conditions were issued | Check relationship, entitlement, and resource scope |
| Grouping all partners into one shared role | Prone to cross-tenant data leakage | RBAC combined with backend ABAC/tenant checks |
| Letting partner IdP decide all admin rights | External party could elevate privilege beyond what A approved | A maintains role mapping, permission ceilings, and privilege approvals |
| Processing Leaver only at partner B's IdP | Sessions, local grants, and API clients at A may remain alive | Revoke cross-system and reconcile outcomes |
| Sharing an OAuth client across multiple partners | Cannot trace or selectively revoke | Separate clients and credentials per partner, environment, function |
| Deleting partner record immediately on end of collaboration | Loses audit links and contract evidence | Deactivate then retain/delete per retention policy |
| Changing IdP based solely on an email request | Trust relationship can be hijacked | Out-of-band verification, approval, testing, and controlled migration |
| Failing SCIM sync without alerts | Actual permissions drift from desired state | Retries, dead-letter/queue if used, alerts, and reconciliation |

## 13. End-to-end case study: supplier partner B

Company A operates an ordering system. B is a shipping provider needing three employees plus one automated application:

| Milestone | Event | Required IAM action |
|---|---|---|
| Day 1 — Joiner | A signs contract with B for shipping services in Vietnam | Verify B, create `partner_id`, record sponsor and scope, set expiration date |
| Day 5 — Federation | B proposes an OIDC IdP | Register trusted issuer, test login, MFA, and principal mapping |
| Day 6 — Human access | Three B staff need to view orders | Invite/SCIM per approval; assign viewer scoped to tenant B and delivery project |
| Day 7 — Workload | B's app needs an API to update status | Register dedicated OAuth client, grant `orders.update_status` scoped to B |
| Day 40 — Mover | B expands to Central region | Approve new scope, update permissions, and remove inappropriate grants |
| Day 65 — Individual Leaver | One B employee resigns | Disable membership, revoke that person's sessions and grants, reconcile |
| Day 80 — Key rotation | B rotates client keys | Verify new credential, monitored transition, remove old key |
| Day 120 — Contract ends | B ceases supply | Block partner, revoke all related users/clients/grants, verify and handle data |

If A deletes only the three users while ignoring the OAuth client, B's application can still call APIs after Day 120. If A disables only the client while forgetting web portal permissions, B's employees can still log in. **Completing Partner Leaver requires checking all users, workloads, trusts, and target applications**.

### Two different authorization decisions

**Valid request:** Employee B logged in from A's trusted issuer; account is bound to partner B, active membership, valid contract; action is viewing an order in an approved project. Result: allowed when all relevant security conditions are met.

**Denied request:** That same user changes the order ID to an order belonging to partner C. Despite a valid OIDC token and viewer role, the resource does not belong to B's tenant/scope. Result: denied at the API, logged, and potentially triggers behavioral alerts.

## 14. Partner IAM deployment checklist

Before granting a partner production access, engineering, security, and resource owners should verify:

1. Partner has a stable internal identifier, verified legal entity, clear sponsor/owner, and collaboration purpose.
2. Contract, relationship expiry, tenants, projects, and data types are managed as authorization conditions.
3. OIDC/SAML federation has secure trust configuration and issuer → partner mapping; IdP/key change process exists.
4. Both user and workload principals are bound to `partner_id`, owner, scope, and separate lifecycles.
5. SCIM/JIT/invitations do not auto-expand permissions beyond approvals; sync errors are monitored.
6. RBAC/ABAC checks partner state, membership, contract validity, and tenant/resource scope at the backend.
7. Machine credentials are protected, environment-separated, rotated, and revocable.
8. Joiner–Mover–Leaver processes cover organization, user, and workload levels.
9. Cross-application offboarding checks sessions/tokens/grants and has reconciliation mechanisms.
10. Audit logs, access review schedules, orphan partner reports, and residual-access revocation metrics are in place.

## 15. Self-check

**Question 1.** Partner B has an IdP accepted by A. A new employee of B signs in successfully—does that person have permission to view all of B's orders?

**Answer:** No. Authentication success alone is not enough. There must be a valid principal/membership record, permission approval, role, tenant/project scope, and active access conditions.

**Question 2.** Why should `partner_id` be separated from the partner's email domain or issuer?

**Answer:** Because domains and IdPs can change, be shared, or have multiple configurations. A stable internal `partner_id` helps maintain the collaboration relationship, permission history, and audit trail, while external identifiers are mapped in a controlled manner.

**Question 3.** When terminating a contract with B, is blocking SSO login sufficient?

**Answer:** Not yet. You must address local users, grants, groups, sessions, downstream applications, OAuth clients/service accounts, credentials, trust configurations, and shared data; verify revocation succeeded.

**Question 4.** When B changes IdP, can users be matched by email to preserve existing permissions?

**Answer:** Do not auto-merge. You must verify the change request, authenticate the old–new identity binding via a trustworthy method, re-check permissions, and remove the old trust properly.

**Question 5.** If SCIM already synced `active=false`, can access reviews and API client checks be skipped?

**Answer:** No. SCIM only affects configured records and integrations; it does not automatically control all sessions, machine credentials, and resource grants. Access reviews and reconciliation at target systems remain necessary.

## Conclusion

Partner identity is the **partner-relationship-level** identity governance foundation in IAM. It connects **organization verification, IdP/SSO and federation, SCIM/provisioning, RBAC/ABAC, user and workload identities, auditing, reviews, and permission revocation** into one unified lifecycle. Applying the **Joiner–Mover–Leaver** model at both the organization and principal levels ensures partners hold only permissions serving active relationships, while reducing orphan accounts, forgotten credentials, and residual access after changes or termination of collaboration.

# Partner Review: Reviewing Partner Relationships and Access in IAM

## 1. What is partner review?

**Partner review** in **Identity and Access Management (IAM)** is the systematic process of verifying whether **a partner organization, the humans and workloads representing it, and permissions granted on organizational resources** still satisfy business and security conditions. Review is not merely checking whether a company still has a contract; it must examine **who still needs what rights, for which tenant/project/resource, for how long**, who is accountable, and whether decisions are actually enforced on target systems.

Example: Company A collaborates on distribution with Company B for one year. Quarterly, A reviews 12 guest accounts of B employees, two OAuth clients, order-portal access groups, document shares, and a production support session. After three months, only 8 B staff remain involved, project P42 finished, and one API client stopped operating. A valid review outcome might **keep rights for the 8 task-assigned people, remove 4 people, revoke P42 grants, and disable the unused client**, while updating expiries and confirming actual permissions on target systems.

Partner review connects to the **Joiner–Mover–Leaver (JML)** model of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`:

- **Joiner:** verify partner, representatives, auth source, and grant initial access; review confirms provisioning records have grounds.
- **Mover:** when staff, contracts, data, or projects shift, reviews help pinpoint old rights to strip and new rights to approve.
- **Leaver:** when users or partnerships end, reviews detect leftover permissions and track verified revocation.

Mechanisms including **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and access governance** provide inputs/tools letting partner reviews check both business decisions and technical enforcement.

### Learning objectives

After this lesson, learners can:

1. Distinguish organization/contract-level, principal-level, grant-level, and workload-level reviews.
2. Design **access review/recertification** campaigns aligned to risk and JML events.
3. Assign sponsors, partner managers, resource owners, IAM, and independent reviewers properly.
4. Assemble an evidence package of existing permissions, usage, and approval provenance.
5. Evaluate **keep, reduce, revoke, reassign, suspend, escalate** options and verify post-decision.
6. Detect residual access across guests, groups, SaaS ACLs, tokens, API clients, and service accounts.
7. Establish auditable runbooks, KPIs, and review completion criteria.

## 2. How does review differ from authentication, provisioning, and offboarding?

Review answers **is this permission still justified and policy-compliant?**. Supporting systems handle separate questions:

| Activity | Core question | Output |
|---|---|---|
| Identity verification | Who is the principal or partner? Is there trusted evidence? | Verified identity/relationship |
| Authentication and SSO | Via which IdP did the principal log in, and is the proof valid? | Authenticated session or identity |
| Provisioning (JIT, SCIM) | Which records/users/groups need creating, updating, disabling? | User/group state at target system |
| Authorization (RBAC/ABAC) | Is a specific request allowed? | Allow/deny per policy |
| **Partner review** | Are the relationship, principal, and current rights still needed and scoped? | Keep/change/remove decisions, evidence, and execution tasks |
| Offboarding/Leaver | When need ends, what must be revoked? | Applicable rights, sessions/credentials, and trusts invalidated |
| Reconciliation | Do actual rights match desired IAM state? | Drift, remediation, and verification |

A B user may still log in validly via OIDC while no longer working on A's project. Review determines the access lacks justification; **the revoke decision must be executed** by IAM/applications. Clicking "Revoke" in a review UI **does not automatically guarantee** old JWT sessions or direct shares disappeared.

### Access review and recertification

**Access review** is comparing existing rights against needs. **Recertification** is the accountable confirmation that a permission stays or must be altered/revoked. A review campaign may encompass numerous recertification decisions across principals, roles, relationships, and resources.

Do not confuse **completing a review form** with **post-review permissions having synced and been verified across all systems**. Track the two states separately.

## 3. At what levels do we review?

One partner may span multiple projects, contracts, and identity sources. Approving `"partner-B: active"` alone is insufficient to assert every individual right remains valid.

### 3.1. Organization and contractual relationship level

| Object | What to verify |
|---|---|
| Partner organization | Are legal entity/contacts still verified; status active/suspended? |
| Contract/relationship | Is the contract valid; have purpose, data, or projects changed? |
| Sponsor | Is there an accountable internal person still eligible? |
| Resource owner | Who holds authority to approve entitlements on shared resources? |
| Trust profile | Are IdP issuer/entityID, federation/broker, SCIM integration still used? |
| Subcontractor | Are there new subcontractors or unapproved personnel? |

**A partner may remain active while one relationship expired.** Reviews must evaluate permissions by contract provenance. If B holds contract P51 yet P42 ends, revoke P42 grants and keep appropriate P51 grants—never blindly lock or keep all of B.

### 3.2. Human external user and guest level

For each principal:

- Does the person still work for B and join the exact approved work item?
- Does the local guest link to the right external subject/IdP?
- Are valid sponsor and resource owner present?
- Which tenant/project memberships remain needed?
- Which groups, app roles, direct shares, and privileged grants remain active?
- Are there long-unused, expired, or unaccepted-invitation accounts?
- Are there signs of shared accounts, duplicate identities, or flawed account linking?

**Last sign-in is insufficient as sole evidence.** Someone inactive for six months may still hold high-risk grants, while someone logging in daily might be using permissions beyond the contract.

### 3.3. Workload and service account level

OAuth clients, API keys, webhook credentials, service accounts, and workload federation subjects typically run non-interactively. Reviews must identify **technical owner**, **business sponsor**, and **originating relationship**.

| Workload attribute | Review question |
|---|---|
| Client/service principal | Which integration does this client still serve? |
| Contract/partner | Which relationship authorizes this client's access? |
| API action/scope | Are any actions excess or overly broad? |
| Tenant/resource | Does the client operate only on data in the right tenant and resource type? |
| Credential/key | Are keys/certs protected, rotated/reviewed properly, and still needed? |
| Last activity | Does inactivity mean retired service, or anomalous usage requiring investigation? |
| Technical owner | Who updates, rotates keys, and revokes? |
| Business owner | Who attests the integration still has a business need? |

Evaluating machines is mandatory for a complete review: **human access reviews cannot detect an API client quietly continuing to pull data after a project ends**.

### 3.4. Grant, tenant, and resource level

A local principal may participate in two tenants or two projects, each grant owned by a different sponsor. Reviews should break down to a **sufficiently granular membership/grant level**:

- Partner ID and relationship/contract ID;
- Principal ID and principal type;
- Role, action, resource, tenant, project, and environment;
- Permission provenance: request, group, inheritance, direct share, or delegated administration;
- Approval, sponsor, resource owner, and expiration;
- Status in central IAM and target applications.

You cannot recertify accurately by asking only "keep account U?", since U might need P51 rights yet no longer be permitted to view P42.

## 4. Who is accountable during a partner review?

| Role | Primary responsibility |
|---|---|
| **Partner/vendor manager** | Confirm legal entity, contract relationship, contacts, subcontractors, and collaboration state |
| **Business sponsor A** | Confirm human/workload still has business need and purpose for each grant |
| **Resource/data owner A** | Decide roles, actions, data scope, and conditions on resources |
| **IAM/Identity Governance** | Prepare inventory, coordinate campaigns, execute grant changes, track results |
| **Security/Compliance** | Define risk-based controls, SoD, exceptions, audits, and anomaly monitoring |
| **App/API owner** | Export actual permissions, strip target ACLs/roles, verify remediation |
| **Workload technical owner** | Confirm service/API clients, keys, certificates, rotation schedules, and integrations |
| **IdP contact at B** | Verify B's staff status, emit change/Leaver signals via trusted channels |
| **Independent auditor** | Inspect evidence, separation of duties, and completeness |

Sponsors **cannot implicitly approve production admin rights** if policy mandates independent resource owner/Security approval. Conversely, app owners should not self-assert a contract need remains valid without sponsor or partner manager confirmation.

### 4.1. Do reviewers have sufficient knowledge and authority?

Rubber-stamp reviews dump hundreds of permission rows onto managers who do not understand the application. Reviewers need to know **what action the permission allows, on which resource, at what risk level, and with what work basis**. For complex technical roles, IAM should provide role descriptions or involve app owners.

If access belongs to another project, reviewers should **reassign** to the authorized owner rather than clicking Keep blindly. Prevent privilege requesters from self-confirming every approval step when policy mandates separation of duties.

### 4.2. Sponsor resigns or fails to respond

Systems must detect when a sponsor resigns/changes jobs, find sponsored grants, designate a recipient per workflow, and demand re-attestation. High-risk or overdue rights can be suspended/revoked per policy. **Silence never means approving indefinite extension**.

## 5. When should partner reviews trigger?

An effective program needs both **risk-based periodic reviews** and **event-driven reviews**.

### 5.1. Risk-based periodic reviews

| Access group | Characteristics | Review direction |
|---|---|---|
| Bounded, non-sensitive doc reading | Low impact, small scope | Aligned with cadence and contract |
| Viewing personal/customer data | Carries data-protection obligations | More frequent, requires data owner and clear scope |
| Cloud admin / production support | Privileged, broad blast radius | Tight and event-driven reviews, consider PAM/JIT |
| Data-sync API clients | Continuous operation, long-lived credentials | Check owner, purpose, scopes, logs, and rotation |
| Delegated administration | Partner can grant permissions to others | Review role ceilings, group rosters, audits |
| Subcontractors or shared accounts | Low accountability clarity | Re-verify principals, replace shared accounts if feasible |

No single fixed schedule fits every organization. Frequency should weigh **data sensitivity, privilege level, revocability, contractual terms, and internal policy**. Avoid relying solely on "quarterly" reviews while ignoring mid-cycle changes.

### 5.2. Event-driven reviews

- **New Joiner:** partner onboarding, adding guests, adding OAuth clients, or new data scopes;
- **Mover:** duty shifts, tenant moves, privilege increases, IdP changes, subcontractor switches, sponsor changes;
- **Leaver:** B person resigns, project/contract ends, client retires;
- **Access anomaly:** repeated cross-tenant attempts, unexpected admin roles appearing;
- **Credential event:** leaked secret, certificate rotation, ownerless keys;
- **System event:** new app integrated with IAM, role or data schema changes;
- **Governance event:** partner suspended, audit finding, overdue review, SoD conflict;
- **Operational event:** SCIM failure, inactive user retaining downstream grants.

For an **active incident**, never wait for a review cycle: incident response policy may mandate **immediate access blocking**, followed by investigative review and remediation.

## 6. What data must be collected before a review?

### 6.1. Business data sources

- Partner/contract registry: IDs, statuses, effective dates, and relationship scopes;
- Project/service registry: active projects, resources, and owners;
- Sponsor/resource-owner directory: who remains eligible to approve;
- Ticket/approval systems: business justification, approvers, durations;
- Partner confirmations: who remains involved, which subcontractors are authorized.

### 6.2. Technical data sources

- IdP/SSO: external subjects, issuer/entityID, guest links, and authentication status;
- IAM/grant store: memberships, roles, groups, ABAC attributes, expiries;
- SCIM/JIT: user/group provisioning states, sync errors, record origins;
- Target apps: SaaS rights, ACLs, document shares, repositories, cloud roles;
- API platform: OAuth clients, scopes, audiences, secrets, certificate trusts;
- PAM/ZTNA: special privileges, sessions, infrastructure access;
- Audit/monitoring: recent usage, permission shifts, policy denials, revocation trails.

### 6.3. A well-informed review record

~~~json
{
  "review_item_id": "REV-2026-Q4-0142",
  "partner_id": "partner-B",
  "relationship_id": "CTR-P42",
  "principal_id": "external-user-U",
  "principal_type": "human",
  "sponsor_id": "employee-A-17",
  "resource_owner_id": "owner-A-9",
  "tenant_id": "tenant-B",
  "project_id": "P42",
  "resource_id": "reporting-P42",
  "role": "report_viewer",
  "actions": ["reports.read"],
  "grant_expires_at": "2026-12-31T00:00:00Z",
  "contract_status": "active",
  "grant_source": "approved-request-2042",
  "last_observed_use_at": "2026-10-12T04:00:00Z",
  "target_access_state": "observed-active",
  "review_decision": "pending"
}
~~~

This is an **illustrative model**, not a standard schema for SCIM or IAM products. Resource sensitivity, session trails, trust sources, risk ratings, and prior review cycles can be added. Systems must restrict access to sensitive report fields.

### 6.4. Data quality beats row count

If a permission list shows only email and role without **tenant, project, resource owner, action, or contract provenance**, reviewers struggle to decide accurately. IAM should attach grant provenance early: which request, which relationship, who owns it, and when it expires.

**Email is not a strong enough identifier key.** With OIDC, bind local principals to the **(issuer, subject)** pair from validated ID tokens. With SAML, use stable identifiers tied to configured IdPs/issuers. Partner IdP or email changes require review before transferring grants.

## 7. Workflow of a partner review campaign

Reviews need a start point, a point-in-time item list, reviewers, deadlines, non-response handling, and criteria for **decision enforcement**.

### 7.1. Step 1 — Select scope and create snapshot

IAM defines which partners, contracts/projects, applications, and risk tiers the campaign covers. A campaign may inspect all B2B relationships or focus on specific privileged rights. Record the **snapshot timestamp** and filter policy to know exactly which items entered the review.

Grants may change mid-campaign. Systems must detect items already revoked earlier, changed resource owners, or new grants post-snapshot; never let an old Keep decision resurrect revoked rights.

### 7.2. Step 2 — Enrich data and assign reviewers

Each item needs business justification, partner/contract status, role/action, resource scope, owner, prior review, expiry, and target-system status. Reviewers match scope:

- Sponsor confirms collaboration need;
- Resource owner confirms entitlements and data classes;
- Technical owner evaluates workload/client credentials;
- Security/Compliance reviews privileges or exceptions;
- Partner manager confirms contracts and contacts.

If an assignee resigned or lacks authority, **reassign** before demanding decisions. Apply separation of duties to privileges, preventing beneficiaries from self-approving when policy forbids it.

### 7.3. Step 3 — Require justified decisions

Reviewers must select decisions **per item or well-scoped item group**. Never allow a context-free "Approve all" button across thousands of sensitive grants. Low-risk grants can be grouped to reduce fatigue, yet impact and exceptions must display clearly.

### 7.4. Step 4 — Apply and verify decisions

When reviewers choose Revoke, IAM dispatches deprovisioning tasks to targets. On Reduce, the system computes new permissions and strips excess; on time-bound Keep, updates expiry per approval policy. App owners confirm changes applied, then IAM **reconciles desired/actual state**.

### 7.5. Step 5 — Handle errors and close campaign

A campaign should only be marked complete when:

1. All items have valid reviewers or explicit policy-driven outcomes;
2. Reduce/revoke decisions are executed or covered by managed exceptions;
3. Target permissions are checked within committed scope;
4. All unresolved errors have owners, risk ratings, deadlines, and compensating controls;
5. Audit snapshots, approvals, remediation, and results are archived per retention policy.

### Workflow diagram

~~~mermaid
flowchart TD
    T["Periodic/event trigger"] --> S["Select partner/relationship, scope, snapshot"]
    S --> E["Enrich actual permissions and owners"]
    E --> A{"Valid reviewer?"}
    A -->|"No"| R["Reassign or escalate"]
    R --> A
    A -->|"Yes"| D{"Decision?"}
    D -->|"Keep"| K["Confirm scope/expiry still valid"]
    D -->|"Reduce/Revoke"| P["Create IAM/app owner tasks"]
    D -->|"Suspend"| U["Block per policy and investigate"]
    D -->|"Escalate"| X["Route to Security/resource owner"]
    X --> D
    K --> V["Reconcile and save evidence"]
    P --> V
    U --> V
    V --> Q{"Desired = actual?"}
    Q -->|"No"| F["Remediation + exception tracking"]
    F --> V
    Q -->|"Yes"| C["Close item/campaign per policy"]
~~~

The diagram shows general logic; exact approval paths, states, and automation depend on the IAM product.

## 8. Review decision set and technical meaning

| Decision | When chosen? | Intended impact |
|---|---|---|
| **Keep** | Need persists and grant satisfies policy | Maintain exact scope/expiry, record attestation |
| **Reduce** | Only a subset of actions/resources needed | Strip excess roles/grants, keep valid subset |
| **Revoke** | Need ended, wrong partner, expired contract | Revoke grants/memberships, handle dependent rights |
| **Suspend** | Suspicion, verification needed, urgent risk | Temporarily block scoped access, retain evidence |
| **Reassign** | Reviewer no longer accountable | Transfer to authorized evaluator |
| **Escalate** | Missing evidence, conflicts, sensitive roles | Hand to Security, resource owner, or partner manager |
| **Replace/Remediate** | Misconfigured permissions or invalid owner | Create technical change and verify |

### 8.1. Keep must have an explicit expiry

A Keep decision must not implicitly extend indefinitely. If a contract expires Dec 31 yet the reviewer clicks Keep on Dec 01, the grant must still respect contract expiry or shorter policy limits. Changing expiries needs rationale, proper approval, and auditing.

### 8.2. Reduce differs from deleting the entire account

A B engineer holds staging log-read rights and JIT production support rights. When the maintenance project ends while B still handles staging tests, the reviewer can **revoke the production entitlement** while preserving staging viewer if backed by a valid contract and scope. Deleting the entire guest causes needless disruption.

### 8.3. Revoke must consider dependent permissions

If a role comes via a group, deleting only a direct grant may fail to block access because the group remains mapped. If guest U has a separate file share, removing the group is insufficient. **Review outcomes must calculate effective permissions**, not just single assignment rows.

### 8.4. When evidence is missing

Reviewers should never click Keep just because they do not know what a role does. Flag **Need clarification/Escalate**, ask the app owner to describe the role and resources, and set a response deadline. For overdue sensitive rights, policy may mandate temporary suspension during verification.

## 9. Evaluating risk instead of just role names

Identically named `viewer` roles can carry vastly different impact depending on data and scope. Review risk should weigh at least:

- **Sensitivity:** does the resource hold public, internal, personal, or sensitive financial data?
- **Privilege:** read-only or able to alter configs, delete, grant permissions?
- **Reach:** single object, single tenant, multi-tenant, or org-wide?
- **Persistence:** time-limited rights, ticket-based JIT privileges, or standing admin?
- **Trust assurance:** are identity source and MFA trustworthy, and IdP still approved?
- **Lifecycle confidence:** are sponsor, SCIM/Leaver events, expiry, and recent reviews present?
- **Usage and anomalies:** any anomalous behavior or rarely used permissions?
- **Recovery difficulty:** if abused, how hard is detection/recovery?

### Classification examples

| Permission | Risk-increasing factors | Approach |
|---|---|---|
| Read project P42 tickets | Narrow scope, low-sensitivity data | Review per contract and suitable cadence |
| Read all customer invoices | Sensitive data, large volume | Data owner confirms fields and purpose |
| Multi-tenant bulk export | Broad reach, high leak risk | Narrow scope, separate approval, and audit |
| Edit production configuration | Privileged with operational impact | Prefer JIT/PAM, event-driven review |
| API client with long-lived keys | Credentials unbound to human sessions | Review owner, key rotation, scope, activity |
| Partner B delegated admin | Can grant rights to others | Inspect role ceilings, logs, and memberships |

Do not treat the table as a universal ranking. **Organizations define their own risk scales and review cadences** matching data, architecture, regulations, and agreements.

### 9.1. Auto-recommend where useful, do not auto-decide everything

Algorithms can flag sponsorless users, overdue grants, or inactive clients to recommend Revoke. Yet **inactivity does not prove zero need**, and frequent activity does not prove legitimacy. Policies, reviewers/owners, and controlled appeal/recovery mechanisms remain essential.

### 9.2. Reviewing privileged rights

When partners hold cloud admin, database owner, or production access roles, inspect PAM sessions, tickets, approvers, and reasons why rights are standing. If work arises only during incidents, consider switching to time-bounded **Just-in-Time elevation**. Privilege reviews do not replace emergency monitoring/revocation during incidents.

## 10. IdP, SSO, and federation in partner reviews

### 10.1. Approved trust does not mean every user is approved

**B2B federation** lets B's users log into A via **OIDC/SAML**. A must verify tokens/assertions and trust issuer/entityID. However, IdP B may authenticate thousands of people; **only users attached to valid local memberships/grants may access A's resources**.

Reviews should separate:

1. **Trust profile review:** which issuers/entityIDs remain needed, which signing keys/certificates are managed, and do endpoint/client configs have clear owners and expiries/rotations?
2. **Identity linking review:** are local guests linked to right external subjects without email/issuer mismatches?
3. **Entitlement review:** which roles/tenants/projects/resources come from valid approved sources?
4. **Session assurance review:** do MFA, session, refresh token, and step-up policies fit risk?

### 10.2. Notable OIDC/SAML checks

| Component | What to check in review |
|---|---|
| OIDC issuer / client | Registered to exact partner and application, still active? |
| JWKS/signing keys | Trusted key source, clear rotation method and owner? |
| ID token validation | Does app validate signature, issuer, audience, expiry, and nonce where applicable? |
| SAML entityID / metadata | Correct mapping of SP, IdP, ACS, certificates? |
| SAML response validation | Signature, audience, destination/recipient, time, replay control accurate? |
| Account linking | Uses stable issuer-bound identifier, not email alone? |
| MFA/authentication context | Are assurance claims from B understood and trusted controllably? |
| Logout/sessions | Are permissions at A re-evaluated when B disables a user? |

Partner reviews do not necessarily pentest entire protocols, yet must detect **ownerless** trust configs, **stale unused issuers**, **overbroad mappings**, or **continued logins after relationships end**—routing technical findings to IAM/Security teams.

### 10.3. When B changes IdP or email domain

Never auto-merge old and new accounts by email. Require reliable evidence mapping the new issuer/subject to the local principal and confirm grants remain valid per relationship. If both trusts run concurrently during transition, reviews must verify **migration window and old-trust revocation date**.

### 10.4. Reviewing shared trust

One issuer/SSO broker may serve multiple contracts or partners. If only P42 ends while P51 stays active, never delete IdP trust needed by P51. Review by **references and dependency graphs**, rather than assuming one issuer maps one-to-one to one contract.

## 11. SCIM, JIT, and practical effectiveness of reviews

### 11.1. SCIM assists user/group synchronization

**SCIM** is a structured mechanism for managing users/groups across integrated systems, not a global authorization protocol. In reviews, IAM can compare:

- Active users per provisioning source vs. active users at A;
- Which A roles B's groups map to;
- Whether `deactivate`/`remove group` events applied successfully;
- Retries/errors and missing, duplicate, or late records;
- Whether revoked users were reactivated by stale provisioning.

Example SCIM PATCH deactivating a user:

~~~http
PATCH /scim/v2/Users/guest-1084 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "Replace", "path": "active", "value": false}
  ]
}
~~~

Example shows a request against a single SCIM-capable system, not the full revocation process. SCIM clients must be authenticated and scoped, and targets checked for results. **Setting `active=false` does not automatically kill all app sessions, JWTs, or direct shares**.

### 11.2. JIT provisioning and guest invitations

With **Just-in-Time user provisioning**, first-time signers can receive local principals. Reviews must confirm JIT rules enforce **partner eligibility, invitation/sponsor, or approval** rather than letting any domain-B email claim broad roles.

When ending a relationship, policy must block JIT and old provisioning sources from **re-granting revoked permissions**. Returning former contributors need fresh approvals, not auto-restored past grants.

### 11.3. Desired and actual state

A review item can carry:

- **Approved desired state:** permissions accepted by sponsor/resource owner post-review.
- **Provisioned state:** state IAM/SCIM reports synced.
- **Actual effective state:** what backends, SaaS, repos, or APIs actually allow.

If these three diverge, remediate and re-check. Never close a campaign merely because the UI switched to `approved` or `revoked`.

## 12. Reviewing RBAC, ABAC, and effective permissions

### 12.1. An RBAC role is a starting point, not full scope

**Role-Based Access Control (RBAC)** assigns permission bundles by duty. Yet identically named roles can be assigned far more broadly than the work requires. Reviews must check both **role and scope**.

| Illustrative role | Actions | Scope to confirm |
|---|---|---|
| `partner_report_viewer` | `reports.read` | Tenant, project, report types |
| `partner_ticket_operator` | `tickets.read`, `tickets.update` | Assigned tickets |
| `partner_order_status_writer` | `orders.status.update` | Orders under approved tenant/contract |
| `partner_auditor` | `evidence.read` | Suitably marked audit data |
| `partner_delegated_admin` | `members.manage` | Only A-delegated groups/roles in tenant |
| `partner_prod_support_jit` | Bounded admin actions | Ticket, host, timeframe, and approval |

Avoid retaining `global_viewer` just because a user still needs to view one report in P42. Reviewers can choose **Reduce** to a narrower role or object-level scope instead of keeping tenant-wide rights.

### 12.2. ABAC restricts permissions by context

**Attribute-Based Access Control (ABAC)** evaluates attributes like partner, relationship, principal, tenant, project, resource classification, action, expiry, and authentication criteria. Reviews need to know which attribute sources are trusted and how changes propagate.

API pseudocode:

~~~text
authorize(principal, action, resourceId, context):
    if not context.authentication_valid: DENY
    if principal.status != "active": DENY

    resource = get_resource_from_trusted_store(resourceId)
    if resource is missing: DENY

    membership = get_membership(principal.id, resource.tenant_id)
    if membership is missing or membership.status != "active": DENY

    partner = get_partner(membership.partner_id)
    relationship = get_relationship(partner.id, resource.project_id)
    if partner.status != "active": DENY
    if relationship is missing or relationship.status != "active": DENY
    if now >= relationship.expires_at: DENY

    grant = get_effective_grant(principal.id, action, resourceId)
    if grant is missing or grant.status != "active": DENY
    if now >= grant.expires_at: DENY
    if resource.tenant_id != grant.tenant_id: DENY
    if resource.project_id not in grant.project_ids: DENY
    if action not in grant.allowed_actions: DENY
    if not context.satisfies_data_risk_policy: DENY

    ALLOW
~~~

This is **illustrative pseudocode**; real systems validate tokens/sessions per protocol beforehand and address consistency, policy engines, caching, and explicit denies. Reviewers determine **whether the grant still belongs in this model**, without altering backend logic directly.

### 12.3. Cross-tenant flaws and object-level permissions

Suppose U belongs to B and holds `partner_report_viewer` for `tenant-B`/P42. If report URLs contain IDs, U might probe `tenant-C` IDs. The backend must not stop at checking the viewer role; it must load resource ownership from a trusted source and match tenant/project/membership/grant.

During reviews, sample APIs or apps where roles are granted broadly while resources partition by tenant. Those areas risk **Broken Object Level Authorization (BOLA/IDOR)** if backend checks omit scope.

### 12.4. Separation of duties and delegated admin

If B is allowed to manage its own tenant members, reviewers must check:

1. Is the list of roles B can assign to others restricted?
2. Can B self-assign global admin or grant rights outside tenant B?
3. Do group changes carry audits, owners, and expiries?
4. Do approvers/creators/deployers of sensitive changes violate **Separation of Duties (SoD)**?
5. When B's relationship ends, are delegated admins blocked from recreating rights?

**Reviewing a `delegated_admin` role evaluates not only one person's direct rights, but also their ability to grant rights to many others.**

## 13. Reviewing workloads, tokens, and machine identities

### 13.1. Reviewing API clients is not reviewing users

An OAuth client may run 24/7, lack MFA, and lack any individual resignation event. A technical owner transferring roles does not mean the integration must stop, yet **a new owner must be designated and credentials previously known to the old owner evaluated**.

| Topic | Question reviewer must answer |
|---|---|
| Business justification | Does the client still process data for an active contract? |
| Technical owner | Who deploys, rotates, monitors, and disables the client? |
| Client registration | Is the client isolated per partner, app, and environment? |
| OAuth audience/scope | Do tokens target exact APIs and least-privilege actions? |
| Resource entitlement | Do APIs let the client read/update only exact-tenant objects? |
| Credentials | Are keys/certs/secrets protected with a rotation plan? |
| Last activity | Does zero usage signal a stopped integration or periodic runs? |
| Endpoints/dependencies | Which webhooks, queues, service accounts, or CI/CD depend on it? |
| Revocation readiness | Can it be disabled/rotated without disrupting other partners? |

### 13.2. OAuth scope does not equal business authorization

An access token carrying scope `orders.read` still **cannot** read every order across every tenant. The resource server must validate token properties (issuer, audience, signature/introspection, expiry, scope) alongside business entitlements tied to client, partner, relationship, data, and action.

If client W belongs to B yet requests C's order, the API must deny despite an unexpired token and read scope. Reviews must confirm this enforcement via policy and tests, not by reading scope strings alone.

### 13.3. Inspect both credentials and sessions

Objects to verify depending on environment:

- OAuth client registrations and secrets/public keys;
- API keys, mTLS certificates, workload federation mappings;
- Service accounts and permissions in cloud IAM/SaaS;
- CI/CD tokens, deploy keys, and webhook secrets;
- Refresh tokens, access tokens, and session retention rights;
- Credentials shared across multiple partners or environments;
- Ability to block old tokens when a relationship is revoked.

With OAuth client credentials, access tokens can keep working until expiry if APIs validate tokens offline without checking entitlement state. Reviews must note **revocation capability**, token TTLs, and technical limits.

### 13.4. When a workload loses its owner

An active ownerless client is a significant risk finding. You can:

1. Verify integration provenance and active contracts;
2. Assign a new technical owner and business sponsor if need persists;
3. Review scopes/keys and rotate credentials as needed;
4. If unneeded or unverifiable under high risk, suspend/revoke per policy;
5. Verify the client no longer calls APIs while other valid clients keep running.

Never convert a service account into a human guest account just to "have an owner": human identities and workload identities require separate lifecycles.

## 14. Connecting review outcomes with Joiner–Mover–Leaver

### 14.1. Joiner: checking initial permission quality

Before creating a local guest or new workload, IAM needs partner, sponsor, resource owner, relationship, role/action, tenant, resource scope, and duration. Intake checks prevent overly broad rights during onboarding.

An initial post-onboarding review can catch invited-but-never-redeemed accounts, duplicate users, wrong IdP sources, mismatched group mappings, or ownerless clients. Findings should trigger provisioning fixes and removal of inappropriate rights.

### 14.2. Mover: removing old rights on role changes

Example: U of B moves from P42 to P51. An event-driven review compares before–after grants:

| Before Mover | Approved after Mover | Action |
|---|---|---|
| `reports.read` on P42 | No remaining P42 duty | Revoke P42 grant |
| No rights on P51 | `tickets.read` P51 for 30 days | Approve and provision P51 |
| Active guest account B | Still validly represents B | Keep principal, swap memberships |
| Ticket-based P42 support admin | Ticket closed | End privileged grant/session |

Adding P51 while keeping P42 causes **privilege creep**. Reviews catch and mandate fixing such drift.

### 14.3. Leaver: reviews must trigger verified revocation

Leaver may be one B employee resigning, one workload stopping, one contract expiring, or all of partner B offboarding. Reviews must specify **exact revocation scope**, avoiding accidentally breaking active relationships.

~~~mermaid
flowchart TD
    E["JML event or scheduled review"] --> L{"Access still valid?"}
    L -->|"Yes"| KEEP["Keep exact scope and expiry"]
    L -->|"Partial"| RED["Reduce grants and roles"]
    L -->|"No"| REV["Revoke membership/grant"]
    L -->|"Unclear/risk"| SUS["Suspend or escalate"]
    RED --> DOWN["IAM/app owner executes"]
    REV --> DOWN
    SUS --> DOWN
    DOWN --> SESS["Evaluate related sessions/tokens/credentials"]
    SESS --> VERIFY["Reconcile actual access"]
    VERIFY --> DONE["Audit outcome and remediation"]
    KEEP --> DONE
~~~

**Leaver at IdP B does not automatically revoke all permissions at A.** SCIM inactive also does not automatically kill all JWTs, API clients, and direct shares. Check each enforcement point per review outcome.

### 14.4. Contract renewal is not unconditional renewal

A contract renews for six months with narrowed scope. The sponsor must evaluate each user, workload, and resource. Unneeded P42 rights must be revoked, while valid P51 rights can be extended for the exact approved timeframe.

### 14.5. Changing IdP and migrating accounts

When B changes issuers, reviews must verify binding `(old issuer, old subject)` to `(new issuer, new subject)` with reliable evidence. Never merge accounts by email to carry rights over; old grants can continue post-approval or be revoked per new scope.

## 15. Reconciliation: real enforcement or just paperwork?

### 15.1. Three state layers

| Layer | Example | Why distinguish |
|---|---|---|
| Review decision | U marked Revoke for P42 | Governance intent recorded |
| Provisioning state | IAM/SCIM reports group removal succeeded | Technical command sent/applied within integration scope |
| Actual effective access | U still holds P42 direct share in SaaS | Real permissions can differ |

A campaign can achieve 100% decision completion while verified revocation rates remain low. Track both outcomes separately.

### 15.2. Reconciliation method

~~~text
for each reviewItem in completedDecisions:
    desired = deriveExpectedAccess(
        reviewItem.decision,
        currentPartnerAndContractState,
        approvedGrants
    )
    actual = enumerateEffectiveAccessFromTargets(
        reviewItem.principal,
        reviewItem.resources
    )

    differences = compare(desired, actual)
    if differences:
        assignRemediationToTargetOwner(differences)
        recordRiskAndDueDate(differences)
        verifyAgainAfterChanges()
~~~

Pseudocode does not guarantee every SaaS/API supports enumerating rights; note API-less scope and alternative verification methods. Reconciliation should use consistent partner IDs, principal IDs, and grant provenance to avoid stripping permissions from another relationship by mistake.

### 15.3. Post-decision testing

| Scenario | Expectation |
|---|---|
| U revoked from P42 | Request to read P42 returns DENY |
| U kept on P51 | In-scope P51 request still returns ALLOW |
| Workload W disabled | W cannot fetch new tokens; API denies appropriately |
| Guest B no longer has valid relationship | JIT cannot recreate permissions from old invitations |
| User holds viewer role yet object belongs to C | Backend DENYs due to wrong tenant |
| JIT production access expired | Privileged session/rights terminated |
| B group removed via SCIM | Direct shares and non-SCIM ACLs checked too |

Tests must use authorized fixtures/resources, never probing unauthorized live data. For unexpired JWTs, verify system revocation/TTL behavior and record limits if immediate blocking is unsupported.

### 15.4. When verification is impossible

If a target app lacks suitable APIs or logs, reviews may record `applied but unverified` with an owner and improvement plan, never falsely claiming `verified`. For sensitive access, apply gateway blocks or time-bound compensating controls while awaiting remediation.

### 15.5. Preventing re-provisioning post-review

If a revoke decision lands ahead of a stuck old SCIM sync, the system could delete rights and then accidentally re-grant them. Use **partner/relationship state**, decision versioning, idempotency, and policy checks at apply time. Prevent late-arriving grant events from overriding revoked status.

## 16. Audit evidence and KPIs of a partner review program

### 16.1. Minimum evidence for accountability

Each review item should trace:

1. **Subject and scope:** partner/relationship, principal or workload, tenant, resource, action, role, and expiry;
2. **Permission provenance:** request/ticket, group mapping, or direct share; who is sponsor and resource owner;
3. **Point-in-time context:** snapshot, contract status, existing rights, risk rating, and related usage data;
4. **Reviewer and authority:** who was assigned, whether reassigned, any SoD conflict;
5. **Decision:** Keep/Reduce/Revoke/Suspend/Reassign/Escalate, justification, timestamp, conditions, and new expiry;
6. **Execution:** task ID, target app, applied status, errors, retries, and handler;
7. **Verification:** actual effective access, allow/deny tests, evidence references, drifts, and exceptions;
8. **Closure:** timestamp, accountable owner, and retention-compliant storage.

Audit event example (illustrative):

~~~json
{
  "event_type": "partner_review.decision",
  "campaign_id": "PR-2026-Q4",
  "review_item_id": "REV-2026-Q4-0142",
  "partner_id": "partner-B",
  "relationship_id": "CTR-P42",
  "principal_id": "external-user-U",
  "resource_id": "reporting-P42",
  "decision": "revoke",
  "reason": "project_completed",
  "reviewer_id": "owner-A-9",
  "requested_at": "2026-11-23T07:00:00Z",
  "provisioning_state": "pending",
  "correlation_id": "review-revoke-9d12"
}
~~~

This is **not** proof permissions were revoked: status is still `pending`. Once targets execute and reconcile, systems must log a separate outcome event, optionally including target IDs and verification references. Audit logs must be tamper-resistant, read-restricted, and retention-compliant; **never log passwords, private keys, or usable access tokens**.

### 16.2. KPIs to track

| KPI | Interpretation |
|---|---|
| Review coverage | Percentage of in-scope principals/grants/workloads included in campaign |
| Decision completion rate | Percentage of review items with valid decisions |
| Verified remediation rate | Percentage of Reduce/Revoke decisions verified on targets |
| Overdue reviews | Items past deadline or lacking an eligible reviewer |
| Orphaned partner access | Grants lacking valid sponsor/owner/relationship |
| Residual access after revoke | Permissions still effective in apps post-revocation decision |
| Time to verified revoke | Elapsed time from decision/Leaver event until access blocked verification |
| Privileged external grants | Standing or overdue admin/production rights |
| Workload credentials without owner | Clients/keys/certs lacking valid technical owner |
| SCIM/JIT exceptions | Provisioning drifts, recreated accounts, or sync errors |
| Cross-tenant policy denies | Control signal or anomaly needing analysis |

Metrics must state **denominator, scope, and measurement period**. For instance, 100% decision completion does not prove 100% deprovisioning. A campaign covering 50% of systems cannot be reported as having reviewed all partner rights.

### 16.3. Do not optimize for Approve-click speed

If reviewers are evaluated solely on decision count, they may bulk-click Keep without inspecting permissions. Better to track **data quality**, accurately stripped excess permissions, remediation latency, and orphan/privilege detection.

### 16.4. Use only necessary data

Reviews may require personal identities, contracts, and activity logs. Scope reviewer visibility, minimize unnecessary fields, restrict report exports, and retain per policy. Login or activity data supports access decisions rather than becoming surveillance exceeding work needs.

## 17. Case study: reviewing partner B with two contracts

Suppose Company A runs a multi-tenant ordering platform. Partner B holds two contracts:

- **CTR-P42:** order fulfillment in `tenant-B`, ending soon;
- **CTR-P51:** technical support for staging application, still active;
- Partner C has a separate contract unrelated to this review cycle.

B has employees U, V, W; API client `ORDER-SYNC` updating order statuses and client `METRICS` sending operational telemetry. P42 sponsor is S-X; P51 sponsor is S-Y. All B employees authenticate via IdP B; A stores separate guests/memberships.

### 17.1. Permission snapshot at review time

| Item | State at review | Finding | Recommendation |
|---|---|---|---|
| U: `reports.read` P42 | Active, P42 contract ending soon | U will leave project | Revoke upon P42 completion |
| V: `ticket.read` P51 | Active, sponsor S-Y confirms | V still has support duty | Time-bound Keep |
| W: admin in production | Standing admin, ticket closed | No continuous admin need | Revoke admin, use PAM/JIT on approval only |
| `ORDER-SYNC` | Active OAuth client under P42 | Integration stops when P42 closes | Disable client, revoke scopes/credentials |
| `METRICS` | Active workload under P51 | Service still needed, owner switched jobs | Reassign owner, review tokens/scopes |
| U's direct file share | Active SaaS ACL | Missing from IAM grant store | Revoke if P42-dependent |

### 17.2. Campaign execution

**Start day:** IAM takes snapshot, maps grants to CTR-P42/CTR-P51, cross-checks local guests, OAuth clients, groups, and SaaS sharing. IAM uncovers a direct share lacking a source request and a standing production admin permission with no open ticket.

**Reviewer S-X:** confirms U no longer needs P42 on contract end, `ORDER-SYNC` has no remaining purpose, and P42 direct shares must go. P42's resource owner approves revoking exact related grants.

**Reviewer S-Y:** confirms V still needs P51 ticket-read rights. For `METRICS`, S-Y and platform owner appoint a new technical owner, check exact API scopes, and rotate secrets per policy if the predecessor held them.

**Security:** confirms W's production admin role should not be standing; removes admin rights and mandates ticket-based PAM/JIT approvals if needed in future.

### 17.3. Decisions and applied outcomes

| Item | Decision | What to verify |
|---|---|---|
| U / P42 | Revoke | U cannot read P42 reports post-cutover |
| V / P51 | Keep | V still reads exact P51 tickets without crossing tenants |
| W / production | Revoke privileged grant | Zero remaining admin rights or leftover privileged sessions |
| `ORDER-SYNC` | Revoke | Client gets no new tokens and API denies P42 rights |
| `METRICS` | Reassign + Keep scoped access | New owner assigned; client reads P51 data only |
| U / direct share | Revoke | Old share URL/file no longer readable by U |

After IAM removed U's P42 group, the document app retained the direct share. Reconciliation caught the drift. The app owner revoked the share and re-verified; **only then was the item marked `revoked_verified`**.

### 17.4. Testing retention of active relationships' exact rights

B retains contract P51; the system must guarantee **V and `METRICS` continue operating within scope**. Partner C must also log in normally. Never delete B's IdP trust just because CTR-P42 ended, since P51 depends on that trust.

### 17.5. Lessons from the case study

A good review campaign does not mean "every B account was locked." The right outcome is **trimming invalid access, retaining proven valid access, reducing privileges, and closing inventory gaps**. Humans, workloads, trust, and target apps must all be evaluated together.

## 18. Practical runbook: organizing a partner review campaign

### Phase A — Planning

1. Select in-scope partners, relationships, systems, roles, and identity types.
2. Define risk tiers, deadlines, non-response policy, and accountable owners.
3. Gather contract, IdP/SSO, IAM, SCIM, app, API, PAM, and audit sources.
4. List systems unable to export permissions or holding direct shares outside IAM.
5. Capture a versioned/timestamped snapshot and log campaign audit.

**Done criteria:** item list contains minimum data, with inventory and reviewer gaps identified.

### Phase B — Decision preparation

1. Bind every principal/grant to the right partner and relationship.
2. Enrich with sponsor, resource owner, business justification, and expiry.
3. Compute effective rights from groups, roles, and direct shares where possible.
4. Flag special privileges, SoD conflicts, orphaned accounts, stale grants, and ownerless credentials.
5. Assign authorized evaluators and schedule reviews by risk tier.

**Done criteria:** reviewers can answer what this right does, on which resource, and when it ends.

### Phase C — Collecting decisions

1. Reviewers attest Keep, Reduce, Revoke, Suspend, or Escalate per scope.
2. Require justification/new expiry when selecting Keep for high-risk rights.
3. Verify extra approvals when access is sensitive or elevated.
4. Reassign items if a reviewer lost eligibility.
5. Escalate overdue items; never treat silence as approval.

**Done criteria:** every item has a valid decision or managed exception with an accountable owner.

### Phase D — Execution and reconciliation

1. IAM deploys changes using appropriate idempotency/versioning.
2. App owners strip direct shares, ACLs, groups, and roles outside central provisioning.
3. For workloads: disable clients, rotate/revoke credentials, check API grants.
4. Handle sessions/tokens/PAM on revoke so actual access stops.
5. Reconcile desired/actual; run allow/deny tests with authorized data.
6. Create remediation tasks for failed or unverified targets.

**Done criteria:** enforcement satisfies required verification scope without breaking other valid access.

### Phase E — Closure and improvement

1. Archive snapshots, decisions, approvals, target outcomes, exceptions, and owners.
2. Compile separate KPIs for coverage, decision completion, and verified remediation.
3. Analyze root causes of residual access: missing HR/SCIM events, manual grants, owner departures, overbroad scopes?
4. Fix Joiner/Mover/Leaver workflows rather than waiting for the next review to catch the same mistakes.
5. Schedule subsequent periodic and event-driven reviews per policy.

**Done criteria:** audits suffice to reconstruct decisions, and remaining drifts have resolution plans.

### Campaign configuration illustration

~~~yaml
partner_review:
  campaign_id: "PR-2026-Q4"
  partner_id: "partner-B"
  scope:
    relationship_ids:
      - "CTR-P42"
      - "CTR-P51"
    include:
      - "human_principals"
      - "service_accounts"
      - "oauth_clients"
      - "direct_shares"
      - "privileged_grants"
  reviewers:
    require_business_sponsor: true
    require_resource_owner_for_sensitive_data: true
  decisions:
    allowed:
      - "keep"
      - "reduce"
      - "revoke"
      - "suspend"
      - "escalate"
  verification:
    reconcile_target_access: true
    record_unverified_targets: true
    test_cross_tenant_isolation: true
  close_when:
    require_recorded_decisions: true
    require_remediation_or_approved_exception: true
~~~

This YAML illustrates structure, **not a drop-in production configuration**. Fields and conditions must be tailored to the organization's IAM tools, ownership model, and policies.

## 19. Anti-patterns in partner review

| Mistake | Consequence | Fix |
|---|---|---|
| Reviewing solely by `partner.status` | Expired contracts/sub-projects keep rights | Review down to specific relationship/grant |
| Email-only rosters | Mis-linked identities, unknown scope | Use principal ID, issuer/subject, partner mapping |
| Reviewers bulk-clicking Keep | Rubber-stamped excess permissions | Display business need, risk, and resource scope |
| Inactive sponsor unreplaced | Nobody accountable | Reassign and recertify, handle overdue |
| Reviewing human users only | API clients and service accounts linger | Cover workloads, owners, credentials, scopes |
| Looking only at IdP roles | Rights at A may be granted manually | Reconcile effective rights at target apps |
| Trusting `Global-Admin` group from IdP B | Partner can self-elevate | A-managed mappings/permission ceilings |
| Skipping tenant/object checks | User B reads C's data | Enforce backend ABAC/object-level authorization |
| Auto-Keep when inactive | Misses rarely used sensitive rights or keeps wrong ones | Confirm purpose and risk, never infer from activity alone |
| Unexecuted Revoke decisions | Looks good on dashboard while access remains | Track task/applied/verified and remediation |
| Missing direct shares | Non-IAM ACLs stay alive | Inventory SaaS/file sharing, reconcile |
| Late SCIM re-grants rights | Resurrects revoked users/grants | Relationship state, idempotency, and versioning |
| Contract renewal equals Keep all grants | Privilege creep | Evaluate per principal/action/resource |
| Revoking shared issuer unchecked | Breaks valid partners/contracts | Inspect trust references and dependencies |
| Missing snapshot/audit | Unable to justify who approved | Store decisions, owners, sources, and target evidence |
| Closing campaign with critical errors open | Unknown actual access | Log exceptions/compensating controls and track |

## 20. Partner Review implementation checklist

### A. Scope and owners

- [ ] Partner has clear `partner_id`, relationship/contract IDs, and status.
- [ ] Campaign specifies exact tenants, projects, apps, permission types, and snapshot time.
- [ ] Covers human guests, federated principals, workloads/service accounts, and direct shares.
- [ ] Sponsors, resource owners, and technical owners remain valid and authorized.
- [ ] Systems lacking automated inventory are listed as limitations.

### B. Decision quality

- [ ] Reviewers see business purpose, role/action, resource, tenant/project, and expiry.
- [ ] Approval provenance and contract status exist for every grant.
- [ ] Data sensitivity, privilege, and blast radius are evaluated.
- [ ] Separation of duties enforced for sensitive access.
- [ ] Permits Keep/Reduce/Revoke/Suspend/Escalate with reasons, no indefinite auto-extension.
- [ ] Items lacking eligible reviewers are reassigned; overdue items escalated.

### C. IAM, SSO, and provisioning

- [ ] IdP/SSO trust has owner, controlled issuer/entityID, and mapping.
- [ ] External principals bind via stable identifiers, never merged by email alone.
- [ ] Partner group claims cannot exceed A's RBAC role ceilings.
- [ ] SCIM/JIT handles Mover/Leaver and never re-grants against state.
- [ ] RBAC/ABAC enforces tenant/resource/action/expiry at API/backend.
- [ ] Service accounts/OAuth clients have owners, matching scopes/audiences, and credential lifecycles.

### D. Post-review

- [ ] Reduce/Revoke decisions delivered to exact target systems.
- [ ] Sessions/refresh tokens, access tokens, and PAM evaluated per revocation capability.
- [ ] Direct shares, ACLs, SaaS, repositories, and cloud grants checked when in scope.
- [ ] Reconciliation compares desired vs. actual effective rights.
- [ ] Tests verify denied rights return DENY and other valid rights stay ALLOW.
- [ ] Exceptions have owners, risk levels, deadlines, compensating controls, and verification plans.
- [ ] Snapshots, approvals, audits, and KPI reports retained per policy.

## 21. Self-check

**Question 1.** B's contract stays active and employee U logs in successfully via SSO. Does U still need an access review?

**Answer:** Yes. The IdP authenticates identity, yet does not prove every grant still has a purpose. Reviews must check duties, resource owners, tenants, actions, expiries, and actual permission states.

**Question 2.** A partner holds two contracts P42 and P51. If P42 ends, what must reviewers do?

**Answer:** Revoke P42-dependent grants and verify downstream; keep P51 rights if relationship, owner, and need remain valid. Never automatically disable the entire partner or shared IdP.

**Question 3.** The sponsor clicked Revoke on the dashboard. Is the access review complete?

**Answer:** Only the decision is recorded. IAM/app owners must execute revocation, handle sessions/tokens if relevant, and verify actual access. Target-app failures require remediation or explicit exceptions.

**Question 4.** Why must reviews cover OAuth clients and service accounts?

**Answer:** They are machine identities that can keep running after staff leave or contracts end. Owners, API scopes, tenants, credentials, activity, expiries, and revocability need checking.

**Question 5.** Guest U has not logged in for six months. Can we automatically conclude the access is unneeded?

**Answer:** No. That is an investigative signal, not sole proof. Sponsors and resource owners must verify work items, contracts, active rights, risk levels, and alternate usage.

**Question 6.** SCIM reports `active=false` yet a SaaS still lets U view documents. What did the review uncover?

**Answer:** Desired/provisioned state diverges from actual effective access; rights may stem from direct shares or non-SCIM apps. Strip ACLs, check sessions, and re-reconcile.

**Question 7.** Why not use email as an identifier key to merge users from two IdPs?

**Answer:** Emails can change or be recycled. Verified issuer sources and stable subject identifiers—paired with trustworthy account-linking workflows—are needed to avoid mis-assigning rights.

**Question 8.** User B has `report_viewer` role yet calls an API to fetch `tenant-C` reports. Which component must block it?

**Answer:** The backend/resource server must check resource ownership, tenant/project, and memberships/grants; a viewer role does not implicitly permit viewing all objects.

**Question 9.** An OAuth token stays unexpired after a Revoke decision. Can the reviewer immediately mark Verified?

**Answer:** Only if enforcement mechanisms verified requests are no longer permitted within requested scope. Self-contained tokens may remain accepted until expiry unless APIs check current state; document TTLs/limits or apply compensating controls.

**Question 10.** The sponsor resigns mid-review. What must the system do?

**Answer:** Locate and transfer review items/grants to a newly accountable person, re-verify business needs, handle overdue items or suspend per risk; never treat silence as approval.

**Question 11.** What kinds of KPIs show whether reviews are effective?

**Answer:** At minimum, distinguish coverage, valid decision completion rate, verified remediation rate, orphaned/residual access counts, and time to actual revocation. Approve-click counts alone are insufficient.

**Question 12.** When B returns to collaborate after all rights were revoked, should old roles be restored?

**Answer:** Not automatically. Verify the new relationship/contract, identities, and owners, then grant least-privilege access via a fresh approved Joiner or Mover. Avoid restoring previously revoked rights.

## Conclusion

**Partner review** turns "the partner still has access" into a justified decision reviewed periodically and whenever **Joiner–Mover–Leaver** events arise. Effective reviews evaluate **partner relationships, humans, workloads, per-resource permissions, contracts, expiries, and approval accountabilities** together. **IdP/SSO** provides authentication foundations, **SCIM/JIT** aids provisioning, **RBAC/ABAC** constrains access, while **audits/reconciliation** reveal whether decisions truly took effect.

A campaign is valuable not simply because many people filled out forms, but because the organization **keeps valid needed access, strips excess access, resolves orphan rights, catches drift, and verifies results at target systems**. That reduces residual access without disrupting valid B2B relationships.

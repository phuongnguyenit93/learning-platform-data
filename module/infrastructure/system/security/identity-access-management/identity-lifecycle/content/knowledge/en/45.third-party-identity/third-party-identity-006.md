# Sponsors in Third-Party Identity Management

## 1. Who is a sponsor?

In an **Identity and Access Management (IAM)** system, a **sponsor** is the person or role assigned responsibility by the resource-owning organization to **vouch for the access need of an external identity**. A sponsor is typically an internal employee or manager knowledgeable about the project, contract, and collaboration purpose with a partner, vendor, contractor, or guest.

Suppose Company A hires Company B to test an application. Two engineers from B need access to A's staging environment for six weeks. The project lead on A's side acts as sponsor: confirming the two individuals are involved in the work, requesting log-read access for the exact project's application, specifying an expiration date, and reconfirming when duties change. This person is the **accountable point of contact for the business need** behind the access.

A sponsor is not necessarily:

- The external user being granted access;
- The owner of the identity system or SSO deployment;
- The administrator directly creating accounts;
- The owner of every resource the guest wishes to access;
- Someone authorized to self-approve every privilege, regardless of risk level;
- The HR manager on the partner's side.

A sponsor may concurrently be a resource owner depending on organizational structure, yet the rights to **request, approve, execute, and audit** still need separation per policy. Especially for production rights, sensitive data, or administrative privileges, a sponsor confirming business need does not automatically replace approval from the resource owner, security, or relevant authorities.

### IAM sponsor vs. general project sponsor

In this document, **Sponsor** refers to the **person/role sponsoring third-party IAM access**. The term sponsor can also mean an executive funding a project budget or an organization sponsoring a program. Those roles do not implicitly carry the same responsibilities, authority, or access capabilities as an IAM sponsor.

### Learning objectives

After this lesson, learners should be able to:

1. Explain why each external principal or access relationship needs an accountable owner/sponsor.
2. Distinguish between sponsor, requester, approver, resource owner, IAM administrator, and external IdP administrator.
3. Design access request and review workflows across **Joiner–Mover–Leaver (JML)** with sponsor participation.
4. Connect sponsors with **IdP, SSO, SCIM, RBAC/ABAC, guest accounts, and service accounts**.
5. Handle scenarios where a sponsor changes roles, resigns, becomes unresponsive, or a contract expires.
6. Collect audit evidence to detect and reduce **residual access**.

## 2. Why does third-party identity need a sponsor?

Internal employees typically have HR records as the source triggering Joiner–Mover–Leaver. For external identities, organization A does not always receive events when B's employee resigns, switches projects, or ends a contract. B's IdP may still validly authenticate the user while the access need on A's system has ended.

**The sponsor bridges the business-accountability gap:** they know what work is underway, which principals genuinely need access, when a requirement ceases to be valid, and who at A must be contacted when verification is needed.

| Common problem | Without a clear sponsor | With an active sponsor |
|---|---|---|
| Request to invite an outsider | Nobody confirms justification or scope | Need is attested, tied to project/contract and duration |
| Partner rotates personnel | Predecessor may keep permissions | Point of contact requests revocation and approves replacement |
| Guest inactive for a long time | Unclear whether access is still needed | Accountable person confirms keep, reduce, or revoke |
| Project transfer | Old permissions stack with new permissions | Sponsor triggers before–after permission review |
| High-privilege accounts | Unclear who accepts business risk | Sponsor states justification; resource owner/IAM approves per policy |
| Incident or contract end | Unclear who confirms affected scope | Sponsor coordinates locking, review, and reconciliation |
| Sponsor resigns | External accounts become orphaned | Handover and recertification process exists |

**Having a sponsor is a governance requirement, not an authentication mechanism.** A sponsor's name in a record does not prove the user logged in properly, nor can it replace token validation, MFA, backend authorization checks, or session revocation.

## 3. Role boundaries and responsibilities

An IAM implementation should separate responsibilities across participants so a sponsor cannot both request and self-grant all permissions unchecked.

| Role | Question accountable for | Typical actions |
|---|---|---|
| **External user / workload owner at B** | Who or which system needs access? | Supplies identity and task info, reports changes |
| **Requester** | Who initiates the request? | Submits invite or access change ticket; may be the sponsor |
| **Sponsor at A** | Why does the outsider need access and until when? | Confirms need, duration, partner/project, proactively runs reviews and Leaver |
| **Resource owner at A** | Who is allowed to do what on resources I own? | Approves roles, data, project/environment scope |
| **IAM administrator / automation** | By what technical mechanism are rights granted/revoked? | Provisions users, grants, groups, federation, and deprovisions |
| **Security / compliance** | Which risks and policies must be satisfied? | Sets privilege conditions, SoD, MFA, monitoring, auditing |
| **Partner/vendor manager** | Are contract relationship and org contacts still valid? | Verifies legal entity, contract validity, termination notices |
| **App owner** | Are actual permissions in the application accurate? | Enforces backend authorization, exports permissions, reconciles |
| **Reviewer / auditor** | Is approval, review, and revocation evidence complete? | Inspects trails, exceptions, and remediation |

### 3.1. Abbreviated RACI example

RACI stands for **Responsible** (executes), **Accountable** (ultimately accountable for a decision), **Consulted**, and **Informed**. The table below is only an example for workflow design; actual structures must be approved by the organization.

| Activity | Sponsor | Resource owner | IAM | Vendor/partner manager |
|---|---|---|---|---|
| Confirm request purpose and duration | A/R | C | I | C |
| Confirm contract status | C | I | I | A/R |
| Approve permissions on resources | C | A/R | I | I |
| Technical provision/deprovision | I | C | A/R | I |
| Review whether need remains valid | A/R | C | C | C |
| Verify actual permissions were revoked | C | A | R | I |

An activity may involve Security or other approval tiers even if not fully shown in the table. Avoid using RACI to legitimize missing separation of duties: someone requesting production admin rights should not complete every approval and provisioning step themselves if policy mandates independent approval.

### 3.2. What can a sponsor do and what should they not do?

**Permitted per policy:** open access requests; confirm the external user is collaborating; select project and purpose; propose scope, duration, and permission level; approve business need if delegated; request revocation; re-attest during access reviews.

**Cannot assume authority to:** bypass identity verification, alter an IdP trust issuer on unverified requests, add users to global admin roles, disable MFA checks, allow cross-tenant access, extend grants indefinitely, or delete audit evidence. Technical operations and special approvals remain with authorized principals.

## 4. Data to bind to a sponsor

A system may store the sponsor on a **guest principal**, **partner relationship**, **membership**, **grant**, or **access request**. Good design clarifies **exactly which scope** a sponsor is accountable for; if an outsider participates in multiple projects, their permissions may belong to different sponsors.

| Field | Meaning | Example |
|---|---|---|
| `external_principal_id` | External user identity record | G-1084 |
| `principal_type` | Human or workload | human |
| `home_organization_id` | Verified partner/vendor organization | `partner-B` |
| `sponsor_id` | Accountable internal principal | `employee-A-17` |
| `sponsor_status` | Is sponsor still eligible to serve? | active |
| `business_justification` | Usage rationale | Inspect project P42 reports |
| `contract_ref` / `project_id` | Collaboration and resource basis | CTR-2026-42 / P42 |
| `resource_owner_id` | Decision-maker for resource permissions | `owner-A-9` |
| `approved_role` / `scope` | Role, tenant, project, actions | reader / `tenant-B` / P42 |
| `access_expires_at` | Time permissions end if unrenewed | 2026-12-31T00:00:00Z |
| `review_due_at` | Recertification deadline | 2026-12-01T00:00:00Z |
| `approval_reference` | Ticket, policy version, approval decision | REQ-2042 |
| `actual_provisioning_status` | Applied on target systems yet? | applied / failed / partial |

### 4.1. Sponsor differs from meeting host or invitation sender

Someone sending an email invite may not have long-term accountability or approval authority. **Requester, inviter, and sponsor** may be three different people. Designs must explicitly record who the sponsor is once Joiner finishes, even when invitations are sent automatically or by a project assistant.

### 4.2. One guest with multiple sponsors

Suppose specialist B joins department X's P42 and department Y's P51. Sponsor X is accountable for P42 permissions; sponsor Y for P51 permissions. If X ends collaboration, revoking P42 does not require locking the entire guest while P51 remains valid. Conversely, if user B resigns from B and loses representative authority, all memberships must be processed under the appropriate Leaver event.

This is why **relationship/scope-based grants** are more useful than a single account-wide active flag.

### 4.3. Do not store secrets in sponsor records

Access requests and sponsor records may hold sensitive corporate or personal information. Store only necessary references; restrict view access by role. Never put passwords, access tokens, private keys, or usable credentials into work notes or approval logs.

## 5. Joiner: sponsor initiates an access request

In **Joiner–Mover–Leaver**, the sponsor typically identifies the need and kicks off the workflow for an external user.

### 5.1. Before sending an invitation

At minimum, the sponsor must answer:

1. Which organization does the external person or system belong to, and has the relationship been verified?
2. What exact work requires access, backed by a ticket/contract/project?
3. Which resources, actions, tenants, environments, and data levels are needed?
4. From when until when is access needed; are there separate review cycles and invite expiries?
5. Which resource owner has approval authority? Are Security conditions or privilege approvals required?
6. Which IdP/SSO source, guest identity, and provisioning mechanism will be used?
7. Who notifies A if B's employee leaves the organization or loses the role?

**Least privilege:** If contractor B only needs to read staging logs for 14 days, the sponsor must propose read permission for that exact app and 14 days; never request environment-wide admin rights.

### 5.2. Sponsor-backed Joiner flow

~~~mermaid
sequenceDiagram
    actor B as External User B
    participant S as Sponsor A
    participant O as Resource Owner A
    participant IAM as IAM / Approval Workflow
    participant IDP as Trusted IdP
    participant APP as Target App A
    S->>IAM: Request invite, reason, scope, expiry
    IAM->>O: Submit resource entitlement for approval
    O-->>IAM: Approve/deny per policy
    IAM-->>B: Time-limited invitation if approved
    B->>IDP: Authenticate identity
    IDP-->>IAM: Verified authentication evidence
    IAM->>IAM: Link principal and sponsor, create grants
    IAM->>APP: Provision approved permissions
    APP-->>IAM: Applied result
    IAM-->>S: Notification and Joiner evidence
~~~

The diagram is a logical flow. In real deployments, the relying party/service provider application often receives and validates the OIDC token or SAML assertion directly; IAM may be integrated or act as a broker. The sponsor **does not directly verify tokens**, yet must understand access takes effect only after technical checks and approvals complete.

### 5.3. Approval stages

| Stage | Completion criteria | Primary actor |
|---|---|---|
| Business need | Clear reason, project, contract, duration | Sponsor |
| Identity/relationship verification | Right organization, principal, and trust source | IAM, vendor/partner manager |
| Resource authorization | Role and scope approved | Resource owner |
| Security conditions | MFA, device, PAM/JIT if sensitive access | IAM/Security |
| Provisioning | Local principal, groups/grants created properly | IAM and app owner |
| Evidence/notification | Status and expiry recorded, confirmed with sponsor | IAM workflow |

A sponsor may need to provide additional evidence when the invitee mismatches the expected identity, when a contract expired, or when requested rights exceed project scope. **Approved need does not mean the system provisioned successfully**; distinguish approval state from actual access state.

## 6. Sponsor in identity, SSO, and SCIM setup

The sponsor establishes the business basis; **IdP, SSO, SCIM, local IAM, and resource server** perform separate technical functions.

| Component | Primary job | What the sponsor needs to care about |
|---|---|---|
| Partner IdP | Authenticates B's staff per source policy | Does the partner have trusted contacts and a Leaver reporting mechanism? |
| OIDC/SAML SSO | Delivers authentication evidence to app A | Is trust securely configured, without using email as authorization proof? |
| Guest/local principal | Links external subject to A's record | Does the guest have an owner, status, and right partner? |
| SCIM | Syncs users/groups when integrated | Do Mover/Leaver signals arrive properly and get reconciled? |
| JIT provisioning | Creates record when user first logs in | Are valid invitation/sponsor/grants required before granting rights? |
| RBAC/ABAC | Decides role, tenant, project, and conditions | Does scope match the request accurately? |
| Resource server | Enforces permissions on APIs/data | Can it verify guests do not exceed scope? |

### 6.1. Sponsor is not the IdP owner

When employee B logs in using OIDC/SAML, A must verify issuer, audience, signature, expiration, and protocol conditions; for OIDC, link the principal via the **(iss, sub)** pair from a valid ID token, never email alone. Sponsors must not alter trust issuers or manually merge identities just because B emailed from a matching name.

For SAML, the SP must verify issuer/entityID, audience, signature, time conditions, recipient/destination, and flow constraints. IAM or operations teams configure trust; the sponsor confirms the partner relationship and coordinates with B through vetted channels.

### 6.2. Sponsor does not replace provisioning sources

SCIM can propagate `active`/`inactive` status and groups, but only for supported, properly integrated systems. If B delays sending a resignation event, sponsor A might learn a project ended earlier and must trigger revocation under A's policy. Conversely, a sponsor might not know B's employee resigned, making **access expirations, access reviews, and independent reconciliation** indispensable.

### 6.3. JIT provisioning and JIT privileged access are two different things

- **JIT provisioning:** creating a guest/local principal on first login when approved conditions hold.
- **JIT elevation:** temporarily elevating privileges on sensitive resources for a bounded window/ticket, usually via PAM.

A sponsor may vouch for the need in both, yet granted permissions, approvers, and durations usually differ. Never grant long-lived production admin rights to a guest merely because JIT succeeded in creating the account.

## 7. Mover: sponsor updates needs and prevents privilege accumulation

**Mover** can happen when an external person switches projects, changes roles, switches organizations, changes collaboration format, or when a contract renews with reduced scope. The sponsor must ensure permissions are **recalculated to match the new need**, rather than only adding rights.

### 7.1. Events requiring sponsor action

| Event | Sponsor's question | Related IAM action |
|---|---|---|
| Engineer B moves from P42 to P51 | Is any work remaining on P42? | Revoke P42 grant, approve new P51 permissions |
| From document viewer to editor | Is there justification, duration, and data owner approval? | Approve privilege increase, swap roles, check SoD |
| Contract continues with reduced scope | Which items are no longer allowed? | Remove out-of-contract grants |
| Vendor B replaces person C with D | Does C still need access? Is D verified? | Leaver for C, Joiner for D |
| Outsider transfers to another unit of B | Which identity relationship and contract now apply? | Re-evaluate partner mapping and memberships |
| B changes IdP or email domain | Does the migrated identity belong to the same human? | Run verified account linking workflow |
| Sponsor A changes job | Who assumes sponsorship? | Reassign sponsor and review grants |
| Application changes owner | Does the new owner accept existing rights? | Review under new resource owner |

### 7.2. Evidenced Mover workflow

1. **Receive signal:** from sponsor, partner, contract system, ticket, IdP/SCIM, or access review.
2. **Reconcile actual state:** identify all existing memberships/grants, including direct in-app shares.
3. **Define new need:** sponsor states work item, scope, accountable owner, and new expiry.
4. **Authorized approval:** resource owner decides permissions on their resources; Security reviews privileges when required.
5. **Revoke excess rights:** IAM/app owner removes invalid groups, roles, grants, and special sessions.
6. **Grant scoped new permissions:** specify exact tenant, project, environment, resources, and expiry.
7. **Post-change verification:** test both allowed and denied requests; record before/after rights and outcome.

**Example:** Contractor B has read access to project P42 data. Three months later, sponsor A moves the contractor to P51 and requests adding the editor role. If IAM only adds the P51 role, that person can still read P42 despite no longer working on it. The sponsor must confirm P42 is revoked and P51's resource owner approves the new role.

### 7.3. Conditional renewal

When a contract extends, sponsors must not unconditionally renew every guest or service account. Each renewal must confirm **which principals still participate**, **which grants remain needed**, **whether the partner remains eligible**, **whether the sponsor remains accountable**, and **what justifies the new duration**.

Extending a contract end date does not mean every grant should be extended too. A consulting group may only join the design phase; their rights should expire once that phase finishes even if the master contract continues.

## 8. Leaver: sponsor triggers and tracks revocation

**Leaver** begins when an external user resigns, leaves a project, loses representative authority, reaches contract expiration, loses a valid sponsor, or is suspended for risk. The sponsor is accountable for confirming **access purpose has ended** and coordinating revocation; IAM and app owners execute technically and verify actual permissions.

### 8.1. Distinguishing revocation scopes

| Ending scope | Appropriate handling | What to avoid |
|---|---|---|
| One project P42 grant | Remove exact P42 role/membership, handle dependent sessions/delegations | Wiping valid P51 rights unnecessarily |
| One B person leaves company | Block all local principals/memberships no longer valid under B | Removing one group while keeping other apps |
| One B-operated app retires | Disable related client, keys, API scopes, and workload permissions | Locking only B's employee accounts |
| One A–B contract expires | Revoke all permissions derived from that contract | Missing manually granted permissions |
| Entire relationship with B ends | Offboard users, workloads, federation/provisioning, and downstream rights per scope | Deleting logs or data under retention obligations |

### 8.2. Revocation flow

~~~mermaid
flowchart TD
    E["Sponsor or trusted source triggers Leaver"] --> D["Identify user, contract, scope, and effective time"]
    D --> BLOCK["IAM blocks permissions and new logins by status"]
    BLOCK --> G["Remove groups, roles, memberships, and direct shares"]
    G --> S["Revoke sessions, refresh tokens, temp rights if supported"]
    S --> W["Revoke dependent workloads/credentials if any"]
    W --> R{"Target apps confirmed?"}
    R -->|"No"| F["Log remediation error and track"]
    F --> R
    R -->|"Confirmed"| A["Sponsor receives outcome and audit closes request"]
~~~

Ordering may shift in urgent security incidents: under high risk, **blocking access immediately** takes precedence, with reconciliation and administrative steps continuing afterward.

### 8.3. Revoking permissions is more than locking the IdP

B's IdP may deactivate a user while A still retains:

- Guest/local principals, memberships, or groups;
- Active application A sessions;
- Unexpired refresh tokens or access tokens;
- Direct read rights in SaaS, repositories, or non-IAM ACLs;
- Already-open PAM privileged sessions;
- OAuth clients, API keys, or service accounts previously owned by that person.

An already-issued JWT typically remains valid until expiration **if the resource server only validates the token without evaluating current status**. Revocation designs may use session invalidation, short token TTLs, introspection, revocation where supported, or resource-server policy checks. Never assume a SCIM disable event instantaneously invalidates all access tokens.

### 8.4. What evidence should a sponsor receive?

Sponsors should receive outcomes clearly distinguishing:

- **Requested:** revocation request created;
- **Accepted:** workflow/IAM received and accepted processing;
- **Applied:** target systems reported grant deletion;
- **Verified:** confirmed actual permissions are no longer effective in the revoked scope;
- **Exception:** system error, unverified, or special retention obligation.

A sponsor should not click "done" solely because a ticket closed while an application still retains rights. IAM/app owners must maintain clear error and remediation states; the sponsor coordinates resolving business-scope questions.

### 8.5. When is immediate suspension needed?

If a vendor is suspected of compromise, an external employee loses representative status, or sensitive access cannot be verified, the sponsor can **request suspension** via defined channels. Authorized teams execute access locks and coordinate investigation. Suspension does not automatically conclude an incident occurred, yet bounds risk during verification.

## 9. Sponsor handover and handling orphan sponsors

A common failure point is when sponsor A resigns, transfers departments, or stops overseeing a contract while guests remain active. The former sponsor can no longer approve, while the new sponsor does not yet know which permissions exist.

### 9.1. Events triggering reassignment

- Sponsor resigns, changes roles, or loses project eligibility;
- Contract transfers to another department;
- Project gets a new resource owner;
- Sponsor is suspended or misses overdue reviews;
- Vendor/partner restructures and changes relationship managers;
- External accounts discovered without a sponsor or with a nonexistent sponsor.

### 9.2. Handover workflow

1. **Compile list of grants sponsored by the old sponsor:** by principal, partner, project, scope, and expiration date.
2. **Select a valid new sponsor:** internal to organization A, assigned to the contract/project, and accepts ownership via workflow.
3. **Reconfirm business need:** do not blindly inherit all permissions; special or overdue grants need re-approval.
4. **Update ownership:** record new `sponsor_id`, timestamp, approver, and inherited scope.
5. **Notify and set review deadline:** so the new sponsor does not overlook accounts.
6. **Handle unclaimed permissions:** apply a grace period or suspend/revoke based on risk and policy.

Example: Sponsor X sponsored five guests on P42. X resigns while the contract continues. The system coordinates transferring the five grants to sponsor Y. Y confirms only three people still work on it; the remaining two guests must be revoked. Merely swapping a sponsor name without reviewing permissions does not resolve residual access risk.

### 9.3. Fallback owners and non-response policies

To avoid ownerless records, organizations can register an **owner team** or senior manager as a handover point, with clear rules on who can accept and approve permissions. For overdue reviews, policies can warn, restrict, or suspend permissions by sensitivity, then handle approved exceptions. Never treat "silence as consent to renew."

### 9.4. One sponsor with too many guests

When a sponsor oversees thousands of guests, review accountability easily becomes rubber-stamping. Systems should organize by **team owner, system, contract, project, and review batch**, assigning people with genuine knowledge to attest. Reconciliation data can be automated, but **decisions to keep access** still require an accountable person or authorized policy.

## 10. Access reviews and recertification with sponsors

**Access review** checks whether current permissions remain valid by purpose, role, and duration. **Recertification** is an authorized person's accountable confirmation to keep, reduce, or revoke permissions after being shown sufficient information.

### 10.1. Data fields to display to the sponsor

| Information | Why needed for the decision |
|---|---|
| Principal, origin organization, and linked identifier | Identify the exact human or workload |
| Project, contract, application, and resource owner | Understand business purpose and accountability |
| Permissions and sensitivity level | Assess excess rights or privileges |
| Recent access and usage patterns | Reference signal on active need |
| Creation date, expiry, and prior review | Spot long-lived or overdue grants |
| Effective groups/ACLs/downstream grants | Avoid underestimating actual permissions |
| Previous/current sponsor and approval source | Clarify accountability and history |
| Target app state and sync errors | Do not treat IAM lists as complete reality |

Do not rely solely on **last login**: a rarely used account can be highly sensitive; conversely, a frequently used account may still be accessing beyond approved scope.

### 10.2. Review decisions

Sponsors can issue outcomes within their delegated authority:

1. **Keep:** retain unchanged when need is confirmed and policy is still met.
2. **Reduce:** retain only a subset of permissions or narrow role/scope.
3. **Reassign:** transfer sponsor or resource owner per workflow.
4. **Expire/End:** do not renew or revoke at end date.
5. **Escalate:** route to resource owner, Security, or contract management upon conflicting data.

Decisions are recorded with reason and timestamp. **Keep must not auto-renew indefinitely**; extensions require time bounds and extra approvals when policy demands.

### 10.3. When the sponsor does not respond

A workflow can send pre-due reminders, escalate to the manager/owner team, and then suspend or revoke based on risk. For very sensitive data, policy may deny continuation past the review deadline; for low-sensitivity rights, a controlled grace period may apply. Record exceptions and avoid permanently overdue permissions.

### 10.4. Frequency depends on risk

Outsiders holding production admin, data decryption, or sensitive-info viewing rights generally require stricter verification than guests only reading low-sensitivity docs during a short collaboration. Organizations can combine:

- Risk-based periodic reviews;
- Event-driven reviews upon sponsor, contract, project, IdP, or permission changes;
- Reviews triggered by inactive accounts, missing owners, special privileges, or provisioning drift;
- Emergency reviews during incidents.

No fixed cadence fits every resource. Define SLAs, coverage, and reconciliation methods by governance policy.

## 11. Sponsors and resource-level RBAC/ABAC policies

The sponsor describes the **business purpose** of a request. **RBAC (Role-Based Access Control)** and **ABAC (Attribute-Based Access Control)** translate approved decisions into technical restrictions on target systems.

### 11.1. RBAC is insufficient without scope

A `report_viewer` role may allow reading reports, yet does not specify **which tenant's reports**. If a sponsor only requests "viewer role" and IAM assigns it application-wide, external users risk cross-customer reading.

A grant must specify all of:

- Who: principal and partner/vendor;
- What: action or role;
- Where: tenant, resource, project, and environment;
- When: duration and session conditions;
- Why: contract, ticket, and sponsor;
- Who approved: resource owner and authorized approvers.

### 11.2. Illustrative policy

~~~text
authorize(principal, request, context):
    if not context.authentication_valid: DENY
    if principal.status != "active": DENY

    partner = get_partner(principal.partner_id)
    if partner.status != "active": DENY

    grant = get_effective_grant(principal, request.resource_id)
    if grant is missing: DENY
    if grant.status != "active": DENY
    if now >= grant.expires_at: DENY
    if grant.sponsor_id is missing: DENY
    if not sponsor_is_valid_for_scope(grant.sponsor_id, grant.scope): DENY

    if request.action not in grant.allowed_actions: DENY
    if request.resource.tenant_id != grant.tenant_id: DENY
    if request.resource.project_id not in grant.project_ids: DENY
    if not relationship_is_current(partner.id, grant.contract_ref): DENY
    if not context.meets_risk_policy: DENY

    ALLOW
~~~

This is **pseudocode**, not a policy copied verbatim into every system. Checking the sponsor on every request only makes sense if sponsor data has high reliability, availability, and clear failure handling. Some deployments check sponsor validity at grant creation/change and periodic reconciliation; critical checks like principal status, grant, tenant, and expiry still must be enforced at the API/resource server.

### 11.3. Sponsors cannot raise permission ceilings on their own

Suppose a sponsor requests `guest_editor` for P42. If B's IdP sends a `Global-Admin` claim, A applies only A-approved mappings rather than turning that claim into system privileges. When privileged access is needed, the resource owner and Security/PAM may need to participate in an independent workflow.

### 11.4. Separating multi-tenant permissions

If guest U joins B's P42 and C's P51, bind each grant to its respective sponsor and partner context. P42's sponsor cannot approve P51 rights if they lack authority over tenant C. When one relationship ends, revoke only the relevant portion unless U's identity has been completely disabled.

## 12. Sponsors in PAM/JIT and service accounts

### 12.1. Session-scoped special privileges

Vendor B needs to adjust production config during a ticketed incident. Sponsor A confirms this is genuine work, while the resource owner or authorized party approves scoped privileges. **Privileged Access Management (PAM)** can grant short-lived **Just-in-Time (JIT) elevation** with session tracking, credential control, and automatic revocation.

~~~mermaid
sequenceDiagram
    actor V as Vendor Engineer B
    participant S as Sponsor A
    participant O as Resource Owner / Security A
    participant PAM as PAM / JIT
    participant P as Production System
    V->>S: Request access for ticket INC-2048
    S->>S: Confirm contract and business need
    S->>O: Submit action, system, risk, expiry
    O-->>PAM: Approve temporary privilege
    PAM->>P: Grant session/ticket-scoped access
    V->>P: Perform approved task
    PAM->>P: Session ends, revoke privilege
    PAM-->>S: Outcome and audit evidence
~~~

The sponsor needs to know when the privilege ends and that the application confirmed revocation. **Break-glass** access for severe incidents can be established with separate policies, monitoring, and post-event review. Sponsors must never bypass limits solely due to an emergency.

### 12.2. Do service accounts and workload identities need sponsors?

Service accounts typically serve programs, API syncs, or automated jobs; they do not follow an individual's HR lifecycle. Thus, alongside a **technical owner** (responsible for operating credentials and the app), some systems require a **business sponsor** confirming the external workload's business need and related contract.

| Principal type | Who confirms need? | Who manages technically? | Primary Leaver event |
|---|---|---|---|
| B engineer's guest | Project sponsor A | IAM, app owner, relevant IdP | Resignation, project departure, expiry |
| B system's OAuth client | Business sponsor / API product owner A | Client owner, API/IAM team | Integration retirement, contract end |
| Service account run by vendor B | Service sponsor A | Service owner, IAM/secret manager | Service end, owner change, compromise |
| Workload federation identity | Contract/service owner A | Platform/IAM team | Workload replacement or lost trust |

Sponsors must not ask vendors to use an engineer's guest password to run cron jobs. Use a **dedicated workload identity**, least-privilege scope/audience, explicit owner, credentials stored in a secret manager or proper machine authentication, review deadlines, and revocation capability when the contract ends.

### 12.3. When the workload owner changes

If engineer B operating an integration leaves the company, the workload may still need to stay running. Before keeping credentials, confirm a **new technical owner**, ensure only authorized principals can use keys/secrets, rotate when needed, and review scope. The sponsor must assess the integration's business need independently of whether the former engineer still holds a guest account.

## 13. Sponsor-backed lifecycle automation

Automation helps most when clarifying **who must act, by what deadline, whether applied, and who handles exceptions**. Storing a sponsor in a data field without reminders, events, or escalations will fail to prevent orphan accounts.

### 13.1. Reference workflow states

| State | Meaning | Next action |
|---|---|---|
| `requested` | Sponsor submits need with scope and expiry | Validate conditions, select approver |
| `pending_approval` | Resource owner or Security needs to approve | Approve, reject, request more info |
| `approved` | Access approved but not necessarily provisioned | IAM creates/links principal and grants |
| `provisioning` | Updating target applications | Track errors and confirmation |
| `active` | Grant currently effective | Track expiry, review, Mover/Leaver |
| `review_due` | Due for sponsor to confirm business need | Keep, reduce, revoke, or escalate |
| `suspension_requested` | Risk detected or missing owner | Lock per policy and verify |
| `revoking` | Revoking across systems | Track sessions, tokens, grants |
| `revoked_verified` | Verification completed within requested scope | Store audit, close workflow |
| `remediation_required` | Drift or error cannot yet be confirmed | Assign to app owner/IAM to fix and re-check |

These states only illustrate workflow, not an IAM protocol standard. A system may be simpler yet still must separate **requested**, **approved**, **applied**, and **verified**.

### 13.2. Event-driven lifecycle

Event sources may include:

- **A's HR or directory:** sponsor resigns, loses rights, or switches departments;
- **Contract/vendor management:** contract expires, is suspended, or changes scope;
- **IdP/SCIM from B:** user leaves organization, changes groups, or goes inactive;
- **Project/ticket management:** project closes, support ticket finishes;
- **IAM/PAM:** grant expires, privileged access ends, review overdue;
- **Reconciliation:** detects live target permissions or ownerless principals.

Each event should carry source, stable identifier, timestamp, correlation ID, affected objects, and rules for late or duplicate arrival. For out-of-order events, check current state before provisioning to avoid reactivating revoked permissions.

### 13.3. Request record example

~~~json
{
  "request_id": "REQ-2042",
  "request_type": "third_party_access",
  "principal_id": "G-1084",
  "principal_type": "human",
  "partner_id": "partner-B",
  "sponsor_id": "employee-A-17",
  "business_reason": "review-report-P42",
  "resource_id": "project-P42-reporting",
  "tenant_id": "tenant-B",
  "requested_actions": ["reports.read"],
  "valid_until": "2026-12-31T00:00:00Z",
  "approval": {
    "resource_owner_id": "employee-A-9",
    "decision": "approved"
  },
  "provisioning_state": "applied",
  "review_due_at": "2026-12-01T00:00:00Z"
}
~~~

This is a logical model, not a mandatory schema. The `applied` state must be reconciled against actual permissions. Personal data and contract references must be protected per policy.

### 13.4. Pseudocode when a sponsor loses eligibility

~~~text
onSponsorDeactivated(sponsorId):
    grants = findActiveThirdPartyGrantsBySponsor(sponsorId)
    for grant in grants:
        ownerTeam = findApprovedFallbackOwner(grant.resourceId)
        createReassignmentTask(ownerTeam, grant)
        notifyResourceOwner(grant.resourceId, grant)

        if grant.isHighRisk():
            applyConfiguredSuspensionPolicy(grant)
        else:
            setReviewDeadline(grant, configuredGracePeriod(grant))

    trackUntilReassignedOrRevoked(grants)
~~~

Depending on policy, some rights may suspend immediately while others receive a controlled resolution window. Never assume a sponsor taking temporary leave locks all users; classify events and actual authority properly.

### 13.5. Preventing grant-vs-revocation conflicts

If SCIM from B reports a user inactive right after a sponsor approves a grant, a delayed provisioning job could reactivate the account. Systems must:

1. Check principal/partner/relationship state before applying a grant;
2. Use IDs and version/timestamp to recognize stale decisions;
3. Make provisioning operations idempotent where possible;
4. Never allow old workflows to override `revoked`/`offboarded` states;
5. Alert and reconcile upon duplicate, missing, or out-of-order events.

## 14. Audits and sponsor quality metrics

### 14.1. Audits must prove the decision chain

A good audit record answers: **who requested, who sponsored, who approved, which permissions, which scope, for how long, whether applied, and how revoked?**

| Event | Content to record |
|---|---|
| Sponsor assigned | Sponsor, principal/grant, scope, assigner, timestamp |
| Access requested | Principal, partner, reason, resource, expiry |
| Access approved/denied | Approver, conditions, policy version, decision |
| Provisioning result | Target system, status, and correlation ID |
| Mover | Before–after grants, sponsor, approver, timestamp |
| Sponsor reassigned | Old–new sponsor, review decision, and exceptions |
| Review completed | Reviewer, keep/reduce/revoke, reason, and new expiry |
| Leaver requested | Event source, scope, effective timestamp |
| Revocation verified | Target app confirmation, open errors |
| Emergency exception | Decision-maker, conditions, duration, post-review |

A sponsor clicking "Approve" is only one step. Audits must cover decisions and technical enforcement, prevent tampering, restrict read access, and retain per policy. Never log passwords, private keys, usable access tokens, refresh tokens, or session cookies.

### 14.2. Operational KPIs

| Metric | Meaning |
|---|---|
| Percentage of third-party grants without a valid sponsor | Detects orphan permissions |
| Inactive sponsors still sponsoring active permissions | Delayed accountability handover |
| On-time recertification rate | Measures periodic need verification |
| Expired grants still active | Expiration enforcement gap |
| Leaver processing time until verified | Actual permission revocation latency |
| Special privileges lacking independent approval | Risk of exceeding authority |
| Revoke requests awaiting remediation | Detects unresolved downstream failures |
| Ownerless OAuth clients/workloads | Credentials and integrations lacking accountability |

KPIs must reflect decision quality and verification coverage, avoiding pressuring sponsors into approving fast without information. SLAs and alert thresholds are set by sensitivity and risk.

## 15. Case study: two sponsors under one contract with B

Company A hires Company B to integrate a shipping system for four months. Two B engineers need support portal access, while a workload syncs order statuses. Project P42 is owned by operations team X; project P51 is owned by integration team Y.

### 15.1. Sponsor assignment

| Identity | Initial need | Sponsor | Resource owner | Duration |
|---|---|---|---|---|
| B engineer U | Read P42 staging logs | S-X | Owner X | 30 days |
| B engineer V | View P42 tickets | S-X | Owner X | 30 days |
| B's OAuth client | Write status via P51 API | S-Y | API Owner Y | Per contract, with review |

U/V's guests and the workload need separate identities; the workload must not run on human accounts or share credentials across partners.

### 15.2. Timeline

| Time | Event | Sponsor responsibility | IAM action |
|---|---|---|---|
| Day 1 | Contract kickoff | S-X and S-Y confirm scope, duration | Verify B, open requests |
| Day 2 | U/V need login | S-X confirms individuals, project | OIDC/guest linking, MFA, P42 permissions |
| Day 3 | P51 client starts using API | S-Y approves purpose and scope | Dedicated client, owner, protected credentials |
| Day 14 | U needs production support | S-X provides ticket and business need | Resource owner approves time-bound PAM/JIT |
| Day 25 | V moves to P51 | S-X ends P42; S-Y requests P51 access | Revoke P42, approve P51, reconcile |
| Day 40 | S-X switches roles | Owner team designates S-Z | Reassignment and grant review |
| Day 50 | U resigns from B | S-Z confirms all permissions to remove | Disable U, revoke grants/sessions, verify |
| Day 90 | P42 completes | S-Z closes remaining needs | Revoke P42; P51 stays valid |
| Day 120 | Contract ends | S-Y confirms workload is also no longer needed | Offboard users/client, keys, and target permissions |

### 15.3. Mover mistake: old permissions not removed

On Day 25, if IAM only adds the P51 role for V, P42 permissions persist. S-X is responsible for marking the P42 need ended; S-Y requests P51; resource owner Y approves; IAM updates both sides. Backend tests must show V gets **DENY on P42** and is permitted only approved actions on P51.

### 15.4. Orphan sponsor mistake

On Day 40, merely swapping S-X's name for S-Z without sending the grant list leaves the new sponsor unable to review. S-Z needs to see U/V, roles, expiries, target apps, contracts, and temporary rights. S-Z retains only permissions with valid justification; expired JIT production permissions must be verified gone.

### 15.5. Human Leaver and contract Leaver differ

On Day 50, U leaves B yet the P51 OAuth client remains needed for the contract. IAM only revokes U's permissions per scope. On Day 120, when the entire contract ends, IAM must also revoke the client, keys/secrets, grants, and remaining related users. **Locking guests does not prove workloads were offboarded.**

## 16. Common mistakes regarding sponsors

| Mistake | Consequence | Fix |
|---|---|---|
| No sponsor for guests | Unaccountable permissions | Mandate scoped sponsor/owner |
| Sponsor is an unowned group email | Nobody attests in reviews | Explicit team owner and delegated individual |
| Sponsor requests, approves, grants admin | Bypasses separation of duties | Independent resource owner/Security approval |
| Storing sponsor only at user level | Unclear who owns multi-project grants | Ownership per relationship/grant |
| Sponsor resigns while grants stay active | Orphan accounts | Reassignment and recertification |
| Silence treated as consent to renew | Old permissions live forever | Escalation and expiry |
| Reviews based solely on last login | Missing business basis and actual rights | Review contract, scope, application grants |
| Trusting all groups sent by IdP B | Partner self-elevates | A-controlled role mapping |
| Mover only adds new permissions | Accumulates unused rights | Compare before–after rights, revoke old |
| Only locking IdP or closing Leaver ticket | Sessions/ACLs remain alive | Technical revocation, reconciliation |
| Workloads not bound to contract/owner | APIs run after collaboration ends | Technical owner and business sponsor |
| `applied` status treated as `verified` | False revocation success despite app failure | Track target application outcomes |

## 17. Sponsor lifecycle implementation checklist

### Joiner

- [ ] Internal sponsor assigned and eligible per contract/project.
- [ ] Principal, partner, reason, tenant, resource, action, and expiry captured.
- [ ] Resource owner/approver holds authority to decide entitlements.
- [ ] IdP/SSO verified; guest or workload linked to stable identifier.
- [ ] SSO, SCIM/JIT, and authorization controlled as distinct layers.
- [ ] IAM records provisioning outcome and notifies sponsor of status.

### Mover and review

- [ ] Sponsor is notified on changes to people, contracts, roles, or projects.
- [ ] Old permissions revoked before/simultaneously with granting new ones.
- [ ] New sponsor assigned when former sponsor loses eligibility; handover review performed.
- [ ] Access review displays actual permissions, sponsor, contract, and resource owner.
- [ ] Escalation and expiry exist when sponsor fails to respond.
- [ ] PAM/JIT and service accounts have dedicated owners, expiries, and policies.

### Leaver

- [ ] Leaver signals have trusted sources and explicit scope.
- [ ] IAM blocks new grants, removes groups/grants, and handles local principals.
- [ ] Sessions/tokens, PAM rights, and target application shares are handled.
- [ ] Related workloads/clients/credentials are reviewed and revoked promptly.
- [ ] Reconciliation proves actual access was removed or has clear exceptions.
- [ ] Audit trails are secured and comply with retention policies.

## 18. Self-check

**Question 1.** Sponsor A vouches for engineer B to join P42. Does this allow B to automatically receive admin rights across all of A's apps?

**Answer:** No. The sponsor confirms business need, while resource permissions require approval from the resource owner and applicable policies; APIs constrain roles, tenants, projects, and durations.

**Question 2.** IdP B still lets U sign in even though contract A–B expired. Should U be allowed to access A?

**Answer:** Do not rely solely on SSO. Decisions must verify relationship, principal, grants, and durations at A; Leaver must handle sessions and downstream permissions.

**Question 3.** A sponsor resigns; can we simply swap `sponsor_id` to the new manager and keep all grants?

**Answer:** Never automatically. The new sponsor must accept accountability, re-evaluate business needs/permissions, and address invalid grants.

**Question 4.** U moves from P42 to P51. Why must the sponsor request removing P42?

**Answer:** To prevent privilege accumulation and residual access. Mover must revoke unneeded old permissions, then grant new ones per approval on the right resources.

**Question 5.** SCIM already set a user to inactive. Can we assert all permissions are revoked immediately?

**Answer:** No. Sessions, access tokens, and ACLs at target systems may linger. Revocation and reconciliation aligned with actual system capabilities are required.

**Question 6.** Why might one guest need two sponsors?

**Answer:** Two projects have different owners, purposes, durations, and scopes. Binding sponsors per grant enables revoking one project without stripping valid permissions on the other.

**Question 7.** Does a vendor-B-operated OAuth client need a sponsor?

**Answer:** Yes—someone accountable for business/contract need per policy plus a technical owner for credentials. Workloads have their own lifecycle and must be revoked when the integration ends.

**Question 8.** A sponsor only sees user names and last logins. Is that enough data for a review?

**Answer:** No. Partner, contract, project, entitlement, resource owner, expiry, approval history, and actual permission status are needed.

## Conclusion

**Sponsors** bind third-party access to **business needs, accountable people, and explicit timeframes**. Across **Joiner–Mover–Leaver**, sponsors initiate needs and coordinate provisioning; update changes to strip excess rights; trigger Leaver and track revocation outcomes. Sponsors must work alongside **IdP, SSO, SCIM, RBAC/ABAC, PAM, service accounts, auditing, and access reviews**, while respecting the approval authority and technical checks of IAM and resource owners. With proper sponsor handovers, recertification, and reconciliation of actual permissions, organizations reduce orphan accounts and **residual access** after users, projects, or contracts conclude.

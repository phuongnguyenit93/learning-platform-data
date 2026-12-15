# Digital Identity – The Digital Identity Model in the IAM Lifecycle

## Learning Objectives

After this lesson, learners can:

- Explain what **digital identity** is and why it is not synonymous with an account, username, authentication method, or access permission.
- Identify the components of a digital identity model: **subject, identifier, attributes, relationships, lifecycle status, linked accounts, and audit evidence**.
- Distinguish human identities (employees, contractors, partners) from non-human identities such as applications, services, and workloads.
- Describe how digital identities flow through **Joiner–Mover–Leaver (JML)** events, synchronize via **IdP, SSO, SCIM**, and serve as inputs to **RBAC/ABAC**.
- Design rules for account linking, attribute governance, identity proofing, permission revocation, and data controls to reduce orphan accounts and residual access.

## 1. What Is Digital Identity?

**Digital identity** is the collection of information and relationships a system uses to **identify, distinguish, and describe a subject within a digital context**. A subject can be a human, application, service, device, or workload. A digital identity typically carries **identifiers**, **attributes**, **links to authoritative sources**, **status**, and relationships with accounts, authentication methods, or target systems.

For instance, an employee has an HR record in the HRIS, an identity in the Identity Provider (IdP), an email account, a source-code platform account, and permissions across various apps. These records may all reference **one subject** yet are not the same technical object.

Digital identity **does not necessarily mean a legal "digital citizen ID."** In enterprise IAM, it can be an identity record recognized by the organization for access governance. How much a system trusts that identity depends on **issuing source, verification method, timing, usage scope, and trust policy**.

One person may also hold multiple independent digital identities by context: an employee identity, a customer identity at an external service, and an identity at a partner organization. Never assume a single global identifier works everywhere.

### 1.1. Distinguishing Easily Confused Concepts

| Concept | Nature | Example | Note |
| --- | --- | --- | --- |
| **Subject** | Real person or entity being represented | Employee Lan, reporting service | Can exist outside digital systems |
| **Digital identity** | Model identifying a subject within a context | Lan's internal identity record | Can bind multiple accounts and attributes |
| **Identifier** | Value distinguishing/referencing an identity in a defined scope | identityId = id-48372 | Must specify uniqueness and scope |
| **Attribute** | Data describing the subject or current relationship | Department = Finance; workerType = Contractor | Has source, effective time, and trust level |
| **Account** | Record permitting resource usage in an app/system | Git, CRM, VPN accounts | One identity can own multiple accounts |
| **Principal** | Entity recognized by a system for authentication/policy enforcement | User principal, service principal | May be a security object in a specific system |
| **Authenticator / credential** | Means or proof supporting authentication | Passkey, certificate, password, private key | Never store secrets in attribute profiles |
| **Session/token** | Established or issued access state/proof | Web session, access token | Has its own lifecycle; can outlive identity changes |
| **Role/entitlement** | Specific role or permission granted | Read invoices, Repo maintainer | Output of authorization, not the identity itself |

**Core rule:** "Who is the subject?" differs from "How does the subject prove who they are?", "Which accounts do they have?", and "What are they allowed to do?" Separating these four questions prevents mis-provisioning and incomplete revocation.

## 2. Structure of a Digital Identity Model

A practical IAM model must hold enough data to answer: who owns the identity, who verified it, what state it is in, which accounts are linked, and what changes must occur when source data changes.

### 2.1. Six Essential Information Groups

| Group | Typical Fields | Meaning |
| --- | --- | --- |
| **Internal identifier** | identityId, identityType | Stable reference key; distinguishes human and workload |
| **Descriptive attributes** | displayName, department, organization, workerType | Supports routing, targeting, access governance |
| **Source and proof** | authoritativeSource, sourceRecordId, verifiedAt | Records creation origin and verification level |
| **Lifecycle state** | lifecycleStatus, effectiveFrom, effectiveUntil | Governs when to activate, update, lock, or close |
| **Relationships and ownership** | managerId, sponsorId, serviceOwnerId, accountLinks | Enables approvals, handovers, account linking |
| **Change traceability** | version, lastSyncedAt, correlationId | Supports sync, stale-event protection, and auditing |

The condensed identity record example below is an **illustrative model**, not a SCIM, OIDC, or mandatory template:

~~~yaml
identityId: "id-48372"
identityType: "HUMAN"
source:
  system: "HRIS"
  sourceRecordId: "worker-8721"
  lastVerifiedAt: "2026-11-20T10:00:00+07:00"
attributes:
  displayName: "Nguyen A"
  department: "Finance"
  workerType: "EMPLOYEE"
  managerIdentityId: "id-12008"
lifecycle:
  status: "ACTIVE"
  effectiveFrom: "2026-11-18T08:00:00+07:00"
  effectiveUntil: null
  version: 12
accountLinks:
  - system: "Enterprise-IdP"
    accountId: "00u-example-42"
  - system: "Expense-App"
    accountId: "exp-user-1941"
audit:
  lastCorrelationId: "jml-event-9f18"
~~~

Design notes:

- **identityId** should be a persistent enterprise-wide key; avoid email, full name, or department as keys because they can change.
- **sourceRecordId** links to the authoritative source; rules for record merge/split must be defined.
- **accountLinks** track identity–account relationships per system. Store only necessary references, never passwords, secret keys, or tokens.
- **lifecycle.status** reflects the identity state in the model, without proving every target account has already been disabled.
- Store sensitive attributes only when justified for valid purposes, with proper read permissions and retention limits.

### 2.2. Stable Identifiers, Display Identifiers, and Linked Identifiers

Three identifier types usually have distinct lifecycles:

1. **Internal identity key:** stable across governance systems; JML events and audits correlate against it.
2. **Human-readable identifiers:** email, username, display name; can change with name, department, or domain changes.
3. **Application-specific identifiers:** userId, accountId, subject identifier in IdPs/apps; need not match across apps.

For example, a user's email changes from **a@company.example** to **a@new-company.example**. If email is the primary key for authorization, a display update could be misinterpreted as "old user left, new user joined," spawning duplicate accounts or stranding old ones. Immutable keys and linking tables separate **attribute changes** from **subject changes**.

**Immutability requires non-reuse policies:** keys must never be reassigned to another subject. On rehire, enforce policies deciding whether to link or create a new identity using evidence and business rules—never merge two records just because names match.

### 2.3. Relationships Are Part of the Identity Model

An identity may carry multiple relationships to organizations and resources:

- **belongsTo / employedBy:** which unit or worker type.
- **reportsTo / sponsoredBy:** who manages or sponsors access.
- **owns:** who is accountable for a service/workload account.
- **linkedTo:** which application accounts represent the identity.
- **memberOf / hasRole:** which groups or roles are held.
- **delegatedBy:** temporary rights delegated by whom and expiring when.

Relationships have **effective periods**. A former project manager may have approved permissions once, but when the project closes, that relationship loses its basis. Thus, an identity model storing only name and email lacks essential lifecycle data.

## 3. Human vs. Non-Human Identities

Digital identity is not only for employees. Governance models must separate subject classes because creation origins, verification, and termination conditions differ.

| Type | Common Authoritative Source | Lifecycle Pattern | Key Risks to Watch |
| --- | --- | --- | --- |
| **Employee** | HRIS and HR processes | Hire, role change, termination | Old permissions unrevoked on Mover/Leaver |
| **Contractor/partner** | Contracts, sponsors, vendor systems | Start/end dates, renewals, sponsor changes | Accounts left open past expiry |
| **External guest** | Invitations and sponsor confirmation | Invite, activate, expire, revoke | Missing owner or unclear expiration |
| **Service/workload identity** | Infrastructure, CI/CD, service management | Create workload, deploy, rotate, retire | Long-lived tokens/secrets, broad rights |
| **Device** | Asset registration, MDM systems | Enroll, transfer custodian, lost, retire | Unmanaged devices retaining trust |

In the model, **human identity** uses HR sources; **non-human identity (NHI)** requires other sources such as service registries or infrastructure inventories. Avoid tying service accounts to the creator's employee ID as though that person were the permanent owner.

One employee may hold both a standard user account and a separate admin account for privileged duties. Both should be **linked to the same subject**, while maintaining separate authentication and authorization policies. When the employee leaves, both fall within revocation scope.

## 4. How Digital Identity Operates in IAM Architecture

### 4.1. From Data Sources to Application Permissions

~~~mermaid
flowchart LR
  A["HRIS / contracts / service registry"] -->|"Event and attribute source"| B["Identity registry / IGA"]
  B -->|"Lifecycle, manager, roles"| C["IdP / Directory"]
  C -->|"SSO: SAML or OIDC"| D["Application / relying party"]
  B -->|"Provision / deprovision: SCIM or API"| D
  B -->|"Policies, groups, rights"| E["Apps / cloud / infrastructure"]
  D -->|"Actual accounts and rights"| F["Reconciliation"]
  E -->|"Actual state"| F
  F --> B
  B --> G["Audit / SIEM"]
  C --> G
  D --> G
  E --> G
~~~

Each component solves a specific part:

- **Authoritative source:** confirms events and attributes within its responsibility. For instance, HRIS governs employment status; service management governs workload owners.
- **Identity registry / Identity Governance and Administration (IGA):** consolidates references, stores the identity model, orchestrates Joiner–Mover–Leaver workflows, grants/revokes permissions, and runs reviews.
- **Identity Provider (IdP):** manages login credentials, authentication methods, and issues auth signals/claims to apps.
- **SSO:** enables signing into multiple apps via IdP trust relationships, commonly using OIDC or SAML.
- **SCIM/API provisioning:** creates, updates, disables accounts, and may update groups in target systems per app capability.
- **Apps/cloud:** where final access decisions are evaluated or enforced.
- **Reconciliation:** checks actual state against desired state; surfaces drift and sync failures.

**No single component guarantees the entire identity lifecycle.** SSO does not automatically grant right permissions, and disabling at the IdP does not inherently cancel every active session or token in target apps.

### 4.2. Authentication and Authorization Depend on Identity Differently

**Authentication** verifies login proof; **authorization** decides which actions are permitted. Both can use identity attributes under separate criteria.

For example, an app receives a valid ID token from the IdP for employee A. The token may prove identity authentication under trust rules, yet the app must still check whether A can **view invoices of Department X**. That answer comes from roles, ABAC policies, resource conditions, or in-app rights.

When processing tokens, apps must check protocol-appropriate elements like **signatures or supported verification, issuer, audience, expiration**, and session conditions. Claims like email or group names reflect state at token issuance time; HRIS updates do not necessarily invalidate old tokens immediately.

### 4.3. Identity Linking via Federation

In **federated identity**, the IdP issues assertions or tokens so other apps trust the authentication result. Applications need a reliable way to map the IdP subject to a local account.

Mapping pitfalls to avoid:

- **OIDC:** the subject identifier (**sub**) is scoped to its issuer; never assume sub is an email or globally unique across issuers. Some setups use pairwise subjects, which differ across app groups.
- **SAML:** NameID or a designated linking attribute; stability depends on IdP and SP configuration.
- **Just-in-Time provisioning:** some apps auto-create accounts on first login; enforce policies ensuring creation is authorized and controlled.
- **Account linking:** link only with sufficient proof, preventing old account rights from transferring to another person due to recycled emails/usernames.

This explains why **digital identity** requires a multi-system linking model rather than treating an email field as a universal key.

## 5. Ensuring Identity Accuracy: Verification and Data Quality

### 5.1. Identity Proofing and Enrollment

**Identity proofing** establishes sufficient confidence that a subject is the claimed person/entity, aligned with required assurance. In enterprises, this can rely on hiring records, contracts, document checks, in-person onboarding, or suitable verification sources. **Enrollment** registers the identity and binds authenticators, accounts, or linking metadata.

An example Joiner flow:

1. Authoritative source confirms hire and effective start date.
2. Verification checks required details and prevents subject confusion/duplicate records.
3. Identity registry creates **identityId** and lifecycle record.
4. System provisions IdP account, registers strong authentication, and determines baseline rights per need.
5. SCIM/API provisions target app accounts; outcomes are read back and reconciled.
6. Audit records source, approvals, target accounts, timestamps, and execution results.

Identity assurance rigor should be **commensurate with resource risk**. Onboarding a user for general docs differs from granting payment system administration.

### 5.2. Attribute Governance: Who Has Authority to Say What?

An attribute is only trustworthy when you know its **source, scope, effective window, and update mechanism**. Never assume every field supplied by one system is accurate or allowed to overwrite others.

| Attribute | Illustrative Authoritative Source | Control Question |
| --- | --- | --- |
| workerStatus, startDate, endDate | HRIS / contract management | When does the event take effect? |
| department, manager | HRIS / org structure system | How long until it syncs to the IdP? |
| serviceOwner, workloadPurpose | Service registry / infra platform | Is the owner still active and accountable? |
| MFA enrollment | IdP / auth system | Are credentials still allowed? |
| App entitlement | Target app / IGA | Policy-driven grant or manual exception? |

When `department` updates in HRIS before syncing to the IdP, an **ABAC policy using department** may evaluate stale data. If apps pull attributes from tokens issued prior to Mover, lag persists until token refresh or session re-evaluation.

Thus, identity models need **attribute freshness** policies, fallback rules for missing/incorrect data, and tighter controls for high-risk decisions.

### 5.3. Duplicate Identities and Mis-Linking

Challenging scenarios include:

- One person having two records from rehire or two data sources.
- Two people sharing the same name and close birthdates.
- Old emails reassigned to new hires while apps link accounts by email.
- An employee simultaneously working as a contractor in an affiliated unit.
- Identities wrongly merged/split after organizational restructuring.

Solutions need evidence-based **match/merge/split** rules, human custodians for ambiguous cases, history retention, and blocks against auto-linking under low confidence. Mis-linking is dangerous because systems can **hand Person A's rights and data to Person B** while every subsequent authentication check looks "valid."

## 6. Digital Identity Lifecycle Under Joiner–Mover–Leaver

The JML model connects HR data to identity lifecycles and actual access. Not every identity follows a neat three-step linear path: transfers, leaves of absence, rehires, and contract extensions happen frequently.

### 6.1. States and State Transitions

~~~mermaid
stateDiagram-v2
  [*] --> PENDING: Valid source record exists
  PENDING --> ACTIVE: Verified and activated
  ACTIVE --> ACTIVE: Mover / update attributes and rights
  ACTIVE --> SUSPENDED: Suspended per policy
  SUSPENDED --> ACTIVE: Verified and reactivated
  ACTIVE --> DEACTIVATING: Leaver / expired
  SUSPENDED --> DEACTIVATING: Leaver / expired
  DEACTIVATING --> INACTIVE: Revocation confirmed
  INACTIVE --> [*]: Archived / purged per policy
~~~

This diagram shows **illustrative business states**, not a mandatory standard. **DEACTIVATING** is useful when disable commands have been dispatched but some apps have not confirmed revocation yet. **INACTIVE** should only be declared based on organization-defined completion criteria.

**Important:** identity state in the registry, account state in the IdP, and actual access state at each application are **three separate state layers**. A person may have `lifecycleStatus = INACTIVE` in source data while still retaining an enabled SaaS account due to deprovisioning failure.

### 6.2. Joiner: Creating Identities from Right Sources at the Right Time

On a Joiner event, systems must decide:

- Is the subject verified? Do they fall into an eligible category?
- Does an identity already exist; if so, which rehire/deduplication rules apply?
- What is the effective start date, and how early should accounts be staged?
- Which roles and attributes are baseline defaults vs. requiring separate approvals?
- Which apps are provisioned, who owns them, and who gets alerted on errors?

Creating accounts too early or from unverified sources increases risks of ghost identities or unjustified access.

### 6.3. Mover: Updating Identity, Recomputing Rights

Mover covers any change impacting context and access: department, title, organization, manager, project, region, employment status, or sensitivity clearance. Mover may require:

1. Updating source attributes and record version.
2. Recomputing appropriate permissions from **current state**.
3. **Revoking old rights** lacking ongoing justification; checking Separation of Duties (SoD).
4. Granting new rights after risk-appropriate approvals.
5. Reconciling target apps and evaluating whether active sessions/tokens still carry stale conditions.
6. Recording audit trails and execution outcomes.

Example: Lan transfers from Support to Finance. Adding Finance roles without removing customer-system access causes privilege creep. In the identity model, a **department** change is not merely a profile update; it can trigger broad authorization changes across linked resources.

### 6.4. Leaver: Closing Identity and Revoking Access Paths

When a subject leaves the organization, workflows must locate **all linked accounts** and address standalone credentials/sessions:

- Disable new logins at the IdP and other access mechanisms per policy.
- Send deprovisioning commands to apps via SCIM/APIs; track non-integrated systems.
- Revoke group memberships, roles, ACLs, privileged accounts, remote access, and local grants.
- Handle sessions, refresh tokens, API tokens, SSH keys, and certificates per platform capability.
- Reconcile final state at every app; manage retries and open exceptions.
- Archive audit and required records per policy, separating **record retention** from **login permission**.

**Never rely on a single "disabled" flag to claim enterprise-wide Leaver completion.** Permanently deleting identity info is not necessarily the first step either; minimal records may need retention for reconciliation, investigations, or compliance.

### 6.5. Temporal Attributes: Event, Effective, Observed

Multi-app systems must distinguish:

| Timestamp | Purpose |
| --- | --- |
| **eventCreatedAt** | When the source generated the event |
| **effectiveAt** | When the business state/relationship takes effect |
| **receivedAt** | When the orchestrator received the event |
| **appliedAt** | When the target system executed the change |
| **verifiedAt** | When actual state was verified |

For example, a departing user has **effectiveAt = 18:00**, but a SaaS connector fails and reaches **verifiedAt = 18:12**. Recording only dispatch time hides the 12-minute residual access window at the SaaS app.

To handle delayed or duplicate events, enforce **versioning/ordering**, idempotency, bounded retries, overdue alerts, and periodic reconciliation. Never let a late-arriving Mover event restore a role that was already revoked.

## 7. Digital Identity as Input to RBAC and ABAC

### 7.1. Roles and Permissions Are Not Immutable Identity Attributes

**RBAC (Role-Based Access Control)** grants access via roles. The identity model provides context for assigning roles, such as `workerType = EMPLOYEE`, `jobFunction = ACCOUNTANT`. Still, **assigned roles** and **actual rights** must be governed as authorization entities with their own approvals and history.

**ABAC (Attribute-Based Access Control)** evaluates attributes of subjects, resources, actions, and context. Example:

~~~text
ALLOW view_invoice IF
    subject.lifecycleStatus == ACTIVE
    AND subject.department == resource.ownerDepartment
    AND subject.assuranceLevel >= requiredAssurance
    AND resource.classification <= subject.clearance
ELSE DENY
~~~

This is **policy pseudocode**, not a standard ABAC language. In practice, decisions depend on authoritative attribute sources, freshness bounds, and rules for missing data.

### 7.2. Comparing Two Ways to Leverage the Identity Model

| Criterion | RBAC | ABAC |
| --- | --- | --- |
| Primary input | Roles assigned to the identity | Attributes of identity, resource, action, context |
| Strengths | Structuring access by common job roles | Scoping by project, department, region, time |
| Data risks | Old roles not removed on Mover | Wrong, stale, or untrusted attributes |
| Critical controls | Role mining/reviews, least privilege, SoD | Attribute source governance, policy testing, default deny |

Hybrid models work well: an "Invoice Reader" role expresses baseline capability, while ABAC enforces that the invoice belongs to **the unit the user is currently permitted to access**.

**Principle:** evaluate access using **actual** identity and entitlement states. Never assume an IdP attribute change immediately updates authorization conditions in apps or existing tokens.

## 8. Digital Identity for Service Accounts and Workloads

For apps, bots, and services, asking "who created the account?" is insufficient for lifecycle governance. Non-human identities should specify **which workload**, **what purpose**, **where it runs**, **who owns it**, and **what permissions it needs**.

Abbreviated example model:

~~~yaml
identityId: "svc-analyst-etl-01"
identityType: "WORKLOAD"
displayName: "Analytics ETL Production"
ownerTeam: "Data Platform"
serviceOwnerIdentityId: "id-61203"
environment: "PRODUCTION"
purpose: "Read source data and write to analytics warehouse"
runtime: "cluster-analytics-prod"
lifecycleStatus: "ACTIVE"
credentialMethod: "WORKLOAD_IDENTITY_FEDERATION"
approvedPermissions:
  - "source-data:read"
  - "warehouse-staging:write"
lastReviewedAt: "2026-11-12T09:00:00+07:00"
~~~

Key management points:

- **Accountable owner:** if the custodian leaves, transfer ownership and review rights/credentials; production workloads need transition plans to avoid disruption.
- **No arbitrary sharing:** each workload needs its own identity and narrow permission scope for traceability.
- **Short-lived credentials:** prefer managed identities, workload federation, or automated attestation where supported, reducing static secrets.
- **Secrets management:** if long-lived keys/tokens are unavoidable, store in a secrets manager with rotation/revocation, never in repositories or logs.
- **Clean end-of-life:** when services retire, revoke rights and credentials, check dependencies, then retire the account per policy.
- **Behavior tracking:** logs must distinguish workload, owner, and actions rather than letting all services share one principal.

## 9. Integrity, Security, and Privacy of Digital Identity

### 9.1. Risks Originating from the Identity Model Itself

| Risk | Consequence | Control |
| --- | --- | --- |
| Fake records or weak verification | Access granted to invalid subjects | Trusted source verification, approvals, evidence history |
| Duplicate or mis-linked identities | One person gets another's accounts/rights | Stable IDs, match/merge rules, exception handling |
| Stale or wrong attributes | Wrong rights granted/retained after Mover | Source governance, versioned events, freshness checks, reconciliation |
| Off-catalog accounts | Incomplete Leaver revocation | Account discovery, subject linking, source reconciliation |
| Direct access to identity data | PII exposure, spoofing risk | Granular access controls, encryption, data/log minimization |
| Unowned privileged accounts | Hard to assign blame, missed/wrong revocation | Principal–owner binding, PAM, periodic reviews |
| Service identities with long-lived creds | Abused if leaked or unrotated | Short-lived credentials, secrets management, dedicated lifecycle |

### 9.2. Data Minimization and Purpose Separation

Digital identities may hold personal data. Design must define **which attributes are truly needed** for auth/authz, who may read them, which apps receive them, and retention timelines. An app needing only role and ID does not need date of birth, national ID numbers, or detailed HR files.

Useful practices:

1. Use scoped identifiers where possible; avoid spreading sensitive identifiers ecosystem-wide.
2. Release only required claims in SSO tokens; protect tokens and trust configs.
3. Maintain an attribute-source map, data classification, and registry access controls.
4. Minimize sensitive data and secrets in logs while keeping transaction traceability fields.
5. Enforce organizational retention schedules; ensure offboarding revokes access even when partial records are retained for audit.

### 9.3. Logging and Accountability

To prove identity lifecycles are enforced, maintain an audit trail containing:

- **identityId**, acting principal, target system, and affected object.
- JML event type, origin source, effective timestamp, and event version.
- Changed values/relationships or protected references to change records.
- Approvals, policies, grant justifications, or exception reasons.
- Account create/update/lock actions, app outcomes, and verification timestamps.
- Correlation IDs linking requests with sync and reconciliation steps.

Logs must be tamper-protected and restricted on a need-to-know basis. Logging only "revoke command sent" does not prove app access actually ended.

## 10. Practical Scenario: One Identity, Multiple Technical Records

Suppose employee **An** works in Support with internal identity **id-48372**, an IdP account, a CRM account, a code repository account, and a VPN account.

### Joiner Stage

HRIS emits a hire event with a verified worker ID. The registry creates an identity with a persistent `identityId`; the IdP creates an account and enforces MFA. SCIM/APIs provision CRM and repository accounts under Support roles. The `accountLinks` table records per-app identifiers.

**Control check:** accounts link to the right subject, permissions are approved, and actual target states match requirements.

### Mover Stage

An transfers to Finance. HRIS updates department; the registry increments version and recomputes roles. Systems revoke Support CRM and obsolete VPN access while granting Finance rights per approval. If an old group fails to remove due to an API error, reconciliation flags the drift between **desired access** and **observed access**.

**Control check:** Mover updates not only profile info, but effective rights, policy attributes, and potentially lingering sessions.

### Leaver Stage

Departure takes effect. The IdP disables new logins; orchestration dispatches SCIM/API deactivation and revokes entitlements. CRM succeeds, while the code repository temporarily fails. The registry state may record **DEACTIVATING** until the repository completes and verifies revocation. Responsible teams track exceptions, sessions, tokens, VPN, and related admin accounts.

**Control check:** conclude Leaver completion from **per-system execution evidence**, not merely a directory status flag.

### Illustrative Data Flow

~~~text
HRIS.worker-8721
      |
      v
IdentityRegistry.id-48372
      |
      +--> IdP.account-42
      +--> CRM.user-703
      +--> Git.user-112
      +--> VPN.principal-9

Mover:
  identity.department: SUPPORT -> FINANCE
  desiredEntitlements: {finance-reader}
  observedEntitlements: {finance-reader, crm-support}
  reconciliation: EXTRA_ACCESS(crm-support)
  action: revoke crm-support, verify result
~~~

This example illustrates the benefit of separating **identity objects**, **linked accounts**, and **entitlements**. One attribute change translates into multiple actions while pinpointing exactly which system remains incomplete.

## 11. Designing and Validating a Pragmatic Identity Model

When building an identity lifecycle management system, answer these questions:

| Design Question | Expectation |
| --- | --- |
| Are internal IDs stable and never reused? | Independent of email, name, or dept; governed by rehire/merge rules |
| Does every subject class have a clear authoritative source? | HRIS, contracts, service registry, devices, etc. have defined authority |
| Do attributes have sources and effective windows? | Sync mechanisms, versioning, and freshness checks |
| Can you locate all accounts representing an identity? | Account linking, inventory, orphan and exception handling |
| Is identity status separate from target account status? | Track desired state and observed state independently |
| Does JML trigger timely grants, updates, and revocations? | Workflows, approvals, retries, alerts, and verification |
| Are SSO and SCIM scopes understood accurately? | SSO handles auth; SCIM handles provisioning per app capability |
| Do RBAC/ABAC rely on valid attributes/roles? | Policies, least privilege, SoD, stale-attribute handling |
| Do non-human identities have owners and end conditions? | Workload governance and credential lifecycles |
| Can residual access be measured? | Drift reports, orphan accounts, actual revocation times |
| Are access decisions traceable? | Audit trail connecting source, approval, execution, and verification |
| Is identity data protected by purpose? | Data minimization, least privilege, retention policies |

Trackable operational metrics include: **linked-account identity coverage**, **orphan account count**, **stale attribute count**, **end-to-end JML completion rate across target systems**, **verified revocation latency**, **post-Mover residual entitlement count**, and **owned service identity percentage**. Define scope and formulas for each metric so "command sent" is never conflated with "revocation verified."

## 12. Self-Assessment Questions

1. An employee changes email addresses. Why should the system not treat this as a new identity? Which keys and linking tables handle this?
2. Why might the same person's IdP, CRM, and Git accounts carry different identifiers?
3. An identity switched to INACTIVE, yet an app keeps a valid session. Which state layers are out of sync?
4. Finance roles were granted properly upon department transfer. Why must all actual entitlements still be compared?
5. An app uses email from OIDC tokens to link legacy accounts. What risk occurs if emails are recycled?
6. A service owner leaves while the workload must run continuously. Which relationships and controls in the NHI model must change?
7. When HRIS updates department yet ABAC still permits old-department data access, in what order should you inspect attribute sources, tokens, and policies?
8. How can you prove a Leaver event completed across all apps rather than only inside the identity registry?

## 13. Key Takeaways

**Digital identity** models a subject in a digital context, comprising stable identifiers, governed attributes, trusted sources, relationships, lifecycle status, and account links. **Accounts, credentials, sessions, and access permissions are objects with related lifecycles that are not identical to the identity itself.**

In **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, sound digital identity governance lays the foundation for Joiner verification and provisioning, Mover permission recalculation, and Leaver revocation and reconciliation. Properly combining **IdP, SSO, SCIM, RBAC/ABAC**, service identity management, and auditing curbs residual access and lets the organization explain **which person or entity holds which permissions, why, and until when**.

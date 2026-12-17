# Enumerating Assets and Trust Boundaries

An architectural decision can only be evaluated for security when the design team clearly knows **what is being protected**, **where assets reside**, **who can act on them**, **which components data traverses**, and **where assurance levels regarding identity, data, or permissions change**. Without thoroughly enumerating assets and trust boundaries, measures such as authentication, authorization, encryption, or monitoring can be applied in the wrong places: external APIs are tightly locked down while an internal queue accepts forged commands; the database is encrypted while exported files in object storage are public; Tenant A users cannot access Tenant B data directly yet can download copies through a shared cache.

In the **Design review** chapter of the **Security Design – Secure Design Principles** module, **enumerating assets and trust boundaries** serves as the input for threat modeling, control selection, security invariant definition, and pre-implementation test criteria. This lesson applies the principles of **least privilege**, **secure defaults**, **defense in depth**, **failing securely**, **minimizing the attack surface**, and evidence-based architectural decision evaluation.

> An asset inventory answers "What needs protection?"; a trust boundary map answers "When must a request, piece of data, or identity be re-verified?". Both inventories must be linked together through concrete data flows and access permissions, rather than existing as two disconnected tables.

This article uses a running example of a **multi-tenant online learning platform**. Learners log in and view courses and progress; organization administrators export reports; the system comprises APIs, an identity provider, queues, background workers, databases, object storage, analytics, and an email provider. All names and configurations in the example are fictional for design-learning purposes, not details of a real production system.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain assets, security objectives, data classification, ownership, trust boundaries, and data flows.
2. Enumerate tangible, logical, data, identity, secret, configuration, supply-chain, and recoverability assets.
3. Distinguish assets, components, data stores, entry points, actors, trust assumptions, and security controls.
4. Build an asset inventory containing ID, owner, purpose, classification, location, data flows, access permissions, lifecycle, and invariants to protect.
5. Draw context and data-flow diagrams marking processes, data stores, external entities, and trust boundaries.
6. Identify boundaries between client/server, user/workload, services, tenants, cloud accounts, control plane/data plane, queue/worker, and third parties.
7. Demonstrate why sharing a company, network, or cluster does not automatically grant trust.
8. Link each cross-boundary flow to identity, authentication, authorization, scope, integrity, confidentiality, audit, and failure behavior.
9. Derive testable threat scenarios from the asset–flow–boundary table and prioritize high-impact issues.
10. Produce design review outputs usable for implementation, testing, operations, and updates when the architecture evolves.

## 2. What Is an Asset in Security Design?

An **asset** is anything of value that must be protected against disclosure, modification, abuse, disruption, or loss of recoverability. Value can reside in data, the correctness of decisions, service availability, identity, reputation, evidence, or control privileges.

Do not interpret assets as only "servers and databases." In modern architectures, many critical assets are not standalone servers.

| Asset category | Examples | What needs protection |
|---|---|---|
| Business data | Learner profiles, grades, progress | Confidentiality, strict tenant scope, integrity |
| Sensitive data | Emails, payment data, personal reports | Privacy, access rights, retention limits |
| Identities | Users, service principals, sessions | No impersonation, no privilege abuse |
| Permissions and policies | IAM roles, authorization rules | No unauthorized expansion, versioning/audit |
| Secrets and keys | Signing keys, DB credentials, API tokens | Confidentiality, lifecycle, revocation, proper purpose |
| Configuration data | Feature flags, routing, tenant mappings | No out-of-process modification |
| Source code and artifacts | Repositories, images, dependencies, SBOMs | Provenance, integrity, secure updates |
| Intermediate data | Queue messages, caches, temporary files | Scope, expiration, replay protection, contents |
| Evidence and audit | Security events, policy decisions, traces | Integrity, completeness, read permissions |
| Infrastructure and services | APIs, queues, networks, KMS, IdP | Availability, isolation, recovery |
| Operational capability | Backups, restore keys, runbooks, recovery plans | Accurate and secure recovery |
| Trust relationships | Delegation grants, mTLS trust roots, token issuers | No spoofing or improper permission transfer |

A single asset can have multiple copies and representations. For instance, learning progress data appears simultaneously in the primary database, cache, event stream, CSV reports, analytics system, backups, and debug logs. **Listing the primary database does not mean you have listed all copies of that data asset.**

## 3. How Do Assets, Components, and Boundaries Differ?

Three concepts are frequently conflated:

- **Asset:** something of value needing protection, such as learner data or a signing key.
- **Component:** an element that processes, stores, or transmits assets, such as Learning API, Export Worker, or object storage.
- **Trust boundary:** a transition point between domains with different assumptions, principals, or assurance levels, such as client → API or producer → queue consumer.

For example, a report file containing learner information is an asset; the Report Export Worker is a component that generates the file; the worker → object storage path is a trust boundary requiring authentication policies and write permissions. Object storage itself is also critical infrastructure, while its access policies and encryption keys are distinct assets of their own.

### 3.1. Do Not Equate Host Ownership with Data Ownership

A service may be operated by one team while storing data owned by another. The component owner is responsible for operations, while the data owner is responsible for processing requirements; those two roles can differ.

### 3.2. Assets Are Not Only Stored Information

An **accurate authorization decision**, a **secure recovery path**, **complete audit evidence**, or the **ability to prevent unauthorized exports** are also valuable things to protect. Good asset enumeration must include the properties and capabilities the system must uphold.

## 4. Define Scope Before Enumerating

An asset inventory does not need to cover the entire enterprise for a small design review, but it must be **broad enough not to miss the impacts of the change**.

For example, a change to "add a learning report download feature" must examine at minimum:

1. Source learning data.
2. Requester identity and permissions within the tenant.
3. Request-creation API and authorization policy.
4. Queue/job state and workload identity.
5. Worker reading data and generating files.
6. Object storage, encryption, and download links.
7. Caches, analytics, or notifications that receive results.
8. Related audits, logs, traces, and alerts.
9. Retention, file deletion, privacy, backups, and rollback.
10. Third parties receiving data or assisting with delivery, if any.

The **review scope** should explicitly document features, environments, tenants, data types, dependency diagrams, design version, and items intentionally excluded from review.

### 4.1. Scope-Finalizing Questions

- What new **entry paths** does the change introduce?
- Does it add any **ways to read or export data**?
- Does it add any **permissions, secrets, or workload identities**?
- Does data create copies, derived data, or get stored outside prior governance zones?
- Can tasks execute asynchronously after an actor's permissions change?
- Are there new third parties, SaaS tools, cloud accounts, or environments?
- If the change fails, which components are affected?
- Is there legacy state or permissions that the new version does not understand?

## 5. Gather Assets from Multiple Angles

Asking only "Which databases does the system use?" will miss many assets. Survey across **data, identities, permissions, storage, processing flows, operations, and supply chain**.

### 5.1. By Data

Start from business objects: user, course, enrollment, grade, progress, payment, export. Ask where data is collected, who processes it, what copies are made, how long it is retained, and whether deletion/anonymization rights apply.

### 5.2. By Action

List high-impact actions: login, role grant, tenant creation, data export, email change, credential reset, deployment, configuration update, key rotation, backup restore. Each action reveals the related assets and security decisions.

### 5.3. By Identity and Permissions

List principals: users, support agents, admins, robots, workload identities, CI jobs, external integrations, emergency access. For each principal, note scope, issuer, audience, privilege, and lifecycle. A credential can be a sensitive asset even if it is not stored in the business database.

### 5.4. By Off-Path Data

Inspect queues, DLQs, caches, search indexes, CDNs, temporary objects, export files, report attachments, emails, analytics events, logs, traces, crash dumps, backups, and staging. These are where sensitive data is most commonly overlooked during design reviews.

### 5.5. By Recoverability

Identify backups, backup decryption keys, configuration copies, runbooks, recovery images, break-glass accounts, and policy/identity provisioning systems. **Unrecoverable backups due to missing keys** are an asset protection failure, even when every primary database remains encrypted.

## 6. Classify Assets by Protection Objectives

An asset may require multiple protection objectives simultaneously:

| Objective | Question | Example |
|---|---|---|
| Confidentiality | Who must not know the contents or metadata? | Do not expose Tenant B's emails and grades |
| Integrity | What must not be improperly altered? | Grades must not be modified by another worker |
| Availability | When must the asset be available? | Learning API keeps working when reporting is overloaded |
| Authenticity | Is the source/identity verified as genuine? | Role-grant events come from an authorized service |
| Accountability | Can actor, action, and outcome be traced? | Know who initiated an export |
| Privacy | Is data processed for the right purpose and scope? | Do not use audit data for marketing |
| Recoverability | Can it be restored safely during an incident? | Restore files and permissions with accurate state |
| Context-appropriate non-repudiation | Is there sufficient evidence for critical actions? | Signed/audited policy versions and decisions |

Do not assign asset severity purely by name. A properly anonymized aggregate progress file carries different risk than an export containing names, emails, and sensitive notes. Sensitivity depends on **content, linkability, volume, recipients, and impact**.

### 6.1. Classification Examples

| Asset | Confidentiality | Integrity | Availability | Notes |
|---|---|---|---|---|
| Access token | Very high | High | Per refresh capability | Leaked tokens can enable unauthorized actions |
| Individual learning results | High | High | Medium | Involves privacy and academic decisions |
| IAM policy | Medium on content | Very high | High | Improper edits can broaden permissions |
| Audit trail | High depending on data | Very high | High | Must prove completeness and provenance |
| Marketing preferences | High if linked to identity | High | Medium | Wrong state can process data against user choice |
| Backup encryption key | Very high | Very high | Very high during recovery | Losing the key can destroy recoverability |
| Public course catalog | Low if truly public | High | High | Public data still needs tampering protection |
| CI deployment credential | Very high | Very high | Per release | Can replace production artifacts |

These ratings are illustrative; organizations need clear taxonomies, criteria, and risk owners.

## 7. An Asset Inventory Template Sufficient for Review

An asset table with only names and owners is rarely enough. The following template captures useful fields:

| Field | Meaning |
|---|---|
| asset_id | Stable ID independent of display name |
| asset_name/type | Asset name and category |
| business_value | Why it matters, dependent functions |
| owner / custodian | Person deciding requirements vs. operator |
| data_classification | Sensitivity and handling rules |
| security_objectives | Confidentiality, integrity, availability... |
| location/copies | Primary residence and copies |
| producer/source | Source that creates the asset |
| consumers | Who reads, modifies, exports, receives |
| allowed_purposes | Permitted usage purposes |
| principal_permissions | Identities/roles allowed to operate on it |
| retention/expiry | Lifecycle and deletion mechanism |
| backup/recovery | Protection and recovery method |
| trust_boundaries | Boundaries traversed by the asset |
| threats/invariants | Deviations that must not occur |
| evidence/tests | Tests proving controls |
| owner_review_date | Next required verification date |

### 7.1. Sample Record

~~~yaml
asset_id: ASSET-LEARNING-REPORT-001
name: "Tenant learning progress report"
type: "derived-data-artifact"
owner: "learning-domain"
custodian: "report-export-platform"
classification: "confidential-personal-data"
security_objectives:
  - confidentiality
  - integrity
  - privacy
  - accountability
sources:
  - "authorized-learning-progress-view"
locations:
  - "temporary-object-storage"
  - "backup-or-replica-if-applicable"
allowed_purpose: "tenant-learning-progress-report"
allowed_consumers:
  - "authorized-tenant-report-download"
retention_policy: "configured-per-approved-data-policy"
trust_boundaries:
  - TB-API-TO-WORKER
  - TB-WORKER-TO-STORAGE
  - TB-STORAGE-TO-DOWNLOAD
invariants:
  - "No cross-tenant data in content or metadata"
  - "No access after required revocation or expiry condition"
evidence:
  - "resource-authorization-decision"
  - "object-policy-negative-test"
  - "download-expiry-test"
~~~

This is illustrative educational data; real policy and storage names must match the actual implementation. Never store passwords, tokens, or key material directly inside the asset inventory. Store only **references** to secret management or documents with appropriate viewing permissions.

## 8. Account for Copies and Derived Data

Modern data lifecycles produce many copies:

~~~mermaid
flowchart LR
    U[Users / API] --> D[(Primary DB)]
    D --> C[(Cache)]
    D --> Q[(Event Stream)]
    Q --> A[(Analytics Lake)]
    D --> W[Export Worker]
    W --> O[(Export Object)]
    O --> P[Download / Partner]
    D --> B[(Backups)]
    W --> L[(Logs / Traces)]
~~~

A design that protects only the Primary DB does not automatically protect other copies. For each copy, you must know:

- What personal/sensitive data does it contain, and at what granularity?
- What purpose was it created to serve?
- Does it have dedicated tenant scoping and access policies?
- Are encryption, retention, expiry, and deletion properly applied?
- When source data is edited/deleted or permissions change, how is the copy handled?
- Are there events/audits proving creation, transfer, and deletion of the copy?
- Can the copy be used to infer information that the source prohibits exposing?

### 8.1. Hidden Assets in Metadata

Object keys, error messages, queue headers, log lines, trace tags, and record counts can leak tenant IDs, emails, resource existence, or sensitive activities. Never assume metadata is always public. Enumerate important metadata fields as assets or parts of data flows requiring control.

## 9. What Is a Trust Boundary?

A **trust boundary** is a border where assumptions about data origin, identity, permissions, control level, or protection capability **change**. Data crossing a boundary must be verified and transformed according to an appropriate security contract.

A trust boundary is **not necessarily a network line**. A function call into a third-party library can pass data into code less vetted than core modules; an internal queue message can carry client-supplied fields; a user within the same tenant may be prohibited from viewing data of another role.

### 9.1. Common Boundary Types

| Boundary | What changes | Controls to examine |
|---|---|---|
| Browser/mobile → API | Untrusted client input and identity | AuthN, AuthZ, validation, CSRF/replay |
| Public network → gateway | Uncontrolled source and traffic | TLS, rate limiting, ingress policy |
| Gateway → service | Security context forwarded across hops | Verified identity, audience, propagation |
| Service A → service B | Workload identity and action permissions | mTLS/token, per-service AuthZ |
| Tenant A → shared processing | Distinct data scopes and permissions | Tenant isolation, policy, data scope |
| Queue producer → consumer | Async messages, replay, missing context | Producer ACL, schema, provenance, idempotency |
| Application → database | Logic layer to authoritative data store | DB role, row/object-level authorization |
| Worker → object storage | Creating data copies/download paths | Bucket policy, prefix, encryption, TTL |
| Control plane → runtime | Config/permissions altering service behavior | Approval, IAM, audit, provenance |
| CI/CD → production | Artifacts permitted to execute | Signing/provenance, deploy authorization |
| Organization → third party | Reduced control over data | Contract, data minimization, identity, ack |
| Operator → production resources | High privilege, manual actions | MFA, JIT, break-glass, audit |
| Identity provider → application | Trusted identity assertions | Issuer, audience, signature, subject mapping |
| Runtime → logging/telemetry | Data may leave main protection boundary | Redaction, access control, integrity |

### 9.2. Same Network Does Not Mean Same Trust

Billing and Learning services may run in the same cluster yet handle different data, owners, roles, and purposes. A workload authenticated via mTLS as an internal worker is still not authorized to read all Billing tables. **Peer authentication and action authorization are two distinct checks.**

### 9.3. Trust Is Not Transitive by Default

If A is authorized to send emails through B and B is permitted to use vendor C, that does not mean C is authorized to read A's user data. Every forwarding of data or delegation of rights requires an explicit decision on **recipient, purpose, scope, retention, and delegation validity**.

## 10. Identify Boundaries from Data Flows, Not Only Network Diagrams

A VPC diagram can omit workers, webhooks, files, queues, and human operators. Therefore, use a **data-flow diagram (DFD)** containing four element types:

- **External entity:** actor or system outside the processing scope under review.
- **Process:** service, worker, API, job, or transformation activity.
- **Data store:** DB, queue, cache, object storage, backup.
- **Data flow:** request, response, event, file, credential, data read/write.

Mark a boundary wherever a flow crosses zones differing in permissions or assurance source.

### 10.1. Context Diagram (Level 0)

~~~mermaid
flowchart LR
    U[Learner / Admin] --> P[Online Learning Platform]
    P --> I[Identity Provider]
    P --> E[Email Provider]
    P --> A[Analytics Provider]
    OP[Operators] --> P
~~~

At this level, the platform is a single block. It helps visualize boundaries outside the organization but is insufficient for evaluating internal cross-tenant bugs.

### 10.2. Detailed DFD (Level 1)

~~~mermaid
flowchart LR
    U[Browser / Mobile] --> G[Gateway]
    G --> API[Learning API]
    API --> ID[Identity / Policy]
    API --> DB[(Learning Database)]
    API --> Q[(Job Queue)]
    Q --> W[Export Worker]
    W --> DB
    W --> O[(Object Storage)]
    API --> N[Notification Service]
    N --> X[External Email Provider]
    API --> L[(Audit / Telemetry)]
    W --> L
    OP[Support Operator] --> S[Support Portal]
    S --> API
~~~

From Level 1, flows and boundaries can be numbered:

- TB-01: browser → gateway.
- TB-02: gateway → Learning API.
- TB-03: API → Identity/Policy.
- TB-04: API → queue and worker.
- TB-05: worker → database.
- TB-06: worker → object storage.
- TB-07: notification → external provider.
- TB-08: support operator → support portal → API.
- TB-09: services → audit pipeline.

### 10.3. When Is Level 2 Needed?

For high-risk flows like export, role granting, payment, or key management, decompose processes to reveal **authorization decisions, commit points, outbox, retries, download gates, and external side effects**. Crucial boundaries often exist *inside* a Level 1 box.

## 11. Attach Concrete Information to Each Data Flow

An arrow on a diagram is not enough. Every flow should carry actionable metadata for review.

| Flow field | Question | Example |
|---|---|---|
| flow_id | Identifier linking diagram to test table? | DF-EXPORT-04 |
| source → destination | Who produces and who receives? | Report API → Job Queue |
| transport | HTTP, gRPC, queue, SQL, file? | Durable message |
| data_schema | Data type and key fields? | command_id, actor_ref, tenant_ref |
| classification | Sensitivity level? | Internal + personal reference |
| identity | Who is authenticated at this edge? | workload/report-api |
| authorization | Which action and scope are allowed? | enqueue report.export for verified tenant |
| integrity | Can the message be tampered with/replayed? | Producer ACL, event ID, schema version |
| confidentiality | What encryption or field filtering is needed? | Must not contain raw tokens |
| retention | How long does data stay in queue/DLQ? | Per approved policy |
| failure behavior | What happens when target fails? | Bounded retry, no false completed |
| telemetry | Which events/metrics prove it? | outbox lag, command state, audit |
| trust_boundary | Which boundary does the flow cross? | TB-04 |

If an important field is **unknown**, do not silently fill it with guesses. Record the assumption, the owner responsible for verifying it, and how the unknown affects design decisions.

## 12. Asset Owner, Security Owner, and Operator

Asset enumeration must identify **who is accountable for decisions**, not just who pays the cloud bill.

| Role | Responsibility |
|---|---|
| Business/data owner | Value, purpose, sensitivity level, usage scope |
| Service owner | Processing structure, API contracts, reliability, and configuration |
| Security owner | Security baseline, threat assumptions, control options |
| Privacy/legal owner when relevant | Data processing policies, obligations, and retention |
| IAM/Platform owner | Identities, roles, keys, networking, runtime controls |
| Incident/operations owner | Audit, detection, on-call, recovery |
| Reviewer | Verifies evidence, assumptions, and exceptions |
| Authorized risk acceptor | Decides on accepting residual risk within delegated authority |

In distributed designs, the data owner may differ from the owner of the receiving service. A component deployed by Team A is not automatically entitled to use data owned by Domain B simply because both belong to the same company.

### 12.1. Checking for Inactive Owners

Unowned assets, unmaintained repositories, secrets created by departed employees, or unchecked backups are consistently high risks. The inventory should support ongoing owner and lifecycle reviews rather than serving only a single meeting.

## 13. Enumerating Identity and Credential Assets

Identities are among the most frequently missed assets when teams look solely at business data.

### 13.1. Principal Types

- Human users, tenant admins, support agents, platform operators.
- Service principals, workload identities, CI/CD identities, monitoring agents.
- Third-party integration identities, callback signers, partner service accounts.
- Emergency/break-glass accounts and role delegations.
- Machine certificates, signing keys, and trust roots.
- Anonymous session/device identifiers when they affect data access.

### 13.2. Fields to Inventory

For each principal or class, record issuer, subject/identity source, audience, environment, owner, granted permissions, tenant/resource scope, authentication method, lifetime, rotation, revocation, and where credentials are used.

### 13.3. Never Record Raw Secrets

An asset inventory is not a secret vault. Record only secret references, rotation owners, security classification, and access controls. Placing tokens/plaintext credentials into broadly shared review documents turns the inventory itself into a secret leak.

### 13.4. Detecting Overly Broad Inherited Permissions

A worker sharing an identity with an admin service can inherit unnecessary privileges. The review should ask: if the worker credential is compromised, what assets can an attacker reach across each trust boundary? That answer often matters more than whether the token expires on schedule.

## 14. Permissions and Decisions Are Assets, Not Just Data

Certain assets govern the entire system:

- AuthZ policies and tenant mappings.
- IAM trust policies allowing role assumption.
- Role bindings and delegation grants.
- Feature flags toggling business paths or auditing.
- Ingress, egress, routing, and service mesh configurations.
- Retention, deletion, and consent/purpose mappings.
- Alert routing, detection rules, and on-call targets.
- Release approvals, artifact provenance, and deployment permissions.
- KMS key policies and backup decryption capabilities.
- DNS, signing trust roots, and certificate authority configurations.

The **integrity** of a policy can matter more than the confidentiality of the config file itself. For example, an attacker does not need to keep a role policy secret if they can modify it to grant wildcard permissions. The design review must clarify who can change it, where approval occurs, how it is audited, and how safe rollback works.

## 15. Control Plane and Data Plane Are Distinct Boundaries

The **data plane** processes business requests and data. The **control plane** administers configuration, permissions, rollouts, certificates, routing, secrets, or policies. An attacker controlling the control plane can alter the conditions the data plane relies upon.

### 15.1. Boundary Example

~~~mermaid
flowchart TD
    Dev[Developer / Maintainer] --> CI[Build & CI]
    CI --> REG[Artifact Registry]
    Admin[Platform Admin] --> CP[Deployment / IAM Control Plane]
    REG --> CP
    CP --> RUN[Runtime Services]
    RUN --> DB[(Business Data)]
    CP --> AUDIT[(Control-plane Audit)]
    RUN --> AUDIT
~~~

### 15.2. Review Questions

- Who is allowed to modify IAM policies and service account bindings?
- How are artifact digests, provenance, and release authorizations verified?
- Does the build pipeline hold production secrets/roles?
- Is configuration drift detected and remediated?
- Can audits or alert routes be disabled without evidence external to the disabled system itself?
- When the control plane fails, does the data plane preserve permissions or fail open?

Do not place unconditional trust in CI/CD simply because the pipeline is operated by the company. It is a high-privilege trust boundary susceptible to compromise or misconfiguration.

## 16. People and Operational Processes Are Part of the Diagram

Frequently overlooked flows include:

1. Support operators querying the DB directly to assist customers.
2. SREs using break-glass roles during production incidents.
3. Developers downloading production snapshots onto personal laptops.
4. Staff manually creating export files and emailing them.
5. Vendor support receiving logs or crash dumps.
6. Operators toggling feature flags to disable a control.
7. On-call engineers running automation authorized to revoke tokens or trigger rollouts.
8. Ticketing systems holding subject information and sensitive attachments.

These actions may not appear in standard business data flows, yet they cross user–infrastructure–data boundaries. Reviews must define scope, approvals, permission duration, auditing, separation of duties, and recovery steps.

## 17. Classify Trust Boundaries by Why Assurance Changes

A single boundary can belong to multiple categories simultaneously:

| Cause | Example | Required verification |
|---|---|---|
| Unverified identity | Client → API | AuthN at a trusted boundary |
| Different permissions | API → billing records | Action/resource AuthZ |
| Different administrators | Organization → SaaS provider | Contract, credentials, evidence |
| Data sensitivity changes | Raw records → aggregate report | Data minimization, inference risk |
| Data interpretation changes | User JSON → internal command | Validation, provenance |
| Decision timing changes | Enqueue → worker execution | Re-check auth, freshness |
| Environment changes | Staging → production | Identity/environment isolation |
| Control path changes | CI → runtime config | Supply-chain verification |
| Storage resource changes | DB → object/CDN | IAM, encryption, expiry |
| Represented principal changes | Support actor → customer subject | Delegation scope and audit |
| Processing purpose changes | Learning data → marketing | Purpose/consent/policy checks |
| Trust state changes | Active token → revoked token | Revocation semantics |

Number and describe boundaries by **concrete source and destination**; avoid overly generic names like "internal boundary" when multiple distinct layers exist inside.

## 18. Detailed Example: Asset Inventory for the Online Learning Platform

Suppose the platform supports two tenants, A and B; each tenant's admin can download dedicated aggregate reports.

| Asset ID | Asset | Owner | Primary protection | Where it lives |
|---|---|---|---|---|
| AS-01 | Learner profiles | Learning domain | C/I/Privacy | Learning DB, backups |
| AS-02 | Progress and grades | Learning domain | C/I | DB, cache, reports |
| AS-03 | User/workload identities | Identity team | Authenticity/I | IdP, workload authority |
| AS-04 | Tenant/role policies | IAM/security | I/Availability | Policy store, cache |
| AS-05 | Export commands and job state | Reports team | I/Accountability | DB, outbox, queue |
| AS-06 | Temporary report files | Learning/data owner | C/Privacy | Object storage |
| AS-07 | Signed links or download grants | Reports/security | C/Integrity | Gateway, token/URL |
| AS-08 | Object storage IAM policy | Platform team | I | Control plane |
| AS-09 | Audit events | Security operations | I/Accountability | Event pipeline, audit store |
| AS-10 | Marketing contacts & preferences | Privacy/marketing | C/I/Privacy | Preference service, provider |
| AS-11 | Runtime secrets | Platform/security | C/I | Secret manager |
| AS-12 | Build artifacts/deployment policy | Platform/security | I | CI, registry, control plane |
| AS-13 | Backups and restore keys | Platform/DR | C/I/Recovery | Backup/KMS |
| AS-14 | Operational logs/traces | Platform/security | C/I | Log and tracing platform |
| AS-15 | Support delegations/tickets | Support/security | C/I/Accountability | Support system |

This is an **initial draft**; during detailed review, verify every copy, data type, policy version, all authorized actors, and retention rules. Having an asset ID does not mean the details have been verified.

### 18.1. Commonly Forgotten Assets in This Example

- Dead-letter queues storing failed messages alongside identifiers.
- Temporary files not cleaned up after a worker crash.
- Download URLs copied into emails or support tickets.
- Export files sitting in CDN caches.
- DB snapshots created during incident investigations.
- Aggregate results that can leak data for small tenants.
- Storage provider support roles.
- Disabled KMS keys preventing backup restoration.
- Worker credentials shared with another service.

## 19. Corresponding Trust Boundary Inventory

| Boundary ID | Source → destination | Core risk | Controls to confirm |
|---|---|---|---|
| TB-01 | Browser → Gateway | Client spoofing, malicious input | Session AuthN, validation, rate control |
| TB-02 | Gateway → Learning API | Wrong identity context, forged headers | Trusted forwarding, AuthZ |
| TB-03 | API → Policy/IdP | Wrong token audience, stale cache | Issuer/audience, scope, fail-safe |
| TB-04 | API → Command DB/outbox | Enqueueing before permission check | Transaction ordering, command integrity |
| TB-05 | Queue → Export Worker | Forged producer, replay, tampered tenant | Producer AuthN, version, recheck |
| TB-06 | Worker → Learning DB | Over-scoped reads using system rights | DB role/row-level controls, queries |
| TB-07 | Worker → Object Storage | Public files or wrong tenant | Prefix IAM, encryption, retention |
| TB-08 | Object Store → Downloader | Over-scoped shared links | Download gate, URL TTL/revocation |
| TB-09 | Service → Audit Store | Forged/missing events, PII in logs | Provenance, durable outbox, redaction |
| TB-10 | Notification → Email Provider | Sharing outside intended purpose | Recipient/purpose policy, secure delivery |
| TB-11 | Support Portal → API | Staff exceeding customer permissions | Delegation, approval, audit |
| TB-12 | CI/CD → Production Runtime | Tampered artifacts/configs | Provenance, deploy AuthZ, policy |
| TB-13 | Production → Backup/Restore | Unprotected copies | Encryption, key availability, restore test |
| TB-14 | Tenant A → shared storage/compute | Mixing Tenant A and B data | Tenant-aware keys, access enforcement |

Each boundary in the table may involve multiple controls. **The purpose of the inventory is to clarify decisions needing review**, not to self-certify that the system has fully implemented those controls.

## 20. Deep Dive into the End-to-End Export Flow

A seemingly simple export chain contains multiple context transitions.

### 20.1. Step 1: User Submits Request

Admin A sends an export report request for Tenant A. The gateway verifies the session. Learning API must evaluate **actor, action, resource, tenant, and policy version**; the tenant from the URL is untrusted input until verified.

### 20.2. Step 2: Command Is Enqueued

The API creates a command and durable outbox record. The command contains a **verified tenant scope and initiator** confirmed from an authoritative source. Do not use a client-claimed `actor_id` in the request body as the authorization context. If the transaction rolls back, no command may be emitted causing the worker to generate a report.

### 20.3. Step 3: Worker Processes Job

Queue delivery alone does not prove a command is valid. The worker verifies the producer and authoritative command state, re-checks permissions at execution time against policy, checks for cancellation/revocation, and handles retries/idempotency.

### 20.4. Step 4: Read Data

The worker may only read data needed for the report via restricted views or scoped queries. Database permissions should prevent the worker from reading raw billing tables or other tenants. Output uses a **schema allowlist**, avoiding serializing every entity field.

### 20.5. Step 5: Write File

Object storage enforces IAM/prefix or equivalent controls, encryption, and retention. After a write failure, partial objects must never become public. Object metadata must likewise avoid leaking out-of-scope data.

### 20.6. Step 6: Grant Download Access

Download links or gateways must verify authorized recipients, expirations, and relevant constraints. An issued signed URL can act as an independent capability separate from the session; test how revoking a role or deleting a report affects it.

### 20.7. Step 7: Audit and Cleanup

Record requested, denied, accepted, completed, failed, and downloaded states with accurate semantics. Reconcile committed jobs against completed audits; test cleanup of objects/credentials/links per procedure. Never conclude "the report is secure" just because the API returned HTTP 200.

## 21. Asset–Boundary–Threat Is a Many-to-Many Relationship

One asset can cross multiple boundaries; one boundary can carry multiple assets; one threat can affect multiple assets.

For instance, AS-06 (report file) crosses TB-07 and TB-08. Disclosure threats arise when object ACLs are overly broad or URLs leak; integrity threats occur if a worker overwrites another tenant's file; availability threats occur if storage fails or objects are wrongly deleted.

### 21.1. Linking Table for Control Design

| Asset | Boundary | Threat scenario | Invariant | Test |
|---|---|---|---|---|
| AS-02 Progress | TB-06 Worker→DB | Worker reads B when job belongs to A | No Tenant B rows in query/output | E2E-TENANT-01 |
| AS-03 Workload identity | TB-05 Queue→Worker | Unauthorized workload submits job | Reject out-of-scope producer | INT-PRODUCER-02 |
| AS-04 Role policy | TB-03 API→Policy | Policy outage leads to fail-open | No ALLOW when state unknown | FAILSAFE-03 |
| AS-06 Export object | TB-07 Worker→Storage | File written with public access | Default private and proper IAM | IAM-OBJECT-04 |
| AS-07 Download grant | TB-08 Store→Downloader | Link accessible after expiry | Link cannot exceed contract | E2E-URL-05 |
| AS-09 Audit | TB-09 Service→Audit | Committed job lacks event | Gap is detected | AUDIT-RECON-06 |
| AS-12 Artifact | TB-12 CI→Prod | Unapproved image deployed | Only allowed artifacts | RELEASE-07 |
| AS-13 Backup | TB-13 Prod→Backup | Unable to restore due to missing key | Safe recovery | DR-RESTORE-08 |

This table turns an architecture from "diagram drawn" into "verifiable security requirements."

## 22. Derive Threat Scenarios from Trust Boundaries

STRIDE or an internal threat library can serve as a question framework:

| Category | Question when a flow crosses a boundary | Example |
|---|---|---|
| Spoofing | Can the caller/producer impersonate someone else? | Client sends self-asserted `X-Admin-User` |
| Tampering | Can payload, config, event, or object be altered? | Queue job swaps tenant ID |
| Repudiation | Can an action be denied or untraceable? | Audit logs only `actor=system` |
| Information disclosure | Is data/metadata exposed to unintended recipients? | Tenant B report link sent to A |
| Denial of service | Can the caller exhaust resources on the other side? | Unbounded export stalls the DB |
| Elevation of privilege | Can a component act on behalf of a caller beyond caller rights? | Confused deputy in worker |

These categories do not replace evaluating privacy, supply chain, availability, key management, and business workflow integrity.

### 22.1. Threat Statements Must Be Concrete

Do not write "Could get hacked." Write: "A producer permitted to publish to a shared queue without permission to read Tenant B data can submit a command with `tenant_ref=B`; the worker uses a broad DB role and trusts the payload, resulting in exporting Tenant B data."

Concrete threats pinpoint boundaries needing stronger controls and guide building ground-truth tests.

### 22.2. Attackers Do Not Come Only from the Internet

Attack sources can include low-privilege accounts, compromised services, misconfigured CI pipelines, over-scoped employees, or forged vendor callbacks. Reviews should distinguish attacker capabilities, initial position, pre-existing permissions, and desired boundaries.

## 23. Detecting Confused Deputy from the Asset Inventory

**Confused deputy** is a bug where a broadly privileged component executes an operation on behalf of an unprivileged caller because it fails to constrain its own privilege usage to the initiator's permissions.

For example, the Report Worker is permitted to read all records in Learning DB to serve multiple tenants. Admin A enters `tenant=B`, and the API only checks "logged in"; the worker uses its system privilege to read B.

### 23.1. Detection Questions

- Does the workload hold broader technical permissions than the user?
- Are the caller's permissions bound to a concrete action/resource?
- Is the tenant/resource origin verified at the boundary?
- Can the worker originate commands itself or only execute approved commands?
- Can DB/IAM block access if application validation fails?
- Does auditing capture both the initiator and the executor?

### 23.2. Controls and Testing

Use application AuthZ at the API, authoritative command provenance and re-checks at the worker, DB/row-level controls or restricted data access, and dedicated workload IAM. Admin A→B tests must verify no command is committed, no out-of-scope DB read occurs, and no Tenant B object is created—not merely assert an HTTP 403 response.

## 24. Assets at Permission Change Points Over Time

An initial decision may no longer be valid when the work actually runs: a role gets revoked, tenant ownership changes, consent is withdrawn, a link expires, or credentials rotate.

### 24.1. Time Boundaries

**Time-of-check/time-of-use** is the boundary between checking a condition and acting upon it. For asynchronous jobs, that gap can span hours. Enumerate current policies, event versions, role states, queued commands, and link grants as related assets.

### 24.2. Example

- 09:00: Admin A is authorized to export Report A; API enqueues the job.
- 09:01: Admin role is revoked.
- 09:05: Worker processes the old command.
- 09:06: Download link is issued.

If the design requires revocations to take effect before export, the worker must re-check. If an exception preserves validity for an already-approved command, its purpose, duration, scope, and evidence must be explicitly documented—never implicitly assumed.

### 24.3. Out-of-Order Events

A producer emits `ROLE_GRANTED v8` followed by `ROLE_REVOKED v9`; queue delivery may deliver v9 before v8. Consumers must not assume "last message arrived is newest." Use monotonic versions/sequences from an authoritative source, deduplication, and compare-and-set; test real behavior when events arrive out of order.

## 25. Trust Assumptions Must Be Recorded Separately from Evidence

Designs often state "internal services have already passed the gateway" or "the queue only receives messages from the API." Those statements are **assumptions needing verification**.

### 25.1. Assumption Table

| Assumption | Verification method | What if it is false? |
|---|---|---|
| Only Report API can submit export commands | Queue ACL and negative producer test | Worker accepts forged commands |
| Worker only reads the tenant in the command | DB scope/row query output test | Cross-tenant disclosure |
| All requests to services go through gateway | Network topology, direct-endpoint test | AuthN/rate-limit bypass |
| Audit events are not dropped | Outbox ↔ collector reconciliation | Loss of investigative capability |
| Secrets are not in images | Secret scanning/artifact inspection | Credential exposure |
| Objects are deleted after TTL | Lifecycle and expiration test | Data persists past limit |
| Provider honors suppression | Callbacks/acks and contract | Data processed after withdrawal |
| Staging cannot access production | Identity/network deny test | Cross-environment leakage |
| Backups can be decrypted | Restore drill using properly managed keys | Recovery failure |

**An assumption must never be marked as a completed control.** While unverified, keep its status as `UNKNOWN` with an owner, action, and review deadline.

## 26. Prioritize Assets and Boundaries by Risk

Not all assets carry equal impact, and not all boundaries merit equal investment. Use a qualitative matrix combining:

- Sensitivity and value of the asset.
- Impact of losing Confidentiality/Integrity/Availability/Privacy.
- Attacker reachability of the boundary and initial permissions required.
- Data scale, number of affected tenants, or number of accounts.
- Presence of independent controls and fault-detection capability.
- Revocability/recoverability once an effect occurs.
- Flow complexity, hop count, misconfiguration likelihood, or version changes.
- Change frequency and history of the component.

### 26.1. Priority Classification Examples

| Scenario | Impact | Exposure | Illustrative priority |
|---|---|---|---|
| Workload has read access to entire Billing DB | Very high | High if shared credentials exist | Critical |
| Personal export file has a public link | Very high | High | Critical |
| Audit event misses actor after worker retry | High | Medium | High |
| Debug log contains internal-classified data | Medium/high depending on data | Medium | Review-specific |
| Public catalog read outage | High availability, low confidentiality | High | Per SLO |
| Data copy in cache without TTL | High if containing PII | Medium | High |

Labels only illustrate framing. Never assign a seemingly precise risk score without criteria, data, and accountable owners.

### 26.2. Prioritize Privilege-Amplifying Points

KMS, IdP, policy engines, CI/CD, and operator control planes typically have a large **blast radius**. Even if little business data is stored directly on them, they govern access across the whole system. Reviewing an asset inventory should not focus solely on where PII lives while neglecting where **permissions are issued or broadened**.

## 27. Boundary Controls and Fail-Safe Behavior

Once asset–boundary–threat mappings are clear, pick tailored controls. Avoid writing "encryption + authentication" uniformly across every boundary.

| Boundary | Preventive controls | Detective controls | Failures to handle |
|---|---|---|---|
| Client→API | AuthN, AuthZ, input validation | Denials/audits, rate anomalies | Deny when identity unknown |
| API→Worker | Provenance, schema, recheck | Command/audit reconciliation | Hold invalid commands |
| Worker→DB | Workload role, tenant scope | Query audit, denied access | No fallback to superuser |
| Worker→Storage | Prefix IAM, encryption, private ACL | Object policy drift, export audit | Clean up partial objects |
| Storage→User | Download gate/expiry | Access logs, anomalies | No public fallback |
| CI→Runtime | Artifact digest/provenance, approval | Config drift, deploy audit | Block unverified releases |
| Control plane→IAM | Just-in-time, separation of duties | Policy-change detection | Revoke unauthorized changes |
| Service→Provider | Scoped credentials, allowed data | Delivery/ack reconciliation | Pending and escalation |
| Runtime→Audit | Durable outbox, producer identity | Missing-signal alerts | Degraded state, safe hold if required |

### 27.1. Define Fail-Safe Behavior per Function

When the policy service is unavailable, a sensitive API should deny or hold pending rather than allowing by default. When the export worker fails, the online learning platform can continue serving lessons while export functionality is paused. **Fail-safe does not mean shutting down every feature**, but preserving security invariants under reasonable degradation.

### 27.2. Defense in Depth

If the API forgets a tenant filter, DB/IAM layers should still prevent out-of-scope access where feasible. If the worker is compromised, network policies and credential scopes still limit impact. If an audit producer is turned off, transaction/outbox reconciliation and independent health signals can detect it.

Never use one layer as proof that another layer works.

## 28. From Review to Acceptance Criteria

A good review must conclude with **verifiable acceptance criteria**, paired with owners and tests.

### 28.1. Acceptance Criteria Examples

| ID | Criterion to satisfy | Evidence |
|---|---|---|
| AC-01 | Tenant A admin cannot access B's data via API/worker/download | E2E negative, object inspection |
| AC-02 | Worker workload lacks permission to read Billing data | IAM/DB deny test |
| AC-03 | Jobs from forged producers are rejected | Queue producer ACL, worker events |
| AC-04 | Revoked permissions are enforced accurately at execution boundary | Revocation race test |
| AC-05 | Exports contain no columns outside allowlist | Artifact field scan |
| AC-06 | Objects past TTL cannot be downloaded | Expiry/lifecycle test |
| AC-07 | Policy unavailability never produces an allow | Fault injection |
| AC-08 | Every committed export has an audit matching contract | Reconciliation test |
| AC-09 | Duplicate events produce no duplicate side effects | Idempotency test |
| AC-10 | Rollback does not broaden data exposure due to schema version | Mixed-version test |
| AC-11 | Alert routes cannot be silently disabled | Control-plane audit test |
| AC-12 | Backups restore using current keys within limits | Recovery drill |

### 28.2. Testing Across Layers

- **Unit tests:** business authorization and data validation.
- **Contract tests:** event schemas, token audiences, data/output schemas.
- **Integration tests:** IAM, DB row scoping, producer ACLs, object policies.
- **End-to-end tests:** actor → API → queue → worker → storage → download.
- **Failure injection:** policy outages, queue retries, storage failures, clock skew.
- **Canary security checks:** synthetic identities/tenants against approved production configs.
- **Recovery drills:** rollback/migrations, restores, key rotation, and permission revocation.

### 28.3. Do Not Use Mocks to Prove Real Trust Boundaries

An AuthZ mock that always returns `ALLOW` helps test control-flow branches, but does not prove the service actually validates issuer/audience. When declaring a boundary secure, you must run tests against the real mechanism or a sufficiently representative equivalent; document what remains untested.

## 29. Design Review Workshop Scenario

### 29.1. Prompt

An online learning platform allows admins to download CSVs containing learner progress. Current flow: browser → API → queue → worker → Learning DB → object storage → signed URL. An analytics service is planned to also receive report-export events. The system runs multi-tenant workloads on a shared cluster and DB.

### 29.2. Step 1: Enumerate Assets in 15 Minutes

Teams identify **source data**, **CSV files**, **signed URLs**, **tenant policies**, **admin identities**, **worker credentials**, **queue payloads**, **audit events**, and **object encryption keys**. For each asset, record owner, classification, location, copies, and security objectives.

If only the database is listed, add signed URLs, DLQs, caches, temporary files, and backups.

### 29.3. Step 2: Draw Boundaries

Mark client/API, API/queue, queue/worker, worker/DB, worker/storage, storage/downloader, worker/analytics, runtime/audit, and operator/control plane. For each edge, describe caller identity, action/resource/tenant, and verification method.

### 29.4. Step 3: Attacker Stories

Admin A attempts to generate Report B by swapping IDs. Another workload permitted to connect to the queue injects a forged command. A worker restart causes a job to run twice. An old report URL is forwarded to an unauthorized person. Analytics receives raw data outside its declared purpose.

### 29.5. Step 4: Invariants

- No Tenant B data in Tenant A outputs.
- Queues do not independently confer business permissions on consumers.
- Workers must not use DB superuser or shared tokens unless strictly necessary.
- Events lacking a verified tenant are rejected.
- No public reports when storage/permission services fail.
- Analytics receives only purpose-aligned, schema-compliant data.
- Every completed export has an actual artifact and an audit matching its true outcome.

### 29.6. Step 5: Evidence

Map each invariant to AuthZ decisions, DB/object state, queue producer identity, IAM policies, data contracts, object access tests, audit reconciliation, and alerts. Conclude the review only when **evidence or owned action items** exist for critical gaps.

## 30. Common Pitfalls: Forgotten Assets or Misplaced Boundaries

| Mistake | Consequence | Fix |
|---|---|---|
| Listing servers instead of data | Unknown where sensitive data goes | Data inventory by source/copy/purpose |
| Drawing only external firewalls | Misses service/tenant boundaries | Multi-level DFDs |
| Treating all services in a cluster as trusted | Lateral movement | Workload identities and per-service policies |
| Asset owner = server owner | Ambiguous data-handling accountability | Separate business/data owners and service custodians |
| Protecting only the primary DB | Export files/caches/backups leak | Inventory copies and lifecycles |
| Omitting permissions/secrets | Unknown blast radius | Inventory IAM, tokens, keys, control plane |
| Single arrow "API calls DB" | Hides action/tenant/role | Annotated data-flow catalog |
| Assuming internal queues are always safe | Job spoofing/confused deputy | Producer auth, command provenance |
| Treating TLS as AuthZ | Valid peers can do anything | Action/resource authorization |
| Treating audit events as sole ground truth | Confuses requested vs. committed | Reconcile transactions/outbox |
| Treating signed URLs as mere strings | Links stay valid after permissions change | Capability lifecycle review |
| Ignoring support and break-glass | Uncontrolled broad-privilege paths | Human/operator flow mapping |
| Ignoring CI/CD and IaC | Control plane permissions left open | Artifact/provenance/policy review |
| Not separating assumptions from facts | Review falsely assumes verification | Explicit evidence/owner/status |
| Ignoring derived data | Broken deletion/retention compliance | Data lineage and copies |
| No negative path testing | Misses cross-tenant flaws | Deny/side-effect assertions |
| One-time static inventory table | Falls out of sync with architecture | Update on changes and periodic reviews |

## 31. Practical Template for a Design Review Session

Below is a structure usable immediately in a review document without specialized tooling.

~~~yaml
review:
  review_id: "DR-SEC-2026-EXAMPLE"
  feature: "Tenant learning report export"
  change_owner: "learning-team"
  review_scope: "API, queue, worker, DB, object storage, download"
  environments:
    - staging
    - production
  data_types:
    - learning_progress
    - user_reference
  assumptions:
    - id: "ASM-01"
      statement: "Only authorized API workload can enqueue export"
      verification: "queue ACL + negative integration test"
      status: "unverified"
  assets:
    - id: "AS-REPORT-01"
      name: "Derived report object"
      classification: "confidential"
      owner: "learning-domain"
      objectives: ["confidentiality", "integrity", "privacy"]
      locations: ["object-storage"]
  boundaries:
    - id: "TB-QUEUE-WORKER"
      source: "export-command-queue"
      destination: "export-worker"
      identity: "verified-producer-and-worker-identity"
      required_controls:
        - "producer-authentication"
        - "schema-version-validation"
        - "tenant-scope-verification"
        - "idempotency"
  risks:
    - id: "RISK-01"
      asset_ids: ["AS-REPORT-01"]
      boundary_ids: ["TB-QUEUE-WORKER"]
      scenario: "Forged command produces cross-tenant export"
      invariant: "No export without authorized verified scope"
      required_test: "E2E-CROSS-TENANT-NEGATIVE"
      owner: "report-platform"
      status: "open"
~~~

Filling in **owner, security objectives, trust boundaries, assumptions, and tests** matters more than copying exact template field names. Restrict document viewing permissions if it contains internal topologies, role lists, or sensitive security details; never put secrets into review artifacts.

## 32. Evaluating Inventory Completeness

No inventory proves absolutely that every single asset is listed. However, completeness can be checked via multiple independent cross-checks:

1. **Business flows:** every user journey and critical action has corresponding data, services, and outputs in the inventory.
2. **DFD:** every data store/process/edge maps to an asset or explains why no separate asset is required.
3. **Runtime:** service identities, roles, resources, buckets, queues, and environments map to owners.
4. **Data lifecycle:** copies, logs, caches, exports, analytics, and backups are all examined.
5. **Threat model:** every threat scenario clearly maps to assets and boundaries, or is recorded as a gap.
6. **Security tests:** critical invariants have tests and test oracles.
7. **Operations:** owners exist for credential compromise, event gaps, permission drift, and restores.
8. **Changes:** any new component, endpoint, data store, provider, purpose, or permission triggers an inventory update.

### 32.1. Coverage Is Not Asset Count

A 1,000-row inventory is not necessarily better than a 100-row one if it omits permissions, trust boundaries, and copies. Measure **coverage by critical data flows, high-impact assets, and verified trust boundaries**, not line count.

### 32.2. Distinguish PASS, GAP, and UNKNOWN

- **PASS:** appropriate evidence exists for the assertion within scope.
- **GAP:** required control/test is missing or failing.
- **UNKNOWN:** insufficient information to evaluate; never inferred as safe.
- **OUT_OF_SCOPE:** excluded from review with rationale and owner.
- **RISK_ACCEPTED:** exception approved within a specific time window and scope; does not mean the control exists.

Never close a review by treating `UNKNOWN` as `PASS`.

## 33. Asset Inventory Checklist

- [ ] Review scope, feature, environments, and owner are defined.
- [ ] Business data, PII, derived data, and sensitive metadata are included.
- [ ] User/workload identities, sessions, credentials, and keys are included.
- [ ] IAM policies, tenant mappings, delegations, and authorization decisions are included.
- [ ] Queues, DLQs, caches, search indexes, objects, logs, and analytics are included.
- [ ] CI/CD artifacts, configs, feature flags, and control-plane access are included.
- [ ] Backups, restore keys, runbooks, and break-glass access are included.
- [ ] Copies sent to third parties and data-sharing/deletion mechanisms are included.
- [ ] Each asset has an ID, owner, classification, and security objectives.
- [ ] Each asset has locations, producer, consumers, and retention/expiry.
- [ ] High-privilege or large-blast-radius assets are prioritized for review.
- [ ] No raw secrets are stored in the inventory or diagrams.

## 34. Trust Boundary Checklist

- [ ] Level 0 and Level 1 diagrams exist; Level 2 exists for high-risk flows.
- [ ] All client → server paths are evaluated for input and identity.
- [ ] All service-to-service paths have workload identities and action scopes.
- [ ] Token issuer, audience, expiry, and delegation are described.
- [ ] Tenant isolation appears at API, worker, DB, cache, and storage.
- [ ] Queue events check producer, schema, replay, and version.
- [ ] Control plane/CI/CD and human/operator flows are examined.
- [ ] Third parties are treated as distinct boundaries, never assumed to share trust.
- [ ] All data flows document classification, purpose, retention, and telemetry.
- [ ] State changes, revocations, caches, and asynchronous jobs are evaluated across time.
- [ ] Failure behavior protects invariants, never failing open simply for being internal.
- [ ] Controls have owners and independent verification tests.

## 35. Self-Check Questions and Exercises

### Exercise A — One Database, Many Copies

A team lists only Learning DB as the asset containing learner data. The export flow writes CSVs to object storage, emails signed URLs, and saves commands to a DLQ on failure.

**Task:** add at least five missed assets or copy forms, along with classifications and retention considerations.

**Hint:** CSV objects, URL capabilities, queue/DLQ payloads, email/link metadata, audit events, object backups, or caches. Do not assume they share the DB's policy.

### Exercise B — Internal Network Treated as Trusted

Billing Service lets any workload in the VPC call invoice endpoints because "they are all internal systems."

**Task:** identify the real trust boundaries and propose three controls.

**Hint:** service identity, per-action/resource AuthZ, and data scope; VPC is only a network layer. Test with a valid workload lacking invoice permissions.

### Exercise C — Trust Boundary of an Asynchronous Job

The API checks the role at enqueue time at 09:00. The user is revoked at 09:02, and the worker processes the job at 09:10.

**Task:** identify the time-based boundary and design a test.

**Hint:** command/permission state is an asset, queue→worker is a trust boundary; re-check against policy at execution time and assert artifacts/side effects.

### Exercise D — Unknown Owner of Backup Keys

The system has encrypted backups, but nobody knows who owns the keys or who is permitted to restore.

**Task:** explain why this is a deficiency in both the asset inventory and the design review.

**Hint:** backup and key assets carry recoverability, confidentiality, and integrity objectives; they require an owner, lifecycle, permissions, rotation, and restore drills.

### Exercise E — Cross-Tenant Support Role

Support agents have permission to view tickets, yet the API uses an `internal-admin` role capable of querying learners across all tenants.

**Task:** build an asset–boundary–threat map.

**Hint:** support identity, delegation grant, tenant/user data; support portal→API→DB boundaries; confused deputy threat; enforce ticket scope, expiration, and actor auditing.

### Exercise F — Logging as a Data Export Path

A worker generates reports and writes full contents into debug logs. Logs are shipped to an external observability provider.

**Task:** locate missed boundaries and controls to add.

**Hint:** runtime→log collector→external SaaS; data minimization/redaction, access control, retention, purpose, vendor review, and negative fixtures checking for secrets/PII.

### Exercise G — A Review with Only an Architecture Diagram

The review meeting has a picture of services and networks, without asset IDs, owners, data lines, permissions, or tests.

**Task:** propose the minimum outputs needed for the review to make decisions.

**Hint:** asset inventory, annotated DFD, boundary registry, assumptions, threats, invariants, control matrix, test mapping, and risk owners.

### Exercise H — New Component Exposes Extra Data Fields

A developer adds a `private_notes` field to an entity. The Export Worker serializes the entire object; CSV files now include `private_notes` without anyone updating an API contract.

**Task:** identify assets, boundaries, and regression tests.

**Hint:** data classification of `private_notes`, DB→worker→object boundaries, output allowlisting, and inspecting actual generated files with negative fixtures.

### Exercise I — Modified Alerting Policy

A CI account authorized to deploy code also holds permission to disable all security alerts and alter audit retention.

**Task:** identify privileged assets and control-plane boundaries.

**Hint:** CI credentials, IAM policies, alert routing, audit retention; least privilege, separation of duties, approvals, and independent audits. These are critical assets even without storing learner profiles directly.

### Exercise J — Prioritization Assessment

Two issues exist: the public course catalog is occasionally slow, and the export worker uses a DB superuser across multi-tenant data.

**Task:** prioritize the review by impact, exposure, and blast radius; state gaps in missing information.

**Hint:** the over-privileged worker risks widespread disclosure and requires urgent permission review; catalog availability should be measured against its SLO. Avoid asserting an absolute ordering without knowing concrete impact and exploitability.

## 36. Conclusion

**Enumerating assets and trust boundaries** is foundational design work, not an appendix for a compliance form. An asset inventory identifies the value, data, permissions, configurations, and recoverability that must be protected; a trust boundary map identifies where **assumptions regarding identity, data provenance, and permissions are no longer implicitly inherited**.

An effective design review combines an **asset inventory, data-flow diagram, boundary registry, assumptions, threat scenarios, invariants, controls, and test evidence**. Rather than merely noting "there is a database, an API, and TLS," it answers: **who holds permissions over which assets, across which boundaries, which actions require re-verification, what must remain protected when a layer fails, and what evidence proves the design meets requirements?**

Once critical assets, data copies, control privileges, trust boundaries, and asynchronous flows are visible, the organization has a solid foundation to apply least privilege, secure defaults, defense in depth, and attack-surface minimization verifiably. This also provides essential input for updating threat models, selecting security tests, and evaluating every architectural change prior to release.

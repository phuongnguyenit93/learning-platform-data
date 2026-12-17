# Marking Assets and Trust Boundaries

## Objectives and Deliverables

This comprehensive hands-on lab guides learners through **marking assets and trust boundaries** on a system architecture before making security design decisions. This is not an exercise in "drawing boxes around internal servers": the goal is to pinpoint **what value needs protection**, **who controls each component**, **which trust domains data and privileges cross**, and **where authentication, authorization, input validation, or protective error handling must occur**.

Upon completion, learners will be able to:

1. Inventory data, identity, key, privilege, and operational capability assets; classify them by **confidentiality, integrity, and availability** and by compromise impact.
2. Draw a data-flow diagram (DFD) identifying actors, processes, data stores, data flows, and **trust boundaries**; separate external sources, internal paths, asynchronous flows, and the control plane.
3. Mark **trust decision points**: where data from a less-trusted source is converted into authoritative input or execution privileges.
4. Link each boundary to threat actors, trust assumptions, security invariants, and defense requirements aligned with **least privilege, secure defaults, defense in depth, attack-surface reduction, and fail-safe handling**.
5. Produce a prioritized list of findings with owners, controls, and **negative tests** proving no boundary-bypass path exists.
6. Deliver a complete review package: **asset register, annotated DFD, trust-boundary register, risk/control mapping, test plan, and decision record**.

**Running scenario:** a multi-tenant SaaS learning platform with learners, instructors, administrators, a data export service, file storage, a message broker, and a payment partner. All accounts, system names, and addresses in this lab are synthetic examples. Do not use real user data or access external services.

## 1. Why Mark Assets and Boundaries Before Choosing Security Tools?

A typical architecture diagram shows `Browser → API Gateway → Service → Database`. That diagram fails to answer:

- Which information is most valuable: passwords, learning reports, payment details, signing keys, or admin privileges?
- Who controls data at each step? Is a `tenant_id` field from the client as trustworthy as the owner stored in the database?
- The gateway authenticates the user, yet **does the backend service behind it check resource-level permissions itself**?
- Can a job arriving from the broker use a service account to read across all tenants?
- If a webhook has a valid signature, does that prove the refund request legitimately applies to this order?
- If the policy service times out, does the system deny the sensitive operation or allow it by default?
- Data is stored in a private bucket, yet can a download URL be reused after permissions are revoked?

Marking assets identifies **what must be protected and its impact**, while marking boundaries identifies **where trust must be re-established**.

**Asset ≠ component.** A database is a component; learner records, tenant–owner relationships, grade-write permissions, and data recoverability are the specific assets needing protection. One service may hold many assets; one asset may appear across multiple services, logs, caches, or replicas.

**Trust boundary ≠ firewall.** A boundary can lie between two processes on the same host, between processing steps of a message, between two tenants in the same database, or between application code and a control plane owned by a different admin team.

## 2. Lab Input: The Hypothetical EduFlow System

### 2.1. Business Context

EduFlow serves schools and training organizations. Each organization is an independent `tenant`.

| Role | Permitted operations |
| --- | --- |
| **Learner** | View courses, submit assignments, view own results, download issued certificates |
| **Instructor** | Manage assigned course/class content, grade learners in own classes |
| **Tenant Admin** | Manage accounts, roles, and reports within own tenant |
| **Platform Operator** | Operate infrastructure under specialized privileges; not permitted by default to read learner data |
| **Payment Provider** | Send authenticated payment/refund confirmations for orders |
| **Scheduled Worker** | Process exports, send notifications, grant learning entitlements after settlement |
| **External Attacker** | Send unauthorized requests and payloads; may possess leaked IDs or tokens depending on scenario |

Key system functions:

1. Learners submit assignments with file attachments.
2. Instructors view/grade submissions in assigned classes.
3. Admins export tenant learning progress reports.
4. Payment Provider sends a webhook on successful payment to activate course access.
5. Workers process exports, write files to Object Storage, and issue time-limited download URLs.
6. CI/CD deploys services and accesses registries and secrets under narrow scopes.

### 2.2. Initial Deployment Components

| ID | Component | Technical role |
| --- | --- | --- |
| `P1` | Browser/Mobile Client | Accepts input and renders data; on user's device |
| `P2` | CDN/WAF/API Gateway | TLS termination, routing, partial filtering, and quotas |
| `P3` | Identity Provider (IdP) | Authenticates principals, issues tokens |
| `P4` | Course API | Queries classes, records grades, uploads metadata |
| `P5` | Admin/Export API | Manages roles, receives data export requests |
| `P6` | Billing API / Webhook Handler | Verifies webhooks and payment state |
| `P7` | Message Broker | Transports jobs and domain events |
| `P8` | Export Worker | Generates report files and updates jobs |
| `P9` | Entitlement Worker | Grants/revokes course access from payment events |
| `P10` | Audit Collector | Ingests audit records and forwards to protected query store |
| `D1` | Primary Database | Learner profiles, owners, tenants, classes, grades, and permissions |
| `D2` | Object Storage | Assignment files, export files, certificates |
| `D3` | Secrets/Key Management | Service secrets, signing keys, trust root config |
| `D4` | Audit Storage | Evidence of sensitive actions, with retention |
| `E1` | Payment Provider | External system controlled by partner |
| `C1` | CI/CD Runner + Registry | Builds/releases artifacts, supplies deploy permissions |
| `C2` | Cloud Control Plane | Manages IAM, networking, runtime config, and production |

**Assumptions to verify:** each service has its own workload identity, every object carries owner/tenant, the broker supports ACLs, and production enforces network policies. Do not treat these assumptions as true just because docs say so; treat them as inputs to verify.

### 2.3. Initial Unprotected DFD

```mermaid
flowchart LR
    U["Learner / Instructor / Admin"] --> G["API Gateway"]
    G --> C["Course API"]
    G --> A["Admin/Export API"]
    ID["External IdP"] --> G
    C --> DB[("Primary DB")]
    C --> OBJ[("Object Storage")]
    A --> DB
    A --> Q[("Message Broker")]
    Q --> W["Export Worker"]
    W --> DB
    W --> OBJ
    PAY["Payment Provider"] --> B["Billing Webhook"]
    B --> DB
    B --> Q
    Q --> E["Entitlement Worker"]
    E --> DB
    C --> LOG["Audit Collector"]
    A --> LOG
    W --> LOG
    E --> LOG
    LOG --> AUD[("Audit Storage")]
```

The diagram shows **functional flows** without guaranteeing that any edge is secure. The learner's task is to add assets, trust sources, trust boundaries, and mandatory enforcement points.

## 3. Distinguishing Assets, Entry Points, Processes, Data Stores, and Boundaries

### 3.1. Assets: Things of Security Value

In this lab, assets may include:

- **Data:** submissions, grades, learner profiles, export reports, payment metadata, audit records.
- **Identities and permissions:** principals, sessions/tokens, owner/tenant relationships, roles, service accounts, signing privileges.
- **Keys and secrets:** access tokens, private signing keys, webhook secrets, DB credentials.
- **Execution capabilities:** ability to update grades, grant admin roles, export data, deploy to production.
- **Availability:** submission API, grading system, queues/workers, audit recovery.
- **Reputation and accountability:** evidence of who modified grades/granted roles, ability to prove academic record integrity.

Not only personal-data assets matter. For example, **production deployment privilege** is an asset with severe integrity impact even though it is not a data table.

### 3.2. Processes and Data Stores Are Not Themselves Trust Boundaries

A process transforms or handles data; a data store persists data. Both can belong to **different trust domains**, but the dividing line must be defined by **control, authentication level, security policy, and ability to mutate data**.

Examples:

- A user's browser is a domain uncontrolled by the backend.
- The Gateway is managed by the Platform team, yet Course API must still enforce resource-level permissions.
- The Broker resides on a private network, yet another producer permitted to publish to a topic can become an untrusted event source.
- A Worker with Object Storage read access can be abused as a cross-tenant data exfiltration channel.
- A CI Runner executing external pull-request code must never be treated as a release builder holding production signing keys.

### 3.3. Where Do Trust Boundaries Appear?

A boundary exists whenever data or privilege crosses from a domain with a different **owner, assurance level, or authorization mechanism** into a domain that must rely on it to produce a side effect.

Examples:

| Boundary | Sender | Receiver | Why is it a boundary? |
| --- | --- | --- | --- |
| `TB-01` | Untrusted client | Gateway/API | Client controls requests, IDs, payloads |
| `TB-02` | External IdP | API | Tokens must be checked for issuer/audience/expiry and claims |
| `TB-03` | Gateway | Course/Admin API | Identity is propagated; direct-origin/bypass risks exist |
| `TB-04` | API | Database + owner ACL | Application intends to mutate authoritative state |
| `TB-05` | Producer | Broker → Consumer | Messages can originate elsewhere, duplicate, or arrive delayed |
| `TB-06` | Payment Provider | Billing Webhook | External partner makes claims about money |
| `TB-07` | Worker | Object Storage | One service identity accesses multiple objects/tenants |
| `TB-08` | API/Worker | Audit Pipeline | Evidence needs trustworthiness and separate append/read rights |
| `TB-09` | PR/Dependency | CI/CD + Registry | Untrusted code risks accessing release secrets |
| `TB-10` | Application plane | Cloud Control Plane | IAM/network edits can disable other protections |

Real systems do not necessarily have exactly ten boundaries. This is a starter list for learners, who must then prove **the scope and ordering of boundaries** based on the actual implementation.

## 4. Preparing Platform-Agnostic Tools and Approach

### 4.1. Minimal Tooling

You may use paper, a DFD tool, Mermaid, Markdown, spreadsheets, or a single notes file. No connection to production is needed.

Produce six deliverables in the **lab dossier**:

1. **Asset register**: list of assets with owners, value, sensitivity, storage locations, and related permissions.
2. **Annotated DFD**: diagram with flow IDs, data stores, trust boundaries, and enforcement points.
3. **Boundary register**: table of each boundary with source/destination, assumptions, and required controls.
4. **Threat-to-control mapping**: attack scenarios, invariants, preventive/detective controls.
5. **Verification plan**: negative tests, fault injection, expected outcomes, and evidence.
6. **Decision record**: residual risks, findings, accountable owners, closure criteria.

### 4.2. Consistent Notation

| Notation | Meaning | Example |
| --- | --- | --- |
| `A-xx` | Asset | `A-03: student grades` |
| `P-xx` | Process | `P-04: Course API` |
| `D-xx` | Data store | `D-02: object storage` |
| `F-xx` | Data flow | `F-07: export job message` |
| `TB-xx` | Trust boundary | `TB-05: broker → worker` |
| `C-xx` | Security control | `C-04: authorize resource owner` |
| `R-xx` | Risk/finding | `R-02: cross-tenant export` |
| `T-xx` | Verification test | `T-04: forged tenant ID denied` |

These codes are simply an organizational aid for the exercise; **IDs are meaningful within the lab**, not a mandatory industry standard.

### 4.3. Information Sourcing Rules

For this exercise, unverified assumptions about permissions or flows must be marked `UNKNOWN` or `TO_VERIFY`. Never mark `PASS` simply because a service is named "secure," sits behind a WAF, or runs in a private subnet.

If applying this to a real system, record only enough architecture/metadata for review; never put real tokens, passwords, private keys, learner data, or raw payment details into diagrams or reports.

## 5. Step 1 — Inventory and Prioritize Assets

### 5.1. Discovering Assets via Business Questions

Start with two questions: **what outcomes must the system guarantee** and **what breaks if an attacker can read/modify/delete it**?

For EduFlow:

- If grades or learner profiles leak, confidentiality is compromised.
- If an instructor not assigned to a class can alter grades, academic result integrity is compromised.
- If submission data is lost, availability and integrity are compromised.
- If a service account can obtain the access-token signing key, an attacker can impersonate many users.
- If an admin exports another tenant's data, tenant isolation is lost.
- If Audit Storage is deleted, investigations and accountability are degraded.

### 5.2. Sample Asset Register to Complete

| ID | Asset | Owner | C / I / A | Locations, copies | Critical consequences | Priority |
| --- | --- | --- | --- | --- | --- | --- |
| `A-01` | Grades and submission data | Course Team | High / High / Medium | DB, object, cache, backup | Leak/tampering of results | Needs assessment |
| `A-02` | Tenant–owner–class relationships | Identity/Data Owner | Medium / Very high / High | DB, policy cache | Cross-tenant access | Needs assessment |
| `A-03` | Role grants and admin privileges | IAM/Platform | Medium / Very high / High | DB/IdP/IAM | Unauthorized privilege escalation | Needs assessment |
| `A-04` | Access tokens, private keys, secrets | Security/Platform | Very high / Very high / High | Secret manager, runtime memory | Service/user impersonation | Needs assessment |
| `A-05` | Export files and download URLs | Export Team | Very high / High / Medium | Bucket, browser, logs (if buggy) | Bulk data leakage | Needs assessment |
| `A-06` | Payment/subscription ledger | Billing Team | High / Very high / High | DB, broker, event store | Unpaid access grants or double billing | Needs assessment |
| `A-07` | Audit of sensitive actions | Security/Audit Owner | High / Very high / High | Outbox, collector, audit store | Loss of forensic evidence | Needs assessment |
| `A-08` | Deploy privileges and runtime policies | Platform | High / Very high / Very high | CI/CD, IAM, control plane | Infrastructure takeover and disabling controls | Needs assessment |

`C / I / A` denote **Confidentiality / Integrity / Availability**. Illustrative ratings must be replaced with agreed rating scales and consequences in a real project.

### 5.3. Your Turn: Find Hidden Assets

Do not stop at the eight sample rows. Add at least **five more assets** from these areas:

- Message broker and dead-letter queues.
- Payment Provider API keys.
- User–role assignments within a tenant.
- Search indices, caches, and temporary export files.
- Backups/snapshots and restore capabilities.
- Build scripts, release signing keys/binaries, and artifact provenance.
- Break-glass access or permission to alter audit retention.

For each new asset, specify **who owns it, its source of truth, where copies appear, and which operations could destroy its value**.

### 5.4. Step 1 Checkpoint Question

A learner writes `A-09: PostgreSQL` and `A-10: Kubernetes`. Are those two rows good enough?

**Not yet.** PostgreSQL and Kubernetes are technologies/components. You must specify the concrete assets inside or controlled by them—for example, `tenant–owner relationships in DB` and `capability to modify production IAM/network policies`. Components can be kept in a "where the asset resides" column.

## 6. Step 2 — Draw Data Flows Before Marking Boundaries

### 6.1. Selecting High-Risk Flows

Learners must draw at least four flows:

| Flow | Start → end | Related asset / side effect |
| --- | --- | --- |
| `F-01` | Browser → Course API → DB | Read grades belonging to the right principal/tenant |
| `F-02` | Instructor → Course API → DB | Grade assignments, update grades for assigned classes |
| `F-03` | Tenant Admin → Export API → Queue → Worker → Storage | Generate/download reports, process async jobs |
| `F-04` | Payment Provider → Billing → Broker → Entitlement | Confirm payment and grant course access |
| `F-05` | Git/PR → CI → Registry → Production | Release privileges and runtime changes |
| `F-06` | API/Worker → Audit Collector → Audit Storage | Evidence of sensitive actions |

Label **the exact data traveling along each edge**, not just bare arrows. For example, `F-03` is not a generic "JSON message," but `export_job_id, tenant_ref, requester_ref, scope, correlation_id`.

### 6.2. The DFD Must Also Show Return Paths

In the report export flow:

1. User submits a request with report type and filters.
2. API authenticates, checks permissions, and creates a job in DB.
3. A message containing the job reference is placed on the queue.
4. Worker picks up the job and verifies tenant/resource from an authoritative source.
5. Worker reads data and writes the file to private storage.
6. API issues a time-limited download URL to an authorized user.
7. User downloads the file; the file-serving layer and audit must distinguish between a request and a confirmed download.

If the diagram only has an arrow into object storage without showing **URL issuance, download, and revocation**, learners may miss asset exposure via an overly long-lived bearer URL.

### 6.3. Data-Flow Completion Exercise

Complete the table below by identifying **source, destination, data, business operation, authentication context, and where authorization occurs**:

| ID | Source | Destination | Data | Required decision |
| --- | --- | --- | --- | --- |
| `F-01` | Browser | Course API | `student_id`, token, request | ? |
| `F-02` | Instructor | Course API | `grade_change`, `class_id` | ? |
| `F-03` | Export API | Export Worker | `job_id`, `tenant_ref` | ? |
| `F-04` | Provider | Billing API | `transaction_ref`, status | ? |
| `F-05` | CI | Deployment | image digest, workload config | ? |
| `F-06` | API | Audit Storage | event metadata | ? |

Do not write "Gateway already authenticated" for every row. Point to the **enforcement point** and the authoritative source for the object.

## 7. Step 3 — Group Trust Boundaries by Control Authority

### 7.1. Deciding Whether a Boundary Warrants Marking

For each DFD edge, ask:

1. Do both ends share the same control authority and **security principal**?
2. Can one side unilaterally craft or alter data before the other uses it?
3. Does authentication level, delegation, or resource permission change?
4. Does it cross tenants, environments, network zones, workloads, or administrative privileges?
5. Does it depend on a third party, secret, signature, or policy service?
6. If the input is malformed, what can happen before validation at the receiving end?
7. Is there a **bypass path** allowing data to reach the same destination while avoiding the intended boundary?

If the receiver **makes a new trust decision** based on the sender's data, mark a boundary or explicitly document why the path is already fully controlled.

### 7.2. Boundary Register to Complete

| ID | Boundary | Data/privileges crossing | Assumptions to verify | Enforcement owner |
| --- | --- | --- | --- | --- |
| `TB-01` | Client → Gateway/API | Token, resource ID, payload | Do not trust client-supplied fields | API/Identity |
| `TB-02` | IdP → API | Signed token/claims | Issuer, audience, signature, expiry, revocation policy | Identity |
| `TB-03` | Gateway → backend | Forwarded principal, headers, route | No direct-origin access and no spoofed headers | Platform + API |
| `TB-04` | API → DB | Resource read/write decision | Owner/tenant/action from authoritative source | Service/Data |
| `TB-05` | Producer → broker → consumer | Event, job, correlation ID | Authenticated producer, schema, replay/ordering | Messaging + Service |
| `TB-06` | Payment Provider → Billing | Webhook and transaction status | Signature/origin and transaction state | Billing |
| `TB-07` | Export Worker → Storage | Object key, upload/download scope | Narrow credentials and private bucket | Export + Platform |
| `TB-08` | Workload → Audit Store | Events and evidence | Append-only writes, independent read access, retention | Security/Audit |
| `TB-09` | PR → CI/Release | Source, dependencies, artifacts, signing rights | Untrusted code cannot hold release secrets | DevSecOps |
| `TB-10` | Service → Control Plane | IAM, routing, config | Only authorized principals can edit, with audit | Platform/Security |

Mark unverified assumptions as `UNKNOWN`. Never use the label "internal network" to conclude every service inside shares the same trust level.

### 7.3. Illustrative Partitioned Diagram

```mermaid
flowchart TB
    subgraph Z0["Zone A — Devices and Internet outside backend control"]
      U["Browser / Mobile"]
      PAY["External Payment Provider"]
    end
    subgraph Z1["Zone B — Edge and Identity"]
      G["API Gateway"]
      ID["Trusted IdP / token verification"]
    end
    subgraph Z2["Zone C — Application workloads"]
      C["Course API"]
      A["Admin/Export API"]
      B["Billing API"]
      Q[("Broker")]
      W["Export Worker"]
      E["Entitlement Worker"]
    end
    subgraph Z3["Zone D — Data and secrets with dedicated permissions"]
      DB[("Tenant-aware DB")]
      OBJ[("Private Object Storage")]
      K[("Secret Manager")]
    end
    subgraph Z4["Zone E — Evidence protection"]
      AU[("Audit Store")]
    end
    U --> G
    PAY --> B
    ID --> G
    G --> C
    G --> A
    C --> DB
    A --> DB
    A --> Q
    B --> Q
    Q --> W
    Q --> E
    W --> OBJ
    E --> DB
    C --> AU
    A --> AU
    W --> AU
    E --> AU
    K -. "workload-scoped credentials" .-> C
    K -. "workload-scoped credentials" .-> W
```

This is merely **one partitioning scheme for the exercise**, not a production deployment specification. An external IdP may sit in a third-party zone; an audit store may share the same cloud account while requiring **separated administrative privileges**. Edges crossing subgraphs represent **candidate boundaries** and do not prove they are already protected.

### 7.4. Logical Boundaries Inside a Shared Database

EduFlow uses a shared `Primary Database` for multiple tenants. Looking purely at a network diagram, all tenants sit in one data store. Yet **tenant A ↔ tenant B is a data-permission boundary**, even inside the same table.

For example, `GET /grades/{grade_id}`:

- The gateway authenticated the learner.
- Course API loads the grade by ID.
- If the API does not match `grade.tenant_id` and `grade.owner_id`/class enrollment against the current principal, a user can probe IDs belonging to another tenant.
- Putting the DB in a private subnet does not stop **BOLA/IDOR**.

Mark **TB-DATA-01: principal/tenant → resource ownership** as a logical boundary where the API makes its data-access decision.

## 8. Step 4 — Map Assets to Each Boundary

### 8.1. Building the Intersection Matrix

A boundary deserves prioritization only once we know **which assets are affected** and what consequences follow if an assumption fails.

| Boundary | Affected assets | Fragile trust assumption | Impact if failed |
| --- | --- | --- | --- |
| Client → Course API | `A-01` grades, `A-02` owner/class | Trusting `student_id` from URL suffices for authorization | Exposure/tampering of grades across classes |
| API → Database | `A-02` tenant relations, `A-03` roles | DB service account reads/writes any tenant without resource checks | Cross-tenant access or privilege escalation |
| Broker → Export Worker | `A-05` exports, `A-07` audit | Message has valid `tenant_id` because it is on an internal topic | Export of another tenant's data |
| Provider → Billing | `A-06` ledger | Webhook ID implies payment settled | Unpaid or duplicate course activation |
| Worker → Storage | `A-05` files and URLs | Private bucket automatically protects signed URLs | Data leakage via active URLs |
| PR → CI/Production | `A-04` secrets, `A-08` deploy permission | PR build can read release secrets due to shared runner | Artifact or production compromise |
| Workload → Audit | `A-07` audit | App can modify/delete previously emitted events | Erasure of abuse trails |

### 8.2. Qualitative Risk Assessment

Use a transparent method:

- **Impact:** consequence to the asset if violated.
- **Exposure:** from where can an attacker reach the boundary?
- **Exploit preconditions:** does it require a token, role, network access, ID, or publish permission?
- **Existing controls:** which controls are proven to work, and which are mere assumptions?
- **Confidence:** certainty of the evidence.
- **Blast radius:** does a flaw affect one user, one tenant, or the entire platform?

Do not assert "WAF reduces risk by 90%" without evidence. **High risk lacking tests** must be recorded as unverified, never forced to low simply because many controls are listed.

## 9. Step 5 — Propose Threat Scenarios Using STRIDE

STRIDE helps systematically check six threat categories: **Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege**. It is a prompting aid, not a substitute for business-logic or tenant-permission analysis.

### 9.1. Prompting Table by Boundary

| Category | EduFlow threat scenario | Asset | Control to verify |
| --- | --- | --- | --- |
| **Spoofing** | Caller injects `X-User-Role: admin` header to backend | Admin rights, tenant | Verify identity at enforcement point; block direct-origin |
| **Tampering** | Attacker alters `tenant_id` or `job_id` of an export message | Reports and learner data | Producer identity, schema integrity, authoritative DB job lookup |
| **Repudiation** | Admin changes a role then deletes or omits audit logs | Roles, evidence | Durable transaction-bound audit, append-only rights, retention |
| **Information disclosure** | Tenant A uses tenant B's object ID/URL | Reports, grades | Resource-level authorization, URL scope/TTL, private bucket |
| **Denial of Service** | Large file uploads fill queue and exhaust worker resources | Availability | Quotas, size limits, backpressure, timeouts |
| **Elevation of privilege** | CI pull request accesses production signing/deploy keys | Secrets, deploy rights | Runner isolation, least privilege, protected release workflows |

### 9.2. Do Not Overlook Logic Flaws That Fit No Single Label Cleanly

Examples:

- An instructor holds `grades:read` permission, yet the API checks only **same tenant** without checking **assigned class**.
- Payment Provider sends a validly signed webhook, yet the transaction references **an order belonging to another tenant**.
- Export Worker is authorized for one job, yet holds credentials to read **the entire bucket**.
- API logs `export.completed` upon receiving the request, before the worker has generated any file.
- When the policy engine times out, the service returns `allow=true` to avoid hurting SLA.

Write each finding using the structure: **"If [actor/condition] performs [action] at [boundary], then [asset] can suffer [consequence], because [deficiency]."** This is far more testable than a vague "security issue" label.

### 9.3. Your Turn: Write at Least Eight Findings

Learners must create at least eight findings, not clustered onto a single service. Required distribution:

1. At least two findings related to **identity/authorization**.
2. At least two findings related to **data flows/tenant boundaries**.
3. At least one finding for **messages or webhooks**.
4. At least one finding for **secrets/CI/CD or the control plane**.
5. At least one finding for **availability/fail-safe**.
6. At least one finding for **audit, privacy, or retention**.

Assign IDs `R-xx` and link them to **assets, flows, boundaries, controls, and negative tests**. Never write a finding lacking a location or affected asset.

## 10. Step 6 — Choose Control Enforcement Points at the Right Boundaries

### 10.1. From Trust Questions to Testable Controls

| Boundary | Guarantee needed | Example control | Required evidence |
| --- | --- | --- | --- |
| Client → API | Tokens come from trusted source; users cannot self-grant roles | Verify issuer/audience/signature/expiry; action-level authorization | Negative tests for invalid tokens and spoofed roles |
| User → resource | Subject sees only data within granted scope | Tenant + owner/class relationship check at service/data layer | Cross-tenant and cross-class tests |
| Gateway → backend | No identity bypass via direct-origin | Block direct network path; mTLS/workload identity; strip client headers | Direct route probes and header spoofing |
| Provider → Billing | Payment event truly belongs to transaction/tenant | Verify webhook per contract; reconcile provider transaction and DB | Webhook replay/wrong origin/wrong order |
| Broker → Worker | Events cannot be forged or misused out of scope | Topic ACLs, producer identity, integrity where needed, idempotency, authoritative job lookup | Forged message, duplicate, stale revision |
| Worker → Storage | Object belongs to right tenant; only needed rights | Scoped IAM, private bucket, URL TTL/action restrictions | Worker attempting cross-tenant bucket read, expired URL |
| API → Audit | Sensitive effects have durable evidence | Audit schema, outbox, append-only, limited retention | Crash after commit, log deletion denied |
| PR → CI/Production | Untrusted code cannot self-sign/release | Separate trusted build/release, secret scopes, pinned artifacts | PR attempting release-credential read, digest mismatch |
| Service → KMS/IAM | Each workload uses only its own key/privilege class | Workload identity, least privilege, control-plane audit | Unauthorized key access and policy drift |
| Dependencies → build | No executing spoofed packages with sensitive rights | Registry trust policy, lockfiles/digests, sandboxing | Wrong package source test, verifier timeout |

### 10.2. Secure Defaults and Fail-Safe

A control is useful only when **missing-information behavior** is explicit:

- Unverifiable token → **unauthenticated**.
- Missing record owner → **quarantine/deny**, never default public.
- Job tenant mismatch → **do not export data**.
- Invalid webhook signature → **do not record settlement**.
- Policy service timeout → **do not elevate privileges or grant sensitive exports**.
- Worker lacking required security profile → **do not accept jobs**, never fall back to host privileges.
- Mandatory audit intent cannot be durably written → **do not commit sensitive change**, or handle per verified consistency contract.
- Unverified artifact signature/provenance at release gate → **do not deploy unknown build**.

**Fail-safe does not necessarily mean shutting down the whole system.** You can pause one high-risk operation type while functions independent of the failing control continue safely.

### 10.3. Defense in Depth Is Not Random Rule Stacking

For an export API, a defense-in-depth design might include:

1. User is authenticated via IdP; API checks authorization by tenant and report type.
2. Job created in DB binds requester, tenant, scope, and policy version.
3. Broker message carries only a **job reference**; worker re-verifies job from authoritative source.
4. Worker reads data and writes objects only within needed scope, avoiding tenant-wide credentials where unnecessary.
5. Object Storage is private; download URLs restrict time, action, and resource.
6. Audit records request, job completion, URL issuance, and confirmed downloads per source.
7. Quotas, timeouts, and alerts monitor abnormal exports.

If gateway controls are bypassed, **API authorization** still protects data. If a worker is exploited, **storage least privilege** limits damage. A **detective** layer cannot replace a **preventive** layer against issuing cross-tenant URLs.

## 11. Step 7 — Verify Boundaries with Negative Tests

### 11.1. Design Tests from Invariants, Not Line Counts

For each boundary, write at minimum:

- One **positive test**: authorized action succeeds without widening permissions.
- One **negative test**: out-of-scope source, identity, or resource is denied.
- One **fault test**: when a dependency, policy, network, or store fails, the system does not fail-open.
- One **bypass test**: attempt an alternate route avoiding the expected enforcement point.

Evidence should tie to **architecture/policy revision, artifact digest, and environment**. A PASS in staging does not automatically confirm identical configuration in production.

### 11.2. Reference Test Matrix

| ID | Boundary/asset | Input or fault | Expected result |
| --- | --- | --- | --- |
| `T-01` | Client → Course API; grades | Tenant A learner guesses tenant B `grade_id` | DENY, no grades or sensitive metadata leaked |
| `T-02` | User → resource; instructor permissions | Instructor attempts to edit grades for unassigned class | DENY, grades unchanged |
| `T-03` | Gateway → backend; identity | Call API directly with forged `X-User-Role: admin` | Not treated as admin; request rejected |
| `T-04` | IdP → API; token | Validly signed token with wrong audience/issuer | DENY |
| `T-05` | Admin → Export; reports | Tenant A admin requests export of tenant B data | DENY, no job created |
| `T-06` | Broker → Worker; message | Message carries A's `job_id` and B's `tenant_id` | Worker checks authoritative job; no export |
| `T-07` | Broker → Worker; idempotency | Deliver the same job/event 20 times | Does not produce 20 out-of-policy exports |
| `T-08` | Provider → Billing; ledger | Webhook with bad signature or mismatched order | No settlement/entitlement granted |
| `T-09` | Worker → Storage; file | Worker tries reading another tenant's object | IAM/resource policy denies |
| `T-10` | Download URL; report | Expired URL or wrong object scope | No data returned |
| `T-11` | Data → Audit; integrity | API commits role change then crashes before HTTP send | Durable outbox/event exists or transaction rolls back |
| `T-12` | Audit store; integrity | Application account attempts deleting old audit logs | Blocked or violation detected per policy |
| `T-13` | PR → Release; credentials | CI job from untrusted PR requests deploy secret | Access denied |
| `T-14` | Policy engine; fail-safe | Timeout during user role change | Does not auto-allow grant |
| `T-15` | Database ownership | Record missing tenant/owner after migration | Quarantined/denied, not public |
| `T-16` | Failover; policy | Switch to replica/standby region | Equivalent policy/security profile preserved |
| `T-17` | API → broker; availability | 1,000 synthetic export jobs exceeding quota | Rate-limited/backpressured; no unbounded resource exhaustion |
| `T-18` | Logs; privacy | Send synthetic token/PII in input | Logs/audit contain no raw tokens or sensitive data |

### 11.3. Notes on Simulated Tests

Do not use real tokens, real learner data, real signatures, or break production just to practice. Use test tenants, synthetic data, and sandboxes. The goal is to **prove architectural properties**, not attack an unauthorized service.

Failover, tamper, timeout, and concurrency tests require resource caps, stop conditions, and cleanup, because testing a protection mechanism can itself cause disruption if uncontrolled.

## 12. Step 8 — Write the Review Package and Architecture Decisions

### 12.1. Evidence-Linked Risk Register

| Finding | Scenario | Asset + Boundary | Risk | Control / owner | Closure evidence |
| --- | --- | --- | --- | --- | --- |
| `R-01` | Instructor views/edits grades outside class | `A-01`, `TB-DATA-01` | High | Course Team: check class membership | `T-01`, `T-02` |
| `R-02` | Export Worker trusts tenant in message | `A-05`, `TB-05` | High | Export Team: authoritative job lookup | `T-05`–`T-07` |
| `R-03` | Forged or replayed payment webhook | `A-06`, `TB-06` | High | Billing Team: verification and business idempotency | `T-08` and replay |
| `R-04` | Shared admin role in CI | `A-04`, `A-08`, `TB-09` | High | DevSecOps: separate secrets/runners | `T-13` |
| `R-05` | Export URL persists too long | `A-05`, `TB-07` | High | Storage/Export: TTL/scope and revocation | `T-10` |
| `R-06` | Audit deleted from app | `A-07`, `TB-08` | High | Security/Audit: append-only and IAM | `T-11`, `T-12` |
| `R-07` | Policy timeout becomes ALLOW | `A-03`, `TB-02` | High | Identity/API: fail-safe | `T-14` |
| `R-08` | Owner lost during record migration | `A-02`, `TB-04` | High | Data Team: quarantine | `T-15` |

Risk levels are **instructional examples**, not quantitative results from a real environment. Formal rating requires knowing actual exposure, assets, privileges, and active controls.

### 12.2. Sample Decision Record

```yaml
# Illustrative template for learning; not a mandatory tool schema.
review_id: EDUFLOW-THREAT-MODEL-002
architecture_revision: "educational-v1"
scope:
  - course_and_grade_access
  - tenant_admin_export
  - payment_webhook_and_entitlement
  - background_workers_and_object_storage
  - ci_cd_and_audit
assets: ["A-01", "A-02", "A-03", "A-04", "A-05", "A-06", "A-07", "A-08"]
trust_boundaries: ["TB-01", "TB-02", "TB-03", "TB-04", "TB-05", "TB-06", "TB-07", "TB-08", "TB-09", "TB-10"]
important_invariants:
  - "No unauthorized cross-tenant data access"
  - "No role grant without resource authorization"
  - "No export from unverified background job"
  - "No payment entitlement from unverified provider state"
  - "No production deploy from untrusted PR context"
verification_required: ["T-01", "T-02", "T-03", "T-05", "T-06", "T-08", "T-13", "T-14"]
decision: "CONDITIONAL_DESIGN_APPROVAL"
conditions:
  - "Production release blocked until required negative tests pass"
  - "All high-risk boundary assumptions must have evidence"
residual_risks:
  - "External provider compromise"
  - "Cross-service configuration drift"
risk_owner: "fill_in_from_actual_organization"
security_reviewer: "fill_in_from_actual_organization"
expiry_or_next_review: "fill_in_approved_date"
reopen_triggers:
  - "new_sensitive_data_flow"
  - "new_tenant_or_identity_boundary"
  - "new_message_producer_or_storage_provider"
  - "production_security_policy_changed"
```

**This is not an actual approval decision.** In a real project, fill in exact owners, dates, evidence, and scope. Never mark `CLOSED` if critical assumptions/negative tests remain unverified.

### 12.3. Criteria for Closing a Finding

A finding is not marked `FIXED` merely because a ticket or pull request exists. Required:

1. The control is genuinely applied at **the right enforcement point and across all paths**.
2. Evidence from configuration, tests, or runtime matches the reviewed version.
3. Negative tests prove unauthorized cases are blocked.
4. Failure/bypass tests prove permissions do not auto-open when controls fail.
5. An operational owner and policy-drift detection exist.
6. If only mitigated, **residual risk**, scope, exception expiry, and authorized sign-off are recorded.
7. Reopen triggers exist when adding flows, roles, tenants, producers, storage, or changing assumptions.

## 13. Reference Solution: Asset Map and Boundary Map

**View only after attempting on your own.** Another valid answer may group boundaries differently or use different technologies, provided control authority, invariants, and evidence are clearly explained.

### 13.1. Additional Assets to Include

| ID | Reference asset | Location | Why protection is needed |
| --- | --- | --- | --- |
| `A-09` | Permission to publish domain events | Broker ACL and workload identity | Forged producer can emit entitlement-granting events |
| `A-10` | Webhook signing secrets/trust roots | KMS, Billing runtime | Can forge payments if leaked |
| `A-11` | Job ownership and export filters | Primary DB, queue metadata | Determines which data gets exported |
| `A-12` | Search index and permission cache | Search/cache layer | Can leak data whose permissions were revoked |
| `A-13` | Backups/snapshots with learner data | Backup storage | Where data outlives primary copies |
| `A-14` | Release image/artifact digests | Registry, deploy manifests | Enables verifying what actually runs |
| `A-15` | Permission to alter audit retention/policy | Control plane | Hides evidence during abuse |
| `A-16` | Report download bearer URL | API responses, browser, object storage | URL holder can download without going through API |
| `A-17` | Dead-letter queue | Broker/DLQ | Replay or leakage of old messages |
| `A-18` | Break-glass accounts | IAM/Identity | Emergency rights bypassing normal workflows |

**Key takeaway:** a single asset can appear in multiple copies. Marking only the database while overlooking backups, audits, caches, or DLQs leaves leakage paths open.

### 13.2. One Valid Answer Set for the F-xx Table

| Flow | Critical decision |
| --- | --- |
| `F-01` | API verifies identity, then checks `student_id` and resource owner/tenant; never trusts URL ID |
| `F-02` | Instructor holds role and is currently assigned to the exact class; checked before committing grade |
| `F-03` | API creates verified job; worker looks up job/tenant/filters from authoritative source before reading data |
| `F-04` | Billing verifies webhook/provider transaction and reconciles order/tenant/amount before settling |
| `F-05` | Only trusted release workflows with approved artifact digests and policies deploy to production |
| `F-06` | Audit data is scoped; writers cannot modify/delete history; durable write evidence exists |

A single flow often requires **multiple decisions**. For instance, F-03 must also check download URLs and the recipient's current permissions, not just permissions at job creation.

### 13.3. Sample Write-Up for a BOLA Finding

> **R-01 — Instructor accesses grades outside assigned class.**  
> **Assets:** A-01 (grades), A-02 (class–owner relationship).  
> **Boundaries:** TB-01 (client/API) and TB-DATA-01 (principal/resource).  
> **Threat:** holder of a tenant A Instructor token changes `grade_id` to a student in another class.  
> **Root cause:** API checks only the `instructor` role and tenant, not the class assignment.  
> **Impact:** unauthorized disclosure or modification of grades.  
> **Invariant:** only an instructor currently assigned to the student's class may read/update grades for the specific action.  
> **Control:** Course API looks up `grade.class_id` and current membership from authoritative source; default deny; minimal DB role.  
> **Test:** `T-02` must deny with no side effects; also test cross-tenant and revoked sessions.  
> **Evidence:** policy revision, integration tests, trace/audit from test environment, reviewer scope sign-off.

### 13.4. Sample Write-Up for a Broker Finding

> **R-02 — Worker generates cross-tenant report by trusting message.**  
> **Assets:** A-05 export artifact, A-02 tenant ownership, A-07 audit.  
> **Boundaries:** TB-05 producer/broker/consumer and TB-07 worker/storage.  
> **Threat:** a mis-scoped producer emits a message with A's `job_id` but B's `tenant_id`.  
> **Invariant:** worker generates objects only from authorized jobs within valid owner/tenant scope.  
> **Control:** producer identity and broker ACLs; schema/idempotency; consumer queries authoritative job and scope; job/tenant-scoped storage permissions; audit.  
> **Test:** `T-06` creates no file; `T-07` creates no duplicate output; worker cannot read other tenants' objects.  
> **Limitation:** broker ACLs do not replace service-level data/job authorization.

### 13.5. Sample Write-Up for a CI/CD Finding

> **R-04 — Untrusted PR reaches release secrets.**  
> **Assets:** A-04 secrets/signing keys, A-08 deploy rights, and A-14 artifact digest.  
> **Boundary:** TB-09 source/dependency → CI/trusted release.  
> **Threat:** a script in a PR or new dependency executes on a runner holding production deploy tokens.  
> **Invariant:** unreviewed code cannot directly sign or deploy production artifacts.  
> **Control:** separate runners/trust domains, protected release workflows, minimal tokens, secret scoping, artifact digest/provenance.  
> **Test:** `T-13` confirms PR cannot read secrets; wrong-digest deploys or unapproved workflows are blocked.

## 14. Reference Solution: Implementation Prioritization Strategy

### 14.1. Ordering Remediation by Impact and Verifiability

No single strict order fits every system. For the EduFlow scenario, one reasonable priority order is:

1. **Block cross-tenant access and unauthorized role grants** before expanding the user base.
2. **Protect exports**: DB job lookup, least-privileged worker, private bucket, proper URL TTL and scope.
3. **Protect settlement/events**: webhook verification, producer identity, idempotent consumers, state machine.
4. **Lock down CI/CD/production**: keep untrusted code away from release secrets.
5. **Protect sensitive-action audits** via safe schemas, durable evidence, and privilege separation.
6. **Mitigate DoS and failure modes**: quotas, size limits, backpressure, timeouts, and fail-safe defaults.
7. **Review data copies**: backups, logs, caches, DLQs, and temporary files.

Items can proceed in parallel. The review must prove **no release blockers remain**, rather than dumping all risks into a backlog.

### 14.2. Lessons on Partitioning Trust Domains

One team may place `Admin API` and `Course API` in the same network zone yet assign **distinct workload identities**. That can still establish a meaningful privilege boundary.

Another team separates infrastructure per tenant, yet **shares one signing key or control-plane admin**. A shared failure point still remains and must be marked.

You cannot say "we split VPCs so there is no cross-tenant risk": network separation, data separation, identity separation, and admin-privilege separation address **different threat paths**.

## 15. Self-Grading Rubric for Lab Deliverables

Suggested total: **100 points**. Grade based on reasoning and proof, not on picking a particular vendor tool.

| Criterion | Max points | Passing signs |
| --- | ---: | --- |
| **Asset register** | 20 | Concrete assets, owners, CIA, locations, and at least three commonly missed copies/sources |
| **DFD with data flows** | 15 | Actors/processes/data stores and at least four sensitive flows with named edge data |
| **Trust boundary register** | 20 | IDs, source/destination, trust differentials, assumptions, and enforcement owners |
| **Threat scenarios** | 15 | At least eight diverse findings linking asset–boundary–consequence |
| **Control mapping** | 10 | Controls placed at decision points, with fail-safe and least privilege |
| **Verification plan** | 15 | Negative/bypass/fault tests, clear expectations, linked evidence |
| **Decision record** | 5 | Blockers, residual risks, owners, gates, and reopen triggers |

### 15.1. Mistakes That Fail the Exercise Despite High Points

- Failing to mark **the logical boundary between two tenants** and drawing only network boundaries.
- Listing assets as "PostgreSQL" or "Kubernetes" without identifying the valuable data or privileges inside.
- Writing "TLS/WAF present" as evidence of resource-level authorization.
- Treating **internal messages** carrying self-declared tenants/roles as authoritative.
- Lacking **denial**, bypass, or policy-timeout tests for sensitive operations.
- Marking a finding `FIXED` solely because a design exists without execution evidence.
- Not knowing **who can change policies** or disable controls in production.

### 15.2. Challenge Questions During Presentation

1. Why is this an asset rather than just a component?
2. Who controls data on both sides of each boundary?
3. Which boundaries are **logical** rather than network boundaries?
4. If the gateway is bypassed, what layer still protects data ownership?
5. If the broker redelivers a message or a forged producer publishes, what does the consumer do?
6. If a worker is compromised, can its service account read every bucket?
7. Is there any way to write an export without durable audit evidence?
8. Does the build path allow PR code to use production secrets?
9. Which assumptions are still `UNKNOWN` and who will verify them?
10. What triggers reopening the review after approval?

## 16. Lab Acceptance Checklist

- [ ] Business goals and system scope are described.
- [ ] Inventory includes at least **12 assets**; each has an owner and specific protection value.
- [ ] C/I/A, sensitivity, data-copy locations, and blast radius are evaluated.
- [ ] DFD includes all actors, processes, data stores, and at least four sensitive flows.
- [ ] External, service-to-service, async, data/tenant, CI/CD, and control-plane boundaries are marked.
- [ ] Each boundary has trust assumptions and a control-enforcement owner.
- [ ] Client/message `tenant_id`, `user_id`, `role`, or headers are never trusted unverified.
- [ ] At least eight diverse threat scenarios are identified, not repeating a single attack pattern.
- [ ] Controls address concrete threat paths and enforce at authoritative points.
- [ ] Least privilege is evaluated for users, service accounts, workers, audit, CI, and admins.
- [ ] Default deny/fail-safe behavior is specified for missing identity, owner, policy, or evidence.
- [ ] Defense in depth achieves genuine layer independence, not just layer counting.
- [ ] At least eight negative/fault/bypass tests exist with clear expected outcomes.
- [ ] Evidence or `TO_VERIFY` list is assigned to owners and release gates.
- [ ] Findings have accurate IDs, risk levels, owners, mitigations, residual risks, and statuses.
- [ ] Design approval and production release approval are clearly separated.
- [ ] Reopen triggers exist for new data, roles, tenants, producers, dependencies, or storage.
- [ ] Dossier contains no real customer data, keys, tokens, or secrets.

## 17. Extension Exercises for Learners Who Finish Early

### 17.1. Change 1 — Adding an AI Assistant

EduFlow wants to send submission excerpts to an external AI provider to suggest feedback. Add:

- Assets: submission content, learner info, prompts, responses, data-usage rights.
- Boundary: Application/tenant data → external provider with its own policy.
- Trust assumptions: which data is sent, legal/authorization basis, retention, provider permissions, endpoints, and keys.
- Controls: data minimization, tenant-scoped authorization, prompt/context leakage prevention, audit, and failure mode on provider timeout.
- Tests: tenant A learner cannot inject tenant B content into prompts; logs/provider requests contain no out-of-scope data.

### 17.2. Change 2 — Standby Region Recovery

EduFlow adds a standby region running Export Worker and Object Storage. Add:

- Assets: report replicas, regional keys, IAM config, data residency locations.
- Boundary: primary region → standby region, identity/policy replication.
- Trust assumptions: equivalent authorization, retention, object ownership, and protected routes.
- Controls: verified replication, least privilege, policy parity, artifact digest checks, and runbooks.
- Tests: failover does not make buckets public, expose credentials, or allow cross-tenant exports.

### 17.3. Change 3 — Partner Admin Dashboard

EduFlow opens a portal for integration partners to view learning analytics **only for authorized tenants**. Add the partner actor, API client credentials, scopes, and assets. Identify the new boundaries between **partner → gateway → dashboard → DB/analytics**, plus negative tests ensuring a partner cannot read another tenant by changing a query parameter.

Every change must update the **asset register, DFD, boundary register, threat scenarios, and verification plan**. Merely updating an arrow in a diagram without adjusting permissions and evidence leaves the review incomplete.

## Conclusion

**Marking assets and trust boundaries** is the foundational practice before deciding where to place authentication, authorization, encryption, auditing, sandboxes, or network policies. Assets answer **"what needs protecting?"**; trust boundaries answer **"where does data or privilege cross from an insufficiently trusted domain into one that can produce side effects?"**. For EduFlow, critical boundaries lie not only at the Internet Gateway, but also in **tenant/resource permissions, payment webhooks, broker/workers, object storage, audit, CI/CD, and the control plane**. A useful diagram must lead to specific threat scenarios, owned controls, and negative tests proving **no silent permission grants, no trusting self-asserted data, and no fail-open behavior when evidence is missing**. That is how secure design principles are put into practice before implementation.

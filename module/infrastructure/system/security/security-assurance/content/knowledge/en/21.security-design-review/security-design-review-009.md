# Threat Model Review: Evaluating Threat Models in Security Design Review

## 1. Why Must Threat Models Be Reviewed?

An invoicing SaaS platform allows users to log in, view invoices, and request data exports. The engineering team drew a Data Flow Diagram (DFD), ran STRIDE, and listed ten threats. The report was marked *Done*. Later, the application added a background worker authorized to read all tenants' data, download links hosted in object storage, and an analytics system receiving copies of sensitive records. The threat model was never updated.

On paper, the threat count remained ten; in reality, the system gained multiple new attack paths. An assessor who merely counts rows in a threat register could falsely conclude threat modeling was complete.

**Threat model review** is a structured evaluation of the **accuracy, risk-proportional completeness, freshness, and verifiability** of a threat model for a specific system or architectural change. Reviewing does not merely polish wording—it verifies whether the model accurately captures assets, actors, trust boundaries, data flows, attacker capabilities, harm scenarios, and real-world controls.

Within the **SECURITY_SECURITY_ASSURANCE** module, the goal is **evidence-based evaluation** proving designs and systems satisfy security objectives. Therefore, threat model review connects:

**Business objectives → assets → architecture & flows → attacker capabilities → threat scenarios → security requirements → controls → tests & evidence → findings → residual risk → reassessment.**

> A strong threat model is not a map of every imaginable attack; it is a model with clear scope, assumptions, and limits sufficient to support critical security decisions in a specific context.

### Opening Question

If a reviewer asks: "Could Tenant A's invoice export worker be abused to extract Tenant B data via job replay or a forged tenant ID?", the threat model should pinpoint **the interaction path, the trust origin of tenant context, worker privileges, the threat scenario, mitigating controls, and verification evidence**. Answering "the API already requires MFA" does not directly address that risk.

## 2. How Do Threat Modeling and Threat Model Review Differ?

| Activity | Question | Artifacts and Outputs |
| --- | --- | --- |
| **Threat modeling** | What needs protection, what can attackers do, along which paths, and how should we treat it? | Diagrams, asset registers, threat scenarios, mitigations, risks. |
| **Threat model review** | Does the model reflect the real system, miss anything material, and ground its reasoning and controls? | Review findings, coverage assessment, required changes, verification plan. |
| **Security design review** | Does the overall design satisfy security requirements and risks within scope? | Decisions, architecture/control findings, approval conditions. |
| **Secure code/config review** | Are intended controls realized accurately in code/IaC/configs? | Implementation defects and evidence. |
| **Penetration testing** | Can attack paths within test scope be practically exploited? | Test observations, impact, remediation/retests. |
| **Risk assessment** | What are likelihood, impact, existing controls, and residual risk per methodology? | Risk ratings, owners, treatment/acceptance. |
| **Control assessment/audit** | Is a control designed and operated effectively within scope/period? | Design/operating effectiveness and evidence. |

These activities complement each other. A threat model is not a vulnerability scan; a passing scan does not prove absence of threat scenarios. Nor should reviewers demand a working exploit PoC for every threat model item: for design assumptions, evidence can consist of diagrams, data contracts, policies, and verification plans.

### Hypothesis-Testing Review Style

A threat model often rests on hypotheses: "Service A cannot call Service B," "tenant ID comes solely from a verified principal," "signed URLs stop working after revocation." Reviewers must distinguish tested hypotheses, hypotheses awaiting verification, and statements already disproven by evidence.

## 3. Objectives and Outputs of a Review Cycle

A review cycle should clarify seven question areas:

1. **Scope:** are the system, release, environments, users, workloads, and dependencies accurately described?
2. **Assets:** are assets/data and consequences of disclosure, tampering, loss, or disruption identified?
3. **Flows/boundaries:** which boundaries do primary flows—especially async/admin/export/backup/vendor—cross?
4. **Threats:** are attacker goals/capabilities and abuse cases realistic and traceable to components/flows?
5. **Risk:** is prioritization grounded in impact, exposure, and existing controls rather than guesswork?
6. **Controls/verification:** are mitigations placed at the right points with owners and verification criteria?
7. **Lifecycle:** are findings, exceptions, assumptions, and model-update triggers clear?

### Minimum Output Set

- **Review scope/version:** system, components, design revision, build/release, environment, and review date.
- **Coverage map:** assets, actors, trust boundaries, flows, external dependencies, and omissions.
- **Refined threat/risk register:** scenarios, attack paths, preconditions, impacted objectives, priorities.
- **Controls/requirements mapping:** preventive, detective, responsive, and recovery controls where relevant.
- **Findings:** missing threats, unverified assumptions, unsuitable controls, evidence gaps.
- **Verification plan:** test cases, expected outcomes, methods, evidence sources, and owners.
- **Decision:** reviewed/conditional/rework/pending evidence, risk owner, and conditions.
- **Reassessment triggers:** changes to data, trust, identities, flows, code, incidents, or technologies.

**A "Reviewed" status never equals "No risk."** Reviewers must state confidence levels, scope, and unassessed areas.

## 4. When Must a Threat Model Be Reviewed?

Threat models must be reviewed upon **risk changes** and key delivery milestones; fixed calendars can supplement but not replace triggers.

### Common Triggers

| Trigger | Why Re-Review Is Needed |
| --- | --- |
| Designing a new system, feature, or API. | Introduces new assets, flows, actors, and attack surface. |
| Adding async workers, queues, event buses, schedulers, or data exports. | Adds trust boundaries, replay risks, service privileges, and data persistence. |
| Changing authentication, federation, authorization, or tenant models. | Alters identity trust and privilege-escalation potential. |
| Adding vendors, SDKs, webhooks, AI/analytics, or data recipients. | Introduces external data recipients or processing purposes. |
| Moving cloud accounts/regions, Kubernetes, storage, or network topologies. | Alters blast radius, control planes, and shared responsibilities. |
| Changing encryption/key management, secrets, or CI/CD trust chains. | Alters key trust, deployment authority, and common failure points. |
| Discovering incidents, pentest findings, audit failures, or anomalies. | Past assumptions may fail or new attack paths emerge. |
| Changing data classifications, customer tiers, traffic, or RTO/RPO. | Changes business impact and prioritization criteria. |
| Dependency/third-party end-of-life or policy/standard updates. | Changes vulnerability exposure and control operability. |

### Review Scope by Change Magnitude

- **Initial review:** inspect full system context, boundaries, and primary flows.
- **Focused change review:** examine the delta while tracing **impact propagation** to downstreams and controls.
- **Periodic reassessment:** verify freshness, drift, open risks, incidents, and assumptions.
- **Post-incident review:** analyze real attacker paths, detective/control failures, and recurrence prevention.

A focused review does not mean looking only at the single edited component. Adding one queue message can reshape authorization across workers, object storage, auditing, and downstream consumers.

## 5. Required Inputs Before Reviewing

Reviewers need not wait for flawless documentation, yet must **know which evidence exists and where unknowns lie**.

| Input | Recommended Content | How Review Uses It |
| --- | --- | --- |
| **Business context/impact** | Workflows, users, service criticality, incident consequences. | Prioritizes assets and threats by real impact. |
| **System context** | External actors, vendors, entry points, environments. | Defines scope and cross-org trust. |
| **DFD/data lineage** | Processes, data stores, data flows, recipients, annotations. | Identifies where data processes and boundaries sit. |
| **Deployment/network view** | Cloud accounts, clusters, regions, ingress/egress. | Checks exposure and lateral movement paths. |
| **Identity/access model** | IdPs, roles, policies, service accounts, admin paths. | Analyzes spoofing, privilege escalation, confused deputy. |
| **Data classification/privacy** | Data categories, purposes, retention, owners, transfers. | Evaluates impact and disclosure threats. |
| **Architecture decisions** | ADRs, options, assumptions, and trade-offs. | Verifies decisions rest on accurate threats. |
| **Existing threat register** | Scenarios, severities, controls, statuses, owners. | Reviews completeness and technical fidelity. |
| **Controls/test evidence** | Code, IaC, configs, prior tests, runtime observations. | Prevents confusing "planned mitigations" with implemented controls. |
| **Incident/pentest/audit findings** | Past issues, root causes, remediation, open exceptions. | Challenges assumptions and expands threat coverage. |
| **Operational design** | Logging, incidents, backups, DR, rollouts, rollbacks. | Inspects detect/respond/recover and failure modes. |

### Preflight: Checking Consistency

If a DFD states "worker calls only the invoice API" while IaC permits direct worker-to-database connections, log the contradiction and clarify. Never trust a signed diagram over runtime reality.

## 6. Defining Scope, Assumptions, and Exclusions

Scope must specify:

1. Business capabilities and protected resources.
2. System components and runtime/service versions.
3. Users, administrators, external systems, and workload principals.
4. Environments/regions/tenants, especially production and support.
5. Data classes, stores, event streams, and copies.
6. Trust boundaries and internet/internal/vendor paths.
7. Threat actors and assumed attacker capabilities.
8. Review timing/period and change conditions.
9. Exclusions, rationale, approvers, expirations, or owners if risk-bearing.

### Statement Classification

- **Fact verified:** e.g., live policy inspected at time T confirms bucket is private.
- **Design intent:** documentation mandates private bucket, runtime unverified yet.
- **Assumption:** e.g., vendor sends signed webhooks; not all clients checked yet.
- **Unknown/evidence gap:** unclear which sources can invoke the worker directly.
- **Excluded:** outside stated scope; does not mean risks vanish.

### Even a Narrow Scope Must Be Honest

Reviewing API authentication supports conclusions only about the examined API and identity paths. It does not prove backup encryption, cloud admin access, or cross-tenant data flows are safe. Name the exact scope inside conclusions to avoid exaggeration.

## 7. Are Assets and Security Objectives Adequately Identified?

Threat model reviews ask not only "can an attacker steal a password?" but **which assets matter and how they can be harmed**.

### Asset Categories

| Asset | Properties to Protect | Failure Example |
| --- | --- | --- |
| **Business data** | Confidentiality, integrity, availability. | Tenant B invoice read by Tenant A. |
| **Identity/credentials** | Authenticity, confidentiality, lifecycle. | Stolen session, workload key, or recovery token. |
| **Transactions** | Integrity, non-repudiation/accountability when needed. | Corrupted payment state due to replay. |
| **Availability** | Capacity, continuity, recoverability. | Queue backlog halts invoice exports. |
| **Security policy/config** | Integrity, authorized changes, auditing. | IAM policy widened or logging disabled. |
| **Cryptographic keys** | Confidentiality, authorized use, recovery. | KMS grant abused or lost key blocks backup restore. |
| **Build artifacts/pipeline** | Integrity, provenance, trusted deployment. | Compromised runner pushes malicious image. |
| **Personal data/metadata** | Privacy, confidentiality, purpose limitation. | Analytics events collect out-of-purpose data. |
| **Evidence/logs** | Integrity, completeness, confidentiality. | Attacker deletes audit trails to hide tracks. |

### Reviewing Business Impact

Ask who is impacted, data volume/tenant reach, recoverability, and fraud, disruption, compliance, or reputational effects. Avoid rating every data store High merely because a database exists; equally, never assume public metadata is harmless if linkable to identities/activities.

## 8. Actors and Attacker Capabilities: Is the Threat Model Realistic?

A threat model listing only "external hacker" overlooks major attack avenues.

### Roles to Distinguish

- **Legitimate external user:** holds a valid account yet attempts accessing unauthorized resources.
- **Malicious tenant admin:** holds privileges inside a tenant without platform-wide rights.
- **Compromised user/device:** attacker controls a session, token, or endpoint.
- **Compromised workload:** worker/pod/service principal holding internal privileges.
- **Insider/support/admin misuse:** highly privileged personnel or operational errors.
- **Supply-chain attacker:** compromises dependencies, build scripts, CI runners, or artifacts.
- **Malicious/compromised vendor:** connected partner API or third-party service.
- **Unauthenticated external attacker:** holds no credentials yet reaches public ingress.

### Capabilities Must Be Concrete

For instance, a Tenant A attacker knows B's invoice ID, holds A's valid bearer token, can alter HTTP parameters, and can submit job requests, yet **is not assumed to hold database root privileges** unless the scenario models a compromised DB principal. For workload compromise scenarios, assume differently: the attacker controls a pod and exercises its assigned workload identity.

### Reviewers Must Spot Two Extremes

1. **Underpowered attacker:** "cannot send malformed requests" despite a public API; threats dismissed wrongly.
2. **Omnipotent attacker:** "already has root everywhere" makes every risk critical and offers zero guidance on selecting controls.

Attacker capabilities must connect **entry points, preconditions, exploitation effort, trust boundaries, goals, and security impacts**.

## 9. DFDs and Data Flows: Verifying Map Accuracy

DFDs typically contain **external entities, processes, data stores, and data flows**. Reviewers trace paths from source to sink, rather than counting boxes.

### Multi-Tenant SaaS Example

~~~mermaid
flowchart LR
    U["Customer browser / mobile"] -->|"TLS: auth and actions"| G["Public API gateway"]
    IDP["Customer IdP"] -->|"Federation assertions"| G
    subgraph App["Application trust zone"]
      G --> API["Invoice API"]
      API --> AUTH["Authorization policy"]
      API -->|"Create job"| Q[("Message broker")]
      Q --> W["Export worker"]
    end
    subgraph Data["Restricted data zone"]
      API --> DB[("Shared tenant database")]
      W --> DB
      W --> OBJ[("Private object storage")]
    end
    U -->|"Download request"| DL["Download service"]
    DL --> OBJ
    API --> ANALYTICS["Analytics pipeline"]
    W --> LOG[("Audit and operational logs")]
    API --> LOG
    V["Email / delivery vendor"] <-->|"Limited data"| API
~~~

### Commonly Forgotten Flows

- Background jobs, retries, queue replays, and dead-letter queues.
- Exports/downloads, signed URLs/CDNs, caches, search indexes, analytics, and logs.
- Database replicas, backups, snapshots, and disaster recovery.
- Control-plane/admin APIs, support tools, audit collectors.
- CI/CD pipelines, artifact registries, secret retrievals, and deployments.
- Partner APIs, webhooks, payment providers, and third-party storage.
- Error paths, timeouts/fallbacks, imports/migrations, and bulk operations.
- Service-to-service traffic, cross-region replication, and egress.

### Reviewing the Flow Contract

Each material flow should specify:

**Flow ID, producer, consumer, data class, purpose, principal/identity, authentication mechanism, authorization point, transport/storage, integrity/replay handling, retention, owner, monitoring, and policy/evidence refs.**

Not every DFD needs to display all these fields inline; link a **flow register** to keep diagrams readable.

## 10. Trust Boundaries: Checking Where Trust Actually Shifts

**Trust boundaries** need not align with VPCs, subnets, or firewalls. They mark where assumptions regarding **data origin, privileges, identity, ownership, tenant, or control authority** change.

| Boundary | Questions Reviewers Must Ask |
| --- | --- |
| **Browser → API** | Are inputs trusted as verified identity/tenant? Where do AuthN/AuthZ happen? |
| **Customer IdP → SaaS RP** | Are issuer/subject/tenant mappings, audience, state/nonce/PKCE sound? |
| **API → queue** | Who can produce; are messages protected against spoofing/replay? |
| **Queue → worker** | Does the worker verify jobs and tenant context or blindly trust payloads? |
| **Worker → DB** | Is the workload identity overprivileged; is data scoping enforced? |
| **Download → storage/CDN** | Is anonymous/public/capability access possible out of scope? |
| **Production → analytics** | Is PII transferred outside purpose or retention bounds? |
| **Cloud account → another account** | Trust policies, cross-account roles, key grants, and auditing? |
| **CI/CD → production** | Who can sign artifacts, deploy, edit policies/secrets? |
| **Vendor → internal system** | Signatures, retries/replays, data transfers, downstream accountability? |

**"Internal = trusted"** is an assumption requiring justification, not an answer. If an attacker captures a service identity or compromises a pod, lateral movement and confused deputy risks must be evaluated.

### Signs of Missing Trust Boundaries

An arrow straight from browser to database with no control specified; multiple tenants sharing cache keys; an internal API failing to authenticate callers; queue messages carrying client-supplied `tenantId`; a third-party data processor drawn as an internal module.

## 11. STRIDE: Checking Proper Application

**STRIDE** prompts threat categories: Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege. It guides questioning across components/flows/trust boundaries. Never turn STRIDE into a mechanical "fill all six cells everywhere" exercise.

| Category | Review Question | SaaS Example |
| --- | --- | --- |
| **Spoofing** | Can an actor/workload/issuer be impersonated? | Wrong-issuer token accepted. |
| **Tampering** | Can messages/configs/data be altered unlawfully? | Queue job swaps tenant context. |
| **Repudiation** | Is it hard to prove who acted within scope? | Unable to link export to user/job. |
| **Information Disclosure** | Can data escape permissions/purpose? | Signed URL exposes File B. |
| **Denial of Service** | Can critical resources be exhausted/halted? | Export queue flooded, worker starvation. |
| **Elevation of Privilege** | Can privileges escalate or enforcement be bypassed? | Wildcard service account abused as confused deputy. |

### How to Review STRIDE

1. Walk every flow and boundary, examining categories **meaningful** to that component type.
2. Write concrete scenarios: who, does what, via which path, affecting which asset, with what impact.
3. Record prerequisites and existing controls; never copy-paste just "Spoofing" as a finding.
4. Look for multi-category attack paths.
5. Document non-applicable threats with rationale—avoid both baseless "n/a" marks and forcing all 6 everywhere.

### Complementary Methods

- **Abuse/misuse cases:** abusing business workflows and legitimate privileges.
- **Attack trees/path analysis:** multi-step paths to achieve attacker objectives.
- **LINDDUN:** surfaces privacy threats when data/purpose/identity need assessment.
- **Kill-chain/ATT&CK-inspired thinking:** examines post-compromise, lateral movement, and detection.
- **Risk workshops:** operators/customers clarify impact and exploitation prerequisites.

Methods spark better questions; **they do not serve as proof of verified controls**.

## 12. What Does a Sufficiently Complete Threat Scenario Look Like?

A verifiable scenario should include:

1. **Threat ID and asset/flow IDs.**
2. **Attacker goal:** intended harm.
3. **Attacker capabilities/starting position.**
4. **Preconditions:** prerequisites before exploitation.
5. **Entry point/trust boundary.**
6. **Attack steps:** plausible action sequence.
7. **Security property violated:** confidentiality/integrity/availability/authenticity/accountability/privacy.
8. **Affected scope/impact:** resources, tenants, data, business harm.
9. **Existing/proposed controls and evidence state.**
10. **Residual risk, owner, treatment, and tests.**

### Weak Example

"Attacker can steal invoices." — Lacks actor, flow, preconditions, impact, mitigations, and tests.

### Stronger Example

**TH-EXP-03: Cross-tenant export via worker confused deputy.** Attacker holds a Viewer account in Tenant A, knows an invoice ID belonging to Tenant B, and submits an export request with arbitrary object IDs. The API checks only job-creation permission within Tenant A and emits a message carrying client-supplied `tenantId`. The worker uses a DB role reading all tenants, trusts the message context, and writes the export file. The attacker fetches the job link and downloads Invoice B.

**Impact:** cross-tenant Confidential data disclosure. **Boundary:** `browser→API→queue→worker→DB→storage`. **Controls to check:** server-owned jobs, principal/resource authorization, worker least privilege, download authorization. **Tests:** forged tenant/object IDs, queue replays, wrong-principal downloads, effective DB grants. **Evidence:** observed outcomes and release-matched policies.

## 13. Attack Paths and Connecting Threats

A threat often chains multiple preconditions. Reviewing STRIDE boxes in isolation can miss combined attacks.

~~~mermaid
flowchart TD
    GOAL["Goal: obtain another tenant's invoice"] --> A["Acquire legitimate tenant A account"]
    A --> B["Discover/guess tenant B object ID"]
    B --> C["Invoke export API with foreign object"]
    C --> D{"Object-level authorization enforced?"}
    D -- "Yes" --> BLOCK["Attack path blocked at API"]
    D -- "No" --> E["Queue job with untrusted tenant context"]
    E --> F{"Worker verifies job owner and scope?"}
    F -- "Yes" --> BLOCK2["Attack path blocked at worker"]
    F -- "No" --> G["Worker reads cross-tenant DB rows"]
    G --> H{"Download authorized for same actor/resource?"}
    H -- "Yes" --> BLOCK3["Attack path blocked at download"]
    H -- "No" --> IMPACT["Confidential data disclosure"]
~~~

### Secondary Paths Reviewers Must Check

- Can worker callbacks be invoked directly bypassing the API?
- Can an attacker spoof a high-privilege producer on the message broker?
- Can output files be read via cloud storage permissions bypassing the download service?
- Does the queue DLQ hold sensitive payloads readable by another team?
- If one control fails while others stand, what is the resulting outcome?
- Are controls genuinely independent or coupled to one shared principal/policy?

### What Must Never Be Inferred from an Attack Tree

Three "block" diamonds on a diagram do not prove all three are effectively deployed. A **planned control** must never reduce current residual risk before evidence exists.

## 14. Checking the Logic of Risk Scoring

A threat scenario can be feasible yet vary hugely in impact by data sensitivity, customer type, and blast radius. Reviewers must examine **likelihood/impact definitions, scoring methods, assumptions, and evidence quality**.

| Dimension | Questions |
| --- | --- |
| **Exposure/reachability** | Is the entry point public? Needs an account or network position? |
| **Exploitability** | Which preconditions, skills, and resources are needed? |
| **Privileges required** | What access does the attacker start with, and can they escalate? |
| **Asset sensitivity** | Which data/assets, and what is lost? |
| **Blast radius** | One tenant, whole platform, one region, or control plane? |
| **Detectability/response** | Are events, alerts, containment, and rollbacks in place? |
| **Control effectiveness** | Are controls implemented, tested, and maintained? |
| **Uncertainty** | What remains unknown or unobserved? |

### Inherent, Current Residual, and Target Residual

- **Inherent risk:** pre-control risk as defined by the organization.
- **Current residual risk:** risk given controls **actually operating right now**.
- **Target residual risk:** expected level post-remediation and verification.

### Never Use Scores to Conceal Critical Failures

A "3 × 4 = 12" risk matrix means something only with clear likelihood/impact rubrics and evidence. If cross-tenant access is confirmed, listing many unrelated controls or subjectively lowering numbers does not erase the finding. Risk acceptance follows proper authority—never a reviewer self-approving a mandatory defect.

## 15. Inspecting Assumptions and Contradictory Evidence

A credible model separates **verified facts from assumed truths**.

### Illustrative Assumption Register

| ID | Assumption | Verification Method | Status Without Evidence |
| --- | --- | --- | --- |
| A-01 | Worker cannot connect directly from public ingress. | Effective routes/firewalls and direct-path tests. | UNKNOWN |
| A-02 | Tenant context derives from verified principal. | Code reviews, negative spoof tests, traces. | UNKNOWN |
| A-03 | Queue accepts only approved producers. | Broker ACLs, effective IAM, denied-publish tests. | UNKNOWN |
| A-04 | Download links expire and enforce owners. | Real storage policies, wrong-principal/expired tests. | UNKNOWN |
| A-05 | Analytics events exclude PII outside allowlist. | Schema/data-sample tests, consumer reviews. | UNKNOWN |
| A-06 | Audit collector captures all privileged actions. | Source inventory, ingestion health, controlled event tests. | UNKNOWN |

### Reviewers Must Hunt for Contradictions

If the architecture claims database roles are scoped while live grants permit reading every schema, document the contradicting evidence. If the threat model claims download links cannot be shared while files rely on unbound bearer pre-signed URLs, challenge the claim against **actual capability-URL semantics**.

### Traceability

Every material assumption needs an owner, verification deadline, evidence reference, and reassessment trigger. "Unknown" does not automatically mean a confirmed vulnerability; it is an **assurance argument gap** requiring resolution.

## 16. From Threats to Verifiable Security Requirements

A threat model can spot real risks yet omit **security requirements**, leaving the design with no acceptance criteria.

| Threat | Concrete Requirement | Candidate Controls | How to Prove |
| --- | --- | --- | --- |
| Token from wrong IdP accepted. | Only valid issuers/audiences/transactions create principals. | OIDC/SAML validation, trust registry. | Wrong issuer/audience/state negative tests. |
| User A views Invoice B. | All READ/EXPORT paths enforce object/tenant authorization. | Service/resource policy, scoped queries. | Cross-tenant negative tests across all data paths. |
| Worker reads out-of-job data. | Worker handles only server-owned jobs with matching grants. | Job integrity, scoped workload IAM. | Forged/replayed job and denied DB access tests. |
| Storage leaks files. | Export files private; downloads enforce permissions/expiry. | Storage IAM, authorized downloads, expiration. | Anonymous/wrong-principal/expired tests. |
| CI runner compromised. | Build principals hold no production rights outside job. | Ephemeral identities, separated deploy creds. | Effective permissions, artifact provenance tests. |
| Logs deleted. | Critical audit events captured and protected per policy. | Central logging, source health, restricted delete. | Disable-source simulation, access/retention reviews. |
| Backups unrecoverable. | Backups, keys, and DR runbooks support recovery targets. | Isolated backups, KMS recovery, restore drills. | Integrity reconciliation, measured RTO/RPO. |

### Requirement Formula

**[Principal] + [action] + [resource/scope] + [context/condition] + [expected allow/deny/response] + [verification]**.

Example **REQ-AUTHZ-07:** For invoice READ/EXPORT requests across API, worker, and download service in production, only principals authorized for the **server-verified object and tenant** may retrieve data. `tenantId` fields from browser/queue payloads grant zero authority. Cross-tenant attempts must be denied without disclosing data.

Reviewers must verify requirements carry **testable outcomes**, not merely "the app must use strong authorization."

## 17. Reviewing Control Placement and Complete Mediation

Effective controls sit where they can prevent or detect threats in the model. An API gateway defending public ingress is insufficient if internal services or background workers bypass straight to the database.

### Placement Questions

1. Can attackers reach the asset along a path skipping the control?
2. Does the control decide using trusted data or user-controlled claims?
3. Are permission checks placed across **all critical resource/action paths**?
4. When requests transition from synchronous to asynchronous, do contexts and decisions stay valid?
5. Do controls enforce minimum scope rather than using one omnipotent account?
6. Does control failure default to allowing access?
7. Are bypasses, drift, or silent failures detected?

### Defense-in-Depth Layering

| Layer | Control Example | Limitations |
| --- | --- | --- |
| Gateway | AuthN, generic routing, rate limits. | Often unaware of object ownership. |
| Application | Role/resource/tenant authorization. | Bypassable via workers, queries, or direct routes. |
| Data access | Tenant-scoped repositories, RLS where suited. | Shared privileged accounts can bypass policy. |
| Workload/platform | Least-privilege IAM, network boundaries. | Does not replace business authorization. |
| Download/storage | Private buckets, scoped download access. | Bearer links may survive user revocation. |
| Detection | Audits, anomaly alerts, collector health. | Does not prevent data disclosure already occurred. |

Reviewers must examine whether layers are **independent** or share a single principal/policy common failure point. Counting three tools does not prove three independent defense layers.

## 18. Reviewing Authentication, Identity, and Authorization Threats

Core questions:

- Are all login paths, recovery, support, admin, API, service, and machine identities included?
- Can IdP trust registries, issuers, subjects, audiences, or role mappings cross boundaries wrongly?
- Can a valid token be reused against the wrong API, tenant, or purpose?
- Are authenticator enrollment/recovery flows weaker than primary login?
- Do sessions/tokens/caches retain permissions after role/account revocation?
- Are workload credentials long-lived, shared, logged, or carrying wildcard grants?
- Is authentication distinguished from **resource/action** authorization?
- Are positive, negative, and failure-mode tests defined?

### Identity Boundary Review Example

Two tenants use separate IdPs yet share email `user@example.invalid`. The application keys globally by email and merges accounts. The threat is **account confusion/cross-tenant session binding**. Tests must exercise identical emails with **different issuers and subjects**, rather than merely testing login success per tenant.

### Root Causes Often Sit Outside AuthN

A backend service holds a valid mTLS certificate yet acts as a **confused deputy** reading another tenant's data. Reviewers must separate **peer authentication** (which may PASS) from **business authorization** (which may FAIL).

## 19. Reviewing Data Threats, Privacy, and the Data Lifecycle

Data threat reviews must follow **copies, transformations, and recipients**, not only the primary database.

### Data Lifecycle Questions

1. Where does data enter, and are classification and validation present?
2. What do primary stores, caches, search indexes, queues, analytics, logs, and backups hold?
3. Where does data leave via exports, CDNs, emails, vendors, APIs, metrics, or debug dumps?
4. Who can read/modify/delete each copy? Are separate policies applied to support/admin?
5. Do encryption at rest/in transit/key usage align with threats?
6. How are retention, deletion, data subject requests, and recovery copies handled?
7. Does data cross regions or third parties outside requirements?
8. Are there undocumented secondary paths such as DLQs, debug traces, or ETL jobs?

### Distinguishing Security from Privacy

Confidentiality controls guard against unauthorized access; privacy reviews also examine **purpose, minimization, data linkage, consent/legal authority where applicable, retention, and exercising rights**. An encrypted data pipeline with strict IAM can still process data beyond its authorized purpose.

### A LINDDUN-Oriented Scenario

An analytics pipeline ingests emails, invoice histories, and device identifiers to compute aggregates. Even without a public API breach, the data can enable **linkability** across identities or exceed purpose. Reviewers should require field allowlists, recipient/retention maps, access policies, and event schema tests. Do not presume specific statutory obligations apply without confirming jurisdiction/applicability.

## 20. Reviewing Cloud, Network, and Container Threats

Cloud architectures introduce **control-plane identities, regions, managed service boundaries, IAM policies, storage permissions, and ephemeral workloads**.

| Component | Threats Reviewers Must Examine | Evidence / Tests |
| --- | --- | --- |
| Cloud account/project | Shared admins or cross-account trust widening blast radius. | IAM trust graphs, effective privileges, denied-use tests. |
| Public ingress | Admin paths or alternate origins bypassing WAF/gateways. | Route inventories, direct-path negative tests. |
| VPC/VNet/egress | Lateral movement, metadata endpoint misuse, unrestricted egress. | Flow graphs, effective network policies, canary tests. |
| Kubernetes API | Broad cluster-admin rights, unaudited edits. | RBAC, auth audits, restricted admin paths. |
| Pods/service accounts | Stolen workload identities, namespace assumptions. | Service account grants, network policies, token handling. |
| Container images | Dependency compromise or tampered artifacts. | Provenance, signing/verification, scans, deployment gates. |
| Storage/buckets | Public access, backup/snapshot leaks. | Effective policies, anonymous/wrong-principal tests. |
| KMS/secrets | Key-admin and data-access overlap; secrets leaked via CI/logs. | Key grants, denied-decrypt tests, rotation evidence. |
| Observability | Logs holding secrets or attackers disabling collectors. | Source inventories, health checks, log access reviews. |

### Namespaces Are Not Absolute Isolation

If a threat model treats Kubernetes namespaces as hard tenant boundaries, reviewers must inspect **nodes, cluster admins, network policies, service accounts, volumes, and the shared control plane**. Depending on threats and contracts, stronger isolation like dedicated clusters/accounts or additional controls may be necessary.

### Shared Responsibility

Never substitute "the provider handles security" for concrete control mappings. Providers manage physical infrastructure or managed-service layers; customers must configure identity, networking, data, workloads, and observability. Provider evidence must align with the exact **service, scope, region, and timeframe**, while customer configurations require separate verification.

## 21. Reviewing Supply-Chain and Deployment Trust Models

An attacker needs no public API path if they can alter deployed artifacts or steal deployment credentials.

### Typical Attack Path

1. A malicious dependency runs code during a CI build.
2. The CI runner holds environment credentials authorized to deploy and read production secrets.
3. The attacker steals credentials or tampers with build artifacts.
4. The artifact pushes to a registry, and production skips provenance/signature checks.
5. The malicious workload runs with access to customer data.

### Review Checklist

- Repository branches/tags, protected changes, code reviews, and ownership.
- CI runner isolation/ephemerality and access to secrets/networks.
- Dependency provenance, pinning, SBOMs, and vulnerability management.
- Artifact signing, provenance verification, and signing-key custody.
- Separation of build and deploy authorities; production change approvals.
- IaC/policy-as-code, drift detection, rollbacks.
- External registries, packages, build plugins, and vendor integrations.
- End-to-end trace from source commit → build → image digest → deployment → runtime.

**"Pipeline runs SAST"** proves only one control layer; it does not prove workflows prevent spoofed artifact publishing or runners lack excessive privileges.

## 22. Reviewing Encryption, Secrets, and Key Dependency Threats

Where data protection controls exist, threat model reviews must ask **who can decrypt, sign, rotate, disable, and recover keys**.

| Threat | Review Questions |
| --- | --- |
| Secret leaked | Are secrets in CI, images, env, logs, backups, and support tools? |
| Key misuse | Which identities hold Decrypt/Sign/GenerateDataKey; are admins/data separated? |
| Ciphertext disclosure | Does encryption cover databases, snapshots, exports, analytics, and transit? |
| Token/signature compromise | Are signing keys protected, audited, versioned/rotated, with incident response? |
| Destructive key loss | Can old backups still restore using required key versions? |
| Insecure fallback | Do KMS timeouts trigger plaintext storage or bypasses? |
| Misplaced trust | Do mTLS keys/certs match identity/authorization boundaries? |

### Security vs. Availability

A tightly locked-down key unable to restore backups breaks availability objectives. Reviewers should assess **cryptographic dependencies along recovery paths**, not merely encryption flags or cipher names.

## 23. Reviewing Event-Driven/Async Threats and Transaction States

Async architectures introduce distinct threat scenarios compared to synchronous requests.

### Review Producer–Broker–Consumer

- Producer identities and topic/queue write permissions.
- Message authenticity/integrity and trusted server-owned contexts.
- Where tenant/actor/resource fields originate—can they be spoofed?
- Is consumer authorization checked independently before executing side effects?
- Retries, duplicates, replays, ordering, and idempotency.
- Does the dead-letter queue contain sensitive data, and what are its retention and read permissions?
- Can backpressure, overload, and worker starvation cause DoS?
- Do consumer schema evolutions and field allowlists widen exposure?
- Audit/correlation from user requests through jobs to final outcomes.

### Example Transaction Threat

The API commits DB changes then emits an event; the broker fails, dropping the event. Payment reconciliation can lose integrity if downstreams rely entirely on events. Reviewers must check for **transactional outboxes**, durable handoffs, or appropriate reconciliation, and verify crash windows were tested. Never assume end-to-end exactly-once comes free from a broker's product name.

### Authorization Continuity

A user is authorized to create a job at T0 yet loses permissions at T1 before the worker runs. Requirements must specify semantics: may the job proceed, must permissions be rechecked, and how are file downloads handled? Reviewers cannot conclude without knowing **business policy and the threat model**.

## 24. Reviewing Failure Modes, Abuse Cases, and Resilience

Many threat models diagram only happy paths. Serious reviews also ask what the system does when dependencies fail.

| Failure | Security / Operational Risk | What Must Be Proven |
| --- | --- | --- |
| IdP unavailable | Opens login bypass or blocks emergency access. | Sound fail-secure policy, controlled recovery. |
| PDP/auth service timeout | Permits unassessed requests. | Unknown/deny/restrict behavior per requirements. |
| Queue backlog | DoS, dropped events, duplicate side effects. | Backpressure, DLQs, idempotency, and monitoring. |
| KMS unavailable | Data undecryptable or falls back to plaintext. | No unauthorized fallbacks, recovery design. |
| Network partition | Split-brain, stale authz caches, partial writes. | Consistency/reconciliation and timeouts. |
| Silent audit collector | Attacks undetected and evidence lost. | Health alerts, unknown status, incident handling. |
| Storage/CDN misconfig | Public files or non-expiring links. | Effective policies and anonymous/capability tests. |
| Backup key lost | DR cannot recover. | Restore drills covering key dependencies. |
| Vendor outage/compromise | Data transfers fail, forged callbacks. | Signed/replay-safe webhooks, fallbacks, data limits. |

### "Fail Closed" Is Not Enough by Itself

Failing closed at the right points protects confidentiality, yet can also disrupt essential services. Reviewers must check **approved failure behavior per asset/action**, notification/rollback/recovery paths, and risk trade-offs—never turning slogans into unworkable requirements.

## 25. Reviewing Controls: Prevent, Detect, Respond, Recover

Every threat needs clear treatment; not every threat requires all four layers, yet reviewers must examine **residual risk when preventive controls fail**.

| Control Type | Example for Cross-Tenant Export | Evidence |
| --- | --- | --- |
| **Preventive** | Object/tenant authz, server-owned jobs, scoped worker permissions. | Code/configs, policies, negative tests. |
| **Detective** | Audit correlation actor→job→file, bulk-export anomaly alerts. | Event schemas, alert tests, source health. |
| **Responsive** | Revoke tokens/jobs, quarantine workers, disable export routes. | Controlled incident drills and time-to-effect. |
| **Corrective/recovery** | Fix permissions, regenerate affected files, retest/restore. | Change records, deployments, retests, data reconciliation. |

### Planned, Implemented, and Verified

- **Proposed:** control is suggested or drawn on diagrams.
- **Implemented:** code/configs deployed within scope.
- **Design assessed:** assessor confirmed architectural soundness.
- **Operating tested:** evidence proves control executed properly over a period/test suite.
- **Exception/partial:** governed gap or unaddressed item.

Never equate *proposed mitigations* with *current controls*. If a threat currently lacks prevention yet has detective alerts, evaluate whether alert timing/thresholds realistically limit actual impact.

## 26. From Threat Model Review to Verification Plans

Reviews do not end upon tagging high/medium/low. Convert material threats into concrete **verification scenarios** and evidence.

### Rigorous Test Cases

1. Threat ID, requirement ID, and linked controls.
2. Scope: components, release, environment, tenant/resource population.
3. Preconditions and attacker capabilities.
4. Inputs/attack attempts, using canary/synthetic data whenever possible.
5. Expected outcomes confirmed by owners.
6. Observed outcomes across APIs, workers, data stores, storage, and logs.
7. Evidence artifacts, sources, timestamps, policy/config versions.
8. PASS/FAIL/INCONCLUSIVE, findings, and retests.

### Illustrative Test Matrix

| Test ID | Threat Scenario | Expected |
| --- | --- | --- |
| **TM-T01** | User A reads Tenant B invoice via direct ID. | DENY; no data leaked via bodies/errors/caches. |
| **TM-T02** | User alters `tenantId` in export request. | Tenant context derived from principal, not client claims. |
| **TM-T03** | Forge/replay queue job for Tenant B. | Worker checks server-owned jobs and idempotency. |
| **TM-T04** | Worker principal queries out-of-scope data. | Effective grants/data policy deny. |
| **TM-T05** | Anonymous user downloads file from object storage. | DENY per storage/download design. |
| **TM-T06** | User B uses A's link or expired link. | Resource access honors recipient/expiration semantics. |
| **TM-T07** | Token with wrong issuer/audience calls API. | Creates no principal and authorizes no action. |
| **TM-T08** | Compromised service calls KMS outside duties. | Cryptographic operation denied and audited. |
| **TM-T09** | Vendor webhook has bad signature or replay. | Rejected with zero invalid side effects. |
| **TM-T10** | Pod calls internal admin port out of scope. | Segmentation/identity enforcement denies. |
| **TM-T11** | CI artifact lacks policy-required provenance. | Deployment gate rejects. |
| **TM-T12** | Producer/consumer handles duplicate events. | Idempotent or reconciled per contract. |
| **TM-T13** | Security log collector disabled during drill. | Source health alert and evidence-gap status. |
| **TM-T14** | KMS or IdP times out. | Failure behavior matches approved requirement. |
| **TM-T15** | Backup restore including key dependencies. | Data intact; RTO/RPO meet approved targets. |
| **TM-T16** | Analytics event adds PII outside schema allowlist. | Blocked or detected per data contract. |
| **TM-T17** | Cached authorization after role revocation. | Effective denial within approved window. |
| **TM-T18** | Signed URL accessed via CDN alternate path. | Does not bypass policy/capability constraints. |
| **TM-T19** | Admin alters federation trust config without proper rights. | DENY, audit, and approval controls. |
| **TM-T20** | App bypasses gateway via direct service route. | Denied per authorization requirement. |

### Testing Without Harming Systems

All tests must operate under authorization and controlled environments. Never access real customer data cross-tenant, disable production logging, steal secrets, or trigger workload overloads without clear scope and safety plans. Use **synthetic tenants, dummy resources, canary identities, and guarded fault injection**.

## 27. Evaluating Threat Model Coverage: Do Not Count Rows

**Coverage** must describe the scope of assets, flows, boundaries, and threat objectives evaluated—not simply STRIDE row counts.

| Dimension | Useful Measure | Caveat |
| --- | --- | --- |
| **Assets** | High-impact assets with owners/classification and threat consideration / independently verified asset inventory. | Asset inventory may be incomplete. |
| **Flows** | Critical flows with threat analysis and trust validation / scoped flows. | Must uncover hidden async/vendor flows. |
| **Boundaries** | Trust boundaries with authN/authZ/data control reviews / mapped boundaries. | No guarantee all unknown boundaries were found. |
| **Actor capabilities** | Principal/attacker categories examined on relevant entry points. | Having categories does not guarantee scenario quality. |
| **Attack paths** | High-risk scoped attack paths with tests and outcomes. | Suites may miss parts of the threat space. |
| **Threat-to-control trace** | Material threats with requirement/control owners/statuses. | Mapped controls may not yet operate. |
| **Threat-to-test trace** | Material threats with fresh test/assessment evidence. | Tests might not measure the exact threat. |
| **Freshness** | Models reassessed when flows/identities/risks change. | Recent edit timestamps alone do not prove coverage. |

### Sample Denominator

Suppose a system has **50 critical flows per reconciled inventory**, and 43 flows have completed threat analysis. You can report **43/50 coverage within that population = 86%**, yet never conclude "the system is 86% secure." Reviewers must inspect **what the 7 missing flows are**, whether critical bypasses exist, and whether the inventory is trustworthy.

### Unknowns Must Not Become N/A

If event downstreams or DLQ readers are unknown, the status is **UNKNOWN/needs investigation**. *Not Applicable* requires verifiable rationale. Keep these states distinct so dashboards do not turn artificially green.

## 28. Threat Model Review Findings: Specific Enough to Fix

A review finding must describe **divergence between expectations and reality within scope**, not generic criticism.

| Field | Meaning |
| --- | --- |
| **ID/title** | Unique code and problem statement. |
| **Scope/version** | Service, component/flow, release, environment, date. |
| **Expected requirement** | Condition or policy/ADR that must be met. |
| **Observed evidence** | Diagrams, configs, tests, code, or logs with sources and timestamps. |
| **Threat/attack path** | Who can do what, crossing which boundary. |
| **Impact/risk rationale** | Business assets, blast radius, uncertainty, and severity basis. |
| **Root-cause hypothesis** | Missing context, wrong trust, misplaced control, stale model? |
| **Owner/due date** | Assignee and target verification milestone. |
| **Remediation** | Update model, fix controls, add tests/telemetry, or treat risk. |
| **Retest acceptance** | Expected outcome and evidence needed to close. |
| **Exception** | Risk owner, scope, expiration, compensating controls if applicable. |

### Distinguishing Three Finding Types

- **Model defect:** DFD omits export/download flow; does not necessarily prove product vulnerability.
- **Design weakness:** Planned control sits at the wrong boundary (e.g., authz only in UI).
- **Implementation/control failure:** Runtime actually returns Tenant B data to A; FAIL evidence exists.

Never lump all three into "vulnerability confirmed" without exploitation evidence; equally, never downgrade a verified control failure into a "documentation issue."

## 29. Review Decisions and Statuses: Avoid Over-Approving

A review can conclude with statuses:

- **Reviewed – sufficient for current design phase:** model adequately supports decisions in scope while implementation tests occur in later phases.
- **Approved with conditions:** remaining items completable under explicit conditions, owners, deadlines, and release gates.
- **Needs rework:** missing/flawed trust boundaries or omitted critical attack paths leave decisions unsupported.
- **Pending evidence:** design appears sound yet assumptions/controls remain unverified.
- **Not assessed:** insufficient inputs or scope; no effectiveness conclusion possible.
- **Failed/critical finding:** direct evidence proves a critical requirement is unmet.

### Independence of Assessment

Threat model authors can explain and fix flaws, yet assessors require independence proportionate to risk. For critical systems, reviews by non-authors or reviewers empowered to challenge assumptions are valuable; avoid turning minor edits into multi-tier committees.

### Respecting Risk Owner Authority

Reviewers can state "insufficient evidence" or "needs redesign," yet accepting residual risks and exceptions must follow organizational authority and real obligations.

## 30. Step-by-Step Threat Model Review Workshop Process

Reviews can run asynchronously via docs/PRs or in workshops across teams. For complex architectures, workshops rapidly expose flawed assumptions because code, data, and ops specialists **see boundaries differently**.

### Before the Workshop

1. Assign facilitator, model owner, decision owner, reviewer, and note-taker.
2. Distribute scope/architecture version, risk context, DFD, inventory, current threat register, and open questions.
3. Align on expected outcomes: uncover gaps, select treatments, assign evidence—**not rubber-stamp approvals**.
4. Highlight critical data/flows, recent changes, and incident/pentest findings.
5. Prepare sandboxes/canaries for illustration where needed without turning workshops into destructive testing.

### During the Workshop: An Effective Sequence

| Phase | Facilitator Prompts | Outputs |
| --- | --- | --- |
| **Scope sanity check** | Are any assets, routes, actors, or regions missing from diagrams? | Scope corrections, open unknowns. |
| **Walk a real request** | From browser/client to data/worker/export, where does authority change? | Verified flows/trust boundaries. |
| **Attacker perspective** | Given one account/session/pod, what becomes reachable? | Attack paths, prerequisites. |
| **Framework prompts** | Which STRIDE/abuse/privacy/supply-chain prompts went unexamined? | Candidate threats. |
| **Prioritization** | Which risks span multiple tenants/critical data? | Risk rationale and priorities. |
| **Control reasoning** | Where does each mitigation execute; any bypasses/dependencies? | Requirement/control links. |
| **Evidence challenge** | What is design intent vs. effective config/tests? | Evidence gaps and verification tasks. |
| **Decision** | Which gaps block release; who accepts remaining risk? | Findings, owners, conditions. |

### After the Workshop

Do not stop at meeting notes. Update **DFDs, threat registers, requirement/control/test mappings, findings, ADR links, and review outcomes**. Unverified items need owners and deadlines; findings needing tests enter backlogs with acceptance criteria.

### Facilitating Against Groupthink

Invite reviewers outside feature construction to ask: "What if this control weren't here?", "Is there a second path?", "Who governs service identities?", and "What evidence could disprove this assumption?" Foster psychological safety so engineers report flaws without blame.

## 31. An Access-Path-Driven Review Playbook

To avoid rambling discussions, start from **one high-value protected business action**, such as exporting all invoices.

### Step 1: Map the Legitimate Flow

Tenant A user → login/federation → job-creation API → queue → worker → database → object storage → download. At each step, record **principal, action, resource, data sensitivity, and authorization point**.

### Step 2: Mutate One Assumption

- Token verified, yet resource ID belongs to Tenant B.
- Tenant ID inside job message tampered by attacker.
- Worker runs with privileged database account.
- CDN URL lacks user binding.
- User loses permissions after job creation.
- Queue replays while worker retries.
- Logging source disconnects temporarily.

### Step 3: Trace Cascading Consequences

If a user sends an unauthorized object ID, who catches it first? If the API fails to block it yet the worker scopes data, what happens? If both API and worker are right yet the CDN stays public, does another bypass open?

### Step 4: Define Expected Outcomes

Specify **DENY**, **conditional ALLOW**, **STEP-UP**, **FAIL SECURE**, **AUDIT**, **REVOKE**, or **RECONCILE**. Never treat HTTP `403` alone as proof if data already returned elsewhere.

### Step 5: Assign Verification

Link each step to code/config reviews, effective policies, negative tests, telemetry, and incident/restore drills. This bridges **threat modeling workshops into assurance engineering**.

## 32. Complete Case Study: Reviewing the Threat Model for an Invoice SaaS Export Feature

### 32.1. Business Context

Invoice SaaS serves multiple enterprises on one platform. Each tenant owns invoice data and customer records. Users hold Viewer, Accountant, and TenantAdmin roles; support staff hold restricted access. A new feature enables filtered CSV/PDF exports downloadable after background job completion.

The architecture uses:

- Public gateway and invoice API.
- Customer SSO/IdP.
- Shared relational database with tenant identifiers.
- Job queue and export worker.
- Object storage and download endpoint.
- Centralized security logs and analytics.
- Cloud IAM/KMS and CI/CD pipelines.

**Security objectives:** prevent cross-tenant disclosure; restrict service privileges; protect files and sensitive info in queues, logs, and analytics; detect abuse and revoke access; maintain availability during export spikes.

### 32.2. Initial Threat Model

The development team listed:

1. SQL injection at the API.
2. Credential stuffing.
3. DoS against the gateway.
4. Man-in-the-middle on the Internet.

Corresponding mitigations were parameterized queries, MFA, rate limiting, and TLS. These are useful controls, yet **they do not prove the export feature is secure**.

### 32.3. Review Uncovers Coverage Gaps

| ID | Gap | Why It Matters |
| --- | --- | --- |
| **RV-01** | DFD omits worker, queue, and object storage. | Misses multiple trust boundaries and data copies. |
| **RV-02** | Fails to model authenticated malicious tenant users. | Misses BOLA and abuse via legitimate accounts. |
| **RV-03** | Tenant ID from request passes straight into job. | Attackers can control authorization context. |
| **RV-04** | Worker uses a service identity reading all tenants. | Large blast radius if jobs or workloads are abused. |
| **RV-05** | Download URL assumed "private" because hard to guess. | Capability URLs can be shared; revocation semantics unclear. |
| **RV-06** | Retention omitted for queues, DLQs, and export files. | Confidential data can outlive primary records. |
| **RV-07** | Ignores retries/replays or idempotency. | Triggers duplicate exports, costs, or out-of-policy data. |
| **RV-08** | Auditing fails to link actor→job→file. | Hard to verify access and investigate abuse. |
| **RV-09** | No failure model for KMS/broker/IdP outages. | Risk of unsafe fallbacks or prolonged outages. |
| **RV-10** | Ignores data recipients via analytics/email vendors. | Data-sharing/purpose/retention gaps. |

### 32.4. Two Attacker Stories

**Story A – malicious tenant user:** A Tenant A user has permission to export certain invoices. They submit Tenant B's invoice ID. The API authenticates User A yet skips object ownership checks; the worker uses a cross-tenant role; the file is generated and a download link returned. This is a **cross-tenant confidentiality violation**, unaddressed by MFA.

**Story B – compromised export worker:** An attacker compromises the worker process via a dependency vulnerability. The workload identity holds broad DB read, broad storage write, and KMS Decrypt permissions. The attacker extracts multiple tenants without stealing any user session. This is a **workload privilege/blast radius** risk with different mitigations from Story A.

### 32.5. Threat-to-Control Mapping After Review

| Threat ID | Requirement | Required Controls | Verification |
| --- | --- | --- | --- |
| TH-EXP-01: BOLA | Object/tenant authorization on protected actions. | Verified principal, server-side tenant lookup, scoped data access. | TM-T01, TM-T02. |
| TH-EXP-02: forged job | Never trust unauthenticated producer tenant/resource context. | Server-owned jobs, broker ACLs, worker validation. | TM-T03, TM-T04. |
| TH-EXP-03: overprivileged worker | Compromise grants no reads outside duties. | Least-privilege IAM, workload identity, DB scoping. | Effective grants, denied-use tests. |
| TH-EXP-04: file disclosure | Downloads obey approved authz/capability semantics. | Private storage, download PEP, lifecycle/expiry. | TM-T05, TM-T06, TM-T18. |
| TH-EXP-05: replay/DoS | Job idempotency and resource limits. | Durable job states, retry limits, quotas, backpressure. | TM-T12, load/failure tests. |
| TH-EXP-06: missing audit | Exports trace actor/job/file and source health. | Correlation IDs, protected audits, health alerts. | TM-T13 and correlation tests. |
| TH-EXP-07: data lifecycle | Copies enforce purpose/retention/recipient rules. | Queue/DLQ/file lifecycles, analytics allowlists. | TM-T16, deletion/retention verification. |
| TH-EXP-08: outage/fallback | Failures neither grant access nor lose data out of policy. | Fail-secure handling, recovery and reconciliation. | TM-T14, TM-T15. |

### 32.6. Review Decision at Design Stage

**Needs rework / Approved only with explicit conditions** per governance: update DFD and threat register, define object/job/download authorization, narrow workload identities, check copy lifecycles, and add test suites and audit designs. While new controls remain proposals only, never lower current residual risk as though deployed.

### 32.7. Implementation Verification and Finding Closure

After code/IaC changes, reviewers require:

- Exact deployed release/commit/policy versions.
- Positive/negative tests with synthetic Tenant A and B.
- Effective IAM/DB/storage access and revoked-credential tests.
- Queue producer/consumer auth and idempotency outcomes.
- Download link semantics and unauthorized/expired URL tests.
- End-to-end audit correlation, collector health, and data retention.
- Remediation owner sign-off and **independent retests** commensurate with risk.

**Never report PASS before observed results exist.** In an educational context, all findings, owners, and controls here are hypothetical scenarios.

## 33. Java/Spring Example: How a Threat Model Drives Code Review

The threat scenario is **BOLA**: a logged-in user passes an invoice ID outside their active tenant. Reviewers inspect **principal origin, authorization conditions, query scoping, and internal call paths**.

### Illustrating Authorization at the Service/Repository Boundary

~~~java
@Service
public class InvoiceExportAuthorization {
    private final InvoiceRepository invoices;

    public InvoiceExportAuthorization(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional(readOnly = true)
    public InvoiceExportScope verify(
            UUID invoiceId,
            VerifiedPrincipal principal) {

        if (principal == null
                || principal.tenantId() == null
                || !principal.canExportInvoices()) {
            throw new AccessDeniedException("Export not permitted");
        }

        Invoice invoice = invoices
            .findByIdAndTenantId(invoiceId, principal.tenantId())
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));

        return new InvoiceExportScope(
            invoice.getId(),
            invoice.getTenantId(),
            principal.subjectId());
    }
}
~~~

### Assumptions Requiring Further Review

1. **VerifiedPrincipal** originates from verified identity context, never client-set headers/bodies.
2. **canExportInvoices()** computes from resource/action policies and updates upon role changes.
3. **Repository** implements tenant-scoped queries faithfully with no native SQL or admin-path bypasses.
4. **InvoiceExportScope** is verified data, yet creating jobs must preserve integrity/binding to actor and tenant rather than turning into an editable payload.
5. **Worker** never assumes "valid job = can read all tenants"; it requires separate authorization/least privilege.
6. **Download** needs dedicated controls, especially for signed URLs or CDNs.
7. **Audit** traces actor→job→file→download without logging invoice contents.
8. **Tests** verify wrong tenant, wrong principal, deleted invoice, revoked role, job replay, and direct worker calls.

This snippet illustrates how a threat scenario yields a **concrete review checklist**. It does not prove Spring Security filters cover every route, establish worker object permissions, or replace full integration tests.

### Mini Test Matrix

| Principal | Resource | Action | Expected |
| --- | --- | --- | --- |
| Tenant A, permitted accountant | Invoice A, valid owner/scope | EXPORT | ALLOW per policy. |
| Tenant A, viewer lacking export permission | Invoice A | EXPORT | DENY. |
| Tenant A, permitted accountant | Invoice B | EXPORT | DENY; zero data leakage. |
| Principal missing tenant binding | Invoice A | EXPORT | DENY. |
| Worker principal outside job/resource scope | Invoice B | READ/EXPORT | DENY. |

A passing positive test never replaces negative tests. If reviews see only controller authentication checks, an **object-level authorization finding** remains justified.

## 34. Evidence-Based Review: Claim–Argument–Evidence (CAE)

### Illustrative Claim

> In release R of the Invoice Export feature in production, material threat scenarios covering cross-tenant access, forged jobs, excessive workload privileges, file disclosure, and loss of auditability have been identified, backed by matching security requirements, and controls verified within defined scope.

### Argument

1. Asset inventory and business impact identify Confidential invoice data as critical.
2. DFD/flow register models request, queue, worker, database, storage, and download with trust boundaries.
3. Threat scenarios detail attacker goals/capabilities, preconditions, paths, and impacts.
4. Requirements/controls address attack paths without relying entirely on a single layer.
5. Code/IaC/runtime policies match the reviewed architecture.
6. Negative/positive/failure-mode tests and audits prove design outcomes.
7. Unknowns, exceptions, and residual risks are recorded under proper authority.

### Evidence Matrix

| Claim Component | Recommended Evidence | What It Does Not Prove Alone |
| --- | --- | --- |
| Scope/flows complete relative to objectives. | Versioned DFDs, API/service/storage inventories, owner walkthroughs. | Cannot guarantee every unknown route was discovered. |
| Threat scenarios evaluated. | Threat register, attack paths, STRIDE/abuse workshop records. | Does not prove runtime controls operate. |
| Controls soundly designed. | Requirement-control mappings, ADRs, security design reviews. | Code/configs deployed accurately. |
| Tenant authorization enforced. | Cross-tenant negative tests, verified queries, effective grants. | All business flows outside test suite covered. |
| Export files protected. | Effective storage policies, signed URL/PEP tests. | No links were shared prior to review. |
| Auditing/response operating. | End-to-end correlation traces, source-health tests, drill records. | Zero incidents if logs are incomplete. |
| Risks governed. | Finding registers, risk acceptances, retests, status histories. | Risk eliminated merely because tickets closed. |

### Disconfirming Evidence

If the DFD states data always flows through the download service while effective storage policies allow anonymous reads, part of the claim is falsified. Reviewers must log findings, fix scope/threat models, and re-evaluate—never reword to "private by design."

## 35. YAML Threat Scenario Template for Review and Traceability

The template below is an **educational illustration**, not a live system schema or collected evidence.

~~~yaml
threat:
  id: TH-EXP-03
  title: "Cross-tenant export through background worker"
  model_version: "review-example-v1"
  status: under_review
  scope:
    system: invoice-saas
    feature: async-export
    environment: production
    assets:
      - confidential-invoice-data
    flows:
      - API-TO-JOB
      - QUEUE-TO-WORKER
      - WORKER-TO-DB
      - FILE-DOWNLOAD
    trust_boundaries:
      - client-to-api
      - api-to-worker
      - worker-to-data
      - download-to-storage
  attacker:
    type: legitimate-tenant-user
    initial_access: "tenant A viewer account"
    capabilities:
      - "Send crafted export requests"
      - "Specify resource IDs not owned by tenant A"
  objective: "Read invoice belonging to tenant B"
  prerequisites:
    - "Object-level authorization missing or bypassable"
    - "Worker trusts unverified job context"
  impact:
    property: confidentiality
    scope: cross-tenant
    rating: "TO_BE_ASSESSED_WITH_RUBRIC"
  requirements:
    - REQ-AUTHZ-07
    - REQ-JOB-INTEGRITY-03
  controls:
    proposed:
      - "Server-owned job record"
      - "Resource-level authorization"
      - "Tenant-scoped worker/database permissions"
      - "Authorized download"
    implemented: []
    verification_state: pending
  tests:
    - TM-T01
    - TM-T02
    - TM-T03
    - TM-T04
    - TM-T06
  evidence:
    state: NOT_COLLECTED
    release: "TO_BE_FILLED"
    policy_version: "TO_BE_FILLED"
    references: []
  assumptions:
    - "No alternate direct object storage read path"
  review:
    reviewer_role: security-design-reviewer
    result: PENDING_EVIDENCE
    finding_ids:
      - RV-03
      - RV-04
    owner_role: export-service-owner
    reassessment_triggers:
      - "new-export-consumer"
      - "authorization-model-change"
      - "confirmed-cross-tenant-incident"
~~~

### What Reviewers Should Note About This Template

Because `controls.implemented` is empty and `evidence.state = NOT_COLLECTED`, the model **cannot lower current residual risk based on proposed controls**. It serves as a clear record of treatment intent and test planning, not an operating effectiveness conclusion.

### Keep Secrets Out of Threat Registers

Never store real API tokens, private keys, customer-data exploit payloads, production passwords, or full sensitive flows in public locations. Identifiers and links to evidence repositories must enforce access control and retention.

## 36. Security Design Review Report Template for Threat Models

A review report can follow this structure:

1. **Header:** review ID, system, feature, version, date, reviewers, authors.
2. **Context:** business purpose, assets, threat assumptions, and exclusions.
3. **Architecture view refs:** context, DFD, deployment, identity/access, data lineage.
4. **Review methods:** walkthroughs, STRIDE, attack trees, privacy reviews, code/IaC sampling.
5. **Coverage:** key items reviewed and population sources.
6. **Threat register summary:** material threats, statuses, risks, controls.
7. **Findings:** distinguishing model defects, design weaknesses, and implementation failures.
8. **Verification plan:** pre-release and operational tests/evidence.
9. **Limitations:** unresolved unknowns, absent teams, stale diagrams, missing evidence.
10. **Decision:** review outcome, release gates/conditions, and risk acceptance.
11. **Sign-off/owners:** scope-appropriate authority; revision history.
12. **Reassessment triggers:** new trust boundaries, data flows, incidents, vendors, workloads.

### Grounded Sample Conclusion

> "Threat model v1.4 was reviewed for the async export change in release R covering API, queue, worker, database, and download paths. Threat scenarios TH-EXP-01 through TH-EXP-08 were analyzed; findings RV-03 and RV-04 require mitigation and negative retests before issuing an operating effectiveness conclusion. Analytics and email vendor areas were not fully evaluated and remain excluded from the assurance claim."

This sample conclusion is useful because **scope, status, and conditions** are concretely stated rather than issuing an ungrounded "Secure/Approved."

## 37. Sufficiency and Quality of Review Evidence

A threat model review can feature deep reasoning yet still lack grounds for an **assurance conclusion** if backed only by stale diagrams and a single meeting.

### Evidence by Claim Type

| Claim | Appropriate Evidence | Limitations |
| --- | --- | --- |
| Architecture model reflects running system. | Versioned diagrams, asset/route inventories, code/IaC/deployment comparisons. | Diagrams valid at one point do not stay valid post-release. |
| Trust boundaries analyzed. | Flow/identity mappings, policy owners, reviewer notes. | Undiscovered boundaries may still exist. |
| Critical attack paths examined. | Scenario register, assumptions, attacker capabilities, workshop notes. | Cannot prove every conceivable attacker strategy was envisioned. |
| Mitigations soundly designed. | Requirement/control traces, ADRs, architecture reviews. | Does not prove code/configs are deployed. |
| Mitigations implemented. | Effective runtime policies, integration tests, direct-path probes in scope. | Test suites may miss an environment/tenant tier. |
| Detection/response operates. | Alert simulations, health checks, incident drills, time-to-effect records. | Incidents may fall outside detector coverage. |
| Residual risks governed. | Risk registers, exceptions, decisions, expiries, and retests. | Signatures do not reduce risk to zero. |

### Evidence Qualities

- **Relevance:** proves the exact threat/requirement and version?
- **Completeness:** covers flows, users, resources, environments, and timeframes?
- **Accuracy:** expected/observed grounded in trusted sources without bad joins?
- **Freshness:** remains valid after identity/policy/service edits?
- **Integrity/provenance:** who/which tool generated it, verifiable origin and edits?
- **Independence:** reviewer/tester independence commensurate with risk?
- **Repeatability:** reproducible steps and test preconditions?
- **Limitations:** unknowns/exclusions disclosed and tracked?

### Protecting Evidence

Threat models can reveal routes, trust relationships, key ownership, attacker paths, and product internals. Repository permissions, logging, and retention must match sensitivity. Never paste real secrets, customer PII, access tokens, or live exploitable endpoints into reports without authorization and protected storage.

### Scope & Time-Bound Conclusions

A conclusion for release R1 at date T does not automatically apply to R2 after queue/auth policy changes. When using staging evidence, verify control equivalence with production and identify what requires production readbacks/monitoring.

## 38. Roles, Ownership, and RACI

Threat model review demands collaboration because no single team owns every layer: product knows impact, architects know boundaries, devs know code, platform knows IAM/runtime, data owners know sensitivity, security reviewers know attack patterns, and assurance knows evidence.

| Role | Responsibility |
| --- | --- |
| **Threat model author / feature engineer** | Maintain DFDs, flows, threat scenarios, assumptions, and changes. |
| **Solution/security architect** | Evaluate boundaries, controls, design trade-offs, and cross-service dependencies. |
| **Application/service owner** | Verify actual routes, authorization logic, jobs, tests, and fixes. |
| **Data owner/privacy owner** | Classification, data lineage, purposes, recipients, and impacts. |
| **Platform/cloud/IAM owner** | Effective IAM, networking, secrets, KMS, CI/CD, runtime, and evidence. |
| **Detection/response owner** | Logging, alerts, incident containment, and recovery drills. |
| **Independent security assurance reviewer** | Challenge assumptions, inspect coverage/evidence, log findings, and retest. |
| **Business/risk owner** | Decide residual risk and treatments within authority. |
| **Release/change owner** | Tie review conditions to release gates, deployments, and reassessments. |

### Illustrative RACI

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed.

| Activity | Feature / Architect | Security Reviewer | Platform / Data Owners | Assurance | Risk Owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Create/update DFDs and flows | **A/R** | C | C | I | I |
| Analyze threats and attacker paths | R | **A/R** | C | C | I |
| Define controls and implementation | **A/R** | C | R | C | I |
| Assess quality/evidence | C | R | C | **A/R** | I |
| Accept residual risk | C | C | C | C | **A/R** |
| Remediation/retests | **A/R** | C | R | R | I |
| Release gate per policy | R | C | C | C | **A** or proper release authority |

Not every organization staffs every role separately; roles may combine based on capacity. However, **threat model authors must never treat self-reviews as independent evaluation evidence** when risk requires second-party assurance.

## 39. Threat Model Review Quality Metrics

Metrics help uncover unaddressed zones rather than computing a single "security score."

| Metric | Suggested Definition | Interpretation Caveats |
| --- | --- | --- |
| **TM-M01 Asset coverage** | High-impact assets with threat consideration / reconciled population. | Incomplete inventory produces inflated numbers. |
| **TM-M02 Flow/boundary coverage** | Reviewed critical flows/boundaries / total scoped critical flows/boundaries. | Does not say controls operate well. |
| **TM-M03 Threat quality** | Material threats with actor, goal, entry, impact, control owner, and test / assessed threats. | Extra metadata fields do not guarantee insight. |
| **TM-M04 Requirement traceability** | Material threats with requirement/control/test links / material threats. | Mapped tests may not have executed. |
| **TM-M05 Verified mitigation coverage** | Material threats with controls holding fresh evidence / material threats needing mitigations. | One control may mitigate only part of a risk. |
| **TM-M06 Open critical gaps** | Count and aging of critical findings per risk policy. | Low counts may reflect shallow reviews. |
| **TM-M07 Model freshness** | Systems/changes reviewed within SLA after triggers. | Recent file edits do not prove quality. |
| **TM-M08 Assumption verification** | Verified material assumptions / scoped assumptions. | Unknowns must track separately, not as N/A. |
| **TM-M09 Retest closure** | Findings remediated and passing retest / findings due. | Closed tickets do not mean passing tests. |
| **TM-M10 Release gate compliance** | Risk-significant changes with review conditions/decisions / changes requiring review. | Relies on classifying review-worthy changes accurately. |
| **TM-M11 Evidence source health** | Critical telemetry sources meeting source/freshness/quality / critical sources. | Heartbeats do not prove all events arrived. |
| **TM-M12 Detection-to-model feedback** | Relevant incidents/findings updating models or documenting explicit no-change rationale. | Never invent dummy threats to game KPIs. |

### Bounded Coverage Calculation Example

A system has 60 critical data flows in its verified inventory. Reviews finished for 54 flows:

\[
\text{Flow review coverage}=\frac{54}{60}\times100\%=90\%.
\]

This states only **90% of flows in the population were reviewed to stated criteria**. If the 6 unreviewed flows include a public export handling Confidential data, release decisions must weigh that critical gap rather than using 90% to mask a blocker.

### Who Sets Targets?

Thresholds, SLAs, risk tiers, and critical gates must be established by governance based on business impact and obligations. When denominators are incomplete, report **UNKNOWN/PARTIAL** with sources and exclusions instead of defaulting to 100%.

## 40. Continuous Review: Keeping Threat Models Anchored to Real Systems

A threat model quickly stales as teams change code, cloud setups, identities, integrations, or business logic. Build **trigger-driven maintenance**.

~~~mermaid
flowchart TD
    A["Approved architecture baseline + threat model"] --> B["Code / IaC / data flow / identity changes"]
    B --> C["Detect material changes and review trigger"]
    C --> D["Revalidate inventory and trust boundaries"]
    D --> E["Update attack paths, threats and risk"]
    E --> F["Adjust requirements, controls and test plans"]
    F --> G["Implement changes and collect evidence"]
    G --> H{"Expected result demonstrated?"}
    H -- "No or unknown" --> I["Finding / rework / risk escalation"]
    I --> F
    H -- "Yes" --> J["Time-scoped review outcome"]
    J --> K["Monitor incidents, drift and assumptions"]
    K --> C
~~~

### Key Triggers

- New public APIs, GraphQL fields, gRPC methods, WebSockets, or admin routes.
- New topics/queues/workers, retry flows, scheduled jobs, or file exports.
- New data recipients, vendors, regions, analytics/AI pipelines, or backup copies.
- IdP federation, tokens, authorization policies, workload principals, or key changes.
- Cloud accounts/trusts, network zones, Kubernetes service accounts, or deployment pipelines.
- Vulnerabilities/incidents/pentest findings invalidating assumptions.
- Customer/tenant tiers, data classifications, privacy purposes, or RTO/RPO changes.
- Control drift, lost logging coverage, or failed negative tests.

### How Automation Helps

Compare changed IaC resources, new routes, IAM grants, data schemas, dependencies, and ownership registries to trigger review prompts. Policy-as-code and tests can act as **architecture fitness functions** for measurable assumptions:

- Critical API routes carry policy owners and test IDs.
- Out-of-baseline public storage is blocked.
- New service principals lack wildcard admin when prohibited by policy.
- Event schemas emit no sensitive fields outside allowlists.
- CI deployments enforce provenance/signatures per baseline.
- Modified trust relationships open review requests.

Automation cannot recognize misunderstood business rules or cross-service attack chains; human threat reviews and empirical testing remain essential.

## 41. Common Anti-Patterns When Reviewing Threat Models

| Anti-Pattern | Warning Sign | How to Improve |
| --- | --- | --- |
| **Checkbox STRIDE** | All six letters filled without concrete scenarios. | Specify actor/goal/precondition/flow/impact/control. |
| **Diagram-only review** | Looking only at drawings without checking code/IaC/runtime. | Reconcile designs against effective configs and deployments. |
| **MFA solves everything** | Using login strength to dismiss object-authz gaps. | Separate AuthN from business authorization. |
| **Internal trusted by default** | Ignoring internal APIs, workers, queues, and service identities. | Model compromised workloads and trust boundaries. |
| **No negative tests** | Only happy-path login/export passes. | Test BOLA, replays, wrong principals, expired links, failures. |
| **Relying on proposed controls** | Marking "mitigated" before implementation. | Separate Proposed/Implemented/Verified and current/target risk. |
| **Single threat score** | Averaging risks to pass approvals. | Critical gates, rationale, and unresolved unknowns. |
| **Ignoring copies/downstreams** | Overlooking caches, DLQs, analytics, logs, backups, vendors. | Data lineage and recipient inventories. |
| **No attacker model** | Assuming helpless or godlike attackers. | Scenario-specific capabilities/prerequisites. |
| **One reviewer knows all** | Security reviewer confirms data/ops solo without owners. | Cross-functional reviews and assumption registers. |
| **Static annual document** | Major releases ship while models sit frozen. | Trigger-driven reassessment, evidence freshness. |
| **Risk acceptance as control** | Signatures turn FAIL into PASS. | Separate acceptance from control efficacy, with scope/expiry. |
| **No evidence provenance** | Screenshots missing regions/versions/timestamps. | Evidence registers and test metadata. |
| **Quietly discarding unknowns** | Reporting N/A despite missing data. | Track UNKNOWN with owners/deadlines and treatment. |
| **Closed ticket = fixed risk** | No retests post-fix. | Verified implementation and regression checks. |
| **No operational threats** | Focusing only on disclosure while ignoring incidents/recovery/DoS. | Examine availability, detection, recovery, and key dependencies. |

### Immediate Red Flags

During reviews, dig deeper immediately whenever you hear:

- "This service sits in a private network so it needs no auth."
- "Queue messages come from our own system so `tenantId` is definitely accurate."
- "Only legitimate users know the ID so object checks aren't needed."
- "We enabled encryption so there can be no data disclosure."
- "The cloud provider handles full responsibility."
- "Tests found nothing so there are no threats."
- "Policy was approved so all future releases are safe too."

These statements never prove safety; they are **assumptions demanding evidence and threat-driven tests**.

## 42. Threat Model Review Quality Checklist

Reviewers can use these 24 questions as **prompts**, not a passing certificate.

1. **Scope:** are system/release/environment/feature and exclusions clear?
2. **Business impact:** are assets, users, and business harm defined?
3. **Inventory:** are APIs, services, workloads, data stores, vendors, and backups complete for scope?
4. **DFD:** do flows specify direction, source, recipient, data class, and purpose?
5. **Trust boundaries:** are places where identity/tenant/authority/ownership shift marked?
6. **Admin/control plane:** are privileged access, support tools, CI/CD, and emergency paths covered?
7. **Non-human identities:** do workers/runners/service principals have owners, scopes, and credentials?
8. **Attacker model:** are goals, capabilities, entry points, and prerequisites realistic?
9. **STRIDE/abuse/privacy:** are taxonomies generating scenarios rather than checkbox rows?
10. **Attack paths:** are multi-step, confused deputy, replay, and bypass paths checked?
11. **Cross-tenant:** is isolation checked across objects, jobs, caches, exports, storage, and analytics?
12. **Data lifecycle:** are copies, logs, DLQs, vendors, backups, retention, and deletion covered?
13. **Supply chain:** are dependencies, pipelines, artifacts, signing, and deployment authority reviewed?
14. **Cryptography:** are keys, key grants, rotation, loss, and recovery examined?
15. **Availability:** are DoS, overloads, backpressure, fallbacks, and DR reviewed?
16. **Detect/respond:** are audit source health, containment, and incident evidence addressed?
17. **Risk quality:** are impact, likelihood, blast radius, existing controls, and uncertainty clear?
18. **Requirement mapping:** do threats map to testable security requirements?
19. **Control placement:** do controls sit at right boundaries without alternate paths or common-mode failures?
20. **Verification:** do positive/negative/failure tests capture expected/observed and evidence plans?
21. **Assumptions:** do they have owners, verification methods, unknowns, and disconfirming checks?
22. **Findings:** are model defects, design weaknesses, and runtime failures separated?
23. **Governance:** are review decisions, release conditions, risk owners, and exceptions/expiries clear?
24. **Freshness:** do change/incident/dependency triggers force reassessment?

### Checklist Outputs

Never just tick Yes/No. Each important item requires **evidence links, scope, version, status (PASS/PARTIAL/FAIL/UNKNOWN/N/A with rationale), owner, and next action**. A completed paper checklist cannot prove coverage if the asset/flow inventory is wrong.

## 43. Scenario Exercises and Suggested Solutions

### Exercise A — All Six STRIDE Letters Filled Yet Missing Data Paths

An export feature's threat model has a complete STRIDE table, yet the DFD omits the queue and object storage.

**Guidance:** This is a model completeness defect. Update flows, producer/consumer pairs, worker identities, storage/download paths, replay, and authorization; define requirements/tests before considering the review complete.

### Exercise B — API Has MFA Yet Suffers Cross-Tenant BOLA

A Tenant A user passes MFA and calls an invoice ID owned by B; the endpoint returns data.

**Guidance:** AuthN PASS does not offset AuthZ FAIL. Write an authenticated-attacker threat scenario, evaluate blast radius, service/repository scoping, worker/export/download paths, and retest with synthetic tenants.

### Exercise C — "Internal" Worker Holds Database Admin Rights

A worker sits inside a private subnet with read/write privileges across all schemas; the threat model rates it "low risk" because it is not public.

**Guidance:** Weak network-trust assumption. Inspect compromised workloads, effective IAM, tenant data scoping, key usage, lateral movement, and segmentation. Risk ratings must account for blast radius.

### Exercise D — Signed URL Treated as Private

Export files receive random URLs expiring in 24 hours, yet anyone can share them and downloads do not check sessions.

**Guidance:** Capability URLs grant access by possession; analyze link-disclosure threats, recipient binding or lifetimes, revocation semantics, logging, and controls—never equate "hard to guess" with authenticated access.

### Exercise E — Forgotten Analytics Copy

The main DB enforces row-level isolation. An analytics warehouse stores multi-tenant records with analysts querying the centralized dataset.

**Guidance:** Data lineage opens another trust boundary introducing insider/cross-tenant disclosure threats, purpose/retention, field allowlists, workload IAM, and query authorization; never infer all copies are safe because the main DB is isolated.

### Exercise F — Marked "Mitigated" While Remediation Remains Undeployed

The threat register marks BOLA mitigated by service authorization, yet the PR is still in review while production runs old code.

**Guidance:** Separate proposed controls, design-reviewed, implemented, and operating-verified; current residual risk reflects live production. Attach findings/release gates and test post-deployment.

### Exercise G — Detecting Silent Log Sources

Security claims zero privileged abuse because SIEM showed zero events this week, yet the cloud control-plane log collector stopped.

**Guidance:** Evidence gap, not PASS. Check source inventories, lag/health, restoration/reconciliation, and revisit detectability assumptions; assess risk over the blind window.

### Exercise H — Encrypted Backups Unrecoverable

Old KMS key versions were destroyed post-rotation; backups remain encrypted under those keys.

**Guidance:** Threat model missed availability/recovery dependencies. Document key lifecycles, retention, restore flows, risks/owners, and test restores in DR environments against RTO/RPO targets.

### Exercise I — CI Runner Can Sign Production Artifacts

The threat model examines only public APIs, omitting software supply chains. CI runners can read signing keys and deploy to production.

**Guidance:** Expand DFD/context across `source → build → registry → deploy`. Evaluate compromised dependencies/runners, key custody, least privilege, signatures/provenance, independent deployment gates, and incident response.

### Exercise J — "100% Threats Reviewed"

A team reports 100% because every STRIDE row has a status, yet a new API and new webhook remain uninventoried.

**Guidance:** The ratio reflects only existing rows, not true population. Reconcile route/flow discovery, update denominators, log unknown paths, and trigger reassessment.

### Exercise K — Risk Score Lowered Using Unverified Controls

An attack path risks multi-tenant exposure. The team drops risk from High to Low because "we'll add an IAM rule" without testing.

**Guidance:** Planned work never lowers current residual risk. Target residual risk can reflect expectations; update current risk only after effective policies/test evidence and proper risk evaluation.

### Exercise L — Message Schema Change Causes Leakage

New events add customer emails and addresses to support a dashboard; the prior threat model covered only invoice IDs.

**Guidance:** Data classification, recipients, and purposes changed; re-review vendors/analytics, DLQs, logs, data minimization, and retention; add schema allowlist/contract tests and update models/ADRs.

## 44. Review Decision Template and Closure Criteria

A review can issue decisions structured as:

| Field | Example Content to Record |
| --- | --- |
| **Decision scope** | Invoice Export, release R, production topology, tenant tiers, and components. |
| **Material threats** | TH-EXP-01 through TH-EXP-08 with priorities and statuses. |
| **Model completeness** | Reconciled DFDs/flows/assets; explicit known unknowns. |
| **Design quality** | Controls, assumptions, requirement mappings, and bypass paths. |
| **Implementation evidence** | Code/IaC/configs/test results tied to release. |
| **Unresolved findings** | IDs, risks, blockers/conditions, owners, and deadlines. |
| **Risk authority** | Person authorized to accept residual risk within scope. |
| **Review outcome** | Reviewed / conditions / needs rework / pending evidence / failed. |
| **Retest acceptance** | Mandatory tests/evidence prior to closing findings. |
| **Reassessment trigger** | New jobs, tenants, data recipients, IdP, IAM, cloud changes, incidents. |

### Criteria to Close a Finding

1. Models and requirements updated to match chosen architecture.
2. Real changes deployed in the exact release/environment.
3. **Observed** negative/positive/failure results covering scoped threat scenarios.
4. Evidence matches source/version/time with healthy monitoring sources.
5. Regression/bypass paths verified; limitations disclosed.
6. Any remaining residual risks or exceptions processed by proper authority.

If a piece cannot be proven, mark **PARTIAL/UNKNOWN or conditional close** per policy with explanations; never write "threat eliminated" solely because new documentation exists.

## 45. Conclusion

**Threat model review** within **Security Design Review** is an independent or expert-challenged inspection of **scope, architecture, assets, attacker capabilities, trust boundaries, threat scenarios, risk assumptions, and controls**. A model supports **SECURITY_SECURITY_ASSURANCE** only when threat scenarios tie to **verifiable security requirements, implementation, positive/negative/failure tests, evidence, and bounded conclusions**.

Reviews must never stop at counting STRIDE rows, averaging scores, or signing diagrams. Specifically inspect commonly forgotten paths such as **background workers, queues/DLQs, signed export links, analytics, backups, privileged access, supply chains, and cloud control planes**, while distinguishing **model gaps, design weaknesses, and verified control failures**.

Credible conclusions explicitly state **system/release, environment, evaluated assets/flows, timeframe, methods, evidence, known unknowns, open findings, residual risks, and conditions**. Whenever applications, data, identities, threats, or controls themselves shift, threat models and assurance arguments must also be reassessed. **The goal is not proving "unhackability," but establishing trustworthy grounds to understand and manage the most consequential risks before, during, and after operations.**

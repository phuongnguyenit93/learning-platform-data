# Context in an Assurance Case: Defining Scope and Conditions for Meaningful Assurance Arguments

## 1. Learning Outcomes

After this lesson, learners can:

- Explain **Context** in an **assurance case**, particularly as expressed in **Goal Structuring Notation (GSN)**: clarifying meaning, scope, definitions, and applicability conditions of a claim or strategy.
- Distinguish **Context** from **Goal/Claim**, **Strategy/Argument**, **Assumption**, **Justification**, and **Solution/Evidence**, avoiding treating contextual diagrams or statements as proof of a requirement.
- Derive context from the **system under evaluation, business capability, assets, data, architecture, trust boundaries, operating environment, threat model, security objectives, control baseline**, and assessment period.
- Author Context nodes and context records with IDs, sources, versions, scopes, owners, confidence levels, claim links, and update triggers.
- Spot claims over-generalized due to missing context: "all data," "always secure," or "compliant" when only one tenant, environment, or point in time was checked.
- Link context to **test plans, security assurance evidence, conclusion boundaries, risk acceptances**, and change workflows; determine when to re-evaluate an assurance case.
- Practice constructing context for **tenant isolation**, **disaster recovery**, and **vendor-operated services**.

This lesson belongs to the **Assurance case** chapter of the `SECURITY_SECURITY_ASSURANCE` service. The service aims at **evidence-based evaluation** confirming systems meet security objectives—from risk analysis, requirements, and security controls to testing, audits, and finding remediation—performed continuously across development and operations. In that chain, **Context** governs **which evidence relates to which claim under which conditions**, preventing assurance conclusions from overreaching actual data.

## 2. What Is Context?

An **assurance case** presents in structured form **what is claimed (claim)**, **why the claim is supported (argument)**, and **what proves it (evidence)**. **Context** is information clarifying the meaning and boundaries of a claim or argument: which system is examined, how terms are defined, which environment is targeted, which criteria apply, and which limits must hold when interpreting the conclusion.

For example, the claim:

> "The API protects customer data access."

is far too broad. Context is required to know:

- Which API, which build version, and in which environment?
- Does "customer" mean **end user**, **tenant**, or **organizational account**?
- Does "protect access" cover authentication, tenant authorization, cache isolation, or operator access?
- Which data is covered: API responses, backups, export jobs, logs, or third-party data?
- When and under what conditions was the claim assessed?
- Which components or access paths sit **outside** scope and why?

A claim with better context:

> "For `orders-api` deployed on production cluster `cluster-prod-a` across managed tenants, order read requests via `GET /orders/{id}` must return only orders belonging to the authorized identity's tenant, per policy `AUTHZ-TENANT-01` approved for this assessment period."

Context here does not prove the API works properly; it defines **the target and conditions** needed to design tests and evaluate evidence.

### 2.1. Core Question

> **"In what exact sense is this assertion true, for which system, within which scope, at what time, and against which definitions/baseline?"**

Without answers to this question, even seemingly strong evidence can yield out-of-scope conclusions.

### 2.2. Context Is Part of the Argument, Not Decorative Labeling

An architecture diagram attached to an assurance case has value only when tied explicitly to **which claim or strategy relies on it for interpretation**. A diagram lacking version, environment, owner, or verification date can mislead assessors into thinking it depicts production when it is merely an outdated design sketch.

Nor should Context become a bloated repository dumping every project document. Good context is **specific enough to clarify or bound the evaluated assertion**, searchable, and maintainable.

## 3. Where Does Context Sit in Claim–Argument–Evidence?

An assurance case generally revolves around three core ideas:

1. **Claim/Goal:** what needs to be demonstrated or assured.
2. **Argument/Strategy:** how reasons, conditions, or subclaims decompose and connect to support the claim.
3. **Evidence/Solution:** data, test results, reviews, or observations supporting subclaims.

Context **does not sit at the end of the chain like a test artifact**. It accompanies **a claim or strategy** to specify the meaning, applicability domain, definitions, and environment needed during evaluation.

### 3.1. Illustrating an Argument with Context

```mermaid
flowchart TB
    G["G1 — Claim: Order access is restricted to the right tenant"]
    C1["C1 — Context: Orders API, production, API surface"]
    C2["C2 — Context: Tenant and data scope"]
    S["S1 — Strategy: Split across identity, data access, and runtime checks"]
    G2["G2 — Claim: Identity / tenant binding is accurate"]
    G3["G3 — Claim: Data access enforcement is accurate"]
    G4["G4 — Claim: Access flows are checked and monitored"]
    E2["Sn2 — Evidence: Token-binding tests"]
    E3["Sn3 — Evidence: Cross-tenant negative tests"]
    E4["Sn4 — Evidence: Audit coverage + monitoring checks"]
    G -. "in context of" .-> C1
    G -. "in context of" .-> C2
    G --> S
    S --> G2
    S --> G3
    S --> G4
    G2 --> E2
    G3 --> E3
    G4 --> E4
```

This is an **instructional Mermaid diagram**, not a full graphical GSN rendering. Dashed lines represent "in context of" links; claim-supporting branches use argumentative/evidence links. Rigorous evaluation still requires adding assumptions, justifications, node statuses, and test sufficiency.

### 3.2. How Context Shapes Reasoning Quality

If G1 fails to define "data access," a reviewer might examine a `GET /orders` test and declare the system safe. Yet read paths also exist via:

- Export/report endpoints.
- Direct database access by operations staff.
- Background jobs or message consumers.
- Caches, search indexes, or object storage.
- Logs/traces capturing response payloads.
- Backups or third-party systems.

Context helps decide whether those flows are **inside the claim, covered by another claim, or explicitly documented as limitations**. You cannot simply omit them while asserting "all data access is secure."

## 4. Distinguishing Context from Other Argument Elements

In GSN, Context, Assumption, and Justification often appear beside Goals or Strategies and are easily confused.

| Element | Purpose | Tenant-isolation example | Common error |
|---|---|---|---|
| **Goal / Claim** | What is to be assured, requiring argument and evidence | "API order access is restricted to the correct tenant" | Absolute claims without defined scope |
| **Strategy** | How a claim decomposes or argues support | "Assess across identity, authorization, and data access" | Listing activities without explaining sufficiency |
| **Context** | Clarifies definitions, boundaries, and applicability | "Tenant means legal customer account; production API v2" | Treating an architecture diagram as isolation proof |
| **Assumption** | Premise assumed for the argument to apply, unproven inside this branch | "IdP issues `tenant_id` claims matching authenticated identity" | Hiding assumptions inside context to skip verification |
| **Justification** | Rationale for choosing a strategy or split | "Split at authorization checkpoints because all verified API paths traverse that layer" | Citing generic "best practice" instead of rationale |
| **Solution / Evidence** | Proof supporting a claim | Runtime cross-tenant negative tests, effective policy checks | Using design docs instead of effectiveness tests |
| **Undeveloped/Unresolved** | Portion not yet fully supported in a given model/view | "Export path not yet tested" | Depicting as proven or silently omitting |

### 4.1. Examples of Distinctions

**Statement:** "The application runs on a managed Kubernetes cluster."

- Can be **Context** if merely defining architecture and scope.
- **Not evidence** that security controls or tenant isolation pass.
- Must be reconciled with runtime asset inventory if architecture is a critical condition.

**Statement:** "No attacker holds root privileges on nodes."

- Never bury quietly in context if it is an unverified premise.
- Can be an **Assumption** with an owner, risk rating, monitoring conditions, and mitigations.
- If the claim must withstand node compromise, provide a corresponding strategy and evidence—do not wish away the scenario with an assumption.

**Statement:** "Test request from tenant A failed to read tenant B's order."

- Is **Evidence** for a specific assertion when accompanied by test metadata and results.
- Does not prove all tenants, endpoints, and operating periods are safe; needs context on sample, time, build, and generalization limits.

### 4.2. When One Piece of Information Serves as Context and Needs Confirming Evidence

An architecture diagram can serve as **Context** so readers grasp system boundaries. Meanwhile, the claim "all traffic traverses the API Gateway" may require **independent evidence** such as ingress/runtime inventories or network policy tests.

There is no conflict: **the diagram provides context**, while reconciliation against reality supplies **evidence confirming diagram accuracy or another claim**. Keep those two relationships distinct rather than treating one artifact as universal proof.

## 5. Context Begins with the System of Interest (SoI)

The **System of Interest** is the system or capability set chosen for evaluation in the assurance case. The SoI must carry clear identity and boundaries.

### 5.1. Minimum Information

- **Name and stable ID:** service, account, cluster, application, platform.
- **Business capability:** protected business function.
- **Environment:** production, staging, DR, customer-hosted, or vendor-operated.
- **Deployment:** build version, image digest, IaC commit, regions, and involved tenants.
- **Internal components:** endpoints, workers, databases, caches, queues, secrets, policy engines.
- **Interfaces:** APIs, event buses, admin planes, user interfaces, and external integrations.
- **Actor groups:** end users, administrators, service identities, vendor support.
- **Data:** data classes, sensitivity, storage locations, and access paths.
- **Owners:** business, technical, security, and assessor.
- **Timeframe:** snapshot or assessment window during which conclusions hold.

An architecture diagram listing service names alone cannot replace an asset inventory and configuration versions.

### 5.2. Separating SoI from External Environment

For instance, `orders-api` is the SoI, while the IdP, payment gateway, or cloud KMS may be **external dependencies**. However, external does not mean **irrelevant to assurance**. If the claim depends on the IdP issuing accurate tokens, explain how that expectation is assured: subclaims, contract assurance, integration verification, or governed assumptions.

If third-party data and privileges sit entirely outside organizational visibility, the conclusion must explicitly note **evidence boundaries** and shared responsibilities.

## 6. Scope, Boundaries, and Exclusions

A claim can fail solely from words like "all," "always," or "never" used without bounding scope. Context must establish crisp boundaries.

### 6.1. Key Scope Dimensions

| Dimension | Example | Why it matters |
|---|---|---|
| Business | Read orders, create orders, payments, refunds | One control rarely spans all user journeys |
| Assets | `orders-api`, DB, message workers, object storage | Missing components create blind spots |
| Tenancy | Tenants A/B/C, multi-tenant SaaS, internal admins | Cross-tenant access must be analyzed |
| Environment | Production region-a and region-b | Staging tests do not prove production |
| Identity | End user, support staff, service account | Privilege paths carry distinct semantics |
| Interfaces | REST, GraphQL, admin UI, batch, export API | Testing one endpoint does not cover all |
| Data | Order metadata, PII, attachments, logs, backups | "Customer data" exists in multiple copies |
| Time | Period Nov 1–30 or deployment instant | Config drift invalidates conclusions |
| Threats | Credential theft, privilege escalation, insider misuse | Claims must match relevant attacker capabilities |
| Suppliers | Cloud provider, IdP, payment gateway | Assurance partly depends externally |
| Controls | Versioned policy and security baseline | Without a baseline, "compliant" is ambiguous |

### 6.2. Exclusions Must Be Justified

Example:

- **Covered:** read paths through public REST endpoints of production API v2.
- **Uncovered:** export jobs, backup readers, and direct operations access.
- **Rationale:** under analysis in separate assurance cases; insufficient evidence today.
- **Action:** assigned owners, target dates, and tracked residual risk.
- **Conclusion:** this case cannot assert "all corporate data-read capabilities are secure."

A justified exclusion keeps conclusions **honest**, yet does not absolve responsibility if out-of-scope threats severely undermine the overarching security objective.

### 6.3. Assessed Scope vs. Intended Protection Scope

Two concepts often diverge:

- **Intended protection scope:** assets, flows, and identities the organization needs to protect per objectives.
- **Assessed scope:** the portion where evidence was actually collected and tests executed.

If intended scope is 20 accounts yet assessed scope covers 15, record a **5-account coverage gap**. Never silently shrink intended scope just to yield a PASS.

## 7. Context on Operating Modes and Assumptions

A system may meet security goals in steady state yet fail during failover or control-plane faults. Context should state operating modes.

### 7.1. Modes That Can Alter the Argument

- **Steady state:** normal serving conditions.
- **Deployment/rollout:** coexisting versions, rolling upgrades, and live migrations.
- **Maintenance:** controlled admin bypasses, data maintenance, key rotations.
- **Degraded mode:** IdP, cache, logging, or third party unavailable.
- **Failover/DR:** region switchover, backup restore, break-glass, and fencing.
- **Incident response:** containment, credential revocation, investigating compromised trust sources.
- **Bootstrap/cold start:** node provisioning, image registry pulls, secret manager access.
- **Decommission:** deleted/migrated data and lingering permissions.

A Context might state "case evaluates new login flow in steady state"; if session refresh during IdP outage was not tested, state that limitation rather than assuming coverage.

### 7.2. When Must an Assumption Be Used?

Suppose an access-control case relies on "all customers receive accurate tenant IDs during onboarding." Depending on decomposition, this is an **assumption** or a **subclaim needing evidence**. Tucking it into Context as an "obvious fact" can mask major flaws.

Manage assumptions using:

| Attribute | Content |
|---|---|
| `assumption_id` | Stable ID |
| `statement` | Statement assumed true |
| `why_needed` | How claims/strategies depend on it |
| `validity_conditions` | Scope, timeframe, active conditions |
| `owner` | Person responsible for verification/mitigation |
| `risk_if_false` | Impact if premise fails |
| `monitoring_ref` | Periodic checks or alert sources |
| `closure_path` | Tests or subclaims to replace assumption with evidence |

**Rule:** Context defines interpretation; Assumption surfaces an unproven premise. Both need source and change governance, yet their roles are never interchangeable.

## 8. Architecture Context: Trust Boundaries and Data Flows

In security assurance, architecture context is vital because controls sit at **trust boundaries**.

### 8.1. Multi-Tenant Architecture Example

```mermaid
flowchart LR
    UA["Tenant A user"] --> GW["API Gateway"]
    UB["Tenant B user"] --> GW
    GW --> API["Orders API"]
    API --> AUTH["IdP / Token validation"]
    API --> DB["Orders DB"]
    API --> CACHE["Cache"]
    API --> QUEUE["Background workers"]
    QUEUE --> STORE["Object storage / export"]
    API --> AUDIT["Central audit sink"]
    OP["Privileged operator"] -. "admin access" .-> DB
    API --> SEC["Secret manager / KMS"]
```

For an assurance case to mean anything, readers must know:

1. Is `GW` a mandatory ingress for every request, or does the API expose private/admin ingress?
2. Is `tenant_id` extracted from a verified token, request path, or client-editable parameter?
3. Does the DB enforce tenant-isolation policies, or rely purely on application-layer filtering?
4. Do cache keys embed tenant ID and verify permissions on cache hits?
5. Are background jobs and exports securely bound to identity/tenant scope?
6. What bypasses do operator/support accounts hold and how are they audited?
7. How does token validation depend on the IdP and key/certificate caches?
8. When logging or secret manager fails, does the API fail closed or continue running?
9. Do user-facing API findings generalize to data copies and backups?

The diagram is only a **contextual model**. Assertions about actual behavior must be backed by matching tests or runtime evidence.

### 8.2. Control Boundary vs. Data Boundary

- **Data plane:** where requests and data are processed, read, written, and transmitted.
- **Control plane:** where configurations, IAM policies, routing, keys, versions, and audit settings are deployed.
- **Management plane:** operator, support, or vendor actions.

A claim that "user A cannot read tenant B data" via public APIs does not prove operators or cloud admins cannot access tenant B data. That requires a **separate claim** or explicit scope clarification.

### 8.3. Shared Infrastructure and Shared Responsibility

A managed cloud service may provide infrastructure-layer isolation, yet customers remain responsible for IAM config, tenant mapping, query authorization, or key access. Context should distinguish **what the provider assures within what scope** from **what the organization must verify itself**.

## 9. Context on Security Objectives and Threat Model

A security assurance case must tie claims to **security objectives** and relevant threats, rather than asserting "secure."

### 9.1. Layers to Define

| Layer | Content | Example |
|---|---|---|
| Business objective | Why protect the system? | Prevent cross-customer order leakage |
| Security objective | Desired property | Tenant confidentiality and authorization |
| Asset/value | Valuable data or capability | Order records, customer PII |
| Threat scenario | Behavior that could violate objective | User modifies order ID to read another tenant's order |
| Trust boundary | Where behavior must be checked | Request → API → DB |
| Control requirement | What the system must ensure | Every object read is authorized per tenant |
| Assurance claim | Testable assertion | API v2 enforces tenant authorization in scope |
| Evidence plan | How to verify | Cross-tenant tests, code reviews, policy/runtime checks |

### 9.2. Threat Context Is Not an IOC List

A useful threat model states **attacker capabilities and conditions**: does the attacker hold a valid account? Can they guess object IDs? Send public API requests? Control a service account? Hold node or DB access?

Testing only unauthenticated attackers cannot prove resistance against an **authenticated tenant A user** attempting to read tenant B resources.

Likewise, never mistake mapping to MITRE ATT&CK or STRIDE for proof against every attack variant. Tags aid classification; you still need **assurance claims and tests**.

### 9.3. Risk Varies by Context

A public production endpoint carries different exposure than a staging-only endpoint. A single-dataset read-only service account differs from a tenant-wide IAM-admin identity. Context on **impact, likelihood assumptions, control posture, and deployment topology** determines required assurance depth.

Never insert "risk low" into Context without source and assessment date. Risk rating is **the output of competent analysis**, updated as threat landscape or impact shifts.

## 10. Context on Policy, Control Baseline, and Acceptance Criteria

A claim like "IAM meets requirements" requires an **identified baseline**.

### 10.1. Tagging Baselines with IDs and Versions

Example:

| Element | Hypothetical ID | Meaning |
|---|---|---|
| Security objective | `OBJ-DATA-ISOLATION-01` | No data leakage across tenant boundaries |
| Requirement | `REQ-AUTHZ-01` | Object read rights checked per tenant |
| Control | `AUTHZ-TENANT-01` | Enforce authorization prior to data access |
| Baseline | `POLICY-API-SEC-v3` | Rule set applied to production APIs |
| Test suite | `TST-TENANT-ISOLATION-v2` | Verify positive/negative object access |
| Runtime release | `orders-api@sha256:<digest>` | Running artifact; placeholder digest |
| Assessment window | `2026-11` | Defined evaluation period |

`<digest>` is a placeholder, not an actual deployment value.

### 10.2. What Happens When the Baseline Is Unclear?

You cannot decide whether an endpoint is "adequately protected" if policy omits:

- When authentication is mandatory?
- Whether support/admin bypass is permitted and under what controls?
- Which events must be audited?
- How to handle authorization-service unavailability?
- Whether testing is required for exports/reports/background jobs?
- Required coverage thresholds and test cadence?

In an assurance case, the baseline acts as both **criteria definition source** and **requirement traceability anchor**; runtime evidence must compare against the exact baseline version.

### 10.3. Context Does Not Make a Weak Policy Right

If a policy itself is poorly written, an argument grounded in it might pass narrowly while **failing to address actual risk**. Evaluate alignment across **security objective**, threats/risks, and control baseline; do not stop at "policy compliant" while ignoring real-world impact.

## 11. Context on Data Classification, Identity, and Privacy

Data and identity are frequently under-specified when writing Context.

### 11.1. Data Classification

Specify which data is:

- Public / internal / confidential / restricted per organizational classification.
- Personal data or data carrying specific handling obligations.
- Secrets, tokens, cryptographic keys.
- Transactional data where integrity is paramount.
- Derived copies: caches, search indexes, logs, object exports, backups.
- Data processed on the organization's behalf by vendors/subprocessors.

An **encrypted database** claim does not confirm data protection on the network, in logs, or during exports. Context must state exact asset/data scope.

### 11.2. Identity Model

Key details to document:

- Is Principal ID immutable when users change email/name?
- Where is tenant membership maintained?
- How are user/service/admin identities distinguished?
- Does privilege inheritance occur via groups, external federation, or trust policies?
- What expiry, revocation, and refresh semantics apply to tokens?
- Do API operations run outside user requests, e.g., batch jobs?
- If an identity is compromised, under what attacker capabilities does the claim still hold?

These details tell assessors **which authorization tests are meaningful**, avoiding generalizing one principal type's test across all identities.

### 11.3. Privacy-Specific Context

For privacy claims, identify **data-processing roles, obligation sources, data categories, processing purposes, data flows, partners, retention periods, and approved rules**. Never auto-conclude legal compliance merely because encryption or access controls exist; they are supporting controls, not substitutes for applicability and specialized legal assessment.

## 12. Temporal Context: Versioning and Conclusion Validity

Security assurance is never a "once and forever" proof. Context needs an explicit **time dimension**.

### 12.1. Milestones Not to Conflate

- Date design/baseline was approved.
- Time application version was built and deployed.
- Time config snapshot was captured.
- Period of logs or transactions evaluated.
- Time tests executed.
- Time reviewer endorsed conclusion.
- Time a subsequent change may invalidate the conclusion.

For example, tests on Nov 10 for `orders-api v2.8` do not prove `v2.9` deployed on Nov 20 is secure—especially if `v2.9` touches authorization middleware. Context must tie conclusions to release/runtime versions and revalidation triggers.

### 12.2. Temporal Validity

Useful attributes:

| Field | Role |
|---|---|
| `valid_from` | Start timestamp when context/baseline applies |
| `valid_until` | Expected boundary limit, if any |
| `observed_at` | When a condition was verified |
| `assessment_period` | Window authorized for the conclusion |
| `last_reviewed_at` | When owner last reviewed |
| `review_due_at` | Risk-based review deadline |
| `invalidating_events` | Changes forcing conclusion re-evaluation |
| `superseded_by` | Newer context version replacing this one |

A record carrying a future `valid_until` **never guarantees truth until that date** if material changes intervene. It is a governance checkpoint, not a "safety warranty."

### 12.3. Stable IDs and Versioning

Never store Context solely as "latest architecture diagram." Pin a version inside the assurance case while linking to current versions and change sources. Preserving history explains why an older conclusion held under its prior context yet demands review under new configurations.

## 13. Context Quality and Provenance

Context is **foundational background relied upon for trust**. Thus, beyond content, record **source, certainty level, and verifier**.

### 13.1. Common Sources

| Source | Good for | Limitations |
|---|---|---|
| Business/service owner | Business objectives, workflows, impact | May not know all technical access paths |
| Architecture review | Intended structure, trust boundaries | Diagrams may be stale or mismatched with runtime |
| IaC, manifests, CI/CD | Desired configuration, artifact and release IDs | May miss manual production drift |
| Cloud/K8s inventory | Observable assets and configs | Does not necessarily prove behavioral control effectiveness |
| Runtime tracing/flow logs | Actual request relationships in measurement window | Misses batch, DR, or infrequently called paths |
| IAM/effective permissions | Principals and effective rights at query time | May miss token caches and third-party paths |
| Threat model/risk register | Attacker capabilities, risk assumptions | Must update when systems/threats shift |
| Policy/control registry | Requirements, baselines, owners, and versions | Policy existence does not prove implementation |
| Vendor reports/contracts | Shared responsibility, services, periods | Scoped tightly; does not describe your entire tenant |
| Audit/test records | Scope, measurements, known gaps | Single test may not represent all environments |

### 13.2. Context Confidence Levels

Distinguish:

- `CONFIRMED`: backed by authoritative source and adequate reconciliation within scope.
- `INFERRED`: reasonably deduced without full confirmation.
- `DECLARED`: asserted by owner/vendor without independent verification.
- `UNKNOWN`: insufficient information.
- `STALE`: source or timeframe no longer fits.
- `CONFLICTING`: sources disagree.

Confidence level **is not severity**. Unverified context for a low-risk asset matters less than unverified context for tenant-wide admin privileges. Combine **criticality to the claim** with **impact if wrong**.

### 13.3. When Two Sources Conflict

Suppose an architecture diagram shows all traffic flowing through the gateway, while cloud load-balancer inventory reveals a direct private endpoint to the API. Do not pick the diagram out of convenience. Instead:

1. Record the conflict and both sources.
2. Mark Context `CONFLICTING` or restrict the claim.
3. Determine whether the private path belongs to the SoI.
4. Update the architecture or confirm an owned exception.
5. Add tests/controls for the newly identified path.
6. Reassess the claim and evidence plan.

## 14. Structured Context Record

In an assurance case management system, Context can be stored in YAML/JSON or a GSN model. This is an **illustrative schema**, not a mandatory GSN standard format.

```yaml
assurance_case_id: AC-ORDER-ISOLATION-01
assurance_case_version: "1.2.0"
goal:
  id: G1
  statement: >
    Within production API v2, users can only read
    orders belonging to an authorized tenant.
  security_objective_ref: OBJ-DATA-ISOLATION-01

contexts:
  - id: C1
    title: "System of Interest"
    context_type: system_scope
    statement: "Orders API v2 in production cluster-a"
    applies_to: [G1]
    scope:
      environment: production
      cluster_id: cluster-prod-a
      service_id: orders-api
    source_refs:
      - "architecture://orders/v2"
      - "inventory://production/orders-api"
    confidence: DECLARED
    owner: orders-platform
    last_reviewed_at: "2026-11-28T03:00:00Z"

  - id: C2
    title: "Tenant definition"
    context_type: terminology
    statement: >
      A tenant is an organizational customer identified by
      tenant_id per approved identity policy.
    applies_to: [G1]
    source_refs: ["policy://auth/tenant-definition-v3"]
    confidence: CONFIRMED
    owner: identity-governance
    last_reviewed_at: "2026-11-28T03:00:00Z"

  - id: C3
    title: "Claimed API operations"
    context_type: coverage_boundary
    statement: "Covers read-by-ID REST endpoint only; export is a separate case"
    applies_to: [G1]
    included_operations: ["GET /orders/{id}"]
    excluded_operations: ["POST /orders/export"]
    exclusion_owner: security-assurance
    followup_case_ref: AC-ORDER-EXPORT-02
    confidence: DECLARED
    owner: orders-platform
    last_reviewed_at: "2026-11-28T03:00:00Z"

  - id: C4
    title: "Assessment period and release"
    context_type: temporal_scope
    statement: "Assessed for the identified deployment and period"
    applies_to: [G1]
    assessment_period: "2026-11"
    runtime_release_ref: "release://orders-api/v2.8"
    confidence: UNKNOWN
    source_refs: []
    owner: release-engineering
    last_reviewed_at: null

assumptions:
  - id: A1
    statement: "IdP attaches accurate tenant_id to authenticated tokens"
    used_by: [G1]
    owner: identity-platform
    validation_status: PENDING_VALIDATION

review:
  status: DRAFT
  findings:
    - "C1 not yet fully reconciled against runtime"
    - "C4 lacks release evidence"
    - "A1 remains unproven"
  reviewer: security-assurance
```

URIs like `architecture://`, `inventory://`, `policy://`, and `release://` are **illustrative references**. This data does not depict an approved assurance case. Context C3 bounds the claim; it does not prove the export API is safe. C4 being `UNKNOWN` leaves release conclusions ungrounded.

### 14.1. Why Separate Context and Assumption in YAML?

- C2 defines the term "tenant" per policy, clarifying claim interpretation.
- A1 assumes the IdP emits accurate tenant IDs in practice; that is an **operational premise** requiring verification or governance.
- C4 specifies the evaluated period and version; without runtime release evidence, C4 cannot carry a conclusion to PASS.

Well-structured data **never generates evidence on its own**. Only verifying references and assertions against a test plan builds grounds for conclusion.

## 15. From Context to a Testable Claim

A strong claim clearly specifies **subject, security property, and scope**. Context guides test selection and limits how results can be used.

### 15.1. Vague Claim Example

> "The system is encrypted and secure."

Missing: which system, data at rest or in transit, who manages keys, which standard, which endpoints, which version, against which attacker.

### 15.2. Better-Defined Claim Example

> "Within the scope of database `orders-db` in production region-a, stored order data is encrypted using organization-managed KMS settings; key-usage privileges are restricted under baseline `KEY-ACC-03` as of assessment time."

Now you can define:

- **Design/implementation evidence:** encryption settings, key policies, access roles.
- **Runtime/effective evidence:** permission tests, storage state, key-access audits.
- **Negative tests:** unauthorized principals cannot use the key.
- **Limitations:** excludes data in transit, exports, logs, DR regions, and backups unless stated.
- **Time:** configs and permissions may change post-assessment.

### 15.3. Claim Refinement Must Not Arbitrarily Dilute Requirements

If the original objective is "all customer data must be protected," you cannot quietly shrink it to "only storage encryption on one DB" and claim the original goal is met. You may craft a **narrow subclaim** with Context, yet the top-level assurance case must still address remaining branches or log explicit gaps.

Context ensures **honest conclusion boundaries**, not an escape hatch from hard requirements.

## 16. End-to-End Case Study: Context for Tenant Isolation

### 16.1. Hypothetical Context

A SaaS platform serves 200 tenants, running `orders-api` in a managed Kubernetes cluster. User requests carry access tokens. Order data resides in a shared database; policy forbids any tenant from reading another tenant's data.

The implementation includes:

- API Gateway and authorization middleware.
- Tenant-aware query layer and data access library.
- Background export jobs, cache, and object storage.
- Cloud IAM and Kubernetes ServiceAccounts.
- Support permissions for incident diagnostics.
- CI/CD and an audit sink.

Initial assurance goal:

> "System tenant data is protected from cross-tenant access."

This is a broad goal. It needs context and dedicated subclaims per access path—or sound reasoning why all paths pass through a shared enforcement mechanism.

### 16.2. Proposed Context Set

| Context | Statement | Source and status |
|---|---|---|
| `C-SYS` | SoI is production `orders-api` v2 in listed clusters | Architecture + runtime inventory, needs reconciliation |
| `C-TENANT` | Tenant is an organization with stable `tenant_id` per IdP policy | Versioned identity policy |
| `C-DATA` | Order records and customer contacts are classified confidential | Data catalog + owner |
| `C-BOUNDARY` | Public API, export jobs, cache, and support access are relevant paths | DFD + threat model; coverage needs review |
| `C-THREAT` | Valid tenant A user may guess tenant B order IDs | Threat scenario, risk owner |
| `C-BASELINE` | `AUTHZ-TENANT-01` requires permission check before every object read | Policy/control registry |
| `C-TIME` | Specific assessment period and production build/digest | Release record + runtime query |
| `C-EXCL` | Legacy export endpoint failed testing; open finding logged | Finding + owner; **not** PASS |

### 16.3. Decomposing the Assurance Argument

One viable structure:

- **G1:** Order-data access across identified flows does not breach tenant boundaries.
  - **G1.1:** Token and tenant identity binding is trustworthy in user flows.
  - **G1.2:** API object-level authorization is enforced.
  - **G1.3:** Cache/search paths do not return cross-tenant data.
  - **G1.4:** Export/background operations preserve tenant scope.
  - **G1.5:** Admin/support access is restricted and properly audited.
  - **G1.6:** Data paths, control drift, and changes are monitored.

The Context above clarifies the system and scope of each goal. If G1.4 lacks evidence, G1 must not be declared fully supported simply because G1.2 passes tests.

### 16.4. Context-Driven Test Matrix

| Test ID | Assertion | Scope/test data | Expectation |
|---|---|---|---|
| `T01` | Tenant A token cannot read tenant B order | User tokens A/B, read-by-ID API | 403/404 per contract; zero data leak |
| `T02` | Invalid token cannot access order | Invalid/expired tokens | Denied and appropriately audited |
| `T03` | Cache key never leaks cross-tenant response | Same logical key across A/B | Never receives wrong tenant's data |
| `T04` | Export job retrieves only authorized tenant data | Scheduled/background identity | Dataset matches tenant and privileges |
| `T05` | Support bypass requires authorization and audit trail | Authorized/unauthorized support actor | Narrow rights and traceable audit |
| `T06` | Direct DB access stays within policy | Workload IAM and support roles | Effective privileges match baseline |
| `T07` | Results apply to running release | Runtime image digest, config fingerprint | Matches tested release |
| `T08` | Sensitive-path logging achieves coverage | API/export/audit pipeline | Events hold identity, target, outcome and reach sink |
| `T09` | Error/failover paths do not drop authz | IdP unavailable/degraded, approved test setup | Does not fail open against policy |
| `T10` | Assets outside inventory are detected | Asset discovery/reconciliation | Scope gap opens finding |

### 16.5. Scoped Interpretation of Evidence

Suppose T01–T03 PASS in staging, yet export T04 lacks data lineage, support T05 lacks auditing, and production T07 lacks digest reconciliation.

**Inappropriate conclusion:**

> "Tenant isolation is completely proven."

**More appropriate conclusion:**

> "Object-access and cache test cases on the identified staging release produced policy-compliant results; sufficient evidence is lacking for exports, support access, and production runtime release. Overall assurance claim remains **PARTIALLY_SUPPORTED/UNKNOWN** across relevant branches. Additional testing and reconciliation are required before confirming full scope."

Exact conclusion tiers depend on approved reasoning rules and evaluation thresholds; no universal label set applies to every system.

## 17. Evidence Context and Conclusion Generalization Bounds

A check can pass yet fail to support a claim due to Context mismatch.

### 17.1. Common Mismatched Pairs

| Claim context | Proposed evidence | Why insufficient |
|---|---|---|
| Current production release | Staging config screenshot | Wrong environment |
| All cloud accounts | IAM export of one account | Wrong asset scope |
| Full audit period | Point-in-time snapshot | Does not prove operating effectiveness over period |
| Data restores within RPO | Backup job success | Does not prove restore or bounded data loss |
| All admin actions logged | One successful audit event | Does not prove data-source coverage |
| No cross-tenant access | Unauthenticated tests only | Missing authenticated attacker cases |
| Vendor support access revoked | Ticket marked "revoked" | Missing effective permission/session check |
| Tenant isolation includes exports | Tests covering only `GET /orders/{id}` | Missing export data path |

### 17.2. Context of an Evidence Record

A usable evidence record should include:

- `evidence_id`, `source_system`, `collected_at`.
- `asset_id`, `environment`, `tenant_scope`.
- `control_version`, `test_id`, `tool_version` where relevant.
- `event_time_range` or assessment period.
- `expected` and `observed`.
- `quality/coverage`, limitations, and missing data.
- `integrity/provenance` and access-controlled storage location.
- `reviewer`, `checked_at`, and scoped conclusion.

**Evidence timeframe and scope must intersect Context.** Expired tests or mismatched system types cannot automatically "chain" to support a claim.

### 17.3. Context Alignment Is a Verification Step of Its Own

Assess **claim–context–evidence alignment**:

1. Does evidence match the assertion type?
2. Same system/release/environment?
3. Same asset set and access paths?
4. Same assessment period?
5. Same policy/control baseline?
6. No deployment/config drift post-test?
7. Are unknowns and exclusions preserved during rollup?

When conditions misalign, require a **re-test** or dedicated applicability justification—never generalize blindly.

## 18. Context in a Disaster Recovery Assurance Case

Context applies well beyond authorization. For **disaster recovery**, a claim might be:

> "The checkout service can restore order-intake functionality within approved RTO with data loss not exceeding RPO."

Understanding this claim requires:

| Context | Content |
|---|---|
| Business function | Does "order intake" require completed payment? |
| BIA version | Approved RTO/RPO targets and minimum service level |
| Failure scenario | Zone loss, region loss, data corruption, or compromise |
| System scope | Primary, recovery region, DB, queue, identity, DNS, KMS |
| Data definition | What counts as a "confirmed" order and commit point |
| Recovery strategy | Failover, restore, data reconciliation, traffic routing |
| Temporal conditions | Peak load, third-party connections, backup retention |
| Trust assumptions | Primary fenced, backups uninfected, IAM usable |
| Security gates | Encryption, identity, network, audit, artifact provenance |
| Validation scope | Staging vs. production drill, tested traffic volume |

### 18.1. Evidence Cannot Outrun Context

Suppose a drill boots standby VMs in 12 minutes. If top-claim Context specifies **full business service restored in 60 minutes**, the 12-minute result supports only one piece. You must measure **DR declaration, access, restore, failover, data integrity, business journeys, and security gates** under the approved method.

Similarly, a 2-minute replication lag does not prove RPO if acknowledged transactions are lost or external payment states go unreconciled.

### 18.2. A Context Change Can Flip the Conclusion

If the BIA tightens RTO from 4 hours to 45 minutes, a 90-minute drill previously marked passing **no longer meets** the new criterion. The system did not suddenly break; **evaluation conditions shifted**. Version the claim/context, update test plans, and revise the conclusion.

## 19. Context for Third Parties, Compliance, and Shared Responsibility

Modern assurance cases routinely depend on external services and reports.

### 19.1. Example: Managed Database

Claim: "Data in the managed database is protected per organizational security objectives."

Context must state:

- Data, database instance, region, tenant, environment.
- Provider-operated service tier vs. customer-configured responsibilities.
- Encryption/key management scheme.
- Cloud IAM, network policies, backups, tenant database users, and auditing.
- Vendor report period/version and complementary customer controls.
- Organization-executed tests vs. items relying solely on vendor evidence.

A provider's independent report supports only controls and periods **within the report's scope**. It does not prove the customer configured database users, keys, logging, or retention properly.

### 19.2. Compliance Context

For a claim "the system meets compliance requirements," Context must capture:

- Requirement source and **effective version**.
- Legal entity, data types, systems, and jurisdictions determined applicable.
- Assessment scope, timeframe, and reporting period.
- Applicability interpretations approved by legal/compliance owners.
- Justified exclusions.
- Control mappings, tests, and evaluation criteria.

**A framework mapping is not legal compliance evidence.** When obligations carry specialized conditions, only competent authorities decide applicability interpretation; assurance case authors must not turn a brief context bullet into a legal conclusion.

### 19.3. Is Shared Responsibility Context or Claim?

A provider's shared-responsibility matrix can serve as **Context** defining "who must prove what." Yet asserting customer controls **operated** still requires customer evidence, and asserting provider controls **were verified** requires valid evidence within provider scope.

## 20. Managing Context Drift and Invalidating Changes

An assurance case can grow obsolete when context shifts even if claim text and evidence files never change.

### 20.1. Common Invalidating Changes

- Adding endpoints, API versions, data exports, or background jobs.
- Shifting from single-tenant to multi-tenant or altering tenant mapping.
- Adding cloud accounts, regions, clusters, or third-party processors.
- Changing IdP/federation, IAM policies, KMS, secret managers, or RBAC.
- Modifying database access layers, caches, search, queues, or data lineage.
- Altering security objectives, threat models, or risk acceptances.
- Changes in applicable laws, contracts, or framework versions.
- Changes in processed data types or user/admin groups.
- Incidents revealing flaws in prior trust boundaries or assumptions.
- Release/config changes after tests ran.
- Backup/DR architecture and recovery dependency shifts.
- Evidence expiration or collector/monitoring coverage loss.

### 20.2. Change Impact Analysis

```mermaid
flowchart TD
    A["Change to system / policy / threat / evidence"] --> B["Identify affected Context IDs"]
    B --> C["Identify dependent Goals and Strategies"]
    C --> D["Review assumptions + scope + baseline"]
    D --> E{"Can current evidence still support the claims?"}
    E -->|"Yes, with rationale"| F["Record scoped review and version"]
    E -->|"No / unknown"| G["Re-test, find gaps, open findings"]
    G --> H["Update claim / argument / evidence"]
    F --> I["Approve and publish scoped assurance status"]
    H --> I
```

Critically, **trace backward from Context to dependent claims**. If context node C1 underpins 12 claims, modifying C1 may trigger 12 reassessments rather than one diagram edit.

### 20.3. Evidence-Backed Drift Tracking

A continuous assurance workflow can:

1. Ingest architecture/IaC/runtime inventories and baseline versions.
2. Normalize IDs, environments, and asset relationships.
3. Compare against the approved Context register.
4. Detect new nodes/edges, scope shifts, or stale sources.
5. Assign owners and assess impact on claims/tests.
6. Decide whether to revalidate, revise, restrict conclusions, or accept risk.
7. Save evidence, review outcomes, and a new assurance case version.

Never delete a dependency merely because zero network traffic appeared during one trace; it might be a batch, startup, or DR path.

## 21. Context Review Template and Quality Criteria

Use the table below before endorsing an assurance case.

| Criterion | Review question | Action when unmet |
|---|---|---|
| **Clarity** | Are key terms defined? | Add glossary/context ID |
| **Scope precision** | Are assets, environment, data, actors, operations, and period clear? | Narrow claim or expand assessment |
| **Architecture accuracy** | Do diagrams and inventories reflect runtime? | Reconcile IaC, cloud/K8s, tracing |
| **Trust boundaries** | Are data/privilege paths mapped? | Add DFD/threat analysis |
| **Threat relevance** | Does threat model cover major in-scope behaviors? | Add threat scenarios and subclaims |
| **Baseline validity** | Are policy/control versions and approvers pinned? | Pin baseline, review applicability |
| **Responsibility** | Are owner and third-party duties clear? | Add RACI/shared responsibility |
| **Evidence alignment** | Do tests/evidence match Context and version? | Re-test or state limits |
| **Assumptions visible** | Are unverified premises separated from Context? | Create Assumption nodes and risk tracking |
| **Time validity** | Are evidence and conclusions still fresh? | Revalidate/mark stale |
| **Exceptions** | Do exclusions carry rationale, owner, and follow-up? | Open finding or separate claim |
| **Integrity/provenance** | Does Context cite source, author, timestamp, and history? | Add source refs and check access |
| **Reviewability** | Can an independent person reproduce mapping logic? | Add rationale, versions, evidence links |

### 21.1. Separate Context Status from Conclusion Status

Context may be `CONFIRMED`, `DECLARED`, `INFERRED`, `UNKNOWN`, or `STALE`. A Goal/Claim may be `SUPPORTED_IN_SCOPE`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `UNKNOWN`, or `REQUIRES_REVIEW`. These two status sets **are not identical**:

- Context CONFIRMED does not prove Goal SUPPORTED.
- Material Context UNKNOWN can render Goal UNKNOWN or restricted.
- Context STALE may force re-running previously PASSING tests.

Organizations define their own status labels, keeping semantics consistent across reports and metrics.

## 22. Automating Context Checks: What Is Possible and What Is Not

Structural consistency, versions, and scope can be automated to reduce manual errors.

### 22.1. Checks Well Suited to Automation

- Unique Context IDs with no dangling links to nonexistent Goals.
- Every top-level claim links to system/asset scope and assessment period.
- Every material context carries an owner and source reference or `UNKNOWN` status.
- No expired context may produce a current PASS conclusion.
- Evidence scope matches described environment, assets, and release.
- Critical external dependencies have assigned responsibility and verification plans.
- Asset inventory changes flag unreviewed Contexts.
- Policy version changes trigger revalidation alerts on impacted claims.
- Exclusions lacking owner/follow-up cannot hide beneath PASS.

### 22.2. Coverage and Freshness Check Pseudocode

```text
INPUT:
  assurance_case, context_register,
  asset_inventory, evidence_records, change_events

for each goal in assurance_case.goals:
    required_context = contexts_linked_to(goal)
    if required_context is empty:
        flag("MISSING_CONTEXT", goal)

    for each context in required_context:
        if context.owner is missing:
            flag("MISSING_OWNER", context)
        if context.status in ["UNKNOWN", "STALE", "CONFLICTING"]:
            flag("CONTEXT_REVIEW_REQUIRED", context)
        if context.scope conflicts with current asset inventory:
            flag("SCOPE_DRIFT", context)
        if a material change occurred after context.last_reviewed_at:
            flag("REVALIDATION_REQUIRED", goal)

    for each evidence in evidence_supporting(goal):
        if not matches(evidence, goal.scope, goal.period, goal.release):
            flag("EVIDENCE_CONTEXT_MISMATCH", goal, evidence)

report flags and owners
do not automatically conclude "secure" or "compliant"
```

This is **conceptual pseudocode**, not an executable tool. Production implementations require intricate version, time-window, and scope matching; reviewers must interpret the security meaning of each change.

### 22.3. Limits of Automation

Inspecting YAML alone cannot determine:

- Does the threat model cover all major risks?
- Is an exclusion defensible against legal obligations?
- Is a strategy argument strong enough for subclaims to entail the Goal?
- Does a vendor assurance report have sufficient authority and scope?
- Is evidence biased by sampling or incomplete sources?

Automation helps **surface conditions needing scrutiny** and **maintain traceability**, without replacing expert judgment and risk decisions.

## 23. Case Study: Conflicting Context Corrupts an Assurance Conclusion

**Hypothetical scenario:** a development team submits an assurance case claiming "all customer profile access is authorized." Attached Context shows `customer-profile-api v3` behind an API Gateway using shared authorization middleware. A 200-case positive/negative test suite PASSES.

Independent review reveals:

- A batch export job reads the database directly, bypassing the API Gateway.
- A legacy admin endpoint still runs on an internal subdomain.
- One legacy API branch trusts a client-sent tenant-ID header rather than extracting it from a verified token.
- Tests ran only in staging while production carries config overrides.
- Evidence omits image digests and collection dates; several control logs are missing.
- The threat model omitted service accounts holding cross-tenant export rights.
- The scope statement claims "all access paths" despite testing only public REST APIs.

### 23.1. Why Are These Severe Context Failures?

| Finding | Affected context | Argument impact |
|---|---|---|
| Batch export reads DB directly | System boundary / data flow | Goal "all access paths" is uncovered |
| Legacy admin endpoint | API surface / identity | Requires admin-path subclaims and tests |
| Client-controlled tenant header | Identity semantics | Tenant-binding assumption fails |
| Staging ≠ production | Environment / deployment | Results cannot generalize |
| Missing digest/time | Temporal/provenance | Evidence cannot bind to release |
| Missing service-account threat | Threat context | Argument decomposition likely incomplete |
| Scope "all" | Claim boundary | Conclusion overreaches checks |

### 23.2. Fixing the Assurance Case

1. **Temporarily restrict the conclusion** to actually tested API paths in the verified environment/version.
2. Add Context covering exports, admin endpoints, service identities, and production releases.
3. Convert the tenant-ID premise into a tested subclaim or governed Assumption instead of burying it in Context.
4. Update the threat model and add negative tests for newly surfaced paths.
5. Reconcile runtime inventories/IaC and identify bypass routes.
6. Tag evidence with exact source, timestamp, build digest, account/cluster, and assessor.
7. Open findings for gaps or broken behavior with owners and rechecks.
8. Re-review the top-level claim only after mandatory branches have sufficient support.

### 23.3. Honest Interim Conclusion

> "Existing tests partially support access-control claims on public REST endpoints in the defined staging environment. Initial Context omitted batch exports, legacy admin paths, identity semantics, and production configuration differences. Accordingly, the assurance goal 'all customer profile access paths are authorized' is currently **unproven**. Gaps have been logged as findings requiring additional tests and evidence."

This conclusion is scoped and truthful. **200 PASSING tests** cannot rescue a **poorly defined or under-contextualized claim**.

## 24. Common Pitfalls

1. **Writing Context like generic prose:** fails to clarify specific Goals or Strategies.
2. **Confusing Context with Evidence:** design diagrams do not prove controls work.
3. **Hiding unchecked premises inside Context:** turns assumptions into paper "facts."
4. **Omitting the System of Interest:** readers cannot tell which system was evaluated.
5. **Omitting time bounds:** using old-release evidence for current production.
6. **Leaving terms undefined:** "user," "tenant," "sensitive," and "secure" carry ambiguity.
7. **Covering apps while ignoring data copies:** caches, exports, backups, and logs get forgotten.
8. **Omitting admin and service-account flows:** testing only end-user public APIs.
9. **Assuming environments match:** staging and production differ in policies or resources.
10. **Assuming vendors own everything:** overlooking tenant configs and shared responsibility.
11. **Attaching threat tags without capabilities/attack paths:** threat context never informs tests.
12. **Shrinking scope to polish scores:** narrowing intended security objectives without approval.
13. **Context without source/owner:** nobody knows who verifies or when updates are needed.
14. **Ignoring conflicting sources:** trusting architecture slides over runtime evidence.
15. **Reusing one piece of evidence across all claims:** ignoring differences in scope, time, and objectives.
16. **Omitting exclusions:** top-level claims get misread as organization-wide guarantees.
17. **Failing to mark unknowns:** missing telemetry gets interpreted as zero violations.
18. **Lacking update triggers:** APIs, IdP, topology, and policies change while the case stays frozen.
19. **Conflating context and claim statuses:** counting Context CONFIRMED as Goal SUPPORTED.
20. **Skipping argument sufficiency reviews:** having Context and tests without proving subclaims entail the Goal.

## 25. Practice Exercise: Designing Context for an Assurance Case

**Scenario:** a multi-tenant e-commerce platform runs on cloud and Kubernetes, using a managed database, IdP, payment gateway, and auditing system. The security team proposes the top-level claim:

> "The platform assures customer data cannot be accessed unauthorizedly and recovers safely from incidents."

Initial observations:

| Code | Observation |
|---|---|
| A | Production API runs in two regions, yet tested image digest is unclear |
| B | REST API checks tenant authorization, while export jobs use a shared service account |
| C | Some PII is cached in Redis and written into logs |
| D | IdP issues tenant IDs; no tests verify middleware mapping yet |
| E | DB backups are encrypted, yet KMS permissions were never tested in the recovery region |
| F | Payment vendor supplied last period's assurance report; end-to-end failover untested |
| G | A new cluster lacks full audit collector coverage |
| H | Security policy recently changed admin access-review cadence |
| I | DR drill measured VM readiness, not business RTO/RPO |
| J | An internal support endpoint allows cross-tenant access under break-glass procedures |

### 25.1. Requirements

1. Define the **System of Interest** and at least three subclaims to keep the top-level claim from being overly broad.
2. Author at least **10 Context nodes** with ID, content, linked claims, source, and scope covering architecture, identity, data, threat, policy, and time.
3. Separate at least **three Assumptions** from Context; explain why each needs verification or governance.
4. Write a **Justification** for decomposing claims across data-access paths and recovery.
5. Draw a Goal–Strategy–Context–Evidence graph clearly depicting "in context of" relationships.
6. For B, C, and J, map trust boundaries and highlight data/privilege paths beyond the public REST API.
7. For A, G, and H, identify **temporal/context drift** and tests/evidence needing updates.
8. For D, design negative and positive tests checking token-to-tenant binding.
9. For E and I, specify context to test **RTO/RPO, backup integrity, KMS, data reconciliation, and security gates**.
10. For F, separate Context on vendor responsibility from each party's Evidence.
11. Build a **Goal → Context → Test → Evidence → Status → Gap** matrix for at least six assertions.
12. Write a 150–250-word assurance conclusion stating **what is proven, what is unproven, within which scope and timeframe, and who owns the gaps**.

### 25.2. Self-Assessment Hints

- **A:** bind runtime release/digest to test environments; otherwise evidence scope mismatches.
- **B:** public API tests never cover service accounts and export paths.
- **C:** data context includes caches/logs, not just DBs.
- **D:** stating the IdP "issues accurately" is an architectural assumption or subclaim needing testing.
- **E:** encrypted backups cannot assure recovery if keys/permissions are unavailable.
- **F:** vendor reports support only their scope and reporting period, never customer controls.
- **G:** missing auditing is an evidence/coverage gap, never proof of zero events.
- **H:** baseline shifts can invalidate prior conclusions.
- **I:** VM readiness is not business recovery; measure service function and data integrity.
- **J:** break-glass paths need claims, scoped privileges, approvals, and audits—never silent exclusion.

A strong solution connects **Claim → Context/Assumptions/Justification → Strategy → Evidence → Scoped conclusion**, surfaces `UNKNOWN` areas, and assigns re-verification owners.

## 26. Summary

**Context** makes an assurance claim **unambiguously understood and accurately assessed**. It describes **system, scope, terminology, architecture, data, identity, threat environment, security baseline, and timeframe**, keeping arguments bounded to defined subjects and conditions. Context **is neither proof of control completion nor a hiding spot for unverified premises**.

In `SECURITY_SECURITY_ASSURANCE`, Context must be governed as a **living** element of the assurance case: carrying IDs, owners, sources, versions, claim/evidence links, change-detection triggers, and review records. An accountable assurance argument concludes **only within verified scope, at verified times, against declared requirements and assumptions**. Whenever Context changes, the first question is not "Can we keep the PASS badge?" but **which claims are impacted, which evidence remains valid, which checks must rerun, and who owns the unproven parts**.

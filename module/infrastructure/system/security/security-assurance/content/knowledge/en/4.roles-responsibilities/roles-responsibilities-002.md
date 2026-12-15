# Security Architect: Roles and Responsibilities in Security Assurance

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **Security Architect** does, which decisions they are responsible for, and boundaries with other engineering, security, and governance roles.
2. Apply risk-based security architectural thinking: identifying assets, trust boundaries, data flows, threats, and control measures.
3. Translate security objectives into **verifiable architectural requirements**, and design controls along with selection rationale and alternatives.
4. Produce core artifacts: threat models, security architecture diagrams, control mappings, architecture decision records (ADRs), verification plans, and exception records.
5. Coordinate with engineering, AppSec, platform, risk owners, testing, and audit to ensure designs are realized and backed by appropriate evidence.
6. Practice reviewing the architecture of a Java/Spring Boot service featuring APIs, a database, a message broker, and external dependencies.

This lesson belongs to the **Roles and Responsibilities** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is to build an **evidence-based** approach to assess whether a system meets security objectives across risk analysis, requirements, security controls, testing, audits, and remediation. Therefore, a Security Architect's work does not stop at diagrams; architecture must produce decisions and requirements clear enough for other teams to **implement, verify, monitor, and reassess**.

## 2. Who Is a Security Architect?

A **Security Architect** is a role that designs and guides protective structures, principles, and mechanisms at the level of a system or collection of systems. They weigh business objectives, threats, trust models, risks, compliance requirements, operability, and cost to select an appropriate design.

A Security Architect typically must answer:

- **What are we protecting?** Which assets, data, identities, transactions, and availability properties matter?
- **What are we defending against?** Which abuse scenarios, entry points, dependencies, and failure conditions warrant attention?
- **How do we design it?** Where are trust boundaries, authorization, encryption, network segmentation, logging, recovery, and software supply chain controls placed?
- **How do we prove it?** Which controls are necessary, what methods can test them, and which artifacts are strong enough to support conclusions?
- **How do we maintain it?** Who owns controls, which changes trigger re-review, and what happens when the actual implementation drifts from the approved architecture?

A Security Architect may oversee **enterprise-wide platform architecture**, **solution architecture for a product**, or **application/cloud security architecture**. Scopes differ, but the common principle is embedding risk and verifiability into **design decisions** before flaws become difficult to fix in implementation and operations.

### 2.1. Avoid Confusion with Other Roles

| Role | Primary Focus | Relationship with Security Architect |
| --- | --- | --- |
| Enterprise Architect | Architecture of organizational capabilities and systems | Coordinates so security aligns with strategy and overall structure |
| Solution / Software Architect | Designing solutions meeting functional, quality, and integration requirements | Co-decides boundaries, APIs, data flows, and trade-offs |
| **Security Architect** | Designing protective structures and risk-based verification requirements | Specifies controls, limitations, architectural decisions, and required evidence |
| Security Engineer / AppSec Engineer | Building or supporting security control implementation; advising on secure coding | Gives feedback on feasibility, implementation, and detailed checks |
| Cloud / Platform Engineer | Designing, deploying, and operating environments, IAM, CI/CD, networking | Ensures baselines and proposed architectures work in real infrastructure |
| QA / Security Tester / Assessor | Building and executing tests, evaluating control effectiveness | Provides independent or reproducible evidence |
| CISO / Security Leadership | Strategy, policy, capabilities, priorities, and risk oversight | Sets governance requirements and helps resolve design conflicts |
| Service / Risk Owner | Owns product/risk, decides treatment options within authority | Accepts or escalates residual risk to authorized leadership |
| Auditor | Independent evaluation per audit scope and criteria | May inspect decisions, records, and control effectiveness |

**A Security Architect does not inherently hold authority to accept residual risk or sign off that all tests pass.** That authority must be allocated under governance policy. The architect is responsible for presenting risks, solutions, limitations, and substantiated recommendations; the risk owner is responsible for decisions within their authority.

## 3. Core Responsibilities and Expected Outputs

The architecture role should be described through **usable outputs** rather than merely the number of review meetings.

| Responsibility | Security Architect Actions | Inspectable Outputs |
| --- | --- | --- |
| Understand system and risk context | Identify assets, data flows, actors, trust boundaries, dependencies | Context diagrams, data-flow diagrams, assumptions |
| Threat modeling | Analyze attack scenarios, exploitation conditions, consequences | Threat model, scenario list, and risk linkages |
| Define security requirements | Translate objectives/risks into architectural requirements | Requirement IDs, acceptance criteria, mappings |
| Design controls | Propose layered defense, authorization, data protection, monitoring | Security architecture, control specifications, patterns |
| Decide trade-offs | Compare options across risk, cost, complexity, operations | ADR with rationale, assumptions, alternatives |
| Review changes | Inspect designs of APIs, data flows, identity, infrastructure, and integrations | Review records, findings, action owners |
| Support assurance | Specify claims, evidence, and tests needed to verify the design | Control-to-evidence matrix, acceptance criteria |
| Hand over to implementation | Coordinate defining owners and technical requirements for teams | Task lists, approved designs, control operations |
| Track architectural drift | Check whether design and production reality remain aligned | Architectural risk register, drift findings, reassessment |
| Support incident response | Analyze root causes at trust boundary and control design levels | Architectural change recommendations, supplemental ADRs, retest scope |

A Security Architect may directly write prototypes, rules, or illustrative code to reduce misinterpretation risk. However, **role effectiveness is measured by the quality of architectural decisions and how accurately controls operate**, not the number of diagrams or slides.

## 4. When Does the Security Architect Engage in the Assurance Lifecycle?

Good security design needs to appear at requirements definition and be updated whenever the system changes.

| Phase | Security Architect Activities | Evidence or Artifacts |
| --- | --- | --- |
| Product initiation | Identify scope, critical assets, assumptions, and system boundaries | Context diagram, asset inventory, scope |
| Risk analysis | Participate in threat modeling, identify attack paths and control points | Threat scenarios, risk mapping |
| Solution proposal | Select identity model, data protection, network/service boundaries, resiliency | Security architecture, ADRs |
| Assurance planning | Design verifiable requirements and control evaluation criteria | Requirement/control/evidence matrix |
| During development | Review PRs with sensitive changes, advise on implementation, update ADRs as needed | Design reviews, change log, findings |
| Testing and audit | Explain design assumptions, highlight test coverage/gaps, assist evidence reconciliation | Evidence references, review comments |
| Pre-release | Reconcile approved architecture against build, config, and open findings | Conformance review, residual-risk advice |
| In operations | Assess drift, incidents, dependency, permission, and topology changes | Reassessment, updated design/evidence |
| System retirement | Design integration shutdown, privilege revocation, data retention/deletion, and keys | Decommissioning controls, verification |

The architect **cannot confirm system assurance from design alone**. A diagram showing an “AuthZ” control does not prove the production API actually enforces object-level authorization. Corresponding implementation and testing evidence is required.

## 5. First: Understand Context and Draw Trust Boundaries

Security architecture flaws often stem from **false assumptions about data sources and trusted parties**. Therefore, before selecting technologies, one must map the system and ask across which boundaries data, identities, and privileges travel.

Example architecture of a money transfer service built with Spring Boot:

```mermaid
flowchart LR
    U["User / Mobile App"]
    WAF["Edge / API Gateway"]
    IDP["Identity Provider"]
    API["Transfer API - Spring Boot"]
    DB[("Transaction Database")]
    MQ["Message Broker"]
    WKR["Transfer Worker"]
    PAY["Payment Partner"]
    LOG["Log / SIEM"]
    SEC["Secret / Key Manager"]

    U -- "HTTPS: request + access token" --> WAF
    WAF --> API
    API -- "validate issuer, audience, signature" --> IDP
    API --> DB
    API -- "event with identity" --> MQ
    MQ --> WKR
    WKR --> PAY
    API -. "security events" .-> LOG
    WKR -. "security events" .-> LOG
    SEC -. "issues credentials by workload identity" .-> API
    SEC -. "issues credentials by workload identity" .-> WKR
```

This diagram serves architectural discussion; the “validate” arrow does not mean every system must call the Identity Provider over the network for each request. For tokens whose signatures can be verified locally, the API can validate using managed public keys and trust metadata, while maintaining key rotation and token lifetime policies.

Zones that must be clearly identified include:

- **Untrusted zones:** clients, internet inputs, webhooks, externally supplied data.
- **Identity boundaries:** how the gateway and backend determine caller, tenant, scope, role, and service identity.
- **Service boundaries:** API to worker, database, broker; the backend must not implicitly trust all data arriving from the internal network.
- **Data ownership boundaries:** accounts of user A/B, tenant X/Y, sensitive data, and keys.
- **Partner boundaries:** connection credentials, security contracts, webhook verification, timeouts, and anti-replay mechanisms.
- **Administrative boundaries:** who can modify IAM, pipelines, secrets, configurations, and logs.

For each flow, the Security Architect should document **which identity is used, by what mechanism trust is established, which attributes serve as the source of truth, and what happens when a step fails**.

## 6. Structured Threat Analysis

**Threat modeling** is the activity of identifying and prioritizing scenarios that can defeat security objectives. The Security Architect typically leads or facilitates this activity with product owners, developers, AppSec, operations, and domain experts.

Practical workflow:

1. **Identify objectives and assets:** money, personal data, tokens, transaction state, recoverability.
2. **Map data flows and trust boundaries:** client requests, broker events, authentication flows, partner webhooks.
3. **Identify actors and capabilities:** regular users, holders of leaked tokens, compromised service accounts, privileged insiders.
4. **Formulate scenarios:** identity spoofing, reading unauthorized data, tampering with events, creating duplicate transactions, disabling logging.
5. **Assess risk:** likelihood, impact, realistic conditions, and existing controls.
6. **Propose mitigations:** structural changes, added controls, adjusted boundaries, or removing excessively risky features.
7. **Link requirements and verification:** assign IDs, owners, and testable conditions.
8. **Reassess on change:** when new actors, data flows, or trust boundaries emerge.

STRIDE is a question-prompting tool, not a complete assurance checklist:

| STRIDE | Questions in Transfer Architecture | Example Controls |
| --- | --- | --- |
| Spoofing | Can a client or worker impersonate another principal? | Token validation, workload identity, mTLS where required |
| Tampering | Can events and transaction parameters be modified without authorization? | Authorization checks, data constraints, integrity protection |
| Repudiation | Can we tell who initiated, modified, and approved an order? | Consistent audit logs, time sync, correlation IDs |
| Information disclosure | Can APIs/logs/errors leak balances, PII, or secrets? | Least privilege, masking, data classification, encryption |
| Denial of Service | Does high load or dependency failure take down the entire service? | Rate limiting, queue bounds, timeouts, circuit breakers, capacity |
| Elevation of privilege | Can users/workers exceed assigned permissions? | Object-level authorization, deny by default, minimal scopes and IAM |

One should not stop at “the API already uses JWT so it is secure.” JWT solves only part of authentication and attribute transmission; **authorization checks for operations on specific objects** still must be designed and verified.

### 6.1. Threat Model Scenario Template

| Field | Example |
| --- | --- |
| ID | TM-TRANSFER-01 |
| Asset | Source account and transactions |
| Actor | Authenticated user who does not own the account |
| Entry point | `POST /api/transfers` |
| Preconditions | Actor knows or guesses another person's accountId |
| Attack path | Sends unauthorized accountId; API only checks whether the token is valid |
| Impact | Unauthorized transfers created, account information leaked |
| Requirement | REQ-AUTHZ-01: verify permissions on source account server-side |
| Control | CTRL-AUTHZ-01: per-object authorization check at service boundary |
| Verification | Test user A/B, token missing scope, revoked permissions, indirect call paths |
| Residual risk | Depends on permission mapping mechanism and revocation sync speed |
| Owner | Service/Risk Owner coordinating with Engineering and Security |

A scenario has value when **findings or tests can be traced directly back to it**.

## 7. Translating Risks into Security Requirements and Controls

The Security Architect must convert vague statements like “secure the data” or “secure API” into requirements that can be designed, implemented, tested, and monitored.

Common traceability chain:

```mermaid
flowchart LR
    GOAL["Security objective"] --> RISK["Risk scenario"]
    RISK --> REQ["Measurable requirement"]
    REQ --> CTRL["Control / design"]
    CTRL --> TEST["Verification method"]
    TEST --> EV["Version-bound evidence"]
    EV --> CLAIM["Claim evaluation / residual risk"]
```

Example traceability matrix:

| Risk | Requirement | Control Design | Proposed Evidence |
| --- | --- | --- | --- |
| R-01: unauthorized account access | REQ-01: all account operations must authenticate and authorize on the object | AuthN at boundary, AuthZ at service layer, deny by default | Route/service mapping review, user A/B negative tests |
| R-02: leaked token or secret | REQ-02: secrets must not be stored in code or logs; workloads hold minimal permissions | Managed secret store, short-lived credentials, restricted IAM | IaC review, secret scan, runtime permission and rotation checks |
| R-03: duplicate event processing | REQ-03: one business command must not cause duplicate financial impact | Idempotency key, transaction boundary, and duplicate handling | Integration tests for retries, concurrency, failure injection |
| R-04: undetected unauthorized actions | REQ-04: sensitive events and authorization failures must be investigable | Security event schema, centralized logs, alerts, correlation | Actual log checks, alert simulation, triage drill |
| R-05: service outage due to failing dependency | REQ-05: system has degrade/restore mechanisms matching objectives | Timeouts, bounded retries, circuit breaker, backup/restore | Resilience tests, restore exercise, operational runbook |

**A good requirement** specifies the subject, condition, expectation, and boundary. For example: “When a user lacks permission on the source account, the API must reject the transfer before modifying data or emitting events” is easier to verify than “good authorization.”

The design must also specify **failure behavior**. If the secret store, identity provider, or broker loses connectivity, does the system fail closed or degrade, which operations may continue, and what evidence is needed to trust that failure handling does not corrupt transaction integrity?

## 8. Design Principles a Security Architect Should Use

No single pattern fits every system. These principles help create explainable and verifiable solutions:

| Principle | Design Meaning | Verification Method |
| --- | --- | --- |
| Least privilege | Identities hold only permissions needed for the job | IAM review, out-of-scope permission testing |
| Deny by default | Without explicit permission, access is denied | Negative authorization tests |
| Defense in depth | Failure of one control does not collapse all protective layers | Bypass scenario analysis and multi-layer checks |
| Separation of duties | Separate creators, approvers, and operators of sensitive changes where appropriate | Permission review and audit trail |
| Secure by design/default | Secure configuration is the default behavior | Initial deployment config checks, negative tests |
| Minimize attack surface | Restrict unnecessary endpoints, permissions, protocols, and data | Asset/endpoint inventory, network policies |
| Assume compromise | Design to limit blast radius when an identity/host is compromised | Permission segmentation, rotation, containment exercises |
| Explicit trust boundaries | Verify identity, authorization, and data integrity where needed | Data flow review and cross-boundary tests |
| Observability and recoverability | Detect drift and recover under realistic conditions | Alert tests, backup/restore, incident tabletops |
| Testability | Every critical control has an effective testing method | Acceptance criteria and evidence mapping |

One balance point: adding more control layers can increase complexity and make the system harder to operate. The Security Architect must present **risk reduction benefits, operational overhead, and usage conditions** when selecting an option.

## 9. Designing Identity, Authentication, and Authorization

Three concerns must be kept distinct:

- **Identity:** which principal is requesting, and does that identity belong to a user, machine, service, or tenant?
- **Authentication (AuthN):** is there valid proof that the principal matches the claimed identity?
- **Authorization (AuthZ):** is that principal permitted to perform this specific action on this resource in this context?

For Java/Spring Boot APIs, the Security Architect must decide:

1. Who issues tokens, and under what model does the API verify signature, issuer, audience, lifetime, and revocation status?
2. Which boundaries use user identity, and which use service/workload identity?
3. Are permissions RBAC, ABAC, ownership-based, relationship-based, or a combination?
4. How many sensitive endpoints exist, and are there any paths bypassing authorization checks?
5. What is the source of truth for authorization data, and how are permission changes/revocations propagated?
6. What happens if the permission lookup system is unavailable?
7. Which actions must emit security events, require step-up verification, or need additional approval?

### 9.1. Example: Checking Permissions on the Source Account

**Design flaw:** the client passes `accountId` and the backend only verifies a valid access token, then uses `accountId` to transfer funds. An authenticated user can guess another account and call the API.

**Correct architectural requirement:** the backend must identify the caller from the **authenticated** identity, query the permission relationship with the source account at the business execution point, and reject before any state mutation.

Illustrative pseudocode, not a complete implementation:

```java
public TransferResult createTransfer(
    AuthenticatedPrincipal principal,
    TransferCommand command
) {
    Account source = accountRepository.getById(command.sourceAccountId());

    if (!authorizationService.canTransferFrom(
            principal.subjectId(), source.id(), command.amount())) {
        securityEvents.recordDeniedTransfer(
            principal.subjectId(), source.id());
        throw new AccessDeniedException("Transfer not permitted");
    }

    return transferService.executeIdempotently(command, principal.subjectId());
}
```

The Security Architect does not need to prescribe exact class or method names, but must require that **the authorization checkpoint cannot be bypassed** via other APIs, batch jobs, or message consumers. Policies must align with the business model and support independent testing.

Reasonable evidence: data-flow design review, entry-point review, integration tests for account owners and unauthorized users, post-revocation tests, worker call-path tests, and configuration evidence on the release candidate.

### 9.2. Authorization in Multi-Tenant Systems

For multi-customer SaaS, the tenant must be treated as a critical data boundary:

- Verify tenant from a trusted identity source; do not trust arbitrary client-supplied headers or parameters.
- All sensitive queries must filter/verify that resources belong to the right tenant.
- Cross-tenant service accounts must have documented permissions and special justification, logged and reviewed.
- Cache keys, object storage paths, search indexes, and event subscriptions must preserve tenant isolation.
- Thoroughly test cross-tenant scenarios, including bulk APIs, exports, background jobs, and logs.

A control at the API gateway may be insufficient if internal workers or backends still allow direct retrieval of another tenant's data.

## 10. Data Protection and Cryptographic Design

The Security Architect must embed **data classification and the data lifecycle** into architectural decisions:

| Data Lifecycle Stage | Design Questions | Example Controls / Evidence |
| --- | --- | --- |
| Collection | Is this data needed? Through which channel is it ingested? | Data minimization, input validation, TLS review |
| Transit | Does it cross untrusted zones or partners? | TLS/mTLS as needed, certificate validation, network review |
| Processing | Who can view plaintext data, and where is it processed? | RBAC/ABAC, process isolation, access logs |
| Storage | Are there encryption, access, and backup constraints? | Encryption at rest, IAM, key inventory, storage tests |
| Logging / monitoring | Could logs accidentally contain tokens, passwords, or PII? | Structured logging, masking tests, log access policy |
| Sharing | What portions may vendors/third parties view? | Data flow review, contracts, and permission checks |
| Retention / deletion | When must it be deleted, and do copies remain in backups? | Retention schedule, deletion verification, backup policy |
| Recovery / retirement | Does recovery preserve confidentiality and integrity? | Restore drills, key recovery, secure decommissioning |

One must distinguish **encryption** from **key management**. Encrypting data while placing keys in the same repository or granting decryption permissions to all workloads may fail to reduce risk adequately.

Decisions must specify: which system or service holds keys; who is authorized to use, rotate, and revoke them; how certificates are managed; conditions for plaintext access; fallback plans and key recovery capabilities. Specific algorithms and configurations must rely on current standards and platform capabilities, avoiding custom cryptographic algorithms.

**Assurance evidence:** encryption configuration on the target environment, key usage permission review, testing confirming no data leaks via errors/logs, and appropriate rotation and recovery evidence.

## 11. Service-to-Service, Cloud, and Network Security

A microservices system may use network segmentation, private networking, or a service mesh, but **residing in a private network does not mean every service is trustworthy**.

The Security Architect evaluates:

- **Workload identity:** identifying calling services via dedicated identities, managing certificate/token lifecycles.
- **Internal authentication and authorization:** restricting which services may call which endpoints; not relying solely on IP.
- **Network policies:** opening only required flows, enforcing ingress/egress controls, avoiding unrestricted default communication.
- **Infrastructure as Code:** policies, identity permissions, storage, and endpoints reviewed and checked before deployment.
- **Zero Trust principles:** verifying identity, permissions, and context at each appropriate boundary; avoiding the misconception that “Zero Trust” is just buying a single product.
- **Resilience:** timeouts, retries, circuit breakers, bulkheads, idempotency, queue length bounds, backpressure.
- **Operational access:** privileged access paths, break-glass accounts, emergency procedures, and audit logs.

A trade-off example: a service mesh can standardize mTLS and part of policy enforcement, but adds components requiring operations and upgrades. If a small organization lacks mesh operational maturity, solutions built on existing platform capabilities, clear identities, and policies may fit better. Decisions must document **risk reduction, overhead, failure modes, and operational responsibilities**.

## 12. Secrets, Dependencies, and Software Supply Chain

Security architecture also covers software provenance and operational mechanics:

- **Secrets:** never store keys/passwords in code, images, or logs; use appropriate secret management, grant least privilege, enforce rotation and revocation.
- **Dependencies:** identify components, distribution sources, update mechanisms, relevant vulnerability assessments, and impact scope.
- **Build artifacts:** link source, pipeline, version, dependencies, and artifacts promoted to production; restrict release modification privileges.
- **CI/CD:** branch and environment permissions, secret/IaC/dependency checks, protection of pipeline credentials.
- **Provenance and SBOM:** use where appropriate to understand components and origins; an SBOM alone does not verify code is free of vulnerabilities.
- **Third parties:** evaluate dependencies on IdPs, cloud, payment providers, and related risk governance obligations.

The Security Architect does not necessarily operate every scanner; they decide the **supply chain trust model and minimum evidence required from pipelines, vendors, and deployment teams**.

## 13. Monitoring, Detection, Response, and Recovery Capabilities

A preventive control can fail. Architecture must anticipate **detection, response, and recovery** capabilities, not just blocking:

1. Define security events to emit: logins, permission changes, denied access, sensitive operations, privileged usage, secret changes.
2. Design correlation IDs and event chains to trace a transaction across API, broker, worker, and partners.
3. Strip secret data from logs; specify who has read/modify access and retention periods.
4. Design alerts around high-impact scenarios rather than raw log volume.
5. Analyze behavior when monitoring fails: does the system continue processing without audit trails, and under what conditions is that acceptable?
6. Design isolation, credential revocation, feature disabling, and safe-mode switching mechanisms.
7. Establish backup, recovery, and RTO/RPO requirements aligned with service objectives and verify via drills.

Example: a transfer system logs incoming requests but fails to propagate `transactionId` to the worker. An erroneous transaction may be detected, yet tracing its origin becomes difficult. The Security Architect must design **traceability across components**, standardize event schemas, and mandate end-to-end log chain testing.

**Assurance here requires behavioral testing**, not just confirming “logging is configured.” One can generate test events, observe their path to the monitoring system, measure triage readiness, and verify response procedures.

## 14. Architecture as a Verifiable Argument

Diagrams express design **intent**. Assurance must prove that intent becomes reality for a specific version.

The Security Architect contributes to the **Claim – Argument – Evidence** record:

- **Claim:** the expected security requirement, e.g., “All transfers can only be created by an authorized principal.”
- **Argument:** design rationale: identity is verified at ingress; permissions are checked in business logic; no valid bypass path exists; events carry identity.
- **Required evidence:** threat model review, security requirements, code/config review, user A/B integration tests, negative tests, deployment configuration, and behavioral logs.
- **Assumptions/limits:** token model, accuracy of permission data, tested environments and versions, dependent services.
- **Residual risk:** untested cases or open findings, paired with authorized decision-makers.

Example:

| Claim | Supporting Architecture | Additional Evidence from Other Teams | If Evidence Fails |
| --- | --- | --- | --- |
| Only authorized users can transfer money | AuthN at entry, account AuthZ in service | Integration tests, actual code and production policy review | Open finding; fix and retest; assess residual risk |
| No duplicate debits on redelivery | Idempotency and transactional boundaries | Concurrency retry, failover, and reconciliation tests | Revisit transaction architecture and release gate |
| Secrets do not leak via pipeline/logs | Managed secret store, RBAC, logging policy | Secret scan, IAM review, runtime checks | Remediate, rotate if needed, assess impact |
| Sensitive actions are investigable | Event schema + correlation + central logs | Test events, audit logs, tabletop | Update logging design, recheck alerts/runbooks |

When an assessor discovers a flaw, the architect must answer a critical question: **is this an implementation deviation from the design, or is the design decision itself insufficient to control the risk?** The remediation differs. For implementation drift, fix code/config and retest. For design flaws, update the threat model, requirements, ADRs, control scope, and test plan.

## 15. Artifacts to Maintain and ADR Example

A usable security architecture dossier typically includes:

| Artifact | Minimum Content | Why Needed for Assurance |
| --- | --- | --- |
| Context & data-flow diagrams | Components, actors, entry points, data, trust boundaries | Defines what lies within claim scope |
| Threat model & risk mapping | Scenarios, assumptions, priorities, owners | Prevents testing easy-to-measure items while missing core risks |
| Security requirements | ID, description, pass criteria, priority | Converts abstract goals into testable requirements |
| Security control design | Placement, logic, failure behavior, owner | Ensures teams understand what to implement |
| Architecture Decision Record (ADR) | Context, choice, alternatives, risks, impacts | Enables traceability of why a solution was chosen |
| Assurance / verification mapping | Claim, evidence type, test, version, limits | Helps assessors build plans and conclusions |
| Architecture review findings | Issues, impact, owner, action, status | Prevents “reviewed” status with no one fixing gaps |
| Deployment conformance evidence | Proof that code/config matches approved design | Distinguishes design from running system |
| Operational handover | Monitoring, alerts, rotation, recovery, triggers | Sustains controls post-release |

### 15.1. Architecture Decision Record (ADR) Template

The following ADR is an illustrative example and **holds no approval validity for a real project**:

```yaml
id: ADR-SEC-012
title: "Object-level authorization for transfer accounts"
status: proposed
scope:
  service: transfer-api
  data: [account, transfer]
  version: "<target-release>"
context:
  goal: "Prevent users from operating on accounts they are not authorized for"
  risks: [R-01]
  assumptions:
    - "API has an authenticated caller identity"
    - "Account permission relationship data is trustworthy"
alternatives:
  - option: "Check permissions only at the API Gateway"
    limitation: "Insufficient per-account authorization context"
  - option: "Check permissions at the service layer"
    advantage: "Can evaluate principal, resource, and business context"
decision: "Enforce authorization at the service layer with deny-by-default"
controls: [CTRL-AUTHZ-01]
requirements: [REQ-AUTHZ-01]
failure_behavior: "Deny if authorization cannot be verified"
verification:
  - "Review all transaction creation paths"
  - "Integration tests for authorized and unauthorized cases"
  - "Test permission revocation and background processing paths"
evidence_location: "<protected-artifact-link>"
operational_owner: "<role-or-team>"
architect_reviewer: "<role-or-id>"
risk_owner: "<role-or-id>"
tradeoffs:
  - "Adds a policy lookup step; must measure latency and cache invalidation"
reassessment_triggers:
  - "New transaction creation flow added"
  - "Change to authorization data source or tenant model"
```

An ADR should not merely state “chose X because X is safer.” It must explain **why a specific risk is reduced**, what conditions invalidate the decision, and who is accountable for monitoring those conditions.

### 15.2. Architecture Review Checklist Template

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Scope | Are current-version diagrams and dependency boundaries available? | Complete components, data flows, and owners |
| Identity | Is caller verification enforced at all entry points? | AuthN model, tests, and failure behavior |
| Authorization | Can resource permissions be bypassed via background/internal APIs? | Policies and negative tests across all paths |
| Data protection | Can sensitive data enter logs/caches/exports unexpectedly? | Data classification, masking, access rules |
| Secrets and keys | Are least privilege, rotation, revocation, and audit enforced? | Secret/key policy, IAM evidence |
| Availability | Are timeouts/retries/failovers handled safely? | Failure scenarios, RTO/RPO, resilience tests |
| Detection | Are events sufficient to detect/investigate abuse? | Event schema, alert tests, and runbooks |
| Supply chain | Are artifacts/dependencies/deploy permissions controlled? | CI/CD controls, provenance as needed |
| Assurance | Does each critical claim have an appropriate verification method? | Traceability matrix and evidence plan |

## 16. Collaboration and Authority Within Teams

A Security Architect succeeds when enabling stakeholders to **make decisions and execute**, not when every ticket waits on one individual's sign-off.

Simple illustrative RACI matrix; **R** = Responsible, **A** = Accountable within task scope, **C** = Consulted, **I** = Informed. This is an illustrative template to adapt to actual organizational authority.

| Activity | Security Architect | Solution Architect / Engineering Lead | AppSec / Assessor | Platform / Operations | Service / Risk Owner |
| --- | --- | --- | --- | --- | --- |
| Threat model for major change | **R** | C | C | C | **A** |
| Design controls and write ADR | **R** | **A** | C | C | I |
| Implement controls in code | C | **A/R** | C | C | I |
| Deploy IAM, network, secrets | C | C | C | **A/R** | I |
| Test control effectiveness | C | C | **A/R** | C | I |
| Remediate product findings | C | **R** | C | C | **A** |
| Accept residual risk | C | C | C | C | **A/R** |
| Reassess after architectural change | **R** | C | C | C | **A** |

Do not let RACI labels obscure governance boundaries: in some cases testing/assessors require independence; release or risk acceptance authority may sit higher per policy. The Security Architect must still **escalate** when identifying risks exceeding thresholds.

### 16.1. Collaborating Through Specific Questions

- **With Product/Business Owner:** What is the impact if a control fails? Which users may perform what actions? What are non-negotiable conditions?
- **With Software/Solution Architect:** Where are new boundaries? Why synchronous vs. asynchronous? Which paths might bypass controls?
- **With Engineering:** Which requirements are hard to implement? How to design fail-closed behavior and test failure cases?
- **With Platform/SRE:** Do actual production config, identity, and networking match the ADR? Who operates rotation, alerts, and restores?
- **With AppSec/Assessor:** Which claims do current tests substantiate? Where are negative tests missing or reliant on assumptions?
- **With Risk Owner/CISO:** Are residual risks and trade-offs presented clearly enough for a decision?
- **With Audit:** Are evidence provenance, applicability boundaries, and decision records reproducible?

## 17. Architecture Review by Risk Level and Change Threshold

Effective reviews should have **triggers**, standardized inputs, and concrete outputs; they should not turn into rubber-stamp meetings.

### 17.1. When Is Re-review Mandatory?

- Adding or changing authentication, authorization, or tenant isolation mechanisms.
- Creating a new entry point, new API, webhook, or external data flow.
- Moving sensitive data to a new service, cloud account, partner, or region.
- Changing retention/encryption/key mechanisms, secrets, network policies, or privileged access.
- Modifying retries, queueing, transaction boundaries, or backup/restore for critical functions.
- An incident, new architecture-related vulnerability, or finding showing a control failed.
- Changing a critical dependency: Identity Provider, message broker, payment provider, or operational vendor.
- Evidence of production drift from the reviewed design.

For minor changes not affecting trust boundaries or critical controls, teams can use approved patterns and lightweight reviews. For high-impact changes, deep threat modeling and review are required.

### 17.2. Sample Review Workflow

```mermaid
flowchart TD
    A["Proposed change / design"] --> B["Identify scope, data, trust boundaries"]
    B --> C{"Affects major risks or critical controls?"}
    C -- "Minor" --> D["Check against approved pattern / checklist"]
    C -- "Yes" --> E["Threat modeling, security requirements, ADR"]
    D --> F["Evaluate design evidence and action items"]
    E --> F
    F --> G{"Issues resolved?"}
    G -- "Not yet" --> H["Assign owner, revise design, or escalate risk"]
    H --> F
    G -- "Eligible" --> I["Hand over requirements to engineering, test, operations"]
    I --> J["Verify implementation and update evidence"]
    J --> K["Monitor drift, incidents, and new changes"]
    K --> B
```

Review results must record date, design version, claims reviewed, conditions, findings, remediation owner, and re-verification milestone. “Approved” without scope and conditions can lead to mistaken assumptions of permanent approval.

### 17.3. Challenge Rights and Exceptions

When disagreements arise, the architect presents options, risks, feasibility, and evidence. If the product owner wants to go against recommendations, the decision must pass through the **authorized risk acceptance mechanism**, complete with expiration and compensating controls where appropriate. The Security Architect does not unilaterally delete findings from records just because a deadline shifts.

## 18. Case Study: Design and Assurance for a Money Transfer Platform

### 18.1. Scenario

A team develops a Java/Spring Boot system allowing users to create and track money transfers. A public API receives orders, saves transactions to a database, and emits events to a worker; the worker contacts a payment partner. A new version enables **recurring scheduled transfers**.

Business requirements:

- Only the account owner or an authorized delegate may create, edit, or cancel transfer schedules.
- A schedule executes only once per expected time, even if the broker redelivers events.
- All schedule modifications are traceable for investigation.
- Partner outages must not lose state or cause unauthorized duplicate transactions.

### 18.2. Security Architect Defines Trust Boundaries

- Client → API: untrusted input; requires AuthN, input validation, and account-level AuthZ.
- API → database: write privileges and transaction state; requires integrity and transaction boundaries.
- API → broker → worker: messages may be delayed, duplicated, or out of order; requires idempotency, validation, and service identity.
- Worker → partner: cross-organization link; requires partner authentication, timeouts, and reconciliation mechanisms.
- Service → logging: sufficient logs for investigation without leaking secrets or PII.

### 18.3. Selecting Controls and Verification Conditions

| ID | Architectural Decision | Verification Conditions | Implementation Ownership |
| --- | --- | --- | --- |
| SEC-01 | Service-layer AuthZ for all schedule operations | A edits only A's schedule; B is denied, including via batch/secondary APIs | Engineering |
| SEC-02 | Business-operation idempotency, not just HTTP request idempotency | Retries, duplicate events, and parallel runs cause no double financial impact | Backend / DB / Worker |
| SEC-03 | Correlation ID across request → event → worker → partner | A transaction's event chain can be reconstructed from logs without exposing secrets | Engineering / SRE |
| SEC-04 | Workload identity and least privilege for worker | Worker cannot modify user accounts outside job scope | Platform / Security |
| SEC-05 | Bounded timeouts/retries and reconciliation mechanism | On partner timeout, system records uncertain state, avoiding uncontrolled re-execution | Engineering / Operations |
| SEC-06 | Security regression in pipeline and target config review | Tests and scans tie to exact build/commit; target config does not bypass controls | Engineering / QA / Platform |

**Design subtlety:** idempotency alone does not solve all “exactly once” risks with external services. The Security Architect must analyze transaction boundaries, retry behavior, duplicate suppression, reconciliation, and behavior when it is uncertain whether the partner executed the transaction. Claims must be stated accurately to the degree the system can prove.

### 18.4. Finding During Testing

An assessor discovers that two events with the same idempotency key, processed concurrently by two workers, occasionally still send two instructions to the partner. This result indicates:

1. The **claim** “never sends duplicate payment instructions” is not substantiated under concurrency scenarios.
2. Design must assess whether duplicate checks are atomic or constrained by an appropriate consistency mechanism.
3. Engineering fixes the implementation; the Security Architect updates the ADR and failure model if architectural decisions change.
4. QA/AppSec retests with race/retry scenarios on the target build and stores evidence.
5. The Service/Risk Owner evaluates residual risk; the release gate decides per thresholds and authority.

If the finding is purely a coding bug, the ADR may not need major changes. If the architecture cannot satisfy the requirement under failure conditions, the architecture must be revisited before proceeding.

### 18.5. What Happens After Release?

Suppose the payment partner updates their API to return timeouts with indeterminate execution status. The Security Architect and service owner must **reassess retry and reconciliation assumptions**. Previous evidence regarding the partner API may no longer suffice for claims around transaction integrity.

This is a long-term duty of the architecture role in **continuous security assurance**, not a task that ends when the design document is signed.

## 19. Criteria for Evaluating Security Architect Effectiveness

Do not measure the architect role solely by ADR count or meeting count. More useful signals include:

| Metric / Signal | Value | How to Avoid Misinterpretation |
| --- | --- | --- |
| Critical risks with mitigating architecture and owner | Ability to turn threat scenarios into accountable measures | Having an ADR does not prove the control runs properly |
| Controls with matching requirements and tests/evidence | Built-in verifiability from design | Listed tests might not have run or lack coverage |
| Reviews prior to trust boundary changes | Brings security decisions in at the right time | “100% reviewed” can still be superficial rubber-stamping |
| Recurring findings caused by design flaws | Identifies weak patterns or assumptions needing root fixes | Classify root causes accurately; do not blame architecture for every code bug |
| Drift from architecture to production | Ability to implement and maintain conformance | Must verify reality, not rely on diagrams |
| Turnaround time on high-risk architecture decisions | Ability to support delivery while maintaining security standards | Do not trade off quality by approving too hastily |
| Reassessment triggers processed | Ability to keep assurance valid | Must factor in risk level and change scope |

Traits of an effective Security Architect:

- **Explains trade-offs** to both engineering and business; does not merely say “not secure.”
- **Ties every recommendation to risks and objectives**; specifies how to prove controls work.
- **Provides reusable patterns** when multiple teams face similar scenarios, without forcing one template onto every risk.
- **Pragmatic about operations:** who rotates keys, responds to alerts, recovers, and updates policies?
- **Maintains transparency:** explicitly states limitations, untested areas, dependencies, and risk acceptance authority.
- **Collaborates effectively:** helps developers understand requirements, assessors know what to verify, and owners make informed decisions.

## 20. Common Mistakes and How to Improve

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Drawing architecture only conceptually | Unclear where controls sit and who implements them | Attach trust boundaries, control IDs, owners, and acceptance criteria |
| Trusting all private network traffic | Compromised service can move laterally and invoke broad privileges | Workload identity, service authorization, and proper network segmentation |
| Checking roles only, ignoring object permissions | IDOR/BOLA and data leaks | Design resource-level AuthZ and negative tests |
| Ignoring non-HTTP flows | Workers, events, or batch jobs bypass controls | Review all entry points and trust boundaries |
| Treating encryption as sufficient | Keys, plaintext, logs, or decryption privileges remain risky | Design full data/key lifecycle |
| Treating a one-time pentest as permanent evidence | Design changes while stale conclusions persist | Bind evidence to build/scope, define reassessment triggers |
| Approving ADR without checking actual config | Architecture and production diverge | Conformance reviews, IaC, and runtime checks |
| Omitting failure behavior design | Dependency loss causes fail-open or corrupted data | Analyze timeouts, retries, failovers, and prove with tests |
| Failing to assign control owners | No one maintains rotation, logging, or remediation | RACI, handover, and runbooks for each critical control |
| Treating reviewers as risk owners | Overstepping authority and lacking accountability | Separate expert evaluation from risk acceptance decisions |

## 21. Practical Checklist for a New Architecture

Before moving a design to development, the Security Architect should check:

- [ ] Are business objectives and critical security objectives described?
- [ ] Are assets, actors, trust boundaries, data flows, and dependencies identified?
- [ ] Are high-consequence attack scenarios analyzed and assigned to a risk owner?
- [ ] Does each high-priority scenario have requirements, controls, and verification criteria?
- [ ] Are identity and per-resource permissions evaluated at trusted points?
- [ ] Do worker, batch, event, webhook, and admin flows receive the necessary level of protection?
- [ ] Are data lifecycle, secrets, and key management described?
- [ ] Are failure modes analyzed: timeouts, retries, failovers, duplicate queues, lost permissions, or lost connectivity?
- [ ] Are logging, monitoring, response, and recovery plans aligned with risk?
- [ ] Are trade-off decisions captured in ADRs with alternatives, assumptions, and owners?
- [ ] Is evidence identified for assessors to verify claims; who provides it and who reviews it?
- [ ] Are triggers defined that require re-review/re-assurance after changes or incidents?
- [ ] Are findings and exceptions routed to the right authority with expiration dates and retest steps?

This is a starting checklist. It does not replace detailed threat modeling or organizational policies for systems with specialized risk profiles.

## 22. Applied Exercises

**Exercise 1 – Trust boundaries.** An e-commerce application migrates from a monolith to an API and microservices for payments, inventory, and shipping. Draw a data-flow diagram, mark at least four trust boundaries, and state where AuthN/AuthZ, data protection, and event integrity checks belong.

**Exercise 2 – Requirements and evidence.** For a scenario where user A guesses user B's order ID, construct a complete chain: threat scenario → risk → requirement → control → positive/negative tests → evidence types → claim limitations. Explain why a single test returning HTTP 403 may be insufficient.

**Exercise 3 – ADR.** Compare two authorization approaches: API gateway only vs. service layer combined with gateway. Write an ADR including assumptions, trade-offs, decision, owner, and re-review conditions.

**Exercise 4 – Failure modes.** A worker retries calls to a payment partner but lacks a reconciliation mechanism after timeouts. Describe at least three harmful scenarios, propose controls, and specify verification methods for each.

**Exercise 5 – Roles and authority.** After a pentest uncovers a critical vulnerability, the CTO wants to release anyway because the deadline passed. Specify what data, recommendations, and evidence the Security Architect must prepare; who participates in the decision, who is responsible for fixing, and who re-verifies control effectiveness.

**Exercise 6 – Continuous assurance.** The company switches Identity Providers. Which architectures, assumptions, claims, tests, and runbooks require review? Design criteria to determine where previous assurance conclusions remain valid.

## 23. Conclusion

**A Security Architect connects risks and security objectives to design decisions that can be implemented, verified, and sustained.** They do not merely pick technical solutions; they establish trust boundaries, control rationale, failure behavior, assumptions, trade-offs, and the evidence required to evaluate effectiveness.

Within the **SECURITY_SECURITY_ASSURANCE** program, the Security Architect's most important contribution is establishing the traceability chain **objective → risk → requirement → architectural decision → control → verification → evidence → reassessment**. When this chain is clear, development, operations, testing, audit, and risk owners can jointly answer: *what has the system proven, what is still missing, and where must changes be made to raise the level of security assurance?*

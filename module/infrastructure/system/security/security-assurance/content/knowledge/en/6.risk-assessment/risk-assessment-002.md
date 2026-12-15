# Assessment Scope in Security Risk Assessment

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what **risk assessment scope** is and why scope must be defined before concluding risk levels or security control effectiveness.
2. Distinguish **business, system, data, organizational, environmental, temporal, methodological, and evidence** scopes; identify how dependencies outside direct testing scope can still create risk.
3. Establish assessment boundaries based on security objectives, critical assets, data flows, *trust boundaries*, threat actors, and real-world conditions.
4. Document **inclusions, exclusions, assumptions, limitations, accountable parties, and rationale** so others can audit them.
5. Determine assessment depth and coverage commensurate with risk; recognize **scope gaps** that weaken security assurance conclusions.
6. Plan reassessments when architecture, data, vendors, production configurations, or threat environments change.

This lesson belongs to the **Risk Assessment** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is to build an **evidence-based** approach demonstrating that systems meet security objectives—from risk analysis, security requirements, and controls to testing, auditing, remediation, and continuous monitoring. For such conclusions to be meaningful, one must first know precisely **which systems, assets, scenarios, and points in time were assessed**.

## 2. What is assessment scope?

**Risk assessment scope** is the set of targets, boundaries, activities, conditions, and timeframe examined during risk identification, analysis, and evaluation. A sufficiently clear scope must state:

- **Subjects under assessment:** services, business capabilities, information, supporting assets, processes, and stakeholders.
- **System boundaries:** which components, APIs, environments, network zones, providers, and integration points lie within or affect the subjects.
- **Decision objective:** whether the assessment supports architecture approval, release, control improvement, periodic review, vendor onboarding, or incident handling.
- **Risk scenarios:** events that can affect confidentiality, integrity, availability, and related security objectives.
- **Applicable conditions:** software version, configuration, data, access rights, time, assumptions, and evidence sources.
- **Limitations:** what was not examined, why, and where risks from those areas are handled or handed off for assessment.

This forms the **boundary of arguments and decisions**. For example, assessment results for a public API on staging do not automatically support concluding that the entire production system, background workers, and administrative operations are secure.

### 2.1. Distinguishing four commonly confused boundaries

| Concept | Question | Example |
| --- | --- | --- |
| **Risk assessment scope** | Which assets, scenarios, dependencies, and consequences need examination? | Money transfer workflow, database, worker, IdP, payment provider, and related flows |
| **Design/implementation scope** | What does the team directly control and modify? | The team's APIs, cloud configuration, and source code |
| **Testing/auditing scope** | What does the method or assessor have authority and capability to verify directly? | External REST API pentest, production IAM review under granted permissions |
| **Assurance conclusion scope** | Which claim does actual evidence support, at which version and under what conditions? | Tested endpoints and verified policies on a specific build |

**Never equate "outside testing authority" with "zero risk."** A payment partner may be outside direct pentest authority, yet partner outages or API changes remain risks to the service's assets and objectives.

## 3. Why scoping determines assurance quality

Suppose a team reports: "The application has no remaining critical security findings."

This statement lacks foundation unless it answers:

1. Which versions, services, and environments does "the application" cover?
2. Was it only source scanning, an API pentest, or also operational checks and critical controls?
3. Were transaction creation, modification, cancellation, and message-broker paths assessed?
4. Were admin accounts, service-to-service authentication, and backup data included?
5. Which assumptions and limitations might prevent results from representing production?
6. Does every control have **valid evidence** linked back to risk?

A technically strong assessment with the wrong scope can **miss the most critical risk**. Conversely, an overly broad, unfocused scope consumes resources without yielding deep enough evidence for decisions.

Examples:

| Scoping approach | Consequence |
| --- | --- |
| "Assess security of the payment system" | Too vague; fails to define components, versions, risks, and completion criteria |
| "Only scan the API repository" | May miss cloud IAM, runtime configuration, databases, queues, and external services |
| "Only assess what the backend team owns" | Ignores impacts from IdP, deployment pipelines, and payment partners, even though they affect core assets |
| "Assess scheduled transfer vX across API, worker, broker, DB, and dependencies; verify AuthZ, duplicate processing, and audit trail risks against the requirements matrix" | Clarifies required work, boundaries, and evidence needed to decide |

**The goal is sufficiency for risk and decision purposes**, not endlessly expanding scope to every organizational component.

## 4. Inputs required before locking scope

The assessment lead should gather or confirm at minimum:

- **Business and security objectives:** what capability the service delivers, and the impact of losing confidentiality, integrity, or availability.
- **Accountable parties:** system owner, business/risk owner, security architect, assessor, engineering, platform, operations, and legal where relevant.
- **System information:** context diagrams, data flows, component inventory, APIs, trust boundaries, networks, and data stores.
- **Asset information:** owners, classification, criticality, data lifecycle, backups, and data copies.
- **Change information:** new requirements, upcoming architecture/release versions, target operating conditions.
- **Known risks:** threat models, incident lessons, audit/pentest reports, open findings, and exceptions.
- **Practical constraints:** authorized access and testing scope, timeline, expertise, test data, environments, vendor contracts.
- **Evaluation criteria:** impact and likelihood scales, acceptance thresholds, control/evidence requirements, and approval authority.

If information is missing, do not silently turn "unknown" into "not applicable." Record it under **assumptions, unknowns, or limitations** with an owner and verification method.

## 5. Dimensions of assessment scope

Scope is not merely a list of IPs, domains, or repository names. It can be described across these dimensions:

| Dimension | Must specify | Example |
| --- | --- | --- |
| **Business and objectives** | Capabilities, workflows, consequences, objectives to protect | Creating and completing transfer orders |
| **Assets/data** | Information types, criticality, storage/transit locations, lifecycle | Balances, accounts, orders, keys, logs, backups |
| **Components and interfaces** | APIs, services, workers, brokers, databases, integration paths | Gateway → Transfer API → Broker → Worker |
| **Identities/permissions** | Users, roles, service accounts, privileges | Users, admins, batch identities, provider credentials |
| **Deployment environments** | Dev/test/staging/production, cloud accounts, regions, tenants | Production region A and equivalent staging |
| **Trust boundaries** | Points where trust level, identity, or authority changes | Internet → API; internal → external provider |
| **People and processes** | Changes, provisioning, operations, response, recovery | CI/CD deployment approval, on-call, backup restore |
| **Third parties** | Dependencies, shared responsibility, available evidence | Identity Provider, managed DB, payment service |
| **Time/state** | Version, timestamp, lifecycle stage, assessment period | Release candidate v2; release-month evidence |
| **Actors and scenarios** | Threat groups, abuse cases, failure conditions | Compromised token, BOLA, duplicate retry, outage |
| **Methods and evidence** | Reviews, tests, audits, data, depth, and limits | Negative tests, IAM review, failure-injection |
| **Exclusions and gaps** | Parts not directly testable and how they are handled | No pentest of provider systems; assess integration risks and third-party evidence |

These dimensions support building an auditable **scope statement**. In short documents, dimensions may be combined while keeping essential substance.

## 6. Defining scope by objective and decision

The starting point is the question: **what decision will the assessment support?**

| Purpose | Reasonable scope emphasis |
| --- | --- |
| Approve new architecture | Data flows, trust boundaries, abuse scenarios, control architecture |
| Release to production | Release candidate, delta from prior release, deployment path, critical controls, and tests |
| Periodic review | Operating assets, changes, monitoring results, vulnerabilities, exception status |
| Change Identity Provider | Issuer/audience, token verification, authorization, service identities, revocation capability |
| Vendor onboarding | Shared data, connection authentication, SLAs, dependencies, contractual and incident-handling risks |
| Post-incident | Affected assets, attack paths, dependent areas, failed controls, and recurrence risk |
| Audit/compliance assessment | Applicable systems and obligations, control evidence, authorities, assessment period |
| System decommissioning | Data, copies, tokens, keys, accounts, vendors, record retention, and revocation verification |

The same system may require **multiple nested assessment scopes**. For example, reviewing a new API dives deep into new endpoints; a release assessment also examines related dependencies; an organization-wide assurance program aggregates risks across services.

### 6.1. Example of a strong purpose statement

> Assess risks that could cause unauthorized access, duplicate transaction execution, or loss of traceability in the scheduled transfer feature of release candidate X, covering components and interfaces handling these behaviors, to support a release decision against approved risk criteria.

This statement identifies **areas needing deep analysis**. Risks affecting the objective that cannot be tested directly must still be recorded as dependencies/limitations requiring handling.

## 7. Drawing system boundaries and data flows

A good practice is starting from the business workflow and tracing data and decision flows:

```mermaid
flowchart LR
    U["User / Mobile App"] --> GW["API Gateway"]
    GW --> API["Transfer API - Spring Boot"]
    API --> DB[("Transaction DB")]
    API --> MQ["Message Broker"]
    MQ --> WK["Transfer Worker"]
    WK --> PAY["Payment Provider"]
    API --> IDP["Identity Provider"]
    API --> OBS["Security Logging"]
    WK --> OBS
    DB --> BK["Backup Storage"]
    CI["CI/CD + Deploy Identity"] -. "deploys" .-> API
    CI -. "deploys" .-> WK
```

In this example, **a transaction's path** does not end at the API. A risk of "executing a transaction twice" may reside in the broker, worker, database write atomicity, and confirmation handling from the payment provider. Thus, if the assessment objective concerns transaction integrity, limiting scope to HTTP endpoints alone may be insufficient.

For each boundary, verify:

1. What data or authority crosses the boundary?
2. How is the caller's identity verified and by which component?
3. Who enforces resource-level and business-level authorization?
4. Can data be altered, duplicated, lost, delayed, reordered, or leaked?
5. Who owns and operates the components on both sides?
6. Are there ways to observe, trace, recover, and verify controls?

### 7.1. What is a trust boundary?

A trust boundary is where assumptions about trust level, identity, or privilege change. Examples:

- Internet/client → API.
- API → identity service or authorization database.
- API → message broker → worker (events can be replayed or reordered).
- Internal workload → external payment provider.
- Application → administrative/CI/CD infrastructure and secrets.
- Operations staff → privileged production accounts.
- Primary storage → backup or log storage in another zone/trust domain.

**The "internal network" is not automatically a single trust zone.** A compromised workload identity or misconfigured permission can cross multiple boundaries.

## 8. Scoping assets and impact levels

Start with **business-value assets**, then identify supporting assets and dependencies. When assessing a transfer API:

| Asset/objective | Why include in scope? | Priority attribute |
| --- | --- | --- |
| Transaction correctness | Wrong recipient, wrong amount, or duplication causes direct loss | Integrity |
| User/account data | Sensitive data exposure, cross-account access | Confidentiality, integrity |
| Ability to execute transactions | Outages or prolonged processing failures hurt business | Availability |
| Identity and authorization | Broken authN/authZ can allow unauthorized orders | Confidentiality, integrity |
| Worker, broker, database | Asynchronous processing and transaction state | Integrity, availability |
| Keys, service credentials | Broad privileges can affect multiple components | Confidentiality, integrity |
| Audit logs, test results | Investigations and assurance conclusions rely on artifact trustworthiness | Integrity, availability |
| CI/CD and artifact registry | Forged builds or abused deployment permissions | Integrity, availability |

Not every asset needs deep testing in a single assessment cycle. However, you must know which critical assets **already have trustworthy assessments**, which lack evidence, and which risks cannot be concluded without expanding scope.

### 8.1. Data classification and data lifecycle

Scope must cover everywhere sensitive data actually appears, not just primary storage:

- Inputs and API requests/responses.
- Primary databases, replicas, caches, search indices, object storage.
- Brokers, event payloads, dead-letter queues, batch exports.
- Logs, traces, telemetry, crash dumps, and data in support tools.
- Backups, snapshots, recovery copies, and test data.
- Third-party sharing flows, analytics tools, and staff-operated systems.
- Retention, deletion, permission revocation, and decommissioning stages.

If concluding on **customer data confidentiality**, checking the primary database while ignoring copies in logs or exports can make the scope disproportionate to the objective.

## 9. Scoping identities, roles, and privileges

Technical assets cannot be fully risk-assessed while ignoring **who can act upon them**.

Identify subject groups:

| Group | Example | Why does it matter? |
| --- | --- | --- |
| Legitimate users | Account owners, delegated users | Object-level authorization risk |
| Users with different permissions | User B tries A's data, tenant X tries tenant Y | BOLA/IDOR, cross-tenant access |
| Support staff | Customer support, operators | Excessive privileges, access to sensitive data |
| Administrators | Cloud admins, DB admins, release approvers | Large blast radius, separation of duties |
| Service/workload identities | API service accounts, worker identities | Ability to call services, read secrets, modify data |
| Ephemeral identities | CI/CD job tokens, emergency break-glass | Token leakage risk, missing expiry and audit |
| Third parties | Provider API keys, webhook senders | Authentication, provenance, and contractual rights |

Assessment conditions must specify the **role matrix, tenant, permissions, timestamp, and token/secret status**, especially when testing authorization. A test failing due to an expired token proves nothing about resource-level authorization controls.

For privileged accounts, scope may require IAM review, separation of duties, provisioning/revocation, logging, and behavior under identity compromise. Disruptive testing measures must remain within authorized scope and appropriate environments.

## 10. Environment, version, and time scope

Assessment conclusions are only valid when readers know **which state they describe**.

| Descriptive element | Example to record | Reason |
| --- | --- | --- |
| Application version | Git commit, build ID, image digest, release candidate | Distinguishes tested code from running code |
| Configuration | IAM policies, network rules, secrets provider, feature flags | Same code can have different permissions/flows |
| Environment | Staging, production, canary, DR | Staging tests do not prove production is identical |
| Cloud/account/region | Deployment account and region, data residency zone | Differences in network, responsibility, dependencies |
| Tenant/data | Test tenants and simulated datasets | Affects cross-tenant and edge-case coverage |
| Collection timestamp | Test run date, config snapshot date, audit window | Evidence can become stale after changes |
| Risk forecast horizon | Release/assessment cycle and reassessment milestone | Consequences and probabilities can change |
| Operating conditions | Normal, peak load, provider outage, failover | A control may fail only under error conditions |

An example of a responsible limitation statement:

> Authorization testing was performed on release candidate v2.4 in a staging environment with equivalent IAM configurations per the recorded comparison checklist; privileged access in production was not tested. Conclusions for production depend on configuration comparison results and deployment evidence for the matching build.

This describes the conclusion's degree of certainty, not a sign of a failed assessment.

## 11. Third-party components: outside control, still in the risk picture

When a system relies on an Identity Provider, cloud managed service, payment provider, or SaaS, distinguish **risk scope** from **direct testing scope**.

Example with a payment provider:

- **Within risk analysis scope:** impact if the provider suffers an outage, returns ambiguous responses, duplicates transactions, suffers API credential compromise, or exposes transmitted data.
- **Verifiable from our side:** connection authentication, API key scopes, limiting shared data, timeouts, retries, idempotency, and reconciliation.
- **Evidence needed from provider where applicable:** incident handling policy, control responsibility descriptions, audit/certification reports with relevant scope, contracts, or connectivity test results.
- **Outside direct pentest authority:** the provider's internal systems unless authorized.
- **Limitations to record:** provider controls lacking evidence or evidence that does not represent the specific integration flow.

Never write "provider out of scope" and implicitly treat all dependency risks as zero. Where evidence is lacking, choose **compensating controls on your side**, negotiate valid evidence, or escalate residual risk to the proper authority.

## 12. Documenting inclusions, exclusions, assumptions, and limitations

Four concepts should be kept distinct:

- **Included:** objects being assessed and planned methods.
- **Excluded:** objects deliberately omitted from this assessment activity, with rationale and approver.
- **Assumptions:** conditions assumed true to perform the analysis, with verification method or impact if false.
- **Limitations/unknowns:** constraints on access, data, time, environment, or evidence that lower conclusion certainty.

Examples:

| Category | Description | Risk action |
| --- | --- | --- |
| Included | Transfer API, worker, DB, broker in scheduled transfer creation flow | Threat modeling, control review, and relevant tests |
| Included | IAM and CI/CD affecting release candidate deployment permissions | Privilege review, deployment path evidence |
| Excluded from direct test | Payment provider internal APIs | Assess dependency and third-party evidence/contracts; no unauthorized pentesting |
| Excluded with reason | Standalone marketing site sharing no identity/data/resources with payment flow | Record rationale and verify independence assumption |
| Assumption | Worker only receives events from authenticated producers | Check broker policies, service identities, and publish permissions |
| Limitation | No access to inspect all production logs | Use controlled test data and state what cannot be concluded |
| Unknown | Unverified whether legacy service accounts still access the DB | Assign owner, IAM review deadline, consider expanding scope |

**Never use an "out of scope" line to erase accountability for critical risks.** If a component is untested in this round yet decisions depend on it, link to other evidence/assessments or surface the unverified risk.

## 13. Selecting assessment depth proportionate to risk

Scope answers **what to assess**; depth answers **how thoroughly to assess**.

One risk-based organization approach:

| Target/scenario | Concern level | Suggested assessment approach |
| --- | --- | --- |
| Financial transactions or privilege changes | High integrity consequence | Detailed threat model, design review, negative tests, concurrency/failure testing, independent review where needed |
| Admin accounts and production deploy credentials | High blast radius | IAM review, separation of duties checks, build provenance, and audit trail |
| Sensitive data storage | High data-exposure consequence | Data flow, access policy, key management, backup/log exposure review |
| Public data interface, low impact | Potentially lower risk | Baseline security checks and delta checks per exposure |
| Critical vendors | External dependency beyond control | Contract/evidence review, failure scenarios, contingency, and operational tests |
| Alerting and recovery controls | Consequence of slow detection or failed recovery | Signal simulation, tabletop, restore exercises per requirements |

These concern levels are **illustrative**. Methods, timing, and thresholds must rely on each organization's policy, context, and risk data.

### 13.1. "Start from critical assets" strategy

When resources are limited:

1. Identify assets/business capabilities with severe consequences upon loss of confidentiality, integrity, or availability.
2. Follow data flows, permissions, and dependencies to components that can affect those assets.
3. Prioritize trust boundaries and scenarios capable of bypassing existing controls.
4. Choose verification methods able to prove or refute critical assumptions.
5. Clearly record areas lacking sufficient evidence; retain owners and follow-up assessment plans.

**Do not test only the "most dangerous" component by scanner score.** A service with few public CVEs that holds deployment permissions over all of production can be a critical risk point.

## 14. Risk assessment scope differs from individual testing technique scopes

A single risk assessment round can draw from multiple evidence sources:

| Activity | Typically covers | Cannot prove on its own |
| --- | --- | --- |
| Asset/data-flow review | Assets, boundaries, data, owners, dependencies | Code correctly enforces controls |
| Threat modeling | Design-level threat scenarios and assumptions | All implementation flaws have been found |
| Source code / design review | Logic and design in reviewed files/flows | Production configuration and operational actions |
| SAST/SCA/secret/IaC scan | Bug patterns, dependencies, and config within tool scope | Business authorization is correct on every path |
| Dynamic/integration security tests | Runtime behavior under test scenarios and test environments | Untested production roles, data, and conditions |
| Scoped pentest | Exploitable attack paths within testing window | No vulnerabilities exist outside scope/timeframe |
| Configuration/IAM review | Permissions and settings at snapshot time | Application behavior under all failure conditions |
| Audit | Conformance to policy/process criteria and evidence samples | Deep testing of all security logic |
| Failure/restore exercise | Response and recovery capability in tested situation | Every future incident will have the same outcome |

Security assurance synthesizes these pieces of evidence to support **claims about security objectives**. When describing scope, do not present one method's results as representing the entire risk assessment.

## 15. Coverage matrix to spot scope gaps

A simple matrix connects **asset → scenario → control → method → evidence → limitations**:

| Asset/flow | Risk scenario | Primary control | Planned verification | Gaps to monitor |
| --- | --- | --- | --- | --- |
| User → Transfer API | User B manipulates A's account | Object-level AuthZ | Role-based positive/negative tests, code/path review | Are there batch/internal bypass paths? |
| Transfer API → DB | Non-atomic state-changing command | Transaction controls | Integration tests, error/failure tests | Were race conditions assessed? |
| Broker → Worker → Provider | Redelivery causes duplicate execution | Idempotency, reconciliation | Duplicate/concurrency tests, timeout simulation | Depends on provider confirmation behavior |
| IdP → API | Forged, wrong issuer/audience, or expired token accepted | Token validation, key policy | AuthN negative tests, config review | Does production config differ from staging? |
| CI/CD → Production | Compromised credential deploys forged artifact | Least privilege, approvals, artifact controls | IAM/pipeline review, provenance | Overlooked ephemeral tokens or break-glass accounts? |
| DB → Backup | Inability to recover after incident | Backup/restore control | Restore exercise, permission review | Tested under key-loss conditions? |
| API/Worker → Log | Insufficient trail or logs leak data | Security event schema, masking | Log/alert checks, access review | Retention duration and read permissions? |

In practice, columns can add ID, owner, risk level, version, collection date, and status. Rows marked **"untested,"** **"unknown owner,"** or **"unknown production config"** must remain visible so they do not create a false sense of full coverage.

### 15.1. An example of a dangerous gap

If the team tests only the API's HTTP response without checking events published to the broker, they may miss this scenario:

1. The API returns an error after publishing an event.
2. The client retries thinking it did not execute.
3. The broker or worker processes both events.
4. The partner executes two transactions even though HTTP tests only checked the status code.

This risk exists **outside isolated API testing scope**, yet sits squarely inside the business assessment scope of "no duplicate transfers." Thus, analysis must expand to the worker and integration path, or explicitly publish the gap affecting the decision.

## 16. Building a Scope Statement and assessment plan

A practical **scope statement** typically includes these fields:

1. **Purpose & decision:** which decision and security objectives the assessment supports.
2. **System and version:** product identifier, service, build/commit, environment, and timestamp.
3. **Business processes & assets:** core business flows and assets.
4. **Included components/flows:** entry points, services, stores, identities, boundaries, third-party integrations, and people/processes.
5. **Threat and risk scenarios:** prioritized scenarios and rationale.
6. **Assessment method:** interviews, reviews, threat model, tests, audits, expected evidence.
7. **Exclusions/dependencies:** parts not directly tested, rationale, alternative assurance sources.
8. **Assumptions & limitations:** applicability conditions, uncertainties, access and environment limits.
9. **Stakeholders:** risk owner, service owner, assessor, security, engineering, operations, relevant external parties.
10. **Criteria and approval:** risk ratings and acceptance criteria, approvers for scope and scope changes.
11. **Validity & triggers:** when to reopen scope and refresh evidence.
12. **Output:** risk register, traceability matrix, findings, assurance conclusions, and decision record.

### 16.1. YAML scope statement template

The YAML below is an **illustrative example**, not an approved scope for a real system:

```yaml
assessment_id: RA-TRANSFER-EXAMPLE
service: transfer-platform
purpose: "Pre-release risk assessment for scheduled transfers"
decision: "Release go/no-go per organization risk criteria"

target:
  release: "<build-or-commit-id>"
  environment: "<staging-or-production>"
  assessed_at: "<UTC-date>"
  production_equivalence: "<documented-differences>"

business_scope:
  - "Create, edit, cancel scheduled transfers"
  - "Execute scheduled orders, reconcile, and track outcomes"

protected_assets:
  - "Transaction integrity and correctness"
  - "User and account data"
  - "Traceability and recoverability"

included:
  components:
    - "API Gateway and Transfer API"
    - "Transaction DB, broker, and worker"
    - "Identity/authorization configuration"
    - "Relevant deployment accounts and runtime permissions"
    - "Related logging, backups, and recovery flows"
  trust_boundaries:
    - "Client -> API"
    - "API -> DB/Broker -> Worker"
    - "Worker -> Payment Provider"
  identities:
    - "Authorized and unauthorized users"
    - "Service/workload identities"
    - "Relevant admin/release identities"

risks_in_focus:
  - "R-AUTHZ: unauthorized transaction"
  - "R-IDEMP: duplicate transaction execution"
  - "R-AUDIT: lack of investigation capability"
  - "R-DEPEND: provider failure or breaking change"

exclusions_from_direct_testing:
  - item: "Payment Provider internal systems"
    reason: "Outside organization's testing authority"
    risk_handling: "Assess integration flow, contracts, and third-party evidence"

assumptions:
  - statement: "Staging IAM config matches production on impactful points"
    validation: "<configuration-diff-evidence>"
    owner: "<team>"

limitations:
  - "Concurrent infrastructure failure scenarios not yet tested"

methods:
  - "Threat modeling and architecture review"
  - "IAM/configuration review"
  - "Negative authorization and integration tests"
  - "Retry/concurrency/failure testing"
  - "Security event and audit trail review"

stakeholders:
  service_owner: "<role-or-team>"
  risk_owner: "<authorized-role>"
  security_architect: "<role-or-team>"
  assessor: "<role-or-team>"
  operations_owner: "<role-or-team>"

expected_evidence:
  - "<versioned-risk-register>"
  - "<requirements-control-evidence-matrix>"
  - "<tests-and-review-records>"
  - "<scope-limitations-and-decision-record>"

approval:
  scope_owner: "<role>"
  decision_authority: "<role>"
  status: pending

reassessment_triggers:
  - "Changes to AuthN/AuthZ mechanisms or data flows"
  - "New API/worker/provider affecting transactions"
  - "New findings, incidents, or major production changes"
```

In real projects, link to authoritative documents and artifacts, avoiding treating the YAML itself as proof that testing occurred.

## 17. Step-by-step scoping process

A repeatable workflow:

```mermaid
flowchart TD
    A["1. Define decision and security objectives"] --> B["2. Identify assets, owners, business impact"]
    B --> C["3. Map components, data flows, and trust boundaries"]
    C --> D["4. Identify threats, changes, and dependencies"]
    D --> E["5. Select targets/depth based on risk"]
    E --> F["6. Record included, excluded, assumptions, limitations"]
    F --> G{"Is scope sufficient to support the decision?"}
    G -- "Not yet" --> H["Add assessment or surface unevidenced risk"]
    H --> E
    G -- "Sufficient basis" --> I["7. Lock scope, owners, criteria, required evidence"]
    I --> J["8. Execute, record results, and residual risks"]
    J --> K["9. Approve/remediate/reassess on change"]
```

### Step 1 — Set objectives and decision thresholds

Clarify which assets must meet which objectives and what decision the risk owner must make. For example, "is releasing scheduled transfers acceptable while duplicate-processing risk remains?" helps prioritize properly.

### Step 2 — Draw business and technical boundaries

Use diagrams and inventories; verify with product, engineering, platform, security, and operations. Do not overlook non-UI paths: batch jobs, events, recovery, admin interfaces.

### Step 3 — Identify scenarios and impact causes

Consider both intentional and unintentional events—from attackers and abused legitimate users to misconfiguration, failing dependencies, operational mistakes, and supply chain issues.

### Step 4 — Decide depth

Prioritize flows carrying critical assets or boundaries with severe failure consequences. Choose evidence strong enough to test **dangerous assumptions**, not just easy-to-test features.

### Step 5 — Publish limitations and handle dependencies

Document areas with insufficient data, why, and their effect on conclusions; if indirect assessment is used, describe its basis and limits.

### Step 6 — Lock scope and execute under control

Agree on scope approver, risk owners, testers, deadlines, and version. During execution, if new paths surface, allow **tracked scope updates** rather than clinging to an outdated scope.

### Step 7 — Reconcile evidence with scope and decisions

After testing/review, list risks with evidence, open findings, areas lacking evidence, and residual risks. Actual scope may end up narrower than planned; conclusions must reflect **work actually performed**, not the planned checklist.

## 18. Accountability for scope

Clear accountability avoids two pitfalls: assessors expanding testing beyond authority, or service owners shrinking scope to skip difficult findings.

| Role | Typical responsibility |
| --- | --- |
| Business/Service Owner | Defines objectives, processes, and critical assets; provides business scope |
| Risk Owner | Accountable for risk decisions and acceptance authority; evaluates impact of excluded areas |
| Security Architect | Defines trust boundaries, dependency graph, requirements, and assumptions needing checks |
| AppSec/Security Assessor | Advises on threat-based scope sufficiency, verification methods, and evidence limits |
| Engineering Lead | Provides actual system diagrams, code/deployment boundaries, API/batch/event flows |
| Platform/SRE | Provides IAM, production configuration, operations, backup/logging, environment deltas |
| Compliance/Legal/Procurement | Clarifies data obligations, contracts, and vendor testing restrictions |
| Audit/Independent Reviewer | Verifies how scope, limits, and conclusions were established honestly against criteria |

A RACI reference:

| Activity | Service/Risk Owner | Security Architect | Assessor/AppSec | Engineering/SRE |
| --- | --- | --- | --- | --- |
| State business objectives and assets | **A/R** | C | C | C |
| Define technical boundaries and dependencies | **A** | **R** | C | **R** |
| Select verification methods and depth | **A** | C | **R** | C |
| Record assumptions, limits, and exclusions | **A** | **R** | **R** | C |
| Execute tests and collect evidence | I | C | **A/R** | **R** (team scope) |
| Approve residual risk | **A/R** within authority | C | C | C |
| Reassess on system changes | **A** | **R** | C | **R** |

This RACI template is an organizational example; actual approvals must follow policy and delegated authority. High-risk systems may require independent review commensurate with impact.

## 19. Case study: Assessment scope for a scheduled transfer API

### 19.1. Context

A Java/Spring Boot service currently handles one-off transfers and plans to add **scheduled transfers**. Users set schedules via a REST API; the system saves schedules in a database, emits events via a broker, and workers execute commands with a payment provider. The team needs a pre-release risk assessment.

### 19.2. Defining objectives and assets

Objectives:

- Only authorized parties can create, modify, or cancel an account's schedule.
- Each scheduled occurrence causes no duplicate financial effect due to retries or duplicate events.
- Operations and transaction states are traceable and reconcilable.
- The system can recover or preserve safe state when the provider fails to respond.

Assets: schedule data, account permissions, transactions, keys and secrets, worker continuity, audit trail, builds, and deployment configuration.

### 19.3. Locking inclusions

| Included | Why assess? |
| --- | --- |
| Create/edit/cancel schedule APIs | AuthZ and input validation risks on sensitive operations |
| Account authorization rules and data | Determines who may edit whose schedule |
| Database schema/transaction flow | State persistence and duplicate-processing prevention |
| Broker, worker, and duplicate handling | Events may duplicate, lag, or arrive out of order |
| Payment provider integration | Real impact on partner timeouts or ambiguous statuses |
| Relevant workload identities and secrets | Permissions to call DB, broker, and provider |
| Logging, event correlation, alerting | Verifies traceability and response capability |
| CI/CD and release config for above components | Ensures code controls deploy correctly |
| Backup/recovery for schedule and transaction data | Preserves integrity/availability during incidents |

Deep review does not need to cover every enterprise system; however, **dependencies capable of affecting transfer objectives** must be assessed appropriately.

### 19.4. Limitations and exclusions

- No pentesting of the payment provider's internal infrastructure since it is outside testing authority; assess integration risks, available provider evidence, and internal controls.
- No deep review of the marketing CMS if verified not to share data, permissions, or resources affecting transaction flows.
- No destructive production testing for failover; run in an appropriate controlled environment, then reconcile config differences and bound inferences to production.
- If a concurrency scenario between broker and provider has not been tested, log it as an **assurance gap**, never mark it pass.

### 19.5. Verification and decision matrix

| Risk/claim | Objects needed in scope | Suggested minimum evidence | What cannot be concluded if missing? |
| --- | --- | --- | --- |
| R-01: only authorized accounts edit schedules | API, AuthZ policy, permission data source, service paths | Design review and A/B tests on release candidate | Whether internal/batch paths bypass checks |
| R-02: no duplicate financial processing | DB, broker, worker, provider integration | Concurrency, duplicate event, timeout, reconciliation tests | Cannot rely on HTTP test success to prove idempotency |
| R-03: protect connection secrets | Secret store, workload identity, runtime config | IAM review, config/secret checks, rotation plan | Whether credentials hold overly broad permissions |
| R-04: events are traceable | API, worker, log pipeline, correlation | End-to-end event/log verification | Cannot claim the full transaction chain is investigable |
| R-05: accurate data recovery | DB, backups, keys, runbook | Restore test with scope and limitations | Does not prove recovery meets business targets |

Suppose AuthZ tests pass, yet concurrency testing shows two workers calling the provider simultaneously. The accurate conclusion is: **the authorization claim has supporting evidence within tested scope; the duplicate-prevention claim is unsubstantiated**. Engineering must remediate; the assessor re-verifies on a new build; the risk owner evaluates residual risk and release gate per authority.

### 19.6. When scope changes after testing

After starting the assessment, the team discovers an **expired-schedule cleanup job** with privileges to modify schedules without going through Transfer API. Because the job affects the same assets and bypasses API AuthZ controls, the team must:

1. Add the job and service identity to diagrams and asset lists.
2. Analyze permissions, inputs, and effects on transaction state.
3. Update threat scenarios, controls, and test cases.
4. Record the scope statement version, changes, and approvers.
5. Update conclusions to reflect the **final actual scope**.

This illustrates why scope needs stability for management, yet requires a **change mechanism when new facts emerge**.

## 20. When must scope be reassessed?

A scope statement should never remain open-ended indefinitely. Reassess when:

- Adding workflows, roles, tenants, APIs, batch jobs, webhooks, or data flows.
- Switching databases, brokers, key managers, Identity Providers, or cloud accounts/regions.
- Data changes sensitivity, processing purpose, sharing methods, or retention.
- Changing production configuration, IAM, network policies, security baselines, or CI/CD.
- A CVE or exploit technique directly relates to in-scope components and trust boundaries.
- Incidents, control failures, audit/pentest findings, or critical alerts occur.
- Vendors change features, terms, SLAs, access permissions, or data handling.
- Business scope narrows, expands, transfers, or the system is decommissioned.

When reassessing, you do not necessarily redo **every check from scratch**. Impact analysis identifies which assets, risks, controls, assumptions, and evidence need supplementation or re-execution.

A change-impact table:

| Change | Impact on scope | Reassessment/re-verification |
| --- | --- | --- |
| Add transaction history export endpoint | Introduces new data flow and leakage risk | Data classification, AuthZ, log/export exposure, downstream access |
| Switch Identity Provider | Changes token trust mechanism and permissions | Issuer/audience, key rotation, service identity, failure handling |
| Add schedule-execution worker | Adds new path past business controls | AuthZ/identity, idempotency, tracing, concurrency tests |
| Change payment provider | Alters dependency and payment state semantics | Retry/idempotency/reconciliation, contract/evidence, incident handling |
| Add failover region | Adds environment and data replicas | IAM, data location, encryption keys, failover/restore |
| Exposed secret discovered | Threat level and related assets change | Blast radius, access path, revocation/rotation evidence |

## 21. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Scope is only a list of URLs/IPs | Misses processes, data, permissions, dependencies, and operations | Start from business objectives, data flows, and trust boundaries |
| Assessing only team-owned code | Misses risks from IdP, deployment, and third parties | Document impactful dependencies, control owners, and evidence |
| Excluding items without rationale | Unclear whether omissions skew conclusions | Record rationale, risk impact, and approval authority |
| Choosing scope by available tools | Tests only what tools can measure | Define risk scenarios first, then choose methods |
| Not tying to version/environment | Stale evidence misapplied to new systems | Record commit/build, configuration, deployment, timestamp |
| Testing staging then claiming production | IAM, network, and secret differences undermine conclusions | Check environment parity, note limits, and verify target |
| Assuming internal systems are trusted | Misses service identities and lateral access paths | Analyze boundaries for service-to-service, worker, admin |
| Ignoring backups/logs/caches as data copies | Data leakage or loss via secondary paths | Track data lifecycle and all copies |
| Static scope after discovery | Misses newly discovered jobs/endpoints | Versioned scope-change mechanism with approval |
| Reporting "all tests pass" without coverage | Unclear if critical objectives were proven | Coverage matrix, limitations, and residual risk |
| Treating test pass as zero risk | Ignores probability, consequences, and out-of-scope scenarios | Assess residual risk and record uncertainty |
| Letting unauthorized parties exclude risks | Accountability evasion | RACI, escalation, and risk acceptance policy |

## 22. Pre-lock scope checklist

- [ ] Defined the **decision to support**, security objectives, and owners?
- [ ] Identified system, build/config, environment, timestamp, and validity limits?
- [ ] Identified business capabilities, data, critical assets, and C/I/A consequences?
- [ ] Mapped system boundaries, data flows, trust boundaries, and dependency graph?
- [ ] Included APIs, batch jobs, workers, events, and admin paths that can affect objectives?
- [ ] Included relevant identities, roles, service accounts, and special privileges?
- [ ] Reviewed logs, caches, backups, secrets, CI/CD, and impactful vendors?
- [ ] Selected threat/risk scenarios and assessment depth based on impact/exposure?
- [ ] Selected appropriate verification methods for each critical control?
- [ ] Documented **included, excluded, assumptions, limitations** and handled gap risks?
- [ ] Identified scope approver and authorized risk-acceptance decision-maker?
- [ ] Planned evidence collection with metadata: version, environment, result, date, owner, limits?
- [ ] Established a scope-change process when new components or scenarios emerge?
- [ ] Defined reassessment triggers for product, provider, environment, or threat changes?
- [ ] Can planned conclusions be stated strictly within the **available evidence scope**?

A checklist is not a safety certificate. It helps catch gaps in the **assessment plan** before a flawed conclusion enters a release decision.

## 23. Practice exercises

**Exercise 1 — Insufficient scope.** A team pentests only public URLs of a money transfer system and concludes "the payment system is secure." List at least six areas requiring assessment or limitation statements before concluding on the whole system.

**Exercise 2 — Comparing purposes.** Design two distinct scopes for the same system: (a) design review for adding a transaction lookup API; (b) assessment after leaking a production deploy credential. Explain why scope and depth differ.

**Exercise 3 — Data-flow diagram.** For an e-commerce app with web, API, database, queue, warehouse, and shipping partner, draw the data flow, mark four trust boundaries, and identify dependencies that could alter or lose order state.

**Exercise 4 — Handling third parties.** An external Identity Provider prohibits pentesting. Write a compliant exclusion entry, list risks remaining in scope, and describe legally collectible evidence.

**Exercise 5 — Evidence matrix.** Select three scheduled-transfer risks: unauthorized action, duplicate event, insufficient log trail. Build an asset → risk → control → tests → evidence → limits table.

**Exercise 6 — Reassessment.** After testing and release approval, the team enables a new worker permitted to modify transfer schedules. Identify scope changes, affected claims, and re-verification criteria.

**Exercise 7 — False assumption.** A team writes "staging matches production" without evidence. Propose how to check critical differences, document limitations if unverifiable, and describe decision impact.

**Exercise 8 — Scope statement.** Write a scope statement for a service storing personal data, stating purpose, assets, systems, environments, identities, threats, included/excluded items, assumptions, methods, evidence, owners, approvals, and reassessment triggers.

## 24. Conclusion

**Assessment scope** determines **which claims** about system security a risk analysis or test report can support. Strong scoping starts from business objectives and assets, follows data flows, identities, trust boundaries, and dependencies, chooses risk-proportionate depth, discloses exclusions and limitations transparently, and binds evidence to specific versions and conditions.

In the **SECURITY_SECURITY_ASSURANCE** program, scope links **security objectives → assets → risk scenarios → requirements and controls → verification methods → evidence → conclusions and residual risk**. Whenever the system or threat conditions change, scope and evidence must be revisited—letting the organization know **what is proven, what remains unverified, and who must decide next steps**.

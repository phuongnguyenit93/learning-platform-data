# Continuous Threat Model Updates

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a **threat model must be updated** when the system, business, or threat landscape changes, even without major source-code changes in deployment.
2. Recognize **update triggers**: new features, data flows, trust boundaries, identities/permissions, infrastructure, providers, new vulnerabilities, incidents, and testing/audit findings.
3. Perform change analysis (*delta/impact analysis*) against the current model, identifying what must be redrawn, new threat scenarios, and invalidated assumptions.
4. Maintain links across **asset → scenario → risk → requirement → security control → verification → evidence → decision** with clear versions and owners.
5. Distinguish *updating design documentation* from *verifying controls actually operate*; re-evaluate residual risk when evidence arrives.
6. Organize reviews within pull requests, releases, and operations; assign accountability and retain approval trails.
7. Practice updating a threat model for a Java/Spring Boot system when adding a background worker and third-party integration.

This lesson belongs to the **Threat modeling** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is establishing an **evidence-based** evaluation method showing the system meets security objectives: from risk analysis, requirements, and controls through testing, audits, and finding remediation. Updating the threat model is the link keeping assurance conclusions **aligned with the system that actually exists**, rather than relying on outdated designs or threat contexts.

## 2. Why Can't a Threat Model Be a One-Time Document?

A threat model typically describes:

- Assets to protect and their security objectives.
- Participating parties: users, administrators, internal services, providers, and threat actors.
- Components, entry points, data flows, and **trust boundaries**.
- Security assumptions, abuse scenarios, threats, and potential weaknesses.
- Control requirements, mitigation designs, residual risk, owners, and verification methods.

Yet systems do not stand still. An API adds endpoints; tokens switch from opaque to JWT; a cloud account changes IAM policies; a broker changes retry behavior; new data is sent to an analytics partner. Such changes can render the old model **no longer representative of actual data flows and permissions**.

Example: The initial threat model stated all transactions go through the REST API, which verifies account owner permissions. Later, the team creates a scheduled worker that accesses the database directly. Without updating the threat model, the conclusion "all orders pass through API authorization" becomes false in scope, even while old API tests still pass.

**Updating a threat model** is the process of revisiting what the model asserts about the system, identifying change impacts, adjusting scenarios/risks/controls, and requiring re-verification evidence. It is not merely renaming boxes on a diagram.

### 2.1. Three States to Keep Distinct

| State | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Model updated** | Diagrams, assumptions, scenarios, and requirements reflect planned changes | Does not mean code or config has been fixed |
| **Control implemented** | Code, IAM, infrastructure, or processes were modified | Does not mean the control works effectively in all cases |
| **Control verified** | Version- and scope-tied evidence shows requirements pass in tested cases | Does not mean zero risk outside evidence scope |

To support assurance, all three states must be connected, with remaining uncertainties clearly stated.

## 3. Objectives of Model Update Activities

A quality update should answer five questions:

1. **What changed?** Actors, assets, data flows, trust boundaries, dependencies, permissions, configurations, operational state, or threat intelligence?
2. **What is affected?** Which security claims rely on assumptions or controls that may no longer hold?
3. **Are there new or increased risks?** Who could exploit them, under what conditions, with what impact, and what likelihood/consequence?
4. **What must be done?** Keep controls, adjust architecture, add requirements, swap mitigations, restrict features, or accept risk per authority?
5. **How is it proven?** Which reviews, tests, audits, config evidence, and logs are required; who verifies and when to review again?

The output does not have to be an entirely new document. For small changes, record the **delta, decision that old scenarios are unaffected, and confirming evidence**. For major changes, review the entire affected area or rebuild the model if the baseline is no longer trustworthy.

## 4. When Must a Threat Model Be Updated?

**Event-driven** updates are mandatory whenever an event could alter risk, regardless of periodic review schedules. Periodic reviews help catch changes that slipped through.

| Trigger Group | Example | Questions to Reopen |
| --- | --- | --- |
| Features and APIs | Adding data exports, scheduled transfers, business rule changes | Are there new entry points, permissions, data, or abuse cases? |
| Identity and permissions | Adding admin roles, switching IdP, changing issuer/audience, tenancy changes | Do AuthN/AuthZ assumptions and account isolation still hold? |
| Data flows | New events, caches, exports, data sync to vendors | Which data flows and trust boundaries changed? |
| Service architecture | Splitting monolith, adding workers, queues, webhooks, new protocols | Are there paths bypassing old controls? |
| Infrastructure/deployment | Exposing public endpoints, changing cloud regions, IAM/network changes, DR runs | Did exposure or blast radius increase? |
| Dependencies and supply chain | Upgrading libraries, changing container images, CI/CD, providers | Are there new vulnerabilities/dependencies or trust sources? |
| New findings/vulnerabilities | Pentest results, audits, bug bounty, applicable CVE advisories | Was a scenario unpredicted or did a control fail? |
| Real incidents | Secret leaks, duplicate transactions, disabled logs | Which assumption failed, what consequences must be added? |
| Organizational/regulatory context | More sensitive new data, new user populations | Did security objectives, requirements, or impact levels change? |
| Retirement/provider switch | Decommissioning services, migrating data, revoking keys | Were old assets, accounts, data, and trust relationships handled? |
| Risk-based cadence | Reviewing crown jewels, permissions, drift, and evidence freshness | Do model and production still match? |

Do not treat every typo-fix commit as a full threat modeling exercise. However, **all changes should be screened systematically** to spot security-affecting triggers. When there is no material impact, record the rationale and appropriate verifier.

### 4.1. Triggers Can Happen Even When Source Code Does Not Change

Some changes require re-evaluation even with zero new commits in the application repository:

- An IAM policy is broadened outside the standard pipeline.
- A payment provider changes timeout response semantics.
- Tokens are signed by a new IdP or public-key distribution changes.
- An internal endpoint is exposed to the Internet via gateway configuration.
- A new attack technique emerges capable of exploiting a deployed dependency.
- Data classification rises as business operations begin storing more sensitive info.
- Operations changes backup, logging, retention, or recovery methods.

Hence, threat model updates must link **engineering change management** with **security operations, vulnerability management, and vendor monitoring**.

## 5. Before Updating: Check Whether the Baseline Model Is Trustworthy

Accurate change analysis is impossible if the baseline is stale or its underlying version is unknown.

A useful baseline needs:

| Baseline Component | Minimum Content |
| --- | --- |
| Scope | System name, business capability, environment, version, exclusions, and assumptions |
| Assets/objectives | Data, transactions, privileges, availability, owners, and criticality |
| Diagrams | Components, actors, entry points, data flows, trust boundaries |
| Threat scenarios | Stable IDs, actors, conditions, attack paths, consequences, and risk owners |
| Security requirements | Verifiable requirements linked to scenarios |
| Controls | Design, enforcement point, owner, failure behavior, status |
| Evidence | Reviews/tests/audits, version, environment, results, and limitations |
| Decisions | Residual risk, exceptions, approvers, expiration, and reassessment triggers |
| Provenance | Updater, date, document version, commit, or managed path |

**Inputs for an update** are the latest baseline and actual change descriptions confirmed by engineering/product/platform. Where documentation is incomplete, record **unknowns** and expand verification activities rather than assuming old diagrams are right.

### 5.1. Linking the Model to Deployment

A threat model may describe target design for a release candidate. To prove the model pertains to production, retain traces such as:

- Commits or build artifacts implementing controls.
- Topology/configuration diagrams tied to the evaluated environment.
- IaC or policy snapshots from target infrastructure.
- Maps of APIs/routes, service accounts, dependencies, and effective permissions.
- Evidence of security tests on the corresponding version.
- Known differences between test/staging and production.

If you cannot determine which topology production runs, updating an idealized diagram alone **is insufficient to conclude risk dropped**.

## 6. Delta Analysis: What Changed and How Far Does Impact Spread?

*Delta analysis* compares **before** and **after** states to bound architectural/risk areas needing review.

Example change:

> Before: Users submit orders via API; service verifies account owner and executes the action.
>
> After: Users can create schedules; an hourly worker runs and calls the payment partner via a message broker.

Changes to record:

| Change Dimension | Before | After | Security Significance |
| --- | --- | --- | --- |
| Actor | User + API | Added scheduler and worker identities | New principals authorized to execute transactions |
| Entry point | HTTP request | HTTP + queue event + scheduled job | Potential bypass of checks residing only at HTTP layer |
| Data flow | API → DB/provider | API → DB/broker → worker → provider | Risks of spoofing, tampering, replay, or out-of-order events |
| Trust boundary | Client → API; API → provider | Added API → broker → worker | Must establish trust for producers/consumers |
| Asset | One-time transfer order | Added transfer schedules, schedule-edit rights, run states | New data and state requiring protection |
| Availability | Single request operation | Jobs with retries and backlogs | Risks of traffic bursts, processing delays, queue expiration |
| Observability | Per-request logging | Logs across events and workers | Needs correlation for end-to-end investigation |
| Assumptions | All transactions pass through API | Worker executes outside interactive session | Initial assumption invalidated |

A delta is not just a list saying "added three services." Describe **changed relationships** among actors, data, permissions, and controls.

### 6.1. Bidirectional Impact Analysis

**From change to risk:** New worker → new service identity → database/provider access privileges → threat scenarios around privilege abuse, credential leakage, and duplicate processing.

**From claim to change:** Claim "all transactions execute only after verifying permissions on the source account" → inspect new call paths → check whether jobs/workers hold valid proof of authority or are designed to trust an already-delegated order.

Both directions prevent finding only new threats while missing **old assertions that became false**.

## 7. Repeatable Update Process

A risk-driven practical workflow:

```mermaid
flowchart TD
    A["Trigger: change, finding, incident"] --> B["Gather baseline and actual delta"]
    B --> C["Identify affected assets, flows, boundaries, assumptions"]
    C --> D["Update diagrams and actor/entry-point lists"]
    D --> E["Identify new or altered threat scenarios"]
    E --> F["Assess risk levels and requirements/controls"]
    F --> G["Build verification plan and required evidence"]
    G --> H{"Design and evidence sufficient for decision?"}
    H -- "No" --> I["Remediate, add reviews/tests, manage exceptions"]
    I --> G
    H -- "Yes within defined scope" --> J["Review, finalize model version and decision"]
    J --> K["Monitor production, triggers, and re-evaluate"]
    K --> A
```

**Step 1 — Intake trigger.** Identify the change request, incident, finding, or threat update. Assign an ID, requester, and reason for review.

**Step 2 — Confirm baseline.** Verify the diagrams, boundaries, assumptions, controls, and evidence used as the reference base. If the baseline fails to match production, log an issue to remediate.

**Step 3 — Scope impact.** Inspect which assets, actors, data flows, trust boundaries, permissions, dependencies, failure behaviors, and claims are affected. Assign area owners.

**Step 4 — Update the model.** Revise diagrams and descriptions with the new state; include failure cases and less-obvious paths like queues, batches, backups, admin, and CI/CD.

**Step 5 — Assess threats and risks.** Identify new scenarios, adjust likelihood/impact/residual risk for old scenarios; never remove risks without basis.

**Step 6 — Design or adjust controls.** Document new requirements, architectural decisions, action owners, and pass criteria. Assess whether existing controls can extend or require redesign.

**Step 7 — Verify.** Set up appropriate tests/reviews/audits, collecting evidence tied to build, environment, timestamp, and test cases. If unverified, mark pending.

**Step 8 — Review and decide.** Security Architect and teams review; risk owner decides treatment within authority; for exceptions, state limits and expiration.

**Step 9 — Publish new baseline and continue monitoring.** Retain history of old version, new version, rationale, impact, and next triggers.

In this cycle, an update can split into smaller tasks, yet **release conclusions must rest on the model and evidence matching the actual version**.

## 8. Updating System Diagrams and Trust Boundaries

When changes occur, diagrams must reflect **information and privilege flows**, not merely a list of technologies.

Example Java/Spring Boot payment service after adding scheduled orders:

```mermaid
flowchart LR
    U["User"] --> GW["API Gateway"]
    GW --> API["Transfer API / Spring Boot"]
    API --> ID["Identity & AuthZ"]
    API --> DB[("Transaction + Schedule DB")]
    API --> MQ["Message Broker"]
    SCH["Scheduler"] --> MQ
    MQ --> WK["Worker"]
    WK --> DB
    WK --> PAY["Payment Provider"]
    API -. "security event" .-> LOG["Audit / SIEM"]
    WK -. "security event" .-> LOG
    SEC["Secret Manager"] -. "workload credential" .-> WK
```

After drawing, ask questions at each boundary:

- **Client → API:** can a client submit another person's `accountId` or `scheduleId`?
- **API → DB:** is account authorization enforced at the backend or derived solely from client data?
- **Scheduler → Broker:** who is allowed to publish commands? Can schedule data be altered, repeated, or expired?
- **Broker → Worker:** to what extent does the worker verify event origin and validity? Is there replay/duplicate protection?
- **Worker → Provider:** which identity is used? If the provider times out yet actually executed the order, do retries cause duplicates?
- **Service → Log:** is the audit trail sufficient to link request to transaction and provider outcome without exposing secrets?
- **Secret Manager → Workload:** does the worker hold least privilege, credential expiry, and a revocation plan?

**Architectural note:** Events published from an internal broker are not unconditionally trustworthy. Producer/consumer policies, IAM, business-semantic validation, and data controls must be designed based on risk level.

## 9. Identifying New Threats and Changed Threats

Threat modeling can use STRIDE, abuse cases, attack trees, or other suited methods. STRIDE prompts six categories, yet checking all six boxes **does not prove exhaustive scenario coverage**.

| STRIDE | Scenario After Adding Worker | Control or Verification Direction |
| --- | --- | --- |
| **Spoofing** | An unauthorized service impersonates the scheduler to emit payout events | Workload identity, broker publish permissions, event source verification |
| **Tampering** | Attacker alters amount/source account in payload | Validating data from trusted sources, business AuthZ, integrity validation |
| **Repudiation** | Unable to determine who created/edited a schedule or which worker executed | Audit events, correlation IDs, log protection policies |
| **Information disclosure** | Queues, dead-letter queues, or logs hold readable PII/secrets | Data minimization, access controls, masking, retention |
| **Denial of Service** | Repeatedly failing jobs bloat queues, exhausting resources | Backpressure, timeouts, bounded retries, queue monitoring |
| **Elevation of privilege** | Worker has an overly broad service account able to edit any account | Least privilege, business-scoped access, policy reviews, negative tests |

A good risk scenario should state:

> **Actor/event** → **entry point/trust boundary** → **condition/weakness** → **affected asset and property** → **business consequence** → **controls, assumptions, and proof method**.

### 9.1. Example New Threat Scenario

| Field | Illustrative Content |
| --- | --- |
| Threat ID | TM-SCHEDULE-07 |
| Trigger | Added consumer processing scheduled transfer events |
| Asset | Balances and transaction integrity |
| Actor/event | Two workers receive the same event on broker redelivery |
| Entry point | Scheduled transfer command topic/queue |
| Preconditions | Non-atomic idempotency check, retry on timeout |
| Consequence | Could create duplicate payment side effects |
| Requirement | REQ-IDEMP-01: one business operation causes no duplicate financial effects |
| Proposed control | Consistent duplicate handling, transactional boundaries, reconciliation |
| Verification | Concurrent retry tests, failure injection, and provider state reconciliation |
| Owner | Service/Risk Owner; Engineering responsible for implementation |
| Evidence | None until tested on relevant build |
| Status | Open / assessment pending |

IDs and results are **hypothetical for learning**, not findings from a real system.

## 10. Old Threats May Need Updating, Not Just Adding New Ones

A good model update examines **increasing, decreasing, transforming, and justified retirement** of existing scenarios:

| Situation | How to Handle Old Threat |
| --- | --- |
| Added an entry point sharing the same data | Expand threat and verification scope; keep original ID when core scenario is the same |
| Changed identity/token mechanism | Re-evaluate assumptions on authentication, permissions, key management, revocation, and caching |
| Enabled new control | Keep threat history; update treatment and re-evaluate residual risk with evidence |
| Removed endpoint | Verify route/resource/permissions actually stopped; then mark closed/retired with rationale |
| A vulnerability is disclosed | Reconcile component, version, exposure; may open new threat or update likelihood |
| Receiving more sensitive data | Adjust impact and requirements, even if attack path stays unchanged |
| Split service across multiple trust zones | Update boundaries, lateral movement potential, and service identities |
| New evidence contradicts the model | Fix assumptions, open finding, update risk level and verification requirements |

**Do not delete resolved threat IDs.** Retaining history linked to updates, retest evidence, closure rationale, and decision dates supports audits and root-cause investigations.

## 11. Analyzing Risk Levels After Changes

When changing the model, assess:

- **Impact:** which assets are affected, user/tenant counts, obligations, transaction values, and recoverability.
- **Likelihood:** where new entry points open, exploit conditions, privileges, exposure, actual control status, and threat signals.
- **Confidence of assessment:** based on code, configs, tests, telemetry, or unverified assumptions?
- **Current/residual risk:** which controls actually exist and have proven effectiveness, and what remains untested.
- **Target risk:** desired level after executing the plan, kept distinct from current state.

A common mistake is changing risk from *High* to *Low* because a control is planned. **Design completion is not verification evidence.**

Example: A new worker has an idempotency mechanism in an ADR, yet an integration test with two concurrent workers still produces duplicate orders. This forces the team to **re-evaluate control effectiveness and residual risk**. Never treat "ADR approved" as proof of "risk mitigated."

### 11.1. Post-Update Risk/Control/Evidence Matrix

| Threat ID | Requirement | Needed Control | Appropriate Evidence | If Evidence Is Missing |
| --- | --- | --- | --- | --- |
| TM-SCHEDULE-01: unauthorized schedule edit | Only authorized principals edit schedules | Object-level authorization across every entry point | Positive/negative tests by account owner and batch paths | Authorization claim insufficiently proven |
| TM-SCHEDULE-07: duplicate processing | Transactions are not duplicated on retries | Idempotency and reconciliation | Duplicate/concurrency tests, data consistency checks | Do not report planned risk reduction |
| TM-SCHEDULE-08: worker secret leak | Credentials protected from unauthorized access with least privilege | Secret manager and workload IAM | IAM reviews, runtime secret access checks, rotation | Document assumptions and limitations |
| TM-SCHEDULE-09: missing audit trail | End-to-end investigation capability | Event schema and correlation | Traceability tests request → event → worker → provider | Traceability conclusion remains limited |
| TM-SCHEDULE-10: backlog causes downtime | System bounds load and recovers per objectives | Queue limits, retry policies, alerts | Load/failure tests, metrics, and runbooks | Assess operational risk |

Evidence forms must fit each control. Scanners detect many code/dependency flaws yet typically do not adequately verify **account-level authorization, business idempotency, or recovery workflows**.

## 12. Managing Assumptions and Discovering New Gaps

Every threat model carries assumptions. Updating the model is an opportunity to verify whether they still hold.

An assumptions table:

| Assumption ID | Old Assumption | Trigger Requiring Re-check | Verification Method |
| --- | --- | --- | --- |
| ASM-01 | Every transfer order goes through the permission-checking API | Adding worker/scheduler | Review event producers, service boundaries, and authorization semantics |
| ASM-02 | Only approved services can publish events | Changing IAM/broker topology | Review broker policies and test permissions in target environment |
| ASM-03 | Staging and production match on key security controls | Changing production cloud region/config | Compare IAM, network, secrets, and deployments |
| ASM-04 | Payment provider returns clear transaction status after timeout | Provider alters API/retry semantics | Contract review, integration/failure testing, reconciliation |
| ASM-05 | All sensitive actions have full audit trails | Moving to asynchronous flows | End-to-end correlation testing |
| ASM-06 | Backups and recovery keys are sufficiently independent | Changing IAM/backup policies | Permission review, restore exercises |

An **unverified assumption** must have an owner, claim impact, and verification milestone. Do not promote an assumption to "true" simply because no counter-evidence appeared.

## 13. From Model to New Requirements and Security Controls

Threat model updates yield value only when critical threats turn into **actionable requirements**.

Example for the duplicate event scenario:

- **Objective:** transaction states and balances stay accurate; no unintended financial effects execute.
- **Requirement:** every business operation has a unique identifier, and repeating the same operation creates no additional effect.
- **Design decision:** apply idempotency aligned to transaction boundaries, ensure consistent state transitions, and provide reconciliation when the provider returns indeterminate results.
- **Control owner:** Backend/DB/worker teams collaborating with Platform and partner.
- **Acceptance criteria:** across defined retry, duplicate event, concurrent worker execution, and timeout scenarios, the system generates no duplicate financial side effects beyond approved expectations.
- **Evidence:** integration tests and reconciliation results on the target build/environment, including failures before and after fixes.
- **Residual risk:** hard-to-simulate cases or provider dependencies are explicitly documented and assessed separately.

A design principle: **never assume "exactly once" is guaranteed by a single queue mechanism alone**. Delivery/consumption semantics, external side effects, and transaction boundaries must be examined together.

### 13.1. How Should Security Controls Change?

Evaluate across four categories:

1. **Preventive:** authorization, validation, least privilege, network segmentation, integrity protection, idempotency.
2. **Detective:** audit events, logs, correlation, alerts, config-drift checks.
3. **Corrective/response:** credential revocation, component isolation, rollback, reconciliation, data recovery.
4. **Compensating:** restricting users/features, extra approvals, heightened monitoring during remediation if approved.

Control count is not a measure of quality. Select controls based on **how they reduce concrete risks and what evidence can be obtained**.

## 14. Linking Claim – Argument – Evidence When the Model Changes

Security assurance does not merely demand a newly versioned threat model diagram. It requires **arguments and evidence for security objectives to be updated too**.

| Component | Before Change | After Adding Scheduler/Worker |
| --- | --- | --- |
| Claim | Only authorized transactions execute | Claim must cover both API-created schedules and worker execution behavior |
| Argument | API checks account owner permissions before transferring | Must prove scheduled orders are validly authorized and worker executes only permitted orders without bypass |
| Evidence | Negative tests at HTTP endpoints | Add scheduler/worker flow reviews, role tests, event integrity, and integration tests |
| Limitation | Excludes batch | Must disclose if worker/batch remains unverified |
| Decision | Permits old release in old scope | New release must evaluate claims and residual risk under new scope |

If old evidence tested only the REST API, it may remain valid for the **unchanged REST API path**, yet does not automatically extend to the worker. Updating the model must identify **which evidence stays valid, which becomes invalid, and which new evidence is needed**.

### 14.1. Evidence Quality

Information to retain:

- Scenario, requirement, control, test, and artifact IDs.
- Architecture version, build/commit, deployment ID, config, or environment.
- Execution date, executor/tool, and test permissions/data.
- Results, limitations, and untested failure conditions.
- Assessor comments and residual risk conclusions.

An approved diagram without implementation verification is **design evidence**, insufficient as runtime behavioral evidence.

## 15. At What Levels Should Models Be Updated?

Not every change requires rebuilding the whole system model.

| Level | When to Use | Update Content |
| --- | --- | --- |
| **Minor delta** | Changing internal endpoint creating no new boundaries, control pattern unchanged | Record change, check assumptions, update related scenarios/tests |
| **Affected-area review** | Adding data flows, roles, services, brokers, providers, or IAM | Update diagrams, threats, controls, and evidence for that area |
| **System reassessment** | Changing identity architecture, major topology, data classification, or wide-scope incident | Revisit assets, boundaries, threat enumeration, risk treatment, and baseline |
| **Urgent assessment** | Relevant incident/zero-day, secret leak, suspected control failure | Determine blast radius, interim containment, open scenarios, then full review |
| **Periodic review** | Checking assumptions, accumulated minor changes, and evidence status | Reconcile model with production and active decisions/exceptions |

Good **risk-based triage** has clear criteria. For instance, any change affecting identity, access rights, money, sensitive data, boundaries, or critical functions must undergo security review; purely presentational changes may simply record "no impact" after screening.

These thresholds are process-design examples, not uniform requirements of a single standard.

## 16. Who Participates and Who Decides?

Threat modeling is **cross-functional** work. The Security Architect may lead technically, yet needs business and operational knowledge from others.

| Role | Contribution During Updates |
| --- | --- |
| Product/Business Owner | Explains new features, data purpose, and business impact levels |
| Service/Risk Owner | Owns risk, remediation priority, decides or escalates to authorized level |
| Security Architect | Identifies boundaries, threat scenarios, assumptions, design requirements, and trade-offs |
| AppSec/Security Engineer | Suggests attack techniques, controls, test criteria, effectiveness reviews |
| Engineering Lead/Developer | Provides actual code paths, API/event designs, implements changes |
| Platform/SRE/Operations | Provides IAM, network, runtime configuration, resilience, logs, and environment differences |
| QA/Assessor | Designs tests and gathers evidence, evaluates verification state |
| Compliance/Audit when relevant | Clarifies requirements or performs independent assessment within assigned scope |
| CISO/appropriate leadership | Advises/approves exceptions or over-threshold decisions per policy |

A distinction to maintain:

- The **threat model updater** is accountable for consistency of diagrams, scenarios, and analysis basis.
- The **control builder** is accountable for implementing protective behavior.
- The **assessor** is accountable for verification quality and evidence limits.
- **Risk owner/delegated authority** is accountable for selecting risk treatments or accepting risk.

Never assume a pull-request author holds authority to **accept security risks beyond their mandate** merely because they described the change.

### 16.1. RACI Example

**R**: Responsible; **A**: Accountable within work scope; **C**: Consulted; **I**: Informed.

| Activity | Service/Risk Owner | Security Architect | Engineering | AppSec/Assessor | Platform/SRE |
| --- | --- | --- | --- | --- | --- |
| Identify affected objectives and assets | **A** | C | **R** | C | C |
| Update DFDs, boundaries, and threat scenarios | I | **A/R** | C | C | C |
| Select design/controls and trade-offs | **A** | **R** | C | C | C |
| Implement code and related configs | I | C | **A/R** | C | **R** for infra |
| Verify behavior and evidence | I | C | C | **A/R** | C |
| Review/accept residual risk | **A/R** if authorized | C | C | C | C |
| Maintain model post-release | **A** | **R** | C | C | C |

This matrix is a reference example; adjust it to avoid two people sharing ambiguous "A" on one decision and to respect actual organizational approval authorities.

## 17. Integrating Threat Model Updates with Pull Requests and Releases

Embedding updates into development catches issues early. Reference workflow:

```mermaid
flowchart TD
    PR["Change / Pull Request"] --> S{"Security-affecting trigger?"}
    S -- "No" --> N["Record no-update rationale and reviewer"]
    S -- "Yes" --> D["Delta analysis and DFD/scenario updates"]
    D --> C["Design controls and test/evidence plan"]
    C --> R["Architecture/Security review"]
    R --> I["Code/config implementation + CI tests"]
    I --> F{"Assurance gate has suitable evidence?"}
    F -- "Not yet" --> X["Remediate / retest / risk decision"]
    X --> F
    F -- "Sufficient per policy" --> L["Lock baseline with release ID"]
    N --> L
    L --> P["Production monitoring + reassessment triggers"]
```

What can be automated:

- PR templates asking whether new data flows, roles, public endpoints, PII, secrets, dependencies, or trust boundaries were added.
- Diffing API schemas, IaC, IAM policies, cloud resources, and dependency manifests to detect changes.
- Checking that critical threat/requirement IDs link to code reviews, tests, or tickets.
- Checking document formatting, diagrams, links, IDs, and required model fields.
- Running security regression, SAST/SCA, secret scanning, and IaC reviews as appropriate.
- Storing artifacts by commit/build, enabling traceability to the model.

**You cannot automatically infer full business risk** solely from a list of changed files. Whenever new data flows or permissions appear, someone understanding the system must evaluate attack paths and impacts.

### 17.1. What Should the Review Gate Inspect?

The release gate should verify:

1. Scope and change IDs reflect the version intended for release.
2. Critical threat scenarios have clear owners, controls, and statuses.
3. Open findings are listed rather than hidden by an un-updated model.
4. Critical controls have appropriate verification evidence.
5. Limitations, dependencies, and exceptions have properly authorized approvers and expiration dates.
6. Release decisions assert only what is supported within evidence scope.

**An "approved" model does not automatically mean an "approved" release.** Design may be sound while execution or testing still fails.

## 18. Versioning and Change History

Treat threat models as auditable architectural artifacts: **stable identifiers, version control, reviews, and traceability**.

Principles:

- Version diagrams, scenarios, assumptions, controls, and evidence mappings.
- Link model revisions to change requests, commits/releases, or incidents.
- Record **who changed it, why, which part, when, and who reviewed it**.
- When editing or retiring scenarios, preserve old ID history and rationale; avoid endlessly minting new IDs for duplicate situations.
- Never overwrite snapshots used for past release decisions; retain snapshots to explain decisions made at that time.
- Use access-controlled links for test reports, audit logs, vulnerability results, and sensitive documents.
- Set triggers and review dates to prevent models from sitting years without reconciling against production.

### 18.1. Short Changelog Example

| Version | Trigger | Delta | Review/Evidence Needed | Status |
| --- | --- | --- | --- | --- |
| TM-v1 | Single-transfer design | API, DB, provider | Review AuthZ and transaction flow | Baseline for old release |
| TM-v2 | Added scheduler/worker | Broker, event, workload identity | New threat IDs, duplicate/retry tests, IAM review | Under assessment |
| TM-v2.1 | Duplicate-processing bug found | Updated idempotency assumption | Fix and concurrency/reconciliation tests | Pending retest |
| TM-v2.2 | Provider timeout semantics changed | Integration point and failure behavior | Reassessment, contract/failure tests | Unconfirmed |

This illustrates the update process; it does not imply these versions were actually verified.

## 19. Sample Threat Model Update Specification

The YAML structure below is **for instructional use only**, not a running configuration and does not itself create assurance evidence:

```yaml
threat_model:
  id: TM-TRANSFER
  revision: "v2"
  status: draft
  service: "scheduled-transfer-api"
  scope:
    environment: "<target-environment>"
    release: "<build-or-commit>"
    included:
      - "Transfer API, schedule storage, broker, worker"
      - "Authentication/authorization and relevant workload IAM"
      - "Payment provider integration boundary"
    excluded_from_direct_testing:
      - "Payment provider's internal infrastructure"
    limitations:
      - "<untested-provider-failure-scenario>"
  baseline_revision: "v1"
  change:
    id: "<change-request-id>"
    reason: "Added scheduled money transfers"
    affected_assets: ["transaction-integrity", "customer-account-data"]
    added_components: ["scheduler", "message-broker", "transfer-worker"]
    new_trust_boundaries:
      - "scheduler -> broker"
      - "broker -> worker"
      - "worker -> payment-provider"
  assumptions_to_revalidate:
    - id: ASM-01
      statement: "All transfer orders are validly authorized"
      owner: "<role>"
      verification: "<design-review-and-test-reference>"
      status: pending
  scenarios:
    - id: TM-SCHEDULE-07
      title: "Duplicate event creates duplicate transaction"
      asset: "transaction-integrity"
      actor_or_event: "Broker redelivery and concurrent workers"
      threat: "Idempotency does not protect transaction boundary"
      impact: "May execute double financial side effect"
      current_risk: "<rating-with-rationale>"
      risk_owner: "<authorized-risk-owner>"
      requirement_id: "REQ-IDEMP-01"
      control_id: "CTRL-IDEMP-01"
      control_status: "<planned-implemented-verified>"
      evidence:
        - "<versioned-concurrency-test-artifact-or-pending>"
      residual_risk: "<rating-only-after-assessment>"
      limitations:
        - "<remaining-scenario>"
  review:
    architect: "<reviewer-role>"
    assessor: "<reviewer-role>"
    risk_owner: "<authorized-role>"
    decision: pending
    updated_at: "<UTC-timestamp>"
  reassessment_triggers:
    - "Changes to IAM model or producer/consumer"
    - "Changes to broker retry behavior or provider API"
    - "Incident, new finding, or ineffective control discovered"
```

Real records must also link to assets, architectural decisions, source/control owners, test cases, and review records. `control_status` and `residual_risk` fields must separate plans from what has been verified.

### 19.1. Sample Model Update Issue

A concise issue/ticket can be used:

```text
Threat Model Update: TM-TRANSFER / CHG-2026-EXAMPLE

Why:
- Added worker processing scheduled money transfers.
Affected:
- Transaction integrity, broker, worker IAM, provider boundary.
Delta:
- New entry point: broker consumer.
- Assumption to verify: all orders are authorized.
- New threats: duplicate events, service-account over-privilege.
Requirements / controls:
- REQ-IDEMP-01 / CTRL-IDEMP-01
- REQ-WORKLOAD-01 / CTRL-WORKLOAD-IAM-01
Evidence needed:
- Concurrent retry tests, producer permission review, log correlation.
Owner:
- Engineering, Platform, Security Architect, Risk Owner.
Decision:
- Pending review; do not infer controls pass.
Release linkage:
- <release-candidate-id>
```

Tickets are coordination tools; assurance assessment requires **real verification artifacts** linked to them.

## 20. End-to-End Scenario: Updating a Threat Model for Java/Spring Boot

### 20.1. Pre-Change Context

A system exposes `POST /api/transfers`. Authenticated users submit transfer orders; Transfer API reads identity from a valid token, verifies the user owns/has rights to the source account, saves the transaction, and calls the provider.

Threat model v1 includes scenarios:

- **TM-01:** user uses someone else's `accountId` to transfer without authorization.
- **TM-02:** transaction data altered or written inconsistently.
- **TM-03:** tokens/secrets leaked.
- **TM-04:** API unavailable when provider or database fails.
- **TM-05:** audit trail insufficient for investigation.

The main control for `TM-01` is object-level authorization at the service layer. The team has tests where user A accesses A's account (permitted) and B accesses A's account (blocked). Conclusion v1 **applies only within the tested release and checked paths**.

### 20.2. New Feature

The team adds scheduled transfers:

1. User calls `POST /api/schedules`.
2. API stores the schedule.
3. Scheduler emits an event when due.
4. Worker consumes the event, creating a payout command.
5. Worker calls the payment provider and updates status.

The assessment scope changes because **execution no longer always happens within the user's request**.

### 20.3. v2 Delta Analysis

| Item | Difference from v1 | Impact |
| --- | --- | --- |
| API | Endpoints to create/edit/cancel schedules | Needs object-level AuthZ on schedules and accounts |
| Job | Scheduler automatically emits events | Must determine authority and origin of events |
| Broker | Commands may be delayed or redelivered | Needs business-level anti-replay/duplication |
| Worker | New workload identity with DB/provider rights | Needs least privilege, secret management |
| Database | Stores schedules and run states | May need constraints, synchronization, and race prevention |
| Provider | Executes orders outside HTTP requests | Timeouts/reconciliation could duplicate orders |
| Logs | Traces span multiple services | Needs end-to-end auditing and correlation |

### 20.4. Additional Threat Scenarios

- **TM-06 — unauthorized schedule edit:** User B guesses A's `scheduleId` and edits the order if the API checks only valid tokens.
- **TM-07 — duplicate order execution:** Two workers process one event and call the provider twice.
- **TM-08 — spoofed event:** An over-privileged service account publishes events directly to the broker.
- **TM-09 — over-privileged worker:** Worker credentials can manipulate data across multiple out-of-scope tenants.
- **TM-10 — lost trace:** API has a correlation ID, yet the worker fails to preserve links to the schedule and provider.
- **TM-11 — flawed recovery:** Restoring the schedule database while old events remain in the queue causes some orders to re-run.

These are **threat hypotheses to assess**; not all are confirmed vulnerabilities.

### 20.5. Requirements and Verification of Changes

| Scenario | Additional Requirement | Evidence to Collect |
| --- | --- | --- |
| TM-06 | All schedule actions verify object permissions at backend | Negative authorization tests across roles and tenants |
| TM-07 | Each business operation causes no duplicate financial effects | Duplicate/concurrency/failure tests and reconciliation data |
| TM-08 | Only permitted identities can publish events | Broker IAM/config review, negative permission tests |
| TM-09 | Worker holds least-privilege rights for DB, secrets, provider | IAM policy review, runtime permission inspection |
| TM-10 | Audit events link the full flow | End-to-end log/alert verification |
| TM-11 | Recovery preserves accurate schedule/transaction processing state | Restore/failover exercises and idempotency checks |

### 20.6. Finding Forces Updating Assumptions

Suppose tests show the worker's duplicate-check uses only an in-process memory variable. When two instances run concurrently, both can call the provider.

This shows the assumption "each event is processed only once" **is not guaranteed in the real architecture**. Actions needed:

1. Log the finding and evidence on the specific build.
2. Assess consequences for the "transaction integrity" asset and current risk level.
3. Redesign idempotency synchronization where consistency is guaranteed, considering provider reconciliation.
4. Add race, retry, timeout, and failover scenarios to the test plan.
5. Engineering implements fixes; QA/AppSec run retests and store evidence.
6. Update threat model, ADRs, controls, residual risk, and release decision.
7. If risk exceeds thresholds, escalate to the proper authority; do not self-mark complete just because code merged.

### 20.7. When the Provider Changes Again

After release, the provider changes timeout behavior: an order might execute while the client receives no result. The model must reopen `TM-07` and the provider boundary flow even though **application code did not change**.

The team must evaluate retry principles, external idempotency, *unknown* states, reconciliation, compensation by design, and contractual assumptions. Old provider evidence from before the change may no longer suffice to support claims.

That is a direct example of **continuous threat modeling tied to security assurance**, rather than stopping at release time.

## 21. Updating After Incidents, New Vulnerabilities, and Audits

Not every trigger comes with a product change specification. For operational events, start from **observed evidence**:

### 21.1. Post-Incident

1. Identify assets and boundaries actually affected.
2. Compare the real attack path against the threat model: known scenario where controls failed, or previously unidentified scenario?
3. Update assumptions, attack paths, consequences, and detection/response capability.
4. Distinguish configuration, implementation, design, and process root causes.
5. Link remediation actions to requirements, controls, and retests/drills.
6. Update evidence and residual risk; report remaining limitations.

If an incident shows one admin credential could shut down both the app and logs, fixing only the credential leak is insufficient. The threat model must revisit **separation of duties and blast radius** of admin privileges.

### 21.2. When a New Vulnerability Appears

Do not assume a new vulnerability is always exploitable in the system; nor ignore it simply because no anomalous traffic is visible.

Verify dependency/version, usage, reachability, configuration, affected assets, compensating controls, and **evidence confidence**. If it can affect architecture/risk, update scenarios or likelihood, remediation priority, and verification plans.

### 21.3. Post-Audit or Test Findings

Findings may alter:

- **Design:** controls fail to address the scenario needing protection.
- **Implementation:** design is sound yet code/config is wrong.
- **Governance:** unclear owner, unexpiring exception policy, missing audit trails.
- **Evidence:** controls may work yet evidence is insufficient to conclude.

Each root cause leads to different actions. Reporting "threat model updated" while implementation findings remain unaddressed must still record **risk status and evidence gaps**.

## 22. Measuring the Effectiveness of Model Updates

Choose metrics reflecting **ability to detect risk-affecting changes and real remediation**, rather than counting written documents.

| Metric | Meaning | Interpretation Warning |
| --- | --- | --- |
| Percentage of critical changes with threat model triage | Are security triggers caught early? | Performative triage can reach 100% while missing real risks |
| Time to update after trigger | Do models reflect systems/vulnerabilities promptly? | Must factor severity and verification duration |
| Percentage of assumptions with owners and evidence | Are critical premises verified? | Paper owners do not guarantee real reviews |
| Traceability from threats to controls/tests | Are there clear verification paths for key scenarios? | Having links does not mean tests fit and pass |
| Findings from paths absent in the model | Discovery coverage and quality | Increasing numbers may reflect better testing |
| Evidence freshness for running releases | Do assurance conclusions apply to the current version? | Fresh evidence can still miss scenarios |
| Time to retest and close findings | Are real flaws fixed and verified? | Fast ticket closure does not mean risk dropped |
| Overdue/under-evidenced exceptions | Are unaddressed risks monitored? | Never delete exceptions just to make reports look good |

The program's goal is **making better decisions and demonstrating measurable risk reduction**, not increasing diagram count.

## 23. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Updating only diagram boxes/arrows | Leaves old threats, assumptions, controls, and tests stale | Update all affected mappings |
| Reviewing only on major releases | IAM, providers, or new threats can invalidate models early | Change/incident triggers plus periodic reviews |
| Assuming small changes have no impact | One IAM permission or route can open a major boundary | Triage by assets, trust boundaries, and privileges |
| Failing to compare against baseline | Unclear which claims or assumptions broke | Retain versions and owner-assigned deltas |
| Adding new threats while forgetting old ones | Old risks change scope yet stay marked addressed | Reassess related scenarios and evidence |
| Marking risk lowered when new controls are proposed | Reports higher assurance than reality | Separate planned, implemented, and verified |
| Running only scanners after changes | Misses business authorization, retries, logging, recovery | Choose verification per risk scenario |
| Ignoring workers/batches/admin | Some paths bypass HTTP controls | Evaluate all entry points and workload identities |
| Accepting "internal network is trusted" | Compromised services can make unauthorized calls | Verify identity, permissions, and integrity at boundaries |
| Omitting versions and environments | Old tests get applied to new configs | Link model/release/build/environment |
| Deleting resolved threats and decision history | Loses audit and investigative capability | Preserve IDs, statuses, change logs, and retest evidence |
| Lacking owners or deadlines | Model reflects bugs yet nobody fixes them | RACI, action plans, escalation, and release gates |
| Confusing reviewers with risk acceptors | Decisions may exceed authority | Follow risk acceptance governance |
| Failing to protect models and evidence | Exposes sensitive diagrams or allows tampering with results | Classify, control access, version, and maintain audit trails |

## 24. Threat Model Update Checklist

Before relying on an updated model for assurance, check:

- [ ] Trigger and purpose of change recorded with ID, owner, and date?
- [ ] Baseline and running version or release candidate confirmed?
- [ ] Before/after diagrams, actors, data flows, trust boundaries, and dependencies compared?
- [ ] Non-UI/API paths examined: workers, events, batches, admin, CI/CD, backups?
- [ ] Assets, data sensitivity, and related business consequences updated?
- [ ] New threats **and** affected old threats analyzed?
- [ ] Invalidated or unverified assumptions explicitly stated?
- [ ] Each critical risk has requirements, controls, owners, and a verification plan?
- [ ] New controls clearly distinguish planned/implemented/verified?
- [ ] Test plan covers positive/negative cases and relevant failure conditions?
- [ ] Evidence retained with build/commit, environment, timestamp, and limitations?
- [ ] Residual risk re-evaluated based on evidence rather than wishful thinking?
- [ ] Findings converted to actions with assignees, due dates, and retests?
- [ ] Exceptions approved by proper authority, with expiration and triggers?
- [ ] Diagrams, threat IDs, ADRs, mappings, and changelogs traceable across versions?
- [ ] Release/operations know when to reopen the model?

A checklist is a management starting point; it does not replace expert judgment on real risk scenarios.

## 25. Applied Exercises

**Exercise 1 — Delta analysis.** A Java/Spring Boot API currently stores customer data in PostgreSQL. The team adds a Redis cache and a CSV export endpoint. List assets, data flows, trust boundaries, actors, threats, and assumptions to update; specify which prior evidence remains valid and what requires new verification.

**Exercise 2 — Distinguishing states.** A threat model marks the control "per-account authorization" as implemented, yet an integration test returns 403 due to an expired token. Explain why that result does not prove account-level authorization; design two tests to verify it.

**Exercise 3 — Workers and duplicate events.** A scheduled job has two workers processing the same message upon broker redelivery. Write a threat scenario stating asset/impact, idempotency requirements, verification methods, and residual risk if provider timeout scenarios remain untested.

**Exercise 4 — Non-code trigger.** The cloud team modifies the application's IAM role allowing it to read the entire secret store. There are no repository changes. Explain how to detect the trigger, scope the delta, identify affected threat IDs, required participants, and remediation evidence.

**Exercise 5 — Release decision.** Model v2 has three new threats, one critical control remains un-retested, and the risk owner asks to release due to a deadline. Draft an assurance summary stating the claim, available evidence, limitations, interim mitigations, and authorized decision-maker.

**Exercise 6 — Incident and updates.** After an attack, the team discovers a service account could edit and delete audit logs. Distinguish configuration flaw, design/assumption flaw, and process gap; design needed updates to the model, controls, and verification.

**Exercise 7 — Continuous review.** Design a change-triage mechanism for Spring Boot repos, IaC, and SaaS/IdP changes. Define triggers requiring security review, how "no impact" rationales are logged, and how to link models to releases and operational events.

**Exercise 8 — Change record.** Create a model update for a new feature following the YAML template above. Mark which new details are only *assumptions*, which controls are *planned*, and what evidence is needed before finalizing residual risk.

## 26. Conclusion

**Updating a threat model** maintains a structured understanding of **assets, data flows, trust boundaries, threat scenarios, and controls** as reality evolves. It starts with a trigger, compares baseline against the new state, updates threats and assumptions, re-evaluates risks, and defines controls and evidence to verify.

For **SECURITY_SECURITY_ASSURANCE**, the most important outcome is not just a fresh diagram, but an **accurate traceability chain**: security objectives → risks → requirements → controls → testing/audit → evidence → conclusions and residual risk → remediation/re-evaluation. When this chain stays updated alongside development and operations, organizations can make defensible security decisions aligned with the **exact system version and current conditions**.

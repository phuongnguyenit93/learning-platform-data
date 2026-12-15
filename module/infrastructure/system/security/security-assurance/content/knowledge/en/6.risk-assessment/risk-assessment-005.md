# Risk Scenarios: Describing What Can Happen to Assess and Prove Security

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **risk scenario** is and distinguish it from threats, vulnerabilities, incidents, test findings, and vague risk statements.
2. Write scenarios specifying **protected objectives, assets, causes/conditions, events, consequences, scope, timeframe, and assumptions**.
3. Use data-flow diagrams, trust boundaries, threat modeling, operational failure events, and business knowledge to discover meaningful scenarios.
4. Trace paths from risk sources to events and consequences; identify preventive, detective, and recovery controls along with remaining gaps.
5. Link scenarios to **likelihood, impact, risk level, accountable owners, security requirements, tests, audits, and evidence**.
6. Write verifiable test criteria, update scenarios after findings/incidents, and apply results in a continuous security assurance program.

In the **SECURITY_SECURITY_ASSURANCE** module, risk assessment does not end at a *High/Medium/Low* table. Organizations need **evidence** showing security objectives translate into requirements, **security controls**, testing, auditing, and remediation. A risk scenario is the bridge: it describes **what can go wrong in the system and why it matters**, so development and operations know what to protect and verify.

## 1. What is a risk scenario?

A **risk scenario** is a structured description of a **plausible event or chain of events**, the conditions enabling it, and its **consequences for organizational objectives**. A good scenario is concrete enough that stakeholders agree they are assessing **the same event**, without having to predict an attacker's exact commands.

Example for a refund system:

> Over the next 12 months, if the API permits editing the recipient bank account after an order is approved without requiring re-approval, an editor could change the beneficiary and cause the system to pay out a refund to another account, causing financial loss, complaints, and reconciliation issues.

This scenario supplies elements that "the API has a bug" lacks:

- **Objective:** Refund only the approved recipient.
- **Assets/process:** Refund records, recipient data, approval state, payout flow.
- **Conditions/weakness:** Approval decision is not bound to the version of beneficiary data.
- **Event under assessment:** An order executes with a recipient different from the approved one.
- **Consequences:** Misdirected payout, loss, disputes, and investigation costs.
- **Context:** Production API, specific edit permissions, 12-month assessment horizon.

In real assessments, verify whether those conditions **actually exist** or remain an assumption. A scenario describes plausible risk; it **does not by itself assert wrongdoing or an actual incident**.

### 1.1. Distinguishing commonly confused terms

| Term | Meaning | Example |
|---|---|---|
| **Security objective** | What the system must guarantee | Payout details match approved details |
| **Threat / threat source** | Actor, activity, or condition capable of causing harm | Privilege abuser, malware, misconfiguration, third-party outage |
| **Vulnerability / weakness** | Flaw that can be exploited or cause an incident | Not checking record version when disbursing funds |
| **Threat event** | Action or phenomenon that can lead to an unwanted outcome | Submitting a request to change recipient account post-approval |
| **Risk event** | Event chosen as the anchor for assessing likelihood | Refund order executes with the wrong recipient |
| **Risk scenario** | Conditions, progression, and consequences around a risk event | Privileged user alters recipient field, misdirects payout, causes loss |
| **Impact / consequence** | Effect if the event occurs | Financial loss and complaint-handling obligations |
| **Control** | Mechanism to prevent, detect, limit, or recover | Re-verify approved snapshot before execution, reconciliation, and alerts |
| **Finding** | Conclusion about a deficiency backed by evidence | Pentest reproduced editing recipient details after approval |
| **Incident** | Actual event requiring response per policy | A misdirected payout to another account actually occurred |

**Scope note:** One weakness can yield **multiple risk scenarios**, and one scenario can stem from **multiple weaknesses**. For example, unauthorized invoice access can arise from an IDOR bug, overly broad admin rights, or public object storage. Each path has different controls and likelihood, so decide how to group or split them to avoid ambiguous assessments.

### 1.2. Risk scenarios are not only for intentional attacks

Security-relevant scenarios can arise from:

- **Intentional actors:** Exploiting authorization bugs, account takeover, supply-chain attacks, privilege abuse.
- **Human error:** Misconfiguration deployment, granting wrong permissions, accidental deletion, posting secrets publicly.
- **Technical/process failures:** Duplicate message processing, race conditions, incomplete transaction recovery, expired encryption keys.
- **Third-party dependencies:** Identity provider outage, delayed vendor breach notice, breaking API change.
- **Physical/environmental events:** Power outage, fire, link loss, hardware failure at critical operations sites.

When assessing, distinguish **causes**, **events**, and **consequences**. A cause like "weak authorization" is too vague to guide investments; the event "unauthorized record read" leads directly to specific requirements and test evidence.

## 2. What components does a quality scenario need?

Template:

> **Within [timeframe/context]**, due to **[actor or risk source]** encountering **[condition/weakness]**, **[clearly described event]** can occur in **[system, data, business flow]**, leading to **[consequences to objectives]**, while **[notable existing controls or limits]** apply.

Do not cram every detail into one sentence; store components in distinct fields inside the risk register for easy updates and verification.

| Component | Question to answer | Example |
|---|---|---|
| **Risk ID and short name** | How to find, link, and track? | `RSK-REFUND-017` – Refund paid to unapproved beneficiary |
| **Business/security objective** | What must always remain true? | Only disburse the approved amount and recipient |
| **Assets and scope** | Which components/data/environments are at risk? | Refund API, DB, payout worker, production |
| **Actor/risk source** | Who or what can initiate it? | Employee abusing privileges or app sending bad request |
| **Weakness/condition** | Why can the harmful path exist? | Approval not bound to executed version |
| **Event to assess** | Which successful event is counted? | Transferring funds to an unapproved beneficiary |
| **Sequence of events** | Which steps or trust boundaries are crossed? | Edit data → order still treated as approved → worker executes |
| **Consequences** | Which objectives are affected and to what extent? | Financial loss, complaints, reconciliation breach |
| **Timeframe** | Over what period is it assessed? | 12 months from assessment date |
| **Current controls** | What measures operate, and where are their limits? | RBAC, logs; no version check yet |
| **Assumptions/uncertainty** | What is unverified or may change? | Legacy batch processing path not yet tested |
| **Owner and evidence** | Who is accountable and where is the basis? | Risk owner, test report, threat model, deployment ID |

### 2.1. Writing events clearly enough to assess likelihood

Compare:

| Vague description | Assessable description |
|---|---|
| "System risks data leakage" | "An authenticated partner account reads at least one invoice of another partner via the export report API within the next 12 months" |
| "Could suffer DDoS attack" | "Payment app fails availability targets during peak hours because request traffic exceeds capacity and rate limiting is insufficiently effective" |
| "Backup system fails" | "When restoring the DB after storage failure, backups fail to meet the committed recovery point objective, losing unrecreatable transaction data" |
| "Insecure CI/CD" | "An account with pipeline write access deploys an unapproved artifact to production, altering the service's authorization checks" |

**The event being assessed** must be separated from monitoring signals if their meanings differ. "A WAF alert fired" is one detection event; "unauthorized data was read" is a different security event. Never substitute alert frequency directly for successful-event frequency.

### 2.2. Choosing the right granularity

A scenario as broad as "hackers attack cloud" yields no verifiable controls. A scenario as narrow as "HTTP GET at 10:05 with ID 1234 returns 200" is a **test case**, not a manageable risk.

Choose granularity where:

1. Event and consequences **are understood consistently across stakeholders**.
2. Paths causing the event share **relatively uniform risk drivers and controls**.
3. An appropriate **risk owner** can be held accountable for consequences.
4. **Requirements, tests, evidence, and treatment decisions** attach cleanly without hiding exceptions.

If two harmful paths have vastly different likelihoods or controls, consider splitting them into linked scenarios. If one path impacts multiple assets, document **propagation scope** to avoid double-counting loss estimates.

## 3. Finding scenarios from real systems and objectives

Do not rely solely on generic vulnerability checklists. Scenarios must originate from **what the organization needs to protect**, then explore how that can fail.

### 3.1. Examining objectives and data

First identify:

- **Business objectives:** Accurate transfers, accurate fulfillment, ledger integrity, service continuity, customer commitments.
- **Security objectives:** Confidentiality, integrity, availability, origin authentication, traceability, and recovery per requirements.
- **Critical assets:** Customer records, keys, tokens, databases, deployment artifacts, audit logs, admin privileges.
- **Constraints:** Contractual duties, data classification, regulatory demands, retention periods, organization-set RTO/RPO targets.
- **Failure metrics:** When is the protected goal considered broken? Who detects and verifies it?

For example, "Every refund order must match approved contents" yields sharper questions than "Protect the API": can the recipient change before/after approval, can duplicate processing occur, can two concurrent requests overwrite state?

### 3.2. Examining trust boundaries and data flows

Consider a refund service:

```mermaid
flowchart LR
    U["Refund<br/>requester"] --> A["Refund API"]
    M["Approver"] --> A
    A --> D[("Refund DB")]
    A --> O["Outbox / event queue"]
    O --> W["Payment worker"]
    W --> P["Payment partner"]
    W --> R["Reconciliation"]
    A --> L["Audit log"]
    W --> L
```

Every connection and every **handoff of control** can generate distinct scenarios:

| Boundary/processing point | Scenario-discovery questions |
|---|---|
| Client → API | Can the client modify server-only fields, forge roles, or swap resource IDs? |
| Approver → transaction data | Can post-approval data change without re-approval? |
| API → DB | Are transactions, constraints, concurrency controls, and DB access permissions sound? |
| DB → queue → worker | Do duplicate, out-of-order, or replayed messages cause double payouts? |
| Worker → partner | Do ID mismatches, timeouts/retries, or response-verification errors record wrong states? |
| API/worker → audit log | Can logs be deleted, altered, or silently stopped undetected? |
| CI/CD → production | Can unapproved artifacts or configurations be deployed? |

Just one system already yields multiple scenarios. Avoid merging all of them into "refund risk," because **changing recipient**, **paying twice**, **losing evidence**, and **inability to recover** have distinct causes, controls, and consequences.

### 3.3. Sources for collecting scenarios

| Source | How to leverage? | Limitations to remember |
|---|---|---|
| **Threat modeling** | Identify actors, trust boundaries, threat events, and attack paths | Does not guarantee listing every implementation bug |
| **Business process mapping** | Find mandatory steps, approvals, and state transitions | Must verify how the system actually enforces them |
| **Asset/data-flow inventory** | Find sensitive data, integrations, dependencies, and storage | Can be stale after changes |
| **Vulnerability assessment/pentest** | Provides evidence a weakness is exploitable | A finding alone doesn't determine full business risk |
| **Incident/postmortem** | Uses past incidents to uncover failure paths and weak controls | Does not guarantee future frequency |
| **Change/architecture review** | Detects new flows, roles, vendors, or configs | Effective only if changes are captured |
| **Audit and control testing** | Identifies control gaps, exceptions, process failures | Results depend on audit scope and timing |
| **Operations/monitoring** | Spots anomalous retries, unauthorized access, drift, recovery errors | Missing logs/alerts can hide events |
| **Threat and industry intelligence** | Suggests new attack paths relevant to assets | Applies only if the organization has matching exposure |

Thinking frameworks like **STRIDE** (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege), attack trees, failure mode analysis, or business-flow modeling help uncover scenarios, yet **never replace** defining concrete consequences, likelihood, and system-specific controls.

## 4. From conditions to events and consequences

Scenario analysis can follow a chain:

```mermaid
flowchart TD
    A["Objective: pay the exact<br/>approved recipient"] --> B["Condition: recipient edit access<br/>exists post-approval"]
    B --> C["Action: alter recipient"]
    C --> D{"Verify approved snapshot<br/>before execution?"}
    D -- "Yes, block" --> E["Order rejected<br/>or re-approval required"]
    D -- "No" --> F["Risk event:<br/>payout to wrong recipient"]
    F --> G["Consequences: loss,<br/>complaints, reconciliation"]
    F --> H["Detection/response:<br/>reconciliation, logs, freeze flow"]
```

Analysis must clarify **which event counts as having occurred**, not merely list steps that might lead to it.

### 4.1. Preconditions, failure points, and assumptions

For the example above:

- **Permission condition:** An account is allowed to edit recipient details after approval.
- **Technical condition:** Approval decision is not tied to an immutable snapshot/version.
- **Process condition:** Payout worker reads current data without checking approved contents.
- **Event to assess:** Order executes to a different account.
- **Consequence conditions:** Whether transaction is reversible, amount, detection speed, resolution timing.

Do not treat conditions as independent variables if they are causally linked. For instance, the approval flaw and worker flaw might trace to the **same architectural decision**; multiplying two unsupported independent probabilities skews likelihood.

### 4.2. Distinguishing root causes from missing controls

When writing scenarios, a cause may sit in:

- **Design:** Approval immutability never defined; no object-level policy.
- **Implementation:** Authorization check skipped on an endpoint or background job.
- **Configuration:** Feature flag enables legacy path, over-privileged account, public bucket.
- **Process:** Changes unreviewed, missing regression tests, non-expiring exceptions.
- **Operations:** Missing monitoring, untested restores, duplicate queue processing undetected.

Note: **missing a specific control does not automatically mean high risk.** Evaluate whether other controls block the harmful path, which objective is truly impacted, and the level of exposure.

### 4.3. Branching scenarios instead of lumping all effects together

Suppose an admin account is compromised. Branches can lead to:

1. **Data leak:** Attacker exports the customer database.
2. **Data tampering:** Attacker alters payment details.
3. **Loss of availability:** Attacker deletes or locks critical resources.
4. **Loss of detection:** Attacker disables logs/alerts to hide activity.

Branches **share an initial condition**, so track their relationship. However, impacts and controls differ per branch; create a **parent scenario** with child scenarios or linked risk items. Avoid summing losses when branches actually describe overlapping views of the same event.

## 5. Turning scenarios into security assurance requirements and evidence

Scenarios add value when they drive **testable security requirements** and accountable controls.

### 5.1. Example scenario → control → verification matrix

| Scenario | Requirement to uphold | Security controls | Required evidence |
|---|---|---|---|
| Recipient altered after approval | Payout details must match approved version | Immutable version/snapshot, server-side state check, authorization | Recipient-edit tests, DB states, approval logs, and release build |
| Refund message reprocessed | One business order never pays twice | Idempotency key, unique constraint, appropriate transaction/outbox | Retry/replay tests, transaction reconciliation, deduplication logs |
| User reads unauthorized invoice | Every read enforces object-level authorization | Object-level authorization, policy tests, permission review | IDOR tests, policy, test results on matching version |
| CI artifact tampered pre-deploy | Only built/approved artifacts deploy | Pipeline controls, write restrictions, provenance/digest checks, release policy | Commits, build records, artifact digests, deployment records |
| DB failure unrecoverable | Recovery meets published targets | Backups, separation of duties, restore testing, runbooks | Restore results, measured RPO/RTO, test history |
| Audit log tampering undetected | Sensitive actions leave trustworthy trails | Segregated log permissions, tamper-resistant storage, missing-log alerts | Access reviews, retention config, log-edit tests, alert tests |

**Distinguishing control types:**

- **Preventive:** Blocks unauthorized edits, replays, bad deployments, data leaks.
- **Detective:** Captures anomalies, reconciliation mismatches, drift, missing logs.
- **Corrective:** Isolates accounts, restores systems, reverses transactions per policy, patches and retests.
- **Mitigating:** Enforces caps, segmentation, data minimization, fallback to manual workflows.

A control can influence both likelihood and impact, so specify **which link in the chain**. For example, an alert after funds are misdirected does not undo the initial misdirected payout; it can curb follow-on payouts or improve recovery.

### 5.2. Turning scenarios into test criteria

For the wrong-recipient refund scenario, write a requirement:

> **SEC-REFUND-01:** Whenever the recipient or amount changes after approval, the system must invalidate the prior approval or reject execution until the new version is approved.

Example test written in *Given–When–Then* style:

```gherkin
Feature: Integrity of approved refund

  Scenario: Recipient is changed after approval
    Given refund R1 has beneficiary A and status APPROVED
    And approval refers to refund version 5
    When a user with edit permission changes beneficiary to B
    And a payment worker attempts to execute refund R1
    Then the worker must not pay beneficiary B using approval for version 5
    And the refund must require fresh approval or execution must be rejected
    And an audit event must record the relevant decision

  Scenario: Duplicate payment event
    Given payment request P1 has already been processed successfully
    When the same business request P1 is delivered again
    Then no second payment side effect is created
    And the repeated delivery can be traced
```

Testing must specify **environment, version, processing paths, and outcome verification methods**. A unit test only proves a validation function works in isolated cases; concluding on the payout flow requires integration testing across transactions, queues, and related worker paths.

### 5.3. Quality of evidence

Evidence supports an assurance conclusion when it answers:

1. **Which scenario?** Explicit Risk ID, event, and control/requirement ID.
2. **Which control?** Which protective conditions and pass criteria were tested?
3. **Where applied?** System, endpoints, user groups, data, environment, and version.
4. **What outcome?** Test inputs, observations, expected outcomes, actual outcomes, deviations.
5. **Who and when?** Executor/reviewer, timestamp, build/config; appropriate independence?
6. **How far does the conclusion reach?** What went untested, which assumptions remain open?
7. **Is it trustworthy?** Stored securely, protected from unauthorized modification/deletion, and reproducible?

Never conclude "risk is controlled" merely from a ticket marked *Done*, an unscoped "All tests passed" report, or a config screenshot without operational confirmation.

## 6. Assessing likelihood, impact, and residual risk by scenario

A sound scenario ensures both risk components evaluate **the right target**:

- **Likelihood:** Probability the **defined event** occurs within the horizon, given exposure, threat sources, and current controls.
- **Impact:** Consequence magnitude if the event occurs, considering data, money, customers, operations, legal duties, and recoverability.

Record **timeframe**, method, and assessment confidence. A 1–5 scale or *Low/Medium/High* labels carry meaning only once the organization defines criteria. Avoid assigning exact percentage probabilities from subjective judgment or equating CVSS scores with scenario-wide likelihood.

### 6.1. Illustrative assessment example

| Component | Assessment for wrong-recipient refund scenario | Basis/limitations |
|---|---|---|
| **Pre-control-effectiveness likelihood** | High on organization's hypothetical scale | Post-approval edit path exists; approval not bound to snapshot |
| **Impact** | High | Can misdirect funds causing loss and user disputes |
| **Current controls** | RBAC and audit logs | Restrict permissions and aid tracing, yet do not block post-approval edits |
| **Current residual likelihood** | May still be high | No evidence of server-side check before execution |
| **Target post-fix level** | Expected to drop if tests pass | Forecast only, not an actual evaluation before retest |
| **Uncertainty** | Legacy batch path unverified | Must bound conclusions or add tests |

*Ratings are hypothetical for learning methodology, not results from an actual service.*

### 6.2. Do not confuse "code fixed" with "risk reduced"

Distinguish these milestones:

1. **Plan approved:** Zero protective effect yet.
2. **Code fixed/merged:** Source changed; not yet proven in production.
3. **Control deployed:** Confirmed build/configuration and scope.
4. **Control verified:** Tests or monitoring sufficiently show it blocks/detects the harmful path.
5. **Risk reassessed:** Risk owner uses actual control evidence to update residual risk and treatment decisions.

If a legacy API route, tenant, deployment region, or background job stays out of scope, never extrapolate test passes on the fixed portion to the whole scenario.

### 6.3. Confidence and assumptions

Example of **high likelihood yet low confidence**: A plausible attack path is described for a large system, yet nobody verified whether production enables that path and activity logs are incomplete. Never lower likelihood just due to missing data; record the uncertainty and assign evidence-gathering actions.

For rare, severe-impact risks, apply cautious judgment or analyze *best–base–worst* scenarios. Never multiply attack-chain probabilities without valid dependency models and data.

## 7. Storing scenarios in the risk register and managing accountability

Scenarios need **stable identifiers** linking threat models, requirements, security controls, tests, findings, incidents, treatment decisions, and audit evidence.

### 7.1. Structured record example

The YAML below is **simulated instructional data**, not a mandatory format for any governance tool:

```yaml
riskId: RSK-REFUND-017
title: Refund paid to a beneficiary not approved
system: Refund Service
environment: production
businessObjective: Pay only the approved refund recipient and amount
scenario:
  assessmentHorizon: 12 months
  source: Privileged editor or application workflow defect
  preconditions:
    - Beneficiary data remains editable after approval
    - Execution reads current data without checking approved version
  event: Payment is executed using an unapproved beneficiary
  consequences:
    - Financial loss
    - Customer complaint and reconciliation effort
  trustBoundaries:
    - Refund API to database
    - Database/outbox to payment worker
  assumptions:
    - At least one editing role can reach the affected workflow
  limitations:
    - Legacy batch payment path not assessed
assessment:
  likelihood: high
  impact: high
  confidence: medium
  method: qualitative
  assessedAt: 2026-11-28
  controlEvidence:
    - AUTHZ-REVIEW-REFUND-04
    - TEST-REFUND-APPROVAL-BYPASS-07
  residualRiskStatus: open
governance:
  riskOwnerRole: Payments Business Owner
  systemOwnerRole: Refund Service Owner
  actionOwnerRole: Refund API Lead
  decision: mitigate
  nextReview: 2026-12-12
treatment:
  plannedControls:
    - Approval bound to immutable payment-data version
    - Server-side version check before payment
    - Reconciliation and monitored audit logs
  verificationCriteria:
    - Editing beneficiary invalidates old approval
    - Replay never produces a second payment effect
  findingId: FIND-REFUND-014
```

Real records should list **named role holders**, document versions, next review dates, and links to access-controlled evidence. A *decision: mitigate* field is a **treatment choice**, not proof the measure is complete.

### 7.2. Role assignments

| Role | Contribution to scenario |
|---|---|
| **Business owner / data owner** | Identifies critical goals, sensitive data, and business consequences |
| **System owner** | Defines system, scope, dependencies, versions, and component owners |
| **Risk owner** | Accountable for risk, treatment plans, decisions, or proper escalation |
| **Security architect / threat modeler** | Identifies threat sources, attack paths, trust boundaries, and control design |
| **Control owner / engineering** | Implements and operates controls; provides design and execution evidence |
| **Security assurance / QA** | Designs/runs tests and evaluates effectiveness; states conclusion limits |
| **Internal audit** | Performs independent assessment per assigned scope and tracks audit findings |
| **Exception approver** | Accepts residual risk within delegated authority, with clear expiry and conditions |

Whoever discovers a vulnerability **is not automatically the risk owner**, and whoever fixes a bug **does not hold authority to accept** resulting risk. When risk exceeds thresholds, the risk owner escalates to proper authority; an internal sign-off never overrides mandatory legal/contractual obligations.

## 8. End-to-end scenario assessment workflow

```mermaid
flowchart TD
    A["Define objectives, assets,<br/>and system scope"] --> B["Identify risk sources,<br/>weaknesses, and event paths"]
    B --> C["Write scenario: conditions<br/>→ event → consequences"]
    C --> D["Check assumptions, boundaries,<br/>timeframe, and evidence"]
    D --> E["Estimate likelihood,<br/>impact, confidence"]
    E --> F["Evaluate current controls<br/>and residual risk"]
    F --> G{"Need treatment or<br/>more evidence?"}
    G -- "Yes" --> H["Assign actions, implement,<br/>test, audit, retest"]
    H --> D
    G -- "Sufficient basis" --> I["Risk owner decides<br/>or escalates"]
    I --> J["Monitor, detect changes,<br/>and reassess"]
    J --> B
```

### 8.1. Step 1 — Define objectives and invariants

Ask "what must always hold true?" before asking "what could a hacker do?" For instance, **a transaction ID must pay out at most once** is a business invariant. From this, uncover duplicate-message delivery, non-atomic idempotency keys, race conditions, or partner timeouts.

### 8.2. Step 2 — Build conditions and event paths

List **actors/failure sources, permissions, weaknesses, assets, trust boundaries**. Use real architecture and processing flows. Avoid listing a technology name or CVE without connecting it to harmful behavior.

### 8.3. Step 3 — Define the event milestone and consequences

Pick the likelihood counting point: **one misdirected payout** or **one accepted unauthorized edit request**? Those two milestones differ, and control effects differ too. Then rate consequences by asset classification, data, and recoverability.

### 8.4. Step 4 — Verify feasibility and evidence quality

Collect threat models, permission reviews, negative tests, logs, incident records, vendor reports, or recovery tests. Distinguish **cases with direct evidence** from **assumptions**.

### 8.5. Step 5 — Evaluate and prioritize

Use the organization's agreed method to evaluate likelihood, impact, and remaining risk. Focus on **action priority** rather than fabricating high-precision figures when inputs are weak.

### 8.6. Step 6 — Choose treatment and collect evidence

You can **avoid, mitigate, partially share/transfer consequences, or accept** risk within policy. When mitigating, assign an action owner, due date, and verification criteria. When accepting, record **authorized approver, scope, rationale, conditions, and review deadline**.

### 8.7. Step 7 — Operate and continuously update

Revisit scenarios after **incidents, new vulnerabilities, major releases, config/IAM changes, vendor integrations, audit findings, logging loss, exception renewals, or data/scale shifts**. Retain history so auditors understand why assessments changed.

## 9. Integrated example: one system, three distinct scenarios

An e-commerce platform accepts orders, collects payments, sends events to a warehouse, and reconciles daily. Engineering wrote: "The system has high security risk." To enable actionable decisions, the assessment team splits it into three scenarios:

| Scenario | Event and consequence | Conditions/paths | Priority controls and evidence |
|---|---|---|---|
| **SC-01: Unauthorized order viewing** | An account reads another person's order → confidentiality loss | API authenticates without object-level authorization | Multi-role IDOR tests, policy code review, verified build deployment |
| **SC-02: Duplicate payment transaction** | Retries double-charge → ledger mismatch and disputes | Timeouts, message redelivery, missing unique business key | Idempotency, transactions, replay/concurrency tests, reconciliation |
| **SC-03: Inability to recover ledger** | DB loss prevents recovery within target → outage and inconsistency | Backups never restore-tested; wrong storage region dependency | Backup policy, restore tests, measured RPO/RTO, runbooks |

**Why not merge them?** All three affect the platform, yet differ in **event, security objective, likelihood model, impact, and control type**. Recording a single "High" could cause the team to overlook **recovery drills** after finishing API testing, or mistake an IDOR fix for proof that all risks are managed.

### 9.1. Deep dive into SC-02: duplicate transaction

**Objective:** Each approved payment request creates at most one valid debit effect.

**Scenario:** Within a 12-month operating period, a worker can re-receive the same payment event after a timeout. Without an atomically checked idempotency key, the worker may submit two transactions to the partner system, causing double-charging and reconciliation mismatches.

**Questions to answer:**

1. Does the broker guarantee *at-least-once* delivery, and under what conditions does it redeliver?
2. Does the request ID stay stable on retries, or do gateways/services mint new IDs?
3. Are unique constraints and transactions wrapped around marking a request "processed"?
4. If the partner processed it yet the response timed out, can retries trigger a new effect?
5. Do manual paths, batch jobs, DLQ replays, and disaster recovery share the same deduplication mechanism?
6. If mismatches still occur, how fast does reconciliation detect and fix them?

**Verification design:**

- Submit one request and simulate dropped responses at multiple hops, forcing worker redelivery.
- Run two workers processing the same business key concurrently.
- Check **successful transaction counts at the partner system**, not just internal "processed" logs.
- Cross-check DB transactions, outbox, payment states, and partner outcomes.
- Verify alerts/reconciliation by intentionally injecting controlled mismatches in an authorized environment.

A **valid assurance conclusion** states *which retry paths were tested, which build, which partner API version, and remaining limitations*. Testing one Java deduplication helper cannot prove every payout path is safe.

### 9.2. How to prioritize

Owners should not apply a naive "fix whichever has the most findings first" rule. Combine **impact with likelihood, uncertainty, criticality, obligations, and current control effectiveness**. A rare scenario that destroys the accounting ledger cannot be ignored just because the system has never experienced it.

## 10. Common pitfalls when writing scenarios

| Pitfall | Consequence | How to improve |
|---|---|---|
| "Gets hacked," "data leak," "cloud is risky" | Fails to specify event, boundaries, and assessable likelihood | State actor/conditions, event, asset, and consequences |
| Copying raw scanner findings | Disconnects weaknesses from business objectives | Translate findings into one or more paths to events/consequences |
| Treating every scenario as a hacker attack | Misses accidental errors, operational outages, and third parties | Include misconfiguration, concurrency, backups, vendors, and people |
| Omitting timeframe | Hard to interpret likelihood or compare assessments | Record timeframe alongside applicability conditions |
| Confusing attack attempts with successful events | Uses alert counts to skew likelihood | Define the exact milestone event to count |
| Cramming multiple objectives into one scenario | Single score hides distinct controls | Split or link scenarios by objective, path, and owner |
| Omitting assumptions, versions, and untested routes | Evidence quickly loses validity | Record scope, environment, deployment ID, and conclusion limits |
| Summing impacts of correlated branches | Double-counts one loss from the same event | Analyze dependencies and consequence aggregation rules |
| Lowering risk when ticket turns "fixed" | Unverified whether control runs or works | Gather deploy records, regression tests, and operational evidence |
| No risk owner—only bug assignees | Nobody owns decisions, priority, or escalation | Assign distinct risk owner, control owner, and action owner |
| Accepting risk indefinitely | Exceptions linger forever unreviewed | Require proper authority, conditions, expiry, and reassessment triggers |

## 11. Practice exercises

### Exercise 1 — Rewriting vague risk statements

Engineering wrote in the risk register: **"Database might fail, affecting security."**

**Task:** Write two distinct scenarios: (a) an application account with excessive DB permissions deletes transaction data; (b) restore procedures fail recovery targets after storage loss. For each, list **cause, event to count, consequences, timeframe, current controls to inspect, evidence to collect, and accountable roles**.

**Hint:** Scenario (a) centers on least privilege, data immutability, and delete prevention; scenario (b) centers on recoverability and RPO/RTO. Both impact data, yet via different paths.

### Exercise 2 — From diagram to scenarios

An API receives transfer requests, writes to DB, emits queue events, and calls a partner. Clients can retry on timeout.

**Task:** Identify at least **three boundaries**, write **three distinct scenarios** (post-approval amount modification, duplicate processing, missing logs), distinguishing *risk event* from *consequence*. Pick two negative test cases per scenario.

**Hint:** To avoid lumping together, distinguish "wrong payout amount," "double debit," and "untraceable sensitive action"; each has distinct controls and evidence.

### Exercise 3 — Assessing evidence sufficiency

After a pentest, engineering reports the unauthorized-invoice bug is fixed. Staging unit tests pass, yet production still enables a legacy route and logs remain unchecked.

**Task:** Write the limitations of the current assurance conclusion, propose further tests and evidence; identify risk owner, control owner, conditions to reassess residual risk, and events triggering reassessment.

**Hint:** Tie scenarios to the **exact version and active routes**. Never infer from one passing test that all attack paths are closed.

### Exercise 4 — Building a scenario tracking table

Using the three scenarios from Section 9, build a table with: *Risk ID, system owner, risk owner, event, impact, likelihood, confidence, control owner, current evidence, gaps, action owner, due date, next review*. Explain why one likelihood rating or one "test passed" record cannot cover all three.

## 12. Pre-approval checklist for a risk scenario

- **Objective:** Do I know what must be protected and why it matters to the business?
- **Scope:** Are systems, data, versions, environments, and trust boundaries specified?
- **Event:** Can I state precisely what must happen for the scenario to materialize?
- **Cause:** Are threat source, weakness, conditions, and harmful path distinguished?
- **Consequence:** Linked to specific confidentiality, integrity, availability, or business goals?
- **Timeframe:** What period and assumptions does likelihood refer to?
- **Controls:** Are current controls, owners, effectiveness, limits, and gaps known?
- **Evidence:** Can the scenario trace to tests, audits, logs, findings, builds, and assessments?
- **Uncertainty:** Are unknowns and untested areas explicitly noted?
- **Governance:** Are risk owner and authorized decision-maker identified?
- **Lifecycle:** Are actions, due dates, retest conditions, and reassessment triggers set?

**Key takeaway:** A good risk scenario ensures all parties answer the same set of questions: **what can happen, why, where, with what consequences, which controls reduce the risk, and what evidence proves it**. This is the foundation for explainable risk assessment and operating a **continuous security assurance** program rather than merely maintaining lists of bugs or risk scores.

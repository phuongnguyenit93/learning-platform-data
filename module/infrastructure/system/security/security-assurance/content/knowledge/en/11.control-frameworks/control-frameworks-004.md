# Control Procedure: Execution and Verification Procedures for Security Controls

## Learning Objectives

After this lesson, learners will be able to:

1. Explain a **control procedure** and distinguish it from a **control framework, policy, standard, control objective, control design, runbook, test procedure, and evidence**.
2. Translate a security control from a control framework into **repeatable operational steps** with clear scope, inputs, triggers, accountable roles, decision criteria, outputs, and exception handling.
3. Design procedures corresponding to **preventive, detective, corrective**, and recovery controls; combine manual steps, automation, and independent verification.
4. Write control procedures incorporating **segregation of duties, monitoring, sensitive data protection**, deviation management, approvals, and auditable evidence retention.
5. Distinguish assessments of **design**, **implementation**, and **operating effectiveness**; verify the overall quality of a *population* and sample with sound rationale.
6. Establish traceability records: **security objective → risk → requirement → control → procedure → execution run → evidence → finding → retest**, supporting continuous security assurance.
7. Organize improvements when a procedure fails to run, tooling changes, responsibilities are unclear, or exceptions expire.

In the **SECURITY_SECURITY_ASSURANCE** module, selecting security controls from a control framework is only the starting point. To prove a system meets security objectives, the organization needs to know **where, when, by whom, under which decisions, and with what verifiable outcomes** a control is executed. A control procedure turns paper requirements into operational action, giving testing, audits, finding remediation, and risk reassessment solid footing.

## 1. What Is a Control Procedure?

A **control procedure** is a governed description of the **execution sequence, conditions, and responsibilities** so a security control is implemented or operated according to objective within a defined scope. A procedure may be a series of human actions, an automated workflow, or a combination of both.

Example security objective:

> Only people and services with a valid business need may hold production administrative privileges.

A control meeting this objective might be **reviewing privileged access periodically and after major changes**. Yet stating “an access review control exists” is insufficient. The control procedure must specify:

- Which authoritative sources provide **account and permission lists**, including human accounts, service accounts, emergency accounts, and vendor identities.
- Which **owner catalogs, job duties, approvals, and permission policies** they are reconciled against.
- Who **reviews**, who **decides**, who **revokes**, and who **re-verifies**, and whether segregation of duties holds.
- When an unowned account, excessive privilege, or inactive account is found, how it must be **handled/escalated**.
- Evidence must include the **population list, reviewer determinations, remediation tickets, post-change IAM state**, and completion timestamps.
- What happens if **extraction APIs fail, data is incomplete, or reviewers are absent**.

It is **repeatability and verifiability** that distinguish an effective procedure from a promise that “operations will check when needed.”

### 1.1. Related but Non-Synonymous Concepts

| Concept | Role | Example |
|---|---|---|
| **Control framework** | System grouping objectives and controls for selection and governance | Catalog of access, change, logging, and recovery control groups |
| **Policy** | Enterprise declaration of obligations and principles | Production privileges must align with duties and be reviewed |
| **Standard / baseline** | Testable minimum requirements by system/technology | Admin accounts require an owner and approval; exceptions are time-bound |
| **Control objective** | Protective outcome to achieve | Restrict administrative privileges beyond business need |
| **Control activity / control** | Mechanism designed to achieve the objective | Privileged access review and revocation |
| **Control procedure / SOP** | Who does what, when, using which inputs, how deviations are handled, and what is retained | IAM extract → verify owner → decide → revoke → retest |
| **Runbook / work instruction** | Detailed step-by-step instructions for one task or situation | How to export an IAM report, inspect a specific permission |
| **Test procedure** | How testers/auditors evaluate whether the control operates | Select a review cycle and verify privilege revocation evidence |
| **Evidence / record** | Trace of execution and results, not just instructions | IAM export, approval decisions, change logs, test results |
| **Finding / remediation** | Identified gap and how it is resolved | Over-privileged shared service account unrevoked; owner and due date assigned |

In particular, a **control execution procedure** and a **control testing procedure** are different. Operations executes access reviews; assurance may test that execution via records, source reconciliation, and re-checking selected cases. Writing a good test procedure does not mean the control itself was executed properly.

### 1.2. A Procedure Does Not Mean a Long Document

Some controls execute automatically—for example, an API denying cross-tenant access on every request. The procedure must still define:

- How rules/policies are **defined and approved**.
- Who has permission to **deploy and modify** them.
- How to confirm the right rule is active in production.
- Under which cases **regression tests, drift checks, and bypass response** are required.
- What the evidence set and conclusion limits are.

Do not add artificial manual steps onto a control fully implemented in code. **The procedure must govern the activities the control depends on**, including maintenance and verification.

## 2. From Control Framework to System Procedure

A control framework provides structure; the organization must select, interpret, and tailor controls to **actual objectives, systems, and risks**. Commonly referenced documents include standards families and governance frameworks like ISO/IEC 27001/27002, NIST SP 800-53, CIS Controls, or COBIT, depending on purpose. Do not treat “mapping” a control ID to any reference as **certification** or proof that the control is operating.

### 2.1. Traceability Chain

```mermaid
flowchart TD
    O["Business objectives<br/>and security objectives"] --> R["Risk scenario /<br/>impact and likelihood"]
    R --> F["Control framework<br/>and policy/baseline"]
    F --> C["Control ID, objective,<br/>scope, and owner"]
    C --> P["Control procedure:<br/>triggers, steps, decisions"]
    P --> X["Execution / automation /<br/>handoffs and exceptions"]
    X --> E["Evidence of each<br/>execution run"]
    E --> T["Assurance test /<br/>audit and evaluation"]
    T --> D{"Meets requirements<br/>within scope?"}
    D -- "Not yet" --> M["Finding, risk treatment,<br/>remediation, and retest"]
    M --> C
    D -- "Yes" --> A["Evidence-backed conclusion<br/>and continuous monitoring"]
    A --> R
```

**Traceability example:**

| Layer | Example for Administrative Privileges |
|---|---|
| **Risk scenario** | Account retaining unneeded privileges is abused to read/alter production data |
| **Control objective** | Privileged access is granted and retained only with valid justification |
| **Control ID** | `CTRL-IAM-PRIV-REVIEW` |
| **Control procedure ID** | `PROC-IAM-PRIV-REVIEW` |
| **Control owner** | Identity & Access Management Lead |
| **Input** | Privilege list from IAM/cloud/DB, owner list, and approvals |
| **Activity** | Check completeness, verify privileges, address excess rights, and re-verify post-fix |
| **Evidence** | Population snapshot, reviewer decisions, tickets, and IAM verification results |
| **Assurance test** | Verify reviews occurred on schedule and excess rights were resolved to final state |
| **Finding** | Shared service account lacks an owner and has not been reviewed |

### 2.2. Choosing the Right Procedural Granularity

One control may be carried out by multiple procedures, or one procedure may operate multiple controls, yet avoid two extremes:

- **Too vague:** “Perform periodic security reviews” omits targets, steps, and criteria.
- **Too tied to a single button click:** “Click Export, then Save” breaks when the UI changes and omits the control objective.

Separate the **stable procedure on accountability/conditions** from **tool-dependent work instructions**, and version/link them properly.

### 2.3. Relationship With Control Types

| Control Type | What the Procedure Must Clarify | Example |
|---|---|---|
| **Preventive** | Preconditions before allowing, denial behavior, and bypasses | Approve privileges before grant; deployment gates |
| **Detective** | Event sources, logic, latency, alert routing, triage, and telemetry loss | Detect unauthorized IAM changes |
| **Corrective** | Activation criteria, scope confirmation, fix, and outcome verification | Revoke excess access after access review |
| **Recovery** | Trigger point, safe conditions, restoration, data and privilege verification | Restore transaction data and reconcile |
| **Compensating** | When primary control is unavailable, what risk reduction it provides and for how long | Isolate legacy system and increase monitoring |

Categories can overlap. An IAM workflow simultaneously **prevents unapproved grants**, **detects excess access**, and **corrects via revocation**. Define separate criteria per objective instead of marking a generic “IAM control present.”

## 3. Essential Components of a Control Procedure

A good procedure supports both **performers** and **independent assessors**. The following fields form a reference template.

| Field | Question to Answer |
|---|---|
| **Procedure ID, version, effective date** | Which procedure, which version, active since when? |
| **Control/Risk/Requirement IDs** | Which objectives and risk scenarios does this procedure serve? |
| **Scope** | Which systems, environments, data, tenants, role groups, vendors are in scope? |
| **Control owner / procedure owner** | Who is accountable for design and operation of the procedure? |
| **Performers and reviewers** | Who executes, who verifies, who decides exceptions? |
| **Trigger and frequency** | Triggered by schedule, event, release, incident, or config change? |
| **Prerequisites** | Which tool permissions, asset inventories, policies, or data sources are required? |
| **Inputs and quality checks** | Is source data timely, complete, and protected from unauthorized edits? |
| **Steps and decision points** | Sequence of actions, allow/deny criteria, branching on deviations |
| **Handoffs and escalation** | When work crosses teams, who receives it and within what bounds? |
| **Outputs** | Verification results, revoked rights, tickets, alerts, recovery records... |
| **Evidence requirements** | Which IDs, timestamps, versions, outcomes, performers, and sources must be saved? |
| **Error/exception handling** | What if sources are missing, tools fail, reviewers are away, or control cannot run? |
| **Quality check and retest** | Who verifies remediation results? When is it considered complete? |
| **Review triggers** | Which policy, architecture, risk, vendor, or incident changes require updating the procedure? |

### 3.1. The 5W1H Plus Evidence Principle

- **Why:** Which scenarios and security objectives justify the procedure's existence?
- **What:** What is controlled, and how is the complete target population determined?
- **Who:** Who executes, who inspects, who is risk owner, who makes decisions?
- **When:** Scheduled or event-driven? From what anchor is a period measured?
- **Where:** Which environments, cloud regions, tenants, DBs, external systems, and evidence stores?
- **How:** Sequence, branching conditions, error controls, and passing criteria?
- **Evidence:** Which data and traces prove it ran, ran correctly, and achieved the outcome?

If any of these cannot be answered for a **critical control**, the organization risks having paper guidance instead of an assessable operation.

### 3.2. Distinguishing Outputs From Effectiveness

Example:

- **Activity output:** An Excel file listing permissions and reviewer signatures.
- **Desired effectiveness:** Out-of-scope, unowned, or excessive privileges **are identified and properly resolved**.

A signed Excel file does not prove the input list was **complete** or excess rights **were actually revoked**. The procedure must include **completeness and accuracy** checks on inputs as well as final outcome verification.

## 4. Step-by-Step Procedure Design

### Step 1 — Define an Observable Outcome

Draft a statement like:

> When **[trigger]** occurs, for **[population/scope]**, **[role]** must execute **[control]** per **[criteria]**, produce **[output]**, and retain **[evidence]** before **[policy deadline]**.

Do not invent deadlines simply because a template has a deadline column. Timeframes must reflect risk level, real obligations, and operational capacity; if no approved threshold exists yet, note the **decision still required**.

### Step 2 — Define the Complete Population

*Population* is the **set of all cases to which the control should have applied within a period or event class**, for example:

- All active privileged identities at period cutoff.
- All production deployments in the month.
- All security alerts meeting triage criteria.
- All tickets requesting special privileges.
- All backups under policy scheduled for restore testing.

Define the **denominator and inclusion/exclusion criteria**. If an IAM export returns only user accounts and omits service accounts, the procedure may always show “100% complete” on **the wrong set**.

### Step 3 — Identify Inputs and Authoritative Sources

For each input, document the **authoritative source**, custodian, capture timestamp, schema version, completeness, and reconciliation method:

| Input | Example Source | Quality Check |
|---|---|---|
| Privileged account list | IdP, cloud IAM, DB admin roles | Matches inventory; includes human, service, emergency, vendor accounts |
| Approved privileges | Tickets with owner/approver, role catalog | Currently valid, matches purpose and scope |
| Risk/asset classification | System/data inventory, risk register | Right version, has owner and review date |
| Production changes | Deployment/change records | Covers hotfixes, rollbacks, manual changes, and automation |
| Alerts/incidents | Detection engine, ticketing, incident log | No missing channels, dropped sources, or duplicate events |

Do not rely exclusively on **lists prepared by the party being inspected** when independent confirmation can be pulled from system sources.

### Step 4 — Separate Roles and Verification Steps

Assign:

1. Who extracts sources.
2. Who reconciles and makes recommendations.
3. Who approves retaining/revoking privileges or exceptions.
4. Who executes changes in production.
5. Who independently verifies state at the appropriate level.
6. Who is accountable for overdue tickets.

In small teams, not every step has an independent person, yet where segregation of duties is lacking you must assess **compensating controls**, such as system owner reviews, immutable logs, or periodic independent checks.

### Step 5 — Write Clear Decision Points

Examples:

- **If** account has an owner, permissions within baseline, and valid approval → record “retain” with rationale.
- **If** permission is no longer suitable → open revocation action, confirm impact, and track to completion.
- **If** owner cannot be identified → classify temporarily as requiring investigation/escalation; never auto-mark “valid.”
- **If** an emergency account must exist → verify break-glass rules, scope, monitoring, and approver.
- **If** export data is incomplete → do not sign off completion; flag coverage degraded and require supplementation.

Branching points make procedures easier to inspect than “reviewer uses judgment.”

### Step 6 — Define Closure and Retest

“Ticket submitted” differs from “permission revoked.” An effective procedure must state the **completion state** for each deviation type, how to verify against authoritative sources, and handling when immediate fixes are not possible.

### Step 7 — Attach Review Triggers

Controls need review after **architecture shifts, new IAM systems, role model changes, automation, vendors, incidents, audit findings, or scope changes**. An old procedure may still be followed mechanically while **failing to cover new targets**.

## 5. End-to-End Example: Production Privileged Access Review Procedure

This section presents a **hypothetical internal procedure template** for an application processing customer data and payment orders. Timeframes/roles must be defined by the organization; this is **not** an active policy of any real system.

### 5.1. Context and Objectives

**Risk:** An admin or service account retaining unneeded production privileges could be abused to read or modify sensitive data.

**Control objective:** Detect, remove, or govern with approval privileges that are no longer appropriate.

**Control ID:** `CTRL-IAM-PRIV-REVIEW`.

**Procedure ID:** `PROC-IAM-PRIV-REVIEW`.

**Scope:** Privileges across IdP, cloud accounts, production databases, secrets/KMS, deployment systems, and emergency accounts; covering employee, automated, and vendor accounts.

**Trigger:** On policy-defined schedule, after major organizational change, upon privilege-related incidents, or when major discrepancies are discovered.

**Success:** Every account in the population is reviewed; invalid rights are revoked/restricted and verified, or residual risk has a valid time-bound decision. The evidence package must be inspectable.

### 5.2. Detailed Execution Procedure

| Step | Primary Performer | Action and Decision Points | Output / Evidence |
|---|---|---|---|
| **1. Period kickoff** | Control coordinator | Define period, scope, and snapshot time; link policy/role catalog version | Review run ID, scope, owner, date |
| **2. Extract population** | IAM/platform owner | Pull privileged identities/permissions from in-scope sources | Export with source, timestamp, scope |
| **3. Check completeness** | Control coordinator + system owner | Reconcile account inventory, cloud regions, DB roles, vendor/service accounts, and change records | Coverage reconciliation, gap list |
| **4. Assign reviewers** | System owner | Route permission groups to owners who understand purpose, avoiding improper self-approval | Assignment log, policy-aligned deadline |
| **5. Evaluate each entitlement** | Reviewer / application owner | Verify business need, least privilege, rationale, owner, and valid approval | Decision: retain/revoke/change/investigate |
| **6. Triage exceptions** | Risk owner and authorized body | Privileges unrevokable immediately: assess likelihood/impact, bounds, compensating controls | Risk/exception record with expiry |
| **7. Execute changes** | IAM/platform operator | Revoke or adjust rights per change approval; track errors | Change/ticket, execution log |
| **8. Re-verify** | Alternate reviewer or system owner | Re-read IAM state, run authorized access checks, and reconcile updated permissions | Retest, authoritative state |
| **9. Close period** | Control owner | Inspect full population, open items, and evidence; escalate overdue items | Signed review, outstanding findings |
| **10. Continuous tracking** | Assurance/control owner | Compare next period, check drift, test procedure, and update risk register | Metrics, reassessment triggers |

### 5.3. Branching Flowchart

```mermaid
flowchart TD
    A["Start period and capture<br/>privileged account population"] --> B{"Sources complete<br/>and reliable?"}
    B -- "No" --> C["Log coverage gap,<br/>supplement sources, and escalate"]
    C --> B
    B -- "Yes" --> D["Owner/reviewer evaluates<br/>each privilege"]
    D --> E{"Privilege suitable and<br/>approved?"}
    E -- "Yes" --> F["Retain privilege with<br/>rationale, evidence"]
    E -- "No / unclear" --> G["Triage, verify<br/>scope and risk"]
    G --> H{"Can revoke<br/>or reduce?"}
    H -- "Yes" --> I["Execute change<br/>and re-verify"]
    H -- "Not yet" --> J["Risk owner handles,<br/>authorized exception"]
    I --> K["Check all decisions,<br/>findings, evidence"]
    J --> K
    F --> K
    K --> L{"Sufficient coverage and<br/>actions governed?"}
    L -- "Not yet" --> G
    L -- "Yes" --> M["Close period, store evidence,<br/>and schedule retest"]
```

### 5.4. Handling Special Situations

**Unowned service account:** Never assume a “system account” is valid. Trace dependent workflows, service owner, actual permissions, and whether it can be scoped/rotated/revoked without disruption. If not immediately revocable, assign a risk owner and compensating controls.

**Break-glass account:** Standing emergency privileges may be necessary. The procedure must specify usage conditions, custodians, authentication controls, logging, and post-use reviews per policy. Having a break-glass account is not itself a violation, yet **lacking governance** is a gap.

**Vendor accounts:** Separate vendor vs. organizational responsibilities; define permissions, expiration dates, contracts, and revocation upon personnel changes or project end. A vendor audit report does not prove accounts provisioned by our own application were reviewed.

**Incomplete IAM extraction:** Do not mark the review complete and patch later without logging a gap. Create a completeness finding, identify affected areas, set a fix deadline, and assess risk.

**Unanswered reviews:** Enforce reminders/escalations and policy deadlines; **silence must never default to approval**.

### 5.5. Evidence Package for a Review Period

A period requires:

- **Review run ID**, start/cutoff/end dates, scope, and procedure version.
- Source **population exports** from IAM/DB/cloud and completeness reconciliation results.
- Reviewer assignments, per-entitlement decisions, rationales, and timestamps.
- Sets of **exceptions/findings/change tickets**, assignees, due dates, and statuses.
- **Post-revocation** evidence re-pulled from authoritative sources.
- List of **open items**, reasons, risks, and escalation mechanisms.
- Control owner confirmation; link to independent verification results if completed.

Do not copy passwords, live tokens, or unnecessary sensitive data into records. Evidence must have read/write access controls and retention per policy.

## 6. Reusable Structured Procedure Template

The following YAML is an **educational business template**, not a configuration deployable directly onto IAM, GRC, or workflow engines.

```yaml
procedure:
  id: PROC-IAM-PRIV-REVIEW
  version: "1.0"
  title: Review privileged production access
  status: illustrative
  controlIds:
    - CTRL-IAM-PRIV-REVIEW
  riskScenarioIds:
    - RSK-PRIVILEGE-MISUSE
  objective: Identify and address unnecessary privileged access

  scope:
    environments:
      - production
    identityTypes:
      - human
      - service
      - emergency
      - vendor
    sources:
      - identity-provider
      - cloud-iam
      - database-admin-roles
      - deployment-system

  trigger:
    type: scheduled-and-event-driven
    scheduleReference: IAM-ACCESS-REVIEW-POLICY
    extraEvents:
      - major-organization-change
      - privileged-account-incident
      - high-risk-access-finding

  roles:
    controlOwner: IAM Control Owner
    systemOwner: Payments System Owner
    reviewer: Authorized System Access Reviewer
    changeOperator: IAM Operations
    riskOwner: Payments Risk Owner
    independentVerifier: Security Assurance Reviewer

  prerequisites:
    - Current identity and asset inventory
    - Approved roles and access request records
    - Read access to authoritative entitlement sources

  steps:
    - id: S1
      action: Capture review population and source metadata
      requiredEvidence: population-export-and-scope
    - id: S2
      action: Reconcile against all in-scope identity sources
      onIncomplete: Record coverage failure and escalate
      requiredEvidence: completeness-reconciliation
    - id: S3
      action: Reviewer classifies each entitlement
      possibleDecisions:
        - retain-with-reason
        - revoke
        - change
        - investigate
      requiredEvidence: documented-review-decisions
    - id: S4
      action: Execute authorized changes
      requiredEvidence: approved-change-records
    - id: S5
      action: Independently verify changed entitlements
      requiredEvidence: post-change-iam-state
    - id: S6
      action: Review exceptions, unresolved gaps and completeness
      requiredEvidence: exception-and-open-findings-register

  completionCriteria:
    - Entire in-scope population has a documented disposition
    - Unauthorized access is removed or risk-managed by authority
    - Corrective changes have verified results
    - Open gaps are visible to their owners

  assurance:
    testMethods:
      - population-completeness-check
      - sample-decision-verification
      - revocation-retest
      - reviewer-independence-check
    evidencePackageId: EV-IAM-PRIV-REVIEW-RUN
  reviewTriggers:
    - Changes to identity sources or role model
    - Changes to approval or access workflow
    - Significant audit finding or incident
```

**Distinction:** `requiredEvidence` codes state only **what evidence is needed**. An actual execution record must attach **values, links to results, timestamps, versions, covered lists, and decisions**, rather than copying this YAML template.

### 6.1. Fields to Link Execution Runs

An execution record may contain:

| Field | Meaning |
|---|---|
| `procedureId` / `procedureVersion` | Which procedure version is in effect |
| `executionId` | Distinct run ID for cross-referencing |
| `triggerType` | Scheduled, change, incident, or event |
| `scopeSnapshotId` | Scope/set of inspected objects |
| `startedAt` / `completedAt` | Tracks execution duration |
| `performer` / `reviewer` | Accountability and cross-checking |
| `stepResults` | Results per step and decision branches |
| `populationCount` / `coveredCount` | Completeness requiring explanation |
| `exceptions` / `findings` | Non-conforming cases governed |
| `evidenceReferences` | Links to stored evidence; never copy secrets |
| `finalDisposition` | PASS, FAIL, DEGRADED, IN_PROGRESS, or exception |

**Procedure completeness** must rest on actual execution substance and outcomes, not merely a populated `completedAt`.

## 7. Writing Procedures for Detective Controls

For detective controls, the procedure must define the **handling path after a detection rule raises an alert**, not stop at SIEM configuration.

### 7.1. Example: Detecting Expanded Decryption Privileges

**Risk scenario:** An application account receives added `decrypt` permissions across multi-tenant keys; if abused, data may be disclosed.

**Detective control:** Detect IAM/KMS policy changes that expand decrypt scope or grant permissions to out-of-baseline principals.

**The procedure must specify:**

1. **Sources:** IAM/KMS audit events, cloud config change logs, and approved permission baselines.
2. **Triggers:** Decrypt permission changes, new grants, policy edits, or in-scope config changes.
3. **Rule:** Reconcile actor, target, key ID, before/after permissions, and change approval; do not merely count events.
4. **Routing:** Route alerts to the right on-call; if the channel fails to acknowledge, escalate.
5. **Triage:** Confirm whether the change is valid, data scope, performer, and key-usage traces.
6. **Response:** If unauthorized or key exposure is suspected, trigger the appropriate runbook, isolate or revoke per authority.
7. **Evidence:** Event ID, rule version, before/after config, tickets, timestamps, handlers, and remediation results.
8. **Health:** Check against dropped data, unauthorized rule disabling, and unexpected event schema shifts.

### 7.2. Alert → Action Flow

```mermaid
flowchart TD
    A["IAM/KMS policy event"] --> B["Detection rule<br/>compares against baseline"]
    B --> C{"Is change approved<br/>and appropriate?"}
    C -- "Yes" --> D["Log trail /<br/>review per rule"]
    C -- "No or unclear" --> E["Alert to SOC /<br/>on-call"]
    E --> F["Verify change,<br/>actor, and impact scope"]
    F --> G{"Risk/incident<br/>requires response?"}
    G -- "Yes" --> H["Respond per authority:<br/>restrict/revoke, investigate"]
    G -- "Unclear" --> I["Open finding /<br/>supplement evidence"]
    H --> J["Retest configuration and<br/>retain evidence"]
    I --> J
```

**Caution:** An alert is an **indicator**, not automatic proof of a violation; verify the exact actor and change. Conversely, a change having a ticket is not automatically safe if the ticket has the wrong scope or grants excessive rights. When detection happens after a permission change, the control does not prevent that change itself unless a **pre-effect block or approval gate** exists.

### 7.3. Testing the Procedure, Not Just the Rule

Verify at minimum:

- Create an **authorized change in a test environment** to confirm the rule ingests and routes properly.
- Create a **legitimate change** case to check false positives.
- Simulate **dropped collector, missing fields, or disabled rule** to test monitoring health alerts.
- Check whether on-call staff **receive, acknowledge, triage**, and know the runbook.
- Compare **event → alert → ack → action times** against approved thresholds.
- Link **actual outcomes** of revoking/fixing IAM state post-response.

A screenshot showing “rule enabled” is insufficient to conclude the detection/response procedure operates effectively.

## 8. Procedures for Preventive, Change, and Recovery Controls

Do not force the same workflow pattern onto every control type. Below are important variants.

### 8.1. Production Change Approval Procedure

**Control objective:** Only artifacts/configurations with proper provenance, testing, and approval are deployed.

A procedure can include:

1. Receive a change request stating **system, risk, scope, rollback plan, and requester**.
2. Verify **approver differs from deployer** to the extent required by policy.
3. Verify **build digest, code source, policy checks, security test results**, and exception scope.
4. Release gate permits deploying **only the artifact matching the approved version**.
5. Reconcile **production deployment records** post-release, including hotfixes and rollbacks.
6. Run **post-deployment checks** for critical security controls.
7. Record results, incidents/findings on anomalies, and govern rollbacks under authority.

A pipeline allowing a merge proves only that **code passed one step**, not that the right artifact is running or feature flags match test environments.

### 8.2. Backup and Restore Testing Procedure

**Control objective:** Critical data and system state can be restored within organization-approved RPO/RTO.

The procedure should specify:

- **Trigger/schedule:** Policy-defined restore test cadence and major storage/key/DB changes.
- **Population:** In-scope data types/backups, keys, and recovery regions; not just one sample file.
- **Steps:** Select backup copy, prepare safe environment, restore per runbook, unlock/decrypt under proper permissions.
- **Verification:** Actual measured RPO/RTO, business consistency, queue/outbox alignment, payment states, and audit records.
- **Outcome:** PASS/FAIL per approved criteria; never accept “restore command exited 0” as sufficient.
- **Failure:** Halt/fix per risk level; log finding, remediate and retest, notify accountable owners.
- **Evidence:** Backup ID, key version, timestamps, sanitized reconciliation data, performer, and outcomes.

If the DB restores yet **permissions or the key version to decrypt data are missing**, the objective still fails. Likewise, an openable file does not ensure ledgers are consistent.

### 8.3. Finding Handling Procedure

A finding from pentests, audits, monitoring, or control effectiveness tests requires:

1. **Verify scope and impact** of the finding.
2. Attach **risk ID, control ID, owner, priority, and due date** per organizational methodology.
3. Decide treatment: fix, remove risk path, reduce impact, or escalate/accept within delegated authority.
4. Assign action owner, required outcomes, and **test criteria**.
5. Track implementation, configuration, and actual changes.
6. **Retest** the exact discovered path and similar paths per risk.
7. Update **residual risk, evidence package, status, and review triggers**.

Never mark a finding closed just because a pull request merged. “Risk accepted” is also a **risk governance state**, and does not turn a finding into “control passed.”

## 9. Designing Automation in Procedures

Automation improves consistency, reduces manual errors, and leaves better trails, yet does not automatically ensure a control meets its objective.

### 9.1. Distinguishing Three Layers

| Layer | Example | Assurance Question |
|---|---|---|
| **Procedure orchestration** | Workflow routes requests to reviewers, awaits decisions, opens tickets | Are owners, deadlines, and escalation paths right? |
| **Control implementation** | IAM API revokes rights; policy-as-code blocks misconfigurations | Does it actually alter production state and block invalid actions? |
| **Verification/monitoring** | Re-fetches IAM state; checks user no longer has access | Does it prove final outcome or merely API call success? |

A script calling an IAM API returning `200 OK` does not prove all sessions, tokens, and permission caches were revoked as required. Check **revocation semantics** and still-valid paths.

### 9.2. Principles for Automated Workflow Design

- **Idempotency:** Repeating an action causes no unintended side effects; repeated IAM changes must carry identifiers.
- **Controlled retries:** Distinguish transient from fatal errors; avoid infinite loops.
- **Least privilege:** Automation holds only needed rights, separating approval authority from execution authority where required.
- **Auditability:** Store input/output metadata, rule version, actor/workflow identity, decisions, and outcomes.
- **Error path:** When an API or collector fails, trigger alerts, rollback, or human handoff.
- **Data protection:** Never write secrets or unnecessary personal data into logs, CI jobs, or tickets.
- **Versioning:** Workflows, rules, and checks carry versions linked to execution timestamps.
- **Fallback:** Approved, time-bound manual fallback with retained evidence when automation breaks.
- **Segregation of duties:** Do not let an automation both request and unconditionally self-approve exceptions.

### 9.3. Pseudocode: Access Review With Failure Branches

```text
run = begin_review(scope, procedure_version)

population = collect_privileged_accounts(scope)
if not reconcile_completeness(population, authoritative_sources):
    record_finding(run, "INCOMPLETE_POPULATION")
    escalate_to_control_owner(run)
    mark_run("DEGRADED")
    stop_automatic_completion()

for entitlement in population:
    decision = request_review_from_authorized_owner(entitlement)

    if decision == "RETAIN":
        require_justification_and_valid_approval(entitlement)
    else if decision in ["REVOKE", "REDUCE"]:
        change = execute_authorized_change(entitlement, decision)
        verify_current_state_after_change(change)
    else:
        open_investigation_or_risk_exception(entitlement)

if unresolved_items_exist(run):
    escalate_per_policy(run)

publish_review_summary_with_evidence(run)
# Never auto-declare PASS when coverage or actions remain incomplete.
```

This pseudocode illustrates **governance logic**, not production IAM integration code. Real implementations must handle authorization, data protection, concurrency, out-of-band state shifts, error handling, and evidence integrity verification.

## 10. How to Test a Control Procedure

In security assurance, distinguish **whether the control works** from **whether the procedure specifies enough for that to happen**.

### 10.1. Three Assessment Perspectives

| Perspective | Key Question | Evidence |
|---|---|---|
| **Design effectiveness** | Can the procedure achieve the objective if operated as designed? Are sequence, sources, owners, branches, and exceptions sound? | Versioned docs, process walkthrough, risk/control mapping, reviewer analysis |
| **Implementation** | Have the procedure and tooling/handling paths been issued and deployed for the real scope? | Tool permissions, workflow configs, task assignments, training, release records |
| **Operating effectiveness** | During the period, did runs happen on time, over a complete population, and yield right results? | Review runs, authoritative extracts, decisions, tickets, post-change states, retests |

**Example:** A well-written procedure nobody executes may **pass design review**, yet cannot claim operating effectiveness. A workflow running regularly yet missing service accounts in its population may be deployed yet **fail required scope**.

### 10.2. Testing Flow for Assurance Reviewers

1. **Obtain active control and procedure versions**, identify period, systems, environments, and major changes.
2. **Walkthrough** with the control owner to understand data sources, responsibilities, control points, and failure paths; observe a run if feasible.
3. Determine the **population of all runs that should have occurred**, not just saved runs. Reconcile schedules/event triggers against execution logs.
4. Check **completeness and accuracy** of population/extracts; if unreliable, downstream sampling is constrained.
5. Select **justified samples** based on frequency, nature, risk, volatility, and assessment objective.
6. For each sample, check **right performer, right timing, right data, right decision criteria, exception handling, and output verification**.
7. Upon any failure, determine **root cause, affected scope, and systemic spread**, and consider expanding the sample or testing the full population.
8. Record **PASS/FAIL/insufficient evidence** per scope, noting limitations and findings; retest once fixed.

**Note:** No single sample size like “10% or 25 samples” fits every control. Sampling plans must suit the **assessment method, risk level, frequency, data, and conclusion purpose**; if mandatory sector audit rules apply, follow those rules.

### 10.3. Testing Methods

| Method | When Appropriate | Limitations |
|---|---|---|
| **Inquiry / interview** | Understand execution, pain points, and responsibilities | Verbal accounts alone do not prove each run happened |
| **Inspection** | Inspect evidence packages, decisions, logs, and tickets | May overlook data missing from the start |
| **Observation** | Watch operators execute the procedure | One observation does not automatically represent the whole period |
| **Reperformance** | Tester re-executes reconciliations or calculations | Requires trusted data and avoiding production disruption |
| **Automated test** | Verify logic, current state, authorized simulated events | Does not automatically cover every judgment call or exception |
| **End-to-end simulation** | Test trigger → workflow → response → evidence | Needs safe environment and clarity on test limits |

Do not put raw passwords, tokens, or customer data into test suites to prove a procedure; use **sanitized samples, authorized test subjects, or surrogate identifiers** and retain proper trails.

### 10.4. Gherkin Scenarios for Testing a Procedure

```gherkin
Feature: Privileged access review procedure

  Scenario: An obsolete privileged permission is removed and verified
    Given the review population includes service account S1
    And S1 has a production permission no longer required
    When the authorized reviewer marks that permission as revoke
    And the change operator removes the permission
    Then the current authoritative IAM state must show it absent
    And the review evidence links decision, change and verification

  Scenario: A service account missing from the export is discovered
    Given account S2 has privileged access in production
    But the initial review export does not include S2
    When the completeness reconciliation runs
    Then the review must not be marked fully completed
    And the control owner must receive a coverage finding

  Scenario: An exception requires approval and expiry
    Given a privileged account cannot be reduced immediately
    When a reviewer requests an exception
    Then the request records risk, owner, conditions and expiry
    And an authorized decision is required before acceptance
    And the exception remains subject to review
```

These scenarios express behavioral criteria; they **do not require risky operations on production IAM**. They can run with simulated sources and independent verification in authorized environments, clearly noting which evidence is simulated vs. live.

## 11. Evidence: Verifiable Substance and Provenance

Good evidence does more than confirm “a file exists”; it lets another party **trace back the control procedure's outcome**.

### 11.1. Quality Criteria

| Attribute | Verification Question |
|---|---|
| **Relevance** | Which clause or step does the evidence prove, under which risk/control ID? |
| **Completeness** | Does it cover the population, API paths, accounts, regions, tenants, and assessment period? |
| **Accuracy** | Is the authoritative source accurate and consistent with actual state? |
| **Timeliness** | Does evidence match the right period and follow major changes? |
| **Traceability** | Are execution ID, timestamp, performer, version, and document links present? |
| **Integrity** | Are mechanisms in place to prevent/log unauthorized modification or deletion of evidence? |
| **Independence** | Was there a suitable verifier, rather than the performer self-marking pass? |
| **Reproducibility** | Are inputs/methods/expected/actual sufficient to re-check? |
| **Limitation** | What remains untested or relies solely on assumptions? |

### 11.2. Misleading “Evidence”

- An email “Review finished” **does not prove a complete population**.
- A dashboard screenshot “100% compliant” **does not explain denominator or exceptions**.
- A ticket marked “fixed” **does not prove production permissions changed**.
- A config file “log enabled” **does not prove events reach on-call**.
- A vendor report **does not automatically cover** customer-responsible configurations.
- Staging test results **do not prove** production runs identical permissions/configs without reconciliation.
- A signed review **does not guarantee decisions** were made by authorized personnel with complete data.

### 11.3. Retention, Privacy, and Access Rights

Control procedure records may contain account lists, privileged rights, investigation findings, transaction data, or vendor details. Apply **classification, access restriction, retention, and retrievability** per policy. When sharing with auditors, redact unnecessary data while keeping **IDs, decisions, timestamps, and sources** reconcilable.

One group should not hold both the ability to **make high-risk changes** and the ability to easily **alter/delete verification trails**, unless evaluated and evidenced compensating controls exist.

## 12. Roles, RACI, and Handoffs

### 12.1. Distinguishing Responsibilities

| Role | Primary Responsibility |
|---|---|
| **Policy/standard owner** | Defines mandatory levels and approval principles |
| **Control owner** | Accountable for control design, operation, and effectiveness evidence |
| **Procedure owner** | Keeps procedure documentation current, coordinates training and reviews |
| **System owner** | Defines system, population, dependencies, and ensures team staffing to execute |
| **Data/business owner** | Assesses data value, consequences, and business permission needs |
| **Risk owner** | Accountable for related risk, treatment options, and decisions/escalations |
| **Performer/operator** | Executes assigned steps, logs results and errors |
| **Reviewer/approver** | Inspects or approves decisions within delegated authority |
| **Security assurance / QA** | Evaluates design, verifies evidence, and assesses operating effectiveness |
| **Internal audit** | Conducts independent checks per assigned mandate |
| **Action owner** | Remediates findings per deadline and retest criteria |

One person may wear multiple hats, yet **conflicts of interest**, authority, and verification controls must be defined. *Control owner* and *risk owner* are not automatically the same person.

### 12.2. Illustrative RACI for Access Reviews

RACI: **R** – Responsible; **A** – Accountable; **C** – Consulted; **I** – Informed.

| Activity | System owner | IAM/control owner | Business reviewer | Risk owner | Assurance |
|---|---|---|---|---|---|
| Define scope/population | **A** | R | C | C | I |
| Capture IAM snapshot & reconcile sources | C | **A/R** | I | I | C |
| Confirm business need per privilege | C | C | **A/R** | I | I |
| Revoke decided privileges | I | **A/R** | C | I | I |
| Accept residual risk within delegated limits | C | C | C | **A/R** | C |
| Independently assess procedure results | I | C | I | C | **A/R** |

This matrix is **illustrative** and does not dictate real org structures. Accepting risks beyond a risk owner's delegated authority must go to an **authorized governing body**; being a system owner or reviewer grants no right to waive mandatory requirements.

### 12.3. Cross-Team Handoffs

A cross-team procedure must specify:

- **Handoff criteria:** when is the sender's part considered complete?
- **Accompanying details:** IDs, priority, minimal data, scope, and evidence.
- **Recipient:** role or team with clear on-call/backup; not just a generic shared inbox.
- **Acknowledgement:** ack state and escalation if unacknowledged within the set timeframe.
- **Result return:** which party confirms final system state and returns evidence?
- **Failure path:** if a vendor, IAM API, or pipeline is unavailable, who coordinates?

Never leave **accountability gaps** where the control owner assumes the app team tested something while the app team assumes the platform covered it.

## 13. Shared Services, Vendors, and Inherited Controls

In cloud environments, a procedure may be executed by a **service provider**, yet the consuming system must verify **that inheritance applies properly**.

| Dependent Control | What Provider / Platform Team May Supply | What Must the Consuming System Still Do? |
|---|---|---|
| **Managed DB backup** | Schedules, configurations, and backup reports | Prove restoration of app data, keys, and business consistency |
| **Corporate IAM** | MFA policies, privilege-change events, org-wide access reviews | Ensure all service accounts and app-specific rights enter the population |
| **Centralized logging** | Pipeline, storage, and platform health alerts | Emit sufficient business events, verify schema, coverage, and routing |
| **Cloud encryption/KMS** | Physical protection and in-scope key management service | Assess app account decrypt permissions and key-version lifecycles |
| **CI/CD platform** | Pipeline checks, artifact registry, and audit events | Verify production artifacts match approved/scanned builds with no bypass |

A provider certificate or report holds value only within its **stated scope and period**. It does not prove **client configuration or application controls** meet requirements. The control procedure must specify who retrieves vendor reports, who evaluates scope, and who tracks gaps and compensating measures.

## 14. Managing Exceptions and Procedure Execution Failures

### 14.1. Three Distinct Situations

| Situation | Example | Governance Approach |
|---|---|---|
| **Control failure** | Identified excess privilege remains active | Finding, remediate and retest, assess risk |
| **Procedure execution failure** | Access review cycle skipped or missing IAM source | Coverage/operation finding, verify scope and compensate |
| **Approved exception** | Account temporarily needs broader access within approved timeframe | Risk assessment, authority, conditions, expiry, and periodic checks |

An exception **does not make a control technically pass**. When reporting, distinguish `PASS`, `FAIL`, `NOT_ASSESSED`, `EXCEPTION_ACTIVE`, `IN_PROGRESS`, and `NOT_APPLICABLE` where justified.

### 14.2. What a Quality Exception Needs

1. Requirement/control/procedure ID, affected assets, and scope.
2. Rationale for non-compliance and **evidence** of real conditions.
3. Risk scenario, likelihood/impact per org methodology, and uncertainty level.
4. Alternative/compensating controls, owner, and how effectiveness is checked.
5. **Authorized approver**, decision date, and expiration date.
6. Remediation plan, target state, action owner, and retest criteria.
7. Review triggers: incidents, system changes, scope expansion, lost compensating control, or expiry.

Internal exceptions cannot be invoked to bypass mandatory legal/contractual obligations unless the organization has waiver authority.

### 14.3. When a Procedure Fails to Execute Due to Tool Error

**Example:** The privileged-account export API fails during the review period.

Proper actions should include:

- Mark the run **degraded/not completed**; never generate a false PASS.
- Identify lost sources and assets/accounts potentially outside the population.
- Supplement data from approved sources or activate a fallback procedure.
- Notify control owner, system owner, and risk owner per risk thresholds.
- Retain the **initial error, workaround, timestamps, and re-verification results**.

If staff lack permissions to run the fallback procedure, **request proper authorization or hand off to someone authorized** rather than bypassing segregation of duties with a shared admin account.

## 15. Measuring Procedure Effectiveness and Feeding Continuous Assurance

### 15.1. Meaningful Metrics

| Metric | Proper Interpretation | Mis-measurement Risk |
|---|---|---|
| **Execution coverage** | Share of required runs yielding outcomes per criteria | Denominator missing event triggers or out-of-scope populations |
| **Timeliness** | Runs completed within policy deadlines | Marking complete when merely opening a ticket |
| **Population completeness** | Share of in-scope objects included in the activity | Exports omitting service accounts/regions |
| **Exception backlog** | Active, expiring, and overdue exceptions | Merging exceptions into PASS |
| **Remediation verification** | Share of findings retested and status-confirmed | Closing tickets without verification |
| **Evidence freshness** | Evidence still reflecting current build/period | Old screenshots reused for new configs |
| **Automation failure rate** | Workflows failing/incomplete across runs | Silent job failures creating artificially clean rates |
| **Repeat findings** | Gaps recurring despite fixes | Counting findings without root-cause analysis |

### 15.2. Coverage Calculation Example

In a hypothetical period, **120 privileged identities** are in scope, and 110 identities have valid recorded reviewer evaluations:

```text
Object coverage = 110 / 120 = 91.7% (rounded)
```

This number **does not prove 110 decisions were right** or that excess privileges were revoked. To judge procedure effectiveness, examine decision quality, execution results, recipient verification, and reliability of the source generating the 120 denominator.

If the initial list had only 100 accounts and omitted 20 service accounts, the dashboard might show **100/100 = 100%** while actual scope coverage is **100/120 ≈ 83.3%**. Thus, **population reconciliation** is foundational for every percentage.

### 15.3. Improvement Cycle

```mermaid
flowchart TD
    A["Risk and control objective"] --> B["Procedure version, owner,<br/>population, and triggers"]
    B --> C["Execution / automation<br/>and evidence"]
    C --> D["Operating effectiveness<br/>test / audit"]
    D --> E{"Sufficient evidence<br/>meeting objective?"}
    E -- "No" --> F["Finding, residual risk evaluation,<br/>and remediation plan"]
    F --> G["Fix control/procedure,<br/>training, tooling, and retest"]
    G --> B
    E -- "Yes" --> H["Monitor drift, incidents,<br/>exceptions, and changes"]
    H --> A
```

The cycle must be triggered by **releases, permission shifts, vendor integrations, business changes, test findings, incidents, and audits**, not solely by document-review calendars. A procedure complete at authoring time can become invalid the moment a new queue or IAM source is added.

## 16. Synthesis Case: Access Review “Passes” Yet Excess Privileges Remain

A payment platform reports: “Completed 100% of quarterly privileged access reviews.” Each quarter, IAM sends a spreadsheet to department heads for sign-off. The SOP has three steps: *export list → get signature → archive file*.

Upon inspection, security assurance finds:

1. The extract contains only **employee accounts**, excluding **service accounts, vendor accounts, and local DB administrators**.
2. An old service account holds multi-tenant decrypt permissions with no owner.
3. Reviewers sign off without recording **per-entitlement decisions** or retention rationales.
4. Two excess rights had revocation tickets, yet **tickets closed without post-change IAM state**.
5. Review cycles did not record the role catalog version, preventing verification of applied criteria.
6. The dashboard calculates “100% pass” from **signed file count**, rather than population or control outcomes.

### 16.1. Root-Cause Analysis

| Finding | Gap Type | Impact on Conclusion |
|---|---|---|
| Missing service/vendor/DB accounts | **Population completeness** | Unknown whether critical privileges were reviewed |
| No per-entitlement decisions | **Procedure design/implementation** | Signature does not prove genuine evaluation |
| Tickets lack post-fix IAM state | **Operating effectiveness** | No proof excess privileges disappeared |
| Role catalog lacks version | **Evidence reproducibility** | Cannot verify grounds for retain/revoke |
| Rate based on signed files | **Metric definition** | “100%” masks scope and control failures |

### 16.2. Fixing the Procedure in Order

**Immediate containment:** Determine scope of active excess access and risk, avoiding the assumption only one service account is wrong. If abuse is suspected, trigger incident assessment and preserve evidence per policy.

**Fix data sources:** Connect privileged identity inventory across IdP, cloud, DB, service accounts, and vendors. Define **population completeness checks** using authoritative sources.

**Fix review steps:** Every entitlement requires owner/reviewer, rationale, decision, and status. Bind reviewers to a versioned role catalog and policy.

**Fix remediation flow:** Revocation tickets must include post-change IAM state verification, not just a request sent to another team.

**Fix dashboards:** Report true coverage, pending revocations, active/overdue exceptions, evidence status, and age of unresolved items.

**Independent retest:** Security assurance samples the population and high-risk reviews, verifies **completeness, decisions, and revocation effectiveness**, and documents remaining unverified limits.

### 16.3. Properly Scoped Assurance Conclusion

A pre-remediation conclusion could be:

> **Substantiated claim:** Employee accounts in the extracted lists for the inspected periods have signed confirmation records.
>
> **Limitations:** Cannot conclude the privileged access review control is effective across production because the population omits service/vendor/DB accounts, decisions lack granularity, and revocation verification is missing.
>
> **Actions:** Log findings for population, procedure, and evidence; risk owner addresses residual risk; control owner fixes process/sources; assurance retests on the new cycle and scope.

Do not write “requirements met because sheets were fully signed,” nor infer all privileges were abused. Conclusions must separate **proven facts**, **gaps**, and **risks needing evaluation**.

## 17. Common Pitfalls

| Pitfall | Why It Is Wrong | Corrective Direction |
|---|---|---|
| Writing “control exists” and stopping | Does not prove operation or outcome | Write procedure with owner, trigger, steps, and evidence |
| Equating procedure with test checklist | Testers know how to test, yet operations ownership is unclear | Separate the two documents/links and responsibilities |
| Failing to define population | May finish 100% on missing data | Define scope, authoritative sources, and completeness tests |
| Writing vague steps | Others cannot repeat or audit it | State conditions, expected outcomes, and error paths |
| Designing happy-path-only procedures | Control stalls when tools fail or reviewers are out | Build exception, escalation, fallback, and timeout branches |
| Marking only “ticket done” | No proof control state actually changed | Post-change verification, retest, and records |
| Ignoring SoD/authority | Performers self-approve and delete evidence | RACI, valid approvals, and compensating checks |
| Saving only dashboard screenshots | Unclear data completeness, period, or version | Evidence package with population, inputs/outputs, metadata |
| Using vendor reports as the whole answer | Customer-responsible configs remain | Check inherited controls and consumer-side gaps |
| Setting one identical deadline for all risks | Mismatches impact or obligations | Set timeframes per policy/risk |
| Marking exceptions as PASS | Hides unmet controls | Separate technical status and risk decision |
| Using execution count as sole metric | “Done” does not mean “done right” | Assess decision quality and outcomes |
| Failing to update procedures after changes | New flows/accounts fall outside scope | Integrate review triggers with releases/changes/incidents |
| Silent automation failures | Dashboard looks healthy while jobs do not run | Heartbeats, failure alerts, and blocks on auto-PASS |

## 18. Practical Exercises

### Exercise 1 — Writing a Procedure From a Control Objective

An ordering system has an **Order API, admin console, background worker, and object storage**. Control objective: “Only users with valid business authorization may download reports containing sensitive data.”

**Task:** Write a procedure with **Control ID, Procedure ID, scope, population, triggers, sources, owners, permission-check steps, decision points, missing-data handling, evidence, and retest method**. Explicitly address both direct API calls and long-lived stored export files.

**Hint:** Distinguish authorization checks at **report generation** vs. **file download**; a download link may persist after a user loses access.

### Exercise 2 — Separating Control Procedure and Test Procedure

Operations has an SOP “Weekly backup check” with steps: inspect green backup dashboard, save screenshot. Assessors want to prove transaction data can be restored within RPO/RTO targets.

**Task:** Identify flaws in the SOP, propose a **backup/restore execution procedure verifying data**, then write a **test procedure** an assurance reviewer can use to verify period execution.

**Hint:** Real restores, decryption keys, DB/queue state reconciliation, and measured RPO/RTO are needed to support recoverability conclusions.

### Exercise 3 — Evaluating Population and Dashboard

An organization has **80 privileged employees, 25 service accounts, and 5 vendor accounts** in review scope. The IAM report exports only the 80 employees and reviewers confirmed 80/80.

**Task:** Calculate the dashboard rate and actual known coverage without service/vendor accounts; explain why neither figure proves the 80 employees' privileges are valid. Propose at least three completeness and accuracy checks.

**Hint:**

```text
Dashboard rate = 80 / 80 = 100%
Actual known coverage = 80 / (80 + 25 + 5) ≈ 72.7%
```

This reflects coverage over known objects only; if uninventoried sources exist, the true denominator differs.

### Exercise 4 — Reviewing Exceptions and Residual Risk

During a review, a legacy system's service account holds broader DB write rights than policy allows and cannot be reduced immediately due to outage risk. The system owner requests keeping it indefinitely and closing the finding.

**Task:** Define steps for **risk assessment, compensating controls, approval authority, time limits, owners, tests, and reassessment conditions**. Specify the right reporting status: PASS, FAIL, IN_PROGRESS, or EXCEPTION_ACTIVE.

**Hint:** Exceptions can be governed, yet never convert an unmet technical requirement into PASS.

### Exercise 5 — Testing a Detective-Control Procedure

SOC has a rule detecting anomalous admin grants. It is enabled in production, yet lacks evidence of alert routing to on-call and has never been tested for collector log loss.

**Task:** Write four test cases: alert-worthy event, benign event, telemetry loss, and escalation. For each case, state **inputs, expected/actual, evidence, accountable roles, and finding on failure**.

**Hint:** Rule enabled is only implementation evidence; operating effectiveness also depends on ingestion, routing, triage, and response.

### Exercise 6 — Writing a Bounded Assurance Conclusion

A team has full SOPs, signed checklists, and a 100% “reviewed” dashboard, yet lacks source data proving scope and lacks verification results following revocation tickets.

**Task:** Draft a concise **Claim–Argument–Evidence–Limitations** statement; separate what can be concluded from what must remain open findings. Explain what is needed before re-evaluating residual risk.

## 19. Checklist Before Publishing a Control Procedure

- **Objective:** Does the procedure tie to risk scenarios, control objectives, policies/standards, and control IDs?
- **Scope:** Are systems, environments, tenants, vendors, users, service accounts, and processing paths clear?
- **Population:** Is the full set of runs/objects to control defined with source reconciliation?
- **Trigger:** Scheduled/event/release/incident; are policy deadlines specified?
- **Owner:** Are control owner, performer, reviewer, system owner, risk owner, and approver distinct?
- **Steps:** Are sequence, preconditions, inputs, decision points, and expected outputs clear for all key branches?
- **Error path:** How are tool failures, missing logs, incomplete data, failed handoffs, and absent reviewers handled?
- **SoD:** Are segregation of duties and conflict-of-interest checks proportionate to risk?
- **Outcome:** Is post-change system state verified, rather than just closing tickets or signing checklists?
- **Evidence:** Are execution ID, population, timestamp, version, performer, outcome, and links to trusted sources captured?
- **Assurance test:** Are methods to test design/implementation/operating effectiveness and conclusion bounds clear?
- **Exception:** Do exceptions include authorized risk decisions, scope, conditions, expiry, and retests?
- **Shared responsibility:** For platform/vendor-supplied controls, what must the consumer still verify?
- **Continuous assurance:** Are coverage, timeliness, open gaps, evidence freshness, and post-change update triggers measured?

**Key takeaway:** A **control framework** describes the control groups an organization should consider; a **control procedure** defines **how that control is actually carried out in the system, by whom, when, and proven by what**. In **security assurance**, a procedure's value lies not in SOP page counts or signed checklists, but in **scope completeness, decision quality, control outcomes, traceable evidence, and closing the finding–remediation–retest loop**.

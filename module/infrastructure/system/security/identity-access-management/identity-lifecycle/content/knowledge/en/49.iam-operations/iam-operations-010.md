# IAM Post-Incident Review: From Access Recovery to Preventing Recurrence

## 1. Objectives of a Post-Incident Review

A **Post-Incident Review (PIR)**, also called a *postmortem*, is a structured activity to reconstruct what happened, establish actual impact, analyze conditions that produced the incident, and agree on measures to **reduce recurrence likelihood or mitigate impact if it repeats**. In **Identity and Access Management (IAM)** operations, an incident is not limited to "users cannot log in": it can also mean **unauthorized parties still hold access**, mis-granted permissions, delayed revocations, out-of-process privileged account use, or identity data corruption.

This lesson belongs to the **IAM operations** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, spanning **Joiner–Mover–Leaver (JML)** identity lifecycle management. Reviews must examine HR/identity sources, **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **SCIM**, **RBAC/ABAC** authorization, service accounts (*non-human identities — NHI*), audit logs, and especially **residual access** surviving role or status changes.

A strong PIR must answer:

1. **What happened?** Which IAM capability violated expectations or policy?
2. **Who, which systems, and which permissions were affected?** How were confidentiality, integrity, availability, and business operations impacted?
3. **How long did it last?** What were the exact timestamps for start, detection, scoping, containment, recovery, and verification?
4. **Which conditions combined to cause the incident?** Do not stop at "human error."
5. **What worked well, and what failed?** Detection, alerting, escalation, rollbacks, failovers, and actual evidence.
6. **What gets fixed, by whom, and by when?** Actions with verifiable acceptance criteria, deadlines, and tracking.
7. **How do we prove the risk is gone?** Target-system permission checks—not merely closing tickets or holding meetings.

**A PIR does not replace active incident response.** Priorities remain protecting systems, blocking invalid access, restoring service, and preserving evidence; only afterward do we finalize analysis and long-term improvements. Findings revealing ongoing risks must trigger immediate remediation rather than waiting for the PIR meeting.

## 2. Distinguishing Incident Response, PIR, and Related Activities

| Activity | Objective | Key Output |
|---|---|---|
| **Incident response (IR)** | Detect, triage, scope, mitigate, and recover during an active incident | Safe access state restored; incident controlled |
| **PIR/postmortem** | Understand event chain, systemic causes, and improvement opportunities | Evidenced timeline, findings, action items, lessons learned |
| **Root Cause Analysis (RCA)** | Investigate causal mechanisms and contributing factors | Causal model, verified hypotheses |
| **Problem management** | Resolve recurring underlying defects across multiple incidents | Long-term owned and verified changes |
| **Access review** | Confirm whether current permissions remain valid | Keep/modify/revoke decisions |
| **Security audit/compliance review** | Verify control and policy compliance evidence | Findings, exceptions, remediation mandates |
| **Change review** | Evaluate deployment changes and error-prevention gates | Improved approval, release, and rollback workflows |

For example, a SCIM pipeline stops revoking permissions in a target app. **IR** isolates and blocks accounts retaining access; **PIR** reconstructs why the connector failed, why it went undetected, and why target-state checks were absent; **problem management** drives adding retries, reconciliation, and alerts across all similar connectors.

One incident yields multiple outputs: short-term (*corrective*) actions, *preventive* controls, architectural changes, and tests. Never treat writing docs or holding a meeting as proof the underlying issue is fixed.

## 3. When Should a PIR Be Opened?

Not every minor provisioning delay warrants a large meeting. Organizations should define **impact- and risk-based triggers**, such as:

- Departed staff or expired third parties retained access past revocation deadlines.
- Admin rights, sensitive data, or *Segregation of Duties (SoD)* violations mis-granted.
- Widespread SSO/IdP authentication loss disrupting critical applications.
- SCIM/provisioning/deprovisioning errors impacting large Joiner, Mover, or Leaver cohorts.
- Local or unowned service accounts found retaining high-privilege reachability.
- Exposed/misused credentials/tokens, or revoked tokens still accepted by apps.
- RBAC/ABAC policy edits causing revoked permissions to reappear after rollbacks or DR restores.
- Break-glass actions exceeding scope, lacking expiry, or missing complete audit trails.
- Incidents recurring repeatedly despite prior "resolved" marks.

Teams may mandate **full PIRs**, **lightweight reviews**, or **trend tracking** by severity. Suspected intrusions or data breaches must follow security investigation protocols and applicable notification duties; operational PIRs must never destroy evidence, break chains of custody, or expose sensitive details.

### Factors for Assessing Severity

Never classify solely by account count. Evaluate:

| Factor | High-Risk Example |
|---|---|
| **Subject status** | Leaver, expired contractor, unowned NHI |
| **Permission type** | IAM admin, cloud root-equivalent, ability to grant others access |
| **Data/resources** | Production, personal records, financial data, credential vaults |
| **Access paths** | Non-SSO local accounts, long-lived tokens, missing MFA, Internet exposure |
| **Breadth** | Critical application or hundreds of accounts affected |
| **Duration** | Excess rights active for hours or days |
| **Detectability and containment** | Missing logs, no owners, inability to verify revocation |
| **Business impact** | Staff unable to work, workloads halted, payment pipelines stalled |

**Do not equate risk with proof of exploitation.** An active Leaver account is a state requiring remediation; whether it was actually used to exfiltrate data is a separate conclusion requiring matching evidence.

## 4. Principles for Running Effective PIRs

### 4.1. Blameless Toward Individuals Yet Clear on Accountability

A **blameless** PIR examines systems, designs, workflows, decision conditions, and observability. For instance, rather than writing "engineer forgot to check SCIM," ask:

- Why did detecting a stalled connector require manual inspection?
- Was there an alert when overdue revocation obligations climbed?
- Did operators have access to necessary dashboards and playbooks?
- Did the system verify target-app readbacks before closing tickets?
- Could change pipelines automatically catch misconfigurations?

Blameless does not mean unaccountable: every improvement action still carries an **owner, deadline, acceptance criteria, and evidence**. Intentional policy violations are handled via appropriate HR/security channels rather than speculative blame inside PIRs.

### 4.2. Separate Verified Facts, Inferences, and Unknowns

| Statement Type | Example | Presentation |
|---|---|---|
| **Verified fact** | "App logs show `active=true` at 11:05" | Cite log source, timestamp, system, and evidence ID |
| **Grounded inference** | "Connector likely skipped disable event due to retry failure" | Cite supporting indicators and how to verify |
| **Unknown** | "Unclear whether old tokens worked between 09:00–11:17" | State gaps explicitly, assign investigation owner |
| **Verified conclusion** | "Reproduction test confirms new config excludes `leaver` group" | Reference config version/test and conclusion boundaries |

Never interpret **missing login logs** as **proof of zero access**. Logs may be incomplete, unenabled, delayed, or blind to tokens, APIs, and local logins.

### 4.3. Prevent the PIR From Creating Additional Risk

PIR docs should limit unnecessary identifiers, redact secrets/tokens, restrict evidence access, and honor retention rules. Reproduction tests must use test accounts/data or approved environments; never bulk-disable production accounts just to "prove" a hypothesis without controls.

## 5. Preparing Data and Evidence Before the Review

For IAM Lifecycle incidents, assemble the **event path** from subject source through effective access at targets.

| Source | Evidence to Collect | Question Answered |
|---|---|---|
| **HRIS / HR source** | Joiner–Mover–Leaver events, `effective_at`, `source_event_id` | When did status/access become invalid? |
| **IdP / directory** | Identity state, group/role memberships, disable timestamp, policy version | What did the IdP know and apply? |
| **SSO / OIDC / SAML** | Authentication attempts, tokens/claims, session policies, federation edits | Were auth flows still accepted? |
| **SCIM / API** | Requests/responses, correlation IDs, retries, queues, mappings, connector errors | Did obligations reach target apps? |
| **Target application** | Account state, effective entitlements, local logins, audit actions | Did actual access actually expire? |
| **RBAC / ABAC** | Role assignments, policy versions, subject attributes, SoD checks | Did other grant paths or allow rules persist? |
| **Access review / governance** | Revoke/Modify decisions, exceptions, reviewers, deadlines | Was revocation previously requested? |
| **NHI / service registry** | Owners, workload states, keys/certs, usage, rotations | Who owns it, and are credentials usable? |
| **Monitoring / incident tooling** | Alerts, pages, tickets, chat logs, containment decisions | When did teams detect and react? |
| **Changes / deployments** | Deploy/change IDs, config diffs, approvals, rollbacks | Were related changes deployed pre-incident? |

Retain **`event_id`**, **`incident_id`**, **`correlation_id`**, **`identity_id`**, **`target_account_id`**, **`event_at`**, **`ingested_at`**, **`source_system`**, and **`evidence_ref`**. Express timestamps in UTC or explicit offsets; `Asia/Ho_Chi_Minh` may be used when displaying Vietnam local time. Note clock skew across sources and never arbitrarily order events across unsynchronized clocks.

### Evidence Preservation and Reconciliation

1. Protect original logs, snapshots, and relevant configs under retention policies.
2. Record origin, collection time, collector, and restrict access.
3. Checksums/hashes detect tampered copies; checksums alone do not prove events are truthful or sources uncompromised.
4. Link events across HRIS–IdP–SCIM–apps via stable IDs rather than email alone.
5. Keep **successes, failures, retries, timeouts**, and post-remediation target states.
6. Flag missing log windows, ingestion lags, and unverifiable systems.
7. For suspected attacks, follow security/forensic evidence chain-of-custody rules.

**Ordering by `ingested_at` does not necessarily equal event occurrence order.** App logs can ship late, SCIM retries log twice for one action, and HRIS events can carry future effective dates. PIRs must distinguish **event time**, **processing time**, **effective time**, and **verification time**.

## 6. Timeline Reconstruction: Leaver Incident Illustration

Suppose a departing employee has an effective time of **09:00**. Policy mandates disabling required access paths by or before **09:15**. The IdP disables early, yet a CRM app keeps an active local account because the SCIM connector fails. The team detects it late and revokes manually.

| Time (UTC+7) | Event in Example | Expected Evidence |
|---|---|---|
| **08:50** | HRIS sends Leaver event with `effective_at=09:00` | HRIS event and correlation ID |
| **09:00** | Employment ends; access-block obligation takes effect | HRIS state, policy SLA |
| **09:02** | IdP confirms identity `disabled` | IdP audit event |
| **09:03** | SCIM sends disable to CRM; connector errors and retries | SCIM job/error log |
| **09:15** | CRM revocation deadline passes without block evidence | SLA obligation state |
| **11:05** | Reconciliation detects CRM account still `active` | CRM account readback |
| **11:08** | Incident coordinated, scope verified, owner assigned | Incident record |
| **11:17** | CRM confirms account/related access paths blocked | Target state/audit |
| **11:26** | IAM re-reconciles, confirming zero in-scope rights remain | Verification result |
| **11:40** | Initial containment done; at-risk peer accounts listed | Incident checkpoint |

**Illustrative calculations:**

- From **effective time 09:00 to app block 11:17** is **137 minutes**, assuming CRM logs reliably pinpoint the exact block time.
- From **deadline 09:15 to block 11:17** is **122 minutes** past the blocking SLA.
- From **09:00 to verified time 11:26** is **146 minutes**; this measures elapsed time until complete IAM reconciliation evidence.
- From **detection 11:05 to block 11:17** is **12 minutes**.
- From **detection 11:05 to verification 11:26** is **21 minutes**.

Crucially, **define the ending milestone before evaluating SLAs**. If policy measures actual blocking with trustworthy logs at 11:17, use 11:17 for access-block metrics; if SLA requires verification, 11:26 counts. Never pick a rosier timestamp after seeing the numbers.

**Scope of conclusions:** "CRM account was `active` at 11:05" does not prove data was accessed, nor confirm whether access tokens worked across all 137 minutes. PIRs must inspect auth methods, sessions, local credentials, and app logs; where data is missing, state the **potential exposure window** rather than asserting confirmed exploitation.

### Timelines Require at Least Four Layers

- **Business/source timeline:** status changes, deadlines, obligation scopes.
- **Technical timeline:** IdP, SCIM, apps, tokens, networks, configs, deployments.
- **Detection/response timeline:** monitoring, alerts, pages, decisions, containment, recovery.
- **Verification timeline:** who confirmed access ended, what was checked, when, remaining gaps.

A timeline containing only "resolved at 11:40" cannot measure exposure duration or prove deprovisioning SLAs.

## 7. Review and Decision Flowchart

```mermaid
flowchart TD
    A[IAM incident initially controlled] --> B[Assign PIR owner and scope]
    B --> C[Collect HRIS, IdP, SSO, SCIM, and target logs]
    C --> D[Normalize timeline and classify evidence]
    D --> E{Invalid permissions or active risk remain?}
    E -->|Yes| F[Route to IR: containment and verification]
    F --> C
    E -->|No / controlled| G[Analyze causes and contributing conditions]
    G --> H[Propose corrective and preventive actions]
    H --> I[Owner, deadline, priority, acceptance criteria]
    I --> J[Deploy controlled changes]
    J --> K[Failure tests, JML replay, target reconciliation]
    K --> L{Effectiveness proven?}
    L -->|Not yet| I
    L -->|Passed| M[Close action, update runbook, share lessons]
```

The diagram loops back to **incident response** because PIRs must never conceal unmitigated live risks. Conversely, long-term improvement tasks should not automatically reopen a contained incident; track **incident status** and **action-item status** separately with proper risk acceptance and escalation rules.

## 8. Causal Analysis: From Symptoms to Systemic Mechanisms

In the CRM example above, "SCIM failed" describes only the **proximate technical symptom**, failing to explain why it created a prolonged residual-access window.

Analyze across layers:

| Layer | Illustrative Hypothesis | Evidence to Verify |
|---|---|---|
| **Triggering event** | Connector config changed before 09:00 | Change/deploy timeline, approved diff |
| **Direct failure mechanism** | Connector errored handling disable command | Requests/responses, retries, error codes, repro tests |
| **Contributing conditions** | Workflow lacked dead-letter queue or fast escalation | Queue configs, schedulers, incident routing |
| **Detection gap** | Dashboard checked only IdP disabled, not CRM reconciliation | Monitoring rules and sample logs |
| **Control gap** | Tickets closed on SCIM dispatch rather than target readback | Acceptance criteria, workflow history |
| **Impact breadth** | Other apps sharing the connector may fail similarly | Connector inventory, per-target reconciliation |
| **Permission integrity** | CRM kept local accounts/non-SSO login paths | App auth config, account states, session/token behavior |

Then ask **"Why?"** iteratively, e.g.:

1. **Why wasn't the CRM account disabled?** Because the SCIM command failed to complete.
2. **Why didn't it complete?** Because the connector hit an error branch and retries failed.
3. **Why wasn't the failure caught before SLA?** Because alerts watched outgoing job dispatch rather than account-state readbacks.
4. **Why was there no readback?** Because prior workflow definitions treated "enqueued" as "processed."
5. **Why did that definition exist?** Because initial design focused on provisioning success and omitted **effective post-Leaver reachability** from acceptance criteria.

This is an **illustrative hypothesis chain**, not an actual investigation finding. PIRs must bind every link to evidence, state confidence levels, and revise hypotheses if new data emerges.

### Multi-Causal Models

Few incidents stem from a single root cause. A **connector bug**, **missing post-revoke checks**, **monitoring lag**, **unclear owners**, and **local login paths** can combine to amplify severity.

Separate:

- **Trigger:** the event/condition sparking the failure.
- **Root/contributing causes:** mechanisms enabling failure or spread.
- **Detection gaps:** why it was not spotted sooner.
- **Containment/recovery gaps:** why blocking and restoration took long.
- **Process/control gaps:** why designs or workflows allowed unsafe states to persist.
- **Unknowns:** data gaps requiring follow-up investigation.

This prevents patching one line of code while leaving post-deploy blind spots untouched.

## 9. Phase-Specific Assessment Across JML

### Joiner — New Hires Unprovisioned or Over-Privileged

**Possible symptoms:** duplicate accounts, missing MFA, default admin roles, wrong roles due to unsynced HRIS data, or SCIM failing to create apps and blocking work.

**PIR questions:**

- Was source identity verified with an immutable key?
- During retries, did workflows create duplicate accounts/grants?
- Did RBAC/ABAC use accurate roles, departments, projects, and effective dates?
- Did the user get **exact target-system rights** rather than merely SSO login?
- Were approvals skipped to speed up provisioning times?

**Controls:** request/identity idempotency, approved-entitlement verification, app-side allow/deny tests, alerts for overdue unverified requests.

### Mover — Residual Old Role Rights or Overlapping New Rights

**Symptoms:** new roles granted while old roles linger, ABAC policies reading stale attributes, SoD conflicts emerging after group swaps.

**PIR questions:**

- How were Mover effective time and old-privilege revocation deadlines set?
- Were transition overlaps **approved and time-bound**?
- Did old access persist via direct grants, nested groups, or cached policies?
- Was effective access reconciled at targets post-role change?
- Were Mover cases scrutinized as strictly as Leavers?

**Controls:** bidirectional Mover grant-new/revoke-old workflows, SoD gates, account–entitlement reconciliation, alerts on overdue old permissions.

### Leaver — Incomplete Deprovisioning

**Symptoms:** IdP disabled yet local app active; refresh tokens revoked yet old access tokens still accepted; expired contractors retain access.

**PIR questions:**

- When did HRIS/partner sources record `effective_at` and emit the event?
- When did IdP, SSO, SCIM, and apps receive the signal?
- Which apps/tokens lack instant revocation?
- Were verification tasks generated for every mandatory target?
- Can systems process urgent off-hours departures rather than business-hours batches only?

**Controls:** reliable Leaver events, full target inventory, high-risk deadlines, readbacks, immediate containment options, and proper token/session controls.

### NHI — Service Accounts, Bots, and Workload Identities

**Symptoms:** API keys of retired services still work, service owners depart without successors, secret rotations break workloads, overly broad cloud roles, or secrets resurrected from old backups.

**PIR questions:**

- Who are current **technical/business owners**?
- Is there an inventory of API keys, certs, secrets, service principals, and dependencies?
- Are least privilege, expiries, and workload-retirement revocation defined?
- Which systems issue, block, or rotate tokens?
- Is non-interactive usage monitored rather than checking human `last_login` only?

**Controls:** defined NHI lifecycle, owner attestation, credential expiry/rotation, tightened cloud rights, rollback tests ensuring revoked secrets stay dead.

## 10. Measuring Impact and Response Effectiveness

A PIR should record at least these milestones:

| Milestone | Meaning |
|---|---|
| `risk_effective_at` | Time permissions first became invalid |
| `incident_started_at` | Time IAM capability first breached operational criteria |
| `detected_at` | Time systems/operations noticed |
| `declared_at` | Time incident was classified and coordinated |
| `contained_at` | Time interim blocks sufficiently curbed immediate risk |
| `access_terminated_at` | Time invalid permissions genuinely ceased at target, if evidenced |
| `verified_at` | Time checks confirmed access ended per criteria |
| `service_recovered_at` | Time service capability restored per policy |
| `incident_resolved_at` | Time response closed per internal rules |
| `pir_completed_at` | Time review was approved; not when risk ended |

**Never assume milestones coincide.** Login outages may restore SSO before log and target-access reconciliation ends; active-access incidents may lock accounts quickly while taking longer to verify tokens or secondary grant paths.

Illustrative formulas:

\[
T_{\mathrm{detect}}=t_{\mathrm{detected}}-t_{\mathrm{incident\_started}}
\]

\[
T_{\mathrm{contain}}=t_{\mathrm{contained}}-t_{\mathrm{detected}}
\]

\[
T_{\mathrm{verify}}=t_{\mathrm{verified}}-t_{\mathrm{risk\_effective}}
\]

\[
T_{\mathrm{late}}=\max(0,\ t_{\mathrm{access\_terminated}}-t_{\mathrm{due}})
\]

If access truly ended before verification logs printed, store **`access_terminated_at`** and **`verified_at`** separately. Never backdate revocation purely to when a SCIM command was sent. If exact block time is unknown, report **"time to verification"** and data limitations rather than claiming certain exposure durations.

### Useful Post-PIR KPIs

- **MTTD/Detection latency:** elapsed time from incident start to detection, clearly defined.
- **MTTC/Containment time:** detection to risk containment, stating containment scope.
- **Recovery time/RTO result:** time until IAM service meets expected availability.
- **On-time deprovisioning rate:** due revocation obligations, keeping overdue open cases in the denominator.
- **Residual access after Leaver:** accounts/permissions still reachable past deadline.
- **Excessive permission count:** confirmed excess rights, especially Movers and admins.
- **Unowned NHI/Orphan account count:** identities/accounts lacking valid owners.
- **Open remediation backlog:** unfinished, overdue, and reopened action items.
- **Repeat incident rate:** rate/clusters of incidents repeating the same mechanism, connector, or control gap.
- **Action effectiveness:** actions backed by anti-recurrence evidence, not merely merged code.

For period comparisons, keep **denominators, scopes, risk tiers, source quality, and definitions** consistent. A "better" KPI caused by a connector going silent requires investigation, not celebration.

## 11. Illustrative SQL: Reconstructing Timelines and Reconciling Revocations

Assume the following tables exist with proper access controls:

- `iam_incident_event`: investigative events holding `incident_id`, `event_id`, `event_at`, `ingested_at`, `source_system`, `event_kind`, `correlation_id`, `evidence_ref`.
- `iam_revocation_obligation_snapshot`: obligation snapshots with one row per `(snapshot_at, obligation_id)`, holding `incident_id`, `due_at`, `access_terminated_at`, `verified_at`, `in_scope`, `target_system`.
- All timestamps use timezone-aware types; live events must be checked for ordering and clock accuracy.

### 11.1. Deduplicated Timeline Reconstruction

```sql
WITH deduplicated AS (
    SELECT DISTINCT ON (incident_id, event_id)
        incident_id,
        event_id,
        event_at,
        ingested_at,
        source_system,
        event_kind,
        correlation_id,
        evidence_ref
    FROM iam_incident_event
    WHERE incident_id = 'IAM-INC-2026-071'
    ORDER BY incident_id, event_id, ingested_at DESC
)
SELECT
    event_id,
    event_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS event_at_vn,
    ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS ingested_at_vn,
    source_system,
    event_kind,
    correlation_id,
    evidence_ref
FROM deduplicated
ORDER BY event_at, event_id;
```

**Explanation:** `DISTINCT ON` removes duplicate ingests **sharing an event ID** where that matches system idempotency semantics; it never merges two distinct business operations carrying different IDs. `ingested_at` highlights delayed logs; ordering by `event_at` still requires watching clock skew and separate `effective_at` fields.

### 11.2. Finding Open or Late-Completed Revocation Obligations

Cutoff snapshot at 14:00 on 2026-11-23 (UTC+7), inspecting only **due** obligations tied to the incident:

```sql
WITH obligations AS (
    SELECT
        obligation_id,
        target_system,
        due_at,
        access_terminated_at,
        verified_at,
        snapshot_at
    FROM iam_revocation_obligation_snapshot
    WHERE incident_id = 'IAM-INC-2026-071'
      AND snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
      AND in_scope = TRUE
      AND due_at <= snapshot_at
)
SELECT
    obligation_id,
    target_system,
    due_at,
    verified_at,
    CASE
        WHEN verified_at IS NULL OR verified_at > snapshot_at
            THEN 'OVERDUE_OPEN'
        WHEN verified_at <= due_at
            THEN 'ON_TIME_VERIFIED'
        ELSE 'LATE_VERIFIED'
    END AS sla_outcome,
    CASE
        WHEN verified_at IS NULL OR verified_at > snapshot_at
            THEN ROUND(
                (EXTRACT(EPOCH FROM (snapshot_at - due_at)) / 60.0)::numeric,
                2
            )
        ELSE ROUND(
            GREATEST(
                0.0,
                EXTRACT(EPOCH FROM (verified_at - due_at)) / 60.0
            )::numeric, 2
        )
    END AS minutes_after_deadline,
    access_terminated_at
FROM obligations
ORDER BY due_at, obligation_id;
```

This query uses **completion upon verification** (`verified_at`). If SLA policy measures actual access termination, swap the column and use `access_terminated_at` only with credible evidence. Never substitute ticket `Closed` or `SCIM success` for target-side effective timestamps.

Important caveat: **as-of** snapshots must capture state at the cutoff time rather than retroactively edited post-incident rows. If `due_at` changes, valid exceptions apply, or late events arrive, retain policy and event history for reproducibility. Obligations missing `due_at` belong in data-quality checks rather than silently dropping from reports.

## 12. Writing Practical, Structured PIRs

A PIR document can follow these concise yet verifiable sections.

### 12.1. Header Metadata

| Field | Content to Fill |
|---|---|
| **Incident ID, severity** | Unique ID, severity, and classification rules |
| **Title** | Clear summary of symptoms and targets without blaming individuals |
| **Incident owner / PIR facilitator** | Incident coordinator and accountable review author |
| **Start / detect / contain / verified / resolved** | Timestamps with timezones; mark undetermined milestones as unknown |
| **Affected systems** | IdP, SSO, SCIM, target apps, policies, NHI/guests, etc. |
| **Affected identities/permissions** | Counts, scopes, risk tiers; minimize PII |
| **Business/security impact** | Lost access, excess permissions, exploitability, verified figures |
| **Evidence references** | Access-controlled links or evidence IDs |
| **Current residual risk** | Open permissions/tokens/cases, owners, deadlines |
| **Review status** | Draft, reviewed, accepted, action tracking |

### 12.2. Core Body Sections

1. **Executive summary:** incident, impact, containment, and current status in a few brief paragraphs.
2. **Expected behavior:** what the system **should have done** per JML and policies, including deadlines and verification criteria.
3. **Actual behavior:** what occurred, backed by evidence and observational limits.
4. **Timeline:** milestones by source and UTC/offset; linked to logs/incident records.
5. **Impact and exposure:** account/permission counts, durations, sensitive data, actual reachability; separate hypotheses from confirmations.
6. **Causal analysis:** triggers, failure mechanisms, detection gaps, contributing factors.
7. **What worked/what did not:** containment, monitoring, ownership, comms, drills.
8. **Corrective/preventive actions:** owners, priorities, deadlines, verification tests.
9. **Open questions and risk acceptance:** remaining unknowns, residual risks, authorized risk acceptances.
10. **Follow-up:** post-deployment test results, tracked metrics, effectiveness check-ins.

**Never leave "root cause" blank or write "carelessness."** Without enough evidence yet, write "under investigation," assign an owner, and set a re-check date.

## 13. Turning Findings Into Verifiable Remediation Actions

A strong action item does not merely say "improve monitoring"; it names **which control changes** and **which test proves it works**.

| Finding | Improvement Action | Acceptance Criteria |
|---|---|---|
| SCIM disable failure gave no alert | Alert on failed/overdue jobs lacking target readback | Connector fault test alerts exact owner before policy SLA |
| Leaver tickets closed on enqueue | Require `target_verified_at` evidence prior to closing obligations | Cases with active targets cannot transition to "completed" |
| App has local logins outside IdP | Add local account inventory and state checks | Detects local Leaver accounts and spawns revoke obligations |
| Old Mover role lingered via nested group | Compute effective permissions across all grant paths | Mover test retains zero old rights despite secondary grant paths |
| Unowned service accounts | Build service registry enforcing owner and recertification | Every in-scope NHI has a valid owner or escalation case |
| Old tokens worked post-disablement | Evaluate lifetimes, introspection/denylist, or target blocks | Revoked-token test rejected within policy window |
| Break-glass lacked action logs | Add independent audits and post-use reviews | Every emergency use records event, owner, and review |
| Policy/SCIM rollback re-granted rights | Add regression tests and pre/post-rollback state diffs | Replay/rollback does not resurrect revoked entitlements |
| Dashboards omitted overdue open obligations | Cohort by deadline and backlog age | Overdue open cases surface in reports and alerts |

Each action should carry these fields:

```text
action_id
incident_id
finding_id
action_type            # contain | corrective | preventive | detective
risk_priority          # per policy
owner_team / owner
due_at
implementation_ref     # change / PR / runbook / config
acceptance_criteria
verification_method
verification_evidence
status                 # proposed | approved | in_progress | verifying | done
verified_at
```

**Never use "100% actions closed" as proof of effectiveness** if actions were merely "wrote a runbook." Verify that systems **detect earlier**, **close access faster**, **never spawn excess rights on replay**, or **prevent repeat symptoms in drills**.

### Timeline Bucketing

- **Immediate:** active invalid access, affected privileged accounts, exposed tokens, or ongoing incidents — route to IR/containment.
- **Short-term:** alerts, readbacks, owner assignments, controlled manual reconciliation.
- **Long-term:** event architecture shifts, failover support, identity normalization, connector rewrites, RBAC/ABAC model updates.

These are conceptual buckets. **Real deadlines** must reflect risk and approved policies; never apply generic "7 days" or "30 days" blindly everywhere.

## 14. Verifying Changes and Preventing Recurrence

After deploying corrective actions, test at least these scenarios:

| Test | Expectation |
|---|---|
| **Normal Leaver** | HRIS emits event, IdP and target apps revoke fully with `verified_at` |
| **SCIM timeout/retry** | Idempotent workflow, bounded retries, alerts before obligation expires |
| **Out-of-order events** | Newer Leaver cannot be reactivated by replayed Joiner/Mover events |
| **Silent connector failure** | Heartbeat monitoring spots silence; dashboard avoids false "0 risk" |
| **Stale tokens/sessions** | Access blocked per policy even after prior IdP disablement |
| **Multi-path Mover** | Old role removal drops effective access across all paths, not just one group |
| **NHI owner departs** | Missing-owner alert fires and handover/revocation workflow executes |
| **Rollback/failover** | Never resurrects revoked permissions, secrets, or accounts |
| **Auditing** | Timelines, correlation IDs, and decision evidence remain retrievable |
| **Small-scale recurrence** | Canary tests catch the exact failure pattern that sparked the incident |

Tests require approval and must avoid disrupting production outside controlled bounds. When test environments cannot fully replicate vendor token or SCIM behaviors, document **testing limitations** and set up controlled verification against matching targets.

After each PIR, maintain a **known error** record until permanent fixes are verified. When the same pattern spans other connectors or applications, expand **preventive scope** rather than patching only the initial incident.

## 15. Facilitating Meetings and Governing PIRs

A practical workflow can follow these steps:

1. **Assign facilitator:** moderator accountable for documentation and objectivity; ideally understands IAM without having to self-verify all their own conclusions.
2. **Invite stakeholders:** IAM, Security/IR, SRE/Platform, HRIS/JML sources, app/data owners, and service owners if NHIs were involved.
3. **Prepare evidence pack:** timeline, logs, changes, affected resources, open questions, and active risks.
4. **Align on events:** reconcile timestamps, separate facts from hypotheses.
5. **Analyze mechanisms:** focus on "what in design/workflows allowed failure" rather than blaming people.
6. **Lock actions:** prioritize high-leverage fixes; avoid bloated unowned wishlists.
7. **Review/approve:** authorized leaders confirm impact statements, risk acceptances, and action priorities.
8. **Track and verify:** report progress in operational backlogs, re-verifying post-deployment.
9. **Share lessons appropriately:** distribute to app owners and teams running similar connectors/JML flows while restricting sensitive data.

**Distinguish three states:** incident contained, PIR accepted, and corrective actions verified **are three separate milestones**. Response may wrap up the same day while preventive engineering runs longer; keep residual risk visible throughout that gap.

### PIR Completion Criteria

A PIR is complete in **analysis** when it holds a verifiable timeline, documented impact and data gaps, owned causes/hypotheses, approved actions, and a verification plan. **That does not mean all actions are finished.** Maintain open action lists and owners post-meeting.

If an incident spans many systems and conflicting logs, publish a preliminary PIR noting unknowns, then issue versioned updates post-verification rather than forcing premature conclusions without data.

## 16. Common Pitfalls in IAM Incident Reviews

1. **Writing only "IdP restarted" as recovery:** target apps, SSO federation, or deny policies may still be broken.
2. **Blaming operators:** skipping why misconfigurations bypassed checks, alerts, and rollback gates.
3. **Equating `SCIM success` with revoked permissions:** missing target-state verification.
4. **Omitting JML effective timestamps:** miscalculating Mover/Leaver unauthorized-access windows.
5. **Using ticket close time as access-block time:** masking real exposure durations.
6. **Ignoring local accounts, tokens, refresh/sessions, and secondary grant paths:** IdP disabled does not mean zero access.
7. **Confusing suspected abuse with proven abuse:** reports may exaggerate or understate real impact.
8. **Examining only human identities:** forgetting NHIs, workloads, API keys, service principals, and shared credentials.
9. **Counting retries as distinct obligations:** inflating affected counts and skewing KPIs.
10. **Ignoring peer systems sharing the same connector/config:** fixing symptoms on only one app.
11. **Running a PIR while the incident remains uncontained:** sidelining active risk mitigation.
12. **Failing to preserve evidence and standard timestamps:** breaking timeline reproducibility.
13. **Treating `0 alerts` as zero errors:** monitoring may be silent or blind.
14. **Writing vague actions:** "improve awareness" cannot replace automated controls.
15. **Actions lacking owners, deadlines, or acceptance criteria:** impossible to prove risk reduction.
16. **Closing actions upon PR merge:** fails to prove operational efficacy and anti-recurrence.
17. **Backup restores/rollbacks resurrecting revoked access:** spawning a new incident while fixing an old one.
18. **Putting sensitive data in broadly shared PIRs:** violates least privilege and risks leaking credentials.
19. **Hiding severe cases under aggregate KPIs:** one lingering Leaver admin requires action despite high overall on-time rates.
20. **Never measuring post-PIR efficacy:** repeat incidents occur while still marked "lessons learned."

## 17. Practice Exercises and Self-Check Questions

**Exercise 1 — Distinguishing facts from hypotheses.** A Leaver's CRM account shows `active=true` at 11:05; SSO reports show zero logins after 09:00. Can we conclude there is zero risk?

**Answer:** **No.** The CRM account is confirmed active; unclear whether local logins/tokens/sessions were accepted or used. SSO logs do not cover every auth mechanism. Investigate CRM access paths, gather evidence, and block access per policy.

**Exercise 2 — Calculating elapsed times.** A revocation obligation has `effective_at=09:00`, deadline 09:15, app confirms access terminated at 11:17, and IAM verifies at 11:26. Calculate time from effective time to block, deadline delay to block, and time to verification.

**Answer:** **137 minutes** to block; **122 minutes** past deadline to block; **146 minutes** until IAM verification. Explicitly state whether the SLA measures evidenced block time or verification time.

**Exercise 3 — Framing systemic causes.** A draft PIR reads: "Because the engineer forgot to check the job." Rewrite as a testable hypothesis.

**Suggested answer:** "The workflow closed obligations upon SCIM enqueue without demanding app readbacks; alerts watched connector responses only, missing disable jobs that failed post-acceptance." Verify via workflow configs, error logs, ticket history, and connector failure tests.

**Exercise 4 — Mover and excess rights.** An employee shifts roles; the new role assigns on time yet the old role keeps granting `approve_payment` via nested groups. What must the PIR analyze?

**Answer:** Reconcile HRIS effective time, RBAC/ABAC, group mappings, and target effective access; inspect SoD, revocation timeline, and readback gaps. Actions must test permissions across both direct and nested groups rather than stripping a single membership.

**Exercise 5 — Service account.** An API key for a workload retired last month still works. Its creator departed. What two independent issues must be recorded?

**Answer:** **Residual access/credential** outliving the workload lifecycle and **lack of a valid owner**. Verify dependencies, handle the key at the target system, establish an accountable owner, and enforce NHI lifecycle processes.

**Exercise 6 — Closing actions.** A PIR action states "improve SCIM monitoring" and gets marked Done once a new dashboard launches. What is missing?

**Answer:** Clear targets, owner/deadline, pre-SLA fault detection criteria, actionable alerting with recipients, and failure-injection/app-reconciliation tests. A dashboard existing does not prove alerting works.

**Exercise 7 — Impact breadth.** IdP disabled 10 Leavers while the CRM connector was silent for two days. Should we assume only the 1 reported incident account was affected?

**Answer:** **No.** Expand inventory across all deprovisioning obligations sharing that connector/failure window, classify accounts retaining access, avoid assuming a single victim, and keep targets lacking evidence under investigation.

**Exercise 8 — RTO met yet controls broke.** SSO recovered in 15 minutes, yet restoring an old config brought back revoked admin rights. Can we close the PIR as successful due to fast availability recovery?

**Answer:** **No.** Fix the resurrected unauthorized rights, check revocation history, verify target-side denial, and repair DR/rollback procedures. Restoring **availability** does not replace **access control integrity**.

## 18. Short Checklist for PIR Facilitators

- [ ] Incident contained; any active risks routed to incident response.
- [ ] Blast radius covers humans, guests, NHIs, and relevant targets.
- [ ] Timeline captures HRIS/JML effective times, IdP/SSO/SCIM/app events, detection, and verification times.
- [ ] Every conclusion carries evidence or is tagged hypothesis/unknown.
- [ ] Effective access verified at targets, including tokens, local logins, and grant paths.
- [ ] Assessed confidentiality, integrity, availability, and business impact.
- [ ] Root/contributing conditions focus on system controls without evidence-free blame.
- [ ] Actions hold owners, priorities, deadlines, acceptance criteria, and test plans.
- [ ] Tracking exists for action backlogs and interim accepted risks.
- [ ] Planned post-deployment, failover/replay, and alert verification tests.
- [ ] Evidence stored safely without secret exposure and ready for audits.
- [ ] Lessons shared with peer systems/connectors.

## Remember

**An IAM post-incident review** is neither a blame hunt nor mere timestamp bookkeeping. It is how teams **reconstruct events with evidence, diagnose systemic causes, and verify anti-recurrence controls**. Across the **Joiner–Mover–Leaver** lifecycle, every PIR must inspect not just sign-ins and provisioning, but **permission revocation, non-SSO auth paths, target-app SCIM state, RBAC/ABAC, service accounts, tokens/sessions, and residual access**. A PIR creates value only when it uncovers control gaps, assigns clear actions, verifies fixes, and proves unauthorized users **truly can no longer get in**.

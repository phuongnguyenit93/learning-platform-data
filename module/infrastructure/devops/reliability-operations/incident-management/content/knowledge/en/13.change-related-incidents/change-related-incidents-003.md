# Evaluating Rollback vs. Fixing Forward on the Running Version

A new release of the payment system is deployed to production. Ten minutes later, the incomplete transaction rate surges. The technical lead proposes **rolling back** to the previous version because that path has been executed many times before. The release engineer argues that only one processing branch needs adjusting via a **hotfix**; the old version currently cannot read a newly introduced data type. While the two sides debate, customers continue encountering errors and some transactions remain in an unknown state.

A good decision cannot rest on slogans like “always roll back” or “just fix forward faster.” **Rollback** may be the fastest, lowest-risk mitigation if the old state remains compatible. Yet rollback can also lose data, restart tasks with side effects, or leave the application unable to read a new schema. Conversely, **fixing forward on the running version** can preserve current data state, but writing and deploying an under-tested patch mid-incident can trigger a new chain of failures.

In the **Change Response** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, this lesson builds a method to evaluate both courses of action against real user impact, technical feasibility, reversibility, data protection, available evidence, and time-to-harm-reduction. Decision-making connects to detection, SEV classification, Incident Command, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and drills.

> **Principle:** Choose the path that **reduces impact fastest among sufficiently safe and verifiable options**, not the option that merely sounds most familiar. Never trade data correctness for uptime, and never wait for a complete root cause when a safe mitigation already exists.

## 1. Learning Outcomes

After this lesson, you can:

1. Precisely define rollback, revert, fix-forward, roll-forward, hotfix, configuration mitigation, feature flag, and in-place patch.
2. Explain the difference between **restoring service behavior** and **returning to an older artifact**, especially when data and dependencies have evolved.
3. Ask the right questions about **schemas, written data, API contracts, queues, caches, sessions, providers, IAM, infrastructure, and background jobs** before rolling back.
4. Compare options across **time to effective outcome, action risk, impact scope, reversibility, staffing, confidence, and ongoing cost of waiting**.
5. Design a fix-forward approach on the current version without turning production into an uncontrolled test bench.
6. Divide roles across IC, technical lead, release engineer, data owner, subject matter expert, and communications lead; record decisions and stop conditions.
7. Verify recovery at the **user and data level**, not just pipeline or Pod Ready status.
8. Apply decision trees, runbooks, scenarios, and drills to decide under incomplete information.

## 2. Terminology and Nature of the Strategies

| Concept | Operational Definition | Example | Misconception to Avoid |
|---|---|---|---|
| **Rollback application** | Redeploy a selected prior application artifact/version | Checkout v2.8 back to v2.7 | Does not mean data automatically returns to v2.7 state |
| **Revert code** | Undo changes in source code, typically via a new commit, then build/deploy | Revert commit changing timeout | Not necessarily rolling back the running artifact immediately |
| **Revert configuration** | Reapply a prior config revision per system mechanisms and authority | Timeout 1s back to 5s | Caches and runtime configs may not switch immediately |
| **Fix-forward / roll-forward** | Keep moving forward, fixing the bug with a new change and deploying | Checkout v2.8.1 fixes bug in v2.8 | Not automatically safe just because it is “a one-line change” |
| **Hotfix** | Prioritized urgent patch deployment, still requiring checks and traceability | Patch transaction confirmation condition | Does not mean editing production directly without audit |
| **In-place patch** | Directly modifying running processes, hosts, or data instead of shipping a managed artifact | Manually editing a config file inside a container | Creates drift, gets overwritten by controllers, hard to reproduce |
| **Feature flag mitigation** | Disable/enable a behavior branch to contain errors without necessarily changing artifacts | Disable new confirmation flow | Side effects created before toggling remain |
| **Traffic shift / degrade** | Reroute traffic or temporarily reduce features to protect critical flows | Read-only, rate limit, switch to healthy pool | Shifts traffic mix, capacity, and user obligations |
| **Permanent fix** | Long-term repair of the failure mechanism and contributing conditions with tests and defenses | Transaction state correctness tests, rollout guardrails | Not required before incident mitigation |

“**Fixing forward on the running version**” in this lesson primarily means **releasing a controlled modification on top of the current version** (*fix-forward*), with source control, artifact, testing, authorization, and a clear revert path. It is **not** a recommendation to SSH into production and edit files or data directly. In specialized infrastructures with safe live-patching workflows, apply separate policies and verification.

### 2.1. Rollback Is Not a Time Machine

A release v2 may already have:

- Written records under a new schema.
- Produced messages that consumer v1 cannot parse.
- Sent emails, webhooks, SMS, or external payment commands.
- Written a new cache/session format.
- Enabled control-plane flags and updated policies.
- Executed irreversible migrations or backfills.

Deploying v1 **cannot erase those side effects**. Software rollback only swaps running code; handling data aftermath may require separate steps led by authorized owners.

### 2.2. Fix-Forward Is Not Always Faster

A seemingly small patch may have to go through:

1. Reproducing the bug on the current code branch.
2. Fixing and reviewing.
3. Running critical tests and building an artifact.
4. Checking data, security, and dependency compatibility.
5. Canarying and observing SLIs.
6. Promoting across regions with stop conditions.
7. Re-verifying backlogs and transaction states.

If rollback has been well drilled, time to recovery may be much shorter. Conversely, if rollback breaks data compatibility, **faster on paper is no longer an acceptable option**.

## 3. Core Objectives: Mitigation, Restoration, and Permanent Repair

Distinguish three outcomes:

| Outcome | Question to Answer | Typical Evidence |
|---|---|---|
| **Mitigation** | Are users suffering less impact or is risk meaningfully contained? | Errors drop, risky flow disabled, rollout stopped, writes constrained |
| **Restoration** | Do critical journeys work properly and steadily enough within the declared scope? | SLIs, synthetic/end-to-end checks, data integrity, traffic volume, and backlog |
| **Permanent repair** | Have the failure mechanism and contributing conditions been fixed and verified against recurrence? | Tests, guardrails, code fix, safe rollout, validated action items |

Rollback can achieve *mitigation/restoration* without **solving root cause**. Fix-forward can likewise be temporary mitigation—for instance disabling a risky feature and shipping a durable fix later. Avoid saying “fixed” if unreconciled data remains, segments went unchecked, or the patch only masks a symptom.

**Incident priority order:** protect users and data correctness → reduce impact → verify recovery → handle remaining aftermath → investigate root cause and permanent repair. Some steps can run in parallel; you need not wait for a full postmortem to recover.

## 4. Decision Inputs: Impact, SEV, and Cost of Waiting

Before debating rollback vs. fix-forward, technical lead and IC must align on **how the service is failing**.

| Input | Practical Question |
|---|---|
| **User journey** | Which login, payment, order creation, lookup, or batch flow is failing? |
| **Scope** | Which regions, tenants, cohorts, versions, device types, or providers are affected? |
| **Quantitative impact** | Good/bad rates, transaction volume, latency, ticket count, business value, and trend? |
| **Qualitative impact** | Bad data, duplicate transactions, compliance breaches, trust loss, safety, or security? |
| **Timing** | Impact start, detected, declared, and rate of spread? |
| **SEV** | Which mobilization and coordination tier per org policy? Need escalation? |
| **SLI/SLO** | Which metric tracks user experience closely? Is burn rate meaningful for this window and traffic? |
| **Available workarounds** | Can stopping risky flows, read-only mode, flag-off, or degrading preserve core functions? |

**Do not wait for root cause to declare an incident or halt a spreading promotion.** Initial SEV rests on impact/risk and can adjust as better data arrives.

### 4.1. Example: Calculating the Cost of Waiting

Suppose a system receives 2,000 **eligible** transactions per minute, current failure rate is 12%, and baseline is 0.2%. If load and failure rate hold steady for 10 minutes, failed transactions **above normal baseline** are approximately:

\[
2\,000\ \text{transactions/min}\times(12\%-0.2\%)\times10\ \text{min}
=2\,360\ \text{transactions}.
\]

This is only an **estimate to visualize waiting cost**, not a precise forecast or proof of 2,360 distinct customers: the same customer may retry repeatedly, traffic and rates shift, and eligible-transaction definitions must be checked. If the bug risks double-charging, harm cannot be measured merely by failed response counts.

**IC’s question:** “What information obtainable in a few minutes would change our decision? If none, can we start a safe mitigation right now?”

## 5. Distinguishing Four Types of Evidence

On-call teams often say “not enough evidence,” yet you must clarify evidence for what purpose:

1. **Impact evidence:** transaction SLIs, synthetic checks, support feedback, or business data sufficient for triage/SEV.
2. **Diagnostic evidence:** traces, change markers, diffs, config revisions, and provider statuses for forming hypotheses.
3. **Action-safety evidence:** backward compatibility, blast radius, revert paths, write sources, authority, and stop points.
4. **Recovery evidence:** end-to-end journeys, cohort SLIs, traffic, data checks, and an appropriate observation window.

Errors immediately after deployment are **a causal clue**, not automatic proof that rollback is safe. A successful pipeline rollback is **proof the action completed**, not automatic proof users recovered.

### 5.1. Evidence Thresholds Vary by Action Risk

| Option | Can Start With | Must Additionally Verify |
|---|---|---|
| Stop rollout expansion | Reliable impact/canary guardrail and proper authority | Promotion truly halted; whether current cohort still fails |
| Disable side-effect-free feature flag | Symptoms tied to cohort; flag has safe off path | Scope, effective config, post-flag-off journey |
| Roll back compatible app release | Signs release degrades service; old artifact ready | Schema/API/event/cache compatibility, capacity, real tests |
| Hotfix targeting a clear bug | Evidence-backed mechanism, representative tests | Review, tests, canary, regression risk, and fallback |
| Data-writing failover/restore | Major impact; primary region unresponsive | Fencing, replication, write source, RPO, integrity, authority |
| Replay pending transactions | Never based on timeout alone | Authoritative status, idempotency, duplicate side-effect prevention |

Thresholds are not measured by log line count. One trustworthy schema compatibility check can outweigh thousands of log lines when weighing a rollback.

## 6. Rollback vs. Fix-Forward Decision Tree

~~~mermaid
flowchart TD
    A["Detect degradation and assess SEV/impact"] --> B["Stop risky change expansion; assign IC/technical roles"]
    B --> C{"Safe mitigation without changing artifacts?"}
    C -- "Yes" --> D["Flag-off, load shedding, read-only, or controlled routing"]
    C -- "No / insufficient" --> E["Evaluate rollback and fix-forward in parallel"]
    D --> E
    E --> F{"Prior version compatible with data, API, state, and dependencies?"}
    F -- "Yes" --> G{"Does rollback achieve goal sooner with acceptable risk?"}
    G -- "Yes" --> H["Controlled rollback; preserve artifacts and evidence"]
    G -- "No" --> I["Compare hotfix/roll-forward or degrade options"]
    F -- "No / insufficient" --> I
    I --> J{"Does patch have clear mechanism, sufficient tests, safe rollout/stop?"}
    J -- "Yes" --> K["Canary fix-forward; check by cohort"]
    J -- "No" --> L["Protect data, controlled degradation; escalate SME"]
    H --> M["Verify runtime, SLIs, traffic, journeys, and data"]
    K --> M
    L --> M
    M --> N{"Impact reduced and serving safely?"}
    N -- "No" --> E
    N -- "Yes" --> O["Declare restored within scope; hand off backlog"]
    O --> P["Postmortem, permanent fix, guardrails, and drills"]
~~~

The diagram emphasizes that **decisions can revisit as new evidence emerges**. It does not force a single mutually exclusive choice: teams can toggle a flag to cut harm immediately, roll back code for another piece, or fix forward in one subsystem while holding others on a stable version.

### 6.1. First Two Decision Questions

**Is there a lower-risk harm-reduction option than both rollback and hotfix?** For example, pausing promotion, disabling secondary features, isolating a tenant, switching to read-only, or shedding load safely. These often relieve time pressure and create breathing room to inspect data.

**Is the old state still “valid”?** If schemas changed, event formats updated, data transitioned states, or partners upgraded protocols, running the old binary can trigger new bugs. This is a mandatory check before treating rollback as the default choice.

## 7. Multi-Dimensional Comparison of the Two Options

| Criterion | Rollback | Fix-Forward |
|---|---|---|
| **Time to start** | Usually fast if old artifact is ready and runbook drilled | Often slower due to edit/build/test/review |
| **Code confidence** | Old version ran well under prior conditions | New patch lacks broad production data |
| **State compatibility** | Risky if data, schemas, or APIs evolved | Keeps current formats, though patch still carries risk |
| **Change scope** | Undoes entire release, potentially losing other fixes/features | Can target just the bug; small diff does not guarantee small blast radius |
| **Already-occurred side effects** | Does not auto-undo data, transactions, or sent messages | Also does not auto-fix old data; needs reconciliation |
| **Option’s own revert path** | Can roll back further to stable release if compatible | Needs hotfix revert path, flag, or degradation plan |
| **Staffing needs** | Requires pipeline, version, and data-compatibility knowledge | Requires code SME, reviewers, tests, and operators |
| **Ability to prove effect** | Compare before/after SLIs and old/new cohorts | Verify via tests, canary, and same SLIs |
| **Risk of shifting cause** | Rollback may affect other dependencies/versions | Fix may introduce a new bug under production pressure |
| **End goal** | Restore service without breaking data | Restore service and potentially fix one mechanism simultaneously |

Neither column always wins. The chosen option depends on **evidence, risk, and timing** for that exact system at that exact moment.

### 7.1. Conditional Comparison Framework

You can document:

| Question | Rollback to vN-1 | Fix-Forward to vN+1 |
|---|---|---|
| ETA to verifiable service? | Grounded in runbooks/tests or just a guess? | Test/build/review/canary duration within what bounds? |
| Worst-case data risk? | Schema/read compatibility, pending transactions, events | How does the patch write data; any new side effects? |
| If ineffective? | Fallback option; can stable state hold? | Stop canary, flag-off, is prior artifact still usable? |
| Scope of change? | Full release or one component? | How many services/regions/cohorts must change? |
| Decision signals? | User SLIs, traffic, cache, queue, data integrity | Above signals plus focused regression tests |
| Authority and resources? | Release owner, Data Owner, technical lead | Code SME, reviewer, release authority, on-call |

Estimates like “10-minute ETA” must separate **pipeline execution time** from **time until the real function serves users and is verified**.

## 8. Data and Schema: What Can Make Rollback Unsafe

One of the most important questions is: **“Does the old version still understand data created by the new version?”**

### 8.1. Incompatibility Patterns

| Change in vN | Risk When Rolling Back to vN-1 |
|---|---|
| Added new enum value | Old code may reject or misprocess new values |
| String converted to nested object | Old reader parses wrong or drops key fields |
| Dropped/renamed column | Old queries fail or read missing data |
| Incomplete data backfill | Both versions may see an inconsistent dataset |
| Changed identifier key or partitioning | Old code fails to locate records |
| New consumer acks messages under new rules | Old consumer may replay/double-write |
| Changed billing calculation rule | Orders created in vN may go wrong if vN-1 handles them next |
| Secret or token rotation | Old version may hold expired references/permissions |

**Never assume a successful migration means it can roll back.** Even when a SQL downgrade exists, it may discard unrecoverable information.

### 8.2. Expand–Migrate–Contract

For long-lived schema changes, one rollback-friendly design pattern is:

1. **Expand:** extend the schema in a backward-compatible way.
2. **Dual compatibility:** new and old code read/write data within the designed transition window.
3. **Migrate/backfill:** gradually move data, measure progress, handle exceptions.
4. **Switch behavior:** shift read/write paths via feature flag or version gate.
5. **Contract:** remove old structures only once zero dependencies remain.

Not every system can apply this exact model, yet the idea is to **leave a safe runway for mixed versions** and test the reverse path before production.

### 8.3. Pre-Action Compatibility Question Template

~~~text
Rollback safety check — application vN -> vN-1

1. Runtime: Is vN-1 artifact still available with verified digest?
2. Schema: Are migrations since vN-1 read/write compatible?
3. Data: Have new values, formats, or states been written?
4. API: Do new mobile/client/producers call endpoints absent in vN-1?
5. Events: Can consumer vN-1 safely read vN messages?
6. Cache/session: Are formats, TTLs, invalidation, and user sessions compatible?
7. Secrets/IAM: Are identities, keys, tokens, and credential references still valid?
8. Infra: Are DNS/routing, database, queues, and deploy manifests still suitable?
9. Side effects: Pending transactions, emails/webhooks, external payments?
10. Validation: Which end-to-end tests and metrics prove restored?
11. Failure plan: If rollback fails, how can we stop and switch options?
12. Authority: Who approves risky data/production steps?
~~~

If a **potentially data-destroying** condition remains unclear, never turn uncertainty into “probably fine.” Gather brief facts, choose a safe degraded option, or bring in the Data Owner.

## 9. APIs, Client Versions, and Cross-Service Dependencies

Rolling back a backend does not roll back clients already in the field:

- Released mobile apps may call endpoints introduced only in the new version.
- Queue producers may emit messages old consumers cannot parse.
- Another microservice may have switched to the new API and become incompatible with the old one.
- Proxy/ingress/mesh policies may have changed and still apply to the old backend.
- JWT claims, service identities, or rotated secrets may cause the old version to reject requests.
- Sessions/caches written in the new format may still linger.

### 9.1. Illustrative Compatibility Matrix

| Component | Current State | Roll Checkout Back to v2.7 | Required Prerequisite |
|---|---|---|---|
| Web client | v4.1 | Compatible if old API still supports optional fields | Journey smoke test |
| Mobile client | v5.0 broadly released | May call v2.8-only endpoint | Verify or enable fallback |
| Order DB | Schema 21 with new enum | v2.7 does not support enum | Do not roll back without ensuring safe read/write |
| Payment adapter | v3.3 | Basic interface compatible | Check pending/idempotency |
| Queue | Message format 4 | Consumer v2.7 understands format 3 only | Need adapter or keep new consumer |
| Feature flags | Has new checkout branch | Can toggle branch off if state stays intact | Confirm flag effective |

This table is illustrative only. **A single critical incompatibility can invalidate a full rollback**, even if every other component passes.

### 9.2. Rolling Back Individual Services Can Create New Mixed Versions

In microservices, an incident can worsen if teams roll back multiple services simultaneously. To prevent this, maintain:

- Dependency and contract matrices.
- Producer–consumer or server–client deploy/rollback ordering.
- Tests covering **mixed versions**, not just isolated single services.
- Fallback behavior when one version is incompatible.
- Version-segmented SLIs and data monitoring to evaluate each step.

“Revert everything to yesterday” sounds simple but usually fails to account for evolved data and dependencies.

## 10. Transactions and Asynchronous Systems: Never Replay Blindly

Suppose checkout calls a payment provider. The client times out at 2 seconds; the provider may have processed the charge at second 3. After rollback, an internal queue holds 500 transactions in an unknown state.

**Never infer “timeout = payment failed.”** Replaying all of them can double-charge customers or create duplicate orders.

Protection requires:

1. Identifying transactions by **business transaction ID / idempotency key**, not request ID alone.
2. Establishing the **authoritative source of state**: provider ledger, payment record, or policy-designated system.
3. Classifying success, failed, pending, unknown, and conflicting states.
4. Retrying/replaying only cases allowed by idempotency rules and workflows.
5. Auditing all reconciliations, data repairs, and customer notifications.
6. Never deleting DLQs or purging messages to make dashboards look “clean.”

### 10.1. Rollback Can Grow Backlogs

If a new producer generated format-4 messages while an old consumer only handles format 3, rolling back the consumer to v2.7 can back up the entire queue. You may need to:

- Keep the new consumer while disabling the harmful branch.
- Roll forward an adapter compatible with both formats.
- Pause intake or drain to a checkpoint.
- Quarantine the DLQ and process gradually under control.

Option choice depends on data correctness, message ordering, business deadlines, and backlog capacity.

## 11. Configuration, Feature Flags, and Zero-Artifact-Change Rollbacks

A useful third option is **mitigating at the configuration/behavior layer**, avoiding an immediate binary choice between two code versions.

| Option | Benefit | Limitation |
|---|---|---|
| **Flag-off** | Quickly isolates faulty branch without rebuilding | Written side effects remain; targeting/TTL may delay |
| **Revert config** | Returns to parameters that previously ran well | Config precedence, cache/reload, old values may not fit current load |
| **Rate limit/load shedding** | Protects saturated dependencies | Rejects valid requests; must prioritize critical flows |
| **Read-only mode** | Stops corrupt writes during investigation | Disrupts write functions; requires user guidance |
| **Traffic shift** | Bypasses a broken region/instance | Target capacity, data/replication, and DNS/TTL |
| **Pause rollout** | Stops further expansion | Leaves faulty version and current traffic active |

### 11.1. Why Effective Time Must Be Measured

Someone disables a flag at 10:05 while client SDKs cache for 10 minutes. If errors have not dropped by 10:07, do not automatically conclude flag-off failed. Verify **effective revision per instance/cohort, TTL, exposure, and SLI** before changing course.

Conversely, if flag-off applies immediately and errors remain high, revisit the hypothesis or look for another failure mechanism. Do not toggle repeatedly just to watch metrics move.

### 11.2. Fast Mitigation Does Not Bypass Controls

A flag may govern billing, authorization, or data commits. Turning it off could bypass key controls or corrupt state. Understand actual behavior and side effects rather than assuming “feature flags are always safe.”

## 12. Infrastructure and IaC: Reverting Desired State Differs from Restoring Observed State

When an incident involves networking, IAM, routing, clusters, or database resources, “rollback” does not necessarily mean deploying an old binary:

~~~text
IaC commit/plan -> Apply request -> Cloud/provider state
        |                                  |
        v                                  v
 Desired state                    Observed runtime state
        |                                  |
        +------------- user traffic -------+
~~~

- **Reverting an IaC commit** updates desired state; controllers/applies still must converge actual state.
- **Canceling an apply** may only stop future steps, leaving resources half-changed.
- **Restoring a state file** does not restore real-world resources or data.
- **Rolling back an IAM policy** can strip needed permissions or reopen overly broad access.
- **Switching routes/regions** can shift the data write source and session state.

When recovering infrastructure, inspect cloud audits, resource state, dependency health, traffic, data integrity, and changes made after the target rollback point.

### 12.1. When Infrastructure Fix-Forward Makes More Sense Than Rollback

For instance, a database instance class was upgraded; downsizing back to the old class may take significant time and lack capacity for current traffic. A fresh change adding connection pool guardrails or shifting load to a ready cluster may be safer, provided capacity and data safety are proven. This is **situational comparison**, not blanket advice for every database incident.

## 13. Hotfix Risks While an Incident Is Active

Fix-forward pays off when it preserves data state and the patch is sharply targeted. However, risks are easily underestimated under pressure to “just change one line.”

### 13.1. Common Risk Sources

- **Lack of reproduction environment:** failure occurs only with production traffic/tenants/dependencies.
- **Multiple teams changing code:** wrong commit cherry-picked, wrong branch built, missing version pins.
- **Limited testing:** testing only happy paths while skipping transaction state, retries, and cross-region errors.
- **Patch alters stateful logic:** changing one conditional causes data to be written two different ways.
- **Overly fast rollout:** canary lacks samples or version labels; auto-promotion misses errors in one tenant.
- **No revert path:** unable to go back because the fix altered schemas/data.
- **Missing evidence:** direct host edits without artifacts/reviews/audits.
- **Fatigue and overload:** individuals juggling incident response, coding, reviewing, and deploying struggle to focus.

### 13.2. Minimum Controlled Hotfix Workflow

1. Specify the exact **failure mechanism** the patch addresses and supporting evidence.
2. Keep the **minimal useful diff**, avoiding bundled refactors or unnecessary dependency upgrades.
3. Confirm branch, dependencies, build inputs, and artifact digest.
4. Have someone knowledgeable in the domain and critical data risks review it.
5. Run priority tests: relevant regressions, backward compatibility, failure modes, idempotency, end-to-end.
6. Deploy to a small, representative canary with guardrails and stop conditions.
7. Watch **user signals and data state**, not just health checks.
8. Promote stepwise and declare restored only after verification.
9. Preserve rollback/fallback paths and accurately identify every release.

If minimum safety steps cannot be met due to tool/staffing gaps, consider alternative mitigations while addressing those gaps.

## 14. Do Not Edit Production Directly Without Managing Drift

In some environments, on-call engineers can SSH to hosts or manually tweak environment variables because it feels “faster than building.” These actions carry major risks:

| Risk | Consequence |
|---|---|
| **No immutable artifact** | Hard to know exact running version or reproduce |
| **GitOps/IaC auto-reconciles** | Manual edits get overwritten or fight the control plane |
| **Unevenly tested** | One instance behaves differently while load balancers distribute traffic |
| **No clear audit** | Incident timeline and postmortem lack evidence |
| **Inconsistent rollout** | Some Pods/hosts keep old code; bugs become flaky |
| **No rollback path** | Reverting requires remembering manual commands or states |
| **Secret and access risk** | Copying sensitive data, out-of-policy break-glass usage |

Prefer **fixing code/config in the managed source, building a deterministic artifact, and deploying with control**. If an organization truly allows emergency in-place changes under exceptional circumstances, follow an authorized runbook, record full diffs/effective state, and plan reconciliation back to the managed source afterward.

## 15. Roles and Decision Authority in Incident Command

| Role | Contribution When Choosing Rollback vs. Fix-Forward |
|---|---|
| **Incident Commander (IC)** | Protects recovery goal, assigns roles, tracks cost of waiting, sets checkpoints and unified messaging |
| **Technical/Operations Lead** | Compares options, evaluates technical feasibility, defines expected signals and stop conditions |
| **Release/Deployment Owner** | Verifies old/new artifacts, pipelines, canaries, ability to halt promotion, rollback paths |
| **Code/Domain SME** | Explains failure mechanism, hotfix scope, tests, and contract impact |
| **Data Owner** | Confirms schema, transactional correctness, queues, idempotency, replication, and irreversible steps |
| **Platform/Infra Owner** | Checks GitOps, IaC, runtime, capacity, routing, and observed infrastructure state |
| **Security/Change Authority** | Exercises emergency authority for privileged/security/sensitive-data actions per policy |
| **Communications Lead** | Updates impact and progress with evidence; avoids promising uncertain recovery times |
| **Support/Business Liaison** | Confirms user consequences, order/ticket impact, and reconciliation |
| **Scribe** | Logs timeline, decisions, hypotheses, operators, before/after evidence, and reassessment points |

Smaller organizations may combine roles, yet **it must be clear who coordinates, who holds authority, and who executes**, especially for data-impacting rollbacks. The IC does not automatically hold power to override data or security authorities.

### 15.1. Preventing Overlapping Actions

During an incident, multiple people might simultaneously:
- One team rolls back code.
- One team reverts timeout configs.
- One team disables a flag.
- One team edits gateway policies.

Without coordination, isolating effects becomes difficult and unintended interactions arise. The IC should enforce **a single decision log and active-change list**. Under severe impact, parallel actions may still be necessary; when so, explicitly document each scope, owner, dependencies, and risks.

## 16. Sample Decision Record for Both Options

The data below illustrates how to record decisions; it is **not a mandatory schema** for an ITSM tool.

~~~yaml
incident:
  id: INC-EXAMPLE-301
  service: checkout
  severity: SEV1
  impact_since: "2026-12-01T09:05:00+07:00"
  commander: incident-commander

facts:
  - "Checkout good-event rate dropped in region A"
  - "Release v2.8 exposure started before degradation"
  - "Schema 21 is active and contains values absent from schema 20"
hypotheses:
  - "Timeout handling in v2.8 contributes to failures"
unknowns:
  - "Exact outcome of some pending payment attempts"

options:
  rollback:
    target: "v2.7"
    estimated_time: "short if schema compatible"
    critical_risk: "v2.7 cannot read newer enum values"
    status: "blocked_pending_compatibility"
  fix_forward:
    target: "v2.8.1"
    proposed_change: "Handle pending payment status safely"
    critical_risk: "new logic requires regression and idempotency tests"
    status: "candidate_after_validation"
  interim_mitigation:
    target: "disable risky checkout retry feature"
    safety_check: "confirm flag scope and already-committed side effects"
    status: "proposed"

decision:
  id: DEC-04
  selected: "interim_mitigation_and_prepare_fix_forward"
  rationale: "Rollback currently violates a data compatibility constraint"
  action_owner: checkout-technical-lead
  data_owner: payment-data-owner
  expected_signals:
    - "Affected checkout SLI improves"
    - "No duplicate payment evidence"
    - "Queue of unknown transactions does not grow unchecked"
  stop_conditions:
    - "New data integrity violation"
    - "Canary worsens or telemetry cannot verify outcome"
  next_review: "at completion of flag change and defined observation window"
~~~

Critically, **blocked_pending_compatibility** does not turn a hypothesis into permanent truth: if the Data Owner and tests prove rollback is safe, the option can reopen. Likewise, “candidate” does not mean fix-forward is already approved.

## 17. A Practical Decision Scale During Incidents

Never compute a numeric score that lets you override a data constraint. Instead, use **two tiers**:

### Tier A — Safety Gate (Mandatory)

An option advances only if:

- It poses no unacceptable data, security, or business-obligation risk.
- Scope and side effects are described clearly enough.
- Authorized and capable personnel are available to execute.
- Verification signals and stop/escalation paths exist if outcomes diverge.
- Critical unknowns are verified or adequately safeguarded.

### Tier B — Comparing Remaining Valid Options

| Factor | Point to Evaluate |
|---|---|
| **Actual time to effect** | Until users recover, including propagation and validation |
| **Harm reduction** | How many users/transactions are protected and how data is bounded |
| **Reversibility** | Can it stop or revert if wrong; what side effects persist? |
| **Technical confidence** | Backed by runbooks/tests/drills or merely guesswork? |
| **Blast radius** | Can it be trialed on a small representative canary? |
| **Resources** | Are execution, review, observation, and on-call support available? |
| **Secondary risk** | Other backends, caches, queues, retries, providers, standby regions |
| **Cost of delay** | How much ongoing impact accrues while waiting for build/test? |

Example: a rollback 15 minutes faster that fails the data safety gate **cannot be chosen solely for speed**. If both are safe and rollback is well drilled, rollback first and fix forward later may be preferable.

### 17.1. Time to Outcome Differs from Command Execution Time

~~~text
Rollback:
  T_prepare + T_rollout + T_propagation + T_validate

Fix-forward:
  T_diagnose + T_code + T_review/test/build
  + T_canary + T_promote + T_validate

Interim mitigation:
  T_safety_check + T_flag/config/routing + T_effective + T_validate
~~~

Terms can **overlap in time** when roles work in parallel. Never cite “a rollback job takes only 3 minutes” as a recovery ETA if client SDKs cache for 10 minutes or queues need 20 minutes to catch up.

## 18. Primary Case Study: Payment Failure After Release with New Schema

**Hypothetical learning premise:** checkout v2.8 created data with a new payment state. v2.7 does not understand this state; v2.8 has a timeout handling bug under high load. No claims are made about any real production system.

### 18.1. Context and Criteria

- Checkout service tracks an SLI of eligible transactions completing accurately.
- Illustrative SLO is 99.9% over a 30-day window, though **SEV depends on current impact**.
- v2.8 includes schema changes and pending-state handling paths.
- Some transactions time out on the client while the provider may already have recorded them.
- A feature flag can temporarily disable part of the new retry path.
- Rollback to v2.7 used to be fast, but has not been tested against the new enum/data.

### 18.2. Illustrative Timeline

| Milestone (UTC+7) | Events and Facts | Decision / Meaning |
|---|---|---|
| **09:00** | v2.8 starts 10% rollout | Tag artifact and cohort |
| **09:05** | Checkout failures in new cohort jump from 0.2% baseline to 14% | Confirm impact; do not wait for root cause |
| **09:07** | On-call gets alerted; support confirms customers see unknown states | Check SLIs and data risks |
| **09:10** | IC declares incident per SEV criteria, assigns roles | Single coordination hub |
| **09:12** | Promotion paused; 10% canary still receives traffic | Limit blast radius; not yet restored |
| **09:15** | Release owner proposes rolling back to v2.7 in minutes | Technical lead requests compatibility check |
| **09:18** | Data Owner finds v2.7 cannot understand enum already written by v2.8 | Rollback blocked over data risk |
| **09:20** | New retry branch disabled per runbook after safety check | Interim mitigation reducing side effects |
| **09:27** | Canary errors drop, yet 4% of transactions still fail | Need a fix or alternative serving option |
| **09:30** | SME reproduces timeout bug; proposes schema-preserving hotfix | Fix-forward candidate |
| **09:40** | Review, idempotency tests, and API contract checks finish in example | Canary approved per authority |
| **09:45** | v2.8.1 deployed to representative canary; monitoring SLIs/data | Do not jump straight to 100% |
| **09:53** | Canary SLIs stabilize; safe test transactions succeed | Prepare guarded promotion |
| **10:05** | Stepwise promotion; monitored regional SLIs pass criteria | Assess restored scope |
| **10:15** | IC confirms new checkout flows restored; 73 older transactions need reconciliation | Assign owners and communicate aftermath |
| **Afterward** | Postmortem and action items on compatibility/canarying | Fix systemic conditions |

Timestamps and outcomes are wholly hypothetical for analytical practice.

### 18.3. Why Was Rollback Rejected at 09:18?

The safety gate **failed**: v2.7 lacked awareness of the new state and risked misprocessing or dropping transactions. Had we rolled back, infrastructure might look green while user results became untrustworthy. This made the old version unfit for immediate recovery in the current state, even though it might be right in a different scenario.

### 18.4. Why Not Fix Forward Immediately at 09:20?

Evidence around the mechanism, patch, idempotency correctness, and regressions was not clear enough yet. At that moment, turning off the risky retry branch per a verified runbook could cut harm first. **Interim mitigation** bought time to review and test the fix-forward; you need not pick a single path from minute one.

### 18.5. Why Was Full Restoration Not Declared at 09:53?

A healthy canary is a strong signal, yet it does not prove all users and regions recovered; untested segments, different traffic patterns, or pending transactions may remain. Only after promotion and evaluating new journeys did the IC declare recovery **within scope**. The 73 older transactions needed reconciliation with an owner and check milestone.

## 19. Contrasting Case Study: Rollback Is Better Than Hotfix

**Second hypothetical:** a timeout config change on a search API breaks 25% of queries. There is no migration or data side effect; the prior config revision exists, the revert path is drilled, requests are idempotent, and rollback has guardrails.

Comparison:

| Criterion | Revert Config | Write Code Hotfix |
|---|---|---|
| Readiness | Prior revision and runbook ready | Must locate fix, code review, test |
| Data safety | No data format/write changes assumed | New code adds regression risk |
| Expected time to effect | Short, with method to verify effective revision | Uncertain due to build/test |
| Main risk | TTL/propagation and changed load conditions | New code under emergency pressure |
| Sound decision | Prioritize revert once conditions verified | Work on long-term fix post-mitigation |

Here, **reverting config** makes more sense. Never write a hotfix just to avoid the stigma of rolling back. Rollback/revert is a positive operational capability when safely engineered.

### 19.1. What If Revert Does Not Reduce Errors?

Check:

- Has runtime actually loaded the old revision?
- Are traffic and cohorts genuinely the same as before?
- Is another config overriding it?
- Were there concurrent deployment/infra/provider changes?
- Are metrics lagging or dropping requests?

If expected signals do not appear within the appropriate window, stop assuming “because we reverted, it must be fixed” and return to triage with new facts. Do not repeatedly flip config back and forth indefinitely.

## 20. Additional Case Study: High-Risk Infrastructure Rollback

**Hypothetical scenario:** a team upgraded network routing and IAM policies for a standby region. Afterward, a portion of requests return 403 and timeouts. The initial proposal is “revert the entire IaC commit.”

Risks to assess:

- The IaC apply may only have partially completed; state must be reconciled with observed state.
- Policy revert might reopen overly broad permissions or remove newly required access.
- DNS/TTL and routing have propagation delays; rolling back now could cause unpredictable traffic shifts.
- The standby region is serving new data; flipping routes back risks split-brain if writes occur.
- Fixing one specific permission rule per least privilege while keeping stable parts intact may be safer.

**A sound decision is not necessarily a full infrastructure rollback**; technical lead, platform owner, and data/security authorities must weigh targeted fix-forward against verified revert based on actual resource and data state.

## 21. “Rollback Then Fix Forward” Scenario: Combining Both Paths

Rollback and fix-forward are not opposing camps. A practical strategy can be:

1. Pause promotion to halt blast-radius growth.
2. Disable a feature flag or enter a data-protecting degraded mode.
3. Roll back code/config if compatible and backed by a safe runbook.
4. Verify current flows recovered and aftermath has owners.
5. Investigate root cause and develop a durable fix on a new branch.
6. Deploy fix-forward via canary/guardrails with appropriate tests.
7. Evaluate resuming rollout after proving risk decreased.

Some systems require **not rolling back** at step 3, instead holding vN in a safe mode and fixing forward. The key is **ordering actions by harm reduction and data constraints**, not technical labels.

### 21.1. Never Roll Back Just to Clean Up Incident History

Git history, dashboards, or change-failure reports may tempt teams to “erase vN from production” as fast as possible. Yet rollback does not erase:
- Pending transactions.
- Externally dispatched jobs.
- Incompatible data.
- Affected customer cohorts.
- Underlying failure mechanisms and weak guardrails.

Success is measured by **user state and data correctness**, not ticket status or deployment boards.

## 22. Criteria to Verify Restored After Rollback or Fix-Forward

| Layer | Check | Mistake to Avoid |
|---|---|---|
| **Runtime revision** | Artifact/digest, config revision, effective flag, actual instances | Pipeline says “success” while some instances run faulty code |
| **Traffic** | Volume by region, tenant, version, ingress/client | 100% SLI because requests never reach backend |
| **Business journey** | Login, ordering, payment, lookup via safe test cases | Watching only HTTP 200 or normal CPU |
| **SLIs and SLOs** | Good/bad events, latency, error rate by segment and freshness | Using 30-day rolling SLO for current health |
| **Data integrity** | Duplicate, missing, unknown transactions; provider reconciliation | Treating timeouts as absolute failed transactions |
| **Asynchronous work** | Queue age, consumer lag, DLQ, scheduled jobs, event compatibility | Healthy API while queues stall |
| **Capacity and dependencies** | Connections, saturation, quotas, DNS, provider latency, region health | 1% canary healthy while full production load breaks |
| **Stability window** | Enough time covering cache/TTL/retry/batch and slow paths | Declaring restored right after one test request passes |
| **Outstanding impact** | Tickets, pending items, backlog, degraded-mode limits | Closing incident leaving aftermath unowned |
| **Communication** | Verified status, scope, timestamps, and user guidance | Promising “no data lost” before reconciling |

**Restored does not necessarily mean permanent repair is complete.** If rollback restores functionality while the buggy version remains unpatched, the incident may transition to follow-up per policy; keep guardrails active so the bug is not re-shipped.

## 23. Decision Log and Coordination Board in Incident Command

A strong decision entry answers: *why, who, what, risk, how to measure effect, and when to reassess*.

~~~text
INCIDENT DECISION — 09:18 UTC+7

Impact:
  Checkout success SLI at canary cohort degraded since 09:05.
  Some payment results remain unknown.

Facts:
  Release v2.8 exposure preceded degradation.
  Schema 21 contains a new payment-state value.
  v2.7 compatibility with that value is not established.

Options:
  A) Roll back to v2.7 now.
  B) Disable high-risk retry flow while preserving v2.8.
  C) Prepare reviewed v2.8.1 hotfix and deploy via canary.

Risk decision:
  A is blocked pending data compatibility.
  B passes limited mitigation safety check in this scenario.
  C is prepared, not yet authorized for full production.

Owner and authority:
  Technical Lead executes B.
  Data Owner validates pending-payment semantics.
  Release Owner prepares canary C.
  IC coordinates status and next checkpoint.

Expected evidence:
  Fewer failed checkout attempts, no duplicate payment trend.
  Runtime flag revision applied; traffic and eligible count stable.

Stop conditions:
  Data inconsistency, increased impact or missing recovery telemetry.

Reassessment:
  After flag effective time and an observation window
  appropriate to request/queue latency.
~~~

**A decision log is not permission to execute every item listed under “options.”** It must clearly mark which option is chosen, which is blocked, who holds decision authority, and what conditions allow changing course.

### 23.1. Sample Short Update for the IC

> **09:23 (UTC+7)** — Checkout failure rate in the v2.8 canary remains elevated; we paused rollout expansion. Rollback to v2.7 has not been executed because compatibility with new payment states is unverified. The technical lead is applying a verified mitigation on the retry path; the Data Owner is evaluating unknown-state transactions. We will update SLIs and data status after the change takes effect.

The text avoids blaming deployers, avoids claiming “rolled back” when only paused, and avoids assuming the bug is solved.

## 24. Customer Communications Before an Option Is Finalized

Users do not need every rollback/hotfix debate, yet they need timely, accurate updates:

- **Affected scope and functionality**, with calibrated confidence.
- **Actions taken to reduce harm**, without overstating recovery.
- **Safety guidance** when operations have unclear status, avoiding duplicate side effects.
- **Next update timestamp** rather than an ungrounded recovery ETA.
- **Remaining follow-up** post-restoration, such as transaction reconciliation, once verified.

### 24.1. In-Progress Update

> **09:25 (UTC+7) — Investigating payment issue.** We confirmed some users are experiencing errors completing transactions since approximately 09:05. Engineering has limited the scope of active changes and is validating a safe recovery option. For transactions showing unclear status, please check your account or contact support before resubmitting the same request. Next update at **09:40 (UTC+7)**.

Checking/retry instructions must be confirmed by business owners against the real product, especially when providers may already have processed transactions.

### 24.2. Post-Verification Update

> **10:15 (UTC+7) — New transactions restored.** We verified payment functionality for reopened flows and continue monitoring stability. A number of transactions created during the disruption require outcome reconciliation; we are processing them and will follow up with affected cases through appropriate channels.

Do not declare “zero data loss” or “all transactions processed” before evidence exists.

## 25. Runbook: Evaluating Rollback vs. Fix-Forward During an Incident

~~~text
RUNBOOK: Choose safe rollback vs fix-forward

TRIGGER:
- User-facing SLI/business journey degraded after a change.
- On-call considers reverting deployed code/config or releasing a hotfix.
- Incident declared/escalated according to impact and risk.

1. IMPACT & COMMAND
   - Confirm service, affected cohort, traffic, data safety, SEV.
   - Identify IC, Technical Lead, Release Owner, Data Owner if needed.
   - Open timeline and single change/decision log.
   - Pause further promotion if it may increase blast radius and is safe.

2. FACTS & CHANGE SCOPE
   - Capture deployment ID/artifact digest, config revision, versions.
   - Record impact start vs build/deploy/exposure/effective time.
   - Check provider, infra, concurrent change and telemetry health.
   - Treat proximity to deployment as hypothesis, not proof.

3. ROLLBACK SAFETY GATE
   - Verify prior artifact and runbook are available.
   - Test/read schema/API/event/cache/session backward compatibility.
   - Check durable data, pending payments, queues and external side effects.
   - Check IAM, routing, region and capacity differences.
   - Obtain owner/authority; define expected signal and stop condition.

4. FIX-FORWARD SAFETY GATE
   - Define specific mechanism the patch addresses and evidence.
   - Minimize diff, review, build immutable artifact.
   - Run focused regression, data/idempotency and compatibility tests.
   - Plan canary, guardrails, rollback/fallback and scope.
   - Confirm owners, permissions and monitoring availability.

5. SELECT INTERIM MITIGATION
   - Consider flag-off, degraded/read-only, rate limit, traffic shift.
   - Do not replay or purge unknown transactions without reconciliation.
   - Pick action that reduces harm safely while deeper work proceeds.

6. DECIDE
   - Compare time-to-user-recovery, risk of action and cost of delay.
   - Block options violating mandatory data/security constraints.
   - Record choice, rationale, owners, checkpoint and stop/fallback.

7. EXECUTE
   - Coordinate changes; avoid uncontrolled concurrent edits.
   - Log exact action, timestamp, scope, pre/post state.
   - If unexpected data or impact appears, stop/rollback/escalate.

8. VERIFY RESTORED
   - Confirm runtime versions/config and actual traffic.
   - Check SLI by affected cohort and end-to-end business results.
   - Inspect provider transactions, queue/DLQ, backlog and data integrity.
   - Observe stability window appropriate for TTL, cache and jobs.
   - Announce restored only within evidence-supported scope.

9. HAND OFF AND LEARN
   - Assign owners for outstanding transaction/customer issues.
   - Keep faulty release blocked until safe reintroduction criteria exist.
   - Run blameless postmortem; update tests, guardrails and runbook.
   - Drill rollback and hotfix paths and verify action effectiveness.
~~~

The runbook is a procedural framework, not production commands. Actions on real payment, data, or infrastructure systems must follow tested runbooks and organizational authority.

## 26. Tabletop Drill: Choosing Options as Information Evolves

### 26.1. Six-Turn Scenario

**Turn 1 — Canary fails:** checkout v2.8 rolls out to 10%; new-cohort SLI drops. Learners triage impact, assess SEV, pause promotion, and avoid prematurely blaming the deployment as final cause.

**Turn 2 — Rollback looks fast:** v2.7 is ready; pipeline has a three-minute rollback step. Learners ask about schema/API/event compatibility, not confusing pipeline speed with restoration.

**Turn 3 — New data found:** v2.8 wrote a new pending state that v2.7 does not understand. Learners block unsafe rollback, engage Data Owner, and propose lower-risk mitigation.

**Turn 4 — Hotfix proposed:** developer reports changing just one timeout branch. Learners require idempotency tests, contract checks, review, canary, and stop conditions.

**Turn 5 — Misleading metric:** after flag-off backend error rate hits 0%, yet backend traffic drops 90%. Learners check client/ingress, synthetic checks, and denominators before declaring restored.

**Turn 6 — New flows recover, older transactions unclear:** learners hand off reconciliation, draft customer updates, and propose action items strengthening rollback/fix-forward capabilities.

### 26.2. Evaluation Criteria

| Capability | Passing Indicator |
|---|---|
| **Impact and SEV** | Summarizes user/risk impact without waiting for root cause to respond |
| **Safety gate** | Checks schema/data/API/queue/side effects before rollback |
| **Hotfix quality** | Requires tests, review, artifact, canary, and fallback |
| **Harm reduction** | Applies suitable interim mitigation rather than just waiting for code |
| **Coordination** | Clear IC, action owner, Data Owner, decision log, and checkpoints |
| **Evidence** | Separates facts, hypotheses, safety evidence, and recovery evidence |
| **Communication** | Avoids baseless ETAs or hiding pending aftermath |
| **Recovery** | Verifies SLIs, traffic, end-to-end, backlog, and data |
| **Learning** | Produces improvement actions with owners, deadlines, and tests |

Drills can branch differently: in one run, schema is compatible making rollback best; in another, incompatible making fix-forward better. The goal is **reasoning and verification**, not guessing a fixed answer.

## 27. Blameless Postmortem: Why Did the Decision Make Sense at the Time?

After an incident, everyone knows v2.8 was buggy and the hotfix worked. Yet avoid **hindsight bias**: decision-makers at 09:15 did not know everything discovered later.

The postmortem should reconstruct:
- Were user signals, SEV, and timelines trustworthy?
- Why did rollback seem fast; where was information about the new schema stored?
- Why were compatibility tests unavailable to answer within minutes?
- What evidence backed the hotfix, and how were reviews/tests constrained?
- Did canary and feature flag guardrails help contain blast radius?
- Which pending states needed reconciliation and why were runbooks unclear?
- Would another on-call engineer in the same seat, with the same info and tools, have reached a similar decision?
- Which system conditions must change so next time both rollback and fix-forward are safe, fast, and verifiable?

### 27.1. Sample Action Items

| Contributing Condition | Action | Role-Based Owner | Completion Evidence |
|---|---|---|---|
| Unknown if vN-1 reads vN data | Automate schema/event backward-compatibility tests in CI | Data/Release owner | New enum scenario fails rollback test pre-production |
| Canary missed business errors | Payment SLIs and alerts segmented by cohort/version | Checkout/SRE | Simulated error drill stops promotion before expansion |
| No fallback when rollback blocked | Design safe flag-off/read-only for core flows | Service owner | Game day handles failure without side effects |
| Hotfix build/review unstable | Emergency release branch and focused test guardrails | Platform/Release | Drill ships traceable artifact with proper tests |
| Pending payments lack clear state | Transaction-ID dashboard and reconciliation | Payment operations | Timeout/provider tests create zero duplicate payments |
| Emergency authority unclear | Authority matrix with backups integrated into runbooks | Incident process owner | Tabletop proves timely yet authorized approvals |
| Post-rollback client traffic unmeasured | Add synthetic/client/ingress signals | Observability | False-green backend metric scenario caught |

An action item is not complete simply because a ticket says “Done”; it requires **evidence verifying reduced risk or faster recovery**.

## 28. Common Reasoning Errors

| Hasty Conclusion | What Is Missing | Better Approach |
|---|---|---|
| “New deploy failed, roll back immediately” | Did not check data or concurrent changes | Prove rollback safety; consider flag/degrade |
| “Old version ran fine before so it must be safe” | State, schemas, clients, and providers evolved | Test compatibility against current state |
| “One-line fix, ship fast without tests” | Side effects and regressions do not scale with line count | Review, targeted tests, canary |
| “Rollback takes 3 min, hotfix takes 15 min” | Ignores propagation, warm-up, end-to-end validation | Compare time-to-user-recovery |
| “Logs confirm deploy preceded error so it caused it” | Time correlation does not prove causation | Check mechanism, segments, alternative hypotheses |
| “Rollout paused means incident stopped” | Exposed cohort still feels impact | Inspect runtime and apply separate mitigation |
| “HTTP 200 returned means recovery finished” | Data may be wrong or requests miss backend | User SLIs, traffic, reconciliation |
| “Rollback is a developer failure” | Personal blame hides system conditions | Blameless review, guardrails, action items |
| “Fix-forward is better than going backward” | Risks shipping untested code mid-incident | Weigh risk and benefit, not reputation |
| “Replay all failed transactions post-rollback” | Timeouts may have succeeded at provider | Idempotency, authoritative status, reconciliation |
| “Have an ETA so promise it to customers” | Estimates depend on validation and data risk | Share current state and next update time |
| “Restored means reopen the old rollout” | Faulty version still unpatched/unguarded | Conditional resume with fresh canary |

## 29. Applied Exercises with Solutions

### Exercise A — Config Rollback Without Data Mutation

A read-only lookup API fails after its timeout was lowered from 5 seconds to 1 second. The prior revision is available, revert is tested, no schema changed, and no data side effects occur.

**Question:** Prioritize rollback/revert or write a hotfix?

**Guidance:** Config revert is likely better here because it is safe under the assumptions, fast, and verifiable. Verify runtime revision, SLIs, traffic, and latency after applying; continue long-term root-cause analysis.

### Exercise B — New Enum Blocks Rollback

v3 writes enum PAYMENT_PENDING_REVIEW; v2 only knows PAID and FAILED. An incident occurs when v3 handles timeouts.

**Question:** Redeploy v2 immediately?

**Guidance:** No, unless tests and Data Owner confirm a compatible data path. Consider safe flag-off/degrade or fix-forward, preserving new data and reconciling transactions.

### Exercise C — Untested Fix-Forward

A developer proposes a one-line fix straight to 100% traffic because it is SEV1.

**Question:** What is the minimum required?

**Guidance:** Clear mechanism, review, relevant regression/idempotency/compatibility tests, deterministic artifact, canary/guardrails, owner, and stop conditions. SEV1 accelerates coordination; it does not waive safety controls.

### Exercise D — Paused Yet Canary Still Fails

Rollout sits at 10%; pausing promotion does not change error rates in the canary group.

**Question:** Why, and what next?

**Guidance:** Pausing only blocks expansion; 10% still serves the new version. Verify scope, traffic, flag-off/rollback, and side effects; verify via cohort measurements.

### Exercise E — Timeout Responses and Unclear Payments

200 client requests timed out when the provider responded slowly. The technical lead wants to replay them all after rollback.

**Question:** What is the risk?

**Guidance:** Timeout does not mean the provider failed to process; replaying risks double charges. Require transaction IDs, authoritative status, idempotency, and Data Owner involvement.

### Exercise F — Recovery Masked by Metrics

Backend SLI shows 100% after a hotfix, yet app traffic dropped 85%; customers still cannot log in.

**Question:** Can the incident close?

**Guidance:** No. Check ingress/DNS/clients, request volume, synthetic checks, and end-to-end journeys. Small-denominator or missing-sample SLIs mislead.

### Exercise G — Hotfix Faster Than Rollback by Rough Estimate

Rollback takes 4 min deploy + 12 min propagation + 7 min verification; hotfix takes 8 min code/test + 5 min deploy/canary + 10 min promotion/verification, ignoring overlap.

**Question:** How do the timings compare?

**Guidance:** Both total roughly **23 minutes** under sequential addition—rollback does not “take just 4 minutes.” You must still compare data risk, test confidence, scope, and reversibility. Neither is a guaranteed ETA.

### Exercise H — Fix-Forward Overlapping a Migration

v3 deploys a new schema with backfill at 40%. A hotfix plans to read the new field for all records.

**Question:** What conditions need checking?

**Guidance:** Un-backfilled records, read/write permissions, checkpoints, fallback for older records, mixed-version behavior, and load impact. Rolling the fix to 100% traffic may not yet be permissible.

### Exercise I — Full Infrastructure Rollback

A new IAM policy causes 403s for one service. The team wants to revert all same-day infra changes, including standby region routing.

**Question:** What is unsafe?

**Guidance:** Broad revert can break routing, data, and other valid permissions. Identify effective policy, change only the necessary scope, verify least privilege and observed state.

### Exercise J — Recovered Yet 73 Pending Transactions Remain

New transaction creation stabilizes after fix-forward; 73 prior transactions lack confirmed outcomes.

**Question:** Can you declare restored?

**Guidance:** You can declare **restored for new flows** if evidence and policy allow, while explicitly stating unresolved pending items. They need owners, a reconciliation plan, and customer updates. Never say “all transactions completed.”

### Exercise K — Wait for Root Cause or Mitigate?

A feature flag disabling a new flow is verified safe, yet the team wants to wait 40 more minutes to reproduce the bug deeply before toggling. User impact keeps rising.

**Question:** What should be weighed?

**Guidance:** Is action-safety evidence already sufficient, what is the cost of waiting, and are there alternative hypotheses? If flag-off is truly safe with verifiable signals, mitigate first and investigate root cause in parallel.

### Exercise L — Two Teams Changing Simultaneously

Team A rolls back code, Team B alters retry policy, and Team C enlarges the DB pool. Nobody logs a timeline.

**Question:** What are the coordination risks?

**Guidance:** Actions may interact or mask outcomes; impossible to tell what cut errors. IC must assign roles, keep one change/decision log, owners, expected signals, stop conditions, and checkpoints. When parallel actions are mandatory, log the rationale.

### Exercise M — Can New Clients Still Use the Old Version?

A mobile app released last week calls a new endpoint; backend rollback returns to a version lacking that endpoint.

**Question:** What must be verified?

**Guidance:** API contract and version compatibility, actual client share, fallback/adapter, and synthetic/mobile journeys before rolling back. Never infer from backend readiness alone.

### Exercise N — Postmortem Evaluation Using Decision-Time Facts

A postmortem remarks: “We shouldn’t have wasted 5 minutes checking schema since we didn’t roll back anyway.”

**Question:** What is a better evaluation?

**Guidance:** Judge decisions in context: if a bad rollback risked data corruption, checking schema was valuable. Improve via automated compatibility tests and pre-recorded safety status so manual checks aren’t needed under stress, rather than blaming whoever asked.

## 30. On-Call Decision Checklist

Before choosing rollback or fix-forward:

- [ ] **Impact:** Function, users, region/cohort, traffic, and data risk verified?
- [ ] **SEV/Command:** IC, technical lead, release owner, Data Owner, and communications lead assigned as needed?
- [ ] **Change:** Exact artifact/config/runtime revision, effective time, and concurrent changes known?
- [ ] **Containment:** Risky rollout expansion stopped; flag-off or user-protecting degrade assessed?
- [ ] **Rollback artifact:** Prior version available, trustworthy, deployable, with verifiable data path?
- [ ] **Compatibility:** Schema, new data, API/clients, queue/events, cache/sessions, IAM/secrets, and infra compatible?
- [ ] **Side effects:** Payments, webhooks, emails, jobs, and pending transactions classified?
- [ ] **Fix-forward candidate:** Clear bug mechanism, bounded diff, review, tests, artifact, and canary?
- [ ] **Safety gate:** No unacceptable data/security risk; decision-maker holds proper authority?
- [ ] **Time:** Estimated from decision to user recovery—including propagation and validation, not just deploy?
- [ ] **Blast radius:** Can it be tested on a small representative cohort or safe degrade path?
- [ ] **Evidence:** Separated impact, diagnostic, action-safety, and recovery evidence?
- [ ] **Execution:** Every action has owner, timestamp, expected signal, stop condition, and fallback?
- [ ] **No conflicting changes:** Shared status board and multi-team coordination plan active?
- [ ] **Verify:** Segmented SLIs, traffic volume, end-to-end journeys, queue/DLQ, data, and stability met?
- [ ] **Communicate:** No unsubstantiated ETAs, no deployer blame, clear safety guidance?
- [ ] **Handoff:** Pending transactions, data/batches/tickets have owners and tracking milestones?
- [ ] **Learning:** Blameless postmortem, compatibility tests, rollout guardrails, runbooks, and drills have verifiable action items?

Keep four core questions on the incident bridge:

> **If we return to the old version, will it still handle evolved data, dependencies, and transactions properly?**  
> **If we fix forward, do we have enough evidence, testing, and stop capability to avoid a second incident?**  
> **While comparing both paths, what safe mitigation can reduce user harm right away?**  
> **What evidence proves service recovered, and what aftermath still requires tracking?**

**Rollback and fix-forward are tools, not goals.** A mature incident-response organization builds both paths with traceability, data controls, testing, and clear ownership. When Incident Command drives choices with evidence instead of gut instinct, DevOps teams recover faster without compromising transaction correctness while learning how to make future releases fail less often.

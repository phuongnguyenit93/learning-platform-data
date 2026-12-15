# Defining Assessment Frequency in a Security Assurance Program

## 1. Why Design Frequency Instead of Just Setting a Schedule?

A **security assurance** program must continuously answer: **"Is there sufficiently trustworthy evidence to conclude that critical security requirements and controls are still being met?"** If checks run too infrequently, conclusions may become outdated after the system changes; if checks run too often with the wrong scope or without capacity to handle findings, the program only raises costs and creates a false sense of security.

**Defining frequency** means designing **when evidence must be collected, when control effectiveness must be evaluated, when claims/risks must be re-evaluated, and when an authorized person must make a decision**. Frequency must tie to **risk level, rate of change, observability, deviation tolerance window, and test characteristics**, rather than a default number applied uniformly to every system.

In the **Assurance Program Design** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is building evidence-based assessment that systems satisfy security objectives: from risk analysis, requirements, and security controls through testing, auditing, finding remediation, and continuous assurance across development and operations. Frequency is a **design parameter of the entire program**, not merely a cron configuration.

### Opening Scenario

An enterprise reviews cloud administrative privileges every quarter. On day two after a review, a service account is granted broad admin rights to troubleshoot an incident; three days later the privileges are revoked. Next quarter's report may completely miss this event even though permission snapshots from both periods pass.

A strong design combines **auditing privilege grant/revoke events**, **reconciling effective permissions periodically**, **checking exception expirations**, and **reviewing after risky changes**. The outcome is not "check everything every second," but knowing **within what window deviations could go undetected, and what triggers immediate reassessment**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **evaluation frequency, evidence collection frequency, monitoring latency, review cadence, retention, and remediation SLA**.
2. Select combinations of **event-driven, on-change, continuous streaming, scheduled, periodic drill, and ad hoc reviews** by control type.
3. Estimate frequency from **risk exposure window, change rate, threat context, detection/response latency, freshness**, and operational constraints.
4. Build a frequency matrix for IAM, cloud configuration, detection, data protection, CI/CD, vulnerabilities, DR, vendors, and governance.
5. Define **early reassessment triggers** when assumptions, asset scope, or evidence become invalidated.
6. Manage **missed checks, API failures, timezones, sampling, false negatives**, and broken assurance pipelines.
7. Design inspection plans balancing **cost, production impact, permissions, independence, and remediation capacity**.
8. Write auditable **cadence policies, evidence records, scheduling pseudocode, and dashboard metrics**.

## 2. Different Types of "Frequency" in Assurance

The following schedules are related yet **not interchangeable**:

| Type | Question | Example | Common Misconception |
| --- | --- | --- | --- |
| **Evidence collection cadence** | How often are raw configs/logs/test data collected? | Daily snapshot of effective IAM permissions | Having data does not mean claims were evaluated |
| **Control evaluation cadence** | How often are acceptance criteria applied to evidence? | Checking privileged grants hourly/on-change | Running rules does not guarantee complete sources |
| **Assurance claim re-evaluation** | When must the full-scope conclusion be recomputed? | New cloud account added, inventory grows | Old PASS status does not automatically cover new scope |
| **Security monitoring latency** | What is the lag from event to detection/alert? | Loss-of-source alert within minutes | Daily polling does not satisfy rapid-alert needs |
| **Governance/risk review cadence** | Who reviews risks and exception acceptances? | Weekly review of open High findings | Risk review does not replace runtime tests |
| **Independent assurance/audit cycle** | How often are methodical independent checks performed? | Reviewing controls per approved cycle | Annual audit does not replace continuous controls |
| **Recovery/exercise cadence** | How often are recovery drills, tabletops, and pentests run? | Periodic restore drills and after KMS changes | Daily backup job success is not a DR test |
| **Evidence freshness/TTL** | How long is evidence considered still representative? | Config snapshot expires when policy changes | Unexpired TTL does not override invalidating changes |
| **Remediation deadline/SLA** | By when must findings be fixed and retested? | Deadlines by risk level | Remediation deadline is not assessment frequency |
| **Evidence retention** | How long must records be kept? | Retaining audit artifacts per policy | Retaining files long-term does not keep PASS valid |

A program can collect raw logs continuously, run near-real-time detectors, reconcile coverage daily, review severity weekly, and run independent assessments quarterly. There is **no conflict** when each cadence serves a distinct objective.

## 3. Unit of Decision: Claim, Control, Asset, and Risk Tier

Never schedule "scan all security every 30 days" without specifying **subjects and criteria**. A practical unit is:

> **(Assurance claim, control ID, applicable asset population, environment, risk tier, assessment method)**

Example:

- Claim: "All production cloud accounts have management audit events collected completely per baseline."
- Control: `LOG-01`, baseline version v2.1.
- Population: accounts from organization inventory revision R42.
- Checks: config readback, source-to-sink canary, parser, detection, missing-source.
- Risk: High due to privileged activity.
- Cadence: checks **on account creation/policy change**, health streaming, scheduled full reconciliation.
- Accountable roles: Cloud Platform, Security Monitoring, Assurance Reviewer.
- Evidence: source, event ID, timestamp, scope, version, and result.

For the same control, a hypothetical development sandbox account processing no sensitive data may use a different cadence if policy allows; **an unknown production account must never be excluded from the denominator simply because tools have not onboarded it**.

## 4. Risk-Based Frequency Thinking

Frequency must be grounded in **exposure if a control fails undetected**. Key factors:

| Factor | Why It Affects Frequency | Practical Question |
| --- | --- | --- |
| **Business impact** | A prolonged deviation can cause major harm | How critical does BIA rate the service/data? |
| **Exploitability/exposure** | How quickly can an attacker exploit a gap? | Internet-facing, privileged, cross-tenant? |
| **Threat activity** | Changing exploitation context raises risk | Have credible exploits/incidents occurred recently? |
| **Change velocity** | Frequent changes quickly age snapshots | Daily deployments / IAM grants / asset creations? |
| **Control volatility** | Does the control easily drift/disable/change out-of-band? | Do IAM/network/detection parsers change often? |
| **Existing prevention/detection** | Compensating controls lower exposure if tested | Do compensations have operating evidence? |
| **Tolerable exposure window** | How long a gap can persist before major impact | If broken, must we know in minutes or days? |
| **Observability and latency** | Collection/evaluation/alerting takes time | How long until events reach SIEM? |
| **Recovery/remediation capacity** | Fast detection is pointless without responders | Are on-call, rollback, and owners available? |
| **Evidence trust/freshness** | Does evidence lose validity after changes? | Do collectors have sufficient access/sources and trusted timestamps? |
| **Contractual/legal obligations** | Some obligations mandate explicit cycles/deadlines | Have Legal/Compliance confirmed applicability? |
| **Operational safety/cost** | Intrusive checks can trigger outages | Can tests run safely with low impact? |

### Three Principles

1. **High risk does not always mean running full pentests hourly**: choose fitting check types and increase monitoring/testing at high-value points.
2. **Low risk does not mean skipping checks by default**: at minimum track scope, owner, evidence status, and reassessment triggers.
3. **If data is lacking to estimate risk**, document assumptions and uncertainty and use an appropriately conservative frequency, rather than labeling "low" to cut costs.

## 5. Frequency by Control Nature

No single schedule works effectively across all controls.

| Control Family | How State Changes | Appropriate Assessment Approach |
| --- | --- | --- |
| **IAM/privileged access** | Grants, groups, federation, sessions change anytime | Event-driven + effective-permissions review + negative tests |
| **Cloud configuration/network** | IaC and manual drift; asset churn | On-change hooks + scheduled runtime readback |
| **Logging/detection** | Sources drop; parsers/schemas/rules change | Health streaming + canary + periodic coverage reconciliation |
| **Secure development** | Commits, dependencies, builds, releases | CI/CD tests + post-deploy runtime digest + advisory triggers |
| **Data protection** | Data classes, keys, flows, retention change | On-change data-flow review + config/access tests |
| **Vulnerability management** | CVEs/threat intelligence and asset exposure change | Advisory-based prioritization + risk-based scans + retest |
| **Backup/DR** | Scheduled backup jobs; restore ability shifts on key/schema changes | Frequent job health + restore drills and on-change |
| **Incident readiness** | On-call, runbooks, detection/response dependencies change | Staffing review + tabletop + event-driven rehearsals |
| **Vendor assurance** | Periodic reports; services/subprocessors change | Periodic reports + material-event reassessment |
| **Policy/compliance** | Obligations, processes, and controls are revised | Approved review cycle + change/incident triggers |
| **Exception management** | Deadlines and compensating controls expire | Time-driven expiry + condition monitoring + owner review |
| **Remediation follow-up** | Finding state changes; fixes deploy | Milestone monitoring + immediate retest when fix takes effect |

A policy may set **minimum frequencies**, yet **specific risk levels may demand faster cadences** or different methods.

## 6. Continuous, Event-Driven, Scheduled, and Manual Review

### Continuous Streaming

Used when signals can be collected and interpreted with low latency, such as privilege-change audits, log source failures, and runtime health. Drawback: **if a sensor breaks or events stop emitting**, the program may lose visibility unnoticed. Independent missing-source and pipeline-health checks are mandatory.

### Event-Driven / On-Change

Executes or invalidates on events: cloud account creation, network policy edits, new image deployments, key changes, vendor updates. Define **trusted event sources, ordering, replay/idempotency, and actions when events are dropped**. Event-driven checks cannot stand alone without proving event completeness.

### Scheduled / Periodic

Runs inspections on fixed intervals: reconciling asset inventory, quarterly access reviews, restore drills, internal audits. Advantage is predictable budgeting; limitation is **blind windows between runs** and missing short-lived deviations.

### Triggered Human Review

Needed when business risk, legal obligations, critical assumptions, incidents, or risk exception decisions change. An automated scanner output can never substitute for a risk owner's approval.

### Hybrid — The Foundational Approach

Most critical controls should combine:

- **Event-driven** checks for sudden changes.
- **Periodic independent reconciliation** to catch dropped events.
- **Behavioral tests** periodically/on-change to prove control effectiveness.
- **Human risk reviews** on schedule and triggers.
- **Self-assurance** for program quality.

## 7. Dual-Trigger Assessment Loop Design Diagram

```mermaid
flowchart TD
    A["Approved security objective + control baseline"] --> B["Risk, inventory, evidence validity"]
    B --> C["Cadence policy: periodic + event-driven"]
    D["Timer/scheduler"] --> E["Collect & test"]
    F["Change/incident/vendor event"] --> G["Invalidate relevant claims"]
    G --> E
    C --> D
    C --> F
    E --> H{"Evidence complete, fresh, trusted?"}
    H -->|No| I["UNKNOWN / STALE + source-health finding"]
    H -->|Yes| J{"Mandatory acceptance criteria?"}
    J -->|Pass| K["PASS within scope + next trigger"]
    J -->|Fail| L["FAIL + owner/risk escalation"]
    I --> M["Repair evidence path / retest"]
    L --> N["Containment/remediation + retest"]
    M --> E
    N --> E
    K --> O["Monitor change, TTL, inventory"]
    O --> D
    O --> F
```

**Inspection frequency is part of policy**, while **PASS/FAIL/UNKNOWN verdicts** come from evidence quality and criteria; timers are not evidence.

## 8. A Conceptual Formula for Maximum Detection Window

Suppose an organization has a **maximum tolerable exposure window** \(W\) after a control stops working; the time needed after detection to triage/contain is \(R\); and maximum expected collection/evaluation/alerting latency is \(L\). For polling with maximum interval \(T\), the worst case is roughly:

\[
T + L + R \le W.
\]

Yielding an **illustrative design condition**:

\[
T \le W - L - R, \qquad \text{when } W>L+R.
\]

**Hypothetical example:** a privileged-access policy targets gap detection and containment within **30 minutes**; worst-case pipeline and evaluation latency is **4 minutes**; triage and containment need **10 minutes**. Thus \(T \le 16\) minutes. One might choose **polling every 10–15 minutes** plus event-driven auditing; 30 minutes would be too slow because it ignores the remaining latencies.

### Crucial Limitations

- This is **not a NIST/ISO standard formula**, just a rough upper-bound heuristic when checks run periodically and latencies are grounded.
- If \(W-L-R \le 0\), **polling cannot meet the goal**. Reduce latency, use preventive enforcement, synchronous policy gates, or revise the risk decision.
- In reality, latencies follow probability distributions, events drop or fail to emit, schedulers jitter, and certain failures are **undetectable by the test used**. Never treat this inequality as proof of coverage or an absolute guarantee.
- Polling frequency also cannot guarantee detecting violations lasting less than \(T\). Use **audit event capture** or preventive controls if states can change and revert between snapshots.
- Never pick \(W\) arbitrarily to match tool limits: it must align with **business impact, threat model, and risk appetite**.

## 9. Probabilistic Detection Model for Sampling Checks

For large populations, a program may use sampling where appropriate, while understanding its limits.

If each independent sample has probability \(p\) of detecting a specific deviation, the probability of at least one detection after \(n\) independent checks is:

\[
P(\text{at least one detection}) = 1-(1-p)^n.
\]

**Illustrative example:** suppose the failure rate in a stable population is \(p=0.10\), and samples are drawn independently at random with equal representation probability. With \(n=10\):

\[
1-(0.9)^{10} \approx 65.1\%.
\]

With \(n=20\), the probability is about **87.8%**.

### Do Not Misinterpret

- This formula rests on **assumptions of independence, constant probability, and test ability to detect the defect in the sample**. Those assumptions often **fail** with shared dependencies, correlated failures, stratified populations, or failing sensors.
- This is **not the probability that the system is safe**, nor does it turn 20 samples into full-population coverage.
- If a control is mandatory across **every asset**, sampling supports detection/auditing only and does not prove full-population PASS.
- When risk is high or failure modes are unpredictable, use a census for machine-readable checks and targeted behavioral tests.
- For sampling without replacement from finite populations, adjust the probability model rather than applying this formula mechanically.

**Sampling is a decision about evidence depth**, not a way to make unassessed assets vanish.

## 10. Faster Change Makes Snapshots Age Quicker

**Change rate** is a key variable when choosing cadence:

- Hourly production releases: require post-deploy checks and on-change policy gates.
- Daily IAM group membership changes: require event logs and periodic effective-permission checks.
- Quarterly data catalog updates: require periodic reviews and triggers when new features handle data.
- Semi-annual DR architecture changes: does not mean checking only twice a year; backup validity and dependency health can still change daily.

A rough estimate: assuming claim-relevant changes occur as a Poisson process at rate \(\lambda\), the probability of **zero changes** within interval \(T\) is:

\[
P(N(T)=0) = e^{-\lambda T}.
\]

At an expected \(2\) changes/day, the probability of no changes in 12 hours is roughly \(e^{-1}\approx 36.8\%\). However, this model **does not capture whether a change breaks the control**, and Poisson assumptions fit only certain environments.

The **purpose** is illustrating why snapshot evidence loses representativeness rapidly in dynamic systems—**not** using deployment frequency as an automated formula for risk tiers. Event-driven invalidation beats infinitely multiplying scan frequencies.

## 11. Frequency and Evidence Freshness Are Distinct

To evaluate a claim at time \(t\), evidence must satisfy:

\[
\operatorname{usable}(e,t)
=
\operatorname{scopeMatch}(e)
\land \operatorname{trusted}(e)
\land \operatorname{fresh}(e,t)
\land \neg\operatorname{invalidated}(e,t).
\]

A sample policy might set `maxAge=24h` for runtime config evidence. Yet if an IAM grant event occurs 20 minutes later, the old snapshot may **already be invalidated**, even though 24 hours have not elapsed.

### Timestamps to Record

| Field | Meaning |
| --- | --- |
| `event_time` | When the event occurred at source |
| `observed_at` | When the test/snapshot actually observed state |
| `collected_at` | When the collector fetched/received evidence |
| `ingested_at` | When the pipeline wrote to storage |
| `evaluated_at` | When rules/reviewers produced the verdict |
| `valid_until` | Policy freshness window, absent early invalidation |
| `invalidated_at` | When a change made the prior conclusion non-representative |
| `next_due_at` | Next scheduled inspection/evaluation |
| `reviewed_at` | When a reviewer approved the conclusion where required |

**Retention** requires keeping evidence for months or years under applicable obligations, yet long retention **does not extend the validity of a PASS verdict**.

## 12. Mapping Assessment Cadence to Risk Levels

An organization may establish a **baseline cadence matrix** as follows. The table is **illustrative only**; actual figures must be approved per BIA, risk appetite, threat model, and real obligations.

| Risk Level | Monitoring / Event Triggers | Illustrative Periodic Check | Human Review |
| --- | --- | --- | --- |
| **Critical** | Near-real-time for collectible events, plus preventive gates | Runtime/config checks multiple times/day or shorter per \(W\) | Event-driven and short-cycle reviews |
| **High** | On change + health checks with alert routing | Daily to weekly depending on control | Weekly or on material triggers |
| **Moderate** | Key triggers and coverage checks | Weekly to monthly | Monthly/quarterly per risk |
| **Low** | On material change, self-health signals | Monthly/quarterly per scope | Per approved schedule |

**Do not interpret this table as an SLA or legal obligation.** For instance, Critical access should not rely solely on "scanning multiple times/day" if exposure tolerance is measured in minutes; privilege-grant controls and near-immediate event detection are needed. A Critical restore drill cannot run every minute; multiple compensating evidence layers are needed between drills.

## 13. Designing Cadence Across Cost Tiers

Most assurance programs span checks with **widely varying costs and impacts**:

| Tier | Examples | Appropriate Cadence | Limitations |
| --- | --- | --- | --- |
| **Cheap passive telemetry** | IAM audit events, collector health, queue lag | Streaming or very frequent | Sources can drop or change semantics |
| **Cheap read-only state** | IaC/runtime diffs, cert expiry, cloud org inventory | On change + scheduled reconciliation | API quotas, account coverage |
| **Moderate behavioral canary** | Source-to-SIEM alerts, authz deny, synthetic transactions | On change and short risk-based interval | Canaries must be safe without side effects |
| **Expensive deep tests** | Full pentests, chaos exercises, restore drills | On major changes and approved intervals | System/team impact, bounded scope |
| **Human governance reviews** | Privileged access attestation, exception approvals, vendor assurance | Risk-based periodic + triggers | Does not replace technical testing |

Coordinate across tiers: **avoid running intrusive tests too frequently when lightweight monitors exist**, yet never replace deep tests with an "error-free" dashboard. Certain tests require **authorization, isolated environments, and rollback runbooks**.

## 14. Cadence Patterns for IAM and Privileged Access

### Signal Separation

| Check | Principle-Based Trigger / Cadence | Verification Conditions |
| --- | --- | --- |
| IAM grant/revoke events | Event-driven, monitored audit source | Has actor, target, timestamp, approval, and ingestion |
| Effective permission baseline | Risk-based and after material IAM changes | Inspect all role/group/federation grants, not IaC alone |
| Privileged sessions | Monitor session duration/TTL and break-glass events | Bypass paths, lingering privileges post-revocation |
| Joiner/mover/leaver | On HR/IdP change + scheduled reconciliation | Actual identities deprovisioned as decided |
| Access reviews | Cadence by sensitivity, policy, and obligations | Authorized reviewers, complete scope |
| Negative privilege tests | On policy change and high-risk periodic schedule | Unauthorized principals denied in test accounts |
| Service-account ownership | On team/service changes and periodically | No unmanaged orphan identities remain |

**Common mistake:** reviewing permissions quarterly while ignoring mid-quarter grants; a short-lived privilege can appear and vanish between snapshots.

### Session Caveat

Modifying a current role may not revoke permissions inside **existing tokens/sessions**. Review timing must account for **token TTL, revocation behavior, and permission propagation**, especially for high-impact access.

## 15. Cadence Patterns for Cloud Configuration and Network Controls

A cloud organization can spin up accounts, VPCs, storage, and namespaces automatically.

**Multi-layered cadence design:**

1. **On asset creation:** onboard security baseline, owner, logging, least privilege, backup applicability.
2. **On config/policy change:** check drift, public access, sensitive rules, and IAM/network reachability.
3. **On schedule:** reconcile authoritative organization inventory with CMDB, CSPM, SIEM, and runtime.
4. **On release/feature:** verify actual data flows and new Internet exposure.
5. **Post-incident / exception expiry:** verify backdoors/manual compensating changes are revoked.
6. **Per assurance review cycle:** independent sampling and evaluation of rule false negatives.

A CSPM tool reporting `100% of monitored resources compliant` does not prove **all resources in the authoritative inventory are monitored**. Faster scans cannot fix a broken denominator.

### Scenario

If a production bucket is found publicly readable, do not simply schedule more frequent scans. Examine **configuration root cause, policy-as-code, runtime gates, bypass paths, look-across all buckets, and negative tests**.

## 16. Cadence Patterns for Logging and Detection Engineering

**Logging/detection** requires checking the quality of **every link in the chain**, not just event volume.

| Layer | Check | Design Cadence |
| --- | --- | --- |
| Source availability | Required event types, config, read permissions | Health streaming, on change, periodic reconcile |
| Delivery/ingestion | Queue lag, failed deliveries, source-to-sink | Per risk latency and safe canaries |
| Parser/schema semantics | Field mapping, actor/target/resource completeness | On parser/provider version change + periodic regression |
| Detection analytics | Executable rules, scenario match, suppressions | On rule change + periodic canary |
| Alert routing | Alert reaches right owner/on-call and acknowledged | In end-to-end tests and when routes/teams change |
| Retention/retrieval | Data retrievable per baseline | Per retention/config changes and evidence retrieval drills |
| Missing-source | Account/host stops sending events | Reconcile expected vs. observed and alert on loss |
| Telemetry coverage | Required asset/event types all in scope | On new assets and full inventory reconciliation |

For example, a cloud audit source changes field `targetRole`: ingestion metrics may stay green while IAM trust-update detection silently stops firing. Trigger on **schema changes** and run end-to-end analytic tests, rather than merely increasing ingestion sampling.

### Latency and Time Windows

Break detection latency into **event generation → collection → normalization → rule → routing → acknowledgment**; never use `alert_created_at - ingested_at` when SLAs measure from **event_time**. When source clocks skew, assessments must state uncertainty rather than reporting false precision.

## 17. Cadence Patterns for Secure SDLC and Vulnerability Assurance

### Secure Development

- **Every PR** (by type/risk): reviews, SAST, secret scanning, dependency/license policies as justified.
- **Every build/release:** artifact provenance, image digests, SBOM/vulnerability policies, CI/CD permission checks.
- **Post-deployment:** runtime digest/config readback, authorization negative tests, and monitoring.
- **On new advisories:** re-evaluate the *exact* running images/dependencies/runtimes without waiting for a new build.
- **On pipeline/runner changes:** review permissions, secrets, build provenance, and test integrity.
- **Periodically:** check non-standard repositories/runners and false-negative gaps.

### Vulnerability Management

Scan frequency must weigh:

1. **Asset volatility** and exposure duration.
2. **Scanner coverage**: are agents present on running hosts/container images?
3. **Exploit context**: evidence of active exploitation/exploit availability, actual exposure.
4. **Patch cycle** and ability to reboot/rollback safely.
5. **Retest** after mitigation/patching prior to VERIFIED closure.
6. **Blind spots**: off-scan servers, agentless assets, code logic flaws, vendor dependencies.

A **CVSS score alone** does not dictate scan cadence or remediation SLAs; assess risk using environment and exploitability context.

## 18. Cadence Patterns for Data Protection, Encryption, and Privacy Assurance

Certain controls must be checked along **data-processing paths** and after every change:

| Event / Check Type | Objective | Reasonable Cadence |
| --- | --- | --- |
| Data classification update | Security obligations and controls applied to new data | When data categories/scope change |
| New data flow/vendor/subprocessor | Rights, purpose, region, and contracts | Pre-deployment review and on material change |
| Encryption configuration | At-rest/in-transit coverage and actual key policies | On key/config change + scheduled readback |
| Key rotation/expiry | Key permissions/lifecycle, recovery dependencies | Per lifecycle policy + event-driven |
| Sensitive access | Effective IAM/DB permissions, RLS | On grant/release and per risk |
| Retention/deletion | Policy reconciled against data stores and delete jobs | Per ops cycle and lifecycle events |
| Privacy obligations | Applicability/assessments/contractual terms | On processing purpose/legal changes + periodically |
| Backup copy protections | Data stored with right versions/regions/retention | On backup/KMS/DR changes |

An "encryption enabled" flag reveals nothing about **key usage permissions, legacy data copies, data emitted to logs, or third-party processing**. Frequency must cover **relevant claims**, not just easy-to-read API flags.

### Legal Obligations

Specific laws or contracts may dictate review cycles, retention windows, or reporting deadlines. **Legal/Compliance must confirm applicability and obligation versions**; never assume every service in Vietnam or the EU shares identical review cycles.

## 19. Cadence Patterns for BCP, DR, and Recovery Assurance

**Daily successful backups** do not prove a service can recover safely within RTO/RPO.

### Multi-Layer Verification

| Layer | Capability | Cadence |
| --- | --- | --- |
| Job health | Backup creation, errors, encryption, object integrity | Every backup cycle |
| Recoverability indicators | Backup access, key/replication status, restore point availability | On change and schedule |
| Controlled restore | Restore data/workload in a safe environment | Per approved schedule, after material changes |
| Integrity reconciliation | DB/queue consistency, idempotency, business invariants | During restore exercises |
| Security gates | IAM/TLS/logging/detection in DR | During restore/DR drills and dependency changes |
| End-to-end RTO/RPO | From impact start to business/security acceptance | Per BIA and scenario-based drills |
| Manual fallback | Business procedures when immediate recovery fails | Tabletop/runbook exercises per risk |

### Immediate Re-Testing Triggers

- KMS key changes or DR decryption permissions change.
- Database schema/transaction models change.
- Network isolation, DNS, failover paths, or identity dependencies change.
- Regions/infrastructure expand or data volume exceeds capacity assumptions.
- Restore drill FAILS, backups go missing, or corruption is detected.
- Business criticality and BIA targets change.

**Never measure a restore drill only from command start to VM boot** if business RTO runs from disruption to acceptable service level. Deep tests can run less frequently, provided **dependency changes and backup health are monitored continuously between cycles**.

## 20. Cadence Patterns for Third-Party Assurance and Governance

Vendors do not always publish daily evidence. Therefore, **combine periodic schedules with event-driven reassessment**:

- Track SOC/ISO/report periods, scope, and exceptions; expiration is not the sole factor.
- Verify **Complementary User Entity Controls (CUECs)** in shared-responsibility models.
- Monitor changes: new subprocessors, data regions, product features, security incidents, service discontinuation.
- Periodically review risk concentration, exit plans, contracts/DPAs, and audit rights.
- Check customer-side controls (IAM, configs, SIEM, backups, data access) on their own cadence.
- Renewing vendor exceptions requires fresh evidence, scope, risk owner, expiry, and remediation plans.

If a **vendor certificate is still valid while service scope changed**, prior claims may still lose validity. Conversely, avoid demanding a full daily vendor audit just to keep a "continuous" dashboard; track material changes and gather appropriate evidence.

## 21. Ten-Step Process for Defining Frequency

An assurance program should standardize a **cadence decision process**, rather than letting each tool owner configure intervals arbitrarily.

| Step | Activity | Output Artifact |
| --- | --- | --- |
| **1** | Select business/security objectives and risk-critical services | BIA, threat context, risk tiers |
| **2** | Define claims, controls, and **applicable population** | Claim IDs, control baselines, asset inventory |
| **3** | Analyze failure modes, change rates, impact, and detectability | Risk-to-cadence rationale |
| **4** | Define required time-to-detect / time-to-respond | Detection/exposure tolerance, latency budget |
| **5** | Choose mix of streaming, event, periodic, drills, and human reviews | Draft cadence matrix |
| **6** | Define evidence TTL, invalidation triggers, and failure handling | Evidence validity policy |
| **7** | Review operational safety, test permissions, quotas, and remediation capacity | Feasibility/impact analysis |
| **8** | Approve, version policy, and assign owners/reviewers | Approved cadence policy |
| **9** | Test using event injection, skipped jobs, and negative fixtures | Test results, monitoring evidence |
| **10** | Measure coverage, misses, incident learnings, and update cadence | Review decisions, improvements, next version |

A key point is **testing the assessment mechanism itself**. If a scheduled job fails to run while the dashboard stays PASS, paper frequencies provide no security assurance.

### Approved Outputs Required

For each claim/control/population tuple, the program should document:

- Baseline version and **what passing means**.
- Risk rationale with source assumptions.
- Signal types: configuration, behavioral tests, audit events, independent reviews.
- Complementary **event triggers and periodic schedules**.
- **Max age** of evidence and immediate invalidation conditions.
- Tolerable detection delay, retry policy, and escalation conditions.
- Operational owner, reviewer, and risk acceptance authority for deviations.
- Actions on PASS/FAIL/UNKNOWN/STALE and retest workflows.
- **Cost/impact** estimates, test environments, and safe runbooks.
- Next cadence review date and mid-cycle policy-change rules.

## 22. Decision Framework: What Frequency Is Enough?

Start from the **consequences when an assurance conclusion stops holding**, then design detection paths:

1. **What can fail?** Privilege escalation, public data access, log loss, key unavailability?
2. **How quickly can it matter?** In minutes, hours, days, or only during specific events?
3. **What signal catches it?** Auth events, runtime APIs, canaries, reconciliation, human reviews?
4. **What can hide it?** Missing inventory, parser mismatches, source outages, provider schema changes?
5. **What is the safe action?** Alert, investigate, block new operations, rollback, isolate, escalate?
6. **What does the organization actually tolerate?** Grounded in BIA/risk appetite and legal constraints.
7. **Can the chosen cadence prove enough?** Are there positive/negative/missing-source tests or just state checks?
8. **How will exceptions be governed?** Authority, scope, expiry, compensating controls.

### Example Decision Flow

A critical IAM rule has a short exposure tolerance. Running quarterly access reviews alone **cannot detect unauthorized privilege grants occurring right after a review**. Better design:

- **Preventive:** policies restricting privileges and requiring pre-grant approval.
- **Event-driven:** audit IAM grants/revocations immediately on occurrence.
- **Detection:** alert on anomalies and missing audit sources within measured latency.
- **Periodic:** reconcile effective permissions, group inheritance, and inventories.
- **Human:** review privileges on approved cycles; post-review emergency/break-glass uses.
- **Independent:** periodically verify rules/negative tests and audit evidence.

**Multiple layers do not mean piling on unlimited costs**: preventive gates are cheaper and stronger than post-violation detection in many scenarios.

## 23. Example Complete Cadence Matrix for a Hypothetical SaaS

The table below is a **classroom model**, not a universal requirement or default recommendation for every enterprise. Real cadences must be approved per criticality, cost, obligations, and measured evidence.

| Control / Claim | Event-Driven / Immediate | Illustrative Scheduled Baseline | Deep Review / Test | Rationale |
| --- | --- | --- | --- | --- |
| Privileged IAM | Grant/revoke, trust/group change | Daily effective permission diff | Negative test after policy change; policy-based access review | Short-lived access paths |
| Cloud account coverage | New account/subscription event | Daily org–CMDB–SIEM reconciliation | Quarterly independent sample | Prevent inventory omissions |
| Public storage access | Policy/bucket/data-class change | Daily runtime readback | On-change negative access tests | Internet exposure |
| SIEM audit sources | Ingestion loss/permission change | Source inventory/health checked multiple times/day | Daily source-to-alert canary and on parser/rule changes | Prevent blind spots |
| CI/CD artifact integrity | PR/build/release/deploy events | Periodic runtime image reconciliation | Risk-based supply-chain control review | Pin digests; avoid scan/runtime mismatch |
| Vulnerability exposure | Exploit/advisory/asset change | Risk-based authenticated scans | Pentest/abuse cases per threat model | New CVEs arrive off-cycle |
| Data flows/privacy | New feature/vendor/subprocessor | Periodic data-flow catalog review | Privacy/legal assessment on material changes | Obligation scope shifts |
| Encryption/key lifecycle | Key policy/rotation/storage change | Risk-based key/config compliance review | Restore/key availability tests on change | Data protection and DR |
| Backup jobs | Every backup run/event | Daily health trends | Restore drills per BIA and on KMS/schema changes | Job success is not restore |
| DR recovery outcomes | Topology/region/KMS change | Scheduled dependency monitoring | Approved end-to-end DR exercises | Measure business RTO/RPO |
| Vendor assurance | Incidents, contract/subprocessor/service changes | Monthly report expiry and risk status | Risk-based in-depth reassessment | External evidence rarely real-time |
| Exceptions | Expiry and condition failures | Multiple checks per period on active exceptions | Renewal with fresh risk assessment | No silent auto-renewals |
| Remediation | Finding/update/implementation | Risk-based overdue and owner dashboards | Immediate retest after fix; look-across | Verified closure differs from code merge |

**This table does not mean "every detection canary must run daily."** For certain Critical scenarios, daily tests are still too slow; for intrusive scenarios, daily runs may be unsafe. Tailor specifically to each control and response capability.

## 24. Cadence for Compensating Controls and Exceptions

When a control cannot meet baseline and a **conditional exception** is approved, the program must define **how often compensating controls are verified**.

For example, permitting a legacy application to run for 14 days with network isolation and privileged monitoring:

- **Continuous/on-change:** monitor network routes, firewall grants, identity access, and log source health.
- **Scheduled:** runtime readback of network restrictions and effective permissions within short windows.
- **Review checkpoint:** risk owner checks milestones, incidents, scope, and threat assumptions.
- **Expiry:** evaluate at `expires_at`; require a **freshly approved** renewal rather than auto-extending.
- **Retest:** once the application upgrades, test the primary control; only then close the finding per authority.
- **Failure of compensation:** if monitoring loses its source or network isolation breaks, **re-evaluate immediately**, even before expiry.

Exception review cadence differs from **remediation deadlines**. An ACTIVE exception does not turn control FAIL into PASS and cannot waive mandatory legal/contractual obligations.

## 25. Schedules, Timezones, and Milestone Consistency

Schedulers are technical tools, yet **time definitions** belong to governance.

### Fields to Define

- `schedule_expression`, `timezone`, and DST policy.
- `last_scheduled_at`: when a check **should have** run.
- `last_started_at` and `last_completed_at`: did it actually run and finish?
- `observed_at`: when asset state was recorded.
- `evaluated_at`: when the verdict was computed.
- `next_due_at` and `max_lateness`: maximum delay before raising a finding.
- `valid_until`: evidence freshness TTL, absent invalidation.
- `retry_count` and `last_error`: distinguish test errors from control FAIL.
- `source_event_time` and `ingested_at`: compute lag for late-arriving events.
- `reviewer_decision_at`: when conclusions were approved where required.

### Boundary Rules and Idempotency

- Store UTC or offset-aware timestamps; display local timezones for operators.
- Event-driven triggers can fire duplicates; **re-runs must be idempotent** or deduplicated.
- A late-running job must never overwrite `completed_at` with `scheduled_at` to erase lag traces.
- If the scheduler skips an interval, generate **MISSED** or equivalent—never treat "no result" as PASS.
- DST transitions (repeated/skipped hours) must be tested for systems relying on local timezones.
- Latency metrics require **clock skew tolerance** and trusted timestamp sources.
- A review scheduled for month-end must specify **calendar month vs. 30 days**, since the two rules differ.

### Calendar-Based vs. Elapsed-Time Cadence

| Type | Example | Risks |
| --- | --- | --- |
| **Elapsed interval** | Every 24 hours from checkpoint | May drift across local wall-clock hours |
| **Calendar schedule** | 09:00 first business day monthly | Holidays/DST require explicit rules |
| **Event-based** | 15 minutes post-deployment | Dropped events lose triggers |
| **Deadline-based** | 7/3/1 days before exception expiry | Lead time must suffice for decisions |
| **Adaptive** | Tighter cadence after incident/critical change | Must have revert logic and change audits |

## 26. What Is a "Missed Check" and How Should It Be Handled?

Results that **failed to run** must be separated from "ran and found no violations."

| Check Outcome | Meaning | Impact on Claim |
| --- | --- | --- |
| **PASS** | Sufficient scope evidence; test met criteria | Supports claim within window |
| **FAIL** | Evidence shows control failed criteria | Finding, risk/containment per severity |
| **UNKNOWN** | Missing permissions, data, or insufficient tests | Cannot conclude PASS |
| **STALE** | Evidence expired TTL or was invalidated | Requires reassessment |
| **MISSED** | Scheduled run did not execute | Program-health issue and gap |
| **ERROR** | Job/collector/test runner errored | Program-health issue; control outcome undetermined |
| **SKIPPED_AUTHORIZED** | Skipped by valid decision with rationale/scope/expiry | Does not equal PASS |
| **NOT_APPLICABLE** | Rule genuinely out of scope per baseline | Requires justification and reviewer |
| **EXCEPTION** | Risk deviation with valid approval | Does not turn control FAIL into PASS |

### Sample Workflow When a Job Fails to Run

1. Record `job_id`, schedule, error, affected assets, and blind duration.
2. Determine whether an **independent source** still suffices to support the claim.
3. Mark evidence STALE/UNKNOWN per policy if mandatory data is missing.
4. Notify owner/on-call commensurate with risk; open an assurance pipeline finding if needed.
5. Safely restore source/job; run backfill/retest where possible.
6. Record the **historical blind window**; never retroactively mark past windows PASS.
7. Review root cause to prevent recurrence (API permissions, rate limits, scheduler, version mismatch).

**Never replace a missed scan with an old PASS metric** if the old run is no longer representative.

## 27. Sizing Cadence to Operational Capacity and Cost

Setting an unrealistic continuous schedule can make pipelines **fail more often and generate noise**. Check load and handling capacity:

- **API quotas and cost:** querying cloud metadata, vendor APIs, SIEM, and asset inventories has limits.
- **Compute/storage:** data volume, retention, indexing, duplicate event handling.
- **Signal/noise:** high alert volume without owners/on-call is its own failure mode.
- **Business impact:** intrusive scans, chaos/DR drills, load tests can degrade availability.
- **Test isolation:** negative security tests require synthetic accounts/data and approved environments.
- **Dependencies:** KMS, IdP, collectors, and vendor portals have maintenance windows.
- **Staffing:** do SOC, SRE, security assurance, and risk owners have capacity to triage within response windows?
- **False positives/false negatives:** require quality checks to avoid wasting time or missing risk.
- **Regulatory requirements:** inspection intervals may be constrained by confirmed obligations.

### Options When Too Expensive

1. Separate **cheap continuous signals** from **expensive deep validation**.
2. Use **event-driven retests** when risk changes.
3. Segment by **risk criticality** and population cohorts rather than cutting all controls equally.
4. Use safe representative **canaries** to test paths, paired with reconciliation to protect scope.
5. Set **capacity budgets** and measure job completion/latency; add resources if objectives demand it.
6. When objectives cannot be met within current budget/tech, **issue an authorized risk decision** rather than silently widening intervals.

Increasing evaluation intervals **must never be used as the sole fix** for alert fatigue on high-risk systems. Fix detectors and root causes instead.

## 28. RACI: Who Sets Cadence, Who Runs It, and Who Approves Changes?

| Activity | Control Owner | Security Assurance | Platform / SOC | Risk Owner | Business / Compliance |
| --- | --- | --- | --- | --- | --- |
| Define security claims and acceptance criteria | A/R | C | C | C | C |
| Define risk/exposure tolerance | C | C | C | A/R | C |
| Propose cadence/triggers/TTL | R | A/R | R | C | C |
| Confirm legal/contractual obligations when needed | C | C | I | C | A/R within scope |
| Implement collectors/schedulers/tests | C | C | A/R | I | I |
| Monitor job health/missed runs | I | C | A/R | I | I |
| Evaluate control evidence & limitations | C | A/R | R provides data | I | C |
| Approve exceptions/risk acceptance | C | C | C | A/R | C |
| Remediate findings and retest | A (control) | R (review) | R (fix) | I | I |
| Modify cadence policy | C | A/R | C | C | C |
| Independent audit/challenge | C | R supports | C | I | Appropriate independent reviewer |

This is an **illustrative RACI**: real organizations must assign one clear **Accountable** per decision and align roles with governance structure. Teams deploying a Critical-risk change must not unilaterally relax its assessment cadence simply because their system cannot keep up.

### Does Reducing Cadence Require Approval?

**Yes**, if that cadence is a condition of a security baseline, risk treatment, audit plan, or contract. Lowering frequency can create a wider exposure window. Document:

- Rationale for reducing cadence and any threat/risk changes.
- Evidence that preventive/compensating controls remain effective.
- Impact on dependent claims.
- Duration, approval authority, and review schedule.
- Explicit gaps recorded across skipped intervals.

Never interpret "insufficient scanner licenses" as an approved risk exception.

## 29. Evidence Framework for Cadence Decisions

So others can audit **why 15 minutes was chosen over 24 hours**, maintain a **decision record** rather than cron syntax alone.

| Category | Suggested Fields | Usage |
| --- | --- | --- |
| Identity | `cadence_policy_id`, `version` | Preserve decision history |
| Scope | `claim_id`, `control_id`, `assets`, `environment` | Prevent scope over-extrapolation |
| Risk | `risk_tier`, `impact`, `threat_scenarios` | Basis for frequency |
| Constraints | `tolerable_exposure_window`, `latency_budget`, `response_time` | Verify feasibility |
| Methods | `event_triggers`, `periodic_interval`, `deep_test_schedule` | Multi-layer checks |
| Freshness | `evidence_ttl`, `invalidating_events` | When prior conclusions expire |
| Reliability | `missing_source_check`, `retry_policy`, `max_lateness` | Identify blind spots |
| Safety | `test_environment`, `safe_canary`, `rollback_plan` | Prevent unauthorized impact |
| Ownership | `collector_owner`, `reviewer`, `risk_owner` | Clear action ownership |
| Decisions | `approval`, `reviewed_at`, `next_cadence_review_at` | Approvals and expirations |
| Outcomes | `last_check`, `coverage`, `verdict`, `finding_ref` | Prove schedule is operating |

**Editing a YAML/cron file does not prove a check actually ran.** Retain job receipts, collected evidence, evaluator/test versions, and outcomes.

## 30. Metrics for Measuring Cadence Effectiveness

A strong dashboard separates **schedule adherence**, **evidence sufficiency**, **scope coverage**, and **risk detection/remediation**.

| Metric | Definition | Caveat |
| --- | --- | --- |
| **On-time execution rate** | On-time runs / all required scheduled runs | Running does not guarantee test quality |
| **Successful evaluation rate** | Checks yielding valid-method verdicts / runs | UNKNOWN is an evidence verdict, not PASS |
| **Evidence freshness coverage** | Asset–control pairs with valid non-stale evidence / expected | Independent denominator; invalidation overrides TTL |
| **Observed asset coverage** | Assets with telemetry / expected assets | Never use SIEM list as both numerator and denominator |
| **Verified PASS coverage** | Pairs with passing sufficient evidence / expected pairs | Do not omit FAIL/UNKNOWN |
| **Monitoring blind-window duration** | Intervals where evidence source was lost or untrusted | Sometimes only lower/upper bounds are known |
| **Event-to-evaluation lag** | From event occurrence to verdict using event time | Account for late events and clock uncertainty |
| **Change-to-invalidation lag** | Time to detect prior claim is no longer representative | Requires triggers and versioning |
| **Time to detection / response** | Detection and response outcomes per scenario | Distinguish detection latency from remediation |
| **Missed-check aging** | Unexecuted intervals and delay duration | Cannot be erased by unlogged backfills |
| **Retry recovery rate** | Transient errors recovered within limit | High retries can mask unstable sources |
| **Canary reliability** | Positive/negative tests detecting accurately | Canaries can be overly trivial or skipped |
| **Cadence-related recurrence** | Defects persisting between checks found later | Requires incident/postmortem and look-back |
| **Cost per valid assessment** | Cost / outcome with valid evidence and scope | Cheaper is not necessarily more effective |
| **Exception/missed-run debt** | Backlog of cadence exceptions/missed checks | Never lump into "completed" |

### Quantitative Example

A control is scheduled **24 times/day**; 22 start, 20 complete, and 2 error. Absent defined make-up intervals:

- **Execution coverage:** 22/24 = **91.7%**.
- **Successful completion:** 20/24 = **83.3%** if all 20 results genuinely carry valid evidence.
- **Missed runs:** 2; **failed runs:** 2.
- If 3 of the 20 completed runs return **UNKNOWN**, only **17 runs return qualified PASS/FAIL**, not 20 PASS controls.

Compute against **mandatory scheduled intervals**, not just jobs reporting success. Rising retry costs and backlogs must be analyzed rather than hidden by averages.

## 31. Designing Feedback Loops When Cadence Is Insufficient

Cadence must be **updated from evidence** when the program uncovers deviations:

- **Missed detection:** a 20-minute IAM grant escaped hourly polling ⇒ add event auditing or preventive gates.
- **Unknown population:** new cloud account sits outside scanners ⇒ add inventory reconciliation, not just higher scan frequency.
- **Parser false negative:** logs arrive steadily yet rules fail to match ⇒ add semantic canaries and on-schema-change validation.
- **High alert fatigue:** tune detection quality, routing, and ownership; never arbitrarily relax Critical cadence.
- **Restore test gap:** backups succeed yet new keys break restores ⇒ add KMS-change triggers and restore drills.
- **Vendor change:** SOC report remains unexpired while product scope changed ⇒ event-driven reassessment.
- **Resource overload:** tests trigger outages ⇒ tier lightweight vs. deep tests and design safe runbooks.

### Learning Loop Diagram

```mermaid
flowchart LR
    A["Approved cadence & control test plan"] --> B["Scheduled/event-driven execution"]
    B --> C["Verdicts + coverage + missed-run metrics"]
    C --> D["Findings / incidents / reviewer challenge"]
    D --> E["RCA: frequency, sensor, scope, or test?"]
    E --> F["Revised cadence, controls, owners, safety"]
    F --> G["Versioned approval + test"]
    G --> B
```

**Raising frequency is not always the right fix.** If a rule cannot detect a scenario, running it more often still misses it. Fix **test semantics or data sources** first.

## 32. Case Study A: Cloud IAM Reviewed Quarterly Misses Temporary Privileges

### Context

Hypothetical enterprise **NorthwindPay** has a privileged-access baseline requiring every privileged grant to have approval, least-privilege scope, audit logs, and appropriate duration. Assurance only reviews effective permissions on the **first day of each quarter**.

On day 3 post-review, a service principal receives broad privileges to troubleshoot a production failure. The grant lasts 25 minutes before revocation. Snapshots from the previous and next quarters miss it completely, while activity audits show it existed.

### Analysis

| Question | Observation | Design Impact |
| --- | --- | --- |
| Identity denominator | Additional principal and role outside review catalog | Authoritative inventory reconciliation |
| Deviation duration | 25 minutes | Quarterly polling fails on short-lived state |
| Existing check | Effective permissions snapshot | Need event-driven audit and grant-approval validation |
| Valid conclusion | Grant absent in two snapshots | **Cannot conclude grant never existed** |
| Historical review | Event-time activity logs | Investigate actor, duration, actions |
| Preventive fix | Just-in-time privileged access and time-bound approval | Reduce reliance on polling |

### Improved Cadence

1. Capture **grant/revoke/federation events** from monitored cloud/IdP sources.
2. On event, validate approval, scope, actor, and expiry against rules.
3. Retain **daily/weekly effective permission reconciliation** per risk to catch dropped events.
4. Require policy-mandated post-event review for break-glass privileges.
5. Periodically test event delivery, rule semantics, alert routing, and missing-source detection.
6. When audit sources are insufficient, record UNKNOWN for history rather than guaranteeing no unauthorized access occurred.

**Lesson:** even more frequent snapshots can miss short-lived grants; **event capture and preventive gates** are the decisive layers.

## 33. Case Study B: SIEM Shows Green While Missing One Production Account

### Context

A platform has **8 production cloud accounts** in the organization inventory. SIEM receives logs from 7 and the dashboard reads `7/7 sources healthy`. One team proposes increasing health checks from every 15 minutes to every 5 minutes to "guarantee 100%."

### Observation

Among registered SIEM sources, all 7/7 may be healthy; yet **expected population is 8**, making observed coverage **7/8 = 87.5%**. Polling those seven sources faster **will never make the eighth account visible**.

### Proper Design

- **On new account creation:** assign owner, logging baseline, source onboarding, and tests.
- **Scheduled reconciliation:** compare organization inventory against registered SIEM sources.
- **On parser or forwarding change:** semantic canaries and missing-source behavior.
- **Near-real-time health:** monitor collector lag, delivery, and source heartbeats within known scope.
- **Independent review:** assess source-to-alert evidence across sampled accounts, including new ones.
- **Risk response:** accounts lacking sources trigger findings; where appropriate, restrict privileged changes until covered.

### Finding Closure Criteria

Once the eighth account is onboarded, prove **the audit source generates events, transports them, parses accurately, routes detections/alerts properly, allows retrieval per baseline, and alerts on source loss**. Seeing the source name on a dashboard is insufficient.

**Lesson:** measuring faster against the wrong denominator makes assurance **faster, not more accurate**.

## 34. Case Study C: Backups Succeed Yet DR Misses Targets

### Context

A Payment API has a hypothetical BIA with RTO 120 minutes and RPO 15 minutes. Backup jobs run every 10 minutes and daily health checks all PASS. Following a KMS change, a recovery drill takes **145 minutes** until business acceptance; a restore decryption step stalls due to missing DR key permissions.

### Claim-by-Claim Analysis

| Claim | Existing Evidence | Verdict |
| --- | --- | --- |
| Backup jobs run on schedule | Job receipts | May PASS for scheduling |
| Recovery points meet target | Watermarks and consistency checks | Requires methodical RPO verification |
| Independent DR key access | Untested after KMS change | UNKNOWN/FAIL pending test |
| Restore meets RTO | Drill measured 145 min > 120 min | **FAIL** against hypothetical target |
| DR security gates | End-to-end logging/IAM checks not run | UNKNOWN |
| Current DR drill cadence | Periodic per plan, missed KMS trigger | Cadence design gap |

### Cadence Improvements

1. **Every backup job:** verify creation, status, and error sources.
2. **Frequently per risk:** check recovery point validity, key availability, and replication health.
3. **On KMS/DB schema/DR topology changes:** invalidate claims and run restore/dependency verification.
4. **Per exercise plan:** end-to-end restore/failover tests measuring RTO from disruption to business acceptance.
5. **After failure:** remediation and retest to prove recovery holds, with owner/risk decisions while pending.

You cannot "meet RTO" merely by increasing backup job frequency. **Backup frequency, recovery point intervals, and recovery time are distinct requirements.**

## 35. Case Study D: Annual Vendor Audits Miss New Features

### Context

An organization assesses a SaaS vendor annually. The vendor holds a valid SOC report covering service A. Mid-year, the enterprise enables a new AI feature using a **subprocessor** to process customer content.

### Mistake

The risk register still reads "vendor approved through year-end," ignoring scope changes. Some suggest increasing full vendor audits from annual to quarterly. That raises costs yet **still fails to catch a feature turned on today** if the process lacks triggers.

### Proper Design

- **Event-driven feature/subprocessor review** prior to activating new data flows.
- Track DPA/contract updates and customer-side responsibilities.
- Inspect scope, period, exceptions, and **CUECs** of vendor reports.
- Review API/OAuth permissions, tenant configuration, and actual data.
- Reassess after vendor incidents, processing region changes, or security commitment changes.
- Maintain risk-based **periodic vendor reassessments** to catch undisclosed changes.
- If evidence is insufficient or obligations remain undetermined by Legal, record UNKNOWN and hold decisions appropriately.

**Lesson:** periodic and event-driven reviews must complement each other; **no audit period serves as a blank check for out-of-scope changes**.

## 36. Case Study E: Excessive Checks Overload Systems and Cause False Assurance

### Context

A startup deploys 120 scheduled jobs checking configurations every 5 minutes across all environments. Cloud APIs hit rate limits. The job runner retries automatically, many checks time out, yet the dashboard continues displaying the prior run's PASS. SOC receives thousands of duplicate alerts and misses a critical audit-source outage.

### RCA

- Frequency exceeded data-source capacity.
- Lacked tiering of checks by cost and risk.
- Missing **max lateness, backpressure, circuit breakers, scheduling jitter**, or deduplication.
- Missing/timed-out runs failed to invalidate old verdicts.
- No expected vs. actual source coverage reconciliation.
- Alert ownership and on-call capacity did not match volume.

### Improved Design

1. Set **risk-tier priorities** for Critical, High, and Moderate jobs.
2. Use **event-driven checks** for grants/config changes instead of blindly polling all resources.
3. Separate passive health signals from expensive full behavioral tests.
4. Implement **rate-limit budgets, bounded retries, bounded queues, and jitter**.
5. On missed/ERROR runs, mark evidence UNKNOWN/STALE per policy and alert on pipeline health.
6. Use **canaries/negative fixtures** to prove rules can detect FAIL.
7. Build dashboards showing expected populations, evidence validity, failure types, and remediation owners.
8. Retest after cadence adjustments; never equate "fewer jobs" with lower assurance.

**Lesson:** the goal is not running as often as possible, but **producing sufficiently reliable verdicts within risk-tolerable windows**.

## 37. Illustrative YAML: Cadence Policy for an Assurance Program

The schema below is an **educational design**, not a standard configuration for SIEM, GRC, Kubernetes, cloud, or NIST/ISO frameworks. Cadences and figures are valid only upon organizational approval.

```yaml
assuranceCadencePolicy:
  id: SEC-CADENCE-PROD-2026
  version: "1.0.0"
  status: APPROVED
  program: SECURITY_SECURITY_ASSURANCE
  scope:
    environments: [production]
    populationSource: authoritative-cloud-and-service-inventory
    inventoryRevision: "R42"
    includeNewAssetsByDefault: true

  principles:
    onMissingEvidence: UNKNOWN
    onStaleEvidence: REVIEW_REQUIRED
    noAutoRiskAcceptance: true
    noSkippedTestAsPass: true
    preserveHistoricalVerdicts: true
    authorizedChangesOnly: true

  scheduling:
    timezone: UTC
    eventDeduplicationRequired: true
    recordPlannedAndActualRunTimes: true
    retryBudgetDefinedPerControl: true
    alertOnMissedMandatoryChecks: true

  controls:
    - controlId: IAM-PRIV-01
      claim: privileged-grants-authorized-and-observable
      riskTier: critical
      methods:
        - type: event-driven
          triggers:
            - privileged-role-grant
            - privileged-role-revoke
            - federation-trust-change
        - type: periodic-runtime-readback
          illustrativeInterval: "24h"
        - type: behavioral-test
          triggers: [iam-policy-change]
      evidence:
        sources: [cloud-iam, identity-provider, audit-events]
        requireEffectivePermissions: true
        requireApprovalReference: true
        invalidationTriggers:
          - privileged-grant-change
          - loss-of-audit-source
      owners:
        technical: Cloud Platform
        assurance: Security Assurance
        risk: Security Risk

    - controlId: LOG-COV-01
      claim: production-accounts-have-end-to-end-audit
      riskTier: high
      methods:
        - type: event-driven
          triggers: [new-cloud-account, audit-policy-change]
        - type: scheduled-reconciliation
          illustrativeInterval: "24h"
        - type: source-to-alert-canary
          illustrativeInterval: "24h"
          testSafety: approved-synthetic-event-only
      evidence:
        requireIndependentPopulation: true
        requireSourceEventAndAlertReceipt: true
        invalidationTriggers:
          - log-source-loss
          - parser-version-change
          - detection-rule-change
      onUnknown: open-coverage-or-evidence-gap

    - controlId: DR-REC-01
      claim: recovery-meets-approved-rto-rpo
      riskTier: critical
      methods:
        - type: backup-job-health
          triggers: [backup-complete, backup-failed]
        - type: dependency-health
          triggers: [kms-change, schema-change, dr-topology-change]
        - type: controlled-restore-exercise
          scheduleRef: "evidence://cadence/approved-dr-exercise-calendar"
      evidence:
        requireBusinessAcceptance: true
        requireDataConsistency: true
        requireSecurityControlsAfterRestore: true
      onFailedDrill: risk-review-and-remediation-retest

  review:
    owner: Security Assurance Lead
    triggerOnMaterialIncident: true
    scheduledReviewRef: "evidence://cadence/program-review-calendar"
    requireApprovalToReduceCriticalCadence: true
    nextReviewAt: "2027-01-15T09:00:00Z"

  evidenceManagement:
    storeCollectorAndTestVersions: true
    recordSourceAndEvaluationTimestamps: true
    retention: follow-organization-policy
```

`illustrativeInterval: "24h"` is not a safe default for Critical IAM; **event-driven auditing and preventive controls** must still meet dedicated exposure tolerances. `nextReviewAt` and `evidence://` paths are sample placeholders. In real environments, verify test IDs, approvals, sources, and safe execution capability.

## 38. Illustrative JSON: Evidence for a Missed Check

A mature program must retain **failed runs of the assurance activity itself**, not just PASS outcomes.

```json
{
  "assessmentId": "CA-RUN-2026-1128-041",
  "policyId": "SEC-CADENCE-PROD-2026",
  "policyVersion": "1.0.0",
  "service": "payment-platform",
  "environment": "production",
  "controlId": "LOG-COV-01",
  "claimId": "G-PRODUCTION-AUDIT-COVERAGE",
  "inventoryRevision": "R42",
  "scheduledAt": "2026-11-28T08:00:00Z",
  "startedAt": "2026-11-28T08:00:12Z",
  "endedAt": "2026-11-28T08:02:30Z",
  "test": {
    "id": "LOG-SOURCE-RECONCILIATION",
    "version": "2.3.0",
    "executionResult": "ERROR",
    "errorClass": "EVIDENCE_SOURCE_UNAVAILABLE",
    "retryCount": 2
  },
  "scope": {
    "expectedCloudAccounts": 8,
    "observedAuditSources": 7,
    "unassessedAccounts": ["prod-account-08"]
  },
  "evidence": {
    "source": "cloud-organization-inventory-and-siem",
    "observedAt": "2026-11-28T07:59:00Z",
    "reliableForFullScope": false,
    "refs": [
      "evidence://ca-run-041/cloud-inventory",
      "evidence://ca-run-041/source-list",
      "evidence://ca-run-041/job-error"
    ]
  },
  "verdict": {
    "control": "UNKNOWN",
    "reason": "Required evidence inaccessible for one production account",
    "previousPassStillValidForFullScope": false
  },
  "response": {
    "healthFindingId": "ASSURANCE-HEALTH-012",
    "controlCoverageFindingId": "AUDIT-COVERAGE-027",
    "owner": "Security Monitoring",
    "riskOwner": "Cloud Security Risk",
    "retestRequired": true,
    "nextAction": "Restore source access, reconcile inventory, run safe canary"
  }
}
```

This is **illustrative data**: in practice, if an independent source confirms a mandatory account *is not onboarded*, the control coverage verdict may be **FAIL** rather than UNKNOWN. This example preserves **UNKNOWN** because current evidence is insufficient to verify full-scope state while logging the gap for investigation. Never treat `test.executionResult="ERROR"` as proof the system certainly violates the control; separate **assurance pipeline failure** from **control failure**.

## 39. Reporting SQL: Overdue Checks and Stale Evidence

Hypothetical SQL tables: `assurance_schedules`, `assurance_run_history`, `expected_asset_controls`, `latest_control_evaluations`. Purpose is **read-only reporting**, not a migration/schema for production systems.

### 39.1. Overdue Schedules Without Valid Execution

```sql
-- Assumes each schedule stores next_due_at and interval managed by the scheduler.
SELECT
    s.schedule_id,
    s.control_id,
    s.service_id,
    s.risk_tier,
    s.next_due_at,
    s.owner,
    s.max_lateness_minutes
FROM assurance_schedules AS s
WHERE s.enabled = TRUE
  AND CURRENT_TIMESTAMP >
      s.next_due_at
      + make_interval(mins => s.max_lateness_minutes)
ORDER BY s.risk_tier, s.next_due_at;
```

If the scheduler automatically advances `next_due_at` when a job is skipped without logging history, this query will miss skipped runs. Therefore, maintain a **planned-run log or independently derived schedule expectations**, rather than relying solely on the current schedule column.

### 39.2. Finding Missing, Failed, or Stale Check Results

```sql
SELECT
    p.asset_id,
    p.control_id,
    p.service_id,
    p.baseline_version,
    e.verdict,
    e.evaluated_at,
    e.valid_until,
    e.run_status
FROM expected_asset_controls AS p
LEFT JOIN latest_control_evaluations AS e
  ON e.asset_id = p.asset_id
 AND e.control_id = p.control_id
 AND e.baseline_version = p.baseline_version
WHERE p.in_scope = TRUE
  AND (
       e.asset_id IS NULL
       OR e.verdict IN ('UNKNOWN', 'FAIL', 'STALE')
       OR e.run_status IN ('ERROR', 'MISSED')
       OR e.valid_until <= CURRENT_TIMESTAMP
  )
ORDER BY p.service_id, p.control_id, p.asset_id;
```

Ensure `latest_control_evaluations` does not hold duplicate same-key rows that multiply output rows. Records within TTL that have experienced an **invalidating change** must also be revisited; this query does not incorporate event-driven invalidation and **cannot replace an evaluator**.

## 40. Pseudocode for Scheduler and Re-Evaluation with Guardrails

```text
on timer_or_trusted_event(trigger):
    policy = load_approved_cadence_policy(trigger.scope)
    population = authoritative_inventory.resolve(
        policy.scope, policy.baseline_version
    )

    if population is missing_or_incomplete:
        raise_program_health_finding("UNKNOWN_POPULATION")
        mark_affected_claims("UNKNOWN")
        notify_assurance_owner()
        return

    checks = select_required_checks(
        policy, trigger, population,
        risk_tier = risk_assessment_for(population)
    )

    for check in checks:
        schedule_key = stable_id(
            policy.version, check.id, trigger.id, check.scope
        )

        if already_completed(schedule_key):
            continue

        if check.is_intrusive and not approved_safe_window(check):
            record("DEFERRED_WITH_REASON")
            notify_change_and_risk_owners()
            continue

        run = execute_with_rate_limit_and_bounded_retry(check)
        persist_run_metadata(run, schedule_key)

        if run.status in ["SKIPPED", "ERROR", "TIMEOUT", "MISSED"]:
            record_program_health_gap(run)
            mark_dependent_evidence("UNKNOWN_OR_STALE")
            escalate_by_risk(check)
            continue

        evidence = validate_evidence(
            run,
            expected_population = population,
            provenance = run.source,
            time_window = check.evidence_window,
            invalidating_changes = recent_trusted_events()
        )

        if evidence.is_incomplete_or_stale:
            mark_affected_claims("UNKNOWN_OR_STALE")
            request_new_evidence()
            continue

        verdict = evaluate_acceptance_criteria(check, evidence)
        preserve_versioned_verdict(verdict, evidence)

        if verdict == "FAIL":
            open_or_update_finding(check, evidence)
            request_authorized_risk_based_response()
        else:
            update_claim_with_scope_and_limitations()

    schedule_next_periodic_reconciliation()
    require_human_approval_for_material_risk_decisions()
```

This is **pseudocode**, not a directly runnable tool. Real systems require concurrency logic, retry/backoff, event replay, audit logs, source authenticity, signed policies, stable IDs, privacy controls, and safe failure modes. Never automate rollbacks, key deletion, or production shutdowns without proper authority and tested runbooks.

## 41. Test Suite for the Cadence Policy Itself

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **FREQ-T01** | New asset appears between scans | Event trigger / inventory reconciliation expands denominator |
| **FREQ-T02** | IAM grant lasts 10 minutes then revokes | Event audit detects it even though snapshot misses |
| **FREQ-T03** | Event stream loses source | Missing-source health and UNKNOWN/STALE per policy |
| **FREQ-T04** | Scheduled job exceeds max lateness | MISSED/overdue and escalation; never old PASS |
| **FREQ-T05** | Check times out | ERROR/UNKNOWN, bounded retries, and owner |
| **FREQ-T06** | Scheduler duplicates event | Idempotent result; no duplicate findings |
| **FREQ-T07** | Repeated API rate limits | Backoff, alerts, and explicit scope gaps |
| **FREQ-T08** | Parser schema changes post-release | Regression canary and rule re-evaluation |
| **FREQ-T09** | Account missing from SIEM | Independent inventory reconciliation catches it |
| **FREQ-T10** | Evidence TTL unexpired yet new IAM grant occurs | Early invalidation |
| **FREQ-T11** | Evidence expires with no change event | STALE; requires fresh collection |
| **FREQ-T12** | Exception reaches `expires_at` | Expires; no automatic renewal |
| **FREQ-T13** | Rollback restores previously unsafe policy | Triggers review / reopens finding |
| **FREQ-T14** | DR KMS changes while backup jobs still PASS | Forces restore/dependency reassessment |
| **FREQ-T15** | Vendor adds new subprocessor | Event-driven review; do not wait for annual audit |
| **FREQ-T16** | Read-only checks run too often and hit quotas | Capacity guardrail; timeouts never treated as PASS |
| **FREQ-T17** | Intrusive DR test outside approved window | Deferred/escalated; never runs destructively |
| **FREQ-T18** | Source clock skews by 3 minutes | Timestamp uncertainty and accurate latency evaluation |
| **FREQ-T19** | Local-time DST schedule hits repeated/skipped hour | Proper UTC/calendar semantics per policy |
| **FREQ-T20** | Automated score reports 100% while expected assets exceed observed | Dashboard records missing population |
| **FREQ-T21** | Risk tier rises due to exploited vulnerability | Cadence reassessed and approved |
| **FREQ-T22** | Risk owner wants to lower cadence without review | Policy cannot be silently altered |
| **FREQ-T23** | Intentional negative fixture FAILS | Evaluator must report FAIL |
| **FREQ-T24** | Alert route has no recipient | Program-health finding and escalation |
| **FREQ-T25** | Fix deployed yet un-retested | Finding stays OPEN/PENDING_VERIFICATION |
| **FREQ-T26** | Interval fails then make-up run passes | Retain missed/ERROR history; new evidence supports new time only |
| **FREQ-T27** | Two sources share one failing IdP | Do not mistake for two independent sources |
| **FREQ-T28** | Evidence arrives from wrong region | Never conclude PASS for wrong scope |
| **FREQ-T29** | New contract obligation demands shorter review cycle | Policy updated per confirmed applicability |
| **FREQ-T30** | Deep test PASSED yet new release invalidates assumption | Appropriate re-evaluation and retest |

### How to Practice

1. Use **simulated environments/test fixtures** with authorized data and accounts; never intentionally cause production outages.
2. Pin policy versions, inventories, and expected outcomes per test.
3. Simulate clocks/events, missing sources, retries, partial rollouts, and scope changes.
4. Inspect scheduler run histories, evidence timestamps, and control verdicts.
5. Prove **FAIL/UNKNOWN/STALE/MISSED are never automatically collapsed into PASS**.
6. Verify notifications, owners, escalations, and rollback runbooks within safe limits.
7. Retain evidence and open workflow findings if policy fails to operate.
8. Retest after fixes, version the logic, and measure effectiveness after a period.

## 42. Common Mistakes When Defining Frequency

1. **One schedule for all controls** despite differing risks and failure modes.
2. **Simply copying "monthly" from a tool** without risk rationale.
3. **Equating streaming logs with continuous assurance** without checking parser semantics.
4. **Increasing scan frequency on a flawed denominator** and imagining coverage improved.
5. **Lacking an authoritative inventory**, letting un-onboarded assets vanish.
6. **Omitting post-change checks**, waiting only for periodic jobs.
7. **Lacking event-loss reconciliation**, letting event-driven checks silently miss events.
8. **Using freshness TTL without on-change invalidation**.
9. **Treating scheduled job success as control PASS**.
10. **Treating skipped/ERROR/missing-source runs as zero defects**.
11. **Not logging planned schedules**, letting schedulers erase missed runs.
12. **Not measuring lag from event time**, understating latency artificially.
13. **Forgetting clock skew/DST/timezones**, breaking expiries and SLAs.
14. **Picking scan cadence from CVSS alone**, ignoring environment/threat exposure.
15. **Measuring pass rate only over observed populations**, omitting unknown populations.
16. **Conflating control validity with evidence retention**.
17. **Lacking owners/escalations**, so alerts never drive action.
18. **Overloading APIs/runners**, causing collection failures and false assurance.
19. **Running intrusive tests without safe runbooks**, creating larger risks.
20. **Not testing backup restores**, confusing backup schedules with RTO.
21. **Ignoring vendor/data changes**, letting unexpired SOC reports mask scope drift.
22. **Silently extending cadence exceptions**, without re-approving risk.
23. **Failing to react to active exploitation**, sticking to old Moderate schedules.
24. **Conflating assurance review cadence with remediation SLA**, misreading deadlines.
25. **Never testing rules with negative fixtures**, so scripts always PASS.
26. **Assuming 100% automated checks equals high maturity**, despite missing key tests.
27. **Not preserving evidence provenance**, leaving auditors unable to trace why PASS occurred.
28. **Failing to protect sensitive data in evidence stores**, increasing program-induced risk.
29. **Omitting historical blind spots**, treating today's fix as proof of yesterday.
30. **Failing to feed incident/audit results back into cadence**, repeating blind spots across cycles.

## 43. Exercises and Self-Assessment Questions

1. Define "assessment frequency" and distinguish it from evidence retention, monitoring latency, and remediation SLA.
2. A production IAM service is reviewed every 90 days, yet privileges can be granted/revoked within 20 minutes. Propose a multi-layered cadence architecture.
3. Explain why event-driven checks alone are insufficient when events can be dropped.
4. Build a cadence matrix for IAM, logging, CI/CD, backup/DR, and vendor assurance in a hypothetical payment system.
5. Given \(W=30\) minutes, \(L=4\) minutes, and \(R=10\) minutes, compute the upper bound \(T\) and state two reasons the model may fail in practice.
6. If \(W=10\) minutes while \(L+R=15\) minutes, what positive polling interval satisfies the formula? What must change?
7. Apply \(1-(1-p)^n\) with \(p=0.1\), \(n=10\) and explain limits of the independence assumption.
8. Explain why scanning 20 times/day across 7/8 cloud accounts does not prove the entire system is monitored.
9. Distinguish periodic, on-change, event-driven, and deep exercises with four examples.
10. Design a trigger for onboarding a new subprocessor handling customer data.
11. A SIEM source reports `up=1`, yet the parser drops a key field. Must you fix test type, cadence, or both?
12. A claim PASSes at 09:00; at 09:15 an IAM grant occurs. `valid_until=tomorrow`. Should the old PASS still be used?
13. A check scheduled for 08:00 did not run; the 09:00 run PASSes. May missed-run history be deleted?
14. Design a simple state machine with PASS/FAIL/UNKNOWN/STALE/MISSED for a control.
15. A vendor's SOC report is unexpired yet service scope changed. What review cadence catches this properly?
16. A DR plan backs up every 15 minutes yet has not been rehearsed after a KMS change. Which claims can PASS and which are UNKNOWN?
17. Propose schedules and triggers for encryption keys by criticality, accounting for data recovery and DR permissions.
18. Write a RACI for changing a High control's cadence when ops complains about API costs.
19. List five mandatory timestamp fields needed to audit a scheduled assurance run.
20. A daily local-time schedule hits DST. How do you ensure no missed or unwanted duplicate runs?
21. When should intrusive tests **not** run automatically? Who holds decision authority?
22. Write a YAML cadence policy for IAM-PRIV-01, LOG-COV-01, and DR-REC-01.
23. Write JSON describing an UNKNOWN result because a collector lacked query permissions for an account.
24. Design SQL detecting stale control evidence using `valid_until` and scope rules.
25. Why cannot SIEM's own inventory be the sole source for scoring SIEM coverage?
26. A program schedules 24 runs/day; 22 start and 20 finish. Compute execution coverage and successful completion rate per the lesson example.
27. Design a dashboard separating on-time execution, verified PASS coverage, missed runs, and historical blind windows.
28. A negative API authorization test was just added to CI/CD. How should pre-commit, release, and runtime cadences coordinate?
29. A vulnerability has active exploits while scanners lack signatures. Is increasing scan frequency enough?
30. Propose a way to balance scan cost and risk across 5,000 ephemeral workloads constantly created and destroyed.
31. An IAM permission change exists only in runtime, not in IaC. Which check detects it, and what evidence must be kept?
32. After an emergency hotfix, which post-change checks and retest milestones are required?
33. Design a control preventing risk exceptions from auto-renewing when `expires_at` arrives.
34. An incident shows alerts arrived 45 minutes late while the risk owner tolerates 10 minutes. Identify factors to fix beyond scan cadence.
35. Why are zero alerts over 30 days insufficient evidence that a detection control PASSes?
36. Design a mechanism evaluating changes that invalidate evidence prior to `maxAge`.
37. Propose three checks to detect a "false green" assurance pipeline.
38. A data flow promotes from test to production. Which triggers alter compliance/privacy assurance scope?
39. Write a test case where a cloud account is created yet the event drops; scheduled reconciliation must catch it.
40. Write pseudocode handling bounded retries and separating source ERROR from control FAIL.
41. Explain how to preserve lineage of cadence policy changes so auditors can inspect past decisions.
42. A team hits 99% job completion while 20% of expected assets lack evidence. Which report should take priority?
43. A batch job runs only on weekends; what observation window and checks prevent closing PCR prematurely?
44. Design a minimal assurance program with 3 Critical claims, tight budget, and two security engineers.
45. Using the five case studies, pick one failure mode and plan **RCA → revise cadence/test → retest → measure post-change effectiveness**.

**Criteria for a strong answer:** articulate **security objective → risk and exposure tolerance → claim/control/population → verification method → event + periodic cadence → freshness/latency/safety → evidence provenance → PASS/FAIL/UNKNOWN → owner/risk decision → remediation/retest → cadence review**. Never simply propose "daily" without proving why it meets the risk.

## 44. References and Application Notes

- **NIST SP 800-137 — Information Security Continuous Monitoring:** reference for continuous security monitoring strategy, ongoing measurement, and risk-based decisions; never pull a fixed frequency number from the document title.
- **NIST SP 800-53 and NIST SP 800-53A:** security/privacy control catalog and examine/interview/test procedures; check **requirements, parameters, version, and scope** before citing cadences.
- **NIST SP 800-37 — Risk Management Framework:** assessment lifecycle, authorization, and continuous monitoring.
- **NIST SP 800-30 — Guide for Conducting Risk Assessments:** basis for evaluating impact, likelihood, and uncertainty to choose fitting cadences.
- **NIST SP 800-55 — Performance Measurement Guide for Information Security:** reference for measurement design; check current editions when applying in practice.
- **NIST Cybersecurity Framework (CSF) 2.0:** risk governance and outcomes across Govern/Identify/Protect/Detect/Respond/Recover; not a mandatory assessment schedule table.
- **ISO/IEC 27001 and ISO/IEC 27002:** management systems and security controls, reviews/monitoring within applicable scope; specific cadences must follow active policies and obligations.
- **ISO/IEC 27004:** reference for security monitoring, measurement, analysis, and evaluation for ISMS.
- **CIS Controls / CIS Benchmarks:** reference for concrete check techniques and measurable options matching versions.
- **OWASP ASVS and SAMM:** application verification and SDLC capability checks by scope, severity, and threat model.
- **SLSA and software supply-chain assurance guidance:** verifying provenance, build artifact identity, and release integrity per policy.
- **Cloud Security Alliance Cloud Controls Matrix:** mapping security controls/shared responsibilities when governing cloud and vendors.
- **Organization's actual artifacts:** BIA, risk appetite, control catalog, authorized inventory, SOC runbooks, IAM change procedures, CI/CD gates, backup/DR plans, exception registers, vendor contracts, legal obligations, and evidence retention policies.

**Figures in schedule tables, KPIs, and examples in this lesson are illustrative only**, not SLAs, legal mandates, or compulsory frequencies for all organizations. When deploying, verify risks, data sources, contractual/legal requirements, and authorized approvals; more importantly, verify **the cadence actually detects what it was designed to detect**.

**Defining frequency means choosing the ability to detect deviations within a timeframe the business tolerates, with sufficiently trustworthy evidence and accountable action.** A mature assurance program does not merely run checks on time—it knows when a schedule is insufficient, when evidence sources lose validity, and when to adjust methods, remediate, and retest.

# Risk Signal — Risk Signals in Continuous Assurance

## 1. What Is a Risk Signal?

In a running system, a security assessment at release time cannot guarantee risk stays unchanged over subsequent days. An asset can be exposed to the Internet, a new vulnerability disclosed, a service account granted extra privileges, audit logging disabled, or a previously working control can begin failing.

A **risk signal** is an observation with identified provenance and timestamp indicating that **the likelihood or impact of a risk scenario may have changed**, or that confidence in current control status has decreased. A signal is an input to evaluation and decision-making; it does not by itself prove an incident occurred.

In the **SECURITY_SECURITY_ASSURANCE** module, risk signals help shift assurance programs from episodic audits to **continuous evidence-based evaluation**: collecting events, mapping to risks and security objectives, verifying trustworthiness, deciding actions, and re-verifying outcomes.

For example, an advisory saying "library X has a high-severity CVE" is only initial information. Priority for your system depends on whether services actually run the affected version, whether components run in production, whether attack paths reach it, whether compensating controls hold, and how fresh the evidence is. A signal without context easily drives wrong priorities.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **risk signal**, technical alert, finding, incident, and risks in a risk register.
2. Select useful signals for security objectives, assets, controls, and risk scenarios.
3. Normalize signals with identifiers, timestamps, sources, confidence, impact, and evidence links.
4. Correlate multiple signals to prioritize actions without confusing event severity with system risk.
5. Design workflows to track, respond, verify remediation, and measure signal quality over time.

## 2. Distinguishing Easily Confused Concepts

| Concept | Nature | Example |
| --- | --- | --- |
| **Telemetry / observation** | Direct observational data or event from a source | IAM audit event recording a role was updated |
| **Risk signal** | Observation interpreted as potentially shifting a risk hypothesis | Sensitive role expanded privileges outside approved change window |
| **Alert** | Notification triggered by a detection condition | SIEM dispatches alert on policy edit |
| **Security finding** | Assessment outcome confirming an issue needing tracking/fix | Role holds broader privileges than approved baseline |
| **Risk** | Uncertain scenario capable of impacting objectives | Customer data could be accessed improperly via compromised account |
| **Incident** | Event evaluated and handled under incident response | Confirmed evidence of unauthorized data access |
| **KRI (Key Risk Indicator)** | Aggregate metric tracking risk trends | Share of Internet-facing assets with unresolved critical findings |
| **Control effectiveness evidence** | Evidence showing a control works or fails | Access-denial test fails after policy change |

A signal may generate an alert, yet not every alert is a meaningful risk signal. Conversely, the signal "no audit logs arriving from a critical system" is vital even without any intrusion alert.

Also distinguish:

- **Leading indicators** appear before confirmed harm—such as unintended public resources, expired control evidence, or exploitable vulnerabilities.
- **Lagging indicators** reflect what already happened—such as confirmed unauthorized access, data leaks, or security SLO breaches.
- **Signal confidence** expresses certainty of the observation based on source and checks; **risk severity** expresses priority/impact in system context. Do not merge these two attributes.

## 3. Selecting Signals by Risk Scenario and Control

Start from **security objectives and risk scenarios** before choosing observation sources. Collecting every log without clear questions produces lots of dashboards with unclear actions.

For instance, the security objective "only authorized identities access sensitive data" leads to risk scenario `RISK-DATA-012`: an over-privileged identity is abused for unauthorized access. Signals to watch include IAM privilege expansion, out-of-process grants, off-baseline access, failing negative authorization tests, access-control policy edits, and lost audit-event visibility.

| Signal Group | Common Data Sources | Example Risk Signal | Related Risk Scenario / Control |
| --- | --- | --- | --- |
| **Exposure / attack surface** | Cloud inventory, scanners, asset discovery | New data service exposes public endpoint without request restrictions | Unintended access, network segmentation |
| **Vulnerability / dependency** | SCA, SBOM, image scans, threat intel | Running component affected by exploitable vuln lacking mitigation | Vulnerability exploitation, patch management |
| **Identity / privilege** | IAM audit, PAM, IdP, access reviews | Production role granted sensitive permissions outside approval | Privilege abuse, least privilege |
| **Change / release** | VCS, CI/CD, IaC, deployment audits | Production artifact differs from approved or tested digest | Supply-chain risk, change assurance |
| **Control health** | Policy-as-code, config scans, security probes | Negative authz test fails after API change | Authorization control ineffective |
| **Detection / response** | SIEM, EDR, log pipelines | Critical asset audit log source silent beyond threshold | Intrusion activity goes undetected |
| **Data protection / privacy** | DLP, data inventories, key management | Sensitive datastore permissions broadened or target encryption disabled | Data exposure, encryption/data minimization |
| **Resilience / availability** | SLO monitoring, backup/restore tests | Consecutive backup job failures and overdue latest restore test | Unable to recover during incidents |
| **Assurance evidence** | Evidence registry, test schedulers, audit workflows | Control effectiveness evidence expired or unbound to current version | Insufficient basis to conclude control works |
| **Exception / residual risk** | Risk register, waiver workflows | Elevated-privilege exception expired without revocation evidence | Uncontrolled residual risk |

This table lists suggested categories. Each organization defines policies for its assets, criticality, data, trust boundaries, and **risk appetite**. No single default signal set fits every system.

### Example: From Objective to Verifiable Signals

| Component | Illustrative Value |
| --- | --- |
| Objective | Customer data read only via authenticated, authorized services |
| Risk ID | `RISK-DATA-012` |
| Control ID | `CTRL-IAM-04` — least privilege; `CTRL-LOG-03` — access audit trail |
| Hypothesis to monitor | Privileges could broaden or audit evidence break after an IAM edit |
| Signal 1 | Data-reading role shows effective permissions outside baseline |
| Signal 2 | IAM policy edited without link to approved change |
| Signal 3 | Canary negative authorization test no longer denies access |
| Signal 4 | Audit logs fail to reach sink within defined ingestion window |
| Action | Verify role, data scope, timing, compensating controls; decide investigation/revocation/release hold |

A good signal answers: **what is observed, where, when, why it relates to which risk/control, and who acts if true?**

## 4. Signal Processing Architecture Across the Assurance Lifecycle

```mermaid
flowchart TD
    S["Sources: cloud/IAM, CI/CD, scanners, SIEM, tests, evidence"] --> N["Collect, normalize, deduplicate"]
    N --> Q["Check data quality and provenance"]
    Q --> E["Enrich: asset, owner, environment, criticality, baseline"]
    E --> R["Link risk scenario, controls, and exceptions"]
    R --> C["Correlate signals, assess priority and confidence"]
    C --> D{"Policy-based decision"}
    D -->|Investigate| I["Open case, assign, run verification"]
    D -->|Remediate| F["Fix, reduce exposure, handle finding"]
    D -->|Monitor| M["Time-bounded watch with escalation triggers"]
    D -->|Incident| H["Escalate to incident response"]
    I --> V["Verify outcome and store evidence"]
    F --> V
    M --> V
    H --> V
    V --> B["Update risk register, control evidence, and feedback"]
    B --> E
```

This is an **evaluation loop**, not an automatic rule turning every signal into an incident. Signals lacking context can queue for validation; signals implying immediate danger can trigger bounded containment per approved runbooks.

Implementation steps:

1. **Acquire:** ingest data via APIs, event streams, periodic scans, or active security probes. Record event time and ingestion time.
2. **Normalize:** standardize IDs, source-reported severities, event types, asset identities, timezones, control names; deduplicate events.
3. **Validate:** verify schema, trusted source, freshness, completeness, asset-mapping accuracy, and check health.
4. **Enrich:** attach owner, environment, sensitive data tags, criticality, public exposure, applied controls, and active changes.
5. **Correlate:** link multiple observations within the same scenario instead of handling alerts in isolation.
6. **Assess:** weigh impact, reachability/exploitability, control effectiveness, certainty, and response deadlines.
7. **Decide & act:** open findings, incidents, remediation tickets, release holds, or process via authorized risk/exception workflows.
8. **Verify & learn:** collect post-action evidence, reassess residual risk, close cases per criteria, and improve signal quality.

Preserve **original evidence** or traceable IDs back to source records; enrichment and scoring can be recomputed whenever asset inventories, threat context, or policies change.

## 5. Minimum Data Model for a Risk Signal

A record containing only `severity = high` and `message = vulnerability detected` is insufficient for assurance. In practice you need durable IDs, provenance, asset context, risk/control links, and readable evidence.

| Field Group | Meaning | Example |
| --- | --- | --- |
| Identity | `signal_id`, `schema_version`, `source_event_id` | Prevents duplicates and preserves lineage |
| Source & confidence | `source_system`, detection/test type, `confidence` | Separates verified scans from unverified feeds |
| Time | `event_time`, `observed_at`, `ingested_at`, `expires_at` where used | Assesses freshness and event ordering |
| Subject | `asset_id`, service, account, environment, region, component revision | Bounds blast radius |
| Semantics | Signal type, status, condition description, and return-to-normal rules | Shows what changed |
| Risk linkage | `risk_id`, `control_ids`, release/change/exception IDs if any | Explains why signal matters |
| Assessment context | Criticality, exposure, impact, certainty, control effectiveness | Enables contextual decisions |
| Evidence | Access-controlled URI/ID, timestamp, hash, or report run as fitting | Supports verification and audits |
| Coordination | Owner, priority, action, investigation state, SLA/handling window | Tracks through to resolution |

Completely fictional JSON for an unexpected privilege edit:

```json
{
  "schema_version": "1.0",
  "signal_id": "SIG-2026-00451",
  "source_system": "cloud-iam-audit",
  "source_event_id": "evt-example-0198",
  "signal_type": "privilege_expansion",
  "event_time": "2026-11-20T09:15:00Z",
  "ingested_at": "2026-11-20T09:15:16Z",
  "asset": {
    "asset_id": "iam-role/prod-report-reader",
    "service": "reporting-api",
    "environment": "production",
    "owner": "data-platform",
    "criticality": "high"
  },
  "observation": {
    "condition": "Effective permissions exceeded approved baseline",
    "baseline_revision": "iam-101",
    "observed_revision": "iam-102",
    "approved_change_found": false
  },
  "risk_ids": ["RISK-DATA-012"],
  "control_ids": ["CTRL-IAM-04", "CTRL-LOG-03"],
  "source_severity": "high",
  "confidence": "medium",
  "evidence": {
    "event_ref": "audit/evt-example-0198",
    "baseline_ref": "config/iam-101",
    "evaluation_run_id": "policy-check-811"
  },
  "triage": {
    "state": "needs_validation",
    "owner": "security-oncall",
    "priority": "pending_context"
  }
}
```

This is an **illustrative structure**, not an external standard schema. In real systems, field names, IAM resource IDs, and sensitivity levels follow internal conventions. `confidence`, `source_severity`, and `triage.priority` stay separate because a source can report high severity while mapping or effective permissions still await verification.

### Data and Evidence Accuracy

- Separate **event time** (when event occurred) from **ingestion time** (when system received it). Ingestion lag makes signals stale.
- Combine `source_event_id` with source for idempotency; if missing IDs, compute a stable fingerprint from meaningful fields and event window.
- Never equate hostnames, dynamic IPs, or container names with unique asset identifiers if they can change or be reused.
- Store baseline and rule versions executed so past outcomes stay explainable.
- Keep access-controlled references to retrieve events, scan results, config diffs, test runs, and snapshots.
- Strip secrets, tokens, personal identifiers, and sensitive payloads from broadly visible records; use IDs or access-controlled references for investigation.

## 6. Prioritization: Context Matters More Than Severity Labels

Tool severity is **an input**. A `critical` finding on an undeployed image may carry different priority than a `medium` finding creating an authorization flaw on a sensitive production endpoint.

To prioritize, ask in sequence:

1. **Assets and data:** how critical is the service, what data could be impacted, what are confidentiality/integrity/availability impacts?
2. **Exposure:** is the asset reachable from the Internet, internal networks, or a narrow trust boundary?
3. **Exploit/failure preconditions:** does it apply to the running version and live flow? Is there evidence of relevant privileges or access paths?
4. **Threat context:** are there signs of active exploitation, anomalous behavior, or credible matching threat intelligence?
5. **Controls and compensating controls:** which controls actively work; were they tested on the right version and environment; are exceptions present?
6. **Confidence/freshness:** how recent is the data, is the source trustworthy, is mapping accurate, is it independently verified?
7. **Actionability:** which team owns it, what risk-reduction actions are feasible, what are closure criteria?

### Illustrative Matrix

| Situation | Assessment | Handling Direction |
| --- | --- | --- |
| Vulnerability actively exploited, affected component running with matching exposure | Risk may spike sharply; needs urgent check | Prioritize investigation, cut exposure/fix per policy, re-verify |
| Critical vuln in stored artifact never deployed | Hygiene and release concern; insufficient to conclude production impacted | Attach to build/release inventory, block promotion |
| Out-of-process IAM change on sensitive asset | Privilege and governance risk elevated; check effective permissions | Reconcile events/approvals, verify permissions, remediate |
| Audit log gap with zero security alerts | Detection degraded; cannot conclude zero threats | Restore telemetry and assess unobserved interval |
| Alert mapped via IP already reassigned to another asset | Potential mis-mapping, low confidence | Verify asset ownership at event time before escalating |
| Two tools report same CVE on same artifact | One issue with multiple evidence sources | Merge finding; preserve both scanner references |

### Do Not Treat Scores as Probabilities

If scoring is needed, publish **scales, weights, calculation timestamps, and decision policies**. A score of 90/100 does not mean "90% breach probability." Custom scales typically aid only **relative ranking** within the same scope and need empirical calibration.

For example, policy may open an urgent case when evidence confirms the component **is running**, **reachable**, **high-impact**, and has **credible exploitation signals**, while routing unmapped events to a validation queue with a separate SLA. Never mutate production automatically based solely on an unsubstantiated score.

## 7. Correlating Multiple Signals to Identify Real Risk

A single event can have multiple explanations. Correlation links observations sharing asset, version, identity, time window, and risk scenario.

Example observations for `orders-api`:

- 09:10 — new gateway config detected with an access route outside approved scope.
- 09:12 — CI/CD logs deployment of `release-118`.
- 09:14 — negative auth check fails on the new route.
- 09:16 — unauthenticated request rate climbs while audit logs still ingest normally.

All four observations may point to **one access-control finding**; splitting into four isolated tickets obscures root cause and duplicates work. Correlation graphs should answer: which change created the route, which control broke, which artifact runs, and which test proves the flaw.

Still, temporal correlation **does not prove causation**. If traffic rises post-deploy, verify traffic baselines, tests, or config diffs before concluding deployment caused it.

### Consolidation Principles

- Merge when sharing **risk scenario + asset (and revision if applicable) + cause/condition** within an appropriate time window.
- Retain original events and evidence so sources and sequences stay intact.
- Never merge events sharing a CVE across **unrelated systems** to the point of losing owners, exposure, and deadlines.
- Let verification signals **refute** or downgrade priority when fresh data proves components are unaffected.
- Support "reopen" logic if a closed finding's signal reappears on a different revision.

## 8. Rule Design and Orchestration Mechanisms

Rules can trigger verification by risk and confidence. Below is a fictional policy-as-code-style config; it is not syntax for a specific tool.

```yaml
rule_id: RS-IAM-001
description: Detect sensitive privilege expansion outside approved scope
inputs:
  signal_type: privilege_expansion
  environment: production
requirements:
  - source_event_is_authentic
  - asset_mapping_is_valid
  - effective_permissions_exceed_baseline
  - no_valid_approved_change
decision:
  if_requirements_confirmed: open_high_priority_finding
  if_context_missing: request_validation
  if_approved_exception_exists: monitor_exception_until_expiry
actions:
  finding_owner: security-oncall
  notify: [service-owner, iam-owner]
  request_evidence:
    - before_after_policy_revision
    - cloud_audit_event_id
    - effective_permissions_test
    - change_or_exception_id
closure:
  require:
    - approved_baseline_restored_or_risk_accepted
    - post_fix_permission_test_passed
    - evidence_attached
```

Key point: `no_valid_approved_change` requires verifying **scope, authority, and approval timing**, not merely finding a ticket URL. Valid exceptions also need expirations and authorized risk acceptors.

### Operational Rules and State Transitions

A useful workflow may look like:

```text
new -> needs_context -> validated -> prioritized
                        |                |
                        v                v
                   false_positive    investigating
                                         |
                           +-------------+-------------+
                           |                           |
                           v                           v
                       remediating                risk_accepted
                           |                           |
                           v                           v
                     verifying_fix             monitor_until_expiry
                           |
                           v
                         closed
```

Every state transition needs actor, timestamp, rationale, and evidence reference. Never label `false_positive` just to shrink alert queues. When data is insufficient, use `needs_context` or `unknown` with a verification deadline.

Automated actions like blocking releases, locking permissions, or isolating workloads should execute only when **pre-authorized by policy and runbook**, tightly scoped, and observable/recoverable. For low-confidence signals, opening a case for verification is usually safer.

## 9. Practical Scenario: Vulnerability Risk in Production

Suppose `customer-portal` uses a library with a newly disclosed vulnerability. The registry scanner flags high severity. Continuous assurance must distinguish stored artifacts from running ones.

**Step 1 — Identify the exact target.** Link scanner results to package version, image digest, and SBOM. Reconcile artifact digest with production runtime inventory. If the vulnerable version is not running, record future build/release risk instead of assuming production is impacted.

**Step 2 — Add exposure and impact conditions.** Check whether the affected function is used, access paths reach it, and mitigating controls hold. Never infer exploitation simply because the library sits in the codebase.

**Step 3 — Add threat signals.** Cross-check threat intelligence for exact CVE and timing; distinguish verified active exploitation from speculation or unverified feeds.

**Step 4 — Evaluate and decide.** If the running version is affected, exposed, and has credible exploitation signals, open a finding or incident per process; pick exposure reduction, version patching, compensating controls, and risk-matched urgency.

**Step 5 — Verify loop closure.** Post-fix, reconcile running digest, fresh scan results, functional/security tests, and telemetry. Close the finding only when risky conditions are resolved or validly risk-accepted.

| Evidence | What It Answers |
| --- | --- |
| Scan result ID + package/revision | Where was the vulnerability detected? |
| Runtime artifact digest / SBOM | Is the artifact actually running in the protected environment? |
| Asset exposure + control snapshot | What exposure paths and compensating controls exist? |
| Threat context with source and timestamp | Is there additional evidence raising priority? |
| Change ID + deployment verification | Was the fix deployed and verified? |
| Follow-up scan + security test | Was the risk-signal condition reduced or eliminated? |

This scenario shows a risk signal is **an evidence chain shifting priority**, not just a `Critical` line in a vulnerability table.

## 10. Practical Scenario: Audit Log Interruption Is Also a Risk Signal

Suppose a payment system answers requests normally and dashboards show zero security alerts, yet the log pipeline stops receiving events from a production workload group for 40 minutes.

At least two interpretations need clarification:

- It could be a logging infrastructure failure. The risk is **losing detection and proof capability** for actions during that window.
- Someone may have altered logging configs, write permissions, or transport paths. Check deployment/IAM/cloud audits to determine root cause.

What **cannot be concluded** is "the system wasn't attacked because SIEM reported nothing." Zero alerts while telemetry is missing may reflect **absence of evidence**.

Appropriate response workflow:

1. Verify whether the source stopped emitting logs or ingestion/querying merely lagged; break down by instance, tenant, and region.
2. Compare heartbeats or expected events against baselines, recording gap start and end times.
3. Map to `CTRL-LOG-03`, impacted assets, criticality, and available alternate observation sources.
4. Investigate changes near log loss; restore collection in a controlled manner.
5. Confirm authorized test or permitted events arrive at sink within defined windows.
6. Record findings, gap impact, historical investigation limits, residual risk decisions, and post-fix verification evidence.

In assurance programs, **the monitoring system's own reliability** must be monitored. If sources drop while dashboards stay green due to zero bad events, the system risks drawing false conclusions.

## 11. Measuring Signal Quality and Response Capability

Tracking raw alert volume encourages generating noisier alerts without improving security. Combine metrics across **coverage**, **quality**, **timeliness**, and **outcomes**.

| Metric | Suggested Definition | Meaning |
| --- | --- | --- |
| **Risk-scenario coverage** | Critical risk scenarios with ≥1 verifiable signal / total critical scenarios identified | Where are blind spots in risk monitoring? |
| **Asset/control coverage** | In-scope assets/controls with healthy observation sources / total in-scope | Are critical controls actually measured? |
| **Signal freshness** | Latency from `event_time` to `ingested_at` or evaluation time | Are decisions based on stale data? |
| **Evidence completeness** | Findings/cases with complete source, asset, time, risk/control links, and policy-required evidence / total in period | Can conclusions be reconstructed during audits? |
| **Time to validate** | Time from signal emission to true/false/unknown determination | Efficiency of initial triage |
| **Time to mitigate** | Time from confirmed actionable risk to completion of risk-reduction action | Speed of real exposure reduction |
| **False-positive rate** | Signals verified false positive / classified signals | Noise level; interpret per source and rule type |
| **Reopen / recurrence rate** | Findings reopened due to condition recurring / closed findings in period | Is remediation durable? |
| **Unknown backlog** | Unclassified signals or untrusted sources exceeding SLA | Risk from insufficient evidence |

When defining metrics, publish **denominators**, asset types, time windows, and distinguish `unknown` cases. Computing false-positive rates only on fast-triaged cases creates an illusion of high quality while complex cases pile up.

### Controlling Alert Fatigue

- Prioritize by context and risk appetite instead of paging the same team for every high tool severity.
- Deduplicate by target and cause; attach multiple evidence sources to one finding where suitable.
- Apply **hysteresis** or require sustained threshold crossings on noisy metrics without delaying critical indicators.
- Define evidence-backed **resolve/close** rules; never auto-close merely because scanners stopped reporting.
- Measure investigation quality and resolution time by source type to refine detection logic.

## 12. Preventing Bias and Ensuring Risk Signal Reliability

A continuous evaluation system produces wrong conclusions if input data is poor or tampered with. Treat signal sources and evidence pipelines as critical security assurance components.

**Conditions requiring detection:**

| Pipeline Risk | Example | Controls |
| --- | --- | --- |
| Missing source | A group of agents stops sending logs | Heartbeats, inventory reconciliation, alerts on source loss |
| Late or out-of-order | Events arrive after a case was closed | Store event time and ingestion time, controlled re-evaluation |
| Wrong asset mapping | Reassigned IP links alert to wrong system | Point-in-time CMDB/cloud resource IDs, owner checks |
| Duplicate data | Scanner resends same finding repeatedly | Idempotent ingest, dedupe, preserve provenance |
| Invalid baseline | Policy version changes while rule checks old standard | Versioned baselines, rules, and change IDs |
| Altered/deleted source | Logs or test reports edited post-event | Access control, audit trails, immutable retention where needed |
| Missing negative checks | Forbidden access paths never tested | Positive/negative probes bound to controls |
| Hidden failures | Zero data interpreted as zero risk | `unknown` statuses and data-availability monitoring |
| Data leaks via signals | Raw requests with tokens pasted into public tickets | Redaction, restricted access, references instead of payloads |

For an audit-worthy evidence package, store **who/which source observed**, **which revision**, **when**, **which rule/baseline interpreted it**, **which decision was made**, and **post-action evidence**. When risk scores recalculate under new thresholds, preserve historical decisions rather than silently overwriting.

### Pre-Trust Pipeline Quality Checks

A minimal verification procedure:

1. Send known simulated signals from authorized test sources; verify schema, ingestion, dedupe, and risk/control mapping.
2. Verify one `true positive` case with confirming evidence and one `false positive` case with refuting basis.
3. Test missing-heartbeat source; system must emit missing-data state rather than assuming safe.
4. Test late-arriving events; cases and recalculations must preserve history.
5. Verify owners, evidence read permissions, retention periods, and decision audit trails.
6. Test remediation routing and readback confirming controls recovered.

Tests must use appropriate test assets, accounts, and data. Never create dangerous behavior or open production privileges out-of-process just to "demo" risk signals.

## 13. Practice: Building a Small Risk Signal Program

Suppose a team runs an internal reporting app on cloud using IAM service roles, Kubernetes, CI/CD, and audit logging. Follow these steps:

**Step 1 — Write three risk scenarios.** E.g., `RISK-IAM-01` — data-reading role broadened beyond least privilege; `RISK-REL-02` — production runs artifact outside approved releases; `RISK-OBS-03` — lost access logs blind detection.

**Step 2 — Pick relevant signals.** For each scenario, identify at least one direct observation source and one independently verifiable source: IAM audit events plus policy readback; CI deployment records plus runtime digests; log pipeline metrics plus synthetic audit events.

**Step 3 — Define conditions and evidence.** Specify trigger rules, asset IDs, time windows, owners, source event IDs, how to verify true/false, and actions on source loss.

**Step 4 — Define decisions.** Specify when to investigate, open findings, hold releases, or escalate to incidents; define approvers for risk acceptance.

**Step 5 — Close the loop.** Post-fix, read back runtime config and test the corresponding control. Attach remediation/change/deployment verification to trace full history.

### Practice Table Template

| Risk ID | Signal to Monitor | Verification Evidence | Threshold/Action Condition | Owner | Closure Criteria |
| --- | --- | --- | --- | --- | --- |
| `RISK-IAM-01` | Role effective permissions exceed baseline | IAM diff, policy check, audit event | Sensitive privileges broadened outside approval | IAM owner | Baseline matched or valid exception; negative test passes |
| `RISK-REL-02` | Runtime digest differs from approved release | Release record, deployment run, runtime readback | Any unapproved version divergence in production | Release owner | Artifact/config matches approved build, post-check passes |
| `RISK-OBS-03` | Missing audit events beyond allowed lag | Heartbeat, sample event, ingestion metrics | Visibility loss exceeding policy window | Detection owner | Logs restored, gap assessed |

### Self-Assessment Questions

**Question 1.** A scanner tags `critical` on an image sitting in the registry; production never deployed that image. Should you immediately conclude production intrusion risk is `critical`?

*Hint:* Not yet. Reconcile the artifact against runtime, promotion state, and impact paths. Still block promoting the affected image if policy forbids it.

**Question 2.** A privileged account operates during an approved maintenance window. Is this a false positive or a risk signal needing verification?

*Hint:* Reconcile approval, privilege scope, time window, and actual actions. Having a maintenance ticket does not automatically validate every action taken.

**Question 3.** Why is a dashboard showing "0 alerts" during audit log loss insufficient to conclude the system is secure?

*Hint:* Observability degraded; zero data does not prove zero bad behavior. You need data-source health signals, gap checks, and follow-up review.

**Question 4.** A finding was closed because the scanner stopped finding the vulnerability. What extra evidence is needed?

*Hint:* Read back the exact running asset/version, fix evidence, and matching tests; confirm the scanner still operates and scan scope still covers the asset.

### Implementation Checklist

- [ ] Signals are selected from clear objectives, risk scenarios, and security controls.
- [ ] Every signal has ID, source, timestamp, asset, owner, context, and evidence reference.
- [ ] Severity, confidence, business impact, and risk priority are evaluated separately.
- [ ] Mappings exist from source events to risks/controls, findings, and remediation.
- [ ] Mechanisms catch missing sources, stale data, and mis-mappings.
- [ ] Action decisions carry scope, authority, deadlines, and history.
- [ ] Closure criteria require post-action verification, including live-environment readback.
- [ ] Coverage, precision, timeliness, backlog, and risk-reduction effectiveness are measured.

**Risk signals** earn their value by turning scattered observations into evidence showing **which risks are shifting, why prioritization is needed, and whether remediation actually lowered risk**. Continuous assurance works when the chain observation → evaluation → action → verification → risk/control updates runs consistently, traceably, and with accountable owners.

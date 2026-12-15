# Detection Coverage: Measuring and Proving Detection Capability in Logging & Monitoring

## 1. What Is Detection Coverage?

**Detection coverage** is the degree to which a security monitoring system can **observe, recognize, and produce actionable signals** for defined threat behaviors and risk scenarios within **clearly specified assets, identities, environments, and test conditions**.

Within the **Logging and Monitoring** chapter of the **SECURITY_SECURITY_ASSURANCE** module, what matters goes beyond enabling logs or generating numerous alerts. A **Security Assurance** program requires evidence that security objectives and security controls have been evaluated: which behaviors must be detected, whether data reaches the right destination, whether rules operate properly, whether alerts reach responders, and whether responses and remediations are re-verified.

A dashboard showing “1,000 events/second”, “300 detection rules enabled”, or “100% agents online” **does not by itself prove** capability to detect a specific attack. For example, an agent may send OS logs while omitting permission-change audit events; a rule may be deployed yet fail to match real event formats; an alert may be generated yet misrouted so nobody receives it.

**A meaningful coverage statement must answer:**

1. **What is detected?** Threat scenario, attack behavior, risk, and control objective.
2. **Where?** Assets, systems, cloud accounts, tenants, services, regions, and environments.
3. **Based on what data?** Event sources, schemas, required fields, latency, and collection status.
4. **With what logic?** Detection rules, conditions, parameters, versions, exclusions, and assumptions.
5. **Can it be proven behaviorally?** Positive/negative tests, real signals, and alerts traversing the pipeline.
6. **Who acts upon detection?** Owners, priority tiers, routing, runbooks, escalation, and closure criteria.
7. **What limitations remain?** Assets lacking telemetry, unmodeled attack patterns, unrun tests, and scenarios not yet verifiable.

### Learning Objectives

After this lesson, learners will be able to build a risk- and threat-model-driven **coverage matrix**; identify required telemetry; test rules in safe environments; distinguish logging coverage from detection coverage; measure coverage with explicit denominators; manage detection gaps; and preserve evidence for auditing, testing, operations, and continuous improvement.

## 2. Distinguishing Logging Coverage, Detection Coverage, and Response Coverage

These scopes are related but not identical:

| Layer | Core Question | Example Evidence | Limitation |
|---|---|---|---|
| **Asset inventory coverage** | Do we know which assets/identities fall within monitoring scope? | Inventory, owners, environments, exclusion list | A known asset does not guarantee data exists |
| **Logging coverage** | Do in-scope sources generate and send the right event types? | Agent/source health, sample events, pipeline status | Having logs does not guarantee detection use cases |
| **Telemetry quality coverage** | Do events have accurate schemas, timestamps, principals, resources, outcomes, and reliability? | Schema validation, completeness, lag, loss tests | Having fields does not guarantee sound detection logic |
| **Detection logic coverage** | Are rules/analytics aligned with priority threat scenarios? | Rule IDs, logic, mappings, versions, deployments | Rule existence does not prove runtime operation |
| **Validated detection coverage** | When test behavior occurs, does the pipeline detect and signal accurately? | Test runs, event IDs, alerts, latency, assertions | One passing test does not prove every behavioral variant |
| **Alert/response coverage** | Do alerts reach the right responders/workflows and enable investigation/handling? | Alert routing, tickets, runbooks, acknowledgements | Detection and response are separate outcomes |

For instance, a system capturing login logs on **all servers** may still lack detection for consecutive failed logins; may have a rule yet drop alerts because a parser renamed `user.id`; or may generate alerts routed to an unstaffed channel. Each gap appears at **a different layer** and requires a different owner.

**Core insight:** coverage is not “how many rules exist”, but the extent to which the chain **observation → analysis → detection → response handoff** works as expected for chosen risks.

## 3. Defining Scope: Assets, Events, and Attack Behaviors

Measuring coverage requires first defining the **universe to be covered**. Without a denominator, percentages easily create false impressions.

### 3.1. Inventory and Security Requirements

Example order management service consisting of:

- User-facing and admin-portal APIs.
- Identity provider (IdP) issuing user, staff, and service identities.
- Cloud accounts with IAM, object storage, container runtime, and databases.
- CI/CD with deployment permissions.
- A centralized log pipeline, correlation IDs, and detection tooling.

Each asset has a distinct owner, sensitivity level, and trust boundary. Priority risks include:

| Illustrative Risk ID | Behavior to Detect | Security Requirement | In-Scope Assets |
|---|---|---|---|
| `R-AUTH-01` | Multiple failed logins followed by anomalous success | `DET-AUTH-01`: detect risky authentication sequences | IdP and auth service |
| `R-IAM-02` | Special admin privileges granted outside approved changes | `DET-IAM-02`: alert on privileged role changes | Cloud IAM / directory |
| `R-DATA-03` | Unusual volume reads/exports of sensitive data | `DET-DATA-03`: detect anomalous data access | Storage, DB, export API |
| `R-PLAT-04` | Disabling or disrupting security telemetry | `DET-PLAT-04`: detect disabling of logging/sensors | Agents, audit service, cloud policy |
| `R-CICD-05` | Unauthorized identity modifying deployments | `DET-CICD-05`: alert on unauthorized deployment actions | Source control, CI, cluster |

IDs and controls in this table are **educational examples**, not mandatory standard codes. In real projects, risk priorities must derive from threat models, architecture, data, and potential damage.

### 3.2. Actor × Behavior × Asset × Condition

Coverage is multi-dimensional. A rule catching “admin role added” in cloud account A may not cover cloud account B, staging, or an alternate API grant path. A test catching an ordinary user's action does not prove the same action by a service identity is caught.

For example, requirement `DET-IAM-02` can be made concrete:

> “Across in-scope production cloud accounts, whenever any principal adds special administrative privileges to an identity outside an approved change ticket, the system must detect the event and route an alert to the accountable team within the target timeframe.”

This specifies behavior, environment, conditions, handling path, and timing criteria—far more testable than “monitor IAM”.

### 3.3. Coverage Does Not Mean Prevention

An action blocked by a preventive control at the source (e.g., IAM deny) **may still require monitoring** if the threat model calls for detecting unauthorized attempts. Conversely, if a rule only detects after privileges were granted, never describe it as a **preventive** control. Assurance maps should separate *prevent*, *detect*, and *respond*, specifying what evidence each mechanism produces.

## 4. Linking Threat Models and ATT&CK to Detection Coverage

A program can use **MITRE ATT&CK** to name behaviors and map tactics/techniques. ATT&CK helps establish shared language across threat intelligence, red/purple teams, and SOCs, but **does not automatically supply the right coverage denominator for an organization**.

Principles:

1. Start from **relevant threat scenarios** tied to architecture and risk, rather than chasing “100% of ATT&CK techniques”.
2. Tie techniques/sub-techniques to concrete use cases, actors, data sources, and controls.
3. Version mappings, since technique names/taxonomies and telemetry sources evolve across ATT&CK versions.
4. One rule tagged with 10 techniques does not mean all 10 are successfully detected; test **each behavior/variant** appropriately.
5. One technique can manifest through multiple execution paths; a Windows endpoint test does not prove identical capability on Linux or cloud APIs.

**Example:** “privileged role changes” must be split across IAM policy updates, group memberships, role assumptions, or service-account grants if those paths exist. ATT&CK mappings aid classification and gap discovery; **test evidence** proves rules detect in-scope variants.

### Two Maps That Should Coexist

| Map | Purpose | Question Answered |
|---|---|---|
| **Threat-to-detection map** | Links risk/technique → use case → detection rule | “Which scenarios have a detection plan?” |
| **Detection-to-telemetry map** | Links rule → source events → fields/schema → pipeline → assets | “What does the rule rely on, and does data truly arrive?” |

Combining both maps distinguishes **missing rules**, **missing log sources**, **insufficient schemas**, **missing deployments**, and **missing tests**, rather than lumping everything under a vague “coverage gap” label.

## 5. Telemetry Architecture: Path of an Event to an Alert

Achieving validated coverage requires tracing the entire path:

```mermaid
flowchart TD
    A["Asset inventory + threat scenario"] --> B["Event source: API / IdP / cloud audit / endpoint"]
    B --> C["Collection agent, webhook, or event stream"]
    C --> D["Transport + queue + buffer"]
    D --> E["Parser, normalization, enrichment"]
    E --> F["Storage / search / detection engine"]
    F --> G["Detection rule + correlation + threshold"]
    G --> H["Alert routing / ticket / on-call"]
    H --> I["Triage, investigation, response"]
    I --> J["Evidence, metrics, gap remediation"]
    J --> A
```

### 5.1. Checks at Every Hop

| Hop | Verification Question | Failure Indicator |
|---|---|---|
| **Event generation** | Does test behavior emit the right audit event type? | Log level/filter disabled or control plane omits event |
| **Collection** | Do agents/integrations pull events from the right source and scope? | Agent offline, account/region unregistered, missing permissions |
| **Transport** | Are buffering, retries, loss control, and TLS protection working? | Full queue, dropped events, duplicates, timeouts |
| **Normalization** | Does the parser preserve principal, resource, action, outcome, and timestamp? | Wrong types, renamed fields, timezone skew, nulls |
| **Enrichment** | Are owner, criticality, tenant, and geo/device context accurate and fresh? | Wrong identity join or broken asset mapping |
| **Detection** | Is the rule enabled, running on the right window and query scope? | Query mismatch, rule disabled, threshold unreached |
| **Alerting** | Do alerts carry accurate severity, dedup, destination, and escalation? | Overbroad suppression or misrouted alert |
| **Response** | Do responders receive, investigate, and record disposition? | Alert lacks owner/runbook or backlog sits unhandled |

Failures can happen even while part of the pipeline stays “green”. For example, log ingestion receives all bytes yet a parser drops `user.id`; rules relying on `user.id` fall silent. Thus **field-level checks** and end-to-end detection tests are required, not just collector heartbeats.

### 5.2. Core Data Fields

For authentication and authorization behaviors, define:

- `event.time` (occurrence time) and `ingest.time` (receipt time).
- `event.type` or action and outcome: allowed, denied, privilege modified.
- Principal ID, principal type, tenant, and **affected target**.
- Source IP/device/region when available and serving a valid purpose.
- Resource ID, service, environment, account, and correlation/request ID.
- Event source and its trustworthiness/limitations.

This is a **suggested field set**, not a standard schema usable verbatim. Many sources lack all fields and name fields differently; define a **canonical schema** and verified mapping tables. Never populate principal IDs from untrusted sources and treat them as authenticated identities.

## 6. Telemetry Quality: Completeness, Accuracy, Timeliness, and Investigability

Coverage requires **data quality** checks, not mere presence.

| Property | Verification Method | Risk if Omitted |
|---|---|---|
| **Completeness** | Send known number of test events, reconcile received counts; analyze sampling/filtering | Rules miss behavior chains due to missing events |
| **Schema correctness** | Contract tests and sample events through parsers for required fields | Rules compare strings/numbers wrongly or hit nulls |
| **Freshness/latency** | Measure `event time → ingest time → alert time` against benchmarks | Alerts arrive too late for required response |
| **Timestamp integrity** | Time sync, timezones, out-of-order handling | Correlation windows group wrong events |
| **Identity & resource fidelity** | Compare actors/resources against authoritative sources in tests | Investigations target wrong accounts or tenants |
| **Deduplication** | Test retries, idempotency, real counts vs. duplicates | False positives or skewed thresholds |
| **Reliability** | Check queue backlogs, collector errors, dead-letter queues, rate limits | Unalerted event loss |
| **Privacy & protection** | Exclude passwords/tokens/excess PII per policy; restrict log access | Telemetry becomes a data-leakage source |

To test completeness with synthetic data, generate **N approved events** with unique IDs and locate those exact IDs downstream. Receipt rates make sense only when you know which events **should have appeared**; if a source intentionally samples by design, document that limit and use alternate inference methods.

### Detection Delay vs. Ingestion Delay

Three distinct milestones:

```text
t0 = behavior occurs at source
t1 = event appears in analytics system
t2 = rule generates signal/alert
t3 = on-call or ticket receives it
```

Intervals:

- **Ingest delay:** `t1 - t0`.
- **Detection delay:** `t2 - t0`; includes collection lag and rule execution time.
- **Routing delay:** `t3 - t2`.

Never claim “alerts under 30 seconds” by measuring only `t2 - t1` while ignoring a 10-minute ingestion lag. For scheduled rules, account for execution cadence and late-arrival wait windows.

## 7. Detection Use Cases and Coverage Matrix

A detection use case must be specific enough to have **inputs, expected outputs, and test criteria**.

### 7.1. Use Case Template

| Field | Content |
|---|---|
| **Use case ID** | Stable identifier, e.g., `DET-IAM-02` |
| **Threat/risk** | Risk ID, threat behavior, and affected assets |
| **Scope** | Cloud accounts, regions, environments, roles, target resources |
| **Behavior** | Actions, event sequences, combined/temporal conditions |
| **Prerequisites** | Event sources, parsers, enrichment, asset identities |
| **Rule/analytic** | Detection rule ID, repo, version, owner |
| **Expected signal** | Alert type, severity, fields, routing, SLO |
| **Negative control** | Legitimate behavior that must not cause false alerts |
| **Test plan** | Data fixtures, approver, environment, and rollback steps |
| **Evidence** | Run ID, event IDs, rule evaluation, alert/ticket, and reviewer |
| **Limitations** | Undetected scenarios, data gaps, valid exclusions |

### 7.2. Example Risk/Use-Case Coverage Matrix

| Threat Scenario | Required Log Source | Rule / Analytic | Validation Status | Gaps to Address |
|---|---|---|---|---|
| Consecutive failed logins and success | IdP/auth outcome, principal, IP, time | `DET-AUTH-01` | Validated in staging | Legacy app untested |
| Admin role added outside valid change | IAM change log, principal, target, action | `DET-IAM-02` | Rule exists, untested end-to-end | Missing events in one account |
| Disabling audit logging | Cloud management events, actor, resource | `DET-LOG-03` | Not implemented | Needs parser and routing |
| Large-scale data downloads | Object data events, asset class, baseline | `DET-DATA-04` | Tested partial | Archive scope/baseline missing |
| Unauthorized deployment changes | CI + cluster audit, identity, commit | `DET-CICD-05` | Validated with test workload | CronJobs absent from inventory |

Statuses should reflect **verified capability**, not merely a checkmark for “rule exists”. A useful governance scale:

1. **UNMAPPED:** priority risk lacks a use case.
2. **DESIGNED:** logic and required sources specified, not yet deployed.
3. **DEPLOYED_UNTESTED:** rule enabled, lacking test evidence.
4. **PARTIALLY_VALIDATED:** only certain assets/actors/variants tested.
5. **VALIDATED:** defined tests passed within scope and measurement period.
6. **DEGRADED / EXPIRED:** evidence invalidated because telemetry, rules, assets, or threat conditions changed.

These statuses are **suggestions for internal programs**, not a scoring scale automatically certified by ATT&CK or any assurance standard. Record both **last validation time** and **policy/rule version**.

## 8. End-to-End Example: Detecting Out-of-Process Admin Role Grants

### 8.1. Security Requirement and Hypothesis

Suppose an organization operates two test cloud accounts and one production account. A critical risk is **a principal granting administrative privileges to an identity outside an approved change**, enabling access to sensitive assets.

A testable detection requirement:

> **`DET-IAM-02`:** Across in-scope accounts, whenever an action grants special administrative privileges, the system must generate a signal containing principal, target identity, account, and timestamp; events must route to the security operations queue. Changes approved via workflow must be distinguished using trusted change data, not solely by the acting account's name.

This requirement **does not imply** every role addition is malicious. Security teams must distinguish risky situations from valid changes, know grant paths, and set handling priorities.

**Test conditions:** use a sandbox or dedicated cloud account authorized by the system owner; test accounts have no access to production data; changes are reversible; operators know the schedule. Never grant real production admin rights solely to generate test logs.

### 8.2. Expected Signal Flow

```text
Authorized simulated behavior
  → IAM audit event with actor, action, target, account, event_time
  → Collector receives event and parser maps schema accurately
  → Detection query detects special privilege grant action
  → Correlation with approved change context (if present)
  → Alert containing event ID and investigation link
  → Routing to on-call/ticket
  → Analyst confirms and cleans up test data
```

An illustrative event with **anonymized identities and resources**, not extracted from a live cloud:

```json
{
  "event_id": "evt-demo-iam-2001",
  "event_time": "2026-11-28T04:10:00Z",
  "ingest_time": "2026-11-28T04:10:09Z",
  "source": "demo-cloud-audit",
  "environment": "lab",
  "account_id": "LAB_ACCOUNT_01",
  "event_type": "iam.privilege.granted",
  "outcome": "success",
  "actor": {
    "id": "LAB_OPERATOR_A",
    "type": "test_principal"
  },
  "target": {
    "principal_id": "LAB_SERVICE_B",
    "role": "LAB_ADMIN_ROLE"
  },
  "change_id": null,
  "correlation_id": "det-iam02-lab-run-07"
}
```

Field names are an **illustrative canonical schema**. Never guess actual AWS, Azure, Google Cloud, or IdP action names from this sample; in real projects, map and verify against each source's true event schema.

### 8.3. Detection Logic

Rule expressed in **pseudocode** to focus on test objectives, not verbatim runnable in any specific SIEM:

```text
FOR each normalized IAM audit event
  IF environment is in monitored_scope
     AND outcome == "success"
     AND action in approved_privilege_grant_action_set
     AND target_role in high_privilege_role_set
  THEN
     ENRICH with asset owner and approved change context
     CREATE detection signal containing:
       event_id, actor, target, account_id,
       event_time, rule_id, rule_version, correlation_id
     CLASSIFY as high_priority IF no valid approved change found
     ROUTE to security operations
```

**Technical points to verify:** `approved_privilege_grant_action_set` and `high_privilege_role_set` must be intentionally maintained; enrichment must pull from a trusted change-management source and never treat an actor-supplied `change_id` as proof of approval. Ticket lookup errors or delays must have an explicit status rather than silently treating changes as valid.

### 8.4. Positive and Negative Controls

| Test ID | Test Data / Condition | Expected Result |
|---|---|---|
| `IAM02-P1` | Live sandbox event: grant `LAB_ADMIN_ROLE` without valid approval | Rule signals, alert shows exact actor/target/account, reaches test channel |
| `IAM02-P2` | Same behavior via a second in-scope audit source path | Signal generated if that path falls under coverage requirements |
| `IAM02-N1` | Standard permission grant outside high-privilege set | No high-priority `DET-IAM-02` alert |
| `IAM02-N2` | High-privilege grant with valid approval from trusted source | Event recorded; handled per rule policy (no “out-of-process” alert) |
| `IAM02-N3` | Event with `outcome=denied`; no privilege actually granted | Not misclassified as successful grant; separate attempt-tracking rule may apply |
| `IAM02-E1` | Parser omits `target.role` or collector loses permissions | Telemetry quality alert or INCOMPLETE status; never marks detection PASS |
| `IAM02-E2` | Alert engine generates signal but routing destination is wrong | Detection logic may pass, **response coverage fails** |

**Test P1 requires a positive source control:** confirm the test action emitted a **real audit event** with the right fields. If simulation merely writes JSON straight into the analytics index, only downstream parsing/detection is tested, leaving **cloud log emission unverified**.

### 8.5. Evidence Before Concluding

A valid run should record:

- In-scope account and resources, test environment, test roles, and authorization.
- Start and end timestamps; event ID, correlation ID, parser/collector versions.
- Sanitized raw event, normalized event, and field mapping.
- Detection rule ID/commit/version, enabled state, and evaluation timestamp.
- Alert/signal ID, contents, severity, routing destination, and ticket/acknowledgement if tested.
- Positive/negative assertion outcomes; `source → ingestion → alert → routing` latencies.
- Limitations such as lab environment, single API action type, single account, or single role.

**Accurate conclusion:** “Detection `DET-IAM-02` detected an out-of-process grant of `LAB_ADMIN_ROLE` in `LAB_ACCOUNT_01` at rule revision X; event and alert were reconciled and routed to the test channel.” Do not extrapolate to claim all production IAM changes have coverage without testing all in-scope accounts, identities, and grant paths.

## 9. Detection Testing Levels: Unit to End-to-End

A test can verify **logic at one hop** or **the full chain**. Both are valuable when scoped accurately.

| Test Type | Where It Runs | What It Verifies | What It Does Not Prove |
|---|---|---|---|
| **Rule unit test** | Normalized event fixtures into rule logic | Match conditions, thresholds, correlation, suppression | That real event sources and collectors work |
| **Parser/schema contract test** | Sample raw events through parser | Field mappings, data types, timestamps, normalization | That rules and alert routing work |
| **Pipeline integration test** | Synthetic events through ingestion pipeline | Transport, parser, storage, detection | Whether real sources emit complete events |
| **End-to-end detection test** | Live test behavior on authorized assets | Source → ingest → rule → alert, optionally routing | All attacker variants or other environments |
| **Purple-team/emulation test** | Approved threat scenario with monitoring | More realistic behavioral chains, detection, investigation | Coverage of untested scenarios |
| **Continuous canary test** | Small, periodic, safe behavior | Degradation/breaks along chosen paths | Automatic replacement for full periodic testing |

### 9.1. Value of Unit Tests

Unit tests catch logic bugs before deployment:

- **Positive cases:** inputs satisfying conditions → right output.
- **Negative cases:** benign or unrelated operations → no false alerts.
- **Boundary cases:** time windows, thresholds, duplicates, missing fields, out-of-order events.
- **Suppression cases:** allowlists/exceptions apply only to valid scopes and expire on schedule.

Do not write unit tests solely so a rule “always passes” on one fixture. Changing schemas, roles, or event paths can silently break live detection; pair with integration and end-to-end tests.

### 9.2. Synthetic Injection vs. Live Behavior Testing

**Synthetic event injection** tests parsers/detections without risky operations. However, injecting straight into a normalized index **skips upstream layers** (event generation, collection, transport). Reports must state the injection point explicitly.

**Authorized behavior simulation** tests real event sources, requiring Rules of Engagement (RoE), isolated environments, test actors/data, and rollback plans. Assessing a detector never requires destructive actions, real takeovers, or exfiltrating real data; use audit canaries and harmless scenario equivalents.

### 9.3. Testing Detection Pipeline Resilience

A detection working only when every component is healthy can fail when logs lag or a collector restarts. In an approved lab or staging environment, test:

1. Small event batches with **slight source clock skew**.
2. Out-of-order events, retries, or duplicate correlation IDs.
3. Events missing optional fields.
4. Temporary collector disconnect followed by recovery and replay per system semantics.
5. Temporary enrichment service failure; rules must behave deterministically when asset/change context lookup fails.

For each case, criteria may require **accurate detection**, **degraded with alert**, or **incomplete with trace**. Do not demand every failure succeed seamlessly; what matters is that the system never silently reports false safety.

## 10. Rule Evaluation: Positive, Negative, False Positive, and False Negative

**Detection quality** and **coverage** relate but differ. A rule may cover many behaviors while generating unmanageable false alerts; a highly accurate rule may cover only one narrow variant of a threat scenario.

Given a reliably labeled test dataset:

| | Truly Target Behavior | Truly Non-Target Behavior |
|---|---|---|
| **Detector alerts** | True Positive (TP) | False Positive (FP) |
| **Detector silent** | False Negative (FN) | True Negative (TN) |

Common metrics:

\[
\text{Recall}=\frac{TP}{TP+FN}
\]

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

\[
\text{False Positive Rate}=\frac{FP}{FP+TN}
\]

**Recall** measures detection capability across tested positive scenarios; **precision** measures true positive proportion among alerts; **false positive rate** measures negative scenarios flagged erroneously. They are **not interchangeable** and only carry meaning when test sets are representative with consistent labeling.

### 10.1. Calculation Example

A lab test suite contains:

- 20 target behavior cases; 17 alert → `TP=17`, `FN=3`.
- 80 benign behavior cases; 4 false alerts → `FP=4`, `TN=76`.

Then:

\[
\text{Recall}=\frac{17}{20}=85\%
\]

\[
\text{Precision}=\frac{17}{17+4}\approx80.95\%
\]

\[
\text{False Positive Rate}=\frac{4}{80}=5\%
\]

This reflects **quality on that specific test set**, not “85% coverage of all real-world attacks”. Untested scenarios, prevalence of benign activity, real attack rates, and environmental drift all affect live performance.

### 10.2. Metric Pitfalls

- **Base rate:** in live operations, attacks can be rare; a tiny false positive rate still produces many false alerts amidst massive benign traffic.
- **Ground truth:** analysts may lack data to label an alert TP/FP. Never force `inconclusive` into FP.
- **Alert deduplication:** 50 raw events may yield one alert; standardize the unit of measurement (event, incident, or detection scenario).
- **Suppression:** silencing alerts by disabling rules inflates apparent precision while shrinking coverage.
- **Untested variants:** recall on fixed test sets can look high even when attackers switch techniques or sources alter schemas.

Quality reports should therefore accompany metrics with **coverage matrices, sample sizes, test definitions, revisions, and unlabeled data counts**, rather than a single aggregate “accuracy” number.

## 11. Building Coverage Measurement Models with Transparent Denominators

No single “global detection coverage percentage” accurately reflects all risk. Every metric must specify **unit**, **scope**, **pass criteria**, and **timeframe**.

### 11.1. Scenario-Level Validated Coverage

Let `S` be the set of threat/use-case scenarios **selected and approved for the assessment period**. Each scenario has test cases, pass criteria, and scope. Then:

\[
C_{\text{scenario}}=
\frac{\left|\{s\in S:\ s\ \text{verified passing in period}\}\right|}
{|S|}\times100\%
\]

This metric **does not measure all possible threats**, only the set `S`. When `S` is empty, there is no meaningful ratio; report “scope/test universe undefined” rather than 100%.

### 11.2. Asset × Scenario Coverage

When the same behavior is required across multiple assets, use **(asset, scenario) pairs** as the unit:

\[
C_{\text{asset-scenario}}=
\frac{\text{applicable pairs with valid PASS evidence}}
{\text{total in-scope pairs to check}}\times100\%
\]

For example, 5 cloud accounts and 4 applicable detection scenarios yield 20 pairs. If 12 pairs hold end-to-end PASS evidence, 3 fail, 2 are inconclusive, and 3 are untested, validated coverage = `12/20 = 60%`.

Enabling all 4 rules does not make all 20 pairs PASS. Exclude **not applicable** pairs only with documented justification and approval—never drop hard-to-test pairs arbitrarily to boost scores.

### 11.3. Risk-Weighted Coverage

When prioritizing risk, weights `w_i` can be assigned to each use case/unit before measuring. Illustrative formula:

\[
C_{\text{weighted}}=
\frac{\sum_i w_i\,p_i}{\sum_i w_i}\times100\%
\]

Where `p_i=1` if verified passing per criteria, otherwise `p_i=0`. Weights must be defined by the risk owner/program, justified, and version-controlled. Never use weighting to hide a critical unmonitored risk; report **critical gaps** separately.

### 11.4. Illustrative Results Table

| Detection Scenario | Units to Verify | Validated | Failed | Inconclusive | Untested |
|---|---:|---:|---:|---:|---:|
| Risky logins | 5 IdP/app integrations | 4 | 0 | 1 | 0 |
| Privilege changes | 5 cloud accounts | 3 | 1 | 0 | 1 |
| Disabling logging | 5 cloud accounts | 2 | 1 | 1 | 1 |
| Anomalous data downloads | 5 storage groups | 3 | 1 | 0 | 1 |
| **Total** | **20** | **12** | **3** | **2** | **3** |

Validated coverage is **60% across 20 required units**. These figures are **hypothetical** to teach the method, not results from a real system. Operationally, every cell links to specific test runs and evidence.

### 11.5. Supplementary Metrics to Track

| Metric | Use | What to Avoid |
|---|---|---|
| **Telemetry source coverage** | Log sources/assets collecting required events in scope | Treating “agent online” as complete events |
| **Schema completeness** | Share of events with required fields properly typed | Ignoring totally absent sources by measuring only received events |
| **Validated scenario coverage** | Passing tests over defined scenario set | Calling it detection rate across all attacks |
| **Mean/percentile detection delay** | Measure `t2 - t0` by event type | Measuring only fast alerts and excluding timeouts |
| **Alert delivery success** | Alerts reaching right channels/runbooks per tests | Confusing with rule matching |
| **Detection failure / telemetry outage** | Count of degraded use cases and blind durations | Hiding incidents behind zero alerts |
| **False positive burden** | Alerts closed as FP by use case, analyst hours spent | Optimizing only by silencing alerts |
| **Coverage debt age** | Age of unresolved gaps by risk | Counting tickets instead of real impact |
| **Validation freshness** | Days since last test, rule/pipeline revisions | Keeping PASS when underlying data changed without retest |

**Note:** “rules enabled” is an inventory metric, “logic tests pass” is rule-quality evidence, and “end-to-end detection on real in-scope assets” is validated coverage evidence. Never average distinct units into a single number without explanation.

## 12. Identifying and Prioritizing Detection Gaps

A **detection gap** is the shortfall between defined detection requirements and currently verified capability. Gaps can occur at any pipeline layer or in threat scenario definition itself.

### 12.1. Root-Cause Classification

| Gap Type | Symptom | Expected Remediation |
|---|---|---|
| **Threat modeling gap** | High-risk asset lacks detection use cases | Build scenarios, requirements, owners, and tests |
| **Inventory gap** | New account/tenant/workload omitted from scope | Onboard to inventory, map owners, update test universe |
| **Collection gap** | Source emits insufficient events or is disabled | Configure audits, grant collector rights, verify event sources |
| **Transport/retention gap** | Events dropped, delayed, kept too briefly, or misindexed | Fix pipelines, queues, storage, retention |
| **Schema/enrichment gap** | Key fields null, mistyped, mismapped, or wrong owner | Contract tests, parser versioning, mappings, data-quality alerts |
| **Detection design gap** | Missing logic for risky behavior or poor thresholds | Design new rules and tests from threat scenarios |
| **Rule deployment gap** | Rule sits in repo disabled or missing from target account | Fix deployment, environment bindings, policy enforcement |
| **Test evidence gap** | Rule looks active but untested in period or post-change | Retest; never mark validated before evidence exists |
| **Alert routing gap** | Signals created properly yet tickets/on-call miss them | Fix routing/escalation, test delivery |
| **Response gap** | Alerts exist yet lack runbooks, owners, or investigation access | Assign owners, add runbooks, verify response |

Classification routes tasks accurately: cloud teams fix audit source permissions; data engineering fixes parsers; detection engineering writes rules; SOC owners fix runbooks and triage. Never tell analysts to “increase coverage” generically without identifying the failing layer.

### 12.2. Risk-Based Prioritization

A gap warrants higher priority when it:

1. Involves **critical assets or sensitive data**.
2. Covers behaviors with **high potential impact** and feasible access paths.
3. Lacks strong preventive or compensating controls while post-incident forensics depend on logs.
4. Affects multiple accounts, regions, tenants, or services.
5. Connects to past incidents, audit findings, or relevant threat intelligence.
6. Exceeds policy gap age and risks being neglected.

For instance, losing detection for **disabling audit logging in production accounts** usually outranks a low-priority detection in a sandbox. Yet “having a preventive control” does not automatically waive detection; detection or control-monitoring mandates depend on risk policy.

### 12.3. Sample Detection Gap Record

```yaml
gap_id: DET-GAP-EXAMPLE-021
control_id: DET-IAM-02
risk_id: R-IAM-02
scope:
  environment: production
  account: PROD_ACCOUNT_02
  behavior: privileged_role_grant
classification: collection_gap
observation: "Required IAM audit events unavailable in SIEM"
evidence:
  - "collection-health-2026-11-28.json"
  - "test-run-iam02-lab-07.json"
impact: "Unable to validate detection on this account"
owner: cloud-platform-team
priority: high
target_condition: "IAM event collected and end-to-end detector tested"
compensating_control: "Change approval and provider audit review"
retest_required: true
status: open
```

All values are **examples**, not real findings. When telemetry or tests are absent, records must state “unverifiable” rather than claiming presence or absence of intrusion.

### 12.4. Exception Status and Scope Reduction

Sometimes a detector cannot be deployed yet: a cloud source lacks the required event, data-event costs are prohibitive, or datasets face privacy restrictions. The program may then:

- Select a useful substitute signal while documenting **weaker detection capability**.
- Apply preventive/compensating controls and increase manual reviews.
- Assign an owner, expiration, review conditions, and record residual risk.
- Scope assurance conclusions strictly to observable behaviors.

**An approved exception does not turn a detection gap into PASS.** Report open gaps and accepted risks separately. If an asset is genuinely out of scope, *not applicable / out of scope* requires justification and approval—never drop it from the denominator just to inflate ratios.

## 13. Detection-as-Code and Rule Lifecycle Management

**Detection-as-code** manages detection rules as version-controlled, tested, traceable deployment artifacts. It clarifies **which rule runs where, who reviewed it, and under what conditions**.

### 13.1. Sample Rule Declaration

This is **pseudoconfiguration**, not a schema runnable directly in a SIEM:

```yaml
id: DET-IAM-02
title: "Unexpected privileged role grant"
version: 3
owner: detection-engineering
risk_id: R-IAM-02
scope:
  environments: [production, staging]
  accounts: inventory_group_privileged_cloud_accounts
required_sources:
  - cloud_iam_audit_events
required_fields:
  - event_id
  - event_time
  - actor.id
  - target.principal_id
  - target.role
  - outcome
  - account_id
logic:
  type: privileged_role_grant_without_approved_change
  actions_reference: approved_privilege_grant_action_set
output:
  category: iam_privilege_change
  queue: security_operations
tests:
  positive: [IAM02-P1, IAM02-P2]
  negative: [IAM02-N1, IAM02-N2, IAM02-N3]
  failure: [IAM02-E1, IAM02-E2]
validation:
  required: end_to_end
  environment: authorized_lab
```

Fields like `type` and `logic` describe intent only. Platforms differ in query languages, config APIs, telemetry sources, and scheduler/alerting engines; real use requires writing platform-specific logic and verifying mappings against vendor documentation.

### 13.2. Pull Requests and Quality Gates

A rule change should include:

1. **Rationale:** which threat scenario/risk is new or updated, and expected coverage gain?
2. **Data sources:** which sources, fields, schema versions, and pipeline updates are needed?
3. **Query/logic:** thresholds, time windows, grouping, suppression, exemptions.
4. **Test fixtures:** positive, negative, boundary, and failure cases.
5. **Test outcomes:** pass/fail, tools, commits, test runs, logs, and alerts.
6. **Performance/cost:** query scaling, frequency, retention, and query scope.
7. **Deployment:** approvers, rule revision, environment bindings, and rollback plan.
8. **Ownership:** SOC, detection engineer, and on-call contact.

**Quality gates must not rely solely on query compilation.** A syntactically valid query referencing a nonexistent field or wrong dashboard index still detects nothing.

### 13.3. Preventing Changes from Breaking Coverage

Changes that must trigger retesting:

- Parser/field mappings, normalization, and event transport.
- IdP, cloud API, agent, runtime, or log source upgrades.
- Rule threshold, correlation logic, suppression, or time window edits.
- Asset inventory, role taxonomy, environment, or access policy changes.
- Routing, ownership, alert deduplication, or runbook edits.
- Adding/retiring a business feature introducing new threat scenarios.
- Adjusting data retention or sampling.

A previously `VALIDATED` rule can shift to **DEGRADED or EXPIRED** when these factors change without retesting. Track **last-tested revision** so “tested last year” is never mistaken for “assured today”.

### 13.4. Continuous Synthetic Canaries

Periodic **canaries** can safely generate representative event types carrying test IDs expecting corresponding rule/routing signals. Missing alerts within deadlines signal **detection health degradation**, rather than silently skipping a run.

Canaries must be clearly marked as **authorized test activity** so analysts do not confuse them with real incidents. However, suppressing all canaries via allowlists can hide broken rules. A balanced design routes canary alerts to a dedicated test channel or measures signals prior to routing/suppression, with timing criteria and independent monitoring.

Canaries do not replace full threat-scenario testing: one small event does not prove a detector handles multi-step real attacks, varied assets, or technique variants.

## 14. Detection Coverage Evidence for Audits and Assurance

Evidence must let an independent reviewer verify: **what conditions were tested, on which assets, when, what actually happened, and what limits apply to the conclusion**.

### 14.1. Minimum Evidence Package

| Category | Information to Retain |
|---|---|
| **Context** | Service, risk/control ID, threat scenario, asset, scope, owner |
| **Environment/version** | Account, region, asset inventory snapshot, rule commit, parser/source version, timestamp |
| **Prerequisites** | Event sources, required fields, logging config, pipeline health, retention |
| **Test design** | Positive/negative cases, preconditions, lab authorization, expected behavior |
| **Execution** | Run ID, authorized test action, timestamps, inputs/fixtures, rollback |
| **Raw & normalized events** | Event ID, sanitized payloads, field mappings, and correlation |
| **Detection output** | Rule evaluation, signal/alert ID, severity, data fields, timings |
| **Routing & response** | Destination, ticket/on-call, acknowledgement, runbook when in scope |
| **Assessment** | PASS/FAIL/INCOMPLETE, rationale, confidence, limitations, reviewer |
| **Follow-up** | Gaps/tickets, fixes, revalidation, exceptions, and expirations |

### 14.2. Example Manifest for a Verification Run

```yaml
evidence_id: DET-EV-LAB-008
service: SECURITY_SECURITY_ASSURANCE
control_id: DET-IAM-02
risk_id: R-IAM-02
collected_at: "2026-11-28T04:45:00Z"
scope:
  environment: authorized_lab
  account: LAB_ACCOUNT_01
  source: demo-cloud-audit
  scenario: privileged_role_grant
detection:
  rule_id: DET-IAM-02
  rule_revision: example-rule-commit-abc123
  parser_revision: example-parser-v4
  source_configuration: example-audit-policy-v2
tests:
  - id: IAM02-P1
    mode: authorized_behavior_simulation
    event_id: evt-demo-iam-2001
    expected: alert_created_and_routed
    observed: alert_created_and_routed
    alert_id: alert-lab-471
    outcome: pass
  - id: IAM02-N1
    mode: benign_negative_control
    expected: no_high_priority_alert
    observed: no_high_priority_alert
    outcome: pass
metrics:
  ingestion_delay_seconds: 9
  detection_delay_seconds: 34
  routing_delay_seconds: 3
artifacts:
  - "events/iam02-raw-redacted.json"
  - "events/iam02-normalized-redacted.json"
  - "rules/iam02-config-snapshot.json"
  - "alerts/iam02-alert-redacted.json"
  - "routing/iam02-test-ticket.json"
assessment:
  status: validated_for_tested_scope
  reviewer: security-assurance-reviewer
limitations:
  - "Production accounts were not exercised"
  - "Only a subset of privileged grant actions tested"
```

This is a **synthetic manifest** guiding record structure. Never report latency numbers, alert IDs, PASS results, or risk evaluations as observed facts before running actual tests.

### 14.3. Traceability Chain: Control → Finding → Remediation

```text
Risk R-IAM-02
  → Detection requirement DET-IAM-02
  → Threat scenario / behavior / scope
  → Telemetry prerequisites
  → Rule revision + deployment
  → Test case IAM02-P1 / IAM02-N1
  → Raw event → normalized event → alert → ticket
  → Evidence review / validated coverage decision
  → Gap or remediation ticket (if any)
  → Retest run on new rule/parser/asset revision
```

A requirement counts as “coverage evidenced” when records let reviewers trace **from requirement to actual observed outcomes**. A screenshot of a single SIEM page lacking rule IDs, events, environment, timestamps, and interpretation rarely suffices for reviewer sign-off.

### 14.4. Protecting Evidence and Integrity

Logs may include IPs, user IDs, emails, payloads, URLs, tokens, or personal data. Evidence packages must follow **classification, data minimization, access control, and retention**:

- Use **synthetic principals/assets** in exercises; mask credentials and personal data.
- Restrict access to originals where policy allows retention; provide sanitized copies to reviewers.
- Document which copy was hashed and when sanitization occurred; restrict edits and audit read access.
- Ensure attackers able to alter logs or reports cannot simultaneously alter reference checksums.
- Protect detection rules, allowlists, thresholds, and sensitive investigative events from over-sharing; “auditor transparency” is no excuse to publish every detail broadly.

An evidence hash **only verifies consistency** against a reference value; it does not prove event origin, parser correctness, or test trustworthiness. Those require checking sources, run metadata, and reviews.

### 14.5. Assurance Conclusions Must Not Overgeneralize

An appropriate phrasing:

> “In lab account `LAB_ACCOUNT_01`, rule `DET-IAM-02` revision X detected the privileged role grant per test case `IAM02-P1`, generated an alert, and routed successfully. Results do not confirm coverage for production accounts, other grant mechanisms, or audit-source disconnect scenarios.”

An inappropriate phrasing: “All privilege escalation behaviors are detected.” A single test case cannot justify such a claim.

## 15. Monitoring the Health of the Detection System Itself

The detection system is itself an **asset needing monitoring**. A dangerous blind spot occurs when **alerts vanish because telemetry broke**, rather than because suspicious activity ceased.

### 15.1. Conditions Requiring Independent Monitoring

| Component | Indicator to Detect | Monitoring Measure |
|---|---|---|
| Collector / agent | Offline, stopped sending, abnormal CPU/memory/queue | Heartbeats, freshness, inventory reconciliation |
| Cloud audit integration | Missing rights, logging disabled, un-onboarded new account | Config compliance, event health, API error metrics |
| Transport | Persistent backlog, rising retries, data loss | Queue lag, dead-letter monitoring, transport errors |
| Parser | Parse error rate, abnormal nulls, schema shifts | Contract checks, null/type metrics, sample comparisons |
| Detection scheduler | Queries not running, rules disabled, job timeouts | Job health, run history, expected execution windows |
| Alert pipeline | Alerts created yet undelivered, ticket API errors | Delivery receipts, synthetic routing tests |
| Data retention | Data purged early or unsearchable indexes | Retention audits, query probes |
| Time sync | Clock skew, implausible `event_time` | Skew metrics, source clock health |

**Principle:** a failure in the primary detection engine should not rely solely on rules inside that same engine to be detected. Use independent monitors, watchdogs, control-plane audits, external health checks, or fallback channels based on architecture and criticality.

### 15.2. “No Events” Signals Require Context

Zero events can be normal in a low-activity system. Distinguishing **abnormal silence** requires knowing:

- Which sources have expected volumes and valid variance ranges?
- Does the system have maintenance schedules or batch sources?
- Should periodic heartbeats/canaries have appeared?
- Did inventories, agents, sampling, or log levels change?
- Is the source running while the collector failed, or did the source genuinely emit nothing?

For high-risk systems, **positive evidence of telemetry health** (trusted heartbeats or test events) beats merely seeing zero errors on a dashboard.

### 15.3. Resisting Log Tampering

Privileged actors or compromised workloads may try to disable logs, edit rules, shorten retention, or skew clocks. Security assurance should verify:

1. Are permissions to edit log configs, detection rules, and suppressions restricted and audited?
2. Are logs shipped to storage protected from the very actors being monitored?
3. Do independent events or monitors catch disabled rules, collectors, or pipelines?
4. Can change history be investigated and approved configs restored?

Do not assume a system detects every form of log tampering. What matters is documenting **residual risk** when the same person can alter log sources, rules, and test evidence.

## 16. Operating Detection Coverage as a Continuous Program

Coverage shifts with risks, architecture, collection pipelines, and adversary behavior. Testing once at release does not maintain assurance months later.

### 16.1. Recommended Operational Cycle

```text
1. Asset inventory and risk classification.
2. Update threat scenarios and security requirements.
3. Design use cases, detection conditions, and telemetry contracts.
4. Deploy sources/collectors/parsers/rules under change control.
5. Run authorized unit, integration, and end-to-end tests.
6. Record evidence, coverage status, owners, and validation timestamps.
7. Measure operations: data quality, detection delay, FP burden, routing.
8. Open gap tickets for FAIL / INCONCLUSIVE / UNTESTED.
9. Remediate, retest, and update runbooks/exceptions.
10. Review periodically or when threats/assets/rules/schemas change.
```

### 16.2. Suggested Responsibility Assignment

| Role | Responsibilities |
|---|---|
| **Asset/service owner** | Supplies inventory, threat context, scope, and app event semantics |
| **Platform/cloud team** | Audit sources, agents/collectors, access rights, logging configs, and pipelines |
| **Detection engineering** | Rule logic, parser contracts, test fixtures, versioning, quality gates |
| **SOC / SecOps** | Alert triage, routing, runbooks, response, and feedback on noise/misses |
| **Threat intelligence / threat modeling** | Prioritizes scenarios, observable behaviors, and risk assumptions |
| **Security Assurance** | Defines coverage criteria, verifies evidence, tracks gap status, quality reviews |
| **Risk owner** | Approves exceptions and unmitigated risks within authority |
| **Audit / compliance** | Audits traceability, scope, evidence, decisions, and follow-ups |

A use case without a **detection owner** and **response owner** easily gets forgotten after staff or infrastructure changes. Establish handoff procedures whenever rule ownership shifts.

### 16.3. Detection Service Levels

Not every threat scenario demands identical detection speed. Organizations can define risk-based **SLOs**, for example:

- For critical controls, target alert creation within minutes of an event and routing within on-call response limits.
- For periodic investigative behaviors, hourly windows may fit if risk and response capacity permit.
- For inherently delayed batch sources, criteria must reflect real technical limits rather than citing seconds-level SLOs without measurement paths.

SLOs must specify **measurement start/end points, percentiles, scope, test timeout handling, and degraded-system behavior**. For example, an alert generated after 45 minutes cannot count as “under 5 minutes” merely because the rule engine ran in 2 seconds post-ingest.

### 16.4. When Does Evidence Expire?

A `VALIDATED` status must be re-evaluated when:

- New assets, accounts, regions, tenants, or event sources are added.
- Parsers/schemas, log levels, or retention change.
- Rule thresholds/suppressions or correlation logic are adjusted.
- SIEM platforms migrate or alert routing changes.
- Threat models reveal untested attack paths.
- Test evidence ages past policy limits.
- Incidents or purple-team exercises reveal missed in-scope cases.

Every minor change does not require re-running every test; use **impact analysis** to select appropriate tests. Still, records must track which coverage remains valid versus pending revalidation.

## 17. Practical Exercise: Designing and Verifying Detection Coverage

**Context:** the Security Assurance team is evaluating detection capability for an order-management service using cloud IAM, IdP, APIs, and object storage. An authorized test SIEM/lab is available; operations supplies a source inventory, event schemas, a test detector, and a sandbox alert channel.

### 17.1. Part A — Designing Coverage

1. Choose **three priority threat scenarios** from IAM privilege changes, authentication anomalies, data exports, disabling audit logs, or unauthorized deployments.
2. For each scenario, define security requirement, owner, assets, and in-scope environments.
3. Build a **scenario × asset/role/source** matrix specifying applicable and non-applicable combinations.
4. Identify **required event fields** and trusted sources for principal, target, outcome, and timestamp.
5. Pick a measurement model: scenario-level coverage or asset-scenario coverage; publish the denominator before executing.

### 17.2. Part B — Writing Tests

1. Draft a **positive case** producing the target signal via synthetic events or harmless lab behavior.
2. Draft at least two **negative cases**: legitimate activity and events failing conditions.
3. Add a **failure case** such as missing field, collector outage, or broken alert routing.
4. Specify injection point: raw source, collector, normalized index, or rule engine. Clarify which layers are tested versus bypassed.
5. Define expected outputs separately for the **detector** and **alert delivery**.
6. Specify SLO deadlines, how `t0`, `t1`, `t2`, and `t3` are measured, and timeout conditions.

### 17.3. Part C — Collecting Evidence

1. Run tests in the authorized environment; record source ID, test actor, and timestamps.
2. Locate raw events, normalized events, rule evaluations, alerts, and tickets/routing targets.
3. Tie evidence to a run ID, rule revision, parser revision, and account/resource ID.
4. Record `PASS`, `FAIL`, or `INCOMPLETE` for each check with justification.
5. If the detector stays silent, trace hop by hop to pinpoint the root cause—**never assume** a rule false negative automatically.
6. Create at least one detection gap ticket with owner, priority, target condition, and retest criteria.

### 17.4. Part D — Calculating and Interpreting Coverage

Suppose the team defines 12 required (scenario × asset) units to verify:

- 7 units have valid PASS evidence.
- 2 units FAIL.
- 1 unit is INCOMPLETE due to missing logs.
- 2 units are untested.

Validated coverage within scope is:

\[
\frac{7}{12}\times100\%\approx58.33\%
\]

Reports must state **7 PASS / 2 FAIL / 1 INCOMPLETE / 2 UNTESTED**, rather than rounding to “58% of attacks detected”. After fixing the log source and retesting, re-evaluate using the same denominator or note scope changes explicitly.

### 17.5. Submission Worksheet

```markdown
# Detection Coverage Assessment

Scope / period / asset inventory revision:
Threat scenarios / risk IDs:
Control IDs and expected behavior:
Applicable scenario-asset units (denominator):

Required event sources and field contract:
Collector/parser/index/rule revisions:
Rule owner and response owner:
Test environment / authorization:
Positive / negative / failure test IDs:

Raw event and normalized event references:
Detection signal and alert references:
Routing result and acknowledgement:
Event / ingest / detection / delivery timestamps:
Observed versus expected:

PASS / FAIL / INCOMPLETE / UNTESTED:
Validated count and metric formula:
False-positive and false-negative test results:
Coverage limitations and evidence freshness:
Gap ticket / priority / owner / SLA:
Remediation and revalidation criteria:
Reviewers and risk acceptance (if applicable):
```

**Pass criteria:** learners present threat-to-detection and detection-to-telemetry maps, accurate denominators, control and failure tests, full `event → rule → alert → routing` chains, accurate root-cause gap classifications, and scoped conclusions.

## 18. Common Mistakes and How to Avoid Them

| Mistake | Why It Is Wrong | Improvement |
|---|---|---|
| Counting enabled rules as detection coverage | Rules may overlap, target wrong scope, or miss real events | Measure by scenario/asset with validation evidence |
| Assuming logs mean detection exists | Parsers, fields, or use cases may be missing | Verify pipelines and alert logic |
| Tagging ATT&CK and claiming full coverage | One technique has many variants and execution paths | Write test cases and scopes per critical mapping |
| Testing only synthetic events injected directly into SIEM | Bypasses real event generation and collectors | Add end-to-end tests on authorized assets |
| Running only positive tests | Rules may fire alerts on everything | Add negative/boundary tests; measure FP burden |
| Running only negative tests | Fails to prove rules catch real risks | Include positive controls emitting valid signals/events |
| Blaming missing-event errors on rule false negatives | Cause may lie in collection or parsing | Diagnose hop by hop |
| Measuring latency only after ingestion | Ignores shipping time to the SIEM | Measure from source event through alert and routing |
| Treating no alerts as no attacks | Telemetry may be broken or unmapped | Monitor health and report coverage gaps |
| Marking newly deployed untested rules PASS | No behavioral evidence exists | Keep DEPLOYED_UNTESTED until validated |
| Using broad suppressions to cut false positives | Increases risk of missing attacks | Scope narrowly with expirations and tests |
| Extrapolating one PASS test to all regions/tenants | Untested variants and assets remain unverified | Scope conclusions to tested actor, action, asset, environment |
| Omitting policy/rule/parser revisions | Unclear which version passed testing | Tie evidence to revisions and trigger retests |
| Reporting a percentage without a denominator | Hides untested assets and threats | Publish test universe and PASS/FAIL/INCOMPLETE/UNTESTED |
| Gaming coverage by dropping hard-to-test assets | Looks good on paper while risk remains | Manage exceptions with explicit scope approvals |
| Putting tokens/passwords into reports | Creates data exposure risk | Redact, minimize data, enforce access controls |
| Equating alert delivery with incident response | SOC may miss, ignore, or fail to investigate | Test routing, runbooks, and acknowledgements separately |
| Not monitoring the detection system itself | Broken pipelines produce silent dashboards | Use canaries, independent health checks, and gap alerts |

## 19. Summary

**Detection coverage** is not log or rule counts, but the extent of **trustworthy evidence** that a system observes and detects defined threat behaviors across specific assets and conditions. This chain runs **threat scenario → security requirement → telemetry source → collection/schema → detection logic → signal/alert → routing/response → evidence → remediation/retest**.

For **SECURITY_SECURITY_ASSURANCE**, a valid conclusion publishes **coverage denominators, test methods, rule and source revisions, timestamps, verification results, and unassessed gaps**. Continuous assurance monitors telemetry health, detection gaps, test false positives/negatives, latency, and response quality; whenever systems or risks change, logic must be updated and re-verified. **Evidence of detection limitations is just as vital as evidence of a successful detection**, enabling honest and auditable security decisions.

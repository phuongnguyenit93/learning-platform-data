# Detection Coverage: Proving Detection Capability Against Threat Scenarios

## 1. What Is Detection Coverage?

**Detection coverage** describes **the extent to which an organization can detect critical behaviors and threat scenarios within a defined scope of assets, environments, and timeframe**, backed by corresponding test and operational evidence.

An organization with 500 SIEM rules can still miss unauthorized admin privilege grants in cloud production; conversely, an organization with 30 risk-driven rules backed by complete data, thorough tests, and active responders can protect critical scenarios far more effectively. Therefore, **rule count is not a direct measure of coverage**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is evidence-based evaluation that security controls meet requirements—from risk analysis to testing, auditing, finding handling, and remediation verification. For detection engineering, questions do not stop at "is the rule turned on?" but include:

1. Which threat scenarios does the organization **need to detect**, on which assets and environments?
2. Which data is mandatory, and do those sources actually cover the protected assets?
3. Does detection logic have sufficient conditions, context, and ability to distinguish legitimate events?
4. How are detections tested across positive, negative, and missing-data scenarios?
5. Do alerts reach responders fast enough, carry evidence records, and get tracked through closure?

**Accurate coverage statements are always scoped.** For example: "Across the 6 identified cloud/Kubernetes production scenarios, 3 have detections successfully tested in the past 30 days; 2 have only partial evidence chains; 1 lacks data." You cannot extrapolate from that to "we detect 50% of all cloud attacks."

## 2. Distinguishing Detection Coverage from Related Concepts

| Concept | What Does It Answer? | Example | Limitation |
| --- | --- | --- | --- |
| **Telemetry coverage** | Is required data collected from in-scope assets? | 20/24 cloud accounts have management audit logs | Having logs does not prove a specific behavior is detected |
| **Detection logic coverage** | Does logic exist matching the scenario? | Rule identifies IAM trust changes outside allowlist | A rule existing does not prove it executes accurately |
| **Validated detection coverage** | Does the scenario have working data, rules, tests, and outputs? | Canary event is detected and creates an accurate alert | Tests are scoped; no guarantee over every variant |
| **Response coverage** | Do alerts have owners, playbooks, and active handling paths? | Alert reaches SOC, gets triaged, and opens a finding | Having response does not prove all scenarios are detected |
| **Security-control coverage** | How far have preventive/security controls been assessed? | Admission policy blocks privileged Pods | Successful blocking is prevention, not proof detection works |
| **ATT&CK mapping coverage** | Which techniques are rules or scenarios mapped to? | A rule tagged with a privilege-escalation technique | Tagging a technique does not mean covering every variant |

**Monitoring gaps** and **detection gaps** are related yet distinct. A monitoring gap may be a missing source or missing visibility at one pipeline stage. A detection gap is the inability to recognize a critical threat scenario at the required level—caused by monitoring gaps, missing logic, failed tests, or unrouted alerts.

For example: cloud audit logs reach the SIEM, yet the rule checks only IAM role creation while ignoring trust policy updates. Telemetry may suffice for the update event, yet detection still suffers a logic gap.

## 3. Conditional-Chain Coverage Model

A scenario is recognized as **coverage-verified** only when essential conditions all hold valid evidence.

```mermaid
flowchart LR
    A["In-scope threat scenario"] --> B["Asset and identity inventory"]
    B --> C["Source telemetry and accurate data"]
    C --> D["Parser, schema, and detection logic"]
    D --> E["Test results"]
    E --> F["Accurate finding / alert"]
    F --> G["Owner, triage, and action"]
    G --> H["Assurance evidence and retesting"]
    X["Baselines, freshness, exceptions"] -.-> B
    X -.-> C
    X -.-> D
    X -.-> E
    X -.-> H
```

Evaluate each condition separately:

- **Threat-scenario applicability:** does the scenario apply to actual assets and access paths?
- **Asset scope:** are all relevant assets/identities identified from a trustworthy inventory?
- **Telemetry readiness:** do event emitters, collectors, parsers, and stores supply required fields within required latency?
- **Analytic readiness:** does logic work on current schemas and data values, with approved exception handling?
- **Test validation:** do positive, negative, missing-source, and bad-data tests confirm proper scope?
- **Operational readiness:** do findings reach responders with sufficient context for evaluation and proper escalation?
- **Evidence readiness:** are rule state, data sources, test inputs, outputs, and assessment timestamps traceable?

If only some conditions are met, record **PARTIAL** in the coverage governance table with explicit reasons. When evaluating a control against a baseline, apply clear rules for **PASS / FAIL / UNKNOWN / EXCEPTION / NOT_APPLICABLE**; *PARTIAL* is a scenario progress/coverage label that should never be automatically rolled into PASS.

## 4. Choosing the Denominator: Do Not Start from the SIEM Rule List

Coverage is meaningful only when **the denominator is the set of critical scenarios requiring detection**, defined independently of existing rules. Using existing rules as the denominator hides unimagined scenarios so they never appear as gaps.

How to build the scenario list:

1. **Start from assets and security objectives:** data stores, IAM, CI/CD, control planes, secret managers, workloads, networks, and backups.
2. **Identify threat paths:** compromised credentials, overly broad federation trust, privilege escalation, lateral movement, log deletion, image tampering, unauthorized data access.
3. **Consult threat intelligence and behavioral knowledge:** incident history, abuse cases, threat modeling, and MITRE ATT&CK where appropriate.
4. **Write scenarios in testable language:** subject, action, resource, risk condition, and expected detection outcome.
5. **Assign priority and scope:** environment, platform version, app cohort, potential damage, and likelihood.
6. **Assign owners and review cadences:** architecture shifts, new vulnerabilities, or fresh threat intelligence may add scenarios.

Example: "cover privilege escalation techniques" is too broad for an acceptance criterion. A concrete scenario is:

> In production cloud accounts, detect when a principal outside approved administrative channels creates or alters a policy granting broader IAM management privileges than baseline, and generate a finding for responsible owners within agreed thresholds.

Testing this scenario requires identifying which API actions cause changes, which resource policies/bindings affect effective permissions, and how approvals link. Never rely solely on the role name containing `"admin"`.

### Using MITRE ATT&CK Appropriately

MITRE ATT&CK provides a common language for describing **tactics, techniques, and behaviors**. Mapping a scenario to relevant techniques highlights which behavioral areas receive attention. However:

- One technique can have many implementations; a rule catching one variant **does not cover the entire technique**.
- One rule tagged with many techniques may still rely on a single log source; losing that source breaks the whole group.
- Technique names/IDs evolve across framework versions; store the **mapping version** and review timestamp.
- Lacking an ATT&CK mapping does not mean zero risk; assurance requirements around logging, configuration, and business fraud need dedicated scenarios.

Build a **scenario–technique–asset–telemetry–detection–test** matrix; ATT&CK is simply one reference axis to spot overlooked behavioral areas.

## 5. From Threat Scenario to Detection Objective

A clear **detection objective** defines *behavior to recognize, scope, latency, context depth, and handling ownership*.

| Component | Design Question | IAM Example |
| --- | --- | --- |
| Scenario ID | Does the check target have a stable identifier? | `DET-IAM-01` |
| Threat behavior | Which behavior must be recognized? | Policy/trust expanded beyond approval |
| Scope | Where and which targets? | Production accounts; privileged roles |
| Preconditions | What context makes the behavior risky? | Principal outside approved change channels |
| Required data | Which fields are mandatory? | Account ID, principal, operation, target, timestamp, policy diff |
| Logic | Detection conditions and exclusions? | Baseline comparison + change approval + effective policy |
| Detection SLO | When must alerts be actionable? | E.g., within 5 minutes of ingest; approved by org |
| Expected output | What must alerts contain? | Asset, actor, old/new policy, severity, ticket |
| Owner/runbook | Who investigates, what first steps? | Cloud Security/SOC and Cloud Platform |
| Validation | Which scenarios must be tested? | Positive/negative and missing-source tests |

Often a `"policy updated"` event alone is **insufficient** to conclude privilege escalation. Inspect before/after policies, effective privileges, and resource scope. One detection may fire early signals on IAM edits while downstream classification and verification establish severity.

## 6. Sample Risk-Weighted Coverage Matrix

Suppose an organization runs payment services on cloud and Kubernetes and approved these 6 scenarios. The table is an **illustrative situation**, not real measured data.

| Scenario | Situation | Risk Weight | Minimum Data Sources | Coverage Status |
| --- | --- | ---: | --- | --- |
| DET-01 | IAM principal granted extra sensitive privileges | 5 | Cloud management audit + actual IAM policies | **VALIDATED**: tested and alerting |
| DET-02 | Pipeline OIDC trust opened to unexpected branch/repo | 5 | IAM trust diff + IdP/CI context + audit | **PARTIAL**: event exists, missing condition checks |
| DET-03 | ClusterRoleBinding grants admin rights outside approved change | 4 | Kubernetes API audit + RBAC state + approval | **VALIDATED**: source-to-alert tested |
| DET-04 | Privileged Pod appears outside exception scope | 3 | PodSpec/runtime + admission/audit events | **VALIDATED**: tested across sample scope |
| DET-05 | Sensitive storage exposed publicly unintentionally | 2 | Resource policy/state + change events | **UNKNOWN**: collector lacks permissions |
| DET-06 | Account audit logging disabled or redirected | 1 | Control-plane audit + source/sink configs | **GAP**: no logic yet |

**Weights 5, 4, 3, 2, 1 are illustrative values for a hypothetical organization**, not a mandatory standard scale. The three validated scenarios are DET-01, DET-03, and DET-04. DET-02 cannot be marked covered because trust checks are missing; DET-05 lacks sufficient data; DET-06 lacks detection logic.

When a high-criticality scenario has low coverage, detection backlog priority must reflect **residual risk**, not just total gap count.

## 7. Measuring Coverage and Avoiding Misleading Ratios

Simple metrics work, provided **every metric states its denominator and calculation rules**.

### 7.1. Validated Scenario Rate

Given applicable scenario set `S` and subset `V` meeting all verification criteria:

\[
\text{Validated scenario coverage} = \frac{|V|}{|S|}\times 100\%.
\]

In the example: `|S|=6`, `|V|=3`, so **validated coverage = 3/6 = 50%**. This is a ratio within the **6 identified scenarios**, not the percentage of all attacks detectable.

### 7.2. Risk-Weighted Coverage

If each scenario `i` carries an approved weight `w_i`:

\[
\text{Risk-weighted validated coverage} =
\frac{\sum_{i\in V} w_i}{\sum_{i\in S}w_i}\times 100\%.
\]

Example: total weight `5+5+4+3+2+1 = 20`; validated group sums to `5+4+3 = 12`, so **weighted coverage = 12/20 = 60%**. That 60% holds meaning only under **this weight scale and scenario set**. Never assign arbitrary partial credit to PARTIAL items and roll them into PASS unless the organization explicitly defines and approves that scoring method.

### 7.3. Asset–Scenario Coverage

A detection passing on one cluster does not guarantee coverage across all clusters. Over applicable **(asset, scenario) pairs**, measure the proportion holding sufficient data and verification:

\[
\text{Asset-scenario coverage} =
\frac{\#\text{ validated asset--scenario pairs}}{\#\text{ required asset--scenario pairs}}\times100\%.
\]

For instance, a rule running on 4/5 production clusters while the fifth cluster ships no audit logs has **incomplete cluster coverage**. Tracking only `enabled = true` hides that blind spot.

### 7.4. Metrics That Should Not Be Conflated

| Metric | What It Measures | What It Does Not Prove |
| --- | --- | --- |
| Rule count | Number of analytic rules in repo | Whether they are accurate, complete, running, or valuable |
| ATT&CK-tag count | Number of tagged techniques | Whether every behavioral variant is detected |
| Telemetry availability | Fraction of sources emitting data | Whether logic consumes the data properly |
| Positive test pass rate | Fraction of must-detect tests passing | False-positive rate in live traffic |
| Alert delivery success | Test alerts reaching destinations | Whether responders investigated and remediated |
| Mean time to detect | Detection timing across measured events | Behavior lacking logs or missed entirely |
| Confirmed false positive rate | Rate of reviewed alerts confirmed false | Unobserved false negatives |

**Missing data** belongs visibly in reports—never drop unobservable scenarios or assets from the denominator to inflate scores.

## 8. Selecting Data and Evaluating Telemetry Readiness

A detection often demands multiple concurrent data streams:

| Threat Behavior | Primary Source | Context Source | Typical Blind Spots |
| --- | --- | --- | --- |
| IAM policy/trust changes | Cloud management audit | IAM actual state, Git diff, approval | Provider/account logging off, incomplete audit scope |
| Sensitive secret access | Secret manager audit | Identity, secret classification, workload catalog | Admin actions logged only; data-access events missing |
| Kubernetes privilege expansion | API server audit | RBAC state, user/group, tickets | Audit policy skips verbs/resources; new cluster un-onboarded |
| Privileged workload launch | Admission events + runtime PodSpec | Namespace labels, exception register | Admission grandfathers old Pods; init/ephemeral containers missed |
| Out-of-band image changes | Deployment events + runtime digest | Release manifest, registry provenance | Checking Git tags only, ignoring live image digests |
| Unusual egress traffic | Network flow/proxy/DNS | Service identity, allowlist, sensitive data | Missing flow logs in a segment or lacking request context |

**Data requirements** must reach field-level semantics. For instance, comparing IAM policy against approvals needs `actor`, `target`, change type, timestamp, policy revision, and resolved new privileges. If a parser renames `target_resource` while the rule reads the old name, ingestion reports zero errors while the analytic goes blind silently.

Log sources may apply sampling, filtering, short retention, or buffering delays. Verify event-emission configs, collectors, transport, parsers, retention, and query permissions. A `"logging enabled"` flag does not prove scenario events actually reach the detector.

### Assets Missing from Inventory

Monitoring only registered sources misses newly created assets. When modeling coverage, reconcile an **independent asset inventory** against assets visible inside the SIEM/detection pipeline. Assets lacking appropriate sources must be marked `MISSING_SOURCE` or `UNKNOWN`—never inherit coverage from other assets.

## 9. Designing Verifiable Detection Rules

A complete rule separates **preliminary signals** from **actual risk verdicts**. For example, an IAM policy update is not inherently suspicious; approved change context, privilege scope, and executing principal determine priority.

Below is a *hypothetical business specification structure*, **not out-of-the-box configuration for any SIEM**:

```yaml
detection:
  id: DET-IAM-01
  title: "Alert on IAM changes expanding sensitive privileges"
  version: "1.2.0"
  state: approved
  scope:
    environment: production
    assetKinds: [cloud-account]
  scenario:
    threat: "Privilege escalation through policy change"
    criticalAssetsOnly: true
  requiredSources:
    - cloud-management-audit
    - effective-iam-policy-snapshot
    - approved-change-registry
  requiredFields:
    - event_id
    - event_time
    - account_id
    - actor_id
    - operation
    - target_resource
    - change_revision
  decision:
    requirePolicyDiff: true
    detectNewSensitivePermission: true
    compareWithApproval: true
  onMissingData:
    assessment: UNKNOWN
    notify: Telemetry Operations
  output:
    severity: high
    owner: Cloud Security
    attachEvidence: true
  validation:
    positiveTest: "approved-lab-iam-escalation-event"
    negativeTest: "authorized-non-sensitive-policy-change"
    missingSourceTest: "missing-policy-state"
```

Fields like `criticalAssetsOnly`, `detectNewSensitivePermission`, and `change_revision` are **organization-defined conventions**. Production deployment requires identifying cloud provider APIs, schemas, effective-permission logic, approval stores, and query rights; missing policy snapshots may warrant `UNKNOWN` or separate baseline alerts.

### Illustrative SQL Over Normalized Data

Assume the SIEM exposes `normalized_cloud_events`, `policy_analysis`, and `change_approvals`. The query shows the reconciliation idea **without claiming these exact tables or columns exist in any specific cloud/SIEM**:

```sql
SELECT
    e.event_id,
    e.event_time,
    e.account_id,
    e.actor_id,
    e.target_resource,
    p.new_sensitive_permissions
FROM normalized_cloud_events AS e
JOIN policy_analysis AS p
    ON p.event_id = e.event_id
LEFT JOIN change_approvals AS a
    ON a.change_revision = e.change_revision
   AND a.account_id = e.account_id
   AND a.approval_status = 'APPROVED'
WHERE e.environment = 'production'
  AND e.event_family = 'iam.policy.change'
  AND p.new_sensitive_permissions = TRUE
  AND a.change_revision IS NULL;
```

In practice, handle time skew, idempotency, retried changes, indirect grants, expired approvals, false positives, and how "sensitive permission" is computed. **A missing approval row does not automatically prove unauthorized change** if the approval store failed or lagged synchronization; emit an investigative finding citing incomplete data.

## 10. Assessing Detection Logic Quality

Even with data present, a rule can miss behaviors for many reasons:

- **Overly narrow logic:** catches direct privilege grants only, missing role assumption, impersonation, or resource policies.
- **Overly broad logic:** alerts on routine valid admin work, causing alert fatigue and degraded handling.
- **Schema/normalization mismatch:** `actor` or `resource` renamed after a collector upgrade.
- **Faulty correlation:** joining solely on hostname while ignoring cloud resource IDs and renames.
- **Unbounded whitelists:** ignoring all actions by a service account despite compromise risk.
- **Premature conclusions:** privileged Pod rejected by admission still flagged as "running privileged Pod."
- **Timing errors:** delayed logs excluded from correlation windows, or retries generating duplicate findings.
- **Unmonitored rule drift:** policies, environments, and data evolve while analytics stay frozen.

Store **rule and parser versions** alongside test evidence. When modifying detections, compare before/after conditions to verify previously covered behaviors remain intact.

## 11. Designing Tests for Detection Coverage

To mark a scenario `VALIDATED`, produce evidence that detection **actually recognizes the defined behavior** under representative conditions. Separate test types clearly:

| Test Type | Objective | Expected |
| --- | --- | --- |
| **Positive test** | Events matching scenario are detected | Finding emitted with needed context |
| **Negative test** | Legitimate or similar activity avoids false alerts | No false alert, or appropriately low classification |
| **Boundary test** | Near-threshold or out-of-scope subjects handled properly | No misses or wildcard abuse |
| **Missing-source test** | Lost API/logs, broken parser, missing query permissions | System flags gap/UNKNOWN, never PASS |
| **Late/duplicate test** | Delayed or replayed events | Window respected, proper deduplication |
| **Cross-asset test** | Rule applies across relevant asset classes/clusters | Does not work solely in one test account |
| **Delivery test** | Alerts actually reach the right responders | Alert ID, route, and receipt proof |
| **Regression test** | Parser/rule/platform upgrades | Critical scenarios still detected |

Use **schema-valid synthetic events**, sanitized replays, or approved actions in sandboxes/staging. When tests must execute real changes, use minimal-privilege test resources with clean rollback—never create production privileges or harmful behavior just to test alerts.

Passing on a single dummy JSON proves parser/rule logic on that input only; it **does not prove real source APIs emit events** or that collectors deliver them. End-to-end tests must verify from emitter to log store, analytic, alert, and ticket.

### Illustrative Acceptance Criteria

For DET-03 (ClusterRoleBinding changes), criteria might include:

1. Both Kubernetes API audit and actual RBAC state are readable across in-scope clusters.
2. Approved test events carry `event_id` and clearly identify principal, action, and target.
3. Events arrive at the sink within the environment's latency target.
4. Active rule version detects violation scenarios and ignores valid test activity.
5. Alerts attach cluster/namespace where applicable, subject, resource, evidence, and owner.
6. Missing-source tests trigger UNKNOWN/gap alerts rather than false green states.
7. Evidence remains retrievable per retention and test schedules.

A passing test in staging **cannot certify production** if production policies, permissions, log routes, or schemas differ. Use staging to prove logic and safely supplement with source-to-sink verification in production.

## 12. Temporal Coverage Analysis and Asset Lifecycles

Coverage shifts continuously:

- New cloud accounts/regions may lack logging or SIEM onboarding.
- Ephemeral autoscaled workloads can appear and terminate between snapshot scans.
- Runtime/Kubernetes/cloud API upgrades alter schemas or event names.
- Rules get disabled to cut noise, suppressions expire, or routes lose active staff.
- Collector credentials expire, halting ingestion while old data keeps dashboards looking populated.
- New threat intelligence or real incidents reveal scenarios absent from the catalog.

Therefore, reports must bind an **assessment window**, `lastValidatedAt`, `ruleVersion`, `dataSourceVersion`, applicable asset lists, and known **telemetry outage intervals**.

Distinguish:

- **Event time:** when the source recorded the event.
- **Ingest time:** when the pipeline received it.
- **Detection time:** when the rule generated a finding.
- **Notification time:** when the alert reached the handling system/responder.

Detection latency must state measurement endpoints. Measuring event time to alert time spans ingest lag plus analytic/routing lag; unsynchronized clocks or replays can distort figures.

A detection validated 3 months ago does not automatically stay VALIDATED if clusters, IAM models, or schemas changed. Enforce **evidence expiration** and retest triggers upon relevant changes.

## 13. Evidence Record for a Validated Scenario

Useful evidence enables an independent assessor to answer: *Which scenario? Where? Which version? How tested? What were results and limits?*

```json
{
  "assessmentId": "DET-COV-2026-11-28-01",
  "scenarioId": "DET-03",
  "assetScope": ["production/cluster-a", "production/cluster-b"],
  "baselineId": "DETECTION-COVERAGE-PROD",
  "baselineVersion": "1.0.0",
  "detectionId": "K8S-PRIVILEGED-RBAC-CHANGE",
  "detectionVersion": "2.3.0",
  "testedAt": "2026-11-28T05:00:00Z",
  "testEnvironment": "controlled-production-canary",
  "requiredSources": ["kubernetes-api-audit", "rbac-state"],
  "observed": {
    "positiveTest": "PASS",
    "negativeTest": "PASS",
    "sourceToSink": "PASS",
    "alertDelivery": "PASS",
    "missingSourceTest": "PASS"
  },
  "coverageStatus": "VALIDATED",
  "evidenceRefs": [
    "evidence://detection/DET-03/test-event",
    "evidence://detection/DET-03/alert-receipt"
  ],
  "owner": "Platform Detection Engineering",
  "nextReviewTrigger": "rule-or-telemetry-schema-change"
}
```

**This is a hypothetical record**, not an actual execution result on a real system. `VALIDATED` applies strictly to **the two clusters and tests described**, excluding untested production clusters.

Real records should also archive:

- Inventory source and revision of the scenario catalog/threat model.
- Detection query version, parser version, runtime execution environment, and suppression configs.
- Raw event references or checksums, schemas, and collection permissions; never copy secrets/tokens into findings.
- Test timestamps, scope, positive/negative events, alert IDs, and ticket outputs.
- Known limitations: unsimulatable events, assets lacking read access, missing data, or staging-only tests.
- Approvers of results and owners accountable for retesting.

Protect evidence with appropriate access controls, retention, and integrity checks. Never embed raw payloads containing personal data, credentials, or customer records into widely shared reports.

## 14. Classifying Detection Gaps and Handling Exceptions

| Governance Status | When Applied? | Next Action |
| --- | --- | --- |
| **VALIDATED** | Sufficient test and operational evidence meeting approved criteria | Monitor freshness, drift, and regressions |
| **PARTIAL** | Some links exist yet are insufficient to prove the scenario | Identify missing conditions/tests |
| **GAP** | Clear absence of required logic, data, or capability | Open finding and remediation plan |
| **UNKNOWN** | Actual state unknown due to missing access, inventory, or assessment data | Gather more data; never treat as PASS |
| **EXCEPTION** | Gap has approved risk acceptance and expiration | Track compensating controls and expiry date |
| **NOT_APPLICABLE** | Scenario excluded validly under approved scope conditions | Retain rationale, evidence, and review schedule |

These are **scenario coverage governance states**. When mapping to control assessment results, organizations must explicitly define `PASS`/`FAIL`/`UNKNOWN` and `EXCEPTION` rules—avoiding collapsing all `PARTIAL` and `EXCEPTION` entries into `PASS`.

Every gap requires:

1. **Scenario ID, asset scope, risk severity, and owner.**
2. **Specific cause:** missing event type, missing data source, broken rule, missing context, failed test, or broken alert routing.
3. **Available evidence and what remains inconclusive.**
4. **Residual risk:** what an attacker could do without timely detection.
5. **Compensating controls:** preventive policies, access reviews, alternative monitoring, or temporary privilege limits.
6. **Remediation deadline, risk acceptance if applicable, and retest.**

Gaps on production control planes or secrets usually warrant higher priority than equivalent gaps on test workloads. Still, prioritize by **analyzed risk**, not merely ATT&CK technique names or popularity.

## 15. Case Study: OIDC Trust Detection Gap in CI/CD Pipelines

A team uses OIDC so pipelines deploy applications to cloud production. The baseline permits only approved workflows from specific repositories and branches to assume release roles. The SIEM has a rule detecting **new role creation**, yet lacks conditions alerting when an **existing role's trust policy is broadened**.

### What Happened?

An operational edit updated a trust policy, adding an unexpected subject. Cloud audit events reached the log store, yet fired no alert because the rule ignored policy updates or failed to parse `issuer`/`audience`/`subject` conditions. The team discovered it during a periodic IAM review.

**Coverage analysis:** telemetry may already exist, making DET-02 **PARTIAL**. If dangerous trust conditions lack a corresponding rule, it is a **logic gap**. If the rule exists yet fails to read current policy state, it is a **data/context gap**. Reconcile evidence to classify accurately.

### Verifiable Remediation

| Step | Action | Evidence to Retain |
| --- | --- | --- |
| 1. Inventory | List production roles using federation, issuers, and owners | Role/approved-subject inventory |
| 2. Reconcile | Compare current trust against baseline, change requests, and owners | Policy diffs, approvals, effective trust reviews |
| 3. Build logic | Add trust-policy change analysis checking subject/audience and asset scope | Rule version, parser fields, decision logic |
| 4. Test | Use synthetic/replay or controlled sandbox trust edits | Positive/negative test IDs and outcomes |
| 5. End-to-end | Confirm event reaches SIEM, analytic creates finding, alert reaches owner | Event/correlation IDs, alert receipt |
| 6. Prevent | Gate IAM policies via IaC/CI; restrict trust edits outside pipelines | Policy gates, owners, change-control evidence |
| 7. Retest | Reassess all in-scope roles and historical data-gap intervals | Coverage matrix, residual risks, review date |

During real incident assessment, check whether any federated sessions were issued during the exposure window, what the target role permits, and how far audit logs reach. **Seeing no assume-role events does not prove no exploitation occurred** if logs are missing or retention expired.

Once the rule is fixed, mark DET-02 `VALIDATED` strictly for tested assets and trust patterns; keep other patterns in the backlog or `UNKNOWN`.

## 16. Detection Coverage in the SDLC and Continuous Operations

| Lifecycle Point | Activity | Evidence |
| --- | --- | --- |
| Threat modeling | Add threat scenarios to catalog from architecture and risk | Scenario IDs, scope, priority, owners |
| Logging design | Specify fields, event sources, retention, pipelines | Data contracts, permission checks, coverage |
| Pull request | Review detection-as-code, logic, suppressions, parsers, schemas | Diffs, unit tests, reviews/approvals |
| Pre-deploy | Test positive, negative, and missing-source in representative environments | Test reports and expected outputs |
| Post-deploy | Verify rule active, source-to-sink, and alert routing | Runtime readbacks, canary/event IDs |
| Operations | Track rule failures, data gaps, false positives, bypasses, drift | Health metrics, alert/finding history |
| Post-incident | Compare actual attack chain against scenario catalog and fired/missed rules | Incident timelines, detection gap analyses |
| Periodic | Reassess risk-weighted coverage, evidence freshness, exceptions | Updated matrices, backlogs, decisions |

A critical activity is **regression testing upon data-source changes**: cloud providers changing event schemas, collector upgrades, or SIEM migrations can silently break old logic. Retest critical scenarios after such changes even if rule counts stay identical.

Platform/observability teams own ingestion and health; detection engineering owns logic, tests, and rule lifecycles; threat/risk owners own scope and priority; SOC/incident response owns alert handling; assurance teams verify evidence trustworthiness. Organizational titles vary, yet every scenario and every gap must have an **explicit owner**.

## 17. Dashboards and Reporting Fit for Security Assurance

A detection coverage dashboard should clearly show:

- **In-scope scenarios** by environment, asset group, risk, threat family, and catalog version.
- **`VALIDATED` / `PARTIAL` / `GAP` / `UNKNOWN` / `EXCEPTION` / `N/A`**, with counts and weights.
- **Asset–scenario coverage:** does the same detection apply across all protected accounts, clusters, tenants, and data sources?
- **Data health:** un-onboarded assets, missing event types, ingest lag, parse errors, last validated.
- **Quality and freshness:** latest tests, failing regressions, disabled rules, expired suppressions.
- **Response readiness:** alert routing tests, open findings, handling times, and owners.
- **Conclusion limits:** undefined scenarios, missing historical data, unsupported provider logs, and approved exceptions.

For example, displaying `"validated 50% (3/6), weighted 60% (12/20)"` must be accompanied by counts of `PARTIAL`, `UNKNOWN`, `GAP`, the scenario list, and verification conditions. For heatmaps, rows should represent **scoped scenarios/techniques** and columns **asset groups/environments or detection stages**; colors mean nothing unless readers know the grading criteria.

Boosting coverage scores by deleting hard scenarios from the catalog without risk analysis invalidates measurement. Denominator changes must be versioned, justified, and compared consistently across periods.

## 18. Common Mistakes

1. **Using rule count as the primary metric:** fails to reflect critical behaviors detected.
2. **Counting tagged ATT&CK techniques alone:** one rule on one variant does not cover all ways to execute a technique.
3. **Starting from available log sources:** overlooks scenarios needing uncollected data.
4. **Skipping inventory reconciliation:** new assets missing from the SIEM silently vanish from denominators.
5. **Running only unit tests with dummy JSON:** fails to verify emitters, collectors, alerts, and response.
6. **Equating alerts with accurate detection:** rules alert without context, miss owners, or get suppressed.
7. **Ignoring effective permissions:** inspecting only role names in logs leads to false privilege conclusions.
8. **Treating staging tests as sufficient for production:** real policies, sources, and pipelines may differ.
9. **Conflating FAIL with UNKNOWN:** query permission errors turned arbitrarily into risk verdicts or PASS.
10. **Ignoring bypass variants:** attackers alter paths, identities, APIs, or timing so rules miss them.
11. **Reporting only aggregate percentages:** hides uncovered critical scenarios.
12. **Discarding raw evidence:** leaving only dashboard screenshots that cannot reproduce tests or decisions.
13. **Skipping retests after fixes:** PR merged while rule remains broken in parsers or runtime configs.
14. **Logging secrets/raw sensitive data in evidence:** introduces secondary security risks inside assurance systems.
15. **Failing to update scenario catalogs with threat models:** coverage metrics stay static while architectures and risks shift.

## 19. Self-Assessment Exercises

1. A team has 350 rules, yet only 10/15 critical production scenarios have passing tests. Explain why reporting "350 detections deployed" cannot prove coverage.
2. A rule catches direct IAM role grants, yet misses role trust updates allowing external-account assumption. Identify the scenario gap, required telemetry, and test conditions.
3. Out of 4 production clusters, 3 have tested ClusterRoleBinding change detections and 1 lacks audit logs. How should asset–scenario coverage and the remaining cluster's status be reported?
4. A matrix has 6 scenarios weighted 5, 5, 4, 3, 2, 1 with statuses as in this lesson's table. Compute unweighted validated rate, weighted rate, and state limits of both numbers.
5. After a parser upgrade, log volume stays flat yet the privileged-Pod rule stops alerting. Describe positive, negative, missing-source, and schema tests to run.
6. An alert fires accurately yet routes to a disbanded team. Which layer holds the gap? What evidence certifies remediation?
7. A real incident has events in the log store yet generated no finding. How do you isolate whether the fault lies in logic, schema, suppression, time window, or scope?
8. An ephemeral workload lacks log agents because it terminates before inventory scans. Propose supplementary signals and lifecycle-aware coverage metrics.
9. Why can you never claim "100% ATT&CK coverage" from a heatmap alone? Describe a reporting format with scope and test evidence.
10. Design a minimal assurance record to certify detection of "unapproved OIDC trust modification" in cloud production.

**Criteria for strong answers:** trace **assets and risks → concrete threat scenarios → mandatory data → detection logic → tests and scope → evidence → scoped conclusions → remediation/retesting**.

## 20. References

- **MITRE ATT&CK** – taxonomy of adversary tactics, techniques, and behaviors; reference the exact domain and version applied, never treating tags as coverage certification.
- **NIST SP 800-137 – Information Security Continuous Monitoring (ISCM)** – requirements- and risk-driven continuous security monitoring methodology.
- **NIST SP 800-53** – control families `AU` (Audit and Accountability), `SI` (System and Information Integrity), `CA` (Assessment, Authorization, and Monitoring), `IR` (Incident Response), `AC` (Access Control).
- **NIST SP 800-61** and organizational incident handling guides – linking detection, triage, investigation, response, and post-incident improvement.
- **Sigma detection rule specification** and vendor SIEM documentation – managing rule-as-code, fields, versions, and testing.
- **Kubernetes Documentation – Auditing, RBAC, Pod Security Admission** – audit sources and action/privilege semantics; distinguish Kubernetes Events from API audit logs.
- **AWS, Microsoft Azure, and Google Cloud logging/IAM documentation** – verify exact event types, query permissions, retention, policy/trust semantics, and service limits.

**Detection coverage** is a **scoped, evidence-backed assertion**, not a rule tally or a colored technique map. Security assurance is strong when an organization knows exactly which critical behaviors have verified detection, which scenarios remain blind spots, their risk levels, and post-remediation test outcomes.

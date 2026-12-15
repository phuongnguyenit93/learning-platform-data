# Hands-on Project: Establishing Evidence-Based Security Metrics

## 1. Project Objective

**Security metrics** are methodically defined measurements designed to **understand security posture, evaluate control effectiveness, uncover evidence gaps, and inform risk-management decisions**. A dashboard packed with numbers does not automatically constitute a trustworthy assurance program: you must know **what is measured, over which target population, from which source, at what time, by which rule, and who must act when results fall short**.

Within the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this project operationalizes the goal: **building an evidence-based way to assess whether a system meets security objectives**, from risk analysis, requirements, and security controls to testing, auditing, remediation, and continuous assurance in development/operations.

Learners will design a **security metrics mini-platform** running on simulated data, compute required metrics, state limitations, and prove the dashboard **never shows false green** when assets are untracked or checks fail.

### Learning Outcomes

Upon completion, you can:

1. Build a **metrics catalog** linking business risk → security objective → claim → control → evidence → metric → decision.
2. Establish an **authoritative asset–control population** and verify the denominator of every ratio.
3. Compute **verified PASS coverage, FAIL/UNKNOWN/STALE, timely assessments, overdue findings, verified remediation, exception validity, and detection tests**.
4. Distinguish outcome metrics, leading indicators, operational reliability, and risk indicators.
5. Write **SQL** and a **Python 3 standard-library** script to reproduce results on synthetic fixtures.
6. Design dashboards, alert thresholds, evidence metadata, and risk-driven response runbooks.
7. Test failure modes: new assets, lost sensor sources, expired evidence, control FAILs, and expired exceptions.
8. Publish an **assurance report stating scope, uncertainty, accountable owners, and remediation plans**.

### Scope and Safety Conditions

This exercise uses **completely fictional synthetic data**—never querying production, using real accounts, running penetration tests, or collecting secrets/PII. Learner code runs **on a study machine**, not as a script authorized to evaluate real systems without permission.

**Numbers and thresholds in this project are teaching assumptions**; they are not SLAs, legal standards, frequencies, or risk limits mandated by NIST/ISO.

## 2. Fictional System Context

The fictional company **AuroraPay** operates a payment SaaS service comprising an API, a database, a CI runner, a log collector, a backup service, and a newly created cloud account. The Security Assurance team wants to assess **a snapshot at a fixed point in time**, rather than simply reading last week's stored status.

**Data in the table below is fictional for project use.**

| Asset ID | Role | Criticality | Environment |
| --- | --- | --- | --- |
| `api-01` | Payment API | Critical | Production |
| `db-01` | Payment database | Critical | Production |
| `ci-01` | Build/deployment runner | High | Production control plane |
| `log-01` | Audit collection service | High | Production |
| `bak-01` | Backup service | High | Production |
| `acct-06` | Newly created cloud account | High | Production |

Security objectives and control set for study:

- **IAM:** in-scope identities and privileged access evaluated against the baseline.
- **LOG:** relevant audit sources have evidence and health checks.
- **ENC:** encryption/key protection configurations verified.
- **DET:** detection rules and source-to-alert pipelines operate per selected scenarios.
- **BAK:** backup creation evidence exists; **does not prove recoverability**.

The prompt intentionally plants **several FAILs, UNKNOWNs, expired evidence, and untested assets**. A properly built calculation engine must preserve all of these issues when aggregating results.

## 3. Learner Deliverables

The project is complete when a reviewable artifact set exists:

| Artifact | Mandatory content |
| --- | --- |
| **Metrics contract** | Purpose, formula, denominator, sources, frequency, owner, thresholds, limitations |
| **Data model** | Assets, required pairs, evidence, findings, exceptions, and detection trials |
| **Reproducible calculation** | Re-runnable on fixtures without manual PASS overrides |
| **Metrics output** | Accurate counts of PASS/FAIL/UNKNOWN/STALE/UNASSESSED and coverage |
| **Dashboard sketch** | Separates assurance, risk, reliability, and remediation states |
| **Alerting & runbook** | Who receives threshold breaches and safe response actions |
| **Evidence index** | Claim/control/asset/time/source/test version and original artifact links |
| **Test report** | Proves calculations catch false-green and missing-data conditions |
| **Decision memo** | What is proven, lacking evidence, findings, and next actions |

Learners do not need to provision a real cloud or install a full monitoring stack. **Correct measurement design matters far more than a flashy UI.**

## 4. Distinguishing KPI, KRI, KCI, and Assurance Metrics

Organizations may define these terms slightly differently; define them **formally in the catalog** so all teams share one vocabulary.

| Type | Question | Example | Warning |
| --- | --- | --- | --- |
| **KPI – Key Performance Indicator** | How well is the security process executing? | Share of assessment cycles completed on time | Smooth execution does not guarantee controls pass |
| **KRI – Key Risk Indicator** | Is risk or exposure rising? | Overdue Critical findings, time exposed | Not an exact measured attack probability |
| **KCI – Key Control Indicator** | How are controls implemented/verified? | Share of asset–control pairs PASSING with valid evidence | May reflect only a subset of controls |
| **Assurance metric** | How well does evidence support a claim within scope? | Verified PASS coverage over an independent population | Ratios do not represent all security objectives |
| **Operational SLI** | How reliable is the collection/evaluation pipeline? | Collector completeness, latency, job errors | Collector UP does not prove parser semantics are right |
| **Leading indicator** | Do we have preventive/detective readiness before harm? | Negative-test coverage, inventory reconciliation | Complete checklists do not prove effectiveness |
| **Lagging indicator** | What outcomes and fix effectiveness occurred? | Time to verified remediation, repeat findings | Sensitive to detection capability |
| **Business outcome** | What impacts customers and services? | Security incidents with business impact | Hard to attribute directly to a single control |

### An Important Example

"99% of scanner jobs succeeded" is a **scanning process reliability metric**. If inventory shows the scanner only saw 60/100 assets, that figure **does not prove 99% of assets are compliant**. Scope and evidence metrics must sit alongside operational metrics.

## 5. Traceability Model from Risk to Metric

```mermaid
flowchart LR
    A["BIA, threat & risk scenarios"] --> B["Security objectives"]
    B --> C["Requirements & control baselines"]
    C --> D["Assurance claims"]
    D --> E["Authoritative asset-control population"]
    E --> F["Tests, telemetry & evidence"]
    F --> G["Evaluation: PASS/FAIL/UNKNOWN/STALE"]
    G --> H["Metrics with denominator & time"]
    H --> I["Decision and risk response"]
    I --> J["Remediation, exception, retest"]
    J --> F
```

If `verified_pass_coverage` increases, a reviewer must be able to trace **which asset, control, evidence, and rule version** drove the increase. If the metric drops because newly discovered assets were added, that may represent **improved visibility**, not necessarily degraded actual security.

### Initial Mapping

| Risk scenario | Security claim | Control | Metric to measure | Decision |
| --- | --- | --- | --- | --- |
| Privileged identity abuse | In-scope rights meet baseline | IAM | PASS/FAIL/UNKNOWN across expected principals | Revoke access or risk review |
| Missing activity trails | Required assets feed audit pipeline | LOG | Verified logging coverage | Onboard source / contain |
| Data exposure | Database encryption and key controls pass | ENC | FAIL exposure, config evidence | Remediate and retest |
| Attacker alters trust undetected | Detection canary operates | DET | Canary pass rate + missing sources | Fix parser/route and hunt history |
| Recovery fails | Backup/restore meets BIA | BAK + DR claim | Backup job health **and** restore outcome | Never mark RTO PASS from backup jobs |

## 6. Every Metric Needs a "Definition Contract"

A **metric contract** requires at minimum:

| Field | Meaning |
| --- | --- |
| `metric_id` and `version` | Measurement identifier and semantic changes |
| `security_objective` / `claim_id` | Claim supported by the metric |
| `definition` | Exact question answered |
| `numerator` / `denominator` | Inclusion criteria for numerator/denominator and covered set |
| `unit` | %, count, minutes, hours, days, ratio |
| `dimensions` | Service, environment, control, criticality, owner |
| `authoritative_sources` | Sources for denominator and evidence with provenance |
| `time_basis` | Event time, observed time, evaluated time, as-of |
| `freshness_rule` | TTL and invalidation events |
| `unknown_policy` | Missing data yields UNKNOWN, never treated as 0 |
| `data_quality_checks` | Duplicates, completeness, clocks, scope, expected schema |
| `evaluation_method` | SQL/query/test used and version |
| `thresholds` / `alert_policy` | Risk-based thresholds, owners/actions |
| `limitations` | Conclusions that **must not be inferred** from the figure |
| `owner` / `reviewer` | Maintainer, evaluator, and limitation acceptor |

For example, do not name a metric `metric_id = "compliance_pct"` when its true meaning is merely **the share of control checks PASSING with valid evidence within production account inventory revision R42 at time T**.

## 7. Choose the Denominator Before Choosing the Tool

If calculated over the **list seen by a scanning tool**, every missed asset **vanishes from the denominator**.

Distinguish three sets:

1. **Expected population** \(P\): every mandatory **asset–control pair** per the baseline and authoritative inventory.
2. **Observed/evaluated** \(O\): pairs having at least one recorded evaluation/evidence item.
3. **Verified PASS** \(V\): pairs in \(P\) with evidence valid by scope, time, and rules sufficient to prove PASS.

With \(V\subseteq O\subseteq P\) in the lab design:

\[
\text{Recorded coverage}=\frac{|O|}{|P|},
\qquad
\text{Verified PASS coverage}=\frac{|V|}{|P|}.
\]

**UNKNOWN, STALE, UNASSESSED** must never be dropped from denominator \(P\). When a new asset appears, \(P\) updates per inventory version—that is a **scope change** requiring linked reassessment.

### "Scope Completeness" Checks

- Does cloud account inventory from the organization API match CMDB/CSPM/SIEM?
- Do service identities include workloads/robots, not just employees?
- Are there new production environments that skipped CI/CD onboarding?
- Do some controls apply only to specific asset types? Are applicability rules versioned?
- Are temporarily stopped or ephemeral assets still handling sensitive data?
- Are there new vendors/subprocessors or data flows outside the main app?

**Do not force every asset to carry every control**: expected pairs must derive from **applicability rules**, with justification for N/A. In this lab, the pair list is explicitly defined.

## 8. Control Statuses: Separating Control Outcome from Evidence Health

A realistic evaluator must distinguish:

| Status | Meaning | Counts toward verified PASS? |
| --- | --- | --- |
| **PASS** | Evidence is sufficient, scoped, valid, and meets criteria | Yes |
| **FAIL** | Valid evidence proves mandatory condition is unmet | No |
| **UNKNOWN** | Evaluation exists yet cannot conclude due to missing sources/conditions | No |
| **STALE** | Prior evaluation expired or was invalidated by a change | No |
| **UNASSESSED** | Mandatory pair lacks any evaluation | No |
| **NOT_APPLICABLE** | Baseline confirms control does not apply to asset | Excluded from \(P\); requires rationale |
| **EXCEPTION_ACTIVE** | Time-bound/scoped risk deviation properly approved | Never flips FAIL to PASS |

**Practice note:** mature systems maintain **two axes**: `control_verdict` (PASS/FAIL/UNKNOWN) and `evidence_health` (VALID/STALE/MISSING/INVALIDATED). For simplicity, this lab represents them via one **effective_status** label with clear precedence rules.

## 9. Fixed Timeframe for Reproducibility

The project uses a fixed **fictional as-of time**:

```text
AS_OF = 2026-11-28T04:00:00Z
TIMEZONE = UTC
INVENTORY_REVISION = R-LAB-1
CONTROL_BASELINE_VERSION = SEC-LAB-1
```

Use UTC timestamps marked `Z` and define a half-open validity interval:

\[
\text{Evidence time-valid at }t
\iff \text{observed\_at}\le t < \text{valid\_until}.
\]

If an **invalidating event** occurs before `valid_until`, old results expire early; this initial lab does not fully simulate event replay, and later sections address that limitation.

### Why Pin the As-Of Time?

If the same fixture runs on another day using `CURRENT_TIMESTAMP`, evidence gradually expires and results stop matching. **Reproducibility** requires binding each report to its snapshot, as-of time, baseline, and rule version.

In production, `as_of` must be the true evaluation timestamp aligned accurately with event-time/ingest-time and relevant clocks. Never backdate observations to improve scores.

## 10. Input Data Design

The project uses six data types with these relationships:

```mermaid
flowchart TD
    A["Assets: authoritative inventory"] --> P["Expected asset-control pairs"]
    C["Controls: versioned baseline"] --> P
    P --> E["Evidence/evaluation records"]
    P --> F["Findings and remediation"]
    P --> X["Exceptions and risk approvals"]
    D["Detection scenarios"] --> T["Controlled test trials"]
    E --> R["Effective control statuses"]
    F --> M["Remediation metrics"]
    X --> M
    T --> M
    R --> M["Metrics engine"]
    M --> B["Dashboard + decisions + evidence index"]
```

### Logical Schema

- `assets`: `asset_id`, `service_id`, `criticality`, `environment`, `owner`, `inventory_revision`.
- `expected_pairs`: `asset_id`, `control_id`, `baseline_version`, `applicable`.
- `control_evidence`: `evidence_id`, `asset_id`, `control_id`, `observed_at`, `valid_until`, `result`, `source`, `test_version`, `reference`.
- `findings`: `finding_id`, `asset_id`, `control_id`, `severity`, `status`, `opened_at`, `due_at`, `verified_at`.
- `exceptions`: `exception_id`, `control_id`, `approved_at`, `effective_at`, `expires_at`, `owner`, `status`, `compensating_control_ok`.
- `detection_trials`: `trial_id`, `scenario_id`, `event_time`, `detected_at`, `acknowledged_at`, `result`.

To keep the lab manageable, subsequent scripts use minimal structures. **Never apply this schema directly to real production systems** without designing tenant isolation, access controls, lifecycle retention, schema migrations, and audit trails.

## 11. Data Processing Flow: From Sources to Decisions

```mermaid
flowchart LR
    A["Authoritative inventory"] --> B["Applicability / expected pairs"]
    C["Evidence collectors & tests"] --> D["Validation: source,time,version"]
    B --> E["Join on asset + control + baseline"]
    D --> E
    E --> F["Rule engine: effective status"]
    F --> G["Metrics aggregation + risk cohorts"]
    G --> H["Dashboard & alert"]
    H --> I["Finding / risk owner / retest"]
    J["Scheduler health + missing-source"] --> D
    K["Change events"] --> F
```

**Join logic** must be tested via fixtures: an asset in inventory lacking evidence must appear as UNASSESSED/UNKNOWN rather than vanishing via an accidental `INNER JOIN`.

## 12. Preparing the Practice Environment

**Minimum requirements:** Python 3 with the standard-library `sqlite3` module, a text editor, and a local terminal. No cloud accounts, API tokens, Docker, or external Python packages required.

Learners:

1. Create a local directory, e.g., `security-metrics-lab`, on your own machine.
2. Create `security_metrics_lab.py` and copy the full code from Sections 16–17.
3. Run `python security_metrics_lab.py` or `python3 security_metrics_lab.py` per your environment.
4. Capture stdout and compare against expected outputs.
5. Perform the guided test mutations and save your report.

**Note:** learners must **never** use real secrets or run unauthorized production scans. All assets, credentials, findings, and timestamps are **fictional**.

## 13. Fixture Data: 12 Mandatory Asset–Control Pairs

| Pair | Control | Evidence snapshot at AS_OF | Effective status |
| --- | --- | --- | --- |
| `api-01 / IAM` | Application permissions | PASS, valid | **PASS** |
| `api-01 / LOG` | API audit | PASS, valid | **PASS** |
| `db-01 / IAM` | DB privileges | Old PASS, `valid_until` before AS_OF | **STALE** |
| `db-01 / ENC` | DB encryption | FAIL, valid | **FAIL** |
| `ci-01 / IAM` | CI privilege policy | UNKNOWN due to missing evidence | **UNKNOWN** |
| `ci-01 / LOG` | Build audit | PASS, valid | **PASS** |
| `log-01 / LOG` | Log collector audit | PASS, valid | **PASS** |
| `log-01 / DET` | Detection semantic canary | FAIL, valid | **FAIL** |
| `bak-01 / BAK` | Backup job health | PASS, valid | **PASS** |
| `bak-01 / LOG` | Backup activity audit | PASS, valid | **PASS** |
| `acct-06 / IAM` | Cloud account IAM | No evidence | **UNASSESSED** |
| `acct-06 / LOG` | Cloud account audit | No evidence | **UNASSESSED** |

To avoid confusion:

- `db-01/IAM` was **recorded PASS previously** yet is **STALE currently**.
- `ci-01/IAM` has an **UNKNOWN** evaluation, distinct from `acct-06`'s two never-evaluated pairs.
- `db-01/ENC` and `log-01/DET` have **test-backed FAILs**, never flipped to PASS by labeling exceptions.
- `bak-01/BAK` reflects backup job health only; it does not prove end-to-end recovery.

## 14. Hand Calculation Before Writing Code

From the 12 pairs:

| Metric | Result | Meaning |
| --- | ---: | --- |
| **Verified PASS coverage** | **6/12 = 50%** | Counts valid PASS only |
| **Recorded evaluation coverage** | **10/12 = 83.3%** | Includes PASS, FAIL, UNKNOWN, and STALE evidence |

Count summary:

| Status | Pairs | Share of 12 |
| --- | ---: | ---: |
| **PASS** | 6 | 50.0% |
| **FAIL** | 2 | 16.7% |
| **UNKNOWN** | 1 | 8.3% |
| **STALE** | 1 | 8.3% |
| **UNASSESSED** | 2 | 16.7% |
| **Total** | **12** | **100%** |

**Unassured pairs** = FAIL + UNKNOWN + STALE + UNASSESSED = **6/12 = 50%**. This does not mean "half the system is compromised"; it means **half of the mandatory pairs fail to meet PASS criteria**.

Number of **assets with at least one evaluation** = 5/6, yet never collapse that into "% of assets secure": one asset can have IAM PASS and ENC FAIL simultaneously.

## 15. Initial Metric Catalog

| Metric ID | Formula and denominator | Owner | Decision purpose |
| --- | --- | --- | --- |
| **M01 verified_pass_coverage** | Valid PASS / expected pairs | Security Assurance | Measures what is proven compliant |
| **M02 recorded_coverage** | Pairs with evaluations / expected pairs | Data/Assurance | Measures evaluation reach |
| **M03 fail_share** | FAIL / expected pairs | Control owners | Prioritizes proven risks |
| **M04 unknown_unassessed_share** | (UNKNOWN + UNASSESSED) / expected | Assurance Program | Exposes missing evidence |
| **M05 stale_share** | STALE / expected | Evidence owners | Tracks evidence freshness |
| **M06 critical_pass_coverage** | Critical PASS pairs / expected Critical pairs | Risk owner | Prevents averages from hiding Critical gaps |
| **M07 overdue_open_findings** | OPEN findings overdue at AS_OF | Remediation Lead | Escalation and action |
| **M08 time_to_verified_fix** | Time from open → verified closure | Engineering/Security | Measures real fixes vs code merges |
| **M09 active_exceptions** | Decisions with valid approval/scope/time/conditions | Risk/GRC | Governs temporary risks |
| **M10 expired_exception_exposure** | Expired exceptions with open finding/control gap | Risk owner | Prevents silent extensions |
| **M11 canary_pass_share** | Canary PASS / **all scheduled canary trials** | Detection Engineering | Never drops failed/missed tests |
| **M12 detection_latency** | Event time → detected time across detected trials | SOC | Observation lag alongside missed trials |
| **M13 assurance_job_health** | On-time runs with evidence / due jobs | Platform | Spots broken engines |
| **M14 evidence_retrievability** | Validly retrieved evidence / sampled evidence | Internal Audit | Prevents dead audit links |

**Mandatory lab outputs:** M01–M06, at least one of M07/M08, and M11/M12. M09/M10 and M13/M14 are guided extensions—do not compute them just to fill dashboard tiles.

## 16. Practice 1: Build Fixtures and Compute Control Statuses

Create `security_metrics_lab.py` and **copy the Python code below**. The script uses the **Python 3 standard library**, runs SQLite **in-memory**, makes no network calls, and creates no cloud resources.

```python
from collections import Counter
from datetime import datetime
import sqlite3

AS_OF = "2026-11-28T04:00:00Z"
BASELINE = "SEC-LAB-1"
INVENTORY_REVISION = "R-LAB-1"

def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

as_of_dt = timestamp(AS_OF)
db = sqlite3.connect(":memory:")
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")

db.executescript("""
CREATE TABLE assets (
    asset_id TEXT PRIMARY KEY,
    service_id TEXT NOT NULL,
    criticality TEXT NOT NULL,
    environment TEXT NOT NULL
);
CREATE TABLE expected_pairs (
    asset_id TEXT NOT NULL,
    control_id TEXT NOT NULL,
    baseline_version TEXT NOT NULL,
    PRIMARY KEY (asset_id, control_id, baseline_version),
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id)
);
CREATE TABLE evidence (
    evidence_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    control_id TEXT NOT NULL,
    baseline_version TEXT NOT NULL,
    result TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    valid_until TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    test_version TEXT NOT NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id)
);
""")

assets = [
    ("api-01", "payment", "Critical", "production"),
    ("db-01", "payment", "Critical", "production"),
    ("ci-01", "platform", "High", "production"),
    ("log-01", "security-monitoring", "High", "production"),
    ("bak-01", "continuity", "High", "production"),
    ("acct-06", "cloud-platform", "High", "production"),
]
db.executemany("INSERT INTO assets VALUES (?,?,?,?)", assets)

required = [
    ("api-01", "IAM"), ("api-01", "LOG"),
    ("db-01", "IAM"), ("db-01", "ENC"),
    ("ci-01", "IAM"), ("ci-01", "LOG"),
    ("log-01", "LOG"), ("log-01", "DET"),
    ("bak-01", "BAK"), ("bak-01", "LOG"),
    ("acct-06", "IAM"), ("acct-06", "LOG"),
]
db.executemany(
    "INSERT INTO expected_pairs VALUES (?,?,?)",
    [(asset, control, BASELINE) for asset, control in required]
)

# (asset, control, result, observed_at, valid_until)
raw_evidence = [
    ("api-01", "IAM", "PASS", "2026-11-28T03:20:00Z", "2026-11-28T05:20:00Z"),
    ("api-01", "LOG", "PASS", "2026-11-28T03:15:00Z", "2026-11-28T05:15:00Z"),
    ("db-01", "IAM", "PASS", "2026-11-28T02:00:00Z", "2026-11-28T03:00:00Z"),
    ("db-01", "ENC", "FAIL", "2026-11-28T03:05:00Z", "2026-11-28T05:05:00Z"),
    ("ci-01", "IAM", "UNKNOWN", "2026-11-28T03:05:00Z", "2026-11-28T05:05:00Z"),
    ("ci-01", "LOG", "PASS", "2026-11-28T03:10:00Z", "2026-11-28T05:10:00Z"),
    ("log-01", "LOG", "PASS", "2026-11-28T03:15:00Z", "2026-11-28T05:15:00Z"),
    ("log-01", "DET", "FAIL", "2026-11-28T03:20:00Z", "2026-11-28T05:20:00Z"),
    ("bak-01", "BAK", "PASS", "2026-11-28T00:30:00Z", "2026-11-28T12:30:00Z"),
    ("bak-01", "LOG", "PASS", "2026-11-28T03:20:00Z", "2026-11-28T05:20:00Z"),
]
fixture = []
for number, (asset, control, result, observed, valid) in enumerate(raw_evidence, 1):
    assert timestamp(observed) < timestamp(valid)
    assert timestamp(observed) <= as_of_dt
    fixture.append((
        "EV-%02d" % number, asset, control, BASELINE,
        result, observed, valid,
        "evidence://lab/EV-%02d" % number, "LAB-CHECK-v1"
    ))
db.executemany("INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?,?)", fixture)

# Important LEFT JOIN: expected pairs lacking evidence still appear.
query = """
SELECT p.asset_id, p.control_id, a.criticality,
       e.evidence_id, e.result, e.observed_at, e.valid_until
FROM expected_pairs AS p
JOIN assets AS a ON a.asset_id = p.asset_id
LEFT JOIN evidence AS e
  ON e.asset_id = p.asset_id
 AND e.control_id = p.control_id
 AND e.baseline_version = p.baseline_version
WHERE p.baseline_version = ?
ORDER BY p.asset_id, p.control_id
"""
rows = list(db.execute(query, (BASELINE,)))
assert len(rows) == len(required) == 12

outcomes = []
for row in rows:
    if row["evidence_id"] is None:
        result = "UNASSESSED"
    elif timestamp(row["observed_at"]) > as_of_dt:
        result = "UNKNOWN"
    elif timestamp(row["valid_until"]) <= as_of_dt:
        result = "STALE"
    else:
        result = row["result"]

    outcomes.append({
        "asset": row["asset_id"],
        "control": row["control_id"],
        "criticality": row["criticality"],
        "status": result
    })

counts = Counter(item["status"] for item in outcomes)
states = ("PASS", "FAIL", "UNKNOWN", "STALE", "UNASSESSED")
expected = len(outcomes)
recorded = expected - counts["UNASSESSED"]
critical = [o for o in outcomes if o["criticality"] == "Critical"]
critical_pass = sum(o["status"] == "PASS" for o in critical)

print("AS_OF:", AS_OF, "BASELINE:", BASELINE, "INVENTORY:", INVENTORY_REVISION)
for item in outcomes:
    print("%-8s %-3s %s" % (item["asset"], item["control"], item["status"]))
print("STATUS_COUNTS:", {state: counts[state] for state in states})
print("EXPECTED_PAIRS:", expected)
print("RECORDED_COVERAGE: %.1f%%" % (100 * recorded / expected))
print("VERIFIED_PASS_COVERAGE: %.1f%%" % (100 * counts["PASS"] / expected))
print("CRITICAL_PASS_COVERAGE: %.1f%%" % (100 * critical_pass / len(critical)))

assert counts == Counter({
    "PASS": 6, "FAIL": 2, "UNKNOWN": 1,
    "STALE": 1, "UNASSESSED": 2
})
assert recorded == 10 and critical_pass == 2 and len(critical) == 4
```

### Technical Assumptions of the Script

- Each asset–control–baseline pair holds **one evidence row**. Real systems must store **historical check runs**, pick latest by observed/evaluated time and version, handle tie-breakers and contradictory results. Never write an `INNER JOIN` that drops untested pairs.
- Sources and `test_version` in the fixture are assumed trustworthy **to demonstrate calculations**, without claiming `evidence://` references real artifacts.
- Check `valid_until` before reading `result`: an expired PASS cannot yield a current PASS.
- `observed_at > AS_OF` stays UNKNOWN in the lab because "future" events cannot be current evidence at snapshot time. Production also requires clock/source-integrity validation.
- If a test runner genuinely returns `ERROR`, do not automatically mark the control FAIL; classify it as an evidence gap.
- Expected pairs are declared in the fixture; production must **generate them from an authoritative inventory and versioned applicability rules**.

## 17. Practice 2: Compare Stdout with Expected Output

Output displays 12 status lines; the summary block must match:

```text
STATUS_COUNTS: {'PASS': 6, 'FAIL': 2, 'UNKNOWN': 1, 'STALE': 1, 'UNASSESSED': 2}
EXPECTED_PAIRS: 12
RECORDED_COVERAGE: 83.3%
VERIFIED_PASS_COVERAGE: 50.0%
CRITICAL_PASS_COVERAGE: 50.0%
```

**This represents expected fixture output, not a live tool execution performed while authoring the lesson.**

### Items to Explain in Your Report

1. Why isn't `db-01/IAM` counted PASS even though its raw value is `PASS`?
2. Why must `acct-06` contribute two `UNASSESSED` pairs to the total?
3. Why is 83.3% recorded coverage **different** from 50% verified PASS coverage?
4. Why must 50% critical PASS coverage be inspected separately rather than looking only at totals?
5. If `ci-01/IAM` is UNKNOWN, can you infer it is FAIL or PASS?
6. If `acct-06` disappeared from `assets` while actually still running, would the dashboard turn artificially greener?

Core answer: **never substitute an independent denominator with the tool-observed list**, and UNKNOWN/STALE states are signals demanding action, not display bugs.

## 18. Practice 3: Measuring Remediation and Verified Closure

Extend the **same Python file**, pasting the snippet below **after Section 16's script**, and re-run. The findings set is fictional, designed to separate backlog, overdue counts, and verified remediation effectiveness.

```python
findings = [
    {
        "id": "F-ENC-01", "asset": "db-01", "control": "ENC",
        "severity": "Critical", "status": "OPEN",
        "opened": "2026-11-27T00:00:00Z",
        "due": "2026-11-27T12:00:00Z", "verified": None
    },
    {
        "id": "F-DET-01", "asset": "log-01", "control": "DET",
        "severity": "High", "status": "IN_PROGRESS",
        "opened": "2026-11-27T06:00:00Z",
        "due": "2026-11-29T12:00:00Z", "verified": None
    },
    {
        "id": "F-IAM-EVIDENCE", "asset": "ci-01", "control": "IAM",
        "severity": "High", "status": "OPEN",
        "opened": "2026-11-27T07:00:00Z",
        "due": "2026-11-29T09:00:00Z", "verified": None
    },
    {
        "id": "F-HISTORIC-LOG", "asset": "api-01", "control": "LOG",
        "severity": "High", "status": "CLOSED_VERIFIED",
        "opened": "2026-11-27T08:00:00Z",
        "due": "2026-11-28T08:00:00Z",
        "verified": "2026-11-27T14:00:00Z"
    }
]
open_items = [
    f for f in findings
    if f["status"] not in ("CLOSED_VERIFIED", "CLOSED_NOT_APPLICABLE")
]
overdue = [
    f for f in open_items
    if timestamp(f["due"]) < as_of_dt
]
closed_verified = [
    f for f in findings
    if f["status"] == "CLOSED_VERIFIED" and f["verified"] is not None
]
verified_hours = [
    (timestamp(f["verified"]) - timestamp(f["opened"])).total_seconds() / 3600
    for f in closed_verified
]
print("OPEN_FINDINGS:", len(open_items))
print("OVERDUE_OPEN_FINDINGS:", len(overdue))
print("VERIFIED_CLOSURES:", len(closed_verified))
print("MEAN_TIME_TO_VERIFIED_FIX_HOURS:",
      round(sum(verified_hours) / len(verified_hours), 1)
      if verified_hours else "N/A")
assert len(open_items) == 3 and len(overdue) == 1
assert verified_hours == [6.0]
```

### Expected Results

| Metric | Result | Limitations |
| --- | --- | --- |
| **OPEN_FINDINGS** | **3** | Includes one High evidence gap |
| **OVERDUE_OPEN_FINDINGS** | **1** | Critical finding `F-ENC-01` |
| **VERIFIED_CLOSURES** | **1** | Holds CLOSED_VERIFIED status and verification timestamp |
| **MEAN_TIME_TO_VERIFIED_FIX_HOURS** | **6.0 hours** | Single sample only; does not represent organizational efficiency |

**Never equate "mean time to verified fix" with incident response MTTR**; start/end definitions differ. A finding with a deployed fix lacking retest **must not enter CLOSED_VERIFIED**.

In real operations, add `verification_ref`, reviewer, remediation change ID, proof of runtime behavior, scope, and possible reopens.

## 19. Practice 4: Measuring Exception Validity Without Faking Control PASS

A security exception can **temporarily approve a risk deviation**, yet never turns a control FAIL into PASS. Add the fictional fixture:

```python
exceptions = [
    {
        "id": "EX-ENC-01", "asset": "db-01", "control": "ENC",
        "status": "APPROVED",
        "effective": "2026-11-27T04:00:00Z",
        "expires": "2026-11-28T06:00:00Z",
        "compensating_verified": True
    },
    {
        "id": "EX-DET-OLD", "asset": "log-01", "control": "DET",
        "status": "APPROVED",
        "effective": "2026-11-20T04:00:00Z",
        "expires": "2026-11-27T04:00:00Z",
        "compensating_verified": True
    },
    {
        "id": "EX-LOG-RENEW", "asset": "acct-06", "control": "LOG",
        "status": "PENDING",
        "effective": "2026-11-28T03:00:00Z",
        "expires": "2026-11-29T03:00:00Z",
        "compensating_verified": True
    }
]
def is_active_exception(ex):
    # Assumes approval and scope were verified per lab policy.
    return (
        ex["status"] == "APPROVED"
        and timestamp(ex["effective"]) <= as_of_dt
        and as_of_dt < timestamp(ex["expires"])
        and ex["compensating_verified"]
    )

active = [ex for ex in exceptions if is_active_exception(ex)]
expired = [
    ex for ex in exceptions
    if ex["status"] == "APPROVED"
    and as_of_dt >= timestamp(ex["expires"])
]
pending = [ex for ex in exceptions if ex["status"] == "PENDING"]
print("ACTIVE_EXCEPTIONS:", len(active))
print("EXPIRED_APPROVALS:", len(expired))
print("PENDING_RENEWALS:", len(pending))
assert (len(active), len(expired), len(pending)) == (1, 1, 1)
assert counts["FAIL"] == 2  # Exceptions do not alter control verdicts.
```

**Limitation note:** this is a minimal evaluator. Real systems also check authority, risk evaluations, scope alignment, legal eligibility, revocation timestamps, condition triggers, renewal lineage, approval history, and active compensating control evidence. Expired `EX-DET-OLD` must not auto-renew; pending `EX-LOG-RENEW` **grants no authorization**.

### Proper Reporting

| Target | Control verdict | Governance status | Action |
| --- | --- | --- | --- |
| `db-01/ENC` | **FAIL** | Fictional exception ACTIVE | Verify compensating controls/expiry, remediate, and retest |
| `log-01/DET` | **FAIL** | Old approval EXPIRED | Escalate, contain, and risk decision |
| `acct-06/LOG` | **UNASSESSED** | Renewal request PENDING | Do not treat as approved; verify logging |

## 20. Practice 5: Detection Canaries and Latency

A **detection canary** is a controlled test scenario proving a specific observation/detection path works. It is not an unauthorized attack; it must use safe events/tests.

Add synthetic data:

```python
detection_trials = [
    {
        "id": "D-01", "scenario": "privileged-grant",
        "event_at": "2026-11-28T01:00:00Z",
        "detected_at": "2026-11-28T01:04:00Z"
    },
    {
        "id": "D-02", "scenario": "trust-policy-update",
        "event_at": "2026-11-28T02:00:00Z",
        "detected_at": None
    },
    {
        "id": "D-03", "scenario": "unauthorized-api-canary",
        "event_at": "2026-11-28T03:00:00Z",
        "detected_at": "2026-11-28T03:07:00Z"
    }
]
detected = [t for t in detection_trials if t["detected_at"] is not None]
latencies = [
    (timestamp(t["detected_at"]) - timestamp(t["event_at"])).total_seconds() / 60
    for t in detected
]
print("DETECTION_CANARY_PASS:", "%d/%d" % (len(detected), len(detection_trials)))
print("DETECTED_SUBSET_MEAN_LATENCY_MINUTES:",
      round(sum(latencies) / len(latencies), 1))
print("MISSED_CANARY_TRIALS:", len(detection_trials) - len(detected))
assert latencies == [4.0, 7.0]
assert len(detected) == 2
```

### Expected Result

- Detected trials: **2/3 = 66.7%**.
- Mean observed detection latency (two detected trials only): **5.5 minutes**.
- Missed trials: **1/3**, requiring finding/test investigation.

**Never report "System-wide MTTD = 5.5 minutes"** because the missed trial has no detection time and three scenarios do not represent all threats. Publish **detection success coverage alongside latency conditional on detection**.

In real systems, verify event sources, delivery, parsers, analytics, alert routing, acknowledgments, clock skew, event loss, and safety. One passing canary does not prove every attack technique is detected.

## 21. Extending Metrics to Jobs, Retries, and Source Health

To evaluate **check-execution reliability**, create a job history table:

| Job | Scheduled | Execution status | Evidence status | Meaning |
| --- | --- | --- | --- | --- |
| J1 | 03:00 UTC | SUCCESS | PASS | Test ran and passed |
| J2 | 03:15 UTC | SUCCESS | FAIL | Run succeeded yet control FAILED |
| J3 | 03:30 UTC | ERROR | UNKNOWN | Source/API error; control state unknown |
| J4 | 03:45 UTC | MISSED | STALE | Did not run on time; stale evidence |
| J5 | 04:00 UTC | SKIPPED_AUTHORIZED | UNKNOWN | Skipped by decision; PASS unproven |

Counting **job success** across J1 and J2 gives **2/5 = 40%**, whereas verified control PASS is **1/5 = 20%** on the sample jobs. Never conflate job success with control PASS.

### Additional Metrics to Consider

- On-time run rate = runs executed on time / mandatory scheduled runs.
- Valid-assessment rate = results with evidence matching scope and policy version / mandatory runs.
- Error/MISSED rate = runs broken by source failures or scheduler skips / mandatory runs.
- Evidence freshness = pairs with time-valid evidence / expected pairs.
- Missing-source coverage = missing expected telemetry sources / expected sources.
- Event-to-evaluation lag, including time uncertainty.
- Retry recovery rate, ensuring **catch-up jobs do not erase missed-run history**.

## 22. Independent SQL Query: Preventing Lost-Denominator Bugs

Here is the equivalent query for Section 16's data model. It uses a **LEFT JOIN from expected pairs** so unassessed assets never vanish:

```sql
-- Illustrative for SQLite; :as_of and :baseline are parameters.
SELECT
    p.asset_id,
    p.control_id,
    a.criticality,
    CASE
        WHEN e.evidence_id IS NULL THEN 'UNASSESSED'
        WHEN e.observed_at > :as_of THEN 'UNKNOWN'
        WHEN e.valid_until <= :as_of THEN 'STALE'
        WHEN e.result IN ('PASS','FAIL','UNKNOWN') THEN e.result
        ELSE 'UNKNOWN'
    END AS effective_status
FROM expected_pairs AS p
JOIN assets AS a ON a.asset_id = p.asset_id
LEFT JOIN evidence AS e
  ON e.asset_id = p.asset_id
 AND e.control_id = p.control_id
 AND e.baseline_version = p.baseline_version
WHERE p.baseline_version = :baseline
ORDER BY p.asset_id, p.control_id;
```

Lab timestamps all use fixed UTC format `YYYY-MM-DDTHH:MM:SSZ`, so ISO string comparisons work within the fixture. **Never rely on string comparison for timestamps with varying offsets, DST, or inconsistent precision in production**; parse and normalize to absolute time.

### When Multiple Evidence Rows Exist Over Time

In production, **never join the full evidence history directly** and `COUNT(*)`—that double-counts pairs. Use `ROW_NUMBER() OVER (PARTITION BY asset_id, control_id, baseline_version ORDER BY observed_at DESC, evidence_id DESC)` filtering `rn = 1`, while adding **event-time semantics, source reliability, and deterministic tie-breakers**. When multiple sources contradict each other, evaluate **conditions/assumptions** rather than blindly picking the newest timestamp.

## 23. Separating Three Dashboard Layers to Avoid Hiding Risk

A meaningful security metrics dashboard should display **at least three independent layers**:

1. **Security assurance outcomes:** controls/claims proven PASS, FAIL, UNKNOWN; Critical risks and key assumptions.
2. **Assurance program health:** coverage, evidence freshness, scheduled job reliability, source lag, quality, wrong-scope data.
3. **Risk response and improvement:** findings, overdue items, verified remediation, exceptions, recurrence, human decisions.

Never blend all three into a **"Security Score 97/100"** without explaining the formula and limits; a high score can hide a Critical control FAIL.

### Sample Dashboard at Snapshot AS_OF

| Group | Metric | Fixture value | Meaningful state |
| --- | --- | --- | --- |
| Assurance | Verified PASS coverage | **50.0%** | Only 6/12 pairs qualify for PASS |
| Assurance | FAIL control pairs | **2** | Evidence confirms criteria violations |
| Assurance | UNKNOWN + UNASSESSED | **3** | 1 inconclusive + 2 never measured |
| Assurance | STALE evidence | **1** | Prior PASS expired |
| Assurance | Critical PASS coverage | **50.0%** | 2/4 Critical pairs PASS |
| Program | Recorded evaluation coverage | **83.3%** | Records exist for 10/12 pairs |
| Risk response | Open findings | **3** | Backlog persists |
| Risk response | Overdue open findings | **1** | Critical finding overdue |
| Risk response | Verified closures | **1** | Single sample; insufficient for trend |
| Governance | Active exceptions | **1** | Evaluated under fictional time/conditions |
| Governance | Expired approvals | **1** | Must escalate; never auto-extend |
| Detection | Canary detected share | **66.7%** | 2/3 trials detected |
| Detection | Observed latency | **5.5 minutes** | Across the 2 detected trials only |
| Detection | Missed canary | **1** | Test failure requiring investigation |

**This data is the project fixture**, not a real enterprise's security posture. Dashboards should show `as_of`, `inventory_revision`, `baseline_version`, sources, and links to evidence/findings.

### What Must Stand Out?

An overdue Critical finding or lost mandatory log source is a **risk signal requiring attention** regardless of high overall PASS percentages. Some programs place **hard gates** on critical controls/claims, blocking "all assured" rollups if mandatory evidence is FAIL/UNKNOWN.

## 24. Designing Alert Thresholds: Distinguishing Examples from Obligations

**Thresholds** must bind to **concrete actions**, not just colors.

| Metric/condition | Illustrative trigger | Recipients | Action |
| --- | --- | --- | --- |
| Critical mandatory control FAIL | Any verified FAIL in scope | Control/Risk owners, SOC as needed | Immediate policy triage, containment if appropriate |
| Critical evidence UNKNOWN/STALE | Mandatory claim unqualified | Assurance + evidence source owner | Assess impact, collect evidence, review deadline |
| New production asset UNASSESSED | Asset appears without applicable control evidence | Platform + Control owner | Onboarding, checks, and prevent scope drift |
| Missing audit source | Expected vs observed reveals missing source | Detection Engineering/SOC | Source-to-sink test, incident/risk assessment |
| Detection canary FAIL | Synthetic test fails to emit expected alert | SOC/Detection Engineer | Check collector/parser/routing, retest |
| Overdue Critical finding | Past due_at, not VERIFIED | Technical owner + Risk authority | Escalation / Plan B per policy |
| Exception expired | `as_of >= expires_at`, no new approval | Risk/GRC + Operations | Execute safe expiry runbook, never silent extend |
| Assurance job missed | Mandatory cycle lacks valid run | Pipeline/SRE owner | Investigate scheduler, record blind window |
| Evidence retrieval failure | Raw evidence link inaccessible | Evidence owner/Internal Audit | Restore retention/access and reassess claim |

**Thresholds and escalation paths must be organizationally defined prior to deployment.** Never blindly copy a rule saying "every Critical FAIL immediately shuts down the service", because automated shutoffs can cause harm, data loss, or major outages. **Containment/rollback** plans must be approved and safely tested.

### Alerts Can Become Noisy When Data Sources Degrade

If an inventory source becomes unreachable, dashboards should not fire 12 separate alerts claiming 12 controls FAILED; instead raise a **program-health incident / UNKNOWN scope** listing affected claims to reduce noise. Alert quality beats alert volume.

## 25. Sample YAML: Defining a Metrics Catalog and Policy

The following is a **reference configuration for learners to design from**, not a standard schema for Prometheus, OpenTelemetry, NIST, or any GRC vendor.

```yaml
securityMetricsCatalog:
  version: "1.0.0"
  program: SECURITY_SECURITY_ASSURANCE
  evaluation:
    timezone: UTC
    asOfSource: evaluation-engine-clock
    evidenceMissingState: UNKNOWN
    evidenceStaleState: STALE
    excludeUnknownFromPassNumerator: true
    excludeUnknownFromExpectedDenominator: false
    requireBaselineVersionMatch: true
    requireProvenanceAndScopeMatch: true

  population:
    source: authoritative-production-inventory
    key: [asset_id, control_id, baseline_version]
    changeTrigger: [new-asset, asset-retired, control-applicability-change]
    reconciliationRequired: true

  metrics:
    - id: verified_pass_coverage
      type: assurance
      numerator: expected_pairs_with_current_valid_PASS_evidence
      denominator: all_required_asset_control_pairs
      unit: percent
      owner: Security Assurance
      dimensions: [service, criticality, control, environment]
      limitations:
        - snapshot-scope-only
        - not-equivalent-to-regulatory-compliance

    - id: unknown_unassessed_share
      type: evidence-gap
      numerator: expected_pairs_with_UNKNOWN_or_UNASSESSED
      denominator: all_required_asset_control_pairs
      unit: percent
      owner: Evidence Management
      onBreach: open-assurance-gap

    - id: overdue_critical_findings
      type: risk-indicator
      numerator: OPEN_findings_Critical_with_due_before_as_of
      unit: count
      owner: Remediation Lead
      onBreach: escalate-by-approved-policy

    - id: detection_canary_pass_share
      type: control-validation
      numerator: detected_test_trials
      denominator: all_required_test_trials_in_window
      unit: percent
      owner: Detection Engineering
      limitations:
        - sample-of-scenarios-not-all-threats
        - must-report-missed-trials

  alertPolicy:
    criticalMandatoryFailure:
      requireHumanReview: true
      noDestructiveAutoRemediation: true
    missingMandatoryEvidence:
      state: UNKNOWN
      openFinding: true
    exceptionExpiry:
      neverAutoExtend: true
      runbookApprovalRequired: true
```

In real builds, define **"current valid evidence"** rigorously—incorporating `observed_at`, `valid_until`, invalidating events, source/collector versions, control requirements, and evidence read permissions. Never rely on a single boolean `evidence_valid=true` as ground truth.

## 26. Sample JSON: Auditable Metrics Report

```json
{
  "reportId": "SEC-METRICS-LAB-001",
  "program": "SECURITY_SECURITY_ASSURANCE",
  "dataClassification": "synthetic-learning-data",
  "asOf": "2026-11-28T04:00:00Z",
  "inventoryRevision": "R-LAB-1",
  "baselineVersion": "SEC-LAB-1",
  "metricDefinitionVersion": "1.0.0",
  "scope": {
    "environment": "production",
    "expectedAssets": 6,
    "expectedAssetControlPairs": 12
  },
  "controlStatuses": {
    "PASS": 6,
    "FAIL": 2,
    "UNKNOWN": 1,
    "STALE": 1,
    "UNASSESSED": 2
  },
  "metrics": {
    "recordedCoveragePct": 83.3,
    "verifiedPassCoveragePct": 50.0,
    "criticalPassCoveragePct": 50.0,
    "openFindings": 3,
    "overdueOpenFindings": 1,
    "activeExceptions": 1,
    "expiredApprovals": 1,
    "detectedCanaryTrials": 2,
    "scheduledCanaryTrials": 3,
    "detectedSubsetLatencyMinutes": 5.5
  },
  "assuranceDecision": {
    "allMandatoryControlsAssured": false,
    "reason": "FAIL, UNKNOWN, STALE and UNASSESSED pairs exist",
    "reviewNeeded": true
  },
  "keyFindings": [
    "F-ENC-01",
    "F-DET-01",
    "F-IAM-EVIDENCE",
    "AUDIT-ONBOARDING-REQUIRED-acct-06"
  ],
  "limitations": [
    "Synthetic snapshot only; no production source accessed",
    "Backup job health does not establish DR recoverability",
    "Detection latency excludes a missed trial and must not be called overall MTTD",
    "Exception status is separate from control PASS"
  ],
  "evidenceIndexRef": "evidence://lab/index",
  "reviewerRole": "Security Assurance"
}
```

This is a **reference report**; `keyFindings` includes a **new onboarding action** for the unaudited asset rather than implying the script opened a real ticket. Preserve exact figures prior to rounding and link to real evidence/tests in actual deployments.

## 27. Data Quality: Pre-Calculation Validation

A formulaically right number is still **factually wrong** if input sources are untrustworthy.

### Mandatory Checks

| Quality gate | Condition to hold | If broken |
| --- | --- | --- |
| **Schema** | Required fields and data types valid | Reject/quarantine row, flag data quality |
| **Unique key** | Pair keys and evidence IDs unique per schema | Prevent double-counting |
| **Referential integrity** | Evidence asset/control exists or reconciles | Investigate orphan evidence |
| **Population completeness** | Assets/control pairs match independent sources | UNKNOWN / coverage gap |
| **Temporal integrity** | `observed_at <= as_of < valid_until` for time-valid evidence | STALE / UNKNOWN as appropriate |
| **Source authority** | Collector/test authorized at matching version | Reject unauthenticated evidence |
| **Environment/scope** | Production never accepts staging evidence | Block false cross-scope PASS |
| **Baseline version** | Control acceptance criteria match version | Re-evaluate when baseline changes |
| **False-positive/negative tests** | Rules detect fixtures with known answers | Open finding on evaluator |
| **Lineage** | Can trace metric → rows → tests → raw events | Never claim beyond evidence |
| **Sensitive data minimization** | Exclude unnecessary secrets/PII | Redact, restrict, audit access |
| **Time synchronization** | Event/observed/evaluated times substantiated | State uncertainty rather than faking precision |

### A Timestamp Trap

Never calculate freshness from `collected_at` alone. Collectors can ingest evidence **today** from a snapshot captured **last week**. Store both `observed_at` and `ingested_at`, tracking dropped or delayed events.

### A "Latest Record" Trap

The newest timestamp isn't always **more trustworthy** than an independent source. If two results conflict, inspect test definitions, failure domains, and scope; never let a newer PASS overwrite an older FAIL without explanation.

## 28. Testing Inputs with Intentional Mutations

Test mutating the fixture one case at a time (restoring the original after each test to preserve expected baselines):

| Mutation | Evaluator expectation | Why it matters |
| --- | --- | --- |
| Delete `api-01/IAM` evidence | UNASSESSED, denominator stays 12 | Prevents missing records from becoming PASS |
| Move `api-01/IAM` `valid_until` before AS_OF | STALE, PASS drops to 5 | Enforces TTL rules |
| Flip `db-01/ENC` FAIL to PASS with valid evidence | FAIL drops, PASS rises | Outcomes change only with valid evidence |
| Add `acct-06/DET` to required | Expected rises to 13, UNASSESSED rises | Detects expanded scope |
| Supply staging evidence for production | Reject PASS due to scope mismatch | Prevents cross-environment false PASS |
| Make a source unreachable | UNKNOWN / data-health issue | Never treats collector errors as "secure" |
| Drop a failed canary trial from dataset | Denominator comes from scheduled trials | Prevents inflating detection success |
| Expire exception `EX-ENC-01` | Active exceptions drop, ENC stays FAIL | Blocks silent extensions |
| Flip an OPEN finding to CLOSED_VERIFIED lacking verification | Reject / flag data quality | Stops fake closure counts |
| Add duplicate evidence on same pair | Expected population does not grow | Stops denominator inflation |
| Set `observed_at` greater than AS_OF | UNKNOWN / clock investigation | Rejects future-dated evidence |
| Change baseline version | Old evidence does not prove new baseline | Re-evaluates requirements |

### Mutation Acceptance Rule

A mutation **PASSES** when the engine detects **anomalies and triggers proper actions**, not when the dashboard retains pretty PASS rates. In particular, adding an unassessed asset causing coverage to drop is **correct behavior**.

## 29. Event-Driven Metrics: What Must Recompute on Change?

Security assurance should not wait for a month-end PDF; it must know immediately when prior data **stops being representative**.

```mermaid
flowchart TD
    A["Current claim & metric snapshot"] --> B{"Change / event / evidence expiry?"}
    B -->|No| C["Scheduled checks continue"]
    B -->|Yes| D["Identify affected population & controls"]
    D --> E["Invalidate stale evidence or previous assumptions"]
    E --> F["Collect new evidence + execute safe tests"]
    F --> G{"Sufficient for verdict?"}
    G -->|No| H["UNKNOWN / REVIEW_REQUIRED + owner"]
    G -->|Yes| I["PASS or FAIL with new version"]
    H --> J["Finding / risk review / test fix"]
    I --> J
    J --> K["Update dashboard; preserve old snapshot"]
    K --> A
```

### Example Event Triggers

- New cloud account: expected population grows, onboard logging/IAM controls.
- Privileged role grant: check IAM claim, approvals, and audit sources.
- Parser/collector update: run semantic canary, verify source-to-alert.
- KMS key policy change: reassess encryption and DR key access.
- CI/CD pipeline change: verify artifact provenance and security gates.
- New vendor subprocessor: update data-flow/obligations and customer-side controls.
- Exception expired: stop treating risk acceptance as active.
- Remediation rollback: reopen finding and gather new evidence.

An **accurate historical snapshot** stays intact in the audit trail; when scope shifts, publish a **new assessment version** rather than rewriting past reports as if gaps never existed.

## 30. From Measurements to Decisions: Status-Driven Runbooks

| Situation | Assurance status | Safe action | Completion evidence |
| --- | --- | --- | --- |
| Mandatory control FAIL | FAIL | Risk triage, authorized containment, remediation | Runtime readback + retest |
| Evidence source failed | UNKNOWN | Fix collector, investigate blind window, request evidence | Source health and test results |
| PASS evidence expired | STALE | Trigger fresh check; stop claiming current PASS | Fresh properly scoped evidence |
| Pair never tested | UNASSESSED | Assign owner, applicability, and tests | Initial evaluation results |
| Detection canary missed | FAIL/UNKNOWN per test coverage | Inspect parser, suppressions, routes; look-back events | Post-fix canary source-to-alert PASS |
| Critical finding overdue | Risk escalation | Risk owner decides plan/containment per policy | Decision log, verification |
| Exception expired | Governance invalid | Safe expiry runbook or new valid decision | Approval timeline, enforcement evidence |
| Backup job PASS, restore UNKNOWN | Recovery claim UNKNOWN | DR exercise/restore test per BIA | Data/security/business acceptance |

### Never Turn Metrics into Hazardous Automation

Never auto-disable all keys, wipe data, block all traffic, or shut down a safety-critical system merely because a metric crosses a threshold without a **tested, approved runbook**. Security metrics should **trigger authorized decisions**, not self-inflict incidents.

## 31. RACI and Review Cadence for Security Metrics

| Role | Responsibility | Evidence reviewed |
| --- | --- | --- |
| **Business/Risk Owner** | Impact levels, priorities, and accepting residual risk | BIA, severities, decisions |
| **Control Owner** | Control baselines, mandatory criteria, scope | Control mappings and acceptance |
| **Platform/Engineering** | Asset inventory, runtime state, remediation | Config readbacks, change IDs |
| **Detection/SOC** | Canaries, alert routing, telemetry health | Test chains, response records |
| **Data/Evidence Owner** | Collectors, lineage, quality, access/retention | Sources/versions/health |
| **Security Assurance** | Metric definitions, denominator/verdict QA, and limits | Metrics contracts + signed reviews |
| **GRC/Compliance** | Exception/risk registers, obligation mappings | Approvals, expiry, legal applicability |
| **SRE/BC/DR** | Availability, backup/restore, safe runbooks | Restore tests, operational metrics |
| **Internal Audit/Independent Reviewer** | Sampling, result reproduction, and challenges | Evidence retrieval and audit trails |

A suggested cadence:

- **On high-risk events:** invalidate claims and reassess early.
- **Daily or risk-paced:** verify source health and asset–control coverage.
- **Program review cycles:** validate metric definitions, gaps, overdue/risk decisions.
- **Post-incident/major changelog:** update acceptance criteria/tests if needed with approval/versioning.
- **Audit cycles:** independent sampling, report reproduction, false-green fixture checks.

These cadences are **illustrative only**; set actual schedules per threat exposure, BIA, laws/contracts, and operational cost.

## 32. Metrics for Leadership vs Engineering: Same Data, Different Views

### Leadership Reporting

Should display:

- Top Critical FAIL/UNKNOWN claims and service/business impacts.
- Scope changes and unobserved asset counts.
- Overdue findings, time-to-verified-fix, and exception debt.
- Extent to which recovery/detection capabilities are proven.
- Decisions requiring investment or risk approval.

### Control Owner Reporting

Should include:

- Asset IDs, control tests, expected/observed, run/test versions.
- Evidence health, missing sources, stale results, collector lag.
- Effective IAM rights, config drift, detection canary failures.
- Remediation milestones, retests, and owners.
- Skipped tests and coverage gaps.

### Auditor Reporting

Requires:

- `as_of` snapshots, baseline/inventory/metric definitions, and versions.
- Query/test definitions, raw evidence refs, and provenance.
- Sampling/expected-population logic, N/A, and exception approvals.
- Results stating limits, reviewers, and decision logs.
- Ability to **replay** calculations on versioned snapshots.

A brief executive report can be completely accurate, provided it **drills down to evidence and scope** for auditability.

## 33. Case Study A: 100% Dashboard Missing Off-Inventory Assets

### Context

A company operates 12 production cloud accounts. CSPM reports **100% compliant across the 9 scanned accounts**; three accounts created by another division sit outside the scanner's target list.

### Wrong Conclusion

"100% of production accounts meet the security baseline." This claim **lacks evidence for the three missing accounts**.

### Proper Analysis

| Measurement | Numerator | Denominator | Result |
| --- | ---: | ---: | ---: |
| PASS within observed accounts | 9 | 9 | 100%, observed slice only |
| Observed coverage | 9 | 12 | 75% |
| Full-scope verified PASS coverage | 9 | 12 | 75% |
| Unassessed | 3 | 12 | 25% |

### Actions

1. Use organization API/billing/service inventories to confirm the full account list independently.
2. Check the three missing accounts by risk; if lacking read permissions, mark UNKNOWN.
3. Embed security onboarding into account creation workflows.
4. Measure completeness across **every account**, not just scanner-registered accounts.
5. Surface **coverage trends** and Critical gaps on dashboards; version the inventory revision.

**Lesson:** metric accuracy depends first on **denominator completeness**, not check volume.

## 34. Case Study B: Parser Bug Creates False-Green Detection Metrics

### Context

A SIEM collector reports high uptime with steady log volume. After an audit schema change, the `targetRole` field in IAM trust updates stops mapping. Detection analytics cease firing alerts for that key scenario.

### Wrong Metric

"100% SIEM ingest OK, therefore detection assurance is 100%."

### Reassessment

- **Source status:** raw audit events still exist.
- **Transport:** events reach the sink.
- **Parser:** field semantics dropped (**FAIL**).
- **Analytic:** fails to alert (**FAIL**).
- **Alert routing:** **UNKNOWN** for this scenario since no alert fired.
- **Program health:** missing semantic canary; uptime metric was too narrow.

### Metrics to Add

1. Required event-type coverage across expected accounts.
2. Parser contract success per event type and schema version.
3. Detection scenario pass rate over **all scheduled trials**.
4. Missing-source/field health and event-to-alert latency.
5. Historical blind window prior to fix; **never rewrite past PASS**.

**Lesson:** ingesting high volumes of data does not guarantee **semantic integrity or detection effectiveness**.

## 35. Case Study C: Finding Closed on Ticket Yet Unproven in Reality

### Context

Platform fixes a config vulnerability via a Terraform PR. The ticket closes when the pipeline applies cleanly; meanwhile, a manual cloud console setting leaves public ingress open.

### Wrong Metric

"Time to remediation 2 hours, 100% findings resolved."

### Right Metrics

- **Time to implement:** finding open to change applied.
- **Time to verify:** finding open to **runtime readback and negative test PASS**.
- **Verified closure rate:** counts only findings with policy-compliant validation/evidence and approval.
- **Reopen/recurrence:** issues returning upon config drift or rollback.
- **Look-across scope:** were other assets sharing the same Terraform module checked?

If runtime tests still FAIL, status stays **OPEN/PENDING_RETEST**, even after PR merge. Enforce appropriately independent validation owners to stop self-passed fixes.

## 36. Case Study D: Active Exception Does Not Make a Control Pass

### Context

Unable to upgrade a legacy database immediately, the risk owner approves a time-bound exception for an encryption setting backed by compensating controls. On the dashboard, the project team switches the control status from FAIL to PASS because of the approval.

### Logic Error

Risk acceptance is a **governance decision**, not a control verification test. While the exception is active, an accurate dashboard displays:

- **Control result:** FAIL against the security baseline.
- **Risk governance:** Exception ACTIVE, with scope and expiry.
- **Compensation:** separate PASS or UNKNOWN/FAIL evidence.
- **Remediation:** OPEN, with owner and due date.
- **Expiry:** runbook actions if no new decision arrives on time.

If the exception expires or compensating controls fail, **escalate risk**; never auto-extend. Where legal/contractual mandates forbid deviations, internal approval never validates an exception.

## 37. Measuring Trends Without Misleading Readers

Good numbers at two points in time aren't automatically directly comparable.

### Always Accompany Longitudinal Trends With

- **Denominator and inventory revision** per period.
- **Control baseline version**: new requirements can lower PASS coverage.
- **Metric formula version**: calculation changes must be disclosed.
- **Scope and risk tiers**: Critical asset counts rising/falling.
- **Evidence freshness rules** and evaluation semantics.
- **Sampling methods** and confidence when not full-population.
- **Population additions/deletions** and reasons.
- **Late-arriving events/backfills**: separate original snapshots from approved restatements.

### Example

On D1, 100 expected pairs had 90 PASS ⇒ 90%. On D2, discovery uncovers 20 previously missing pairs while 90 still PASS ⇒ 75%. **A 15-percentage-point drop** does not mean 15% of controls broke overnight; it likely reflects **more accurate measurement scope**.

Reports should split:

- **Like-for-like coverage** on the legacy cohort (with caveats).
- **Current full-scope coverage** on the new inventory.
- **Unassessed newcomers** and their onboarding plan.

Better **data quality and scope discovery** may temporarily make a dashboard less green—never a reason to hide assets.

## 38. Governing Data Sources and Protecting the Metrics Pipeline

Security metrics aggregate sensitive facts about architecture, assets, permissions, and vulnerabilities. They **must be protected**.

### Safeguards

- **Least privilege:** collectors hold read-only access strictly within scope; separate review accounts from mutating accounts.
- **Secret management:** use secret stores and policy-driven rotation; never hardcode credentials in scripts/dashboards.
- **Data minimization:** retain metadata/evidence references, minimizing raw PII and secrets.
- **RBAC and auditing:** protect data sources, query definitions, metrics catalogs, evidence stores, and decisions.
- **Integrity/provenance:** version control, signed changes where appropriate, event/audit logs, and test versions.
- **Retention/legal hold:** retention and disposal per confirmed obligations; avoid indefinite hoarding.
- **Availability:** backups/restores and alerting for the evidence/metrics system itself.
- **Source health:** detect API permission loss, collector timeouts, parser drift, and asset coverage drops.
- **Separation of duties:** the person fixing a Critical control cannot unilaterally relax criteria to flip FAIL to PASS.
- **Incident response:** if the evidence store is tampered with or loses sources, mark dependent claims REVIEW_REQUIRED/UNKNOWN.

A report file hash supports integrity as implemented; it **does not prove data sources observed the entire system**.

## 39. Self-Assurance: Testing the Metrics Evaluator Itself

To prevent **false-green** metrics, test the evaluator itself.

```mermaid
flowchart TD
    A["Known PASS fixture"] --> E["Metrics evaluator"]
    B["Known FAIL fixture"] --> E
    C["Missing-source / UNKNOWN fixture"] --> E
    D["STALE / new-asset fixture"] --> E
    E --> F["Compare actual vs expected verdict"]
    F --> G{"All matching?"}
    G -->|Yes| H["Publish evaluator version + test evidence"]
    G -->|No| I["Program-health FAIL: block misleading claims"]
    I --> J["Fix rule + independent retest"]
    J --> E
```

Sample tests:

1. Add an asset lacking evidence: denominator must grow, PASS coverage must drop.
2. Empty a source via `permission denied`: must not output "0 findings" as control PASS.
3. Inject expired evidence: must turn STALE.
4. Inject a FAIL into the fixture: evaluator must surface it and notify the right owner.
5. Make a detection canary produce no alert: missed trial must remain in the denominator.
6. Mark a finding CLOSED lacking `verification_ref`: must not count toward verified closures.
7. Expire an exception: control retains its own verdict while risk approval expires.
8. Bump `metricDefinitionVersion`: preserve history and require review before comparing trends.
9. Duplicate events or evidence: must not double-count.
10. Verify **reproducibility** by re-running with the same snapshot and as-of time; outputs must match deterministically.

**A broken assurance pipeline is its own finding**, not merely an "outdated dashboard". If the pipeline cannot measure, dependent claims may turn UNKNOWN even while underlying controls still run.

## 40. Full Project Acceptance Test Suite

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **MET-T01** | Original 12-pair fixture | 6 PASS, 2 FAIL, 1 UNKNOWN, 1 STALE, 2 UNASSESSED |
| **MET-T02** | Critical subset | 2/4 = 50% PASS |
| **MET-T03** | Asset lacking evidence in LEFT JOIN | Remains in expected denominator |
| **MET-T04** | Raw PASS past `valid_until` | Excluded from current PASS |
| **MET-T05** | Evidence observed after AS_OF | UNKNOWN / time-integrity warning |
| **MET-T06** | Control has FAIL evidence | FAIL metric rises, triggers finding/risk workflow |
| **MET-T07** | Test runner ERROR / no permission | UNKNOWN, never auto-PASS/FAIL control |
| **MET-T08** | New asset–control pair | Expected count increases |
| **MET-T09** | Evidence from wrong environment | Rejected for production PASS |
| **MET-T10** | Duplicate evidence | Never inflates expected population |
| **MET-T11** | Baseline version changes | Old verdicts do not auto-qualify for new baseline |
| **MET-T12** | Overdue OPEN finding | Overdue count = 1 in fixture |
| **MET-T13** | CLOSED finding lacking verification | Excluded from verified closures |
| **MET-T14** | Fix deployed without retest | Finding stays OPEN / PENDING_VERIFICATION |
| **MET-T15** | One verified closure | Verified time = 6 hours on sample |
| **MET-T16** | ACTIVE exception | Control FAIL remains visible |
| **MET-T17** | Expired exception | Never auto-extends, triggers review |
| **MET-T18** | PENDING renewal | Never counted as valid approval |
| **MET-T19** | Missed detection canary | Pass share 2/3, missed = 1 |
| **MET-T20** | Mean latency on detected subset | 5.5 minutes, with disclaimer |
| **MET-T21** | Scheduled job skipped | MISSED and evidence gap |
| **MET-T22** | Late event arrives post-snapshot | Versioned reassessment, history kept |
| **MET-T23** | Missing SIEM source | Independent inventory detects it |
| **MET-T24** | Parser reports UP yet semantics broken | Canary FAILS |
| **MET-T25** | Critical cloud account un-onboarded | Critical alert not masked by averages |
| **MET-T26** | Metric formula changed unversioned | Data quality/report governance FAILS |
| **MET-T27** | Evidence link unretrievable | Retrieval gap and review |
| **MET-T28** | Raw token put into report | Privacy/security gate FAILS |
| **MET-T29** | Dashboard 100% on observed, missing assets | Must expose expected vs observed |
| **MET-T30** | Rerun with identical AS_OF/fixture | Deterministic output |

**Minimum acceptance:** MET-T01..MET-T05, MET-T12, MET-T16, MET-T19, and MET-T30 must be demonstrated via outputs/verification logic. Advanced extensions can add fixtures with independent expected results.

## 41. Deliverable Handoff Checklist

- [ ] Defined **security objectives** and at least 3 explicitly scoped assurance claims.
- [ ] Metrics catalog specifies numerators/denominators, units, sources, time basis, owners, and limitations.
- [ ] Authoritative inventory and **12 expected pairs** match the original fixture.
- [ ] Script computes PASS/FAIL/UNKNOWN/STALE/UNASSESSED accurately.
- [ ] Verified PASS coverage = **50.0%**, recorded coverage = **83.3%**.
- [ ] Critical PASS coverage reported separately = **50.0%**.
- [ ] Findings, verified closures, and overdue counts never conflate with merged PR tickets.
- [ ] ACTIVE/PENDING/EXPIRED exceptions **never alter** control verdicts.
- [ ] Missed detection trial remains in denominator; observed latency carries disclaimer.
- [ ] Dashboard displays scope, AS_OF, inventory/baseline/metric versions, and owners.
- [ ] Alerts/runbooks specify actions under proper authority.
- [ ] Tests cover lost sources, stale evidence, and newly appearing assets.
- [ ] Evidence index states clear limitations; zero real secrets or real data.
- [ ] Metric figures explained so leadership never misreads "50% of the system is breached".
- [ ] Remediation list defines **retest verified** criteria rather than stopping at code merges.

### Deliverable Evaluation Criteria — Illustrative 100-Point Rubric

| Category | Max points | Evaluated elements |
| --- | ---: | --- |
| Scope, authoritative population, and control mapping | **20** | Accurate expected pairs, prevents dropped denominators |
| Metric definitions and time/evidence semantics | **20** | Numerators/denominators, freshness, versions, uncertainty |
| Calculation correctness and reproducibility | **20** | Matches fixture outputs, runs deterministically |
| Dashboard and actionability | **15** | Surfaces FAIL/UNKNOWN/Critical items and decisions |
| Data quality, provenance, and evidence security | **10** | Reproducibility/limitations/no secrets |
| Test cases and failure handling | **10** | Source loss, new assets, stale evidence, exceptions |
| Reporting limitations and improvements | **5** | Avoids mistaking metrics for comprehensive security proof |
| **Total** | **100** | — |

This is a **learning rubric**, not a certification standard or enterprise compliance maturity scale.

## 42. Team Extension Exercises

### Group A — Metric Design and Data Sources

1. Write a complete metric contract for `verified_pass_coverage`.
2. Why do `observedAt` and `evaluatedAt` need two distinct fields?
3. If expected population has 12 pairs yet the collector sees 10, why is `10/10=100%` wrong for whole-scope coverage?
4. Add `acct-06/DET` and recalculate expected/UNASSESSED/verified PASS.
5. Design authoritative inventory reconciliation across cloud organization, IdP, and service catalog.
6. Distinguish an evidence source being "UP" from a control being "proven effective".
7. Why can a PASS evidence file with a valid hash still be wrong on scope?
8. Find three potentially misleading metric names and rewrite them unambiguously.
9. Design data validation when timestamps carry mixed timezones.
10. Propose how to store and verify `metricDefinitionVersion`.

### Group B — Remediation and Exceptions

11. Explain why overdue Critical `F-ENC-01` requires escalation even while a fictional exception is ACTIVE.
12. Write closure criteria for `F-DET-01` including source-to-alert retesting.
13. A finding has a merged PR without `verification_ref`: does it count as a verified closure?
14. Compute mean verified time after adding one closure taking 10 hours; compare with the initial single-finding sample.
15. Change `EX-ENC-01` `expires` to 03:59 UTC on November 28. What is the exception status at AS_OF?
16. If `EX-LOG-RENEW` flips to APPROVED while lacking scope/compensating controls, does the demo script have enough basis to conclude ACTIVE?
17. Design an `exception debt` metric tracking cumulative exposure days and renewal counts.
18. Propose safeguards preventing users from altering control verdicts upon risk acceptance.

### Group C — Detection and Reliability

19. Why are two detected trials insufficient to claim system-wide MTTD is 5.5 minutes?
20. Add one more missed trial and compute the new canary pass share.
21. Design a source-to-sink canary for a management IAM event, from event time to on-call acknowledgment.
22. A collector exports `up=1` while its parser is broken. What condition should force the control to FAIL?
23. If a cron job succeeds yet the API returns empty data due to `permission denied`, which status fits?
24. Design metrics separating event-to-ingest latency from ingest-to-alert latency.
25. Propose a test detecting missing sources without trusting the SIEM's own source list.
26. Inject two ERROR jobs into the system; distinguish process success from control PASS.
27. Design a negative fixture forcing the engine to return FAIL.

### Group D — Decisions and Dashboards

28. Build a mock dashboard with two panels: **assurance outcomes** and **program health**.
29. Write a 200–300 word memo explaining why 50% verified PASS does not mean 50% of the system is breached.
30. One Critical control FAILS while overall organizational PASS coverage is 99%. Which metrics must leadership see?
31. Propose alert routing for overdue Critical findings that avoids triggering automated outages.
32. When inventory grows causing coverage to drop, how should reporting differ from coverage dropping due to new control FAILs?
33. Propose how to present unknown share to business owners.
34. A company wants to compare two quarters' dashboards built on different baselines. Which metadata must be retained?
35. Design a self-test of the program metrics themselves to catch false-green states.
36. Distinguish "having evidence" from "evidence sufficient to support a claim".
37. Backup job health PASSES while DR restore outcome is untested. Present the separate claims.
38. Propose how to report vendor evidence UNKNOWN when a new subprocessor is added.
39. Design a system improvement to detect new cloud accounts and check control applicability.
40. Draft a 30-day roadmap upgrading from offline fixtures to **read-only evidence adapters** in an authorized environment.

## 43. Final Project Report Template

Learners should write a concise, structured document that a reviewer can cross-check directly against evidence:

### 43.1. Executive Summary

> Fictional assessment as of `2026-11-28T04:00:00Z` covering 6 assets and 12 required asset–control pairs under `SEC-LAB-1`. Within the fixture scope, 6 pairs hold valid PASS (50%), 2 FAIL, 1 UNKNOWN, 1 STALE, and 2 remain unassessed. There is insufficient basis to conclude all mandatory controls pass; priorities are investigating encryption on `db-01`, detection on `log-01`, IAM evidence freshness, and onboarding `acct-06`. These percentages measure evidence state, not attack probability estimates.

### 43.2. Short Decision Table

| Issue | Current evidence | Decision/task | Reviewer/Owner |
| --- | --- | --- | --- |
| `db-01/ENC` FAIL | `EV-04` and Critical finding | Risk review, remediation/retest; separate exception | Database/Control/Risk owners |
| `log-01/DET` FAIL | `EV-08` and missed canary | Debug parser/analytics, retest, look-back | Detection/SOC |
| `db-01/IAM` STALE | `EV-03` expired | Collect fresh effective IAM readback | IAM owner |
| `ci-01/IAM` UNKNOWN | `EV-05` inconclusive | Investigate source/criteria, retest | Platform/Security |
| `acct-06` UNASSESSED | No evidence | Reconcile inventory, onboard | Cloud Platform |
| `EX-DET-OLD` EXPIRED | Expiry before AS_OF | Never auto-extend, escalate per policy | Risk/GRC |

### 43.3. Assessment Limitations

- Data is synthetic; no real systems were measured.
- BAK PASS reflects **backup job health** only, lacking end-to-end DR evidence.
- Detection tests cover three scenarios and do not prove all attack paths.
- Demo script stores one evidence row/pair without independent provenance validation.
- Legal/contractual risks are unassessed in the fixture; no compliance claimed.
- Exceptions illustrate workflow only and do not replace real approvals.
- Production deployment requires data controls, conflict-resolution algorithms, event-driven invalidation, and independent reviews.

### 43.4. Improvement Plan

**Priority 1:** fix both FAIL controls and address Critical gaps with risk owners. **Priority 2:** re-verify stale/unknown IAM evidence and onboard the new cloud account. **Priority 3:** build detector health/canaries and a validation engine with data-quality gates. **Priority 4:** expand time series, verified remediation trends, and an auditor-ready evidence index. Every task needs an **owner, deadline, acceptance criterion, and retest**.

## 44. References and Applicability Limits

- **NIST SP 800-55 — Performance Measurement Guide for Information Security:** reference for building security measures, management goals, data, analysis, and reporting; confirm current versions when applying.
- **NIST SP 800-137 — Information Security Continuous Monitoring:** linking security data collection/assessment to risk-based decisions.
- **NIST SP 800-53 and NIST SP 800-53A:** security/privacy control catalog and examine/interview/test methods for designing checks, assessments, and evidence.
- **NIST SP 800-37 — Risk Management Framework:** assessment/authorization and continuous monitoring lifecycle.
- **NIST SP 800-30 — Risk Assessment:** grounding for impact, likelihood, uncertainties, and exposure/risk scenarios.
- **NIST Cybersecurity Framework (CSF) 2.0:** Govern/Identify/Protect/Detect/Respond/Recover outcomes for grounding claims and metrics.
- **ISO/IEC 27001, ISO/IEC 27002, and ISO/IEC 27004:** ISMS governance, controls, and monitoring/measurement/evaluation; not automatically statutory law.
- **OWASP ASVS / SAMM:** application security criteria and software testing maturity when metrics cover APIs/SDLC.
- **CIS Controls / CIS Benchmarks:** reference for configurations and control applicability in specific systems.
- **SLSA / software supply chain guidance:** provenance and runtime artifact identity, avoiding scanner passes on images differing from deployments.
- **CSA Cloud Controls Matrix and shared responsibility guidance:** mapping customer/provider controls across cloud and third parties.
- **Internal organizational artifacts in real deployments:** BIA, risk appetite, asset inventories, control catalogs, exception/remediation registers, evidence retention, SOC/DR runbooks, vendor contracts, and legal obligation reviews.

**Security metrics are not a contest for high PASS percentages.** A valuable measurement system must substantiate its **denominators, data sources, freshness, test quality, conclusion scope, and actions upon deviation**. If six control pairs fail to qualify for PASS, the dashboard must display that exact fact; if newly discovered unassessed assets lower pretty percentages, let them drop rather than hiding assets. Only when **risk → claim → evidence → metric → decision → remediation → retest** connect seamlessly do security metrics become a genuinely useful pillar of continuous security assurance.

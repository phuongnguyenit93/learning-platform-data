# Measuring New Findings, Reappeared Findings, and Backlog Age

## 1. Problem Statement: More Alerts Does Not Mean Security Quality Declined

In the **DEVSECOPS_SAST_DAST** module, engineering uses **Semgrep** for rule-based code analysis, **CodeQL** for dataflow tracking, and **OWASP ZAP** for staging runtime observation. After expanding scanner coverage, the dashboard jumps from 60 to 140 findings. Management concludes the development team just “introduced 80 new vulnerabilities.” Reality may look very different:

- 30 findings are in a directory newly covered by the scanner.
- 20 findings are actually 10 shared root causes reported by both Semgrep and CodeQL.
- 15 alerts changed IDs because files moved or fingerprints shifted.
- 10 previously fixed bugs reappeared after a merge.
- 5 bugs are genuinely new in code just landed on `main`.
- One ZAP run lacked a valid authenticated session, leaving critical routes untested; “0 High” in that run is no proof they were fixed.

The goal of **effectiveness metrics** is not to produce a chart with “as few alerts as possible,” but to answer **which issues are truly new, which ones came back, and how long risk has lingered in the backlog**. That requires stable finding identities, event histories, clear timestamps, and trustworthy scan health.

This lesson belongs to the **Effectiveness Metrics** chapter; its direct title is **“Measuring New Findings, Reappeared Findings, and Backlog Age”**. Scope spans SAST/DAST, triage, remediation, and integrating checks into CI/CD. All figures, IDs, repositories, and SQL queries below are **hypothetical learning scenarios**, not queried from any organization's system.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **newly observed**, **newly introduced**, **reappeared after fix**, **manually reopened**, and **stale records**.
2. Define **counting units**: raw result, tool alert, finding instance, canonical issue, remediation ticket, and root cause.
3. Preserve finding identity when lines/paths shift or multiple scanners detect the same bug.
4. Design an **immutable event log**, daily status snapshots, and backlog reconciliation checks.
5. Compute new findings, reappeared findings, current backlog, age since first seen, age of current open episode, time to remediate, and overdue rate.
6. Distinguish milestones: **detected, introduced into code, verified, assigned, fixed, closed, and reappeared**.
7. Compute accurately across Semgrep, CodeQL, and ZAP with varying branches/PRs, roles, environments, query profiles, and scopes.
8. Reject failed/partial/missing-report scans as proof a finding vanished.
9. Build dashboards, alerts, and quality gates built on metrics with explicit denominators.
10. Read scenario tables, run illustrative SQL in a lab, and explain measurement exceptions.

> **Core Principle:** “New findings” must be tied to a **timeframe, scope, and definition**. “Reappeared findings” require a **previously verified fix**. “Backlog age” requires a **start timestamp, status at cutoff, and handling rules for closures/reopens**. Missing any condition makes the numbers easy to misinterpret.

## 2. First Choose What Is Being Counted

| Unit | Example | What Should It Be Used For? |
|---|---|---|
| **Raw result** | One entry in SARIF/JSON or one ZAP alert instance. | Tracking scanner activity and debugging. |
| **Tool alert** | One alert with an ID in Code Scanning/Semgrep. | Tracking per-tool lifecycles. |
| **Finding instance** | One occurrence at a specific file/route/param/version. | Managing test locations and evidence. |
| **Canonical finding** | One security issue consolidated per policy. | Backlog, ownership, finding age. |
| **Root cause** | One validation bypass affecting three endpoints. | Fixing shared causes, prioritization. |
| **Remediation ticket** | One issue-tracker task fixing two findings. | Engineering workflow, not vulnerability count. |
| **Risk acceptance** | Decision to accept one finding with bounds/TTL. | Risk governance, not “fixed”. |

One finding can appear across **multiple** tool alerts; one ticket can fix **multiple** findings. Say “5 new canonical findings,” not vaguely “5 bugs” when the count came from 12 SARIF results.

### 2.1. Define Two Separate Charts

- **Tool observations:** measures what each scanner sees and its detection/noise characteristics.
- **Verified security issues:** measures issues triaged and confirmed per policy.

These two measures complement each other. Never drop all raw alerts just to tidy dashboards, and never sum all raw alerts straight into verified vulnerability counts.

## 3. Unified State Dictionary Without Erasing Provenance

An internal system can use these states:

```text
OBSERVED_UNTRIAGED
OPEN_CONFIRMED
IN_REMEDIATION
FIX_PENDING_VERIFICATION
FIXED_VERIFIED
FALSE_POSITIVE_REVIEWED
RISK_ACCEPTED
REOPENED_MANUALLY
REAPPEARED_AFTER_FIX
NOT_OBSERVED_SCAN_INCOMPLETE
OUT_OF_SCOPE
```

These labels are **illustrative conventions**, not official API enums of Semgrep/CodeQL/ZAP/GitHub. Keep **`source_tool_status`**, **`normalized_state`**, and **`transition_reason`** side by side so tool semantics are preserved.

### 3.1. Event Classification Rules

| Event | Necessarily a New Bug in Code? | Necessarily a Reappearance? |
|---|---|---|
| `FIRST_OBSERVED` | **No**; could be initial scan or scope expansion. | No. |
| `NEW_CODE_VERIFIED` | Evidenced first appearance in code delta. | No, unless a regression of the same root cause. |
| `REAPPEARED_AFTER_VERIFIED_FIX` | Instance appeared after a verified fixed state. | **Yes**, by definition. |
| `REOPENED_BY_REVIEWER` | No; may reflect re-evaluating FP/accepted. | **Not by default**. |
| `RULE_RECONFIGURED` | No; engine/rule changes can emit new alerts. | Not by default. |
| `TOOL_REPORT_MISSING` | No new data. | No. |
| `MOVED_OR_REKEYED` | No; path/fingerprint shifted. | Not by default. |
| `RISK_ACCEPTED` | Issue may still exist. | No, this is a decision change. |

## 4. “Newly Observed” Differs from “Newly Introduced”

- **First observed**: first time a scanner detected the finding within the **selected scope**.
- **Introduced**: when a code change or deployment made the issue **begin existing**.
- **Verified new code issue**: an issue confirmed to reside inside new code against a controlled baseline.

For example, a scanner skipped a Java/Kotlin worker for six months. Once CodeQL is fully enabled, it finds 50 findings in old worker code. They are **newly observed** in the dataset, yet there is zero basis to say 50 vulnerabilities were “introduced this week.”

### 4.1. Communication Terminology Table

| Dashboard Term | Rigorous Phrasing |
|---|---|
| “New findings” | “First observed on default branch, Nov 01–30, within scanned scope.” |
| “Introduced findings” | “Verified inside new commits from this window.” |
| “New alerts” | “New tool alerts, undeduplicated.” |
| “Reopened” | “Manually reopened by reviewer after dismissal/closure.” |
| “Reappeared” | “Observed again following a verified fix.” |

Never force one bar chart labeled “new” to carry five different meanings.

## 5. Locking Scope: Project, Branch, Configuration, and Environment

A finding on **`main`** is not automatically equivalent to a finding on an unmerged PR. A ZAP alert on **staging** does not prove production is vulnerable at that moment. An observation record should include at least:

```text
organization / repository / service / component
branch-or-release / commit-or-build-digest
environment / deployment config
tool / engine version / ruleset-or-policy
scan configuration / language / API scope
tested principal / role / tenant / business state (for DAST)
finding identity / lineage / timestamps
```

### 5.1. Avoiding Multi-Branch Double Counting

- A bug present on `main` and three feature branches is **not necessarily four canonical issues**.
- A bug present only in an unmerged PR can count toward **PR prevention**, yet does not belong in the `main` backlog.
- Findings on older release branches may need a separate backlog if still maintained.
- A project scanned by CodeQL under two categories/configurations can emit two status streams; deduplicate and track scan freshness per configuration.

GitHub documentation emphasizes that alert status on the detail page typically reflects the **default branch**, whereas other branches/configurations may hold different states. Never draw multi-branch stats from a single displayed field.

## 6. Fixing Time Windows and Cutoff Points

Use **half-open intervals**:

\[
W=[t_0,t_1)
\]

An event with `event_time ≥ t0` and `event_time < t1` falls in the period. For instance, **2026-11-01 00:00 UTC up to before 2026-12-01 00:00 UTC** covers November's 30 days. Never use inclusive `BETWEEN` across consecutive periods, or exact-midnight events get counted twice.

### 6.1. Choosing Timezones

- Store timestamps in **UTC with timezone**.
- Apply display timezones (e.g., `Asia/Ho_Chi_Minh`) only when rendering local-day reports.
- Never mix “detection day in UTC” with “fix day in local time” and produce erroneous negative/positive ages.
- For daily ages, decide between **elapsed 24-hour days**, **calendar days**, or **business days**; publish formulas and examples.

### 6.2. Cutoffs with Late-Arriving Data

A ZAP scan running overnight on Nov 30 may finish morning Dec 01, yet its observations belong to the **scan time**, not merely collector ingestion time. Store `observed_at`, `ingested_at`, and `effective_at` so past periods can be **restated** when late events arrive.

## 7. Bi-Temporal Model: When It Happened vs When We Learned

| Field | Meaning |
|---|---|
| `event_time` | When the state effectively took effect per source. |
| `observed_at` | When the scanner observed the occurrence. |
| `ingested_at` | When the data warehouse received the record. |
| `triaged_at` | When an analyst verified the decision. |
| `introduced_at` | When the vulnerability entered the build/code, if evidenced. |
| `first_seen_at` | First observation inside the tracking scope. |
| `fixed_verified_at` | When the fix was verified in a valid build/scan. |
| `last_seen_at` | Most recent evidence of persistence. |
| `as_of_at` | Cutoff timestamp for building a snapshot/report. |

Never treat ticket `updated_at` as `first_seen_at`: changing an assignee, severity, or comment updates `updated_at` while the bug remains old.

### 7.1. Immutability Recommendation

Never overwrite `first_seen_at` each time a scan re-sees an issue, and never erase historical `fixed_verified_at` when an issue reappears. Maintain an **event log** and build state projections.

## 8. Lifecycle Model as Events

```mermaid
stateDiagram-v2
    [*] --> Observed: First observed
    Observed --> Open: Triage confirmed
    Observed --> FalsePositive: Verified false positive
    Open --> InProgress: Owner assigned
    InProgress --> PendingVerify: Fix merged
    PendingVerify --> Fixed: Validated scan/test
    Fixed --> Reappeared: Same issue observed again
    Reappeared --> InProgress: Remediation
    FalsePositive --> Open: Reviewer manually reopens
    Open --> Accepted: Time-bound risk acceptance
    Accepted --> Open: Exception expires/revoked
    Reappeared --> Fixed: Fix revalidated
```

**Never assume every arrow is automatic.** A finding disappearing because a tool failed to run, scope changed, or the scanner errored must never jump automatically to `Fixed`.

### 8.1. Simple Event Log

```yaml
# Illustrative internal schema, not a vendor API.
event:
  event_id: "EV-00017"
  finding_id: "CF-1042"
  event_type: "REAPPEARED_AFTER_VERIFIED_FIX"
  from_state: "FIXED_VERIFIED"
  to_state: "OPEN_CONFIRMED"
  event_time_utc: "2026-11-12T09:20:00Z"
  ingested_at_utc: "2026-11-12T09:23:00Z"
  scan_run_id: "codeql-run-123"
  source_tool: "codeql"
  commit: "<full-sha>"
  rule_id: "<stable-rule-id>"
  actor: "trusted-state-reducer"
  evidence_ref: "<restricted-link>"
```

## 9. What Counts as “Fixed”?

With SAST, once a patch merges and a scanner runs on the right commit and source scope, it may **stop detecting** the issue. Yet “no longer in the report” is insufficient:

- Did the scan **succeed** across all required languages/modules/rules?
- Did the fingerprint shift due to moved code or rule upgrades?
- Was the alert **dismissed/ignored** rather than actually fixed?
- Does the vulnerable code still live on a release branch or old artifact?
- Did regression/negative tests pass?
- Did CodeQL finish full extraction without query-pack errors?

With ZAP DAST, test the **same endpoint, role, tenant, and fixture/business state** on the new build and prove the violating behavior is gone. A `401` caused by an expired session does not prove BOLA was fixed.

### 9.1. Separating Three Remediation Milestones

1. `FIX_COMMITTED` — code patch committed.
2. `FIX_DEPLOYED` — exact build reached the environment under test.
3. `FIX_VERIFIED` — checks with sufficient health/coverage confirm the flaw is gone.

SLAs can measure against different milestones; declare which one. To evaluate **risk in operational environments**, deployed/verified milestones are typically more relevant than PR closed.

## 10. “Reappeared” Requires a Trustworthy Prior Fix

In this lesson, a **reappearance** counts when:

1. A canonical finding or root cause previously achieved **`FIXED_VERIFIED`**.
2. A subsequent **valid, sufficiently covered** run detects the **same issue** within an equivalent scope.
3. Correlation/triage confirms it is not merely a **fingerprint, path, query rule, or tool change**.
4. A **`REAPPEARED_AFTER_VERIFIED_FIX`** event exists with timestamp and evidence.

Example: a Nov 01 PR fixes a missing tenant ownership check; integration tests and negative DAST pass. On Nov 20 a refactor drops the check; DAST as user B reads user A's order, corroborated by CodeQL. That is a real regression and increments **reappearance count**.

**Count by canonical finding or root cause**, rather than summing two tool alerts as two reappearances.

## 11. User “Reopened” Differs from Natural “Reappeared”

Sometimes a reviewer marked an alert `False Positive`, then later discovered an overlooked condition and reopened the same alert. **Code did not change.** That is:

- `REOPENED_BY_REVIEWER` or `TRIAGE_DECISION_REVERSED`.
- Must not be added to **code regression rate** when no fix-then-reintroduction occurred.
- Can feed a **review quality metric**, prompting analysis of why the prior classification erred.

GitHub documentation distinguishes audit events such as **`code_scanning.alert_reappeared`** (fixed then reappeared) and **`code_scanning.alert_reopened_by_user`** (dismissed alert reopened by a user). These two events **should not be merged** during root-cause analysis.

References: [GitHub audit events](https://docs.github.com/en/enterprise-cloud@latest/admin/monitoring-activity-in-your-enterprise/reviewing-audit-logs-for-your-enterprise/audit-log-events-for-your-enterprise), [Resolving code scanning alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts).

## 12. Accepted Risk, False Positive, and “No Longer Open” Are Not Synonymous

| Decision | Is Code Safer? | How Should Backlog Count It? |
|---|---|---|
| `FIXED_VERIFIED` | Evidence proves behavior/issue fixed. | Closed out of unresolved backlog. |
| `FALSE_POSITIVE_REVIEWED` | Does not prove code changed; proves alert false. | Separate from verified vulnerability backlog; keep audit. |
| `RISK_ACCEPTED` | Issue may still exist. | **Keep in risk inventory**; separate from actionable queue if policy dictates. |
| `OUT_OF_SCOPE` | No security verdict yet. | Separate and document owner/scope. |
| `SCAN_INCOMPLETE` | No proof of fix. | Retain prior state or mark unknown; never auto-close. |
| `DUPLICATE_LINKED` | Identity already consolidated. | Do not add two canonical issues; keep mapping. |

If reporting both “engineering fix backlog” and “outstanding risk,” use **two explicit denominators**; removing `RISK_ACCEPTED` from every chart makes backlog shrink while risk remains unchanged.

## 13. Stable Finding Identity Matters More Than Line Numbers

Suppose the same Java issue moves from `AuthService.java:81` to `AuthPolicy.java:148` during refactoring. Using the key:

```text
repository + file_path + line + rule_id
```

causes the system to treat the old issue as fixed and open a brand-new issue—creating **false churn**. A stronger key combines:

- Stable tool alert ID / partial fingerprint where available.
- Rule ID and **source/sink/dataflow semantics**.
- Normalized repository/component and method/function.
- Code context and lineage across Git renames/moves.
- Violated security property, plus tenant/endpoint/parameter for DAST.
- Triaged canonical issue ID and historical mappings.
- Audited evidence/manual overrides when matching is uncertain.

### 13.1. Beware Over-Merging

Never merge two SQL injections at different sinks into one just because they share a CWE, or merge BOLAs across two distinct tenant policies just because URL templates match. **Deduplication must track confidence and allow reviewers to split.**

## 14. SARIF Fingerprints and “Sudden Alert Spikes”

GitHub code scanning uses fingerprints to track results across scans. Per SARIF guidance, `partialFingerprints` match across line shifts, while `ruleId` and relative paths should stay stable. Changing source roots/paths or rule IDs can make the system close one alert and open another for the **exact same bug**.

Source: [GitHub SARIF support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support).

### 14.1. When “New” Spikes Suddenly

1. Did the tool version/engine/ruleset change?
2. Did checkout path, working directory, or source root change?
3. Did `runAutomationDetails.id` / SARIF category change?
4. Did another scanner upload using the same rule ID?
5. Did the code diff genuinely introduce issues?
6. Were fingerprints stripped in an exporter/upload path?
7. Are file renames/moves and PR branches handled differently?
8. Did the default branch change?
9. Did prior scans lack coverage?
10. Flag **`IDENTITY_OR_COVERAGE_CHANGE`** before comparing months.

### 14.2. Never Edit Fingerprints Manually to Polish Dashboards

If the canonicalization algorithm changes, build a **versioned lineage mapping**, backfill with an audit trail, and preserve raw alerts. Never overwrite raw data just to shrink “new findings”.

## 15. Semgrep: New Findings and Sources of Count Drift

Semgrep outputs **JSON/SARIF**, rule IDs, paths, locations, and engine/edition-dependent metadata. When measuring:

- Separate local `semgrep scan` results from `semgrep ci`/platform findings.
- Record version, ruleset, and engine; do not treat every local run as triaged.
- Use tool-supplied stable identifiers where available without assuming IDs never change across versions.
- Count skips/timeouts/ignores, especially in critical files.
- Distinguish PR/branch baselines from the default branch.
- Avoid double-counting overlapping rules across multiple configs or runners.
- If a local rule changes ID/body, verify identity lineage before calling findings “new”.

**Semgrep detecting more** after enabling new rules is a coverage improvement—it does not prove developers just introduced every one of those bugs.

References: [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference), [Semgrep documentation](https://semgrep.dev/docs/).

## 16. CodeQL: One Alert Across Multiple Branches and Databases

CodeQL requires proper source extraction, query packs, and SARIF analysis context. If a Java/Kotlin database omits Kotlin, **you cannot conclude Kotlin alerts were fixed just because the run returned empty**.

Points to monitor:

- `database create` success and observed source coverage.
- Query execution completion and stable query pack/version.
- Valid `--sarif-category`/run categories for multi-language scans.
- Default-branch alerts vs PR/release branches.
- Correlating alerts/fingerprints across refactors.
- GitHub can retain **stale configurations**: one configuration runs daily while another stalls for weeks, desynchronizing states.
- Reopened by user differs from reappeared after fix.

Sources: [Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts), [Resolving alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts).

## 17. ZAP DAST: Same URL Does Not Always Mean Same Issue

A ZAP alert carries rule/plugin ID, URL, parameter, method, risk, confidence, and HTTP evidence. When normalizing:

```text
environment + origin + path template + HTTP method
+ parameter/input location + test principal/role
+ tenant/object fixture + security property + rule ID
```

Never drop environment or role when they distinguish behavior. For example, `GET /orders/{id}` as user A returning B's data on staging is a BOLA finding, whereas `GET /orders/{id}` as admin may be allowed by policy. A `401` caused by ZAP **losing its session** is no proof a finding was fixed.

### 17.1. Valid DAST “Fixed” Conditions

- Target matches the deployed build.
- Auth session is valid and principal matches.
- Requests reached the intended backend.
- Positive/negative controls pass per policy.
- Rule/test case fits and side effects are controlled.
- Never rely solely on a ZAP alert disappearing.

DAST has **coverage gaps** across endpoints/roles/states and is harder to “scan exhaustively” than source files. Record missing cells and explain them before marking fixed/reappeared.

Sources: [ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/), [ZAP Authentication](https://www.zaproxy.org/docs/desktop/features/authentication/).

## 18. Without a Valid Scan, Never Emit a “Fixed” Event

```mermaid
flowchart TD
    A["Previous finding OPEN"] --> B["Run N detects no result"]
    B --> C{"Run N healthy & required scope covered?"}
    C -- "No" --> D["KEEP_LAST_VERIFIED_STATE + COVERAGE_UNKNOWN"]
    C -- "Yes" --> E{"Matched identity and regression controls?"}
    E -- "No" --> F["REVIEW_IDENTITY_OR_SCOPE"]
    E -- "Yes" --> G["Candidate fixed"]
    G --> H{"Required fix verification passed?"}
    H -- "No" --> I["FIX_PENDING_VERIFICATION"]
    H -- "Yes" --> J["FIXED_VERIFIED"]
```

Also track `last_valid_scan_at` per scope. If a repository goes unscanned for two months, **backlog age keeps climbing**, and dashboards must display **staleness**—never auto-generate “fixed” from missing alerts.

## 19. Data Sources to Collect, Prioritizing Immutability

| Source | Data Examples | Role |
|---|---|---|
| Scanner raw outputs | SARIF, JSON, ZAP reports, and scan-run metadata. | Raw evidence. |
| Scanning platform API | Alert ID, status, first/last seen, rule, branch. | Alert lifecycle. |
| Git/CI | Commit SHA, merge time, branch, job run status. | Mapping introduced/revisions. |
| Deployment | Release/build digest, `deployed_at`, environment. | Runtime exposure duration. |
| Issue tracker | Assignee, triage, due date, fixed proof. | Owner and workflow. |
| Risk register | Accepted-risk scope, approver, TTL. | Prevent turning acceptance into fix. |
| Audit log | Reopened/reappeared/fingerprint changes. | State transition events. |
| Coverage inventory | Required source files, APIs/roles/fixtures. | Proving scan completeness. |

### 19.1. Do Not Collapse Everything into One “Status” Column

A record must keep **source status** and **normalized status** with a mapping version; if a vendor alters enum semantics, do not retroactively rewrite history without verification.

## 20. Proposed Data Model

A clean design uses four logical tables:

```sql
-- Illustrative PostgreSQL, training schema only.
CREATE TABLE canonical_findings (
    finding_id        text PRIMARY KEY,
    repository        text NOT NULL,
    component         text NOT NULL,
    scope_id          text NOT NULL,
    severity          text NOT NULL,
    first_seen_at     timestamptz NOT NULL,
    introduced_at     timestamptz NULL,
    owner_team        text NULL,
    risk_due_at       timestamptz NULL
);

CREATE TABLE finding_events (
    event_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    finding_id        text NOT NULL REFERENCES canonical_findings(finding_id),
    event_type        text NOT NULL,
    from_state        text NULL,
    to_state          text NOT NULL,
    event_time        timestamptz NOT NULL,
    ingested_at       timestamptz NOT NULL,
    scan_run_id       text NULL,
    evidence_ref      text NULL,
    UNIQUE(finding_id, event_type, event_time, scan_run_id)
);

CREATE TABLE scanner_runs (
    scan_run_id       text PRIMARY KEY,
    scope_id          text NOT NULL,
    commit_sha        text NOT NULL,
    scanner_name      text NOT NULL,
    scan_finished_at  timestamptz NULL,
    health_state      text NOT NULL,
    coverage_state    text NOT NULL,
    report_state      text NOT NULL
);

CREATE TABLE observation_links (
    tool_alert_key    text NOT NULL,
    scanner_name      text NOT NULL,
    finding_id        text NOT NULL REFERENCES canonical_findings(finding_id),
    scan_run_id       text NOT NULL REFERENCES scanner_runs(scan_run_id),
    match_confidence  text NOT NULL,
    PRIMARY KEY(tool_alert_key, scanner_name, scan_run_id)
);
```

Do not run this SQL on production databases. Production schemas require tenant isolation, authorization, per-source event idempotency, versioned identity matching, and consistency constraints.

### 20.1. Why Keep `observation_links`?

One canonical finding can link to two CodeQL alerts, one Semgrep alert, and one ZAP test. When counting **new bugs by root cause**, count `finding_id`; when counting **tool alerts**, count `tool_alert_key` within the matching scan/scope.

## 21. Event Sourcing and Daily Snapshots

The **event log** appends every state transition without deleting history. A **snapshot** at 00:00 UTC on a given day is reconstructed from the latest event **prior to** cutoff:

```text
2026-11-01T00:00Z  state: OPEN
2026-11-10T10:00Z  state: FIXED_VERIFIED
2026-11-25T09:00Z  state: REAPPEARED_AFTER_FIX -> OPEN
2026-11-27T17:00Z  state: FIXED_VERIFIED
2026-12-01T00:00Z  snapshot: FIXED
```

An end-of-period snapshot shows only **FIXED**, yet history holds **a mid-period regression**. Thus **reappearance events** must come from the event log rather than diffing two end-of-period snapshots.

### 21.1. Idempotency

A webhook may retry or an API may return the same event repeatedly. Enforce unique event keys or source event IDs; otherwise, one `REAPPEARED` replayed three times creates three fake regressions.

## 22. First-Observed Findings Formula

For canonical finding `f` and scope `S`:

\[
NewObserved(W,S)=
|\{f:\ first\_seen(f,S)\in W\}|
\]

**Condition:** a finding must not be recounted when the rule runs a second time in the same window. Split `NEW_OBSERVED` into:

- **New code verified** — backed by introducing commit/diff evidence.
- **Newly discovered legacy** — newly enabled scanner / expanded scope.
- **Unknown introduction** — lacking introduction-time evidence.
- **Identity churn suspected** — fingerprint/ID shifted.

### 22.1. Three Numbers Reported Side by Side

```text
Newly observed findings: 24
  Verified introduced in new code: 7
  Legacy newly covered: 12
  Introduced time unknown: 5
```

These groups are disjoint and sum `7+12+5=24`; in real data prior to triage, include an `unclassified` bucket instead of guessing.

## 23. Reappeared Findings Formulas

Two counts have distinct meanings:

\[
ReappearanceEvents(W)=
\#\{e: type(e)=REAPPEARED\_AFTER\_VERIFIED\_FIX,\ time(e)\in W\}
\]

\[
DistinctReappeared(W)=
|\{finding\_id(e):e\in ReappearanceEvents(W)\}|
\]

For example, finding A reappears twice in a month and B once:

- **Reappearance events = 3**.
- **Distinct findings reappeared = 2**.

To measure **reappearance rate**, the denominator should be a **fixed cohort with sufficient follow-up scans**, not new findings in the same month:

\[
RecurrenceRate_{H}=
\frac{\text{Findings in fixed cohort reappearing within }H}
{\text{Fixed findings with full follow-up window }H}
\]

For example, 20 findings fixed in the October cohort all had 30 days of valid follow-up scans; three returned within 30 days:

\[
RecurrenceRate_{30d}=3/20=15\%.
\]

**Never compare last month's 30-day rate against an earlier cohort** when many recent findings lack 30 days of follow-up—that introduces bias.

## 24. Review-Driven Reopen Rate Must Be Measured Separately

\[
ManualReopenRate=
\frac{\text{Dismissed/closed findings reopened by reviewers in window}}
{\text{Dismissed/closed findings eligible for monitoring}}
\]

This metric reflects **triage workflow**, not directly code regressions. Classify into:

- Reopened due to wrong false-positive decision.
- Reopened due to expired risk exception.
- Reopened due to policy change.
- Reopened due to extra review evidence while code stayed unchanged.
- Reopened due to tool/platform migration.

Do not add these into `ReappearanceEvents` unless there was **`FIXED_VERIFIED` → observed again**.

## 25. Backlog Age Since First Observed

At snapshot `T` for a finding still in the **risk inventory**:

\[
Age_{first}(f,T)=
\frac{T-first\_seen\_at(f)}{24\text{ hours}}
\]

Unit is **elapsed days**, possibly fractional. For integer-day dashboards, pick `floor` or UTC day boundaries and state your choice. Using calendar-day differences can yield different numbers when `first_seen` and `T` fall mid-day.

### 25.1. Age Never Resets on Assignee Changes

A finding transferred from Team A → Team B after 40 days is still a 40-day-old known finding. Never overwrite `first_seen_at` with reassignment dates. You may track **time in current owner team** separately without masking risk age.

## 26. Current Open Episode Age Differs from Historical Age

If a finding appeared Oct 01, was fixed Oct 10, and reappeared Nov 12:

- **Age since first observed** on Dec 01: 61 days.
- **Current open episode age** from Nov 12 to Dec 01: 19 days.
- **Number of reappearance events**: 1.
- **Cumulative open exposure time**: sum the intervals the issue was actually open per state transitions.

Both ages are useful:

| Metric | Decision Supported |
|---|---|
| `age_since_first_seen` | Exposing chronic security debt and repeat recurrences. |
| `age_current_open_episode` | Measuring handling time since latest reopen. |
| `cumulative_unresolved_days` | Measuring total unresolved intervals, excluding fixed periods. |
| `time_since_last_valid_scan` | Evidence staleness, **not finding age**. |

**Never reset `first_seen_at` to lower backlog age**, and never use age since first seen as current-episode SLA age if policy defines otherwise.

## 27. MTTR/MTTF Cannot Replace Backlog Age

Related measures:

- **Time to triage (TTT):** `triaged_at - first_seen_at` per agreement.
- **Time to first fix (TTFF):** `first FIXED_VERIFIED - first_seen_at`.
- **Time to remediate (TTR):** from defined start (detected/confirmed/assigned) to **verified fixed**.
- **Current unresolved age:** `as_of - first_seen_at` for remaining open findings.
- **Time in accepted risk:** duration spent in risk-accepted status.
- **Regression time:** `reappeared_at - previous_fixed_verified_at`.

**Mean TTR computed only on closed findings** can look better when teams tackle easy tasks and leave hard issues open—that is **survivorship bias**. Report backlog age median/P90 **alongside** mean/median verified remediation time.

### 27.1. Never Use “MTTR” Without Explaining Start/End

One team measures from ticket assignment, another from scanner first-seen, a third from fix merge. Their numbers cannot be compared directly.

## 28. Backlog at Cutoff Time

Definition:

\[
Backlog(T,S)=|\{f\in S:state(f,T)\in U\}|
\]

where `U` is the set of states **not yet fixed and not removed from risk inventory per policy**. For example:

```text
U = OPEN_CONFIRMED,
    IN_REMEDIATION,
    FIX_PENDING_VERIFICATION,
    REAPPEARED_AFTER_FIX,
    RISK_ACCEPTED
```

For an **actionable remediation queue**, `RISK_ACCEPTED` can be separated while **still reporting outstanding accepted risks separately**. Never equate accepted risk with fixed.

### 28.1. Two Backlogs Can Coexist

```text
Unresolved risk inventory: 60 findings
  Active remediation: 43
  Risk accepted with approval: 12
  Awaiting verification: 5

Verified fix backlog cleared: 0 in those 60
```

These illustrative numbers show 60 findings remain unfixed in code even if the engineering tracker displays only 43 active tasks.

## 29. End-to-End Data Example: November 2026 Period

Scope: **Orders `main` branch** with stable project/language/scan policy; cutoff **2026-12-01 00:00 UTC**. Each row is a distinct **canonical finding**; G exists only on a PR and falls outside `main`.

| ID | First Observed | Events Before / During November | Status Dec 01 |
|---|---|---|---|
| **A** | Oct 01 | Open since October, unfixed. | OPEN |
| **B** | Nov 03 | First seen, unfixed. | OPEN |
| **C** | Nov 04 | First seen; fix verified Nov 08. | FIXED |
| **D** | Oct 15 | Fixed before November; **reappeared Nov 12**. | OPEN |
| **E** | Oct 20 | Dismissed before November; reviewer **reopened Nov 20**. | OPEN |
| **F** | Nov 06 | New; fixed Nov 10; **reappeared Nov 25**; re-fixed Nov 27. | FIXED |
| **G** | Nov 14 | First seen on unmerged PR. | PR-ONLY |
| **H** | Nov 18 | Scanner expanded scope, found old code; introduction age **unknown**. | OPEN |
| **I** | Nov 19 | New; **risk accepted Nov 21**, unfixed. | ACCEPTED |
| **K** | Nov 07 | New; unfixed. | OPEN |
| **L** | Nov 29 | New; unfixed. | OPEN |

From this table, within **`main`** scope:

- **Newly observed canonical findings:** B, C, F, H, I, K, L = **7**.
- **Newly introduced verified:** table lacks sufficient evidence; **do not automatically put 7**.
- **Reappearance events:** D on Nov 12 and F on Nov 25 = **2**.
- **Manual reopen events:** E on Nov 20 = **1**.
- **Verified fix events:** C once, F twice = **3**; **2 distinct findings** fixed.
- **Unresolved risk backlog at Dec 01:** A, B, D, E, H, I, K, L = **8**.
- **PR-only G:** excluded from `main` backlog.

### 29.1. Why Is D Not Counted as a “New” Bug?

D was known since October and fixed. When it returned in November, it was a **reappearance**, not a first observation. F was both new in the period and returned in the period, so it belongs to **two different metrics**: newly observed and reappearance event. That is not double counting once readers understand each metric tracks a distinct event.

## 30. Calculating Backlog Age from the Table Above

For simplicity, all dates are **00:00 UTC**, measuring elapsed days up to 2026-12-01:

| ID | First Observed | Age Since First Seen (Days) | Current Open Episode (Days) |
|---|---|---:|---:|
| A | Oct 01 | 61 | 61 |
| B | Nov 03 | 28 | 28 |
| D | Oct 15 | 47 | 19 (from Nov 12) |
| E | Oct 20 | 42 | 11 (reopened Nov 20) |
| H | Nov 18 | 13 | 13 |
| I | Nov 19 | 12 | 12 |
| K | Nov 07 | 24 | 24 |
| L | Nov 29 | 2 | 2 |

Sorted **first-seen** ages ascending:

```text
2, 12, 13, 24, 28, 42, 47, 61
```

- **Backlog count:** 8.
- **Median first-seen age:** `(24 + 28) / 2 = 26 days`.
- **Count over 30 days:** A, D, E = **3/8 = 37.5%**.
- **Nearest-rank P90:** rank `ceil(0.90 × 8) = 8` → **61 days**.
- **Median current open episode age:** sorted `2, 11, 12, 13, 19, 24, 28, 61` → `(13 + 19) / 2 = 16 days`.

**Note:** `nearest-rank` percentiles differ from `percentile_cont` (interpolation) in SQL/BI. Never compare P90s from two methods without stating how they were calculated.

### 30.1. H's Age Has a Data Limitation

H was newly detected due to scanner expansion, yet **the code may have existed longer than 13 days**. Thus “age since first observed = 13” is accurate, whereas “vulnerability existed for exactly 13 days” has **no basis**. Mark `introduced_at = unknown`.

## 31. Backlog Balance Equation

Within a stable scope using proper lifecycle events:

\[
B_{end}=B_{start}+N+R+M-F-X
\]

Where:

- `N`: first-observed findings entering the unresolved backlog.
- `R`: reappearance events returning fixed findings to the backlog.
- `M`: manual reopen events returning findings from excluded states to the backlog.
- `F`: verified fix transitions removing findings from the unresolved backlog.
- `X`: transitions out of the backlog **explicitly defined by policy** (e.g., confirmed false positive), never silently hidden as accepted.

**November table example:** Opening unresolved was only A = **1**. During the period `N = 7, R = 2, M = 1, F = 3, X = 0`:

\[
1+7+2+1-3-0=8.
\]

This reconciles with the 8 outstanding at period end. **I was accepted yet stays in the unresolved risk inventory**, so it is not subtracted from this backlog.

### 31.1. When the Equation Fails to Reconcile

Investigate:

1. Scope changed—projects/branches added or dropped.
2. Events ingested twice or arrived late.
3. ID churn, merging/splitting canonical findings.
4. Transitions outside the taxonomy, such as `OUT_OF_SCOPE`.
5. An event tried to close an issue absent from opening backlog.
6. Accepted risks dropped from the denominator without recording `X`.
7. Snapshots pulled under a different UTC boundary than events.
8. Invalid scans auto-closed issues.

Never patch mismatches by adding an “adjustment row” without root cause and audit trail.

## 32. SQL Counting First-Observed Within a Time Window

In PostgreSQL, assuming `first_seen_at` captures first sight inside the tracking scope:

```sql
-- November UTC, normalized Orders main scope.
SELECT COUNT(*) AS newly_observed_findings
FROM canonical_findings
WHERE scope_id = 'orders-main'
  AND first_seen_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_seen_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
```

**Limitation:** this measures `newly_observed`, not “introduced by new code.” Data must exclude PR-only scopes, duplicate canonical IDs, and legacy imports as defined by reporting rules.

### 32.1. Classifying New Observations

```sql
-- Assumes the system adds an introduction_class column after triage.
SELECT introduction_class, COUNT(*) AS findings
FROM canonical_findings
WHERE scope_id = 'orders-main'
  AND first_seen_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_seen_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY introduction_class;
```

The column `introduction_class` is **absent from the minimal schema in Section 20**; it is a suggested extension requiring declaration/triage before running. Example values: `NEW_CODE_VERIFIED`, `LEGACY_NEWLY_COVERED`, `UNKNOWN`.

## 33. SQL Counting Reappearances Separately from Manual Reopens

```sql
-- Event-based: the same finding can have multiple reappearances.
SELECT
  COUNT(*) FILTER (
    WHERE event_type = 'REAPPEARED_AFTER_VERIFIED_FIX'
  ) AS reappearance_events,
  COUNT(DISTINCT finding_id) FILTER (
    WHERE event_type = 'REAPPEARED_AFTER_VERIFIED_FIX'
  ) AS distinct_reappeared_findings,
  COUNT(*) FILTER (
    WHERE event_type = 'REOPENED_BY_REVIEWER'
  ) AS manual_reopen_events
FROM finding_events
WHERE event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
```

**In production you must join and filter by scope `orders-main`** (or apply Row-Level Security) because the example event table lacks `scope_id`. The query above only demonstrates separating event types; a multi-scope warehouse would return org-wide totals. Scope-correct version:

```sql
SELECT e.event_type,
       COUNT(*) AS events,
       COUNT(DISTINCT e.finding_id) AS distinct_findings
FROM finding_events e
JOIN canonical_findings f ON f.finding_id = e.finding_id
WHERE f.scope_id = 'orders-main'
  AND e.event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND e.event_time <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND e.event_type IN (
      'REAPPEARED_AFTER_VERIFIED_FIX',
      'REOPENED_BY_REVIEWER'
  )
GROUP BY e.event_type
ORDER BY e.event_type;
```

**Do not fold `reopened_by_user` into `reappeared`** just because the names sound alike.

## 34. SQL Reconstructing As-Of Backlog Using Latest State

```sql
WITH latest AS (
    SELECT DISTINCT ON (f.finding_id)
        f.finding_id,
        f.first_seen_at,
        e.to_state,
        e.event_time,
        f.severity
    FROM canonical_findings f
    JOIN finding_events e ON e.finding_id = f.finding_id
    WHERE f.scope_id = 'orders-main'
      AND e.event_time < TIMESTAMPTZ '2026-12-01 00:00:00+00'
    ORDER BY f.finding_id, e.event_time DESC, e.event_id DESC
)
SELECT COUNT(*) AS unresolved_risk_backlog
FROM latest
WHERE to_state IN (
    'OPEN_CONFIRMED',
    'IN_REMEDIATION',
    'FIX_PENDING_VERIFICATION',
    'REAPPEARED_AFTER_FIX',
    'RISK_ACCEPTED'
);
```

### 34.1. Caution with “Latest Event”

For this query to be accurate:

- Every canonical finding needs **at least one initial state event**.
- Event `to_state` must be a valid state, not merely an event reason.
- Event ingestion must be deduplicated with stable ordering.
- If events are backdated, define effective ordering and restatement capability.
- `RISK_ACCEPTED` counts as outstanding per risk inventory policy.
- Merges/splits or `OUT_OF_SCOPE` transitions require extra projection logic.

Do not treat this as a complete production engine; it is a didactic SQL example for snapshots.

## 35. SQL Computing Backlog Age and Overdue Rate

```sql
WITH latest AS (
    SELECT DISTINCT ON (f.finding_id)
        f.finding_id,
        f.severity,
        f.first_seen_at,
        f.risk_due_at,
        e.to_state
    FROM canonical_findings f
    JOIN finding_events e ON e.finding_id = f.finding_id
    WHERE f.scope_id = 'orders-main'
      AND e.event_time < TIMESTAMPTZ '2026-12-01 00:00:00+00'
    ORDER BY f.finding_id, e.event_time DESC, e.event_id DESC
),
open_risks AS (
    SELECT *,
       EXTRACT(EPOCH FROM (
         TIMESTAMPTZ '2026-12-01 00:00:00+00' - first_seen_at
       )) / 86400.0 AS age_days
    FROM latest
    WHERE to_state IN (
      'OPEN_CONFIRMED','IN_REMEDIATION',
      'FIX_PENDING_VERIFICATION','REAPPEARED_AFTER_FIX',
      'RISK_ACCEPTED'
    )
)
SELECT
   COUNT(*) AS outstanding,
   ROUND(AVG(age_days)::numeric, 2) AS mean_age_days,
   ROUND((
       percentile_cont(0.5) WITHIN GROUP (ORDER BY age_days)
   )::numeric, 2) AS median_age_days,
   COUNT(*) FILTER (WHERE age_days > 30) AS older_than_30,
   COUNT(*) FILTER (
       WHERE risk_due_at IS NOT NULL
         AND risk_due_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
   ) AS overdue_by_policy
FROM open_risks;
```

**Do not confuse count > 30 days with SLA overdue count**: actual SLAs can be 7, 30, or 90 days depending on severity, exposure, policy, and exceptions. This query computes **elapsed age since `first_seen`**, not **current-open episode age**.

## 36. Computing Episode Age When a Finding Reopens

Capture the timestamp of the **transition into the current open state**, not just `first_seen`. A clear design:

```text
For each canonical finding:
  events = state transitions ordered by effective time, then event id
  current_state = state at as_of
  if current_state is unresolved:
      episode_started_at = timestamp of latest transition
          from a resolved/excluded state into an unresolved state
          OR first observation if never resolved
      age_current_episode = as_of - episode_started_at
  else:
      exclude from current-open aging
```

### 36.1. Cases That Must Be Handled

- `OPEN → IN_REMEDIATION` **does not reset** the episode.
- `OPEN → ACCEPTED_RISK` if accepted remains unresolved **does not reset** the episode.
- `FIXED → REAPPEARED` **resets the episode**, not `first_seen`.
- `FALSE_POSITIVE → REOPENED_BY_REVIEWER` starts a new episode.
- `OPEN → TRIAGED` changing assignee **does not reset** the episode.
- `OUT_OF_SCOPE → re-enter scope` may need its own episode/recorded reason.
- If no transition into unresolved exists in the event log, mark `EPISODE_START_UNKNOWN`.

## 37. Age Buckets and Percentiles Beat Mean Age

A dashboard should show an age distribution:

| Age Bucket | Example Count | Meaning |
|---|---:|---|
| 0–7 days | 10 | Newly triaged. |
| 8–30 days | 18 | Work in progress. |
| 31–60 days | 12 | Needs SLA/owner review. |
| 61–90 days | 6 | Risk of prolonged overdue status. |
| Over 90 days | 4 | Needs escalation / risk review. |

Total backlog = 50 when buckets are disjoint and exhaustive. Define explicit interval comparisons like `[0,8)` and `[8,31)` so boundary days are not double-counted.

### 37.1. P50, P90, Max, and “Oldest Five”

- **Median/P50:** typical age, resilient to single outliers.
- **P90:** highlights the aging tail of the backlog.
- **Max:** spots the single oldest outstanding issue, sensitive to outliers.
- **Top five oldest:** concrete findings needing owner action.
- **Count overdue:** tied to SLA/risk policy, not raw age alone.
- **Share overdue:** overdue / outstanding within the right scope.

Never use mean age alone to claim improvement: mean backlog age can drop simply by **pouring in lots of brand-new bugs** while old Criticals sit unfixed.

## 38. Severity, Exposure, and Due Dates

Never set one uniform SLA based solely on raw `High/Medium/Low` across different scanners. Normalize risk using:

- Vulnerability class, exploitability, and business impact.
- API exposure (public/private), authentication/authorization boundaries.
- Data sensitivity / tenant isolation.
- Evidence confidence and verified impact.
- Compensating controls (WAF/egress policies) and residual risk.
- Asset criticality and deployment reachability.
- Severity source/tool version and reviewer overrides.
- Risk acceptance/exceptions, due dates, and approvals.

### 38.1. Illustrative SLA, Not a Universal Standard

```yaml
# Hypothetical internal policy; NOT a CVSS/OWASP rule.
risk_sla:
  critical_exposed:
    due_days: 7
  high_exposed:
    due_days: 14
  medium:
    due_days: 45
  low:
    due_days: 90
  pause_on:
    - "none_by_default"
  exception_requires:
    - "owner"
    - "approver"
    - "scope"
    - "expiry"
```

Even when `pause_on: none` is set by policy, define how to handle scanner outages or undeployed apps. **SLA clocks must never pause automatically just because a scanner stopped running.**

## 39. High “Fix Rates” Can Hide an Aging Backlog

A team fixes 50 Low issues in a week while leaving 5 Criticals from last quarter untouched. Reporting only **50 fixes/week** looks great. A better approach segments metrics:

| Metric | Misconception Prevented |
|---|---|
| Verified fixes by severity/exposure | Prevents using Low fixes to mask Critical backlogs. |
| Age/P90 by severity | Tracks high-risk debt tail. |
| New introduced on PR | Measures prevention. |
| Reappearance rate by cohort | Measures regressions and fix quality. |
| False-positive/reopen rate | Measures triage quality. |
| Time since last valid scan | Measures freshness/trust of observations. |
| Coverage of critical modules/roles | Ensures “fewer findings” is not from skipped scans. |
| Accepted-risk overdue | Monitors unresolved exceptions. |

## 40. Cohort Analysis: Never Compare Mismatched Denominators

A cohort is a set of findings sharing a start milestone, e.g.:

- Cohort `first_seen_week`: all findings first observed in week 45.
- Cohort `fixed_verified_week`: all findings verified fixed in week 45.
- Cohort `new_code_PR`: findings triaged within PRs.
- Cohort `DAST_endpoint_group`: findings on routes with equivalent coverage.

Example tracking a **fixed cohort**:

```text
Cohort A: 20 issues verified fixed in Oct
Follow-up: all 20 had healthy scans for >=30d
Reappeared within 30d: 3
30-day recurrence: 15%

Cohort B: 20 issues fixed last week
Follow-up: only 8 have complete 30d observation
Do NOT report 0/20 as 0% recurrence at 30d.
```

You may report a **provisional rate 0/8** explicitly labeled **sufficient observation time and censoring**, without comparing it directly to Cohort A when follow-up windows differ.

## 41. Right Censoring: Unfixed and Recently Fixed Bugs Must Be Handled Properly

In time-to-event analysis:

- **Unresolved findings** lack a completed remediation duration → **right-censored** at snapshot; never assign duration = 0.
- A finding fixed near period end lacks 30 days to reappear → recurrence follow-up is **insufficient**; never label “never recurred”.
- Missing scans or shrunk scope → full observability lost; consider **censoring** when coverage drops.
- Risk-accepted issues carry a special status, not equivalent to fixed.

Methods like survival analysis / Kaplan–Meier handle censoring when data is sufficient and assumptions hold; you do not need advanced formulas to start, yet you must **report the count of censored observations**.

### 41.1. A Very Common Bad Metric

```text
Bad:
  MTTR = average closure time of everything closed last month

Better:
  Verified fix time for completed episodes, median/P90
  PLUS current unresolved age and count of censored observations
  PLUS fixed cohort recurrence under equal follow-up windows
```

## 42. Handling Scan Coverage Changes When Comparing Trends

A trend shift is trustworthy only if scan configurations remain comparable:

| Change | Metric Risk |
|---|---|
| Enabling a new Semgrep ruleset | New observations rise due to larger detection surface. |
| CodeQL adding Kotlin manual build-mode | Legacy Kotlin findings appear for the first time. |
| ZAP adding authenticated roles | BOLA alerts rise thanks to better coverage. |
| Shrinking scan scope in CI | Findings drop falsely; false “fixed” signals. |
| Changing SARIF fingerprint/version | “New + fixed” churn unrelated to code changes. |
| Moving `main` scan from daily to nightly | First-seen timestamps and trends lag. |
| Dashboard changing UTC/local window | Events shift across day boundaries. |
| Tool changing severity mapping | Critical counts shift due to taxonomy. |
| Hiding accepted risks from backlog | Backlog “shrinks” while exposure stays flat. |

### 42.1. Before–After Comparisons Need Matching Denominators

Before concluding “new bugs fell 30%”:

1. Same repositories and branches?
2. Same scanner/ruleset or normalized changes?
3. Same coverage of critical modules?
4. Same 30-day window or time-normalized?
5. Did CI actually complete enough scans?
6. Did triage/FP/accepted policies change?
7. Did code style/size/risk exposure shift?
8. Were cohorts/censoring applied for recurrence?

Without these checks, causal claims are weak.

## 43. SAST and DAST Differ When Determining “New”

| Characteristic | SAST Semgrep/CodeQL | DAST ZAP |
|---|---|---|
| Identity | Rule/fingerprint/dataflow/file/component. | Rule, endpoint, role, parameter, behavior/fixture. |
| Timing | Scans commit/branch/code. | Scans deployed build/environment. |
| New introduction | Git diff and analysis lineage, needing verification. | Deployment change, differing config/state/traffic. |
| Fixed proof | Full scan on patched commit plus relevant regression tests. | Authenticated runtime retest on deployed build with controls. |
| Reappeared | Code change makes finding return after verified fix. | Runtime behavior violates policy again in tested scope. |
| Missing detection | Build/extractor/ruleset/skip/branch gaps. | Auth session, discovery, active/passive scope, WAF, fixtures. |
| “Same issue” | Canonical source/sink root cause. | Canonical security property and affected assets/roles. |

Never merge incompatible timestamps: CodeQL can catch a bug on an undeployed commit, whereas ZAP sees it only after staging deploys.

## 44. CI/CD Policy: Metrics for Observing, Gates for Acting

Separate long-term dashboards from **PR/release blocking**:

```mermaid
flowchart TD
    A["CI run exact commit/build"] --> B["Semgrep/CodeQL/ZAP health and coverage"]
    B --> C{"All required signals valid?"}
    C -- "No" --> D["NOT_EVALUATED/PARTIAL -> BLOCK_OR_REVIEW"]
    C -- "Yes" --> E["Normalize and correlate findings"]
    E --> F["Compute new/reappeared/outstanding metrics"]
    F --> G{"Blocking verified findings under policy?"}
    G -- "Yes" --> H["BLOCK + owner/exception workflow"]
    G -- "No" --> I["PASS_WITHIN_VERIFIED_SCOPE"]
    F --> J["Append events and rebuild dashboards"]
```

**Never build a gate saying “fail every PR if backlog increases”** when enabling a new scanner can trigger that; instead block on **verified new critical issues**, **regressions on critical paths**, or policy-defined coverage/health gaps. Time metrics expose risk debt and priorities rather than replacing triage.

## 45. Example Read-Only Policy Over Metrics

```yaml
# Illustrative internal policy, not official syntax of any tool.
release_decision:
  commit: "<full-sha>"
  required_scan_health:
    semgrep: PASS
    codeql: PASS
    zap_staging: PASS_OR_EXPLICITLY_NOT_REQUIRED
  required_coverage:
    source_critical: PASS
    api_authz_cases: PASS_OR_APPROVED_SCOPE_LIMIT
  finding_controls:
    block_new_verified_critical: true
    block_verified_critical_reappearance: true
    approved_timebound_exceptions: "allowed_with_audit"
  on_unknown_or_report_missing: "BLOCK_OR_MANUAL_SECURITY_REVIEW"
  metrics_export:
    include_new_observed_vs_new_introduced: true
    include_reappearance_events: true
    include_unresolved_aging: true
```

Never let contributors write `new_critical=0` in `metrics.yaml` and have a trusted gate obey it. Collectors and policy evaluators must pull data from verified sources with least privilege.

## 46. How Should an Operational Dashboard Present Data?

A good dashboard shows more than totals:

```text
Period: 2026-11 UTC | Scope: orders-main
Scan health: 100% of required runs valid; no critical coverage gaps
Newly observed canonical findings: 7
  Verified introduced on new code: not classified in this fixture
Reappearance events: 2 (distinct findings: 2)
Manual reopen: 1
Verified fix events: 3 (distinct fixed findings: 2)
Outstanding risk backlog at 01-Dec: 8
  Accepted but unresolved: 1
Median first-seen age: 26d
Median current-episode age: 16d
Older than 30d: 3/8 = 37.5%
P90 first-seen age (nearest-rank): 61d
```

**Important:** This example derives from the Section 29 table, not real data. Never present “newly introduced” when `introduced_at`/commit is unknown.

### 46.1. Dashboard Drill-Down Dimensions

- Filter by team/service/repo/branch/environment.
- Filter by severity, exposure, CWE, confirmed/unknown.
- Filter by scan health/coverage, tool/engine/version.
- Open oldest overdue items with owners/due dates.
- Inspect fix→reappearance timelines and linked PRs/deploys.
- Separate fixed, FP, accepted, and out-of-scope.
- Drill down to raw observation links for a canonical finding.
- Display data freshness and ETL timestamp.

## 47. Preventing KPI Gaming and Perverse Incentives

Actions that “polish” metrics while degrading quality:

1. Disabling scanner rules so new finding counts drop.
2. Narrowing source/API scope so backlog disappears.
3. Bulk-marking FP/Accepted to cut Open counts.
4. Closing tickets at code merge prior to deploy/retest.
5. Shifting IDs/fingerprints to turn old bugs into new + fixed.
6. Counting raw alerts and claiming “100 bugs fixed” after dedup.
7. Computing mean TTR only on easy closures.
8. Resetting `first_seen` when reassigning owners.
9. Skipping full scans after PR releases to avoid “finding more bugs”.
10. Comparing teams with unequal tool maturity/coverage without normalization.

**Countermeasures:** display coverage, scan freshness, quality profile changes, accepted-risk inventory, lifecycle audits, cohorts, and sampled triage QA alongside metrics. Attach incentives only to **data-verified** metrics.

## 48. Case Study A — Enabling Full CodeQL Causes “New Bugs” to Spike

A team used Java `build-mode: none`, leaving the Kotlin worker unextracted. After switching to manual build, CodeQL surfaces 40 alerts in Kotlin code that existed for 8 months.

### Correct Classification

- SAST capability/coverage **improved**.
- The 40 alerts are **new observations** at the new scan timestamp.
- You cannot say “40 bugs introduced this week.”
- Triage, deduplicate, and inspect commit history.
- For verified vulnerabilities, add them to backlog under **first observed** and note **legacy exposure suspected**.
- Never penalize the team that just repaired the scanner for the alert jump.
- Annotate `coverage_change` to explain the trend shift.

## 49. Case Study B — An Old SSRF Reappears in ZAP

A preview endpoint was patched with a host allowlist and passed regression tests. Two weeks later the worker deploys a new version; staging ZAP with a valid test account sends a URL to an **approved test callback** and sees the worker connect against policy.

### Analysis

1. Same canonical security property/endpoint previously `FIXED_VERIFIED`?
2. New build/role/tenant verified?
3. Did the callback come from the worker or the scanner/proxy itself?
4. Did the test use synthetic data and an authorized receiver?
5. Did positive/negative controls and auth/coverage pass?
6. Did a code/config change drop the allowlist?
7. If a real violation occurred, emit `REAPPEARED_AFTER_VERIFIED_FIX`.
8. Separate severity/risk impact, owner, and regression tests.
9. If only DNS lookup occurred inside a URL validator while HTTP stayed blocked properly, do not yet conclude SSRF returned.

**A callback is not a regression if the prior alert was a false positive or never had a verified fix.**

## 50. Case Study C — Dashboard Closes 70 Bugs Due to Broken Scanners

One night, Semgrep fails to load its rule pack; CodeQL builds a Java database lacking Kotlin; ZAP loses authentication. The pipeline generates empty finding reports and the sync platform marks 70 alerts as fixed.

This is a **severe measurement incident**:

- Scans failed completeness and provide no proof of fix.
- Revert states to **last verified** or mark `NOT_EVALUATED` per event-sourcing policy.
- Log a **`DATA_QUALITY_INCIDENT`** rather than deleting event logs to hide the error.
- Recompute snapshots after repairing the data.
- Ensure exporters never turn missing reports into valid empty `results: []`.
- Add a regression test: “scanner unavailable → never auto-close”.
- If alerts were closed on an external platform, restore them via authorized APIs/processes while preserving an audit trail.

## 51. Practice A — Counting New and Reappeared Findings

Using the Section 29 table, window `[Nov 01, Dec 01)`, and scope `orders-main`.

**Questions:**

1. Which IDs were first observed in the period?
2. How many newly observed canonical findings?
3. Can all 7 be called newly introduced? Why or why not?
4. Number of reappearance events and IDs?
5. Number of manual reopen events and IDs?
6. How many times is F counted in newly observed, reappearance, and fix events?
7. How many distinct findings were fixed in the period?
8. Why is G excluded from `main`?
9. Why does I stay in the unresolved risk inventory?
10. Compute `B_end` from the backlog balance equation.

### 51.1. Guided Solution

```text
First observed: B, C, F, H, I, K, L -> 7
Reappeared: D, F -> 2 events, 2 distinct findings
Manual reopened: E -> 1
F: 1 first observed, 1 reappearance, 2 verified fix events
Distinct fixed in window: C, F -> 2
PR-only G: excluded from orders-main scope
Accepted I: unresolved risk, not FIXED_VERIFIED
Opening backlog: 1
Ending backlog: 1 + 7 + 2 + 1 - 3 = 8
```

## 52. Practice B — Computing Ages and Percentiles

Using the backlog of 8 findings A, B, D, E, H, I, K, L as of Dec 01.

**Tasks:**

1. Compute age since first seen for each ID.
2. Sort ages ascending.
3. Compute the median.
4. Compute the percentage older than 30 days.
5. Compute nearest-rank P90.
6. Compute the median of **current open episode**.
7. Explain why D and E have different first-seen vs current-episode ages.
8. Why is H's age since introduction unknown?
9. Can mean age evaluate Criticals alone?
10. With a 14-day risk SLA, is 3/8 over 30 days the same as overdue count?

### 52.1. Answers

```text
First-seen ages: A61 B28 D47 E42 H13 I12 K24 L2
Sorted: 2, 12, 13, 24, 28, 42, 47, 61
Median = (24+28)/2 = 26 days
>30d = 3/8 = 37.5%
P90 nearest rank: rank 8 => 61 days
Current-episode sorted: 2,11,12,13,19,24,28,61
Median current episode = (13+19)/2 = 16 days
```

SLA is calculated from due dates, severity, and policy; never infer overdue rates from a 30-day age threshold.

## 53. Practice C — Spotting Data Design Flaws

A team runs the following pipeline:

```text
raw scanner alert -> current_status
  if not present in latest report: status = FIXED
  if present but new path/line: create new issue ID
  if dismissed: remove from all charts
  if reopened: count as code regression
  if scanner job fails: treat result as empty list
```

**Identify at least six flaws and fixes.**

Hints:

- Latest reports require run health, coverage, commit, and scan category.
- Absence of an alert can result from the scanner failing to run or lacking coverage.
- Use canonical fingerprints/lineage, not solely path/line.
- Dismissals require reason/evidence and audit retention.
- Accepted risk is not automatically a code fix.
- Manual reopens are not reappearances by default.
- Never delete event history.
- Distinguish tool observations from verified findings.
- Use as-of snapshots in a consistent timezone.
- Halt/flag reporting when outputs fail rather than fabricating empty reports.

## 54. Practice D — Designing a DevSecOps Effectiveness Dashboard

A team has three sources:

```text
Semgrep PR:
  20 raw findings; 5 skipped critical files

CodeQL main:
  9 raw alerts; Java coverage OK; Kotlin extraction missing

ZAP staging:
  7 raw alerts; 70% authenticated operation-role cases verified

Issue tracker:
  4 confirmed critical outstanding
  3 accepted high risks; exception expiry next week
```

**Tasks:**

1. Can you sum `20+9+7=36` into “36 vulnerabilities”?
2. Can you conclude Kotlin findings equal 0?
3. Can you use ZAP's silence on the 30% untested cases to mark them fixed?
4. What data is required to compute newly observed and reappeared counts?
5. How is the risk-inventory backlog counted with 3 accepted highs?
6. Design 2 dashboards: scanner health/coverage and risk aging.
7. Pick 3 priority operational alerts.
8. Document policies for accepted-risk expiry and owners.
9. How would you set CI gates for critical regressions?
10. When full-coverage scanning turns on tomorrow, how should you explain new alerts?

**Guided solution:** You cannot produce a trustworthy “number of vulnerabilities” from 36 raw results; you need canonicalization, scan coverage, and triage. Kotlin is **`NOT_COVERED`**, ZAP needs full authenticated coverage; 4 criticals + 3 accepted highs must appear by status/risk alongside sources rather than blindly summing or hiding accepted items.

## 55. Acceptance Checklist for a Metric Set Before Reporting

| Category | Verification Question |
|---|---|
| **Scope** | Are repository/service/branch/environment and measurement window locked? |
| **Unit** | Raw alert vs canonical finding / root cause? |
| **Baseline** | Is first observed separated from newly introduced? |
| **Time** | UTC timestamps and half-open `[t0,t1)` windows? |
| **Identity** | Do fingerprints, file renames, and rule ID churn have mappings? |
| **Cross-tool** | Are Semgrep/CodeQL/ZAP duplicates linked without over-merging? |
| **Scan health** | Are incomplete/failed scans prevented from auto-closing? |
| **Coverage** | Do critical source and DAST role/case coverage pass? |
| **Branches** | Are PR-only findings kept out of `main` backlog? |
| **States** | Are fixed, accepted, FP, reopened, and reappeared distinct? |
| **Fix proof** | Backed by build/commit and verified remediation? |
| **Reappearance** | Was there a prior `FIXED_VERIFIED` on the same issue identity? |
| **Reopen** | Are reviewer reopens measured separately? |
| **Age** | Are first-seen age and current-episode age defined? |
| **SLA** | Are due-date/severity/exposure/exception policies explicit? |
| **Censoring** | Are unfixed issues and short-follow-up cohorts marked? |
| **Snapshots** | Are as-of timestamps and late-event restatements supported? |
| **Event log** | Are events immutable, idempotent, and evidence-linked? |
| **Backlog equation** | Does opening + inflows − outflows = closing? |
| **Denominators** | Do recurrence rates use fixed cohorts with full follow-up? |
| **Audit** | Are identity merges/splits, FPs, exceptions, and policy edits logged? |
| **Data quality** | Are missing/stale reports and unknown introduction dates surfaced? |
| **Visualization** | Are counts, median/P90, oldest/overdue, and confidence shown? |
| **Security** | Do artifact/source/HTTP evidences have ACLs, retention, and redaction? |
| **Ownership** | Does every critical backlog item have owner, next action, due date? |
| **Regression** | Are metrics re-tested after scanner upgrades/ruleset changes? |

## 56. Official Sources and Measurement Limits

Reference documentation to verify platform-specific behavior per deployment:

| Source | Role |
|---|---|
| [GitHub Code Scanning Alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) | Default-branch status, impact of multiple configurations and PRs. |
| [GitHub Resolving Alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) | Fixed vs dismissed, reopening, and stale configurations. |
| [GitHub SARIF Support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) | `partialFingerprints`, rule IDs, file paths, dedup, and uploads. |
| [GitHub Enterprise Audit Events](https://docs.github.com/en/enterprise-cloud@latest/admin/monitoring-activity-in-your-enterprise/reviewing-audit-logs-for-your-enterprise/audit-log-events-for-your-enterprise) | Event names `alert_reappeared`, `alert_reopened_by_user`. |
| [GitHub SARIF Upload](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/upload-sarif-file) | Report categories and fingerprint requirements. |
| [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) | `scan`, `ci`, JSON/SARIF formats, targeting, and runtime. |
| [Semgrep Docs](https://semgrep.dev/docs/) | Version-dependent findings/ruleset/triage workflows. |
| [CodeQL CLI Database Analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Query results, format/category, and completeness. |
| [ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) | Alert identity, risk, confidence, and evidence. |
| [ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | DAST session/case coverage, preventing false fixed states. |
| [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Scan jobs/health/report status and verifiability. |
| [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) | Finding governance, prioritization, and remediation lifecycle. |

**Note:** This lesson **does not force a single taxonomy onto every vendor's official API**; normalized event types and SQL schemas are internal proposals. Every calculation must be verified against export/scan metadata/versions, especially when teams change rulesets, environments, source scope, or severity scoring.

## 57. Summary

**Measuring SAST/DAST effectiveness requires distinguishing new detections, reappeared bugs, and backlog age under one auditable lifecycle model.** A newly appearing alert is not necessarily newly introduced buggy code; a disappearing alert is not necessarily fixed; a user reopening a dismissed alert is not necessarily a code regression; and a risk-accepted vulnerability may still live in the product.

Three core operational principles:

1. **Identity + events:** maintain canonical finding IDs, fingerprint lineage, and an event log `first seen → triage → fix verified → reappeared/reopened`; never double-count across two tools or lose history across refactors.
2. **Time + denominators:** define UTC windows `[t0,t1)`, newly observed vs introduced, reappearance events vs distinct findings, first-seen vs current-episode ages, P50/P90, fixed cohorts with sufficient follow-up, and backlog reconciliation.
3. **Scan health + decisions:** mark fixed only when scan and coverage are valid; put scanner failures, missing artifacts, untested roles, accepted risks, and data freshness onto dashboards/gates rather than turning them into “0 vulnerabilities”.

In **DEVSECOPS_SAST_DAST**, **Semgrep and CodeQL** supply source-level signals while **ZAP** supplies runtime behavior. Combining them with triage, evidence, CI/CD, and risk governance lets dashboards answer three practical questions: **what new problems are we creating, what just regressed, and how long have critical risks stayed unresolved**.

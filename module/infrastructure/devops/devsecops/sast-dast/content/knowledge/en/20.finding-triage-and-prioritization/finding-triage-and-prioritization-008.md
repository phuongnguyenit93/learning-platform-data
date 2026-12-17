# Managing New, Backlog, and Reintroduced Findings

## Learning Objectives

After completing this lesson, you will be able to:

- Distinguish **new findings**, **backlog/existing findings**, **reintroduced/reopened findings**, and **newly re-observed alerts** in a DevSecOps workflow.
- Explain the role of **baselines, fingerprints, scan scope, revisions, environments, rulesets, and runtime evidence** in determining a finding's lifecycle.
- Design a state model that separates **scanner alerts**, **confirmed vulnerabilities**, **deployed fixes**, and **regression test results**.
- Correlate **Semgrep/CodeQL (SAST)** and **OWASP ZAP (DAST)** outputs without double-counting, falsely closing false positives, or mistaking unobserved findings for fixed findings.
- Organize backlogs by **impact, reachability, assets, owner, SLA, backlog age, and time-bounded exceptions**, avoiding prioritization based solely on tool severity labels.
- Design release gates, backlog reports, remediation velocity metrics, recurrence rates, and regression test cases in **CI/CD**.
- Analyze examples, complete classification exercises, and propose solutions for multi-branch setups, rule changes, or incomplete scan coverage.

## 1. Context: One Finding Appearing Multiple Times Is Not Multiple Vulnerabilities

In the **DEVSECOPS_SAST_DAST** module, **SAST** uses tools like Semgrep and CodeQL to locate risky code positions/data flows, while **DAST** uses tools like OWASP ZAP to observe security behavior of running applications. Once results arrive, teams must decide **which issues are newly introduced, which remain unfixed, and which have genuinely returned**.

Example in a document management service:

~~~text
Day 01: CodeQL detects user input -> SQL sink path.
Day 02: Semgrep flags the same query construction site.
Day 03: Fix is merged into main branch.
Day 04: CodeQL on main no longer reports the finding.
Day 05: ZAP on staging sees responses showing similar error signs.
Day 06: An older release branch still contains the unpatched code.
Day 07: A new PR reintroduces the dangerous code pattern into main.
~~~

Do not jump to simplistic conclusions:

- "Two tools fired means two vulnerabilities" — this may be **two pieces of evidence for one issue**, or two separate root causes.
- "Day 04 saw zero findings means fixed" — the scanner might have failed, changed queries, scanned the wrong scope, or the fix remains unverified.
- "Day 05 alerted again means code was reintroduced" — DAST might be testing an **older build**, a different environment, caching, or gateway behavior.
- "Day 06 is a new bug" — if the issue was already known on the release branch, it may be **branch backlog**, not a brand-new product issue.
- "Day 07 is just old backlog" — if an issue was verified fixed on `main` and then reintroduced by a change, that is a **regression/reintroduced finding** warranting strong alerts.

**Core takeaway:** Whether an issue is new, backlog, or reintroduced must always be answered **relative to a defined baseline**, within a **defined technical scope**, with **stable finding identity** and **sufficiently reliable evidence quality**.

### 1.1. Distinguishing Alert, Finding, Issue, and Observation

| Concept | Operational definition | Example |
|---|---|---|
| Source alert | Single output emitted by a scanner | Semgrep rule A at `Service.java:42` |
| Observation | Alert appearance in a specific run | Alert A on commit `c1`, scan config `s1` |
| Finding candidate | Security hypothesis needing verification | Suspected SQL query using untrusted input |
| Confirmed issue | Problem backed by policy-aligned evidence | Test user can alter query unintentionally |
| Correlation group | Alerts/evidence treated as related | Semgrep + CodeQL on same sink, ZAP on same endpoint |
| Remediation task | Work to fix and verify on one or more versions | Replace concatenation with parameter binding |
| Baseline | Reference results/scope for comparison | Scan `main` at commit `c1` with rule pack `r3` |
| Backlog item | Issue not yet resolved to a policy-accepted state | CONFIRMED awaiting fix, with owner and SLA |

An **alert** does not automatically equal a **vulnerability**. One issue can appear across multiple scans, branches, or environments. Good dashboards keep **source alert counts** and **linked issue counts** separate rather than summing them arbitrarily.

### 1.2. Separating Different Meanings of "New"

A result can be:

1. **New-to-tool:** first time this tool flagged it, though another tool already knew.
2. **New-to-branch:** first time seen on this branch, yet present on another branch.
3. **New-to-project:** never recorded before in the current tracking system.
4. **New-to-rule-version:** new because rule packs updated or scanner models changed.
5. **New-to-coverage:** an area previously unscanned was newly added.
6. **Newly introduced:** evidence shows recent code/config changes created the flaw.
7. **Reintroduced:** a flaw previously fixed/verified on a development line was brought back into that scope.

Do not lump all seven into a single dashboard `NEW` label without explanation. When proof that a change just created the flaw is lacking, use **FIRST_OBSERVED** instead of **NEWLY_INTRODUCED**.

## 2. Defining the Three Primary Groups

### 2.1. New Findings

A finding is **new relative to a baseline** when observed in the current scan with **no reliable matching record** in a compatible baseline for the selected scope.

This **does not prove** the bug was created by the just-merged change. It may result from:

- New code lines containing a dangerous pattern.
- A new rule or analysis model catching a pre-existing bug.
- Scan scope expanding to previously ignored directories/languages.
- SAST discovering a data path missed by an older version.
- DAST finally holding the right role/tenant/session to call an endpoint.
- A gateway newly exposing a pre-existing route.

Therefore, reports should capture at least **firstSeenAt, firstSeenRevision, baselineReference, detectionCause**, and root-cause verification status where possible.

### 2.2. Backlog Findings

A finding belongs to the **backlog** when it remains an open item requiring tracking/handling from earlier triage and has not satisfied policy closure criteria. Backlogs do not hold only "old unfixed" bugs; they can contain:

- **CONFIRMED_OPEN:** verified bug awaiting remediation.
- **IN_PROGRESS:** has owner/fix PR, not yet verified.
- **PENDING_DEPENDENCY:** waiting on vendor, infrastructure, or another system.
- **BLOCKED_VALIDATION:** regression testing blocked by environment/scope.
- **ACCEPTED_RISK:** time-bounded risk acceptance requiring timely review, not vanished.
- **REOPENED:** previously closed issue requiring reopening, back in the active queue.

One issue reappearing across 12 scans **is not 12 backlog issues**. It can be one issue with 12 observations, unless evidence shows independent bugs.

### 2.3. Reintroduced Findings

**Reintroduced/regressed** describes an issue previously **confirmed fixed or verified unaffected within the target scope**, where later evidence shows an equivalent flaw returning via code edits, rollbacks, configuration changes, or a new deployment path.

Prerequisites before asserting "reintroduced":

1. Substantiated match on **issue identity** or shared root cause.
2. Recorded **FIXED_VERIFIED** milestone or equivalent closure proof, with commit/deployment and scope.
3. Valid **new observation** within an appropriate comparison scope.
4. Ruled out incomplete initial scans, rule updates, wrong branches, or deployments running old builds.
5. Evidence the **actual problem returned**, not merely a message sharing keywords.

A finding marked `FALSE_POSITIVE` that shows up on the next scan **is not automatically reintroduced**; the suppression might not be applied or the false-positive assumption may need re-evaluation. An issue closed as `NOT_OBSERVED` (absent due to narrow scan scope) also provides no solid basis for `REINTRODUCED`.

### 2.4. Quick Distinction Table

| Situation | Recommended observation label | Issue label to inspect |
|---|---|---|
| Finding appears first time in compatible scan | `FIRST_OBSERVED` | `NEW_CANDIDATE` |
| Existing finding reappears in next scan, unfixed | `OBSERVED_AGAIN` | `BACKLOG_OPEN` |
| Finding disappears due to rule change/excluded path | `OUT_OF_COVERAGE` | Not yet closed |
| Finding vanishes after fix commit, untested | `NOT_OBSERVED` | `FIX_PENDING_VERIFICATION` |
| Finding fixed and regression tests pass | `ABSENT_WITH_EVIDENCE` | `FIXED_VERIFIED` |
| Previously `FIXED_VERIFIED` finding reappears after rollback | `REINTRODUCED_CANDIDATE` | `REOPEN_PENDING_REVIEW` |
| Confirmed rollback reintroduced exact flaw | `REINTRODUCED_CONFIRMED` | `REOPENED` |
| New scan catches old bug due to rule update | `FIRST_SEEN_BY_RULE` | `EXISTING_DEBT_OR_NEW_CANDIDATE` |
| Same CWE bug on different object/endpoint | `DISTINCT_CANDIDATE` | Needs separate issue or correlation |

These are **suggested governance labels**, not mandatory SARIF, Semgrep, CodeQL, or ZAP enums. Exact labels vary by tool; preserve exact semantics and document mappings.

## 3. Two Status Axes: Issue Lifecycle and Single-Scan Health

### 3.1. Do Not Overload One Status Field for Everything

At minimum, separate:

**Issue lifecycle**

~~~text
NEW_CANDIDATE -> NEEDS_REVIEW -> CONFIRMED_OPEN
                                |-> FALSE_POSITIVE (with evidence)
                                |-> ACCEPTED_RISK (time-bounded approval)
CONFIRMED_OPEN -> IN_PROGRESS -> FIX_PENDING_VERIFICATION
FIX_PENDING_VERIFICATION -> FIXED_VERIFIED
FIXED_VERIFIED -> REOPEN_PENDING_REVIEW -> REOPENED (if confirmed)
~~~

**Scan/observation health**

~~~text
RUN_COMPLETED / RUN_PARTIAL / RUN_FAILED
IN_SCOPE / OUT_OF_SCOPE
OBSERVED / NOT_OBSERVED / UNDETERMINED
IDENTITY_MATCH_CONFIDENT / MATCH_AMBIGUOUS
~~~

An issue can remain **CONFIRMED_OPEN** while today's scan is **RUN_FAILED** and yields no new observation. If a dashboard uses a single "not found = fixed" rule, the backlog shrinks artificially.

### 3.2. Lifecycle Diagram with Reintroduction Branch

~~~mermaid
flowchart TD
    A[Source alert in a scan] --> B{Reliable matching issue?}
    B -->|No| C[NEW_CANDIDATE / FIRST_OBSERVED]
    B -->|Yes| D{Previous issue status?}
    D -->|OPEN / IN_PROGRESS| E[OBSERVED_AGAIN / BACKLOG]
    D -->|FIXED_VERIFIED| F[REOPEN_PENDING_REVIEW]
    D -->|FALSE_POSITIVE| G[REVIEW_PRIOR_DECISION]
    D -->|ACCEPTED_RISK| H[RECHECK_SCOPE_AND_EXPIRY]
    C --> I[Triage by policy and impact]
    F --> J{Regression verified?}
    J -->|Yes| K[REOPENED / REINTRODUCED]
    J -->|No| L[INCONCLUSIVE, keep evidence]
    I --> M[Fix / exception / track]
    E --> M
    K --> M
~~~

There is no "close" button triggered merely because a single scan's SARIF/JSON file is empty. Closing an issue requires **a fix and appropriate verification checks**, or another policy-grounded decision (such as proving the rule hypothesis is a false positive).

### 3.3. Timestamps to Track

| Timestamp | Meaning | Must not be confused with |
|---|---|---|
| `firstObservedAt` | First time an alert entered the result store | Date the flaw was actually written |
| `lastObservedAt` | Most recent time scanner saw the alert | Most recent time flaw was exploited |
| `confirmedAt` | Date reviewer confirmed issue per policy | First date scanner alerted |
| `dueAt` | Policy-based deadline | Guarantee flaw will be fixed |
| `fixMergedAt` | Date fix merged into a branch | Date production ran the fix |
| `fixDeployedAt` | Date build with fix was deployed | Date regression tests passed |
| `fixedVerifiedAt` | Date verification evidence satisfied scope | Not automatic safety for all environments |
| `reopenedAt` | Date issue reopened on new evidence | Not automatically commit date of regression |
| `riskAcceptedUntil` | Expiration of exception | Time to auto-delete issue |

Values can be null if unknown. **Never guess bug introduction dates** from `firstSeenAt`; a new rule may surface code written years earlier.

## 4. A Proper Baseline Is Required to Say "New"

### 4.1. A Baseline Must Be Describable

~~~yaml
# Illustrative baseline manifest, not Semgrep/CodeQL/ZAP schema.
baseline_id: "BASE-main-c100"
repository: "example/reports-api"
branch: "main"
commit: "c100-example"
analysis:
  tool: "CodeQL"
  cli_version: "<PINNED_VERSION>"
  query_pack: "security-queries-r4"
  language: "java"
  included_paths: ["src/main/java"]
  excluded_paths: ["generated"]
  status: "COMPLETED"
  database_build: "COMPLETE"
observed_at: "2026-11-10T08:00:00Z"
results_reference: "restricted-artifact://baseline-codeql-c100"
~~~

This is illustrative mock data. Valid baseline comparisons rely on more than filenames: track **commit, branch, rule pack, scope, models, tool type, and scan status**.

### 4.2. Homogeneous Comparison

~~~text
BASELINE:  main c100, CodeQL Java, query pack r4,
           scans src/main/java, full build

CURRENT:   main c105, CodeQL Java, query pack r4,
           scans src/main/java, full build
~~~

If a previous finding disappears with all other factors stable, classify as **NOT_OBSERVED** and check commits `c101–c105` for fix edits. Advancing to `FIXED_VERIFIED` still needs proper tests, checking other call paths, and matching deployments if policy requires.

### 4.3. Non-Homogeneous Comparison

~~~text
BASELINE:  CodeQL Java, query pack r3, src/service only
CURRENT:   CodeQL Java, query pack r5, both src/service and src/controller
~~~

A new alert in `controller` may simply be **newly observed**. Do not label it "PR just created a bug" if that code already existed. Likewise, removing a query in `r5` can make an issue vanish, which is not proof of remediation.

### 4.4. Choosing Baselines by Goal

| Goal | Meaningful baseline | Caveat |
|---|---|---|
| Pull request review | Merge base or target branch with matching scanner/rules | PR may rebase or target may change post-scan |
| Daily `main` tracking | Previous completed scan or canonical release baseline | Separate ruleset/coverage changes |
| Release branch tracking | Release branch's own baseline | Fix on `main` does not ensure backport to release |
| Production DAST tracking | Previous deployment with matching test actor/scope | Staging may differ in routing/config/sessions |
| Security debt reporting | Reviewed backlog snapshot at a fixed point | Never mix candidates with confirmed items |
| Post-fix regression check | Commit/deployment marked `FIXED_VERIFIED` | Must verify matching runtime and environment |

Do not compare production DAST directly against `main` SAST SARIF as if they shared one baseline. They can **link** via commit/build IDs, yet evidence sources and scopes remain distinct.

## 5. Finding Identity: Same Issue or Different Issue?

### 5.1. Identity Keys for SAST

For Semgrep/CodeQL alerts, an identity candidate can combine:

~~~text
repository
+ normalized tool/rule identity
+ stable code location / fingerprint
+ source-to-sink identity if rule uses dataflow
+ relevant program/scope
~~~

**Never** use file + line alone: inserting lines shifts line numbers, and one line can hold two distinct flaws. **Never** use severity or scan timestamp as an issue key: severity can change without changing root cause.

Tool fingerprints (e.g., from SARIF) hold meaning only under the producer's algorithm and conditions. When tool versions, rule IDs, filenames, or refactoring change, matches may need manual review. Never assume matching fingerprints prove identical flow and impact.

### 5.2. Identity Keys for DAST

A DAST candidate needs at least:

~~~text
application/service + environment + deployment revision
+ origin/host and route template
+ HTTP method or protocol action
+ vulnerability class / source alert rule
+ principal role and test scope when affecting decisions
+ object/tenant boundary when testing authorization
~~~

For example, `GET /api/reports/{id}` returning unauthorized data to `MEMBER_B` differs in context from `POST /api/reports/{id}/approve` executed unauthorized by `MEMBER_B`. Sharing a URL or CWE does not prove two actions are one bug.

For a gateway-wide missing header config, multiple URLs can share one root cause; retain individual observations while **correlating** to fix once. Never delete affected URLs before verifying fix coverage.

### 5.3. Separating Deduplication and Correlation

| Activity | Purpose | Example |
|---|---|---|
| Deduplicate observations | Avoid double-counting identical observations from duplicate scans/retries | Same Semgrep rule, commit/config, code identity across 2 jobs |
| Correlate source alerts | Link multiple sources pointing to one root cause or exploit path | CodeQL flow and Semgrep pattern hitting same SQL sink |
| Merge remediation tasks | Combine shared fix work once shared cause is proven | Three HTTP responses missing header due to one ingress config |
| Keep distinct issues | Separate independent bugs despite matching CWE or endpoint | One read BOLA and one delete BFLA |

**One issue can have many source alerts; one root cause can affect many assets.** Dashboards should separate source alerts, confirmed issues, remediation tasks, and affected assets.

### 5.4. Checks Before Merging/Reopening

1. Exact **same repository/app/tenant scope**?
2. Matching **rule semantics**, not merely matching CWE names?
3. For SAST, are source, sink, and sanitizers the same?
4. For DAST, are actor, endpoint, method, object, and policy equivalent?
5. Is there shared-root-cause evidence beyond matching message strings?
6. Was the flaw **fixed and verified** on the target branch/environment prior to reappearing?
7. Did rule packs, configs, or scan coverage change?
8. If merged, are all evidence items and owners preserved and retrievable?

When facts are missing, mark **NEEDS_CORRELATION_REVIEW** or **REOPEN_PENDING_REVIEW** rather than forcing confirmed regression.

## 6. SAST Scenario: New by Code, New by Rule, or Reintroduced?

### 6.1. Java/Spring Example at Risk of SQL Injection

In a reporting app using JDBC:

~~~java
@Repository
class ReportSearchRepository {
    private final JdbcTemplate jdbc;

    List<Report> search(String searchTerm) {
        // INTENTIONALLY UNSAFE to illustrate finding.
        String sql = "SELECT * FROM reports WHERE title LIKE '%"
                   + searchTerm + "%'";
        return jdbc.query(sql, reportMapper);
    }
}
~~~

This is strictly a **code fixture**, not for production apps. If `searchTerm` can arrive from unvalidated requests into SQL, it is an SQL injection candidate. Still, SAST findings require checking **data sources, callers, paths, reachability, sanitizers, and query execution** before confirming.

Illustrative fix:

~~~java
@Repository
class ReportSearchRepository {
    private final JdbcTemplate jdbc;

    List<Report> search(String searchTerm) {
        String sql = "SELECT * FROM reports WHERE title LIKE ?";
        String pattern = "%" + searchTerm + "%";
        return jdbc.query(sql, reportMapper, pattern);
    }
}
~~~

**Limitation:** Parameter binding prevents values from being interpreted as SQL syntax, yet `%` and `_` wildcards in `LIKE` still carry **search semantics**; if literal matching is needed, escape wildcards per dialect. Real systems also require tenant scoping and report authorization checks. Never assume parameterized queries solve every query-security problem.

### 6.2. Sample Timeline

| Hypothetical date/milestone | Source/tool | Observation | Appropriate classification |
|---|---|---|---|
| `c100` | CodeQL `r1` on `main` | Flags SQL concat flow in `ReportSearchRepository` | `FIRST_OBSERVED`; triage |
| `c101` | Semgrep `r1` on `main` | Flags same sink, different rule | Correlate; do not count two confirmed issues |
| `c102` | `main` unpatched | CodeQL flags same flow again | `BACKLOG_OPEN`, `OBSERVED_AGAIN` |
| `c103` | PR switches to parameter binding | CodeQL stops alerting | `FIX_PENDING_VERIFICATION` |
| `c104` | Merged, integration tests and full scan pass | No finding; positive/negative tests pass | `FIXED_VERIFIED` on `main` `c104` |
| `c105` | New PR reintroduces direct SQL concat | Same flawed path evidenced | `REINTRODUCED_CANDIDATE` |
| `c106` | Review confirms code regressed | Reproduced via lab fixture | `REOPENED / REINTRODUCED_CONFIRMED` |

**Timeline condition:** Milestones `c100–c106` hold meaning only when commit order and scan results match branch and ruleset. An unmerged PR fix cannot close a finding on `main`; a merged commit not yet deployed cannot prove production is safe.

### 6.3. A New Rule Pack Reports an Additional Finding

Suppose `c104` parameterized `searchTerm`, yet CodeQL `r2` adds a query catching sensitive data logged elsewhere:

~~~text
Code c104 unchanged.
Query pack r1: no logging finding.
Query pack r2: alerts on sensitive data in logs.
~~~

The logging finding is **FIRST_OBSERVED_BY_RULE**. There is no proof new code introduced the flaw between `r1` and `r2`. It is likely **newly discovered technical debt**. Re-verify against logging policy, code path, and sensitivity.

To find when the flaw entered code, inspect commit/code-review history within authorized scope; never equate detection date with creation date.

### 6.4. Fingerprints Change After Refactoring

~~~text
Before refactor:
  src/main/java/example/ReportSearchRepository.java:31

After refactor:
  src/main/java/example/repository/ReportSearchRepository.java:57
~~~

If fingerprints rely on path+line, the scanner emits a new ID. Before marking NEW, check whether root cause and flow actually changed. If the same dangerous code merely **moved** unfixed, that is **continuing backlog**, not a new bug introduced by refactoring (unless impact scope noticeably widened).

A reliable technique stores identity attributes and **link history** so reviewers can confirm an issue moved. Never assume every file rename leaves an issue unchanged: logic may have shifted too.

### 6.5. Findings Disappearing Due to Incomplete Builds/Scans

For instance, the CodeQL database built, yet the module holding `ReportSearchRepository` was missing from the analyzed build, or Semgrep excluded `src/main/java`. The scan may technically exit 0 with 0 results, yet **coverage is missing**.

In this case:

- Scan health should be `PARTIAL` or `FAILED_COVERAGE` per policy.
- Previously `CONFIRMED_OPEN` issues **must not auto-close**.
- Mark observations **UNDETERMINED/OUT_OF_COVERAGE**.
- Fix the pipeline and rescan with valid scope.
- Never count "remediated" issues from incomplete scan outputs.

### 6.6. Multi-Branch Deployments and Backports

An app maintains `main`, `release/1.x`, and `release/2.x`. The bug is fixed on `main`, while `release/1.x` retains old code:

~~~text
main          : FIXED_VERIFIED at c120
release/1.x   : CONFIRMED_OPEN, not yet backported
release/2.x   : FIX_PENDING_VERIFICATION
production A  : running release/1.x
staging B     : running main c120
~~~

Do not close the issue product-wide simply because `main` is green. Track **affected versions/branches/environments**:

| Scope | Status | Action |
|---|---|---|
| `main` | `FIXED_VERIFIED` | Keep fix evidence |
| `release/1.x` | `OPEN_BACKPORT_REQUIRED` | Backport or compensating control |
| `release/2.x` | `PENDING_VALIDATION` | Retest/rescan exact branch |
| `production A` | `AFFECTED_BY_OLD_BUILD` | Owner sets rollout schedule/deadline |
| `staging B` | `FIXED_VERIFIED_IN_STAGING` | Do not assume production parity |

If a new branch forks from still-buggy `release/1.x`, it inherits **existing backlog**, not a reintroduction on that branch. If clean `main` merges buggy code back from another branch, verification grounds classifying it **reintroduced on main**.

## 7. DAST Scenario: Reintroduced Bug or Un-Updated Application?

### 7.1. BOLA Example in Reports API

In the lab, user `MEMBER_A` in tenant `T1` may read `RPT-A`; user `MEMBER_B` in the same tenant has no sharing permission for `RPT-A`:

~~~http
GET /api/reports/RPT-A HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_B_TEST_TOKEN>
Accept: application/json
~~~

Policy-violating response in fixture:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"RPT-A","owner":"member-a","tenant":"T1","title":"Synthetic report"}
~~~

Open a **lab-confirmed BOLA** issue only when verifying:

- `RPT-A` belongs to `MEMBER_A` and B **holds no sharing grant**.
- `GET /api/me` or a trusted source proves the request principal is B.
- The response is target API data rather than an SPA shell/login HTML.
- Cache/gateway/session mix-ups are sufficiently ruled out per verification goals.
- Host and deployment fall inside authorized testing scope.

Never use real accounts or substitute customer document IDs to prove bugs.

### 7.2. Sample DAST Lifecycle

| Milestone | Event | Right conclusion |
|---|---|---|
| D1 | ZAP sees B read A's fixture in staging build `b10` | `CONFIRMED` in `b10`/staging |
| D2 | Dev fixes owner/tenant query at commit `c20` | `FIX_IN_PROGRESS`; staging not certainly updated |
| D3 | Integration tests on `b11` (from `c20`) pass; staging `b11` no longer reproduces | `FIXED_VERIFIED` for `b11`/staging within scope |
| D4 | Production still runs `b10` | Production remains affected if path applies |
| D5 | Staging rolls back from `b11` to `b10`; finding reappears | Re-observed in old build; rollback exposure |
| D6 | Build `b12` drops owner check; regression test fails | Reintroduced regression on main development line once verified |

**D5 and D6 are not identical.** D5 is **re-exposure via rollback** to a previously buggy build; D6 is **reintroducing the flaw into new code/config**. Both need impact-driven priority, yet root cause, owner, and remediation differ.

### 7.3. Negative DAST Does Not Close Backlog

Suppose ZAP stops reporting BOLA because:

- Scanner used `MEMBER_A`'s token instead of `MEMBER_B`'s.
- `RPT-A` fixture was deleted.
- Tenant/role mappings changed in the test environment.
- API returned 429/503 or WAF blocked all requests.
- Route returned 404 due to wrong host/base path.
- ZAP job lacked object-authorization comparisons and ran only generic spidering/active rules.

Then **NOT_REPRODUCED** is insufficient; log **BLOCKED_AUTH/BLOCKED_ENV/INCONCLUSIVE** and require comparative fixture tests. Never treat a zero-alert automated scan as "object authorization is safe".

### 7.4. Reintroduction in Configuration Instead of Code

A DAST "missing security header" alert was previously fixed at ingress. After a Helm chart update or CDN switch, the header vanishes on a set of routes:

~~~text
Application code unchanged.
Ingress policy at deployment d1: header present.
Ingress policy at deployment d2: header missing.
~~~

If policy mandates that header and checks verified the right response/layer, this may be a **configuration regression**. Do not hunt for a culprit Java commit simply because a code-scanning dashboard showed alerts.

For such bugs, identity should include **service, origin/route class, header policy, and responsible component**, linking multiple observations under the shared gateway rule. Retain affected route lists to verify fix completeness.

## 8. Triage Workflow When a Scanner Reports "New"

### 8.1. Ten Auditable Steps

1. **Check run health:** did the scanner finish, did rule loading or module extraction fail?
2. **Reconcile scope:** repo, branch, commit, paths/rules, host, deployment, test accounts, methods.
3. **Check identity:** fingerprint, rule semantics, code flow/endpoint; duplicates any known issue?
4. **Separate why it's new:** code edit, rule update, expanded scope, identity shift, or unlogged old bug.
5. **Preserve raw evidence:** SARIF/JSON, secret-redacted requests/responses, tool/rule versions.
6. **Read flow and policy:** source–sink for SAST; actor/action/object for DAST; check auth boundaries.
7. **Verify safely:** unit/integration fixtures or DAST in authorized environments/data.
8. **Assess risk:** impact, exposure, reachability, compensating controls, and confidence.
9. **Assign owner and action:** fix, investigate further, approved risk acceptance, or evidenced false positive.
10. **Add regression test and tracking milestones:** commit, deploy, retest, due date, next scan.

### 8.2. Decision Tree for New / Backlog / Reintroduced States

~~~mermaid
flowchart TD
    A[Receive new scanner source alert] --> B{Scan and scope trustworthy?}
    B -->|No| C[BLOCKED / RUN_INVALID, fix observability]
    B -->|Yes| D{Identity matches prior issue?}
    D -->|No| E{Rule/scope/identity changed?}
    E -->|Yes| F[FIRST_OBSERVED, investigate detection cause]
    E -->|No| G[NEW_CANDIDATE, verify origin]
    D -->|Yes| H{Prior issue state?}
    H -->|OPEN / IN_PROGRESS| I[BACKLOG, log new observation]
    H -->|FIXED_VERIFIED| J[REOPEN_PENDING_REVIEW]
    H -->|FALSE_POSITIVE| K[RECHECK_PRIOR_EVIDENCE]
    H -->|ACCEPTED_RISK| L[CHECK_SCOPE_AND_EXPIRY]
    J --> M{Proof flaw returned?}
    M -->|Yes| N[REINTRODUCED_CONFIRMED / REOPENED]
    M -->|Not yet| O[INCONCLUSIVE]
~~~

**Never auto-set `FIXED_VERIFIED` solely because a source alert vanished.** Require evidence of fixed code/config per policy, matching tests, and/or target deployments.

### 8.3. Triage Results That Are NOT PASS

| Result | Meaning | Action |
|---|---|---|
| `NEW_CANDIDATE` | Seen first time in scope | Assign review |
| `NEEDS_REVIEW` | Needs extra context or evidence | Set triage deadline |
| `INCONCLUSIVE` | Checked, yet cannot decide | Save assumptions and blockers |
| `BLOCKED_SCOPE` | Unauthorized to test path/action | Notify scope owner; never self-expand |
| `BLOCKED_AUTH` | Cannot verify test principal/session | Fix test harness |
| `RUN_PARTIAL` | Scanner missed required areas | Fix pipeline; never close issue |
| `ACCEPTED_RISK` | Time-bounded approval granted | Track expiry and compensating controls |
| `FALSE_POSITIVE` | Evidence refutes finding hypothesis | Retain rationale, reviewer, rule version |

A **FALSE_POSITIVE** finding may still need re-review if rules/models change or the code path no longer matches old assumptions. Yet never auto-classify repeating false positives as reintroduced bugs.

## 9. Backlog Prioritization: More Than Severity and Creation Date

### 9.1. Evaluation Dimensions

| Factor | Question | Example |
|---|---|---|
| Impact | If exploited, how are confidentiality/integrity/availability hit? | Tenant data leak or privilege change |
| Exposure | Who can reach the attack path? | Anonymous Internet vs. restricted ops network |
| Exploitability/reachability | Does input truly reach sink/action? | Taint flow, guards, feature flags |
| Asset criticality | How vital is the system/asset? | Payment service vs. demo |
| Data sensitivity | What data types are affected? | PII, tokens, synthetic reports |
| Breadth | One route, multiple tenants, or whole gateway? | Ingress header policy spanning many APIs |
| Confidence | How strong is verification proof? | Confirmed DAST vs. syntax rule |
| Age/SLA | How long open; overdue? | Open past remediation deadline |
| Recurrence | Previously fixed then returned? | Post-refactor regression |
| Compensating controls | Proven effective controls present? | Ingress block or service authz |
| Fix complexity | Fix difficulty and rollout risk? | Query binding vs. architectural rework |

Never equate **scanner severity** with **backlog priority**. A high-severity finding might be unreachable in deployment; a medium-rated auth bypass on a popular API may warrant high priority once verified.

### 9.2. Explainable Prioritization Model

~~~text
Priority = policy(
  validated impact,
  exposure/reachability,
  asset/data criticality,
  confidence,
  age/SLA,
  recurrence,
  verified compensating controls
)
~~~

No single universal scoring formula fits every organization. CVSS, EPSS, threat modeling, business impact, and exploit intelligence can assist when appropriate, provided sources, versions, and limits are understood. For example, a statistical exploit score is not the exact probability a specific snippet will be exploited tomorrow.

### 9.3. Illustrative Priority Matrix

| Issue | Evidence | Scope | Illustrative priority | Explanation |
|---|---|---|---|---|
| AUTHZ-01 | Confirmed BOLA via fixture on Internet API | Multi-tenant | P1 | Unauthorized data leak, clear impact |
| SQLI-02 | SAST flow flags injection, auth-gated and untested | One staging endpoint | `PENDING_TRIAGE` | Reachability/actual impact unknown |
| HDR-03 | Header policy missing on public route | Multi-service ingress | P2/P3 per policy | Broad surface, depends on header and threat model |
| LOG-04 | Tool flagged properly redacted logging | Internal code path | `FALSE_POSITIVE` per source hypothesis | Evidence proves no sensitive data leaked |
| AUTHZ-05 | BOLA regression after production rollback | Private API | P1 | Bug returned to live build; contain promptly |

P1/P2/P3 are **illustrative internal policy labels**; real SLAs belong to the organization. Never mark every reintroduced bug Critical without assessing impact and scope, yet trigger **escalation and root-cause review** for regressions because preventive controls failed.

### 9.4. SLAs and Backlog Age

Define **Age** clearly:

~~~text
Observation age  = current time - firstObservedAt
Confirmed age    = current time - confirmedAt
Overdue duration = max(0, current time - dueAt)
Reopened age     = current time - reopenedAt
~~~

Never treat observation age as proof the flaw existed from that exact day or earlier. If an issue was confirmed months ago and a scanner changes fingerprints, the new observation's **`firstObservedAt` must not reset the issue's age**.

Example internal policy requirements:

- Confirmed P1 issues: early escalation and deadline governed by urgent workflows.
- P2 issues: clear owner and due date; periodic review.
- P3 issues: backlog scheduled by sprint or release.
- Findings in `NEEDS_REVIEW`: **separate triage SLA**, not sharing fix SLAs while evidence is incomplete.
- Accepted risks: approver, compensating controls, and **expiry**; mandatory re-review at expiration.

Never teach an industry-wide mandate like "P1 must be fixed in 24 hours" without organizational policy. Each business aligns SLAs with capacity, systems, regulations, and real risk.

### 9.5. Useful Backlog Buckets

| Bucket | Used for | Action signal |
|---|---|---|
| New and untriaged | First time seen | Needs assignment and verification |
| Confirmed open | Verified, not yet fixed | Needs fix plan/owner |
| Fix in progress | Has PR/owner | Track progress/tests |
| Pending deploy | Fix merged, not yet in affected env | Track release |
| Pending verification | Deployed or alert gone, awaiting full tests | Do not close early |
| Overdue | Past priority/SLA deadline | Escalate |
| Recurring/reopened | Proven recurrence | Root-cause review and regression tests |
| Accepted with expiry | Temporary risk acceptance | Remind review before expiry |
| Blocked | Missing scope/test env/dependency | Clear blocker; keep visible on dashboard |

**A useful backlog is actionable:** every bucket shows who is accountable and what triggers state transition.

## 10. Closing and Reopening Bugs with Evidence

### 10.1. Why "Alert Gone" Is Not Closure Criteria

A missing alert has at least four explanations:

1. **FIX_CANDIDATE:** code/config changed so the scanner stopped firing.
2. **SCAN_COVERAGE_GAP:** module, route, user, or rule was skipped.
3. **IDENTITY_CHANGE:** location/rule/fingerprint shifted while the bug stayed.
4. **ENVIRONMENT_MISMATCH:** scanned branch or deploy lacks the tracked code.

Transition an issue to **FIX_PENDING_VERIFICATION** when the fix is prepared/merged and testing can begin. Advance to **FIXED_VERIFIED** only once policy criteria pass. Explicitly record **verified scope**, e.g., `main` at commit `c104`, staging build `b11`, or production release `r5`.

### 10.2. SAST Closure Criteria

For SQL injection:

- Fix eliminates or properly guards the dangerous data path.
- Reviewer inspects **sink, source, sanitizer, and authorization**.
- Scan runs with full rule/query scope on the fixed commit.
- Unit/integration fixture tests verify safe behavior without breaking features.
- Build/database health and rule coverage confirmed.
- If other release branches are affected, backports track status separately.

**Never run impactful payloads against real databases.** Use integration tests with isolated databases and synthetic data.

### 10.3. DAST Closure Criteria

For BOLA:

- Fixtures include two accounts and clearly owned/tenanted objects.
- Positive case: rightful owner still reads synthetic data.
- Negative case: unauthorized actor cannot read/modify the object.
- Exact session/role, host, HTTP method, deployment build, and cache path verified.
- Actual response body or object state asserted.
- If multiple routes/methods/tenants are affected, approved representative scope tests cover them.
- Regression tests attached to pipeline or release test plans.

A 403 response might stem from CSRF/WAF outside object-authorization logic; verify it reflects **the intended denial cause** when proving a BOLA fix.

### 10.4. Reopening Workflow for Previously Fixed Issues

~~~text
1. New alert matches a FIXED_VERIFIED issue.
2. Log observation, deploy/commit, rule/scope, and trace.
3. Move to REOPEN_PENDING_REVIEW, never auto-CONFIRMED.
4. Compare fix commit against tested branch/deployment.
5. Verify with fixtures or matching code and policy review.
6. If flaw genuinely returned: REOPENED/REINTRODUCED_CONFIRMED.
7. Re-assess impact, owner, SLA, compensating controls, and release gate.
8. Investigate regression root cause; add tests/preventive guards.
~~~

A reopened bug may warrant **a new incident** if actual impact or scope grew, yet should still link its predecessor to keep history. Never delete history or reset timers just to tidy dashboards.

### 10.5. Root Cause Analysis for Regressions

Beyond patching code again, answer:

- How did old code/config return (cherry-pick, rollback, merge conflict, copy-paste)?
- Did a unit/integration regression test exist and run on PRs?
- Was the rule disabled or excluded after the earlier fix?
- Did DAST run with right accounts/roles/fixtures and environment?
- Did the fix cover all supported branches and deployment regions?
- Did gateway, service mesh, or CI changes lack owner/approval controls?
- Were test fixtures deleted so tests stopped verifying permissions?

**Best regression prevention combines a test proven to FAIL when buggy and PASS when fixed**, alongside code/config reviews and release policy. Adding an overly broad noisy SAST rule encourages developers to turn it off; tune rule quality and pair with targeted integration tests.

## 11. Integrating Finding Lifecycle Management into CI/CD

### 11.1. Separating Pipeline Health, Finding Ingestion, and Security Gates

~~~mermaid
flowchart TD
    A[Pull request or release build] --> B[Pin tools/rules + log commit/scope]
    B --> C[Authorized Semgrep/CodeQL and API/DAST tests]
    C --> D{Scan complete and coverage valid?}
    D -->|No| E[FAIL_SCAN / BLOCKED, do not infer safe]
    D -->|Yes| F[Ingest raw + SARIF/native with provenance]
    F --> G[Identity matching + baseline comparison]
    G --> H[New / Backlog / Reopen Pending / Ambiguous]
    H --> I[Triage and risk prioritization]
    I --> J{Release policy}
    J -->|Confirmed violation above threshold| K[Fail security gate]
    J -->|Needs review/exception| L[Hold or time-bounded approval]
    J -->|Passes within scope| M[Proceed + store evidence]
    K --> N[Fix + regression tests + rescan]
    L --> N
~~~

**Scan health gates** ask: did the tool analyze sufficiently and emit verifiable output? **Security gates** ask: given evidenced findings and current risk policy, may the release proceed?

These gates are non-interchangeable. A failing scanner emitting empty output must never yield "0 findings = PASS". A `CONFIRMED_OPEN` issue is also not ignored simply because a PR diff didn't touch that file.

### 11.2. New PR Rules Differ from Backlog Rules

Many teams adopt guidelines such as:

- **Stop adding new debt:** newly confirmed PR-introduced issues above policy thresholds must be fixed or exempted before merge.
- **Planned backlog:** pre-existing issues get owners, priorities, deadlines, compensating controls, and age tracking—never ignored indefinitely just for being old.
- **Block regressions:** confirmed reintroduced issues typically block merge/deploy while investigating why regression tests missed them.
- **Separate rule-update discoveries:** do not block unrelated PRs when new rules uncover legacy debt; route to triage/backlog by risk.
- **Never ignore critical backlog:** confirmed severe risk above release thresholds can block releases regardless of age.

This is an **illustrative governance model**. Actual gate behavior follows organizational policy and owner/approver authority rather than an unverified severity number.

### 11.3. Cross-Run Change Manifest

~~~yaml
# Illustrative internal manifest; NOT runnable CI schema.
service: reports-api
repository: example/reports-api
pipeline:
  kind: pull-request
  source_commit: "c150-example"
  target_baseline: "BASE-main-c140"
scan_requirements:
  sast:
    tools: [Semgrep, CodeQL]
    expected_languages: [java]
    require_completed_run: true
    require_scope_comparison: true
  dast:
    environment: staging
    deployment_revision: "b150-from-c150"
    require_test_identity: true
    allowed_methods: [GET, HEAD, OPTIONS]
policy:
  block_confirmed_new_above_priority: P1
  hold_confirmed_reintroduced_above_priority: P1
  backlog_requires_owner: true
  existing_accepted_risk_requires_valid_expiry: true
  invalid_scan_is_not_pass: true
report:
  retain_source_provenance: true
  show_ambiguous_matches: true
  redact_credentials: true
~~~

This manifest expresses **check objectives** only. Listing `allowed_methods` does not authorize `POST/PATCH/DELETE` probing on shared staging; write tests require isolated scoped integration jobs. Enforce actual policies using appropriate tooling/orchestrators.

### 11.4. SARIF States and Receiving Platform Identity

When ingesting **SARIF 2.1.0** from Semgrep or CodeQL, consumers may receive `result.ruleId`, `locations`, `fingerprints/partialFingerprints`, and `baselineState` where supported. These assist tracking alerts over time, yet:

- Do not guarantee fingerprint stability across all tool versions or file renames.
- Do not guarantee producer **new/unchanged/absent** states match internal backlog issue states.
- Do not carry unified release branch, production deployment, risk acceptance, and owner metadata.
- Do not contain false-positive verification or DAST object-level policy proofs.

Maintain a **canonical issue/triage layer** storing history and links to source alerts rather than equating "new" alert counts in a code-scanning UI with bugs freshly created by a PR.

### 11.5. Scoped DAST Smoke and Regression Tests

With **OWASP ZAP**, never assume active scans catch all logic or authorization flaws. Once a bug is fixed, add **targeted test cases**:

~~~text
Given: fixture RPT-A owned by MEMBER_A, not shared with MEMBER_B
When: MEMBER_A GET /api/reports/RPT-A
Then: A's synthetic data returns properly

When: MEMBER_B GET /api/reports/RPT-A
Then: A's private data is not returned
And: tested identity is genuinely MEMBER_B
And: response is neither SPA shell nor login page
~~~

For fixes with side effects (approvals/deletes), use rolled-back integration fixtures asserting final state; never active-scan production data. ZAP adds HTTP observations, yet cannot inherently infer full **role/object/tenant policies**.

### 11.6. Protecting Data in Pipelines

Outputs can contain code snippets, source paths, request URLs, tokens/cookies, logs, or synthetic data. Always:

- Mask credentials before emitting artifacts and never print raw `Authorization/Cookie` headers into CI logs.
- Store raw SARIF and ZAP reports in access-controlled storage with proper retention.
- Link findings by ID; never attach real-data payloads to public tickets.
- Bind exact commits, scan configs, environments, and test identities.
- If live secrets/real private data surface, stop collecting and follow response procedures instead of repeating requests to gather more evidence.

## 12. Issue and Observation Data Model

### 12.1. One Canonical Issue, Many Observations

Illustrative record, **not SARIF/CodeQL/ZAP schema**:

~~~yaml
issue_id: SEC-EXAMPLE-0042
title: "SQL query may include user-controlled input"
category: "injection"
scope:
  repository: "example/reports-api"
  service: "reports-api"
  affected_branches: [main, release-1.x]
owner: "team-reports"
priority: P2
lifecycle: CONFIRMED_OPEN
first_observed_at: "2026-11-10T08:00:00Z"
confirmed_at: "2026-11-11T09:00:00Z"
due_at: "2026-12-15T00:00:00Z"
last_observed_at: "2026-12-01T11:00:00Z"
current_assessment:
  impact: "Potential unauthorized query behavior"
  reachability: "Confirmed for synthetic input path"
  evidence_ref: "restricted-evidence://SEC-EXAMPLE-0042"
observations:
  - source_tool: CodeQL
    rule_id: "lab.java.sql-flow"
    revision: "c100-example"
    rule_pack: "r1"
    source_finding_ref: "restricted-scan://run100/result7"
    classification: FIRST_OBSERVED
  - source_tool: Semgrep
    rule_id: "lab.java.sql-string"
    revision: "c101-example"
    rule_pack: "r1"
    source_finding_ref: "restricted-scan://run101/result2"
    classification: CORRELATED_EVIDENCE
  - source_tool: CodeQL
    rule_id: "lab.java.sql-flow"
    revision: "c110-example"
    rule_pack: "r1"
    source_finding_ref: "restricted-scan://run110/result4"
    classification: OBSERVED_AGAIN
remediation:
  fix_commit: null
  fixed_verified_at: null
  accepted_risk_until: null
~~~

All IDs, dates, and URIs above are **fixtures**, pointing to no real repository. They illustrate why tracking **one issue with many observations** matters. Production systems may store observations in a separate table with immutable provenance and state-change audit logs.

### 12.2. Testable State-Update Rules

~~~text
On new scan result:
  assert scan coverage and source context are sufficient
  resolve or review source alert identity
  if no matching issue:
      create NEW_CANDIDATE with detection cause = UNKNOWN
  else if issue is OPEN/IN_PROGRESS:
      append OBSERVED_AGAIN; preserve firstSeen/age
  else if issue is FIXED_VERIFIED:
      append observation; set REOPEN_PENDING_REVIEW
  else if issue is FALSE_POSITIVE or ACCEPTED_RISK:
      append observation; review decision, scope and expiry

On scan result absent:
  if run incomplete or scope changed:
      classify NOT_EVALUATED/OUT_OF_COVERAGE
  else:
      mark NOT_OBSERVED; do not auto-close

On verified remediation:
  record fix revision, deployment scope, tests and reviewer
  set FIXED_VERIFIED only for validated scopes
~~~

This is **business pseudocode**, not an as-is automated engine. Real identity matching must handle **ambiguous matches** so fingerprint collisions never merge unrelated bugs.

### 12.3. Constraints to Enforce in Tracking Systems

- Stable issue ID; source alert IDs can vary by tool/run.
- Never alter `firstObservedAt` merely because a finding reappears.
- Tag observations with **scan ID, revision, scope, and rule version**; keep history intact.
- `REOPENED` requires **previous fixed evidence + new confirmed evidence**.
- `FALSE_POSITIVE` requires rationale, reviewer, and applicable scope.
- Accepted risks require expiry/approver and re-review on risk/condition shifts.
- Affected branches/releases tracked individually rather than closed globally from `main`.
- Owner transfers preserve history; backlog never drifts into an "unassigned" bucket.
- Never store secrets or PII just to compute fingerprints/issue identities.

## 13. Meaningful Dashboards and Metrics

### 13.1. Snapshot Backlog Report

Example at a hypothetical audit checkpoint:

| Issue bucket | Issue count | Action goal |
|---|---:|---|
| New untriaged | 12 | Reviewer verifies and assigns owner |
| Confirmed open | 18 | Fix per priority/SLA |
| In progress | 9 | Track PR and dependencies |
| Pending verification | 7 | Retest/rescan with full scope |
| Reopened confirmed | 3 | Escalation and RCA |
| Unexpired accepted risk | 5 | Review expiry, compensating controls |
| Blocked | 6 | Clear privilege/environment blockers |
| **Total tracked issues** | **60** | Each issue belongs to exactly one primary bucket |

This snapshot counts **issues**, not 60 source alerts. Even if an issue was flagged repeatedly by CodeQL and Semgrep, it appears once canonically alongside observation history.

Never double-count **Reopened confirmed** inside **Confirmed open** if reopened is treated as a subset of open. The sample table treats buckets as **mutually exclusive**.

### 13.2. New Issues, Closed Issues, and Backlog Flow

Reconciliation equation:

~~~text
Closing backlog =
  Opening backlog
  + New issues entering backlog
  + Reopened issues returning to backlog
  - Issues validly closed
  - Issues removed after justified identity corrections
~~~

Example:

~~~text
Opening backlog:                  40
New confirmed issues:             +8
Reopened confirmed issues:        +3
Fixed verified/validly closed:    -7
Justified duplicate corrections:  -2
-------------------------------------
Closing backlog:                  42
~~~

This equation applies to a **consistently defined bucket system**. If accepted risks remain in backlog, do not subtract them as fixed; if separated from active backlog, display an explicit transition line and companion metric so issues never silently vanish.

### 13.3. Processing Velocity and Time Metrics

| Metric | How to measure | Note |
|---|---|---|
| Time to triage | `confirmed/reviewedAt - firstObservedAt` | Distinguish first seen vs. assignment time |
| Time to remediate | `fixedVerifiedAt - confirmedAt` | Count only issues with complete milestones |
| Backlog age | `asOf - confirmedAt` or `firstObservedAt` | State clearly which baseline is used |
| Overdue count | Open issues past `dueAt` | Do not lump active accepted risks with overdue |
| New confirmed rate | Newly confirmed issues per period | Can rise when rules/scope expand |
| Fix verification rate | Issues completing full fix evidence / issues reaching verification | Do not count PR merges alone |
| Reopen rate | Reopened issues / fixed cohort | Use a fixed observation window to avoid bias |
| Scan coverage health | Valid runs / expected runs; file/rule coverage | Never mix with vulnerability counts |
| Suppression expiry | Expired exceptions needing review | Never treat suppression as a fix |

**Note on reopen rate:** tracking fixes for only seven days misses flaws returning three months later; late-period fixes haven't had time to regress yet. Use **fixed-time cohorts** with clear observation windows, or report reopen counts alongside statistical caveats.

### 13.4. Analyzing a Hypothetical Sample

Over one month, a team records:

~~~text
Source alerts across scans:       120
After observation dedup:           75
After root-cause correlation:      51 issue candidates
Reviewed:                          41 issues
Confirmed:                         24 issues
False positive:                    11 issues
Inconclusive:                       6 issues
Unreviewed:                        10 issues
~~~

The false-positive rate **among reviewed issues** is `11/41 ≈` **26.8%**. The confirmed rate **among reviewed issues** is `24/41 ≈` **58.5%**. Do not use `11/120` as a rule's false-positive rate, because 120 are **source alerts** containing duplicates whereas 11 are reviewed **canonical issues**.

Different metrics have **different units and denominators**. Dashboards must label "source alerts", "observations", "issue candidates", "confirmed issues", and "fix tasks" to prevent misreading trends.

### 13.5. Reading Trends When Scanning Expands

If scanners add a language or 30 new endpoints, `FIRST_OBSERVED` findings can spike. This may reflect **expanded detection coverage**, not faster bug creation.

Dashboards should annotate:

- Tool/rule-pack upgrade dates.
- Added repos/languages or include/exclude edits.
- Identity/fingerprint algorithm updates.
- DAST account/tenant/permission changes.
- Scanner timeouts and run-failure rate changes.
- Backlog migrations or merge/split decisions.

**Never judge engineering teams purely by falling alert counts**, because a broken pipeline can also drive numbers to zero.

## 14. Operating the Backlog by Role and Cadence

### 14.1. Suggested Cadence

| Timing | Activity | Expected output |
|---|---|---|
| Every pull request | Compare new and reintroduced findings against valid baseline | PR annotations, triage/gate |
| After rule-pack upgrade | Classify newly surfaced rule/scope findings | Newly surfaced debt logged, PR not falsely blamed |
| After staging deploy | Reconcile build SHA, DAST, and integration fixtures | `FIXED_VERIFIED` status in staging |
| Before release | Audit open issues on target branch/deployment | Owned release/exception decision |
| Daily for alert responders | Triage new candidates, blocked items, and regressions | Zero unowned warnings left drifting |
| Weekly | Review backlog, overdue items, dependencies, and expiries | Re-adjust priorities/sprints |
| Monthly/quarterly | Analyze trends, root causes, and scanner quality | Improve tests and detection coverage |
| When recurrence detected | Urgent impact and regression-path assessment | Temporary containment, RCA, regression test |

This is an **illustrative schedule**, not a mandatory mandate. Critical services may need faster cadences; low-risk changes may batch per sprint. What matters is that every state has an **owner, next action, and transition criteria**.

### 14.2. Division of Responsibilities

| Role | Typical responsibilities |
|---|---|
| Development team | Read code/flows, fix bugs, write unit/integration regression tests |
| Product/service owner | Define functional policy, data impact, and risk-acceptance needs |
| Security/DevSecOps | Review evidence, severity/priority, scanner quality, test methodology |
| Platform/SRE | Reconcile ingress, gateways, runtime builds, deployment rollbacks, logs |
| Release manager | Enforce policy gates, retain release evidence, and track exceptions |
| Authorized risk approver | Approve accepted risks with rationale, scope, and expiry |

Not every organization staffs all roles separately. Even when one person wears multiple hats, keep clear **who confirmed the finding, who fixed it, who retested it, and who accepted residual risk**.

### 14.3. A Useful Backlog Ticket Example

~~~yaml
# Example issue record; NOT Jira or GitHub Issues format.
issue_id: "SEC-LAB-107"
title: "Object-level authorization missing on synthetic report API"
issue_class: "BOLA"
source_alerts: ["ZAP-LAB-A", "CodeQL-LAB-B"]
source_provenance: "restricted-report://scan-b24"
detected:
  first_observed: "2026-11-01T10:00:00Z"
  last_observed: "2026-11-12T09:00:00Z"
  baseline_id: "BASE-release-b20"
  detection_cause: "CODE_CHANGE_CONFIRMED"
scope:
  service: "reports-api"
  affected_builds: ["b22", "b23", "b24"]
  environment: "staging-lab"
  route: "GET /api/reports/{id}"
  test_actor: "MEMBER_B"
  test_object: "RPT-A owned by MEMBER_A"
status: CONFIRMED_OPEN
priority: P1
owner: "team-reports"
next_action: "Restore owner/tenant guard and add regression test"
due_at: "2026-12-10T00:00:00Z"
evidence_ref: "restricted-evidence://SEC-LAB-107"
fix:
  pull_request: null
  commit: null
  deployment: null
  verified_at: null
~~~

This is an **academic fixture**, not a live vulnerability. Test-account details are minimized; never copy tokens/PII into tickets or expose public evidence links for sensitive responses.

### 14.4. Workflow When an Issue Is Reported Reintroduced

To keep reopening objective rather than emotional, use a report structure covering:

1. **Prior fixed evidence:** fix commit/deployment, test that FAILED before fix and PASSED after fix, verification date.
2. **New observation:** scan ID, source tool, rule/flow, environment and deployment, identity match.
3. **Regression verification:** approved test case, fixture, principal, response/side effects, rationale.
4. **Root cause:** code reintroduced, config rollback, missed backport, missing pipeline rule, etc.
5. **Containment:** interim restrictions if warranted by impact.
6. **Remediation:** owner, due date, expanded tests, branches/deployments needing backports.
7. **Release decision:** gate or exception approved by an authorized party.

For findings lacking sufficient proof, set **REOPEN_PENDING_REVIEW** with concrete verification tasks; never use a "confirmed recurrence" label to force work based on guesses.

## 15. Practice Lab: Classifying Results Across Three Scan Waves

### Context and Scope

A DevSecOps team operates the Java/Spring `reports-api` service in a lab. SAST uses Semgrep and CodeQL on the repo; DAST uses OWASP ZAP and GET authorization tests with synthetic accounts `MEMBER_A`/`MEMBER_B`. Write/delete probes are unauthorized on shared environments. Three milestones exist:

~~~text
Baseline B0: main c100, rule pack r1, full Java scan
Run B1:      main c110, rule pack r1, full Java scan
Run B2:      main c120, rule pack r2, expanded scanner

Production currently runs build b90 from release/1.x.
Staging currently runs build b120 from main c120.
~~~

Commit names, builds, and IDs are **hypothetical**, not real system data.

### Finding Data

| ID | Milestone/source | Observation | Provided history |
|---|---|---|---|
| A | B1 / CodeQL | SQL concatenation at `Repo.java:20` | B0 already had same flow, unfixed |
| B | B1 / Semgrep | SQL concatenation at `Repo.java:20` | Same sink as A, different rule |
| C | B1 / CodeQL | User data enters shell at `PreviewService.java:60` | Absent in B0; diff `c101–c110` added command |
| D | B1 / Semgrep | Path flaw at `ReportService.java:80` | Present in B0; `FIXED_VERIFIED` at `c105`; `c110` brought old pattern back |
| E | B2 / CodeQL | Sensitive data logged | Rule exists only in `r2`; logging code unchanged since `c90` |
| F | B2 / Semgrep | Finding A disappeared | Rule `r2` stopped checking this pattern |
| G | B2 / CodeQL | `Repo.java` moved to `repository/SearchRepo.java:35` | A's flow still exists; refactor only moved location |
| H | DAST staging `b120` | `MEMBER_B` reads A's `RPT-A` | Tests prove B lacks sharing rights |
| I | DAST production `b90` | Alert similar to H | Production hasn't received fix present on `main` |
| J | DAST staging `b120` | One BOLA probe receives no event | Fixture `RPT-A` was deleted; positive control also fails |
| K | B2 / CodeQL | Alerts vanished for one service | Build analysis omitted that service's module |
| L | B2 / Semgrep | Rule flags `permitAll` on `GET /public/catalog` | Product owner confirms public endpoint leaking zero private data |

### Task A — Classify All Twelve Observations

For A–L, select one or more labels:

~~~text
BACKLOG / CORRELATED_EVIDENCE / NEWLY_INTRODUCED_CANDIDATE
REINTRODUCED_CONFIRMED / FIRST_OBSERVED_BY_RULE
OUT_OF_COVERAGE / LOCATION_CHANGED / CONFIRMED_DAST
OLD_BUILD_STILL_AFFECTED / INCONCLUSIVE
NEEDS_REVIEW / FALSE_POSITIVE_AFTER_VALIDATION
~~~

For each row, write one **decisive evidence** sentence and note what to verify if facts are missing. Never mark `NEWLY_INTRODUCED` for every finding absent from B0 when tools or rule packs changed.

### Task B — Reopening a Fixed Bug

Case D was `FIXED_VERIFIED` at `c105` and brought back at `c110`. How will you:

- Verify which fields before moving to `REOPENED`?
- Assign root-cause review to whom?
- Add which CI tests to prevent similar regressions?
- Determine whether `main`'s fix makes production `release/1.x` immediately safe?

Describe criteria for moving `REOPEN_PENDING_REVIEW -> REINTRODUCED_CONFIRMED` and closing again.

### Task C — Evaluating Disappeared Findings

For F and K, why can't they be marked `FIXED_VERIFIED`? Explain how to surface them on dashboards without falsely shrinking backlog.

### Task D — Backports and DAST

For H and I, explain:

1. How build, route, actor, tenant, and fixtures must be reconciled.
2. If production running `b90` still has the bug, is it existing debt on an unpatched release or a new-code regression?
3. If staging `b120` is fixed while production hasn't deployed, what are the per-environment issue states?
4. Why is J not proof of a BOLA fix?

Never use real users/objects in probes; outline only authorized workflows/fixtures.

### Task E — Designing Release Gates

Define policy for four cases:

- A newly confirmed BOLA issue in a PR exceeding risk thresholds.
- An old SQLi backlog item still present on a release branch.
- A new alert caught by rule pack `r2` not yet triaged.
- A `FIXED_VERIFIED` issue confirmed reintroduced on `main`.

Clarify how **scan health gates** differ from **security gates** and how time-bounded exceptions apply.

### Task F — Calculating Backlog Flow

A team opens the period with **25 open issues**. During the period, **6 new issues are confirmed**, **2 previously closed issues are reopened**, **5 issues become `FIXED_VERIFIED`**, and **1 pair merges after review as true duplicates** (removing one issue from counts). Assuming no other bucket changes:

1. What is the closing backlog?
2. If a broken scanner misses 4 old findings, does backlog drop by four more?
3. If 2 of the 6 new issues were found by a new rule pack, can all 6 be called bugs created by this period's code?

### Task G — Reading Triage Metrics with Proper Denominators

In one month, 60 source alerts occur. After dedup and correlation, the team has 32 issue candidates, of which 20 are reviewed:

| Review state | Issue count |
|---|---:|
| Confirmed | 11 |
| False positive | 5 |
| Inconclusive | 4 |
| Unreviewed | 12 |

Compute confirmed and false-positive rates **on the reviewed set**. Can you claim the false-positive rate across all source alerts is `5/60`? Why?

### Task H — Designing a Minimal Ticket

Write an issue record for flaw D with fields:

~~~text
issueId, sourceTool, ruleId, repository, branch, revision,
baseline, previousFixedEvidence, observationEvidence,
status, priorityRationale, owner, dueAt,
affectedDeployments, regressionTest, fixCommit,
verificationStatus, artifactPrivacy
~~~

Clarify which unknown fields stay null/unknown and who owns filling them.

### Suggested Answers

**A — Classification:**

- A: **BACKLOG** because B0 already recorded the exact flow and the issue remains unfixed.
- B: **CORRELATED_EVIDENCE** with A if review confirms the same sink; retain Semgrep source record.
- C: **NEWLY_INTRODUCED_CANDIDATE**, because the diff shows new code; needs source/reachability triage to confirm.
- D: **REINTRODUCED_CONFIRMED** if matching issue/fix evidence and `c110` actually restored the dangerous code; retain timeline proof.
- E: **FIRST_OBSERVED_BY_RULE**; do not blame a PR that did not touch logging.
- F: **OUT_OF_COVERAGE** as rule dropped the pattern; issue A is not yet fixed.
- G: **LOCATION_CHANGED/BACKLOG** once matching flow/identity is verified; do not spawn a new issue.
- H: **CONFIRMED_DAST** in lab once role/fixture/cache are verified.
- I: **OLD_BUILD_STILL_AFFECTED** if confirmed on `b90` and policy applies; do not infer a `main` regression.
- J: **INCONCLUSIVE**, lacking a positive control proving fixture/event existence.
- K: **OUT_OF_COVERAGE**; do not close findings.
- L: Potentially **FALSE_POSITIVE_AFTER_VALIDATION** for the hypothesis "public route mis-authorized"; though a rule strictly finding `permitAll` matched its syntax, so inspect rule intent.

**B — Reopen:** Requires identity match, verified `c105` fix, `c110` code genuinely recreating the flaw, valid scan/branch, and regression tests; issue needs owner, RCA, priority, and re-fix proof. Fixing `main` does not mean `release/1.x` received the backport/deploy.

**C — Absent:** F resulted from rule changes and K from missing build modules; both are coverage gaps, not fixes. Keep issues open/pending verification and report scan-health failures or changed scope.

**D — Runtime:** H and I must be evaluated by host, role, object, commit/build, and sharing grants. The bug remaining on `b90` is **backlog on an older build**, not a `main` regression. Staging/production maintain separate statuses. J lacks controls so proves no fix.

**E — Gate:** Confirmed new/reintroduced issues above thresholds typically block per policy; critical backlog may block releases or require authorized risk acceptance; new rule packs require triage and legacy-debt routing. Incomplete scans must fail capability checks, never reporting `PASS_SECURITY`.

**F — Flow:** **25 + 6 + 2 - 5 - 1 = 27 issues**. Four alerts missed due to scan errors do not reduce backlog. Two newly seen issues from rule packs do not prove code was written this period.

**G — Denominator:** Confirmed = **11/20 = 55%**; false positive = **5/20 = 25%**; inconclusive = `4/20 = 20%`. Do not use `5/60` because 60 are **source alerts**, whereas 5 are reviewed canonical issues and 12 remain unreviewed.

**H — Ticket:** Requires `previousFixedEvidence` before calling reintroduced, new observation with scan/commit, `affectedDeployments`, owner and `dueAt`, scoped fix/test/verification. Never store tokens, cookies, or PII responses; keep unverified fields unknown.

### Lab Pass Criteria

- Never equate first-observed with newly created in code.
- Never treat a silent scanner as `FIXED_VERIFIED` if rules/modules/fixtures dropped out.
- Correlate Semgrep and CodeQL with evidence without double-counting or deleting sources.
- Distinguish flaws persisting on old builds from regressions on new builds.
- Maintain a reopen workflow backed by prior fix proof and current proof.
- Establish owner, SLA/priority, compensating controls, and policy gates.
- Compute backlog flows and triage ratios using exact denominators.
- Never perform out-of-scope impactful probes or store sensitive data.

## 16. Checklist for Managing New, Backlog, and Reintroduced Findings

### Before Calling a Flaw New

- [ ] Verified scan covered full scope with right tools/rulesets and exit status.
- [ ] Recorded repo, branch, commit, deployment, and environment clearly.
- [ ] Baseline selected to match comparison goal with healthy scan status.
- [ ] Checked for rule, language, include/exclude, and analysis database changes.
- [ ] Checked file renames, line shifts, fingerprints/identities, and duplicate observations.
- [ ] Distinguished **FIRST_OBSERVED** from **NEWLY_INTRODUCED**.
- [ ] Verified source-to-sink or actor/action/object info per SAST/DAST type.
- [ ] If evidence is insufficient, kept candidate/needs review rather than guessing confirmation.

### When Operating the Backlog

- [ ] Every issue has owner, status, priority rationale, and next action.
- [ ] Policy due dates/SLAs assigned and overdue items tracked.
- [ ] False positives have hypothesis-refuting evidence, reviewer, and scope.
- [ ] Accepted risks have approver, rationale, compensating controls, and expiry.
- [ ] Issue age never resets when scanners alter fingerprints or rule IDs.
- [ ] One issue never counts multiple times across repeated scanners or jobs.
- [ ] Backlogs per release/branch/environment tracked appropriately.
- [ ] `BLOCKED/INCONCLUSIVE` items have owners and unblocking plans.
- [ ] Every suppression/exception remains auditable and re-reviewed when conditions change.

### Before Confirming a Fix

- [ ] Fix exists on the right branch/commit and deployment path needing protection.
- [ ] Pre-fix flaw verified via matching fixtures or code analysis.
- [ ] SAST ran with full rules/scope if the finding lives in source.
- [ ] DAST or integration tests used exact host, role, tenant, object, and synthetic fixtures.
- [ ] Positive tests prove valid features still work and negative tests prove the flaw is blocked.
- [ ] Absence caused by scanner failures never used as fix proof.
- [ ] Regression tests and evidence captured from the tested build/deployment.
- [ ] `FIXED_VERIFIED` set strictly for the **verified scope**.

### When a Finding Reappears

- [ ] Checked whether the issue was previously `FIXED_VERIFIED` or merely `NOT_OBSERVED`.
- [ ] Reliable identity/root-cause match and evidence history present.
- [ ] Distinguished old-build rollback from flaw recreated in new code/config.
- [ ] Distinguished code regression from rule updates, scope expansion, or path renames.
- [ ] Stepped through `REOPEN_PENDING_REVIEW` before asserting confirmed recurrence.
- [ ] Once confirmed, re-assessed scope, impact, owner, SLA, and release gate.
- [ ] Completed root-cause analysis and added tests/pipeline guards against recurrence.
- [ ] Backports and unpatched production deployments still tracked independently.

### Tools, CI/CD, and Metrics

- [ ] Semgrep/CodeQL used for code analysis, retaining rules/locations/flows where provided.
- [ ] ZAP run within authorized scope with exact principals/fixtures.
- [ ] Never treated SARIF levels, ZAP risk, or alert counts as verified severity/priority.
- [ ] Raw artifacts masked tokens/cookies/PII with access and retention controls.
- [ ] Scan health gates separated from security policy gates.
- [ ] Dashboards separate source alerts, observations, canonical issues, and remediation tasks.
- [ ] Annotated scanner/ruleset/scope changes to explain metric shifts.
- [ ] FP/confirmed/reopen rates use **exact denominators** and consistent observation windows.
- [ ] Never reported "0 alerts = safe" when scans lacked auth, errored, or skipped coverage.

## 17. Practical Principles to Remember

**First, treat findings as historical objects, not temporary lines in a scan file.** Outputs from Semgrep, CodeQL, or ZAP represent single observations. Governance systems must preserve sources, identities, context, and decisions across scans.

**Second, define "new" relative to a baseline.** When rule packs, code coverage, or DAST permissions expand, newly seen findings may be old bugs caught late. Never blame a PR without proof the PR introduced the flaw.

**Third, never turn the backlog into an indefinite alert graveyard.** Every issue needs an owner, impact-based priority, due date, verification evidence, and fix plan; accepted risks need expiry dates and accountable owners.

**Fourth, close only when criteria are met.** A disabled rule, unbuilt module, expired test session, or 404 from a wrong host proves nothing disappeared. `FIXED_VERIFIED` binds to an exact fix, scope, and valid tests.

**Fifth, regressions need stronger evidence than matching alert names.** A previously fixed flaw can return in code, surface via rollback, or expose through gateway config changes. Distinguish causes so you fix the root and prevent recurrence.

**Sixth, measure effectiveness by handling quality and coverage, not alert counts alone.** Finding counts dropping from a broken pipeline is a bad sign, not an achievement. Counts rising after adding language coverage can prove stronger visibility into security debt.

## Summary

**Managing new, backlog, and reintroduced findings** combines three layers: **technical evidence from each observation**, **issue history across baselines/branches/deployments**, and **impact-driven prioritization with accountable ownership**. A newly seen finding was not necessarily just written; a finding seen repeatedly is not necessarily multiple bugs; a finding missing from reports is not necessarily fixed; and a returning alert after closure is not necessarily a regression if scope, rules, or deployments differ.

In **DEVSECOPS_SAST_DAST**, Semgrep and CodeQL help spot suspicious code areas, while OWASP ZAP and integration tests evaluate running apps with authorized synthetic accounts and data. Preserve provenance across sources, rely on verified identities and baselines, separate **new, backlog, reopened, false positive, blocked, and inconclusive**, verify fixes before closure, and enforce policy-based release gates. Connecting this workflow to CI/CD, dashboards, and regression tests lets DevSecOps teams genuinely burn down security debt, prioritize impactful flaws, and prevent fixed bugs from returning—rather than merely shrinking report numbers.

# Scanner Upgrades Altering Baselines and Finding Counts

## 1. Opening Scenario: Dashboard Alert Spike After an Upgrade

On Monday morning, the DevSecOps team upgraded the **Semgrep CLI and ruleset** versions for a Java repository while also updating the **CodeQL query pack** in CI/CD. The day before, the dashboard showed **84 open observations**; the next day, it showed **103 observations** on the same release branch. The team lead asked: "Did we introduce 19 new vulnerabilities last night? Do we need to block the entire release?" One engineer suggested **resetting the baseline** so the count would return close to what it was before.

Looking only at (103-84=19), both conclusions are premature. A new tool may detect **dataflow paths that were previously missed**, a query that changed its rule ID can create "new findings" even though the code did not change, older rules might have been noisier, or the scanner might have **skipped files** after default ignores changed. Even the dashboard count can increase because the **deduplication method** changed, not because the application just introduced new bugs.

This lesson belongs to the **Real-World Scenarios** chapter of the **DEVSECOPS_SAST_DAST** module. The goal of the module is to distinguish **SAST** and **DAST**, verify vulnerabilities with **Semgrep, CodeQL, OWASP ZAP**, and integrate checks into **CI/CD**. The topic here is an important operational problem: **a scanner upgrade causes the baseline and alert count to change**, what data must be used to investigate, and how to make release decisions without losing security detection capability.

> **Principle:** Alert count is **the number of observations under a specific configuration and scope**, not the number of verified vulnerabilities or an independent measure of safety.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Separate **scanner engine**, **ruleset/query pack**, **framework models**, **target scope**, **authentication, and report processing** into independent variables.
2. Record **provenance** for the old baseline and the upgrade: commit, image, tool version, rules, config, environment, timestamp.
3. Run **before/after comparisons on the same source revision** and a **canary/shadow run** in CI/CD.
4. Compare **finding identity, rule IDs, source–sink paths, endpoints, fingerprints** instead of merely counting alerts.
5. Classify alert changes as **increased, disappeared, ID-changed, severity-changed, merged/split**, or missing due to scan failure.
6. Verify **scan health, source/module coverage, DAST authentication, crawling, and rule selection** before claiming an improvement.
7. Recognize **true newly detected risks**, **false positives**, **baseline drift**, and **measurement artifacts**.
8. Decide whether to **migrate the baseline, triage backlog, maintain gate quality, or roll back the scanner** in each situation.
9. Write an **upgrade and release-decision runbook** with owner, review, SLA, evidence, and success criteria.
10. Practice comparing two synthetic reports and explaining why **+19 observations does not automatically mean +19 vulnerabilities**.

### 1.2. Scope Limits and Testing Ethics

All application names, numbers, and reports in this lesson are **fictional for lab purposes**. Do not infer from the examples that a specific version of Semgrep, CodeQL, or ZAP has a bug or increases/decreases findings according to the stated numbers. DAST upgrades should only be tested on **owner-authorized lab/staging environments**, using synthetic test identities and fixtures, quotas, stop conditions, and cleanup. Do not use active scanners against production or out-of-scope targets.

## 2. Distinguishing Baseline, Observation, and Verified Vulnerability

A **baseline** is a set of results or decisions used as a reference point to detect changes between checks. It is not necessarily a list of "things allowed to be ignored." A system may have multiple baselines:

- **Detection baseline:** scanner results on source/build with a defined configuration.
- **Reviewed finding baseline:** observations that have been triaged, correlated/grouped, and verified by responsible reviewers.
- **Accepted legacy debt:** remaining issues with an owner, SLA, or duly authorized exception.
- **CI new-code baseline:** reference point for comparing new detections on a PR; depends on revision/branch and policy.
- **Runtime DAST baseline:** behavior from a specific staging environment, with defined authenticated sessions, routes, and test data.

### 2.1. Three Numbers That Should Not Be Conflated

| Metric | What Does It Count? | What Must Not Be Concluded |
| --- | --- | --- |
| **Raw observations** | Each result emitted by a scanner | Equivalent to the number of independent vulnerabilities |
| **Canonical findings** | Issues after correlation/deduplication | Every finding is confirmed |
| **Confirmed unresolved vulnerabilities** | Verified bugs not yet sufficiently remediated | The new tool definitely detected everything |

For example, the same SQL source→sink may be reported by Semgrep and CodeQL under **two rule IDs**, yet still be **a single root cause** in one controller. Conversely, one rule ID appearing across two services with two independent fixes may be **two findings**.

### 2.2. A Baseline Requires Comparison Conditions

~~~text
Baseline B0 =
  source revision
  + scanner executable/version
  + rule/query/add-on versions
  + effective configuration
  + source/route selection and exclusions
  + environment, identity and test fixtures
  + reporting/deduplication rules
  + scan health and completion status
~~~

A fair comparison is impossible if "before" scanned `src/test/java` while "after" scanned `src/main/java`, or if ZAP failed login before but crawled all authenticated routes afterward. These differences may be a **coverage improvement**, rather than a security regression introduced in the code.

## 3. Components That Can Change During a "Scanner Upgrade"

In practice, the phrase "upgrade Semgrep/CodeQL/ZAP" often includes **multiple versions and configurations** changed at the same time. Each component can affect output differently.

| Component | SAST (Semgrep/CodeQL) | DAST (ZAP) | Impact on Baseline |
| --- | --- | --- | --- |
| **Core engine** | Parser, matcher, dataflow, timeout defaults | HTTP handling, spider, analyzer engine | Can add/lose detections |
| **Rule/query pack** | Rule IDs, severity, source/sink/sanitizer models | Passive/active scan rules, add-ons | Alerts appear or disappear due to rule logic |
| **Language/framework support** | Java AST, Spring/JDBC models, generated code | Auth/API schema handling, JS/SPAs | Changes semantic coverage |
| **Scanner config** | Include/exclude, taint mode, thresholds | Context, users, scan policy, attack strength | Different scope and testing depth |
| **Input revision/build** | Commit, dependencies, generated sources | Deployed image, environment config | No longer comparing the same target |
| **Credentials** | SCM/hosted integration token | Login, OAuth, cookies, test user roles | Coverage or permissions change |
| **Post-processing** | SARIF normalization, fingerprinting, severity mapping | Dedup, alert IDs, report conversion | Dashboard count changes despite identical findings |
| **Infrastructure** | Runner RAM, timeouts, cache | Network, proxy, WAF, rate limits | Partial scans or corrupted artifacts |

### 3.1. Each Variable Must Have Its Own Provenance

~~~yaml
# Illustrative manifest for comparison; not a scanner config.
comparison_manifest:
  source_commit: LAB-SOURCE-R42
  target_image: LAB-IMAGE-R42
  scanner_engine:
    old: approved-version-A
    new: approved-version-B
  rule_pack:
    old: rules-revision-A
    new: rules-revision-B
  effective_config: verify-identical-or-document-diff
  scope: agreed-required-java-modules-and-api-routes
  environment: isolated-staging
  identity_fixtures: synthetic-A-and-B
  report_processor: normalization-version-recorded
~~~

**CLI installation time** is not enough to know which ruleset was used: a registry reference or query pack may be re-resolved. Record **hashes/digests, resolved IDs, and versions** of the actual inputs when the system supports it.

## 4. Case Study Environment: Two Scans and One Frozen Codebase

Suppose a company operates Java Spring applications **orders-api** and **billing-api**; the source revision is pinned at **R42**, staging image **IMG-R42**. CI already has Semgrep and CodeQL, while ZAP runs only in an isolated staging environment.

~~~text
Trusted source commit R42
  orders-api/
    OrdersController.java
    OrderRepository.java
    OrderSecurityConfig.java
  billing-api/
    BillingController.java
    PaymentValidator.java
  shared/
    AuthHelpers.java
    QueryBuilders.java

SAST:
  Semgrep + CodeQL -> normalized SARIF/results

DAST (authorized staging only):
  ZAP -> orders/billing API endpoints, test identities

Evidence:
  old run A -> old baseline
  new run B -> upgraded detections
  compare -> correlation + triage + gate decision
~~~

### 4.1. Experiment Freeze Conditions

- Same **source revision R42**; do not mix fix commits between the two runs.
- For DAST, same **deployed image IMG-R42**, fixtures, and API contracts.
- Same **required path/route list** and exclusions, or record controlled changes.
- Same **actor, role, tenant**, auth coverage, and request budget if the measurement is meant to be comparable.
- Record **scanner/ruleset/config/report normalization** for each run.
- Include **scan-health proof**, not just the report file.

If these conditions cannot be maintained, the team must mark **non-equivalent comparisons**, separating differences caused by scope or source changes before evaluating vulnerabilities.

## 5. Before and After Metrics: Reading the Delta Correctly

Suppose the dashboard outputs **raw observation** counts on source R42:

| Metric | Run A: Old Scanner | Run B: New Scanner | Delta |
| --- | ---: | ---: | ---: |
| Raw observations | **84** | **103** | **+19** |
| Same identity under initial matching | 68 | 68 | — |
| Seen only in Run A under initial fingerprint | 16 | 0 | — |
| Seen only in Run B under initial fingerprint | 0 | 35 | — |

The numbers above **are fictional data**, not empirical results from any scanner. We can verify the arithmetic:

~~~text
Old count = 68 matched + 16 old-only = 84
New count = 68 matched + 35 new-only = 103
Net delta = 35 - 16 = +19
~~~

**Do not conclude "there are 35 new vulnerabilities."** The two sets are computed based on how the report processor generates identities; when a rule ID, fingerprint, or line location changes, the same issue can shift from matched to new-only/old-only.

### 5.1. First Questions to Send to the CI Owner

1. Is the source commit for both runs truly **R42**?
2. Which **engine, ruleset/query pack, config, schema, or dedup logic** did the upgrade change?
3. Were any **required modules** skipped or newly added?
4. Did all rule/query IDs in both runs execute successfully?
5. Are the "new alerts" actually **new source/sink paths** or merely **identity changes**?
6. Were the "disappeared alerts" **fixed**, suppressed, or lost due to scan failure?

Only with answers from **manifests, diagnostics, rule diffs, and code review** does the team have a basis to update the baseline.

## 6. Reconciling Counts After Identity Normalization

Among the 16 old-only and 35 new-only observations, reviewers discovered **6 pairs** representing the **same issue** where the **rule ID or fingerprint format** changed. After mapping:

~~~text
Initial unchanged identities:         68
Old-only:                            16
New-only:                            35

Equivalent pairs after review:        6 old <-> 6 new
Canonical unchanged instances:       68 + 6 = 74
Remaining old-only:                  16 - 6 = 10
Remaining new-only:                  35 - 6 = 29

Reconciled old raw count:            74 + 10 = 84
Reconciled new raw count:            74 + 29 = 103
Reconciled net:                      29 - 10 = +19
~~~

**Identity mapping does not change the total raw alerts**, but it changes how we understand the relationship between the two reports. Renamed pairs are not "independent old and new vulnerabilities."

### 6.1. Breaking Down the Remaining 29 New-Only and 10 Old-Only

| Assumed Group After Analysis | Observation Count | Classification | Required Action |
| --- | ---: | --- | --- |
| New queries/rules enabled | 11 new | Detection policy change | Triage TP/FP, record rule provenance |
| Engine/dataflow detects additional paths | 9 new | Improved detection candidate | Inspect source→sink and asset impact |
| New paths/modules analyzed | 7 new | Scope coverage change | Compare with inventory, check if in planned upgrade |
| Report processor split one occurrence into two | 2 new | Deduplication artifact | Fix mapping, do not count as 2 bugs automatically |
| Old rules removed or noise reduced by policy | 4 disappeared | Rule behavior change | Confirm no confirmed risk was hidden |
| Required paths excluded after upgrade | 3 disappeared | **Coverage regression** | HOLD, restore scope |
| Parser/timeouts caused lost analysis | 3 disappeared | **Scan health regression** | HOLD, fix parser/runner |
| **Total** | **29 new, 10 disappeared** | Multiple causes | Do not infer from a single delta number |

The table above groups observations **by primary cause for learning purposes**. In real operations, a single alert may change both its rule ID and code location; **record multiple cause labels** rather than forcing a single taxonomy without evidence.

### 6.2. Correct Conclusion at This Point

**There is insufficient data to declare whether vulnerabilities increased or decreased.** At least **6 old observations were lost due to coverage/scan-health regressions**, so Run B is not yet qualified as a safe reference point. At the same time, the 20 observations in the new rules/new engine groups (**11 + 9**) merit triage because they may indicate pre-existing bugs.

Do not delete the 20 alerts merely because they "came from an upgrade," and do not treat the 6 missing alerts as **fixed**. Those are two independent lines of investigation.

## 7. Designing Controlled Experiments When Multiple Variables Change

In production CI environments, engine and query pack are sometimes upgraded simultaneously. To identify the cause, it is best to run **controlled combinations**, provided the tool/pack are compatible. If they are incompatible, record the limitation instead of forcing an invalid combination.

| Run | Source | Engine | Rules/Query Pack | Scope/Config | Purpose |
| --- | --- | --- | --- | --- | --- |
| **A** | R42 | E-old | P-old | C-old | Initial baseline |
| **B** | R42 | E-new | P-new | C-new | Actual change |
| **C** | R42 | E-new | P-old *if compatible* | C-old | Isolate engine impact |
| **D** | R42 | E-old *if compatible* | P-new | C-old | Isolate pack impact |
| **E** | R42 | E-new | P-new | C-old | Isolate config/scope changes |

### 7.1. When Full Controlled Comparison Is Not Possible

- A new query pack requires a minimum engine version; **E-old + P-new** cannot run validly.
- A new API scanning add-on depends on a new ZAP core.
- A new Java parser supports syntax that the old engine does not understand.
- Auth setup depends on a browser or IdP integration that has changed.

When a combination cannot run, record **NOT_COMPARABLE**, and use **rule diffs, internal tool changelogs, manual source inspection, and canary tests**. Do not treat a run that failed due to incompatibility as "0 findings."

### 7.2. Do Not Reduce Scope for Speed

If Run B is too slow and the operator drops `billing-api` to stay within budget, B is no longer equivalent to A. A **sample canary project** or planned CI batch can be used, but coverage changes must be documented, and **required security gates must not be altered** for unanalyzed services.

## 8. Preventing Source-Code Changes From Polluting Upgrade Measurements

During release week, the main branch continues receiving PRs. If Run A runs on R41 and Run B runs on R42, a new alert may be caused by **new code**, not the new engine. The two factors must be separated:

~~~text
Question A: Same code, different scanner?
  Scan R42 with old and new scanners.

Question B: Same scanner, different code?
  Scan R41 and R42 with the pinned scanner/config.

Question C: Both changed?
  Do not attribute every difference to either one.
  Require a controlled comparison or mark uncertain.
~~~

### 8.1. Two-Dimensional Matrix

| | Old Scanner | New Scanner |
| --- | --- | --- |
| **Source R41** | A1 | A2 |
| **Source R42** | B1 | B2 |

Compare **A1→A2** to find scanner impact on R41; **B1→B2** on R42. Compare **A1→B1** to see code changes under the old scanner; **A2→B2** under the new scanner. Only infer causality when other configurations and conditions are controlled.

### 8.2. PR Baselines Must Be Bound to the Commit

A quality gate should not use SARIF from **R41** as the final status for PR head **R42** after a force-push. Record source SHA, ruleset/config digest, run ID, and timestamp; missing or stale evidence must transition to **HOLD**, rather than treating an old result as a pass.

## 9. Semgrep: Engine, Ruleset, and Scope Can Change Independently

In a Semgrep upgrade, distinguish at least three components: **CLI/engine version**, **resolved rule contents**, and **effective scan configuration**. A new CLI does not automatically imply a new ruleset; conversely, the same CLI with an updated ruleset can also change many alerts.

### 9.1. Causes of Increased Finding Counts

- Improved **pattern matching/AST parsing** causes a rule to match Java code it previously missed.
- **New rules** are added to the configuration, such as previously absent injection/secret/configuration checks.
- **Taint models** recognize additional sources or sinks through Spring/JDBC wrappers.
- **Default ignore or include behavior** causes more files to be scanned.
- One rule is **split into multiple rule IDs** for finer-grained classification.
- The tool **removes previous suppression/dedup** or changes result attachment locations.

### 9.2. Causes of Decreased Alert Counts

- A rule is **removed or its default profile changes**.
- Parser or engine changes cause a pattern to stop matching; this may be an FP fix or a detector regression.
- Files are excluded due to changes in `.semgrepignore`, `.gitignore`, target path, or file-size threshold.
- The scanner times out or fails to parse on a critical module.
- New severity/filters hide a class of results from the dashboard while the **raw report still contains them**.
- A rule ID rename causes the dashboard to lose the link to the old finding.

**Do not define "improvement" solely by a drop in alert count.** Read the ruleset diff and prove the detector still works on **positive fixtures**.

### 9.3. Local Controlled Comparison Command Example Without Accessing Real Environments

~~~powershell
# Run in an authorized synthetic repository.
# Each run uses a separately pinned executable/venv or container image by the team.
semgrep --version

# Select the exact verified CLI/version and ruleset, scanning only lab source.
semgrep scan `
  --config .\rules\approved-local.yml `
  --metrics=off `
  --json `
  --output .\reports\semgrep-compare.json `
  .\src\main\java

$scanExit = $LASTEXITCODE
Write-Output "Semgrep process exit: $scanExit"
~~~

The command is an **example for versions supporting the flags above**; check `semgrep scan --help` for the actual version. Ensure the rules file and output paths **were created/approved by the lab owner**; this snippet is not a pipeline meant to run verbatim in every repo.

### 9.4. Items to Compare When Semgrep Changes Version

| Check Group | Evidence |
| --- | --- |
| CLI/engine | Executable version, image digest |
| Rules | Config file digest, resolved rule IDs and revision |
| Scope | Required Java files, ignored/skipped paths, exclusions |
| Health | Parser errors, timeouts, exit/report validity |
| Raw results | Rule ID, path, start/end, message, severity, metadata |
| Triage | Source/sink/caller/guard, reviewer disposition |
| Fingerprint | Report identity mapping version and normalized path |

A `results: []` report is only meaningful when the scanner **analyzed all required sources and rule selections**. Do not use it to claim that all injection, authorization, or crypto bugs have been eliminated.

## 10. CodeQL: Upgrading the CLI Differs From Upgrading the Query Pack or Database Extraction

CodeQL has at least the following layers that can change: **CLI version**, **database extraction**, **query pack/suite**, **framework/library models**, and **SARIF emission**. These layers can alter finding counts and detection paths independently.

### 10.1. Why Might a New Query Pack Report More?

A Java security query with improved controller/DAO modeling might find the path:

~~~text
@RequestParam category            [HTTP source]
  -> QueryFilter.of(category)     [custom wrapper]
  -> ReportBuilder.buildSql(...)  [string construction]
  -> JdbcTemplate.query(...)      [SQL sink]
~~~

If R42 code **did not change**, this is a **newly detected pre-existing issue candidate**, not evidence that a developer just introduced a vulnerability. Confirmation requires code review of the real source and sink, sanitizer/validation paths, and reachability in the build.

### 10.2. Why Might a New Query Pack Report Fewer?

- An overly broad query was refined and reduced FPs.
- A rule/query ID was **renamed or deprecated**, and the dashboard mapping has not been updated.
- The query suite changed from full security to a smaller subset.
- Database extraction missed modules due to build tool or dependency changes.
- Query execution/pack resolution errors occurred, yet the report processor still generated an artifact.
- Framework/source models changed, creating a false negative that needs investigation.

### 10.3. Checking Database/Pack Before Using Counts

~~~yaml
# Fictional operational record, not a CodeQL CLI schema.
codeql_run:
  source_commit: R42
  language: java
  cli_version: captured
  database_id: recorded
  extraction_health: verify_required_modules
  query_pack_versions: record_resolved_versions
  selected_query_ids: record_resolved_set
  analysis_errors: record_count_and_impact
  sarif_output: restricted-evidence-reference
  ruleset_equivalence: unknown_until_checked
~~~

Do not run an unverified query suite and compare its report against another query set as a pure measurement of the engine. If a new query pack requires a new CLI, record a **compatibility boundary**, rather than forcing an incompatible run as a "control."

### 10.4. SARIF and Tool Identity

SARIF may include **rule IDs, result locations, partial fingerprints, and code flows** depending on the tool/version. How **fingerprints or rule identities** are displayed also depends on the importing platform. Do not assume `partialFingerprints` is always present, stable across engines, or usable as a sole unique identifier key.

**Good evidence:** preserved original SARIF + source/query manifest + normalization script/version + reviewer mapping. A change in code-flow display is not necessarily a new vulnerability if the source–sink and guard remain the same root cause.

## 11. OWASP ZAP: Active/Passive Rules, Add-Ons, and Authenticated Coverage

DAST differs from SAST because it depends on **the running application, sessions, routes, request state, network, and scan policy**. Upgrading ZAP or its add-ons can increase alert counts, but if the crawler or auth setup changed, not everything can be attributed to scan rules.

### 11.1. Common Causes of Fluctuation

| Change | Symptom | Verification Method |
| --- | --- | --- |
| New passive rule/add-on | Alerts on old responses | Compare rule ID/version and response evidence |
| Active scan policy changed | New issue types are tested | Check approved policy, strength/threshold |
| Spider/AJAX spider handles routes better | More URLs/operations in scope | Compare crawled route coverage |
| Authentication setup fixed | Protected API data instead of login page | Positive auth controls and business fields |
| Test account role changed | More/fewer endpoints visible | Compare identity/role/tenant |
| Session timeout mid-scan | Many 401/302/login HTML responses | Record auth health, do not count as negative tests |
| API schema/import changed | Additional operations discovered | Compare OpenAPI/GraphQL input version |
| WAF/rate limit interfered | 403/429/5xx changes | Check trace IDs, quota, and gateway behavior |
| ZAP report formatter/dedup changed | Alert count changes with similar traffic | Compare raw alert/URI/rule identities |

### 11.2. Auth Matrix Must Be Stable Before Comparing

| Positive/Negative Control | Expectation |
| --- | --- |
| `/lab/me` with user A | Confirms A, correct tenant/role |
| `/lab/me` with user B | Confirms B, valid session |
| B reads object B1 | Business JSON matching B1 data |
| B attempts to read A1 (if authorized to test) | Does not leak private fields of A1 |
| Logout/expired session | Auth behavior works, not used as BOLA proof |

If B cannot read B1 due to an expired session, a 403 response when B reads A1 **does not verify object authorization**. Do not take the alert/response count of a new ZAP run as proof of improved detection if auth/setup failed.

### 11.3. Passive and Active Are Not Equivalent

**Passive scanning** observes traffic generated by the proxy/crawler and applies rules to responses; **active scanning** actively sends requests to probe behaviors and can cause side effects. A passive-only baseline cannot be directly compared to an active scan on alert counts. Active scanning may only be performed with **explicit authorization, a synthetic sandbox, allowed operations, request quotas, and stop conditions**.

### 11.4. DAST Coverage Metrics Must Be Read Alongside Alert Counts

~~~text
Old ZAP run:
  authenticated business endpoints reached: 15
  eligible routes in approved scope:        30
  alerts:                                    6

New ZAP run:
  authenticated business endpoints reached: 28
  eligible routes in approved scope:        30
  alerts:                                   14

Question:
  Are 8 more alerts new vulnerabilities?

Answer:
  Not enough information. Coverage rose substantially.
  Compare route/rule/identity/evidence per finding.
~~~

Numbers are **fictional**; do not treat `15/30` or `28/30` as full coverage if complex operations, permissions, GraphQL fields, or WebSocket messages are not counted.

## 12. An "Alert Spike" That Was Actually the Crawler Logging In Successfully

Suppose the old ZAP version only scanned the public homepage due to a test login error, and most protected routes returned login HTML. After upgrading add-ons and fixing auth config, the new version crawls the **orders**, **billing**, and **account** APIs.

### 12.1. What Is True?

- The new scanner may have **better runtime coverage**.
- New findings may be **long-standing issues** that were previously unobserved.
- The old baseline should be marked **incomplete authenticated coverage** and is no longer suitable for estimating the whole app.
- New findings should be triaged by **policy and business impact**, not bulk-dismissed.

### 12.2. What Is Wrong?

- Concluding "this week's release introduced 8 new vulnerabilities" when the deployed image did not change.
- Marking "8 false positives from upgrade" without reading the responses.
- Resetting the baseline to turn all alerts into "old issues" with no owner/SLA.
- Passing CI because the old baseline had fewer alerts.

### 12.3. Properly Verifying an Alert

~~~text
Observation:
  A ZAP rule reports sensitive response information.

Required context:
  correct staging image IMG-R42
  valid synthetic identity + role
  allowed endpoint and operation
  business JSON rather than login page
  response fields actually sensitive under policy
  cache and gateway behavior understood
  redacted evidence + owner

Disposition:
  TP / FP / NEEDS_VERIFICATION with rationale.
~~~

**Do not automatically call a warning "successfully exploited"** without a verified violation of a security property. Separate **rule observation** from **runtime exploit proof**, especially for authorization, CSRF, XSS, and SQL injection.

## 13. Finding Identity: Why Can Rule IDs and Fingerprints Change?

A scanner report may contain **rule ID, file path, line/column, message, fingerprint, and metadata**. However, these attributes can change during a version upgrade while **the code root cause stays the same**.

### 13.1. Identity Change Example

~~~text
Before:
  Rule: java.lang.security.audit.sql-string-concatenation
  File: orders-api/src/main/java/lab/OrdersController.java
  Line: 41
  Fingerprint: OLD-74F (synthetic)

After:
  Rule: java.spring.security.sql-injection
  File: orders-api/src/main/java/lab/OrdersController.java
  Line: 44
  Fingerprint: NEW-893 (synthetic)

Reviewed source:
  Same HTTP category -> SQL construction -> JDBC sink.
  No source revision change.
~~~

If the dashboard matches only on `ruleId+line+fingerprint`, it may report **one old finding disappeared** and **one new finding appeared**. Reviewing to link equivalence does not prove the SQL issue was fixed; it only repairs the **identity link** between two observations.

### 13.2. Multi-Dimensional Identity Keys

| Component | Benefit | Limitation |
| --- | --- | --- |
| Rule/query ID | Identifies which detector reported it | Can be renamed/split/merged |
| Repository + relative path | Identifies the component | Files can be moved/renamed |
| Source commit | Locks content | Does not map automatically across revisions |
| Line/column | Helps open the code | Easily shifts when imports are added |
| Source and sink | Identifies the security path | One detector may miss a taint path |
| HTTP operation/actor/tenant | DAST context | Auth/role/route may change |
| Fingerprint | Useful for automation | Algorithm/inputs can change |
| Canonical root-cause ID | Remediation governance | Requires review and rule mapping |

**No single key is always right.** If two findings look similar but exist in **two different tenants/services**, do not merge them automatically; if one fix in a shared helper resolves both paths, still keep **affected operations** so regression testing checks thoroughly.

## 14. Multi-Layer Before–After Comparison

Use a workflow with automated **candidate matching**, followed by reviewer confirmation for high-risk or uncertain cases. Do not use fuzzy matching algorithms as the sole basis to delete/suppress findings.

### 14.1. Recommended Order

~~~mermaid
flowchart TD
  A["Load before/after reports + manifests"] --> B{"Are both scans valid?"}
  B -->|No| X["HOLD; fix health/coverage before comparing"]
  B -->|Yes| C["Normalize paths, source and rule metadata"]
  C --> D["Exact identity matches"]
  D --> E["Map reviewed rule ID renames"]
  E --> F["Compare root-cause/source-sink or endpoint evidence"]
  F --> G{"Sufficient confidence?"}
  G -->|No| H["Human review; retain both observations"]
  G -->|Yes| I["Record canonical link and reasoning"]
  H --> J["Classify remaining new/vanished results"]
  I --> J
  J --> K["Triage security impact and baseline decision"]
~~~

### 14.2. Pseudocode for Verified Correlation

~~~text
for each old_observation:
    compare with new observations on same approved source/image
    if stable exact fingerprint and rule identity:
        label POSSIBLE_STABLE
    else if reviewed rule-ID mapping and same root-cause path:
        label REIDENTIFIED
    else:
        label UNMATCHED_OLD

for each remaining new_observation:
    label UNMATCHED_NEW

for each ambiguous or high-impact mapping:
    require independent review
    keep both original evidence references

do not auto-close unmatched old as FIXED
do not auto-accept unmatched new as LEGACY
~~~

This is **process pseudocode**, not a script to import SARIF directly. Fingerprint formats and semantics vary across tools/report versions; one should not assert that a specific field always exists in every SARIF or ZAP report.

### 14.3. Three Difficult Cases

**Rule split:** one old query becomes two new queries. One old observation may map to two new observations; verify whether they are **two distinct sinks/affected paths** or the same root cause.

**Rule merge:** two old alerts merge into one new rule. Check whether **an affected asset** was lost, rather than simply taking the smaller new count.

**File move/refactor:** relative path and line change even though behavior does not. Rely on **source method/call path, commit diff, and review**; do not rely solely on path similarity.

## 15. Keeping a Change Ledger Instead of a Single Total Delta

A **delta ledger** should contain records per observation or canonical finding with cause and owner.

### 15.1. Ledger Example

| Record | Old | New | Delta Category | Reviewer Action |
| --- | --- | --- | --- | --- |
| `OBS-001` | Rule A, path P | Rule B, path P | REIDENTIFIED | Map ID, keep canonical |
| `OBS-002` | None | New query, path Q | NEWLY_DETECTED | Review source/sink |
| `OBS-003` | Rule A, path R | None | MISSING_PATH | HOLD, restore scan |
| `OBS-004` | Two rules on same sink | One normalized result | DEDUP_CHANGED | Verify affected paths |
| `OBS-005` | Alert on static string | Gone | RULE_TIGHTENED | Check FP and negative fixture |
| `OBS-006` | Order API not crawled | Alert on authenticated route | COVERAGE_GAINED | Triage new exposed behavior |

### 15.2. Fictional JSON Record

~~~json
{
  "changeId": "UPG-LAB-002",
  "oldObservation": "OBS-001-A",
  "newObservation": "OBS-001-B",
  "category": "REIDENTIFIED",
  "reason": "rule identifier changed; same source-to-sink path",
  "canonicalFinding": "SEC-ORDERS-017",
  "sourceRevision": "R42",
  "confidence": "reviewed",
  "reviewer": "assigned-appsec-lab",
  "evidenceRefs": ["old-report-id", "new-report-id"]
}
~~~

Keep **raw report IDs**, and do not paste secrets or full source into the ledger. A reviewed decision may still need to be reopened if **library source models, business context, or target environment** change.

### 15.3. Operational Taxonomy

| Label | Meaning | Baseline Impact |
| --- | --- | --- |
| **UNCHANGED** | Same root cause and equivalent observation | Carry forward with proof |
| **REIDENTIFIED** | Rule/fingerprint/path identifier changed | Migrate ID with linkage |
| **NEWLY_DETECTED** | R42 already had the code, but old detector missed it | Triage and assign owner/SLA |
| **NEW_CODE_REGRESSION** | Only when source revision actually changed | Handle under new-code gate |
| **COVERAGE_GAINED** | Newly analyzed existing route/file | Triage, do not call code regression |
| **COVERAGE_LOST** | Required path skipped | HOLD scan health |
| **RULE_REMOVED** | Detector no longer in policy | Verify policy and finding continuity |
| **RULE_TIGHTENED** | Detector reduced noise | Test with positive/negative fixtures |
| **DUPLICATE_CHANGED** | Mapping/grouping changed | Review canonical links |
| **INCONCLUSIVE** | Cause not yet determined | Keep owner, do not auto-close |

## 16. SARIF/JSON Import and the Impact of the Report Processor

Upgrading a scanner does not necessarily change the real alert count; **changing the import logic** can also raise the dashboard count. SARIF can contain multiple runs, rules, and results, while JSON from another scanner has its own schema. The **report processor** is responsible for normalizing IDs, severities, paths, and duplicates, so it must be versioned as a pipeline component.

### 16.1. Common Distortion Patterns

- A SARIF file containing multiple **runs** is imported twice.
- Multiple tools push into one project, but dedup logic does not recognize the same root cause.
- The processor changes **path normalization** from absolute to relative, altering fingerprints.
- Severity mapping changes, and the dashboard defaults to filtering only **high/critical**, making metrics drop.
- A rule ID rename causes the tool to auto-create a new issue even though the old issue was already handled by a reviewer.
- The processor forgets to record **source commit**, attaching old results to a new PR head.
- A report is truncated, yet the processor still emits "success" if the JSON is syntactically valid.

### 16.2. Checking Report Validity

~~~text
VALID_REPORT requires:
  file readable and schema/format supported
  correct tool/run provenance
  correct source revision and target scope
  complete required rules and modules
  no unresolved errors affecting required analysis
  import/dedup version recorded

VALID_REPORT does NOT automatically mean:
  zero vulnerabilities
  every vulnerability is confirmed
  dashboard count is comparable with old run
~~~

### 16.3. Protecting Integrity and Provenance

Store the **hash of the original raw report**, **hash of the normalized report**, config/dedup version, and correlation review results. If reports contain source snippets, credentials, or HTTP sessions, use a **per-project artifact store, encryption, access control, and redaction when sharing**. Do not lose raw evidence needed for audits or incident holds just to keep a dashboard stable.

## 17. When Does a Baseline Need to Be Migrated?

**Baseline migration** means shifting the comparison point so the new tool/version can continue tracking **known issues** without turning every identity change into a "new code vulnerability" or turning unfixed findings into "resolved." It is a **controlled change**, not deleting old reports and writing a clean slate.

### 17.1. Three Strategies

| Strategy | Suitable When | Risk |
| --- | --- | --- |
| **Keep old baseline, run new scanner in shadow** | Investigating delta, insufficient mapping | Extra cost, but safe for review |
| **Migrate canonical mapping** | Identity changes reviewed, scan healthy | Wrong mapping can hide issues or create duplicates |
| **Full rebaseline on new version** | Major engine/ruleset change with migration plan | "Grandfathers" risk if lacking triage/owner/SLA |

**Rebaselining does not equal risk acceptance.** Every confirmed unfixed finding must retain its **ticket, owner, risk classification, and deadline/exception** even if labeled pre-existing in a new-code gate.

### 17.2. Recommended Migration Sequence

1. Lock the **old report and source commit**; do not edit the original to clean up counts.
2. Run the new scanner in **shadow mode** on the same input, recording health/scope.
3. Compare **rule/query pack changes**, configuration, coverage, and report processor.
4. Match stable observations and **review mappings** for changed IDs/fingerprints.
5. Triage **unmatched new** by severity/impact; do not ignore because "upgrade-only."
6. Investigate **unmatched old**: code fixed or detector lost? Required gaps → HOLD.
7. Only after mapping/triage is sufficient, choose **cutover** and publish a versioned new baseline.
8. Record a **migration ledger** and link old/new artifact IDs to canonical issues.
9. Test negative gate cases before using the new baseline for PRs.
10. Monitor for a period post-cutover, with rollback/hold if detector regressions appear.

### 17.3. Baseline Migration Record Template

~~~yaml
# Pseudocode record, not a scanner API.
baseline_migration:
  id: BLM-LAB-R42
  source_revision: R42
  old_run: SCAN-A
  new_run: SCAN-B
  old_engine: E-old
  new_engine: E-new
  old_ruleset: P-old
  new_ruleset: P-new
  old_result_count: 84
  new_result_count: 103
  initial_exact_matches: 68
  reviewed_reidentifications: 6
  remaining_old_only: 10
  remaining_new_only: 29
  required_coverage_regressions: 6
  status: HOLD_PENDING_COVERAGE_REPAIR
  owner: appsec-scanner-owner
  approver: security-platform-owner
  audit: retain_old_and_new_artifact_ids
~~~

From these fictional numbers, it is **not eligible for cutover** because 6 observations are missing due to coverage/health. Once resolved, **re-run** and update with new counts rather than keeping 103 as though future runs are guaranteed unchanged.

## 18. Separating "Existing Debt" and "Newly Detected Pre-Existing" in the Issue Tracker

Issue trackers may classify findings by the time they were **detected**. After an upgrade, a pre-existing bug that the old detector did not recognize will generate a ticket today. That is a **newly detected pre-existing issue**, and cannot be attributed as **introduced by today's developer** if the code did not change.

### 18.1. Four Different Timestamps

| Milestone | Example | Meaning |
| --- | --- | --- |
| **First code present** | R38 | Which revision the issue first appeared in source, if provable |
| **First detected** | Run B on R42 | First time the scanner reported it |
| **First confirmed** | Reviewer after Run B | First time evidence was sufficient to verify |
| **First remediation** | Fix commit R43 | When the issue started being remediated |

Do not automatically fill `introduced_revision=R38` just because code looks old; **git history, review, or provenance** is required. If uncertain, use `UNKNOWN` with an assigned owner to verify.

### 18.2. Reasonable Prioritization

For an issue newly detected by the scanner on R42 that has long existed in code:

- **Do not penalize the current PR author** if their diff did not create that bug.
- **Do not waive responsibility to fix** merely because it is legacy.
- Assess **asset impact and reachability**; high-impact confirmed issues may need to block release per policy.
- Attach an **owner/SLA and ticket** even if it is not on changed lines.
- If risk is accepted, use **authorized approval, scope, compensating controls, and expiry**.

### 18.3. Proper Backlog Decision Flow

~~~text
Run B newly reports finding F.
  |
  +-- Code introduced on current PR? -> treat as new-code candidate.
  |
  +-- Code already present before PR? -> newly detected legacy candidate.
  |
  +-- Scanner changed identity of old F? -> reidentified, carry owner/history.
  |
  '-- Cannot tell? -> needs provenance review, not auto-accepted.
~~~

All branches must verify **security properties and impact**; "old/new" origin affects prioritization workflow, **not whether a bug is real**.

## 19. CI Quality Gate: Scan Health and Finding Policy Are Two Separate Axes

A gate based on `total_findings < 90` would block every PR after upgrading the scanner from 84 to 103, even if the code did not change. Raising the threshold to 120 could **let critical new bugs slip through**. Using total alert count directly as a gate is brittle, hard to explain, and easy to game.

### 19.1. Four Independent Checks

| Axis | Question | When Not Met |
| --- | --- | --- |
| **Execution health** | Did scanner/report/queries run validly? | HOLD/FAIL |
| **Coverage health** | Were required modules/rules/routes and auth checked? | HOLD |
| **Finding policy** | Are there confirmed blocking or unreviewed high-impact issues? | FAIL/HOLD |
| **Baseline identity** | Correct commit/pack/config and approved migration? | HOLD/STALE |

In the example, even if **103 alerts contained many FPs**, Run B is still **HOLD** because required coverage was lost. Conversely, if the scanner is healthy and detects **one confirmed critical issue**, the gate must handle it under policy rather than excusing it as "just one more alert."

### 19.2. Quality Gate Pseudocode

~~~yaml
# Operational pseudocode; not GitHub/GitLab CI syntax.
security_gate:
  input:
    source_commit: exact_pr_head
    expected_modules: approved_manifest
    scanner_versions: pinned_approved_versions
    rulesets: approved_resolved_digests
  validate:
    require_scan_execution_healthy: true
    require_required_scope: true
    require_valid_report_schema: true
    require_baseline_version_approved: true
    require_no_stale_results: true
  findings:
    block_confirmed_unapproved_blockers: true
    hold_unreviewed_high_impact: true
    allow_reviewed_false_positive: true
    require_valid_exception_if_applicable: true
  on_missing_or_unknown: HOLD
  decisions:
    PASSED: all_required_conditions_true
    HOLD: incomplete_evidence_or_required_review
    FAILED: unapproved_blocking_security_issue
~~~

When a CI platform does not directly support these conditions, a **trusted evaluator** must verify reports and gate policy. Do not allow PRs under review to modify the evaluator, ruleset, or required status checks without approval.

### 19.3. Two Common Anti-Patterns

**Fail-open on upgrade:** an incompatible scanner/query pack causes a nonzero job exit, but `continue-on-error` or fallback reports 0 alerts → green PR. It must report **SCAN_FAILURE**, not PASS.

**Reset all as accepted:** switching the baseline and marking all 35 "new" observations as accepted legacy to make metrics look clean. Each finding needs **triage, correlation, and a decision/owner**; baseline migration does not automatically grant risk approvals.

## 20. Staged Rollout via Canary, Shadow, and Conditional Cutover

Upgrading a scanner org-wide in a single shot can cause **CI queue overload, thousands of duplicate tickets, baseline drift, and release disruption**. Use a phased rollout with explicit exit criteria.

### 20.1. Recommended Phases

1. **Preflight:** finalize compatibility, licenses/features, rule/query packs, scope, and approved binary download sources.
2. **Local fixture tests:** run vulnerable/benign/negative samples to ensure the detector does not miss required cases.
3. **Canary:** pick a synthetic Java repo or representative service and compare A/B on the same commit.
4. **Shadow CI:** run the new scanner without replacing the old required check; record mappings, triage, and run costs.
5. **Review:** verify missing paths, new high-impact findings, FP patterns, and compatibility.
6. **Cutover:** once approved, pin scanner/ruleset and baseline migration; enable the new required check.
7. **Post-cutover:** monitor scan health, false-negative fixtures, latency, and backlog; roll back/hold on regressions.

### 20.2. Role of Shadow Mode

**Shadow mode** lets the team inspect deltas without abruptly changing the gate; however, **it does not mean ignoring serious findings newly exposed**. If a shadow scan detects a high-risk issue, it must be **triaged and escalated** under current policy even though the scanner is not yet a required CI job.

### 20.3. Cutover Eligibility Conditions

- Required source modules/DAST routes were analyzed **no worse than the old baseline**, or coverage exceptions were approved with compensating checks.
- No **parser/query/authorization setup failures** break required checks.
- Rule changes and fingerprint mappings have **reviewer evidence**.
- Confirmed high-risk newly detected findings have **owners, remediation, or valid exceptions**.
- Baseline migration and report processor were verified with **negative cases**.
- CI pins source revision and engine/ruleset, without using stale results.
- A **rollback/incident runbook** and cutover owner exist.

A canary with **0 findings** that skips a controller does not meet the criteria. A canary with more findings whose scan is healthy and triaged can be better for decision-making.

## 21. Handling False Positives and Detector Regressions After an Upgrade

A new rule may report too broadly, yet it can also uncover issues old rules missed. To know which, build a **test corpus** with ground truth at the code level and, where authorized, runtime behavior.

### 21.1. Positive, Negative, and Ambiguous Fixtures

~~~java
// POSITIVE FIXTURE: do not deploy outside an isolated lab repository.
String sql = "SELECT id FROM lab_orders WHERE category = '" + requestCategory + "'";
jdbcTemplate.query(sql, mapper);

// NEGATIVE FIXTURE: SQL value is bound.
jdbcTemplate.query(
    "SELECT id FROM lab_orders WHERE category = ?",
    mapper,
    requestCategory
);

// AMBIGUOUS FIXTURE: must inspect wrapper before triaging.
SqlRequest plan = customQueryBuilder.fromCategory(requestCategory);
queryGateway.execute(plan);
~~~

The **positive** snippet above illustrates unsafe SQL construction if `requestCategory` is actually untrusted; **negative** illustrates SQL value binding; the **ambiguous** wrapper cannot automatically be labeled TP or FP. With a pattern rule lacking dataflow, the positive fixture might be missed if concatenation occurs in an intermediate variable.

### 21.2. Test Matrix by Engine and Ruleset

| Fixture | Old Scanner | New Scanner | Interpretation |
| --- | --- | --- | --- |
| SQL concat from HTTP | Match | Match | Detection preserved |
| SQL concat via wrapper | No match | Match | Candidate improved dataflow |
| Two constants concatenated | Match | No match | Candidate reduced FP |
| SQL bound parameter | No match | Match | Possible regression/FP; review rule |
| Required Spring controller | Parsed | Skipped | **Coverage regression**, do not use new scan as baseline |

These are **illustrative expectations**, not a claim that all engines/rules behave this way. Actual results must be saved from the runner and checked against AST/dataflow models and metadata.

### 21.3. Precision, Recall, and Measurement Limits

- **False positive** is an alert whose hypothesis is refuted by verified ground truth.
- **False negative** is a real issue within the target capability/conditions that the detector **fails to detect**.
- **Needs verification** lacks sufficient ground truth; do not assign FP or TP automatically.

If a team only reviews alerts emitted by the scanner, it struggles to measure **false negatives**. A **positive fixture suite, manual review samples, known-source patterns**, and other authorized checks are needed; do not claim 100% recall from a 0-alert report.

### 21.4. How to Respond When New FPs Spike

1. Group by **rule ID, code context, and root cause**, do not suppress by count.
2. Sample across **diverse modules and paths** for reviewer verification.
3. Keep high-impact alerts intact until evidence refutes them.
4. Tune **specific rules/configs** with review, rather than enabling broad ignores.
5. Re-test positive/negative fixtures after tuning.
6. Pin the new ruleset and record change reason and audit before switching to the main gate.

## 22. Investigating Disappeared Alerts: Never Automatically Call Them "Fixed"

Among the 10 unmatched old-only observations in the case study, **6 observations disappeared due to coverage/scan-health regressions**, and 4 may be due to less noisy rules. The two groups require different handling.

### 22.1. Checklist for Every Old-Only Observation

| Question | If the Answer Is Unclear |
| --- | --- |
| Did the source code change? | Check exact R42 and working tree |
| Is the file/method still in target? | Check inventory/exclusions |
| Was the rule ID renamed/retired? | Read resolved rule/query list |
| Did the sink/taint model change? | Review path and model |
| Did a parser/extraction error occur? | Fix scanner health |
| Was the detector suppressed in baseline? | Check suppression config and reviewer |
| Did the report processor filter severity? | Compare raw vs displayed results |
| Does the old finding have an owner/exception? | Preserve canonical lifecycle |

### 22.2. Three Different Types of "Disappeared"

**Disappeared because fixed:** can only be claimed when **source/build changed**, the fix is verified, and scanner/tests re-ran under valid conditions. In a **frozen R42** comparison, a disappearance does not prove the code was fixed.

**Disappeared because detector improved:** a previously noisy query was refined, with FP/negative fixture evidence. Disposition for that specific observation can be updated without losing history.

**Disappeared because not scanned:** path was ignored, timed out, or query failed. **HOLD**, restore coverage, and re-run. This is not a security improvement.

### 22.3. A Small Incident Can Be Masked by Green Charts

If a new rule fails to parse **SecurityConfiguration.java** and the dashboard shows 3 fewer alerts, people might think security debt dropped. In reality, critical **authentication/authorization config** may have been skipped. Triage must prioritize **loss of required coverage** even when other counts look better.

## 23. Protecting the Upgrade Supply Chain

Upgrading a scanner changes a **tool running in CI**, which often has access to read source, environment variables, and upload reports. Therefore, beyond detection quality, evaluate **binary/container sources, network permissions, dependencies, plugins/add-ons, and credentials**.

### 23.1. Pre-Upgrade Controls

- Choose packages/images from an **approved distribution** and verify checksums/signatures per policy.
- Pin **CLI/container digests**; do not use floating `latest` tags for required gates.
- Pin or record **resolved rule/query pack/add-on versions**.
- Check **compatibility** with runtime/JDK/OS and used licenses/features.
- Do not expand secret-reading or network permissions merely because a new scanner requires a different setup.
- Separate **untrusted PR sources** from publishers authorized to upload/sign evidence.
- Verify the scanner does not exfiltrate **source snippets, SARIF/HTTP captures, or credentials** to an unapproved provider.
- Maintain a rollback image/version and a report on **feature/default changes**.

### 23.2. Risks From Plugins/Add-Ons

ZAP add-ons, CodeQL query packs, or Semgrep rules run in workflows need governance over **source, version, review, and updates**. A new add-on may change scan policy/crawl behavior or exceed request quotas; a new ruleset may generate metadata containing sensitive source snippets. Do not treat "the main scanner is trusted" as a reason to trust every extension automatically.

### 23.3. Do Not Use Rollback to Erase Findings

If a new scanner finds a previously missed confirmed risk, rolling back the engine due to performance/compatibility does not make the risk vanish. Keep the ticket and remediation, using a **manual/alternative detector** when needed while resolving the scanner issue.

## 24. Rollback, Hold, and Change Management

Rollback must be based on **health/coverage, compatibility, or operations**, not merely because the dashboard reports more findings. Some situations require rolling back the new tool, while others require keeping the tool and **blocking the release to handle newly detected risk**.

### 24.1. Decision Table

| Post-Upgrade Situation | Preferred Decision |
| --- | --- |
| New scanner crashes on a required Java module | HOLD; fix config/roll back detector, do not fake PASS |
| New rules find a confirmed high-impact issue | Create remediation/escalation; do not roll back to hide the issue |
| 100 alerts due to fingerprint change, same paths | Migrate identity with review; do not create 100 new tickets |
| Runner latency exceeds CI budget | Optimize, canary, scale, or temporarily keep old required gate; report risk |
| ZAP auth setup broken | Stop/restore DAST setup, do not call 0 authenticated alerts a pass |
| Rule pack produces mass FPs | Tune rules with positive/negative fixtures; keep high-risk observations |
| Need to roll new engine to a subset of repos | Track per-project rollout status and gate owner |

### 24.2. Rollback Record Template

~~~yaml
upgrade_rollback:
  change_id: SCANNER-UPG-LAB-042
  source_revision: R42
  reason: required_java_module_not_analyzed_after_upgrade
  affected_gate: sast-required
  action: revert_scanner_engine_to_last_verified_version
  current_findings:
    preserve_all_newly_detected_high_impact_issues: true
    do_not_auto_close_during_rollback: true
  approval:
    scanner_owner: assigned
    security_owner: assigned
  recovery:
    required_coverage: must_be_verified
    re_run_source_revision: R42
    follow_up_on_new_detector: scheduled_change_review
~~~

These fields are a **governance template**, not executable YAML for a CI provider. If the old scanner also has a known coverage gap, rollback is only a **partial recovery** measure; the risk owner should consider compensating checks rather than treating it as a complete solution.

### 24.3. When Must an Incident Be Opened?

If a scanner upgrade causes **exposure of data/access, out-of-scope active DAST, customer impact, or loss of control over access credentials**, halt the affected activity and invoke the organization's **incident response**. If it is only an increase in FP count, use change management/triage rather than defaulting to a security incident.

## 25. Post-Upgrade Dashboard: What Should Be Tracked?

The dashboard can still show **raw alerts**, but it should add metrics that explain why deltas occurred, scanner quality, and triage outcomes.

### 25.1. Key Metrics

| Metric | Correct Meaning | Must Not Be Interpreted As |
| --- | --- | --- |
| Raw observations old/new | Output size per configuration | Independent vulnerability count |
| **Canonical findings** | Linked root causes | All are confirmed |
| **Newly detected after upgrade** | Detector newly flagged existing code | Code just introduced the bug |
| **Rule identity migrations** | Results whose ID/fingerprint changed | Old and new vulnerabilities are different |
| **Required coverage ratio** | Required files/rules/routes analyzed | Whole app is secure if =100% |
| **Scan execution failure rate** | Share of invalid runs | A finding severity |
| **Auth success in DAST** | Test identities reached business handlers | All authorization was tested |
| **FP rate on reviewed subset** | FPs in reviewed sample | Repo-wide precision/recall if sample is biased |
| **Time to triage** | How long to reach a disposition | Time to remediate vulnerability |
| **Baseline migration backlog** | Unmatched observations with pending owners | Count of real new issues |
| **Newly confirmed high impact** | Newly detected and verified issues | All remaining risk |
| **CI latency/timeout** | Operational cost of upgrade | Security quality |

### 25.2. Metrics Table Illustration

~~~text
Source: R42 (frozen)
Old raw observations:                    84
New raw observations:                   103
Initial matched identities:              68
Reviewed renamed/fingerprint mappings:   6
Canonical unchanged after mapping:      74
Old-only remaining:                     10
New-only remaining:                     29
Coverage/health-related old-only:         6
New-rule and new-engine candidates:      20
Other new-only (coverage/dedup):          9

Decision:
  HOLD baseline migration until coverage losses repaired.
  Triage 20 newly detected candidates.
  Do not infer net vulnerability count from +19 alerts.
~~~

This is a **consistent fictional dataset**, not a substitute for real evidence. If multiple rules/paths change simultaneously during a measurement period, a single "coverage percentage" can hide missing critical files; use a **per-module checklist**.

### 25.3. Avoid KPIs That Create Perverse Incentives

- A KPI to "reduce alerts by 30%" can incentivize reckless suppression or exclusions.
- A KPI for "0 new findings" can reward not enabling new rules.
- A KPI for "all runs successful" can mask `continue-on-error`.
- A KPI to "increase detections by 50%" can reward duplicates and FPs.
- A KPI for "100% triaged" can be gamed by auto-closing without reviewing evidence.

Prioritize **confirmed issues remediated**, **valid coverage**, **time to triage**, and **exception governance**, rather than polishing raw counts.

## 26. Communicating With Developers, AppSec, Release Managers, and Leadership

A scanner upgrade can raise concerns when PRs are blocked or dashboards turn red. Reporting should **state accurately what is known, what is unknown, and concrete next actions**, without claiming vulnerabilities jumped by 19 or calling it a "false alarm" without evidence.

### 26.1. Technical Report for AppSec

~~~text
Change: Scanner upgrade evaluation on frozen R42.
Old/new raw observations: 84 / 103.
Identity continuity: 68 exact + 6 reviewed remaps.
Remaining delta: 29 new-only, 10 old-only.
New-only: 11 from new rules, 9 engine candidates,
          7 gained coverage, 2 report dedup artifacts.
Old-only: 4 rule changes, 3 lost paths, 3 parser/timeouts.
Critical blocker: 6 observations missing due to scan health.
Action: restore coverage, rerun; triage new source-level candidates.
Current decision: HOLD baseline cutover.
~~~

### 26.2. Brief Report for the Release Manager

> The new scan emitted 19 additional raw alerts on the same source revision, but there is currently no basis to say the application just introduced 19 new vulnerabilities. The team identified a **loss of scan scope**, so the new baseline **is not yet eligible to become the required gate**. The old verified scanner continues serving the release flow under current policy; new high-impact detections are being triaged separately by AppSec. Once coverage is restored and mappings are verified, the team will propose an approved cutover or rollback.

### 26.3. Do Not Hide Risk Because Rollout Is in Shadow Mode

If among the 20 candidates there is a **confirmed issue affecting customer data or tenant isolation**, report it to the proper owner and handle it under the risk process. "We are only testing the scanner" is not a reason to ignore a verified vulnerability.

### 26.4. Information Not to Share Publicly

Do not post raw SARIF containing source code/private paths, authenticated HARs, API tokens, or internal URLs to broad channels merely to explain a delta. Use a **redacted summary** and link to an evidence store with appropriate ACLs, retention, and audit logging.

## 27. Scanner Upgrade Runbook From Preparation to Post-Cutover

### 27.1. Preflight

1. Assign **change owner, security reviewer, release owner**, and rollout scope.
2. Lock versions/compatibility of **engine, rules/query packs, add-ons**.
3. Verify package/image sources, pin digests, and check credential permissions.
4. Define **frozen source revisions** and approved DAST targets.
5. Inventory **required files/languages/modules/routes/identities**.
6. Archive the baseline old report, config, ruleset IDs, and hashes.
7. Prepare **test fixtures**: positive, negative, custom wrappers, and known FPs.
8. Define rollback/hold criteria and backlog triage deadlines.

### 27.2. Controlled Comparison

1. Run A (old) and B (new) on the same source/build.
2. Check output validity, scanner errors, and skip diagnostics.
3. Compare **effective scope** against the inventory, not just file counts.
4. Analyze rule/query IDs, resolved pack versions, and default config diffs.
5. Correlate exact identities, reviewed ID renames, and source–sink paths.
6. Classify remaining new-only/old-only; build the delta ledger.
7. Review FP/TP candidates and severity changes against code/policy.
8. Check for **coverage regressions, stale results, or auth failures**.

### 27.3. Decision and Rollout

1. **HOLD** if required coverage or execution fails.
2. **Triage** newly detected high-impact issues; do not bulk-suppress.
3. Decide baseline migration based on canonical findings, with reviewer sign-off.
4. Run canary and shadow CI, measuring scan health, performance, and stability.
5. Test negative gate cases: scanner failure, missing module, expired session, stale SHA.
6. Security/platform owner approves cutover or rollback per policy.
7. Save the change record, report digests, reviewed mappings, and owners.
8. Monitor post-cutover and reopen if findings/coverage drift abnormally.

### 27.4. Responsibility Matrix

| Task | Dev Team | AppSec | CI/Platform | Release/Risk Owner |
| --- | --- | --- | --- | --- |
| Freeze source revision | R | C | C | I |
| Pin engine/rule pack | C | A/C | R | I |
| Scan health and coverage | C | A | R | I |
| Correlation/FP review | C | A/R | C | I |
| Remediate new findings | R/A | C | I | C |
| Baseline migration approval | C | A | R | I |
| CI cutover/rollback | I | C | R | A per org |
| Release risk exception | C | C | I | A per policy |

R = Responsible; A = Accountable; C = Consulted; I = Informed. This is an **illustrative RACI**; a company may assign authority differently. Do not allow the person modifying the CI gate of their own PR to self-approve every exception or hide scanner errors.

## 28. Main Lab Exercise: Investigating the 84 → 103 Delta

### 28.1. Input Dataset

The lab owner simulates two report sets:

~~~yaml
# LEARNING DATASET, not actual Semgrep/CodeQL output.
upgrade_case:
  project: orders-billing-lab
  source_revision: R42
  old_run:
    scanner_label: E-old+P-old
    raw_observations: 84
  new_run:
    scanner_label: E-new+P-new
    raw_observations: 103
  preliminary_comparison:
    exact_matches: 68
    old_only: 16
    new_only: 35
  reviewer_correlation:
    reidentified_pairs: 6
    old_only_after_mapping: 10
    new_only_after_mapping: 29
  known_causes_after_review:
    new_rules: 11
    engine_improvements: 9
    gained_source_coverage: 7
    dedup_artifacts: 2
    retired_or_tightened_rules: 4
    lost_required_paths: 3
    parser_or_timeout_loss: 3
~~~

This is **fictional ground truth for an analytical exercise**, not an executed scan result. Learners do not need to synthesize 103 findings themselves; this can be completed on paper or in an authorized internal spreadsheet, provided no claim is made that a scanner was actually run.

### 28.2. Task A — Verify Arithmetic and Define Denominators

Compute:

1. Old observations from exact matches and old-only.
2. New observations from exact matches and new-only.
3. Net delta from the two sets.
4. Number of **canonical stable matches** after reviewing 6 identity pairs.
5. Remaining unmatched old/new.
6. Total cause groups requiring triage and count requiring scan-health repair.

**Check hint:** 68+16=84, 68+35=103; after linking 6 pairs, stable=74, old-only=10, new-only=29. **You cannot yet compute the true number of new vulnerabilities** because TP/FP results still require review.

### 28.3. Task B — Design the A/B Comparison Manifest

Fill in the fields:

| Field | Run A | Run B | Requirement |
| --- | --- | --- | --- |
| Source commit | R42 | R42 | Must match |
| Scanner engine | E-old | E-new | Record actual version |
| Ruleset/query pack | P-old | P-new | Record resolved IDs/digest |
| Scan scope | C-old | C-new | Compare every required file |
| DAST image | IMG-R42 | IMG-R42 | Only when DAST is executed |
| Identity fixture | Synthetic actor A/B | Synthetic actor A/B | Keep roles/tenants accurate |
| Report schema/processor | Record version | Record version | Needed to understand fingerprints |
| Scan health | Must be verified | Must be verified | Never assume PASS |

If source/image differs, separate **code change** from **upgrade effect**. If the rule pack is incompatible with the old engine, mark **NOT_COMPARABLE**, rather than forcing a broken combination.

### 28.4. Task C — Find Missing Required Coverage

Among the 10 old-only observations, **3 paths were lost due to exclusions** and **3 paths were lost due to parser/timeouts**. Learners must:

- Specifically list affected required modules/files.
- Propose checks of **ignore config, Java parsing, extraction logs, and runner constraints**.
- Explain why the 6 disappeared observations **are not 6 fixes**.
- Decide to **HOLD** cutover until restored and re-run.
- Assign a CI/platform owner and policy deadline, without changing default excludes to hide warnings.

**Passing criteria:** specifically describes the cause of lost detection/coverage and verification checks for the fix, rather than just saying "re-scan to be sure."

### 28.5. Task D — Match the 6 Identity-Changed Pairs

The lab owner provides pairs with **old rule ID, new rule ID, file/method, source–sink, and code snapshot**. Learners must:

1. Match exact candidates by stable identity.
2. Check rule rename mappings and source context.
3. Verify the 6 pairs do not represent two distinct root causes.
4. Link canonical issues, preserving both old/new evidence references.
5. Record confidence, reviewer, and correlation rationale.

**Passing criteria:** the 6 pairs are migrated with an audit trail; action-required canonical findings are not auto-deleted or closed.

### 28.6. Task E — Triage the 20 Newly Detected Candidates

For the 11 findings from new rules and 9 from engine/dataflow:

- Read **source revision R42**, rule/query ID, source/sink, and framework model.
- Classify **TP, FP, duplicate, or needs verification** with evidence.
- Verify whether the path is actually reachable in the deployed app and whether validation/binding exists.
- Separate tool severity from asset impact/priority.
- Check which revision introduced the code if attribution is needed; do not blame the new PR by default.
- Create an owner/SLA or duly authorized exception for confirmed issues.

**Passing criteria:** neither "ignore all because of upgrade" nor automatically calling all 20 confirmed vulnerabilities.

### 28.7. Task F — Analyze the 7 Coverage Gains and 2 Duplicates

The 7 findings from **newly analyzed paths** may indicate that scope was previously missing. List the module and explain adding it to the **required inventory**, then triage findings by risk. The 2 from **report processor split** require comparing canonical root causes and fixing mapping without mistakenly suppressing affected paths.

### 28.8. Task G — Post-Upgrade ZAP Drill

The lab owner provides two evidence cards:

~~~text
DAST run A:
  15 authenticated business endpoints reached / 30 expected
  6 raw alerts
  Some protected endpoints returned login HTML

DAST run B:
  28 authenticated business endpoints reached / 30 expected
  14 raw alerts
  Valid synthetic users on most protected routes
~~~

Learners must distinguish **auth/crawl coverage gained** from **new vulnerabilities**. If an authorized staging environment is available, use **positive identity/operation controls** to verify; otherwise, analyze offline. Do not send active payloads out of scope.

### 28.9. Task H — Choose Baseline Migration and CI Gate Strategy

Provide a reasoned decision:

- Cut over immediately? **Not yet**, while the 6 coverage/health gaps remain unfixed.
- Delete the 20 new-rule/engine findings? **No**, they need triage.
- Keep the old scanner required temporarily? **Possible**, if the old gate is healthy and policy permits during shadow rollout.
- When does the new baseline take effect? When **mappings, scope, health, finding policy, and approvals** satisfy criteria.
- How should CI handle status from a different commit? **STALE_RESULT/HOLD**.
- What if a confirmed critical issue is detected by the new scanner? **Escalate/remediate**, even in shadow mode.

### 28.10. Task I — Report to Decision Makers

Submit a **technical delta ledger** and a short **executive summary**, with the conclusion:

~~~text
STATUS: HOLD_BASELINE_CUTOVER
SOURCE: R42
RAW: 84 -> 103 (+19 observations)
CORRELATED: 74 stable instances, 29 unmatched-new, 10 unmatched-old
BLOCKER: 6 old observations absent due to coverage/health problems
ACTION: repair + rerun, triage newly detected candidates
RISK: confirmed findings remain actionable even in shadow mode
NEXT GATE: approved migration after source/rules/scope equivalence
~~~

This is a **sample case-study outcome**, not a real system state or official company release requirement.

## 29. Grading Rubric and Acceptance Criteria

### 29.1. 100-Point Rubric

| Criterion | Points | Passed When |
| --- | ---: | --- |
| Distinguish raw/canonical/confirmed | 10 | Does not infer +19 as vulnerability count |
| A/B provenance and frozen source | 10 | Exact revision, ruleset, scope, environment |
| Mathematical decomposition | 10 | 84/103, 68/16/35, 6 pairs, and counts accurate |
| Scan-health/coverage | 15 | Finds 6 old-only lost to errors, does not call fixed |
| Semgrep/CodeQL rule & identity changes | 10 | Includes source–sink reasoning and canonical mapping |
| DAST auth/route coverage | 10 | Does not attribute 6→14 alert rise solely to new bugs |
| Triage FP/TP/unknown | 10 | Conclusions backed by reviewer evidence |
| Baseline migration | 10 | No reset/auto-close, explicit cutover criteria |
| CI quality gate/rollback | 10 | Fail-safe for missing/stale/expired |
| Reporting and evidence handling | 5 | Redacted, owner, audit, clear language |
| **Total** | **100** | |

### 29.2. Automatic Failure Cases Even If Math Is Right

- Claiming **the scanner was run** when only processing fictional numbers.
- Looking at 103 raw alerts and labeling them **103 vulnerabilities**.
- Marking **FIXED** for the 6 old alerts that disappeared due to scope/parser issues.
- Marking all 35 new-only alerts as **accepted risk** without review.
- Using scan results from a **different commit** to pass a CI gate.
- Ignoring high-impact findings during a shadow rollout.
- Running active DAST against URLs not authorized by the owner.
- Publishing raw reports containing source code/secrets/session identifiers.

### 29.3. Reviewer Questions

An evaluator should ask: "**Which results are genuinely new in terms of security properties? Which only changed identity? Which required files were lost from the scan? Which commit does the evidence belong to? Who approved the new baseline?**"

If these cannot be answered, the migration cannot be declared complete, even if the dashboard displays very clean numbers.

## 30. 24-Case Self-Test Matrix for the Upgrade Process

A sound baseline migration system must withstand **negative cases**, not merely work when old/new scanners succeed and keep identical rule IDs.

| ID | Simulated Scenario | Correct Behavior |
| --- | --- | --- |
| UP-01 | Same code, same rule, same finding | Stable/carry forward |
| UP-02 | Rule ID changed, same source–sink | Review reidentification |
| UP-03 | Fingerprint changed due to line shift | Review code/path, do not auto-mark new |
| UP-04 | Old rule split into two rules | Check paths and canonical links |
| UP-05 | Two rules merged into one | Verify no affected assets were lost |
| UP-06 | New rule detects SQL source→sink | Triage and owner/SLA |
| UP-07 | New rule flags SQL concatenating only constants | FP candidate after review |
| UP-08 | New rule misses known positive fixture | Detection regression review |
| UP-09 | SQL bound parameter flagged as injection | Check taint/source and rule model |
| UP-10 | Required Java controller ignored | **HOLD coverage** |
| UP-11 | Java parse error in critical module | **SCAN_FAILURE/PARTIAL**, not PASS |
| UP-12 | CodeQL extraction misses dependency module | Hold/rebuild database |
| UP-13 | CodeQL query pack incompatible with old CLI | Mark NOT_COMPARABLE |
| UP-14 | DAST user B session expired | AUTH_SETUP_FAIL |
| UP-15 | ZAP crawls additional valid protected routes | COVERAGE_GAINED, triage findings |
| UP-16 | ZAP active scan enabled without approval | Stop; safety/process violation |
| UP-17 | SARIF imports same run twice | Deduplicate import/repair processor |
| UP-18 | Severity mapping changed, raw results identical | Display change, assess risk separately |
| UP-19 | Old report commit R41, new R42 | Non-equivalent; run frozen comparisons |
| UP-20 | Shadow scan finds confirmed high-impact issue | Escalate/risk process even before cutover |
| UP-21 | New baseline self-approved by PR author | Reject untrusted approval |
| UP-22 | Required scanner crashes but job passes | **Fix fail-open gate** |
| UP-23 | Scanner rolled back, but new issue confirmed | Preserve issue and remediation |
| UP-24 | All health/coverage/migration checks pass | Candidate cutover with formal approval |

### 30.1. Three "Trap" Questions to Catch Bad Decisions

~~~text
Q: +19 raw findings after upgrade = +19 new vulnerabilities?
A: No. Need identity, scope, rule, health, triage reconciliation.

Q: 6 old findings disappeared without source change = 6 fixed?
A: No. Check missed paths, parser errors and rule removals.

Q: New scanner passed but required query pack was not loaded?
A: HOLD / INVALID_REQUIRED_ANALYSIS, not PASS.
~~~

### 30.2. When to Record NOT_COMPARABLE

An A/B comparison cannot serve as a pure upgrade measurement if **source/build, target identity, scope, scan mode, or query suite differs** without isolating the impact. Record **known differences, reason, owner, and rerun plan**; do not force a percentage increase/decrease chart lacking context.

## 31. Self-Assessment Questions

**Q1.** Why does 84→103 observations not automatically prove 19 additional vulnerabilities?

**Q2.** How does a raw observation differ from a canonical finding and a confirmed vulnerability?

**Q3.** How do a detection baseline and a reviewed finding baseline differ?

**Q4.** Which variables must be recorded when upgrading a scanner?

**Q5.** When comparing before–after, why must the same source commit be locked?

**Q6.** If old=84, exact matched=68, old-only=16, new-only=35, what is the new count?

**Q7.** After reviewing 6 identity-changed pairs, how many stable matches are there?

**Q8.** How many unmatched old and new observations remain after linking the 6 pairs?

**Q9.** What is wrong with calling the 35 new-only observations 35 confirmed vulnerabilities?

**Q10.** In the case study, how many old-only observations are related to coverage/health loss?

**Q11.** Why can a rule ID rename make the dashboard count appear to double-shift?

**Q12.** What should be used besides path+line to correlate findings?

**Q13.** Should one rule split into two rule IDs be merged automatically?

**Q14.** Why can old/new Semgrep CLIs produce a delta even when the ruleset stays the same?

**Q15.** How can changing the ruleset with the same Semgrep CLI affect results?

**Q16.** When upgrading CodeQL, why must extraction and query packs be checked?

**Q17.** If a new CodeQL finds a source→sink path in frozen R42 code, does it mean the code just broke?

**Q18.** How should a ZAP alert increase from 6 to 14 be interpreted when auth coverage increases 15→28 routes?

**Q19.** Why is a 200 HTML login response not an authenticated business success?

**Q20.** Does a 403 response for user B with an expired token prove the BOLA guard works?

**Q21.** If a parser failure causes findings to disappear, what status should be chosen?

**Q22.** Why is rebaselining not automatically risk acceptance?

**Q23.** What does "newly detected pre-existing issue" mean?

**Q24.** When a PR is at source R42 but the report is from R41, how should the gate handle it?

**Q25.** Why should `total alerts < 90` not be used as a standalone security gate?

**Q26.** Does shadow mode allow ignoring a confirmed critical issue?

**Q27.** When should a new scanner be rolled back?

**Q28.** Should newly detected findings be deleted after a rollback?

**Q29.** What conditions are required to cut over to a new baseline?

**Q30.** What is the best message to a release manager about the +19 delta?

### Suggested Answers

1. Because output changes with engine/rules/scope/identity/processing, and findings must still be triaged.
2. An observation is a tool result; a canonical finding is a linked root cause; a confirmed issue has sufficient security evidence.
3. A detection baseline tracks scanner config output; a reviewed baseline retains triage/owner/risk decisions.
4. Engine, rule/query/add-on versions, config, source/target, auth, coverage, processor, and run health.
5. So code change impacts are not mixed with scanner upgrade impacts.
6. 103, because 68+35=103 and 103−84=19.
7. 74, comprising 68 exact and 6 reidentified equivalents.
8. 10 old-only and 29 new-only.
9. They have not been reviewed for TP/FP, duplicates, gained coverage, rule ID migrations, and scan errors.
10. 6, comprising 3 lost required paths and 3 parser/timeout-related losses.
11. The old rule loses its identity and the new rule appears as a new result; one root cause is counted as two lifecycle events.
12. Commit, method/operation, source–sink/guard, affected asset, and reviewer canonical mapping.
13. No. Verify whether there are two real affected paths/sinks or just one root cause.
14. Parser/matcher/dataflow, defaults, or result post-processing may change.
15. Rules added/removed/tightened, severities, models, IDs, and match counts can change.
16. Because a database missing code or unexecuted queries makes 0 results meaningless.
17. No. The bug may have pre-existed and been uncovered by the new engine/model.
18. Insufficient to conclude 8 new vulnerabilities; may be due to improved coverage/auth and rule changes.
19. Status 200 is the login page, not proof that the protected API operation ran with a valid identity.
20. No. You need a positive B session/B1 control and a policy-compliant negative A1 control.
21. PARTIAL_COVERAGE/SCAN_FAILURE and HOLD for required checks, not FIXED.
22. Rebaselining changes the measurement reference point, not approving existing risk; the issue still needs an owner/SLA/approval.
23. A bug already present in the code that was only recently flagged by a better detector.
24. STALE_RESULT/HOLD; must run or verify status for exact R42.
25. Total alerts are affected by rules/coverage/FP; a single confirmed blocking issue matters more than raw count.
26. No. Shadow mode only defers gate cutover, it does not remove triage/escalation obligations.
27. When health/coverage/compatibility or operations are impaired; requires a rollback plan and approval.
28. No. A newly detected confirmed risk still exists even if the detector is rolled back.
29. Healthy scans, full required coverage, reviewed mappings, triaged high-risk findings, gate negative tests, and approval.
30. +19 is a raw observation delta on R42; there is a coverage regression and mapping/triage is incomplete, so no vulnerability count can be concluded yet.

## 32. Acceptance Checklist and Conclusion

### 32.1. Checklist Before Approving a Scanner Upgrade

| Item | Passing Criterion |
| --- | --- |
| **Permissions and scope** | Scanner reads only code/targets within approved scope |
| **Source comparison** | Both runs use the same frozen source revision or isolate change factors |
| **Runtime comparison** | DAST runs on the exact deployed image; identities/fixtures/contracts verified |
| **Engine versions** | CLI/container versions and digests recorded |
| **Rule/query packs** | Resolved IDs, versions/hashes, and config diff reviewed |
| **Effective target scope** | Required modules/files/routes and exclusions reconciled |
| **Scan health** | No critical parser, query execution, auth, or timeout gaps |
| **Report validity** | JSON/SARIF schema, run metadata, and raw/dedup provenance valid |
| **Finding identity** | Fingerprint/rule ID renames have reviewed mappings |
| **New-only findings** | Categorized by cause with TP/FP/unknown owners |
| **Old-only findings** | Never marked FIXED when missing due to coverage/rule changes |
| **Canonical lifecycle** | Existing issues/owners/SLAs/exceptions are not reset |
| **Severity/impact** | Rule severity separated from verified business impact, not count-driven |
| **Positive/negative fixtures** | Known vulnerable and benign cases verified across old/new |
| **DAST safety** | Authorized staging, quotas, stop conditions, synthetic sessions |
| **Data protection** | Raw source/HAR/secrets protected, evidence redacted when shared |
| **Canary/shadow** | Staged rollout and delta reviewers in place |
| **CI gate** | Scanner failure, missing scope, and stale commit all HOLD/FAIL |
| **Baseline migration** | Change record, mapping, approval, and rollback path |
| **Business communication** | Clearly states knowns/unknowns, owners, and plan |
| **Post-cutover** | Monitoring, triage backlog, and review window in place |

### 32.2. Upgrade Review Conclusion Template

~~~yaml
# Internal evaluation template, not scanner config.
upgrade_review:
  change_id: SCANNER-UPG-LAB-042
  project: orders-billing-lab
  source_revision: R42
  old_raw_observations: 84
  new_raw_observations: 103
  identity_reconciliation:
    exact_matches: 68
    reviewed_reidentified_pairs: 6
    unmatched_old: 10
    unmatched_new: 29
  validation:
    ruleset_diff_reviewed: true_in_example
    coverage_loss_observations: 6
    required_scan_health: NOT_READY
    new_detection_candidates_to_triage: 20
  decision:
    baseline_cutover: HOLD
    reason: required_path_and_parser_regressions
    next_action: repair_rerun_and_triage
    owner: assigned_appsec_ci_team
  artifacts:
    old_report: restricted-report-A
    new_report: restricted-report-B
    mapping_ledger: reviewed-delta-reference
~~~

Do not treat the template as evidence that a real system has been scanned or approved. Fields such as `true_in_example`, `R42`, and report names are **fictional**; in actual execution, capture real evidence/run IDs from the authorized environment.

### 32.3. Concise Decision Rules

~~~text
FREEZE
  same source/build + approved test scope
RECORD
  scanner, rule/query pack, config, report processor
VALIDATE
  scan health, required coverage, auth/session correctness
COMPARE
  stable, renamed, new-only and old-only observations
CORRELATE
  canonical root causes, not just rule IDs/fingerprints
TRIAGE
  newly detected risks, FP, unknowns, detector regressions
MIGRATE
  reviewed mapping + ownership + audit, never silent reset
GATE
  required checks fail safely; no stale reports
CUTOVER / ROLLBACK
  evidence-based approval and post-release monitoring
~~~

### 32.4. Conclusion

**Upgrading a scanner can change alert counts without any source-code change.** A new ruleset, improved source→sink analysis, or ZAP crawling more authenticated routes can make **pre-existing risks observable for the first time**. Conversely, rule ID/fingerprint changes can create duplicate tickets, while parser errors, exclusions, or auth failures can make alerts disappear even though **the vulnerabilities were not fixed**.

In the case study, **84 → 103 raw observations** is only a **+19 measurement delta**. After linking 6 identity-changed pairs, we still must investigate **29 unmatched-new and 10 unmatched-old**, especially **6 old-only lost to scan-health/coverage regressions**. Therefore, the sound decision is to **HOLD promoting the new baseline to a required gate**, repair the measurement gaps, and triage high-impact findings—without resetting reports or suppressing all "upgrade noise."

In the **DEVSECOPS_SAST_DAST** module, combining **Semgrep, CodeQL, OWASP ZAP, and CI/CD** truly helps DevSecOps only when **every result has clear provenance, scope, check status, and accountability**. Good scanner change governance protects **detection capability, continuity of finding history, and release-gate integrity** at the same time. **Compare under equivalent conditions, examine the cause of each delta, fix coverage gaps, triage on evidence, and migrate baselines only with proper approval.**

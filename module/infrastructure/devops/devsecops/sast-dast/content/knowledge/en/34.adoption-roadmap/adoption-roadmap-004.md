# Starting with Observable Scans and Gradually Increasing Automation

A development team just inherited two Java/Spring Boot services, one TypeScript SPA, and an API deployed through CI/CD. They want to add **Semgrep**, **CodeQL**, and **OWASP ZAP** right away, then set a rule: "any High alert blocks merge." On day one, the pipeline reports hundreds of old findings, ZAP fails to log into staging, CodeQL misses extracting one Java module completely, and multiple reports duplicate the same root cause. Most pull requests get blocked while the security team cannot yet tell which alerts genuinely need fixing. Several people suggest **disabling rules, adding broad ignores, or removing the security job** to keep work moving.

The problem is not whether to automate security. The problem is **maturity ordering**: before turning scanner output into merge/deploy authority, the organization must know **what was actually checked, what was missed, which results are trustworthy, who owns triage, when risk acceptance applies, and when a gate can block the right event**.

This lesson belongs to the **Adoption Roadmap** chapter of the **DEVSECOPS_SAST_DAST** module. The overarching goal is **distinguishing SAST from DAST, verifying results, and using Semgrep, CodeQL, and OWASP ZAP in CI/CD and real operations**. Core mindset: **start with observable, evidence-reconcilable scans; increase automation only when data quality is sufficient and deviation handling exists**. Automation does not mean surrendering vulnerability judgment entirely to scanners.

> **Scope notice:** All repositories, companies, accounts, metrics, budgets, and scenarios in this lesson are **hypothetical**. Code/scripts/YAML illustrate design rather than executed runs on live systems; CLI flags, query suites, capabilities (including taint/interfile), licensing/editions, and automation syntax depend on version. Verify official documentation and approved tools before operating. Run DAST only on authorized endpoints, data, and accounts; never run active scans against production, payments, email, or side-effecting operations without explicit approval. Never put credentials, JWTs, HTTP sessions, or confidential source into public artifacts.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why starting in **observe/shadow** mode beats putting all scanner findings into blocking gates on day one.
2. Distinguish **SAST over source/dataflow** from **DAST over running applications**, and how results complement rather than negate one another.
3. Build an **inventory** of repositories, languages, build profiles, owners, critical risk paths, and environments before scanning.
4. Establish a **provenance-backed baseline**: commit SHA, rulepack/query versions, effective scope, tool mode, build/deployment identity, and report completeness.
5. Plan Semgrep, CodeQL, and ZAP usage appropriately within each tool's limitations.
6. Convert raw alerts into **logical findings**, attaching owners, triage verdicts, false-positive rationale, and evidence.
7. Measure **precision/PPV on verified sets**, known false negatives on fixtures, scanner coverage, and review cost without misusing numbers.
8. Design **maturity tiers**: observation → owned alerts → new-finding gates → full/deep checks and verified DAST → automated governance.
9. Define **entry/exit criteria** for each tier without letting rigid deadlines override evidence.
10. Write quality gates distinguishing `SCAN_FAILED`, `INCONCLUSIVE_COVERAGE`, `REVIEW_REQUIRED`, `FAIL_SECURITY`, and `PASS_WITH_DECLARED_SCOPE`.
11. Handle **legacy debt** with baselines/due dates while still blocking new critical vulnerabilities.
12. Design positive/negative test fixtures proving scanners/rules have not silently gone blind.
13. Add **authenticated DAST route/role coverage**, avoiding treating "0 ZAP alerts" as safe.
14. Structure risk exceptions with rationale, approvers, compensating controls, and expiry.
15. Scale CI blocking power by **risk, confidence, coverage, and accountable teams**, backed by rollback and incident response.
16. Evaluate adoption by both security outcomes and reviewer workload capacity, not just alert counts or build time.
17. Delegate clearly across AppSec, developers, platform, QA, product/risk owners, and policy maintainers.
18. Establish refresh cadences for rule/query packs, scan suites, feature-flag changes, and evidence retention.
19. Draft a **conditional** 0–30–60–90-day roadmap tailored to scale and risk.
20. Present practical adoption plans for small teams, monorepos, and multi-team organizations.

## 2. Why Observable Scanning Is the Right Starting Point

**"Observable"** does not mean simply running a job and saving an alert-count table. It means the team knows:

- **Which scanner** ran, and at what version/edition/mode?
- **Which source or app revision** was checked? Does it match the deployed build?
- **Which files, methods, rules, queries, routes, roles, and tenants** were checked? Which were skipped?
- **Did the job finish?** Were there parse/extraction errors, auth errors, or timeouts?
- **Which outputs** are raw alerts, duplicates, logical findings, TPs, FPs, accepted risks, or unknowns?
- **Who holds decision authority** and who owns remediation?
- **What is the verification cost**, and is there a growing backlog?
- **Did the scanner actually catch** critical known-vulnerable positive fixtures?

Without answers, enabling `--error` or quality gates turns **noise into delivery blockers**, pushing teams to optimize by disabling checks. Conversely, staying in observe mode forever without owners, triage, or escalation becomes mere **dashboard collecting**.

### 2.1. Observe Mode Does Not Ignore Risk

Early on, CI jobs can run without **blocking every PR over untriaged alert volume**. However, events such as **missing scanner execution, confirmed critical production exposure, leaked secrets, live-environment exploits, or mandatory policy violations** still need separate urgent channels. Observe mode must have review SLAs, escalation, and time limits—it is not a mechanism for ignoring dangerous alerts.

### 2.2. Four Questions Before Automating

| Question | What You Must Know | If Unknown |
|---|---|---|
| **What can we scan?** | Input/rule/route coverage | Do not build gates from empty reports |
| **Which findings do we trust?** | Rule claims, TP/FP samples, fixtures | Triage manually before auto-blocking |
| **Who fixes and when?** | Owner, risk SLA, escalation | Do not open gates that leave PRs stranded without owners |
| **How do we block safely?** | Fail policy, exceptions, rollback | Stay advisory with incident response first |

### 2.3. SAST and DAST Do Not Mean the Same Thing by "No Findings"

SAST tools like Semgrep/CodeQL inspect code and dataflow models, potentially catching a source→sink path in a branch never deployed to staging. DAST tools like ZAP observe only requests they send or proxy within a declared target/version/auth scope. Thus:

**CodeQL finding an SQLi path while ZAP stays silent** does not prove CodeQL is an FP. **ZAP spotting a missing cookie attribute at the final ingress while Semgrep stays silent** does not prove ZAP is an FP. AppSec's job is reconciling evidence along the true **risk path and deployment**, not forcing every tool to return identical results.

## 3. Maturity Map: Six Levels, One Conditional Path

| Level | Operational Name | Automated Decision | Minimum Output |
|---|---|---|---|
| **M0** | Inventory & safety | No gates yet | Owners, scope, permissions, environments, source/build map |
| **M1** | Observable scan (shadow) | Collect evidence, do not block by alert count | Baseline runs complete, reports parseable, gaps visible |
| **M2** | Coordinated advisory | Create issues/notifications, human judgment | Dedup, triage, SLAs, FP/FN evidence |
| **M3** | Risk-bounded gate | Block **clear new issues** and critical execution/coverage failures | Protected policy, positive fixtures, exception workflow |
| **M4** | Multi-tier gate & verified DAST | Fast/deep SAST; authenticated API/DAST; release evidence | Risk-path coverage, run provenance, verified remediation |
| **M5** | Continuous optimization, policy-as-code | Risk-aware enforcement + drift/config monitoring | Sustainable metrics, model tuning, SLOs, audit/rollback |

**Not every project needs** all six labels or a strictly linear path. A payment service may need M4 controls early, while an internal tool remains at M2 with select mandatory rules. Maturity is **evidenced capability**, not the size of a CI YAML file.

### 3.1. Conditional Promotion Instead of "Flip It On When the Date Arrives"

```mermaid
flowchart TD
    A["M0: ownership and scope"] --> B["M1: observe/shadow"]
    B --> C{"Reports complete\ncoverage known?"}
    C -->|"No"| B
    C -->|"Yes"| D["M2: triage + advisory"]
    D --> E{"Rule confidence, owner,\nSLA, exception path?"}
    E -->|"No"| D
    E -->|"Yes"| F["M3: narrow security gate"]
    F --> G{"Fixtures and\nrisk-path verification?"}
    G -->|"No"| F
    G -->|"Yes"| H["M4: SAST + DAST release gate"]
    H --> I["M5: monitor, tune, audit, rollback"]
    I --> J{"Drift or regression?"}
    J -->|"Yes"| D
    J -->|"No"| I
```

**Regressions may move part of a pipeline back to controlled advisory mode**, but never silently strip all security gates. For high-risk required controls, the organization must choose fail-closed or manual holds, with approvers and traceability.

## 4. Minimum Roles and Decision Rights

| Role | Responsibility | What Not to Do |
|---|---|---|
| **AppSec/security champion** | Rule claims, triage rubric, critical risks, training | Flip TPs into FPs to shrink backlogs |
| **Platform/DevOps** | Runners, CI provenance, artifact ACLs, scanner reliability | Delete required jobs when performance dips |
| **Developer/service owner** | Source context, patches, regression tests, review evidence | Auto-ignore findings without rationale |
| **QA/API owner** | Fixture identities, contracts, authenticated DAST, test data | Point DAST at unauthorized production |
| **Product/risk owner** | Business criticality, accept/deny risk, SLAs | Substitute "scanner was silent" for risk decisions |
| **SRE/deployment owner** | Images, ingress, config drift, rollouts, availability | Report source fixed when only toggling feature flags |
| **Security governance** | Exception approvals, separation of duties, expiry | Grant perpetual, unscoped waivers |
| **Metrics steward** | Populations, dedup, review effort, trend definitions | Report PPV/recall on invalid denominators |

### 4.1. A Practical RACI Example

| Task | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Choose scanner mode/rules | AppSec + platform | Security lead | Dev/QA | Risk owner |
| Triage finding | AppSec reviewer | Service security owner | Developer | Product |
| Fix SQL injection | Developer | Service owner | AppSec | QA/Platform |
| Create ZAP staging account | QA/IdP | QA lead | AppSec | SRE |
| Enable merge gate | Platform | Engineering lead + security | Service owners | All developers |
| Accept temporary High risk | Risk owner | Authorized risk authority | AppSec/legal if needed | Platform |
| Renew exception | Risk owner | Authorized approver | AppSec | Audit |
| Monitor scan failures | Platform/SRE | Platform lead | AppSec | Service owners |

This is a **suggested template**, not a rigid structure. Decision rights must match organizational policy, while **preventing one person from creating a finding, dismissing it, and approving their own exception** for high risks.

## 5. System Inventory: "Which Repo" Is Not Enough

To sequence rollout, build a **map of assets, repositories, builds, and reachable risk paths**.

### 5.1. Minimum Inventory

| Field | Illustrative Example | Why Needed |
|---|---|---|
| Asset/service | `orders-api` | Unit of ownership and risk |
| Repository + SHA policy | `team/orders` | Identifies source to scan |
| Language/framework | Java/Spring, TypeScript SPA | Selects Semgrep/CodeQL queries |
| Build mode | Maven multi-module | CodeQL Java extraction |
| Runtime artifact | Image digest + config hash | Links SAST to DAST |
| Entrypoints | HTTP/API, queue, cron | DAST covers only a subset |
| High-value data | Orders, account records | Prioritizes control paths |
| Trust boundary | Request/tenant→repository | Defines sources/sinks |
| Authorization policy | Same-role owner/tenant | Regression fixtures |
| Critical rules | SQLi, command, XSS, authz, secrets | Must survive tuning |
| Environments | Dev/PR, staging, production | DAST scope/permissions |
| Critical dependencies | Auth library, API schema | Triggers deep scans |
| Scan schedule | PR, main, nightly, release | Coverage/freshness |
| Owner/SLAs | Team A, AppSec reviewer | Escalation on failure |
| Test account/data | Synthetic roles, tenant fixtures | Auth/behavioral evidence |

### 5.2. Risk-Based Rollout Ordering

How to pick pilots:

1. **Applications with engaged owners**, reliable builds, isolated test environments, and synthetic data.
2. Key **testable risk paths**: Java SQLi, TS DOM XSS, two-user authorization, proxy headers.
3. Avoid piloting solely on harmless docs repos where every scanner reports "0 alerts."
4. Avoid starting on production lacking staging auth/fixtures: DAST evidence will be empty and misleading.
5. Put high-criticality services on the roadmap early, but build proper controls/owners before running active scans.

### 5.3. "Missing File/Route" Policies Must Be Transparent

A repo failing CodeQL Java extraction due to build errors needs `COVERAGE_GAP`, not `SAFE_NO_FINDINGS`. A ZAP scan hitting only a landing page without logging in needs `AUTH_NOT_VERIFIED` or `ROUTE_NOT_VISITED`. Both statuses belong on dashboards right beside finding counts.

## 6. Aligning on Data Contracts Before Integrating Three Scanners

### 6.1. Never Sum Raw Alerts as Vulnerabilities

| Unit | Example | Metric Use |
|---|---|---|
| Raw observation | ZAP header alert across 20 URLs | Report volume |
| SAST path observation | CodeQL SQLi source→sink | Candidate evidence |
| Logical finding | One SQLi root cause in query builder | Triage/remediation |
| Risk path | HTTP q→service→SQL sink on role/tenant | Security verification |
| Test case | User A accesses object B | Bounded ground truth |
| Scan run | Tool/version/commit/scope | Provenance/coverage |
| Review event | Reviewer spends 15 minutes | Human verification cost |
| Risk exception | Waiver with owner/expiry | Governance |

Count **Semgrep+CodeQL+ZAP flagging the same SQLi path** as three observations potentially tied to **one logical issue**. Do not merge paths with different identities/tenants/guards; deduplication needs root cause + source/sink + entrypoint + authorization context.

### 6.2. Outcome Taxonomy

```yaml
findingLabels:
  - UNREVIEWED
  - TRUE_POSITIVE
  - FALSE_POSITIVE
  - INCONCLUSIVE
  - DUPLICATE_OBSERVATION

remediationStates:
  - OPEN
  - FIX_IN_PROGRESS
  - FIX_IMPLEMENTED
  - FIX_VERIFIED
  - RISK_ACCEPTED
  - REOPENED

scanStates:
  - NOT_RUN
  - COMPLETED_WITH_DECLARED_SCOPE
  - SCAN_FAILED
  - INCONCLUSIVE_COVERAGE
  - INVALID_PROVENANCE
  - AUTH_NOT_VERIFIED
  - ROUTE_NOT_VISITED
```

These enums are an **internal sample data contract**, not native Semgrep/CodeQL/ZAP statuses. **A fixed TP remains a TP in detection history**; `RISK_ACCEPTED` never morphs into FP.

### 6.3. Sample Provenance Record

```yaml
scanRun:
  exampleOnly: true
  runId: lab-2026-001
  repository: sample/orders-api
  sourceSha: TO_FILL
  deployedImageDigest: NOT_APPLICABLE_TO_SAST
  scanner: Semgrep
  scannerVersion: TO_FILL
  engineMode: TO_FILL
  rulesetDigest: TO_FILL
  targetRoots: ["src/main/java"]
  requiredFiles: TO_FILL
  analyzedFiles: TO_FILL
  parserErrorCount: TO_FILL
  expectedPositiveFixtures: TO_FILL
  detectedPositiveFixtures: TO_FILL
  reportStatus: NOT_RUN
  owner: appsec-pilot
```

**Never copy expected values into actual fields.** If source SHA, ruleset, or scope is missing, the scan report is insufficient for blocking evidence.

## 7. Selecting Tools: Which Goal, Which Evidence?

| Tool | Strengths | Common Limitations | Appropriate Stage |
|---|---|---|---|
| **Semgrep** | Structural/taint rules per engine, fast in PRs, custom patterns | Taint/cross-file depends on mode/edition; structural heuristic FPs | M1 baseline → M3 PR risk gate |
| **CodeQL** | Dataflow/taint, code paths, language queries | Build/extraction/query model; lacks runtime reachability awareness | M1 source baseline → M4 deep/main/release |
| **OWASP ZAP** | HTTP proxy, passive/active rules, runtime headers/cookies/endpoints | Sees only observed routes/requests/auth; cannot infer business authz automatically | M1–M2 passive staging → M4 authenticated DAST |
| **JUnit/API integration tests** | Ground-truth behavior per test fixture | Covers only written scenarios | M0 setup → mandatory M3/M4 |
| **Manual code/runtime review** | Understands policies, guards, and root causes | Effort-intensive, subject to reviewer bias | All maturity levels |
| **SBOM/SCA, secrets, IaC scans** | Risk classes beyond SAST/DAST | Do not replace injection/authorization testing | Per expanded module scope |

A sound model avoids forcing **everything into one scanner**: Semgrep/CodeQL find code weaknesses, ZAP checks HTTP behaviors, while business logic like BOLA demands targeted API tests using **two same-role accounts with different owners**.

### 7.1. Choosing Initial Rules Means Value Over Volume

For Java/Spring, start with:

- Untrusted input→raw SQL/command execution.
- Path traversal/file access.
- SSRF URL sinks with redirect/allowlist context.
- Unsafe deserialization/cipher usage per policy.
- Security config/authorization bypass candidates.
- Sensitive data logging misuse.

For TypeScript/SPA, prioritize DOM XSS source→sink and dangerous client patterns. **Never pick by alert count**: one high-impact SQLi outweighs 200 informational heuristics.

## 8. Semgrep in the Observation Phase

### 8.1. M1 Objectives

Build a scan profile that:

- Scans only owned repositories and exact source roots.
- Logs Semgrep CLI version, effective config, parser errors, and skipped files.
- Stores JSON/SARIF reports in access-restricted storage.
- Does not block PRs solely over unreviewed findings during calibration.
- Includes 1–2 custom rule fixtures (unsafe/safe) to test parsing/matching.
- Schedules full main scans whenever PR scanning has narrower scope.

### 8.2. Illustrative Command, Authorized Repos Only

```bash
# Pilot on an authorized repository, after pinning Semgrep CLI version.
semgrep version

semgrep scan \
  --config security/semgrep-reviewed.yml \
  --json \
  --output evidence/semgrep-observe.json \
  src/main/java
```

`security/semgrep-reviewed.yml` is a **hypothetical pilot repo artifact**, not generated by this lesson. Check `semgrep scan --help`, defaults, and flags for your specific tool/edition/CLI. Never wrap production commands in `|| true` and treat a scanner crash as success: you may **avoid blocking on findings** in observe mode, yet you must still **record execution failures**.

### 8.3. Rule Review Discipline

A structural rule matching `String sql = $A + $B` can flag safe SQL literal concatenation. To confirm an SQLi TP, inspect **untrusted input and the execution sink**, or narrow the rule claim. When FPs spike, write safe negative fixtures while keeping known-vulnerable positive fixtures so tuning doesn't blind detection.

### 8.4. Transitioning to Blocking

Never blindly switch `--config auto` or default rulepacks to `--error` across all findings. Select a **reviewed mandatory rule subset** with clear scope, owners, known FP handling, baselines, and scan-completeness guards. Unreviewed new critical candidates can return `REVIEW_REQUIRED` rather than defaulting to `FALSE_POSITIVE` or PASS.

## 9. CodeQL in the Observation Phase

CodeQL catches **data flows spanning multiple Java/Spring layers** that simple pattern heuristics miss. However, an incomplete CodeQL database creates **false misses**: the scanner finishes while critical Java classes were missing from its input.

### 9.1. Measure Extraction Quality Before Finding Counts

For Java/Maven/Gradle:

1. Check the repo's actual Java version/toolchain and build profile.
2. Build the database for the **exact checkout revision**.
3. Inspect extraction logs and source files/classes captured inside the database.
4. Confirm entrypoints, services, repositories, and security configs were analyzed.
5. Run an approved query suite with explicit IDs/versions.
6. Keep SARIF with provenance, verifying report completeness and security query coverage.
7. Add known-vulnerable query fixtures if using custom dataflow models.
8. Avoid concluding "CodeQL 0 alerts" when extraction/build failed.

### 9.2. Illustrative CLI

```bash
# From approved, fixed source revision.
codeql version

codeql database create evidence/codeql-orders \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -B -DskipTests package"

# Check pack/suite availability and exact CLI version before executing.
codeql database analyze evidence/codeql-orders \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=evidence/codeql-observe.sarif
```

Query suite paths are **illustrative and must be verified against your installed version**; scanner/query versions evolve, and pack specifiers vary across setups. Whether `none`/`autobuild` modes are supported depends on language/CLI/repository. Never pick a stripped-down mode just to bypass build errors without checking for missing source.

### 9.3. Reading CodeQL SARIF Beyond Alert Counts

| Field / Aspect | Question to Answer |
|---|---|
| Rule/query ID | What exactly does the query claim? |
| `results[].locations` | Where is the sink/primary location? |
| `codeFlows` (if present) | Does source→intermediate→sink match the model? |
| `partialFingerprints` (if present) | How does it stabilize identity across line shifts? |
| Source revision | Do results match the PR/release SHA? |
| Database extraction | Are critical methods present? |
| Query pack/model digest | Was it altered without review? |
| Report parser/ingestion | Was SARIF fully read for the right run? |

Do not invent a path if a query returns only a `problem` without `codeFlows`. Two CodeQL alerts at the same sink may reflect **two different sources/callers**, so grouping needs source+sink+guard context, not just `file:line`.

### 9.4. Separating "Query Didn't Flag" from "Didn't Run"

If an SQL injection fixture proves a raw SQL path yet CodeQL stays silent, check:

- Does the database include the source/sink methods?
- Is the SQLi query active in the suite?
- Is there an unmodeled custom library/framework source or sink?
- Does the query use appropriate local/global taint?
- Is an overly broad barrier model cutting off flow?
- Was the finding hidden by suppressions, baselines, or report filters?

If the query ran on valid inputs yet missed a weakness within its claim, log a **known FN** for that scope. If source was never extracted, log **COVERAGE_GAP**. Each requires a different fix.

## 10. ZAP in the Observation Phase: Prioritize Passive and Known Routes

**OWASP ZAP** inspects HTTP requests/responses, cookies, headers, proxy/redirect behavior, and add-on alerts. It cannot automatically infer every authorization rule tied to owners, tenants, or customer relationships.

### 10.1. M1/M2 DAST Scope

- Use an **authorized staging or ephemeral environment**—never scan production ad hoc.
- Know the target build/image digest; DAST on a different revision than SAST is separate evidence.
- Seed synthetic objects; avoid real email/SMS/payments.
- Provision test accounts per role/tenant and verified login flows.
- Start with **HTTP proxy/passive observations** and known-good API routes.
- Save visited route/method inventories and request statuses, not just alert counts.
- Inspect session expiry, `401`/`403`/`302`/HTML login bodies to verify the scan is genuinely authenticated.
- Never enable active scans before policies, rate budgets, side-effect controls, and rollbacks exist.
- Keep raw HTTP history restricted; summary reports must redact tokens/PII.

### 10.2. Three Kinds of "DAST 0 Alerts"

| Situation | Reality | Dashboard |
|---|---|---|
| ZAP cannot reach staging | Scanner never checked | `SCAN_FAILED`/`TARGET_UNAVAILABLE` |
| ZAP only scans `/login` | Protected routes unchecked | `AUTH_NOT_VERIFIED`/`COVERAGE_GAP` |
| ZAP sends valid requests across routes/principals, no rules fire | Zero alerts within *declared scope* | `COMPLETED_WITH_DECLARED_SCOPE`, not "app is secure" |

**Positive controls are vital**: if User A cannot read their own object due to invalid credentials, User A being denied access to User B's object does **not** prove authorization works.

### 10.3. Where Does ZAP Baseline Fit?

A ZAP Baseline Scan typically runs passive checks over observed traffic. It helps catch low-impact issues like headers/cookies/information disclosure, yet **does not thoroughly test SQLi/BOLA on protected APIs**. Features depend on add-ons/versions and target navigation; thus **Baseline "0 alerts"** cannot replace typed API tests, authenticated spidering/route inventories, or manual verification.

### 10.4. Gradually Increasing DAST Automation

| Level | Goal | Safe Execution |
|---|---|---|
| M1 | Manual/passthrough HTTP capture | QA replays known safe requests through a local ZAP proxy |
| M2 | Passive scan with route manifest | Staging API smoke traffic + redacted report |
| M3 | Basic authenticated verification | Login health checks, positive controls, zero side effects |
| M4 | Scheduled/release targeted scan | OpenAPI import, role coverage, budgeted scan plans, isolated staging |
| M5 | Continuous drift/replay | Detect missing routes/auth and freshness; custom business-risk checks |

### 10.5. People Must Define Expected API Business Logic

For BOLA, sample tests:

```text
An (VIEWER, tenant Alpha) owns docA
Binh (VIEWER, tenant Alpha) owns docB
Chi (VIEWER, tenant Beta) owns docC

An -> docA : ALLOW (positive control)
Binh -> docB : ALLOW (positive control)
An -> docB : DENY (horizontal authorization)
An -> docC : DENY (cross-tenant authorization)
An -> shared docB : ALLOW READ only if explicit grant
```

Generic ZAP rules cannot know grant semantics; targeted integration/API tests serve as the oracle. In CI, check more than HTTP status: verify response bodies, side effects, and lab audit logs.

## 11. Baseline Rules: Record Everything, Exempt Nothing Blankly

A baseline is a **snapshot of existing debt + provenance + triage plan**, never "mark all old findings as accepted risk."

### 11.1. Baseline at Time T0

Record:

- `baselineSourceSha`, source roots/language set.
- `scannerVersion`, `engineMode`, `rulesetDigest`, CodeQL query pack/model versions.
- `scanSucceeded` and parser/extraction warnings.
- `rawObservationCount`, deduplicated logical findings.
- `riskCriticality`, severity, confidence, category/CWE.
- `firstSeenAt`, last seen, review state.
- `owner` and target remediation date.
- `scopeExclusions`/rationale/approver/expiry.
- DAST target build, authenticated routes, and identities.
- **Known missing coverage/uncertainties** and scheduled follow-ups.
- Artifact access permissions and retention.

### 11.2. New-vs-Existing Is an Identity Problem, Not Just Line Numbers

When a function shifts lines or a file renames, a scanner may report an old issue as new. When distinct source/sink paths share a sink line, they may be separate findings. Baseline matching should rely on **logical root cause identity**, code locations, rule IDs, provenance, SARIF partial fingerprints where available, and reviewer-confirmed split/merge links.

Never auto-label "new vulnerability" solely via `startLine` or "all alerts missing from baseline" after tool/pack upgrades shift IDs en masse. Mark `BASELINE_INCOMPATIBLE` for review or run a comparable scan.

### 11.3. Legacy Debt Has Owners and Limits

Hypothetical example:

| Backlog Group | Action at M2 | Before M3 |
|---|---|---|
| Confirmed Critical/High reachable | Urgent fix/escalate | No default exemption |
| Confirmed Medium | Sprint backlog with deadline | Per risk SLA |
| Suspected High lacking evidence | Assign reviewer, gather source/runtime context | `REVIEW_REQUIRED` |
| Confirmed FP | Rationale, evidence, narrow rule tuning | Regression tests |
| Duplicate observation | Link logical finding | Do not double-count |
| Accepted risk | Business owner, approval, expiry | Validate waiver still active |
| Coverage gap | Platform fixes scanner/auth | Mandatory execution guard |
| Lower-risk legacy findings | Baseline by cohort, track trends | Keep visible |

### 11.4. Why Source and Ruleset Comparability Must Be Preserved

If T0 scans 200 Java files with 100 rules, and T1 scans only 40 changed files with 10 rules and reports 0 Highs, **you cannot claim debt fell**. Lower counts can reflect lost coverage. Always display `scannedRequiredFiles`/`enabledRequiredRules`/`fixtureDetections` alongside issue counts.

## 12. Phase M0 — Preparing Scope, Permissions, and Test Oracles

**Goal:** enable safe scanning with clear scope and owners. No scanner security findings are needed yet.

### 12.1. Tasks

1. Pick 1–3 pilot services by risk and readiness.
2. Confirm owners, risk approvers, and incident contacts.
3. Inventory source/build/deploy, languages, entrypoints, and secret handling.
4. Approve scope per scanner; DAST runs only on staging/ephemeral targets with synthetic data.
5. Design least-privilege service accounts, storage ACL/TTL, and runner isolation.
6. Select minimal high-value security rules.
7. Design positive/negative fixtures for at least one risk path.
8. Define report generation/ingestion, normalized fields, and owners.
9. Define behavior when scanners/targets are unavailable.
10. Implement a rollback/kill switch for DAST jobs if side effects occur.
11. Set pilot SLOs for runtime and review effort.
12. Confirm test environments can rebuild cleanly from a source SHA.

### 12.2. M0 Exit Criteria

- **Owned inventory** and source/deploy mapping for the pilot.
- At least one **approved SAST rule profile** and approved DAST target/scope.
- Test accounts and synthetic data for one authenticated risk path.
- CI permission model (untrusted PRs lack production secrets).
- Triage intake and incident escalation paths.
- Source/binary artifact provenance method.
- Known gaps documented; never force gaps to PASS.

### 12.3. Common M0 Pitfalls

- Picking a toy repo that compiles easily yet lacks business representativeness.
- Lacking staging data/identities so ZAP only hits the public homepage.
- Concentrating all security decisions in one person with no backup.
- Unclear authority for approving exceptions.
- Unknown which compiled classes CodeQL actually analyzed.
- Passing scanner upload secrets into fork PRs.
- Scanning out-of-allowlist targets due to overly broad host wildcards.

## 13. Phase M1 — Shadow Scanning with Quality Logging

**Goal:** scan authorized sources/targets without **blocking merges solely on raw findings**. M1 must generate evidence showing which rules belong in gates.

### 13.1. Shadow Execution Design

- Semgrep on PR/main, storing JSON/SARIF with scan SHA.
- CodeQL deep scan on main/scheduled or selective PRs per policy, validating Java extraction.
- ZAP passive/targeted staging smoke on real builds with auth positive controls.
- Log scanner success separately from findings.
- Normalize/reconcile duplicates; never sum raw tool alerts as vulnerabilities.
- AppSec samples findings by rule/severity/service, prioritizing critical candidates.
- Log tool errors, parse skips, and route gaps.
- Seed 1–2 known-unsafe fixtures to detect missed detections.
- Never show "Green Secure" while jobs are observe-only.

### 13.2. Hypothetical M1 Week Results

```yaml
shadowWeek:
  exampleOnly: true
  repositories: 3
  semgrepRuns: 85
  codeqlRuns: 8
  zapRuns: 5
  rawObservations: 280
  uniqueCandidateFindings: 90
  adjudicatedTP: 25
  adjudicatedFP: 30
  unresolved: 35
  codeqlRequiredFilesParsed: "180/200"
  zapProtectedRoutesVisited: "6/10"
  scannerExecutionErrors: 2
  aggregateReadiness: INCONCLUSIVE_COVERAGE
```

No real scans ran while authoring this lesson. While `25+30+35=90` reconciles, PPV on the `25+30=55` adjudicated subset does not represent all 90 unless sampled randomly. `180/200` and `6/10` show the pipeline is **not ready for full blocking gates**, even though scanners returned output.

### 13.3. M1 Exit Criteria

- Readable report artifacts with exact source/target provenance.
- Required source/query/route coverage measured with gap owners assigned.
- At least one finding review cycle completed, not unread reports.
- False positives and duplicates classified with rationale.
- Known-unsafe positive fixtures caught by scanners.
- DAST auth/seed controls backed by evidence.
- Dashboards clearly surface `NOT_RUN/INCONCLUSIVE`.
- T0 baseline and defect backlog established.

**If scanner error rates are high or CodeQL extraction misses critical classes, stay in M1 to fix them**; never block merges en masse just because a rollout date arrived.

## 14. Phase M2 — Advisory with Assigned Owners and SLAs

**Goal:** every new logical finding has an owner and review path rather than lingering in raw alert lists.

### 14.1. Flow from Observation to Decision

```mermaid
flowchart TD
    A["Semgrep / CodeQL / ZAP observations"] --> B["Normalize and deduplicate"]
    B --> C["Assign service and security owner"]
    C --> D["Review rule claim and actual evidence"]
    D --> E{"Conclusion?"}
    E -->|"TP"| F["Fix planning + risk priority"]
    E -->|"FP"| G["Reason + safe fixture + rule tuning"]
    E -->|"Unknown"| H["Evidence request + SLA"]
    E -->|"Duplicate"| I["Link to logical root cause"]
    F --> J["Regression tests + comparable retest"]
    G --> K["Rule/model pack review"]
    H --> D
    J --> L["Verified disposition"]
    K --> L
    I --> L
```

### 14.2. Six-Step Triage Rubric

1. **Claim:** what does the tool/rule actually assert (SQLi, unsafe API, header, authorization)?
2. **Source path:** input/entrypoint, propagation, sink, guards, sanitizers, reachable context?
3. **Execution context:** build/revision, configs, deployed target, auth, roles, tenants?
4. **Evidence:** CodeQL `codeFlows` if present, Semgrep exact pattern, ZAP request/response, safe reproducer?
5. **Decision:** TP/FP/UNKNOWN/INCONCLUSIVE against the **claim** and evidence level.
6. **Action:** fix, rule tuning, approved exception, rescan, reviewer owner/SLA.

### 14.3. Why "Cannot Reproduce" Is Not Automatically FP

A code-level SQLi path might not trigger in staging due to a disabled feature flag, an API route missing from the ZAP Context, missing sessions, or a deployed build from a different commit. A DAST 404/401 does not refute a source weakness. Accurate statuses are `VALID_CODE_PATTERN_BUT_DEPLOYMENT_NOT_VERIFIED` or `INCONCLUSIVE_REACHABILITY`, assigned to an owner to gather evidence.

### 14.4. Sampling to Measure Rule Quality

When volume is high, prioritize full reviews of Critical/High per policy while sampling **Medium/Low** across rule families/languages to estimate PPV without selection bias. Separate:

- `PPV_reviewed=TP/(TP+FP)` among adjudicated findings.
- `unresolved_share=UNKNOWN/unique_candidates`.
- `fixture_recall=detected_known_vulnerable/(all_known_vulnerable_in_tested_scope)`.
- `FPR=FP/(FP+TN)` **only when a safe ground-truth corpus exists**.
- Reviewer minutes, time to first review, and dedup cost.

Never extrapolate **production recall** from unknown FNs; never call `FP/(TP+FP)` the FPR.

### 14.5. M2 Exit Criteria

- New findings have owners and stay within critical `time-to-first-review` SLOs.
- Noisy rules have safe negative tests and improvement owners.
- Second-review process exists for high severities or disputed FPs.
- Legacy baseline debt has due dates.
- Risk exceptions have approvers/expiries.
- QA has input/identity fixtures to verify critical risk paths.
- Playbooks for handling false blocks and escalations tested via drills.
- Platform can enable **a small set of gates** without dropping coverage.

## 15. Phase M3 — From Advisory to Bounded Gates

This step triggers the strongest pushback: **shifting decision power** from "advisory notices" to "blocking merge/release." Never flip all findings to blocking at once.

### 15.1. Choosing Reliable Risk Classes First

An early PR gate can block:

- Confirmed new Critical/High findings lacking valid exceptions.
- Required positive fixtures suddenly failing to detect (detector regressions).
- Scanner failures / critical source extraction gaps **per published policy**.
- Unreviewed edits to security rules/exclusions.
- Unreviewed critical candidates exceeding SLA requiring manual approval.
- Secret exposure or confirmed risks falling under incident policy.

Do not block **all raw low-confidence warnings** in an uncalibrated pilot. Until reliable baseline matching exists for "new High," route candidates to `REVIEW_REQUIRED` for human judgment instead of unrecoverable auto-fails.

### 15.2. False-Positive Handling Toolkit

- Review evidence and prove the claim wrong.
- Narrow exceptions to exact rule/finding/source scope if policy permits.
- Record `reason`, reviewer, approver, and expiry (even for FP suppressions if audited).
- Write a safe negative fixture.
- Preserve unsafe positive fixtures.
- Fix the rule/model and re-test against the corpus.
- Avoid blanket-disabling CWE-89/CWE-79 when FPs rise.
- Separate distinct detector claims (structural policy vs taint exploitability).

### 15.3. New-Code Gating Is Not Changed-Files-Only Scanning

Three distinct concepts:

1. **Input-scoped:** scanner analyzes only modified files, risking missed cross-file source/sink paths.
2. **Result-scoped/new findings:** scanner analyzes broad scope while blocking only issues new relative to a compatible baseline.
3. **Incremental computation:** engine safely reuses prior computations with provenance.

Do not lump all three under "incremental scan." If a PR modifies `OrderController` while the sink sits untouched in `OrderRepository`, changed-files-only scanning can miss the SQLi path. M3 should prefer **gating new findings on valid broad coverage**, triggering deep/full scans when shared libraries, security configs, rules/model packs, or dependency/build files change.

### 15.4. M3 Exit Criteria

- Blocking ruleset reviewed by AppSec with positive/negative fixtures.
- CodeQL/Semgrep required sources analyzed on exact SHAs.
- New-vs-existing finding identity stable enough or backed by manual review.
- Gate errors have triage/playbooks; branch protection locks required jobs.
- Risk exception workflow blocks self-approval of criticals.
- Audited rollback exists if a new rule causes mass FPs.
- Staging DAST keeps an owner rather than being skipped because "SAST is green."
- PR developer feedback is clear: **rule, evidence, owner, next action**.

## 16. Phase M4 — Multi-Tier SAST Combined with Authenticated DAST

A mature pipeline does not merely tack ZAP onto the end. It **links source, artifact, deployment, and runtime evidence along the same risk path**, with independent verification checks.

### 16.1. Splitting PR, Main, Scheduled, and Release

| Timing | Checks | Purpose | If Coverage Missing |
|---|---|---|---|
| **PR** | Semgrep reviewed rules, tests, CodeQL per policy | Fast feedback on changes | `REVIEW_REQUIRED` or `INCONCLUSIVE_COVERAGE` |
| **Main** | Full relevant SAST, deep CodeQL, fixture regressions | Catch cross-file and legacy weaknesses | Issue owner + scan freshness |
| **Scheduled** | Full-codebase, model drift, authenticated ZAP | Catch paths unrelated to PRs | Monitor retries/escalation |
| **Pre-release** | Artifact-linked SAST + critical API/DAST checks | Block confirmed flaws pre-release | Hold/approved exception |
| **Post-deploy** | Safe HTTP smoke, headers, identity, and drift | Verify real deployment ingress/config | Response/incident policy |

Never turn on destructive active DAST just because a release job exists. APIs with side effects require isolated synthetic namespaces, rate limits, cleanup, approvals, and rollbacks. When prerequisites are unmet, use **targeted non-destructive assertions** and log limitations.

### 16.2. End-to-End Evidence Flow

```mermaid
flowchart LR
    A["PR source SHA"] --> B["Semgrep / CodeQL"]
    A --> C["Build test artifact"]
    C --> D["Staging deployment\nimage digest + config"]
    D --> E["Authenticated API tests\nZAP proxy evidence"]
    B --> F["Normalize findings"]
    E --> F
    F --> G["Execution + coverage + risk gate"]
    G --> H{"Release?"}
    H -->|"PASS"| I["Deploy with monitoring"]
    H -->|"FAIL / unknown"| J["Fix, review or hold"]
```

If ZAP scans a deployment digest different from the build SAST analyzed, the two reports **do not form end-to-end verification**. Require a rerun on the matching version, or record `INVALID_PROVENANCE`.

### 16.3. Remediation Requires Evidence, Not Just Vanished Alerts

For SQL injection:

- **Pre-fix:** `@RequestParam q` flows into SQL string at `JdbcTemplate.query`; code review confirms source→sink.
- **Patch:** use JDBC prepared/bound values, not quote blacklisting.
- **Regression tests:** special inputs handled as data; normal queries still succeed.
- **Post-fix SAST:** exact new source SHA, required files/rules active, known-unsafe fixture still triggers.
- **Post-fix DAST:** exact deployed build, identity, method, data fixture; response preserves authorization/SQL semantics.
- **Verdict:** `FIX_VERIFIED` strictly within tested scope when mandatory controls pass.

Zero findings due to deleted rules, stale CodeQL databases, or unauthenticated ZAP **is not fix verification**.

### 16.4. Business-Policy Tests Complement ZAP

For BOLA, generic ZAP cannot infer owner relationships. Custom API tests provide the oracle:

```text
An   (VIEWER, tenant Alpha) owns docA
Binh (VIEWER, tenant Alpha) owns docB
Chi  (VIEWER, tenant Beta)  owns docC

An -> docA : ALLOW (positive control)
Binh -> docB : ALLOW
An -> docB : DENY (horizontal authz)
An -> docC : DENY (cross-tenant)
An -> shared docB: ALLOW READ only if grant exists
```

If An cannot read docA due to an expired token, denying An on docB **proves nothing** about owner checks. Gates must verify positive controls before negative assertions.

### 16.5. M4 Exit Criteria

- Artifact digest/source SHA and DAST target linkage valid.
- Authenticated API routes/roles/tenants tested with synthetic data.
- Semgrep/CodeQL required rules/models have positive/negative fixtures.
- Critical fixes verified with comparable source and runtime evidence.
- Scanner errors/target outages cannot produce PASS.
- Full/deep scan freshness governed by SLAs and escalation.
- ZAP scan budgets and rollback/cleanup rehearsed.

## 17. Phase M5 — Policy-as-Code and Continuous Improvement

M5 is not "enable 500 more rules." It is the **capability to evolve tools/rules/models, optimize performance, sustain coverage, and preserve risk decisions**.

### 17.1. Policy as a Versioned Product

- Version-control query packs, Semgrep rules, ZAP scan plans, and thresholds.
- Require reviewers/approvers for edits to exclusions and source/sink/sanitizer models.
- Run positive/negative fixtures on every engine/rule/model change.
- Pin and verify provenance of scanner containers/binaries.
- Monitor full-scan freshness, auth/route coverage, and error rates.
- Separate **mandatory risk enforcement** from **advisory operational metrics**.
- Roll back when mass false positives or tool crashes jam CI.
- Audit exception approvals/expiries; disallow perpetual waivers.
- SRE monitors out-of-band feature flags/config changes that may create new exposure.
- Maintain continuous developer feedback loops, not just monthly security reports.

### 17.2. Feedback Loop

```mermaid
flowchart TD
    A["Confirmed finding or known FN"] --> B["Analyze root cause"]
    B --> C["Patch service"]
    B --> D["Tune rule/model"]
    C --> E["Positive and negative regression tests"]
    D --> E
    E --> F["Protected CI rollout"]
    F --> G["Metrics: TP, FP, fixture recall,\ncoverage, effort, freshness"]
    G --> H{"Detection quality stable?"}
    H -->|"Yes"| I["Expand to more services"]
    H -->|"No"| J["Roll back / investigate"]
    J --> B
```

### 17.3. "Fewer Alerts" Is Not Automatically Better

Tuning a rule to drop 100 alerts to 20 is an improvement if **FPs fall, required TPs/positive fixtures still fire**, and coverage holds steady. Conversely, deleting a custom sink model shrinks alerts while increasing known FNs. Watch:

- Valid logical TP yield, severity, and risk paths.
- False-positive review effort, not just raw counts.
- Known FNs on ground-truth corpora—never guess production recall.
- Required files/rules/queries/routes/identities and parse errors.
- Scanner job failures, p95 latency/runner cost.
- Time-to-adjudication, time-to-fix-verified, expired exceptions.
- Production escapes/verified incidents interpreted carefully.

### 17.4. Measuring Sustainability

A team reaches M5 when no single "AppSec hero" has to read every alert alone, yet **human review retains its place** for ambiguous/high-risk findings. Ownership, SOPs, escalations, onboarding, developer security champions, and transparent metrics remain stable. Automated configs are not proof of secure engineering culture if teams routinely bypass gates.

## 18. Conditional 0–30–60–90-Day Roadmap by Maturity

This is a **hypothetical scenario** for three pilot services; timelines shrink or stretch by staffing and risk. **Exit criteria take precedence over calendar dates.**

### 18.1. Days 0–14: M0, Enabling Safe Scanning

| Task | Owner | Deliverable |
|---|---|---|
| Pilot assets + risk inventory | Engineering/AppSec | 3 services, owners, critical paths |
| Tool/rule profile | AppSec/Platform | Approved versions/modes |
| Source-to-image mapping | Dev/SRE | SHA, build/artifact digest |
| Synthetic test identities | QA/IdP | Two roles/tenant fixtures |
| Runner/artifact security | Platform | Least privilege, ACL, and retention |
| Governance/exception policy | Security lead | SLA, approvers, expiry |
| Rule fixtures | AppSec/Dev | Unsafe positive + safe negative |

Exit: valid scope, known artifacts, full owners, and test oracles.

### 18.2. Days 15–30: M1, Real Shadow Execution

| Task | Owner | Evidence |
|---|---|---|
| Semgrep PR/main nonblocking findings | Platform | JSON + run completion |
| CodeQL Java extraction and queries | Platform/Dev | DB/query coverage and SARIF |
| ZAP safe passive traffic | QA/AppSec | Valid auth and route manifest |
| Normalized findings baseline | AppSec | Raw vs logical finding ledger |
| Scan/review metrics | Metrics/Platform | Coverage, failures, reviewer effort |
| First critical triage | AppSec/Service owners | Evidence + SLA |
| Known unsafe fixtures | AppSec | Detection and parser verification |

Exit: reject ZAP "0 alerts" when touching only `/login`; reject CodeQL 0 when missing critical Java classes.

### 18.3. Days 31–60: M2 Then M3, Advisory and Narrow Gates

| Task | Owner | Evidence |
|---|---|---|
| Triage all blocking candidates | AppSec/Dev | TP/FP/UNKNOWN with evidence |
| Tune highest-cost FP rules | Rule owners | Safe negative + unsafe positive fixtures |
| Legacy debt with owners | Service owners | Risk-tiered due dates |
| Risk exception governance | Risk owner | Approver, scope, expiry, controls |
| Advisory PR review annotations | Platform | Specific rule/evidence/action |
| Pilot narrow gate | Security + Engineering | Readiness review and rollback |
| Test scanner failure behavior | Platform | `SCAN_FAILED` never PASS |
| Developer appeal/playbook | Eng lead | Manual review and escalation tested |

Exit: only high-confidence required checks block new bugs; teams do not need to disable scanners to work.

### 18.4. Days 61–90: M3–M4, Release Evidence

| Task | Owner | Evidence |
|---|---|---|
| Expand vetted blocking rules | AppSec/Platform | Protected branch required jobs |
| CodeQL deep/full scan triggers | Platform | Shared dependencies/rule changes covered |
| Authenticated DAST route coverage | QA | Routes/methods/roles/tenant matrix |
| Source+DAST fix verification | Dev/AppSec | Artifact-linked retests |
| Dashboard scan health & findings | Metrics/Platform | Coverage/freshness/unknowns |
| Config/feature flag change gates | SRE | Block unverified risky exposure |
| Risk owner audit | Governance | Waiver expiry and follow-ups |
| Pilot retrospective | All teams | Measured cost, false negatives, next cohort |

Exit: declared critical risk paths covered, release checks trustworthy, and real rollback capability.

### 18.5. After Day 90: M5 and Selective Expansion

Select the next cohort by business risk/readiness. Never copy Java CodeQL profiles verbatim onto Go/Python or reuse staging credentials across teams. In monorepos, shared auth library changes need reverse-dependency triggers; multi-region/replica deployments need effective config/deployment evidence. Each cohort gets its own baseline and entry/exit gates—never assume "maturity" just because job counts grew.

### 18.6. Sample Readiness Scorecard

```yaml
adoptionReadiness:
  exampleOnly: true
  pilotServices: 3
  currentLevel: M2
  proposedLevel: M3
  checks:
    criticalFilesCovered: UNKNOWN
    mandatoryRulesEnabled: UNKNOWN
    criticalFixtureDetection: NOT_RUN
    reviewersAssigned: true
    riskExceptionsWorkflow: true
    codeqlDbRevisionVerified: NOT_VERIFIED
    dastIdentityControls: NOT_RUN
  decision: DO_NOT_PROMOTE_UNTIL_EVIDENCE
```

True values in examples represent process readiness, not completed scanner/DAST runs. **Never fill all checks with `true` just to open a gate.**

## 19. Defining Clear Decisions Before Enabling Gates

A mature system separates **execution**, **coverage**, **finding adjudication**, **remediation**, and **release policy**. Using only a `PASS/FAIL` column easily turns a scanner crash into "0 vulnerabilities."

### 19.1. Actionable Decision Table

| State | Meaning | CI Action at Required Stage |
|---|---|---|
| `SCAN_FAILED` | Job crash, timeout, malformed/incomplete report | Retry/diagnose; never PASS |
| `INVALID_PROVENANCE` | SHA, artifact, query/ruleset mismatch | Re-run on exact source/config |
| `INCONCLUSIVE_COVERAGE` | Required file/rule/path/route/identity missing | Hold or manual escalation |
| `NOT_APPLICABLE` | Policy classifies inapplicable with evidence | Record rule/owner/reason; do not auto-treat scan PASS |
| `REVIEW_REQUIRED` | Blocking candidate insufficiently labeled | Reviewer triage, SLA/manual hold |
| `FAIL_SECURITY` | Confirmed blocking risk without waiver | Fix then retest |
| `DETECTOR_REGRESSION` | Known vulnerable fixture missed | Fix engine/rule/model |
| `FAIL_POLICY` | Expired exception, wrong scope policy | Risk governance |
| `PASS_WITH_APPROVED_EXCEPTIONS` | Risk remains under approved/bounded waiver | Monitor expiry & compensating controls |
| `PASS_WITH_DECLARED_SCOPE` | Execution + coverage + risk gates pass | Proceed to next stage |

### 19.2. What Does Fail-Closed Mean in Observe Mode?

**M1:** A failed scan clearly reports "scanner failed," opens an incident/ticket, and routes to an owner to fix, though policy may not yet block every PR. Never display "green" security status; overall status can be `OBSERVATION_INCOMPLETE`.

**M3/M4:** When a control is required, missing evidence must **not pass the gate** until valid results or a policy-compliant approval/manual disposition exist. Never use `continue-on-error` without checking outcomes. **Optional informational** scans may remain non-blocking, yet skips/failures must stay transparently visible.

### 19.3. Gate Pseudocode with Provenance and Exception Checks

```javascript
// Illustrative policy logic; NOT a Semgrep, CodeQL, or ZAP API.
function evaluateDevSecOpsGate(run, policy) {
  if (!run.sourceShaValid || !run.artifactDigestValid ||
      !run.rulesetProvenanceValid) {
    return "INVALID_PROVENANCE";
  }
  if (!run.requiredJobsComplete || !run.requiredReportsParsed) {
    return "SCAN_FAILED";
  }
  if (!run.requiredSourceParsed || !run.requiredRulesExecuted ||
      !run.requiredScenariosExecuted || !run.requiredAuthRoutesCovered) {
    return "INCONCLUSIVE_COVERAGE";
  }
  if (!run.knownUnsafeFixturesDetected) {
    return "DETECTOR_REGRESSION";
  }
  if (run.expiredExceptions > 0) {
    return "FAIL_POLICY";
  }
  if (run.confirmedBlockingFindings > 0) {
    if (policy.allowApprovedExceptions &&
        run.allBlockingFindingsHaveValidApprovedExceptions) {
      return "PASS_WITH_APPROVED_EXCEPTIONS";
    }
    return "FAIL_SECURITY";
  }
  if (run.unreviewedBlockingCandidates > 0) {
    return "REVIEW_REQUIRED";
  }
  return "PASS_WITH_DECLARED_SCOPE";
}
```

**Never consume `run.*` populated by PR authors.** Required controls must come from protected policies and trusted scanner/CI/test reports; `NOT_APPLICABLE` needs its own justified branch rather than defaulting to true. Checks like `artifactDigestValid` must also fit the stage: an SAST-only PR without a deployable artifact checks source checkout provenance rather than demanding a fake digest.

### 19.4. Protecting Policy Changes

The following changes require security review and positive fixtures:

- Editing Semgrep ignores, rule severities/IDs, or `nosemgrep`.
- Changing CodeQL query suites or source/sink/sanitizer models.
- Narrowing ZAP route scope or downgrading required active checks to passive.
- Disabling authentication/tenants in API test fixtures.
- Shifting baseline SHAs so "no new issues" appear.
- Disabling required CI jobs or branch protection rules.
- Altering `fail-on` thresholds or exception expiry rules.
- Removing production artifact/config provenance checks.

A PR modifying policy must never run under its own weakened permissions without trusted approval.

## 20. An Illustrative Phased CI Pipeline

### 20.1. M1 Skeleton: Separating Build Tests from Scanner Observation

```yaml
name: sast-observe-pilot

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  java-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
      - name: Run tests
        run: mvn -B --no-transfer-progress test

  semgrep-observe:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - name: Observe stage placeholder
        run: |
          # STUB: install and pin a reviewed Semgrep CLI in real workflow.
          # Run a real approved ruleset, save JSON and inspect errors/skips.
          # Findings advisory in M1; missing scanner = NOT_RUN, never PASS.
          echo "NOT_RUN: replace this stub before claiming SAST coverage"
```

**Crucial note:** `semgrep-observe` above is **only a skeleton and does not actually scan**. Never use it as evidence that M1 has Semgrep running, or promote it to a blocking gate without replacing the stub. In production, pin action dependencies by verified commit digests rather than trusting floating `@v4` tags.

### 20.2. Real Semgrep Command Example Once Ready

```bash
# Run only in an approved repository with pinned CLI and reviewed rules.
semgrep version

semgrep scan \
  --config security/semgrep-reviewed.yml \
  --json \
  --output evidence/semgrep-pr.json \
  src/main/java
```

A real CI launcher must verify tool exit code, JSON parsing, required files, parser errors, skipped targets, ruleset digest, and source SHA. "No findings" means something only in a scan completed across the right scope. In M3, `--error` can align with rule modes/CLI and protected aggregators; verify exact exit-code semantics for your version rather than assuming every nonzero exit is a finding (it may be a scanner error).

### 20.3. CodeQL: PR vs. Main

CodeQL supports GitHub code-scanning integration or CLI depending on license/platform. For Java, verify build/extraction fits Maven/Gradle, real security queries run, and the CodeQL database matches the **exact commit**. Run full/deep queries on main/release if PR fast mode is scoped; shared auth libraries, framework/dependency upgrades, and model pack changes need dedicated deep triggers.

### 20.4. ZAP Stages Cannot Be Just a Docker One-Liner

A proper DAST job must:

1. Deploy an isolated environment from an artifact **with provenance**.
2. Run ready/healthcheck and verify route inventory.
3. Seed synthetic users/tenants/data.
4. Confirm the `/api/me` positive control.
5. Let ZAP capture traffic/scan per the approved plan.
6. Verify route/method/identity/side effects.
7. Parse the report and store redacted evidence.
8. Distinguish findings from `AUTH_NOT_VERIFIED`/`SCAN_FAILED`.
9. Clean up accounts, namespaces, tokens, and session files.
10. Publish a verifiable gate report tied to run/source SHA.

Merely invoking `zap-baseline.py -t ...` against a homepage and saving 0 alerts provides **no proof** protected APIs were checked—especially when SPAs/APIs aren't discovered by the crawler.

### 20.5. M3/M4 Required-Job Architecture

```text
build-and-tests
    -> test-security-fixtures

semgrep-required
    -> validate-rules-input-and-report

codeql-java
    -> validate-db-query-pack-and-sarif

deploy-isolated-staging
    -> authenticated-api-assertions
    -> zap-observation
    -> validate-dast-route-coverage

security-policy-gate
    <- all required outcomes and provenance
    -> PASS / FAIL / INCONCLUSIVE / REVIEW_REQUIRED
```

Never automatically drop `codeql-java` because the job is "too slow" and still give the aggregator a `PASS`. If policy allows a fast PR mode, pair it with main/release full scans **governed by freshness SLAs/owners**, and never call fast PR scans alone a full security assessment.

## 21. Which Metrics Prove Readiness to Increase Automation?

An adoption dashboard should simultaneously display **scope, detection quality, reviewer effort, and remediation outcomes**.

### 21.1. Contextualized Metrics Set

| Dimension | Metric | Question |
|---|---|---|
| Coverage | `required_file_coverage` | Was critical source actually parsed? |
| Coverage | `required_rule_coverage` | Did SQLi/XSS/auth rules run? |
| Coverage | `authenticated_operation_coverage` | Did ZAP/API tests reach protected routes? |
| Detection | `PPV_reviewed` | TP/(TP+FP) on reviewed unique cases |
| Detection | `fixture_recall` | Detected/(all known vulnerable fixtures) |
| Detection | `known_FN_count` | Verified weak paths missed |
| Triage | `UNKNOWN_age_p95` | Are reviewers abandoning hard cases? |
| Triage | `reviewer_minutes_per_TP` | Cost per valuable finding |
| Remediation | `fix_verified_rate` | Were fixes genuinely retested? |
| Risk | `unexpired_approved_exceptions` | Are accepted risks still valid? |
| Operations | `scan_error_rate` | Are tools stable? |
| Operations | `CI_p95_duration` | Feedback latency |
| Operations | `full_scan_freshness` | How old is the latest deep scan? |
| Governance | `policy_change_review_rate` | Are rules/ignores reviewed? |

**Do not use `accuracy=(TP+TN)/total` without a known TN universe.** In production SAST, total undiscovered vulnerabilities are unknown, so never publish global recall/FPR as if ground truth were known.

### 21.2. Sample Calculation

A hypothetical week:

```text
Unique findings:              100
Adjudicated TP:                28
Adjudicated FP:                22
UNKNOWN/INCONCLUSIVE:          50

PPV_reviewed = 28/(28+22) = 56%
Reviewed share = 50/100 = 50%
Unresolved share = 50/100 = 50%

Fixture unsafe cases:          20
Detected:                       18
Known missed:                    2
Fixture recall = 18/20 = 90%
```

These numbers **do not prove** 56% of the entire population are true issues if Highs were reviewed first. "90% fixture recall" holds only for the **20 tested known-vulnerable scenarios**, not 90% of all production flaws. Disclose sampling frames, uncertainty, and missing coverage.

### 21.3. Cost: CI Runtime and Human Effort Differ

Hypothetical example of 40 reviewed findings:

- 12 TP × 40 min review = 480 minutes.
- 28 FP × 18 min review = 504 minutes.
- Total reviewer effort = **984 minutes = 16.4 hours**.
- At a hypothetical rate of `600,000 VND/hour`, reviewer cost = **9,840,000 VND**.
- FP review cost alone = 8.4 hours × 600,000 = **5,040,000 VND**.
- Review cost per TP = `9,840,000/12 = 820,000 VND`.

This calculation covers **only reviewer effort on adjudicated cases**, excluding remediation, CI compute, staging/account setup, backlog, or business risk costs. Never lower known-FN detection targets just to cut review expenses.

### 21.4. Dashboards Must Annotate Definition Changes

When changing dedup policy, moving from alert-level to logical finding-level, or upgrading Semgrep rulesets/CodeQL queries, time series undergo a **break in series**. Store `metricDefinitionVersion`/`rulepackDigest`, annotate charts, and backfill when justified. Never advertise "FPs dropped 70%" if 70% of rules were disabled.

## 22. Readiness Thresholds: Illustrative, Not Universal Standards

Organizations choose pilot thresholds based on risk appetite, regulatory obligations, and team capacity. The thresholds below **are learning examples only**, not mandatory OWASP/NIST standards.

| Pilot Condition | Illustrative Threshold | Required Proof |
|---|---|---|
| Critical files parsed | **100% required inventory** | Config/CodeQL/Semgrep logs |
| Required rules active | **100% required rule IDs** | Effective ruleset manifest |
| Known unsafe fixture detection | **100% mandatory fixtures** | Actual test results |
| Critical auth/route controls | **100% declared mandatory scenarios** | Request/response evidence |
| Scanner report completeness | **100% required runs** | Exit + parsed artifacts |
| New Criticals triaged | Within policy SLA | Reviewer/owner and evidence |
| FP reviewer cost | Within team budget | Hands-on minutes, not elapsed queue |
| Unknown High backlog | Below policy age threshold | Aged records, no silent dismiss |
| CI p95 latency | Within dev experience SLO | Comparable workload/runner class |
| Expired waiver count | **0 allowed on blocking paths** | Governance check |
| Full/deep scan age | Within declared freshness SLO | Source version and scheduler |

**Do not promote M3/M4 solely on a pretty PPV number** when required files/route coverage is missing. Conversely, hitting one severe FP during a pilot warrants rule tuning, not scrapping the entire program.

### 22.1. Guarding Against Goodhart's Law

Rewarding "low false positives" without tracking false negatives incentivizes disabling rules. Rewarding "low PR latency" without tracking deep scan freshness invites dropping cross-file checks. Rewarding "0 critical findings" without tracking scanner errors invites empty CI reports. **Every speed/cost metric must be paired with coverage and detection evidence.**

### 22.2. Every Readiness Review Needs a Devil's Advocate

Promotion reviews should include at least Platform, AppSec, Service owner, and QA (if DAST). Document residual risk, expected workload, rollback conditions, incident processes, and immediate priorities. **Significantly shrinking scope** after enabling blocking must be treated as a reviewed policy change, not "routine CI optimization."

## 23. Security Exceptions: Placed on the Right State Axis

**Suppression/dismissal** only alters display or whether a gate inspects an alert. **False positive** means a claim was proven wrong. **Risk acceptance** means a genuine risk is temporarily accepted. **Verified fix** means the root cause was repaired and verified. These four concepts are not interchangeable.

### 23.1. Standard Exception Template

```yaml
riskException:
  exampleOnly: true
  logicalFindingId: HIGH-LEGACY-SQLI-007
  decision: ACCEPT_TEMPORARILY
  reason: "Verified feature disabled in declared staging deployment"
  scope:
    service: orders-api
    environment: staging
    route: "/api/legacy/search"
    ruleFamily: sql-injection
  evidenceRef: restricted-evidence-abc
  residualRisk: "Enablement or alternate caller could expose code"
  compensatingControls:
    - block-legacy-feature-enable-until-fix
    - route-and-configuration-drift-alert
  owner: orders-risk-owner
  approver: authorized-security-reviewer
  validFrom: "2026-12-07T00:00:00Z"
  expiresAt: "2026-12-21T00:00:00Z"
  reviewTriggers:
    - source-or-artifact-changed
    - feature-reenabled
    - deployment-scope-expanded
  scannerLabel: TRUE_POSITIVE
  remediationState: RISK_ACCEPTED
```

This is a **hypothetical record**; ISO dates are illustrative. Never use in production or assume a waiver is valid. Exceptions must bind to **specific paths/assets/roles/tenants**, rather than disabling an entire rule family company-wide over one tricky finding.

### 23.2. Separation of Duties

For Critical/High, code authors may request a waiver, while an authorized risk owner approves and a security reviewer validates evidence. **No self-approval.** Maintain audit trails, expiry, and re-review triggers when actual exposure shifts. Once expired, gates return `FAIL_POLICY` or manual hold per policy—never auto-renew.

### 23.3. Legacy Baselines Do Not Replace Exceptions

A finding appearing in the T0 baseline **does not mean** every deployment accepted that risk. A baseline only identifies legacy debt with owners and SLAs; releasing with a confirmed critical flaw can still be policy-blocked even if "existing."

## 24. Securing the Pipeline and Scan Outputs Themselves

Scanners regularly read source code, dependency manifests, sometimes build secrets, and HTTP traffic. Poorly designed, the security program itself introduces new risks.

### 24.1. Key Trust Boundaries

- **Untrusted PR code:** build scripts, dependencies, and tests may run unexpected commands; never mount production credentials or privileged Docker sockets.
- **CI tokens:** use least-privilege, short-lived scoped credentials; never print to logs.
- **Caches:** dependency caches can be reused carefully; never let fork PRs poison caches trusted by protected branches.
- **CodeQL/Semgrep artifacts:** contain potentially proprietary source paths/traces; enforce storage ACLs/TTL.
- **ZAP sessions/history:** may contain Authorization headers/cookies/PII; redact, restrict access, and dispose properly.
- **Network:** DAST allowlists exact origins; never spider external redirects out of scope.
- **Tools and rules:** pin approved binaries/containers, review downloaded rulepacks, verify update provenance.
- **SARIF ingestion:** scanner data may hold snippets; validate schemas and never execute reported content.
- **Manual overrides:** audit actor, reason, expiry, and scope.
- **Metrics:** never publish details of unpatched vulnerabilities onto public dashboards.

### 24.2. Separating Review Runners from Deployment Credentials

A workflow checking untrusted forks only needs a runner with `contents: read`—not staging deploy rights or global vulnerability write access. Authenticated DAST jobs should run after building trusted artifacts into private staging using scoped QA test credentials, isolating secrets from untrusted PR contexts. Never use `pull_request_target` on fork code with privileged tokens without a full threat model.

### 24.3. Practical Report Retention

Retain enough evidence for triage/forensics per policy while avoiding indefinite stockpiling of raw HTTP sessions. Keep structured findings, hashes, source revisions, and links to restricted artifacts. Handle PII/secrets per data classification; dashboard viewers should not get full trace access by default.

## 25. Tailoring Rollout by Team Scale and Product Archetype

No single pipeline template fits every team. **The maturity progression is identical in evidence**, while schedules, tools, owners, and scopes must fit reality.

### 25.1. Small Team: One Spring Boot API, One Owner

**Hypothetical context:** 5 developers, one Java/Spring API, Maven, staging with synthetic H2/DB, stable CI, no full-time AppSec.

Priority roadmap:

1. Pick 10–20 critical risk paths (SQLi, auth/owner checks, file access).
2. Start reviewed Semgrep rules in PRs at M1; app champion triages weekly.
3. Run CodeQL scheduled/main first, verifying database extraction.
4. Add HTTP integration tests with two principals/one tenant, plus ZAP passive staging.
5. Gate only new confirmed Critical/Highs and key regressions once triage stabilizes.
6. Combine security champion + external AppSec review for high-risk cases without building a complex SOC.
7. Keep a minimal dashboard: coverage, new findings, unknowns, time-to-review, fixture detection.
8. Review rule noise and open risk debt monthly.

**Trap:** one person writing rules, marking FPs, and approving risk waivers; lacks separation of duties and makes decisions hard to defend.

### 25.2. Multi-Module Java/TypeScript Monorepo

**Hypothetical context:** 20 services sharing `auth-common`, one TS SPA, multiple Maven packages, shared CI.

Priorities:

- Inventory reverse dependencies of shared security libraries.
- Trigger base/full SAST scans when shared authorization, SQL helpers, or scanner models change.
- Fast PR scans save time, yet never treat changed-files-only as full taint coverage.
- Build CodeQL databases/extractions per relevant build target; never reuse a DB from another SHA.
- Scope Semgrep rule roots by language while keeping critical entrypoints/sinks covered.
- Run ZAP/API tests per service deployment/route inventory rather than scanning one ingress and assuming 20 services are covered.
- Dedupe by logical root cause while keeping source/tenant context.
- Track p50/p95, runner minutes, and reviewer cost as parallelism grows.

**Trap:** 100% of changed files scanned, yet cross-file dataflow from a shared library into another service's sink goes unseen.

### 25.3. Multi-Team Organization with Compliance

**Hypothetical context:** 15 product teams, regulated data, multiple deployment regions, documented release controls required.

Priorities:

- Central policy baseline for required checks, evidence schemas, and exception governance.
- Teams write product-specific business authorization tests rather than waiting for a generic DAST scanner to learn every policy.
- Controlled rulepack/model updates backed by a shared test corpus and rule-family owners.
- Dedicated service onboarding checklists and maturity scorecards.
- Protected branch/release gates, signed/traceable artifacts, source-to-deployment attestation.
- Drill-down security dashboards with ACLs protecting sensitive details.
- Monitoring out-of-band configs/features and waiver expiries across environments.
- Periodic readiness reviews rather than judging all teams by one illusory coverage number.

**Trap:** a central mandate of "Semgrep 0 High = PASS" pushes teams to hide legacy debt or disable rules while ZAP lacks login and CodeQL extraction is incomplete.

### 25.4. Legacy System Lacking Test Environments

**Hypothetical context:** Java 8/older framework, non-deterministic build, staging tied to customer DB, no safe DAST target.

**Do not:** turn ZAP active scanning onto production just to generate metrics and gate releases from it. Instead:

1. Start with read-only source inventory and reviewed Semgrep rules.
2. Assess build/tool compatibility and transparently record coverage gaps.
3. Create synthetic fixtures or an isolated test replica without copying raw customer DBs.
4. Prioritize manual review on critical paths while stabilizing CI.
5. Build minimal integration tests for top risks; never wait for a perfect suite before fixing confirmed vulnerabilities.
6. Introduce targeted ZAP/API checks only once synthetic staging exists.
7. Charter a build/extraction improvement project with an owner/SLA.
8. Never call the team "M4" just for having an SAST dashboard; maturity requires evidence.

### 25.5. Mobile Clients, APIs, and Third-Party SaaS

With mobile clients or external SaaS, internal SAST does not cover third-party servers. DAST may scan only targets within **contractual/authorized scope**. Supplement with contract tests, API security requirements, SBOM/SCA, and vendor assurance rather than scanning unauthorized SaaS. If features depend on external auth/IdPs, QA needs sanctioned test tenants and credentials.

## 26. Runbooks: When Automation Fails or Causes Side Effects

### 26.1. New Scanner Hangs CI

**Symptom:** CodeQL global queries time out, PR queues back up, merges stall.

**Responsible response:**

1. Pinpoint whether the bottleneck is queue, build extraction, query runtime, RAM/IO, or report upload.
2. Measure p50/p95 on comparable workloads and runner classes.
3. Preserve required security controls; tune resource allocation, module splitting, and tool/dependency caching.
4. Run scheduled deep scans with SLAs/owners if policy permits PR fast mode.
5. Enforce manual holds or approved fallbacks if release-required deep evidence is missing.
6. Never turn off SQLi query suites or reuse stale DBs just to cut latency.
7. Log incident records and who approved gate policy changes.

### 26.2. New Rule Triggers Hundreds of False Positives

**Symptom:** After a Semgrep rulepack update, High alerts jump 10x on unchanged code.

**Investigation:** Compare old/new ruleset digests, matched source claims, engine versions, input scopes, and reviewer samples. Run unsafe/safe fixtures to isolate the noisy rule family.

**Valid rollback:** Revert **only that rule update** to the prior vetted version, log a change record, keep mandatory critical rules covered, and file a rule-tuning issue. Never apply a blanket `ignore all high`. Any genuinely Critical new discoveries must still be handled separately before rollback if policy requires.

### 26.3. ZAP Accidentally Causes Side Effects in Staging

**Symptom:** Staging DB floods with records, unsandboxed emails send, rate limits trigger, or load spikes.

**Response:**

1. Trigger the kill switch immediately to stop the ZAP job/scan policy.
2. Restrict/lock test credentials and route permissions.
3. Triage side effects and verify production was untouched.
4. Clean up **exact run namespaces/fixture IDs** without deleting unrelated resources.
5. Review the automation scan plan, API definitions, exclusions, and rate/concurrency limits.
6. Add dry-run/safe request corpora, rollback, and re-approval before re-enabling.
7. Keep security finding evidence separate from the operational incident; never delete audit logs.

### 26.4. ZAP Reports 0 Because Authentication Failed

**Symptom:** ZAP hits `/api/me` and gets `401`, yet reports 0 alerts.

**Action:** Mark `AUTH_NOT_VERIFIED`; fix session/token injection, roles, tenant data, redirects/CSRF, and readiness—never report `PASS`. Run positive controls before negative authz tests and store redacted identity assertions.

### 26.5. CodeQL Misses Java Classes After a Dependency Change

**Symptom:** Database builds, yet generated Spring handlers or repositories are absent.

**Action:** Inspect source roots, build profiles, annotation processors, query suites, and extraction logs. Mark `INCONCLUSIVE_COVERAGE`, fix the extractor, and re-run. Never mistake vanished SQLi findings for remediation.

### 26.6. Baseline Mismatch Makes Every Issue Look "New"

**Symptom:** Renamed files, shifted PR base SHAs, or changed rule IDs cause gates to block waves of old findings.

**Action:** Check trusted merge-bases, source revisions, fingerprints/identity grouping, and ruleset compatibility. Mark `BASELINE_INCOMPATIBLE` and use reviewer-controlled exceptions/manual holds while restoring comparable mappings. Never arbitrarily move base SHAs to wipe out issues.

### 26.7. Accepted-Risk Exception Expires or Context Shifts

**Symptom:** A real SQLi previously accepted while feature-flagged off gets enabled in a config dashboard.

**Action:** Policy blocks enablement/release, notifies the risk owner, verifies current exposure, and requires root-cause remediation and retesting before enabling. Never auto-renew waivers or label FP. If already exposed, follow incident response.

### 26.8. Multi-Day Tool Outage

If a scanner vendor/service is down, never pretend all security gates passed. Pick one explicit **governed fallback**: an approved trusted local scanner version, logged manual critical review with risk sign-off, or holding the release. Every fallback requires an expiry, impacted assets, and an owner—never perpetual policy bypasses.

## 27. Case Study: From 240 Alerts to a Trustworthy Gate

### 27.1. Hypothetical Context

Three services:

- `orders-api` Java/Spring with an SQLi code path.
- `frontend-spa` TypeScript with a DOM sink heuristic.
- `document-api` needing same-role owner/tenant authorization.
- Staging uses a synthetic H2/test DB with ZAP behind an HTTP proxy.
- Developers previously ignored reports due to excessive duplicates.

Week 1 M1 shadow scan yields:

| Metric | Hypothetical Value | Meaning |
|---|---:|---|
| Raw observations | 240 | Includes duplicates |
| Unique logical candidates | 90 | Triage population |
| Adjudicated TP | 25 | Claim proven |
| Adjudicated FP | 30 | Claim false |
| UNKNOWN/INCONCLUSIVE | 35 | Insufficiently reviewed |
| PPV among reviewed | 45.5% | `25/(25+30)` |
| Known unsafe fixtures | 12 | Bounded corpus |
| Detected unsafe fixtures | 10 | Fixture recall 83.3% |
| CodeQL critical Java files | 180/200 | Extraction gap |
| Authenticated ZAP routes | 8/10 | DAST gap |

**Conclusion:** Cannot declare "scanner readiness PASS." Fix the 20 missing critical files, 2 ZAP routes, and known FNs before opening full blocking gates. The 25 TPs confirm valuable rules; the 30 FPs pinpoint tuning work. Notice `25+30+35=90`, never turning raw 240 into 240 vulnerabilities.

### 27.2. M1→M2 Actions

- Review top High/Critical candidates; do not auto-mark the 35 UNKNOWNs as FP.
- Group FPs by Semgrep structural / CodeQL taint / ZAP passive.
- Refine syntax/rule models and add negative fixtures while keeping all 12 positive scenarios.
- Fix CodeQL build/extraction to capture required Java methods.
- Fix ZAP auth/session/route manifests and verify A→A/B→B positive controls.
- Establish owners, risk priorities, remediation due dates, and approved risk exceptions.
- Track weekly triage effort and backlog age.
- Record scanner/source/target provenance.

### 27.3. Trial M3: Gating a Small Risk Subset

The team selects **SQLi into raw JDBC sinks** backed by reliable source/sink tests plus one authorization regression case. The gate blocks only new confirmed/critical candidates per policy without disabling old scanner results. Semgrep/CodeQL still scan required source, positive fixtures pass, and JUnit/DAST controls pass before high-risk changes merge. User-facing failures show clear messages and owners instead of just a `red X`.

### 27.4. Hypothetical Results After One Tuning Cycle

Suppose after 4 weeks:

| Metric | Before | After | Counts as Improvement? |
|---|---:|---:|---|
| Raw observations | 240 | 150 | Check duplicates/scope first |
| PPV reviewed | 45.5% | 66% | Valid only on comparable samples |
| Unsafe fixtures detected | 10/12 | 12/12 | Yes, if same corpus/tool claim |
| CodeQL required files | 180/200 | 200/200 | Yes, with parser/extractor proof |
| Authenticated ZAP routes | 8/10 | 10/10 | Yes, with positive controls |
| Reviewer time per TP | 75 min | 48 min | Yes, if same case mix and boundaries |
| Critical unresolved past SLA | 8 | 1 | Helpful, yet 1 remains |
| Expired risk waivers | 0 | 0 | Governance met, doesn't cover all risk |

After-data is **hypothetical**, not live execution output. Dropping raw counts alone never proves a better detector. Judge readiness by **coverage integrity, fixture detection, ownership, gate behavior, and risk acceptance**, not merely rising PPV.

### 27.5. Counter-Example in the Case Study

A reviewer spots a High SQLi from CodeQL while ZAP reports nothing. The developer claims "false positive." Investigation reveals ZAP only hit the homepage without logging in. The right verdict is **CodeQL candidate needing source review + ZAP AUTH/ROUTE coverage gap**, not CodeQL FP. Once QA builds a synthetic authenticated test, they can confirm runtime behavior or verify whether the route is absent in staging; if deployments/feature flags differ, document reachability limits.

## 28. Practical Exercises on Roadmaps and Automation Decisions

### Exercise 1 — Distinguishing Maturity Levels

A team has a Semgrep job whose output omits source SHA, nobody reviews it, and exit codes are ignored by default. Is the team truly at M1? List what is missing.

### Exercise 2 — Choosing a Pilot

You have three projects: a docs-only repo, a payment API without staging, and a Spring API with synthetic H2 and an engaged owner. Propose pilot ordering and non-negotiable risk controls.

### Exercise 3 — Alert Count vs. Vulnerability Count

Semgrep produces 50, CodeQL 30, and ZAP 20 observations; deduplication yields 12 root causes. Which numbers belong on dashboards to separate report volume from logical findings?

### Exercise 4 — SAST/DAST Disagreement

CodeQL shows a source→sink SQLi path, while ZAP has 0 alerts and the API was unauthenticated. Write a three-sentence conclusion neither dismissing SAST nor overstating DAST.

### Exercise 5 — Structural Rule FP

Semgrep matches `String sql = "SELECT..." + "WHERE..."` though the query binds all values. Identify the rule claim, build a safe negative fixture, and avoid disabling the whole SQLi ruleset.

### Exercise 6 — Cross-File FN

A PR modifies only the controller while the SQL sink sits in an untouched service file. Why can changed-files-only scanning miss it, and when should full/deep scans trigger?

### Exercise 7 — CodeQL Extraction

The database omits generated Spring endpoint classes, yet the report has zero alerts. Explain choosing `INCONCLUSIVE_COVERAGE` and which evidence needs fixing.

### Exercise 8 — ZAP Auth Positive Controls

ZAP receives `401` on all protected APIs. Why can negative BOLA tests not be marked PASS? Design positive controls for two same-role users.

### Exercise 9 — Legacy Baseline

100 old High findings exist, including 5 confirmed reachable Criticals. Can all be waived as "baseline"? Write SLA/owner/exception choices.

### Exercise 10 — New-Code Semantics

Compare input-scoped changed files, result-scoped new findings, and genuine incremental computation. Explain implications for cross-file taint.

### Exercise 11 — Quality Gate Decision

A scanner times out, yet the output parser emits `results: []`. Explain choosing `SCAN_FAILED` over PASS and propose a trusted completion check.

### Exercise 12 — Detector Regression

After a rulepack update, an unsafe SQLi positive fixture goes undetected. Even though FPs fell 80%, is M3 readiness met?

### Exercise 13 — PPV Denominator

You have 20 TP, 10 FP among reviewed findings, and 30 UNKNOWN. Compute reviewed PPV = `20/30≈66.7%` and reviewed share = `30/60=50%`. Why shouldn't 66.7% be extrapolated across all findings?

### Exercise 14 — Confusing FPR

A dashboard labels `FP/(TP+FP)` as "FPR." State the true FPR formula on a safe corpus and explain why a TN universe is needed.

### Exercise 15 — Cost-to-Review

12 TP × 40 min, 28 FP × 18 min, rate 600,000 VND/hr. Compute 16.4 hours, 9,840,000 VND total reviewer cost, and 5,040,000 VND FP effort.

### Exercise 16 — Proper Exception Governance

A risk owner wants to defer an SQLi for 14 days while a feature flag is off. Design evidence, approvals, expiry, scope, and block-on-enable controls.

### Exercise 17 — Active DAST Side Effects

Staging has an endpoint sending real SMS. Should ZAP active scan run across the whole API? Propose isolation/mocking, excluded methods, approvals, and rollback.

### Exercise 18 — Runtime Artifact Mismatch

SAST scanned SHA A while ZAP tested an image from SHA B. Under what conditions can `FIX_VERIFIED` be declared end-to-end?

### Exercise 19 — CI Failure Mode

`continue-on-error: true` leaves PRs green even when Semgrep fails to install. Design observe mode to separate scanner execution failures from finding advisories.

### Exercise 20 — Review Readiness

Tool coverage is 100%, yet no reviewer or exception owner exists. Should you promote M2→M3? Propose accountable owners and escalation.

### Exercise 21 — PR Trust Boundary

Fork PRs execute potentially malicious Docker build scripts; the workflow uses a write token and production registry secret. Propose a least-privileged workflow architecture.

### Exercise 22 — Metrics Gaming

A team cuts High alerts from 60 to 4 by disabling 90% of rules. List mandatory companion metrics required before claiming improvement.

### Exercise 23 — Baseline Mismatch

A file rename and query pack change make 100 old alerts appear new. How should finding identity, trusted merge-bases, and comparability be handled?

### Exercise 24 — Out-of-Git Governance Changes

SRE toggles a feature on a config dashboard without a PR. Is an M3 PR gate enough? Propose admission/change controls and monitoring.

### Exercise 25 — DAST Coverage Matrix

You have 10 protected API operations, yet ZAP visits only 7 and user B's session expires. Pick the status and steps needed for M4 readiness.

### Exercise 26 — Maturity for a Legacy Service

An older Java framework fails to compile inside the scanner runner, and staging holds customer data. Build a safe M0→M2 roadmap before DAST.

### Exercise 27 — Comparing Two Rule Versions

R1 catches 23/25 unsafe fixtures with 12/40 safe FPs; R2 catches 24/25 unsafe with 5/40 safe FPs. Compute fixture recall, FPR, and PPV on the same corpus, and state production limitations.

### Exercise 28 — Release Exception Expiry

A waiver expired, yet the branch gate still passes because the parser ignored the date. Design tests for UTC/time-zone expiry, approvers, and manual holds.

### Exercise 29 — 90-Day Roadmap

Choose a hypothetical service. Write deliverables for days 0–14, 15–30, 31–60, and 61–90, plus exit criteria and downgrade triggers.

### Exercise 30 — Go/No-Go Memo

Write a readiness memo (max 12 sentences) covering: scan mode, exact SHA, critical coverage, known FNs, FP backlog, reviewer cost, DAST identity/routes, risk exceptions, gate behavior, owners, and a **GO/HOLD/INCONCLUSIVE** recommendation. Never fill fake results as actuals.

## 29. Handoff Checklist: Increasing Automation Without Losing Detection

### 29.1. Before Enabling Scanners

- [ ] Owners defined per repository/service and risk authority.
- [ ] Languages, frameworks, build/extraction profiles, and generated code inspected.
- [ ] High-value source→sink risk paths identified.
- [ ] HTTP routes, API methods, roles, tenants, and non-HTTP entrypoints inventoried.
- [ ] Authorized DAST environment, synthetic fixtures, and safe resets selected.
- [ ] DAST allowlist/rate/side-effect budgets approved.
- [ ] No production/customer credentials exposed to untrusted PR workflows.
- [ ] Scanner binaries/rulesets reviewed and pinned.
- [ ] Restricted report storage and data retention policy in place.
- [ ] Source SHA/build digest mapping established to reconcile SAST–DAST.
- [ ] Negative/positive controls built for at least priority risk paths.
- [ ] Communication channels across AppSec/Dev/QA/Platform and incident escalation ready.

### 29.2. M1 — Quality Shadow Observation

- [ ] Real Semgrep scan ran over exact source roots.
- [ ] Semgrep effective rules/engine/mode/version logged.
- [ ] Parser warnings/skips/ignored files never hidden.
- [ ] CodeQL database tied to exact commit and build settings.
- [ ] Critical Java classes/methods extracted.
- [ ] CodeQL query suite/model pack loaded and executed per policy.
- [ ] SARIF/JSON results parsed completely, no stale outputs.
- [ ] ZAP observed exact app build and known API routes.
- [ ] ZAP user session/identity positive controls PASS or gaps logged.
- [ ] ZAP passive/active distinction explicitly recorded.
- [ ] Never equate "0 alerts" with "secure application."
- [ ] Raw observations → logical findings ledger maintained.
- [ ] Duplicates never automatically labeled FP.
- [ ] Scanner error state kept independent from finding counts.
- [ ] Expected lab results never copied into actuals.
- [ ] Coverage gaps surfaced on dashboards with owners and SLAs.

### 29.3. M2 — Triage and Coordination

- [ ] Every logical finding has an owner, status, and next action.
- [ ] Rule claim clarified before deciding TP/FP.
- [ ] CodeQL paths inspected when present in SARIF.
- [ ] SAST code weaknesses and DAST runtime proofs not collapsed into one claim.
- [ ] FPs backed by reasons/evidence and appropriate reviewers.
- [ ] UNKNOWN/INCONCLUSIVE never silently flipped to False Positive.
- [ ] Unreviewed critical findings governed by `time-to-first-review` SLAs.
- [ ] Known FNs logged from independent fixtures/manual evidence.
- [ ] Never call zero known FNs with zero tests 100% recall.
- [ ] Samples reviewed across rules/severities to reduce selection bias.
- [ ] Legacy backlog carries risk classes, owners, and due dates.
- [ ] Risk acceptance separated from suppression/fix/FP.
- [ ] Accepted-risk exceptions include approvers, expiry, and exact scope.
- [ ] Triage playbooks cover CodeQL extraction, Semgrep FPs, and ZAP auth gaps.
- [ ] Reviewer effort metrics separate queue latency from runner cost.

### 29.4. M3 — Narrow Blocking Gate

- [ ] Only vetted blocking rules and clear severity/risk policies enabled.
- [ ] Required rules/models have unsafe positive and safe negative fixtures.
- [ ] Changed-files-only never advertised as full taint coverage.
- [ ] Deep/full scans trigger on shared auth/dependency/build changes.
- [ ] New-finding matching uses compatible baselines and logical root causes.
- [ ] Tool/ruleset/source SHA have trusted provenance.
- [ ] Scanner errors, parse failures, and corrupted reports never PASS.
- [ ] Branch protection enforces mandatory jobs and prevents skipping.
- [ ] Reviewer/manual holds exist for disputed blocking candidates.
- [ ] Exceptions approved by authorized roles; no self-approval.
- [ ] Rollback plan ready if a rulepack triggers mass FPs.
- [ ] Developer feedback cites exact rule/evidence/owner/remediation link.
- [ ] Disabling a security check treated as an audited, reviewed policy change.
- [ ] Never disable an entire CWE/rule family over a few FPs.
- [ ] Critical risks still escalate even while pipelines are advisory.

### 29.5. M4 — DAST/CI/CD Release Evidence

- [ ] Test artifact/image digest matches the source SHA checked by SAST.
- [ ] Staging deployment records exact config/flag state.
- [ ] ZAP sent required requests rather than spidering only landing pages.
- [ ] Authentication positive controls verify valid identities.
- [ ] BOLA tests include same-role cross-owner/tenant negative controls.
- [ ] API HTTP 200 checks response semantics; GraphQL `errors` never ignored.
- [ ] No active scans on production or out-of-policy side-effecting endpoints.
- [ ] DAST timeouts/unreachable targets/auth errors never become security PASS.
- [ ] SQLi patches use prepared/bound values, regression tests, and comparable rescans.
- [ ] Zero Semgrep/CodeQL findings not caused by ignored required files/rules.
- [ ] Known-vulnerable fixtures still fire after patches/rule updates.
- [ ] Production/staging config drift and canary exposure monitored within scope.
- [ ] `Fix-verified` granted only with necessary code + test + runtime evidence.
- [ ] Runbook exists to hold releases when required evidence is missing.
- [ ] ZAP sessions, credentials, and synthetic namespaces cleaned up.

### 29.6. M5 — Operations and Feedback

- [ ] Track reviewed PPV with numerators/denominators and sampling schemes.
- [ ] Known FN/fixture recall tracks corpus version and capability scope.
- [ ] FPR used only with TN ground truth—never call FP share the FPR.
- [ ] Required file/rule/route coverage measured and guarded against silent drops.
- [ ] Track scanner error rates, full-scan freshness, and job p95 durations.
- [ ] Reviewer hands-on minutes and cost per verified TP have clear boundaries.
- [ ] Risk exception expiries and config-change triggers checked automatically.
- [ ] Rulepack/QL model/ZAP add-on changes governed by change control and fixtures.
- [ ] Dashboards support finding drill-down without exposing secrets/PII.
- [ ] Retrospectives conducted on verified production escapes/FN cases.
- [ ] Capacity planned for AppSec reviewers and QA test identities.
- [ ] SRE/platform can roll back one rule update without disabling all required gates.
- [ ] Every new service has a readiness checklist and owner.
- [ ] Never advertise "secure by default" merely because CI runs many security jobs.
- [ ] Coverage, quality, review cost, and developer latency always viewed together.

## 30. Readiness Self-Assessment Scale and Decision Template

### 30.1. 100-Point Readiness Scoring

| Category | Max | Required Evidence |
|---|---:|---|
| Asset ownership/critical paths | 10 | Inventory, owners, risk ranking |
| Safe environments/credentials | 10 | DAST scope, test account and data controls |
| SAST execution/provenance | 15 | Semgrep/CodeQL versions, SHA, source coverage |
| Detection fixtures/model quality | 10 | Unsafe/safe expected-vs-actual tests |
| DAST/auth/API route coverage | 10 | Positive controls, HTTP/role/tenant matrix |
| Finding triage/legacy baseline | 10 | TP/FP/UNKNOWN, dedup, SLAs |
| Risk exceptions/governance | 10 | Owner/approver/expiry/rollback |
| CI policy/branch protection | 10 | Gate tests, fail-closed execution |
| Metrics/effort/freshness | 10 | PPV denominator, known FN, p95, costs |
| Documentation/change management | 5 | Playbooks, reviews, and training |
| **Total** | **100** | **Real evidence, not self-declared checkboxes** |

High scores **never compensate** for missing a core required security control. For instance, scoring 92/100 while CodeQL misses critical files or ZAP skips required auth controls cannot pass M4 readiness. "Passing" columns must be verified by reviewers against actual CI logs/evidence.

### 30.2. Go/No-Go Questions

1. Does the scanner source target match the PR SHA?
2. Are tool versions/rulesets/query packs known and approved?
3. Were required sources/rules/queries actually analyzed?
4. Do positive vulnerable fixtures still fire?
5. Were blocking FPs reviewed with rationale?
6. Are high-risk UNKNOWNs aging past SLA?
7. Does the CodeQL DB/extractor cover all required Spring components?
8. Did DAST run against the exact deployed artifact or a different build?
9. Do DAST sessions/users/tenants have positive controls?
10. Were required API operations visited/tested?
11. Are there unfixed critical confirmed risks or expired waivers?
12. Do accepted risks have owners/approvers/expiries/compensating controls?
13. Does a failed scanner job pass at any stage?
14. Do developers blocked on a PR know who reviews and how to respond?
15. When upgrading tools/rules, do rollback and drift monitors exist?
16. If feature flags toggle outside Git, who blocks unverified exposure?
17. Are CI latency and human review impact within budget?
18. Is evidence containing tokens/PII protected and cleaned per policy?

### 30.3. Sample Readiness/Go-Live Memo

```yaml
devSecOpsPromotionDecision:
  exampleOnly: true
  service: orders-api
  sourceRevision: TO_FILL
  proposedMaturity: M3
  assessmentDate: TO_FILL
  required:
    semgrepExecution: NOT_RUN
    codeqlExecution: NOT_RUN
    criticalSourceCoverage: NOT_VERIFIED
    knownVulnerableFixtures: NOT_RUN
    falsePositiveTriage: NOT_VERIFIED
    unreviewedHighCases: UNKNOWN
    artifactProvenance: NOT_VERIFIED
    dastRequiredAtThisStage: TO_DEFINE_BY_POLICY
    branchProtectionGate: NOT_VERIFIED
    approvedExceptions: []
  human:
    appsecOwner: TO_ASSIGN
    platformOwner: TO_ASSIGN
    serviceOwner: TO_ASSIGN
    riskApprover: TO_ASSIGN
  measurement:
    reviewerMinutes: NOT_MEASURED
    ciP95Minutes: NOT_MEASURED
    fixtureRecall: NOT_ESTIMABLE
    ppvReviewed: NOT_ESTIMABLE
  decision: HOLD_UNTIL_EVIDENCE
  reason: "No completed scanner or coverage evidence in this example"
```

**Never copy a template record and change `decision: GO` without evidence.** This metadata helps learners document auditable decisions; each tool outputs its own format, requiring adapters and trusted reporting pipelines.

### 30.4. Four Conditions Allowing Expansion to More Services

- **Correctness:** controls/rules/fixtures match risk claims.
- **Bounded completeness:** required files/routes/roles are checked and gaps declared.
- **Actionability:** owners/SLAs, prioritization, and exception governance exist.
- **Sustainability:** runtime/reviewer costs stay within capacity, with rollback and metrics.

If one factor drops sharply during expansion, slow the **expansion pace** and fix quality—never cut security detection coverage just to hit service-onboarding counts.

## 31. Conclusion: From Observable Scans to Trustworthy Automation

**A DevSecOps SAST/DAST adoption roadmap does not start with a "Block merge on any High" button.** It starts by **knowing what scanners actually did**, separating source-code weaknesses from runtime exposure, tracking missing coverage, and having humans verify results. Only from that foundation can an organization reliably increase automation:

```text
M0  INVENTORY + SAFE TEST ENVIRONMENT
      ↓
M1  OBSERVE SCANS, SOURCE/ROUTE COVERAGE, BASELINE
      ↓
M2  TRIAGE, OWNERS, EVIDENCE, FP/FN QUALITY, SLAs
      ↓
M3  REVIEWED NEW-RISK GATES + FAIL-CLOSED REQUIRED CHECKS
      ↓
M4  DEEP SAST + AUTHENTICATED DAST + ARTIFACT-LINKED FIX VERIFICATION
      ↓
M5  METRICS, CHANGE CONTROL, AUDIT, DRIFT MONITORING, ROLLBACK
```

**Semgrep** excels at fast feedback and practical rules, yet structural alerts must be read against their claims. **CodeQL** traces source→sink/dataflow, provided database/extraction/query provenance is intact. **OWASP ZAP** observes HTTP behavior on running apps, requiring exact targets, routes, identities, and scan plans. **JUnit/API security assertions** enforce business policies that generic scanners cannot infer. In **CI/CD**, jobs earn blocking authority only after proving execution, coverage, and risk decisions; empty reports, missing credentials, or stale scans are never a security PASS.

A strong team is not one claiming "0 vulnerabilities" daily, but one that **knows what was checked and what wasn't, catches the bugs that matter, handles false alarms properly, fixes root causes, and preserves automation across upgrades**. When data is incomplete, the honest status is **`REVIEW_REQUIRED`/`INCONCLUSIVE`**; only when evidence is complete does automation earn the right to say **`PASS_WITH_DECLARED_SCOPE`**.

## References

- [OWASP DevSecOps Guideline](https://owasp.org/www-project-devsecops-guideline/) — security checks across the SDLC and delivery pipelines.
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — baseline controls and risk-based verification requirements.
- [OWASP Web Security Testing Guide (WSTG)](https://owasp.org/www-project-web-security-testing-guide/) — runtime verification, evidence, auth, and DAST test scope.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — BOLA/BOPLA/BFLA and business-policy API tests.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — query binding and code-level remediation.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — secure development practices, discovery, response, and governance.
- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI scanning, rules, taint, CI workflows, and coverage caveats.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — configuring and testing structural rules.
- [CodeQL Documentation](https://codeql.github.com/docs/) — database extraction, dataflow, queries, packs, and tests.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — sources, sinks, propagation, and barriers.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — database creation/analysis, SARIF, and query suite syntax.
- [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — code scanning analysis, alert workflows, and SARIF.
- [GitHub Actions Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — trust boundaries, tokens, untrusted code, and workflow hardening.
- [GitHub Actions Dependency Caching Reference](https://docs.github.com/en/actions/reference/dependency-caching-reference) — dependency caching and permissions/cross-branch reuse.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — HTTP proxy, passive/active scans, contexts, API import, and automation.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — scan plans/jobs, tests, and reports.
- [SonarQube Server Documentation](https://docs.sonarsource.com/sonarqube-server/) — if the organization also uses Quality Gates/New Code/Security Hotspots.
- [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — rule/result/location/fingerprint/flow reporting.
- [FIRST Common Vulnerability Scoring System](https://www.first.org/cvss/) — severity/risk context and scoring assumptions.

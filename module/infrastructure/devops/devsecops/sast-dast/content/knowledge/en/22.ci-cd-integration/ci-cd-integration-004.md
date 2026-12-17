# Periodic Full Scans to Complement Change-Focused Scans

A pull request (PR) that changes only a few lines can alter the **data flows and security boundaries of the entire system**. For instance, a PR might add a route calling a long-standing vulnerable helper, change an authorization annotation, alter reverse-proxy settings, or upgrade a library so that an analysis rule discovers a new path. If a pipeline scans only modified files or lines, vulnerabilities can still lurk in **unchanged** parts of the codebase. Conversely, running full SAST and deep DAST on every commit can exceed the team's latency and resource budgets.

The standard solution is **two complementary testing loops**:

- **Fast change-focused loop:** runs when a PR opens or updates, prioritizes results near modified code, and keeps feedback short so developers can fix issues immediately.
- **Periodic scheduled full loop (scheduled full scan):** scans the **approved source and application scope** on a schedule, uncovers vulnerabilities outside diffs, applies updated rules, and tests workflows that PR scans do not cover.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. The goal is to use **Semgrep and CodeQL** for static source security analysis (SAST), **OWASP ZAP** for dynamic testing of the running application (DAST), and then **read, verify, and triage alerts**, manage false positives, and integrate both loops into pipelines with clear run conditions, evidence, and quality gates.

**After this lesson, you will be able to:**

1. Explain why change-focused scans are fast yet insufficient to replace full-repository and running-application assessments.
2. Design a risk-based full scan schedule rather than merely setting a cron job and calling it done.
3. Select scopes and profiles for Semgrep, CodeQL, and ZAP across PRs, main branch, periodic schedules, and pre-release.
4. Separate **scope breadth** from **analysis depth**, and passive ZAP scanning from active scanning with side effects.
5. Produce scan session manifests, coverage reports, scanner health, auth health, and cross-run comparison data.
6. Deduplicate findings, distinguish new/existing/fixed issues, and separate baselines/suppressions from risk-acceptance decisions.
7. Handle job failures, missing coverage, unavailable staging environments, and findings of varying confidence using transparent quality gates.
8. Design CI/CD with proper secrets, permissions, resource budgets, and cleanup without turning scheduled scans into data leaks or service disruptions.

> **Safety scope:** The commands and workflows below are conditional examples intended for authorized repositories and staging environments. Do not run active DAST against production, systems with real users, out-of-scope partners, or environments without data-reset mechanisms. A full scan **does not mean** trying every dangerous payload or action; “full” is meaningful only within the declared scope and policy.

## 1. Properly Understanding “Change-Focused Scans” and “Full Scans”

### Change-Focused Scans Have Multiple Variants

Some teams use the same term while referring to different techniques:

| Type | Selection Unit | Strength | Limitation |
|---|---|---|---|
| **Changed-line gating** | Only block findings tied to new/modified lines | Reduces noise from legacy security debt | Findings affected by the PR on unchanged lines may not be blocked |
| **Changed-file scan** | Run rules only on files in the diff | Low resource cost | Misses call paths/sources/sinks in other files; build/config changes may be skipped |
| **Incremental engine analysis** | Engine reuses previously analyzed results/state | Can analyze more broadly without recomputing everything | Depends on engine, cache, models, versions, and configuration |
| **Full scan, PR-scoped reporting** | Scans broadly yet reports/gates only new PR findings | Broad codeflow coverage; developers are not flooded by old debt | More expensive; defining “new” requires a reliable baseline |
| **API smoke / guided journey** | A subset of key routes and journeys | Catches regressions quickly | Does not cover all endpoints, roles, states, and DOM sinks |

**Do not equate** “scanning only changed lines” with “the engine literally analyzes only those lines”. For example, a system may run a **repository-wide** analysis while presenting only findings introduced by the PR. This distinction matters when evaluating false negatives and cost.

### What Does a Full Scan Mean?

For SAST, “full” generally means:

- Analyzing **the entire source/target scope** of the service at the selected commit, without excluding files merely because they are absent from a diff.
- Including all required languages, modules, needed generated sources, build/extraction, and approved rule/query suites.
- Recording metadata for justified exclusions: vendored code, generated files, test fixtures, or third-party snapshots.
- Ensuring build/indexing quality rather than trusting a successful tool exit code alone.

For DAST, “full” should be defined by **API operations, routes, UI states, roles, authentication contexts, environment, and testing policy**. It does not mean “let the scanner probe everything on the Internet” or “crawl every URL infinitely”.

### Quick Comparison

| Criterion | PR/change-focused | Scheduled full |
|---|---|---|
| Timing | On PR/commit changes | Cron, manual trigger, pre-release, or risk events |
| Primary target | Newly introduced changes and related flows | Entire approved source/application scope |
| Goal | Fast feedback, prevent adding new debt | Find legacy debt, regressions, new-rule findings, and coverage gaps |
| SAST | Appropriate Semgrep/CodeQL profile and PR baseline | All modules, fuller rule/query profiles, accurate build |
| DAST | API/browser smoke, sensible passive scan | Broader discovery, multiple roles/states, active scan **if approved** |
| Duration | Short, fits review loop | Can be long; requires budget and capacity |
| Gate | Prioritizes new/directly touched high-confidence issues | Triaged by severity, owner, exploitability, SLA, and backlog |
| Reporting | Compact PR comments or status checks | Dashboards, trends, tickets, release risk assessment |
| Operational risk | Low when scope is constrained | Higher with deep crawl/active DAST; must isolate and control |

## 2. Why Can Diff Scans Miss Bugs?

### 2.1. Cross-File Source-to-Sink Flows

Suppose a new controller calls a long-existing helper:

```java
// NewController.java - changed in PR
@GetMapping("/api/search")
public List<Result> search(@RequestParam String q) {
    return legacySearchService.search(q);
}
```

```java
// LegacySearchService.java - unchanged in PR
public List<Result> search(String q) {
    String sql = "SELECT * FROM items WHERE name = '" + q + "'";
    return jdbcTemplate.query(sql, mapper);
}
```

If only modified files are scanned, the tool may miss the SQL sink in the unchanged file. Broader dataflow analysis or a full scan can identify that the new source connects to the old sink.

**Real fix:** prepared statements and parameter binding, not replacing regex validation on `q`.

### 2.2. Rules/Queries Change While Code Does Not

When the security team updates Semgrep rule packs, CodeQL query suites, framework models, or sanitizer logic, new alerts can surface on code **that has not been edited in years**. If rules only run when files change, those vulnerabilities may never be checked.

### 2.3. Dependencies and Configuration Alter Risk

- A library or runtime is upgraded/reconfigured; old code becomes reachable or behaves differently.
- A new gateway route exposes a previously internal-only endpoint.
- An IAM/feature-flag change lets another role invoke a legacy handler.
- A cache/reverse-proxy change affects every controller.
- An old credential/secret is spotted by a new detector.
- Another service changes its contract so previously trusted input becomes untrusted data.

Not every case is a bug created by the PR, yet each must be evaluated against the **current state of the product**, not file-change history alone.

### 2.4. Stateful and Authenticated DAST

A PR might modify only a template while a bug lives in a legacy admin endpoint, an SPA route visible only after login, or an API requiring a create → submit → approve sequence. Smoke tests that never reach the right state or role will miss it.

### 2.5. Findings Where “Location” Differs from “Cause”

A PR changing an authentication method may allow untrusted data to reach an old `innerHTML` line. The finding sits on an **unchanged line**, yet the vulnerability only triggers when the new flow is enabled. Therefore, quality gates must consider **origin of change, data paths, and affected surfaces**, not line-number comparisons alone.

**Rule:** Zero alerts in a PR scan proves only “nothing found within the successfully executed PR scan scope”, not “the repository is now safe”.

## 3. Two Scan Loops, One Finding Governance Model

```mermaid
flowchart TD
    A["PR / push"] --> B["Fast SAST + contract/authorization tests"]
    B --> C["PR-scoped triage / quality gate"]
    C --> D["Merge to main branch"]
    D --> E["Build + deploy staging"]
    E --> F["Lightweight DAST smoke/passive"]
    D --> G["Scheduled / manual full SAST"]
    E --> H["Scheduled full DAST in isolated staging"]
    G --> I["Normalize + dedupe findings"]
    H --> I
    F --> I
    I --> J["Triage: confirmed / FP / needs verification"]
    J --> K["Ticket + owner + SLA + regression test"]
    K --> L["Fix PR + verify on new artifact"]
```

Both loops should share **a consistent finding identity and triage policy**, though they do not need the **exact same quality gate**.

- PRs can block new high-confidence bugs.
- Full scans can uncover long-standing security debt and create tickets/plans with SLAs.
- A severe, reachable issue with real impact may still need to block a release/rollout even if discovered in a full scan.
- “Not blocking PRs on legacy debt” is **not** a decision to ignore legacy debt; it merely separates developer feedback from risk governance.

### Do Not Equate Status with Severity

A finding marked `HIGH` by a scanner is not automatically exploitable: you must check source, sink, auth preconditions, environment, and compensating controls. Conversely, a `MEDIUM` alert on a public route with cross-tenant impact may take higher priority after verification.

Maintain distinct labels:

```text
CONFIRMED
NEEDS_VERIFICATION
FALSE_POSITIVE
FIXED
ACCEPTED_RISK (with owner + expiry)
SCAN_INCOMPLETE
SCAN_FAILED
OUT_OF_SCOPE
```

A finding that **no longer appears in a new scan** should be marked `FIXED` only after verifying that the tool, queries, and scope still ran properly and a regression test exists—not simply because a file or target was excluded.

## 4. Choosing a Risk-Based Full Scan Schedule

No single cron expression fits every enterprise. Base your cadence on:

- **Exposure:** Internet-facing, sensitive data, payments, admin privileges, or multi-tenant.
- **Change rate:** frequency of PRs, deployments, hotfixes, and releases.
- **Rule and dependency churn:** detector, framework, runtime, and external integration updates.
- **Scan cost:** CodeQL database/build, Semgrep interfile scan, ZAP browser crawl/active scan, staging resources.
- **Impact:** request rate, transaction side effects, queues/email, caches, rate limiters, and fixture reset capability.
- **Evidence freshness:** internal SLAs, audit windows, release cadence, and product alerting.

### Example Schedule Matrix

| Protection Layer | Suggested Trigger | Scope | How Results Are Used |
|---|---|---|---|
| PR SAST | Every PR/update | Evaluate changes, per engine capability | Gate new code and give developer feedback |
| PR unit/integration | Every PR | Known validation/authz/SQL/DOM cases | Pre-merge regression checks |
| Post-deploy DAST smoke | After staging deploy | Core APIs, auth, a few browser journeys | Confirm the deployment remains testable |
| Full Semgrep | Daily or several times/week by risk | Entire repository/priority modules | Full backlog, rule changes |
| Full CodeQL | Daily/weekly by build cost | Full extraction + approved query suites | Broad dataflow and code scanning trends |
| ZAP passive/discovery | Post-deploy or periodic | Staging, allowlisted roles/routes | HTTP coverage, headers, and baseline |
| ZAP active (segmented) | Weekly/per release **if approved** | Isolated staging, endpoints with controlled impact | Deep verification of dynamic surface |
| On-demand full | Post-incident, rule upgrade, major auth/proxy change | By affected area, up to full system | Assess out-of-diff risk changes |

Frequencies in the table are **design suggestions**, not mandatory rules. Some systems need daily full SAST, while other teams must shard by service; for active DAST, safety and scope matter more than forcing nightly execution.

### Event-Driven Triggers Beyond Cron

- Release candidates or before promoting to production.
- Major version upgrades of frameworks, proxies, or authentication providers.
- Addition of new API routes, tenant models, or roles.
- Updates to rule packs, CodeQL models, or ZAP add-ons/policies.
- A critical finding from production, red teaming, or bug bounty.
- After a full scan failed, was skipped, or went stale.
- After build/extraction changes that alter CodeQL scope.

**A schedule does not guarantee a job actually ran and produced useful results.** Track the last successful run, result freshness, and coverage status. Missing reports caused by delayed cron runs or runner capacity shortages are not “0 findings”.

## 5. Define the Coverage Denominator Before Measuring

In SAST, “scan everything” is an ambiguous claim without an **inventory**:

| Component | Coverage Question |
|---|---|
| Repository and branch | Which commit SHA and branch were scanned? |
| Modules/services | Are backend, frontend, workers, and shared libraries all covered? |
| Languages | Are Java/Kotlin, JavaScript/TypeScript, Python, IaC, or other in-scope languages covered? |
| Build extraction | Did CodeQL build the database per the real build, or skip generated/compiled paths? |
| Rule/query suites | Which CWE groups are enabled, and which rules are disabled with justification? |
| Include/exclude | Are `src/test`, generated code, vendor, submodules, or special files skipped? |
| Detector health | Rules executed, errors, unsupported syntax, timeouts, parser errors |
| Secrets/reporting | Are credentials and code snippets redacted before publishing? |

In DAST, the denominator should come from the **API contract (OpenAPI), router inventory, UI states, and owner confirmation**:

| Component | Coverage Question |
|---|---|
| Origin/hosts | Are the exact staging host and API subdomains authorized? |
| API operations | Were critical GET/POST/PATCH/DELETE operations and path templates reached? |
| Roles/tenants | Anonymous, buyer, admin, support, or policy-defined roles? |
| Business states | Draft, submitted, approved, error, empty state, pagination? |
| Authentication | Did sessions and tokens remain valid throughout the scan? |
| SPA routes | Dynamic pages, modals, lazy loading, and JS-triggered API calls? |
| Input classes | Query, path, JSON body, headers, upload, redirect, cookie policy? |
| Output contexts | HTML text, attributes, JSON, DOM, URLs, error pages? |
| Scan exclusions | Are write/delete endpoints, external origins, and live integrations explicitly documented? |
| HTTP health | How many 401/404/409/429/500 responses blocked the scan from reaching targets? |

### Request-Count Coverage Can Mislead

A spider sending 12,000 requests where 90% return `401` has not tested protected functionality. Similarly, Semgrep scanning 100% of files may **fail** to analyze codeflows needing framework modeling; a CodeQL build succeeding does not guarantee every module was extracted.

**Coverage claims are always scoped:** “Analyzed 100% of modules in the full-SAST catalog at commit X with rule profile Y”—not “100% of vulnerabilities were found”.

## 6. Choosing Semgrep, CodeQL, and ZAP Profiles by Loop

### Semgrep

On PRs:

- Fast/high-signal rules for new code: injection, dangerous DOM APIs, hardcoded secrets, auth/permission patterns.
- Depending on engine/product, report only new findings against baseline or scan changed files within limits.
- Test detectors with fixtures to see whether rules catch source/sink flows through wrappers.

On full scans:

- Run broader review rule sets covering framework-specific rules, controllers, DTOs, raw SQL, template output, file uploads, and logging.
- Scan legacy code in scope and detect findings when rules/rulepacks change.
- Record the rule pack version; if the baseline changes, classify new-by-detector rather than blaming the latest PR.

**Caution:** Semgrep rules may be pattern-only or taint mode; cross-file/complex dataflow support depends on engine and version. Never mistake a pattern rule for whole-program analysis.

### CodeQL

On PRs:

- Run broad CodeQL extraction and use code scanning results to prioritize PR-relevant alerts.
- For compiled languages, maintain accurate build/extraction modeling; do not skip modules for speed without recording the coverage gap.
- Do not equate **PR-scoped alerts** with **PR-scoped database extraction**.

On full scans:

- Build databases/extract from the entire required source scope.
- Run the approved security query suite, optionally adding security-extended/custom queries within budget.
- Record commit, languages, database/extraction/build health, queries, and tool version.
- Inspect framework-model changes where updated queries catch legacy code issues.

CodeQL/SARIF can store source locations, codeflows, and sensitive snippets; enforce evidence-handling policies before publishing to broad-access locations.

### ZAP

On PRs or post-deploy:

- Guided API/browser smoke tests for core routes and roles, with passive analysis of authorized traffic.
- Do not automatically active-scan every mutating API simply because OpenAPI exists.
- Seed fixture data and authenticate properly; verify the scanner does not see only the login page.

On full scheduled scans:

- Import OpenAPI and traverse UI routes/SPA states per allowlist.
- Cover authorized roles, tenants, and workflows.
- Run passive scans and **separate active scans** for isolated staging areas with budgets, session handling, and rollback.
- Distinguish operations the scanner could not reach from verified security vulnerabilities.

“Full ZAP scan” as a tool mode name **does not guarantee full application coverage**. Choose strategies based on permissions, route inventory, states, and real behavior.

## 7. Data Model for Both Loops: Findings, Baselines, and States

Normalize outputs across tools so they can be compared and triaged. A finding should include:

```yaml
finding_id: SEC-ORDER-017
tool: CodeQL
rule_id: java/sql-injection
category: SQL_INJECTION
cwe: CWE-89
service: orders-api
artifact: "approved-commit-digest"
environment: staging
source_class: HTTP_QUERY
sink_class: JDBC_RAW_SQL
location_ref: "restricted-source-location"
route_template: "/api/orders/search"
first_seen: "YYYY-MM-DD"
last_seen: "YYYY-MM-DD"
scanner_scope: FULL_SAST
status: NEEDS_VERIFICATION
owner: orders-team
evidence_ref: "EV-RESTRICTED-017"
```

This is an **illustrative schema**, not a real finding. Populate source/sink fields only when evidence exists. Never copy bearer tokens, full requests, secret-containing source snippets, or object data into shared dashboards.

### “Baseline” Has at Least Two Meanings

1. **Technical comparison baseline:** set of findings or commit/scan used as a reference to tell whether an alert is newly observed or pre-existing.
2. **Security-debt acceptance baseline:** recorded set of legacy findings with owners/risk treatments/SLAs that do not necessarily block every PR.

Do not conflate the two. If a finding existed in the technical baseline yet is now reachable on a public route with high impact, it must still be handled by risk. **Skipping because it is not new** is not equivalent to **accepting the risk**.

### What Fields Form a Fingerprint?

An ID or fingerprint can use:

- Tool/rule identity and vulnerability class.
- Service/route or package/framework context.
- Normalized code location, source/sink signature.
- Stable callflow/parameter path.
- Rule/model version so new alerts from detector changes are understood.

**Avoid concatenating raw line numbers or raw URLs alone**: moving code or dynamic IDs creates duplicates, while hashing personal data or tokens risks leaking correlation. For DAST, use **route template + method + input class + issue type + auth context**, never a session ID as a key.

### Interpreting Deltas Across Runs

| Prior Scan | New Scan | Preliminary Label | Action |
|---|---|---|---|
| Absent | Finding present | `NEW_DETECTED` | Triage; check code/rule/coverage changes |
| Present | Still present | `PERSISTING` | Assess SLA and remediation progress |
| Present | Gone | `NOT_REOBSERVED` | Confirm scope/rules/fixtures passed, then verify fix |
| Present, tool failed | No report | `SCAN_FAILED` | Do not mark fixed |
| Present, route unreachable due to login | Not observed | `SCAN_INCOMPLETE` | Fix auth/journey |
| Rule ID renamed | New alert looks identical | `POSSIBLE_REKEY` | Map rule migration |
| Bug visible only when new rule enabled | Absent from baseline | `NEW_BY_DETECTOR` | Triage; do not assume new code |
| Fixed yet regression test fails | No scanner alert | `REOPEN_OR_REVIEW` | Prioritize real behavior |

**Never use “alert disappeared” as an auto-close rule.** Verify the detector is still active, the location remains in scope, and the code actually addressed the root cause.

## 8. Creating a Manifest for Reproducible Scans

A scheduled scan should produce a **secret-free manifest** as evidence:

```yaml
scan_id: full-sec-2026w49-orders-api
trigger: schedule
scan_profile: FULL
service: orders-api
source:
  commit_sha: "approved-commit-digest"
  branch: main
  repo_scope: "all approved source modules"
  rule_pack_ref: "approved-security-rules-version"
sast:
  semgrep:
    mode: full
    ruleset: "team-approved"
    health: PENDING
  codeql:
    mode: full-database
    languages: [java-kotlin, javascript-typescript]
    query_suite: "approved-security-suite"
    extraction_health: PENDING
dast:
  environment: isolated-staging
  deployment_digest: "approved-image-digest"
  tools: [ZAP]
  policy: "approved-passive-and-scoped-active"
  expected_roles: [anonymous, buyer-A, buyer-B]
  expected_api_operations: "API contract reference"
  session_health: PENDING
quality:
  report_schema: "security-scan-summary-v1"
  coverage_status: PENDING
  scanner_status: PENDING
  publication_status: BLOCKED_UNTIL_VALIDATED
owner: appsec-team
```

**Do not use literal versions from this sample manifest as production defaults.** A real system must record verifiable digests/versions of tool binaries, query packs, containers, and API contracts.

### Snapshots Matter

To compare two scans, you must know whether differences came from:

- Code/commit.
- Libraries/runtime/containers.
- Feature flags/proxy configurations.
- Rule packs/query suites/models.
- Authentication/seed fixtures.
- ZAP spider/scan policies and add-on versions.
- Network paths, WAF, rate limiters.
- Target environment and deployment digest.

If everything changed at once, a “new” finding can have many causes; triage using provenance instead of blaming the latest PR.

## 9. Managing Depth/Cost and Sharding Full Scans

A single job does not have to scan an entire monorepo and every web app at maximum depth at once.

### Group by Risk and Cost

| Group | Example | Suggested Frequency | Preconditions |
|---|---|---|---|
| Internet-facing/high risk | Auth, payment, multi-tenant APIs | Frequent full SAST, scheduled DAST | Safe staging, clear owner and SLA |
| Core services | Standard business APIs | Periodic full SAST, targeted DAST | API inventory and sessions |
| Internal tools | Internal utilities | Proportionate to exposure | Do not skip just because “internal” |
| Heavy builds | Java/multi-language monorepo | Matrix/runner budget sharding | Ensure no modules are dropped when sharding |
| Stateful workflows | Order approval, batch jobs | Dedicated staging, fixtures, and caps | Never run on real data |
| Risky active checks | Upload, payment, delete, outbound webhook | Isolated lab with approval only | Do not include in default cron |

**Sharding requires a contract:** if jobs are split by service, a combined manifest must verify **all mandatory shards completed**. A failed shard must never be interpreted as “the service has zero findings”.

### Resource Budgets

- SAST: CPU, RAM, disk for CodeQL database/extraction, build time, and query runtime.
- DAST: requests/minute, concurrency, crawl depth, max URLs, login cycles, API mutations, job polling.
- Staging: fake data, seed/reset, quotas, rate limiting, and protection of external integrations.
- Repository: fetching Git history, submodules, lockfiles, ignore configs, and rulesets.
- Alert pipeline: finding triage volume, deduplication, and notification policy.

### Do Not Overload the Pipeline

- Use **concurrency controls** so two full active DAST scans do not collide on the same fixtures.
- Avoid scheduling heavy scans during release deployments where they distort results or cause downtime.
- Set time budgets and resource limits; exhausting a budget must record `SCAN_INCOMPLETE`.
- If runners lack capacity, shard by module/service/role; never silently drop critical rules without recording the coverage gap.
- Add guards so full scans do not continue after the staging artifact changes mid-run.

## 10. Preparing Full SAST on the Exact Artifact

Before running Semgrep/CodeQL:

1. Select an **exact commit SHA** on the main branch or release candidate; never scan a mutating working tree.
2. Confirm source inventory, languages, modules, and justified exclusions.
3. Select rule packs and query suites by version/digest.
4. For CodeQL, configure build/extraction accurately per language; do not ignore compilation errors that drop modules.
5. Control third-party dependencies, package registries, and build secrets.
6. Run Semgrep/CodeQL; write raw outputs to restricted storage if needed.
7. Validate output files, errors, rule counts, parser failures, query statuses, and module coverage.
8. Normalize findings into the schema and strip snippets/credentials before publishing.
9. Deduplicate against the previous full scan **with the same or compatible scope**, not a narrow PR scan.
10. Attach owner/risk treatment and alerting per policy.

### Semgrep: Illustrative Full-Scan Command

```bash
# Use only in approved repositories and rulepacks.
# "rules/security" is an example directory that must exist in the real repo.
semgrep scan \
  --config rules/security \
  --json \
  --output semgrep-full.json \
  .
```

In real CI, **pin the Semgrep version**, verify engine/rule compatibility, and handle exit status. Some modes exit non-zero for findings only with specific flags/config; **exit code 0 must not be assumed to mean zero findings**. Read the JSON schema and apply a separate policy gate. `semgrep-full.json` may contain code snippets; never upload it directly to public artifacts.

### CodeQL: Coverage Is More Than Queries Finishing

In an illustrative architecture, CodeQL has these phases:

```mermaid
flowchart LR
    A["Checkout exact commit"] --> B["Detect languages/modules"]
    B --> C["CodeQL extraction/database creation"]
    C --> D["Proper build / index health"]
    D --> E["Approved security queries"]
    E --> F["SARIF/findings + diagnostics"]
    F --> G["Sanitize + baseline/dedupe"]
```

A generated SARIF file that **analyzed only 1 of 6 modules** is not an acceptable full scan. Verify extraction quality, build health, query diagnostics, and expected modules. Never copy raw `.sarif` containing source snippets/paths into broad-access tickets.

## 11. Designing Full DAST Without Impacting Real Data

Full DAST is harder than full SAST because the scanner **interacts with a running application** and can trigger side effects.

### Preconditions Before Scanning

- **Environment:** isolated staging, pinned deployment digest, disconnected from real payments/email/webhooks.
- **Permissions:** authorized hosts/origins/paths, roles, endpoints, scan policy, rate budget, and accountable owner.
- **Fixtures:** synthetic accounts for anonymous, buyer-A/B, and support/admin if needed by contract; valid resources.
- **Stateful journeys:** login → list → detail → create/test → verify → cleanup per workflow.
- **Observability:** request correlation IDs, redacted edge/origin logs, metrics, and kill switches.
- **Token/session handling:** proper refresh; never expose live tokens in reports/HARs.
- **Exclusions:** delete endpoints, email senders, payments, external redirects, out-of-scope jobs.
- **Cleanup:** reset the test namespace/database even if the scanner crashes.

### Passive and Active ZAP Are Not the Same

| Profile | Nature | Risk | When to Use |
|---|---|---|---|
| Proxy + passive analysis | Analyzes responses from generated traffic | Lower, though browser-driven traffic can still cause effects | Frequent smoke/CI |
| Spider/AJAX/Client discovery | Crawls to find routes, forms, APIs | Can trigger side-effecting GETs, sessions, logouts, or crawl traps | Controlled scope and depth |
| API import | Builds operation catalog from OpenAPI | Type-valid requests may still lack state/data | Combine with contract and fixtures |
| Active scan | Actively sends mutated requests/payloads | Can write data, add load, lock accounts, or trigger external calls | Approved isolated staging only |
| Manual validation | Picks a finding and reproduces with controls | Depends on tester actions | Confirm/false positive post-scanner |

**Do not treat the name “ZAP full scan” as permission to perform every mutation automatically.** DAST must be defined by system scope, not by a single button.

### Browser-Driven Discovery

SPAs may call endpoints only after login, clicking tabs, or switching states. Full DAST needs realistic browser journeys:

```text
anonymous:
  GET / -> public pages -> authentication entry

buyer-A:
  login (test only)
  GET /api/orders -> select own order ID
  GET /api/orders/{id} -> inspect response
  open detail tab -> JS fetch on-demand
  logout

buyer-B:
  login separately
  GET /api/orders/{id-of-A} -> DENY (authorization control)
```

Do not guess IDs and never test BOLA against nonexistent objects. If protected requests all return 401 due to an expired session, the scan is an **auth coverage failure**, not a good result.

### Controlling the Active Scan Lifecycle

An approved plan must record **duration, rate limit, request cap, concurrency, exclusions, rollback, and who holds stop authority**. If 429/503 spikes, logins fail, or another user's data appears in responses, stop and evaluate; never increase request volume just to “finish scanning”.

## 12. Timezone-Aware Scheduling and Practical Run Conditions

Different CI systems have different scheduling semantics. In **GitHub Actions** (illustrative), `schedule` uses UTC cron expressions, and the workflow must reside on the default branch to trigger per platform behavior. Scheduled jobs can be delayed or skipped under platform limits, so **freshness monitoring** is required rather than relying on cron alone.

Example schedule table for a team working in Vietnam:

| Target Schedule | Example UTC Expression | Meaning |
|---|---|---|
| Sunday 09:17 Vietnam time (UTC+7) | `17 2 * * 0` | Weekly full SAST |
| Wednesday 10:23 Vietnam time | `23 3 * * 3` | Full staging DAST profile |
| Daily 08:31 Vietnam time | `31 1 * * *` | Lightweight validation/report health |

This example **does not account for daylight saving shifts in other regions**. For multi-timezone organizations, state timezone/UTC conversions explicitly in runbooks and configure schedulers/notifications around operational needs rather than writing “run at 9 AM” without a timezone.

### Additional Trigger Conditions

- `workflow_dispatch` or manual trigger to rerun after failures.
- Pre-release or after risky proxy/auth/schema changes.
- After upgrading rule packs or query suites.
- When scan freshness becomes overdue.
- When an active scan batch requires explicit owner approval.

**Do not blindly restart active jobs at all costs.** If staging is shared, check approval/capacity first and resume only after verifying state and cleanup.

## 13. GitHub Actions: Periodic Full SAST Skeleton

The example workflow below illustrates **a full Semgrep scan job feeding downstream steps**. It is not production-ready by itself: versions/actions must be pinned per supply-chain policy, the local ruleset must exist, and the organization must provide the sanitizer and report gate.

```yaml
name: scheduled-full-security

on:
  schedule:
    - cron: "17 2 * * 0"    # UTC: Sunday 09:17 in Vietnam
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: full-security-main
  cancel-in-progress: false

jobs:
  full-semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - name: Checkout default branch snapshot
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install approved Semgrep CLI
        run: |
          # Illustrative: pin exact version in real pipelines.
          python -m pip install semgrep

      - name: Run full SAST for approved repository scope
        run: |
          mkdir -p restricted-output
          semgrep scan --config rules/security --json \
            --output restricted-output/semgrep-full.json .

      - name: Validate scan/report in restricted step
        run: |
          # Policy example: do not publish raw report.
          # Integrate organization parser/sanitizer/gate here.
          test -s restricted-output/semgrep-full.json
```

### Mandatory Workflow Notes

- `actions/checkout@v4`, `actions/setup-python@v5`, and `pip install semgrep` **are not pinned to immutable digests/versions** in this snippet; production pipelines must pin/allowlist vetted versions.
- `rules/security` is an **example path** and must not be assumed to exist in learners' repositories.
- This job illustrates full Semgrep only; **it omits CodeQL, DAST, sanitizers, and real publish gates**.
- `test -s` only checks file existence and **does not prove scan health, valid schema, or secret absence**; validation and policy checks are required.
- When `semgrep scan` fails, the step fails by default; if partial reports must be retained for investigation, handle errors inside the **restricted zone** without marking the scan job passed.
- Gating on findings requires a parser and severity/confidence policy; never assume “semgrep exit 0 = zero findings”.
- For monorepos, verify rulesets, includes/excludes, and repository metadata do not omit modules.
- Do not upload `restricted-output` via `upload-artifact` to everyone with repo read access if it contains snippets/secrets; publish only approved summaries.
- Scheduled runs may differ from the latest PR merge commit. Every finding must record `github.sha` or the actual scanned digest.

This workflow illustrates **orchestration structure**, not a complete copy-paste solution.

## 14. CodeQL Full Analysis: Database/Extraction and Upload Permissions

When adding CodeQL to the periodic full scan schedule, solve **two distinct problems**: whether database/extraction genuinely covers the modules, and **where analysis results are stored/published**.

### Illustrative Task Flow

```text
Checkout exact default-branch commit SHA
    ↓
Detect languages/modules per inventory
    ↓
Setup approved CodeQL CLI/action and query packs
    ↓
Build/extract each module per real project
    ↓
Check database/extractor health, build errors, skipped modules
    ↓
Analyze full scope with security query suite
    ↓
Create SARIF (restricted), validate findings/schema
    ↓
Sanitize or publish through approved code-scanning boundary
    ↓
Normalize + dedupe + triage + coverage report
```

A repository containing Java/Spring and JavaScript/TypeScript may require **two CodeQL databases or a job matrix**. Build-free database creation and build modes vary by language, framework, and CodeQL version; never apply the same build-mode blindly across repositories without verification.

### Sample Job for Discussion with the CI Team

```yaml
# ILLUSTRATIVE SNIPPET, not a standalone workflow.
# Nest under jobs: in a scheduled workflow.
full-codeql:
  runs-on: ubuntu-latest
  timeout-minutes: 120
  permissions:
    contents: read
    # If actually using GitHub code scanning upload, additional permissions
    # and the SARIF publication path must be separately approved.
  strategy:
    fail-fast: false
    matrix:
      language: [java-kotlin, javascript-typescript]
  steps:
    - uses: actions/checkout@v4
      with:
        persist-credentials: false

    - name: Initialize analysis
      uses: github/codeql-action/init@v3
      with:
        languages: ${{ matrix.language }}
        queries: security-extended

    # Build model is an example only; configure appropriately per language.
    - name: Build/extract
      uses: github/codeql-action/autobuild@v3

    - name: Analyze without automatic general publication
      uses: github/codeql-action/analyze@v3
      with:
        upload: false
        output: restricted-output/codeql
```

**Clarifications before use:**

- This snippet illustrates the phases; action syntax, inputs, and build behavior must be **checked against the organization's pinned version** during implementation. In particular, SARIF upload and storage must be verified by testing the real workflow.
- `@v3`/`@v4` tags are not immutable; pin trusted commit SHAs/digests per the team's supply-chain rules.
- `autobuild` may not suffice for multi-module projects, custom generated code, or specialized builds. Use manual build commands with proper dependencies when needed.
- `upload: false` illustrates the requirement **not to publish results broadly before review**. An authorized code-scanning platform may itself be an approved restricted store, yet do not assume every repo member is permitted to read snippets/PII.
- If one language fails in the job matrix, never report full SAST as complete.
- CodeQL results can be uploaded via a separate security pipeline after validation; **never use `continue-on-error: true` to mask query/extractor errors**.
- If CodeQL is unsuitable for a language or current build mode, record `COVERAGE_GAP` and put compensating controls in place instead of claiming 100%.

### PASS Conditions for Full CodeQL

- Exact commit and rule pack.
- All languages/modules in inventory included or reviewed exceptions recorded.
- Build/extraction completed as required, with no ignored critical extractor errors.
- Query suite ran completely and artifacts parse cleanly.
- SARIF/finding summaries do not leak secrets outside authorized boundaries.
- New and existing findings are linked to owners.
- Successful scan timestamp and freshness state recorded.

Workflows must not infer health from **SARIF result count > 0**. A clean codebase can genuinely have zero alerts; conversely, an empty database caused by an extraction error also yields 0 alerts if unchecked.

## 15. ZAP Full Profile: Separating Discovery, Passive, and Active via Policy

For DAST, define clear profiles for each tier:

```yaml
# Conceptual policy configuration, not ZAP Automation Framework syntax.
profiles:
  post_deploy_smoke:
    target: isolated-staging
    authenticated_roles: [buyer-A]
    operations: critical-read-only
    passive_scan: true
    active_scan: false
    request_budget: "small"
  scheduled_discovery:
    target: isolated-staging
    authenticated_roles: [anonymous, buyer-A, buyer-B]
    discovery: [approved-api-import, approved-browser-journeys]
    passive_scan: true
    active_scan: false
    request_budget: "bounded"
  scheduled_scoped_active:
    target: isolated-staging
    approval_required: true
    authenticated_roles: [approved-test-roles]
    discovery: approved-operations
    passive_scan: true
    active_scan: approved-nonproduction-policy
    reset_fixture_required: true
    request_budget: "explicitly approved"
```

**This file cannot be executed directly by ZAP.** To implement it, translate owner-approved policies into a version-specific ZAP Automation Framework plan or script and verify add-on compatibility. Enforce security settings in the **pipeline and ZAP context**, not in comments.

### Phase A — Scope and Readiness

- Confirm authorized hostnames/origins; reject redirects to other environments.
- Verify staging deployment digest matches the intended artifact.
- Initialize test accounts and isolated fixtures per run.
- Verify login/session and access to target routes.
- Ensure external integrations are mocked/disabled.

### Phase B — Bounded Discovery

- Import the OpenAPI contract and confirm operations have sufficient data to execute.
- Traverse UI via defined browser journeys, including JS-rendered routes.
- Cap depth, page count, requests, and duration.
- Prevent the spider from accidentally clicking write/delete actions or logout.
- Record **operation templates** and roles reached; do not use dynamic URLs as the coverage denominator.

### Phase C — Passive Analysis

- Inspect HTTP responses, security headers, cookies, content types, cache policies, and reflections.
- Capture results from traffic in valid authentication contexts.
- Verify the scanner ran the passive ruleset and waited for completion per policy.
- Do not mark pass for zero alerts when all requests returned 401.

### Phase D — Approved Active Scan

- Run **only** on isolated staging, synthetic data, and approved operation scope.
- Select scanner policies per input/action; avoid mutations with out-of-scope side effects.
- Enforce max requests, concurrency, rate, budget, and a kill switch.
- Register an accountable owner and monitor errors, queues, and downstream calls.
- Abort on rising 429/503s, out-of-origin traffic, invalid sessions, cross-user data leaks, or loss of control.
- Clean up/reset fixtures even when the scanner fails.

### Phase E — Triage and Reporting

- Deduplicate findings by rule + route template + input + role/state.
- Alerts require manual verification before being marked confirmed, especially injection/XSS/authz.
- Reports must distinguish **not tested**, **no finding**, **finding present**, and **scan failed**.
- Never publish raw HARs, cookies, or bearer tokens into shared issues and artifacts.

### Do Not Assume “Deep Active Scan” Is Better Than “Safe Scan”

An active scanner firing high request volumes can corrupt state, trigger hundreds of 409/400s, lock accounts, and never reach valid business branches. **Fewer requests with accurate state/roles and proper oracles** can be far more reliable.

## 16. Comparing PR Scans and Scheduled Full Scans

Two-loop scanning adds the most value when it catches **bugs visible in only one loop** and turns them into scan improvements.

### Four Typical Cases

| PR Scan | Full Scan | Likelihood | Action |
|---|---|---|---|
| Finding present | Finding present | New/existing seen by both loops | Deduplicate, verify, fix, add regression |
| Absent | Finding present | Missing diff scope, new rule, cross-file, legacy code | Triage cause and improve fast profile if appropriate |
| Finding present | Absent | Unmerged PR, changed logic, different model/rule, missing full scope | Compare commits, rule versions, extraction, exclusions |
| Absent | Absent | Not detected within recorded coverage | Check scan health/freshness; never claim zero bugs |

A comparison table is valid only for the **same artifact or when commit/staging differences are understood**. Never compare a PR scan on commit A with a full scan on commit B to declare which scanner is right.

### Conditional Comparison

```text
if full_scan.health != PASS:
    report FULL_SCAN_INCOMPLETE_OR_FAILED
    do_not_mark_missing_findings_fixed

if pr_scan.health != PASS:
    report PR_SCAN_INCOMPLETE_OR_FAILED

if comparable_artifacts_and_scopes:
    normalize_findings()
    identify_detected_by_both()
    identify_only_in_pr()
    identify_only_in_full()
else:
    mark COMPARISON_UNRELIABLE
    compare_for_investigation_only
```

**Watch detector versions:** when Semgrep/CodeQL rule packs change, a full-only finding may be **new-by-rule** rather than PR code; a PR-only finding may come from a query disabled in the full profile.

### Using Full-Only Findings to Improve PR Scans

Do not react by running heavy full scans on every PR. Diagnose the root cause first:

1. Did the PR connect a new source to a legacy sink? Consider broader dataflow analysis.
2. Was the rule only in the full profile? Promote high-signal rules to the fast profile.
3. Was a module skipped by changed-file logic? Fix dependency-impact selection or fall back to full when shared code changes.
4. Does a state/route require login for DAST to reach? Add a guided smoke journey.
5. Is the finding a false positive? Improve sanitizer/model or add narrow suppression rather than blindly widening scope.
6. Does PR scan duration exceed budget? Split into a fast gate plus asynchronous deeper post-merge feedback, while retaining periodic full coverage.

## 17. Triage Policy: Legacy Debt Must Not Hide Behind a Baseline

Security debt existing before enabling scheduled full scans can generate many alerts. If you **block every PR on all legacy bugs**, teams may abandon the scanner. If you **ignore all legacy findings**, risk persists indefinitely.

### Governance Routing

**PR/new findings:** focus on new, high-confidence, reachable issues with clear security impact; block merges by severity and policy.

**Scheduled full findings:** build a backlog with owners, evidence, impact, SLAs, remediation plans, and fix-verification workflows. Critical bugs require urgent action rather than waiting for the next cycle.

**False positives:** require rationale and supporting test/scope evidence; keep suppressions as narrow as possible, tied to rule ID/context and review date. Never use a global CWE ignore just to clean up reports.

**Accepted risks:** require an authorized owner, scope, impact, compensating controls, and expiration date; never relabel as false positive.

**Needs verification:** create time-bound tasks specifying needed data; never leave items sitting untriaged in dashboards forever.

### Risk-Based Handling Matrix

| Finding | Example Policy | Why |
|---|---|---|
| Confirmed, reachable cross-tenant auth bypass | Block release/urgent triage per workflow | Real impact, not just scanner scoring |
| New high-confidence SQL injection in PR | Block merge and fix with parameter binding | High likelihood of severe defect |
| XSS alert with input, yet output is HTML-escaped | Needs verification/FP after context test | Reflection alone is not XSS |
| CodeQL new-by-detector on legacy module | Triage by exploitability | Do not blame the latest PR |
| Semgrep rule match on constant `innerHTML` | Review, likely FP | Sink may use trusted markup only |
| ZAP flags cookie attributes on wrong domain/path | Reproduce in browser/staging | Confirm whether the cookie is actually affected |
| Full scan failed to reach authenticated APIs | `SCAN_INCOMPLETE` | Do not conclude auth routes are safe |
| Alert disappeared after dropping file from scan | `COVERAGE_REGRESSION` | Never close finding as `FIXED` |

### Do Not Rely on Severity Alone

Factor in asset exposure, business criticality, authentication required, attacker control, reachable source-to-sink paths, affected data, compensating controls, confidence, and reproducibility. Priority scales must reflect organizational policy rather than a hardcoded score for every product.

## 18. Quality Gates Must Check Health Before Finding Counts

A pipeline can look “green” because **the scanner failed to run**. Therefore, the first gate condition is not `alerts == 0`, but:

```mermaid
flowchart TD
    A["Scan job finishes"] --> B{"Valid schema output exists?"}
    B -->|No| X["SCAN_FAILED"]
    B -->|Yes| C{"Modules/routes/rules meet scope?"}
    C -->|No| Y["SCAN_INCOMPLETE"]
    C -->|Yes| D{"Auth/fixtures/deploy valid?"}
    D -->|No| Y
    D -->|Yes| E{"Evidence sanitized?"}
    E -->|No| Z["REPORT_BLOCKED"]
    E -->|Yes| F{"Confirmed/high-risk violations?"}
    F -->|Yes| G["Security triage / policy gate"]
    F -->|No| H["PASS within tested scope"]
```

### Two-Layer Quality Gate

**Layer A — Scan integrity (mandatory):**

- Tool ran at the expected version with valid exit status/diagnostics.
- No mandatory modules, queries, or shards missing.
- Output parses cleanly and matches schema.
- DAST scope, credentials, and fixtures are valid.
- Snapshot commit/deployment is confirmed.
- Did not exceed time/budget without recording incomplete status.
- Reports contain no unauthorized sensitive data.
- Results published to store/dashboard per policy.

**Layer B — Security policy:**

- Any new findings that must block the PR or release?
- Any confirmed Critical/High findings past SLA?
- Any expired suppressions or accepted risks?
- Any regressions on previously fixed bugs?
- Any untriaged risks exceeding allowed age?

**In practice:** a scan integrity `FAIL` can block promotion or route the job for human approval, depending on policy. Never convert `SCAN_FAILED` into “no security findings”.

### Easily Misunderstood Statuses

| Status | Meaning | Safe to Assume? |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Job complete and compliant within scope | Within tested scope only |
| `FAIL_SECURITY_POLICY` | Finding or regression violates gate | No |
| `SCAN_FAILED` | Tool/parser/job error | Inconclusive |
| `SCAN_INCOMPLETE` | Missing targets, auth, roles, modules, or request budget | Inconclusive for missing parts |
| `REPORT_UNVERIFIED` | Artifact not sanitized/validated | Do not publish |
| `MANUAL_REVIEW_REQUIRED` | Evidence/exception requires human sign-off | Do not auto-promote |
| `ACCEPTED_RISK_ACTIVE` | Valid exception in specific scope | Does not mean the bug is fixed |
| `STALE_RESULT` | Last scan is overdue | Cannot rely on old results |

### Policy Logic Example

```yaml
# Descriptive policy, not syntax for a specific CI product.
gate:
  require_scan_health: true
  require_manifest: true
  require_approved_scope: true
  require_auth_health_for_protected_routes: true
  require_clean_public_report: true
  require_all_required_shards: true
  reject_expired_suppressions: true
  on_unknown_status: BLOCK
  pr:
    block_confirmed_new_high_risk: true
    preexisting_findings: TRACK_WITH_OWNER
  scheduled:
    missing_scan: ALERT_AND_BLOCK_RELEASE_IF_POLICY_REQUIRES
    confirmed_critical: ESCALATE
    overdue_high_risk: ESCALATE
    new_findings: TRIAGE_WITH_DEADLINE
```

A real policy must specify severity scales, deadlines, risk-acceptance authority, and false-positive handling per organizational process; the example above merely clarifies **evaluation logic**.

## 19. Freshness Monitoring: A Configured Schedule Does Not Mean Scans Completed

In many CI systems, cron is a **trigger mechanism**, not proof of success. Scheduled runs can be canceled, delayed, skipped, starved of runners, or unable to reach staging.

### Timestamps to Track

| Timestamp | Meaning |
|---|---|
| `scheduled_at` | Expected run time |
| `started_at` | When the runner actually started |
| `finished_at` | When the job ended |
| `last_successful_full_sast_at` | Most recent full SAST passing scope/health |
| `last_successful_full_dast_at` | Most recent full DAST passing scope/health |
| `last_validated_report_at` | Report passing the publication gate |
| `last_baseline_refresh_at` | Controlled baseline update milestone |
| `next_due_at` | Next due scan per policy |
| `staleness_threshold` | Overdue threshold requiring alert/promotion block |

**Never update `last_successful_full_*` when a job starts and fails.** It must pass health and coverage validation.

### Monitoring Flow

```text
Scheduler → Full scan run → Manifest + results + health
                                ↓
                      Validate / publish
                                ↓
                    Last successful timestamp
                                ↓
            Independent freshness monitor checks
                                ↓
               Alert if overdue / missing scan
```

Do not place the freshness check inside the very job that might be skipped by the scheduler without independent monitoring. A second cron in the same system can help, yet it does not cover shared platform outages; choose monitoring channels matching real operations.

### What Alerts Should Include

- Service/scope, expected schedule, and last successful run.
- Reason the job did not complete: runner, build, auth, target, quota, schema, query.
- Whether the gap affects an upcoming release.
- Assigned owner and link to redacted diagnostics.
- Remediation steps and manual rerun guidance when the environment is safe.

Never post raw ZAP sessions, scanner stderr containing tokens, or source snippets to notification channels.

## 20. Protecting Secrets and Supply Chain of the Scan Job Itself

Scheduled security jobs can hold **elevated privileges**: reading repositories, calling staging APIs, accessing CodeQL uploads, ZAP credentials, and artifact stores. Thus, they are assets requiring protection too.

### Minimal CI Permissions

- Default to read-only source access, granting report/upload permissions only to the job that genuinely needs them.
- Use **short-lived, scoped test credentials** for staging DAST, never production tokens.
- Never expose secrets to untrusted PR code or unnecessary fork workflows.
- Inject tokens/secrets via the CI platform's secure secret mechanism; never hardcode them in YAML/commits.
- Never dump full environments via `printenv` or enable command tracing containing secrets.
- Never export raw SARIF/HAR/ZAP sessions to public artifacts.
- Never copy raw evidence into PR comments/emails; publish sanitized, reviewed outputs only.
- Store and manage output files in restricted areas with bounded retention.

### Scanner Supply Chain

Semgrep rules, CodeQL query packs, ZAP add-ons, runner images, and GitHub Actions are **executable code dependencies**. A “security scanning” job can become a third-party code execution vector if it pulls unmanaged versions arbitrarily.

- Pin actions/tool versions or immutable digests wherever possible.
- Use rule packs and add-ons only from approved sources.
- Review detector version upgrades: they can both change results and affect runner security.
- Constrain network egress from runners and staging scanners.
- Separate build accounts from active DAST accounts.
- Route scans/reports through artifact validation; never send raw evidence to unauthorized third-party services.

### Why Baselines Must Not Contain Secrets

A baseline file can contain **raw source locations, payloads, code snippets, or query URLs**. If committed to a repo for easy comparison, it can become a secret copy. Store only normalized fingerprints/metadata, review re-identification risk, and keep raw evidence in restricted-access storage.

## 21. Defining Success with a Coverage-Aware Sample Report

A periodic report should be readable **without opening raw JSON/SARIF/HAR files**. Example:

```yaml
report_id: FULL-SEC-ORDERS-2026W49
service: orders-api
trigger: schedule
artifact_ref: approved-commit-and-image-digests
scan_profiles:
  semgrep: FULL
  codeql: FULL
  zap: SCHEDULED_DISCOVERY_PASSIVE
scan_health:
  semgrep: PASS
  codeql: PASS
  zap: SCAN_INCOMPLETE
coverage:
  source_modules_expected: 6
  source_modules_scanned: 6
  api_operations_expected: 24
  api_operations_observed: 18
  authenticated_roles_expected: 3
  authenticated_roles_observed: 2
findings:
  new_detected: 2
  persisting: 4
  not_reobserved: 1
  confirmed: 0
  needs_verification: 3
  false_positive: 1
publication:
  summary_sanitized: true
  evidence_store: restricted
  ready_for_external_distribution: false
quality_gate: SCAN_INCOMPLETE
owner: appsec-team
```

**All figures are synthetic examples**, not actual scan results. Although Semgrep and CodeQL PASSED, ZAP reached only 18/24 API operations and 2/3 roles, so the **combined full security assessment cannot PASS**.

### How to Read This Report

- `source_modules_scanned=6` meets SAST goals if 6 modules represent the full inventory and query/extraction health passed.
- `api_operations_observed=18` is insufficient if 24 operations are mandatory; document the 6 missing operations and why.
- `not_reobserved=1` does **not** automatically mean `fixed=1`: the route may lie outside the 18 tested operations.
- `confirmed=0` may simply reflect 3 unverified new findings; schedule triage.
- `ready_for_external_distribution=false` may reflect publication/coverage policy; do not attach raw files to compensate.
- `quality_gate=SCAN_INCOMPLETE` reflects **check quality**, not an application security score.

### Useful Multi-Week Metrics

| Metric | Formula/Meaning | Risk of Misinterpretation |
|---|---|---|
| Full scan completion | Full runs meeting scope / due full runs | Hides which modules are missing if counting jobs only |
| Scan freshness | Time since last successful full scan | Schedule exists yet job did not run |
| SAST module coverage | Extracted and analyzed modules / inventory modules | Module present yet extraction broken |
| DAST operation coverage | Validly exercised operations / target operations | 401/404 setup errors counted as exercised |
| Auth journey health | Reached roles/states / priority roles/states | Expired sessions mistaken for strong access control |
| Full-only finding rate | Full-only findings / verified findings | Can rise due to new rules, not PR negligence |
| Time to triage | From first seen to evidence-backed classification | Unowned backlog |
| False positive rate | Verified FP / triaged findings | Untriaged backlog skews denominator |
| Regression rate | Fixed findings reappearing in scope | Cannot infer if queries/rules changed |
| Report publication health | Reports passing sanitization gate / reports due | Does not guarantee raw artifacts elsewhere are clean |

## 22. Adoption Roadmap for a Development Team

A team currently running only Semgrep on PRs can expand in stages without disrupting delivery.

### Phase 1 — Establish the Current State

- Inventory services, repos, languages, API contracts, roles, and staging owners.
- Clarify whether current PR scans analyze **changed files**, **changed lines**, **full scan + new-issue filter**, or an incremental engine.
- Collect real health/coverage metrics rather than trusting “full” in job names.
- Agree on severity/risk gates, triage workflows, and exception policies.

### Phase 2 — Add Measurable Full SAST

- Select the main branch commit and approved rule pack.
- Run full Semgrep; verify parser, config, includes/excludes.
- For CodeQL, add accurate extraction/builds across supported modules.
- Record manifests, normalized finding summaries, and baseline metadata.
- Start in observe/triage mode first, then move to gating once noise and ownership are under control.

### Phase 3 — Add Safe DAST

- Isolated staging, API/UI inventory, test identities, and resettable fixtures.
- Start with authenticated smoke/passive; measure 401/404 rates and operation coverage.
- Expand discovery across roles/states and enable active scans only with approval.
- Write Playwright/API tests for BOLA, validation, and prior XSS/SQLi, since generic scanners do not understand all business policies.

### Phase 4 — Operate as a Control System

- Connect cron + on-demand triggers and freshness monitoring.
- Enforce quality gates for scope, health, severity/risk, missing shards, and report sanitization.
- Maintain owners/SLAs, deduplication, and weekly triage.
- When full-only findings emerge, assess how to strengthen the PR profile.
- Periodically review runner costs, staging health, and overdue exclusions/risk acceptances.

**Never jump straight to “nightly active scanning” without proper environments, auth, and cleanup.** Maturity is measured by trustworthy results and remediation action, not request volume.

## 23. Practical Exercise: Designing Two Scan Loops for a Spring + SPA Service

**Hypothetical scenario:** The `orders-api` service has a Spring Boot backend, React frontend, OpenAPI spec with 24 operations, and three roles (`anonymous`, `buyer`, `support`). The repository contains 6 modules; staging has a test tenant, mock payments, and resettable fixtures. The team currently runs Semgrep on changed files in PRs and has neither full CodeQL nor scheduled DAST.

### Task 1 — Classify Scan Lanes

Build a table:

| Trigger | SAST | DAST | Budget/Preconditions |
|---|---|---|---|
| PR | Fast Semgrep profile and policy unit tests | Active not required; API contract tests | Fast feedback |
| Merge/main | Fast SAST + integration | Authenticated smoke/passive on staging | Exact deploy digest |
| Weekly | Full Semgrep + full CodeQL extraction | Approved full discovery/passive | Inventory in place |
| Separate schedule | Optional | Segmented active DAST on staging | Owner approval + fixtures |
| Before release | Review full results/freshness | Regressions on critical findings | No policy-violating stale scans |

Explain why **full SAST** can run more frequently than **active DAST**.

### Task 2 — Code Change Producing a Full-Only Finding

Suppose a PR adds a new controller calling the legacy `LegacySearchService` containing raw SQL. Changed-file scanning misses the legacy helper, whereas a full scan or cross-file analysis flags SQLi.

Document:

- Request source in the controller.
- SQL sink in the legacy service.
- Why the sink location is outside the diff.
- Remediation via parameter binding.
- Regression tests to add and ways to improve fast scanning.

### Task 3 — Design a Coverage Inventory

Set denominators: SAST: 6 modules; DAST: 24 operations, 3 roles, 4 priority workflow states. Define how to measure **operation reached with valid preconditions**, not URL count alone.

### Task 4 — Design a Schedule

Place weekly full SAST in low-load hours, a separate safe staging DAST schedule, and manual triggers after auth/proxy changes. Specify timezone, owner, resource budget, kill switch, and overdue-job alerts.

### Task 5 — Practice Reading an Incomplete Report

Suppose Semgrep/CodeQL scanned all 6 modules, while ZAP observed 18/24 operations and 2/3 roles. Record `SCAN_INCOMPLETE` for DAST. Do not close an old finding merely because ZAP did not re-observe it in this scan.

### Task 6 — Handle Noise and Findings

Suppose full Semgrep yields 30 alerts: 8 legacy alerts, 5 rule changes, 10 false positives needing verification, and 7 unclear. Build an owned backlog, remove duplicates, prioritize by exploitability, and maintain triage states. **Never** fabricate a `confirmed` count by inferring from severity.

### Task 7 — Design Gates

- Fail if full SAST misses a module.
- Fail/incomplete if DAST session expires.
- Block publishing uncleaned raw HAR/SARIF.
- Block PR on new high-confidence vulnerabilities per policy.
- Escalate confirmed criticals from full scans regardless of whether the alert is inside the diff.
- Update `last_successful_full_scan` only when health PASSES.

### Submission Table

```yaml
service: orders-api
pr_policy:
  profile: change-focused
  required_checks: [fast-sast, unit-security, integration]
full_policy:
  schedule: "weekly + on-demand"
  sast_scope: "6 approved modules"
  dast_scope: "24 approved operations; 3 roles"
  active_dast: "staging only, requires explicit approval"
evidence:
  snapshot: "commit + deployment digest"
  scanner_versions: "pin per organization"
  ruleset_version: "approved rule pack"
  publication: "sanitized summary only"
gate:
  scanner_health: required
  coverage: required
  stale_result: escalate
  confirmed_critical: escalate_or_block_per_policy
owner: appsec-team
status: DESIGN_ONLY
```

`DESIGN_ONLY` indicates the exercise has not been executed live; never report `PASS` or `COMPLETED` based solely on a design plan.

## 24. Self-Check Questions and Explanations

1. **Is scanning changed lines equal to scanning changed files?** No. They differ in analysis and gating scope; inspect how the engine and integration work.
2. **If full SAST runs yet reports only new findings, is it still full?** Potentially yes, if **the engine genuinely analyzes the full scope**, even when reporting is filtered.
3. **Why can a vulnerability sit in an unchanged file after a PR?** A new source/callflow can reach an old sink, or config changes can alter reachability.
4. **Can a rule pack update flag unchanged code?** Yes. That can be `NEW_BY_DETECTOR`.
5. **Does scanning 100% of URLs found by a spider prove DAST is sufficient?** No. The spider may miss API operations, roles, or UI states.
6. **Should a triggered cron job that failed update `last-successful`?** No.
7. **Does ZAP passive scan cover all authorization logic?** No; role/state journeys and object-level permission tests are required.
8. **Should ZAP active scan run automatically on production for “full” scanning?** Not by default; isolated staging and approval are needed to avoid impact.
9. **Why is CodeQL database health critical?** Extraction missing a module can produce a false 0 alerts.
10. **Does a SARIF with zero findings mean the application is clean?** Only if the scan succeeded within scope; even then, it does not guarantee all bugs were found.
11. **Does an old baseline mean legacy bugs are accepted?** No. Risk acceptance requires a separate owner and policy.
12. **Is a finding that disappeared from a new report definitely fixed?** No. It may be due to exclusions, rule changes, auth failure, or missed routes.
13. **Should full scans block every PR due to legacy debt?** Not necessarily; separate PR new-issue gating from full-scan backlogs while still addressing severe risks.
14. **Is a Semgrep `innerHTML` pattern match a confirmed XSS?** No. Check the data source and browser context.
15. **How do you verify full DAST actually logged in?** Verify authenticated endpoints return proper fixture data and measure session/role health.
16. **What should happen if a job accidentally uploaded raw HAR to unauthorized users?** Restrict/revoke access, evaluate credential exposure, and fix the publication pipeline.
17. **Why do scheduled scans need a manual trigger?** To rerun after failures or evaluate incidents, releases, and rule changes.
18. **If all 6 modules run yet CodeQL used the wrong query suite, is the full scan valid?** No, if required policy queries were omitted.
19. **When two scans target different commits, should alert counts alone indicate regressions?** No. Compare artifacts, scope, tools/rules, and coverage.
20. **Is a high request count the most valuable full-scan metric?** No. Proper coverage, health, verified findings, and remediation time matter far more.

## 25. Pre-Launch Checklist for Periodic Full Scans

- [ ] Documented whether **PR scans use changed lines, changed files, incremental engine, or full scan + changed alerts**.
- [ ] Defined how the full loop compensates for blind spots in the fast loop.
- [ ] Maintained an approved inventory of services, modules, languages, API operations, roles, and states.
- [ ] Recorded commit SHA and deployment digest for every scan run.
- [ ] Tracked provenance for rule packs, query suites, tool/add-on versions, and exclusions.
- [ ] Full Semgrep analyzes the entire scope rather than diff files alone.
- [ ] CodeQL extraction/database/query health verified per module and language.
- [ ] DAST uses isolated staging, test identities, fixtures, and authenticated journeys.
- [ ] ZAP discovery/passive/active separated by **permission and impact level**.
- [ ] Active DAST enforces rate budgets, kill switches, resets, and owners; never scans out of scope.
- [ ] Cron uses explicit timezone/UTC, supports manual reruns, and tracks freshness.
- [ ] Concurrency/runner budgets configured to prevent overlapping scans on the same fixtures.
- [ ] Failed scan jobs, missing shards, unreachable routes, or broken sessions record `SCAN_FAILED/INCOMPLETE`.
- [ ] Common result schema with deduplication/fingerprints containing no secrets or PII.
- [ ] Technical baseline kept distinct from risk acceptance.
- [ ] `NOT_REOBSERVED` never auto-transitions to `FIXED` without scope/rule/auth verification.
- [ ] Policies prioritize new findings, legacy debt, false positives, and time-bound accepted risks.
- [ ] Reports sent to CI artifacts, tickets, and dashboards are sanitized; raw evidence has tight ACLs/retention.
- [ ] Security gates validate health and coverage before severity/finding counts.
- [ ] Last successful full scan tracked, with freshness alerts and escalation when overdue.
- [ ] Full-only findings reviewed to improve fast profiles without overloading every PR.
- [ ] Fixed findings have regression tests on new artifacts covering both valid function and security boundaries.
- [ ] Periodic scanning is not mistaken for Content QA or a guarantee of zero vulnerabilities.

**Conclusion:** **Change-focused scans** and **periodic full scans** solve two different problems: the fast loop helps developers avoid introducing new bugs in PRs, while the full loop detects vulnerabilities in legacy code, cross-file flows, updated rules/models, and unreached API/UI paths. SAST with **Semgrep and CodeQL** requires source, query, and build/extraction coverage; DAST with **ZAP** requires scope, identities, states, and a safe environment. A mature CI/CD strategy combines **risk-based scheduling, reproducible manifests, health/coverage gates, sanitized evidence, triage, and freshness monitoring**. That way, periodic scans genuinely complement the PR loop instead of merely generating extra requests and contextless alerts.

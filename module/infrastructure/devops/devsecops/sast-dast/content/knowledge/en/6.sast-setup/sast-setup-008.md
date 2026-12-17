# Configuring Scans on Developer Machines and in CI

In projects with multiple developers, running a security scan once on a personal machine is not enough to guarantee subsequent changes stay checked. Conversely, waiting until the CI/CD pipeline runs SAST can force developers to fix a minor bug only after opening a pull request and waiting for results. An effective approach is **using the same version-controlled ruleset on developer machines and in CI**, while clearly specifying scan scope, evidence retention, and result-handling criteria.

This lesson belongs to the **SAST Setup** chapter of the **DEVSECOPS_SAST_DAST** module. It focuses on configuring source scanning with **Semgrep** and **CodeQL** in daily work and in CI; reading results, checking false positives, and designing appropriate *quality gates*. **OWASP ZAP** is referenced to highlight the supplementary verification required via DAST on running applications.

> **Example scope:** illustrative commands and config files use a JavaScript/TypeScript project, Git, and GitHub Actions. For GitLab CI, Jenkins, Azure Pipelines, or other languages, the principles remain the same while syntax, database build steps, tool versions, and integration permissions must be adapted. The examples in this lesson do not assume those config files already exist in the current repository.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the distinct goals of **local scanning** and **automated CI scanning**, along with requirements so results from both can be reconciled.
2. Set up and run Semgrep with custom rules, choose scan directories, read JSON/SARIF, and understand exit-code impact in pipelines.
3. Describe CodeQL preparation, database creation, and analysis steps, as well as integrating CodeQL into a CI workflow.
4. Manage rules, file scope, versions, and exceptions in an auditable manner.
5. Distinguish **scanner ran successfully**, **no alerts**, **security checks passed**, and **incomplete analysis scope**.
6. Design a finding triage step and choose when to use DAST/ZAP to verify running applications.

## 2. Why Do We Need Both Developer Machines and CI?

SAST (*Static Application Security Testing*) analyzes source code or intermediate program representations without starting the web application. It can locate dangerous API usage patterns, suspicious data paths from untrusted inputs to sensitive operations, or practices violating project security conventions.

| Criterion | Scanning on developer machine | Scanning in CI |
| --- | --- | --- |
| **When run** | Before commit, before opening PR, or while fixing bugs | On PR open/update, push to main branch, or on schedule |
| **Objective** | Fast feedback, enabling immediate fixes in code being written | Repeatable checks on a fixed commit and applying shared policy |
| **Typical scope** | Recently edited files/folders, core rules; can scan whole repo | Consistently declared scope, typically covering commit or branch code |
| **Evidence** | Terminal output, temporary report files | Logs, artifacts, SARIF, job status, commit, and ruleset |
| **Strengths** | Fast, easy to test rules and verify alerts | Traceable, independent of personal habits, wired into review/release |
| **Limitations** | Environments, versions, and scan levels can drift; can be skipped | Consumes resources, requires scoped permissions, may lack runtime context |

A common mistake is letting developers run ruleset A while CI runs ruleset B; developers see a clean local scan while PRs surface unexpected alerts. To minimize drift, store **project rules**, exclusion settings, and approved versions in version control, and pass identical inputs in both places whenever possible.

### 2.1. Recommended Flow

```mermaid
flowchart TD
    EDIT[Developer edits code] --> LOCAL[Fast Semgrep on local machine]
    LOCAL --> FIX[Fix findings and run related tests]
    FIX --> PR[Push commit / open pull request]
    PR --> CI[CI: Semgrep + CodeQL per project config]
    CI --> TRIAGE{Actionable findings or test failures?}
    TRIAGE -->|Yes| REVIEW[Inspect data paths, verify alerts, fix, and rescan]
    REVIEW --> PR
    TRIAGE -->|No| BUILD[Build / deploy staging with mock data]
    BUILD --> DAST[ZAP and API tests within authorized scope]
    DAST --> DECISION[Release decision per policy]
```

SAST and DAST serve complementary purposes: **Semgrep/CodeQL** inspect code structure and source flows; **ZAP** observes requests/responses of running applications. A zero-finding SAST run does not prove per-user access controls, business state rules, or reverse proxy configurations are correct.

## 3. Preparation Before Enabling Scans

### 3.1. Identify Code and Assets to Protect

Before choosing scan commands, the team should record:

- **Languages and frameworks:** JavaScript/TypeScript, Python, Java, C#, Go, etc.; backends, frontends, services, and scripts play different roles.
- **Risky entrypoints:** APIs receiving HTTP inputs, webhooks, file uploads, message-consuming jobs, scripts processing external data.
- **Sensitive operations:** SQL queries, OS command execution, file access, HTML generation, permission checks, token/secret usage.
- **First-party vs generated code:** distinguish app code, tests, generated code, third-party libraries, samples, and build outputs.
- **Strategy for legacy findings:** fix incrementally, create baselines, or track time-bound exceptions; never turn off an entire ruleset just because a repository has many alerts.

Source-code SAST **does not replace** dependency/SCA scanning, dedicated secret checks, IaC checks, API testing, or manual review. These checks can be combined in CI, while recording each check's evidence type and pass conditions separately.

### 3.2. Factors That Must Match Between Local and CI

| Component | How to manage | Impact if mismatched |
| --- | --- | --- |
| Scanner version | Pin approved Semgrep/CodeQL CLI or action/image versions | Syntax parsing and analysis behavior can differ |
| Rules / query packs | Store internal rules in Git; pin ruleset dependencies when needed | Finding counts and types shift inexplicably |
| Commit and branch | Record commit SHA, distinguish uncommitted working tree from CI code | Both environments actually scan different code revisions |
| File lists and exclusions | Declare and review identical rules | CI might skip source files that local still scans |
| Runtime/build versions | Install dependencies via lockfiles; CodeQL build matches language | Incomplete code extraction or altered analysis graphs |
| Error levels and quality gate | Consistent policy: new findings, priority, exceptions | Developers cannot predict when CI will block |
| Permissions and connectivity | Least privilege; store secrets in CI when external services are needed | Auth failures, lost rule sources, or source code leaks |

**Pipeline security principle:** a pull request can contain code written by untrusted contributors. Avoid running PR code with high-privilege tokens; restrict GitHub Actions/GitLab runner permissions; never supply production secrets to scanners or build steps that do not require them. Never use `pull_request_target` to check out and execute untrusted PR code with elevated privileges.

## 4. Running Semgrep on Developer Machines

Semgrep supports scanning code with **syntactic pattern rules**, and certain modes/rules provide data-flow analysis. It fits fast detection of suspicious code patterns on developer workstations, especially when the project enforces clear rules such as "never pass untrusted data to `eval`" or "never concatenate HTTP data directly into SQL."

### 4.1. Installation and Version Verification

One way to install Semgrep CLI in a supported Python environment:

```bash
# Illustrative operation on a developer machine or dedicated virtual env.
python -m pip install semgrep
semgrep --version
```

In real projects, **pin vetted versions** via environment configs or container image digests and update deliberately. Do not rely on unpinned `pip install semgrep` for exact reproducibility in CI. On Windows, if the tool does not directly support your chosen shell/environment, use WSL or a compatible container; ensure paths and mount permissions match the scanned repository.

If using rules from the Semgrep Registry, e.g.:

```bash
# Run at project root; requires connectivity to the Registry.
semgrep scan --config p/default .
```

`p/default` is a prebuilt ruleset for reference scanning. Remotely fetched ruleset contents and versions can change. When reproducibility and offline execution are required, manage rules in Git or pin rule sources/versions per project policy.

### 4.2. Creating a Simple Rule in the Repository

An illustrative **recommended** layout (these files were not created in this exercise):

```text
project/
├── src/
├── tests/
├── .semgrep/
│   └── security.yml
└── .github/
    └── workflows/
        └── sast.yml
```

`.semgrep/security.yml` might contain:

```yaml
rules:
  - id: project.javascript.avoid-eval
    languages:
      - javascript
      - typescript
    severity: WARNING
    message: "Review usage of eval: may execute strings as source code."
    pattern: eval(...)
```

This illustrative rule asks reviewers to inspect `eval(...)` calls in JavaScript/TypeScript. Seeing `eval(request.query.expression)` signals an issue worth investigating. Yet even `eval("1 + 2")` matches; a finding **does not prove** attacker data controls the call. Distinguishing untrusted sources requires suitable taint rules/analysis and reading code context.

To scan using internal rules:

```bash
semgrep scan --config .semgrep/security.yml src/
```

Scanning the whole repository with the same rule:

```bash
semgrep scan --config .semgrep/security.yml .
```

The difference lies in **scope: `src/` vs `.`**. If application code, critical configs, or routes live outside `src/`, the first command misses them. Scanning `.` indiscriminately lets generated code and dependencies add noise or lengthen runtimes. Define scope from real architecture instead of assuming every project shares identical folder layouts.

### 4.3. Saving JSON or SARIF Output

Terminal output suits quick inspection; machine-readable formats suit artifact retention and centralized processing:

```bash
# JSON output for automated processing.
semgrep scan --config .semgrep/security.yml --json --output semgrep-results.json .

# SARIF for integrating alert viewers supporting this format.
semgrep scan --config .semgrep/security.yml --sarif --output semgrep-results.sarif .
```

**SARIF (Static Analysis Results Interchange Format)** represents static analysis outputs; it usually includes rule metadata, finding locations, messages, and occasionally data flows. Creating a `.sarif` file **does not automatically upload it** to a code scanning platform: uploads, tokens, and platform permissions must be configured separately.

Reports may contain code snippets, internal paths, or sensitive data. Restrict artifact view permissions, set retention limits, and prevent tokens/secrets from entering logs before publishing.

### 4.4. Understanding Exit Codes and `--error`

Scan commands produce two outcomes that must stay separate: **did the tool run cleanly** and **did the tool emit findings**. With Semgrep, depending on mode and flags, findings do not always fail the command. The `--error` flag instructs the scanner to return a non-zero exit code when findings match the active scan mode:

```bash
semgrep scan --config .semgrep/security.yml --error .
```

**Do not interpret `--error` as "block critical findings only."** With our illustrative rule set to `severity: WARNING`, `--error` can fail CI immediately upon any match. Teams must choose an explicit policy: block all findings from a curated ruleset, block only specific critical rules, or record findings for triage first. When using multiple rulesets of varying confidence, split them into separate jobs/steps with tailored gates.

## 5. From Local Rules to High-Quality Rulesets

A good SAST rule does not merely **match dangerous patterns**; it avoids conflating safe code with unsafe code and states clear applicability bounds.

### 5.1. Positive, Negative, and Edge Test Cases

For `project.javascript.avoid-eval`, we can design these learning examples:

```js
// A. eval called with client-controlled data: requires alert and investigation.
function evaluate(req) {
  return eval(req.query.expression);
}

// B. No eval; parses structured JSON payload.
function decode(req) {
  return JSON.parse(req.body.payload);
}

// C. Fixed constant data, yet still invokes an API the rule monitors.
function constantExample() {
  return eval('2 + 2');
}
```

| Case | What can a syntactic rule do? | What the reader must verify |
| --- | --- | --- |
| A | Alerts due to `eval(...)` | Does client data genuinely reach `eval`, what is the exposure and impact? |
| B | Does not alert under `eval(...)` rule | `JSON.parse` may need error handling and size bounds, though it is not `eval` |
| C | Alerts due to `eval` invocation | May be overly broad relative to "executing untrusted data"; still avoid unnecessary API calls |

When replacing simple rules with source–sink (*taint*) rules, add tests passing data across variables and functions. Feature names, data sources, and interprocedural support vary by engine, language, and run mode; do not assume the sample rule above supports cross-function analysis.

### 5.2. Classifying Alerts Before Fixing or Ignoring

A finding review workflow includes:

1. Identify **rule ID**, path, line, commit, and actual code.
2. Check the **security hypothesis** the rule targets: what is the untrusted source, where is the sink, what makes the pattern risky?
3. Inspect **execution flow**: is the code used in production, or does it sit in samples, test fixtures, or undeployed features?
4. Look for effective defenses: SQL parameterization, authorization checks, trusted allowlists, context-appropriate output encoding.
5. Conclude `confirmed`, `needs review`, `false positive`, or `not applicable` with evidence; never equate "hard to exploit" with "false positive."
6. Fix at the root cause, add regression tests, and rescan; if temporarily accepting risk, record an owner and review date.

A false alert can happen when tools **do not understand safe wrappers**; a missed alert can happen when rules fail to track values across functions. Fixing a rule must evaluate both **false positives** and **false negatives** on known test cases.

## 6. CodeQL on Developer Machines: When Deeper Analysis Is Needed

CodeQL extracts code into an **analysis database** and runs QL queries using language-specific libraries. Queries can inspect AST structure, intraprocedural data flow, and—when properly modeled—interprocedural data flow. This is valuable in codebases where `route → service → repository` or helpers obscure sensitive operations.

### 6.1. Preparing CodeQL CLI

On a developer machine, install the matching **CodeQL CLI/bundle**, configure `PATH`, and set up build tools required for your chosen language. Check first:

```bash
codeql version
```

For a JavaScript/TypeScript example, you can create a database in a separate directory:

```bash
# Run at repository root; CodeQL CLI installed and authorized to read code.
codeql database create codeql-db --language=javascript-typescript --source-root=.
```

Once the database builds cleanly, run an appropriate security query suite:

```bash
# Use JavaScript/TypeScript query pack compatible with the installed CodeQL CLI.
codeql database analyze codeql-db codeql/javascript-queries --format=sarif-latest --output=codeql-results.sarif
```

`codeql-db` is an **analysis data directory**, not product code; keep it outside scanned source paths or exclude it from Git and unnecessary backups. Query pack names, bundle versions, and installation paths depend on actual setup; if `codeql/javascript-queries` is not found, consult documentation for your active pack/bundle version rather than treating a failed command as "0 vulnerabilities."

**Build note:** some languages can be extracted without running a build; many compiled languages require an appropriate build mode to extract full code. Never copy a JavaScript/TypeScript command directly for Java/C#/C++ and expect equivalent results. The goal is creating a **complete database for risky components**, not merely producing a folder on disk.

### 6.2. Reading CodeQL Results Along Data Paths

For example, CodeQL or a taint rule can report a source–sink path:

```text
HTTP input: req.query.id
      ↓
routeHandler(req)
      ↓
userService.findUser(id)
      ↓
queryBuilder.makeSql(id)
      ↓
repository.execute(statement)
      ↓
db.query(statement)      [SQL text sink]
```

The path above is **illustrative**, not an executed result. When reading a finding, check whether the HTTP source is truly untrusted, whether parameter/return-value edges are plausible, and whether the DB driver receives a dynamic SQL string or a **parameterized** query. CodeQL does not automatically know all product authorization policies or runtime paths; a finding with a static path still requires verification.

### 6.3. How Do Semgrep and CodeQL Work Together?

| Goal | Semgrep | CodeQL |
| --- | --- | --- |
| Fast feedback on API patterns or coding conventions | Often fits short pattern rules | Capable, though needs database/query setup |
| Querying relationships across expressions and calls | AST patterns and rule conditions | AST queries, symbol tables, extracted relations |
| Tracking input across multiple layers | Requires taint rules and engine/mode supporting that scope | Uses global data-flow/taint queries with suitable models |
| Reproducibility | Pin CLI, rules, paths, config | Pin CLI, query packs, database build/extraction |
| Limitations | Not all rules track interprocedural data | Queries/models/extractors can miss certain paths and context |
| Confirming exploitability in live app | Not from SAST alone | Not from SAST alone |

Choose tools based on **needed evidence** and **verified coverage**, rather than assuming one tool always replaces the other.

## 7. Setting Up Semgrep and CodeQL in CI

The template below illustrates **GitHub Actions** for a JavaScript/TypeScript repository holding `.semgrep/security.yml` as shown earlier. The goal is seeing the parts clearly: commit checkout, tool setup, ruleset selection, and analysis execution. Before production use, check **currently supported action versions**, repository Code Scanning permissions, and pin actions to commit SHAs if supply-chain policies require it.

```yaml
# .github/workflows/sast.yml (reference example)
name: SAST

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install Semgrep
        run: python -m pip install semgrep
      - name: Scan project rules
        run: semgrep scan --config .semgrep/security.yml --error .

  codeql:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@v4
      - uses: github/codeql-action/init@v4
        with:
          languages: javascript-typescript
          queries: security-extended
      - uses: github/codeql-action/analyze@v4
```

This is a **sample configuration for learning pipeline structure**, not a guarantee that every repository can run it verbatim. Production setups must pin vetted Semgrep versions; verify supported `github/codeql-action` versions at adoption time; pick suitable languages/query suites; and add build modes when required by the language. Some features uploading CodeQL results to GitHub Code Scanning depend on repository permissions, product tier/services, and active token rights.

### 7.1. Step-by-Step Meaning Breakdown

**`checkout`:** fetches the exact PR/push event commit. If this step checks out another branch or performs an incomplete checkout, results cannot align with the reviewed changes.

**`setup-python` and `pip install`:** provisions Semgrep. In production systems, pin packages and runtime environments rather than pulling uncontrolled updates on every CI run. Digest-pinned Semgrep container images can reduce environment drift.

**`semgrep scan --config ... --error .`:** scans from root using repository rules and fails when findings appear per the active mode. Thus **any new or legacy finding from the scanned ruleset can block the job**. If the repo holds many backlog findings, design a baseline strategy or selective blocking ruleset beforehand.

**`codeql-action/init`:** configures languages and query suites; the action may automatically determine extraction/build steps for certain languages. For build-required languages, verify extraction and add build steps or `build-mode` config. There is no `autobuild` step in the example because it targets JavaScript/TypeScript only.

**`codeql-action/analyze`:** runs analysis and integrates outputs per action behavior and repository permissions. **A passing CodeQL job does not mean every security alert is resolved**; surfacing alerts and gating merges by risk level require separate policy.

**`permissions`:** read access to code at workflow level, plus `security-events: write` scoped specifically to the CodeQL job when uploading results. The principle is granting tokens/secrets only to steps that actually need them. For forked PRs or restricted-token environments, upload behavior may vary; inspect exact logs rather than broadening permissions indiscriminately.

### 7.2. Distinguishing Scan Job Failures from Security Findings

| Job status | Likely cause | Handling |
| --- | --- | --- |
| Semgrep exits non-zero due to finding with `--error` | Rule matched current code | Read rule/path and evidence, fix or classify per policy |
| Semgrep fails to fetch rules from Registry | Network, version, auth, or rule reference error | Fix rule source config; never treat as clean scan |
| CodeQL fails to create database | Wrong language, missing dependencies/build, memory, or extraction issue | Fix extraction step; verify covered files |
| CodeQL completes analysis and emits alerts | Results require triage in code scanning | Triage separately and apply policy gate |
| Scanner reports no findings | No matches within **scanned scope and ruleset** | Verify coverage; other test layers remain required |
| Job times out, canceled, or lacks permissions | Scan did not finish or could not publish results | Mark `analysis incomplete`, investigate infra/permissions |

Never slap `continue-on-error: true` on all scan steps and treat a green workflow as proof of passing checks. If the pipeline must continue to gather more reports, record **analysis status** explicitly and use a dedicated decision gate per security requirements.

## 8. Managing Scan Scope and Exceptions

### 8.1. Select Files by Risk, Not Size Alone

High-value areas typically include API routes, authentication/authorization middleware, payment-handling services, DB queries, file-processing code, webhooks, secret-handling code, build/deploy scripts, and IaC configs. Still, never assume frontends or test code are automatically risk-free: they can leak secrets or reveal API call patterns worth checking.

An exclusion list needs justification:

| Target | When can it be excluded? | What to avoid |
| --- | --- | --- |
| Installed dependencies (`node_modules`, cache, vendor) | Already managed via SCA and not directly modified project code | Skipping dependencies in SAST and concluding all library risks are resolved |
| Schema/build-generated code | Trusted generation source, separately reviewed, and scanner emits unhelpful noise | Excluding faulty generators or critical runtime code |
| Bundles/minified files | Corresponding source code already scanned before build | Scanning source only while shipping a bundle from a different commit |
| Sample fixtures/tests | Governed by separate policy and free of real secrets | Missing samples copied into production or real data inside fixtures |
| Temporary tool directories | Contain only reports, databases, or run caches | Committing reports/tokens, or repeatedly scanning outputs creating noise |

When using Semgrep ignore mechanisms or tool excludes, check **which files actually enter inputs**; avoid broad wildcards like dropping all of `src/` or `app/`. A "clean scan" caused by scanning the wrong path is a **coverage gap**, not meeting security requirements.

### 8.2. Baselines and New Findings

In older projects, many alerts predate CI integration. Two main approaches are commonly considered:

- **Fix high-impact bugs promptly**, especially with evidence of exploitable paths and sensitive assets.
- **Controlled backlog management**, using finding management systems or suitable baseline/diff mechanisms to prioritize blocking **new issues** on PRs, with owners and remediation schedules for legacy issues.

Do not use baselines to make risks vanish. Record the **reference baseline point**, commit/branch, matching rules, and detection behavior when old code changes. Scan parameters differ between standalone Semgrep CLI and Semgrep's CI management products; never assume a "diff" flag behaves identically across versions.

### 8.3. Auditable Exceptions and Suppressions

When a finding is confirmed as a false positive, tune the rule, clarify source–sink models, or create a **narrowest-scope** exception per the active tool's mechanism. Record **rule ID, location, rationale, evidence, approver, and next review date**. Use inline code suppressions only with supported syntax and approved policy; never copy-paste blanket "ignore all checks" comments everywhere.

For **real vulnerabilities whose risk is temporarily accepted**, record a distinct status from false positive, along with mitigations and an expiration date. A finding that is **hard to exploit** does not automatically become a false alert.

## 9. Choosing Quality Gates for Pull Requests and Releases

A **quality gate** is a condition deciding whether a workflow proceeds, requires review, or blocks. It generally combines analysis health, finding risk level, and security test outcomes rather than relying on one number.

| Scenario | Illustrative decision | Rationale |
| --- | --- | --- |
| Parser/extractor failed, many files unscanned | **Block or require CI fix** | No evidence of complete analysis |
| Critical authorization test fails | **Block release per policy** | Unauthorized behavior observed on known test data |
| Verified high-impact new finding with clear source–sink | **Prioritize fix before merge/release** | Sufficiently strong concrete evidence |
| Low-confidence experimental rule emits finding | **Require triage** | Needs rule tuning or context verification |
| Legacy alert with owner and remediation plan | **Per baseline/risk policy** | Avoid erasing accountability by hiding results |
| Semgrep and CodeQL emit no findings | **Confirm only that scanners finished within scope** | Runtime/config and business logic still unverified |

In the illustrative pipeline, Semgrep uses `--error` as a simple gate. In larger projects, separate **blocking rulesets** from **report-only rulesets**: blocking rules must be tested thoroughly enough for low false positives; findings needing investigation can be saved to SARIF and routed to assignees. Avoid a "fail on every `WARNING`" rule if the pack includes informational alerts.

## 10. Reconciling Results Between Developer Machines and CI

When a developer sees **no local errors** while CI reports a finding, check in order:

1. **Different commit?** Does local hold uncommitted edits, or is PR scanning newer code?
2. **Different scanner version?** Run `semgrep --version`, `codeql version`, check CI action and query pack versions.
3. **Different rules?** Local scanned `p/default` while CI scanned `.semgrep/security.yml` or extra query packs.
4. **Different paths?** Local scanned only `src/`, CI scanned backend and scripts; or files weren't checked out on the runner.
5. **Different exclusions?** `.gitignore`, rule ignores, generated files, and scan configs altering scope?
6. **Different dependencies/builds?** Did CodeQL extract the right projects, dependencies, generated sources, and build steps?
7. **Different exit-code policies?** Local omits `--error`, CI includes it; one displays WARNING while the other blocks the job.
8. **Different permissions, network, or licenses?** CI cannot fetch registry/query packs or upload SARIF; distinguish integration errors from findings.

Saving results keyed by **commit SHA, scanner version, ruleset/query version, scope, and environment** aids reproduction. Only when two runs use genuinely identical inputs and differ should you investigate tool non-determinism or system config.

## 11. Integrating DAST After SAST: Why a Running Environment Is Needed

Semgrep and CodeQL inspect source code; they **do not send test requests to deployed applications** to prove network paths, authentication, WAF, sessions, or runtime configuration. For suspected SQL injection, XSS, SSRF, or access control issues, teams may need **controlled testing** in an authorized environment to verify impact.

ZAP is a commonly used DAST tool. A sound configuration defines **target URL, scope, discovery paths, test identities, environment, and synthetic data**. Passive scans mainly observe requests/responses; active scans send test payloads that can mutate state, so run them only with authorization and rate/resource limits.

Illustrative cross-check:

| Suspicion originating from SAST | Supplementary runtime check | What NOT to conclude hastily |
| --- | --- | --- |
| `db.query` receives string built from HTTP input | Test API in staging, inspect data flow and parameterization | ZAP reporting no errors **does not prove** code is safe if endpoint wasn't discovered |
| Route uses `requireAuthenticated` with unclear ownership check | Test A reading A's order, then B attempting to read A's order, logging response and impact | Successful login **does not prove** object-level access control is right |
| Possible missing security headers | Scan through representative proxy/TLS setup | Scanning direct internal HTTP misses production proxy layers |
| Alert that script/logging may leak tokens | Inspect staging logs with synthetic data and valid read rights | Scanner not seeing tokens in responses does not prove internal logs are clean |

A thorough CI setup can run **SAST on PRs** and **DAST after staging deployment**, yet should never blindly run active scans against production on every commit. Scan scope must remain under project control; test data must be created/cleaned up independently from real systems.

## 12. Practice Exercise: Designing a Scan Workflow for an API

**Context:** a Node.js project exposes `GET /api/orders/{id}`, `POST /api/orders`, and `POST /api/payments/webhook`. Key threats are SQL injection via filter parameters, cross-user order data exposure, and forged webhooks. The team wants workstation feedback, PR scanning, and runtime verification in staging.

### 12.1. Exercise Tasks

1. Select the file set to scan and state justified exclusions.
2. Propose **one local Semgrep command**, one Semgrep CI step, and a matching CodeQL setup to inspect data flows.
3. For each threat, state what SAST provides and what evidence must come from API/DAST tests.
4. Give two situations where "no alerts" from scanning is insufficient to release.
5. Propose a quality gate and workflow for handling a finding proven to be a false positive.

### 12.2. Reference Solution

**Scope:** scan routes, middleware, services, repositories, webhook handlers, configuration management code, and project-authored code. Exclude `node_modules` and build outputs once their corresponding sources are scanned; document rules and track dependencies separately.

**Local:** place project security rules in `.semgrep/security.yml`, then run:

```bash
semgrep scan --config .semgrep/security.yml src/
```

**CI:** check out the PR commit, run the same rules and pinned CLI version; produce SARIF/JSON reports and block on critical rules with verified precision. **CodeQL:** extract the entire relevant backend, run JavaScript/TypeScript data-flow/taint queries to inspect `HTTP input → query builder → DB sink`; verify database completion rather than just reading alert counts.

| Threat | Evidence from SAST | Supplementary work needed |
| --- | --- | --- |
| SQL injection in order search | SQL concatenation, taint path into SQL text argument | Inspect driver, parameterization; verify behavior on staging if needed |
| Unauthorized order reads | Route structure and location of permission/ownership checks | Use two accounts A, B with A's order; B must be denied |
| Forged webhook | Signature verification branch or missing verification, signature comparison | Send forged event with test data; ensure payment state stays unchanged |

**Two example gaps:** (1) CI scans only `frontend/` while routes and DB sit in `backend/`; (2) ZAP only hits the login page or scans with an admin account, missing customer A/B authorization checks. Neither may be recorded as full-system verification.

**Quality gate:** block on analysis failure, confirmed high-impact new findings, or critical authorization test failures. For false alerts, provide evidence inspecting source–sink and defenses, tune rules or narrow exceptions, assign an owner, and add negative test cases to prevent recurrence.

## 13. Common Configuration Errors

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Semgrep ignores a file type | Language unconfigured, file ignored, parser version unsupported | Inspect file/rule lists and parser errors |
| CI cannot find `.semgrep/security.yml` | Wrong code checked out, wrong path, or file uncommitted | Check branch/commit and path relative to job root |
| Same code triggers alert locally but not in CI | Scope, rule, version, or ignore mismatch | Compare inputs of both runs; never guess from green job status |
| Semgrep fails on many old findings | `--error` blocks every finding in scanned ruleset | Triage backlog, design accurate baseline/gates |
| CodeQL database creation fails | Wrong language, missing dependencies/build, unsupported extractor | Inspect extract/build logs and language config |
| CodeQL scan succeeds but upload shows no alerts | Missing code scanning permissions, missing integration, or zero alerts | Separate upload errors from zero-finding analysis |
| Output flooded with false positives | Broad rules, framework misunderstanding, generated code, or project policy | Add negative tests, wrapper models, narrow scope with justification |
| PR scans run too slowly | Scanning dependencies/build outputs, overly broad queries, runner limits | Fast scans on PRs, deep scans on schedule or critical changes |
| ZAP fails to test authenticated APIs | Missing session/token setup, missing data, or multi-step routes | Provision mock accounts, discover endpoints, and test business flows |

## 14. Checklist for Rolling Out SAST to a Development Team

- [ ] Defined **scan goals, languages, frameworks, security boundaries**, and owners.
- [ ] Local and CI use **the same internal rulesets**, justified file scope, and managed scanner versions.
- [ ] Fast local Semgrep command and corresponding CI command/step exist.
- [ ] Defined when **CodeQL** is needed and configured matching extraction/build/query suites per language.
- [ ] Positive and negative test cases exist to verify rule quality; limits of intraprocedural vs interprocedural analysis understood.
- [ ] Exclusions, baselines, suppressions, and backlog findings governed with auditable rationale.
- [ ] Scan outputs link to commit, version, ruleset, path, line, and run timestamp.
- [ ] Pipeline separates **successful scan**, **findings present**, **zero findings**, and **analysis incomplete**.
- [ ] Gate policy does not equate every `WARNING` with a confirmed vulnerability.
- [ ] Runners and tokens use least privilege; untrusted PRs cannot access production secrets.
- [ ] JSON/SARIF reports stored and shared with proper permissions; logs leak no tokens or sensitive data.
- [ ] Workflow exists to read findings, verify source–sink paths, handle false positives, and run regression tests.
- [ ] API testing and **DAST/ZAP on authorized staging** planned for issues needing runtime proof.
- [ ] Changes to rules, versions, scope, and gate policies reviewed like application code.

**Key Takeaway:** local SAST scanning enables early detection and fixes; CI scanning keeps checks **repeatable, traceable, and consistently governed**. Semgrep fits fast starts with explicit rules, CodeQL supports deep relation and data-flow analysis, and ZAP adds evidence from running applications. A security pipeline delivers value when it **analyzes the right code, reports true scope, verifies context accurately, and drives findings to closure**.

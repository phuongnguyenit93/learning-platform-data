# Selecting Rulesets by Language and Application Risk

## 1. Objective of SAST Ruleset Selection

**SAST (Static Application Security Testing)** analyzes source code or program representations to find coding patterns and data flows that pose security risks, typically before an application is deployed. Tools like **Semgrep** or **CodeQL** can provide many rules/queries, yet **enabling more rules does not automatically mean better security**: rules may not fit the language, framework, libraries, architecture, or trust boundaries of the application; they can generate false positives and slow down CI/CD.

Within the `DEVSECOPS_SAST_DAST` module, the **SAST Setup** chapter aims to build the capability to choose the right vulnerability detection techniques in source code, verify findings against running application behavior with DAST (e.g., OWASP ZAP), handle false positives, and organize checks in pipelines. This lesson focuses on a foundational decision: **which rulesets to select, for which components, for which risks, and under which quality criteria**.

After this lesson, you will be able to:

1. Inventory languages, frameworks, team-owned code, and the attack surface of each service.
2. Distinguish syntactic pattern rules, data-flow rules, deep queries, and business logic tests.
3. Prioritize rules/query packs by vulnerability class, exposure, and data sensitivity.
4. Select starting configs for Semgrep/CodeQL, add custom rules when needed, and test rules on positive/negative cases.
5. Evaluate true/false alerts, set quality gates in CI/CD, and track uncovered gaps.

## 2. Understanding What Is Being Selected

| Term | Meaning | Example |
| --- | --- | --- |
| **Rule/query** | A check with specific detection conditions | Detect OS command using untrusted data; detect unsafe deserialization call |
| **Ruleset/query suite/query pack** | Collection of multiple rules/queries with a defined scope | Python ruleset; CodeQL's extended security checks |
| **Source** | Point where data may be controlled by users/external parties | HTTP query/body, webhooks, queue messages, uploaded file content |
| **Sink** | Sensitive operation when receiving uncontrolled data | SQL execution, command execution, HTML renderer, file access, outbound HTTP requests |
| **Sanitizer/validator** | Control that can reduce or eliminate a dangerous data path in a specific context | Parameterized SQL query, URL allowlist, path and permission checks |
| **Taint/data-flow analysis** | Tracking data from source to usage across variables, functions, and operations | `request.args["next"]` → intermediate variable → `redirect(...)` |
| **Coverage** | Portion of code, languages, components, and risk classes actually checked | Java repo analyzed with valid build; API handlers within query scope |
| **Finding** | Alert emitted by a tool, requiring verification | "Possible SQL injection" at a sink; not yet proof of successful exploitation |

### 2.1. Pattern Rules vs Data-Flow Rules

A syntactic rule can match `eval(...)` or `subprocess.run(..., shell=True)`. It is useful for spotting notable API usage, yet **the presence of a dangerous function is insufficient to confirm an exploitable vulnerability**: the argument may be a safe constant, execution privileges may be restricted, or data may already be controlled.

Data-flow rules track how untrusted data travels from *source* to *sink*. This often reduces noise in vulnerability classes such as SQL injection, command injection, SSRF, or path traversal, though accuracy depends on language, framework, and library models, sanitizer identification, and interprocedural/cross-file tracking capability.

`CodeQL` provides semantic analysis models and query/data-flow capabilities for many supported languages; `Semgrep` offers a mix of syntactic rules and data-flow analysis depending on rule type and capabilities of the version/edition in use. **Do not assume every rule or every kind of cross-file analysis is available in all product configurations.** Verify current language and analysis-mode support when setting up real environments.

### 2.2. SAST Does Not Replace Other Verification Layers

| Need to detect | Appropriate choice |
| --- | --- |
| Unsafe coding patterns, data flowing to dangerous sinks | **SAST** with language- and framework-appropriate rules/queries |
| Cloud, Kubernetes, Terraform, Dockerfile misconfigurations | **IaC/configuration scanning**; can integrate matching tools/rules while managing scope separately |
| CVEs in libraries/dependencies | **SCA/dependency scanning** and SBOM/patch management |
| Keys/tokens committed to code repositories | **Secret scanning** paired with revocation and rotation workflows |
| Bugs in running apps, headers, runtime configs, exposed endpoints | **DAST** such as ZAP and API testing |
| BOLA/IDOR, per-tenant authorization, or business logic flows | **Role-based functional/security testing** and logic review; SAST/DAST assist but rarely suffice alone |

A "0 findings" result only describes the rules executed over the scoped code, not proof that the application has no vulnerabilities.

## 3. Step 1: Profile Each Component's Technology Stack

Never select a "company-wide ruleset" without knowing **languages and attack surfaces at the repo/component level**. A single learning platform may contain a TypeScript frontend, a Java API, a Python worker, YAML/Terraform configs, and libraries with different risk profiles.

### 3.1. Data to Record

- **Source code:** repo, directories, branch/commit, languages, runtime versions, build system, auto-generated code, and third-party code.
- **Frameworks and libraries:** e.g., React/Next.js, Express, Spring Boot, FastAPI/Django, ORMs, template engines, HTTP clients, and parsers.
- **Attack surface:** public APIs, admin endpoints, webhooks, queue tasks, upload handlers, input-taking CLIs, data pipelines, command-execution features.
- **Data to protect:** learner profiles, grades, access tokens, API keys, submissions, and personal data.
- **Trust boundaries:** Internet → API; account A → resource B; worker → file/object storage; API → database; CI → artifacts/deployment.
- **Tool capability:** is the language supported, is build/compile needed to analyze, are rule packs available or do custom rules need authoring?
- **Scope and ownership:** who handles alerts, who approves exceptions, and which paths are excluded with justification.

### 3.2. Example Profile

Suppose an **illustrative learning system** has three components:

| Asset | Language/framework | Entrypoints/key risks | Rule selection direction |
| --- | --- | --- | --- |
| `student-web` | TypeScript + React | User data rendered in DOM, redirect URLs, client-side tokens | XSS/DOM sinks, unsafe HTML, URL construction, info exposure; React-appropriate rules |
| `enrollment-api` | Java + Spring Boot | REST APIs, DB, student/instructor permissions, uploads | SQL injection, command injection, path traversal, parser configs, authn/authz behavior |
| `grade-worker` | Python | Reading submission files, queue messages, subprocesses, and payload URLs | Command injection, unsafe deserialization, path traversal, SSRF; queue/parser rules |

This is a hypothetical example, not an inventory of real project repositories. Each environment must be verified against actual manifests/builds, source code, and architecture. When a monorepo has multiple languages, **multiple corresponding rulesets** must be used rather than letting the language with the most lines represent the entire system.

## 4. Step 2: Map Languages, Frameworks, and Risk Classes

A baseline ruleset generally includes common per-language checks; from there, add rules directly tied to the system's frameworks, libraries, and data flows.

| Technology group | Risks worth considering | Key context for selecting rules |
| --- | --- | --- |
| **JavaScript/TypeScript (server)** | Injection, SSRF, path traversal, unsafe redirects, improper token handling | Express/NestJS/Node HTTP clients; request sources to DB, shell, URL, filesystem |
| **JavaScript/TypeScript (browser)** | DOM XSS, `dangerouslySetInnerHTML` risks, data leaks, untrusted URLs | React/Vue/Angular and actual DOM APIs; distinguish safe rendering from raw HTML |
| **Java/Kotlin backend** | SQL injection, XXE, deserialization, command injection, path traversal, TLS misconfig | Spring, JDBC/JPA, XML parsers, controller/service code, Java/Gradle/Maven builds |
| **Python backend/worker** | Unsafe deserialization, command injection, SQL injection, SSRF, unsafe template usage | Django/FastAPI/Flask, Celery, subprocess, pickle/YAML, SQLAlchemy |
| **Go** | SQL injection, SSRF, path traversal, command execution, unsuitable crypto | `net/http`, `database/sql`, `os/exec`, templates, and routers |
| **PHP** | SQL injection, file inclusion, XSS, command injection, uploads | Laravel/Symfony or plain PHP, templates, and file-handling APIs |
| **C/C++ or Rust using unsafe code** | Memory safety, buffer handling, use-after-free, FFI, and unsafe blocks | Query capability of tools; add sanitizers, compiler checks, and fuzzing when appropriate |
| **YAML/Terraform/Kubernetes/Dockerfile** | Overly broad permissions, network/secret configs, unsafe images/capabilities | Use format-appropriate IaC/config rules; do not mislabel as application data-flow testing |

This list provides **risk orientation**, not a claim that any specific ruleset catches all these bug classes perfectly. For each language, inspect the actual rule/query catalog, version, and tool documentation before enabling. A rule tagged with OWASP Top 10/CWE only describes a threat category; the tag does not guarantee accuracy or coverage.

### 4.1. Selecting by Framework and Coding Idioms

For instance, a Java backend using **JPA with parameter binding** needs rules that distinguish parameterized queries from queries concatenated with user input. A React frontend leveraging default escaping should not flag every JSX expression as XSS; focus on paths reaching `dangerouslySetInnerHTML` or unsafe DOM APIs. A Python worker reading queue payloads still receives untrusted input, even though it **does not accept HTTP directly**.

For frameworks poorly modeled by the tool, generic rules may **miss** data passed through wrappers, helpers, or internal libraries. Document this gap and consider custom sources/sinks/sanitizers or targeted security tests.

## 5. Step 3: Prioritize by Application Risk

Do not dump every alert into a single queue. Before rollout, assess **exposure, affected data, business impact, and actual controls**.

| Case | Initial priority | Rationale |
| --- | --- | --- |
| Internet-sourced data flowing to SQL execution or OS command | **P1** | Risk of data compromise or dangerous command execution |
| Reading user-submitted files with risky parsers/serializers | **P1** | Untrusted input impacts background processing services |
| Public endpoint fetching user-supplied URLs | **P1** | SSRF risk targeting internal services/metadata |
| Frontend passing external content into unsafe DOM sinks | **P1/P2 depending on context** | Impact depends on data controllability and user privileges |
| Legacy crypto algorithms/settings in low-sensitivity flows | **P2/P3 after verification** | Must assess execution path, security requirements, and existing controls |
| Style/code-smell rules unrelated to security | **P3 or separate from security gate** | Aids code quality but should not clutter risk reporting |

**P1/P2/P3 here are internal triage queue labels**, not CVSS scores, fixed severities, or vulnerability conclusions. For actual findings, severity also depends on exploitability, required permissions, data, environment, and defense-in-depth layers.

### 5.1. Risk Matrix for Rule Selection

A decision record can use four components: **E** (exposure), **D** (data sensitivity), **I** (impact if exploited), and **C** (existing control gaps), each scored 1 to 3. You can compute **E × D × I × C** as a *screening metric to prioritize work*, yet **never use it as a vulnerability score or exploitation probability**, and never let it replace security team judgment.

For example, an SSRF rule targeting a public API accepting user URLs should outrank an SSRF rule for an internal tool taking only fixed URLs. Yet if evidence shows the internal service connects to an especially sensitive system, the order can flip; risk profiles must allow adjustment.

## 6. Process for Selecting and Validating Rulesets

A repeatable eight-step process:

1. **Define scope:** list repos, folders, languages, frameworks, versions, deployment environments, and owners.
2. **Map risks:** list untrusted data sources, sensitive sinks, permission boundaries, and specific security requirements.
3. **Select an appropriate default set:** start from security checks maintained by the tool for your language/framework; record pack name, version, and analysis mode.
4. **Read each major rule group:** review descriptions, match conditions, confidence levels, negative/positive examples, CWE tags, and analysis limits.
5. **Cross-check rules against real code:** confirm APIs and wrappers present; inapplicable rules should be excluded from gates with clear reasons.
6. **Run a baseline on a fixed commit:** collect finding counts by rule/severity/component; sample representative findings to measure precision and triage effort.
7. **Author tests for gaps:** add custom rules or queries when the tool misses critical data paths; include positive/negative examples.
8. **Roll out CI/CD in phases:** start with non-blocking reporting, then block new, high-confidence, vetted alerts; monitor performance impact and update periodically.

### 6.1. Auditable Decision Table

| Attribute | Information to record |
| --- | --- |
| `asset_id` / `repository` / `commit` | Exact codebase analyzed |
| `language` / `framework` | Applicable technology stack |
| `tool` / `ruleset` / `version` | Rule source and version; supports reproducibility |
| `risk` / `entry_point` / `data_class` | Risks and data motivating the scan |
| `rule_id` / `cwe` | Specific rule and issue category |
| `enabled` / `gate` | Whether rule runs and whether it blocks builds |
| `owner` / `decision_reason` | Accountable person and rationale for keeping/excluding |
| `coverage_limit` | Languages, helpers, build modes, or flows not covered |
| `last_reviewed` | Most recent review date and when to re-evaluate |

Never rely solely on "total enabled rules" to report coverage. Overlapping rules can emit multiple alerts for the same bug; conversely, hundreds of generic rules can still miss per-record authorization flaws.

## 7. Hands-On Rule Selection with Semgrep

### 7.1. Trial Run and Inspecting Results

Suppose **Semgrep CLI** is installed per vendor instructions and you are in an authorized test repository:

```bash
# Run suggested config for initial exploration.
semgrep scan --config auto --json --output semgrep-baseline.json .

# Once custom rules exist in rules/:
semgrep scan --config rules/ --json --output semgrep-custom.json .
```

`--config auto` may pull rules from external sources depending on tool context; in organizations with strict security/network rules, evaluate **ruleset provenance and how code/results are handled**, or use vetted, version-pinned rules. Registry pack names, rule lists, and analysis support can change; inspect resolved configurations rather than assuming `auto` always applies a fixed set.

Run a baseline to understand signal quality first. Review rule ID, file, line, severity, message, data source, and sink (if present). An unverified "HIGH" finding is an **alert**, not pre-proven evidence of an exploitable path.

### 7.2. Illustrative Custom Rule

For example, a Python worker needs attention whenever the program executes commands via a shell:

```yaml
# rules/python-process.yml
rules:
  - id: python.subprocess-shell-true
    languages: [python]
    severity: WARNING
    message: >-
      subprocess.run(..., shell=True) can be unsafe when command
      content is influenced by untrusted input. Review the data flow.
    metadata:
      category: security
      cwe: "CWE-78"
      technology: [python]
    pattern: subprocess.run(..., shell=True, ...)
```

This rule targets a **risky call pattern**: `shell=True`. It may match code running only a fixed command string without external input; therefore, read the context before concluding command injection. The goal is identifying places needing review; confirming an exploit path may require data-flow analysis or supplementary test cases.

Example used to test rule behavior:

```python
import subprocess

# ruleid: python.subprocess-shell-true
subprocess.run(command_from_request, shell=True)

# ok: python.subprocess-shell-true
subprocess.run(["git", "status"], check=True)
```

In Semgrep rule test suites, annotate code samples with `ruleid`/`ok` as supported by the tool to confirm cases that must match and cases that must not. Depending on CLI version, run the corresponding rule-testing command documented officially; never promote new rules to gates without positive/negative tests and trials on real code.

### 7.3. When Taint-Based Rules Are Needed

If an application uses internal wrappers, such as `request_data()` reading an HTTP body and passing it to `run_task()`, a syntactic rule inspecting a single call may fall short. You must define *sources* (HTTP data), *sinks* (shell invocation), propagation across functions, and **context-appropriate** sanitizers. Distinguish "string character checks" from real controls like non-shell APIs or passing constrained argument lists.

When a taint rule emits fewer findings than a pattern rule, **do not assume it is more accurate**; sources may be unmodeled or cross-file flows may lie outside the supported mode. Keep regression tests and manual reviews on high-impact flows.

## 8. Hands-On Query Suite Selection with CodeQL

CodeQL analyzes code inside a **CodeQL database** created per language/commit with matching configurations. Outcomes depend on **indexed source code, build/analysis quality, and the query suite** used. Do not treat "scan passed" as sufficient proof that most code was analyzed if the build failed or a monorepo language was forgotten.

In CodeQL code scanning integrations, common choices include:

| Query group | Selection purpose | Considerations |
| --- | --- | --- |
| **Default suite (`default`)** | Start with security checks offering strong precision and practical value in current setups | Verify exact query set/version and covered risk classes |
| **`security-extended`** | Expand security check coverage when the team can triage additional volume | Can increase analysis time and findings needing verification |
| **`security-and-quality`** | Include code-quality checks when the program calls for them | Do not treat every quality warning as a security vulnerability |
| **Custom queries/query packs** | Handle org-specific APIs, sanitizers, wrappers, sources/sinks | Requires maintainers, query tests, and version governance |

Illustrative configuration **for GitHub CodeQL code scanning integration**:

```yaml
# codeql-config.yml
name: "Security-focused CodeQL"
queries:
  - uses: security-extended
paths-ignore:
  - "generated/**"
```

The file above selects a query suite and restricts paths; selecting **languages and build modes** belongs in the corresponding workflow/runner configuration. `paths-ignore` has behavior and limitations varying by language/analysis mode, especially for compiled languages: verify your active integration's behavior, and **do not treat this configuration as an absolute barrier preventing files from being analyzed**. Exclude generated code only after verifying how it is produced, its owner, and its impact.

### 8.1. Choosing Queries by Risk Flow

- **Java Spring API:** prioritize queries tracing request sources to SQL/command/file paths and risky parsers; reconcile controllers, services, repositories, and Maven/Gradle builds.
- **TypeScript frontend:** prioritize queries for DOM XSS, untrusted URLs, HTML handling, and sensitive browser APIs; check whether queries understand the active framework/libraries.
- **Python worker:** prioritize queries tracking queue/file data to deserialization, shell, filesystem, HTTP clients, and templates; non-HTTP sources must be modeled.

A query can flag a specific sink call without confirming the route is actually reachable. If SSRF is suspected on a staging API, cross-check the finding against routing, inspect allowlist policies, and use safe integration/DAST tests to confirm the path without sending requests to unauthorized systems.

### 8.2. Criteria for Expanding Beyond Default

Move to `security-extended` or custom packs when: critical risks lack coverage; the team has capacity to triage findings; pipelines have sufficient resources; and new rules/queries are tested on real code with an owner. If expansion spikes noisy alerts, measure confirmation rates and triage cost before enabling org-wide gates.

## 9. Designing Layered and Per-Service Rulesets

A maintainable strategy organizes rules into layers:

| Layer | Examples | Rollout approach |
| --- | --- | --- |
| **A. Universal mandatory** | Hard-coded secrets, clearly dangerous APIs, high-confidence injection | Run on every PR for supported languages, avoiding overlap with dedicated secret scanners |
| **B. Language/framework-specific** | Java SQL, React DOM XSS, Python subprocess/deserialization | Run when repo has the matching framework and code paths |
| **C. Risk-surface-specific** | SSRF in webhooks/URL fetchers, upload path traversal, SQL in report APIs | Run by service, entrypoint, and risk priority |
| **D. Custom library/architecture** | Internal DB wrappers, sanitizers, custom API gateways | Custom rules/queries with owners, tests, and review schedules |
| **E. Exploratory** | New rules, lower confidence, poorly understood risk areas | Report-only initially; do not block CI until verified |

**A rule may conceptually span multiple layers; in configs, assign clear rule IDs, provenance, and versions to avoid two packs emitting redundant duplicate alerts.**

### 9.1. Example Matrix for the Learning System

| Service | Starter rule/query set | Risk-based additions | Supplementary tests |
| --- | --- | --- | --- |
| `student-web` (React/TS) | JS/TS security ruleset + default CodeQL queries | DOM sinks, unsafe redirects, client tokens, URL sources | ZAP/web tests for XSS and browser behavior |
| `enrollment-api` (Spring/Java) | Java ruleset + CodeQL security queries | SQLi, indirect authz checks, file upload, parsers | Two-student API tests; query and authz integration tests |
| `grade-worker` (Python) | Python ruleset + matching security queries | Queue sources, subprocess, parsers, path traversal, SSRF | Unit/integration tests with sample files and events |

For **IDOR/BOLA**, do not create false confidence by adding a rule "endpoint needs auth" and claiming authorization is covered. Authenticating a user does not prove they are authorized for **a specific record**. Tests across roles, objects, and tenants are mandatory.

## 10. Triaging Alerts and Handling False Positives

### 10.1. Evidence-Based Verification Workflow

When receiving a finding, read thoroughly:

1. **Rule ID and intent:** does the rule detect a dangerous API, source–sink flow, or framework config? Does it carry a fitting CWE tag?
2. **Code path:** which source controls the sink; is there an actually effective wrapper, validator, or sanitizer?
3. **Reachability:** is the snippet built, executed, reachable from an entrypoint, or fed untrusted external data?
4. **Impact:** which data/permissions are exposed; are there compensating controls such as parameter binding or allowlists?
5. **Verification outcome:** `confirmed`, `false_positive`, `accepted_risk`, `needs_investigation`; attach assignee and evidence.
6. **Retesting:** after fixing or updating rules, rerun SAST and corresponding behavioral tests; verify the finding vanished due to a real fix rather than lost coverage.

For example, a rule flags `subprocess.run(..., shell=True)` in an internal script. If the input is a constant string unaffected by users and runs in a locked-down environment, it may be a lower-priority alert or justified exception; if the input incorporates a student-submitted filename from a queue, analyze carefully and remediate properly.

### 10.2. Distinguishing Statuses

| Status | Use when | Required evidence |
| --- | --- | --- |
| `confirmed` | Real risk verified in code/config | Source–sink path, exploit conditions, or safe test results |
| `false_positive` | Rule misapplied or an existing control eliminates the reported risk | Code snippet, technical rationale, and scanner version |
| `accepted_risk` | Risk is real but organizationally accepted for a bounded period | Owner, business justification, compensating controls, approver, review deadline |
| `needs_investigation` | Insufficient data to verify | Open questions, assignee, and due date |
| `fixed_and_retested` | Remediated and re-verified | Commit/PR, regression test, deployed version, or rescan output |

Do not abuse inline comment suppressions to "clean up" reports; every exception must tie to a specific finding and change control. In code scanning outputs, duplicate alerts across packs/rules should be grouped to resolve root causes rather than summed as if they were independent vulnerabilities.

## 11. Integrating Rulesets into CI/CD

| Stage | Check content | Decision criteria |
| --- | --- | --- |
| **PR, fast feedback loop** | High-confidence rules for changed code; repo/language-scoped Semgrep; CodeQL where pipeline fits | Block verified high-impact new findings; keep an exception workflow |
| **Post-merge / main build** | Broader rulesets, CodeQL security suite, multiple languages and baseline code | Confirm complete build/analysis, record commit-linked reports |
| **Scheduled** | `security-extended`, experimental rules, re-checking baselines and suppressions | Batch triage, measure noise, update rules as threat sources shift |
| **Post-staging deploy** | ZAP and authorized API tests | Verify runtime behavior for key findings; never assume DAST sees every branch |
| **Post-fix / framework change** | Rule regression tests and business tests | No regression of bugs, no coverage loss from new configs |

### 11.1. Organizing Commands in a Pipeline

Once an internal ruleset sits in `rules/`, the pipeline can invoke:

```bash
# Run on the same commit as the build under test.
semgrep scan --config rules/ --json --output semgrep-results.json .

# Only enable fail-on-findings when rules are sufficiently reliable
# and finding-handling policies are clearly defined.
semgrep scan --config rules/ --error .
```

`--error` can fail the job when findings match active rules; if enabled before triaging a baseline, old alerts can block PRs across all teams. Organizations usually separate *new findings* from existing security debt, gating by severity/certainty with governed exception processes. Confirm how your active tool/CI calculates new findings instead of assuming diffing two scan outputs is exact.

CodeQL also needs branch and trigger awareness, matching languages, query suites, and upload/reporting mechanisms when using code scanning. Scans on improperly compiled code or missing modules must be logged as **coverage incomplete**, not "pass security."

### 11.2. Metrics Worth Reporting

- **Language/repository coverage:** repos/languages successfully analyzed out of total target scope.
- **Risk-rule coverage:** critical risk paths covered by rules/queries or compensating tests with evidence, plus gaps.
- **Finding validation rate:** ratio of confirmed findings out of triaged findings, broken down by rule and language.
- **False positive burden:** time spent on false alerts and the noisiest rules.
- **Time to remediate:** time to fix verified findings, segmented by priority.
- **Pipeline health:** scan durations, completion rates, and runs failing language/build analysis.

**Avoid equating "many findings = good scan" or "few findings = safe code."** The most meaningful metric is how many critical risk paths were analyzed and verified.

### 11.3. Data Protection and Reproducibility

Scan outputs can expose code snippets, internal paths, data evidence, and occasionally sensitive details. Upload reports only to authorized locations; avoid leaking real secrets/tokens in logs and artifacts. Record Semgrep/CodeQL versions, ruleset/query packs, commit, languages, build config, and scan duration. Pin vetted rule/pack versions or require review on upgrades to limit unexpected shifts.

## 12. Practice Exercise with Guided Answers

**Scenario:** a learning platform adds endpoint `POST /api/submissions/import` (Java) accepting CSV files, emitting events to a Python worker, with a TypeScript frontend displaying import feedback. The platform currently runs a generic JavaScript ruleset, with no Java/Python rules. The current SAST report says "0 findings."

**Task 1 — Define minimal scope table.** Identify the three components, languages, entrypoints, learner-controlled data, and sinks:

| Component | Untrusted sources | Potentially dangerous sinks | Rules to consider |
| --- | --- | --- | --- |
| Java API | Multipart CSV, filenames, metadata | Parsers, file access, DB, queue emission | File/path traversal, injection, and Java-appropriate parser checks |
| Python worker | Event payload, re-read file data | Parsers, subprocess, filesystem, HTTP client | Command injection, unsafe deserialization, path traversal, SSRF |
| TypeScript frontend | Error messages/filenames from API | HTML/DOM renderer, URL navigation | DOM XSS, raw HTML, untrusted URLs |

**Task 2 — Tooling and coverage selection.** Add matching Java/Python rulesets, retain TypeScript/frontend rules, align CodeQL across supported languages, and build tests for CSV import/queue/DOM. Never assume Semgrep completing on the frontend means the Java API or Python worker was scanned.

**Task 3 — Handling alerts.** Semgrep detects `shell=True` in the worker, yet that call runs a fixed command without queue input. Trace the data flow; you can lower priority or mark false positive if strong evidence holds. If a command string concatenates a user-submitted filename, prioritize fixing and verify safety before closing.

**Task 4 — CI/CD.** Run new rules in report-only mode on PRs during tuning; add positive/negative tests, owners, and policies; once triage data proves reliable, turn on risk-based gating. Use DAST/API tests on authorized staging to observe the import flow, without assuming ZAP can directly scan everything inside a worker lacking HTTP endpoints.

## 13. Pre-Finalization Ruleset Selection Checklist

- [ ] Listed repos, languages, frameworks, modules requiring builds, and actual versions.
- [ ] Mapped entrypoints, sensitive data, sources–sinks, and trust boundaries per service.
- [ ] Every ruleset has a rationale tied to specific risks plus provenance/version metadata.
- [ ] Rules/queries support the exact languages, frameworks, and analysis modes in use.
- [ ] Verified gaps caused by wrapper libraries, generated code, taint modeling, and build modes.
- [ ] Custom rules include positive/negative samples and an assigned maintainer.
- [ ] Baseline executed on an explicit commit; critical findings triaged with evidence.
- [ ] Blocking CI rules calibrated; policies cover security debt and governed exceptions.
- [ ] Business flows hard to detect statically have compensating tests; DAST stays within staging scope.
- [ ] Tracked coverage, confirmation rate, false positives, scan duration, and ruleset review schedules.

**Learning Takeaway:** A good SAST ruleset must **fit the code being written**, **align with application threats**, **be verified on real data**, and **remain maintainable in CI/CD**. Semgrep and CodeQL emit signals from source code; the DevSecOps practitioner's job is turning those signals into evidence-backed checks, pairing them with DAST and business tests so risks beyond rule capabilities are not missed.

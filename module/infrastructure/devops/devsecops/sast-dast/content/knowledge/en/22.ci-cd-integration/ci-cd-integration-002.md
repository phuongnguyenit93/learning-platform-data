# Running SAST in Pull Requests and Giving Feedback Near Changed Lines

## Learning Objectives

After this lesson, you can:

- Explain why **pull requests (PRs)** are an ideal checkpoint for SAST feedback and how scanning **with sufficient code context** differs from merely **reporting alerts near changed lines**.
- Accurately determine **base/head, merge-base, diff hunks, renamed files, source–sink flows, and baselines** to distinguish new, pre-existing, or newly observed findings.
- Design workflows using **Semgrep and CodeQL** to scan PRs, emit structured results like **SARIF 2.1.0 when supported**, and deliver alerts to the code review UI at accurate locations.
- Craft actionable feedback containing rule, snippet, confidence, risk, remediation hints, evidence links, and owners without leaking secrets or creating reviewer noise.
- Design **scan health gates, security policy gates, time-bound exceptions, and baseline triage** to avoid blocking every PR on legacy security debt or passing broken scanners.
- Protect CI environments when analyzing untrusted PRs, especially fork PRs: token permissions, secrets, CI events, build steps, and execution of PR-author-controlled code.
- Set up hands-on exercises, measure feedback quality, verify false positives, and connect with **DAST (e.g., OWASP ZAP)** in authorized staging.

## 1. Pull Requests Are DevSecOps' Early Feedback Loop

In the **DEVSECOPS_SAST_DAST** module, **SAST (Static Application Security Testing)** analyzes source code, syntax, dataflows, and certain config patterns **without sending exploit requests to a running application**. Tools like **Semgrep** and **CodeQL** help reviewers catch risky constructs before merge. **DAST (Dynamic Application Security Testing)**, such as **OWASP ZAP**, evaluates the behavior of a deployed application within an approved test scope.

PRs are the ideal time for authors to fix flaws in the very changes currently in front of them. Good feedback:

1. Arrives early and clearly connects to new code or affected data paths.
2. Binds to locations at the exact **commit and revision**.
3. States the **security hypothesis** without prematurely claiming an exploited vulnerability.
4. Separates **new PR-introduced alerts**, **known backlog**, and **expanded-coverage areas**.
5. Offers safe remediation guidance and verification steps, not just a rule name.
6. Avoids spamming duplicate comments or exposing sensitive data.
7. Handles scanner failures, suppressions, and exceptions transparently.

### 1.1. Ideal Workflow from Opening a PR to Merge

~~~mermaid
flowchart TD
    A[PR opened or updated] --> B[Resolve base/head, merge-base, commit]
    B --> C[Prepare pinned tools and rulesets]
    C --> D[Scan with full context: Semgrep and CodeQL]
    D --> E{Scan health and coverage met?}
    E -->|No| F[FAIL_SCAN / INCONCLUSIVE, state clear reason]
    E -->|Yes| G[Normalize results by repo and revision]
    G --> H[Compare baseline, file renames, and diff lines]
    H --> I[Classify new / backlog / affected / ambiguous]
    I --> J[SARIF/code scanning or selective PR feedback]
    J --> K[Triage, fix, test, and rerun on new commit]
    K --> L{Merge policy}
    L -->|Not met| K
    L -->|Met| M[Merge and monitor release]
~~~

**Distinction:** Workflow execution success **does not prove the application is secure**. Not every finding originates from PR code, and an alert absent from the diff **does not mean the bug does not exist**.

### 1.2. Two Distinct Goals in One PR Workflow

| Goal | Question | Testing Mindset |
|---|---|---|
| **Detection** | Does the code under evaluation contain risky data paths, constructs, or policies? | Scan with enough context; do not cut off relevant call paths |
| **PR Feedback** | Which findings relate to the change, and where should reviewers look? | Use diffs, changed sources, baselines, rule metadata, and annotation support |
| **Policy Gate** | Can the PR merge under security policy? | Separate confirmed findings, candidates, backlog, scanner failures, and exceptions |
| **Post-Merge Regression** | Does the issue persist in deployed builds or reappear? | Scan target branches, run integration tests, and run appropriate DAST |

A common winning pattern is **scanning broadly enough for context while prioritizing PR-relevant findings for display**. Scanning only changed files can speed up feedback for single-file rules, yet should never be equated with repo-wide scanning when rules need cross-file, dependency, or runtime context.

## 2. What Does SAST See Inside a PR?

### 2.1. Common Analysis Categories

| SAST Type | Example | What Tools May Miss |
|---|---|---|
| Pattern/AST | Dangerous API calls, hardcoded secrets, open configs | May lack user input or reachable paths |
| Dataflow/taint | HTTP source → helper → SQL/shell/HTML sink | Incomplete framework models; sanitizers or reflection hard to track |
| Framework security rules | SecurityFilterChain, annotations, handlers, templates | Policies living in gateways/services or runtime config |
| Code data exposure | Logging sensitive fields, overly broad responses | Dataset context, masking, actual permissions unknown |
| Separate dependency/config analysis | Risky packages and configurations | Not strictly source-code SAST; different scope and tools |

**Semgrep** is commonly used for syntax-pattern matching, plus dataflow modes depending on product/rule configuration. **CodeQL** builds a code database and runs queries over structure, call graphs, and control/data flow per language. No tool automatically understands all business authorization, gateway settings, or runtime paths.

### 2.2. A Small PR Can Still Trigger a Bug on Old Lines

Suppose the base branch already has a query helper:

~~~java
// File A: pre-existing repository helper.
List<Report> findByUnsafeFilter(String filter) {
    String sql = "SELECT * FROM reports WHERE " + filter;
    return jdbcTemplate.query(sql, rowMapper);
}
~~~

The PR adds a new controller:

~~~java
// File B: new code from the PR.
@GetMapping("/api/reports/search")
List<Report> search(@RequestParam String filter) {
    return repository.findByUnsafeFilter(filter);
}
~~~

This is an **intentionally insecure illustrative example**, not recommended code. If `filter` is user-controlled and the helper concatenates it into SQL syntax, the PR creates an HTTP-to-sink path **landing on legacy code lines**.

A flow-capable analyzer can show:

~~~text
Source: ReportController.java: newly added line
   ↓
Call: repository.findByUnsafeFilter(filter)
   ↓
Sink: ReportRepository.java: line outside the diff
~~~

If the pipeline keeps only findings whose **primary location** sits on added lines and drops all others, this case **vanishes from the PR**, even though the PR itself made the dangerous sink reachable. Inspect **source, sink, flow, and relation to changes** when supported, not line numbers alone.

### 2.3. Fallacy: “Scanning Only Diff Files Is Enough”

Scanning only changed files can:

- Miss helpers or sanitizers in unchanged files.
- Miss source and sink located in two different files.
- Miss security configs in gateways, CI, or Spring security chains.
- Lose build context required for CodeQL to construct an accurate database.
- Fail to catch existing bugs newly called by a new route.

Single-file **syntax rules** can use diff-scoped scans as a speed optimization, provided **reduced coverage is recorded**. Repo-wide security gates require periodic full scans on target branches or rule-tier enforcement.

### 2.4. Full Scanning Does Not Require Commenting on Every Legacy Bug

Repo-wide scanning preserves context, yet posting hundreds of legacy alerts onto every PR causes **alert fatigue**. A practical policy can:

- Surface findings **newly introduced or impacted by the PR**, with clear attribution.
- Track **legacy backlog** in team dashboards/tickets instead of spamming every PR.
- Highlight severe pre-existing alerts directly interacting with the change when review is needed.
- Enforce **separate gates** for confirmed vulnerabilities affecting releases, even outside changed lines.

Never use a PR display filter to delete finding records from governance systems.

## 3. Accurately Determining Base, Head, and Changed Lines

### 3.1. Base, Head, and Merge-Base

~~~text
main:    A -- B -- C -- D
              \
feature:       E -- F -- G

Current base branch: main at D
PR head: feature at G
Merge base of D and G: B
PR diff is usually based on B...G, depending on system/comparison target
~~~

The **base branch** is the PR target; **head** is the proposed branch/commit. **Merge-base** is the appropriate common ancestor of both commit histories in Git's model. As the target branch advances or the PR is rebased, diff lines and baseline results can shift.

Git's two-dot and three-dot syntax mean different things across commands. In **`git diff BASE...HEAD`**, Git typically compares **merge-base(BASE,HEAD)** with HEAD; verify exact targets and diff direction. Never reuse diff outputs from an older commit to annotate a PR updated via force-push.

### 3.2. Reference Git Commands for Reading Diffs

~~~bash
# Read-only examples for a test checkout with sufficient Git history.
git merge-base origin/main HEAD

# List changed files between merge-base and HEAD.
git diff --name-status origin/main...HEAD

# Diff without file content shown here.
git diff --unified=0 origin/main...HEAD -- src/main/java/
~~~

These are **illustrative commands**, not scripts run in this project. If CI performs a shallow checkout, `merge-base` may fail; fetch enough commits per policy. Using `origin/main` is valid only if your remote and target branch match that name.

### 3.3. Diff Hunks and “New Lines”

A hunk such as:

~~~diff
@@ -20,2 +20,4 @@
  old line
+String input = request.getParameter("filter");
+repository.findByUnsafeFilter(input);
  context line
~~~

The numbers after `+` in the hunk header represent **the line range in the post-change file**. For inline PR annotations, platforms generally require mapping from **source revision** to supported diff positions; not every line in a file appears in the patch view.

You cannot take **base-commit line numbers** and attach them directly to the head diff. Adding or deleting blocks earlier in the file shifts line coordinates substantially.

### 3.4. Renamed Files, Deletions, and Generated Code

| PR Change | Feedback Risk |
|---|---|
| File renamed | Path-based fingerprint changes; old finding looks new |
| Function moved | Source/sink lands on new lines; requires identity review |
| File deleted | Cannot comment on source locations removed at head |
| Generated files modified | Scans get noisy; verify generator source and exclusion policy |
| New route calls old helper | Primary location sits in unchanged file; diff-only filter misses it |
| Dependency/config modified | Risky flow changes without touching sink lines |
| Rebase/force-push | Previous scan comments and snapshots become stale |

When a finding cannot be reliably anchored to a PR line, use a **PR-level summary or code scanning dashboard link** instead of fabricating line numbers.

## 4. “New Finding” and “Finding Near Changed Lines” Are Not Synonymous

### 4.1. Four Dimensions of Comparison

| Question | Meaning |
|---|---|
| First time seen by scanner? | First-observed per tool/scope; could be from a new rule |
| Differs from an equivalent-scope baseline? | New-to-baseline; does not guarantee PR code caused the bug |
| Primary location inside the diff? | Has an anchor for inline commenting, yet does not prove PR caused root cause |
| Source/sink/codeflow depends on PR changes? | Deeper technical link requiring tooling and review |

In practice, assign distinct labels: **NEW_CANDIDATE**, **BACKLOG**, **AFFECTED_BY_PR**, **FIRST_SEEN_AFTER_RULE_CHANGE**, **BASELINE_INCOMPARABLE**, or **MATCH_AMBIGUOUS**, per internal policy.

### 4.2. Example of an Old Bug Sitting on a Changed Line

A PR merely renames a variable on a line with a dangerous call, causing that legacy line to appear as an added line in the diff. The scanner flags that line. **An inline annotation is still helpful** since the author is editing that block, yet you cannot conclude the PR **created the vulnerability** if it pre-existed.

Conversely, a PR adds a new API calling an unchanged legacy sink outside the diff: it can create a **genuinely new attack path** even though the primary location is off-diff. That is why you must track both **root-cause novelty** and **PR display surface**.

### 4.3. PR SAST Does Not Replace Post-Merge Checks

Tools may scan the head commit in isolation while the merged app combines head with an advanced target branch. If changes on both branches interact, post-merge behavior can differ. Depending on the platform, CI may scan a **synthetic merge commit** or PR head directly; always record **which revision was scanned**.

Post-merge scans on the target branch/actual build are especially important when:

- The PR was rebased or cherry-picked.
- Concurrent PRs modify the same security policy.
- Dependencies or generated sources change during build.
- CodeQL needs the repository's full build system.
- A bug is triaged against the deployed artifact rather than proposed code.

## 5. Integrating Semgrep into the PR Feedback Loop

### 5.1. Choosing the Right Rules and Scope

A PR Semgrep pipeline needs clear answers upfront:

| Decision | Sensible Example | Risk If Ignored |
|---|---|---|
| Ruleset | Java/Spring, SQLi, command injection, sensitive data rules | Unrelated noise or missed framework flaws |
| Languages | Java, YAML, JavaScript matching actual repo | Multi-language folders skipped |
| Included paths | Service sources and configs requiring review | Backend or policy files missed |
| Excluded paths | Build outputs, vendor code covered by separate policies | Overbroad excludes hide bugs |
| Rule mode | Pattern or taint analysis as configured | Mistaking pattern matches for proven flows |
| Resource caps | Timeouts, memory, max file size, workers | Slow pipelines or mid-run kills |
| Output data | JSON/SARIF with rule ID, location, native severity | Losing paths and triage context |
| Versions | Pinned, tested CLI and registry/ruleset | Rule drift breaks baseline comparisons |

Never enable an unreviewed broad ruleset and immediately turn every match into a merge blocker. Use **rule test fixtures**, false-positive metrics, and triage policies.

### 5.2. Sample Run Command for Authorized Repositories

Assume the CI job installed a **pinned and tested Semgrep version**:

~~~bash
# Example run in a PR checkout; not executed inside this lesson.
# p/owasp-top-ten is an illustrative registry config name;
# verify availability and scope in your environment.
semgrep scan --config p/owasp-top-ten \
  --sarif --output semgrep-pr.sarif .
~~~

Semgrep CLI may provide other options for rule selection, failure thresholds, or integrated CI products, and these can vary across versions. **Do not assume** modes share identical exit codes or baseline behavior. When driving Semgrep CLI directly, manage two separate outcomes:

- **Did the scan complete technically?** Did rules parse, files read, and reports emit as expected?
- **Did findings breach policy?** Are they candidates or verified, and how do they relate to the PR?

A non-zero exit code can mean a scan error or a configured fail-on-finding flag. Conflating the two prevents distinguishing **FAIL_SCAN** from **FAIL_SECURITY_POLICY**.

### 5.3. Custom Rule for Java Code: Review-Only Example

Suppose we want to spot Java code concatenating strings into JDBC SQL calls:

~~~yaml
rules:
  - id: training.java.jdbc-concat-review
    languages: [java]
    severity: WARNING
    message: >-
      Review string concatenation in SQL query;
      verify data source, query binding, and reachability.
    patterns:
      - pattern: $JDBC.query($BASE + $INPUT, ...)
~~~

This rule aims for **syntax review hints** and does not prove `$INPUT` is user-controlled. It can miss other query styles and must be tested against your exact Semgrep version's parser/matcher. Passing dynamic data to a query method **does not prove SQL injection** if the underlying query uses proper binding; read the actual logic.

Example of **bad feedback**:

~~~text
CRITICAL: SQL injection confirmed; block release immediately!
~~~

Better feedback at the **candidate stage**:

~~~text
Rule: training.java.jdbc-concat-review
Location: src/main/java/example/ReportRepository.java:48
Observation: String concatenation appears in a JDBC query call.
Verify: Does $INPUT come from a request, is it bound safely as a
data parameter, and is there a reachable execution path to this sink?
Priority: NEEDS_REVIEW; unverified at runtime.
~~~

For stronger signals, organizations can author taint rules with Java/Spring sources/sinks/sanitizers; never treat a simple pattern rule as equivalent.

### 5.4. Alerts Needing Context Before Commenting

Suppose legacy code has `executeUnsafe(...)`, and a PR adds a call to it. A Semgrep pattern catches the call on the new line without knowing whether arguments are controlled:

1. Bind the finding to the exact file/commit/head.
2. Inspect the call context and trustworthiness of arguments.
3. Check authorization policies or prior validation.
4. Confirm the rule flags a **pattern to review**, not proof of exploit.
5. Offer concrete actions: parameterization, allowlists, safe APIs, additional tests.

If a rule repeatedly produces false positives, refine the rule or add context and fixture tests. Never disable an entire ruleset just because one PR gets noisy.

## 6. Integrating CodeQL: Code Database, Queries, and Results

### 6.1. CodeQL Is Not “Grep on the Diff”

CodeQL generally extracts a **code database** from source/build and runs queries over that database. For Java/Kotlin, data quality depends on database build mode, build configuration, and extraction behavior.

Pipelines may use CodeQL CLI, an official versioned action, or platform code-scanning integration. Conceptual steps:

~~~text
Checkout selected source per CI policy
        ↓
Initialize CodeQL database/extractor
        ↓
Execute build if required by analysis flow
        ↓
Run selected security queries
        ↓
Export SARIF 2.1.0 or consumer-supported format
        ↓
Verify run, context, and source paths
        ↓
Feedback and PR baseline comparison
~~~

**Crucial point:** If the database holds only one module, queries give zero assurance about unextracted modules. For multi-language repos or generated code, verify expected languages, file counts, and build status.

### 6.2. Reference CLI Commands

~~~bash
# Illustrative syntax for Java projects; replace build command
# and query suite per repository, and pin CodeQL CLI version.
codeql database create codeql-db \
  --language=java-kotlin \
  --command="mvn -DskipTests package"

codeql database analyze codeql-db codeql/java-queries \
  --format=sarifv2.1.0 \
  --output=codeql-pr.sarif
~~~

These commands **are not executed here** and are not guaranteed for every project. Some projects use Gradle, autobuild/none modes, or different CI setups. Verify CLI flags, query suites, and dependency pinning in your deployed version.

When running CodeQL on **untrusted fork PRs**, the build step can run scripts, plugins, tests, or commands controlled by PR contents. Therefore control secrets/permissions—never treat building as read-only source inspection. That security boundary is covered separately below.

### 6.3. Primary Location Results and Taint Paths

Example finding with source in a new controller and sink in a legacy service:

~~~text
ReportController.java:24   <- new source in PR
ReportService.java:81      <- propagation
ReportRepository.java:43   <- old sink
~~~

CodeQL dataflow queries can emit **`codeFlows`** when modeled and supported by the exporter. Code scanning UIs can display traces step-by-step rather than a single inline comment on the added line.

When the primary location sits at the old sink:

- The finding is new against baseline yet **not on diff lines**.
- Comment on the **modified controller line** only if the relation is verified and platform-supported.
- Otherwise, emit a **PR summary** with flow path and link rather than inventing a location.

**Never alter `primaryLocation` in SARIF to an arbitrary diff line just to force UI inline comments.** Doing so corrupts provenance and misleads developers.

### 6.4. Handling Multiple Sources/Sinks Separately

If one sink receives data from two distinct sources, two valid findings may share the same sink location. Never deduplicate by **file + line** alone. Account for rule semantics, flow endpoints, and the producer's fingerprinting algorithm.

When a CodeQL query pack upgrades, a new result may be **`FIRST_OBSERVED_AFTER_RULE_CHANGE`**, not necessarily PR-created. Conversely, when a query is removed from a pack, its absence does not mean the bug was fixed.

## 7. SARIF and Feedback Near Changed Lines

### 7.1. Data Needed to Map Findings Back to a PR

**SARIF (Static Analysis Results Interchange Format)** version 2.1.0 commonly contains:

| Field | Purpose for PRs |
|---|---|
| `runs[].tool.driver` | Detector tool name/version |
| `rules[]` | Rule descriptions, docs, metadata |
| `results[].ruleId` | Rule associated with each finding |
| `results[].message` | Reviewer-facing message |
| `results[].level` | Notification level; not automatically business severity |
| `results[].locations` | File/line/column of primary location |
| `results[].codeFlows` | Source→sink path when emitted by producer |
| `partialFingerprints/fingerprints` | Cross-scan tracking per producer algorithm |
| `properties` | Custom metadata accepted by exporter/consumer |

SARIF is an **interchange format**, not a scanner. A parseable SARIF file does not prove findings are verified or will render properly in the PR UI.

### 7.2. Condensed SARIF Example

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "rules": [
            {
              "id": "training.java.jdbc-concat-review",
              "shortDescription": {
                "text": "Review SQL string concatenation"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "training.java.jdbc-concat-review",
          "level": "warning",
          "message": {
            "text": "Review potentially unsafe SQL string construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/ReportRepository.java"
                },
                "region": {
                  "startLine": 48,
                  "startColumn": 9
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

**ExampleSAST** is a fictional tool; the snippet was not generated by real Semgrep or CodeQL. On ingestion:

- Know the repo root, revision, and actual file holding line `48:9`.
- Never infer a result belongs to the diff merely because another part of that file changed.
- Never promote SARIF `warning` directly into confirmed `HIGH` risk.
- Never invent a source–sink path when `codeFlows` is absent.
- Without fingerprints, use a sound identity/baseline scheme rather than line numbers alone as unique issue IDs.

### 7.3. When Do Alerts Appear “Near Changed Lines”?

Code review interfaces can show:

- **Inline annotations** on exact new diff lines when platform-supported and location maps cleanly.
- **Code scanning alerts** anchored to repo files/lines with PR links.
- **PR status/checks** reporting finding counts and links to details.
- **Summary comments/check-runs** highlighting actionable issues with source links.

There is no guarantee a consumer comments inline on every line merely because SARIF has a `physicalLocation`. Rendering depends on **platform permissions, product tier, commit, base/head, file mapping, category, and PR annotation rules**.

### 7.4. Avoiding Fabricated Locations and Duplicate Comments

When the primary location sits off-diff:

1. Preserve the producer's **original primary location**.
2. If the flow passes through a changed line, record a **related changed location** in a structured triage record.
3. Post inline only when the comment **genuinely relates to that line** and the platform API allows it.
4. When uncertain, choose a **summary/check** linking to the original finding.

Pushing new commits to a PR should not spawn duplicate identical comments on every push. Use stable finding identities or code scanning systems with check-run updates to track results at the **current commit**. Stale comments must be marked stale once commits or paths change.

## 8. CI Workflow Architecture for Pull Requests

### 8.1. Functional Components

~~~text
PR event
  |
  +--> Job capturing revision, base/head, scope (low privilege)
  |
  +--> Semgrep job (reads code, emits raw/SARIF)
  |
  +--> CodeQL job (extracts/builds if needed, emits SARIF)
  |
  +--> Result validation and scan-health check job
  |
  +--> Baseline comparison + new/backlog/affected tagging job
  |
  +--> Job publishing findings/check summary to PR
  |
  +--> Merge gate per policy + owner/exceptions
~~~

Separate physical jobs are not strictly mandatory. Smaller pipelines can combine steps for speed, yet **logically** separate provenance, scan health, detection, and policy decisions.

### 8.2. Platform-Neutral Pipeline Blueprint

~~~yaml
# Conceptual model, NOT an executable GitHub/GitLab/Jenkins file.
workflow: pull-request-sast
trigger: [pull_request_open, pull_request_update]
inputs:
  target_branch: "main"
  source_revision: "<PR_HEAD_COMMIT>"
  baseline_revision: "<TRUSTED_BASELINE_COMMIT>"
  repository: "example/reports-api"
scan:
  - tool: Semgrep
    tool_version: "<PINNED_AND_TESTED_VERSION>"
    ruleset: "security-rules-r4"
    scope: "source + relevant configuration"
    output: "semgrep-pr.sarif"
  - tool: CodeQL
    tool_version: "<PINNED_AND_TESTED_VERSION>"
    query_suite: "security-queries-r4"
    build_profile: "java-pr-analysis"
    output: "codeql-pr.sarif"
validation:
  verify_json: true
  verify_sarif_21_schema: true
  verify_source_revision: true
  verify_scan_completeness: true
  preserve_tool_errors: true
comparison:
  baseline_requires_compatible_scope: true
  evaluate_renamed_files: true
  evaluate_changed_line_relations: true
feedback:
  inline_when_location_is_valid: true
  fallback_to_summary: true
  include_rule_and_fix_guidance: true
gate:
  invalid_scan_is_not_pass: true
  evaluate_new_confirmed_findings: true
  honor_approved_temporary_exceptions: true
privacy:
  read_only_scan_identity: true
  redact_secrets: true
  restrict_raw_artifacts: true
~~~

This blueprint states **intent only**. No universal CI schema exists for these fields; implementation requires translating them into platform syntax and pinning approved actions/containers/CLIs.

### 8.3. GitHub Actions Workflow Skeleton with Placeholders

An example illustrating the boundary between scanning and uploading:

~~~yaml
# SKELETON NOT RUNNABLE AS-IS:
# Replace all PINNED_* with approved commits/actions or tools,
# provision the scanner in the runner, and check repo code-scanning rules.
name: PR SAST review
on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

jobs:
  scan-semgrep:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout PR revision
        uses: actions/checkout@PINNED_REVIEWED_COMMIT
        with:
          persist-credentials: false

      - name: Install approved Semgrep
        run: echo "Replace with a pinned, approved tool installation"

      - name: Run SAST
        run: |
          semgrep scan --config p/owasp-top-ten \
            --sarif --output semgrep-pr.sarif .

      - name: Validate scan output
        run: |
          test -s semgrep-pr.sarif
          jq -e '.version == "2.1.0" and
            (.runs | type == "array")' semgrep-pr.sarif
~~~

**Do not put this workflow straight into production:** `actions/checkout@PINNED_REVIEWED_COMMIT` is a placeholder, Semgrep installation is stubbed, and error/gating branches are incomplete. The template illustrates **PR triggers, read permissions, and verifiable artifact generation**.

Depending on version and setup, `on` and event syntax belong to GitHub Actions; GitLab CI or Jenkins require equivalent contracts. Do not treat this workflow as a production-tested check.

### 8.4. Managing Checkouts, Caching, and Snapshots

A PR can receive new commits while a scanner is still running. To avoid stale results:

1. Record the **scanned source revision SHA** in a manifest at job start.
2. Verify SARIF/annotations bind to **that SHA**, not a moving branch name.
3. Cancel or mark stale older runs using CI concurrency controls.
4. When using dependency caches, use trustworthy cache keys; never let untrusted forks write cache entries executed by higher-privilege jobs.
5. When a PR rebases or the target branch moves, recompute diffs/baselines and verify compatibility.
6. Store the exact merge-base when used for source comparison rather than substituting the PR's initial commit.

A check passing for commit `c100` **does not pass** newly pushed commit `c101`. Branch protection must require **valid checks on the current revision** per platform capabilities.

### 8.5. Not Every Repository Change Needs Identical Cadence

| Change Type | Suggested Strategy |
|---|---|
| Docs-only PR | Can skip heavy build tools if path policy is explicit and security configs are untouched |
| PR modifying Java/Spring service | Semgrep + CodeQL at full needed scope; prioritize code feedback |
| PR modifying security policies, CI, ingress | Scan config rules and review trust boundaries, not only Java source |
| PR modifying dependencies/build scripts | Watch supply-chain and CI build-step execution risks |
| PR modifying generated code | Review generator sources; do not blindly exclude executable code |
| Large multi-module refactor PR | Full cross-module scan or build profile with sufficient scope |

Never optimize for speed by skipping **all** checks when a PR touches only YAML files: YAML can hold security policies, workflow token permissions, or Actuator/ingress configs.

## 9. Protecting the CI Environment from Untrusted PRs

### 9.1. PR Source Code Can Be Untrusted Input

Especially with fork PRs or unapproved contributors, checked-out contents can include:

- Code executed at build time, annotation processors, setup scripts, plugins, or tests.
- Modified scanner configs or shell commands.
- Dependencies, hooks, or package scripts making outbound calls.
- Payloads trying to exfiltrate environment variables, credentials, or tokens.
- Unsafe file paths or messages later interpolated into shell commands.

**SAST is not always “just reading files”.** Semgrep in some modes reads external rules/configs, CodeQL often runs builds, and other CI steps execute PR code directly.

### 9.2. Least-Privilege Rules

| Component | Recommended Policy |
|---|---|
| Untrusted PR scan job | Necessary read-only token; no production secrets |
| Checkout | Do not persist credentials in workspace unless needed |
| Runner | Isolated, ephemeral, never a host with broad internal privileges |
| Build | No cloud credentials, deployment tokens, or repo write rights |
| Artifacts | Never treat untrusted PR outputs as safe to execute |
| Comment/ingest job | Appropriate privileges in trusted context; validate inputs and provenance |
| Network | Restrict egress where supported; no direct bridge to production |
| Cache | Never use untrusted caches to feed scripts into privileged jobs |

When a workflow needs permissions to upload SARIF to code scanning or post comments, **available permissions vary by event/fork and platform**. Never grant broad write permissions to the entire workflow for one small step.

### 9.3. Special Warning on `pull_request_target`

In GitHub Actions, **`pull_request_target`** runs in the context of the target branch with a different privilege profile than **`pull_request`**. A dangerous anti-pattern:

~~~text
Privileged PR-target workflow
   + Checkout untrusted fork head content
   + Run build/npm install/script from fork
   + Secrets or write-token available in job
   = Trust boundary broken
~~~

Do not switch every job to `pull_request_target` just to bypass fork PR upload/comment limits. If you must **separate a privileged result-processing job**, build an explicit trust boundary: the scanning job holds no secrets, while the trusted job only reads/validates report structure, verifies provenance, and **never executes code/scripts/artifacts produced by the PR**.

A `workflow_run` or downstream job consuming artifacts from an untrusted workflow can also create privilege escalation via unsafe archive extraction, script execution, or trusting unverified artifact metadata. Validate inputs and limit permissions at every step.

### 9.4. Where Are Rules and Configs Loaded From?

If a PR can edit Semgrep rules or CI configs, it can shrink coverage or disable rules while dashboards still report “0 findings”.

Sound design requires:

- Pinning tool/ruleset versions or fetching critical policies from an appropriate **trusted source**.
- Requiring mandatory reviews on changes to rules, include/exclude lists, security workflows, and tool installers.
- Recording ruleset hashes/versions in the scan manifest for baseline comparison.
- Separating checks for **valid rule file** vs **rules actually executed**.
- Keeping positive-control fixtures that detect disabled scanners or dropped coverage.

Never treat a rule file inside a PR branch as proof the ruleset was approved by security owners.

### 9.5. Preventing Secret Leaks in Messages and Logs

Warnings can capture literal code values, URLs, filenames, or HTTP evidence. When emitting SARIF or posting comments:

- Never print token values, passwords, private keys, or hardcoded secrets.
- Mask or strip snippets containing sensitive data before writing to multi-user surfaces.
- Never attach private raw ZAP requests/responses to public PRs.
- Limit artifact permissions and retention according to repository sensitivity.
- Never use a credential-bearing URL as a source link.
- Never dump the entire CI environment to debug scanner failures.

When real secrets appear, trigger proper response/rotation workflows instead of multiplying copies of the secret across tickets, logs, and reports.

## 10. Baseline Comparison and Finding Classification Before Feedback

### 10.1. What Makes a Good Comparison Baseline?

~~~yaml
# Internal manifest example, NOT a tool schema.
baseline_id: "base-main-c100"
repository: "example/reports-api"
source_revision: "c100-example"
branch: "main"
scanner:
  tool: "CodeQL"
  version: "<PINNED_VERSION>"
  query_pack_version: "r4"
scope:
  language: [java]
  include: [src/main/java]
  exclude: [generated]
run_health:
  completed: true
  database_build_complete: true
~~~

Current scan results must be compared against a baseline with **compatible rules, scope, and source**. An issue seen for the first time after enabling a new rule should be marked **`FIRST_OBSERVED_AFTER_RULE_CHANGE`**, not blamed on the latest PR.

### 10.2. Identity for a Source Alert

For SAST, identity candidates include:

~~~text
repo + rule semantics + normalized source location
    + primary sink / code flow identity + producer fingerprint
~~~

**Never rely on file + line alone** because added lines or file moves alter coordinates. Never make severity, scan time, or PR title core identity keys; those fluctuate while the root cause stays the same.

If producers emit `fingerprint` or `partialFingerprints`, use them while watching for collisions and stability limits. Never assume two tools use the same algorithm or that one fingerprint survives every refactor.

### 10.3. Practical Classification Rules

| Comparison Result | Label and Action |
|---|---|
| In baseline and still present, same root cause | `BACKLOG` / `OBSERVED_AGAIN` |
| No match, same scope/rules, PR created new code path | `NEW_CANDIDATE`; verify cause |
| Result in renamed file, unchanged flow | `IDENTITY_REVIEW`; may remain backlog |
| New rule pack newly flags old code | `FIRST_OBSERVED_AFTER_RULE_CHANGE`; triage existing debt |
| Primary location in old file yet source on new line | `AFFECTED_BY_PR`, may need urgent review |
| Previously `FIXED_VERIFIED`, reappears after change | `REOPEN_PENDING_REVIEW`, verify regression |
| Scanner skipped module or build failed | `OUT_OF_COVERAGE` / `RUN_PARTIAL`, never auto-close |
| Identity unclear due to structural refactor | `MATCH_AMBIGUOUS`; review, never auto-merge |

Never auto-transition **`NOT_OBSERVED`** to **`FIXED_VERIFIED`** solely because a new run emitted no alert. Require fix evidence, sufficient scan scope, and regression tests.

### 10.4. Reviewer Display Filters Must State Their Rationale

A feedback policy can prioritize:

1. New findings **on diff lines** with notable confidence/risk.
2. New findings caused by **new dataflows** whose primary location sits in legacy code.
3. Previously verified-fixed findings reintroduced by the PR.
4. Release-blocking backlog findings if the PR interacts with them.
5. Items needing review due to rule/scope shifts without proving PR authorship.

Each item should state **why-shown**: on diff, in affected flow, reintroduced, or release-policy impact. Avoid giving reviewers the impression that every alert shown on a PR was authored by the PR creator.

### 10.5. When a PR Only “Touches” a Sink

A formatting or refactoring change places a primary location inside a new hunk while source and sink pre-existed. If the full base scan already held the exact finding:

~~~text
Relation to PR: touched-location
Issue lifecycle: backlog-open
Created by PR: not established
Suggested action: fix if feasible, or link existing owner/ticket
~~~

This provides helpful feedback without misplacing blame. Gating varies by policy: some organizations apply a “boy scout rule” to touched files while others isolate legacy debt; document the rule explicitly rather than letting people pass or block arbitrarily.

## 11. Designing Immediately Actionable Feedback in Code Review

### 11.1. A Good Security Comment Answers Five Questions

1. **Where?** File, line, and scanned revision.
2. **What is the issue?** Which construct or flow the rule flagged.
3. **Why is it relevant to this PR?** Diff line, new source, affected sink, or regression.
4. **What must be verified?** Reachability, permissions, sanitizers, confidence, or runtime context.
5. **How to fix it?** Patterned remediation, regression test, rule doc or authorized ticket link.

Example of a **poor comment**:

~~~text
HIGH VULNERABILITY! Fix immediately!
Rule: java-sql-concat
~~~

A more **actionable comment**:

~~~text
SAST / NEEDS_REVIEW
Rule: training.java.jdbc-concat-review
Location: src/main/java/example/ReportRepository.java:48
PR relation: New controller passes request filter to this helper.

Observation:
  Filter value may participate in SQL string concatenation.
Not yet verified:
  Is the call path live in deployed builds and is input normalized?
Recommendation:
  Consider bound parameters instead of SQL string concatenation;
  add synthetic-data tests and verify tenant scoping.
Source:
  Authorized CodeQL/Semgrep report, commit c120.
~~~

Do not paste sensitive payloads, tokens/PII, or unnecessary proprietary source into comments. If unconfirmed, use **candidate/needs review**, never “exploited vulnerability”.

### 11.2. Inline Results and Summaries Should Complement Each Other

| Format | When to Use | Limitation |
|---|---|---|
| Inline comment | Exact position in current hunk, clear fix action | Can get noisy or stale after rebase |
| Code scanning annotation | Producer/consumer maps SARIF cleanly to file/line | Depends on platform, permissions, and source paths |
| Check-run summary | Many findings or primary location off-diff | Less visual than inline code comments |
| Dashboard/ticket | Legacy backlog, correlation, owners/SLAs | Not immediately visible beside PR lines |
| Security review blocking status | Finding breaches merge policy | Requires clear rationale and exception workflow |

A good pipeline **need not comment on every finding**. If CodeQL reports a flow ending at a legacy sink, retain the code-scanning result and place a **link plus explanation** in the PR; add inline feedback only where safe mapping to the new source line exists.

### 11.3. Normalized Feedback Data Structure

~~~yaml
# Illustrative internal record, not a SARIF/GitHub Checks schema.
finding_id: "FND-PR-EXAMPLE-17"
producer: "CodeQL"
source_rule_id: "lab.java.sql-flow"
repository: "example/reports-api"
revision: "c120-example"
source_location:
  file: "src/main/java/example/ReportRepository.java"
  line: 48
change_relation:
  type: "FLOW_TOUCHES_CHANGED_LINE"
  changed_file: "src/main/java/example/ReportController.java"
  changed_line: 24
baseline_classification: "NEW_CANDIDATE"
triage_status: "NEEDS_REVIEW"
priority: null
owner: "team-reports"
feedback:
  surface: "PR_SUMMARY_WITH_SOURCE_LINK"
  body: "Review request input reaching SQL construction."
  suggested_fix: "Use a bound parameter and add a regression test."
evidence_ref: "restricted-artifact://scan-17"
~~~

All URLs/IDs are fixtures. This represents a **pre-rendering record**, not YAML natively parsed by platforms to post comments. Include `changed_line` only when the flow link is verified; never fabricate lines to force inline annotations.

### 11.4. Fix Suggestions Must Preserve Function and Policy

For Java queries, suggesting:

~~~java
// Illustrative direction: bind data parameter, do not concatenate input into SQL syntax.
String sql = "SELECT * FROM reports WHERE title LIKE ?";
String pattern = "%" + requestedText + "%";
return jdbcTemplate.query(sql, reportMapper, pattern);
~~~

This snippet alone does not cover every requirement: `LIKE` wildcards need escaping if literal matching is required, private resources need tenant/owner filters, and tests must confirm expected behavior.

For authentication/authorization findings, “hide the UI button” is **insufficient**. Comments must direct authors to backend policy enforcement and actor/action/object tests.

### 11.5. Preventing Spam and Keeping Feedback Tied to Commits

Recommended rules:

- At most one active comment per finding identity per policy.
- Tag comments with scan ID, head SHA, tool/ruleset, and source link.
- On PR updates, link to current results and mark older summaries stale.
- Alerts duplicated across two tools can be **correlated** in descriptions while preserving separate origins.
- When suppression or triage changes, update status rather than posting identical new comments.
- Never wipe history when resolving comments; keep evidence/decisions in the security store.
- Give reviewers a path to flag **“needs more evidence” or “proposed false positive”** with rationale.

Slower, accurate, low-noise feedback is far more valuable than instant comments anchored to wrong lines. Measure latency, false-positive rate, and adoption—not comment counts alone.

## 12. Merge Gate Policy: Scan Health Differs from Risk

### 12.1. Two Separate Gate Types

**Scan health gate** evaluates scan trustworthiness:

~~~text
Tool installed and pinned?
Rules parsed and expected rules loaded?
Expected languages/files/modules scanned?
Database build/extraction complete?
SARIF/native report structurally valid?
Results associated with correct revision?
Scan timeouts/crashes handled?
~~~

If any fail, outcome should be **`FAIL_SCAN`**, **`BLOCKED`**, or **`INCONCLUSIVE`**, never “PR safe due to 0 findings”.

**Security policy gate** evaluates observed and triaged issues:

~~~text
New confirmed vulnerability over threshold?
Known confirmed high-risk backlog affecting release?
Reintroduced issue after a verified fix?
Risk exception approved, scoped and still valid?
Finding uncertain enough to require a human security review?
~~~

Never treat SARIF level `error` or Semgrep severity as **`confirmed critical`**. Know rule definitions, confidence, impact, and repository context.

### 12.2. Illustrative Gate Matrix

| Condition | Suggested Status | Decision |
|---|---|---|
| Scanner failed to run or missed expected module | `FAIL_SCAN` | Block treating check as passed; fix pipeline |
| Invalid SARIF schema/file path | `FAIL_INGEST` | Fix exporter and rerun |
| New unreviewed SAST pattern match | `NEEDS_REVIEW` | Per policy: warn or require triage |
| Confirmed new PR-introduced vulnerability above threshold | `CONFIRMED_NEW` | Block merge per policy or authorized exception |
| Untouched P2 backlog item | `BACKLOG` | Track via ticket/SLA; gate via product release policy |
| Previously `FIXED_VERIFIED` bug returns with evidence | `REINTRODUCED` | Escalate and require regression fix |
| Verified false positive | `FALSE_POSITIVE` | Suppress with rationale, scope, and reviewer |
| Valid accepted risk | `ACCEPTED_RISK` | Honor approval; do not delete or mark fixed |
| DAST failed to authenticate test principal | `BLOCKED_AUTH` | Never count as PASS or BOLA fix verification |

This policy is **illustrative**, not an industry-mandated threshold. Organizations must define who can block, who approves exceptions, and expiration windows.

### 12.3. Baseline Strategy Choices for Gates

Many workflows aim to **“introduce no new flaws above threshold”** so PRs do not carry the weight of all historical debt. To do this safely:

1. Manage confirmed backlog independently with owners/SLAs.
2. Ensure baselines use compatible scans/rulesets/scopes.
3. Prevent **PR-reachable or reintroduced** flaws from slipping past primary-location-only filters.
4. Enforce policies for severe legacy backlog impacting releases.
5. When baselines break, never default all findings to “old” to pass the gate.

A PR reformatting code should not be blamed for creating a months-old SQL injection; yet a PR opening public access to an endpoint housing an old sink substantially raises risk and requires review.

### 12.4. Exceptions Do Not Replace Fixes

When temporarily accepting risk, exceptions should capture:

| Field | Rationale |
|---|---|
| Issue ID and fingerprint | Know exactly which finding is accepted |
| Repo/branch/endpoint/scope | Avoid disabling rules product-wide |
| Rationale and evidence | Separate false positives from real accepted risks |
| Approver | Clear accountability |
| Expiration timestamp | Force periodic re-review |
| Compensating controls | Reduce reachability or impact meanwhile |
| Remediation plan | Prevent permanent suppression |

**Suppressions** can live in tools, code, or governance systems, each with limits. Never turn off an entire rule or exclude a module just to turn a PR green. When expired or context shifts, re-evaluate the exception.

### 12.5. Separate Detection State from Reviewer Decisions

A clear model:

~~~text
Tool result:     warning / rule matched
Analysis state:  new-candidate / backlog / affected-by-PR
Triage state:    needs-review / confirmed / false-positive
Policy decision: warn / hold / fail / accepted exception
Release state:   pending / merged / deployed / verified
~~~

Never overload one status column with all five meanings. A tool warning can become a confirmed P1 once DAST/integration tests supply proof, or close as a false positive once safe parameterization is proven.

## 13. In-PR Triage: Handling False Positives and Insufficient Evidence

### 13.1. Five Response Tiers to Distinguish

| Label | Meaning | Action |
|---|---|---|
| `CANDIDATE` | Rule matched a suspicious pattern or dataflow | Read code, rule, and context |
| `NEEDS_REVIEW` | Source/guard/reachability unknown | Specify questions and verifier |
| `CONFIRMED` | Evidence proves policy violation or dangerous path | Propose fix, test, severity/priority |
| `FALSE_POSITIVE` | Finding hypothesis disproven with proper evidence | Record rationale and narrow suppression |
| `INCONCLUSIVE` | Missing data, failed scan, wrong session, or missing fixture | Never count as PASS; identify blocker |

Never label every Semgrep/CodeQL result `CONFIRMED` just because the tool finished. Conversely, a finding absent from the next run cannot be closed when rules or scope changed.

### 13.2. Shell Command False-Positive Example

Semgrep flags:

~~~java
new ProcessBuilder("sh", "-c", command).start();
~~~

Calling a shell merits review, yet proving actual **command injection** requires knowing:

- Is `command` built from user input or a fixed command set?
- Is there an allowlist, enum mapping, or context-proper validation?
- Does any alternate path bypass the guard?
- Does it run in an environment with sensitive privileges?
- Can the shell be avoided altogether?

If `command` comes from a server-side enum immune to external manipulation, the **injection hypothesis** can be refuted on review. Still, a syntax rule stating “shell invocation needs review” may be **technically accurate**. Do not assume every shell alert is a false positive.

### 13.3. CodeQL Dataflows Also Need Verification

A CodeQL query shows a request field can reach a sink. Reviewers should:

1. Verify the source is genuinely user- or untrusted-controlled.
2. Trace branches and sanitizers; never assume all flows are reachable.
3. Verify context-appropriate protection for SQL, shell, HTML, or paths.
4. Check whether authorization and feature flags grant the principal access.
5. Verify the build and rule/query versions match the commit.
6. When runtime behavior needs proof, use unit/integration fixtures or **authorized** DAST.

A DAST test failing to reproduce due to expired auth or WAF blocking does not make a CodeQL finding a false positive. Without runtime proof, retain **`NEEDS_REVIEW`/`INCONCLUSIVE`** per policy.

### 13.4. Auditable Suppression Request Workflow

~~~text
Reviewer requests suppression
  -> states rule, file/flow, source revision, evidence
  -> confirms reason: false positive or accepted risk
  -> security owner/approver reviews per policy
  -> restricts scope (code path or finding identity)
  -> sets expiry for time-bound exceptions
  -> records decision in backlog/canonical store
  -> tracks rule/code changes and re-reviews
~~~

Never scatter suppress comments across files merely to shrink alert counts. When false positives stem from missing framework models, improving rules/models beats repeating suppressions across dozens of lines.

### 13.5. When to Seek DAST Evidence?

Some SAST findings fit integration tests better than DAST:

- Is the SQL query safely parameterized?
- Does the DTO filter modifiable role/tenant fields?
- Does the service enforce ownership against fixtures?
- Does file handling constrain paths and extensions?

DAST fits when testing the **running application over its API**: responses, sessions, roles, tenants, HTTP methods, header configs, and runtime side effects. Still, do not demand broad active scans on every PR—those can be slow and intrusive.

## 14. Combining PR SAST with Properly Scoped Staging DAST

### 14.1. Two Complementary Evidence Columns

| SAST on PR | DAST or Integration Post-Deploy |
|---|---|
| New source from `@RequestParam` reaches dangerous sink | Do HTTP requests from test accounts reach that flow? |
| Controller lacks method-level auth annotation | Does a filter or service enforce authorization on the endpoint? |
| Unusual header/token handling code | How do cookies, redirects, and sessions actually behave? |
| Function with potential path traversal | Can fixtures escape the permitted directory? |
| Rule flagging sensitive data in logs | Do staging logs redact test data per policy? |
| Code showing signs of debug configuration | Are diagnostic routes exposed without authorization? |

SAST helps **select routes needing DAST**, while DAST assesses the real impact of a SAST hypothesis. Never claim one “verifies” the other unless code revision, environment, principal, route, and business preconditions match.

### 14.2. Staged Verification Workflow

~~~mermaid
flowchart TD
    A[PR SAST: candidate] --> B[Review code/taint/guard]
    B --> C{Runtime evidence needed?}
    C -->|No| D[Unit/integration assertions on code]
    C -->|Yes| E[Deploy PR revision test build to staging]
    E --> F[Verify test identity, scope, and fixtures]
    F --> G[Controlled ZAP/API DAST tests]
    G --> H[Response + side effect + owner/tenant proof]
    H --> I[Triage, fix, and regression test]
    D --> I
    I --> J[Rescan PR and check at release]
~~~

Never blindly enable ZAP active scan on endpoints that create, modify, or delete live data. For `POST`/`PATCH`/`DELETE`, use isolated integration tests, synthetic data, rollback, and authorized owners.

### 14.3. Coordination Example When a PR Adds a Report-View Route

New PR:

~~~java
@GetMapping("/api/reports/{id}")
ReportDto get(@PathVariable UUID id) {
    return reportService.load(id);
}
~~~

SAST flags that the method lacks `@PreAuthorize` while the service uses a request ID. That is a **review candidate**, not proof of missing auth if filters or services enforce checks elsewhere.

A safe integration/DAST plan:

~~~text
Fixture:
  RPT-A belongs to MEMBER_A (tenant T1), not shared with MEMBER_B.

Positive:
  MEMBER_A GET /api/reports/RPT-A => A's data returned properly.

Negative:
  MEMBER_B GET /api/reports/RPT-A => no A data leaked.

Checks:
  Identity of every request verified.
  Same host, deployment revision, method, and object fixture.
  Do not confuse 200 login/SPA shell with API response.
  Caches, gateways, and sharing policies inspected as needed.
~~~

If the negative case returns 403 from CSRF/WAF **before** reaching the object guard, it does not prove the backend fixed BOLA. Verifying the right defense layer requires valid requests and proper observability.

### 14.4. Separating PR Gates from Release Gates

A PR can pass SAST rules yet fail at runtime due to ingress/secret/environment configs absent from source. Therefore:

- **PR gate:** protects code changes and gives early feedback; does not assert production safety.
- **Staging/release gate:** combines config, runtime behavior, authorized DAST, and regression tests.
- **Production monitoring:** verifies deployed revisions, live alerts, and data protection; never run active attacks by default.

Fixing a SAST finding at commit `c100` **does not mean** production runs `c100`; track backports, release branches, and actual deployments.

### 14.5. Do Not Confuse Integration with Complete Coverage

A ZAP report lacking authenticated cases for `MEMBER_B` cannot prove BOLA is fixed. CodeQL reporting 0 findings when the database omits the core service cannot prove source is safe. Combining two flawed zero counts never produces assurance.

**Every report must declare** what was analyzed, what was skipped, tool/rule versions, deployment revision, and any `BLOCKED`/`INCONCLUSIVE` outcomes.

## 15. Measuring PR SAST Feedback Quality

### 15.1. Never Use Alert Counts as the Only Metric

A pipeline emitting 100 alerts on one PR slows code review without necessarily catching more real bugs than one emitting 10 high-quality alerts. Conversely, “0 alerts” can stem from a broken tool or unloaded ruleset.

Track at least four metric groups:

| Group | Metric | Meaning |
|---|---|---|
| **Scan health** | Rate of runs completing with valid scope and rulesets | Ensures alert signal trustworthiness |
| **Coverage** | Languages, modules, files, and security rule classes scanned | Reveals what went unanalyzed |
| **Feedback quality** | Findings at accurate locations/commits, actionable, reviewer-verified | Measures code-review experience |
| **Remediation outcomes** | Triage time, fix time, reopens, and exceptions | Measures whether alerts improve code |

### 15.2. Sample Metrics

~~~text
Scan-health completion rate =
  runs completed with sufficient scope per policy
  / total expected runs

Feedback placement accuracy =
  annotations verified by reviewers as accurate and relevant
  / annotations inspected by reviewers

False-positive rate among triaged findings =
  findings closed as FALSE_POSITIVE with evidence
  / findings reviewed with conclusive dispositions

Time to first valid feedback =
  timestamp first valid feedback published
  - timestamp PR revision received by system

Remediation lead time =
  timestamp fix verified
  - timestamp finding confirmed needing fix
~~~

**Denominator note:** If reviewers inspected only 20 of 50 source alerts, do not divide 8 false positives by 50 when reporting the reviewed FP rate. If 10 alerts are duplicates across two runs on the same commit, clarify whether you count **source alerts or canonical issues**.

### 15.3. Example of Reading a Report Correctly

Over one month, 80 PRs were scanned:

~~~text
Total PR revisions expected to scan:          100
Runs completed with sufficient scope:          92
Runs failed/truncated/missing modules:          8
Total source alerts from completed runs:      150
Issue candidates after identity review:       100
Triaged:                                       60
Confirmed security issues:                     28
False positive:                                20
Inconclusive:                                  12
Untriaged:                                     40
~~~

The valid-scope run completion rate is **92/100 = 92%**. Among the **60 triaged issues**, the false-positive rate is **20/60 ≈ 33.3%**, confirmed rate is **28/60 ≈ 46.7%**, and 20% are inconclusive. You cannot assume the 40 unreviewed issues share the same distribution without proper sampling.

**Never write “92% secure”**: 92% here is merely valid-scope run completion, not application safety. Dashboards must label units clearly.

### 15.4. Near-Diff Feedback Rate

To track near-diff visibility:

~~~text
Inline eligible findings =
  findings whose source location maps into the current diff

Inline feedback rate =
  eligible findings shown accurately near diff
  / total inline eligible findings

Off-diff relevant findings =
  findings with primary location off-diff yet tied to
  changed codeFlow, call graph, or policy
~~~

Never target “100% inline findings” because some findings have **off-diff primary locations** or are repo-level alerts lacking a single line. Aim for **feedback in the right place with accurate context**, not forcing everything onto newly added lines.

### 15.5. Quality vs Latency

Feedback targets should balance:

- **Fast checks** with lightweight rules for early comments.
- **Deeper checks** using CodeQL/longer builds when cross-file flows matter.
- Mechanisms marking results from superseded commits as stale.
- Clear timeouts, retries, and error reporting.
- Avoiding pointless rescans across superseded commits in active PRs.
- Refusing to drop critical rules merely to shave CI minutes.

A sound design runs Semgrep early and deep CodeQL in parallel or sequentially per resources, gating only once **required checks** actually pass. First-alert display need not coincide with the final policy gate.

### 15.6. Suppression and Reopening Effectiveness

When many findings under one rule get suppressed, check:

- Is the rule overly broad or mis-modeled for sources/sinks?
- Do legacy suppressions expire or reopen when code changes?
- Did a previously `FIXED_VERIFIED` finding return in a PR?
- Are real bugs being hidden behind false-positive labels?
- Are reviewers actually using rule docs and fix hints?

Track **regression rates** over fixed-issue cohorts in appropriate windows; do not count rule-update discoveries as regressions.

## 16. Hands-On Scenario: PR Adding a Search Endpoint

### 16.1. Hypothetical Lab Resources

The DevSecOps team owns **`reports-api`**, target branch `main` at commit `b100`, PR head at commit `f110`. All files and data are fixtures; no live repository scans or external API calls are required.

~~~text
Repository: example/reports-api
Target branch: main
Base commit: b100
Head commit: f110
Merge-base: b100
Language: Java / Spring
SAST: Semgrep rule pack r4; CodeQL query pack r4
Deployment: staging sandbox build f110-test
Accounts: MEMBER_A, MEMBER_B in tenant T1
Data: synthetic reports RPT-A, RPT-B
~~~

**Code at base:** A pre-existing helper in the repository file:

~~~java
// ReportRepository.java at base b100, hypothetical line 48.
public List<Report> findByUnsafeFilter(String filter) {
    String sql = "SELECT * FROM reports WHERE " + filter;
    return jdbcTemplate.query(sql, reportMapper);
}
~~~

**PR change:** Adds a new endpoint:

~~~diff
--- a/src/main/java/example/ReportController.java
+++ b/src/main/java/example/ReportController.java
@@ -18,0 +19,5 @@
+@GetMapping("/api/reports/search")
+public List<Report> search(@RequestParam String filter) {
+    return repository.findByUnsafeFilter(filter);
+}
+
~~~

Snippets are **intentionally insecure examples**: concatenating request fields into SQL queries risks injection. Never use this pattern in real applications.

### 16.2. Three Scan Result Sources

| ID | Source | Location/Flow | Result |
|---|---|---|---|
| S-1 | Semgrep pattern | `ReportRepository.java:48`, old code | SQL concatenation warning already present in base |
| C-1 | CodeQL dataflow | `Controller.java:20` → `Repository.java:48` | New request path reaches old sink per query |
| S-2 | Semgrep pattern | `ReportController.java:19` | Rule flags public route lacking auth annotation |

**Insufficient evidence to call S-2 BFLA:** `SecurityFilterChain` or the service may enforce authorization. For S-1, pattern matching alone does not prove user control in base; C-1 supplies a deeper hypothesis about the newly opened flow.

### 16.3. PR Update Scenario

The author updates the PR at `f111`:

~~~java
// Controller now maps input into a server-defined enum, using a safe builder.
@GetMapping("/api/reports/search")
List<Report> search(@RequestParam String sort) {
    SortKey safeKey = SortKey.fromExternalValue(sort);
    return reportService.searchWithAllowedSort(safeKey);
}
~~~

Assume `fromExternalValue` allows only a **fixed allowlist of values** and the service uses context-proper query binding/allowlisting. CodeQL no longer sees a path from request to SQL string construction. Still, inspect **builder/service implementation, alternate callers, and tests** before closing C-1 as fixed.

An enum-backed GET endpoint still needs authorization, tenant scoping, validation, and data protection. Never assume all bugs are resolved just because one CodeQL flow disappears.

### 16.4. Ruleset Change Scenario

Later, the team upgrades CodeQL query pack `r4` to `r5` and adds a rule on logging sensitive data. A finding appears in a file **unchanged** since `b100`. There is no basis to blame PR `f110`. Record **`FIRST_OBSERVED_AFTER_RULE_CHANGE`**, classify risk, and place into backlog if confirmed.

### 16.5. Tool Failure Scenario

Another CodeQL run on `f111` hits a build error and fails to extract `ReportRepository`. A SARIF file may still exist with few or no results. That is **`RUN_PARTIAL`/`FAIL_SCAN`**, not fixed SQL injection.

“Result disappeared” is meaningful only after verifying the code path was analyzed, the rule stayed active, and build/source revisions match.

### 16.6. Task A — Compare Diff with SAST Results

Based on `b100` and `f110`:

1. Is S-1 on changed PR lines? Should it count as PR-introduced?
2. How does C-1 relate directly to the PR? Does its primary location at `ReportRepository.java:48` off-diff make it irrelevant?
3. How would you present C-1: inline comment on controller, summary, or code scanning alert? What evidence is needed first?
4. If the tool scans only `ReportController.java`, can it detect the full source-to-sink flow? Why?
5. If `main` advances from `b100` to `b102` while the PR is stale, which steps must rerun?

**Required output:** A three-column table (`finding` / `relation-to-PR` / `feedback surface`) with at least one concrete justification per row.

### 16.7. Task B — Write PR Feedback

Write a concise comment for C-1 (under one screen) containing:

- Rule/producer and file/source location.
- Connection from controller request parameter to repository SQL sink.
- Candidate/needs-review state and conditions to confirm.
- Suggestion for parameter binding/allowlisting plus tests.
- Hypothetical internal link to the finding; no pasted payloads or secrets.

Also write a **PR summary** for S-1 as legacy backlog, clarifying it is not blamed on the PR directly.

### 16.8. Task C — Verify False Positives

In `f111` using `SortKey.fromExternalValue`, what must you verify before closing C-1? Check:

1. Does the mapper truly emit only trusted enum values?
2. Does the final query concatenate any raw input into SQL?
3. Do other call paths still invoke the old helper?
4. Is there a regression test sending an unallowlisted `sort` value?
5. Did CodeQL run with full scope/ruleset on exact commit `f111`?

Why is a single CodeQL run with zero results insufficient to declare the issue fixed?

### 16.9. Task D — Choose the Merge Gate

Given:

| Case | Details |
|---|---|
| G1 | C-1 triaged as confirmed; PR newly opens user input into SQL sink |
| G2 | S-1 is legacy owned backlog, behavior unchanged by PR |
| G3 | S-2 unreviewed, may be protected by `SecurityFilterChain` |
| G4 | Previously `FIXED_VERIFIED` BOLA bug reintroduced in PR, confirmed by test |
| G5 | CodeQL build failed while Semgrep succeeded |
| G6 | New finding suppressed under an expired accepted risk |

Assign `NEEDS_REVIEW`, `FAIL_SCAN`, `FAIL_SECURITY_GATE`, `BACKLOG_TRACKED`, or `BLOCKED_APPROVAL` under a **hypothetical policy**: confirmed new/high-impact regressions cannot merge; mandatory scanners must complete; exceptions must be unexpired.

### 16.10. Task E — Design a Safe Fork PR Workflow

Order the steps:

1. Check out PR on a runner without write secrets.
2. Run SAST and required builds in isolation.
3. Verify raw/SARIF scope and schema.
4. Post summaries/annotations via platform features or a trusted job.
5. Ensure privileged jobs never execute PR scripts or trust unvalidated raw artifacts.

Explain why **`pull_request_target` + fork head checkout + build with secrets** is a dangerous combination to avoid.

### 16.11. Task F — Managing Finding Identity Across Rebases

The PR renames `ReportRepository.java` to `SearchRepository.java`, inserts 20 lines at the top, and reruns Semgrep. The old finding shifts from line 48 to line 68. Explain how to use rule semantics, fingerprints/flows, baselines, and revisions to **avoid counting two issues**, and when manual review is required.

### 16.12. Task G — Measuring Pipeline Quality

In one month:

| Metric | Count |
|---|---:|
| Expected mandatory runs | 120 |
| Runs completed with sufficient scope | 111 |
| Source alerts | 90 |
| Issue candidates after dedup/correlation | 64 |
| Issue candidates reviewed | 40 |
| Confirmed | 19 |
| False positive | 13 |
| Inconclusive | 8 |
| Unreviewed | 24 |
| Inline annotations inspected by reviewers | 25 |
| Inline annotations accurately placed and diff-relevant | 22 |

Compute:

- Valid-scope run completion rate.
- False-positive rate among **reviewed issues**.
- Confirmed rate among **reviewed issues**.
- Accuracy of reviewer-inspected inline annotations.
- Why can you not say “90 source alerts = 90 vulnerabilities”?

### 16.13. Task H — Connecting to DAST

Suppose a reviewer wants to verify S-2 regarding report read access. Design:

- Positive GET case with `MEMBER_A` owning `RPT-A`.
- Negative GET case with `MEMBER_B` unauthorized for `RPT-A`.
- How to verify identity, object owner, tenant, and non-login/SPA-shell responses.
- How to record `BLOCKED` if unauthorized or fixtures are unavailable.
- How to link DAST evidence with the SAST finding **without erasing either tool's origin**.

Do not issue GET requests to real out-of-scope endpoints; describe the test using synthetic accounts and data in an approved environment.

### 16.14. Suggested Answers

**A — Diff analysis:** S-1 sits in legacy sink code and existed in the baseline, so it was not created by the PR. C-1 is clearly related because the PR's new `@RequestParam` source feeds the legacy sink; the flow still needs review. If the platform cannot annotate the original off-diff finding accurately, use a PR summary or code-scanning link without faking locations. Scanning only the controller misses the helper/sink; when base/head shifts, recompute diff and baseline.

**B — Example feedback:**

~~~text
SAST / NEEDS_REVIEW — CodeQL lab.java.sql-flow
PR adds @RequestParam filter in ReportController.java.
Query flow indicates values may reach SQL concatenation at
ReportRepository.java:48 (pre-existing sink, off-diff).
Verify source and binding. Prefer bound parameters and add tests
for untrusted values and tenant scoping.
Details: restricted-artifact://finding-C1
~~~

For S-1, the summary can note “pre-existing in base backlog; not directly introduced by PR, yet PR exposes a path to the sink and requires impact review”. This is **example feedback wording**, not runtime confirmation.

**C — False positive:** Inspect `SortKey` implementation, all call sites, final queries, and synthetic-data tests. If the PR removes the unsafe path and both full scan and tests pass, the fix is verified for that scope. Seeing “finding gone” when CodeQL missed a module, disabled a rule, or moved source/sink is insufficient.

**D — Gate:** G1 and G4 are **`FAIL_SECURITY_GATE`** under policy once confirmed. G2 is **`BACKLOG_TRACKED`**, though if release policy forbids severe legacy debt, a separate gate/exception applies. G3 is **`NEEDS_REVIEW`**; never auto-assume a definite flaw. G5 is **`FAIL_SCAN`**, unmasked by Semgrep passing. G6 is **`BLOCKED_APPROVAL`** due to the expired exception, requiring re-approval or a fix.

**E — Trust boundary:** PR read/scan jobs hold no secrets or write tokens; scans/builds run on isolated runners; artifacts pass schema/provenance validation and redaction; trusted publishers never check out or execute PR code. `pull_request_target` runs in a higher-privilege context where building an untrusted fork head can execute adversary code with secrets.

**F — Identity:** Match on rule semantics, source/sink, and code across file renames. Line 48→68 does not make it a new issue; review manually when flows diverge, rule packs change, fingerprints destabilize, or two distinct findings share a sink.

**G — Calculations:** Scan-health = **111/120 = 92.5%**; FP rate among reviewed = **13/40 = 32.5%**; confirmed = **19/40 = 47.5%**; inline placement accuracy = **22/25 = 88%**. Source alerts can contain duplicates and untriaged candidates, so 90 is not the count of confirmed vulnerabilities.

**H — DAST:** Two test accounts, identical route/object/revision, one positive owner case and one negative non-owner case; inspect status, `Content-Type`, body, redirects, sessions, and sharing rules. If fixtures/permissions are missing, record `BLOCKED`/`INCONCLUSIVE`; attach SAST codeflow and secret-redacted DAST request/response as two evidence references on one issue when triage confirms linkage.

### 16.15. Lab Completion Criteria

- Identified at least one finding **PR-related whose sink sits off-diff**.
- Distinguished pattern, `codeFlow`, and runtime proof.
- Wrote a comment or summary with location, evidence, remediation direction, and verification state.
- Implemented logic avoiding duplicate comments after rebase and never fabricating source locations.
- Separated `FAIL_SCAN` policy from `FAIL_SECURITY_GATE` and exceptions.
- Designed controls preventing untrusted fork PRs from accessing secrets.
- Computed ratios with valid denominators and never equated 0 alerts with safe.
- Created a safe DAST/integration verification case for SAST when needed.

## 17. Troubleshooting PR SAST Integration

### 17.1. “Semgrep Ran Yet the PR Has No Comments”

Check in order:

1. Does the SARIF/native file actually contain results? Did the tool use the right ruleset?
2. Do results have file paths, regions, and revisions matching the current PR?
3. Are locations inside the diff or only at off-diff sources/sinks?
4. Did the upload/comment job run, and does it have permissions under event/fork policy?
5. Does the code scanning platform support that result/location structure?
6. Was the finding hidden by suppressions, baseline filters, or deduplication?
7. Did comments belong to an older commit, become stale, or sit in a collapsed panel?

Never conclude “no findings” when SARIF holds results yet the PR UI shows no annotations. Provide a check summary or internal link so reviewers still see the signal.

### 17.2. “CodeQL Reports Zero Vulnerabilities After a Fix”

Verify:

- Database built on the exact revision and includes the affected Java/Spring module.
- Relevant queries remain enabled; query pack/version did not change.
- Build did not skip generated logic or fail silently.
- Source/sink renames did not cause identity matchers to lose track.
- Regression tests include proper negative/positive logic controls.
- Relevant deployment uses the commit with the fix if claiming released status.

If any key element is missing, keep **`FIX_PENDING_VERIFICATION`**. Never transition to `FIXED_VERIFIED` based on 0 results from an under-covered run.

### 17.3. “Comments Appear on the Wrong Line After Rebase”

Possible causes:

- Tool analyzed an old SHA while the publisher targeted a new head SHA.
- File URI no longer matches after a rename.
- Base line numbers confused with head line numbers.
- Shallow Git checkout failed to resolve merge-base.
- Source maps or generated code shifted line mappings.
- Converter altered source locations when generating SARIF.

**Fix:** Pin revision per run; recompute diffs from that exact source SHA; check source roots, renames, and artifact URIs; never post annotations at uncertain positions. When mapping fails, fall back to a summary linking the source finding instead of an inaccurate inline comment.

### 17.4. “Fork PRs Can Scan Yet Cannot Upload Results”

On many platforms, tokens for fork PR workflows have restricted permissions. That is a protective control. Never grant write access across the whole job or switch to a privileged event to run fork builds.

Options to evaluate per organization:

- Use built-in code scanning PR support with appropriate permissions.
- Emit controlled artifacts from unprivileged jobs and surface check summaries where possible.
- Use a separate trusted publisher that only reads/validates results and **never executes** PR code.
- If uploads are disallowed, record `BLOCKED_PUBLISH`/`NEEDS_REVIEW` rather than treating the scan as clean.

Never assume all repositories, plans, or CI products share identical upload, comment, or `security-events` permission rules.

### 17.5. “PR Blocked by 300 Legacy Alerts”

Investigate:

1. Was the base scan complete with the same ruleset and scope?
2. Do legacy alerts already have backlog issue IDs and owners?
3. Are any findings actually PR-introduced or newly made reachable?
4. Did a previously verified fix regress?
5. Does release policy require fixing high-severity backlog even if unrelated to the PR?

Adjust policies, baselines, and triage to **separate new bugs from legacy debt** instead of deleting all alerts. When a confirmed issue breaches thresholds, release gates still need owner/approver review even as legacy backlog.

### 17.6. “Workflow Is Green Because Script Ignored Scanner Exit Code”

Some scripts accidentally swallow errors or invoke scanners without inspecting individual exit statuses:

~~~text
Scanner process failed
Output file missing
Parser skipped
Report says 0 results
Status check says success
~~~

**Never do this.** Separate scanner errors, ingestion errors, and finding policy. If the SARIF file is missing, empty, or unvalidated, report `FAIL_SCAN`/`FAIL_INGEST`, never `PASS_SECURITY`.

### 17.7. “One Rule Suddenly Emits Many New Alerts”

Check changelogs/ruleset versions and changes to:

- Rule IDs, messages, sanitizer/source/sink models.
- New language scope or dependencies.
- Path include/exclude rules.
- New scanner engine features.
- Altered baseline/fingerprint algorithms.

These new alerts may be **newly surfaced legacy debt**. Prioritize review by impact rather than blaming the current PR or disabling the rule unconditionally due to volume.

### 17.8. “Finding Disappeared Yet Bug Appeared in Staging”

Cross-check:

| Item to Verify | Question |
|---|---|
| Code scan | Did it run on the right commit and all modules? |
| Ruleset | Are prior queries/rules still active? |
| Build | Which artifact and code paths does the live service actually use? |
| Deployment | Is staging running the new commit or a pre-fix build? |
| Gateway | Do rewrites/caches/policies make behavior differ from source? |
| Fixtures | Did DAST use right roles/tenants/objects and expected policy? |
| Correlation | Do SAST and DAST findings share a root cause or merely the same bug class? |

Never mark `FALSE_POSITIVE` solely because SAST stopped alerting. It may be a **SAST coverage gap**, **deployment mismatch**, **runtime config bug**, or **real regression**. Keep both evidence streams and investigate until resolved.

## 18. Pre-Enablement Checklist for PR SAST in a Repository

### Scope, Revision, and Baseline

- [ ] Repository, languages, and frameworks inventoried.
- [ ] PR triggers properly configured across required update events.
- [ ] Confirmed whether scanning head commit, synthetic merge commit, or other ref.
- [ ] SHA, target branch, merge-base, and source root recorded in scan manifest.
- [ ] Sufficient Git history fetched for platform diff calculation.
- [ ] File renames, line shifts, deletions, and cross-file flows handled accurately.
- [ ] Scans do not restrict to diff lines when rules need cross-file context.
- [ ] Baseline uses compatible rules/scope/versions, or is flagged incomparable.
- [ ] Not every first-observed finding is blamed on the PR.

### Semgrep, CodeQL, and Output Formats

- [ ] Tool/ruleset/query-pack versions pinned, checked, and recorded.
- [ ] Expected languages, modules, and security configs covered.
- [ ] Fixture rule verifies scanner actually runs and loads rules.
- [ ] CodeQL database/build covers required source; build errors not hidden.
- [ ] Source/rule/location/`codeFlows` preserved per exporter support.
- [ ] SARIF or raw reports checked for syntax, schema, and consumer compatibility.
- [ ] SARIF notification levels never auto-converted into verified severity.
- [ ] No fabricated code locations or flow paths attached to findings.

### PR Feedback and Triage

- [ ] Every alert includes rule, location, rationale, and clear next steps.
- [ ] Inline comments used only when locations map validly and meaningfully to the diff.
- [ ] Off-diff findings impacted by the PR still surface via summary/links.
- [ ] PR updates do not spam duplicate comments across runs.
- [ ] Reviewers know how to distinguish backlog, new candidates, and reintroduced bugs.
- [ ] False-positive request flow requires evidence and owner.
- [ ] Suppressions or accepted risks are scoped and time-bounded for review.
- [ ] Regression tests added for remediated bugs.

### CI Security and Permissions

- [ ] Fork PRs run with minimal token permissions and zero sensitive secrets.
- [ ] PR build and dependency install steps treated as **untrusted code execution**.
- [ ] Never check out/run fork heads inside privileged `pull_request_target` jobs.
- [ ] Trusted publishers never execute PR artifacts or scripts.
- [ ] Changes to rules and security workflows require trusted review.
- [ ] Untrusted caches never feed data/scripts to privileged runners.
- [ ] Artifacts redact secrets and restrict viewers and retention.

### Merge Gates, DAST, and Metrics

- [ ] Scan health failures never report 0 findings or `PASS_SECURITY`.
- [ ] Security policy gates define priorities, owners, and exception workflows.
- [ ] Legacy backlog has dedicated owners/SLAs rather than hiding in PR UIs.
- [ ] Reintroduced `FIXED_VERIFIED` findings trigger evidence-backed reviews.
- [ ] DAST/integration tests run strictly in scope with synthetic data and test accounts.
- [ ] Blocked/inconclusive cases recorded explicitly, never treated as PASS.
- [ ] Dashboards separate source alerts, canonical issues, confirmed, and unreviewed items.
- [ ] Ratios use valid denominators and include coverage context.
- [ ] Results bind to commit/deployment revisions rather than declaring product-wide safety from one PR.

## Summary

**Running SAST in pull requests and giving feedback near changed lines** brings security directly into daily development workflows. Yet the core technique is not merely slicing a diff and running a scanner. **Semgrep and CodeQL need enough context to detect risky constructs and dataflows**, while diffs, baselines, and source locations determine **which findings relate to the PR and how to present them accurately**.

A PR can open a new attack path to an old sink; a refactored file can make a legacy finding look new; a broken scanner can return zero results; and a CodeQL finding anchored off-diff may still demand action from the PR author. Pipelines must separate **detection, identity/baseline matching, display surface, and policy gates**, protect runners from untrusted code, and preserve tool evidence faithfully.

Within the **DEVSECOPS_SAST_DAST** module, PR feedback starts a longer lifecycle: triage, code fixes, regression tests, SAST verification and—when needed—authorized **DAST/OWASP ZAP** in permitted environments, followed by deployment tracking. A PR SAST system proves its value when it helps reviewers understand **what is suspected, why this change matters, how to verify or fix it, and how certain the evidence is**, rather than flooding PRs with comments or stamping “safe” onto an alert-free scan.

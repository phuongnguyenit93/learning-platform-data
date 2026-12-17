# SAST Runs Successfully but Skips a Critical Portion of Code

## Scenario Objectives and Context

A CI/CD pipeline reports **Security scan: SUCCESS**; the SAST dashboard shows no high-severity alerts. The development team assumes the release branch has been thoroughly checked. Two days later, an authorized staging API test discovers that a reporting endpoint unsafely concatenates input into an SQL query. Upon review, the AppSec team finds that **the file containing that code had never been included in the scope of any required SAST scan**.

This is a case of **lost analysis coverage (coverage gap)**, distinct from a scanner reading a piece of code yet **lacking a rule capable of detecting the flaw (detection gap)**. Both can produce **0 findings**, but their diagnosis, remediation, and Quality Gate decisions differ.

This lesson belongs to the **Real-World Scenarios** chapter of the **DEVSECOPS_SAST_DAST** module. Learners apply the distinction between **SAST** and **DAST**, read and verify vulnerabilities with **Semgrep, CodeQL, and OWASP ZAP**, and integrate coverage quality checks into **CI/CD**. All company names, repo paths, numbers, APIs, accounts, and events below are **synthetic training scenarios**, not reports of a real incident.

After this lesson, you will be able to:

- Explain why **exit code 0**, a green job, and **0 alerts** do not prove critical code was analyzed.
- Distinguish **file inventory**, **files selected**, **files parsed/extracted**, **rules executed**, and **security findings**.
- Trace gaps caused by **working directory**, CLI targets, include/exclude filters, **.semgrepignore**, **.gitignore**, rule paths, PR diff mode, missing languages, or **CodeQL build/extraction**.
- Understand the limits of **Java/Kotlin build-mode none**, manual/autobuild, and multiple modules in a monorepo.
- Verify an **HTTP input → SQL sink** path without dangerous exploitation.
- Create a scanner-independent **expected-coverage manifest** and compare each run against that commitment.
- Assess impact, restore analysis, triage **newly detected** legacy findings, run regression tests, and design a **fail-safe Quality Gate**.
- Coordinate SAST and DAST: ZAP assists runtime behavioral verification on staging but cannot compensate for unanalyzed source code.

## 1. Short Story: The Project Team Thought They Were Protected

Suppose an organization has a monorepo named **Northstar Orders** with four components authorized for evaluation in a simulated environment:

| Component | Technology | Role | Code Priority |
| --- | --- | --- | --- |
| **services/orders-api** | Java/Spring | Ordering API, state confirmation | Critical |
| **services/reports-api** | Java/Spring/JDBC | Export reports by filter/sort | **Critical, contains SQL sink** |
| **services/identity-core** | Kotlin | Role checks and session claims | **Critical, near trust boundary** |
| **apps/admin-console** | TypeScript | UI calling reporting APIs | Important for input/client behavior |

During a release week, the team only modified **orders-api**, so a developer configured SAST for that directory to speed up runs. Later, the pipeline was given the generic name **SAST for monorepo** and made a required check. Nobody updated the checklist when **reports-api** and **identity-core** were added to deployment scope.

Three months later, a change in **reports-api** introduced the **sortBy** parameter into the reporting endpoint. The SAST job remained green. A QA engineer running an authorized staging test noticed the API behaved unusually on an invalid column name and filed a ticket with AppSec. Root-cause verification led to **a bigger question**: *which files were actually scanned during that green run?*

### Flow Diagram

~~~mermaid
flowchart LR
    A["Monorepo: 4 components"] --> B["CI trigger"]
    B --> C["Semgrep scan target: orders-api"]
    B --> D["CodeQL manual build: orders-api"]
    C --> E["Results: 0 blocking findings"]
    D --> E
    A --> F["reports-api: query builder"]
    F --> G["Not in selected/extracted sources"]
    G --> H["Staging DAST review finds suspicious behavior"]
    E --> I["CI dashboard: GREEN"]
    H --> J["Investigation: INCOMPLETE_SAST_COVERAGE"]
    I --> J
~~~

**Key takeaway:** a green dashboard only confirms that **the steps defined in the pipeline** met their own criteria. It does not automatically confirm **the scope definition is complete**.

## 2. Repository Map and Required Scope

Before investigating, the AppSec team creates an **inventory independent of scanner configuration**:

~~~text
northstar-orders/                    # Synthetic monorepo
  services/
    orders-api/
      src/main/java/com/example/orders/
        OrderController.java
        OrderService.java
        ...
      build.gradle
    reports-api/
      src/main/java/com/example/reports/
        ReportController.java
        ReportQueryService.java       # Contains SQL sink to evaluate
        ...
      build.gradle
    identity-core/
      src/main/kotlin/com/example/identity/
        PermissionPolicy.kt
        SessionClaims.kt
        ...
      build.gradle
  apps/
    admin-console/
      src/
        report-client.ts
        ...
      package.json
  security/
    semgrep-policy.yml
    coverage-contract.yml            # Proposed, absent at time of incident
  .semgrepignore
  .github/workflows/security.yml
~~~

In this scenario, **136 source files belong to required scope**, counted and classified by reviewers as follows:

| Component | Required Source Files in Example | Must Be Analyzed By |
| --- | ---: | --- |
| orders-api | 80 Java | Java SAST |
| reports-api | 28 Java | Java SAST |
| identity-core | 16 Kotlin | Kotlin SAST with appropriate build/extractor |
| admin-console | 12 TypeScript | TypeScript SAST |
| **Total** | **136** | Proper analysis per language and profile |

These figures are **calculation fixtures**, not real tool statistics. **Required source files** do not necessarily equal every file tracked by Git: generated code, vendor dependencies, and test-only fixtures may have separate policies. Exceptions must be **listed, approved, and justified** rather than silently excluded by folder name.

### "Ran the Tool" and "Scanned the Right Things" Are Two Independent Properties

~~~text
Required scope inventory:    4 / 4 components
CI intended requirement:     4 / 4 analyzed
CI job configured scope:     1 / 4 components
Scanner execution:          SUCCESS in configured scope
Security coverage verdict:  INCOMPLETE
~~~

In a multi-tool setup, **never sum Semgrep and CodeQL file counts** to calculate coverage: the same Java file may be read by both. Count **unique expected units per inventory**, then check **which tools/profiles analyzed them**.

## 3. Incident Timeline: What Happened?

| Milestone | Simulated Event | Remaining Trace |
| --- | --- | --- |
| **T−60 days** | Required SAST job initially targeted only orders-api | Hardcoded target directory in script |
| **T−21 days** | reports-api given new reporting responsibilities | Service inventory changed, scan config unchanged |
| **T−1 day** | PR modified sortBy in ReportQueryService | Source diff touched critical code outside orders-api |
| **T0** | CI ran Semgrep + CodeQL; both processes returned success | Logs and SARIF/JSON with low finding count |
| **T+1 day** | Branch considered eligible for release | Quality Gate relied on job status/alerts |
| **T+2 days** | QA tested authorized staging, saw error on unusual sortBy | Redacted HTTP observation |
| **T+2 hours investigation** | AppSec compared expected source with actual scanner target | reports-api was not scanned |
| **T+3 days** | Team fixed coverage and code, reran both SAST/DAST | Full evidence + regression tests |

**T0, T+...** are relative sequence markers, not real timestamps. Distinguish **discovery date**, **date root cause entered source**, **scanner run date**, and **release decision date**.

### Avoid Misattributing Blame

A developer can reasonably trust a required check. The technical root cause here is that **the security coverage contract was not updated alongside architecture**, combined with a gate checking only **tool return status**. Corrective actions must be assigned across **service owner, AppSec, and CI/platform owner**, rather than merely telling developers to rerun a command.

## 4. False "Success" Signals in the Pipeline

This is **illustrative** output, not a log captured from a machine:

~~~text
Job: sast-security
  checkout              OK
  semgrep scan           exit=0
  codeql analyze         exit=0
  SARIF upload           accepted
  blocking findings      0
  pipeline conclusion    success

Security reviewer question:
  Required modules?      UNKNOWN
  Files selected?        UNKNOWN
  Parser/extraction gaps? UNKNOWN
  Kotlin processed?      UNKNOWN
  TypeScript processed?  UNKNOWN
~~~

Each **OK** line speaks only to a single step; the **UNKNOWN** section reveals the gate's blind spot.

| UI Signal | Can Prove | **Does Not Prove** |
| --- | --- | --- |
| Job **success** | Script did not fail per exit policy | Every critical module was selected |
| JSON/SARIF exists | An artifact was written | Artifact covers all code and rules |
| **0 blocking findings** | No finding classified as blocking in output | Source has no vulnerabilities |
| Tool reports "scan complete" | Completed for current target/profile | Target/profile covers deployment |
| PR diff scan reports nothing | No new issues within diff scope | Existing code received a full scan |
| Build succeeded | Build command finished | CodeQL observed every module and language |
| SARIF upload succeeded | Platform accepted report | Report contains all required analyses |

**Semgrep scan** and **Semgrep ci** can differ in how they set exit status on findings and organizational policies; CodeQL has distinct database/extraction, analysis, and upload phases. Gates must therefore read **exit reasons** and **execution evidence**, not just a green flag.

## 5. Risky Code Snippet in reports-api

In the synthetic source:

~~~java
package com.example.reports;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ReportController {
    private final JdbcTemplate jdbc;

    public ReportController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // DELIBERATELY FLAWED, FOR SOURCE-TO-SINK LEARNING ONLY, DO NOT DEPLOY.
    @GetMapping("/api/reports")
    public List<String> reports(@RequestParam String sortBy) {
        String sql = "SELECT report_name FROM synthetic_reports ORDER BY " + sortBy;
        return jdbc.query(sql, (rs, rowNum) -> rs.getString("report_name"));
    }
}
~~~

**sortBy** comes from the HTTP request and is concatenated directly into **SQL text** at the **ORDER BY** clause. This is an **unsafe SQL construction** pattern. Testers can spot it via code review, Semgrep pattern/taint rules, or CodeQL queries when supported and **when the file is actually analyzed**.

There is no need—and it is unsafe—to send destructive payloads or access unauthorized data to understand the root cause. A **non-existent** column name on synthetic data can test error handling in staging, though **a syntax error alone does not prove a specific exploit type**. Weakness conclusions rely on **source-to-sink evidence and context**.

### A Semantically Correct Fix

For column names in `ORDER BY`, **JDBC bind parameters are for values, not SQL identifiers**. Fix it using an **allowlist map** instead of trying to bind the column name:

~~~java
private static final Map<String, String> ALLOWED_SORT_COLUMNS =
    Map.of(
        "name", "report_name",
        "created", "created_at");

@GetMapping("/api/reports")
public List<String> reports(@RequestParam String sortBy) {
    String column = ALLOWED_SORT_COLUMNS.get(sortBy);
    if (column == null) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Unsupported sort field");
    }
    String sql = "SELECT report_name FROM synthetic_reports ORDER BY " + column;
    return jdbc.query(sql, (rs, rowNum) -> rs.getString("report_name"));
}
~~~

Add imports for **java.util.Map**, **org.springframework.http.HttpStatus**, and **org.springframework.web.server.ResponseStatusException** at the top of the file, along with proper authorization controls and request limits. The only values that can enter SQL after validation are **server-owned constant identifiers**, never arbitrary client strings. In a real API, also enforce **report read permissions and tenant isolation**; the fix above addresses only the root cause of **sortBy injection**.

## 6. Why Did SAST Miss It in This Scenario?

In this simulated incident, the miss was **not** because the scanner analyzed the controller and judged it safe. Both SAST jobs had **narrow scope boundaries**:

1. **Semgrep** received only **services/orders-api** as its target.
2. **CodeQL** used a **manual Java build** compiling only **orders-api** source before analysis.
3. **TypeScript** had no enabled job/language, and **Kotlin** was absent from the observed build.
4. The gate inspected only **exit status and findings**, without a **required-module inventory**.

This created a **pipeline blind spot**. You cannot conclude "Semgrep/CodeQL missed a vulnerability after reading the code" without first proving **the code was in the analyzed files or database**.

~~~mermaid
flowchart TD
    A["Expected module inventory"] --> B{"Module included in scan target?"}
    B -->|No| C["COVERAGE GAP: not targeted"]
    B -->|Yes| D{"File parsed / compiled / extracted?"}
    D -->|No| E["COVERAGE GAP: analysis incomplete"]
    D -->|Yes| F{"Relevant rule/query executed?"}
    F -->|No| G["RULE COVERAGE GAP"]
    F -->|Yes| H{"Finding reported?"}
    H -->|Yes| I["Triage evidence / possible TP or FP"]
    H -->|No| J["Detection gap possible; review known cases"]
~~~

**The same "no alert" statement can lead to very different conclusions.** Ordering the checks properly keeps the team from running extra DAST payloads when the real issue is that Semgrep/CodeQL never saw the file.

## 7. Semgrep Evidence — Target Was Only One Directory

At the time of the incident, the script invoked:

~~~bash
# Illustrates the cause, NOT a complete monorepo scan command.
cd services/orders-api
semgrep scan --config ../../security/semgrep-policy.yml --json .
~~~

The dot refers to the **current working directory**, meaning Semgrep selected **orders-api**, not reports-api. The job could succeed because files inside that target were processed cleanly.

**A job named "Full monorepo SAST" does not determine scope.** You must check CLI targets, working directory, config, ignore rules, and actual file statistics.

### A Misleading CI Configuration

~~~yaml
# Illustrative step snippet, not a complete workflow.
- name: Full monorepo SAST
  working-directory: services/orders-api
  run: semgrep scan --config ../../security/semgrep-policy.yml --json .
~~~

A broader command from the repo root after reviewer approval:

~~~bash
# Guidance command only, not executed on any source.
semgrep scan \
  --config ./security/semgrep-policy.yml \
  --verbose \
  ./services ./apps
~~~

**Note:** a broader root target does not automatically guarantee completeness. **Language support, excludes, parser failures, file-size limits, and rule-specific paths** can still omit required code. Check logs from the actual CLI version and reconcile against the required inventory.

## 8. Semgrep Can Still Skip Files Even With the Right Target Root

Common causes:

- **.semgrepignore** added to skip large folders inadvertently excludes business code.
- **.gitignore** and Git tracking mechanics affect target selection.
- **--include / --exclude** flags or rule **paths.include / paths.exclude**.
- Global/project ignores from Semgrep AppSec Platform if used by the organization.
- Java rules do not apply to Kotlin or TypeScript; the scanner lacks matching rules.
- Files exceed size limits or fail to parse; rules output no alerts on those files.
- PR mode shows only new diff findings, **not full evidence for legacy code**.

Example of a misconfigured pattern:

~~~gitignore
# Hypothetical .semgrepignore: first line violates the coverage contract.
services/reports-api/
build/
dist/
~~~

If reports-api contains an SQL sink requiring protection, ignoring **the entire directory** is a scope gap. Do not blindly delete ignore lines: understand why they exist, separate generated/third-party code from team-owned source, then **review scope and rerun**.

### "File Not Scanned" Differs from "Finding Ignored"

Semgrep distinguishes **path exclusion** (file never passed to the engine) from **suppression/triage** such as **nosemgrep** (finding may be generated and marked ignored). For `.gitignore`, documentation also notes that Git-tracked files may not be excluded in the same way as untracked files. **Never assume a path was excluded merely because a pattern exists; verify target-selection diagnostics.**

### Verification Procedure

1. List expected source files independently of the tool.
2. Inspect **working-directory, CLI targets, ignore files, platform policies, and per-rule paths**.
3. Use **--verbose/--debug** per pinned version to inspect file selection.
4. Distinguish **selected, parsed, skipped, unsupported**, and their reasons.
5. Run an approved scoped profile and compare before/after changes.
6. Accept exclusions only with an **owner, justification, and review expiry**.

References: [Semgrep — Ignore files, folders, and code](https://semgrep.dev/docs/ignoring-files-folders-code) and [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference).

## 9. CodeQL Evidence — Manual Build Included Only orders-api

In the same hypothetical workflow:

~~~yaml
# Snippet for investigation, not a complete job.
- uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: manual

- name: Build observed by CodeQL
  run: ./gradlew --no-daemon :services:orders-api:classes

- uses: github/codeql-action/analyze@v4
~~~

In **manual build mode**, compiled-language analysis depends on **the source compiled while CodeQL observes the build**. A command building only orders-api can leave **reports-api and identity-core** out of the database if the build does not trigger their compilation.

**Do not infer CodeQL scope reliably from a Gradle task name alone**: the dependency graph might compile additional modules. Reconcile **actual build logs, extraction diagnostics, source archive, and reports**; if evidence is missing, mark UNKNOWN rather than asserting analysis occurred.

### Inventory-Aligned Fix Configuration

~~~bash
# Illustrative syntax; applies only if subprojects/tasks exist.
./gradlew --no-daemon \
  :services:orders-api:classes \
  :services:reports-api:classes \
  :services:identity-core:classes
~~~

On a real repository, pick tasks equivalent to a **production build**, ensuring generated sources/annotation processors, Kotlin/JDK toolchains, and dependencies are processed. Build caching can prevent CodeQL from observing compilation if a task is treated as up-to-date; consult the documentation for your version and check extraction evidence.

### Why Exit 0 Is Insufficient

~~~text
CodeQL process completed         YES
DB can answer queries            YES
Required files in database       NOT CHECKED
Reports Java analyzed            UNKNOWN
Identity Kotlin analyzed         UNKNOWN
Overall verdict                  INCOMPLETE_EVIDENCE
~~~

The team must verify the database actually contains **the source requiring protection**. A file that was never extracted cannot produce findings from any CodeQL query, no matter how good the rule is.

## 10. Java/Kotlin Variant — build-mode none and Missing Source

Current CodeQL documentation distinguishes build modes **none, autobuild, and manual**. For Java, **none** is supported but can be less accurate if dependencies or generated sources are missing. For **Kotlin**, using **none** **will not analyze Kotlin**; CodeQL may emit a warning when Kotlin files are detected.

| Component | none | Appropriate autobuild/manual |
| --- | --- | --- |
| Java from source | Supported, with limitations | Can improve accuracy with an actual build |
| Kotlin source | **Not analyzed** | Requires corresponding build |
| TypeScript | Not part of java-kotlin DB | Use **javascript-typescript** language analysis |

Example configuration change needing review:

~~~yaml
# Do not use if the coverage contract requires Kotlin.
- uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: none
~~~

If an organization switches to `none` to cut runtime, it must **prove Java coverage and Kotlin requirements** before accepting it. Do not silence warnings just for clean logs. Conversely, if a project is Java-only and the inventory allows `none`, there is no reason to treat `none` as an automatic error.

Sources: [GitHub — Build options for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages), [CodeQL scanned fewer lines than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected), and [Kotlin in no-build mode](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/kotlin-detected-in-no-build).

## 11. Another Variant — TypeScript Lacks an Analysis Profile

A workflow declaring **languages: java-kotlin** does not automatically run **TypeScript queries** for admin-console. A Semgrep rule configured with **languages: [java]** likewise cannot detect TypeScript sinks.

~~~yaml
# Internal coverage contract, not native CodeQL config.
required_languages: [java, kotlin, typescript]
observed_codeql_profiles: [java-kotlin]
missing_or_unproven:
  - "javascript-typescript profile"
  - "Kotlin extraction completion"
status: "INCOMPLETE_LANGUAGE_COVERAGE"
~~~

If the team has another approved TypeScript SAST tool meeting policy requirements, it can supply that coverage. Record **tool name, ruleset, paths, result, and evidence**; every tool need not scan every file, but **every required component must have corresponding verification**.

## 12. Investigating Across Five Layers Instead of Just Counting Alerts

Ask questions in order:

| Layer | Question | Required Evidence |
| --- | --- | --- |
| **1. Expected inventory** | Which files/modules/languages **must** be protected? | Source list from service owner and AppSec |
| **2. Selected targets** | Which directories did CLI/CI actually select? | Working directory, args, include/exclude, ignore diagnostics |
| **3. Parsed/extracted** | Which files did the parser/CodeQL DB process? | Verbose logs, source archive, build/extractor warnings |
| **4. Rule coverage** | Did appropriate rules/queries run on those files/contexts? | Rule pack, query suite, language support, test fixtures |
| **5. Observations** | Are there findings and are they credible? | Raw JSON/SARIF, locations, root cause, triage |

**Never treat the list of paths appearing in SARIF as the list of all scanned files.** SARIF primarily describes **reported results**, not every analyzed file. Valid clean files may not appear in `results`; proving coverage requires logs and extraction evidence.

### Scanner-Independent Inventory

In the example repo, an investigator might reference:

~~~bash
# Command for learners in the synthetic Git repository.
# Inventories tracked source only; does NOT prove scanning occurred.
git ls-files -- \
  "services/orders-api/src/main/java/*.java" \
  "services/reports-api/src/main/java/*.java"

# For nested packages, list tracked files and classify
# using the appropriate repo/tool inventory rules rather than relying on the glob above.
git ls-files -- services/ apps/
~~~

**git ls-files** lists Git-tracked files and does not cover generated/untracked sources needing analysis. Beyond source inventory, also reconcile **deployment artifacts**, build/deploy modules, generated files, and policy-managed exceptions.

### Creating a Manifest File Instead of a Bare Count List

~~~yaml
# security/coverage-contract.yml — HYPOTHETICAL INTERNAL SCHEMA.
coverage_contract:
  version: "example-1"
  owner: "platform-appsec"
  scope:
    - component: "orders-api"
      path: "services/orders-api/src/main/java"
      language: "java"
      profiles: ["semgrep-java", "codeql-java-kotlin"]
    - component: "reports-api"
      path: "services/reports-api/src/main/java"
      language: "java"
      profiles: ["semgrep-java", "codeql-java-kotlin"]
    - component: "identity-core"
      path: "services/identity-core/src/main/kotlin"
      language: "kotlin"
      profiles: ["approved-kotlin-sast"]
    - component: "admin-console"
      path: "apps/admin-console/src"
      language: "typescript"
      profiles: ["approved-typescript-sast"]
  excluded_paths:
    - path: "node_modules"
      reason: "third-party dependencies assessed in SCA lane"
      approval: "documented-example-approval"
  on_missing_required_component: "BLOCK"
~~~

This is **not a native Semgrep/CodeQL schema**, and the **approval** value is not a real authorization. The team must write an independent **evaluator** comparing the manifest against scanner execution evidence; creating this YAML **does not make CI block by itself**. Policy must also define **rule classes, versions, required result statuses, and coverage thresholds**.

## 13. Measuring Coverage on Incident Data

With an inventory of **136 files** and independent verification that **80 files in orders-api** were actually processed by at least one suitable SAST profile:

\[
\text{Verified required-file coverage}=\frac{80}{136}\approx58{,}8\%
\]

\[
\text{Required-component coverage}=\frac{1}{4}=25\%
\]

These ratios differ because their denominators differ; **neither ratio equals the probability that code is secure**. If only configured targets are known without extraction logs, label it a **configured-target estimate**, not **verified analyzed coverage**.

### Why Not Sum Results Across Two Tools?

Suppose Semgrep and CodeQL both cleanly processed the 80 Java files in orders-api. Total file/tool observations equal 160, yet **unique analyzed source files remain 80**. Compute the **union** of verified files, never double-counting one source unit.

### Multi-Dimensional Counting to Avoid Hiding Critical Modules

| Metric | Example | Why It Matters |
| --- | --- | --- |
| Overall required-file coverage | 80/136 | System-wide view |
| Critical module presence | reports-api = missing | Few files yet contains SQL sink |
| Language coverage | Kotlin = missing | Parser/build mode may be unsuitable |
| Rule-family coverage | Java injection query = unknown | Target presence does not guarantee right rules |
| Provenance coverage | Scanned right commit/deploy? | Avoids stale reports |
| Error coverage | Files skipped/parse errors | Zero findings can stem from errors |

**A 90% file threshold** will not protect a project if **the missing 10% handles permissions and sensitive data**. Require **100% coverage for critical components per contract**, while using file ratios to catch drift. Files unanalyzable for technical reasons must have **documented gaps, owners, and compensating reviews**, never silent removal from the denominator.

## 14. Classifying Root Cause: Coverage Gap or Detection Gap?

| Situation | Correct Classification | Action |
| --- | --- | --- |
| reports-api omitted from CLI target | **Target-selection gap** | Fix target/root, rerun |
| reports-api dropped by .semgrepignore | **Exclusion gap** | Review and fix ignores, verify selected |
| Java file selected but parser fails | **Parse/analysis gap** | Fix parser/config, rerun |
| CodeQL DB missing reports-api due to build task | **Extraction/build gap** | Adjust build, inspect DB source archive |
| Kotlin using none | **Build-mode/language gap** | Switch to proper build mode |
| File in DB yet query suite lacks injection rule | **Rule coverage gap** | Add appropriate query/model |
| File and rule match yet known flaw missed | **Detection regression/gap** | Query test, taint model, manual review |
| Finding generated but suppressed | **Triage/policy visibility issue** | Audit suppression/approval |
| PR hides alerts on old code | **Reporting/reference-mode difference** | Scheduled full scan, check branch/run context |

**The team must verify status at each layer.** From "the scanner didn't alert," you cannot jump straight to "the rule is broken"; in this incident, **the code never reached the scanner**.

## 15. Immediate Response Runbook When a Green Scan Misses Code

The first action is **restoring status honesty**, not blindly running more scanners against production.

1. **Record the run ID and source revision** of the green scan. Preserve original logs and artifacts.
2. Classify the required check as **INCOMPLETE_SAST_COVERAGE**; do not leave the result as "0 findings."
3. Identify **exact omitted modules/languages/paths** and their sensitivity.
4. Notify **service owner, AppSec, and CI/platform owner**, along with impact on releases relying on that report.
5. Per release policy, **BLOCK or move to authorized REVIEW_REQUIRED** for releases lacking required coverage.
6. Verify **CI scan target, ruleset, CodeQL build, query suite, and tool statuses**.
7. Fix one technical cause at a time; rerun on the **same commit** to confirm scope restoration.
8. Triage findings surfaced by the expanded scan, separating **newly detected in old code** from defects introduced by a new PR.
9. Test code/patches and run tests on the fix branch; when DAST is needed, run only on **approved staging**.
10. Issue a **re-baseline record + coverage acceptance** rather than silently editing R0.

### Honest Status Record

~~~yaml
# Hypothetical internal incident status, NOT a native scanner format.
security_assessment:
  run_id: "demo-ci-0142"
  source_revision: "example-commit-C1"
  scanner_execution: "completed-for-configured-target"
  blocking_findings_from_run: 0
  required_components: 4
  verified_components: 1
  overall_status: "INCOMPLETE_SAST_COVERAGE"
  affected_components:
    - "reports-api"
    - "identity-core"
    - "admin-console"
  release_decision: "HOLD_PENDING_AUTHORIZED_REVIEW"
  next_action: "Expand analysis, verify extraction and triage gaps"
~~~

**Numbers and identities above are synthetic.** The set of sources seen by the scanner must come from evidence, not configured directory names. For high-impact issues, follow organizational incident/security response policies; no single release decision fits every organization.

## 16. Root-Cause Investigation Using "5 Whys"

| Question | Illustrative Answer |
| --- | --- |
| Why did no alert appear? | Semgrep/CodeQL did not analyze reports-api |
| Why was reports-api not analyzed? | The scan/build script targeted only orders-api |
| Why did the script keep the old scope? | It was copied from a service template and not updated when adding modules |
| Why did review miss it? | PR checks looked only at job status/alerts, lacking an expected-source inventory |
| Why didn't governance enforce updates? | Service onboarding/change management wasn't tied to a security coverage contract |

**Proximate technical root cause:** target/build configuration omitted modules. **Systemic root cause:** service onboarding did not require updating the SAST contract, and no gate verified coverage.

### Treating Symptoms vs. Treating Root Causes

| Symptom Fix | Root-Cause Fix |
| --- | --- |
| Manually run Semgrep on reports-api alone | Add reports-api to official inventory and gate |
| Manually build a one-off CodeQL DB | Fix build/analysis profile and verify every run |
| File a ticket for developer to fix SQL | Tie scanner coverage to onboarding and change reviews |
| Silence warnings to turn CI green | Make missing coverage fail-safe |
| Note "known issue" in a wiki | Assign owner, evidence, SLA, and automated regression checks |

An incident can involve multiple simultaneous causes, such as **wrong working directory**, **Kotlin no-build**, and **excessive `.semgrepignore`**. Never force every gap onto a single cause.

## 17. Role of DAST/ZAP in This Story

An authorized QA engineer tests the staging API with a valid request:

~~~http
GET /api/reports?sortBy=name HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
Accept: application/json
~~~

The endpoint returns synthetic report data matching the contract. When QA tries an **invalid field name** to check validation:

~~~http
GET /api/reports?sortBy=unknown_test_column HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
Accept: application/json
~~~

In the intentionally flawed version lacking an allowlist, the backend builds SQL with a non-existent identifier and throws an error. A 4xx/5xx response **does not prove SQL injection was exploited**; QA pairs it with **source review** to see HTTP `sortBy` directly entering SQL syntax.

### What Does ZAP Contribute?

- **Proxy/History:** requests/responses were sent against **the right deployment and right principal**.
- **Passive analysis:** potential HTTP message security observations depending on rules.
- **Targeted manual tests:** comparing valid vs. invalid inputs against the API contract.
- **Authorization matrix:** if reports have tenant ownership, test across different principals/fixtures.
- **Retest:** prove the patch returns 400 for non-allowlisted values on approved staging.

**ZAP cannot tell that reports-api was missing from Semgrep targets or the CodeQL database.** A DAST run does not replace SAST coverage verification. Likewise, 0 ZAP alerts do not refute a code-level SQL construction risk.

### Safety Limits

Use only **staging/mocks approved by the service owner**, synthetic reports, low request rates, and benign test cases. Never send payloads extracting other tables, corrupting data, bypassing auth, or scanning out-of-scope apps. With ZAP API/Full Scan, **active requests can cause side effects** and require separate review of scope, max requests, rate, HTTP methods, and cleanup.

## 18. Tracing Back from DAST Evidence to Source Root Cause

~~~mermaid
sequenceDiagram
    participant QA as Authorized QA
    participant ZAP as ZAP Proxy
    participant API as Staging reports-api
    participant DB as Synthetic DB
    QA->>ZAP: GET /api/reports?sortBy=name
    ZAP->>API: Authenticated request
    API->>DB: SELECT ... ORDER BY report_name
    DB-->>API: Synthetic rows
    API-->>ZAP: 200 + expected JSON
    QA->>ZAP: GET /api/reports?sortBy=unknown_test_column
    ZAP->>API: Benign invalid sort value
    API->>DB: Unsafe ORDER BY construction
    DB-->>API: SQL/validation failure
    API-->>ZAP: Error response (implementation-dependent)
~~~

**The arrows above depict a simulated scenario, not observed trace evidence.** Some apps handle errors and return different statuses; therefore always capture **actual requests/responses, source SHA, deployment digest, and API contract** during verification. Never draw a sequence diagram from assumptions and present it as observed logs.

### Comparing Against SAST

| Question | SAST Evidence | DAST Evidence |
| --- | --- | --- |
| Does HTTP input enter SQL syntax? | Traces/source review can pinpoint it | DAST only observes behavior and errors |
| Is the endpoint callable at runtime? | Cannot prove runtime deployment | Valid baseline on the right staging target |
| Did the scanner inspect this file? | CLI target, parser/DB/source archive | Cannot answer this |
| Is real data leaking? | Static finding alone is insufficient | Requires separate evidence, not inferred from 5xx |
| Does the fix preserve functionality? | Source diff/rule retest | Functional + negative input tests |

Reading **both types of evidence** prevents confusing a parsing/coverage gap with a confirmed exploit.

## 19. Verifying the Code Fix Instead of Watching Only the Scanner

For the reporting endpoint, the test suite should cover:

| Case | sortBy | Expected Post-Fix Contract | What It Proves |
| --- | --- | --- | --- |
| **P1** | name | 200 with sorted synthetic data | Allows an allowlisted value |
| **P2** | created | 200, valid order | Functionality still works |
| **N1** | unknown_test_column | 400 per contract, no arbitrary identifier sent to SQL | Rejects non-allowlisted input |
| **N2** | empty string | 400 or safe default per contract | Clear validation/default behavior |
| **N3** | case-variant sort name | Deterministic result per policy | Does not silently accept unapproved values |
| **A1** | name under unauthorized user | 401/403, no report leaked | Auth/authz independent of SQL safety |

**No single status code verifies all conditions.** Observe **body, principal, source revision, server-side SQL selection/guard logic, and side effects**. For APIs with **tenant isolation**, add ownership tests—never assume an allowlist fixes authorization.

### Pseudocode Contract Test Example

~~~text
given:
  staging deployment = fixed revision C2
  test user = qa-analyst with report-read permission
  fixture DB = synthetic_reports_v2

assert GET /api/reports?sortBy=name:
  status == 200
  response contains only authorized synthetic records

assert GET /api/reports?sortBy=unknown_test_column:
  status == 400
  response does not include raw SQL or stack traces

assert unprivileged user GET /api/reports?sortBy=name:
  status == 403 (or documented equivalent)
  no protected data in body
~~~

This is a **test specification**, not execution output. Learners implement it via JUnit/MockMvc or an approved test harness; never mark tests PASS without running them.

### Post-Fix, SAST Must Prove Two Separate Things

1. **Coverage restored:** `ReportController.java` now appears in actual Semgrep targets and CodeQL extraction.
2. **Condition remediated:** user-supplied `sortBy` no longer constructs SQL syntax, backed by regression tests and appropriately targeted rulesets.

If the source is fully analyzed and the query stays silent, it could reflect **detection capability** or that the code was fixed. Compare **vulnerable vs. fixed fixtures** under the same rule/query profile rather than reading an empty report alone.

## 20. Canaries and Golden Fixtures: Proving Rules Run Without Exaggerating

A set of **positive/negative fixtures** detects disabled rules or engine drift:

- **Positive:** synthetic source reproducing the exact SQL concatenation pattern the rule promises to catch.
- **Negative:** query parameter binding or identifier allowlist like the fix.
- **Context:** wrapper/taint propagation if policy requires support.
- **Regression:** retest on the same scanner version/ruleset and after every upgrade.

### Separate "Coverage Sentinel" from "Vulnerability Fixture"

Some organizations place a **coverage marker** in test-only source to confirm a file in a module was seen by the parser. Yet a marker **does not prove every method, rule, or source-to-sink path in the module was analyzed**.

Example:

~~~text
Expected:
  reports-api/ReportController.java included
  java parser/extractor processed it
  injection rule family enabled

Supporting checks:
  source inventory / scanner logs / CodeQL source archive
  test-only positive rule fixture triggers a known finding
  test-only negative fixture does not trigger

NOT sufficient:
  canary matched once => "100% SAST coverage"
~~~

**Never deploy exploitable payloads into production as a canary.** Place known-positive security fixtures inside a **controlled test/lab repository**, ensure they are never published/deployed, and enforce policies excluding them from production runtime. A benign rule marker can confirm parser selection, but never equate it with detection sensitivity.

## 21. New Baseline After Restoring Coverage: Name Findings Accurately

Suppose after a fuller scan on the **same commit C1**, Semgrep/CodeQL generates 6 observations in reports-api. They are **new to the output**, but that does not mean all 6 were newly introduced by developers:

~~~text
R0: commit C1, scan profile S0 (orders-api only)
    Reports module analyzed = NO
    Report-related findings = UNKNOWN, not 0

R1: commit C1, scan profile S1 (includes reports-api)
    Reports module analyzed = YES
    New raw observations    = 6

AppSec triage (hypothetical example):
    Confirmed root causes  = 2
    False positives        = 1
    Needs information      = 3
~~~

### Accurate Labeling

- **NEWLY_DETECTED_AFTER_COVERAGE_RESTORATION:** finding likely pre-existed but was previously invisible to the tool.
- **NEWLY_INTRODUCED:** only when evidence shows a specific source change introduced the root cause across comparable scanner/scope runs.
- **PERSISTENT:** same root cause already in the backlog and still present.
- **VERIFIED_FIXED:** backed by source diff, tests, and retest under comparable scope.
- **NOT_COMPARABLE:** before/after analyses differ in target, ruleset, or source context.

For report consumers, **R0 had no data on reports-api**. Therefore never use a "0 → 6 vulnerabilities" chart to claim risk suddenly spiked on scan day; that day merely **restored visibility**.

### Accountability After Restoration

High-impact true positives must still be **prioritized by impact**, even when labeled "newly detected" rather than "newly introduced." Never use "old bug" as an excuse for indefinite risk acceptance or bulk suppression.

## 22. Minimum Conditions for a Fail-Safe SAST Quality Gate

The Quality Gate should split into **two independent phases**:

1. **Validity/completeness gate:** were the right code, languages, rule profiles, sources, and versions scanned?
2. **Findings/risk gate:** given valid observations, what do severity, exploitability, triage, and exception policies decide?

~~~mermaid
flowchart TD
    A["CI SAST run"] --> B{"Correct commit, tool versions, reports?"}
    B -->|No| X["INCOMPLETE / BLOCK"]
    B -->|Yes| C{"Required paths, languages, modules processed?"}
    C -->|No| X
    C -->|Yes| D{"Rule/query families ran without parser errors?"}
    D -->|No| X
    D -->|Yes| E["Triage findings + exceptions"]
    E --> F{"Blocking risk per policy?"}
    F -->|Yes| G["BLOCK / authorized review"]
    F -->|No| H["PASS within documented scope"]
~~~

### Evaluator Pseudocode

~~~text
function assess(run, requiredScope, securityPolicy):
    if not run.sourceRevisionMatchesCheckedOutCommit:
        return INCOMPLETE
    if not run.scannerCompleted or not run.reportReadable:
        return INCOMPLETE
    for requirement in requiredScope:
        if not run.hasVerifiedAnalysis(requirement):
            return INCOMPLETE
        if not run.hasExpectedRuleProfile(requirement):
            return INCOMPLETE
    if run.hasParserOrBuildFailuresAffectingRequiredScope:
        return INCOMPLETE
    if securityPolicy.hasBlockingFindings(run.reviewedFindings):
        return BLOCK
    if run.hasUnresolvedCriticalObservations:
        return REVIEW_REQUIRED_OR_BLOCK_BY_POLICY
    return PASS_IN_SCOPED_CONTEXT
~~~

This is **pseudocode**, not an off-the-shelf library. Teams must supply tested, structured **proof of analysis**, not a boolean hardcoded to `TRUE` by a script. Depending on risk level, **REVIEW_REQUIRED** may need to be a blocking CI state.

## 23. Improved CI/CD Example — Explicit Scope and Build Declarations

No single workflow fits every monorepo. Below is a **GitHub Actions skeleton** illustrating the idea: verify source inventory, scan the right source, verify DB/coverage, and only then apply policy.

~~~yaml
# ACADEMIC EXAMPLE: requires real scripts and matching settings/secrets.
name: monorepo-sast-coverage

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read
  security-events: write

jobs:
  verify-and-scan:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Verify required components and source revision
        run: ./ci/security/check-required-sources.sh

      - name: Semgrep full-profile scan on approved source roots
        run: ./ci/security/run-semgrep-full.sh

      - uses: github/codeql-action/init@v4
        with:
          languages: java-kotlin
          build-mode: manual

      - name: Compile all required Java and Kotlin modules
        run: |
          ./gradlew --no-daemon \
            :services:orders-api:classes \
            :services:reports-api:classes \
            :services:identity-core:classes

      - uses: github/codeql-action/analyze@v4

      - name: Validate source coverage, tool statuses and gate
        if: always()
        run: ./ci/security/verify-sast-completeness-and-gate.sh
~~~

**This is not a production-ready workflow.** The three referenced scripts **are not provided** and must be written and tested by the team. Gradle tasks, JDK, CodeQL integration, permissions, and repository settings must be verified against reality. If TypeScript is in scope, add a **dedicated TypeScript profile/language analysis** and verify its report/coverage; the job above **does not yet cover all four components**.

### Adjustments Needed Before Production Deployment

- Pin actions and scanner/tool images by **reviewed commit SHA/digest**, avoiding long-term reliance on floating tags.
- Grant **security-events** permission only where upload is needed; restrict permissions on untrusted PRs.
- Ensure PR build scripts **receive no production secrets** or privileged network credentials.
- Use **separate jobs** if report/coverage verification must run even when one scanner fails.
- For large codebases, consider fast PR profiles + scheduled full scans, yet **never replace full coverage requirements with PR diffs alone**.
- Define handling for failures, timeouts, canceled jobs, and missing reports.
- Verify **files and modules actually analyzed**, not just task names in YAML.

### Caveat on `if: always()`

An **`if: always()`** step helps record status when a previous step fails, but **is not guaranteed to run if the runner is killed, canceled, or times out**. External gates must recognize **missing reports** and never default to PASS. For high-assurance CI, configure coverage verification as an **independent required check** over valid artifacts.

## 24. CodeQL Database Source Archives and Extracted File Mismatches

GitHub documentation addresses **fewer lines scanned than expected**: for compiled languages, **autobuild/manual** only sees sources compiled during analysis. One verification method is inspecting the **database source archive**.

In certain GitHub CodeQL Action configurations, debug mode can be enabled:

~~~yaml
# Debug snippet per CodeQL docs; use only when authorized.
- name: Initialize CodeQL
  uses: github/codeql-action/init@v4
  with:
    debug: true
    languages: java-kotlin
    build-mode: manual
~~~

When debug is enabled, artifacts may include a source archive such as **src.zip**. Reviewers can compare the **actual source archive** against expected paths to spot unextracted modules. Because **source archives contain internal and potentially sensitive code**, handle them under strict access-control and retention policies. Never upload raw archives to public issues or share with unauthorized parties.

### Do Not Just Skim Filenames

| Check | Question |
| --- | --- |
| Presence | Is `ReportQueryService.java` inside the database archive? |
| Build | Did the `reports-api` module compile during the tracing window? |
| Variants | Was production code built, or only a unit-test stub? |
| Language | Did Kotlin/Java sources use the right mode and dependencies? |
| Rule execution | Did the injection query suite run? |
| Revision | Does the archived source belong to the commit being gated? |

If the file is in the archive yet the model catches no flaw, it is **not automatically a file-level coverage gap**; inspect extraction quality and **rule detection**. Conversely, a SARIF listing findings only in orders-api is insufficient to claim reports-api was not analyzed.

Source: [GitHub — CodeQL scanned fewer lines than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected).

## 25. Tracking SAST Coverage Drift After Remediation

If the team fixes the target only once, a new service added sprints later can again go unscanned. Establish a **drift detection loop** tied to architectural changes:

~~~mermaid
flowchart LR
    A["Repo/service inventory changes"] --> B["Coverage contract update"]
    B --> C["CI resolves required source units"]
    C --> D["Scanner runs + extraction evidence"]
    D --> E{"Required coverage matches?"}
    E -->|No| F["BLOCK + owner ticket"]
    E -->|Yes| G["Finding/risk policy"]
    G --> H["PR/release result with provenance"]
~~~

### Operational Metrics to Track

| Metric | Purpose | Pitfall |
| --- | --- | --- |
| Required modules vs. verified modules | Catch newly added unregistered modules | Modules vary widely in size |
| Required languages vs. configured analyzers | Catch missing Kotlin/TS profiles | "Language listed" does not guarantee extracted |
| Skipped/parse-error files | Detect silent coverage erosion | Log formats vary across tool versions |
| CodeQL DB source coverage | Verify build/extraction | DB archive does not replace rule execution checks |
| Semgrep targets/skips | Catch wrong ignores/root | Findings JSON does not list every file |
| Scan duration | Monitor resources/cost | Never optimize by dropping security code |
| Confirmed TPs per root cause | Prioritize remediation | Raw alert count is not TP count |
| Quality Gate completeness status | Prevent fail-open | Required statuses must be tamper-resistant |

A **sudden drop in alerts** after refactoring or config edits should trigger a **coverage investigation** before declaring risk reduced. Conversely, an alert spike after expanding scope may reflect **newly detected old weaknesses** needing triage, rather than assuming "developers just wrote new bugs."

## 26. Managing Accepted Risks and Exceptions During Coverage Gaps

A **false positive** is an alert that does not represent a real risk given the rule and context. An **accepted risk** is a real issue accepted by an authorized party with defined scope and expiry. A **suppressed finding** is a conditional hiding of a result via tool/policy.

**Never create an accepted-risk record to mask an entire unanalyzed module.** Without **scanner data**, you do not know what findings exist. That is a **coverage exception**, requiring its own workflow, short expiry, and compensating review if permitted by the organization.

### Example of a Responsible Decision

~~~yaml
# Illustrative internal record, not a real risk acceptance.
coverage_exception:
  id: "coverage-demo-007"
  affected_module: "identity-core"
  condition: "CodeQL Kotlin extraction unavailable during migration"
  impact: "Authorization-related code not analyzed in required lane"
  owner: "identity-service-owner"
  security_reviewer: "appsec-reviewer"
  decision: "MANUAL_REVIEW_REQUIRED"
  compensating_checks:
    - "Focused code review on changed trust boundaries"
    - "Approved authorization regression tests"
  expiry: "set-a-real-short-expiry-if-approved"
  next_action: "Restore Kotlin SAST extraction and verify source coverage"
~~~

**An exception does not turn coverage into COMPLETE.** Reports must still read **INCOMPLETE_WITH_AUTHORIZED_EXCEPTION** or equivalent, and the decision must never treat unseen flaws as false positives.

## 27. Final Evidence Record After Remediation

To document source and tool state clearly, the team creates a new **run manifest** rather than overwriting the old job's result:

~~~yaml
# ILLUSTRATIVE INTERNAL REPORT SCHEMA, not native tool output.
sast_run:
  run_id: "demo-ci-0170"
  service: "northstar-orders"
  source_revision: "C2-example-fixed-commit"
  target_branch: "main"

  expected:
    required_components: 4
    required_source_files_in_example: 136
    required_languages: ["java", "kotlin", "typescript"]

  tools:
    semgrep:
      version: "pinned-version-recorded-by-ci"
      ruleset_digest: "approved-ruleset-hash"
      working_directory: "repository-root"
      target_roots: ["services", "apps"]
      execution_status: "completed"
      target_selection_evidence: "restricted://demo-ci-0170/semgrep-targets"
    codeql_java_kotlin:
      version: "pinned-codeql-version"
      mode: "manual"
      extraction_status: "completed"
      covered_modules:
        - "orders-api"
        - "reports-api"
        - "identity-core"
      database_evidence: "restricted://demo-ci-0170/db-archive"
    typescript_profile:
      tool: "approved-sast-tool"
      execution_status: "completed"
      evidence: "restricted://demo-ci-0170/typescript"

  results:
    verified_required_components: 4
    observed_findings: "record-actual-number"
    unresolved_review_items: "record-actual-number"
    confirmed_fixes: "record-actual-fix-evidence"
    scanner_errors_affecting_scope: false

  decision:
    coverage: "PASS_IN_DEFINED_SCOPE"
    findings_gate: "EVALUATE_SEPARATELY"
    owner: "appsec-release-reviewer"
~~~

All versions, counts, and statuses in this sample **illustrate recording structure**, not evidence that scanners ran. Claiming 4/4 in reality requires verified artifacts for **all four components**. If source inventory changed between C1 and C2, update the **denominator** to match actual source/deploy scope.

### Why Keep Two Run IDs?

| Run | Status | Reason to Retain |
| --- | --- | --- |
| **R0 = demo-ci-0142** | Scanner processes SUCCESS, overall coverage INCOMPLETE | Audits the original misconfiguration |
| **R1 = demo-ci-0170** | Re-evaluation after remediation | Proves coverage restoration + fix |

Do not edit R0's artifact to read "PASS 4/4"; that destroys the audit trail showing the pipeline once had a blind spot. R1 must reference **why and how** scope was restored.

## 28. What If Files Were Scanned Yet Still Produce No Alerts?

This is a separate branch of investigation—do not confuse it with the primary incident.

### Suppose

- `reports-api` now **appears in the CodeQL source archive** and Semgrep selected files.
- Parser/extractor succeeded.
- SQL-related query suites actually ran.
- The `sortBy` SQL concatenation snippet still exists.
- Neither tool reports a finding.

Do not report "coverage is sufficient so no bugs remain." Inspect the **rule contract and model**:

1. Does the Semgrep rule detect **SQL identifier concatenation in `ORDER BY`** or only values in `WHERE`?
2. Is **`@RequestParam`** recognized as a source by the taint model?
3. Is **`JdbcTemplate.query`** modeled as an SQL execution sink?
4. Does string concatenation occur **through a wrapper/helper** the engine version cannot track?
5. Is there an allowlist validation/sanitization the tool misses or misinterprets?
6. Are rule path exclusions, suppressions, or severity filters hiding visibility?
7. Does an **equivalent positive fixture** trigger the rule?
8. Is this a **known false negative** needing a custom query, manual review, or another tool?

### Two-Dimensional Matrix

| Source in Actual Analysis? | Relevant Rule/Model Capable? | Conclusion |
| --- | --- | --- |
| No | Any | **Coverage gap** |
| Yes | No | **Detection capability gap** |
| Yes | Yes, unreported | **Potential false negative**, investigate |
| Yes | Yes, reported | Triage TP/FP, impact, and fix |
| Unverified | Unverified | **UNKNOWN**, do not declare PASS |

**No alerts** is a tool observation. Concluding "no vulnerability condition exists in scope" requires proportional **rule/model coverage, test oracles, and human review**. For business authorization logic like BOLA, a DAST role/object matrix is often needed rather than expecting a generic SAST rule to catch everything.

## 29. Lab Exercise 1 — Finding Skipped Scope in a CI Command

### Prompt

A monorepo has directories:

~~~text
services/orders-api/src/main/java/
services/reports-api/src/main/java/
services/identity-core/src/main/kotlin/
apps/admin-console/src/
~~~

Semgrep job:

~~~yaml
- name: Security scan
  working-directory: services/orders-api
  run: semgrep scan --config ../../security/semgrep-policy.yml --json .
~~~

Questions:

1. What is the actual target of the dot `.`?
2. Can you infer the job scanned `reports-api` and `identity-core`?
3. After switching to scanning from the root, name at least three reasons `reports-api` could still go unanalyzed.
4. If the JSON output does not list `ReportController.java`, does that prove it was not scanned?
5. If the scanner exits 0 yet `reports-api` was not selected, what should the overall verdict be?

### Answers

**1.** **services/orders-api**, because the working directory is set to that folder.

**2.** No. There is only evidence targeting `orders-api`; other modules must be verified via logs and config.

**3.** **.semgrepignore/.gitignore**, CLI `--exclude`/rule paths, rule language support/parse errors, or other targeting limits.

**4.** No. JSON findings may list **only files with findings**; clean files can still have been scanned.

**5.** **INCOMPLETE_SAST_COVERAGE**; do not mark the whole monorepo clean. Preserve existing findings and file a scope-fix ticket with an owner.

## 30. Lab Exercise 2 — Green CodeQL Run While Kotlin Is Skipped

### Prompt

An application uses Java and Kotlin. Workflow:

~~~yaml
- uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: none
- uses: github/codeql-action/analyze@v4
~~~

CodeQL reports job **success**, and the repo has **16 critical Kotlin files** in `identity-core`.

### Questions

1. Does a green job prove the 16 Kotlin files were analyzed?
2. What limitation does Kotlin have with CodeQL `build-mode: none`?
3. If switching to `manual`, what additional evidence is needed?
4. Do passing Java unit tests guarantee Kotlin was extracted?
5. When `identity-core` is missing, can 0 Kotlin findings count as "no issue"?

### Answers

**1.** No. The job completed within its configured profile.

**2.** **Kotlin is not analyzed in `build-mode: none`** per CodeQL documentation; it requires **autobuild/manual** with an appropriate build.

**3.** Build logs/extractor diagnostics, source archive/database evidence containing **identity-core Kotlin**, correct query suite, commit/revision, and scan completion.

**4.** No. Passing Java tests do not prove the Kotlin compiler/extractor ran inside CodeQL's tracing window.

**5.** No. Record **INCOMPLETE_KOTLIN_COVERAGE** and resolve it before applying a findings gate to Kotlin scope.

## 31. Lab Exercise 3 — Calculating Coverage and Evaluating the Quality Gate

### Prompt

Synthetic service inventory:

~~~text
Required modules:
  orders-api        80 files
  reports-api       28 files
  identity-core     16 files
  admin-console     12 files

Verified actual SAST analysis:
  orders-api        80 files
  reports-api        0 files
  identity-core      0 files
  admin-console      0 files

Tool exit codes: 0
Blocking findings: 0
~~~

### Questions

1. Compute **verified required-file coverage**.
2. Compute **required-component coverage**.
3. If both CodeQL and Semgrep scan the 80 `orders-api` files, can you report 160/136?
4. Suppose release policy mandates SAST on `reports-api` and `identity-core`; what is the proper CI outcome?
5. Why does 58.8% not mean 41.2% of vulnerabilities were missed?
6. Can a ZAP `200 OK` test on `reports-api` confirm CodeQL analyzed `reports-api`?

### Answers

**1.** `80/(80+28+16+12) =` **80/136 ≈ 58.8%**.

**2.** 1/4 verified components **= 25%**.

**3.** No. One file scanned by two tools remains **one source unit**; do not double-count.

**4.** **INCOMPLETE_SAST_COVERAGE** and **BLOCK/REVIEW_REQUIRED per policy**, not an overall PASS.

**5.** **File coverage** measures neither vulnerability probability nor detector recall. A small module can hold high-risk code; a scanned file can still hold undetected paths/rules.

**6.** No. ZAP observes **runtime HTTP**, providing no evidence of **CodeQL extraction**. Use CodeQL build/DB diagnostics or source archives.

## 32. Lab Exercise 4 — Distinguishing New Findings from New Vulnerabilities

### Prompt

After fixing scanner configuration, the team stays on the **same commit C1** and runs:

~~~text
R0: source C1, scan orders-api only
    reports-api coverage = missing
    reports-api findings = unknown

R1: source C1, scan all required modules
    new raw findings in reports-api = 6

Reviewed outcome:
    2 confirmed root causes
    1 false positive
    3 needs information
~~~

Questions:

1. Can you assert developers just introduced 6 new vulnerabilities?
2. Can "false positive rate = 1/6" be called scanner precision?
3. How should the two verified root causes be handled?
4. What status should the three unclear findings receive?
5. Should R0 be updated to "0 findings on reports-api" to keep tables consistent?

### Answers

**1.** No. Source C1 did not change; only **analysis scope was restored**. These outputs are **newly detected** or unclassified.

**2.** No. There are **3 unknowns**, and precision requires reviewed TP/FP over a meaningful sample; raw counts measure neither recall nor the entire scanner.

**3.** Triage severity/impact/exposure, assign owners and SLAs, fix root causes, add tests, and retest under the same scanner/scope.

**4.** **NEEDS_INFORMATION** with owner, evidence gaps, and review deadline; never default to false positive.

**5.** No. Keep R0 immutable and marked **reports-api not analyzed**. That differs from **scanned with no findings reported**.

## 33. Lab Exercise 5 — When Is DAST Needed vs. Fixing SAST?

### Prompt

A QA engineer sends two requests to in-scope staging:

~~~http
GET /api/reports?sortBy=name HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
~~~

~~~http
GET /api/reports?sortBy=unknown_test_column HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
~~~

The second request returns a database-related error. The SAST team makes two claims:

> "ZAP saw an SQL error, so SQL injection has been successfully exploited."

> "CodeQL didn't find a vulnerability, so we don't need to fix the source."

### Questions

1. Where are those two claims wrong?
2. What evidence confirms the **SQL construction risk** in this example?
3. Why is binding an **`ORDER BY` column name** with a placeholder not a direct fix?
4. After fixing with an allowlist, which positive/negative checks are needed?
5. If SAST reports 0 findings because `reports-api` is still missing from target scope, may you close the issue?

### Answers

**1.** An HTTP 5xx/SQL error does not prove an exploit; CodeQL staying silent in an unverified scope is not proof of safe code.

**2.** HTTP **`sortBy`** is concatenated into SQL text in source; code review shows data becomes SQL syntax.

**3.** JDBC bind parameters represent **data values**, not SQL **identifier grammar**. Use a **key → server-owned constant column name** allowlist.

**4.** `sortBy=name/created` preserves functionality; `unknown_test_column` is rejected with 400; unauthorized principals receive 401/403; synthetic data respects tenant isolation and leaks no raw SQL.

**5.** No. Both fix the source/tests and verify the scanner actually analyzes the file and runs the rule/query; the coverage gap remains an independent blocker.

## 34. Common Operational Mistakes

| Misconception / Practice | Consequence | Correct Practice |
| --- | --- | --- |
| "Green CI means everything was scanned" | New modules lack coverage | Required-source inventory + completion gate |
| Naming job "full scan" with narrow `working-directory` | Scans one submodule | Check CLI target and effective working directory |
| Treating **0 alerts** as 0 vulnerabilities | False assurance | Separate run validity, coverage, and findings |
| Using SARIF path count as total scanned files | Omits clean files | Use target/parser/extraction evidence |
| Ignoring `.semgrepignore` because root target is right | Source still excluded | Inspect effective ignores and skip reasons |
| Assuming `.gitignore` always excludes tracked files | Misjudged scope | Check CLI version semantics/diagnostics |
| Checking CLI `--include`, forgetting rule paths | Rules do not apply to files | Review ruleset and path filters |
| Semgrep running only Java rules on TypeScript | TS code lacks proper detection | Pin rule/language coverage |
| "CodeQL build succeeded" = full repo covered | Manual build may compile one module | Check DB source archive/build logs |
| Java CodeQL `build-mode: none` for Kotlin | Kotlin omitted from analysis | Choose appropriate autobuild/manual |
| Running CodeQL `java-kotlin`, assuming TS scanned | Missing language profile | Add `javascript-typescript` or approved tool |
| Build completes from cache without checking extractor | Missing source compilation | Check extraction evidence, clean/full build |
| Treating PR diff-only as deep full scan | Legacy code unassessed periodically | PR gate + verified full scan |
| Counting 80 Semgrep + 80 CodeQL = 160 unique files | Inflated coverage | Union of unique source units |
| File percentage only, no critical component gates | Misses small sensitive modules | Mandatory coverage for trust boundaries |
| Deleting R0 report after fixing CI | Lost audit trail | Immutable R0 + new validated R1 |
| Treating 6 new outputs as 6 bugs from new PR | Misassigned cause | Newly detected vs. newly introduced |
| Suppressing new findings as "old bugs" | Real risk ignored | Triage, owner, risk SLA |
| Accepting risk for an entire unscanned module | Hides unknown risks | Dedicated time-bound coverage exception |
| Using ZAP 0 alerts to dismiss SQL source weakness | Confusing DAST with SAST | Code evidence + scoped DAST validation |
| Using HTTP 500 as exploit proof | Overstated conclusion | Verify source/root cause with benign tests |
| Disabling auth so ZAP reaches private APIs | Unrepresentative environment | Test identities and verified sessions |
| Running active ZAP on production "to be sure" | Data/system impact | Isolated staging, scope, and budgets |
| DAST testing multiple users with one ADMIN token | Fails to test USER permissions | Principal/ownership matrix |
| CI script missing artifact defaults `findings=[]` | Serious fail-open | `INCOMPLETE` on invalid report |
| Enabling `--verbose` and publishing logs with secrets | Data/path exposure | Redaction, RBAC, retention |
| Upgrading scanner and comparing finding counts only | Diffs from rule/model/scope | Same-source dual-run, semantic mapping |

### Questions to Ask When Alert Counts Drop Sharply

1. Did source revision or deployment change?
2. Did scanner, ruleset, query suite, or profile change?
3. Did analyzed modules, languages, or file counts drop?
4. Were there exclusions, parser failures, build/cache changes, or timeouts?
5. Are results filtered to PR/new-code rather than full scan?
6. Were new unreviewed suppressions or accepted risks added?
7. For DAST, are auth, fixtures, routes, and state still valid?

**Never celebrate a drop in alerts as a security win** until you prove all analysis layers remain equivalent or stronger.

## 35. SAST Coverage Restoration Acceptance Checklist

**Scoping**

- [ ] Source inventory confirmed by service owner, not copied solely from scan config.
- [ ] Required components, languages, critical paths, and exclusions defined.
- [ ] Each component has an owner, profile/rule family, and status policy.
- [ ] Source revision, branch, and deploy/release target confirmed.
- [ ] Required generated/untracked sources handled per policy.

**Semgrep**

- [ ] Scan root/working directory verified, never confusing `.` with repo root.
- [ ] Config, version, and ruleset pinned or digest-recorded.
- [ ] `.semgrepignore`/`.gitignore`, CLI include/exclude, and rule paths reviewed.
- [ ] Skipped/parsed/target diagnostics inspected on the exact CLI version.
- [ ] Java/TypeScript rules present in the right profile with test fixtures.
- [ ] JSON findings not treated as full scanned-file inventory.
- [ ] PR diff mode and full scans reported distinctly.

**CodeQL**

- [ ] Language matrix matches Java/Kotlin/TypeScript in inventory.
- [ ] Build mode appropriate; **Kotlin not on `none`** if required.
- [ ] Manual/autobuild actually covers required modules.
- [ ] Parser/extractor/database warnings and build/cache behavior checked.
- [ ] Source archive/DB evidence contains required critical files.
- [ ] Query suite, models, rule results, and SARIF upload match source revision.
- [ ] No mixing of stale configurations from old branches/runs.

**Coverage and Decisions**

- [ ] Separate required, selected, parsed/extracted, rule-executed, and findings.
- [ ] Critical modules have explicit gate conditions, not just file percentages.
- [ ] Union of unique source units, no double-counting across tools.
- [ ] Missing required coverage yields **INCOMPLETE/BLOCK or policy review**.
- [ ] Unknowns, parse errors, and timeouts never labeled "0 findings."
- [ ] Newly detected, newly introduced, FP, and needs-information triaged separately.
- [ ] R0 preserved; R1 carries run ID, artifacts, approvals, and repeatable evidence.
- [ ] CI has regression checks catching missing modules or missing artifacts.

**DAST and Safety Context**

- [ ] If using ZAP, scan only approved staging with test identities and synthetic data.
- [ ] Expected–observed request/response assertions rather than status or alert count alone.
- [ ] Active DAST enforces budgets, allowed methods, stop criteria, and cleanup.
- [ ] Code risk conclusions rely on source/context; never equate HTTP errors with successful exploits.
- [ ] Reports, source archives, logs, and HTTP history enforce redaction, RBAC, and retention.
- [ ] No privileged credentials exposed to untrusted PR runners.
- [ ] SQL fix uses column allowlist and passes functional/security retests.

## 36. Conclusion and Implementation References

**The scenario "SAST runs successfully but skips a critical portion of code" illustrates a failure of *coverage governance*, not simply a detector bug.** Semgrep can succeed on its designated directory while that directory fails to cover the monorepo. CodeQL can analyze a valid database containing only whatever source the build/extractor observed. Kotlin imposes specific build-mode requirements; TypeScript needs a matching language profile. Therefore, **a green job, uploaded SARIF, and 0 blocking findings are insufficient to claim safety**.

In practice, build an **expected-source inventory** first, reconcile actual targets, parsed/extracted files, and executed queries, and only then triage findings. When coverage is restored, "new" alerts may be **newly detected old issues**. Keep prior reports immutable, fix root causes with verification, supplement runtime observations using approved ZAP/DAST, and make **coverage completeness** a mandatory prerequisite **before the findings gate** in CI/CD. A trustworthy DevSecOps program does not merely ask **whether the scan ran**—it proves **what was tested, what was missed, and why**.

### Official Documentation

- [Semgrep — Ignore files, folders, and code](https://semgrep.dev/docs/ignoring-files-folders-code): ignore paths, `.semgrepignore`, `.gitignore`, rule suppression, and diagnostics.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference): `scan`/`ci`, targets, exit statuses, and flags.
- [Semgrep — Add Semgrep to CI](https://semgrep.dev/docs/semgrep-ci/overview): full/diff scans and CI integration.
- [GitHub — CodeQL build options for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages): `none`/`autobuild`/`manual`, Java/Kotlin.
- [GitHub — Fewer lines scanned than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected): manual builds and database source archives.
- [GitHub — Kotlin in no-build mode](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/kotlin-detected-in-no-build): Kotlin extraction warnings.
- [GitHub — Preparing code for CodeQL analysis](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis): extraction and build considerations.
- [OWASP ZAP — Documentation](https://www.zaproxy.org/docs/): Context, Proxy, passive/active scanning, and automation.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries and allowlists for SQL identifiers.

**Note:** all data, commands, users, numbers, and source paths in this lesson are **pedagogical illustrations**. No scanners or applications were executed while writing this lesson. When applying in practice, verify against **pinned versions, approved scope, actual code, and project evidence**, avoiding placing secrets or dangerous payloads into unauthorized environments.

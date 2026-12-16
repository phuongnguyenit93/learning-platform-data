# Saving Environment, Configuration, and Commit to Reproduce Results

## Learning Objectives

After this lesson, you can:

- Explain how **reproducing static analysis results** (*reproducibility*) differs from **reproducing a runtime bug** and **proving program correctness**.
- Identify what must be preserved or recorded: **commit, working tree state, rule configuration, tool versions, JDK, dependencies, classpath, bytecode, scan scope, and CI environment**.
- Design an auditable **analysis manifest** including artifact identifiers, hashes, logs, and reports without leaking secrets into storage.
- Use Java examples and illustrative Git/Gradle commands to see why **identical source** can still yield different warnings, and why **identical warning counts** do not mean two runs are equivalent.
- Distinguish **full scan**, **incremental scan**, **changed-code gate**, and **incomplete/timeout** states along with their impact on call graphs and data flow.
- Compare two reports in ways that avoid noise from paths, finding ordering, shifted lines, and rule/baseline updates.
- Propose a workflow to reproduce a finding across IDEs, builds, and CI, and know which facts to gather when results diverge.

This lesson belongs to the **Analysis Scope** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module explains Java source and bytecode static analysis via control flow, data flow, abstract interpretation, bug-detection rules, and security risks, while also guiding warning interpretation, false-positive identification, and tool integration into builds, IDEs, and CI.

> **Key idea:** A commit is critical evidence, yet **insufficient by itself** to reproduce an analysis. Results also depend on **what tool ran, on which artifact, with what configuration, and in what environment**. Investigating warnings requires saving both **analysis inputs** and the **run's completion status**.

## 1. What Does “Reproducing Results” Actually Mean?

Suppose a developer runs a Java analyzer locally and sees:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
File: src/main/java/example/PriceService.java
Location: line calling value.length()
Message: value may be null
```

CI re-scans and **sees no warning**. At least four possibilities exist:

1. **Different code or bytecode:** different commit, uncommitted edits, generated sources, or stale build artifacts.
2. **Different configuration:** one environment enables the rule while the other disables it; different profiles, severities, exclusions, or suppressions.
3. **Different analysis context:** classpath, method summaries, entry points, modules, or analysis depth changed.
4. **Different analyzer engine or limits:** different analyzer version, JDK, solver budget, timeout, or incremental mode.

Do not jump to **“the tool is buggy”** or **“the warning is a false positive.”** First determine **whether the two runs were truly equivalent**.

### Three Commonly Confused Goals

| Goal | Question | Evidence |
|---|---|---|
| **Analysis reproducibility** | Re-running with identical inputs/assumptions yields equivalent results? | Commit, tool, config, classpath, scope, report |
| **Runtime bug reproduction** | Do JVM inputs and execution paths trigger the failure? | Tests, exceptions, heap state, runtime, inputs |
| **Safety proof** | Within defined scope/semantics, can absence of violating paths be proven? | Sound model, conditions, proofs, or verification outputs |

**Reproducing a warning does not prove it is a real bug.** A false positive can reproduce reliably every time under an overly conservative model. Conversely, a real multithreaded bug can be hard to trigger dynamically even when static warnings stay stable.

## 2. Which Inputs Do Results Depend On?

Static analysis can be viewed as a multi-parameter function:

\[
Report =
Analyze(Source,\ Artifact,\ Dependencies,\ Rules,\ Config,\ Scope,\ Tool,\ Environment,\ Budget).
\]

Where:

- `Source`: source contents, generated sources, and necessary metadata.
- `Artifact`: bytecode, JARs, preprocessed sources, or IR actually received by the analyzer.
- `Dependencies`: direct and transitive JARs, JDK libraries, classpath/module path, method summaries.
- `Rules`: enabled rule set, rule versions, and semantics of each rule.
- `Config`: baselines, suppressions, profiles, annotation handling, severity thresholds.
- `Scope`: modules, directories, entry points, scanned changes, and exclusions.
- `Tool`: analyzer, plugins, engines, versions, and helper components.
- `Environment`: JDK, OS, locale, timezone, environment variables, CI image, permissions, network.
- `Budget`: time limits, memory limits, call depth, context sensitivity, loop bounds, cache usage.

This model is a **reasoning framework**, not a claim that every tool implements a pure mathematical function or strict determinism. SCA services may also depend on **advisory databases updated over time**; server-backed scanners may reflect server-side rule versions.

### Evidence Chain

```text
Git commit + working tree status
               |
               v
     Build inputs + dependency resolution
               |
               v
   Source / generated source / bytecode
               |
               v
Analyzer version + rules + scope + limits
               |
               v
     Report + logs + completion status
               |
               v
Finding triage / quality gate decision
```

Each link must be described clearly enough that **someone else can establish the exact re-run conditions**.

## 3. Commit SHA: Necessary Yet Insufficient

A Git commit is a solid starting point because it identifies a historical content snapshot in the repository.

Illustrative Git commands for gathering details:

```bash
# Current commit:
git rev-parse HEAD

# Current branch, if any:
git branch --show-current

# Check modified, staged, and untracked files:
git status --porcelain=v1 --untracked-files=all

# Checked-out submodules:
git submodule status
```

`git rev-parse HEAD` yields the **commit hash**, yet if the working tree has uncommitted edits, what the analyzer reads **need not match** the commit snapshot.

### States Easily Overlooked

| State | Why it affects results |
|---|---|
| **Unstaged modifications** | Analyzer reads edited code while `HEAD` points to the old commit |
| **Staged modifications** | Index differs from `HEAD`, and working tree may differ from index |
| **Untracked files** | Generated sources or new Java classes may enter builds even while untracked |
| **Submodule state** | Parent repo commit may not reflect a submodule checked out at a different SHA |
| **Git LFS data** | Git pointer file differs from actual binary content used in builds |
| **Generated files** | May be generated from tools, schemas, or external data outside the repository |
| **Shallow checkout** | May lack history needed for diff- or merge-base-driven baselines |

**Branch names and tags do not replace commit SHAs.** Ref names can move or point to new commits later. For releases, storing both commit and artifact identifiers prevents confusion.

### Handling a “Dirty” Working Tree

The preferred practice for scans meant for rigorous comparison is a **clean checkout** of a specific commit with a controlled build. If uncommitted code must be analyzed:

1. Record `HEAD`.
2. Record modified, staged, and untracked status.
3. Save the patch or input snapshot allowed to be stored **in a secure artifact store**.
4. Hash affected file contents if needed.
5. Ensure sensitive data never leaks into patches, logs, or public metadata.

Saving `dirty: true` alone cannot recreate **what changed**. Saving only a patch hash also falls short unless the exact patch matching that hash is stored and retrievable.

## 4. Source, Bytecode, and Generated Code: What Did the Analyzer Actually Read?

A Java analyzer may operate on **source ASTs**, **`.class` bytecode**, **JARs**, or a mix.

| Mode | Inputs to record | Common issues |
|---|---|---|
| **Source scan** | Commit, source roots, encoding, compiler/source level, generated sources, annotation processing | Generated sources absent in one environment |
| **Bytecode scan** | `.class`/JAR directories, target bytecode level, artifact hashes, classpath | May scan stale binaries even after source changed |
| **Hybrid** | Both source and binary, source→class mapping, exact build version | Wrong mapping misaligns warning locations |
| **Library scan** | Public APIs, dependencies, open-world/closed-world mode, summaries | Missing implementations or runtime entry points |

### Example: Fresh Source, Stale `.class`

```java
final class TextLength {
    static int length(String text) {
        if (text == null) {
            return 0;
        }
        return text.length();
    }
}
```

Suppose the old binary lacked `if (text == null)`. If the analyzer reads **stale** bytecode while the IDE displays **fresh** source, the null dereference warning looks like a “false positive.” In reality, **the two inspections used mismatched inputs**.

To verify:

- Build from the exact commit, ideally in a clean workspace.
- Record which sources were compiled and which `.class` artifacts the scanner read.
- Save artifact hashes or compilation outputs where appropriate.
- Check that the tool maps source locations from the **right bytecode**.

### Annotation Processors and Generated Code

Some programs generate code from annotation processors, schemas, OpenAPI, protocol definitions, or templates. If generation:

- uses a different generator version;
- depends on network data;
- writes files outside the source tree;
- has not run in the IDE;

call graphs and potential bugs can diverge. **Copying only the commit of handwritten code does not reproduce all analyzed sources** unless generation inputs are preserved.

## 5. JDK and Build Tool: Do Not Record Only “Uses Java”

Toolchain information should be sufficiently specific:

```bash
java -version
javac -version

# When the project uses Gradle Wrapper:
./gradlew --version

# When the project uses Maven Wrapper:
./mvnw --version
```

These commands are **illustrative**; choose your project's build tool rather than running both Gradle and Maven. On Windows, use `gradlew.bat` / `mvnw.cmd` as suited to your shell.

Properties worth recording:

- **JDK vendor, major/minor/build** of the JVM running the analyzer.
- **JDK used to compile** (which may differ from the JDK running the scanner).
- **Java source/target/release** and whether compilation used `--release`.
- **Build tool version** and relevant plugins.
- **Wrapper distribution** and download verification; store checksums where available.
- **Toolchain auto-detection** and which JDK was actually selected per module.

**A project can compile with JDK A while running the analyzer on JDK B.** This matters when the analyzer loads Java runtime APIs, parses versioned bytecode, or picks matching library models.

### When Using Containers

An image tag like `static-analyzer:latest` **is not an immutable identifier**. Save the **image digest** or content-addressed identifier that ran, along with external parameters like mounts, network, configs, and input files.

Do not claim identical image digests guarantee identical results if builds still fetch dynamic dependencies or scanners query continuously updated rule services.

## 6. Dependencies, Classpath, and Library Summaries

A Java method can be evaluated differently depending on which library version the analyzer sees:

```java
final class Adapter {
    static String normalize(String input) {
        return ThirdPartyText.normalize(input);
    }
}
```

`ThirdPartyText` is a **hypothetical API for illustration**, not a built-in JDK class. If:

- Library version A can return `null`.
- Library version B guarantees a non-null return.
- The scanner uses a summary from yet another version.

warnings at the caller can change **even when `Adapter`'s source is unchanged**.

### Do Not Save Only Direct Dependencies

| Component | What to record |
|---|---|
| Direct dependencies | Declared module/artifact/version |
| Transitive dependencies | Actual resolved versions after conflict resolution |
| Runtime-only dependencies | Drivers, plugins, libraries loaded only at runtime |
| Test dependencies | When analysis scope includes tests and test fixtures |
| Platforms/BOMs | Constraints shaping version selection |
| Snapshot/dynamic versions | Exact version resolved at run time, not expressions like `1.+` |
| Repositories and mirrors | Actual binary origin, checksums, internal mirrors if needed |
| Native and plugins | Loading paths not necessarily shown on compile classpath |

Example of a dynamic version declaration:

```gradle
dependencies {
    // Illustration: this does NOT pin a specific version.
    implementation("org.example:utility:1.+")
}
```

Two builds of the same commit can resolve two different library versions once a repository publishes an update. `org.example:utility` here is merely an **illustrative coordinate**.

### Improving Reproducibility

1. Use **dependency locking/verification** where supported by the build system and configured by the project.
2. Record the **resolved dependency graph**, not just declaration files.
3. Record JAR checksums/hashes or a retrievable artifact list.
4. Verify binary origins of the runtime classpath actually analyzed.
5. Separate details of **compile, runtime, test, and analyzer classpaths** whenever they differ.

An **SBOM** helps document components, yet cannot reproduce an analysis on its own: **tool, scope, config, and rule profile** are still needed.

## 7. Analyzer Version and Rule Profile: “Same Tool” Is Not Enough

An analysis tool can have multiple versioned layers:

- CLI or IDE extension.
- Analysis engine.
- Build plugin.
- Rule pack or security profile.
- Method summaries, type stubs, annotation models.
- Rule configs, severities, thresholds.
- Server-side analysis services or updated advisory feeds.

Two runs sharing the **same product name** do not guarantee identical detection logic.

### A Rule Can Change Without Any Source Change

Suppose rule `NULL_RETURN_FLOW`:

```java
static int unsafe(String name) {
    return name.length();
}
```

A newer rule version may:

- track `null` sources from an additional caller;
- analyze overrides better;
- interpret nullness annotations differently;
- fix a prior false positive;
- change how source regions are delineated.

Without storing **rule set versions and options**, a new finding may be wrongly blamed on the latest code commit.

### Values to Record Alongside Rules

```text
analyzer.name
analyzer.version
analyzer.binary_digest
rules.profile_id
rules.profile_revision or profile_digest
rules.enabled_ids
rules.options
rules.severity_overrides
rules.custom_rules_version
rules.annotation_model_version
```

These are **recommended record fields**, not universal CLI flags across products.

If the analyzer relies on a server whose profile can be edited after a job starts, record a **profile snapshot or hash of applied contents**, not just the name `default`.

## 8. Scan Scope Must Be Saved as an Input

**Scope** covers far more than directory names:

| Scope dimension | Example | Impact |
|---|---|---|
| **Included modules** | `:api`, `:service`, `:library` | Determines whether cross-module flows are detected |
| **Excluded paths** | `generated/**`, `test/**` | Warnings suppressed even if code is buggy |
| **Entry points** | Controllers, main, listeners, scheduled tasks | Governs which call paths count as feasible |
| **Source vs. bytecode** | Pre-compile AST or post-compile `.class` | Differs in type and library resolution |
| **Full vs. incremental** | Scan everything or affected region only | Different cost and coverage |
| **Security model** | Sources, sinks, sanitizers, trust boundaries | Alters definitions of dangerous data paths |
| **Call depth/context** | Interprocedural depth, context sensitivity | May miss deep paths or over-warn |
| **Language support** | Java language level, generated bytecode | Some constructs may go unparsed |

### Full Scan, Incremental Scan, and Changed-Code Gate Differ

**Full scan:** analyzer processes all code/artifacts in the defined scope.

**Incremental scan:** reuses prior results and recomputes only affected parts, yet if implemented soundly must **invalidate affected caches/summaries** whenever callees or dependencies change.

**Changed-code gate:** reporting/build-blocking policy examining only warnings tied to new or modified code. It **does not mean** the scanner analyzed only changed lines; the engine may scan broadly while the gate filters output.

Example:

```java
// Library module:
static String sanitize(String value) {
    return value; // Suppose it previously guaranteed non-null.
}

// Service module:
static int render(String value) {
    return sanitize(value).length();
}
```

If the library changes its contract and begins returning `null` in one case, a warning in `render` can appear **even though `render` itself never changed**. An incremental analyzer failing to update callers can miss the regression. A changed-code gate may **hide the finding** because the warning site sits outside newly edited lines, even though the engine actually detected it.

Therefore, reports should record **both detection scope and reporting/gating scope**.

## 9. Configs, Baselines, and Suppressions Must Be Versioned

A scanner config may specify:

```yaml
# Illustrative example of custom configuration.
analysis:
  include:
    - "src/main/java/**"
  exclude:
    - "**/generated/**"
  severity_gate: HIGH
  nullness_default: UNKNOWN
  interprocedural: true
  max_call_depth: 12
  timeout_seconds: 600
```

This is **not** standard configuration syntax for every analyzer. The point is spotting changes that alter results.

Details to record:

- **Resolved** config contents, including inherited files or default profiles.
- CLI options and environment/CI overrides.
- Configuration of the plugin/build tool invoking the analyzer.
- Baseline files, suppression lists, file hashes, and when applied.
- Handling of annotations, generated code, and test scope.
- Severity levels and build-failure thresholds.

**Baselines** separate known findings from new findings. They **do not change whether real bugs exist in source**; they change **display/triage/gating**.

### Suppressions Can Make Warnings “Vanish”

```java
@SuppressWarnings("some-rule-id")
static void inspect(String value) {
    // Illustrative snippet.
}
```

`"some-rule-id"` is merely a placeholder. An analyzer may:

- interpret the annotation as a suppression directive;
- ignore it completely;
- require a tool-specific annotation;
- allow suppression only within certain scopes.

When two scans differ, check **whether suppressions were supported and actually applied**. Never assume every `@SuppressWarnings` value affects every tool.

## 10. Environment: Less Visible Differences

Even with the same commit, JDK, and tool, two jobs can differ on:

| Factor | Example impact | How to handle |
|---|---|---|
| **OS/filesystem** | Case sensitivity, separators, symlinks | Record OS and path normalization |
| **Locale** | Case-folding rules, error messages | Record locale or pin fixed locale where suitable |
| **Timezone** | Date/time rules, timestamps | Record timezone or standardize report times |
| **Encoding** | Misread characters in source, different generated code | Record charset/compiler options |
| **Environment variables** | Profile selection, API URLs, flags, JDK paths | Record allowlisted non-sensitive keys/values; protect secrets |
| **CPU/memory** | Timeouts or degraded analysis under resource pressure | Record limits and resource state |
| **Network** | Fetching dependencies, rules, summaries, advisories | Use caches/locks/digests or snapshot data |
| **Working directory** | Include/exclude globs behave differently | Use normalized paths, record cwd |
| **Concurrency** | Finding order, nondeterminism in schedulers/engines | Compare normalized findings, save parallelism flags |
| **Cache** | Stale results, incomplete invalidation | Record cache mode; test clean scan when investigating |

### Environment Variables Must Not Be Dumped Raw

Running `env` or `printenv` can accidentally leak:

- API tokens,
- database passwords,
- private keys,
- cookies,
- CI secrets

into long-lived logs and artifacts.

Instead, record an **allowlist of non-sensitive parameters**: profile names, JDK versions, locale, timezone, image names/digests, analysis flags, and presence/absence of a secret when needed. **Never store plaintext secrets or upload full environment dumps to issue trackers.**

If you need to prove two jobs used the same secret without exposing it, design secret-identity/version verification inside your secret manager; **naive hashes of weak or low-entropy secrets can also leak information**, so do not invent ad-hoc secret-hashing and publish it.

## 11. Analysis Manifest: Minimum Record for a Scan

A **reproducibility manifest** gathers analysis metadata. YAML example:

```yaml
# Structural example, NOT a file created in this lesson.
run:
  id: "ci-job-example-1234"
  timestamp_utc: "2026-12-14T02:00:00Z"
  completion: "SUCCESS"
  incomplete_reasons: []

repository:
  commit: "EXAMPLE_FULL_COMMIT_SHA"
  dirty: false
  submodules_pinned: true
  source_tree_digest: "EXAMPLE_TREE_DIGEST"

build:
  system: "Gradle Wrapper"
  version: "EXAMPLE_GRADLE_VERSION"
  compile_jdk: "EXAMPLE_JDK_VENDOR_AND_BUILD"
  source_release: 17
  dependency_lock_digest: "EXAMPLE_DIGEST"
  resolved_classpath_digest: "EXAMPLE_DIGEST"
  bytecode_artifact_digest: "EXAMPLE_SHA256"

analyzer:
  name: "EXAMPLE_ANALYZER"
  version: "EXAMPLE_ANALYZER_VERSION"
  engine_digest: "EXAMPLE_DIGEST"
  rule_profile_digest: "EXAMPLE_DIGEST"
  config_digest: "EXAMPLE_DIGEST"
  baseline_digest: "EXAMPLE_DIGEST"

scope:
  mode: "full"
  source_and_binary: "bytecode-with-source-mapping"
  modules: [":api", ":service"]
  exclusions: ["**/generated/**"]
  entrypoint_profile: "EXAMPLE_ENTRYPOINT_PROFILE"
  timeout_seconds: 600
  max_call_depth: 12

environment:
  os: "EXAMPLE_OS_VERSION"
  image_digest: "EXAMPLE_IMAGE_DIGEST"
  analyzer_jdk: "EXAMPLE_JDK_VENDOR_AND_BUILD"
  locale: "en_US"
  timezone: "UTC"
  network_mode: "EXAMPLE_NETWORK_POLICY"

outputs:
  report_format: "SARIF"
  report_digest: "EXAMPLE_SHA256"
  log_digest: "EXAMPLE_SHA256"
  findings_total: 12
  findings_visible_after_baseline: 3
  exit_code: 0
```

**All `EXAMPLE_*` values are placeholders**, not real scan results. Fields like `max_call_depth` are meaningful only if the tool actually supports that cap; never fabricate values just to populate a template field.

### What Is Mandatory vs. Project-Dependent?

**At minimum, include** commit/snapshot, analyzer identity, rules/config, scope, artifacts/dependencies, key environment fields, report, and run status.

**Risk-dependent additions**: image digest, advisory database revision, source tree hash, classpath checksum, container/IaC snapshot, solver budgets, cache state, server profile snapshot.

A good manifest **need not have hundreds of fields**, yet **every recorded value must be accurate, verifiable, and material to that scan**.

### Hashes Do Not Replace Original Files

A `SHA-256` hash verifies whether two artifacts have identical contents. However, a hash **does not supply** the artifact's bytes to reconstruct it. Re-running requires **retrievable references** to the commit, JARs, configs, rule packs, or a managed artifact repository.

Store **names, content identifiers, and properly access-controlled retrieval locations**, rather than saving a bare hash string and assuming everything can be rebuilt.

## 12. Illustrative Evidence Collection in a Gradle Pipeline

Suppose a Java project uses Gradle Wrapper and an analyzer task **configured by the project itself**. Illustrative workflow:

```bash
# 1. Check out the exact chosen commit in CI.
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all

# 2. Record toolchain.
java -version
./gradlew --version

# 3. Clean build with pinned dependencies and configuration.
./gradlew --no-daemon clean classes

# 4. Run the PROJECT-CONFIGURED static analysis task.
# The task name below is an EXAMPLE; not a built-in Gradle task.
./gradlew --no-daemon :app:staticAnalysis

# 5. Archive report and logs alongside the job manifest.
# CI captures exit status per step, not only the final command.
```

**Do not run these commands in this lesson.** They illustrate steps a project can standardize. If `:app` or `staticAnalysis` does not exist, substitute the project's real module and task.

### Why Separate Build and Scan?

An analyzer may require compiled bytecode; running the scanner **before** compilation can produce:

- incomplete classpaths;
- degraded type info;
- empty or divergent warnings;
- `incomplete` statuses.

Conversely, a source scanner needing no build can suit early runs in an IDE. The manifest should record the **actual sequence and inputs**, without forcing one rigid pipeline on every tool.

### Computing Hashes Across Operating Systems

Example once a JAR needs verification:

```bash
# Linux/macOS, with appropriate utility available:
sha256sum build/libs/app.jar
```

```powershell
# Windows PowerShell:
Get-FileHash -Algorithm SHA256 -LiteralPath "build\libs\app.jar"
```

Both commands merely illustrate hash computation. Adjust JAR paths and shell syntax to the project's actual artifact.

## 13. Storing Reports: Do Not Record Only Finding Counts

A total like `findings_total=12` is **insufficient** to compare two runs. Two runs can both report 12 findings at **12 completely different locations**.

Store:

- **Full report** in a tool-supported format such as SARIF, JSON, or XML.
- **Tool/rule identity** for each finding.
- **Code location**, including file and line/range or stable identifier where available.
- **Path/flow info**, such as source→sink or caller chains.
- **Severity and suppression/baseline status**.
- **Pre- and post-filter counts**, if the tool applies two stages.
- **Logs, exit codes, timeouts, analyzed file counts, and skipped modules**.
- **Report hash** and retrievable location.

### What Is SARIF?

**SARIF (Static Analysis Results Interchange Format)** is an interchange format for static analysis results that can carry tool, rule, location, and execution-flow metadata. However, **not every analyzer emits full SARIF**, nor are all desired fields always populated.

A manifest may specify `report_format: SARIF`, yet you must verify an **actual SARIF file was generated and stored**, not merely selected by name in a YAML config.

### Job Success Does Not Prove Complete Scanning

Distinguish:

```text
Job exit_code = 0
  ≠ all modules were read
  ≠ solver solved all paths
  ≠ no rules were skipped
  ≠ zero false negatives
```

An analyzer may exit cleanly despite **skipping unsupported files**, hitting **sub-rule timeouts**, missing **dependency resolution**, or running in changed-code-only mode. Store warning/incomplete statuses separately from exit code.

## 14. Comparing Two Runs Fairly

Suppose we have two runs:

| Factor | Run A | Run B |
|---|---|---|
| Commit | `C1` | `C1` |
| Analyzer | `2.x` | `2.x` |
| Rules | `R1` | `R2` |
| Scope | full | changed-files |
| Classpath | includes `:lib` | missing `:lib` |
| Reported findings | 8 | 3 |

**There is no basis to conclude “the code improved” because 8 dropped to 3**: the commit did not change, while rule set, scope, and classpath all changed.

### A Useful Investigation Order

1. Compare **commit and dirty state**; halt direct comparison if source differs unexplained.
2. Compare **artifacts and resolved dependencies**.
3. Compare **analyzer/rule pack/annotation models/config/baseline**.
4. Compare **detection scope**, not just the file list in the report.
5. Compare **environment, limits, timeouts, and incomplete statuses**.
6. Once conditions match, compare **individual findings**, flows, and warnings.

### Normalizing Findings to Reduce Noise

For comparison, a reference composite key might be:

```text
(rule_id, repository_relative_path, logical_location, dataflow_signature)
```

Where:

- `repository_relative_path` avoids noise between `C:\agent\work` and `/home/runner/work`.
- `logical_location` can be a method name/code region more stable than line numbers.
- `dataflow_signature` separates multiple paths reaching the same sink.

This is a **heuristic**, not a universal unique ID across every system. Moving lines, renaming files, altering call graphs, or upgrading engines can change fingerprints. When relying on a tool's built-in fingerprinting, understand its stability and version upgrade behavior.

### Do Not Demand Identical Report Hashes When Ordering Varies

Two runs can produce the **exact same finding set** yet differ in:

- JSON element ordering;
- timestamps/report IDs;
- absolute paths;
- execution timings;
- interleaved thread logs.

Therefore distinguish:

1. **Bitwise reproducibility:** byte-for-byte identical artifacts/reports.
2. **Finding-set reproducibility:** identical rules and normalized finding set.
3. **Conclusion reproducibility:** identical rule conclusions within the defined scope.

Levels 2 and 3 are achievable even when raw reports differ bytewise. Explicitly specify which level your process requires.

## 15. Same Commit, Different Results: Three Diagnostic Scenarios

### Scenario A — NPE Warning “Disappears” After Dependency Update

Caller code:

```java
static int length(String raw) {
    String cleaned = ExternalCleaner.clean(raw);
    return cleaned.length();
}
```

`ExternalCleaner` is a hypothetical library. In an older version, `clean(null)` could return `null`; the newer version always returns `""`. If local scans use the old JAR while CI scans the new JAR, the two differing results **can both be right for their respective dependencies**.

Record **resolved JAR/hash**, applied contract/summary, and **actual runtime dependency**. **Never label something a false positive solely because CI stopped warning.**

### Scenario B — Same Bytecode, Different Rule Profiles

A resource-leak rule is disabled in the IDE yet enabled in CI. The discrepancy comes from **rule selection**, not path feasibility.

Record profile ID, revision/digest, enabled rules, severity overrides, suppressions, and baselines.

### Scenario C — CI Analyzes Changes, Local Runs Full Scan

Local detects a dereference in `:service`. The PR only modifies a method summary in `:library`. CI reports “no new findings” because the changed-code gate displays only edited line ranges.

This is not automatically a “safe” conclusion. To evaluate, check:

- did the engine re-analyze affected callers?
- was the finding detected yet hidden by the gate?
- did baselines or finding locations shift?
- does policy actually require **zero new findings** or **zero reachable critical bugs**?

## 16. Caches, Nondeterminism, and External Data

An analysis run may use **caches** to save time. Caching does not automatically cause errors, yet flawed invalidation can let stale results survive changes.

### When Suspecting Cache Issues

1. Record cache mode: enabled/disabled, keys, versions, and hit/miss stats if exposed.
2. Re-run a **clean scan** on the exact same commit/artifact without editing code in between.
3. Compare reports and incomplete statuses against the incremental scan.
4. If clean and incremental differ, check **dependency graphs, summary/caller invalidation**, and calculation caps.

Do not blame “caches” before checking configuration and tool-version differences.

### Data Updated Outside the Repository

For example, an SCA scanner querying an advisory database:

```text
Scan date A: vulnerability-feed revision F1
Scan date B: vulnerability-feed revision F2
Commit: C1 on both runs
Dependency: same artifact D1
```

The feed may gain new advisories or revise affected version ranges. Changing results **do not mean source or dependencies changed**. To reproduce, record the **feed snapshot/revision** or explicitly note it as unpinned service data.

For server-backed engines, server-updated profiles, heuristics, or rule packs are likewise **inputs that must be identified**.

## 17. Security and Governance When Storing Evidence

“Save everything” is the wrong approach if it dumps secrets or sensitive data into long-retention artifacts.

### What to Save

- Commit SHA, tree/snapshot fingerprints where needed.
- Versions and digests of analyzer, JDK, build image, and key JARs.
- **Secret-free** configuration or digests plus secure retrieval paths.
- Records showing which sensitive config keys **were injected via the secret manager**, not their actual values.
- Redacted/sanitized reports, scan counts, and completion statuses.
- Access controls, retention periods, and data needed to re-run.

### What Never to Put in Public Logs/Issues

- Passwords, API tokens, private keys, CI secret variables.
- URLs with query strings containing credentials or session tokens.
- Customer data in payloads or stack traces.
- Full environment dumps.
- Config files containing secrets just to “reproduce.”
- Internal source or private dependencies beyond granted access.

When restricted-access artifacts must be stored, use an approved artifact repository with access controls, encryption as needed, and retention schedules. **Reproducibility evidence must be retrievable by authorized personnel**, not publicly exposed to everyone.

### Saving Tool Name and Result Does Not Replace Provenance

To know where a report came from, link:

```text
Report ID
  -> CI job ID
  -> commit + build artifact digest
  -> analyzer digest + config/rule digest
  -> environment/image + scope
  -> run logs and status
```

This chain forms **provenance** for analysis results. It helps explain diverging findings, audit policy, and repeat runs while artifacts remain stored.

## 18. Workflow for Reproducing a Finding in a Development Team

Suppose CI blocks a PR on `POSSIBLE_NULL_DEREFERENCE` while the author's IDE shows nothing.

### Step 1 — Gather CI Evidence

Record:

- commit and clean/dirty state of the job;
- build ID and artifact hash;
- analyzer/plugin/rule profile;
- scope and scan type;
- error/timeout notices;
- full finding and data-flow trace if available.

### Step 2 — Confirm Local Matches the Same Snapshot

Check `git rev-parse HEAD` and `git status`. If working from a feature branch with uncommitted edits, local is **not** a copy of CI.

### Step 3 — Synchronize Toolchain and Dependencies

Use the exact JDK/build wrapper, lockfile, and classpath; prevent the IDE from substituting another library from local cache. For source/bytecode scans, ensure compilation outputs match.

### Step 4 — Synchronize Rules and Scope

Check:

- Rule enabled or suppressed?
- Nullness defaults/annotation models match CI?
- File/module in scope?
- Does local run interprocedural checks or only local inspections?
- Using full scan or incremental cache?

### Step 5 — Re-Run and Compare Normalized Findings

Do not compare only total error counts. Use rule IDs, code regions, flows, and completion statuses. If reports differ, hold **one variable different** and adjust systematically to isolate the cause.

### Step 6 — Verify the Finding

A warning **reproduced in the analyzer** may still need:

- proof of a feasible runtime path;
- concrete inputs triggering NPE/overflow;
- verification of annotations/library summaries;
- checks for abstraction-induced false positives.

### Step 7 — Fix and Add Regression Checks

Write tests for **intended behavior**, run analysis under the same profile, and compare before/after outputs. If a fix changes only suppression without changing behavior, mark it explicitly as a **triage/policy decision**, not a runtime bug fix.

### Step 8 — Close the Finding with Provenance

Attach the fixing commit, passing CI job, rule/profile, artifact hash, and report link. Never cite “re-ran on my laptop” as sole evidence when input factors were unaligned.

## 19. Self-Check Exercises

The questions below assume evaluation of a Java analyzer under a defined rule set. Where info is missing, state **what must be verified**.

### Exercise A — Same Commit Does Not Guarantee Same Code

Both CI and local return `git rev-parse HEAD = C1`. The local machine has uncommitted changes in `src/main/java`. Can the two scans be treated as analyzing the same source snapshot?

### Exercise B — Is Branch Enough?

Two jobs both record `branch=main`, executed at different times. Why is that insufficient for comparison?

### Exercise C — Stale Bytecode

Source added `if (s == null) return 0;`, yet the bytecode scanner still reports an NPE at `s.length()`. Before calling the warning wrong, what should be checked?

### Exercise D — Dynamic Dependencies

A build declares version `2.+` for a library. Does the same commit guarantee picking the same JAR two months later? What evidence must be stored?

### Exercise E — Rule Profile Changed

With zero code edits, the rule set updates and many new findings appear. Can we claim these bugs were newly introduced in the current commit's source?

### Exercise F — Full vs. Incremental

A library method changes its postcondition from `NON_NULL` to `MAYBE_NULL`. Callers were not edited. Why can scanning only changed files miss the bug in callers?

### Exercise G — Exit Code 0

The analyzer exits with code 0, yet logs show two modules skipped due to missing classpaths. Can we conclude a full scan succeeded in terms of coverage?

### Exercise H — Two Reports with 12 Findings Each

Runs A and B both report `findings_total=12`. Is that enough to say the two scans produced equivalent results?

### Exercise I — SARIF Reports with Different Hashes

Two reports hold the same normalized rule/location/flow set yet differ in timestamps and JSON key order. Can they be considered equivalent at the finding-set level?

### Exercise J — Environment Variables Containing Tokens

A team plans to dump `printenv` output into CI artifacts to reproduce configs. What is the risk? What is a better recording approach?

### Exercise K — Hashes and Retrievability

A manifest stores only `sha256=...` of a deleted JAR, with no artifact repository or source to rebuild it. Is that enough to reproduce the scan?

### Exercise L — Updated Advisories

SCA adds new warnings on the same commit and same dependency version. When is this normal?

### Exercise M — Suppression Status

Local recognizes a suppression annotation while CI uses an engine that ignores it. What discrepancy can this explain?

### Exercise N — What Counts as Reproducing a Bug?

An NPE warning appears reliably on every scan, yet no JVM input is found that makes the dereference happen. Has a runtime bug been proven?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | **No.** `HEAD` matches while the working tree differs. Use a clean checkout or save the full permissible snapshot/patch. |
| **B** | A branch name can point to different commits over time. **Commit SHA** and actual source state are required. |
| **C** | Check binary hash, clean build, source-to-bytecode mapping, and which artifact the scanner read. Fresh source does not prove fresh binary. |
| **D** | **No.** Dynamic versions can resolve differently. Store locks/resolved graphs, JARs/hashes, and artifact sources/repositories. |
| **E** | **No.** New findings may come from engine/rule changes. Compare profiles and rule versions before blaming the code. |
| **F** | Callee changes affect callers via summaries/returns. Incremental scans must update dependents and affected callers. |
| **G** | **No.** Exit code is just one signal. Logs reveal incomplete scope; require incomplete status and actual module coverage. |
| **H** | **No.** The two sets of findings could be completely different. Compare rules, locations, flows, and suppressions/baselines. |
| **I** | **Possibly**, if equivalence is defined as **finding-set** and all normalized findings match; bitwise reproducibility is not required. |
| **J** | May expose passwords, tokens, and private keys. Use an allowlist of non-sensitive keys, policy-compliant secret identities, and access-controlled artifact storage. |
| **K** | **No.** Hashes verify bytes; they do not recreate bytes. Retrievable artifacts/snapshots are needed. |
| **L** | The advisory feed or affected-version mapping updated. Record the SCA data revision/snapshot where available to explain changes. |
| **M** | CI may display findings suppressed locally; know which rules and suppression mechanisms are actually supported. |
| **N** | **Not yet.** Reproducing a static warning differs from having a runtime counterexample. Verify path feasibility, model semantics, and inputs. |

## 20. Final Checklist: Record of a Trustworthy Analysis Run

Before using a static analysis report for review or CI gating, check:

1. **Commit and source:** Are commit SHA, working tree status, and snapshots of uncommitted edits captured?
2. **Artifacts:** Did the analyzer read source or bytecode, and what is the build output's hash?
3. **Dependencies:** Are resolved classpath, transitive dependencies, JDK, and generated code version-pinned?
4. **Tool:** Are name, engine/plugin, version/digest, and rule pack locked down?
5. **Rules/config:** Are profile snapshot, options, annotation models, exclusions, suppressions, and baselines captured?
6. **Scope:** Are modules, source roots, test scope, entry points, detection mode, and reporting gate separated clearly?
7. **Environment:** Are relevant OS, image digest, compiler/analyzer JDK, locale, timezone, and network dependencies recorded?
8. **Budgets:** Are timeouts, memory, call depth, caches, and incomplete statuses saved?
9. **Outputs:** Are raw reports, logs, pre/post-filter finding counts, hashes, and exit codes preserved?
10. **Equivalence:** Do you need byte-identical, same finding set, or same conclusion; are paths/ordering normalized?
11. **Security:** Were secrets, personal data, and sensitive configs excluded from public logs/manifests?
12. **Retrievability:** Do commits, JARs, configs, rule profiles, and reports remain in access-controlled storage?
13. **Verification:** Were warnings checked for feasible paths, false positives, and model assumptions?
14. **Regression:** When fixing bugs, are behavioral tests and new reports under an equivalent profile attached?

**Key Takeaway:** To reproduce a Java static analysis run, **the commit is the anchor, not the whole answer**. Record **analyzed code/bytecode, tool and rule versions, resolved dependencies/classpath, configs/suppressions, scope, environment, limits, and retrievable outputs**. Only when those factors are aligned can you distinguish **new code bugs, analyzer changes, infrastructure differences, or incomplete results**. And even when a report reproduces flawlessly, still verify separately whether the warning reflects **a feasible Java violation within the defined property scope**.

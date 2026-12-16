# Stale Cache, Overly Broad Baseline, or Suppression Masking Results

## Learning Objectives

After this lesson, you will be able to:

- Distinguish build caches, analyzer caches/databases, CI caches, and baselines/suppressions; identify which layer can cause results not to reflect current source.
- Recognize staleness signs: findings disappearing after incremental builds, old class files, reports mismatching commits, cache keys missing JDK/dependency/config, or jobs reading the wrong artifact.
- Investigate overly broad baselines: unstable fingerprints, new findings matched to old findings, wrong-scope baseline snapshots, or baselines updated from incomplete scans.
- Distinguish raw findings, baseline-filtered findings, suppressed findings, out-of-reporting-scope findings, and findings not yet evaluated by the analyzer.
- Audit suppressions by rule, location, expiration, rationale, and owner; detect overly broad suppressions or those accidentally masking new findings.
- Re-run analysis in a controlled manner: commit, working tree, JDK, dependencies, build task, analyzer version, rule profile, scope, and cache state.
- Use clean/full scan controls, cache-disabled runs, and positive/negative fixtures to isolate root causes.
- Design CI guardrails so cache invalidation is right, baselines are reviewed, suppressions have expiration dates, and incomplete scans are never treated as clean.
- Write an investigation report with evidence, impact, root cause, remediation, and recurrence prevention.

This lesson belongs to the **Troubleshooting** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module focuses on static analysis of Java source code and bytecode: control flow, data flow, abstract interpretation, bug detection rules, and security risks; reading warnings, identifying false positives, and integrating tools into builds, IDEs, and CI.

> **Principle:** When a finding disappears, you cannot yet conclude the bug is fixed. The analyzer may have read old bytecode, reused an unsuitable database/cache, a baseline may have absorbed the finding, or a suppression may have masked it. Before closing an issue, distinguish **a finding no longer existing in raw analysis** from **a finding still existing yet hidden by a filtering layer**.

## 1. Scenario: Warning Disappears Yet Code Did Not Change

A prior PR had an SQL injection warning in method `UserRepository.unsafeLookup`. After updating the pipeline, the dashboard reports zero findings. The developer inspects the code and sees the SQL string concatenation is still intact.

There are several possibilities:

1. **Stale build cache:** the analyzer reads old class files or artifacts built from different source.
2. **Stale analyzer cache:** database, IR, index, or summaries were reused even though source/dependencies/config changed.
3. **Overly broad CI cache key:** the cache fails to distinguish commits, JDKs, dependency graphs, or analyzer versions.
4. **Overly broad baseline:** a new finding matched an old fingerprint and was classified as existing.
5. **Suppression changed:** the rule, file, package, or source region was suppressed.
6. **Reporting filter:** the dashboard shows only new findings, findings at a specific severity level, or findings on changed lines.
7. **Scan scope changed:** the module containing the sink is no longer scanned.
8. **Incomplete scan:** the module was skipped, timed out, or capture failed, yet the job still emitted an empty report.

You cannot pick the cause solely from a total finding count screen. Trace the data along **source snapshot → build artifact → analyzer input → raw report → filter/baseline → gate/dashboard**.

## 2. Distinguishing Cache Layers

The word “cache” is commonly used for many different mechanisms:

| Layer | Example | What Can Go Wrong If Key/Invalidation Is Wrong? |
|---|---|---|
| **Build output cache** | `build/classes`, `target/classes` directories | Uses class files compiled from old source |
| **Incremental compiler state** | Gradle/Maven compiler incremental state | Fails to recompile affected files/callees |
| **Dependency cache** | Maven local repository, Gradle dependency cache | Uses unexpected dependencies or artifacts modified outside lock |
| **Analyzer database/cache** | CodeQL database, index, IR, summaries | Analyzes stale source/models |
| **Query/checker cache** | Query result cache, memoized summaries | Reuses results when a query's dependencies changed |
| **CI workspace cache** | Caching build directories across jobs | Carries artifacts from another commit/branch |
| **Remote build cache** | Caching outputs by task inputs | Keys missing inputs restore mismatched outputs |
| **Dashboard cache** | Finding list, issue status, branch snapshot | Displays stale data or altered filters |

Not every analyzer has all of these layers. Use the exact mechanism name of the tool you are running, rather than assuming a tool has a generic “cache”.

### Caching Is Not Faulty by Default

A valid cache must satisfy two conditions:

- **Keys identify all inputs affecting the output.**
- **Invalidation occurs whenever a relevant input changes.**

If two runs share identical source, dependencies, JDK, analyzer, and configuration, reusing results can be right and save time. Problems arise when the cache treats two distinct states as equivalent.

## 3. Input Model of an Analysis Run

Results can be modeled as:

\[
F = Analyze(S, B, D, T, R, C, Q, P)
\]

Where:

- \(S\): source snapshot, commit, patch, generated sources.
- \(B\): build output or bytecode/artifacts.
- \(D\): dependency graph, classpath, library models.
- \(T\): JDK/compiler/toolchain and relevant environment.
- \(R\): analyzer engine and rule/query/checker revision.
- \(C\): effective configuration, source/sink models, exclusions.
- \(Q\): query/checker execution, scope, and resource budgets.
- \(P\): post-processing: baseline, suppression, severity mapping, reporting filters.

If an influential input changes without being reflected in the cache key, reused results can become stale. If \(P\) changes, raw findings may remain unchanged while the dashboard/gate changes.

**Key point:** baselines and suppressions usually belong to the result/policy processing layer. They are not proof the analyzer re-analyzed the code.

## 4. Diagnose Before Clearing Caches

When a finding vanishes unexpectedly, do not immediately delete the entire cache. Clearing caches can make the symptom disappear while destroying evidence of wrong cache keys/invalidation.

Collect first:

1. Commit and working tree status of the run with the finding.
2. Commit and working tree status of the run without the finding.
3. Actual build and analyzer commands.
4. JDK, build tool, analyzer version, and rule pack.
5. Dependency lock/resolved classpath.
6. Artifact hashes or timestamps of relevant classes/JARs.
7. Cache key, cache hit/miss, and cache restore source.
8. Raw report before baseline/suppression, if available.
9. Effective baseline and suppression state.
10. Modules/files captured, skipped, timed out, or excluded.

### Two-Run Comparison Table

| Fact | Run With Finding | Run Without Finding |
|---|---|---|
| Git commit | Record SHA | Record SHA |
| Dirty state | Clean/dirty | Clean/dirty |
| JDK/toolchain | Vendor/version/build | Vendor/version/build |
| Dependency digest | Hash/lock revision | Hash/lock revision |
| Artifact digest | Class/JAR hash | Class/JAR hash |
| Analyzer/rule pack | Version/revision | Version/revision |
| Effective config | Digest/profile | Digest/profile |
| Cache | Key/hit/miss | Key/hit/miss |
| Scope/completion | Modules completed | Modules completed |
| Raw findings | Count + rule/path | Count + rule/path |
| Baseline/suppression | Revision/state | Revision/state |

Differences in this table are clues. They are not yet proof that cache is the cause without inspecting the analyzer's actual inputs.

## 5. Using Raw Findings to Separate Analyzer from Reporting

A pipeline may follow this chain:

```text
Source / bytecode
       |
       v
  Static analyzer
       |
       v
   Raw findings
       |
       +----> Baseline matching
       |
       +----> Suppression / waiver
       |
       +----> Severity / changed-code filter
       |
       v
 Dashboard / PR summary / Quality gate
```

When a finding does not appear on the dashboard:

- If the **raw report still has the finding**, the issue lies in baseline, suppression, filters, fingerprints, or display.
- If the **raw report lacks the finding**, inspect source/artifacts, rules, scope, analyzer cache, and completion.
- If **no raw report exists**, you cannot conclude the analyzer found no bugs.
- If the **scan is incomplete**, results cannot be treated as a full analysis.

### Metrics to Distinguish

| Metric | Meaning |
|---|---|
| Raw findings | Analyzer detections prior to filtering layers |
| Baseline matches | Findings recognized as pre-existing |
| Suppressed findings | Findings hidden by suppressions |
| Waived findings | Findings accepted under managed policy |
| Visible findings | Findings displayed in the UI |
| Gating findings | Findings actually affecting PASS/FAIL |
| Unanalyzed scope | Portions of code not processed by the analyzer |

A report showing `visible findings = 0` does not prove `raw findings = 0`.

## 6. Stale Build Cache: Which Bytecode Is the Analyzer Reading?

For bytecode-based analyzers, the first question is: **from which source snapshot were the current class files built?**

Java example:

```java
final class UserRepository {
    void lookup(String id, java.sql.Statement statement)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = '" + id + "'";
        statement.executeQuery(sql);
    }
}
```

If source changed to `PreparedStatement` while `build/classes` still holds old classes, a bytecode analyzer may continue reporting findings from old code. Conversely, if current source has a bug while the analyzer reads newer classes from another artifact, findings may not reflect the working tree.

### Inspecting Artifacts

Record:

- Path of classes/JARs read by the analyzer.
- Timestamps and hashes of artifacts.
- Commit/source snapshot that built the artifact.
- Whether the compile task actually ran or was restored from cache.
- Whether the analyzer task depends on the right compile output.
- Whether artifacts came from another branch, job, or workspace.

Hash example on Linux:

```bash
sha256sum build/classes/java/main/demo/UserRepository.class
sha256sum build/libs/application.jar
```

PowerShell example:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "build\libs\application.jar"
```

Hashes only cross-check content. To verify which source built an artifact, tie the hash to build manifests/logs and commits.

### Inspecting the Task Graph

With Gradle, you can inspect selected tasks:

```bash
./gradlew :app:classes --dry-run
./gradlew :app:spotbugsMain --info
```

Task names depend on plugins and projects. `--dry-run` shows the planned task graph, not proof that tasks ran or produced new outputs. `--info` provides more logs, yet check for sensitive data before sharing.

With Maven, inspect execution logs and module selection; selecting part of the reactor may skip other modules. Do not assume `verify` compiled every module if profiles, skip properties, or module selection changed.

## 7. Build Cache and Incremental Compilation

A valid incremental build can skip compilation when inputs/outputs have not changed. However, if task dependencies or input tracking are incomplete, a change in source/callee may fail to re-trigger downstream tasks.

### Signs to Investigate

- Compiler task marked `UP-TO-DATE` despite relevant source changes.
- Analyzer task runs yet class outputs do not change.
- Clean build and incremental build yield different findings.
- Finding in caller disappears when editing a callee or contract in another module.
- Remote cache restores artifacts whose hashes do not match the expected build manifest.
- Analyzer task fails to declare classpath, generated sources, or configs as inputs.

### Control Comparison Test

On a clean checkout at a recorded commit:

1. Run build/analyzer incrementally as CI does.
2. Save logs, artifact hashes, raw report, and completion.
3. Re-run with clean build outputs in a separate workspace.
4. Compare class/JAR hashes and raw findings.
5. If they differ, identify which task was skipped/restored and which input escaped tracking.

Do not simply run `clean` on the workspace under investigation and overwrite old logs. Keep both runs for comparison.

### Do Not Confuse Two Questions

- **Does a clean build recover the finding?** Tests stale bytecode/build cache.
- **Does a clean analyzer database recover the finding?** Tests analyzer extraction/index/IR/summary cache.

These two tests target different layers.

## 8. Analyzer Databases and Internal Caches

Some tools build databases/indexes/IR from source or bytecode. If a database is reused improperly, it may not reflect current source, dependencies, or builds.

For analyzer databases, check:

- Database ID/path and creation time.
- Source root/commit used at creation.
- Build command or extraction logs.
- JDK and classpath.
- Captured files/modules.
- Engine/extractor version.
- Whether the database was updated incrementally or created fresh.
- Query/checker version and config used at analysis time.

### Example with CodeQL CLI

An illustrative workflow:

```bash
# Example creating a fresh database in a separate directory.
codeql database create codeql-db-fresh \
  --language=java \
  --build-mode=manual \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"

# Run a pinned query pack.
codeql database analyze codeql-db-fresh codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-fresh.sarif
```

Options depend on CodeQL CLI, build mode, and project. Query pack names are examples; pin real pack versions. The commands above **were not executed in this lesson**.

Compare old and fresh databases on the same source/dependencies/config:

- If the fresh database has findings, the old database may be stale or had incomplete capture.
- If neither has findings yet rules/source models do not match, the issue may be configuration or rules.
- If the fresh database is incomplete, an empty result cannot be used to conclude safety.

**Creating a fresh database does not fix wrong source/sink models.**

## 9. Cache Keys: Which Inputs Must Participate?

An overly simple cache key like branch name is insufficient to distinguish many states. A branch can move to a new commit; JDK, dependencies, and rule packs can also change.

A more reasonable cache key may include:

```text
hash(
  source snapshot / relevant inputs,
  build scripts and compiler flags,
  JDK/toolchain,
  resolved dependency graph,
  generated-source inputs,
  analyzer/extractor version,
  rule/query/checker revision,
  effective configuration,
  scope and mode
)
```

This is a **design model**, not a mandatory cache key format for Gradle, Maven, CodeQL, or CI providers.

### When Is Invalidation Required?

| Changed Input | Might Cache Need Invalidation? | Reason |
|---|---|---|
| Java source/callee | Yes | Bytecode, call graph, or flow changes |
| Generated source/schema | Yes | Compile output may change |
| JDK/compiler flags | Yes | Bytecode/semantics may change |
| Dependency version | Yes | Method bodies/APIs/models/classpath change |
| Analyzer/extractor version | Yes | IR/extraction semantics may change |
| Rule/query revision | Yes for query result cache | Finding logic changes |
| Source/sink model | Yes | Set of tracked flows changes |
| Exclusions/scope | Yes | Analysis scope changes |
| Baseline revision | Not necessarily for raw analyzer cache; yes for filtered results | Post-processing changes |
| Suppression policy | Not necessarily for raw cache; yes for visible/gate results | Shown/hidden findings change |

Separate **raw analysis** caching from **filtered report** caching so you neither over-invalidate nor retain stale filtered results.

## 10. What Is a Baseline and Why Can It Mask Findings?

A baseline typically stores a set of known findings at a snapshot or analysis run. On new runs, the system compares current findings against the baseline to distinguish old/new findings.

Legitimate purposes:

- Avoid forcing legacy projects to fix their entire backlog before gating new code.
- Focus reviews on new findings.
- Track debt reduction progress.

However, a baseline **is not a safe list**, and does not prove old findings are false positives.

### Example

```text
Baseline at commit A:
  JAVA.SQL.DYNAMIC_QUERY
  UserRepository.java / lookup / sink fingerprint X

Current commit B:
  Same unsafe SQL flow still exists

Baseline matcher:
  Matches fingerprint X

PR display:
  "0 new findings"
```

The result `0 new findings` may be accurate under a new-code policy, yet it does not mean the SQL flow vanished. To know whether code still violates rules, inspect **raw findings and baseline disposition**.

## 11. Overly Broad Baselines: Common Failure Modes

A baseline can mask too much because:

1. Created from an **entire report** without triage.
2. Created from an incomplete scan or only part of the modules.
3. Matcher uses overly broad file/rule keys instead of stable finding identities.
4. Fingerprints collide across multiple findings in the same method.
5. Baseline is regenerated automatically after every scan, absorbing new findings.
6. Branch/commit snapshot is wrong or unclear.
7. A baseline from an older tool/rule pack version is used with new semantics.
8. New findings caused by dependency/model changes are treated as old due to the same anchor.
9. Baseline merged from another branch without reviewing diffs.
10. Baseline filtering is applied before saving raw reports, destroying investigative visibility.

### Signs of a Broad Baseline

- Rate of findings marked existing jumps sharply despite heavy source edits.
- Multiple new findings in the same file/method merge into one old record.
- Raw report has findings while PR summary says no new findings.
- Baseline contains modules/branches outside current scope.
- Baseline timestamp/revision does not match scanned commit.
- After removing the baseline, finding counts surge while no prior raw report was saved.

## 12. Fingerprints and Finding Identity

To recognize findings across runs, systems may compute fingerprints from rule ID, repository-relative path, method/symbol, AST/bytecode location, source/sink or dataflow path, and partial content/anchors.

No fingerprint is perfect for every refactor.

### Collision Example

A method has two sinks:

```java
void search(String first, String second, Statement statement)
        throws SQLException {
    statement.executeQuery("SELECT * FROM users WHERE id = '" + first + "'");
    statement.executeQuery("SELECT * FROM audit WHERE id = '" + second + "'");
}
```

If fingerprints rely only on rule ID + file + method, the two findings can be wrongly merged. An edit fixing the first sink while keeping the second can confuse the baseline matcher.

### Fingerprint Drift Example

Adding comments or refactoring shifts line numbers. If identity relies solely on line numbers, old findings can look like new findings. If identity is too broad, new findings look like old findings.

**The goal is fingerprints stable across meaningless edits yet distinct across independent violations.**

## 13. Distinguishing Raw Findings, Baseline Matches, and Suppressions

A finding can pass through several states:

```text
Analyzer emits raw finding
          |
          v
    Fingerprint match?
       /       \
     yes        no
      |          |
   Existing     New
      |          |
      +----+-----+
           |
           v
    Suppression applies?
       /       \
     yes        no
      |          |
   Suppressed   Visible
                   |
                   v
               Gate policy
```

This diagram is a conceptual model; actual ordering depends on the product. Some systems apply suppressions before baselines or have multiple filter layers.

When triaging, record:

- Raw finding ID/rule/path.
- Baseline match ID and match reason.
- Suppression rule/annotation/file and scope.
- Visible state.
- Gate disposition.

With only the final dashboard, it is very hard to tell **undetected** findings from **filtered** findings.

## 14. Suppression: Narrow Exception or Broad Blindfold?

Suppressions can be useful when findings are verified false positives or controlled accepted risks. However, suppressions must not become a way to make dashboards look clean.

Common forms:

- Suppression annotations on classes/methods/fields.
- Suppression comments on lines or blocks.
- File/package exclusions.
- Rule-level disables.
- Server-side issue dispositions or ignore patterns.
- Waivers in governance systems.

### Java Example with Suppression Annotation

Some analyzers support dedicated annotations, for instance:

```java
@SuppressWarnings("tool-specific-rule-id")
void legacyAdapter() {
    // Code with reviewed finding.
}
```

This is only an example of Java syntax; **not every analyzer understands the same annotations or rule IDs**. Check documentation for the specific tool.

### Why Are Broad-Scope Suppressions Dangerous?

- Suppressing on a class can hide new findings in other methods.
- Suppressing on a package can hide newly added code.
- Disabling a rule across CI can eliminate positive detection.
- Suppressions without expiration can outlive original assumptions.
- Suppressions copied during refactoring can accidentally apply to new code.

## 15. What Should a Suppression Record Contain?

A manageable exception should record:

| Field | Meaning |
|---|---|
| Rule ID | Which rule is affected |
| Finding identity | Specific finding or exact scope |
| Location/scope | Method, expression, file, or module |
| Disposition | False positive, accepted risk, or temporary exception |
| Reason/evidence | Why the exception is valid |
| Owner | Responsible person |
| Approver | Approver per policy |
| Created date | Creation date |
| Expiry/review date | When it must be re-reviewed |
| Tracking issue | Related ticket or action |
| Rule/tool revision | Semantics at decision time |

### Distinguishing Dispositions

- **False positive:** finding does not violate the rule's property within proven scope.
- **Accepted risk:** real violation/risk that the organization conditionally accepts.
- **Temporary exception:** cannot be fixed immediately; needs deadline and plan.
- **Out of scope:** rule was not designed to evaluate that scenario.

Do not relabel accepted risks as false positives just to lower warning counts.

## 16. Finding Hidden Suppressions in Source and Configuration

An inventory workflow:

1. Search for suppression annotations in source.
2. Search for suppression comments in tool syntax.
3. Check file exclusions/ignores.
4. Check disabled rules and severity overrides.
5. Check dashboard issue dispositions and waivers.
6. Compare suppression lists across local, PR, and release profiles.
7. Count suppressions by rule/module/owner/expiry.
8. Find suppressions lacking rationale, owner, or review date.

Example search command in the repository:

```bash
rg -n -i "suppresswarnings|nosec|spotbugs|pmd|ignore|exclude" \
  src config .github
```

This is only a preliminary keyword search; exact suppression syntax depends on the tool. Results may contain many false matches and will not cover server-stored suppressions.

### Do Not Batch-Delete Suppressions

Deleting suppressions without triage can break builds or resurrect thousands of already-reviewed findings. Instead:

- Narrow overly broad suppressions.
- Convert verified false positives into evidence-backed dispositions if supported by the tool.
- Set expirations on temporary exceptions.
- Create tracking tickets for accepted risks.
- Remove suppressions once code is fixed and regressions confirm findings are gone.

## 17. Diagnostic Workflow: Finding Disappeared

Follow this order to avoid changing too many factors at once.

### Step 1 — Confirm Same Code

Compare commit, patches, generated sources, submodules, and working tree. If source differs, align the snapshot first.

### Step 2 — Confirm Same Build Inputs

Compare JDK, compiler flags, dependencies, classpath, profiles, build scripts, and artifact hashes.

### Step 3 — Confirm Analyzer Scanned the Module

Check planned/completed modules, source files/procedures, exclusions, timeouts, and capture logs.

### Step 4 — Inspect Raw Report

Look for the rule ID and location in the report before baseline/suppression. Without a raw report, do not assume the analyzer emitted no finding.

### Step 5 — Check Baseline

Inspect baseline revision, scope, fingerprint matches, and creation time. Check whether current findings were classified as existing.

### Step 6 — Check Suppressions

Search for annotations, ignore patterns, disabled rules, waivers, and server-side dispositions.

### Step 7 — Compare Caches

Check cache keys, cache hits, restore sources, up-to-date tasks, analyzer database timestamps, and input digests.

### Step 8 — Run a Control

Create a separate workspace, check out the exact commit, run a clean build, fresh analyzer database, pinned profile, and disable baseline/suppression or export raw reports via supported modes.

### Step 9 — Compare Results

Compare raw findings, artifact hashes, scope, and completion. Vary only one factor between subsequent runs.

### Step 10 — Identify Root Cause and Fix Guardrails

Fix cache keys/invalidation, baseline matchers, suppression scope, or capture tasks. Add regressions so the bug does not return.

## 18. Diagnostic Workflow: Finding Reappears After Clean Build

Sometimes a clean build makes a finding **appear** where an incremental build had none. This can indicate stale incremental state or missing dependencies.

Check:

- Which source/callee changed?
- Did the compile task run incrementally?
- Do before/after artifact hashes differ?
- Did the analyzer use the right classpath?
- Were summaries/call graphs invalidated?
- Did the clean run add modules/generated sources?
- Did classpath order or dependency resolution change?

### Example

A method initially always returns non-null, and is later changed to potentially return null. The caller does not change:

```java
final class NameProvider {
    static String find(boolean found) {
        return found ? "An" : null;
    }
}

final class NameConsumer {
    static int length(boolean found) {
        return NameProvider.find(found).length();
    }
}
```

If the analyzer caches an old method summary stating `find` is always non-null, it may miss the NPE in the caller. When summaries are regenerated from fresh source, the finding appears.

This is an example of **summary invalidation**. A clean build/analysis is a useful control, yet the root cause remains the dependency between method summary and callee not updating properly.

## 19. Overly Broad Baseline: How to Investigate and Narrow

### Step 1 — Preserve Raw Report

Do not modify the baseline before saving the current report and the baseline revision in use.

### Step 2 — Compare Finding Identity

Inspect rule, path, symbol, sink/source, fingerprint, and other findings in the same method.

### Step 3 — Inspect Baseline Scope

For which branch, module, profile, tool version, and rule pack was the baseline built? Does it cover modules unscanned in the current run?

### Step 4 — Verify Each Group

Separate into:

- Reviewed old findings.
- New findings matched erroneously.
- Unreviewed findings absorbed by the baseline.
- Fixed findings still recorded in the baseline.
- Findings whose locations shifted due to refactoring.

### Step 5 — Create a Controlled New Baseline

Only when the scan is complete and rules/profiles are pinned:

1. Pick a representative snapshot.
2. Export raw findings.
3. Compare old and new baselines.
4. Triage added/removed/matched findings.
5. Have an authorized person review.
6. Record revision, scope, tool version, and rationale.

### Step 6 — Test Against a Positive Control

Create a new fixture with a guaranteed finding. Confirm the baseline does not hide this new finding. This is an essential check before gating with the baseline.

## 20. Overly Broad Suppression: How to Narrow Safely

A package-wide suppression can hide findings across many unrelated classes.

Workflow:

1. Identify all findings currently affected by that suppression.
2. Classify each finding rather than assuming they share the same cause.
3. Move to method/expression-level suppressions if supported by the tool.
4. Record owner, reason, ticket, and expiry.
5. Add a fixture verifying a new finding in the same package is still detected.
6. Remove the suppression once code is fixed and findings leave raw reports.

### Regression Against Suppression Creep

```text
Fixture A:
  Existing reviewed false positive in LegacyAdapter
  Expected: suppressed according to exact exception

Fixture B:
  New unsafe call in another class of the same package
  Expected: visible finding

Fixture C:
  New unsafe call in the same class but another method
  Expected: visible unless the documented scope includes it
```

If Fixture B or C is hidden, the suppression may be broader than policy intends.

## 21. Running Controls Without Destroying Evidence

When a clean/full run is needed, use a separate workspace or fresh checkout. Preserve the original run.

Illustrative recipe:

```bash
# In a clean checkout of the exact commit.
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all

# Gradle example: clean build of identified module.
./gradlew --no-daemon clean :app:classes

# Run configured analyzer task in the project.
./gradlew --no-daemon :app:spotbugsMain
```

Task `:app:spotbugsMain` is only an example; use actual plugins and tasks. To test analyzer database caches, create a fresh database or invalidate per tool instructions; `gradle clean` does not clear all analyzer caches.

### Control Matrix

| Run | Build Output | Analyzer Database/Cache | Baseline/Suppression | Purpose |
|---|---|---|---|---|
| A | Incremental | Reused | Enabled | Reproduce CI results |
| B | Clean | Reused if compatible | Enabled | Test stale build output |
| C | Clean | Fresh | Enabled | Test stale analyzer input |
| D | Clean | Fresh | Raw/no post-filter | Test baseline/suppression |
| E | Clean | Fresh | Enabled | Re-verify final policy |

Not every tool allows disabling baseline/suppression in the same way. If no raw mode exists, export pre-filter logs/issue data or use dedicated fixtures.

### Change Only One Factor at a Time

If Run A differs from Run D in JDK, dependencies, rule pack, cache, and baseline, results will not pinpoint the cause. Hold other factors constant and vary one layer per step.

## 22. Checking CI Cache Keys and Restore Sources

For CI, record:

- Which files/inputs compute the key?
- Do restore keys use overly broad fallback prefixes?
- Is cache shared across branches/PRs?
- Does cache distinguish OS/JDK/tool versions?
- From which job/commit were artifacts restored?
- Does cache save happen before scan/build finishes?
- Are build outputs and analyzer databases stored in the same cache?

### Signs of Wrong Restoration

- High cache hit rate yet artifact hashes do not match the commit.
- One branch receives cache from another branch with different dependencies.
- Cache key contains only OS or branch name.
- Cache is restored yet build tasks do not verify inputs/outputs.
- Analyzer database is shared across commits without updating the source snapshot.

### Guardrails

- Keys must reflect all influential inputs.
- Fallback restores only for safely reusable caches.
- Do not cache baseline-filtered reports unless the baseline is in the key.
- Do not cache analyzer results when rules/models/configs change without key changes.
- Store provenance: cache key, cache producer, source commit, artifact digest.
- Periodically compare incremental runs against clean/full runs.

## 23. Checking Dashboards and Server-Side Profiles

If raw reports are right yet the dashboard differs:

- Check the branch/project/PR being viewed.
- Check whether report upload succeeded.
- Check whether the report was overwritten by another run.
- Check server-side profile and quality gate revision.
- Check severity mapping and new-code definition.
- Check issue states: open, resolved, accepted, false positive, won't fix.
- Check server-side suppression/ignore rules.
- Check sync/indexing time and viewer permissions.

A dashboard can persist issue statuses across scans. “Resolved” in the UI does not necessarily mean the raw analyzer stopped emitting the finding; the issue may have been closed via management status.

## 24. Distinguishing Stale Cache from False Positives / False Negatives

| Observation | Possibility | How to Verify |
|---|---|---|
| Finding disappears only in incremental runs | Stale build/analyzer cache | Clean + fresh database on same commit |
| Raw finding exists, dashboard does not | Baseline/suppression/filter | Compare raw report and dispositions |
| Finding in caller vanishes after editing callee while caller source unchanged | Summary/call graph invalidation | Fresh analysis and dependency trace |
| New finding appears after rule pack upgrade | Semantics/model change | Pin both packs and compare on same database |
| Finding disappears because module excluded | Scope drift | Planned/completed module inventory |
| No findings, incomplete scan | Missing analysis | Do not classify as TN |
| Finding appears on safe fixture | Possibly FP or overly broad model | Check path conditions and ground truth |
| Finding absent on unsafe fixture | Possibly FN or unmodeled source/sink | Check positive control and capture |

**False positives/false negatives describe deviations of results from ground truth within rule scope. Stale caches, scope drift, and incomplete scans are operational causes that can create discrepancies, yet must be identified accurately before labeling.**

## 25. A Small Fixture Set to Prevent Masked Results

When investigating SQL rules, keep at least:

```java
final class CacheAndBaselineFixtures {
    void unsafe(String input, java.sql.Statement statement)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = '" + input + "'";
        statement.executeQuery(sql); // MUST-FIND
    }

    void safe(String input, java.sql.Connection connection)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = ?";
        try (var statement = connection.prepareStatement(sql)) {
            statement.setString(1, input);
            statement.executeQuery(); // MUST-NOT-FIND for SQL syntax rule
        }
    }
}
```

The test harness must identify `input` as an untrusted source. Comments `MUST-FIND` and `MUST-NOT-FIND` are only illustrative markers and do not make the analyzer understand the test on their own.

Add variants:

- `unsafe` through a helper method.
- `unsafe` after `trim()`.
- A second sink in the same method.
- A new sink in another class within the same package as an old suppression.
- A new finding on a branch different from baseline.
- An old finding fixed while still recorded in the baseline.

These variants test **flow, identity, suppression scope, and baseline matching**.

## 26. Investigation Report: Hand-Off Template

A concise report should include:

```markdown
# Investigation: finding disappeared

**Finding:** JAVA.SQL.DYNAMIC_QUERY
**Location:** module/repository/UserRepository.java
**Last seen:** commit EXAMPLE_COMMIT_A
**Not visible:** commit EXAMPLE_COMMIT_B

## Ground truth
Unsafe SQL concatenation remains in current source.

## Evidence
- Current commit and working tree:
- Build command and JDK:
- Dependency/classpath digest:
- Class/JAR digest:
- Analyzer and rule-pack revision:
- Cache key/hit/producer:
- Database/source snapshot:
- Scan scope and completion:
- Raw finding:
- Baseline match:
- Suppression/disposition:

## Reproduction
Exact command and workspace requirements:

## Root cause
Confirmed / suspected / unknown, with evidence.

## Fix
Cache invalidation / baseline correction / suppression narrowing /
scope correction / analyzer model correction.

## Regression
Positive fixture, negative fixture and CI guardrail.

## Owner and follow-up
Owner, tracking issue and review date.
```

Record unknown fields as `UNKNOWN`, without guessing. If no raw report exists, explicitly note this evidence limitation.

## 27. CI Guardrails to Prevent Recurrence

### Cache Guardrails

- Cache keys reflect source/build/JDK/dependency/analyzer/rule/config inputs.
- Artifacts carry provenance and hashes.
- Analyzer tasks depend on the right compile/extraction tasks.
- Periodic clean/full checks exist.
- Incomplete/timeouts are never turned into PASS.

### Baseline Guardrails

- Created only from `COMPLETE` scans with verified scope.
- Pin rule/profile/tool versions and source snapshots.
- Review finding diffs before updating.
- Never automatically absorb all new findings.
- Test positive controls so baselines do not mask new bugs.

### Suppression Guardrails

- Clear rule/finding/scope.
- Reason, owner, approver, and expiry/review date.
- Broad suppressions require review.
- Add fixtures proving new findings remain visible.
- Periodically review expired waivers.

### Report Guardrails

- Store raw reports and filtered reports separately if supported by the tool.
- Display raw/existing/suppressed/visible/gating counts.
- Record scan scope, completion, and skipped modules.
- Record effective config and revision.
- Link reports to commit/job/artifact.

## 28. Self-Check Exercises

For each scenario, identify the **potential fault layer**, **evidence to collect**, and **control test**.

### Exercise A — Finding Vanishes While Source Unchanged

An SQL injection finding existed in run A, yet is absent on the run B dashboard. List at least five possible causes.

### Exercise B — Clean Build Restores Finding

Incremental build misses NPE, clean build reports NPE on the same commit. What does this suggest?

### Exercise C — Raw Finding Still Exists

Raw SARIF contains the finding, yet PR summary reports 0 new. Which layers need inspection?

### Exercise D — Cache Key Uses Only Branch

Why is a cache key based on branch name unsafe?

### Exercise E — JDK Changes

Source did not change, yet JDK/compiler changed. Why can class outputs or analyzer results change?

### Exercise F — Baseline from Partial Scan

A baseline was created when 4/12 modules were skipped. Can it serve as a full-repository baseline?

### Exercise G — Overly Broad Fingerprint

Fingerprints include only rule ID, file, and method. A method has two independent SQL sinks. What risk arises?

### Exercise H — Line-Number-Only Fingerprint

Adding comments shifts line numbers, causing findings to be treated as new. Why?

### Exercise I — Package-Wide Suppression

A package-wide suppression was created for one FP. Later a new dangerous sink appears in another class. What can happen?

### Exercise J — Rule Disabled on Server

The config file in Git enables the rule, yet the dashboard shows zero findings. What should be checked?

### Exercise K — Old Analyzer Database

A CodeQL database was built at commit A and queried at commit B. When can results fail to reflect B?

### Exercise L — Build Output Cache

The analyzer reads old class files. JAR hash matches run A while current source differs. Which provenance is needed?

### Exercise M — Baseline Absorbs New Finding

A new finding shares the same method and rule as an old finding, and the baseline matcher marks it existing. How do you investigate?

### Exercise N — Expired Suppression

An accepted-risk waiver expired, yet the dashboard still hides the finding. What needs checking?

### Exercise O — Incomplete Scan

The scanner times out after scanning part of the modules yet exits with code 0. How should the gate handle this?

### Exercise P — Deleting All Caches

Why can clearing caches at the very start destroy evidence needed for root-cause analysis?

### Exercise Q — Clean Build Differs from Clean Analyzer Database

Which two different layers do these two actions test?

### Exercise R — False Positive or Stale Result?

A finding cannot be reproduced after a clean scan, yet an old raw report has the path. Is that enough to conclude FP?

### Exercise S — Positive Control Masked by Baseline

A new unsafe fixture does not appear in PRs because of a baseline match. Which guardrail must be added?

### Exercise T — Investigating Local vs CI Divergence

List at least eight facts to compare in order to reproduce results.

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | Stale build/analyzer cache, baseline, suppression, reporting filter, scope drift, incomplete scan, changed rule/config/version. Check raw report and completion first. |
| **B** | Incremental compiler/task dependencies or analyzer summaries may not invalidate properly. Compare task logs, artifact hashes, and fresh analysis. |
| **C** | Baseline matcher, fingerprint, suppression, changed-code filter, severity/gate policy, and branch/PR identity. |
| **D** | The same branch name spans multiple commits, JDKs, dependencies, tools/rules/configs; key fails to distinguish inputs affecting output. |
| **E** | Compiler/toolchain and class libraries can alter bytecode, method resolution, language semantics, and analyzer models. |
| **F** | **No.** A partial baseline does not represent full scope; scan fully and review raw findings before creating a baseline. |
| **G** | Two sinks may merge; fixing one sink can cause the matcher to treat the remaining finding as existing or mistakenly gone. |
| **H** | Line numbers are physical positions that shift easily on comments/refactors; fingerprints need appropriate symbol/semantic location/flow. |
| **I** | The suppression can hide the new sink in another class. Narrow scope and add a positive control in the same package. |
| **J** | Effective server profile, CLI overrides, branch profile, disabled rules, scope, raw report, and upload job. |
| **K** | Database contains source/extraction from A; if source/build/dependencies changed at B without updating the database, queries run on stale data. |
| **L** | Need commit/source digest, build command, JDK, dependencies/classpath, task/cache provenance, artifact hash, and artifact-producing job. |
| **M** | Compare raw path/source/sink, finding identity, baseline revision, fingerprint algorithm, and scope; create a two-sink fixture to test the matcher. |
| **N** | Check expiry enforcement, timezone, server-side state/cache, rule disposition, and policy sync; verify owner/approval. |
| **O** | **INCOMPLETE/FAIL**, not PASS despite exit code 0; check completion metadata and fail the gate when required modules/rules were not analyzed. |
| **P** | Clearing caches erases cache keys, producers, stale artifacts, and ability to reproduce invalidation bugs; preserve evidence before cleaning. |
| **Q** | Clean build tests build output/compiler state; clean analyzer database tests extraction/index/IR/summary cache. |
| **R** | **Insufficient.** Check ground truth, source snapshot, rules/models/scope, and runtime conditions; may be a stale result or different model. |
| **S** | Positive controls must be checked against raw findings before baselines; add tests confirming baselines do not hide new findings and review baseline diffs. |
| **T** | Commit/dirty state, JDK, build tool/command, dependencies/classpath, artifact hash, analyzer version, rules/config, scope/completion, cache key/producer, raw report, baseline, and suppression. |

## 29. Incident Closure Checklist

Before closing a “finding disappeared” ticket:

1. Confirmed exact source snapshot and working tree?
2. Identified artifacts/class files read by the analyzer?
3. Cross-checked JDK, compiler, dependencies, and classpath?
4. Checked cache keys, cache hits/producers, and invalidation?
5. Checked analyzer database/extraction timestamps and source snapshots?
6. Confirmed modules/files/rules were actually analyzed?
7. Checked `COMPLETE`/`INCOMPLETE`/timeout/skip status?
8. Inspected raw report before baseline/suppression?
9. Verified baseline revision, scope, and fingerprint matching?
10. Audited suppressions/waivers, owner, reason, and expiry?
11. Re-ran on a clean workspace with pinned inputs?
12. Varied one factor at a time to isolate root cause?
13. Created appropriate positive controls and negative controls?
14. Fixed guardrails/cache keys/baselines/suppressions at the right layer?
15. Saved logs, reports, manifests, and artifact provenance?
16. Verified the finding is gone from raw analysis after fixing code (if fixing a bug)?
17. Ensured new findings within the same scope are still detected?
18. Documented root cause, owner, and recurrence prevention?

**Key Takeaways:** Caches speed up analysis, baselines help manage legacy debt, and suppressions handle exceptions; all three can obscure results if scope or identity is unclear. When a finding disappears, check along **source → build artifact → analyzer input → raw finding → baseline/suppression → dashboard/gate**. Only close an issue with evidence that the finding **is fixed, no longer violates the rule, or is governed by a clearly scoped and time-bounded exception**; never treat an empty report or green dashboard as complete proof.

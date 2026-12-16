# Divergent Results Between IDE and CI

In a continuous inspection workflow, developers typically receive feedback from two places: the IDE on their local workstation and the CI pipeline on the server. The IDE can warn immediately while typing or saving a file; CI analyzes checked-out sources in a managed build environment and may use results to decide the Quality Gate. Sometimes a snippet triggers no warning in the IDE while CI flags an error, or the IDE shows a finding absent from CI.

This discrepancy does not necessarily mean either tool is broken. The two environments may run different analyzer versions, rule profiles, parameters, file scopes, dependencies, build artifacts, or baselines. The IDE may also run lightweight analysis on open files, whereas CI analyzes the entire project alongside bytecode and dependency classpaths. Without comparing on the same revision under matching conditions, teams easily jump to wrong conclusions.

The diagnostic goal is to classify which category the discrepancy falls into, reproduce it with evidence, and bring configurations into an explainable state. The IDE should provide fast feedback during development; CI should enforce the team-agreed configuration and policy on commits/PRs. When both environments are deliberately aligned, developers can resolve issues before pushing and avoid surprises at the Quality Gate.

## 1. Distinguishing Roles of IDE and CI

IDE and CI serve related purposes, yet do not necessarily perform the same kind of work.

| Aspect | IDE | CI |
|---|---|---|
| Timing | While writing, saving, or reviewing code | After pushing, opening/updating a PR, or running a pipeline |
| Source | May include unsaved edits and open files | Checked-out deterministic revision from repository |
| Scope | Often prioritizes current file or imported projects | Usually analyzes all in-scope modules/projects |
| Runtime | Runtime and plugins installed on developer machine | Pipeline runtime, runner/container, and plugins |
| Build context | May use IDE project model or build import | Usually uses build wrappers/tasks configured in CI |
| Rules/profile | May be local profile or server-synced profile | Profile and policy configured for pipeline/project |
| Baseline | May have none or use local state | May use branch, PR target, or new-code baseline |
| Output | Highlights, inspection panel, quick fixes | Reports, PR annotations, status checks, and Quality Gate |
| Authoritativeness | Helps developers detect issues early | Usually enforces published merge/release policy |

An IDE can run multiple analysis sources simultaneously: built-in IDE inspections, third-party plugins, language servers, formatters, or organization analyzers. Therefore, pinpoint exactly which component emitted the warning under comparison. Never assume every underline in the editor comes from the same analyzer running in CI.

### Fast Feedback and Consistent Policy

A practical model is:

- The IDE provides fast feedback close to the code being written.
- CI runs full checks on the commit and generates traceable results.
- Profiles, rules, and versions are synchronized as closely as tools support.
- Intentional differences are documented clearly—e.g., the IDE running a lighter rule set to minimize latency.
- The Quality Gate is evaluated per published policy, independent of individual local workstation state.

## 2. Identifying the Discrepancy Type Before Investigating

First, identify the exact symptom:

| Symptom | Example | First investigation direction |
|---|---|---|
| IDE silent, CI reports | CI finds a null dereference in a module | Analyzer version, build metadata, scope, and rule profile |
| IDE reports, CI silent | IDE underlines a code smell, CI has no finding | Inspection source, rule activation, file scope, and CI analysis completeness |
| Same finding, different severity | IDE shows Major, CI shows Critical | Severity mapping and profile parameters |
| Same finding, different location | IDE points to method, CI points to argument | Parser, source mapping, line/column conventions |
| Same file, different finding count | IDE reports one occurrence, CI reports three | File scope, whole-project analysis, and duplicate handling |
| Finding disappears after push | Local warns, CI clean | Unsaved edits, commit SHA, exclusions, and build inputs |
| IDE clean after switching branch | Old findings vanish from editor | Branch context, cache, baseline, and project re-import |
| Quality Gate fails, IDE shows no warning | Gate fails on coverage or duplication | Gate metrics, report import, and new-code definition |

Record a concrete example before editing configuration. A report saying "IDE and CI don't match" is too vague to diagnose; include file, rule, location, revision, and timestamp.

## 3. Confirming the Source Revision Being Compared

This comes first because the IDE typically holds uncommitted work state while CI analyzes a specific commit.

Check:

- Is the IDE open to the right repository and branch?
- Are there unsaved file changes?
- Are there staged or unstaged changes?
- Which commit SHA is the PR pipeline analyzing?
- Did CI check out a merge commit, head commit, or synthetic merge ref?
- Is the local branch at the same commit as the CI revision?
- Are there generated sources or build-produced files the IDE has not seen?

If the IDE is analyzing content newer or older than the CI commit, divergent results are predictable. Commit/stash changes as needed or check out the exact revision to reproduce.

### Collecting Revision Metadata

Example Git commands:

~~~bash
git status --short
git branch --show-current
git rev-parse HEAD
git rev-parse origin/main
git diff -- src/main/java/example/PaymentService.java
~~~

Commands illustrate a Git repository. For PRs, read head SHA and merge SHA from the CI provider to know which exact revision the pipeline checks. Never assume CI always runs on the head commit; some systems create a merge ref to validate integration with the target branch.

## 4. Comparing Analyzer and Plugin Versions

IDE and CI may use two different analyzer versions. Parser or rule implementation changes can make a finding appear, disappear, or shift location.

Record:

- Analyzer engine version.
- Language plugin version.
- IDE plugin version.
- Scanner CLI or build plugin version.
- Runtime/JDK required by the analyzer.
- Rule engine or metadata version if published.
- Report exporter/importer version.

Do not look solely at the IDE's own version. An IDE plugin may download its own analyzer engine or connect to a server for profiles; CI may run another scanner plugin. Identify the version actually executing the rules.

### How to Check

1. Open analyzer initialization logs in the IDE and note loaded versions.
2. Open CI logs and note scanner, plugin, and language analyzer versions.
3. Compare release notes between the two versions.
4. Check whether rules changed logic, parser, or fingerprint behavior.
5. Where needed, run the same commit using the same version in both environments to isolate the cause.

If two versions cannot be aligned due to plugin or platform constraints, document that as an intentional difference and designate CI as the authoritative source of policy enforcement.

## 5. Comparing Quality Profiles and Rule Parameters

Matching profile names do not guarantee identical configuration contents. A profile may have been updated on the server while the IDE has not synced, or the IDE project may be bound to a different profile than the CI project.

Check:

- Do project keys or project identities match?
- Are the language and assigned profile right?
- Is the rule active in both places?
- Do rule parameters match?
- Is severity overridden?
- Does the profile inherit from a parent profile?
- Are custom rules or organization rules loaded in only one environment?
- When did the IDE last sync profiles?

### Example

Suppose a rule detecting methods with too many branches is configured as:

| Setting | IDE | CI |
|---|---:|---:|
| Rule active | Yes | Yes |
| Threshold | 12 | 8 |
| Severity | Major | Critical |

A method with 10 branches will not trigger in the IDE yet will be flagged Critical by CI. This is a configuration difference, not an unstable analyzer. Align threshold and severity, or document why the two places use different policies.

### Checking Sync Status

If the platform supports connected mode or profile synchronization:

- Confirm the IDE connects to the right server/tenant.
- Confirm exact project mapping.
- Re-sync profiles per plugin instructions.
- Check sync logs and last-sync timestamp.
- Confirm profile version or checksum if provided by the platform.

Do not assume the IDE uses the latest profile simply because the user is signed into the server.

## 6. Checking File and Project Scope

IDE and CI may not analyze the same set of files.

Common causes:

- IDE analyzes only open files or imported modules.
- CI analyzes all modules, including files not open in the IDE.
- A file lies under a source root in CI yet is marked generated/excluded in the IDE.
- Test sources are analyzed in one environment and excluded in the other.
- Vendor/generated code is excluded in the IDE yet included in CI.
- Exclusion patterns use different relative base paths.
- Multi-module project is not fully imported into the IDE.
- CI uses a separate module profile or project key.

### Listing Analyzed Files

For each environment, try to obtain:

- Count of discovered files.
- Source roots and test roots.
- List of excluded files.
- List of analyzed modules.
- Generated or vendor files counted in scope.
- Analysis errors or skipped files.

Compare file and module counts before comparing finding counts. If CI analyzes 1,200 files while the IDE analyzes 300, differing total finding counts are expected.

### Exclusions Must Be Controlled

Exclusions can apply by path, rule, file type, or module. A pattern working on Linux may fail to match Windows paths if path normalization differs. Record patterns, roots, and OS when investigating.

Never add broad exclusions just to force both results to match. Before excluding files, confirm they are genuinely generated/vendor/test code and backed by policy.

## 7. Checking Build Context, Bytecode, and Dependency Classpath

Some analyzers require build outputs or semantic models to understand code accurately. The IDE may parse syntax while lacking full type, overload, generic, annotation processor, or framework information. CI may perform a full build and catch issues visible only with bytecode/classpath.

Check:

- Did builds succeed in both environments?
- Has the IDE re-imported the Maven/Gradle project?
- Are build JDKs identical?
- Are compiler flags and language levels identical?
- Did annotation processors run?
- Is the dependency classpath complete and version-matched?
- Were generated sources created and included in analysis?
- Does CI use a different build profile than the IDE?
- Were any modules skipped or failed to build while the scanner still ran?

### Java/Maven

The IDE may rely on an earlier imported project model while CI invokes the Maven Wrapper with a different profile. Compare:

- Maven Wrapper version.
- JDK and compiler source/target/release.
- Active Maven profiles.
- Dependency tree and plugin versions.
- Source/test roots.
- Generated source directories.
- Build outcomes and class file locations.

Example commands to capture environment state:

~~~bash
./mvnw -version
./mvnw -q help:active-profiles
./mvnw -q dependency:tree
./mvnw clean verify
~~~

Commands may require plugins or repository access. Do not run commands that alter dependencies or profiles without understanding their impact; during diagnosis, save outputs and compare active configurations.

### Java/Gradle

Check Gradle Wrapper, JDK, toolchains, active tasks, dependency locking, and source sets. The IDE may hold a stale Gradle model while CI resolves dependencies against a new lockfile.

~~~bash
./gradlew --version
./gradlew projects
./gradlew dependencies
./gradlew clean test
~~~

Do not compare Gradle versions alone. The same version can still yield different build graphs if properties, environment variables, init scripts, or dependency repositories differ.

## 8. Checking Runtime and Operating System Environment

IDEs usually run on developer machines, whereas CI runs inside containers or runners. Environment differences can alter parsers, path mapping, locales, or dependency resolution.

Factors to record:

- Operating system and architecture.
- JDK/runtime version and vendor.
- Locale, encoding, and line endings.
- Environment variables affecting build/analyzer.
- Proxy, registry, and mirror configurations.
- Filesystem case sensitivity.
- Container image digest.
- Memory/CPU limits.
- Working directory and repository root.

For example, a file referenced with inconsistent casing may work on a case-insensitive filesystem yet fail on a Linux runner. Absolute workspace paths can also break report mapping if the importer expects repository-relative paths.

Never manually edit reports to patch source paths or encodings so results match. Find the source of divergence and fix report generation or mapping configuration.

## 9. Distinguishing Live Inspection from Full Analysis

An IDE can analyze open files incrementally as you type. Results may omit:

- Full project dependency graphs.
- Interprocedural data flow.
- Cross-file references.
- Build-generated sources.
- Test/build context.
- Rules that run only during full project scans.
- Branch/PR baselines and finding history.

CI typically performs a full analysis or a pipeline-configured incremental scan. A rule may be excluded from live mode due to high cost while running in full scans.

When the IDE stays silent and CI reports an issue, check whether the rule supports local/live analysis. If not, note that the rule evaluates only in CI and ensure developers know how to inspect PR results.

Conversely, the IDE may have built-in inspections such as typos, formatting, or code style outside CI's Quality Profile. Those warnings do not necessarily need to appear in CI.

## 10. Checking Baseline, Branch, and New-Code Definition

IDE and CI may evaluate findings against two different baselines.

Concepts to distinguish:

- **Current source state:** code currently present.
- **Branch baseline:** branch comparison reference.
- **PR target branch:** destination branch used to determine PR changes.
- **New-code period:** timeframe or revision used to define new code.
- **Issue history:** findings already present or triaged in previous scans.

A finding may appear in the IDE as a project finding yet be classified by CI as legacy because it predates the baseline. Conversely, a finding can become new code in a PR due to a different target branch or baseline.

Check:

- Which branch is the IDE analyzing?
- Did CI check out head SHA or merge SHA?
- Is the PR target branch right?
- Is the new-code definition reference branch, date, or previous version?
- Did baseline analysis fetch full Git history?
- Is finding history/fingerprint synchronized?

Do not reset baselines merely to make IDE and CI results look identical. Baselines are policy and require managed history.

## 11. Checking Suppressions, Exclusions, and Finding Status

A finding may be hidden in the IDE or CI due to different suppressions.

Common mechanisms:

- Source code suppression annotations.
- Analyzer comment suppressions.
- Local IDE inspection suppressions.
- Project-level exclusions.
- Server-side accepted issues or false-positive states.
- Baseline filtering.
- Rules disabled in profile.

Verify whether suppressions apply to the same rule ID and same scope. A local IDE suppression does not automatically take effect in CI; a server-side accepted issue may not sync to the IDE if project mapping is wrong.

### Do Not Confuse Suppression with Remediation

Suppression changes only how a finding is displayed or evaluated. It does not prove source code was fixed. When comparing two environments, note:

- Does the finding exist in the raw report?
- Was the finding filtered/suppressed after generation?
- Who created the suppression and why?
- Is the suppression scoped to file, rule, project, or specific finding?
- Has an exception expired or been revoked?

If a finding exists in CI's raw report yet does not appear on the dashboard, investigate the importer and issue status rather than concluding the scanner missed it.

## 12. Checking Caches and Stale Analysis Data

Both IDE and CI may use caches for speed. Mis-scoped or improperly invalidated caches can produce stale results.

Relevant caches include:

- IDE project/index cache.
- Analyzer incremental cache.
- Build cache.
- Dependency cache.
- CI workspace reuse.
- Server-side analysis cache.

Investigation steps:

1. Record run ID, commit, and cache keys if available.
2. Confirm the cache was built from the same revision, tool version, and profile.
3. Run once with caching disabled per tool documentation.
4. Compare raw reports and analyzed files.
5. If results differ only when cached, inspect cache invalidation or keys.

Do not wipe all caches right at the start. Clearing caches destroys evidence and slows investigation. Run a controlled comparison after preserving current state.

## 13. Checking Report Generation and Import

The scanner may generate an accurate report while upload/import fails or drops part of the findings.

Check:

- Did the scanner exit successfully?
- Was the report generated from the right run?
- Are report format and schema version supported?
- Were results dropped due to path or rule mapping?
- Does the importer handle multiple runs or multiple modules?
- Were there payload size errors, timeouts, or rate limits?
- Were findings deduplicated against older findings?
- Does the dashboard display raw results or canonical issues?

Distinguish states:

| Status | Meaning |
|---|---|
| Scanner success, report generated | Analyzer produced the artifact |
| Upload failed | Artifact did not reach consumer |
| Import failed | Consumer could not parse artifact |
| Partial import | Subset of results accepted |
| Imported but unmapped | Results accepted but not attached to right file/project/commit |
| Imported and filtered | Findings present in source, filtered by policy/suppression |
| Fully evaluated | Scope and report confirmed complete |

Missing reports or import errors must be marked Error/Not evaluated. Never treat zero findings on a dashboard as clean proof without knowing the report imported completely.

## 14. Step-by-Step Discrepancy Reproduction Process

A structured diagnostic flow:

1. Pick one specific finding or file exhibiting discrepancy.
2. Record repository, branch, commit SHA, and working tree state.
3. Identify the warning source in IDE and CI.
4. Record analyzer/plugin/runtime versions in both.
5. Compare Quality Profile, rule ID, severity, and parameters.
6. Compare project scope, source roots, and exclusions.
7. Check build outputs, dependency classpath, and generated sources.
8. Check baseline, branch context, and suppressions.
9. Save raw reports/logs and confirm import completeness.
10. Run a controlled comparison on the same commit with known config.
11. Classify the cause and identify needed changes.
12. Re-verify with a new PR or run carrying full metadata.

### Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A[IDE and CI give different results] --> B{Same commit and source state?}
    B -- No --> C[Check out same revision and save diff]
    B -- Yes --> D{Same analyzer/profile/rule params?}
    C --> D
    D -- No --> E[Align versions and profiles or document difference]
    D -- Yes --> F{Same scope/build/classpath?}
    E --> F
    F -- No --> G[Compare modules, exclusions, and build context]
    F -- Yes --> H{Same baseline/suppression/cache?}
    G --> H
    H -- No --> I[Inspect baseline, state, and cache]
    H -- Yes --> J{Identical raw reports?}
    I --> J
    J -- No --> K[Investigate engine/runtime or live-vs-full mode]
    J -- Yes --> L[Investigate import, mapping, dedup, and UI]
    K --> M[Document cause and re-verify]
    L --> M
~~~

## 15. Root Cause and Remediation Matrix

| Cause category | Symptom | Remediation |
|---|---|---|
| Source revision | Local file differs from CI commit | Check out exact SHA or commit changes before comparing |
| Analyzer version | Rule output shifted after upgrade | Pin/synchronize versions or document intentional deltas |
| Quality Profile | Active rules/thresholds/severity differ | Synchronize profiles and parameters |
| Project scope | Analyzed file/module counts differ | Fix project mapping, source roots, and exclusions |
| Build context | CI has bytecode/classpath, IDE lacks it | Refresh build model and run prerequisite build |
| Runtime/environment | Different JDK, OS, encoding, or paths | Standardize toolchain and path mapping |
| Analysis mode | IDE live inspection vs. CI full scan | Clarify scope and check rule mode support |
| Baseline/branch | New/legacy classification differs | Align branch context and reference |
| Suppression | Finding exists in raw report yet hidden | Inspect suppression scope and audit trail |
| Cache | Results change on clean run | Fix cache key/invalidation |
| Report/import | Raw report has finding, dashboard misses it | Fix schema, importer, path mapping, or dedup |
| Quality Gate | Gate fails despite zero IDE issues | Inspect metrics, thresholds, and report completeness |

## 16. Example: IDE Silent Yet CI Detects Error

A developer opens PaymentService.java. The IDE shows no warning on a code path that can dereference null. Upon pushing a PR, CI reports a reliability finding on that same method.

Investigation shows:

1. The IDE uses an older analyzer plugin than CI.
2. CI builds the project with Maven Wrapper and has full bytecode.
3. The IDE had not refreshed its dependency model after a module was added.
4. The rule uses cross-module semantic analysis, which does not run in live file inspection.

The team confirms the finding by checking out the exact commit, refreshing the Maven project, and running a full local analysis with a matching analyzer version. The finding appears. The cause was not code changing after push, but differences in engine/build context and analysis mode.

Remediation:

- Synchronize analyzer/profile in the IDE if supported by the plugin.
- Add guidance to refresh/build prior to running full local scans.
- Document that cross-module rules are confirmed only during full analysis.
- Retain CI as the official Quality Gate enforcement point.

## 17. Example: IDE Warns Yet CI Has No Finding

A developer sees the IDE warn about an unused variable. CI reports no matching finding.

Investigation:

1. The warning comes from the IDE's built-in inspection, not the organization's analyzer plugin.
2. That rule is not enabled in the CI Quality Profile.
3. CI excludes test/generated sources from scope while the IDE checks the open file.
4. CI's raw report contains no corresponding rule ID.

Conclusion: the two environments use two different rule sets and scopes. The team keeps the local inspection for style guidance while placing only policy-significant rules into the CI profile. If uniform results are desired, select equivalent rules and verify false positives before enabling.

## 18. Example: Same Finding with Different Severity

The IDE shows a code smell as Major, whereas CI reports Blocker. Rule ID and location match.

Possible causes:

- Severity was overridden in the CI Quality Profile.
- IDE has not synced the updated profile.
- CI applies severity mapping per organizational policy.
- Different rule parameters place the finding into a higher-severity category.

Do not alter code solely to silence the severity difference before understanding policy. Compare rule metadata and profile versions, then establish which level is canonical. If CI severity governs the Quality Gate, communicate clearly so developers know the impact before opening PRs.

## 19. IDE and CI Using Connected Mode or Server Profiles

Some platforms support connected mode so the IDE pulls rules/profiles or issue states from the server. This reduces drift but does not automatically guarantee identical results.

Check:

- Is the IDE connected to the right server and project?
- Does the user have read access to the project/profile?
- Does the project key map to the right repository/module?
- Does the synced profile match the language and branch?
- Is the IDE's analyzer engine the same or a compatible version?
- Which rules execute locally versus server-side only?
- Is local issue state synchronized?
- Is there a stale profile cache or connection error?

Connected mode can sync part of the configuration, yet the IDE may still use a different engine or scope due to platform constraints. Rely on logs and version-specific docs rather than inferring parity from a "Connected" status indicator.

## 20. Choosing the Authoritative Source of Results

When IDE and CI still differ, the organization must define which source is authoritative for each decision.

A common policy:

- IDE provides fast feedback and may include personal inspections.
- CI validates pushed revisions and enforces the Quality Gate.
- The quality platform server stores issue history, profiles, gates, and project reports.
- Raw reports and run metadata serve as investigation evidence.
- Issue trackers manage remediation tasks and owners, not finding evidence.

This does not mean every IDE warning can be ignored. Developers should check whether warnings tie to organizational rules or real defects. However, merge/release decisions must rely on published CI policy and complete analysis data.

If CI fails to analyze all modules or reports error out, the status must be Error/Not evaluated per policy; never use a clean IDE view as substitute proof for an incomplete CI run.

## 21. Documenting and Reporting the Discrepancy Cause

Once resolved, create a diagnostic record so the team does not re-investigate from scratch next time.

Recommended fields:

- Incident/diagnostic ID.
- Repository, module, branch, and commit SHA.
- File, rule ID, and finding identity.
- IDE/plugin/analyzer versions.
- CI scanner/plugin/runtime versions.
- Quality Profile/Gate versions.
- Project scope, source roots, and exclusions.
- Build/classpath metadata.
- Baseline and suppression context.
- Raw report/log references.
- Root cause and confirming evidence.
- Configuration or code changes made.
- Verifier and verification timestamp.

### Example Diagnostic Record

~~~yaml
diagnostic:
  id: IDE-CI-017
  repository: payment-service
  commit: "<commit-sha>"
  symptom: "IDE silent, CI reports null dereference"
  root_cause:
    - "Outdated IDE analyzer version"
    - "IDE lacked semantic model of dependent module"
  evidence:
    ide_run: "ide-analysis-<id>"
    ci_run: "ci-analysis-<id>"
    rule_id: "JAVA-NULL-04"
  resolution:
    - "Updated plugin and refreshed project model"
    - "Ran full local analysis on same commit"
  verified: true
~~~

This structure is illustrative. Never include sensitive source code, secrets, or customer data in diagnostic records.

## 22. Preventing Recurring Discrepancies

After identifying the cause, improve workflows to avoid repeats:

- Pin analyzer/plugin versions or follow a clear upgrade cadence.
- Synchronize Quality Profiles and store versions/snapshots.
- Maintain a single canonical project configuration in the repository.
- Standardize build wrappers, runtimes, and dependency locking.
- Document source roots, exclusions, and generated code policies.
- Instruct developers to refresh project models after dependency/module changes.
- Verify report completeness and import status in CI.
- Print analyzer/profile versions in CI logs and dashboards.
- Maintain a diagnostic playbook for common discrepancy types.
- Announce rule/profile changes that impact developers.

Do not force IDE and CI to match by disabling rules or excluding files broadly. The goal is clarifying differences and syncing what matters while keeping the IDE's fast feedback and CI's thorough policy enforcement.

## 23. IDE and CI Diagnostic Checklist

### Source and Revision

- [ ] IDE and CI analyze the same repository, branch, and commit SHA.
- [ ] No unsaved changes or local diffs alter the source.
- [ ] Confirmed whether CI uses head commit or merge commit.
- [ ] Files and modules share the same generated/source state.

### Toolchain and Rules

- [ ] Recorded analyzer engine, IDE plugin, and CI scanner versions.
- [ ] Compared Quality Profile, active rules, severities, and parameters.
- [ ] Confirmed IDE syncs to the right server/project if using connected mode.
- [ ] Determined whether the rule supports live analysis or full scan only.

### Scope and Build

- [ ] Source roots, test roots, module scope, and exclusions are equivalent.
- [ ] Build tool, JDK/runtime, and dependency classpath compared.
- [ ] Generated sources and annotation processors handled properly.
- [ ] Analyzed file/module counts and analysis errors inspected.

### Baseline, Cache, and Reports

- [ ] Branch baseline/new-code definition matches or differences are explained.
- [ ] Suppressions, accepted issues, and local inspection settings checked.
- [ ] Cache keys and incremental analysis state verified.
- [ ] Raw reports, upload/import status, and dedup behavior checked.
- [ ] Error/Not evaluated states not interpreted as zero findings.

### Conclusion and Prevention

- [ ] Specific finding/file and reproduction evidence captured.
- [ ] Root cause classified rather than merely writing "IDE differs from CI."
- [ ] Authoritative result source confirmed for the Quality Gate.
- [ ] Configuration changes have owners and history.
- [ ] Reran on same commit and verified results.
- [ ] Diagnostic record or guidance updated.

## 24. Practical Principles

- Start by confirming identical source revision and working tree state.
- Pinpoint exact inspection sources in the IDE and analyzers running in CI.
- Compare versions, Quality Profiles, rule parameters, and project mappings.
- Check scope, source roots, exclusions, generated code, and module coverage.
- Cross-check build outputs, JDK, dependency classpath, and environment.
- Distinguish live inspection from full project analysis.
- Check branch baselines, suppressions, caches, and issue history.
- Compare raw reports with import/dashboard results before drawing conclusions.
- Never treat missing findings or empty reports as fixed if modules were not fully analyzed.
- Use CI to enforce published merge/release policy; use the IDE for early feedback.
- Record root causes and re-verify on the same commit after fixes.

Divergent results between IDE and CI typically originate from revision, analyzer/profile, scope, build context, baseline, or report pipeline differences. By gathering accurate metadata, comparing on the same commit, and inspecting layer by layer, teams can pinpoint discrepancies cleanly instead of disabling rules or excluding files just to make two screens look alike. The goal is local feedback fast enough to help and CI complete and consistent enough that Quality Gate decisions remain trustworthy.
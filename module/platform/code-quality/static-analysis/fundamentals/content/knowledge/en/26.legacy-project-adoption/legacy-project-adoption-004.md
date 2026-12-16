# Using a Baseline or Comparison Mechanism Suited to the Tool

When introducing static analysis into a Java project that has existed for many years, the first scan often produces a very large list of alerts. It contains real bugs, alerts needing investigation, known issues, duplicate findings, and warnings no longer relevant to current code. Requiring the team to fix everything before enabling CI may delay tool adoption indefinitely. Ignoring all old results causes the team to miss opportunities to catch new bugs in changing code.

A practical approach is **establishing a baseline** or using a **result comparison mechanism** suited to the analyzer. A baseline records the known state at a defined milestone; subsequent scans are compared against that milestone to identify new findings, disappeared findings, and changed findings. Thus, the team can control the quality of new code while gradually paying down old technical debt.

The lesson **"Using a Baseline or Comparison Mechanism Suited to the Tool"** belongs to the **Legacy Project Adoption** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module focuses on static analysis principles for Java source code and bytecode, control flow, data flow, abstract interpretation, bug-detection rules, and security risks; it also teaches how to read alerts, recognize false positives, and integrate analyzers into IDEs, builds, and CI.

The goal is not to make the alert list disappear. The goal is to establish a process that can clearly answer: **which issues already existed at the initial milestone, which issues newly appeared, which issues were fixed, and which parts lack sufficient data for comparison**.

After this lesson, you will be able to:

- Distinguish baselines, suppressions, diff reports, and quality gates for new code.
- Choose a native baseline mechanism, report comparison, or suppression config according to the tool's actual capabilities.
- Build a baseline tied to a commit, analyzer version, ruleset, and scan scope.
- Match findings across runs using stable fingerprints instead of relying solely on line numbers.
- Handle new, known, fixed, reintroduced, severity-changed, and undetermined findings.
- Integrate comparison into Gradle/Maven and CI while retaining full scans and evidence.
- Avoid letting the baseline bloat, get overwritten from pull requests, or turn into an indefinite exemption list.
- Roll out gradually on legacy projects and track technical debt reduction.

## 1. Why Do Legacy Projects Need a Baseline?

A long-lived codebase may contain multiple modules, generations of APIs, internal libraries, generated code, and lightly maintained areas. When enabling a new rule set, the analyzer may uncover hundreds or thousands of findings. If every finding immediately fails the build, the team struggles to distinguish new changes from accumulated technical debt.

For example, the first scan may detect:

- Several dereferences with null risk.
- Data flows from requests to SQL sinks.
- Resources left unclosed on an exception branch.
- Naming convention or complexity violations.
- Warnings in generated sources or vendor code.
- Fixed bugs still lingering in an old report.
- Alerts lacking sufficient context to determine right or wrong.

A baseline helps the team **capture the observed state at a milestone**. In subsequent runs, the system can focus on new or changed findings. The team still sees legacy technical debt in summary reports and can plan gradual remediation.

### A Baseline Is Not Proof That Legacy Code Is Safe

Putting a finding into a baseline only means it existed at the recorded milestone and is managed under policy. It does not mean:

- The finding has been verified as a false positive.
- The finding is no longer dangerous.
- The finding is permanently exempt from fixing.
- All legacy code was thoroughly checked by the analyzer.
- Skipped modules are clean.

A good baseline is a **comparison milestone and debt ledger**, not a safety certificate.

## 2. Distinguishing Four Mechanisms Often Grouped Under "Baseline"

In practice, teams often use the word "baseline" for different mechanisms. Distinguish them to avoid misconfiguration:

| Mechanism | What Does It Do? | Do Old Findings Stay in Data? | Primary Effect |
| --- | --- | --- | --- |
| **Baseline snapshot** | Stores a list of findings at a commit/milestone | Yes, in the snapshot or inventory | Compares results across runs |
| **New-code/diff gate** | Evaluates only new findings or changed code | May still appear in full scan reports | Keeps old debt from blocking all new changes |
| **Suppression/exclusion** | Instructs the analyzer to ignore a specific finding, rule, or code region | Usually omitted from output per config | Handles verified cases or non-applicable scope |
| **Report comparison** | Matches current report with previous report via identity/fingerprint | Present in both reports if still existing | Finds new, unchanged, resolved, changed |

These mechanisms can work together, yet do not fully replace one another.

### Example of the Differences

Suppose Checkstyle reports a naming convention violation in a legacy class:

- **Baseline snapshot:** records the finding so future runs recognize it as pre-existing.
- **New-code gate:** does not block the pull request if the violation lies outside new code as defined by the gate.
- **Suppression:** configures ignoring that exact finding or allowed region; requires clear rationale and scope.
- **Report comparison:** matches the new run's finding against the old one to determine whether it persists or disappeared.

If you use suppression in place of a baseline, findings can vanish from reports and the team loses visibility into them. If you use only a new-code gate, the team still needs full scans or dashboards to manage legacy debt.

## 3. Define the Goal Before Choosing a Mechanism

Do not start by searching for a file named `baseline.xml`. Identify which problem the team wants to solve:

| Goal | Common Suitable Mechanism | Question to Answer |
| --- | --- | --- |
| Prevent new code from adding findings | New-code/diff gate or report comparator | Is "new" defined by commit, branch, or time? |
| Track existing technical debt | Baseline snapshot and inventory | Do old findings have owners, severity, and status? |
| Ignore a finding verified as non-applicable | Narrowly scoped suppression | Are there evidence, rationale, and a review deadline? |
| Compare after upgrading the analyzer | Two runs with compatible metadata or baseline migration | Are new findings from code or rule/model changes? |
| Detect fixed findings that reappear | Fingerprints and finding history | Is identity stable across renames/refactors? |
| Verify modules were fully scanned | Scan manifest and completeness gate | Were any modules/tasks skipped or timed out? |

A project may need multiple mechanisms: a new-code gate to protect new changes, snapshots to manage legacy debt, and suppressions for genuinely necessary exceptions.

## 4. Process for Creating an Initial Baseline

A baseline is only useful when the initial scan is reproducible and its scope is clear.

### Step 1 — Lock the Code Milestone

Select a commit representing the project state the team wants to begin managing. Record the full commit SHA, branch, timestamp, and working tree state. Do not create a baseline from a workspace with uncommitted changes without recording it.

If the project has multiple release branches, decide between a shared baseline or branch-specific baselines. Do not blindly match findings across branches with diverging histories.

### Step 2 — Fix the Analysis Environment

Record:

- JDK and Java language level.
- Gradle Wrapper or Maven version.
- Analyzer and plugin versions.
- Rulesets, custom rules, and config hashes.
- Dependencies/classpath used.
- Modules, source sets, generated sources, and exclusions.
- Entry points, source/sink models, and framework summaries.
- Timeouts, memory budget, and interprocedural mode if applicable.

If the run fails to resolve dependencies or lacks bytecode, do not treat it as a complete baseline.

### Step 3 — Run a Full Scan

Run required tasks across the entire selected scope. Save raw reports, logs, exit codes, scan manifests, and artifacts. Distinguish:

- Analyzer completed and found findings.
- Analyzer completed with zero findings.
- Task was skipped.
- Module failed to compile.
- Analyzer timed out or crashed.
- Report was generated yet upload failed.

Baseline only results with clear status and scope. Unscanned parts must be recorded separately as incomplete.

### Step 4 — Review and Classify

Do not assume every finding in the first run is valid technical debt. Classify at least:

- **Confirmed issue:** evidence shows this is a real bug or violation.
- **Needs review:** insufficient data.
- **Accepted exception:** approved business/technical reason exists.
- **False positive:** the rule's claim was proven untrue within scope.
- **Out of scope:** code or rule falls outside policy scope, with specific reason.

You can store all findings in the snapshot, yet keep dispositions distinct. If unreviewed, keep the label `unknown` rather than auto-accepting.

### Step 5 — Approve and Lock the Milestone

After verifying scope and findings, store the baseline alongside metadata in version control or controlled storage. Record who approved it, which commit was used, and update rules. From this point on, pull requests must not unilaterally alter the baseline to make new findings disappear.

## 5. What Information Should a Baseline Contain?

A baseline file should not be just a list of alert lines. It needs enough information to identify the scan and compare later.

| Field | Purpose |
| --- | --- |
| `baseline_id` | Snapshot identifier |
| `created_at` | Creation timestamp |
| `source_commit` | Analyzed commit |
| `analyzer` / `analyzer_version` | Tool and version |
| `plugin_version` | Build integration version if any |
| `ruleset_id` / `ruleset_hash` | Rule pack and config |
| `jdk` | Java environment |
| `scope` | Modules, source sets, entrypoints, and exclusions |
| `scan_status` | Completed, partial, failed, or equivalent state |
| `report_format` | XML, JSON, SARIF, or tool format |
| `finding_identity` | Fingerprint/finding matching key |
| `disposition` | Issue, accepted exception, false positive, needs review |
| `owner` / `review_due` | Accountable owner and deadline if any |

Illustrative manifest example:

```yaml
baseline:
  id: "java-static-analysis-main-2026-04"
  source_commit: "0123456789abcdef0123456789abcdef01234567"
  created_at: "2026-04-15T10:30:00Z"
  analyzer:
    name: "ExampleAnalyzer"
    version: "5.2.1"
    plugin_version: "2.4.0"
  ruleset:
    id: "company-java-security"
    hash: "sha256:REPLACE_WITH_REAL_HASH"
  environment:
    jdk: "21"
    build_tool: "Gradle Wrapper"
  scope:
    modules:
      - "api"
      - "service"
      - "worker"
    source_sets:
      - "main"
    generated_sources: "excluded"
  scan:
    status: "COMPLETED"
    expected_modules: 3
    completed_modules: 3
    report_format: "SARIF"
  findings:
    - fingerprint: "REPLACE_WITH_TOOL_FINGERPRINT"
      rule_id: "JAVA-NULL-001"
      module: "service"
      path: "src/main/java/example/UserService.java"
      symbol: "UserService.load"
      severity: "MEDIUM"
      disposition: "NEEDS_REVIEW"
      owner: "service-team"
```

Values in the manifest are examples. Never use fake commits, fingerprints, or hashes as real data. The actual baseline schema depends on the tool or comparator chosen by the project; the example above merely illustrates what information should be managed.

## 6. Matching Findings Across Runs

The core of comparison is determining whether a finding in a new run is the same finding that already existed in the baseline. This is the **identity matching** problem.

### Do Not Rely Only on Line Numbers

Suppose a finding is at line 120. After adding imports or comments, it shifts to line 128. If the identifier key is merely file plus line, the comparator may treat it as a new finding even though the code has not meaningfully changed.

Conversely, two different findings may sit on the same line under two different rules. Therefore, the matching key needs multiple factors.

### Components That Can Form a Fingerprint

- Stable rule ID or rule category.
- Module and relative path in the repository.
- Class, method, or symbol name.
- Normalized code location.
- Violated sink/source type or property.
- Tool-provided fingerprint.
- Normalized portion of code flow or trace if the format supports it.

Conceptual matching key example:

```text
finding identity =
  analyzer family
  + rule id
  + module
  + normalized source path
  + enclosing symbol
  + stable finding fingerprint
```

This is not a mandatory formula. Prefer the analyzer's official fingerprint if designed to stay stable across runs. If the tool provides only locations, the comparator may need heuristics and must express match confidence.

### Exact and Approximate Matching

| Match Type | Example | How to Handle |
| --- | --- | --- |
| **Exact match** | Same fingerprint, rule, and module | Can mark unchanged |
| **Relocated match** | Same rule/symbol, location shifted due to moved lines | Can treat as known finding with sufficient evidence |
| **Renamed/moved match** | File or class renamed yet code flow equivalent | Needs heuristic or review |
| **Ambiguous match** | Multiple new findings could match one old finding | Keep unknown; do not auto-conclude |
| **No match** | No corresponding finding found | May be new, yet check scope and versions |

Do not automatically mark resolved merely because an old fingerprint is absent. A finding may disappear because the analyzer did not run the module, the rule was disabled, or the code was excluded from scope.

## 7. Classifying Results After Comparison

A useful comparator should produce clear statuses:

| Status | Meaning | Action |
| --- | --- | --- |
| **NEW** | Finding does not match baseline within compatible scope | Review and apply new-finding policy |
| **UNCHANGED** | Known finding still exists | Track legacy debt and owner |
| **RESOLVED** | Old finding gone after an equivalent, complete scan | Record debt burn-down |
| **REINTRODUCED** | Finding previously marked resolved reappears | Treat as regression |
| **CHANGED** | Known finding whose severity, trace, or location changed significantly | Review impact |
| **ESCALATED** | Severity or risk level increased per policy | Apply appropriate gate |
| **UNKNOWN** | Insufficient basis to match or compare | Do not auto-pass |
| **NOT_SCANNED** | Module/rule/path not analyzed in current run | Mark incomplete |

### Example

The baseline has a SQL injection finding in `OrderRepository.findByName`. A new run yields these results:

- Old SQL finding still appears with matching fingerprint: **UNCHANGED**.
- A new method concatenates input into a query: **NEW**.
- An old resource leak disappears after the method converts to `try-with-resources` and a full scan runs: **RESOLVED**.
- A resolved nullness finding reappears after a refactor: **REINTRODUCED**.
- An old finding upgrades from Medium to High due to a new call path from a public endpoint: **ESCALATED**.
- The `worker` module times out: old findings in that module are **UNKNOWN/NOT_SCANNED**, not **RESOLVED**.

## 8. Conditions to Recognize a Finding as Resolved

This is an easy place to go wrong. A finding should only be marked resolved when there is sufficient evidence that **the new scan checked the right scope and the finding is gone**.

Verify:

1. The corresponding module and source set were scanned.
2. The rule remained enabled with the same meaning or an equivalent mapping.
3. The analyzer completed without timing out or crashing.
4. Classpath/bytecode was valid and belonged to the current commit.
5. Files were not excluded or renamed in a way that caused the comparator to lose track.
6. The report parsed successfully.
7. Baseline and current report have compatible metadata.

If any condition fails, the appropriate status may be **UNKNOWN**, **NOT_SCANNED**, or **INCOMPATIBLE_BASELINE**.

### Example: Missing Report Because Compilation Failed

An old SpotBugs finding in the `service` module is absent in the new run. Yet `compileJava` failed and the SpotBugs task was skipped. The outcome is not `RESOLVED`; it is `NOT_SCANNED`. Once compilation succeeds and SpotBugs finishes on fresh bytecode, the comparator can re-evaluate the finding.

## 9. Choosing the Tool's Native Baseline When Available

Some tools provide old/new finding tracking, baseline files, new-code periods, or change-based quality gates. Prefer native capabilities when they satisfy:

- Sufficiently stable finding identity.
- Clear definition of new code.
- Supported module and branch scope.
- Auditable reports or APIs.
- Deterministic behavior when tasks are partial/fail.
- Ability to store metadata/versions.
- Reproducible results in CI.

Before enabling, check the documentation for the **exact plugin/server version**. Baseline naming and behavior vary across products and versions.

### A New Code Period Is Not Necessarily a Snapshot Report

Some platforms define "new code" based on time, a reference branch, or an analysis milestone. This works for gating new code, yet does not necessarily produce a complete downloadable finding inventory for independent comparison.

If you need to manage technical debt, verify whether old findings, resolved statuses, owners, and history can be queried. If not, add separate report archiving or an inventory.

## 10. When the Tool Lacks a Native Baseline: Report Comparison

If the analyzer outputs XML, JSON, or SARIF without a baseline feature, the team can store reports per commit and run a comparator.

General flow:

```mermaid
flowchart TD
    A["Checkout commit and fixed config"] --> B["Build and run full analysis"]
    B --> C["Validate scope and report"]
    C --> D["Fetch approved baseline"]
    D --> E["Match findings by fingerprint"]
    E --> F["Classify NEW / UNCHANGED / RESOLVED / UNKNOWN"]
    F --> G["Apply policy to new and changed findings"]
    G --> H["Store report, diff, and manifest"]
    H --> I["Update baseline on main branch after review"]
```

The comparator needs to clarify:
- Do input reports share the same tool/rule/scope?
- Do findings have official fingerprints?
- If not, which fields do matching heuristics use?
- What is the confidence threshold for relocated matches?
- How is one old finding matching multiple new findings handled?
- Are missing modules marked `NOT_SCANNED`?
- Who is authorized to approve a new baseline?

### SARIF Fingerprints

SARIF can carry tool-provided fingerprints to help identify results across runs. However, not every analyzer generates fingerprints, and fingerprints across tools are not necessarily compatible. Use fingerprints strictly according to the tool's published semantics; do not assume all `partialFingerprints` fields are directly interchangeable.

If reports lack stable fingerprints, the comparator can build its own key from rule, path, symbol, and location, while treating this as a heuristic. Record confidence and the fields used for matching so reviewers can inspect them.

## 11. Suppression Is an Intentional Exception, Not a Baseline Substitute

Suppression instructs the analyzer to skip a specific rule or finding. It can be appropriate when:
- A finding has been proven to be a false positive.
- A rule does not apply to an API or module under a verified contract.
- Generated/vendor code lies outside managed scope.
- A temporary exception is approved with a remediation plan.

A good suppression requires:
- Specific rule ID or finding identity.
- Narrowest possible file, symbol, or scope.
- Verifiable technical rationale.
- Approver/owner.
- Creation date and review deadline.
- Linked ticket or evidence.
- Version scope if the exception applies only temporarily.

### Example of an Explained Suppression

```java
@SuppressWarnings("ExampleAnalyzer:KnownContract")
static InputStream openForCaller(Path path) throws IOException {
    // Ownership is transferred to the caller by this API contract.
    return Files.newInputStream(path);
}
```

The annotation and rule names in the example are illustrative; real suppression syntax depends on the actual analyzer. Comments explaining the ownership contract help reviewers see why the finding is handled. If callers fail to close the resource, suppressing at the callee can mask a real system-level leak.

### Avoiding Broad Suppressions

Dangerous configuration patterns:
- Disabling an entire rule category because of high alert volume.
- Excluding large packages without knowing their contents.
- Suppressing by overly generic filenames.
- Putting an `UNKNOWN` finding into suppression as if verified.
- Omitting owners or review dates.
- Using suppressions to shrink dashboard finding counts.

Suppressions remove findings from output or alter how the tool processes them. Therefore, maintain a suppression inventory and review it periodically.

## 12. Distinguishing a Baseline from a False-Positive List

A baseline may hold many kinds of findings, including unreviewed ones. A false-positive list should contain only cases with evidence showing the rule's claim is wrong.

| Finding | Baseline | False-Positive Suppression |
| --- | --- | --- |
| Pre-existing real bug | May be present | No |
| Unreviewed finding | May be present, disposition `NEEDS_REVIEW` | No |
| Verified false positive | May be recorded in history | May be present, per policy |
| Resolved finding | Retained in history for tracking | No active suppression needed |
| Approved business exception | May be present | May be present if tool needs to skip |
| Unscanned module | Must not be recorded as clean | No |

If you put all old findings into suppressions, the team loses visibility into how much technical debt remains and cannot measure debt burn-down.

## 13. Integrating into Gradle

With Gradle, implementation depends on plugins. There may be a native task to compare, or a separate step reading reports. Either way, maintain two streams:

- **Full analysis:** runs analyzers across the entire valid scope to maintain an inventory.
- **New/changed gate:** evaluates new or changed findings against an approved baseline.

Conceptual task structure example:

```text
./gradlew clean
./gradlew --continue check
./gradlew collectStaticAnalysisReports
./gradlew compareWithApprovedBaseline
./gradlew verifyNewFindings
```

Task names `collectStaticAnalysisReports`, `compareWithApprovedBaseline`, and `verifyNewFindings` are illustrative placeholders, not default Gradle tasks. Projects must configure real tasks according to their plugins and comparators.

### Where to Store the Baseline

The baseline file can be stored in the repository:

```text
quality/
  baseline/
    static-analysis-main.json
  reports/
    raw/
    diff/
  config/
    analyzer-rules.xml
```

Or snapshots can live in a versioned artifact store. Choose the option matching review policies, retention, and report sizes. If the baseline resides in the repository, every change must go through a pull request with review.

### Do Not Let Comparator Tasks Hide Analyzer Failures

If the analyzer crashes yet the comparator receives an empty report, the comparator might conclude all old findings were resolved. Enforce dependencies/manifests so the comparator runs only when:
- Analyzer tasks completed.
- Reports are valid.
- Scopes are compatible.
- No required module was skipped.
- The baseline is verified.

If unmet, the comparator returns `INCOMPLETE` or `INCOMPATIBLE`, never pass.

## 14. Integrating into Maven

With Maven, steps can live in dedicated profiles or plugins:

```bash
mvn -B clean verify
mvn -B -Pstatic-analysis-report report
mvn -B -Pstatic-analysis-compare compare
```

Goals `report` and `compare` are illustrative placeholders. There is no single universal Maven goal across all analyzers. Check which plugins generate reports, which phase runs them, and whether reporting goals run after a lifecycle failure.

For a multi-module reactor:
- Store reports per module.
- Record clearly which modules ran and which were skipped.
- Do not overwrite outputs sharing the same filename across modules.
- Compare only modules with compatible scopes.
- Do not mark findings resolved in unbuilt/unscanned modules.
- Use `--fail-at-end` when wanting Maven to continue independent eligible projects; retain final failure if any task fails.

### Do Not Use `--fail-never` to Update a Baseline

If a build fails yet the command is configured not to fail the reactor, a baseline-update step might accidentally ingest an incomplete result. Separate report collection from baseline approval authority. A failed scan must never become the new benchmark.

## 15. CI for Pull Requests: Comparing Against a Trusted Baseline

A PR pipeline should typically compare the proposed commit's results with the target branch's approved baseline or an organization-defined reference milestone.

Conceptual flow:

1. Check out the PR commit and fetch the target branch's exact baseline.
2. Restore pinned tool versions, rulesets, and configurations.
3. Build and run analyzers across the required scope.
4. Verify reports and scan completeness.
5. Compare current findings against the baseline.
6. Surface new findings, changed findings, and remaining old findings.
7. Apply the quality gate to new findings or risk-escalated findings.
8. Upload raw reports, diffs, and metadata.
9. Update the baseline only after changes are reviewed and merged into the standard branch.

### PRs Must Not Auto-Promote Baselines to Legitimize New Findings

If a PR generates a baseline from the very code under review and the comparator compares against it, every finding can look old. This is a severe misconfiguration.

The reference baseline must come from a **trusted milestone prior to the PR**, such as a target-branch commit. Baseline edits inside a PR require dedicated review, and the comparator must prove which milestone produced the baseline.

### Release Branches and Development Branches

If a release branch has different configs or dependencies from `main`, a shared baseline may not fit. You can maintain separate baselines per branch or profile, while avoiding unmaintainable proliferation of copies.

Explicitly record:
- Baseline ID and branch.
- Ancestor commit or reference commit.
- Analyzer/ruleset identity.
- How merges and cherry-picks are handled.
- When baselines are synchronized.

## 16. Handling Renames, Moves, and Refactors

When a file is renamed or a method is split/merged, fingerprints may change even though the logical issue persists. The comparator may produce:
- Old finding disappears.
- New finding appears in another file.
- Two findings look related.
- One finding duplicates after refactoring.

Do not automatically conclude a bug was fixed just because its old location disappeared.

### Workflow for Handling Findings After a Refactor

1. Inspect code diffs and rename history.
2. Check rule ID, symbols, sources/sinks, and code flow.
3. Verify whether the new finding makes the same claim as the old finding.
4. If matched with certainty, mark relocated/unchanged.
5. If evidence is insufficient, keep both pending or request review.
6. Mark resolved only when the scan is complete and the old claim genuinely no longer holds.

### Overly Strict vs. Overly Loose Fingerprints

- Too strict: shifting lines or filenames makes old findings look `NEW`.
- Too loose: distinct findings get mis-matched, letting new findings bypass the gate.
- Rule ID alone: all findings of the same rule collapse into one.
- File path alone: two different rules in the same file collapse together.

Balance identity and preserve enough metadata to investigate ambiguous cases.

## 17. When Upgrading Analyzer or Ruleset Versions

Tool upgrades can raise or lower finding counts even when code is unchanged. Causes may include:
- New rules enabled by default.
- Old rules changing semantics.
- Engine improvements to call graphs or data flow.
- Added framework summaries.
- Changed severity mappings.
- Changed fingerprint formats.
- Changed parser/compiler models.
- Bug fixes inside the analyzer.

Do not directly compare two reports from different configs and attribute every delta to code.

### Safe Upgrade Process

1. Save the baseline and reports of the old version.
2. Run the new version on the same commit and scope.
3. Classify differences due to rules, models, fingerprints, and code.
4. Review high-impact new findings.
5. Update rule mappings if IDs/semantics changed.
6. Create a new baseline with clear version and rationale.
7. Retain old baseline history for auditing and rollback.
8. Run regression benchmarks to verify the tool did not lose critical detection capability.

### Do Not Auto-Accept All New Findings After an Upgrade

If you upgrade the tool and immediately update the baseline from the new report without review, a batch of new security findings can be swept into legacy debt right away. You can create a **migration baseline** in evaluation mode, yet someone must inspect the diff and approve each category of change per policy.

## 18. Managing Technical Debt Over Time

A baseline only delivers long-term value if old findings are tracked and steadily reduced.

An inventory can add:

| Attribute | Meaning |
| --- | --- |
| `first_seen` | First time the finding appeared |
| `last_seen` | Most recent time it persisted |
| `owner` | Team/person handling it |
| `severity` | Level per current policy |
| `disposition` | Issue, accepted, needs review, false positive |
| `ticket` | Linked work item |
| `target_date` | Due date for fix |
| `exception_expires_at` | Exception expiration if applicable |
| `status` | Open, in progress, resolved, reopened |

### Segmenting Debt by Risk Level

Not all legacy findings share the same priority. You can define policy:

| Group | Suggested Management |
| --- | --- |
| Critical security | Investigate immediately; never auto-grandfather solely for being in the baseline |
| High security | Owner and time-bound remediation plan |
| Medium | Backlog, prioritized by exposure and exploitability |
| Low/style | Address by module or during related changes |
| Confirmed false positive | Narrow suppression with evidence and review |
| Unknown | Keep in needs-review status; do not turn into accepted |

A baseline must never become an excuse to ignore a known severe vulnerability. Policy may allow managing legacy debt systematically, yet exceptions require authorized approval and compensating controls.

### Measuring Debt Burn-Down

Track:
- Total findings by severity and rule.
- New findings per week/release.
- Resolved findings.
- Reintroduced findings.
- Findings pending review.
- Expiring exceptions.
- Median and maximum debt age.
- Percentage of modules with complete scans.

Do not count only raw warning totals: when analyzers change rules or fingerprints, counts can fluctuate without reflecting better or worse code.

## 19. Controlled Baseline Updates

A baseline is an artifact affecting quality gates. Update permissions must be clear.

A baseline update should include:
- Reason for update.
- Source commit and report used to generate it.
- Tool/ruleset versions.
- Diff between old and new baselines.
- Findings added, removed, or changed in severity/disposition.
- Completed modules/scope.
- Reviewers and approvers.
- Tickets/owners for new debt if needed.

### Update Rules

- Create baselines only from completed scans across the announced scope.
- Do not update from unmerged or untrusted PRs.
- Do not overwrite the baseline with an empty report when the analyzer fails.
- Do not delete findings merely because a new suppression was added without keeping history.
- Do not change rulesets and baselines in the same hard-to-review change without explanation.
- Keep previous baselines for traceability.

If storing baseline files in Git, require code-ownership review or approval on the baseline directory. If using a server-side baseline, require audit logs and equivalent update permissions.

## 20. When Baseline and Report Are Incompatible

The comparator must detect situations where safe comparison is impossible.

| Issue | Symptom | Action |
| --- | --- | --- |
| Different analyzer version | Version metadata mismatch | Reviewed migration/rebaseline |
| Different ruleset | Hash or rule inventory differs | Separate rule diffs from code diffs |
| Missing module | Scan manifest omits module | `INCOMPLETE`; do not mark resolved |
| Different source set | Main/test scope changed | Compare intersection or create new baseline |
| Different JDK/classpath | Bytecode/type resolution differs | Re-run in standard environment |
| Corrupted report | XML/JSON/SARIF parse failure | Keep raw, mark invalid |
| Fingerprint format change | Many findings appear `NEW` | Use migration mapping, review samples |
| Unrelated branch lineage | Baseline is not an appropriate ancestor/reference | Re-select reference milestone |
| Exclusion changed | An area vanished from report | Check policy and scope before concluding |

`INCOMPATIBLE` or `INCOMPLETE` results should be distinct statuses. Never force a comparator to return `PASS` simply because it found no new findings.

## 21. Handling Generated Code and Vendor Code

Legacy projects often have generated code or libraries copied into the repository. They may need to be excluded from certain rules or reported separately.

Before excluding:
- Identify source roots and how the build recognizes generated sources.
- Check whether generated directories contain custom handwritten code.
- Identify who owns vendor forks.
- Record excluded scope and rationale.
- Ensure exclusions do not accidentally match application code.
- Monitor generator/template changes since bugs may live in templates rather than outputs.

Exclusions change scope. If a package is excluded from a new run, old findings there must not be marked resolved. Record `NOT_SCANNED` or `OUT_OF_SCOPE` per policy and keep history.

## 22. Quality Gates for New Code and Old Findings

A practical gate can separate actions:

| Condition | Action |
| --- | --- |
| Verified new Critical finding | Block merge or trigger emergency workflow |
| New High finding | Block or require security review per policy |
| New Medium finding | Review, create ticket, or gate by module |
| New Low finding | Record and handle per threshold |
| Unchanged old finding | Do not block every PR, yet continue tracking debt |
| Old finding escalated in severity | Re-evaluate as new risk |
| Previously resolved old finding reappears | Handle as regression |
| Incomplete scan | Do not declare pass; require rerun or review status |
| Incompatible baseline | Do not auto-compare; require migration/review |

### New-Finding Gate Is Not the Only Gate

If you only block new findings, a severe vulnerability predating the baseline can persist indefinitely. Add policies for:
- Known Critical/High debt.
- Findings with changed exploitability or exposure.
- Expired exceptions.
- Unscanned modules.
- Build/analyzer errors rendering the scan invalid.

A new-code gate limits accumulating fresh debt; it does not replace managing existing vulnerabilities.

## 23. Anti-Patterns When Using Baselines

| Anti-Pattern | Consequence | Right Practice |
| --- | --- | --- |
| Baseline every finding without review | False positives and real bugs alike get accepted | Keep dispositions and prioritize reviews |
| Treat baseline as suppression | Lose visibility into debt tracking | Keep separate snapshots; use reasoned suppressions |
| Compare line numbers only | Shifted findings get flagged as new | Use fingerprints/symbols/rules and controlled heuristics |
| Mark vanished findings resolved despite skipped modules | False clean reports | Check scan completeness and scope |
| PR auto-generates new baseline | New findings get legitimized | Use baseline from a trusted milestone |
| Upgrade tool and rebaseline immediately | New findings get absorbed unreviewed | Run migration diff and require approval |
| Leave ruleset unpinned | Comparisons non-reproducible | Record version and config hash |
| Suppress whole package for noise | Hides new findings too | Suppress narrowly by rule/finding |
| No owner/deadline | Debt persists forever | Attach owners and review dates |
| Drop full scans | Unknown whether old debt persists | Maintain periodic full inventories |
| Baseline from partial scan | Missing modules treated as clean | Update only from complete scans |
| Discard history | Cannot detect finding reintroduction | Retain snapshots and lifecycle events |
| Exempt old Critical findings | Severe risks ignored | Enforce dedicated gate/exception policy |

## 24. Example: Rolling Out a Baseline on a Multi-Module Java Project

Suppose a project has three modules: `api`, `service`, and `worker`.

Initial scan:

```text
Commit: a1b2c3d4
Analyzer: ExampleAnalyzer 5.2.1
Ruleset: company-java-security@7
Scope: api/main, service/main, worker/main
Scan status: COMPLETED

api:
  12 findings (2 needs review, 10 accepted debt)
service:
  31 findings (8 needs review, 23 accepted debt)
worker:
  0 findings

Baseline ID: static-analysis-main-a1b2c3d4
```

The numbers above are illustrative only. Next, a pull request modifies `service`:

```text
Current commit: d5e6f7a8

Comparison:
  NEW: 2
  UNCHANGED: 29
  RESOLVED: 2
  REINTRODUCED: 0
  UNKNOWN: 0

New findings:
  - JAVA-SQL-004 in OrderRepository.search
  - JAVA-NULL-002 in CustomerMapper.map

Gate:
  FAIL (one new High security finding)
Baseline update:
  NOT_ALLOWED_FROM_PULL_REQUEST
```

How the team proceeds:
1. Investigate the SQL finding and fix the query.
2. Verify the nullness finding against the mapper contract.
3. Re-run across the full scope.
4. Once the SQL finding disappears and the scan completes, the comparator marks it resolved.
5. Merge the PR; the standard branch updates the baseline per process.
6. The dashboard continues displaying remaining debt and owners.

This example illustrates how a baseline lets the team protect new changes while preserving legacy debt history.

## 25. Rollout Process on a Legacy Project

You can roll out in phases:

### Phase A — Survey

- Pick representative modules.
- Verify build and bytecode.
- Run the analyzer in non-blocking mode.
- Save reports and evaluate noise level.
- Identify framework models and unscannable regions.

### Phase B — Baseline Creation

- Pick a reference commit.
- Pin tool, ruleset, and JDK.
- Run a full scan.
- Classify findings by severity and confidence.
- Save snapshot with manifest.
- Review and approve the baseline.

### Phase C — Protecting New Code

- Integrate the comparator into PRs.
- Fetch baseline from the target branch.
- Gate new findings by severity/risk.
- Surface old findings in the inventory.
- Forbid PRs from editing the baseline to bypass findings.

### Phase D — Reducing Debt

- Assign owners and deadlines.
- Fix findings by module or active change areas.
- Track resolved/reintroduced items.
- Review expired suppressions.
- Set realistic debt burn-down targets.

### Phase E — Expanding and Re-Evaluating

- Add modules and source sets.
- Add benchmarks from incidents.
- Re-evaluate after analyzer upgrades.
- Check scan completeness periodically.
- Tune gates once the team has operational data.

You do not need to enable every rule as blocking on day one. Yet known severe risks still require clear handling workflows.

## 26. Handling Common Situations

### Baseline Had 500 Findings, New Run Has 0

Do not rush to conclude everything is fixed. Check:
- Did the analyzer run?
- Are rules still enabled?
- Is the report valid?
- Are source roots/modules still in scope?
- Did the build produce fresh bytecode?
- Did exclusions or profiles change?

Without evidence of a complete scan, the result is incomplete or incompatible.

### After Renaming a File, All Findings Become NEW

Check whether fingerprints contain absolute paths or line numbers. Check if the tool supports stable fingerprints or rename mapping. If building a custom comparator, design heuristics using rule, symbol, code flow, and diff; review approximate matches.

### Analyzer Upgrade Doubles Findings

Compare both versions on the same commit, ruleset, and scope if possible. Classify:
- New rules.
- Changed rule semantics.
- Expanded models.
- Changed fingerprints.
- Findings genuinely caused by new code.
Update the baseline only after reviewing the delta.

### A Fixed Old Finding Still Appears

Check whether the report belongs to the new commit, whether class files are stale, whether another module holds similar code, and whether the comparator mis-matched fingerprints. Re-run from a clean workspace if needed.

### Old Finding Vanishes Due to Module Timeout

Mark `NOT_SCANNED` or `UNKNOWN`, retaining the old finding in the inventory. Do not mark resolved.

### Baseline File Merge Conflict

Do not resolve by picking one side and discarding the other. Merge by finding identity, preserve branch/commit metadata, and run the comparator on the merge commit. Then review new/resolved findings introduced by both branches.

## 27. Practice Exercises

### Exercise 1 — Baseline and Suppression

A project has 800 findings from its initial scan. Why should you not create suppressions for all 800 findings? Which two distinct goals do baselines and suppressions serve?

### Exercise 2 — New Finding

A PR adds a method concatenating a request parameter into SQL. The new finding is absent from the baseline. How should the gate handle it?

### Exercise 3 — Unscanned Module

An old finding in `worker` disappears from the report because the task was skipped. Can it be marked resolved? Why?

### Exercise 4 — Line Numbers Shift

A finding moves from line 100 to line 108 after adding imports. Why might a comparator relying on file and line misclassify it?

### Exercise 5 — Fingerprints

Name at least four components usable for matching findings stably across runs. Why should you not use rule ID alone?

### Exercise 6 — Unverified False Positive

An old finding has not been reviewed yet. Should it be put into suppression to cut noise? Which status fits better?

### Exercise 7 — PR Auto-Updating Baseline

A pipeline generates a new baseline from the PR commit and compares that commit's report against it. What is the consequence? Where should the baseline come from?

### Exercise 8 — Upgrading Analyzer Versions

After upgrading the analyzer, findings rise from 100 to 180 on the same commit. Can you conclude code quality worsened? State the verification process.

### Exercise 9 — Rename/Refactor

A class is split into two classes; the old finding disappears and two new findings appear. What should the comparator do when identity evidence is insufficient?

### Exercise 10 — Partial Scan

The analyzer times out on the last module. Can the baseline be updated with the generated report? Why?

### Exercise 11 — Critical Legacy Debt

A Critical finding predated the baseline. The new-code gate does not catch it. What additional policy is needed?

### Exercise 12 — Expired Suppression

An exception accepted six months ago no longer has an owner. How should it be handled?

### Exercise 13 — Two Different Branches

A release branch and `main` have different dependencies/rulesets. Should they share a single baseline? Which conditions decide?

### Exercise 14 — Measuring Debt Burn-Down

Total findings drop from 500 to 300 after upgrading the analyzer and changing the ruleset. Can you report the team fixed 200 bugs? What additional data is needed?

### Suggested Answers

1. No. Baselines store state for comparison and debt management; suppressions tell the tool to ignore specific findings. Suppressing everything hides real bugs and destroys tracking.
2. Mark `NEW`, inspect the rule/trace, and apply the gate by severity/risk. For a verified High security finding, block merge or require security review per policy.
3. No. Task skipped means the module was not analyzed; status must be `NOT_SCANNED`/`UNKNOWN`, retaining the old finding.
4. Because line numbers shift even when the claim and code logic are unchanged. The comparator can emit a spurious `NEW` finding or fail to match the old finding.
5. Rule ID, module, relative path, enclosing symbol, normalized location, source/sink, or tool fingerprint. Using rule ID alone collapses multiple occurrences of the same rule into one.
6. No. Keep `NEEDS_REVIEW`/`UNKNOWN` in the baseline, assign an owner and review deadline. Suppress only once the claim is proven inapplicable with rationale.
7. New findings get self-legitimized as old findings, rendering the gate ineffective. Use an approved baseline from the target branch or a trusted pre-PR reference commit.
8. No. Run both versions on the same commit/scope; compare rules, models, severities, fingerprints, and exclusions; review new findings; perform approved migration/rebaseline.
9. Mark ambiguous/unknown, retain the old finding in history, and require code-flow/diff review. Do not auto-resolve or match when confidence is low.
10. No. A baseline from a partial scan can drop findings from unscanned modules. Keep status incomplete and re-run completely.
11. Maintain a policy for known Critical/High debt, owners, deadlines, and approved exceptions. Baselines must not exempt severe risks.
12. Assign a new owner, re-evaluate evidence/conditions, renew with approval or remove suppression and fix the finding. Record an audit trail.
13. Share only if commit lineage, tool/ruleset, dependencies, scope, and semantics are compatible. If they differ substantially, maintain baselines per branch/profile with a sync process.
14. No. Run both configs on the same commit, compare finding identities, rule changes, scan scope, and resolved evidence. Only findings verified absent after fixes count toward remediated debt.

## 28. Checklist Before Enabling a Baseline Gate in CI

- [ ] Baseline is tied to an explicit commit and branch/reference.
- [ ] Analyzer, plugin, JDK, ruleset, and dependencies are recorded.
- [ ] Scope includes modules, source sets, generated code, and exclusions.
- [ ] Full scan completed across the declared scope.
- [ ] Reports are stored and validated.
- [ ] Findings have fingerprints/identities sufficient for comparison.
- [ ] Unreviewed findings remain in unknown/needs-review status.
- [ ] False positives have evidence and narrow suppressions.
- [ ] PRs compare against an approved baseline, never generating a baseline from the PR itself.
- [ ] Skipped/timed-out modules are marked incomplete, never resolved.
- [ ] Rule/version upgrades undergo migration review.
- [ ] Old Critical/High findings have dedicated handling policies.
- [ ] Baseline updates include diffs, owners, and approvals.
- [ ] Finding and baseline histories are retained for audit.
- [ ] Debt burn-down, reintroductions, and suppression expirations are tracked.
- [ ] CI still archives raw reports, diffs, logs, and scan manifests.

**Remember:** A baseline helps a legacy Java project start enforcing static analysis without letting total technical debt paralyze new changes. Treat the baseline as a **versioned, scoped snapshot**, use fingerprints for matching, and distinguish **NEW**, **UNCHANGED**, **RESOLVED**, **REINTRODUCED**, **UNKNOWN**, and **NOT_SCANNED**. Mark a finding fixed only when a fresh scan completes on the right modules, rules, and bytecode; never allow pull requests to self-promote baselines; never use suppressions as a substitute for debt management; and maintain separate gates for known severe risks. A trustworthy baseline must show the team **legacy debt, new bugs, and uninspected areas**, while creating a measurable path to reduce technical debt over time.

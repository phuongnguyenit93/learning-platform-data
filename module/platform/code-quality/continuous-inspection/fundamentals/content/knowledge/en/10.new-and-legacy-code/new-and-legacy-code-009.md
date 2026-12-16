# Refactoring, File Renames, and Tool Change Detection

In continuous code quality inspection, separating **new code** from **legacy code** directly determines which issues are attributed to a pull request (PR), which metrics enter the change scope, and which conditions can fail a Quality Gate. However, code changes are not always simple line additions or deletions. A developer might rename a file, move a module, extract functions, inline or merge functions, or rewrite nearly an entire file while preserving behavior.

Analysis tools must infer the relationship between the before and after versions to detect those changes. Version control (SCM), diff algorithms, blame metadata, baselines, and finding fingerprints can all influence results. If a tool fails to detect a rename or refactor accurately, legacy code may be counted as new code; old issues may vanish and reappear; coverage or duplication may shift due to calculation scope.

Therefore, when refactoring or renaming files, teams need to understand how tools identify new code, ensure CI supplies adequate SCM data, verify results by commit, and maintain traceable issue history. The goal is evaluating actual changes accurately, avoiding misattribution to the PR, and still catching new issues introduced during refactoring.

## 1. Why Do Renames and Refactoring Make New Code Detection Harder?

A standard diff shows deleted lines and added lines. Yet those two sets of lines can represent many different situations:

- A file is renamed with virtually unchanged content.
- A file is moved to another directory with updated imports.
- A function is moved from one file to another.
- A large function is split into smaller functions while logic stays largely identical.
- Multiple functions are consolidated into a new module.
- Logic is rewritten for better design while simultaneously altering behavior.
- An old file is deleted and a new file is created with similar content.

From a plain-text view, a move can look like deleting the entire old file and adding an entire new file. From a source-history view, it may simply be a rename or move. Conversely, a file keeping its old name may not retain the same content or responsibility. Tools must rely on heuristics to infer relationships, and these heuristics can differ between SCM platforms and scanners.

| Scenario | Change Visible in Diff | What Needs to Be Determined |
|---|---|---|
| Pure rename | Path changes, content mostly stays intact | Is this the same file under a new name? |
| Pure move | Path and possibly package/imports change | What content moved and what history should stay? |
| Rename with minor edits | Path changes, part of content edited | Which lines actually changed vs. merely moved? |
| Extract method | Part of logic leaves old function and appears in new function | Does the extracted logic retain old history and old issues? |
| Inline method | Old function's logic moves into callers | How do old findings match to the new locations? |
| Rewrite | Many lines replaced even if functional goal is similar | Is this content-wise new code or a continuation of legacy code? |

No universal rule guarantees every tool detects these identically. Understand the behavior of your SCM, scanner, and active analysis configuration.

## 2. How Do Tools Detect Renames?

In Git, renames are normally detected when comparing two source trees. Git is not required to store an explicit rename object for every rename; instead, diff commands can infer that a deleted file and an added file share enough similar content to count as the same renamed file.

### Similarity-Based Matching

A common detection method compares old and new file contents against a similarity threshold. If sufficiently similar, the diff may display a rename status. Thresholds and algorithms can be configured; for large changes, results may vary under different thresholds or as candidate counts change.

Illustrative example:

```text
src/old/PaymentService.ts  ->  src/payments/PaymentService.ts
```

If content stays largely unchanged, Git may display a rename. If renaming coincides with extracting functions, updating many imports, and rewriting most logic, similarity may drop to the point where the tool treats it as deleting the old file and adding a new one.

These commands can help reviewers inspect renames in a diff:

```bash
git diff --summary -M <base-commit> <head-commit>
git diff --find-renames <base-commit> <head-commit>
```

Depending on the case, Git's rename threshold options can be tuned. This helps inspect diffs, though it does not guarantee the scanner uses the exact same detection method.

### Tracking File History

Git can follow a file's history across renames with commands such as:

```bash
git log --follow -- path/to/PaymentService.ts
git blame -M -C -- path/to/PaymentService.ts
```

`--follow` tracks a single file's history across renames in logs; `blame` can detect certain moved or copied lines depending on options. These mechanisms help reviewers understand line origins, though results still depend on Git detection and available history data.

### Rename and Copy Are Different Cases

Rename means content moved from an old path to a new path and the old path no longer exists in the new version. Copy means content was duplicated while the original remains. Some tools detect copies or copied lines, while others focus only on renames. If a copy is mistaken for a rename, the tool may attach wrong history or miss truly newly added code.

When inspecting results, check both old and new paths, post-change file existence, diff contents, and commit history. Never rely solely on a `renamed` badge in one UI.

## 3. How Does Refactoring Change Line Detection?

Refactoring modifies internal structure to improve readability, maintainability, or design without intentionally changing external behavior. In practice, refactoring can involve renames, moves, extracts, inlines, splits, merges, and expression rewrites. Even when behavior stays unchanged, analysis tools may still count lines as new if they cannot match them to the baseline.

### Extract Method

Suppose an old function handles multiple steps:

```typescript
function calculateTotal(order: Order): number {
  const subtotal = order.items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0,
  );
  const discount = subtotal > 100 ? subtotal * 0.1 : 0;
  const shipping = order.isRemote ? 15 : 5;
  return subtotal - discount + shipping;
}
```

After refactoring, logic is extracted into small functions:

```typescript
function calculateSubtotal(order: Order): number {
  return order.items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0,
  );
}

function calculateDiscount(subtotal: number): number {
  return subtotal > 100 ? subtotal * 0.1 : 0;
}

function calculateShipping(order: Order): number {
  return order.isRemote ? 15 : 5;
}

function calculateTotal(order: Order): number {
  const subtotal = calculateSubtotal(order);
  return subtotal - calculateDiscount(subtotal) + calculateShipping(order);
}
```

Business-wise, the calculation may be equivalent. However, the diff shows lines removed from the old function and new functions added. A tool may treat lines in the new functions as new code, even though they were extracted from old logic. Another tool might detect moved lines and retain history. Never assume every scanner treats both versions identically.

### Inline Method and Module Consolidation

When inlining a function, old lines move into call sites. Past issues tied to the function body may no longer sit at their old location. When consolidating multiple functions into a new module, the new file may hold both old and new logic. Looking solely at filenames or added line counts can misjudge the new-code ratio.

### Refactoring with Behavioral Changes

A PR can both refactor and fix a bug. For example, a team extracts a fee function while simultaneously fixing the free-shipping condition. Moved structure may inherit old history; the new condition is a behavioral change needing inspection as new code. Therefore, separate structural changes from logic changes into clear commits when possible, helping reviewers and tools accurately separate moves from actual edits.

## 4. What Sources Do Tools Use to Identify New Code?

Each platform combines different information sources. Common sources include:

1. **SCM diff:** compares PR commits against the target branch to identify added, modified, and deleted lines.
2. **Rename detection:** pairs deleted files with added files based on content similarity or SCM metadata.
3. **SCM blame/history:** traces which commit introduced or modified each line; some tools use this to define new code over time.
4. **Baseline/new-code period:** uses target branch, reference commit, release version, or time milestone to define the new scope.
5. **Issue fingerprint:** matches current findings against prior findings by rule, location, content, or other signatures.
6. **Semantic analysis:** some tools recognize structures or symbols, though tracking capability across refactors varies by tool and language.

These sources complement each other without fully replacing one another. For instance, a diff may detect a rename while an issue fingerprint still changes because symbols or function structures changed. Blame may preserve line history without proving business behavior stayed unchanged.

### How Does the Baseline Affect Results?

New code is usually determined relative to a reference point. In PRs, that is typically the target branch commit at analysis time. If the target branch moves, the diff can shift accordingly. Under time-based or version-based configs, the start of the new-code period also affects scope.

When inspecting a finding or metric, verify:

- Source and target branch commit SHAs.
- The baseline/reference actually used by the scanner.
- How the tool detects renames and new code.
- Whether complete required SCM metadata and history are present.
- Whether prior runs used the same configuration.

Never compare two results if the baseline or scope definition changed without documenting it.

## 5. Old Issues Can Disappear or Reappear After Refactoring

Findings are normally stored with attributes such as rule ID, file path, line number, message, and fingerprint. During refactoring, one or more attributes can change:

- Files get renamed or moved.
- Line numbers shift due to additions/deletions above them.
- Functions get split or merged, altering symbol names.
- Rewritten code causes fingerprints to stop matching.
- Rule or scanner updates alter fingerprint generation.

Consequently, a pre-existing issue might be marked fixed at the old path while generating a new finding at the new path, even though the underlying logic problem remains. Conversely, a new finding could be falsely matched to an old issue if fingerprints are overly broad.

### Matching Findings Across Refactors

1. Check rule ID and warning text, not just status or line numbers.
2. Open the diff to trace where the old logic went.
3. Inspect the new file, new symbol, and corresponding data flow.
4. Compare fingerprints or issue keys if provided by the scanner.
5. Re-run analysis on the new commit using the same profile and defined baseline.
6. If needed, reproduce with a test to confirm whether the logic issue still exists or is fixed.

Never close an issue solely because the old file was deleted. Nor keep an issue open indefinitely if logic was fixed and new evidence confirms it. Statuses must reflect current analysis results while preserving history for traceability.

## 6. How Do Renames and Refactors Affect Metrics?

Metrics like coverage, duplication, and complexity can shift when code moves or restructures. Part of the shift is real improvement; another part can come from analysis scope, report mapping, or detection algorithms.

### Coverage

Coverage reports usually contain file paths and line/branch data. After renaming or moving files, reports may still point to old paths if report generation, source mapping, or scanner configs are not updated. Consequently, files fail to match source code, coverage goes missing, or coverage computes over an unintended scope.

When renaming:

- Update source path and mapping configs if required by the tool.
- Ensure reports are generated from the exact commit and code version.
- Inspect report import logs for unrecognized files.
- Compare line/branch coverage across matching scope and baseline.
- Verify tests actually cover the moved logic.

Never interpret a coverage drop immediately after a rename as weaker testing if reports failed to map the file. Verify input data first.

### Duplication

When moving code, scanners may detect duplicated blocks at the new path or alter file scope. If identical logic temporarily exists at both old and new locations in an intermediate commit, duplication may spike briefly. If refactoring extracts a shared function, duplication can genuinely decrease. Inspect actual content and analyzed scope rather than looking solely at percentages.

### Complexity

Extract method can lower a large function's complexity while creating several smaller functions. Module-wide total complexity may not drop much, yet complexity concentrates differently per function. Some tools compute cognitive complexity differently from cyclomatic complexity; splitting functions can affect each metric differently.

When evaluating a refactor, examine complexity distribution per function, count of functions exceeding thresholds, and control-flow readability—not just total metrics.

## 7. Complete SCM Metadata and CI Configuration Are Required

Many analysis tools depend on SCM data to determine blame, branch, commit, renames, or new code. If CI checkouts lack history or supply wrong metadata, tools may report missing blame, misidentify scope, or fail to match issues.

Items to verify in the pipeline:

- Check out the exact required repository, branch, and commit.
- Git history is deep enough for the analysis type; shallow clones can omit blame or baseline data depending on scanner.
- Scanner receives exact branch name, PR key, target branch, and commit SHA.
- Do not strip `.git` or SCM metadata before the scanner runs.
- For submodules or monorepos, ensure data for relevant modules is fetched completely.
- Source, test, and coverage report paths match the post-rename structure.
- Exclusions do not accidentally ignore new files or target directories.

Not every tool needs a full-history clone. Follow scanner documentation and watch for SCM warnings in logs. When platforms support fetch depth, pick a depth sufficient for baseline and blame needs; never assume a minimal checkout depth always suffices.

Illustrative CI checkout config:

```yaml
steps:
  - name: checkout
    run: fetch_repository_with_required_history
  - name: test
    run: run_tests_and_export_coverage
  - name: analyze
    run: run_scanner_with_commit_branch_and_pr_metadata
```

Actual commands depend on your CI provider and scanner. What matters is that the analysis step receives exact commit, branch, target branch, and SCM metadata.

## 8. Safe Workflow for Renaming Files or Large Refactors

A PR reduces noise and reviews faster when changes are separated by intent. For large refactors, consider this workflow:

1. **Record baseline:** capture target commit, issue states, and pre-change metrics.
2. **Isolate structural changes:** perform renames/moves or extracts/inlines first, minimizing behavioral edits in the same commit when possible.
3. **Inspect diff:** use SCM rename detection to see paired files and what gets treated as deleted/added.
4. **Run behavioral verification tests:** run existing tests and add tests if refactoring exposes uncovered areas.
5. **Run local analysis:** check linters, rules, and configs referencing new paths.
6. **Run CI on the PR:** ensure scanner has SCM metadata, accurate baseline, and right commit.
7. **Reconcile findings:** check whether old issues matched to new locations; verify genuinely new issues.
8. **Reconcile metrics:** verify coverage report mapping, duplication, and complexity under the same scope.
9. **Archive evidence:** keep reports, scanner version, profile, baseline, and gate status for traceability.

When changes can be split across commits, committing pure renames/moves before editing logic helps. SCM and reviewers usually trace history more easily when a commit contains only renames. Subsequent commits then perform refactoring or behavioral edits. This is a supporting technique; the scanner still must be verified against actual results.

## 9. Example: Renaming and Moving a Payment Module

Suppose a team moves `src/legacy/PaymentService.ts` to `src/payments/PaymentService.ts`, renames several functions, and extracts fee calculation into a separate module. The PR produces these CI results:

| CI Result | Possible Cause | How to Verify |
|---|---|---|
| Entire new file counted as new code | Scanner missed rename or diff similarity dropped due to simultaneous refactor | Check SCM diff, baseline, rename detection, and scanner logs |
| Old findings reappear at new path | Fingerprint depended on path/line or symbols changed | Compare rule, logic, new location, and issue history |
| Coverage on new file is 0 or missing data | Coverage report still references old path | Check report paths, source mapping, and import logs |
| Duplication temporarily increases | Logic copied to new module before removing old copy or scanner detection shifted | Inspect diff between versions and duplicated blocks |
| Main function complexity drops | Extract method split responsibilities | Check per-function complexity and behavioral tests |

The team inspects the diff and confirms the old file was renamed while fee logic was extracted into new functions. They update coverage mappings so reports point to the right path, verify old issues in the extracted logic, and run tests for business branches. After CI re-runs with the right baseline, new-code results reflect truly added or edited logic; issue history remains intact with evidence.

If the scanner still treats the whole file as new because of extensive rewrites, recognize this as a tool detection limit. Consider manual reconciliation or using issue transition/relocation mechanisms supported by your platform. Never automatically exclude the entire new file from analysis just to pass the gate, as doing so risks hiding real new issues.

## 10. Common Mistakes When Interpreting Results

1. **Assuming Git always stores renames as explicit operations:** renames are usually inferred when comparing trees; results depend on content and flags.
2. **Assuming the scanner uses Git's exact rename results:** scanners may use their own logic, metadata, and new-code calculations.
3. **Treating every added line after a refactor as new logic:** many lines may simply have moved; inspect history and diffs.
4. **Assuming pure renames always preserve issues:** fingerprints or paths may change, causing issues to close and reopen.
5. **Overlooking coverage reports after moves:** stale paths can prevent reports from mapping onto new code.
6. **Disabling analysis on new directories:** can mask real issues introduced inside moved or rewritten logic.
7. **Comparing metrics across different baselines:** changing baselines, exclusions, or scanner versions creates shifts unrelated to code quality.
8. **Using shallow checkouts without checking SCM warnings:** missing history can leave blame or new-code detection incomplete.
9. **Mixing renames, refactors, and behavioral changes in one giant diff:** makes finding origins hard and slows down reviewers.

## 11. Review Checklist for PRs with Renames or Refactors

- [ ] Source commit, target commit, and baseline are clearly identified.
- [ ] SCM diff accurately detects file renames/moves or detection limits are documented.
- [ ] Old and new files are reconciled; no unintended duplicate copies remain.
- [ ] SCM metadata and blame are sufficient for the scanner.
- [ ] Coverage reports map cleanly to post-change paths.
- [ ] Old findings are checked at new locations; new findings are verified against rules.
- [ ] Complexity is read per function using the right metric type.
- [ ] Duplication is read across matching scope and calculation rules.
- [ ] Tests confirm behavior did not change outside PR intent.
- [ ] Gate results attach to the right commit, baseline, and config version.

## 12. Practical Guidelines

- Treat renames and refactors as changes requiring verification via diffs, SCM history, and code context.
- Never assume all tools share the same rename algorithm or new-code definition.
- Separate renames/moves from behavioral changes into distinct commits when possible.
- Ensure CI checks out and passes sufficient SCM metadata per scanner requirements.
- Inspect issue fingerprints and finding locations after renaming, moving, or splitting/merging functions.
- Verify coverage report mappings and metric scopes before judging change quality.
- Retain baseline, scanner version, profile, and artifacts to compare runs.
- Never broadly exclude refactored code simply to avoid gate failures; resolve data or detection issues at the root cause.

When teams understand how SCM and scanners detect renames, refactors, and new code, continuous inspection results reflect codebase history more accurately. This preserves links between old findings and moved logic, catches new issues in actual changes, and supports evidence-based Quality Gate decisions.

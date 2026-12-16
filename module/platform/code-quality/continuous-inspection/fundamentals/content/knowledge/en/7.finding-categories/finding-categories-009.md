# Never Double-Count Duplicate Alerts as Independent Bugs

In continuous code quality inspection, the same problem can appear across multiple CI runs, multiple reports, or multiple analysis tools. If every occurrence is summed as a new defect, the team will misjudge technical debt scale, prioritize inaccurately, and risk failing quality gates due to inflated counts. Conversely, merging findings solely because their text looks similar can hide independent bugs.

Therefore, teams must distinguish **repeated alerts**, **duplicate findings**, **multiple locations sharing a pattern**, and **independent defects**. The goal of deduplication is to accurately recognize the same finding across analysis runs, preserve related evidence and locations, and avoid dropping distinct cases that require fixing. This is a vital part of finding triage and tracking new-code quality in commits, pull requests (PRs), and CI.

## 1. Why Can an Alert Appear Multiple Times?

An alert can be recorded repeatedly for several distinct reasons. Before incrementing counts or closing an issue, understand how it repeated.

### 1.1. The same issue is re-reported across multiple scans

CI typically runs analysis on every new commit or PR update. If an issue remains unfixed, the scanner can re-detect the same rule at the same location across runs. This is usually **the same persistent issue**, not a brand-new bug introduced on every CI run.

For example, a function still contains an unsafe data-access call. CI analyzes commit one, commit two, and commit three, reporting the same rule in the same function each time. If historical aggregation stores three records without recognizing they belong to one issue, a dashboard could display three bugs when only one spot needs fixing.

### 1.2. One run creates multiple records for the same finding

A single analysis pass can ingest data from multiple steps, plugins, or report formats. If the same report is imported twice, or an integration retries an event after a timeout, the system may receive identical records. This is an ingestion or integration problem requiring run IDs and identity keys to prevent duplicate issue creation.

### 1.3. Multiple rules detect the same root cause

Two different rules may warn on the same code snippet or behavior. For example, one input-handling pattern violates both a null-check rule and a risky-condition rule. The two alerts may be related without necessarily being a single issue: they can highlight two distinct facets of the same code.

Teams need to inspect rule content, location, and remediation. Only merge if they genuinely describe the same problem and fixing one root cause fully resolves both findings. If the two rules require different edits, keep them separate.

### 1.4. Multiple locations share the same code pattern or issue type

A coding mistake can be copied into several functions or modules. Those locations may share the same root-cause type yet remain distinct code spots needing inspection and possibly individual fixes.

For example, three endpoints concatenate request input into SQL queries. They share the same injection-risk pattern, yet each endpoint is a separate usage site. Do not collapse them into a single issue, fix one endpoint, and overlook the other two. You can group them under a shared theme or root cause for coordination, while preserving each occurrence and its remediation status.

### 1.5. Duplicated code creates similar findings

When a snippet is copy-pasted across places, the same rule can fire on each copy. These may be multiple occurrences sharing a common origin, though how many spots need fixing depends on structure and code sharing. The duplication metric measures repeated code per tool rules; the issue count across copies is a separate measurement. Never treat clone-block count and issue count as the same quantity.

## 2. Distinguishing Commonly Confused Concepts

| Concept | Meaning | Appropriate counting |
|---|---|---|
| Finding record | A record emitted by a scanner or integration | Used for data provenance; not necessarily a unique issue |
| Unique issue | A problem identified by a stable ID within project scope | Count once even if re-reported across scans |
| Occurrence | A specific code location containing a finding | Preserve each site if they require separate fixes |
| Root-cause group | Set of issues/occurrences with a related cause or fix | Used for analysis and coordination; does not replace issue counts by default |
| Similar alerts | Two findings with near-identical text not yet confirmed as one problem | Require review before merging |
| Code clone | Duplicated code block per tool algorithm | Tracked via duplication metrics and clone locations |

A system may show one issue with multiple occurrences, or multiple issues grouped together. Exact organization depends on the tool. When reading a dashboard, check whether the displayed number counts unique issues, occurrences, groups, or raw records.

## 3. Example: One Issue Repeating Across CI Runs

Suppose rule `R-101` detects an API call potentially using an unchecked value in `src/payment/DiscountService.java`. The issue remains unfixed across three commits.

| Analysis run | Commit | Rule | Location | Message | Interpretation |
|---|---|---|---|---|---|
| 1 | `a10f2c1` | `R-101` | `DiscountService.java:42` | Value may be null | Issue detected for the first time |
| 2 | `b21a3d2` | `R-101` | `DiscountService.java:42` | Value may be null | Same persistent issue |
| 3 | `c32b4e3` | `R-101` | `DiscountService.java:44` | Value may be null | Likely the same issue after line shift; verify fingerprint/context |

If stable identity confirms all three records belong to the same issue, the current-state report should show one open issue with detection history across three runs. Do not report three new issues just because there are three records.

If by the third commit the developer fixed the old spot while a different call at line 44 now violates the same rule, that may be a new issue. Matching rule key and file name alone is insufficient; cross-check the expression, symbol, location, and code context.

## 4. Finding Identity for Duplicate Detection

Deduplication needs consistent identification to link the same issue across runs. Many systems use a fingerprint or issue ID derived from finding attributes.

### 4.1. Attributes that can feed into a fingerprint

Depending on the tool, a fingerprint may rely on:

- Project or component key.
- Rule key and rule version/identifier.
- Normalized file path.
- Related symbol, function, method, or code construct.
- Location or code region, combined with context to tolerate minor line shifts.
- Normalized subset of content or message with stable parameters.
- Branch/PR context or analysis scope identifier.

Not every tool uses all of these fields. Some generate fingerprints directly in the scanner; others manage issue identity on the server. Teams should use the product's built-in mechanism instead of inventing ad-hoc IDs by guesswork.

### 4.2. Why not rely on line numbers alone?

Line numbers shift easily when comments are added, formatters run, or code is refactored. If a fingerprint uses `file + line` alone, an existing issue can look like a new issue whenever lines move. Conversely, two independent issues on the same line with different expressions can be wrongly merged.

Thus, good identity combines rule, file, symbol, or code context. When code moves significantly or undergoes major refactoring, even strong fingerprints can lose continuity; in those cases, inspect history or verify manually.

### 4.3. Identity scope

Do not assume matching fingerprints everywhere represent the same issue. Check project, branch, and revision context. A library used in two repositories can share the same rule and message yet have two owning teams and two fix lifecycles. Likewise, an alert on a release branch may need tracking independent of the development branch once the two diverge.

Identity scope should align with how the tool manages projects and branches. When aggregating at the product level, related issues can be linked while preserving records and statuses per project/branch per system policy.

## 5. Decision Rules for Merging

Do not merge merely because two alerts share the same message or rule. Consider both substance and remediation.

### 5.1. Can be treated as the same issue when

- Same project and matching management scope.
- Same rule or same problem definition.
- Same logical location/symbol, or evidence that location merely shifted due to code edits.
- Same root cause and the same fix resolves the findings.
- The new record is simply a re-scan or re-delivery of an existing finding.

### 5.2. Should stay separate issues when

- They sit in different code locations and each spot requires independent fixing/inspection.
- Same rule, but distinct inputs, data flows, or triggering conditions.
- Two rules point to two different problems, even inside the same function.
- One finding was fixed while a new finding appeared elsewhere.
- They belong to projects or branches with separate lifecycles and ownership.

### 5.3. When evidence is insufficient, keep in review

If only text similarity exists without a reliable fingerprint, mark it as a duplicate candidate for owner review. Do not automatically close or delete findings. A brief review checking root cause and fix path costs far less than masking an independent bug and rediscovering it later.

## 6. Deduplication Workflow in the Analysis Pipeline

A dedup workflow can follow these steps:

```mermaid
flowchart TD
    A[Receive finding from scanner] --> B[Normalize metadata]
    B --> C[Generate or read fingerprint]
    C --> D{Matching issue exists?}
    D -->|Yes, same identity| E[Update existing issue]
    D -->|No| F{Similar candidate exists?}
    F -->|No| G[Create new issue]
    F -->|Yes| H[Review root cause and location]
    H --> I{Confirmed same problem?}
    I -->|Yes| E
    I -->|No| G
    E --> J[Store occurrence and scan history]
    G --> J
    J --> K[Update measures and quality gate]
```

### 6.1. Collecting and normalizing data

Before matching, normalize paths, rule keys, project names, branches, and location metadata under a consistent convention. For example, the same file might appear as an absolute path on one runner and a relative path on another. Without normalization, one issue can split into two distinct findings.

Normalization must also avoid stripping away distinguishing details. Never drop paths, symbols, or rule parameters in a way that makes unrelated alerts look identical.

### 6.2. Matching stable identity

Prefer official IDs or fingerprints provided by the scanner/server. When a finding matches an existing issue, update its latest observed status, revision, current location, and history. Do not spawn a new issue on every run when the underlying problem is the same.

### 6.3. Routing similar cases to review

Fuzzy matching can surface findings with similar messages, rules, or snippets. This should remain a suggestion step only. A reviewer must verify whether they share a root cause and can be solved by the same change.

### 6.4. Preserving occurrences and evidence

When merging duplicate records, keep the originating tools, runs, commits, locations, and related logs. Dedup does not mean erasing audit trails. If an issue has multiple occurrences, record each spot so the fixer addresses all of them.

### 6.5. Updating status after re-scanning

Once code is fixed, a fresh analysis run confirms whether the issue disappeared, persists, or returned. Close issues only per valid results and tool lifecycle rules. If a scanner no longer reports an issue because a file was excluded or analysis failed, never conclude the bug was fixed.

## 7. Issue Lifecycle and Related Statuses

Dedup must coordinate with the issue lifecycle to avoid corrupting history.

| Conceptual status | Meaning | Action on new scan |
|---|---|---|
| New / Open | New finding or still awaiting resolution | Record issue and accountable owner |
| Confirmed | Verified as an actual issue | Keep open until remediated |
| In progress | Being investigated or fixed | Update evidence and fix revision |
| Resolved / Fixed | Valid analysis confirms issue is gone | Save history and fixed revision |
| Reopened | Issue reappeared per tool rules | Link prior history if truly the same issue |
| False positive | Verified alert does not apply | Save rationale and evidence; avoid needless recreation |
| Accepted risk / Won't fix | Risk accepted under process | Track separately and re-evaluate when context shifts |
| Duplicate | Record confirmed duplicate of another issue | Link to primary issue; keep source references |

Actual status names depend on the platform. `Duplicate`, `False positive`, and `Accepted risk` do not share the same meaning: duplicate describes a relationship between records; false positive concludes on alert validity; accepted risk decides to tolerate a real or unresolved risk.

Do not use duplicate status in place of classifying a false positive. A false alarm is not a duplicate of another issue. Nor close an issue merely because it was grouped under a root cause; ensure the primary issue covers every location and required fix.

## 8. Impact of Dedup on Metrics and Quality Gates

Dedup changes how counts behave, so clearly define which metrics count unique issues and which count occurrences.

### 8.1. Unique issues vs. occurrences

Suppose a rule detects the same defect at four sites across three CI runs:

- There may be 12 raw finding records (4 locations × 3 scans).
- There are 4 active occurrences if all four sites remain.
- There may be 1 root-cause group if all four sites share one cause.
- Unique issue count depends on the tool's model; it may be 4 issues linked in one group.

Do not pick a single number and vaguely call it "bug count." Reports must state clearly whether they show raw records, issues, occurrences, or root-cause groups.

### 8.2. Impact on issue density

When calculating finding density, the numerator requires a stable counting rule. If an issue is re-counted on every run, issue density scales with CI run frequency instead of reflecting active problems. Typically, snapshot reports should count active unique issues within the scope and revision; occurrence or history reports need distinct names.

If an issue has multiple independent locations requiring fixes, occurrence count can be reported separately alongside issue/group count. Both numerator and LOC denominator must share the same scope, and counting rules must apply consistently across runs.

### 8.3. Quality gates and new code

Quality gates may place conditions on new issue counts, severity, coverage, or other measures. If the same issue is re-submitted on every PR run, the system must link it to the existing issue so it is not miscounted as new. However, a new issue in another location must not be ignored merely because its rule key matches an old issue.

Teams must inspect how their platform identifies new issues, branch baselines, fingerprints, and duplicate statuses. When changing dedup rules, evaluate impact on history and gates before broad rollout.

### 8.4. Tracking both absolute counts and history

A useful dashboard can display:

- Open unique issues by severity and category.
- New issues introduced in the revision or reporting period.
- Active occurrences by file/module.
- Duplicate finding records linked or excluded from primary counts.
- Root-cause groups and remaining locations to fix.
- Fixed, reopened, false positive, and accepted risk issues.

Thus, dedup cuts noise without losing visibility into breadth of impact.

## 9. Examples of Handling Easily Confused Cases

| Scenario | Appropriate decision | Rationale |
|---|---|---|
| Same rule, same symbol, same logical spot across 5 scans | Link into one issue, store 5 observations | Same unfixed problem |
| Same rule appearing in 3 independent functions | Keep 3 occurrences/issues; optionally group by root cause | Each function must be checked and fixed |
| Two rules flag the same expression but require different fixes | Keep separate or link as related | Same location does not mean same problem |
| Two identical reports uploaded twice in one build | Dedup by run/fingerprint and check idempotency | One analysis pass must not spawn duplicate issues |
| Alert shifts from line 40 to 45 after adding comments | Cross-check fingerprint and symbol before deciding | Line shift does not necessarily mean a new issue |
| Two files contain the same dangerous snippet from copy/paste | Keep each location; optionally group by pattern/cause | Every copy may need fixing |
| Old issue vanishes because directory was excluded | Do not auto-mark Fixed | Missing scan data does not prove code was fixed |
| Issue is marked false positive | Keep false-positive rationale; do not treat as duplicate | That evaluates alert validity |

## 10. Example PR Triage Workflow

Suppose a PR edits a data-validation function and CI returns eight finding records. The team identifies:

- Three records are the same alert seen in prior runs.
- Two alerts sit in two different endpoints under the same rule.
- Two different rules flag the same expression; check whether they share the same fix.
- One alert was verified as a false positive in a previous review.

Handling workflow:

1. Cross-check project, PR, commit SHA, rule key, and fingerprint for each record.
2. Link the three repeated records to the existing issue; update latest observation.
3. Keep the two endpoints as two separate occurrences to check both call paths.
4. Review the two rules on the same expression, merging only if same root cause and same fix.
5. Preserve the false-positive status with evidence and scope; confirm config does not endlessly recreate the alert.
6. Compute new-issue count per tool rules, then inspect severity and quality gate.
7. After fixing, run CI on the new commit and confirm each occurrence disappeared from the right scope.

This example shows finding-record count cannot be used directly as new-defect count. Identity, location, history, and status must be resolved before aggregating.

## 11. Common Mistakes in Deduplication

| Mistake | Consequence | Prevention |
|---|---|---|
| Comparing alert messages only | Wrongly merges distinct bugs | Use rule key, fingerprint, symbol, path, and context |
| Using line number alone as ID | New issues spawned when code shifts | Use more stable identity and support history matching |
| Merging all alerts of the same rule | Hides multiple independent sites | Track individual occurrences and causes |
| Counting every scan as a new issue | Inflates issue counts and issue density | Separate finding events from issue snapshots |
| Deleting duplicate records from raw data | Loses auditability and traceability | Retain history; link duplicates to primary issue |
| Merging issues across all projects/branches | Wrong owners and lifecycles | Respect project, branch, and release scopes |
| Closing issues when absent from a report | Hides bugs caused by missing reports or exclusions | Verify scan success and scope before resolving |
| Treating false positives as duplicates | Misclassification and distorted metrics | Use status matching the finding's meaning |
| Skipping rule review on scanner upgrades | Fingerprints or rule behavior may change | Record versions and check migration/release notes |

## 12. Implementation and Governance Principles for Dedup

To keep the workflow stable, teams should agree on:

1. **Identity source:** use tool-supported issue IDs/fingerprints; document cross-run linking rules.
2. **Dedup scope:** define dedup within project, branch, PR, or across projects; never merge across ownership boundaries without governance.
3. **Confidence:** auto-merge strong identity matches; route near-matches to review.
4. **Preserve evidence:** keep run ID, commit, source path, location, rule, severity, and status history.
5. **Handle multi-occurrences:** retain each site and track individual fix status as needed.
6. **Transparent reporting:** distinguish issues, occurrences, duplicate records, and root-cause groups.
7. **Data quality checks:** catch duplicate upload events, stale reports, unstable paths, and fingerprint drift.
8. **Review exceptions:** require rationale for duplicate, false positive, and accepted risk; record verifier and timestamp.
9. **Verify after fixes:** re-run on the exact commit and confirm all occurrences under the issue are resolved.
10. **Assess metric impact:** when modifying dedup, review issue count, new issues, density, and quality gates to avoid unexpected shifts.

## 13. Checklist Before Aggregating and Reporting

- [ ] Identified whether a record represents a finding record, issue, occurrence, or root-cause group.
- [ ] Checked originating project, branch, PR, commit, and scan run.
- [ ] Used rule key and stable fingerprint/issue ID where available.
- [ ] Did not rely on message text or line number alone to declare duplicates.
- [ ] Verified shared root cause and shared fix before merging.
- [ ] Preserved independent code locations as separate occurrences.
- [ ] Linked repeated records across scans to the existing issue.
- [ ] Retained history and source evidence for auditing.
- [ ] Properly distinguished duplicate, false positive, and accepted risk.
- [ ] Resolved issues only when a valid scan confirms the problem is gone.
- [ ] Issue count and issue density do not double-count by CI run frequency.
- [ ] Quality gate accurately evaluates new issues and the right revision.
- [ ] Dashboard clearly distinguishes unique issues and occurrences where needed.

## 14. Key Terms to Remember

| Term | Meaning |
|---|---|
| Finding record | Detection record sent by a scanner or integration |
| Issue | Problem managed under a single identity and lifecycle |
| Occurrence | Specific location where a problem appears |
| Deduplication | Process of recognizing and linking duplicate records |
| Fingerprint | Identifier used to recognize the same finding across runs |
| Duplicate candidate | Finding that appears duplicate but needs verification |
| Root cause | Underlying cause producing one or more defect symptoms |
| Root-cause group | Group of issues/occurrences sharing a related cause |
| Code clone | Duplicated code block per tool criteria |
| False positive | Alert verified as inapplicable or invalid |
| Accepted risk | Risk reviewed and accepted under policy |
| Reopened issue | Closed issue reappearing under management rules |

Avoiding double-counting duplicate alerts as independent bugs keeps metrics aligned with actual work needed. To avoid hiding real defects, merging must rely on identity and evidence of a shared root cause; independent locations, different rules, and separate lifecycles must stay clear. When teams distinguish issues, occurrences, finding records, and root-cause groups, they triage more accurately, compute trustworthy issue density, and use quality gates to control new-code quality in CI.

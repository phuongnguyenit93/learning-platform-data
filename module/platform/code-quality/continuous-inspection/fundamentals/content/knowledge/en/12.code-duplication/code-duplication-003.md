# Duplication Percentage and Denominator Scope

Duplication percentage (or duplication density) indicates how much of the total code lines included in the measurement is recognized by the tool as duplicated. This number is only meaningful when it is clear **which lines the numerator counts, which lines make up the denominator, and which scope the measurement applies to**.

For example, a report showing 4% duplication is not enough to conclude whether code quality is good or bad. You need to know whether 4% was calculated on the new code of a pull request, the branch's new code period, or the entire project; whether auto-generated files are excluded; and what rules the tool uses to count a duplicated block.

In Continuous Inspection, understanding the denominator properly helps the team compare results fairly, configure appropriate Quality Gates, and avoid wrong conclusions when analysis scope settings change.

## 1. How is duplication percentage calculated?

A commonly used general model is:

`Duplication percentage = Duplicated lines / Eligible lines × 100%`

Where:

- **Duplicated lines (numerator):** the number of lines determined by the tool to belong to duplicated code segments according to its detection rules.
- **Eligible lines (denominator):** the total number of eligible code lines included in the measurement within the selected scope.
- **Scope:** the set of code over which the metric is computed, such as new code, a pull request, a module, or the entire project.

This is a model for understanding the percentage. Exact counting, rounding, and line exclusion rules depend on the analysis tool. Some tools have separate metrics for duplicated lines, duplicated blocks, and duplication percentage; do not assume every platform uses the same algorithm or denominator.

### Simple calculation example

Suppose a module has 500 eligible lines of code. The tool reports 20 lines belonging to duplicated segments:

`20 / 500 × 100% = 4%`

The duplication percentage for that scope is 4%.

If the team excludes 100 lines of auto-generated code and after re-analysis there are 18 duplicated lines out of 400 eligible lines, the new rate is:

`18 / 400 × 100% = 4.5%`

The rate rose from 4% to 4.5% even though the number of duplicated lines fell from 20 to 18. The reason is that the denominator decreased more than the numerator. This is why you must inspect the numerator, denominator, and scope configuration rather than looking only at the percentage.

## 2. Numerator: which lines does the tool count as duplicated?

The numerator is typically based on duplicate blocks that the tool identifies as having similar structure or content. When an eligible code segment is found in multiple locations, the tool records the relevant lines according to its rules.

You must distinguish three quantities:

- **Duplicated blocks:** the number of blocks or groups of code segments identified as repeated.
- **Duplicated lines:** the number of lines counted as belonging to repeated blocks.
- **Duplication percentage:** the ratio of duplicated lines to the eligible denominator.

These three quantities are related but not interchangeable. A duplicated block can be a few lines or many lines long; two projects with the same number of duplicated blocks can still have very different duplicated line counts and percentages.

### How duplicated code segments are detected

A tool may normalize or ignore certain differences before comparing, such as whitespace, formatting, comments, or identifiers. Some tools use tokens, syntactic structure, or consecutive line/token thresholds to decide whether a segment qualifies as a duplicate.

Therefore, two code segments may be:

- Identical in content.
- Structurally identical while differing in variable names or literals.
- Similar in logic while differing in a few statements.
- Not detected as duplicated because the matching segment is too short or does not meet the tool's threshold.

Tools may use different rules per language. When reading a report, review documentation on duplicate block detection, minimum thresholds, and duplicated line calculation.

### Example of two similar code segments

```java
public BigDecimal calculateMemberDiscount(BigDecimal total) {
    if (total.compareTo(new BigDecimal("500000")) >= 0) {
        return total.multiply(new BigDecimal("0.10"));
    }
    return BigDecimal.ZERO;
}
```

```java
public BigDecimal calculatePartnerDiscount(BigDecimal total) {
    if (total.compareTo(new BigDecimal("500000")) >= 0) {
        return total.multiply(new BigDecimal("0.10"));
    }
    return BigDecimal.ZERO;
}
```

The two methods have nearly identical structures. If both represent the same discount rule, copying may force the team to edit multiple places when the rule changes. If they belong to two different business policies, merging them into one abstraction should be weighed carefully to avoid coupling separate responsibilities.

The tool detects similarity; deciding whether to refactor still requires reviewing business context.

## 3. Denominator: which lines are eligible to be counted?

The denominator is usually the total number of code lines within the analysis scope that satisfy the tool's counting rules. Not every line in the repository is necessarily included.

Lines or files may be excluded because they:

- Are auto-generated files (generated code).
- Belong to third-party libraries or vendor directories.
- Are build output, minified files, or artifacts.
- Reside in directories or files configured for exclusion.
- Do not belong to a language or file type supported by the tool.
- Do not satisfy the tool's line-counting rules, such as blank lines or comments in certain measurement methods.

Exact exclusions vary across tools. Do not assume that blank lines, comments, or all test files are excluded. Inspect the configuration and file-level reports to know precisely what makes up the denominator.

### Example of denominator change

Suppose a repository has:

| File group | Line count | Counted? |
|---|---:|---|
| Application code | 700 | Yes |
| Auto-generated code | 200 | Excluded by configuration |
| Vendor libraries | 100 | Excluded by configuration |
| Total physical lines | 1,000 | Not the final denominator |

If only 700 lines of application code are eligible for measurement, the denominator is 700, not 1,000. If the tool reports 35 duplicated lines in that scope, the percentage is 5%.

`35 / 700 × 100% = 5%`

When comparing two analysis runs, if one includes auto-generated code while the other excludes it, the percentages no longer share the same baseline. A changed result may come from configuration rather than a change in application code quality.

## 4. Measurement scope: new code, pull request, or entire project?

The same repository can have multiple duplication percentages because each report measures a different set of code.

| Scope | What the denominator represents | Purpose |
|---|---|---|
| Pull request | Eligible lines of code in the PR's changes | Evaluate code pending merge |
| New Code Period | Eligible lines considered new since a baseline or within the configured period | Track the quality of accumulated changes on a branch |
| Module / project component | Eligible lines in the selected module or component | Identify areas with high duplication |
| Overall project | Eligible lines in the entire project or branch | Track current state and general trends |

The measurement scope must match the question being answered. If the team wants to prevent new PRs from introducing duplicated code, look at metrics on new code or changed code depending on tool capabilities. If you want to understand existing technical debt, look at the entire project.

### Measurement scope differs from similarity search scope

An important point is that **the set of lines used as the denominator** and **the set of code the tool searches for similar segments** are not necessarily the same.

For example, a PR adds a new code segment similar to an existing segment in an old file:

- The PR's measurement scope may count only new lines in the PR.
- The tool may compare the new segment against the entire repository to find similar segments.
- What gets counted toward the PR's duplicated lines depends on the tool's finding attribution rules.

This helps detect copying legacy logic into new code without necessarily counting all legacy code lines in the PR's denominator. However, the exact handling must be verified in the tool in use; do not infer it solely from the metric name.

## 5. Comparing duplication percentages across scopes

Suppose a project has 10,000 eligible lines, of which 600 are counted as duplicated:

`600 / 10,000 × 100% = 6%`

A new PR has 200 eligible lines, of which 20 are detected as duplicated under the PR's measurement:

`20 / 200 × 100% = 10%`

The two percentages answer two different questions:

- 6% describes the duplication level of the entire project.
- 10% describes the duplication level within the PR scope as calculated by the tool.

The PR has a higher rate than the project, yet adds only 20 duplicated lines. That does not mean the PR creates 10% duplication across the whole project. If the PR is merged, the new project-wide percentage must be recalculated across the post-merge code set and counting rules.

### Example of new code and old code

A project has 8,000 eligible lines of old code and 2,000 lines of new code in the period:

| Scope | Eligible lines | Duplicated lines | Duplication |
|---|---:|---:|---:|
| Old code | 8,000 | 560 | 7% |
| New code | 2,000 | 80 | 4% |
| Overall project | 10,000 | 640 | 6.4% |

The team can see that new code has a lower rate than old code. This is a positive sign, though specific duplicated segments still need inspection to see whether they pose maintenance risks.

You cannot simply average 7% and 4% to get the overall project rate. The aggregated rate must use total duplicated lines divided by total eligible lines:

`(560 + 80) / (8,000 + 2,000) × 100% = 6.4%`

## 6. Factors that change the percentage without necessarily changing logic

Duplication percentage can rise or fall due to many factors:

| Factor | Possible impact |
|---|---|
| Adding new non-duplicated code files | Denominator increases; percentage may drop even if duplicated lines stay the same |
| Deleting files with many repeated segments | Both numerator and denominator decrease; percentage may rise or fall |
| Changing exclusions | Denominator and numerator may both change |
| Changing block/token thresholds | Tool detects more or fewer segments |
| Changing scanner version or algorithm | Detection results may differ |
| Moving code to another module | Percentages in each module change by scope |
| Adding auto-generated or vendor code | May change denominator if those files are counted |
| Changing the New Code Period baseline | Measured new-code set changes |

Therefore, when the rate fluctuates unexpectedly, inspect duplicated lines, eligible lines, file lists, exclusions, scanner version, and baseline.

## 7. Common misinterpretations

- **Looking only at the percentage:** 5% of 100 lines and 5% of 100,000 lines represent different problem scales. Look at both numerator and denominator.
- **Assuming a drop in percentage is always good:** A rising denominator from adding lots of non-duplicated code can lower the percentage while old repeated segments remain untouched.
- **Comparing two reports with different scopes:** PR, new code, and overall project do not use the same set of lines.
- **Treating every similar segment as bad design:** Some repetition is intentional or helps separate business policies.
- **Excluding files to make numbers look good:** Broad exclusions can hide problems and break comparability.
- **Assuming all tools count identically:** Algorithms, block thresholds, and line-counting methods may differ.
- **Using block counts instead of line counts:** A few long blocks may affect more lines than many short blocks.

A good report should allow tracing from the percentage back to files, blocks, counted lines, and analysis configuration. If only a single aggregate number exists, the team lacks enough evidence to decide where to refactor.

## 8. Using duplication in a Quality Gate

A Quality Gate can set a condition on duplication in new code to prevent changes from continuing to introduce repeated segments into the system.

Illustrative example:

| Element | Condition |
|---|---|
| Metric | New code duplication percentage |
| Failure operator | Greater than |
| Threshold | 3% |
| Scope | PR new code or branch new code period |
| Meaning | Gate fails when the duplicated line rate exceeds 3% |

The 3% threshold is only an example. The team must calibrate it based on language characteristics, project type, and how the tool computes duplication.

Before applying a gate, verify:

- By what rules the numerator counts lines belonging to blocks.
- Which files and line types make up the denominator.
- Whether the scope is PR, New Code Period, or overall code.
- Whether the tool compares new code against old code or only within new code.
- Whether exclusions are consistent across runs.
- Whether missing data or insufficient scope has its own status or is treated as 0.

A gate on new code helps prevent new technical debt from accumulating. Overall reports remain necessary to identify legacy code areas with high duplication and plan improvements.

## 9. Handling unexpected percentage changes

When duplication rises or drops suddenly, do not immediately conclude that the team just wrote better or worse code. Investigate in order:

1. Confirm both reports use the same scope: PR, New Code Period, module, or overall.
2. Compare duplicated lines and eligible lines, not just the percentage.
3. Check the list of counted files and excluded files.
4. Confirm the baseline, reference branch, and commit SHA.
5. Check scanner version, configuration, and block detection thresholds.
6. Open the duplicate blocks to determine whether they share the same business meaning.
7. After changing code or configuration, re-run analysis on the same basis and record the reason for the change.

For example, duplication drops from 6% to 4% after adding 5,000 new non-duplicated lines of code. If duplicated lines remain 600, the rate dropped solely because the denominator grew. The team has not actually removed any duplicated code segments.

Conversely, if the rate rises after excluding auto-generated code, the measurement may have become more focused on code directly maintained by the team. Read the figures and configuration before evaluating trends.

## 10. Evidence-based duplication improvement

Once duplicated segments are identified, the team should evaluate their meaning before refactoring.

Questions to ask:

- Do the two segments implement the same business rule?
- Do they frequently change together?
- If one segment is edited, does the other need a corresponding edit?
- Can a shared function or module be created without mixing two independent policies?
- Does extraction increase coupling or create an overly generic abstraction?
- Are there enough tests to protect behavior before and after refactoring?

Common handling approaches:

- Extract shared logic into a function or module when responsibilities are genuinely identical.
- Use configuration or data tables instead of repeated conditional blocks if that makes rules clearer.
- Separate common transformations from distinct policies.
- Keep intentional duplication when two flows must stay independent for business or operational reasons, while documenting the rationale when needed.
- Prioritize repeated blocks in new code and frequently modified areas.

After refactoring, run tests and re-analyze. Confirm duplicated lines, eligible lines, and percentage within the same scope. A prettier percentage with harder-to-understand code is not a quality improvement.

## 11. Checklist for reading duplication percentage

- [ ] Know whether the metric being viewed is duplicated lines, duplicated blocks, or duplication percentage.
- [ ] Identified the numerator and the tool's block-counting rules.
- [ ] Know which lines and files make up the denominator.
- [ ] Identified whether the scope is PR, New Code Period, module, or overall project.
- [ ] Distinguished measurement scope from similarity search scope.
- [ ] Generated files, vendor code, build outputs, and exclusions are clearly managed.
- [ ] When comparing two reports, configuration and baseline share the same basis.
- [ ] Inspected absolute line counts alongside the percentage.
- [ ] Duplicate blocks are reviewed in business context before refactoring.
- [ ] Quality Gate uses the right metric, threshold, and scope.
- [ ] After edits or config changes, re-analyze and keep an audit trail of changes.

## Conclusion

Duplication percentage is the ratio between the number of lines identified by the tool as belonging to duplicated code segments and the total eligible lines within the measurement scope. The numerator depends on how duplicate blocks are detected and counted; the denominator depends on file types, counted lines, exclusions, and scopes such as pull request, New Code Period, or overall project.

To read duplication properly, the team needs to inspect duplicated lines, eligible lines, percentage, baseline, and analysis configuration. When measurements share the same basis, the percentage enables reliable trend tracking and supports refactoring decisions. Combining metrics with reviews of concrete code segments helps reduce repetition while preserving understandable design, proper business responsibilities, and ease of maintenance.

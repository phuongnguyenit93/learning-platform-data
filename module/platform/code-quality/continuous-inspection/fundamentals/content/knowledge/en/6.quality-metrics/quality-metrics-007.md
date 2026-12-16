# Aggregating Across Modules Without Misusing Percentage Averages

When a repository contains multiple modules, teams often want to view coverage, duplication, and complexity at both the module level and the repository level. A common aggregation mistake is taking the simple arithmetic average of each module's percentage. That calculation can distort the overall picture because modules vary widely in size.

To aggregate accurately, preserve the raw counts behind each ratio: numerator, denominator, and measurement scope. For ratios sharing the same definition and unit, sum the numerators, sum the denominators, and compute the ratio once at the target reporting level. For complexity, aggregate counts using an appropriate unit such as total complexity points over function count, while inspecting distributions and hotspots. Not every metric can be summed or averaged the same way.

## Distinguishing Module Rates from System-Wide Rates

Suppose Module A has 90% coverage and Module B has 10% coverage. Their arithmetic mean is 50%. Yet if A has 90 executed lines out of 100 executable lines, while B has 10 executed lines out of 1,000, the overall coverage is:

\[
\frac{90+10}{100+1000}\times100\%=9.09\%
\]

The number 50% answers "what is the unweighted average of the two module ratios?" The number 9.09% answers "what percentage of total executable lines across the selected scope were executed?" When a dashboard says "repository coverage," readers normally expect the second answer.

For a ratio defined as:

\[
R_i=\frac{N_i}{D_i}
\]

where \(N_i\) is the numerator and \(D_i\) is the denominator of module \(i\), the pooled ratio across modules sharing the same measurement scope is:

\[
R_{pooled}=\frac{\sum_i N_i}{\sum_i D_i}
=\frac{\sum_i (R_i\times D_i)}{\sum_i D_i}
\]

This is a denominator-weighted average. The denominator represents the actual scale of data participating in the ratio; it serves as the natural weight for aggregation.

An unweighted arithmetic average can still be useful if the question is "what is the average ratio of a typical module?" Here, each module is intentionally given equal weight regardless of size. Name such a metric clearly—for instance, **unweighted mean module coverage**—and never label it repository coverage.

## Preparing Data Before Aggregation

Even a correct formula produces wrong results if inputs do not share the same scope. Before rolling up metrics, align on:

- **Aggregation unit:** file, package, module, service, or full repository. Every report must state which level is displayed.
- **Metric definition:** identical formula, coverage type, duplicated-line counting rule, or complexity type.
- **Code scope:** consistent inclusion/exclusion rules for production code, test code, generated code, vendor directories, and config files.
- **Data snapshot:** modules must be analyzed on the same commit or CI snapshot, using matching scanner versions and rule/profile settings.
- **Module boundaries:** each file maps to a single module under stable rules. Shared files must not be double-counted when rolling up to the repository level.
- **Missing data:** distinguish not-applicable modules, unanalyzed modules, report import failures, and zero denominators.

If a repository spans multiple languages or tools, verify whether metrics are genuinely comparable. For instance, coverage or complexity definitions may differ across tools and languages. Avoid pooling quantities with differing definitions merely because both are displayed as percentages or integers.

## Aggregating Coverage Correctly

Coverage indicates what portion of executable code ran during tests. Tools may report line coverage, branch coverage, or condition coverage. Each type has its own numerator and denominator and must be aggregated independently.

For line coverage:

\[
Coverage_{line}=\frac{\text{Covered executable lines}}{\text{Total executable lines}}\times100\%
\]

At the repository level:

\[
Coverage_{repo}=\frac{\sum CoveredLines_i}{\sum ExecutableLines_i}\times100\%
\]

Example:

| Module | Covered Lines | Executable Lines | Module Coverage |
|---|---:|---:|---:|
| Orders | 900 | 1,000 | 90% |
| Identity | 100 | 10,000 | 1% |
| **Total** | **1,000** | **11,000** | **9.09%** |

The simple mean of the two ratios is 45.5%, whereas combined coverage is 9.09%. Because the Identity module has far more lines, it carries greater weight in the overall total. Individual module ratios should still be shown because they reveal which modules have low coverage; the pooled ratio evaluates the full codebase scope.

Branch coverage must be calculated as total covered branches divided by total measured branches. Do not combine line counts with branch counts, and do not average line coverage and branch coverage into a single metric. If a file has zero measurable branches, follow the tool's convention for not applicable.

Coverage does not prove tests verify correct behavior. When aggregating, also surface executable line counts, file coverage completeness, and low-coverage modules. A high overall ratio can hide an untested critical module; a low overall ratio may be pulled down by one large module currently adding tests.

## Aggregating Duplication Correctly

Duplication is typically expressed as duplicated line count or the ratio of duplicated lines to total lines in scope. Specific formulas depend on the tool; use the exact numerator and denominator definitions from reports.

If the tool reports duplicated-line ratios:

\[
DuplicationRate_{repo}=\frac{\sum DuplicatedLines_i}{\sum LinesOfCode_i}\times100\%
\]

Example:

| Module | Duplicated Lines | Total Lines of Code | Module Rate |
|---|---:|---:|---:|
| Billing | 50 | 1,000 | 5% |
| Reporting | 300 | 3,000 | 10% |
| **Total** | **350** | **4,000** | **8.75%** |

The arithmetic mean is 7.5%, whereas the pooled rate is 8.75%. Reporting's larger denominator gives its ratio greater weight in the repository-wide calculation.

Duplication has a boundary subtlety: the same block of code can appear across two or more modules. A tool may count duplicated lines per file, per block, or via custom attribution. If you sum module metrics where each module already counted the full shared duplicated block, the total may double-count the same evidence. Check the tool's attribution policy, or run analysis at the repository level to obtain totals under its exact algorithm. Do not sum counts manually if they are not independent.

Beyond ratios, inspect duplicated block counts, locations, and involved modules. Generated code, declarative configs, or syntactically similar blocks in independent business domains may warrant different treatment. Metrics signal where to investigate; not every similar block should be merged.

## Aggregating Complexity Without Hiding Hotspots

Complexity is usually measured at the function or method level. Cyclomatic complexity estimates independent paths through control flow; cognitive complexity estimates how hard logic is to understand under tool rules. These two metrics differ and must never be combined.

Suppose each function has a cyclomatic complexity score \(C_j\). You can compute:

- **Total complexity:** \(\sum_j C_j\), useful for seeing overall complexity volume in scope.
- **Average complexity per function:** \(\frac{\sum_j C_j}{\text{Function count}}\), useful for comparing averages when scopes and rules match.
- **Functions above threshold:** count of functions exceeding a team-chosen threshold, useful for spotting review hotspots.
- **Percentiles or distributions:** reveals the tail of the distribution, such as the most complex functions.

Example:

| Module | Total Complexity | Function Count | Mean per Function |
|---|---:|---:|---:|
| Orders | 30 | 10 | 3.0 |
| Accounts | 100 | 100 | 1.0 |
| **Total** | **130** | **110** | **1.18** |

The arithmetic mean of the two module averages is 2.0. The function-weighted mean across the system is 130 / 110 = 1.18. If you want each module weighted equally, 2.0 answers a question about the "average module"; it is not the average complexity of a function across the repository.

Do not rely solely on total complexity: larger modules naturally score higher because they contain more functions. Do not rely solely on averages either: a few extremely complex functions can be masked by many simple ones. Combine totals, per-function averages, threshold-exceeding counts, maximums, and distributions. To compute repository-wide percentiles, you need function-level data or granular histograms; you cannot average module percentiles to get an overall percentile.

Complexity per KLOC can aid density comparisons when measurement rules and languages match, provided KLOC and line-counting definitions are stated. Direct comparisons across languages or tools with different complexity rules can mislead.

## Other Aggregations: Counts, Ratios, and Statuses

Not every metric is a ratio. Choose aggregation methods suited to each metric's nature:

| Metric Type | Typical Aggregation | Notes |
|---|---|---|
| Bug, vulnerability, or issue counts | Sum unique issues in scope. | Deduplicate if the same issue appears across multiple reports or modules; segment by severity. |
| Issues per KLOC | Total unique issues divided by total KLOC in same scope. | Do not average module issue/KLOC rates to compute repository density. |
| Functions over complexity threshold | Sum unique functions exceeding threshold. | Ensure each function belongs to only one module during roll-up. |
| Warning resolution time | Compute from issue-level event records. | Prefer medians and percentiles over averages if long-tail outliers exist. |
| Quality Gate | Evaluate policy at the target decision level. | Never average module pass/fail statuses. |

A repository may hit its overall coverage goal while one critical module still has low coverage. High-level dashboards should pair pooled ratios with lists of high-risk or policy-failing modules. A repository-wide Quality Gate might require every critical module to pass a minimum threshold or enforce group-specific rules; make the policy explicit.

## Example Queries to Roll Up from Raw Data

Suppose data is stored per snapshot and module. First ensure every row maps cleanly to the right module and commit without join duplication. Coverage can be aggregated as follows:

```sql
SELECT
  SUM(covered_lines) AS covered_lines,
  SUM(executable_lines) AS executable_lines,
  100.0 * SUM(covered_lines)
    / NULLIF(SUM(executable_lines), 0) AS coverage_percent
FROM module_coverage
WHERE snapshot_id = :snapshot_id;
```

Duplication can be aggregated similarly if counts are independent and follow consistent tool definitions:

```sql
SELECT
  SUM(duplicated_lines) AS duplicated_lines,
  SUM(lines_of_code) AS lines_of_code,
  100.0 * SUM(duplicated_lines)
    / NULLIF(SUM(lines_of_code), 0) AS duplication_percent
FROM module_duplication
WHERE snapshot_id = :snapshot_id;
```

Average complexity per function requires summing scores and function counts:

```sql
SELECT
  SUM(total_cyclomatic_complexity) AS total_complexity,
  SUM(function_count) AS function_count,
  1.0 * SUM(total_cyclomatic_complexity)
    / NULLIF(SUM(function_count), 0) AS average_per_function
FROM module_complexity
WHERE snapshot_id = :snapshot_id;
```

`NULLIF` prevents division by zero. When a denominator is zero, represent the result as not applicable or missing data depending on context rather than substituting 0%. These queries are illustrative; adapt table and column names to your actual storage schema.

When joining multiple tables, aggregate each metric to the same granularity before joining. Joining a coverage table directly to an issues table in a one-to-many relationship multiplies coverage rows and inflates `SUM`. Using CTEs or pre-aggregated snapshot/module tables preserves row granularity. Always inspect row counts and spot-check a few modules before trusting totals.

## Missing Data, Zero Denominators, and Overlapping Scopes

Distinguish these three cases:

- **Data present and positive denominator:** calculate the ratio from numerator and denominator.
- **Data present and zero denominator:** ratio is undefined or not applicable—for example, a module with no executable lines for coverage.
- **No data or failed analysis:** insufficient basis to compute; never treat the module as 0% or 100%.

When a module lacks data, dashboards must clearly display missing or not-applicable status. Simply dropping the module silently from aggregation can mislead readers into thinking the entire repository was measured. You can also report analysis completeness, such as valid module snapshots over expected modules; that metric describes data completeness, not code quality.

Overlapping module scopes also introduce errors. If the same file is assigned to two modules or a shared package is counted under both a service and a library, total lines, function counts, and numerators get double-counted. Assign a single owner per shared file, split shared code into its own module, or roll up repository metrics directly from a deduplicated file set. Choose one consistent policy and document attribution rules.

## Comparing Trends Across Snapshots

A ratio shift can stem from quality changes or from denominator or scope shifts. For example, coverage dropping after adding a large untested module does not mean existing modules degraded. Conversely, deleting untested code can raise coverage even though tests did not improve.

When comparing over time:

1. Keep metric definitions, scanners, Quality Profiles, and include/exclude rules consistent; annotate any configuration changes.
2. Compare snapshots tied to identifiable commits and scopes; never merge reports from different commits into one result.
3. Persist both numerators and denominators per snapshot, not percentages alone.
4. Track added, removed, re-bounded, or reassigned modules.
5. View pooled ratios alongside per-module results to spot component-level effects.
6. Separate new-code metrics from overall metrics; they answer different questions.

A helpful report displays the repository-wide ratio, denominator scale, data completeness, and a table ranking high-risk modules. Avoid letting a single pooled ratio hide critical modules or anomalous changes.

## Module Aggregation Workflow

Teams can follow this workflow for every quality report generation:

1. **Lock the snapshot:** identify repository, commit, branch, PR, timestamp, and scanner version.
2. **Lock boundaries:** map files to modules, clarify shared files, and apply exclusion rules.
3. **Check completeness:** confirm each module has valid data for the metrics being aggregated; flag missing or N/A items explicitly.
4. **Store raw counts:** preserve numerators, denominators, function counts, issue counts, and required distribution data per module.
5. **Deduplicate:** ensure shared files, issues, functions, and code blocks are not double-counted.
6. **Recompute at target level:** sum independent quantities before computing ratios; weight function averages by function count; retain distributions for non-aggregatable metrics.
7. **Evaluate gates and outliers:** apply repository-level conditions and module-level minimums if required.
8. **Explain results:** present formulas, scope, missing data, outlier modules, and configuration changes.

Whenever numbers look surprising, verify raw figures for a few modules and recalculate independently by hand or with a separate query. Cross-checking quickly exposes join bugs, duplicated denominators, omitted modules, or flawed averaging formulas.

## Checklist Before Publishing Dashboards

- [ ] Every in-scope module has a valid snapshot or is explicitly marked missing/N/A.
- [ ] Ratios share identical definitions, units, and scope policies.
- [ ] Coverage divides total covered lines/branches by total measurable lines/branches.
- [ ] Duplication uses tool-aligned numerators and denominators, handling cross-module clones properly.
- [ ] Complexity is aggregated by function count or distribution; total points are not treated as a quality ratio.
- [ ] Files and issues are not double-counted during roll-up.
- [ ] Zero denominators and missing data are represented separately, never replaced with 0.
- [ ] New-code metrics are separated from overall metrics.
- [ ] Snapshots are comparable across commit, scanner, profile, and scope.
- [ ] Dashboards show formulas, denominator scale, and high-risk modules.

Module aggregation is valuable when it preserves both the big picture and differences across components. For coverage and duplication, sum raw counts and recompute the ratio over the total denominator. For complexity, aggregate scores against function counts and inspect distributions to expose hotspots. With clear boundaries, proper missing-data handling, and transparent formulas, teams can prioritize improvements from evidence rather than being misled by flawed averages.

# Linking Findings to Files, Lines, Commits, and Analysis Runs

A quality report is only useful when readers can trace an alert back to the exact code that produced it, know which commit the change belongs to, and understand which analysis run generated the result. A line like "there are 12 new issues" is not enough for a developer to investigate. The report needs to tell which repository, module, file, and location the issue is in; which rule detected it; which commit is being evaluated; which analyzer and configuration were used; whether the run completed fully; and what evidence supports the conclusion.

This linkage also prevents wrong decisions. Storing only file names and line numbers means a refactor or added lines can shift alert positions. Storing only a commit without an analysis run ID makes it hard to tell apart two runs on the same commit with different configurations. Storing only an analysis run ID without a commit SHA leaves readers unsure which exact source code was scanned. Therefore, reports must link multiple identifier layers: **code location, finding identity, code version, and analysis run**.

## Four Information Layers to Link

A finding in a report should be understood across four interrelated layers:

1. **Code location:** repository, module, file path, line or region, symbol, and related context.
2. **Finding identity:** finding ID, rule ID, fingerprint, and source IDs from the analyzer.
3. **Code version:** commit SHA, branch, pull request (PR), merge base, or the actual analyzed revision.
4. **Analysis run:** analysis/run ID, timestamp, status, tool version, quality profile, quality gate, and scanned scope.

These layers cannot replace one another. Two different analysis runs can check the same commit; one finding can appear across multiple commits; one file can contain multiple findings; and one finding can span multiple locations if it describes a dataflow from source to usage point.

| Layer | Question to Answer | Example Identifiers |
|---|---|---|
| Code location | Where is the problem? | `src/main/java/.../OrderService.java`, lines 84–91, method `calculateTotal` |
| Finding | Which specific problem? | `ISSUE-2041`, rule `java:Sxxxx`, fingerprint |
| Code version | Which code was inspected? | Full commit SHA, branch `feature/order-total` |
| Analysis run | Which report detected the problem? | Analysis ID, run ID, timestamp, and tool version |

When a report supports tracing all four layers, developers can open the exact file and commit, reviewers understand why the issue appeared, and operations teams can explain differences between two runs.

## Linking Findings to Repositories and File Paths

A file path is the starting point for readers to open the finding location. To ensure paths remain usable across local environments, CI, and reporting systems, normalize paths relative to the repository root rather than storing absolute runner machine paths.

For example, the following path is hard to reuse:

```text
/home/runner/work/commerce/commerce/src/main/java/com/example/OrderService.java
```

A repository-relative path is clearer:

```text
src/main/java/com/example/OrderService.java
```

Absolute paths can vary by machine, container, workspace, or runner. Relative paths allow reports to link directly to the Git repository and display in PRs, provided the system knows the corresponding repository and revision.

### Fields to Store for File Location

- Stable repository or project ID.
- Module/component if the repository contains multiple modules.
- Relative path from repository root.
- File name and language type if needed for UI rendering.
- Symbol such as class, method, function, or property if provided by the analyzer.
- Start line and end line.
- Start column and end column if the tool provides accurate column information.
- Code context snippet or context hash to aid matching when lines shift.
- Location role: primary location, secondary location, or dataflow step.

Not every finding has a line location. Some alerts belong to dependencies, project configs, container images, secret stores, or an entire module. When there is no line of code, reports should use appropriate identifiers such as package, manifest, resource, or component; never fabricate fake line numbers.

### Path Normalization

Operating systems and tools can represent paths differently. Examples:

```text
src\\main\\java\\com\\example\\OrderService.java
src/main/java/com/example/OrderService.java
```

An aggregation system can normalize separators to `/`, strip workspace prefixes, and standardize module names by convention. However, retain the raw path provided by the tool for investigating mapping bugs.

Points to watch:

- Respect case sensitivity according to the filesystem and repository rules.
- Do not arbitrarily collapse `..` segments or symbolic links if doing so changes the actual target.
- Do not merge two identically named files in different modules.
- Use the repository root as a consistent reference for reports and PR annotations.
- For monorepos, store module/component alongside path to avoid collisions.
- For auto-generated files, record the generator source or mapping rules if the analyzer links back to templates.

## Linking to Lines and Code Regions

Line numbers help readers quickly locate code, yet they are not durable identifiers. When a developer adds imports, formats a file, or edits code above, a finding can shift from line 84 to line 91 even though the underlying cause remains. Thus, a line of code should be treated as a location at a specific revision.

A reported location should be tied to the commit or revision to which that line belongs. Do not take a line number from an older commit's report and open it directly on the latest version without verifying mapping.

### Start and End Lines

A finding can occupy a single line or an entire code region. For example, a rule catching unsafe string concatenation may highlight the line containing the expression; an overly complex function finding may highlight the entire method. Reports should store `start_line` and `end_line` when supplied by the source, while specifying which revision this line range belongs to.

If the analyzer provides columns, store both `start_column` and `end_column` so the UI can highlight the exact expression. When only lines are provided, do not assume start or end columns are exact.

### Primary and Secondary Locations

A finding can involve multiple locations. For example, a dataflow alert may include:

- **Source:** where untrusted data enters the system.
- **Intermediate steps:** transformations or intermediate functions.
- **Sink:** where data is used in a sensitive query, command, or API.

If the report stores only the sink location, readers may not understand where the data came from. If it stores only the source, they may miss the risky operation. Preserve primary locations and secondary locations or code flows provided by the analyzer.

For maintainability rules, the primary location might be a method; for dependency vulnerabilities, the primary location might be the manifest declaring the dependency while the dependency path shows which module pulls in the package. Report models need enough flexibility for diverse location types.

### Code Context Snippets

A short snippet around a finding can help re-identify the issue when line numbers shift. Context should be restricted to what is needed and obey security policies, since reports may be sent to systems outside the repository.

You can store a hash of the normalized code snippet instead of storing full source snippets in the aggregation system. When displaying source is needed, open the file at the exact commit in Git. For secret findings, never store the raw secret value in context or comments; use a safe fingerprint provided by the scanner.

## Finding ID, Rule ID, and Fingerprint Play Different Roles

These three identifiers are often confused:

| Identifier | Represents | Desired Stability |
|---|---|---|
| Rule ID | The rule that detected the issue | Stable across runs with the same analyzer/rule set; may change when rules are renamed or replaced |
| Finding ID | The issue record managed by the platform or scanner | Stable across the issue's lifecycle within the source system |
| Fingerprint | Hash/signature used to recognize the same finding across multiple analyses | Stable as long as the problem remains the same problem, even when lines shift within bounds |

One rule can produce hundreds of findings across many files. One finding can be detected by multiple tools. A fingerprint helps match findings across commits, though an overly broad fingerprint will mistakenly merge distinct issues.

Therefore, reports should store all three whenever possible. Never substitute rule ID for finding ID, and never assume finding IDs from two different tools are the same.

## Tying Findings to Commit SHAs

A commit SHA pinpoints an exact revision in Git. Reports should store the full SHA of the revision the analyzer actually inspected rather than only storing a branch name or short SHA.

Branch names can move upon rebasing or force-pushing. The branch `feature/payment` today might point to a different commit tomorrow. Short SHAs are convenient in UIs, yet can become ambiguous in large repositories or over time; storing full SHAs enables precise traceability.

### Revision Types to Distinguish in a PR

During PR analysis, several revisions may be involved:

- **Head commit:** latest commit on the PR's source branch.
- **Base commit:** target branch commit used as the comparison baseline.
- **Merge base:** nearest common ancestor commit between source and target branches.
- **Synthetic merge commit:** temporary commit created by the CI platform to test the merged state.
- **Analyzed revision:** the revision the scanner actually read and analyzed.

These values can differ. If CI analyzes a synthetic merge commit, the report needs to store that revision alongside head/base SHAs so readers understand which state the results represent. Do not log the head SHA as though the scanner inspected head directly if it actually ran on a merge commit.

### Example Git Metadata for a PR

```json
{
  "repository": "https://git.example.com/platform/commerce.git",
  "source_branch": "feature/payment-validation",
  "target_branch": "main",
  "head_sha": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
  "base_sha": "8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7",
  "merge_base_sha": "8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7",
  "analyzed_revision": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
  "pull_request": 4821
}
```

The SHAs and URL in this example illustrate metadata structure only. Real systems must obtain values from checkout and CI events, never inventing or guessing SHAs.

## Tying Findings to Analysis Runs

A commit tells which code was checked; an analysis run tells under what conditions the tool checked that code and what the outcome was. Two analyses on the same commit can differ because:

- Analyzer or plugins were upgraded.
- Quality profile or rule set changed.
- Scanner ran with a different file scope.
- Dependencies or toolchain resolved differently.
- Coverage reports were regenerated or went missing.
- Baseline or quality gate was adjusted.
- The first run errored or was incomplete, while the later run succeeded.

Thus, reports need a distinct identifier for each analysis run, such as `analysis_id`, `pipeline_id`, `job_id`, or `run_id` depending on the system.

### Minimum Metadata for an Analysis Run

| Field | Purpose |
|---|---|
| `analysis_id` | Unique identifier for the analysis result within the platform |
| `pipeline_id` / `run_id` | Link to the CI run |
| `job_id` | Identifies the specific job generating the report |
| `started_at`, `finished_at` | Shows analysis timestamps and duration |
| `status` | Success, failed, partial, canceled, or equivalent status |
| `analyzed_revision` | SHA of the code actually analyzed |
| `branch` / `pull_request` | Branch and PR context |
| `tool_name`, `tool_version` | Tool and analyzer version |
| `profile_id` / `profile_version` | Applied rule set |
| `quality_gate_id` / `gate_version` | Policy used to evaluate results |
| `scope` | Scanned modules, directories, languages, or file scope |
| `report_status` | Valid, missing, partial, or unreadable report |

An analysis ID should not be reused for another run. If a pipeline retries, create a distinct run/attempt and link the retry to the original run. This helps investigate discrepancies without overwriting evidence.

### One Commit Can Have Multiple Analysis Runs

For example, commit `4f82a1c...` was analyzed three times:

| Analysis Run | Tool/Profile | Status | Meaning |
|---|---|---|---|
| `AN-1001` | Analyzer 1.8, profile A | Error | Scanner stopped due to missing bytecode |
| `AN-1002` | Analyzer 1.8, profile A | Success | Analysis completed after fixing pipeline |
| `AN-1003` | Analyzer 1.9, profile B | Success | Re-analyzed after updating rule set |

Do not merge these three results into one record without history. `AN-1001` shows the failed run; `AN-1002` is the valid result under the old config; `AN-1003` reflects results under the new analyzer/profile. Readers must pick the appropriate analysis run when comparing or auditing.

## Linking Findings to Commits and Analysis Runs

A data model can represent the relationships as follows:

```mermaid
erDiagram
    REPOSITORY ||--o{ COMMIT : contains
    COMMIT ||--o{ ANALYSIS_RUN : analyzed_by
    ANALYSIS_RUN ||--o{ FINDING_OCCURRENCE : reports
    FINDING ||--o{ FINDING_OCCURRENCE : appears_as
    FINDING ||--o{ SOURCE_RECORD : sourced_from
    FINDING_OCCURRENCE ||--o{ CODE_LOCATION : points_to
    ANALYSIS_RUN ||--o{ REPORT_ARTIFACT : produces

    REPOSITORY {
        string repository_id
        string repository_uri
    }
    COMMIT {
        string commit_sha
        string branch
    }
    ANALYSIS_RUN {
        string analysis_id
        string analyzed_revision
        string tool_version
        string status
    }
    FINDING {
        string finding_id
        string rule_id
        string fingerprint
        string lifecycle_status
    }
    FINDING_OCCURRENCE {
        string occurrence_id
        string analysis_id
        string commit_sha
    }
    CODE_LOCATION {
        string file_path
        int start_line
        int end_line
        string symbol
    }
    SOURCE_RECORD {
        string source_tool
        string source_finding_id
    }
    REPORT_ARTIFACT {
        string artifact_id
        string report_type
        string report_status
    }
```

The diagram separates **finding** from **finding occurrence**. A finding is the issue tracked across its lifecycle; an occurrence is an appearance of that issue in a specific commit and analysis run. One finding can have many occurrences, and each occurrence can store one or more code locations.

This separation is helpful when a finding shifts lines, appears in a new commit, gets detected by another analyzer, or reopens after being resolved. The report retains the location history and evidence of each run.

## Example Schema for a Finding Linked to File, Commit, and Analysis Run

An aggregate report can use the following illustrative JSON structure:

```json
{
  "finding": {
    "finding_id": "ISSUE-2041",
    "rule_id": "java:unsafe-query-construction",
    "fingerprint": "fp:9c71a2...",
    "category": "security",
    "severity": "high",
    "lifecycle_status": "open"
  },
  "occurrence": {
    "occurrence_id": "OCC-2041-AN-1002",
    "analysis_id": "AN-1002",
    "commit_sha": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
    "branch": "feature/search-filter",
    "pull_request": 4821
  },
  "location": {
    "repository_id": "commerce-platform",
    "module": "search-service",
    "file_path": "src/main/java/com/example/SearchRepository.java",
    "start_line": 84,
    "end_line": 87,
    "symbol": "SearchRepository.findByQuery"
  },
  "analysis": {
    "analysis_id": "AN-1002",
    "pipeline_id": "98142",
    "job_id": "verify-3",
    "status": "success",
    "started_at": "2026-12-13T09:15:00Z",
    "finished_at": "2026-12-13T09:19:42Z",
    "tool_name": "quality-scanner",
    "tool_version": "1.9.0",
    "profile_id": "java-default-v4",
    "quality_gate_id": "new-code-gate-v2"
  },
  "source": {
    "source_tool": "sast-scanner",
    "source_finding_id": "SAST-771",
    "source_url": "https://quality.example.invalid/issues/SAST-771"
  }
}
```

This is a conceptual schema illustrating links, not a mandatory standard. In real systems, `analysis_id` does not necessarily repeat across levels if relationships use foreign keys. What matters is that finding, occurrence, location, commit, and analysis run can be queried independently and linked cleanly.

## Using Structured Report Formats

Plain-text logs help investigations, yet are hard to integrate reliably with PRs, IDEs, or issue trackers. Structured formats allow other tools to read locations, rules, fingerprints, and revision metadata without parsing log strings.

### SARIF

Static Analysis Results Interchange Format (SARIF) is a standardized format for exchanging static analysis results. In SARIF, a run can hold tool info, invocations, results, and locations. Commonly useful fields include:

- `tool.driver.name` and `tool.driver.version` to identify the tool.
- `results[].ruleId` to identify the detecting rule.
- `results[].message` to display descriptions.
- `results[].locations[].physicalLocation.artifactLocation.uri` to specify the artifact/file path.
- `results[].locations[].physicalLocation.region.startLine` and `endLine` to specify the code region.
- `results[].partialFingerprints` to aid finding recognition across runs.
- `versionControlProvenance` to record repository, revision, or branch when the tool exports the corresponding metadata.
- `invocations` to describe the tool execution and status.

Not every scanner populates all fields. Systems ingesting SARIF must validate schemas, handle optional fields, and preserve source metadata. Do not assume every SARIF report contains a commit SHA or complete fingerprint.

### Condensed SARIF Example

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Example Static Analyzer",
          "version": "3.2.1",
          "rules": [
            {
              "id": "UNSAFE-QUERY",
              "shortDescription": {
                "text": "Unsafe query construction"
              }
            }
          ]
        }
      },
      "versionControlProvenance": [
        {
          "repositoryUri": "https://git.example.com/platform/commerce.git",
          "revisionId": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
          "branch": "refs/heads/feature/search-filter"
        }
      ],
      "results": [
        {
          "ruleId": "UNSAFE-QUERY",
          "level": "error",
          "message": {
            "text": "Input is concatenated into a query."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/SearchRepository.java"
                },
                "region": {
                  "startLine": 84,
                  "endLine": 87
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-stable-hash"
          }
        }
      ]
    }
  ]
}
```

The example is condensed to show relationships among tool, rule, revision, file, and line numbers. The fingerprint value is a mock string, not a standard algorithm. When producing or ingesting real SARIF, follow the schema and semantics of the SARIF version in use.

### Analysis Platform Proprietary Formats

A quality platform may provide its own APIs or reports with issue key, component key, line, branch, project, analysis ID, and dashboard link. When integrating, document API versions, field definitions, and mappings into the common model. Do not store only UI URLs since links can expire or require permissions; store machine-readable identifiers as well.

## Handling Line Shifts, Renames, and File Moves

Finding locations can change as code is edited. The system must distinguish a persisting finding whose location shifted from a resolved finding and a newly introduced finding.

### Line Shifts

If a developer adds lines near the top of a file, a finding's line number can increase. Re-running the scanner on the new commit typically creates a new location. Fingerprints based on symbol, rule, and code context can help link the new finding to the old issue, though accuracy is not guaranteed in every case.

When confident matching fails, flag the finding as `candidate/review required` rather than closing the old issue and opening a new one with no link.

### Renamed or Moved Files

Git can detect renames via similarity, yet not all reporting tools supply old/new path mappings. CI or an aggregator can use diff/rename metadata to link:

- Path before the change.
- Path after the change.
- Commit containing the rename.
- Similarity or mapping evidence if available.
- Finding ID/fingerprint before and after.

Do not merge purely because two files have similar contents. During a refactor, an old file may be split into multiple new files; an old finding might map to one of the new locations or have been eliminated. Inspect content and semantics.

### Deleted Files

If a file is deleted, findings in that file may no longer appear. However, verify the file was not moved elsewhere and the associated behavior was not re-implemented in another place. A scanner no longer reporting a deleted file is not enough to close an issue if the risky logic still exists in new code.

### Generated Code and Source Mapping

Some analyzers scan bytecode, bundles, or auto-generated code. Locations in generated artifacts may differ from the source files developers edit. If the compiler or bundler supplies source maps, the report can map back to source files. Without reliable mapping, clearly show that the location is in a generated artifact and link to the generator/template when possible.

Do not assign a finding to a source file based solely on similar filenames. Bad mappings cause developers to edit the wrong place while the alert persists on the next run.

## Reporting for Monorepos and Multi-Module Projects

In monorepos, multiple modules may contain files with identical names or package names. A path like `src/main/java/Service.java` is insufficient to pinpoint a location without the module or repository root.

Store:

- Repository ID and its root.
- Module/component ID.
- Relative path from repository root.
- Source set or project path if the build tool uses a multi-project layout.
- Commit SHA of the repository containing the module.
- Analysis run and list of scanned modules.

In multi-repository systems, a finding may belong to a dependency repository or dependency source. Reports need to distinguish where the dependency is declared from where it is used, while storing the dependency path if available.

### Avoiding Path Collisions

Suppose two modules both contain `src/main/java/Config.java`. If the system stores only filenames, two findings could be merged erroneously. Use paths from repository root or combine component/module keys with paths.

Example:

```text
services/payment/src/main/java/Config.java
services/catalog/src/main/java/Config.java
```

Two files share the same filename yet occupy distinct locations. The same rule firing in both places must be managed separately unless evidence proves they constitute the same issue under the system's model.

## Linking Reports to Pull Requests and Commits in the UI

PRs typically display findings as annotations attached to diffs. To comment on the right line, integrations need:

- Repository and PR ID.
- Commit SHA being analyzed.
- File path in the repository.
- Corresponding line or code region.
- Finding ID/fingerprint to update prior comments.
- Diff or revision on which the annotation was created.

If a finding lies outside the diff, some platforms cannot attach an inline comment to that line. In those cases, display it in the summary or link to the dashboard, while noting the issue is in existing code or outside the changed lines. Never alter locations to force a finding into the diff.

When new commits are pushed to a PR, older annotations can become outdated. Systems should match fingerprints and new locations to update or mark old comments; outdated status does not mean a finding is resolved.

## Tracking Finding History Across Multiple Analyses

One report reflects only one run; quality management requires viewing sequences of results over time. Each analysis should produce a separate snapshot or occurrence linked to the main finding.

Lifecycle events may include:

- **First seen:** first time the finding appeared within analyzed scope.
- **Seen again:** finding still present in the new analysis.
- **Moved:** finding matched to the same issue despite location change.
- **Resolved candidate:** no longer detected in new run; scope verification needed.
- **Resolved:** evidence of completed analysis confirming the issue was addressed.
- **Reopened/reintroduced:** issue returned or was detected again after closing.
- **Not analyzed:** component or file fell outside the run's scope.
- **Unknown:** insufficient data to determine status.

Never treat a finding disappearing from a report as fixed if the analysis run errored, reports were missing, or modules were excluded from scope. Use run status and scope to interpret the absence of a finding.

### Comparing Two Analysis Runs

When comparing analysis run A and run B, verify:

1. Analyzed commits and branches.
2. Whether tool versions and rules/profiles changed.
3. Whether module/file scopes match.
4. Whether input reports like coverage are complete.
5. Whether baseline or quality gates changed.
6. Whether runs succeeded completely without being partial.

If any factor differs, metrics can shift due to measurement method or scope rather than source code changes. Trend reports should log configuration changes so readers do not misinterpret them.

## Example: Tracing a Finding from PR to Report

A PR adds a search feature to `search-service`. The scanner detects a query built by concatenating input strings. The system should allow reviewers to follow this chain:

1. Open PR `4821` and identify the head commit being checked.
2. Open the corresponding required check and verify analysis run `AN-1002` completed.
3. Open finding `ISSUE-2041` to inspect rule, severity, message, and fingerprint.
4. Open `src/main/java/com/example/SearchRepository.java` at the analyzed commit SHA.
5. Inspect lines 84–87 and secondary locations if the analyzer provides dataflow.
6. Open the raw report or SARIF artifact to inspect evidence and tool version.
7. Check earlier runs to see whether the finding is new or preexisting.
8. After fixing, run a new analysis on the new commit and confirm the finding is resolved.

This linkage chain spares developers from searching manually across multiple dashboards while letting reviewers know exactly which commit produced the current status.

## Common Mistakes When Linking Findings

- **Storing only line numbers:** shifting lines cause reports to point at the wrong code.
- **Storing only filenames:** identically named files across modules get confused.
- **Using absolute runner paths:** paths break on other machines or after workspace cleanup.
- **Storing only branch names:** branches can point to different commits after rebases or force-pushes.
- **Using short SHAs as unique IDs:** may lack uniqueness and hinder long-term tracing.
- **Not storing analyzed revision:** readers cannot tell whether the scanner inspected head or a synthetic merge commit.
- **Using finding ID instead of analysis ID:** loses the ability to distinguish runs.
- **Using rule ID as finding ID:** multiple locations triggering the same rule merge incorrectly.
- **Omitting tool/profile versions:** makes result changes between runs hard to explain.
- **Omitting scope and run status:** findings vanishing because a module was skipped appear fixed.
- **Storing only primary location for dataflow:** loses source/sink details and data paths.
- **Merging findings on file rename without verification:** can link unrelated issues.
- **Closing issues when PR comments become outdated:** shifted annotation locations do not prove remediation.
- **Storing secrets or sensitive data in code context:** creates extra copies of protected data.
- **Overwriting old reports on retries:** destroys evidence from failed runs or alternate configurations.

## Operational Conventions to Ensure Traceability

Teams can apply these conventions:

1. Every finding has a repository/component and repository-root relative path if the finding type has a file location.
2. Line locations always bind to a specific commit/revision; never use line numbers as durable identifiers.
3. Store finding ID, rule ID, fingerprint, and source ID separately.
4. Each analysis run has a unique ID, status, timestamp, tool version, profile, gate, and scope.
5. For PRs, record head SHA, base SHA, merge base, and analyzed revision whenever they differ or are provided by tools.
6. Separate finding from occurrence to track the same issue across commits and analyses.
7. Preserve primary/secondary locations and code flows if supplied by the analyzer.
8. For monorepos, store module/component to avoid path collisions.
9. For generated code, record source mappings or mark locations as belonging to generated artifacts.
10. Transition issues to resolved only when analysis completes across required scope with supporting evidence.
11. Retain report history per run/attempt; never overwrite prior evidence.
12. Never store secret values or sensitive context inside findings, fingerprints, or PR annotations.

## Quality Report Verification Checklist

- [ ] Findings have stable IDs and clear rule IDs.
- [ ] Fingerprints or matching mechanisms exist across runs.
- [ ] Repository, module, and file paths are normalized.
- [ ] Start/end lines bind to the exact revision.
- [ ] Symbols, columns, code context, or secondary locations are stored when available.
- [ ] Full commit SHA of the actually analyzed code is recorded.
- [ ] For PRs, head/base/merge-base/analyzed revisions are distinguished where needed.
- [ ] Analysis runs have IDs, timestamps, statuses, and associated pipelines/jobs.
- [ ] Tool version, profile, quality gate, and scope are recorded.
- [ ] Reports state whether analysis completed, was partial, failed, or was canceled.
- [ ] Findings are separated from occurrences to preserve history across commits.
- [ ] Reports and annotations link accurately to the PR, file, and lines of the matching commit.
- [ ] Line shifts, renames, deletions, and generated code are handled with verification.
- [ ] Issues are not closed solely due to missing reports, skipped modules, or outdated comments.
- [ ] Secrets or sensitive data are kept out of reports and code contexts.

## Conclusion

Linking findings to files, lines, commits, and analysis runs forms the foundation for traceable quality reports. Code locations show where the issue sits; finding IDs, rule IDs, and fingerprints identify what the issue is; commit SHAs pinpoint the code version; and analysis runs describe the tools, configurations, scopes, and statuses that produced the results. By separating findings from occurrences, normalizing paths, storing full revisions, and preserving per-run history, teams can track issues across line shifts, renames, and multiple commits without confusing old results with current ones. Reports must also expose incomplete or failed analyses so absent findings are never mistaken for resolved ones. With clear links and preserved evidence, developers, reviewers, and quality teams can open the right code, understand results accurately, and base decisions on verifiable data.

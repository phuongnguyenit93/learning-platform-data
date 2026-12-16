# Exporting Machine-Readable Reports and Integration Formats Like SARIF

Continuous inspection generates many outputs: static analysis findings, violation locations, severities, baseline statuses, coverage, test results, and quality metrics. Exporting only HTML or dashboard screenshots lets humans read them, yet makes automated data exchange hard across CI, code review platforms, finding management systems, and other dashboards. Machine-readable reports solve this by providing a stable data structure so tools can ingest, filter, match, and aggregate results automatically.

SARIF (Static Analysis Results Interchange Format) is a standardized JSON format for exchanging static analysis results. It describes the tool and rules that ran, detected results, locations inside source artifacts, messages, severity levels, fingerprints, dataflows, and remediation guidance. SARIF lets teams feed scanner findings into code review or code scanning platforms without writing a custom adapter for every tool.

SARIF is not a universal format for all CI data. Coverage, test execution, dependency inventories, and artifact provenance often require dedicated formats such as JaCoCo XML, JUnit XML, CycloneDX, or SPDX. Good report design picks the right format for each evidence type, links them via commit and inspection run ID, and preserves raw data for traceability.

## 1. Why Machine-Readable Reports Are Needed

A scanner can find bugs, yet the value of findings multiplies when other systems can consume them without parsing plain-text logs. Machine-readable reports support:

- Displaying findings directly on code lines inside pull requests.
- Feeding results into code scanning dashboards or issue management systems.
- Comparing findings across two analysis runs to spot new, persisting, or resolved items.
- Aggregating outputs from multiple scanners by rule, severity, module, or owning team.
- Automatically evaluating Quality Gates and storing evidence tied to commits.
- Searching, filtering, exporting data, or generating governance reports without scraping HTML.
- Retaining historical results for audits and regression investigations.

HTML reports remain useful for human readers by rendering charts, filters, and visual context. Machine-readable reports add integration power. In many setups, both should be produced from the same analysis run.

## 2. Choosing Formats by Data Type

Do not force every output into a single format. Each format is designed for a specific kind of data with distinct standard fields.

| Data Type | Common Format | Core Contents | Purpose |
|---|---|---|---|
| Static analysis findings | SARIF 2.1.0 | Rules, results, severity, location, message, fingerprint, code flow | Integrating findings into code review / code scanning |
| Test execution | JUnit XML or equivalent | Test suites, test cases, pass/fail, duration, failure/error | Displaying test reports and tracking failing tests |
| Java coverage | JaCoCo XML | Packages, classes, source files, line/branch/instruction counters | Importing coverage into analyzers or dashboards |
| JavaScript/TypeScript coverage | LCOV or Cobertura XML depending on tool | File, line/function/branch coverage | Aggregating coverage from test runners |
| Style/lint findings | SARIF or tool-specific XML/JSON | Rule, file, line, message | Integrating or processing via adapters |
| Dependency inventory | CycloneDX or SPDX | Components, versions, dependency relationships, licenses | SBOMs and software component management |
| Human-readable summary report | HTML/PDF | Tables, charts, explanations, conclusions | Reviewing and sharing results |
| Custom internal data | Managed JSON/CSV per schema | Custom metrics or metadata | Exchanging data across internal systems |

SARIF fits static analysis results best. Never assume SARIF replaces JaCoCo XML or JUnit XML. If a platform supports custom metrics inside SARIF `properties`, document the schema clearly while keeping specialized formats whenever consumers expect standard test/coverage inputs.

## 3. What Is SARIF?

SARIF stands for *Static Analysis Results Interchange Format*. The widely adopted version for code analysis integration is SARIF 2.1.0. The specification defines a JSON schema describing an analysis tool run and the results it generated.

A SARIF log typically contains these top-level components:

- `version`: SARIF format version of the document, typically `2.1.0`.
- `$schema`: URI of the JSON schema used to validate structure.
- `runs`: one or more tool executions.
- `tool.driver`: scanner info, version, and rule catalog.
- `results`: findings detected during the run.
- `artifacts`: info about referenced files when needed.
- `invocations`: execution details, completion status, and tool notifications.

One file can hold multiple runs—for instance, results from several executions or multiple tools bundled into one SARIF log. In practice, exporting one run per scanner keeps provenance and ownership clearer; when bundling multiple tools, each run must retain its own metadata.

## 4. Core Structure: Tool, Rule, and Result

The three most important concepts are:

**Tool** describes the tool that ran, such as a scanner, analyzer, or linter. Metadata typically includes name, version, info URI, and the catalog of rules the tool can detect.

**Rule** describes an analysis standard or condition. A rule has an `id`, short description, full description, help link, and default configuration such as severity level.

**Result** is one triggering of a rule at a specific location. A result includes `ruleId`, message, location, level, and optional attributes like fingerprints or code flows.

One rule can produce many results. Conversely, each result typically references a rule declared in `tool.driver.rules` via `ruleId`, and may include `ruleIndex` pointing to the matching element in the rule array.

### Commonly Used Fields

| SARIF Field | Role |
|---|---|
| `tool.driver.name` | Name of the tool producing results |
| `tool.driver.version` | Tool/analyzer version |
| `tool.driver.rules[].id` | Stable rule ID |
| `shortDescription` / `fullDescription` | Short and full rule descriptions |
| `helpUri` / `help` | Documentation link or guidance text |
| `defaultConfiguration.level` | Default level of the rule |
| `results[].ruleId` | Rule that generated the finding |
| `results[].level` | Severity level for this occurrence |
| `results[].message.text` | Human-readable message |
| `results[].locations` | Finding location in source/artifact |
| `partialFingerprints` | Data helping recognize the finding across runs |
| `baselineState` | Status compared to baseline when provided |

Not every field is mandatory in every situation. Follow the SARIF schema and consumer requirements. Do not invent non-standard fields and assume every platform will interpret them identically.

## 5. Minimal SARIF 2.1.0 Example

The following example illustrates an exception-handling finding in Java. It is a simplified example to show structure; schema paths, tool info, and fingerprints in production must be generated by the pipeline.

```json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleJavaAnalyzer",
          "version": "1.4.0",
          "rules": [
            {
              "id": "JAVA-ERR-004",
              "shortDescription": {
                "text": "Do not ignore exceptions"
              },
              "fullDescription": {
                "text": "Ignored exceptions can leave callers continuing with invalid state."
              },
              "helpUri": "https://quality-docs.example/rules/JAVA-ERR-004",
              "defaultConfiguration": {
                "level": "warning"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA-ERR-004",
          "ruleIndex": 0,
          "level": "warning",
          "message": {
            "text": "Repository exception is ignored. Handle the error or propagate it appropriately to the caller."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/PaymentReader.java"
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

In this example:

- `version` specifies the SARIF version, not the scanner version.
- `tool.driver.version` is the analyzer's version.
- `rules` contains rule descriptions and help links.
- `results` holds actual findings.
- `artifactLocation.uri` points to the source file relative to a root understood by the consumer.
- `region.startLine` and `endLine` specify line numbers; SARIF line numbers are 1-based.
- `partialFingerprints` supports tracking results across runs, though hash generation must be stable and suited to the tool.

The `quality-docs.example` URL and fingerprint in the example are illustrative only. Never use placeholder values in real reports.

## 6. Mapping Severity and Finding Status

Scanners can use different severity schemes such as Blocker/Critical/Major/Minor/Info or Critical/High/Medium/Low. SARIF `level` uses common values `error`, `warning`, `note`, and `none`. Mappings must be explicitly defined; there is no single automatic conversion suited to every organization.

Conceptual mapping example:

| Internal Severity | Possible SARIF Level | Notes |
|---|---|---|
| Blocker/Critical | `error` | Used when policy considers this a serious error needing immediate attention |
| Major/High | `warning` or `error` | Chosen based on policy blocking threshold and consumer display |
| Minor/Medium | `warning` or `note` | Preserve original severity if consumers need finer distinction |
| Info/Low | `note` | Informational or low-severity advice |
| Unrated | `none` or omit per mapping | Avoid interpreting missing data as safe |

Preserve original severity in a clearly schema-defined property or source metadata alongside `level`. Do not cram security scores into `level` when consumers expect a dedicated scale; SARIF can carry extended fields such as `security-severity` inside `properties` per supported conventions.

### Baseline State Is Not Issue Lifecycle Status

SARIF can express `baselineState` as `new`, `unchanged`, `updated`, or `absent` relative to a baseline. This is not synonymous with issue-management statuses such as Open, Confirmed, Fixed, Accepted Risk, or False Positive. An `absent` result in the current run indicates the finding no longer appeared; the issue tracker must still decide how to close or retain history per policy.

Never mark a finding fixed solely because it is absent from an incomplete report or a failed run. Confirm the scanner succeeded across the right scope and commit.

## 7. Source Locations and URIs Need Normalization

A finding is only useful when consumers can open the right file and line. Path mismatches are one of the most common reasons SARIF uploads succeed yet annotations fail to appear in place.

### Use Relative Paths Whenever Possible

Paths in `artifactLocation.uri` should usually be relative to the source root or URI base known to the consumer. Example:

```text
src/main/java/com/example/PaymentReader.java
```

Absolute paths such as `C:\agent\_work\12\s\src\...` or `/home/runner/work/repo/repo/src/...` depend on a specific runner's workspace and may fail to map in consumers. Absolute paths can also expose usernames, machine layouts, or internal paths.

### Path Normalization

- Use `/` separators in SARIF URIs rather than OS-dependent separators.
- Preserve exact case sensitivity of file paths; Linux CI is case-sensitive.
- Clearly establish the root from which relative URIs are calculated.
- When needed, use `uriBaseId` and `originalUriBaseIds` to represent URI bases per SARIF.
- Encode special characters per URI rules; avoid unsafe string concatenation.
- Ensure the file exists in the revision the consumer uses to render annotations.

### Lines and Code Regions

`region.startLine` is 1-based. Add `endLine`, `startColumn`, and `endColumn` when the tool has accurate data. If a scanner only knows the file and not the line, never fabricate a line number. Consumers can display file-level findings or list items instead of inline annotations.

If a line number exceeds the line count in the uploaded commit's source file, check whether the report came from the same commit and whether post-scan formatting or code generation altered the file.

## 8. Fingerprints and Deduplication Across Runs

A finding can shift lines when developers add comments or refactor. If identity relies solely on `file path + line number`, the same issue may appear as a brand-new finding after every minor edit.

SARIF supports `partialFingerprints` so tools supply one or more identifying hashes. Generating fingerprints is the tool's responsibility; prioritize stable properties of the rule and code context rather than absolute locations.

Principles:

- Use rule IDs that remain stable across runs.
- Normalize relative paths from repository root.
- Incorporate symbol, token context, or code region info when the scanner can produce it reliably.
- Exclude absolute workspace paths from fingerprints.
- Handle renames/moves to avoid artificially closing old findings and creating new ones where possible.
- Keep fingerprint algorithm and version consistent; document migrations if algorithms change.
- Apply controlled deduplication when combining scanners—never merge two findings with different root causes merely because they share a line.

SARIF lets consumers use fingerprints for baseline matching, yet final deduplication behavior depends on the tool and integration platform. Do not assume every consumer runs the exact same algorithm.

## 9. Adding Code Flows, Related Locations, and Fixes

For complex findings, a single location may not suffice to explain the issue.

- `relatedLocations` can point to related spots, such as where data was created or where a function was called.
- `codeFlows` can represent step-by-step execution paths explaining dataflow or control flow.
- `fixes` can describe suggested edits when the tool can safely determine a patch.
- `suppressions` can record SARIF-level suppressions, though they do not replace organizational exception approval workflows.

For example, an injection finding can pinpoint the dangerous sink statement while linking back to the input source and intermediate steps. Code flows help reviewers see why the scanner believes untrusted data reached a sensitive sink.

Avoid emitting overly long code flows or leaking unnecessary sensitive details. When quick fixes are present, consumers should preview and review changes; having `fixes` in SARIF does not mean platforms should apply patches blindly without controls.

## 10. Exporting SARIF from Multiple Scanners

A pipeline may run several analyzers: a Java static analyzer, a TypeScript linter, a security scanner, and an IaC checker. Each tool can emit its own SARIF or use an adapter to convert outputs into SARIF.

When combining outputs:

1. Preserve accurate `tool.driver.name` and version for the originating tool.
2. Never place scanner A's findings inside scanner B's rule namespace.
3. Normalize paths to the same repository root.
4. Keep original rule IDs; if an adapter rewrites IDs, maintain a traceable mapping.
5. Normalize severities while retaining original levels.
6. Deduplicate only when evidence proves two results describe the exact same issue.
7. Retain commit SHA, branch, invocation, and timestamp for each run.
8. Avoid bundling reports from different commits into one upload when the consumer requires a single revision.

Some platforms accept multiple SARIF uploads and aggregate by tool/category; others expect one file or one category per upload. Follow the consumer's contract. Never merge JSON files by string concatenation; construct a valid SARIF log with proper `runs` entries.

## 11. Integrating SARIF into CI/CD

A standard pipeline can include:

1. Check out the exact commit and collect SCM metadata.
2. Build or prepare source as required by analyzers.
3. Run scanners and export SARIF to a defined artifact path.
4. Verify file existence, JSON parseability, and schema validity.
5. Verify the report matches the right repository, commit, branch/ref, and tool version.
6. Upload SARIF to the code scanning platform or store in an artifact repository.
7. Check upload status and analysis results; never treat a successful upload as a passing Quality Gate.
8. Evaluate the Quality Gate against policy and corresponding findings/metrics.

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Build / prepare source]
    B --> C[Run static analyzers]
    C --> D[Export SARIF]
    D --> E[Validate JSON and SARIF schema]
    E --> F[Check path, rule, fingerprint, and commit]
    F --> G[Upload or store report]
    G --> H[Consumer ingests and displays findings]
    H --> I[Quality Gate / PR policy]
    I --> J[Pass, Fail, or Not evaluated]
```

### Conceptual Pipeline Example

```yaml
steps:
  - name: checkout
    run: checkout_requested_commit_with_required_history

  - name: analyze
    run: run_static_analyzers_and_export_sarif

  - name: validate-report
    run: validate_sarif_json_schema

  - name: publish-report
    run: upload_sarif_for_same_repository_commit_and_ref

  - name: quality-gate
    run: evaluate_required_findings_and_quality_metrics
```

This is pseudoconfiguration, not executable syntax for any CI provider. Validation and upload commands must be replaced with the official tools and actions used by your organization. Upload tokens must be stored in a secret store with least privilege; never write tokens into YAML, command-line logs, or reports.

### Tying Reports to the Right Revision

Consumers must know which commit and ref/branch a SARIF report belongs to. If a report is generated from commit A yet uploaded during a job for commit B, annotations may fail to appear or land in the wrong place. In PRs, use the exact head SHA and base/ref expected by the platform. When rebasing or updating commits, re-run analyzers and emit fresh reports.

## 12. Validating SARIF Before Publishing

A file ending in `.sarif` is not automatically valid. Validation should span multiple layers:

### JSON Syntax Checks

- File is readable as UTF-8 per consumer requirements.
- JSON parses cleanly.
- No trailing commas or invalid comments.
- `version` and `$schema` match a supported SARIF version.

### SARIF Schema Checks

- Structure of `runs`, `tool`, `driver`, and `results` is valid.
- Referenced rules have matching IDs in the rule catalog when declared.
- `level` falls within allowed values.
- Messages and locations use correct data types.
- Regions use valid line numbers without nonsensical values.
- Extended properties do not break the schema or consumer contract.

### Semantic and Integration Checks

- `artifactLocation.uri` maps to files in the exact source revision.
- Finding lines lie within the current file bounds.
- Rule links and help URIs open accurate docs/versions.
- Fingerprints remain stable across runs.
- Commit, branch, repository, and upload category are accurate.
- Report contains no secrets, tokens, or sensitive internal paths.
- Result counts look reasonable against scanner logs; empty reports caused by scanner failures are not treated as clean.

Schema validation proves structural compliance, not finding accuracy. Also verify path mappings, provenance, scanner outcomes, and post-upload consumer status.

## 13. Distinguishing Scanner Errors, Export Errors, and Upload Errors

Do not lump everything into a single "SARIF failed" status. Different stages have different root causes and owners.

| Symptom | Possible Failing Layer | Investigation Steps |
|---|---|---|
| No SARIF file produced | Scanner did not run, export unconfigured, or job exited early | Check exit code, scanner logs, and output path |
| Empty file or malformed JSON | Exporter errored or file write was truncated | Check logs, file size, and JSON parser |
| Schema validation failed | Structure violates SARIF version | Run corresponding validator/schema; fix exporter or adapter |
| Upload rejected | Wrong token, permissions, API, size limit, or category | Inspect upload response and service account permissions |
| Upload succeeded yet no annotations appear | Path/line/commit/ref mismatch or consumer still processing | Cross-check source revision, artifact URI, lines, and processing status |
| Findings duplicated | Unstable fingerprints or multiple scanners catching same issue | Inspect rule namespaces, fingerprints, and dedup policies |
| Old findings turn into new ones | Baseline/fingerprint/path mapping shifted | Compare old/new reports and scanner metadata |
| Report has zero findings despite warnings in logs | Exporter skipped rules/results or misfiltered | Compare finding count in logs vs. result count in SARIF |

If the scanner failed or the report is incomplete, analysis status must be Error/Not evaluated per policy. Never treat an empty SARIF file as proof the codebase has no issues.

## 14. SARIF Does Not Replace Coverage and Test Reports

SARIF focuses on static analysis results. Coverage and test data have specialized models:

- JaCoCo XML describes Java coverage by package/class/source file and counters.
- JUnit XML describes test suites, test cases, durations, and failures/errors.
- LCOV describes line/function/branch coverage by file.
- SBOMs like CycloneDX or SPDX describe software components and dependency relationships.

A system can link these reports via shared metadata:

```yaml
inspection_run:
  id: "quality-run-2026-12-13-001"
  repository: "payment-service"
  commit: "<commit-sha>"
  branch: "feature/payment-timeout"
  reports:
    static_analysis: "artifacts/results.sarif"
    coverage: "artifacts/jacoco.xml"
    tests: "artifacts/junit.xml"
    sbom: "artifacts/sbom.cdx.json"
```

This is illustrative internal metadata. Not every tool needs or understands this schema. The goal is preserving a shared `inspection_run`, commit, and artifact provenance so dashboards can join data from the right run.

If the Quality Gate requires minimum coverage, read the dedicated coverage report. If the gate requires zero new findings from a rule set, use SARIF or scanner finding outputs. Never infer coverage from SARIF result counts or infer test passes from empty findings.

## 15. Protecting Sensitive Data in Reports

Machine-readable reports are frequently uploaded to external platforms, stored in artifact repositories, or retained longer than job logs. They may reveal repository structure, file paths, module names, code snippets, messages, code flows, and environment details.

Before publishing:

- Never put tokens, passwords, private keys, or secrets in messages/properties.
- Avoid absolute paths containing usernames, hostnames, or internal workspace layouts.
- Do not attach full source code when consumers only need locations and messages.
- Limit code snippets and code flows to what is necessary to explain findings.
- Enforce report read permissions and artifact retention limits.
- Use least-privilege upload tokens rotated per policy.
- Inspect reports before sending them to platforms outside the organization.
- Never write personal data or customer info into custom properties.

SARIF is an interchange format and provides no built-in security or access control. Those belong to the pipeline, artifact storage, and consumer.

## 16. Versioning and Compatibility

For long-term report usability, distinguish format, tool, and rule versions:

- **SARIF version:** schema version, e.g., `2.1.0`.
- **Tool version:** version of the scanner/exporter that generated the report.
- **Rule version:** version or revision of the rule set when supported.
- **Profile/gate version:** policy config used to evaluate results.
- **Internal report schema:** version of custom properties or wrapper metadata.

When upgrading scanners or swapping exporters, run trials against a representative set of commits and compare finding counts, rule IDs, severities, paths, fingerprints, and upload statuses. If formats or custom schemas change, version adapters and preserve backward compatibility while consumers migrate.

Never rename rule IDs casually, as consumers rely on them for history, deduplication, and documentation links. If a rename is unavoidable, provide an old-to-new ID mapping and record the transition timestamp.

## 17. Common Mistakes When Exporting Machine-Readable Reports

1. **Simply renaming a file to `.sarif`:** arbitrary JSON does not automatically become valid SARIF.
2. **Missing rule metadata:** results have `ruleId` yet consumers find no rule description or help link.
3. **Arbitrary severity mapping:** original severity is lost or every finding gets escalated to `error`.
4. **Using runner absolute paths:** reports fail to map onto source code in target platforms.
5. **Line numbers from another commit:** annotations land on wrong lines or get dropped.
6. **Fingerprints tied to absolute lines/paths:** findings recreate as new after every format or file move.
7. **Merging reports via JSON string concatenation:** yields invalid JSON instead of a single SARIF log with multiple runs.
8. **Treating upload success as Quality Gate pass:** upload only confirms data receipt, not policy compliance.
9. **Using SARIF instead of JaCoCo/JUnit:** loses specialized coverage or test metrics.
10. **Not checking empty reports:** failed scanners get mistaken for zero findings.
11. **Dropping commit and tool versions:** prevents tracing why results changed.
12. **Putting secrets inside reports:** creates leakage risks during upload or storage.

## 18. Pre-CI Report Integration Checklist

- [ ] Appropriate format selected for each data type.
- [ ] SARIF uses a valid version and schema.
- [ ] Tool name/version and rule metadata are properly declared.
- [ ] Every result includes rule ID, message, and appropriate location.
- [ ] Severity mapping is documented and original levels are preserved when needed.
- [ ] Relative source URIs / URI bases map accurately to repository and commit.
- [ ] Lines/regions fall within the uploaded source revision.
- [ ] Fingerprints support stable finding recognition across runs.
- [ ] Reports pass JSON syntax and SARIF schema validation before upload.
- [ ] Uploads bind to the right repository, commit, branch/ref, and category.
- [ ] Upload outcome is distinguished from scanner status and Quality Gate.
- [ ] Coverage, tests, and SBOMs still use appropriate specialized formats.
- [ ] Reports include an inspection run ID or metadata linking artifacts together.
- [ ] No secrets, tokens, or unnecessary sensitive data are present.
- [ ] Artifacts, logs, and versions are retained for traceability when needed.

## 19. Practical Principles

- Export machine-readable reports alongside HTML reports when both automated integration and visual review are needed.
- Use SARIF 2.1.0 for static analysis findings whenever scanners and consumers support it.
- Separate tool, rule, and result; keep rule IDs and versions traceable.
- Normalize severities, source URIs, line regions, and fingerprints before upload.
- Tie reports to the exact commit, branch/ref, repository, and inspection run.
- Validate JSON, SARIF schema, and path mappings—not just file existence.
- Use specialized formats like JaCoCo/JUnit/LCOV/SBOM for coverage, tests, and dependency inventories.
- Retain provenance, scanner/profile versions, and report history to explain shifts.
- Distinguish scanner errors, export errors, upload errors, and Quality Gate failures.
- Protect reports from leaking secrets, internal paths, and sensitive data.

Machine-readable reports bridge scanners and developer workflow tools. SARIF standardizes how rules, findings, and code locations are described so results integrate cleanly into code review and code scanning platforms. By choosing the right format for each evidence type, normalizing paths and fingerprints, validating reports, and tying them to exact commits, continuous inspection shares consistent results while preserving provenance and auditability.

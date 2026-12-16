# Role of SARIF in Exchanging Analysis Results

A Java project may run several static analysis tools: one ruleset inspecting source code for structure, one checking bytecode for bug patterns, a taint analyzer tracing untrusted data to sinks, and an architecture rule checker validating module dependencies. Each tool can emit reports in a different format. To display warnings in one interface, attach them to pull requests, compare across commits, or retain audit evidence, the team needs a **common result representation**.

**SARIF** — *Static Analysis Results Interchange Format* — is a **JSON**-based interchange format for static analysis results. SARIF helps detection tools and report consumers speak the same language about **which rule produced a finding**, **what the finding states**, **where it resides**, **whether related data/control paths exist**, and **what metadata supports matching across scans**.

The most important point: **SARIF is an evidence presentation and exchange format, not a bug-detection engine**. Converting a warning to SARIF does not make it more accurate, turn syntax checking into interprocedural analysis, or prove the entire project was scanned.

This lesson belongs to the **Reports and CI** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, where learners study Java source and bytecode static analysis principles, interpret warnings, identify false positives/negatives, and integrate tools into IDEs, builds, and CI.

## Learning Objectives

After this lesson, you can:

1. Explain what **SARIF 2.1.0** is for and the boundary between **analyzer**, **SARIF producer**, and **SARIF consumer**.
2. Read the core structure `version → runs → tool → rules/results → message/location`.
3. Distinguish **finding**, **rule descriptor**, **artifact**, **location**, **related location**, **code flow**, **fingerprint**, and **baseline state**.
4. Read a real SARIF file, trace from Java source/bytecode to IDE/CI warnings, and evaluate rule evidence.
5. Understand how SARIF supports **aggregating, exchanging, displaying, comparing, and archiving results** without equating all rules.
6. Recognize issues with **URIs, paths, source mappings, fingerprints, severity mappings, suppressions, and duplicate results**.
7. Design a **compile → analyze → validate SARIF → upload → quality gate** pipeline that never treats empty reports or partial scopes as clean.
8. Validate reports with JSON/schemas and cross-check mandatory scope instead of inferring completeness from `results: []`.

## 1. What Problem Does SARIF Solve?

Suppose a system runs three analyzers:

```text
                       Java Repository
                              |
                    Compile / source setup
                              |
              +---------------+---------------+
              |               |               |
          Source rule     Bytecode bug     Security/taint
            analyzer        analyzer          analyzer
              |               |               |
         Native report   Native report    Native report
              |               |               |
          SARIF export    SARIF export     SARIF export
              |               |               |
              +---------------+---------------+
                              |
                        SARIF consumer
                              |
               PR annotations / dashboard / archive
```

Without an interchange format, a warning consumer would need custom parsers for every tool and version. SARIF defines a **shared data model** for static results to:

- **Exchange** results between analyzers and display or storage systems.
- **Pin locations** of warnings to files, lines/columns, and related code elements.
- **Provide rule context**: IDs, descriptions, help links, and default configurations.
- **Describe analysis traces** when analyzers have source-to-sink or intermediate steps.
- **Support matching** logical issues across scans via fingerprints and metadata.
- **Enable CI automation**: emit machine-readable reports, upload, annotate PRs, and apply policies.
- **Archive evidence**: analyzer versions, runs, invocations, and supplemental properties.

Still, the format does not force every producer to supply identical detail. An AST-only analyzer may output one location; a taint analyzer may emit multi-step code flows.

## 2. What Is SARIF Not?

| SARIF **can** help with | SARIF **does not do by itself** |
|---|---|
| Representing a `PossibleNullDereference` finding | Proving null dereference is actually feasible |
| Recording multiple locations along a taint path | Finding sources, sanitizers, and sinks |
| Carrying rule IDs and descriptions | Deciding which rules an organization should enable |
| Carrying fingerprints to aid comparison | Guaranteeing every issue matches cleanly after refactoring |
| Carrying invocation metadata | Proving every mandatory module/rule executed |
| Carrying suppression or baseline data when supported by producer | Fixing bugs or approving exceptions |
| Feeding dashboards/gates | Ensuring uploaders/platforms ingested the exact right report |
| Combining multiple run results | Making severities/priorities equivalent across tools |

**A syntactically valid SARIF report can still contain missing, stale, or mis-pathed data, or false-positive findings.** Result quality still depends on the analyzer, scope, configuration, and triage process.

## 3. Versions, Standards, and Understanding `SARIF 2.1.0`

SARIF is standardized as a specification and data model; **SARIF 2.1.0** is the common version in modern static analysis integrations. SARIF files typically end in `.sarif` and are encoded as JSON.

Minimal skeleton:

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": []
}
```

In this example:

- `version` specifies the SARIF model version of the document.
- `$schema` links a schema helping validators/editors check structure; documents may omit this field depending on producer/consumer.
- `runs` lists the analysis runs represented in the document.

**Important warning:** `"runs": []` means only that **the file contains no runs**. It does not prove source was scanned and found clean.

### 3.1. Valid JSON differs from valid SARIF

The following is syntactically valid JSON:

```json
{
  "version": "2.1.0",
  "runs": "no problems"
}
```

Yet `runs` must be an **array**, not a string. Therefore distinguish:

1. **JSON parse validity**: does it follow JSON syntax?
2. **SARIF schema validity**: do properties/types/values conform to the specification?
3. **Semantic integrity**: do rule IDs, locations, artifacts, fingerprints, and references align logically?
4. **Analysis completeness**: were mandatory code/rules actually processed fully?

Steps 1–3 never imply step 4.

## 4. Overall Structure: `runs`, `tool`, `results`

A run typically represents one execution or result batch emitted as a unit by a producer. Key elements:

```text
SARIF document
├── version
├── $schema (optional)
└── runs[]
    ├── tool
    │   └── driver
    │       ├── name, version
    │       └── rules[]
    ├── results[]
    │   ├── ruleId
    │   ├── level
    │   ├── message
    │   ├── locations[]
    │   ├── relatedLocations[] (optional)
    │   ├── codeFlows[] (optional)
    │   ├── partialFingerprints / fingerprints (optional)
    │   └── baselineState / suppressions (optional)
    ├── artifacts[] (optional)
    ├── invocations[] (optional)
    └── properties (optional)
```

This is a **study diagram of representative fields**, not an exhaustive listing of every property in the SARIF standard.

### 4.1. One run does not necessarily equal one repository

A document may hold:

- One run for analyzer A in module `gateway`.
- One run for analyzer B in module `billing`.
- Multiple runs of the same tool for distinct scopes or configurations.

Thus seeing `runs.length === 1` never lets you conclude “the entire repo was scanned completely once”. **Actual scope is determined by configuration and execution evidence**, not array length in JSON.

## 5. A Complete, Small, Human-Readable SARIF Example

Suppose `src/main/java/com/acme/UserEndpoint.java` contains:

```java
package com.acme;
public final class UserEndpoint {
    public int length(String raw) {
        String userName = raw;
        return userName.length();
    }
}
```

In this example, `raw` may be null per caller contract. Calling `length(null)` causes `userName.length()` to throw `NullPointerException`. An analyzer may emit a dereference warning.

An **illustrative sample SARIF**:

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleJavaAnalyzer",
          "version": "1.0.0",
          "rules": [
            {
              "id": "JAVA_NULL_001",
              "shortDescription": {
                "text": "Possible null dereference"
              },
              "defaultConfiguration": {
                "level": "warning"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA_NULL_001",
          "level": "warning",
          "message": {
            "text": "userName may be null when length() is called."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/acme/UserEndpoint.java"
                },
                "region": {
                  "startLine": 5,
                  "startColumn": 16
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

**This is synthetic example data**, not real output from PMD, SpotBugs, Error Prone, or CodeQL. IDs and messages were chosen to illustrate structure.

### 5.1. What each field tells us

| Field | Example | Meaning |
|---|---|---|
| `runs[0].tool.driver.name` | `ExampleJavaAnalyzer` | Name of producer/analyzer |
| `driver.version` | `1.0.0` | Analyzer version in run |
| `driver.rules[0].id` | `JAVA_NULL_001` | Rule descriptor |
| `results[0].ruleId` | `JAVA_NULL_001` | Rule linked to finding |
| `results[0].level` | `warning` | Result level as represented in SARIF |
| `results[0].message.text` | Descriptive string | Primary finding message |
| `locations[0].physicalLocation` | URI + line/column | Reported physical location |
| `region.startLine` | `5` | Starting line of region, 1-based |

Read from outside in: **tool → rule → result → location → source code**. Only then examine whether the rule had sufficient path data, contracts, and context to judge the warning true or false.

## 6. `Rule descriptor` Differs from `result`

A **rule descriptor** describes a class of issue the analyzer can detect. A **result** describes a specific instance where the rule applied and fired.

Example:

```json
{
  "id": "JAVA_RESOURCE_002",
  "shortDescription": {
    "text": "Resource may remain open on method exit"
  },
  "fullDescription": {
    "text": "Checks a specified resource lifecycle property."
  },
  "defaultConfiguration": {
    "level": "warning"
  }
}
```

This is an **illustrative rule descriptor**, not a finding. It does not specify:

- Which file is violated.
- Which specific `throw` or `return` path.
- Which resource object remains unclosed.
- Whether a finding is accepted/suppressed.

Those details belong in **result** and its related structures.

### 6.1. Why cannot we rely solely on `ruleId`?

Two tools can use similar or identical strings with **different detection definitions, priorities, and scopes**. When merging reports, use a fuller identifier such as:

```text
(tool identity, tool version, rule ID, ruleset/configuration)
```

and when tracking issues, also establish a **logical finding identity**.

If a consumer collapses every rule named `NULL_DEREFERENCE` into one bucket with uniform precision, it skews metrics and prioritization policies.

## 7. `Result`: Message, Level, and Evidence

A `result` represents **one reporting event under the producer's model**, not necessarily an independent runtime bug.

A result can contain:

- `ruleId`: rule ID.
- `level`: e.g., `error`, `warning`, `note`, `none` per SARIF semantics.
- `message`: describes the finding; typically `text` or message-template reference.
- `locations`: one or more locations.
- `relatedLocations`: relevant locations not necessarily the primary finding site.
- `codeFlows`: control/data paths if the producer built a trace.
- `fingerprints` and `partialFingerprints`: aids issue matching.
- `baselineState`: status relative to a baseline if known by producer.
- `suppressions`: suppression metadata when represented.

**Not every field is mandatory in every case.** A producer may emit a finding without code flows; lacking a code flow **does not prove a finding false**, though it makes path verification harder.

### 7.1. `level` does not equal universal security severity

If a finding has:

```json
{
  "ruleId": "JAVA_STYLE_010",
  "level": "error",
  "message": {
    "text": "Code violates the configured style rule."
  }
}
```

You cannot conclude this is a **critical security vulnerability**. `level` reflects how the **producer/consumer** represents reporting severity, possibly mapped from tool priority/severity.

Some integrations support **extension properties** for security severity, precision, or category. However, keys, scales, and rendering **depend on the SARIF-ingesting platform**. Do not assume all systems interpret a numeric score as the same risk tier.

## 8. `Location`: File, Line, Column, and Artifact Identity

To surface warnings directly in IDEs or PR diffs, consumers must locate the corresponding code.

Example:

```json
{
  "physicalLocation": {
    "artifactLocation": {
      "uri": "src/main/java/com/acme/UserEndpoint.java"
    },
    "region": {
      "startLine": 5,
      "startColumn": 16,
      "endLine": 5,
      "endColumn": 24
    }
  }
}
```

Line/column values in SARIF describe text regions; rules for **column encoding**, line endings, and mapping follow the SARIF model and specific tool. **You cannot guarantee** coordinates match merely by reading “line 5”: verify encoding, compiler/source mapping, and exact commit file.

### 8.1. Path pitfalls

Three common URI forms appear:

```text
src/main/java/com/acme/UserEndpoint.java
file:///workspace/repo/src/main/java/com/acme/UserEndpoint.java
file:///C:/agent/work/repo/src/main/java/com/acme/UserEndpoint.java
```

CI absolute paths can:

- Fail to exist on developer machines.
- Leak internal workspace layout.
- Prevent consumers from attaching annotations to repository files.
- Change across runners or operating systems.

**Prefer stable repository-relative URIs** per consumer conventions, using valid base URIs when needed. Never blindly strip slashes or replace `file:///` with arbitrary strings; ensure proper resolution.

### 8.2. URI base and path normalization

SARIF represents locations with `artifactLocation.uri` and base URI mechanisms. A producer might conceptually emit:

```json
{
  "artifactLocation": {
    "uri": "src/main/java/com/acme/UserEndpoint.java",
    "uriBaseId": "%SRCROOT%"
  }
}
```

Here `%SRCROOT%` is merely a **base identifier chosen for the run**; when used, define and supply base URIs per SARIF schema/semantics so consumers do not guess. Specific service integrations may demand other path normalization.

Before uploading, pick a sample finding and verify **clicking the URI opens the exact file revision**. If all warnings point to `/tmp/agent/Unknown.java`, the report may be valid JSON yet unhelpful.

## 9. `Artifacts` and Path Counts in a Report

A `run` can describe involved artifacts, such as source files or components used by the analyzer. Where supported by versions/tools, `run.artifacts` centralizes artifact metadata.

Condensed example:

```json
{
  "artifacts": [
    {
      "location": {
        "uri": "src/main/java/com/acme/UserEndpoint.java"
      }
    },
    {
      "location": {
        "uri": "src/main/java/com/acme/SqlGateway.java"
      }
    }
  ]
}
```

This is a **fragment of a run**, not a complete SARIF document.

**Distinguish:**

1. Artifacts **referenced in findings**.
2. Artifacts listed in `artifacts`.
3. Artifacts **read by the parser**.
4. Artifacts **successfully analyzed by every mandatory rule**.

These four sets are not automatically equal. A clean file may still be scanned; a file listed in `artifacts` may not have completed every rule.

## 10. `CodeFlows`: Communicating Complex Warning Paths

A taint warning needs more than the **sink**. Reviewers also want to see which steps the input traversed:

```text
HTTP input (source)
      |
      v
value = requestParameter
      |
      v
sql = SQL literal + value
      |
      v
Statement.executeQuery(sql) (sink)
```

When the producer captures traces, SARIF provides `codeFlows`, containing `threadFlows` and sequences of `locations` to express steps along an execution/analysis path.

### 10.1. Condensed `codeFlows` example

Suppose `SqlGateway.java` reads input on line 8, concatenates the query on line 11, and runs it on line 13. A result can carry:

```json
{
  "ruleId": "JAVA_SQL_TAINT",
  "level": "error",
  "message": {
    "text": "Untrusted input may influence SQL command text."
  },
  "codeFlows": [
    {
      "threadFlows": [
        {
          "locations": [
            {
              "location": {
                "message": {
                  "text": "Untrusted data enters."
                },
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/com/acme/SqlGateway.java"
                  },
                  "region": {
                    "startLine": 8
                  }
                }
              }
            },
            {
              "location": {
                "message": {
                  "text": "Value is concatenated into SQL text."
                },
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/com/acme/SqlGateway.java"
                  },
                  "region": {
                    "startLine": 11
                  }
                }
              }
            },
            {
              "location": {
                "message": {
                  "text": "SQL statement is executed."
                },
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/com/acme/SqlGateway.java"
                  },
                  "region": {
                    "startLine": 13
                  }
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

This is an **illustrative result fragment**. A complete finding typically also carries primary `locations` and tool/rule metadata in the enclosing run.

### 10.2. Traces in SARIF are not self-proving

An analyzer may emit an **abstract** path containing infeasible branches caused by state merging, missing context, or overly broad call graphs. Therefore:

- `codeFlows` help **understand the analyzer's hypothesis**.
- Verify **guards, aliases, source/sink contracts, and exceptional edges**.
- A trace may be **abbreviated**, omitting intermediate statements.
- Missing traces do not prove a rule wrong, yet limit auditability.
- If the analyzer lacked implementations or timed out, traces may miss real paths.

Read traces alongside the **exact source revision** instead of trusting displayed arrows blindly.

## 11. `RelatedLocations` Differ from Steps in `codeFlows`

`relatedLocations` supply related spots explaining a finding; they **do not imply execution order**.

For example, a warning may note:

- Primary location: `return value.length()` may NPE.
- Related location: method parameter annotated `@Nullable`.
- Another related location: caller passing null.

Related points help reviewers find context, whereas to express sequential **source → propagation → sink**, `codeFlows` fits better when the tool produces traces.

Do not confuse them:

| Field kind | Purpose |
|---|---|
| `locations` | Primary finding location |
| `relatedLocations` | Relevant spots to inspect |
| `codeFlows` | Ordered sequence along analysis path |
| `logicalLocations` (if present) | Class, method, namespace, or other logical location |
| `fixes` (if present) | Suggested edits; review before applying |

Not every producer populates every field, and consumers may display only **part** of them.

## 12. Fingerprints: Matching Findings Across Scans

In CI, files shift lines when imports are added or code is refactored. If findings are tracked solely by `ruleId + file + line`, old warnings get flagged as **new findings** after line shifts.

SARIF supports mechanisms like `fingerprints` and `partialFingerprints` so producers/consumers have extra logical-identity signals.

Illustrative result fragment:

```json
{
  "ruleId": "JAVA_NULL_001",
  "message": {
    "text": "Possible null dereference."
  },
  "partialFingerprints": {
    "logicalSourceSinkContext": "example-case-001"
  }
}
```

The key `logicalSourceSinkContext` and value above are **hypothetical producer sample data**, not a standard fingerprint required across all tools. Different converters use different algorithms, keys, and inputs.

### 12.1. What errors stem from overly weak fingerprints?

Suppose `AccountDao.java` holds two distinct SQL injection sites:

```text
Rule: SQL_INJECTION
File: AccountDao.java
Method: findByName  -> finding F1
Method: findByEmail -> finding F2
```

If fingerprints use only:

```text
(ruleId, filePath)
```

then F1 and F2 share the same key. If the baseline accepted F1, weak matching can **wrongly hide F2 as an old defect**.

### 12.2. Overly sensitive fingerprints also cause errors

If fingerprints include **line numbers** or exact full source text, adding one comment changes the fingerprint; the old finding gets classified as `NEW`.

Hence fingerprints are **comparison aids**, not perfect identities. Accurate auditing combines:

- Rule identity and tool/ruleset.
- Class/method/logical location.
- Trace or defective data/object kind.
- Sufficiently stable code context.
- Ambiguity checks and **occurrence counts**.
- Compile/source mapping status and report provenance.

## 13. Baselines and Finding Statuses Across Runs

SARIF includes `baselineState` to express a result's status relative to a baseline when the producer has comparison data. Common SARIF 2.1.0 values include:

- `new`: finding considered new relative to baseline.
- `unchanged`: finding considered continuing without significant change.
- `updated`: finding recognized as the same logical issue with changes.
- `absent`: case where producer represents a baseline finding missing in the new analysis.

**Note:** not every producer populates this field, and platforms may **compute classification themselves** from run data/fingerprints or upload history. Never infer from `baselineState` being present that matching is **100% exact**.

### 13.1. Comparison example

```text
Commit C1:
  F1 = possible NPE at UserEndpoint.length
  F2 = SQL injection at ReportDao.queryByName

Commit C2:
  F1 = no longer reported after guard fix
  F2 = still present, same logical issue
  F3 = new SQL injection at ReportDao.queryByRegion
```

Expected diff report:

| Logical issue | Expected status | Action |
|---|---|---|
| F1 | Resolved candidate / absent | Verify rule and scope still ran; code actually fixed |
| F2 | Unchanged | Track in backlog or remediate |
| F3 | New | Review independently; do not inherit F2's baseline |

Even when F3 shares `ruleId` and file with F2, treat it as a **distinct issue** when sources/sinks or logical locations differ.

### 13.2. “No longer seen” does not mean “fixed”

A finding can vanish because:

1. Code changed and removed the bug.
2. Files/classes were excluded or a module was skipped.
3. Rules were disabled, severity-filtered, or newly suppressed.
4. Analyzer timed out or hit parse errors.
5. Scanned bytecode was a stale or partial artifact.
6. Fingerprints shifted and consumers mis-matched.
7. The report came from a different commit.

**SARIF omitting a finding never proves reason #1 on its own.**

## 14. Suppressions and the Boundary of Risk Acceptance

SARIF can carry suppression metadata for a result. Some systems apply suppressions at source; others apply post-detection reporting policies.

Illustrative result fragment:

```json
{
  "ruleId": "JAVA_RESOURCE_002",
  "message": {
    "text": "Potentially unclosed resource."
  },
  "suppressions": [
    {
      "kind": "external",
      "justification": "Reviewed ownership transfer for this specific finding."
    }
  ]
}
```

`kind` and `justification` follow the SARIF schema, and **how suppression fields are honored** depends on the platform. This JSON does not mean an exception-governance system automatically approved the report.

### 14.1. Distinguishing concepts

- **False positive:** rule flagged a dangerous path, yet evidence proves the property is not violated.
- **True positive accepted risk:** bug may be real, yet the team temporarily accepts it.
- **Suppressed:** finding hidden or excluded from blocking gates via policy mechanisms.
- **Baselined:** old finding tracked without necessarily blocking new changes.
- **Resolved:** post-fix evidence shows the finding was eliminated.
- **Unknown:** insufficient results to conclude.

Never treat all `suppressed` findings as **false positives**, or treat them as fixed merely because PRs hide them.

### 14.2. Exceptions must be narrow enough

Package-wide suppression can mask newly added NPEs or SQL injections. A baseline keyed by `(rule, file)` can mis-match a different issue in the same file. Track **logical finding, rationale, owner, approver, and review criteria**—in a dedicated governance system beyond SARIF itself when needed.

## 15. Severity, Priority, Confidence, and Extension Properties

When aggregating multiple tools, standardize naming without **erasing original semantics**.

| Field/concept | Can mean | Must not infer |
|---|---|---|
| SARIF `level` | Result level like `error/warning/note/none` | CVSS score or defect probability |
| PMD priority | Rule priority per PMD/config | Security severity equivalent to another tool |
| SpotBugs rank/priority | Bug-pattern ranking scale | Same numeric scale as PMD |
| Taint confidence | Analyzer's trace certainty | Most sources are malicious inputs |
| SARIF `properties` | Extension metadata agreed by producer/consumer | Every consumer understands identical keys |

A converter can map tool priorities to SARIF `level`; that mapping policy must be **explicitly documented** and tested.

### 15.1. Safe rules when converting levels

1. Keep **original values** whenever possible, not just mapped levels.
2. Record **rule ID and analyzer identity** so original scales stay interpretable.
3. Never mechanically promote or demote severity by words like “high/medium”.
4. If security severity is needed, use metadata **supported by the consumer** and documented config.
5. Never let a strict style rule overshadow a low-confidence, high-impact security finding.

## 16. Multiple Analyzers, Multiple Runs: Aggregate Without Erasing Provenance

A Java pipeline may combine:

```text
PMD                -> SARIF run A (source/AST rules)
SpotBugs           -> SARIF run B (bytecode bug patterns)
Security analyzer  -> SARIF run C (taint paths)
Architecture check -> SARIF run D (dependency policy)
```

Conceptually, one SARIF document can hold multiple `runs`. However, each run must preserve **tool metadata, ruleset, input scope, and result interpretation**.

### 16.1. Common merging mistakes

- Replacing distinct `tool.driver` entries with one generic “StaticAnalyzer”: destroys rule provenance.
- Sharing the same `ruleId` across two rules with different semantics.
- Summing warnings across tools without checking **duplicate logical bugs**.
- Flattening all priorities to `error` without policy.
- Flattening `codeFlows` into one message string, stripping reviewers of traces.
- Merging `artifacts` without updating references/indices properly.
- Marking one run `complete` because another run finished.
- Accepting a report scanning `api` as evidence covering `gateway`.

**Merely concatenating JSON `runs` arrays is not enough** when resource references or converter metadata exist. When a merger is schema-unaware, test integrity post-conversion.

## 17. SARIF in IDEs, Pull Requests, and CI

A pipeline typically serves three consumers:

1. **IDE or editor:** brings findings to files/positions and helps developers read messages.
2. **Pull request:** posts annotations or comments on changed lines to support reviewing new findings.
3. **CI/dashboard:** stores scan history, tracks rules, and enforces merge/release gates.

Not every IDE or platform supports **SARIF directly**. Some require plugins, converters, or intermediary services. SARIF being a standard format **does not guarantee** every platform renders every field.

### 17.1. Checked pipeline diagram

```text
                  [Git commit C]
                         |
                         v
             [Build/compile Java code]
                         |
                 code/artifact C
                         |
                         v
              [Run configured analyzers]
                         |
                  native findings
                         |
                         v
                 [Export to SARIF]
                         |
                         v
          [Validate JSON, SARIF schema,
             locations & rule references]
                         |
                         v
           [Verify analysis completeness]
                    /             \
                 missing          complete
                    |                |
               INCOMPLETE        [Upload SARIF]
                                      |
                                upload success?
                                /          \
                               no           yes
                               |             |
                           INCOMPLETE   [Compare/gate]
                                            |
                               PASS / FAIL according policy
```

**Important:** systems may vary upload vs. gate order, yet must **separate upload failure from zero findings**. Never treat “upload failed so dashboard is empty” as PASS.

## 18. Example Workflow from Java Source to Displayed Finding

An illustrative flow:

```text
1. Developer edits UserEndpoint.java
2. Gradle/Maven compiles code for the target source set
3. Analyzer reads fresh source or classfile
4. Analyzer detects JAVA_NULL_001 on line 5
5. SARIF exporter generates runs[0].results[0]
6. Validator checks JSON/schema/paths/rules
7. CI uploader sends document to target platform
8. Platform displays finding near UserEndpoint.java:5
9. Developer inspects trace and checks null conditions
10. After fixing, rerun build/tests/analysis and compare results
```

Which steps require compilation depends on **tool inputs**. PMD normally reads Java sources; SpotBugs normally needs bytecode. Do not force every source analyzer to wait for a fresh JAR if it does not use JARs, though builds remain useful to verify valid patches.

### 18.1. Example Gradle/Maven checks before SARIF export

```bash
# If the project uses Gradle and tasks are configured:
./gradlew --no-daemon check

# If the project uses Maven with plugins/goals bound to lifecycle:
mvn -B -ntp verify
```

**These two commands illustrate workflow steps**, not executed here. There is no guarantee `check` or `verify` automatically runs every analyzer and exports SARIF. Inspect **actual project tasks/goals, plugins, reports, and converters**.

### 18.2. Conceptual CI job structure example

```yaml
# PIPELINE LOGIC ILLUSTRATION, NOT a runnable workflow
# for any specific CI platform.
jobs:
  java-analysis:
    steps:
      - checkout: expected-commit
      - compile: required-production-modules
      - run-analyzers: required-rulesets
      - export: reports/java-analysis.sarif
      - validate-sarif: schema-and-references
      - verify-coverage: expected-vs-successfully-analyzed
      - upload: reports/java-analysis.sarif
      - evaluate-policy: pass-fail-incomplete
```

Real configs must use **platform-appropriate plugins/actions/commands**. Do not paste this YAML into GitHub Actions, GitLab CI, or another tool expecting it to run directly.

## 19. Why Successful Upload Is Still Not Enough

A SARIF ingestion service may return “upload successful”, yet:

- The report belongs to an **old commit**.
- The tool scanned only `api`, skipping `gateway`.
- Required security rules were disabled.
- `results: []` happened because the analyzer was skipped.
- URIs fail to map to repository files.
- Findings were pre-filtered before export.
- The document lost code flows because the converter omitted them.
- A second upload overwrote or duplicated data depending on platform semantics.

**Upload success** proves the service **received a payload under the upload contract**, not that code was analyzed thoroughly or has no false negatives.

### 19.1. Must verify exact commit/build

A provenance record may store:

```text
Repository: shop
Commit: C2
Analyzer: ExampleJavaAnalyzer 1.0.0
Ruleset: java-security-v4 (hash...)
JDK/target: Java 17
Scope: api/main, gateway/main, billing/main
Source/bytecode artifact build ID: A2
Report path: reports/java-security.sarif
Report generation status: COMPLETE
Upload: SUCCESS
```

This data can live **outside SARIF** in a CI manifest and still be essential. SARIF does not replace the full provenance system.

## 20. Boundary with Analysis Completeness Rules

A report containing:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer"
        }
      },
      "results": []
    }
  ]
}
```

Can mean:

1. Analyzer ran completely and found nothing matching the ruleset.
2. Analyzer ran on an empty file set due to wrong source set.
3. Analyzer ran only on a clean module while another module was skipped.
4. Detection rules were turned off.
5. Converter emitted an empty report upon catching an exception.
6. Results were suppressed/filtered prior to export.

**You cannot distinguish these cases from `results: []` alone.**

### 20.1. Expected inventory and analyzed inventory

Notation:

- `E`: set of units **required to be analyzed** by policy, such as `(module, class/file, rule)`.
- `A`: set of units with evidence of **successful analysis**.
- `U=E\setminus A`: set of units lacking trustworthy results.

Scope completeness condition:

\[
U=\varnothing.
\]

When `|E|>0`, completion rate:

\[
C=\frac{|E\cap A|}{|E|}\times100\%.
\]

If `E` is unexpectedly empty, investigate inventory or configuration—never default to 100%.

### 20.2. Example

```text
Expected rule-target units:       200
Successfully analyzed:           185
Timed out:                         10
Unexpectedly skipped:              5
Findings in SARIF:                 0

Analysis completion:            92.5%
Correct gate:              INCOMPLETE
```

Even with a valid SARIF structure, 15 mandatory units lack results.

## 21. `invocations` and Analysis Error Notifications

SARIF can capture execution details—commands, statuses, and notifications—in `invocations`. A compliant producer can emit:

```json
{
  "invocations": [
    {
      "executionSuccessful": false,
      "toolExecutionNotifications": [
        {
          "level": "error",
          "message": {
            "text": "Analysis could not finish for a required target."
          }
        }
      ]
    }
  ]
}
```

This is a **run fragment**, not a complete document. Attributes and meanings follow the schema/version; analyzers populate fields differently.

### 21.1. `executionSuccessful: true` still does not prove policy compliance

A tool can succeed on a **misconfigured scope**. For example, a command finishes with `executionSuccessful=true` across 30 scanned files when policy requires 120 files.

Thus deciding PASS requires at least:

1. An independent expected-input set.
2. The set of successfully analyzed inputs/rules.
3. Parse, timeout, and unresolved-dependency statuses.
4. Findings plus baselines/suppressions.
5. Tool/ruleset/commit/artifact provenance.
6. Team-published quality rules.

One Boolean in SARIF **cannot replace this verification**.

## 22. Converting Native Reports to SARIF: Preserving Rule Semantics

Not every analyzer outputs SARIF natively. A **converter** may read native reports and emit SARIF. Converters must respect:

- Rule IDs, tool name, and version.
- Original message contents and priority/score attributes.
- Source file paths and line/column mappings.
- Trace evidence when present in native reports.
- Distinction between **source warnings** and **bytecode bug patterns**.
- Suppressions, baselines, and error statuses when available.
- Scanned vs. unscanned files/source sets.
- JSON/schema integrity and pre-/post-conversion finding counts.

### 22.1. Two dangerous conversion bugs

**Bug A — dropped findings:**

```text
Native report:  17 results
SARIF export:   14 results
Missing:         3 results
```

The converter may have dropped unmapped rules, logged an error and continued, or exported only high severities. If policy requires all 17, **explain the 3 missing items explicitly** rather than treating them as resolved.

**Bug B — dropped paths:**

```text
Native analyzer:
  source -> helper -> field -> SQL sink

SARIF consumer:
  "Possible SQL injection" at sink only
```

If the converter omits `codeFlows` despite native traces existing, reviewers struggle to assess false positives. The finding remains, yet **evidence quality degraded**.

### 22.2. Cross-checking by rule

A solid check compares:

```text
(rule ID, logical result ID, primary location)
Native count vs SARIF count
Native source/sink count vs SARIF trace count
Raw vs filtered/suppressed findings
Converter error/warning count
```

Matching totals are insufficient if the converter **altered rule IDs or corrupted locations**; test semantic mapping on known samples.

## 23. SARIF and Protecting Sensitive Information

SARIF files can contain:

- Repository paths and CI workspace paths.
- Internal class, package, method, or endpoint names.
- Source code snippets.
- Code flows revealing data-handling paths.
- Analyzer messages holding literal strings or config names.
- Documentation URIs or build metadata.

Treat SARIF as a **potentially sensitive technical artifact**, especially for security findings.

### 23.1. Operational principles

1. Never embed tokens, passwords, or real user data in `message.text`.
2. Review export of code snippets and absolute paths.
3. Restrict report viewing permissions per repository/CI policy.
4. Set appropriate artifact retention and deletion policies.
5. Avoid exposing internal source URLs or user metadata on public dashboards.
6. When redacting, re-check **schema, location references, and fingerprints** afterward.
7. Never assume uploading to an external service complies with organizational security policy.

This matters especially because traces can reveal **security control paths** even when no literal secret is present.

## 24. Triaging False Positives from a SARIF Result

Reviewers can follow this sequence:

1. **Read tool and rule:** which analyzer, version, and rule ID?
2. **Read message:** what condition does the rule assert?
3. **Open primary location:** does it match the scanned commit/source?
4. **Read related locations/code flows:** which inputs, guards, aliases, callees, sinks, or exits apply?
5. **Check Java contracts:** nullable receivers, resource ownership, exception flows, prepared statements, or mutable fields.
6. **Check path feasibility:** does the source-to-sink path contain contradictory branch conditions?
7. **Check analyzer limits:** is the rule actually path-sensitive/interprocedural?
8. **Check completeness:** did modules/rules finish with complete classpaths?
9. **Conclude:** real bug, proven false positive, accepted risk, or unknown.
10. **Verify post-fix:** compile/test/rerun; never just check that the finding disappeared from SARIF.

### 24.1. Java guard example

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

If SARIF warns of a possible NPE at `input.length()`, reviewers can prove **for an un-reassigned local `input`**, paths reaching the statement pass `input != null`.

This can be a **rule false positive** if the warning specifically targets NPE via null `input`. Yet with mutable fields or callbacks, guards may not hold across calls. Never judge truth purely from `level` or message; inspect **code and trace**.

## 25. A Finding Can Be Absent Even When a Real Bug Exists

Remember that **false negatives are not automatically recorded in SARIF**. When an analyzer misses a bug, it has **no result** to emit.

Causes include:

- Rule disabled or pattern unsupported.
- Source/class skipped via include/exclude filters.
- Stale bytecode artifact or missing dependencies.
- Reflection, dynamic dispatch, or unmodeled aliases/callbacks.
- Missing method summaries, sources/sinks, or sanitizer models.
- Timeouts, parse failures, OOM, or converter bugs.
- Suppressions/report filters hiding detected findings.
- Improper incremental scan invalidation.

Therefore combine SARIF validation with **labeled sample corpora**, sentinels expecting known warnings, and independent scope checks. Standardized reports help **clarify what the analyzer reported**, not reveal everything it missed.

## 26. Testing Pipeline Reliability with Sentinels

A **sentinel** is a small, controlled case forcing a rule to detect a known condition in a test/CI environment.

Example for a rule recognizing basic null dereferences:

```java
final class NullSentinel {
    static int trigger() {
        String value = null;
        return value.length();
    }
}
```

This is an **intentionally buggy fixture**, strictly for testing environments and never shipped in production artifacts.

Pipeline verification chain:

```text
Sentinel source/class included?
            |
            v
Parser/bytecode analyzer processed cleanly?
            |
            v
Expected rule actually executed?
            |
            v
Raw finding generated?
            |
            v
SARIF has right ruleId + location?
            |
            v
Consumer ingested and displayed?
            |
            v
Quality gate handled finding per policy?
```

### 26.1. Why sentinels help

They catch failures such as:

- Task did not run or hit `NO-SOURCE`.
- Rule unexpectedly disabled.
- Converter dropped findings.
- Wrong URI prevented annotations from appearing.
- Wildcard suppression masked new findings.
- Uploader returned success yet consumer failed to display in the right place.

**Limitation:** detecting one sentinel does not prove the analyzer catches **every** nullness path or SQL injection flaw. It verifies **one controlled operational path**.

## 27. Designing Quality Gates Based on SARIF and Supplemental Evidence

A quality gate must distinguish:

| Status | Condition | Meaning |
|---|---|---|
| **PASS** | Required scope/rules completed, report valid, no findings violate policy | Meets criteria within declared scope |
| **FAIL** | Real or unaccepted findings exceed policy | Requires fix/approval per policy |
| **INCOMPLETE** | Incomplete evidence: timeout, skip, invalid report, failed required upload, missing module | Cannot be treated as “clean” |

When **both findings and incompleteness** occur, preserve both signals, e.g.:

```text
findingPolicyViolation = true
analysisComplete = false
finalDecision = INCOMPLETE_WITH_FINDINGS
```

Exact status names vary by system; what matters is **not discarding findings or marking PASS merely because data is missing**.

### 27.1. Gate pseudocode

```text
function evaluate(scan, sarif, policy, manifest):
    if not scan.started:
        return INCOMPLETE("Analyzer not started")

    if not validJsonAndSarifSchema(sarif):
        return INCOMPLETE("Invalid SARIF document")

    if not reportMatchesCommitToolAndRuleset(scan, sarif):
        return INCOMPLETE("Stale or mismatched report")

    expected = approvedRequiredUnits(policy)
    analyzed = successfullyCompletedUnits(manifest)

    if expected unexpectedly empty:
        return INCOMPLETE("Suspicious empty scope")

    if any required unit missing from analyzed:
        return INCOMPLETE("Missing class/file/rule coverage")

    if scan.hasRequiredTimeoutOrParserError:
        return INCOMPLETE("Analysis incomplete")

    if policy.requiresUpload and not uploadSucceeded:
        return INCOMPLETE("Required SARIF upload failed")

    unmatched = unsuppressedResultsExceedingPolicy(
        sarif.results, policy.approvedExceptions
    )

    if unmatched not empty:
        return FAIL("Unaccepted findings")

    return PASS("Complete scan and policy satisfied")
```

This pseudocode intentionally separates `manifest` from SARIF because **not all producers embed expected/analyzed units** into reports. Do not treat `sarif.results` as a literal top-level field; `results` sits inside **each `run`**, so implementations must iterate over all relevant runs.

## 28. Synthesis Scenario: 0 Findings Yet Three Different Conclusions

Suppose a Java program consists of:

```text
app       70 classes
gateway   40 classes
billing   30 classes
----------------------
total    140 production classes
```

Policy requires security rules to complete on all mandatory units.

### 28.1. Run A — analysis complete

```text
Expected:                  140
Successfully analyzed:     140
Required rules complete:   yes
SARIF results:               0
Gate:                     PASS
```

Conclusion: no policy-violating findings within the **verified scope and model**. Do not conclude all latent defects in the program are absent.

### 28.2. Run B — gateway skipped

```text
Expected:                  140
Successfully analyzed:     100
Unexpected skip:            40
SARIF results:               0
Gate:              INCOMPLETE
```

40 gateway classes lack results. SARIF may still be valid, yet **coverage violates policy**.

### 28.3. Run C — findings filtered prior to export

```text
Expected:                  140
Successfully analyzed:     140
Native raw findings:         4
Approved suppressions:       1
Unknown filtered findings:   3
SARIF results:               0
Gate:           FAIL / REVIEW
```

Coverage may be complete, yet the **converter/filter dropped unapproved findings**. Fix classification and export workflows. Never equate Run C with Run A's PASS.

### 28.4. Takeaway

**Valid JSON schema, successful upload, finding count 0, and policy PASS are four separate assertions.** Reaching the final conclusion requires evidence linking all four across a complete pipeline.

## 29. Self-Check Exercises

### Exercise 1 — What is SARIF's role?

PMD outputs one report, SpotBugs outputs another, and a PR system wants to display both in one UI. How does SARIF help? Does it run those two analyzers directly?

### Exercise 2 — Reading a run

Given:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": { "name": "AnalyzerA" }
      },
      "results": []
    }
  ]
}
```

What can you conclude? What remains unknown about modules and rules?

### Exercise 3 — From rule to finding

In one run, `tool.driver.rules` has three descriptors and `results` has seven results. Can you state the program has exactly three defects or seven independent runtime bugs? Why?

### Exercise 4 — Warning location

`artifactLocation.uri` points to `file:///tmp/ci/job42/src/Service.java`. Why might PR annotations fail to appear? What must be checked?

### Exercise 5 — Code flow

A result has three steps: HTTP input source, helper, SQL sink. How does this trace help reviewers? Does it prove path feasibility by itself?

### Exercise 6 — Severity mapping

A converter maps PMD priority of a naming rule to SARIF `error`, while mapping a SQL taint finding to `warning`. Can you infer naming risk exceeds SQL taint risk? What policy is needed?

### Exercise 7 — Overly weak fingerprint

A baseline accepted `SQL_INJECTION` in `ReportDao.java`. A PR adds another SQL injection path in the same file; fingerprints use only `(ruleId,filePath)`. What is the risk?

### Exercise 8 — Baseline state

A result has `baselineState: "unchanged"`. Can you treat that result as fixed or a false positive? Why?

### Exercise 9 — Suppression

A result is masked by `suppressions`. Which cases must be separated before concluding it is a valid exception?

### Exercise 10 — Completion

A valid SARIF report has `results: []`, yet the analyzer ran on only 90/120 mandatory classes. What is the proper gate status and coverage?

### Exercise 11 — Converter

The native report has 18 findings, while SARIF exports only 16. Can you upload it and conclude the entire report converted accurately? What must be checked?

### Exercise 12 — Source/bytecode

A developer fixed `Customer.java`, yet the bytecode analyzer read the pre-fix JAR. What errors can the new SARIF report state? What must be cross-checked?

### Exercise 13 — Sentinel

A `NullSentinel` fixture should emit a finding yet the dashboard shows nothing. Name at least four layers where a failure can occur from source to consumer.

### Exercise 14 — CI integration

An uploader returns `SUCCESS`, yet security rules were turned off. Can policy be called PASS? Why?

### Exercise 15 — Audit design

Propose a minimal checklist to store for every SARIF export to support before/after comparisons and catch scope-induced false negatives.

### Suggested answers

- **Exercise 1:** SARIF standardizes how rules/results/locations/traces are represented for consumers; it neither runs PMD/SpotBugs nor detects bugs itself.
- **Exercise 2:** There is one run from `AnalyzerA` containing zero results. Unknown: which rules were enabled, which files were scanned, whether analysis completed, or whether results were filtered.
- **Exercise 3:** Three descriptors are three rule kinds, seven results are seven reported instances; multiple results may refer to one logical bug or be false positives.
- **Exercise 4:** CI-local absolute URIs fail to map to the PR checkout. You need proper relative paths, base URIs, commit info, and consumer resolution rules.
- **Exercise 5:** Helps trace data/sources/sinks and conditions to inspect. Traces can be abstract paths; still check guards, aliases, callees, and sanitizers.
- **Exercise 6:** No. SARIF levels do not standardize severity scales across tools. Policy mappings must preserve raw priority, severity/impact, and rule identity.
- **Exercise 7:** F2 can collide with F1 and get hidden. Use sufficiently distinct logical locations/traces and inspect occurrence counts.
- **Exercise 8:** No. `unchanged` reflects only producer baseline status, proving neither truth/falsity nor resolution.
- **Exercise 9:** Separate proven false positives, accepted-risk true positives, policy suppressions, and unknowns; verify owner, reason, scope, expiry, and tool semantics.
- **Exercise 10:** `INCOMPLETE`; coverage `90/120=75%`. `results: []` does not prove the remaining 30 classes are clean.
- **Exercise 11:** Not yet. Check rule ID mapping, missing findings, filters/suppressions, messages, locations, and traces; reject converters that silently drop mandatory findings.
- **Exercise 12:** Findings may persist from the old JAR or vanish erroneously. Check commit, build ID, classfiles, classpath, compile tasks, and tool version.
- **Exercise 13:** File excluded, parse/compile failure, disabled rule, analyzer timeout, converter dropped result, unmapped URI, failed upload, or consumer/filter suppression.
- **Exercise 14:** No. Successful report upload does not prove mandatory rules ran; gates must check rule inventory and execution status.
- **Exercise 15:** Store commit, build/artifact ID, source sets/modules, tool/version, ruleset/hash, expected/analyzed units, timeouts/skips/errors, SARIF path/hash, raw vs. displayed findings, fingerprints, baseline/suppressions, uploader status, and gate decision.

## 30. Practical Checklist When Using SARIF for Java Analysis

- [ ] Understand **SARIF is an interchange format**, not an analyzer.
- [ ] Identify the **SARIF version** and schema supported by producer/consumer.
- [ ] Verify valid structure of `runs`, `tool.driver`, `rules`, and `results`.
- [ ] Read **rule ID, message, level, and exact location** rather than counts alone.
- [ ] Know `level`, priority, confidence, and security severity **are not equivalent by default**.
- [ ] Verify URIs and source mappings open the exact file/commit in IDE or PRs.
- [ ] When `codeFlows` are present, inspect paths while still verifying feasibility against CFGs, data flow, and contracts.
- [ ] Do not infer execution order from `relatedLocations`.
- [ ] Do not key fingerprints solely on `(rule,file)` when multiple logical findings share a file.
- [ ] Ensure baselines/suppressions do not mask new violations and have reviewed evidence.
- [ ] Verify converters do not drop **rules, findings, locations, raw severities, or essential traces**.
- [ ] Ensure reports omit secrets, personal data, or sensitive unneeded URIs.
- [ ] Validate **JSON parsing, SARIF schema, and semantic references**.
- [ ] Maintain an independent inventory of mandatory **modules, source sets, files/classes, and rules**.
- [ ] Ensure builds/analyzers run on the **exact commit and fresh artifacts**, not stale classes/JARs.
- [ ] Never treat unexpected `SKIPPED`, `NO-SOURCE`, timeouts, or parse failures as clean.
- [ ] Verify upload status separately from **analysis completeness**.
- [ ] Ensure quality gates separate **PASS, FAIL, INCOMPLETE**, preserving findings even on execution errors.
- [ ] Maintain sentinel/regression tests to catch disabled rules or converter-dropped results.
- [ ] Rerun compile, tests, and analyzers post-fix before declaring findings resolved.

## 31. Summary

**SARIF provides a common language for exchanging static analysis results across tools, IDEs, and CI systems.** It describes **runs, tools, rules, results, messages, locations, and analysis traces** as producers can supply them. It helps aggregate and display warnings from Java source/bytecode tools for code review, cross-commit comparison, and auditable reporting.

Yet **SARIF validity proves neither correctness nor analysis completeness**. Questions like “is the null path feasible?”, “was input sanitized?”, and “is the resource closed on exceptional paths?” still require reasoning about **CFGs, data flow, abstract interpretation, aliases, call graphs, and API contracts**. A missing finding can still stem from skipped modules, disabled rules, shifted fingerprints, or lossy converters.

A sound workflow is **compile exact artifacts → run analyzers with right scope/rulesets → generate SARIF → validate schema and semantics → verify independent coverage → upload → triage and quality gate → rerun after fixing**. When provenance, rule evidence, and completion status are preserved, SARIF becomes an effective bridge between static analysis and Java development—rather than just a JSON file behind an empty warning table.

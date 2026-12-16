# Comparing Results Across Runs Without Double Counting

A Java project runs static analysis on laptops, pull requests (PRs), the main branch, and release builds. The same issue may be reported multiple times: on line 25 today and line 31 after adding an import; in both source and bytecode reports; or under two different rule names from two tools. Summing every warning line can report “50 new defects” when there are actually **a few new issues, many old ones, and some duplicates**.

Conversely, overly aggressive merging is equally dangerous. Two null dereference bugs in **two independent methods** should not become one merely for sharing a rule. A vanished result might mean **fixed**, yet could also stem from a disabled rule, unscanned module, changed classpath, or timed-out analysis.

This lesson belongs to the **Reports and CI** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The goal is learning how to compare Java static analysis runs by **finding identity**, **baselines**, **fingerprints**, **logical locations**, **path evidence**, and **run metadata**, while controlling duplicates when aggregating multiple tools. Results should guide decisions in IDEs, builds, and CI without creating **statistical false positives** or hiding **real bugs**.

> **Core principle:** Distinguish **one diagnostic occurrence** from **one issue needing remediation**, and label a finding *new*, *fixed*, or *duplicate* only with appropriate evidence for both **identity and coverage**.

## 1. Five Concepts That Must Not Be Conflated

| Concept | Meaning | Example |
| --- | --- | --- |
| **Finding/result** | A diagnostic emitted by a tool in one run | Nullness rule fires at `UserService.java:42` |
| **Occurrence** | One concrete appearance of a finding in a report | Same finding in builds #101 and #102 |
| **Tracked issue** | A record carrying governance status across multiple runs | Issue `BUG-52` open since last week |
| **Root cause** | Code/design defect producing one or more findings | One helper with a flawed nullness contract called in three places |
| **Duplicate** | Two occurrences confirmed to represent the same problem under current criteria | Same rule/call site, differing only in line number |

One *finding* may have multiple proof paths; one root cause may generate multiple findings; and a finding re-reported by one tool across two runs **is not two new bugs**.

For example, a developer renames a method without fixing the unsafe SQL query. On the next scan, the message contains the new method name or line number, yet the **vulnerability in how input enters SQL remains the same issue**.

### Counting units must be declared

At least three valid counts exist, answering different questions:

1. **Diagnostic occurrences:** number of records emitted by tools in one run.
2. **Unique findings:** distinct results after removing technical duplicates per defined rules.
3. **Actionable root-cause groups:** groups of issues the team plans to address with coordinated fixes.

Do not call all three “bug count” without defining them. Dashboards must state **counting units and deduplication methods**.

## 2. Why Pure Count Subtraction Is Wrong

Suppose:

| Run | Total occurrences in raw report |
| --- | ---: |
| A — main branch before change | 12 |
| B — pull request after change | 12 |

Possible realities:

- All 12 findings are unchanged: **zero new issues**.
- Two old findings were fixed and two new issues appeared: total stays 12.
- A tool upgrade merged or split rules: the number 12 reflects no quality stability.
- Two modules went unanalyzed in B while a new module was added: equal totals are coincidental.
- B has old findings with shifted line numbers: a line-based matcher thinks multiple new issues appeared.

**Subtracting `12 - 12 = 0` is not the count of new bugs.** Knowing what is new, old, or fixed requires comparing **each finding's identity** after aligning scope and rules.

An ideal model over normalized finding sets:

~~~text
A = baseline finding set
B = candidate finding set

New       = B \ A
Resolved  = A \ B
Unchanged = A ∩ B
~~~

This set notation holds **when** stable identity keys exist and both sets come from **comparable scopes**. In practice, identities are imperfect, requiring a **matching** layer and an **unknown/needs review** state rather than treating every unmatched ID as a new defect.

## 3. Change Statuses to Distinguish

| Comparison status | Meaning | Caution |
| --- | --- | --- |
| **New** | No matching finding in a comparable baseline | Might be an old bug newly caught by a new rule |
| **Unchanged / existing** | Same issue present in both runs | Location or message may shift |
| **Updated / moved** | Issue persists while attributes/locations shifted | Do not auto-count as new |
| **Resolved / absent** | Baseline finding missing from complete candidate run | May stem from lost coverage, suppression, or disabled rule |
| **Reintroduced** | Previously confirmed resolved issue reappears | Needs history and identity evidence |
| **Duplicate / correlated** | Multiple records matched to one problem | Preserve each record's origin and trace |
| **Unmatched / uncertain** | Insufficient evidence to match reliably | Requires triage; do not guess new or fixed |

In one reporting system, *updated* may mean severity or message changed; another uses different labels. This table is a **recommended governance model**, not a mandatory taxonomy across all analyzers.

### Do not use one status for two meanings

**New relative to baseline** is not necessarily **introduced by this commit**. When a new rule turns on, a multi-year bug gets reported for the first time. It is *new to the report*, not necessarily *new to the codebase*.

Likewise, *not reported* does not automatically mean *fixed*. Confirming a fix requires checking code, execution paths, and the new run's coverage.

## 4. What Must a Proper Baseline Contain?

A **baseline** is more than a list of warnings to ignore. It must describe the **reference run** you compare current results against.

A baseline record should capture:

- Analyzed source commit/version, reference branch, and creation time.
- Tool and **version**; plugins, rule pack, profile, and severity mappings.
- JDK/compiler, classpath, build profile, and scanned modules/source sets.
- Include/exclude paths, generated sources, entry points, and library models.
- Time budgets, skipped methods/classes, timeouts, and incomplete statuses.
- Raw results, suppressions, filters, and comparable normalized results.
- Fingerprint generation method and **fingerprint algorithm version**.
- With multiple tools, the producer list and correlation rules.

Illustrative record:

~~~yaml
# PSEUDOCONFIG / synthetic metadata, not syntax of any specific tool.
baseline:
  gitCommit: "abc123"
  branch: "main"
  analyzer: "SampleJavaAnalyzer"
  analyzerVersion: "1.x"
  ruleProfile: "java-default-v2"
  jdk: "selected-toolchain"
  modules: ["api", "core"]
  sourceSets: ["main"]
  analysisComplete: true
  fingerprintAlgorithm: "project-identity-v1"
  rawResultCount: 40
  suppressedResultCount: 3
~~~

These values are purely illustrative; `abc123` and tool names refer to no real environment. `analysisComplete: true` should be recorded only when the run has evidence confirming completion per defined criteria.

### Why require matching comparison boundaries?

If A scanned `api` and `core` while B scanned only `api`, all legacy findings in `core` **disappear from B**. They cannot be marked fixed. Classify them as **out of scope / not evaluated** or defer comparison on that subset.

If a SQL injection rule is turned off in B, the SQL finding disappearing does not prove the query is safe.

## 5. Identification by File and Line Is Insufficient

Consider Java code:

~~~java
final class UserService {
    static int parseLength(boolean skip) {
        String value = null;
        if (!skip) {
            value = "ok";
        }
        return value.length();
    }
}
~~~

When `skip == true`, `value.length()` can throw `NullPointerException`. An analyzer emits a warning on the `return` line.

After adding comment or import lines above:

~~~java
// Added copyright header.
// Added documentation.
// Added imports and formatting.
~~~

The defect path **did not change**, yet the marker moves from `UserService.java:7` to `UserService.java:10` or elsewhere.

If the identity key is:

~~~text
key = ruleId + ":" + filePath + ":" + lineNumber
~~~

the system may compute:

~~~text
Old: NULL_DEREFERENCE:UserService.java:7
New: NULL_DEREFERENCE:UserService.java:10

=> old resolved + new introduced  (WRONG conclusion in this example)
~~~

Line numbers are useful for **display and navigation**, never as the sole durable issue identity.

### Other edits that shift locations

- Formatting code or swapping tabs for spaces.
- Adding license headers or imports.
- Renaming classes/methods.
- Moving files to another package/module.
- Extracting methods or inlining helpers.
- Switching between source and bytecode locations.
- Generated source reordering methods after a generator upgrade.

A sound fingerprint must **survive harmless intentional edits** without colliding two independent defect sites merely because the code looks similar.

## 6. Generating Fingerprints: From Coarse to Semantic

A **fingerprint** is an identifier computed from finding attributes. It may be emitted by the tool, generated by a reporting platform, or added by an aggregator.

| Identity strategy | Pros | Cons |
| --- | --- | --- |
| `rule + file + line` | Simple, easy to debug | Breaks on line shifts |
| `rule + file + message` | Less line-dependent | Messages change with variable names/versions; duplicate messages on multiple lines |
| `rule + file + hash(source region)` | Survives line insertions above | Breaks when code near marker edits; collides on identical blocks |
| `rule + logical symbol + AST pattern` | Resilient to formatting | Needs parser/symbols and move/rename handling |
| `rule + source/sink + trace signature` | Helpful for taint/data-flow | Traces shift when call graphs/summaries change |
| `tool fingerprint + metadata` | Leverages producer algorithms | Not uniform across tools/versions |

Most real systems need a **combination of signals** and a matching strategy rather than a single hash string.

### Design rules

1. **Identify the rule** without depending on verbatim message text.
2. Prefer **logical symbols** like class/method/call site when available.
3. Retain **source context** or normalized snippets to handle line shifts.
4. For data-flow findings, retain **source/sink identities and relevant traces**.
5. Keep current locations for navigation without **treating them as unique keys**.
6. Version the fingerprint algorithm.
7. Never silently change keys and treat all findings as new.
8. Flag **uncertain matches** for manual review.

### Hashing does not create semantics

Computing `SHA-256(rule + file + line)` only shortens a string. It **does not solve** file/line drift. Hashing the **message** also fails to separate two distinct findings sharing identical wording.

“Hashing” is just mechanics. The key question is: **which characteristics of the issue feed the hash?**

## 7. Logical Location vs. Physical Location

A finding can be described by:

~~~text
Physical:
    src/main/java/com/example/UserService.java:42:17

Logical:
    com.example.UserService.parseLength(boolean)
    expression: value.length()
    rule: NULL_DEREFERENCE
~~~

Physical locations let developers click into code. Logical locations aid matching across line shifts. Still, **logical locations can also change** during renames or method extractions.

When comparing:

- Same class/method, rule, and expression with shifted line → likely **same issue moved**.
- Renamed method where Git diff shows code moved intact → use **move mapping** to correlate.
- Same pattern `input.trim()` in two independent methods → **never merge** merely for matching AST shape.
- One method split into two → review **split/merge** cases rather than forcing a single match.

### Example: two distinct bugs sharing a pattern

~~~java
static int countName(String name) {
    return name.length();
}

static int countAddress(String address) {
    return address.length();
}
~~~

If both `name` and `address` can be null, the two dereferences are **two separate risk points**. A key based only on `rule + shape "parameter.length()"` merges them wrongly.

Preserve **method context, involved parameters/fields, and call site** to tell when two bugs are independent.

## 8. SARIF and Comparison-Related Fields

**SARIF 2.1.0** (*Static Analysis Results Interchange Format*) is an interchange format for analysis results. Useful fields for comparison include:

- `runs[]`: run details and producer info.
- `tool.driver.name`, `version`, and `rules[]`: tool and rule info.
- `results[].ruleId`: rule that produced the finding.
- `results[].locations`: physical locations; may include logical locations depending on report.
- `results[].fingerprints` and `partialFingerprints`: producer-supplied identity values.
- `results[].relatedLocations`, `codeFlows`: context and paths when supported by producer.
- `results[].baselineState`: baseline correlation status if computed and populated by producer or processor.

**Structurally illustrative** JSON example:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "TeachingAnalyzer",
          "version": "1.0",
          "rules": [
            {
              "id": "NULL_DEREFERENCE",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "NULL_DEREFERENCE",
          "level": "warning",
          "message": {
            "text": "value may be null at length()"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/UserService.java"
                },
                "region": {
                  "startLine": 42,
                  "startColumn": 17
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-only-001"
          },
          "baselineState": "unchanged"
        }
      ]
    }
  ]
}
~~~

**Warning:** `example-only-001` is strictly an illustrative string, **not a valid hash computed from source**. `primaryLocationLineHash` merely shows a partial fingerprint key that might appear; do not assume all producers compute it identically. `baselineState` assumes **a baseline comparison already ran**; exporting a standalone SARIF file does not compute that state by itself.

### What SARIF does not guarantee

- Two tools emitting SARIF **do not share rule IDs or fingerprints**.
- `baselineState` may be absent; CI platforms may compute it later.
- `fingerprints` and `partialFingerprints` are not automatically version-independent.
- `relatedLocations` and `codeFlows` may be omitted.
- There is no default rule “same CWE equals same issue”.

A shared format **transports data**; it does not solve **identity matching** across different algorithms.

## 9. Two Deduplication Modes to Implement Separately

### A. Longitudinal matching (across time)

Answers:

> Is this finding in commit B the same finding seen in commit A?

For example, an NPE in `UserService.parseLength` appears in builds `#51` and `#52`, differing only in line number. Classify it as **existing/moved**, not a new issue in `#52`.

### B. Intra-run deduplication (within a single run)

Answers:

> Within build `#52`, do two records reflect the same defective behavior or two distinct issues?

For example, the same file was analyzed twice by nearly equivalent tasks and uploaded twice. That is a **technical duplicate** of the same finding and should be excluded from unique totals.

Both cases require slightly different algorithms and metadata. Never pool findings across all runs and count `distinct(ruleId)`: doing so collapses hundreds of bugs at different sites into one issue per rule.

## 10. Third Deduplication Layer: Correlating Results Across Tools

Suppose a pipeline runs:

~~~text
javac + Error Prone
SpotBugs bytecode scan
Another source/SAST analyzer
~~~

The same Java statement may be flagged by multiple tools, yet each has:

- Different rule IDs and severities.
- Different AST or bytecode scope.
- Different primary location selection.
- Different short/long traces and library models.
- Distinct confidence levels or classifications.

**Do not deduplicate solely by `CWE`**: a single CWE spans an entire family of flaws. Nor should all NPEs in one file merge into one issue.

An aggregator can preserve **each raw finding** and create a **correlation group**:

~~~text
Group: possible-nullness-UserService-parseLength
  - Error Prone-like source checker: result A
  - Bytecode checker: result B
  - Manual triage: both point to same dereference
~~~

The group above is illustrative. If the two tools' traces actually point to **two distinct dereferences**, keep **two issues**, even inside the same method.

### Preserve raw records when grouping

Each record must still retain:

- Individual tool and rule ID.
- Original location/trace.
- Original severity and confidence (if any).
- Link back to raw report.
- Match status and rationale.

One dashboard group must never block opening individual evidence. When two tools disagree, inspect both rather than blindly treating one as “truth”.

## 11. Identical Warning Pattern Does Not Mean Identical Root Cause

Example:

~~~java
final class SearchService {
    static int lengthOfName(String name) {
        return name.length();
    }

    static int lengthOfDepartment(String department) {
        return department.length();
    }
}
~~~

If both parameters can be null, both `length()` calls carry NPE risk. A checker may emit two findings in the same class. They **share a rule and expression shape**, yet are **two independent call sites**.

Conversely:

~~~java
static void twoUses(String input) {
    String value = null;

    if (input != null) {
        value = input;
    }

    System.out.println(value.length());
    System.out.println(value.substring(0, 1));
}
~~~

Fixing the condition initializing `value` resolves both markers. Moreover, along `input == null`, the first dereference throws NPE so the second dereference **never runs on that path**. Two markers do not necessarily imply two crashes in one execution.

Distinguish:

- Two independent **defect locations**.
- Two **defect paths** converging on one location.
- Two **tools** flagging one call site.
- Two **findings** sharing a root cause that may or may not take one fix.
- Two **temporal occurrences** of one issue.

Therefore systems should support **parent/group relationships** rather than forcing all concepts into one key.

## 12. Taint Traces: Multiple Sources Reaching One Sink

A Java example:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class QueryService {
    static void unsafeQuery(
            Statement statement, String name, String city)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '"
            + name + "' AND city = '" + city + "'";
        statement.executeQuery(sql);
    }
}
~~~

Suppose both `name` and `city` come from untrusted request sources. A taint analyzer may emit **two traces**:

~~~text
Trace A: source name -> SQL concatenation -> executeQuery
Trace B: source city -> SQL concatenation -> executeQuery
~~~

Two counting options make sense depending on goal:

1. **Trace-level**: two source → sink paths.
2. **Remediation group-level**: one unsafe SQL-building call site, fixed in one shot by switching to `PreparedStatement`.

Do not delete one trace to “leave only one bug” if security reviewers need to track **both input sources**. Better to retain both traces and **group by sink/remediation** where appropriate.

### Illustrative fix

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void safeQuery(
        Connection connection, String name, String city)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ? AND city = ?";
    try (PreparedStatement statement =
            connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.setString(2, city);
        statement.executeQuery();
    }
}
~~~

This prevents data from being concatenated directly into SQL syntax. Finding grouping never replaces verifying real sources/sinks and contracts.

## 13. Resource Leak Example: Multiple Exits, One Resource

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readValue(Path path, boolean skip) throws IOException {
    InputStream input = Files.newInputStream(path);

    if (skip) {
        return -1;
    }

    int value = input.read();
    input.close();
    return value;
}
~~~

If opening succeeds:

- Path `skip == true` skips `close()`.
- Path `skip == false` when `read()` throws `IOException` also skips `close()`.

A checker may report **two leak paths**. Readers can group them as **one ownership defect for `input`**, since fixing via `try-with-resources` covers both.

Yet keep traces for **both distinct conditions**, so post-fix tests cover both:

~~~java
static int readValueSafe(Path path, boolean skip)
        throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        if (skip) {
            return -1;
        }
        return input.read();
    }
}
~~~

A finding vanishing in the next run **is not enough** if the analyzer skips exception paths; testing early returns and I/O error paths confirms the fix.

## 14. One-to-One Matching Rule in Baseline Comparisons

A common bug lets **one baseline finding** match **multiple candidate findings** just because they share rule and method. Then three brand-new findings all get labeled “existing”.

A sound algorithm should:

1. Find candidate matches.
2. Score match strength/evidence.
3. Choose a **one-to-one** mapping per occurrence when counting distinct defect locations.
4. On **split/merge**, record explicit many-to-one relationships and flag for review.
5. Never let one baseline finding absorb or excuse unlimited new candidate findings.

Example:

~~~text
Baseline A:
  A1: NULL_RULE at foo(): callsite X

Candidate B:
  B1: NULL_RULE at foo(): callsite X
  B2: NULL_RULE at foo(): callsite Y

Comparison:
  A1 <-> B1   (existing)
  B2          (new, if Y is a distinct callsite in scope)
~~~

Matching solely on `rule + method` wrongly merges B2. Hence **call-site identity/context** is needed, not just method names.

## 15. Multi-Level Matching Algorithm

A typical workflow progresses from strongest to weakest signals.

### Level 1 — Exact producer fingerprint

With the same tool, compatible recognition version, stable fingerprint, and identical code scope/rule, there is strong evidence the finding is unchanged. Still verify whether the fingerprint encodes line numbers.

### Level 2 — Rule + logical site + source context

If fingerprints miss due to line shifts/renames, compare:

- Rule ID or mapped equivalent in the new version.
- Logical class/method/field/call site.
- AST/token pattern near marker.
- Git diff/rename/move mappings.
- Involved source/sink or receiver/field.

### Level 3 — Trace equivalence

For interprocedural findings, compare **source**, **sink**, key method edges, and involved objects. Intermediate steps can shift from helper inlining/extraction without changing the underlying risk.

### Level 4 — Controlled heuristics

If only messages look similar in the same file and neighborhood, mark as **candidate for manual triage** rather than auto-matching confidently.

### Level 5 — Unmatched

With insufficient evidence, leave as **unmatched/new candidate** and check full scope before concluding. Never force the system to emit a match.

~~~mermaid
flowchart TD
    N["Finding in new run"] --> P{"Valid exact fingerprint?"}
    P -->|Yes| U["Match existing"]
    P -->|No| S{"Rule + logical site + context?"}
    S -->|Certain| U
    S -->|No| T{"Equivalent trace/source/sink?"}
    T -->|Sufficient evidence| U
    T -->|Ambiguous| R["Manual review"]
    T -->|No| X["Candidate new"]
    U --> C["Apply 1-1 match / record split-merge if needed"]
~~~

**Not every tool supports this algorithm natively.** This is a design blueprint for result aggregators; implement according to available data and risk tolerance.

## 16. Pseudocode: Computing Deltas While Handling Uncertainty

~~~text
function compare(baselineRun, candidateRun):
    check comparability:
        code scope and entry points
        enabled rules and rule versions
        source/bytecode artifacts
        analysis completion and timeouts

    old = normalize(baselineRun.results)
    now = normalize(candidateRun.results)

    dedupe exact technical duplicates within each run

    matches = matchOneToOne(old, now,
        exact fingerprint,
        logical site and context,
        trace equivalence)

    existing = matched pairs
    newCandidates = now not matched
    absentCandidates = old not matched

    for each absentCandidate:
        if same scope/rule was fully evaluated:
            mark "resolved candidate"
        else:
            mark "not evaluated / unknown"

    for each ambiguous match or split/merge:
        mark "needs review"

    return existing, newCandidates, resolvedCandidates,
           unknown, groups, runMetadata
~~~

**Never do two things in production:**

- Treat every `absentCandidate` as fixed without verifying the new run was complete.
- Treat every `newCandidate` as definitely caused by the new commit, especially after tool/rule upgrades or scope expansion.

A sound system keeps **matching confidence** separate from **bug-checker severity/confidence**. Match confidence measures certainty that “two records are the same issue”; checker confidence measures certainty that “the issue is a real bug” (when provided by the tool).

## 17. Java Example for a Dedupe Key: Illustrating Limits of Simple Keys

This Java 17 snippet builds a basic key from tool, rule, symbol, and caller-supplied logical site:

~~~java
import java.util.Objects;

record Finding(
        String tool,
        String ruleId,
        String logicalSymbol,
        String siteSignature,
        String message,
        int line) {

    FindingKey simpleKey() {
        return new FindingKey(
            tool, ruleId, logicalSymbol, siteSignature);
    }
}

record FindingKey(
        String tool,
        String ruleId,
        String logicalSymbol,
        String siteSignature) {

    FindingKey {
        Objects.requireNonNull(tool);
        Objects.requireNonNull(ruleId);
        Objects.requireNonNull(logicalSymbol);
        Objects.requireNonNull(siteSignature);
    }
}
~~~

Key points:

- `line` and `message` are excluded from the key, so shifting lines/messages does not automatically create a new identity.
- `logicalSymbol` can be a normalized class/method name.
- `siteSignature` **must distinguish** two call sites within the same method; never use a generic string like `"length()"`.
- Method renames still alter the key; add a rename/move matching layer.
- Findings from different tools deliberately **do not** share keys, preventing unverified cross-tool merging.

This example is **not a complete production dedupe algorithm**. It demonstrates that choosing the right data fields matters far more than calling `hashCode()` on an arbitrary string.

### Do not use a message hash as an identity

~~~java
String fingerprint = Integer.toHexString(message.hashCode());
~~~

This is an **anti-example**: `message` changes on variable renames, rule versions, or locales; `String.hashCode()` is also not collision-resistant for issue identities. Report aggregators must design semantic keys and matching rather than relying on small hashes of display text.

## 18. Comparison Example Across Two Runs with Line Shifts

Suppose the same analyzer and rule profile ran, scope completed, and code changed only as described.

| Logical ID | Baseline A | Candidate B | Interpretation |
| --- | --- | --- | --- |
| `K1` — null in `parseLength` | `UserService.java:20` | `UserService.java:28` | **Existing/moved** due to added lines |
| `K2` — leak in `loadFile` | `FileLoader.java:40` | Absent on same checked path | **Resolved candidate**; verify fix |
| `K3` — SQL in `findUser` | Absent | `UserDao.java:66` | **New candidate** |
| `K4` — collection mismatch | `Ids.java:14` | `Ids.java:14` | **Unchanged** |
| `K5` — callback NPE | Absent | `TaskRunner.java:31` | **New candidate** |

Total occurrences:

~~~text
Baseline A: 3 findings (K1, K2, K4)
Candidate B: 4 findings (K1, K3, K4, K5)

Count delta: 4 - 3 = +1

Matching:
  Existing: K1, K4          = 2
  Resolved candidate: K2    = 1
  New candidates: K3, K5   = 2
~~~

This highlights the difference between **net finding growth** (+1) and **new issue candidates** (2). To understand quality change, inspect **both new and resolved counts**, not merely the difference of totals.

## 19. Same Bug Uploaded Twice in CI

A pipeline may accidentally run:

~~~text
Job A: compileJava + analyzer
Job B: build + analyzer (reruns compileJava)
Both upload the same result file
~~~

If the aggregator blindly adds every uploaded result, one finding appears twice on the same commit. This is a **pipeline record duplicate**, not two bug sources.

Prevention:

- Record **run ID, tool ID, module, source set, artifact/commit, producer config**.
- Upload one report per defined scope, or explicitly tag multiple executions.
- Deduplicate **same producer and same logical finding** on the same artifact when data confirms equivalence.
- Never deduplicate across two modules merely because filenames match, such as `UserService.java`.
- If a pipeline tests multiple JDK configurations, preserve **two observations** because a bug may trigger under only one configuration.
- Never use exact timestamps as identity keys; timestamps describe runs, not bugs.

### Duplicate upload vs. repeated observation

A finding re-detected by a tool in build `#102` is a **repeated temporal observation**, whose history must be kept. That differs from **two accidental copies of the same report in build `#102`**. Systems must not erase historical data merely to shrink displayed numbers.

## 20. Generated Source, Source Analyzers, and Bytecode Analyzers

Suppose the build generates:

~~~text
build/generated/sources/.../GeneratedClient.java
build/classes/java/main/.../GeneratedClient.class
~~~

A source analyzer may report on the generated Java line. A bytecode analyzer may report at a class/method and offset or mapped line. They may describe the same bug yet **have no automatic shared identity**.

Cross-source deduplication requires:

1. Mapping bytecode class/method back to source symbols.
2. Confirming bytecode artifacts came from the **exact same source/version**.
3. Comparing rules and behavior: same dereference, call site, and data?
4. Retaining each tool's provenance and distinct details.
5. Never merging when the source analyzer flags one bug and the bytecode analyzer flags a **different bug in the same method**.

**Do not exclude all generated runtime code just to lower warning counts.** When generated code runs in production, real vulnerabilities still must be caught and fixed in templates/generators or proper control points.

## 21. Rule ID and Version Changes Can “Reincarnate” Findings

An analyzer update can:

- Rename a rule ID.
- Split one rule into two narrower checkers.
- Merge multiple checkers into one new rule.
- Improve algorithms and uncover previously missed legacy bugs.
- Change default severities.
- Change fingerprint computation.
- Change primary location or trace selection.

Example:

~~~text
Version 1:
  Rule OLD_NULL_CHECK -> 5 findings

Version 2:
  Rule NULL_DEREFERENCE -> 4 findings
  Rule NULL_CONTRACT    -> 2 findings
~~~

You cannot simply add `4 + 2` and conclude one new bug appeared. One finding may have split across categories, or v2 rules uncovered a previously unanalyzed path.

### Use controlled rule compatibility tables

When reliable rename docs exist, store:

~~~text
Rule mapping:
  OLD_NULL_CHECK -> NULL_DEREFERENCE
  Mapping type: rename / validated semantic equivalence
  Source: analyzer migration documentation
~~~

When one rule **splits**, mapping can be one-to-many and requires matching by location/trace. Never use rule mapping alone as proof that two findings are the same issue.

**Report two separate counts:** *newly detected after analyzer upgrade* and *introduced on code changes*, when sufficient data exists to distinguish them.

## 22. Fingerprint Changes Are Also a Migration

Suppose tool A switches its key from `rule+file+line` to `rule+AST-site` in a new release. Unchanged source findings suddenly receive new fingerprints.

A migration strategy:

1. Store the fingerprint algorithm version.
2. During a transition window, compute or store **both old and new keys** when possible.
3. Match findings via semantic location/trace to bridge history.
4. Flag uncertain matches.
5. Measure how many findings changed identity with zero code changes.
6. Prevent a false “wave of new bugs” merely from upgrading the fingerprint algorithm.

Not every producer allows recomputing historical fingerprints. When historical data is insufficient, **preserve unknown status** and document limitations instead of inventing resolved/new counts.

## 23. PR Baselines Must Pick the Right Comparison Point

In Git, several anchors can serve as a baseline:

- **Latest commit on main**.
- **Merge base** between the PR branch and target branch.
- **An evaluated release build**.
- **An approved repo-wide backlog baseline**.

Picking the wrong baseline attributes issues from another branch as “new by this PR”, or misses real bugs introduced after branching.

A commonly useful approach for PRs is comparing **against a comparable merge base** while staying aware of the current target branch state at merge time. Still, real pipelines may build synthetic merge commits or use platform-specific “new code” policies. Record the **exact reference commit and scope**.

### Do not equate “newly detected” with “new on changed lines”

An issue inside an old method can begin firing after:

- New code calls the old method with dangerous input.
- An annotation or contract changes.
- A new rule turns on.
- Classpath or call graph expands.
- The analyzer upgrades.

A finding on an unchanged line can still be a **regression caused by the PR creating a new call path**. Conversely, a warning on a new line may simply be old code shifted during refactoring.

**Diff lines are a signal for prioritizing triage, not proof of bug origin.**

## 24. When a Finding Disappears: Verify Before Calling It Resolved

A result disappearing from the candidate run can stem from:

| Cause | Proper classification | Evidence required |
| --- | --- | --- |
| Code fixed the buggy condition | Resolved candidate → confirmed fix | Diff, trace gone, tests/analysis with coverage |
| File/module went unscanned | Not evaluated | Include/exclude config, module/task logs |
| Rule disabled or profile changed | Not evaluated by rule | Rule list, config |
| Tool timed out, method skipped | Unknown / incomplete | Exit status, timeouts, method coverage |
| Fingerprint changed or file renamed | Moved/existing candidate | Semantic match, Git move mapping |
| Finding suppressed | Suppressed/hidden | Suppression metadata, raw report |
| UI shows new issues only | Existing hidden by view | Baseline/filter, raw results |
| Rule changed algorithm/coverage | Analyzer behavior change | Version/rule migration notes |

**Zero findings does not mean zero bugs.** In particular, a broken run or missing classpath **can never be used to batch-close issues**.

### Proving a fix with multiple layers of evidence

For example, fixing a leak with `try-with-resources`:

1. Read the diff to verify the resource is managed across all `return` and exception paths.
2. Rerun the rule on the right method/target.
3. Confirm no timeouts or skips occurred.
4. Add tests for early returns and I/O failure paths as appropriate.
5. Record the issue identity as confirmed resolved.

A vanished finding is **one signal**, not complete proof when risk is high.

## 25. Reintroduced: Returning Bugs Need History, Not Just Two Snapshots

If issue `K1`:

~~~text
Run 100: Present
Run 101: Resolved and verified
Run 102: Present again at same logical site
~~~

then Run 102 can be marked **reintroduced**, rather than merely “new”. This requires a stable identity history plus knowledge that Run 101 genuinely had coverage.

If Run 101 never ran the checker, the finding's absence then **proves no fix**. Never mark reintroduced based on a gap from missing analysis.

### Distinguishing reintroduction from a new bug of the same kind

If the same rule fires at **call site X** earlier and **call site Y** later, they are two independent defects. If buggy code was copy-pasted elsewhere, the team may group remediation patterns, yet by identity the **new location is a new issue**, not a resurrection of the old one.

## 26. Severity and Message Changes Do Not Automatically Make a New Issue

A finding may flip from `warning` to `error` due to policy or tool versions while code and defect paths stay identical.

Reports should separate:

~~~text
Issue identity: same
Severity before: WARNING
Severity after: ERROR
Reason: rule profile updated
Code change: none
Action: reassess quality gate and remediation priority
~~~

If the message shifts from “may be null” to “always null” because a checker got sharper, that is a **change in evidence content** worth noting. Increased confidence/severity does not create a new issue by itself.

A system hashing the whole JSON result treats `message` or `level` edits as brand-new identities, creating needless duplicates. Keep separate:

- **Identity fields** for matching.
- **Observation fields** such as message, severity, trace, and tool version to track changes.
- **Workflow fields** such as owner, status, and risk acceptance for issue governance.

## 27. Severities Across Multiple Tools Cannot Be Summed or Compared Mechanically

Suppose Error Prone emits `ERROR` while SpotBugs emits `HIGH` for one defect. `ERROR` is a compilation diagnostic level; another tool's `HIGH` has its own semantics. Never infer that findings with different severities are **not duplicates**, or that matching severities are **guaranteed duplicates**.

A correlation group may look like:

~~~text
Issue group G-01
  Producer 1: Error Prone / rule A / ERROR
  Producer 2: Bytecode analyzer / rule B / HIGH
  Group action: review actual risk
  Group priority: set by project policy
~~~

Group priority should weigh **impact, confidence, reachability, data sensitivity, and fixability**, not sum or average raw severities.

**Do not discard original labels:** when mapping multiple severity scales onto one internal scale, preserve `originalSeverity` and versioned mapping tables for audits.

## 28. Quality Gates: Blocking on Well-Founded New Issues

A CI policy might state:

> Block merge when a **reliably matched new finding** exists in selected security/correctness rules, within the PR's scope of responsibility, without a valid exception.

Still specify:

- Which baseline defines **new**?
- Are `moved/existing` counted as new?
- If two tools report the same root cause, does it count as one group or two findings?
- How do incomplete reports fail/warn/mark unknown?
- Are there approved baselines or suppressions?
- Do rule upgrades cause waves of newly detected findings?
- Are severities/priorities mapped consistently?
- Are genuine pre-existing findings forgotten under “new issues only” policies?

### Pseudoconfig for policy

~~~yaml
# PSEUDOCONFIG POLICY, not runnable GitHub/Sonar/Gradle/Jenkins syntax.
staticAnalysisGate:
  baseline: "merge-base-of-target-branch"
  requireComparableScope: true
  onIncompleteRun: "fail-or-escalate-per-risk"
  dedupe:
    withinRun: "exact-producer-plus-semantic-site"
    acrossRuns: "fingerprint-then-logical-site-then-trace"
    acrossTools: "correlation-with-evidence"
  blockIf:
    - category: "security"
      state: "confirmed-new"
      minPriority: "project-P1"
  unknownMatches: "manual-review"
  preserveRawFindings: true
~~~

This conveys **intent**, not a copy-pasteable config file. Key names, priority tiers, and CI failure hooks must match your specific tools and organization.

## 29. Dashboards: What to Measure Instead of Total Warnings Alone?

A meaningful dashboard can surface:

| Metric | What to know |
| --- | --- |
| **Raw findings** | How many results did tools emit in the run? |
| **Exact technical duplicates** | How many upload/job/format copies were removed? |
| **Unique logical findings** | How many issues remain under internal keys and matching rules? |
| **Cross-tool correlated groups** | How many groups involve multiple producers? |
| **Existing/moved** | How many baseline issues persist? |
| **New candidates / confirmed new** | How many new candidates appeared and how many were verified? |
| **Resolved candidates / confirmed fixes** | How many vanished and how many were confirmed fixed? |
| **Unmatched/unknown** | How many lack sufficient basis to match? |
| **Suppressed/accepted risk** | How many findings are hidden or accepted with justification? |
| **Incomplete analyses** | Were any modules/rules/tasks skipped or timed out? |
| **Rule/version changes** | How many findings shifted due to analyzer upgrades? |
| **Trends by root cause** | Which bug patterns/APIs keep recurring? |

Not every tool supplies all fields natively. Where data is missing, record **not reported** rather than filling in `0`.

### Formulas need explicit denominators

~~~text
New rate (example) =
    confirmed new logical issues / reviewed candidate findings

Resolution rate (example) =
    confirmed fixed issues / issues confirmed present at baseline
~~~

These are **illustrative internal metric definitions**, not universal product standards. Always state time windows, rulesets, scopes, and whether unknowns are excluded.

## 30. Reference CI Workflow to Avoid Double Counting

~~~mermaid
flowchart TD
    B["Build Java code / artifacts"] --> A1["Source analyzer"]
    B --> A2["Bytecode analyzer"]
    B --> A3["javac/Error Prone"]
    A1 --> R["Save raw results + metadata"]
    A2 --> R
    A3 --> R
    R --> N["Normalize rules/locations/traces"]
    N --> D["Remove exact technical duplicates"]
    D --> C["Correlate same-run findings"]
    C --> P["Compare against comparable baseline"]
    P --> Q{"Confident match?"}
    Q -->|Yes| U["Existing/moved/resolved/new"]
    Q -->|Ambiguous| V["Needs review / unknown"]
    U --> G["Quality gate + dashboard"]
    V --> G
    G --> H["Triage + fix + test"]
~~~

This flow emphasizes **storing raw data before deduplication**. Keeping only merged results without raw reports makes it hard to prove why two findings collapsed or why an issue closed.

### Implementation steps in order

1. Identify tools, JDK, classpath, source sets, and modules to scan.
2. Establish a **comparable baseline** for the reference branch.
3. Preserve raw reports alongside commit, tool, and config metadata.
4. Normalize URIs/paths, rule identities, and locations **without erasing provenance**.
5. Strip technical duplicates within the same producer/run.
6. Correlate multi-producer findings with evidence and confidence.
7. Match baseline/candidate via fingerprints, logical sites, and traces.
8. Label issues *new, existing, moved, resolved candidate, unknown*.
9. Check run completeness before closing issues.
10. Apply quality gates by **rule/risk policy**, not raw log counts.
11. Route ambiguous cases to triage owners.
12. Retain history to detect reintroductions, rule migrations, and fix effectiveness.

## 31. Testing the Deduplication Algorithm Itself

Deduplication is software too, capable of **false-positive matching** and **false-negative matching**.

- **Over-merge:** two distinct problems merge into one issue, hiding a new bug.
- **Under-merge:** one problem splits into two issues, inflating new bug counts.

Maintain a test fixture suite:

| Case | Expected outcome |
| --- | --- |
| Insert 10 comment lines above finding | Remains same issue |
| Line shifts due to formatting | Remains same issue when evidence suffices |
| Add second dereference in same method | New issue does not merge with old issue |
| Severity flips warning → error | Same issue, updated attribute |
| Rename file and move method intact | Candidate moved; match via move/context |
| Two tools report same dereference | Correlation group with two producers, raw findings kept |
| Two distinct sources reach same SQL sink | Retain two traces; group remediation if helpful |
| Rule disabled in candidate | Baseline finding becomes not evaluated, not auto-resolved |
| Report times out in candidate | Do not declare fixed |
| Finding disappears after proper fix | Resolved candidate; verify fix |
| Duplicate upload of one report | Only one logical finding in same run |
| Rule renamed after version upgrade | Match via verified rule mapping; do not count all-new |

Notably, a system **can curb over-merging by requiring review** on near-matches lacking decisive proof. For severe security flaws, avoiding over-merges usually matters more than a tidier dashboard.

## 32. Practical Comparison Experiment

Suppose two scans run on the same Java module:

~~~text
RUN A
  N1: NULL_RULE / UserService.parseLength / line 20
  L1: LEAK_RULE / FileLoader.read / line 40
  S1: SQL_RULE  / UserDao.find / line 66

RUN B
  N2: NULL_RULE / UserService.parseLength / line 29
  S2: SQL_RULE  / UserDao.find / line 73
  C1: COLLECTION_RULE / Ids.contains / line 15
~~~

Assumptions:

- N1 and N2 share the same call site; lines were simply inserted.
- S1 and S2 share the same SQL sink; code was only formatted.
- L1 vanished **after fixing with try-with-resources**, with equivalent rules/scope and no timeouts across runs.
- C1 is a new collection-mismatch pattern in code.
- No duplicate uploads or suppression changes occurred.

Proper conclusions under these assumptions:

| Finding | Matching | Conclusion |
| --- | --- | --- |
| N1 ↔ N2 | Same logical site and rule | Existing/moved |
| S1 ↔ S2 | Same sink and rule | Existing/moved |
| L1 ↔ none | Leak path fixed, complete scan | Resolved candidate |
| none ↔ C1 | New checked finding | New candidate |

~~~text
A count = 3
B count = 3
Delta total = 0

Existing/moved = 2
Resolved candidate = 1
New candidate = 1
~~~

A dashboard showing only **0 net new warnings** would let the team overlook C1 despite a brand-new bug. Meanwhile, relying purely on line numbers would miscount N2 and S2 as **two new bugs**. This shows the value of issue-level matching over total subtraction.

### Alter assumptions to see boundaries

If RUN B **did not scan FileLoader**, the conclusion on L1 must flip to **not evaluated**, no longer resolved candidate.

If S2 appeared because a **new SQL rule turned on** where S1 lacked it, label it **newly detected after rule update** rather than blaming the PR for introducing a SQL bug.

## 33. Common Misconceptions

| Wrong claim | Accurate understanding |
| --- | --- |
| “Both runs have 20 warnings so no new bugs.” | Equal totals hide new and resolved issue churn. |
| “Line number changed so it's a new issue.” | Lines are locations, not durable identities. |
| “Same rule ID means same bug.” | One rule fires across hundreds of independent call sites. |
| “Same CWE means same finding.” | CWE groups weakness classes, not instance keys. |
| “Same message means duplicate.” | Identical messages appear at many separate sites. |
| “Hashing message or line suffices to dedupe.” | Hashing cannot supply missing semantic fields. |
| “Two tools flagged NPE so delete one.” | Verify identical call site/path; preserve both provenances. |
| “Two taint traces to one sink are one trace.” | Can group remediation while keeping distinct sources. |
| “Disappeared finding means fixed.” | Could be disabled rule, missing module, timeout, or suppression. |
| “New vs. baseline means introduced by this commit.” | Rule upgrades, scope growth, or identity shifts also create newly reported items. |
| “Severity changed so it's a new issue.” | Severity is an observation/policy attribute, not identity. |
| “Fingerprints make matching 100% exact.” | Fingerprints depend on version, lines, and algorithms. |
| “Green CI means all legacy bugs resolved.” | Gates may inspect only new findings or selected priorities. |
| “More merging is always better.” | Over-merging hides real bugs, causing dashboard false negatives. |
| “Multi-run issues should erase history.” | Keep historical observations to track trends and reintroductions. |
| “SARIF solves deduplication across tools.” | SARIF is an exchange format; matching needs its own logic. |

## 34. Self-Check Exercises with Answers

### Exercise 1. Unchanged total

A has 10 findings; B also has 10. B contains 2 new findings and 2 old findings disappeared.

**Question:** How many new issues exist?

**Answer:** There are **2 new candidates** assuming accurate matching, not 0. Totals stayed flat because 2 new offset 2 vanished.

### Exercise 2. Line shift

The same NPE in `parseLength` shifts from line 12 to 27 after adding comments.

**Answer:** If rule/call site/logic match with strong evidence, classify as **existing/moved** rather than creating a new issue solely over line numbers.

### Exercise 3. Two call sites

One method has two independent `name.length()` and `address.length()` calls, both flagged for NPE.

**Answer:** Never merge solely by `rule+method`. Use call-site/context to preserve two distinct issues when independent.

### Exercise 4. Duplicate upload

A build uploads the same report twice.

**Answer:** Strip **technical duplicates** within the same producer/artifact/run while keeping logs/provenance and preserving observations from other builds.

### Exercise 5. Two tools

A source checker and a bytecode checker both report nullness in `UserService.parseLength`.

**Answer:** Not enough to merge automatically. Compare expressions/call sites and traces, then build a correlation group retaining both raw findings.

### Exercise 6. Two taint sources

`name` and `city` both concatenate into one SQL query. The tool emits two traces.

**Answer:** Keep both traces when they prove distinct origins. Group under one `PreparedStatement` remediation action without deleting the second source.

### Exercise 7. Missing module

Candidate run skips `legacy`, and its old findings disappear.

**Answer:** Mark **not evaluated/out of scope**, never resolved.

### Exercise 8. Disabled rule

Baseline enables `SQL_RULE`; candidate turns it off.

**Answer:** Absence in candidate cannot be used as proof that SQL injection was fixed.

### Exercise 9. Severity changed

Same NPE moves from `WARNING` to `ERROR` due to a new policy.

**Answer:** Keep identity unchanged; update severity and quality-gate impact without spawning a new issue.

### Exercise 10. Renamed rule ID

Analyzer upgrades and `OLD_NULL` becomes `NEW_NULL`.

**Answer:** With a trusted semantic-equivalence mapping, match via rule mapping plus location/trace. Never treat every v2 finding as brand-new.

### Exercise 11. Message-based fingerprint

A finding's message changes after renaming a variable, and its fingerprint hashed the verbatim message.

**Answer:** The fingerprint breaks despite the bug persisting. Use logical site/source context and versioned algorithms.

### Exercise 12. Finding lost to timeout

Candidate shows 0 findings in a class while analysis logs report a timeout.

**Answer:** Mark **unknown/incomplete**, not resolved.

### Exercise 13. Merge base

A PR branched from commit A; `main` advanced to B. The baseline was picked randomly from a very old release.

**Answer:** Comparisons misattribute unrelated changes as PR bugs. Specify baseline commit and policy relative to merge base or target branch explicitly.

### Exercise 14. Reintroduced

An issue appeared in run 1, was verified fixed in complete run 2, then reappeared at the same logical site in run 3.

**Answer:** Classify as **reintroduced** given consistent identity and coverage, rather than merely “new”.

### Exercise 15. Over-merge

A dedupe system matches all findings sharing `ruleId + class`.

**Answer:** Too coarse; it merges independent call sites and hides new bugs. Use logical site/context and one-to-one matching.

### Exercise 16. Under-merge

A system keys on `file:line:message`; a formatter shifts lines while buggy code remains identical.

**Answer:** Generates spurious new issues. Use semantic site/fingerprints and position mapping instead of raw line/message.

### Exercise 17. SARIF

**Question:** How do `ruleId`, `partialFingerprints`, and `baselineState` differ?

**Answer:** `ruleId` identifies the checker; `partialFingerprints` aid instance matching; `baselineState` holds comparison status if computed. They do not substitute for one another.

### Exercise 18. Single dashboard number

Dashboard shows only “+3 warnings”.

**Question:** What details must be added?

**Answer:** At least **new, existing/moved, resolved candidates, unknown**, rule/source-set scope, suppressions, and completeness. `+3` is only a net delta, not the count of truly new defects.

## 35. Reference Workflow to Remember

~~~text
A. DEFINE COMPARISON SETS
   Commit/branch, source/JAR, modules, JDK, rule profile,
   analyzer version, scope completeness.

B. PRESERVE RAW RESULTS
   Tool, rule ID, message, location, trace, severity,
   fingerprints, suppressions, run metadata.

C. AUDITABLE NORMALIZATION
   Paths/URIs, logical symbols, rule mappings, sites/context.
   Never erase individual finding provenance.

D. INTRA-RUN DEDUPLICATION
   Remove upload/technical copies.
   Correlate multi-tool results by evidence, not message/CWE alone.

E. LONGITUDINAL MATCHING
   Compatible exact fingerprint -> logical site -> trace.
   Apply one-to-one matching; review splits/merges.

F. CLASSIFY OUTCOMES
   Existing/moved; new candidate; resolved candidate;
   reintroduced; unknown/not evaluated.

G. VERIFY AND DECIDE
   Inspect code/trace/coverage, triage, quality gate,
   tests, and retain history.
~~~

## 36. Summary

**Comparing static analysis results across runs is an issue-identity problem**, not subtracting two warning totals. A finding can shift lines, change messages, or appear across two tools while representing one risk. Conversely, two call sites firing the same rule are not automatically duplicates.

Reliable comparison requires **explicit baselines, auditable run metadata, multi-level identities, versioned fingerprints, logical locations, traces, one-to-one matching, and explicit preservation of uncertainty**. Separate **technical deduplication**, **cross-tool correlation**, and **longitudinal matching**, while retaining raw findings so evidence is never lost.

Across IDEs, builds, and CI, do not ask only **“How many extra warnings appeared this time?”**. Ask: **“How many issues are genuinely new, how many merely shifted location, how many were fixed under full coverage, and how many are currently merged or hidden?”**. Answering those questions lets teams block regressions on solid evidence, curb double counting, and avoid silently masking remaining Java bugs.

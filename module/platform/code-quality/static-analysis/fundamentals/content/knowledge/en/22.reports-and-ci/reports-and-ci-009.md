# Rule Identification, Source Locations, and Linking Results to the Exact Commit

A Java static analysis report stating **“possible null dereference at `OrderService.java:73`”** is truly useful only when readers know: **which rule** triggered the warning, **which code segment** was analyzed, the **exact path and position** in the source tree, and **which commit** holds that version of the code. If line 73 has shifted to another statement after a colleague added 20 lines, or CI scanned a synthetic merge commit while the dashboard attributed results to the PR head commit, warning links may point to unrelated code. Fixers waste time, reviewers may falsely mark defects as false positives, and quality gates can block or pass the wrong change.

The challenge goes beyond line numbers. An analyzer can rename a **rule ID** across upgrades; two tools can share the **same rule ID** with different meanings; a single defect can appear on different lines after formatting; and an old report can be uploaded under a current branch name. Reliable reporting must therefore manage **rule identity, finding identity, location provenance, code-snapshot identity, and scan-run provenance** together.

The lesson **“Rule Identification, Source Locations, and Linking Results to the Exact Commit”** belongs to the **Reports and CI** chapter of `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. We apply static analysis principles for Java source/bytecode, CFG, dataflow, abstract interpretation, and security rules to building reports that are **traceable, verifiable, comparable across runs, and accurately integrated into IDEs, builds, and CI**.

**Principle:** *A finding belongs to a specific analysis result; an analysis result belongs to a specific program snapshot; that snapshot must be bound to the exact revision and configuration.* Never replace those three links with mutable filenames or branch names.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **rule identity**, **finding identity**, **source location**, **analysis run identity**, **commit identity**, and **triage record**.
2. Explain why `ruleId` is not a globally unique key, `file:line` is not a stable fingerprint, and `branch=main` is not a fixed code revision.
3. Construct an explicit location record: repository, revision, normalized relative path, source region, symbol or method, and flow traces when present.
4. Understand how source-based and bytecode-based analyzers map defects to Java positions, including generated code, source mappings, and missing line-number metadata.
5. Use commit SHAs, checkout/build metadata, and CI job metadata to bind findings to the **exact code actually scanned**.
6. Distinguish **PR head commit** from **merge-result commit** and avoid publishing results against the wrong SHA.
7. Read relevant **SARIF 2.1.0** fields and recognize what SARIF can carry vs. what must be stored alongside the report.
8. Design fingerprints/baselines and match findings across refactors and rule upgrades without confusing “new bug” with “shifted position”.
9. Verify links, artifacts, gates, and provenance across IDE/build/CI; handle stale reports, partial scans, missing classpaths, or lost generated-source mappings.

## 2. Six Distinct Identities in One Report

| Identity | What question does it answer? | Illustrative example | Pitfall |
| --- | --- | --- | --- |
| **Rule** | *What class of issue is checked?* | `example.null-dereference` | Two tools may share IDs; IDs can change across versions |
| **Finding/alert** | *What did this analysis detect?* | An NPE path in `OrderService.load` | One rule emits many findings; findings shift lines |
| **Source location** | *Where in the scanned code?* | `src/main/java/.../OrderService.java:73` | Lines shift on formatting, renames, or generated code |
| **Analysis run** | *With which checks and when?* | Scanner A, profile P, CI run R | Reruns may differ in rules/models/classpath |
| **Code revision/snapshot** | *Which exact code was scanned?* | Repository + full commit SHA | Branch names/PR numbers are mutable |
| **Triage record** | *What did the team decide about it?* | Owner, status, waiver, ticket | Never tie permanent triage state solely to a line number |

For example, `NPE001` is a hypothetical **rule ID**; `NPE001 at line 73` is a **finding**; `false positive` is a **verdict from verifying that finding in context**, which does not make `NPE001` wrong everywhere else.

### 2.1. An appropriate data relationship

```text
Repository + exact code snapshot
                |
                v
       Analysis run + inputs
       tool, rules, classpath, scope
                |
                v
       Rule ID + concrete result
                |
                v
    Source location(s) + evidence
                |
                v
       Triage / policy decision
```

One finding can have **multiple locations**: primary warning site, data origin, intermediate steps, and sink. An issue tracker can link **repeated occurrences** of the same issue across revisions.

### 2.2. Three mandatory questions before opening a link

1. **Which repository** and **which SHA** does the link open?
2. Do the path/line match the **exact code revision the scanner read**?
3. Which **rule/tool/run** emitted the finding, and does its evidence still hold for that snapshot?

If these cannot be answered, the link is merely a navigation convenience, **not verified traceability**.

## 3. Rule Identity: `rule ID` Is a Scoped Namespace Key

### 3.1. A rule ID is not globally unique

**Hypothetical** example:

```text
Tool A:
    ruleId = NULL_DEREF
    checks = possible null dereference

Tool B:
    ruleId = NULL_DEREF
    checks = null-related API misuse
```

Matching `NULL_DEREF` strings **do not prove** two rules are identical, share algorithms, or share severity. Identifying a rule in unified reports requires at minimum:

```text
tool / producer identity
ruleId as emitted
tool version and/or rule pack version
rule configuration / profile
```

`(tool, ruleId)` generally acts as a scoped name; for **reproducibility**, include versions and configuration. If a rule's meaning shifts on upgrade, identical IDs no longer guarantee identical semantics.

### 3.2. What rule metadata should be stored?

| Field | What is it used for? |
| --- | --- |
| `toolName` / producer | Distinguishes tool namespaces |
| `toolVersion` | Identifies which analyzer/logic ran |
| `ruleId` | Looks up exact original rule |
| `rulePackVersion`, query suite/version | Identifies ruleset and models used |
| `ruleName` and description | Helps readers grasp the claim; does not replace ID |
| `defaultSeverity` / category | Original rule semantics; avoid conflating with team priority |
| `configurationHash` or profile ID | Identifies enabled rules, thresholds, and exclusions |
| `ruleHelpUri` when present | Opens rule documentation from results |

Dashboards should display **human-readable names** while keying on **original IDs**. Keying on display titles is risky: titles get translated, reworded, or shared across rules.

### 3.3. Rule ID differs from CWE, CVE, and ticket IDs

- **Rule ID**: identifier of a check published by an analyzer/ruleset.
- **CWE**: taxonomy of weakness families; multiple rules can map to the same CWE.
- **CVE**: identifier for a specific disclosed vulnerability in a given ecosystem; not a default ID for SAST findings in custom app code.
- **Ticket ID**: work-item identifier created by an organization's issue tracker.

Never replace all rule IDs with CWEs or attach an arbitrary CVE to a warning merely because it mentions “injection”. A newly flagged bug in project code usually **has no CVE**.

### 3.4. When a rule ID changes across versions

Suppose:

```text
Analyzer v1: JAVA-OLD-NULL
Analyzer v2: JAVA-POSSIBLE-NULL
```

If this is genuinely the **same check type** renamed, maintain a team-verified migration table:

```text
sourceTool: AnalyzerX
oldVersionRange: 1.x
oldRuleId: JAVA-OLD-NULL
newVersionRange: 2.x
newRuleId: JAVA-POSSIBLE-NULL
relationship: renamed / changed semantics / split / merged
reviewedBy: quality-team
```

Do not assume two rules are equivalent just from similar titles. When rules **split** or **merge**, re-evaluate baselines and finding trends; shifts may stem from detection changes rather than sudden code-quality swings.

## 4. A Finding Is a Specific Result, Not Just `rule + file + line`

### 4.1. One rule can emit multiple findings in the same file

```java
static int first(String a) {
    return a.length();
}

static int second(String b) {
    return b.length();
}
```

If both `a` and `b` can be null under caller contracts, a nullability rule can emit **two findings**. Never collapse them just for sharing a file and rule ID; each has its own **defect site/data source/condition**.

Conversely, one finding may be **reported by two tools**. That does not automatically imply two independent bugs; compare root cause, path, revision, and evidence.

### 4.2. Result occurrences vs. long-lived tracked issues

Distinguish:

```text
Result occurrence:
    a finding emitted during a specific scan run.

Tracked issue:
    a governance entity linked to corresponding
    result occurrences across multiple revisions.
```

Scan results should remain **immutable** once stored: changing triage status does not rewrite raw reports. Marking `confirmed`, `false positive`, or `accepted risk` belongs to the **triage layer** with an audit trail tied to policy and revision evidence.

### 4.3. A finding can be a path, not a single point

For taint analysis:

```text
Source: Controller.java:41         [HTTP input]
    -> Service.java:88            [propagation]
    -> GeneratedMapper.java:57    [field copy]
    -> Repository.java:116        [SQL concatenation]
Sink: Repository.java:120         [Statement.executeQuery]
```

These are **illustrative locations**, not real scan outputs. Linking to the sink matters, yet omitting source/path leaves fixers unsure whether real input reaches it. Paths can cross generated code and libraries without generating separate findings in every intermediate file.

## 5. Source Locations: Path, Line, Column, Symbol, and Revision

A location can be modeled as:

```text
Location = {
    repository identity,
    exact revision or source snapshot,
    source-root-relative path,
    startLine, startColumn,
    endLine, endColumn,
    method / class / enclosing symbol,
    location role: primary | source | flow-step | sink
}
```

Not every tool emits every field. **Missing fields must be recorded as absent**, never fabricated lines or symbols guessed from filenames.

### 5.1. Why are relative paths better than build-machine paths?

A containerized scanner may output:

```text
/workspace/project/services/api/src/main/java/com/acme/OrderService.java
```

While another CI agent emits:

```text
D:\build\agent\work\services\api\src\main\java\com\acme\OrderService.java
```

Under the same repository root, a suitable path for reports is:

```text
services/api/src/main/java/com/acme/OrderService.java
```

Normalizing to `/` and stripping workspace prefixes **must happen only after identifying the real repo root**. Never strip arbitrary leading segments and guess modules, as monorepos often contain multiple `OrderService.java` files.

### 5.2. Explicitly identify path types

| Path type | Example | Handling |
| --- | --- | --- |
| **Repository-relative** | `services/api/src/main/java/...` | Suitable for Git links at the exact revision |
| **Workspace-absolute** | `/agent/_work/42/s/...` | Convert via verified repo root |
| **Generated output** | `build/generated/sources/...` | Note whether source is committed or generated at build |
| **Bytecode class** | `build/classes/java/main/...class` | May need mapping to source path/method |
| **Library source/JAR** | `~/.m2/repository/...jar` | Never link as an application repo file |
| **Virtual/decompiled path** | IDE/decompiler-synthesized source | State clearly it does not exist in the commit |

**CI-machine absolute paths should never be stable keys.** They vary across runners and can expose usernames, internal layouts, or sensitive workspace details.

### 5.3. Lines and columns are not immutable

Initially:

```java
static int length(String name) {
    return name.length();
}
```

After adding imports or header comments, the dereference shifts from line 37 to line 52. **Logic remains identical**, yet `path:37` no longer points to the old statement in the new commit.

To open the exact spot, use the **commit SHA of the scan**. To track the issue across commits, use **line-drift-tolerant matching/fingerprints** or manual review.

### 5.4. Columns and encoding

Column indices can be counted in **characters**, bytes, or other conventions depending on the tool; interchange formats define their own rules. In SARIF, regions use fields such as `startLine` and `startColumn` along with column-kind conventions. When integrating two systems, check **1-based vs. 0-based indexing, encoding**, and handling of Unicode, tabs, and CRLF.

Never blindly add/subtract 1 from column numbers without checking producer and consumer contracts. Off-by-one column drift highlights the wrong expression in IDEs, especially around Unicode and surrogate characters.

### 5.5. Symbols complement—never replace—locations

`com.acme.orders.OrderService#load(long)` helps identify method scope across line shifts. However:

- Methods can be overloaded, renamed, or moved between classes;
- Lambdas/anonymous classes have compiler-generated names;
- Symbols differ between source ASTs and bytecode descriptors;
- Two source sets may hold identical FQNs for different artifacts.

Thus retain **symbol + source set/module + revision + path**, not method name alone.

## 6. Java Example: Identifying the Same NPE Across Two Revisions

Suppose at one commit we have:

```java
package com.acme.orders;

final class OrderService {
    static int labelLength(String label, boolean clear) {
        if (label == null) {
            return 0;
        }
        if (clear) {
            label = null;
        }
        return label.length();
    }
}
```

With input `label="x"`, `clear=true`, the final line throws `NullPointerException`. A **hypothetical** report:

```text
Repository: orders-service
Revision:   <SHA-A>
Tool:       ExampleAnalyzer 1.2
Rule:       JAVA.NULL_DEREF
Location:   src/main/java/com/acme/orders/OrderService.java:11
Method:     OrderService.labelLength(String, boolean)
Path:       clear=true -> label=null -> label.length()
```

Line numbers above are illustrative; never use them to assert positions on a real file.

### 6.1. Next commit adds comments

An unrelated change adds documentation above the method. The same NPE shifts to a new line:

```text
Revision:   <SHA-B>
Rule:       JAVA.NULL_DEREF
Location:   src/main/java/com/acme/orders/OrderService.java:17
Method:     OrderService.labelLength(String, boolean)
Path:       clear=true -> label=null -> label.length()
```

Matching solely by `(ruleId,path,line)` falsely marks the finding **resolved** at line 11 and **newly introduced** at line 17, even though the defect never changed.

### 6.2. Later commit fixes the root cause

```java
static int labelLength(String label, boolean clear) {
    if (label == null || clear) {
        return 0;
    }
    return label.length();
}
```

Now no normal path reaches `length()` with `label == null` in this example. A fresh scan should no longer emit that finding. Yet mark **resolved** only after confirming the scan ran on the right revision, the rule stayed enabled, scope was complete, and no analysis errors occurred.

**Zero findings at SHA-C** when a scanner crashed or a rule was turned off **is not** evidence the issue was fixed.

## 7. Source-Based and Bytecode-Based Analyzers Locate Differently

### 7.1. Source analysis

Tools reading `.java` and ASTs pinpoint expressions like `label.length()`, token ranges, enclosing classes/methods, and branch context. Still, they need **classpaths, generated symbols, and library contracts** to reason across interprocedural calls.

Before code generation runs, a method implementation might not exist yet for the analyzer to traverse.

### 7.2. Bytecode analysis

Tools analyzing `.class` or `.jar` files rely on:

- JVM class names and method descriptors;
- Bytecode instructions/offsets;
- Post-compilation exception tables and CFGs;
- `LineNumberTable` or debug metadata if present;
- Source file info and mappings provided by compiler/build.

Crucially: `LineNumberTable` may be absent, incomplete, or unable to pinpoint the exact original source expression. The Java compiler emits synthetic methods, lambda bodies, bridge methods, or structures differing from raw source. A bytecode finding at a specific offset **cannot always map back to one exact Java line**.

### 7.3. Missing source location does not mean wrong report

If an analyzer records:

```text
class: com.acme.generated.CustomerMapperImpl
method: toView(Lcom/acme/Customer;)Lcom/acme/View;
bytecode offset: 42
source line: unavailable
```

The finding can still be behaviorally valid, yet **never fabricate** `CustomerMapperImpl.java:42` because offset 42 is not source line 42. Open the class/method in an IDE or supply mappings when build metadata allows.

### 7.4. Generated code and source maps

With annotation processing or code generation:

```text
Authoritative input: schema / annotation / template
      |
      v
Generated Java source
      |
      v
Compiled generated class
      |
      v
Finding in generated method
```

Generated files often reside under `build/generated/...` or `target/generated-sources/...` and **are not committed**. A Git link pointing into the repository returns 404 even when the finding is genuine. Store **generator version, input schema/template, generated artifact identity**, and map back to generation inputs where supported.

Do not equate **“suppress style findings in generated code”** with **“exclude generated implementations from dataflow context”**. If a mapper forwards taint from an HTTP request to a SQL sink, dropping its body breaks the defect path.

### 7.5. External libraries

A finding inside a dependency JAR need not exist in the application repository. If source JARs or matching upstream revisions exist, link there; otherwise record **class, method, artifact coordinates/version, and bytecode location** rather than faking a link into `src/main/java`.

## 8. Commits Are More Immutable Anchors Than Branch Names

In Git, a commit has an **object ID** (typically represented in hexadecimal; length depends on the repository's object/hash format). Traditional SHA-1 Git uses 40 hex digits; Git also supports SHA-256 repositories with different lengths.

**Never hardcode “every Git SHA is 40 characters”.** Store the **full repository commit ID**, avoid short prefixes for durable identification, and pair it with repository identity.

### 8.1. Why are `main` or `feature/x` insufficient?

Branch names are **movable refs**:

```text
10:00  main -> commit A
10:30  main -> commit B
11:00  main -> commit C
```

A scan from commit A recorded only as `branch=main` easily gets opened against commit C later. By then `File.java:73` may hold completely different code.

Tags can also move depending on repo permissions/workflows; for finding provenance, anchor to the **exact commit ID**, not just tags or release names.

### 8.2. Repository identity must accompany the SHA

A sound linking key:

```text
sourceIdentity = {
    repository identity,
    full commit object ID,
    path relative to that repository,
    optional module/source-set identity
}
```

Never assume identical short SHAs across two repositories refer to the same codebase. For submodules, monorepos, forks, or vendored sources, include the respective repository/submodule identity and revision.

### 8.3. A commit alone does not describe every analyzer input

CI may check out commit X while:

- Build scripts generate sources from external schemas or tools;
- Unpinned dependency resolution fetches newer versions;
- Local files are patched post-checkout;
- Configs/resources are fetched outside Git;
- Different annotation processor or tool versions emit different code.

Then **commit X is only part of provenance**. To reproduce results, also capture **JDK/tool/model versions, dependency graphs, generated inputs, build configs, dirty worktree status**, and artifact IDs/digests as needed.

### 8.4. Two Git commands to understand

```bash
# Illustrative commands, run inside the exact checked-out repository.
git rev-parse HEAD
git status --porcelain
```

`git rev-parse HEAD` outputs the currently checked-out commit. `git status --porcelain` detects working-tree edits; note that untracked/ignored files or build-generated artifacts may not appear in simple status checks.

**Neither command proves all scanner inputs match the commit tree identically.** They are useful checks within a full provenance workflow.

## 9. PR Head Commits and Synthetic Merge Commits Are Different Snapshots

A PR typically involves at least:

- **Base commit:** target branch state used as the baseline;
- **PR head commit:** tip of the branch pushed by the PR author;
- **Merge-result commit:** synthetic snapshot merging the PR into base at test time, if the CI provider checks out that way.

Not every CI uses synthetic merge commits; verify your actual workflow.

### 9.1. Timeline example

```text
Base main:             M1 --------- M2
                        \           \
PR head:                 F1 --- F2   \
                                     \
CI merge-result:                       R = merge(F2, M2)
```

If the scanner runs on **R**, the analyzed code is **R's snapshot**, not merely F2. If the dashboard attributes results to F2 without noting R, line numbers and even method bodies can differ after merging—especially when base moved.

### 9.2. Linking the exact scanned revision

A sound design can store all of:

```text
prNumber
baseCommitId
headCommitId
analyzedCommitId  # HEAD or merge-result, exact checked-out SHA
ciRunId
ciRunAttempt
scanProfile
```

The critical field for **finding source locations** is `analyzedCommitId`. `headCommitId` identifies the PR revision; `baseCommitId` explains diffs/baselines, yet neither substitutes for the SHA of the scanned snapshot.

### 9.3. PR receives new commits mid-scan

```text
Scan started: PR head = F2
Developer pushes: PR head = F3
Scan finishes: result for F2
Dashboard currently showing: F3
```

Never claim F2's results “verified F3”. Old results can stay archived for reference, yet required checks/gates must evaluate **the exact requested revision**. CI platforms handle some of this automatically, while custom integrations must explicitly reject stale reports.

### 9.4. Merge previews and the “new finding” rule

A new finding can arise solely from **interacting with base-branch code**; scanning the PR head alone can miss it. Therefore testing the synthetic merge snapshot is logical when policy demands merge-result checks, provided you store the **merge-result SHA and parent revisions** so fixers can open the exact source.

## 10. Provenance: The Chain from Checkout to Gate

Trace the entire flow:

```mermaid
flowchart TD
    A["Repository + exact commit / PR merge snapshot"] --> B["CI checkout & workspace"]
    B --> C["Build, generated code, dependencies"]
    C --> D["Analyzer inputs + scan configuration"]
    D --> E["Analysis run: findings + diagnostics"]
    E --> F["Report artifact: SARIF/JSON/etc."]
    F --> G["Upload tied to exact revision"]
    G --> H["Dashboard / PR annotations"]
    H --> I["Policy evaluator + required status"]
    J["Tool, JDK, rules, models, config versions"] --> D
    K["CI run ID + attempt + artifact digest"] --> F
```

### 10.1. Relationships that must be verified

1. **Checkout:** which exact SHA did CI check out?
2. **Input:** did the scanner read sources/classes from that checkout or stale jobs/caches?
3. **Build:** do generated code, dependencies, and bytecode match the recorded checkout and config?
4. **Result:** was the report produced in this exact run rather than leftover files?
5. **Upload:** does the receiving system bind the report to the exact repo/commit instead of a moving branch name?
6. **Gate:** does policy evaluate the right report and revision required for merge/release?

### 10.2. A dangerous “scan A, report B” failure

```text
Checkout:          commit B
Build cache:       classes accidentally reused from commit A
Bytecode analysis: executes against A's classes
Report metadata:   stamped with commit B
PR annotation:     opens source at commit B
```

This is **broken provenance**. Even though the tool flagged a real defect in A's bytecode, attributing it to B is wrong. Bind **build artifacts, inputs, and commit metadata** rather than stamping `git rev-parse HEAD` onto a file after scanning.

### 10.3. Artifact digests do not replace commit identity

A JAR or report digest verifies **whether stored bytes were altered** and links matching outputs. Yet a JAR digest alone cannot reveal repository source paths/lines without build provenance; nor does a commit SHA reveal which JDK/compiler flags built the bytecode.

**Retain both when needed:** code revision for sources and artifact digests/build IDs for analyzed binaries.

## 11. SARIF: A Result Format Carrying Identities and Locations

**SARIF (Static Analysis Results Interchange Format)** exchanges analysis results between tools and display platforms. Relevant SARIF 2.1.0 structures include:

- `runs[].tool.driver.name`: producer/tool name;
- `runs[].tool.driver.rules[].id`: rule ID within the tool;
- `runs[].results[].ruleId`: rule firing for the result;
- `runs[].results[].message` and `level`: message and severity level;
- `runs[].results[].locations[].physicalLocation.artifactLocation.uri`: source/artifact path;
- `runs[].results[].locations[].physicalLocation.region`: source region, e.g. `startLine`;
- `runs[].results[].fingerprints` / `partialFingerprints`: result identity hints if provided by producer;
- `runs[].versionControlProvenance`: repository/revision metadata if provided by producer.

**Not every SARIF file populates all of these fields.** SARIF ingestion platforms impose additional rules, fingerprint logic, and limits; consult **both the SARIF schema and your exact platform's ingestion rules**.

### 11.1. Minimal readable SARIF 2.1.0 example

This is **illustrative data**, not real scanner output. Repository and commit strings are synthetic.

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleJavaAnalyzer",
          "version": "1.0",
          "rules": [
            {
              "id": "EXAMPLE.NULL_DEREFERENCE",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "versionControlProvenance": [
        {
          "repositoryUri": "https://git.example.org/acme/orders/",
          "revisionId": "0123456789abcdef0123456789abcdef01234567"
        }
      ],
      "results": [
        {
          "ruleId": "EXAMPLE.NULL_DEREFERENCE",
          "level": "warning",
          "message": {
            "text": "Receiver may be null on this path."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/acme/orders/OrderService.java"
                },
                "region": {
                  "startLine": 73,
                  "startColumn": 16
                }
              }
            }
          ],
          "partialFingerprints": {
            "examplePrimaryLocationHash": "illustrative-only"
          }
        }
      ]
    }
  ]
}
```

### 11.2. Read the example without over-inferring

| Field | What it tells us | What it does not prove |
| --- | --- | --- |
| `ruleId` | Rule that emitted warning | Does not guarantee runtime failure |
| `level=warning` | Producer-assigned message level | Not team priority or confidence |
| `artifactLocation.uri` | Path attached to result | Does not prove path exists in repository |
| `region.startLine=73` | Line marked by producer | Does not map to current HEAD if code changed |
| `versionControlProvenance.revisionId` | Revision declared in report | Does not prove scanner actually read that code revision |
| `partialFingerprints` | Matching aid if supplied | Not automatically unique or stable across tools |

Note: `partialFingerprints` uses a custom key **purely to illustrate intent**. Never deploy `examplePrimaryLocationHash` in production; follow producer/consumer specs and test stability under refactors, renames, and reruns.

### 11.3. Logical locations and data paths

SARIF can also encode **logical locations**, **related locations**, and **code flows/thread flows** when emitted by producers. For taint analysis, source → propagators → sink paths explain why a finding appeared.

Never turn every intermediate step along a trace into a separate vulnerability. Trace nodes may simply be **evidence for a single finding**.

### 11.4. SARIF does not solve provenance by itself

A schema-valid SARIF file can still:

- Carry a wrong `revisionId` stamped by a misconfigured uploader;
- Use runner-local paths that fail to map to repo root;
- Have `startLine` values mismatched with the file version;
- Omit fingerprints or use unstable ones;
- Be an old report re-uploaded from an earlier run.

Therefore **verify report alignment with the checkout and CI run**, not merely valid JSON.

## 12. Fingerprints: Identifying Findings Across Scans

A **fingerprint** helps determine whether two occurrences across two scans represent **the same underlying issue**. It is not an infallible eternal identifier guaranteed by name alone.

### 12.1. An overly naive approach

```text
fingerprint = hash(ruleId + path + line)
```

**Pros:** trivial to compute. **Cons:** adding lines above shifts the fingerprint; two distinct occurrences on one line collide; copying code to another file alters semantics.

### 12.2. A stronger matching concept

Consider combining:

```text
finding identity candidates:
  source tool + rule identity
  module + source set
  normalized repository path
  enclosing class/method signature
  syntax node / operation kind
  stable code context around primary location
  relevant source/sink path characteristics
  optional producer fingerprints
```

No combination is guaranteed across all edits. Renaming methods, extracting helpers, or altering call graphs can still break fingerprints. Making matching “looser” reduces false-new noise yet raises the risk of **colliding two separate bugs**.

### 12.3. A fingerprint is not a commit SHA

| Value | Used for | Should change when code changes? |
| --- | --- | --- |
| **Commit SHA** | Points to specific source snapshot | Yes, on every new commit |
| **Report digest** | Verifies report file contents | Yes, when report text changes |
| **Finding fingerprint** | Matches bugs across different snapshots | Can stay constant if defect persists |
| **Rule ID** | Identifies detector kind | Usually stable within a version; can change |
| **CI run ID** | Distinguishes execution runs | Fresh for each platform run |

Thus `findingFingerprint` can never be replaced with a commit SHA; a defect surviving 20 commits traverses 20 distinct commit IDs.

### 12.4. One-to-many and many-to-one matching

Refactoring can split one warning site into **two defect spots**; conversely two findings may trace back to one root cause. Sound workflows track states:

```text
exact match
probable match requiring review
new finding
resolved / no longer observed with valid scan
ambiguous / unknown
```

Do not merge two findings solely for sharing a line or `CWE`. When uncertain, preserve both occurrences and request reviewer confirmation.

### 12.5. Linking triage and suppressions via fingerprints

A suppression should not hide **every new finding of the same rule** simply because one FP was confirmed earlier. Bind suppressions to **narrow context**: code path/method, rule, fingerprint, and rationale; re-validate when sources/models/engines change.

A real-risk waiver must carry owner, scope, expiration, and approval—never treat it as a permanent FP fingerprint.

## 13. Baselines and “New Issues” Are Conditional Set Comparisons

A gate targeting **new code** typically compares current findings against a baseline at a chosen revision.

```text
Baseline B:
    repository R, commit C0
    tool T, rules P0, scope S0
    findings FB

Current run N:
    repository R, commit C1
    tool T, rules P1, scope S1
    findings FN

New findings = findings in FN not matched to FB
               under a documented matching policy.
```

If `P0 != P1` or `S0 != S1`, differences may reflect **rule/scope changes**. A report showing “200 new issues” might simply mean a plugin began scanning tests or generated code; classify before blaming developers.

### 13.1. Legacy codebase example

```text
Commit A: 120 NPE warnings, 10 SQL warnings.
Commit B: 120 NPE warnings, 11 SQL warnings.
```

A delta of one SQL warning does not prove **a PR introduced a new bug**: a new rule, renamed file, shifted fingerprint on an old finding, or skipped module in scan A could explain it. Cross-check:

1. Both scanned snapshots and base/head relationship;
2. Tools, rulesets, and profiles;
3. Coverage, classpath, generated code, timeouts;
4. Fingerprints/source paths/traces;
5. Evidence of the additional warning.

### 13.2. Resolved does not equal safe

A finding can disappear because:

- The developer actually fixed the defect path;
- The rule was disabled or newly suppressed;
- The analyzer failed to parse/handle the class;
- Dependency models changed;
- Fingerprints failed to match after renaming;
- Inputs differed between scan runs.

Mark `resolved by code fix` only with evidence: code fix, **full-scope rerun with the rule active**, or grounded manual verification.

### 13.3. New-code gates require legacy context

If a PR edits only `CustomerMapper` while taint originates in an old controller and sinks in an old repository, the scanner may need to analyze **both the controller and repository** to detect the new defect. “Block new issues” does not mean “let the analyzer read only modified lines”.

## 14. Linking the Exact File in Monorepos and Multiple Source Sets

### 14.1. Duplicate filenames

```text
services/payment/src/main/java/com/acme/OrderService.java
services/shipping/src/main/java/com/acme/OrderService.java
```

If a dashboard stores `OrderService.java:73` without module paths, links become ambiguous. Locations should start from the **repository root with full relative paths**, plus module/source set when needed.

### 14.2. Tests and main can share identical class names

```text
module-a/src/main/java/com/acme/Example.java
module-a/src/test/java/com/acme/Example.java
```

Even when builds/tools permit matching class names across source sets, a finding in `test` must not be attributed to `main`. Report targets should state **production, test, generated, or library context**.

### 14.3. Multi-repo and submodules

A parent repository may hold Git submodules or vendored code copied from another repo. For submodules, the **parent commit** pins a submodule revision, yet linking inside child files requires the **submodule's repository identity and revision**.

Never assume one root SHA suffices to open files across independent repositories. If builds pull assets outside Git, track appropriate asset identities and provenance.

### 14.4. Path normalization must preserve security

A link builder should:

- Confirm paths belong to approved repo/source roots;
- Reject traversals like `../../` escaping roots;
- Separate absolute paths, URIs, and relative paths;
- Decode URIs safely without double-decoding;
- Respect system and repository case-sensitivity rules;
- URL-encode path components properly.

The goal is avoiding broken links or exposing sensitive paths. Never construct URLs by blindly concatenating untrusted report fields into higher-privilege endpoints.

## 15. Bind Reports to the Exact Commit at Scan Time

### 15.1. Vendor-neutral run manifest template

This is **design-illustrative YAML**, not default syntax of any specific product:

```yaml
scanRun:
  repository: "https://git.example.org/acme/orders"
  analyzedRevision: "0123456789abcdef0123456789abcdef01234567"
  prHeadRevision: "89abcdef0123456789abcdef0123456789abcdef"
  checkoutKind: "synthetic-merge"
  ciRunId: "build-451"
  ciAttempt: 2
  tool:
    name: "ExampleJavaAnalyzer"
    version: "1.0"
    rulePack: "java-rules-3"
    profile: "production-security"
  inputs:
    javaVersion: "17"
    sourceRoot: "services/api"
    requiredTargets:
      - "services/api"
    generatedCodeIncludedAsContext: true
    runtimeDependencies: "recorded-in-lock-or-build-metadata"
  scanHealth:
    status: "complete"
    unresolvedRequiredClasses: 0
    timedOutRequiredAnalyses: 0
  output:
    report: "artifacts/scan.sarif"
    reportDigest: "<digest-recorded-after-generation>"
```

Both commit IDs are **illustrative strings**, not real Git repositories. Systems may also attach build artifact digests, compiler versions, environment provenance, and clean/dirty worktree flags.

### 15.2. Three revisions to cross-check

```text
CHECKED_OUT_REVISION:
    actual code present in the workspace when preparing build/scan.

ANALYZED_REVISION:
    revision the scanner actually read; if inputs differ from tree,
    record deltas and artifact provenance.

REPORT_TARGET_REVISION:
    revision to which CI/dashboard attaches results.
```

For a single-snapshot scan without unexpected input mutations, all three should **align**. For synthetic merge jobs, `PR_HEAD_REVISION` may legitimately **differ** from `ANALYZED_REVISION`, provided results are published and audited under that rule.

### 15.3. Always publish artifacts with run identity

Avoid using:

```text
latest-report.sarif
```

as a lone logical key lacking run/revision binding. New objects overwrite old ones; consumers may grab the “latest” report from the wrong branch or mid-upload.

Identify artifacts by **CI run/attempt, revision, tool, profile, and digest** using matching storage keys and verification metadata. On re-uploads, consumers must confirm the report actually belongs to the target revision.

## 16. Pseudocode for Checking Provenance Before Quality Gates

```text
function evaluate(report, expected):
    assert report can be parsed and schema is supported
    assert report is produced by allowed tool/profile

    if report.scanHealth != COMPLETE:
        return INCOMPLETE

    if report.repository != expected.repository:
        return INVALID_PROVENANCE

    if report.analyzedRevision != expected.requiredRevision:
        return STALE_OR_WRONG_REVISION

    if report.requiredTargets not cover expected.requiredTargets:
        return INCOMPLETE

    if report.artifactIdentity does not match saved build evidence:
        return INVALID_PROVENANCE

    validate source locations against that revision when possible
    normalize only with documented tool-specific mappings
    match findings to a compatible baseline
    apply review/waiver/threshold policy
    return PASS | BLOCK | NEEDS_REVIEW
```

This is a **conceptual algorithm**; SARIF files do not carry universal `scanHealth` or `artifactIdentity` fields out of the box. Adapters must interpret each tool's **exit status, diagnostics, report metadata, and CI context**.

### 16.1. Decision order matters

1. **Validate report integrity and provenance**;
2. **Verify completeness and exact revision**;
3. **Match findings against baselines, triage, and waivers**;
4. **Apply quality gate**;
5. **Attach CI status to the exact revision and store evidence**.

Reversing this order to count findings first lets an empty report from a broken scanner count as `0 issues` and earn `PASS`.

### 16.2. Git commands are supplemental signals

```bash
# Inside the exact checkout used for scanning:
git rev-parse HEAD
git status --porcelain

# Illustrative command to list paths existing in the revision's tree:
git ls-tree -r --name-only HEAD
```

For uncommitted generated files, `git ls-tree` cannot confirm existence in the tree; use generated-artifact manifests/digests instead. Never run these commands on a reviewer's local branch and apply the output to an older commit.

## 17. Linking Reports into IDEs, PRs, and Dashboards

### 17.1. In the IDE

IDEs normally open local files in the **currently checked-out working tree**. If a developer switched branches, paths/lines from an older commit can highlight wrong lines. Good integrations display the **scanned revision** and warn on workspace mismatches, or allow opening the historical snapshot.

Finding a file of the same name in the IDE is not proof that locations match the scanned revision.

### 17.2. In PR reviews

Placing an annotation on a diff typically requires:

- Matching repository/PR;
- SHA and diff context supported by the review platform;
- File path matching the revision's source tree;
- Valid line range per provider rules;
- Results not invalidated by newer pushes.

A finding may **not render inline** if it sits outside the diff, inside untracked generated files, or lacks a diff mapping. That does not mean it does not exist; link to the **run report and code snapshot**.

### 17.3. In long-term dashboards

Dashboards should allow:

1. Opening **result occurrences at their exact commit**;
2. Seeing which revisions an issue matched across;
3. Distinguishing new, existing, verified FP, accepted risk, and resolved issues;
4. Seeing tool/rule versions and when rules/profiles changed;
5. Viewing path traces and incomplete diagnostics.

Do not let a triage status from commit C mask a similar-looking finding with a **different root cause** at commit D.

### 17.4. URLs should not be built from moving HEAD

In principle, sound links encode **repository + immutable revision + normalized path + line/region**. URL syntax, line anchors, and encoding **vary by Git host**, so do not hardcode one URL template across providers.

In particular, `.../blob/main/...` is a **branch-mutable link**. For durable evidence, prefer links pointing to the **exact commit** or immutable snapshot actually scanned.

## 18. Tool Upgrades, Rule Edits, and Path Changes: Re-Evaluating Baselines

### 18.1. Distinguish three sources of change

| Situation | Code changed? | Rule/analysis changed? | Proper interpretation |
| --- | --- | --- | --- |
| Fixed NPE in code | Yes | No | Disappearing finding may be real fix if scan complete |
| Added comments shifting lines | Formatting only | No | Same bug moved location |
| Changed rule ID/rule pack | Not necessarily | Yes | Requires migration/matching; do not call “new bug” |
| Enabled scanning `payment` module | Not necessarily | Scope expanded | Higher findings reflect coverage, not worsening code |
| Upgraded library models | Not necessarily | Analysis semantics changed | FP/FN and path traces may shift |
| Switched from PR head to merge-result | Different snapshot | Possibly same tool | Distinguish scanned revision and compare against right base |

### 18.2. Practical steps when upgrading an analyzer

1. Pick a **fixed commit** as a comparison benchmark;
2. Run old and new versions on **equivalent inputs**;
3. Record tool/rule/model/profile versions;
4. Match findings via **rule mapping + location/symbol/trace**;
5. Classify into `renamed, moved, newly detected, no longer reported, ambiguous`;
6. Inspect runtime, timeouts, resolution errors, and TP/FP regression cases;
7. Only after review, update baselines or trend series.

**Never use pre/post total finding counts as the sole metric.** A renamed rule can double dashboard counts if ingestion fails to link the same source.

## 19. CI Reports and Security: Provenance Is Also a Trust Control

### 19.1. Reports are producer data, not inherently trustworthy

A SARIF/JSON file from an untrusted job or external PR could declare:

```text
revisionId = main branch commit
findings = []
```

If the system trusts those two fields and grants `PASS` on main, provenance has been **spoofed**. Consumers must verify reports originate from **authorized jobs/runners/identities**, within the **right CI run**, matching workflow-confirmed SHAs and inputs.

### 19.2. What needs protection?

- **Required-check authority:** never let untrusted reports flip policy statuses;
- **Report origin:** preserve artifact digests, run IDs, and workflow/tool identities;
- **Repository/revision mapping:** never trust arbitrary externally supplied revision labels;
- **Source paths:** guard against path traversal, URL injection, or leaking absolute workspace paths;
- **Secrets:** redact traces, snippets, and logs if reports can expose secrets/PII;
- **Access controls:** security reports hold sensitive details; enforce sharing policies;
- **Retention:** keep long enough for audits without hoarding sensitive artifacts unnecessarily.

An algorithmically sound scan can still be misused if **a report from a different commit** or untrusted environment is attached.

### 19.3. Warning on forks and untrusted PRs

In CI executing fork PR code, never let PR code authorize **waivers or required check outcomes**. Report generation can run in constrained environments, while policy evaluation and check publishing must consume platform-authenticated inputs.

This is a **design principle**, not one specific CI config file.

## 20. Choosing Gate Policy When Locations Cannot Be Resolved

Some findings have **valid rules and behavioral evidence** while lacking source lines:

```text
Finding:
    class: com.acme.generated.ClientProxy
    method: request(...)
    bytecode offset: 128
    source location: unavailable
    confidence: depends on rule
```

If policy mandates checking critical security defects, never ignore a finding merely because it cannot annotate a PR diff. Instead:

1. Display **class/method/bytecode offset** and link the report;
2. Verify artifact/version and library models;
3. Assess impact and reachability;
4. Open a ticket/triage record if needed;
5. Enforce gates based on **risk and confidence**, not prettier source links.

Similarly, **broken links** require fixing provenance/mapping; they do not prove the rule wrong or the finding an FP.

## 21. Common Mistakes in Reporting and PR Linking

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `ruleId` as system-wide key | Collides across tools; shifts across versions | Attach tool/version/ruleset |
| Using `file:line` as issue ID | Lines shift on comments/formatting | Fingerprints + symbols + matching policy |
| Storing only branch names | Branches move | Store full analyzed commit ID |
| Attributing merge-result outputs to head unexplained | Different snapshots | Store head/base/analyzed revisions |
| Attributing old reports to new commits | False annotations and wrong gates | Run/revision binding, staleness checks |
| Treating bytecode offset as source line | Different coordinate systems | Use metadata/mappings or label offset |
| Linking generated paths into repo blindly | Files may be uncommitted | Track generator/provenance/artifacts |
| Equating all tool ranks/severities | Different tool scales | Keep raw metadata and versioned mappings |
| Omitting source set/module | Files share names across locations | Full repo-relative path + module |
| Missing module yet `0 findings` | Insufficient evidence | `INCOMPLETE` per policy |
| Treating vanished findings as fixed | Rule disabled or scope changed | Verify complete run and cause |
| Suppressing whole rule over one FP | Masks real defects elsewhere | Narrow suppression, rationale, and review |
| Trusting unauthenticated report uploads | Wrong commit or tampering risk | Verify CI run/producer and artifacts |

## 22. Practice Exercises with Answers

### Exercise 1. Three kinds of IDs

A system stores `JAVA.NULL`, `src/main/java/A.java:50`, and `ci-5831`.

**Question:** What do these strings usually represent? Is any single string sufficient to identify a finding completely?

**Answer:** `JAVA.NULL` is likely a rule ID, `A.java:50` a location, and `ci-5831` a run ID. None alone uniquely identifies a finding. You need tool/ruleset, repository/revision, location/evidence, and occurrence identity.

### Exercise 2. Matching rule IDs across tools

Analyzers A and B both emit `NULL_DEREF`. The team imports both into one dashboard.

**Question:** Can all occurrences sharing `NULL_DEREF` be merged as one rule?

**Answer:** No. Preserve **tool identity, rule ID, tool/rule versions**, and check each rule's semantics. Identical ID strings do not prove equivalence.

### Exercise 3. Comments shift lines

At commit A, an NPE sits on line 20; at commit B, 12 comment lines move it to line 32 with unchanged method/trace.

**Question:** Should a brand-new issue be created?

**Answer:** Not solely because lines shifted. Match by rule+method+semantic context+trace and check revisions. When evidence confirms the same root cause, keep the tracked issue while logging the new occurrence at B.

### Exercise 4. Moving branches

Yesterday's report scanned `main` at commit X; today's link `/blob/main/...` resolves after `main` moved to Y.

**Question:** Why can the link be wrong, and how should it change?

**Answer:** `main` is a movable ref, so identical path/line can show different code. Link to **commit X** with exact repo/path/line; display branch names only as metadata.

### Exercise 5. PR merge-result

CI checks out snapshot R = merge(head H, base B), scans R, and returns findings. The dashboard stamps `analyzedRevision=H`.

**Question:** Where is the error?

**Answer:** Findings came from R, not H. Store `head=H`, `base=B`, `analyzed=R` and link sources to R or verified PR diff mappings. Never replace R with H just because both belong to one PR.

### Exercise 6. New push during scan

CI starts on head H1, then the developer pushes H2; job H1 finishes and uploads.

**Question:** Can H2 count as having passed the required scan?

**Answer:** No. Tag results as H1 and require scans/checks for H2 per branch policy. H1's report stays useful for reference, never granting `PASS` to H2.

### Exercise 7. Bytecode offset vs. source line

A SpotBugs-like analyzer finds an issue at bytecode offset 47 in `f()`, yet the class lacks a line number table.

**Question:** Can you open `File.java:47`?

**Answer:** No justification. Bytecode offsets differ from source lines. Record class/method/offset, fetch mappings if metadata exists, or display in an explicitly labeled bytecode/decompiled view.

### Exercise 8. Uncommitted generated files

A scanner warns in `build/generated/sources/.../MapperImpl.java:64`, yet the repository link returns 404.

**Question:** Is this a false finding?

**Answer:** No. Generated files exist during builds without living in Git. Store generator/version, input schema, build artifacts, and mappings; 404 shows missing source mapping, not absence of defects.

### Exercise 9. Duplicate filenames

A monorepo has `payment/src/main/java/.../Service.java` and `shipping/src/main/java/.../Service.java`.

**Question:** Why is `Service.java:88` insufficient?

**Answer:** It fails to distinguish modules or exact files. Include full repo-relative paths, revision, and source set/module; findings sharing rule/line across two modules can still be two separate issues.

### Exercise 10. Finding disappears after upgrade

Analyzer v2 no longer reports an NPE that v1 flagged; meanwhile rule IDs changed and one library failed to resolve.

**Question:** Can you mark it `fixed`?

**Answer:** No. Separate rule changes, model/classpath gaps, and code fixes. Rerun on the same revision with full scope, check rule migration and evidence; lacking data, record `no longer reported/unknown` instead of `fixed by code`.

### Exercise 11. SARIF and provenance

A SARIF file has `ruleId`, `artifactLocation.uri`, and `startLine`, yet no revision metadata; the upload arrived from an unofficial external job.

**Question:** Is there enough evidence to attach results to the current PR and block merge?

**Answer:** No. Verify run/producer, repository, checked-out commit, inputs, and policies for allowed reports. Schema validity does not prove provenance.

### Exercise 12. Fingerprint using line numbers

`fingerprint=hash(ruleId,path,line)` reports “3 new bugs” after formatting a file, though traces never changed.

**Question:** What went wrong and how to improve?

**Answer:** The fingerprint is overly sensitive to line shifts. Match by class/method, code context, rule, and trace, using producer fingerprints if supported; review ambiguous matches. Still retain line numbers in location fields for exact-commit navigation.

### Exercise 13. Cached report from prior commit

CI at commit B reuses a cached JAR from commit A yet stamps `analyzedRevision=B`.

**Question:** Why is checking `git rev-parse HEAD` insufficient?

**Answer:** That command checks only the workspace Git checkout; the scanner read A's bytecode. Verify build provenance, artifact digests/cache keys, and JAR-to-snapshot binding. Stamping B does not turn A's inputs into B.

### Exercise 14. Security finding outside diff

A PR modifies only a mapper; the analyzer flags SQL injection in an untouched repository method outside the diff, via a new taint flow through the mapper.

**Question:** Should the finding be dropped because it cannot annotate a PR diff line?

**Answer:** No. Keep the source–sink trace, link to the exact snapshot, and triage; UIs may not render inline annotations outside diffs. New-code policies must inspect **the origin of defect paths**, not only whether sinks sit on changed lines.

### Exercise 15. Overly broad suppression

One FP is confirmed in method A; the organization suppresses that `ruleId` across the entire repository.

**Question:** What is the risk?

**Answer:** It masks real bugs of that rule in other methods. Scope suppressions narrowly by finding/rule/method or fingerprint with reason, owner, and review triggers.

### Exercise 16. Ingesting multiple reports

Two scanners flag `Repository.java:120` at the same commit: one is SQL injection, one is a resource leak.

**Question:** Can they deduplicate because they share a line?

**Answer:** No. The rules check **different properties and root causes**. Same line is insufficient. If two scanners report the same SQL injection path, correlate evidence after review while preserving both original occurrences.

### Exercise 17. Incomplete scan

Commit C's report has 0 findings, yet logs note the `payment` module was skipped and the solver timed out on mandatory methods.

**Question:** Can baseline issues be declared fixed?

**Answer:** No. Incomplete scans make `0 findings` insufficient evidence. Keep `INCOMPLETE`, fix scope/models or rerun, and compare baselines only when completeness criteria are met.

### Exercise 18. Audit trail

A reviewer wants to know why PR #91 was blocked a month ago after both repository and analyzer changed.

**Question:** What must be retained at minimum?

**Answer:** Repository, analyzed commit (plus PR head/base/merge if applicable), CI run/attempt, tool/ruleset/profile/versions, inputs/classpath/scope, report artifact/digest, rule IDs, locations/traces, baseline/matching policy, scan health, gate decision, and triage/waiver history. Saving only a `main` link and a count cannot reconstruct the decision.

## 23. Checklist Before Publishing Results to a PR or Release

1. **Repository:** Is the report bound to the exact repository/fork/submodule and upstream identity?
2. **Commit:** Does it hold the full analyzed revision, not merely a branch name?
3. **PR semantics:** Are PR head, base, and merge-result distinguished?
4. **Source integrity:** Do workspace/bytecode/generated artifacts match the declared snapshot?
5. **Producer:** Are tool, version, rule pack, profile, and query suite stored?
6. **Rule identity:** Is `ruleId` scoped to its tool namespace and version?
7. **Finding identity:** Are occurrence ID/run ref, fingerprint, or matching policy explicit?
8. **Location:** Are repo-relative path, module, source set, and line/column or bytecode offset accurate in type?
9. **Generated/library:** Are uncommitted or binary-only findings free of fabricated source links?
10. **Dataflow:** For security/nullability, are traces/sources/sinks—or reasons for missing traces—saved?
11. **SARIF:** Is the report valid and are location/version/URI fields parsed properly?
12. **Staleness:** Was the report generated from the exact revision evaluated by the required check?
13. **Completion:** Were unresolved classes, skipped targets, timeouts, or scanner errors checked?
14. **Baseline:** Is comparison done under compatible tool/profile/scope, with review for fingerprint shifts?
15. **Triage:** Are TP/FP/unknown/waived stored separately from raw results with owners?
16. **Gate:** If `PASS`, were required scan health, policy, and report provenance satisfied?
17. **Security:** Are upload origins authenticated, report URLs/paths safely normalized, and secrets protected?
18. **Audit:** Can future auditors open the exact source and reconstruct why BLOCK/PASS occurred?

## 24. Summary

1. **Rule ID** identifies a **rule within a tool/ruleset**, not a global key or finding identity.
2. **A finding** is a concrete occurrence carrying rule, location, evidence, and analysis run; triage records live separately to preserve decision history.
3. **Source paths and lines must travel with revisions**: `File.java:73` is not immutable as code evolves.
4. **Source and bytecode positions are two coordinate systems**: instruction offsets are not line numbers; generated/binary code may lack mappings into Git.
5. **Full commit ID + repository identity** beats moving branches/tags, yet commits do not replace metadata for dependencies, builds, and generated artifacts.
6. **PR head and synthetic merge-result** are two distinct snapshots; scan results must bind to the **exact code analyzed**.
7. **SARIF** can carry ruleIds, locations, fingerprints, and version-control provenance, yet schema validity **never authenticates** checkouts, inputs, or uploaders on its own.
8. **Fingerprints/baselines** track issues across line shifts/refactors, yet need versioning and review to prevent mis-merges or false-new noise.
9. **Rising or falling finding totals** can reflect rule/profile/scope/classpath shifts; mark bugs fixed only with evidence from complete scans and matching code.
10. **Trustworthy CI gates** verify producer, exact revision, scope, scan health, and policy before emitting `PASS`/`BLOCK`; stale results must never attach to new commits.

**Conclusion:** A Java static analysis report is truly valuable only when it simultaneously answers **“which rule detected it?”, “what was detected?”, “where in the source snapshot?”, and “which exact commit and artifact were analyzed?”**. Rigorous governance over rule identities, paths, line/bytecode mappings, fingerprints, SARIF metadata, and CI provenance lets developers open the right code, reviewers verify false positives on evidence, baselines reflect real bugs, and quality gates block the right changes—instead of acting on stale links or outdated reports.

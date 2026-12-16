# Text, XML, HTML, JSON Formats and Tool Support Capabilities

In the **Reports and CI** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, Java static analysis results must be **presented, stored, compared, and passed to other systems**. A warning regarding `NullPointerException`, a resource leak, or untrusted data reaching a SQL sink may be printed as terminal text, written as XML, exported to HTML for human reading, or fed as JSON for automated CI processing.

Key point: **file format does not equal data schema or analysis quality**. Two tools exporting XML do not guarantee one parser can read both. Two tools exporting JSON may use different field names, severity levels, and location conventions. A polished HTML report does not make a data-flow path feasible, and a missing report file does not mean the software has no defects.

This lesson explains how to choose formats by **purpose and consumer**, evaluate reporting capabilities of common Java tools, design a finding normalizer across IDEs/builds/CI, and verify false positives, baselines, suppressions, paths, encodings, and completeness. Example tool outputs are marked **illustrative**; specific flags and features must be verified against the **exact tool and plugin version in use**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **console diagnostics**, **report files**, **exit status**, and **quality-gate decisions**.
2. Compare pros/cons of **plain text, XML, HTML, JSON** for human readers and machine processing.
3. Describe a finding including rule ID, message, severity, location, trace, fingerprint, and run metadata.
4. Explain why two XML/JSON reports still need an **adapter/schema validation** before merging.
5. Recognize **SARIF** as a standardized JSON format for static analysis results, distinct from custom JSON.
6. Assess reporting support across **javac, Checkstyle, PMD, SpotBugs, and Error Prone** without assuming identical CLI flags.
7. Build a pipeline to collect and normalize findings, compare against baselines, handle suppressions, and enforce quality gates.
8. Avoid false conclusions when reports are missing, scanners time out, artifacts go unanalyzed, or source locations differ from bytecode.
9. Understand security risks when parsing XML and rendering HTML from untrusted content.
10. Practice with a Java 11 example emitting the same finding across multiple formats and design format test cases.

## 2. One Analysis Run Produces Multiple Outputs

| Output | Purpose | Do not infer |
|---|---|---|
| **Console text** | Developer reads immediately in terminal, IDE, or CI logs | Text has enough schema for machine parsing |
| **XML/JSON report** | Systems parse, store, and compute statistics | Valid file means scan completed |
| **HTML report** | Humans inspect tables, links, and warning details | HTML is a good data source for gating |
| **Process exit code** | Pipeline learns tool success/failure per convention | Exit code 0 means 0 findings |
| **Quality gate PASS/FAIL** | Policy permitting or blocking a change | PASS means code is completely safe |
| **Trace/proof artifact** | Supports verifying a defect path or property | An abstract trace is already a runtime exploit |

For instance, a scanner may find 12 warnings and emit XML cleanly yet exit non-zero due to a configured fail-on-violation policy. Another tool may emit warnings and exit 0 so the build continues. This depends on **tool and flags**, with no universal rule.

### 2.1. A data path to report

~~~text
Source: HttpServletRequest.getParameter("name")
  -> Controller.handle(name)
  -> Service.search(raw)
  -> SQL concatenation
Sink: Statement.executeQuery(sql)
~~~

A useful report should state what rule is being checked, where the source and sensitive sink sit, what propagation steps occur, whether the path has been verified feasible, and what analysis limits remain. **Text/XML/HTML/JSON does not itself determine the precision of CFG, call graph, or data-flow edges.**

## 3. Finding Model Before Choosing a Format

An illustrative logical finding:

~~~text
Tool: ExampleAnalyzer
Version: 1.x
Rule: JAVA_NULL_DEREF
Severity: WARNING
Message: Possible null dereference
Location: src/main/java/com/demo/OrderService.java
Line: 42
Column: 18
Symbol: com.demo.OrderService.process
Confidence: POTENTIAL
Fingerprint: tool-specific-fingerprint
Trace: optional
Triage state: OPEN (if managed)
~~~

Common fields:

- **Tool and version:** identifies the ruleset and output producer.
- **Rule ID:** rule identity, distinct from free-form message text.
- **Message:** explains the issue at the specific location.
- **Severity/priority:** level assigned by tool or organization.
- **Confidence:** when present, indicates certainty, not necessarily severity.
- **Location:** file, line/column, class/method, or bytecode offset.
- **Related locations/code flows:** source, sink, and propagation chain locations.
- **Fingerprint:** data identifying a finding across runs, with tool-dependent stability.
- **State:** false positive, open, accepted, suppressed, baseline-matched; may be managed by a platform rather than emitted by the scanner.

**Not every tool supplies every field.** A compiler warning may carry only `file:line:message`; a security analyzer may include multiple code-flow locations and source/sink labels.

### 3.1. Scan-level metadata

A trustworthy CI report also needs:

~~~text
Scan ID and source commit
Tool and rule configuration versions
Input type: Java source, AST, class files or JAR
JDK version and target bytecode version
Modules and source sets scanned
Excluded and suppressed scopes
Artifact version / digest when available
Execution status: complete, incomplete, failed, skipped
Baseline reference and policy thresholds
~~~

Without this data, two scans can look “identical” when one checked only module `web` and the other checked both `web` and `persistence`.

## 4. Plain Text: Prioritizing Fast Human Feedback

A hypothetical text report:

~~~text
src/main/java/com/demo/OrderService.java:42:18
  WARNING JAVA_NULL_DEREF: Possible null dereference

src/main/java/com/demo/AccountRepository.java:31:13
  ERROR POSSIBLE_SQL_INJECTION: User input reaches SQL text
~~~

Pros:

- Easy to read in terminals, pull requests, and CI consoles.
- Suits local errors or short reports.
- Requires no external renderer.
- Friendly to compiler diagnostics and immediate feedback.

Cons:

- No universal standard for delimiters, multiline messages, or severity fields.
- Regex parsers easily misparse Windows paths like `C:\work\src\Order.java` containing colons.
- ANSI color codes, interleaved logs, or truncation break parsing.
- Difficult to represent multi-location, multiple traces, and method summaries cleanly.
- Plain text alone is insufficient for baseline matching via finding fingerprints.

**When text is the only output**, use an adapter built against the tool's documented format, handling version shifts and parse errors. Never use an ad-hoc regex as a trusted source for security quality gates.

## 5. XML: Hierarchical Structure and Tool-Specific Schemas

Example XML emitted by a hypothetical analyzer:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<analysis tool="ExampleAnalyzer">
  <finding rule="JAVA_NULL_DEREF" severity="warning">
    <location file="src/main/java/com/demo/OrderService.java"
              line="42" column="18"/>
    <message>Possible null dereference</message>
  </finding>
</analysis>
~~~

Pros:

- Hierarchical representation of results, files, and locations.
- Standard XML parsers exist; XSD can validate when a schema exists.
- Supports XSLT transformations with matching stylesheets.
- Many Java tools and build-ecosystem plugins support one or more XML report styles.

Limits:

- **Checkstyle XML is not the same as PMD/SpotBugs/JUnit XML.**
- Namespaces, attributes, and element names differ.
- A well-formed file does not guarantee valid schema compliance.
- Proper escaping is required for `&`, `<`, and quotes in attributes.
- XML from external sources requires defenses against XXE, entity expansion, and parser security issues.

### 5.1. XML is syntax, not a semantic contract

An illustrative Checkstyle-like XML sample:

~~~xml
<checkstyle version="example">
  <file name="src/main/java/com/demo/OrderService.java">
    <error line="42" column="18"
           severity="warning"
           message="Example rule violation"
           source="example.MyCheck"/>
  </file>
</checkstyle>
~~~

Meanwhile JUnit-style XML typically contains `testsuite`, `testcase`, and `failure` to represent **test execution results**, not generic static analyzer findings.

Never rename a static analysis XML file to `junit.xml` and assume CI understands its semantics properly. If CI only ingests JUnit reports, a converter must map deliberately while disclosing that these are **findings presented as test results**, not unit tests that ran.

### 5.2. Converting XML to JSON does not recover dropped data

If XML contains only rule, line, and message without a source-to-sink trace, converting formats to JSON cannot synthesize an accurate trace. **Format conversion is not re-analyzing the program.**

## 6. HTML: Reports for Review, Not a Default Parser Target

A condensed HTML report:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Static Analysis Report</title>
</head>
<body>
  <h1>Static Analysis Report</h1>
  <table>
    <thead>
      <tr><th>Rule</th><th>Location</th><th>Message</th></tr>
    </thead>
    <tbody>
      <tr>
        <td>JAVA_NULL_DEREF</td>
        <td>OrderService.java:42</td>
        <td>Possible null dereference</td>
      </tr>
    </tbody>
  </table>
</body>
</html>
~~~

Pros:

- Groups findings by rule, severity, file, and module.
- Easy to view in browsers and attach as build artifacts.
- Can include source navigation, tables, charts, and rule doc links.
- Spares reviewers from reading raw XML/JSON.

Cons:

- DOM/CSS and HTML structure change across templates/plugins.
- Scraping HTML to drive CI gates is brittle and loses metadata.
- HTML may merely be a **renderer of XML/JSON**, not the primary output.
- Inserting unescaped messages or paths from code into HTML can introduce **HTML/script injection** in the report viewer.
- A blank page from a broken renderer does not prove zero findings.

### 6.1. Escaping and untrusted content

Suppose a scanner message includes a source snippet:

~~~text
Unexpected token: <script>alert("x")</script>
~~~

If the HTML generator inserts this string directly into a text node, browsers can interpret it as markup. Escape data for the specific context: HTML text, attribute, URL, JavaScript, or CSS. When rendering untrusted reports, prefer viewers with protective policies and restricted active content.

## 7. JSON: Convenient for Machine Integration

Example JSON **not tied to any specific tool standard**:

~~~json
{
  "tool": "ExampleAnalyzer",
  "version": "1.x",
  "findings": [
    {
      "ruleId": "JAVA_NULL_DEREF",
      "level": "warning",
      "message": "Possible null dereference",
      "location": {
        "uri": "src/main/java/com/demo/OrderService.java",
        "line": 42,
        "column": 18
      }
    }
  ]
}
~~~

Pros:

- Native object, array, number, boolean, and null types.
- Easy to parse in Java, Python, JavaScript, and service pipelines.
- Well-suited for REST APIs, dashboards, or finding stores.
- Convenient for machine filtering and baseline matching when schema is explicit.

Limits:

- **There is no implicit universal findings schema across all JSON.**
- Tool A may use `results`, tool B `issues`, tool C `runs[].results`.
- Severity may be a string, integer, or tool-specific enum.
- Line numbers may be absent for bytecode-based tools.
- Never slice JSON strings with regex for reliable parsing.
- Escaping of quotes, backslashes, and control characters must be exact.

### 7.1. JSON and NDJSON are not the same

A standard JSON file may hold **one object** with a `findings` array. NDJSON/JSON Lines typically writes **one JSON value per line** for streaming, yet multiple standalone lines together do not form a single valid JSON document. Tools must genuinely support the chosen format; never treat a `.json` file as NDJSON automatically.

### 7.2. UTF-8 and null values

Vietnamese messages must be written/read consistently as UTF-8. In JSON, `null` is a distinct value, different from the string `"null"`; the number `42` differs from the string `"42"`. An adapter must check types rather than coercing every field to text and hoping consumers understand.

## 8. SARIF: Schema-Defined JSON for Static Analysis

**SARIF (Static Analysis Results Interchange Format)** is a JSON-based interchange standard for static analysis results. SARIF 2.1.0 is commonly used in source-integration systems, though you must verify **which version/subset producers and consumers actually support**.

Condensed, academic SARIF example:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "rules": [
            {
              "id": "JAVA_NULL_DEREF",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA_NULL_DEREF",
          "level": "warning",
          "message": {"text": "Possible null dereference"},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/demo/OrderService.java"
                },
                "region": {
                  "startLine": 42,
                  "startColumn": 18
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

SARIF defines structures for tool metadata, rules, results, locations, and—when supplied by the producer—code flows, fixes, fingerprints, or suppressions. **It does not prove a finding is true**, nor does it guarantee every platform displays all fields.

| Aspect | Generic JSON | SARIF |
|---|---|---|
| Schema | Custom-defined | Versioned standard |
| Rules and tool metadata | Tool-dependent | Defined structure |
| Code flows | Must design yourself | Standard schema representation |
| Interoperability | Needs adapters between schemas | Better when both sides conform |
| Proof of correctness | No | Also no |
| Platform support | Integration-dependent | Must still check importer subset |

Merely renaming a file extension to `.sarif` does not turn arbitrary JSON into valid SARIF.
## 9. Format Selection Matrix by Goal

| Need | Usually reasonable format | Rationale and conditions |
|---|---|---|
| Immediate error reading while editing | Text or IDE diagnostics | Fast feedback, easy to read |
| Save report for manual reading | HTML | Links, rule grouping, good presentation |
| Existing CI expects one XML schema | XML matching consumer schema | Do not merely rename files |
| Send findings via REST API | JSON with agreed schema | Easy to validate fields, types, versions |
| Import into SARIF-capable platform | Supported SARIF version | Standardized finding structure |
| Multi-tool dashboard | XML/JSON/SARIF + adapters | Normalize before aggregating |
| Baseline comparison | JSON/SARIF/structured report with identity | Needs stable rule ID, location, fingerprint |
| Preserve source-to-sink evidence | Structured format supporting multi-location/flow | Avoid losing steps on export |
| Send logs as only evidence | Text + execution metadata | Poor primary source when structured output exists |
| Investigate bytecode bug with offset only | Structured report with class/method/bytecode location | Do not fabricate source lines |
| Email/team summary | Text or HTML generated from normalized findings | Keep original reports intact |
| Compliance/audit | Raw reports + normalized data + scan metadata | Needs tool/scope/status traceability |

**There is no fixed quality ranking like HTML > XML > text.** A detailed HTML report helps human reviewers more than sparse JSON, while schema-defined JSON is far better for machines. Choose by **consumer, properties, detail level, and actual reporter support**.

## 10. Which Formats Do Java Tools Support?

The relevant tools differ in architecture: compiler, AST linter, bytecode static bug finder, or compiler-integrated analyzer. Therefore **reporting capability cannot be inferred from tool name alone**.

The table below describes **common output directions**, without promising every cell is a direct built-in feature across all versions:

| Tool / integration family | Typical analysis input | Reporting channels to check | Cautions |
|---|---|---|---|
| **javac / `-Xlint`** | Java source and compiler semantic phases | Diagnostic text/stdout-stderr or compiler APIs | No built-in native XML/HTML/JSON/SARIF CLI exporter |
| **Checkstyle** | Java source, structure/code conventions | Plain/XML reporters; extra options depend on version and wrappers | HTML may come from build plugins or XML transforms |
| **PMD** | Source-based rule analysis; capability varies by language/version | Text/XML/HTML/JSON and other renderers per version | Verify exact renderer names and schema for your PMD version |
| **SpotBugs** | Java bytecode/class hierarchy | Text/console, XML, HTML, and build integrations; other formats depend on plugin/version | Needs class files/JARs; reporters not identical across core CLI and plugins |
| **Error Prone** | `javac` AST, types, and compiler integration | Compiler diagnostics, build/IDE integrations | If JSON/XML/SARIF is needed, check integrated export/conversion solutions |
| **Aggregation platforms** | Results from multiple scanners | Web UI, API, structured reports per product | UI does not guarantee native exports share the same schema |
| **Security/taint analyzers** | Source, bytecode, or hybrid | Text/XML/JSON/SARIF per product | Do not assume traces, fingerprints, and suppressions all export fully |

A tool may support HTML via its **Gradle/Maven plugin** even when the core CLI lacks that HTML flag. Conversely, a plugin may support only XML while the CLI engine offers additional formats.

### 10.1. Verification workflow instead of guessing flags

1. Record exact **tool name, version, and plugin version**.
2. Distinguish **engine**, **CLI wrapper**, **Maven/Gradle plugin**, and **dashboard**.
3. Read reporter/output docs for that exact version; check `--help` if permitted.
4. Inspect the actual outputs created in a local/CI run.
5. Open a sample finding and check rule ID, location, message, trace, and encoding.
6. Check whether the reporter writes a file on **0 findings**.
7. Check exit behavior on violations, parse failures, compilation failures, or timeouts.
8. Only then map into the CI consumer.

The lesson is never to assume one universal `--format json` flag across tools because **commands and formatter names are not uniform**.

## 11. `javac` and Compiler Diagnostics

`javac` performs Java semantic checks and offers warning categories via `-Xlint`. Example:

~~~java
import java.util.ArrayList;
import java.util.List;

final class RawTypeDemo {
    static List rawList() {
        List values = new ArrayList();
        values.add("value");
        return values;
    }
}
~~~

An illustrative command valid on JDKs supporting these options:

~~~bash
javac -Xlint:rawtypes -Xlint:unchecked RawTypeDemo.java
~~~

Diagnostics typically read cleanly like:

~~~text
RawTypeDemo.java:5: warning: [rawtypes] found raw type: List
...
~~~

The line above **merely illustrates presentation**, not verbatim output across every JDK. The compiler may print multiple diagnostics depending on source structure.

### 11.1. Do not confuse compiler console output with structured reports

Options to consider:

- Save console diagnostics as build logs for developers to inspect;
- Integrate compiler APIs in custom tooling, such as `javax.tools.JavaCompiler` / diagnostic listeners in suitable environments;
- Use a tested adapter to emit structured formats;
- Use build-system plugins that support normalizing diagnostics.

**Never claim `javac -Xlint` natively outputs JSON or SARIF just because CI wants to upload SARIF.** When using a converter, record both the finding-producing tool and the conversion tool so rule IDs and locations are not lost.

### 11.2. Compiler errors differ from static-analysis findings

If `javac` reports syntax/type errors, compilation fails, leaving bytecode scans on new classes without complete input. Reports must state:

~~~text
Compiler: FAILED
Source-based rules: COMPLETED (if independently executed)
Bytecode analysis: BLOCKED_MISSING_INPUT
Overall: INCOMPLETE
~~~

Never write an empty findings file and let CI PASS as though the whole program were analyzed.

## 12. Checkstyle: Source Rules and Output via Reporters

Checkstyle is commonly used to enforce structural/style conventions in Java code. A workflow may look like:

~~~text
Java source
    -> Checkstyle checks
    -> plain/XML report (per configuration)
    -> build plugin or CI report collector
    -> HTML rendering or gate
~~~

Flags and formats can vary by version. Plain and XML options are common channels, yet **do not assume** every Checkstyle version or Gradle/Maven plugin shares identical output paths, schemas, or direct SARIF/HTML support.

### 12.1. Gradle concept

In a Gradle project with an appropriate Checkstyle plugin:

~~~kotlin
plugins {
    java
    checkstyle
}
~~~

The plugin can create tasks like `checkstyleMain` and `checkstyleTest` per source sets and configuration. Report setup, output names, HTML availability, and task dependencies must be checked against exact **Gradle/Checkstyle versions**.

Do not hand-write a `checkstyle.xml` and treat it as scanner output; CI parsers must read the **actual task output**, not the rule configuration XML.

### 12.2. Rule configuration XML differs from report XML

A project may have:

- **Config XML:** specifies which checks are enabled.
- **Report XML:** contains warnings/results after running.
- **Maven/Gradle plugin XML:** describes plugin configuration.

All three are XML yet serve **different roles**; never feed a config file into a report importer.

## 13. PMD: Multiple Reporters, Pin Version and Ruleset

PMD has a source-analysis architecture with rulesets and renderers. Depending on version, CLI and plugins can provide formats like text, XML, HTML, JSON, or other standards. Yet **not every version or integration supports the exact same options**.

A principled flow:

~~~text
Project sources
  -> PMD ruleset for the selected version
  -> specific renderer/output file
  -> schema-aware adapter or direct CI importer
  -> normalized findings
~~~

When upgrading PMD, check:

- Did rule/category names or priority levels change?
- Did default rulesets or supported Java language levels change?
- Did renderer names or JSON/XML schemas change?
- Did line numbers, locations, or output fingerprints change?
- Is the Maven/Gradle plugin compatible with the engine version?
- Do legacy baseline findings still match accurately?

Never copy a flag from an example for a different PMD version and assume it works on your current version.

### 13.1. Do not infer severity from priority arbitrarily

One tool's priority 1–5 does not automatically equal another's `error/warning/note`. Create an **explicit mapping** per policy:

~~~text
PMD priority -> organization normalized severity
Mapping version: policy-2026-x
Justification: documented thresholds
~~~

With a wrong mapping, a quality gate might block minor style issues while passing critical security findings, even when both reports are valid JSON.

## 14. SpotBugs: Bytecode Inputs and Reports

SpotBugs typically analyzes compiled JVM bytecode. Thus when CI runs SpotBugs on `main` code, the corresponding class files must come from compilation; if scanning a packaged JAR, verify the JAR is the exact artifact.

Conceptual path:

~~~mermaid
flowchart TD
    A["Source .java"] --> B["javac / compile"]
    B --> C[".class / JAR"]
    C --> D["SpotBugs analysis"]
    D --> E["Text/XML/HTML or plugin reporter"]
    E --> F["CI collector and gate"]
~~~

Text, XML, and HTML are common presentation channels in the SpotBugs ecosystem; exact reporters, output filenames, and extra formats depend on version/CLI/plugin.

### 14.1. SpotBugs XML has its own structure

A SpotBugs report can represent bug patterns, class/method/source lines, rank/priority, and multiple annotations depending on contents. It is **not Checkstyle XML**. An adapter must understand bug patterns/types and SpotBugs-specific source locations rather than mapping straight onto Checkstyle `<error>` tags without reading metadata.

### 14.2. Bytecode locations and source lines

If compiled classes lack complete debug line metadata or source shifted, the tool may report class/method/bytecode-level locations instead of the expected source line. **Never fabricate a line number** by guessing from an instruction offset.

### 14.3. Reading SpotBugs reports after compile failure

If `compileJava` fails, check whether the SpotBugs task:

- Was skipped due to missing fresh outputs?
- Scanned leftover old outputs?
- Failed due to classpath issues?
- Actually generated a report for the commit under review?

An XML file left over from a prior CI run does not confirm the new job scanned cleanly.

## 15. Error Prone: Checker Inside `javac`, Reports Depend on Integration

Error Prone integrates into Java compilation and uses AST/symbol/type information at appropriate phases. Warnings appear as compiler diagnostics linked to source positions.

Do not assume Error Prone natively supplies every XML, HTML, JSON/SARIF reporter like a post-compilation tool. If structured reports are needed, you may need:

- Build plugin integration;
- Appropriate compiler diagnostic capture;
- Ecosystem-supported converters or exporters;
- Dedicated dashboard ingestion mechanisms.

**When using a converter, preserve** rule identity, severity, location, and message. Dropping details or corrupting paths degrades triage quality even if the checker analyzed accurately.

### 15.1. Compiler-integrated does not mean forever text-only

An API or plugin can pass diagnostics as structured objects rather than plain log lines. Yet **having internal objects does not imply the CLI exposes a public JSON export flag**. In CI design, separate engine capabilities from actual reporter interfaces.

## 16. Tool Capability Verification Matrix

When selecting tools, build a matrix **after inspecting actual versions**:

| Check | javac | Checkstyle | PMD | SpotBugs | Error Prone |
|---|---|---|---|---|---|
| Source or bytecode? | Compiler source | Source | Source | Bytecode | Compiler source/types |
| Console diagnostics | Yes | Per CLI/plugin | Per CLI/plugin | Per CLI/plugin | Yes via compiler |
| Structured report | Check adapter/API | Reporter or plugin | Renderer or plugin | Reporter or plugin | Depends on exporter/integration |
| XML | Not native default | Common | Common | Common | Not native default |
| HTML | Not native default | Possible via plugin/transform | Depends on renderer/version | Depends on reporter/plugin | Not native default |
| JSON | Not native default | Check version/integration | Check renderer/version | Check version/integration | Check exporter |
| SARIF | Not native default | Check version/adapter | Check version/adapter | Check version/adapter | Check exporter |
| Requires fresh target classes | Currently emitting | Usually no | Usually no | Yes | During compile |
| Retains source lines | Compiler diagnostic | AST source | AST source | Depends on bytecode metadata | Compiler diagnostic |
| 0-findings state | Distinguish compile success | Check reporter | Check renderer | Check task | Check compiler diagnostics |

“Common” entries describe **typical integration directions**, not guarantees for every version. If an importer requires SARIF and a tool lacks native SARIF, evaluate an officially supported, schema-tested adapter—do not hand-craft “SARIF-like” JSON.

## 17. Gradle and Maven Reporting: Engine Differs from Plugin

A build plugin can:

1. Invoke the analyzer engine;
2. Select input source sets/classpath;
3. Produce reports in one or more formats;
4. Configure output paths;
5. Map findings to severity/exit policies;
6. Attach reports to `check`, `verify`, or equivalent lifecycle tasks.

Yet details vary by plugin and version.

### 17.1. Gradle conceptually

~~~text
compileJava
    -> spotbugsMain
source tree
    -> checkstyleMain
source tree
    -> pmdMain

reports from all tasks
    -> collect and normalize
    -> qualityGate
~~~

Task names `spotbugsMain`, `checkstyleMain`, and `pmdMain` exist only if plugins are applied and create those tasks. A pipeline should never check merely “does `report.xml` exist?” and treat the task as passing, because that file could be a **stale artifact**.

### 17.2. Maven by lifecycle

In Maven, goals for Checkstyle/PMD/SpotBugs can bind to different phases. Any task reading compiled classes must run **after** the corresponding compilation; source-reading tasks can run earlier once generated inputs and symbols are ready.

A Maven site/reporting plugin can generate **HTML** from engine data/reports. That **does not prove the underlying scanner CLI has an HTML renderer**. Distinguish what actually generates HTML from what emits the original XML/JSON.

### 17.3. Report path names are not stable contracts

One plugin may write under `build/reports/...`, another under `target/site/...`, or a custom directory. Never guess paths in CI; read the **configured output paths/task artifacts** of the exact versions in use.

## 18. Never Merge XML/JSON Files by Text Concatenation

Suppose Checkstyle creates XML A and SpotBugs creates XML B. Concatenating:

~~~text
<checkstyle>...</checkstyle>
<BugCollection>...</BugCollection>
~~~

is no longer **a single-root XML document**. Even wrapped in a common root, a consumer expecting Checkstyle XML will not understand SpotBugs nodes.

Similarly, concatenating two JSON objects:

~~~text
{"findings":[...]}
{"findings":[...]}
~~~

does not produce a valid standard JSON document. Even merging arrays leaves mismatched schemas, severities, and locations.

### 18.1. Multi-tool normalizer

A conceptual architecture:

~~~mermaid
flowchart TD
    A["Checkstyle XML"] --> X["Checkstyle schema adapter"]
    B["PMD JSON/XML"] --> Y["PMD schema adapter"]
    C["SpotBugs XML"] --> Z["SpotBugs schema adapter"]
    D["Compiler diagnostics"] --> W["Compiler adapter"]
    X --> N["Normalized finding model"]
    Y --> N
    Z --> N
    W --> N
    N --> V["Validate and deduplicate"]
    V --> E["Baseline + suppression + quality gate"]
    V --> H["HTML / JSON / SARIF output"]
~~~

Separate three steps:

1. **Parse:** read the tool's exact syntax and schema.
2. **Normalize:** map field names, severities, paths, and rule identities to an internal contract.
3. **Policy:** decide notifications, baselines, suppressions, and build blocking; keep policy out of parsers.

A good adapter preserves **provenance**: which tool, version, and original rule ID produced the finding. When information is missing (e.g., trace omitted by reporter), explicitly show **no data** rather than fabricating a fake path.
## 19. Normalizing Severity, Rule IDs, and Locations

A normalized finding model must **avoid equating fields with different meanings**.

| Normalized field | Tool origin | Recommended handling |
|---|---|---|
| `toolId` | Checkstyle, PMD, SpotBugs, compiler... | Preserve original tool name and version |
| `ruleId` | Rule ID/type | Preserve raw ID; avoid collisions across tools |
| `normalizedSeverity` | Warning/error/priority/rank | Versioned policy mapping |
| `rawSeverity` | Original level | Retain verbatim for auditing |
| `message` | Reporter text | Never evaluate policy from message text alone |
| `primaryLocation` | Source/bytecode position | Normalize path/URI and precision bounds |
| `relatedLocations` | Source/sink/interprocedural trace | Preserve order and role if present |
| `fingerprint` | Built-in or computed identity | Record both source and algorithm |
| `confidence` | Potential/verified if available | Never assume “verified” by default |
| `provenance` | Scan ID, ruleset, and tool version | Mandatory for trustworthy reports |

### 19.1. Do not conflate severity and confidence

A tool may report **high severity, medium confidence**: severe consequences if real, yet the path is still may-flow. Another tool assigns low rank to a proven defect with minor impact.

If an adapter arbitrarily maps every `"warning"` string to `LOW`, security policies can fail silently. Use an explicit mapping table while retaining **raw values** for reviewers.

### 19.2. Rule namespaces must distinguish tools

Two tools may both emit `"NULL_DEREF"` with different definitions and triggering conditions. An internal key can combine:

~~~text
toolId + toolRuleId + primaryLocation + findingIdentity
~~~

Never use `ruleId` alone as a unique key when aggregating findings across tools.

## 20. Source Locations, Bytecode Locations, and File Paths

**Location normalization** is where report integrations commonly break.

A warning might be recorded as:

~~~text
src/main/java/com/acme/OrderService.java:42
C:\agent\work\project\src\main\java\com\acme\OrderService.java:42
file:///workspace/project/src/main/java/com/acme/OrderService.java
com.acme.OrderService.process() @ bytecode offset 17
~~~

They may or may not represent the same logical site depending on artifact and compiler. A normalizer must:

1. Identify the **repository root/workspace root** for each scan.
2. Normalize separators/URIs consistently without stripping drive/path meaning.
3. Account for case sensitivity differences between Windows and Linux.
4. Keep start/end lines and columns when present; never fabricate columns.
5. If bytecode offsets appear without debug info, keep **bytecode location** separate.
6. Never treat a path outside the repository as internal without verification.
7. Defend against path traversal when using report paths to open files on a server.
8. Match artifacts to the exact **commit** and JAR/source mapping.

### 20.1. Line numbers differ across frontends

An AST source rule may report on the call token; a bytecode rule may report on the line containing the dereference instruction. Two tools pointing to the same defect can differ by a few lines. This is **not automatically a false positive**.

Conversely, a line guessed wrongly by an adapter can send developers to the wrong statement. Without reliable source mapping, report **class/method/offset** and state the limitation.

### 20.2. Multi-location data is critical

A taint warning may have:

~~~text
Source location: HTTP request parser
Call location: Controller -> Service
Propagation location: DTO field assignment
Sink location: Statement.executeQuery(String)
~~~

If an adapter stores only the sink line, the report still locates the sink yet **loses data-flow evidence**, making FP triage harder. Internal schemas should support **location arrays and ordered trace steps**, even when some tools provide only a primary location.

## 21. Baselines, Fingerprints, and Finding Statuses

After normalization, CI often must answer: is the current finding **new**, existing, resolved, or suppressed?

A hypothetical model:

~~~text
Current visible findings = normalized findings - applicable suppressions
New = current visible findings not matched to baseline
Existing = current visible findings matched to baseline
Missing baseline entries = baseline entries not matched now
~~~

**The ordering of suppressions, baselines, and severity filtering varies by platform.** Some tools omit suppressed findings before export, making raw totals impossible to infer if reporters omit them.

### 21.1. Fingerprints are more than file and line

If a warning on line 42 shifts to line 62 due to added comments, the logical finding is unchanged. Yet a baseline keyed solely on `file+line` treats it as new. Conversely, an overly coarse hash conflates distinct findings.

For reliable reporting, store:

- Fingerprint algorithm/version;
- Raw rule ID and tool version;
- Post-normalization path;
- Symbol or code context if available;
- Matching outcomes and confidence;
- Unmatched/ambiguous cases.

### 21.2. A baseline is not risk acceptance

A finding in the baseline is **not guaranteed** to be a false positive, risk-accepted, or fixed. A baseline is a **temporal comparison anchor**.

Likewise, suppression alters visibility or gating without **fixing the code**. Suppressing a genuine SQL injection leaves the risk intact.

## 22. Quality Gates and Completeness Reporting

A quality gate may inspect:

- New findings at specific severities;
- Total backlog or technical debt trends;
- Suppressions and policy exceptions;
- Active or expired risk acceptances;
- Rule/tool failures;
- Mandatory scanner completion on designated modules.

### 22.1. Missing report differs from empty report

| Situation | Interpretation |
|---|---|
| Scan COMPLETE, 0 findings in valid report | No findings for current ruleset/scope |
| Tool never invoked | NOT_RUN; no conclusion about findings |
| Tool timed out writing report | PARTIAL/UNKNOWN depending on tool |
| Report failed to parse | REPORT_INVALID/FAILED; do not treat as 0 |
| Report has 0 findings with excluded module | Conclude only for remaining scope |
| Stale report from prior build | STALE_INPUT/OUTPUT; must verify |
| Analyzer and importer schema mismatch | IMPORT_FAILED; cannot evaluate gate from that report |
| Source report has findings, bytecode scan failed | Partial results exist; aggregate must record incomplete |

A well-designed pipeline **fails closed** or emits a policy-defined unknown state whenever a mandatory part fails to finish, never turning a missing report into an empty findings list.

### 22.2. Exit codes and severity need a contract

Not every non-zero process exit code is a scanner crash. Some CLIs intentionally exit non-zero on violations; some use distinct codes for config vs. internal errors. Distinguish:

~~~text
TOOL_COMPLETED_WITH_FINDINGS
TOOL_COMPLETED_NO_FINDINGS
TOOL_FAILED_CONFIGURATION
TOOL_FAILED_INTERNAL
TOOL_TIMEOUT_OR_PARTIAL
TOOL_NOT_RUN_MISSING_INPUT
~~~

If a wrapper uses `continue-on-error` to keep collecting other reports, still **preserve the task's failure status** for separate gate evaluation. Never treat a wrapper exiting 0 as proof the underlying tool succeeded.

## 23. Security When Consuming and Emitting Reports

Reports frequently contain:

- Source snippets authored by developers or external contributors;
- Workspace paths and usernames/build hosts;
- Dependency names, package names, and system layout;
- Traces containing sensitive literals if tools log runtime/secret values;
- External URLs, error messages, or externally supplied metadata.

**Never treat reports as trusted data merely because a scanner emitted them.** Analyzed code can embed attacker-controlled strings that flow into report output.

### 23.1. XML parsing: preventing XXE

If a pipeline ingests XML from semi-trusted artifacts, configure parsers to:

- Disable external entities and external DTDs;
- Restrict resource access;
- Enable appropriate secure-processing flags;
- Limit file sizes and nesting depth;
- Never resolve file/network URLs from XML contents.

In Java, APIs like `DocumentBuilderFactory` and `SAXParserFactory` provide security configuration flags; **exact configuration depends on parser/JDK and requires testing**. Never rely on one flag alone to claim protection against all XML abuse.

### 23.2. HTML: escape output and restrict active content

Messages containing `<`, `&`, or JavaScript must be escaped for the **HTML context** before rendering. A report viewer may need CSP, sandboxed iframes, and hyperlink restrictions. Never render finding paths or messages as executable HTML.

### 23.3. JSON: parsers, schemas, and size bounds

Never use `eval` or construct JavaScript code dynamically from JSON reports. Parse with a compliant JSON parser, validate schemas/field types, and cap resource limits on huge files. When inserting JSON message snippets into HTML, still escape for HTML.

### 23.4. Source paths and file access

If a UI opens files based on `location.uri`, verify the path stays within the **authorized workspace** and enforce access policy. A path like `../../secret` inside a report must never be used verbatim to read server files. URI normalization and authorization are distinct, both required.

### 23.5. Privacy and secrets

If an analyzer records constant values, snippets, or environment details, secrets can leak into reports. Enforce retention, access controls, redaction, and avoid uploading artifacts publicly by mistake. Because redaction removes evidence, note redacted regions for triage.

## 24. Java 11 Example: Emitting One Finding in Four Formats

The `FindingFormatDemo.java` example below is an **educational report generator**, not a static analyzer. It analyzes neither Java source nor bytecode; finding data is hardcoded to demonstrate **serialization/escaping**.

A finding object whose message contains `<`, `&`, and quotes is emitted as **text, XML, HTML, and JSON** using standard Java with no external libraries.

~~~java
public final class FindingFormatDemo {
    static final class Finding {
        final String rule;
        final String severity;
        final String file;
        final int line;
        final String message;

        Finding(String rule, String severity, String file,
                int line, String message) {
            this.rule = rule;
            this.severity = severity;
            this.file = file;
            this.line = line;
            this.message = message;
        }
    }

    static String escapeJson(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            switch (ch) {
                case '"':
                    out.append("\\\"");
                    break;
                case '\\':
                    out.append("\\\\");
                    break;
                case '\n':
                    out.append("\\n");
                    break;
                case '\r':
                    out.append("\\r");
                    break;
                case '\t':
                    out.append("\\t");
                    break;
                default:
                    if (ch < 0x20) {
                        String hex = Integer.toHexString(ch);
                        out.append("\\u");
                        for (int j = hex.length(); j < 4; j++) {
                            out.append('0');
                        }
                        out.append(hex);
                    } else {
                        out.append(ch);
                    }
            }
        }
        return out.toString();
    }

    static String escapeXml(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            switch (ch) {
                case '&':
                    out.append("&amp;");
                    break;
                case '<':
                    out.append("&lt;");
                    break;
                case '>':
                    out.append("&gt;");
                    break;
                case '"':
                    out.append("&quot;");
                    break;
                case '\'':
                    out.append("&apos;");
                    break;
                default:
                    if (ch < 0x20 && ch != '\n'
                            && ch != '\r' && ch != '\t') {
                        out.append('?');
                    } else {
                        out.append(ch);
                    }
            }
        }
        return out.toString();
    }

    static String toText(Finding f) {
        String cleanMessage = f.message
            .replace("\r", "\\r")
            .replace("\n", "\\n");
        return f.file + ":" + f.line
            + " [" + f.severity + "] "
            + f.rule + ": " + cleanMessage;
    }

    static String toXml(Finding f) {
        return "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            + "<finding rule=\"" + escapeXml(f.rule)
            + "\" severity=\"" + escapeXml(f.severity)
            + "\" file=\"" + escapeXml(f.file)
            + "\" line=\"" + f.line + "\">"
            + "<message>" + escapeXml(f.message)
            + "</message></finding>";
    }

    static String toHtml(Finding f) {
        return "<!doctype html><html lang=\"vi\"><head>"
            + "<meta charset=\"utf-8\"><title>Finding</title>"
            + "</head><body><table><tr>"
            + "<th>Rule</th><th>Location</th><th>Message</th>"
            + "</tr><tr><td>" + escapeXml(f.rule)
            + "</td><td>" + escapeXml(f.file)
            + ":" + f.line + "</td><td>"
            + escapeXml(f.message)
            + "</td></tr></table></body></html>";
    }

    static String toJson(Finding f) {
        return "{\"ruleId\":\"" + escapeJson(f.rule)
            + "\",\"severity\":\"" + escapeJson(f.severity)
            + "\",\"file\":\"" + escapeJson(f.file)
            + "\",\"line\":" + f.line
            + ",\"message\":\"" + escapeJson(f.message)
            + "\"}";
    }

    public static void main(String[] args) {
        Finding f = new Finding(
            "POSSIBLE_SQL_INJECTION",
            "warning",
            "src/main/java/com/demo/Repository.java",
            31,
            "Input <name> & \"query\" reaches SQL");

        System.out.println("=== TEXT ===");
        System.out.println(toText(f));

        System.out.println("=== XML ===");
        System.out.println(toXml(f));

        System.out.println("=== HTML ===");
        System.out.println(toHtml(f));

        System.out.println("=== JSON ===");
        System.out.println(toJson(f));
    }
}
~~~

Run with JDK 11+:

~~~bash
javac FindingFormatDemo.java
java FindingFormatDemo
~~~

### 24.1. Observations

- **Text** preserves the message and path for human reading.
- **XML** encodes `<` as `&lt;`, `&` as `&amp;`, and quotes inside attributes.
- **HTML** also escapes content so the message renders as text, not markup.
- **JSON** escapes double quotes as `\"` and emits `line` as a number.
- The outputs convey the same finding information, yet **do not share a schema**.
- These are **custom** JSON/XML formats, not Checkstyle XML, SpotBugs XML, or SARIF.

### 24.2. Explicit limitations

This is educational code for simple inputs. In production, use battle-tested JSON/XML serialization libraries rather than building strings manually. Requirements such as Unicode surrogate validation, XML 1.0 legal character ranges, streaming, namespaces, schema validation, multi-context HTML escaping, and resource limits must be implemented properly.

**Emitting valid XML does not create a static analyzer.** This finding was built by hand; a real detector requires AST/bytecode, CFG, data flow, rules, and analysis logic.
## 25. Case Study: A Multi-Tool Java Pipeline

Suppose a project has three modules:

~~~text
web/
service/
persistence/
~~~

Goals:

- Use Checkstyle to enforce source conventions.
- Use PMD to detect source patterns related to API/code quality.
- Use SpotBugs post-compilation to check JVM bytecode bug patterns.
- Use compiler diagnostics and, if available, a `javac`-integrated checker.
- Export findings to a CI dashboard supporting **new vs. existing** and archive HTML reports for human readers.

### 25.1. Input and output diagram

~~~mermaid
flowchart TD
    S["Source tree + generated sources"] --> C["Checkstyle reporter"]
    S --> P["PMD reporter"]
    S --> J["javac + diagnostics"]
    J --> B["Compiled .class / JAR"]
    B --> F["SpotBugs reporter"]
    C --> X["XML/source report"]
    P --> Y["XML/JSON/source report"]
    F --> Z["XML/HTML/bytecode report"]
    J --> W["Compiler text/diagnostics"]
    X --> N["Schema adapters"]
    Y --> N
    Z --> N
    W --> N
    N --> V["Validate + normalize + provenance"]
    V --> H["HTML summary for humans"]
    V --> Q["Baseline + policy gate"]
    Q --> A["CI PASS / FAIL / INCOMPLETE"]
~~~

This is a **target architecture**, not a specific Gradle/Maven plugin that automatically wires everything. Task dependencies, output paths, and reporters must be configured for your exact tool versions.

### 25.2. Required facts per scan

~~~yaml
scan_manifest:
  commit: "<actual-commit>"
  jdk: "<actual-jdk>"
  modules_scanned:
    - web
    - service
    - persistence
  scanners:
    - name: Checkstyle
      version: "<actual-version>"
      input: "source"
      output_kind: "xml"
      status: "COMPLETED"
    - name: PMD
      version: "<actual-version>"
      input: "source"
      output_kind: "json-or-xml-as-configured"
      status: "COMPLETED"
    - name: SpotBugs
      version: "<actual-version>"
      input: "class-files"
      output_kind: "xml"
      status: "COMPLETED"
  output:
    normalized_schema_version: "example-v1"
    summary_html: "<actual-path>"
  quality_gate:
    status: "PENDING"
~~~

This is an **illustrative manifest**, not a built-in schema of those tools. `COMPLETED` values should only be written when the tool ran cleanly on the right inputs. If compilation fails, the SpotBugs job must never mark itself COMPLETE.

### 25.3. Finding flow after parsing

Suppose:

~~~text
Checkstyle findings: 12
PMD findings: 7
SpotBugs findings: 4
Compiler warnings: 3
Raw report items before deduplication: 26
~~~

The sum `12+7+4+3=26` is only the **raw item count across four outputs**, not necessarily 26 distinct defects:

- One bug may be flagged by both PMD and SpotBugs under different rules.
- Two findings on the same line may be **two genuine distinct defects**.
- A compiler warning on fresh source and a SpotBugs warning on stale bytecode cannot be reconciled when artifact provenance mismatches.
- An issue may have distinct traces/locations; do not merge blindly solely for sharing a sink.

**Deduplication is a tested policy and matching decision**, not merely removing entries with the same `path+line`. Keep raw results so normalization remains auditable.

### 25.4. Why should quality gates not parse HTML?

HTML may hide findings behind pagination, localize severity labels, or change DOM structure across plugin upgrades. HTML parsers can misread or drop counts.

Good designs prefer **machine-readable reports** for gate calculation and render HTML as a **view**. If only an HTML reporter exists, document the limitation and test the adapter thoroughly.

## 26. Testing Adapters and Reporting Systems

A parser working on one happy-path file is not enough. Tests should cover:

| Test | Input | Expected behavior |
|---|---|---|
| Well-formed XML matching schema | One finding with rule/location | Parses fields accurately |
| Well-formed XML wrong schema | XML from another tool | Rejects clearly or picks right adapter |
| JSON wrong field type | `"line": "abc"` | Rejected as invalid line |
| Message containing `&` and `<` | Generated XML/HTML report | Properly escaped, no data loss |
| Message with quotes, backslashes, newlines | JSON report | Round-trips original value |
| Windows path with `:` and `\` | Text/structured output | Does not split drive letter wrongly |
| Missing source location | Bytecode finding | Keeps class/method/offset; no fabricated line |
| Multi-location taint | Source→field→sink | Preserves step order |
| Empty yet valid report | Tool COMPLETED and 0 results | Concludes 0 findings in scope |
| Missing report | Tool NOT_RUN/FAILED | Does not treat as 0 |
| Truncated XML/JSON | Parser error | CI gets IMPORT_FAILED |
| Oversized report | Hundreds of thousands of findings | Resource limits/streaming behave safely |
| Tool upgrade changes schema | Old/new golden files | Flags adapter version mismatch or migration |
| Two tools share rule ID | Identical rule ID across tools | Not wrongly merged |
| Baseline fingerprint shifted | Code moved lines | Matches accurately or flags review |
| Scanner partial/timeout | Partial findings present | Surfaces PARTIAL, never silent PASS |
| Suspicious HTML/script content | Message holds markup | Renderer escapes; no script execution |
| XML external entity | External DTD/entities | Parser rejects per policy |

### 26.1. Golden files and schema versions

A **golden file** is a sample report from a specific tool/version used to test adapters. On tool upgrades:

1. Generate golden files from a fixed fixture project.
2. Diff against old outputs and schema expectations.
3. Identify fields whose names, types, severities, or locations changed.
4. Rerun tests for 0, 1, and multiple findings.
5. Verify the exporter did not drop critical metadata.
6. Update versioned adapters/mappings and audit the rationale.
7. Recompute baselines if needed via reviewed workflows, never silently erasing issues.

Do not test only that JSON parses without error; a `severity` changing from `"high"` to `"critical"` remains valid JSON yet breaks quality gates if adapters ignore the new value.

## 27. Practice Exercises

### Exercise 1 — Text or JSON?

One team wants to read three warnings right after running `javac` locally. Another needs to aggregate findings across 20 modules and compare baselines on every PR.

**Question:** Which format fits each goal better, and why?

### Exercise 2 — XML without a shared schema

Checkstyle and SpotBugs both produce XML reports. A developer concatenates both files and feeds them to the Checkstyle parser.

**Question:** Why is this wrong in both XML syntax and semantics?

### Exercise 3 — Can HTML drive a gate?

A project saves only PMD's HTML report and uses CSS selectors to count table rows.

**Question:** What changes could break the gate count? What source should be preferred when available?

### Exercise 4 — Valid JSON yet invalid schema

~~~json
{"ruleId":"A", "line":"forty-two", "severity":123}
~~~

**Question:** Why does JSON parse successfully yet still require rejection or validation errors from the normalizer?

### Exercise 5 — SARIF differs from generic JSON

A developer adds `"version":"2.1.0"` to a scanner's JSON and renames the extension to `.sarif`.

**Question:** Is that enough for a SARIF importer? What must be verified?

### Exercise 6 — Compiler warnings

A team needs `javac -Xlint:unchecked` warnings on a JSON dashboard.

**Question:** Should they assume `javac` has a native JSON flag? What integration options are reasonable?

### Exercise 7 — Engine vs. plugin reporters

A Gradle plugin can generate HTML, whereas the underlying CLI analyzer documents only XML export in that version.

**Question:** Can you advertise that the CLI has an HTML formatter? What actually generates the HTML?

### Exercise 8 — SpotBugs on compilation failure

`compileJava` fails, yet `spotbugs.xml` from an earlier build remains in the workspace.

**Question:** May that file be uploaded as fresh results? What must be checked?

### Exercise 9 — Severity mapping

PMD uses a priority scale distinct from compiler `error/warning/note`.

**Question:** Why not merge them via simple string comparison? What information should be kept?

### Exercise 10 — Multi-location traces

A security scanner reports data flow through Controller, Service, Repository, and JDBC. The adapter saves only the sink line.

**Question:** What data is lost? How does this affect false-positive triage?

### Exercise 11 — Windows paths

A text finding reports location `C:\build\project\App.java:42:5`. A parser splits on colons.

**Question:** What can it misparse? What safer design should replace it?

### Exercise 12 — Safe XML handling

A pipeline accepts XML reports uploaded from external partners.

**Question:** Why must reports be treated as untrusted data? What measures prevent XXE?

### Exercise 13 — HTML injection

A report message contains `<script>alert("x")</script>`.

**Question:** How must an HTML reporter handle it so it renders literally as text?

### Exercise 14 — Missing report

A CI pipeline runs a source scanner, while the bytecode scanner times out. The system records `0 bytecode findings` and `PASS`.

**Question:** What status is more accurate? What does `0` mean here?

### Exercise 15 — Baseline line shift

A finding still exists, yet its line shifted from 50 to 70 after adding comments.

**Question:** With a fingerprint of only `path+line`, what happens? How can it be improved?

### Exercise 16 — Two findings on the same line

PMD and SpotBugs both report on line 42, one for a resource leak and one for nullness.

**Question:** May they be automatically deduplicated into one finding?

### Exercise 17 — Choosing formats for three consumers

A system needs (a) fast terminal reading, (b) an internal JSON dashboard, and (c) uploading to a platform accepting only SARIF.

**Question:** Choose appropriate outputs and conversions for each need.

### Exercise 18 — Build PASS, analysis incomplete

Compiler and Checkstyle finish, the PMD report fails to parse, and SpotBugs is skipped.

**Question:** What should the aggregate report state? Can you declare all static analysis clean?

### Exercise 19 — Preserving evidence

An exporter converts source XML to internal JSON without knowing `confidence`, and the source tool does not emit that field.

**Question:** Should it assign `confidence=HIGH` to simplify dashboard calculations?

### Exercise 20 — Testing formats

Propose at least six test cases for a custom Java reporter covering escaping, line numbers, missing locations, invalid inputs, and tool metadata.

## 28. Suggested Answers

**Exercise 1.** Terminal text suits rapid local feedback. Schema-defined JSON/XML/SARIF reports are far better for metrics, matching, and multi-module automation; still keep console logs for diagnostics.

**Exercise 2.** Concatenating two XML documents creates multiple roots, breaking well-formedness. Wrapping in a shared root still will not make a Checkstyle parser understand SpotBugs schemas. Use two separate adapters and normalize.

**Exercise 3.** Templates, CSS classes, pagination, localization, and hidden rows can change. Compute gates from machine-readable structured reports and treat HTML as a view.

**Exercise 4.** `line` should be a positive integer yet is text; `severity` violates expected enum mappings. Valid JSON syntax does not guarantee schema/semantic validity.

**Exercise 5.** Not enough. The document needs `runs/tool/results` structure and fields matching the SARIF schema; test against the real importer/version/subset.

**Exercise 6.** No. Use compiler diagnostics in logs, compiler APIs/diagnostic capture, or a reliable converter with verified versions and rule IDs.

**Exercise 7.** No. The plugin may render HTML from XML or engine data; document the plugin as the HTML producer rather than claiming it as a native CLI feature.

**Exercise 8.** No. Check artifact provenance, compile status, and whether the scan task actually ran. Stale reports do not represent the new commit.

**Exercise 9.** Severity/priority scales have different semantics. Use a versioned policy mapping while keeping `rawSeverity`, `toolId`, and `ruleId` for auditing.

**Exercise 10.** Ordered data-flow/code-flow steps, secondary sources/sinks, call sites, and heap propagation are lost. Reviewers struggle to check path feasibility and can misclassify false positives.

**Exercise 11.** The colon in `C:` can be misread as a field delimiter. Prefer structured locations/URIs; if text-only, parse with an OS- and format-aware grammar.

**Exercise 12.** Reports carry data influenced by code/external inputs. Use hardened XML parsers with external entities/DTDs disabled, resource limits, and schema validation.

**Exercise 13.** Escape characters for the HTML text context instead of inserting raw messages; viewers can also apply CSP/sandboxing and safe content policies.

**Exercise 14.** It should be `PARTIAL/UNKNOWN` or `BYTECODE_SCAN_TIMEOUT`; `0` means only no findings were recorded, not that no issues exist.

**Exercise 15.** The fingerprint changes and the old finding gets treated as new. Use rule + symbol/AST context, tool fingerprints, and reviewed matching logic.

**Exercise 16.** No. Sharing a line does not mean sharing a property. Inspect rule semantics, code locations, traces, and tool provenance.

**Exercise 17.** (a) Text; (b) JSON matching dashboard schema or adapted to it; (c) version-matched SARIF from a native reporter or schema-validated converter.

**Exercise 18.** Record PMD `IMPORT_FAILED`, SpotBugs `SKIPPED`, overall `INCOMPLETE`, and keep any findings already collected. Never claim all static analysis is clean.

**Exercise 19.** No. Leave it null/unknown and note the source reporter's limitation; fabricating `HIGH` misleads triage and gates.

**Exercise 20.** Examples: (1) Unicode paths; (2) JSON quotes/backslashes/newlines; (3) XML ampersands/angle brackets; (4) HTML injection payload rendered as literal text; (5) negative/zero line rejected per schema; (6) missing location explicitly represented without fabricated lines; (7) unknown severity caught; (8) complete tool/version metadata; (9) multi-location flow order preserved; (10) oversized file bounded by limits.

## 29. Checklist for Designing Trustworthy CI Reports

1. **Tool/version:** Which exact engine, CLI, and plugin produced the report?
2. **Input kind:** Source/AST, compiler semantics, or JVM bytecode?
3. **Exact files:** Do scanned output paths and artifacts match the commit?
4. **Format:** Text, XML, HTML, JSON, SARIF; which schema and version?
5. **Reporter support:** Native or generated by wrapper/plugin/converter?
6. **Validity:** Does it parse cleanly and pass schema field types?
7. **Provenance:** Are tool, version, rule ID, and raw finding identity kept?
8. **Locations:** File URI, line, column, bytecode offset, and path normalization?
9. **Multi-location:** Are source-to-sink flows preserved?
10. **Severity:** Is policy mapping versioned with raw values retained?
11. **Fingerprint:** Does baseline matching handle refactors/line shifts sensibly?
12. **Suppression:** Are suppressed findings scoped and audited?
13. **Completeness:** Scanner status COMPLETE/FAILED/SKIPPED/TIMEOUT/PARTIAL?
14. **Missing reports:** Does the importer distinguish missing from valid empty?
15. **Security:** XML XXE, HTML injection, JSON schema, resource limits, path traversal?
16. **Privacy:** Do reports contain snippets, paths, or secrets needing protection?
17. **Test coverage:** Golden files, tool upgrades, and error cases tested?
18. **Quality gate:** Does PASS state which policy was met, not proof of every property?
19. **Human access:** Is there an HTML/text view without losing machine-readable reports?
20. **Retention:** Can raw reports, normalized data, and scan metadata be traced during audits?

## 30. Summary

- **Text** suits fast, readable feedback, yet is brittle for automated parsers.
- **XML** captures hierarchy with parsers/schemas, though XML across different tools is **not interchangeable**.
- **HTML** aids reading and review, yet is a poor gate source when structured data exists; always escape content against injection.
- **JSON** suits APIs and automation, yet lacks a shared findings schema unless adhering to a defined standard/contract.
- **SARIF** is a standardized JSON format for static analysis exchange; verify producer/consumer versions and support levels.
- **javac, Checkstyle, PMD, SpotBugs, and Error Prone** differ in goals, frontends, and reporter ecosystems; separate **underlying tools from build plugins/converters**.
- **Normalization** must retain tool provenance, rule IDs, original severities, locations, multi-location traces, and completion states; never fabricate fields a reporter omitted.
- **0 findings in a valid report** differs from **unrun scanner, timeout, missing report, or failed import**.
- **Quality gate PASS** is a policy decision; it never proves latent defects are absent.
- Across **IDE, build, and CI**, use structured reports for automation while retaining raw reports and readable views to support FP/FN triage.

**The most important question when choosing a report format is: “Who will read these results, which data fields must be preserved, and have we actually verified the schema and export/import behavior of the exact tool versions in use?”**

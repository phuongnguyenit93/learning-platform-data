# Modeling Application APIs and Testing Custom Queries

A Java/Spring application uses an internal library `com.acme.web.InputGateway` to read HTTP parameters and `com.acme.db.RawSqlGateway` to execute SQL. When CodeQL scans the repository, standard security queries may not understand the **untrusted input** semantics of `readParameter(...)` or the **SQL execution sink** of `executeRaw(...)`. If both APIs live in a dependency with only bytecode/no implementation source, tracing taint through wrappers becomes even harder. A result of “0 SQL injection findings” can therefore stem from **missing API modeling**, rather than the application being free of SQL injection.

The solution is to accurately describe the **security contract** of the API and test it using **custom CodeQL queries**, **library data models**, or both. Every change must be tested on code fixtures with **unsafe** and **safe** paths, comparing source→sink flows, checking parsers/databases, preserving version metadata, and preventing false confidence in CI/CD.

This lesson belongs to the **SAST with CodeQL** chapter of the **DEVSECOPS_SAST_DAST** module. Building on the objectives of distinguishing SAST from DAST, practicing **Semgrep, CodeQL, and ZAP**, reading/verifying results, analyzing false positives/false negatives, and integrating into CI/CD, this lesson walks step-by-step through **modeling application APIs and testing custom queries**. Examples focus on Java/Spring; the mindset applies to other languages, but **do not copy QL APIs or data-extension schemas verbatim across languages**.

> **Safety and accuracy:** All packages, code, hosts, user details, and findings are simulated in an authorized lab. The QL queries are examples for learners to adapt and **have not been compiled/executed within the scope of this article**; pin your CodeQL CLI/library version and license, and run `codeql test run` before using them as a quality gate. CodeQL APIs, model packs/data extensions, and CLI options can vary across versions; always consult official documentation for the version in use. Never run exploitable code on the public Internet or send sensitive data to unapproved analysis services.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **QL query**, **CodeQL library**, **database/extractor**, **query pack**, **model pack/data extension**, **query test**, and **SARIF output**.
2. Describe an API in terms of **source, sink, additional flow/summary, barrier/sanitizer, guard, receiver, argument, and return value**.
3. Identify **local dataflow**, **global dataflow**, **taint tracking**, **value-preserving flow**, and boundaries across methods/files/services.
4. Write Java/Kotlin queries on the **modular dataflow API**, including `DataFlow::ConfigSig`, `DataFlow::Global<...>`, `TaintTracking::Global<...>`, and `PathGraph`.
5. See why analysis relying solely on `MethodAccess.getMethod().hasName(...)` easily produces false positives/false negatives.
6. Model Java APIs for **return value sources**, **argument sinks**, and **flows through external libraries without source**.
7. Distinguish **extension rows** for queries supporting `sourceModel`/`sinkModel`/`summaryModel` from **custom QL query** logic, avoiding the assumption that extensions attach automatically to every query.
8. Organize `qlpack.yml`, `.qlref`, `.java` test fixtures, `.expected`, and `.actual` for automated query testing.
9. Test **positive, negative, alias, overload, wrapper, nested, async, and cross-file cases** across the target protection scope.
10. Diagnose missing findings caused by **extractors, pack resolution, model signatures, threat kinds, call resolution, dataflow, scope, query metadata, or report ingestion**.
11. Read path queries to triage root causes and fix properly, without treating suppression or disappearance from SARIF as a verified fix.
12. Design CI/CD gates separating **query tests**, **model coverage**, **database quality**, **SAST findings**, and **runtime DAST checks**.

## 2. Distinguishing Three Seemingly Similar Tasks

| Task | Question | Example Output | Does Not Automatically Guarantee |
|---|---|---|---|
| **Writing a custom QL query** | Which code/risk path pattern do we want to detect? | `MyQuery.ql` returning results/paths | Framework dependencies are necessarily modeled |
| **Modeling APIs/libraries** | Which methods are sources, sinks, summaries, or barriers? | QL models or data-extension rows | Every query consumes the model unless using matching predicates/kinds |
| **Testing queries/models** | Do unsafe fixtures alert properly while safe fixtures stay silent? | `.expected` vs `.actual` via `codeql test run` | The entire production app is bug-free |
| **Analyzing real source** | Does the database have the right code/build/dependencies and query packs? | BQRS/SARIF + extraction logs | Runtime policies, gateways/roles/tenants |
| **DAST/API tests** | Does the API handle identities/fixtures properly when running? | HTTP assertions/ZAP report | Unexercised codepaths |

A custom query can **self-define sources/sinks** for specialized APIs, while a model pack can **extend standard CodeQL libraries/queries** through extensible predicates. Both approaches overlap in some scenarios, yet **do not automatically substitute** for each other. Confirm which models a query actually consumes.

### 2.1. Models and Results Are Different Artifacts

- `sourceModel` states that a method returns data whose origin may be untrusted; it is not a finding.
- `sinkModel` states that an argument is dangerous given suitable input; it is not proof of a vulnerability.
- `summaryModel` states that dataflow may pass from input to output; it does not determine risk by itself.
- `barrierModel`/guard states that data is blocked under a reviewed property; a wrong model can **mask vulnerabilities**.
- `QL query` connects these concepts under a hypothesis about a weakness class.
- `Query test` checks results on fixtures, not drawing automatic conclusions for every application.
- `SAST finding` is an alert needing review, not a confirmed exploit.
- `DAST evidence` can show runtime behavior, subject to target/auth/coverage.

## 3. The Big Picture: From Source Code to Real Security

```mermaid
flowchart TD
    A["Java/Spring Repo\nexact commit"] --> B["Build/extraction\nCodeQL database"]
    L["QL libraries\npinned version"] --> C["Queries + models"]
    M["Application API contracts\nsource/sink/summary/barrier"] --> C
    B --> D["CodeQL analyze"]
    C --> D
    T["Synthetic unit fixtures\npositive/negative"] --> U["codeql test run"]
    C --> U
    U --> G{"Query/model tests pass?"}
    D --> R["BQRS/SARIF\npaths & alerts"]
    G --> H["CI query quality gate"]
    R --> I["Triage + remediation"]
    I --> J["Corrected source + retest"]
    J --> D
    Z["ZAP/API DAST\nstaging auth + fixtures"] --> K["Runtime security evidence"]
    H --> Q["Aggregate release verdict"]
    K --> Q
    I --> Q
```

**Precondition:** The database is built from the exact revision and **target code was actually extracted**. Even a perfect query cannot detect code absent from the database or missing from the modeled call graph.

## 4. Lab Scenario: Application-Specific APIs Creating Model Blindness

A team uses abstraction APIs for HTTP input and raw SQL:

```java
// com/acme/web/InputGateway.java — simulated API contract.
package com.acme.web;

public interface InputGateway {
    String readParameter(String key);
}
```

```java
// com/acme/db/RawSqlGateway.java — simulated API contract.
package com.acme.db;

public interface RawSqlGateway {
    void executeRaw(String sql);

    // In a real API, the prepared form requires a separate value-binding mechanism.
    void executePrepared(String sqlWithPlaceholders, Object... values);
}
```

The application calls them via a service:

```java
package com.acme.app;

import com.acme.web.InputGateway;
import com.acme.db.RawSqlGateway;

public final class OrderSearchService {
    private final InputGateway input;
    private final RawSqlGateway sql;

    public OrderSearchService(InputGateway input, RawSqlGateway sql) {
        this.input = input;
        this.sql = sql;
    }

    // UNSAFE fixture — run only in an isolated lab.
    public void searchUnsafe() {
        String name = input.readParameter("name");
        String query =
            "SELECT id FROM orders WHERE name = '" + name + "'";
        sql.executeRaw(query);
    }

    // SAFE against SQL injection via the *value* of name.
    public void searchPrepared() {
        String name = input.readParameter("name");
        sql.executePrepared(
            "SELECT id FROM orders WHERE name = ?", name);
    }
}
```

In the lab, we define the **contract**: `readParameter` receives untrusted HTTP input; `executeRaw` passes the string into SQL syntax, making argument 0 a SQL injection sink; `executePrepared` binds arguments with true JDBC semantics rather than concatenating input into SQL syntax. If the actual `executePrepared` implementation just concatenates strings internally, the “safe fixture” is no longer safe: you must review implementations and run integration tests.

### 4.1. Risk Path to Model

```text
InputGateway.readParameter("name")
         ↓ untrusted return value
String name
         ↓ string concatenation / taint propagation
String query
         ↓ argument 0
RawSqlGateway.executeRaw(query)
         ↓ SQL execution
      SQL injection candidate
```

The positive case requires detecting a path from a return-value source to an argument sink. The negative case using `executePrepared` must not match a **query targeting only raw SQL sinks**. Real code paths may traverse Controller→Service→Repository, interface aliases, or compiled dependencies.

### 4.2. Three Fault Classes That Must Be Distinguished

1. **Vulnerable code/behavior:** `executeRaw` genuinely concatenates user input into SQL.
2. **Incomplete scanner model:** fails to recognize `readParameter` as a remote source or `executeRaw` as a SQL sink.
3. **Broken query/CI:** QL fails to compile, database lacks classes, test baseline is wrong, or SARIF upload fails.

Never infer “no bugs” from cases (2) or (3).

## 5. CodeQL Database and Extraction Quality

CodeQL analyzes a **database** generated by an extractor from source/build, not simple text search. In Java, build/extraction, classpath, generated code, annotations, and dependency resolution determine which entities and calls appear.

### 5.1. Data Layers During Analysis

| Layer | Components | Signals to Verify |
|---|---|---|
| Repository | Commit, branch, source roots | Right version? Multi-module? |
| Build/extractor | Maven/Gradle/Javac, dependencies | Build finished? Generated code extracted? |
| CodeQL database | Entities, AST, methods, calls, flow facts | Do expected classes/methods exist in DB? |
| QL packs | CodeQL libraries and custom query dependencies | Are versions/pack resolution compatible? |
| Custom model packs | Extension rows for library APIs | Loaded and matching right predicates/kinds? |
| Query evaluation | AST/QL predicates, path modules | Compiled, ran, produced expected results? |
| Reporting | BQRS/SARIF, GitHub/code scanning | Ingested, deduped, filtered, suppressed? |

### 5.2. Database Built from the **Right Build**

Illustrative command in a Java lab, assuming a Maven wrapper exists:

```bash
# Use the approved CodeQL CLI/license.
codeql version
codeql database create ./codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"
```

**Note:** `--language` syntax and build-mode capabilities depend on the CLI; check `codeql database create --help` for your pinned version. This example has not been executed and does not prove a DB was created. If the build relies on annotation-processor-generated code, verify it actually appears in the extracted DB. Never run build scripts from untrusted PRs with production tokens or privileged runners.

### 5.3. “Database Created” Does Not Guarantee Completeness

A database can succeed when:

- The build uses a different profile than production.
- A module containing controllers is excluded from the reactor.
- Annotation processing/generation is disabled.
- The classpath lacks dependencies, degrading method resolution.
- Code in another service repo is not analyzed.
- Precompiled libraries retain only signatures or model-provided summaries.
- Kotlin bytecode views/Java AST differ from the expected syntactic source.
- The query pack requires a library version incompatible with the database/CLI.

What to do: run a **smoke query** confirming the types/methods needed by your model are extracted before running security queries.

## 6. Introduction to QL on the Java AST: Structural Queries First

QL queries facts in a CodeQL database. A query can select **AST elements**, filter by method signature, and return locations/messages.

### 6.1. Query Finding Calls to an Internal API

```ql
/**
 * @name Calls to raw SQL application gateway
 * @description Lists uses of the application raw SQL API for review.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id java/example/raw-sql-call
 */
import java

from MethodAccess call
where
  call.getMethod().hasName("executeRaw") and
  call.getMethod().getDeclaringType()
    .hasQualifiedName("com.acme.db", "RawSqlGateway")
select call, "Review this use of RawSqlGateway.executeRaw."
```

This is a **structural candidate query**: it finds calls to the raw SQL API even when the argument is a safe string literal. Therefore, do not assign critical severity or claim user-tainted SQL injection based on it alone.

### 6.2. Why Filtering by Method Name Alone Is Insufficient

```java
class AuditGateway {
    void executeRaw(String message) {
        System.out.println(message);
    }
}
```

If using only `getMethod().hasName("executeRaw")`, the tool may falsely flag `AuditGateway`, even though it only logs. Consider:

- Specific package and declaring type.
- Signature/overload and parameter index.
- Receiver type, interfaces/implementations, and subclasses where appropriate.
- Method modifiers/annotations if they determine semantics.
- Which method the call resolves to in the CodeQL DB.
- Whether wrapper APIs have multiple versions.

Conversely, filtering too strictly to one declaring type can miss overrides/proxies if call resolution or abstractions differ. That is a **model test case**, not a reason to loosen every sink to a bare function name.

### 6.3. `@kind problem` vs `@kind path-problem`

- `problem`: alert attached to a location/condition, common for structural queries.
- `path-problem`: alert with a **source–sink path** described via `PathNode`/`PathGraph` and the matching `select` format.
- Metadata `@id`, `@name`, `@description`, `@problem.severity`, `@precision`, tags, and security severity must fit the goal; many reporting systems use them for classification.

A query that compiles yet has incorrect metadata/path `select` columns may fail to work as expected in reporting/SARIF. Test **query evaluation and report ingestion** separately.

## 7. Dataflow: Passing Values vs. Propagating Untrustworthiness

CodeQL Java/Kotlin provides dataflow/taint libraries. **Dataflow** generally models value-preserving paths, while **taint tracking** also allows propagation through non-value-preserving transforms like string concatenation.

### 7.1. Two Lines of Code with Different Semantics

```java
String a = untrusted;
String b = a;                 // Value-preserving step.
String c = "prefix-" + a;     // Taint may propagate; value changed.
```

A query using `DataFlow::Global<...>` (value flow) may not follow transforms that `TaintTracking::Global<...>` follows. Injection checks usually require **taint tracking**, since user data is often concatenated/formatted/sanitized/cast before reaching a sink.

### 7.2. Local vs. Global

```ql
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

// Illustrative predicate calls only, not a complete query.
// DataFlow::localFlow(sourceNode, sinkNode)
// TaintTracking::localTaint(sourceNode, sinkNode)
```

- **Local dataflow:** stays within one method/callable; typically faster and more precise.
- **Global dataflow:** follows across methods/calls; requires more computation and models.
- **Local taint:** adds non-value-preserving propagation within local scope.
- **Global taint:** spans methods/library summaries per engine/language capabilities.

Global flow does not automatically cross **HTTP/queue microservices** as if everything were one program. Models/schemas/contracts and runtime tests must bridge those boundaries.

### 7.3. What Does a Node Represent?

`DataFlow::Node` is an object in the data graph that can map to an expression or parameter:

```ql
// Common modern APIs:
DataFlow::exprNode(someExpr)
DataFlow::parameterNode(someParameter)

// On a node:
node.asExpr()
node.asParameter()
```

Not every node is an `Expr`. Forcing `source.asExpr()` on a parameter-only node can cause a query to miss paths. To model input parameters of a handler, consider `parameterNode`/framework source classes instead of assuming a call expression.

## 8. Writing a Java Path Query with the Modular API

The modular dataflow API uses the `DataFlow::ConfigSig` signature module with `isSource` and `isSink`, optionally extended with `isBarrier` or `isAdditionalFlowStep`. The sample below directly models our **simulated internal API**. It is a standalone custom query, independent of any model pack file.

### 8.1. QL Source→Sink Example

```ql
/**
 * @name Untrusted input reaches custom raw SQL API
 * @description Tracks input read by the custom gateway into raw SQL.
 * @kind path-problem
 * @problem.severity error
 * @security-severity 8.0
 * @precision medium
 * @id java/example/input-to-raw-sql
 * @tags security external/cwe/cwe-089
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module CustomSqlConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess call |
      call.getMethod().hasName("readParameter") and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("com.acme.web", "InputGateway") and
      source.asExpr() = call
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess call |
      call.getMethod().hasName("executeRaw") and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("com.acme.db", "RawSqlGateway") and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module CustomSqlFlow = TaintTracking::Global<CustomSqlConfig>;

import CustomSqlFlow::PathGraph

from CustomSqlFlow::PathNode source, CustomSqlFlow::PathNode sink
where CustomSqlFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Untrusted HTTP input from $@ reaches raw SQL execution.",
  source.getNode(), "this source"
```

**How to read it:** `isSource` tags the return expression of `readParameter(...)` as untrusted input; `isSink` tags argument 0 of `executeRaw(...)` as the sensitive target; `TaintTracking::Global` searches for taint-propagating paths; `PathGraph` renders each step in the path finding. Must be compiled and tested with a real CLI and CodeQL library version before treating as working code.

### 8.2. Why the Demo Query Is Not a Complete Production Rule

- `getDeclaringType().hasQualifiedName` may miss overrides/interface proxies. Test call resolution with implementation classes.
- Matches only the listed API and method names; other overloads must be checked.
- Does not model sources from `@RequestBody`, headers, path variables, or queue consumers.
- Does not verify whether `InputGateway` actually reads untrusted input in every deployment.
- Does not prove `executeRaw` always executes raw SQL rather than binding parameters internally.
- Does not handle encoding, parameter binding, or context-specific sanitization in other APIs.
- Does not isolate reachable branches/authorization guards or runtime feature flags.
- Does not cross service boundaries/message brokers or missing dependency extractions.
- If built-in queries use an external model different from this query, that model **does not automatically alter** sources/sinks hardcoded inside this query.
- May produce false positives if a flow is infeasible or the source is proven safe under the threat model.

That is why we proceed to **fixture-based query tests** and model reviews.

### 8.3. When to Use `DataFlow::Global` Instead of `TaintTracking::Global`

Use **value-preserving flow** when the question requires knowing whether the *exact value* reaches the destination. Use **taint** when risk persists across transforms like string concatenation or formatting. Broad taint can increase noise, however. Compare both choices using positive and negative fixtures, not simply because taint yields more findings.

## 9. Placing Guards, Barriers, and Custom Flow Steps Properly

Two extension points often mentioned in config:

- `isBarrier(DataFlow::Node node)`: marks a node where propagation stops under a specific hypothesis.
- `isAdditionalFlowStep(DataFlow::Node from, DataFlow::Node to)`: adds an edge missing from the default model.

### 9.1. Risk of Overbroad Barriers

Suppose the code does:

```java
String name = input.readParameter("name");
String normalized = name.trim();       // Not a SQL sanitizer!
sql.executeRaw("... '" + normalized + "'");
```

If a custom model marks `trim()` as a barrier, the query will miss SQLi even when it exists. `trim` only removes leading/trailing whitespace; **it does not make data SQL-safe**.

Another example: `HtmlUtils.htmlEscape(input)` can make sense in an HTML text context, **not for making input safe in a SQL command**. Sanitizers must match the exact **risk kind/context**, not merely a safe-sounding function name.

### 9.2. Stopping Taint via Parameter Binding Is a Sink/API Property

For `executePrepared("... ?", name)`, turning the value into a **bound parameter** keeps it out of SQL syntax. Do not write a global barrier for any `String` passed to `executePrepared` and assume that variable is clean if later used in raw SQL or HTML. A better model usually **does not treat the bound-value argument of a prepared API as a SQL syntax sink**.

### 9.3. Do Not Create Edges A→B Just Because Variables Share a Name

A `summaryModel` or `isAdditionalFlowStep` states that a method's input can reach its output. Add edges only with evidence from the implementation/contract. Adding “every argument→every return” across entire classes can explode false positives and compute costs.

### 9.4. Barriers Differ from Guards

A boolean validator like `isSafeIdentifier(x)` only blocks a path **if control flow guarantees** that path always passes validation before the sink. Do not treat it as a value-transforming sanitizer. `barrierGuardModel`/guard modeling has branch- and framework-specific semantics; test both condition branches (`true`/`false`), exception paths, and bypasses.

## 10. Writing Models for External Libraries Without Source: Data Extensions

When an API lives in a dependency without implementation source, **data extensions** can supply models to CodeQL libraries/queries supporting extensible predicates. Official Java/Kotlin docs currently present the format as **JSON or YAML** and note that model customization APIs may evolve while in beta; versions and schemas must be pinned, tested, and reviewed.

### 10.1. Common Model Types in Java/Kotlin

| Predicate (Concept) | Purpose | Risk If Wrong |
|---|---|---|
| `sourceModel` | Identifies methods/APIs producing tainted data | Missing sources cause false negatives |
| `sinkModel` | Identifies locations using input dangerously | Missing sinks cause FNs; overbroad sinks cause FPs |
| `summaryModel` | Models flow through libraries without visible bodies | Missing edges cause FNs; extra edges cause FPs |
| `barrierModel` | Stops dataflow at true sanitizing APIs | False barriers mask vulnerabilities |
| `barrierGuardModel` | Guard blocking taint conditionally | Wrong branch models cause FNs/FPs |
| `neutralModel` | Marks neutral/overrides certain auto-generated summaries per current mechanism | Can disable needed summaries if misapplied |

Distinguish **results from standard queries consuming models** from **custom queries writing their own `isSource`/`isSink`**: the two configuration paths do not merge automatically unless wired together in the QL library.

### 10.2. Java Models-as-Data Schema

In Java/Kotlin docs, data extensions use `extensions` containing objects with `addsTo.pack` and `addsTo.extensible`; `data` is a list of tuples with exact column counts. Currently documented signatures are:

```text
sourceModel(package,type,subtypes,name,signature,ext,output,kind,provenance)
sinkModel(package,type,subtypes,name,signature,ext,input,kind,provenance)
summaryModel(package,type,subtypes,name,signature,ext,input,output,kind,provenance)
barrierModel(package,type,subtypes,name,signature,ext,output,kind,provenance)
barrierGuardModel(package,type,subtypes,name,signature,ext,input,acceptingValue,kind,provenance)
neutralModel(package,type,name,signature,kind,provenance)
```

**Do not copy these tuples verbatim into JavaScript/Python model packs:** other languages have different predicate schemas. In Java/Kotlin, `Argument[0]` means the first argument (index 0); `Argument[this]` is the receiver; `ReturnValue` is the return value. Type signatures use normalized names per parser/modeling rules and must be verified against actual overloads/generics/varargs.

## 11. Data-Extension Sources and Sinks for Internal APIs

The example below follows **CodeQL Java/Kotlin** data-extension structure with two model types. It shows how to extend queries supporting `sourceModel`/`sinkModel` predicates, unlike manually writing `isSource`/`isSink` in Section 8's query.

### 11.1. File `models/acme-apis.yml` (Template to Verify with Real CodeQL CLI)

```yaml
extensions:
  - addsTo:
      pack: codeql/java-all
      extensible: sourceModel
    data:
      - ["com.acme.web", "InputGateway", true,
         "readParameter", "(String)", "",
         "ReturnValue", "remote", "manual"]

  - addsTo:
      pack: codeql/java-all
      extensible: sinkModel
    data:
      - ["com.acme.db", "RawSqlGateway", true,
         "executeRaw", "(String)", "",
         "Argument[0]", "sql-injection", "manual"]
```

### 11.2. Reading Each Column of the Source Model

| Column | Value in Example | Meaning |
|---|---|---|
| `package` | `com.acme.web` | Java package declaring the API |
| `type` | `InputGateway` | Class/interface containing the method |
| `subtypes` | `true` | Whether the model applies to overrides per current schema |
| `name` | `readParameter` | Method name |
| `signature` | `(String)` | Parameter types, must match overload |
| `ext` | `""` | Reserved extension field per schema, blank here |
| `output` | `ReturnValue` | Method return value is the source |
| `kind` | `remote` | Threat model associated with remote user input |
| `provenance` | `manual` | Manually authored/reviewed model |

**Do not equate `true` with “any method named `readParameter` is a source.”** It governs overrides/subtypes of the identified method; package/type/signature and query runtime still determine whether the model applies.

### 11.3. Reading the Sink Model

| Column | Value | Meaning |
|---|---|---|
| `package/type` | `com.acme.db` / `RawSqlGateway` | API being modeled |
| `name/signature` | `executeRaw` / `(String)` | Identifies overload |
| `input` | `Argument[0]` | First raw SQL parameter |
| `kind` | `sql-injection` | Sink kind consumed by relevant injection queries |
| `provenance` | `manual` | Origin of the model |

A SQL injection sink must be a place where input **genuinely enters SQL syntax**. If `executeRaw` actually prepares statements and binds values, this model creates false positives; if `executePrepared` internally concatenates strings dangerously, it also needs separate review.

### 11.4. Critical Integration Limitations

**A data-extension row is not a magic hook for every QL query.** Applying a model requires:

1. Extension targets the right pack/library version (here `codeql/java-all`).
2. The CodeQL workflow actually loads/applies the model pack.
3. The selected query **consumes the corresponding library/predicate/threat model**.
4. Calls in the database match package/type/method/signature and dispatch assumptions.
5. No other barrier/flow semantics block or hide the result.
6. The model does not suffer version mismatches, errors, or silent skipping during scan.

If your custom query only says:

```ql
predicate isSource(DataFlow::Node src) {
  src.asExpr() instanceof StringLiteral
}
```

then adding `sourceModel(..., remote, ...)` **will not change that query's sources**. You must use compatible QL API/model classes or configure sources in your custom config so the query reads the model.

## 12. Modeling Flow Through Dependencies: `summaryModel`

A dependency might provide a wrapper:

```java
// Simulated API of an externally built/packaged library.
package com.acme.text;

public interface TextTransforms {
    String normalize(String value);
}
```

If CodeQL cannot see the implementation and lacks a summary, the analyzer may **lose the taint path** when data passes through `normalize`. A semantically accurate summary for ordinary `trim`/normalize methods can propagate taint from argument to return.

### 12.1. Additional Model File

```yaml
extensions:
  - addsTo:
      pack: codeql/java-all
      extensible: summaryModel
    data:
      - ["com.acme.text", "TextTransforms", true,
         "normalize", "(String)", "",
         "Argument[0]", "ReturnValue", "taint", "manual"]
```

With `summaryModel`, the tuple specifies **input** and **output**. `taint` indicates untrustedness persists through a transform that does not preserve exact value. This models **methods verified not to eliminate risk**, rather than blindly assuming every normalize function preserves taint.

### 12.2. How to Verify Paths Through Wrappers

```java
String value = input.readParameter("name");
String normalized = transforms.normalize(value);
sql.executeRaw("... '" + normalized + "'");
```

Perform paired runs/fixtures on the same version:

- **Without model:** record whether a finding/path appears.
- **With `summaryModel`:** record whether the path through `normalize` appears.
- **Safe negative:** `executePrepared("... ?", normalized)` still must not alert as a raw SQL sink.
- **Wrong API negative:** `SafeTextTransforms.normalize` is not pulled in if outside the target type.

If there is no difference before and after adding the model, do not assume the model is unnecessary: the analyzer may already have a default flow summary, source implementation may be extracted, or the model pack may not have loaded. Inspect logs and query debug outputs to know.

### 12.3. Receiver and Container Semantics

Not every method propagates taint from argument 0 to return. With `instance.method(arg)`, some flows come from the **receiver** (`Argument[this]`); collections, streams/lambdas, optionals, and maps may use access paths like `Element`/`Parameter`/`ReturnValue`. Never use a blanket “all parameters → all outputs” rule to fake every dependency.

## 13. `barrierModel`, `barrierGuardModel`, and `neutralModel` Require Extreme Caution

### 13.1. Barrier: Only When Real Protection Exists for the Risk Kind

A barrier model can fit when an API strips potentially harmful data **for a specific weakness type**. An example documented for CodeQL Java is `File.getName()` as a barrier for a class of **path injection** per file-name semantics, not as a general SQLi or XSS barrier.

If you model:

```text
Input: untrusted URL parameter
  → htmlEscape
  → raw SQL sink
```

then `htmlEscape` does **not** mean SQL injection is prevented. A global barrier model can cause security queries to miss vulnerabilities.

### 13.2. Guard Model: Boolean Results and Branch-Specific Semantics

Consider an API:

```java
if (SafePathChecker.isApprovedRoot(userPath)) {
    fileStorage.read(userPath);
}
```

Treat this as a guard only when:

- The check genuinely validates root/symlink/traversal per threat model.
- `true/false` branch directions match.
- No aliasing/mutation occurs between validation and use (TOCTOU).
- Exceptions, nulls, encodings, and normalized paths are handled.
- Both bypass negative fixtures and safe positive tests exist.

A boolean `isApprovedRoot` cannot be trusted merely for its method name. `barrierGuardModel` includes `acceptingValue` and `input` columns in its schema; verify branch semantics using fixtures **on the engine/version in use**.

### 13.3. Neutral Model: Overriding Untrusted Auto-Summaries

Per Java docs, `neutralModel` indicates an API is flow-neutral and in certain cases **a manual neutral model overrides generated summaries**. This intervention can **sever taint paths** that would otherwise be inferred automatically. Source code/API contracts and proof fixtures are mandatory.

### 13.4. Mandatory Tests Before Promoting Barriers/Neutrals to Production

| Test | Meaning |
|---|---|
| Unsafe input bypassing sanitizer/guard | Query must find path to sink |
| Safe input passing valid sanitizer | Query should not alert under that claim |
| Wrong-context sanitizer (HTML escape for SQL) | **Must still report SQLi** |
| Guard with inverted condition | Unsafe path must not be hidden |
| Guard mutates value without canonicalization | Must not silently pass |
| Alias/callback transforms after guard | Re-trace dataflow and state |
| Model version changes | Must not make positive fixtures vanish |

If adding a model makes **every alert disappear**, treat it as a serious investigation signal, never assuming “false positives were fixed.”

## 14. CodeQL Model Packs: Packaging and Loading into Query Analysis

A data-extension YAML does not apply automatically if the workflow does not load it. **Model packs** differ from **query packs** in purpose and metadata.

### 14.1. Query Pack vs. Model Pack

| Property | Query Pack | Model Pack |
|---|---|---|
| Contains | `.ql`/`.qll`, query suites, metadata | Data extensions `.yml`/`.json` |
| Purpose | Defines questions and finding rules | Adds facts about APIs/frameworks for compatible queries |
| Dependencies | Usually depends on CodeQL libraries/query packs | Under current pack conventions, model packs do not declare dependencies |
| Mechanism | CLI compiles/evaluates queries | Data extensions inject into target library extensible predicates |
| Testing | `codeql test run` with fixtures + expected | Model loading + queries/tests + path assertions |
| Primary risks | Faulty queries, FP/FN, metadata/reporting | Signature/pack mismatch, wrong models, broken/overextended dataflow |

### 14.2. Illustrative Model Pack Structure

```text
codeql-models/
  qlpack.yml
  models/
    acme-apis.yml
    acme-transforms.yml
```

A `qlpack.yml` can include these fields:

```yaml
name: acme/security-api-models
version: 0.1.0
library: true
extensionTargets:
  codeql/java-all: "~1.2.3"
dataExtensions:
  - models/**/*.yml
```

**Important:** `~1.2.3` is a **fictional version range illustrating structure**, not the `codeql/java-all` version used by an actual project. Retrieve the pack version from your dependency graph/lockfile and configure a compatible range. If the target range mismatches, extensions will not apply to queries even with valid YAML. A model pack may list multiple extension targets depending on docs/versions.

### 14.3. Loading a Model Pack into Analysis

The CodeQL CLI can accept model packs when analyzing a database:

```bash
# Illustrative command; pack names/versions are fictional and require an appropriate environment.
codeql database analyze ./codeql-db-java \
  acme/security-queries@0.1.0 \
  --model-packs=acme/security-api-models@0.1.0 \
  --format=sarif-latest \
  --output=artifacts/custom-model-results.sarif
```

The command only works when both query/model packs exist, versions align, registry/search path access is configured, licenses permit, and the database is valid. Run `codeql database analyze --help` on your pinned CLI to confirm exact options.

### 14.4. Do Not Assume Every Custom Query Consumes Model Packs the Same Way

If Section 8's custom query manually matches `InputGateway.readParameter` and `RawSqlGateway.executeRaw`, it can find the path **even without a model pack**, depending on CodeQL extraction/flow. If built-in Java SQL injection queries consume data-extension models, results may appear once the model pack loads. Hence **two test suites** are needed:

1. **Custom QL query test:** does the self-defined source/sink query work right?
2. **Model integration test:** does the model pack actually change flow paths in supported built-in queries?

If you want custom queries to use models-as-data, design QL to reference the library's supported extensible predicates/source–sink abstractions; do not assume they automatically attach to every `isSource`.

## 15. Test Case Matrix: Queries and Models Must Be Tested on Unsafe and Safe Paths

A test suite containing only `unsafe()` detections can still suffer heavy false positives. Conversely, `safe()` staying silent might happen because the scanner **is broken**.

### 15.1. Test Matrix for the SQL Input Model

| Case | Code Fixture | Expected for `input-to-raw-sql` Query | Fault Class Caught |
|---|---|---|---|
| `T01` | Direct source→`executeRaw` | `DETECT` | Basic source/sink |
| `T02` | Source→SQL concat→`executeRaw` | `DETECT` | Non-value-preserving taint |
| `T03` | Source→same-file helper→sink | `DETECT` if global flow required | Interprocedural |
| `T04` | Source→cross-file helper→sink | `DETECT` if capability required | Cross-file |
| `T05` | Source→dependency `normalize`→sink | `DETECT` when summary valid | Missing library flow |
| `T06` | Source→proper `executePrepared` | `NO_DETECT` | FP from overbroad sink model |
| `T07` | `executeRaw` with constant literal | `NO_DETECT` under taint claim | Source FP |
| `T08` | `AuditGateway.executeRaw` | `NO_DETECT` | Type/name collision |
| `T09` | Overloaded `executeRaw(String,Options)` | Review policy and model separately | Method signature |
| `T10` | Interface override/proxy | `DETECT` if model commits to support | Dispatch/type resolution |
| `T11` | Different source like `readHeader` | `NOT_APPLICABLE` or `DETECT` if modeled | Source inventory |
| `T12` | HTML escaping before raw SQL | `DETECT` | Invalid sanitizer barrier |
| `T13` | Safe typed SQL builder | `NO_DETECT` if genuinely bound | Safe control |
| `T14` | Code outside extracted database | `INCONCLUSIVE`, **not PASS** | Extraction coverage |
| `T15` | Model pack not loaded | `INCONCLUSIVE` integration | Config/pack loading |
| `T16` | Wrapper via queue/another service | `NOT_COVERED` unless supplemental model/test exists | Service boundary |

Expectations must be reviewed against **vulnerability claims and tool capabilities**, never assigning `DETECT` to impossible paths just to turn more tests green.

### 15.2. Matrix for API Authorization Differs from SQLi

An API like `DocumentRepository.findById(id)` is not a vulnerability by itself. If the caller is an authenticated `VIEWER` without owner/tenant checks, **BOLA** risk may exist. A QL query finding calls to `findById` helps review, yet:

- Guards may exist in another service/filter/aspect.
- Shared/public/granted access may be legitimate.
- A tenant admin may outrank an owner.
- IDs may be unguessable, yet authorization must still be verified.
- Queries do not inherently know database policies/RLS or runtime principals.

Create a **structural review query** with suitable severity and **A/B API regression tests** to verify policy. Do not write a model declaring “every `findById` is a BOLA sink” and mark everything critical.

## 16. Setting Up Versioned Query Packs and Test Packs

The goal is separating **logic that runs against projects** from **fixture code used to test queries**, never placing test sources beside production code as a deployable dependency.

### 16.1. Reference Structure

```text
custom-codeql/
  queries/
    qlpack.yml
    InputToRawSql.ql
    RawSqlUsage.ql
  tests/
    qlpack.yml
    InputToRawSql/
      InputToRawSql.qlref
      InputToRawSql.expected
      com/acme/web/InputGateway.java
      com/acme/db/RawSqlGateway.java
      com/acme/app/OrderSearchService.java
    RawSqlUsage/
      RawSqlUsage.qlref
      RawSqlUsage.expected
      Test.java
  models/
    qlpack.yml
    models/
      acme-apis.yml
      acme-transforms.yml
```

This is an **illustrative diagram**; this document does not create these files. Adapt paths/pack resolution to your organization's CodeQL setup.

### 16.2. Query Pack `qlpack.yml`

```yaml
name: acme/security-queries
version: 0.1.0
dependencies:
  codeql/java-all: "*"
```

`"*"` only **illustrates the dependency relationship**. In real CI, use approved versions/ranges and controlled lockfiles; never rely on unverified `latest`. For query packs using standard query helpers, different dependencies may be required by imported modules; check `codeql pack install` and compilation.

### 16.3. Test Pack `qlpack.yml`

```yaml
name: acme/security-query-tests
dependencies:
  acme/security-queries: 0.1.0
extractor: java-kotlin
tests: .
```

Per current CLI docs, a test pack specifies the **extractor** to create databases from fixture files, and tests can reference queries from another pack via `.qlref`. Resolving local dependencies may require `--search-path`; if a pack is not published/installed, configure directory paths so CodeQL finds it.

### 16.4. `.qlref` Points to the Actual Query

Contents of `tests/InputToRawSql/InputToRawSql.qlref`:

```text
InputToRawSql.ql
```

Paths resolve relative to the **root of the referenced query pack**, not arbitrarily from the current shell directory. `.qlref` and `.expected` share the same basename; the query file may reside in another pack when referenced correctly.

## 17. Writing Fixtures So Query Tests Catch Real Bugs

### 17.1. Positives and Negatives Coexist

A Java test deliberately includes both unsafe and safe methods to distinguish behavior:

```java
package com.acme.app;

import com.acme.web.InputGateway;
import com.acme.db.RawSqlGateway;

public class QueryFixture {
    private final InputGateway input;
    private final RawSqlGateway db;

    public QueryFixture(InputGateway input, RawSqlGateway db) {
        this.input = input;
        this.db = db;
    }

    public void unsafeDirect() {
        String q = input.readParameter("q");
        db.executeRaw("SELECT * FROM orders WHERE id = '" + q + "'");
    }

    public void safePrepared() {
        String q = input.readParameter("q");
        db.executePrepared(
            "SELECT * FROM orders WHERE id = ?", q);
    }

    public void safeConstant() {
        db.executeRaw("SELECT id FROM orders LIMIT 1");
    }
}
```

Fixtures **are never deployed**; they are test code for the static analyzer. If the CodeQL test extractor requires source stubs/interface definitions, place them in the same test directory. Add cross-file, wrapper, overload, and invalid-sanitizer tests as well.

### 17.2. Choosing Appropriate Expectations

| Method | Expected for QL Taint Query | Explanation |
|---|---|---|
| `unsafeDirect` | 1 finding at `executeRaw` | User input concatenated into SQL |
| `safePrepared` | 0 findings on raw SQL query | Bound parameter, not using raw sink |
| `safeConstant` | 0 findings under taint claim | No untrusted source |
| `unsafeViaWrapper` | 1 if global/library flow required | Model propagation |
| `unsafeViaDifferentService` | Do not force statically; needs contract/integration | Cross-service gap |

Never keep an `.expected` file simply because the CLI generated it if the CLI is missing a vulnerability. Reviewers must establish **ground truth** from the fixture code first.

### 17.3. Do Not Use “No Alerts” as the Sole Capability Test

If QL fails to compile or matches no files, a negative test might still falsely “PASS” if the test runner is misconfigured. Every model/query must have at least one **known-vulnerable positive fixture**, one **safe fixture**, and one **near-miss/type-confusion fixture**.

## 18. `codeql test run`, `.actual`, `.expected`, and `test accept`

The CodeQL CLI includes a framework to test queries by creating a test database, evaluating queries, and comparing actual results with expected ones. This is the core regression layer for **custom queries**.

### 18.1. Running the Test Pack

```bash
# In the root of the hypothetical query/test workspace.
codeql version

# In the directory containing qlpack.yml needing dependencies:
cd custom-codeql/tests
codeql pack install

# Then invoke inside the test pack or specify explicit path:
codeql test run InputToRawSql
```

Depending on whether query packs are published/in a registry, `--search-path` may be needed to locate local packs. In real runs, check `codeql test run --help` and pin versions; do not treat pseudo-directories in documentation as existing files.

### 18.2. What Happens When a Test Runs?

1. CodeQL locates `.ql`/`.qlref` and fixture source files.
2. Creates a test database with the extractor (e.g., `java-kotlin`).
3. Compiles queries and resolves dependencies.
4. Evaluates queries on the fixture database.
5. Writes `.actual` results if needed and compares against `.expected`.
6. Reports pass/fail and can retain the test DB for debugging.
7. On failure, diffs between expected/actual reveal extra/missing findings or changed messages/locations.

**Never infer test PASS from commands that were never run.** In this lesson, `.expected` and `.actual` files are only described as expected tool outputs and have not been created in this workspace.

### 18.3. Creating `.expected` Properly

In query tests, output may include locations and messages; path queries also include select/path schemas. A reliable workflow:

- First visually determine and review **how many findings and on which methods** should appear.
- Run `codeql test run`, then read `InputToRawSql.actual`.
- Compare paths/query results against ground truth and fixture IDs.
- Once actual is **correct**, copy/approve `.expected` in CodeQL format.
- Re-run `codeql test run` and require a PASS exit code.
- If queries/models are edited, tests must FAIL whenever behavior diverges from expectations.

Conceptual output example (not a verbatim valid `.expected` file):

```text
Test: InputToRawSql
Expected:
  unsafeDirect      → 1 SQL-taint alert
  safePrepared      → 0
  safeConstant      → 0
Actual:
  ... read from .actual after running codeql test run
Verdict before execution: NOT_RUN
```

### 18.4. `codeql test accept` Can Mask Regressions

`codeql test accept` updates expected outputs from actuals for failing tests; convenient after **reviewing** intentional logic changes, yet capable of “legitimizing” false negatives.

```bash
# Use ONLY after reviewing the .actual/.expected diff.
codeql test accept InputToRawSql

# Always re-run tests after accepting.
codeql test run InputToRawSql
```

**Wrong:** Rule upgrade drops `unsafeDirect`; CI test FAILS; developer clicks `test accept` to set 0 expected, then treats the vulnerability as fixed.

**Right:** Reviewer investigates why the finding vanished, fixes query/model/extraction, or updates fixtures **when actual semantics legitimately changed**. `test accept` updates a baseline; it is not security verification.

### 18.5. Query Tests and Model Integration Tests Differ

A query test matching sources/sinks directly in QL can PASS **even when the model pack never loaded**. Therefore, if the goal is a custom model extending a **standard SQLi query**, a separate integration test is required:

- Baseline on the same database and query pack, **without the model pack**.
- Run on the same database/query **with the model pack**.
- Inspect output/path diffs across positive/negative fixtures.
- Confirm data extensions loaded and `remote`/`sql-injection` kinds match.
- Alert if expected changes are absent or broad false positives appear.
- Never compare two runs on different CodeQL CLI/pack versions and attribute every difference to the model.

## 19. Command Flow for Running Custom Queries on a Real Database

### 19.1. Illustrative CLI Sequence

```bash
# Requires a pre-licensed/configured CodeQL CLI environment.
codeql version

# Run inside the appropriate custom query pack directory:
codeql pack install

# Create CodeQL database matching Java build/source:
codeql database create ./codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"

# Analyze with query pack; pack names/versions are examples:
codeql database analyze ./codeql-db-java \
  acme/security-queries@0.1.0 \
  --format=sarif-latest \
  --output=artifacts/custom-queries.sarif
```

No commands were executed while authoring this lesson. Query packs must resolve from CI registries/search paths; build commands must fit the repo. `--model-packs` (see Section 14) may be needed for data extensions. Check `--help` on your actual CLI for option placement and version-specific behavior.

### 19.2. Distinguishing Evaluation Outputs

- **BQRS:** raw query results; suited for debugging QL, not equivalent to an interpreted security report.
- **SARIF:** interchange format for alerts/paths/metadata; uploadable to platforms when approved.
- **Code scanning dashboard:** applies filters, baselines/branches/dedup/suppressions; not identical to a raw run.
- **Test `.actual`:** query test fixture output; not a production scan.
- **Logical finding:** organizational triage entity with root cause and remediation state.

Never use “no alerts on the dashboard” to conclude a query did not match: upload failures, metadata, suppressions, branch selection, or code scanning licenses can hide results.

### 19.3. SARIF Outputs May Contain Sensitive Data

Paths, messages, source/sink traces, and snippets can reveal architecture or source code. For `RESTRICTED` repos, protect CodeQL DBs, BQRS/SARIF, query outputs, and CI artifacts per **data classification/retention policy**; never upload to SaaS without approval.

## 20. Reading Path Queries During Triage: From Finding to Root Cause

A path problem can display:

```text
SOURCE
  InputGateway.readParameter("name") : ReturnValue
    ↓ assignment to name
    ↓ String concatenation into SQL text
    ↓ argument 0 of RawSqlGateway.executeRaw
SINK
  raw SQL query is executed
```

### 20.1. Verification Questions

1. Does the source genuinely fetch untrusted data across an HTTP/tenant boundary?
2. Does the data path pass through a transformation/sanitizer the query failed to understand?
3. Does the sink actually use the value as SQL syntax rather than parameter binding?
4. Are there guards/control-flow conditions that make the path unreachable?
5. Is this a false positive from same-name overload/interface misresolution?
6. Is this code actually built/deployed, or dead/generated code?
7. Is the root cause in API design (raw SQL wrapper permitting concatenation) or at the callsite?
8. Do multiple observations share the same root cause?
9. Are route/runtime tests needed to demonstrate exploitability in a lab?
10. Can it be fixed by switching to parameterized queries?

**Risk evidence is a combination:** CodeQL path + source review + fix + tests. A query path does not mean an exploit succeeded.

### 20.2. False Positives Can Originate from Models

If `executeRaw` inside a test harness only logs the query without calling a DB, the sink model is overbroad for test-only implementations; triage the rule/location and refine type/scope or classify separately. Conversely, if a sanitizer is mis-modeled by CodeQL and hides a path, that is a **model-induced false negative**.

### 20.3. Fix Properly Rather Than Silencing Queries

```java
// Unsafe:
sql.executeRaw("SELECT * FROM orders WHERE name = '" + name + "'");

// Safer for a value parameter, assuming proper prepared semantics:
sql.executePrepared(
    "SELECT * FROM orders WHERE name = ?", name);
```

After the fix:

- Source/owner review confirms raw concatenation was removed.
- Query tests still detect the unsafe positive fixture, while safe fixtures stay quiet.
- CodeQL scans source on the comparable commit/model/ruleset.
- Integration tests confirm the query binds data without exposing SQLi.
- If staging DAST runs, send benign inputs to check in-scope behavior.
- Never disable sink models, add unreasoned suppressions, or merely update `.expected` to look clean.

## 21. Diagnosing When Queries/Models Miss Taint Paths

A “0 findings” report can reflect an absence of vulnerabilities, **or** an error at the extraction/model/evaluation/reporting layer. Check in order of what is easiest to prove.

### 21.1. Quick Diagnostic Table

| Symptom | Possible Cause | How to Check | Provisional Verdict |
|---|---|---|---|
| QL compile error | Imports/modules/APIs incompatible with CodeQL version | `codeql query compile`/`test run` logs | `QUERY_INVALID` |
| No `executeRaw` call in DB | Build/source module unextracted | AST exploration/smoke structural query | `DATABASE_INCOMPLETE` |
| Call exists but no source | Wrong type/signature, `readParameter` overload | Query listing method signatures | `MODEL_SOURCE_GAP` |
| Source/sink exist yet flow breaks at helper | Missing summary/propagation | Same-file vs wrapper positive fixtures | `FLOW_MODEL_GAP` |
| Sink also flags prepared API | Overbroad sink name match | Restrict type/signature/argument | `FALSE_POSITIVE_CANDIDATE` |
| Data extension written yet findings unchanged | Model pack unloaded, wrong target version/threat kind, built-in query does not consume | Compare same DB/query with/without model | `MODEL_INTEGRATION_UNVERIFIED` |
| `.expected` mismatch | Query regression or changed baseline | Review `.actual` and diff | `QUERY_TEST_FAILED` |
| CLI returns BQRS yet dashboard is empty | SARIF metadata/interpret/upload/filter issue | Query output vs interpreted report | `REPORT_INGESTION_FAILED` |
| All positive fixtures stay silent | Test DB/pack/query misconfiguration | Minimal direct flow and AST smoke | `INCONCLUSIVE_COVERAGE` |
| Only a cross-service scenario missing | Static analysis does not bridge runtime service boundaries | Service contracts + API tests | `CROSS_SERVICE_GAP` |

### 21.2. Step 1 — Confirm Exact Types/Calls

Before debugging global taint, use a **simple AST query** to list method calls. If `InputGateway` and `RawSqlGateway` are invisible in the database, editing `isAdditionalFlowStep` will solve nothing.

A debug QL sample:

```ql
import java

from MethodAccess call
where call.getMethod().hasName("readParameter")
   or call.getMethod().hasName("executeRaw")
select call, call.getMethod().getDeclaringType().toString()
  + "." + call.getMethod().getName()
```

This is a **debug** query, not a security alert. You can add package/signature/parameter lists per QL API version. Results show whether the API resolves to an interface or implementation and which overloads exist.

### 21.3. Step 2 — Separate Source/Sink from Dataflow

- **Source-only query:** returns expressions matched by `isSource`.
- **Sink-only query:** returns arguments matched by `isSink`.
- **Flow query:** run only after both sets above are accurate.
- **Path query:** displays steps to locate where propagation stops.
- **Model integration:** verify the model pack with standard queries only after standalone QL queries work.

If sources/sinks are not recognized, you cannot conclude “global taint engine lacks support.”

### 21.4. Step 3 — Check Flow Summaries Controlledly

For `TextTransforms.normalize`, build four fixtures:

```text
F1: input.readParameter → executeRaw               (direct)
F2: input.readParameter → String.concat → executeRaw
F3: input.readParameter → normalize → executeRaw   (dependency)
F4: input.readParameter → normalize → executePrepared
```

When the model is right, F3 should detect while F4 emits no SQLi finding. If F3 is lost while F1/F2 match, check model loading/types/summaries. If F4 alerts, the model or sink is too broad.

### 21.5. Step 4 — Check the Remote Threat Model

`sourceModel(..., "remote", "manual")` uses a kind tied to supported threat models. Threat model configuration can include or exclude source groups. If a team changes threat model policies, alert counts shift without code changes. Record the **active threat model**, query pack/CLI version, and actual model rows in evidence. Never interpret disappearance as a code fix.

### 21.6. Step 5 — Check Overloads, Generic Signatures, and Nested Types

API models must match signatures after model type normalization rules. For instance:

```java
String readParameter(String name);
String readParameter(String name, String defaultValue);
void executeRaw(String sql);
void executeRaw(String sql, QueryOptions options);
```

A tuple signature `(String)` does not automatically cover `(String,String)`. For inner classes, type names in the model schema may use `$`; generics undergo erasure per rules. Test each important overload and avoid dangerous wildcards without clear semantics.

## 22. From One API to Many Sources/Sinks: Building an Inventory

Real APIs do not stop at `readParameter`. Spring and microservice apps have diverse entrypoints and operations.

### 22.1. Source Inventory

| Source | Example | What Needs Modeling? |
|---|---|---|
| HTTP query parameter | `@RequestParam` / `getParameter` | Remote source on parameter/return |
| HTTP path variable | `@PathVariable` | Remote source with typed parameter |
| JSON request body | `@RequestBody` / DTO fields | Property/field/container paths |
| Header/cookie | `@RequestHeader` / cookie accessors | Specify trust boundary |
| Multipart filename | Upload metadata | Filename/path injection risk |
| Queue message | Event consumer callback | Remote source only if threat model fits |
| Database value | Cached/stored untrusted data | Local/database source if policy enables |
| Env/config | `System.getenv` | Not remote by default; risk is context-dependent |
| Browser origin/query data | JS/TS URL/DOM APIs | Source in JS/TS language; different schema from Java |
| Internal trusted constant | Enum/literal | Do not treat as remote source without evidence |

A source may be trusted in one microservice yet untrusted in another when trust boundaries shift. Avoid treating “HTTP = remote, database = trusted” as an absolute rule.

### 22.2. Sink Inventory

| Sink | Example | Risk | Semantics to Verify |
|---|---|---|---|
| Raw SQL | `executeRaw(sql)` | SQL injection | Raw SQL syntax vs bound value |
| Process execution | `exec(command)` | Command injection | Argument array vs shell |
| URL fetch | `httpClient.fetch(url)` | SSRF | Redirects/DNS/allowlists |
| File read/write | `storage.read(path)` | Traversal | Canonicalization, permissions |
| Template HTML | `renderRaw(html)` | XSS | Escaping/HTML/JS context |
| Redirect | `redirect(url)` | Open redirect | Relative/external URL policy |
| Log formatting | `logger.warn(text)` | Log injection | Structured logging/encoding |
| Reflection/deserialization | `deserialize(blob)` | Gadget/policy risks | Trusted types/allowed classes |
| Custom authorization | `loadById(id)` | BOLA candidate | Caller, owner, tenant, grants |

**One sink model per specific risk class**; there is no “every method taking String is a sink.” If a wrapper API has both raw and prepared modes, distinguish the exact overload/flag.

### 22.3. Summary Inventory

For dependencies without source:

- Do `decode` or `normalize` preserve taint for the risk kind?
- How do `map/filter/flatMap` pass values into callbacks and returns?
- Do setters copy input into receiver fields?
- How do containers like `Map.put`/`get` route data from keys/values to outputs?
- Do serializers/deserializers change format while preserving untrusted content?
- Which methods return only constants, unaffected by inputs?
- Which methods throw exceptions or always reject invalid values?

Every summary requires **implementation-level evidence or a reviewed contract**, never assuming “any helper copies taint.”

## 23. Auth/Authorization: Example of CodeQL Model Limitations

A reviewer wants to write a rule for:

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/documents/{id}")
public DocumentView document(@PathVariable String id) {
    return documentService.findById(id);
}
```

The risk is **reading another user's private document within the same role**, not simply “HTTP id reaches findById.” A CodeQL query can detect:

- Entry points with user-controlled IDs.
- `findById` calls whose source depends on requests.
- Absence of certain common guard patterns.
- Methods executing data access.

Yet confirming a BOLA bug requires knowing **owner/tenant/share grant policies, method/filter security, repository predicates, DB row-level security, and runtime principals**.

### 23.1. Do Not Model “hasRole” as a Sanitizer for Object IDs

`hasRole("VIEWER")` may verify function-level permission, yet it **does not** check whether VIEWER A owns document B. Writing a barrier model declaring “every method with `@PreAuthorize` is safe” will hide BOLA vulnerabilities.

### 23.2. Placing QL Review Queries and Runtime Regression Tests Side by Side

```text
CodeQL review candidate:
  HTTP-controlled document ID
    → repository lookup without obvious scoped predicate
  Verdict: REVIEW_REQUIRED, not automatically exploitable.

DAST/API test:
  A and B: same role, same tenant, different private objects.
  B→B: ALLOW (object exists).
  A→B: DENY; no private payload.
  A→shared B: ALLOW only if grant READ.
  A→B update: DENY + no side effect.
  Verdict: policy-based security assertion.
```

Authenticated ZAP scans help test routes/sessions and certain dynamic flaws, yet generic scanners do not know ownership policies. Custom queries improve finding **candidate codepaths**, while API tests verify **actual executed behavior**.

## 24. Comparing CodeQL and Semgrep Customization in the Same Lab

| Need | CodeQL | Semgrep | DAST/ZAP |
|---|---|---|---|
| Find calls to `executeRaw` | QL AST query | Structural pattern | No source code visibility |
| Track untrusted source→sink | DataFlow/taint config + models | Taint rules per engine/mode | Triggers inputs at runtime |
| Custom library model | Data extensions/QL libraries | Custom source/sink rules, configs | Does not directly model static libraries |
| Check cross-method call chain | Global dataflow per extractor/models | Depends on engine/mode and language | Observes runtime routes |
| Measure false positives | QL positive/negative fixtures + triage | Rule test fixtures + triage | Behavioral assertions |
| Measure parser/scan coverage | Database/extractor/query pack logs | Scanned/skipped rules/parser logs | Scope/crawler/auth/route coverage |
| Check Spring ownership | Candidate code review | Candidate rule | A/B API security regressions |
| Check actual ingress config | IaC source query if present | Config rules | Final HTTP response |
| Remediation action | Code review + retest custom query | Comparable scan + tests | Retest on exact build |

**Never sum raw alerts from both scanners and call that the vulnerability count.** A single logical issue can produce two observations; unify by root cause, severity, and evidence on the same commit/build.

### 24.1. A Sensible Quality Gates Policy

```text
SAST CodeQL:
  query and model regression tests PASS
  database extraction/critical source coverage PASS
  required custom queries actually executed
  no unresolved blocking findings (unless governed exceptions)

SAST Semgrep:
  rule pack and parser coverage PASS
  positives/negatives on essential patterns PASS

DAST/API:
  staging ready and correct build
  ZAP identity/scope validated
  required routes/roles/tenant controls exercised
  no blocking runtime failures

Aggregate:
  PASS only within declared validated coverage.
```

## 25. CI/CD Pipeline: Separating Query Testing from App Scanning

### 25.1. Two Inputs That Must Be Immutable

- **Code being scanned:** application commit/release artifact and dependency/build context.
- **Security analysis policy:** CodeQL CLI/library versions, custom query/model pack versions, fixture expectations, and required coverage.

If a PR author can modify both code and tests/expected outputs to hide findings, CI is easily bypassed. Keep security policies in protected branches/repositories, requiring security code-owner approvals when modifying source/sink/barrier models.

### 25.2. Suggested Jobs by Dependency

```mermaid
flowchart TD
    A["Commit + security policy"] --> B["Resolve pinned CLI and packs"]
    B --> C["Run custom QL query tests"]
    B --> D["Validate model packs\npositive/negative scenarios"]
    C --> E{"Query tests PASS?"}
    D --> F{"Model integration PASS?"}
    E -->|"No"| X["FAIL_QUERY_REGRESSION\nabort release SAST gate"]
    F -->|"No"| X
    E -->|"Yes"| G["Create CodeQL DB from target commit"]
    F -->|"Yes"| G
    G --> H["Database extraction quality"]
    H --> I["Analyze with required packs"]
    I --> J["Validate BQRS/SARIF, scope, findings"]
    J --> K["Triage and security gate"]
    K --> L["Merge with Semgrep + ZAP/API evidence"]
```

If query/model tests fail, diagnostic jobs may still run, yet never emit `SAST_PASS`. Do not set `continue-on-error` on mandatory security checks.

### 25.3. Pipeline Stages and Evidence

| Stage | PASS Condition | FAIL/INCONCLUSIVE |
|---|---|---|
| Pack resolution | QL/model packs match versions, dependencies resolved | Pack unavailable, incompatible versions |
| Query tests | Expected/actual match on reviewed fixtures | False negative/FP/compile fail |
| Model integration | Source/sink/summary behaviors accurate with and without pack | Model not loaded/mismatched |
| DB extraction | Target commit, modules, classes/methods present | Missing classes, wrong build profile |
| Query evaluation | Mandatory queries execute; paths valid | Timeout, compile/eval error |
| Report ingestion | SARIF/BQRS results stored properly | Upload failure, stale artifact |
| Security triage | Blocking findings reviewed/remediated/waived per policy | Unreviewed critical, expired exceptions |
| Runtime correlation | DAST/API tests cover needed paths | Missing authentication/fixtures/routes |

### 25.4. Sample Quality Gate Script (Pseudocode)

```javascript
function evaluateCodeqlGate(x) {
  if (!x.expectedSourceRevision ||
      x.actualRevision !== x.expectedSourceRevision) {
    return "WRONG_SOURCE";
  }
  if (!x.queryTestsPassed || !x.modelIntegrationTestsPassed) {
    return "QUERY_OR_MODEL_TEST_FAILED";
  }
  if (!x.dbCreated || !x.criticalClassesExtracted) {
    return "DATABASE_INCOMPLETE";
  }
  if (!x.mandatoryQueriesExecuted || !x.resultsParsed) {
    return "SCAN_FAILED";
  }
  if (!x.requiredRiskPathsCovered) {
    return "INCONCLUSIVE_COVERAGE";
  }
  if (x.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }
  if (x.unapprovedOrExpiredSuppressions > 0) {
    return "FAIL_POLICY";
  }
  if (x.acceptedRisks > 0 && x.allExceptionsValid) {
    return "PASS_WITH_APPROVED_EXCEPTIONS";
  }
  return "PASS_WITH_DECLARED_SCOPE";
}
```

**These booleans must derive from trusted evidence** (tool outputs, CI provenance, reviewers), not from a YAML file self-reporting `passed: true` edited inside the PR. This quality gate is illustrative logic only, not directly runnable code.

## 26. Classifying False Positives, False Negatives, and Coverage Regressions

### 26.1. False Positive

A QL query matches `executeRaw`, yet the source is constant or a guard genuinely removes taint. Review against the query's claim:

- **Structural query:** matching the call is still right under the rule “review raw SQL usage.”
- **SQL injection path query:** without an untrusted source, it may be a taint false positive.
- **Faulty model:** overbroad sink/summary creates an infeasible path.
- **Undeployed code:** may still warrant coding-standard cleanup, though risk severity differs.

Never delete a finding merely because a POC exploit failed; the test may simply not have triggered the right behavior.

### 26.2. False Negative

Different root causes:

- Different source method (header/body/queue) left unmodeled.
- Sink implementation is a different overload.
- Missing summary or overly broad neutral barrier.
- Lost type resolution on interfaces/proxies/generics.
- Java modules/annotation-generated code unextracted.
- Flow crosses service boundaries.
- `remote` threat model disabled in config.
- Outdated query failed to execute after scan upgrade.
- Findings hidden by UI suppressions/baselines/branch filters.

You cannot fix all of these with `isAdditionalFlowStep`. Diagnose the earliest failing layer first.

### 26.3. Comparing Two Runs to Prove Remediation

```text
Run A: finding from InputGateway→RawSqlGateway
Run B: no finding

Must verify:
  Same repo/commit comparison?
  Same extraction scope/profile?
  Same CodeQL CLI + query/model packs?
  Same threat model and suppression policy?
  Did code change from raw SQL concat to parameter binding?
  Do unsafe fixture and query tests still PASS?
  Does runtime integration test show safe behavior?

If not:
  "Finding not observed" != "Fixed verified."
```

A forgotten `model pack` in Run B can make alerts vanish. Never let dashboards auto-close vulnerabilities if scan coverage decreased.

## 27. Case Study: Expanding API Models Across Three Test Rounds

### Round 1 — Direct Query Without Model Pack

Run the custom QL from Section 8 on `searchUnsafe()` and `searchPrepared()` fixtures.

**Expected:** Path appears to `executeRaw` in unsafe; no match on prepared. If no path appears, first inspect type signatures and extraction; do not conclude CodeQL does not support Java.

### Round 2 — Adding a Dependency Summary

Insert `TextTransforms.normalize` (library without source):

```java
String raw = input.readParameter("name");
String value = transforms.normalize(raw);
sql.executeRaw("... '" + value + "'");
```

**Expected:** If a summary model is required, adding `summaryModel` restores path tracking. If the new positive fixture matches only when the model pack is loaded, you have integration evidence. If the tool already analyzes it due to available source, design another test proving the model pack takes effect.

### Round 3 — Applying to a Real Spring Project and ZAP/API Tests

Deploy the corresponding code to a preview application (sandbox only), verify build/DB sources, and run QL and Semgrep. At runtime, DAST sends benign string inputs containing SQL characters like quotes to verify validation/parameter binding within scope; **never** send destructive payloads or test production.

**Expected outcome:** The path query still catches the unsafe branch; the parameterized fix eliminates the SQLi path; query tests still detect the unsafe fixture; API behavior no longer uses input to construct SQL syntax.

### 27.1. Simulated Evidence Record

```yaml
labAssessment:
  runId: codeql-model-lab-427
  language: java-kotlin
  codeqlCli: pinned-version
  queryPack: acme/security-queries@0.1.0
  modelPack: acme/security-api-models@0.1.0
  databaseBuild: synthetic-only
  queryTests:
    directUnsafe: EXPECT_DETECT
    preparedSafe: EXPECT_NO_DETECT
    normalizeWrapperUnsafe: EXPECT_DETECT
    wrongTypeSameMethod: EXPECT_NO_DETECT
    status: NOT_RUN
  dataExtension:
    sourceModelLoaded: NOT_VERIFIED
    sinkModelLoaded: NOT_VERIFIED
    summaryModelLoaded: NOT_VERIFIED
  sastScan: NOT_RUN
  dastScan: NOT_RUN
  verdict: NOT_RUN
```

The `NOT_RUN` status is recorded intentionally: this article **has not executed the CodeQL CLI on real fixtures** and does not self-declare PASS. When running in an authorized environment, populate observed fields from artifacts rather than manually copying expected into actual.

## 28. Self-Check Exercises

### Exercise 1 — Describe an API Contract

`InputGateway.readParameter(String)` returns HTTP input; `RawSqlGateway.executeRaw(String)` executes raw SQL.

**Requirement:** Identify source, sink, return/argument index, threat kind, and expected positive path.

### Exercise 2 — Structural vs. Path Query

QL matches every call to `executeRaw`, alerting even on constant queries.

**Question:** Why is the structural match valid yet not SQLi? Write criteria to convert it into a taint path query.

### Exercise 3 — Module Boundaries

`OrderController` calls `Service`, which calls `RawSqlGateway` across three files.

**Requirement:** Design a cross-file positive fixture, verify DB contains all classes, and invoke the right `TaintTracking::Global` module.

### Exercise 4 — Data-Extension Source Model

Write a `sourceModel` tuple for `InputGateway.readParameter(String)`; explain all 9 columns and `ReturnValue`.

### Exercise 5 — Data-Extension Sink Model

Write a `sinkModel` tuple for `RawSqlGateway.executeRaw(String)`; explain `Argument[0]` and why `executePrepared` is not a raw SQL sink if bound properly.

### Exercise 6 — Overload

The library adds `executeRaw(String, Options)`.

**Requirement:** Check model signatures and add fixtures; do not expand carelessly using a method-name wildcard.

### Exercise 7 — Wrapper Summary

Library `TextTransforms.normalize(String)` lacks source implementation.

**Requirement:** Create a `summaryModel` from argument to return, explaining `taint` and the prepared negative fixture.

### Exercise 8 — Faulty Barrier

A developer adds a barrier for `String.trim()` believing SQL input is now safe.

**Question:** What is the modeling error? Which positive fixture must FAIL if the barrier masks the path?

### Exercise 9 — Inverted Guard Condition

`isApprovedRoot(path)` returns true/false with if/else logic.

**Requirement:** Write two branch fixtures and verify whether `barrierGuard` blocks only the genuinely safe branch.

### Exercise 10 — Pack Version

Model pack `qlpack.yml` targets an incompatible `codeql/java-all` version range.

**Requirement:** Distinguish pack load failure from dataflow failure, and draft an investigation checklist.

### Exercise 11 — `.qlref` and `.expected`

Create a query pack/test pack skeleton with `InputToRawSql.qlref`, Java unsafe/safe fixtures, and describe the expected baseline after review.

### Exercise 12 — Do Not Abuse `test accept`

A query upgrade drops the `unsafeDirect` finding; the test fails. **Should you run `test accept` immediately?**

**Guided answer:** No. Investigate extraction/queries/flow first; accept only when actuals are verified right upon review.

### Exercise 13 — Debugging QL

Method `readParameter` is not found.

**Requirement:** Write a structural smoke query for the method name, then inspect declaring type, signature, source extraction, and overloads.

### Exercise 14 — Report Ingestion

Raw CodeQL BQRS shows a path, yet the code scanning dashboard shows no alert.

**Requirement:** Inspect query metadata/path `select`, SARIF generation, upload, filters, branch/baseline, and privileges.

### Exercise 15 — CodeQL and Semgrep Disagree

CodeQL reports a flow through a wrapper; Semgrep stays silent.

**Requirement:** Review CodeQL path, Semgrep rule/engine capability, code behavior, and FPs/FNs, without arbitrarily dismissing either side.

### Exercise 16 — BOLA Is Not Just Taint

An API looks up documents by client ID and checks only role `VIEWER`.

**Requirement:** Propose a QL review query and same-role A/B API tests checking owner/tenant/grants.

### Exercise 17 — Conclusion When “Findings Disappear”

Run B has no CodeQL SQLi alert, yet the model pack was disabled.

**Requirement:** Choose `INCONCLUSIVE_COVERAGE` instead of `FIXED_VERIFIED`; list evidence needed to verify a fix.

### Exercise 18 — Quality Gate

Write logic distinguishing `QUERY_TEST_FAILED`, `DATABASE_INCOMPLETE`, `SCAN_FAILED`, `FAIL_SECURITY`, and `PASS_WITH_DECLARED_SCOPE`.

### Exercise 19 — Data Protection

CodeQL DB, SARIF, and model pack were uploaded to a public CI artifact store.

**Requirement:** Assess classification, IP/source snippets, token/log risks, retention, and permission controls.

### Exercise 20 — Capstone Scenario

For a Java/Spring service with a custom HTTP wrapper, custom SQL gateway, message worker, and GraphQL API, design a `customModelTestPlan` specifying:

- Signatures and source/sink/summary/guard models.
- Positive/negative fixture pairs per path.
- CodeQL database coverage.
- Query/model packs and versions.
- Cases where CodeQL alone is insufficient to conclude.
- Complementary Semgrep and ZAP/API tests.
- Security verdict with owners, evidence, and scope.

## 29. Checklist for Deploying Custom Queries and Models

- [ ] Verified exact application, language, Java/Spring build, and source revision.
- [ ] Pinned CodeQL CLI, query libraries, query pack, and model pack versions.
- [ ] Verified licenses/entitlements fit the repository and environment.
- [ ] CodeQL database extracted all essential modules, methods, and generated paths.
- [ ] Smoke query confirms target API types/methods/signatures actually exist in database.
- [ ] Distinguished structural `problem` from taint `path-problem`.
- [ ] `@id`, severity, precision, tags, and path `select` metadata follow proper format.
- [ ] Source models reflect true trust boundaries, not just method names.
- [ ] Sink models target only APIs using input with dangerous semantics.
- [ ] Argument indices (`Argument[0]`), receivers (`Argument[this]`), and `ReturnValue` are accurate.
- [ ] Overloads, overrides, generics, nested classes, and varargs tested.
- [ ] Choice between `DataFlow::Global` and `TaintTracking::Global` is justified.
- [ ] Local/global dataflow capabilities verified via fixtures.
- [ ] Model pack target `codeql/java-all` aligns with installed library version.
- [ ] Data-extension files load in the run **and** queries actually consume them.
- [ ] Negative tests prove models do not match same-named APIs of the wrong type.
- [ ] Summaries across dependencies backed by implementation/contract proof.
- [ ] No blanket `Argument[any]→ReturnValue` used without review.
- [ ] Barriers apply only to matching risk kinds and true sanitizer semantics.
- [ ] Guards use accurate accepting branch values without hiding bypass paths.
- [ ] HTML sanitizers never treated as SQL sanitizers.
- [ ] Neutral models used only with evidence and regression tests.
- [ ] Separate query pack/test pack with appropriate `qlpack.yml` dependencies.
- [ ] `.qlref` points to the right query; `.expected` shares basename.
- [ ] Test directory includes positive, negative, wrapper, and overload fixtures.
- [ ] Actually ran `codeql test run` and reviewed `.actual`/`.expected`.
- [ ] Never used `codeql test accept` to auto-dismiss unexplained findings.
- [ ] Integration test run with/without model pack on identical DB/query/version.
- [ ] Checked pack resolution, threat models, and extraction logs when alerts are zero.
- [ ] Cross-checked BQRS/SARIF and code scanning dashboard as needed.
- [ ] Findings triaged by source–sink evidence, not raw counts.
- [ ] False positives and model-induced false negatives have owners and tests.
- [ ] Suppressions/waivers carry reasons, reviewers, expiry; never count as verified fixes.
- [ ] Security gate fails closed when query/model tests or DB extraction fail.
- [ ] Never calls 0 alerts PASS if required risk paths went unchecked.
- [ ] Complementary API/integration checks exist where CodeQL cannot cross service boundaries.
- [ ] Spring object-level access tested with principal/owner/tenant fixtures.
- [ ] Semgrep and ZAP tied to risk evidence rather than comparing alert counts.
- [ ] CodeQL DB, raw SARIF/BQRS, source traces, and credentials protected per policy.
- [ ] Reports include commit/build, tool/model/query versions, coverage, findings, and limitations.
- [ ] Every pack/engine upgrade includes regression fixtures and change review.

**Conclusion:** Modeling APIs with CodeQL turns **a team's knowledge of internal libraries/frameworks** into information static analysis can use. A **custom QL query** frames the detection question; **data extensions/model packs** add facts about sources, sinks, summaries, barriers, and guards for compatible queries; **query tests** prove rules still catch dangerous paths without falsely flagging safe ones. All three must pair with **database extraction quality, pack/version provenance, and fail-closed CI/CD gates**. Never treat a vanished finding as fixed when models or source scope dropped; combine CodeQL with Semgrep, ZAP, and API tests to verify risks across both source code and running applications.

## References

- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — modular `DataFlow::ConfigSig`, local/global, value flow, taint, and path queries.
- [CodeQL — Customizing library models for Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/customizing-library-models-for-java-and-kotlin/) — data extensions, `sourceModel`, `sinkModel`, `summaryModel`, and barriers.
- [GitHub Docs — Creating and working with CodeQL packs](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/create-and-work-with-codeql-packs) — query/model pack structure, `extensionTargets`, and `dataExtensions`.
- [GitHub Docs — Testing custom queries](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/test-custom-queries) — query test packs, `.qlref`, `.expected`, and `test run`.
- [CodeQL CLI — test run](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/test-run) — unit test CLI options.
- [CodeQL CLI — database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) — database analysis, model packs, threat models, and SARIF.
- [CodeQL Documentation](https://codeql.github.com/docs/) — QL reference, language-specific libraries, and query-writing guides.
- [CodeQL — Creating path queries](https://codeql.github.com/docs/writing-codeql-queries/creating-path-queries/) — metadata, `PathGraph`, and source–sink traces.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural rules and taint analysis in complementary SAST workflows.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Contexts, authentication, and dynamic scanning.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — verifying runtime behavior and evidence.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized queries and injection prevention.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA/BOPLA/BFLA, verifying API permissions by principal.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — findings, locations, paths, and reporting format.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — detecting, classifying, remediating, and verifying vulnerabilities in the SDLC.

# Comparing Results Under Aliasing, Method Calls, or Missing Library Models

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn the principles of static analysis for Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug detection rules and security risks. This practice lesson focuses on three factors that frequently change an analyzer's results: **aliasing on the heap**, **data flow across method calls**, and **missing library models**.

A scanner may report SQL injection when untrusted data flows through another reference pointing to the same object; miss it when data flows through a helper method; or remain inconclusive when an external API lacks source code or a summary model. Looking only at warning counts without understanding these conditions makes it easy to mislabel a false negative as "safe code" or a valid warning as a false positive.

This lesson belongs to the **Comprehensive Practice** chapter, titled **"Comparing Results Under Aliasing, Method Calls, or Missing Library Models"**. We will use Java fixtures with positive/negative pairs, hold source/sink constant while varying one factor at a time, and compare scanner output against program semantics.

**The goal of the lab is not to force every tool to return the same number of findings.** The goal is to explain results based on ground truth, scope, call graph, points-to/heap model, library summaries, and each tool's actual capabilities.

## 1. Expected Outcomes

After completing this practice, you will be able to:

1. Construct Java fixture pairs distinguishing two references pointing to one object from two independent allocation sites.
2. Track taint through fields when written via one alias and read via another reference.
3. Analyze data paths crossing helper methods, parameters, return values, and multi-level caller/callee chains.
4. Distinguish missing call-graph targets from missing/wrong method transfer/summaries.
5. Assess the impact of library models when external implementations are absent from source/bytecode.
6. Design models describing sources, sinks, return taint, side effects, and nullness contracts.
7. Read **finding, no finding, unresolved, skipped, and incomplete** outcomes without mislabeling them.
8. Compare scanners on the same revision, JDK, classpath, rule profile, and source/sink definitions.
9. Classify false positives, false negatives, capability gaps, and setup failures.
10. Write regression fixtures to protect results after changing scanners, rules, models, or dependencies.

## 2. Preparing the Practice Environment

Examples use Java and JDBC to clarify data flow. For a scanner to detect SQL injection, the configuration must specify:

- Parameter `requestValue` is an **untrusted source** in the fixtures.
- `Statement.executeQuery(String)` is a **SQL execution sink**.
- The checked rule is SQL injection/tainted query.
- Fixtures belong to the analyzed source set.
- If the analyzer uses bytecode, classes are compiled from the exact revision.
- The scanner has loaded the rule and completed analysis.

Specific source/sink models depend on the tool. Passing a parameter into a method does not automatically make it an untrusted source in every scanner. Without a declared source, an empty result may merely reflect missing configuration.

### 2.1. Conceptual Lab Layout

~~~text
alias-lab/
  src/main/java/lab/
    QueryBox.java
    AliasFixtures.java
    HelperFixtures.java
    LegacyQueryApi.java
    LibraryModelFixtures.java

analysis/
  rule-profile
  source-sink-model
  library-summaries
  reports/
~~~

This is a suggested layout, not a mandatory schema or pre-existing directories in the repository.

### 2.2. Holding Conditions Constant Across Runs

| Component | Condition |
| --- | --- |
| Source revision | Same commit for variants being compared |
| JDK/source level | Same version |
| Dependencies | Same JDBC/API artifacts |
| Source/sink | Same source and sink definitions |
| Rule | Same rule ID and profile |
| Scope | Same module/source set/files |
| Suppression/baseline | Disabled in the lab or explicitly recorded |
| Cache | Reference full scan when checking incremental runs |
| Output | Save raw reports and logs for every case |

Change **only one primary factor per pair**. Changing alias, helper, source model, and severity threshold simultaneously makes it impossible to tell which variable caused the difference.

## 3. Practice A — Aliases Pointing to the Same Object

First, create an object with a field holding SQL. Write untrusted data through one reference, then read the field through an alias reference.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class QueryBox {
    String query;
}

final class AliasPositiveFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        QueryBox original = new QueryBox();
        original.query = "SELECT id FROM users WHERE name = ?";

        QueryBox alias = original;
        alias.query =
                "SELECT id FROM users WHERE name = '" + requestValue + "'";

        statement.executeQuery(original.query);
    }
}
~~~

**Ground truth:** `original` and `alias` point to the same object. Assigning `alias.query` also mutates the field read by `original.query`. Untrusted data reaches the SQL sink via the heap.

**Semantic expectation: positive.**

If the analyzer has a heap/points-to model sufficient for this scenario, it should find the taint path. If it does not report, check:
- Is `requestValue` modeled as a source?
- Is the field store via `alias` linked to the field load via `original`?
- Does points-to analysis recognize both references share an allocation site?
- Does the rule analyze field/heap propagation?
- Was it filtered or suppressed?

Do not immediately conclude the scanner is buggy: this may be a documented heap-sensitivity limitation. Yet if the tool claims to support equivalent cases, this is a valuable regression fixture.

### 3.1. Points-To Explanation

After the statement:

~~~java
QueryBox alias = original;
~~~

both references point to the same allocation:

~~~text
original ─┐
          ├──> QueryBox object #1
alias ────┘
              query = tainted SQL
~~~

When reading `original.query`, the analyzer must know the field written through `alias` belongs to the same object. Analyses tracking only variable names or independent references can miss this relationship.

### 3.2. Testing with a One-Line Change

Change:

~~~java
QueryBox alias = original;
~~~

to:

~~~java
QueryBox alias = new QueryBox();
~~~

Now the two references point to two distinct allocations. This variant prepares the negative control in the next section.

## 4. Practice B — Two Independent Allocation Sites

In the negative fixture, untrusted data is written into the second object, while the sink reads the first object.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class AliasNegativeFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        QueryBox queryBox = new QueryBox();
        queryBox.query = "SELECT id FROM public_users";

        QueryBox inputBox = new QueryBox();
        inputBox.query =
                "SELECT id FROM users WHERE name = '" + requestValue + "'";

        statement.executeQuery(queryBox.query);
    }
}
~~~

**Ground truth:** `queryBox` and `inputBox` are created at two independent allocation sites. Taint resides in `inputBox.query`; the sink reads only `queryBox.query`, which is a constant string.

**Semantic expectation: negative for the taint path to this sink.**

If the scanner reports SQL injection at the sink, check:
- Did heap abstraction merge the two allocation sites into one?
- Is field sensitivity sufficient?
- Does the finding actually belong to `inputBox.query` or a different rule?
- Did the oracle match the location and rule ID accurately?

If the scanner does not report, that is the expected outcome for the stated taint property at that sink. Do not infer the entire method has no other issues.

### 4.1. Alias vs. Non-Alias Diagram

~~~text
Positive:
  original ─┐
            ├──> object #1.query = tainted
  alias ────┘
  sink reads original.query
  => taint reaches sink

Negative:
  queryBox ───> object #1.query = constant
  inputBox ───> object #2.query = tainted
  sink reads queryBox.query
  => inputBox taint does not reach this sink
~~~

### 4.2. Boundary — Alias Created Then Reassigned

~~~java
QueryBox alias = original;
alias = new QueryBox();
alias.query = untrustedQuery;
statement.executeQuery(original.query);
~~~

After reassignment, `alias` no longer points to `original`'s object. A flow-insensitive analyzer may retain the old relationship too long and report falsely. This fixture tests **flow sensitivity of points-to facts**.

## 5. Practice C — Taint Flowing Through a Helper Method

Now move the SQL concatenation into another method. The caller receives input, calls the helper to construct the query, and passes the result to the sink.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HelperPositiveFixture {
    static String buildQuery(String requestValue) {
        return "SELECT id FROM users WHERE name = '" + requestValue + "'";
    }

    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = buildQuery(requestValue);
        statement.executeQuery(query);
    }
}
~~~

**Ground truth:** the parameter value enters the helper, is concatenated into SQL, and is returned to the caller. The taint path is:

~~~text
requestValue
  -> buildQuery(requestValue)
  -> returned query
  -> local variable query
  -> Statement.executeQuery(query)
~~~

**Semantic expectation: positive.**

If there is no finding, verify whether the call graph has an edge from `run` to `buildQuery`, whether the analyzer tracks parameter-to-return flow, and whether the rule supports interprocedural propagation.

### 5.1. Negative Control — Helper Returns a Constant Query

~~~java
final class HelperNegativeFixture {
    static String buildPublicQuery() {
        return "SELECT id FROM public_users";
    }

    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = buildPublicQuery();
        statement.executeQuery(query);
    }
}
~~~

`requestValue` does not participate in the result. Under the same source/sink model, this is negative for a taint path from the parameter to the sink.

If the scanner reports, check whether summaries accidentally mark every return value of a helper as tainted, or whether call contexts are over-merged.

### 5.2. Separating Propagation from Call Graph

There are two distinct requirements:

- **Call graph:** does the analyzer know which methods can be called?
- **Method summary/transfer:** does the analyzer know how data flows from parameters/fields to returns/side effects?

A right call edge paired with a wrong summary can still cause FN/FP. Conversely, a good summary without the callee in the call graph will not find the data path either.

## 6. Practice D — Multi-Level Method Calls

A data path can span multiple helpers and fields. The fixture below writes the query into an object in one method, then another method reads it and sends it to the sink.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class MultiCallFixture {
    static void store(QueryBox box, String requestValue) {
        box.query =
                "SELECT id FROM users WHERE name = '" + requestValue + "'";
    }

    static void execute(Statement statement, QueryBox box)
            throws SQLException {
        statement.executeQuery(box.query);
    }

    static void run(Statement statement, String requestValue)
            throws SQLException {
        QueryBox box = new QueryBox();
        store(box, requestValue);
        execute(statement, box);
    }
}
~~~

Path to trace:

~~~text
run(requestValue)
  -> store(box, requestValue)
  -> heap write: box.query = tainted SQL
  -> execute(statement, box)
  -> heap read: box.query
  -> executeQuery(query)
~~~

**Ground truth:** positive for SQL injection under the configured source/sink assumptions. The fixture requires the analyzer to combine interprocedural parameter flow with heap field flow.

### 6.1. Layer-by-Layer Check When the Finding Is Missing

If unreported, split to locate the break point:

1. Replace `store` with direct assignment inside `run`.
2. Keep `store` but move the sink into the same method.
3. Keep `execute` but pass the query directly instead of reading the field.
4. Enable call graph/debug trace if supported by the tool.
5. Compare results across variants.

This isolates whether the issue lies in call graph, parameter mapping, heap store/load, or sink recognition.

### 6.2. Boundary — Interface Dispatch

~~~java
interface QueryExecutor {
    void execute(String query) throws SQLException;
}

final class JdbcQueryExecutor implements QueryExecutor {
    private final Statement statement;

    JdbcQueryExecutor(Statement statement) {
        this.statement = statement;
    }

    @Override
    public void execute(String query) throws SQLException {
        statement.executeQuery(query);
    }
}
~~~

When the caller knows only the `QueryExecutor` type, the analyzer must find implementations that could be invoked. If the call graph omits `JdbcQueryExecutor.execute`, taint can stop at the interface call.

Check receiver types, possible concrete types, dependency/classpath containing implementations, framework injection/proxy/DI models, virtual dispatch/call graph mode, and reflection/dynamic registration if any.

An unresolved call target must be recorded as unresolved/unknown rather than assuming the data path is blocked.

## 7. Practice E — Library Call Without Implementation

In legacy projects, source code for an internal library or proprietary API may not exist in the workspace. We only have method signatures or compiled JARs.

~~~java
final class LegacyQueryApi {
    private LegacyQueryApi() {
    }

    static native String appendFilter(String baseQuery, String value);

    static native String fixedPublicQuery();
}
~~~

These two methods are **simulated APIs for this practice**. From the source declaration, we know the signature but not what the actual implementation does.

Positive fixture:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class MissingModelPositiveFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = LegacyQueryApi.appendFilter(
                "SELECT id FROM users WHERE name = ", requestValue);
        statement.executeQuery(query);
    }
}
~~~

If the implementation appends `value` into the query, untrusted data reaches the sink. Yet solely from the `native` declaration, ground truth about library semantics **is not proven**. This tests library modeling, not an automatically verified positive.

### 7.1. What Must a Transfer Function Model Describe?

A conceptual summary for `appendFilter`:

~~~text
Method:
  LegacyQueryApi.appendFilter(String baseQuery, String value)

Effects:
  return value may depend on argument 0
  return value is tainted if argument 1 is tainted
  argument 1 is not sanitized
  no additional heap side effects (if verified)
~~~

This is a semantic description, not a universal config syntax for all scanners. A tool may require XML, YAML, annotations, a taint model DSL, or a custom rule API.

### 7.2. Running Three Controlled Variants

| Run | Source model | Library summary | Goal |
| --- | --- | --- | --- |
| **Run A** | Yes | No | See how the tool handles an opaque return |
| **Run B** | Yes | Yes, matching contract | Test propagation through the library |
| **Run C** | No | Yes | See effect when the source is unrecognized |

In Run A, the tool may emit a finding conservatively, mark unknown/unresolved, fail to propagate taint across the return, or emit another diagnostic about missing models.

**There is no single universal default output across all analyzers.** Record actual behavior and completeness; if there is no finding yet the method is opaque, do not label it negative.

### 7.3. Positive Control After Adding the Model

Once the contract is independently verified and the proper model is loaded in Run B, taint is expected from `requestValue` through `appendFilter`'s return to the JDBC sink.

If it still does not report, check whether the model loaded, whether the method signature matches class/package/parameter/return types, whether return dependency binds the right argument index, whether source/sink are active, and whether another model overrides or marks the return trusted.

### 7.4. Negative Control with a Library Returning a Constant Query

~~~java
final class MissingModelNegativeFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = LegacyQueryApi.fixedPublicQuery();
        statement.executeQuery(query);
    }
}
~~~

Only when a contract or implementation has verified that `fixedPublicQuery` returns a constant query independent of input do we label it negative for taint from `requestValue` to the sink.

If neither model nor implementation is present, this is **unknown**, even when the scanner stays silent. A conservative analyzer may report possible taint; another may drop tracking on return. Both outcomes reflect unknown-handling/capabilities rather than establishing ground truth on their own.

## 8. Separating Source Models, Propagation Models, and Sink Models

A taint path is detected only when the analyzer recognizes all necessary roles.

| Model | Question | Example |
| --- | --- | --- |
| **Source** | Which data starts untrusted? | Request parameter, message payload |
| **Propagation** | Where does data flow through? | Parameter-to-return, field store/load |
| **Sanitizer/validator** | When is the taint property removed? | Validation with a specific contract |
| **Sink** | Where is dangerous data used? | JDBC query execution |
| **Call/heap summary** | How do external methods act? | Return depends on argument, field mutation |

Missing any model can leave the data path disconnected. Thus, when a finding is missing, do not edit all models at once. Change one model at a time to see which condition makes the difference.

### 8.1. Wrong Source Model

If `LegacyRequestApi.getParameter()` returns user data yet is marked trusted, taint never starts. Adding the proper source model changes the result without modifying Java source.

### 8.2. Missing Propagation Model

If source and sink are both right yet a library method returns input-dependent data, a missing summary can break flow across returns/fields.

### 8.3. Missing Sink Model

If a query reaches a wrapper such as `DatabaseGateway.run(String)` while the analyzer knows only the underlying JDBC API, check the call graph and sink models for the wrapper. Do not conclude SQL is safe because the rule failed to recognize the final usage site.

### 8.4. Overly Broad Sanitizer Model

If a model marks `appendFilter` as a sanitizer when it only concatenates strings, the analyzer can clear taint erroneously and create false negatives. Model a sanitizer only when a contract proves the transformation removes the exact dangerous property for the exact context.

## 9. Expectation Matrix for the Fixtures

The table below states **each scenario's ground truth and how to interpret outcomes**. For opaque libraries, ground truth depends on the verified contract.

| Case | Condition | Ground truth | What to verify |
| --- | --- | --- | --- |
| ALIAS-P | Two references to same object, alias writes taint, original reads at sink | Positive | Heap/points-to propagation |
| ALIAS-N | Two independent allocations, sink reads untainted object | Negative | Avoid over-merging objects |
| ALIAS-B | Alias created then reassigned to new object | Negative for old flow | Flow-sensitive points-to |
| CALL-P | Helper receives taint and returns into sink | Positive | Call graph + parameter/return summary |
| CALL-N | Helper returns input-independent constant | Negative | Avoid overtainting all returns |
| CALL-HEAP-P | One method writes field, another reads field via same object | Positive | Interprocedural heap effects |
| DISPATCH-P | Interface call has implementation containing sink | Positive | Possible call target resolution |
| LIB-A | Opaque library, missing propagation summary | Unknown if contract unproven | Conservative/unknown behavior |
| LIB-B | Correct summary, return depends on tainted argument | Positive | Model loading and argument mapping |
| LIB-C | Opaque return confirmed constant by contract | Negative when contract/model right | Do not equate unknown with safe |
| MODEL-SOURCE | API returns untrusted data yet source model missing | Unknown/insufficient conditions to conclude | Source recognition |
| MODEL-SINK | Wrapper calls sink yet sink model missing | Unknown/insufficient conditions to conclude | Sink recognition |

A scanner may emit multiple diagnostics for the same root cause or place the primary location differently. When comparing, match by rule, source/sink, symbol/path, and defined unit rather than simply counting warning lines.

## 10. Verifying the Ground Truth of a Library Model

Do not write models by guessing from method names. A method named `sanitize` might only encode part of the data; a method named `appendFilter` might concatenate strings directly into SQL.

### 10.1. Using a Reference Implementation

A practical approach is keeping a checkable reference implementation:

~~~java
package lab.lib;

public final class LegacyQueryApiReference {
    private LegacyQueryApiReference() {
    }

    public static String appendFilter(String baseQuery, String value) {
        return baseQuery + "'" + value + "'";
    }

    public static String fixedPublicQuery() {
        return "SELECT id FROM public_users";
    }
}
~~~

The implementation shows:
- `appendFilter` creates a return depending on `baseQuery` and `value`.
- Data from `value` is concatenated into the query text.
- `fixedPublicQuery` returns a constant independent of input.

You can compile this implementation into a JAR and run variants:
1. Scanner has library source.
2. Scanner has only bytecode/JAR.
3. Scanner has only signatures and models.
4. Scanner has no source, bytecode, or model.

Comparing them separates bytecode analysis capability from custom summary support. Keep the JAR and source revision aligned so ground truth does not drift.

### 10.2. Do Not Use a Semantically Different Stub to Validate a Model

If the reference implementation concatenates strings yet the model declares the return untainted, the model is wrong. A silent scanner result then is a **model-induced false negative**, not proof of safe code.

Review models alongside implementations/API contracts and add positive/negative fixtures for every key method.

## 11. Bonus — Library Models for Nullness

Library models do not affect only taint. They also determine how an analyzer understands return values, ownership, and side effects.

Suppose a library has the API:

~~~java
package lab.directory;

public interface Directory {
    String lookup(long id);
}
~~~

From the Java signature alone, we cannot conclude the return is always non-null. An implementation may return null when no record is found.

Consumer:

~~~java
final class DirectoryClient {
    static int displayLength(Directory directory, long id) {
        String name = directory.lookup(id);
        return name.length();
    }
}
~~~

If the contract confirms `lookup` can return null, the dereference can cause NPE. Without source/bytecode/model, an analyzer may mark unknown, report possible NPE, or stay silent depending on strategy.

### 11.1. Creating Concrete Witnesses

~~~java
final class NullableDirectory implements Directory {
    @Override
    public String lookup(long id) {
        return null;
    }
}
~~~

With this implementation, the caller can dereference null. This is a witness for the faulty path.

Another implementation:

~~~java
final class NonNullDirectory implements Directory {
    @Override
    public String lookup(long id) {
        return "public-user";
    }
}
~~~

A single run with the non-null implementation does not prove every implementation of the interface is non-null. All possible targets or a guaranteed contract must be examined.

### 11.2. Comparing Models

| Model | Meaning | Interpretation of outcome |
| --- | --- | --- |
| Nullable return | May return null | Dereference must be checked |
| Non-null return, reliable contract | Does not return null per contract | Can eliminate NPE at dereference if contract holds |
| Unknown return | Insufficient information | Keep unknown or analyze conservatively |
| Wrong model | Contract mismatches implementation | Can cause FP or FN |

Annotations or models do not make an implementation correct by themselves. If declared non-null while an implementation still returns null, the analyzer may trust the contract and miss bugs. Test contracts against independent implementations/tests.

## 12. Running the Lab Variant by Variant

Create a run plan table before executing. Each run should change only one condition to establish causality.

| Run | Fixture | Heap/call behavior | Library model |
| --- | --- | --- | --- |
| R1 | ALIAS-P | Two references to same object | Not needed |
| R2 | ALIAS-N | Two independent allocation sites | Not needed |
| R3 | ALIAS-B | Alias reassigned | Not needed |
| R4 | CALL-P | Taint via helper return | Fixed source/sink |
| R5 | CALL-HEAP-P | Field store/load across two methods | Fixed source/sink |
| R6 | DISPATCH-P | Interface dispatch to JDBC implementation | Call target/model per tool |
| R7 | LIB-A | Opaque library, missing summary | None |
| R8 | LIB-B | Same opaque library code | Correct summary |
| R9 | LIB-C | Constant return per contract | Constant summary |
| R10 | NULL-LIB | Nullable external return | Nullable contract |

### 12.1. Procedure for Each Run

1. Record run ID and commit.
2. Confirm fixtures are included.
3. Confirm compilation/parsing succeeds.
4. Confirm source/sink/rules are active.
5. Confirm library model/version matches the run.
6. Run full analysis or fixed mode.
7. Save raw report, logs, and scan summary.
8. Record findings, unresolved, skipped, and completion status.
9. Match results by case ID, rule ID, and primary site.
10. Compare against ground truth and record disposition.

### 12.2. Example Run Commands

Gradle:

~~~bash
./gradlew <scannerTask> --info
~~~

Maven:

~~~bash
mvn -X <configuredAnalysisGoal>
~~~

Placeholders must be replaced with the actual task/goal of the plugin used. Do not assume all scanners share the same command or report format.

### 12.3. Do Not Change Multiple Models at Once

For example, if Run A does not report, adding source model, propagation summary, and sink model together and seeing Run B report does not tell which model resolved the gap.

Change one at a time:
- Source model.
- Propagation summary.
- Sink model.
- Call graph/heap option.

Save each configuration as an independent version.

## 13. Reading Scanner Results

Results should be categorized before interpretation.

| Actual outcome | Interpretation | Next step |
| --- | --- | --- |
| Finding with right source/sink/path | Potential TP | Verify ground truth and location |
| Finding at sink of wrong object | Potential FP from alias over-approximation | Check points-to/field sensitivity |
| No finding on verified positive | Potential FN within promised capability/scope | Check inputs, call graph, models, rules |
| No finding on opaque library | Insufficient to call negative | Check unresolved/unknown and contracts |
| Finding on negative allocation case | Potential FP | Check heap abstraction/allocation merging |
| No report/scan incomplete | Inconclusive | Fix setup/timeout/targets |
| Rule lacks interprocedural flow support | Capability gap | Document limitation and tool requirements |

### 13.1. When to Call Something a False Negative?

Call it an FN only when:
- The fixture has independent positive ground truth.
- The fixture was fully analyzed.
- The evaluated rule/profile actually ran.
- Sources/sinks and required models were provided within benchmark scope.
- The tool claims or is expected to support that property.
- The corresponding finding genuinely did not appear.

If a call target is unresolved or a library contract is absent, it may have to be classified as **unknown/capability gap** rather than automatically calling it a rule FN.

### 13.2. When to Call Something a False Positive?

A warning on a negative fixture is an FP when negative ground truth is verified and the warning matches the exact rule/site tested. If the warning belongs to another rule or another sink, re-align the oracle.

### 13.3. Unknown Is Not a Poor Outcome to Hide

Unknown indicates the analyzer or reviewer lacks enough evidence. For proprietary libraries, unknown can be a more honest outcome than a fabricated safe conclusion. Record the unknown rate and the missing-model causes.

## 14. Practice Result Recording Table

Use a consistent table for each scanner:

| Case ID | Expected | Actual finding | Completeness | Model/config | Disposition |
| --- | --- | --- | --- | --- | --- |
| ALIAS-P | Positive |  |  |  |  |
| ALIAS-N | Negative |  |  |  |  |
| ALIAS-B | Negative |  |  |  |  |
| CALL-P | Positive |  |  |  |  |
| CALL-N | Negative |  |  |  |  |
| CALL-HEAP-P | Positive |  |  |  |  |
| DISPATCH-P | Positive |  |  |  |  |
| LIB-A | Unknown |  |  | No summary |  |
| LIB-B | Positive |  |  | Correct summary |  |
| LIB-C | Negative by contract |  |  | Constant summary |  |
| NULL-LIB | Positive/unknown by contract |  |  | Nullable model |  |

Blank cells are filled from actual runs. Do not fill in hypothetical results in place of scanner output.

### 14.1. Required Metadata

~~~text
Tool/plugin version:
Rule ID/profile:
JDK and source level:
Build/compiler version:
Commit/revision:
Fixture ID:
Source/sink model version:
Library model version:
Heap/call graph options:
Expected scope:
Analyzed scope:
Completion status:
Raw report path:
Finding identity/location:
Reviewer disposition:
~~~

### 14.2. Comparing Two Tools

When Tool A reports ALIAS-P while Tool B does not:
- Verify both received the same bytecode/source.
- Check whether rule properties are equivalent.
- Check heap/points-to capabilities.
- Check whether Tool B marked unresolved or unsupported.
- Cross-check other positive controls to see if this is a general gap or alias-specific.

Do not conclude Tool A is "better" from a single fixture. A benchmark with multiple variants and ground truth is needed.

## 15. Ablation Experiments to Find Causes

**Ablation** means removing one component at a time to observe how output changes. In this lab, it identifies which model or analysis feature produces a finding.

For example, the full baseline reports ALIAS-P. Then:
1. Disable heap/field propagation if the tool allows.
2. Re-run the same fixture.
3. Restore heap analysis, disable interprocedural summaries.
4. Re-run.
5. Restore summaries, remove library models.
6. Re-run.
7. Compare reports, unresolved items, and completion.

### 15.1. Reading Ablation Results

If disabling heap analysis makes ALIAS-P lose its finding, that is evidence the rule depends on heap modeling. If removing the summary makes LIB-B lose its finding and emit unresolved, the summary plays a role in propagation.

Ablation reveals which component affects the output; it does not prove that component is correct. Ground truth and contracts still need independent verification.

### 15.2. Do Not Ablate and Forget to Restore Configuration

Save a separate profile per run. Before ending the lab, confirm the default profile is restored and re-run one positive control. Avoid letting a weaker experimental configuration leak into real build/CI.

## 16. Diagnosing by Symptom

| Symptom | Potential cause | Check |
| --- | --- | --- |
| ALIAS-P not reported | Missing heap/points-to propagation | Compare field store/load, enable heap trace |
| ALIAS-N reported | Two allocations merged | Check allocation-site abstraction |
| CALL-P not reported | Missing call edge or parameter-return summary | Inspect call graph and method trace |
| CALL-N reported | Return overtainted | Check summaries and context sensitivity |
| CALL-HEAP-P not reported | Lost side-effect/field summary | Trace heap write/read across methods |
| DISPATCH-P not reported | Interface implementation unresolved | Check classpath, DI/proxy, call targets |
| LIB-A silent, no unresolved | Taint may drop at opaque return | Add audited summary and compare |
| LIB-A reports possible taint | Analyzer handles unknown conservatively | Verify path and confidence |
| LIB-B still not reported | Model not loaded/signature mismatch | Check model ID, class, descriptor, arg index |
| LIB-C reported | Missing/wrong constant summary | Check modeled return contract |
| NULL-LIB not reported | Return assumed non-null or wrong model | Verify contract and implementation |
| Every fixture silent | Scanner/rule/source/sink did not run | Check run summary and positive control |

Do not alter production code to mask a configuration or model error. First reproduce with a minimal fixture, then fix the responsible component.

## 17. Practice Exercises with Answers

### Exercise A — Two References to the Same Object

~~~java
QueryBox first = new QueryBox();
QueryBox second = first;
second.query = untrustedSql;
statement.executeQuery(first.query);
~~~

**Question:** Can taint reach the sink?

**Answer:** Yes. `first` and `second` point to the same object. Writing the field through `second` alters the value read through `first`. This is positive for heap/alias propagation.

### Exercise B — Two Independent Objects

~~~java
QueryBox first = new QueryBox();
first.query = "SELECT id FROM public_users";

QueryBox second = new QueryBox();
second.query = untrustedSql;

statement.executeQuery(first.query);
~~~

**Answer:** There is no taint path from `second.query` to the sink reading `first.query`. This is negative for the inspected site. If the scanner reports, check points-to abstraction and finding location.

### Exercise C — Reassigned Alias

~~~java
QueryBox first = new QueryBox();
QueryBox second = first;
second = new QueryBox();
second.query = untrustedSql;
statement.executeQuery(first.query);
~~~

**Answer:** After reassignment, `second` points to the new object. Taint does not enter `first.query`. This is a boundary-negative testing flow-sensitive aliasing.

### Exercise D — Helper Return

~~~java
static String build(String input) {
    return "SELECT id FROM users WHERE name = '" + input + "'";
}

String query = build(requestValue);
statement.executeQuery(query);
~~~

**Answer:** Positive if `requestValue` is a source and the JDBC call is a sink. The analyzer needs a call edge and parameter-to-return propagation.

### Exercise E — Helper Returning Constant

~~~java
static String buildPublicQuery() {
    return "SELECT id FROM public_users";
}

statement.executeQuery(buildPublicQuery());
~~~

**Answer:** Negative for taint from request parameter to sink, since the helper neither accepts nor uses input. If warned, check overtaint/summaries.

### Exercise F — Interface Dispatch

Caller invokes `executor.execute(query)` via an interface; an implementation in a dependency performs the JDBC call.

**Answer:** Check possible implementations and the call graph. If the implementation is absent from the classpath or the DI/proxy model is unresolved, the result may be unresolved. Do not conclude the query was handled safely.

### Exercise G — Library Without Model

An opaque library method takes `requestValue` and returns a `String`. The scanner does not report, and logs show method summary unavailable.

**Answer:** Insufficient evidence to mark negative. The right status is unknown/capability gap for propagation through this API. A contract or reference implementation is needed.

### Exercise H — Adding the Right Summary

A model confirms `appendFilter(base, value)`'s return depends on `value` and does not sanitize SQL metacharacters. After loading the model, the positive fixture still does not report.

**Answer:** Check whether the model matches class, method descriptor, and argument index; whether sources/sinks are enabled; and whether scope and call targets are complete. If all are right, this may be an FN/regression in promised capabilities.

### Exercise I — Model Marking a Wrong Sanitizer

A library only calls `trim()`, yet a model declares its return sanitized for SQL injection.

**Answer:** Semantically wrong model. It can clear taint invalidly and cause FN. Fix the model against the verified implementation/contract; `trim()` does not by itself prevent SQL injection.

### Exercise J — Tool A Reports, Tool B Does Not

Both run on the same source and JDK. ALIAS-P is positive; Tool A reports the right sink, Tool B does not report and gives no unresolved info.

**Answer:** Check rule equivalence, heap/points-to sensitivity, and interprocedural capabilities. If Tool B commits to supporting that scenario and the scan completed, this is an FN/capability regression candidate. One case is insufficient to judge overall quality.

### Exercise K — Tool Reports on ALIAS-N

Ground truth confirms two independent allocation sites; the scanner reports taint at the sink reading the untainted object.

**Answer:** Potential FP due to heap abstraction merging objects or insufficient field sensitivity. Verify rule ID, primary sink, and path trace before classifying.

### Exercise L — Nullable Return

A library has a verified contract that `Directory.lookup` can return null; caller invokes `length()` without a guard.

**Answer:** Positive for possible NPE. If missing the model causes scanner silence, do not treat as negative; if the nullable model is loaded yet it still fails to report within supported scope, investigate the nullness summary.

### Exercise M — Missing Source Model

`LegacyRequestApi.getParameter()` returns user-controlled data yet is not declared as a source.

**Answer:** Taint has no starting point in the model. Add the right source model and rerun. An earlier empty report does not prove the sink is safe.

### Exercise N — Right Source and Sink, Missing Wrapper Model

Request source and JDBC sink are configured, yet data passes through an opaque wrapper library lacking a propagation summary.

**Answer:** Split tests into direct flow, helper flow, and opaque-library flow. Add a summary based on implementation/contract. Record unresolved/unknown for the model-less run.

### Exercise O — Ablation Results

Disabling heap analysis loses the ALIAS-P finding; re-enabling heap analysis while dropping the library summary loses the LIB-B finding.

**Answer:** Heap analysis affects ALIAS-P; library summary affects LIB-B. This is evidence of which component impacts output, not proof the models themselves are right. Keep positive/negative controls and verify production profiles are restored.

### Exercise P — No Finding Yet Incomplete Scan

A positive fixture resides in a file skipped due to unsupported class version; report shows no findings.

**Answer:** INCOMPLETE, not TN or evidence of a weak rule. Use a compatible JDK/scanner and confirm the file is analyzed.

## 18. Lab Completion Checklist

1. Are revision, JDK, build tool, and dependencies pinned?
2. Are source/sink models verified and enabled in all runs?
3. Does ALIAS-P have two references to the same allocation and the sink reading the right field?
4. Does ALIAS-N have two distinct allocation sites and the sink reading the right object?
5. Does ALIAS-B test alias reassignment?
6. Does CALL-P test parameter-to-return propagation?
7. Does CALL-N verify the helper returns an input-independent constant?
8. Does CALL-HEAP-P test field store/load across multiple methods?
9. Does DISPATCH-P test interface/virtual call targets?
10. Are opaque libraries classified as unknown when ground truth/models are missing?
11. Are summary models based on verified implementations or contracts?
12. Are source, propagation, sink, and sanitizer models tested separately?
13. Are raw reports, logs, completion, and unresolved targets saved per run?
14. Are findings matched by rule/site/path instead of warning count alone?
15. Are FP, FN, unknown, capability gap, and setup failure distinguished?
16. Are positive/negative controls present for each group?
17. Was the ablation configuration restored after experiments?
18. Are regression fixtures added for every significant verified discrepancy?

## 19. Key Takeaways

- **Aliasing is a relationship between references and objects:** two variables can access the same field; two independent allocation sites must not be merged arbitrarily.
- **Interprocedural flow combines call graph and method effects:** parameters, returns, heap side effects, and possible dispatch targets must all be tracked.
- **Library models describe contracts/summaries of external APIs**, not guesses from method names.
- **Source, propagation, sanitizer, and sink are distinct roles.** Missing one model can break the taint path.
- **No finding on an opaque call does not prove safety.** If the contract is unclear or the target is unresolved, keep it unknown.
- **Positive/negative controls must have independent ground truth**, complete scope, and active matching rules.
- **Ablation helps locate why output changed**, yet does not replace verifying models and semantics.
- When comparing tools, keep source, JDK, dependencies, scope, and rule property identical; record unresolved, skipped, and completeness.
- In real Java projects, use small fixtures to isolate aliasing, call flow, and library summaries before investigating repository-wide reports; **being able to explain why the scanner did or did not report is the real deliverable of this practice**.

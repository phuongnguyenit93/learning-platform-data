# Cross-File, Cross-Module Scope, and Library Boundaries

In the **Analysis Scope** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a key question is: **how much of the Java program does the static analyzer actually see?** A warning may involve a method in the current file, a method in another package, a dependency in another Gradle/Maven module, or an API in a JAR whose source code is absent from the repository.

Scope directly affects **precision**, **bug-detection capability**, **cost**, and how a “no warnings” statement should be interpreted. When a caller invokes `repository.find(id)` whose implementation resides in an unanalyzed library, the tool cannot know on its own whether the return can be null, whether the heap changes, or whether data reaches a security sink. Tools can use **method summaries** or **contracts** to bridge this boundary; without them, results must be treated as conditional.

This lesson connects analysis scope with **CFG, data flow, abstract interpretation, interprocedural analysis, points-to, taint, bug detection, and security risks**, as well as warning triage, handling *false positives*, and integrating Java analysis into **IDEs, builds, and CI**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **single-method**, **single-file**, **cross-file**, **cross-module**, and **external-library** scopes.
2. Avoid confusing **Gradle/Maven modules**, **JPMS modules**, **packages**, and **JARs** with the “unit of analysis” chosen by a tool.
3. Identify information that must cross the **caller/callee** boundary, including parameters, return values, heap effects, and exceptions.
4. Understand the difference between **having source**, **having bytecode**, **having API signatures only**, and **having summaries**.
5. Explain why **classpath, module path, class loading, DI, reflection, and dynamic dispatch** affect the call graph.
6. Distinguish **closed-world** and **open-world** assumptions and understand the safety-proof limits of an analysis seeing only part of a program.
7. Read a cross-module nullness, resource leak, or source-to-sink taint warning and inspect causes of false positives/false negatives.
8. Design scan scope and reporting practices across IDEs, builds, and CI.

## 2. What Dimensions Does Analysis Scope Have?

An analysis may run on **a single method**, or traverse **multiple methods and artifacts**. Distinguish three dimensions:

- **Unit of code read:** expression, method, class, file, package, project, module, JAR.
- **Behavior modeled:** dynamic calls, exceptions, fields, aliases, callbacks, threads, native calls, external service communication.
- **Property checked:** null dereference, bounds, resource ownership, untrusted data, API misuse, or style.

| Scope | Appropriate question | Information that may still be missing |
|---|---|---|
| Single expression/AST node | Is a forbidden API used? | Long data-flow semantics |
| Single method and CFG | Can a local be null after a guard? | Callee return values/side effects |
| Cross-file | How does a value from `Validator.java` affect `Service.java`? | Libraries outside the project |
| Cross-build-module | Does a request from `web` reach `persistence`? | Dynamic implementations or external modules |
| Application code + JARs | Does a library API return null, write fields, or hit a sink? | Native code, reflection, network |
| Modeled whole-program | Is there a bug path across all known entry points? | Runtime environment/open-world assumptions |
| Demand-driven | Where did the value at this specific sink come from? | Paths outside query/budget bounds |

**Reading multiple files does not equal interprocedural analysis.** A tool can open every file yet run checks per method independently. Conversely, a tool with only library summaries can still reason accurately interprocedurally at call sites.

## 3. Java Has Several Kinds of “Modules”

### 3.1. `.java` Files and Packages

`.java` is the source unit. Classes in the same package can span multiple files. A package is a namespace and part of access control; **it is not an execution boundary or a mandatory analysis boundary**.

~~~text
src/main/java/com/acme/
    web/OrderController.java
    service/OrderService.java
    db/OrderRepository.java
~~~

The call chain `controller → service → repository` can cross three files and three packages. Method symbols and parameter/return flows must be linked.

### 3.2. Gradle Subprojects or Maven Modules

A Gradle/Maven module is a build configuration unit with source sets, dependencies, tasks, and artifacts. Example:

~~~text
project/
    web/
    domain/
    persistence/
    shared-api/
~~~

The dependency graph may allow `web` to reference `domain`, yet **does not imply every runtime call in `web` reaches every method in `domain`**.

### 3.3. Java Platform Module System (JPMS)

JPMS uses `module-info.java` with declarations like:

~~~java
module com.acme.web {
    requires com.acme.domain;
}
~~~

JPMS is Java's language/runtime module model, distinct from Gradle/Maven units. `requires` establishes module dependencies, `exports` governs accessible API packages, and `opens` governs certain reflective accesses. Having multiple Gradle modules does not imply JPMS is used.

### 3.4. JARs and the Unit of Analysis

A JAR packages class files/resources. One JAR can hold hundreds of classes and many packages. A JAR may sit on the **classpath** or **module path**, depending on how the app is organized.

| Concept | Primary purpose | Do not assume |
|---|---|---|
| `.java` | Holds source | It is a self-contained semantic unit |
| `.class` | Holds JVM bytecode and metadata | Always has full source locations |
| Package | Class naming/access control | Matches build modules |
| Gradle/Maven module | Build/dependencies/artifacts | Is a JPMS module |
| JPMS module | Module resolution and encapsulation | Analyzer has bodies of all callees |
| JAR | Distributes compiled classes | Must be an opaque black box |
| Analysis unit | Unit chosen by the engine | Identical to any structure above |

When a result reports **“modules analyzed,”** know which kind of module is meant.

## 4. Runnable Java Example: Three Files Participating in One Bug

Create the directory tree:

~~~text
src/
  org/demo/
    lib/TokenSource.java
    service/TokenService.java
    app/App.java
~~~

**File `src/org/demo/lib/TokenSource.java`**

~~~java
package org.demo.lib;

public final class TokenSource {
    public String read(boolean present) {
        return present ? "ready" : null;
    }
}
~~~

**File `src/org/demo/service/TokenService.java`**

~~~java
package org.demo.service;

import org.demo.lib.TokenSource;

public final class TokenService {
    private final TokenSource source = new TokenSource();

    public int lengthOrZero(boolean present) {
        String token = source.read(present);
        if (token == null) {
            return 0;
        }
        return token.length();
    }

    public int lengthUnchecked(boolean present) {
        String token = source.read(present);
        return token.length();
    }
}
~~~

**File `src/org/demo/app/App.java`**

~~~java
package org.demo.app;

import org.demo.service.TokenService;

public final class App {
    public static void main(String[] args) {
        TokenService service = new TokenService();
        System.out.println(service.lengthOrZero(true));
        System.out.println(service.lengthOrZero(false));

        try {
            System.out.println(service.lengthUnchecked(false));
        } catch (NullPointerException exception) {
            System.out.println("Null return reached dereference");
        }
    }
}
~~~

Compile and run with JDK 11+ from the directory containing `src`:

~~~bash
javac -d out src/org/demo/lib/TokenSource.java src/org/demo/service/TokenService.java src/org/demo/app/App.java
java -cp out org.demo.app.App
~~~

Expected output:

~~~text
5
0
Null return reached dereference
~~~

### 4.1. Why Is This a Cross-File Issue?

In `TokenService.java`, we see only:

~~~java
String token = source.read(present);
return token.length();
~~~

Without the body or summary of `TokenSource.read`, a tool cannot know whether the return can be `null`. Reading `TokenSource.java` reveals:

~~~text
present == true  -> return "ready" (NON_NULL)
present == false -> return null (NULL)
~~~

An interprocedural checker can connect:

~~~mermaid
flowchart TD
    A["App.main: false"] --> B["TokenService.lengthUnchecked"]
    B --> C["TokenSource.read(false)"]
    C --> D["return null"]
    D --> E["token.length()"]
    E --> F["NullPointerException"]
~~~

Meanwhile, `lengthOrZero` guards properly so it does not dereference null. The lesson is not “library calls are always dangerous,” but that **whether the caller's dereference is safe depends on return info from a callee in another file**.

### 4.2. Not All Tools Detect This Equally

A checker's output depends on nullness rules, call graphs, sensitivity, and callee visibility. It may:

- Warn **potential null dereference** due to an unknown return;
- Prove the failing branch when analyzing `read(false)`;
- Check only intraprocedurally and fail to link the return origin;
- Report nothing because the rule is off or annotations/assumptions differ.

Never conclude “no warnings = proven free of `NullPointerException`.”

## 5. Moving a Method into a JAR Does Not Change Runtime Behavior

Package `TokenSource` as a library:

~~~bash
javac -d lib-out src/org/demo/lib/TokenSource.java
jar --create --file token-lib.jar -C lib-out .
javac -cp token-lib.jar -d app-out src/org/demo/service/TokenService.java src/org/demo/app/App.java
~~~

On Windows:

~~~powershell
java -cp "token-lib.jar;app-out" org.demo.app.App
~~~

On systems using colon-separated classpaths:

~~~bash
java -cp "token-lib.jar:app-out" org.demo.app.App
~~~

The program keeps the exact same logic. Yet **the information available to the analyzer** can change:

| Data available on `TokenSource` | What can be inferred | Limitations |
|---|---|---|
| Full source | AST, CFG, return paths, source locations | Depends on semantics/solver |
| Full bytecode in JAR | JVM instructions, branches, returns, field/method descriptors | Needs bytecode analyzer; debug info may be missing |
| Signature + method summary | Return nullness/taint/effects per contract | Summary may be wrong or coarse |
| Signature only | Type `String` and method `read(boolean)` | Unknown nullness/side effects from signature alone |
| Missing dependency | Symbol may fail to resolve | May report config error or UNKNOWN |

**No source** does not mean **unanalyzable**; yet never assume every static analyzer opens and analyzes all library bytecode.

## 6. Source Analysis vs. Bytecode Analysis

For Java source:

- The AST represents variables, calls, operators, conditions, and language constructs.
- The compiler semantic model resolves types, overloads, overrides, symbols, and classpath.
- Source positions support reporting warnings by line/column.

For JVM bytecode:

- Analyzes operand stack, local slots, `getfield`/`putfield`, and `invoke*` instructions.
- Constructs CFGs from branches and exception tables.
- Reads class hierarchy, method descriptors, and annotations preserved per retention.
- String concatenation/lambdas may use `invokedynamic` or compiler-generated constructs.

A source checker can see `SOURCE`-retention annotations, whereas a JAR-only tool will not. Even when an annotation exists in a class file, **the analyzer still needs to understand that package's semantics**.

### 6.1. Classpath and Module Path

If a dependency is missing or the wrong version is used:

- A method call may fail to resolve accurately.
- Actual overrides/callees may be missed.
- Return/heap summaries may mismatch.
- Scanned bytecode may not match what is deployed.

**A complete classpath alone does not guarantee full analysis.** It supplies only a necessary condition for resolving symbols and classes.

## 7. Cross-Module Analysis: Dependency Graph ≠ Call Graph

Suppose build modules have the relationships:

~~~text
web ──> domain ──> shared-api
          |
          v
      persistence ──> JDBC library
~~~

This is a conceptual **dependency graph**. It shows artifact reference structure. To infer execution paths, the analyzer needs a **call graph**:

~~~text
Controller.handle
    -> Service.find
        -> Repository.search
            -> Statement.executeQuery
~~~

And to track data, it also needs a **data-flow graph**:

~~~text
requestName actual
    -> rawName formal
    -> trimmed local
    -> name formal
    -> SQL text
    -> executeQuery(String) argument
~~~

**Having a dependency edge does not prove a call edge**, and having a call edge does not prove caller inputs reach the sink argument.

### 7.1. An Interface in an API Module

~~~java
public interface UserRepository {
    String findName(String id);
}
~~~

With only the interface, the analyzer knows the signature, not whether every implementation can return null. It needs one or more sources:

1. Implementation bodies in another module;
2. Implementation bytecode in a JAR;
3. API nullness contracts/summaries;
4. Explicit assumptions documented and checked at the boundary.

If implementations are selected by dependency injection or runtime plugins, seeing one implementation class in the repository **does not prove it is the sole target**.

## 8. Method Summaries: Bridging Across Boundaries

A **method summary** captures a method's effect on caller state without necessarily re-analyzing its body at every call site.

Conceptual model examples:

~~~text
identity(x):
    normalReturn == x
    return.taint == x.taint
    heapEffects: none

requireNonNull(x):
    normalReturn != null
    normalReturn == x
    mayThrow if x == null

mutate(account, delta):
    mayWrite(account.balance)
    normalReturn: void
~~~

This is illustrative notation, not syntax of a specific tool. A summary can hold:

- **Preconditions** on formal parameters, receiver, or heap;
- **Postconditions** on normal return;
- **Return data/taint/nullness** dependent on inputs;
- **Heap field/array effects** and aliasing;
- **Exceptional exits**;
- **External side effects** (I/O, database, network);
- **A library version assumption**.

### 8.1. Relational Summaries Beat Fixed Return Labels

~~~java
String a = identity("fixed");
String b = identity(requestValue);
~~~

If a summary says only `identity` returns `MAYBE_TAINTED` at every call site, tainted data from `requestValue` can falsely taint `a`. A relational summary `return.taint = argument.taint` applied per call site preserves precision.

### 8.2. Wrong Summaries Are Dangerous

If a library actually has a `return null` path yet its summary claims non-null, a checker trusting the summary can miss real bugs. Verify summaries against **the exact implementation version**, or document them as explicit assumptions. Adding annotations just to silence warnings without evidence can create false negatives.

## 9. Libraries Without Visible Bodies: How Should They Be Handled?

~~~java
String token = VendorSdk.fetch();
System.out.println(token.length());
~~~

When `fetch`'s body is unavailable, approaches include:

| Strategy | Idea | Consequence |
|---|---|---|
| Conservative/unknown | May return `null` unless proven otherwise | Can over-warn |
| API summary | Trust verified return/taint/effect contracts | Fast, yet contract-dependent |
| Bytecode analysis | Build CFG and inspect return paths | Needs matching JAR; higher cost |
| Call-site analysis | Propagate caller assumptions into callee | More precise, yet context-expensive |
| Scope bounding | Return UNKNOWN or abstain from concluding | Must clearly state unverified boundary |

### 9.1. Do Not Assume Unknown Calls Are Pure

~~~java
UnknownLibrary.update(account);
int balance = account.balance();
~~~

The callee can mutate fields on `account`, alter static state, or throw exceptions. Treating an unknown call as having no side effects yields overly optimistic conclusions.

A conservative option is to **havoc** locations the callee could modify. Yet havocing **every field in the program** is too coarse and causes false positives. Narrowing the blast radius requires type models, receiver/argument points-to, ownership, and accurate library summaries.

### 9.2. Heap Effects Across Two Modules

~~~java
class Holder {
    String value;
}

static void caller(Holder h, String input) {
    ExternalLib.fill(h, input);
    use(h.value);
}
~~~

The signature `void fill(Holder, String)` does not reveal whether `fill` writes `h.value`. A taint analyzer must read the body or summary to link `input → h.value → use`. **`void` does not mean zero data flow.**

## 10. Closed-World vs. Open-World Assumptions

**Closed-world analysis** assumes all relevant classes, implementations, and entry points are completely known within the model's scope. In cleanly packaged applications, it yields tighter call graphs/points-to sets.

**Open-world analysis** must allow for out-of-scope code:

- Public libraries called by external apps;
- Interfaces implemented by runtime plugins;
- Framework-triggered callbacks discovered via metadata;
- Classes loaded via reflection;
- Service providers from external JARs;
- Native/JNI code not represented as Java bytecode.

~~~java
interface PricingRule {
    int price(int input);
}
~~~

If the tool sees only one implementation returning non-negative numbers, it **cannot** conclude every caller-supplied implementation returns non-negative numbers, unless a shared contract is enforced or the runtime is known to be closed.

### 10.1. Public APIs Must Account for Unknown Callers

~~~java
public int length(String input) {
    return input.length();
}
~~~

Even if all current callers in the repository pass non-null, a public API can still receive `null` from external callers without an enforced/documented precondition. A closed-world result for one app does not automatically generalize into an open-world guarantee for a public library.

## 11. Reflection, DI, and Dynamic Calls

A call graph built purely from explicit source calls can miss:

~~~java
Class<?> type = Class.forName(configuredName);
Object obj = type.getDeclaredConstructor().newInstance();
~~~

Mechanisms to watch:

| Mechanism | Why is it hard to analyze? |
|---|---|
| Reflection | Target class/method depends on strings or runtime metadata |
| Dependency injection | Interface implementation depends on container configuration |
| Dynamic proxy | Calls route through an invocation handler |
| `ServiceLoader` | Providers depend on module path/classpath and metadata |
| Lambdas/method references | Call edges pass through functional interfaces/`invokedynamic` |
| Native/JNI | Native methods lack Java bytecode bodies |
| Runtime plugins | JARs may be loaded only at runtime |
| Framework callbacks | Controllers/listeners invoked by annotations/configuration |

A result missing reflection edges **does not mean** the execution path does not exist. The tool must model it, require target configuration, or document the limitation.

### 11.1. ServiceLoader and Deployment Scope

~~~java
ServiceLoader<Processor> implementations =
    ServiceLoader.load(Processor.class);

for (Processor processor : implementations) {
    processor.process(input);
}
~~~

Providers can live in JARs outside the current repository. Hence, the **deployed artifact set** may be larger than the **built module set**. A checker inspecting only internal source code will not automatically see all runtime implementations.

## 12. Cross-Module Taint: Web → Service → Persistence

Suppose `submittedName` arrives from an HTTP request:

~~~text
web:
    Controller.handle(submittedName)
         |
         v
service:
    UserService.search(rawName)
         |
         v
persistence:
    UserRepository.find(name)
         |
         v
JDBC:
    Statement.executeQuery(sql)
~~~

Illustrative code split across layers/modules, not a single standalone file:

~~~java
// Web layer:
void handle(Connection db, String submittedName) throws SQLException {
    service.search(db, submittedName);
}

// Service layer:
void search(Connection db, String rawName) throws SQLException {
    if (rawName == null) {
        return;
    }
    repository.find(db, rawName.trim());
}

// Persistence layer:
void find(Connection db, String name) throws SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = db.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong(1));
        }
    }
}
~~~

The data path to prove:

~~~text
Source: HTTP request parameter
  -> Web actual submittedName
  -> Service formal rawName
  -> trim() return
  -> Repository formal name
  -> SQL string concatenation
  -> Statement.executeQuery(String) sink
~~~

### 12.1. Individual Modules Lack Half the Evidence

Scanning only `web` sees the source yet **misses the sink**. Scanning only `persistence` sees the SQL concatenation without knowing whether `name` came from an HTTP request. Cross-module analysis or summaries connect both sides.

**The variable name `submittedName` does not prove it is a source.** The analyzer must identify the actual framework/caller or rely on a documented input assumption.

### 12.2. Protecting the Sink Context Properly

~~~java
void find(Connection db, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement ps = db.prepareStatement(sql)) {
        ps.setString(1, name);
        try (ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }
}
~~~

Using `PreparedStatement` with parameter binding for **SQL values** separates input from **query syntax**. Data still comes from an untrusted source, yet is passed as a value. Placeholders do not directly replace table/column names; for dynamic SQL identifiers, enforce an allowlist of permitted names.

### 12.3. A Sink Model May Suffice Without Opening the JDBC Driver

To detect raw SQL risks, an analyzer can use a **summary of `Statement.executeQuery(String)`** instead of analyzing the entire JDBC driver bytecode. This shows how modular analysis shines: sometimes a good API contract is worth more than opening thousands of library classes.

## 13. Scope and False Positives

A warning can be a false positive because of:

1. **Unknown return:** the real library always returns non-null, yet the tool lacks a contract and uses `MAYBE_NULL`.
2. **Overly broad call graph:** multiple implementations are deemed runnable while runtime uses only one.
3. **Context-insensitive summaries:** tainted data at call site B taints the return at call site A.
4. **Coarse heap abstraction:** distinct objects are merged into one allocation-site abstract object.
5. **Missing sanitizer summary:** proper JDBC parameter binding is treated like raw SQL string concatenation.
6. **Path-insensitivity:** two contradictory branch conditions merge into one spurious path.

Example:

~~~java
String output;
if (flag) {
    output = "fixed";
} else {
    output = "SELECT " + input;
}

if (flag) {
    executeRawSql(output);
}
~~~

When the sink executes, `flag` is true, so `output` is a constant; when `output` includes `input`, the sink does not execute. An analysis merging `output`'s state without tracking its correlation with `flag` can report a spurious path.

**Reading enough files does not fix lost path correlations**; path sensitivity or condition refinement is also required.

## 14. Scope and False Negatives

| Omission | Risk |
|---|---|
| Module containing sink not scanned | Misses source-to-sink flows |
| Module containing source not scanned | Misses untrusted data origins |
| Missing JAR/classpath | Wrong call graph/summaries |
| Treating unknown callee as no-op | Misses heap writes, exceptions, return taint |
| Missing reflection/DI targets | Misses dangerous implementations |
| Wrong annotation/contract | Trusts non-null return when runtime returns null |
| Unsound strong update | Clears taint state that still persists |
| Scanning wrong dependency version | Mismodels production API behavior |
| Skipping generated code | Misses wrappers/entry points |
| Hidden timeouts/path caps | Unexplored paths reported as 0 findings |

Scope-induced false negatives can be severe in security analysis. A cautious tool widens approximations when data is missing; that lowers missed bugs at the cost of more false positives. **No single balance fits every problem.**

## 15. Whole-Program, Modular, and Demand-Driven

| Strategy | Method | Pros | Trade-offs |
|---|---|---|---|
| Local/intraprocedural | Inspects one method with call contracts | Fast for IDEs | Hard to trace origins across modules |
| Whole-program | Builds call graph/points-to across app scope | Finds long end-to-end traces | CPU/memory cost and dynamic calls |
| Modular/summary-based | Analyzes modules independently, exports summaries | Reusable in CI/builds | Requires accurate, versioned summaries |
| Demand-driven | Starts at a sink/query, searches relevant dependencies | Economical for targeted warnings | Query-bounded scope; must record coverage |
| Hybrid | Combines summaries, broad scans, and selective deep dives | Flexible | Harder to configure/debug |

**Whole-program** usually means the whole **modeled program**, not databases, remote services, native libraries, or unsupplied plugins.

A public library should carry **open-world contracts**, rather than relying only on current in-repo callers. A closed application with a fixed deployment can make stronger closed-world assumptions, provided they are stated explicitly.

## 16. Test Sources, Generated Code, and Production Artifacts

~~~text
src/main/java/...
src/test/java/...
build/generated/sources/...
build/classes/java/main/...
build/classes/java/test/...
~~~

An analyzer may select:

- Production sources;
- Test code and test dependencies;
- Generated classes from annotation processors;
- Compiled bytecode;
- A subset determined by includes/excludes or CI diffs.

Scanning only `src/main/java` may miss generated code. Scanning `build/classes/java/main` sees generated classes yet lacks `SOURCE`-retention annotations or full source metadata.

### 16.1. Runtime Artifacts Must Match Scanned Artifacts

When deployment ships JAR v2 while CI analyzes v1, nullness/side-effect conclusions can be wrong. Record **dependency resolution**, JDK version, artifact hash/version, and analyzer config. A “PASS” on a different artifact is not proof for the running artifact.

### 16.2. Test Classpath Is Not Production Classpath

Test scope may include mock implementations or dependencies absent in production. A call graph built on the test classpath can contain targets impossible in real deployments, or miss runtime-only plugins. Check the analysis goal before choosing the dependency set.

## 17. Running Analysis in IDEs, Builds, and CI

### 17.1. IDE

IDEs need fast feedback, so they may analyze only open files, project indices, or cached summaries. When code is incomplete and classpaths are unready, unknown warnings or zero findings must be interpreted within those limits.

### 17.2. Build

Analyzing alongside the compiler/JDK/dependency graph improves symbol resolution and source/bytecode alignment. Yet **build success does not mean** the whole call graph was checked. Tools may run only intraprocedural rules.

### 17.3. CI

Reports should record:

~~~yaml
analysis:
  tool: ExampleAnalyzer
  version: "<actual-version>"
  jdk: "<actual-jdk>"
  artifact: "<actual-build-artifact>"
  scope:
    modules_analyzed:
      - web
      - service
      - persistence
    modules_excluded: []
    libraries:
      - "selected JAR bytecode"
      - "JDBC API model"
  dynamic_calls:
    reflection: "partial"
    dependency_injection: "configured"
  result:
    new_findings: 0
    analysis_complete: "<actual-status>"
    proof_status: "NOT_CLAIMED"
~~~

This is an **illustrative format for readability**, not an official schema. Replace placeholders with real facts. Never write `analysis_complete: true` if the tool timed out.

### 17.4. Quality Gates Differ from Safety Proofs

A CI `PASS` gate may mean only **no new merge-blocking findings**. It says nothing about baselined findings, excluded code, or unchecked properties.

Distinguish:

- **NO_WARNINGS:** no visible findings under active configuration;
- **NO_BUG_FOUND:** no witness found within explored scope;
- **SAFE_FOR_PROPERTY:** sound proof exists for a specific property under stated assumptions;
- **UNKNOWN/INCOMPLETE:** insufficient evidence to conclude.

## 18. Matrix for Choosing Scope by Goal

| Goal | Minimum knowledge typically needed | Why |
|---|---|---|
| Detect unused imports | Source/AST and symbol context | Mostly local checks |
| Nullness after local guards | CFG and call contracts | Branch conditions in one method |
| Repository return can be null | Callee summary/body + caller | Crosses return boundary |
| Resource closed in helper | Helper effects and exceptional flow | Ownership across methods |
| HTTP input to JDBC sink | Framework source + multiple modules + sink model | End-to-end taint |
| Which implementation an interface call runs | Type hierarchy, points-to, runtime classes | Dynamic dispatch |
| Can library mutate an object | Heap effect summary or body | Aliasing/field mutation |
| Which targets runtime plugins have | Deployment metadata/open-world assumptions | Source repo alone is insufficient |
| Database data output to HTML | Storage trust model + output context | Flow across sessions |

Minimum scope must be **sufficient for the question**. Opening every JAR can increase cost without fixing missing sanitizer models or missing plugin information.

## 19. Triaging a Cross-Module Warning

Suppose a tool reports:

~~~text
POSSIBLE_NULL_DEREFERENCE
web/OrderController.java:42
  -> service/OrderService.getLabel()
  -> vendor-lib.jar: LabelProvider.find()
  -> return MAYBE_NULL
  -> label.length()

Library body: not analyzed
Library summary: unknown return nullness
Feasibility: not fully verified
~~~

Check:

1. **Rule:** which bug category and which dereference line?
2. **Entry point:** can the caller actually execute?
3. **Call chain:** is every call edge matching the right symbol/overload/receiver?
4. **Scope:** which modules were read; is `LabelProvider.find`'s body available?
5. **Version:** does the scanned vendor JAR match runtime?
6. **Contracts:** are nullness annotations or API docs reliable?
7. **Guards:** does the caller check the result properly before dereferencing?
8. **Exception paths:** can the call throw instead of returning normally?
9. **Abstraction:** are multiple callers/implementations/heap objects merged?
10. **Verdict:** confirmed bug, potential issue, evidenced false positive, or undetermined?

Do not suppress just because the method belongs to a library. If the library genuinely always returns non-null, add a **verified, version-pinned summary** or let the analyzer read its bytecode.

## 20. Self-Check Exercises

### Exercise 1 — Two Files

~~~java
// A.java
class A {
    String load(B b) { return b.name(); }
}
// B.java
class B {
    String name() { return null; }
}
~~~

Reading only the AST of `A.java` without `B.name`'s body or summary, can we prove the return is always null? What is needed?

### Exercise 2 — Signature and Nullness

A JAR declares `String lookup(String key)` without annotations or a body visible to the analyzer. Can we assert non-null? What does a `MAYBE_NULL` warning mean?

### Exercise 3 — Gradle vs. JPMS

A project has three Gradle subprojects and no `module-info.java`. Can we call them three JPMS modules? Does an analyzer running on one subproject automatically see the implementations of the others?

### Exercise 4 — Scanning Source and Sink Independently

HTTP input lives in `web`; SQL string concatenation using user input lives in `persistence`. Why might scanning each module separately fail to produce a source-to-sink path? Which relations must be connected?

### Exercise 5 — Moving to a JAR

A method first has source, later only bytecode in a JAR. Does runtime behavior change? How can reading annotations/source locations/CFGs change?

### Exercise 6 — Unknown Side Effects

~~~java
UnknownLibrary.adjust(account);
int current = account.balance();
~~~

Why must we not assume an unknown method does not write to the heap? Why does an overly broad havoc model cause false positives?

### Exercise 7 — Plugins and Dynamic Dispatch

~~~java
interface Storage { String read(); }
Storage s = obtainRuntimeProvider();
String result = s.read();
~~~

What must be known to build the call graph? If implementations come from plugins outside the repo, does a closed-world assumption remain valid?

### Exercise 8 — Public Library

A public API dereferences a parameter without a guard; all callers currently in the repo pass non-null. Why does that fail to prove the public API can never receive null?

### Exercise 9 — CI PASS Missing a Module

~~~text
Analyzed: web, domain
Excluded: persistence
Findings: 0
Gate: PASS
~~~

Can we conclude the entire application has no SQL injection? Write an accurate reporting statement.

### Exercise 10 — Resource Ownership

~~~java
InputStream stream = open();
helper.consume(stream);
~~~

To know whether `stream` is closed on all paths, what must `helper.consume`'s summary tell us besides its return type?

### Exercise 11 — Reflection

~~~java
Class<?> c = Class.forName(configuredClass);
Runnable r = (Runnable) c.getDeclaredConstructor().newInstance();
r.run();
~~~

If `configuredClass` is known only at runtime, which method targets can the analyzer miss? What limitations should be reported?

### Exercise 12 — Choosing a Strategy

Pick an approach for: (a) unused imports in IDE; (b) app-wide HTTP-to-JDBC taint; (c) reusing results for a large library; (d) investigating one specific sink. State trade-offs.

### Exercise 13 — False Positive from a Library

A checker uses `MAYBE_NULL` because it has only the signature, yet the version-matched implementation JAR always returns non-null on normal returns. How can this be handled without turning a wrong assumption into a false negative?

### Exercise 14 — Dependency Version Mismatch

The IDE analyzes dependency source v1 while CI analyzes dependency bytecode v2, producing different warnings. Which facts need comparing?

### Exercise 15 — Proof Only in `domain`

A verifier proves zero null dereferences inside the `domain` module assuming library contracts hold. Can we claim the entire application has zero `NullPointerException`s?

## 21. Suggested Answers

1. No. `B.name`'s body or summary plus accurate symbol resolution is required.
2. No. A `String` signature does not guarantee non-null. `MAYBE_NULL` means null has not been ruled out, not a witness that the method returns null.
3. No. Gradle modules differ from JPMS. Visibility of implementations depends on inputs, dependencies, and the engine.
4. Source and sink sit in two separate scopes. Actual/formal parameter mapping, return/heap flow, call graph, and accurate source/sink models are needed.
5. Logic stays the same; AST source info becomes bytecode, potentially losing source-retention annotations or debug locations.
6. The callee can mutate objects via parameters. Conservative havocing marks many fields unknown and raises noisy warnings.
7. Type hierarchy, receiver points-to, and the provider set are needed. If out-of-repo plugins can load at runtime, a closed-world assumption lacks basis.
8. Public APIs have external callers. Enforced contracts/preconditions are needed, or the conclusion must be explicitly restricted to inspected callers.
9. No. “CI reported no findings under the ruleset on `web`/`domain`; `persistence` was unanalyzed, so no conclusion applies to sinks there.”
10. The summary needs close/ownership transfer, heap effects, normal/exceptional returns, and resource states across paths.
11. Target constructors and `run` implementations can be missed. Record unresolved reflection/dynamic class loading; do not claim a complete call graph.
12. (a) Local AST analysis, fast; (b) cross-module whole-program/hybrid taint, costly; (c) modular summaries, require verification; (d) demand-driven, economical yet query-scoped.
13. Verify the exact JAR/version and all normal returns; use a verified summary or analyze bytecode and add regression tests; never force `NON_NULL` without proof.
14. Versions, JDK, compiler options, source/classpath/module path, annotation retention, bytecode, ruleset, tool version, and summaries.
15. No. You may state SAFE only for that property inside `domain` under matching contract assumptions; other modules and paths remain uncovered.

## 22. Checklist Before Trusting a Report

1. Are “modules” in the report **Gradle/Maven**, **JPMS**, or analysis units?
2. Which **files, JARs, and bytecode** did the analyzer actually read?
3. Are **entry points, callers, callees, and dynamic targets** sufficient?
4. Are symbol/overload/receiver resolutions accurate?
5. Do libraries have **bodies, annotations, summaries**, or signatures only?
6. Are summaries matched to the **artifact/version** and verified?
7. Were external/native/reflection/DI/plugin effects omitted?
8. Are actual/formal parameters, returns, and heap/field/alias data flows linked?
9. Are CFGs, exception paths, and path constraints accurate enough for the rule?
10. Does scope involve **excluded modules, suppressed findings, or baselines**?
11. Did the tool complete, run partially, time out, or report UNKNOWN?
12. Is the result a **potential warning**, a **witness**, or a **property proof**?
13. Does the deployed artifact match the analyzed artifact?

## 23. Summary

- **Cross-file** means data/behavior spans compilation units; reading all files alone does not prove the solver linked interprocedural data flow.
- **Cross-module** requires specifying which kind of module; dependency graphs are not call graphs.
- **JAR boundaries** can be crossed via source, bytecode, or method summaries, yet signatures alone seldom suffice to know return/nullness/taint/heap effects.
- **Closed-world vs. open-world** are assumptions about entry points, implementations, and runtime code—crucial for public APIs, plugins, and reflection.
- **Whole-program, modular summary-based, and demand-driven** approaches trade off scope, precision, and cost differently.
- **Overly narrow scope or optimistic library models** can cause false negatives; **unknown models and overly broad call graphs** can cause false positives.
- **0 findings** in one module does not prove the entire application is safe.
- Across **IDEs, builds, and CI**, record exact source/bytecode/JAR scope, versions, configs, limitations, and analysis completion status.

The final question when reading any warning is: **“Which methods, modules, and libraries did the tool actually see—and at which boundary is it substituting an assumption for evidence?”**

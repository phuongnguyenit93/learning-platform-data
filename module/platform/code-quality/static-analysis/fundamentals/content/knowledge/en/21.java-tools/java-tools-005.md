# Error Prone and Checks During javac Compilation

When a Java program runs through `javac`, the compiler checks syntax, name resolution, data types, and many language constraints. Yet **successful compilation does not prove the program has no logic bugs**. For example, Java allows calling `List<String>.contains(123)` because `Collection.contains`'s signature accepts `Object`, even though comparing an integer against strings is usually unintended. Java also permits constructing an exception with `new IllegalStateException(...)` without `throw`ing it.

**Error Prone** is a Java static analysis toolkit integrated into **`javac` compilation**. Instead of merely reading a file after a build, Error Prone leverages **syntax trees already analyzed by javac, type information, and symbols** to run *bug checkers*: rules looking for error-prone idioms, misused APIs, or contract violations not blocked by the standard Java type system.

This lesson belongs to the **Java Tools** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Its goal is to understand where Error Prone operates in the javac pipeline, visualize how bug checkers detect issues, organize Gradle/Maven and CI integration, tune rules and suppressions sensibly, distinguish Error Prone diagnostics from plain compiler errors, and assess its limits relative to deep dataflow, bytecode, taint, nullness, and interprocedural analyses.

> **Scope:** Configuration snippets only explain mechanisms and must be cross-checked against your **plugin, Error Prone, javac/JDK, and build tool versions** before applying. This lesson does not assert a specific version pair is compatible across every environment.

## 1. What Gap in javac Does Error Prone Address?

Consider the Java method:

~~~java
import java.util.List;

final class Users {
    static boolean containsUserId(List<String> userIds) {
        return userIds.contains(123);
    }
}
~~~

This is type-valid Java code: `List` inherits `contains(Object)`, so the argument can be `Integer`. However, for a list holding string user IDs, searching for `123` instead of `"123"` is easily a developer type mistake.

A specialized checker can see:

1. The receiver of `contains` has type `List<String>`.
2. The actual argument has type `int`, boxed to `Integer`.
3. The two types have no compatible relationship matching normal comparison intent.
4. It can detect the suspicious API call pattern even though `javac` does not treat it as a type error.

Error Prone includes a bug checker for incompatible collection usage, commonly known as **`CollectionIncompatibleType`**. Exact names, default severities, and applicability can vary by version and configuration.

### Valid Compilation and Intended Correctness Are Two Different Levels

| Question | Standard `javac` | Error Prone with Appropriate Checker |
| --- | --- | --- |
| Is Java syntax valid? | Checks | Relies on javac output |
| Is the call valid by type signature? | Checks | Leverages type information |
| Is `contains(123)` on `List<String>` suspicious? | Usually permitted via `contains(Object)` | Can emit warning/error |
| Does request data cause SQL injection across multiple services? | Not primary goal | Does not include whole-program taint analysis by default |
| Are all exception paths and aliases safe? | Not guaranteed | Only within the model of enabled checkers |
| Was the program executed with tests? | No | No; compile-time checking |

Error Prone **does not replace `javac`**. It adds a bug-pattern checking layer to Java compilation using javac. Standard compile errors, such as calling a nonexistent method, remain `javac`'s responsibility.

## 2. Where Does Error Prone Sit in the Compilation Pipeline?

One way to visualize it:

~~~mermaid
flowchart TD
    A["Java source .java"] --> B["javac: parse"]
    B --> C["AST and declarations"]
    C --> D["Symbol resolution and type attribution"]
    D --> E["Error Prone: bug checkers"]
    E --> F{"Findings under enabled rules?"}
    F -->|Error| G["Compiler/build may fail"]
    F -->|Warning or no finding| H["Continue compilation per config"]
    H --> I["Emit .class bytecode"]
~~~

The diagram is a **conceptual model**. The internal ordering of javac phases and exact points where Error Prone runs each checker category do not necessarily match a strictly sequential pipeline as drawn.

### Components Error Prone Leverages

- **AST (Abstract Syntax Tree):** `if` structures, method invocations, operations, declarations, and expressions.
- **Symbol resolution:** which method/field/class a call targets, even when source uses short names.
- **Java types:** expression types, generic type arguments, and inheritance relationships.
- **Source positions:** AST locations help place diagnostics on the exact file/line.
- **Compiler context:** semantic information already constructed by javac.

As a result, Error Prone can build rules **more accurate than text searches**. For example, `contains(123)` inside a comment is not a method invocation; a `contains` method on another class does not necessarily share the contract of `java.util.Collection.contains`.

**Limitation:** Having AST and type info **does not mean** the tool performs full call-graph analysis, cross-service taint tracking, or proves every application execution path by default.

## 3. Error Prone Is a javac Plugin, Not an Ordinary Annotation Processor

It is easy to confuse Error Prone with other compile-time tools.

A **javac compiler plugin** is activated through javac's plugin mechanism, typically involving the `-Xplugin:ErrorProne` option, and can observe compiler-processed structures.

An **Annotation processor** under JSR 269 typically reads annotations and metadata to generate sources, metadata, or perform validation during processing rounds. Error Prone **is not merely a JSR 269 annotation processor**, even though both run during the build phase.

| Technology | Primary Target | Examples |
| --- | --- | --- |
| javac | Java parsing/semantics, bytecode generation | Type checking, name resolution |
| Error Prone | Detecting bug patterns while javac compiles | Suspicious collection calls, unthrown exceptions |
| Annotation processor | Processing annotations and usually generating code | Mappers, metamodels, boilerplate |
| Bytecode analyzer | Analyzing classes/JARs after compilation | Several analysis modes of SpotBugs |
| Source linter | Checking structure, style, or custom rules | Checkstyle, PMD depending on rule |
| Unit/integration tests | Running code with inputs and environment | JUnit, testcontainers |

Error Prone can coexist with annotation processors in one build, yet **javac version, processor path, plugin classpath, and module access** must be configured properly. Some Maven snippets use `annotationProcessorPaths` to supply JARs to the compiler; that **does not turn Error Prone into an annotation processor**.

### Why Dependency on javac Matters

Error Prone uses internal javac APIs and structures. Across JDK releases, compatibility and module opening requirements for `jdk.compiler` can change. Therefore:

- Choose an Error Prone version **supporting the JDK your build uses**.
- Choose compatible Gradle/Maven plugin and compiler versions.
- Do not blindly copy `--add-exports` or `--add-opens` flags from old examples.
- When upgrading the JDK, re-run Error Prone compilation and check for plugin startup errors too.
- If module-access errors appear, recognize them as **compiler integration issues**, not findings in application code.

Not every Java compiler equals javac: if an environment uses **Eclipse Compiler for Java (ECJ)** or another compiler, do not assume `-Xplugin:ErrorProne` works as on javac.

## 4. What Is a Bug Checker?

A **bug checker** is a specific rule looking for a suspicious pattern over Java structures. A checker can:

1. Select AST node types to inspect, such as `MethodInvocationTree`.
2. Inspect the called method/symbol, generic types, and operands.
3. Evaluate rule trigger conditions.
4. Emit a diagnostic: location, message, severity.
5. In some cases, suggest an automatic fix or describe source edits.

Illustrative pseudocode for checking logic (not actual Error Prone source):

~~~text
on MethodInvocationTree call:
    if target == java.util.Collection.contains(Object):
        elementType = generic element type of receiver
        argumentType = type of argument
        if types are incompatible according to this checker:
            report at call site
~~~

For a rule to be reliable, it must handle **generic wildcards, raw types, overloads, method references, type inference, and intentional cases**. That is why a checker using javac's type system is far more than matching method names.

### Difference Between a Bug Pattern and Absolute Proof of a Bug

A `contains(123)` warning on `List<String>` is a strong sign of **intent mismatch**. Yet a program might deliberately call an API awkwardly to verify `false` is returned, or use raw collections across a legacy boundary. Thus a finding must be verified against contracts and context.

A bug checker may try to reduce false positives with exception clauses; not every checker proves a runtime failure path exists.

## 5. Example 1: Wrong Type Comparison in Collections

~~~java
import java.util.List;

final class UserIds {
    static boolean hasId(List<String> ids, int requestedId) {
        return ids.contains(requestedId);
    }
}
~~~

Here `requestedId` is boxed to `Integer` when passed to `contains(Object)`, whereas typical elements are `String`.

**Fix direction if IDs are intended as strings:**

~~~java
import java.util.List;

final class UserIds {
    static boolean hasId(List<String> ids, int requestedId) {
        return ids.contains(Integer.toString(requestedId));
    }
}
~~~

However, if the system models IDs numerically, the right fix may be **changing the API design to `List<Integer>`**, not always converting numbers to strings. Reading a finding must start from the **actual data model**.

### Reasoning Flow

~~~mermaid
flowchart LR
    A["ids: List<String>"] --> C["contains(requestedId)"]
    B["requestedId: int/Integer"] --> C
    C --> D["Rule: CollectionIncompatibleType"]
    D --> E["Check contract and intent"]
    E --> F["Fix data types or call expression"]
~~~

**No guarantee:** Every project running this example receives the exact same message or severity. Actual check behavior depends on the enabled checker suite and configuration of the Error Prone version used.

## 6. Example 2: Creating an Exception Yet Forgetting to Throw

~~~java
final class AccountService {
    static void requireValid(boolean valid) {
        if (!valid) {
            new IllegalArgumentException("invalid account");
        }
        performOperation();
    }

    private static void performOperation() {
        // Work that should not run for an invalid account.
    }
}
~~~

The statement `new IllegalArgumentException(...)` is a **valid expression statement** in Java. It constructs an exception object and discards the value; with no `throw`, control flow continues into `performOperation()`.

Error Prone includes a checker commonly called **`DeadException`** to detect this mistake.

Fix:

~~~java
static void requireValid(boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("invalid account");
    }
    performOperation();
}
~~~

**Clear behavioral difference:**

| Code | When `valid == false` |
| --- | --- |
| `new IllegalArgumentException("invalid");` | Creates object and continues |
| `throw new IllegalArgumentException("invalid");` | Throws exception and stops normal continuation |

This is a classic illustration of **compile-time** static analysis value: the bug violates neither syntax nor types, yet exhibits an unmistakable semantic bug pattern.

## 7. Example 3: Reference vs. Value Comparison

~~~java
static boolean isAdmin(String role) {
    return role == "ADMIN";
}
~~~

For Java objects, `==` compares **reference identity** rather than content. Java interns string literals, so the code may appear to return the right result for some inputs, yet cannot serve as a reliable content check.

Fix for content comparison while avoiding NPE when `role` can be null:

~~~java
static boolean isAdmin(String role) {
    return "ADMIN".equals(role);
}
~~~

Some Error Prone configurations include checks for string reference comparison (such as the rule name **`StringEquality`** in versions carrying that checker). Even so, check the **exact rule documentation** to know whether the checker is enabled and what exceptions apply.

**Do not confuse:** `==` remains the right operator when **the intent is identity comparison**, e.g., checking two references point to the exact same object; not every `==` on objects is a bug.

## 8. Example 4: Checking Equality of an Object with Itself

~~~java
import java.util.Objects;

final class Profile {
    private final String name;

    Profile(String name) {
        this.name = name;
    }

    boolean sameNameAs(Profile other) {
        return Objects.equals(name, name);
    }
}
~~~

`Objects.equals(name, name)` always returns `true` (whether `name` is null or not), because both operands read the exact same value. Most likely the author meant to compare against `other`'s field:

~~~java
boolean sameNameAs(Profile other) {
    return other != null && Objects.equals(name, other.name);
}
~~~

**Self-comparison/self-equality** rules help spot copy/paste mistakes. Yet **do not assume every place comparing a variable to itself is meaningless**: certain floating-point checks or specialized code serve other purposes. Distinguish the specific checker and corresponding Java semantics.

### How to Self-Verify

1. State the proposition the comparison actually computes.
2. Check whether both operands truly refer to the same expression/value.
3. Compare against logical intent: comparing current object to `other` or testing a special property?
4. Write tests for two distinct profiles.
5. Fix the expression, not merely suppress the warning.

## 9. How Do Compiler Diagnostics and Error Prone Diagnostics Differ?

Consider three examples:

~~~java
int count = "three";                 // Type error from javac.
List<String> ids = List.of("1", "2");
boolean found = ids.contains(1);     // Java can compile; a rule may warn.
new IllegalStateException("oops");   // Java can compile; DeadException may warn.
~~~

When a build fails, it may be due to:

- **javac error:** the program is invalid according to the language.
- **Error Prone bug checker at ERROR severity:** a rule violation configured as a compile error.
- **Plugin configuration error:** unable to load Error Prone, incompatible JDK, missing module access, or missing classes.
- **Annotation processor error:** another processor failed during the same build.
- **Build tool/CI policy:** another step decided failure based on reports or separate thresholds.

Distinguish **errors discovered in code** from **infrastructure errors in the analysis process**. Never treat a plugin startup failure by suppressing a bug checker in source.

### An Illustrative Diagnostic

~~~text
src/main/java/AccountService.java:5: error: [DeadException]
The exception is created but not thrown.
    new IllegalArgumentException("invalid account");
    `
~~~

This is an **authored illustrative message**, not verbatim output from a specific Error Prone release. When encountering real findings, take the **rule ID, location, source snippet, and message** from your running version's output.

## 10. Structure and Limits of Error Prone Rules

Some rules can be evaluated primarily using:

- **AST structure:** e.g., creating an exception without using it.
- **Type information:** e.g., collection passed an incompatible element type.
- **Symbol/method resolution info:** knowing the exact API called.
- **Library annotations and contracts:** assessing return values, pure methods, or API intent.
- **Local reasoning:** inspecting nearby assignments, conditions, or expressions.

However, Error Prone **is not a promise of general analysis for all Java properties**. Common limitations to keep in mind:

| Aspect | What to Expect | What Must Not Be Assumed |
| --- | --- | --- |
| AST and symbols | Core strength of Error Prone | No paths lost in runtime frameworks |
| Java types | Many bug checkers rely on the type system | All business rules are verified |
| Dataflow | Some checks use relevant reasoning | All interprocedural paths are traced |
| Nullness | Extensible via suitable checkers/plugins | Built-in whole-app nullness analysis for all annotations |
| Taint/security | Can have specific API/security rules | Automatically tracing every source → sink across all modules |
| Bytecode | Runs when javac compiles Java source | Replaces an independent scan on production JARs |
| Runtime/concurrency | Catches some risky patterns | Proves all thread schedules and runtime states safe |

When the goal is detecting complex SQL injection across multiple services, Error Prone can serve as **a complementary defense layer**, rather than replacing dedicated SAST/taint tools.

## 11. Integrating Directly with javac: Understand the Mechanism First

Conceptually, Error Prone is activated in a javac invocation using the plugin mechanism:

~~~text
javac ... -Xplugin:ErrorProne ...
~~~

In practice, you need:

1. Error Prone/core JARs and required dependencies present on the right **compiler/plugin classpath**.
2. Configuration using **javac** and a compatible JDK version.
3. Rule flags passed to the **Error Prone plugin**, not misunderstood by javac as unknown flags.
4. If the build uses a JDK enforcing module-access boundaries, supply the compatible configuration documented for that **version pair**.
5. The build actually invokes the Error Prone-integrated compiler on the **intended source sets**.

**Syntax note:** `-Xplugin:ErrorProne` activates the plugin; how `-Xep:...` options are packaged, quoted, and forwarded on a raw command line depends on javac wrappers/build tools. Do not paste an arbitrary concatenated flag string expecting it to work on all JDKs; use Gradle plugins or Maven configurations documented for your exact version.

### Do Not Rely on Theory Alone Without Running Code

A compile setup can **compile successfully while Error Prone never ran** if the plugin was not loaded into the actual task. During deployment, use **a code sample violating a known rule** to confirm the diagnostic appears. Success with zero warnings does not suffice to prove integration.

## 12. Gradle: A Common Integration Path

Gradle projects using javac can often use the **`net.ltgt.errorprone`** ecosystem plugin to connect Error Prone to `JavaCompile` tasks. Illustrative **Groovy DSL** example:

~~~groovy
plugins {
    id 'java'
    id 'net.ltgt.errorprone' version 'PLUGIN_VERSION'
}

repositories {
    mavenCentral()
}

dependencies {
    errorprone 'com.google.errorprone:error_prone_core:ERROR_PRONE_VERSION'
}

tasks.withType(JavaCompile).configureEach {
    // Rules and severity levels must be selected per policy.
    // For example, use the options.errorprone API in a compatible plugin.
}
~~~

**Replace `PLUGIN_VERSION` and `ERROR_PRONE_VERSION` with real compatible releases** for your project's Gradle/JDK. The snippet is a **structural template**, not an as-is runnable build script while placeholders remain.

Key points:

- The plugin provides the integration hook into `JavaCompile`.
- The `errorprone` configuration supplies Error Prone artifacts to compile tasks.
- The compiler runs javac with plugin-provided arguments.
- Rules can be tuned at task/source-set level.
- Verify Error Prone actually runs on `compileJava` and other tasks where policy requires it.

### Task-Level Configuration: Distinguishing Main and Test

The next snippet illustrates **tuning intent**; exact API details can vary by plugin version:

~~~groovy
tasks.named('compileJava', JavaCompile) {
    // Example with a plugin supporting Error Prone config on JavaCompile.
    options.errorprone.error('CollectionIncompatibleType')
}

// Do not disable all rules in compileTestJava by default.
// If profiles differ, document rationale and verify coverage.
~~~

When a project has multiple source sets or custom compile tasks, never assume `compileJava` covers all built Java code. Check which tasks invoke javac and which tasks enable Error Prone.

### Gradle Integration Verification Workflow

1. Choose one rule with an easily reproducible violation sample.
2. Compile the corresponding source set.
3. Check output for the Error Prone rule ID.
4. Fix the sample code, re-run, and confirm the finding disappears.
5. Verify CI compile tasks use identical JDK/plugin/rule settings.
6. If generated or test sources fall in separate scopes, confirm each task's policy.

You do not always need to turn every rule to `ERROR` on day one; some teams roll out based on baseline and per-rule signal quality.

## 13. Maven: Same Idea, Different Classpath Mechanism

With Maven, Error Prone integration typically goes through **`maven-compiler-plugin`** and appropriate compiler plugin/classpath configuration. The XML snippet below **illustrates intent** rather than a complete POM valid for every version:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>COMPATIBLE_COMPILER_PLUGIN_VERSION</version>
  <configuration>
    <compilerArgs>
      <arg>-Xplugin:ErrorProne</arg>
    </compilerArgs>
    <annotationProcessorPaths>
      <path>
        <groupId>com.google.errorprone</groupId>
        <artifactId>error_prone_core</artifactId>
        <version>ERROR_PRONE_VERSION</version>
      </path>
    </annotationProcessorPaths>
  </configuration>
</plugin>
~~~

**Compatibility warning:** This is a **configuration skeleton** showing the plugin being activated and the artifact placed on a compiler-related path. Whether it runs successfully depends on JDK, `maven-compiler-plugin` version, in-process vs. forked execution, `annotationProcessorPaths`, module access, and additional compiler options. In Maven configs, putting the JAR in `annotationProcessorPaths` may be used to expose the JAR on the compiler's loading path; **Error Prone remains a javac plugin, not a JSR 269 annotation processor**.

If a project uses a dedicated Maven integration solution or organizational convention, follow **current plugin documentation** rather than copying snippets verbatim from lessons.

### What to Check in Maven?

- Does `mvn compile` genuinely invoke javac with Error Prone?
- Is the Error Prone dependency on the classpath/processor path used by the compiler?
- Does the compiler process receive plugin arguments properly?
- Is Maven using the expected JDK, or only an IDE JDK?
- Is `mvn test-compile` analyzed alongside `compile`?
- Do compiler plugin executions have different configurations for main and test?
- An error like "plugin not found" is a setup issue, not a bug-checker finding.

## 14. Choosing Rules and Severity Levels

Error Prone provides mechanisms to select bug checkers and adjust how they report. A common option family uses forms like:

~~~text
-Xep:CheckName:OFF
-Xep:CheckName:WARN
-Xep:CheckName:ERROR
~~~

These are **Error Prone option name forms**. How they are passed to the compiler (especially quoting/grouping arguments in raw javac or Maven) must follow documentation for your version; do not treat each line above as a standalone shell command.

| Level | Conceptual Meaning | Typical Effect |
| --- | --- | --- |
| **OFF** | Does not run/report the checker under that option mechanism | Risks losing coverage if disabled without reason |
| **WARN** | Reports the issue as a warning | Compilation may still succeed |
| **ERROR** | Reports an error that blocks compilation | Compile task may fail |
| **Default level** | Per checker release and configuration | Never assume without verifying |

Some checkers also carry fix recommendations or separate classifications; do not force every tool into the same three severity tiers.

### Decision Example

For `CollectionIncompatibleType` on new production code, a team might choose compilation-blocking level if false positives are low and fixes are straightforward. For a checker producing many warnings on legacy code, a team might start at warning level, triage real cases, and gradually raise enforcement.

However, **do not turn every finding to OFF** merely to make builds green: that reduces report counts by reducing checks, without proving bugs were fixed.

## 15. `@SuppressWarnings` and Controlled Exceptions

Many Error Prone checkers support suppression by check name in `@SuppressWarnings`. Illustrative example:

~~~java
import java.util.List;

final class LegacyBridge {
    @SuppressWarnings("CollectionIncompatibleType")
    static boolean legacyContains(List<String> values, Object value) {
        // Legacy API intentionally receives an Object; contract is managed at the boundary.
        return values.contains(value);
    }
}
~~~

This code illustrates a legacy API that may receive `Object` from callers. It **does not by itself prove the suppression is valid**; there must be a clear explanation that the method is designed for generic collection membership checks, along with info on what data types can actually appear.

### Good Suppression Rules

1. Read the exact **checker ID** from the actual diagnostic.
2. Verify evidence and contract.
3. If an exception is needed, scope it to the smallest **method/statement/rule** allowed by the tool.
4. Record concrete technical justification, owner, or tracking issue.
5. Revisit when upgrading Error Prone/JDK or modifying APIs.
6. Never assume code is safe merely because the warning disappeared.

**Not all checkers support suppression identically**, and different Java tools do not share a single set of `@SuppressWarnings` IDs. Check rule documentation and actual behavior of your version.

### Why Broad Suppressions Are Dangerous

~~~java
// This illustrates only the risk of broad suppression.
@SuppressWarnings({"SomeCheck", "AnotherCheck"})
class EntireModuleBridge {
    // Any code covered by tool suppression scope may be masked.
}
~~~

A class-level suppression can affect more methods than intended. It can mask future findings, distort quality metrics, and cause false negatives **in visible reports**.

## 16. Unenabled Rules and Hidden Warnings Are Two Different Phenomena

Suppose the CI dashboard has zero `CollectionIncompatibleType` findings. There are at least four possibilities:

1. The checker **is not enabled** or is set to `OFF`.
2. The source **was not compiled** in a `JavaCompile` task running Error Prone.
3. The checker ran yet **did not recognize the pattern** due to logic/type limits.
4. A finding was produced yet **suppressed** or hidden by report filters.

~~~mermaid
flowchart TD
    A["Source compiled"] --> B{"Error Prone plugin active?"}
    B -->|No| X["No Error Prone analysis"]
    B -->|Yes| C{"Checker enabled?"}
    C -->|No| Y["No check of this kind"]
    C -->|Yes| D{"Pattern matched?"}
    D -->|No| Z["No finding emitted"]
    D -->|Yes| E{"Suppression/filter applied?"}
    E -->|Yes| H["Finding hidden or ignored"]
    E -->|No| F["Diagnostic appears"]
~~~

Do not use `0 warnings` as proof code is safe without knowing the layers above. Error Prone integrates well into builds, yet **coverage still depends on tasks, rules, and classpath**.

## 17. Error Prone with Test Sources, Generated Code, and Compile Tasks

In multi-module projects, clarify where rules run:

| Code Area | Configuration Question |
| --- | --- |
| `src/main/java` | Does `compileJava` apply Error Prone? |
| `src/test/java` | Does `compileTestJava` analyze it, and with which rule profile? |
| Generated Java source | Which `JavaCompile` task compiles the generated files? |
| Precompiled `.class` in dependencies | Is Error Prone compiling those classes' source? |
| Independent submodules/JARs | Which Maven/Gradle tasks include the plugin? |
| IDE incremental compiler | Does the IDE use javac with Error Prone, or another analysis engine? |

**Test code** may intentionally write buggy cases to test error handling; a true finding there can be an **expected diagnostic**, not a false positive just because it resides in tests. Yet do not turn off all rules in tests either: tests can leak resources, expose credentials in CI, or contain bugs that make tests pass spuriously.

**Generated code** is usually fixed in schemas/templates/generators rather than output files. However, generated classes running in production can still hold real bugs, so understand source and bytecode coverage before excluding them from checkers.

### Cautious Rollout Practices

- Keep a meaningful **baseline rule** set for main.
- Tests can have narrow overrides for intentional cases.
- Generated code may relax noisy stylistic rules without turning off all correctness/security checks by default.
- Use configuration smoke tests to confirm a real main defect **is still detected** after every profile change.
- If CI analyzes bytecode in another step, document that supplementary check layer clearly; do not treat it as identical to Error Prone.

## 18. Distinguishing Error Prone from SpotBugs/Checkstyle/PMD

No single tool fits all defect categories. An orientation comparison:

| Tool | Typical Integration Point | Common Strengths | What to Supplement / Check |
| --- | --- | --- | --- |
| **Error Prone** | Inside javac compilation | Bug patterns on AST/symbols/types, early build feedback | Does not include deep whole-system taint analysis by default |
| **SpotBugs** | Post-compile bytecode analysis | Finds many bug patterns at class/JVM level | Requires bytecode artifacts and corresponding models |
| **Checkstyle** | Source/convention checking | Coding standards, style, certain structural rules | Does not replace deep semantic bug checkers |
| **PMD** | Rule-set source analysis | Design, maintainability, code errors, extensible rules | Depth/type resolution varies by rule and configuration |
| **Dedicated Taint/SAST** | System-dependent | Source → propagation → sink, security alerts | Requires trust boundaries, models, and feasible-path checks |
| **Java tests** | Program execution | Concrete behavior per inputs and environment | Only covers tested scenarios |

These descriptions are **directional, not fixed capability claims for every version**. Some Error Prone checkers use dataflow info, and other tools also have semantic rules. Compare **individual rules and analysis models**, not merely product names.

### Complementary Check Layers

~~~mermaid
flowchart LR
    S["Java source"] --> P["Error Prone + javac"]
    P --> B["Compiled .class"]
    B --> F["Bytecode analysis"]
    S --> T["Source/SAST analysis"]
    F --> C["Aggregate findings"]
    T --> C
    P --> C
    C --> R["Triage + fix + tests"]
~~~

One defect type may be detected by multiple tools. CI systems should prevent silly duplicate counting, without disabling entire high-signal check layers merely out of fear of overlap.

## 19. Error Prone and NullAway: Understanding Integration Properly

**NullAway** is a static nullness checker in the Java ecosystem that can typically be integrated as an **Error Prone plugin/checker**. It is a separate extension with its own dependency and configuration; never assume it is already running merely because Error Prone is enabled.

With a suitable nullness checker, a contract such as:

~~~java
import org.jspecify.annotations.Nullable;

static int length(@Nullable String value) {
    return value.length();
}
~~~

can trigger a nullable dereference warning, **yet which annotation syntax/semantics a checker understands depends on the specific tool**. Using JSpecify to express contracts does not mean every default NullAway setup handles every JSpecify annotation identically. Cross-check annotation support, configured package scope, library models, and version.

### Do Not Assume All Nullness Analyzers Are Equivalent

- One checker may follow `@Nullable` and `@NonNull` from a given library.
- Another checker defaults packages/classes to non-null.
- Some checkers require configuring the set of analyzed packages.
- Some checkers examine implementations deeply, while others rely heavily on annotation summaries.
- `@SuppressWarnings` or external annotations can carry different meanings across tools.

**Ask the right questions:** Which checkers is Error Prone running, which nullness contracts does that checker understand, and which source sets are in scope? Without a suitable nullness checker, compiling cleanly with `javac` + Error Prone **does not prove absence of NPEs**.

## 20. Reading Error Prone Findings by Rule, Message, Location, and Severity

Illustrative diagnostic example:

~~~text
src/main/java/example/Users.java:5: warning: [CollectionIncompatibleType]
Argument type Integer does not match the element type String.
    return ids.contains(requestedId);
               `
~~~

Note: wording and caret position are instructional examples, not guaranteed verbatim output.

When triaging, record:

| Field | Question to Answer |
| --- | --- |
| **Rule** | Which checker is this? What does documentation for the version in use say? |
| **Message** | What mismatch does the tool state, with which symbols/types? |
| **Primary location** | Is the marker on the call, expression, or type? |
| **Severity** | Was ERROR/WARN overridden? |
| **Evidence** | What type is the list, what type is the argument, is raw type used? |
| **Intent** | Does code intend numeric IDs or string IDs? |
| **Fix** | Change API call, data-type design, contract, or checker config? |
| **Scope** | Is the warning in main, test, generated, or self-compiled library code? |

### Severity Differs from Certainty

If Error Prone emits an `ERROR`-level finding, it usually fails compilation per configuration. That **does not automatically mean 100% probability the program crashes**. A bug pattern can have legitimate business exceptions.

Likewise, `WARNING` does not mean low risk; it is a reporting/policy level of the checker. When deciding whether to fix, weigh **actual behavior, feasibility, impact, production location, and rule evidence**.

## 21. False Positives: When to Check Context?

A warning can be a false positive or intentional exception. Example:

~~~java
static boolean intentionallyRejectsNonString(java.util.List<String> names) {
    return names.contains(Integer.valueOf(42));
}
~~~

If this is an **API behavior test** deliberately written to verify a list does not contain an object of another type, calling `contains(42)` may be intentional. In production code, however, this pattern usually indicates a type mistake.

Before suppressing:

1. Review the check's purpose and contract.
2. If an intentional test, mark **expected behavior** instead of claiming the rule is wrong.
3. Check whether the test can be written more clearly without suppression.
4. If suppression is necessary, scope it to that exact method.
5. Monitor when checker versions change, as some exceptions may be handled better after upgrades.

**A finding accurate on syntactic pattern is not necessarily a business bug.** That is why Error Prone, despite javac integration, still needs a result-reading and verification workflow.

## 22. False Negatives and Limits Within a Single Compilation

Conversely, a real bug may go unreported by Error Prone because:

- No checker exists for that bug class.
- The appropriate checker is set to `OFF`.
- The method/file is not in a `JavaCompile` task running the plugin.
- Source moved into a dependency JAR while the plugin only analyzes current source.
- Code is generated by another tool after the checker runs or outside this compiler task.
- Call graph/callbacks/library effects fall outside checker capability.
- Annotations/contracts are wrong or unrecognized.
- Rules lack models for project-specific APIs.
- A finding was suppressed.
- A plugin/JDK error prevented the analysis step from running properly while the pipeline proceeded with other steps.

### Why Silence Does Not Suffice to Conclude Safety

Suppose code has the path:

~~~java
static String choose(boolean enabled) {
    return enabled ? "ok" : null;
}

static int read(boolean enabled) {
    return choose(enabled).length();
}
~~~

An NPE can occur when `enabled == false`. Yet having a real bug is not enough to assert default Error Prone **definitely** catches it across the `choose` call. A nullness checker or bug checker with appropriate scope and models is required.

**Error Prone is not a general prover for all paths across an entire program.** Pick supplementary tools/checkers when requirements demand interprocedural nullness, security taint, or deep resource typestate.

## 23. Extending with Organizational Checkers

One benefit of Error Prone's architecture is writing **custom bug checkers** for API patterns often misused in the codebase, leveraging AST/symbol/type info from javac.

For instance, an organization wants to prohibit calling:

~~~java
AuditLog.writeRaw(userProvidedText);
~~~

if the API is restricted to classified data only. A checker can:

- Identify the exact symbol of `AuditLog.writeRaw`.
- Emit a diagnostic when protected code calls the forbidden API.
- Suggest using an approved wrapper.
- Run inside compile tasks and block new code by policy.

**Critical limitation:** Looking only at the identifier `userProvidedText` or the call AST does not prove the argument is untrusted data in every context. If a rule must inspect **data sources flowing from requests through multiple helpers**, you must build corresponding dataflow/taint models or use supplementary tools.

### Designing a High-Signal Internal Rule

1. Write down the API contract and prohibited symptom.
2. Choose AST nodes and symbols to match.
3. Define valid exclusion conditions.
4. Write positive samples: code that must trigger.
5. Write negative samples: code that must not trigger.
6. Test generics, overloads, static imports, and type inference.
7. Choose severity, message, and applicable fixes.
8. Pilot the rule in CI in warning mode before making it blocking.
9. Track false positives across Java and dependency upgrades.

You do not need a complex checker for every project rule. Some style or architectural rules are cheaper and easier to maintain in other tools.

## 24. Suggested Fixes and Automated Patching: Benefits and Risks

Some checkers in Error Prone can suggest or apply **automated code fixes** using corresponding refactoring/patching mechanisms.

For example, a rule may suggest replacing an error-prone call with a safer pattern. However:

- Suggested fixes can alter semantics if business intent differs from checker assumptions.
- They can affect imports, formatting, or expression precedence.
- Not every checker provides an automated fix.
- Running bulk patches requires review and testing.
- Configuring patch-apply mode depends on version and javac/build-tool integration.

The Error Prone ecosystem also includes mechanisms like **Refaster** for template-based source transformations, yet that should not be equated with **every bug checker being auto-fixable**.

**Safe workflow:** inspect diff → run compile/tests → compare before/after findings → review API intent. Never use the disappearance of a warning after an auto-fix as the sole proof the program is right.

## 25. Creating a Small Experiment to Verify Error Prone Is Running

To verify the build does not merely "declare an Error Prone dependency" yet **actually runs checkers**, use an isolated sample.

~~~java
import java.util.List;

final class ErrorProneSmoke {
    static boolean shouldBeFlagged() {
        List<String> names = List.of("alice", "bob");
        return names.contains(Integer.valueOf(7));
    }
}
~~~

**How to execute in a test project—do not keep broken code in production:**

1. Create a separate test source or temporary branch containing a sample for an enabled checker.
2. Confirm JDK/Gradle/Maven and compiler are configured.
3. Run the compile task containing the sample code.
4. Observe whether output shows the corresponding **checker ID**.
5. If flagged, change `contains(Integer.valueOf(7))` to an intended check, e.g., `contains("7")`.
6. Re-compile; the related finding must disappear.
7. Ensure the sample is removed from production sources after verification.

If no finding appears, inspect layer by layer:

~~~mermaid
flowchart TD
    A["Compile task ran?"] --> B{"Error Prone plugin loaded?"}
    B -->|No| E["Fix compiler/plugin/JDK integration"]
    B -->|Yes| C{"Source compiled and checker enabled?"}
    C -->|No| F["Fix scope or rule config"]
    C -->|Yes| D{"Sample matches this version's checker?"}
    D -->|No| G["Check rule docs and test fixtures"]
    D -->|Yes| H["Check suppressions and reporting"]
~~~

**Do not change dozens of options at once** when isolating the cause. Start with one rule, one sample, and one task.

## 26. From Local to CI: Aligning Compiler and Rule Profiles

Suppose a developer uses JDK A while CI uses JDK B; or the developer compiles with an IDE internal compiler while CI runs javac + Error Prone. They may see different warning sets.

A pipeline can be organized as:

~~~text
1. Resolve JDK / toolchain / dependencies
2. Compile source with javac + Error Prone
3. Run unit tests
4. Run additional static analysis, where configured
5. Aggregate findings / check policy
6. Package release artifact
~~~

This is an illustrative sequence, not a requirement that every project build this way.

### Factors to Align

| Factor | Why Does It Matter? |
| --- | --- |
| **JDK/toolchain** | Error Prone depends on javac compatibility and module access |
| **Error Prone core version** | Checker suite and behavior can change |
| **Gradle/Maven plugin version** | Argument passing and compiler paths differ |
| **Source sets/modules** | Not every task gets scanned |
| **Rule profile / overrides** | Same code may report at different severities |
| **Suppression policy** | Findings may be hidden in one environment |
| **Compiler flags / annotation processing** | Can affect symbols, generated code, and behavior |
| **Build caching/incrementality** | Tasks are skipped when inputs unchanged; understand when running smoke tests |
| **CI gate policy** | ERROR, WARNING, and tool errors can lead to different decisions |

**Never use the log line `compileJava` alone to assume Error Prone ran**: inspect output, task config, and an intentional smoke test.

## 27. When Error Prone Causes a Build Failure

A pipeline failure may be:

### A. Bug Checker Emits an ERROR Finding

For example, `DeadException` or another checker configured to block compilation. Handling: read rule ID, message, location, verify the bug pattern, fix code or justified exception.

### B. Plugin Failed to Load

For example, compiler could not find plugin named `ErrorProne`. Handling: inspect dependency/plugin path, Gradle/Maven config, compiler tasks, and versions.

### C. Incompatible JDK

Errors involving javac internal APIs, module exports, or class linkage. Handling: choose a supported Error Prone/JDK/Gradle/Maven version pair and compatible config, rather than suppressing code.

### D. Results Differ Between Local Machine and CI

Could result from source sets, caches, JDK, compiler, rule profiles, or timing of generated sources. Handling: compare compiler invocations/tasks and environment metadata.

### E. Another Annotation Processor Caused the Error

Error Prone and processors may participate in the same build. Inspect stack traces/diagnostic sources; not every error during compilation comes from Error Prone.

### Data Template to Capture When Reporting Integration Errors

~~~text
JDK version:
Gradle/Maven version:
Error Prone core version:
Integration plugin version:
Compile task/goal:
Target source set/module:
Compiler arguments:
Full first error message:
Rule ID (if any):
Relevant plugin and processor dependencies:
Observed behavior on clean/non-incremental compile:
~~~

Not every log prints all flags; if data is missing, record "not provided" instead of guessing.

## 28. Phased Rollout for a Legacy Codebase

A large codebase may carry many long-standing warnings. Turning all checkers to ERROR at once can break builds en masse, creating pressure for broad suppressions.

Rollout steps can include:

1. **Survey:** verify Error Prone runs on main, test, and required modules.
2. **Record baseline:** finding counts per checker and source set; not just total warnings.
3. **Prioritize:** select checkers with high signal, real impact, and low fix cost.
4. **Pilot as warnings:** address false positives/models before turning on blocking for that checker.
5. **Fix by root cause:** batch findings stemming from a misused shared API or helper pattern.
6. **Govern exceptions:** every suppression has justification, narrow scope, and an owner.
7. **Block regressions:** raise enforcement on new code or stabilized rules.
8. **Upgrade versions carefully:** compare rule behavior before/after.
9. **Supplement tools:** use SpotBugs, SAST, or nullness checkers for properties Error Prone does not cover.
10. **Measure effectiveness:** track eliminated real bugs, false positives, and compile time.

Rollout policy depends on the project. A security-critical library may demand strict gates from the start; a legacy monorepo needs phases to avoid disrupting delivery.

## 29. Risks of Optimizing Warning Counts Alone

A team seeing `150 warnings` and wanting `0` might:

- Disable checkers generating many warnings.
- Exclude old modules.
- Compile only new code.
- Add overly broad class/package-level `@SuppressWarnings`.
- Filter views to show ERROR only.
- Keep an incompatible JDK preventing the plugin from running properly.

These actions can **shrink visible finding counts** without fixing real bugs.

A good dashboard should separate:

| Metric | Meaning |
| --- | --- |
| Number of compile tasks with active Error Prone | Coverage of integration mechanism |
| Number of source files/classes actually compiled | Scope examined in that run |
| Number of enabled checkers | Coverage by bug type |
| Findings before suppression/filtering | Raw signal |
| Suppressed findings | Auditable exception debt |
| New findings by rule | Emerging regressions |
| Compile failures from rules | Gates blocking code |
| Integration/unsupported JDK errors | Pipeline validity |

**Error Prone does not automatically export all these statistics itself.** Several must be recorded by Gradle/Maven/CI or report aggregators.

## 30. Reading Error Prone Through a False Positive / False Negative Lens

A finding may not completely match intent due to:

- **False positive or expected diagnostic:** pattern matched yet behavior is intentional.
- **False negative from disabled checker:** rule did not run.
- **False negative from out-of-scope code:** source was not compiled by the javac plugin.
- **False negative from missing model:** checker did not track relationships across helpers, callbacks, or reflection.
- **False negative from wrong contract:** annotation claims non-null yet implementation returns null.
- **Configuration mismatch:** source set or IDE uses a different Error Prone profile.

Build a triage trace:

~~~text
Finding / suspected missed bug:
  Rule:
  Source file and method:
  Error Prone version and JDK:
  Compiler task actually analyzed:
  Concrete Java behavior:
  Reason for true/false positive, or missed path:
  Evidence (type, symbol, CFG, contract, test):
  Action (fix, model, rule config, suppression):
~~~

This information also helps decide **whether to write a custom bug checker** or switch to taint/bytecode tools when deeper analysis is needed.

## 31. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "javac build succeeded so there are no bugs." | javac checks language validity; logic bugs can still exist. |
| "Error Prone replaces javac." | Error Prone integrates into javac's compile pipeline. |
| "Error Prone is just an annotation processor." | It is a javac plugin, not merely a JSR 269 processor. |
| "Just adding the Error Prone dependency runs checkers." | Requires compiler integration, plugin activation, and right source tasks. |
| "Any javac plugin runs on every Java compiler." | Must consider javac, JDK, and module API compatibility. |
| "Error Prone definitely catches all SQL injection." | Does not include full whole-program taint analysis by default. |
| "Having Error Prone means NullAway is running." | NullAway is a separate integration/checker needing proper config. |
| "Same rule ID always reports identically across versions." | Matchers, severities, and fixes can change. |
| "ERROR severity means a bug definitely happens." | Compile-blocking level differs from runtime-path certainty. |
| "Disabling rules improves code quality." | It only removes that class of diagnostics. |
| "Tests/generated code don't need compile-time analysis." | Correctness, resource, secret, and runtime risks still remain. |
| "`@SuppressWarnings` fixes bugs." | Suppression changes reporting, not behavior. |
| "Zero findings means Error Prone ran completely." | Inspect tasks, rule enablement, classpath, and coverage. |
| "Auto-suggested fixes are always safe." | Review diffs, compile, and test. |
| "SpotBugs and Error Prone analyze the same artifact." | Error Prone works on source+javac; SpotBugs normally reads bytecode. |

## 32. Self-Check Exercises with Answers

### Exercise 1. Will `javac` Reject the Call?

~~~java
List<String> ids = List.of("1", "2");
boolean found = ids.contains(1);
~~~

**Question:** Why does it compile yet look suspicious?

**Answer:** `contains` accepts `Object`, so `Integer` is a type-valid Java argument. Yet the collection is declared to hold `String`, so passing `Integer` may reflect a data-model mistake. An incompatible-collection-type checker can flag it.

### Exercise 2. Was the Exception Thrown?

~~~java
if (!valid) {
    new IllegalArgumentException("invalid");
}
doWork();
~~~

**Question:** When `valid == false`, is `doWork()` called?

**Answer:** Yes, barring other errors. The `new` statement creates an exception object without `throw`ing it. Fix with `throw new IllegalArgumentException(...)` if stopping was intended.

### Exercise 3. String Equality

~~~java
return role == "ADMIN";
~~~

**Question:** Does this compare content or reference?

**Answer:** Reference. If content comparison is desired and `role` may be null, write `"ADMIN".equals(role)`.

### Exercise 4. Difference Between a Java Error and an Error Prone Error

**Question:** Are `int x = "hello";` and `List<String>.contains(Integer)` the same kind of error?

**Answer:** No. The first violates Java's type rules and is rejected by javac. The second can be valid Java yet suspicious in intent, inspected by a bug checker.

### Exercise 5. Adding the Dependency Only

**Question:** Is adding `error_prone_core` to dependencies enough to ensure javac runs Error Prone?

**Answer:** No. Compiler/plugin path integration, plugin activation, and actual compile tasks are needed. Use a smoke test for an enabled bug checker.

### Exercise 6. Maven and Annotation Processors

**Question:** Because a Maven snippet places Error Prone JARs in `annotationProcessorPaths`, can we conclude Error Prone is a JSR 269 processor?

**Answer:** No. That can be a way to place the JAR on the compiler's loading path; Error Prone operates as a javac plugin.

### Exercise 7. Build Failed Due to Module Access

**Question:** Should `@SuppressWarnings` be added to source to fix an `IllegalAccessError` when loading the javac plugin?

**Answer:** No. That is a JDK/plugin/module-access integration error. Cross-check supported version pairs and compiler settings rather than suppressing bug checkers.

### Exercise 8. OFF vs. WARN

**Question:** Is setting a checker to `OFF` equivalent to keeping it enabled and lowering severity to `WARN`?

**Answer:** No. `OFF` prevents the checker from emitting diagnostics under the configuration mechanism; `WARN` keeps diagnostics at warning level. This is a coverage difference.

### Exercise 9. Test Fixture Intentionally Misusing an API

**Question:** If an analyzer's own test intentionally calls `contains(123)` on `List<String>`, is the finding a false positive?

**Answer:** Not necessarily. It can be an **expected true positive** testing the rule. Use expected-diagnostics mechanisms or appropriate exceptions instead of claiming the analyzer erred.

### Exercise 10. Generated Source Running in Production

**Question:** If generated Java source is excluded from Error Prone yet compiled classes are packaged into the production JAR, can we assert runtime code was checked by those Error Prone rules?

**Answer:** No. Confirm whether compile tasks analyzed generated sources, and whether another tool analyzed runtime bytecode/artifacts.

### Exercise 11. NullAway

**Question:** Does enabling default Error Prone prove `@Nullable String` cannot be improperly dereferenced?

**Answer:** No. A suitable nullness checker, clear configuration/annotation semantics, and coverage scope are needed. NullAway is a separate integration choice, not a default assumption.

### Exercise 12. Comparing Two Tools

**Question:** What is the main entry-point difference between Error Prone and SpotBugs?

**Answer:** Error Prone integrates while javac compiles Java source and uses AST/symbols/types. SpotBugs typically analyzes `.class` bytecode after compilation.

### Exercise 13. Severity and Certainty

**Question:** Does a checker at `ERROR` level prove the code always crashes at runtime?

**Answer:** No. `ERROR` is a diagnostic level that can fail compilation per policy. Whether a real bug triggers requires verifying contracts and execution paths.

### Exercise 14. Why Must Smoke Tests Include the Fixed Variant?

**Question:** Why fix the sample and re-compile after confirming a finding appeared?

**Answer:** To prove the rule responds to that exact violating pattern, reducing the chance of mistaking another build error for the desired diagnostic.

### Exercise 15. False Negative Due to Task Configuration

**Question:** `compileJava` runs Error Prone, yet the buggy code resides only in the test source set and `compileTestJava` does not run checkers. What is the main cause of the missing finding?

**Answer:** **Scope/task configuration**. Test code was not analyzed by a task running Error Prone; tuning main checkers higher will not help.

### Exercise 16. Rule Configuration for a Legacy Monorepo

**Question:** Should all checkers be set to ERROR right away if thousands of un-triaged findings exist?

**Answer:** Not always wise. Establish a baseline, prioritize high-signal checkers, triage false positives, promote groups into regression-blocking gates, and keep narrow exceptions.

### Exercise 17. Is a Custom Checker Alone Enough for Taint?

**Question:** Does a custom checker matching `AuditLog.writeRaw` automatically prove arguments at all call sites are untrusted data?

**Answer:** No. It can inspect API calls by symbol, yet proving taint origins across multiple helpers requires additional dataflow models.

### Exercise 18. `0 warnings` Without Knowing Compiler Details

**Question:** CI only displays `BUILD SUCCESS`, with no logs for rules, JDK, or `JavaCompile` tasks. Can we claim Error Prone ran properly?

**Answer:** No. Verify compiler integration, source tasks, rule profile, and a smoke test yielding an expected finding.

## 33. Quick Reference Workflow When Using Error Prone

~~~text
1. Identify the JDK and build tool invoking javac.
2. Select compatible Error Prone / integration plugin versions.
3. Wire the plugin into the exact JavaCompile/compiler goals.
4. Select checkers and severities according to risk.
5. Use a sample snippet to verify checkers actually run.
6. Read rule ID, message, source location, and API intent.
7. Fix code; if suppression is needed, scope narrowly and record rationale.
8. Verify coverage across main/test/generated and modules.
9. Re-run compile, tests, and required supplementary tools.
10. Bring into CI with baselines, gates, and transparent integration error logs.
~~~

When no issues are reported, ask: **"Is this a bug class that enabled checkers can detect, and was this file actually compiled with Error Prone?"** When a finding appears, ask: **"Which bug pattern is the checker catching, and does the fix match program intent?"**

## 34. Takeaways

**Error Prone adds bug-pattern checks to javac compilation**, utilizing syntax, symbol, and type information computed by the compiler. It can uncover **language-valid Java code that is semantically suspicious**, such as querying collections with incompatible types, instantiating exceptions without throwing them, or comparing strings by reference when content comparison was intended.

Error Prone's practical value comes from **placing diagnostics directly inside the compile feedback loop** and turning selected defect classes into **build-blocking conditions**. Achieving that requires properly configuring the javac plugin, classpath, JDK/toolchain, Gradle/Maven tasks, source sets, and checkers. A successful build or `0 warnings` does not prove all rules ran or all Java bugs were caught.

When reading Error Prone warnings in IDEs, builds, or CI, separate **javac errors, bug-checker findings, and tool integration failures**; verify rule, message, location, severity, and API contract. Combining Error Prone with tests, bytecode analysis, nullness, and dedicated SAST/taint according to risk improves Java code quality without confusing **compile-time bug-pattern detection** with **proving the entire program safe**.

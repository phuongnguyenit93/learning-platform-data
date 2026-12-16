# Distinguishing Application Code, Test Code, Generated Code, and External Libraries

A Java static analysis report stating **“0 critical errors”** is not enough to conclude that an application is bug-free. First we must ask: **“Which parts of the codebase were analyzed?”** In a real project, code is not just the developer-written classes under `src/main/java`. There are also test classes under `src/test/java`, code created by annotation processors or client generators, libraries packaged in `.jar` files, JDK APIs, plugins, and sometimes components loaded at runtime.

These groups serve different roles. Some are **targets to scan** for violations; some are used solely as **context** to resolve types, calls, and data propagation; some appear in the release package without appearing in the source tree; and some exist only for testing and are not deployed. Confusing these roles easily leads to **false positives**, **false negatives**, mis-scoped quality gates, or overly broad safety claims.

This lesson belongs to the **Analysis Scope** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It focuses on distinguishing **application code**, **test code**, **generated code**, and **external libraries**, and then applying that distinction when reading warnings, designing Java source/bytecode inspection pipelines, and integrating static analysis into IDEs, builds, and CI.

## 1. Learning Objectives

After this lesson, you can:

1. Identify the four code groups by **origin, purpose, lifecycle, and path into the product**.
2. Distinguish a component that is **directly analyzed**, **loaded as dependency/context**, **modeled by summary**, **excluded from the scan**, or **unresolved**.
3. Understand the differences among **source root**, **source set**, **classpath**, **entry point**, **rule scope**, and **quality gate scope**.
4. Explain why skipping tests or generated code is sometimes reasonable, yet does not automatically eliminate all risks coming from them.
5. Read data paths across `application → generated → library` boundaries and recognize flow breaks that cause missed warnings.
6. Audit the scope of a Java scan using Maven/Gradle without mistaking a build command for having enabled all rules.
7. Produce honest `coverage/scope` reports, design suitable analysis profiles for IDEs, builds, and CI, and interpret `PASS` results within their true boundaries.

## 2. Four Code Groups: Identification and Meaning

### 2.1. Application Code

This is the code implementing business or infrastructure behavior directly maintained by the development team: controllers, services, repositories, domain models, adapters, Java configuration, and similar components.

In a conventional Java project:

```text
src/main/java/com/example/app/
    OrderController.java
    OrderService.java
    OrderRepository.java
```

Application code is typically the **primary target of rules** such as nullability, resource leaks, dataflow, concurrency, and taint analysis. However, merely residing in `src/main/java` does not guarantee packaging: the build tool can still include/exclude files depending on configuration. Conversely, application code may also reside in other source roots.

### 2.2. Test Code

Test code is used to verify or support verification of behavior:

```text
src/test/java/com/example/app/
    OrderServiceTest.java
    FakeOrderRepository.java
    OrderControllerIntegrationTest.java
```

It may contain JUnit tests, mocks, fakes, test fixtures, or data-generation utilities. In standard Java/Maven/Gradle setups, test sources are compiled separately and are **not part of the full production deployment payload**. Nevertheless, tests can run in CI, interact with real systems, and access secrets/test databases; therefore, test code should not be called “harmless” or “unnecessary to check.”

### 2.3. Generated Code

Generated code is source or bytecode produced by tools from schemas, annotations, templates, IDLs, protocols, or other specifications. For example:

- An annotation processor generates a mapper/adapter class implementing an interface.
- A client generator creates API-calling code from OpenAPI/IDL.
- A source generator builds a parser from a grammar or creates classes from a schema.
- Build tools create additional sources, or the compiler generates helper classes/lambda artifacts in bytecode.

Examples of common locations, **not hard rules**:

```text
build/generated/sources/annotationProcessor/java/main/...
target/generated-sources/annotations/...
src/generated/java/...    # if custom-configured by the project
```

The key identifier is **how it is created and who owns the source logic**, not merely the folder name. If a developer hand-writes into `generated`, it does not automatically become generated code. If a class is produced by a generator and committed into `src/main/java`, it still has a generated provenance.

### 2.4. External/Third-Party Library Code

External libraries are code brought in from dependencies or other systems, usually as `.jar` files, modules, bytecode, or runtime services. For example:

```text
Maven/Gradle dependency:
    group:artifact:version

Classpath:
    a-library.jar
    framework.jar

Java platform:
    java.base, java.sql, ...
```

JDK APIs are typically treated as **platform code worthy of modeling**, which is distinct from third-party libraries in terms of version governance or supply chain. Both can appear in the call graph and require appropriate summaries.

**Note:** A library being used in code does not mean all of its classes are scanned like application source. Many analyzers use libraries only to resolve calls, types, annotations, or summaries; the extent to which library bodies are analyzed depends on the tool/configuration.

### 2.5. Comparison Table

| Group | Typical origin | Runtime role | Edit rights & ownership | Typical analysis focus |
| --- | --- | --- | --- | --- |
| **Application** | Maintained by developers; product source | Request handling, business logic, system integration | Project team holds primary ownership | Direct scan and fix bugs at source |
| **Test** | Tests, fixtures, mocks, helpers | Typically runs in tests/CI; not auto-deployed | Editable by project team | Test quality, data safety, test-specific rules |
| **Generated** | Annotation processors, code generators, compiler | Can **actually run in production** if packaged | Usually fix templates/schemas/generators rather than output | Bugs in generated code; dataflow boundaries; provenance |
| **External library** | JAR/dependency, JDK, framework | Can be a core part of runtime | Select/upgrade versions, configure, report upstream, wrap | Call graph/summaries, API contracts, dependency risks |

**Do not classify solely by file location.** A test utility module can be accidentally referenced by a runtime dependency. A package named `com.example` may contain generated sources. An internal JAR may still be an **external dependency relative to the scanned module**, even if developed by the same company.

## 3. Two Different Questions: “Is the Code Scanned?” and “Is the Code Used as Context?”

A concept more important than folder names is **the role a piece of code plays in an analysis run**.

| Component status | Practical meaning | Conclusions that can be drawn |
| --- | --- | --- |
| **Analysis target** | The analyzer directly inspects its code points to produce findings | Warnings can be attached to this component itself |
| **Resolved dependency/context** | The analyzer reads types, signatures, annotations, bytecode, or info to understand calls from targets | Context exists, though rules may not run across the whole dependency body |
| **Modeled by summary** | Behavior is represented by pre/postconditions, effects, taint propagators, or sinks/sources | Calls can be analyzed across it without scanning the entire library body |
| **Excluded by policy** | Intentionally omitted from analysis targets per configuration | `0 findings` does not mean the component is safe |
| **Unavailable/unresolved** | Missing code, classpath, metadata, or modeling capability | Results may be less accurate; consider fallbacks/unknowns |
| **Out of runtime package** | Not included in the final artifact/product under the active config | Does not run directly as production code in that deployment scope; may still run in tests/build |

A single component can simultaneously be a **target** and **context** for other components. A framework JAR may be used to build the call graph without having style rules applied; generated source may be present in the production artifact while excluded from error reporting to reduce noise.

### 3.1. Why “Present on the Classpath” Does Not Equal “Scanned”

The classpath tells the compiler and analyzer where to find classes and APIs. However, a scanner may do:

```text
Targets:
    com.example.app.**

Analysis context:
    framework.jar
    payment-client.jar
    java.sql.*

Rules applied for findings:
    only to Targets
```

In this setup, it can resolve the `Client` type and the `client.send(...)` call using `payment-client.jar`, yet **not emit style or bug warnings for every method inside that JAR**. If the tool performs interprocedural analysis, it may still traverse some calls in the JAR depending on policy.

### 3.2. Why “Built File” Does Not Equal “Analyzed File”

The compiler's job is to produce bytecode from valid source according to language checks. A successful compilation does not prove there are no NPEs, SQL injections, or resource leaks.

Similarly, `mvn test` or `gradlew test` may compile and run tests without **automatically enabling every analyzer**, and `mvn verify`/`gradlew check` runs only the plugins/tasks wired into the lifecycle or task graph.

### 3.3. Independent Scope Dimensions

```text
Scope = {
    code roots / artifacts,
    languages & bytecode versions,
    rule sets / rule applicability,
    entry points & reachable call graph,
    classpath & library models,
    exception / heap / concurrency model,
    exclusions / suppressions / analysis budget,
    build revision & deployment assumptions
}
```

“Scanned 100% of source files” does not mean “checked 100% of paths” or “covered all safety properties.” Code scope, rule scope, and semantic scope are distinct axes.

## 4. Example Java Project Structure

A project might look like this:

```text
project/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/app/
│   │   │       ├── CustomerController.java       [application]
│   │   │       ├── CustomerService.java          [application]
│   │   │       └── CustomerMapper.java           [interface]
│   │   └── resources/
│   └── test/
│       └── java/
│           └── com/example/app/
│               ├── CustomerServiceTest.java      [test]
│               └── FakeCustomerClient.java      [test support]
├── build/
│   └── generated/
│       └── sources/
│           └── annotationProcessor/
│               └── java/main/.../
│                   └── CustomerMapperImpl.java   [generated]
└── dependencies:
    ├── mapping-framework.jar                     [third party]
    ├── jdbc-driver.jar                           [third party]
    └── Java platform modules                     [JDK]
```

This is an **illustrative layout** using Gradle-style directories. A Maven project may use `target/generated-sources/annotations`; multi-module projects or pre-build generated sources can have completely different layouts.

### 4.1. Diagram of Execution Paths and Where Analysis Can Traverse

```mermaid
flowchart LR
    U["HTTP request"] --> A["Application:<br/>CustomerController"]
    A --> B["Application:<br/>CustomerService"]
    B --> G["Generated:<br/>CustomerMapperImpl"]
    G --> L["Library:<br/>client/driver/API"]
    T["Test code:<br/>CustomerServiceTest"] -. "calls for testing" .-> B
    M["Library model / summary"] -. "explains effects, return" .-> L
```

The diagram shows that **test code** is typically a calling branch for testing purposes, whereas **generated code** and **libraries** can sit **directly on the production processing path**. If we inspect only `CustomerService` without understanding mapper and library behavior, we can lose track of data or state at call boundaries.

## 5. Application Code: Usually the Main Focus, Still Needs Proper Scoping

### 5.1. Example Bug in Application Code

```java
final class CustomerService {
    int displayNameLength(Customer customer) {
        return customer.getDisplayName().length();
    }
}
```

Suppose `Customer` can be created with `displayName == null`. A nullability rule needs to:

1. Resolve `Customer.getDisplayName()` as returning `String`.
2. Know the getter's contract/behavior: whether it can return `null`.
3. Analyze the `length()` call and prior conditions.
4. If a real path returns null and then dereferences it, emit a warning in application code.

If the getter is created by a generator or library, the **reporting site** may be inside `CustomerService`, while the **evidence** depends on code outside the application target.

### 5.2. Package-Based Scope Does Not Guarantee True Boundaries

```text
include com.example.app.*
exclude com.example.generated.*
```

This is only an **illustrative convention**, not configuration syntax for any specific tool. Package names can hide true source origins: generated classes sometimes reside in `com.example.app` to implement internal interfaces, while handwritten application code may sit in `com.vendor.adapters`.

To audit scope, prioritize **actual data from build/source sets/artifacts and analyzer configuration**, rather than inferring solely from package names.

### 5.3. Code Running in Production Outside the Repository Source

A Java system can load implementations from:

- External dependency JARs;
- Plugins via `ServiceLoader` or framework configuration;
- Reflection or dynamic proxies;
- Build-time or runtime code generators;
- JNI/native code or components outside the JVM.

If the analyzer cannot resolve these call targets, results for application code may miss critical behavior. **Evidence of “no bugs in application source” is insufficient for the code the product actually executes.**

## 6. Test Code: Not Packaged for Production, Still Worth Checking

### 6.1. Example Bug Existing Only in Tests

```java
import org.junit.jupiter.api.Test;

final class CustomerServiceTest {
    @Test
    void nullFixtureShouldBeFixed() {
        String fixture = null;
        int size = fixture.length(); // NPE in test code.
    }
}
```

If a scan configures only `src/main/java`, it may **not report** this bug. That does not mean tests are bug-free; it only means tests are **out of scope**. Running tests may also cause test failures, yet **test failures** and **static analysis findings** are two different outcomes.

### 6.2. Some Rules Should Be Applied Differently to Tests

Test code has different needs from production:

| Goal | For application code | For tests |
| --- | --- | --- |
| Real null/resource/concurrency bugs | Very important | Still important, especially resources causing flakiness |
| Hard-coded data | Potentially risky if real secrets | Fake fixtures are acceptable; real secrets are still dangerous |
| Long methods / many assertions | Maintainability concern | Different readability criteria may apply |
| Reflection/mocking | May be unusual in business logic | Common testing technique |
| Missing assertions | Less relevant in production | Potential test smell worth checking |
| I/O or network from tests | Depends on functional goals | Must control isolation, side effects, and CI speed |

Using the **exact same rigid policy** for production and tests can produce many false positives under test conventions. Yet excluding **all** security/resource rules in tests can hide real errors: tests can read environment secrets or connect to real databases.

### 6.3. Test Dependencies vs. Runtime Dependencies

In common Java build layouts:

```text
Production sources + production dependencies
    -> production classes/artifact

Test sources + production classes + test dependencies
    -> test classes/run tests
```

Test-only dependencies usually do not end up in the production package under standard configurations, but you should not infer from `testImplementation`/`test` names and skip verifying the actual artifact. A custom task, shading, packaging, or module misconfiguration can alter package contents unexpectedly.

### 6.4. Should Taint Analysis Be Enabled for Tests?

It can be enabled, provided you define **which sources/sinks are useful**. For instance, an integration test might send custom HTTP payloads to a test server; those inputs may be intentionally crafted to test bad scenarios. A rule stating “test sends dangerous string to server” does not prove test code is vulnerable.

Conversely, if a test reads real credentials and writes them to CI logs, that remains a risk worth detecting. **How the data is used** determines the meaning of a finding.

## 7. Generated Code: Not Handwritten, Yet Can Actually Run

### 7.1. Example Interface and Generator-Created Implementation

Suppose application source declares:

```java
interface CustomerMapper {
    CustomerView toView(CustomerRecord record);
}
```

An annotation processor or mapping tool (hypothetical) may generate the implementation:

```java
// Illustrates generator-produced output.
final class CustomerMapperImpl implements CustomerMapper {
    @Override
    public CustomerView toView(CustomerRecord record) {
        if (record == null) {
            return null;
        }
        CustomerView view = new CustomerView();
        view.setDisplayName(record.getDisplayName());
        return view;
    }
}
```

If `record.getDisplayName()` can be null, copying in the generated mapper can propagate null into `view`. The caller:

```java
CustomerView view = mapper.toView(record);
return view.getDisplayName().length();
```

risks a null dereference even though **the assignment creating that relation** sits inside generated code. If the analyzer does not inspect the mapper's body, it must use a sufficiently accurate **summary/model**; otherwise it may over-report or miss the bug.

### 7.2. Excluding Generated Code: Gains and Losses

A team may intentionally **not report style/maintainability issues** on generator outputs because:

- Files will be overwritten on rebuild.
- Source authors do not directly edit those files.
- Warnings repeated thousands of times make reports noisy.
- Many fixes belong in the **template/schema/generator**.

However, distinguish **not displaying findings in generated code** from **not using generated code during flow analysis**.

| Policy | Meaning | Risk if misunderstood |
| --- | --- | --- |
| Exclude generated from style rules | Reduces noise on non-hand-edited code | Usually acceptable if critical rules are still accounted for |
| Do not emit findings in generated source, still use as context | Allows tracking data paths across boundaries | Must verify the tool actually supports this |
| Neither analyze nor model generated bodies | Calls through mappers become opaque/unknown | Loses null/taint/heap flow or creates false warnings |
| Omit generated code from build | Can break builds or use stale versions | Scan does not reflect the deployed artifact |

### 7.3. Fixing Bugs at the Generation Source

If a bug is found in generated output:

1. Identify the **generator**, its version, and schema/annotation/template inputs.
2. Determine whether it is a **bug in generation logic** or an incorrect contract in application source.
3. Fix the **source of truth**: template, mapper configuration, schema, annotation, or generator.
4. Re-run generation and rebuild; do not merely patch `*Impl.java` where it may be overwritten.
5. Add tests verifying that the newly generated output does not reintroduce the bug.

An exception is when a project intentionally version-controls generated output and allows manual patches; in that case, a process must ensure regeneration does not lose fixes.

### 7.4. Generated Code and Compilation Order

An analyzer reading **source** may run before generated code exists; an analyzer reading **bytecode** may see the implementation after compilation/annotation processing. There is no universal guarantee that “an analyzer running after compile will emit findings on every generated class”: target filters, classpaths, line mappings, rule support, and exclusions still apply.

Therefore, check **when generation runs** and **which artifacts the scanner actually reads**.

## 8. External Libraries: Call Context vs. Scanning Library Internals

### 8.1. Signatures Alone Are Not Enough

```java
// Hypothetical API in an external JAR.
interface ExternalFormatter {
    String format(String input);
}

static int use(ExternalFormatter formatter, String raw) {
    String result = formatter.format(raw);
    return result.length();
}
```

From the signature `String format(String)` alone, we **do not know**:

- Whether `result` is always non-null;
- Which exceptions the method can throw;
- Whether `format` depends on/preserves taint from `raw`;
- Whether it reads/writes receiver state, caches, or other heap locations;
- Whether multiple interface implementations exist at runtime.

If the code/JAR/model is unavailable, the analyzer should not assume “formatter always returns a non-null string with no effects.” It can keep the result unknown under a conservative model, or report insufficient evidence.

### 8.2. Three Ways to Handle Dependencies

| Approach | What does the tool see? | Trade-offs |
| --- | --- | --- |
| **Analyze library bytecode** | JVM method bodies, calls, heap operations | Can be more accurate, though costly; native/reflection remain hard |
| **Use API contracts/summaries** | Preconditions, return values, effects, taint sources/sinks/propagators | Efficient if summaries are accurate; error-prone if library version changes |
| **Unknown-call modeling** | Types, signatures, and unknown effects/returns per policy | Conservative causes false positives; overly optimistic causes false negatives |

Do not assume only Java source can be analyzed: `.class` bytecode inside JARs can be leveraged by many analyzers. Conversely, incomplete, optimized, obfuscated JARs or native wrappers make reasoning difficult.

### 8.3. Direct and Transitive Dependencies

An application may declare `library-A`; `library-A` in turn depends on `library-B`. Even if developers never import `library-B`, runtime may still execute its code. That is a **transitive dependency**.

Thus, when asking “were external libraries sufficiently scanned?”, you need to know:

- The actual resolved dependency graph/versions;
- Compile, test, and runtime classpaths;
- Class loaders, plugins, optional dependencies, and shading;
- Libraries packaged/loaded at execution time;
- Version conflicts or replacements during deployment.

**A correct classpath for an analysis run does not prove the final runtime classpath is identical.** Reconcile with the build/deployment artifact.

### 8.4. SAST and Dependency Vulnerability Checks Are Two Different Tasks

**SAST** typically targets code/dataflow properties; **Software Composition Analysis (SCA)** inventories components and checks them against vulnerability/license/dependency policy data.

For example:

```text
SAST result:
    No SQL text injection findings on analyzed paths.

SCA result:
    A dependency has a known-vulnerability advisory in the version used.
```

The two results **do not contradict each other**. Nor can `0 SCA alerts` prove application code has no logic bugs. Assessing whether a dependency vulnerability is actually exploitable also requires version, usage paths, environment, exploit conditions, and further evidence.

## 9. Cross-Boundary Example: Application → Generated Code → Library

Suppose an application handles a display name from a request, passes it through a generator-created mapper, and sends it to a renderer from an external JAR:

```java
// (1) Application code
static void showProfile(
        String requestName, CustomerMapper mapper, ExternalRenderer renderer) {
    CustomerRecord record = new CustomerRecord(requestName);
    CustomerView view = mapper.toView(record);
    renderer.render(view.getDisplayName());
}
```

Model assumptions:

- `requestName` enters from an HTTP controller and carries label `UNTRUSTED`.
- `CustomerMapper.toView` has a generated implementation **copying the `displayName` field**.
- `ExternalRenderer.render` resides in a library and, **if** it uses this name as raw HTML text without context-appropriate encoding, can be an XSS sink.

Do not conclude every renderer is dangerous from the API name alone; **actual semantics** decide whether it is a sink.

### 9.1. Tracing the Information Flow

```mermaid
flowchart TD
    S["HTTP input<br/>UNTRUSTED"] --> A["Application:<br/>CustomerRecord.displayName"]
    A --> G["Generated Mapper:<br/>copy displayName"]
    G --> B["Application:<br/>CustomerView.displayName"]
    B --> L["ExternalRenderer.render"]
    L --> C["HTML output<br/>sink if rendered raw"]
```

To report a well-founded path, the analyzer needs to:

1. Identify the **source** in the application/controller.
2. Track fields and object construction across heap/aliases.
3. Resolve `mapper.toView` to the generated implementation, or use a summary `return.displayName ← argument.displayName`.
4. Know the semantics of `renderer.render` for the library version in use.
5. Confirm the sink interprets the string in an XSS-prone context and whether encoding/sanitization steps exist.

If **generated code is excluded from all analysis** and lacks a summary, taint may be lost at step `G`. If the **renderer library lacks a model**, the tool may miss the sink and emit no warning, even though the runtime flow exists.

### 9.2. Reporting Boundaries Need Not Equal Dataflow Boundaries

A reasonable policy could be:

```text
Findings report locations:
    application source only

Dataflow analysis context:
    application + generated implementation
    + selected library bytecode/summaries

Security policy:
    alert on relevant source-to-sink paths
```

This is a **configuration goal**, not a configuration file usable verbatim in any tool. Each analyzer has different capabilities and terminology. The key is not to equate “do not want style warnings in generated files” with “turn generated code into a total black box.”

## 10. Maven/Gradle: Distinguishing Source Sets and Execution Tasks

### 10.1. Basic Source Conventions

| Component | Typical Maven | Typical Gradle Java plugin |
| --- | --- | --- |
| Production Java source | `src/main/java` | `src/main/java` |
| Test Java source | `src/test/java` | `src/test/java` |
| Production resources | `src/main/resources` | `src/main/resources` |
| Test resources | `src/test/resources` | `src/test/resources` |
| Generated Java from annotation processing | `target/generated-sources/annotations` | `build/generated/sources/annotationProcessor/java/main` |
| Production classes | `target/classes` | `build/classes/java/main` |
| Test classes | `target/test-classes` | `build/classes/java/test` |

These paths are **common conventions**, not guarantees for every project. Multi-module builds, custom source sets, Kotlin/Groovy, protobuf, OpenAPI, Gradle plugins, and Maven plugins can change them.

### 10.2. A Build May Use Multiple Different Classpaths

Common concepts include:

```text
compileClasspath:
    dependencies needed to compile production source

runtimeClasspath:
    dependencies used when running production

testCompileClasspath:
    production classes + dependencies needed to compile tests

testRuntimeClasspath:
    dependencies to run tests
```

Exact names and resolution mechanisms depend on the build system; for example, `compileClasspath` and `testRuntimeClasspath` are familiar configurations in the Gradle Java plugin. An analyzer running on the **test classpath** can see libraries absent from production runtime.

### 10.3. Illustrative Source Set Configuration (Gradle Groovy DSL)

```groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDirs = ['src/main/java', 'src/extra/java']
        }
    }
    test {
        java {
            srcDirs = ['src/test/java']
        }
    }
}
```

This snippet **only illustrates Java source declaration**. To integrate generated sources, verify the actual code-generation plugin and its task dependencies; do not manually add a not-yet-created generated folder while ignoring execution order.

Putting `src/extra/java` into `main` means you cannot rely solely on `src/main/java` to conclude all application source was analyzed.

### 10.4. Maven and Lifecycles

```text
mvn test
mvn verify
```

Maven commands trigger lifecycle phases and plugins bound to them; **they do not automatically run every SAST/SCA tool**. `mvn test` executes up to the `test` phase in the main lifecycle (unless skipped or overridden), whereas whether a scanner inspects tests or dependencies is a **separate scanner setting**.

`gradlew check` likewise executes only the currently configured task graph. To know whether an analyzer ran, inspect the build configuration and task logs/outputs rather than inferring from the word `check`.

### 10.5. Distinguish Compile-Time Annotation Processors from Runtime Libraries

An annotation processor can run **during the build** to generate sources; the processor's own classes need not be present **in the runtime artifact**. Conversely, the generated mapper class can be compiled into the production artifact and actually execute.

Thus:

```text
Generator/annotation processor [build-time tool]
    -> Generated Java source [production target if compiled]
    -> Generated .class [production runtime if packaged]
```

You cannot lump all three under a single “generated code” label and dismiss the corresponding analysis responsibilities.

## 11. Rule Scope: Same Code, Different Policies

An analyzer can apply different rules to each group:

| Rule type | Application | Test | Generated | External library |
| --- | --- | --- | --- | --- |
| NPE/dataflow correctness | Priority | Worth considering | Valuable if affecting runtime | Usually via summary/selected bytecode |
| Resource leak | Priority | Valuable for test reliability | Watch if opening production resources | API contracts and call paths |
| Security taint | Priority | Selective per threat model | Preserve flow through generated code | Needs source/sink/propagator models |
| Style/naming | Suitable | Separate profile possible | Usually low value if auto-generated | Outside project governance scope |
| Test smells/assertions | Generally unsuitable | Useful | Usually not applied | Not applied |
| Dependency vulnerabilities/licenses | Complement with SCA | Consider test dependencies too | Depends on generator/runtime | Target of SCA/dependency review |

These are **policy design recommendations**, not claims about what a specific tool scans by default.

### 11.1. Ignoring Does Not Mean Safe

Suppose a report shows:

```text
Application targets:        120 classes
Generated targets:          excluded
Test targets:               excluded
External library findings:  disabled
Result:                     PASS
```

The proper conclusion is **the scan met the policy over the 120 application classes**. It does not prove generated code or tests are bug-free, libraries have no vulnerabilities, or all interprocedural paths are preserved across boundaries.

### 11.2. Difference Between Exclusion and Suppression

| Mechanism | Meaning |
| --- | --- |
| **Exclude target** | Do not apply rules or directly scan a group of code |
| **Suppress finding** | A finding/rule triggers, but it is decided to hide or accept it in a specific scope |
| **Disable rule** | Do not run/report a check category in the profile |
| **Skip analysis due to error/timeout** | Tool did not finish; not an accepted risk decision |
| **Library model** | Tells the analyzer behavior even without emitting findings inside the library |

If all generated sources become `excluded`, verify whether the analyzer still keeps them as context. If a package-level suppression hides all security findings, it can mask bugs in production-executed generated code.

## 12. False Positives and False Negatives from Mis-Scoped Analysis

### 12.1. False Positive Due to Missing Library Summary

```java
static int safeLength(String value) {
    return java.util.Objects.requireNonNullElse(value, "").length();
}
```

By the contract of `Objects.requireNonNullElse`, with a non-null fallback argument, the result is non-null. An analyzer unaware of the API semantics may assume the return from an “unknown” call can be null and falsely warn at `length()`. This can be a **false positive due to a missing library model**, not evidence of a real NPE path from a null receiver.

Note: this code requires a Java version with `requireNonNullElse` (Java 9+). It can be fixed with an accurate summary rather than disabling the entire nullability rule.

### 12.2. False Negative Due to Assuming a Library Has No Effects

```java
static int afterExternalCall(Box box, ExternalUpdater updater) {
    java.util.Objects.requireNonNull(box);
    updater.update(box); // May modify box.label.
    return box.label.length();
}
```

Suppose `Box.label` is initially non-null. If `updater.update`’s implementation can assign `box.label = null`, the `length()` call can throw NPE. An analyzer treating the external call as a **no-op** because it lacks the JAR body can miss the bug path.

Possible heap effects must be preserved, bytecode analyzed, or reliable contracts/summaries used. **Not knowing a body does not mean there are no side effects.**

### 12.3. False Positive from Scanning Tests with Unsuitable Rules

```java
@Test
void shouldRejectInvalidValue() {
    IllegalArgumentException ex =
            org.junit.jupiter.api.Assertions.assertThrows(
                    IllegalArgumentException.class,
                    () -> parsePositive("-1"));
    org.junit.jupiter.api.Assertions.assertNotNull(ex);
}
```

An overly coarse rule that merely detects test code **calling an API with a negative string** might label it “passing invalid data,” even though this is an **intentional test** verifying behavior on bad input. Do not delete the test; understand the rule and its applicability scope.

### 12.4. False Negative from Scanning Only Application Source

If a generated mapper in production accidentally omits a field check, yet the scanner applies security rules only to handwritten code and **does not traverse the mapper**, the bug path can be severed between caller and callee. A green report does not mean the execution path is protected.

This is the difference between **“do not report findings on generated source”** and **“do not model generated source.”**

### 12.5. Not Every Scope Error Is Solved by “Scanning More”

Scanning all dependency sources can sharply increase cost and report thousands of issues not owned by the application team. A better strategy may be:

- Keep application + runtime-generated code as **analysis targets** for selected security/correctness rules.
- Use **library summaries** for JARs with stable APIs.
- Apply **SCA** for dependency inventory and relevant advisories.
- Separate test-only policies from runtime policies.
- Reserve deep scanning for critical source/sink flows.

The goal is **sufficient scope for the property to be proven**, not “reading more files proves more things.”

## 13. Synthesis Diagram: Sources, Targets, and Analysis Context

```mermaid
flowchart TD
    A["Build inputs"] --> B["Production application source"]
    A --> C["Test source"]
    A --> D["Generator / annotations / schema"]
    D --> E["Generated source / bytecode"]
    A --> F["External JARs + JDK"]
    B --> G["Production artifact"]
    E --> G
    F --> H["Runtime classpath / platform"]
    G --> I["Running Java application"]
    H --> I
    B --> J["Analyzer targets"]
    C -. "test profile" .-> J
    E -. "target or context per rule" .-> J
    F -. "bytecode / summaries / models" .-> J
    J --> K["Findings + coverage + assumptions"]
```

Paths from source to artifact, from tests to test runs, and from dependencies to runtime **depend on actual configuration**. The diagram does not claim every JAR on the compile classpath is packaged or every generated class exists at runtime.

## 14. How to Audit the Scope of a Static Analysis Run

An inspection procedure that can be done **without** directly modifying the analyzer implementation:

1. **Pin the code revision**: commit/revision, branch, modules, release artifact.
2. **Identify sources**: source roots, source sets, generated roots, test fixtures, and compiler outputs.
3. **Identify dependencies**: compile/test/runtime classpaths, direct/transitive dependencies, JDK target, and library models.
4. **Identify scanner inputs**: does the tool actually receive source files, class dirs, JARs, or both?
5. **Identify rule profiles**: which rules apply to production/test/generated? Which rules are disabled, and what thresholds apply?
6. **Identify exclusions**: is code omitted from findings, from analysis, or both? Are there suppressions?
7. **Inspect call graph/entry points**: how are framework callbacks, reflection, plugins, test entry points, and unknown calls handled?
8. **Inspect execution results**: did the job/task succeed? Were there partial scans, timeouts, parse errors, or class-resolution warnings?
9. **Reconcile with build artifacts**: do generated classes/mappers and critical runtime dependencies match what the analysis assumed?
10. **Document conclusions**: limit claims strictly to the rule set, scope, and assumptions verified.

### 14.1. Auditable Scope Manifest Template

Example **descriptive YAML**, not any product's syntax:

```yaml
analysis:
  revision: "<commit-hash>"
  javaTarget: "17"
  analyzer: "<tool-and-version>"
  ruleProfile: "<profile-and-version>"
  directTargets:
    - "production Java source and classes"
    - "generated production classes for security dataflow"
  separateTestProfile:
    - "test Java source/classes"
  context:
    - "resolved third-party JARs"
    - "JDK APIs and models"
  exclusions:
    - "generated naming/style warnings"
  requiredEvidence:
    - "scan logs and class resolution results"
    - "timeouts, skips and suppressed findings"
    - "resolved runtime dependency inventory"
  result: "NOT_A_GLOBAL_SECURITY_PROOF"
```

These fields help others understand **what was read** and **what was deliberately not checked**. Never use a placeholder `<commit-hash>` as the output of a real run.

### 14.2. Four Questions Every Report Should Answer

| Question | Example of a good answer |
| --- | --- |
| **Where was scanned directly?** | “Modules `core` and `api`, production classes of commit `X`.” |
| **What was used as context?** | “Resolved dependency JARs, selected API summaries, generated mapper bytecode.” |
| **What was excluded and why?** | “Test style checks under a separate profile; generated naming warnings excluded.” |
| **What is still missing?** | “Dynamic plugins unresolved; 2 methods timed out; runtime config unverified.” |

A `0 critical issues` report that cannot answer these questions is easily misused in release decisions.

## 15. Designing Scope for IDEs, Builds, and CI

### 15.1. IDE

In the IDE, prioritize fast feedback for the file/method being edited and the dependencies needed to understand types, flows, and contracts. Generated code may appear only after compilation; the IDE may show missing-symbol errors when generation has not run.

Do not infer “the IDE reports nothing” means a project-wide analyzer will report nothing. IDEs may use smaller rule profiles, stale caches, or partial analysis.

### 15.2. Build

In a build, configuration might look like:

```text
compile production sources
generate required sources
run production static analysis
compile/run tests
run test-specific static analysis
package and verify artifacts
```

This is an **illustrative order**; actual tasks depend on the tool, and some analyzers run in parallel or on sources before compilation. In particular, test-only dependencies must not be mixed with runtime dependencies when evaluating the shipped product.

### 15.3. CI / Pull Requests

A balanced strategy:

| Profile | Targets | Context | Goal |
| --- | --- | --- | --- |
| **Fast on PR** | Changed application code; relevant targets | Required generated code + library contracts | Fast, actionable new bug reporting |
| **Deep production** | Application + relevant runtime-generated code | Resolved runtime dependencies/selected bytecode | NPE, dataflow, taint, resources, interprocedural |
| **Test quality** | Tests, fixtures, mocks | Test dependencies + production classes | Flakiness, test smells, resource leaks, secrets |
| **Dependency inventory** | Resolved dependency graph and artifacts | Advisory/policy data when available | SCA, licenses, known-vulnerability triage |

Not every tool supports all profiles or selective analysis. When a code change affects a shared callee, looking only at **changed lines** without analyzing affected callers can miss interprocedural impacts.

### 15.4. CI Gates Must Enforce the Right Policy

```text
GATE = PASS
when: no NEW blocker findings in configured production analysis
      AND scanner task completed successfully
      AND required targets were available
      AND timeout/skip policy was satisfied
```

This is a **policy condition template**, not syntax for any specific CI system. If rules apply only to application code, the gate does not guarantee tests/generated code/libraries are issue-free. If generated code enters the artifact without being scanned directly, check whether it is used as **sufficiently trustworthy context** for security flows.

## 16. Interpreting Results by Scope

| Statement | Well-founded? | Why |
| --- | --- | --- |
| “No NPEs detected in scanned production targets.” | **Possibly** | If rules, logs, results, and documented scope align |
| “No NPEs detected, so tests will not fail.” | **No** | Tests may be out of scope and fail for other reasons |
| “Skipping generated code because it is guaranteed correct.” | **No** | Generated output can contain runtime bugs |
| “A JAR is on the classpath, so the entire JAR was checked.” | **No** | Classpath is resolution context, not automatically an analysis target |
| “SCA ran, so SQL injection is impossible.” | **No** | SCA and SAST inspect different properties |
| “No findings shown in generated files, yet taint is still tracked through them.” | **Possibly** | If the tool supports reporting filters and analyzes/models the body accordingly |
| “A test source set compiled, so the scanner definitely scanned it.” | **No** | Compiler and analyzer have different scopes/tasks |
| “No findings on app source = entire deployed system is secure.” | **No** | Rule scope, runtime libs, config, generated code, concurrency, and external systems remain |

**Principle:** Every conclusion must be tied to **code revision, source/artifact targets, dependency models, rule set, execution status, and limitations**. When any of those is unknown, maintain an appropriate level of certainty.

## 17. Practice Exercises with Answers

### Exercise 1. Classifying the Four Groups

Given these items:

1. `src/main/java/.../PaymentService.java` written by a developer.
2. `src/test/java/.../PaymentServiceTest.java` using JUnit.
3. `build/generated/sources/.../PaymentMapperImpl.java` generated by an annotation processor.
4. `payment-sdk-2.x.jar` declared as a runtime dependency.

**Question:** Classify them and indicate whether they can be present at runtime.

**Answer:** (1) application code, typically compiled into production; (2) test, typically run in tests/CI rather than deployed; (3) generated code, can be compiled into production and actually run; (4) external library, can be a runtime dependency. **Final conclusions require reconciling packaging/runtime configuration**; a path or dependency name alone is not absolute proof.

### Exercise 2. On Classpath, Yet Zero Findings

An analyzer loads `external-client.jar` to resolve types; the report lists issues only in `com.example.app`.

**Question:** Can we say the entire library was scanned?

**Answer:** No. The JAR may only serve as **resolved dependency/context**, not a direct target for all rules. Check analyzer logs/configuration and whether it uses bytecode/summaries to track behavior across calls.

### Exercise 3. Test Has an NPE While Production Scan Is Green

`CustomerServiceTest` calls `nullValue.length()`; the production scanner excludes `src/test/java`.

**Question:** Is there a contradiction if the production report says `PASS` while the test fails?

**Answer:** No. Two different checks and targets are involved. Production `PASS` reflects only the production rule set and scope. Tests can fail when executed; test-specific analysis can be enabled if needed.

### Exercise 4. Can Generated Code Be Completely Ignored?

A generated mapper copies a nullable field; the service uses the output and calls `length()` without a guard. The team excludes all generated sources from direct findings.

**Question:** When is excluding relatively safe, and when is it dangerous?

**Answer:** Suppressing style/naming in generated output can be reasonable. However, if the analyzer does not read the mapper's body/summary, it can lose nullability relationships and miss the NPE in the service. Keep full analysis context or contracts; fix bugs in the schema/template/generator if output is wrong.

### Exercise 5. A Library with Unknown Behavior

`ExternalFormatter.format` returns `String`, with no source/bytecode/model in the analyzer.

**Question:** Can we assume the return value is always non-null?

**Answer:** No. A `String` signature provides no runtime non-null guarantee in standard Java. You need a trustworthy summary or a conservative/unknown model to avoid wrong conclusions in callers.

### Exercise 6. Separating Different Scopes

A test quality rule flags “test has no assertions”; an SQL injection rule flags raw SQL from HTTP. The team wants to run one shared profile across both production and tests.

**Question:** What problem arises, and how should it be organized?

**Answer:** Assertion rules do not fit many production methods; tests intentionally feeding dangerous data can trigger contextless security alerts. Separate **test-specific** and **production/security** profiles, while retaining useful safety rules in tests (secret leaks, resource leaks) at appropriate levels/conditions.

### Exercise 7. Dependency Vulnerability vs. SAST

SAST emits no injection warnings, but SCA reports a library version has a security advisory.

**Question:** Do the two results contradict each other?

**Answer:** No. SAST checks modeled code/flow properties; SCA inventories dependencies and matches advisories. Handle dependency vulnerabilities according to version, exploitability, usage paths, and policy. Neither result invalidates the other.

### Exercise 8. Does the Build Tool Automatically Enable the Scanner?

A project runs `gradlew check` successfully; there are no logs from any static analysis plugin and the task graph is unknown.

**Question:** Can we say static analysis ran?

**Answer:** Insufficient evidence. `check` executes whatever tasks are wired into the build; inspect plugins, task graph/logs, target sets, rule configuration, and scanner exit status. `BUILD SUCCESSFUL` alone is not a SAST guarantee.

### Exercise 9. External Library Writes to the Heap

`updater.update(box)` can assign `box.label = null`; the analyzer lacks the library and treats the call as a no-op.

**Question:** What risk arises if subsequent code calls `box.label.length()`?

**Answer:** There is a risk of a **false negative** NPE if the analyzer assumes `label` remains unchanged. Analyze library bytecode, use summaries capturing write effects, or apply conservative unknown-call effects. Having the signature on the classpath does not equal knowing side effects.

### Exercise 10. Writing an Honest Conclusion

A scan applies nullability rules only to production source; excludes generated/test files from findings; uses dependencies solely for type resolution. The result is `0 issues`.

**Question:** Write a non-overclaiming conclusion statement.

**Answer:** “No nullability findings were reported in production source targets under the executed rule set and configuration. Generated/test sources were not direct finding targets; dependencies were used primarily as resolution context. This result does not prove the entire runtime or excluded components are bug-free.” If uncertain whether the analyzer tracks effects across calls, add “interprocedural models/coverage unverified.”

### Exercise 11. Custom Source Root

Gradle declares `sourceSets.main.java.srcDirs = ['src/main/java', 'src/extra/java']`, but the scanner is configured to scan only `src/main/java`.

**Question:** What scope problem occurs?

**Answer:** `src/extra/java` belongs to the production main source set yet may be omitted from direct scanning. Compilation success does not compensate for this gap. Configure the scanner to take targets from the right source set/build outputs or include the additional source root.

### Exercise 12. Generated Code Before Compilation

An annotation processor generates `CustomerMapperImpl` during compilation, yet the source scanner runs before generation and has no mapper summary.

**Question:** How can analysis flow quality be improved?

**Answer:** Check task ordering and whether the scanner can run after generation/compilation or analyze generated bytecode; otherwise, provide a trustworthy summary/contract for the mapper. Check logs/class resolution to ensure the scanner actually recognizes the implementation. It is not strictly necessary to scan all output for style rules.

## 18. Scope Review Checklist Before Accepting a Report

1. **Code ownership:** which parts are developer-written, test, generator-produced, or library code?
2. **Runtime presence:** which classes/artifacts are actually present in the deployment?
3. **Direct targets:** which files/classes/modules did the analyzer actually scan and emit findings for?
4. **Context/models:** were dependency JARs, JDK, and generated implementations used to reason about calls/heap/taint?
5. **Test scope:** does test code have a separate profile, get excluded, or get analyzed together?
6. **Generated scope:** were only style reports skipped, or were dataflow edges dropped too?
7. **Dependencies:** are classpaths, transitive dependencies, JDK version, summaries, and SCA aligned?
8. **Rule applicability:** does the same rule mean the same thing on app/test/generated code?
9. **Reachability:** are framework callbacks, reflection, plugins, and dynamic dispatch missing?
10. **Completion:** are parse errors, timeouts, skipped methods, and unknowns explicitly recorded?
11. **Provenance:** are commit, build artifact, tool version, profile/exclusions reproducible?
12. **Assurance:** is a `PASS` statement properly bounded to what was actually checked?

## 19. Summary

1. **Application code** is where teams typically fix bugs directly; **test code** serves verification and may need separate rules/profiles.
2. **Generated code**, though not handwritten, can still run in production. Not wanting style findings in generated files **does not justify** severing all analysis flows passing through them.
3. **External libraries and the JDK** can supply type context, bytecode, summaries, taint sources/sinks, and side effects; never assume every dependency on the classpath is directly scanned.
4. Distinguish **analysis target**, **analysis context**, **modeled code**, **excluded code**, **unresolved code**, and **runtime package**.
5. Source roots, build classpaths, entry points, rules, exclusions, timeouts, and dependency versions all affect **evidence scope**.
6. Scanning too narrowly can cause **false negatives**; missing library summaries or applying wrong rules to tests/generated code can cause **false positives**.
7. **SAST** and **SCA** complement each other; each checks different goals. `mvn verify`/`gradlew check` run only the checks that have been configured.
8. A trustworthy report must state **what was scanned, what served only as context, what was skipped, and remaining limitations**, rather than declaring the app safe just because findings equal 0.

**Conclusion:** Distinguishing application code, test code, generated code, and external libraries is essential to understanding Java static analysis scope. **Code origin, runtime role, and analyzer role are three distinct questions.** When these boundaries are properly defined, teams can preserve dataflow across methods and libraries, reduce false warnings, avoid missing real behavior, and build auditable quality gates in IDEs, builds, and CI.

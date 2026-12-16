# Checkstyle and Convention Checking on Java Source Code

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study static analysis of Java source code and bytecode, from control-flow graphs (CFG), dataflow, and abstract interpretation to rules for detecting bugs and security risks. Not every static analysis tool needs to prove runtime behavior. An important category of tools focuses on **automatically checkable coding conventions**: naming, imports, whitespace, block structure, API documentation, and certain complexity limits.

**Checkstyle** is a Java tool in that category. It reads Java source code, analyzes syntactic structure, and applies configured **checks**. The primary goal is to help a development team maintain a consistent set of conventions, reduce repetitive debates during code review, and catch deviations from source policies early.

This lesson belongs to the **Java Tools** chapter, titled **"Checkstyle and Convention Checking on Java Source Code"**, and explains what Checkstyle can and cannot do, how rules are configured into a `Checker`/`TreeWalker` tree, how to read warnings, run across Java source sets, integrate with Gradle/Maven/IDE/CI, and manage exceptions responsibly.

**Key takeaway:** A Checkstyle `PASS` report means **the configured rules were checked according to the scope and policy of that run**; it does not prove Java code is free of `NullPointerException`, SQL injection, or resource leaks.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what type of check **Checkstyle** performs and distinguish it from the Java compiler, formatters, and dataflow analysis tools.
2. Read a Checkstyle XML configuration containing `Checker`, `TreeWalker`, and specific checks.
3. Recognize rule groups: **naming, imports, whitespace, braces, Javadoc, size, and complexity**.
4. Predict warnings that may appear from a Java example and fix code to match conventions without changing business behavior.
5. Understand how Checkstyle analyzes **source code/AST** and why it should not be treated as a tool proving runtime behavior.
6. Set up Checkstyle execution conceptually in **Gradle**, **Maven**, IDEs, and CI; know which parts must be adjusted per version.
7. Distinguish disabling checks, limiting source scope, filtering reports, and suppressions; know how to verify a rule is still active.
8. Build a convention set consistent enough without creating excessive noise, especially for generated code, tests, and multi-module Java projects.
9. Read configuration errors, locations, severities, and job statuses before concluding a check succeeded.

## 2. What Is Checkstyle and What Problems Does It Solve?

Checkstyle reads Java source files, analyzes elements determinable from source, and checks whether they satisfy **declared conventions**.

Examples of questions suited for Checkstyle:

- Do class names follow `PascalCase`?
- Do method/variable names follow project naming conventions?
- Is wildcard import `import java.util.*;` used when policy forbids it?
- Do `if` branches use curly braces per policy?
- Does a line exceed the configured length limit?
- Is whitespace consistent around operators and after commas?
- Is Javadoc present for specified APIs?
- Does a method exceed configured length or structural complexity thresholds?

Checkstyle **is not a single universal Java standard**. The same valid Java snippet may pass in project A yet trigger warnings in project B because the two teams chose different policies.

### 2.1. Outcomes to Distinguish

| Outcome | Appropriate Meaning |
| --- | --- |
| **Java compiles successfully** | Code satisfies JDK compilation checks under current configuration |
| **Checkstyle passes** | Enabled checks found no violations exceeding the corresponding policy/gate |
| **Formatter succeeds** | Code was transformed according to a formatting rule set |
| **Unit tests pass** | Executed tests did not fail |
| **Nullness/taint analysis passes** | No findings under the rules, scope, and assumptions of that specific engine |
| **Application is safe** | A much stronger claim; requires separate evidence for each property |

Do not equate rows in this table.

### 2.2. Value in Team Workflow

For a project with multiple contributors editing code, Checkstyle can:

1. Remove repetitive convention comments from manual PR reviews.
2. Help newcomers recognize expected formatting, naming, and source organization.
3. Catch convention drift in the IDE or build before changes are merged.
4. Maintain consistency across multiple modules if they share an approved configuration.
5. Produce automatable results so CI can report pass/fail status.

These benefits have real value even though Checkstyle does not by itself prove code is free of logic bugs.

## 3. Where Does Checkstyle Sit in the Java Analysis Ecosystem?

In the Java ecosystem, many tools may be broadly called "static analysis", yet their goals and data sources differ:

| Check Type | Main Question | Limits to Understand |
| --- | --- | --- |
| **Checkstyle** | Does source follow syntactic, documentation, and structural conventions? | Does not inherently perform full runtime value analysis |
| **Java compiler (`javac`)** | Is source valid and compilable under the JDK/configuration? | Compiling does not mean logic is right |
| **Formatter** | Can spacing, indentation, and line breaks be rewritten consistently? | Does not replace all naming/Javadoc/architecture rules |
| **Other AST-oriented linters** | Does source contain forbidden/recommended patterns? | Must inspect the exact rule set |
| **Bytecode static analyzer** | Are there bug patterns in compiled classes? | Depends on bytecode, libraries, and rules |
| **Dataflow/taint analyzer** | Can dangerous data or state flow to a sink? | Depends on CFG, call graph, summaries, and sensitivity |
| **Dependency/security scanner** | Do artifacts/dependencies have recorded issues? | Does not prove Java source is safe |

For instance, Checkstyle can detect a poorly named method and missing braces, yet **you must not use Checkstyle results to conclude** that the method cannot throw `NullPointerException` or pass untrusted input into a SQL query.

### 3.1. Code Can Have Valid Style Yet Functional Bugs

~~~java
final class PriceCalculator {
    static int averagePrice(int total, int count) {
        return total / count;
    }
}
~~~

Method/class names and spacing may satisfy sample Checkstyle rules. Yet calling `averagePrice(100, 0)` throws `ArithmeticException`.

To find this defect, you need the contract `count != 0`, tests, and/or relevant value analysis tools. **No Checkstyle warnings is not a guarantee against division by zero.**

### 3.2. Code Violating Style Can Still Run Correctly

~~~java
final class user_service {
    static void printValue( int number ){
        if(number > 0)
            System.out.println(number);
    }
}
~~~

This snippet can compile and run correctly in a simple sense, yet it violates multiple configurable conventions: class name, whitespace, and missing `{ }` around the `if` body.

**Convention violations do not mean the program fails to run.** It remains a code-quality issue if the team has agreed on those rules.

## 4. How Checkstyle Works with Java Source Code

A simplified view:

~~~mermaid
flowchart TD
    A[".java files in scan scope"] --> B["Checkstyle Java lexer/parser"]
    B --> C["Syntactic structure and AST"]
    C --> D["Checker / TreeWalker and enabled checks"]
    D --> E["Audit events: location, message, severity, check"]
    E --> F["Filters/suppressions and reporting adapters"]
    F --> G["Console/XML/HTML or IDE, build, CI integration"]
    H["checkstyle.xml configuration"] --> D
~~~

This is a **conceptual** diagram; the exact order of suppression and report output may differ depending on how the tool is configured or integrated.

Checkstyle uses elements of Java source and the syntax tree to execute many checks. It knows tokens and structures such as:

- `CLASS_DEF`, `METHOD_DEF`, and variable declarations.
- `LITERAL_IF`, `LITERAL_FOR`, and control branches.
- `IMPORT`, modifiers, parameters, operators, and punctuation.
- Comments, Javadoc, or file-level data, depending on the check.

Some checks operate at the **file/text** level, such as line length; others require **AST and tokens**.

### 4.1. Source-Based Does Not Mean "Regex Only"

Checkstyle does not simply search for every occurrence of the string `if` with regex. A syntactic check can distinguish the `if` token of a statement from the same characters inside a comment or string literal.

Even so, **reading an AST** does not mean the tool builds all execution paths, maintains abstract heap state, or proves interprocedural dataflow like a specialized SAST engine.

### 4.2. Source Scope vs. Bytecode

Checkstyle primarily analyzes **Java source files**. Compiler-generated instructions, bytecode of libraries without source, or runtime-generated classes **do not automatically become Checkstyle source targets**.

If the goal is to check code style of an SDK that only ships `.jar` without `.java`, do not assume Checkstyle can reconstruct full source and apply naming/whitespace rules as on original files. Choose another tool or scope matching the goal.

### 4.3. Java Version Affects the Parser

When a project uses newer Java syntax—such as records, pattern matching, or newer switch forms—you must verify that **the Checkstyle version in use supports the source's Java grammar**. A parse error from an outdated version is not a style finding in business code.

## 5. Configuration Tree: Checker, TreeWalker, and Specific Checks

Checkstyle typically reads an **XML configuration file**. In it:

- `Checker` is the root module, coordinating inspection and file-level modules.
- `TreeWalker` traverses the Java syntax tree for checks requiring AST/tokens.
- Child `module` elements correspond to supported checks or filters.
- `property` elements supply configuration values, such as maximum line length.

**Not every module is placed under `TreeWalker`.** For example, `LineLength` is configured directly under `Checker`; AST checks like `MethodName` or `NeedBraces` are typically children of `TreeWalker`.

### 5.1. Complete Introductory XML Configuration

This is a **basic example following Checkstyle syntax**; verify it against the exact Checkstyle version used by your project:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <!-- File-level check: do not place under TreeWalker. -->
    <module name="LineLength">
        <property name="max" value="120"/>
    </module>

    <module name="TreeWalker">
        <module name="TypeName"/>
        <module name="MethodName"/>
        <module name="AvoidStarImport"/>
        <module name="UnusedImports"/>
        <module name="NeedBraces"/>
        <module name="WhitespaceAround"/>
    </module>
</module>
~~~

This example illustrates a small convention set; it is **not the complete rule set** and is not suitable by default for every project.

### 5.2. How to Read Each XML Group

| Declaration | General Effect |
| --- | --- |
| `Checker` | Root module of the configuration |
| `charset = UTF-8` | Specifies source encoding per configuration property |
| `LineLength max = 120` | Checks line length limits per rules and exceptions supported by the check |
| `TreeWalker` | Traverses AST for syntactic checks |
| `TypeName` | Type naming convention |
| `MethodName` | Method naming convention |
| `AvoidStarImport` | Restricts wildcard imports |
| `UnusedImports` | Checks unused imports per check capabilities |
| `NeedBraces` | Checks curly braces on configured constructs |
| `WhitespaceAround` | Checks whitespace around supported tokens/operators |

**Do not guess that Checkstyle automatically enables a check just because its name sounds reasonable.** Which checks run depends on the configuration tree actually loaded, check conditions, and parser version.

### 5.3. Valid XML Is Not Guaranteed to Be a Working Configuration

An XML file may parse as XML yet contain:

- Wrong module names.
- Properties unsupported by the current version.
- Checks placed under the wrong parent module.
- Missing suppression files.
- Invalid regex expressions.
- Configuration too broad or mismatched with the Java source level.

Inspect the **exit code and configuration errors**. Never treat a scanner producing zero findings because the config failed to load as a passing result.

## 6. Commonly Used Checkstyle Rule Groups

The following table groups checks by **purpose**, not fixed official category names across all versions.

| Group | Example Checks | What to Consider |
| --- | --- | --- |
| **Naming** | `TypeName`, `MethodName`, `MemberName`, `ConstantName` | Conventions per symbol kind; differences with generated code |
| **Imports** | `AvoidStarImport`, `UnusedImports`, `CustomImportOrder` | Is import structure consistent? |
| **Whitespace** | `WhitespaceAround`, `WhitespaceAfter`, `NoWhitespaceBefore` | Spaces around operators, commas, tokens |
| **Block/structure** | `NeedBraces`, `LeftCurly`, `RightCurly` | Braces and how control blocks are written |
| **Javadoc** | `MissingJavadocMethod`, `JavadocMethod`, `JavadocType` | Which scope requires API documentation? |
| **Size/complexity** | `LineLength`, `MethodLength`, `CyclomaticComplexity` | Threshold alerts for maintainability |
| **Design/style** | `VisibilityModifier`, `FinalClass`, and other checks | Does it match project architecture and conventions? |

Check names and properties may change or require version-specific configuration in Checkstyle; verify against the check catalog of the integrated version during deployment.

### 6.1. Naming: Conventions Are a Team Contract

~~~java
final class customer_service {
    void CalculateTotal() {
        // ...
    }
}
~~~

A common naming rule set may expect class names like `CustomerService` and method names like `calculateTotal`.

~~~java
final class CustomerService {
    void calculateTotal() {
        // ...
    }
}
~~~

Renaming can affect other code, reflection, serialization, public APIs, or names referenced by frameworks. Therefore, **do not automatically rename public symbols** without checking compatibility; a style finding still requires a context-aware refactoring solution.

### 6.2. Imports: Wildcards and Unused Imports

~~~java
import java.util.*;
~~~

If `AvoidStarImport` is enabled, wildcard imports may be flagged. A clearer option:

~~~java
import java.util.ArrayList;
import java.util.List;
~~~

`UnusedImports` can detect imports unreferenced in the file per the check's mechanism. This is a source-organization check; it does not detect security bugs by itself.

### 6.3. Whitespace and Braces

~~~java
static void show(int value) {
    if(value>0)
        System.out.println(value);
}
~~~

With the illustrative rule set in section 5, code may be flagged for missing spaces around `>` and missing braces for `if`.

~~~java
static void show(int value) {
    if (value > 0) {
        System.out.println(value);
    }
}
~~~

Both snippets share the same meaning for this simple example, yet the second is more readable and satisfies the configured convention style.

### 6.4. Javadoc Is a Public API Scope Question

Example:

~~~java
public final class Money {
    public int units() {
        return 0;
    }
}
~~~

A public library project may require Javadoc on public methods; an internal application may require less. Decide:

- Is Javadoc mandatory for public/protected methods?
- Are there exceptions for overrides, small methods, or tests?
- Which rule checks **missing Javadoc**, and which checks **Javadoc structure/content**?
- Will enforcement lead to empty placeholder comments just to pass the gate?

The goal is useful documentation, not artificially inflating comment line counts.

### 6.5. Length and Complexity Are Only Maintainability Signals

A long method or one with high cyclomatic complexity may be hard to test, yet thresholds like `120` characters per line or a complexity limit are **quality policies**, not a theorem stating "exceeding the threshold implies a bug".

Do not conclude a method below the complexity threshold is safe in logic or performance; Checkstyle does not verify all execution paths solely from branch counts.

## 7. Practice Analyzing a Java Example

Suppose a project applies the configuration from section 5, and a file contains:

~~~java
import java.util.*;

final class order_service {
    static void print_count( int count ){
        if(count>0)
            System.out.println(count);
    }
}
~~~

### 7.1. Expected Findings by Group

| Location / Expression | Related Rule | Why? |
| --- | --- | --- |
| `import java.util.*;` | `AvoidStarImport` | Wildcard imports are forbidden by configuration |
| `order_service` | `TypeName` | Does not match the type naming convention enforced by the check |
| `print_count` | `MethodName` | Does not match the method naming convention |
| `print_count( int count )` | Appropriate whitespace checks if enabled | Spacing inconsistent with policy |
| `if(count>0)` | `WhitespaceAround` and corresponding whitespace checks | Whitespace around operator |
| `if` without `{ }` | `NeedBraces` | Branch body lacks curly braces |

**Technical note:** Not **every** spacing error in the table is detected by `WhitespaceAround`. Some positions require other checks such as `WhitespaceAfter`, `ParenPad`, or corresponding checks; to flag spaces after `(`, the appropriate check must be enabled. `UnusedImports` may also flag unused imports per the check's mechanism. The table only explains conventions that may need consideration, not line-by-line exact scanner output.

### 7.2. An Improved Version

~~~java
final class OrderService {
    static void printCount(int count) {
        if (count > 0) {
            System.out.println(count);
        }
    }
}
~~~

This snippet removes the wildcard import and renames/adds braces per common conventions. Before merging, however, learners must:

1. Verify the file name and package/visibility fit the project structure.
2. Confirm no callers or frameworks depend on the old method name.
3. Compile and run tests to protect behavior.
4. Run Checkstyle with the **exact config** to verify warnings actually disappear.
5. Check rules beyond the example; never claim code passes every preset by eye alone.

### 7.3. Distinguishing Style Fixes from Bug Fixes

An example logic bug:

~~~java
static int divide(int numerator, int divisor) {
    return numerator / divisor;
}
~~~

Code can pass style checks yet still fail when `divisor == 0`. Do not "fix Checkstyle" by altering an unrelated business calculation; to verify logic, use tests, contracts, and appropriate analysis tools.

## 8. Write Custom Conventions or Use an Existing Preset?

Checkstyle includes sample configurations reflecting popular style guides, often referred to as **Google Java Style** or **Sun Checks**. They are useful starting points, yet not automatically ideal for every codebase or Java version.

### 8.1. Choose a Baseline Based on Goals

| Strategy | Advantages | Considerations |
| --- | --- | --- |
| **Use an existing preset** | Quick start, relatively cohesive convention system | May not suit legacy code or the team |
| **Select checks from scratch** | Control over policy and noise level | Labor-intensive, easy to lack consistency |
| **Preset with controlled adjustments** | Balances standardization and reality | Must document deviations, rationale, and version |
| **Per-source-set policies** | Can distinguish main/test/generated | Easy to fragment if core conventions are not aligned |

A preset name only states the **convention reference source**. Details such as line limits, Javadoc scope, import order, and generated-code handling must be checked against the specific config version.

### 8.2. What Should a Standardized Rule Answer?

Example of a policy decision:

~~~text
Policy ID: JAVA-STYLE-IMPORT-001
Goal: No wildcard imports in hand-written production sources
Check: AvoidStarImport
Targets: main source set of owned Java modules
Exceptions: generated sources documented separately
Owner: code-quality team
Validation: positive and negative Java fixtures
Change trigger: Checkstyle upgrade or source policy update
~~~

This is a **policy template**, not an executable configuration file. It helps explain **why** a check is enabled and **where** it must be applied.

## 9. Gradle: Integrating Checkstyle with a Java Project

In a Gradle project applying the Java plugin, the `checkstyle` plugin typically provides tasks per source set such as `checkstyleMain` and `checkstyleTest`.

Illustrative **Groovy DSL** example for a Java project:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
}

checkstyle {
    configFile = rootProject.file('config/checkstyle/checkstyle.xml')
    ignoreFailures = false
}
~~~

This assumes the project **already has** a configuration file at that path. This is a configuration example, not a claim that those files exist in every repository.

### 9.1. Commonly Used Commands

~~~bash
# From the directory containing the project's Gradle Wrapper.
./gradlew checkstyleMain

# If the test source set and corresponding task exist.
./gradlew checkstyleTest

# Typically runs verification tasks wired into the check lifecycle.
./gradlew check
~~~

These are **commands for learners to practice on real projects**, not steps executed while authoring this lesson. On Windows, use the corresponding wrapper script if provided by the project.

With multi-project builds, you may need to target specific projects, e.g.:

~~~bash
./gradlew :api:checkstyleMain
./gradlew :domain:checkstyleMain
~~~

**Do not infer that all subprojects enabled the plugin** merely because the root project enabled it. Verify applied plugins per project/module, source sets, task graph, and log output.

### 9.2. Checkstyle per Source Set

Common source sets:

~~~text
src/main/java
src/test/java
src/integrationTest/java  (if additionally defined)
build/generated/...       (if the build generates and registers code)
~~~

The Gradle Java plugin normally creates main and test; custom source sets such as `integrationTest` must be **declared in the build** and checked to verify whether the Checkstyle plugin creates corresponding tasks.

Do not assume that because `src/integrationTest/java` exists on disk it is automatically scanned. Source set paths and tasks must be verified from the actual Gradle configuration.

### 9.3. Controlling Versions and JDK

The Checkstyle engine version can be configured in Gradle using the plugin's mechanism. This lesson does not hardcode a specific version number because the choice depends on:

- Java source level and syntax used by the project.
- Gradle/JDK compatibility.
- Checks/properties present in the selected version.
- Suppression configurations and custom checks, if any.

For CI, **pin a verified compatible version** instead of letting the tool update uncontrolled, because version changes can alter warning counts and Java parsing capability.

### 9.4. Do Not Assume Checkstyle Needs Bytecode Build Output for Style Checks

Most Checkstyle rules read source and do not depend on generated `.class` files like a bytecode analyzer. However, build plugins/tasks still have a dependency graph and specific classpath wiring; if custom checks require types or separate dependencies, consult the engine/plugin documentation. Do not equate Checkstyle inputs with bytecode analyzer inputs.

## 10. Maven: Integrating Checkstyle into the Lifecycle

In Maven, the common plugin for invoking Checkstyle is **`maven-checkstyle-plugin`**. You can configure the rules file and bind the `check` goal into the lifecycle.

Minimal **POM example**:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <!-- Replace placeholder with a verified plugin version. -->
            <version>REPLACE_WITH_VERIFIED_VERSION</version>
            <configuration>
                <configLocation>config/checkstyle/checkstyle.xml</configLocation>
                <includeTestSourceDirectory>true</includeTestSourceDirectory>
            </configuration>
            <executions>
                <execution>
                    <id>verify-checkstyle</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

**Do not copy the version placeholder verbatim to run.** Learners must fill in an actual version compatible with Maven, the JDK, and project policy.

Common commands once the plugin is configured:

~~~bash
# Run the Checkstyle check goal directly.
mvn checkstyle:check

# Run lifecycle with checkstyle:check bound to the verify phase.
mvn verify
~~~

A plugin may also provide a goal focused on **generating reports** rather than **failing the build on violations**; distinguish the invoked goal from the configured failure policy. Never assume merely generating an XML/HTML report will make CI fail on warnings.

### 10.1. Maven Reactor and Multi-Module Builds

A Maven parent can manage multiple modules; the plugin must be **activated in the right places**. Declaring it in `pluginManagement` only manages default configuration/versions; it **does not automatically activate the plugin for every module** without the required declaration/integration.

If a pipeline runs with module selection such as `-pl`, check whether other modules are scanned:

~~~bash
# Module-selection example; replace api with an actual module.
mvn -pl api -am verify
~~~

Success on a selected subset of modules does not prove the entire reactor was checked by Checkstyle.

### 10.2. Main and Test in Maven

Maven typically uses `src/main/java` and `src/test/java`, yet the plugin has separate settings to include test sources, and a project may have generated/custom roots. Verify **`includeTestSourceDirectory`**, the sources recognized by the plugin, and any applied exclusions.

That tests **compile** does not mean the Checkstyle plugin necessarily applied rules to test sources.

## 11. IDE: Early Feedback Without Replacing CI

Many IDEs support Checkstyle integration via plugins or external tools, though support and menu locations vary by IDE, plugin, and version.

A sensible workflow:

1. Configure the IDE to use **the same `checkstyle.xml` file** as the repository.
2. Verify the plugin targets the right module, source roots, and Java language level.
3. Open a test file with an obvious violation, such as a wildcard import, to confirm rules are genuinely active.
4. Fix the warning and re-run Checkstyle; observe the finding disappear because the code was fixed.
5. Still run Gradle/Maven/CI with the official configuration before merging.

### 11.1. Why Can IDE and CI Report Differently?

| Difference | Consequence |
| --- | --- |
| **Different XML config** | Different check list, properties, or severities |
| **Different Checkstyle engine version** | Different Java parser or check behavior |
| **Different source sets/modules** | A file may only be scanned by the IDE or CI |
| **Different JDK/source level** | Syntax errors or unrecognized tokens |
| **Different generated code/exclusions** | Finding count changes |
| **Different suppressions/filters** | One side shows a finding while the other hides it |
| **Unsaved files/stale artifacts** | Results are not based on identical content |
| **Only certain severities displayed** | Dashboard/IDE may filter informational notices |

When encountering discrepancies, compare **rule ID, module, path, config file, engine version, and job status** before concluding one side is wrong.

## 12. Reading a Checkstyle Warning

An illustrative console output:

~~~text
[ERROR] src/main/java/example/OrderService.java:12:15:
    'if' construct must use '{}'s. [NeedBraces]
~~~

Common fields:

| Field | Meaning |
| --- | --- |
| `[ERROR]` | Severity or error level published by the adapter/check |
| `src/main/java/...` | Inspected source file |
| `12:15` | Line and column, if available |
| Message | Why the code violated the check |
| `[NeedBraces]` | Corresponding check name/ID in the illustrative output |

**This is a sample report**, not an actual log taken from a project. Exact formatting can differ across CLI, Gradle, Maven, or IDE. Some tools emit XML/HTML instead of a single console line as shown above.

### 12.1. Finding Verification Workflow

1. Identify the exact **file, line, column, and symbol** reported.
2. Open the configuration to inspect the active **check and properties**.
3. Distinguish **convention violations** from semantic defects.
4. Check whether generated source or test code has separate policies.
5. Fix to match conventions with minimal change and verify behavior does not change.
6. Re-run the exact same scanner/config/source set.
7. If the warning persists, check whether there is **another violation of the same check** in the same file.
8. Confirm the program still compiles and passes tests if refactoring involves public symbol names or code structure.

### 12.2. Naming Warnings Are Not Necessarily Fixed by a One-Shot Rename

If Checkstyle flags a public method name as non-conforming, renaming can break:

- Callers in other modules.
- Public API binary/source compatibility.
- Reflection or framework conventions.
- JSON/XML serialization mappings.
- Scripts or plugins invoking the method by name.

Therefore, style triage must **weigh usage scope**, especially when modifying legacy code.

## 13. Formatters Differ from Checkstyle

A **formatter** primarily **rewrites code** according to formatting rules; Checkstyle primarily **inspects and reports violations**.

Example:

~~~java
if(value>0){System.out.println(value);}
~~~

A Java formatter can transform spacing and line breaks into a standard form. Checkstyle can report violations if appropriate checks are enabled, yet **it does not automatically rewrite source by default**.

### 13.1. Workflow to Avoid Conflicts

- Choose one formatter or formatting rule set used by the whole team.
- Configure Checkstyle **not to conflict** with the formatter (line length, import order, indentation).
- Use the formatter for automated changes, Checkstyle for **checkable conventions**.
- Never let a CI formatter enforce one style while Checkstyle demands another.
- Verify the formatter supports the project's Java syntax.

### 13.2. Not Every Check Has a Safe Autofix

Changing indentation or spacing is usually low risk. Renaming a public method, splitting a long method, revising Javadoc describing a contract, or changing logic structure may require human review and tests.

**Seeing a Checkstyle warning does not mean you should bulk-autofix without verification.**

## 14. Severity, CI Thresholds, and Tool Status

Checkstyle has a severity mechanism for check results, while Gradle/Maven adapters and CI can decide to **fail the build** under their own policies.

### 14.1. Severity Is Not Runtime Danger

A `LineLength` warning marked `error` may cause CI to fail due to policy violation, yet **does not mean a long line causes a critical security vulnerability**.

Conversely, a neatly formatted Java line can contain a real SQL injection that Checkstyle cannot inspect.

### 14.2. Four Statuses to Separate

~~~text
CONFIGURATION SUCCESS:
  checkstyle.xml and any custom checks loaded

ANALYSIS COMPLETED:
  target files were read and checks finished running

POLICY/GATE PASSED:
  no violations exceeded the configured fail threshold

PROGRAM VERIFIED SAFE:
  requires separate assurance methods and properties
~~~

Never treat **any of the first three statuses** as proof of the last status.

### 14.3. Do Not Swallow Scanner Errors to Keep CI Green

If a plugin fails to load Checkstyle or fails to parse a file due to new Java syntax, the job may fail because of a **configuration/tool error**. Do not turn that failure into "0 style violations" by skipping the task.

A good CI gate must confirm the **task actually ran** and distinguish:

- Violations found.
- Tool/configuration failure.
- Target has no files or was excluded.
- Execution skipped.
- Success with verified scope and rules.

## 15. Scan Scope: Modules, Source Sets, and Generated Code

Finding counts depend not only on checks, but also on **the set of sources actually inspected**.

### 15.1. Illustrative Scope Matrix

| Source | Can Checkstyle Apply? | Suggested Policy |
| --- | --- | --- |
| `src/main/java` | Yes | Enforce core production rules |
| `src/test/java` | Yes | Maintain conventions; may adjust Javadoc rules |
| Custom `integrationTest` | Yes if build/plugin configured | Verify tasks and source roots |
| `build/generated` or `target/generated-sources` | Depends on build and plugin | Can reduce style diagnostics without accidentally hiding other bugs |
| Vendor JAR with `.class` only | Not a typical Checkstyle source target | Use suitable tools if bytecode analysis is needed |
| Java source used as build scripts/tools | Depends on architecture | Check whether it falls within policy scope |

### 15.2. Exclusion Differs from Suppression

- **Exclude source:** the file is no longer an analysis target of that configuration.
- **Disable check:** the rule does not run in the disabled scope.
- **Report filter:** findings may still be produced yet hidden from view.
- **Suppression:** ignores a rule/finding by narrow condition or annotation, depending on the engine.

Never say "fixed the violation" when in fact the file was excluded from scanning or the check was turned off.

### 15.3. Generated Code Needs a Separate Policy

In projects using OpenAPI, protobuf, annotation processing, or mapper generators, generated code may not satisfy naming/Javadoc rules meant for hand-written source.

Options:

1. Separate generated source into its own root.
2. Choose not to emit style findings on that root if organizational policy permits.
3. Keep generated code in artifacts/context for other dataflow/taint tools when needed.
4. Document excluded paths clearly and confirm the scanner actually recognizes them.

Excluding generated code from **Checkstyle** does not necessarily mean removing it from **all static analysis tools**. Each scanner has its own inputs and scope.

## 16. Suppression in Checkstyle: Conditional, Not Automatic Assurance

Suppress means **granting an exception** to a finding or check, not fixing program logic.

Checkstyle has different suppression modules/mechanisms, for example:

- **`SuppressionFilter`**: can use an external suppression configuration file outside source.
- **`SuppressionCommentFilter`**: can rely on markers in comments when configured.
- **`SuppressWarningsHolder`** combined with **`SuppressWarningsFilter`**: can support `@SuppressWarnings` annotations for checks according to the capabilities and configuration of the version in use.
- Other AST/path-based filtering mechanisms may exist depending on the Checkstyle version.

**No mechanism should be assumed active merely because a developer wrote an annotation or comment.** You must enable the proper filter, understand its scope, and inspect output.

### 16.1. Example External Filter Configuration

In Checkstyle configuration, the idea of attaching `SuppressionFilter` at the `Checker` level:

~~~xml
<!-- Illustrative snippet added inside Checker. -->
<module name="SuppressionFilter">
    <property
        name="file"
        value="config/checkstyle/suppressions.xml"/>
</module>
~~~

The suppression file must exist at the **path actually resolved by the engine**, have valid syntax, and contain rules matching the right checks/paths. In multi-module builds, relative paths may resolve differently depending on how the plugin runs; verify with a test case.

### 16.2. Example Suppression File Structure

~~~xml
<?xml version="1.0"?>
<!DOCTYPE suppressions PUBLIC
    "-//Checkstyle//DTD SuppressionFilter Configuration 1.2//EN"
    "https://checkstyle.org/dtds/suppressions_1_2.dtd">

<suppressions>
    <!-- Illustration: ignore LineLength on paths containing generated. -->
    <suppress files=".*generated.*" checks="LineLength"/>
</suppressions>
~~~

**Warning:** The regex `.*generated.*` is very broad and can match unintended paths. It is shown to **illustrate structure**, not as a policy template to use verbatim. In real projects, restrict paths, modules, and checks precisely and test both cases that should and should not be suppressed.

### 16.3. Annotations Only Work When Appropriately Supported

Example standard Java annotation:

~~~java
@SuppressWarnings("deprecation")
static String callOldApi() {
    return LegacyApi.oldMethod();
}
~~~

This illustrates using `@SuppressWarnings` for a category understood by the Java compiler. **Do not assume the compiler key `"deprecation"` is a Checkstyle suppression key.**

For an annotation to suppress a Checkstyle check, the project must **properly configure the relevant modules**, use keys supported by that Checkstyle version, and verify scope. Never claim `@SuppressWarnings("MagicNumber")` works in every Checkstyle setup.

### 16.4. When Is an Exception Reasonable?

- A check does not apply to a generated-source pattern.
- A finding is a proven **false positive** under configured policy.
- Legacy code is being addressed under an owned/scheduled remediation decision.
- A narrow technical exception with explanation, approved by the organization.

**Accepted risk differs from false positive.** If code genuinely violates a convention yet the team accepts it temporarily, do not label it "Checkstyle is wrong"; it is a policy decision.

### 16.5. Risks of Overly Broad Suppressions

A class-level suppression or broad pattern can hide new violations when code changes. Record:

~~~text
Check ID:
Affected file/method:
Reason:
Evidence:
Owner:
Review date or trigger:
How to remove suppression:
~~~

Do not use suppression as a default action to clean up a dashboard.

## 17. Building a Test Suite for Checkstyle Configuration

A better way to evaluate configuration than "run and see no warnings" is to create **positive/negative Java test samples**.

### 17.1. Positive Control: Must Trigger Warnings

~~~java
import java.util.*;

final class OrderManager {
    static void print(int value) {
        if (value > 0)
            System.out.println(value);
    }
}
~~~

With `AvoidStarImport` and `NeedBraces` enabled on this file, expected findings include the wildcard import and missing curly braces around the `if` body.

### 17.2. Negative Control: Must Not Be Flagged by Those Two Checks

~~~java
final class OrderManager {
    static void print(int value) {
        if (value > 0) {
            System.out.println(value);
        }
    }
}
~~~

No wildcard import; `if` has curly braces. This does not claim the code passes **every** other check or every preset.

### 17.3. Testing Suppressions Separately

Suppose a file intentionally suppresses `LineLength`:

1. Create a line exceeding the limit in that file and confirm **only the chosen check** is suppressed.
2. Create the same violation in a file outside the exception and confirm it **is still reported**.
3. Add a `NeedBraces` violation into the suppressed file and confirm it **is not hidden** by the suppression meant solely for `LineLength`.
4. Inspect logs to confirm the file was scanned and suppressions were loaded.
5. Record the Checkstyle version and configuration path in use.

### 17.4. Store Test Suites in an Appropriate Place

Configuration test cases can reside in a dedicated test module or managed fixture directory, avoiding letting intentionally non-conforming files continuously fail production CI. Tests should specify **expected results**, not merely hold non-conforming files.

## 18. Detecting and Handling False Positives in Conventions

With Checkstyle, "true positive" and "false positive" depend on **agreed style rules**. A 140-character line can be a TP of `LineLength max=120`, yet **is not a runtime bug**.

### 18.1. A Valid Configuration Finding May Still Be Unhelpful

For example, `LineLength` triggers on a very long URL or generated table. If the check is configured for that file, the finding may be **policy-accurate**, yet the team may decide to **adjust policy** for generated/exceptional lines.

Do not call it an engine FP if it accurately detects the declared condition. It may be a **policy mismatch**: a valid rule applied to the wrong source group.

### 18.2. When Is It Truly a False Positive?

- A check claims a wildcard import exists in a source file with no wildcard import, after verifying exact source/version.
- A rule applies to the wrong token/context due to parser or version limitations.
- A location is properly suppressed yet the engine fails to recognize the exception per configured contract.
- A finding misidentifies a convention due to a bug in a custom check.

Before classifying as FP, check file, line, rule/property, parser version, suppressions, and unfiltered output.

### 18.3. False Negatives Can Stem from Missing Scope

If Checkstyle scans `src/main/java` but skips `src/test/java`, a naming violation in tests will not be reported. That is a **coverage gap relative to a test-scanning goal**; if the job was only assigned to scan main, it is **outside official scope**, not an engine bug by itself.

Similarly, turning off `NeedBraces` and seeing zero warnings does not mean code has no missing braces.

## 19. Applying Checkstyle to CI for a Multi-Module Repository

A phased rollout workflow can be:

### Phase A — Define Scope and Policy

- List production modules, tests, generated sources, and Java source levels.
- Identify core checks every hand-written module must obey.
- Define evidence-backed exceptions; do not arbitrarily exclude entire modules.
- Choose a compatible Checkstyle engine version and pin it in the build.

### Phase B — Create Shareable Configuration

- Place the XML configuration where module builds can reference it.
- Clearly distinguish checks running at `Checker` level from those under `TreeWalker`.
- Verify external suppression files or custom check JARs actually exist.
- Add positive/negative controls for key rules.

### Phase C — Bring into Developer Feedback

- Configure IDEs to use the same policy where possible.
- Run Checkstyle tasks in Gradle/Maven before PRs.
- Provide guidance on resolving common findings.
- Use an automated formatter if appropriate, without relying on auto-fix for all checks.

### Phase D — Establish Meaningful CI Gates

- Use the exact commit, JDK, plugin/tool version, and source roots.
- Ensure the scanner cannot be `SKIPPED` or hit configuration errors while still reporting pass.
- Choose justifiable fail thresholds, distinguishing violations from tool failures.
- Track counts of inspected files/classes/modules.
- Archive logs/reports when the environment allows for later review.

### Phase E — Govern Legacy Findings

For legacy codebases with many warnings, you do not have to enable blocking gates for all violations immediately. You can:

1. Establish a clear baseline and inventory old debt.
2. Require new or modified code to obey chosen rules.
3. Reduce exceptions gradually on a schedule.
4. Never let the baseline become a place that automatically "accepts" every new warning.
5. Periodically audit disabled rules and excluded source roots.

**Increasing policy compliance** is the goal; warning counts dropping because rules were disabled or code went unscanned **is not** proof code improved.

## 20. Reading CI Results: Two Layers of Questions

Illustrative report:

~~~text
Build/Checkstyle job: SUCCESS
Selected modules: api, domain, worker
Modules actually analyzed: api, domain
Source sets: main only
Checkstyle violations shown: 0
Suppression file: loaded
Rule configuration: 15 checks
~~~

Even though the job succeeded, issues remain:

- Module `worker` is absent from the actually scanned list.
- Source set `test` is not in scope.
- `0 violations shown` may already be filtered/suppressed.
- Whether specific expected checks are enabled cannot be verified solely from the count 15.
- Whether the tool analyzed the right source commit/config is not yet established.

A more accurate statement is **"no Checkstyle findings displayed within the scanned subset"**, while noting **`worker` was not inspected**, rather than "the entire repository fully complies".

### 20.1. What to Watch for in Logs?

| Signal | Question |
| --- | --- |
| `Unable to create Root Module` | Could the XML/check module load? |
| `CheckstyleException` | What is wrong with the config, file path, or version? |
| `Unsupported Java syntax` | Does the engine support the source level? |
| `No source files` | Which root is the task pointing at? |
| `0 violations` | Were source count and enabled checks verified? |
| `Suppression loaded` | Does it match too broadly or target the wrong check ID? |
| `Task skipped` | Are the analysis results still fresh? |
| `Ignored failures` | Did the job pass because the gate did not fail despite violations? |

Each message is only an **example of the type of condition to inspect**; exact log wording varies by tool/plugin version.

### 20.2. Separating Checkstyle Gates from Security Gates

An organization may require:

~~~text
STYLE GATE:
  Checkstyle passed on agreed source sets and rule profile

BUG/SECURITY GATE:
  Bytecode and/or data-flow checks completed
  with appropriate models and thresholds

BUILD/TEST GATE:
  Compilation and tests passed

SCOPE GATE:
  Required modules/artifacts actually scanned
~~~

No single gate replaces the other three. Results must be tied to **scope and property**.

## 21. Common Mistakes When Learning Checkstyle

| Mistake | Why Is It Wrong? | Right Practice |
| --- | --- | --- |
| "Checkstyle reports nothing, so there are no NPEs" | Checkstyle is not a nullness proof engine | Use tests, contracts, and suitable nullness analysis rules |
| "Every XML module goes inside TreeWalker" | File-level checks belong directly under Checker | Check parent module in check documentation |
| "A formatter will fix all Checkstyle warnings" | Naming/Javadoc/design cannot be safely auto-rewritten | Separate formatting and linting; review logic/API edits |
| "Enabling the plugin at root means all subprojects were scanned" | Multi-project builds have per-module configs | Verify tasks and outputs per module |
| "Generated files excluded from Checkstyle need no further analysis" | Generated code still impacts runtime/dataflow | Use other tools to keep coverage where needed |
| "Suppression comments always take effect" | Filters must be enabled with exact keys/formats | Test suppressions with both suppressed and unsuppressed cases |
| "0 violations is a good result even if task was skipped" | No evidence source was inspected | Fail or report incomplete when targets are missing |
| "Renaming a public method has no consequences" | Can break API/reflection/framework contracts | Refactor properly, compile/test, check compatibility |
| "Severity error means a security flaw" | Style severity is policy | Distinguish policy severity from security impact |
| "Enabling every check is always better" | Can produce noise and conflicting rules | Choose goal-driven rules, verify on codebase |
| "Disabling a check due to too many warnings fixed the code" | Removes detection capability without fixing source | Plan improvements with governed exceptions |

## 22. Practice Exercises with Answers

### Exercise A — Which Tool Answers Which Question?

Two issues exist:

1. Method named `Calculate_total` violates camelCase convention.
2. Method `total / count` can divide by 0 when `count == 0`.

**Question:** Which issue is Checkstyle suited to inspect? What is needed for the other issue?

**Answer:** Checkstyle has naming checks to detect violation (1) if enabled and properly configured. Issue (2) is a **runtime/dataflow defect**, requiring validation/contracts/tests or appropriate value analysis; never treat Checkstyle `PASS` as proof against division by zero.

### Exercise B — Where to Place Modules?

Given two checks `LineLength` and `MethodName`.

**Question:** In the lesson's introductory configuration, which check sits directly under `Checker` and which under `TreeWalker`?

**Answer:** `LineLength` is a file-level check placed under `Checker`. `MethodName` needs AST/tokens and sits under `TreeWalker`. Placing them under the wrong parent can prevent the configuration from initializing properly.

### Exercise C — Reading Code and Predicting Findings

~~~java
import java.util.*;

final class invoice_service {
    void print( int count ){
        if(count>0)
            System.out.println(count);
    }
}
~~~

**Question:** With `TypeName`, `AvoidStarImport`, `WhitespaceAround`, and `NeedBraces` enabled, what is likely to be flagged?

**Answer:** The name `invoice_service`, wildcard import, missing whitespace around `>`, and the `if` branch without braces. Whitespace around parentheses/parameters may require other checks beyond `WhitespaceAround`. To know exact output, run the exact version/config and inspect logs.

### Exercise D — After Fixing with a Formatter

A formatter turned:

~~~java
if(value>0){doWork();}
~~~

into:

~~~java
if (value > 0) {
    doWork();
}
~~~

**Question:** Can we conclude all conventions are satisfied?

**Answer:** Not yet. The formatter handles spacing/line breaks, yet naming, Javadoc, imports, and custom policies may still find issues. Run Checkstyle with the actual configuration.

### Exercise E — Checkstyle on Which Source Set?

A Gradle project has `checkstyleMain` and `checkstyleTest` tasks. The pipeline only invokes `checkstyleMain`.

**Question:** Can we conclude `src/test/java` passed Checkstyle?

**Answer:** No, unless there is evidence another pipeline ran checks on tests. Invoke the appropriate task or the `check` task wired to `checkstyleTest` and verify logs.

### Exercise F — Excluding Generated Code

A team wants to hide `LineLength` on generated mappers, yet those classes lie in the call graph of another security analyzer.

**Question:** Should generated code be excluded from all static analysis tools?

**Answer:** No. You can reduce style diagnostics in Checkstyle, while keeping source/bytecode or appropriate models for dataflow tools if those classes participate in security paths. Policies must be configured **separately per tool and property**.

### Exercise G — Warning Vanished After Suppression

A naming violation was suppressed at class level. Months later, a new misnamed method triggers no warning.

**Question:** Why? What is a proper remedy?

**Answer:** The suppression may be too broad and mask new checks in the class. Use a narrower exception with an owner and review trigger when code changes; test with a positive control to ensure the rule still catches violations outside the exception.

### Exercise H — Maven Report vs. Maven Gate

Maven generates an HTML report listing 20 violations, yet CI still reports `PASS`.

**Question:** Does that necessarily mean the plugin is broken?

**Answer:** No. The pipeline may invoke a report-only goal or failure conditions may not be tied to violations. Inspect the executed goal (e.g., `check`), failure settings, lifecycle bindings, and exit code. **Having a report** differs from **having a merge-blocking gate**.

### Exercise I — Why 0 Warnings Is Not Enough?

A report states:

~~~text
Checkstyle: SUCCESS
Sources analyzed: 0
Rules enabled: 0
Violations: 0
~~~

**Question:** Is this proof that code follows conventions?

**Answer:** No. No sources and no checks were executed, so `0 violations` has no policy-verification value. Fix scope, enable rules, and re-run on the proper targets.

### Exercise J — Choosing Policy for a Legacy Codebase

A project has lots of legacy code, some generated code, and must forbid wildcard imports in all new hand-written code.

**Suggested answer:** Enable `AvoidStarImport` on hand-written sources, verify main/test targets properly, manage old debt via a reviewed baseline or remediation plan, reduce generated noise within appropriate scope, and ensure PRs/new code introduce no new violations. Do not disable `AvoidStarImport` for the entire repository just because legacy code has many warnings.

### Exercise K — Explaining Checkstyle and Nullness

~~~java
final class UserService {
    String label(String name) {
        return name.toUpperCase();
    }
}
~~~

**Question:** If Checkstyle reports `PASS`, can it prove `label(null)` is safe?

**Answer:** No. When `name == null`, calling `toUpperCase()` throws `NullPointerException`. Contracts/guards/tests or nullness checkers are needed; Checkstyle does not solve that property simply because the method is nicely named.

### Exercise L — Designing Policy from Requirements

A project team requires "public classes must be PascalCase, methods lowerCamelCase; all if branches must have braces; 120-char line limit; generated code has a separate policy".

**Exercise:** Identify the checks needed, configuration placement, source targets, testing method, and CI rollout.

**Suggested answer:** Use `TypeName`, `MethodName`, and `NeedBraces` under `TreeWalker`, and `LineLength max=120` under `Checker`; adjust specific pattern/name checks per conventions. Separate main/test/generated roots, create positive/negative Java samples, pin the Checkstyle version, and run the corresponding Gradle/Maven tasks. Document all suppressions/exclusions with owners and verify both rule coverage and actual execution results.

## 23. Self-Practice Workflow on a Java Project

If you have a Java repository you are allowed to edit, practice in this order (you do not have to use the same build tool as everyone else):

1. **Define goals:** Which source roots need naming, imports, braces, and line length enforced?
2. **Choose config:** Start from the minimal `checkstyle.xml` in section 5 and customize for the project.
3. **Choose build integration:** Gradle `checkstyle` plugin or Maven `maven-checkstyle-plugin`, pinning a compatible version.
4. **Inspect inputs:** `main`, `test`, generated sources, modules, and Java version.
5. **Create an intentional violation:** e.g., `import java.util.*;` in a test file.
6. **Run the checker:** Confirm `AvoidStarImport` detects it accurately.
7. **Fix source:** Replace the wildcard import with actually used imports.
8. **Re-run:** Confirm the warning disappears due to the code change, not a scope change.
9. **Test a narrow suppression:** Document the reason and verify the rule still catches violations elsewhere.
10. **Run compile/tests:** Confirm refactoring did not break APIs or behavior.
11. **Add to CI:** Ensure tasks are not skipped, profiles match, and gates fail on blocking violations.
12. **Record policy:** Document owners, exceptions, and review conditions upon version upgrades.

These steps illustrate a learning method; the Gradle/Maven commands in this lesson are for learners to use in their own projects, **not commands run while compiling this document**.

## 24. Takeaways

- **Checkstyle is a convention-checking tool on Java source**, especially useful for naming, imports, whitespace, braces, Javadoc, and selected structural metrics.
- A common configuration has **`Checker`** (root module), **`TreeWalker`** (AST traversal), and checks; **`LineLength` does not go under `TreeWalker`**, whereas `MethodName`, `NeedBraces`, and many syntactic checks go under `TreeWalker`.
- **Checkstyle differs from formatters and dataflow analyzers.** Style-compliant code can still suffer NPEs, division by zero, SQL injection, or resource leaks.
- **Gradle and Maven** support Checkstyle integration, yet you must verify plugins, engine versions, source sets, modules, goals/tasks, and actual CI failure conditions.
- **Suppress, filter, disable, and exclude** are distinct. A disappearing warning does not prove code was fixed; overly broad suppressions can hide new style errors.
- **Generated and legacy code** need deliberate scope rules; do not strip dataflow context from other security tools merely to cut style noise.
- **Check both rule coverage and scan completeness:** right config, right Java source level, right files, right plugin version, and task status.
- In **IDE, build, and CI**, use Checkstyle to keep conventions consistent while combining compilers, tests, and appropriate bug/security tools when evaluating program behavior.

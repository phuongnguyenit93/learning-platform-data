# Integrating Source Formatting and Code Rule Checks via Maven Plugins

## 1. Why Do We Need Source Code Quality Gates Inside the Build?

A Java application may **compile cleanly and pass all unit tests**, yet its codebase can still harbor problems that drive up maintenance costs: inconsistent formatting across team members, wildcard imports, unclear method names, missing braces on conditional branches, or error-prone code patterns.

In Maven, a **quality gate** is a check configured to **return a nonzero exit code and fail the build when a published policy is violated**. Binding the check goal to the Maven lifecycle lets the exact same rules run on both developer laptops and CI rather than depending on individual IDE setups.

Three easily confused types of checks:

1. **Formatting**: whitespace, line breaks, indentation, import ordering, etc., following a unified standard. Most issues can be **auto-fixed**.
2. **Code style / conventions**: naming, braces, import style, and structural rules. Many violations require the author to **actively refactor code**, not merely adjust whitespace.
3. **Static code analysis**: finding bug-prone patterns, complexity, duplication, or design issues. It does not replace the compiler, tests, code review, or security audits.

This lesson uses **Spotless Maven Plugin** to standardize Java formatting and **Maven Checkstyle Plugin** to enforce source rules, while introducing **Maven PMD Plugin** as an optional additional check layer. The main example uses **Java 17 + JUnit 5**, with a complete POM and configuration files, followed by fixing violations and CI integration.

## 2. Plugin Roles and Build Behavior

| Tool | Primary Focus | Typical Goals | Auto-modifies Source? | Can Block Build? |
| --- | --- | --- | --- | --- |
| Spotless Maven Plugin | Formatting Java, POMs, text, and selected files | `spotless:check`, `spotless:apply` | **Yes**, when invoking `apply` | Yes, via `check` |
| Maven Checkstyle Plugin | Java source/style rules per XML ruleset | `checkstyle:check` | **No**, `check` does not rewrite Java | Yes |
| Maven PMD Plugin | Ruleset-based static analysis | `pmd:check`, `pmd:cpd-check` | Not an auto-formatter | Yes |
| Maven Compiler Plugin | Java syntax/type correctness and bytecode | `compiler:compile` | No | Yes on compile errors |
| Maven Surefire Plugin | Running unit tests | `surefire:test` | No | Yes when tests fail per config |

**Spotless `apply` and Spotless `check` are not equivalent:**
- `mvn spotless:apply`: **can modify source files in place** to match the formatter.
- `mvn spotless:check`: **validates** and fails if files need reformatting; it does not modify files for the author.
- `mvn checkstyle:check`: reads code, applies the ruleset, and can fail the build. It **does not automatically add braces or rename methods**.
- `mvn pmd:check`: checks PMD violations against reports/rulesets; it does not replace a formatter.

**Recommended workflow:** developers can run `spotless:apply` before committing, while **CI should run `spotless:check` + `checkstyle:check` in non-modifying mode**. CI must catch discrepancies rather than silently rewriting source code and turning green.

## 3. Maven Lifecycle: Which Phase Should Rules Bind To?

Common phases:

```text
validate
   |
compile
   |
test                  -> Surefire runs unit tests
   |
package               -> builds JAR
   |
verify                -> Spotless check + Checkstyle check (if bound)
   |
install
   |
deploy
```

This is a **simplified diagram**, not the entire default lifecycle. In the main example, we bind both quality-check goals to **`verify`**. Therefore:

| Command | Effect on the Example |
| --- | --- |
| `mvn spotless:apply` | Reformats selected Java sources; no need to run full lifecycle |
| `mvn spotless:check` | Runs formatting verification directly |
| `mvn checkstyle:check` | Runs Checkstyle verification directly |
| `mvn test` | Runs through `test`; **does not** trigger the two executions bound to `verify` |
| `mvn package` | Packages the JAR, but **does not** run the two `verify` executions |
| `mvn verify` | Runs compile, unit tests, package, and then quality checks |
| `mvn clean verify` | Deletes old outputs per clean lifecycle, then builds and checks everything |

Some teams bind Checkstyle to `validate` to **fail fast** before compilation. That is valid, though syntactically broken code may produce parser errors different from compiler diagnostics. Binding to `verify` lets the compiler and tests run first, at the cost of requiring developers to invoke `verify` instead of `test` to surface style errors.

**Merely listing a plugin in `<build><plugins>` does not guarantee all its goals run on `mvn verify`.** You need an **execution** binding the relevant goal, unless the packaging/lifecycle binds it by default. This lesson explicitly writes `<phase>verify</phase>` to make it easy for beginners to trace.

## 4. Illustrative Rules for the Practice Lab

We select a small ruleset, enough to distinguish a formatter from a linter:

**Spotless / google-java-format**
- Applies to `src/main/java` and `src/test/java`;
- Standardizes Java formatting using Google Java Format;
- Pins the formatter version so developer machines and CI behave identically;
- Does not evaluate business logic quality.

**Checkstyle**
- `AvoidStarImport`: disallows wildcard imports such as `import java.util.*;`;
- `TypeName`: enforces Java type/class naming conventions;
- `MethodName`: enforces method naming conventions;
- `NeedBraces`: requires curly braces on control statements checked by the rule.

Checkstyle is not responsible for guaranteeing all code is "clean" or bug-free. A properly named class can still contain a broken algorithm; a class formatted with Google Java Format can still have an overly complex method.

Choosing this ruleset deliberately keeps the demo **free of unnecessary conflicts** between the formatter and whitespace rules. In real projects, review Checkstyle rules alongside the formatter. When two tools both enforce indentation or line wrapping using different standards, developers can end up fighting an endless formatting loop.

## 5. Complete Java 17 Practice Lab

### 5.1. File Structure

```text
style-gates-demo/
├── pom.xml
├── config/
│   └── checkstyle/
│       └── checkstyle.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/quality/
    │           └── GreetingApp.java
    └── test/
        └── java/
            └── com/example/quality/
                └── GreetingAppTest.java
```

Three points to note:
1. Root `pom.xml` declares plugins and versions.
2. `config/checkstyle/checkstyle.xml` is a **project-managed rules file**, not generated automatically by Maven.
3. Both Java files use `package com.example.quality;` matching the `com/example/quality/` path under default source roots.

Prerequisites:
- **JDK 17+** for the example;
- a Maven version compatible with the chosen plugins (Maven 3.9.x is a solid reference choice);
- repository/mirror access supplying Maven plugins, JUnit, and `google-java-format` if not already cached.

### 5.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>style-gates-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>com.diffplug.spotless</groupId>
                <artifactId>spotless-maven-plugin</artifactId>
                <version>2.46.1</version>
                <configuration>
                    <java>
                        <includes>
                            <include>src/main/java/**/*.java</include>
                            <include>src/test/java/**/*.java</include>
                        </includes>
                        <googleJavaFormat>
                            <version>1.24.0</version>
                            <style>GOOGLE</style>
                        </googleJavaFormat>
                    </java>
                </configuration>
                <executions>
                    <execution>
                        <id>check-java-format</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>3.6.0</version>
                <configuration>
                    <configLocation>config/checkstyle/checkstyle.xml</configLocation>
                    <encoding>UTF-8</encoding>
                    <consoleOutput>true</consoleOutput>
                    <failOnViolation>true</failOnViolation>
                    <includeTestSourceDirectory>true</includeTestSourceDirectory>
                    <includeResources>false</includeResources>
                    <includeTestResources>false</includeTestResources>
                </configuration>
                <executions>
                    <execution>
                        <id>check-java-rules</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **standalone, complete POM**; do not add other fragments from this lesson to it if you only want to run the core example.

**Block-by-block breakdown:**

- `project.build.sourceEncoding=UTF-8`: locks a shared charset for the build.
- `maven.compiler.release=17`: compiles Java targeting release 17 when Maven uses a supporting toolchain/JDK.
- JUnit Jupiter dependency has `scope=test`: used for test compilation/execution, excluded from the runtime classpath of the main program.
- Surefire Plugin 3.5.4 runs JUnit Jupiter tests matching naming conventions.
- Spotless Plugin 2.46.1 targets only the two selected Java source trees. The `check` goal binds to `verify`.
- `googleJavaFormat` uses version `1.24.0` and style `GOOGLE`; **the formatter version itself must also be pinned**, not just the Maven plugin version.
- Checkstyle Plugin 3.6.0 reads `config/checkstyle/checkstyle.xml`, enables checking test sources, and sets `failOnViolation=true`.
- `includeResources=false` and `includeTestResources=false` keep the example focused on Java code without scanning unrelated text resources.
- Both plugins declare real `<executions>` under `<build><plugins>`, enabling `mvn verify` to act as a quality gate.

**No auto-formatting step runs when CI invokes `verify`.** Only Spotless `check` is bound to the lifecycle, not `apply`. This preserves the CI checkout as-is so violations are fixed and committed properly in a follow-up commit.

### 5.3. `config/checkstyle/checkstyle.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
        <module name="TypeName"/>
        <module name="MethodName"/>
        <module name="NeedBraces"/>
    </module>
</module>
```

This is a **complete Checkstyle XML file**, separate from the POM. It contains:
- Root `Checker`: the main configuration module.
- `TreeWalker`: traverses Java syntax and applies the corresponding rules.
- `AvoidStarImport`: rejects `java.util.*`-style wildcard imports.
- `TypeName`, `MethodName`: naming rules.
- `NeedBraces`: requires braces for control statements supported by the rule.

**Do not paste Checkstyle XML into the POM** as a new `<plugin>`. First create the file at `config/checkstyle/checkstyle.xml`, then `configLocation` in the POM points to it.

If a team prefers built-in standard rulesets, the Maven Checkstyle Plugin also ships `sun_checks.xml` and `google_checks.xml`. Those are **larger and stricter rulesets** that a small demo might not immediately satisfy if copied verbatim. This lesson intentionally uses a minimal custom ruleset to illustrate the mechanism.

### 5.4. `src/main/java/com/example/quality/GreetingApp.java`

```java
package com.example.quality;

public final class GreetingApp {
  private GreetingApp() {}

  public static String greeting(String name) {
    if (name == null || name.isBlank()) {
      return "Hello, friend!";
    }
    return "Hello, " + name.strip() + "!";
  }

  public static void main(String[] args) {
    System.out.println(greeting(" Maven "));
    System.out.println(greeting(" "));
  }
}
```

This is complete Java 17 code. `String.isBlank()` and `String.strip()` were introduced in Java 11, so they work with release 17. Methods follow lower camel case naming and every `if` has braces.

Output:
- `greeting(" Maven ")` returns `Hello, Maven!`;
- `greeting(" ")` returns `Hello, friend!`;
- `greeting(null)` also returns `Hello, friend!`.

**Google Java Format** may adjust whitespace and import layout without altering Java behavior. Because the exact formatter version is pinned, developers and CI share an identical reference standard.

### 5.5. `src/test/java/com/example/quality/GreetingAppTest.java`

```java
package com.example.quality;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreetingAppTest {
  @Test
  void trimsInput() {
    assertEquals("Hello, Maven!", GreetingApp.greeting(" Maven "));
  }

  @Test
  void returnsFallbackForBlank() {
    assertEquals("Hello, friend!", GreetingApp.greeting(" "));
  }

  @Test
  void returnsFallbackForNull() {
    assertEquals("Hello, friend!", GreetingApp.greeting(null));
  }
}
```

This is a compilable JUnit Jupiter test class with **3 test methods**. Its `Test.java` suffix is picked up by Surefire by default. `assertEquals` uses an explicit static import, **not a wildcard**.

The test method names follow lower camel case, satisfying `MethodName`. Test sources are also checked by Spotless because `<includes>` covers `src/test/java/...`, and by Checkstyle because `includeTestSourceDirectory=true`.

### 5.6. Running from the Root Directory

First, ensure a compatible Maven/JDK is active:

```bash
mvn -version
```

If you typed the sources manually or your IDE formatted them differently, a developer can normalize them **once before committing**:

```bash
mvn -B -ntp spotless:apply
```

This command **can modify Java files on disk**, so review `git diff` before committing. If files already match the format, the formatter makes no changes.

Check formatting standalone:

```bash
mvn -B -ntp spotless:check
```

Check Checkstyle standalone:

```bash
mvn -B -ntp checkstyle:check
```

Run the full quality gates and tests:

```bash
mvn -B -ntp clean verify
```

A successful build will:
1. Compile `GreetingApp.java`;
2. Compile and run **3 JUnit Jupiter tests**;
3. Build the JAR in the `package` phase;
4. Run Spotless formatting check and Checkstyle rules in `verify`;
5. Return a success exit code when there are no compiler, test, or quality gate errors.

**Do not assume Maven logs have an exact line count**, as output depends on plugin versions, local repositories, and environment. The number of test methods in the code above is **3**, and a typical report path is:

```text
target/surefire-reports/TEST-com.example.quality.GreetingAppTest.xml
```

### 5.7. Running the Java Class and Exact Stdout

After `mvn clean verify`, run:

```bash
java -cp target/classes com.example.quality.GreetingApp
```

**Exact stdout of the Java program**, excluding Maven logs:

```text
Hello, Maven!
Hello, friend!
```

The sample POM does not write `Main-Class` to the manifest. Therefore **do not** assume `java -jar target/style-gates-demo-1.0.0.jar` works. Executable JAR packaging is a separate topic from quality gates.

## 6. Intentionally Triggering a Formatting Error

Suppose a developer writes Java code lacking spaces and line breaks:

```java
package com.example.quality;
public final class Demo{public static void run(){System.out.println("ok");}}
```

This is an **unformatted illustrative snippet**, not a file to add to the demo project unmodified. The Java compiler accepts this syntax, yet Google Java Format wants to reformat it.

If this code resides in a Java file targeted by Spotless, running:

```bash
mvn spotless:check
```

reports a formatting error, names the file, and suggests `spotless:apply`. This proves **compiler success does not imply formatting success**.

Fix via:

```bash
mvn spotless:apply
mvn spotless:check
```

After applying, the formatting becomes equivalent to:

```java
package com.example.quality;

public final class Demo {
  public static void run() {
    System.out.println("ok");
  }
}
```

**Technical note:** The `Demo` example lacks a private constructor, yet this lesson's Checkstyle ruleset does not enable `HideUtilityClassConstructor`, so Checkstyle will not enforce an unconfigured policy. The main `GreetingApp` demo includes a private constructor.

When running Spotless `check`, most violations stem from differences between the current file content and what **the formatter produces**. Never assume a file "looks fine" and passes formatting; run the `check` goal itself.

## 7. Triggering Checkstyle Errors That Formatters Do Not Solve

### 7.1. Wildcard Imports

Example:

```java
import java.util.*;
```

This Java syntax is valid, yet `AvoidStarImport` flags a violation. Explicit imports are:

```java
import java.util.List;
import java.util.Map;
```

These two snippets only illustrate import declarations, **not complete Java files**. When writing real classes, import only the types actually used.

Formatters can sometimes organize/clean up imports if extra steps are configured, but **do not assume Spotless fixes all Checkstyle violations**. In this lesson's POM, Spotless primarily runs Google Java Format; `AvoidStarImport` is an independent Checkstyle policy.

### 7.2. Method Naming Violations

For example, `public void DO_WORK() {}` violates `MethodName`. Renaming a method is not mere whitespace formatting: you must update both the declaration and call sites, and consider public API compatibility.

### 7.3. Missing Braces

Control statement example:

```java
if (enabled)
  start();
```

This is an **illustrative snippet**, not a standalone Java class. `NeedBraces` requires braces per policy:

```java
if (enabled) {
  start();
}
```

**Formatting is not semantic refactoring.** Even though Google Java Format indents the statement cleanly, it should not be expected to fix structural rules like Checkstyle's automatically.

### 7.4. Error-Reading Workflow

If `mvn checkstyle:check` fails:
1. Locate the Checkstyle rule name, such as `AvoidStarImport` or `NeedBraces`.
2. Note the file path and line/column number if printed.
3. Read the rule in `config/checkstyle/checkstyle.xml`.
4. Fix the root cause in the source code rather than deleting the rule.
5. Re-run the direct goal, then `mvn clean verify`.
6. For rules producing false positives, discuss team policy and consider a narrow, documented suppression.

Maven's `BUILD FAILURE` line only signals failure; **the violation log immediately preceding it** tells you what broke.

## 8. Checkstyle: How Do `check` and `checkstyle` Differ?

The Maven Checkstyle Plugin provides multiple goals. Two goals must be distinguished:

- **`checkstyle:check`**: executes the check and **can fail the build** on violations. This is the right goal for a quality gate.
- **`checkstyle:checkstyle`**: is for **Checkstyle reporting**, generating a report for Maven Site or direct invocation, and **does not replace `check` in a build gate**.

Example commands:

```bash
mvn checkstyle:check
mvn checkstyle:checkstyle
```

Similarly, configuring the plugin under `<reporting>` for Maven Site **does not automatically make `mvn verify` fail**. To run a quality gate during `mvn verify`, configure a goal execution under `<build><plugins>` or an equivalent mechanism.

### `failOnViolation` vs. `failsOnError`

The Maven Checkstyle Plugin includes options:
- `failOnViolation`: when enabled, lets the plugin **fail the build based on violation severity/threshold parameters**; defaults to `true` on the `check` goal.
- `failsOnError`: a stricter option that can fail the build early when Checkstyle reports any violation/error, before logging/counting steps handled by `failOnViolation`.

This lesson explicitly sets **`failOnViolation=true`** because a clear gate is desired. Do not enable every flag at once without understanding how they affect logging and policy. When needing warning/error distinctions, consult Checkstyle parameters like `violationSeverity` or `maxAllowedViolations` if supported by your plugin version.

**Do not equate Checkstyle warnings with Java compiler warnings.** Code can emit different warning categories, and thresholds/policies are governed by the ruleset plus goal configuration.

## 9. Where Should Checkstyle Rules Start?

Teams without coding conventions often fall into two extremes:
- **Zero rules:** every style issue is reviewed manually.
- **Enabling a huge ruleset immediately:** thousands of legacy violations and formatter conflicts cause every PR to fail on unrelated lines.

A sensible starting path:
1. Lock down the formatter version first.
2. Pick a few non-controversial **structural** Checkstyle rules (imports, braces, naming).
3. Run on a small project and evaluate false positives.
4. Add rules incrementally in groups with a clear owner.
5. Never disable violations wholesale just to keep the build green.

Rule groups commonly considered:

| Group | Meaning | Notes |
| --- | --- | --- |
| Naming | Class/method/variable naming | Public API renames can impact consumers |
| Imports | Wildcards, unused imports | Formatters may also handle parts if configured |
| Braces | Conditionals/loops require braces | Prevents bugs when adding statements to branches |
| Whitespace | Spacing, line width | Easily conflicts with another formatter |
| Javadoc | Documentation requirements | Distinguish public API from internal code |
| File/headers | License/copyright headers | Must match project licensing policy |
| Complexity | Nesting/complexity limits | Consider pairing with PMD if appropriate |

This does not mean every rule should be turned on in the demo. **Keep a single source of truth for formatting**, and use Checkstyle to enforce rules the formatter does not represent.

## 10. Adding PMD as an Optional Static Analysis Layer

Spotless and Checkstyle cover formatting and conventions, whereas **PMD** focuses more broadly on code quality rules: code smells, bug-prone idioms, complex methods, and other rulesets.

Apache Maven PMD Plugin provides goals:
- `pmd:pmd`: analyzes and generates a report;
- `pmd:check`: can **fail the build when the report contains violations exceeding policy**;
- `pmd:cpd-check`: checks code duplication via CPD per policy.

To add PMD once the baseline example is stable, you can **add** this plugin inside `<build><plugins>` of the POM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-pmd-plugin</artifactId>
    <version>3.28.0</version>
    <configuration>
        <failOnViolation>true</failOnViolation>
        <verbose>true</verbose>
    </configuration>
    <executions>
        <execution>
            <id>check-static-analysis</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

**This is an optional variant**, not included in the complete POM in Section 5. `pmd:check` can invoke the required analysis goal before evaluating the report per plugin docs. When adding it to a real project:
- Decide clearly on the **ruleset** and priority levels that should fail the build;
- Verify that the PMD version supports your project's Java syntax;
- Do not confuse PMD with the Spotless formatter;
- Avoid enabling CPD on tiny projects just to add metrics: pick intentional thresholds and ignored files.

It can be run standalone:

```bash
mvn org.apache.maven.plugins:maven-pmd-plugin:3.28.0:check
```

The direct command uses full goal coordinates to avoid relying on prefix resolution when the plugin is not yet declared in the POM. The main example requires only Spotless + Checkstyle; PMD is an expansion step as the team matures.

## 11. Which Files Get Checked? Includes, Excludes, and Generated Sources

Spotless Java target in the POM:

```xml
<java>
    <includes>
        <include>src/main/java/**/*.java</include>
        <include>src/test/java/**/*.java</include>
    </includes>
    <googleJavaFormat>
        <version>1.24.0</version>
    </googleJavaFormat>
</java>
```

This is a **`configuration` block already present in the POM**, not a second POM. The Ant-style pattern `src/main/java/**/*.java` targets source files inside package subdirectories.

In projects with generated Java sources under `target/generated-sources`, do not manually format generator output and commit it unless that is an intentional workflow. Spotless in the example targets only `src/main/java` and `src/test/java`, ignoring `target`.

Checkstyle defaults to the project's source roots and provides parameters to exclude generated sources in supported versions. If a code generator registers new compile source roots, **verify empirically** whether Checkstyle scans the generated files and configure `excludes`/`excludeGeneratedSources` accordingly.

Parameter example from Maven Checkstyle Plugin 3.6.0:

```xml
<excludeGeneratedSources>true</excludeGeneratedSources>
```

This is an **optional parameter inside Checkstyle Plugin's `<configuration>`**, not a tag valid on every plugin. Use it when generated code must not be edited by hand.

### Do Not Blindly Exclude All Legacy Files

Sometimes you need to suppress a rule for generated code or vendored legacy libraries. Use:
- Narrow exclusions with documented justification;
- A suppressions filter with an owner and review expiration;
- Ratcheted violation thresholds scheduled to shrink when tools support them;
- Observable reporting instead of permanent `skip=true`.

**A file outside `includes` is not checked**, so "green CI" does not automatically guarantee the **entire repository** is formatted. Keep scopes aligned with real source trees in the project.

## 12. Multi-Module Configuration: Avoiding Aggregator-Only Execution

A multi-module project has a `packaging=pom` parent and several Java modules:
- `core`;
- `adapter`;
- `app`.

To make every module adhere to Spotless/Checkstyle, **manage versions and executions where child modules actually inherit or apply them**.

### `pluginManagement` vs. `plugins`

In the parent:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>com.diffplug.spotless</groupId>
                <artifactId>spotless-maven-plugin</artifactId>
                <version>2.46.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

This is only a **version management template**; it does not bind `spotless:check` for all modules yet. To run the quality gate across children, declare the plugin in `<build><plugins>` of the children or inherit it from parent `<build><plugins>` with appropriate `<executions>`.

**Do not declare a plugin in `<reporting>` and assume `mvn verify` will fail automatically.** Reporting and build execution are two separate mechanisms.

### Sharing a Single Checkstyle XML

With a root layout:

```text
workspace/
├── pom.xml
├── config/checkstyle/checkstyle.xml
├── core/pom.xml
└── app/pom.xml
```

When Checkstyle runs **inside `core` or `app`**, the relative path `config/checkstyle/checkstyle.xml` may resolve relative to **each module's `project.basedir`** and fail to be found. Resolve this explicitly:
1. For first-level child modules, set `configLocation` appropriately, such as `../config/checkstyle/checkstyle.xml` if your layout matches the diagram above;
2. Package the rules file into **a Checkstyle configuration JAR artifact** and declare it as a plugin dependency when sharing across repositories;
3. Use paths/properties verified against your actual Maven version and root discovery behavior.

Do not assume a root `configLocation` resolves identically in every module when modules sit at different nesting depths.

### Which Modules Need Quality Gates?

- Java library/CLI: typically checks both main and test Java sources.
- Aggregator `pom` parent: usually contains no Java sources; plugins may have nothing to check.
- Code generator: check **generator source**, while handling generated source under its own policy.
- POM/config-only module: optionally format XML/POM files, without forcing Java Checkstyle to look for Java sources.

## 13. Bringing Quality Gates into CI and Pull Requests

The CI goal is to verify the exact files a developer intends to commit, using the same build configuration.

A job can run:

```bash
mvn -B -ntp clean verify
```

With the POM from Section 5:
- Compiler and tests execute first;
- Spotless `check` and Checkstyle `check` run at `verify`;
- If formatting or style rules are violated, Maven returns a **nonzero exit code** and CI must mark the job failed;
- CI **does not** run `spotless:apply`.

An illustrative GitHub Actions workflow:

```yaml
name: Maven quality
on:
  pull_request:
  push:

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Verify build and source quality
        run: mvn -B -ntp clean verify
```

This is an **illustrative workflow** for GitHub Actions. If an organization uses GitLab CI, Jenkins, or an internal CI system, the principle remains identical: check out the commit under test, provision the right Java/Maven versions, run Maven `verify`, and rely on the exit code to block merges/deploys.

**Having a workflow file alone does not block merges.** On the hosting platform, configure branch protection / required checks if you want a passing job to be mandatory before merge.

### Why Not Run `apply` in CI?

If CI runs `spotless:apply`, it reformats files inside its temporary workspace. The job then passes using **source modified by CI**, while the developer's **committed code remains unformatted**. Therefore, quality gates must use `check`; fixing source files belongs to the developer or an explicit, transparently managed auto-commit workflow.

### Should `check` Bind to `validate` to Fail Early?

Depends on the team:
- `validate`: fast, catches violations early; Checkstyle may parse code that hasn't compiled yet.
- `verify`: compiler/tests run first, good for holistic checks; slower when formatting fails.
- Running `mvn spotless:check checkstyle:check` directly: convenient as a quick pre-commit check, provided you know plugin prefix syntax and configuration.

**Important:** Do not rely on `mvn test` to conclude formatting/rules pass when executions are bound to `verify`.

## 14. Distinguishing Build Failures from Plugin Environment Errors

A quality gate failure does not always mean bad source code:

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `spotless:check` lists files needing formatting | Source differs from formatter output | Run `spotless:apply`, review diff, commit |
| `checkstyle:check` flags `AvoidStarImport` | Wildcard import | Replace with explicit imports |
| `NeedBraces` | Missing braces on control statement | Add braces and re-run tests |
| `TypeName` or `MethodName` | Naming violates convention | Rename and update call sites |
| Checkstyle cannot find `checkstyle.xml` | Wrong `configLocation`/basedir | Create file, fix path |
| Maven `No plugin found for prefix` | Prefix unresolved or plugin undeclared | Check `<build><plugins>`, use full goal coordinates |
| Plugin/dependency download error | Maven Central/mirror/proxy/network/offline | Check `settings.xml`, repository availability |
| Formatter fails on current JDK | Plugin/formatter has a different minimum JRE | Check `mvn -version`, plugin release requirements |
| `mvn test` green but `mvn verify` fails style | Checks bound to `verify` | Run full lifecycle and fix source |
| Checkstyle report exists yet build stays green | Report goal ran instead of `check`, or threshold/skip | Check `check` binding and `failOnViolation` |
| A module is skipped | `-pl`, `-N`, execution inheritance, or wrong includes | Check Reactor Build Order / effective POM |
| Generated Java reports thousands of violations | Tool is scanning generated source | Add narrow exclusions |
| CI green despite unformatted code | Job runs `apply` or goal unbound to lifecycle | Use `check` only, inspect POM execution |
| Developers format code differently | Unpinned formatter/plugin versions or IDE drift | Pin versions and run Maven gate |
| A rule produces excessive false positives | Rule unsuitable for codebase | Review rule or add documented suppression |
| PMD flags bug pattern unrelated to formatting | Conflating two responsibilities | Analyze code logic, not just whitespace |
| `BUILD FAILURE` lacks location details | Truncated logs or console output disabled | Inspect full reports/logs, enable console output |

Do not lump every error into "quality failure." **A plugin download failure** does not prove source code is wrong; **a rule violation** must not be "fixed" by disabling the check.

### Practical Debugging Steps

1. Confirm `mvn -version`: Maven and Java runtime.
2. Check the POM for Spotless/Checkstyle **plugin versions and executions**.
3. Verify `config/checkstyle/checkstyle.xml` actually exists.
4. Run `mvn spotless:check` then `mvn checkstyle:check` separately to isolate errors.
5. If formatting fails, run `spotless:apply` **in the developer working tree** and inspect `git diff`.
6. If Checkstyle fails, inspect `rule`, `file`, `line`, then fix code or review policy.
7. Run `mvn clean verify` to confirm **tests + both gates**.
8. On CI, verify the real job runs `verify` and checks the exit status.
9. In a reactor, verify every module has executions and proper file scopes.
10. Never disable checks permanently just to reach `BUILD SUCCESS`.

## 15. Baselines, Suppressions, and Gradual Adoption in Legacy Codebases

An older codebase may have thousands of unformatted files. Running `spotless:apply` across **the entire repo** at once can create a massive PR that is hard to review and prone to merge conflicts.

A safer rollout plan:
- Lock rules and plugin versions in a dedicated configuration PR.
- Pilot the formatter on a bounded directory or group of files.
- Keep formatting-only PRs separate when needed, avoiding mixing logic refactors with thousands of whitespace diffs.
- Scope rules/file patterns intentionally with a roadmap to expand.
- Use Spotless **ratchet** if it fits your VCS policy and you understand the baseline commit; it enforces formatting on changed branches in some scenarios rather than formatting the whole repo up front.
- Use narrow Checkstyle suppressions where issues genuinely cannot be fixed immediately; keep notes explaining why and when to revisit.

**Never use suppressions as a permanent dumping ground for all violations.** Every suppression should have a tight scope (rule, file, line where practical), a rationale, and an owner.

### Checkstyle Suppressions

The Maven Checkstyle Plugin supports `suppressionsLocation`, yet how suppressions wire up also depends on the Checkstyle XML `SuppressionFilter` and configured expressions. Writing only:

```xml
<suppressionsLocation>config/checkstyle/suppressions.xml</suppressionsLocation>
```

without adding a matching `SuppressionFilter` inside Checkstyle XML should not be assumed to enable suppressions. Read the plugin docs and test one violation to confirm it is suppressed as expected.

The demo **uses no suppressions**, keeping results straightforward so any Checkstyle violation across the four rules fails the build.

## 16. How Can Formatter and Checkstyle Rules Conflict?

For example, Spotless applies Google Java Format, while another Checkstyle ruleset enforces tabs or 4-space indentation that contradicts the formatter. A developer might:
1. Run `spotless:apply` -> formats with 2 spaces;
2. Run `checkstyle:check` -> flags indentation error;
3. Manually edit to 4 spaces;
4. Run `spotless:check` -> fails again.

This is a **policy conflict**, not a lack of developer skill. The fix is to **pick a single canonical formatter** and adjust/simplify Checkstyle so it does not enforce conflicting layout rules, or select a formatter whose style matches the ruleset.

Similarly, if Spotless is configured to sort imports differently from Checkstyle's `ImportOrder`, align the ordering rules across both tools.

**Conflict checklist:**
- Which formatter owns indentation?
- Which formatter owns line wrapping?
- Which tool manages import order and wildcard imports?
- Are Javadoc rules enabled? How does the formatter touch Javadocs?
- Are generated sources or vendored files being scanned?
- Was the formatter version pinned when updating the Checkstyle ruleset?

Do not rip out Checkstyle entirely because of one incompatible rule; usually you only need to adjust overlapping layout checks.

## 17. `spotless:apply` Must Not Be Mistaken for "All Bugs Fixed"

Formatters mainly transform **textual representation**. Even right after `spotless:apply` succeeds, there can still be:
- Type names violating `TypeName`;
- Method names violating `MethodName`;
- Missing braces that the formatter does not insert;
- Unvalidated input data;
- NPEs, resource leaks, or transaction bugs;
- SQL injection or other security vulnerabilities.

A complete quality gate requires compiler/tests, suitable static analysis, security checks, and code reviews commensurate with product risk.

**Therefore the final verification command must be `mvn clean verify`, not just `mvn spotless:apply`.**

## 18. Version Control and Reproducibility

Because formatter output can shift between versions:
- Pin both `spotless-maven-plugin` and `google-java-format` versions.
- Pin the `maven-checkstyle-plugin` version and store the XML ruleset in version control.
- Upgrade plugins/formatters in dedicated PRs and review formatting diff scope.
- Pin the JDK running Maven (not only `maven.compiler.release`), because formatter plugins can have their own minimum JRE requirements.
- Prevent CI from pulling tools from untrusted sources; use organization-approved repositories/mirrors when needed.
- In multi-module builds, manage versions centrally in the parent so no module accidentally runs a different plugin version.

`project.build.sourceEncoding=UTF-8` helps keep source text encoding consistent, though **it does not automatically normalize line endings across all files or editor configs**. Use `.gitattributes`, EditorConfig, and Spotless format steps when strict cross-platform consistency is required.

Teams running the same formatter in Maven and CI eliminate pointless whitespace debates during code review.

## 19. Self-Check Exercises

1. **Purpose:** Why do passing unit tests not prove source formatting is correct?
2. **Comparison:** How do `spotless:check` and `spotless:apply` differ in their effect on files?
3. **CI design:** Why should CI run `check` instead of `apply`?
4. **Lifecycle:** When check goals bind to `verify`, does `mvn test` execute the quality gate?
5. **Scope:** What files does `src/main/java/**/*.java` select? Does it scan `target/generated-sources`?
6. **Checkstyle:** Which rule in the example XML detects `import java.util.*;`?
7. **Naming:** Does `MethodName` rename methods for you?
8. **Test sources:** What makes both Checkstyle and Spotless inspect files in `src/test/java`?
9. **Configuration:** Why is declaring a plugin in `<reporting>` insufficient to fail `mvn verify`?
10. **PMD:** When should PMD be added alongside Spotless and Checkstyle?
11. **Multi-module:** Why can a relative `configLocation` fail when child modules live in subfolders under root?
12. **Generated code:** Why should you avoid hand-formatting generator output without an intentional workflow?
13. **Scope:** Does a green quality gate mean the entire repository complies if folders are excluded?
14. **Policy conflict:** Why shouldn't you enable Checkstyle indentation rules that contradict Google Java Format?
15. **Output:** Which Java command runs `GreetingApp` after building, and what exact two lines does it print?

### Brief Answers

- **1:** Tests assert runtime behavior, not formatting across all source files.
- **2–3:** `check` only verifies without modifying; `apply` rewrites sources, fitting developer workflows rather than CI.
- **4:** No; the command must reach `verify` or invoke the goal directly.
- **5:** Selects Java files in declared source trees; does not scan `target`.
- **6:** `AvoidStarImport`.
- **7:** No; Checkstyle `check` flags violations for the developer/refactoring to fix.
- **8:** Spotless includes the test tree, and Checkstyle has `includeTestSourceDirectory=true`.
- **9:** `<reporting>` is for generating reports, not binding build-failing goals.
- **10:** When you need static analysis for bugs/code smells/duplication per policy.
- **11:** Config paths typically resolve relative to each project's `basedir`.
- **12:** Generated code is overwritten when generators run, making manual edits unsustainable.
- **13:** No; only files inside the configured scope are verified by the gate.
- **14:** Developers get trapped in an endless format/fix loop; align on one style.
- **15:** `java -cp target/classes com.example.quality.GreetingApp` prints `Hello, Maven!` and `Hello, friend!`.

## 20. Checklist Before Making This a Required Quality Gate

- [ ] POM pins Spotless Plugin and formatter engine versions.
- [ ] POM pins Checkstyle Plugin version; ruleset XML is in version control.
- [ ] Spotless targets cover the required Java main/test trees.
- [ ] Checkstyle `configLocation` resolves properly in every module.
- [ ] `check` goals are bound to an appropriate phase, such as `verify`.
- [ ] CI runs `mvn -B -ntp clean verify`, never `spotless:apply` automatically.
- [ ] CI respects nonzero exit codes and configures required checks when blocking merges.
- [ ] Developers know to run `spotless:apply` and inspect `git diff`.
- [ ] Unit tests still run; quality gates do not replace tests.
- [ ] No Checkstyle layout rules conflict with the formatter.
- [ ] Not accidentally scanning generated/vendor code or skipping critical sources.
- [ ] All suppressions/exclusions are narrow and justified.
- [ ] Rule violations genuinely fail the build; verified with an intentional failure test.
- [ ] The difference between `mvn test` and `mvn verify` is understood by the team.
- [ ] Maven's JDK is recent enough for plugins/formatters, and Java release target is controlled.
- [ ] In a reactor, Java modules inherit/apply the plugin executions properly.
- [ ] A gradual adoption plan exists to avoid giant reformat PRs.
- [ ] When adding PMD, configure a distinct ruleset and failure threshold rather than treating it as a formatter.
- [ ] After fixing violations, both `clean verify` and running the Java code succeed.

**Conclusion:** In Maven, effective source quality gate integration means **automatically verifying agreed-upon rules directly inside the lifecycle**. Spotless `check` keeps formatting uniform, Spotless `apply` helps developers fix source files, Checkstyle `check` enforces coding conventions, and PMD can extend static analysis. When properly configured under `<build><plugins><executions>`, bound to `verify`, with clear source scopes and rulesets, and run in CI, a non-compliant pull request is blocked automatically instead of relying purely on manual review comments.

## References

- [Spotless — Maven Plugin README, quickstart, Java, check/apply, lifecycle](https://github.com/diffplug/spotless/blob/main/plugin-maven/README.md)
- [Spotless — Maven Plugin Change Log](https://github.com/diffplug/spotless/blob/main/plugin-maven/CHANGES.md)
- [Apache Maven Checkstyle Plugin — Usage](https://maven.apache.org/plugins/maven-checkstyle-plugin/usage.html)
- [Apache Maven Checkstyle Plugin — checkstyle:check](https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html)
- [Apache Maven Checkstyle Plugin — Custom Checker Configuration](https://maven.apache.org/plugins/maven-checkstyle-plugin/examples/custom-checker-config.html)
- [Apache Maven Checkstyle Plugin — Suppressions Filter](https://maven.apache.org/plugins/maven-checkstyle-plugin/examples/suppressions-filter.html)
- [Checkstyle — Getting Started and Rule Configuration](https://checkstyle.org/getting-started.html)
- [Apache Maven PMD Plugin — Violation Checking](https://maven.apache.org/plugins/maven-pmd-plugin/examples/violationChecking.html)
- [Apache Maven PMD Plugin — pmd:check](https://maven.apache.org/plugins/maven-pmd-plugin/check-mojo.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)

# Checking Redundant or Missing Dependencies with Maven `dependency:analyze`

> Topic: **Build Tool Maven** · Knowledge Group: **Dependency Declarations**.

## 1. Why Analyze Dependencies When Maven Still Builds?

Maven allows dependencies to pull in libraries they require (*transitive dependencies*). As a result, an application can compile even when `pom.xml` does not list every JAR appearing on the classpath. While convenient, this mechanism sometimes hides mistakes:

- The application **directly uses classes from library B** while the POM declares only A; B happened to be pulled in by A. When A upgrades and no longer needs B, the application suddenly fails to compile.
- The POM still **declares library C** after the code stopped using it. The classpath becomes harder to manage and may pull in unnecessary transitive dependencies.
- Some libraries **are used at runtime** via reflection, Java `ServiceLoader`, annotation processors, or frameworks. Looking solely at bytecode, an analysis tool may mistakenly think they are unused.

The **`dependency:analyze`** goal of the **Maven Dependency Plugin** helps catch the first two mistakes. However, it produces **evidence to investigate**, not an instruction to delete dependencies automatically.

This lesson uses **Maven 3.x, Java 17+, and Maven Dependency Plugin 3.11.0**; the example dependency versions are chosen specifically so you can reproduce the warnings. Objectives:

1. Understand the difference between `Used declared`, `Used undeclared`, and `Unused declared`.
2. Run `dependency:analyze`, explaining warnings from **bytecode analysis**, without confusing it with `dependency:tree`.
3. Write a Java 17 project that compiles cleanly yet has both a **missing direct dependency** and a **redundant declared dependency**.
4. Fix the POM safely, distinguishing compile/test/runtime usage and avoiding accidentally deleting dynamically loaded providers.
5. Bind `analyze-only` to `verify` and enable `failOnWarning` to create a quality gate in CI.
6. Know when to apply verified exceptions rather than ignoring warnings wholesale.

## 2. Direct Dependencies, Transitive Dependencies, and `dependencyManagement`

A directly declared dependency looks like:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-text</artifactId>
    <version>1.12.0</version>
</dependency>
~~~

The snippet above is a **fragment** inside `<dependencies>` of a Maven POM. `commons-text:1.12.0` depends on `org.apache.commons:commons-lang3:3.14.0`; thus a project using `commons-text` normally also receives `commons-lang3` on its classpath through dependency resolution.

~~~text
org.example:dependency-analysis-demo:jar:1.0.0
  |
  +-- org.apache.commons:commons-text:jar:1.12.0:compile
  |     |
  |     \-- org.apache.commons:commons-lang3:jar:3.14.0:compile
  |
  \-- org.apache.commons:commons-collections4:jar:4.4:compile
~~~

The diagram is simplified to focus on the three artifacts of the hands-on exercise. `commons-text` and `commons-collections4` are **direct**; `commons-lang3` is pulled **transitively** through `commons-text`.

If project code only calls the `StringEscapeUtils` API from `commons-text`, a direct declaration for `commons-lang3` is not yet needed merely because it appears in the tree. However, if project code **imports/calls `org.apache.commons.lang3.StringUtils`**, `commons-lang3` has become a **direct** API dependency and should be declared explicitly.

**Important distinction:** `<dependencyManagement>` (including BOMs) manages the version/scope of dependencies when they are declared, yet **does not automatically add** JARs to the classpath. When a module directly uses B's API, you need a `<dependency>` in that module; if the version is already managed by a parent/BOM, `<version>` can be omitted in the declaration.

### 2.1. Which Scope Fits?

| Scope | Practical Meaning | Example |
| --- | --- | --- |
| `compile` (default) | Needed when compiling and running main code | Library API called directly from `src/main/java` |
| `provided` | Needed to compile, yet deployment environment supplies runtime | Container's Servlet API |
| `runtime` | Not needed to compile main code; implementation needed at runtime | Dynamically selected JDBC driver |
| `test` | Needed for test code or test frameworks | JUnit, Mockito, AssertJ |
| `system` | Points to a JAR on disk via `systemPath` | Low portability; avoid if possible |
| `import` | Imports a BOM (`pom` type) inside `dependencyManagement` | Version management |

Do not switch everything to `compile` just to silence warnings. Do not switch a dependency to `runtime` just because compilation happens to see that API transitively. Scope must match the **actual timing and manner of usage** in the application.

## 3. Maven Dependency Plugin and the Three Result Categories

Specific goal:

~~~text
org.apache.maven.plugins:maven-dependency-plugin:3.11.0:analyze
~~~

Run on a project with a `pom.xml`:

~~~bash
mvn dependency:analyze
~~~

Or invoke with full coordinates when pinning the plugin version:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:analyze
~~~

**According to the 3.11.0 plugin docs**, `dependency:analyze` is designed to run standalone. This goal **automatically runs the lifecycle up to `test-compile`** before inspecting, in order to obtain bytecode for main/test classes. It uses Maven Dependency Analyzer to compare **classes referenced by bytecode** against dependency declarations and resolved artifacts.

Common categories:

| Category | Right Interpretation | Action |
| --- | --- | --- |
| `Used and declared` | Code uses the artifact and it is already declared | Keep; check scope and version |
| `Used but undeclared` | Code uses the artifact yet it is not declared directly | Usually **add a direct dependency** |
| `Unused but declared` | Declared directly yet analyzer finds no code using it | **Investigate** before deleting or keeping with justification |
| Non-test scoped, test-only usage | Dependency used only in tests yet scope may be overly broad | Check changing to `test` or justified exception |

Sample output of the two warning categories:

~~~text
[WARNING] Used undeclared dependencies found:
[WARNING]    org.apache.commons:commons-lang3:jar:3.14.0:compile
[WARNING] Unused declared dependencies found:
[WARNING]    org.apache.commons:commons-collections4:jar:4.4:compile
~~~

This is a **sample of the key lines**, not verbatim full Maven output. Version numbers/paths may differ if a real project uses `dependencyManagement`, conflict mediation, or exclusions.

By default `failOnWarning=false`; therefore **builds can still report `BUILD SUCCESS` with warnings**. To enforce in CI, configure strict mode after addressing real warnings and false positives.

### 3.1. Do Not Confuse `analyze` with `tree`

- `dependency:tree` shows **which dependencies are resolved and from which paths**; `tree` does not check whether APIs are actually used by bytecode.
- `dependency:analyze` compares **bytecode-detected usage** against declarations; it does not edit the POM itself.
- `dependency:analyze-only` performs the same analysis without **re-running `test-compile`**; use when binding into the lifecycle.
- `dependency:analyze-dep-mgt` finds mismatches between resolved dependencies and `dependencyManagement`, not a used/unused classifier.
- `dependency:analyze-duplicate` checks for duplicate declarations, without proving a JAR is used.
- `dependency:analyze-report` generates a site report, suited when needing a project report artifact.

## 4. Complete Java 17 Example: Both Missing and Extra Dependencies

The sample project **intentionally has a suboptimal POM**, yet still compiles:

1. `commons-text:1.12.0`: declared and used.
2. `commons-lang3:3.14.0`: code **uses directly**, yet POM **does not declare**; Maven downloads it transitively.
3. `commons-collections4:4.4`: declared in POM, yet code **does not use it**.

The `commons-text:1.12.0 → commons-lang3:3.14.0` relationship is verified from that release's Maven Central POM. These are **fixed versions for the experiment**, not advice to deploy these exact versions to production instead of team-approved versions.

### 4.1. Directory Structure

~~~text
dependency-analysis-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

The machine needs JDK 17+ and Maven 3.x; the first run may need network access to download plugins/dependencies.

### 4.2. Initial `pom.xml` File with Warnings

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>dependency-analysis-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-text</artifactId>
            <version>1.12.0</version>
        </dependency>

        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-collections4</artifactId>
            <version>4.4</version>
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
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Intentional flaws:** missing direct dependency `commons-lang3` and extra direct dependency `commons-collections4`.

This POM compiles as long as `commons-text` still pulls in `commons-lang3`. However, relying on a transitive dependency like that is not a sound dependency contract: upgrading `commons-text` could drop `commons-lang3`, breaking the project even though `App.java` did not change.

### 4.3. File `src/main/java/org/example/App.java`

~~~java
package org.example;

import org.apache.commons.lang3.StringUtils;
import org.apache.commons.text.StringEscapeUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String escaped =
                StringEscapeUtils.escapeHtml4("<b>Hello & Java</b>");
        String upper = StringUtils.upperCase("maven");

        System.out.println("escaped=" + escaped);
        System.out.println("upper=" + upper);
    }
}
~~~

`StringEscapeUtils` belongs to `commons-text`. `StringUtils` belongs to `commons-lang3`. **No API from `commons-collections4` is referenced.** The Java code is valid for JDK 17 (and compatible with some older JDKs as well).

### 4.4. Building and Running the Program

In the directory containing `pom.xml`:

~~~bash
java -version
javac -version
mvn -version
mvn clean compile
~~~

To run `App` with Maven's resolved dependency classpath, invoke Maven Exec Plugin directly (pinned version; no POM edits needed):

~~~bash
mvn -q compile org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=org.example.App
~~~

**Exact program stdout** (ignoring Maven/plugin logs if any):

~~~text
escaped=&lt;b&gt;Hello &amp; Java&lt;/b&gt;
upper=MAVEN
~~~

Why not immediately run `java -cp target/classes org.example.App`? Because the Maven compiler puts **project code** in `target/classes`, whereas dependency JARs live in the Maven repository. `java -cp target/classes` does not add external JARs automatically. Maven Exec Plugin uses the project dependency classpath to run the main class.

Similarly, the JAR built by `mvn package` in this example is a standard **thin JAR**, neither embedding all dependencies nor declaring `Main-Class`. Do not assume `java -jar` works as if it were an executable fat JAR.

### 4.5. Inspecting the Dependency Tree

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

For the sample POM, the tree shows `commons-lang3:3.14.0` beneath `commons-text:1.12.0`, even though `App.java` imports classes from `commons-lang3` directly.

This is the **transitive dependency risk**: compilation currently passes thanks to another library's configuration, yet your module's source has a dependency not described in `pom.xml`.

### 4.6. Running the Analyzer and Reading Warnings

~~~bash
mvn dependency:analyze
~~~

Or:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:analyze
~~~

Expect two main warnings:

~~~text
[WARNING] Used undeclared dependencies found:
[WARNING]    org.apache.commons:commons-lang3:jar:3.14.0:compile

[WARNING] Unused declared dependencies found:
[WARNING]    org.apache.commons:commons-collections4:jar:4.4:compile
~~~

The lines above are a **representative sample of that output type**, not the complete log; artifact versions/names reflect the sample project. If a real project has dependencies loaded by profiles or different `dependencyManagement`, read actual versions from the resolved graph.

Interpretation: `commons-lang3` is **used undeclared** because `App`'s bytecode references `StringUtils`, yet the POM does not declare it directly. `commons-collections4` is **unused declared** because it is declared, yet no usage trace appears in the example code.

## 5. Fixing the POM: Add What Is Needed, Remove What Is Unused

In the original `pom.xml`, **replace the entire `<dependencies>...</dependencies>` block** with:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-text</artifactId>
        <version>1.12.0</version>
    </dependency>

    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

**Edit scope:** this fragment updates the complete POM from Section 4.2. Keep project metadata, compiler plugin, and dependency plugin unchanged. Steps taken:

1. Keep `commons-text` because code uses `StringEscapeUtils`.
2. Add `commons-lang3` as a **direct dependency** because code uses `StringUtils`.
3. Remove `commons-collections4` because the exercise has no source, test, or runtime configuration needing that library.
4. Keep the default `compile` scope for both dependencies called from main code.
5. No exclusion is needed to "hide" `commons-lang3`: it can still be a transitive dependency of `commons-text`, and Maven merges the graph to select the matching artifact. We are **explicitly declaring direct usage**, not mechanically putting a duplicate JAR onto the classpath.

Verify after editing:

~~~bash
mvn clean test-compile
mvn dependency:tree
mvn dependency:analyze
~~~

**Expected:** no more `Used undeclared` warning for `commons-lang3` or `Unused declared` warning for `commons-collections4`. Do not treat an exact log string like `No dependency problems found` as a fixed comparison target across all plugin versions; what matters is that the warning groups with those root causes are gone.

Re-run main:

~~~bash
mvn -q compile org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=org.example.App
~~~

Stdout **is unchanged**:

~~~text
escaped=&lt;b&gt;Hello &amp; Java&lt;/b&gt;
upper=MAVEN
~~~

Only this completes the workflow: verifying the POM **and** program behavior. In real systems, unit tests, integration tests, and application smoke tests are also needed to ensure the removed library was not a runtime provider.

## 6. Three Result Labels: What to Do in Code Review?

### 6.1. Used and Declared

This is the normal case where code references classes from a declared dependency. Keep it and verify scope and version. To get more detail on used dependencies:

~~~bash
mvn dependency:analyze -Dverbose=true
~~~

`verbose` can print dependencies the analyzer evaluates as used. The output is not a Java import list, but the analyzer's conclusion.

### 6.2. Used but Undeclared

Most cases are solved by **adding a direct dependency**. When handling:

- Identify which classes/packages the project directly uses.
- Use `dependency:tree` to trace which artifact contains the class and why it is present.
- Declare the dependency directly in **the module using it** with an appropriate scope.
- If the version is managed by a BOM/parent, refer to the managed version rather than writing a conflicting version.
- Re-run clean compile/test and analyzer.

**Avoid the wrong shortcut:** configuring `ignoredUsedUndeclaredDependencies` just to silence a warning for an API the project truly imports directly, or changing dependencies randomly so version warnings disappear.

### 6.3. Unused but Declared

Never treat this as a command to "delete immediately." The bytecode analyzer can miss:

- Classes loaded by string name via `Class.forName(...)` or framework reflection.
- Java `ServiceLoader` and providers from `META-INF/services`.
- JDBC drivers, logging backends, or transport providers selected via configuration.
- Annotations with `SOURCE` retention and compile-time tools.
- Constants inlined by the compiler, leaving no class reference in bytecode.
- Dynamically loaded test runners/engines, generated code, and runtime configurations.

Before removing, answer: why was the dependency declared? Do any configs/XML/properties/service descriptors require it? Does code run under a different deployment environment or CI path? Will removing the JAR break test startup, JDBC connections, logging, or plugin discovery?

If truly redundant, remove it in the POM and run a sufficiently thorough test suite. If **truly needed at runtime** yet invisible to the analyzer, keep the dependency and document a narrow exception (Section 8).

## 7. How Do `dependency:analyze` and `dependency:analyze-only` Differ?

According to Maven Dependency Plugin documentation:

| Goal | Automatically Runs to `test-compile`? | Usage |
| --- | --- | --- |
| `dependency:analyze` | **Yes**, the goal forks lifecycle beforehand | Run **standalone** via CLI |
| `dependency:analyze-only` | **No**, requires bytecode already built | Bind to `verify` in POM/CI |

To run analysis manually after editing the POM:

~~~bash
mvn dependency:analyze
~~~

If you run `mvn dependency:analyze-only` standalone right after `mvn clean` before compiling, data may be incomplete or the goal will have nothing to analyze. When integrating into a build, **bind `analyze-only` after compilation phases**, such as at `verify`.

### 7.1. Configuring the Plugin in `verify`

**Replace** the existing `maven-dependency-plugin` section inside `<build><plugins>` with the following fragment:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-dependency-plugin</artifactId>
    <version>3.11.0</version>

    <executions>
        <execution>
            <id>check-dependency-declarations</id>
            <phase>verify</phase>
            <goals>
                <goal>analyze-only</goal>
            </goals>
        </execution>
    </executions>

    <configuration>
        <failOnWarning>true</failOnWarning>
    </configuration>
</plugin>
~~~

This fragment is not a new `pom.xml`; avoid declaring **two plugins with the same `groupId:artifactId`** in one `<plugins>` list. It runs analysis when Maven reaches the `verify` phase, after compile/test-compile/package in the default lifecycle.

Run:

~~~bash
mvn clean verify
~~~

With the **corrected** POM from Section 5, the quality gate expects **zero dependency warnings**. If you restore the intentionally broken POM from Section 4.2, `failOnWarning=true` causes `verify` to fail when the analyzer detects warnings.

**Note:** `mvn test` does not reach `verify`, so this execution will not run. For CI to gate builds on analysis, the pipeline must invoke an appropriate phase such as `mvn clean verify`.

### 7.2. Failing on Warnings Without Editing the POM

To try strict mode directly:

~~~bash
mvn dependency:analyze -DfailOnWarning=true
~~~

`failOnWarning` defaults to `false`, so that parameter turns a warning into a goal failure. This is a **quality control policy**, not proof that the Maven compiler actually needs all JARs at runtime.

## 8. Runtime Dependencies and Intentional Exceptions

Maven Dependency Analyzer works at the **bytecode level** by default, so declared-but-unused false positives can happen. The goal is **keeping required libraries properly**, not hiding all warnings.

### 8.1. `ServiceLoader` or JDBC Driver Example

An application might use:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public final class DatabaseProbe {
    public static Connection open(String url,
                                  String user,
                                  String password)
            throws SQLException {
        return DriverManager.getConnection(url, user, password);
    }
}
~~~

This is an **illustrative fragment of a Java class** (not a standalone runnable program without a database). The code only references Java SQL APIs; the driver can be discovered dynamically via service discovery. If the app uses PostgreSQL, `org.postgresql:postgresql` may be needed at runtime even though the analyzer sees no code directly calling driver classes.

For real usage, declare the appropriate driver, usually with `runtime` scope if code does not import driver APIs. Example dependency:

~~~xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
    <scope>runtime</scope>
</dependency>
~~~

This is an **illustrative fragment**; the version shows POM structure only, while real projects choose approved versions. Running requires a real database URL, credentials, and server; the example does not assume a PostgreSQL server exists on your machine.

### 8.2. `usedDependencies`: Forcing the Analyzer to Count as Used

If a driver has been **verified as used at runtime** yet the analyzer flags it as unused:

~~~xml
<configuration>
    <usedDependencies>
        <usedDependency>org.postgresql:postgresql</usedDependency>
    </usedDependencies>
</configuration>
~~~

The snippet above sits inside **`maven-dependency-plugin` configuration**; it is not where application dependencies are declared. `usedDependencies` takes `groupId:artifactId` pairs. It **only instructs the analyzer how to classify**; it does not add the JAR to the classpath, set scope, or prove runtime correctness.

### 8.3. `ignoredUnusedDeclaredDependencies`: Ignoring a Specific Warning

Another option is suppressing only the unused-declared warning for the verified provider:

~~~xml
<configuration>
    <ignoredUnusedDeclaredDependencies>
        <ignoredUnusedDeclaredDependency>org.postgresql:postgresql</ignoredUnusedDeclaredDependency>
    </ignoredUnusedDeclaredDependencies>
</configuration>
~~~

These `<configuration>` fragments are **two separate options**; do not paste two duplicate configuration blocks in the same plugin. If combining multiple parameters, merge them into one configuration.

### 8.4. Parameters to Use With Care

| Parameter | Effect | Risk If Overused |
| --- | --- | --- |
| `usedDependencies` | Forces `G:A` to count as used | Masks genuinely unused dependencies |
| `ignoredUnusedDeclaredDependencies` | Ignores unused-declared for specified artifacts | Leaves dead JARs around forever unchecked |
| `ignoredUsedUndeclaredDependencies` | Ignores specific used-undeclared warnings | Can perpetuate undeclared direct dependencies |
| `ignoredNonTestScopedDependencies` | Ignores warnings for non-test-scoped dependencies used only in tests | Keeps dependencies at broader scope than needed |
| `ignoredDependencies` | Ignores multiple warning types for matching artifacts/filters | Masks several different error classes at once |
| `ignoreUnusedRuntime` | Ignores unused warnings for `runtime` scope | Misses genuinely unneeded runtime dependencies |
| `ignoreNonCompile` | Ignores unused warnings for `runtime`/`provided`/`test`/`system` | Very broad; weakens analyzer signal |
| `failOnWarning` | Fails build on warnings | Should be enabled after classifying false positives |
| `verbose` | Prints extra details on used dependencies | Diagnostic aid only |

The plugin's ignore filter syntax supports `groupId:artifactId:type:version` with optional wildcards; ignoring a single exact artifact is clearer and safer than ignoring every JAR in a group. If a library is used only via reflection/SPI or a `SOURCE` annotation, add a comment explaining why right next to the exception configuration and add tests to guard against regressions.

## 9. Test-Only Usage Warnings and Scope Management

Modern plugin versions can detect **non-test-scoped dependencies appearing only in test bytecode**. For instance, if only test code uses JUnit/AssertJ, setting `test` scope is appropriate:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

This is an example fragment; actually running JUnit 5 requires test sources and compatible Surefire/JUnit engines. It is not used in the runnable project in Section 4 so it does not change the main lesson's warning output.

For a `compile` dependency used solely in unit tests, change its scope to `test` **when accurate to its nature**. If an API is used in both main and test code, keep a scope serving main code. For container-supplied APIs, consider `provided`. For implementations loaded dynamically at runtime via `ServiceLoader`, consider `runtime`.

**Do not change scopes just to appease the tool while ignoring runtime reality.** Scope changes phase classpaths and packaging; always re-run integration/smoke tests.

## 10. Supporting Commands for Investigating the Dependency Graph

### 10.1. `tree` to Determine Why a JAR Is Present

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

The right question: which dependency does `commons-lang3` come from, and which version was selected? When there are version conflicts, exclusions, or `dependencyManagement`, `tree` helps trace the path. It **does not** conclude whether an artifact can be deleted.

### 10.2. Analyzing `dependencyManagement`

~~~bash
mvn dependency:analyze-dep-mgt
~~~

This goal checks for mismatches between resolved dependencies and managed versions; it differs from `dependency:analyze`, which inspects bytecode.

### 10.3. Finding Duplicate Declarations

~~~bash
mvn dependency:analyze-duplicate
~~~

This goal finds duplicates in `<dependencies>` / `<dependencyManagement>`. Duplicate declarations are not the same as "unused declared"; distinguish symptoms before editing.

### 10.4. Multi-Module Projects

In a multi-module reactor, conclusions must be drawn **for the module whose bytecode is being analyzed**. Module `core` might use `commons-lang3` while module `web` does not; do not copy direct dependencies into every module just because they share a parent.

- A parent with `packaging=pom` normally has no bytecode, so the analyzer may skip it (the plugin maintains an ignored-packagings list).
- `<dependencyManagement>` in the parent **does not make every module use the artifact**.
- When building at the root, ensure modules have finished compiling sources/tests before analysis.
- Use `-pl` / `-am` when needing to build the exact module and modules it depends on.
- Do not fix a warning in one module by adding a dependency to another module and relying on the IDE's reactor classpath.

## 11. When the Analyzer Misses Usage: Look at Both Source and Runtime

### 11.1. Reflection

~~~java
Class<?> pluginType =
        Class.forName("org.example.plugins.FormatProvider");
Object provider = pluginType.getDeclaredConstructor().newInstance();
~~~

This is only a fragment, not a complete program; that class must exist at runtime. Bytecode stores a **string class name**, not necessarily a static type reference to the implementation's JAR. Thus the analyzer may treat the provider JAR as unused even though runtime needs it.

### 11.2. `ServiceLoader` and Config Metadata

`ServiceLoader` reads service provider metadata; many frameworks also discover plugins/implementations through annotations, config names, or scanning. Usage sites may live in `META-INF/services` or XML/property files rather than static Java class calls in main source. Combine checking resources, config, and deployment—not just Java `import` lines.

### 11.3. Annotation Retention and Compile-Time Constants

Annotations with `RetentionPolicy.SOURCE` are stripped from bytecode; bytecode analysis plugins may not see them even when source uses them. Similarly, the Java compiler can inline `public static final` compile-time constants, erasing reference traces to the constant-providing library.

For annotation processors, kapt, or generated code, ensure source-generation/compile phases have completed. `dependency:analyze` does not mean every special build branch ran if you have not activated the relevant profile/plugin.

### 11.4. Not a Security or License Scanner

`dependency:analyze` **does not** detect CVEs, license conflicts, dependency staleness, or every runtime classloader issue. Those require separate tools and tests. "No dependency problems found" in the analyzer does not guarantee libraries are secure or builds are reproducible.

## 12. Proper Team Workflow for Resolving Warnings

1. **Standardize the environment:** use the same Maven/JDK versions and profiles as CI; verify `mvn -version`.
2. **Clean build:** run `mvn clean test-compile` or invoke `dependency:analyze` directly; make sure generated sources/tests have been built.
3. **Collect warnings per module:** separate used-undeclared, unused-declared, and test-scope warnings.
4. **For Used undeclared:** identify source classes, find the artifact via `tree`, and declare a direct dependency with proper scope/version.
5. **For Unused declared:** check source, reflection, SPI, config, annotations, and runtime usage; delete only after verification.
6. **Verify versions:** BOMs, `dependencyManagement`, and nearest-wins may decide the effective version.
7. **Run tests after edits:** unit tests, integration tests, and smoke tests for runtime/dynamic-loading paths.
8. **Re-run analyzer:** confirm targeted warnings vanished without introducing classpath regressions.
9. **Enable the quality gate:** bind `analyze-only` at `verify` with `failOnWarning=true` once the baseline is clean.
10. **Document exceptions:** ignore only genuinely needed artifacts, explaining why the analyzer cannot detect usage.

If a long-lived project has dozens of warnings, split into two phases: initially collect/report **without failing CI**, then enable the strict gate once cleaned up. Do not turn on blocking too early and slap blanket wildcard ignores everywhere just to make the dashboard green.

## 13. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Compiles cleanly, reports Used undeclared | API used from a transitive dependency | Declare the dependency directly in the module |
| `commons-lang3` in tree yet absent from POM | Pulled in through `commons-text` | Add direct declaration when source imports the API |
| Reports Unused declared for JDBC driver | Driver used via SPI/reflection | Verify runtime; keep and add narrow ignore if needed |
| Reports Unused declared for annotation | `SOURCE` retention invisible in bytecode | Check processor, source, and document exception |
| Warnings yet `BUILD SUCCESS` | `failOnWarning=false` by default | Enable strict mode once false positives are handled |
| Standalone `analyze-only` gives empty/odd results | Not compiled yet or stale output | Bind to `verify` or run `test-compile` first |
| Slow build when binding `analyze` | Goal forks lifecycle to `test-compile` | Use `analyze-only` in lifecycle bindings |
| Deleted unused dependency, hit runtime `ClassNotFoundException` | Implementation loaded dynamically | Revert, add runtime tests and targeted exception |
| `java -cp target/classes` cannot find Commons classes | Missing external JARs on runtime classpath | Run via Maven Exec goal or supply full classpath |
| POM has `dependencyManagement`, yet Used undeclared | Management does not declare a dependency | Add dependency to `<dependencies>` |
| CI and IDE produce different warnings | Different profiles/bytecode/source roots/classpaths | Verify Maven from a clean checkout |
| Changed scope, yet tests/runtime break | Chose scope to silence warning instead of true usage | Identify compile/test/runtime needs and run tests |
| Multi-module produces differing conclusions | Each module has its own source and POM | Analyze per module; do not copy declarations blindly |
| Tree shows different version from expected | BOM, mediation, or exclusions | Inspect resolved tree / effective POM |
| Upstream version update causes missing dependency | Relying on a transitive API | Declare direct dependency whenever source uses it |
| QA fails even though code compiles cleanly | `failOnWarning` enabled with remaining warnings | Investigate, fix declarations, or add narrow exceptions |
| Broad wildcard ignores turn everything green | Silences real analysis signals | Narrow ignores and document rationale |
| `mvn test` does not run dependency gate | Gate bound at `verify` | Run `mvn clean verify` |

### 13.1. Debugging Hints

~~~bash
mvn -version
mvn clean test-compile
mvn dependency:tree
mvn dependency:analyze -Dverbose=true
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

When deeper tracing is needed:

~~~bash
mvn -X dependency:analyze
~~~

`-X` prints extensive logs and may expose sensitive configuration; review before sharing full output publicly.

## 14. Knowledge Self-Check

**1.** `App.java` uses `StringUtils` from `commons-lang3`. The POM declares only `commons-text`, yet compilation succeeds. What is wrong?  
**Answer:** There is a `Used undeclared` dependency: code directly uses an undeclared artifact's API even though it resolved transitively.

**2.** `dependency:tree` shows a JAR. Does that prove source code uses the JAR?  
**Answer:** No. `tree` describes the resolved graph; it does not analyze bytecode usage.

**3.** The plugin flags a JDBC driver as unused. Can it be deleted immediately?  
**Answer:** No. The driver may be discovered via SPI; test runtime first.

**4.** Why can `dependency:analyze` run on a project that does not yet have `target/classes`?  
**Answer:** That goal automatically runs the lifecycle up to `test-compile` before analyzing.

**5.** When binding analysis to the `verify` phase, which goal should be used?  
**Answer:** `analyze-only`, to avoid forking `test-compile` again.

**6.** How do you make CI fail when warnings occur?  
**Answer:** Set `failOnWarning=true` in the Maven Dependency Plugin configuration or pass the corresponding parameter.

**7.** A BOM already manages `commons-lang3`'s version. Does a module using `StringUtils` still need `<dependency>`?  
**Answer:** Yes. A BOM manages versions; it does not directly add the JAR to a module.

**8.** Why might a `RetentionPolicy.SOURCE` annotation be flagged as unused?  
**Answer:** It does not exist in the class bytecode scanned by the analyzer.

**9.** Does `usedDependencies` automatically add a JDBC driver to the classpath?  
**Answer:** No. It only adjusts the analyzer's classification; runtime dependencies must still be actually declared.

**10.** Once `dependency:analyze` has zero warnings, is production guaranteed to run cleanly?  
**Answer:** No. You still need tests, SPI/reflection/config checks, packaging verification, and runtime deployment verification.

## 15. Hands-On Completion Checklist

- [ ] JDK 17+ and Maven work properly; verified `mvn -version`.
- [ ] Initial POM has `commons-text:1.12.0` and `commons-collections4:4.4`, without direct `commons-lang3`.
- [ ] `App.java` imports `StringEscapeUtils` and `StringUtils`, without importing `collections4`.
- [ ] `mvn clean compile` succeeds; running Exec Maven Plugin prints `escaped=...` and `upper=MAVEN`.
- [ ] `mvn dependency:tree` shows `commons-lang3:3.14.0` arriving via `commons-text`.
- [ ] `mvn dependency:analyze` detects both `Used undeclared` and `Unused declared`.
- [ ] Fixed POM: added `commons-lang3` directly, removed unused `commons-collections4`.
- [ ] Re-ran analyzer and application; output matches and target warnings are gone.
- [ ] Understand how `dependency:analyze` differs from `dependency:analyze-only` and `dependency:tree`.
- [ ] If CI gate enabled, `verify` runs `analyze-only` with `failOnWarning=true`.
- [ ] Do not remove dynamically loaded dependencies based solely on bytecode; have integration tests and narrow ignores if needed.

## 16. References

1. [Apache Maven Dependency Plugin 3.11.0 — dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html)
2. [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
3. [Apache Maven Dependency Plugin — Excluding Dependencies from Analysis](https://maven.apache.org/plugins/maven-dependency-plugin/examples/exclude-dependencies-from-dependency-analysis.html)
4. [Apache Maven Dependency Plugin — Fail the Build on Warnings](https://maven.apache.org/plugins/maven-dependency-plugin/examples/failing-the-build-on-dependency-analysis-warnings.html)
5. [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
6. [Maven Central — commons-text 1.12.0 POM](https://central.sonatype.com/artifact/org.apache.commons/commons-text/1.12.0)
7. [Maven Central — commons-collections4 4.4](https://central.sonatype.com/artifact/org.apache.commons/commons-collections4/4.4)
8. [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)

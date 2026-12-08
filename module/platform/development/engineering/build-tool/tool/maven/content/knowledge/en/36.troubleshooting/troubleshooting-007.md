# Compilation Failures Due to Missing Libraries or JDK Configuration in Maven

## 1. Diagnostic Goal and Scope

A Maven command like `mvn clean compile` can fail with very different messages:

- `package org.apache.commons.lang3 does not exist`;
- `cannot find symbol: class StringUtils`;
- `Could not resolve dependencies for project ...`;
- `invalid target release: 17` or `release version 17 not supported`;
- `records are not supported in -source 11`;
- `No compiler is provided in this environment`;
- errors occurring at `testCompile` due to missing JUnit/Mockito or wrong test dependency scope.

These messages **do not share a single cause**. An error may come from Maven failing to download an artifact, a class absent from the **compile classpath**, an insufficiently recent JDK running Maven, incompatible Java source/release settings, an inactive annotation processor, or an IDE/CI using a different Maven profile.

The goal of this lesson is to know how to **read the exact failing stage, gather evidence, fix the minimal cause, and re-verify**. The exercise includes a real compilable and runnable Java 17 + Maven 3.x + Commons Lang + JUnit Jupiter 5 project. Broken scenarios are simulated separately rather than turning a broken POM into the main setup.

Short workflow:

1. Identify whether Maven stopped at **dependency/plugin resolution**, `compile`, `testCompile`, `test`, or `package`.
2. Check the actual Maven/JDK via `mvn -version`, not just `java -version`.
3. Read the **first meaningful error line** in compiler or resolver logs.
4. Inspect effective POM, dependency tree, scopes, and active profiles.
5. Verify Java sources sit in the right module/source root and import the right packages.
6. Fix the dependency or compiler/JDK configuration instead of wiping caches or adding arbitrary flags.
7. Run `clean verify` with the same toolchain across IDE, terminal, and CI to prove the fix.

**No `mvn clean` command automatically cures compilation errors.** `clean` only clears build outputs; it does not install a JDK, add an undeclared dependency, or repair a POM.

## 2. Classifying Errors by When Maven Fails

| Log symptom | Stage | Priority cause group |
| --- | --- | --- |
| `Non-resolvable parent POM` | Model/effective POM building | Parent missing or wrong repository/settings |
| `Could not resolve dependencies` | Project classpath resolution | GAV/version/repository/mirror/offline/permissions |
| `Plugin ... could not be resolved` | Build plugin resolution | Plugin GAV, pluginRepositories, mirror, network |
| `package ... does not exist` | `compiler:compile` or `testCompile` | Missing library on exact classpath, wrong import/source |
| `cannot find symbol` | Java compiler | Wrong class/method/import, API version, generated source |
| `release version 17 not supported` | Java compiler | Used `javac` JDK is older than requested release |
| `invalid target release: 17` | Java compiler | Compiler/JDK/target config does not support 17 |
| `records are not supported in -source 11` | Java compiler | Source/release 11 while code uses newer features |
| `No compiler is provided` | Compiler invocation | Running on a Java environment missing the JDK compiler |
| JUnit import error at `testCompile` | Compiling test sources | Missing JUnit test dependency or wrong test source root |
| `NoClassDefFoundError` at execution | Test/runtime | Missing runtime classpath or binary conflict; **not necessarily a compile error** |
| `UnsupportedClassVersionError` at execution | JVM class loading | Bytecode newer than runtime JVM |

Maven may print many `[ERROR]` lines in a row. The **root cause** is usually in the first message naming a specific artifact/phase/class. The final `BUILD FAILURE` line is only a summary and is insufficient to fix the bug.

### 2.1. Separate Maven resolver errors from Java compiler errors

Example 1 — Maven failed to download the JAR:

```text
Could not resolve dependencies for project ...
Could not find artifact org.example:missing-lib:jar:1.0.0
```

This is an **artifact resolution** error. The Java compiler never received a complete classpath to do its job. Check GAV, repository, and permissions; editing Java imports alone will not help.

Example 2 — Maven ran the compiler, yet Java cannot see the class:

```text
[ERROR] package org.apache.commons.lang3 does not exist
[ERROR] cannot find symbol
[ERROR]   symbol: variable StringUtils
```

This is a **Java compilation** error. Check the dependency declaration in the right module, scope, exclusions, classpath, and imports; do not assume Maven Central is down.

Example 3 — JDK does not support the release:

```text
[ERROR] error: release version 17 not supported
```

This signals **the compiler/JDK does not support the target**. Adding Commons Lang will not fix it.

These snippets are **illustrative message formats**, not guaranteed verbatim stdout across every Maven/Compiler Plugin/JDK version.

## 3. Minimal Evidence Before Editing the POM

From the **exact directory containing `pom.xml`**, run:

```bash
java -version
javac -version
mvn -version
mvn -B -ntp clean compile
```

Observe separately:

- `java -version`: `java` executable found by the shell.
- `javac -version`: compiler executable found by the shell.
- **`mvn -version`**: Maven version, Java version, and Java home of the JVM **running Maven**.
- `mvn clean compile`: actual failing phase and plugin; preserve the early log lines containing `Caused by`/compiler diagnostics.

If the project provides Maven Wrapper (`mvnw`, `mvnw.cmd`), prefer:

```bash
./mvnw -version
./mvnw -B -ntp clean compile
```

Windows PowerShell:

```powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean compile
```

Wrapper pins the **Maven distribution**, yet **does not automatically install JDK 17**, nor guarantee the IDE uses the same JDK, `settings.xml`, and profiles.

### 3.1. Do not infer from the IDE Project SDK

An IDE can configure four separate JDKs: project SDK, importer JDK, Maven Runner JDK, and native JUnit/application runner JDK. An editor syntax-highlighting Java 17 code successfully **does not prove** the Maven Runner uses a recent enough `javac`.

When Maven fails yet the IDE builds the project, invoke the **exact same Maven goal** from the IDE Maven tool window and terminal, then compare `mvn -version`, settings/profiles, and effective POMs.

## 4. Understanding Compile Classpath and Test Classpath

Maven classifies dependencies by scope. This controls whether classes are visible to the Java compiler in **main sources** and **test sources**.

| Scope | `src/main/java` compile | `src/test/java` compile | Application runtime |
| --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes |
| `provided` | Yes | Yes | Not by default; container/JDK must supply |
| `runtime` | Not on main compile | Available on test classpath | Yes |
| `test` | **No** | Yes | Not in default production runtime |
| `system` | Yes via file path | Yes | Via local file path; discouraged |
| `import` | Not a project classpath scope | No | BOMs in `dependencyManagement` only |

A very common mistake:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <scope>test</scope>
</dependency>
```

If `src/main/java` imports `org.apache.commons.lang3.StringUtils`, this configuration is **wrong**, because `test` scope serves only the test classpath. Fix it by removing `<scope>test</scope>` or setting `<scope>compile</scope>` when main code actually needs the library.

**Do not put a dependency directly used in `src/main/java` into test scope just to satisfy an IDE.** Choose scope based on where the class is used.

### 4.1. Dependency management does not put JARs on the classpath

Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This block **manages version/scope metadata only**. It does not add Commons Lang to the dependency graph unless a dependency is declared or pulled transitively. To use `StringUtils` directly, you need:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

The abbreviated snippet above is only valid when the version is managed via `dependencyManagement`/BOM. For standalone POMs without management, declare `<version>3.14.0</version>`.

## 5. Complete Java 17 Sample Project

First, build a **working** project, then use it to understand errors from missing libraries or JDK mismatches.

Layout:

```text
maven-compile-diagnosis/
├── pom.xml
└── src/
    ├── main/java/dev/diagnose/
    │   ├── Purchase.java
    │   ├── LabelService.java
    │   └── App.java
    └── test/java/dev/diagnose/
        └── LabelServiceTest.java
```

Prerequisites:

- **JDK 17+** with `javac`; examples authored for JDK 17.
- **Maven 3.9.x** or Maven 3 compatible with the pinned plugins.
- Access to a Maven repository/mirror to download Commons Lang, JUnit, and build plugins (or a populated local cache).
- Commands executed at the project root; no extra modules or hidden source files.

### 5.1. Complete POM

File `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.diagnose</groupId>
    <artifactId>maven-compile-diagnosis</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation:

1. `maven.compiler.release=17` tells the Compiler Plugin to compile targeting Java SE release 17: language syntax, classfile target, and permitted Java APIs.
2. `commons-lang3` is used in **main source**, so it has the default compile scope.
3. `junit-jupiter` is used only in **test source**, has test scope, and does not belong in the app's production runtime.
4. Surefire 3.2.5 discovers JUnit Jupiter 5 tests in the sample project.
5. `failIfNoTests=true` catches cases where test naming/config leaves zero tests executed.
6. Plugin versions are pinned so IDE/CI do not silently resolve different plugin releases.
7. No `<repositories>` needed if Maven Central/mirror suffices; never add unknown repo URLs to “fix” errors before diagnosing.

These versions serve for reproducible examples, **not as a claim of being the latest** or satisfying every security policy.

## 6. `Purchase.java`: Java 17 Record

File `src/main/java/dev/diagnose/Purchase.java`:

```java
package dev.diagnose;

public record Purchase(String sku, long cents) {

    public Purchase {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (cents < 0) {
            throw new IllegalArgumentException("negative cents");
        }
    }
}
```

This is a **Java record**, using a feature finalized in Java 16. `maven.compiler.release=17` allows the compiler to process record syntax.

When forcing the compiler down to Java 11 in a separate experiment, it must report an error because records do not belong to Java 11. This cleanly separates **language/JDK errors** from **missing Commons Lang dependency errors**.

`Purchase` is a data carrier with two components (`String sku`, `long cents`) and a compact canonical constructor with validation. Other classes can invoke the generated accessors `sku()` and `cents()`.

## 7. `LabelService.java`: Code Actually Using an External Library

File `src/main/java/dev/diagnose/LabelService.java`:

```java
package dev.diagnose;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class LabelService {
    private LabelService() {
    }

    public static String label(Purchase purchase) {
        String sku = StringUtils.upperCase(
                StringUtils.trimToEmpty(purchase.sku()),
                Locale.ROOT);
        return "SKU " + sku + " = "
                + purchase.cents() + " cents";
    }
}
```

`StringUtils.trimToEmpty` and `StringUtils.upperCase(String,Locale)` are **Apache Commons Lang** APIs, not part of the JDK. If Commons Lang is absent from the **compile classpath**, the compiler cannot resolve the import:

```text
package org.apache.commons.lang3 does not exist
```

Conversely, `Locale` resides in `java.util` inside the JDK. **Do not declare a Maven dependency for `java.util.Locale`**.

Maven's `compile` command compiles the Java code, including `Purchase` and `LabelService`; Maven constructs the project classpath from the POM's dependencies.

## 8. `App.java` and Expected Output

File `src/main/java/dev/diagnose/App.java`:

```java
package dev.diagnose;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        Purchase purchase = new Purchase("  tea  ", 2500);
        System.out.println(
                "MAVEN OK | " + LabelService.label(purchase));
    }
}
```

With Commons Lang on the runtime classpath, stdout **of the Java application alone**:

```text
MAVEN OK | SKU TEA = 2500 cents
```

`App` does not need JUnit. It only needs the project's compiled classes and Commons Lang at runtime. If launched via `java -cp target/classes ...` without adding Commons Lang to the classpath, Java throws `NoClassDefFoundError` **at runtime** even though Maven compile succeeded.

### 8.1. Running with the right classpath via Maven Exec Plugin

After `mvn clean verify`, you can run the pinned goal without editing the POM:

```bash
mvn -B org.codehaus.mojo:exec-maven-plugin:3.3.0:java \
  -Dexec.mainClass=dev.diagnose.App \
  -Dexec.classpathScope=runtime
```

In PowerShell, use a single easy-to-copy line:

```powershell
mvn -B org.codehaus.mojo:exec-maven-plugin:3.3.0:java -Dexec.mainClass=dev.diagnose.App -Dexec.classpathScope=runtime
```

Exec Maven Plugin uses the Maven-resolved project runtime classpath, which includes Commons Lang. The console will show Maven `[INFO]` lines; the `MAVEN OK | ...` line is what the program prints to stdout. If the goal needs to download the plugin on first run, Maven still needs a working repository/mirror.

To run via plain `java`, include both `target/classes` and the exact path to the Commons Lang JAR on the classpath (`:` separator on Linux/macOS, `;` on Windows); do not assume Maven's main JAR is a fat JAR.

## 9. JUnit Jupiter 5: Verifying the Program and Test Scope

File `src/test/java/dev/diagnose/LabelServiceTest.java`:

```java
package dev.diagnose;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class LabelServiceTest {

    @Test
    void formatsSku() {
        assertEquals("SKU TEA = 2500 cents",
                LabelService.label(new Purchase("  tea  ", 2500)));
    }

    @Test
    void acceptsZeroCents() {
        assertEquals("SKU BOOK = 0 cents",
                LabelService.label(new Purchase("book", 0)));
    }

    @Test
    void rejectsBlankSku() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new Purchase(" ", 100));
        assertEquals("sku required", error.getMessage());
    }

    @Test
    void rejectsNegativeCents() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new Purchase("tea", -1));
        assertEquals("negative cents", error.getMessage());
    }
}
```

These are **4 test methods**, expecting `Tests run: 4`, failures 0, errors 0, skipped 0. `assertThrows` uses the JUnit test dependency in `src/test/java`; it must not be added to production code's compile dependencies.

Full run command:

```bash
mvn -B -ntp clean verify
```

Expected files:

```text
target/classes/dev/diagnose/Purchase.class
target/classes/dev/diagnose/LabelService.class
target/classes/dev/diagnose/App.class
target/test-classes/dev/diagnose/LabelServiceTest.class
target/surefire-reports/TEST-dev.diagnose.LabelServiceTest.xml
target/maven-compile-diagnosis-1.0.0.jar
```

These are **expected paths** for the sample project, not confirmation of an executed build on a specific machine. `target` may contain additional metadata/plugin output files.

## 10. Ordered Run and Diagnostic Guide

In the project root:

```bash
mvn -version
mvn -B -ntp clean compile
mvn -B -ntp test
mvn -B -ntp verify
```

Meaning:

- `clean compile`: tests main sources and compile classpath first.
- `test`: compiles test sources (`testCompile`) and runs tests via Surefire.
- `verify`: runs the lifecycle through verify, including package under default configuration.
- `mvn -version`: confirms actual Maven/JDK, especially when JDK differs between IDE and terminal.

If main compile fails, **do not jump to debugging JUnit**: the phase never reached `testCompile`. If `compile` passes yet `testCompile` fails on `org.junit.jupiter.api`, focus on test dependencies/scope.

If unsure which Maven POM is running, check the current directory or specify explicitly:

```bash
mvn -B -f /path/to/project/pom.xml clean compile
```

`/path/to/project/pom.xml` is an illustrative path; substitute your real path rather than copying literally. A multi-module build may fail in only one specific module — inspect the Maven Reactor Summary and `[ERROR]` lines with module names.

## 11. Failure Case A: Commons Lang Dependency Not Declared

Suppose the POM was edited by mistake, **omitting** this dependency:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

When running:

```bash
mvn -B -ntp clean compile
```

The Java compiler may report messages such as:

```text
[ERROR] package org.apache.commons.lang3 does not exist
[ERROR] cannot find symbol
[ERROR]   symbol: variable StringUtils
```

**Diagnosis:** `LabelService.java` imports a class outside the JDK; the POM has not placed the artifact on the compile classpath. Maven does not guess dependencies from package names.

**Fix:** restore the Commons Lang dependency inside `<dependencies>` of the right module, with compile scope (or omit scope), using an approved POM/BOM version. Rerun `mvn clean compile`, then `mvn verify`.

Do not copy JARs into `src/main/java`, do not use an absolute `systemPath`, and do not silence compiler warnings to hide errors.

### 11.1. Dependency present but wrong scope

Another broken POM:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <scope>runtime</scope>
</dependency>
```

`runtime` is **not on the main compile classpath**, even though the library is available at runtime. Because `LabelService` imports `StringUtils` at compile time, compile scope is required.

If a dependency is only used via reflection/runtime lookup without direct source imports, `runtime` can make sense; choose scope based on how the code actually uses the artifact rather than applying one scope blindly everywhere.

### 11.2. `test` scope for production code is also wrong

```xml
<scope>test</scope>
```

places the dependency on test compilation/execution classpaths, **not main compile**. Thus you may see Commons Lang on the `testCompile` classpath while `compile` still fails; there is no contradiction.

## 12. Failure Case B: Dependency Has Wrong GAV/Version or Fails to Download

If the POM declares non-existent coordinates:

```xml
<dependency>
    <groupId>org.example.invalid</groupId>
    <artifactId>not-existing-library</artifactId>
    <version>9.9.9</version>
</dependency>
```

Maven fails during **dependency resolution** before the Java compiler runs. This snippet is for **simulating errors in a separate practice copy**; do not add it to the working POM.

Investigate:

1. Are `groupId`, `artifactId`, `version`, `type`, and `classifier` right for the real artifact?
2. Does the real artifact exist in the configured repository?
3. Which mirror/proxy/repository is Maven using from `settings.xml`?
4. Does the repository require credentials or access permissions?
5. Was the build invoked with `-o` (offline) before the artifact was cached?
6. Did Maven cache a failed resolution and refuse to retry until the update interval?
7. Is the artifact a release or SNAPSHOT; is the remote repository policy enabled for it?
8. Can the dependency's own parent POM/BOM resolve?

**`mvn clean` will not make a remote artifact exist.** Nor should you wipe all of `~/.m2` over wrong coordinates. Fix the GAV/repository first, then apply a controlled policy refresh if the error is only a cached failed resolution.

### 12.1. Difference between plugin errors and project dependency errors

Error example:

```text
Plugin org.apache.maven.plugins:maven-compiler-plugin:...
could not be resolved
```

This is a **Maven plugin** download failure, not a missing Commons Lang `<dependency>`. Plugins are declared inside `<build><plugins>` and use plugin repositories per settings/POM. Putting Compiler Plugin inside `<dependencies>` is **wrong in the model**.

Distinguish clearly:

- `<dependencies>`: Java project classpath.
- `<build><plugins>`: Maven lifecycle goals, such as compile/test/package.
- `<repositories>`: where project dependencies are fetched.
- `<pluginRepositories>`: where Maven plugins are fetched.
- `settings.xml` mirrors/servers/proxies can affect both depending on configuration.

## 13. Use `dependency:tree` to Inspect the Actual Classpath

Command with pinned plugin version:

```bash
mvn -B -ntp \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

In PowerShell on one line:

```powershell
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Expected abbreviated output:

```text
dev.diagnose:maven-compile-diagnosis:jar:1.0.0
+- org.apache.commons:commons-lang3:jar:3.14.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
   ... JUnit transitive test artifacts ...
```

This is a **summary diagram**, not verbatim stdout. Observe the scope and actual resolved version. For JUnit, the plugin also lists multiple transitive artifacts.

To filter for Commons Lang:

```bash
mvn -B -ntp \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree \
  -Dincludes=org.apache.commons:commons-lang3
```

If a dependency is omitted/overridden, inspect the full tree and effective POM, especially parent/BOMs and active profiles. Maven applies **nearest-wins** dependency mediation for transitive conflicts per its rules; equal depths can depend on declaration order. Versions in an imported BOM/`dependencyManagement` can govern resolved project dependencies.

**Do not declare a dependency in module A and assume module B automatically gets it.** In a Reactor, modules maintain separate POMs and dependency graphs; parent management only applies when children properly inherit that POM.

### 13.1. Direct vs. transitive dependencies

If project source **directly** imports a class from artifact C yet C is only pulled in via artifact B, the build is relying on luck via a transitive dependency. When B changes its dependency graph, C vanishes and compilation suddenly breaks. Maven recommends declaring libraries your source directly uses as **direct dependencies** to reduce risk.

### 13.2. Exclusions, optional, and dependency management

A dependency can disappear from the classpath because:

- `<exclusions>` stripped a transitive artifact.
- Upstream marked `<optional>true</optional>`.
- `<dependencyManagement>` selected a different version.
- A parent/BOM enforces a version or scope policy.
- Profile A adds the dependency while profile B does not.
- The project assigned `runtime` or `test` scope instead of main compile.

Do not “fix” these by adding multiple versions of the same JAR to the POM; determine **why the effective graph lacks the needed artifact**.

## 14. Use Help Plugin to View Effective POM and Active Profiles

Commands:

```bash
mvn -B org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn -B org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
```

For multi-profile projects:

```bash
mvn -B -Pdev \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

`-Pdev` is only illustrative when the project **actually defines** a profile named `dev`; the sample project in section 5 has no such profile, so you do not need to pass it.

`effective-pom` shows the model after inheritance, profile activation, and plugin/dependency management. `active-profiles` shows which profiles Maven activated during that invocation.

Check further:

- Are multiple `maven-compiler-plugin` declarations/executions setting conflicting release configurations?
- What are compiler `release`, `source`, `target` after profiles/inheritance?
- Is Commons Lang in `<dependencies>` of the exact module, or only inside `<dependencyManagement>`?
- Is a repository profile enabled in the IDE but disabled in CI?
- Has the parent/BOM version used by the build been deployed?

`help:effective-pom` **does not replace `dependency:tree`**: one shows the effective project model, the other shows the resolved dependency graph.

## 15. JDK Configuration: Three Things You Must Not Confuse

### 15.1. JVM running Maven

`mvn -version` prints the Java version and Java home of the JVM running Maven. Maven can use a `JAVA_HOME` different from the `java` executable found on PATH. Hence `java -version` printing 17 **does not guarantee** Maven is running on JDK 17.

On Unix:

```bash
echo "$JAVA_HOME"
java -version
javac -version
mvn -version
```

PowerShell:

```powershell
$env:JAVA_HOME
java -version
javac -version
mvn -version
```

Do not arbitrarily edit system-wide `JAVA_HOME` on shared machines. Configure the right JDK for your shell/IDE/CI job per policy.

### 15.2. Actual compiler JDK

Without Toolchains or a forked compiler configured, Maven Compiler Plugin typically uses the compiler from the JVM running Maven. However, with Toolchains, `jdkToolchain`, `fork`, `executable`, or an IDE's built-in compiler, the JDK chosen to compile **can differ**.

Therefore, on large projects inspect compiler plugin logs and Toolchains configuration rather than inferring solely from `mvn -version`.

### 15.3. JVM running the application and tests

Java 17 bytecode will not run on JVM 11; class-loading errors can appear even after a clean JDK 17 build. Surefire can fork a JVM or use another Toolchain; an IDE's native JUnit runner can pick its own JRE.

**`UnsupportedClassVersionError` is a runtime/class-loading mismatch**; do not confuse it with compile-time `package ... does not exist`.

## 16. `maven.compiler.release`, `source`, and `target`

In the sample POM:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

For `javac` on JDK 9+, `--release 17` enforces Java 17 rules: language syntax, bytecode target, and **permitted Java SE APIs of that release**. This is better than setting only `source`/`target` when targeting compatibility with a specific Java version.

Two older properties:

```xml
<maven.compiler.source>17</maven.compiler.source>
<maven.compiler.target>17</maven.compiler.target>
```

control language level and bytecode target, yet **do not prevent** code from accidentally calling Java library APIs introduced in newer JDKs if compiling on a newer JDK. With Maven Compiler Plugin 3.13.0 in the example, prefer `maven.compiler.release`.

### 16.1. JDK too old for `--release`

If Maven uses a JDK 11 `javac` while config requests release 17, the compiler cannot emit Java 17 as requested. You may see:

```text
release version 17 not supported
```

Fix by using an **appropriate JDK 17+** (or valid toolchain 17), rather than downgrading `release` to 11 just to get a green build if source/artifact contracts require Java 17.

### 16.2. Source requires language features newer than release

The sample project uses a Java `record`. If you **test on a copy** with release 11:

```bash
mvn -B -ntp -Dmaven.compiler.release=11 clean compile
```

you can hit diagnostics like:

```text
records are not supported in -source 11
```

This command is an **intentional negative test**; restore release 17 afterward. Exact wording varies by `javac`/plugin version, but records being invalid under Java 11 is a fixed rule.

### 16.3. Lowering `release` is not the same as downgrading the JDK

Setting `release=11` on JDK 17 can compile **source using only Java 11 language/APIs**, yet does not turn Maven's JVM into JDK 11. If a project genuinely uses Java records, either refactor the source to be 11-compatible or preserve the Java 17 requirement.

## 17. No Compiler Provided: Distinguishing JRE vs. JDK

Typical error:

```text
No compiler is provided in this environment.
Perhaps you are running on a JRE rather than a JDK?
```

Usually indicates the environment running Maven **lacks a Java compiler** where the plugin looks for it. On modern JDKs, use a full **JDK**, not a runtime-only distribution missing the compiler.

Steps:

1. Run `mvn -version` to see which Java home Maven uses.
2. Verify that installation includes `javac`/the `jdk.compiler` module.
3. Check `JAVA_HOME`, the IDE's Maven runner JRE, and Maven Toolchains.
4. If the project forks/configures an explicit compiler `executable`, verify the specified path.
5. Rerun `clean compile`.

**Do not assume:** having `javac` on PATH means Maven uses it. If `JAVA_HOME` points to another runtime, Maven can run on a JVM lacking a compiler.

## 18. Maven Toolchains When Maven's JDK Differs from the Compile JDK

In organizations, Maven may have to run on a newer JDK due to plugin requirements while a project must compile with a different JDK. Apache Maven Toolchains lets you pick **the JDK used by toolchain-aware plugins**, independent of the JVM running Maven.

An **illustrative plugin configuration**, added to `<build><plugins>` of a POM when needed:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>[17,18)</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

In `${user.home}/.m2/toolchains.xml` on the build host, a matching entry:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>/absolute/path/to/jdk-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

`/absolute/path/to/jdk-17` **must be replaced with an actual JDK path** on the machine, never copied literally. On Windows, use an appropriate Windows drive/path. Maven does not download JDK 17 just because `toolchains.xml` exists.

Characteristics:

- Compiler Plugin is toolchain-aware.
- Other plugins such as Surefire support JDK toolchains depending on version and configuration.
- **Enforcer's `requireJavaVersion`**, if used, typically checks the JVM running Maven, not necessarily treating a selected compiler Toolchain as Maven's JVM.
- JDK toolchain version `17` and specific version `17.0.x` do not always match when using an exact single string; a version range `[17,18)` covers both.
- `toolchains.xml` normally carries machine-specific absolute paths and should not be committed with personal paths to Git.
- `mvn -version` shows Maven's JVM, **not necessarily the JDK Toolchains picks for the compiler**.

### 18.1. If you still see `release version 17 not supported`

Check whether the Toolchains Plugin actually runs before the compiler; whether the JDK path is valid; and whether the Compiler Plugin uses the selected toolchain or has a separate `jdkToolchain`/`executable` override. Do not assume adding an XML fragment automatically switches `javac`.

## 19. `testCompile` Errors: Missing JUnit, Mockito, or Wrong Test Source Root

The sample project puts JUnit 5 under:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
```

`src/test/java/dev/diagnose/LabelServiceTest.java` imports:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
```

If the JUnit dependency is omitted or has a broken version, the failure may appear only at **`maven-compiler-plugin:testCompile`**, while main `compile` succeeds completely:

```text
package org.junit.jupiter.api does not exist
cannot find symbol: class Test
```

Fix by declaring JUnit in **test scope** in the right module. Do not move `junit-jupiter` to compile scope just to pass `testCompile` if production code does not need it.

### 19.1. `testCompile` and `test` are not one step

Maven proceeds through:

```text
compile -> test-compile -> test
```

`testCompile` compiles test sources; Surefire `test` executes test classes. If JUnit imports fail to resolve, Surefire never executes tests. `Tests run: 0` in an old log does not prove new test code ran.

### 19.2. Two kinds of test-skipping flags

- `-DskipTests`: typically **skips running tests** while still compiling test sources; if test code has import errors, the build can still fail at `testCompile`.
- `-Dmaven.test.skip=true`: skips **both test compilation and execution** in supporting plugins; it can hide `testCompile` errors instead of fixing them.

Do not use either flag as a long-term workaround for missing JUnit. To confirm thoroughly, run `mvn -B clean verify` **without skipping tests** and inspect fresh Surefire XML reports.

## 20. Wrong Package/Import, Class API Version Mismatches, and Source Roots

Not every `cannot find symbol` means a missing JAR.

### 20.1. Wrong package/class name

Java sources must have matching package declarations and filesystem paths. For example:

```java
package dev.diagnose;
```

in file:

```text
src/main/java/dev/diagnose/LabelService.java
```

Class name `LabelService` must match casing too. Importing `org.apache.commons.lang.StringUtils` is **wrong** for Commons Lang 3; the right import is:

```java
import org.apache.commons.lang3.StringUtils;
```

If a package path has wrong casing on a case-insensitive Windows machine, Linux CI can catch the failure because its filesystem is case-sensitive.

### 20.2. Calling a method absent from the resolved artifact version

A message:

```text
cannot find symbol: method someNewMethod(...)
```

can occur even when the class is imported and the JAR is present, because **the actual resolved version lacks that method/overload**. Check the dependency tree and Java API docs for the **selected artifact version**, not just the version the developer thought was active.

### 20.3. Source not compiled by Maven

Default source roots:

```text
src/main/java/
src/test/java/
```

If sources sit inside `source/` or a custom folder without POM source-root configuration, Maven will omit them from main compilation. A `Helper.java` class marked as a source root by the IDE yet unknown to Maven CLI causes `cannot find symbol` on CLI.

Fix: follow the standard directory layout or declare source roots via an organization-approved plugin; never manually copy `.class` files into `target/classes`.

### 20.4. Multi-module classpath

A Reactor project:

```text
parent/
├── pom.xml
├── contract-api/pom.xml
└── order-service/pom.xml
```

If `order-service` uses a class from `contract-api`, it needs a `<dependency>` with `contract-api`'s exact GAV/version in the service POM. `<modules>` controls **Reactor aggregation** only; it does not automatically add module A's artifact to module B's compile classpath.

To build a module together with the projects it depends on in the Reactor, from root:

```bash
mvn -B -pl :order-service -am clean verify
```

This command **illustrates a Reactor containing an `order-service` module**; it does not apply to this exercise's single-module POM. If you build the service module outside the Reactor, `contract-api` must exist in a repository or be properly installed/deployed.

## 21. Annotation Processors and Generated Sources: Missing Classes Even When Dependencies Exist

Tools like Lombok, MapStruct, QueryDSL, or JPA metamodel processors **generate Java sources or methods during compilation**. If the compiler does not run the annotation processor:

- Annotation types may compile, yet generated classes/methods are absent.
- Maven CLI and IDE may differ in annotation processing settings.
- Plugin/compiler/JDK upgrades can alter processor discovery policies.
- `-proc:none` disables annotation processing where supported.

You cannot cure every `cannot find symbol` for generated sources merely by adding libraries to the classpath.

### 21.1. Distinguish annotation API and processor implementation

Suppose a processor generates `OrderMapperImpl` during compile. You need:

1. The right versions of the annotation API and processor artifact.
2. The processor **enabled** in Maven Compiler Plugin configuration.
3. Generated sources written into build directories managed by plugins.
4. The active module containing the input interfaces/annotations.
5. Compiler/JDK versions compatible with the processor.

With Maven 3 and Maven Compiler Plugin 3.x, configure `annotationProcessorPaths` when declaring processors explicitly. An illustrative XML **skeleton**:

```xml
<configuration>
    <annotationProcessorPaths>
        <path>
            <groupId>org.example</groupId>
            <artifactId>example-processor</artifactId>
            <version>1.0.0</version>
        </path>
    </annotationProcessorPaths>
</configuration>
```

`org.example:example-processor:1.0.0` is **illustrative syntax only**, not a claim that this artifact exists. Do not insert it into the runnable POM.

### 21.2. Note on JDK 23+

In modern JDKs, **default annotation processor discovery** has been tightened; on JDK 23 and later, do not assume processors on the classpath will execute automatically. Declare processors explicitly per your Maven Compiler Plugin/JDK documentation.

Our main hands-on lab uses **JDK 17** and **requires no annotation processor**, so no hidden source generation takes place. When upgrading JDK/plugins on real projects, review documented processor configuration rather than enabling uncontrolled discovery.

## 22. Module System, `javax`/`jakarta`, and Changed JDK APIs

Do not lump the following errors under “missing Commons Lang dependency”.

### 22.1. `java.*` APIs belong to the JDK

Standard classes like `java.util.List`, `java.time.LocalDate`, and `java.io.InputStream` reside in Java SE modules. Never add Maven dependencies for these standard APIs.

If the compiler cannot find `java.util` or reports bootclasspath/system-module errors, inspect the JDK installation, compiler flags, and module options — do not search for “java-util.jar”.

### 22.2. Java EE / `javax` moved to Jakarta or external dependencies

Certain Java EE technologies once bundled in older JDKs are gone from JDK 11+. Newer Jakarta EE releases also changed namespaces from `javax.*` to `jakarta.*` for many APIs. Identify the right **API generation**, dependency GAV, server/container, source imports, and framework version.

For example, `javax.servlet.*` inside a project using `jakarta.servlet.*` APIs is not a generic missing “servlet jar”; select the right generation and package. Do not mix multiple container APIs with arbitrary scopes without evaluating conflicts.

### 22.3. Java Platform Module System (JPMS)

If `module-info.java` exists and the compiler reports an unreadable module or unexported package, check:

- `requires`/`exports` in the module descriptor.
- Does the dependency have a valid module name/module path?
- Is Compiler Plugin using the classpath or module path in the current setup?
- Do `--release` and JDK modules align?

`--add-exports`/`--add-opens` have specialized scope and weaken encapsulation; they are **not the default fix** for a missing library import. `--add-opens` mainly concerns runtime reflective access, not most compiler errors.

## 23. Mismatch Between IDE, Terminal, and CI

| Item | Terminal | IDE Maven Runner | CI |
| --- | --- | --- | --- |
| Maven | PATH or Wrapper | Bundled/Wrapper/custom | Provisioned/Wrapper |
| JDK running Maven | `JAVA_HOME`/launcher | Runner JRE | CI toolchain |
| Compiler JDK | Maven JDK/toolchains | Maven runner/toolchains | Toolchain/runner |
| User settings | `~/.m2/settings.xml` or `-s` | Settings file override | Secret-injected settings |
| Profiles | `-P`, activation | Checkboxes/runner config | CI flags/env |
| Local repository | `~/.m2/repository` | IDE override | CI workspace cache |
| Test mechanism | Maven Surefire | Native JUnit or Maven | Maven Surefire |
| POM/module | Root `pom.xml`/`-f` | Imported module | CI working directory |

To check the exact same failure, run **the same Maven goal and flags** from the IDE Maven Runner, terminal, and CI:

```bash
mvn -B -ntp clean verify
```

If an IDE native build succeeds while Maven fails, do not treat those two mechanisms as the same test. Check Maven home, importer/runner JDK, `settings.xml`, active profiles, and Reload Maven Project before wiping caches.

### 23.1. PATH/`JAVA_HOME` on Windows

PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java
Get-Command javac
Get-Command mvn
mvn -version
```

`java` on PATH may differ from `JAVA_HOME`. If multiple JDKs are installed, configure the **approved JDK** for Maven Runner/shell and restart the IDE process appropriately so the updated environment takes effect.

### 23.2. PATH/`JAVA_HOME` on Unix

```bash
printf '%s\n' "$JAVA_HOME"
command -v java
command -v javac
command -v mvn
mvn -version
```

If Maven Wrapper exists, also check `./mvnw -version`. Use `javac -version` to inspect the compiler on PATH, keeping in mind Maven Toolchains may pick a **different** compiler JDK.

## 24. Practical Diagnostic Workflow You Can Apply Immediately

**Step 1 — copy the actual error:** record module, phase, `.java` filename, line/column, and the first message. Never copy only `BUILD FAILURE`.

**Step 2 — classify:** resolver error? Compiler missing package? Unsupported `release`? Missing test-source import? Runtime linkage?

**Step 3 — isolate the module:** in a Maven Reactor, inspect the Reactor Summary and use `-pl/-am` appropriately instead of rewriting the whole parent POM.

**Step 4 — check JDK and Maven:** `mvn -version`, `java -version`, `javac -version`, Toolchains/IDE Runner.

**Step 5 — inspect model and dependencies:** `help:effective-pom`, `help:active-profiles`, `dependency:tree` of the **exact module**.

**Step 6 — check source:** package/import/case sensitivity, API version, `src/main/java` vs. `src/test/java`, generated sources/annotation processing.

**Step 7 — make the minimal fix:** right dependency GAV/scope, right Java release/JDK or toolchain, right package/method; avoid mixing unrelated edits.

**Step 8 — rerun:**

```bash
mvn -B -ntp clean compile
mvn -B -ntp clean verify
```

The first command verifies main compile only; the second verifies test compile, Surefire tests, and packaging per project lifecycle.

**Step 9 — verify:** fresh `TEST-*.xml`, dependency versions, classes/resources inside the JAR; check IDE and CI with identical parameters.

**Step 10 — document root cause:** e.g. “`commons-lang3` was in test scope in module `app`; changed to compile scope and `clean verify` passed 4 tests.” Record concrete evidence rather than “mysterious Maven error”.

## 25. Controlled Negative Tests on the Sample Project

Never run these on an active release branch. On an **isolated copy** of the project, test each scenario in turn and restore the original POM afterward.

### 25.1. Remove Commons Lang from `<dependencies>`

Keep the import in `LabelService.java`; run:

```bash
mvn -B -ntp clean compile
```

Expect the compiler to report missing `org.apache.commons.lang3` or unresolved `StringUtils`. This is a **classpath** error.

### 25.2. Switch Commons Lang to test scope

Keep the dependency, add `<scope>test</scope>`, and run `clean compile`. Expect main compile to fail because the class is absent from the compile classpath. Restore compile scope before rerunning.

### 25.3. Remove JUnit test dependency

Keep main Commons Lang intact; remove the JUnit test dependency and run:

```bash
mvn -B -ntp clean test
```

Expect main `compile` to pass while `testCompile` fails on `org.junit.jupiter.api`. This is a **test compile classpath** error, not a JDK 17 error.

### 25.4. Force Java release 11

On JDK 17 (which supports release 11), using a copy:

```bash
mvn -B -ntp -Dmaven.compiler.release=11 clean compile
```

Expect an error that Java `record` is invalid at language level 11. This is **source/release compatibility**. Restore 17 and rebuild.

### 25.5. Pick JDK 11 to build Java 17 source

In a separately configured JDK 11 CI job/terminal, `mvn -version` shows a Java 11 JVM. When the POM requests release 17, the error may be `release version 17 not supported`. Do not alter environment variables on shared machines or install unapproved JDKs just to trigger the error.

### 25.6. Add a non-existent artifact

In a copy, declare a dependency with synthetic GAV such as `org.example.invalid:not-existing-library:9.9.9`. Maven fails at dependency resolution, not `package ... does not exist`. Restore the original POM afterward.

### 25.7. Delete the import while still calling `StringUtils`

If you delete only `import org.apache.commons.lang3.StringUtils;` in the Java source while keeping the short name `StringUtils`, the compiler reports `cannot find symbol` even though the dependency is still right. This is a source/import error, not a missing JAR.

**Change only one variable per experiment** and restore the baseline afterward so causes can be attributed cleanly.

## 26. Why Bad “Quick Fixes” Should Be Avoided

| Common shortcut | Problem | Right approach |
| --- | --- | --- |
| Manually copy JARs into `src/main/java` | Does not make it a valid Maven dependency | Declare GAV/scope in the POM |
| Use `systemPath` to a personal drive | Not portable; breaks CI and transitive metadata | Valid Maven repository |
| Skip JUnit via `maven.test.skip` | Hides `testCompile` errors; no QA | Fix test dependency |
| Disable compiler checks | Hides source/release issues | Select appropriate JDK/release |
| Lower target to pass the build | Can break API/bytecode contracts | Keep compatibility requirements |
| Add countless repository URLs | Introduces supply-chain risk/untrusted sources | Check authorized mirrors/settings |
| Wipe all of `.m2/repository` | Slows/breaks other projects, loses installed artifacts | Target specific coordinates/cache with evidence |
| Bump all dependencies to latest | Risks API breaks and security uncertainty | Choose versions via compatibility tests |
| Mix JUnit 4/JUnit 5 imports | Inconsistent class/test providers | Use matching generation APIs/providers |
| Run only IDE native tests | May skip Maven lifecycle checks | Verify via Maven verify |
| Change `JAVA_HOME` without restarting IDE | Runner keeps using old JDK | Confirm actual Maven Runner JRE |
| Tweak `source`/`target` arbitrarily | Does not verify API availability like `release` | Use appropriate `maven.compiler.release` |
| Hack `module-info.java` with `--add-opens` | Doesn't fix missing classpath; weakens encapsulation | Diagnose module requires/exports |
| Declare plugins in dependencies | Wrong artifact/classpath type | Put plugins under `<build><plugins>` |
| Drop parent/BOM on resolution errors | Loses all version management | Fix repository/parent publication |

## 27. Checklist Before Signing Off on a Fix

- [ ] Identified the exact module, phase/goal, and root error message?
- [ ] Distinguished resolver failures from Java compiler diagnostics?
- [ ] Recorded Maven binary/JDK from `mvn -version`?
- [ ] Verified compiler JDK/Toolchains/IDE runner if overridden?
- [ ] Does `maven.compiler.release` match Java features and runtime target?
- [ ] Does `src/main/java` use proper compile/provided dependencies?
- [ ] Does `src/test/java` have JUnit/Mockito dependencies in test scope?
- [ ] Are directly used dependencies declared directly rather than relying accidentally on transitives?
- [ ] Checked parent/BOM/dependencyManagement and active profiles?
- [ ] Does `dependency:tree` show the right artifact version/scope without unintended exclusions?
- [ ] Are POM plugin configurations free of project dependency mix-ups?
- [ ] Are source packages/imports/case sensitivity/Java API versions right?
- [ ] Are source roots and module dependencies valid in Maven, not just in the IDE?
- [ ] If generated sources are needed, does the annotation processor actually run on the current compiler/JDK?
- [ ] Avoided fixing by skipping tests, adding `systemPath`, or wiping all caches?
- [ ] Does `mvn -B -ntp clean compile` succeed?
- [ ] Does `mvn -B -ntp clean verify` run all **4 JUnit tests** of the demo and package cleanly?
- [ ] Is there a fresh Surefire `TEST-dev.diagnose.LabelServiceTest.xml` with 0 failures/errors/skipped?
- [ ] Does smoke-running `App` print `MAVEN OK | SKU TEA = 2500 cents`?
- [ ] Do IDE Maven Runner, terminal, and CI match JDK/Maven/settings/profiles per build policy?
- [ ] Documented root cause and fix in the engineering report, not just a screenshot of `BUILD SUCCESS`?

**Conclusion:** when Maven reports a compilation failure, first **determine whether the issue is dependency resolution, main/test compile classpath, source/API, or JDK/`--release`**. Inspect `mvn -version`, Compiler Plugin release, dependency scopes, `dependency:tree`, effective POM, and the exact module/source root. For Java 17, use a sufficiently recent JDK compiler or matching Maven Toolchains; for external libraries, declare the exact GAV/scope where actually used. After fixing, only conclude once `clean verify` and application tests/smoke runs pass in the target environment.

### Official Documentation for Verification

- [Apache Maven Compiler Plugin — Setting the --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Compiler Plugin — Setting source and target](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-source-and-target.html)
- [Apache Maven Compiler Plugin — compile Goal Parameters](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Surefire Plugin — JUnit Platform Example](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)

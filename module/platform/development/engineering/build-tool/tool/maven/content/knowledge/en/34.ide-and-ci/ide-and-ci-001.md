# Import a Maven Project into an IDE from the POM Instead of Manually Assembling the Classpath

**A Java project using Maven must be opened in an IDE as a *Maven project* from `pom.xml`, not as an empty Java project with individual `.jar` files manually added to `Build Path` or `Project Structure`.** `pom.xml` is the source of declarations for dependencies, versions, source roots, resources, the test classpath, plugins, compiler release, modules, and profiles. The IDE's job is to read the Maven model and synchronize this model into modules, libraries, the Java SDK, source/test roots, and build/run configurations; the Maven CLI serves as an independent baseline when the IDE and the build produce different results.

This lesson belongs to the **IDE and CI** group. It guides you through properly opening a project from the POM in **IntelliJ IDEA, Eclipse m2e, and Visual Studio Code (Java extensions)**; distinguishing `compile`/`test`/`runtime` classpaths; handling the Maven Wrapper, JDK, repositories/settings, multi-module projects, and active profiles; and practicing with a **Java 17 + Maven 3.9.x** project featuring Apache Commons Lang, JUnit Jupiter, a resource file, and a plugin running Java with the proper runtime classpath. Finally, we diagnose "red in IDE but green in `mvn verify`" and "works in IDE but red in CI `mvn verify`" errors, and establish an IDE–CLI–CI synchronization checklist.

**Guiding principle:** edit **`pom.xml` first**, then synchronize/reload the project; **do not manually patch the classpath inside the IDE as a temporary fix**. IntelliJ IDEA documentation also explicitly states that dependencies added manually in project/module settings may be removed during a Maven project sync. A build that only runs on a developer's machine thanks to manually added "External Libraries" is not a reliable configuration for teammates or CI.

## 1. Why Not Assemble the Classpath Manually?

In Java, the `classpath` is the set of directories/classes/JARs that the compiler or JVM can find. When building a simple project, you can run:

```bash
javac -cp lib/dependency.jar -d out src/main/java/example/Main.java
java -cp out:lib/dependency.jar example.Main
```

However, the command above uses `:` as the Unix-style classpath separator; Windows typically uses `;`. As dependencies and modules grow, there are at least six risks:

1. **No explicitly declared version.** A file like `lib/commons-lang3.jar` does not express its Maven GAV and version in a machine-readable way.
2. **Missing transitive dependencies.** Library A may require B/C; manually adding A alone may not be sufficient.
3. **Mixing up classpaths by purpose.** JUnit and Mockito are test-scope dependencies and should not end up in the runtime artifact.
4. **IDE differs from CI.** JARs configured only in an IntelliJ/Eclipse/VS Code workspace do not automatically exist on CI.
5. **Inconsistent compiler/toolchain.** The IDE may use a different JDK from `maven-compiler-plugin` and produce different bytecode or annotation processing output.
6. **Hard to reproduce and review.** A Build Path change in `.idea`/`.classpath` poorly reflects actual build requirements.

Maven solves this by **declaring dependencies and build rules in the POM**, applying dependency resolution/mediation, and constructing classpaths for the respective plugins/test runners. The IDE has Maven integration to reflect that model; it should not become a "second source of truth."

### 1.1. The Correct Flow

```text
git clone / checkout
        |
        v
pom.xml + parent POM + dependencyManagement/BOM
        |
        + settings.xml / repositories / mirrors / profiles
        |
        + Maven Wrapper + JDK/toolchains
        |
        v
Maven effective model & dependency resolution
        |
        +--------------------+---------------------+
        |                    |                     |
        v                    v                     v
  Maven CLI build     IntelliJ import         Eclipse m2e
        |                    |                     |
        |                    +--------+------------+
        |                             |
        |                    VS Code Java import
        |                             |
        v                             v
  repeatable CI       editor model: modules, roots,
  compile + tests     dependencies, Java SDK, tests
```

An IDE may use its own builder/test runner for speed, but **the Maven model must be the foundation**. When you need to be certain the resulting artifact matches CI, run `mvn clean verify` or configure the IDE to delegate builds/tests to Maven.

## 2. What Does Maven Actually Read During Import?

Important elements in a Maven project:

- **`pom.xml`:** groupId, artifactId, version, packaging, dependencies, plugin executions, properties, and build configuration.
- **Parent POM:** inherited configuration; may reside at `../pom.xml`, in the local repository, or in a remote repository.
- **`dependencyManagement` or BOM:** manages versions/scopes/exclusions for dependencies where they are used; **does not automatically add a dependency to the classpath** just by being listed in `dependencyManagement`.
- **`<dependencies>`:** declares the dependencies that actually participate in resolution and classpaths according to their scope.
- **`<modules>`:** lists reactor modules in an aggregator POM; distinct from `<parent>`, which determines inheritance.
- **`settings.xml`:** mirrors, proxy, credentials, active settings profiles, and local repository; do not commit secrets.
- **`.mvn`/Maven Wrapper:** specifies the Maven version/build opts; the wrapper only pins the Maven distribution and does not automatically pin the Java toolchain without additional configuration.
- **JDK and toolchains:** the Maven runtime JDK and the Java compiler target; the IDE project SDK and the JDK for the importer/runner may differ.
- **Active Maven profiles and `-D` properties:** alter dependencies, modules, source roots, or plugins; mismatched profiles can cause IDE and CI models to diverge.
- **Maven plugin/extension output:** generated sources, processed resources, annotation processors, and compiler/test configuration.

Maven builds the **effective POM** from these sources. An IDE recognizing a Maven project needs to understand the effective model, not just parse a few raw `<dependency>` tags in a single POM.

### 2.1. The POM, Not `.classpath`/`.iml` Files

In Eclipse, the classpath is managed by m2e in project metadata/`.classpath`; in IntelliJ, modules/libraries have representations in the IDE workspace; in VS Code, the Java language server uses the imported model. This metadata can be regenerated or synchronized. You should not manually edit generated metadata to "override" `pom.xml`, because the next reload can discard those changes.

Comparison table:

| Decision | Right: declare in Maven/POM or toolchain | Wrong: configure only in IDE |
| --- | --- | --- |
| Add Apache Commons Lang | `<dependency>org.apache.commons:commons-lang3</dependency>` | Add JAR file in Project Structure |
| JUnit | JUnit dependency `scope=test` | Put JUnit JAR in a global library without declaring it in the POM |
| Java 17 | `maven.compiler.release=17`, select corresponding JDK | Only change the language level in the editor |
| Generated code | Annotation processor/plugin and generated source configuration | Manually mark a generated directory without generating it during CI builds |
| Internal repository | Valid settings/mirror and access credentials | Manually download JARs and drop them into `lib/` |
| Multi-module | Root `<modules>` and child POM/dependency coordinates | Manually create IDE modules with paths different from the reactor |

## 3. How Does Scope Determine the Classpath?

According to the Apache Maven dependency mechanism, scope affects dependency resolution, transitivity, and whether a dependency is present on the **compile, runtime, or test classpath**.

| Scope | Main compile | Main runtime | Test compile/run | Notes |
| --- | --- | --- | --- | --- |
| `compile` | Yes | Yes | Yes | Default; usually transitive |
| `provided` | Yes | Not on standard Maven runtime classpath | Yes | Expected to be provided by runtime/container/JDK; not automatically applied when running a standalone app |
| `runtime` | Not used to compile main | Yes | Yes | For example, an implementation only needed at execution time |
| `test` | No | No | Yes | JUnit, Mockito; not distributed with main runtime |
| `system` | Per local systemPath | Per specified path | Per specified path | Special, not recommended; Maven does not resolve from standard repos |
| `import` | Not a regular dependency | No | No | Only used with `type=pom` in `dependencyManagement` to import a BOM |

A JAR can appear on the **test classpath** without appearing on the **main runtime classpath**. For instance, using JUnit in `src/test/java` is valid, whereas importing JUnit in `src/main/java` will fail to compile if only `scope=test` is declared—that is Maven working correctly, not an IDE bug.

### 3.1. Compile, Test, and Runtime Are Three Different Concerns

Example:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

- `commons-lang3` omits scope, so it defaults to `compile`; `src/main/java`, `src/test/java`, and the running program can all use it.
- `junit-jupiter` is only for tests; it does not enter the runtime classpath when running main by default.
- If the IDE manually adds JUnit to the **main** classpath to fix a bad import, the CLI will still rightly report an error and the team wastes time tracking down the root cause.
- If the IDE only adds Commons Lang from a local path, `mvn test` on CI will fail with `package org.apache.commons.lang3 does not exist` because the POM does not declare the dependency.

### 3.2. Transitive Dependencies and Version Mediation

Maven automatically resolves dependencies of dependencies (respecting scope, optional/exclusions, and dependency mediation). When multiple paths transitively bring in different versions, Maven follows the rule of selecting the nearest definition in the graph (*nearest definition*), and declaration order at equal depth can matter.

The IDE should display the **Maven-resolved** dependency tree. To inspect from the Maven CLI:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

For multi-module projects run from the root, this command can print the tree for each module. Do not rely on the ordering of JARs in `.idea/libraries` or `Referenced Libraries` to resolve version conflicts; instead use deliberate `dependencyManagement`/BOM/exclusions and then reimport.

### 3.3. `dependencyManagement` and BOMs Do Not Automatically Add Dependencies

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

Configuring a version like above **does not put commons-lang3 on the classpath**. A child module must declare:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

When importing in the IDE and you only see `commons-lang3` in the parent `dependencyManagement` but not in the module you are coding, check the actual `<dependencies>`. Do not add JARs in the IDE to "compensate" for an undeclared dependency.

## 4. Complete Maven 3.9.x + Java 17 Example

We create a project **small enough to inspect the classpath clearly while having real dependencies**:

- A Java application using `org.apache.commons.lang3.StringUtils` from Commons Lang3 at compile/runtime scope.
- JUnit Jupiter in test scope, with **4 test methods**.
- `src/main/resources/app.properties` copied into `target/classes` by the Maven Resources Plugin.
- Exec Maven Plugin running Java main with the **runtime classpath resolved by Maven**, without manually assembling `lib/*.jar`.
- Compiler Plugin using `--release 17`.
- Maven Dependency Plugin supporting dependency tree/classpath inspection.
- Java output consisting of **two fixed ASCII lines**, making it easy to verify IDE–CLI parity across operating systems.

### 4.1. Directory Tree

```text
ide-pom-import-lab/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── vn/example/ide/
    │   │       └── App.java
    │   └── resources/
    │       └── app.properties
    └── test/
        └── java/
            └── vn/example/ide/
                └── AppTest.java
```

The `target` directory is created by Maven; **do not create and commit it manually**. There is no `lib` directory or hand-written classpath file. After opening the root POM, the IDE must recognize `src/main/java` as the production source root, `src/test/java` as the test source root, `src/main/resources` as resources, and `target` as generated build output.

### 4.2. Complete POM

File `ide-pom-import-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>ide-pom-import-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.11.0</junit.jupiter.version>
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
            <version>${junit.jupiter.version}</version>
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
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.7.0</version>
                <configuration>
                    <mainClass>vn.example.ide.App</mainClass>
                    <classpathScope>runtime</classpathScope>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why is this POM sufficient in all three IDEs?** It declares Maven-standard source roots, the compiler release, all library dependencies with versions/scopes, the unit test runner version, the resources lifecycle, and the plugin to run Java with the proper runtime classpath. No IDE-specific `.iml`, `.classpath`, `.vscode/settings.json`, or `C:\Users\...\libs` paths are required for the build.

The `exec-maven-plugin:java` goal runs main inside Maven's JVM with project dependencies according to `classpathScope`. It does not spawn a separate OS `java` process like `exec:exec`; therefore, thread/process behavior differs from running via pure CLI, but it accurately demonstrates a **Maven-managed classpath**. The `runtime` scope by default includes compile/runtime dependencies and **excludes JUnit test-scope dependencies**.

### 4.3. Source: `App.java`

File `src/main/java/vn/example/ide/App.java`:

```java
package vn.example.ide;

import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;
import java.util.Properties;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String normalize(String input) {
        if (StringUtils.isBlank(input)) {
            return "EMPTY";
        }
        return StringUtils.normalizeSpace(input)
                .toUpperCase(Locale.ROOT);
    }

    public static String label() throws IOException {
        try (InputStream input =
                     App.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing resource app.properties");
            }
            Properties properties = new Properties();
            properties.load(input);
            return properties.getProperty("label", "missing");
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.println(
                "normalized=" + normalize("  hello    Maven  "));
        System.out.println("label=" + label());
    }
}
```

Notes:

- `org.apache.commons.lang3.StringUtils` is **not** part of the JDK; if the POM lacks this dependency, compilation will fail both on the CLI and in a properly imported IDE.
- `StringUtils.normalizeSpace` collapses extra whitespace; `Locale.ROOT` prevents machine-locale-dependent uppercasing results.
- `App.class.getResourceAsStream("/app.properties")` reads the resource from the **classpath**, independent of the working directory.
- Uses `try-with-resources` to close the stream and fails clearly if the resource is missing.
- This is an executable `main` in a Java class, though the main JAR does not have a `Main-Class` manifest entry by default; `exec:java` still runs because `mainClass` is configured.

### 4.4. Resource: `app.properties`

File `src/main/resources/app.properties`:

```properties
label=from-resources
```

The Maven Resources Plugin copies this file to `target/classes/app.properties` by default when `process-resources` runs. In a properly imported IDE, `src/main/resources` is the corresponding resource root, allowing debug/run sessions to find `app.properties`.

**Do not use `new FileInputStream("src/main/resources/app.properties")` in runtime library code** just to patch an issue when the IDE launches from the workspace root. That approach depends on the current working directory and will fail when running the JAR on another machine. Use the ClassLoader/Class resource API and declare resources following Maven conventions.

### 4.5. Tests: `AppTest.java`

File `src/test/java/vn/example/ide/AppTest.java`:

```java
package vn.example.ide;

import java.io.IOException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {

    @Test
    void normalizesWhitespace() {
        assertEquals("HELLO MAVEN",
                App.normalize("  hello    Maven  "));
    }

    @Test
    void returnsEmptyForBlankString() {
        assertEquals("EMPTY", App.normalize("   "));
    }

    @Test
    void returnsEmptyForNull() {
        assertEquals("EMPTY", App.normalize(null));
    }

    @Test
    void readsResourceFromClasspath() throws IOException {
        assertEquals("from-resources", App.label());
    }
}
```

There are **4 `@Test` methods**. JUnit Jupiter is a test-scope dependency, so it is present in test compilation/test runtime but **not** on the `main` compile/runtime classpath. Surefire 3.5.2 executes test classes matching the `*Test` convention.

### 4.6. Build Commands and Actual Stdout to Compare

At the project root:

```bash
java -version
mvn --version
mvn -B clean verify
mvn -q exec:java
```

The command `mvn -B clean verify` will compile Java 17, copy resources, compile tests, run the four JUnit tests, and package the main JAR. When plugins/dependencies resolve and code is copied properly, Maven is expected to finish with `BUILD SUCCESS`.

**The exact two stdout lines printed by `App.main`** (with `-q`, Maven suppresses normal INFO logs; errors or extension logs outside App may still appear):

```text
normalized=HELLO MAVEN
label=from-resources
```

`mvn -q exec:java` requires the project to have already been compiled (here `verify` has already run). From a clean project directory containing only POM/source without a prior build, use:

```bash
mvn -q compile exec:java
```

because `exec:java` by itself **does not replace compiling sources**. Since `exec:java` uses `classpathScope=runtime`, Commons Lang3 is present while the JUnit test library is excluded from main's classpath.

### 4.7. Why Not Arbitrarily Run `java -cp target/classes`?

After `mvn verify`, try:

```bash
java -cp target/classes vn.example.ide.App
```

This command only puts the **project output directory** on the classpath, **without the Commons Lang3 JAR**. With `App.normalize`, the JVM may throw `NoClassDefFoundError: org/apache/commons/lang3/StringUtils` when that method needs to load the library. This is an **intentional negative example** of an incomplete classpath.

Proper fix: run with `mvn exec:java`, construct a **runtime classpath from the Maven Dependency Plugin**, or package an appropriate executable/shaded distribution. **Do not grab arbitrary JAR paths in `~/.m2/repository` and hardcode them into the IDE**; doing so creates a configuration that only works on one person's machine.

### 4.8. Maven Dependency Plugin to Inspect the Dependency Tree

From the root:

```bash
mvn -B dependency:tree
```

Because the POM pins Maven Dependency Plugin 3.8.1, the command shows direct dependencies `commons-lang3` and `junit-jupiter` (along with transitive JUnit components), as well as the actually resolved scopes and versions. If you want machine-readable output for diffing/CI:

```bash
mvn -B dependency:tree \
  -DoutputType=json \
  -DoutputFile=target/dependency-tree.json
```

On Windows PowerShell use a single line:

```powershell
mvn.cmd -B dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
```

Maven Dependency Plugin 3.8.1 supports JSON output for `dependency:tree`. This is evidence of what the Maven resolver selected, not what a user manually ticked in IDE Project Structure.

## 5. Importing the Project into IntelliJ IDEA

IntelliJ IDEA has built-in Maven integration. Menu names may vary slightly by version/UI; the goal is to **register the root `pom.xml` as a syncable Maven project**, not merely open a folder and configure JAR classpaths manually.

### 5.1. From a Cloned Repository

1. Clone/checkout the project with Git and verify the root contains `pom.xml`.
2. Choose **File → Open**, selecting the `ide-pom-import-lab` directory or `pom.xml` directly depending on your IDEA version.
3. Open the project as a **Maven project**; let the IDE run Maven import/indexing/dependency resolution.
4. If prompted, choose a **Project SDK / Maven importer JDK** compatible with Java 17+, and the Maven distribution matching the project (Maven Wrapper if configured in the repo).
5. Open the **Maven tool window**; verify `ide-pom-import-lab`, `Lifecycle`, `Plugins`, and `Dependencies` appear.
6. In the Project view, check that `src/main/java`/`src/test/java`/`src/main/resources` are recognized appropriately and `target` is marked as build output.
7. Open `App.java`; the `StringUtils` import should not be red once Maven dependencies have resolved.
8. Open `AppTest.java`; `org.junit.jupiter.api.Test` only needs to be present on the **test classpath**.
9. Run the Maven lifecycle `clean verify` from the Maven tool window or terminal. Use a Run Configuration for `vn.example.ide.App` to compare stdout.

**Signs of a proper import:** the Maven module appears in the Maven tool window, dependencies are displayed from the POM, the editor recognizes the JDK/sources/tests/resources, and the Maven CLI build passes.

### 5.2. After Adding or Changing a Dependency in `pom.xml`

For example, adding a `<dependency>` or changing a version:

- Edit `pom.xml`—**this is the decisive step**.
- Use the **Sync Maven Changes** notification or **Reload/Sync All Maven Projects** in the Maven tool window (button name varies by IDE version).
- Verify the plugin import completes and the dependency appears in the Maven tool window.
- If code is still red, try `mvn -B clean test` in the IDE terminal or OS terminal to distinguish Maven resolution errors from IDE index issues.
- Do not go to `Project Structure → Modules → Dependencies` to manually add JARs to "mask the error," as Maven sync may remove manually added libraries.

Current JetBrains IDEA documentation describes the Maven project model as the primary source and warns that dependencies added in Project Structure that do not correspond to the POM may be removed on sync.

### 5.3. There Is More Than One JDK Setting in the IDE

In IntelliJ you can distinguish:

- **Project SDK:** the JDK the IDE uses for source analysis and run/test configurations.
- **Module SDK / language level:** per-module capabilities, usually following the Maven compiler config when properly imported.
- **JDK for Maven importer:** the JDK that executes the Maven model import process.
- **JRE/JDK for Maven runner:** the JDK used when running Maven goals from the IDE.
- **Maven distribution:** Bundled Maven, external Maven installation, or Maven Wrapper.

Setting all of these to Java 17 (or a project-supported toolchain) minimizes discrepancies. `maven.compiler.release=17` **does not magically turn a JDK 11 into a JDK 17**; you must install/select a supporting JDK. If the Maven runtime JDK is too old, the build fails before the project even compiles, even if the editor language level is set to 17.

### 5.4. IDE Builder vs. Maven Builder

IntelliJ has its own internal builder/runner as well as an option to delegate build/run actions to Maven. The two modes can behave differently if the project relies on plugin goals that generate code/resources, APT, or special packaging. For producing release artifacts, always use **`mvn clean verify` or the Maven release pipeline** as the final authority.

If Run in IntelliJ succeeds while `mvn test` fails, look for configurations that exist only in the IDE: manual classpath entries, working directory, JDK, environment variables, annotation processing, or a different test runner.

## 6. Importing the Project into Eclipse with m2e

**Eclipse m2e** reads the POM and manages the classpath/build path via Maven integration. Choose the Maven wizard rather than "Existing Projects into Workspace" for a directory that only has `pom.xml` and then manually adding external JARs.

Common steps:

1. Open Eclipse with **Maven Integration for Eclipse (m2e)**.
2. Choose **File → Import → Maven → Existing Maven Projects**.
3. Select the root directory containing `pom.xml`.
4. Eclipse detects root/child POMs; select the projects to import and click Finish.
5. Wait for m2e to resolve dependencies and update the Java Build Path.
6. Open **Project Explorer**: verify the `Maven Dependencies` container is used rather than a list of manually added external JARs.
7. Check `Java Build Path`, `JRE System Library`/JDK 17, and `src/main/java`/`src/test/java` root types.
8. Run **Run As → Maven test/verify** (or a Maven Run Configuration with `clean verify`), and compare against the Maven CLI.
9. Run `App.main` as a Java Application once the Maven classpath has synced, and compare the two stdout lines.

After editing `pom.xml` or switching Git branches:

- Select the project → **Maven → Update Project…** (shortcut is usually **Alt+F5**).
- Select the affected Maven modules; let m2e synchronize the dependency container and project configuration.
- If source/resource artifacts have not been generated yet, run the necessary lifecycle goals; m2e import alone does not necessarily invoke every custom generator plugin.
- Use **Refresh**/Project Clean deliberately when Eclipse shows stale state.
- Do not manually edit `.classpath` to add JARs outside the POM; m2e can overwrite the classpath on the next update.

According to the m2e FAQ, the Update Project configuration action has default goals related to `process-resources` depending on preferences; do not assume Eclipse import always executes all of `verify` or special generators. If the Maven CLI build is green while Eclipse reports **"Plugin execution not covered by lifecycle configuration,"** you need an appropriate m2e connector/lifecycle mapping; it does not mean a dependency JAR is missing or that the Maven CLI is broken.

### 6.1. Eclipse and Multi-Module Projects

For a reactor, import from the **root POM** so m2e recognizes child modules, project references, and dependencies. If you only import a single child module, Maven may look for the parent POM in the local repository or at a `relativePath` that does not exist, causing errors. Do not manually copy compiled child JARs onto the build path; import sibling modules or run the Maven reactor/local install properly.

## 7. Importing into Visual Studio Code with Java Extensions

VS Code is not a full Java IDE by default. To work effectively with Maven, you need **Extension Pack for Java** (which includes Java language support and debugger/test tools) and **Maven for Java**. Per Microsoft documentation, you can open the folder containing `pom.xml`; the Java extensions will recognize and import the Java project/modules in the workspace.

Workflow:

1. Install the appropriate Java extensions (per your organization's marketplace/extension policy).
2. Choose **File → Open Folder…**, pointing to the `ide-pom-import-lab` root containing `pom.xml`.
3. Wait for the Java language server and the Maven for Java extension to finish importing/indexing and dependency resolution.
4. Open the **JAVA PROJECTS** panel and the **MAVEN** panel; verify the project and its Maven dependencies/modules appear.
5. If you add a module or edit the POM and the project doesn't show up, open the Command Palette → **Java: Import Java projects in workspace**.
6. Ensure VS Code Java runtime settings and the Maven runner use the project-approved JDK (Java 17 in this example).
7. Run `mvn -B clean verify` in VS Code's terminal; run `App` via Java Run/Debug and check the output.
8. Do not configure `java.project.referencedLibraries` with local `lib/*.jar` paths to replace Maven project dependencies—that setting is for unmanaged Java projects; a Maven project must let the extension/Maven manage the classpath.

The Maven for Java extension lets you view Maven projects and module trees, run goals via the context menu, and recognize `pom.xml`. If VS Code only shows standalone Java files with an "unmanaged project" message, you most likely opened the **wrong folder** or the Java import has not completed.

### 7.1. When VS Code Imports but Code Still Shows Errors

Verify in order:

- Is the root `pom.xml` inside the opened workspace?
- Are the Java language server/JDK versions correct?
- Is the Maven extension actually importing the project, or is only Java syntax editing active?
- Does `mvn clean test` run cleanly in the same folder?
- Are `settings.xml`, a proxy, a mirror, or an offline setting blocking dependency resolution?
- Do the active Maven profiles in the terminal differ from the IDE importer?

Commands to reset the Java workspace/index should only be **a follow-up step after checking the POM/toolchain/dependencies**, because clearing caches will not fix a POM missing a dependency or a 401/403 repository error.

## 8. Distinguishing Maven CLI and IDE Run/Debug Classpaths

A Java Maven project has multiple ways to run the same `App` class:

| Method | Classpath typically used | Key point to remember |
| --- | --- | --- |
| `mvn test` | Maven Surefire test classpath | Includes test classes, main classes, compile/runtime/test deps |
| `mvn exec:java` | Exec Maven Plugin `classpathScope` (e.g., `runtime`) | Resolves project dependencies from the POM |
| Run/Debug `App` in IDE | IDE-imported model project dependencies | Must sync Maven; IDE may apply custom working dir/env |
| `java -cp target/classes ...` | **Only** project classes if no deps are added | Prone to `NoClassDefFoundError` |
| `java -jar target/*.jar` | Per manifest/`Class-Path` and packaging | Plain Maven JAR has no `Main-Class` and does not bundle all deps |
| CI `mvn -B clean verify` | Maven lifecycle per POM/settings/JDK | The delivery benchmark; do not trust an IDE green check alone |

### 8.1. Why Does IDE Run Succeed While `java -jar` Fails?

There are two common reasons:

1. A plain JAR from the Maven JAR Plugin typically **does not declare `Main-Class`** unless the manifest is configured.
2. The main JAR does not bundle Commons Lang3 and its transitive dependencies. The Java runtime classpath needs those JARs unless you use executable/fat JAR packaging.

An IDE Run Configuration can construct the classpath automatically from the Maven model, so it works; `java -jar` does not automatically carry all Maven dependencies. This is not an import error. If you want a single-file runnable distribution, configure the Maven Shade Plugin or appropriate application packaging, but that is a **separate packaging/release concern**, not fixed by manually adding JARs in the IDE.

### 8.2. The Test Classpath Has Different Resources Than Main

Standard Maven resource roots:

```text
src/main/resources    -> target/classes
src/test/resources    -> target/test-classes
```

The test classpath usually contains both `target/classes` and `target/test-classes`, whereas the main runtime does not contain test resources. If you put `app.properties` in `src/test/resources`, `AppTest` may pass while running main via `exec:java` will fail to find the file. Place runtime configuration in `src/main/resources` as required and verify proper packaging.

## 9. Multi-Module Reactor: Import Root, Do Not Create Modules Manually

A realistic repository:

```text
workspace-parent/
├── pom.xml                 # packaging pom, aggregator
├── core/
│   ├── pom.xml
│   └── src/main/java/...
└── app/
    ├── pom.xml
    ├── src/main/java/...
    └── src/test/java/...
```

Illustrative **root POM fragment** (not the full runnable example from section 4):

```xml
<groupId>vn.example</groupId>
<artifactId>workspace-parent</artifactId>
<version>1.0.0</version>
<packaging>pom</packaging>
<modules>
    <module>core</module>
    <module>app</module>
</modules>
```

A child `app` typically has a parent:

```xml
<parent>
    <groupId>vn.example</groupId>
    <artifactId>workspace-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
<artifactId>app</artifactId>
```

and a dependency on its sibling:

```xml
<dependency>
    <groupId>vn.example</groupId>
    <artifactId>core</artifactId>
    <version>${project.version}</version>
</dependency>
```

**Root `<modules>` is aggregation; child `<parent>` is inheritance.** Importing the root POM helps the IDE discover all reactor modules and map sibling dependencies to module outputs instead of always fetching an older JAR version from the local repo.

If you only open `app` as a standalone project and manually add `core/target/classes`, the project might run on your current machine but break upon Git clone or CI build. Instead: import the root, declare the `core` dependency in the child POM, and let Maven/the IDE resolve the reactor.

### 9.1. Using the Maven CLI to Verify the Entire Reactor

```bash
mvn -B clean verify
```

From the root, this runs the full reactor; Maven orders builds according to the dependency graph. When you need to run `app` and its reactor dependencies specifically:

```bash
mvn -B -pl :app -am test
```

`-pl` selects the module by artifactId, and `-am` builds the required reactor dependencies. **Passing on selected modules does not automatically prove the full reactor passes**, so release CI still verifies all required modules.

### 9.2. Unresolvable Parent

Symptom:

```text
Non-resolvable parent POM
Could not find artifact vn.example:workspace-parent:pom:1.0.0
```

First check `relativePath`, the parent version, and whether you opened the root properly. If the parent is a published POM, check Maven repository/settings/mirrors; if the parent is a local sibling source, import/use the reactor root. **Do not download an arbitrary parent POM** and drop it into a global IDE library: the parent model belongs to Maven resolution, not the Java classpath.

## 10. Maven Wrapper, JDK, and `settings.xml`

### 10.1. What Is the Maven Wrapper For?

A repository with the Maven Wrapper typically contains:

```text
mvnw                 # Unix/macOS
mvnw.cmd             # Windows
.mvn/wrapper/maven-wrapper.properties
```

These are example files when the Wrapper is configured, not a requirement of the lab project. When present, developers can run:

```bash
./mvnw -B clean verify
```

or in PowerShell/cmd:

```powershell
.\mvnw.cmd -B clean verify
```

The Wrapper enforces the **Maven distribution** specified by the project (downloading it if not yet cached). It **does not automatically install or select JDK 17**; the IDE and CI must still provide a compatible Java runtime/toolchain. Depending on your IDE version, select the Maven Wrapper as the Maven home/distribution so IDE builds match the CLI.

### 10.2. Three Places Where JDKs Commonly Diverge

Example failure: `java -version` in the terminal is Java 17, but IDEA's Project SDK is Java 21 and the Maven Runner JRE is Java 11; during import, plugins may fail or generated classes may differ.

Check:

```bash
java -version
mvn --version
```

`mvn --version` shows the **Java version Maven is actually running on** (which can differ from `java -version` due to `JAVA_HOME`), along with Maven home and OS. Select matching JDKs for import/run/test in the IDE. POM `<release>17</release>` restricts public Java APIs/target bytecode, yet still requires a JDK that **supports release 17**.

For organizations with multiple JDKs, use the Maven Toolchains Plugin or Maven Enforcer Plugin when a specific toolchain/policy must be enforced. **Do not accept "it runs in the IDE" as proof of building with the right JDK release.**

### 10.3. Settings / Mirrors / Repositories

When importing a POM, the IDE/Maven may need to download dependencies from Maven Central or internal repositories:

- `~/.m2/settings.xml` or a settings file specified by CI via `-s`.
- `servers` containing credentials keyed by ID.
- `mirrors` redirecting downloads through a proxy/internal repo; `proxies` configuring HTTP proxies.
- `localRepository` changing the dependency cache location.
- `profiles` in settings adding different repositories/activations.

An IDE project with dependency errors caused by **401/403/network/PKIX** should not be fixed by copying JARs into Module Dependencies. Fix the mirror/settings/proxy/truststore/credentials properly, never commit passwords/tokens into the POM, and verify the IDE importer and Maven CLI use the same settings path.

### 10.4. Offline Mode and Cache

`mvn -o verify` only works when dependencies/plugins are already present in the local repository. If a machine has never resolved Apache Commons Lang, JUnit, or the Compiler Plugin, offline mode will fail. When Maven CLI resolves online but the IDE does not, check whether the IDE has **Work offline** enabled. When offline CLI fails while IDE Run uses cached external libs, that is an environmental discrepancy, not proof that the POM is valid in a clean build.

A download failure can cause Maven to cache a negative result (`.lastUpdated`), preventing an immediate retry depending on the update policy. After fixing the network/repository, you can run `mvn -U clean verify` to ask Maven to check for updated/snapshot metadata accordingly; do not delete the entire `~/.m2/repository` as a first step.

## 11. Active Maven Profiles and IDE–CI Parity

POM profiles can:

- Enable additional source roots, modules, or dependencies.
- Change compiler properties.
- Alter resource filtering or plugin executions.
- Include generated sources in the build.
- Enable database/container integration tests or production packaging.

**Illustrative fragment, not part of the runnable POM**:

```xml
<profiles>
    <profile>
        <id>integration</id>
        <properties>
            <run.integration.tests>true</run.integration.tests>
        </properties>
    </profile>
</profiles>
```

If CI invokes `mvn -Pintegration verify` while the IDE importer has not enabled that profile, the editor may report missing classes or a different runtime environment. Check **active profiles in the IDE Maven integration** and the CLI rather than manually adding a JAR for a dependency that only exists in another profile.

Helper commands:

```bash
mvn -B help:active-profiles
mvn -B help:effective-pom -Doutput=target/effective-pom.xml
mvn -B help:effective-settings
```

**Warning:** `help:effective-settings` may display sensitive settings attributes (it usually masks passwords, but do not assume all data is safe). Do not publicly post logs containing internal repository URLs, usernames, tokens, or env vars. The effective POM helps determine the actual dependencies/plugins after applying parent/profiles/properties; do not edit the generated effective POM file to fix the build.

### 11.1. Configuration Discipline

Key elements that must remain consistent between the IDE and CI:

```text
Git commit / branch
Maven distribution / Wrapper
JDK vendor + major / toolchains
POM parents and dependency BOMs
Active profiles and -D properties
settings.xml, mirrors and repositories
Maven local repository isolation as appropriate
Build command and test selection
Environment variables needed by plugins/tests
```

If one element differs, first verify **whether the difference is intentional**. Do not conclude the IDE is broken when a profile is legitimately altering the Maven model.

## 12. Generated Sources and Annotation Processors

Some projects use **Lombok, MapStruct, QueryDSL, OpenAPI Generator, JAXB**, or plugins that generate Java code. This is a common source of divergence:

- Maven CLI has `generate-sources`, `process-sources`, `compile` goals, and processor configuration.
- IDE POM import may recognize the generated source directory or may require an additional connector/annotation processing setting.
- The IDE builder does not necessarily run every plugin execution the way the Maven lifecycle does.
- If generated sources live under `target/generated-sources`, do not commit them arbitrarily or rely on manually marking the folder as the sole way code compiles on your machine.
- Put generator dependencies/versions/goals/executions into the POM, bind standard phases, and configure compiler annotation processor paths when needed.

Example **fragment** for a generator plugin, not a runnable config:

```xml
<execution>
    <id>generate-model</id>
    <phase>generate-sources</phase>
    <goals>
        <goal>generate</goal>
    </goals>
</execution>
```

The goal name `generate` does not apply to every generator plugin, and the fragment above only illustrates phase binding. In a real project, use the **exact** goal/parameters of the specific plugin. IDE import cannot guess outputs that the POM does not declare.

### 12.1. What to Do When m2e Reports a Lifecycle Mapping Error?

If a plugin execution lacks an m2e connector, Eclipse may report `Plugin execution not covered by lifecycle configuration` even though `mvn clean verify` succeeds. To handle this:

1. Read the plugin goal phase and expected output.
2. Identify the appropriate m2e connector/lifecycle mapping according to plugin/m2e documentation.
3. If the plugin generates sources, configure Eclipse to recognize the generated sources or have Maven run the generator at the right time.
4. Do not manually add output JARs to the IDE build path to mask a generated-source/lifecycle issue.

### 12.2. IntelliJ Annotation Processing

Maven Compiler Plugin can control annotation processors. If the Maven CLI succeeds while IntelliJ's builder reports missing generated symbols, check **annotation processing**/Maven import settings and processor compatibility with the JDK. You can delegate builds to Maven for projects with complex plugin code generation. Do not promote a `test` dependency to `compile` just because IDE annotation processing is misconfigured.

## 13. When the Build Is Green but the Editor Is Red: Layer-by-Layer Diagnosis

There are three layers that are easy to confuse:

1. **Maven model/resolution**: POM, parent, profiles, dependency tree, repositories.
2. **IDE import/index/model**: project linking, Maven sync, source roots, JDK, extensions/m2e connectors.
3. **Execution environment**: run configuration, working dir, VM args, runtime deps, resources, environment variables.

A red error in the editor **does not automatically mean the Maven build fails**; and a green Maven build does not guarantee an IDE Run Configuration uses the same JDK, profile, or working directory.

| Symptom | Common cause | POM-based resolution |
| --- | --- | --- |
| IDE shows no Maven tool window/modules | Opened a Java folder/unmanaged project instead of importing `pom.xml` | File → Open root POM, link/import Maven project |
| `StringUtils` red in editor, CLI green | Maven not synced yet, IDE offline/stale index | Sync/reload; check Maven tool window, settings |
| CLI fails `package ... does not exist`, IDE runs | IDE has manually added JAR missing from POM | Declare dependency GAV/version/scope in POM |
| JUnit imports red in `src/test/java` | Missing `junit-jupiter` `test` or wrong test source root | Declare test dependency, sync, verify roots |
| JUnit used in `src/main/java` fails compile | Using test-scope dependency in main code | Fix source/architecture, do not blindly widen scope |
| Project uses Java 17 but IDE uses JDK 11 | Importer/Project SDK/runner differs from Maven | Set matching JDK in all three places |
| `release version 17 not supported` | Maven Compiler running on too old a JDK | Check `mvn --version` and `JAVA_HOME` |
| `NoClassDefFoundError StringUtils` on `java -cp target/classes` | Runtime classpath has only app classes | Use Maven `exec:java` or proper runtime classpath |
| Test reading `app.properties` passes, main fails | Resource is only in `src/test/resources` | Move runtime resource to `src/main/resources` |
| POM declares `dependencyManagement`, IDE lacks JAR | Dependency missing from `<dependencies>` | Declare actual dependency in the consuming module |
| Eclipse reports lifecycle mapping warning | m2e lacks connector for plugin goal | Configure connector/mapping, do not copy JARs |
| VS Code shows unmanaged Java project | Wrong folder opened or Java import incomplete | Open root POM, `Java: Import Java projects` |
| Same GAV but different Java class | Version mediation, local cache, or dependency shading | `dependency:tree`, lock versions/exclusions |
| CI download fails 401/403 | Missing credentials/mirror/settings | Fix settings/secret store; never hardcode tokens |
| Maven offline cannot resolve artifact | Local repo missing dependency/plugin | Disable offline and resolve properly; avoid wiping full cache |
| Parent POM not found | Wrong `relativePath`/module selection/repo | Import root, declare proper parent version/path |
| IDE and CI select different tests | IDE runner differs from Surefire includes/profiles/JDK | Run Maven `verify` and inspect test reports |
| Annotation-generated class red in IDE | APT/import/generator differs from Maven | Declare processor/generator in POM and sync |
| IDE auto-completion mixes another version | Stale global/manual classpath JAR in project | Remove manual libs, reload Maven model |
| Works locally, fails on clean CI | Hidden local dependency, undeclared env/toolchain | Clean checkout, build via Maven Wrapper, fix POM |
| Both IDE and CLI fail | Genuine POM/dependency/build error | Start from the Maven error, stop resetting IDE repeatedly |

### 13.1. Effective Troubleshooting Order

```text
(1) Check repo root and pom.xml
  -> (2) java -version + mvn --version
  -> (3) mvn -B clean verify
  -> (4) mvn dependency:tree
  -> (5) check Maven profiles/settings/parent
  -> (6) IDE Maven Sync/Update Project
  -> (7) source/test/resource roots + JDK
  -> (8) run/debug classpath/working dir/env
  -> (9) reset IDE index cache only when evidence warrants it
```

Do not start by **deleting `~/.m2/repository`, deleting `.idea`/`.classpath`, or adding random `*.jar` files**. Such actions hide root causes, break team metadata, or force Maven to re-download gigabytes of dependencies.

## 14. IDE and CI: Let the Pipeline Be the Arbiter

A reliable CI pipeline must:

- Check out a **specific commit/tag**, not an IDE's local project state.
- Use supported JDK/Maven versions; prefer Maven Wrapper/toolchains when available.
- Apply Maven settings/mirrors/credentials under CI secret management.
- Build from the POM with `mvn -B clean verify` (or `./mvnw -B clean verify`).
- Collect Surefire/Failsafe XML test reports and coverage when configured.
- Cache the Maven repository selectively, not IDE-specific classpaths as library sources.
- Never require `.idea` or `.classpath` files to compile/test/package.
- Fail the build if required Maven dependencies, profiles, or plugins fail to resolve.
- Block `-DskipTests`/`-Dmaven.test.skip=true` outside approved policy.
- Never treat an IDE Run Configuration as the sole "build script."

### 14.1. A Minimal CI Job Example

Shell fragment **on a Linux runner with Java 17/Maven**, independent of CI provider:

```bash
#!/usr/bin/env sh
set -eu

java -version
mvn --version
mvn -B --no-transfer-progress clean verify
```

If the project already has the Maven Wrapper:

```bash
#!/usr/bin/env sh
set -eu

java -version
./mvnw -B --no-transfer-progress clean verify
```

These scripts are **fragments used inside CI**, and do not clone the repository or install the JDK themselves; the CI job must provide a valid checkout/JDK/environment. `--no-transfer-progress` reduces download progress noise without changing dependency resolution.

### 14.2. What Does "CI Does Not Need an IDE Classpath" Mean?

In a full clean checkout:

```text
repo/
├── pom.xml
├── src/main/java/...
├── src/main/resources/...
└── src/test/java/...
```

Maven automatically knows source roots, dependencies, test scope, resource processing, and plugins; `target` is regenerated. There is no need to copy `.iml`, `.classpath`, `lib/commons-lang3.jar`, or global editor settings from a developer's machine.

However, CI **still** needs legitimate peripheral environment inputs: JDK, Maven distribution, repository network/auth, and secrets if tests/plugins require them. "The POM is the source of truth" does not mean you can build without a toolchain or repository download access.

## 15. Before–After Exercises: Catching IDE-Only Configurations

### Case A — Manually Adding a JAR (Wrong)

A developer opens an empty Java project in the IDE, downloads `commons-lang3-3.14.0.jar` to disk, and adds it to the Build Path. `StringUtils.normalizeSpace` compiles when the IDE builds. A teammate clones Git without the same local file/path; `mvn clean verify` fails on CI.

Signs: `pom.xml` **lacks** the Commons Lang3 dependency, or the IDE project isn't even linked to the root Maven project.

**Fix:** add the dependency `org.apache.commons:commons-lang3:3.14.0` to the POM, import/reload Maven, and remove the manual JAR entry. Test in a clean workspace on another machine or CI.

### Case B — Declaring the Dependency in the POM (Right)

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

When Maven resolves dependencies:

- The CLI Compiler Plugin uses Commons Lang3 during compilation.
- Surefire has Commons Lang3 and JUnit on the test classpath.
- Exec Maven Plugin `runtime` has Commons Lang3 to run `App`.
- IntelliJ/Eclipse/VS Code sync the POM to resolve `StringUtils` and tests cleanly.
- CI builds from the POM with no separate JAR path required.

### Case C — Only Changing the IDE SDK (Insufficient)

A developer sees `String.isBlank` in red, sets IntelliJ's language level to 17, yet `mvn --version` reports Maven is running on Java 11. Although the IDE editor stops showing errors, Maven Compiler Plugin with `<release>17</release>` cannot run properly on JDK 11.

**Fix:** install/select JDK 17+ for the Maven CLI, IDE importer, and runner, keeping compiler release consistent. Do not remove `<release>17</release>` from the POM just to pass on a machine with Java 11 when the project requires Java 17.

### Case D — Profile Active on CI but Disabled in the IDE

The `jdbc-driver` dependency only exists inside the `integration` profile. CI runs `-Pintegration` while the IDE does not activate the profile; imports in the integration module turn red.

**Fix:** enable the corresponding Maven profile in the IDE, inspect the effective POM, and restore proper source roots/plugins/generators; do not copy the `jdbc-driver` JAR manually.

### Case E — Dependency Conflict

Two direct dependencies transitively bring in different versions of the same library. The IDE auto-imports a class whose API belongs to version X, whereas the Maven resolver selects Y via nearest definition. IDE Run may execute against a stale cached classpath; CI fails with `NoSuchMethodError`.

**Fix:** inspect `mvn dependency:tree`, identify version mediation, and apply appropriate `dependencyManagement`/BOM and exclusions; sync and re-run tests. Do not manually reorder the classpath in the IDE.

## 16. Verification Lab Across IDEs

A complete lab session should proceed in order:

1. Create the source/POM/resource/test files from section 4.
2. From a terminal **outside the IDE**, run `mvn -B clean verify` and confirm 4 JUnit tests pass.
3. Run `mvn -q exec:java` and verify the exact two lines `normalized=HELLO MAVEN` and `label=from-resources`.
4. Run `mvn -B dependency:tree` and observe Commons Lang3 at compile scope and JUnit at test scope.
5. Open the root POM in IntelliJ, Eclipse m2e, or VS Code with Java extensions.
6. Wait for sync/reload and check source/test/resource roots along with external Maven dependencies.
7. Run `App.main` via the IDE and compare stdout; run `AppTest` and confirm tests pass.
8. Intentionally edit the POM (e.g., change the `commons-lang3` version per repository policy) and sync; verify the IDE reflects the new version.
9. **Revert** the POM if the version change was only experimental; re-run `clean verify`.
10. Try running `java -cp target/classes vn.example.ide.App` to observe the missing runtime classpath without "fixing" it by hardcoding `lib`.
11. Run a clean checkout/CI job with Java 17/Maven settings and execute verify without copying IDE metadata.
12. Document any differences in JDK/profiles/settings/run working directory; fix from the Maven model or toolchain.

You do not need to open all three IDEs at once to complete this lesson: the same source/POM can be imported independently into each IDE. Correct behavior depends on the Maven model, not on the exact icon or toolbar name of a specific IDE version.

## 17. Review Questions and Answers

**Q1.** Why shouldn't you manually add `commons-lang3.jar` in Project Structure and call it done?

**Answer:** A manual classpath only exists in that IDE/machine and may be removed by a Maven sync. Declare the dependency GAV/scope in `pom.xml` so every IDE, CLI, and CI resolves consistently.

**Q2.** If `dependencyManagement` contains `commons-lang3`, does that mean it is on the module classpath?

**Answer:** No. `dependencyManagement` manages version/configuration for a dependency when it is declared in `<dependencies>`; it does not add the JAR by itself.

**Q3.** Why does `AppTest.java` compile even though JUnit is in test scope?

**Answer:** The Maven test classpath includes test dependencies. `src/main/java` should not import a test-scope dependency like JUnit.

**Q4.** Which command serves as the comparison baseline between IDE and CI for the sample project?

**Answer:** `mvn -B clean verify` from the project root with Java 17+ and proper Maven/settings; then `mvn -q exec:java` to verify stdout.

**Q5.** Why does `java -cp target/classes vn.example.ide.App` report a missing `StringUtils`?

**Answer:** That classpath only includes project classes, without the external Commons Lang3 dependency. Use a Maven-managed runtime classpath, the exec plugin, or proper packaging.

**Q6.** After changing a dependency in IntelliJ, what actions must you take?

**Answer:** Edit the POM, run Sync Maven Changes / Reload Maven Project, check the Maven tool window, and run the Maven CLI if you suspect a mismatch.

**Q7.** Which wizard does Eclipse use to import a Maven project?

**Answer:** `File → Import → Maven → Existing Maven Projects`, selecting the root POM; after POM edits, use `Maven → Update Project`.

**Q8.** How does VS Code recognize a Maven project?

**Answer:** Open Folder containing `pom.xml` with Java/Maven extensions installed; run `Java: Import Java projects in workspace` when an update is needed.

**Q9.** Does `maven.compiler.release=17` automatically install JDK 17?

**Answer:** No. You need a JDK supporting release 17 in both Maven and the IDE toolchain. The Maven Wrapper does not satisfy JDK requirements automatically either.

**Q10.** Are root `<modules>` and child `<parent>` the same thing?

**Answer:** No. `<modules>` defines reactor aggregation; `<parent>` defines POM inheritance. You should import the multi-module project root.

**Q11.** Why might IDE tests pass while Maven Surefire finds no tests?

**Answer:** The IDE runner and Maven Surefire may use different test inclusions, profiles, JDKs, or configs. Check `src/test/java`, Surefire version/patterns, and Maven test reports.

**Q12.** If CI fails with 401 while resolving a dependency, should you add a local JAR to the IDE?

**Answer:** No. Configure proper and secure credentials/mirrors/repository settings; a local JAR only masks the error.

**Q13.** A generator plugin runs in `generate-sources`, yet the IDE does not see the generated classes; how do you handle it?

**Answer:** Confirm the Maven goal runs, configure the IDE connector/annotation processing or delegate the build to Maven; do not add a random output path as the sole fix.

**Q14.** When a project uses `.mvn/wrapper`, why might `mvn` on the CLI behave differently from `./mvnw`?

**Answer:** The Maven Wrapper uses the pinned distribution, whereas `mvn` uses the system-wide installation, which may be a different version. Standardize tooling across IDE and CI.

**Q15.** A module does not directly use `commons-lang3`, while the parent declares it in `dependencyManagement`. Will it be downloaded automatically?

**Answer:** No, unless the dependency is actually declared or pulled in through appropriate dependency declarations. Check the effective POM and module dependency tree.

## 18. Acceptance Checklist

- [ ] Sources are in `src/main/java`, tests in `src/test/java`, resources in `src/main/resources`.
- [ ] Root `pom.xml` has the right dependencies, versions/scopes, plugins, compiler release, and module declarations.
- [ ] The IDE is opened from the **Maven project/root POM**, not as an unmanaged Java project.
- [ ] IDE Maven dependencies are resolved from the POM; no manual JARs are required.
- [ ] Project SDK, Maven importer/runner JDK, and CLI JDK support Java 17.
- [ ] `mvn -B clean verify` passes from a clean checkout.
- [ ] `mvn -B dependency:tree` accurately reflects Commons Lang3 compile and JUnit test scopes.
- [ ] `mvn -q exec:java` prints the exact two lines `normalized=HELLO MAVEN` and `label=from-resources`.
- [ ] `AppTest` has 4 unit methods passing under both Surefire and the IDE runner.
- [ ] IntelliJ syncs/reloads Maven after POM edits; `Project Structure` is not edited in place of the POM.
- [ ] Eclipse m2e imports the root POM via Existing Maven Projects and uses Update Project when needed.
- [ ] VS Code Java extensions recognize the root POM and import Maven modules and dependencies automatically.
- [ ] Parent POM, active profiles, repositories/settings, Maven Wrapper, and JDK match CI.
- [ ] Generated sources/annotation processors are managed by Maven plugins/config.
- [ ] When IDE and CLI diverge, check Maven resolution first before inspecting caches/editor state.
- [ ] CI relies only on the POM and declared build tools, requiring no IDE metadata files.
- [ ] No hardcoded personal JAR paths, credentials, or local repository paths exist in the POM.
- [ ] "Runs in the IDE" is not treated as proof that the project can build/release on CI.

## 19. Official References

- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Help Plugin — Effective POM](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
- [JetBrains IntelliJ IDEA — Maven Projects and Sync](https://www.jetbrains.com/help/idea/delegate-build-and-run-actions-to-maven.html)
- [JetBrains IntelliJ IDEA — Maven Dependencies](https://www.jetbrains.com/help/idea/work-with-maven-dependencies.html)
- [JetBrains IDEA — Maven Project Not Recognized: Troubleshooting](https://support.jetbrains.com/hc/en-us/articles/40252477090066-How-to-troubleshoot-if-Maven-Project-is-not-recognized-by-IntelliJ-IDEA)
- [Eclipse m2e — Frequently Asked Questions](https://eclipse.dev/m2e/documentation/m2e-faq.html)
- [Microsoft VS Code — Managing Java Projects](https://code.visualstudio.com/docs/java/java-project)
- [Microsoft VS Code — Java Build Tools](https://code.visualstudio.com/docs/java/java-build)
- [Microsoft VS Code — Java Language Support](https://code.visualstudio.com/docs/languages/java)

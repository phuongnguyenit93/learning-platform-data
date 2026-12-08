# Avoiding duplicate declarations and centrally controlling version changes with Maven BOM

## 1. Real-world problem: one library, many versions across many POMs

When a Maven application grows from a single project into a multi-module system, a library version can show up in `core/pom.xml`, `app/pom.xml`, an adapter, a service, and many team projects. If just one module forgets to bump a version, the project can experience:

- Module A uses `commons-lang3:3.14.0`, while module B uses `commons-lang3:3.17.0` even though both modules must interact or run together.
- One framework library is upgraded, yet sibling ecosystem modules (APIs, implementations, test libraries) remain on another release.
- Maven builds still pass because dependency mediation selects a valid version under Maven rules, yet runtime throws `NoSuchMethodError`, `ClassNotFoundException`, or behavioral changes.
- To apply a security patch, the team must search and edit scattered version numbers across many POMs; hard to prove none were missed.
- Teammates edit versions directly in child POMs as quick fixes, accidentally bypassing centralized policy without documented exceptions.

The solution is cleanly separating **which libraries a module needs** from **which system decides versions**. Maven offers three related tools:

1. **`<dependencyManagement>`**: declares a set of dependencies managed for version and certain other attributes, without adding all of them to every module automatically.
2. **Parent POM**: provides dependency management and shared build rules for projects that actually have a `<parent>` relationship.
3. **BOM (Bill of Materials)**: a `packaging=pom` POM dedicated to collecting dependency versions, imported by other projects into `dependencyManagement` via `type=pom` and `scope=import`. A BOM is especially fitting when a library family must be upgraded together or multiple projects do not share one parent.

End goal of this lesson: **change a version at a single management source**, verify each module receiving that version, avoid repeating version numbers in child POMs, keep intentional exceptions controlled, and understand the boundary between version management and actual dependency resolution.

This lesson uses **Maven 3.9.x**, **JDK 17+**, **Commons Lang 3**, **JUnit Jupiter 5**, and a runnable Maven reactor example. Versions in the lesson are fixed examples for easy verification; in production systems, check compatibility, security patches, and organization-approved versions before adopting.

## 2. Distinguishing real dependencies from version policy

A direct dependency in a module:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

This declaration states two things at once: "this module needs Commons Lang" and "this module requests version 3.14.0."

When there are multiple modules, we typically want each module to state **the first** while the parent/BOM handles **the second**.

~~~xml
<!-- In parent: management only -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

~~~xml
<!-- In child: actual usage -->
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

When parent–child is configured properly and there are no overrides, Maven uses the managed version. The child does not have to rewrite `3.14.0`.

**Rule not to overlook:** a dependency inside `dependencyManagement` **does not enter the classpath on its own**. If the child does not declare Commons Lang and it does not arrive via valid transitive paths, merely declaring it in management does not put `commons-lang3.jar` into the project.

### 2.1. Quick distinction table

| Structure | Definition | Automatically adds dependency when declared alone? |
| --- | --- | --- |
| `dependencies` | Dependencies the project needs | Yes, subject to scope and resolution rules |
| `dependencyManagement` | Version/scope/config applied to used dependencies | **No** |
| `properties` | Reusable values like `commons.lang3.version` | **No** |
| `build/pluginManagement` | Versions/configuration of Maven **build plugins** | Does not add project libraries |
| BOM `type=pom, scope=import` | Imports a `dependencyManagement` set from another POM | **No** |
| `modules` | Aggregates projects into a reactor | Does not create parent inheritance or dependencies |

A parent is a **POM model inheritance** mechanism, whereas BOM import is a **dependency management import** mechanism. Both can be used together, yet are not synonymous.

## 3. Why copying a version number across many POMs is not central management

A design prone to version drift:

~~~text
system/
├── pom.xml
├── core/pom.xml        commons-lang3 = 3.14.0
├── app/pom.xml         commons-lang3 = 3.14.0
├── batch/pom.xml       commons-lang3 = 3.14.0
└── report/pom.xml      commons-lang3 = 3.14.0
~~~

To upgrade to `3.17.0`, someone must hunt down every spot, distinguish them from plugin or project versions, and avoid missing any. Some modules may also receive the library transitively and thus lack the number directly in their own POMs.

Centralized design:

~~~text
system/
├── pom.xml             dependencyManagement:
│                         commons-lang3 = 3.14.0
├── core/pom.xml        commons-lang3 (no version)
├── app/pom.xml         commons-lang3 (no version)
├── batch/pom.xml       commons-lang3 (no version)
└── report/pom.xml      commons-lang3 (no version)
~~~

To upgrade, edit one location in the parent and verify all affected modules.

**Do not confuse "eliminating duplicate version numbers" with "omitting dependencies in modules."** A module directly importing Commons Lang APIs should declare Commons Lang **directly** even when the parent already manages the version, to express design intent and avoid accidental reliance on transitive dependencies.

### 3.1. Duplicate dependency declarations in the same POM are a separate issue

Do not write two entries with the same `groupId:artifactId:type:classifier` in the same `<dependencies>`, one with an old version and one with a new version, expecting Maven to "pick the later one":

~~~xml
<!-- Anti-example: do not use in runnable POMs -->
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
~~~

Maven may warn about duplicate coordinate dependency declarations and an unstable model. **Edit the existing entry or move the version to the management source**, rather than duplicating entries to create an "override."

### 3.2. Does a shared property help?

~~~xml
<properties>
    <commons.lang3.version>3.14.0</commons.lang3.version>
</properties>
~~~

If everywhere uses `<version>${commons.lang3.version}</version>`, you eliminated repeating the **literal version** yet may still repeat the XML `<version>` element in child POMs. `dependencyManagement` lets children drop `<version>` entirely. Inside a parent, combining properties with management is a clean organizational style:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons.lang3.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

When upgrading in sync, edit the property in the parent. Name properties clearly; avoid a generic name like `version` shared across unrelated libraries.

## 4. What is a BOM and how does it differ from a parent POM?

A BOM is a **Bill of Materials**: a specialized POM defining dependency versions meant to be compatible or managed together. A project importing a BOM can declare dependencies **without writing versions**, provided the BOM has matching managed entries.

Most important syntax:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is a **BOM import**, not a runtime project dependency. `scope=import` applies only to a `pom`-typed dependency **inside `dependencyManagement`**. If you place `junit-bom` in regular `dependencies`, it **does not** perform the same version-management behavior for JUnit libraries.

After importing the BOM properly, the project declares JUnit:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Maven gets the `junit-jupiter` version from the BOM (unless explicitly overridden). The project must declare `junit-jupiter` in `dependencies` for tests to have JUnit. A BOM **does not automatically add all of JUnit** to the classpath.

### 4.1. Comparing parent and BOM

| Parent POM | BOM import |
| --- | --- |
| Child POM uses `<parent>`; each project has at most one direct parent | A project can import multiple BOMs into `dependencyManagement` |
| Can inherit properties, dependencies, dependencyManagement, pluginManagement, and many other model sections | **Imports the managed dependency entries** of the BOM, not everything like a parent |
| Suitable for standardizing build standards across modules in one group | Suitable for synchronizing library/framework versions across projects |
| Can act as an aggregator if declaring `<modules>` | BOM import does not create a reactor or parent project |
| Controls plugin versions via `pluginManagement` | BOM does not replace `pluginManagement` |
| Child must declare an actual parent to inherit the model | BOM must be imported inside management of the POM or come from a configured parent |

A real system can use a **company parent** for Maven/JDK/plugins and **framework BOMs** for version-compatible dependencies. They are not mutually exclusive.

### 4.2. A BOM is not a "magic version lock" for everything

A BOM manages artifacts **listed inside the BOM**, not automatically pinning every external dependency. A library outside the BOM may require its own managed entry. Moreover, a BOM does not lock inputs like JDK, Maven, repository metadata, or plugin dependencies.

When traceable builds are required, still record commits, BOM versions, resolved dependency trees, and artifact outputs. Importing a BOM does not exempt you from integration testing or security reviews of concrete versions.

## 5. Three centralization strategies and how to choose

| Situation | Solution | Impact level |
| --- | --- | --- |
| Single project, few dependencies | Declare `<version>` directly | Local, easy to read |
| Multiple dependencies reusing a few versions in one project | Use `<properties>` | Reduces literal duplication |
| Multiple modules with a parent relationship | Parent `dependencyManagement` + versionless child `dependencies` | Unifies inheriting modules |
| A library family with multiple artifacts needing alignment | Import the family's BOM | Manages a compatible version set |
| Multiple independent projects without a shared parent | Import a published internal BOM | Reusable version policy across projects |
| Build plugins must have unified versions | Parent `pluginManagement` | Manages build tools, **distinct** from runtime libraries |
| One module needs an exception | Approved override in the child | Clear reason, scope, and expiration |

In this lesson, we combine **parent `dependencyManagement` for Commons Lang** and **JUnit BOM for test libraries**. This demonstrates both centralized management approaches in one runnable project.

## 6. Complete hands-on: reactor parent/core/app with no repeated versions

### 6.1. Project structure

Create project `central-bom-demo`:

~~~text
central-bom-demo/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/core/Greeting.java
│       └── test/java/vn/example/core/GreetingTest.java
└── app/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/app/App.java
        └── test/java/vn/example/app/AppTest.java
~~~

Relationships:

~~~text
catalog-parent (packaging=pom; aggregator + parent)
    |
    +--> core (packaging=jar)
    |      └── commons-lang3: version from parent management
    |      └── junit-jupiter: version from JUnit BOM
    |
    +--> app (packaging=jar)
           └── core:1.0.0 (internal dependency)
           └── commons-lang3: version from parent management
           └── junit-jupiter: version from JUnit BOM
~~~

`app` depends on `core` to use `Greeting`. `app` also **directly** uses `StringUtils`, so it declares Commons Lang directly instead of relying on the transitive dependency from `core`. Each module declares the libraries it actually uses yet **does not repeat Commons Lang/JUnit versions**.

Environment requirements: **Maven 3.9.x**, **JDK 17+**. On first run, Maven needs to download dependencies/plugins from configured repositories; in corporate networks, use a policy-compliant `settings.xml`.

### 6.2. Complete Parent POM: `central-bom-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>catalog-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <commons.lang3.version>3.14.0</commons.lang3.version>
        <junit.bom.version>5.11.4</junit.bom.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>${commons.lang3.version}</version>
            </dependency>

            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>${junit.bom.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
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
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-dependency-plugin</artifactId>
                    <version>3.8.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

Reading the parent by sections:

- `<modules>` makes `core` and `app` visible to the Maven reactor.
- `<properties>` pins Java release, encoding, and **two centralized version-change points**: `commons.lang3.version`, `junit.bom.version`.
- `<dependencyManagement>` manages Commons Lang directly and imports the JUnit BOM. It does not mean the parent or every child gets both libraries on the classpath.
- `<pluginManagement>` pins build plugins. It **does not manage Commons Lang/JUnit versions** and does not bind an arbitrary goal into the lifecycle if the plugin is unused.
- The `packaging=pom` parent does not compile Java or build an application JAR like a `jar` module.

**Key characteristic to remember:** `<version>${commons.lang3.version}</version>` is interpolated from the property **within the same parent**, whereas `junit-bom` sets multiple JUnit versions per the BOM's policy. To upgrade the whole JUnit suite to another BOM, change the **reviewed BOM version** rather than changing `junit-jupiter` separately in every child.

### 6.3. POM of core: `central-bom-demo/core/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>catalog-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Both dependencies **lack `<version>`**. Maven resolves versions from managed entries in the parent or the BOM imported by the parent. `core` declares `<parent>` with matching coordinates `vn.example:catalog-parent:1.0.0`; removing `<parent>` would prevent management from applying even though `core` is listed under `<modules>`.

### 6.4. Java core: `Greeting.java`

File `core/src/main/java/vn/example/core/Greeting.java`:

~~~java
package vn.example.core;

import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {
    }

    public static String hello(String name) {
        if (StringUtils.isBlank(name)) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        return "Hello, " + StringUtils.capitalize(name.trim()) + "!";
    }
}
~~~

`Greeting` directly imports `StringUtils`, so `core` declares Commons Lang in dependencies. If `name` is empty or whitespace-only, the code throws `IllegalArgumentException`. Both `StringUtils.isBlank` and `StringUtils.capitalize` exist in Commons Lang 3.14.0/3.17.0.

### 6.5. JUnit tests of core

File `core/src/test/java/vn/example/core/GreetingTest.java`:

~~~java
package vn.example.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void createsGreeting() {
        assertEquals("Hello, Maven!", Greeting.hello("maven"));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.hello("  "));
    }
}
~~~

Both tests only need JUnit on the **test classpath**. JUnit BOM manages the version, yet `core` still must declare `junit-jupiter` with `scope=test`.

### 6.6. POM of app: `central-bom-demo/app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>catalog-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <configuration>
                    <includeScope>runtime</includeScope>
                    <outputDirectory>${project.build.directory}/runtime-libs</outputDirectory>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Why does `core` have `<version>${project.version}</version>` while Commons Lang/JUnit do not?

- `core` is an internal artifact of the reactor. This sample uses the current project's version (`app`, inheriting `1.0.0`) to match `core`'s version. If modules are versioned independently, manage internal versions under a separate policy.
- Commons Lang is managed by the parent; JUnit is managed by the BOM.
- Since `app` directly uses `StringUtils`, it should still declare Commons Lang directly; omitting the version avoids repeating **the version number**, not hiding a real dependency.
- Maven Dependency Plugin in the child configures copying runtime libs, while the plugin version comes from parent `pluginManagement`. Merely declaring the plugin does not run `copy-dependencies` in the lifecycle; we will invoke it after the build.

`<includeScope>runtime</includeScope>` on Dependency Plugin collects dependencies suitable for the **runtime classpath**, typically `compile` and `runtime`, **excluding test-scoped JUnit**. In the sample, `app`'s `runtime-libs` directory will contain `core-1.0.0.jar` and `commons-lang3-3.14.0.jar` plus applicable transitive dependencies if any.

### 6.7. Java code of app

File `app/src/main/java/vn/example/app/App.java`:

~~~java
package vn.example.app;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;
import vn.example.core.Greeting;

public final class App {
    private App() {
    }

    public static String message() {
        return Greeting.hello("maven")
                + " " + StringUtils.upperCase("team", Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

`App` uses `Greeting` from `core` and `StringUtils` from Commons Lang. `Locale.ROOT` keeps the example's uppercasing independent of the machine's default locale.

Exact stdout when the application runs with the right classpath:

~~~text
Hello, Maven! TEAM
~~~

### 6.8. Unit tests of app

File `app/src/test/java/vn/example/app/AppTest.java`:

~~~java
package vn.example.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void buildsMessage() {
        assertEquals("Hello, Maven! TEAM", App.message());
    }
}
~~~

The reactor has **three tests** in total: two in `core`, one in `app`. They run when Surefire/JUnit are configured as in the sample POMs and test skipping is not enabled.

## 7. Building the whole reactor and inspecting results

### 7.1. Compiling/testing/installing artifacts into the local Maven repository

From **central-bom-demo** (containing the parent POM), run:

~~~bash
java -version
mvn -version
mvn clean install
~~~

Maven builds parent, `core`, and then `app` according to the reactor dependency graph. `install` here means **installing Maven artifacts into the local repository `~/.m2/repository`**, not installing an application into the OS. In this lab, `install` lets `dependency:copy-dependencies` run separately for `app` afterward still find `core:1.0.0` in the local repository.

Key expected output:

~~~text
core: Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
app:  Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is a **result summary**, not verbatim line-by-line logs from Maven/Surefire (line formatting can vary by version). After the build:

~~~text
central-bom-demo/
├── core/target/
│   ├── classes/vn/example/core/Greeting.class
│   ├── test-classes/vn/example/core/GreetingTest.class
│   ├── surefire-reports/
│   └── core-1.0.0.jar
└── app/target/
    ├── classes/vn/example/app/App.class
    ├── test-classes/vn/example/app/AppTest.class
    ├── surefire-reports/
    └── app-1.0.0.jar
~~~

There may be additional metadata or intermediate files; the tree lists only key outputs to verify.

### 7.2. Checking resolved versions

Use two commands at the reactor root:

~~~bash
mvn -pl :core dependency:tree
mvn -pl :app dependency:tree
~~~

Or filter for the main libraries:

~~~bash
mvn -pl :core dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :app dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :app dependency:tree -Dincludes=org.junit.jupiter:junit-jupiter
~~~

Expected nodes:

~~~text
org.apache.commons:commons-lang3:jar:3.14.0:compile
org.junit.jupiter:junit-jupiter:jar:5.11.4:test
~~~

The first must appear in both `core` and `app`, and the second appears when filtering the test dependency. Names, positions, and transitive dependency lines in the tree may vary; what matters is the actual **coordinates, version, and scope**.

### 7.3. Copying JARs needed for the application to run

After `mvn clean install`, run:

~~~bash
mvn -pl :app dependency:copy-dependencies
~~~

This goal uses `maven-dependency-plugin` declared in `app/pom.xml` with its version managed from the parent. Directory to check:

~~~text
app/target/runtime-libs/
├── core-1.0.0.jar
└── commons-lang3-3.14.0.jar
~~~

JUnit should not appear in `runtime-libs` because it was declared with `scope=test`. The plugin may copy extra runtime dependencies if a selected library version pulls them in; the names above are the core JARs expected in this sample.

### 7.4. Running the program on Linux/macOS

From the reactor root:

~~~bash
java -cp "app/target/app-1.0.0.jar:app/target/runtime-libs/*" vn.example.app.App
~~~

### 7.5. Running the program on Windows PowerShell/CMD

~~~bat
java -cp "app\target\app-1.0.0.jar;app\target\runtime-libs\*" vn.example.app.App
~~~

Both ways must print:

~~~text
Hello, Maven! TEAM
~~~

**Classpath explanation:** `app-1.0.0.jar` contains App's code; `runtime-libs/core-1.0.0.jar` provides `Greeting`; `runtime-libs/commons-lang3-3.14.0.jar` provides `StringUtils`. Ordinary Maven JAR Plugin **does not embed dependencies** into the main JAR. Do not run `java -jar` since the example has neither a `Main-Class` manifest entry nor a launcher packaging dependencies.

## 8. Centralized version upgrade practice: edit only the parent

Leave `core/pom.xml`, `app/pom.xml`, and Java sources untouched. In `central-bom-demo/pom.xml`, change only:

~~~xml
<commons.lang3.version>3.14.0</commons.lang3.version>
~~~

to:

~~~xml
<commons.lang3.version>3.17.0</commons.lang3.version>
~~~

Then:

~~~bash
mvn clean install
mvn -pl :core dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :app dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :app dependency:copy-dependencies
~~~

Expect **both modules** to pick up the new version:

~~~text
org.apache.commons:commons-lang3:jar:3.17.0:compile
~~~

`app/target/runtime-libs` after a clean build will have:

~~~text
commons-lang3-3.17.0.jar
core-1.0.0.jar
~~~

Running the same Java command still produces stdout:

~~~text
Hello, Maven! TEAM
~~~

This is the strength of centralized management: **one change at the management source → many projects use the same version**, without editing child POMs en masse.

However, *the same sources and passing tests* do not guarantee every large system is compatible with a new version. Libraries can change APIs, binary compatibility, transitive dependencies, or behavior. Because the blast radius is wider, **the more centralized the management, the stronger the reviews and regression tests must be**.

### 8.1. Avoiding both old and new versions on the classpath

If after upgrading you only run `dependency:copy-dependencies` **without cleaning**, `runtime-libs` may still hold `commons-lang3-3.14.0.jar` while copying in `commons-lang3-3.17.0.jar`. `java -cp ".../runtime-libs/*"` could then load two versions of the same library, causing unpredictable behavior.

This lesson runs `mvn clean install` before copying to clear `target`, and **inspects the actual list of JARs**. For production packages, CI must assemble packages from a clean workspace/output per defined procedures, never reusing stale `lib` directories.

### 8.2. Controlling BOM version changes

Instead of upgrading Commons Lang, if the team wants to upgrade the entire JUnit suite to a new BOM version **confirmed to exist and be compatible**, edit:

~~~xml
<junit.bom.version>5.11.4</junit.bom.version>
~~~

to the approved BOM version, rebuild the reactor, check `dependency:tree` for JUnit components, and run tests. **Do not guess** that every JUnit artifact shares identical version numbers by intuition; let the published BOM manage the right set.

In enterprise environments, the BOM version itself is a **critical version-controlled input**; record it in commit/build metadata and prevent dev/CI from accidentally picking a different BOM via profiles or property overrides.

## 9. Internal BOM for multiple independent projects

A parent POM works well when all modules belong to the same inheritance tree. Yet suppose a team has independent repositories:

~~~text
company/
├── billing-service/     separate parent
├── inventory-service/   separate parent
└── audit-service/       separate parent
~~~

Each project can have **only one direct parent** and may belong to different frameworks. To share a version policy **without forcing projects onto the same parent**, the team can publish an **internal BOM** as a POM artifact.

### 9.1. Minimal BOM structure

Example of a **BOM-only POM**, producing no Java library:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.platform</groupId>
    <artifactId>company-dependencies-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

This example suffices to illustrate **a BOM POM with two managed entries**. It does **not** replace the completeness of `org.junit:junit-bom` across the JUnit family: if a real organization uses JUnit Platform, API, Engine, and many other components, consider importing the official JUnit BOM or managing the full set rather than creating a partial internal BOM mistaken for full coverage.

Once the BOM is **published to a Maven repository accessible by consuming projects**, an independent project can import it:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>company-dependencies-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

And declare the dependency in the project itself:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

There is no `<version>` on the project's dependency because the BOM provides the version. This lets **multiple independent projects share a version set** without sharing a parent.

### 9.2. Do not overwrite a published BOM

The BOM at `vn.example.platform:company-dependencies-bom:pom:1.0.0` is a published artifact. Once an organization locks a BOM version, treat it as **immutable**: to upgrade Commons Lang, release a new BOM version (for example `1.1.0` per internal versioning policy), then update the BOM version consumed by projects.

**Do not** republish modified POM contents under the same BOM GAV `1.0.0`: Maven/repository caches can retain different data across machines, destroying build traceability. BOM releases must have clear versions and provenance.

### 9.3. A BOM can be imported alongside an existing parent

A project with its own parent can still import a BOM inside its `dependencyManagement`; there is no need to remove `<parent>`. However, **conflicts with managed entries from the parent/other BOMs** must be resolved intentionally, with the effective POM serving as factual evidence.

Do not use a BOM to distribute `pluginManagement`, resource filtering, or company profiles; BOM import primarily serves `dependencyManagement` and is not meant to replace every build configuration section of a parent.

## 10. Precedence rules: multiple places managing the same artifact

Maven does not simply "pick the largest version number." It combines POM inheritance, `dependencyManagement`, and dependency mediation under specific rules.

### 10.1. Direct dependency with an explicit version

In parent/BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

If `app/pom.xml` specifies `<version>3.17.0</version>` on a direct dependency, that direct version is normally used for `app`'s dependency instead of inheriting `3.14.0` from parent management. This can be a valid **explicit exception**, yet must be reviewed and documented.

If you want strict central policy, relying solely on parent `dependencyManagement` is not enough to forbid overrides; CI can enforce dependency convergence, version rules, or effective-model checks.

### 10.2. Child has its own dependencyManagement

For the same managed coordinate, a managed entry **in the child POM** normally takes precedence over the corresponding entry **inherited from the parent**. For instance, parent manages Commons Lang `3.14.0`; child has `dependencyManagement` managing it as `3.17.0`; child's direct dependency omits version. The child's resolved version can be `3.17.0`.

This allows a module an exception, yet if many children override, centralized policy fragments. Rather than trying to "hard-lock" with conflicting XML everywhere, use **centralized verification rules** and record exceptions clearly.

### 10.3. Explicit managed entry vs imported BOM

When a POM imports a BOM and simultaneously **declares an explicit managed entry** for the same artifact inside `dependencyManagement`, the explicit entry in that POM can take precedence over the entry imported from the BOM. Do not edit BOM files inside the Maven cache; change the BOM version or declare an intentional override at the consumer.

### 10.4. Two BOMs managing the same coordinate

Example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>example</groupId>
            <artifactId>first-bom</artifactId>
            <version>1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>example</groupId>
            <artifactId>second-bom</artifactId>
            <version>1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is only a **syntax example**; the two `example:*` coordinates are not real downloadable BOMs. If both BOMs manage a shared artifact without a higher-priority explicit entry, in Maven 3 **the earlier-declared BOM typically determines the managed version for the duplicate entry**. Do not rely on this ordering rule as a secret version-upgrade trick: update the BOM or place an explicit entry per policy.

### 10.5. Nearest definition when no relevant management exists

Suppose the dependency graph is:

~~~text
app
├── library-a
│   └── util:1.0
└── library-b
    └── helper
        └── util:2.0
~~~

Maven typically chooses the version with the **shorter path** from the project, following nearest-definition. If paths have equal depth, the earlier declaration wins. This is **dependency mediation**, not a centralized management strategy.

If an important library is pulled in across multiple branches, consider using `dependencyManagement` to choose an appropriate version after testing compatibility. **Do not** shuffle XML order until the desired version happens to appear and call that a maintainable long-term solution.

### 10.6. Verify rather than just memorizing precedence tables

| Case | Typical deciding source |
| --- | --- |
| Direct dependency with explicit version | The dependency's direct version |
| Direct dependency omitting version, valid management exists | Managed entry from the effective model |
| Child managed entry collides with parent managed entry | Child entry |
| POM imports BOM and has a matching explicit entry | Matching explicit entry |
| Two imported BOMs collide on entry, no other override | Earlier-imported BOM usually wins |
| Transitive version conflict, no applicable management | Nearest definition, tie broken by declaration order |
| No dependency requests the artifact | Managing a version alone does not create a dependency |

The table covers typical Maven 3.9 cases. With `type`, `classifier`, scopes, version ranges, exclusions, parent chains, or complex profiles, **the resolved dependency tree reveals the exact project result**. Do not use the table as an excuse to skip verification.

## 11. Critical boundary: BOMs do not decide Maven plugin versions

Two XML blocks often appear together in a parent:

~~~xml
<dependencyManagement>
    <!-- versions of project dependencies -->
</dependencyManagement>

<build>
    <pluginManagement>
        <!-- versions of Maven build plugins -->
    </pluginManagement>
</build>
~~~

`dependencyManagement` in a project **does not automatically control transitive dependencies of Maven plugins**. If Compiler Plugin or Surefire Plugin needs its own libraries, do not assume importing a BOM in the project will force the plugin's entire dependency graph onto BOM versions.

To manage **plugin versions**, use `pluginManagement` or `build/plugins` with explicit versions. If plugin dependencies must be adjusted, consult the plugin's documentation and dedicated mechanisms, then verify build output.

This is why the sample parent manages Compiler, Surefire, JAR, and Dependency Plugin in `pluginManagement`, while managing Commons Lang/JUnit in `dependencyManagement`/BOM.

## 12. Centralized versions still require managing scope and artifact type

Managed entries are matched by appropriate coordinates, usually `groupId`, `artifactId`, `type`, `classifier`. If a project uses an artifact with a different type or classifier from the managed entry, do not assume the version definitely applies; inspect the effective POM.

Scopes also need to be placed properly:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The BOM manages the version while **`test` scope in the child** states that JUnit is used only for testing. Do not make JUnit a `compile` dependency across all modules just so Maven "automatically picks up" the version from the BOM.

In a parent, scopes can be managed in `dependencyManagement`, yet modules have varying needs so rules must be designed clearly. Especially with `runtime`/`provided`/`test`, classpath distribution affects compilation, tests, and deployment. Centralized versions **cannot fix an inappropriate scope**.

### 12.1. Can a BOM property be overridden from a consumer?

Some internal BOMs use properties to manage versions **inside the BOM's own POM**. When another project **imports** the BOM, entries are processed against the BOM's model; **do not assume** that merely declaring a same-named property in the consuming project's POM will change the versions of already-imported entries.

To override a BOM-managed artifact version in a consuming project, the clearer approach is an **explicit managed entry** in the project's `dependencyManagement`, or upgrading to a newly released BOM. Then inspect the effective POM and dependency tree.

If a project has a **parent** relationship with a BOM-like POM (inheritance), property overriding can work differently; do not equate inheritance with import.

## 13. Debugging: effective POM, dependency tree, and runtime artifacts

When a module still picks up an old version after editing the parent, check in order.

### 13.1. Effective POM of the exact module

~~~bash
mvn -pl :core help:effective-pom
mvn -pl :app help:effective-pom
mvn -pl :app help:effective-pom -Dverbose
~~~

Purpose:

- Find the Commons Lang managed entry and actual version in the module's `dependencyManagement`.
- See the imported JUnit BOM and JUnit versions appearing in the effective model.
- Spot a direct version, child management, or profile override.
- Verify plugin versions in `pluginManagement`, avoiding confusion between plugins and application dependencies.

`-Dverbose` on Help Plugin can provide configuration origin details, useful when parent chains are deep. Yet the effective POM is a **configuration model**, not full proof of the runtime classpath the application executes with.

### 13.2. Resolved dependency tree

~~~bash
mvn -pl :core dependency:tree
mvn -pl :app dependency:tree
mvn -pl :app dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :app dependency:tree -Dincludes=org.junit.jupiter:junit-jupiter
~~~

`dependency:tree` displays actual versions and scopes along the graph. If unclear why two branches carry the same library, view the **full tree** before filtering; omitted nodes in plugin versions supporting verbose mode help explain mediation.

You can export the tree in a diffable format when using a compatible plugin:

~~~bash
mvn -pl :app dependency:tree -DoutputType=json -DoutputFile=dependency-tree.json
~~~

With Maven Dependency Plugin 3.8.1 managed by the parent, `json` format is supported. The file is only created if you run the goal; Maven does not commit it to Git automatically. Before and after a BOM upgrade, compare resolved trees to see which artifacts actually changed.

### 13.3. Runtime artifacts and classpaths

Do not conclude "right version" merely because the POM contains the right text. In the lesson, after `mvn clean install` and `dependency:copy-dependencies`, inspect **the JARs in `app/target/runtime-libs`** and run the app with that exact classpath.

If production uses a Spring Boot fat JAR, WAR, container image, or application server, inspect **the shipped artifact/distribution**, not just the Maven cache or paths on a laptop. A thin application JAR may look identical before and after a version bump, while the **runtime dependency JAR set** changed.

### 13.4. When Maven cannot resolve a BOM

A BOM must have a `pom` artifact present in a configured repository or built/installed in a valid reactor/local repository. If coordinates, version, mirror, or permissions are wrong, Maven may report an error like:

~~~text
Non-resolvable import POM
~~~

This is a **managed-POM resolution error**, typically happening before the compiler runs. Check `groupId:artifactId:version`, `type=pom`, `scope=import`, and settings/mirror/repository configs. Do not blindly hack Java source or add random dependency versions to mask import failures.

## 14. Changing one central version can break many modules: how to control it

Centralized management speeds up upgrades, yet **widens the blast radius**. A small change in a BOM/parent can affect many independent modules, or even projects consuming a published BOM.

### 14.1. Risks to evaluate

| Risk | Why does it happen? | Check |
| --- | --- | --- |
| Breaking API | Newer library removes/changes methods/classes | Compile full reactor, read release notes |
| Binary mismatch | Compiled against a different version than runtime | Check classpath/distribution, smoke test |
| Transitive dependency shift | Parent library version pulls a new graph | Diff dependency tree before/after |
| Wrong scope | Dependency present in test yet missing at runtime | Check scope + packaging |
| BOM upgraded yet module has private override | Child has direct version or different managed entry | Effective POM per module |
| Multiple overlapping BOMs | Earlier-imported BOM / explicit entry decides | Review order and entries |
| Minimum JDK changed | Newer library requires higher bytecode/JDK | Check Maven/JDK runtime and compiler |
| Tests PASS yet behavior changed | Existing tests miss integration/contract coverage | Add integration and smoke tests |
| Unreproducible release | Used SNAPSHOT/range/machine-local profile | Pin versions, control build inputs |
| Plugin version drift | `pluginManagement` out of sync | Pin plugin versions, check toolchain |
| Artifact GAV overwritten | Two different binaries under the same coordinates | Immutable repository and provenance |

### 14.2. Reviewable version-change workflow

1. **Identify** the `groupId:artifactId` or BOM GAV, old version, target version, and reason for changing.
2. **Locate the right management source**: direct dependency, property, parent `dependencyManagement`, imported BOM, or module override.
3. **Make minimal edits** at the version-deciding location; do not multiply duplicate declarations.
4. **Read the POM diff**: ensure you did not accidentally alter project versions, plugin versions, or unrelated scopes.
5. **Clean build** and run tests for affected modules; for reactors, use the official QA pipeline.
6. **Diff effective POMs and resolved trees** across at least representative modules, ideally all consuming modules.
7. **Smoke-test the runtime artifact** using the real dependency classpath/launch method.
8. **Record results** in the PR/build record: commit, BOM/parent version, Maven/JDK version, tests, tree diffs, and artifact/distribution hashes.
9. **Publish immutably** and deploy the exact CI-built artifact. Never rebuild ad hoc on random machines under the same released version coordinates.

This workflow answers not only "was the library upgraded?" but also "**which modules actually run which library version, and what test evidence exists?**"

## 15. Limits of dependencyManagement and BOMs in preventing duplication

### 15.1. You cannot eliminate all declarations in children

A child still needs to declare the dependencies it uses. What gets deduplicated is primarily **versions and compatibility policy**, not the description of the module → library relationship.

If a child directly imports `StringUtils` yet deletes Commons Lang from `dependencies` to "avoid repetition," it might compile accidentally via a transitive dependency from `core`. That is fragile coupling: a future change where `core` drops Commons Lang will break `app` compilation. Keep direct dependencies explicit.

### 15.2. Cannot replace compatibility testing

A BOM may represent a vendor/framework-verified version set within its own scope, yet cannot guarantee every enterprise extension and application is compatible. Maven only resolves dependencies from metadata; it does not test business logic behavior.

### 15.3. Cannot automatically manage all plugins or repositories

BOM import does not act as `pluginManagement`, `settings.xml`, mirrors, proxies, or JDK toolchains. Those are separate build inputs; unless pinned, two runners can behave differently with the same BOM.

### 15.4. Version management is not whole-graph version locking

`dependencyManagement` manages declared entries and influences transitive resolution under Maven rules. It **does not create a whole-graph lockfile** and does not always govern every version range, classifier, plugin transitive dependency, or external build input.

If stronger reproducibility/attestation is needed, combine CI resolved-tree checks, pinned plugins/JDKs, repository policies, and artifact checksums.

## 16. Exception strategy: overrides are allowed, with discipline

Suppose an organization manages `commons-lang3=3.17.0`, yet one legacy module temporarily runs stably only on `3.14.0`. Instead of quietly adding a version into `legacy-adapter/pom.xml`, maintain:

- A concrete technical justification (API/binary compatibility, issue ticket, failing test).
- An accountable owner and exit criteria for removing the exception.
- Dedicated tests for the legacy module and key consumers.
- CI rules checking which modules are **disallowed** from overriding.
- A roadmap to upgrade or replace the library.

**Illustrative-only** override example:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

If a child's direct version differs from the managed version, that module carries an exception. Do not create a separate BOM per module merely to disguise unreviewed overrides.

Furthermore, a project that genuinely **depends on a specific version** when packaged as a library can trigger conflicts when a large application puts multiple projects onto one classpath. Study dependency mediation, ABI, and library compatibility; exceptions must be verified in the **final application**, not solely inside the library-producing module.

## 17. Common errors and fixes

| Error/symptom | Common cause | Evidence-based fix |
| --- | --- | --- |
| Child declares Commons Lang without version and Maven reports missing version | Parent does not manage entry; wrong `<parent>` or BOM not imported | Check parent coordinates, `dependencyManagement`, and effective POM |
| Version declared in parent management yet child lacks the library | Management does not add dependencies automatically | Child declares dependency in `<dependencies>` |
| Parent changed `commons.lang3.version` yet `app` still uses old release | `app` has a direct version/management override or different profile | Effective POM and dependency tree of `app` |
| Module has two versions of the same library in the graph | Transitive conflict/mediation or duplicate classpath during packaging | Read resolved tree; eliminate conflict source properly |
| Two JAR versions appear in `runtime-libs` after upgrade | Output directory was not cleaned | Clean-build/copy from a fresh `target` |
| BOM import has no effect | Wrong `type/scope`, imported outside management, or unresolvable BOM | Check syntax and effective POM |
| `Non-resolvable import POM` | BOM missing / unauthorized / repository error | Verify coordinates, mirror, network, and credentials |
| Two BOMs share a managed artifact | Import order / explicit entries produce unexpected version | Inspect effective `dependencyManagement`; decide policy |
| BOM changed JUnit version yet Surefire plugin version stayed the same | BOM manages dependencies, not build plugins | Edit `pluginManagement` properly when needed |
| Changed property in project using BOM yet BOM entry stayed unchanged | Property was evaluated inside imported BOM, not overridable via consumer as expected | Override managed entry explicitly or upgrade BOM |
| Added duplicate old and new version dependencies in child | Duplicate dependency declarations | Edit the single declaration; never duplicate |
| Ran `-U` hoping every version upgrades to latest | `-U` is not a library version-upgrade strategy | Update managed version and inspect tree |
| Running `mvn clean verify` on `app` module alone fails missing `core` artifact | `core` not installed in local repository; `app` not built with reactor | Build reactor root or pass `-pl :app -am` when appropriate |
| Running `java -jar app.jar` fails missing main class | `Main-Class` manifest / runtime libs not configured | Run `java -cp` as shown or use appropriate packaging |
| `NoSuchMethodError` after BOM upgrade | Runtime classpath differs from compile or binary incompatibility | Check distribution, library versions, and integration tests |
| Tests PASS yet deployment fails | Did not verify runtime artifacts/launch method | Smoke-test the exact package and environment |
| CI build diverges despite same parent POM | Different profiles, settings, JDK, repository, or CLI overrides | Standardize build inputs and metadata |
| Declared `dependencyManagement` for Maven plugin with no effect | Plugins use a separate management mechanism | Use `pluginManagement`/`build/plugins` |

Do not fix a version error by blindly bumping to the highest version. First identify **who manages the version**, which version Maven resolved, and whether the error happens at compile, test, or runtime.

## 18. Hands-on exercises

**Exercise A — Eliminating duplicate version numbers.** Create `central-bom-demo` matching the sample. In both child POMs, count `<version>` occurrences on Commons Lang and JUnit. Explain why `<version>` can be omitted while Maven still builds.

**Exercise B — One change, two modules.** From the parent, set `commons.lang3.version=3.14.0`, run `mvn clean install` and both `dependency:tree` commands. Change parent to `3.17.0`, rebuild, and prove **both `core` and `app`** receive the new version.

**Exercise C — BOM does not add dependencies automatically.** Remove the JUnit dependency from `core/pom.xml` while keeping JUnit BOM imported in the parent. Predict the compilation error in `GreetingTest.java` when `@Test`/assertions disappear from the test classpath. Restore the dependency and rebuild.

**Exercise D — Direct vs transitive dependencies.** Remove Commons Lang from `app/pom.xml` while `app` still imports `StringUtils`, relying on `app` depending on `core` which depends on Commons Lang. Explain why the build *may* still succeed via transitive dependency, yet why that design blurs ownership. Restore `app`'s direct dependency.

**Exercise E — Distinguishing pluginManagement.** Locate Compiler/Surefire versions in the parent. Why should they not be moved into `dependencyManagement`? Outline the two graphs: project dependencies and plugin dependencies.

**Exercise F — Importing a BOM.** Using the `company-dependencies-bom` snippet in section 9, lay out the steps: publish the BOM POM, consuming project imports `type=pom`/`scope=import`, project declares Commons Lang without version, and finally verify the resolved tree.

**Exercise G — BOM conflict.** Suppose two BOMs manage the same artifact at different versions. Predict the risk of swapping import order and how an explicit managed entry makes the decision clear. Use the effective POM to verify instead of guessing from BOM names.

**Exercise H — Approved override.** Parent manages Commons Lang `3.17.0` yet one child direct dependency declares `3.14.0`. Explain the child's expected resolved version, required tests, and how to document the exception rationale.

**Exercise I — Pre-release checks.** Draft a checklist including BOM/parent coordinates and versions, JDK/Maven, active profiles, resolved dependency trees, unit/integration tests, runtime smoke test, artifact hashes, and upgrade rationale. Why is `BUILD SUCCESS` alone insufficient?

### Completion criteria

You have mastered this topic when you can answer:

1. Why does **`dependencyManagement` not add libraries to the classpath automatically**, even with many managed versions?
2. In a multi-module system, how do you reduce version duplication while still having each module declare the dependencies it uses?
3. To align a library family, where is a BOM imported and with which `type/scope`?
4. When changing Commons Lang once in the parent, how do you verify that **all relevant modules** received the new version?
5. How do direct versions, child `dependencyManagement`, and imported BOMs take precedence over one another?
6. Why is `pluginManagement` separate from BOM/project `dependencyManagement`?
7. When encountering a version exception, how do you turn it into a tested, traceable decision rather than a hidden override?

Core takeaway: **centralize version management to eliminate duplication and version drift, while keeping dependencies where they are used and verifying actually resolved versions**. BOM/parent is the policy source; `effective-pom` and `dependency:tree` are proof tools; tests and runtime smoke tests confirm the upgrade works.

## 19. Official references

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): `dependencyManagement`, nearest-definition, BOM import, multiple BOMs, and scope.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): distinguishing `dependencies`, `dependencyManagement`, `properties`, `parent`, and `pluginManagement`.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): aggregation, reactor, dependencies, and inheritance.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): viewing resolved graphs and output formats.
- [Apache Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): `includeScope` and `outputDirectory`.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the effective POM after Maven evaluates inheritance/management.
- [Maven Central — JUnit BOM 5.11.4](https://central.sonatype.com/artifact/org.junit/junit-bom/5.11.4): JUnit family BOM used in the example.
- [Maven Central — Commons Lang 3.14.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.14.0) and [3.17.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.17.0): two library versions used to practice version upgrades.

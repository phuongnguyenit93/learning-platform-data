# Changing Dependency Versions in Maven: Direct Declarations vs. Centralized Management

## 1. Why Can Changing One Version Affect the Entire System?

Suppose a development team has multiple Maven modules sharing `org.apache.commons:commons-lang3`. One module declares `3.14.0`, another uses `3.17.0`, and a transitive library requests an older version. After an upgrade, developers notice:

- Running `mvn clean verify` on a single module succeeds, yet running the whole reactor hits an issue in another module.
- The POM file contains one version, while `mvn dependency:tree` shows a different selected version on a dependency branch.
- A team member edits only `pom.xml` in the application module, while modules sharing common libraries were not checked.
- Maven updated `dependencyManagement`, yet the library does not appear where needed because the module has not declared an actual dependency.
- The build succeeds, yet runtime throws `NoSuchMethodError` or `ClassNotFoundException` because the API and loaded JAR are incompatible.

This topic focuses on **dependency version resolution**: when you need to change a version, should you edit a **direct declaration**, a **shared property**, the **parent POM's dependencyManagement**, or an **imported BOM**? And after editing, how do you prove Maven actually selected the version you intended?

Learning objectives:

1. Understand direct dependencies, transitive dependencies, and **dependency mediation**.
2. Know when to place `<version>` directly when only one dependency needs local control.
3. Know how to group versions into `<properties>` or `<dependencyManagement>` so multiple modules share one rule.
4. Distinguish `dependencyManagement` from `dependencies`, and `pluginManagement` from application library management.
5. Understand how to import a BOM using `<type>pom</type>` and `<scope>import</scope>`.
6. Practice upgrading Commons Lang in a runnable Java 17/JUnit 5 project; verify with `dependency:tree`, `help:effective-pom`, and tests.
7. Establish a safe version-change workflow controlling API compatibility, transitive dependencies, runnable code, and release artifacts.

This lesson uses Maven **3.9.x**, JDK **17 or higher**, and dependencies and plugins with explicit versions. Version numbers in the examples are **illustrative values for learning the mechanism**; in production, verify compatibility, security policies, and organization-approved versions.

## 2. What Information Does Maven Use to Resolve Dependencies?

### 2.1. Coordinates and Scope

A dependency is primarily identified by `groupId`, `artifactId`, `type`, and `classifier`; the version is determined from direct declarations, dependency management, and graph resolution. In the common case of a JAR without a classifier, you typically write:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <scope>compile</scope>
</dependency>
~~~

Here:

- `groupId:artifactId` is `org.apache.commons:commons-lang3`.
- `version=3.14.0` is the version requested on the direct dependency.
- `scope=compile` applies to compiling, running the application, and tests. If `<scope>` is omitted, Maven defaults to **compile**.
- There is no need to add `<type>jar</type>` for a normal JAR dependency.
- A dependency with a different `type` or `classifier` can be a separate managed element, so when managing centrally you must check the exact dependency identifier.

A version shown in a POM **does not by itself prove** that every module uses that version. Each Maven project has its own model and dependency graph; check the resolved tree in the specific project of interest.

### 2.2. Direct Dependencies and Transitive Dependencies

Suppose application `A` depends on `B`; `B` in turn declares a dependency on `C`:

~~~text
A
└── B:1.0
    └── C:1.2
~~~

`B` is a direct dependency of `A`; `C` is a **transitive dependency**. Maven can place `C` into the graph and classpaths matching its scope. If `A` has multiple branches pulling in `C` at different versions, Maven must decide **which version is selected**.

This is why bumping a version in one place can sometimes change the actual JAR used even though you never wrote `<version>` for that JAR directly.

### 2.3. Dependency Mediation: Nearest Definition

Example:

~~~text
A
├── B
│   └── C
│       └── D:2.0
└── E
    └── D:1.0
~~~

The path from `A` through `E` to `D:1.0` is **shorter** than the path through `B` and `C` to `D:2.0`. Under Maven 3's **nearest definition** rule, `D:1.0` usually wins in `A`'s graph, unless `A` has a direct declaration/dependency management that alters the decision.

If two paths have **equal depth**, Maven prefers the declaration encountered **first** according to mediation rules. Hence changing direct dependency order in a POM can sometimes change a transitive version; this is a situation to manage explicitly rather than relying on accidental XML position.

~~~text
A
├── B:1.0
│   └── D:2.0
└── E:1.0
    └── D:1.0
~~~

If both `D`s are at equal depth and no management/declaration intervenes, the branch declared first can determine which version of D is selected. **Do not "fix" dependencies by reordering XML** to obscurely force a version.

### 2.4. Direct Declarations Can Remove Ambiguity

In project `A`, you can declare `D` **directly** if `A`'s code uses `D` and you want to choose the version intentionally:

~~~xml
<dependencies>
    <dependency>
        <groupId>example</groupId>
        <artifactId>d</artifactId>
        <version>2.0</version>
    </dependency>
</dependencies>
~~~

This is a **syntax snippet**, not a real `example:d` artifact to be downloaded in this lesson. It makes `A → D` a direct path and gives Maven the closest version requirement. This approach makes sense when `A` **directly uses `D`'s API**. If you only want to align `D`'s version across multiple transitive branches without adding an unnecessary direct dependency, `dependencyManagement` is usually more suitable.

## 3. Method 1: Changing the Version Directly on the Direct Dependency

### 3.1. Syntax

If a project only needs Commons Lang, you can write:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

When an upgrade is approved, change only one element:

~~~xml
<version>3.17.0</version>
~~~

**Do not add a second dependency with the same coordinates and the new version alongside the old one to "override" it.** Duplicate coordinate declarations in the same `<dependencies>` can trigger Maven invalid-model warnings and make builds unpredictable. Always **edit the existing declaration**.

### 3.2. Pros and Cons

| Aspect | Direct Version |
| --- | --- |
| Readability | Immediately see the intended version at the dependency |
| Change scope | Narrow to the declaring project/POM |
| Small projects | Usually sufficient and simple |
| Multi-module | Easy to end up with copied/pasted version numbers |
| Maintenance | Coordinated upgrades require inspecting many POMs if not centrally managed |
| Verification | Still need `dependency:tree` to confirm actual version and transitive dependencies |

In a standalone service with one POM and few dependencies, direct declarations can be a sensible choice. Moving to a parent/BOM too early does not automatically improve a project if it makes configuration harder to read.

## 4. Runnable Java 17/JUnit 5 Example with Direct Version Declarations

The first example uses a single POM, with no parent/BOM required. Once it runs, we will implement the same source code using centralized management.

### 4.1. Directory Tree

~~~text
version-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/version/App.java
    └── test/java/vn/example/version/AppTest.java
~~~

All Maven commands below run from the `version-demo` directory containing `pom.xml`, unless noted otherwise.

### 4.2. Complete POM: `version-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>version-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
            <version>5.11.4</version>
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
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
                <configuration>
                    <includeScope>runtime</includeScope>
                    <outputDirectory>${project.build.directory}/runtime-libs</outputDirectory>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Notes:

- `maven.compiler.release=17` sets the Java release target for the compiler; the machine running Maven still needs a compatible JDK.
- Commons Lang has the default `compile` scope because `App.java` directly imports `StringUtils`.
- JUnit Jupiter is `test`; tests need it, while application runtime does not.
- Maven Dependency Plugin's version is pinned so we can run `dependency:tree` and `dependency:copy-dependencies`. Declaring the plugin does not run the copy goal automatically: we will invoke it explicitly.
- `includeScope=runtime` on `copy-dependencies` selects dependencies suitable for the runtime classpath, which includes **compile + runtime**, without pulling `test`-scoped JUnit into the lib directory.
- The JAR Plugin by default builds a project JAR **without embedding dependencies**. To run the application, Commons Lang must be provided on the runtime classpath.

### 4.3. Main Java Code

File `src/main/java/vn/example/version/App.java`:

~~~java
package vn.example.version;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message() {
        String title = StringUtils.capitalize("maven");
        String action = StringUtils.upperCase("build", Locale.ROOT);
        return title + " " + action;
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

`StringUtils.capitalize` and `StringUtils.upperCase(String, Locale)` exist in both Commons Lang versions used in this lesson. `Locale.ROOT` makes case conversion deterministic, independent of the machine's default locale. Thus the same program can test both old and new versions without changing source code.

Expected stdout when the runtime classpath is complete:

~~~text
Maven BUILD
~~~

### 4.4. JUnit Test

File `src/test/java/vn/example/version/AppTest.java`:

~~~java
package vn.example.version;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsMessage() {
        assertEquals("Maven BUILD", App.message());
    }
}
~~~

A simple yet valuable test: it compiles and executes the exact code using Commons Lang inside Surefire's environment. However, **a passing test does not mean a large application is completely compatible** with a new library release.

### 4.5. Build and Run

Check the environment:

~~~bash
java -version
mvn -version
~~~

Run from the `version-demo` directory:

~~~bash
mvn clean verify
mvn dependency:tree
mvn dependency:copy-dependencies
~~~

Once Maven downloads required artifacts from repositories, `clean verify` compiles Java 17, runs one test, and packages the JAR. Inspect:

~~~text
target/
├── classes/vn/example/version/App.class
├── test-classes/vn/example/version/AppTest.class
├── surefire-reports/
├── version-demo-1.0.0.jar
└── runtime-libs/commons-lang3-3.14.0.jar
~~~

`target/runtime-libs` appears **after the copy-dependencies goal**, not automatically after `verify`. The `target` directory may also contain various Maven metadata files; the listing shows only the files to observe.

On Linux/macOS:

~~~bash
java -cp "target/version-demo-1.0.0.jar:target/runtime-libs/*" vn.example.version.App
~~~

On Windows PowerShell/CMD:

~~~bat
java -cp "target\version-demo-1.0.0.jar;target\runtime-libs\*" vn.example.version.App
~~~

Exact stdout:

~~~text
Maven BUILD
~~~

`:` is the classpath separator on Linux/macOS; `;` on Windows. The Java launcher expands the `*` wildcard to pick up JARs in a directory. If you run only `java -cp target/version-demo-1.0.0.jar ...` without providing Commons Lang, the application can fail with `NoClassDefFoundError: org/apache/commons/lang3/StringUtils` when calling the method. That is a **runtime classpath** error, not proof that Maven picked the wrong version.

### 4.6. Reading the Actual Version

~~~bash
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

With no other overrides/conflicts in the example, you will find a matching node:

~~~text
org.apache.commons:commons-lang3:jar:3.14.0:compile
~~~

The keyword `compile` is the Maven scope; `3.14.0` is the resolved version. Plugin names, prefixes, and tree indentation in logs may vary.

If you want to save the dependency tree for review, you can run the goal with `-DoutputFile=dependency-tree.txt`; this file is a generated report, not a version configuration source. In a real repository, commit reports only if the team has an explicit convention for them.

## 5. Experiment: Upgrading the Direct Version from 3.14.0 to 3.17.0

Keep `App.java` and `AppTest.java` unchanged. In `version-demo/pom.xml`, change:

~~~xml
<version>3.14.0</version>
~~~

on **specifically the `commons-lang3` dependency** to:

~~~xml
<version>3.17.0</version>
~~~

Do not change `<version>1.0.0</version>` on the project: that is the **application's** artifact version, not the Commons Lang version. Do not change the Compiler Plugin or JUnit versions outside the scope of this experiment.

Then run:

~~~bash
mvn clean verify
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn dependency:copy-dependencies
~~~

The resolved version in the tree is expected to be:

~~~text
org.apache.commons:commons-lang3:jar:3.17.0:compile
~~~

The `target/runtime-libs` directory after the new copy contains:

~~~text
commons-lang3-3.17.0.jar
~~~

Because the example runs after `mvn clean verify`, the old output directory is cleaned before copying. Without `clean`, the copy goal could leave the previous version's JAR file in `runtime-libs`, causing the wildcard classpath to load **multiple versions of the library at once**. That is a real risk when testing a new version; always start from a clean state.

Re-run the program as in Section 4.5; stdout remains:

~~~text
Maven BUILD
~~~

The test must still PASS. This shows that the sample program uses APIs present in both versions; it does **not** prove that all APIs/transitive dependencies of the new version are compatible with every application.

**Very important note on artifacts:** `version-demo-1.0.0.jar` in this example is a regular JAR. It **does not embed the Commons Lang JAR**. Upgrading a dependency can change the **runtime distribution** (`runtime-libs` and the resolved classpath) even when the standalone application JAR does not necessarily change bytes. If using a fat JAR/Shade or a plugin generating dependency metadata, the released package contents can change. Do not rely solely on the app JAR's checksum to conclude the entire distribution did not change.

## 6. Method 2: Using a Property to Manage a Version in One Place

Instead of writing `3.14.0` directly in multiple places, you can put it into a property in `pom.xml`:

~~~xml
<properties>
    <commons.lang3.version>3.14.0</commons.lang3.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>${commons.lang3.version}</version>
    </dependency>
</dependencies>
~~~

This is a **POM excerpt**; place `properties` and `dependencies` directly under `project`, rather than copying a second `<project>` tag. When upgrading from `3.14.0` to `3.17.0`, edit one property line. Maven interpolates `${commons.lang3.version}` into the dependency configuration.

### 6.1. What Problem Does a Property Solve?

It avoids duplicating a version number across multiple places **within the same POM or a chain of POMs inheriting that property**. However, a property **does not automatically add a dependency** to a module and **does not guarantee** that every dependency with the same `groupId:artifactId` uses that version if other declarations/management entries exist.

### 6.2. Is Putting a Property in the Parent Enough?

If the parent only has:

~~~xml
<properties>
    <commons.lang3.version>3.14.0</commons.lang3.version>
</properties>
~~~

then a child module **does not automatically get Commons Lang on its classpath**. The module must declare a dependency using that property, e.g., `<version>${commons.lang3.version}</version>`. With a few modules, repeating one placeholder line may be acceptable; with many modules, `dependencyManagement` typically allows children to omit `<version>` altogether.

### 6.3. CLI User Properties Can Override Versions

If a POM manages versions via properties, you can try:

~~~bash
mvn -Dcommons.lang3.version=3.17.0 clean verify
~~~

A `-D` user property can generally override the interpolated value for that build. This is a convenient way to **temporarily** test a new version, but it is also a source of drift if CI or an IDE passes flags not captured in the build record.

Do not use uncontrolled CLI overrides to release two different artifacts under the same application version. Once an upgrade is finalized, update the reviewed POM/property, commit it, and verify the resolved tree in CI.

## 7. Method 3: dependencyManagement in the Parent POM

`<dependencyManagement>` is the primary mechanism for **managing versions, scopes, and certain dependency attributes applied when referenced**. It typically lives in a parent POM when multiple modules share inheritance.

### 7.1. Fundamental Rules

In the **parent POM**:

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

In a **child POM** with a valid `<parent>` relationship:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

Maven uses the managed version (`3.14.0`) for the dependency that the child **actually declares**. If a module does not need Commons Lang and does not declare the dependency, merely having the parent manage the version **does not mean that module automatically pulls Commons Lang onto its classpath**.

The difference:

| Location | Manages Versions? | Automatically Adds Dependency to Project? |
| --- | --- | --- |
| `<dependencies>` | Can declare direct versions | **Yes**, when the dependency is valid and scope applies |
| `<dependencyManagement>` | **Yes** | **No** |
| `<properties>` | Only provides values that can be referenced | **No** |
| `<build><pluginManagement>` | Manages Maven plugins | **Does not manage project dependencies** |

Do not put Commons Lang into the parent's `<dependencies>` just to "manage the version". Regular dependencies in a parent's `dependencies` are **inherited** by every child, including modules that do not need that library. Putting the version in parent `dependencyManagement`, while each child selects the libraries it actually uses, is a much cleaner design.

### 7.2. The Parent Can Both Manage and Use a Property

Example:

~~~xml
<properties>
    <commons.lang3.version>3.14.0</commons.lang3.version>
</properties>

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

When you want to change the version for all child modules **using this managed dependency**, you edit **one property value** and rebuild/retest the modules. The parent lets all children receive the same version policy, provided they actually declare the dependency and do not override it with their own version/management.

## 8. Second Example: Parent Manages the Version, Child Declares Dependency Without Version

To test real inheritance, create a **separate project** `managed-demo`. The Java source and test are reused from `version-demo`, placed under `app/src`.

### 8.1. Directory Tree

~~~text
managed-demo/
├── pom.xml                     # parent + aggregator
└── app/
    ├── pom.xml                 # child jar project
    └── src/
        ├── main/java/vn/example/version/App.java
        └── test/java/vn/example/version/AppTest.java
~~~

Copy the exact contents of `App.java` and `AppTest.java` from Sections 4.3–4.4 into **the two new paths**. This is a reorganization of sources, not a different program.

### 8.2. Complete Parent POM: `managed-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>version-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <commons.lang3.version>3.14.0</commons.lang3.version>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>${commons.lang3.version}</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.jupiter.version}</version>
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

The parent here performs two roles:

- **Aggregator** via `<modules><module>app</module></modules>` to build parent and app in the reactor.
- **Parent POM** via the `<parent>` relationship that `app/pom.xml` will declare.

Note: `<modules>` **does not automatically cause a child to inherit**. If app did not declare `<parent>`, it would not receive the parent's `dependencyManagement` simply by being listed in the reactor.

Two distinct management structures:

- `dependencyManagement` manages **application dependencies**, such as Commons Lang/JUnit.
- `pluginManagement` manages **build plugins** such as Compiler/Surefire/Dependency Plugin. It does not replace `dependencyManagement` and does not automatically execute an arbitrary plugin goal simply because the plugin appears in the management section.

### 8.3. Complete Child POM: `managed-demo/app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>version-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>version-demo</artifactId>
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

Maven uses:

- `vn.example:version-parent:1.0.0` to resolve the parent POM.
- `commons-lang3` version `3.14.0` (via parent property and dependencyManagement).
- `junit-jupiter` version `5.11.4` via parent management; `scope=test` from the child itself.
- Compiler/Surefire/JAR plugin versions from parent pluginManagement when those plugins are triggered by the default lifecycle of `jar` packaging.
- Dependency Plugin version `3.8.1` from parent pluginManagement, because the child declares the plugin and explicitly invokes the `copy-dependencies` goal.

**There is no `<version>` on either of the child's dependencies.** That is the most visible benefit of centralized management. Both dependencies still belong to app because they are declared in the child's `<dependencies>`.

### 8.4. Build and Run from the Reactor Root

From the `managed-demo` directory:

~~~bash
mvn -version
mvn clean package
mvn -pl :version-demo dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :version-demo dependency:copy-dependencies
~~~

`mvn clean package` from the reactor root builds the `packaging=pom` parent and then the `packaging=jar` app. The two commands with `-pl :version-demo` select the existing app module; this demo has only one child module, so `-am` is not needed.

Observe after building:

~~~text
managed-demo/
├── pom.xml
└── app/
    └── target/
        ├── classes/vn/example/version/App.class
        ├── test-classes/vn/example/version/AppTest.class
        ├── version-demo-1.0.0.jar
        └── runtime-libs/commons-lang3-3.14.0.jar
~~~

On Linux/macOS, from the **reactor root**:

~~~bash
java -cp "app/target/version-demo-1.0.0.jar:app/target/runtime-libs/*" vn.example.version.App
~~~

On Windows:

~~~bat
java -cp "app\target\version-demo-1.0.0.jar;app\target\runtime-libs\*" vn.example.version.App
~~~

Exact stdout:

~~~text
Maven BUILD
~~~

Both the direct-version project and the centrally managed project produce the same result because they share the same Java source, Commons Lang version, and runtime classpath assembly. The difference lies in **where the version is defined and how multiple modules can share the same rule**.

### 8.5. Upgrade the Version from One Place

In `managed-demo/pom.xml`, change just the property:

~~~xml
<commons.lang3.version>3.17.0</commons.lang3.version>
~~~

Then re-run:

~~~bash
mvn clean package
mvn -pl :version-demo dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :version-demo dependency:copy-dependencies
~~~

The expected version in the tree is `3.17.0`, and in `runtime-libs` it is `commons-lang3-3.17.0.jar`. The child POM **needs no version edits**. `AppTest` must PASS, and the program still prints:

~~~text
Maven BUILD
~~~

If you later add more child modules with `<parent>version-parent</parent>` and declare Commons Lang **without their own version**, they can receive the same managed version. You must still test all affected modules; changing a central property has a wider blast radius than a single direct dependency line.

## 9. What Takes Precedence When Both a Direct Version and dependencyManagement Exist?

Understanding precedence avoids the "parent always wins" mindset. Maven combines multiple mechanisms: direct declarations, management, mediation, and POM inheritance.

### 9.1. A Direct Dependency Declares Its Own Version

Suppose the parent manages Commons Lang `3.14.0`, yet the child writes:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
~~~

The child **explicitly declared a direct version**. For that direct dependency, the version declared in the child is normally used instead of the version managed by the parent. Do not expect the parent's `dependencyManagement` to force the child back to `3.14.0` when the child has an explicit version declaration.

This is a valid override technique if a module needs a reviewed exception. However, if the organization enforces a policy that "every module must use 3.14.0", a child with its own version could violate that policy; use automated checks rather than merely trusting parent management.

### 9.2. Child Has Its Own dependencyManagement

Parent:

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

If the child also has `dependencyManagement` for the same coordinates at `3.17.0` and the actual dependency omits `<version>`, when Maven merges the model, the management declaration **in the current POM** takes precedence over the parent's inherited `dependencyManagement` for the same entry. The resulting managed version in the child will be `3.17.0`.

### 9.3. Managed Versions and Transitive Mediation

Suppose application `A` pulls library `D` through two branches:

~~~text
A
├── B:1.0 ──> D:1.0
└── C:1.0 ──> D:2.0
~~~

Without managing `D`, nearest-definition and branch order can decide. However, if `A` declares `D:2.0` in `dependencyManagement`, Maven can control the version of `D` chosen in **transitive dependencies**, rather than relying solely on mediation.

This management section **does not add a new dependency on its own** if the graph does not require `D` at all. It is a rule applied when Maven encounters a matching entry. Summary table:

| Case | Which Version Governs? |
| --- | --- |
| Current POM declares a direct dependency with an explicit version | The directly declared version, per dependency resolution and valid constraints |
| Direct dependency omits version, effective `dependencyManagement` exists | The managed version |
| Transitive dependency has multiple versions, management exists in current project | Management applies per Maven rules and generally takes precedence over mediation |
| Transitive dependency has multiple versions, no management | Nearest definition; if equal depth, declaration encountered first |
| Child has its own management and parent manages the same entry | Child management generally takes precedence after model merge |
| No dependency in the graph, only management | No JAR is automatically added |

**Use `dependency:tree` to verify real cases.** The table above covers the basic mechanisms; version ranges, classifiers/types, scopes, exclusions, BOM imports, or complex parent chains can make results differ from guesses based on a single POM snippet.

## 10. Using a BOM to Manage an Entire Group of Library Versions

### 10.1. What Is a BOM?

A **BOM (Bill of Materials)** in Maven is a POM primarily collecting dependency management entries, especially useful when a framework or library family needs multiple modules at **mutually compatible versions**.

You can **import** a BOM from an independent project without turning it into a parent POM. This matters because a Maven project can have only one direct `<parent>`, yet it can import valid BOMs inside `dependencyManagement`.

Maven 3 import syntax:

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

In a POM using the BOM, you still declare actual dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

When the BOM manages the matching entry, `junit-jupiter` does not need its own version. Even so, **a BOM does not automatically add JUnit to the project**. Modules receive only the dependencies they declare (or pull in via the transitive graph under normal rules).

### 10.2. How Does a BOM Differ from a Parent POM?

| Parent POM | BOM Import |
| --- | --- |
| Child declares `<parent>`; only one direct parent allowed | Imported inside `dependencyManagement`; multiple BOMs can be combined |
| Can pass properties, pluginManagement, build config, dependencyManagement, etc. | Primarily brings managed dependency entries into the importing POM |
| Suited for organizing shared builds across a team's modules | Suited for keeping versions aligned across a library/framework family |
| Can simultaneously be a `<modules>` aggregator | Does not act as an aggregator or parent for the importing project |
| Can contain pluginManagement | A BOM import does not replace pluginManagement |

A common architecture is **an organization parent POM managing Maven plugins and build standards**, while importing one or more BOMs to manage framework versions. Each child declares only the dependencies it actually uses.

### 10.3. Importing Multiple BOMs with Overlapping Entries

If two imported BOMs manage the same coordinates, both import order and whether an explicit management entry already exists in the importing POM matter. In Maven 3, **when imported BOMs manage the same coordinates, the BOM declared first usually wins** for the overlapping entry, unless explicit management/override rules take precedence.

Therefore, do not import multiple overlapping BOMs and assume "the newest BOM wins". When a specific organization-approved version is needed, use explicit `dependencyManagement` in the importing POM/parent at the right level, and verify via effective POM + resolved tree.

### 10.4. Do Not Confuse BOM Import with a Normal pom Dependency

Only `<type>pom</type>` and `<scope>import</scope>` **inside `dependencyManagement`** produce BOM import behavior for managed entries. Putting a POM dependency with `scope=compile` in `<dependencies>` does not manage versions like a BOM.

In `managed-demo`, replacing the parent's direct JUnit management with the JUnit BOM is a **separate refactoring option**, not something you must apply simultaneously just to learn how to upgrade Commons Lang. If both a BOM and an explicit entry exist for the same artifact, verify which entry wins under management and model-merge rules.

## 11. Do Not Confuse Project Version, Dependency Version, and Plugin Version

A POM contains multiple `<version>` tags:

~~~xml
<project>
    <!-- ... -->
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The snippet above illustrates separate locations:

- `project.version=1.0.0`: version of the **application artifact** `vn.example:version-demo`.
- `commons-lang3` `<version>3.17.0</version>` in dependencies: version of the **application library**.
- `maven-compiler-plugin` `<version>3.14.1</version>`: version of a **build tool**, not Commons Lang.
- `junit-jupiter` version `5.11.4`: version of the test library.

**Note:** the `<project>` snippet with `<!-- ... -->` illustrates placement and is **not a complete POM**. Run the intact examples in Section 4 or 8 rather than copying a snippet as a standalone project.

### 11.1. dependencyManagement Does Not Manage Plugin Transitive Dependencies

Maven documentation explicitly states: a project's `dependencyManagement` **does not apply to transitive dependencies of Maven plugins**. For instance, managing `commons-lang3` in your project does not mean a Maven plugin that happens to depend on Commons Lang will use that version.

To control **plugin versions**, use `pluginManagement` or `build/plugins` with explicit versions. When you need to change a dependency inside a plugin, that falls under **plugin configuration/dependencies**, distinct from project dependencies, and requires consulting that plugin's documentation.

### 11.2. Changing project.version Is Not Upgrading Dependencies

Changing `project.version` only changes the released version of the application artifact; it **does not upgrade** third-party library versions. If a dependency is declared with `${project.version}` to reference a sibling module in the same reactor, it changes along with the application version — but never apply that formula indiscriminately to Commons Lang/JUnit.

In multi-module projects, changing `project.version` may also require updating `<parent><version>` and inter-module dependencies; use an organization-standardized release/versioning workflow.

## 12. How to Verify Which Version Maven Actually Selected

A version resolution debugging workflow should rely on **three sources of evidence**: the effective POM, the resolved dependency tree, and tests/runtime.

### 12.1. Reading the Dependency Tree

In a single project:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

In a reactor containing app:

~~~bash
mvn -pl :version-demo dependency:tree
mvn -pl :version-demo dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

Nodes display resolved versions and scopes, e.g.:

~~~text
org.apache.commons:commons-lang3:jar:3.17.0:compile
~~~

For conflicts, the Maven Dependency Plugin can support verbose/omitted output depending on the goal and plugin version. Do not read a few log lines and guess the entire mediation; inspect the full graph and check the plugin goal version in use.

### 12.2. Reading the Effective POM

~~~bash
mvn help:effective-pom
mvn -pl :version-demo help:effective-pom
~~~

The effective POM shows `dependencyManagement`, `dependencies`, `properties`, parent, and profiles merged together. To trace the origin of declarations, Help Plugin has a verbose mode:

~~~bash
mvn -pl :version-demo help:effective-pom -Dverbose
~~~

Look for `<commons.lang3.version>` and the `org.apache.commons:commons-lang3` entries in both management and dependencies of **the right module**.

An effective POM showing your desired version is **not enough on its own to prove** the resolved graph and runtime classpath; `dependency:tree` is an indispensable complementary check.

### 12.3. Inspecting Resolved Artifacts at Runtime

In the example:

~~~bash
mvn clean package
mvn dependency:copy-dependencies
~~~

Inspect `target/runtime-libs` to confirm the Commons Lang JAR has the right version. Then run `java -cp` against **the newly populated `runtime-libs` directory**, without mixing a 3.14.0 JAR from an earlier run with 3.17.0.

When a project uses Shade, WAR, Spring Boot packaging, Docker, or an application server, inspect **the distribution actually loaded by the deployed process**, not just the artifact in the local Maven repository.

### 12.4. Checking for Version Drift from SNAPSHOTs and Ranges

In stable release builds, avoid wide version ranges or unmanaged SNAPSHOTs, because the same POM can resolve different contents depending on time/repository state.

Example range:

~~~xml
<version>[3.14.0,4.0.0)</version>
~~~

This is a request to select a version within a range, **not pinning a single version**. Nor does it replace API/compatibility evaluation. Avoid `LATEST`/`RELEASE` from legacy examples that are unsuitable for modern Maven. For traceable releases, record the actual resolved versions and released artifacts.

`-U` tells Maven to recheck updated metadata/SNAPSHOTs, which does not mean "force the newest version of every dependency". `mvn clean` only cleans output under `target`, not Maven's dependency cache.

## 13. Safe Version Changes in Multi-Module Projects: Recommended Workflow

### Step 1 — Define the Scope of the Version Change

Explicitly record the **coordinates** `groupId:artifactId`, old version, and approved target version. For example:

~~~text
org.apache.commons:commons-lang3
3.14.0 -> 3.17.0
~~~

Do not find-and-replace the string `3.14.0` across the entire repo without checking context: that string may appear in docs, unrelated plugin versions, or dependencies with different coordinates.

### Step 2 — Identify Where the Version Comes From

Check the places that actually determine a project's version:

- `<dependencies><dependency><version>` in the module POM.
- Properties such as `<commons.lang3.version>`.
- `<dependencyManagement>` along the parent chain.
- Imported BOMs.
- Active effective profiles.
- Transitive dependency paths and mediation when no matching explicit/management entry exists.

When `<version>` looks missing in a child POM, **do not rush to add a version**; it may intentionally inherit the version from a parent/BOM.

### Step 3 — Pick One Appropriate Edit Point

| Situation | Where to Edit | What to Verify |
| --- | --- | --- |
| Standalone project, version declared in one place | Direct dependency `<version>` | Project runtime/tests |
| Multiple references to the same version in one model | `<properties>` and its references | Any places not using the property? |
| Multiple modules inheriting a common parent | Parent `dependencyManagement` or parent property | Are any modules overriding the version? |
| Multiple artifacts of the same framework must align | BOM version or BOM-importing dependencyManagement | Compatible version and entries managed by BOM |
| Only one module needs an exception | Child direct version or child dependencyManagement | Compatibility with other modules and policy |
| Version comes from a transitive dependency | Management in consuming project, or upgrade parent dependency appropriately | Does not break dependency graph/ABI |
| Build plugin needs an upgrade | `pluginManagement` or `build/plugins` | Plugin compatibility with Maven/JDK, not confused with project deps |

A simple rule: **change the version at the management source actually governing it**, instead of stacking overrides across multiple layers that make the next upgrade harder to control.

### Step 4 — Review the Diff and Run a Clean Build

At a minimum:

~~~bash
mvn clean verify
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

For large reactors, test all affected modules; many modules may require integration tests, contract tests, or runtime smoke tests. You can use `-pl`/`-am` to narrow scope during investigation, but before releasing, run build/QA through the official pipeline.

### Step 5 — Check API, Binary, and Runtime Behavior

A new version can:

- Change or remove APIs so code no longer compiles.
- Keep APIs compilable while altering runtime behavior, causing logic bugs.
- Pull different transitive dependencies, altering classes/methods available at runtime.
- Require a higher JDK/bytecode target.
- Change serialization, logging, encodings, or communication defaults.
- Patch a vulnerability while introducing a breaking change that must be handled.

Do not equate `mvn clean package` succeeding with the entire system being compatible. Read the library's release notes and run tests proportional to project risk.

### Step 6 — Finalize the Release and Traceability

Record the commit, new version, Maven/JDK versions, active profiles, resolved tree or appropriate build report, checksums of artifacts/distributions, and test results. If release artifacts are published to an immutable repository, never overwrite an already-released version with a build having different dependencies without changing the release identity.

Prefer building **one canonical artifact on CI**, storing it, and deploying that exact artifact rather than rebuilding the same version on multiple machines with different settings/profiles.

## 14. Dependency Mediation Does Not Replace Compatibility Rules

Resolving a version does not mean that version is the best choice. Maven selects according to model/graph rules; Maven does not infer compatibility across APIs.

### 14.1. Build-Time Errors

If application code imports a method removed in a new version:

~~~text
cannot find symbol
~~~

this proves the compile classpath does not supply the API being used. Inspect compiler logs, the resolved version, and release notes; you cannot claim "Maven broke the version" from this message alone.

### 14.2. Runtime Errors

If code compiled against one API yet the runtime classpath loads an incompatible version, errors can include:

~~~text
java.lang.NoSuchMethodError
java.lang.NoClassDefFoundError
java.lang.ClassNotFoundException
~~~

A missing JAR can also cause similar errors. Check the **actual classpath**, classloaders, dependency tree, packaging, and versions in the lib directory. Do not rush to add exclusions or change scopes before identifying which class is missing and why.

### 14.3. Dependency Convergence

A project can have two dependency paths to two different versions of the same artifact. Maven normally picks one final version via mediation, yet depending on two different versions can make team upgrades difficult.

The Maven Enforcer Plugin has **`dependencyConvergence`** and **`requireUpperBoundDeps`** rules to detect specific cases. Strict convergence rules can trigger many warnings/failures in large framework projects, so establish policies and reviewed exceptions rather than blindly enabling every rule without understanding it. These are supplementary checks, **not replacements for `dependency:tree` and runtime testing**.

### 14.4. Exclusions and Optional

- `<exclusions>` can remove a transitive dependency along **a specific graph edge**. Excluding an artifact needed at runtime can cause `NoClassDefFoundError`.
- `<optional>true</optional>` marks a dependency as not automatically propagating downstream as a required dependency; it does **not** mean the artifact is safe to omit inside the project declaring it.
- When changing a version, prefer deliberate version management/selection; use exclusions only when **there is valid justification to remove the dependency**, not as a vague "version selector".

## 15. Real-World Scenario: Shared Version and Approved Exception

Suppose a company has a parent:

~~~text
company-parent
  dependencyManagement:
    commons-lang3 = 3.17.0
    junit-jupiter = 5.11.4
~~~

Modules:

~~~text
service-a
  dependencies:
    commons-lang3 (no version specified)
service-b
  dependencies:
    commons-lang3 (no version specified)
legacy-adapter
  dependencies:
    commons-lang3 = 3.14.0 (intentional override)
~~~

`service-a` and `service-b` receive the managed version `3.17.0`. `legacy-adapter` selects its own version for legacy compatibility. Without documenting the exception, a teammate might mistake it for a "forgotten" version and forcefully change it, causing bugs.

Good practice is to:

- Record the **technical reason** and approver of the exception in dependency management documentation or an internal issue.
- Set a timeline/condition for removing the exception rather than leaving it indefinitely.
- Have CI check the resolved trees of critical modules.
- Test both shared-version modules and the legacy module after updating the parent.
- Never assume two modules sharing a parent always have identical classpaths if one declares an explicit version or a separate profile.

This example is a **policy diagram**, not a complete POM. For runnable practice, use the code and POMs in Sections 4 and 8.

## 16. Common Errors and How to Handle Them

| Symptom | Possible Cause | Appropriate Action |
| --- | --- | --- |
| Child declares dependency without `<version>` and Maven reports missing version | No effective managed entry; parent/BOM not resolved or coordinates do not match | Check `<parent>`, dependencyManagement, `type/classifier`, and effective POM |
| Bumped property in parent, yet resolved tree still shows old version | Child direct override or different child management/BOM/profile | Inspect effective POM of the right module; remove unintended overrides |
| `dependencyManagement` has Commons Lang, yet module lacks the library | Management does not add dependencies automatically | Declare the actual dependency in `<dependencies>` of the needing module |
| Two transitive branches request two versions | Nearest-definition or management is selecting one version | Inspect dependency tree and manage version appropriately |
| Maven selects a different version after reordering dependencies | Equal-depth paths; first declared wins | Declare an explicit managed version; do not rely on XML order |
| Updated `pluginManagement`, yet project dependency did not change | Plugin versions are separate from project dependencies | Edit `dependencyManagement` or `dependencies` appropriately |
| Imported a BOM, yet dependency is still missing | BOM only manages versions; does not add dependencies | Declare the actual dependency; confirm BOM was imported properly |
| BOM version has no effect on a specific entry | Explicit entry or another BOM takes precedence | Check management order and effective POM |
| Tests pass, yet runtime throws `NoSuchMethodError` | Runtime JAR differs from compile or binary API incompatibility | Inspect distribution/classpath, transitive conflicts, and run smoke tests |
| `-Dcommons.lang3.version` on CI produces a different build from developer | Environment-driven property override | Remove hidden overrides or record build parameters and control releases |
| Using SNAPSHOTs/ranges causes builds to vary by day | Dynamic dependency resolution or changing repository metadata | Pin release versions and record resolved metadata |
| `runtime-libs` directory contains both versions | Did not clean after changing dependency, or packaging copied stale files | Clean project outputs, rebuild/re-copy, and inspect actual files |
| `mvn dependency:tree` fails unable to download plugin | Repository, mirror, proxy, or Maven Dependency Plugin not cached | Distinguish plugin download errors from graph errors; check settings |
| CI uses a different JDK than developer machine | Library requires different Java version/bytecode or different profiles activate | Pin JDK/Maven, check toolchains and active profiles |
| Edited only the app version to "upgrade Commons Lang" | Mistakenly changed `project.version` | Distinguish application, dependency, and plugin version coordinates |
| Maven warns about duplicate dependency | Same `groupId:artifactId:type:classifier` declared multiple times in one POM | Consolidate into a single declaration with a clear version |
| Single-module build succeeds, yet reactor fails | Other modules use different versions or APIs | Run reactor QA and test downstream consumers |
| Direct version is present, yet child still fails to compile | Wrong scope, repo issue, removed API, or wrong classpath | Read the actual error and `dependency:tree` instead of blindly changing versions |

Whenever an error occurs, distinguish three layers:

1. **Model/configuration**: POM, parent, properties, BOM, profiles, and effective POM.
2. **Resolution/classpath**: dependency graph, selected version, scope, and actual JARs.
3. **Behavior**: compile, tests, runtime, and deployment packaging.

Fix at the right layer instead of repeatedly swapping versions without evidence.

## 17. End-of-Lesson Exercises

**Exercise A — Direct version.** Build `version-demo`, run `mvn clean verify`, and check that `dependency:tree` shows Commons Lang `3.14.0`. Run the program with `runtime-libs` and confirm `Maven BUILD`. Then change the direct dependency to `3.17.0`, run a clean build, and verify the resolved version changed.

**Exercise B — Property.** In the single POM, replace the literal version with `${commons.lang3.version}` and define the property in `<properties>`. Try changing the property and inspecting the effective POM. Explain the benefits and limitations of properties when there are multiple modules.

**Exercise C — DependencyManagement.** Create `managed-demo` from the two complete POMs and copy the source/test into `app`. Remove `<version>` from both child dependencies while keeping the managed entries in the parent. Run `mvn clean package` and `mvn -pl :version-demo dependency:tree`. Prove the library versions come from the parent.

**Exercise D — Local override.** In `managed-demo/app/pom.xml`, add `<version>3.17.0</version>` directly to Commons Lang in the child while the parent still manages `3.14.0`. Predict the resolved version, inspect the tree, then remove the override to return to centralized management.

**Exercise E — BOM.** Write a snippet importing `org.junit:junit-bom:5.11.4` in `dependencyManagement` and omit `<version>` on the actual JUnit dependency. Explain why without declaring it in `<dependencies>`, JUnit is not automatically added to the project.

**Exercise F — Mediation.** Given the graph `A → B → C → D:2.0` and `A → E → D:1.0`, predict the version of D without management. Then propose a declaration in `A/dependencyManagement` to control D's version explicitly.

**Exercise G — Build reproducibility.** One teammate builds with `-Dcommons.lang3.version=3.17.0` while another passes no flag. Explain why two builds can share the same application version yet produce different `runtime-libs`. Propose how CI should record parameters and actual artifacts.

**Exercise H — Upgrade review.** Write a checklist for a production version upgrade: coordinates, old/new versions, actual management source, effective POM, dependency tree, unit/integration tests, Java compatibility check, runtime smoke test, release notes, and provenance.

You have completed this lesson when you can **choose the right edit point** to change a dependency version, explain the differences among *direct declaration*, *property*, *dependencyManagement*, and *BOM*, and **prove with Maven output** that the expected version was selected rather than just looking at one line of XML.

## 18. Official Apache Maven Documentation and Version Sources

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): direct/transitive dependencies, nearest-definition, management precedence, and BOMs.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `dependencies`, `dependencyManagement`, properties, parent, pluginManagement, and version requirements.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor, aggregation, and inter-module dependency graphs.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved dependency tree and the `includes` filter.
- [Apache Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): `includeScope` and `outputDirectory`.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing POM configuration after merge/inheritance.
- [Maven Central — Commons Lang 3.14.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.14.0) and [3.17.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.17.0): coordinates of the two library versions used in this lesson.
- [Maven Central — JUnit Jupiter 5.11.4](https://central.sonatype.com/artifact/org.junit.jupiter/junit-jupiter/5.11.4): test dependency and corresponding JUnit BOM.

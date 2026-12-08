# Managing versions, scopes, and exclusions for child modules in Maven

## 1. Goal: one shared dependency policy, many modules choosing their own dependencies

In a multi-module Maven project, modules often use related libraries for different purposes: one module compiles application code, one handles text processing, and one only needs JUnit for testing. If each `pom.xml` copies versions, scopes, and exclusions on its own, the project easily drifts: the same library ends up with multiple versions, test frameworks leak into runtime, or an unwanted transitive dependency reappears in another module.

Maven provides `<dependencyManagement>` to **manage dependency metadata in one place**, typically a parent POM or a BOM (Bill of Materials). The information that can be managed includes:

- **Version:** chooses the library version the project wants to use, both when a module declares a dependency without `<version>` and in certain transitive dependency cases.
- **Scope:** supplies default scopes such as `compile`, `test`, or `runtime` when a dependency is selected, thereby affecting the classpath.
- **Exclusions:** removes a **transitive** dependency along a specific dependency path when you know exactly what to exclude and why.
- **Type/classifier and related metadata:** parts of the dependency key and associated resolution settings.

Important distinction:

> `dependencyManagement` **does not automatically add JARs to a project**. A child module must declare a dependency **inside `<dependencies>`** if the module's source code or runtime actually uses it.

For example, the parent may manage `org.apache.commons:commons-text:1.13.1`, yet a module that does not declare Commons Text will not automatically have Commons Text on its classpath just because it inherits from the parent. This is a **selection-management** mechanism, not a mechanism that **pulls in every dependency**.

This lesson focuses on **how to use a parent/BOM to manage versions, scopes, and exclusions for child modules**, how child modules consume or override that management, and how to verify what takes effect using Maven commands. Examples apply to the common Maven 4.0.0 POM model and Maven 3.9.x; Maven 4 adds additional project-management capabilities, so check documentation matching the version you use.

## 2. Three layers to keep separate: managing, declaring, and resolving dependencies

Distinguish three places/stages:

~~~text
(1) Parent POM or BOM
    <dependencyManagement>
        version / scope / exclusions rules
    </dependencyManagement>
                    |
       inheritance or BOM import
                    v
(2) Child POM: module A, B, C...
    <dependencies>
        only the dependencies the module actually needs
    </dependencies>
                    |
                    v
(3) Maven dependency resolution
    - apply effective dependency management
    - evaluate scope, optional, exclusions, mediation
    - build compile / test / runtime classpaths
                    |
                    v
       build, test, and run the application
~~~

**Layer 1 does not replace layer 2.** A parent may manage JUnit, yet only modules with JUnit tests need a JUnit dependency with test scope. **Layer 2 is not enough to determine layer 3**, because Maven also processes transitive dependencies, version mediation, active profiles, and overrides in the child POM.

Basic example in the parent:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Child needing JUnit:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
~~~

When the child inherits the parent properly, Maven uses JUnit `5.11.4` with scope `test`. If the child has no JUnit `<dependency>` and no other dependency pulls it in, there is no reason for JUnit to appear on the test classpath from the management table alone.

The XML snippets above are **configuration fragments placed inside `<project>`**, not complete POM files.

## 3. How does a Parent POM share dependencyManagement?

A typical parent POM has `<packaging>pom</packaging>`, a set of shared configuration properties, and a list of managed dependencies:

~~~xml
<groupId>org.example.training</groupId>
<artifactId>training-parent</artifactId>
<version>1.0.0</version>
<packaging>pom</packaging>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is a **fragment of a parent POM**, not sufficient to build on its own. A child project declares:

~~~xml
<parent>
    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
</parent>
<artifactId>text-core</artifactId>
~~~

The child usually inherits the parent's `groupId` and `version` if not declared separately, while `artifactId` is the child's own identifier. The child also inherits dependency management to use when declaring dependencies.

**Parent inheritance and aggregation are two different relationships:**

- The child declares `<parent>` to **inherit configuration**.
- The parent or aggregator declares `<modules>` so the **Maven reactor knows which projects to build**.
- Having two modules in the same `<modules>` list **does not automatically place classes from one module onto the other module's classpath**. A regular dependency between the two artifacts is needed.
- A parent POM can be published to a repository and inherited by independent projects; they do not have to live in the same filesystem tree.
- A BOM also has `packaging=pom`, but **BOM import** only imports dependency management entries; it does not implicitly inherit plugin configuration or most metadata the way `<parent>` does.

## 4. Managing versions: one version for modules A, B, and transitive dependencies

If the parent manages:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
~~~

then modules A/B, when declaring `commons-lang3` without a version, can receive version `3.17.0` via effective dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

Another benefit: dependency management can also affect **transitive dependencies** in the project dependency graph. If `commons-text` requires `commons-lang3`, Maven can use the managed version rather than picking a version based only on the shortest graph path.

However:

1. **Version management does not download every managed library.** It only decides metadata when an artifact is requested through a valid dependency graph.
2. **Version management does not guarantee binary compatibility.** Forcing a version that is too old when an upstream library requires newer APIs can cause `NoSuchMethodError` or linkage errors at runtime.
3. **A dependency declaring a specific version right in the child can override the managed version applied to that declaration**; inspect the effective POM and graph to know the outcome.
4. **Dependency management in the child takes precedence over version management inherited from the parent** for a matching entry; with multiple BOM imports, order and local management also matter.
5. **Project dependency management does not manage dependencies inside the plugin realm.** To change a plugin's JAR version, use appropriate plugin/plugin-dependencies configuration rather than expecting the app's `<dependencyManagement>` to alter plugin internals.
6. Having every module use managed versions **is not a dependency lockfile** in the sense of freezing the entire graph. Plugins, repositories, ranges, snapshots, and the runtime environment still require control.

For fast-changing libraries, manage version sets deliberately and check advisories/compatibility before upgrading; the versions in the examples below are published illustrative versions, not instructions on choosing the latest production version.

## 5. Managing scopes: compile, test, runtime, and child overrides

Scope determines which classpaths a dependency appears on and how it propagates transitively.

| Scope | Effect within a module | Common example |
| --- | --- | --- |
| `compile` | Present on compile, runtime, and test classpaths; default if omitted. | APIs imported by `src/main/java`. |
| `test` | Only needed to compile/run tests; excluded from the application's main runtime. | JUnit, test helpers. |
| `runtime` | Not on main compile; present at runtime and test. | Dynamically loaded JDBC drivers. |
| `provided` | On compile/test; runtime environment is expected to supply it; excluded from standard Maven-selected runtime classpath. | Servlet API provided by a container environment. |
| `system` | Relies on a local JAR and `systemPath`; discouraged. | Legacy specialized setups. |
| `import` | Not a module classpath scope; only for `type=pom` inside `dependencyManagement`. | Importing a BOM. |

The parent can manage `test` scope for JUnit:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The child does not need to repeat it:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
~~~

When test code imports `org.junit.jupiter.api.Test`, JUnit is on the test classpath. However, `src/main/java` **does not** automatically get to import JUnit just because the dependency is managed in the parent.

**A child can declare a different explicit scope** if truly needed. For instance, if a library is managed as `compile` in the parent but a child **only** uses it in tests, the child can write `<scope>test</scope>` on its own dependency. The specific value in the child's declaration is used instead of the matching managed default, and it does not alter the scope in sibling modules.

Be careful not to change scopes merely as a temporary workaround:

- Main code using classes from a `test` dependency → usually wrong source placement or wrong scope.
- Main code directly importing APIs from a `runtime`-only dependency → compiler cannot find the class; consider `compile` scope or separating API and implementation.
- Using `provided` when the runtime does not actually supply the JAR → can fail at application runtime.

**Managed scope and transitive dependency scope** follow specific combination rules. Do not assume a scope declared in an indirect library's POM always stays unchanged on the application's final classpath.

## 6. Managing exclusions: removing one transitive path, not banning system-wide

**Exclusions** prevent Maven from pulling in a transitive artifact through **a specific dependency**. For example:

~~~text
text-core
  |
  +-- commons-text:1.13.1
        |
        +-- commons-lang3:3.17.0   <-- transitive from commons-text
~~~

In practice, Commons Text `1.13.1` declares Commons Lang `3.17.0` as a compile dependency. If a team wants to **explicitly manage the path that brings Commons Lang into the module**, it can exclude the branch through Commons Text and declare Lang directly:

~~~text
text-core
  |
  +-- commons-text:1.13.1
  |     |
  |     +-- commons-lang3   (EXCLUDED from this branch only)
  |
  +-- commons-lang3:3.17.0 (DIRECT, still on classpath)
~~~

In `<dependencyManagement>` of the parent:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-text</artifactId>
    <version>1.13.1</version>
    <exclusions>
        <exclusion>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

When a child module selects `commons-text` via `<dependencies>` and the managed exclusion applies, **the `commons-text → commons-lang3` path is removed**. If the child module also declares `commons-lang3` directly or another branch pulls it in, Lang **can still appear**. An exclusion is **not a global ban** and does not remove that artifact from every branch in the project.

**This example is mainly for learning syntax and semantics, not advice to always exclude Lang from Commons Text.** Because Commons Text actually uses Commons Lang in its implementation, excluding Lang without bringing it back through an appropriate dependency can cause runtime failures. Only use exclusions when there is a clear reason (conflict, redundant/unsafe artifact, alternative implementation) and after checking consequences; **do not randomly exclude dependencies needed upstream**.

Conditions for exclusions to take effect:

- Placed inside `<exclusions>` of the **relevant dependency**, either on the child declaration or in the applied managed dependency entry.
- `<exclusion>` specifies the **`groupId` and `artifactId`** of the artifact to block; do not put `version` inside an exclusion entry.
- Takes effect along the **dependency branch** to which the entry belongs, not across all paths.
- If another branch still pulls in the same artifact, that dependency can still appear on the final classpath.
- Exclusions do not affect internal JARs of Maven plugins unless the plugin's own configuration has a matching mechanism.

Use `dependency:tree` to identify the path pulling in the artifact **before** adding an exclusion, and re-run tree/tests/runtime afterward. For requirements to block an artifact across the entire graph (for example due to a security vulnerability), Maven Enforcer Plugin with `bannedDependencies` is a **check/build-fail** mechanism, while specific exclusions must still be applied on offending branches.

## 7. Shared management differs from direct declarations in parent dependencies

A common mistake is putting every organizational library into:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

**directly in the parent** and expecting modules to "opt in." Under Maven POM inheritance, the parent's `<dependencies>` are normally **inherited as real dependencies**. This can cause modules that do not need JUnit to still carry the JUnit dependency in their effective model.

If you want modules to choose for themselves, put it in:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

and only add the JUnit `<dependency>` in modules that actually have JUnit tests.

Using `<dependencies>` in the parent is **not always wrong**: if every module definitely needs the same dependency at the same scope, a team may intentionally inherit it. However, for a platform with diverse module types (Java library, web service, CLI tool, BOM, parent-only module), **`dependencyManagement` is usually the right place to manage consistently without forcing JARs onto every module**.

## 8. Complete example: parent managing version, scope, and exclusion for two Java 17 modules

The example below uses a **parent that is also an aggregator**; two modules `text-core` and `app` inherit from it. The Java 17 code uses Apache Commons Text/Commons Lang and JUnit Jupiter. The goal is a runnable project, not isolated XML snippets.

Coordinates confirmed to exist in Maven Central:

- `org.apache.commons:commons-text:1.13.1` (its POM pulls in `commons-lang3`).
- `org.apache.commons:commons-lang3:3.17.0`.
- `org.junit.jupiter:junit-jupiter:5.11.4`.

These are **fixed sample versions** for the lesson; in real usage check current version/JDK support and security policies.

~~~text
managed-deps-demo/
├── pom.xml                                # Parent + aggregator
├── text-core/
│   ├── pom.xml                            # Child 1: core library
│   └── src/
│       ├── main/java/org/example/core/GreetingFormatter.java
│       └── test/java/org/example/core/GreetingFormatterTest.java
└── app/
    ├── pom.xml                            # Child 2: CLI app
    └── src/main/java/org/example/app/Main.java
~~~

### 8.1. Complete Parent POM: managed-deps-demo/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>demo-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>text-core</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <!-- Version + scope + exclusion for library using Lang internally. -->
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-text</artifactId>
                <version>1.13.1</version>
                <scope>compile</scope>
                <exclusions>
                    <exclusion>
                        <groupId>org.apache.commons</groupId>
                        <artifactId>commons-lang3</artifactId>
                    </exclusion>
                </exclusions>
            </dependency>

            <!-- Keep Lang available via a deliberate direct dependency. -->
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
                <scope>compile</scope>
            </dependency>

            <!-- Tests only, not main runtime. -->
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>

            <!-- Inter-module dependency version. -->
            <dependency>
                <groupId>org.example.training</groupId>
                <artifactId>text-core</artifactId>
                <version>1.0.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

This is **a complete POM**. Points to examine:

1. The parent manages version/scope/exclusions for `commons-text`.
2. The parent manages `commons-lang3` separately rather than relying entirely on Commons Text's transitive branch.
3. The parent manages JUnit with test scope; it **does not** place JUnit in `project/dependencies` of the parent.
4. The parent manages the version of module `text-core` so `app` does not need to repeat the version.
5. `pluginManagement` manages Maven Compiler/Surefire versions. This is **plugin** management, not project dependency management.
6. `<modules>` tells the reactor to build `text-core` and `app`. It does not automatically create a project dependency between the two modules.
7. The parent has `packaging=pom`, while the two children omit packaging and thus default to `jar`.

### 8.2. Child 1: text-core/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.training</groupId>
        <artifactId>demo-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>text-core</artifactId>

    <dependencies>
        <!-- Commons Text is used directly by source. -->
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-text</artifactId>
        </dependency>

        <!-- Added directly because source/Commons Text still need Lang. -->
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>

        <!-- Only this module uses JUnit in its test sources. -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

The file above **deliberately omits** version/scope/exclusions on the three dependencies:

| Child-selected dependency | Managed result from parent |
| --- | --- |
| `commons-text` | `1.13.1`, `compile`, and exclusion of `commons-lang3` on the Commons Text branch. |
| `commons-lang3` | `3.17.0`, `compile`, **declared directly**, so it is not blocked by the exclusion on Commons Text's branch. |
| `junit-jupiter` | `5.11.4`, `test`. |

**Technical note:** Exclusions are not a reason to drop a dependency that a library or code still needs. In the sample, Lang is declared **directly** so both `GreetingFormatter` and Commons Text can still use Lang at runtime. This pattern is pedagogical for showing dependency paths; in a real project without conflicts, you normally do not need to exclude Lang from Commons Text when version management is already in place.

### 8.3. Java source of text-core

File `text-core/src/main/java/org/example/core/GreetingFormatter.java`:

~~~java
package org.example.core;

import java.util.Map;
import org.apache.commons.lang3.StringUtils;
import org.apache.commons.text.StringSubstitutor;

public final class GreetingFormatter {
    private GreetingFormatter() {
    }

    public static String greeting(String rawName) {
        String name = StringUtils.trimToEmpty(rawName);
        if (name.isEmpty()) {
            name = "guest";
        }
        return StringSubstitutor.replace(
                "Hello, ${name}!",
                Map.of("name", name)
        );
    }
}
~~~

Here:

- `Map` belongs to the Java Standard Library; no Maven dependency is needed.
- `StringUtils` belongs to Commons Lang; the module directly imports it and therefore has a direct `commons-lang3` dependency.
- `StringSubstitutor` belongs to Commons Text; the module directly imports it and therefore has a direct `commons-text` dependency.
- `StringUtils.trimToEmpty` trims whitespace at both ends of the string in the example; if the input is empty/null, `guest` is used.
- `StringSubstitutor.replace` substitutes `${name}` with the value in the map, so `greeting(" Maven ")` returns `Hello, Maven!`.

The code uses real APIs from the specified libraries. With JDK 17, `Map.of` and these APIs fit the example.

### 8.4. Unit test of text-core

File `text-core/src/test/java/org/example/core/GreetingFormatterTest.java`:

~~~java
package org.example.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingFormatterTest {
    @Test
    void formatsNamedAndDefaultGreeting() {
        assertEquals("Hello, Maven!", GreetingFormatter.greeting(" Maven "));
        assertEquals("Hello, guest!", GreetingFormatter.greeting("  "));
    }
}
~~~

There is **one test method** with two assertions. Because the test code imports `Test` and `Assertions`, `text-core` needs JUnit with test scope. Version and scope come from parent management; `app` does not need JUnit if it has no tests using JUnit.

### 8.5. Child 2: app/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.training</groupId>
        <artifactId>demo-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>demo-app</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.example.training</groupId>
            <artifactId>text-core</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

`app` declares `text-core` **directly** because the app code uses a class in that module. Version `1.0.0` is managed in the parent. `text-core` has compile dependencies on Commons Text/Lang, so when Maven resolves the graph normally, they can appear **transitively** in the app's runtime; there is no need to copy JARs manually into the project sources.

`app` does not directly import `StringUtils` or `StringSubstitutor`, so it does not need to declare those two libraries directly in its own POM; if in the future `app` starts importing their APIs, declare them in `app` rather than relying on transitive dependencies of `text-core`.

### 8.6. Java main of app

File `app/src/main/java/org/example/app/Main.java`:

~~~java
package org.example.app;

import org.example.core.GreetingFormatter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(GreetingFormatter.greeting(" Maven "));
        System.out.println(GreetingFormatter.greeting("   "));
    }
}
~~~

`Main` only imports one class from `text-core`. The dependency edge app → text-core is declared in `app/pom.xml`. Placing both modules in `<modules>` **without** this dependency in `app` would not allow `app` to compile against `text-core`'s class.

### 8.7. Build, test, and run commands

From the `managed-deps-demo/` root:

~~~bash
mvn -B -ntp clean install
~~~

`install` is chosen in the example so that `text-core`, `demo-app`, and the parent POM are installed into the **local Maven repository**, allowing subsequent commands run separately inside `app` to resolve the internal dependency. The reactor builds `text-core` before `app` because `app` depends on core. When uncached, Maven may need internet access to download plugins/JARs.

After building/installing succeeds, switch to the `app` module:

~~~bash
cd app
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
java -cp "target/classes:target/dependency/*" org.example.app.Main
~~~

The command above is for **Bash/Zsh** on Linux/macOS. On Windows PowerShell or CMD, use the corresponding Java command:

~~~text
java -cp "target\classes;target\dependency\*" org.example.app.Main
~~~

The `copy-dependencies` goal with `includeScope=runtime` collects effective dependencies needed at runtime, including `text-core`, Commons Text, and Commons Lang, without needing JUnit's test scope from `text-core`. The `java` command loads main code from `target/classes` and JARs from `target/dependency`.

**Exact stdout of the `java` command alone**, given exact files/code and a successful build:

~~~text
Hello, Maven!
Hello, guest!
~~~

Do not describe this stdout as the entire `mvn` log: the Maven build prints its own download/compile/test/package/install lines.

After the build, key output files can be observed:

~~~text
text-core/target/
├── classes/org/example/core/GreetingFormatter.class
├── test-classes/org/example/core/GreetingFormatterTest.class
├── surefire-reports/
│   └── TEST-org.example.core.GreetingFormatterTest.xml
└── text-core-1.0.0.jar

app/target/
├── classes/org/example/app/Main.class
├── demo-app-1.0.0.jar
└── dependency/
    ├── text-core-1.0.0.jar
    ├── commons-text-1.13.1.jar
    └── commons-lang3-3.17.0.jar
~~~

This tree is a **condensed illustration of key files**. Maven and plugins may generate additional reports, metadata, and other JAR files. Names in `target/dependency` assume runtime dependency resolution matches the sample POM with no outside overrides. Do not treat the illustrative tree as a substitute for inspecting the actual directory.

### 8.8. Verifying that management is active

From the root:

~~~bash
mvn -pl :text-core help:effective-pom
mvn -pl :text-core dependency:tree
mvn -pl :text-core dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn -pl :demo-app dependency:tree
~~~

In the effective POM of `text-core`, look for `commons-text` version `1.13.1`, the managed exclusion of Lang, Commons Lang version `3.17.0`, and JUnit scope `test`. In the dependency tree, Lang can show up directly under `text-core`; do not conclude the exclusion failed just because Lang still appears in the graph: `text-core` itself declared Lang directly.

Observing omitted/excluded paths fully may require corresponding goal/plugin options; **the default `dependency:tree` mainly shows the selected graph**, not always listing every removed edge explicitly.

If using a Maven Wrapper committed to the project, `mvn` can be replaced with `./mvnw` at the root on Unix/macOS or `.\mvnw.cmd` on Windows; the sample project does not generate a Wrapper on its own.

## 9. BOM import: shared management without needing the same parent

A Maven child can **have only one direct parent**, yet it can use **multiple BOMs** to import dependency management sets. A BOM is a POM artifact with `<packaging>pom</packaging>` that typically centralizes managed dependencies for a library ecosystem.

A minimal standalone BOM reusing the versions from the example (for instance named `training-bom/pom.xml`):

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.training</groupId>
    <artifactId>training-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-text</artifactId>
                <version>1.13.1</version>
                <scope>compile</scope>
                <exclusions>
                    <exclusion>
                        <groupId>org.apache.commons</groupId>
                        <artifactId>commons-lang3</artifactId>
                    </exclusion>
                </exclusions>
            </dependency>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

This BOM is a **separate example** and **not a third module to add to the runnable project in section 8**. To import it, the BOM artifact must be installed or published to a Maven repository accessible by the consuming project. Do not assume `org.example.training:training-bom:1.0.0` exists on Maven Central.

A project wanting to import the BOM places this inside `<dependencyManagement>`:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.training</groupId>
            <artifactId>training-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This snippet can sit inside **another parent** or inside a child wanting to use the BOM's version management. It **does not** put Commons Text, Lang, or JUnit on the project classpath; the module still selects actual dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-text</artifactId>
    </dependency>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

**BOM import is not equivalent to parent inheritance:**

- Imports the BOM's **dependencyManagement entries**.
- Does not automatically import `build/plugins`, `pluginManagement`, `repositories`, `profiles`, Java release, or other build settings as inheriting a parent does.
- A BOM can contribute version, managed scope, and managed exclusions of imported entries to effective dependency management.
- `scope=import` is only valid for POM dependencies inside `dependencyManagement`, not as a scope for importing JARs into compile/test.
- Do not use `<parent>` to "import one more BOM" if the child already has a parent and only wants the BOM's version table.

In large organizations, a common strategy is **parent manages build plugins/JDK/CI**, while **BOMs manage dependency version sets** shareable across projects that use different parents.

## 10. Multiple BOMs, parent, and child: precedence rules to verify

Complex systems may have:

~~~text
Configuration in child POM
    |
    +-- dependencyManagement explicitly declared in child
    +-- inherited parent dependencyManagement
    +-- imported BOM A
    +-- imported BOM B
    +-- child dependencies (may specify version/scope directly)
    +-- transitive dependency graph
~~~

Do not merely say "the last imported BOM always wins." Key rules to understand:

1. **A dependency declaration in a child specifying an explicit `<version>` or `<scope>`** can override the corresponding managed value for that dependency itself.
2. **An entry in the child's `dependencyManagement`** can override a matching entry in parent management for the child; effective management also depends on the matching key consisting of groupId/artifactId/type/classifier.
3. **An entry declared directly in the importing POM** takes precedence over a matching entry coming from a BOM import.
4. When **two imported BOMs** both manage the same key and the importing POM does not directly declare that key, per Maven's official example, **the BOM declared first** typically provides the selected entry.
5. **Dependency management takes precedence over nearest-definition mediation** when Maven determines the version of a transitive dependency within the project dependency graph.
6. **Project dependency management does not apply to transitive dependencies of plugins** in the effective POM, because the plugin realm is a separate environment.
7. If child/parent/profiles/BOMs span multiple layers and types/classifiers differ, do not infer from an artifactId name alone; inspect the effective POM, dependency tree, and relevant dependency entries.

Example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>platform-a-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>platform-b-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The coordinates `org.example:platform-a-bom` and `platform-b-bom` are **illustrative only** to explain import order; do not interpret them as real pre-existing BOMs. If both BOMs manage `org.example:shared-api` at different versions, importing BOM A first typically determines the chosen entry under the conditions stated above. When a specific version is needed, declare the entry explicitly in the importing POM and verify the outcome.

**Do not use `<modules>` order or `-P` order to infer BOM version precedence.** Those are different mechanisms: reactor aggregation, profile selection, and dependency management merge.

## 11. How can exclusions in a child override or supplement?

A parent/BOM may set a managed exclusion for a dependency used across multiple modules. However, a module may need the very library that was excluded. How to handle it depends on the goal:

**Scenario A – The module does not use the excluded transitive artifact.** If the main dependency still works and does not need the extra JAR, the managed exclusion may be appropriate.

**Scenario B – The module directly uses the API of the excluded artifact.** The module should declare that artifact **directly** with an appropriate managed version/scope, like `text-core` in the section 8 example. An exclusion on the Commons Text branch does not block a direct Lang dependency.

**Scenario C – A module only wants to exclude a transitive artifact from a specific dependency.** The exclusion can be declared on the **child's own dependency**, instead of imposing that policy on all modules via the parent.

Example child POM snippet (independent of the runnable example in section 8):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.integrations</groupId>
        <artifactId>remote-client</artifactId>
        <version>1.0.0</version>
        <exclusions>
            <exclusion>
                <groupId>org.example.legacy</groupId>
                <artifactId>legacy-logger</artifactId>
            </exclusion>
        </exclusions>
    </dependency>
</dependencies>
~~~

These are **hypothetical coordinates**. This exclusion only blocks `legacy-logger` along the path from `remote-client`; if the artifact arrives from another dependency, that path must be evaluated separately. Do not automatically add a replacement if upstream needs its functionality without checking.

If a child needs to **completely replace the parent's managed exclusions** for the same dependency, do not assume adding an empty `<exclusions>` clears the entire inherited list. XML/model merging has its own rules; the reliable approach is to design management for common needs, place module-specific exclusions in the child when needed, inspect the effective POM/graph, and avoid overly aggressive global managed exclusions.

**Never use exclusions as a fix-all for version conflicts.** If the goal is to enforce a single version, try managing the version and checking compatibility; exclusions are only appropriate when you genuinely want to cut a dependency branch.

## 12. Migrating from an uncontrolled dependency graph to centralized management

Suppose there are two modules:

~~~text
module-a/
  pom.xml: commons-text:1.13.1
           junit-jupiter:5.11.4 test
module-b/
  pom.xml: commons-text:other version
           junit-jupiter:other version test
~~~

When unifying:

**Step 1 – Establish an intentional baseline.** Pick versions tested on the team's JDK/plugin stack; not necessarily the highest version found on an individual machine.

**Step 2 – Move shared versions to parent/BOM.** Declare managed entries in `dependencyManagement` with the versions/scopes/managed exclusions actually needed.

**Step 3 – Keep dependency declarations in each module.** Only remove repeated versions/scopes/exclusions once you are sure effective management is right. **Do not delete the dependency itself** in a module that uses the API: deleting it will cause missing JARs on the classpath.

**Step 4 – Verify scopes.** If JUnit is managed with test scope, make sure JUnit code lives under `src/test/java`. If a module uses a library at runtime, inspect the runtime classpath, not just test compilation.

**Step 5 – Verify exclusions.** Find the exact transitive path. Only centralize an exclusion if the policy holds for all relevant modules; if it is a localized need, place it on the module that requires it.

**Step 6 – Run a clean test/build.** You can run `mvn -B -ntp clean verify`, then check `dependency:tree` per module and run necessary integration tests.

**Step 7 – Upgrade versions deliberately.** Changing one version in the parent/BOM can affect many children, including modules that do not import that API directly but receive it transitively. Review the graph, API compatibility, security advisories, release notes, and full reactor test results.

## 13. Verification tools: effective-pom, dependency:tree, dependency:analyze

### 13.1. Viewing the effective POM

Commands:

~~~bash
mvn -pl :text-core help:effective-pom
mvn -pl :demo-app help:effective-pom
~~~

Shows the model after Maven processes the POM, parent, profiles, and managed declarations. In `text-core`, check:

- Commons Text `1.13.1`, compile scope, managed exclusion of Lang.
- Commons Lang `3.17.0` compile scope.
- JUnit Jupiter `5.11.4` test scope.
- Plugin versions managed in `pluginManagement`.

Note: **the effective POM does not always directly reflect all final decisions in the dependency graph**, especially transitive resolution and conflict mediation. Use the dependency tree as well.

### 13.2. Viewing each module's dependency tree

~~~bash
mvn -pl :text-core dependency:tree
mvn -pl :demo-app dependency:tree
mvn -pl :text-core dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

Check the scope of coverage:

- `text-core` has JUnit test and Commons Text/Lang compile.
- `demo-app` has `text-core` compile; Commons Text/Lang transitively needed for runtime.
- `demo-app` does not automatically receive `text-core`'s JUnit Jupiter because a module's `test` dependency **does not propagate to downstream projects** like a compile dependency.
- Excluding Lang on the Commons Text branch does not mean Lang disappears from `text-core`'s graph, because it has a direct declaration.

For newer plugin versions or aliases, the full group/artifact/version can be used:

~~~bash
mvn -pl :text-core org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

**Do not write reports from an imagined dependency tree**: actual output may differ due to parent/profiles, another platform BOM, settings, or cached/managed versions. Inspect the logs from the actual environment.

### 13.3. Analyzing "used undeclared" and "unused declared"

~~~bash
mvn -pl :text-core org.apache.maven.plugins:maven-dependency-plugin:3.8.1:analyze
~~~

The `dependency:analyze` goal can detect compiled code using a JAR not directly declared, or a declared dependency not observed in bytecode. However, it has limitations because reflection, service loading, annotation processing, resource-only dependencies, and runtime providers do not always show up in bytecode. **Do not automatically remove a dependency just because it is reported as "unused declared"**. Cross-check against actual runtime and tests.

### 13.4. Checking the runtime classpath when exclusions exist

To verify whether `demo-app` has all JARs needed to run, from the `app` directory after root `install`:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime-deps.txt
~~~

The file `runtime-deps.txt` lists effective dependency JAR paths (it does not include `target/classes` by default). Do not hard-code this file into Git because repository paths differ by machine/OS. Use `copy-dependencies` and the `java -cp` command from section 8 to observe real runtime behavior.

## 14. Dependency management and plugin management do not overlap

A parent POM can have both:

~~~xml
<dependencyManagement>
    <dependencies>
        <!-- Managed project dependencies: commons-text, JUnit... -->
    </dependencies>
</dependencyManagement>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is a **configuration fragment**. Distinction:

| Item | Managed target | What not to infer |
| --- | --- | --- |
| `dependencyManagement` | Project dependencies, their version/scope/exclusions. | Does not automatically add JARs to main code, test code, or the plugin realm. |
| `pluginManagement` | Maven plugins, versions/default configurations when a plugin is used. | Does not automatically execute an arbitrary plugin goal. |
| `build/plugins` | Plugins configured for the build, possibly with executions. | Does not turn plugin libraries into project dependencies. |
| `plugin/dependencies` | Extra JARs for a specific plugin's class realm. | Does not allow main sources to import classes from those JARs. |
| `project/dependencies` | **Real** dependencies of the project. | Does not directly govern the plugin realm. |

For example, the parent managing `maven-compiler-plugin:3.13.0` and Java release `17` is a build policy. Managing `junit-jupiter:5.11.4` test scope is a project dependency policy. **Both policies cooperate, but do not replace each other.**

## 15. Notes on BOM, scope, optional, and security

### 15.1. BOMs do not automatically import dependencies

A project may import a BOM managing hundreds of libraries while using only a few. Only dependencies declared directly by the module or received transitively through the graph enter the classpath. This lets a BOM centralize versions without bloating modules unnecessarily.

### 15.2. Scope in a BOM/parent is a managed default, not an absolute constraint

If a module needs a dependency only for tests, it can write `<scope>test</scope>` on the child declaration for that dependency. However, do not use `test` scope to "shrink production JARs" if main code actually imports its API; compilation will fail or runtime will miss classes.

### 15.3. Optional is not the same as exclusion

- `optional=true` on a dependency of a **published library** prevents that dependency from normally propagating automatically to consumers; consumers using that feature must declare it separately.
- `exclusions` on a **consumer's** dependency blocks a specific transitive branch designated by the consumer.
- `dependencyManagement` supplies managed defaults when an artifact is selected.

Do not use these three mechanisms interchangeably.

### 15.4. Do not use exclusion to mask a vulnerable artifact without verification

If a dependency has a security vulnerability, removing one transitive path may not remove all paths. Use `dependency:tree` to locate remaining branches containing the artifact and verify with policies such as Maven Enforcer `bannedDependencies` or organizational dependency vulnerability scanning tools. Changing versions/implementations may require API compatibility and runtime verification.

### 15.5. Do not hard-code secrets and repository credentials

POMs/BOMs are often committed or published. Do not put usernames/passwords/tokens inside `pom.xml`; use Maven `settings.xml` with proper credential mechanisms or secret managers/CI connections. Version management does not require placing credentials inside managed entries.

### 15.6. Upgrading parent/BOM affects many modules

Have a cross-check workflow: build the reactor, inspect dependency trees on representative modules, run integration tests, check runtime classpaths, and check compatibility. A small version change in a BOM can impact code not directly tested if the transitive dependency sits inside a complex framework.

## 16. Common mistakes in centralized management

| Symptom | Possible cause | How to check and fix |
| --- | --- | --- |
| Child fails to compile even though parent manages library version. | Only an entry in `dependencyManagement`; child has not declared the real dependency. | Add `<dependency>` to the child's `<dependencies>`. |
| JUnit appears in a module with no JUnit tests. | JUnit was declared in parent `dependencies` and inherited. | If children should opt in, move JUnit to `dependencyManagement`; assess impact on modules. |
| JUnit unexpectedly appears on app's runtime classpath. | Wrong scope chosen or dependency declared as compile in child/via another graph. | Check effective POM and dependency tree per module. |
| Child uses a different version than parent manages. | Child wrote explicit version, local management, or imported another BOM. | Compare dependency declaration, child/parent management, and import order. |
| BOM import succeeds but compiler plugin version does not change. | BOM imports dependency management, not plugin management. | Manage plugins via parent `pluginManagement` or plugin config. |
| `commons-lang3` remains in dependency tree despite exclusion from Commons Text. | Exclusion is per branch; module declares Lang directly or another branch pulls it in. | Inspect full graph; identify path instead of guessing from artifact name presence. |
| Application throws `NoClassDefFoundError` after excluding. | Excluded a transitive artifact still needed by upstream implementation. | Consider removing exclusion or declaring appropriate dependency; test runtime. |
| Managed version causes `NoSuchMethodError`. | Enforced version is API-incompatible with what another library uses. | Check dependency tree, minimum supported version, and compatibility. |
| `mvn -pl :demo-app package` fails due to missing `text-core`. | Dependent module not in repository or not built in the same reactor. | Run root `mvn install` or use `-am` to build dependency modules. |
| Child has `scope=test` dependency yet main code imports it. | Scope is wrong for main compilation. | Move code to test sources or choose appropriate dependency/scope. |
| Multiple BOMs managing one key produce unexpected version. | Import order and entries in importing POM/parent/child interact. | Check effective POM, trace duplicate entries, verify outcome. |
| Class error in a Maven plugin even though project dependencies are right. | Separate plugin realm; project dependency management does not affect plugin transitive graph. | Check plugin version, plugin dependencies, and stack trace. |
| Dependency analyzed as "unused" but removing it breaks runtime. | Reflection, JDBC driver, SPI, or dynamically loaded resource. | Check integration/runtime before removing dependency. |
| Parent POM cannot be resolved when running child alone. | Wrong `<parent>` coordinates, wrong `relativePath`, or parent not installed/published. | Check groupId/artifactId/version and Maven repo; build root when parent sources exist. |

**Debugging should start at the right module:** identify which module has source using the API → check the module's dependency declaration → check effective management → run dependency tree → test/verify runtime. Do not tweak exclusions across the parent en masse as a "quick fix" for every module.

## 17. Checklist for rolling out a multi-module dependency policy

- [ ] Each child declares **the direct dependencies it actually uses**, not relying solely on parent management.
- [ ] Parent/BOM manages **team-tested versions**, without copying versions into children unnecessarily.
- [ ] Shared scopes `test`/`runtime`/`compile` are chosen intentionally; children only override with good reason.
- [ ] Exclusions have **specific reasons and branches**, not mistaken for global bans.
- [ ] If excluding a JAR needed by upstream code, a suitable replacement dependency exists or runtime has been verified not to need it.
- [ ] Do not put dependencies meant only for a few modules into parent `<dependencies>` if modules should choose independently.
- [ ] BOM imports reside properly inside `dependencyManagement` with `type=pom` and `scope=import`.
- [ ] Parent inheritance and BOM import are kept distinct; BOMs do not manage plugin versions.
- [ ] If multiple BOMs share entries, check precedence rules, import order, and effective POM.
- [ ] Checked dependency trees of each key module, not only the parent's tree.
- [ ] Ran tests and actual runtime verification after changing scopes/exclusions.
- [ ] Built multi-module projects in proper order, using reactor `-am` or `install` if building a single child separately.
- [ ] Have an upgrade plan for parent/BOM, vulnerability scanning, and corresponding license checks.

## 18. Self-check questions

1. **Parent has `<dependencyManagement>` containing JUnit; do all modules automatically get JUnit?**  
   No. `dependencyManagement` only manages entries; a module must declare the dependency (or receive it through a valid transitive path) to put the JAR on the classpath.

2. **If parent manages JUnit with test scope, and child writes the dependency with only groupId/artifactId, what is the scope?**  
   Test scope will be applied per the matching management entry.

3. **What if child writes `<scope>compile</scope>` for a dependency managed as test scope in parent?**  
   The child is supplying an explicit scope; check the effective POM/graph rather than assuming parent scope always forces every child.

4. **Does excluding `commons-lang3` on Commons Text ban Lang across all modules?**  
   No. It removes Lang along the applied Commons Text branch; a direct Lang dependency or another path can still introduce Lang.

5. **Why does the sample still declare Commons Lang directly in text-core after excluding it from Commons Text?**  
   Because `text-core` source directly calls `StringUtils` and Commons Text may need Lang at runtime; the exclusion demonstrates per-branch control rather than removing Lang entirely from the project.

6. **Does importing a BOM with `scope=import` bring along compiler plugin versions?**  
   No. It imports dependency management; plugins must be managed via parent/`pluginManagement` or corresponding plugin configuration.

7. **If two BOMs both manage an artifact at two versions, does the last BOM always win?**  
   No. When the importing POM has not defined that entry itself, Maven lets the entry from the earlier-imported BOM be selected; check the effective model to confirm.

8. **Why is being in the same root `<modules>` insufficient for `app` to compile against `text-core` classes?**  
   Aggregation only tells the reactor which projects to build. `app/pom.xml` still needs a dependency on `text-core`.

9. **Does Maven project dependencyManagement change internal library versions of the Surefire Plugin?**  
   Not directly. Plugin dependencies belong to the plugin class realm; a separate management mechanism applies.

10. **Is a dependency with a managed version guaranteed compatible with every upstream library?**  
    No. Version management provides consistency, but does not replace binary compatibility checks, testing, and vulnerability review.

## 19. References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency management, scope, transitivity, BOM import, and precedence.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): POM structure, `dependencies`, `dependencyManagement`, and inheritance.
- [Apache Maven — Optional & Exclusion Dependencies](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html): exclusions per dependency edge, optional dependencies, and limitations.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor, inheritance vs aggregation, `-pl`, and `-am`.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): viewing the graph, effective versions, and scopes.
- [Apache Maven Dependency Plugin — dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html): detecting missing/unused dependencies from bytecode.
- [Apache Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): preparing JARs for runtime classpath.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): inspecting configuration after inheritance and profiles.
- [Maven Central — Commons Text 1.13.1 POM](https://central.sonatype.com/artifact/org.apache.commons/commons-text/1.13.1/jar): verifying that Commons Text depends on Commons Lang 3.17.0 in the example.

**Summary:** Parent POMs and BOMs help unify **versions, scopes, and exclusions**, yet **each module still has to select the dependencies it needs**. Exclusions **only remove a specific dependency branch**, not act as a graph-wide ban. When multiple layers of parent/BOM/child exist, use **effective POM**, **dependency tree**, and **runtime** testing to verify that the management policy takes effect properly rather than just reading a few lines of XML.

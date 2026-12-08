# Directly Declaring Libraries Used by Source Code in Maven

## 1. Objective: A Direct Dependency Is a Clear Project Contract

When Java code in `src/main/java` or `src/test/java` uses a class, interface, annotation, or API from a library outside the JDK, the Maven project needs an appropriate **dependency** so the compiler/test/runtime can locate that library. A key design principle is:

> **Any library whose API is directly used by a module's source code should be declared directly by that module in `<dependencies>`**, rather than relying accidentally on a transitive dependency of another library.

This principle does not mean declaring every JAR that appears in the dependency tree. Maven automatically resolves supporting libraries needed by declared dependencies. What you need to do is distinguish **APIs that your project's source code itself uses** from **APIs used internally inside another library**.

Key benefits:

1. **Accuracy:** the POM accurately describes the APIs the module depends on, rather than hiding real dependencies behind intermediate libraries.
2. **Stability during upgrades:** if an intermediate library drops or changes a transitive dependency, the module's build is less likely to break because the direct dependency remains.
3. **Easy auditing:** reviewers looking at `pom.xml` immediately see which first-level libraries, versions, and scopes the module uses.
4. **Control over scope and version:** the project actively chooses which APIs are needed at compile, test, or runtime instead of depending entirely on the transitive graph.
5. **Easier troubleshooting:** `dependency:tree` and `dependency:analyze` produce results closer to the design intent.

This rule is directly recommended in the [Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) documentation.

## 2. How Do Direct Dependencies and Transitive Dependencies Differ?

Suppose `app` declares library `library-b`, and `library-b`'s POM declares `library-c`:

~~~text
app (your Maven project)
  |
  +-- library-b           <-- DIRECT: declared by app in <dependencies>
        |
        +-- library-c     <-- TRANSITIVE: fetched by Maven from library-b's POM
~~~

If `app` only calls classes in `library-b` and does not itself import/call `library-c` APIs, declaring only `library-b` is usually sufficient. Maven will resolve `library-c` according to the dependency graph and scope.

However, if `App.java` contains:

~~~java
import org.example.libraryc.SomeClass;
~~~

then `app` **is using `library-c` directly**. Even if the compiler currently finds `SomeClass` via a transitive dependency, you should add `library-c` to `<dependencies>` of `app` itself:

~~~text
app
  |
  +-- library-b           <-- DIRECT
  |     |
  |     +-- library-c     <-- TRANSITIVE via library-b
  |
  +-- library-c           <-- ALSO DIRECT: because app's source uses C's API
~~~

Maven mediates the graph and selects the effective artifact/version; the diagram shows **two declaration relationships**, not that the classpath contains two copies of the same-named JAR.

If `library-b` later stops depending on `library-c`, `app`'s source code still has an explicit dependency path. Conversely, if the project relied solely on the old transitive dependency, upgrading `library-b` can cause a compile error `package ... does not exist` even though you did not edit `App.java`.

**Do not misunderstand:** Maven's transitive dependency mechanism is a proper and essential feature; we only avoid **relying on it to access APIs used directly by our own project's source code**.

## 3. Where Is a Direct Dependency Declared?

Regular dependencies belong inside `<project><dependencies>` in `pom.xml`:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.21.0</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
~~~

This is an **XML fragment** placed inside a valid POM, not a full POM. `commons-lang3` provides classes such as `org.apache.commons.lang3.StringUtils`. Version `3.21.0` is a specific release version for learning; the version used in a real project must be checked for compatibility and team update policies. `compile` is the default scope, so in this case `<scope>compile</scope>` can be omitted without changing the meaning.

Field meanings:

| Field | Role | When to Declare? |
| --- | --- | --- |
| `groupId` | Artifact publishing group, e.g., `org.apache.commons`. | Required for a dependency. |
| `artifactId` | Artifact name, e.g., `commons-lang3`. | Required for a dependency. |
| `version` | Resolved artifact version. | Needs an effective value; can be omitted in the dependency declaration if managed in `dependencyManagement`/BOM. |
| `scope` | Determines classpaths and transitivity. | Omit when using the default `compile`. |
| `type` | Artifact type, normally defaulting to `jar`. | Use when a different artifact type is needed. |
| `classifier` | Distinguishes an artifact variant with the same coordinates, e.g., `tests`. | Only when the library is published with that classifier and the project genuinely needs it. |
| `optional` | Marks optionality for transitive consumption by other projects. | Mainly important when **publishing a library**. |
| `exclusions` | Blocks an unwanted transitive dependency on a specific branch. | Use deliberately after inspecting the graph; does not replace declaring APIs you use. |

**A Java package is not Maven coordinates.** An import named `org.apache.commons.lang3.StringUtils` **does not** mean `groupId=org.apache.commons.lang3`. You must find dependency coordinates from the library's documentation, published POM, or a trusted repository.

Do not place application libraries in `<build><plugins>`: Maven plugins are build tools, not Java dependencies of application code. Nor should you place main application dependencies in `<plugin><dependencies>`, as that only alters **the plugin's classpath**.

## 4. Choosing the Right Scope for Where Source Code Uses a Library

Maven has primary scopes that determine which project classpaths a dependency joins:

| Scope | Valid Use Case | Typical Classpath |
| --- | --- | --- |
| `compile` (default) | `src/main/java` directly imports/calls the library's API. | Compile, runtime, and test; can propagate transitively per Maven rules. |
| `test` | `src/test/java` uses JUnit, Mockito, or test utilities unused by main code. | Test compile and test run; not on normal application compile/runtime classpaths. |
| `runtime` | Application needs the implementation at runtime without directly using its API at compile time (e.g., a JDBC driver loaded at runtime). | Runtime and test; not on the compile classpath. |
| `provided` | Main code needs the API at compile time, but the runtime/container will supply that library (e.g., Servlet API in certain containers). | Compile and test; not part of the runtime classpath Maven constructs for the project; does not propagate like a `compile` dependency. |
| `system` | JAR fetched from a local machine path. | Supported by Maven, but **not recommended** because builds are hard to reproduce; replace with a private artifact repository. |
| `import` | Imports a version management table from a BOM POM. | **Only used for `type=pom` dependencies inside `dependencyManagement`**, not a scope for source code library usage. |

Scopes also affect **transitivity**; the table above summarizes the module's own classpaths. Do not infer that every `compile`-scoped dependency in a library keeps the exact same scope when appearing indirectly in another project: Maven has scope combination rules.

Example of a module whose main code uses `StringUtils` and whose tests use JUnit's `@Test`:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.21.0</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Both are **direct dependencies** of the module, yet they serve **two different source sets** and receive different scopes.

**Note:** if main code imports `org.junit.jupiter.api.Test`, the error should not be fixed by mechanically changing `test` scope to `compile`. Check whether the test annotation/code was placed in `src/test/java` properly.

## 5. The Version Problem: Dependencies Can Be Managed Yet Still Require Direct Declaration

In multi-module organizations, a parent POM or BOM often manages versions centrally. This is a good practice to avoid repeating `<version>` multiple times; however, it **does not** mean child modules automatically use every managed dependency.

In the parent POM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.21.0</version>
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

In the child that uses both libraries:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
~~~

When the child properly inherits dependency management from the parent, the declarations above receive their respective versions; JUnit can also receive `test` scope from dependency management. **Key takeaway:** the child still declares them in `<dependencies>` to express **that it actually uses** both libraries. An entry appearing solely in `<dependencyManagement>` does not automatically add the JAR to the classpath.

If the child specifies an explicit version/scope itself, Maven applies the corresponding merge/override rules. Therefore, inspect `help:effective-pom` or `dependency:tree` to know the actual final version chosen, especially when multiple parents/profiles/BOMs interact.

### BOM Import Is Not a Parent Dependency

A BOM (*Bill of Materials*) is a POM specialized in supplying `dependencyManagement` entries. Syntax for importing a BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative configuration fragment**; the coordinates `org.example.platform:platform-bom:1.0.0` are only an example name, not an assertion that a public repository hosts that artifact. A BOM imports version management; **it neither automatically adds dependencies for use** nor brings the BOM's build/plugins into the POM like a parent. If a module imports APIs from a library managed by a BOM, the module still needs a direct dependency in `<dependencies>`.

## 6. Complete Example: Java 17 Directly Using Apache Commons Lang

The following example can be built with Maven on JDK 17+, containing:

- A **direct** application library: `org.apache.commons:commons-lang3` so code in `src/main/java` imports `StringUtils`.
- A **direct** test library: `org.junit.jupiter:junit-jupiter` for code in `src/test/java` importing `Test`/`Assertions`.
- Pinned Compiler Plugin and Surefire Plugin versions, making build/test behavior clear.
- An application run command with a **classpath containing the dependency**; not relying solely on `target/classes` when code needs a JAR outside the JDK.

Structure:

~~~text
direct-deps-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── org/example/TextApp.java
    └── test/
        └── java/
            └── org/example/TextAppTest.java
~~~

### 6.1. Complete `pom.xml` File

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>direct-deps-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- Main source imports org.apache.commons.lang3.StringUtils -->
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.21.0</version>
        </dependency>

        <!-- Test source imports org.junit.jupiter.api.Test/Assertions -->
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This project **does not need a separate Maven JAR Plugin declaration** to understand direct dependencies; `jar` packaging uses the standard Maven lifecycle. When running `package`, the main JAR typically contains the classes/resources compiled by the project, **not bundling all external libraries inside by default**. That is why running the program requires a classpath containing Commons Lang.

### 6.2. Java Source: `TextApp.java`

File `src/main/java/org/example/TextApp.java`:

~~~java
package org.example;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class TextApp {
    private TextApp() {
    }

    public static String normalize(String input) {
        if (StringUtils.isBlank(input)) {
            return "(empty)";
        }
        String trimmed = StringUtils.trim(input);
        return StringUtils.capitalize(trimmed.toLowerCase(Locale.ROOT));
    }

    public static void main(String[] args) {
        System.out.println("label=" + normalize("  MAVEN  "));
        System.out.println("blank=" + normalize("   "));
    }
}
~~~

Explanation:

- `java.util.Locale` belongs to the JDK and **needs no separate Maven dependency**.
- `org.apache.commons.lang3.StringUtils` belongs to Commons Lang, so `commons-lang3` must be **declared directly** in the POM.
- `StringUtils.isBlank("   ")` returns `true`, so the blank branch returns `(empty)`.
- `"  MAVEN  "` is trimmed → `MAVEN`, lowercased with `Locale.ROOT` → `maven`, capitalized → `Maven`.

The code uses real APIs from Commons Lang, Java 17, and the JDK standard library, not an imaginary placeholder class.

### 6.3. Test Source: `TextAppTest.java`

File `src/test/java/org/example/TextAppTest.java`:

~~~java
package org.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class TextAppTest {
    @Test
    void normalizesTextUsingCommonsLang() {
        assertEquals("Maven", TextApp.normalize("  MAVEN  "));
        assertEquals("(empty)", TextApp.normalize("   "));
    }
}
~~~

This test directly uses `org.junit.jupiter.api.Test` and `Assertions.assertEquals`, so JUnit must have a **direct dependency with `test` scope**. Test code can access `TextApp` and Commons Lang because the test classpath also receives the project's `compile` dependencies.

### 6.4. Building and Running Tests

On Linux/macOS, inside the directory containing `pom.xml`:

~~~bash
mvn -B -ntp clean verify
~~~

Provided the dependencies/plugins are available in repositories and environment conditions match, Maven compiles classes, runs **1 test method**, and packages the JAR. Key files:

~~~text
target/
├── classes/org/example/TextApp.class
├── test-classes/org/example/TextAppTest.class
├── surefire-reports/
│   ├── TEST-org.example.TextAppTest.xml
│   └── org.example.TextAppTest.txt
└── direct-deps-demo-1.0.0.jar
~~~

This is an **abbreviated** output tree; Maven may create additional directories/files. Test output is part of Maven logs, so no single fixed stdout is assigned to the whole `mvn` command.

### 6.5. Running `main` Properly: Putting Dependencies on the Classpath

**Do not only run**:

~~~bash
java -cp target/classes org.example.TextApp
~~~

This command can produce `NoClassDefFoundError: org/apache/commons/lang3/StringUtils` because the JVM running `TextApp` lacks the Commons Lang JAR on its classpath, even though `mvn compile` previously succeeded.

You can use the Maven Dependency Plugin to copy JARs needed for runtime into `target/dependency`:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
~~~

With the `copy-dependencies` goal, the `includeScope=runtime` filter includes **runtime and compile** dependencies, excluding libraries meant only for `test`/`provided`. This is Maven Dependency Plugin syntax; the options apply only to that goal. The first run may need to download the plugin.

On **Bash/Zsh**:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.TextApp
~~~

On **Windows PowerShell or CMD**:

~~~powershell
java -cp "target\classes;target\dependency\*" org.example.TextApp
~~~

In a classpath, `:` separates entries on Linux/macOS, while `;` is used on Windows. `*` in a classpath element is expanded by the Java launcher to include JARs in that directory; quote the entire classpath so the shell does not interpret special characters prematurely. Do not confuse classpath wildcards with Maven automatically creating a fat JAR.

**Exact stdout of the `java` command alone**, after building and copying dependencies successfully:

~~~text
label=Maven
blank=(empty)
~~~

The program is self-contained at the source level and runs when non-JDK dependencies are on the classpath. The output above does not require `java -jar` because the POM does not declare `Main-Class` in its manifest; `java -cp ... org.example.TextApp` provides full classpath information.

## 7. Why Shouldn't You "Piggyback" on Transitive Dependencies to Import Classes?

Suppose a project uses a JSON library. The JSON object-model API lives in one artifact, while the parser/streaming API lives in another artifact. When the object library pulls in the parser library, the project's source code might temporarily import both while declaring only the object artifact.

That is a dangerous situation if **your code directly calls the parser API**:

~~~text
app
  +-- json-object-lib          (direct)
        +-- json-parser-lib    (transitive)
~~~

If `App.java` imports a class from `json-parser-lib`, declare `json-parser-lib` directly. The object library may change the parser version, swap implementations, or stop using it in the future. Names in the diagram are only illustrative; to apply this to Jackson, Gson, or another library, look up the **actual artifact coordinates and version compatibility**, rather than guessing from package names.

When the graph changes, Maven may use **dependency mediation** to pick one version among multiple paths. A direct dependency usually has a shorter path than a transitive one, which also helps you express version intent more clearly. However, this **does not** replace centralized version management, binary compatibility checks, or dependency convergence.

Use `mvn dependency:tree` to observe:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

`dependency:tree` shows you the paths and effective scopes/versions. It **does not prove whether source code actually uses classes from those dependencies**; combine it with reading imports, source code, and analysis tools.

## 8. Using `dependency:analyze` to Detect "used undeclared" and "unused declared"

The Maven Dependency Plugin has the `dependency:analyze` goal; it inspects the project's bytecode to identify categories:

- **Used and declared**: project code uses the library's classes and the POM declares the corresponding dependency.
- **Used but undeclared**: project code uses classes from an artifact on the classpath, but the POM **does not declare it directly**; usually caused by using APIs of a transitive dependency.
- **Unused but declared**: a dependency is declared, yet bytecode analysis finds no direct code usage.

Command:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:analyze
~~~

This goal executes the necessary phases up to `test-compile` before analyzing. When binding analysis to the `verify` lifecycle phase where compilation already happened, consider `dependency:analyze-only` instead of running `analyze` as an arbitrary execution.

Example **illustrative warning output**, not guaranteed stdout from the Section 6 project:

~~~text
[WARNING] Used undeclared dependencies found:
[WARNING]    example:json-parser-lib:jar:1.0.0:compile
~~~

Meaning: your code may have used classes from `json-parser-lib` via a transitive dependency. Verify which artifact actually contains the class, then **add a direct dependency** with an appropriate version/scope and re-run the build.

### Bytecode Analysis Is Not Absolute Proof

`dependency:analyze` has limitations because it relies largely on class references in bytecode. It can produce false positives or miss cases such as:

- Libraries loaded solely via reflection or `Class.forName`.
- JDBC drivers, Java `ServiceLoader`/SPI, or runtime plugins selected by configuration names.
- Annotation processors/code generation or frameworks generating classes dynamically.
- Dependencies needed at runtime where code has no direct compile-time reference.
- Artifacts providing resources, native code, or features activated via configuration rather than Java imports.
- Certain metadata/test helpers not fully recognized by the analyzer.

Therefore, **do not delete a dependency solely because "unused declared" appears**. Before deleting, check runtime behavior, integration tests, resources/configuration, and deployment policies. You can configure the analyzer for justified exceptions, but do not turn it into a tool that ignores every warning.

## 9. Situations Requiring Direct Declaration Even Without Explicit Imports

The rule "if imported, declare directly" is an obvious criterion, yet **it is not the only necessary condition**. There are dependencies an application genuinely needs at runtime even though Java code does not import their specific APIs.

### 9.1. JDBC Drivers

Code may only use `java.sql.Connection` and `DriverManager` from the JDK. However, if the system connects to PostgreSQL over JDBC, the PostgreSQL driver is a runtime implementation that must be supplied via an appropriate dependency or container/classpath:

~~~xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
    <scope>runtime</scope>
</dependency>
~~~

This is a **concrete coordinate and version example**, not an implication that this exact version should be used for current production systems. Check advisories and compatibility. The project does not directly import driver classes, yet still needs the JAR at runtime so `DriverManager` finds the provider through the appropriate mechanism.

### 9.2. Logging Providers

Application code may import the `org.slf4j.Logger` API and directly declare `slf4j-api`. The logging backend (e.g., the implementation chosen for the runtime environment) may be a `runtime` dependency without source code importing backend classes. Do not remove the provider just because a bytecode tool flags it as "unused."

### 9.3. Annotation Processors or Code Generation

Annotations such as Lombok, MapStruct, Dagger, etc., may require separate processors in compiler configuration. Not every processor should be placed unrestricted in `compile` dependencies; Maven Compiler Plugin has mechanisms to configure processor paths or processor dependencies depending on version, and newer JDKs impose stricter rules on annotation processing. Read the documentation of **the processor itself and the compiler plugin** rather than guessing from annotation imports.

Conclusion: a dependency should be declared explicitly when **a module's source code or runtime operation** needs that artifact, while ensuring the **scope and delivery mechanism** match its purpose.

## 10. Place Dependencies in the Right Module, Not Just the Right Repository

In a multi-module project:

~~~text
root/pom.xml
├── common-utils/pom.xml
│   └── src/main/java/...
└── web-service/pom.xml
    └── src/main/java/...
~~~

If `common-utils` directly uses Commons Lang, declare `commons-lang3` in `common-utils/pom.xml`. If `web-service` also directly imports `StringUtils`, declare Commons Lang directly in **`web-service/pom.xml`**, even if it depends on `common-utils` and already sees Commons Lang transitively.

A parent POM can manage versions for all modules:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.21.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Each module using the API still declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

Having a parent with `<modules>` or sharing a reactor **does not automatically allow one module's code to access another module's dependencies**. POM inheritance, reactor aggregation, and project dependencies are **three different relationships**.

Per-module inspection commands:

~~~bash
mvn -pl :common-utils dependency:tree
mvn -pl :web-service dependency:tree
mvn -pl :web-service help:effective-pom
~~~

Module names are illustrative; to run these for real, matching artifactIds and reactor must exist. `-pl` selects the project Maven operates on. If a module needs upstream modules built as well, `-am` can be used when real dependency relationships exist in the reactor.

## 11. Version Mediation and Shortest Path

When two direct/indirect dependencies pull in the same artifact at different versions, Maven must select an effective version. A key principle in Maven 3 is **nearest definition**: the version on the dependency path closest to the root usually wins; at equal depth, declaration order may decide.

Conceptual example:

~~~text
app
  |-- lib-a:1.0
  |     \-- shared-lib:1.5
  |
  |-- lib-b:2.0
        \-- shared-lib:2.0
~~~

Both paths to `shared-lib` have the same depth, so you should not rely on accidental ordering to decide which API is used. If `app`'s source **directly uses `shared-lib`**, declare it directly with the desired version and verify compatibility:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>shared-lib</artifactId>
    <version>2.0</version>
</dependency>
~~~

`org.example:shared-lib` in this example is a **hypothetical coordinate** to illustrate mediation, not a verified artifact on public repositories.

**Declaring directly does not guarantee every transitive library will be compatible** with the version you pick. If `lib-a` only runs with `shared-lib:1.5`, picking `2.0` can cause `NoSuchMethodError` or linkage errors at runtime. Always check compatibility, tests, and the dependency graph.

`dependencyManagement` can help pin transitive versions per project policy, yet it does not fix incompatibilities on its own. Avoid solving conflicts by adding blanket `exclusions` before understanding the dependency paths.

## 12. When to Use `exclusions` and `optional`?

### Exclusions

`<exclusions>` is used to block a transitive dependency along a specific branch when the reason is clearly known—such as an incompatible legacy library or a disallowed implementation.

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>integration-client</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.example</groupId>
            <artifactId>legacy-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

These are **hypothetical** coordinates, not a ready copy/paste dependency on Maven Central. An exclusion is **per-path/per-branch**; it does not automatically eliminate that artifact from every other place in the dependency graph. After excluding, re-check `dependency:tree` and test runtime. If the application still needs an excluded API/library, declare an appropriate replacement or direct version.

### Optional

When **you publish a library**, `<optional>true</optional>` on one of the library's dependencies keeps that dependency from **automatically propagating** to consuming projects in applicable cases. Consuming projects wishing to use the additional feature must add the needed dependency themselves.

For example, if a consumer's code directly uses a plugin/driver that an upstream dependency marked optional, the consumer must declare that library **directly**; do not rely on the upstream POM listing it. Optional does not mean Maven skips the dependency when building **the declaring module itself**.

Do not use `optional` to fix compile errors or try to shrink size without analyzing the public API, runtime, and library documentation. This lesson's goal is a clear dependency contract, not minimizing XML lines at all costs.

## 13. Errors Related to Direct Dependencies

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `package org.apache.commons.lang3 does not exist` | No matching Commons Lang dependency on compile classpath, wrong coordinates/version, or excluded. | Check `pom.xml`, `mvn dependency:tree`, scope, and repositories. |
| `cannot find symbol: StringUtils` | Wrong import or dependency not visible to compiler. | Compare package with library docs and `compile` scope. |
| Compilation succeeds but `NoClassDefFoundError` when running Java | Non-JDK JAR is missing from the **runtime classpath**. | Copy runtime dependencies or use a launch/packaging mechanism with proper classpath. |
| `mvn dependency:tree` shows the library yet POM has no declaration line | Library arrived via a transitive dependency. | If source directly imports that API, add a direct dependency. |
| `dependency:analyze` reports "used undeclared" | Code uses classes from a transitive JAR. | Verify which artifact contains the class; add dependency with proper scope/version. |
| `dependency:analyze` reports "unused declared" for JDBC driver | Runtime loaded via `ServiceLoader`/reflection; bytecode has no direct reference. | Check integration tests and runtime dependencies before removing. |
| Test compilation fails because JUnit is missing | JUnit lacks valid `scope=test` or dependency failed to resolve. | Add direct `test`-scoped JUnit dependency in the right module. |
| Main code cannot import a `scope=test` library | Test dependencies are not on the main compile classpath. | Move test code to `src/test/java` or review the truly needed scope. |
| Version looks "right" yet runtime throws `NoSuchMethodError` | Dependency mediation picked a binary-incompatible version. | Inspect full graph, JAR versions, and verify compatibility. |
| Parent manages dependency yet child still cannot import | `dependencyManagement` only manages versions; it does not add a dependency. | Add dependency to `<dependencies>` of the child. |
| Maven cannot download artifact | Wrong coordinates, offline repo, proxy/auth, repo lacks artifact. | Check exact coordinates, connectivity/repositories, and resolution logs. |
| Added library to plugin dependencies yet Java code still fails | Only modified plugin classpath, not project classpath. | Place application dependencies in `project/dependencies`. |

**Diagnostic method:** identify which artifact owns the imported class → identify whether the code lives in `src/main` or `src/test` → inspect the POM **of the right module** → check effective scope/version via dependency tree → run a clean build → run the app/tests with the actual classpath.

## 14. Proper Workflow for Adding a New Library to Maven

Suppose a developer wants to use a class outside the JDK in a module:

1. **Identify the exact class/API actually used**, e.g., `org.apache.commons.lang3.StringUtils`; do not guess the artifact from IDE import suggestions without verifying.
2. **Look up official Maven coordinates** (`groupId`/`artifactId`) from library docs or a trusted repository; verify the right module/variant, avoiding legacy artifacts or renamed packages.
3. **Choose a project-supported version**. If using a parent/BOM, check version management to avoid duplicate declarations and platform drift.
4. **Declare directly in the module's `<dependencies>`**, choosing scope by usage site: main compile, `test`, `runtime`, or `provided` as appropriate.
5. **Clean build and run tests** with the JDK, Maven, and plugin versions used by CI; confirm no compile or test errors remain.
6. **Run `dependency:tree`** to see which path resolved the JAR, which version was selected, and whether any conflicts or unexpected transitives exist.
7. **Consider `dependency:analyze`** to spot used-but-undeclared dependencies; investigate analyzer exceptions before removing any dependency.
8. **Verify actual application execution**: a regular JAR does not self-contain dependencies; the container, server, classpath, Spring Boot repackage, shade, or launcher must supply required JARs.
9. **Review the library's license and security** per project process; check advisories and update deliberately rather than blindly picking the "latest" release.
10. **Commit the POM/locked versions and source code**; do not accidentally commit `~/.m2/repository` or `target/dependency`. CI must be able to fetch dependencies from appropriate repositories.

If a module stops using a library, do not rush to delete the direct dependency solely because no Java `import` remains: check whether it is needed at runtime, by SPI, config resources, reflection, or test fixtures. Only after thorough verification should unused dependencies be removed.

## 15. Self-Check Questions

1. **App directly imports a class from library C, yet C already appears because B depends on C; should app declare C?**  
   Yes. This is the direct dependency principle so the POM reflects the APIs source code uses and prevents broken builds when B changes its graph.

2. **`src/main/java` code uses `StringUtils`; can Commons Lang be declared only with `scope=test`?**  
   No. Test dependencies are not on the compile classpath of main code; use `compile` or another scope genuinely suited to the purpose.

3. **Parent has `commons-lang3` in `dependencyManagement`, child uses `StringUtils` without a `<dependency>` entry; is that sufficient?**  
   No. Management only manages versions; the child still must declare a direct dependency.

4. **Why does `mvn compile` succeed while `java -cp target/classes ...` fails?**  
   Because the runtime JVM was not supplied the Commons Lang JAR. Include runtime dependencies on the classpath or package/launch with an appropriate mechanism.

5. **`dependency:analyze` flags a JDBC driver as "unused declared"—should it be deleted immediately?**  
   No. The driver can be loaded dynamically via `ServiceLoader` and remain mandatory at runtime.

6. **Does `optional=true` on an upstream library's dependency automatically give it to the consumer?**  
   No. When needing that dependent feature, the consumer must decide to add the corresponding dependency itself.

7. **Does sharing a parent POM or reactor let every module use every other module's classes/dependencies?**  
   No. Each module must declare appropriate project and third-party dependencies rather than assuming them from aggregation.

8. **Why do you still need to inspect the transitive dependency tree when using direct dependencies?**  
   Because mediation/scope/conflicts and compatibility of underlying libraries can still affect runtime; a direct declaration does not guarantee the entire graph is always consistent.

## 16. References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — direct vs. transitive, scopes, optional, exclusions, dependency management.
- [Apache Maven — POM Reference: Dependencies](https://maven.apache.org/pom.html) — structure of `dependencies` and coordinate fields.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — inspecting the dependency graph and scopes.
- [Apache Maven Dependency Plugin — dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html) — finding used-undeclared and unused-declared dependencies, and bytecode analysis limits.
- [Apache Maven Dependency Plugin — dependency:copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html) — copying runtime JARs to run examples.
- [Apache Commons Lang — Release Notes](https://commons.apache.org/proper/commons-lang/changes.html) — release notes and Java compatibility.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — reactor and project dependencies.

**Remember:** Maven helps pull transitive dependencies, yet **a module should directly declare every library whose API its source code uses directly**. Put dependencies in the right `pom.xml`, with the right scope and transparently managed versions; use `dependency:tree` to inspect the graph, `dependency:analyze` to spot missing/extra ones within its limits, and check the runtime classpath to ensure the program actually runs.

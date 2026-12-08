# `compile` and libraries used in normal compilation and execution

## 1. What is `compile` in Maven?

Maven uses **dependency scope** to determine which **classpaths** a library belongs to and whether it propagates transitively to dependent projects. Among Maven's scopes, **`compile` is the default scope**: if a `<dependency>` does not declare `<scope>`, Maven treats that dependency as having scope `compile`.

This scope is intended for libraries that **main Java code (`src/main/java`) needs at compile time and the application continues to need during normal execution**. Examples: Apache Commons Lang, a JSON library imported directly by the application, an HTTP client library called from business code, or an API/implementation used at both compile time and runtime.

The snippet below belongs to the `<dependencies>` section of a POM:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

It means the same thing as:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <scope>compile</scope>
</dependency>
~~~

Writing `<scope>compile</scope>` is not required; omitting scope is the standard Maven convention. Write it explicitly only when you want readers to compare scopes easily or when project conventions require it.

**Do not confuse the two meanings of `compile`:**

- **Scope `compile`**: an attribute of a dependency; determines how the library is added to compile, runtime, and test classpaths.
- **Phase `compile`**: a step in the **default lifecycle**, invoked with `mvn compile`; when packaging has the appropriate bindings, Maven Compiler Plugin compiles the main code.
- A library with scope `compile` is still added by Maven to runtime/test classpaths whether you run `mvn test`, `mvn package`, or `mvn verify`; it is not only active when you type `mvn compile`.

**Core takeaway:** a compile-scoped dependency is present on **all standard project classpaths**, including main compile, main runtime, and test. However, **being included by Maven in the runtime classpath** does not mean it is automatically embedded inside the JAR produced by `mvn package`.

## 2. Java classpaths and Maven directories

**Classpath** is the set of directories containing `.class` files and JARs that the Java compiler or JVM uses to locate required classes. Java 17 includes standard JDK APIs such as `java.lang` and `java.util`, but does not include third-party libraries like Apache Commons Lang or JUnit.

The default layout of a Maven project with `jar` packaging is typically:

~~~text
project/
├── pom.xml
├── src/
│   ├── main/java/             main Java sources
│   ├── main/resources/        main resources
│   ├── test/java/             test Java sources
│   └── test/resources/        test resources
└── target/
    ├── classes/              processed main classes and resources
    ├── test-classes/         processed test classes and resources
    ├── surefire-reports/     unit test execution reports
    └── artifact-version.jar  packaged artifact (actual name depends on POM)
~~~

External libraries downloaded by Maven outside the JDK usually reside in the **Maven local repository**, defaulting to `~/.m2/repository/` unless configured otherwise. This is a cache of dependencies and plugins for Maven, **not a directory that the `java` command automatically scans**.

Maven Compiler Plugin typically constructs the **main compile classpath** with dependencies in the appropriate scopes. Maven Surefire Plugin typically uses the **test runtime classpath**, including main code, test code, and test dependencies. A Java program started separately with `java -cp ...` only uses the classpath passed to the launcher; it does not read the POM to auto-load JARs.

### Which classpaths does `compile` appear on?

| Context | Includes direct `compile`-scoped dependency? | Meaning |
| --- | :---: | --- |
| Main compile (`src/main/java`) | **Yes** | Compiler can find APIs/classes to compile main code. |
| Main runtime | **Yes** | JVM can find classes if the launcher/distribution supplies the proper runtime classpath. |
| Test compile (`src/test/java`) | **Yes** | Test code can import/call classes from the compile library. |
| Test runtime | **Yes** | Tests can execute main code requiring the compile library. |
| Consumer depending on the project's JAR | **Normally propagated transitively** | Subject to optional, exclusions, version mediation, and the dependency graph. |

Saying **"compile scope is only needed at compile time"** is inaccurate. For libraries that the application also calls at runtime, `compile` is the right choice.

## 3. Comparison with provided, runtime, and test

| Scope | Main compile CP | Main runtime CP | Test CP | Typical scenario |
| --- | :---: | :---: | :---: | --- |
| **compile** (default) | Yes | Yes | Yes | Libraries imported by main code and called at runtime as well. |
| **provided** | Yes | No | Yes | APIs supplied by the JDK/container/runtime environment. |
| **runtime** | No | Yes | Yes | Implementations needed at runtime whose specific APIs main code does not import at compile time. |
| **test** | No | No | Yes | JUnit, Mockito, and libraries used only in tests. |
| **system** | Yes | Yes, from filesystem per Maven model | Yes | Local JAR file path mechanism; poorly reproducible, should be avoided. |
| **import** | Not a classpath scope | Not a classpath scope | Not a classpath scope | Imports a `type=pom` BOM inside `dependencyManagement`. |

The table describes the **classpaths constructed by Maven**. It does not mean a plain JAR automatically carries all dependencies from those classpaths inside itself.

Selection examples:

- Code in `src/main/java` calls `org.apache.commons.lang3.StringUtils`: **compile**.
- Code in `src/test/java` imports `org.junit.jupiter.api.Test`: **test**.
- A web app runs in a servlet container, and the container supplies the Servlet API: **provided**, after confirming the version/contract.
- Main code only uses standard JDBC `java.sql`; the specific driver is discovered at runtime via SPI: can be **runtime**.
- A BOM used for version management: **import** inside `dependencyManagement`, not a JAR.
- JDK APIs such as `java.util.List`: **do not add a third-party dependency**.

Maven does not have a separate `compileOnly` scope like some other build tools. Do not invent unsupported scopes; when the runtime environment supplies a library by contract, `provided` is usually considered.

## 4. Complete Java 17 example: a compile library also used at runtime

We create the **compile-scope-demo** project using Commons Lang in main Java code and JUnit Jupiter for tests. The goal is to observe the same library **enabling main code compilation** and **being required by the JVM at runtime**.

Requires JDK 17+, Maven, and access to download dependencies/plugins from a valid repository.

Structure:

~~~text
compile-scope-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/scope/Main.java
    └── test/java/vn/example/scope/MainTest.java
~~~

### 4.1. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>compile-scope-demo</artifactId>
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
            <!-- No scope: Maven treats it as compile -->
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation:**

1. The project has `jar` packaging and coordinates `vn.example:compile-scope-demo:1.0.0`.
2. Java Compiler Plugin uses `maven.compiler.release=17`; source encoding is UTF-8.
3. `commons-lang3` is **compile** by default and is on Maven's main compile/test/runtime classpaths.
4. `junit-jupiter` has scope **test**, so it is not a runtime dependency of the application.
5. Compiler, Surefire, and JAR Plugin versions are pinned for the example; there is no claim that these are the latest versions.
6. The JAR Plugin in this configuration **is not instructed to package Commons Lang into the project JAR**.

### 4.2. src/main/java/vn/example/scope/Main.java

~~~java
package vn.example.scope;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static String greet(String name) {
        return "Xin chào, " + StringUtils.capitalize(name) + "!";
    }

    public static void main(String[] args) {
        System.out.println(greet("maven"));
    }
}
~~~

`StringUtils.capitalize("maven")` returns **Maven**. The library is used in **main code**, not just test code, so compile scope is the right choice. If Commons Lang is missing when javac runs, the import cannot be resolved. If Commons Lang is missing when calling `Main.greet(...)` at runtime, the JVM cannot load `StringUtils`.

### 4.3. src/test/java/vn/example/scope/MainTest.java

~~~java
package vn.example.scope;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {
    @Test
    void greetingUsesCompileDependency() {
        assertEquals("Xin chào, Maven!", Main.greet("maven"));
    }
}
~~~

This test uses JUnit on the **test classpath**, while calling `Main.greet` and indirectly using Commons Lang from **compile scope**. You do not have to move JUnit to compile scope for the test to compile.

### 4.4. Building with Maven

In the `compile-scope-demo/` directory:

~~~bash
mvn --version
mvn -B clean verify
~~~

With a compatible Maven/JDK and downloadable dependencies, the build processes resources, compiles `Main.java`, compiles `MainTest.java`, runs tests, and packages the JAR:

~~~text
target/classes/vn/example/scope/Main.class
target/test-classes/vn/example/scope/MainTest.class
target/surefire-reports/...
target/compile-scope-demo-1.0.0.jar
~~~

**`mvn verify` does not automatically run the application's `public static void main`.** The test calls the `greet` method, while the application's stdout only appears when starting `Main` with the Java launcher or an appropriate launcher/plugin.

## 5. Compilation succeeds, yet running the JAR fails with missing classes

After `mvn clean verify`, try:

~~~bash
java -cp target/compile-scope-demo-1.0.0.jar vn.example.scope.Main
~~~

The regular JAR contains `Main.class`, but **does not automatically bundle Commons Lang**. When execution reaches `StringUtils.capitalize`, Java can throw an error such as:

~~~text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
~~~

This is an **error signature**, not the exact full stack trace on every JVM. It illustrates the difference between:

- **The compile classpath supplied by Maven** to javac during the build: includes Commons Lang.
- **The runtime classpath received by the `java -cp` command above**: contains only the project JAR, missing Commons Lang.

**Do not fix this by changing `<scope>compile</scope>` to `<scope>runtime</scope>`**: main code imports `StringUtils`, so changing to runtime would break compilation as well. The proper fix is to distribute and supply all **runtime JARs**, or use a different packaging/launcher approach.

## 6. Running the application properly: adding compile dependencies to the runtime classpath

The Maven Dependency Plugin provides the `copy-dependencies` goal. In this example, run the full coordinates to specify the plugin version clearly:

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/runtime-libs
~~~

The filter **`-DincludeScope=runtime` does not mean "copy only dependencies declared with `<scope>runtime</scope>`."** According to the Maven Dependency Plugin documentation, this value selects the **runtime classpath**, i.e., **both `compile` and `runtime` dependencies**. It does not select dependencies that only have `test` or `provided` scope.

Once successful, the directory will contain:

~~~text
target/runtime-libs/commons-lang3-3.14.0.jar
~~~

In larger projects, there may also be corresponding transitive compile/runtime JARs.

**Linux/macOS:**

~~~bash
java -cp "target/compile-scope-demo-1.0.0.jar:target/runtime-libs/*" vn.example.scope.Main
~~~

**Windows PowerShell or Command Prompt:**

~~~powershell
java -cp "target\compile-scope-demo-1.0.0.jar;target\runtime-libs\*" vn.example.scope.Main
~~~

**Exact stdout of the successful Java command**, when the terminal displays Unicode properly:

~~~text
Xin chào, Maven!
~~~

How to read the command:

- `target/compile-scope-demo-1.0.0.jar` contains `vn.example.scope.Main`.
- `target/runtime-libs/*` adds **JAR files directly inside that directory** to the Java launcher's classpath.
- Linux/macOS separates classpath entries with a **colon `:`**; Windows separates them with a **semicolon `;`**.
- Quoting the entire classpath prevents the shell from expanding the wildcard unexpectedly. The Java launcher handles the JAR wildcard in directory entries.
- This wildcard **does not recursively search JARs** in subdirectories.
- JUnit has `test` scope, so it is not needed in `runtime-libs` for this application.

The example uses `java -cp ... Main`, **not `java -jar`**, because the POM has not configured `Main-Class` in the manifest. If you want an executable/fat JAR, appropriate packaging configuration is required; `compile` scope by itself does not replace that step.

## 7. Scope does not equal packaging format

With `jar` packaging, the standard Maven JAR Plugin packages **the project's own classes/resources**. Maven does not automatically merge all compile/runtime JARs inside the artifact.

| Distribution model | What is in the artifact/distribution? | How dependencies are loaded |
| --- | --- | --- |
| **Plain JAR** | Project classes and resources. | Runtime classpath must supply external JARs. |
| **JAR + lib/ directory** | App JAR alongside multiple dependency JARs. | Launcher uses `java -cp`, scripts, or appropriate manifest classpath. |
| **Fat/Uber JAR** | Dependency classes/resources merged by packaging mechanism. | Requires Shade/Assembly or project-chosen approach; pay attention to merging resources and services. |
| **WAR** | Web application and libraries per packaging rules. | Container supplies some `provided` APIs; other libraries are packaged per web app rules. |

The same `compile`-scoped dependency can be used across different distribution models. Scope is a **policy for presence on Maven classpaths**, not an instruction to copy contents into the JAR.

**The JVM does not read the POM to locate dependencies** when you invoke `java` directly. Having Maven already download Commons Lang into `~/.m2/repository` does not make `java -cp app.jar ...` find it automatically. You must specify paths explicitly or use a supported launcher/deployment mechanism.

A Java launcher note: when running with **`java -jar`**, the command uses the manifest to locate the main class and ignores the command-line `-cp` option unlike direct main-class invocation. If you want `java -jar`, design the manifest and distribution classpath properly, or build an executable JAR.

## 8. How are compile-scoped libraries propagated transitively?

Suppose project A declares dependency B with scope `compile`:

~~~text
Project A
  |
  +-- B  (A -> B: compile)
       |
       +-- C (B -> C: compile)
       +-- D (B -> D: runtime)
       +-- E (B -> E: provided)
       +-- F (B -> F: test)
~~~

According to Maven's **dependency scope transitivity** table, for dependencies arriving via branch B:

- B is in A's compile scope.
- C is normally brought into A with scope **compile**.
- D is normally brought into A with scope **runtime**.
- E (`provided`) is not propagated through this branch.
- F (`test`) is not propagated through this branch.

This is the **result on one branch**; if the dependency also arrives from another branch or A declares it directly, the effective graph may differ due to version mediation, exclusions, optional flags, and dependencyManagement.

### Common combinations

| Scope declared by A | Scope of dependency pulled by it | Resulting scope in A via this branch |
| --- | --- | --- |
| `compile` | `compile` | `compile` |
| `compile` | `runtime` | `runtime` |
| `compile` | `provided` | Not propagated |
| `compile` | `test` | Not propagated |
| `runtime` | `compile` | `runtime` |
| `runtime` | `runtime` | `runtime` |
| `test` | `compile` | `test` |

**Transitivity does not mean you should abuse it.** If A's source code imports C's classes **directly**, declare C directly in A's POM. If B later drops C in a newer version, project A will not suddenly lose a required classpath entry. Direct declarations also help reviewers see which APIs A depends on.

Maven does not simply pick the highest version when multiple branches lead to the same artifact. Version mediation generally follows **nearest definition**, and `dependencyManagement` can override the effective version. When conflicts arise, inspect `dependency:tree` and choose a verified version.

## 9. `optional` and `exclusions` are not the same as scope

### Optional

A library B can mark a compile dependency as optional:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <optional>true</optional>
</dependency>
~~~

When **building B**, Commons Lang is still B's own compile dependency. However, when **A depends on B**, Maven does not automatically propagate Commons Lang through B due to `optional=true`. If A directly uses Commons Lang or a feature of B that requires it, A must declare the appropriate dependency.

**`optional` is a mechanism to control propagation to consumers**, not a way to turn compile into provided or remove the library from B.

### Exclusions

For example, A wants to exclude an artifact pulled in by library B:

~~~xml
<dependency>
    <groupId>vn.example</groupId>
    <artifactId>library-b</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

This is an **illustrative XML snippet**, not a standalone POM; `vn.example:library-b:1.0.0` are example coordinates and are not guaranteed to exist in public repositories.

An exclusion takes effect along that **dependency branch**. It does not block Commons Lang from appearing through any remaining branches. If B's code actually needs Commons Lang classes at runtime, excluding it without providing the library can cause `NoClassDefFoundError`.

### dependencyManagement

A parent or BOM can manage versions:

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

**Placing a library in `dependencyManagement` does not automatically add it to any classpath.** The module must still declare the actual dependency in `<dependencies>` or receive it through the transitive graph. Management only controls version, default scope, and metadata when the dependency is used.

## 10. Viewing the dependency tree and inspecting the actual classpath

Maven Dependency Plugin provides useful goals for verification.

### 10.1. dependency:tree

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

Some sample lines in the demo project will look like:

~~~text
vn.example:compile-scope-demo:jar:1.0.0
+- org.apache.commons:commons-lang3:jar:3.14.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
~~~

This is **only an illustrative excerpt**; the actual tree also includes JUnit's transitive dependencies and formatting varies by plugin. The `:compile` line shows Maven resolving Commons Lang in compile scope even though the POM omits an explicit `<scope>`.

You can filter for the artifact you want to inspect:

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
~~~

### 10.2. dependency:build-classpath

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime-classpath.txt
~~~

This goal generates the path string to dependency JARs for the runtime classpath, typically pointing to files in the local repository. **It does not usually add the project's own class/JAR output automatically**. When running the Java launcher manually, you still need to add `target/classes` or the project JAR to the classpath.

`includeScope=runtime` in Maven Dependency Plugin is a **classpath selection threshold**, covering compile + runtime dependencies; **not solely entries whose tag says `runtime`**.

### 10.3. dependency:copy-dependencies

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/runtime-libs
~~~

The goal copies dependency JARs and transitive libraries within the runtime threshold into a directory. Section 6 used this approach to run the application with a classpath containing Commons Lang.

### 10.4. dependency:analyze

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:analyze
~~~

This goal can detect dependencies that are **used but undeclared** and dependencies that are **declared but unused in bytecode**. Do not treat this analysis as absolute proof: reflection, SPI, JDBC drivers, dynamically loaded classes, annotation processing, or plugins can yield findings that require manual review.

**Special note on the plugin's `includeScope`:** with `includeScope=compile`, the selected set can include compile/provided/system according to the compile classpath threshold; it is not an exact match solely for `<scope>compile</scope>`.

## 11. What errors result from choosing the wrong scope?

### A. Changing Commons Lang to runtime

If you add:

~~~xml
<scope>runtime</scope>
~~~

to the Commons Lang dependency in the section 4 POM, Maven **omits** this JAR from the main compile classpath. `Main.java` with `import StringUtils` will fail compilation, typically with messages such as:

~~~text
package org.apache.commons.lang3 does not exist
cannot find symbol: variable StringUtils
~~~

This is an identifying snippet, not the full log. The fix is to use `compile`, because main code needs the library's API during compilation.

### B. Changing Commons Lang to test

`test` scope is only on the **test classpath**, not on the main compile classpath. Even though test code can see Commons Lang, Maven must **compile main code first**; since `Main` uses `StringUtils`, the build fails.

### C. Changing Commons Lang to provided

`provided` scope allows main compilation and tests, so Maven can build successfully. However, **Maven's runtime classpath does not include `provided` dependencies**. Without a container/environment supplying Commons Lang, the application will miss the class when running.

`provided` makes sense for APIs actually supplied by a container, not as an arbitrary trick to reduce the number of JARs to distribute.

### D. Keeping compile, yet missing the classpath at launch

This is a **packaging/startup error**, not a scope error. `java -cp app.jar Main` lacks Commons Lang if the app JAR does not contain the dependency; add the dependency JARs to the classpath as shown in section 6.

### E. Upgrading versions and hitting NoSuchMethodError

Not every runtime failure is a missing class. If the compiler saw a library version containing method A, while the launcher used a different JAR version lacking that method, the JVM can throw `NoSuchMethodError`. Check versions on the Maven dependency graph and the actual JAR files at runtime to avoid conflicting versions on the classpath.

## 12. When should you use runtime instead of compile?

Not every library needed by an application at runtime belongs on the main compile classpath.

For example, Java has the standard JDBC API `java.sql`. If main code only imports standard APIs:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
~~~

then the code can **compile without needing** specific PostgreSQL driver classes. The driver can be discovered/registered at runtime through the JDBC mechanism. In that case, an appropriate dependency snippet can be:

~~~xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.3</version>
    <scope>runtime</scope>
</dependency>
~~~

This is an **illustrative dependency snippet**, not a standalone database connection program. A real configuration also needs a URL, credentials, and a running database.

If main code **directly imports** classes supplied by the PostgreSQL JDBC driver, the compile classpath requirement changes: reconsider `compile` scope. The criterion for choosing scope is **which APIs the code must see at compile time and which dependencies must exist at runtime**.

## 13. Multi-module projects and library consumers

Suppose a repository consists of:

~~~text
parent (packaging pom)
├── shared-library (packaging jar)
└── application (packaging jar)
~~~

Code in `application` imports classes from `shared-library`. The application POM can declare:

~~~xml
<dependency>
    <groupId>vn.example</groupId>
    <artifactId>shared-library</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

With suitable packaging and graph setup, Maven treats this as a direct compile dependency. When building the reactor from parent:

~~~bash
mvn -B -pl application -am clean verify
~~~

`-pl` selects the `application` module and `-am` also builds reactor modules that `application` depends on, provided Maven can resolve the relationship. This command assumes the path/selector `application` exists as named in the reactor.

Points to remember:

- Each module has its own `target/classes` and classpaths; outputs from all modules are not merged into a single directory automatically.
- `shared-library`'s compile dependencies can propagate transitively to `application`, unless optional/exclusion/mediation changes them.
- If `application` directly imports classes from a transitive dependency, declare that dependency directly for API stability.
- A parent POM typically has `pom` packaging; managing versions in the parent **does not** automatically add libraries to every module.
- The reactor lets you build related modules in one pass, yet when deploying the app outside Maven you still must supply the proper runtime classpath.

## 14. Compile scope in real-world testing and deployment

### Unit tests can mask runtime failures

When running `mvn test`, Maven/Surefire typically includes many dependencies on the **test runtime classpath**, covering compile, runtime, test, and other applicable scopes. Tests can pass while the **distribution package** is missing a required JAR.

Therefore, you should have a smoke test **using the actual app JAR and runtime-libs or the product's launcher**, instead of trusting only Surefire results.

`-DskipTests` usually skips test execution while still compiling tests; `-Dmaven.test.skip=true` usually skips both test compilation and execution in standard Maven plugin flows. These flags do not alter the definition of `compile` scope; they alter test execution behavior.

### Publishing a library for consumers

If the project is a **library**, Maven deploys the JAR along with POM metadata. Maven consumers can use that POM to resolve transitive dependencies. However, a standalone Java program given only `library.jar` **does not resolve classpaths from the POM automatically**; running it still requires the external JARs.

Do not automatically build a fat JAR for every library; doing so can cause duplicate classes/service files and make version management difficult when consumers have their own dependencies.

### Classpath and module path

Java 17 also supports JPMS/module-path. Maven dependency scope determines the applicable artifact set, while projects using `module-info.java` have additional rules on module resolution, exported packages, and module-path. The lesson example does not use JPMS; on a traditional classpath, having the app JAR alongside the Commons Lang JAR is enough to run `Main` as described.

## 15. Workflow for diagnosing and fixing compile/runtime issues

1. **Identify the failing stage**: Maven compile/test or JVM running the application outside Maven. The two cases have different root causes.
2. **Inspect imports in `src/main/java`**: if main code imports non-JDK libraries, it usually needs `compile` or `provided` with a clear environment contract.
3. **Check the right module POM**: groupId, artifactId, version, scope, parent, dependencyManagement, and profiles.
4. **Run `mvn dependency:tree`**: verify the actually selected dependencies, effective scopes, versions, and transitive branches.
5. **If Maven fails to download a dependency**, check mirror/repository/credentials/network; that is a resolution issue, not a scope issue.
6. **If javac fails**, confirm the library is on the main compile classpath; do not randomly switch to runtime/test.
7. **If tests pass but Java execution fails**, compare the test classpath with the distribution's runtime classpath.
8. **If the launcher only has app.jar**, supply compile+runtime JARs or choose another packaging method; do not expect Java to scan the local repository automatically.
9. **If using the Dependency Plugin**, remember `includeScope=runtime` includes compile + runtime; verify the output directory has all required JARs.
10. **If multiple versions exist**, investigate version mediation, exclusions, optional flags, and dependencyManagement.
11. **If the class exists yet still fails**, check module-path, classloaders, binary compatibility, `NoSuchMethodError`, and duplicate JARs.
12. **After fixing**, run `mvn clean verify` and an actual application launch command using the real distribution; only consider the fix complete when both pass.

## 16. Common misconceptions

**"Compile scope is only present in the compile phase."** False: it applies to main compile, runtime, and test classpaths.

**"Omitting the scope tag means there is no scope."** False: Maven defaults to `compile`.

**"Compile libraries are automatically embedded inside the JAR."** False: compile scope and packaging are two independent mechanisms.

**"JUnit is used during test compilation, so it must have compile scope."** False: libraries used only in tests normally have `test` scope.

**"`provided` and `compile` behave the same at runtime."** False: `provided` **is not on the main runtime classpath** built by Maven.

**"`runtime` is always better than `compile` if the program needs the library when running."** False: if main source imports the library's API, javac also needs it.

**"Adding a dependency to `dependencyManagement` puts the JAR on the classpath."** False: management controls metadata/versions and does not declare usage by itself.

**"A compile dependency is always unconditionally inherited by consumers."** False: optional, exclusions, resulting scope, and graph structure can alter propagation.

**"`includeScope=runtime` only copies tags marked `scope=runtime`."** False: Dependency Plugin uses the runtime classpath threshold, which includes both compile and runtime.

**"If `mvn clean verify` succeeds, `java -jar app.jar` is guaranteed to run."** False: the JAR may lack a `Main-Class` and runtime dependencies may not be distributed.

**"Maven picks the newest version whenever multiple versions exist."** False: dependency mediation and management determine the final version, not automatically the highest one.

## 17. Self-check exercises

1. **Confirm default scope:** run `dependency:tree` on the section 4 POM; Commons Lang should show `compile` scope even without `<scope>`.
2. **Separate compile from runtime:** build with `mvn clean verify`, then try `java -cp target/compile-scope-demo-1.0.0.jar ...` to observe the missing Commons Lang error.
3. **Add runtime classpath:** run `copy-dependencies` with `includeScope=runtime`, then use the appropriate Linux/Windows Java command to see **Xin chào, Maven!**.
4. **Intentionally choose the wrong scope:** switch Commons Lang to `runtime`, run `mvn clean compile`, explain why main Java fails to compile; restore `compile`.
5. **Distinguish `provided`:** switch Commons Lang to `provided`, compile, then run outside Maven without supplying the JAR; explain the difference between compile and runtime classpaths.
6. **Verify JUnit:** confirm JUnit appears on the test classpath but not in `runtime-libs` with the example's filter.
7. **Explore transitivity:** draw A -> B compile -> C compile and D runtime; predict resulting scopes; mark C as optional and explain why downstream must declare it directly if needed.
8. **Create a minimal distribution:** place `app.jar` and `runtime-libs` together in one directory with a launcher and test on a machine without Maven cache to verify independence from the developer's repository.

### Key takeaway

**`compile` is the default scope for libraries that application code needs at compile time and continues to need during normal execution.** Maven puts compile dependencies onto the corresponding classpaths and usually propagates them transitively to consumers. However, **scope is not a packaging mechanism**: a Java application intended to run outside Maven must have an actual launcher/runtime classpath containing the required JARs. Verify both **build** and **program execution**, not just `BUILD SUCCESS`.

### Official documentation

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Dependency Scopes](https://maven.apache.org/repositories/dependencies.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Dependency Plugin — dependency:build-classpath](https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html)
- [Maven Dependency Plugin — dependency:copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html)
- [Maven Dependency Plugin — dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html)
- [Maven JAR Plugin — Usage](https://maven.apache.org/plugins/maven-jar-plugin/usage.html)

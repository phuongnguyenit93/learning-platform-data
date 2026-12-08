# Maven `runtime` dependency scope: libraries needed only at runtime and building the runtime classpath

## 1. Scenario: compilation succeeds, yet running the program lacks a library

A Java application can **compile completely normally** with `mvn compile` and pass unit tests with `mvn test`, yet when running the JAR with `java` on another machine it encounters:

~~~text
java.sql.SQLException: No suitable driver found for jdbc:h2:mem:scope_demo
~~~

Or, in another application:

~~~text
java.lang.NoClassDefFoundError: some/library/Implementation
~~~

These two errors have multiple causes; a common cause is that **the runtime classpath lacks the required library**. Maven downloaded the dependency during the build, but running Java outside Maven does not automatically pick up every JAR in `~/.m2/repository`. It is also possible a library was declared with the wrong `scope`, causing it to be omitted from the classpath at the stage where it is needed.

In Maven, a dependency with `<scope>runtime</scope>` is a library **not needed on the production code compile classpath**, yet **required when the application runs** and **also present on the test classpath**. Typical uses: JDBC drivers, dynamically discovered logging backends/implementations, or providers loaded via `ServiceLoader`.

This lesson helps you:

1. Understand that compile, runtime, and test classpaths are distinct sets.
2. Choose accurately between `compile`, `runtime`, `provided`, and `test`, without relying on whether a library is "only called in `main`."
3. Understand `runtime` scope, dependency transitivity, and the exceptions for `provided`/`test`.
4. Build a **Maven 3.9.x + Java 17 + JDBC/H2 + JUnit 5** project, using H2 properly at `runtime` without main code importing any class from H2.
5. Build, test, and run with and without runtime JARs; distinguish Maven errors, classpath errors, and JDBC errors.
6. Use `dependency:tree` and `dependency:copy-dependencies` to inspect and assemble a classpath for deployment.
7. Know the boundaries between plain JARs, fat JARs, Maven test runtime, and container-provided runtimes.

Specific versions in the example are pinned so the exercise is reproducible. For production software, select maintained library versions and review appropriate security policies; an illustrative version is not a long-term compatibility guarantee for every system.

## 2. Scope concept: when does a dependency enter the classpath?

### 2.1. What is a classpath?

A classpath is the set of **class directories** and **JAR files** that the Java compiler or JVM/class loader is permitted to search. In Maven, the classpath can differ across three stages:

~~~text
Main code: src/main/java
      |
      | Maven compile classpath
      v
javac -> target/classes
      |
      +------------------+
      |                  |
      v                  v
Maven test classpath   Java runtime classpath
(includes test deps)   (running the actual app)
      |                  |
      v                  v
src/test/java       java -cp ... Main
      |                  |
      v                  v
target/test-classes   runtime libraries must exist
~~~

For a typical Java project:

- **Compile classpath** is used when compiling `src/main/java`; it normally includes `compile` and `provided` dependencies, **not pure `runtime` dependencies**.
- **Runtime classpath** is used when running the application; it normally includes production classes and `compile` + `runtime` dependencies, excluding `provided` and `test`.
- **Test classpath** is used for compiling/running tests; it normally includes production code, test code, and `compile`, `runtime`, `provided`, and `test` dependencies.

This diagram illustrates **dependency classpaths under standard scopes**, without claiming Maven always starts the application automatically after building. Plugins can spawn/fork processes or configure custom classpaths; when using a plugin, check its purpose and configuration.

### 2.2. Key scope table

| Scope | On main code's compile classpath? | On runtime classpath? | On test classpath? | Scenario |
| --- | --- | --- | --- | --- |
| `compile` | Yes | Yes | Yes | Third-party APIs/classes directly imported and used by production code |
| `runtime` | **No** | **Yes** | **Yes** | JDBC drivers, runtime providers/implementations |
| `provided` | Yes | **No** | Yes | APIs supplied by a servlet container or execution environment |
| `test` | No | No | Yes | JUnit, Mockito, test-only libraries |

`compile` is the default scope when a dependency **omits `<scope>`**. The table refers to direct dependencies and the classpaths Maven computes after dependency resolution; for transitive dependencies, see the scope propagation table later.

Two other scopes to know that are **not normal ways to select a runtime driver**:

- `system`: depends on a JAR at a local `systemPath`, hard to reproduce and not downloaded by Maven from repositories; generally **not recommended**. In enterprises, place libraries in a managed repository instead of depending on a laptop-specific path.
- `import`: only meaningful for `pom`-type dependencies inside `dependencyManagement` to import a BOM; not an actual classpath dependency.

### 2.3. How to write runtime in pom.xml

~~~xml
<dependencies>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <version>2.3.232</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Here:

- `com.h2database` is the Maven `groupId`.
- `h2` is the `artifactId`.
- `2.3.232` is the library version for the exercise.
- `runtime` tells Maven to place this artifact on the runtime/test classpaths, while omitting it from main code's compile classpath.

**Do not infer that `runtime` means Maven only downloads the dependency after the program starts running.** Maven can resolve/download dependencies from repositories during build or test goals. `scope` governs **classpath membership and propagation range**, not an exact wall-clock download schedule.

## 3. Why are some libraries "only needed at runtime"?

A library is only suitable for `runtime` when application code can **compile against an existing API**, while a concrete implementation is selected/loaded when running.

A classic example is JDBC:

~~~text
App.java
  |
  | import java.sql.Connection
  | import java.sql.DriverManager
  | import java.sql.ResultSet
  v
JDBC API from JDK 17
  |
  | runtime: DriverManager finds a JDBC driver
  v
H2 JDBC driver JAR
  |
  v
jdbc:h2:mem:scope_demo
~~~

Java code imports `java.sql.Connection` and `java.sql.DriverManager` from the **JDK**, without importing `org.h2.Driver`. When the JVM runs, the JDBC driver from the H2 JAR registers/is discovered through the modern JDBC mechanism and handles URLs starting with `jdbc:h2:...`.

That is the textbook case of **API at compile time – implementation at runtime**:

- Java SQL API: supplied by the JDK, no external dependency needed.
- H2 implementation: supplied by the `runtime` Maven dependency.
- Tests: need a real driver to run queries, so the `runtime` dependency is also present on the test classpath.

A similar situation occurs with logging: if the application directly calls a **logging API**, the API should be `compile`; the implementation/backend chosen at runtime can be `runtime` if there are no direct imports of implementation classes. Not every "logging library" belongs in `runtime`: distinguish the API part from the backend.

## 4. Rule for choosing scope: inspect how source code references it

Use three questions:

1. **Does code in `src/main/java` directly import or use types from the library at compile time?** If yes, it normally needs `compile` or `provided`; `runtime` alone is not enough.
2. **Does the running application need an implementation/provider from that library?** If yes, it normally needs `compile` or `runtime` (unless supplied externally by a runtime/container and you intentionally use `provided`).
3. **Does the library serve only classes in `src/test/java`?** Then use `test`.

Examples:

| Case | Usually appropriate scope | Why |
| --- | --- | --- |
| Production code imports `org.apache.commons.lang3.StringUtils` | `compile` | Compiler must see `StringUtils`; runtime needs it too |
| Code uses JDK `java.sql`, JDBC driver discovered at runtime | `runtime` for the driver | Compiler does not need driver-specific classes |
| Tests use `org.junit.jupiter.api.Test` | `test` | JUnit is not needed in the released application |
| WAR compiles against Servlet API supplied by container | `provided` | Compiler/tests need the API; container supplies it at runtime |
| Build plugin such as Maven Compiler Plugin | `build/plugins`, not a project runtime dependency | Plugin executes during the Maven build |
| Third-party API directly imported by the app | `compile` for the API | Cannot leave the API at `runtime` and expect `javac` to find it |

Distinguish an application `dependency` from a Maven plugin's `plugin dependency`. Declaring a plugin under `build/plugins` does not automatically place the plugin's JARs on the application runtime classpath.

### Counterexample: `runtime` scope while importing the implementation

If you mark H2 as `runtime` yet write in `src/main/java`:

~~~java
import org.h2.Driver;
~~~

and directly use the `Driver` type in code, the regular compiler does not have that class on the compile classpath. An error like `package org.h2 does not exist` is expected.

The fix **is not always changing `runtime` to `compile`**. Ask whether importing the implementation is necessary; with standard JDBC, you only need the Java SQL API. Only if production code truly must use driver-specific APIs is `compile` scope justified. Make the choice an architectural decision rather than tweaking scope just to silence an error.

## 5. Standalone example: Maven + Java 17 + H2 runtime + JUnit test

The small example below intentionally uses the JDK's JDBC API so it can compile **without H2 on the compile classpath**, while requiring the driver at runtime.

### 5.1. Project tree

~~~text
runtime-scope-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/runtime/JdbcDemo.java
    └── test/java/vn/example/runtime/JdbcDemoTest.java
~~~

JDK: **17+**. Maven: **3.9.x**. H2: **2.3.232**. JUnit Jupiter: **5.11.4**. To download dependencies/plugins the first time, Maven must reach configured repositories; in enterprise setups using mirrors/proxies, use a valid `settings.xml` provided by your organization.

### 5.2. Complete pom.xml file

Create `runtime-scope-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>runtime-scope-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- H2 is only needed for JDBC execution, not imported as org.h2 in main code -->
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
            <scope>runtime</scope>
        </dependency>

        <!-- JUnit is only used when compiling and running unit tests -->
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

POM breakdown:

- `maven.compiler.release=17` selects the Java level for the Compiler Plugin. It does not install a JDK.
- `com.h2database:h2` has `runtime`: not needed to compile `JdbcDemo.java`, yet present when Surefire runs tests and when the runtime classpath is assembled properly.
- `junit-jupiter` has `test`: test code and Surefire need it, while JUnit is not needed when the packaged application runs.
- `maven-dependency-plugin` is version-pinned and configured for the `copy-dependencies` goal to copy runtime-needed dependencies into `target/runtime-libs`. **Configuring the plugin like this alone does not execute the goal at `package`**; we will invoke it explicitly after the build step.
- `<includeScope>runtime</includeScope>` in the **Dependency Plugin** is a *scope threshold*: the goal copies dependencies in **compile and runtime**; it **does not mean "copy only dependencies whose POM literally says `runtime`."** Since the example has no external compile dependencies, it primarily copies H2.

This configuration is for experimentation only. Production applications may use an organization-chosen packaging/deployment tool instead of copying JARs into a folder manually.

### 5.3. Application Java code: importing only JDK APIs

Create `src/main/java/vn/example/runtime/JdbcDemo.java`:

~~~java
package vn.example.runtime;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class JdbcDemo {
    private JdbcDemo() {
    }

    public static int queryScore() throws SQLException {
        try (Connection connection = DriverManager.getConnection(
                "jdbc:h2:mem:scope_demo");
             Statement statement = connection.createStatement()) {

            statement.executeUpdate(
                    "CREATE TABLE scores (id INT PRIMARY KEY, points INT NOT NULL)");
            statement.executeUpdate(
                    "INSERT INTO scores (id, points) VALUES (1, 7)");

            try (ResultSet results = statement.executeQuery(
                    "SELECT points FROM scores WHERE id = 1")) {
                if (!results.next()) {
                    throw new SQLException("Expected score not found");
                }
                return results.getInt("points");
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        System.out.println("score=" + queryScore());
    }
}
~~~

This is a **source-independent** Java program: every `import` comes from `java.sql` in the JDK, with no `import org.h2...`. When the runtime supplies the H2 JAR, the JDBC driver handles the URL `jdbc:h2:mem:scope_demo`.

H2 `mem` creates an in-memory database. Under H2's default behavior, when the last connection closes, the database can be dropped; since each call to `queryScore()` opens and closes one connection, the example can be run repeatedly in a single JVM process without running into a leftover `scores` table error. This is a sample application, not a guide to production database design.

When the runtime has the driver, the **exact** stdout from `main` is:

~~~text
score=7
~~~

Maven log lines are not part of `JdbcDemo.main`'s stdout.

### 5.4. Unit test code

Create `src/test/java/vn/example/runtime/JdbcDemoTest.java`:

~~~java
package vn.example.runtime;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.SQLException;
import org.junit.jupiter.api.Test;

class JdbcDemoTest {
    @Test
    void loadsDriverAndQueriesScore() throws SQLException {
        assertEquals(7, JdbcDemo.queryScore());
    }
}
~~~

JUnit in `test` scope is put on test compile/test runtime; H2 in `runtime` scope **is also put on test runtime**. Therefore Surefire can run the test against the H2 database, even though the Compiler Plugin did not need H2 when compiling main code.

### 5.5. Checking Java/Maven before running

~~~bash
java -version
mvn -version
~~~

Both should confirm JDK 17+ is being used properly. Then, from the directory containing `pom.xml`:

~~~bash
mvn clean compile
mvn test
mvn package
~~~

Observe:

1. `mvn clean compile` compiles `JdbcDemo.java` into `target/classes/vn/example/runtime/JdbcDemo.class`. This proves main code does not need H2 on the **compile classpath**.
2. `mvn test` runs `JdbcDemoTest` via Surefire; the report is expected to show **1 test PASS, 0 failures, 0 errors**. H2 is present on the test classpath.
3. `mvn package` executes the required phases and produces `target/runtime-scope-demo-1.0.0.jar` if tests still PASS.

You can combine the clean build into:

~~~bash
mvn clean package
~~~

This is a good way to avoid confusion with leftover JARs/test results from an earlier run. It still runs the standard phases preceding `package`, including compile and test, unless skip options are enabled.

## 6. Key question: does the packaged JAR contain H2?

Run:

~~~bash
jar tf target/runtime-scope-demo-1.0.0.jar
~~~

In the entry listing, you will see entries such as:

~~~text
vn/example/runtime/JdbcDemo.class
~~~

**Do not expect `h2-2.3.232.jar` to be inside the project's JAR by default.** The standard Maven JAR Plugin packages classes/resources from the project output; it **does not turn runtime dependencies into a fat JAR** merely because the POM declares `runtime`.

Try running with only the application JAR:

~~~bash
java -cp target/runtime-scope-demo-1.0.0.jar vn.example.runtime.JdbcDemo
~~~

Without H2 on the classpath and without another JDBC driver handling `jdbc:h2:...`, you will get an error of the form:

~~~text
java.sql.SQLException: No suitable driver found for jdbc:h2:mem:scope_demo
~~~

This error usually comes with a stack trace below it and a non-zero exit code. **This is an intentional failure experiment**, not a recommended command for running a production app.

Crucially: `mvn package` succeeding **does not** prove a standalone `java -cp app.jar ...` command will have all dependencies. Tests had H2 at runtime because Maven/Surefire built the test classpath; a separate `java` invocation starts a new process and does not reuse Maven's test classpath.

## 7. Building the right runtime classpath and running the application

### 7.1. Copy dependencies needed for runtime

After building:

~~~bash
mvn dependency:copy-dependencies
~~~

Because the POM configures `maven-dependency-plugin`:

~~~xml
<configuration>
    <includeScope>runtime</includeScope>
    <outputDirectory>${project.build.directory}/runtime-libs</outputDirectory>
</configuration>
~~~

the plugin copies dependencies belonging to the **runtime classpath** into `target/runtime-libs`. For the sample project, the key file is:

~~~text
target/runtime-libs/h2-2.3.232.jar
~~~

JUnit has `test` scope so it **is not placed in `runtime-libs`** by `includeScope=runtime`. In another project with `compile` dependencies, those dependencies **are also copied**. Do not misread "include runtime" as "exclude compile."

### 7.2. Linux/macOS

Run in the terminal inside the project directory:

~~~bash
java -cp "target/classes:target/runtime-libs/*" vn.example.runtime.JdbcDemo
~~~

Or run from the JAR:

~~~bash
java -cp "target/runtime-scope-demo-1.0.0.jar:target/runtime-libs/*" vn.example.runtime.JdbcDemo
~~~

The `:` separates classpath elements on Unix. The `*` at the end of `runtime-libs/*` is a **Java launcher classpath wildcard** to load JARs directly in that directory; wrap the entire classpath in quotes so the shell does not expand the wildcard prematurely.

### 7.3. Windows PowerShell/CMD

Run from the project directory:

~~~bat
java -cp "target\classes;target\runtime-libs\*" vn.example.runtime.JdbcDemo
~~~

Or:

~~~bat
java -cp "target\runtime-scope-demo-1.0.0.jar;target\runtime-libs\*" vn.example.runtime.JdbcDemo
~~~

On Windows, `;` separates classpath components. `\*` is understood by the Java launcher as a JAR wildcard inside the folder. Use Windows-style paths when working in CMD/PowerShell.

On both operating systems, the **correct** stdout from the application is:

~~~text
score=7
~~~

You have proven:

- Code **compiles** without importing H2.
- Maven **tests** work because H2 is on the test classpath.
- The program **runs** successfully when the classpath includes the H2 JAR.
- Removing H2 from the runtime classpath causes the program to fail to find a JDBC driver.

### 7.4. Do not confuse the local Maven repository with the Java classpath

Maven normally caches H2 at a path similar to:

~~~text
~/.m2/repository/com/h2database/h2/2.3.232/h2-2.3.232.jar
~~~

However, `java -cp target/classes ...` **does not automatically scan** all of `~/.m2/repository`. You can point manually to the JAR path in the repository to test, but that deployment style depends on a user-specific machine directory and is not portable; `target/runtime-libs` illustrates a cleaner way to gather JARs.

In real systems, use your application/CI's standard dependency distribution mechanism (distribution package, container image, application server, framework launcher, or properly built fat JAR) instead of expecting target machines to share the same Maven cache.

## 8. Does `runtime` scope enter the test classpath?

**Yes.** That is an important point and sometimes misunderstood.

For this exercise:

~~~text
Compile classpath:
  JDK APIs + compile/provided classpaths (no H2 needed)

Test classpath:
  target/classes + target/test-classes
  + H2 runtime
  + JUnit Jupiter test
  + relevant transitive dependencies

Application runtime classpath:
  target/classes or app JAR
  + H2 runtime
  + all required compile/runtime dependencies
  (no JUnit test needed)
~~~

When Surefire executes `JdbcDemoTest`, the H2 driver is present on the test classpath. Thus the test can PASS. Yet a Java execution outside Maven lacking H2 still FAILS.

### 8.1. Why passing tests do not guarantee a valid deployment

A unit/integration test only proves the program works with **the classpath provided by the test runner**. A production launcher may lack that same classpath, especially when:

- Copying only the application JAR without copying dependency JARs.
- A container image omits the `lib` directory.
- A start script uses the wrong `:`/`;` separator.
- A build pipeline mistakenly copies only `compile` scope or copies JUnit too.
- An application server/container provides some APIs while lacking the actual implementation.

Therefore, include a **smoke test running the artifact in the exact deployment style**. In this example, `java -cp "app.jar:runtime-libs/*" ...` is a minimal smoke test. Larger projects need deeper checks on configuration/networking/data and health checks.

### 8.2. What happens if you change H2 to `test` scope?

If you change the POM to:

~~~xml
<scope>test</scope>
~~~

Surefire tests can still run because H2 is on the test classpath, **yet the product's runtime classpath no longer has H2**. When calling `dependency:copy-dependencies` with `includeScope=runtime`, H2 is excluded. If main code still needs H2 when the application runs, this configuration is **wrong for the intended purpose**.

This is a frequent mistake when a developer notices "H2 is only used to run tests on my laptop" and sets `test`, even though the main program also uses H2. If the application only uses H2 in tests and production uses another driver, then setting H2 to `test` scope **can be right**; base the choice on the actual architecture.

## 9. Understanding transitive dependencies: `runtime` can propagate

Maven has **transitive dependencies**: if project A depends on B, and B depends on C, C can appear in A's dependency graph according to **scope combination rules**.

Suppose project A declares:

~~~text
A --(compile)--> B --(runtime)--> C
~~~

According to Maven's scope propagation table, C enters A's dependency graph with **scope `runtime`**. That means A's code normally does not have C on its compile classpath, yet when running A, C may be needed.

Several cases:

| Scope from A to B | Scope of C declared by B | Resulting scope of C in A |
| --- | --- | --- |
| `compile` | `compile` | `compile` |
| `compile` | `runtime` | `runtime` |
| `runtime` | `compile` | `runtime` |
| `runtime` | `runtime` | `runtime` |
| `test` | `compile` | `test` |
| `test` | `runtime` | `test` |
| `compile` | `provided` | Normally omitted from this transitive graph |
| `compile` | `test` | Omitted |

Transitivity rules explain why a runtime classpath can contain JARs you **did not explicitly declare** in the POM. Do not delete an "unfamiliar JAR" from the package merely because the application does not import it: it may be an implementation/binary required by another dependency.

### 9.1. Use `dependency:tree` instead of guessing

~~~bash
mvn dependency:tree
~~~

In the example you will see the node:

~~~text
com.h2database:h2:jar:2.3.232:runtime
~~~

along with JUnit at `test` scope and related test libraries. Tree ordering/formatting can vary by plugin version, while each node displays coordinates and scope. You can filter by artifact:

~~~bash
mvn dependency:tree -Dincludes=com.h2database:h2
~~~

Filtering helps locate a dependency's origin, though when debugging version conflicts you should inspect the **entire tree** and effective dependency management.

### 9.2. When to declare a dependency directly

If `src/main/java` directly imports C's API while C arrives only via a transitive dependency of B, your design depends on B's dependency layout. A version upgrade of B might drop C and stop A from compiling. Maven recommends declaring directly any dependencies that source code uses directly.

With a runtime provider such as a JDBC driver, if the application is responsible for selecting H2 at runtime, declaring **H2 directly with `runtime`** is also a transparent way to record the operational decision, even without importing `org.h2` classes.

### 9.3. Optional and exclusions

A dependency with `<optional>true</optional>` is **optional for downstream dependent projects**, not a flag saying the library is unneeded at runtime by the declaring project itself. When a downstream project does not receive an optional provider, if it truly needs it, the downstream project must declare it directly.

`<exclusions>` cuts a transitive dependency edge; misuse can leave runtime missing an implementation and cause `NoClassDefFoundError`. Do not add exclusions just to "make the dependency tree cleaner" without re-running tests and runtime smoke tests.

## 10. How does `runtime` scope differ from `provided` scope?

These two scopes are often confused because both refer to runtime, yet their meanings are **opposite** regarding who supplies the library.

### `runtime`

"The application needs the library when running; **the application's runtime distribution must include it**."

For example, a plain Java app using the H2 JDBC driver: the packager/deployer must place H2 on the runtime classpath, unless a platform already provides it in a controlled manner.

### `provided`

"The code needs an API at compile and test time, while **the deployment environment will supply it** at runtime."

For example, web application code using the Servlet API when packaging a WAR for a compatible servlet container. The container provides the API/implementation when running; bundling another Servlet API copy in the deployment archive can cause conflicts.

| Comparison | `runtime` | `provided` |
| --- | --- | --- |
| Used when compiling main code? | No | Yes |
| On Maven's application runtime classpath? | Yes | No |
| Present when Maven runs tests? | Yes | Yes |
| Who is responsible for supplying it on deployment? | The application's runtime/distribution | External container/JDK/platform by contract |
| Example | H2 driver for a standalone app | Container-supplied Servlet API |

**Do not set a JDBC driver to `provided` just because "the database runs on another server."** A JDBC driver is a Java library running **inside the application process**, whereas the database server is a separate service. Only use `provided` for a driver if the execution environment actually provides the driver JAR to the process and that classloader contract has been verified.

## 11. `dependency:copy-dependencies` is a classpath learning tool, not a fat-JAR builder

The `maven-dependency-plugin` has a `copy-dependencies` goal that copies dependencies from the local repository into a directory.

In the sample POM we used:

~~~xml
<includeScope>runtime</includeScope>
<outputDirectory>${project.build.directory}/runtime-libs</outputDirectory>
~~~

Per official documentation, `includeScope` is a **classpath filter threshold**:

| `includeScope` of `copy-dependencies` | Dependencies typically selected |
| --- | --- |
| `runtime` | `compile` and `runtime` |
| `compile` | `compile`, `provided`, and `system` |
| `test` | All scopes eligible for tests, per goal filter logic |
| `provided` | `provided` |
| `system` | `system` |

This pattern is especially useful for proving why copying only `compile` scope can omit the H2 JDBC driver. To try it, you can run separately:

~~~bash
mvn dependency:copy-dependencies -DincludeScope=compile -DoutputDirectory=target/compile-libs
~~~

If the plugin honors the documented user properties, this command selects the compile threshold; H2 is declared `runtime`, so it does not enter `target/compile-libs`. Use a **different** output directory so it does not mix with `target/runtime-libs` from the previous run.

**Practical note:** copying JARs into a flat directory can encounter filename collisions between dependencies with different coordinates but identical JAR filenames. For large-scale distributions, use purpose-built packaging and artifact testing rules.

### 11.1. Maven build classpath differs from Java launcher classpath

- `mvn test`: Maven/Surefire prepares a test classpath containing H2 and JUnit.
- `mvn package`: Maven builds the application JAR per `packaging=jar`; it does not automatically build an executable fat JAR.
- `java -cp ...`: you decide which JARs/directories are on the application's classpath.
- `java -jar app.jar`: requires a valid `Main-Class` in the manifest; and even with a manifest, external dependencies still must be resolved via appropriate packaging/manifest/launcher setup.

Do not call a plain JAR "self-contained" merely because `mvn package` succeeded. Try starting it using the exact method intended for the deployment environment.

### 11.2. Fat JARs and service providers

Some applications use the Maven Shade Plugin or framework packaging to combine dependencies into an executable JAR. This is **an alternative** to a `runtime-libs` directory. When merging libraries that use `META-INF/services` (such as JDBC providers), make sure to **merge service descriptors** via suitable packaging configuration; otherwise, the service loader may fail to discover the implementation even though the classes are inside the JAR.

Do not insert arbitrary Shade configuration into this lesson's POM just to get a single JAR. Learners need to understand the classpath model first before deciding on a distribution format.

## 12. Stage-by-stage checklist and expected outputs

With the entire sample unchanged:

| Action | Expected observation |
| --- | --- |
| `mvn clean compile` | Produces `target/classes/.../JdbcDemo.class`; compiler needs no H2 import |
| `mvn test` | `JdbcDemoTest` runs via Surefire and PASSES; H2 is present at test runtime |
| `mvn package` | Produces `target/runtime-scope-demo-1.0.0.jar` |
| `jar tf ...` | Contains `JdbcDemo.class`, **not** a nested H2 JAR |
| `java -cp "target/classes" ...` | Can report "No suitable driver" because H2 is absent |
| `mvn dependency:copy-dependencies` | Contains `target/runtime-libs/h2-2.3.232.jar` |
| `java -cp "target/classes:target/runtime-libs/*" ...` on Unix | Prints `score=7` |
| `java -cp "target\\classes;target\\runtime-libs\\*" ...` on Windows | Prints `score=7` |
| `mvn dependency:tree` | H2 is `runtime`, JUnit is `test` |

Start with `clean` to minimize stale output causing misleading conclusions. If you practiced changing scopes, deleting test JARs, or running commands with other options, restore the original POM before comparing against this table.

## 13. Common errors and how to resolve them

| Error or symptom | Common cause | Evidence-based check |
| --- | --- | --- |
| `No suitable driver found for jdbc:h2:...` | H2 JAR missing from runtime classpath, wrong URL, or driver not loaded | Check H2 JAR, classpath, JDBC URL; run with `runtime-libs/*` |
| `ClassNotFoundException: org.h2.Driver` | Attempting to load H2 class explicitly while JAR is absent | Add proper runtime JAR; check class loader |
| `NoClassDefFoundError` in production | Missing runtime dependency or incomplete packaging/copy | `dependency:tree`, archive contents, launcher/container classpath |
| `package org.h2 does not exist` at compile time | Source imports H2 while dependency is only `runtime` | Use standard JDBC API or change scope if H2 API is genuinely needed at compile time |
| Tests PASS yet running the JAR FAILS | Tests have runtime dependencies while Java launcher lacks them | Smoke test with the exact deployment classpath |
| H2 is in `~/.m2`, yet `java -cp app.jar` still fails | Maven cache is not automatically a runtime classpath | Use `-cp` with H2 or a packaged distribution |
| `mvn package` succeeds yet `java -jar ...` says "no main manifest attribute" | JAR lacks `Main-Class` | Use `java -cp ... FullyQualifiedMain` or intentionally configure manifest |
| H2 only appears in tests, not in `runtime-libs` | POM declares H2 `test`, or copy filter excludes runtime | Check scope, `copy-dependencies` goal, and output |
| JUnit appears in production `lib` folder | Copy did not filter out `test` scope | Use `includeScope=runtime`, inspect distribution contents |
| Two versions of a library differ between test and runtime | Dependency mediation/management, exclusions, differing scopes | Read `dependency:tree`, effective POM, and version rules |
| Plugin fails to download artifact | Repository/mirror/proxy issue or wrong coordinates | Distinguish resolution error from Java runtime error |
| `release version 17 not supported` | Maven is running on an older JDK | `mvn -version`, `JAVA_HOME`, compiler release setting |
| Tests skipped while log still shows BUILD SUCCESS | `-DskipTests`/`-Dmaven.test.skip` active or wrong discovery | Check Surefire reports and actual test count |
| Using `java -cp` on Windows separated by `:` | Wrong classpath separator character | Windows uses `;`, Linux/macOS uses `:` |
| Build still has an old JAR after `mvn compile` | `compile` does not rebuild the JAR; file is left over from an earlier package | Run `mvn clean compile` to verify clean output |

### 13.1. 5-step debugging workflow

1. **Identify the missing class or service.** For JDBC, read the `No suitable driver` message and verify the `jdbc:h2:...` URL. For other classes, record the full class name from the stack trace.
2. **Inspect the dependency graph** with `mvn dependency:tree`: does the library exist, what version, what scope, direct or transitive?
3. **Determine the failing phase**: compile, test, package, or only when `java` runs post-build? Scope puts JARs on different classpaths.
4. **Inspect the classpath at the exact point of failure.** Do not conclude anything merely because a file exists in the Maven cache. Check startup scripts, `-cp`, container/distribution, and the actual JARs shipped with the product.
5. **Re-run the smoke test** in the real deployment manner; when testing a newly packaged build, clear old outputs so you do not test a stale JAR.

Do not change every dependency to `compile` to dodge runtime errors. That bloats the compile classpath, lets main code depend on unnecessary implementations, and still does not fix errors in distributing runtime libraries.

## 14. Differences between Maven Dependencies and framework/container runtimes

In apps without a framework, `java -cp` is the clearest way to understand the runtime classpath. However, many real systems add packaging layers:

- **Spring Boot executable JAR**: the packaging plugin arranges dependencies into an internal structure and uses a custom launcher; it cannot be inspected like a plain Maven JAR.
- **Servlet container/WAR**: some `provided` APIs are supplied by the container, while libraries the app needs at runtime are packaged under `WEB-INF/lib` according to the WAR plugin/packager.
- **Application server/module system**: servers may expose libraries via specific classloaders; distinguish Maven scope from the JARs actually available on the server.
- **Docker/OCI image**: JAR files, `lib` directories, entrypoints, and working directories all affect the runtime classpath.
- **Gradle or other tools**: runtime configuration names differ; do not mechanically translate Maven's `scope=runtime` into another tool's configuration without verifying semantics.

In every case, the general rule remains: **runtime implementations must be supplied to the running process**, though the delivery mechanism may be external JARs, a fat JAR, a framework launcher, or a container depending on the architecture.

### 14.1. Runtime driver and database server are not the same

H2 in the example runs **in-memory inside the Java process**. With real PostgreSQL/MySQL, the JDBC driver is still a library inside the application process, while the database server is an external network service.

Do not say "the database sits on a server so the driver must be `provided`." Ask **where the JDBC driver JAR lives when the Java process runs**. If deployment genuinely provides the driver through an app server under a classloader contract, that is a reason to consider `provided`; a typical standalone app still needs the driver in its runtime distribution.

### 14.2. Do not put credentials in the POM

The guide uses an in-memory JDBC URL requiring no credentials. For real databases, usernames/passwords, endpoints, or secrets should come from runtime configuration/secret managers per company policy. Do not hardcode passwords in `pom.xml`, Java source, or filtered resources inside the JAR "just to run fast."

Scope only determines **which libraries are on the classpath**; it does not handle database connection strings, authentication, firewalls, or migrations.

## 15. Practice exercises: predict then verify

### Exercise A — Distinguishing compile and runtime

Keep H2 at `runtime`. Run `mvn clean compile` and inspect `JdbcDemo.class`. Try adding `import org.h2.Driver;` to main code and recompile to observe the difference, then **remove the import** to restore the standard JDBC API design.

**Question:** If the compiler cannot see `org.h2.Driver`, why can the JDBC test still run? Answer using the two terms **compile classpath** and **test classpath**.

### Exercise B — Demonstrating a missing driver

After `mvn clean package`, try:

~~~bash
java -cp target/classes vn.example.runtime.JdbcDemo
~~~

Note the error when H2 is missing. Then run `mvn dependency:copy-dependencies` and re-run Java with `runtime-libs` according to your OS instructions. Verify stdout is `score=7`.

### Exercise C — Demonstrating the scope of test dependencies

Open `target/runtime-libs` and verify H2 is present while JUnit is not. Try switching H2 to `test`, rebuild/retest, then run `copy-dependencies` into **a fresh target folder or after `clean`** so you do not mistake old JARs. Explain why tests can PASS yet runtime lacks H2. Restore `runtime` at the end.

### Exercise D — Comparing with `provided`

Explain what changes if the same H2 dependency is set to `provided`. Under standard Maven, will `JdbcDemo.java` compile? Will tests receive the driver? Will a runtime distribution built with `includeScope=runtime` contain H2? When the app runs standalone without the driver, what happens?

### Exercise E — Reading the dependency tree

Run `mvn dependency:tree` and confirm H2 is `runtime` and JUnit is `test`. For another dependency whose API is directly imported by source code, explain why `compile` should be used rather than relying on an accidental transitive dependency.

### Exercise F — Computing transitive scopes

Draw the graph `A -(compile)-> B -(runtime)-> C`. Predict C's scope in A. Next flip it to `A -(runtime)-> B -(compile)-> C`, and predict C's scope in A. Cross-check Maven's scope propagation table: in both cases, C enters A under `runtime`.

### Exercise G — Drafting a deployment checklist

Suppose a pipeline copies `target/runtime-scope-demo-1.0.0.jar` into a Docker image without copying H2. The pipeline's tests PASSED. List the exact files needed, launcher command required, or alternative packaging method so the app can actually start inside the image.

## 16. Completion checklist

You understand this topic properly when you can state:

- `runtime` excludes a library from **main code's compile classpath**, while including it on **runtime and test classpaths**.
- `compile` is the default for APIs/classes directly imported by production code; `test` is for tests; `provided` is for APIs supplied by the execution environment.
- **Scope does not automatically create a fat JAR**. A successful Maven `package` does not mean `java -jar` or `java -cp app.jar` has all runtime dependencies.
- A JDBC driver can sit at `runtime` because main code only imports JDK `java.sql` and the driver is discovered when running.
- `includeScope=runtime` in the Maven Dependency Plugin **includes both compile and runtime dependencies**, not only dependencies literally marked `runtime`.
- The Maven cache `~/.m2/repository` is not automatically added to the Java launcher classpath.
- Passing tests do not replace a deployment smoke test with a real runtime classpath.
- `dependency:tree`, test reports, JAR contents, and `java -cp` are complementary sources of evidence.
- Before changing scope, identify whether the error occurs **at compile time, during Maven tests, or when the application JVM runs**.

Final message: **Choose dependency scope based on the needs of each classpath, then separately verify how libraries are delivered to the process at runtime.** For libraries needed only when running, `runtime` is the right model — provided the runtime distribution actually supplies that implementation.

## 17. Official references

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): definitions of `compile`, `runtime`, `provided`, `test`, and the transitive scope table.
- [Apache Maven Dependency Plugin — copy-dependencies goal](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): `includeScope`, `outputDirectory`, and copying JARs.
- [Apache Maven Dependency Plugin — Copying project dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/examples/copying-project-dependencies.html): examples of copying direct/transitive dependencies.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): viewing the dependency graph and dependency scopes.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): compile, test, package, and plugin bindings.
- [Maven Central — com.h2database:h2:2.3.232](https://central.sonatype.com/artifact/com.h2database/h2/2.3.232): the H2 artifact used in the exercise.

# Reading the Maven transitive dependency scope propagation table

## 1. Distinguishing declared scope from received scope in a consuming project

In a Java application, Maven resolves not only directly declared dependencies, but also the dependencies declared by those libraries. The downstream libraries are called **transitive dependencies**. Their scope when viewed from the application **can differ** from the original scope in the intermediate library's POM.

Consider the diagram:

```text
Project P  --(scope A)-->  library A  --(scope B)-->  library B
                            direct                   transitive for P
```

Here, P declares a dependency on A. A's own POM declares a dependency on B. We need to answer: **When Maven builds classpaths for P, what scope does B have?**

The answer does not rely solely on the `<scope>` line in B's or A's POM. You must combine:

1. The scope of edge **P → A** (dependency A viewed from project P).
2. The scope of edge **A → B** (dependency B declared in A's POM).
3. The scope propagation table defined by Maven.

If B is omitted along branch P → A → B, B may still be declared directly in P or arrive via another path. Therefore, **an omitted edge does not mean B disappears from the entire graph**.

## 2. Maven's standard 4×4 scope propagation table

The official **Apache Maven — Introduction to the Dependency Mechanism** documentation provides the following table. The left row is the scope of **direct dependency A in P**; the top column is the scope of **dependency B in A**; the intersecting cell is the **scope of B in P**.

| Scope P → A ↓ / Scope A → B → | **compile** | **provided** | **runtime** | **test** |
| --- | --- | --- | --- | --- |
| **compile** | **compile** | **—** | **runtime** | **—** |
| **provided** | **provided** | **—** | **provided** | **—** |
| **runtime** | **runtime** | **—** | **runtime** | **—** |
| **test** | **test** | **—** | **test** | **—** |

Meaning of **`—`**: Maven **does not bring B into P through this A branch**. This is not a fifth scope; it is not `provided`, nor is it a global exclusion rule.

Reading all eight non-empty cells:

- `A=compile`, `B=compile` → **B=compile** in P.
- `A=compile`, `B=runtime` → **B=runtime** in P.
- `A=provided`, `B=compile` → **B=provided** in P.
- `A=provided`, `B=runtime` → **B=provided** in P.
- `A=runtime`, `B=compile` → **B=runtime** in P.
- `A=runtime`, `B=runtime` → **B=runtime** in P.
- `A=test`, `B=compile` → **B=test** in P.
- `A=test`, `B=runtime` → **B=test** in P.

**The two columns B=provided and B=test contain only dashes.** If A declares B with `provided` or `test`, B is not propagated to P across that edge according to this table.

### 2.1. Row and column order cannot be swapped

Sometimes learners see two scopes along a path and try to compute "the more restrictive scope wins." That approach is wrong. Compare:

```text
P --provided--> A --compile--> B    → B is provided in P
P --compile-->  A --provided--> B   → B is omitted via A
```

Or:

```text
P --test-->    A --compile--> B     → B is test in P
P --compile--> A --test-->    B     → B is omitted via A
```

Scope is **attached to directed edges**. Swapping the two scopes changes the question and can produce a different result.

### 2.2. Most common examples

```text
P (compile) → A (runtime dependency B) → B
```

Intersecting row `compile` and column `runtime` gives `runtime`. That means B **is not needed on P's main compile classpath**, yet is added to P's runtime/test classpaths.

Conversely:

```text
P (test) → A (compile dependency B) → B
```

Intersecting row `test` and column `compile` gives `test`. B is needed for **P's tests to run**, yet is not a production compile/runtime dependency of P.

## 3. Two tables must be read in order: scope propagation then classpath

The table in section 2 gives the **effective scope of B**. Once you have that scope, use the classpath table to see which stages include it.

| Effective scope in P | Main compile classpath | Main runtime classpath | Test classpath |
| --- | --- | --- | --- |
| `compile` | Yes | Yes | Yes |
| `provided` | Yes | No | Yes |
| `runtime` | No | Yes | Yes |
| `test` | No | No | Yes |

Examples:

- Propagation lookup gives B=`compile` → B is used in compile, runtime, and test.
- Lookup gives B=`provided` → B is in compile and test, while Maven omits B from the main runtime classpath.
- Lookup gives B=`runtime` → B enters runtime/test only, not the main compile classpath.
- Lookup gives B=`test` → B serves test compile/test execution, absent from production compile/runtime.
- Lookup gives `—` → B is not pulled in via A, so you cannot infer B's presence on any classpath from that path.

**Do not confuse the compile classpath with the test-compile classpath:** `test-compile` normally sees test dependencies as well, whereas compiling `src/main/java` only needs dependencies suitable for production.

### 3.1. Direct dependency scope differs from propagated scope

If P directly declares a dependency with `<scope>test</scope>`, that direct dependency itself is `test` in P. Yet if B is declared `compile` by A, in P **B becomes `test`** through P→A→B when P declares A as `test`.

Thus, a line `org.apache.commons:commons-lang3:jar:3.14.0:test` in P's `dependency:tree` **does not mean Commons Lang was declared in `test` scope by A**. You must check the intermediate POM.

## 4. Understanding each row in depth

### 4.1. Row A = compile

Project P needs A to compile and run. If A declares B as `compile`, B propagates as `compile`. For example, B provides types used in A's public API, so P may need B to compile when using A.

If A declares B at `runtime`, P receives B at `runtime`: B powers execution of A's features without P needing to compile directly against B.

If A declares B at `provided` or `test`, **P does not receive B across edge A**. For instance, a container-supplied Servlet API or JUnit used to test A itself does not automatically become a dependency of every project consuming A.

```text
A=compile; B=compile   → compile
A=compile; B=provided  → —
A=compile; B=runtime   → runtime
A=compile; B=test      → —
```

### 4.2. Row A = provided

P compiles against A while expecting the JDK/container to supply A at runtime. Per the table, A's `compile` or `runtime` dependencies carry `provided` scope in P:

```text
A=provided; B=compile   → provided
A=provided; B=provided  → —
A=provided; B=runtime   → provided
A=provided; B=test      → —
```

This is an easy point to misread: Maven docs describe `provided` scope as **non-transitive** when a project is consumed by another project. However, that statement **does not mean the entire `A=provided` row is dashes**. From the perspective of current project P, compile/runtime B behind A can still be received as `provided`.

This only makes sense when the runtime/container actually supplies the needed classes. Do not mark something `provided` just to shrink the artifact without a runtime provisioning mechanism.

### 4.3. Row A = runtime

P only needs A at execution time, without directly using A's APIs to compile production code. Both `compile` and `runtime` dependencies declared by A become `runtime` in P.

```text
A=runtime; B=compile   → runtime
A=runtime; B=provided  → —
A=runtime; B=runtime   → runtime
A=runtime; B=test      → —
```

A familiar example is a JDBC driver: the app compiles against the JDK's `java.sql` API, while the actual driver library is needed only at runtime. If production code directly imports a class that only has `runtime` scope, compilation fails because the class is not on the compile classpath.

### 4.4. Row A = test

P only needs A in unit/integration tests. For A to run during tests, any `compile`/`runtime` dependencies of A are brought into P with `test` scope.

```text
A=test; B=compile   → test
A=test; B=provided  → —
A=test; B=runtime   → test
A=test; B=test      → —
```

That is why a test helper package can pull in the libraries it needs without turning them into runtime dependencies of product P.

**Do not infer** that all of A's dependencies are dropped simply because A has `test` scope. `compile` and `runtime` dependencies B still propagate at `test` scope.

## 5. Scenario table with answers and implications

Treat P as the project under consideration and P→A→B as the sole path being analyzed.

| Scenario | Scope P→A | Scope A→B | Resulting B in P | Classpath consequence |
| --- | --- | --- | --- | --- |
| Library API depends on another API | `compile` | `compile` | `compile` | Compile, runtime, test |
| Library API needs a driver at runtime | `compile` | `runtime` | `runtime` | Runtime, test |
| Library A needs Servlet API from container | `compile` | `provided` | `—` | Does not propagate via A |
| P only compiles with container-supplied A | `provided` | `compile` | `provided` | Compile, test |
| P needs A as provided, A needs B when running | `provided` | `runtime` | `provided` | Compile, test |
| P only needs A when running | `runtime` | `compile` | `runtime` | Runtime, test |
| P uses test helper A, A uses B to compile | `test` | `compile` | `test` | Test |
| P uses test helper A, A needs B when running | `test` | `runtime` | `test` | Test |
| A tests with JUnit while P uses A to compile | `compile` | `test` | `—` | Does not pull JUnit via A |

Crucially, this table answers **the propagation of one dependency along one branch**. If B is also declared directly in P, or arrives via A2, Maven evaluates the whole graph and applies additional dependency resolution rules.

## 6. Runnable Java 17 Maven example: test helper pulling in Commons Lang

This exercise intentionally picks the **A=test, B=compile → B=test** branch to demonstrate scope propagation.

We create three Maven projects in one Reactor:

- Root `scope-lab` has `packaging=pom`, shares dependency/plugin versions, and lists modules.
- Module `helper` uses Apache Commons Lang for name formatting, declaring Commons Lang in **compile scope**.
- Module `app` has production code that does not use `helper`, whereas **app's tests** use `helper`. Thus `app` declares `helper` in **test scope**; Commons Lang from `helper` also takes **`test` scope from `app`'s perspective**.

Specific versions in the example: Java 17, Commons Lang 3.14.0, JUnit Jupiter 5.10.2, Maven Compiler Plugin 3.13.0, and Maven Surefire Plugin 3.2.5. These are documented example versions, **not claims of being the latest**.

### 6.1. Directory tree

```text
scope-lab/
├── pom.xml
├── helper/
│   ├── pom.xml
│   └── src/main/java/demo/helper/Greeter.java
└── app/
    ├── pom.xml
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/GreeterTest.java
```

### 6.2. Root `pom.xml`: parent POM and aggregator

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>scope-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>helper</module>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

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
                <version>5.10.2</version>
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
                    <version>3.2.5</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Root serves two distinct roles: `<modules>` aggregates projects for the Maven Reactor, while `<parent>` in child POMs enables inheriting `dependencyManagement` and `pluginManagement`. They **do not automatically create a dependency between `helper` and `app`**.

### 6.3. `helper/pom.xml` and `Greeter` class

File `scope-lab/helper/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo</groupId>
        <artifactId>scope-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>helper</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>
</project>
```

Commons Lang omits `<scope>`, so it defaults to **compile** in `helper`; the version is managed in the parent POM.

File `scope-lab/helper/src/main/java/demo/helper/Greeter.java`:

```java
package demo.helper;

import org.apache.commons.lang3.StringUtils;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String input) {
        if (StringUtils.isBlank(input)) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        String cleaned = input.trim();
        return "Hello, " + StringUtils.capitalize(cleaned) + "!";
    }
}
```

`Greeter` genuinely imports `StringUtils` from Commons Lang. Hence `helper` **needs** Commons Lang in `compile` scope, not merely `runtime`.

### 6.4. `app/pom.xml`: `helper` has `test` scope

File `scope-lab/app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo</groupId>
        <artifactId>scope-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>

    <dependencies>
        <dependency>
            <groupId>demo</groupId>
            <artifactId>helper</artifactId>
            <version>${project.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Scope direction in this example:

```text
app --(test)--> helper --(compile)--> commons-lang3

Row A=test, column B=compile of the table: B=test
=> commons-lang3 has scope test from app's perspective
```

JUnit Jupiter directly carries `test` scope in `app` with its version managed in the parent. `app` does not declare Commons Lang itself; Commons Lang arrives through `helper`.

### 6.5. `Main.java` does not depend on the test helper

File `scope-lab/app/src/main/java/demo/app/Main.java`:

```java
package demo.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Main uses no test helper.");
    }
}
```

Production code uses only the JDK. This is the proper design when `helper` is only for testing. If `Main` imported `Greeter`, `helper`'s `test` scope **would not** place `helper` on `app`'s main compile classpath, making main code compilation fail.

### 6.6. `GreeterTest.java` uses `helper` and Commons Lang indirectly

File `scope-lab/app/src/test/java/demo/app/GreeterTest.java`:

```java
package demo.app;

import demo.helper.Greeter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreeterTest {
    @Test
    void formatsName() {
        assertEquals("Hello, Maven!", Greeter.greet(" maven "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                     () -> Greeter.greet("   "));
    }
}
```

`GreeterTest` calls `helper`; inside `helper`, Commons Lang's `StringUtils` processes the input. For the tests to run, both `helper:test` and `commons-lang3:test` are needed on `app`'s test classpath.

### 6.7. Building and reading the dependency tree

From `scope-lab/`, with JDK 17 and Maven able to download plugins/dependencies:

```bash
mvn -B clean verify
```

Maven Reactor picks up both modules and builds `helper` before `app` per the real dependency. `app`'s Surefire executes **2 unit tests**, expected to report 0 failures and 0 errors when the files are created properly.

Inspect the actual scopes Maven assigned to `app`'s graph:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Condensed diagram of **the `app` portion of the dependency tree**:

```text
demo:app:jar:1.0.0
+- demo:helper:jar:1.0.0:test
|  \- org.apache.commons:commons-lang3:jar:3.14.0:test
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
   \- ... transitive JUnit artifacts ...
```

This is a conceptual diagram, **not verbatim Maven stdout**. The plugin may print other modules and additional dependencies. The `commons-lang3:...:test` line is the result of scope propagation through `helper`.

Run `Main` after building:

```bash
java -cp app/target/classes demo.app.Main
```

Stdout **of the `java` command** is:

```text
Main uses no test helper.
```

This is intentional: `Main` does not use `helper`, so Commons Lang does not need to be supplied on `Main`'s runtime classpath. That **does not** prove every application can run with only `target/classes`; if `Main` actually uses runtime dependencies, you must supply the matching JARs via an appropriate launcher/packaging setup.

### 6.8. Flipping one cell to observe a different outcome

In `app/pom.xml`, change only `<scope>test</scope>` of dependency **`demo:helper`** to `<scope>compile</scope>`. **Leave JUnit unchanged** in `test` scope.

Now:

```text
app --(compile)--> helper --(compile)--> commons-lang3

Row A=compile, column B=compile => B=compile
```

After `mvn -B clean verify`, the corresponding lines in `app`'s `dependency:tree` will effectively show:

```text
demo:helper:jar:1.0.0:compile
org.apache.commons:commons-lang3:jar:3.14.0:compile
```

This describes the two selected lines, not the entire verbatim output. Because `Main` still does not import `helper`, `Main`'s stdout stays the same; however, **`app`'s compile/runtime classpaths have widened**. What you are observing is Maven's dependency tree, not just console text.

An extra experiment: if you update `Main` to call `Greeter.greet("maven")`, `app` with `helper:test` will fail to compile main code; with `helper:compile`, the compiler sees `helper` and Commons Lang on the compile classpath. Remember to configure a proper runtime classpath if you actually run `Main` using `helper`.

## 7. When applying the table alone is not enough

The 4×4 table explains propagation **along one branch**, while Maven's dependency graph also involves other mechanisms.

### 7.1. `dependencyManagement`

`dependencyManagement` allows managing versions, scopes, and certain effective dependency attributes per Maven rules. For example, a parent managing Commons Lang:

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

This is a POM snippet, not a full file. It **does not create a dependency** if there is no matching direct/transitive path. When management alters a dependency's scope/version, inspect the effective graph instead of applying the table to raw pre-resolution data.

Sustainable design: **whichever module directly imports a library's API should declare a direct dependency on that library** with the appropriate scope, rather than relying on an accidental transitive path.

### 7.2. `optional`

`optional=true` dependencies are used when library A needs B for an optional feature without wanting B to propagate automatically to projects consuming A.

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>optional-extension</artifactId>
    <version>1.0.0</version>
    <optional>true</optional>
</dependency>
```

The `com.example` coordinates are conceptual only. If P uses the feature needing B, P must declare B directly. The propagation table does not make optional dependencies propagate automatically.

### 7.3. `exclusions`

`<exclusions>` cuts a transitive dependency across a specific edge:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>sdk</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>old-library</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Coordinates in this snippet are illustrative, not artifacts from the section 6 Java example. If `old-library` is still pulled in via another path, it can still appear. Similarly, `—` in the table speaks only to one branch and **is not a graph-wide ban on the artifact**.

### 7.4. Version conflicts and mediation

An artifact can appear across multiple paths with different versions:

```text
app
├── library-a:1.0 --> common-api:1.2
└── library-c:2.0 --> common-api:2.0
```

In Maven 3, the common rule is **nearest definition**: the shorter path usually wins; at equal depth, declaration order can break the tie. Version management and direct dependencies can also alter the choice. The scope table does not replace version selection or graph reduction.

Some errors like `NoSuchMethodError` stem from the selected runtime version rather than a wrong scope. Inspect both the dependency tree and the actual runtime classpath.

### 7.5. `system` and `import` are not in the 4×4 table

Maven also has `system` and `import` scopes, which must not be added to the table by guesswork:

- `system` uses a JAR at a local `systemPath` that Maven does not resolve through repositories like normal dependencies; prone to local/CI divergence and best avoided when possible.
- `import` is only valid for `pom`-type dependencies in `dependencyManagement` to import a BOM. It is not a runtime/compile/test dependency.

A BOM does not automatically put all managed libraries onto the classpath. Do not treat `import` as another scope cell.

## 8. Classpath, Reactor, and packaging: avoid wrong conclusions from the table

In multi-module projects, the Maven Reactor determines the **build order of projects with real dependencies**. `<modules>` in the root does not automatically create a dependency between `app` and `helper`. A module using `helper` must declare a dependency on `helper`'s coordinates in its POM with the right `groupId:artifactId:version` and scope.

The command:

```bash
mvn -pl :app -am verify
```

selects `app` and related modules needing to be built in the Reactor. If you run only `-pl :app` from a clean environment without `helper`'s artifact in the repository, Maven may fail to resolve `helper`. That failure belongs to **Reactor project selection/artifact availability**, completely distinct from **transitive scope**.

**Dependency tree does not equal JAR contents.** With default `jar` packaging, a project JAR does not automatically bundle all dependency JARs inside. Even though `compile` and `runtime` scopes mark dependencies needed at runtime, the app launcher still must be given the JARs properly: classpath, distribution, packaging plugin, container image, or framework runtime.

Conversely, `mvn test` using the test classpath can succeed while `java -cp target/classes ...` lacks runtime dependencies and fails. That does not necessarily mean the scope table is wrong; it may simply be that launching Java outside Maven omitted dependencies from the classpath.

## 9. Maven commands to check computed scopes

In a project with a POM, use Maven Dependency Plugin:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

In a multi-module Reactor, target the exact project tree you want to inspect. The command:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

runs the goal on the selected projects and those needed to build alongside them. Do not confuse the scope in `helper`'s tree with that artifact's scope in **`app`'s tree**.

An output line looks like:

```text
+- org.apache.commons:commons-lang3:jar:3.14.0:test
```

The trailing `test` describes the scope Maven selected **for the project being displayed**. To find the originally declared scope, inspect the POM of the project directly declaring that dependency, or view the effective POM when inheritance/management alters the original values.

When checking inherited settings and dependency management:

```bash
mvn help:effective-pom
```

When verifying which dependencies the compiler/tests actually see, cross-check `dependency:tree`, Maven goals/phases executed, Surefire reports, and how the program is launched. IDE settings can mask missing POM dependencies; a clean CI build is a good reproducibility test.

## 10. Common misconceptions and how to handle them

| Misconception | Reality | Appropriate action |
| --- | --- | --- |
| "B's scope in A is always kept in P." | Scope can change per the propagation table. | Look up row P→A and column A→B. |
| "A=test drops all of A's dependencies." | Compile/runtime B via A=test becomes `test`. | Read the `test` row properly. |
| "A=provided drops all of B." | Compile/runtime B via A=provided becomes `provided`. | Read the `provided` row properly. |
| "A=compile, B=provided yields B=provided." | The `provided` column gives `—`. | Conclude B is omitted via A. |
| "A=runtime, B=compile yields B=compile." | B becomes `runtime`. | Check runtime/test classpaths. |
| "B=test in P proves B is `test` in A." | B can be `compile` in A and become `test` in P. | Check A's POM and P's tree. |
| "One branch showing `—` means B doesn't exist in P." | B may arrive via another branch or direct declaration. | Check the full graph. |
| "Having a version in `dependencyManagement` means B is added." | Management does not add dependencies. | Check actual `<dependencies>`. |
| "Maven puts `import` scope on the classpath." | `import` is only for BOMs in management. | Do not use `import` as a JAR dependency. |
| "If tests run, the product surely has all runtime JARs." | Test classpath can be broader than app runtime. | Inspect actual packaging/launch setup. |

Common Java errors to distinguish:

- `package ... does not exist` during compile: the class exists only in `test`/`runtime` scope or the dependency is undeclared for the source module.
- `ClassNotFoundException` / `NoClassDefFoundError` at runtime: a JAR may be missing on the runtime classpath due to `optional`/`exclusions`/scope or the launcher omitting libraries.
- `NoSuchMethodError` after a version bump: usually check version mediation and binary compatibility.
- Tests failing only in CI: beyond scope, check profiles, Surefire, JDK, network, and test environment conditions.

Never fix these errors by manually copying JARs into the source tree or adding libraries only in IDE settings, as doing so ruins Maven build reproducibility.

## 11. 5-step procedure to read the table accurately in exercises and real projects

1. **Identify P, A, B:** P is the project whose scope you are calculating; A is the direct dependency; B is the dependency declared by A.
2. **Find P→A's scope:** from P's dependency declaration; if `<scope>` is absent, default is `compile` unless management alters the effective value.
3. **Find A→B's scope:** from A's dependency declaration, factoring in effective POM management rules.
4. **Look up row/column in the 4×4 table:** if the cell gives `compile`, `provided`, `runtime`, or `test`, derive the classpaths; if `—`, B is omitted along that specific branch only.
5. **Verify with actual Maven:** read `dependency:tree` for the target project, inspect optional/exclusions/management/conflicts, and run the corresponding build or tests.

Try solving on your own:

```text
P --provided--> A --runtime--> B
Row provided, column runtime => B=provided in P
B is on P's compile/test classpaths, not on the main runtime classpath
```

```text
P --compile--> A --test--> B
Row compile, column test => B is omitted via branch A
If P needs B directly, P must declare the dependency with the right scope
```

**Conclusion:** the transitive dependency scope table does not ask "what is an artifact's absolute scope?", it asks **"what is B's scope when it reaches project P along path P→A→B?"**. Getting it right means associating scopes with **directed edges** and evaluating results from the perspective of the project in question.

### Official documentation

- [Apache Maven — Introduction to the Dependency Mechanism, transitive scope table](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven Dependency Plugin 3.6.1 — dependency:tree](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.6.1/tree-mojo.html)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)

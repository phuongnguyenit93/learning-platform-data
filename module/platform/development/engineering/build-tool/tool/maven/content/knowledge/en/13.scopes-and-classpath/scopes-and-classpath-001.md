# Maven dependency scope: how do classpaths and transitivity work?

## 1. The right mindset: scope answers two questions

In Maven, a dependency is not only identified by `groupId`, `artifactId`, `version`, `type`, and `classifier`. The **`scope`** attribute determines two very important things:

1. **Which classpath receives the dependency?** Does the Java compiler see the library when compiling main code? Does the test compiler see it? When running the application, is the library on the runtime classpath prepared by Maven?
2. **How does the dependency propagate to other projects?** If A depends on B and B depends on C, does A automatically see C? Can the scope of C in A differ from the scope that B declared?

Example configuration of a direct dependency in `pom.xml`:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <scope>compile</scope>
</dependency>
~~~

`compile` here affects the classpaths used to compile, run, and test the project, and it can also be propagated through transitive dependencies. If `<scope>` is omitted completely, Maven uses **`compile` by default**.

A diagram to distinguish them:

~~~text
                        current project
                              |
              +---------------+----------------+
              |               |                |
          compile CP       test CP         runtime CP
              |               |                |
        javac main code   compile/run      run main code
                          tests            with dependencies
                              |
                    scope determines
                    entries in each CP

Project A  --dependency-->  Project B  --dependency-->  Library C
                scope A→B                   scope B→C
                              |
                      resulting scope of C
                      inferred by Maven for A
~~~

**Classpath** is the set of directories/classes/JARs that the Java compiler, test runner, or JVM is allowed to search for classes. Maven scope does not directly modify the classloader of an arbitrary program; Maven plugins and how you launch Java must use the classpath selected by Maven. If you manually run `java -cp target/classes ...`, you **only** provide the classes in `target/classes`, without automatically placing every dependency on the classpath.

## 2. Classpaths to distinguish

When saying "the library is on the classpath", specify the moment:

| Context | Main contents | Example action |
| --- | --- | --- |
| **Main compile classpath** | Dependencies needed to compile `src/main/java` | `maven-compiler-plugin:compile` |
| **Test compile classpath** | Compiled classes of main code and dependencies needed for `src/test/java` | `maven-compiler-plugin:testCompile` |
| **Test runtime classpath** | Main code, test code, and dependencies used when tests run | `maven-surefire-plugin:test` |
| **Application runtime classpath** | Application code and libraries needed to run the application normally | `exec:java` with `classpathScope=runtime`, or the runtime classpath set up by a launcher |

Maven also has a classpath resolution mechanism by scope used by plugins, such as the `compile`, `runtime`, and `test` levels; in practice, both **test compile** and **test execution** need a richer set of libraries than the main compile classpath. Do not confuse "test runtime" with "application runtime": JUnit may be needed when running tests, but not when running the application delivered to users.

A regular JAR packaged by the Maven JAR Plugin is typically a **thin JAR**: it contains the project's classes/resources and **does not automatically pack all dependency JARs inside**. Scope only determines which libraries are selected for each context; wanting a *fat/uber JAR* requires separate packaging/plugin configuration, such as the Maven Shade Plugin. When deploying a WAR, the `provided` scope is also used to avoid bundling libraries already supplied by the container.

## 3. Six Maven scopes and actual behavior

Maven has six standard scopes: `compile`, `provided`, `runtime`, `test`, `system`, `import`.

### 3.1. `compile` — default, most common

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <scope>compile</scope>
</dependency>
~~~

Main code can `import org.apache.commons.lang3.StringUtils;` at compile time. The library is also available during testing and when running the application, if the runtime launcher provides the dependency classpath. `compile` can **propagate transitively** to projects that consume your library.

You can omit `<scope>compile</scope>` because it is the default value. It is best practice to directly declare libraries that the project source code actually uses, even if they happen to be present via another library.

### 3.2. `provided` — available at compile time, supplied externally at runtime

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Code in a web app can compile against Servlet API classes, while a compatible Servlet container is expected to supply them when the application runs. Maven puts `provided` dependencies on the main compile and test classpaths, and **does not include them in the application runtime classpath handled by Maven**. It is not exported as a regular transitive dependency to other projects.

This is a **deployment contract**, not a promise that the classes definitely exist in production: if the runtime does not supply the right API version, the application can still encounter `ClassNotFoundException` or `NoClassDefFoundError`. For Java SE applications typically run with `java -cp`, you should not use `provided` just to reduce JAR size when no runtime actually supplies the library.

### 3.3. `runtime` — not needed to compile main code, but needed when running

For example, a JDBC driver when main code only calls the standard `java.sql` API:

~~~xml
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <version>2.2.224</version>
    <scope>runtime</scope>
</dependency>
~~~

If main code only uses `DriverManager.getConnection(...)` and does not directly import H2 classes, the program does not need H2 to **compile** main code, but needs the driver when **running**. Maven puts `runtime` on the application runtime classpath and the test classpath, and **not** on the main compile classpath.

Conversely, if `src/main/java` directly imports `org.h2.Driver`, main code **needs** H2 at compile time; in that case `runtime` can cause javac to report `package org.h2 does not exist`. Fix this by reviewing the code design and choosing the appropriate scope, rather than forcing every library to `runtime`.

### 3.4. `test` — only for compiling/running tests

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

JUnit is used by test code, is not needed for `src/main/java`, and should not be a runtime dependency of a regular product. `test` is present on the test compile/test runtime classpaths, but is not on the main compile or application runtime classpaths. It is not automatically propagated as a transitive dependency to other projects consuming the main JAR.

**Important:** If main source uses JUnit classes, that is an architectural issue or wrong scope; do not reflexively change `test` to `compile`—identify the API actually needed in production.

### 3.5. `system` — references a JAR on a local path, not recommended

Example illustrating `system` syntax (not a complete POM):

~~~xml
<dependency>
    <groupId>vendor.local</groupId>
    <artifactId>legacy-api</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/lib/legacy-api.jar</systemPath>
</dependency>
~~~

Maven does not retrieve this artifact from a repository, using a local file path instead. The build becomes less reproducible when the file does not exist on CI machines or other developers' machines. `system` is a special case with behavior close to `provided` on some classpaths, **not a normal way to download libraries or distribute dependencies**.

Better practice: put properly licensed JARs into a **private repository** and declare the dependency using GAV with the scope actually needed (`compile`, `runtime`, or `test`). Do not use `systemPath` to arbitrarily point to JARs in a JDK 17 installation; standard JDK classes do not need Maven dependency declarations.

### 3.6. `import` — only used in dependency management with a BOM POM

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

`import` is only valid for `type=pom` dependencies inside `<dependencyManagement>`. It **imports the list of managed versions/rules** from the BOM into the dependency management model, and **does not** place the BOM itself on the compile/test/runtime classpath.

After importing the BOM, the project still needs to declare the dependencies it actually uses:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The version can come from the BOM. `dependencyManagement` specifies how to **manage** dependencies; it does not mean the artifact is automatically added to the project without an actual dependency path.

## 4. Classpath table for directly declared dependencies

For a **direct** dependency, the common cases are:

| Direct scope | Main compile | Test compile/test runtime | App runtime | Propagates to consuming project |
| --- | :---: | :---: | :---: | --- |
| `compile` | Yes | Yes | Yes | Yes, according to transitivity rules |
| `provided` | Yes | Yes | No | Not exported directly as a normal dependency |
| `runtime` | No | Yes | Yes | Yes, combining scope along the dependency path |
| `test` | No | Yes | No | Not exported directly |
| `system` | Depends on provided/transport-like mechanism | Depends on mechanism | Should not be used for distribution | Not used as a repository transitive mechanism |
| `import` | No | No | No | Only affects dependency management |

The table represents **dependency resolution in Maven**; a test plugin can customize the classpath, and the runtime environment can also provide its own libraries. Do not infer everything available on the JVM solely from the scope name.

For the four commonly used scopes, you can remember:

~~~text
compile  : main compile + test + runtime
provided : main compile + test, NOT app runtime
runtime  : test + runtime, NOT main compile
test     : test compile/test run only
~~~

**Distinguishing the statement "`provided` is not transitive" from an internal tree case:** If project X declares a dependency A with scope `provided`, when Maven resolves A's dependencies **to build X**, certain compile/runtime dependencies under A can still appear in X's `provided` scope according to the combination table in section 6. However, another project consuming artifact X will **not automatically receive the `provided` dependency declared by X**. These are two different moments resolving two different dependency trees, with no contradiction.

## 5. Transitive dependency: A → B → C

Suppose:

~~~text
A (application)
└── B (direct library of A)
    └── C (direct library of B)
~~~

A only lists B in `pom.xml`. When Maven resolves B, it reads B's POM to find C. If scope/optional/exclusions/version mediation rules allow it, C becomes a **transitive dependency** of A.

For example: `B` uses Commons Lang in main code, and `A` depends on B with scope `compile`. Maven will normally put Commons Lang on A's compile/runtime classpaths with an effective scope of `compile`.

However, **not every child dependency is pulled in with its original scope**. Maven has rules to combine:

- **Scope of B in A** — declared directly by A.
- **Scope of C in B** — declared by B.
- **Effective scope of C in A** — the result Maven computes after traversing the edge A→B.

This is why scope restricts both classpaths and transitivity. A dependency in B's `test` scope does not automatically become a test dependency of A; if A wants to test with C, A must declare C directly or receive it through another valid path.

## 6. Official transitive scope combination matrix

The table below applies to the scopes `compile`, `provided`, `runtime`, and `test` in the A→B→C example, according to Apache Maven's **Introduction to the Dependency Mechanism** documentation. The row is the **scope of B declared directly in A**. The column is the **scope of C declared in B**. The cell is the effective scope of **C in A**.

| Scope A→B \ Scope B→C | `compile` | `provided` | `runtime` | `test` |
| --- | --- | --- | --- | --- |
| **`compile`** | `compile` | Omitted | `runtime` | Omitted |
| **`provided`** | `provided` | Omitted | `provided` | Omitted |
| **`runtime`** | `runtime` | Omitted | `runtime` | Omitted |
| **`test`** | `test` | Omitted | `test` | Omitted |

"Omitted" means **that transitive path does not bring C into A**. If A declares C directly or has another dependency path that is not excluded, C can still appear in the final dependency graph. Therefore, do not conclude "C is nowhere" from a single omitted cell.

### 6.1. Four typical scenarios

**Case 1: A→B `compile`, B→C `compile`.**

~~~text
A
└── B : compile
    └── C : compile  → C is visible in A with scope compile
~~~

A can use C during compilation, execution, and testing. However, if A's code directly imports C's classes, you should declare C directly to avoid depending on B's internal structure.

**Case 2: A→B `compile`, B→C `runtime`.**

~~~text
A
└── B : compile
    └── C : runtime → C has scope runtime in A
~~~

C is on A's runtime/test classpath, but not on the main compile classpath. This is how an implementation/driver needed only at runtime is carried along through a library.

**Case 3: A→B `runtime`, B→C `compile`.**

~~~text
A
└── B : runtime
    └── C : compile → C has scope runtime in A
~~~

Even though B needs C when compiling, A only needs B at runtime. Therefore Maven brings C to A's runtime without needing to put C on A's compile classpath.

**Case 4: A→B `compile`, B→C `test` or `provided`.**

~~~text
A
└── B : compile
    ├── C : test     → C does not travel to A via this transitive path
    └── D : provided → D does not travel to A via this transitive path
~~~

B's unit tests do not force B's users to bring JUnit into runtime. If B compiles against a `provided` Servlet API, then the container A runs on must provide the matching API; Maven does not export it as a compile dependency of A.

### 6.2. When B is declared `test` by A

Suppose A uses B only for testing:

~~~text
A
└── B : test
    ├── C : compile → C takes scope test in A
    └── D : runtime → D takes scope test in A
~~~

C and D can support A's tests, but do not belong to A's application runtime. This explains why a test helper library can pull many dependencies onto the test classpath without directly increasing the product's runtime dependencies.

**What not to do:** treat scope as linear addition or "keep the narrower scope." The matrix is a defined Maven rule; `compile + runtime` gives `runtime`, whereas `provided + runtime` gives `provided`—it cannot be guessed with a simple generic rule.

## 7. Java 17 multi-module Maven example: observing transitivity in practice

We create a reactor with two modules: `library` and `application`.

- `library` directly uses **Commons Lang** in its source code, scope `compile`.
- `library` declares **Commons IO** with scope `runtime`, simulating a library that uses an implementation/helper at runtime.
- `application` directly depends on `library` with scope `compile`.
- `application` uses **JUnit Jupiter** with scope `test`.
- Java `Main` demonstrates that Commons IO can be loaded via the **runtime classpath** while the app does not import it at compile time.

To avoid accidentally depending on local plugin versions, the POM pins compiler, surefire, and exec plugin versions suitable for Java 17. These versions are only example versions, **not a claim of being the latest**.

### 7.1. Structure

~~~text
scope-lab/
├── pom.xml
├── library/
│   ├── pom.xml
│   └── src/main/java/demo/library/TextTools.java
└── application/
    ├── pom.xml
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/MainTest.java
~~~

Files are placed at the standard `src/main/java` and `src/test/java` paths. In Maven commands, the root directory is `scope-lab/`.

### 7.2. Parent `scope-lab/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.scope</groupId>
    <artifactId>scope-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>library</module>
        <module>application</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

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
        </plugins>
    </build>
</project>
~~~

`<modules>` allows the Reactor to build modules in dependency order. `<parent>` in child POMs lets modules inherit the Java and plugin versions. Aggregation (`modules`) and inheritance (`parent`) are two different mechanisms; the example declares both for reproducibility.

### 7.3. `library/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo.scope</groupId>
        <artifactId>scope-lab</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>library</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
            <scope>compile</scope>
        </dependency>

        <dependency>
            <groupId>commons-io</groupId>
            <artifactId>commons-io</artifactId>
            <version>2.16.1</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
</project>
~~~

In `library`, Commons Lang belongs to the compile classpath, and Commons IO belongs to the runtime/test classpath. Commons IO is declared even though the sample `library` code does not call it yet: the goal of the example is to **observe propagation of the `runtime` scope**. In production code, only keep a dependency if it is truly needed; do not copy unnecessary dependencies into a real project.

### 7.4. `library/src/main/java/demo/library/TextTools.java`

~~~java
package demo.library;

import org.apache.commons.lang3.StringUtils;

public final class TextTools {
    private TextTools() {
    }

    public static String title(String text) {
        return StringUtils.capitalize(StringUtils.trimToEmpty(text));
    }
}
~~~

`StringUtils` is a Commons Lang class. `library` needs the `compile` dependency because the Java code imports it directly.

### 7.5. `application/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo.scope</groupId>
        <artifactId>scope-lab</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>application</artifactId>

    <dependencies>
        <dependency>
            <groupId>demo.scope</groupId>
            <artifactId>library</artifactId>
            <version>1.0.0</version>
            <scope>compile</scope>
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
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <mainClass>demo.app.Main</mainClass>
                    <classpathScope>runtime</classpathScope>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`application` does not need to declare Commons Lang/IO directly so Maven can demonstrate **transitivity** through `library`; however, if `application` starts importing APIs from these libraries directly in main code, **good practice is to add the corresponding direct dependency**. In the example, `Main` only imports `TextTools`; Commons IO is checked via reflection for the lesson, not as a production app API.

### 7.6. `application/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.library.TextTools;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws ClassNotFoundException {
        System.out.println(TextTools.title("  hello maven  "));

        Class.forName("org.apache.commons.io.IOUtils");
        System.out.println("runtime IOUtils=available");
    }
}
~~~

Because `Class.forName` only takes a class name string, main code does not import `IOUtils` and thus does not need Commons IO on the main compile classpath. When the exec plugin runs with the `runtime` classpath, the class from Commons IO can be loaded. That is an intentional illustration of the role of the `runtime` scope.

### 7.7. `application/src/test/java/demo/app/MainTest.java`

~~~java
package demo.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import demo.library.TextTools;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void formatsText() {
        assertEquals("Hello maven", TextTools.title("  hello maven  "));
    }
}
~~~

This is a real JUnit 5 unit test using `junit-jupiter` with scope `test`. The test lives under `src/test/java`, so it does not make JUnit a runtime dependency of the product.

## 8. Running and verifying the result

Requires **JDK 17+** along with a compatible Maven and repository connectivity to download dependencies and plugins. From the `scope-lab/` directory:

~~~bash
mvn -B -ntp clean install
~~~

Maven Reactor builds parent → `library` → `application`; it compiles Java, runs tests, and packages artifacts. `install` installs `library` and `application` into the Maven local repository so standalone plugin invocations on the child module can resolve dependencies between the two modules. On a standard project, the command succeeds with `BUILD SUCCESS` and the `formatsText` test PASSES.

Then run the program using the exec plugin configured in `application/pom.xml`:

~~~bash
mvn -B -ntp -f application/pom.xml exec:java
~~~

In the example, the **two lines printed by `Main`** are:

~~~text
Hello maven
runtime IOUtils=available
~~~

The console may also contain Maven `[INFO]` lines, so this is the **program's stdout**, not the entire Maven log. If the main class or Commons IO is not placed on the runtime classpath, exec may report a different error; in that case, inspect the POM and dependency tree.

**Do not use `java -cp application/target/classes demo.app.Main` to prove Maven is broken.** With that command, the JVM classpath only contains the application's classes, without the JARs for `library`, Commons Lang, and Commons IO. This is the difference between the classpath built by the exec plugin and a manual classpath.

### Why does Commons IO reach `application`?

Simplified tree:

~~~text
application
├── library                  : compile (direct)
│   ├── commons-lang3        : compile (transitive)
│   └── commons-io           : runtime (transitive)
└── junit-jupiter            : test (direct)
    ├── junit-jupiter-api    : test (transitive)
    └── ...                  : test (other JUnit parts)
~~~

Other dependencies pulled in by JUnit or plugins can make the actual tree larger. The scope table tells us:

- `application → library:compile` + `library → commons-lang3:compile` ⇒ `commons-lang3` has effective scope `compile` in application.
- `application → library:compile` + `library → commons-io:runtime` ⇒ `commons-io` has effective scope `runtime` in application.
- `application → junit-jupiter:test` and matching JUnit sub-dependencies ⇒ used only for tests, without turning Commons IO into `test`.

When `application` only has Java source importing `TextTools`, compilation remains valid. When running `Main`, `TextTools` needs Commons Lang, and `Class.forName` checks that Commons IO is on the runtime classpath.

## 9. `dependency:tree`: inspecting the actually selected scopes

Use the Maven Dependency Plugin to inspect the resolved dependency graph instead of guessing from the POM:

~~~bash
mvn -B -ntp -f application/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

After the `install` step above, Maven can resolve `demo.scope:library:1.0.0` from the local repository. An **illustrative excerpt** of the tree is:

~~~text
demo.scope:application:jar:1.0.0
+- demo.scope:library:jar:1.0.0:compile
|  +- org.apache.commons:commons-lang3:jar:3.14.0:compile
|  \- commons-io:commons-io:jar:2.16.1:runtime
\- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
   \- ... (other JUnit modules)
~~~

Do not expect the output to match exact `+-`/`\-` characters or every node position: formatting, dependency plugin version, and sub-dependencies may vary. What matters is checking **coordinates, versions, and effective scopes**.

You can filter by scope in the dependency plugin:

~~~bash
mvn -B -ntp -f application/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dscope=runtime
~~~

The `scope` parameter filters according to the resolution mechanism and should not be naively understood as "print only nodes labeled `:runtime`"; runtime resolution typically includes `compile` dependencies needed for the application to run.

To also see dependencies omitted due to conflict/mediation when supported by the plugin, use:

~~~bash
mvn -B -ntp -f application/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
~~~

In a real project, to search for a specific library:

~~~bash
mvn -B -ntp dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

This is an example of Dependency Plugin filtering. When the `dependency` alias resolves a different plugin version, specific parameters/behavior may vary; for reproducibility, pin the full plugin coordinates and version as in the earlier commands. Besides `tree`, you can consult `dependency:analyze` to detect dependencies that are used but undeclared or declared but unused; bytecode analysis tools have limitations with reflection, annotation processors, and dynamic loading, so results must be reviewed rather than blindly deleting dependencies.

## 10. Intentionally changing scopes to understand classpath errors

A good way to learn is to change **one scope at a time**, run `clean test`/`clean package`, and compare the tree.

### 10.1. Changing `application → library` from `compile` to `runtime`

In `application/pom.xml`, change:

~~~xml
<scope>compile</scope>
~~~

of the `demo.scope:library` dependency to:

~~~xml
<scope>runtime</scope>
~~~

With `Main.java` containing `import demo.library.TextTools;`, the main compile classpath **does not have `library`**. When running `mvn clean package`, `javac` typically reports something like `package demo.library does not exist` or `cannot find symbol`.

This is not a dependency download failure (the artifact may exist), but rather **an inappropriate scope for when the class is needed**. Restore `compile` when main code directly imports `TextTools`.

### 10.2. Changing `application → library` to `provided`

Main Java can still compile because `provided` is on the compile classpath. However, `library` and its effective dependencies along this path **are not on the application runtime classpath supplied by Maven**. When the exec plugin is configured with `runtime`, running the application may fail to find `demo.library.TextTools`.

`provided` only makes sense if **another runtime will supply those exact classes**, such as an app server/container. In the CLI example there is no external provider, so choosing `provided` is wrong.

### 10.3. Changing JUnit from `test` to `compile`

In `application/pom.xml`, if you change JUnit Jupiter to `compile`, main compile/runtime can receive JUnit and its valid accompanying dependencies, making the dependency surface wider than necessary. Do not put JUnit in `compile` scope just because tests must import JUnit; `test` itself is sufficient for `src/test/java`.

### 10.4. Changing Commons IO from `runtime` to `test` in library

When `library` attaches Commons IO at scope `test`, that dependency is no longer propagated through `library` to become a runtime dependency of `application`. `Class.forName("org.apache.commons.io.IOUtils")` in `Main` can cause a `ClassNotFoundException` when running with the app's runtime classpath. That `library` builds successfully does not prove Commons IO is still available and present in the app.

**After the experiment**, restore the original POMs and run:

~~~bash
mvn -B -ntp clean install
mvn -B -ntp -f application/pom.xml exec:java
~~~

Because Maven resolves dependencies from POM metadata, if you change a scope and only run a goal from another module against an older artifact/POM in the local repository, the output may not reflect the change yet. Rebuild/reinstall the reactor properly before comparing.

## 11. `provided` and container environments: not "an unneeded dependency"

Suppose a web application compiles Servlet code:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Java code using `HttpServlet` needs the Servlet API at compile time. However, a container supporting Jakarta Servlet 6 provides those classes when deploying the WAR. Packaging another incompatible copy of the Servlet API into the application's runtime libraries can cause classloader conflicts.

**Key takeaways to understand accurately:**

- `provided` is a declaration that the deployment environment supplies the dependency; it is not a build speed-up switch.
- Maven includes `provided` on compile/test classpaths, not on the normal application runtime dependency classpath.
- For WARs, packaging plugins and containers have their own rules regarding `WEB-INF/lib`. Do not confuse Maven's runtime classpath with the entire classpath on the server.
- If the web app runs in an environment that does not provide the right Servlet API, missing-class errors can still occur.

For `spring-boot` or frameworks that package executable JARs/WARs with custom plugins, how dependencies are placed into the artifact may have framework-specific behavior. To conclude whether a library is inside the **final artifact**, check the packaging plugin and inspect the actual JAR/WAR rather than looking only at the scope table.

## 12. How do `optional` and `exclusions` affect transitivity?

Scope is not the only mechanism that makes a dependency "disappear." Maven also has `optional` and `exclusions`.

### 12.1. Optional dependencies

A library `B` can use `C` as an optional feature:

~~~xml
<dependency>
    <groupId>demo.libs</groupId>
    <artifactId>feature-c</artifactId>
    <version>1.0.0</version>
    <optional>true</optional>
</dependency>
~~~

If `B` declares C as optional, project A consuming B **does not automatically pull C in along that transitive path**. If A wants to use feature C, A must declare C directly in A's POM. Optional does not mean C is removed from **B's own** classpath when B builds/tests; it primarily affects consumers of B.

### 12.2. Exclusions on a dependency edge

A project A can exclude a child dependency when pulling in B:

~~~xml
<dependency>
    <groupId>demo.libs</groupId>
    <artifactId>library-b</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>demo.libs</groupId>
            <artifactId>unwanted-c</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

An exclusion applies along the **dependency path going through the declaration of B**. It does not guarantee C cannot appear through another path in the dependency graph. Nor should exclusions be used to hide a version error without first identifying who needs which library.

`optional` and `exclusion` are not seventh/eighth scopes. They control whether a node appears in the graph; once a node is selected, scope still controls the corresponding classpaths.

## 13. Version mediation: why do you see a different version than expected?

When an artifact appears through multiple paths:

~~~text
application
├── library-A : compile
│   └── utility:1.0 : compile
└── library-B : compile
    └── utility:2.0 : compile
~~~

Maven does not simply put both versions onto the same regular classpath. Maven's *dependency mediation* rule chooses the **nearest definition**: the path closest to the project wins; if depths are equal, the declaration appearing earlier in the dependency tree wins. This can lead to an unexpected library version when dependency ordering or graph structure changes.

Points to distinguish:

- **Scope propagation** determines which paths are included and what the resulting scope is.
- **Version mediation** determines which version is selected when multiple paths mention the same artifact.
- **`dependencyManagement`** allows applying a managed version/scope to matching dependencies and can take precedence over transitive dependency mediation results.
- **A direct dependency** in the project usually creates the shortest path to that artifact and makes version intent explicit.

Example of version management in a parent (this is an **XML snippet**, not a complete POM):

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

This snippet alone **does not yet add Commons Lang to the classpath**. It only manages the version when the dependency is used directly or appears via a valid path according to Maven rules. Do not treat dependency management as a mechanism to "force-add a library."

Another trap: the project's `<dependencyManagement>` **does not automatically control the internal dependency graph of Maven plugins**. Plugin dependencies have their own mechanism under `<build><plugins>`/`<pluginManagement>`; do not assume project dependency management has resolved conflicts inside a plugin.

## 14. Direct vs. transitive dependencies: how should you declare them?

Maven automatically pulling transitive dependencies keeps POMs concise, but **overusing** this feature can make your code implicitly depend on another library's internals.

For example, initially the app only calls `TextTools.title`, so it only needs to declare `demo.scope:library` directly. But if one day `Main.java` imports `org.apache.commons.lang3.StringUtils` and calls that API directly, the app now **directly depends on Commons Lang in source code**. You should add to `application/pom.xml`:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
    <scope>compile</scope>
</dependency>
~~~

That way, if `library` switches its implementation to another library, the app still declares the dependency it uses. This also keeps the POM aligned with clean module design.

A `runtime` library like a JDBC driver is usually needed in the package/runtime classpath, yet if the app does not import driver-specific APIs it can stay at runtime scope. In the training example, Commons IO sits in library to demonstrate propagation; in real applications, whichever component has a direct runtime contract with a library should take responsibility for declaring it appropriately.

**Do not conclude that all transitive dependencies are bad.** They are a core feature of Maven. The rule is to declare **the dependencies that the source/module itself has a direct usage contract with**, and monitor the transitive graph via tests, dependency scanning, and version policies.

## 15. Test classpath: `test` scope does not mean "used only during `mvn test`"

A test-scoped dependency can be resolved whenever Maven executes **any goal requiring the test classpath**, not just when the command stops at the `test` phase. For example, `mvn verify` normally runs through compile/test phases and uses test information in subsequent plugins.

- `src/main/java` cannot compile code importing JUnit simply because JUnit is `test`.
- `src/test/java` is compiled against JUnit and the required classes from main code.
- Surefire/Failsafe use the test classpath according to plugin configuration.
- `target/classes` is the main code output; `target/test-classes` is the test code output.
- Normal Java application execution does not automatically include `target/test-classes` or test-scoped JARs.

**Do not confuse dependency scope with Maven phase names**: `runtime` is not a phase, while `test` is both a lifecycle phase and a dependency scope name — yet they are two different concepts.

If main code imports a class from a `runtime` dependency and the compiler cannot find it, the cause is not missing test files; inspect the main compile classpath. If running tests reports missing classes, inspect the test runtime classpath, transitive/optional dependencies, and the launcher plugin.

## 16. Distinguishing project dependencies and plugin dependencies

A POM can contain:

~~~xml
<dependencies>
    <!-- Libraries used by application/test code -->
</dependencies>
~~~

and:

~~~xml
<build>
    <plugins>
        <!-- Tools executing Maven goals, e.g., compiler/surefire -->
    </plugins>
</build>
~~~

A Maven plugin can pull its own plugin dependencies to execute a goal. Those dependencies **do not automatically become compile/runtime libraries for the application code**.

For example:
- Maven Compiler Plugin needs its own plugin libraries to operate, which does not put them on the project runtime classpath.
- JUnit `test` is used by the project in tests and should not be confused with Surefire's internal dependencies.
- When configuring plugin `<dependencies>`, you are modifying the **plugin realm**/how the plugin runs, not declaring a project dependency for `Main.java`.
- Project `dependencyManagement` manages project dependencies and does not automatically change versions of plugin transitive dependencies.

When encountering `ClassNotFoundException`, first determine whether the error occurred in the **application**, **test runner**, **Maven plugin**, or **container runtime**. Each has a different classloader/classpath; changing scopes in `<dependencies>` will not fix plugin errors.

## 17. Are Maven classpaths and artifact contents the same?

Not completely. Scope affects dependency selection; the final artifact depends on the packaging plugin.

| Case | What Maven normally does | What to verify |
| --- | --- | --- |
| Default JAR | Packages project code/resources into a regular JAR | The JAR does not automatically contain all dependency JARs |
| Maven Exec Plugin | Builds classpath by `classpathScope` and runs `main` | Is the plugin configured with `runtime` or `test`? |
| WAR | Packages web app per Maven WAR Plugin and scope rules | `provided` is usually omitted from `WEB-INF/lib`; container must supply it |
| Maven Shade Plugin | Can merge multiple dependencies into one JAR | Which filters/exclusions/transformers and dependency scopes are applied? |
| Docker image | Can copy JAR, libs, and launcher into the image | Are the entry point and runtime libs actually present? |
| Application server | Provides many libraries in the server classloader | Are versions and visibility between webapp/server compatible? |

An application where `mvn package` succeeds can still hit `NoClassDefFoundError` on deployment if the launcher lacks runtime dependencies. Conversely, a `provided` class may exist on the server while missing from the classpath when run standalone on a laptop. Maven cannot guarantee that every external runtime variant matches the build environment.

## 18. Diagnosing classpath errors by stage

| Error/symptom | Suspected stage | Check |
| --- | --- | --- |
| `package ... does not exist` in `src/main/java` | Main compile | Is there a direct dependency with proper `compile`/`provided` scope? Is it set to `runtime`/`test`? |
| `package org.junit.jupiter.api does not exist` in test code | Test compile | Is JUnit `test` declared, and did dependency resolution succeed? |
| `ClassNotFoundException` when running app | Application runtime | Does the launcher have the runtime classpath, and are `runtime`/`compile` dependencies included? |
| `NoClassDefFoundError` when running on server | Runtime/classloader | Is a `provided` library missing, is there a version conflict, or a missing transitive dependency? |
| `NoSuchMethodError` despite class existing | Runtime version/linkage | Version mediation, different compile/runtime dependency versions, classloader |
| JAR builds but fails to launch with `java -jar` | Packaging/launcher | Manifest/Main-Class, thin/fat JAR, dependency classpath |
| Test library leaks into product | Custom scope/packaging | Was a test dependency changed to `compile`, or how is shade/assembly configured? |
| Dependency missing from tree | Graph selection | Parent dependency's `test`/`provided`, optional, exclusions, profile, wrong module |
| Dependency appears with unexpected scope | Transitive propagation | Trace A→B→C and the combination matrix |
| Version differs from library POM | Mediation/management | Check full tree, direct version, `dependencyManagement`, BOM |

A systematic debugging approach:

1. **Identify the missing class** and the library containing it, if known.
2. **Identify when the error happens**: `compile`, `testCompile`, Surefire, exec, packaging, or production runtime.
3. **Inspect the dependency tree of the right module**; do not read only the parent POM.
4. **Cross-check scopes**, both direct and across all relevant transitive paths.
5. **Verify the final version** via tree, dependency management, BOM, and exclusions.
6. **Inspect the artifact/launcher** if the error only happens after Maven reports BUILD SUCCESS.
7. **Fix at the source**: correct scope, direct dependency, runtime packaging, managed version, or justified removal/exclusion.
8. **Re-run in the proper environment** and verify tests/output, without relying on stale JARs or caches.

With dependency resolution failures (HTTP 401/403, artifact not found, TLS), the issue may be repositories/settings rather than scope. Before editing scopes, distinguish clearly between **failing to download a JAR** and **the JAR downloading fine but not being on the classpath of the running goal**.

## 19. `dependency:tree` and inspection tools

Useful commands for the current project:

~~~bash
mvn -B -ntp dependency:tree
mvn -B -ntp dependency:analyze
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

- **`dependency:tree`**: inspects the resolved graph and effective scopes; filter by artifact when needed.
- **`dependency:analyze`**: suggests used-undeclared or unused-declared dependencies. It can produce false positives/negatives with reflection, generated code, service providers, and runtime-only classes.
- **`help:effective-pom`**: views dependencies/management after inheritance and profile activation, though it does not replace the resolved tree.
- **`mvn -version`**: checks the Maven/JDK used to build; needed when `maven.compiler.release` or tooling mismatches occur.

If CI builds use specific profiles or settings, pass the same `-P`, `-D`, and `-s` flags so diagnostic tools reflect the failing build accurately. Do not assume local machine results represent the production classpath.

When sharing `effective-pom.xml`, dependency trees, or debug logs, scrub internal repository names/URLs, paths, usernames, and tokens. Do not paste `-X` logs containing secrets onto public forums.

## 20. Common misconceptions

**Myth 1:** "If a dependency is declared in the POM, Java will always find its classes."  
**Fact:** Maven must select it into the **classpath of the specific stage**; `test` scope does not help main compile, and `provided` is not normally added to runtime.

**Myth 2:** "`compile` means needed only at compile time."  
**Fact:** `compile` is normally present on compile, test, and runtime classpaths.

**Myth 3:** "`runtime` is not needed during tests."  
**Fact:** Runtime dependencies may also be needed for test execution and are placed by Maven on the test classpath.

**Myth 4:** "Child dependencies always keep the scope declared by the parent library."  
**Fact:** Scope is **recomputed via the matrix** based on the transitive path.

**Myth 5:** "`test` dependencies of library B automatically pull into every project A using B."  
**Fact:** B's test dependencies are not exported via normal transitive paths.

**Myth 6:** "`provided` removes the dependency from every environment."  
**Fact:** It is still needed at compile/test time; the deployment runtime must supply it from another source.

**Myth 7:** "`import` places the entire BOM on the classpath."  
**Fact:** BOM import only provides dependency management, not a runtime/compile JAR.

**Myth 8:** "Since the POM has `<dependencyManagement>`, `<dependencies>` is unnecessary."  
**Fact:** Management does not add dependencies by itself; it manages dependencies that are actually declared/resolved.

**Myth 9:** "`mvn package` builds a fat JAR with all compile/runtime deps."  
**Fact:** Regular JARs do not bundle dependencies; check the packaging plugin and how the launcher constructs the classpath.

**Myth 10:** "Every JAR under `~/.m2/repository` is on the classpath."  
**Fact:** The local repository is an artifact store, whereas the classpath is chosen by Maven/plugins/launchers based on the graph, scopes, and environment.

## 21. Exercises with answers

1. **A→B compile, B→C runtime. What scope does C have in A?** `runtime`. It is present when running and testing A, not on A's main compile classpath.
2. **A→B runtime, B→C compile. What scope does C have in A?** `runtime`, because the edge A→B is only needed for runtime.
3. **A→B compile, B→C test. Does A get C through this path?** No. To have C for A's tests, declare C directly with `test` or obtain it via another valid path.
4. **A→B provided, B→C compile. What scope does C have in A's graph?** `provided`, per the combination table; do not infer that C is exported from artifact A to another project.
5. **A→B test, B→C runtime. What scope does C have in A?** `test`. It helps tests, but is not part of A's application runtime.
6. **An application directly imports a class from library D, which has `runtime` scope. What is likely to happen?** A main compile classpath error; if main code needs D at compile time, consider `compile` or redesigning so it is only needed at runtime.
7. **Unit tests use JUnit Jupiter. What scope is appropriate?** `test`, because JUnit is not a normal runtime dependency of the application.
8. **A WAR application compiles against a container-supplied Servlet API. Which scope is usually appropriate?** `provided`, provided the container actually supplies a compatible API.
9. **Does importing `junit-bom` automatically put JUnit API on the classpath?** No. You still need an actual dependency declaration with the appropriate groupId/artifactId.
10. **Why does `ClassNotFoundException` occur when running `java -cp target/classes`, even though `mvn exec:java` succeeds?** Because the manual `java -cp` command is not given the runtime dependency classpath selected by the exec plugin.
11. **The same library has version 1 via a short path and version 2 via a long path. Which does Maven normally pick?** Nearest to the project, unless other direct/management/mediation rules intervene.
12. **Library B marks C as optional. Does app A using B automatically see C?** Not via that path. A must declare C if needed.
13. **If an exclusion removes C through B, can C still appear in A?** Yes, if another valid dependency path brings C in.
14. **Which command helps inspect effective scopes and transitive origins?** `mvn dependency:tree` or the version-pinned goal of the Maven Dependency Plugin.
15. **A library has classes used directly in the app, currently arriving only via a transitive dependency. What should you do?** Declare the direct dependency in the app with the appropriate scope to reflect the code contract.

## 22. Checklist for choosing the scope of a new dependency

- [ ] Does `src/main/java` directly import the library's API? Consider `compile`, unless the runtime/container is responsible for supplying it, in which case `provided`.
- [ ] Is the library only needed when running the app, with main code not using specific APIs to compile? Consider `runtime`.
- [ ] Used only in `src/test/java` or by the test runner? Use `test`.
- [ ] Does the actual runtime environment provide the library and a compatible version? Verify before using `provided`.
- [ ] Can a Maven repository be used instead of a local file path? Avoid `system`.
- [ ] Need a BOM to manage versions? Use `import` in `dependencyManagement`, then declare the needed dependencies.
- [ ] If the library exports dependencies, have you checked the **transitive scope table** and consumer classpath?
- [ ] If source directly uses a transitive library, have you declared a clear direct dependency?
- [ ] If there are version conflicts, have you checked `dependency:tree`, `dependencyManagement`, nearest definition, and ordering?
- [ ] If runtime fails, have you checked packaging/launcher instead of just changing scopes?
- [ ] If trimming dependencies, do you understand the impact of `optional` and `exclusions` on each path?
- [ ] Have you run build/tests and verified in the actual deployment environment before releasing?

## Official Apache Maven documentation

- [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scope definitions, transitive combination table, mediation, management, optional/exclusion, and system scope.
- [Maven Dependencies](https://maven.apache.org/repositories/dependencies): explains dependency scopes and classpaths.
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): outputs the dependency tree, verbose mode, and scope filters.
- [Maven Dependency Plugin — dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html): analyzes used/unused dependencies.
- [Maven Project Object Model](https://maven.apache.org/pom.html): syntax for `<dependencies>`, `<dependencyManagement>`, scopes, optional, and exclusions.

**Conclusion:** `scope` is the rule governing **which classpaths a dependency appears on** and **how dependencies traverse A→B→C edges**. To interpret Maven's behavior accurately, ask **where am I building/testing/running?** and **through which path does the dependency enter the project?**; use `dependency:tree` to verify effective scopes rather than looking only at an isolated `<scope>` tag in the POM.

# Scala, Groovy, and How Language Plugins Extend the Build Model

**Topic:** Build Tool Gradle  
**Knowledge Group:** Gradle Ecosystem

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish Gradle's **Groovy DSL** from the **Groovy language** used in source code and the **groovy Gradle plugin** that compiles Groovy sources.
2. Explain how language plugins extend the **Java plugin model** with source sets, configurations, compile tasks, classpaths, lifecycle tasks, documentation tasks, and toolchains.
3. Use core plugins **id 'scala'** and **id 'groovy'**; recognize that they are not external Gradle plugins requiring Plugin Portal markers.
4. Understand **compileScala**, **compileTestScala**, **scaladoc**, **compileGroovy**, **compileTestGroovy**, **groovydoc**, **compileJava**, **classes**, **testClasses**, **jar**, and **check**.
5. Understand the `src/main/scala`, `src/main/groovy`, `src/main/java` layout and **joint compilation** rules for Java/Scala and Java/Groovy.
6. Configure **Scala version**, **Scala SDK/compiler**, **Zinc incremental compiler**, **scalaCompilerPlugins**, Groovy runtime/compiler classpath, and a Java 17 toolchain.
7. Distinguish **java.toolchain** from **Scala compiler toolchain/configurations**; understand Scala binary artifacts with `_2.13`, `_3` suffixes and binary compatibility risks.
8. Use **java-library `api`/`implementation` separation** to decide whether to expose language-specific runtime types or hide them behind a Java façade.
9. Build and run a **Gradle Groovy DSL + Java 17** three-module lab: `scala-lib`, `groovy-lib`, `app`; Java sources and Scala/Groovy sources compile jointly, and the Java app calls both libraries.
10. Verify results using Java 17 **AppCheck** and the **`javac`/`java VerifyOutput`** program with exact stdout.
11. Diagnose missing compiler/runtime classpaths, mismatched Scala/Groovy versions, misplaced source files, compile cycles, runtime `NoClassDefFoundError`, IDE sync issues, incremental compilation, and caches.
12. Distinguish **groovy-gradle-plugin** for creating precompiled Groovy DSL convention plugins from the **groovy** application compilation plugin.
13. Know when to use compiler flags, AST transformations, Scala compiler plugins, and incremental options without applying experimental flags or overriding bytecode targets arbitrarily.
14. Read documentation/reporting commands from Gradle accurately and measure correctness and speed in multi-language builds.

**Key takeaway:** The language of the **build script** and the language of the **source code** are two independent axes. A new language plugin actually adds source sets, tasks, compilation graphs, classpaths, and outputs to the Gradle build model. Properly configuring **source ownership, compiler libraries, runtime variants, and toolchains** matters more than choosing Groovy or Kotlin to write `build.gradle`.

## 1. Three Meanings of "Groovy" to Separate

| Term | Role | Example |
|---|---|---|
| **Groovy DSL** | Gradle configuration syntax | `build.gradle`, `settings.gradle` |
| **Groovy language** | Source language running on the JVM | `src/main/groovy/.../Greeter.groovy` |
| **Groovy plugin** | Core Gradle plugin compiling Groovy sources | `plugins { id 'groovy' }` |
| **Groovy runtime/compiler** | Maven dependency serving app and compiler | `org.apache.groovy:groovy:4.0.24` |
| **groovy-gradle-plugin** | Core plugin supporting precompiled Gradle script plugins | `build-logic/src/main/groovy/*.gradle` |

For example, the following build script uses **Groovy DSL**, yet the project does not need a Groovy source compiler:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

There is no `compileGroovy` just because the file is named `build.gradle`. To make Gradle compile `.groovy` files:

~~~groovy
plugins {
    id 'groovy'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.groovy:groovy:4.0.24'
}
~~~

The Groovy plugin is a core plugin that **extends the Java plugin**, whereas the Maven artifact is the language library on the classpath. Meanwhile, a `build.gradle.kts` written in Kotlin DSL can still apply:

~~~kotlin
plugins {
    groovy
}
~~~

That is still a Groovy project, just with a different configuration DSL. Similarly, a Scala project can use either `build.gradle` or `build.gradle.kts`.

### 1.1. Where Does Scala Fit?

**Scala** is a separate JVM language with its own compiler and standard library. Gradle provides the **core Scala plugin**:

~~~groovy
plugins {
    id 'scala'
}
~~~

The plugin creates `ScalaCompile`/`ScalaDoc` tasks and conventions for Scala sources. **There is no standard Scala DSL replacing Groovy/Kotlin DSL in this example**: Scala is the compiled program language, not a Gradle plugin syntax.

~~~text
          Build configuration syntax
           /                   \
     Groovy DSL             Kotlin DSL
           \                   /
              Gradle Project
                   |
             Applied plugins
        +----------+----------+
        |          |          |
       java       scala      groovy
        |          |          |
   JavaCompile ScalaCompile GroovyCompile
        |          |          |
        +----------+----------+
                   |
             outputs / JARs
                   |
              JVM runtimes
~~~

## 2. How Does a Language Plugin Change the Gradle Model?

Without a Java/JVM plugin, a Gradle project still has repositories, tasks, configurations, and extensions. A language plugin turns those primitives into a **language-aware build model**:

1. Creates `main`/`test` **source sets** and language-specific source directory sets.
2. Defines **compileClasspath**, **runtimeClasspath**, test classpaths, and compiler tool classpaths.
3. Registers **compile tasks** per source set, with sources, destination directories, compiler options, and input/output tracking.
4. Wires compiler outputs into **SourceSetOutput** and component artifacts/variants.
5. Wires **compile tasks** into lifecycle tasks such as **classes** and **testClasses**.
6. Connects `run`/`test`/`jar`/`doc` tasks to the dependency/variant model.
7. Allows the IDE Tooling API to inspect source roots, tasks, toolchains, and dependencies.
8. Uses up-to-date checks, incremental compilation, and build cache when tasks support them.

**Applying a plugin does not automatically make code correct.** Compiler dependencies, file layout, Java version, and source/API design remain the developer's responsibility.

### 2.1. Added Task Table

| Model Aspect | Java plugin | Scala plugin | Groovy plugin |
|---|---|---|---|
| Main Java sources | `src/main/java` | Unchanged | Unchanged |
| Language sources | — | `src/main/scala` | `src/main/groovy` |
| Language test sources | — | `src/test/scala` | `src/test/groovy` |
| Compile production | `compileJava` | `compileScala` | `compileGroovy` |
| Compile tests | `compileTestJava` | `compileTestScala` | `compileTestGroovy` |
| API documentation | `javadoc` | `scaladoc` | `groovydoc` |
| Compiler | `javac` | Scala compiler / Zinc | Groovy compiler |
| Classes lifecycle | `classes` | Adds `compileScala` | Adds `compileGroovy` |
| Test classes lifecycle | `testClasses` | Adds `compileTestScala` | Adds `compileTestGroovy` |

`ScalaCompile` and `GroovyCompile` **depend on `compileJava` by convention**. Java source files placed inside **language-specific directories** can be jointly compiled by the respective compiler, unlike Java files in `src/main/java`.

### 2.2. Source-Set Model

~~~text
sourceSets.main
  +-- java      -> src/main/java
  +-- resources -> src/main/resources
  +-- scala     -> src/main/scala (if scala plugin is applied)
  +-- groovy    -> src/main/groovy (if groovy plugin is applied)

sourceSets.test
  +-- java      -> src/test/java
  +-- resources -> src/test/resources
  +-- scala     -> src/test/scala (if present)
  +-- groovy    -> src/test/groovy (if present)
~~~

**You can apply both `scala` and `groovy` in one project**, but when classes across the two compilers have mutual circular dependencies, you must design a clear classpath/compiler graph rather than expecting Gradle to resolve a compiler cycle automatically. In practice, separating Scala and Groovy modules behind public Java APIs is usually simpler.

### 2.3. Tasks Are Units with Inputs and Outputs

Gradle does not just invoke `scalac` or `groovyc` with an arbitrary `Exec` task. `ScalaCompile`/`GroovyCompile` tasks provide:
- Input source file collections.
- Compile classpath and compiler-specific classpath.
- Destination directory.
- Compiler options, target/version.
- Java toolchain integration.
- Incremental state and task outputs.
- Task dependency wiring from upstream project libraries.

**If you manually create an `Exec` task to invoke the compiler**, you must declare task inputs/outputs, compiler dependencies, source sets, and build cache behavior yourself. Using core language plugins avoids many task-modeling mistakes.

## 3. Scala Plugin: Compiler and Zinc

### 3.1. Configuring Scala 2.13

Current Gradle Groovy DSL example:

~~~groovy
plugins {
    id 'scala'
}

repositories {
    mavenCentral()
}

scala {
    scalaVersion = '2.13.12'
}
~~~

**scalaVersion** is an API marked **incubating** in Gradle 9.9 documentation. When configured, Gradle adds Scala compiler/SDK dependencies to **scalaToolchain** and sets up **scalaToolchainRuntimeClasspath** needed to run the compiler. You do not necessarily need to manually declare `implementation` `scala-library` when using `scalaVersion` under this current API.

**Do not confuse the Scala toolchain with the Java toolchain.** Here, the Scala toolchain refers to compiler/SDK artifacts; the Java toolchain refers to the JDK compiler/launcher/version/vendor.

### 3.2. Scala 3

You can change the version configuration to:

~~~groovy
scala {
    scalaVersion = '3.6.3'
}
~~~

The Gradle Scala plugin supports Scala 3. However, **Scala 2.13 and Scala 3 are not automatically compatible with every library**, especially macros/compiler plugins and binary artifact suffixes. Always check whether a library publishes `_3` or `_2.13` artifacts or explicit compatibility metadata.

### 3.3. Scala Tasks

| Task | Type | Purpose |
|---|---|---|
| `compileScala` | `ScalaCompile` | Production Scala and Java inside Scala source dirs |
| `compileTestScala` | `ScalaCompile` | Scala tests |
| `scaladoc` | `ScalaDoc` | Scala API docs |
| `compileSourceSetScala` | `ScalaCompile` | Custom-named Scala source set |
| `classes` | Lifecycle | Depends on `compileScala` along with Java sources |
| `testClasses` | Lifecycle | Depends on `compileTestScala` along with test Java sources |

**Task `compileScala` depends on `compileJava`** by default Java/Scala wiring. Use:

~~~bash
./gradlew :scala-lib:tasks --all
./gradlew :scala-lib:compileScala --dry-run
~~~

to inspect the actual tasks in the project.

### 3.4. Scala Source Directories

~~~text
src/main/scala/       Scala and optionally Java, joint compile
src/main/java/        Java processed by compileJava
src/main/resources/   resources
src/test/scala/       Scala tests and joint Java test sources
src/test/java/        Java tests processed by compileTestJava
~~~

Scala code in `src/main/scala` can call Java classes compiled from `src/main/java`. However, Java sources in `src/main/java` **cannot by default** call Scala classes that are only compiled afterward. If bidirectional Java↔Scala dependencies are needed in the same compile unit, put the relevant Java files in **src/main/scala** for joint compilation, or split out a separate Java API project.

### 3.5. Zinc Incremental Compiler

The Gradle Scala plugin uses **Zinc** as its incremental Scala compiler backend:
- Gradle defines a **zinc** configuration.
- In modern Gradle, Zinc uses the **org.scala-sbt:zinc_2.13** module family.
- The Zinc backend uses its own Scala runtime when needed, which may not match the application's exact Scala SDK version.
- Incremental `ScalaCompile` can recompile only affected classes instead of compiling all sources every run.
- The compiler runs in an external process with memory/fork JVM options.
- An upstream public API change can trigger downstream recompilation.

Inspect:

~~~bash
./gradlew :scala-lib:dependencies \
  --configuration zinc --console=plain

./gradlew :scala-lib:dependencyInsight \
  --dependency zinc \
  --configuration zinc --console=plain
~~~

### 3.6. Scala Compiler Plugins Are Not Gradle Plugins

~~~groovy
dependencies {
    scalaCompilerPlugins(
        'org.typelevel:kind-projector_2.13.12:0.13.2'
    )
}
~~~

This is a **dependency configuration snippet** from the Scala plugin docs, not a lab requirement. It downloads a compiler plugin for `scalac`, completely different from:

~~~groovy
plugins {
    id 'scala'
}
~~~

A Gradle plugin ID in the `plugins` block modifies the Gradle build model; a Scala compiler plugin adds compiler transformations/support when compiling Scala sources.

### 3.7. Zinc Version and Bytecode Target

Override example when truly needed:

~~~groovy
scala {
    scalaVersion = '2.13.12'
    zincVersion = '1.12.0'
}
~~~

There is no need to override the default `zincVersion` in the lab. If changing versions:
- Check the compatibility matrix in the Scala plugin docs.
- Check Scala 2/3 compiler support.
- Check JDK/toolchain targets.
- Check compiler plugin versions.

With current Scala plugin versions, the Java toolchain can be used to infer Scala target/release compiler flags. **Manually setting `-target` or `-release` in `scalaCompileOptions.additionalParameters` can override the default inference**. Set them explicitly only after verifying the supported Scala version/JDK matrix.

## 4. Groovy Plugin: Compiler Classpath and AST

### 4.1. Configuring Groovy Application Sources

~~~groovy
plugins {
    id 'groovy'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.groovy:groovy:4.0.24'
}
~~~

**org.apache.groovy** is the Groovy 4+ group; older Gradle docs may use **org.codehaus.groovy** for Groovy 2.x. **4.0.24** is pinned for learning, not a claim that it is the latest release.

### 4.2. Why Not Use Groovy from the Gradle DSL?

The Gradle distribution includes Groovy to power the Groovy DSL, but **a production application must declare its runtime/compiler dependency** on the appropriate classpath. If only test code is written in Groovy, `testImplementation` can suffice; if production code is written in Groovy, declare `implementation` or `api` according to your public API contract.

~~~groovy
dependencies {
    implementation localGroovy()
}
~~~

**`localGroovy()`** depends on the Groovy embedded in the Gradle distribution, which can be useful when developing Gradle plugins but is not the default choice for production applications because upgrading the Wrapper can change the Groovy runtime version.

### 4.3. Groovy Task/Model

| Task | Type | Responsibility |
|---|---|---|
| `compileGroovy` | `GroovyCompile` | Compiles production Groovy/Java in Groovy dirs |
| `compileTestGroovy` | `GroovyCompile` | Compiles Groovy tests |
| `groovydoc` | `Groovydoc` | Groovy API docs |
| `compileJava` | `JavaCompile` | Java in `src/main/java` |
| `classes` | Lifecycle | Includes `compileGroovy` |
| `testClasses` | Lifecycle | Includes `compileTestGroovy` |

Groovy source dirs:

~~~text
src/main/groovy/       .groovy and .java
src/main/java/         .java
src/test/groovy/       .groovy and .java
src/test/java/         .java
~~~

### 4.4. `GroovyCompile` Has Two Classpaths

- **classpath**: libraries/classes used when compiling sources.
- **groovyClasspath**: libraries used to **run the Groovy compiler**.

Gradle tries to infer `groovyClasspath` from the Groovy library on the classpath if not explicitly set. A "Cannot infer Groovy class path" error usually means a missing or mismatched Groovy compiler library/version, **not that you forgot to manually create an extra `compileGroovy` task**.

### 4.5. Groovy AST Transformations

Groovy has compiler transformations such as:
- **@CompileStatic**: increases static checking and generates more direct calls.
- **@Immutable**: supports generating immutable class conventions.
- Custom AST transformations: may read extra classpaths/resources.

Example:

~~~groovy
package demo.example

import groovy.transform.CompileStatic

@CompileStatic
class SimpleGreeter {
    String hello(String name) {
        return 'Groovy: ' + name.trim() + '!'
    }
}
~~~

**`@CompileStatic` does not turn Groovy into Java**. The code still needs the Groovy compiler/runtime or appropriate generated bytecode dependencies. Custom transformations can affect compiler incremental correctness, so **astTransformationClasspath** and inputs must be modeled if used.

### 4.6. Groovy Incremental Compilation / Avoidance

Gradle supports Groovy incremental/compilation avoidance features, though some mechanisms are marked **incubating/experimental** depending on version. Do not blindly apply flags from an old Gradle guide to a different Gradle version.

If you want to use an AST transformation classpath:

~~~groovy
configurations {
    astTransformation
}

dependencies {
    astTransformation project(':ast-transformation')
}

tasks.withType(GroovyCompile).configureEach {
    astTransformationClasspath.from(
        configurations.astTransformation
    )
}
~~~

This is an **illustrative snippet**, used only if an actual `:ast-transformation` project exists and the version supports it. Do not insert it into the baseline lab.

## 5. Java ↔ Scala/Groovy Joint Compilation

### 5.1. Ordering Rules

~~~text
src/main/java/*.java --> compileJava
                             |
                             v
src/main/scala/*.scala --> compileScala
  (can contain joint .java)

src/main/java/*.java --> compileJava
                             |
                             v
src/main/groovy/*.groovy --> compileGroovy
  (can contain joint .java)
~~~

If Java source in `src/main/java` calls a Groovy class created only during `compileGroovy`, **`compileJava` can fail** because the compiler cannot see the class yet. Do not fix this by adding a reverse `dependsOn` that creates a compiler cycle.

### 5.2. Three Solutions

1. **Joint compilation**: place Java classes that need to reference Scala/Groovy inside `src/main/scala` or `src/main/groovy` to use language compiler support.
2. **Separate Java API module**: `:api` contains pure Java interfaces/DTOs, `:scala-impl` and `:groovy-impl` depend on `:api`, and `:app` consumes the APIs.
3. **Clear one-way dependency**: Java in `src/main/java` does not use Scala/Groovy classes; Scala/Groovy sources can use Java compiled outputs.

With large sourcebases and multiple language variants, the **independent API module** solution is often easier to test and publish.

### 5.3. Public API and `java-library`

If a Groovy library exposes a Groovy class directly, a Java consumer's compiler may need **groovy.lang.GroovyObject** on its `compileClasspath`. When public APIs actually expose Groovy/Scala-specific types, declare the necessary **api dependencies**.

Another option is a public **pure Java façade**:

~~~text
Java app
    |
    | calls String -> String Java APIs
    v
  ScalaFacade.java        GroovyFacade.java
        |                         |
        v                         v
  ScalaGreeter.scala      GroovyGreeter.groovy
        |                         |
  Scala compiler/runtime    Groovy compiler/runtime
~~~

In the lab, the façade's public signatures only use **String**, so the **Groovy runtime can be an `implementation` dependency** of the producer. The app receives the runtime transitive dependency via Gradle variants without manually specifying `groovy.jar` paths.

## 6. Complete Lab: 3 Modules, Scala + Groovy + Java 17

Project:
- **:scala-lib** uses Scala 2.13.12 + Java 17, jointly compiling `ScalaGreeter` and a Java façade.
- **:groovy-lib** uses Groovy 4.0.24 + Java 17, jointly compiling `GroovyGreeter` and a Java façade.
- **:app** uses a Java 17 application, calls both façades, and has a real `JavaExec` `smokeCheck`.
- **VerifyOutput.java** is an independent Java 17 checker, compiled with `javac`/`java`.

**Important note:** Scala compiler/Zinc/Groovy dependencies reside on Maven Central, so a clean environment needs Internet access or a configured corporate Maven mirror. Core Gradle plugins do not need external plugin markers, but **compiler libraries still need to be downloaded**.

### 6.1. Directory Structure

~~~text
jvm-language-plugins-lab/
├── settings.gradle
├── gradlew                         # after generating the Wrapper
├── gradlew.bat
├── gradle/wrapper/...
├── scala-lib/
│   ├── build.gradle
│   └── src/main/scala/demo/scala/
│       ├── ScalaBase.java
│       ├── ScalaGreeter.scala
│       └── ScalaFacade.java
├── groovy-lib/
│   ├── build.gradle
│   └── src/main/groovy/demo/groovy/
│       ├── GroovyBase.java
│       ├── GroovyGreeter.groovy
│       └── GroovyFacade.java
├── app/
│   ├── build.gradle
│   ├── src/main/java/demo/app/Main.java
│   └── src/test/java/demo/app/AppCheck.java
└── tools/
    └── VerifyOutput.java
~~~

**The structure intentionally has no Java files under `src/main/java` in the Scala/Groovy modules**, because the Java façades reference language classes. Joint compilation is only triggered properly when those files reside in the Scala/Groovy source directories.

### 6.2. `settings.gradle`

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = 'jvm-language-plugins-lab'

include 'scala-lib', 'groovy-lib', 'app'

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}
~~~

- Scala/Groovy/compiler Maven dependencies are resolved from `settings` repositories.
- **FAIL_ON_PROJECT_REPOS** prevents child projects from adding their own repositories.
- `scala`/`groovy` are core Gradle plugins, so `settings` does not require `pluginManagement` Gradle Plugin Portal for the baseline.
- If CI requires proxies/credentials, use an approved repository policy in `settings`; do not add public fallbacks in child projects.

### 6.3. `scala-lib/build.gradle`

~~~groovy
plugins {
    id 'scala'
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

scala {
    scalaVersion = '2.13.12'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

In Gradle 9.9, **scalaVersion** configures Scala SDK/compiler dependencies via the corresponding API. You do not need to separately declare `scala-library` in `implementation` when using this feature per official guidelines.

### 6.4. `scala-lib/src/main/scala/demo/scala/ScalaBase.java`

~~~java
package demo.scala;

public class ScalaBase {
    public String prefix() {
        return "Scala: ";
    }
}
~~~

### 6.5. `scala-lib/src/main/scala/demo/scala/ScalaGreeter.scala`

~~~scala
package demo.scala

final class ScalaGreeter extends ScalaBase {
  def message(name: String): String =
    prefix() + name.trim + "!"
}
~~~

The Scala class extends `ScalaBase` and returns a **String**. `name.trim` removes leading/trailing whitespace from the input name.

### 6.6. `scala-lib/src/main/scala/demo/scala/ScalaFacade.java`

~~~java
package demo.scala;

public final class ScalaFacade {
    private ScalaFacade() {
    }

    public static String message(String name) {
        return new ScalaGreeter().message(name);
    }
}
~~~

The Java façade calls the Scala class in **the same Scala joint compilation source set**. The public Java API method only takes/returns `String`, making it easy to call from the Java application.

### 6.7. `groovy-lib/build.gradle`

~~~groovy
plugins {
    id 'groovy'
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.groovy:groovy:4.0.24'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

tasks.withType(GroovyCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

To compile production Groovy sources, the Groovy runtime/compiler dependency must appear on the classpath. Version `4.0.24` is a sample version, not intended to indicate the latest release of Groovy.

### 6.8. `groovy-lib/src/main/groovy/demo/groovy/GroovyBase.java`

~~~java
package demo.groovy;

public class GroovyBase {
    public String prefix() {
        return "Groovy: ";
    }
}
~~~

### 6.9. `groovy-lib/src/main/groovy/demo/groovy/GroovyGreeter.groovy`

~~~groovy
package demo.groovy

class GroovyGreeter extends GroovyBase {
    String message(String name) {
        return prefix() + name.trim() + '!'
    }
}
~~~

`GroovyGreeter` is a Groovy class extending `GroovyBase`. The `String message` method uses JDK `String.trim()` and deterministic string concatenation.

### 6.10. `groovy-lib/src/main/groovy/demo/groovy/GroovyFacade.java`

~~~java
package demo.groovy;

public final class GroovyFacade {
    private GroovyFacade() {
    }

    public static String message(String name) {
        return new GroovyGreeter().message(name);
    }
}
~~~

`GroovyFacade.java` calls a Groovy class in the same source set, making this a genuine joint compilation example rather than merely Java and Groovy living independently in the same project.

### 6.11. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':scala-lib')
    implementation project(':groovy-lib')
}

tasks.register('smokeCheck', JavaExec) {
    group = 'verification'
    description = 'Checks Java and JVM language integration'
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.app.AppCheck'
}

tasks.named('check') {
    dependsOn tasks.named('smokeCheck')
}
~~~

`:app` only compiles **Java sources**, so it does not need `id 'scala'` or `id 'groovy'`. **Project dependencies** and runtime variants pass library outputs/runtime dependencies to `:app`.

### 6.12. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.scala.ScalaFacade;
import demo.groovy.GroovyFacade;

public final class Main {
    private Main() {
    }

    public static String report() {
        String scala = ScalaFacade.message(" Mai ");
        String groovy = GroovyFacade.message(" Mai ");
        return scala + "\n" + groovy;
    }

    public static void main(String[] args) {
        System.out.println(report());
    }
}
~~~

### 6.13. `app/src/test/java/demo/app/AppCheck.java`

~~~java
package demo.app;

public final class AppCheck {
    private AppCheck() {
    }

    public static void main(String[] args) {
        String expected = "Scala: Mai!\nGroovy: Mai!";
        String actual = Main.report();

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Unexpected app output: " + actual
            );
        }

        System.out.println("check=PASS");
    }
}
~~~

`AppCheck` is a **Java `main` with an assertion**, not a **JUnit `@Test`**. The Gradle `JavaExec` `smokeCheck` task runs this class; Gradle's `test` task **does not automatically treat every `main` method as a test**.

### 6.14. Running the Lab on Linux/macOS

~~~bash
./gradlew projects --console=plain
./gradlew :scala-lib:tasks --all --console=plain
./gradlew :groovy-lib:tasks --all --console=plain

./gradlew :app:run --quiet
~~~

**Exact stdout of Java `Main.main`:**

~~~text
Scala: Mai!
Groovy: Mai!
~~~

Run smoke check:

~~~bash
./gradlew :app:smokeCheck --quiet
./gradlew :app:check --console=plain
~~~

**Stdout of `AppCheck.main` alone when running `smokeCheck --quiet`:**

~~~text
check=PASS
~~~

Gradle `check` may print task outcomes/`BUILD SUCCESSFUL`; do not treat all those lines as Java stdout.

### 6.15. Windows PowerShell

~~~powershell
.\gradlew.bat projects --console=plain
.\gradlew.bat :scala-lib:tasks --all --console=plain
.\gradlew.bat :groovy-lib:tasks --all --console=plain
.\gradlew.bat :app:run --quiet
.\gradlew.bat :app:smokeCheck --quiet
.\gradlew.bat :app:check --console=plain
~~~

Java `Main` output matches Linux/macOS, and `smokeCheck` prints `check=PASS`. If the Wrapper is not yet present, generate it with an installed Gradle and commit the Wrapper files; do not assume from `build.gradle` that `gradlew` already exists.

### 6.16. Inspecting the Task Graph and Outputs

~~~bash
./gradlew :app:run --dry-run --console=plain

./gradlew :scala-lib:compileScala \
  :groovy-lib:compileGroovy --console=plain

./gradlew :scala-lib:classes \
  :groovy-lib:classes :app:classes --console=plain
~~~

In the conventional output directories, you can see:

~~~text
scala-lib/build/classes/scala/main/
groovy-lib/build/classes/groovy/main/
app/build/classes/java/main/
~~~

Gradle may change paths if the user configures `destinationDirectory` or uses a different plugin version. Do not hardcode these directories as consumer classpaths: a **project dependency** brings producer outputs to compiler/run tasks.

### 6.17. Inspecting Compiler/Runtime Dependency Graphs

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath --console=plain

./gradlew :scala-lib:dependencies \
  --configuration scalaToolchainRuntimeClasspath --console=plain

./gradlew :scala-lib:dependencies \
  --configuration zinc --console=plain

./gradlew :groovy-lib:dependencies \
  --configuration runtimeClasspath --console=plain
~~~

**Meaning:**
- `:app:runtimeClasspath` needs projects `:scala-lib`/`:groovy-lib` and relevant runtime dependencies.
- `:scala-lib:scalaToolchainRuntimeClasspath` serves the compiler, not the app runtime library set.
- `:scala-lib:zinc` shows compiler implementation dependencies.
- `:groovy-lib:runtimeClasspath` needs the Groovy runtime.
- Gradle `dependencyInsight` helps identify why a version was selected during conflicts/constraints.

### 6.18. Toolchain and Compiler Logs

~~~bash
./gradlew --version
./gradlew -q javaToolchains

./gradlew :scala-lib:compileScala \
  :groovy-lib:compileGroovy --info --console=plain
~~~

The Gradle runtime JVM can validly differ from the Java 17 compile toolchain. **--info** provides additional task execution/compile caching details, though it does not guarantee fixed log lines across Gradle versions.

## 7. Independent Java 17 Verifier: `javac`/`java` and Exact Output

Create **tools/VerifyOutput.java** to read captured stdout from the application, comparing bytes/text without compiling any plugin code separately.

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class VerifyOutput {
    private VerifyOutput() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Expected UTF-8 text file path"
            );
        }

        List<String> actual = Files.readAllLines(
                Path.of(args[0]), StandardCharsets.UTF_8
        );
        List<String> expected = List.of(
                "Scala: Mai!",
                "Groovy: Mai!"
        );

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Actual output: " + actual
            );
        }

        System.out.println("verification=PASS");
    }
}
~~~

### 7.1. Linux/macOS

~~~bash
mkdir -p build/verify
./gradlew :app:run --quiet > build/verify/run.txt

javac --release 17 -encoding UTF-8 \
  -d build/verify tools/VerifyOutput.java

java -cp build/verify VerifyOutput \
  build/verify/run.txt
~~~

**Exact stdout of `VerifyOutput.main`:**

~~~text
verification=PASS
~~~

### 7.2. Windows PowerShell

To avoid text-encoding differences when redirecting in older PowerShell, write Gradle stdout explicitly as UTF-8:

~~~powershell
New-Item -ItemType Directory -Force build\verify | Out-Null
$lines = & .\gradlew.bat :app:run --quiet
if ($LASTEXITCODE -ne 0) {
    throw "Gradle run failed: $LASTEXITCODE"
}
[System.IO.File]::WriteAllLines(
    (Join-Path (Get-Location) 'build\verify\run.txt'),
    [string[]]$lines,
    (New-Object System.Text.UTF8Encoding($false))
)
javac --release 17 -encoding UTF-8 -d build\verify tools\VerifyOutput.java
java -cp build\verify VerifyOutput build\verify\run.txt
~~~

**Stdout of the Java verifier:**

~~~text
verification=PASS
~~~

The verifier checks only **output text**; it does not replace Gradle checking the compiler/source-set/variant graph. `AppCheck` in `:app:smokeCheck` remains a functional smoke test run by Gradle.

## 8. Testing Layers and Compilation Order

### 8.1. Test Source Sets

Both Scala and Groovy plugins extend `sourceSets.test` with language source directories. You can add Scala test sources under `src/test/scala`, Groovy test sources under `src/test/groovy`, and declare a **testImplementation** dependency for the appropriate framework.

Gradle's **Test** task needs a framework/test classes it understands (JUnit/Spock/TestNG); it does not automatically run classes that only have `static void main`.

### 8.2. Using JUnit Jupiter Instead of `JavaExec` Smoke

This is an **advanced option**, not needed in the baseline:

~~~groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

You must then create test methods with JUnit `@Test`. For Groovy tests, Spock can be used if the dependency/framework version matches the declared Groovy version. Do not copy these test dependencies into all modules without picking the right versions and reviewing the runtime classpath.

### 8.3. When a Library Changes

If Scala/Groovy logic changes while the public façade method signature stays the same:
- Consumer `JavaCompile` may benefit from compile avoidance/up-to-date/cache.
- **Consumer runtime tests may still need to run**, because behavior changed.
- A dependency graph where Gradle builds upstream outputs does not automatically mean all downstream tests ran.

CI should select app smoke/integration checks corresponding to the changed library module.

## 9. Scala 2 vs Scala 3 and Compiler Compatibility

In the Scala ecosystem, artifacts can use suffixes:

~~~text
org.example:parser_2.13:1.0.0
org.example:parser_3:1.0.0
~~~

**These are illustrative coordinates**, not an assertion that a library named `parser` is published. Do not use `parser_2.13` for Scala 3 without checking interoperability docs. Scala 2 and 3 also differ in macro/compiler plugin binary APIs.

For a Scala version migration:
1. Pin Gradle Wrapper and Java toolchain.
2. Check `scalaVersion`/Scala SDK and Zinc compatibility.
3. Check Scala 2/3 binary suffixes of dependencies.
4. Check Scala compiler plugins/macros.
5. Check cross-module public API types.
6. Rerun Scala tests and downstream Java/Groovy integration tests.
7. Compare source syntax/compiler warnings.
8. Verify runtime dependency graph/lockfiles.
9. Create a release candidate before switching production.
10. Do not blindly force incompatible Scala runtime versions just to silence a dependency graph conflict.

### 9.1. Scala Compiler JVM Memory

Scala compilation can require JVM memory and external compiler process settings. Example:

~~~groovy
tasks.withType(ScalaCompile).configureEach {
    scalaCompileOptions.forkOptions.memoryMaximumSize = '1g'
}
~~~

Increase memory only when logs/metrics indicate compiler memory pressure; setting it too high in CI with many workers can cause OOM when total memory exceeds runner limits.

### 9.2. `ScalaCompile` `additionalParameters`

~~~groovy
tasks.withType(ScalaCompile).configureEach {
    scalaCompileOptions.additionalParameters = [
        '-deprecation',
        '-feature'
    ]
}
~~~

Flags must be checked against the Scala compiler version. Do not add target/release overrides here just to fix a generic error because Gradle already has its own Java toolchain → Scala target logic.

## 10. `groovy-gradle-plugin` vs the Groovy Application Plugin

The **groovy** plugin compiles application code. **groovy-gradle-plugin** turns Gradle convention scripts in `build-logic` into precompiled Gradle plugins.

Example **build-logic/build.gradle**:

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}
~~~

Example file:

~~~text
build-logic/src/main/groovy/company.java-conventions.gradle
~~~

May contain:

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

The precompiled Gradle plugin is registered with a plugin ID derived from the script filename when `build-logic` is properly configured. **This is a convention-plugin architecture snippet**, not a required part of the three-module lab; running it requires `build-logic` settings, `pluginManagement.includeBuild`, and a full folder setup.

| Plugin | Purpose |
|---|---|
| **scala** | `ScalaCompile`/Zinc + Scala source sets |
| **groovy** | `GroovyCompile` + Groovy source sets |
| **groovy-gradle-plugin** | Precompiled Groovy DSL Gradle convention plugins |
| **java-gradle-plugin** | Binary Gradle plugin development |
| **java-library** | API/implementation separation and published variants |
| **application** | Application `run` task and distributions |

**Confusing `groovy-gradle-plugin` with `groovy`** can leave a project without a `compileGroovy` task for production sources.

## 11. Performance and Build Cache

### 11.1. `UP-TO-DATE` vs `FROM-CACHE` vs Incremental

- **UP-TO-DATE:** Gradle confirms task inputs/outputs are unchanged and skips the task action.
- **FROM-CACHE:** Cached outputs are restored from a valid cache key; the task action does not run.
- **Incremental Scala/Groovy compile:** The compiler task runs, but may compile only affected sources.
- **Configuration Cache:** Reuses the configured task graph; does not replace output caching.

Run:

~~~bash
./gradlew :scala-lib:classes :groovy-lib:classes \
  --build-cache --console=plain

./gradlew :scala-lib:classes :groovy-lib:classes \
  --build-cache --console=plain
~~~

The second run can be `UP-TO-DATE`. When fresh task execution is needed:

~~~bash
./gradlew :scala-lib:compileScala \
  :groovy-lib:compileGroovy \
  --rerun-tasks --no-build-cache --console=plain
~~~

**Do not assert `FROM-CACHE` is guaranteed to appear**, as it depends on eligibility, key, cache state, and outputs.

### 11.2. Java Toolchains in Multi-Language Builds

A valid Java 17 toolchain can be used by `JavaCompile`, `ScalaCompile`, and `GroovyCompile` as supported by plugins. However:
- The Gradle Daemon JVM may be a different JDK.
- Scala/Groovy compiler versions still require JVM compatibility.
- If the JDK 17 toolchain is missing and no resolver is configured, the build fails.
- The IDE Gradle JVM must also be compatible with the Wrapper.
- Scala/Groovy compile target flags must align; do not accidentally leave an old Java 8 target.

### 11.3. Optimizing Classpaths

If a module has no Groovy sources, do not apply the `groovy` compiler plugin just to use a Groovy JAR provided by another library. Similarly, a Java app using a Scala façade does not need a `ScalaCompile` task.

Keeping public APIs in Java types when appropriate helps:
- Reduce the compile classpath surface.
- Prevent consumers from needing to know Groovy/Scala runtime-specific types.
- Make modules easier to develop and test independently.
- Potentially improve compile avoidance and variant separation.

**Implementation changes can still cause downstream tests to fail**, so performance optimization never replaces QA coverage.

## 12. Layered Troubleshooting

### Error 1 — `build.gradle` Written in Groovy, but No `compileGroovy`

**Cause:** Only Groovy DSL is used; the `groovy` plugin has not been applied.

**Fix:** Apply `id 'groovy'` in the project containing `.groovy` sources and declare the compiler/runtime dependency.

### Error 2 — `compileGroovy` Cannot Infer `groovyClasspath`

**Cause:** Missing or unresolved Groovy library/compiler JAR on the classpath.

**Fix:** Check Groovy version in `implementation`/`testImplementation`, repositories, and compiler classpath. Do not apply the plugin a second time.

### Error 3 — `ScalaCompile` Missing Scala Compiler Classpath

**Cause:** No `scalaVersion` on the supported Gradle API or Scala SDK/compiler dependency is misconfigured.

**Fix:** Use `scala { scalaVersion = '2.13.12' }` as in the lab or configure Scala dependencies per the specific Gradle version.

### Error 4 — Scala Plugin Applied, but Scala File Does Not Compile

**Cause:** Source placed in the wrong directory or `sourceSets.main.scala.srcDirs` overridden.

**Fix:** Check `src/main/scala`, project path, and `--info` source inputs; do not move `.scala` into `src/main/java`.

### Error 5 — Zinc Resolution Fails

**Cause:** `zinc` configuration/module/version fails to resolve or incompatible toolchain.

**Fix:** Inspect the `zinc` dependency graph, trusted Maven repo, and Gradle/Zinc support matrix; do not mistake `zinc` for an application runtime GAV.

### Error 6 — Java in `src/main/java` Referencing `ScalaGreeter` Fails to Compile

**Cause:** `compileJava` runs before `compileScala`, creating a cycle.

**Fix:** Place the Java façade in `src/main/scala` as in the lab or split out a Java API module.

### Error 7 — Java in `src/main/java` Referencing `GroovyGreeter` Fails to Compile

**Cause:** `compileJava` runs before `compileGroovy`.

**Fix:** Move the relevant Java façade into `src/main/groovy` for joint compilation.

### Error 8 — Consumer Java Compilation Missing `GroovyObject`

**Cause:** Public Groovy class type requires Groovy runtime on `compileClasspath`, but the producer declared the Groovy dependency as `implementation`.

**Fix:** Expose the proper `api` dependency or use a pure Java façade to hide the implementation.

### Error 9 — Scala Module Reports `NoClassDefFoundError` When App Runs

**Cause:** `runtimeClasspath` missing Scala SDK or Scala binary version mismatch.

**Fix:** Inspect `app.runtimeClasspath`, `scalaVersion`, variants/constraints, and Scala library artifacts.

### Error 10 — Groovy Module Reports `NoClassDefFoundError`

**Cause:** `runtimeClasspath` missing Groovy library or version conflict.

**Fix:** Check `groovy-lib.runtimeClasspath` and `app.runtimeClasspath`, `org.apache.groovy` group/version.

### Error 11 — Switching Groovy 2 to 4 Fails Because Artifact Does Not Exist

**Cause:** Maven group changed, pinned version, or repository filter issue.

**Fix:** Declare `org.apache.groovy:groovy:4.x` properly and check dependencies/verification.

### Error 12 — Scala Artifact Has `_2.12` Suffix While Compiler Uses 2.13

**Cause:** Scala binary compatibility mismatch.

**Fix:** Use the matching `_2.13` artifact or perform a migration review; do not force the suffix.

### Error 13 — Scala Compiler Plugin Does Not Work

**Cause:** Compiler plugin mistakenly placed in Gradle `plugins` DSL or incompatible with Scala version.

**Fix:** Use the `scalaCompilerPlugins` configuration and verify artifact and compiler flags.

### Error 14 — Java 17 Toolchain Not Found

**Cause:** JDK 17 not installed / not detected by Gradle / resolver missing.

**Fix:** `java -version`, `javac -version`, `gradlew -q javaToolchains`, configure a trusted toolchain.

### Error 15 — `AppCheck.main` Has Valid Code, but Gradle `:app:test` Does Not Run It

**Cause:** A plain `main` is not a JUnit/Spock test.

**Fix:** Run `:app:smokeCheck` or add a test framework with real `@Test` methods.

### Error 16 — `:app:smokeCheck` Fails, Yet `:app:run` Still Prints Output

**Cause:** `:app:run` only runs `Main`; it does not automatically include all QA/check tasks.

**Fix:** Run `:app:check` and investigate the assertion; do not treat app `run` as the full test suite.

### Error 17 — Incremental Groovy Tasks Rerun Too Frequently

**Cause:** AST transformations, compiler classpath/source inputs changing, or Gradle support limitations.

**Fix:** Measure `--info`, compiler inputs, Gradle version, and AST classpath; do not strip task inputs to force cache hits.

### Error 18 — Scala Incremental Compile Uses Heavy RAM or Runs Slowly

**Cause:** Zinc/compiler process memory, macro/plugin overhead, full API changes.

**Fix:** Measure `forkOptions`/compiler daemon, caches, classpaths, and available CI workers.

### Error 19 — IDE Does Not Mark Scala/Groovy Source Directories

**Cause:** Project not reloaded/synced or IDE Gradle JVM/Wrapper mismatch.

**Fix:** Sync Gradle, check `sourceSets`, JDK, and IDE language support; do not arbitrarily move source paths.

### Error 20 — `groovy-gradle-plugin` Applied, but No App `compileGroovy`

**Cause:** Confusing precompiled Gradle convention plugin development with the application language plugin.

**Fix:** Apply the core `groovy` plugin to the application project.

### Error 21 — `FAIL_ON_PROJECT_REPOS` Blocks Repository in Subproject

**Cause:** Settings repository policy properly enforced.

**Fix:** Place the approved Maven repository in `settings`; do not disable the policy.

### Error 22 — `compileScala` and `compileGroovy` Report Java Version Mismatch

**Cause:** JDK toolchain/Scala target/Groovy runtime version incompatibility.

**Fix:** Pin Wrapper, Scala/Groovy versions, and Java toolchain; check Scala target matrix and compiler versions before overriding flags.

### Error 23 — Gradle Reports `UP-TO-DATE` with No Compiler Log

**Explanation:** The task action was skipped due to up-to-date checks. That does not mean the compiler does not exist.

**Fix:** Check the task outcome; use `--rerun-tasks` to verify source compiler execution when needed.

### Error 24 — Build Cache `FROM-CACHE`, Yet Java App Still Runs

**Explanation:** Gradle restored compiler outputs; the app uses valid outputs. `FROM-CACHE` does not mean the compiler ran again.

**Fix:** Report task provenance accurately and maintain appropriate full QA/integration tests.

## 13. Checklist Before Using Scala/Groovy Plugins in Production

1. Is the distinction between Gradle DSL and source language clear?
2. Are projects applying the right `scala`/`groovy`/`java-library`/`application` plugins?
3. Are compiler plugins avoided on projects that have only Java sources?
4. Are Scala version, Zinc version, and Scala library binary suffixes managed?
5. Is the Groovy runtime version pinned with the correct Maven group?
6. Are Java toolchain version/JDK vendor verified in CI?
7. Are Gradle Wrapper and Daemon JVM compatible?
8. Do source sets/language dirs follow conventions?
9. Are Java files referencing Scala/Groovy sources placed in the joint compile unit?
10. Is there no circular `compileJava` ↔ `compileScala`/`compileGroovy` wiring?
11. Does Groovy compiler `groovyClasspath` resolve properly?
12. Do Scala compiler toolchain/`scalaToolchainRuntimeClasspath`/`zinc` resolve properly?
13. Do compiler plugins/AST transformations have compatible versions and classpaths?
14. Does the public API actually need to expose language-specific types?
15. Are `api`/`implementation` declared properly with a public Java façade?
16. Does the runtime variant deliver Groovy/Scala dependencies to consumers?
17. Are test source sets and frameworks intentionally configured?
18. Do `:app:smokeCheck` or JUnit tests have real assertions?
19. Do IDE/Tooling APIs recognize sources and outputs accurately?
20. Are caches and incremental compilation measured rather than guessed?
21. Are dependency locking/verification and Maven repositories trusted?
22. Do Scala 2→3 or Groovy 3→4 upgrades have migration tests?
23. Does CI run downstream consumer tests when library behavior changes?
24. Does the README document run commands, stdout, and failure modes for learners to self-verify?

## 14. Exercises with Answers

**Exercise 1.** Does having a `build.gradle` in Groovy DSL automatically give you `compileGroovy`?  
**Answer:** No. You must apply the core Groovy language plugin.

**Exercise 2.** Does the core Scala plugin need a `version` in the `plugins` block?  
**Answer:** No; it is bundled with the Gradle distribution.

**Exercise 3.** Is the Scala compiler library the same as Gradle plugin `id 'scala'`?  
**Answer:** No; one is the Maven compiler/SDK, the other extends the Gradle model.

**Exercise 4.** Which tasks does the Scala plugin add?  
**Answer:** `compileScala`, `compileTestScala`, `scaladoc`, and source-set-specific `ScalaCompile`.

**Exercise 5.** Which tasks does the Groovy plugin add?  
**Answer:** `compileGroovy`, `compileTestGroovy`, `groovydoc`, and source-set-specific `GroovyCompile`.

**Exercise 6.** Can `src/main/scala` contain Java sources?  
**Answer:** Yes, for Scala/Java joint compilation.

**Exercise 7.** Can `src/main/groovy` contain Java sources?  
**Answer:** Yes, for Groovy/Java joint compilation.

**Exercise 8.** Can Java in `src/main/java` by default call a class that only exists after `compileScala`?  
**Answer:** No; `compileJava` runs first. Use the joint directory or split a Java API module.

**Exercise 9.** What does a Java façade in the Scala source directory do?  
**Answer:** Calls the Scala implementation in the same compiler unit and exposes a Java-friendly API.

**Exercise 10.** Which task compiles `GroovyFacade` in the lab?  
**Answer:** `compileGroovy`, because the Java file resides in `src/main/groovy`.

**Exercise 11.** Do `java.toolchain` and `scala.scalaVersion` mean the same thing?  
**Answer:** No; the former selects the JDK, the latter selects the Scala compiler/SDK version.

**Exercise 12.** What is Zinc used for?  
**Answer:** Incremental Scala compilation and dependency analysis.

**Exercise 13.** Is `scalaCompilerPlugins` for Gradle plugins or compiler plugins?  
**Answer:** Scala compiler plugins, distinct from Gradle `plugins` DSL.

**Exercise 14.** What is `groovyClasspath` used for?  
**Answer:** Loading/running the Groovy compiler, separate from the source compile classpath.

**Exercise 15.** Is `localGroovy()` good for pinning a production application?  
**Answer:** Not by default; it depends on the embedded Groovy version of the Gradle distribution.

**Exercise 16.** Are Scala 2.13 binary suffixes and Scala 3 suffixes the same?  
**Answer:** No; typically `_2.13` and `_3`.

**Exercise 17.** Does the Java app in the lab need to apply Scala/Groovy plugins?  
**Answer:** No; it only consumes outputs of the two language library projects.

**Exercise 18.** Why can a Groovy `implementation` dependency still appear on the app runtime classpath?  
**Answer:** The `java-library` runtime variant propagates `implementation` dependencies to runtime consumers.

**Exercise 19.** If a public Groovy type is exposed to a Java consumer, is `implementation` enough?  
**Answer:** Not necessarily; the Groovy library may be needed on the API compile classpath, or use a pure Java façade.

**Exercise 20.** Is `AppCheck.main` automatically a JUnit test?  
**Answer:** No; it needs `JavaExec` `smokeCheck` or a JUnit `@Test` framework.

**Exercise 21.** What does the app's `Main.main` print?  
**Answer:** Two lines: `Scala: Mai!` and `Groovy: Mai!`.

**Exercise 22.** What does `VerifyOutput` print when the file matches?  
**Answer:** `verification=PASS`.

**Exercise 23.** What is `groovy-gradle-plugin` used for?  
**Answer:** Creating precompiled Groovy DSL Gradle convention plugins, not replacing the `groovy` app source plugin.

**Exercise 24.** Why do Scala/Groovy language plugins still need Maven repositories?  
**Answer:** Compiler SDK, Zinc, and Groovy runtime/compiler are external dependencies.

**Exercise 25.** When switching Scala 2 to 3, is changing `scalaVersion` alone enough?  
**Answer:** No; binary suffixes, compiler plugins, APIs, runtime, and test compatibility are required.

**Exercise 26.** Does `--build-cache` guarantee `FROM-CACHE`?  
**Answer:** No; an eligible task, compatible key, and cache entry are required.

**Exercise 27.** Does compile avoidance mean downstream runtime tests can be skipped?  
**Answer:** No; runtime behavior can still change.

**Exercise 28.** Is having a Gradle Daemon JVM different from the Java 17 compiler toolchain necessarily wrong?  
**Answer:** No; it can be valid by design.

## 15. Official Documentation

- [Gradle — The Scala Plugin](https://docs.gradle.org/current/userguide/scala_plugin.html): `ScalaCompile`/`ScalaDoc`, `scalaVersion`, Zinc, Scala compiler plugins, Scala 3, and joint compilation.
- [Gradle — The Groovy Plugin](https://docs.gradle.org/current/userguide/groovy_plugin.html): `GroovyCompile`, `groovyClasspath`, runtime dependencies, joint compilation, and AST/incremental caveats.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): JVM language plugins, source sets, and compilation dependencies.
- [Gradle — Plugin Reference](https://docs.gradle.org/current/userguide/plugin_reference.html): core Scala/Groovy/Java/`application`/`java-library` plugins.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` variants.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `mainClass` and `run` task.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): `JavaCompiler`, `JavaLauncher`, and Scala/Groovy toolchain support.
- [Gradle — The Groovy Gradle Plugin](https://docs.gradle.org/current/userguide/groovy_gradle_plugin.html): precompiled Groovy DSL plugin development.
- [Gradle — Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): `buildSrc`/`build-logic` and convention plugin IDs.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `Test` tasks, Java source sets, and frameworks.
- [Gradle — Dependency Reporting](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`/`dependencyInsight`.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task output reuse.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configured task graph reuse.

**Conclusion:** The Scala/Groovy language plugins **extend the Java source/task/dependency model**, not just two build-script syntaxes. Scala requires the right Scala compiler/SDK/Zinc and Java toolchain; Groovy needs its compiler/runtime classpath and should have an explicitly pinned version. Joint compilation of Java sources inside Scala/Groovy source directories resolves cross-language references in a controlled way. Use Java façades, `java-library` variants, and Java 17 consumer tests to ensure a multi-language system compiles, runs, and upgrades safely.
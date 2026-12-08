# Distinguishing `apiElements`, `runtimeElements`, and Java Variants in Gradle

## 1. Goal: A Java Library Is Not Just "One JAR"

When project `:app` declares `implementation project(':library')`, Gradle does not simply grab one JAR file and stop. Gradle must answer: **Is the consumer compiling, running the program, fetching sources, fetching Javadoc, or needing a specialized feature of the library?** From there, Gradle selects a **variant** published by the producer and receives the corresponding dependencies and artifacts.

The two key variants of the **Java Library plugin** are:

- **`apiElements`**: the library view published for **consumer compilation**; attribute `org.gradle.usage=java-api`. It describes **API dependencies** without automatically exposing all of the producer's implementation dependencies.
- **`runtimeElements`**: the library view published for **consumer runtime**; attribute `org.gradle.usage=java-runtime`. It carries the dependencies required for the code to execute, including implementation and runtime-only dependencies.

Beyond those two primary variants, there are **`sourcesElements`**, **`javadocElements`**, **`testFixturesApiElements`**, **`testFixturesRuntimeElements`**, custom **feature variants**, and **secondary artifact sets** such as `classes` and `resources`. Not all of them provide binary JARs or carry the same capability.

**Lesson completion goal:** you can identify which configuration **declares** dependencies, which **requests** dependencies, and which **publishes** variants; use `outgoingVariants` and `resolvableConfigurations` to inspect attributes; distinguish API/runtime/test fixtures/documentation/secondary artifacts; and run a Java 17 hands-on lab to verify it yourself.

Examples use **Gradle Groovy DSL** (`build.gradle`, `settings.gradle`), Gradle Wrapper, and JDK 17+ with a compatible Gradle version. On Linux/macOS use `./gradlew`; on Windows PowerShell use `.\gradlew.bat`.

## 2. Four Concepts to Keep Separate

| Concept | Nature | Example |
| --- | --- | --- |
| **Component** | A version of a module/project selected in the dependency graph | `org.example:engine:1.0` or component `project(':engine')` |
| **Variant** | One consumable facet of a component, with its own attributes, capabilities, and dependencies/artifacts | `apiElements`, `runtimeElements`, `testFixturesRuntimeElements` |
| **Configuration** | Gradle model for declaring, resolving, or publishing dependencies/variants; role depends on usage | `implementation`, `compileClasspath`, `apiElements` |
| **Artifact (or artifact set)** | Actual file/directory used by the consumer after artifact selection | JAR, classes directory, resources directory, sources JAR |

One **component** can have multiple variants. One **variant** can carry a different set of dependencies and expose one or more artifacts. **Variant selection** can occur before Gradle downloads artifacts. Therefore, do not conflate "selecting a component," "selecting a variant," and "selecting a JAR."

Logical illustration:

~~~text
Consumer :app
   |
   | needs compileClasspath:
   |   usage=java-api
   v
Component :engine
   +-- apiElements         <-- selected for API usage
   |     dependencies: api + compileOnlyApi (per declarations)
   |     artifact set: jar / classes directory depending on need
   |
   | needs runtimeClasspath:
   |   usage=java-runtime
   v
   +-- runtimeElements     <-- selected for runtime usage
         dependencies: api + implementation + runtimeOnly needed at runtime
         artifact set: jar or appropriate artifacts
~~~

The two arrows correspond to **two separate resolutions per consumer configuration**. Do not imagine a single compile/run graph shared across the entire build.

## 3. Declarable, Resolvable, and Consumable Configurations

A very common source of confusion: `api`, `implementation`, `compileClasspath`, and `apiElements` do not share the same role.

| Configuration / group | Role | What do you do with it? |
| --- | --- | --- |
| `api` | **Declarable** (Java Library) | Declare a dependency that is part of the API consumers need when compiling |
| `implementation` | **Declarable** | Declare a dependency needed to build/implement the library, not exposed as public API |
| `compileOnly` | **Declarable** | Needed when compiling this project, not carried into runtime by default |
| `compileOnlyApi` | **Declarable** (Java Library) | Dependency exposed on consumers' compile API without being pulled into runtime like a normal dependency |
| `runtimeOnly` | **Declarable** | Needed only at runtime |
| `testImplementation`, `testRuntimeOnly` | **Declarable** | Dependencies for tests, not automatically published as main API |
| `compileClasspath` | **Resolvable** | Consumer requests components/files for compiling |
| `runtimeClasspath` | **Resolvable** | Consumer requests components/files for running |
| `testCompileClasspath`, `testRuntimeClasspath` | **Resolvable** | Consumer test compile/test runtime |
| `apiElements` | **Consumable** | Producer supplies the Java API-facing variant |
| `runtimeElements` | **Consumable** | Producer supplies the Java runtime-facing variant |

**Key point:** `implementation` is a place to **declare**, not a classpath on which to call `resolve()` arbitrarily. `apiElements` is a producer's **contractual output**, not where a consumer writes `implementation 'g:n:v'`. Reporting commands should target `compileClasspath`/`runtimeClasspath` on the consumer and `outgoingVariants` on the producer.

### 3.1. Roles and technical flags

Configurations have properties like `canBeResolved`, `canBeConsumed`, and `canBeDeclared` in modern Gradle. Under the new model, design each configuration with **one clear responsibility** rather than accepting dependencies, resolving, and publishing all at once. The Java plugins already set these roles properly; do not alter the flags of `apiElements`/`runtimeElements` just because a report did not look as expected.

### 3.2. `extendsFrom` does not automatically invent a new "classpath kind"

Gradle wires dependency scopes into resolvable and consumable configurations according to the plugin model. For example, in Java Library:

- `compileClasspath` uses the dependencies needed to compile the current project.
- `apiElements` publishes what **consumers need to compile against the producer's API** (including `api` and specialized API-only dependencies).
- `runtimeElements` publishes what **consumers need when running the producer**, hence including dependencies from `api`, `implementation`, and `runtimeOnly` via plugin relationships.

Do not reason naively from seeing "runtimeElements extends runtimeOnly, implementation" and conclude `api` is missing: in Java Library, dependency scopes have inheritance relationships so API dependencies are also included at runtime.

## 4. What Exactly Does `apiElements` Give the Consumer?

With the **`java-library` plugin**, `apiElements` is the variant serving API consumption.

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api project(':contract')
    implementation project(':helper')
}
~~~

This is a **snippet** belonging to a producer project that has two subprojects `:contract` and `:helper`. When a consumer depends on `project(':engine')`:

- Gradle usually selects `:engine`'s **`apiElements`** for the consumer's `compileClasspath`.
- Component `:contract` is an API dependency, so **consumer compilation** also needs to see it.
- Component `:helper` is an internal implementation dependency of engine, so it **is not automatically exposed** onto the consumer's compile classpath via `:engine`.
- Engine can still compile because **engine's own compile classpath** includes both the API and implementation dependencies it needs.

### 4.1. Why does the API boundary matter?

Suppose public type `Greeter` implements interface `Greeting` from `:contract`. When the app references `Greeting`, the app's compiler needs to know what `Greeting` is; if `:contract` were hidden behind `implementation`, compilation would fail. Conversely, if `Formatter` is only used inside `Greeter`'s method body, the app does not need it at compile time—`implementation` makes more sense.

This separation:
- Reduces dependency leakage into the consumer compile classpath.
- Aids compile avoidance: changing a library's implementation may not force consumers to recompile if the API is unchanged (subject to ABI contents and task inputs).
- Clarifies public API versus implementation details.
- Improves metadata quality when publishing libraries.

**Just because a class sits inside a library's JAR does not mean every library that class uses must be `api`.** Evaluate public API signatures and what consumers must see at compile time.

### 4.2. `compileOnlyApi` differs from `api`

Some APIs reference annotations/types that consumers need at compile time, yet the library does not want to carry that dependency into runtime. In appropriate Gradle Java Library versions, `compileOnlyApi` is available:

~~~groovy
dependencies {
    compileOnlyApi 'org.example:annotations:1.0'
}
~~~

This is a **snippet with placeholder coordinates**, requiring a repository with a real module to resolve. Meaning: annotations/types needed for consumer compilation are published through API elements without automatically pulling the dependency into the runtime graph like regular `api`. Do not use `compileOnlyApi` to hide a true runtime dependency: if code needs the class at runtime, declare an appropriate runtime dependency.

### 4.3. `apiElements` does not necessarily transfer "api.jar"

In many Java projects:
- Primary `apiElements` can publish the **main component's JAR**.
- It can also have a **secondary variant/artifact set `classes`**, allowing consumer compilation to use the classes directory.
- A secondary artifact set normally **keeps the primary variant's dependencies**, changing only the artifact file/directory form; it is **not a separate dependency scope**.

Therefore do not claim "selecting apiElements = definitely building a JAR before every consumer compile." For project dependencies, Gradle can use the compiled classes directory to skip creating a JAR during compilation.

## 5. What Exactly Does `runtimeElements` Give the Consumer?

`runtimeElements` has `org.gradle.usage=java-runtime` and publishes what is needed to consume the library at **runtime**.

~~~groovy
dependencies {
    api project(':contract')
    implementation project(':helper')
    runtimeOnly 'org.example:runtime-adapter:1.0'
}
~~~

This is an **illustrative snippet**, not runnable standalone because `runtime-adapter` is a placeholder coordinate. Typically, engine's consumer runtime graph receives:
- `:contract` (API dependency is still needed at runtime if bytecode references it).
- `:helper` (implementation dependency needed at runtime).
- `runtime-adapter` if real and declared as `runtimeOnly`.

Consumer **compilation** does not automatically get `:helper` and `runtime-adapter` from `runtimeElements`. If app code tries to import `helper.Formatter` thinking "the program can run anyway," compilation still requires a proper compile dependency; it is not clean API usage if helper is internal.

### 5.1. Physical JAR can be identical while metadata differs

Two variants of the same main component can expose **the exact same binary JAR** externally; they differ mainly in:
- **Usage attribute**.
- Published **dependencies/constraints**.
- Potentially different artifacts/secondary variants selected depending on plugin/consumer.

Do not assume files `engine-api.jar` and `engine-runtime.jar` always exist. The Java Library plugin does not normally create two separate JARs just because there are two variants. A variant here describes a **consumption contract**, not necessarily two independent binary packages.

## 6. Consumers Select Variants by Attributes, Not Arbitrarily by Name

Gradle uses **variant-aware dependency resolution**. Consumers carry **requested attributes**, producers publish **offered attributes**, and Gradle applies **compatibility/disambiguation rules** to choose the matching candidate.

### 6.1. Typical attributes of the JVM ecosystem

| Attribute | Examples | Meaning |
| --- | --- | --- |
| `org.gradle.usage` | `java-api`, `java-runtime` | Whether consumer needs compile API or runtime |
| `org.gradle.category` | `library`, `platform`, `documentation`, `verification` | Kind of resource provided |
| `org.gradle.libraryelements` | `jar`, `classes`, `resources` | Binary/classes/resources artifact form |
| `org.gradle.dependency.bundling` | `external`, `embedded`, `shadowed` | Whether dependencies are kept external or bundled into the artifact |
| `org.gradle.jvm.version` | `8`, `11`, `17` | JVM compatibility level of producer/consumer |
| `org.gradle.jvm.environment` | `standard-jvm`, other JVM environments | Compatible environment |
| `org.gradle.docstype` | `sources`, `javadoc` | Documentation type when category is documentation |
| Plugin-defined attributes | Build type, target OS/architecture, test fixture kinds | Other contracts defined by plugins |

Attribute names are **model keys**, not synonymous with configuration names. For instance, `apiElements` usually carries Usage `java-api`, yet variants provided by other plugins can also use `java-api` with different attributes or capabilities.

### 6.2. Compatibility differs from equality

Suppose the consumer requires Java 17 and the producer has a library targeting Java 11. Under standard JVM compatibility rules, a Java 17 consumer can use a Java 11-targeted library. Conversely, a consumer restricted to Java 11 cannot by default consume a binary that only runs on Java 17.

~~~text
Consumer Java 17 + producer JVM 11 -> can be compatible
Consumer Java 11 + producer JVM 17 -> usually incompatible
~~~

Gradle also evaluates usage, category, bundling, library elements, and other attributes. If no variant fits, it reports `No matching variant`; if multiple compatible variants remain and Gradle cannot choose one, it reports ambiguity. **Do not fix errors by renaming dependency configurations**; compare attributes on both sides.

### 6.3. One distinction to keep clear: Java API vs producer's compile classpath

`apiElements` is selected **when a consumer compiles against the producer's API**. By contrast, **`:engine:compileClasspath`** is the resolvable configuration engine uses to compile itself, containing everything engine needs, including `implementation`. Do not assume that because engine compiles successfully, every consumer compiling against it sees the same classpath.

## 7. Complete Java 17 Lab: API, Implementation, Runtime, Docs, and Test Fixtures

To avoid depending on Maven Central, this lab uses **four internal Gradle projects**. It simultaneously demonstrates `apiElements`, `runtimeElements`, documentation variants, and test-fixtures variants.

### 7.1. Project layout

~~~text
java-variants-lab/
├── settings.gradle
├── build.gradle
├── contract/
│   ├── build.gradle
│   └── src/main/java/demo/contract/Greeting.java
├── helper/
│   ├── build.gradle
│   └── src/main/java/demo/helper/Formatter.java
├── engine/
│   ├── build.gradle
│   ├── src/main/java/demo/engine/DefaultGreeting.java
│   └── src/testFixtures/java/demo/engine/fixtures/GreetingFixture.java
├── app/
│   ├── build.gradle
│   ├── src/main/java/demo/app/App.java
│   └── src/test/java/demo/app/FixtureProbe.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

If there is no Gradle Wrapper yet, use an installed Gradle temporarily to run `gradle wrapper`, then store the Wrapper files in the repository. The build requires JDK 17 (or configured Java toolchain provisioning for it). The example downloads no **external library dependencies**, though Gradle still needs a suitable JDK/toolchain.

### 7.2. Root settings and root build script

**`settings.gradle`:**

~~~groovy
rootProject.name = 'java-variants-lab'
include 'contract', 'helper', 'engine', 'app'
~~~

**Root `build.gradle`:**

~~~groovy
subprojects {
    group = 'org.example'
    version = '1.0'
}
~~~

The root lines set consistent group/version values for components so that when viewing `outgoingVariants`, default capabilities have clear coordinates like `org.example:engine:1.0`. **There is no `allprojects.repositories`** because the lab only uses local project dependencies.

### 7.3. Module `:contract` — public interface

**`contract/build.gradle`:**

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

**`contract/src/main/java/demo/contract/Greeting.java`:**

~~~java
package demo.contract;

public interface Greeting {
    String say();
}
~~~

This module provides the API type `Greeting`. The public API of `DefaultGreeting` in engine references this interface, so engine needs to export `:contract` for consumer compilation.

### 7.4. Module `:helper` — implementation detail

**`helper/build.gradle`:**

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

**`helper/src/main/java/demo/helper/Formatter.java`:**

~~~java
package demo.helper;

public final class Formatter {
    private Formatter() {
    }

    public static String decorate(String value) {
        return "Java variant OK: " + value;
    }
}
~~~

`Formatter` is an implementation helper. For consumers directly using `DefaultGreeting.say()`, having `Formatter` on the **runtime classpath** is essential, while it is unnecessary on the consumer's **compile classpath**.

### 7.5. Module `:engine` — publishes both main API/runtime and test fixtures

**`engine/build.gradle` (complete):**

~~~groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api project(':contract')
    implementation project(':helper')
}
~~~

Meanings:
- `java-library` provides `api`/`implementation` and the two outgoing main variants `apiElements`/`runtimeElements`.
- `api project(':contract')` exposes the contract interface to consumer compilation.
- `implementation project(':helper')` allows engine to compile/run with helper while hiding this dependency from **consumer compilation** through engine.
- `java-test-fixtures` creates the `testFixtures` source set and fixture outgoing variants.
- `withSourcesJar()` creates a sources JAR and related documentation variant.
- `withJavadocJar()` creates a Javadoc JAR and related documentation variant. The Javadoc task requires a suitable JDK and may emit warnings depending on JDK/doclint.

**`engine/src/main/java/demo/engine/DefaultGreeting.java`:**

~~~java
package demo.engine;

import demo.contract.Greeting;
import demo.helper.Formatter;

public final class DefaultGreeting implements Greeting {
    @Override
    public String say() {
        return Formatter.decorate("Gradle");
    }
}
~~~

**`engine/src/testFixtures/java/demo/engine/fixtures/GreetingFixture.java`:**

~~~java
package demo.engine.fixtures;

public final class GreetingFixture {
    private GreetingFixture() {
    }

    public static String expectedMessage() {
        return "Java variant OK: Gradle";
    }
}
~~~

The fixture class is a utility for **consumer tests** to share. It is **not** part of the main API variant. The fixtures source set and capability are provided by a separate plugin; Gradle selects the corresponding variant only when a consumer requests test fixtures.

### 7.6. Module `:app` — consumer

**`app/build.gradle` (complete):**

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':engine')
    testImplementation testFixtures(project(':engine'))
}

application {
    mainClass = 'demo.app.App'
}
~~~

**`app/src/main/java/demo/app/App.java`:**

~~~java
package demo.app;

import demo.contract.Greeting;
import demo.engine.DefaultGreeting;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        Greeting greeting = new DefaultGreeting();
        System.out.println(greeting.say());
    }
}
~~~

**`app/src/test/java/demo/app/FixtureProbe.java`:**

~~~java
package demo.app;

import demo.engine.DefaultGreeting;
import demo.engine.fixtures.GreetingFixture;

public final class FixtureProbe {
    private FixtureProbe() {
    }

    public static boolean matches() {
        String actual = new DefaultGreeting().say();
        return GreetingFixture.expectedMessage().equals(actual);
    }
}
~~~

`FixtureProbe` is just a class in the test source set; it has **no `@Test`** and is not automatically run by Gradle as a JUnit test. We use it to prove the **test compiler sees the fixture variant** via `testImplementation testFixtures(project(':engine'))`. For real tests with assertions and execution, add a JUnit/TestNG framework and corresponding test runner configuration.

### 7.7. Run commands and exact stdout

From the root of `java-variants-lab`:

~~~bash
./gradlew :app:run --quiet
./gradlew :app:compileTestJava
~~~

**Stdout of `App.main` (excluding Gradle logs):**

~~~text
Java variant OK: Gradle
~~~

- `:app:run` uses the runtime classpath, so it gets engine, contract, and helper as needed.
- `:app:compileTestJava` compiles `FixtureProbe` thanks to the requested test fixture variant; **it does not print output from `FixtureProbe.matches()`**, because that method is not invoked.
- There is no need to manually declare or reference `:engine:runtimeElements` by name; consumer attributes and capability selection handle it automatically.

### 7.8. Predicting the dependency graphs

Run:

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testCompileClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

**Expected logical result** (simplified diagram, not verbatim stdout of the `dependencies` task):

~~~text
:app:compileClasspath [usage=java-api]
  \-- project :engine [main apiElements]
       \-- project :contract [API dependency]

:app:runtimeClasspath [usage=java-runtime]
  \-- project :engine [main runtimeElements]
       +-- project :contract [API dependency still needed at runtime]
       \-- project :helper   [implementation dependency needed at runtime]

:app:testCompileClasspath
  +-- dependencies from main compile context
  \-- testFixtures(project(':engine'))
       \-- selected testFixturesApiElements (fixture API)

:app:testRuntimeClasspath
  +-- main runtime dependencies
  \-- testFixtures(project(':engine'))
       \-- selected testFixturesRuntimeElements (fixture runtime)
~~~

Key points:
1. `:app:compileClasspath` **has `:contract`**, and **does not automatically have `:helper`** from engine's implementation.
2. `:app:runtimeClasspath` needs `:helper` so `DefaultGreeting.say()` can call `Formatter.decorate(...)`.
3. `testFixtures` is a **different capability** of the same `:engine` component, not a complete replacement artifact for the main feature.
4. Test classpaths also inherit test-specific configurations; the diagram is a conceptual model to understand the differences, not listing every task/plugin-specific edge.

### 7.9. Observing producer and consumer attributes

Run:

~~~bash
./gradlew :engine:outgoingVariants
./gradlew :engine:outgoingVariants --variant apiElements
./gradlew :engine:outgoingVariants --variant runtimeElements
./gradlew :engine:outgoingVariants --variant sourcesElements
./gradlew :engine:outgoingVariants --variant javadocElements

./gradlew :app:resolvableConfigurations
./gradlew :app:dependencyInsight --configuration compileClasspath --dependency engine --all-variants
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency engine --all-variants
~~~

`outgoingVariants` on the **producer** shows which variants engine publishes, along with attributes, capabilities, and artifact sets. `resolvableConfigurations` on the **consumer** shows the attributes app requests. `dependencyInsight --all-variants` helps investigate variant selection and version reasons where supported by the Gradle version/report.

For test fixtures, inspect:

~~~bash
./gradlew :engine:outgoingVariants --variant testFixturesApiElements
./gradlew :engine:outgoingVariants --variant testFixturesRuntimeElements
~~~

Output **does not have to match line-for-line across all Gradle versions**. Look for these signals:
- `apiElements` has `org.gradle.usage=java-api`.
- `runtimeElements` has `org.gradle.usage=java-runtime`.
- Both main variants usually carry default capability `org.example:engine:1.0`.
- Fixture variants have a distinct capability, conventionally like `org.example:engine-test-fixtures:1.0`.
- `sourcesElements`/`javadocElements` have `org.gradle.category=documentation` and appropriate `org.gradle.docstype`.

### 7.10. Experiment: break one `api` line

Temporarily change `engine/build.gradle`:

~~~groovy
dependencies {
    implementation project(':contract')
    implementation project(':helper')
}
~~~

Then run:

~~~bash
./gradlew :app:compileJava
~~~

**Expected compile error:** app code needs to see the `demo.contract.Greeting` interface, yet engine no longer exposes `:contract` through its API. Thus `:app:compileClasspath` lacks a type used by App. Exact javac error wording varies and has no single fixed stdout across all JDKs. Restore `api project(':contract')` after the experiment and re-run `:app:run`.

**Note:** this change only illustrates why public API dependencies must be exported. In real code, base `api`/`implementation` decisions on **public signatures** and consumer compile needs, not on trying to make a build turn green.

## 8. `classes`, `resources`: Secondary Variants Differ from Main Variants

An `outgoingVariants` report for a Java library typically shows:

~~~text
Variant apiElements:
  org.gradle.usage=java-api
  main artifact: library.jar
  secondary artifact set: classes

Variant runtimeElements:
  org.gradle.usage=java-runtime
  main artifact: library.jar
  secondary artifact sets: classes, resources
~~~

Exact names and artifact sets can vary by Gradle/plugin version, but the model is crucial:

- **Primary variant** is chosen during **graph resolution** to determine dependencies and capabilities.
- **Secondary variants / artifact sets** are **artifact format** options, usually evaluated during artifact selection after graph resolution.
- A classes directory supplied via a secondary set is **not equivalent** to a new component or a separate "api-elements module."
- Consumer compilation can use the **classes directory** instead of forcing JAR creation; consumer runtime can prefer the JAR or an appropriate artifact set.
- Attribute `org.gradle.libraryelements` describes the needed format (`classes`, `jar`, `resources`, etc.), while still needing compatibility with usage/category and other attributes.

### 8.1. Why does Gradle use the classes directory?

In a multi-project build, Gradle knows the producer project is compiling classes. It can wire `compileJava` outputs directly onto the consumer's classpath to skip building and unpacking an unnecessary JAR during compilation. This **still respects task dependencies and producer outputs**; the consumer never randomly guesses `build/classes` paths and reads them before the producer finishes compiling.

### 8.2. Which primary variants share the same artifacts?

`apiElements` and `runtimeElements` in the Java Library plugin usually publish **the same main JAR**. The significant difference lies in Usage and transitive dependencies. When inspecting `:engine:outgoingVariants`, both sections may list `engine-1.0.jar`; that is expected behavior. To tell them apart, look at **attributes and dependencies**, not just the artifact name.

### 8.3. Primary/secondary names are not mandatory across all plugins

Android, Kotlin Multiplatform, and Native plugins have many different variants and attributes. A Gradle module resolved from a Maven POM does not necessarily have the same outgoing variant structure as a **local Java project component**. Do not expect every ecosystem to have `apiElements`/`runtimeElements` with those exact names.

## 9. `sourcesElements` and `javadocElements` Are Documentation Variants

With Java plugin support:

~~~groovy
plugins {
    id 'java-library'
}

java {
    withSourcesJar()
    withJavadocJar()
}
~~~

This is a **snippet running inside a Java Library project** with valid source code. It registers creation of:
- **Sources JAR**: contains source code for IDEs and documentation tooling.
- **Javadoc JAR**: contains generated Javadoc documentation.

Gradle publishes corresponding documentation variants, typically having:

| Variant | Category | Docs type | Artifact |
| --- | --- | --- | --- |
| `sourcesElements` | `documentation` | `sources` | `*-sources.jar` |
| `javadocElements` | `documentation` | `javadoc` | `*-javadoc.jar` |

**Do not confuse them**:
- `sourcesElements` is not a dependency scope for the app to compile Java sources instead of compiled classes.
- `javadocElements` is not a runtime variant and does not contain the app's runtime dependencies.
- Do not add `implementation files('engine-sources.jar')` to obtain docs variants. Tooling/IDEs or artifact views can request the appropriate documentation attributes.
- They differ from **`mainSourceElements`** if a Gradle report shows a `verification`-category variant for source directories; verification sources serve a different purpose and are not equivalent to a sources JAR publication.

### 9.1. When should docs variants be created?

If you publish a library or need IDEs/consumers to download sources/Javadoc, enabling `withSourcesJar()` and `withJavadocJar()` is useful. For an internal app that is never published, building those extra JARs is not always necessary. **Sources/Javadoc metadata** is richly supported by Gradle Module Metadata; Maven POM/classifiers express documentation artifacts through a different mechanism.

### 9.2. Verifying artifacts

In the lab project, run:

~~~bash
./gradlew :engine:sourcesJar :engine:javadocJar
~~~

You will get artifacts named per Gradle archive naming such as `engine-1.0-sources.jar` and `engine-1.0-javadoc.jar` under `engine/build/libs/` (assuming group/version and archive settings match the lab). Javadoc generation requires an appropriate compiler/doc toolchain; warnings do not mean the artifact has different API/runtime dependencies.

## 10. `testFixturesApiElements` and `testFixturesRuntimeElements`: Features for Tests

### 10.1. Plugin and source set

The `java-test-fixtures` plugin adds the source set:

~~~text
src/testFixtures/java/
src/testFixtures/resources/
~~~

Along with dependency scopes such as:
- `testFixturesApi`: public API dependencies of fixtures.
- `testFixturesImplementation`: implementation dependencies of fixtures.
- `testFixturesRuntimeOnly`: dependencies used only when running fixtures.

And outgoing variants:
- `testFixturesApiElements` — for consumers compiling against the fixture API.
- `testFixturesRuntimeElements` — for consumers running fixture code.

**The two fixtures variants do not "replace" main api/runtime variants.** They represent another *feature* distinguished by capability, e.g., `org.example:engine-test-fixtures:1.0`. The main default capability is `org.example:engine:1.0`.

### 10.2. Consumers must request the fixture feature

~~~groovy
dependencies {
    implementation project(':engine')
    testImplementation testFixtures(project(':engine'))
}
~~~

This snippet belongs to an app with the Java plugin where engine applies `java-test-fixtures`. Line one requests the **main feature**. Line two requests the **test fixtures feature** for the test classpath. Do not use `implementation testFixtures(project(':engine'))` if fixtures are only for tests, because that puts test-only utilities into main code.

### 10.3. Compile vs. runtime of fixtures

Just like the main Java library:
- Fixture **API** needs to be exposed for consumers compiling tests.
- Fixture implementation dependencies should not leak onto the consumer's test compile classpath if they are only needed at execution time.
- When tests run, the fixture runtime variant supplies the needed dependencies.

For an externally published library, consumers need metadata describing the fixture capability. Merely having a Maven artifact with classifier `test-fixtures` **does not** guarantee Gradle automatically finds the fixture variant if the publisher did not provide appropriate metadata/capabilities.

### 10.4. When publishing fixtures

`java-test-fixtures` can publish fixture variants into the Java component publication. If an organization does not want to publish fixtures publicly, configure the publication to skip those variants. Example **to add only to a build script having java-test-fixtures, java-library, and maven-publish**:

~~~groovy
components.java.withVariantsFromConfiguration(
    configurations.testFixturesApiElements
) { skip() }

components.java.withVariantsFromConfiguration(
    configurations.testFixturesRuntimeElements
) { skip() }
~~~

This snippet is unnecessary in the lab because the lab does not publish. Skipping fixture publication **does not necessarily disable consuming fixtures via project dependencies within the same build**; keep publication configuration and intra-build project consumption distinct.

## 11. Other Feature Variants: Capabilities Identifying Optional Features

The Java Library plugin supports registering a **feature variant** for optional functionality. For example, a library has a core module plus optional JSON support.

**Illustrative snippet** in the `build.gradle` of a Java Library project with the appropriate plugin (not the full lab project):

~~~groovy
plugins {
    id 'java-library'
}

java {
    registerFeature('jsonSupport') {
        usingSourceSet(sourceSets.create('jsonSupport'))
    }
}
~~~

When registering a feature named `jsonSupport`, Gradle creates scopes `jsonSupportApi`, `jsonSupportImplementation`, `jsonSupportRuntimeOnly` and outgoing variants `jsonSupportApiElements`, `jsonSupportRuntimeElements`.

The producer publishes a dedicated capability by naming convention, such as `org.example:engine-json-support:1.0` for component `org.example:engine:1.0`. Consumers must request that feature by **capability** (or corresponding dependency helper), rather than expecting `jsonSupportRuntimeElements` to appear automatically in every app runtime graph.

**Consumer snippet**, assuming the producer registered the feature and group/version above:

~~~groovy
dependencies {
    implementation project(':engine')

    runtimeOnly(project(':engine')) {
        capabilities {
            requireCapability('org.example:engine-json-support')
        }
    }
}
~~~

This is a **reference example**; to run, it requires a `jsonSupport` source set with appropriate code/artifacts and actual feature dependencies. Do not assume a bare `project(':engine')` dependency automatically includes every optional feature.

### 11.1. Default capability vs. custom capability

Normally the main variants of `org.example:engine:1.0` publish a default capability with identity `org.example:engine:1.0`. Another feature has capability `org.example:engine-json-support:1.0`. That allows consumers to select the main feature and optional features according to policy.

**Common pitfalls:**
- Two different implementations publishing the same capability can trigger a **capability conflict**; Gradle needs a proper selection rule.
- Two variants sharing identical attributes and capabilities that are both valid can cause ambiguity.
- Do not treat a capability as a Java package or dotted module name; it is **an ability/feature published by the producer**.
- When publishing, Gradle Module Metadata preserves richer feature/variant info than traditional Maven POMs. Depending on publication format, consumers may not retain full variant selection semantics.

## 12. Maven POM, Gradle Module Metadata, and Publishing

### 12.1. Project dependencies differ from published Maven dependencies

With `project(':engine')`, Gradle directly knows the producer's model and plugin-created variants.

With an external coordinate `org.example:engine:1.0`, Gradle must read repository metadata. If the publisher provides **Gradle Module Metadata** (`.module`), consumers can see variants, attributes, capabilities, dependency constraints, and artifacts as published by the producer.

If the publisher provides only a **Maven POM**, Gradle can **derive compile/runtime variants** from Maven scopes; names and semantics will not necessarily match what a local producer's `outgoingVariants` displays. POMs do not express custom capabilities and feature variants as completely as GMM.

### 12.2. Maven publishing snippet

In `engine/build.gradle`, if you want to publish the library (not required to run in this lab), you can add `maven-publish`:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

publishing {
    publications {
        library(MavenPublication) {
            from components.java
        }
    }
}
~~~

This is an **illustrative snippet**; real usage also needs group/version, target repository, credentials, release policy, and proper variant publishing setup. Do not run uploads to a production repository just to test variant reports. The Maven Publish plugin publishes metadata/artifacts as configured; not every secondary aspect of a Java library becomes a separate main Maven artifact.

### 12.3. Classifier is not capability

A JAR with classifier `sources`, `javadoc`, or `test-fixtures` is merely an artifact naming convention in a repository. **Variant-aware selection** also relies on metadata, category, usage, capabilities, and dependency sets. In a POM-only repository, a classifier name alone does not convey all of Gradle's selection rules.

## 13. Lesser-Known Java Variants

### 13.1. `mainSourceElements`

Some Gradle versions display **`mainSourceElements`**, with category `verification` and a verification type for main sources. It can hold source directories rather than a sources JAR. This variant usually serves verification tooling and has its own consumption and publication rules.

**Distinguish:**
- `mainSourceElements`: source directories for verification/tooling per the plugin model.
- `sourcesElements`: documentation variant, usually carrying `*-sources.jar` when `withSourcesJar()` is enabled.
- `apiElements`: compiled Java API-facing consumption.

Do not assume every variant printed by `outgoingVariants` will be published or is needed by every IDE. Some entries are internal or non-publishable.

### 13.2. `java-platform`

Gradle provides the Java Platform plugin to publish dependency constraints / BOM-like platforms. It does not necessarily provide a binary JAR like Java Library. A variant's **Category=platform** differs from **Category=library**; therefore consumers typically use `platform(...)` when wanting platform constraints, rather than writing `implementation '...'` and expecting class files.

### 13.3. `testCompileClasspath` and `testRuntimeClasspath`

These two resolvable configurations for the **test source set** are not outgoing variants. They combine test and main dependency scopes according to plugin rules. If tests need fixtures from another project, `testImplementation testFixtures(...)` expresses that request. Do not declare test dependencies in `apiElements` merely because the name contains "API."

### 13.4. Other Gradle plugins

Android has build-type and product-flavor variants; the native ecosystem has OS and architecture; Kotlin Multiplatform has target-specific attributes. Those plugins can create **many** variants and custom capabilities rather than being limited to exactly two main Java variants. The general principle remains consumer attributes + producer attributes + capabilities + artifact selection.

## 14. When API and Runtime Variant Selection Behaves Unexpectedly

### 14.1. `No matching variant`

For example, the consumer requests:
~~~text
org.gradle.usage = java-api
org.gradle.jvm.version = 11
org.gradle.category = library
~~~

The producer only offers a Java 17 runtime variant or a non-library category. No variant is compatible: Gradle reports `No matching variant` along with a table of offered vs. requested attributes.

**Diagnosis:** inspect `:producer:outgoingVariants`, `:consumer:resolvableConfigurations`, and JVM toolchains/targets. Fix real attributes, plugins, or configurations rather than tweaking dependency names randomly.

### 14.2. `runtimeElements` has helper, while `apiElements` does not

This **can be intentional by design**. If helper does not appear in the public API, engine should use `implementation`. When app code tries to import helper, a compile failure signals that the compile boundary is being protected. If helper really belongs in the public API, consider `api` with proper justification.

### 14.3. Report lists a JAR, yet compile does not run the `jar` task

This can happen because the consumer selected the secondary **classes** artifact set instead of the JAR. The graph selection diagram is not the full task execution plan. Use `--info` and the task graph to see which output Gradle consumes; do not rush to add manual `dependsOn jar`.

### 14.4. Fixtures cannot be found from an external module

The publisher may not have published the capability or Gradle Module Metadata supporting fixtures, or the artifact is missing. Check:
- Does the producer apply `java-test-fixtures`?
- Does the publication include the fixtures variants?
- Did the consumer write `testFixtures('group:module:version')` or `testFixtures(project(':module'))` properly?
- Does the repo have matching `.module`/metadata?
- Do version and capability match?

**Do not fix this by adding the main JAR to testImplementation and hoping it contains fixture classes.**

### 14.5. `sourcesElements` does not appear

The build may not have enabled `withSourcesJar()`, the Java plugin/version may not support it, or you may be inspecting the wrong project. Check scripts/plugins and `outgoingVariants --all` if supported by your version; not every project is required to have sources/Javadoc variants.

### 14.6. Gradle downloads many JARs even though Main uses few classes

The runtime graph can include transitive dependencies published by `runtimeElements`. Gradle resolves according to component dependencies and variants—it does not analyze all bytecode and strip unused libraries from the graph. To trim the graph, fix dependency declarations or publishing metadata rather than scattering `exclude` everywhere.

## 15. Tools for Inspecting Variants and Capabilities

| Command | Perspective | Purpose |
| --- | --- | --- |
| `./gradlew :engine:outgoingVariants` | Producer | List variants, attributes, capabilities, and artifacts |
| `./gradlew :engine:outgoingVariants --variant apiElements` | Producer | Inspect the main API contract closely |
| `./gradlew :engine:outgoingVariants --variant runtimeElements` | Producer | Inspect the main runtime variant |
| `./gradlew :engine:outgoingVariants --variant testFixturesRuntimeElements` | Producer | Inspect the fixtures runtime capability/variant |
| `./gradlew :app:resolvableConfigurations` | Consumer | View resolvable configurations and requested attributes |
| `./gradlew :app:dependencies --configuration compileClasspath` | Consumer | View compile dependency graph |
| `./gradlew :app:dependencies --configuration runtimeClasspath` | Consumer | View runtime graph |
| `./gradlew :app:dependencyInsight --configuration compileClasspath --dependency engine --all-variants` | Consumer | View selection reasons and variant details where supported |
| `./gradlew :app:compileJava --info` | Execution | Inspect task/compile behavior |
| `./gradlew :app:run --quiet` | Runtime | Verify actual program execution |

**Short investigation workflow:** (1) identify consumer configuration, (2) read requested attributes, (3) read producer variants and capabilities, (4) read dependency graph/selection reasons, (5) determine artifact format/task outputs, (6) verify compile/runtime/tests.

Do not call `configurations.apiElements.resolve()` as if `apiElements` were a resolvable configuration. If writing a Gradle plugin that needs to inspect programmatically, prefer Gradle's `ResolutionResult`/`ArtifactView` on a **resolvable configuration** and task inputs wired via Provider/FileCollection.

## 16. Final Comparison Table

| Variant / configuration | Role | Typical Usage/Category | When consumer uses it |
| --- | --- | --- | --- |
| `apiElements` | Outgoing/consumable, **main feature** | `java-api` / `library` | Compiling against the public API |
| `runtimeElements` | Outgoing/consumable, **main feature** | `java-runtime` / `library` | Running the library |
| `sourcesElements` | Outgoing documentation variant | `documentation`, `docstype=sources` | Downloading source JAR to view code |
| `javadocElements` | Outgoing documentation variant | `documentation`, `docstype=javadoc` | Downloading Javadoc |
| `testFixturesApiElements` | Outgoing fixture feature | `java-api` / `library`, fixtures capability | Compiling tests using fixture API |
| `testFixturesRuntimeElements` | Outgoing fixture feature | `java-runtime` / `library`, fixtures capability | Running tests using fixtures |
| `jsonSupportApiElements` (example) | Outgoing optional feature | `java-api` / `library`, custom capability | Compiling with optional feature |
| `jsonSupportRuntimeElements` (example) | Outgoing optional feature | `java-runtime` / `library`, custom capability | Running optional feature |
| Secondary `classes` / `resources` | **Artifact set** of main variant | Library elements `classes` / `resources` | Receiving class/resource directories instead of JAR |
| `mainSourceElements` (if present) | Verification/internal-oriented variant | `verification` | Verification tools needing source directories |
| `compileClasspath` | Incoming/resolvable | Typically `java-api` / `library` | Consumer needing files to compile |
| `runtimeClasspath` | Incoming/resolvable | Typically `java-runtime` / `library` | Consumer needing files to run |
| `api` / `implementation` | Declarable dependency scopes | Not outgoing variants | Producer distinguishing API vs. internal |

**Three rules never to confuse:**
1. `apiElements` and `runtimeElements` **are not** necessarily two different JAR files.
2. `api` and `implementation` **are not** variants selected by consumers; they are producer dependency scopes.
3. `classes` and `resources` **are not** separate features with their own capabilities, but usually secondary artifact sets of a variant.

## 17. Exercises with Answers

### Exercise 1 — Who needs to see helper?

`:engine` has `api project(':contract')` and `implementation project(':helper')`. `:app` declares `implementation project(':engine')`. Is `:helper` on `:app:compileClasspath`?

**Answer:** Usually **no**. Consumer compilation selects engine's `apiElements` and does not automatically receive implementation-only `helper`. The app's runtime graph includes `helper` because engine needs it to run.

### Exercise 2 — Why does compile API differ from runtime?

Both outgoing variants publish `engine-1.0.jar`, so are they identical?

**Answer:** No. `org.gradle.usage` and transitive dependency sets can differ. Sharing the same JAR file does not mean the variant contracts are identical.

### Exercise 3 — No JAR built during compilation?

`:app:compileJava` finishes once engine has compiled classes, without seeing `:engine:jar` run. Does that contradict `apiElements`?

**Answer:** No. Artifact selection can use the **secondary classes directory** of the Java API variant. The graph still keeps the same dependency semantics.

### Exercise 4 — Docs sources

Does enabling `java.withSourcesJar()` make `sourcesElements` replace `apiElements`?

**Answer:** No. It adds a documentation variant so tooling can fetch the sources JAR; normal consumer compilation still selects the Java API-facing variant.

### Exercise 5 — Test fixtures

Why is `testImplementation testFixtures(project(':engine'))` different from `testImplementation project(':engine')`?

**Answer:** The first requests the fixtures **capability**, selecting test-fixtures variants. The second requests engine's main capability; the main library JAR does not necessarily contain fixture classes.

### Exercise 6 — JVM compatibility

A Java 11 consumer requests a Java 17 producer library. At which layer can the error occur?

**Answer:** **Variant compatibility / attribute matching** on the JVM target. It does not necessarily wait until the Java compiler runs to fail.

### Exercise 7 — Hands-on

In the section 7 project:
1. Run `:app:run` and record the stdout line.
2. Run `:app:dependencies --configuration compileClasspath`; explain why `contract` appears without `helper`.
3. Run the same command for `runtimeClasspath`; identify which variant pulls in `helper`.
4. Run `:engine:outgoingVariants`; locate `apiElements`, `runtimeElements`, `sourcesElements`, `javadocElements`, and fixtures.
5. Run `:app:compileTestJava` and verify `FixtureProbe` compiles when `testImplementation testFixtures(...)` is present.
6. Temporarily remove the `testFixtures` dependency, re-run `compileTestJava`, observe the missing `GreetingFixture` error, then restore the dependency.
7. Change engine's `api project(':contract')` to `implementation`, observe app compilation, and explain the API boundary.

### Exercise 8 — Custom feature

A library has optional JSON support. Does declaring only `implementation project(':engine')` give you the JSON feature?

**Answer:** Not by default. If JSON support is modeled with a dedicated **feature capability**, the consumer must request that capability and Gradle must find a compatible variant.

### Exercise 9 — Publishing

A repository contains only a Maven POM and a `test-fixtures` classifier JAR. Will writing `testFixtures('g:n:v')` always succeed?

**Answer:** No. Corresponding metadata/capabilities are needed for Gradle to recognize the variant; a bare artifact classifier does not express the full model.

### Exercise 10 — Quick diagnosis

Gradle reports `No matching variant` even though the module's JAR exists. Why can it still fail?

**Answer:** The existence of an artifact does not prove a variant exists with matching **Usage, Category, JVM version, LibraryElements, and Capability**. Inspect requested vs. offered attributes before changing repositories or versions.

**Success criteria:** Can you answer four questions in a row on your own: **which attributes does the consumer request, which variants/capabilities does the producer publish, which graph variant does Gradle select, and which artifact set/file actually enters the compiler/runtime?**

## 18. Official Gradle Documentation

- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation`, `apiElements`/`runtimeElements`, and configuration.
- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): attributes, compatibility, secondary variants, reports.
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): standard attributes, Maven/Gradle variant mapping.
- [Gradle — How to Create Feature Variants for a Library](https://docs.gradle.org/current/userguide/how_to_create_feature_variants_of_a_library.html): `registerFeature`, capabilities, publishing.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): `java-test-fixtures`, fixture dependencies/capabilities.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): configurations, tasks, `withSourcesJar`/`withJavadocJar`.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, variant diagnostics.
- [Gradle — Variant-aware Artifact Resolution](https://docs.gradle.org/current/userguide/artifact_resolution.html): artifact sets and artifact selection.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): publishing variants, dependencies, capabilities.

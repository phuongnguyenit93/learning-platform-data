# What Is a Variant and Why Does a Component Have Multiple Variants in Gradle?

## 1. Lesson Objectives

A dependency in Gradle does not necessarily correspond to **a single JAR used for every situation**. A library can provide an **API** part for other modules to compile against, a **runtime** part for the application to execute, a set of **test fixtures** for testing, documentation artifacts, or multiple builds for different environments. Consumers of the library need the exact part appropriate for their work and do not want to download and use everything blindly.

Gradle solves this problem with **variant-aware dependency resolution**: each **component** can publish multiple **variants**. Each variant describes a supported usage along with its associated dependencies and artifacts; Gradle uses **attributes** and, when needed, **capabilities** to select the appropriate variant for the consumer.

This lesson belongs to the **Variants and Capabilities** group and focuses directly on the question: **What is a variant, and why does a component have multiple variants?** After completing it, you will be able to:

1. Distinguish between **component**, **module**, **dependency**, **configuration**, **variant**, **artifact**, **attribute**, and **capability**.
2. Explain why **apiElements** differs from **runtimeElements** in a Java library.
3. Understand how Gradle uses consumer requirements to select a compatible producer variant.
4. Recognize additional variants such as **testFixturesApiElements**, **testFixturesRuntimeElements**, feature variants, and secondary variants.
5. Use **outgoingVariants**, **resolvableConfigurations**, **dependencies**, and **dependencyInsight** to inspect Gradle's selection.
6. Build a multi-module **Java 17 + Gradle Groovy DSL** example with API/runtime and test fixtures that runs without external libraries.
7. Diagnose **No matching variant**, **Cannot choose between variants**, **capability conflict**, wrong Java target, and missing metadata.
8. Know when to publish additional variants, when a single dependency suffices, and what to keep in place for proper publishing.

## 2. An Example Before Diving into Terminology

Suppose module **:greeter** provides class **Greeter** to application **:app**:

~~~groovy
// app/build.gradle
dependencies {
    implementation project(':greeter')
}
~~~

The application has at least two different needs:

- During **compileJava**, it needs to see Greeter's API and the public dependencies required to compile.
- During **run**, it needs the actual Greeter class and the implementation/runtime dependencies required to execute.

If the same component always forced the consumer to pull all of the library's dependencies at compile time, libraries used only internally could appear on the consumer's compile classpath. That increases coupling, raises the risk of accidentally using internal APIs, and reduces certain compile avoidance opportunities.

The Gradle Java Library Plugin typically publishes two key outgoing variants:

~~~text
Component :greeter
    |
    +-- apiElements
    |      usage: java-api
    |      dependency metadata suitable for consumer compilation
    |
    +-- runtimeElements
           usage: java-runtime
           dependency metadata suitable for consumer execution
~~~

When **:app:compileJava** needs the dependency, **compileClasspath** carries attributes representing **Java API** and Gradle usually selects **apiElements**. When **:app:run** or **runtimeClasspath** needs the dependency, Gradle usually selects **runtimeElements**. Both may point to the same main JAR of the library, yet **the dependency graph and intended usage are not the same**.

**Key takeaway:** a variant is not necessarily a different file. Two variants can share a single artifact while differing in attributes, capabilities, or dependency metadata.

## 3. Distinguishing Commonly Confused Concepts

| Term | Role | Example |
| --- | --- | --- |
| **Component** | Software unit that Gradle resolves, which can contain multiple variants | Project **:greeter**, external module **org.example:greeter:1.0** |
| **Module** | Identifying unit in a repository, usually group:name:version | **org.example:greeter:1.0** |
| **Dependency** | A consumer's request for a component/feature | **implementation project(':greeter')** |
| **Configuration** | Gradle object modeling a declaration scope, resolution request, or consumable variant | **implementation**, **compileClasspath**, **apiElements** |
| **Variant** | One way of providing/using a component, carrying attributes, artifacts, dependencies, and capabilities | **apiElements**, **runtimeElements** |
| **Artifact** | Concrete file/output of a variant | JAR, AAR, native library, source JAR |
| **Attribute** | Typed key–value pair describing a need/characteristic for matching | **org.gradle.usage=java-api** |
| **Capability** | Identifier of a feature or ability provided by a variant | **demo.variants:greeter-test-fixtures:1.0** |
| **Task** | Unit of work executed by Gradle | **compileJava**, **jar**, **test** |

The word **variant** in Gradle has the technical meaning of a **set of attributes and metadata that can be selected during dependency resolution**. It does not simply mean "version 1.0 or 2.0":

- **Version** selects a release of a component.
- **Variant** selects **how the selected component is used**.
- **Artifact** is a file provided by a variant; a variant can provide multiple artifacts.
- **Task** may produce a variant's artifact, but the variant itself is not a task.
- **Configuration** is the Gradle model used to declare or provide a variant; not every configuration is an outgoing variant.

You should not say **apiElements is one JAR file and runtimeElements is a different JAR file**. Typically Gradle can use the same main JAR of a Java library in both while choosing different sets of dependencies.

## 4. Why Does a Component Need Multiple Variants?

### 4.1. Compile and runtime are two different needs

A consumer compiling Java source needs method signatures, public types, and the relevant API dependencies. At runtime, the consumer needs all implementation and runtime dependencies.

Example in a Java library:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'org.example:public-contract:1.0'
    implementation 'org.example:internal-engine:1.0'
    runtimeOnly 'org.example:runtime-driver:1.0'
}
~~~

This is an **illustrative snippet**; the **org.example** coordinates are not real libraries to run directly. Meaning:

- **api**: dependency that must be exposed on the consumer's compile classpath.
- **implementation**: internal implementation detail of the library; should not automatically appear on the consumer's compile classpath.
- **runtimeOnly**: needed at runtime but not at compile time.

In the Java Library Plugin, dependency metadata on **apiElements** reflects what is appropriate for API usage; **runtimeElements** reflects the dependencies needed for runtime. Thus the consumer can see **contract** at compile time and **engine/driver** at runtime without declaring two separate dependency coordinates.

### 4.2. A library has optional additional features

A component can have **JSON support**, **database adapter**, **logging integration**, or **test fixtures** features that not every consumer needs. Forcing every consumer to download everything bloats the dependency graph and increases conflict risk.

Gradle supports **feature variants**: the producer creates a dedicated capability for the additional feature, and the consumer can request that capability. A feature can have its own artifacts and dependencies. This is how Gradle represents "one library with multiple capabilities" without assuming every feature belongs to the main API.

**Test fixtures** are a practical example supported by the Java Test Fixtures Plugin: a production library can publish test-support code, yet production applications do not automatically pull fixtures into runtime.

### 4.3. Multiple environments or platforms

A component can provide variants by:

- JVM target version, such as Java 11 or Java 17.
- Java, JavaScript, Native, or Android platform runtime.
- Debug/release or product flavors in the Android Gradle Plugin.
- Library elements: JAR, classes directory, resources, or other artifact sets.
- Usage: API, runtime, native linking, or documentation.
- Plugin-defined or organization-defined attributes with corresponding matching schemas.

The Java Library Plugin does not automatically build all the targets listed above by default. **The plugins and how the producer is configured** determine which variants actually exist. Kotlin Multiplatform and the Android Gradle Plugin have richer models than a simple Java library.

### 4.4. Metadata enables cleaner and more accurate consumption

Variant-aware resolution lets consumers request the exact right fit instead of relying on implicit configuration names or manual file selection by classifier.

Benefits include:

1. **Correctness:** avoids selecting artifacts meant only for an incompatible environment.
2. **Separation of concerns:** separates compile API, runtime, fixtures, and features.
3. **Dependency hygiene:** avoids leaking implementation dependencies into compile scope unnecessarily.
4. **Performance:** enables compile avoidance and selecting a classes directory instead of a JAR in optimized cases.
5. **Publishing:** Gradle Module Metadata can describe multiple variants with different attributes and dependencies.
6. **Diagnostics:** Gradle explains why a variant matches, is incompatible, or is ambiguous.

## 5. Component, Producer, and Consumer: Who Makes the Request?

Gradle calls the side providing a dependency the **producer** and the side needing the dependency the **consumer**.

~~~text
CONSUMER (:app)
  configuration: compileClasspath
  requested attributes:
    org.gradle.usage = java-api
    org.gradle.category = library
    org.gradle.jvm.version = 17
             |
             | dependency project(':greeter')
             v
PRODUCER (:greeter)
  Component java
    |
    +-- apiElements
    |     usage = java-api
    |     category = library
    |     jvm.version = 17
    |
    +-- runtimeElements
          usage = java-runtime
          category = library
          jvm.version = 17
             |
             v
 Gradle selects a compatible variant using matching rules
~~~

When the consumer resolves **runtimeClasspath**, the request is typically **java-runtime**, so the producer can be selected via **runtimeElements** instead of **apiElements**.

**The attributes shown are illustrative:** the exact attributes Gradle lists can also include **org.gradle.dependency.bundling**, **org.gradle.libraryelements**, **org.gradle.jvm.environment**, as well as attributes added by other plugins. Do not assume those three lines represent every attribute in a real build.

### 5.1. Producer declares capabilities, consumer declares needs

The producer publishes:

- Selectable **variants**.
- **Attributes** of each variant: what kind of library it is, and which usage/platform/JVM it targets.
- **Capabilities** provided by the variant.
- **Artifacts** and **transitive dependencies** attached to the variant.

The consumer brings into resolution:

- The component requested via a dependency.
- A **resolvable configuration** with desired attributes.
- Explicitly requested capabilities, if the consumer needs a non-default feature.
- Dependency resolution constraints/rules.

Gradle selects a variant that is **compatible and sufficiently disambiguated** according to the attribute schema, rather than simply picking the first name alphabetically.

### 5.2. Matching is not exact string comparison for every attribute

Some attributes require exact matches; others have **compatibility rules** and **disambiguation rules**.

For example, with **org.gradle.jvm.version**, a producer targeting an older Java version can usually run on a newer JVM, whereas a producer requiring a newer Java version may be incompatible with a consumer targeting an older one. This is a rule applied by Gradle's JVM ecosystem modeling, not a rule that "any smaller number is accepted in every plugin."

With **org.gradle.usage**, Gradle has rules distinguishing API and runtime suitable for the Java ecosystem. Do not assume matching only checks **java-api == java-api** without disambiguation or compatibility.

### 5.3. When there are multiple candidates

In overview:

1. Eliminate producer variants **incompatible** with the request.
2. Compare requested attributes against attributes published by the producer.
3. Apply the schema's compatibility and disambiguation rules to determine suitable candidates.
4. When exactly one result remains, select the variant.
5. If no candidate remains or disambiguation fails, report an error with an explanation.

The actual algorithm has more steps, including how extra attributes present only on the producer are handled; refer to the **Variant Selection and Attribute Matching** documentation for the exact algorithm. Do not write arbitrary custom disambiguation rules just to make a mismatch error disappear.

## 6. Common Attributes of JVM Variants

| Attribute | Meaning | Common values |
| --- | --- | --- |
| **org.gradle.usage** | How does the consumer need to use the component? | **java-api**, **java-runtime** |
| **org.gradle.category** | Kind of component | **library**, **platform**, **enforced-platform**, **documentation** |
| **org.gradle.dependency.bundling** | Whether packaging embeds dependencies | **external**, **embedded**, **shadowed** |
| **org.gradle.libraryelements** | Form of library elements | **jar**, **classes**, **resources** |
| **org.gradle.jvm.version** | Java level targeted by the variant | **8**, **11**, **17**, **21** |
| **org.gradle.jvm.environment** | Expected JVM environment | **standard-jvm**, corresponding Android environment |
| Plugin-specific attributes | Characteristics added by ecosystem/plugin | Kotlin platform, Android build type/flavor |

These keys and values are typed attribute data, not arbitrary string variables that Gradle automatically understands. Use standard Gradle APIs or plugins; when creating a custom attribute, declare its type and sensible compatibility/disambiguation schema.

### 6.1. Attribute is not capability

**Attribute** answers: "Which usage do I need?" For example, the consumer wants **java-runtime** and targets JVM 17.

**Capability** answers: "Which feature/ability do I need?" For example, the consumer wants the **test fixtures** of Greeter, not just the production API.

A variant can satisfy both: capability **greeter-test-fixtures** and usage **java-runtime**. Thus **testFixturesApiElements** and **testFixturesRuntimeElements** are **two usages of the same feature capability**, not one capability for compile and a different capability for runtime.

## 7. Java Library Plugin: apiElements and runtimeElements

### 7.1. Configuration that generates the variants

In producer **greeter/build.gradle**:

~~~groovy
plugins {
    id 'java-library'
}

group = 'demo.variants'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

The Java Library Plugin creates outgoing variants, typically including **apiElements** and **runtimeElements**. When the consumer declares:

~~~groovy
dependencies {
    implementation project(':greeter')
}
~~~

Gradle **does not require the consumer to declare apiElements or runtimeElements directly**. The Java plugin automatically creates resolvable configurations with attributes, and the matching engine selects the appropriate variant.

### 7.2. compileClasspath and runtimeClasspath

| Consumer side | Configuration to resolve | Typical requested usage | Outgoing variant typically selected |
| --- | --- | --- | --- |
| Compiling main sources | **compileClasspath** | **java-api** | **apiElements** |
| Running the application | **runtimeClasspath** | **java-runtime** | **runtimeElements** |
| Compiling tests | **testCompileClasspath** | **java-api** | API variant of the corresponding main/fixture dependency |
| Running tests | **testRuntimeClasspath** | **java-runtime** | Runtime variant of the corresponding main/fixture dependency |

The word "typically" is important: Gradle may select a **secondary artifact set** of apiElements, or handle metadata/compatibility according to the specific ecosystem. Not every external Maven module publishes the same kind of variants as a Gradle project.

### 7.3. Do not confuse api/implementation with apiElements/runtimeElements

- **api**, **implementation**, and **runtimeOnly** are typically **dependency configurations** for declaring dependencies on the producer.
- **apiElements** and **runtimeElements** are **consumable configurations** modeling outgoing variants for consumers to select.
- **compileClasspath** and **runtimeClasspath** are **resolvable configurations** modeling requirements from the consumer.

In modern Gradle design, each configuration should have **one primary role**: declaring dependencies, resolving dependencies, or being consumed. Trying to call **configurations.apiElements.resolve()** as a way to obtain dependencies mixes roles; use **runtimeClasspath/compileClasspath** on the consumer side to resolve.

### 7.4. A transitive dependency example

Producer:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'org.example:public-api:1.0'
    implementation 'org.example:internal-codec:1.0'
    runtimeOnly 'org.example:runtime-driver:1.0'
}
~~~

This is an **illustrative snippet that cannot run standalone** because **org.example** consists of placeholder coordinates. If replaced with real artifacts:

- The consumer's compile classpath typically receives **public-api** along with the producer's API, without automatically receiving **internal-codec**.
- The consumer's runtime classpath needs **public-api**, **internal-codec**, and **runtime-driver** according to metadata.
- The producer needs its own implementation dependencies to compile and build its artifact.

**Implementation libraries still exist during producer compilation**; what is separated is which dependencies are exposed on the **consumer's compile classpath**.

## 8. Why Can a Component Add test-fixtures Variants?

### 8.1. Test fixtures are a different feature from the production API

In a library, sample code, test data, builders, or test helpers may be needed by multiple modules. They should not be placed into the main artifact just so production applications can compile.

When applying:

~~~groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}
~~~

Gradle creates a **testFixtures** source set along with related variants such as:

~~~text
Component :greeter
  |
  +-- apiElements
  +-- runtimeElements
  |
  +-- testFixturesApiElements
  +-- testFixturesRuntimeElements
~~~

Test fixtures variants carry a **different capability** from the main feature, typically named equivalent to **group:name-test-fixtures:version**. Thus a consumer can take the **main library** to run the app and the **test fixture library** to run tests without forcing every production user to pull fixtures.

### 8.2. Consumer requests fixtures intentionally

In the app:

~~~groovy
dependencies {
    implementation project(':greeter')
    testImplementation(testFixtures(project(':greeter')))
}
~~~

The first line requests Greeter's **main capability**. The second line requests the **test-fixtures capability** via the **testFixtures(...)** DSL.

There is **no need** to manually write a new dependency coordinate with a fake classifier to use fixtures. Gradle understands feature variants and selects the appropriate API/runtime variant based on the attributes of the test compile/runtime configurations.

### 8.3. How capabilities and variants combine

For example, if component **demo.variants:greeter:1.0** publishes:

| Variant | Capability | Usage |
| --- | --- | --- |
| apiElements | demo.variants:greeter:1.0 | java-api |
| runtimeElements | demo.variants:greeter:1.0 | java-runtime |
| testFixturesApiElements | demo.variants:greeter-test-fixtures:1.0 | java-api |
| testFixturesRuntimeElements | demo.variants:greeter-test-fixtures:1.0 | java-runtime |

The table describes the typical model from **java-test-fixtures**. Other attributes/artifacts may appear in reports. Keep in mind:

- **The two API/runtime variants** provide the same main capability but serve two usages.
- **The two fixture API/runtime variants** provide the same fixture capability but serve two usages.
- The main feature and fixture feature have **different capabilities**, so both can participate in the same dependency graph when the consumer requests both.
- Gradle handles variants with the same capability so conflicting providers are not chosen in a single graph; do not infer from that that the same component cannot be resolved separately for compileClasspath and runtimeClasspath of different configurations.

## 9. Complete Java 17 Example: A Library with Main and Fixture Variants

The lab below **requires no external libraries**. We use the **java-library**, **java-test-fixtures**, and **application** core plugins, creating two projects in the same Gradle build:

- **:greeter**: publishes API/runtime variants and test fixtures variants.
- **:app**: uses Greeter in production and uses FixtureMessages in test sources.

We use **JavaExec** to run a class with `main()` placed in the test source set, demonstrating the fixture classpath without adding a JUnit dependency.

### 9.1. File structure

~~~text
variant-lab/
├── settings.gradle
├── build.gradle
├── gradlew                       # generated from Gradle Wrapper
├── gradlew.bat                   # generated from Gradle Wrapper
├── gradle/wrapper/...            # generated from Gradle Wrapper
├── greeter/
│   ├── build.gradle
│   ├── src/main/java/demo/greeter/Greeter.java
│   └── src/testFixtures/java/demo/greeter/fixtures/FixtureMessages.java
└── app/
    ├── build.gradle
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/FixtureSmoke.java
~~~

If a new repository does not yet have a Wrapper and the machine has an appropriate Gradle CLI installed, run **gradle wrapper** at the root to generate the Wrapper. Afterwards, use **./gradlew** on Linux/macOS and **.\gradlew.bat** on Windows. You need a Gradle version compatible with the JDK running Gradle and an available or properly provisioned **Java 17 toolchain**.

### 9.2. settings.gradle

~~~groovy
rootProject.name = 'variant-lab'
include ':greeter', ':app'
~~~

**:greeter** and **:app** are two projects, **not two variants**. Variants live inside the component published by a project's plugins.

### 9.3. Root build.gradle

~~~groovy
plugins {
    id 'base'
}
~~~

Root only applies the Base plugin. Not every project has to apply the Java plugin.

### 9.4. greeter/build.gradle

~~~groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}

group = 'demo.variants'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**group/version** are set directly on **:greeter** so Gradle has clear identifiers for the main and fixture capabilities. Avoid assuming a **group** value on root is always automatically inherited by subprojects.

### 9.5. greeter/src/main/java/demo/greeter/Greeter.java

~~~java
package demo.greeter;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

This is the production API. When the application compiles, it only needs to see the **Greeter** class along with any required compile dependencies.

### 9.6. greeter/src/testFixtures/java/demo/greeter/fixtures/FixtureMessages.java

~~~java
package demo.greeter.fixtures;

import demo.greeter.Greeter;

public final class FixtureMessages {
    private FixtureMessages() {
    }

    public static String sample() {
        return "fixture=" + Greeter.greet("Fixture");
    }
}
~~~

The Java Test Fixtures Plugin configures fixture sources so they can reference classes from the main source set in the same project. Therefore **FixtureMessages** imports **Greeter** without duplicating source code.

Fixture code **is not automatically included in the main production artifact**. Consumers must request the fixture feature if they want to use this class in tests.

### 9.7. app/build.gradle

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
    implementation project(':greeter')
    testImplementation(testFixtures(project(':greeter')))
}

application {
    mainClass = 'demo.app.Main'
}

tasks.register('runFixtureCheck', JavaExec) {
    group = 'verification'
    description = 'Run class in test source set using the fixture variant'
    dependsOn(tasks.named('testClasses'))
    classpath = sourceSets.test.runtimeClasspath
    mainClass.set('demo.app.FixtureSmoke')
}
~~~

Important:

1. **implementation project(':greeter')** places the main capability on the app's appropriate classpaths.
2. **testImplementation(testFixtures(project(':greeter')))** adds the fixture capability to the test source set, not to the production runtime classpath.
3. **runFixtureCheck** requires **testClasses** before running and uses **test.runtimeClasspath** to get compiled test classes, main classes, and fixture dependencies.
4. **runFixtureCheck** is a separate JavaExec task, not a Gradle Test task/JUnit. This lesson requires no external dependencies.
5. Do not reference **configurations.apiElements** or **testFixturesRuntimeElements** directly in the consumer: Gradle decides via attributes and capability requests.

### 9.8. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.greeter.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("app=" + Greeter.greet("Gradle"));
    }
}
~~~

### 9.9. app/src/test/java/demo/app/FixtureSmoke.java

~~~java
package demo.app;

import demo.greeter.fixtures.FixtureMessages;

public final class FixtureSmoke {
    private FixtureSmoke() {
    }

    public static void main(String[] args) {
        System.out.println(FixtureMessages.sample());
    }
}
~~~

This class resides in the **test source set**, so Gradle uses the app's **testImplementation** and **testRuntimeClasspath**. Moving it to **src/main/java** while keeping the fixture dependency only in testImplementation means main compilation will not see FixtureMessages — that is the boundary enforced by variants and configurations.

### 9.10. Commands to Run and Reliable Output

Linux/macOS:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :greeter:outgoingVariants
./gradlew :app:resolvableConfigurations
./gradlew :app:compileJava
./gradlew -q :app:run
./gradlew :app:compileTestJava
./gradlew -q :app:runFixtureCheck
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :greeter:outgoingVariants
.\gradlew.bat :app:resolvableConfigurations
.\gradlew.bat :app:compileJava
.\gradlew.bat -q :app:run
.\gradlew.bat :app:compileTestJava
.\gradlew.bat -q :app:runFixtureCheck
~~~

The **exact stdout line printed by Main** is:

~~~text
app=Xin chào, Gradle!
~~~

The **exact stdout line printed by FixtureSmoke** is:

~~~text
fixture=Xin chào, Fixture!
~~~

Gradle may also print task logs, warnings, or daemon information; the stdout snippets above are the lines emitted by the Java sources, not a claim that the entire console output is invariant.

**The project needs no external Maven repository** because all dependencies are project dependencies and all plugins are Gradle core plugins. When adding external libraries for a real application, configure appropriate repositories in the build settings.

### 9.11. Verifying the Java 17 program with javac/java

Because the demo's Java sources do not depend on Gradle APIs, you can verify the class contents independently of Gradle tasks.

Linux/macOS:

~~~bash
mkdir -p out

javac --release 17 -d out \
  greeter/src/main/java/demo/greeter/Greeter.java \
  app/src/main/java/demo/app/Main.java

javac --release 17 -cp out -d out \
  greeter/src/testFixtures/java/demo/greeter/fixtures/FixtureMessages.java \
  app/src/test/java/demo/app/FixtureSmoke.java

java -cp out demo.app.Main
java -cp out demo.app.FixtureSmoke
~~~

The two lines printed by the last two `java` commands are, respectively:

~~~text
app=Xin chào, Gradle!
fixture=Xin chào, Fixture!
~~~

On Windows PowerShell, create `out` with **New-Item -ItemType Directory -Force out**, then run the two **javac --release 17** commands with the corresponding file paths on a single line and **java -cp out**. The Gradle Wrapper commands in section 9.10 already have full PowerShell syntax.

**Running javac manually only verifies the Java code**; it does not prove Gradle selected the right variant. To verify variant-aware resolution, use Gradle's reports/commands.

## 10. Observing the Producer's Outgoing Variants

The **outgoingVariants** task shows which consumable variants a producer has and their corresponding attributes, capabilities, and artifacts.

~~~bash
./gradlew :greeter:outgoingVariants
./gradlew :greeter:outgoingVariants --variant apiElements
./gradlew :greeter:outgoingVariants --variant runtimeElements
./gradlew :greeter:outgoingVariants --variant testFixturesApiElements
./gradlew :greeter:outgoingVariants --variant testFixturesRuntimeElements
~~~

In a build similar to the demo, the report typically contains:

~~~text
apiElements
  org.gradle.usage = java-api
  org.gradle.category = library
  capability = demo.variants:greeter:1.0

runtimeElements
  org.gradle.usage = java-runtime
  org.gradle.category = library
  capability = demo.variants:greeter:1.0

testFixturesApiElements
  org.gradle.usage = java-api
  capability = demo.variants:greeter-test-fixtures:1.0

testFixturesRuntimeElements
  org.gradle.usage = java-runtime
  capability = demo.variants:greeter-test-fixtures:1.0
~~~

**This is an illustrative summary**, not verbatim full console output. The real report contains additional attributes, artifacts, and descriptions depending on Gradle/plugin versions.

**From the report:** you can see that a single component has published multiple variants sharing or differing in capabilities. Regular app users do not need to pick an outgoing variant name themselves; consumer configurations determine which one fits.

### 10.1. Secondary variants like classes and resources

**apiElements** can include secondary artifact variants such as **classes**. They allow Gradle in certain cases to use the `.class` directory directly when compiling a project dependency instead of packaging a JAR first.

Do not confuse them:

- **apiElements** is a primary outgoing variant used in the dependency graph.
- **classes** can be a **secondary artifact set** selected during the artifact resolution phase.
- **jar** is the task that builds the JAR artifact, not a mandatory name for every variant.

One component can have **multiple primary variants**, while one primary variant can have **multiple secondary artifact sets**. Therefore "a variant equals one file" is far too narrow an understanding.

### 10.2. A configuration may only be a dependency scope

When running:

~~~bash
./gradlew :greeter:resolvableConfigurations
~~~

you will see the producer's **resolvable configurations**; the output will not necessarily list **implementation** as a resolvable dependency tree, because **implementation** is meant for declaring dependencies rather than being resolved directly.

In the modern Java ecosystem:

~~~text
api / implementation / runtimeOnly
         |
         v
dependency scopes (declaring dependencies)

compileClasspath / runtimeClasspath
         |
         v
resolvable configurations (consumer with requirements)

apiElements / runtimeElements
         |
         v
consumable configurations (producer publishing variants)
~~~

This separation of roles prevents arbitrarily configuring a single configuration to declare, resolve, and be consumed all at once.

## 11. Inspecting the Consumer Side: Which Variant Did Gradle Select?

### 11.1. Resolvable configurations report

~~~bash
./gradlew :app:resolvableConfigurations
./gradlew :app:resolvableConfigurations --configuration compileClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
./gradlew :app:resolvableConfigurations --configuration testCompileClasspath
./gradlew :app:resolvableConfigurations --configuration testRuntimeClasspath
~~~

The report describes the consumer's requirements. Compare **org.gradle.usage**, **org.gradle.category**, and **org.gradle.jvm.version** with **:greeter**'s outgoing variants to understand why Gradle selected a variant.

### 11.2. Dependency tree

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testCompileClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

The same **project :greeter** can appear in multiple reports. That **does not** automatically prove Gradle used the same variant in all reports. Each resolvable configuration has different requirements and is resolved in its own context.

In the demo's test classpaths, you can see both the dependency on the main feature of **:greeter** and the dependency on the fixture capability. The dependency tree does not always display the capability or variant in one easy-to-read line; use **dependencyInsight** or the outgoing/resolvable reports as well.

### 11.3. dependencyInsight

~~~bash
./gradlew :app:dependencyInsight \
  --configuration compileClasspath \
  --dependency greeter

./gradlew :app:dependencyInsight \
  --configuration runtimeClasspath \
  --dependency greeter

./gradlew :app:dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency greeter
~~~

In Windows PowerShell, write each command on one line without backslashes for line continuation:

~~~powershell
.\gradlew.bat :app:dependencyInsight --configuration compileClasspath --dependency greeter
.\gradlew.bat :app:dependencyInsight --configuration runtimeClasspath --dependency greeter
.\gradlew.bat :app:dependencyInsight --configuration testRuntimeClasspath --dependency greeter
~~~

In modern Gradle, **dependencyInsight --all-variants** can additionally show the variants considered, depending on resolution state and version. Do not assume a collapsed dependency tree displays every matching detail.

**Inspection rule:** check the producer's **outgoingVariants** report first, check the consumer's **resolvableConfigurations** attributes next, and finally use **dependencyInsight** to see the concrete decision.

## 12. What Is a Capability and How Does It Relate to Variants?

### 12.1. Identity and feature

A component normally has a **default capability** matching its **group:name:version** coordinates. For example, in the demo:

~~~text
demo.variants:greeter:1.0
~~~

When the Java Test Fixtures Plugin is enabled, Gradle creates a different capability for fixtures:

~~~text
demo.variants:greeter-test-fixtures:1.0
~~~

You should not say **test-fixtures is a different version of greeter**: it is a feature of the same component. The capability tells Gradle **which ability** the variant provides, while attributes distinguish **how that ability is used**.

### 12.2. A feature can have both API and runtime variants

~~~text
Main capability
  - apiElements      (java-api)
  - runtimeElements  (java-runtime)

Fixtures capability
  - testFixturesApiElements      (java-api)
  - testFixturesRuntimeElements  (java-runtime)
~~~

A consumer can request the main capability for the application and the fixtures capability for tests. Gradle uses capability matching and attributes together.

Two independent producers can provide the **same capability**, such as two mutually exclusive implementations for the same logging binding. When both appear in a dependency graph, Gradle can report a **capability conflict** and require an explicit selection policy. This is a **capability conflict**, different from "no variant has compatible attributes."

### 12.3. Custom feature variants

In a Java library, a **metrics** feature can be registered as follows:

~~~groovy
plugins {
    id 'java-library'
}

group = 'demo.variants'
version = '1.0'

java {
    registerFeature('metrics') {
        usingSourceSet(sourceSets.create('metrics'))
    }
}
~~~

This snippet **only illustrates producer configuration**, not a complete standalone build file to run metrics functionality. You still need the feature's sources, separate dependencies, and a consumer requesting the feature.

Gradle creates configurations for the feature such as **metricsApi**, **metricsImplementation**, **metricsApiElements**, and **metricsRuntimeElements**, plus a default capability following the feature naming convention, usually of the form **group:component-metrics:version**.

The consumer can request the capability explicitly:

~~~groovy
dependencies {
    implementation(project(':greeter')) {
        capabilities {
            requireCapability('demo.variants:greeter-metrics')
        }
    }
}
~~~

**Do not paste the two custom feature snippets directly into the section 9 demo without adding the metrics source set and updating the producer.** The goal is to illustrate that a producer can add a feature, and the consumer must request the right capability.

### 12.4. Difference between feature variants and multiple separate modules

One component with multiple feature variants fits well when features belong to the same library, share an identity/version, and you want Gradle to express separate APIs. Multiple independent modules fit when they have different release lifecycles, ownership, dependency policies, or versioning.

Do not try to turn every module into a variant just to reduce the number of Gradle projects. The complexity of variant metadata, capabilities, and publishing must provide real value.

## 13. Gradle Module Metadata and Maven POM

### 13.1. Metadata determines which variants consumers know about

When a consumer uses a **project dependency**, Gradle can inspect the producer's model directly. When a consumer uses an **external dependency** from a repository, Gradle must read the published metadata.

**Gradle Module Metadata** (**.module** file) describes variants, attributes, capabilities, dependencies, and artifacts much more richly than a traditional Maven POM. A Maven POM focuses on coordinates/scopes/dependencies; Gradle can **derive** some variants from Maven metadata, but it cannot necessarily reconstruct every feature and custom attribute of the producer.

Therefore, a project dependency using test fixtures properly does not mean **every external Maven release** has an equivalent fixture capability. The producer must publish appropriate metadata and the repository must serve it.

### 13.2. Publishing a Java component

Illustrative example in the producer:

~~~groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
    id 'maven-publish'
}

group = 'demo.variants'
version = '1.0'

publishing {
    publications {
        library(MavenPublication) {
            from components.java
        }
    }
}
~~~

This is **not required to run the local lab**, and it lacks a target repository/credentials for actual publishing. It shows that using **components.java** lets maven-publish pull the Java component model along with its published variants.

When publishing, inspect the generated Gradle Module Metadata and POM. Do not assume a POM will preserve Gradle custom attributes/capabilities; when consumers are Gradle builds needing feature variants, **.module metadata** is especially important.

### 13.3. Compatibility with non-Gradle consumers

A typical Maven consumer does not apply the full Gradle attribute schema. If the library must be usable from Maven/IDEs/other tools, design artifacts, classifiers, and POMs so users can retrieve the appropriate parts.

Do not promise that a published custom variant will be understood the same way by every tool as by Gradle. When a feature is critical across multiple ecosystems, consider publishing a separate module or documenting it clearly.

## 14. When Does Gradle Report No Matching Variant?

The message usually looks like:

~~~text
No matching variant of project :greeter was found.
The consumer was configured to find a library ...
...
- Variant 'apiElements' ... incompatible because ...
- Variant 'runtimeElements' ... incompatible because ...
~~~

Exact wording and listed attributes vary by Gradle/plugin version; this is an **illustrative error shape**.

Some common causes:

| Cause | Symptom | Fix |
| --- | --- | --- |
| Consumer requests too low a Java version | Producer targets a higher JVM than requested | Use a compatible toolchain/variant; do not fake the number |
| Different platform | Consumer wants JVM, producer only has native/JS/Android variants | Use the right component/plugin or publish a JVM variant |
| Incompatible usage | Requests java-api but producer publishes something else | Check producer outgoing variants and consumer attributes |
| Wrong category | Consumer needs a library, producer only has a platform | Use platform(...) or proper dependency semantics |
| No consumable configuration | Producer has not applied a plugin publishing components/variants | Check plugins and canBeConsumed/attributes |
| Custom attributes do not match | Producer/consumer use different type/value/schema | Standardize attribute key, type, compatibility rules |
| Consumer requests a missing capability | **testFixtures(...)** with a library not publishing fixtures | Enable java-test-fixtures or fix the requirement |
| Missing artifact/metadata | External module lacks .module or artifact variant | Check metadata, publication, and repository |

### 14.1. JVM target mismatch

In the demo, both producer and consumer use **JavaLanguageVersion.of(17)**. If the producer were compiled only for Java 21 while the consumer required Java 17, Gradle might fail to select a variant because **org.gradle.jvm.version** is incompatible.

**Do not fix this by faking the producer attribute to 17 when the actual bytecode requires Java 21.** The fix must make the artifact genuinely compatible (compile with the proper JDK/toolchain and APIs), choose a different producer version, or upgrade the consumer environment if permitted.

Also distinguish:

- **JDK running Gradle**: execution environment for Gradle/daemon.
- **Java toolchain**: compiler/runtime used by Java tasks.
- **org.gradle.jvm.version** of an outgoing variant: target JVM characteristic published by Gradle, usually derived from Java plugin configuration.

They can differ, but they must remain consistent with actual capability.

### 14.2. Not choosing the right category

If the consumer requests a **platform** (BOM/dependency constraints) while the producer is a **library**, or vice versa, Gradle can report an incompatible variant category. Use dependency syntax with the right semantics:

~~~groovy
dependencies {
    implementation platform('org.example:example-bom:1.0')
}
~~~

This is an **illustrative syntax snippet** with a placeholder BOM coordinate. A platform is a different kind of component/variant from a Java library JAR. Do not force a regular library JAR to act as a platform merely by changing classifiers.

### 14.3. "No variants exist" when a custom consumable configuration lacks attributes

A custom producer might create a configuration to consume artifacts without **attaching appropriate attributes**. Variant-aware resolution requires the producer to publish variants with attributes; an attributeless configuration will not automatically satisfy requests.

Modern Gradle recommends defining clear roles and attaching attributes at least to consumable configurations. Do not work around this by manually selecting configurations by name in legacy dependency declarations when proper variants can be designed.

## 15. When Does Gradle Report Cannot Choose Between Variants?

An ambiguity error can appear if multiple outgoing variants of the producer **are all compatible** with the consumer, yet the attribute schema lacks sufficient information or disambiguation rules to pick one.

For example, suppose you add:

~~~text
producer:
  - blueElements: category=library, usage=java-runtime
  - greenElements: category=library, usage=java-runtime

consumer:
  - needs category=library, usage=java-runtime
~~~

Without another attribute or capability distinguishing the two variants, Gradle cannot tell whether blue or green is intended.

How to handle it:

1. Identify **how the two variants actually differ in domain terms**: JVM version, environment, packaging, or feature?
2. Declare an appropriate dedicated attribute with the **right type**, adding schema compatibility/disambiguation if needed.
3. Or distinguish them by **capability** when they are different features.
4. If there are not actually two meaningful usages, publish only one variant to avoid ambiguity.
5. Use **outgoingVariants** and **resolvableConfigurations** to verify instead of adding an arbitrary global resolution rule.

For the standard Java Library Plugin, default attributes are already designed to distinguish API/runtime usage, so do not modify them without understanding the requirements.

## 16. Variant Conflict Differs from Capability Conflict

Two easily confused error types:

**No matching / ambiguous variant:** failure to select a suitable usage from the same producer component based on attributes.

**Capability conflict:** a dependency graph has multiple providers offering the same capability that cannot coexist under capability resolution rules; Gradle must pick a provider or report a conflict.

For example, in the logging ecosystem, two different implementations both declaring an "SLF4J binding" capability can conflict. This is a **conceptual example**; the capability must actually be published by the producers or added by a consumer metadata rule—Gradle does not know every competing binding by default.

Do not use **force version** or **exclude** indiscriminately to hide every capability conflict. Decide explicitly which implementation is allowed to provide that capability and keep the dependency graph consistent.

## 17. Is a Variant a Configuration in Gradle?

The answer is **closely related, but not identical**.

In the Java Library Plugin:

- **apiElements** and **runtimeElements** are **consumable configurations** and thus represent outgoing variants.
- **api** and **implementation** are dependency declaration scopes; they are not outgoing variants selectable by consumers.
- **compileClasspath** and **runtimeClasspath** are resolvable configurations with attributes expressing consumer needs.
- A consumable configuration can have **secondary variants** for artifact sets, such as classes or resources.
- When published, Gradle Module Metadata can contain variants described from the component and related metadata.

In modern custom plugin code, use the proper configuration role APIs: **canBeConsumed** for producer variants, **canBeResolved** for consumer requests, and **canBeDeclared** for dependency scopes depending on Gradle version/API. Avoid enabling all three roles indiscriminately, especially in newer Gradle versions.

## 18. Intentional Experiments on the Java 17 Lab

Try **one change at a time**, then revert it.

### Experiment 1: Observe main variants

Run:

~~~bash
./gradlew :greeter:outgoingVariants --variant apiElements
./gradlew :greeter:outgoingVariants --variant runtimeElements
~~~

Note **usage**, **capability**, **JVM target**, and **artifact**. Identify similarities and differences; do not infer "same JAR means same variant."

### Experiment 2: Inspect consumer requests

~~~bash
./gradlew :app:resolvableConfigurations --configuration compileClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
~~~

Compare **java-api** with **java-runtime**. Use **:app:dependencyInsight** to observe Gradle's actual decision.

### Experiment 3: Remove the fixture dependency in app

Temporarily remove:

~~~groovy
testImplementation(testFixtures(project(':greeter')))
~~~

Run **./gradlew :app:compileTestJava**. Java source FixtureSmoke cannot see **demo.greeter.fixtures.FixtureMessages**, so the compiler reports missing package/class. Restore the dependency line.

### Experiment 4: Remove java-test-fixtures in greeter

Temporarily remove the plugin:

~~~groovy
id 'java-test-fixtures'
~~~

Keep the consumer requesting **testFixtures(project(':greeter'))** and run **:app:compileTestJava**. Gradle no longer has a fixture capability/variant offered, so resolution fails. Restore the plugin before continuing.

### Experiment 5: Change Java target

If both Java 17 and a newer Java toolchain are available, you can try an incompatible target configuration to see Gradle report **org.gradle.jvm.version**. Do not edit the JVM version attribute to a fake value to trick matching; to verify properly, actually compile the artifact for that version and compare.

### Experiment 6: Verify the production/test boundary

Temporarily place an import of **FixtureMessages** into **app/src/main/java/demo/app/Main.java**. Since the fixture dependency is only in testImplementation, **compileJava** is prevented from seeing this class. Revert and keep fixtures in test sources. This is the purpose of variant selection based on need.

## 19. Common Misconceptions

| Misconception | More accurate reality |
| --- | --- |
| "A component is just one JAR." | A component can publish multiple variants, artifacts, and dependency graphs. |
| "Variant just means version 1.0 or 2.0." | Version selects a release; variant selects how that release is used. |
| "apiElements is always a different JAR from runtimeElements." | They can often share the main JAR while differing in usage and dependency metadata. |
| "implementation is an outgoing variant." | implementation is typically a dependency scope; outgoing variants are apiElements/runtimeElements. |
| "One project equals one variant." | One Java project can publish multiple variants; one build comprises multiple projects. |
| "compileClasspath and apiElements are equivalent names." | compileClasspath is a consumer resolution request; apiElements is a producer offering. |
| "I must write the variant name inside implementation project(...)." | Gradle usually selects it automatically via attributes. |
| "Capability is the same as attribute." | Capability describes feature/identity; attribute describes characteristics and usage. |
| "Fixtures must be added to the app's implementation." | Test fixtures should be requested in test scope when needed. |
| "outgoingVariants lists tasks that will run." | It lists variants offered by the producer, not the task graph. |
| "A consumer always downloads every artifact of every variant." | Gradle selects the appropriate variant/artifact; it does not download everything just because the producer publishes it. |
| "No matching variant means a missing file in cache." | It is usually incompatible metadata/attributes/capabilities; read the specific reason. |
| "Having the testFixtures plugin means tests run automatically." | The plugin creates the fixture source set/variants; test tasks still need a test framework and separate configuration to run tests. |
| "Maven POM always contains all Gradle variants." | Gradle Module Metadata expresses variants more richly than POM. |
| "A variant selected for compile means runtime must use it too." | Each resolvable configuration has its own requirements and resolution. |

## 20. Three-Layer Diagnostic Workflow

### 20.1. Is the producer publishing the right variants?

~~~bash
./gradlew :greeter:outgoingVariants
./gradlew :greeter:outgoingVariants --all
~~~

Check:

- Outgoing variant names, attributes, capabilities, artifacts.
- Did the plugin create the expected feature/test-fixtures variants?
- Is the target JVM version actually compatible?
- Are two consumable variants sharing identical attributes and capability causing ambiguity?
- For an external module, was metadata published properly and does the repository serve **.module**?

### 20.2. What is the consumer requesting?

~~~bash
./gradlew :app:resolvableConfigurations --configuration compileClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
~~~

Compare requested **usage**, **category**, **bundling**, **libraryelements**, **jvm.version**, and any custom attributes. If the consumer requests fixtures, check whether that capability exists on the producer.

### 20.3. What did Gradle select and why?

~~~bash
./gradlew :app:dependencyInsight --configuration compileClasspath --dependency greeter
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency greeter
./gradlew :app:dependencyInsight --configuration testRuntimeClasspath --dependency greeter
~~~

On error, try adding **--stacktrace** or **--info** to the task performing dependency resolution. Do not immediately delete the entire cache on **No matching variant**: the cache cannot invent attributes/capabilities that the producer never published.

**Decision flow:**

~~~text
Gradle cannot select a dependency variant
          |
          v
Does producer have the right outgoing variant?
          |
          No ----> Check plugins, publishing, metadata
          |
         Yes
          |
          v
What usage/category/JVM does consumer request?
          |
          v
Is any variant compatible?
          No ----> Fix target/platform/attributes
          |
         Yes
          |
          v
Is the requested capability provided?
          No ----> Add feature/fixture or fix dependency
          |
         Yes
          |
          v
Multiple indistinguishable candidates remain?
         Yes ----> Add sensible attributes/schema/capability
          |
          No
          |
          v
Inspect dependencyInsight and artifact resolution
~~~

## 21. Reinforcement Exercises

### Exercise 1: Compare API and runtime

From the lab, read **outgoingVariants** of `:greeter` and **resolvableConfigurations** of `:app`. Create a two-column table: does the consumer request **java-api** or **java-runtime**, and which variant on the producer satisfies it?

### Exercise 2: Distinguish scopes

In project `:greeter`, suppose there is an **api** dependency and an **implementation** dependency. Predict which dependency should appear on the consumer's **compileClasspath** and which should be present when the consumer runs. Explain why separating these scopes reduces coupling.

### Exercise 3: Add test fixtures

Inspect the path **src/testFixtures/java** and the line **testImplementation(testFixtures(project(':greeter')))**. Why shouldn't fixtures automatically appear on **:app:runtimeClasspath**? When does a consumer actually request the fixture capability?

### Exercise 4: Capability and attribute

Using the variants table in section 8, identify:

- Which capability does the main API variant carry?
- Which capability does the fixture runtime variant carry?
- Which attribute distinguishes API and runtime?
- Why can a single feature have two variants?

### Exercise 5: Investigate a no matching variant error

Suppose a consumer requests target Java 17, while the producer only has a variant requiring Java 21. Should you fix sources/toolchain/publishing or arbitrarily change a metadata attribute? Explain the risk of labeling Java 21 bytecode as Java 17.

### Exercise 6: Design a new feature

If the Greeter library adds a JSON formatter feature with an external dependency, would you expand the main implementation or use a feature variant? Consider: how many consumers need JSON, whether the dependency is large, whether the API is independent, and whether metadata will be published properly.

### Self-Check Questions

1. What is a variant of a component?
2. Why can multiple variants point to the same artifact?
3. Which two usages do **apiElements** and **runtimeElements** serve?
4. Is **implementation** an outgoing variant?
5. Is **compileClasspath** an outgoing variant of a producer?
6. Which scenario is the **org.gradle.jvm.version** attribute used to handle?
7. Why do test fixtures have a separate capability?
8. Should a library's test fixtures be added to production implementation?
9. When an external Maven component lacks Gradle Module Metadata, what can be lost?
10. Which two perspectives do **outgoingVariants** and **dependencyInsight** serve?
11. How does **No matching variant** differ from **capability conflict**?
12. Why should you avoid creating two outgoing variants with identical attributes and capability?

**Answer hints:** (1) a way of using a component with attributes/dependencies/artifacts/capabilities; (2) they differ in metadata/usage, not necessarily in files; (3) java-api and java-runtime; (4) no, it is a dependency scope; (5) no, it is a consumer resolvable configuration; (6) JVM target compatibility; (7) allows requesting fixtures independently of the main feature; (8) usually no; (9) inability to fully represent variants/capabilities/custom attributes; (10) what the producer offers and what Gradle selected and why; (11) difference between incompatibility and multiple providers of the same capability; (12) ambiguity.

## 22. Application Checklist and Official Documentation

When reviewing a Gradle build with multiple modules/libraries, check:

- [ ] Library-producing projects apply the appropriate plugin, such as **java-library**.
- [ ] Dependency scopes **api/implementation/runtimeOnly** reflect the actual API.
- [ ] Outgoing variants have accurate, non-conflicting attributes/capabilities.
- [ ] Consumers use **compileClasspath/runtimeClasspath** properly rather than resolving dependency scopes directly.
- [ ] Sources/test fixtures are separated and requested via **testFixtures(...)** when needed.
- [ ] JVM toolchains and published target metadata match the actual Java target.
- [ ] Custom feature variants are created only when needed and with clear metadata.
- [ ] External dependencies are published with Gradle Module Metadata if advanced variants are needed.
- [ ] Arbitrary classifiers are not used in place of Gradle-supported feature metadata.
- [ ] **outgoingVariants**, **resolvableConfigurations**, and **dependencyInsight** are inspected before fixing matching errors.
- [ ] CI runs tests/builds on the right JDK/Gradle Wrapper and verifies the dependency graph.

### Gradle References

- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html)
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html)
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — How to Create Feature Variants for a Library](https://docs.gradle.org/current/userguide/how_to_create_feature_variants_of_a_library.html)
- [Gradle — Testing in Java & JVM Projects: Test Fixtures](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Artifact Resolution](https://docs.gradle.org/current/userguide/artifact_resolution.html)
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle — Capabilities](https://docs.gradle.org/current/userguide/component_capabilities.html)
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html)

**Conclusion:** A **component has multiple variants** because consumers do not share a single need: compilation needs the API, execution needs runtime dependencies, tests may need fixtures, and other environments may need different artifacts/capabilities. Gradle does not just answer **"which version of the library should I get?"**—it also answers **"which usage of that library should I get?"**. Understanding producer variants, consumer attributes, and capabilities enables accurate dependency resolution, keeps production classpaths lean, and helps diagnose issues as builds grow.

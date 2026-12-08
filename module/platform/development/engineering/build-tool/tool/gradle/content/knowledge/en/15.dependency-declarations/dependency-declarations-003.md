# compileOnly, runtimeOnly, and compileOnlyApi by Plugin

**Topic:** Build Tool Gradle  
**Knowledge Area:** Dependency Declarations

## Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **compileOnly**, **runtimeOnly**, and **compileOnlyApi** with respect to the declaring module's classpaths and the consuming module's classpaths.
2. Understand that **plugins determine which configurations exist**: the Java Plugin, Java Library Plugin, Application Plugin, Java Test Fixtures Plugin, and other JVM plugins do not share an identical set of configurations.
3. Compare these three configurations against **implementation** and **api**; choose the right one when a library is needed at compile time but not runtime, or vice versa.
4. Read **compileClasspath**, **runtimeClasspath**, **apiElements**, and **runtimeElements** instead of guessing from a single line in dependencies { ... }.
5. Build a multi-module **Gradle Groovy DSL + Java 17** project containing an internal compile-only annotation, a compile-time annotation exposed to consumers, and a runtime provider loaded only at execution time.
6. Explain missing-class errors at compile/runtime, the difference between annotations and annotation processors, the consequences of misusing compileOnlyApi, and metadata publishing limitations.

**Keep in mind first:** These are **dependency configurations**, not dependency types and not tasks. Within the same configuration, you can declare an external module, a project dependency, or a file dependency; the configuration name indicates **which classpath it is placed onto**.

## 1. Two Questions: Compile Where, Runtime Where?

When reading a dependency declaration, do not merely ask "does this code need the library or not?". Ask four questions:

- **Does the current module need it to compile?**
- **Does the current module need it to run?**
- **Does another module depending on this module need it to compile?**
- **Does another module depending on this module need it to run?**

Example of a Java library **lib** used by module **app**:

~~~text
           lib (producer)                            app (consumer)
     ┌─────────────────────────┐               ┌──────────────────────────┐
     │ compile lib             │               │ compile app against lib  │
     │ runtime lib             │──────────────>│ runtime app with lib     │
     └─────────────────────────┘               └──────────────────────────┘

  compileOnly    -> lib compile only; not added to runtime, not exposed to app compile
  runtimeOnly    -> lib runtime; included in app runtime via the appropriate runtime variant
  compileOnlyApi -> lib compile and app compile; not added to lib/app runtime
~~~

**Scope of this table and diagram:** The standard Java Library Plugin model with a typical project dependency using standard Gradle variants. When a plugin defines custom variants, Android build types, test fixtures, or publishes to other metadata formats, consult that plugin's specific documentation.

### 1.1. Core Matrix with the java-library Plugin

| Configuration in lib | lib compileClasspath | lib runtimeClasspath | app compileClasspath using project(':lib') | app runtimeClasspath |
|---|---|---|---|---|
| **compileOnly** | Yes | No | No | No |
| **runtimeOnly** | No | Yes | No | Yes |
| **compileOnlyApi** | Yes | No | Yes | No |
| **implementation** | Yes | Yes | Usually no | Yes |
| **api** | Yes | Yes | Yes | Yes |

"Yes" means the dependency belongs to the corresponding classpath/variant under the standard model, not that every class in the dependency is guaranteed to be loaded into the JVM. Class loading also depends on Java code. "Usually no" for implementation reflects java-library's API/implementation separation; for other plugins and metadata formats, check the resolved variant.

Quick summary:
- **compileOnly** = only **lib** itself needs it to **compile**.
- **compileOnlyApi** = both **lib and consumer** need it to **compile**, but **runtime does not**.
- **runtimeOnly** = needed at **runtime**, while **main code does not compile directly against types** from that dependency.
- **api** = part of the public API needed at both compile time and runtime.
- **implementation** = internal dependency needed at compile time and runtime within the module, but not exposed on the Java Library consumer's compile classpath under the standard model.

### 1.2. They Are Not Tasks

Correct:

~~~groovy
dependencies {
    compileOnly 'com.example:annotations:1.0'
    runtimeOnly 'com.example:runtime-provider:1.0'
}
~~~

Incorrect by intent:

~~~text
./gradlew compileOnly
./gradlew runtimeOnly
~~~

These two names are **configurations for declaring dependencies**; they do not automatically become tasks. To inspect which libraries Gradle selects, resolve **compileClasspath** and **runtimeClasspath** of the appropriate project instead of assuming declarable buckets can always be resolved directly.

## 2. compileOnly: Needed at Compile Time, Not Carried Automatically to Runtime

### 2.1. Mechanism

Example with the Java Plugin:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    compileOnly 'com.example:compile-hints:1.0'
}
~~~

The library name above **only illustrates syntax**, not coordinates verified to exist; do not run the example verbatim if the repository does not contain it.

Gradle places compile-hints on the **main source set's compileClasspath**, but omits it from the module's standard **runtimeClasspath** and does not treat it as a runtime dependency propagated to consumers. It fits when the JDK/compiler must see a type **at compile time** without keeping that type at runtime, or when the runtime will be supplied separately by the environment.

### 2.2. Common Use Cases

**Compile-time-only annotations:** A library provides an annotation with RetentionPolicy.SOURCE or a compile-time hint. The Java compiler needs the annotation type to compile annotated code; the running program does not need to load the annotation class if it is unused at runtime.

**Container-provided APIs:** For example, an application running inside a servlet container may need servlet types to compile. A compliant container supplies the implementation/library at runtime. Here compileOnly can be right if you **know for certain** the runtime environment provides the required API. If run as a standalone app without a container, compileOnly causes missing runtime classes.

**Libraries replaced at runtime:** Some dependencies are shaded or swapped with another dependency at runtime. This requires thorough understanding of the dependency graph and binary compatibility; do not treat compileOnly as an arbitrary size-optimization trick.

**Do not use compileOnly for a library whose classes main code still invokes at runtime** unless something else supplies that library at runtime. Successful Java compilation **does not guarantee** the JVM can execute it.

### 2.3. Symptom of a Mistake

~~~java
package demo;

import demo.optional.OptionalApi;

public final class Runner {
    public static void main(String[] args) {
        System.out.println(OptionalApi.message());
    }
}
~~~

This is **illustrative code**, not part of the complete lab. Suppose OptionalApi is provided only via compileOnly; the Java compiler can compile Runner. However, if executed without OptionalApi on runtimeClasspath, the JVM may throw NoClassDefFoundError when attempting to execute the call. **compileOnly does not make the class appear at runtime.**

### 2.4. compileOnly vs. annotationProcessor

Many developers see Lombok or an annotation library and assume compileOnly is enough to generate code. In reality:

- **compileOnly** makes types/annotations visible to the compiler.
- **annotationProcessor** supplies the **annotation processor** to the Java compiler to process annotations and generate code if applicable.
- A library like Lombok typically needs to be declared in **both compileOnly and annotationProcessor** according to the compatibility guide of the library itself and the Gradle/plugin version in use.
- If an annotation has no processor to execute (such as the SOURCE-retention marker in the lab), **annotationProcessor is not needed**.

Example declaration shape, not intended to be executed as-is since versions must follow project guidelines:

~~~groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.42'
    annotationProcessor 'org.projectlombok:lombok:1.18.42'
}
~~~

When testing code that requires annotations or generated classes, also consider **testCompileOnly** and **testAnnotationProcessor**, or specific test framework configurations if appropriate. Do not assume main's compileOnly is automatically added to every test source set.

## 3. runtimeOnly: Needed at Runtime, Not a Primary Compile Dependency

### 3.1. Mechanism

A module may load plugins, providers, or drivers at runtime via **ServiceLoader**, reflection, framework discovery, or configuration where Java source never imports the implementation type.

Example:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    // Needed at runtime, not added to main's compileClasspath.
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.13'
}
~~~

This is an illustrative example of a runtime implementation/provider, **not a complete logging application**. If code uses SLF4J API classes directly, you still need the appropriate API dependency at compile time; a binding in runtimeOnly does not replace the API on compileClasspath.

**runtimeOnly** is present on **runtimeClasspath**, absent from the main module's **compileClasspath**; when a Java library is consumed by another module, runtimeOnly is typically included in the consumer's runtime variant, not its compile variant.

### 3.2. Suitable Use Cases

- **JDBC driver implementations** when source code only uses java.sql and the provider is loaded by DriverManager or driver name at runtime.
- **Logging implementations/bindings** needed at execution time while source compiles against a separate logging API.
- **ServiceLoader providers** registered under META-INF/services and consumed through a separately declared SPI interface.
- **Runtime plugins** discovered and loaded from the classpath by a framework without the app importing plugin classes directly at compile time.

**Do not declare runtimeOnly and then directly import implementation classes in main Java code.** The compiler will not see those classes because they are absent from compileClasspath, unless another dependency accidentally provides the same type.

### 3.3. With java-library Projects, How Does runtimeOnly Propagate?

If **lib** has:

~~~groovy
dependencies {
    runtimeOnly project(':runtime-provider')
}
~~~

and **app** has:

~~~groovy
dependencies {
    implementation project(':lib')
}
~~~

then when **app runs** using lib's runtime variant, runtime-provider can be carried into runtimeClasspath. Yet when **app compiles** or **lib compiles**, runtime-provider is not supplied via runtimeOnly.

This makes runtimeOnly well suited for dependencies loaded by name without needing compile-time types.

## 4. compileOnlyApi: Compile-Only Yet Part of the Consumer's Compile Contract

### 4.1. Why Add the Word Api?

In a Java library, some types must be present when another project compiles against the library, **even though those types are not needed at runtime**.

Examples:
- Public annotations intended for compile-time use that belong to the library's compile signature/API.
- A compile-time API type that will be replaced or provided separately by the runtime environment.
- In Java Module System projects, a dependency needed only at compile time that must be exposed to consumer modules via the corresponding directive.

If you only use **compileOnly**, consumers do not receive the dependency on compileClasspath. If you use **api**, consumers also receive it at runtime even though it is not actually needed there, leaking an unwanted runtime dependency.

**compileOnlyApi** solves this middle ground cleanly:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    compileOnlyApi project(':public-hints')
}
~~~

Module :lib compiles thanks to :public-hints, and a consumer compiling against :lib also sees :public-hints. Yet when the app runs, declaring compileOnlyApi alone **does not** place public-hints onto runtimeClasspath.

### 4.2. compileOnlyApi Only Exists When a Plugin Provides It

**Key takeaway of "by plugin":** You cannot assume every Gradle build has the compileOnlyApi configuration.

- The **java-library** plugin provides compileOnlyApi to model APIs needed at compile time without runtime presence.
- The plain **java** plugin provides compileOnly and runtimeOnly, but you should not assume compileOnlyApi exists without java-library or another plugin creating it.
- The **application** plugin applies the Java model; it has compileOnly/runtimeOnly for Java code, while compileOnlyApi is not a default need for applications and should not be treated as always available.
- The **java-gradle-plugin** automatically applies java-library and uses compileOnlyApi for the Gradle API as defined by the Gradle Plugin Development Plugin. This is a concrete example of another plugin **tailoring the dependency model**.
- The **java-test-fixtures** plugin creates its own configuration family for test fixtures, such as testFixturesCompileOnly, testFixturesCompileOnlyApi, and testFixturesRuntimeOnly. They are **not synonymous** with the main source set's compileOnlyApi.
- Android Gradle Plugin, Kotlin Multiplatform, Scala, or third-party plugins may have different names/variants. Always check **the documentation and configurations actually created by that plugin**, rather than blindly copying Gradle Java names to another plugin.

### 4.3. Table by Plugin

| Plugin or Environment | compileOnly | runtimeOnly | compileOnlyApi | Notes |
|---|---|---|---|---|
| **java** | Yes | Yes | Not a default main configuration to rely on | Used for Java source sets; lacks java-library's full API/implementation separation |
| **application** | Yes via Java Plugin | Yes via Java Plugin | Not a default configuration for applications | app provides run and distribution tasks |
| **java-library** | Yes | Yes | **Yes** | api, implementation, compileOnlyApi interact with consumer compile/runtime variants |
| **java-gradle-plugin** | Yes | Yes | **Yes** because plugin applies java-library | Gradle API is typically added automatically to compileOnlyApi by the plugin |
| **java-test-fixtures** with Java plugin | Main configuration family per Java plugin | Same as main | Has **testFixturesCompileOnlyApi** for fixtures | Test fixtures have their own ABI/variant |
| **java-platform** | Does not use standard Java compilation model | Does not use standard Java runtime model | Not applicable like a library source plugin | Declares constraints/platforms via the platform API |
| **Third-party plugins / AGP / KMP** | Plugin/variant dependent | Plugin/variant dependent | Do not guess | Check actual configurations and plugin docs |

**Do not equate similar names:** testFixturesCompileOnlyApi describes the compile-time API of **fixtures**, whereas compileOnlyApi describes the main Java library. An external plugin might also create a configuration with the same name but different semantics; verify against the version in use.

### 4.4. How Do api, implementation, and compileOnlyApi Differ?

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api project(':public-runtime-api')
    implementation project(':internal-runtime-lib')
    compileOnlyApi project(':compile-hints')
    compileOnly project(':private-compile-hints')
    runtimeOnly project(':runtime-provider')
}
~~~

This is a **declaration schematic**; the project paths are hypothetical examples only. Do not run it verbatim unless those projects are included.

- api: used for both compile and runtime of the library and consumer.
- implementation: library compile and runtime; consumer normally receives runtime, not the compile variant of implementation.
- compileOnlyApi: library compile + consumer compile, not carried to runtime.
- compileOnly: internal library compile only, not carried to consumer compile or runtime.
- runtimeOnly: library runtime and consumer runtime, not used to compile library or consumer.

**Do not turn every compileOnly into compileOnlyApi.** Exposing an internal dependency bloats the consumer's compile classpath and creates unnecessary coupling. Use compileOnlyApi only when it is genuinely a **compile-time contract** of the public API.

## 5. Gradle Variants and Metadata: Why Classpaths Differ

### 5.1. Three Important Configuration Groups

In the Java Library Plugin, Gradle distinguishes:

1. **Declarable/bucket:** where you write dependencies { compileOnly ...; runtimeOnly ...; compileOnlyApi ... }.
2. **Resolvable:** configurations requested to resolve into files, such as compileClasspath, runtimeClasspath, testCompileClasspath, testRuntimeClasspath.
3. **Consumable/outgoing:** variants that other projects can request, such as apiElements, runtimeElements.

Visualization:

~~~text
  Module lib:
      compileOnly ------------------+
      compileOnlyApi ---------------+----> lib compileClasspath
      api --------------------------+
      implementation ---------------+

      api + implementation + runtimeOnly ---> lib runtimeClasspath

      api + compileOnlyApi -----------------> apiElements
      api + implementation + runtimeOnly ---> runtimeElements

  Module app:
      compileClasspath ----> selects lib apiElements
      runtimeClasspath ----> selects lib runtimeElements
~~~

This is a **conceptual** diagram, omitting artifacts/attributes, test configurations, and other extendsFrom relationships. The goal is to understand that compileOnlyApi goes into **apiElements** while runtimeOnly goes into **runtimeElements**. Plugins can add custom variants and conditions.

### 5.2. Do Not Resolve a Bucket Directly If It Is Non-Resolvable

Appropriate commands:

~~~bash
./gradlew :lib:dependencies --configuration compileClasspath
./gradlew :lib:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

You can inspect outgoing variants:

~~~bash
./gradlew :lib:outgoingVariants
~~~

On Gradle versions supporting the task and with the appropriate plugins, the report displays apiElements/runtimeElements along with capability, attribute, and artifact details. Exact output varies by version; do not try to match every line verbatim.

Be careful: Gradle has many configurations strictly for declaration that cannot be resolved directly. When running dependencies --configuration compileOnly, a Gradle version may print only **declared** dependencies or report that it cannot be resolved depending on the API and task. To see the **actual Java classpath**, inspect compileClasspath or runtimeClasspath.

### 5.3. Publishing a Library and Metadata

If you publish a java-library using maven-publish:

- Gradle Module Metadata can express **compile/runtime variants** in richer detail, including the distinction between compileOnlyApi and runtimeOnly.
- Maven POM has a less granular scope model than Gradle Module Metadata. Do not assume every Maven/Groovy/Kotlin/IDE consumer reproduces compileOnlyApi behavior **identically** to a Gradle project dependency.
- If a public library API contains compile-only types, verify the **published** artifact in an actual consumer environment: Gradle Module Metadata, POM, dependency graph, and classes required by the compiler/JVM.
- compileOnly/compileOnlyApi **do not** automatically determine which classes get packaged into a JAR, nor do they handle shaded/relocated code; builds need dedicated packaging mechanisms when shading.

Especially for public libraries consumed by uncontrolled users, avoid designing a public API around compile-time-only classes that are missing at runtime if the JVM might need to load them. An annotation with **RetentionPolicy.SOURCE** in the lab safely illustrates compile-time-only usage.

## 6. Java 17 Hands-On Project — Verifying All Three Configurations

The lab is designed **without external libraries**. It creates five subprojects in a single build to separate responsibilities:

- **:public-hints** creates a public compile-time annotation that does not exist in runtime annotation metadata.
- **:internal-hints** creates an annotation used only internally in the library's code at compile time.
- **:runtime-provider** creates a class holding a message loaded by the library via reflection at runtime.
- **:lib** applies java-library and uses compileOnlyApi, compileOnly, and runtimeOnly together.
- **:app** applies application, depends on project(':lib'), and verifies both compile and runtime classpaths.

Splitting into multiple modules is **deliberate to make the scopes visible**, not a recommendation that real projects need five modules just for two annotations.

### 6.1. Requirements and Directory Structure

Requires **JDK 17** and a compatible Gradle version or project Wrapper. If a Wrapper is missing, you can run gradle wrapper using an installed Gradle version, then use ./gradlew and commit the necessary Wrapper files.

~~~text
gradle-scopes-lab/
├── settings.gradle
├── gradlew                     # generated by Gradle Wrapper
├── gradlew.bat
├── gradle/wrapper/...
├── public-hints/
│   ├── build.gradle
│   └── src/main/java/demo/hints/PublicHint.java
├── internal-hints/
│   ├── build.gradle
│   └── src/main/java/demo/internal/InternalHint.java
├── runtime-provider/
│   ├── build.gradle
│   └── src/main/java/demo/runtime/RuntimeBanner.java
├── lib/
│   ├── build.gradle
│   └── src/main/java/demo/lib/Facade.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
~~~

**settings.gradle:**

~~~groovy
rootProject.name = 'gradle-scopes-lab'

include(
    'public-hints',
    'internal-hints',
    'runtime-provider',
    'lib',
    'app'
)
~~~

No repositories { mavenCentral() } block is needed in this lab because all dependencies are **project dependencies** on modules within the same build. Running the Gradle Wrapper for the first time may still require network access to download the Gradle distribution, though the lab itself requires no external library downloads.

### 6.2. Module public-hints: Compile API Type

**public-hints/build.gradle:**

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

**public-hints/src/main/java/demo/hints/PublicHint.java:**

~~~java
package demo.hints;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface PublicHint {
}
~~~

This annotation exists **at compile time**. With RetentionPolicy.SOURCE, it is not retained in .class files, so the application does not need the annotation class at runtime merely because @PublicHint was applied in source.

### 6.3. Module internal-hints: Internal Annotation

**internal-hints/build.gradle:**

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

**internal-hints/src/main/java/demo/internal/InternalHint.java:**

~~~java
package demo.internal;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.METHOD)
public @interface InternalHint {
}
~~~

The library uses @InternalHint only on a private method. Consumers of the library do not need this annotation on their compile classpath because it is **not part of the public contract against which consumers must compile**.

### 6.4. Module runtime-provider: Needed Only at Runtime

**runtime-provider/build.gradle:**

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

**runtime-provider/src/main/java/demo/runtime/RuntimeBanner.java:**

~~~java
package demo.runtime;

public final class RuntimeBanner {
    private RuntimeBanner() {
    }

    public static String message() {
        return "active";
    }
}
~~~

The RuntimeBanner class is loaded by name via reflection inside the library to demonstrate how a **runtimeOnly** module can be used without lib's code importing its type at compile time.

Reflection is used here solely to illustrate classpaths. Production projects should consider **ServiceLoader + SPI**, dependency injection, or appropriate framework extension points; do not make reflection with hardcoded class names a default architecture.

### 6.5. Module lib: Configuring All Three Scopes

**lib/build.gradle:**

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    compileOnlyApi project(':public-hints')
    compileOnly project(':internal-hints')
    runtimeOnly project(':runtime-provider')
}
~~~

Reading line by line:

1. compileOnlyApi public-hints → lib compiles @PublicHint; **app also receives the annotation on compileClasspath** because app compiles against lib's API.
2. compileOnly internal-hints → lib compiles @InternalHint; **app is not automatically given** the internal annotation via the compile variant.
3. runtimeOnly runtime-provider → lib and app runtimes include RuntimeBanner; **lib/app compileClasspaths do not contain it** solely from the runtimeOnly declaration.

**lib/src/main/java/demo/lib/Facade.java:**

~~~java
package demo.lib;

import demo.hints.PublicHint;
import demo.internal.InternalHint;

@PublicHint
public final class Facade {
    private Facade() {
    }

    @InternalHint
    private static String prefix() {
        return "status=";
    }

    public static String display() {
        try {
            Class<?> backend =
                    Class.forName("demo.runtime.RuntimeBanner");
            Object value = backend.getMethod("message").invoke(null);
            return prefix() + value;
        } catch (ReflectiveOperationException ex) {
            throw new IllegalStateException(
                    "Runtime provider is missing or invalid", ex
            );
        }
    }
}
~~~

**Specific mechanics:**

- Importing PublicHint and InternalHint requires lib's compiler to see both modules at **compile time**.
- Both annotations use SOURCE retention; running code does not need to load annotation types.
- Facade **does not import** demo.runtime.RuntimeBanner. It looks up the class name at runtime using Class.forName and invokes the static method message.
- If :runtime-provider is missing from runtimeClasspath, reflection throws ClassNotFoundException, which is wrapped into a clear IllegalStateException.
- This example intentionally uses runtime-only discovery; if the code were changed to call RuntimeBanner.message() directly in lib, the compiler would not see the type from runtimeOnly and would report an error. Whenever code needs a type at compile time, choose a configuration that supplies it to compileClasspath.

### 6.6. Module app: Consuming the Compile API and Running the Runtime Provider

**app/build.gradle:**

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':lib')
}
~~~

**app/src/main/java/demo/app/Main.java:**

~~~java
package demo.app;

import demo.hints.PublicHint;
import demo.lib.Facade;

@PublicHint
public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("annotation=compile-only API");
        System.out.println(Facade.display());
    }
}
~~~

**Points demonstrated:**

- App **does not** declare project(':public-hints') directly, yet still **compiles with import PublicHint**, because compileOnlyApi in lib provides the annotation for consumer compilation.
- App does not import InternalHint or RuntimeBanner; they are not part of the exposed compile API.
- App runs Facade.display(), at which point **runtimeClasspath** contains :runtime-provider via lib's runtimeOnly.
- @PublicHint has SOURCE retention, so app's runtime does not need to carry public-hints.

**Note on real application design:** The example intentionally lets app use the annotation transitively to demonstrate compileOnlyApi. If app actively uses types from public-hints for its own logic (rather than merely as part of lib's API contract), declare the dependency directly to avoid accidental coupling to a transitive dependency.

### 6.7. First Run and Checking stdout

Linux/macOS:

~~~bash
./gradlew :app:run --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --quiet
~~~

If a Wrapper does not yet exist, create one with an installed Gradle or temporarily use gradle :app:run --quiet in a suitable environment. With all files at the proper paths, JDK 17/toolchain available, and a compatible Gradle version, **the output of Main.main** is:

~~~text
annotation=compile-only API
status=active
~~~

Tracing the path:

1. App compiles with PublicHint thanks to :lib compileOnlyApi.
2. The JVM running App does not need PublicHint because the annotation was stripped from .class files.
3. App calls Facade.display().
4. Facade locates demo.runtime.RuntimeBanner on **runtimeClasspath**, brought in by :lib runtimeOnly.
5. Method message() returns "active"; prefix() returns "status=", so the second line is "status=active".

This is stdout printed by the Java app, excluding Gradle/daemon logs or host details. Do not treat an arbitrary task execution order as expected log output, since Gradle determines order from the task graph.

### 6.8. Inspecting compileClasspath and runtimeClasspath per Project

Run:

~~~bash
./gradlew :lib:dependencies --configuration compileClasspath
./gradlew :lib:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

Expectations **by configuration semantics**, without needing to match Gradle's tree-printing formatting character for character:

| Resolved Classpath | :public-hints | :internal-hints | :runtime-provider | :lib |
|---|---|---|---|---|
| **:lib:compileClasspath** | Yes | Yes | No | lib itself, not as a project dependency on itself |
| **:lib:runtimeClasspath** | No | No | Yes | lib's outputs combined by Java plugin at runtime |
| **:app:compileClasspath** | Yes | No | No | Yes |
| **:app:runtimeClasspath** | No | No | Yes | Yes |

The :lib:runtimeClasspath row refers to **external/project dependencies in the configuration** and does not mean Gradle always prints lib's own output classes as a dependency branch to itself. The table merely describes sources and where they are used.

**Do not run dependencies --configuration compileOnly and conclude** that it shows the complete compile classpath. Always choose compileClasspath/runtimeClasspath when investigating the compiler or JVM.

### 6.9. Controlled Breakage Experiments to Prove It Yourself

Try each scenario one by one in a copy of the lab; restore before trying the next.

**Experiment A — change compileOnlyApi to compileOnly in lib:**

~~~groovy
dependencies {
    compileOnly project(':public-hints')
    compileOnly project(':internal-hints')
    runtimeOnly project(':runtime-provider')
}
~~~

- :lib:compileJava still has both annotations and can succeed.
- :app:compileJava **no longer receives PublicHint** from lib's compile variant, because app only declares a dependency on project(':lib').
- Main.java still imports demo.hints.PublicHint and annotates with @PublicHint → the compiler reports a missing package/type.
- Restore compileOnlyApi so app compiles again. This is the clearest proof of compileOnlyApi vs. compileOnly.

**Experiment B — remove the runtimeOnly provider:**

~~~groovy
dependencies {
    compileOnlyApi project(':public-hints')
    compileOnly project(':internal-hints')
}
~~~

- :lib:compileJava and :app:compileJava can still succeed.
- When :app:run calls Facade.display(), Class.forName fails to find RuntimeBanner.
- The result is a Java exception caused by ClassNotFoundException; **this is a missing runtime dependency**, not a compile error.
- Restore runtimeOnly project(':runtime-provider') so the program prints status=active.

**Experiment C — change runtimeOnly to compileOnly:**

~~~groovy
dependencies {
    compileOnlyApi project(':public-hints')
    compileOnly project(':internal-hints')
    compileOnly project(':runtime-provider')
}
~~~

- :lib compileClasspath gains RuntimeBanner, even though the code does not need this type at compile time.
- :app runtimeClasspath now **lacks the runtime provider**, so the program fails during reflection.
- Changing only the configuration name without considering classpath needs can leave a build compiling while breaking runtime.

**Experiment D — change runtimeOnly to implementation:**

~~~groovy
dependencies {
    compileOnlyApi project(':public-hints')
    compileOnly project(':internal-hints')
    implementation project(':runtime-provider')
}
~~~

- The library's compileClasspath now contains runtime-provider even though the code only loads it via reflection.
- :app runtimeClasspath still receives runtime-provider through lib's implementation.
- The program can continue to run, but lib's compile classpath is **wider than necessary**. Using runtimeOnly expresses intent more accurately.

### 6.10. What If the Project Uses External Modules?

All three configurations do not require project dependencies. Once a repository is declared, you can use module notation:

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    compileOnly 'com.example:compile-hints:1.0'
    runtimeOnly 'com.example:runtime-provider:1.0'
}
~~~

This is only a **syntax** example; the com.example coordinates are not guaranteed to exist. For the library:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    compileOnlyApi project(':public-hints')
}
~~~

That form works in the lab because the subproject is included. Compile vs. runtime mechanics are determined by the **configuration**, not whether the dependency is an external module or a project.

## 7. Scenarios for Choosing a Configuration by Need

### 7.1. Internal Compile-Time Annotation Library

If lib uses an annotation solely for linter/compiler analysis in private implementation and consumers do not need to know about it:

~~~groovy
dependencies {
    compileOnly project(':internal-hints')
}
~~~

Needed at compile time, not at runtime, not exported → compileOnly.

### 7.2. Annotation in a Java Library's Compile-Time API

If a library exposes a compiler-only annotation and consumers must see that annotation when compiling against the library:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    compileOnlyApi project(':public-hints')
}
~~~

Needed for library compile + consumer compile, not needed at runtime → compileOnlyApi. Use only when the type genuinely is not needed at runtime.

### 7.3. JDBC Driver / Logging Binding Discovered Only at Runtime

Conceptual example:

~~~groovy
dependencies {
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.13'
}
~~~

If source uses the SLF4J API directly, it must also have slf4j-api on the compile classpath via an appropriate dependency. The runtime binding is only the implementation discovered at runtime.

### 7.4. API Provided by the Runtime Environment

If compiling against a container-provided Servlet API, compileOnly can be appropriate. However, if a Java library's public API exposes servlet types and consumers must compile against them, compileOnlyApi may be needed so consumers see those types. You must **confirm that the container actually supplies the right binary version at runtime**, especially if the library is used outside a container.

### 7.5. A Library Needs a Dependency at Both Compile Time and Runtime

If code calls classes directly at compile time and still needs those classes at execution time, implementation or api is the right choice depending on whether types appear in the public API. Do not manually split every library into a compileOnly + runtimeOnly pair; doing so risks version inconsistencies and creates unnecessary metadata relationships.

### 7.6. An Application Project That Wants to Use compileOnlyApi

If an app is built only as an executable and publishes no API for Java consumers, compileOnlyApi normally **has no meaningful role**. When an app is actually also a library that other modules compile against, design a separate library module with java-library and place API dependencies in the right module instead of forcing compileOnlyApi onto every app plugin.

## 8. Test Source Sets and Test Fixtures: Configurations with Different Names

### 8.1. Main vs. Test

Configurations for **main** are not synonymous with configurations for **test**:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    compileOnly 'com.example:main-hint:1.0'
    runtimeOnly 'com.example:runtime-provider:1.0'

    testCompileOnly 'com.example:test-hint:1.0'
    testRuntimeOnly 'com.example:test-runtime-provider:1.0'
}
~~~

The coordinates in this snippet illustrate syntax and are not verified to exist. If test code directly imports an annotation type, configure it in testCompileOnly or testImplementation as needed. If tests need a runtime provider, declare testRuntimeOnly when appropriate.

**Do not assume** the test source set always sees every compileOnly dependency of main as part of the public API. Inspect the actual testCompileClasspath/testRuntimeClasspath. Test fixtures also have independent classpaths/variants and can be published to other consumers.

### 8.2. The java-test-fixtures Plugin

Example:

~~~groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}

dependencies {
    testFixturesCompileOnlyApi project(':fixture-public-hints')
    testFixturesCompileOnly project(':fixture-internal-hints')
    testFixturesRuntimeOnly project(':fixture-runtime-provider')
}
~~~

The project paths in this snippet are **hypothetical**, not part of the runnable lab.

- **testFixturesCompileOnlyApi** provides compile-only types for test fixtures and consumers compiling against fixtures.
- **testFixturesCompileOnly** serves only to compile the fixtures implementation.
- **testFixturesRuntimeOnly** adds dependencies needed when executing fixtures.
- Consumers receive test fixtures via notation like testImplementation(testFixtures(project(':lib'))) under the Java Test Fixtures plugin; Gradle then selects the fixtures variant rather than the default main API variant.

### 8.3. Java Gradle Plugin Development Plugin

When authoring a Gradle plugin with java-gradle-plugin, Gradle automatically applies java-library and typically adds gradleApi() to compileOnlyApi. This means the plugin implementation must compile against the Gradle API, and plugin consumers get the corresponding API context; the Gradle runtime supplies the Gradle API. **Do not randomly delete or alter that configuration** just because you see a "compileOnlyApi" dependency not being packaged into the JAR.

## 9. Relationship to the Java Module System (JPMS)

In Java 9+, module-info.java uses directives expressing compile and runtime dependencies. Gradle's Java Library documentation points out the conceptual mapping:

| Java Module Directive | Gradle Configuration |
|---|---|
| requires some.module | implementation |
| requires transitive some.module | api |
| requires static some.module | compileOnly |
| requires static transitive some.module | compileOnlyApi |

An **illustrative JPMS** example, not part of the classpath lab structure in section 6:

~~~java
module com.example.library {
    requires static transitive com.example.annotations;
}
~~~

The module must genuinely have a valid module name and a corresponding Gradle dependency configuration. Do not just write module-info.java and forget the dependency in build.gradle; Gradle does not currently keep the two places synchronized automatically.

**Caution:** JPMS has its own module resolution and class-loading rules. Gradle configuration determines the classpath/module path according to its model; whether a type can be loaded by the JVM at runtime still depends on Java bytecode, module descriptors, and actual code.

## 10. Inspecting and Diagnosing in the Right Place

### 10.1. Frequently Used Commands

~~~bash
./gradlew :lib:dependencies --configuration compileClasspath
./gradlew :lib:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:compileJava --info
./gradlew :app:run --stacktrace
~~~

- Use **dependencies** to inspect the resolved dependency graph of a configuration.
- Use **--info** when you need to see how Gradle selects tasks, caches, and classpaths.
- Use **--stacktrace** to inspect build error causes; for application errors, read the JVM exception and root cause such as ClassNotFoundException.
- When an external module appears with multiple versions, run dependencyInsight on the right **resolvable configuration**.
- For project dependencies, run ./gradlew projects to see which names/paths are included by settings.gradle.

### 10.2. Compile Success Does Not Prove Runtime Success

A custom Java main may compile when every type needed by the compiler is present, yet fail at runtime because a library was placed only in compileOnly. Gradle does not automatically "promote" compileOnly to runtime to fix the error.

Conversely, runtimeOnly may suffice for ServiceLoader or reflection, but it will not allow a source file directly importing an implementation class to compile.

For compileOnlyApi, inspect **consumer compileClasspath**: if it lacks a public annotation or API type, the issue lies in the plugin, the library API variant, or the dependency declaration, not in runtimeOnly.

### 10.3. Runtime Provided Outside Gradle

A container, application server, or custom launcher may provide classes that Gradle's runtimeClasspath does not list. That is an environment configuration, not a guarantee of compileOnlyApi. Document the runtime contract and verify on the real target environment, avoiding "works on my machine" surprises from stray JARs on the classpath.

## 11. Common Errors and How to Fix Them

### Error 1 — Could not find method compileOnlyApi() ...

**Most likely:** The project only uses the java or application plugin without applying java-library, or another plugin does not define that configuration.

**Fix:** Verify which plugin is applied to that specific project. If it is a public library, apply java-library to use compileOnlyApi. If it is only an application, check whether compileOnly meets the need. Do not manually create a configuration with the same name expecting java-library semantics to appear automatically.

### Error 2 — ClassNotFoundException After Using compileOnly

**Cause:** The class is actually needed at runtime, yet you only provided it at compile time.

**Fix:** If the app owns the implementation, switch to implementation or api according to the public API. If an external environment is responsible for supplying the class, check the container/launcher and binary version; if only a runtime provider is needed, configure runtimeOnly appropriately.

### Error 3 — Java Compiler Does Not See Implementation from runtimeOnly

**Cause:** runtimeOnly is not on compileClasspath.

**Fix:** Move directly used types onto the compile classpath via implementation or api depending on the contract. If reflection or ServiceLoader is intended, source should reference only the appropriate API/contract at compile time while keeping the implementation in runtimeOnly.

### Error 4 — Consumer Cannot Import an Annotation Used by the Library

**Cause:** The library declared the annotation in compileOnly rather than compileOnlyApi, even though the annotation is part of the compile-time API needed by consumers.

**Fix:** If the library genuinely exposes the annotation or compile-time type, use java-library + compileOnlyApi. If the consumer merely chooses to use the annotation on its own unrelated to the library's contract, declare the dependency directly in the consumer.

### Error 5 — Using compileOnlyApi When Runtime Needs the Type

**Cause:** A class, interface, or annotation is inspected via reflection at runtime or requires binary linkage, yet was provided only at compile time.

**Fix:** Re-evaluate the runtime contract: if the class is needed at runtime, use api or a properly managed runtime dependency/provider. Annotations with RetentionPolicy.RUNTIME often require the annotation type at runtime when reflection or a framework processes them.

### Error 6 — Annotation Processor Does Not Run

**Cause:** Added the dependency to compileOnly but forgot annotationProcessor, or the plugin does not pick up the processor.

**Fix:** Read the processor library's documentation and declare annotationProcessor and compileOnly/test equivalents in the right scopes. The lab uses a SOURCE marker **without a processor**, so annotationProcessor is not needed.

### Error 7 — Tests Fail Even Though Main Compiles Successfully

**Cause:** The test source set has its own classpaths. A compileOnly dependency in main is not automatically present in test compile or runtime; or a provider needed for tests was not added to testRuntimeOnly.

**Fix:** Inspect testCompileClasspath/testRuntimeClasspath and declare testCompileOnly/testImplementation/testRuntimeOnly/annotationProcessor appropriately instead of blindly changing every main dependency to implementation.

### Error 8 — Published Library Behaves Differently for Maven Consumers

**Cause:** Maven POM cannot express Gradle variants as fully as Gradle Module Metadata.

**Fix:** Inspect published metadata (including Gradle Module Metadata when available), the generated Maven scopes, and test building a real consumer. Relying only on the library's build.gradle is insufficient to conclude Maven consumers receive compileOnlyApi identically.

### Error 9 — Configuration Names Change When Switching Plugins

**Cause:** java, java-library, java-test-fixtures, Android, and Kotlin Multiplatform define different source sets and variants.

**Fix:** Check the documentation, plugin-created configurations, and resolved classpaths. Do not treat compileOnlyApi as a name every plugin must support.

### Error 10 — Using api Instead of compileOnlyApi to Fix Compile Errors

**Cause:** api also exposes the dependency at runtime, potentially enlarging the classpath and introducing unnecessary libraries at runtime.

**Fix:** If the type is needed at both compile time and runtime, use api. If needed only for library and consumer compilation, use compileOnlyApi. If needed only for compiling the current module, use compileOnly.

### Error 11 — Assuming the JAR Already Bundles runtimeOnly Dependencies

**Cause:** The Java plugin's default jar task packages the module's classes and resources; it does not build a fat JAR containing every runtimeOnly dependency.

**Fix:** Use an application distribution, launcher/classpath, or an appropriate packaging plugin. Having a dependency on the run task's runtimeClasspath does not guarantee a standalone distributed JAR includes that library.

### Error 12 — Confusing Dependency Type with Configuration

**Cause:** Believing compileOnly is only for external Maven modules or runtimeOnly is only for local JARs.

**Fix:** All three configurations can declare external modules, project dependencies, or file dependencies per plugin API. Choose the **source** and then choose the **scope** based on compile/runtime needs; the two axes are independent.

## 12. Checklist Before Merging Dependency Changes

1. Is the current module a **Java application or a Java library**? Does the plugin create compileOnlyApi?
2. Is the dependency's type genuinely used by the **current module's** compiler?
3. Do consumer modules need that type to compile against the public API?
4. Does the JVM need that class or annotation to exist at runtime?
5. If the dependency is provided by the runtime environment, which environment provides it, which version, and where is it tested?
6. Is a Java annotation processor used that requires its own configuration?
7. Does any code directly import a class declared only as runtimeOnly?
8. Have compileClasspath and runtimeClasspath been inspected on the right project?
9. For libraries, do apiElements and runtimeElements carry the right dependencies for consumers?
10. For test fixtures, was testFixturesCompileOnlyApi used instead of confusing it with main's compileOnlyApi?
11. For published libraries, has Gradle/Maven metadata been verified with an independent consumer?
12. Has an internal dependency accidentally been exposed onto the consumer's API compile classpath?
13. Are the right Gradle Wrapper/JDK in place and are all project modules included in settings.gradle?
14. Is the build reproducible in a clean CI environment without relying on personal machine classpaths or manual JARs?

## 13. Self-Check Exercises

**Exercise 1.** A SOURCE annotation is used by a library only on a private method. Choose compileOnly, runtimeOnly, or compileOnlyApi?

**Exercise 2.** A SOURCE annotation is part of the library's public contract; consumers must see the annotation type to compile code using the API. What should you choose and which plugin is required?

**Exercise 3.** A logging provider is loaded only by a framework via ServiceLoader at runtime. Source code compiles against a separate logging API. Which configuration should the provider use?

**Exercise 4.** In java-library, lib has compileOnly project(':hints'). App depends on project(':lib') and directly imports :hints. Is app guaranteed to compile? How do you fix it if this is a public compile-time API?

**Exercise 5.** If a library uses compileOnlyApi project(':annotations') yet the annotation is read by a framework via reflection at runtime, is the runtime guaranteed to find the type?

**Exercise 6.** Why does a Java application using a runtimeOnly driver still compile successfully when source only uses java.sql.DriverManager?

**Exercise 7.** In the lab, change lib's runtimeOnly project(':runtime-provider') to compileOnly project(':runtime-provider'). Why does app still compile while run fails?

**Exercise 8.** If lib has implementation project(':internal') and app has implementation project(':lib'), why shouldn't app compilation rely on classes in :internal under the java-library model?

**Exercise 9.** Which configuration created by the java-test-fixtures plugin corresponds to compileOnlyApi for the fixtures' API?

**Exercise 10.** Should you use compileOnlyApi in an app solely because the app uses an internal compile-time annotation? Why or why not?

**Exercise 11.** A library needs Lombok so the compiler generates getters. Is compileOnly alone sufficient? What other configuration should be checked?

**Exercise 12.** Why is running ./gradlew dependencies --configuration runtimeClasspath insufficient to diagnose an error in app:compileJava?

**Exercise 13.** Which configuration in the Java Library Plugin corresponds to JPMS requires static transitive?

**Exercise 14.** A compile-time public API dependency is modeled only through Gradle Module Metadata. Should you assume a Maven POM-only consumer receives the exact same variants?

### Suggested Answers

1. **compileOnly**; the current module needs it at compile time, while consumers and runtime do not.
2. **compileOnlyApi**, with **java-library** or a plugin creating that configuration and its variants.
3. **runtimeOnly** for the provider; the API imported directly by source needs an appropriate compile dependency.
4. **No**. compileOnly does not expose to consumers; use compileOnlyApi if it is the library's compile-time contract, or have app declare the dependency directly if app uses the annotation independently.
5. **No**. compileOnlyApi does not supply runtime; if the framework needs the type, an appropriate runtime contract/dependency must exist.
6. java.sql is part of the JDK API, and the driver implementation can be discovered/loaded at runtime; there is no need to import the driver directly at compile time.
7. The class loaded by lib via Class.forName is present only via runtimeOnly; compileOnly is not carried into app's runtime.
8. implementation is treated as internal and is not exposed on the consumer compile classpath like api; app should declare dependencies it uses directly.
9. **testFixturesCompileOnlyApi**.
10. Usually **no**; compileOnly is sufficient for an app's internal annotations, as it is not an API compiled against by other modules.
11. Usually **insufficient**; the processor must be on **annotationProcessor** per the library's documentation, while the annotation type goes on compileOnly if appropriate.
12. A compile error requires inspecting **compileClasspath**, not just runtimeClasspath. The two scopes can hold different sets of dependencies.
13. **compileOnlyApi**.
14. **No**. Test published metadata and real consumer behavior, especially since POMs do not share the same variant model as Gradle Module Metadata.

## Official References

- [Gradle User Manual — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): api, implementation, compileOnly, runtimeOnly, compileOnlyApi, outgoing variants, and JPMS.
- [Gradle User Manual — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, compile/runtime/test configurations.
- [Gradle User Manual — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): declarable, resolvable, consumable roles and configuration semantics.
- [Gradle User Manual — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): configurations created by Java/Java Library plugins.
- [Gradle User Manual — Java Test Fixtures Plugin](https://docs.gradle.org/current/userguide/java_test_fixtures_plugin.html): testFixturesCompileOnly, testFixturesCompileOnlyApi, and testFixturesRuntimeOnly.
- [Gradle User Manual — Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): plugin automatically applying java-library and using compileOnlyApi for the Gradle API.
- [Gradle User Manual — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependencies, dependencyInsight, and resolved graphs.
- [Gradle User Manual — Java Module System](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_modular): mapping requires static / requires static transitive.

**Takeaway:** **compileOnly** places a dependency on the current module's compile classpath without supplying it to runtime or consumer compilation; **runtimeOnly** places a dependency on the module's and consumer's runtime classpaths via the appropriate variant; **compileOnlyApi** is compile-only **exposed to consumer compilation** by the Java Library Plugin model, yet **omitted from runtime**. Choosing correctly requires identifying the plugin, who compiles, who runs, and whether a public API type is involved.

# Component Metadata Rules to Fix Missing or Incorrect Metadata in Gradle

## Lesson Objectives

When using an external dependency, Gradle does not only download a JAR file. Gradle also reads **metadata** to learn what the module is, which modules it depends on, which **variants** it provides, and what attributes or **capabilities** it has. If a library was published with missing or incorrect POM/Ivy/Gradle Module Metadata, the graph may omit a library needed at runtime, pull in unnecessary libraries, select a variant for the wrong JDK, or allow two implementations to conflict.

**Component metadata rules** are a mechanism to fix or supplement information for **modules retrieved from a repository**, before Gradle uses that information to resolve dependencies. This mechanism lets you work around inaccurate publications **within the scope of the consuming build**, without editing POM files on Maven Central or replacing published JARs.

After this lesson, you will be able to:

1. Identify which issues originate from **incorrect/missing metadata** and which do not.
2. Understand when and where **ComponentMetadataRule**, **ComponentMetadataContext**, and **ComponentMetadataDetails** apply.
3. Distinguish **components.withModule(group:name, rule)** from **components.all(rule)** and the two styles of writing rules: **inline** vs. **separate class**.
4. Fix missing, redundant, or incorrectly versioned transitive dependencies using **withDependencies**, **add**, **removeAll**, and **version**.
5. Target rules to the right **variant** via **withVariant(name)** or **allVariants**, avoiding corrupting API/runtime classpaths.
6. Understand advanced features: **withCapabilities**, **withDependencyConstraints**, **attributes**, **addVariant**, **withFiles**, **belongsTo**, and **status/statusScheme**.
7. Build a **Java 17 + local Maven repository** example demonstrating a runtime error when a POM omits a dependency and how a rule fixes it.
8. Evaluate **correctness, isolation, cacheability**, testability, and how to share rules across multiple modules.
9. Know when to fix upstream publications or use **dependency constraints**, **dependency substitution**, or **artifact transforms** instead of metadata rules.

This lesson primarily uses **Groovy DSL (build.gradle)**, with **Kotlin DSL** comparisons. Coordinates like **demo:** and **org.example:** are illustrative data, not libraries to download from the Internet.

## 1. What Is Component Metadata?

A Maven dependency looks like:

~~~text
group:name:version
demo:legacy-client:1.0
~~~

Information Gradle may need during resolution includes:

| Component Part | Example | Impact |
| --- | --- | --- |
| Component identity | **demo:legacy-client:1.0** | Identifies the module in question |
| Dependency edges | **demo:helper:1.0** | Pulls transitive dependencies into the graph |
| Variants | **compile**, **runtime**, **apiElements**, **runtimeElements** | Selects suitable artifacts/dependencies for the consumer |
| Attributes | **org.gradle.usage**, **org.gradle.jvm.version** | Selects variants by API/runtime needs and JDK |
| Capabilities | **demo:logging-implementation** | Detects when two modules provide the same functionality |
| Dependency constraints | Version range/strict constraint | Restricts versions of other modules |
| Artifacts | **legacy-client-1.0.jar**, JAR with classifier | Identifies which files belong to the selected variant |
| Component status | **integration**, **milestone**, **release** | Participates in status-based selection, especially dynamic/latest selectors |

A Maven POM usually contains **groupId, artifactId, version, dependencies, packaging**. It cannot express variants/capabilities as richly as Gradle Module Metadata. An Ivy descriptor has **configurations** and its own mapping rules. Gradle must translate those formats into a variant-based model before solving the graph.

### 1.1. Three Common Formats

- **Gradle Module Metadata (.module)**: expresses variants, attributes, dependencies, and constraints in detail; usually more complete.
- **Maven POM (.pom)**: describes modules/dependencies under the Maven model; Gradle **derives variants** when reading a POM.
- **Ivy descriptor (ivy.xml)**: supplies configurations and dependencies under Ivy; mapping characteristics differ from Maven POMs.

**Do not guess variant names from task names or JAR filenames.** For a POM-only module, Gradle creates derived variants named **compile** and **runtime** (and related variants); for a module publishing Gradle Module Metadata, names may be **apiElements**, **runtimeElements**, or custom names. A rule must target a variant **that actually exists in the metadata being read**.

### 1.2. Example of Bad Metadata Causing Consequences

Suppose class **demo.LegacyClient** calls **demo.Helper** at runtime. However, the POM of **demo:legacy-client:1.0** fails to declare a dependency on **demo:helper:1.0**.

Graph Gradle sees:

~~~text
:app
└── demo:legacy-client:1.0
~~~

Correct graph the library needs:

~~~text
:app
└── demo:legacy-client:1.0
    └── demo:helper:1.0
~~~

Relying solely on the broken POM, the program may compile yet fail with:

~~~text
java.lang.NoClassDefFoundError: demo/Helper
~~~

A **metadata rule** can add the missing dependency edge to the runtime variant. It **does not** generate **demo.Helper**, recompile the JAR, or edit the original POM in the repository.

## 2. Where ComponentMetadataRule Fits in Resolution

Model:

~~~text
Project requests module (group:name:version)
                |
                v
Gradle looks up repository, fetches metadata
                |
                v
Gradle parses .module / .pom / ivy.xml
                |
                v
Apply matching Component Metadata Rules
                |
                v
Build graph: dependencies, constraints
                |
                v
Select valid version / variant / capability
                |
                v
Download selected artifacts and pass to tasks
~~~

Key points:

- The rule runs **after component metadata is downloaded/read**, but **before that information is used** to resolve dependencies.
- The rule does not directly overwrite the POM/Ivy file on the server. It produces an **adjusted view of metadata** inside the build resolving the module.
- The rule must be registered **before the relevant configuration is resolved**. Registering a rule after the classpath has already been resolved is too late.
- Gradle applies the rule to **component metadata**, unlike a **task action** running during build execution.
- Each configuration has its own graph and variant needs; modifying **runtime** does not automatically modify **compile**.
- Rules do not automatically apply to **every project/build on the machine**. To share them, configure rules in the relevant projects, convention plugins, or settings per supported Gradle version.
- Gradle can **cache rule results** and skip re-invoking the rule on every invocation. Do not rely on rule side effects as a build step.

## 3. Two Ways to Register Rules: Inline and Class

### 3.1. Using an Inline Action for a Quick Experiment

In a project using Gradle Groovy DSL:

~~~groovy
dependencies {
    components {
        withModule('demo:legacy-client') {
            if (id.version == '1.0') {
                withVariant('runtime') {
                    withDependencies {
                        add('demo:helper:1.0')
                    }
                }
            }
        }
    }

    implementation 'demo:legacy-client:1.0'
}
~~~

Observations:

1. **components { ... }** is the block configuring component metadata rules inside **dependencies**.
2. **withModule('demo:legacy-client')** matches group **demo** and name **legacy-client** regardless of version; therefore the code checks **id.version == '1.0'** if only patching the buggy 1.0 release.
3. **withVariant('runtime')** affects the runtime variant derived by Gradle from Maven POM metadata.
4. **withDependencies { add('demo:helper:1.0') }** inserts the missing dependency into that variant's metadata.
5. **implementation 'demo:legacy-client:1.0'** is the project's real dependency declaration; the metadata rule **does not replace** this declaration.

Pros of inline: easy to test, no extra class needed. Cons: hard to manage with many rules, less cache-friendly, and harder to reuse/test. For long-lived workarounds, use a separate rule class with **@CacheableRule**.

### 3.2. ComponentMetadataRule as a Separate Class

~~~groovy
import org.gradle.api.artifacts.CacheableRule
import org.gradle.api.artifacts.ComponentMetadataContext
import org.gradle.api.artifacts.ComponentMetadataRule

@CacheableRule
abstract class FixLegacyClientMetadata implements ComponentMetadataRule {
    void execute(ComponentMetadataContext context) {
        if (context.details.id.version != '1.0') {
            return
        }

        context.details.withVariant('runtime') {
            withDependencies {
                add('demo:helper:1.0')
            }
        }
    }
}
~~~

This is a **Groovy class definition** that can live in **build.gradle** (in a valid position after **plugins** if the script uses the plugins DSL), or be organized in plugin code. **ComponentMetadataRule** requires implementing **execute(ComponentMetadataContext)**. From context, access **details** to adjust metadata.

Register the class:

~~~groovy
dependencies {
    components {
        withModule('demo:legacy-client', FixLegacyClientMetadata)
    }
    implementation 'demo:legacy-client:1.0'
}
~~~

**@CacheableRule** is **org.gradle.api.artifacts.CacheableRule**, not **@CacheableTask**. It tells Gradle the rule is eligible to cache **metadata transformation results**, not to cache outputs of a JavaCompile task.

### 3.3. withModule vs. all

| API | Scope | When to Use |
| --- | --- | --- |
| **withModule('group:name', RuleClass)** | One group/name module, matching versions | Default when you know which publication is broken |
| **withModule('group:name') { ... }** | One module, inline action | Exploration or tiny workarounds |
| **all(RuleClass)** | Many modules evaluated during resolution | Only when a policy is truly universal |
| **all { ... }** | General inline rule | Consider performance and scope carefully |

Usually **withModule** is safer than **all** because broken metadata typically belongs to one module or a narrow version range. If registering a class for all modules, check **context.details.id.group**, **name**, and **version** carefully so you do not alter healthy publications.

## 4. Key APIs in a Metadata Rule

**context.details** is a **ComponentMetadataDetails**. Common entry points:

~~~groovy
void execute(ComponentMetadataContext context) {
    def details = context.details

    def group = details.id.group
    def name = details.id.name
    def version = details.id.version

    details.withVariant('runtime') {
        // Modify information of a specific variant
    }
}
~~~

**id.group/name/version** identifies the component currently being processed. Do not arbitrarily try to mutate group/name/version to “switch” one module to another; to replace a dependency selector, look at **dependency substitution** or edit the declaration.

| API | Effect | Note |
| --- | --- | --- |
| **withVariant(name) { ... }** | Edits a specific variant | Only takes effect if the variant exists |
| **allVariants { ... }** | Edits all existing variants | Can affect compile, runtime, and other variants alike |
| **addVariant(name, base) { ... }** | Creates a variant based on an existing variant/configuration | Must configure appropriate attributes, capabilities, and files |
| **withDependencies { ... }** | Adds/removes/edits dependency edges of a variant | Changes the dependency graph |
| **withDependencyConstraints { ... }** | Adds/removes/edits constraints of a variant | Constraints do not add modules by themselves |
| **withCapabilities { ... }** | Adds/removes capabilities of a variant | Can trigger capability conflicts |
| **attributes { ... }** | Edits variant selection attributes | Use the right attribute types |
| **withFiles { ... }** | Describes artifact files of a variant | Does not create missing files in the repository |
| **belongsTo(...)** | Associates component with a platform, typically a virtual platform | Used for alignment when metadata lacks it |
| **status/statusScheme** | Adjusts version maturity status | Affects latest/status selection |
| **changing** | Adjusts whether module content can change over time | Affects caching policy |

Distinguish a **metadata rule** from **resolutionStrategy.eachDependency**: the former enriches/fixes the description of a downloaded module, whereas the latter intercepts dependency selection from requests. Fixing a broken POM fits a **metadata rule**, while swapping requested modules by build policy fits constraints/substitution/other rules.

## 5. Runnable Lab: POM Missing a Runtime Dependency

Goal: prove in practice that when the **legacy-client:1.0** POM omits **helper:1.0**, the application hits **NoClassDefFoundError**, and the right metadata rule adds helper to **runtimeClasspath**.

This lab uses **Java 17+** and an **on-disk Maven repository**. No dependencies need downloading from Maven Central. You need a valid Gradle Wrapper and JDK 17; downloading distributions/toolchains if your environment is unconfigured remains a separate prerequisite.

### 5.1. Project Tree

~~~text
component-metadata-lab/
├── settings.gradle
├── build.gradle
├── FixtureGenerator.java
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/main/java/demo/App.java
└── lab-repo/                          # generated by FixtureGenerator
    └── demo/
        ├── helper/1.0/
        │   ├── helper-1.0.pom
        │   └── helper-1.0.jar
        └── legacy-client/1.0/
            ├── legacy-client-1.0.pom  # intentionally missing dependency
            └── legacy-client-1.0.jar
~~~

**gradlew** and the **gradle/wrapper** directory must come from a project with the Wrapper set up or be generated by Gradle—do not craft the Wrapper JAR manually.

### 5.2. settings.gradle

~~~groovy
rootProject.name = 'component-metadata-lab'
~~~

### 5.3. Java Program Generating Two Local Maven Artifacts

Create **FixtureGenerator.java** at the root. The program uses the JDK's **JavaCompiler** to compile classes, **JarOutputStream** to package JARs, and **Files.writeString** to write two POMs. The legacy-client POM intentionally omits the **dependencies** section.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class FixtureGenerator {

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Requires JDK 17+, not a JRE");
        }

        Path helperSource = Path.of(
                "lab-work", "helper", "src", "demo", "Helper.java"
        );
        Path clientSource = Path.of(
                "lab-work", "client", "src", "demo", "LegacyClient.java"
        );
        Path helperClasses = Path.of("lab-work", "helper", "classes");
        Path clientClasses = Path.of("lab-work", "client", "classes");

        Files.createDirectories(helperSource.getParent());
        Files.createDirectories(clientSource.getParent());
        Files.createDirectories(helperClasses);
        Files.createDirectories(clientClasses);

        Files.writeString(helperSource, """
                package demo;
                public final class Helper {
                    public static String value() {
                        return "helper ready";
                    }
                }
                """, StandardCharsets.UTF_8);

        Files.writeString(clientSource, """
                package demo;
                public final class LegacyClient {
                    public static String message() {
                        return "Client: " + Helper.value();
                    }
                }
                """, StandardCharsets.UTF_8);

        compile(
                compiler,
                "--release", "17",
                "-d", helperClasses.toString(),
                helperSource.toString()
        );

        compile(
                compiler,
                "--release", "17",
                "-classpath", helperClasses.toString(),
                "-d", clientClasses.toString(),
                clientSource.toString()
        );

        writeModule(
                "helper",
                helperClasses.resolve("demo/Helper.class"),
                "demo/Helper.class"
        );
        writeModule(
                "legacy-client",
                clientClasses.resolve("demo/LegacyClient.class"),
                "demo/LegacyClient.class"
        );

        System.out.println("Created two Maven fixtures.");
    }

    private static void compile(
            JavaCompiler compiler, String... args
    ) throws IOException {
        int code = compiler.run(null, null, null, args);
        if (code != 0) {
            throw new IOException("javac failed with code " + code);
        }
    }

    private static void writeModule(
            String name, Path classFile, String entryName
    ) throws IOException {
        Path module = Path.of("lab-repo", "demo", name, "1.0");
        Files.createDirectories(module);

        String pom = """
                <project xmlns="http://maven.apache.org/POM/4.0.0">
                  <modelVersion>4.0.0</modelVersion>
                  <groupId>demo</groupId>
                  <artifactId>%s</artifactId>
                  <version>1.0</version>
                  <packaging>jar</packaging>
                </project>
                """.formatted(name);
        Files.writeString(
                module.resolve(name + "-1.0.pom"),
                pom,
                StandardCharsets.UTF_8
        );

        try (JarOutputStream jar = new JarOutputStream(
                Files.newOutputStream(
                        module.resolve(name + "-1.0.jar")
                ))) {
            jar.putNextEntry(new JarEntry(entryName));
            Files.copy(classFile, jar);
            jar.closeEntry();
        }
    }
}
~~~

**Verify generator logic:**

- Helper is compiled first so **Helper.class** exists.
- LegacyClient is compiled with helperClasses on its classpath so calling **Helper.value()** is valid.
- The **legacy-client** JAR contains only **LegacyClient.class**, with **no Helper.class** inside.
- The legacy-client POM still has only groupId/artifactId/version/packaging. It **intentionally omits the helper dependency**, which is the exact metadata bug we want to fix.
- Java source uses **text blocks** and **String.formatted(...)**, valid in Java 17.

Run at root:

~~~bash
javac FixtureGenerator.java
java FixtureGenerator
~~~

Stdout on success:

~~~text
Created two Maven fixtures.
~~~

Check **lab-repo/demo/helper/1.0** and **lab-repo/demo/legacy-client/1.0** before running Gradle. Do not edit the POM during the first half of the lesson, since we need to observe the failure when metadata is wrong.

### 5.4. App.java Calls LegacyClient

Create **src/main/java/demo/App.java**:

~~~java
package demo;

public final class App {
    public static void main(String[] args) {
        System.out.println(LegacyClient.message());
    }
}
~~~

App references **LegacyClient** from its direct dependency. **LegacyClient.message()** has a signature returning **String**; only at runtime does the method execute code accessing Helper.

### 5.5. build.gradle Before Fixing Metadata

~~~groovy
plugins {
    id 'application'
}

repositories {
    maven {
        name = 'localFixture'
        url = uri('lab-repo')
    }
}

dependencies {
    implementation 'demo:legacy-client:1.0'
}

application {
    mainClass = 'demo.App'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Gradle knows only about **demo:legacy-client:1.0** because the POM does not state that this module needs **demo:helper:1.0**.

Linux/macOS commands:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat run
~~~

In the dependencies report, the graph will normally list only **legacy-client:1.0** among external modules. At runtime, the expected core error is:

~~~text
Exception in thread "main" java.lang.NoClassDefFoundError: demo/Helper
~~~

Gradle may also report **Execution failed for task ':run'**, an exit code, and a stack trace. Thus the line above is the **core error line**, not a complete transcript across every OS/Gradle version.

**Why did App compile?** App only calls **LegacyClient.message()**, whose signature returns String; compilation does not require **Helper** to be directly on App's compile classpath. Yet when LegacyClient's code executes and loads Helper, the missing helper JAR causes **NoClassDefFoundError**.

### 5.6. build.gradle After Adding ComponentMetadataRule

**Replace all of build.gradle from Section 5.5** with the following content. No JAR or POM inside **lab-repo** needs editing.

~~~groovy
import org.gradle.api.artifacts.CacheableRule
import org.gradle.api.artifacts.ComponentMetadataContext
import org.gradle.api.artifacts.ComponentMetadataRule

plugins {
    id 'application'
}

@CacheableRule
abstract class FixLegacyClientRuntime implements ComponentMetadataRule {
    void execute(ComponentMetadataContext context) {
        if (context.details.id.version != '1.0') {
            return
        }
        context.details.withVariant('runtime') {
            withDependencies {
                add('demo:helper:1.0')
            }
        }
    }
}

repositories {
    maven {
        name = 'localFixture'
        url = uri('lab-repo')
    }
}

dependencies {
    components {
        withModule('demo:legacy-client', FixLegacyClientRuntime)
    }
    implementation 'demo:legacy-client:1.0'
}

application {
    mainClass = 'demo.App'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Meaning of each part:

1. **FixLegacyClientRuntime** is a rule class, not a task, and has no **@TaskAction** method.
2. **execute** only handles version **1.0**; other versions of the same module do not receive a spurious dependency.
3. **withVariant('runtime')** selects the runtime variant derived by Gradle from the Maven POM.
4. **withDependencies { add(...) }** inserts **demo:helper:1.0** into that variant's metadata.
5. **components.withModule('demo:legacy-client', FixLegacyClientRuntime)** registers the rule before runtimeClasspath resolves.
6. **@CacheableRule** allows Gradle to cache rule outputs when isolation/input rules are met.
7. **implementation 'demo:legacy-client:1.0'** remains App's dependency; the rule only patches that module's metadata.

### 5.7. Re-Run and Verify

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency demo:helper
./gradlew run
~~~

PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency demo:helper
.\gradlew.bat run
~~~

Logical graph:

~~~text
runtimeClasspath
\--- demo:legacy-client:1.0
     \--- demo:helper:1.0
~~~

Stdout printed by App:

~~~text
Client: helper ready
~~~

This is the expected result when both fixtures are generated properly by the generator, Gradle reads the local repo cleanly, and no other rules interfere. Gradle's task/status logs may differ, yet **helper appearing on runtimeClasspath** is the primary signal.

### 5.8. Why Patch Only the Runtime Variant?

The bug in the lab is **missing helper at execution time**. App does not call Helper directly, so compileClasspath does not necessarily need it. For modules published via Maven POM, Gradle derives compile/runtime variants. Therefore patching only **runtime** expresses the exact requirement.

If **LegacyClient**'s public API exposed a method:

~~~java
public static Helper createHelper() { ... }
~~~

then App compiling against the **Helper** signature would also need Helper on **compileClasspath**. In that case, inspect the metadata and patch the appropriate variants—potentially using **allVariants** or both **withVariant('compile')** and **withVariant('runtime')** for POM metadata. **Do not automatically add helper to every variant if it is strictly a runtime-only dependency.**

### 5.9. How to Confirm the Rule Fixed Metadata Rather Than “Hiding the Error”

- **POM on disk is unchanged**: legacy-client's POM still has no dependencies.
- **Gradle graph changed**: runtimeClasspath includes helper once the rule is registered.
- **Program runs**: the class is placed properly onto the runtime classpath.
- **Rule has narrow scope**: only module **demo:legacy-client** and version **1.0**.
- **No direct helper dependency added to App**: App depends only on client; thus the lab demonstrates the real value of metadata rules.

## 6. Fixing Missing, Extra, and Wrong-Version Dependencies

### 6.1. Adding an Omitted Dependency

Here is the recipe from the lab:

~~~groovy
context.details.withVariant('runtime') {
    withDependencies {
        add('demo:helper:1.0')
    }
}
~~~

**add('group:name:version')** edits the metadata of a **specific variant**. In real life, verify the helper coordinates and version from upstream release notes, source code, or official publications. Adding the wrong dependency can introduce conflicts or pull untrusted code into the graph.

### 6.2. Removing an Unneeded Dependency from a Broken POM

Suppose module **org.example:parser:1.4** has metadata declaring **org.example:old-xml:1.0** even though that feature was removed. Illustrative rule:

~~~groovy
import org.gradle.api.artifacts.CacheableRule
import org.gradle.api.artifacts.ComponentMetadataContext
import org.gradle.api.artifacts.ComponentMetadataRule

@CacheableRule
abstract class RemoveStaleDependency implements ComponentMetadataRule {
    void execute(ComponentMetadataContext context) {
        if (context.details.id.version != '1.4') return

        context.details.allVariants {
            withDependencies {
                removeAll { dep ->
                    dep.group == 'org.example' &&
                    dep.name == 'old-xml'
                }
            }
        }
    }
}
~~~

Registration:

~~~groovy
dependencies {
    components {
        withModule('org.example:parser', RemoveStaleDependency)
    }
    implementation 'org.example:parser:1.4'
}
~~~

This is a **rule illustration**; coordinates are hypothetical and not a patch for any real artifact.

**removeAll** alters dependency metadata across all variants visited by the rule. Do not remove a dependency just because “the POM looks long” or because a dependency has a CVE without verifying whether the library actually needs it. Verify across compile, runtime, and tests.

### 6.3. Replacing a Dependency with Wrong Coordinates

If a POM actually depends on an old module yet must use a new one, you can remove the wrong edge and add the right one:

~~~groovy
context.details.withVariant('runtime') {
    withDependencies {
        removeAll { it.group == 'org.example' &&
                    it.name == 'old-adapter' }
        add('org.example:new-adapter:2.0')
    }
}
~~~

This is a **snippet inside execute(context)**, not a standalone build.gradle. Only use this after verifying that **new-adapter** is a compatible replacement for **old-adapter**. If the library genuinely embeds class names from old-adapter, swapping modules by guesswork can trigger runtime errors.

### 6.4. Fixing a Wrong Requested Version While Keeping the Edge

The dependency metadata API lets you modify a **version constraint** without removing and re-adding the edge. Example inside **withDependencies**:

~~~groovy
context.details.withVariant('runtime') {
    withDependencies {
        findAll { dep ->
            dep.group == 'org.example' &&
            dep.name == 'support-api'
        }.each { dep ->
            dep.version {
                require('2.1')
            }
            dep.because('Published POM declares an outdated requirement')
        }
    }
}
~~~

**require('2.1')** is a version requirement that can still be upgraded during conflict resolution—**not an absolute pin**. If the publication is truly only compatible with 2.1 and rejects 3.x, consider **strictly(...)** or a version range with compatibility testing, rather than assuming require blocks higher versions.

### 6.5. Adding a Dependency Constraint Instead of a Mandatory Dependency

Inside a variant, you can use **withDependencyConstraints**:

~~~groovy
context.details.withVariant('runtime') {
    withDependencyConstraints {
        add('org.example:transport:2.3')
    }
}
~~~

A dependency constraint **does not pull transport into the graph by itself**. It only helps adjust the version **if transport is already in the graph** via a dependency edge. If the module truly needs the transport JAR to run, add it via **withDependencies**, not just a constraint.

### 6.6. Choosing Between allVariants and withVariant

| Symptom | Where to Target |
| --- | --- |
| Missing JAR only when running the app | **withVariant('runtime')** for POM-derived runtime |
| Public API references a class from a missing dependency | **compile** and **runtime** if source/usage metadata requires it |
| POM pulls a wrong dependency in every context | **allVariants**, once verified |
| Module publishes Gradle Module Metadata | Pick exact **apiElements**, **runtimeElements**, or real variant name |
| Library has custom feature variants | Rule must respect feature-specific dependencies without over-applying |

**allVariants is not a “fix everything” button.** For artifacts with multiple feature variants, adding or removing dependencies globally can inject unwanted dependencies into other features or break the producer's variant model.

## 7. Adding Capabilities to Detect Conflicting Implementations

Another metadata bug: two independent JARs provide the **same functionality**, yet neither declares a shared capability. For instance, two logging adapters could both end up in the graph, causing ambiguity in choosing an implementation.

Gradle supports **capabilities** at the variant level. If two modules share a capability, Gradle detects a **capability conflict** and can require you to pick one implementation.

Rule class example:

~~~groovy
import org.gradle.api.artifacts.CacheableRule
import org.gradle.api.artifacts.ComponentMetadataContext
import org.gradle.api.artifacts.ComponentMetadataRule

@CacheableRule
abstract class AddLoggingCapability implements ComponentMetadataRule {
    void execute(ComponentMetadataContext context) {
        context.details.allVariants {
            withCapabilities {
                addCapability(
                    'org.example',
                    'logging-implementation',
                    context.details.id.version
                )
            }
        }
    }
}
~~~

Register for two **hypothetical** modules:

~~~groovy
dependencies {
    components {
        withModule('org.example:log-backend-a', AddLoggingCapability)
        withModule('org.example:log-backend-b', AddLoggingCapability)
    }
}
~~~

When both appear in the graph and their selected variants both declare capability **org.example:logging-implementation**, Gradle can report a conflict instead of silently keeping two implementations.

**Important:**

- A capability is not a dependency. **addCapability** does not download another library by itself.
- A variant can provide **multiple capabilities**; the rule adds a second capability without removing the default capability by default.
- On conflict, pick the right implementation through dependency design or a valid capability resolution strategy—never assume “the highest version is always best.”
- Only assign a shared capability when two modules are genuine **alternatives**; if both need to coexist, assigning the same capability makes the model wrong.

## 8. Fixing Attributes and Adding Variants When Publication Is Incomplete

### 8.1. Why Attributes Matter

Gradle uses **variant-aware dependency resolution**. A module can provide an API variant, a runtime variant, artifacts for Java 8, Java 17, or different native OS/CPUs. The consumer configuration carries attributes, and Gradle matches them to pick a variant.

If a publication fails to describe **TargetJvmVersion** accurately, Gradle may deem an artifact incompatible or pick the wrong artifact, even for the same module coordinates.

Conceptual example setting an attribute on a POM-derived variant:

~~~groovy
import org.gradle.api.attributes.java.TargetJvmVersion

context.details.withVariant('runtime') {
    attributes {
        attribute(TargetJvmVersion.TARGET_JVM_VERSION_ATTRIBUTE, 17)
    }
}
~~~

This snippet is **only part of the body inside execute(context)**; you need the proper imports in the rule file. It states that this runtime variant targets JVM 17. **Do not arbitrarily set 17** just because the consumer project uses JDK 17: base it on the artifact's actual bytecode/requirements.

### 8.2. addVariant Creates Additional Variants

A library might publish a main JAR and a JAR with classifier **jdk17**, yet a POM cannot express that distinction as separate variants. You can build on an existing variant to model the specialized JAR:

~~~groovy
import org.gradle.api.attributes.java.TargetJvmVersion

context.details.addVariant('jdk17Runtime', 'runtime') {
    attributes {
        attribute(TargetJvmVersion.TARGET_JVM_VERSION_ATTRIBUTE, 17)
    }
    withFiles {
        removeAllFiles()
        addFile('legacy-client-1.0-jdk17.jar')
    }
}
~~~

This is a **non-standalone illustrative snippet**: it requires the module to actually publish **legacy-client-1.0-jdk17.jar** and a proper rule class/registration. For new variants, the API documentation requires **configuring artifact files explicitly**; do not just copy a variant name and expect Gradle to guess the classifier JAR automatically.

If the file is published at a special relative path compared to the POM, **withFiles { addFile(name, uri) }** lets you point to the appropriate path. Verify real paths and versions, because metadata rules **cannot create files that do not exist**.

### 8.3. Limitations of addVariant

- The variant must have **consistent attributes/capabilities/dependencies/files** for what it represents.
- Consumers only pick the right variant if **attribute matching** has enough information.
- With **Gradle Module Metadata**, variant names are the actual published names; with POMs, you usually derive from synthetic base variants.
- With Ivy, the base is an **Ivy configuration**, which does not necessarily carry attributes like a Gradle variant.
- The rule must determine the real Java target and classifier; guessing from JAR filenames can be wrong.
- If a module already publishes a complete `.module` file, only add variants for real bugs so you do not turn the graph into a confusing model.

### 8.4. When Should a POM Create a Feature Variant?

A Maven optional dependency often expresses “extra capability if the consumer chooses it,” yet POMs do not model **feature variants** the way Gradle variant-aware resolution supports. Instead of unconditionally adding an optional dependency to main runtime, you can model a variant with its own **capability** and dependencies so consumers only select it when using that feature.

This is an advanced case. Proceed only when you clearly know:
1. Which artifact actually exists for the feature.
2. Which dependencies the feature requires.
3. Which capability the consumer must request.
4. Whether original variants remain intact.
5. Testing of both consumers that select the feature and consumers that do not.

Do not unconditionally convert every Maven optional dependency into a mandatory one just to “complete the graph.”

## 9. belongsTo for Version Alignment When Metadata Lacks a Platform

A family of modules such as **org.example:core**, **org.example:transport**, and **org.example:codec** may need synchronized versions. If they do not publish a suitable platform/BOM, **ComponentMetadataDetails.belongsTo(...)** lets Gradle recognize a shared **virtual platform**.

**Illustrative rule snippet**:

~~~groovy
@CacheableRule
abstract class ExampleAlignmentRule implements ComponentMetadataRule {
    void execute(ComponentMetadataContext context) {
        def version = context.details.id.version
        context.details.belongsTo("org.example:virtual-platform:${version}")
    }
}
~~~

When applied appropriately to **modules in the same ecosystem**, a virtual platform helps Gradle align versions according to platform resolution semantics.

**Do not assume belongsTo forces every module to exist at every version.** If core has 2.0 while transport only has 1.0, alignment can cause missing-version errors or conflicts. If the publisher provides a real BOM/platform, prefer using it first; virtual alignment rules supplement missing metadata.

## 10. status, statusScheme, and changing: Fixing Component Properties

Not every metadata issue is a missing dependency edge. Components also have a **status** and a **changing** flag.

### 10.1. Status for Dynamic Latest Selectors

Default statuses are ordered by maturity:

~~~text
integration < milestone < release
~~~

If a module was marked **release** while actually being a snapshot/integration build, requests like **latest.release** could pick it erroneously. A rule can adjust it:

~~~groovy
if (context.details.id.version == '2.0-preview') {
    context.details.status = 'integration'
}
~~~

You can use **statusScheme** when a producer uses a custom status progression:

~~~groovy
context.details.statusScheme = [
    'integration', 'milestone', 'release'
]
~~~

This is valid Groovy list syntax. Do not alter statuses of unrelated modules out of habit; metadata policy must match how the library actually publishes versions. If dynamic/latest selection is not used, changing status may not address your symptom.

### 10.2. Changing Module Is Not Dynamic Version

**changing** indicates the same version coordinate can change metadata/artifacts over time. **Dynamic** like **1.+** means Gradle chooses one version from multiple candidate versions. These are two distinct concepts.

A rule can mark a module known to be republished under the same version:

~~~groovy
if (context.details.id.version == '1.0-SNAPSHOT') {
    context.details.changing = true
}
~~~

When doing so, understand **dependency cache TTL**, the chance of repositories serving stale bytes, and non-reproducibility risks. Avoid treating republishing under the same version as a safe production release workflow. Whenever possible, publish new **immutable versions**.

### 10.3. Fixing Metadata Does Not Magically Fix Incompatible Selected Versions

If the graph has conflicting constraints or a module version does not exist, check your **dependency resolution policy**. Metadata rules only clarify or modify metadata of **processed components**; they do not supply missing artifacts or guarantee a newer version is compatible.

## 11. Rules by Source Format: POM, Ivy, Gradle Module Metadata

| Format | Characteristics | What to Watch When Editing |
| --- | --- | --- |
| **Maven POM** | Compile/runtime dependencies and optional carry Maven semantics; Gradle derives variants | For POMs, commonly target **withVariant('compile')**, **withVariant('runtime')** |
| **Ivy** | Configurations defined by publisher; metadata includes branch, status | **withVariant(configName)** targets Ivy configurations; attributes/capabilities on plain Ivy configs have limits |
| **Gradle Module Metadata** | Variants, attributes, capabilities, and constraints may already be complete | Use exact variant names; avoid overly broad edits |

### 11.1. Reading Maven or Ivy Descriptors When Needed

Inside a rule, you can inspect the source descriptor:

~~~groovy
import org.gradle.api.artifacts.maven.PomModuleDescriptor

void execute(ComponentMetadataContext context) {
    def pom = context.getDescriptor(PomModuleDescriptor)
    if (pom != null && pom.packaging == 'war') {
        // Apply adjustments appropriate for WAR metadata here.
    }
}
~~~

**This is an illustrative fragment**, not runnable standalone without a rule class. Check whether the rule is truly processing a Maven POM; **getDescriptor** can return null when metadata does not match the requested format.

Ivy has **IvyModuleDescriptor**, containing fields like branch; do not assume those fields exist on `.module` or POM files. For components with Gradle Module Metadata, prefer working with the source variant metadata directly.

### 11.2. An Artifact Can Have Both a POM and a .module

In a Maven repository, a module can publish both a **POM** and **Gradle Module Metadata**. Gradle uses `.module` when source metadata and repository policy permit. In that case, a rule targeting **variant name 'runtime'** from POM-derived metadata may fail to affect **runtimeElements** from `.module`.

**How to verify:** inspect published metadata files, variant/attribute reports, and resolution logs before calling **withVariant**. If unsure which variants a module uses, do not write rules based on guessed names.

## 12. Isolation, @CacheableRule, and Performance

### 12.1. Why Should Rules Be Cacheable?

A module's metadata may be queried by multiple configurations or builds. If a rule reads environment files, accesses Project, or performs arbitrary I/O, results depend on external state and are hard to cache/reproduce.

**@CacheableRule** lets Gradle cache metadata transformation results provided the rule follows isolation rules and declares valid inputs. This is a property of **component metadata rules**, distinct from task action build caching.

Prefer:

- Rules as **dedicated classes** implementing ComponentMetadataRule.
- Rule inputs coming strictly from **context.details**, valid parameters, and supported Gradle-injected services.
- A **deterministic** execute method: same metadata/parameters → same output.
- No network calls, file writes, or printing messages as an output mechanism.
- Targeting only the necessary modules/versions/variants.
- Using **withModule** instead of **all** unless truly universal.
- Documenting patched versions/GAVs along with rationale and tests.

### 12.2. Parameterizing Rules

A rule class can accept configuration, such as a target JVM version, via an **@Inject constructor** and **params(...)** at registration:

~~~groovy
import javax.inject.Inject
import org.gradle.api.artifacts.CacheableRule
import org.gradle.api.artifacts.ComponentMetadataContext
import org.gradle.api.artifacts.ComponentMetadataRule
import org.gradle.api.attributes.java.TargetJvmVersion

@CacheableRule
abstract class TargetJvmRule implements ComponentMetadataRule {
    final Integer target

    @Inject
    TargetJvmRule(Integer target) {
        this.target = target
    }

    void execute(ComponentMetadataContext context) {
        context.details.withVariant('runtime') {
            attributes {
                attribute(TargetJvmVersion.TARGET_JVM_VERSION_ATTRIBUTE, target)
            }
        }
    }
}
~~~

Registration:

~~~groovy
dependencies {
    components {
        withModule('org.example:legacy-library', TargetJvmRule) {
            params(17)
        }
    }
}
~~~

This is an **example of rule structure and parameters**, meaningful only when the module truly targets JVM 17 and has the matching variant name. Gradle requires parameters to be isolated, Serializable, or Gradle-supported types. Never pass a Project object, open file handle, or arbitrary service into the constructor.

### 12.3. Do Not Read Project Inside execute

**Bad example (do not use):**

~~~groovy
void execute(ComponentMetadataContext context) {
    def selected = project.findProperty('requiredHelperVersion')
    // Project is not a valid free-form input for an isolated rule.
}
~~~

Do not rely on **project** inside a rule as you would in a task configuration closure. If you need behavior to differ across environments, pass **explicitly declared parameters** and preserve cacheability/isolation; if metadata patches do not vary, keeping rules parameterless is more reproducible.

### 12.4. Rules Can Be Cached—Do Not Rely on Call Counts

Debugging with **println** inside execute can trick you into thinking the rule “did not run” when subsequent runs emit no log. Gradle may reuse cached rule outputs. Evaluate the **final graph** via dependencies/dependencyInsight and integration tests rather than treating execution count as the only proof.

## 13. Scope in Multi-Project Builds

### 13.1. Registering in the Consuming Project

When you write:

~~~groovy
dependencies {
    components {
        withModule('demo:legacy-client', FixLegacyClientRuntime)
    }
}
~~~

the rule takes effect within the **dependency management scope of the project where it was registered**. In multi-project builds, another subproject does not automatically inherit this rule without a shared convention or central registration.

### 13.2. Sharing via a Convention Plugin

When multiple subprojects consume the same legacy dependency:

1. Place the rule class in **build-logic** or **buildSrc** under a clear package.
2. Put registration inside a **convention plugin**.
3. Apply that plugin to only the subprojects that need it.
4. Write functional tests ensuring the rule works across both compile and runtime configurations.

Benefits: one patch reviewed, tested, and maintained centrally without copy-pasting closures across many **build.gradle** files.

### 13.3. Rules in settings.gradle

Modern Gradle supports registering component metadata rules in **settings.gradle(.kts)** to apply build-wide, though **centralized component metadata rules** in settings are marked **incubating** in Gradle documentation. When using them, verify your Wrapper version and project policies. Do not confuse this with **dependencyResolutionManagement.repositories**, which is a separate mechanism for centralizing repository lists.

**Do not edit settings files or subprojects outside this lesson's assignment** just to test an example; the notes above describe architecture for once you understand rules.

## 14. What Can and Cannot a Metadata Rule Fix?

| Situation | Is a Metadata Rule Suitable? | Reason |
| --- | --- | --- |
| POM omitted a real runtime dependency | **Yes** | Adds the edge to the runtime variant |
| POM declared an unnecessary dependency | **Yes, after verification** | Removes edge via removeAll |
| Transitive dependency version declared wrong | **Yes, carefully** | Adjusts version constraint in metadata |
| POM lacks capability between two implementations | **Yes** | Adds capability so Gradle detects conflicts |
| Classifier JAR exists without variant metadata | **Yes, advanced** | addVariant + attributes + withFiles |
| Multiple modules need version alignment | **Yes, situationally** | belongsTo with a virtual platform |
| Module/version does not exist at all in repositories | **No** | Rules need component metadata to execute |
| JAR file is corrupt or lacks an actual class | **No** | Rules do not rewrite JAR bytes |
| Repository unreachable / wrong credentials | **No** | Transport/auth failure happens before rules |
| Want to swap **old:lib** for **new:lib** project-wide | **Usually no** | Use dependency substitution or declarations |
| Want to force a version for a consuming graph | **Usually use constraints/platform/rich versions first** | Consumer version policy is not necessarily a publication bug |
| Want to transform JAR bytes | **No** | Use artifact transforms or fix the producer |
| Want the module to publish correct metadata for all consumers | **Fix upstream** | Rules only apply inside builds that declare/receive them |

**A module with metadata but missing its artifact** cannot be “rescued” with withDependencies: Gradle still must download the real artifact from the right repository. Likewise, if a module's POM cannot be downloaded, a rule cannot synthesize metadata out of nothing.

## 15. When to Prefer Other Approaches

### 15.1. Fixing Upstream Publication Is the Long-Term Solution

If you own the library:

1. Fix dependency declarations in the source project.
2. Publish proper POM/Gradle Module Metadata, including variants/capabilities if applicable.
3. Publish a **new immutable version** rather than replacing JARs/POMs under an already released GAV.
4. Test consumers against the new publication.
5. Remove the metadata workaround once all consumers move to the fixed version.

Rules are a **bridge** for already mispublished metadata or unpatched third-party libraries; they should never be an excuse to leave producers broken.

### 15.2. Dependency Constraints for Consumer Version Policy

If the POM is completely accurate, yet the app must avoid a buggy version and select a patched one:

~~~groovy
dependencies {
    constraints {
        implementation('org.example:json-core') {
            version {
                strictly('[2.1, 3.0[')
            }
            because('Application supports this API range')
        }
    }
}
~~~

This is **consumer policy**, not evidence that json-core's POM is wrong. Constraints fit better than metadata rules when the issue is simply which versions the app permits.

### 15.3. Dependency Substitution to Replace Modules

When switching from one module to another or replacing a binary with a project dependency:

~~~groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('org.example:legacy-api') using module('org.example:new-api:2.0')
    }
}
~~~

This is a **substitution policy example** needing compatibility testing, not a POM-fixing rule. Substitution replaces the **dependency selector**; metadata rules adjust **metadata of the selected component**.

### 15.4. Artifact Transforms for Bytes, Not Dependency Graphs

If you need to **unpack, instrument, convert, or transform artifacts** by attributes, check **artifact transforms**. Component metadata rules describe which files/variants exist; they do not open JARs, modify class files, or write new JARs.

### 15.5. Excluding Transitive Dependencies Also Differs from Metadata Rules

A consumer can use:

~~~groovy
dependencies {
    implementation('org.example:client:1.0') {
        exclude group: 'org.example', module: 'obsolete-logging'
    }
}
~~~

**exclude** operates on the specific dependency edge declared by the consumer; it does not fix the library's metadata graph-wide. If the dependency arrives via another branch, it can stay in the graph. If **client**'s POM genuinely published an extraneous dependency, a metadata rule can be cleaner because it fixes metadata at the source component.

## 16. Testing Rules Case by Case and Debugging Commands

### 16.1. Before Adding a Rule: Gather Evidence

Run in the right project/configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
    --configuration runtimeClasspath \
    --dependency legacy-client
~~~

PowerShell on one line:

~~~powershell
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency legacy-client
~~~

**dependencies** shows the graph, while **dependencyInsight** focuses on a single module and version/variant selection reasons given available metadata. No command inspects bytecode inside JARs to guess which dependencies were forgotten.

### 16.2. Inspect compileClasspath and runtimeClasspath Separately

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

In our lab patching only the runtime variant:

- **compileClasspath** may contain only **legacy-client**.
- **runtimeClasspath** contains **legacy-client** together with **helper**.
- **run** succeeds because the runtime classpath has all required classes.

If you patch the compile variant when the bug is only at runtime, nothing changes in the execution environment. Conversely, if the API needs helper at compile time, patching only runtime is insufficient.

### 16.3. Use --info/--debug Deliberately

~~~bash
./gradlew run --info
~~~

To inspect resolution even deeper:

~~~bash
./gradlew run --debug
~~~

Logs can contain repository paths, internal URLs, and configuration info. Do not share raw logs if they expose secrets/credentials. **--debug** produces massive output and is not a correctness substitute for graph/functional tests.

### 16.4. Caching and --refresh-dependencies

~~~bash
./gradlew dependencies --configuration runtimeClasspath --refresh-dependencies
~~~

This flag asks Gradle to recheck dependency metadata/artifacts against repositories; it **does not always re-download every JAR**. When a rule class changes, Gradle can update cached results based on implementation/inputs. In the local lab, updating the build script and re-resolving is usually enough; avoid wiping **~/.gradle/caches** indiscriminately.

When a rule is cached, **not seeing println inside execute** is not proof the rule is inactive. Verify via **runtimeClasspath** and final stdout.

### 16.5. Automated Testing Checklist

A reliable functional test for a metadata rule should:

1. Create a fixture repository with an authentically broken POM.
2. Keep helper and client sources/binaries separate.
3. Run resolution before the rule, confirming helper is **absent**.
4. Run the app before the rule, confirming **NoClassDefFoundError**.
5. Enable the rule, confirming the graph includes helper at the right version.
6. Run the app after the rule, confirming **Client: helper ready**.
7. Test that version **1.1** is untouched if the rule only targets 1.0.
8. Run with an isolated cache if verifying cache impact or rule registration.
9. Verify configuration cache/parallel execution per environment requirements if the rule lives in larger build logic.
10. Verify the rule makes no network calls and edits no source files.

Gradle **TestKit** can execute these functional tests when packaging rules in a dedicated plugin. For this lesson, the Wrapper commands and provided Java fixture are sufficient to observe the mechanism.

## 17. Troubleshooting: Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **NoClassDefFoundError** on run | Metadata fails to pull runtime dependency | Check POM/variant/runtimeClasspath; add the right edge once verified |
| Rule appears to have no effect | Registered in wrong project/configuration, wrong group:name, wrong variant name | Check **withModule**, version guard, metadata format, and graph |
| **withVariant('runtime')** does not affect module | Module uses `.module` with **runtimeElements** | Identify real variant name and align rule to publication |
| Compiles successfully yet runtime still fails | Patched only compile variant, not runtime | Patch the exact variant needing the dependency |
| Build gets odd dependencies after allVariants | Rule scope too broad | Use withVariant or restrict group/version |
| **No matching variant** | Wrong attributes or misconfigured feature variant | Inspect attributes, capabilities, files, and consumer requirements |
| **Two modules provide same capability** | Rule added shared capability and both implementations appear | Select one implementation or adjust metadata |
| **Cannot find module** | Repository lacks module/metadata | Fix repository/coordinates; rules do not create modules |
| Missing artifact after addVariant | Classifier file unpublished, wrong path in withFiles | Inspect archive publication and relative paths |
| Version unchanged despite rule adding constraint | Constraints do not add dependencies, or stronger version request wins | Use dependencyInsight and understand rich versions |
| Rule works only in root project | Subprojects did not register the same rule | Move into a convention plugin or suitable central registration |
| Rule runs slowly every time | Inline/non-cacheable or logic has side effects | Separate isolated class + @CacheableRule, avoid I/O |
| **@CacheableRule** still has caching issues | Non-serializable params or captured Project state | Use valid params and proper service injection |
| App still fails after helper is added | Wrong helper version or class genuinely absent from artifact | Inspect JAR/bytecode/compatibility; rules do not edit bytes |
| Versions differ between dev and CI | Different repositories/caches/metadata formats/Gradle versions | Keep Wrapper and policies consistent; test with clean cache |
| Rule removing dependency breaks another plugin | Metadata was actually valid for a feature variant | Restore dependency and scope rule to exact variant/version |
| Newer build still runs old bug workaround | Upstream fixed it in a new release, rule applies to all versions | Add a version guard and a rule removal plan |

## 18. Self-Check Exercises and Answers

### Exercise 1 — Should You Use a Metadata Rule?

The application selects **org.example:net-client:2.0**, its POM forgot **org.example:net-core:2.0**, and a class in net-client calls net-core at runtime.

**Answer:** you can use a metadata rule to add **net-core** to net-client's runtime variant after verifying the real dependency and exact version. Prioritize fixing the POM upstream if you have access.

### Exercise 2 — Missing Artifact vs. Missing Dependency

The repository has **legacy-client-1.0.pom**, yet **legacy-client-1.0.jar** does not exist. Can **withDependencies { add(...) }** create the missing JAR?

**Answer:** no. Rules do not create artifacts. Fix the publication or repository routing so the real artifact is served.

### Exercise 3 — Compile or Runtime?

A library's public API never mentions Helper, yet internal code calls Helper at runtime.

**Answer:** for a Maven POM mapped to Gradle variants, **runtime** is the right place to add Helper for runtime consumption. If the public API uses the Helper type, the compile variant may also need the dependency.

### Exercise 4 — Is allVariants Always Right?

A module has **apiElements**, **runtimeElements**, **nativeWindows**, and **nativeLinux**. You want to add a support library only for Linux runtime.

**Answer:** do not use **allVariants** unconditionally. Find the exact runtime/Linux variant, adjust its dependencies and attributes, and test a consumer on the matching OS.

### Exercise 5 — Constraint or Dependency?

A published module is missing a mandatory runtime JAR; you add **withDependencyConstraints { add('g:h:1.0') }**.

**Answer:** a constraint **does not add g:h** to the graph by itself. Add the dependency inside **withDependencies**, not just a constraint.

### Exercise 6 — Inline or Cacheable Class?

A workaround appears across 30 subprojects and runs on CI daily.

**Answer:** write a **ComponentMetadataRule class annotated with @CacheableRule**, put it in a convention plugin or shared build logic, and limit its scope. Inline is better suited for quick experiments.

### Exercise 7 — Which Version Does withModule Lock?

~~~groovy
withModule('demo:legacy-client', FixLegacyClientRuntime)
~~~

Does this rule target only version 1.0?

**Answer:** no. **withModule** matches group/name, so the rule is evaluated across versions of that module. To patch only **1.0**, add the guard **context.details.id.version == '1.0'**.

### Exercise 8 — Capability Conflict or Version Conflict?

Two modules with different group:name both provide logging implementations, and the graph currently includes both.

**Answer:** you can add **the same capability** to their corresponding variants via a metadata rule so Gradle detects a capability conflict. Then pick the right implementation; do not apply “pick highest version of the same module” across two different GAVs.

### Exercise 9 — Fixing a Wrong Version

A POM requests **support-api:1.0**, yet upstream confirms at least 2.1 must be used.

**Answer:** adjust the dependency edge's version constraint via **dep.version { require('2.1') }** or an equivalent measure once semantics are confirmed. **require** still permits higher versions; if incompatible above 2.x, consider a strict range.

### Exercise 10 — Why Check Version Guards?

Version **1.0** of a library has a broken POM, while version **1.1** fixed it. A rule keeps adding helper at a fixed version even for 1.1.

**Answer:** the newer metadata may already include the right helper, so the rule can create duplicate dependencies or force an outdated version. Guard versions and remove workarounds when upgrading producers.

## 19. Production Adoption Checklist

- Verified that the **publication is genuinely wrong/incomplete**, rather than merely an incorrect consumer policy?
- Collected concrete evidence (POM/.module/Ivy descriptor, runtime error, before/after graphs)?
- Distinguished **module/version**, **variant**, **dependency edge**, **constraint**, and **artifact file**?
- Used **withModule** targeting the exact group:name?
- Added a **version guard** so versions already fixed by the producer are untouched?
- Patched **compile/runtime** according to actual need?
- If adding a dependency, verified coordinates/version and ensured no untrusted library enters the graph?
- If removing a dependency, verified consumers still compile and run correctly?
- If editing capabilities/attributes, tested real variant selection?
- If using addVariant, confirmed the artifact exists at the right path with complete attributes/capabilities?
- Ensured the rule is deterministic, isolation-friendly, cacheable, and avoids reading Project/files/network arbitrarily?
- Tested with **dependencies**, **dependencyInsight**, and Java 17 compile/runtime?
- In multi-project builds, ensured registration covers the right scope?
- Documented rule rationale, evidence source, and removal condition once upstream publishes a fix?
- Established a long-term plan to upgrade the library or fix the producer?

## Official References

- [Gradle — Modifying Dependency Metadata](https://docs.gradle.org/current/userguide/component_metadata_rules.html): guide to ComponentMetadataRule, withDependencies, capabilities, variants, belongsTo, and status.
- [Gradle — ComponentMetadataRule API](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/ComponentMetadataRule.html): interface and execute(ComponentMetadataContext).
- [Gradle — ComponentMetadataDetails API](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/ComponentMetadataDetails.html): allVariants, withVariant, addVariant, belongsTo, changing, status.
- [Gradle — ComponentMetadataHandler API](https://docs.gradle.org/current/dsl/org.gradle.api.artifacts.dsl.ComponentMetadataHandler.html): withModule/all and rule registration.
- [Gradle — Variant Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): mapping POM/Ivy to variants and variant selection.
- [Gradle — Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, Ivy, Gradle Module Metadata.
- [Gradle — Dependency Graph Resolution](https://docs.gradle.org/current/userguide/dependency_graph_resolution.html): version/metadata/variant resolution pipeline.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata caching, --refresh-dependencies, changing modules.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependencies/dependencyInsight.
- [Gradle — Rich Dependency Versions](https://docs.gradle.org/current/userguide/dependency_versions.html): require, strictly, prefer, reject, and constraints.

**Conclusion:** A component metadata rule **fixes how Gradle interprets a published module**; it does not edit JARs, create artifacts, or replace publishing properly at the source. The solid approach is **targeting exact group:name/version/variant**, making evidenced edits to **dependencies/constraints/capabilities/attributes**, packaging as an **isolated cacheable rule**, and verifying with **before/after graphs plus runtime tests**. For POMs missing a dependency, adding the dependency to the right variant solves the root symptom far better than forcing versions or excluding modules in consumers.
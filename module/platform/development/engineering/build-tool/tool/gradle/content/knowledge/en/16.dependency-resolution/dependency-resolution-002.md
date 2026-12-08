# Version Conflicts and Default Selection Rules in Gradle

## Lesson Objectives

In a Java application, you might declare only **demo:engine:1.0**, while another library transitively depends on **demo:engine:2.0**. At compile or runtime, Gradle must decide **which version of the same module** appears in a configuration's dependency graph. Without understanding this rule, it is easy to mistakenly think that a directly declared version is always kept, that the first declared library always wins, or that Gradle automatically guarantees backward compatibility when choosing a newer version.

After this lesson, you will be able to:

1. Explain a **version conflict** by module identifier **group:name** and distinguish it from a **capability conflict**.
2. Read a dependency graph consisting of direct requests and **transitive dependencies**; understand that each **configuration** is resolved separately.
3. Describe the usual rule: **Gradle selects the highest compatible version among the requested versions**, after accounting for constraints, rules, metadata, and other restrictions.
4. Distinguish the **requested version** from the **final selected version**; explain notations like **1.0 -> 2.0**, **(*)**, and selection reasons in **dependencyInsight**.
5. Understand why a “fixed version” like **group:name:1.0** is normally a **require**, not an **absolute pin**.
6. Use **dependency constraints**, **strictly**, **prefer**, **require**, **reject**, **platform/BOM**, **failOnVersionConflict**, and know the risks of **force**.
7. Create a **runnable Java 17 + Gradle Groovy DSL example** with a local Maven repository where two transitive dependencies request **1.0** and **2.0**.
8. Diagnose and resolve conflicts without prematurely **excluding** dependencies that are still needed at runtime.

This lesson mainly uses **build.gradle (Groovy DSL)**. **build.gradle.kts** snippets highlight Kotlin DSL differences. The **demo:** coordinates used in the lab are hypothetical ones you create yourself, not public libraries downloaded from the Internet.

## 1. What Is a Version Conflict?

An external module in Gradle is commonly identified by:

~~~text
group:name
~~~

The version is the requested attribute for the module:

~~~text
group:name:version
~~~

For example:

~~~text
com.acme:codec:1.0
com.acme:codec:2.0
~~~

The two coordinates describe the **same module com.acme:codec** with **two different versions**. When both appear in a configuration's graph, Gradle must select one permitted version.

### 1.1. Dependency Graph Diagram

Suppose:

~~~text
:app
├── com.acme:api-client:1.0
│   └── com.acme:codec:1.0
└── com.acme:report-client:1.0
    └── com.acme:codec:2.0
~~~

Both branches request **com.acme:codec**. Without a stronger constraint or a rule altering selection, Gradle selects **codec:2.0** by default.

The post-resolution graph means:

~~~text
:app
├── api-client:1.0
│   └── codec:1.0 -> 2.0
└── report-client:1.0
    └── codec:2.0
~~~

**codec:1.0 -> 2.0** means **the request for 1.0 was resolved to the selected version 2.0**; Gradle does not download both JARs and load them side by side for the same module in this configuration.

### 1.2. Only the Same group:name Is a Standard Version Conflict

| Request A | Request B | Assessment |
| --- | --- | --- |
| **demo:engine:1.0** | **demo:engine:2.0** | Same group/name, different versions → version conflict |
| **demo:engine:1.0** | **demo:parser:2.0** | Two different module names → not a direct version conflict |
| **demo:engine:1.0** | **other:engine:2.0** | Different groups → two different modules |
| **demo:engine:1.0** | **demo:engine:1.0** | Same version; normally creates no version conflict |
| Two libraries with different GAVs providing the same **capability** | — | May cause a **capability conflict**, requiring a different mechanism |

Gradle has a **capabilities/variant selection** system to recognize when two modules provide the same functionality. When two different modules share a capability, Gradle does not simply “pick the highest version of group:name”, but can report a conflict and require a rule to choose an implementation.

**The primary scope of this lesson** is **version conflicts of the same module**, not resolving all cases of duplicate classes across JARs or conflicts between implementations.

## 2. Default Rule: Select the Highest Acceptable Version

Under graph resolution, Gradle evaluates **version requests** from all relevant branches, including direct dependencies, transitive dependencies, and constraints. In the usual case where multiple fixed versions are requested for the **same module**, Gradle selects the **highest version** among those that are not disallowed.

Example:

~~~groovy
dependencies {
    implementation 'demo:engine:1.0'
    implementation 'demo:engine:2.0'
}
~~~

If both versions exist, the module has valid metadata/artifacts, there are no special rules, and no conflicting strict constraints, the final version is normally **2.0**.

This has three important consequences:

1. **It is not “the first declared version wins.”** Swapping the two dependency lines does not make **1.0** win.
2. **It is not “direct dependency beats transitive.”** A direct **1.0** can still be upgraded to **2.0** by a transitive branch.
3. **It is not “the version requested more times wins.”** A single request for **2.0** can still override multiple requests for **1.0**.

Gradle does not automatically know whether **2.0** is binary-compatible with **1.0**'s API. The version selection rule resolves the graph; it **does not replace compile/runtime testing**.

### 2.1. “Highest” Has Constraint/Range Exceptions

Gradle cannot be reduced to a simple **Math.max** over all versions:

- A dependency with **strictly('1.0')** does not accept version **2.0**.
- A **reject('2.0')** excludes **2.0** from the allowed candidates.
- **Version ranges** can limit or influence candidates.
- **platform/BOM**, dependency constraints, and resolution rules can upgrade, downgrade, or block a version.
- Module metadata with **variants/capabilities** can make selection more complex.
- Dynamic versions like **1.+** require discovering candidates from repositories and depend on cache state at that moment.

Therefore, the accurate phrasing is: **the default rule selects the highest acceptable candidate, within the bounds of active version requirements and resolution mechanisms**.

### 2.2. One Graph Selecting a Version Does Not Mean All Configurations Select the Same

In the Java plugin, configurations such as:

- **compileClasspath**
- **runtimeClasspath**
- **testCompileClasspath**
- **testRuntimeClasspath**

have different dependency sets, variants, and scopes. For example, **testImplementation** adds libraries only for tests; thus a module's version can differ between compile and test graphs.

When checking a version, always ask: **which module, which project, which configuration?** Do not read **runtimeClasspath** and assume **testRuntimeClasspath** is identical.

## 3. Direct vs. Transitive: A Version Request Is Usually Not a Pin

### 3.1. Direct Dependencies Do Not Get Automatic Priority

Example:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'demo:engine:1.0'
    implementation 'demo:client:1.0'
}
~~~

Suppose the metadata of **demo:client:1.0** states that it depends on **demo:engine:2.0**. When resolving **runtimeClasspath**, absent stronger restrictions, Gradle usually selects engine **2.0**.

The line **implementation 'demo:engine:1.0'** does not mean “only exact 1.0 is allowed.” It sets a **required version** in the sense that it can be upgraded by conflict resolution. A fixed version in notation does not equal a strict pin.

### 3.2. Transitive Dependencies Come from Metadata

A library from a Maven repository typically has a **POM** file describing its dependencies. Gradle also supports **Gradle Module Metadata** with richer variants/constraints. Therefore:

- Your project might not declare **engine** at all, yet engine still appears via client.
- Version **2.0** might arrive from multiple transitive branches rather than a single line in build.gradle.
- A dependency constraint can participate in version selection **without adding the module** to the graph by itself.

To know which versions are actually requested by which branches, use **dependencies** or **dependencyInsight**—never guess from library names.

### 3.3. Why Does Gradle Normally Use One Version of a Module?

On a single Java classpath, two JARs providing the same packages/classes at two versions can lead to classloader-order-dependent behavior and linkage errors. Gradle strives to produce a unified graph per module within a configuration. That is why **version conflicts** are resolved rather than loading every version separately.

However, Gradle cannot guarantee avoiding all **duplicate classes**. Two modules with different GAVs might contain the same class; a “shaded” JAR might contain duplicated code; custom classloaders might load different versions at runtime. Those are broader issues than a single module's version conflict.

## 4. How Gradle Compares Versions

Gradle has its own **version ordering**; you must not apply simple lexicographical string comparison.

### 4.1. Numeric Version Ordering

~~~text
1.9 < 1.10
1.2 < 1.3
2.0 < 10.0
~~~

Even though the string **"1.9"** is greater than **"1.10"** in lexicographical order, Gradle splits version parts and compares numeric segments appropriately.

### 4.2. Qualifiers and Stability

Versions can include suffixes such as **-alpha**, **-beta**, **-rc**, **-SNAPSHOT**, **-final**, **-release**. Gradle has rules for comparing these qualifiers, generally preferring a release without a qualifier over qualified candidates with the same base version in typical cases.

Conceptual example:

~~~text
1.0-beta < 1.0
~~~

Do not treat Gradle as a full **Semantic Versioning** validator or assume it automatically detects API-breaking changes. Versions such as **1.0.0-jre** and **1.0.0-android**, or timestamps/SNAPSHOTs, must be evaluated against actual version ordering rules, metadata, and statuses.

### 4.3. Dynamic Versions vs. Conflicts Between Two Fixed Versions

~~~groovy
dependencies {
    implementation 'demo:engine:1.+'
}
~~~

A notation like **1.+** asks Gradle to choose a version matching that prefix from the versions available in repositories. Thus:

- **Dynamic versions** require discovering the version list from metadata/repositories.
- Results can change when a repository publishes a new version or a cache TTL expires.
- If another branch also requests a specific version of the module, conflict resolution evaluates all requests together.
- You should not simply write **1.+** and expect the classpath to remain pinned forever.

In builds requiring reproducibility, prefer controlled versions, dependency locking/verification, and limit dynamic versions.

## 5. Reading Dependency Reports: Requested Version vs. Selected Version

Gradle provides the **dependencies** and **dependencyInsight** tasks so you can inspect the exact graph.

### 5.1. dependencies for the Full Graph

Example on Linux/macOS:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
~~~

An **illustrative** report snippet, not necessarily byte-identical to every Gradle version's output:

~~~text
runtimeClasspath - Runtime classpath of source set 'main'.
+--- demo:client-a:1.0
|    \--- demo:engine:1.0 -> 2.0
\--- demo:client-b:1.0
     \--- demo:engine:2.0
~~~

Notations to know:

| Symbol | Meaning |
| --- | --- |
| **1.0 -> 2.0** | Requested **1.0**, but selected version is **2.0** |
| **(*)** | Subtree already displayed elsewhere; the report omits duplication |
| **(c)** | Dependency constraint; does not add the module to the graph by itself |
| **(n)** | Dependency not resolved at that report location |
| **FAILED** | Resolution failed at the corresponding node |

Not every branch in the report prints repository URLs; the report focuses on the graph and version selection.

### 5.2. dependencyInsight for a Single Module

~~~bash
./gradlew dependencyInsight --dependency demo:engine --configuration runtimeClasspath
~~~

PowerShell:

~~~powershell
.\gradlew.bat dependencyInsight --dependency demo:engine --configuration runtimeClasspath
~~~

In a multi-module project, specify the right project:

~~~bash
./gradlew :app:dependencyInsight --dependency demo:engine --configuration runtimeClasspath
~~~

The report may state:

- **By conflict resolution: between versions 1.0 and 2.0**.
- **By constraint** if a constraint took effect.
- **By ancestor** if a strict version on an ancestor branch applied.
- **Forced** if force/enforced platform is active.
- **Selected by rule** if a custom resolution rule changed the choice.
- The dependency paths that brought the version into the graph.

**Do not look only at “selected version”**: you need to know **who requested the other version** and **why Gradle selected that version**.

### 5.3. Analyzing the Selected Version from a Safety Perspective

If the report shows **1.0 -> 2.0**, check:

1. **Compile:** does the project's code still compile against the 2.0 API?
2. **Runtime:** are transitive libraries still binary-compatible with 2.0?
3. **Tests:** have unit/integration/smoke tests run against the actual resolved graph?
4. **Security:** is the selected version on a rejected list, missing patches, or from an untrusted source?
5. **Publishing:** if the project is a library, are constraints/metadata published consistently for consumers?

Selecting the newer version is a **graph rule**, not proof that the new version is safe for every caller.

## 6. Java 17 Lab: Two Branches Requesting Two Versions of the Same Module

The goal is to create a **local Maven repository** containing:

~~~text
demo:client-a:1.0 -> demo:engine:1.0
demo:client-b:1.0 -> demo:engine:2.0
~~~

At the same time, the repository contains **engine 1.0** and **engine 2.0** with two different JAR files, sharing the class **demo.Engine**:

- Engine **1.0**: **Engine.version()** returns **"1.0"**.
- Engine **2.0**: **Engine.version()** returns **"2.0"**.

The app project directly depends on **client-a** and **client-b**, with no direct dependency on engine on the first run. Gradle must resolve the transitive conflict. **Maven Central is not needed for the lab's dependencies**; you only need a Gradle Wrapper, a compatible JDK 17, and the files generated below.

### 6.1. Directory Structure

~~~text
gradle-conflict-lab/
├── settings.gradle
├── build.gradle
├── FixtureGenerator.java
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/main/java/demo/App.java
└── lab-repo/                    # will be generated by FixtureGenerator
    └── demo/
        ├── engine/1.0/
        │   ├── engine-1.0.pom
        │   └── engine-1.0.jar
        ├── engine/2.0/
        │   ├── engine-2.0.pom
        │   └── engine-2.0.jar
        ├── client-a/1.0/
        │   ├── client-a-1.0.pom
        │   └── client-a-1.0.jar
        └── client-b/1.0/
            ├── client-b-1.0.pom
            └── client-b-1.0.jar
~~~

A **valid Wrapper** must be taken from an initialized project or created using an installed Gradle; do not build **gradle-wrapper.jar** with this code. You can place the lab files in a new directory and use the Wrapper from a trusted project with a compatible Gradle/JDK version.

### 6.2. settings.gradle

~~~groovy
rootProject.name = 'gradle-conflict-lab'
~~~

### 6.3. Generating Maven Fixtures with Java 17 (No External Libraries Needed)

Save the program as **FixtureGenerator.java** at the project root:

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
            throw new IllegalStateException("Requires a JDK, not only a JRE");
        }

        engine(compiler, "1.0");
        engine(compiler, "2.0");

        client("client-a", "1.0");
        client("client-b", "2.0");

        System.out.println("Generated four local Maven modules.");
    }

    private static void engine(
            JavaCompiler compiler, String version
    ) throws IOException {
        Path src = Path.of(
                "lab-build", version, "src", "demo", "Engine.java"
        );
        Path classes = Path.of("lab-build", version, "classes");
        Files.createDirectories(src.getParent());
        Files.createDirectories(classes);

        String javaSource =
                "package demo;\n" +
                "public final class Engine {\n" +
                "  public static String version() { return \"" +
                version + "\"; }\n" +
                "}\n";

        Files.writeString(src, javaSource, StandardCharsets.UTF_8);
        int exit = compiler.run(
                null, null, null,
                "--release", "17",
                "-d", classes.toString(),
                src.toString()
        );
        if (exit != 0) {
            throw new IOException("Compilation failed for engine " + version);
        }

        Path module = modulePath("engine", version);
        writePom(module, "engine", version, null);

        Path jar = module.resolve("engine-" + version + ".jar");
        try (JarOutputStream out =
                     new JarOutputStream(Files.newOutputStream(jar))) {
            out.putNextEntry(new JarEntry("demo/Engine.class"));
            Files.copy(classes.resolve("demo/Engine.class"), out);
            out.closeEntry();
        }
    }

    private static void client(
            String name, String engineVersion
    ) throws IOException {
        Path module = modulePath(name, "1.0");
        writePom(module, name, "1.0", engineVersion);

        // Empty but valid JAR: the client only carries dependency metadata.
        try (JarOutputStream ignored = new JarOutputStream(
                Files.newOutputStream(module.resolve(name + "-1.0.jar")))) {
            // No class entries are necessary for the lab.
        }
    }

    private static Path modulePath(
            String artifactId, String version
    ) throws IOException {
        Path directory = Path.of(
                "lab-repo", "demo", artifactId, version
        );
        Files.createDirectories(directory);
        return directory;
    }

    private static void writePom(
            Path directory,
            String artifactId,
            String version,
            String engineVersion
    ) throws IOException {
        String dependency = engineVersion == null ? "" : """
                  <dependencies>
                    <dependency>
                      <groupId>demo</groupId>
                      <artifactId>engine</artifactId>
                      <version>%s</version>
                      <scope>compile</scope>
                    </dependency>
                  </dependencies>
                """.formatted(engineVersion);

        String pom = """
                <project xmlns="http://maven.apache.org/POM/4.0.0">
                  <modelVersion>4.0.0</modelVersion>
                  <groupId>demo</groupId>
                  <artifactId>%s</artifactId>
                  <version>%s</version>
                  <packaging>jar</packaging>
                %s</project>
                """.formatted(artifactId, version, dependency);

        Files.writeString(
                directory.resolve(artifactId + "-" + version + ".pom"),
                pom,
                StandardCharsets.UTF_8
        );
    }
}
~~~

**Why is this fixture valid?**

- **JavaCompiler** comes with the JDK and is used to compile two different versions of **Engine.class**.
- The Maven layout includes **demo/engine/1.0/engine-1.0.pom** and **demo/engine/2.0/engine-2.0.pom**.
- Each **client** has a POM declaring a dependency on engine with its own version.
- **client-a/client-b** have empty yet valid JARs; their job in the lab is to carry **dependency metadata**.
- **Gradle reads the POMs**, builds the graph, and determines the engine version; no external framework downloads are needed.

How to run on Linux/macOS/PowerShell (with JDK 17+):

~~~bash
javac FixtureGenerator.java
java FixtureGenerator
~~~

Stdout on success:

~~~text
Generated four local Maven modules.
~~~

### 6.4. build.gradle — Application Configuration

~~~groovy
plugins {
    id 'application'
}

repositories {
    maven {
        name = 'fixtureRepo'
        url = uri('lab-repo')
    }
}

dependencies {
    implementation 'demo:client-a:1.0'
    implementation 'demo:client-b:1.0'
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

**No mavenCentral()**: both clients and both engine versions are supplied from the **lab-repo** directory. If the Gradle Wrapper or Java toolchain needs to download on first run, that environment setup step may require network access; that is independent of dependency resolution inside the lab.

### 6.5. src/main/java/demo/App.java

~~~java
package demo;

public final class App {
    public static void main(String[] args) {
        System.out.println("Selected engine: " + Engine.version());
    }
}
~~~

**App.java** references **demo.Engine** from the **demo:engine** module pulled onto the classpath through the clients' dependencies. It does not import a version directly, because the version is Gradle resolution information, not part of a Java package name.

### 6.6. Observing the Default Result

Linux/macOS:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency demo:engine --configuration runtimeClasspath
./gradlew run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency demo:engine --configuration runtimeClasspath
.\gradlew.bat run
~~~

In the **runtimeClasspath** graph, you will see two requests **demo:engine:1.0** and **demo:engine:2.0**; the report shows the **1.0** request resolved to **2.0**.

The line printed by **App**:

~~~text
Selected engine: 2.0
~~~

Gradle also prints task and build status information; this is only **App**'s stdout.

### 6.7. Does Adding a Direct Dependency engine:1.0 Change the Result?

Add to **dependencies** in build.gradle:

~~~groovy
dependencies {
    implementation 'demo:client-a:1.0'
    implementation 'demo:client-b:1.0'
    implementation 'demo:engine:1.0'  // Direct request
}
~~~

The graph still contains the request for **engine:2.0** from client-b. Without another strict constraint or rule, Gradle continues to select **engine:2.0**. The line **Selected engine: 2.0** remains unchanged.

**Takeaway:** an ordinary direct declaration of **1.0** does not pin that version when the transitive graph has a higher version.

### 6.8. Does Swapping the Order of the Two Clients Change the Version?

Try swapping:

~~~groovy
dependencies {
    implementation 'demo:client-b:1.0'
    implementation 'demo:client-a:1.0'
}
~~~

In this example with no special rules, engine is still resolved to **2.0**, because Gradle does not resolve version conflicts solely by declaration line order.

### 6.9. Verifying Offline Without External Network Dependencies

The **lab-repo** directory contains all POMs/JARs for all lab coordinates. If a command fails:

- Check whether **java FixtureGenerator** was run first.
- Check the path **lab-repo/demo/engine/2.0/engine-2.0.jar**.
- Check that JDK 17+ is available to the toolchain.
- Check that you are actually running from the root project containing **settings.gradle**.
- Check that the Gradle Wrapper is properly installed/initialized.

If the system has stale caches for the same GAV from another lab, use a **dedicated Gradle User Home** or different fixture coordinates in your test environment; do not arbitrarily delete the shared cache used by all projects.

## 7. Customizing Behavior: failOnVersionConflict

By default, Gradle resolves conflicts to a selected version. However, an organization might want **the build to fail immediately whenever two different version requests exist**, before an implicit choice creates unpredictable behavior.

In **build.gradle**:

~~~groovy
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
~~~

Then run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

With the lab in Section 6, which has **two requests engine 1.0 and 2.0**, resolution can stop with a conflict error instead of reporting a graph selecting 2.0. This is **intentional policy behavior**, not a missing library.

### 7.1. Why Not Always Enable failOnVersionConflict for Every Build?

- A large dependency graph can have many older/newer requests that have already been tested to run with the higher version.
- Enabling strict conflict reporting can turn a passing build into a failing one without yet providing a library upgrade strategy.
- Some ecosystems use BOMs/platforms to coordinate versions; you need to evaluate how the policy interacts with existing modules.
- To ensure a trustworthy dependency graph, you also need dependency locking, verification, and runtime tests—not just conflict detection.

Use **failOnVersionConflict** when a team wants to treat every version disagreement as an error requiring explicit resolution. To start, you can apply it to appropriate configurations rather than applying it everywhere and having to deal with hundreds of historical conflicts at once.

### 7.2. Limiting the Policy by Configuration

Example:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.failOnVersionConflict()
}
~~~

This form only affects **runtimeClasspath** of the current project. If you need testRuntimeClasspath or other projects, configure them explicitly or use a shared convention plugin.

## 8. Dependency Constraints: Imposing Requirements Without Adding New Modules

A constraint says: **if module X appears in the graph, its version must satisfy a condition**. A constraint **does not add X by itself** if no other dependency needs it.

Example:

~~~groovy
dependencies {
    implementation 'demo:client-a:1.0'
    implementation 'demo:client-b:1.0'

    constraints {
        implementation('demo:engine:2.0') {
            because 'We tested the application with engine 2.0'
        }
    }
}
~~~

This **constraint** documents the requested version, yet it remains a **requirement that can be upgraded** if the graph has a higher request and nothing blocks it. If both clients are removed from the graph and there is no direct engine dependency, the constraint does not pull in the engine JAR on its own.

### 8.1. Why Use a Constraint Instead of Adding a Direct Dependency?

When an application does not call a module's API directly, but that module is a transitive dependency, adding **implementation 'module:version'** to enforce a policy can keep the module around even if the transitive branch no longer needs it. A **constraint** only takes effect when the module is actually requested by a dependency.

This is especially useful when:

- You need to upgrade a transitive dependency for a patch.
- You need to exclude a buggy version without always adding a new module.
- You need to describe compatibility boundaries for library consumers.
- You need to manage groups of versions with **java-platform** and published metadata.

### 8.2. A Bare Constraint Is Not a Pin

~~~groovy
dependencies {
    constraints {
        implementation 'demo:engine:1.0'
    }
}
~~~

The line above normally behaves like **require 1.0** and can be upgraded by the graph to **2.0**. If you truly cannot use 2.0, you must use **strictly** or an appropriate constraint—do not assume a bare version will block an upgrade.

## 9. Rich Versions: require, strictly, prefer, reject

Gradle has version declaration levels to express **strength of requirement**.

| Declaration | Basic Meaning | Can Be Upgraded? |
| --- | --- | --- |
| **require('1.0')** | Version must meet at least 1.0 in the default requirement sense | **Yes**, by constraint/conflict resolution |
| **prefer('1.0')** | Soft preference if no stronger requirement exists | **Yes** |
| **strictly('1.0')** | Only accepts exact 1.0 (or range if a range is declared) | **No** for versions outside the range |
| **reject('2.0')** | Disallows version 2.0 | Must pick another version or fail |

### 9.1. strictly: A Truly Strict Requirement

In the lab:

~~~groovy
dependencies {
    implementation 'demo:client-a:1.0'
    implementation 'demo:client-b:1.0'

    constraints {
        implementation('demo:engine') {
            version {
                strictly('1.0')
            }
            because('Only engine 1.0 is approved')
        }
    }
}
~~~

Here client-b **requires engine 2.0**, while the constraint only accepts **engine 1.0**. In this situation, Gradle can **fail because the version requirements are incompatible**, rather than picking 1.0 and silently ignoring the minimum 2.0 requirement.

**Do not use strictly just to “force the build to run”** when a library genuinely requires a higher version's API. If you want to downgrade, evaluate compatibility and change the dependency graph or module accordingly.

### 9.2. strictly with a Flexible Range

~~~groovy
dependencies {
    constraints {
        implementation('demo:engine') {
            version {
                strictly('[1.0, 2.0[')
                prefer('1.5')
            }
            because('Supported range is 1.x, prefer 1.5')
        }
    }
}
~~~

- **[1.0, 2.0[** means accepting **1.0** and above while excluding **2.0** and higher versions.
- **prefer 1.5** is a soft preferred candidate if available; it does not require 1.5 to exist in the repository if the dependency graph can choose another valid version in the range.
- If another branch mandates **engine:2.0**, the strict range can lead to a resolution error.

In libraries published to third parties, a **strict range** is generally more flexible than a strict exact version because it avoids forcing every consumer onto a single release.

### 9.3. reject: Excluding Buggy Versions

~~~groovy
dependencies {
    constraints {
        implementation('demo:engine') {
            version {
                require('[1.0, 3.0[')
                reject('1.5')
            }
            because('Avoid engine 1.5 regression')
        }
    }
}
~~~

When selecting a version within the appropriate range, Gradle excludes candidate **1.5** from the acceptable set. **reject** does not automatically mean “pick exact 1.4”; it only forbids the stated versions. If no suitable candidate remains, resolution can fail.

For CVEs/bugs, state **which versions are actually affected** and **which versions contain the fix** based on reliable sources; do not copy these hypothetical version examples as security advisories.

### 9.4. prefer: A Hint, Not Enforcement

~~~groovy
dependencies {
    constraints {
        implementation('demo:engine') {
            version {
                prefer('1.0')
            }
        }
    }
}
~~~

If the graph has a stronger requirement for **2.0**, **prefer 1.0** does not guarantee selecting 1.0. This is the key difference from **strictly**.

### 9.5. require and Range Upper Bounds

There is a subtlety with **require('[1.0, 2.0[')**: under Gradle's semantics, a **require** constraint does not necessarily forbid upgrading above the upper bound if it conflicts with a higher version request. If the goal is to **completely block 2.x**, use **strictly('[1.0, 2.0[')**.

**Mnemonic:** 
- **require**: ordinary requirement level.
- **prefer**: suggestion.
- **strictly**: hard boundary.
- **reject**: list of disallowed versions.

## 10. Force, eachDependency, and Resolution Rules: Use with Care

Gradle provides legacy or specialized APIs to override resolution when you cannot modify the original metadata/declarations.

### 10.1. resolutionStrategy.force

~~~groovy
configurations.configureEach {
    resolutionStrategy.force('demo:engine:1.0')
}
~~~

**force** tells Gradle to prefer version 1.0 for the engine module regardless of other requests. If client-b was compiled against an API only present in engine 2.0, forcing 1.0 can cause the application to throw **NoSuchMethodError**, **NoClassDefFoundError**, or similar runtime errors.

In the current lab, the Engine class has the **version()** method in both versions, so forcing 1.0 can produce stdout **Selected engine: 1.0**. However, that **does not prove that every force downgrade is safe**.

Modern Gradle documentation recommends preferring **rich versions/strictly** and dependency constraints over force for new builds, because they express version requirements more clearly and can be propagated via Gradle Module Metadata.

### 10.2. eachDependency When Dynamic Rules Are Truly Needed

~~~groovy
configurations.configureEach {
    resolutionStrategy.eachDependency { details ->
        if (details.requested.group == 'demo' &&
            details.requested.name == 'engine') {
            details.useVersion('2.0')
            details.because('Policy chooses engine 2.0')
        }
    }
}
~~~

This is a **dependency selection rule**. It can be appropriate when mapping versions according to organizational policy cannot be expressed by simple constraints, but it has drawbacks:

- Logic hidden in a global rule is harder to discover than dependency declarations.
- It can change versions unexpectedly for consumers.
- It requires applying the right configuration scope and testing the result.
- It should not be used to mask bad dependency metadata; consider component metadata rules and fixing publishing at the source.

This lesson does not recommend combining **force**, **strictly**, **eachDependency**, and **platform** for the same module just to find a combination that “happens to run.” Choose **one primary mechanism with a clear goal**, then verify with insight and tests.

## 11. Platform/BOM and Version Catalog: Do Not Confuse Their Roles

In large applications, many modules must use coordinated versions. Gradle supports **platforms** and **Maven BOMs**.

### 11.1. platform Brings Constraints into the Graph

Maven BOM example:

~~~groovy
dependencies {
    implementation platform('org.example:example-bom:1.0')
    implementation 'org.example:module-a'
    implementation 'org.example:module-b'
}
~~~

The **org.example** coordinates here are **for illustration only** and do not imply this BOM exists publicly. When a real BOM is imported, the constraints in the BOM help select versions of the related modules.

**A platform typically supplies version recommendations/constraints**, which can be upgraded by requests from other dependencies (except for **strict constraints** in the platform endorsed under Gradle semantics).

### 11.2. enforcedPlatform Has Stronger Enforcement

~~~groovy
dependencies {
    implementation enforcedPlatform('org.example:example-bom:1.0')
}
~~~

**enforcedPlatform** makes the BOM's version constraints strongly enforced, capable of overriding other requests. This is useful when an application needs a single uniformly tested set of versions, but it can affect consumers if you **publish a library** and let the constraints propagate.

Do not use **enforcedPlatform** casually in a shared library just to avoid reading the dependency graph. If needed, evaluate transitive impact on consumers as well.

### 11.3. Version Catalog Does Not Automatically Resolve Conflicts

File **gradle/libs.versions.toml**:

~~~toml
[versions]
engine = "1.0"

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
~~~

And in build.gradle:

~~~groovy
dependencies {
    implementation libs.engine
}
~~~

A catalog helps **alias and reuse coordinates/version declarations**, but it does not automatically pin the classpath. If the graph has transitive **demo:engine:2.0** and no strict constraint/rule exists, Gradle can still select **2.0**.

This is a very common misconception: **syncing the catalog file** is not synonymous with **syncing the resolved version**. Check **dependencyInsight** and use platforms/constraints when you need to model version policy.

## 12. Dependency Locking: Locking Resolution Results for Reproducible Builds

When a dependency graph contains dynamic versions, changing modules, or multiple branches requesting different versions, results can change over time as metadata and caches change. **Dependency locking** controls the final resolved versions, rather than just recording requested versions.

Example in **build.gradle**:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

To generate/write lock state for the appropriate configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath --write-locks
~~~

This creates/updates lock files according to the active Gradle version's mechanism. **Review and commit the lock file** if repository policy requires locking dependencies so CI uses the same result.

Do not write lock files based on untrusted artifacts; **locking chooses versions**, it does not verify checksums or binary safety on its own.

### 12.1. When the Graph Requests an Upgrade While the Lock Holds an Older Version

Gradle applies locked versions as **strict constraints** during resolution. If a new direct dependency has a **minimum requirement higher** than the locked version, resolution can fail. This is a signal to **intentionally update locks**, not to delete the lock file so Gradle picks another version unreviewed.

### 12.2. Dependency Verification vs. Dependency Locking

| Mechanism | What It Controls |
| --- | --- |
| Version declaration | Version requested when declaring a dependency |
| Constraint/strict/platform | Which versions are acceptable during graph resolution |
| Dependency locking | Ensures **selected** versions remain consistent |
| Dependency verification | Ensures downloaded bytes/metadata have trusted checksums/signatures |
| Repositories policy | Which sources are allowed to provide modules |

Multiple measures combined create a verifiable build. No single **force** or **lockAllConfigurations** setting resolves all supply-chain risks by itself.

## 13. Exclude Is Not the First Tool for Fixing Version Conflicts

When a report shows **demo:engine:1.0 -> 2.0**, a common bad reflex is to exclude transitive engine from client-b:

~~~groovy
dependencies {
    implementation('demo:client-b:1.0') {
        exclude group: 'demo', module: 'engine'
    }
}
~~~

This removes the engine request along **one branch**. However, if client-b actually calls engine's API, removing the dependency can cause **NoClassDefFoundError** or **NoSuchMethodError** at runtime. If engine is also pulled in from another branch, excluding it in one place **does not necessarily remove the module from the graph completely**.

**Prioritize investigation first:**

1. Determine whether client-b truly needs engine.
2. Check whether version 2.0 is compatible with client-a and App.
3. If the issue is incorrect metadata, fix metadata at the source or use appropriate metadata rules.
4. If it is a version policy issue, use constraints/strict/version catalog + platform appropriately.
5. Only exclude a module when it is genuinely unneeded or has a verified replacement implementation; keep the exclude scope as narrow as possible.

### 13.1. Exclude vs. Version Reject

- **exclude** removes a dependency edge/module from part of the graph.
- **reject** removes a **candidate version** from the set of selectable versions.
- **strictly** restricts the set of **acceptable versions**.
- **force** forces a version choice on a configuration.

If you only want to avoid a buggy **engine 1.5**, **reject 1.5** makes far more sense than a global exclude removing engine altogether.

## 14. Capability Conflicts and Variant Conflicts Are a Different Category

Gradle also encounters conflicts when **two different components provide the same capability**, such as two logging implementations. Such cases do not necessarily share the same group:name, so the default “highest version of one module” does not apply to “resolve” them.

Illustrative capability selection rule example:

~~~groovy
configurations.configureEach {
    resolutionStrategy.capabilitiesResolution
        .withCapability('com.example:logging') {
            selectHighestVersion()
        }
}
~~~

This is only an **API example** requiring components that actually declare the **com.example:logging** capability. Do not add it to the lab unless matching capability metadata exists. In practice, choosing a logging implementation requires checking semantics and dependency metadata, rather than assuming a higher version is always safe.

**Variant conflicts** can involve attributes like Java API/runtime, target JVM version, platform, and capabilities. Gradle resolves **components/variants**, not just JARs by filename. When an error shows **No matching variant**, check attributes/JDK/plugins first rather than explaining every resolution error as a version conflict.

## 15. Troubleshooting: Which Type, Where, and What Cause?

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| **1.0 -> 2.0** in dependency tree | Conflict for the same module; default rule chose 2.0 | Use dependencyInsight to identify the branch requesting 2.0 |
| Direct version declared as 1.0 but runtime has 2.0 | Ordinary direct version is a require, not a pin | Check transitive requests; use constraints when policy applies |
| **failOnVersionConflict** breaks the build | At least two different version requirements exist | Decide version policy and fix the graph; do not disable the check if the team needs it |
| **strictly('1.0')** fails resolution | Another branch requires at least 2.0 | Upgrade code/branch, adjust constraint reasonably; do not force incompatible runs |
| Lockfile has 1.0, new dependency requires 2.0 | Old strict lock is no longer compatible | Update locks through a review workflow |
| **Force** resolves but app throws NoSuchMethodError | Downgrade broke an API needed by another library | Choose a compatible version, run integration tests, remove incorrect force |
| Selected release has an unexpected qualifier | Gradle version ordering/status and version ranges | Check metadata, dependencyInsight, and version policy |
| **Could not find demo:engine:2.0** | Repository lacks metadata/artifact for selected version | Check repository source and publication; do not assume a conflict selection bug |
| Compile and runtime reports differ | Configuration scopes have different dependency graphs | Run reports on the right compileClasspath/runtimeClasspath |
| Tests pass but production app fails | testRuntimeClasspath differs from runtimeClasspath | Compare graphs, add runtime/integration tests |
| **enforcedPlatform** overrides version | BOM constraints are enforced | Check BOM version, selection reasons, consider regular platform |
| Version catalog shows 1.0 but resolved 2.0 | Catalog is only an alias/notation | Check constraints/platform/graph; do not treat catalog as a pin |
| Two different GAV modules contain the same class | Not a single-module version conflict; shading/duplicate classes | Inspect dependency contents/capabilities, pick the right implementation |
| Dynamic **1.+** changes results | Repository published a new version, TTL/cache changed | Use fixed versions, locking, and an update policy |
| Dependency removed via exclude but runtime fails | Removed a transitive module that was still needed | Restore dependency, fix constraint/version instead of blind exclude |
| **No matching variant** | Metadata/attributes/JVM compatibility mismatch | Inspect variant selection; do not blame max-version selection for all errors |
| **dependencyInsight** does not find module | Wrong project/configuration or module not in graph | Select the right **:module**, configuration, and dependency pattern |

### 15.1. 8-Step Debugging Workflow

1. **Note the actual group:name module** having the issue, not just the failing class name.
2. **Select the right project and configuration**: **:app:runtimeClasspath** for app runtime, or the corresponding compile/test configuration.
3. **Run dependencies** to see which branches request different versions.
4. **Run dependencyInsight** for the exact group:name to see **selection reasons**.
5. **Identify applied policies**: constraints, strict, forced, rules, platform/BOM, lockfile.
6. **Distinguish version selection from missing metadata/artifacts** and capability/variant conflicts.
7. **Propose a small, reasoned change**: update source module, appropriate constraint, BOM, or compatible code.
8. **Re-verify** with dependencyInsight, Java compile/tests, integration/runtime tests, and lock/verification metadata if present.

## 16. Quick Decision Scenarios

### Case A — Newer Version Has a Patch and Is Compatible

Suppose **client-a** requests engine 1.0 while app needs 2.0 for a patch. If 2.0 has been tested, you can use a **require 2.0 constraint** or upgrade the relevant direct dependency. **No force is needed** if the graph already selects 2.0 and policy permits it.

### Case B — Cannot Use Version 2.0 Due to Breaking API

Use **strictly** or a strict range to express the boundary, while accepting that the build **will fail** if another dependency genuinely requires at least 2.0. Sustainable solutions may be **changing client-b to a compatible version**, refactoring code, or using an alternative implementation—not merely downgrading engine and ignoring the requirement.

### Case C — Two Different Modules Provide Logging Implementations

This is a capability/duplicate implementation issue. You need to decide which source to keep, using capabilities or properly scoped excludes. **“Picking the max version of a module” does not resolve two modules with different group:name**.

### Case D — A Group of Libraries Must Share Synchronized Versions

Use a **platform/BOM** to coordinate constraints and manage the module set. In applications, when an exact tested set is required, **enforcedPlatform** can be considered; in libraries published externally, be cautious of strict constraints propagating.

### Case E — CI Needs Reproducible Identical Results

Use **dependency locking** for version selection, verification for artifact bytes, and repository policies. **--refresh-dependencies** is not a version-pinning mechanism; it only asks Gradle to recheck resolution when appropriate.

## 17. Self-Check Exercises with Answers

### Exercise 1 — Identifying a Version Conflict

~~~text
:app
├── demo:alpha:1.0 -> demo:engine:1.0
└── demo:beta:1.0  -> demo:engine:2.0
~~~

Question: by default, which engine version is selected?

**Answer:** **2.0**, assuming both versions are valid and no rules/constraints exclude it. Neither request count nor branch order makes 1.0 win.

### Exercise 2 — Does a Direct Dependency Pin the Version?

~~~groovy
dependencies {
    implementation 'demo:engine:1.0'
    implementation 'demo:client-b:1.0'
}
~~~

Client-b requests engine 2.0. Question: which engine version is normally selected?

**Answer:** **2.0**. Direct **1.0** is an ordinary version requirement that can be upgraded by conflict resolution.

### Exercise 3 — When Is failOnVersionConflict Useful?

If a team wants every case of two differing version requirements to be manually reviewed, enable **resolutionStrategy.failOnVersionConflict()** on target configurations. **Answer:** Gradle will not silently pick the max for that conflict, instead failing so maintainers can adjust the graph/policy.

### Exercise 4 — Does a Constraint Add engine by Itself?

~~~groovy
dependencies {
    constraints {
        implementation('demo:engine:2.0')
    }
}
~~~

No other dependency requests engine. **Answer:** the constraint does not add engine to the graph on its own. It only takes effect when engine is pulled in by a real dependency.

### Exercise 5 — strictly 1.0 Meets require 2.0

Constraint **strictly('1.0')**, client-b requires **engine:2.0**. **Answer:** the two requirements are incompatible; resolution can fail. Do not treat strictly as a command to safely “ignore all other requirements.”

### Exercise 6 — Does prefer Pin a Version?

Constraint **prefer('1.0')**, client-b requires **2.0**. **Answer:** no. Prefer is soft and does not prevent selecting 2.0.

### Exercise 7 — Version Conflict or Capability Conflict?

**logger-a:1.0** and **logger-b:2.0** both implement a logging API but have different group:name. **Answer:** not a standard single-module version conflict; if metadata declares the same capability, this may be a capability conflict. How to handle it depends on which implementation is actually desired.

### Exercise 8 — Reading the -> Notation

The report reads **demo:engine:1.0 -> 2.0**. **Answer:** the dependency edge requested engine 1.0, while the selected version of the module in the configuration is 2.0. **Two versions were not loaded as separate parts in that graph.**

### Exercise 9 — Why Not Exclude?

App needs engine via client-b. Someone plans to exclude engine from client-b so only 1.0 remains. **Answer:** you must verify whether client-b can run without engine. Exclude removes an edge rather than applying a version policy, so it can cause runtime errors. Usually you should check constraints/version compatibility first.

### Exercise 10 — Why Can Compile and Test Differ?

**testImplementation** adds a library requesting engine 3.0. **Answer:** testRuntimeClasspath has a different graph from production runtimeClasspath, so the selected version may differ. Run dependencyInsight on both configurations.

## Official Documentation

- [Gradle — Dependency Constraints and Conflict Resolution](https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html): two types of conflicts and default version selection.
- [Gradle — Graph Resolution](https://docs.gradle.org/current/userguide/graph_resolution.html): version conflict, candidate ordering, metadata, and rich versions.
- [Gradle — Declaring Dependency Versions](https://docs.gradle.org/current/userguide/dependency_versions.html): version ordering, rich versions, **require/strictly/prefer/reject**, dynamic/changing.
- [Gradle — Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): constraints and precedence in the transitive graph.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): **dependencies**, **dependencyInsight**, selection reasons.
- [Gradle — ResolutionStrategy Javadoc](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/ResolutionStrategy.html): **failOnVersionConflict**, **force**, rules.
- [Gradle — Platforms/BOM](https://docs.gradle.org/current/userguide/platforms.html): regular/enforced platform, coordinating versions.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking resolved versions.
- [Gradle — Excluding Transitive Dependencies](https://docs.gradle.org/current/userguide/how_to_exclude_transitive_dependencies.html): safe excludes and risks.

**Summary:** A version conflict occurs when **the same group:name module is requested with multiple versions** in a graph. **By default Gradle selects the highest compatible version**, showing no bias toward direct declarations or earlier lines. To alter the outcome, understand the entire graph and use appropriate **constraints/rich versions/platforms/rules**, then verify with **dependencyInsight** and tests. **A successfully resolved graph does not automatically prove that the libraries are binary-compatible or safe at runtime.**

# Catalog Limitations: Requested Versions Are Not Forced Resolution Results in Gradle

## Lesson Objectives

A **version catalog** is where you name and centralize declarations of dependency coordinates, plugins, and desired versions. However, a number appearing in **gradle/libs.versions.toml** is not necessarily the **number Gradle will place on compileClasspath/runtimeClasspath**. When multiple transitive dependencies, constraints, or platforms participate in the same graph, Gradle runs **dependency resolution** to select the final version.

This is a critical limitation of catalogs: **a catalog standardizes how dependencies are requested, does not create a global version lock on its own, and does not replace the dependency resolver**.

After this lesson, you will be able to:

1. Distinguish **catalog version**, **requested version**, **selected/resolved version**, and **locked version**.
2. Understand why sharing **version.ref** across multiple aliases does not guarantee modules resolve to the same version.
3. Predict Gradle's outcome when a direct library requests **1.0**, while a transitive dependency requests **2.0**.
4. Know that a simple TOML version means **require**, **not strictly**; yet a **rich version** in a catalog can explicitly set **strictly/prefer/reject**.
5. Use **dependencies** and **dependencyInsight** to inspect selected versions in the **exact configuration**.
6. Understand the differences among **version catalog**, **dependency constraints**, **platform/BOM**, **enforcedPlatform**, **dependency locking**, and **dependency verification**.
7. Build a lab with Java 17, Gradle Groovy DSL, and a local Maven repository, **relying on no external internet dependencies**, to observe catalog version 1.0 resolve to 2.0.
8. Choose the right solution to manage versions without abusing **force** or confusing test library results with application runtime.

The main example uses **build.gradle** (Groovy DSL), with corresponding notes for **build.gradle.kts**. This lesson does not assume a “demo” library exists on Maven Central: the lab generates local modules itself.

## 1. Four Values Often Confused

Example catalog:

~~~toml
# gradle/libs.versions.toml
[versions]
engine = "1.0"

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
~~~

In **build.gradle**:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation libs.engine
}
~~~

Concepts:

| Concept | Where Is It? | Practical Meaning |
| --- | --- | --- |
| **Catalog version** | **[versions] engine = "1.0"** | Value referenced by an alias to **create a dependency request** |
| **Requested version** | Dependency **demo:engine:1.0** via **libs.engine** | Version requested by one edge in the graph |
| **Selected/resolved version** | Result of **runtimeClasspath/compileClasspath** | Version Gradle picks for this module after conflict resolution, constraints, platforms, rules... |
| **Locked version** | Lock state if dependency locking is enabled | Version retained from a previous resolution via lockfile; not a catalog default |

**A catalog is not directly a dependency graph.** The TOML file describes a set of aliases and versions, whereas a dependency only enters the graph when a project uses that alias (e.g., **implementation libs.engine**), a plugin adds it, or a transitive edge requests it.

An alias sitting in the catalog **without being used** does not cause Gradle to put that module on `runtimeClasspath`. A version in **[versions]** not referenced by any alias also has no effect on resolution.

### 1.1. Understanding “A Version in a Catalog Is Only a Suggestion” Precisely

With:

~~~toml
[versions]
engine = "1.0"
~~~

Gradle treats the simple string **"1.0"** as a **required version** when an alias uses it. This is **stronger than a soft prefer** yet **weaker than a strictly constraint**: when a higher version request appears in the graph, **1.0 can be upgraded**.

Therefore, you should not say **“catalogs always use prefer”** — that statement is inaccurate regarding the API. The accurate statement is:

> Regular versions in a catalog become standard version requirements and **do not force the final result**; to impose hard bounds, declare an appropriate constraint/locking mechanism.

Below we will see that TOML also supports **strictly**, **prefer**, and **reject**, so catalog limitations do not mean a catalog can **never** express a strong version constraint. The limitation is that **a catalog does not automatically govern the entire graph merely because a number/alias was declared**.

## 2. How Does Gradle Actually Resolve Versions?

When Gradle needs **runtimeClasspath** for a Java application, it traverses dependency edges from:

- **Direct dependencies** declared by the project: **implementation**, **runtimeOnly**, **api** (in a `java-library` module), ...
- **Transitive dependencies** in the metadata of selected modules.
- **Constraints** declared by the project or modules/platforms.
- **Version requirements** such as `require`, `strictly`, `prefer`, `reject`, and ranges.
- **Resolution rules**, module metadata/variants, and dependency locking (if enabled).

In the normal case, when the **same group:name** is requested at versions **1.0** and **2.0** with no other constraints, Gradle selects the **highest acceptable version**, which here is **2.0**.

### 2.1. Illustrative Graph

Suppose:

~~~text
:app
├── demo:engine:1.0               <- uses libs.engine from catalog
└── demo:client:1.0               <- uses libs.client from catalog
    └── demo:engine:2.0           <- inside client's POM
~~~

Graph after Gradle resolution:

~~~text
:app
├── demo:engine:1.0 -> 2.0
└── demo:client:1.0
    └── demo:engine:2.0
~~~

**Gradle does not use both versions of engine simultaneously** in the same configuration's graph. It selects **engine:2.0** and reports that the **engine:1.0** request was adjusted to **2.0**.

**Declaration order**:

~~~groovy
implementation libs.engine
implementation libs.client
~~~

versus:

~~~groovy
implementation libs.client
implementation libs.engine
~~~

does not decide which version wins. The line declared first holds no special priority in version conflict resolution.

### 2.2. A Direct Dependency Is Not Inherently Stronger Than a Transitive One

The line:

~~~groovy
implementation libs.engine
~~~

may be the app's direct request for engine 1.0. Yet another library in the graph can still request engine 2.0. With only regular requirements, Gradle is allowed to upgrade direct engine 1.0 to 2.0.

**Writing a version explicitly in code does not equal a strict pin.** This holds true for both string notation:

~~~groovy
implementation 'demo:engine:1.0'
~~~

and aliases:

~~~groovy
implementation libs.engine
~~~

If both ways create the request **demo:engine:1.0**, the basic version resolver treats them identically. An alias adds no secret priority.

### 2.3. One Configuration Equals One Graph Resolution

With the Java plugin, **compileClasspath**, **runtimeClasspath**, **testCompileClasspath**, and **testRuntimeClasspath** have distinct graphs. For example, test dependencies might request engine 3.0 while app runtime only needs 2.0; the result can be:

| Configuration | Engine version that may be selected |
| --- | --- |
| **compileClasspath** | 2.0 |
| **runtimeClasspath** | 2.0 |
| **testRuntimeClasspath** | 3.0 |

This is an example **assuming a test branch requests 3.0**, not a fixed result for every build. It demonstrates that **the same libs.versions.toml** does not force every configuration to select the same version if dependency branches differ.

**Always name the exact project and configuration when saying “Gradle selected version X”.**

## 3. What Catalogs Actually Do Well

Version catalogs remain very useful:

1. **Centralized coordinates:** instead of repeating **group:name:version** across modules, place aliases in TOML.
2. **Type-safe accessors:** use **libs.engine**, **libs.client**; IDEs provide autocomplete and catch invalid aliases.
3. **Version references:** multiple aliases share **version.ref = "..."**, reducing duplicated version strings.
4. **Bundles:** group multiple aliases into a shared dependency bundle.
5. **Plugin aliases:** manage plugin IDs/versions used in the **plugins DSL**.
6. **Multiple modules using the same dependency name:** reduces differences caused by typos or forgotten script updates.

TOML example:

~~~toml
[versions]
engine = "1.0"
client = "1.0"

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
client = { module = "demo:client", version.ref = "client" }

[bundles]
runtime-stack = ["engine", "client"]
~~~

And in Groovy DSL:

~~~groovy
dependencies {
    implementation libs.bundles.runtime.stack
}
~~~

The bundle requests both engine and client per the catalog aliases; it is **not a BOM** and **does not make the graph “lock 1.0”**. Client can still request engine 2.0 as in the example above.

### 3.1. version.ref Is Not Alignment

Suppose three related libraries point to one version key:

~~~toml
[versions]
stack = "1.5"

[libraries]
core = { module = "org.example:core", version.ref = "stack" }
api = { module = "org.example:api", version.ref = "stack" }
transport = { module = "org.example:transport", version.ref = "stack" }
~~~

The direct edges from the three aliases all have requested version **1.5**. However, **transport** could be requested at **1.6** by a transitive branch and get resolved to **1.6**, while core/api stay at **1.5**. That is **unaligned resolved versions**, despite TOML using the same **version.ref**.

If libraries belong to a **release train** that must share a uniform version, use a **platform/BOM or alignment metadata** with sufficient constraints, not merely one TOML key.

### 3.2. Bundles Also Add No Conflict Resolution Policy

A bundle:

~~~toml
[bundles]
networking = ["http-api", "http-client", "http-logging"]
~~~

is merely **an alias list**. It does not add constraints or guarantee the three modules share a version. If one alias does not belong in a configuration, blindly using a bundle can add unnecessary dependencies.

**Catalogs let you express structure clearly; they do not replace understanding the dependency graph.**

## 4. TOML Structure and How Versions Enter Declarations

For the default catalog, Gradle auto-detects **gradle/libs.versions.toml** in the root build (unless overridden by other settings). Four basic tables:

~~~toml
[versions]
shared = "1.0"

[libraries]
alpha = { module = "demo:alpha", version.ref = "shared" }
beta = { group = "demo", name = "beta", version = "2.0" }

[bundles]
set = ["alpha", "beta"]

[plugins]
# Do not add fake plugins to a hands-on project without a repository providing them.
~~~

- **[versions]** declares version strings or rich version objects.
- **[libraries]** declares GAV/library aliases.
- **[bundles]** groups **library aliases**.
- **[plugins]** declares plugin IDs and versions (plugin versions have distinct semantics).

TOML is read by Gradle during configuration to generate accessors, which **does not mean modules in [libraries] have been resolved**. Only when a script uses an alias in **dependencies** or an equivalent mechanism does Gradle add that request to the dependency graph.

### 4.1. A Catalog Does Not Trigger Dependencies Merely by Declaring Aliases

If TOML contains:

~~~toml
[libraries]
unused = { module = "demo:unused", version = "1.0" }
~~~

but there is no **implementation libs.unused** line or other usage pulling the module into the graph, **demo:unused** will not appear just because the alias exists. This is also why a catalog cannot be treated as a **list of all actual dependencies of a project**.

### 4.2. Versionless Aliases Can Be Defined

~~~toml
[libraries]
engine = { module = "demo:engine" }
~~~

This line creates an alias for the **module coordinate without supplying a version**. It makes sense when a **platform/BOM or another constraint** supplies the version in the graph. However, if the graph has no version requirement sufficient to choose a version, resolution will fail with **missing version**.

This pattern underscores that a catalog **declares coordinates**, while version policy can be supplied by a **component in the graph**.

### 4.3. Avoid the Misconception “Edited TOML Means Every Module Updated”

When changing:

~~~toml
[versions]
engine = "1.0"
~~~

to:

~~~toml
[versions]
engine = "1.1"
~~~

you are changing the requested version of **aliases whose version.ref points to engine** when they are used. You **do not automatically update**:

- dependency edges of third-party libraries;
- versions declared internally by a plugin;
- graphs of included builds/other builds;
- old lockfiles;
- constraints in another platform;
- dependencies written in string notation without using aliases;
- parts of the app resolved/cached under different policies.

After editing TOML, you must **run dependency reports** and tests. Never rely on “text search shows only 1.1 in TOML” to conclude runtime is also 1.1.

## 5. Java 17 Lab: Catalog Requests 1.0 Yet Gradle Selects 2.0

This lab **can run independently of Maven Central** because it generates a local Maven repository. You need **JDK 17+**, a **valid Gradle Wrapper**, and a compatible Gradle/JDK. Fetching the Gradle distribution/toolchain on an empty machine may need internet access; **the lab's module dependencies** themselves sit on disk.

**Goal:** an application imports **demo.Engine**. The catalog requests engine 1.0. Another module **demo:client:1.0** has a POM declaring a transitive dependency on engine 2.0. When both are on `runtimeClasspath`, the app prints **Selected engine: 2.0** even though TOML specifies **1.0**.

### 5.1. Directory Tree

~~~text
catalog-resolution-lab/
├── settings.gradle
├── build.gradle
├── FixtureGenerator.java
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── src/
│   └── main/java/demo/App.java
└── lab-repo/                         # Generated by FixtureGenerator
    └── demo/
        ├── engine/1.0/
        │   ├── engine-1.0.pom
        │   └── engine-1.0.jar
        ├── engine/2.0/
        │   ├── engine-2.0.pom
        │   └── engine-2.0.jar
        └── client/1.0/
            ├── client-1.0.pom       # Depends on engine 2.0
            └── client-1.0.jar
~~~

The **Gradle Wrapper** must be generated by the Wrapper/Gradle command or taken from a trusted project; for example, do not fabricate a fake **gradle-wrapper.jar**.

### 5.2. settings.gradle

~~~groovy
rootProject.name = 'catalog-resolution-lab'
~~~

With the default **gradle/libs.versions.toml** file, there is no need to manually declare **versionCatalogs { create('libs') ... }** in settings.

### 5.3. gradle/libs.versions.toml

~~~toml
[versions]
engine = "1.0"
client = "1.0"

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
client = { module = "demo:client", version.ref = "client" }

[bundles]
all = ["engine", "client"]
~~~

Specifically:

- **libs.engine** requests **demo:engine:1.0**.
- **libs.client** requests **demo:client:1.0**.
- **libs.bundles.all** if used adds both aliases; it does not force engine to stay at 1.0.
- Version **engine = "1.0"** does not mean Gradle pinned it with **strictly**.

### 5.4. FixtureGenerator.java Creates JARs and Maven POMs

Create **FixtureGenerator.java** in the root project:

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
            throw new IllegalStateException("Use a JDK 17+, not a JRE");
        }

        writeEngine(compiler, "1.0");
        writeEngine(compiler, "2.0");
        writeClient();
        System.out.println("Generated three Maven modules.");
    }

    private static void writeEngine(
            JavaCompiler compiler, String version
    ) throws IOException {
        Path source = Path.of(
                "fixture-build", version, "src", "demo", "Engine.java"
        );
        Path classes = Path.of("fixture-build", version, "classes");
        Files.createDirectories(source.getParent());
        Files.createDirectories(classes);

        String code = """
                package demo;
                public final class Engine {
                    public static String version() {
                        return "%s";
                    }
                }
                """.formatted(version);
        Files.writeString(source, code, StandardCharsets.UTF_8);

        int result = compiler.run(
                null, null, null,
                "--release", "17",
                "-d", classes.toString(),
                source.toString()
        );
        if (result != 0) {
            throw new IOException("Failed to compile engine " + version);
        }

        Path module = modulePath("engine", version);
        writePom(module, "engine", version, "");
        Path jarPath = module.resolve("engine-" + version + ".jar");

        try (JarOutputStream jar = new JarOutputStream(
                Files.newOutputStream(jarPath))) {
            jar.putNextEntry(new JarEntry("demo/Engine.class"));
            Files.copy(classes.resolve("demo/Engine.class"), jar);
            jar.closeEntry();
        }
    }

    private static void writeClient() throws IOException {
        Path module = modulePath("client", "1.0");
        String dependency = """
                  <dependencies>
                    <dependency>
                      <groupId>demo</groupId>
                      <artifactId>engine</artifactId>
                      <version>2.0</version>
                      <scope>compile</scope>
                    </dependency>
                  </dependencies>
                """;
        writePom(module, "client", "1.0", dependency);

        // JAR contains no classes, yet is a valid JAR.
        try (JarOutputStream ignored = new JarOutputStream(
                Files.newOutputStream(
                        module.resolve("client-1.0.jar")))) {
            // Client's POM is the source of the transitive dependency edge.
        }
    }

    private static Path modulePath(
            String artifact, String version
    ) throws IOException {
        Path module = Path.of(
                "lab-repo", "demo", artifact, version
        );
        Files.createDirectories(module);
        return module;
    }

    private static void writePom(
            Path module,
            String artifact,
            String version,
            String dependencies
    ) throws IOException {
        String pom = """
                <project xmlns="http://maven.apache.org/POM/4.0.0">
                  <modelVersion>4.0.0</modelVersion>
                  <groupId>demo</groupId>
                  <artifactId>%s</artifactId>
                  <version>%s</version>
                  <packaging>jar</packaging>
                %s</project>
                """.formatted(artifact, version, dependencies);

        Files.writeString(
                module.resolve(artifact + "-" + version + ".pom"),
                pom,
                StandardCharsets.UTF_8
        );
    }
}
~~~

Explanation:

1. **JavaCompiler** from JDK 17+ builds **Engine.class** for versions 1.0 and 2.0.
2. Each engine JAR has the same **demo.Engine**, except method **version()** returns a different string.
3. The engine POM is minimal Maven metadata with no transitive dependencies.
4. Client 1.0 has a valid empty JAR and a **POM declaring engine 2.0**. It needs no Java classes inside its JAR to represent a transitive dependency.
5. Standard Maven layout **group/artifact/version** allows Gradle to read the POMs inside **lab-repo**.
6. **Text blocks** and **String.formatted(...)** are valid Java 17 syntax.

Run at root on a machine with JDK 17+:

~~~bash
javac FixtureGenerator.java
java FixtureGenerator
~~~

Stdout of the generator on success:

~~~text
Generated three Maven modules.
~~~

Verify the three folders **lab-repo/demo/engine/1.0**, **engine/2.0**, and **client/1.0** before running Gradle.

### 5.5. build.gradle: Uses Aliases Without Locking Versions

~~~groovy
plugins {
    id 'application'
}

repositories {
    maven {
        name = 'fixtureRepository'
        url = uri('lab-repo')
    }
}

dependencies {
    implementation libs.engine
    implementation libs.client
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

- **application** is a core Gradle plugin.
- **libs.engine** is read from the default catalog, requesting engine **1.0**.
- **libs.client** requests client **1.0**, whose POM requests engine **2.0**.
- **repositories** points to the local Maven directory; no **mavenCentral()** is needed.
- **application.mainClass** declares the main class.
- Java toolchain requires JDK 17 for Java compilation/execution.

### 5.6. src/main/java/demo/App.java

~~~java
package demo;

public final class App {
    public static void main(String[] args) {
        System.out.println("Selected engine: " + Engine.version());
    }
}
~~~

App does not import a versioned class name; **demo.Engine** is identical in both 1.0 and 2.0 JARs. Gradle determines **which JAR version goes onto runtimeClasspath**.

### 5.7. Running the Project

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

Partial dependency report (illustrative shape):

~~~text
+--- demo:engine:1.0 -> 2.0
\--- demo:client:1.0
     \--- demo:engine:2.0
~~~

Stdout **printed by App**, when fixtures and commands are set up as above:

~~~text
Selected engine: 2.0
~~~

Note that Gradle prints many other log lines; **Selected engine: 2.0** is the important line to compare against your prediction.

### 5.8. Experiment Removing client

Temporarily edit dependencies to:

~~~groovy
dependencies {
    implementation libs.engine
}
~~~

Now, with only one request for engine 1.0 in the local Maven repository and no other constraints/rules, the app output will be:

~~~text
Selected engine: 1.0
~~~

**Key observation:** using the exact same alias **libs.engine**, adding or removing the transitive branch of **libs.client** changes the selected version. **TOML did not change**; the graph itself changed.

After the experiment, restore both **libs.engine** and **libs.client** to continue the lesson.

### 5.9. Using a Bundle Does Not Lock the Version Either

Replace dependencies with:

~~~groovy
dependencies {
    implementation libs.bundles.all
}
~~~

Bundle **all** includes both engine and client, so the graph again has both 1.0 and 2.0 requests. With default rules, the app prints:

~~~text
Selected engine: 2.0
~~~

A bundle is only shorthand for declaring multiple dependencies; it creates no constraint locking a version.

## 6. Looking at the Catalog and the Graph Side by Side

This is the core takeaway of the lab:

| Information Source | Observed Value | Conclusion |
| --- | --- | --- |
| **[versions] engine** | **1.0** | Version used to form the alias's regular request |
| **libs.engine** | **demo:engine:1.0** | Direct requested version |
| **POM demo:client:1.0** | **demo:engine:2.0** | Transitive requested version |
| **runtimeClasspath** | **demo:engine:2.0** | Selected/resolved version |
| **App stdout** | **Selected engine: 2.0** | Engine 2.0 artifact loaded at runtime |

If someone asks “which engine version is the project using?”, **the TOML file is insufficient to answer**. You must identify the configuration and inspect **dependencyInsight**, because TOML only describes part of the inputs to the resolver.

### 6.1. Notation in the dependencies Report

Lines formatted as:

~~~text
demo:engine:1.0 -> 2.0
~~~

mean a dependency edge **requested 1.0**, while Gradle **selected 2.0**. It does not mean **two versions of engine are both on the classpath** of that graph.

Other symbols:

| Symbol | Typically Means |
| --- | --- |
| **(*)** | Repeated dependency branch already rendered by Gradle elsewhere |
| **(c)** | A dependency constraint; does not add the module to the graph by itself |
| **FAILED** | Dependency/variant failed to resolve at the displayed position |
| **->** | Requested version differs from selected version |

### 6.2. dependencyInsight Shows Why It Was Selected

~~~bash
./gradlew dependencyInsight --dependency demo:engine --configuration runtimeClasspath
~~~

In the lab, Gradle may list a selection reason like **By conflict resolution: between versions 1.0 and 2.0**. When constraints/platforms/forced versions are present, selection reasons can change, e.g., **By constraint**, **Forced**, **By ancestor**, **Selected by rule**.

**dependencyInsight** is not a command to re-download every JAR, nor does it replace integration tests. It gives you a concrete view of **one module, one configuration, one graph**.

### 6.3. Multi-Project: Target the Right Module

In a multi-project build with **:app**, **:server**, **:lib**, do not run a report at root and assume that is app's graph:

~~~bash
./gradlew :app:dependencyInsight \
    --dependency demo:engine \
    --configuration runtimeClasspath
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:dependencyInsight --dependency demo:engine --configuration runtimeClasspath
~~~

Each subproject has its own dependencies/constraints. Even when subprojects read the same catalog, results can differ if their graphs differ.

## 7. Rich Versions in Catalogs: When Does TOML Actually Limit Versions?

**Version catalogs support rich versions for library aliases.** That differs from claiming “catalogs can never have constraints”.

Four terms:

| Key in rich version | Meaning | Pins an exact version? |
| --- | --- | --- |
| **require** | Standard version requirement; can be upgraded during conflict resolution | **No** |
| **strictly** | Accepts only the declared version/range, subject to relevant precedence rules | **Has hard bounds** |
| **prefer** | Soft desired value when no stronger requirement exists | **No** |
| **reject** | Excludes specific versions | Does not pin a single version, but bans certain candidates |

### 7.1. Switching Catalog Engine to strictly

In the lab, replace **gradle/libs.versions.toml** with:

~~~toml
[versions]
engine = { strictly = "1.0" }
client = "1.0"

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
client = { module = "demo:client", version.ref = "client" }
~~~

Keep **build.gradle**:

~~~groovy
dependencies {
    implementation libs.engine
    implementation libs.client
}
~~~

Now **libs.engine** carries a **strict requirement of exactly 1.0**. In the current fixture, the client branch only **requires engine 2.0** per Maven metadata, without issuing a strict requirement. Under rich version rules, a strict direct dependency can **downgrade the selected version to 1.0**. The lab's app only calls a common method present in both versions, so with a valid graph, the output will be:

~~~text
Selected engine: 1.0
~~~

**Do not interpret this as “strictly is always safe”.** If client truly relied on an API present only in engine 2.0, downgrading could break runtime; if other incompatible strict constraints exist, the graph can fail. Use **strictly** when there is a clear compatibility reason and thorough testing.

### 7.2. strictly Does Not Automatically Apply to Unused Aliases

Suppose TOML contains:

~~~toml
[versions]
engine = { strictly = "1.0" }

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
~~~

yet the project only declares:

~~~groovy
dependencies {
    implementation 'demo:client:1.0'
}
~~~

If **libs.engine** is not used in the graph, the strict version on alias **libs.engine** is not automatically injected into every configuration. A catalog does not act as a global constraint registry. Client can still pull engine 2.0 via its POM, depending on repositories/other constraints.

**To enforce a shared rule on a module across projects that use it, use a platform, constraints, or a properly applied convention plugin**, not merely an unused strict alias.

### 7.3. Strict Range Instead of Exact Version

In a library project, an exact strict version can overly constrain consumers. A strict range indicates a tested interval:

~~~toml
[versions]
engine = { strictly = "[1.0, 2.0[", prefer = "1.5" }

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
~~~

This is a rich version:

- **strictly = "[1.0, 2.0["** allows versions >=1.0 and <2.0, excluding 2.0.
- **prefer = "1.5"** is a soft preference within the range when a matching candidate exists.
- If no repository provides a suitable version, or other constraints are incompatible, resolution can fail.

**In the local lab only engine 1.0 and 2.0 exist**; preferring 1.5 does not conjure version 1.5 out of thin air. Never claim Gradle will download engine 1.5 when it does not exist.

### 7.4. Rejecting Faulty Versions

Example:

~~~toml
[versions]
engine = { require = "1.0", reject = ["1.4", "1.5"] }
~~~

This is a policy-illustration example, unrelated to the lab's exact versions. It only excludes the listed versions and does not pin 1.0. If another permitted version is requested/selected, Gradle can still use it.

**Common scenario:** an app uses a library with a critically broken release, yet still wants subsequent patches. Using **reject** on verified bad versions is often more sensible than permanently pinning an old version.

### 7.5. Do Not Write Both require and strictly Without Care

Rich versions have specific rules when combining or overriding fields. **strictly** imposes a hard bound, whereas **require** expresses a standard requirement. If your goal is an allowed version interval, expressing it with **strictly(range)** and **prefer(value)** is clearer than specifying multiple version fields without understanding precedence.

Strong constraint definitions can propagate through Gradle Module Metadata to consumers of a published library. For a public library, a **strictly exact version** can overly restrict downstream dependencies and make others' builds unresolvable; prefer a strict range if that reflects the actual API compatibility contract.

## 8. Why Do Platforms/BOMs Solve a Different Problem Than Catalogs?

A **Catalog** is **a table of aliases + requested versions**. A **Platform/BOM** is a **component that injects dependency constraints into the graph**. This distinction is key when an organization wants multiple modules governed by a shared policy.

| Tool | Primary Effect | Participates in Resolution Graph? | Pins Every Version Automatically? |
| --- | --- | --- | --- |
| Version catalog | Centralizes aliases, versions, bundles, plugin IDs | **Indirectly** via used aliases | **No**, except rich version constraints on used aliases |
| Dependency constraint | Version condition when a module appears | **Yes** | Bare require: no; strictly: bounded |
| Regular platform / BOM | Collection of dependency constraints for a module set | **Yes** | Not necessarily exact; regular constraints can be upgraded |
| Enforced platform | Enforces version constraints from BOM/platform | **Yes** | Strong; requires evaluating conflicts and transitive effects |
| Dependency locking | Locks recorded resolution results | **Yes**, via lock constraints | Retains selected version per lockfile |
| Dependency verification | Verifies bytes/signatures of metadata/artifacts | Checks provenance, not a version selector | **No** |

### 8.1. Importing a Maven BOM via platform

Illustrative example, using a real published BOM in an actual project:

~~~groovy
dependencies {
    implementation platform('org.example:example-bom:2.0')
    implementation 'org.example:api'
    implementation 'org.example:runtime'
}
~~~

The **org.example** coordinates here are documentation placeholders, not a real BOM. When a real BOM supplies constraints, dependencies can be declared **without versions** so the platform proposes them.

**A BOM does not mean Gradle ignores all other version requirements.** With a regular platform, another dependency can still trigger a version upgrade via conflict resolution. If a platform contains strict constraints and Gradle endorses those constraints via the corresponding mechanism, they can carry stronger force. In short, inspect the **constraint contents and platform import mechanism**, not just the word **platform(...)**.

### 8.2. Enforced Platform Differs From Regular Platform

~~~groovy
dependencies {
    implementation enforcedPlatform('org.example:example-bom:2.0')
    implementation 'org.example:api'
}
~~~

**enforcedPlatform** applies constraints from the BOM in an enforced manner, typically corresponding to strict version semantics. It can **prevent upgrades beyond BOM versions** and propagate effects to consumers if you publish a library using an enforced platform.

**Recommendation:** use `enforcedPlatform` only when you genuinely need the entire pinned version set and understand the transitive impact. For public libraries, usually avoid it because consumers cannot easily override compatible versions; for internal applications, consider it after testing.

### 8.3. How Should Catalogs and Platforms Be Combined?

Large organizations can use catalogs for **alias names** and platforms for **version policy**. Example:

~~~toml
# gradle/libs.versions.toml
[libraries]
engine = { module = "demo:engine" }
client = { module = "demo:client" }
~~~

In an application with an appropriate platform:

~~~groovy
dependencies {
    implementation platform(project(':dependency-platform'))
    implementation libs.engine
    implementation libs.client
}
~~~

Here **catalog aliases have no versions**; the platform provides constraints for them. The **platform(project(':dependency-platform'))** call only works if settings includes project **:dependency-platform** and that project applies **java-platform**/provides suitable constraints. This is an **architectural pattern**, not a drop-in change runnable inside the single-project lab of section 5.

### 8.4. Example java-platform Project

A minimal **dependency-platform/build.gradle**:

~~~groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api 'demo:engine:2.0'
        api 'demo:client:1.0'
    }
}
~~~

If root **settings.gradle** declares:

~~~groovy
rootProject.name = 'multi-project-sample'
include('app', 'dependency-platform')
~~~

and **app** uses **platform(project(':dependency-platform'))**, Gradle injects the constraints from the platform into app's graph. This is a practical way to express **a version policy for a group of modules**.

**Note:** bare constraints **api 'demo:engine:2.0'** are requirements that can still be upgraded in certain conflicts, not exact pins. If app needs a strict range, declare proper rich version constraints in the platform, then verify consumers.

## 9. Dependency Constraints: No Need to Make Everything a Strict Alias

If a transitive module must reach at least a safe version, a constraint inside the project can express the policy more cleanly than a catalog entry.

~~~groovy
dependencies {
    implementation libs.client

    constraints {
        implementation('demo:engine:2.0') {
            because 'Application is tested with engine 2.0'
        }
    }
}
~~~

This constraint only takes effect **if engine appears in the graph**; it does not add engine on its own. If client's POM does not declare engine and no other dependency pulls engine in, the constraint does not introduce engine.

By contrast:

~~~groovy
dependencies {
    implementation libs.engine
}
~~~

adds **a dependency edge**. Therefore, a **constraint** is the right tool when you want to control the version of a module brought in by another dependency without intentionally adding an unneeded JAR.

### 9.1. Bare Constraints Also Do Not Pin Exactly

~~~groovy
constraints {
    implementation 'demo:engine:1.0'
}
~~~

Under Gradle rich versions, a single version in a constraint means **require 1.0**, **not strictly 1.0**. If the graph contains an engine 2.0 request, a bare constraint does not block the upgrade.

To express an actual bound:

~~~groovy
dependencies {
    constraints {
        implementation('demo:engine') {
            version {
                strictly '[1.0, 2.0['
                prefer '1.5'
            }
        }
    }
}
~~~

This is an example of constraint scope within a project, not a default patch for the lab where engine 2.0 is already present. In a graph with incompatible requirements, Gradle may report a resolution failure or choose another allowed version depending on semantics.

### 9.2. Why Not Use resolutionStrategy.force Indiscriminately?

You might see code like:

~~~groovy
configurations.configureEach {
    resolutionStrategy.force 'demo:engine:1.0'
}
~~~

**force** can dictate the result, but it makes compatibility contracts hard to explain and risks downgrading a transitive dependency that truly needs a newer version. If client was compiled against an API existing only in engine 2.0, forcing engine 1.0 can cause **NoSuchMethodError** or **NoClassDefFoundError** at runtime.

In modern builds, prefer rich versions, constraints, or platforms when they express the intent more accurately. **Force does not magically make Java bytecode compatible with an older version.**

### 9.3. Dependency Substitution and Exclusions Are Not Pinning Policies

- **Exclude** removes a dependency edge, rather than just changing a version.
- **Dependency substitution** swaps a module/project selector per a rule.
- **force** forces a version.
- **strictly** expresses the accepted set of versions.
- **platform** gathers constraints for a set of modules.
- **catalog** holds aliases and version declarations.

If the goal is simply “all app modules use tested versions”, adding exclusions or substitutions without understanding the graph usually makes the build harder to maintain.

## 10. Dependency Locking: Keeping Resolved Versions, Not Just Requests

If you need **reproducible resolution results**, dependency locking records the versions **that were selected**, unlike TOML which describes version requests.

In a project:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

Example generating lock state for a configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath --write-locks
~~~

Depending on Gradle version and project layout, lock state is written to lockfiles per Gradle's mechanism; review and commit them if CI uses locked states. In the lab, the lock may record **demo:engine:2.0** even though TOML declared requested engine **1.0**.

**This is no contradiction**: the catalog asked for engine 1.0, the graph resolved to engine 2.0, and the lock preserves engine 2.0 as the selected version.

### 10.1. When TOML Changes Yet the Lock Is Stale

Suppose:

1. Yesterday the catalog requested engine 1.0.
2. The graph included client so engine resolved to 2.0, recorded in the lockfile.
3. Today you change TOML engine to 2.1 while the lock still holds 2.0.

Gradle can report a resolution/lock inconsistency because the new requirement is incompatible with the locked version. **Do not delete the lockfile just to get a green build**; update the lock state via a reviewed workflow and run tests against the new graph.

### 10.2. Dependency Verification Solves a Different Problem

**Dependency verification** relies on checksums/signatures to verify received artifacts/metadata. It does not decide between engine 1.0 and 2.0. How the mechanisms fit together:

- Catalog: **names and requested versions**.
- Platform/constraints: **version requirements** in the graph.
- Lock: pinned **selected versions**.
- Verification: whether **artifact bytes/metadata** match a trusted source.
- Repository policy: **where Gradle is allowed to fetch artifacts**.

An artifact with the right version yet tampered bytes is still dangerous; locking versions and verifying artifacts are two distinct tasks.

## 11. Catalog Aliases for Plugins Have Different Semantics From Library Aliases

Besides **[libraries]**, catalogs have **[plugins]**:

~~~toml
[versions]
example-plugin = "1.2.3"

[plugins]
example = { id = "org.example.some-plugin", version.ref = "example-plugin" }
~~~

This is a **TOML structure example**; the plugin ID and version above are not assumed to exist. When a real plugin exists and the repository supports it:

~~~groovy
plugins {
    alias(libs.plugins.example)
}
~~~

For plugin aliases, modern Gradle uses **required version**, and **prefer/strictly/reject** fields do not enjoy the same support as library rich versions; declaring those other rich constraints for plugins is deprecated per Gradle docs.

Specifically:

1. **Plugin resolution** uses **pluginManagement.repositories**/plugin markers, separate from **repositories** used for **implementation**.
2. A version catalog plugin alias does not govern every dependency that plugin adds to the project.
3. You cannot use a catalog plugin alias as a direct **libs.plugins** access inside **settings.gradle** the way you do in project build scripts.
4. Changing a plugin alias version can alter build logic, yet **does not automatically pin runtimeClasspath**.
5. **[libraries]** and **[plugins]** handle distinct dependency layers, even though both live in TOML.

Do not misread “catalogs do not enforce library versions” as a claim that all plugin DSL rules mirror library resolution.

## 12. Version Catalogs in Multi-Project Builds and When Publishing Libraries

### 12.1. Sharing a Catalog Does Not Mean Every Subproject Has the Same Classpath

If modules **:app**, **:service**, and **:lib** all use **libs.engine**, they share the same **requested version** from the catalog. However:

- **:app** may also depend on a client requesting engine 2.0.
- **:service** may only use engine 1.0.
- **:lib** may have additional runtime dependencies.

Each project's **runtimeClasspath** is resolved independently. To govern related groups, apply suitable platforms/constraints or convention policies and inspect each module's reports.

### 12.2. An Included Build Is Not a Regular Subproject

**buildSrc** and **included builds** are builds with their own settings/configurations. Do not assume they all automatically share root's default `libs` catalog in every situation. If build logic needs aliases with matching versions, configure/import an appropriate catalog for that build.

### 12.3. Published Libraries: Consumers Can Select a Different Version

A library project uses **libs.engine** to declare a dependency on engine 1.0. When publishing Gradle Module Metadata or a Maven POM, downstream consumers resolve **their** graphs using that metadata alongside their own dependencies/constraints.

Thus, a library author cannot guarantee downstream consumers will choose engine 1.0 simply because **the library's libs.versions.toml specifies 1.0**. The catalog is part of the producer's build logic, not a global version enforcer across all consumers.

If an API is compatible only with a specific version range, the library should express an appropriate constraint in its published metadata (within format limits), test consumers, and avoid exact `strictly` unless truly necessary.

## 13. When to Choose Each Mechanism?

| Practical Need | Right Tool | Why |
| --- | --- | --- |
| Avoid repeating coordinates/module IDs in scripts | **Version catalog** | Clear aliases, IDE completion |
| Multiple aliases share a version for easy updates | **version.ref** | Syncs **declaration inputs** |
| Group a set of dependencies often used together | **Catalog bundle** | Concise, no automatic alignment |
| Restrict a dependency within an API range | **strictly(range)** | Bounds accepted versions |
| Avoid specific buggy versions | **reject(...)** | Excludes problematic candidates |
| Raise a transitive module to a minimum when present | **Dependency constraint** | Does not add unneeded modules |
| Manage multiple modules that must stay compatible | **Platform/BOM, alignment** | Graph-level constraints |
| Enforce a full version set from a BOM in an app | **enforcedPlatform**, with testing | Strong enforcement, has consequences |
| Keep dependency graph results consistent between CI and local | **Dependency locking** | Locks selected versions |
| Verify artifacts have not had bytes altered | **Dependency verification** | Checksums/signatures |
| Know the actual version running | **dependencyInsight + runtimeClasspath** | Reads resolved graph |

**No single “catalog setting” accomplishes all of the above.**

### 13.1. A Pragmatic Strategy

For multi-module Java projects:

1. Keep **gradle/libs.versions.toml** as the source of aliases/dependency names.
2. Use a **platform/BOM** if the module ecosystem needs alignment or shared version constraints.
3. When a specific release is broken, use **strictly/reject** in the right scope, rather than just editing TOML and hoping the build avoids it.
4. Use **dependencyInsight** on application and test configurations to verify results.
5. Record a **dependency lockfile** and verification metadata per policy when reproducible builds are required.
6. Keep Gradle Wrapper/JDK/repository policies consistent between CI and developer machines.
7. Run unit/integration tests after any version change that could affect binary compatibility.

## 14. Debugging: Catalog Says 1.0, Why Do I Still See 2.0?

### Case A — A Transitive Library Requests a Higher Version

**Symptom:** dependency tree shows **1.0 -> 2.0**.

**Action:** run `dependencyInsight`; identify which dependency pulls 2.0. If 2.0 is safe, update the catalog request or keep the tested graph. If incompatible, fix the dependency graph or use an appropriate strict range; do not blindly apply `exclude`.

### Case B — A Platform or BOM Participates in the Graph

**Symptom:** report shows a platform component and **(c)** constraint lines, selection reason **By constraint**.

**Action:** check the version constraints from the platform/BOM. A regular platform can raise a catalog request; an enforced platform applies even stronger pressure. Do not delete a catalog alias to “work around” a platform intentionally applied by your organization.

### Case C — An Alias's Rich Version Behaves Differently Than Expected

**Symptom:** TOML uses **require/prefer/strictly/reject**; the graph picks another version or fails.

**Action:** inspect the exact object in **[versions]** or **[libraries].version**, and read selection reasons in the report. **prefer** does not pin; **require** can be upgraded; **strictly** restricts the accepted set.

### Case D — Dependency Locking Retains an Old Version

**Symptom:** TOML changed, lockfile was not updated, Gradle reports lock state inconsistency or unexpected version.

**Action:** review the lockfile, intentionally update locks, and validate with tests; never blindly delete lockfiles on every catalog edit.

### Case E — Wrong Configuration

**Symptom:** compile graph selects 1.0 while testRuntime graph selects 2.0.

**Action:** compare **compileClasspath**, **runtimeClasspath**, and **testRuntimeClasspath** of the exact project; locate the dependency branch causing the difference.

### Case F — Plugin Version Confused With Library Version

**Symptom:** user edits **[plugins]** and expects **implementation** to be pinned.

**Action:** inspect plugin resolution and dependency resolution separately. A plugin may inject dependencies, yet a plugin alias is no substitute for version constraints across all runtime modules.

### Case G — Looked at TOML Without Running Dependency Resolution

**Symptom:** conclusion drawn solely from a line in **[versions]**.

**Action:** run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency demo:engine --configuration runtimeClasspath
~~~

In CI, record version selection reports/diffs per internal process. **The actual version is the resolution result**, not text matched by grepping TOML.

### Case H — Repositories/Caches Cause Results to Differ Across Machines

**Symptom:** same catalog yet one machine sees different JARs/metadata, or dynamic versions shift.

**Action:** compare repository policies, caches, lock states, metadata, and Gradle Wrapper; use a clean verification environment when needed. **--refresh-dependencies** revalidates metadata/artifacts per Gradle rules, does not necessarily re-download every JAR, and does not replace version locking.

## 15. Common Design Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| “TOML says 1.0 so runtime is definitely 1.0” | Catalog declarations are not the resolved graph | Inspect `runtimeClasspath`/`dependencyInsight` |
| “Same version.ref means modules are aligned” | Modules can have differing transitive constraints | Use platforms/BOMs/alignment |
| “A bundle is a mini BOM” | Bundles only declare multiple aliases | Separate bundles from version policy |
| “Direct dependencies always beat transitive ones” | Default conflict resolution can upgrade direct versions | Check full graph and selection reasons |
| “require means strictly” | `require` permits upgrades | Use `strictly` when genuinely needed |
| “Catalogs don't support strict versions” | Rich versions support `strictly`/`prefer`/`reject` | Declare valid TOML and **use the alias** |
| “A strict alias for an unused module pins every graph” | Unused aliases contribute no constraints | Put platform/constraints in active configurations |
| “platform always forces exact versions” | Regular platforms normally provide upgradable constraints | Distinguish regular/enforced/strict constraints |
| “enforcedPlatform is always good for public libraries” | Can force unwanted versions onto consumers | Pick regular platforms or intentional strict ranges |
| “Lockfiles and catalogs are the same” | Locks pin resolved versions; catalogs create requested versions | Manage separately and review |
| “force fixes binary incompatibility” | Can leave runtime JAR missing required APIs | Test and adjust the graph properly |
| “Changing TOML is enough for security” | Artifact bytes/repository sources remain variables | Verification, repository policies, tests |
| “All configurations resolve identically” | Test/runtime/compile have distinct graphs | Debug the exact configuration |
| “No need to check dependencies since aliases are type-safe” | Type safety checks alias names, not selection outcomes | Run `dependencies`/`dependencyInsight` |

## 16. Self-Check Exercises With Answers

### Exercise 1 — Default Outcome

Catalog:

~~~toml
[versions]
engine = "1.0"
client = "1.0"

[libraries]
engine = { module = "demo:engine", version.ref = "engine" }
client = { module = "demo:client", version.ref = "client" }
~~~

Client POM requests engine 2.0. App uses **libs.engine** and **libs.client**, with no strict constraints.

**Answer:** Gradle normally selects **demo:engine:2.0**; the catalog still holds requested 1.0. You see **1.0 -> 2.0** in the dependency report.

### Exercise 2 — Swapping the Two Dependency Lines

~~~groovy
dependencies {
    implementation libs.client
    implementation libs.engine
}
~~~

**Answer:** declaration order does not make engine 1.0 win. With the same graph as the lab, selected engine remains 2.0.

### Exercise 3 — One Version Key for Three Modules

Are three aliases sharing **version.ref = "stack"** sufficient to guarantee identical resolved versions?

**Answer:** no. This synchronizes **requested** versions, not graph alignment. When transitive constraints differ, individual modules can still resolve to different versions.

### Exercise 4 — Using a Bundle

**libs.bundles.all** contains both engine and client. Does the bundle eliminate client's transitive engine 2.0?

**Answer:** no; a bundle is a group of aliases. Resolution still sees engine 1.0 from the alias and engine 2.0 from client's POM.

### Exercise 5 — Rich Version

~~~toml
[versions]
engine = { strictly = "1.0" }
~~~

**Question:** what changes when app actually uses **libs.engine**?

**Answer:** the request from the alias becomes strict version 1.0, which can prevent upgrading to 2.0 or fail the graph if constraints are incompatible. It does not pin engine 1.0 for apps that do not use the alias.

### Exercise 6 — Prefer

~~~toml
[versions]
engine = { prefer = "1.0" }
~~~

**Answer:** `prefer` is a soft preference; a stronger version requirement in the graph can still lead to engine 2.0. Do not treat `prefer` like an enforced pin.

### Exercise 7 — TOML Changed, Lockfile Still Holds Old Version

The catalog changes engine request 1.0 to 2.1, yet the lock records engine 2.0.

**Answer:** a conflict can occur between the new required version and the locked strict version. Update the lock through proper workflow rather than claiming the catalog automatically upgraded runtime.

### Exercise 8 — Catalog and Platform

A platform imported with **implementation platform(...)** carries an engine 2.0 constraint, while the catalog requests engine 1.0.

**Answer:** if constraints allow, the resolved version can be 2.0. Check constraint semantics; a regular platform does not necessarily pin exact versions in all cases.

### Exercise 9 — Unused Alias

TOML has **unused = { module = "demo:unused", version = "1.0" }**, yet the app uses neither the alias nor the module.

**Answer:** aliases do not automatically add dependencies; **demo:unused** does not appear just by existing in the catalog.

### Exercise 10 — Which Report Is Right?

In a multi-module project, app hits a runtime error with engine. Should you run **:lib:compileClasspath** or **:app:runtimeClasspath**?

**Answer:** start with **:app:runtimeClasspath** because that is the graph of the environment where app failed, using **:app:dependencyInsight** for engine. You can compare `:lib`/compile and test graphs afterward.

### Exercise 11 — What to Use for Security?

The app does not directly call a library, yet transitively requires a patched version. You want to enforce a minimum version if the module appears.

**Answer:** a dependency constraint with the appropriate minimum version; an unused catalog alias by itself has no effect. Add locking/verification and tests per policy.

### Exercise 12 — When Is enforcedPlatform Dangerous?

You publish a library using `enforcedPlatform` for 30 modules.

**Answer:** constraints can propagate to consumers and restrict/override versions they need. Evaluate the contract, use a regular platform/rich constraints where appropriate, and only enforce with a clear rationale.

## 17. Checklist Before Declaring Versions Under Control

- Have you distinguished **requested vs resolved**?
- Is the **version catalog** accurately expressing aliases and rich versions?
- Does **version.ref** merely share declarations, or are platforms/constraints needed for alignment?
- Do you know the affected **configuration** and the **project** owning the graph?
- Have you run **dependencyInsight** for conflicting modules?
- Are any transitive branches, platforms/BOMs, strict/force/rules altering the outcome?
- Is a **required version** being mistaken for a **strict pin**?
- If using strict/ranges, have compatible library combinations been verified?
- If using `enforcedPlatform`, have consumer impacts on public libraries been evaluated?
- Does the lockfile match the intended selected versions?
- Are repository policies and dependency verification configured for builds requiring high assurance?
- Have Java compile/runtime/integration tests run on the real **resolved graph**?
- Do CI and developer machines share the same Gradle Wrapper, JDK, metadata/repository policy, and lock state?

## Official Reference Documentation

- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): TOML format, aliases, rich versions, bundles, plugin aliases, and limits of version requests.
- [Gradle — Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html): distinguishing catalogs and platforms in dependency resolution.
- [Gradle — Declaring Rich Versions](https://docs.gradle.org/current/userguide/rich_versions.html): require, strictly, prefer, reject, and conflict resolution impacts.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): regular platform, enforcedPlatform, strict version endorsement.
- [Gradle — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): constraints for direct/transitive modules, java-platform.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependencies, dependencyInsight, graph notation, and selection reasons.
- [Gradle — Dependency Graph Resolution](https://docs.gradle.org/current/userguide/dependency_graph_resolution.html): version conflicts, module/variant selection.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking selected versions, updating lock state.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums and signatures to verify artifacts.

**Conclusion:** **libs.versions.toml** helps describe **which dependencies/versions a project wants to request** in an organized way. **Gradle dependency resolution** is what decides **which version is actually selected** in each configuration. A version catalog generally **does not force** that outcome via a plain version string; when you need strong policies, choose **rich versions, constraints, platforms, or locking** for the right job, then verify with **dependencyInsight and runtime tests**.
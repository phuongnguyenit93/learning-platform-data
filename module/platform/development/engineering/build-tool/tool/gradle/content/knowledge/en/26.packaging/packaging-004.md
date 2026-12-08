# Thin JAR, Fat JAR, and Dependency Packaging Responsibilities in Gradle

## 1. Lesson Objectives

In a Java project, **`./gradlew jar`** typically creates a **`.jar`** file containing the project's compiled code and resources. Beginners often assume that file can be copied to any machine and launched immediately with **`java -jar`**. In reality, the JAR built by the Java plugin by default is a **thin JAR**: external libraries the application needs at runtime **are not automatically packaged inside**. For an application depending on Apache Commons Lang, Jackson, or a JDBC driver, copying only the main JAR to another machine can trigger **`NoClassDefFoundError`**.

A **fat JAR** (also called an **uber JAR** or **shaded JAR** in some contexts) is a strategy for building an archive containing the application's classes/resources **and** selected dependencies. It simplifies single-file deployment, yet introduces additional responsibilities: choosing the right runtime dependencies, merging resources and service descriptors, handling class conflicts, license notices, signatures, artifact metadata, vulnerability updates, and build reproducibility.

This lesson belongs to the **Packaging** group in Build Tool Gradle, focusing on **Thin JAR, fat JAR, and dependency packaging responsibilities**.

After this lesson, you will be able to:

1. Distinguish **JAR**, **thin JAR**, **fat/uber JAR**, **distribution ZIP/TAR**, **JVM runtime image**, and **container image**.
2. Explain the relationships among **compileClasspath**, **runtimeClasspath**, **implementation**, **api**, **runtimeOnly**, **compileOnly**, and **testImplementation**.
3. Know why **`jar`** takes **`sourceSets.main.output`** by default rather than automatically embedding external dependency JARs.
4. Run a thin JAR using **`java -cp`** or a Gradle Application plugin distribution.
5. Use the **Shadow plugin** ID **`com.gradleup.shadow`** to build a fat JAR via **`shadowJar`**, and run it with **`java -jar`**.
6. Understand the boundary between dependencies that get bundled and dependencies intentionally kept external.
7. Identify duplicate class/resource errors, **`META-INF/services`**, reflection-loaded dependencies, signed JARs, JPMS, and multi-release JARs.
8. Distinguish packaging an executable application from publishing a library for other consumers.
9. Run a complete example with Java 17, Apache Commons Lang, and JUnit 5; verify with Gradle, **`javac`**, **`java`**, and **`jar tf`**.
10. Structure CI builds, verify artifacts, record checksums, inspect dependency graphs, and apply license/security controls.

## 2. Visualizing Three Application Delivery Models

~~~text
JAVA SOURCE + EXTERNAL LIBRARIES
                  |
          compileJava / classes
                  |
                  v
          sourceSets.main.output
                  |
           +------+-------------------+
           |                          |
           v                          v
        jar task                  shadowJar task
           |                          |
           v                          v
       THIN JAR                    FAT JAR
   [app classes]               [app classes]
   [resources]                 [dependency classes]
   [manifest]                  [dependency resources]
           |                          |
           |                          |
           +--> Needs runtime libs     +--> Usually runnable via
                on classpath               standalone java -jar
           |
           v
   Application distribution
     bin/ launch scripts
     lib/ app.jar + libs
~~~

**Standalone** here means the fat JAR includes *the bundled Java library dependencies*. It **does not contain a JVM/JRE**, does not guarantee native libraries for every OS, and does not replace databases, network services, credentials, or runtime configuration.

### 2.1. Basic Comparison

| Criterion | Thin JAR | Fat JAR | Application distribution |
| --- | --- | --- | --- |
| Contents | Project classes/resources | Project classes/resources and selected runtime dependencies | Main JAR, separate dependency JARs, start scripts, and distribution assets |
| Size of one JAR | Usually small | Usually larger | Each JAR stays separate; overall ZIP/TAR bundle holds multiple files |
| How to run | **`java -cp`** with libraries, or a launcher | Usually **`java -jar`** if `Main-Class` is set | Script in **`bin/`** |
| Classpath management | Deployment/launcher is responsible | Packaging task decides contents | Gradle Application plugin generates script/classpath |
| Updating a single dependency | Can swap individual JAR; compatibility must be managed | Usually rebuilds entire fat JAR | Can swap individual lib, though coordinated release is still needed |
| Resource/service file merging | No | Risk of duplicates/merge issues | No flattening of JAR contents required |
| Suitable as a library for other projects | Usually suitable | Risky, prone to conflicts/wrong metadata | Rarely used for library publishing |
| Suitable for CLI applications | Works with proper launcher/classpath | Very convenient single file | Well suited for end-user distribution |
| Includes JVM/JRE? | No | No | Normally no |

**No single option fits every system.** Choose a strategy based on the artifact consumer, deployment environment, classpath complexity, update cadence, security, and dependency management model.

## 3. What Is a JAR, and What Does the Manifest Decide?

A JAR is an archive with a ZIP-like structure containing **`.class`** files, resources, and metadata such as **`META-INF/MANIFEST.MF`**.

Thin JAR example:

~~~text
packaging-lab-1.0.jar
├── META-INF/
│   └── MANIFEST.MF
└── demo/
    └── app/
        ├── Main.class
        └── TextFormatter.class
~~~

The manifest can contain:

~~~text
Manifest-Version: 1.0
Main-Class: demo.app.Main
~~~

**`Main-Class`** only tells the Java launcher which class's **`public static void main(String[] args)`** method to invoke when running **`java -jar`**. It **does not automatically pull** Apache Commons Lang, Jackson, Spring, or any dependency into the JAR.

Therefore, two things are independent:

- **JAR executable per manifest:** has a valid `Main-Class`.
- **Application runnable per dependency graph:** all classes, resources, native dependencies, and configs needed at runtime are present on the classpath/module path.

A thin JAR with `Main-Class` **can still fail** when run alone due to missing external dependencies.

### 3.1. Manifest `Class-Path` Is Not Bundling

The manifest also supports a **`Class-Path`** attribute to point to external JARs using appropriate relative paths:

~~~text
Main-Class: demo.app.Main
Class-Path: lib/commons-lang3-3.17.0.jar
~~~

When those JARs are placed at the matching relative location next to the main JAR, **`java -jar`** can load the listed dependencies. However:

- The JARs remain separate files, not "embedded" inside the thin JAR.
- Paths in the manifest must match the release layout.
- Copying only `app.jar` will not carry the libraries along.
- If a library changes name or version, both layout and manifest must be updated.
- Do not use manifest `Class-Path` as a substitute for controlled release/distribution management.

In this lab, the thin JAR declares only **`Main-Class`**, so running the thin JAR requires **`java -cp`** or a generated start script.

## 4. The Java Plugin and Default Behavior of the `jar` Task

With:

~~~groovy
plugins {
    id 'java'
}
~~~

Gradle creates **`sourceSets.main`**, **`compileJava`**, **`processResources`**, **`classes`**, **`jar`**, **`assemble`**, **`check`**, **`build`**, and the Java ecosystem configurations.

The **`jar`** task typically takes:

~~~groovy
from(sourceSets.main.output)
~~~

to package:

- Compiled Java bytecode in **`build/classes/java/main`**.
- Processed resources in **`build/resources/main`**.
- Configured manifest and metadata.

The **`jar` task does not automatically unzip every JAR from `runtimeClasspath`**. That is intentional Java plugin design, not a bug.

### 4.1. A Binary JAR Differs from a Sources JAR or Test JAR

- **`jar`**: archive of **`main`** classes and resources.
- **`sourcesJar`** (when enabled via **`java.withSourcesJar()`**): source archive for IDEs and readers.
- **`javadocJar`** (when enabled): API documentation archive.
- **`test`**: runs tests; test class outputs do not enter the main JAR by default.
- **`shadowJar`**: task provided by the Shadow plugin to bundle selected runtime dependencies.

Never include **`src/test/java`** or **`build/classes/java/test`** in a production JAR just to make a fat JAR "complete." Test dependencies and fixtures may not be licensed for distribution or may contain internal data.

### 4.2. `java-library` vs. `application` Purposes

A **`java-library`** project usually publishes a thin JAR alongside Gradle Module Metadata/POM describing dependencies so **consumers resolve** the right graph and variants themselves.

An **`application`** project may need an easy execution mechanism for end users. Common choices:

- **`application` plugin + `installDist`/`distZip`**: thin JAR plus separate runtime JARs.
- **Shadow plugin + `shadowJar`**: a single executable fat JAR.
- **`jpackage`/`jlink`**: builds specialized runtimes/distributions when needed.
- **Container image**: packages the application with appropriate layers/runtime.

Do not apply an application fat-JAR strategy blindly to every published library without considering consumer classpaths and dependency metadata.

## 5. Understanding the Dependency Graph Before Packaging

Configurations from the Java/Java Library plugins separate dependencies by role.

| Configuration | On main compile classpath? | On main runtime classpath? | Should be bundled in fat JAR? |
| --- | --- | --- | --- |
| **`implementation`** | Yes | Yes | Usually yes, unless intentionally externalized |
| **`api`** (`java-library`) | Yes | Yes | May be needed, though library publishing must review API contract |
| **`runtimeOnly`** | Not necessarily for compile | Yes | Usually yes, if genuinely needed at runtime |
| **`compileOnly`** | Yes | No | **Not by default**, as another runtime host is expected to provide it |
| **`annotationProcessor`** | Used for compiler processor path | Not by default | **No** if used only to generate source |
| **`testImplementation`** | Test source set only | Test runtime only | **No** in production fat JAR |
| **`testRuntimeOnly`** | No | Test runtime only | **No** |
| **`runtimeClasspath`** | Resolvable result, not a declaration scope | Is the runtime classpath | Shadow pulls dependencies from here by default |

Example:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    runtimeOnly 'com.example:provider:1.0'
    compileOnly 'com.example:server-api:1.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
~~~

The three coordinates prefixed **`com.example`** are illustrative only and are not used in the runnable lab. The key takeaway: **`runtimeClasspath`** normally comprises `implementation` + `runtimeOnly` + transitive runtime dependencies, and **excludes** compiler-only and test-only dependencies.

### 5.1. Requested Version vs. Resolved Version

A dependency declaration such as:

~~~groovy
implementation 'org.apache.commons:commons-lang3:3.17.0'
~~~

expresses a **requested coordinate**. Gradle resolves the graph according to version constraints, platforms/BOMs, conflict resolution, and variant attributes. In complex graphs, the **final selected version** may differ from the requested version.

Before packaging, inspect:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-lang3
~~~

Do not guess which JARs actually enter the fat JAR simply by reading handwritten dependency declarations. Shadow processes artifacts **already resolved** from the appropriate configuration.

### 5.2. Transitive Dependencies

Library A may require B and C at runtime. Even if you only write **`implementation(A)`**, **`runtimeClasspath`** can contain A, B, and C per metadata. If you manually copy only `A.jar` into a distribution, B or C will be missing.

A fat JAR plugin should consume the **resolved runtime dependency graph**, rather than trying to infer dependencies by scanning three coordinate strings in `build.gradle`. At the same time, control exclusions and conflicts: a proper fat JAR is not "zip everything inside `~/.gradle/caches`."

### 5.3. Selecting the Right Dependency Variant

Gradle selects variants based on **usage**, **Java target version**, **capabilities**, and other attributes. When resolving **`runtimeClasspath`**, Gradle normally selects the appropriate runtime variant rather than picking an arbitrary API variant.

If a producer publishes multiple variants, do not bypass dependency resolution by grabbing an artifact by arbitrary filename from cache; you risk bundling the wrong binary or runtime dependencies.

### 5.4. BOM/Platform and Lockfiles

A version catalog unifies dependency declarations, yet does not freeze every resolved version to an immutable value. You can use:

- **`platform(...)`** or a BOM to align version families.
- Dependency constraints to establish min/require/strict bounds.
- Dependency locking to control resolved versions.
- Dependency verification to validate artifact checksums/signatures.
- Repository policies to restrict dependency sources.
- SBOM/scanning policies to track bundled components.

A fat JAR does not eliminate those needs; on the contrary, once multiple libraries are merged into one archive, tracing the provenance of every component becomes even more critical.

## 6. Thin JAR: The Default Choice for Libraries and Many Applications

### 6.1. Advantages

- Smaller build outputs and faster incremental builds when only project code changes.
- Avoids flattening resources and `ServiceLoader` metadata across dependencies.
- Consumers resolve versions and capabilities via Gradle Module Metadata/POM.
- Dependency JARs can be organized into separate layers or cached independently.
- Clear boundary between team-authored artifacts and third-party libraries.
- No need to rewrite classes or resource paths.

### 6.2. Drawbacks

- Deploying to a new environment requires bringing along all runtime dependencies.
- Launching manually with **`java -cp`** is error-prone across Windows and Linux.
- Manifest **`Main-Class`** is insufficient when the runtime classpath is missing.
- Dependency graph compatibility must be managed at deployment time, not just compile time.
- End users unfamiliar with Java may prefer a ZIP with launch scripts over many loose JARs.

### 6.3. When to Prefer a Thin JAR

- Publishing a **Java library** so Gradle/Maven consumers manage dependencies.
- Running an application via the Application plugin's **`installDist`/`distZip`**.
- Containerized applications with separate dependency layers to leverage caching.
- Runtimes where an application server or plugin host provides certain APIs, requiring accurate **`compileOnly`/provided** management.
- Environments needing platform metadata/variants and flexible dependency management.

### 6.4. Running a Thin JAR via Classpath

Example layout:

~~~text
release/
├── app.jar
└── lib/
    ├── commons-lang3-3.17.0.jar
    └── another-dependency.jar
~~~

On Linux/macOS:

~~~bash
java -cp "release/app.jar:release/lib/*" demo.app.Main
~~~

On Windows PowerShell:

~~~powershell
java -cp "release\app.jar;release\lib\*" demo.app.Main
~~~

**Classpath separators differ:** colon **:** on Linux/macOS, semicolon **;** on Windows. The Java launcher's **`*`** wildcard expands JARs directly inside a directory; it does not recurse into subdirectories.

**Do not drop a JAR in an arbitrary location and expect the runtime to find it automatically.** A class must reside in a JAR or directory that actually appears on the effective classpath or module path.

## 7. Application Plugin: Thin JAR Plus a Full Dependency Distribution

With:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.app.Main'
}
~~~

The Application plugin applies the Java plugin and provides:

- **`run`**: `JavaExec` task using `runtimeClasspath` to run the application during development.
- **`startScripts`**: generates OS-specific launch scripts.
- **`installDist`**: stages an application distribution in **`build/install/`**.
- **`distZip`**, **`distTar`**: build distribution archives.
- **`application`** extension: configures `mainClass`, default JVM args, executable name, and other options.

A typical distribution:

~~~text
build/install/packaging-lab/
├── bin/
│   ├── packaging-lab
│   └── packaging-lab.bat
└── lib/
    ├── packaging-lab-1.0.jar
    └── commons-lang3-3.17.0.jar
~~~

**This is not a fat JAR**: libraries sit **alongside** the main JAR in **`lib/`**. Scripts in `bin` assemble the classpath and launch `Main`, sparing users from typing **`java -cp`** manually.

### 7.1. When a Distribution Is Preferable to a Fat JAR

- Need launch scripts for both Windows and Unix.
- Want default JVM flags or extra app configs/files under **`src/dist`**.
- Need to inspect or update individual library JARs.
- Want each JAR kept intact without resource-merge conflicts.
- Operating CI/CD artifact ZIP/TAR pipelines with stable names and layouts.

A standard Application plugin distribution also **does not package a JRE/JDK**. If a bundled runtime is required, use `jlink`/`jpackage` or an appropriate container/runtime image.

### 7.2. The `run` Task Does Not Verify Standalone Thin JAR Execution

Running:

~~~bash
./gradlew run
~~~

uses Gradle's resolved classpath, so the app works even though **`jar`** contains no dependencies. Do not assume **`java -jar build/libs/app.jar`** will succeed merely because **`./gradlew run`** passed.

To verify a deployable artifact, you must test the **release layout** or delivered JAR with the actual launcher.

## 8. Fat/Uber JAR: One File Containing Selected Runtime Libraries

A fat JAR merges application classes/resources together with libraries from the runtime dependency graph into a single new JAR.

Example:

~~~text
packaging-lab-1.0-all.jar
├── META-INF/MANIFEST.MF
├── demo/app/Main.class
├── demo/app/TextFormatter.class
├── org/apache/commons/lang3/StringUtils.class
├── org/apache/commons/lang3/... (other classes)
└── selected resources/metadata from dependencies
~~~

If the manifest includes **`Main-Class: demo.app.Main`**, the command:

~~~bash
java -jar build/libs/packaging-lab-1.0-all.jar
~~~

can run without carrying a separate `commons-lang3.jar` file. A compatible JDK/Java runtime must still be present.

### 8.1. Advantages

- Single-JAR delivery for CLIs and small services.
- Easy to identify one artifact with a single checksum for a release.
- Avoids forgetting to copy external runtime JARs in many cases.
- Convenient for environments that already have a Java runtime and want **`java -jar`**.
- Can relocate certain dependency packages to resolve conflicts when using an appropriate plugin.

### 8.2. Limitations

- Larger archive; rebuilds may rewrite the whole file when one dependency changes.
- Colliding class/resource paths can cause errors or silent data loss if excluded improperly.
- `ServiceLoader`, logging configs, Spring metadata, and signature files require deliberate handling.
- JPMS/module descriptors and multi-release JARs may behave differently after merging.
- Libraries loading classes via reflection or `ServiceLoader` break easily if minimized or relocated carelessly.
- License notices, SBOMs, provenance, and vulnerability scanning are harder to audit from a single artifact file alone.
- **A fat JAR does not replace the OS, JRE, native binaries, or external services.**

### 8.3. Shadow Plugin for Modern Gradle

The modern primary plugin uses ID:

~~~groovy
plugins {
    id 'com.gradleup.shadow' version '9.6.1'
}
~~~

Shadow previously used the ID **`com.github.johnrengelman.shadow`**. For modern projects, prefer **`com.gradleup.shadow`**, maintained by GradleUp.

**Version 9.6.1** is the release verified on the Gradle Plugin Portal in July 2026. Shadow 9.5+ requires at least Gradle **9.2** and Java **17+** to run the plugin per the compatibility matrix; the lab needs a Wrapper and JDK meeting this requirement. Do not assume this Shadow version runs on older Gradle 7/8 builds; if a project uses an older Wrapper, select a tested compatible plugin version.

### 8.4. Tasks Provided by Shadow

With the Java/Application plugin, Shadow typically creates:

- **`shadowJar`**: archive containing main classes/resources and dependencies from `runtimeClasspath`, default classifier **`all`**.
- **`shadow`** dependency configuration for dependencies **not merged** into the fat JAR yet required at runtime.
- **`runShadow`** when combined with the Application plugin.
- **`shadowDistZip`**, **`shadowDistTar`**, **`installShadowDist`**, and start scripts for distributions using the shadowed JAR.
- Publication/component/variant integration for Shadow, requiring explicit publishing configuration when used.

**Do not mistake** **`shadowJar`** for a built-in Gradle core Java plugin task; it appears only when the Shadow plugin is resolved and applied.

## 9. Preparing a Runnable Java 17 Lab

The lab features a Java application using **Apache Commons Lang** at runtime. We will build:

1. A **Thin JAR** from the **`jar`** task.
2. A **`runtime-libs` directory** copying resolved runtime JARs for thin execution.
3. An **Application distribution** with separate scripts + libs.
4. A **Fat JAR** from **`shadowJar`**.
5. **JUnit tests** proving the code works with the real dependency.
6. Standalone **`javac`/`java`** runs to verify the classpath outside Gradle.

### 9.1. Project Structure

~~~text
packaging-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/...
└── src/
    ├── main/
    │   └── java/demo/app/
    │       ├── TextFormatter.java
    │       └── Main.java
    └── test/
        └── java/demo/app/
            └── TextFormatterTest.java
~~~

The Wrapper files must be generated once using a **compatible** installed Gradle CLI and committed to the repo. If no Wrapper exists yet, run **`gradle wrapper`** with a Gradle version satisfying Shadow 9.6.1, then use **`./gradlew`** / **`.\gradlew.bat`**.

All Java files in the example use **Java 17** with proper packages/paths; the project needs Internet access or a mirror/cache containing Apache Commons Lang, JUnit Jupiter, and the Shadow plugin.

### 9.2. `settings.gradle`

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'packaging-lab'
~~~

**`pluginManagement`** defines where to resolve the Shadow plugin. **`dependencyResolutionManagement`** defines where to resolve the Commons/JUnit libraries. These are two distinct scopes.

**`RepositoriesMode.FAIL_ON_PROJECT_REPOS`** is a demo policy: `build.gradle` will not add repositories on its own. In enterprises with internal mirrors, use the approved repository per policy instead of bypassing authentication or proxies.

### 9.3. `build.gradle` — Complete Configuration

~~~groovy
plugins {
    id 'application'
    id 'com.gradleup.shadow' version '9.6.1'
}

group = 'demo'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'

    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

// Main-Class must be set to test java -jar on both thin JAR and fat JAR.
tasks.named('jar', Jar) {
    manifest {
        attributes 'Main-Class': 'demo.app.Main'
    }
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

// Copy individual runtime JARs to test the thin JAR classpath.
tasks.register('copyRuntimeDeps', Copy) {
    group = 'distribution'
    description = 'Copy resolved runtime dependencies'
    from(configurations.runtimeClasspath)
    into(layout.buildDirectory.dir('runtime-libs'))
}

// Keep archive outputs consistent with stable timestamps and file ordering.
tasks.withType(
        org.gradle.api.tasks.bundling.AbstractArchiveTask
    ).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

**Important notes:** the lab does not configure **`shadowJar`** manually because Shadow creates the task with classifier **`all`**, takes **`main` output**, and bundles **`runtimeClasspath`**. With the Application plugin, Shadow configures **`Main-Class`** on the fat JAR; the `jar` task also declares the manifest here for transparent comparison.

**`tasks.named('jar', Jar)`** only adds the manifest and does not turn the thin JAR into a fat JAR. **`copyRuntimeDeps`** is an auxiliary task to stage library JARs when running the thin JAR manually; it does not run automatically whenever `jar` is built unless requested.

**`testImplementation`** does not appear in main `runtimeClasspath`, so JUnit is not bundled into the production application fat JAR. If you see **`org/junit/`** classes inside a production artifact, inspect dependency scopes or modified Shadow configurations.

### 9.4. `src/main/java/demo/app/TextFormatter.java`

~~~java
package demo.app;

import org.apache.commons.lang3.StringUtils;

public final class TextFormatter {
    private TextFormatter() {
    }

    public static String greeting(String raw) {
        if (StringUtils.isBlank(raw)) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }
        String normalized =
                StringUtils.capitalize(StringUtils.trim(raw));

        return "Hello, " + normalized + "!";
    }
}
~~~

**`TextFormatter`** references **`org.apache.commons.lang3.StringUtils`**, a class from an external library JAR. This creates a real test: if the library is absent from the classpath, the program fails; if Shadow bundles the library successfully, the fat JAR runs standalone.

### 9.5. `src/main/java/demo/app/Main.java`

~~~java
package demo.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "MESSAGE=" +
                TextFormatter.greeting("  gradle  "));
    }
}
~~~

The input has spaces and lowercase letters; **`StringUtils.trim`** and **`StringUtils.capitalize`** produce **`Gradle`**.

**Exact stdout from `Main`:**

~~~text
MESSAGE=Hello, Gradle!
~~~

### 9.6. `src/test/java/demo/app/TextFormatterTest.java`

~~~java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TextFormatterTest {
    @Test
    void greetsNormalizedName() {
        assertEquals(
                "Hello, Gradle!",
                TextFormatter.greeting("  gradle  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> TextFormatter.greeting("  "));
    }
}
~~~

Both JUnit tests are expected to pass. This is test code in the **`test`** source set, not code packaged into the production thin/fat JAR.

### 9.7. Where Do the Dependencies Go?

From `build.gradle`:

- **Commons Lang 3.17.0** is in **`implementation`**, needed for `main` compile and runtime.
- **JUnit Jupiter 5.11.4** is in **`testImplementation`**, used for test compilation/execution.
- **JUnit Platform Launcher 1.11.4** is in **`testRuntimeOnly`**, used by the `Test` task.
- **Shadow plugin 9.6.1** is a Gradle build plugin, **not a Java application dependency**, and should never appear inside the deployable JAR.
- **Gradle distribution/JDK** supports the build and **is not automatically packaged into the fat JAR**.

## 10. Running the Lab: Comparing Real Artifacts

### 10.1. Linux/macOS

~~~bash
./gradlew --version
./gradlew clean test
./gradlew jar
./gradlew copyRuntimeDeps
./gradlew shadowJar
./gradlew installDist
./gradlew installShadowDist
./gradlew -q run
./gradlew -q runShadow
~~~

**Both `run` and `runShadow` are expected to print Java `Main`'s stdout line:**

~~~text
MESSAGE=Hello, Gradle!
~~~

Gradle may print task logs, warnings, or daemon information; the block above is strictly what `Main` prints to stdout.

After **`jar`** and **`shadowJar`**:

~~~text
build/libs/packaging-lab-1.0.jar
build/libs/packaging-lab-1.0-all.jar
~~~

Filenames derive from **`rootProject.name=packaging-lab`**, **`version=1.0`**, and Shadow's default classifier **`all`**. If a project changes `archiveBaseName`/version/classifier, actual filenames will differ.

After **`copyRuntimeDeps`**:

~~~text
build/runtime-libs/commons-lang3-3.17.0.jar
~~~

This is the expected path from the current dependency, not the source where Shadow pulls JARs: Shadow resolves **`runtimeClasspath`** directly by default.

### 10.2. Thin JAR: `java -cp` with Dependencies

~~~bash
java -cp \
  "build/libs/packaging-lab-1.0.jar:build/runtime-libs/*" \
  demo.app.Main
~~~

Stdout:

~~~text
MESSAGE=Hello, Gradle!
~~~

The classpath includes both **`app.jar`** and **`commons-lang3.jar`**, so the JVM finds **`StringUtils`**.

### 10.3. Thin JAR: Standalone `java -jar` Typically Fails

With this lab, the command:

~~~bash
java -jar build/libs/packaging-lab-1.0.jar
~~~

**is expected not to succeed**: the manifest has `Main-Class` yet Commons Lang is missing from the classpath, and the lab does not declare a manifest `Class-Path`. Java may throw **`NoClassDefFoundError: org/apache/commons/lang3/StringUtils`** or an equivalent class-loading failure at execution time.

This is an **intentional failure test to understand thin JARs**, not a recommended deployment method. Do not "fix" it by copying third-party sources into **`src/main/java`**.

### 10.4. Fat JAR: Single-File `java -jar`

~~~bash
java -jar build/libs/packaging-lab-1.0-all.jar
~~~

Stdout:

~~~text
MESSAGE=Hello, Gradle!
~~~

This command does not supply **`build/runtime-libs`** because Shadow already bundled Commons classes. It still requires a compatible Java runtime on the target machine.

### 10.5. Inspecting Contents with `jar tf`

~~~bash
jar tf build/libs/packaging-lab-1.0.jar
jar tf build/libs/packaging-lab-1.0-all.jar
~~~

Instead of comparing total entry counts in exact order (which can vary), search for key classes:

~~~bash
jar tf build/libs/packaging-lab-1.0.jar \
  | grep 'demo/app/Main.class'

jar tf build/libs/packaging-lab-1.0-all.jar \
  | grep 'org/apache/commons/lang3/StringUtils.class'
~~~

For a valid lab build:

- **Thin JAR** contains **`demo/app/Main.class`** and **`demo/app/TextFormatter.class`**.
- **Thin JAR does not contain** **`org/apache/commons/lang3/StringUtils.class`**.
- **Fat JAR** contains both application classes and Commons Lang classes.
- No JUnit test classes should appear in production artifacts.

A large fat JAR does not automatically mean it is correct: **verify the classes, services, and resources** the application actually needs, not just file size.

### 10.6. Inspecting the Manifest

~~~bash
unzip -p build/libs/packaging-lab-1.0.jar \
  META-INF/MANIFEST.MF

unzip -p build/libs/packaging-lab-1.0-all.jar \
  META-INF/MANIFEST.MF
~~~

Both may show **`Main-Class: demo.app.Main`**, yet only the fat JAR has bundled Commons classes. If `unzip` is unavailable, run **`jar xf`** in a temporary inspection directory and read the manifest.

### 10.7. Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean test
.\gradlew.bat jar copyRuntimeDeps shadowJar
.\gradlew.bat installDist installShadowDist
.\gradlew.bat -q run
.\gradlew.bat -q runShadow

java -cp "build\libs\packaging-lab-1.0.jar;build\runtime-libs\*" demo.app.Main
java -jar build\libs\packaging-lab-1.0-all.jar
~~~

Stdout of the app invocations:

~~~text
MESSAGE=Hello, Gradle!
~~~

Inspecting fat JAR classes:

~~~powershell
jar tf build\libs\packaging-lab-1.0-all.jar |
  Select-String 'org/apache/commons/lang3/StringUtils.class'
~~~

The **classpath separator** is **`;`** on Windows, not **`:`** as on Unix.

### 10.8. Running Application Distributions

After running:

~~~bash
./gradlew installDist
~~~

on Unix:

~~~bash
./build/install/packaging-lab/bin/packaging-lab
~~~

On Windows:

~~~powershell
.\build\install\packaging-lab\bin\packaging-lab.bat
~~~

Similarly, **`installShadowDist`** creates a distribution based on the fat JAR and dedicated scripts. Shadow docs describe staging at:

~~~text
build/install/packaging-lab-shadow/
~~~

So on Unix you can run:

~~~bash
./build/install/packaging-lab-shadow/bin/packaging-lab
~~~

Before releasing, download and test the ZIP/TAR in a clean environment rather than running only from the build directory where a Gradle cache already exists. Start scripts generated by the distribution plugin vary paths and configs based on OS, plugin version, and application name.

## 11. Standalone Java 17 Compilation to Understand the Classpath

You can verify Java sources without **`compileJava`**, yet the Commons Lang JAR is still required because `TextFormatter` imports an external class.

After:

~~~bash
./gradlew copyRuntimeDeps
~~~

on Linux/macOS:

~~~bash
mkdir -p out

javac --release 17 \
  -cp "build/runtime-libs/*" \
  -d out \
  src/main/java/demo/app/TextFormatter.java \
  src/main/java/demo/app/Main.java

java -cp "out:build/runtime-libs/*" demo.app.Main
~~~

Stdout:

~~~text
MESSAGE=Hello, Gradle!
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat copyRuntimeDeps
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -cp "build\runtime-libs\*" -d out src\main\java\demo\app\TextFormatter.java src\main\java\demo\app\Main.java

java -cp "out;build\runtime-libs\*" demo.app.Main
~~~

**What this verifies:**

- The Java 17 compiler understands the source code and external dependency API.
- The JVM runs `Main` properly when Commons Lang is on the classpath.
- Removing the JAR from the `javac` classpath produces **`package org.apache.commons.lang3 does not exist`**.
- Removing the JAR only from the runtime classpath lets Java compile, yet fails when executing `TextFormatter`.

**What manual `javac`/`java` does not verify:** Gradle tasks, Shadow merging/resource handling, default manifests, distributions, the JUnit `Test` task, and CI artifacts. Run the Gradle Wrapper to verify those.

## 12. Which Dependencies Does Shadow Bundle by Default?

Per the Shadow Java plugin model:

- **`shadowJar`** takes **`sourceSets.main.output`** and libraries in **`runtimeClasspath`**.
- **`runtimeClasspath`** holds the application's runtime dependencies, including resolved `implementation` and `runtimeOnly` graphs.
- A configuration named **`shadow`** is created to declare dependencies that are **not merged** into the Shadow JAR.
- Shadow integrates with the Application plugin and publication model.

### 12.1. Intentionally Keeping Dependencies External

Illustrative example:

~~~groovy
dependencies {
    shadow 'com.example:provided-runtime:1.0'
}
~~~

The **`com.example`** coordinate here is illustrative **without a real artifact**; do not add it to the runnable lab. Per Shadow documentation, dependencies declared in the **`shadow`** configuration are treated as runtime dependencies **excluded from bundling**, and may be listed in the shadowed JAR's manifest `Class-Path` where appropriate.

If you use this mechanism, the deployer **must still supply** the external JAR at the path expected by the manifest/runtime. A filename ending in **`-all.jar`** does not guarantee it is completely self-contained if you intentionally externalized some dependencies.

### 12.2. `compileOnly` Does Not Automatically Become a Runtime Dependency

A library declared solely as **`compileOnly`** is typically an API provided by a container or runtime host. A fat JAR built from `runtimeClasspath` does not automatically include it. If you deploy the fat JAR to an environment **that does not provide that API**, class-loading errors will occur.

Decide clearly whether **provided-by-runtime** is a real contract or simply the wrong dependency scope. Do not blindly move every `compileOnly` dependency into the fat JAR just to silence errors—doing so can break container classloader isolation.

### 12.3. Test Dependencies Do Not Belong in Production

Do not use **`configurations.testRuntimeClasspath`** as a bundle source for the application. It can pull JUnit, mocks, fake servers, or test fixtures into the deployed artifact. The proper source is the **`main`** runtime classpath or an intentionally configured runtime configuration.

### 12.4. External Native Libraries

A Java library may rely on JNI/native `.so`/`.dll`/`.dylib` files. Bundling Java classes into a fat JAR does not automatically guarantee native libraries can be loaded via **`System.loadLibrary`**, especially when native binaries depend on OS/CPU. Plan platform-specific release packaging, extraction strategies, or an appropriate runtime image/container.

## 13. Why You Should Not Blindly `zipTree` `runtimeClasspath`

A snippet commonly found online:

~~~groovy
tasks.register('fatJar', Jar) {
    archiveClassifier.set('all')
    from(sourceSets.main.output)
    from {
        configurations.runtimeClasspath.collect {
            it.isDirectory() ? it : zipTree(it)
        }
    }
}
~~~

This is an **illustrative anti-pattern**, not something applied in the lab. It can produce a basic JAR for a tiny demo, yet carries significant drawbacks:

1. Resolves/iterates `runtimeClasspath` depending on configuration style, which can slow configuration.
2. Provides no comprehensive policy for merging resources or service descriptors.
3. Easily causes duplicate entries under **`META-INF/`**.
4. Original signature files can become invalid once classes are merged.
5. Can lose license notices, multi-release metadata, or specialized layouts.
6. Does not configure dependency publication metadata accurately.
7. Does not recognize reflective usages to avoid stripping classes if later minimized.
8. Easy to confuse **`main` output** with test output.
9. Can hinder build cacheability and reproducibility if file writing is unstable.

This is not an argument that **`zipTree`** is always forbidden. If you strictly control every JAR and all edge cases, a custom task can suffice. For real applications with multiple dependencies, use Shadow or a dedicated tool and test the output.

## 14. Resource Collisions, `ServiceLoader`, and `META-INF/services`

When merging multiple JARs into one, the same entry path can appear across multiple libraries.

For example:

~~~text
library-a.jar:
  META-INF/services/javax.annotation.processing.Processor
  META-INF/LICENSE

library-b.jar:
  META-INF/services/javax.annotation.processing.Processor
  META-INF/LICENSE
~~~

If a fat JAR keeps only the first resource, the provider list in **`META-INF/services/...`** from the second library can be lost. If both duplicate entries are written indiscriminately, runtime resource loading can behave inconsistently.

### 14.1. `ServiceLoader` Uses Text-Based Metadata

Java **`ServiceLoader`** discovers provider implementations through **`META-INF/services/<fully-qualified-service-interface>`**. Each file lists provider class names line by line. When multiple dependencies contribute providers for the same service, you must **merge service descriptors** instead of merely excluding the second file.

Shadow provides **`mergeServiceFiles()`**:

~~~groovy
tasks.named('shadowJar') {
    mergeServiceFiles()
}
~~~

**This snippet is a supplementary illustration**; the Commons Lang lab does not require `ServiceLoader` merging. Do not turn on a transformer blindly just because you are building a fat JAR without knowing which resources need merging.

### 14.2. Duplicates Strategy Can Block Transformers

Shadow documentation notes a default of **`DuplicatesStrategy.EXCLUDE`** and warns that duplicate filtering may happen **before** transformers run. Consequently, writing **`mergeServiceFiles()`** while still dropping duplicate descriptor entries can lose providers.

A controlled configuration, **only when merging service descriptors is needed**, is:

~~~groovy
tasks.named('shadowJar') {
    duplicatesStrategy = DuplicatesStrategy.INCLUDE
    mergeServiceFiles()

    filesNotMatching('META-INF/services/**') {
        duplicatesStrategy = DuplicatesStrategy.EXCLUDE
    }
}
~~~

This is an **illustrative pattern** derived from principles in Shadow docs and is not in the lab's `build.gradle` since the lab needs no service merging. It lets service descriptors reach the transformer while excluding duplicates elsewhere, though **`EXCLUDE` does not prove remaining files can be dropped safely without affecting behavior**.

Shadow docs warn that **`filesMatching`/`filesNotMatching`/`eachFile`** can disable output caching on `ShadowJar`, so weigh merging strategy against build performance. For Spring or Log4j2, dedicated transformers may be necessary beyond generic service merging.

### 14.3. `META-INF/LICENSE` and `NOTICE`

Libraries often include **`LICENSE`**, **`NOTICE`**, attributions, or other metadata. Two identically named files do not necessarily have identical contents. Silently excluding one copy can omit required license disclosures.

**Dependency packaging is both a legal and technical responsibility**, not merely "having runnable classes." When creating a fat JAR, review license obligations and establish a process for merging/attaching notices, SBOMs, and third-party library inventories.

## 15. Class Collisions, Shading, and Relocation

### 15.1. Identical Fully Qualified Class Names

Suppose two dependencies both contain:

~~~text
com/example/util/Helper.class
~~~

In a thin distribution, the classloader loads whichever appears first on the classpath, creating order-dependent behavior. In a fat JAR, two entries targeting the same path require a policy; `EXCLUDE` on a class can mask a version conflict and break code expecting the API of the other version.

Best first steps to resolve this:

1. Inspect the dependency graph and version selection.
2. Upgrade or align versions to obtain a compatible set.
3. Use dependency constraints or a platform.
4. Remove unnecessary dependencies.
5. If two incompatible versions of a package must coexist in the same runtime, consider **relocation**.

### 15.2. Relocation Renames Packages to Reduce Conflicts

Shadow can move a dependency's package into a private namespace. Example **for illustration only; do not add to the runnable lab**:

~~~groovy
tasks.named('shadowJar') {
    relocate(
        'org.apache.commons.lang3',
        'demo.shaded.commons.lang3')
}
~~~

The relocated output contains classes under **`demo/shaded/commons/lang3/`**. Shadow attempts to rewrite affected references in bytecode and resources per the plugin's mechanisms.

**Do not relocate every dependency out of habit.** Reflection via hardcoded class names, serialization, resource lookups, `ServiceLoader`, JNI, XML configs, or public APIs can break. For a published library, exposing relocated classes can lock consumers into an unintended API.

### 15.3. Shaded Library vs. Executable Application

A fat JAR meant to **run an application** is typically the sole entry point, with little concern over consumers "importing" bundled packages.

A **library JAR** placed onto a consumer's classpath has different requirements:

- Dependency metadata and API variants must be accurate.
- Bundling without relocation easily causes duplicate classpath collisions.
- With relocation, public APIs and reflection must be thoroughly tested.
- Both thin and shaded variants can be published if explicit capabilities/artifacts let consumers choose.
- Never publish a fat library as if it were a regular thin component without checking POM and Gradle Module Metadata.

In the vast majority of **shared Java library** cases, a thin JAR with accurate dependency metadata is the safer choice.

## 16. Caution with `minimize()` and Dynamic Dependencies

Shadow supports:

~~~groovy
tasks.named('shadowJar') {
    minimize()
}
~~~

**This is an advanced option not used in the base lab.** It attempts to strip unused dependency classes to shrink the fat JAR. However, static bytecode analysis may miss usages via:

- **`Class.forName(...)`** or reflection.
- **`ServiceLoader`**.
- Dependency injection or framework scanning.
- Serialization/deserialization.
- JNI or plugin loading.
- Resource-based class names.
- Classes loaded dynamically from user configuration.

If a stripped class is needed only at runtime, the app might pass a tiny smoke test and crash on an uncommon production code path.

### 16.1. When Can `minimize()` Be Used?

- Comprehensive integration tests exist covering dynamic code paths.
- Allowlists/exclusions are configured for libraries using reflection or services.
- Runtime smoke tests run against the fat JAR after minimization.
- SBOM/artifact contents are compared before and after.
- Support code loaded conditionally by configuration is preserved.

Never treat "smaller JAR" as more important than correctness, security, and debuggability.

## 17. Signed JARs, JPMS, and Multi-Release JARs

### 17.1. Signed JARs

A dependency JAR may contain signatures under **`META-INF/*.SF`**, **`META-INF/*.RSA`**, **`META-INF/*.DSA`**, and related metadata. Unpacking and merging classes/resources alters archive contents, rendering original signatures invalid.

Shadow has default policies to exclude certain signature/index entries when creating a shadow JAR. That **does not mean** the new fat JAR is signed or retains the signature authenticity of bundled dependencies. If your organization requires artifact signing, sign the final packaged artifact in the release pipeline and manage checksums, dependency verification, and provenance separately.

### 17.2. Java Platform Module System

Many JARs include **`module-info.class`** describing JPMS modules. Merging multiple module descriptors into one JAR is not trivial because:

- Modules have distinct names and packages.
- `exports`, `requires`, and `opens` carry strict semantics.
- Split packages may arise.
- Service bindings involve module declarations.

Fat JARs generally fit **classpath-based applications** better than trying to merge multiple Java modules and expecting one valid JPMS module. If a project relies heavily on JPMS, consider keeping thin JARs on the module path, **`jlink`**, or packaging mechanisms that preserve module semantics.

### 17.3. Multi-Release JARs

Some libraries include:

~~~text
META-INF/versions/9/...
META-INF/versions/17/...
~~~

along with **`Multi-Release: true`** in the manifest. This JAR mechanism delivers Java-version-specific classes and resources.

When flattening/merging, preserve the manifest's multi-release attributes and compatible directory layout. Do not indiscriminately delete **`META-INF/versions/`** just to save space if a dependency relies on it. Shadow has options and logic for multi-release handling; test the resulting artifact on all target Java versions.

### 17.4. Java 17 Source Compilation Does Not Guarantee Every Dependency Runs on Java 17

Even when application code is compiled with Java 17, a fat JAR can include dependency bytecode compiled for a newer Java version. When the JVM loads that class, it can throw **`UnsupportedClassVersionError`**.

Verify compatibility across all runtime dependencies and toolchain targets. Pick dependency versions compatible with your target runtime rather than merely setting **`java.toolchain.languageVersion = 17`**.

## 18. Reproducibility, Checksums, and Artifact Provenance

### 18.1. Why Fat JARs Are Harder to Compare Than Thin JARs

A fat JAR can hold thousands of entries from many libraries, manifest metadata, timestamps, entry order, and resource transformers. If order or mtime differs between two builds from identical sources, the artifact checksum can change despite identical logic.

Gradle and Shadow support reproducible archive settings:

~~~groovy
tasks.withType(
        org.gradle.api.tasks.bundling.AbstractArchiveTask
    ).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

The lab already uses this configuration. It reduces variation from timestamps and file ordering, yet **does not guarantee byte-for-byte reproducibility when inputs, tool versions, network sources, or metadata are unpinned or nondeterministic**.

### 18.2. Hashing Artifacts

Linux/macOS:

~~~bash
sha256sum build/libs/packaging-lab-1.0.jar
sha256sum build/libs/packaging-lab-1.0-all.jar
~~~

Windows PowerShell:

~~~powershell
Get-FileHash build\libs\packaging-lab-1.0.jar -Algorithm SHA256
Get-FileHash build\libs\packaging-lab-1.0-all.jar -Algorithm SHA256
~~~

Checksums identify deployed binaries and compare artifacts, yet **do not prove dependencies are safe or signed by a trusted source**.

### 18.3. SBOM and Runtime Component Inventory

A fat JAR does not make dependencies disappear for licensing or vulnerability purposes. For supply-chain audits:

- Record the resolved dependency graph and versions.
- Generate an **SBOM** (such as CycloneDX or SPDX) using an approved tool.
- Audit licenses, notices, and vulnerability advisories.
- Record artifact digests, commit SHA, Gradle Wrapper, JDK, and build environment.
- If relocation alters package paths, retain mappings so vulnerability scanners/SBOMs still recognize original libraries.
- Maintain a patch/rebuild release policy when dependency CVEs are disclosed.

**A fat JAR is a bytecode delivery format**, not a security mechanism.

## 19. A Fat JAR Is Not a Container Image or Runtime Image

Related terms that are often confused:

| Artifact | What it contains | Consumer / Target |
| --- | --- | --- |
| **Thin JAR** | Project code/resources | JVM with external dependencies on the classpath |
| **Fat JAR** | Project code and bundled dependencies | Compatible JVM |
| **Application distribution** | Usually multiple JARs + launch scripts | Machine with a compatible JVM |
| **`jlink` runtime image** | Selected Java modules/JVM runtime, optionally with app modules | Target machine without needing a full JDK |
| **`jpackage` installer/app image** | App plus platform-specific runtime/launcher | End-user desktop/OS target |
| **Container image** | Layers containing runtime plus valid app/dependencies/config | Container runtime |
| **Native image** | Ahead-of-time compiled native executable | Target OS/CPU |

If the deployment environment already provides Java 17, a fat JAR can be the simplest option. If users must not need Java preinstalled, a fat JAR **is insufficient**; package a runtime or native executable suitable for your ecosystem.

### 19.1. Container Layering

If a Dockerfile simply copies a fat JAR that changes on every build, the application layer must be re-uploaded and invalidated even after a tiny Java class edit. A thin distribution can place dependencies in a stable layer and app classes in a frequently changing layer, improving caching.

Some containerization tools support layered JARs/images or optimized dependency layers. That does not mean every fat JAR is inefficient—layering strategies exist—so choose a deployment pipeline grounded in rebuild cadence and registry caching.

## 20. Choosing a Strategy by Use Case

### 20.1. Decision Table

| Scenario | Reasonable starting choice | Verification question |
| --- | --- | --- |
| Java library for Gradle/Maven consumers | **Thin JAR** | Do POM/Gradle Metadata reflect `api`/`runtime` dependencies accurately? |
| CLI downloaded as one file to run via `java -jar` | **Fat JAR** | Have class/resource/service merging been tested? |
| Java app installed on user machines | **Application distribution** | Are start scripts, JVM args, runtime libs, and JDK requirements clear? |
| Containerized microservice | Thin/layered distribution or fat JAR depending on toolchain | How do build cache, image size, CVE scanning, and startup behave? |
| App server providing Servlet API | Clear thin/`provided` API | Are `compileOnly`/`provided` and classloader contracts accurate? |
| Plugin/library hiding dependency conflicts | Controlled shade/relocate | Are public API, reflection, and service metadata unaffected? |
| JPMS modular app | Thin module path / `jlink` | Are module descriptors preserved and split packages avoided? |
| Desktop app without installing a JRE | `jpackage`/runtime image | Are OS/CPU distributions and signing designed? |
| Serverless Java runtime preinstalled | Fat JAR or layer-based package | How do limits, cold start, and external config/deps behave? |

### 20.2. Questions Before Choosing a Fat JAR

1. Does the artifact recipient have a compatible JVM?
2. Is a single deployable file strictly required, or is a ZIP/TAR acceptable?
3. Do dependencies use `ServiceLoader`/providers or duplicate `META-INF` resources?
4. Are libraries loaded via reflection, plugins, or classpath scanning?
5. Are there native libraries requiring per-OS/CPU bundling?
6. Is this a library published for other consumers, or an application deployed directly?
7. Who is responsible for updating bundled libraries when CVEs appear?
8. Where are licenses, `NOTICE`, SBOM, and provenance metadata maintained?
9. Are reproducible artifact checksums required?
10. Does CI run a smoke test **on the packaged JAR itself**, not just **`./gradlew run`**?

When the answers are unclear, default to **thin JAR / Application distribution** for libraries/apps, and switch to a fat JAR only when the operational benefits are clear.

## 21. Common Errors and Misconceptions

| Symptom / Misconception | Actual cause | Resolution |
| --- | --- | --- |
| **`java -jar app.jar`** throws `NoClassDefFoundError` | Thin JAR does not carry Commons/Jackson | Use `java -cp` with runtime libs, a distribution, or a fat JAR |
| **`Main-Class` not found** | Missing/wrong manifest or different entry-point package | Check `META-INF/MANIFEST.MF` and `mainClass` |
| **`java -cp`** fails on Windows | Used **`:`** instead of **`;`** | Use the OS-specific classpath separator |
| **`./gradlew run`** passes, yet `app.jar` fails | `run` uses Gradle's `runtimeClasspath` | Test the release artifact in a clean environment |
| **`shadowJar`** does not exist | Shadow plugin not applied or wrong ID/version | Use compatible `com.gradleup.shadow` |
| Shadow plugin fails to resolve | Missing plugin repo or Gradle/Java incompatibility | Check `pluginManagement`, Gradle Wrapper, and JDK |
| Fat JAR lacks JUnit | Test dependencies are not in main `runtimeClasspath` | Intended behavior for production |
| Fat JAR misses a `ServiceLoader` provider | `META-INF/services` excluded or merged improperly | Use transformer and matching duplicate strategy |
| Duplicate `LICENSE`/`NOTICE` | Multiple libraries share the same path | Design legal notice merging; do not drop blindly |
| `NoClassDefFoundError` when running fat JAR | Excluded/minimized/externalized runtime dependency | Inspect `runtimeClasspath`, Shadow config, and JAR contents |
| Class conflict still happens | Two libraries share the same FQCN | Resolve graph first; relocate carefully if needed |
| `UnsupportedClassVersionError` | Dependency/runtime bytecode requires a newer Java version | Align Java toolchain and dependency targets |
| `IllegalAccessError`/`InaccessibleObjectException` | JPMS/reflection boundaries | Do not "solve" by arbitrary JAR merging; check module path/`opens` |
| `java -jar` works, yet native load fails | Missing `.dll`/`.so` or OS mismatch | Package native binaries and loader properly |
| Fat JAR carries stale `META-INF` signatures | Merging invalidated original signatures | Handle signature metadata and re-sign final artifact if needed |
| App crashes only after `minimize()` | Dynamically loaded class was stripped | Exclude from minimization and expand integration tests |
| Shadow artifact missing from Maven repo | Building `shadowJar` does not auto-publish everything | Configure publications/components explicitly |
| Publishing fat library causes duplicate classes in consumers | Bundled dependencies without matching metadata/variants | Keep thin JAR or publish a dedicated shaded variant |
| Application distribution lacks a JDK | Standard distribution contains only libs/scripts | Use `jpackage`/`jlink`/container when a JRE is needed |
| Docker image is huge | Runtime/app layers unoptimized | Use layered dependencies and inspect image metrics |
| Checksum differs from identical source | Timestamps, entry order, or dynamic inputs | Enable reproducibility and pin tools/dependencies |
| CI scans one JAR without knowing its libraries | Fat JAR hides coordinate metadata | Generate an SBOM / resolved dependency list |
| File named `-all` still needs external files | `shadow` deps/config/JNI/runtime services live outside | Check manifest + deployment contract |
| **`compileOnly`** assumed to bundle automatically | `compileOnly` is excluded from `runtimeClasspath` by default | Verify provided runtime or fix dependency scope |
| License notices lost after shading | Unconditional `DuplicatesStrategy.EXCLUDE` | Review notices/attributions in the output |
| Shadow relocation breaks reflection | Runtime loads class by hardcoded name string | Test dynamic code paths and configure relocation/exclusions |

### 21.1. Debugging from Dependency Graph to Artifact

~~~text
Application fails to run after packaging?
               |
               v
1. Are you actually running the thin JAR or shadowed JAR?
               |
               v
2. Is Manifest Main-Class accurate?
               |
               v
3. Which versions/artifacts did runtimeClasspath resolve?
               |
               v
4. Are needed classes inside the JAR or external classpath?
               |
               v
5. Were META-INF/services or resources merged/excluded properly?
               |
               v
6. Are reflection, JPMS, multi-release, signed JARs, or JNI involved?
               |
               v
7. Are Gradle Wrapper, plugin version, and Java target compatible?
               |
               v
8. Has CI tested the exact artifact being deployed?
~~~

Useful tools:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-lang3

./gradlew jar shadowJar --info
./gradlew tasks --all

jar tf build/libs/packaging-lab-1.0.jar
jar tf build/libs/packaging-lab-1.0-all.jar

java -jar build/libs/packaging-lab-1.0-all.jar
~~~

Do not delete **`~/.gradle`** or reach for **`--refresh-dependencies`** as a knee-jerk reaction when a class is missing from a fat JAR. Inspect the real artifact and classpath, because clearing caches does not fix misconfigured dependency scopes or packaging rules.

## 22. CI: Verifying Outputs and Preserving the Right Artifacts

A pipeline should verify both **code** and the **deployable artifact**, rather than relying solely on `compileJava`.

Example Linux steps:

~~~bash
./gradlew --no-daemon clean test jar shadowJar copyRuntimeDeps installDist
java -jar build/libs/packaging-lab-1.0-all.jar
java -cp "build/libs/packaging-lab-1.0.jar:build/runtime-libs/*" demo.app.Main
jar tf build/libs/packaging-lab-1.0-all.jar \
  | grep 'org/apache/commons/lang3/StringUtils.class'
sha256sum build/libs/packaging-lab-1.0-all.jar
~~~

Main output from the two Java executions:

~~~text
MESSAGE=Hello, Gradle!
MESSAGE=Hello, Gradle!
~~~

In CI, you can add a shell assertion requiring exact stdout. For example:

~~~bash
actual="$(java -jar build/libs/packaging-lab-1.0-all.jar)"
test "$actual" = 'MESSAGE=Hello, Gradle!'
~~~

This is a **real smoke test on the packaged JAR**, unlike **`./gradlew run`**.

### 22.1. Illustrative GitHub Actions Example

~~~yaml
name: Java packaging

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Set up Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Build and verify artifacts
        run: |
          ./gradlew --no-daemon clean test jar shadowJar copyRuntimeDeps
          actual="$(java -jar build/libs/packaging-lab-1.0-all.jar)"
          test "$actual" = 'MESSAGE=Hello, Gradle!'

      - name: Upload JAR artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: packaging-artifacts
          path: |
            build/libs/*.jar
            build/reports/tests/**
            build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14
~~~

**Note:** this is a practice workflow; it does not automatically sign artifacts, publish releases, or replace your organization's supply-chain security policy. For official releases, publish only after tests and smoke validation pass and the artifact digest has been recorded.

### 22.2. Do Not Upload Dependency Secrets

If a CLI reads a config containing an API token, that file should not live in **`src/main/resources`** or be packaged into the JAR. Use runtime environment injection or a secret manager per policy. Upload only verified JARs and reports, and restrict access and retention.

### 22.3. Version Pinning

- Commit the Gradle Wrapper JAR/properties and verify the distribution.
- Pin a compatible Shadow plugin version.
- Pin or lock resolved runtime dependencies.
- Verify checksums of third-party artifacts when required by policy.
- Review dependency updates because a fat JAR can embed vulnerabilities from older libraries.
- Store the SBOM and release digest alongside the deployment.

## 23. Self-Practice Exercises

### Exercise 1 — Comparing JAR Contents

Build both the thin and fat JARs from the lab, then use **`jar tf`** to look for:

- **`demo/app/Main.class`**.
- **`demo/app/TextFormatter.class`**.
- **`org/apache/commons/lang3/StringUtils.class`**.
- **`org/junit/jupiter/api/Test.class`**.

Explain why the first three classes are expected inside the fat JAR while JUnit does not belong in the production runtime artifact.

### Exercise 2 — Intentional Classpath Failure

Run the thin JAR with **`java -jar`** and observe the error. Then run it with **`java -cp`** including **`build/runtime-libs/`**. Explain why the exact same `app.jar` fails in the first command and passes in the second.

### Exercise 3 — Application Distribution

Run:

~~~bash
./gradlew installDist
~~~

Open **`build/install/packaging-lab/`**. Inspect **`bin/`** and **`lib/`**. Why does **`lib/`** hold a separate Commons JAR while the application still launches easily via the script?

### Exercise 4 — Removing Commons Lang from Runtime

Temporarily change **`implementation`** to **`compileOnly`** for Commons Lang, rebuild thin and fat JARs. Why does compilation succeed while the fat JAR fails at runtime due to a missing class? Restore **`implementation`**.

### Exercise 5 — Changing Dependency Version

Update Commons Lang to another valid compatible version, then run **`dependencyInsight`**, **`shadowJar`**, **`jar tf`**, and the smoke test. The goal is to see that bundled dependencies reflect the **resolved artifact**, not a JAR copied manually from an old cache.

### Exercise 6 — Shadow Version Compatibility

Check **`./gradlew --version`** against the Shadow compatibility matrix. If the Wrapper is lower than the plugin requires, either upgrade the Wrapper in a controlled manner or pin a compatible Shadow version. Do not arbitrarily lower the Java target just to bypass a plugin compatibility error.

### Exercise 7 — `ServiceLoader`

Create two dependencies providing the same **`META-INF/services/<service-interface>`**, then compare how providers are discovered when running a thin distribution versus a fat JAR. Configure **`mergeServiceFiles()`** with proper duplicate handling and verify both providers appear.

### Exercise 8 — Avoid Overusing Relocation

Experiment with relocating a package in a test branch and inspect **`jar tf`**. Explain why code paths using **`Class.forName`** may require different testing and exclusions compared to static class references.

### Exercise 9 — Reproducible Checksums

Build the fat JAR twice from identical inputs on the same Gradle/JDK and compare SHA-256 hashes. If they differ, check timestamps/order, tool versions, and nondeterministic generated inputs before blaming the plugin.

### Exercise 10 — Publishing a Library

Suppose the module becomes a shared library for multiple teams. Compare the consequences of publishing a thin JAR versus a fat JAR regarding **POM, Gradle Module Metadata, duplicate classes, and consumer dependency graphs**. When is a dedicated shaded variant warranted?

### Exercise 11 — Security Review

List the runtime libraries inside the fat JAR from the resolved dependency graph; cross-check license notices, SBOM, and vulnerability scans. Why is scanning only the filename **`packaging-lab-1.0-all.jar`** insufficient to identify embedded library components?

### Exercise 12 — Trial Deployment on a Clean Machine

Run the fat JAR in an environment with Java 17 and no Gradle cache or separate Commons JAR. Run the thin JAR with only the main artifact and observe the difference. Then copy the matching runtime libs and start scripts so the thin distribution runs cleanly.

## 24. Review Questions

1. Which types of files does a thin JAR usually contain?
2. Why does the Java plugin's **`jar`** task not automatically bundle `runtimeClasspath`?
3. Does having `Main-Class` in the manifest mean all dependencies are present?
4. How do **`java -jar`** and **`java -cp`** differ in specifying the runtime entry point and classpath?
5. How do **`implementation`**, **`runtimeOnly`**, and **`compileOnly`** differ during bundling?
6. Should **`testImplementation`** appear inside a production fat JAR?
7. Which tasks does the Application plugin use to create distributions with launch scripts?
8. Which plugin ID does the modern Shadow plugin use?
9. Which configuration does **`shadowJar`** bundle dependencies from by default?
10. What is the default classifier for a Shadow JAR?
11. Does a fat JAR contain the JDK?
12. Why does **`./gradlew run`** passing not prove a thin JAR can run standalone?
13. When should you use the **`shadow`** configuration to externalize dependencies?
14. Why can `ServiceLoader` break after merging resources?
15. What data loss can `DuplicatesStrategy.EXCLUDE` cause?
16. Why does **`mergeServiceFiles()`** require reviewing duplicate handling?
17. When is relocation helpful, and when is it risky?
18. Why can **`minimize()`** accidentally remove classes needed for reflection?
19. Do signed JARs retain valid signatures after shading?
20. Can JPMS module descriptors be merged trivially?
21. Does a fat JAR guarantee native JNI libraries run across every OS?
22. Is a large JAR always a properly constructed fat JAR?
23. Why is a thin JAR usually preferred for library publishing?
24. When should you use `jlink`/`jpackage` instead of just a fat JAR?
25. How can you verify **`StringUtils.class`** is inside an artifact?
26. Why must CI run a smoke test on **the fat JAR itself**?
27. What problem does an SBOM solve once multiple dependencies are merged?
28. What does a SHA-256 hash verify, and what does it fail to prove?
29. Do **`jar`**, **`assemble`**, **`shadowJar`**, and **`publish`** mean the same thing?
30. How do you confirm resolved dependency versions rather than merely reading `build.gradle`?

**Suggested answers:** (1) main classes/resources/metadata; (2) the Java plugin decouples the artifact from the dependency graph; (3) no; (4) `-jar` uses the manifest entry point, while `-cp` lets you declare classpath and main class; (5) `runtimeClasspath` usually includes `implementation`/`runtimeOnly` but not `compileOnly`; (6) no; (7) `installDist`/`distZip`/`distTar`; (8) `com.gradleup.shadow`; (9) `runtimeClasspath`; (10) `all`; (11) no; (12) `run` uses Gradle's runtime classpath; (13) when a dependency is supplied externally at deployment; (14) dropped provider descriptors; (15) classes/resources/licenses/service entries; (16) duplicate filtering can happen before the transformer runs; (17) resolves package conflicts yet can break reflection/APIs; (18) dynamic usages do not appear in static analysis; (19) no, original signatures become invalid after merging; (20) no; (21) no; (22) no; (23) consumers resolve accurate metadata; (24) when a runtime image or installer is needed; (25) `jar tf`; (26) verifies the deployed artifact rather than Gradle's classpath; (27) identifies third-party components, versions, and licenses; (28) identifies bytes, does not guarantee safety; (29) no; (30) `dependencies`/`dependencyInsight`.

## 25. Pre-Release Checklist

- [ ] Determine whether the artifact targets a **library consumer**, **CLI user**, or **runtime deployment**.
- [ ] Explicitly choose thin JAR, Application distribution, or fat JAR based on use case.
- [ ] Verify **`jar`** and **`shadowJar`** via the actual task graph and outputs.
- [ ] Ensure manifest `Main-Class` is valid, without confusing it with dependency bundling.
- [ ] Review resolved **`runtimeClasspath`** instead of relying on requested dependencies.
- [ ] Do not bundle **`testImplementation`**, **`testRuntimeOnly`**, or **`annotationProcessor`** into production.
- [ ] Ensure **`compileOnly`/provided** dependencies correspond to a real runtime contract.
- [ ] Verify the fat JAR contains required classes and no test or secret files.
- [ ] Ensure Application distributions have launch scripts and runtime JARs in the right layout.
- [ ] Handle service descriptors, duplicate resources, and `LICENSE`/`NOTICE` properly.
- [ ] Account for signed metadata, JPMS, multi-release, JNI, and reflection.
- [ ] Do not enable **`minimize`** or **`relocate`** without proper runtime tests.
- [ ] Verify Shadow plugin, Gradle Wrapper, and JDK version compatibility.
- [ ] Inspect the artifact with **`jar tf`**, **`java -jar`**, or **`java -cp`** matching deployment.
- [ ] If shipping a distribution ZIP/TAR, extract and run it in a clean environment.
- [ ] Maintain SBOM, license inventory, and vulnerability review per organizational policy.
- [ ] Configure build reproducibility settings and dependency locking/verification appropriately.
- [ ] Record SHA-256/digest and source commit.
- [ ] Ensure CI runs tests plus a smoke test on the final artifact, not just Gradle `run`.
- [ ] Verify publications, variants, and metadata if publishing a fat library.
- [ ] Do not confuse an executable JAR with a Java runtime or container image.
- [ ] Never hardcode or package production secrets/configs inside the JAR.

## 26. Official Documentation and References

- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html)
- [Gradle — Dependency Management for Java Projects](https://docs.gradle.org/current/userguide/dependency_management_for_java_projects.html)
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html)
- [GradleUp Shadow — Introduction](https://gradleup.com/shadow/)
- [GradleUp Shadow — Getting Started](https://gradleup.com/shadow/getting-started/)
- [GradleUp Shadow — Configuration](https://gradleup.com/shadow/configuration/)
- [GradleUp Shadow — Merge/Service Files](https://gradleup.com/shadow/configuration/merging/)
- [GradleUp Shadow — Minimizing](https://gradleup.com/shadow/configuration/minimizing/)
- [GradleUp Shadow — Application Plugin Integration](https://gradleup.com/shadow/application-plugin/)
- [GradleUp Shadow — Reproducible Builds](https://gradleup.com/shadow/configuration/reproducible-builds/)
- [Gradle Plugin Portal — com.gradleup.shadow](https://plugins.gradle.org/plugin/com.gradleup.shadow)

**Conclusion:** A **thin JAR** holds project code while leaving runtime/dependency management external, making it well suited for libraries and distributions with managed classpaths. A **fat JAR** bundles project code with runtime libraries for convenient single-file deployment, yet bundling introduces responsibilities for dependency selection, `META-INF` resource merging, `ServiceLoader`, licenses, security, and publication metadata. The best way to learn is to generate both artifacts from the same Java 17 Gradle project, inspect classpaths and JAR contents, run the exact artifacts on a real runtime, and choose your packaging strategy from deployment requirements rather than assuming "one big file is always better."
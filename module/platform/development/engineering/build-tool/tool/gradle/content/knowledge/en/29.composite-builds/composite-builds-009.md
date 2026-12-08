# Verifying That a Consumer Works with Both Source Builds and Published Artifacts in Gradle

## 1. Why Verify Both Consumption Paths?

A Java library developed by team A is consumed by team B via Maven coordinates, such as `dev.example:greeting-lib:1.0.0`. While both teams edit code together, Gradle **composite builds** let the consumer immediately test against the library's local source without intermediate publishing. That is very convenient, yet carries an important risk:

> **A consumer succeeding against a source build does not prove the consumer works against the published artifact.**

In source mode, Gradle replaces the module dependency with a **project from the included build**. In binary mode, Gradle resolves **JAR, POM, and Gradle Module Metadata** from a repository. The two paths can differ in packaged classes, resources, outgoing variants, API/runtime dependencies, artifact classifiers, publication customizations, bytecode targets, and effective versions.

Common real-world scenarios:

- Consumer compiles and runs cleanly with `includeBuild("../producer")`, yet fails when fetching the published JAR because the JAR is missing a class or resource.
- Latest source code fixed a method, yet the `1.0.0` artifact in the repository is still an older build.
- The published POM accidentally omits a transitively required dependency even though project-to-project dependency resolution works.
- The binary JAR contains Java 21 bytecode while production consumers require Java 17.
- A plugin or custom publication produces a different artifact from the `default` project variant used by composite builds.
- Consumer tests appear to test the published binary while actually running local source due to active dependency substitution.
- A dependency version is written as `1.0.0` while the included source project contains `1.1.0-SNAPSHOT` code: default substitution matches by group/name and does not prove the source matches the release tag.

**Goal:** verify a Java consumer works in **both independent modes**, confirm which mode was actually resolved, and compare contracts/metadata before making a release decision.

This lesson belongs to the **Composite build** group of module **Build Tool Gradle**. Throughout, examples use **Java 17**, Gradle Kotlin DSL, a producer `greeting-lib`, a consumer `consumer-app`, and an **isolated local Maven repository** inside the workspace; no Maven Central account is required.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish root build, included build, project dependency, and published module dependency.
2. Explain default Gradle dependency substitution by `group:name`.
3. Set up a Java library producer with `java-library`, `maven-publish`, and artifact `1.0.0`.
4. Build a consumer using the **exact same dependency notation** in both source and published modes.
5. Toggle modes using `-PsourceMode=true/false` in `settings.gradle.kts`.
6. Publish the producer to a local repository and run the consumer against the real binary dependency.
7. Include the producer source in a composite and run the exact same consumer against the substituted project.
8. Use `dependencies` and `dependencyInsight` to prove whether Gradle selected the published file or the included project.
9. Write smoke/contract tests with deterministic stdout and non-zero exit status on mismatch.
10. Build a CI release gate combining source consumer tests, binary consumer tests, and metadata/bytecode verification.
11. Detect cases where composite passes yet publication fails, and where binary passes yet source fails.
12. Understand composite limitations: publication-specific variants, POM customization, classifiers, and version semantics.
13. Configure explicit substitution or disable global substitution rules for a configuration when needed.
14. Avoid cache/repository/CI settings that turn a binary test into a disguised source test.

## 2. How Do the Two Verification Modes Differ?

### 2.1. Source Mode via Composite Build

For example, the consumer declares:

~~~kotlin
dependencies {
    implementation("dev.example:greeting-lib:1.0.0")
}
~~~

Settings:

~~~kotlin
includeBuild("../producer")
~~~

If the included build provides a project with `group=dev.example` and `name=greeting-lib`, Gradle substitutes the module dependency with the project from the source build by default. Gradle compiles the producer via the task graph and adds its outputs to the consumer's compile/runtime classpaths.

This is great for parallel development and debugging latest source without publishing after every edit. It **does not automatically verify the POM/JAR in a Maven repository**.

### 2.2. Binary/Published Mode

Same consumer dependency:

~~~kotlin
dependencies {
    implementation("dev.example:greeting-lib:1.0.0")
}
~~~

Yet the consumer **does not include the producer build** (or uses a configuration disabling global composite substitution). Gradle resolves the module from a repository:

~~~text
dev/example/greeting-lib/1.0.0/
├── greeting-lib-1.0.0.jar
├── greeting-lib-1.0.0.pom
└── greeting-lib-1.0.0.module
~~~

The directory above shows the **primary outputs** of Maven Publish when module metadata is published; `.sha1`, `.sha256`, and sources JAR files may also be present. This test exercises the exact artifacts and metadata an external consumer receives.

### 2.3. Comparison Table

| Criterion | Source mode (composite) | Binary mode (published) |
| --- | --- | --- |
| Dependency declaration | `group:name:version` | `group:name:version` |
| Resolved from | Included build project | Maven/Ivy repository |
| Compile input | Producer project outputs/variants | Published JAR and module metadata |
| Local source edits | Applied immediately on rebuild | No effect on already-published binary |
| Publication POM used? | Typically no | Yes, depending on Gradle metadata selection |
| Version string guarantees matching tag? | No | Targets exact module version |
| Catches missing publication resources? | Can miss them | Catches via runtime tests |
| Catches unpublished source regressions? | Yes | No if binary is unchanged |
| Inner-loop speed | Convenient, no publish needed | Requires artifact already published |
| Role in release gate | Half of verification | Mandatory other half |

**Important takeaway:** Never assume source and binary are equivalent merely because the dependency coordinates in the build script are identical.

## 3. Composite Builds vs. Multi-Project Builds

### 3.1. Multi-Project Build

In a build with:

~~~kotlin
include(":api", ":app")
~~~

the consumer can use:

~~~kotlin
dependencies {
    implementation(project(":api"))
}
~~~

This is a project dependency **within the same build**.

### 3.2. Composite Build

In consumer settings:

~~~kotlin
includeBuild("../producer")
~~~

`producer` is an **independent build** with its own `settings.gradle.kts`/`build.gradle.kts`. In the consumer build, **do not** use `project(":producer")` to refer to a project inside the included build. The right way is:

~~~kotlin
dependencies {
    implementation("dev.example:greeting-lib:1.0.0")
}
~~~

Gradle matches external module coordinates against projects supplied by the included build and performs substitution.

### 3.3. Included Builds Do Not Automatically Share Configuration

Producer and consumer builds can have:

- Different repositories.
- Different version catalogs.
- Separate `gradle.properties`.
- Separate plugins, source sets, and toolchains.
- Separate task paths, groups/names/versions, and CI policies.

Even when running in the same Gradle invocation under a composite, they remain **separate builds**. Never assume root consumer `repositories { ... }` added a repository for the included producer build. CLI project properties propagate across the build tree per Gradle rules, whereas one build's `gradle.properties` file is not an unconditionally shared configuration for other builds.

## 4. Conditions for Default Dependency Substitution to Work

By default, Gradle composite builds match projects by:

~~~text
project.group + ":" + project.name
~~~

If the consumer requests:

~~~text
dev.example:greeting-lib:1.0.0
~~~

then the producer must supply a project with:

~~~text
group = dev.example
project name = greeting-lib
~~~

**By default, Gradle matches on group:name without requiring source `project.version` to equal the dependency version**. This is a critical point easily misunderstood during release verification.

### 4.1. Directory Name Is Not Necessarily Project Name

The producer lives in `producer/`, yet settings declares:

~~~kotlin
rootProject.name = "greeting-lib"
~~~

The project name is `greeting-lib`, even though the directory name is `producer`. If you omit this line and let Gradle default to `producer`, dependency `dev.example:greeting-lib` will not auto-substitute.

### 4.2. Group Must Match

In the producer:

~~~kotlin
group = "dev.example"
version = "1.0.0"
~~~

If left at default `unspecified`/`undefined`, the composite will not find the expected match. Check `group`, `project.name`, and actual publication coordinates.

### 4.3. Publication Coordinates Can Differ from Project Identity

If a publication sets `artifactId = "greeting-api"` while the project name is `greeting-lib`, default substitution by group:name **will not match** the new artifact automatically. You will need explicit substitution or aligned identities. This is another reason to test the **exact publication**.

## 5. Practice Project: Two Builds, One Local Maven Repository

Directory tree:

~~~text
consumer-source-binary-lab/
├── producer/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/java/dev/example/greeting/GreetingService.java
├── consumer/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/java/dev/example/consumer/Main.java
└── repo/
    └── (Maven publication created on publish)
~~~

Here:

- `producer` is the library's **source build**.
- `consumer` is the **application build**.
- `repo` is a **file-based Maven repository** isolated from `~/.m2`, Maven Central, and Gradle caches.
- `producer` publishes module `dev.example:greeting-lib:1.0.0` to `repo`.
- `consumer` uses the exact same module notation in both modes.
- `consumer/settings.gradle.kts` includes the producer source only when `sourceMode=true`.
- A Java program checks the contract at runtime, throwing an exception if the library returns the wrong result.
- Java 17 toolchain and `--release 17` are configured for both producer and consumer.
- No external dependencies or JUnit are required for the baseline lab.

**Environment requirements:** JDK 17, a Gradle version supporting that JDK (e.g., compatible Gradle 8.5/9.x), and internet/caches for the Gradle distribution if not yet installed. The lab uses only core plugins `java-library`, `application`, and `maven-publish`, fetching no external libraries.

## 6. Producer: `settings.gradle.kts`

Create `producer/settings.gradle.kts`:

~~~kotlin
rootProject.name = "greeting-lib"
~~~

This name is vital for default composite substitution. If the producer is a multi-project build, verify group/name **of the specific subproject supplying the artifact**, not just the root.

## 7. Producer: Complete `build.gradle.kts`

Create `producer/build.gradle.kts`:

~~~kotlin
import org.gradle.api.publish.maven.MavenPublication
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("java-library")
    id("maven-publish")
}

group = "dev.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
    withSourcesJar()
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

publishing {
    publications {
        create<MavenPublication>("lib") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "lab"
            url = uri("../repo")
        }
    }
}
~~~

**Part-by-part explanation:**

1. `java-library` provides Java API/implementation separation and `jar`.
2. `maven-publish` creates tasks to publish Maven artifacts/metadata.
3. `group=dev.example` + `rootProject.name=greeting-lib` produces a module identity matching the consumer.
4. `version=1.0.0` is the lab publication's release version.
5. Toolchain 17 picks an appropriate javac; `options.release=17` emits Java 17 bytecode and restricts Java platform APIs.
6. `withSourcesJar()` attaches a sources archive for consumers; optional for running the demo.
7. `create<MavenPublication>("lib")` sets the **publication name to `lib`**, so the publish task name includes `LibPublication`.
8. `from(components["java"])` publishes the Java component; metadata includes API/runtime variants.
9. `name="lab"` sets the **repository name to `lab`**, generating a task ending in `LabRepository`.
10. `url=uri("../repo")` points to the `repo` directory sibling to `producer`. This is a **local sandbox** for the lab, not an internet repository.

**Publish task:**

~~~bash
gradle -p producer publishLibPublicationToLabRepository
~~~

This task is generated by the Maven Publish plugin from publication `lib` and repository `lab`. Changing publication/repository names changes the task name accordingly.

**Security note:** Do not place credentials/tokens into build files for local repos. When publishing to Maven Central/Artifactory/Nexus in real projects, use secret stores and dedicated promotion workflows.

## 8. Producer: Complete Java Source

Create `producer/src/main/java/dev/example/greeting/GreetingService.java`:

~~~java
package dev.example.greeting;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

No external dependencies. Method `greet(String)` is the **public static API** that the consumer compiles against and executes.

With JDK 17, normal class files have **major version 61**. If the consumer runtime is Java 17 while the library was published with a Java 21 target (**major 65**), a Gradle source-mode test on JDK 21 might pass while Java 17 runtime throws `UnsupportedClassVersionError`. Release verification must therefore check toolchains, bytecode, and runtime.

## 9. Consumer: `settings.gradle.kts` Toggling Source Substitution

Create `consumer/settings.gradle.kts`:

~~~kotlin
rootProject.name = "consumer-app"

val sourceMode = providers.gradleProperty("sourceMode")
    .map { it.equals("true", ignoreCase = true) }
    .getOrElse(false)

if (sourceMode) {
    includeBuild("../producer")
}
~~~

Meaning:

- `-PsourceMode=true`: consumer forms a composite build with the producer source, allowing Gradle to substitute `dev.example:greeting-lib`.
- `-PsourceMode=false` or omitted: **does not include** the producer; the dependency must resolve from a repository.
- `providers.gradleProperty(...)` reads the project property passed via CLI.
- `includeBuild("../producer")` is **relative to the consumer settings directory**, independent of where your terminal runs Gradle.
- Do not use `pluginManagement.includeBuild` because here the producer supplies a **Java library dependency**, not a Gradle plugin.
- Do not use `project(":producer")`: an included build is not a consumer subproject.

**Never use `includeBuild("../producer")` unconditionally** if the goal is testing the published JAR. Including it in both modes can silently substitute the supposed binary test.

## 10. Consumer: Complete `build.gradle.kts`

Create `consumer/build.gradle.kts`:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("application")
}

repositories {
    maven {
        url = uri("../repo")
    }
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

dependencies {
    implementation("dev.example:greeting-lib:1.0.0")
}

application {
    mainClass.set("dev.example.consumer.Main")
}
~~~

**Most notable point:** Both source mode and binary mode **use the exact same dependency line**:

~~~kotlin
implementation("dev.example:greeting-lib:1.0.0")
~~~

Do not edit the dependency to `project(":producer")` in source mode. Gradle performs module-to-project substitution when the producer is included. Consequently, the consumer build script reflects the real **public dependency contract**, making the two-mode comparison valid.

`repositories { maven { url = uri("../repo") } }` configures the local Maven repository read by the consumer in binary mode. In source mode when substitution matches, Gradle does not need to fetch this library module from the repo; other builds/dependencies might still need repositories.

## 11. Consumer: Java Source with Contract Assertion

Create `consumer/src/main/java/dev/example/consumer/Main.java`:

~~~java
package dev.example.consumer;

import dev.example.greeting.GreetingService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String actual = GreetingService.greet("consumer");
        String expected = "Hello, consumer!";

        if (!expected.equals(actual)) {
            throw new IllegalStateException(
                    "Contract mismatch: expected=" + expected
                            + ", actual=" + actual);
        }

        System.out.println("CONTRACT_OK=" + actual);
    }
}
~~~

This is a **JUnit-free consumer contract smoke test**:

- Compiler must find `GreetingService` and method `greet(String)`.
- JVM must load the class and runtime dependencies.
- Behavior must return the expected string.
- On mismatch, throws `IllegalStateException`, causing Gradle `run` to exit with failure.
- On pass, prints **one exact line** emitted by the Java program.

Expected Java stdout in both modes:

~~~text
CONTRACT_OK=Hello, consumer!
~~~

**Do not confuse:** Gradle task logs may also show `> Task ...`, warnings, and `BUILD SUCCESSFUL` depending on log level. The line above is the payload from `Main.main`, not full Gradle output.

## 12. Running Binary/Published Mode Properly

Stand in the parent directory `consumer-source-binary-lab` containing `producer/` and `consumer/`.

### 12.1. Publish the Artifact to the Local Maven Repository

~~~bash
gradle -p producer publishLibPublicationToLabRepository
~~~

After the task passes, the local repository contains at minimum the primary artifacts/metadata under Maven layout, e.g.:

~~~text
repo/dev/example/greeting-lib/1.0.0/
├── greeting-lib-1.0.0.jar
├── greeting-lib-1.0.0.pom
├── greeting-lib-1.0.0.module
└── greeting-lib-1.0.0-sources.jar
~~~

Checksum files, Maven metadata, and minor variations by Gradle version may also exist. Do not treat the tree above as proof the task ran: **inspect the actual files**.

### 12.2. Run the Consumer with `sourceMode=false`

~~~bash
gradle -p consumer -PsourceMode=false clean run --quiet
~~~

In this mode, consumer settings does not call `includeBuild("../producer")`, so Gradle must resolve `dev.example:greeting-lib:1.0.0` from `repo`. When the freshly published artifact matches expectations, the Java program prints:

~~~text
CONTRACT_OK=Hello, consumer!
~~~

If not yet published, Gradle reports:

~~~text
Could not find dev.example:greeting-lib:1.0.0
~~~

This is the **right signal** that binary mode actually requires the repository artifact. Never “fix” it by turning on source substitution: that defeats the artifact check.

### 12.3. Run Binary Compile Only First

~~~bash
gradle -p consumer -PsourceMode=false clean compileJava
~~~

Verifies the consumer's public API compiles against the published library alone. Then `run` verifies runtime behavior.

### 12.4. Using an Isolated File Repository Prevents False Positives

The lab **does not** declare `mavenLocal()` or `mavenCentral()` in the consumer. Benefits:

- Avoids accidentally picking up a matching module from another repository's cache.
- Avoids stale snapshots lingering in `~/.m2/repository`.
- Makes inspecting published POM/module/JAR files straightforward.
- Needs no internet upload permissions.

Gradle still maintains dependency and execution caches. Still, with no included build and the repository pointing solely to local `repo`, the resolution source is far more deterministic; run `dependencyInsight` to confirm whenever in doubt.

## 13. Running Source/Composite Mode

No need to republish source after edits.

~~~bash
gradle -p consumer -PsourceMode=true clean run --quiet
~~~

Settings includes the producer build. Gradle detects the project:

~~~text
group = dev.example
project name = greeting-lib
~~~

and substitutes the module dependency:

~~~text
dev.example:greeting-lib:1.0.0
       |
       v
included build :producer / project : (greeting-lib)
~~~

This is a **logical diagram**, not Gradle command output. Gradle builds the producer in the task graph whenever the consumer needs classes/artifacts, then runs the app.

Consumer Java stdout remains:

~~~text
CONTRACT_OK=Hello, consumer!
~~~

**Important:** Both modes printing identical stdout does not prove they loaded the same JAR file. To verify which mode ran, inspect the dependency graph and selection reason (section 14) or run the negative-control experiment (section 16).

### 13.1. Why Doesn't the Dependency Version Protect Source Mode?

The consumer's dependency string specifies `:1.0.0`, yet default composite substitution matches primarily by **group:name**. If the producer's working tree actually holds code in development for `1.1.0`, the source test will still run against the new code.

Therefore, source mode verifies the **current source checkout**, not release `1.0.0`. To evaluate a release candidate, pin the exact commit/tag and test binary mode after publishing.

## 14. Proving Each Mode Used the Intended Dependency

A test is only trustworthy if you have evidence of the **actual resolution path**.

### 14.1. Dependency Graph in Binary Mode

~~~bash
gradle -p consumer -PsourceMode=false \
    dependencies --configuration runtimeClasspath
~~~

The Gradle report lists the resolved module dependency. You expect:

~~~text
dev.example:greeting-lib:1.0.0
~~~

This excerpt is illustrative; real Gradle output includes tree markers, variants, and extra lines.

### 14.2. Dependency Graph in Source Mode

~~~bash
gradle -p consumer -PsourceMode=true \
    dependencies --configuration runtimeClasspath
~~~

Now you expect to see the dependency replaced by the **project from the included build**, typically shown as `project :producer` or the corresponding build-tree project path. Exact phrasing varies across Gradle releases.

### 14.3. `dependencyInsight` for Selection Reason

~~~bash
gradle -p consumer -PsourceMode=false \
    dependencyInsight --dependency greeting-lib \
    --configuration runtimeClasspath

gradle -p consumer -PsourceMode=true \
    dependencyInsight --dependency greeting-lib \
    --configuration runtimeClasspath
~~~

In source mode, look for indicators of **composite build substitution** / project selection. In binary mode, confirm module `dev.example:greeting-lib:1.0.0` resolved from the repository, not a project.

**Never infer mode solely from Java application output.** Source and binary libraries can behave identically even though Gradle selected different inputs.

### 14.4. Inspecting the Exact Published File

Linux/macOS:

~~~bash
jar --list --file \
    repo/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.jar
~~~

Find the class:

~~~text
dev/example/greeting/GreetingService.class
~~~

Bytecode target:

~~~bash
javap -verbose \
    -classpath repo/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.jar \
    dev.example.greeting.GreetingService
~~~

Look for:

~~~text
minor version: 0
major version: 61
~~~

This is an **inspection excerpt**; `javap -verbose` also prints the constant pool, methods, and annotations.

### 14.5. Reading Maven POM / Module Metadata

On Linux/macOS:

~~~bash
cat repo/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.pom
cat repo/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.module
~~~

On Windows PowerShell:

~~~powershell
Get-Content .\repo\dev\example\greeting-lib\1.0.0\greeting-lib-1.0.0.pom
Get-Content .\repo\dev\example\greeting-lib\1.0.0\greeting-lib-1.0.0.module
~~~

Verify `groupId`/`artifactId`/`version`, dependency scopes, variants, JVM target, and artifacts. A JAR existing **does not automatically prove consumer metadata is right**.

## 15. Automating Both Binary and Source Checks with Bash

For a release gate, **a single test command must fail if either mode fails**, rather than running sequentially and reading logs manually. In the parent directory of `producer` and `consumer`, Bash script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

expected="CONTRACT_OK=Hello, consumer!"

# Step 1: produce published binary in test repository.
gradle -p producer publishLibPublicationToLabRepository

# Step 2: run consumer against binary.
binary_output="$(
  gradle -q -p consumer -PsourceMode=false --rerun-tasks run
)"
if [ "$binary_output" != "$expected" ]; then
  printf 'BINARY_MODE_FAILED: %s\n' "$binary_output" >&2
  exit 1
fi

# Step 3: run consumer against included source build.
source_output="$(
  gradle -q -p consumer -PsourceMode=true --rerun-tasks run
)"
if [ "$source_output" != "$expected" ]; then
  printf 'SOURCE_MODE_FAILED: %s\n' "$source_output" >&2
  exit 1
fi

printf 'BINARY_MODE=PASS\n'
printf 'SOURCE_MODE=PASS\n'
~~~

**Last two stdout lines when both pass:**

~~~text
BINARY_MODE=PASS
SOURCE_MODE=PASS
~~~

The Gradle publish task prints its own logs beforehand; the final two lines belong to the script. `--rerun-tasks` forces relevant tasks to re-execute instead of reporting `UP-TO-DATE`, useful for intentional behavioral checks. It takes extra time; real CI chooses an appropriate task cache strategy.

**Do not hardcode** this script against a production repository where releases are immutable; the lab publishes into local `repo` and freely overwrites files. Real pipelines must stage artifacts per version/commit and never overwrite published release coordinates.

## 16. Negative Controls: Proving Both Paths Are Truly Independent

Tests can easily produce a “false pass” if they silently use source. A negative-control experiment makes the difference observable.

### 16.1. Publish Before Editing Source

1. Keep `GreetingService.greet` returning `"Hello, " + name + "!"`.
2. Run `gradle -p producer publishLibPublicationToLabRepository`.
3. Run consumer binary mode; confirm `CONTRACT_OK=Hello, consumer!`.

### 16.2. Intentionally Break Producer Source WITHOUT Republishing

In producer source, change the method:

~~~java
public static String greet(String name) {
    return "Hi, " + name + "!";
}
~~~

This is a **temporary edit intentionally breaking the contract**; not the project's final source.

### 16.3. Consumer Source Mode Fails

~~~bash
gradle -p consumer -PsourceMode=true --rerun-tasks run
~~~

The app still expects `Hello, consumer!` while local source returns `Hi, consumer!`, so it throws:

~~~text
java.lang.IllegalStateException:
Contract mismatch: expected=Hello, consumer!, actual=Hi, consumer!
~~~

Gradle adds a task failure wrapper and stacktrace; the message above is the **core exception detail**, not full stderr.

### 16.4. Consumer Binary Mode Still Passes

~~~bash
gradle -p consumer -PsourceMode=false --rerun-tasks run --quiet
~~~

Because `repo` still holds the artifact published **before the source edit**, Java stdout remains:

~~~text
CONTRACT_OK=Hello, consumer!
~~~

If binary mode also fails with the new contract, check mode settings, selection reason, and whether local `repo` was overwritten by a re-publish. **Restore producer source** back to `Hello` after the experiment.

### 16.5. Lessons Learned

- Source mode genuinely reflects the working tree.
- Binary mode genuinely reflects published bytes.
- Identical dependency coordinates do not force the source working tree to match the binary release.
- A “both modes passed” check should combine dependency graph and artifact identity/checksum inspection, not just console output.
- Never apply negative-control source edits on a production branch; run them in a sandbox/temporary checkout and revert.

## 17. PowerShell: Verifying Both Modes on Windows

With Gradle on PATH and standing in the parent directory:

~~~powershell
$expected = "CONTRACT_OK=Hello, consumer!"

& gradle -p producer publishLibPublicationToLabRepository
if ($LASTEXITCODE -ne 0) {
    throw "Producer publication failed"
}

$binary = (& gradle -q -p consumer -PsourceMode=false --rerun-tasks run |
    Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $binary -ne $expected) {
    throw "Binary consumer verification failed: $binary"
}

$source = (& gradle -q -p consumer -PsourceMode=true --rerun-tasks run |
    Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $source -ne $expected) {
    throw "Source consumer verification failed: $source"
}

Write-Output "BINARY_MODE=PASS"
Write-Output "SOURCE_MODE=PASS"
~~~

In PowerShell 5.1, `Out-String` captures output as a single string; `Trim()` removes trailing newlines. Never rely solely on string comparison without checking `$LASTEXITCODE`: in unusual failures Gradle might fail while leaving an expected line on stdout.

Windows classpath separator when running Java directly is `;` instead of `:` on Unix. The lab uses Gradle's Application task, so Gradle constructs the appropriate classpath automatically.

## 18. Standalone Java 17 with `javac`/`java`

To separate Gradle configuration issues from Java source issues, compile both classes directly using JDK 17.

### 18.1. Linux/macOS

From the parent directory:

~~~bash
mkdir -p out/producer out/consumer

javac --release 17 -d out/producer \
    producer/src/main/java/dev/example/greeting/GreetingService.java

javac --release 17 -cp out/producer -d out/consumer \
    consumer/src/main/java/dev/example/consumer/Main.java

java -cp out/producer:out/consumer dev.example.consumer.Main
~~~

Exact stdout:

~~~text
CONTRACT_OK=Hello, consumer!
~~~

### 18.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force -Path out\producer,out\consumer |
    Out-Null

javac --release 17 -d out\producer producer\src\main\java\dev\example\greeting\GreetingService.java

javac --release 17 -cp out\producer -d out\consumer consumer\src\main\java\dev\example\consumer\Main.java

java -cp "out\producer;out\consumer" dev.example.consumer.Main
~~~

Stdout matches above.

**Boundary:** `javac/java` commands only verify the source contract when library classes come from source files; **they do not prove** POM/Module Metadata or published artifacts. You must run `gradle -p consumer -PsourceMode=false run` to verify the real binary.

## 19. When Source Mode Passes Yet Binary Mode Fails

This is the core scenario of the lesson.

### 19.1. Publication Not Yet Created

~~~text
Could not find dev.example:greeting-lib:1.0.0
~~~

Check:

- Did you run `publishLibPublicationToLabRepository` on the right build?
- Do both producer and consumer local repo URLs point to the same `repo` directory?
- Were group/artifactId/version published accurately?
- Is CI looking for the repository in a different workspace?
- Is the module blocked by repository policies/filters/credentials?

**Never** flip `sourceMode=true` to make a binary test pass; that bypasses the artifact.

### 19.2. Published JAR Missing Classes

Producer source contains `GreetingService.java`, so composite compiles; a custom publication artifact points to the wrong JAR missing the class. Binary consumer compilation fails:

~~~text
package dev.example.greeting does not exist
~~~

Inspect `jar tf`, `publishing { from(components["java"]) }`, and the publication's primary artifact. If a custom `artifact(...)` replaced the primary JAR, verify the producer carefully.

### 19.3. Published JAR Missing Resources

The source build includes resources via `processResources` or classpath, yet the published archive excludes them. Source mode runs fine; binary runtime throws `null`/`IOException` because the resource is missing.

Check:

~~~bash
jar --list --file repo/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.jar
~~~

and run the binary consumer so it actually loads the resource. You need a release validator on the producer, not just unit tests on the source tree.

### 19.4. Wrong API/Runtime Dependency Metadata

The source project has `api(project(...))`/`implementation(...)` right; customized POM or Module Metadata broke transitive dependencies for external consumers.

Inspect generated metadata:

~~~bash
gradle -p producer generatePomFileForLibPublication
gradle -p producer generateMetadataFileForLibPublication
~~~

Then inspect `producer/build/publications/lib/pom-default.xml` and `module.json`. Write an independent consumer test that compiles/uses the public API and runs at runtime. Dependency resolution in source mode and published mode can choose different variants.

### 19.5. Higher Published Bytecode Target

A Java 17 consumer runtime loads a major 65 class and fails with `UnsupportedClassVersionError`. Check `javap -verbose` on the published JAR rather than looking only at Java source toolchains. `--release 17` in the consumer **does not downgrade** already-published library bytecode.

### 19.6. POM Customization Causes Behavior Diverging from Project Defaults

Composite substitution inspects project variants/default configurations; the published module may have customized Maven POM/Gradle Module Metadata that does not mirror source project defaults. When metadata/artifacts differ, this is a **documented Gradle limitation**: source mode may not reflect the publication.

**Never fix this by forcing Gradle to always substitute and declaring the artifact good.** Verify the binary from the repository and fix the producer publication.

## 20. When Binary Mode Passes Yet Source Mode Fails

This is also valuable signal, not a sign the release is broken.

- Consumer runs against local source containing an unpublished breaking API change.
- Included build needs its own JDK/plugin/repository missing on the consumer machine.
- Included build does not automatically inherit version catalogs or repository credentials from the consumer.
- Source working tree is on a different commit than the released artifact.
- Producer source module does not compile yet, while previously published `1.0.0` remains healthy.
- Group/name mismatch prevents substitution from engaging (if the repo has the binary, source mode **may falsely pass** instead of failing).

**How to handle:** separate validity of the released binary from compatibility of the source candidate. Inspect source compile errors, plugin resolution, and `dependencyInsight` to confirm whether Gradle actually substituted. Never alter release metadata solely to make local source pass.

## 21. Explicit Substitution When Coordinates Do Not Match

Suppose the producer project name is `greeting-project` while its publication artifactId is `greeting-lib`. Default substitution by group/`project.name` does not match.

In `consumer/settings.gradle.kts`, when `sourceMode` is enabled, replace the `includeBuild` block with:

~~~kotlin
if (sourceMode) {
    includeBuild("../producer") {
        dependencySubstitution {
            substitute(module("dev.example:greeting-lib"))
                .using(project(":"))
        }
    }
}
~~~

This is a **replacement snippet** for `if (sourceMode) { includeBuild("../producer") }` in section 9; do not include `includeBuild` twice. It tells Gradle to map external module `dev.example:greeting-lib` to **root project `:` of the included producer build**.

### 21.1. Do Not Arbitrarily Write `project(":greeting-lib")`

In a **single-project included build**, the root project path is `:`, even if `rootProject.name="greeting-lib"`. For a multi-project producer, the right path might be `:lib`. Check the included build's settings to get the exact project path.

### 21.2. Substitution Does Not Check Published Versions by Default

Explicit mapping `module("dev.example:greeting-lib")` places no constraint on version. A consumer requesting `1.0.0` can receive a source checkout at a different version. For release parity, add gates checking commit/tag, group/name/version, and published checksums/metadata.

### 21.3. When Should You Avoid Explicit Substitution?

If the producer's group/name already matches module notation, letting Gradle register default substitution is simpler. Explicit rules are useful when:

- Publication artifactId differs from `project.name`.
- Legacy module coordinates must redirect to a renamed source project.
- A build provides a module from a differently named subproject.
- You want to scope/map dependency substitutions explicitly in a large composite build.

Never add mappings “just in case” without checking whether they substitute unintended dependencies.

## 22. Testing the Published Artifact Inside the Same Composite Build

The primary approach in this lab is **not including the producer source in binary mode**. However, in large builds that always include the producer, you may still want to resolve the published module for a specific configuration.

Gradle provides:

~~~kotlin
resolutionStrategy.useGlobalDependencySubstitutionRules = false
~~~

Example **advanced Kotlin DSL fragment**, inside a consumer with `java`/`application` applied:

~~~kotlin
import org.gradle.api.attributes.Usage

val publishedRuntimeClasspath by configurations.creating {
    isCanBeConsumed = false
    isCanBeResolved = true

    extendsFrom(configurations.runtimeClasspath.get())

    resolutionStrategy.useGlobalDependencySubstitutionRules = false

    attributes.attribute(
        Usage.USAGE_ATTRIBUTE,
        objects.named(Usage.JAVA_RUNTIME)
    )
}
~~~

`publishedRuntimeClasspath` inherits declarations from runtimeClasspath, yet **does not apply global composite substitution rules** during resolution of this new configuration. Thus it can pick up the binary from the Maven repository while regular `runtimeClasspath` still picks the included project.

**Important limitations:**

- This is an illustrative fragment, not a replacement for `settings.gradle.kts` in the runnable project.
- Requires a Maven repository holding the right artifact.
- Must ensure attributes/variant selection match the project's runtime expectations.
- A configuration **does not automatically switch the app's `run` task into published mode**. To run against the separate configuration, you need a JavaExec/Test launcher using that classpath alongside proper app classes, while preventing compile-time project substitution from invalidating the test.
- Thus, the lab's **two Gradle invocations with `sourceMode=true/false`** are easier to understand and less error-prone for release pipelines.

This official mechanism is valuable for advanced consumer tests, yet avoid adding that complexity when two modes in settings suffice.

## 23. Distinguishing Source Compatibility, Binary Compatibility, and Publication Compatibility

### 23.1. Source Compatibility

Consumer Java source compiles against the checked-out producer source. For example, method `greet(String)` exists in the source module.

### 23.2. Binary Compatibility

A previously compiled consumer can load and invoke the method on the published JAR without throwing `NoSuchMethodError`, `NoClassDefFoundError`, or `IllegalAccessError`. Source compile success does not always prove ABI compatibility.

A thorough check includes:

1. Compile the consumer against the older released version.
2. Run the compiled consumer classes against the new candidate JAR per binary compatibility policy.
3. Run a binary compatibility analyzer if the library has a broad public API.
4. Run smoke/integration tests across supported JDKs.

This is an **additional test**: its requirements differ from “compiling and running the same consumer source against both source and published candidate.”

### 23.3. Publication Compatibility

What external consumers actually see is JAR + POM + Gradle Module Metadata, not just compiled classes. Metadata defines:

- API vs. runtime dependencies.
- JVM target attributes.
- Capabilities and variant attributes.
- Optional/runtimeOnly dependencies.
- Dependency constraints/platforms.
- Sources/Javadoc artifacts.
- Publication coordinates and exclusions.

An included source project does not guarantee every publication-specific customization is accurately simulated. Therefore, binary consumer tests from a staging repository are essential.

## 24. Distinguishing Types of Consumer Tests

| Test Type | Primary Catch | Does Not Replace |
| --- | --- | --- |
| Producer unit tests | Producer logic in source | Publication metadata/artifact |
| Producer JAR inspection | Contents, manifest, bytecode | Consumer integration behavior |
| Source composite consumer test | Integration with latest source | Published binary |
| Published consumer compile test | Public API, metadata, transitive compile deps | Runtime behavior |
| Published consumer runtime test | Runtime classpath, classloading, behavior | Full binary ABI surface |
| Consumer running on min JDK | Java compatibility | Version/metadata trust |
| Binary compatibility comparison | ABI regressions | Behavioral semantic tests |
| SBOM/license/security gate | Supply chain policy | Functional compatibility |
| SHA-256/signature verification | Integrity/authenticity per trust model | Correctness/functionality |

**Never** merely add `includeBuild("../producer")` and assume you have sufficient consumer integration tests to release a library. That is only a source integration test.

## 25. Checking Transitive Dependencies: The Real-World Problem

The lab project intentionally has no external deps so it runs immediately. In real projects, a producer might declare:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api("org.example:public-api:1.2.0")
    implementation("org.example:internal-engine:3.4.0")
    runtimeOnly("org.example:runtime-adapter:2.0.0")
}
~~~

The coordinates `org.example:...` above **are illustrative only**, not modules to download when running the lab.

Things to check:

- `api` dependencies appear on the consumer's compile classpath if needed by the public API.
- `implementation` normally stays off external consumers' compile classpaths while remaining in the runtime graph.
- `runtimeOnly` must publish/resolve properly via the Java component's runtime variant.
- Maven POM scopes and Gradle Module Metadata can express different models; Gradle consumers select metadata per Gradle rules.
- If a custom publishing plugin corrupts POM/`module.json`, source mode may pass via project variants while binary mode fails.

### 25.1. Dependency Reports for Both Modes

~~~bash
gradle -p consumer -PsourceMode=false \
    dependencies --configuration compileClasspath

gradle -p consumer -PsourceMode=false \
    dependencies --configuration runtimeClasspath

gradle -p consumer -PsourceMode=true \
    dependencies --configuration compileClasspath

gradle -p consumer -PsourceMode=true \
    dependencies --configuration runtimeClasspath
~~~

Compare module names, versions, capabilities, and selected variants. Never inspect just `implementation` declarations; examine the resolved graph for each exact configuration.

### 25.2. What Does an Independent Consumer Prove?

With published mode running the consumer in **a separate build**:

- No `project(":producer")`.
- Inherits no repositories or version catalogs from the source producer build.
- Reads no source/output directories of the producer.
- Must resolve published metadata from a repository.
- Must compile and run on the consumer's target JDK.
- Tests the exact public contract experienced by downstream projects.

Thus, an independent consumer test catches publication bugs far better than running `producer:test` alone.

## 26. Version Alignment and Release Candidates

### 26.1. Right `group:name`, Wrong Version

Suppose the consumer declares:

~~~text
dev.example:greeting-lib:1.0.0
~~~

and the producer working tree has:

~~~text
group=dev.example
project.name=greeting-lib
project.version=1.1.0-SNAPSHOT
~~~

Gradle source substitution still maps to the current project because group:name matches. Passing source tests **does not prove** version 1.0.0 in the repo equals source 1.1.0-SNAPSHOT.

**Release QA must pin:**

- Producer Git commit/tag corresponding to the release candidate.
- `group`/`artifactId`/`version`.
- Toolchains, Gradle Wrapper, dependency versions/locks.
- Published artifact checksum after build.
- Consumer modes testing the same contract on the exact release candidate.

### 26.2. Never Overwrite Immutable Releases

The lab uses a local file repository for convenience. Production Maven releases should normally be **immutable**. Never re-upload `1.0.0` with altered bytes just to make a test pass; downstream caches may retain old copies and cause irreproducible builds.

Publish candidates to a **staging repository** or distinct candidate version, test the binary consumer from staging, and then promote that exact artifact.

### 26.3. Snapshots/Caches Can Distort Results

If dependency versions change while Gradle caches retain metadata/artifacts, binary tests may resolve stale bytes.

Diagnostic practices:

- Use immutable versions / staging repositories whenever possible.
- Compare artifact checksums between staging and the resolved file.
- Use `--refresh-dependencies` when there is a real need to refresh resolution.
- Never treat `--refresh-dependencies` as a fix for broken logic; it does not disable composite substitution.
- For `changing`/dynamic modules, review caching policies and lockfiles.

### 26.4. Gradle Module Metadata Can Take Precedence

Gradle uses `.module` metadata for Gradle consumers, while Maven consumers use the POM. When both exist, verify **both** per release policy. A valid-looking POM paired with broken Gradle module variants will still fail Gradle consumers. That is why the lab inspects both `.pom` and `.module` in section 14.

## 27. Two-Lane CI Pipeline: Source and Binary

A release pipeline can be structured as:

~~~text
Producer commit / release candidate
              |
              v
          Producer tests
              |
              v
       Build JAR + metadata
              |
              +----------------------+
              |                      |
              v                      v
      Source lane               Published lane
    includeBuild(...)         publish to staging
    consumer compile/run      consumer clean build
              |                 from staging repo
              |                      |
              v                      v
       Contract result          Contract result
              |                      |
              +----------+-----------+
                         |
                         v
             Compare results/graphs
                         |
                         v
            Artifact QA + checksum
                         |
                         v
               Promote release
~~~

### 27.1. Lane A: Source

- Check out candidate source.
- Consumer includes producer source.
- Compile public APIs, run contract smoke/integration tests.
- Confirm `dependencyInsight` shows project substitution.
- Catches breaking changes in new unpublished code.

### 27.2. Lane B: Published

- Build/publish candidate artifact to staging.
- Consumer **does not include producer source** (or disables substitution on the proper configuration).
- Resolve version from staging repository; prefer a clean isolated consumer workspace.
- Compile and run contract tests on the minimum supported JDK.
- Inspect POM/module metadata, transitive dependencies, and artifact contents.
- Confirm `dependencyInsight` shows module resolution.

### 27.3. Comparing Outputs

Both lanes must satisfy the same **contract** (in the lab: `CONTRACT_OK=Hello, consumer!`). In real projects, contracts cover API compilation, JSON responses, serialization formats, database migrations, CLI exit codes, file output schemas, and integration behavior.

Do not require source and binary to produce **identical JAR hashes** if build inputs or packaging differ. When reproducible same-commit builds are a goal, verify bytes separately with matching policies/toolchains.

### 27.4. Release Gate Must Fail If Either Lane Fails

A passing summary:

~~~text
SOURCE_MODE=PASS
BINARY_MODE=PASS
PUBLICATION_METADATA=PASS
RUNTIME_TARGET=PASS
CHECKSUM=PASS
~~~

This is an **illustrative CI report template**, not automatic output from the Gradle lab. If any lane is missing or fails, **do not promote the release**.

### 27.5. Separate Build Trees If Needed to Prevent Accidental Substitution

Never run published consumer tests inside an unconditional composite settings file. Use:

- Settings flag `sourceMode=false` as in the lab.
- A standalone consumer build that does not include source.
- Or configuration `useGlobalDependencySubstitutionRules=false` for advanced designs.

Also verify `dependencyInsight`; never trust just a task name like `testPublished`.

## 28. Groovy DSL Equivalent

If your team uses `build.gradle`/`settings.gradle`, the same setup applies.

### 28.1. Producer `settings.gradle`

~~~groovy
rootProject.name = 'greeting-lib'
~~~

### 28.2. Producer `build.gradle`

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'dev.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

publishing {
    publications {
        lib(MavenPublication) {
            from components.java
        }
    }
    repositories {
        maven {
            name = 'lab'
            url = uri('../repo')
        }
    }
}
~~~

### 28.3. Consumer `settings.gradle`

~~~groovy
rootProject.name = 'consumer-app'

def sourceMode = providers.gradleProperty('sourceMode')
    .map { it.equalsIgnoreCase('true') }
    .getOrElse(false)

if (sourceMode) {
    includeBuild '../producer'
}
~~~

### 28.4. Consumer `build.gradle`

~~~groovy
plugins {
    id 'application'
}

repositories {
    maven {
        url = uri('../repo')
    }
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    implementation 'dev.example:greeting-lib:1.0.0'
}

application {
    mainClass = 'dev.example.consumer.Main'
}
~~~

Java sources from sections 8 and 11 stay unchanged. This is a **Groovy DSL alternative** to Kotlin DSL; do not mix both build scripts in the same project. With Groovy, Maven publication/repository task names still derive from `lib` and `lab` by the same convention.

## 29. Most Common Errors and Fixes

### Error 1. Consumer intends to test binary, yet settings always includes producer

~~~kotlin
includeBuild("../producer")
~~~

is declared unconditionally. Gradle replaces the module with the source project.

**Fix:** separate modes via a settings flag or independent consumer, and confirm via `dependencyInsight`.

### Error 2. Using `project(":producer")` in a composite

Producer is an included build, not a subproject.

**Fix:** consumer declares `implementation("dev.example:greeting-lib:1.0.0")` and Gradle substitutes by coordinates.

### Error 3. Project name differs from `artifactId`

Producer root is named `producer` while consumer requests `greeting-lib`; source substitution does not match.

**Fix:** align `rootProject.name` with published identity or use explicit substitution.

### Error 4. `group` left unset

Producer's default group fails to match `dev.example`.

**Fix:** set `group="dev.example"` on the project providing the module.

### Error 5. Version `1.0.0` in consumer while source is `1.1.0`

**Fix:** understand default substitution matches group/name; pin producer commit/tag and test binary release separately.

### Error 6. Binary test ran without publishing to repo

Binary consumer reports `Could not find`.

**Fix:** run the publish task to the local/staging repository, verify GAV and repo path, and never turn on source mode to mask the error.

### Error 7. Producer published the wrong JAR

Source compiles, yet the binary lacks classes/resources.

**Fix:** inspect the primary publication artifact, `jar tf`, and metadata; add a producer artifact validation gate.

### Error 8. POM customization differs from project variants

Source mode passes, published mode fails.

**Fix:** inspect `pom-default.xml`/`module.json`, test an independent consumer, and fix publication config.

### Error 9. Runtime dependency omitted from publication

Consumer compiles, yet `run` throws `NoClassDefFoundError`.

**Fix:** check `api/implementation/runtimeOnly` mappings and `runtimeClasspath` in binary mode.

### Error 10. Ambiguous Maven Local usage

Multiple matching modules linger in `~/.m2` or other repositories.

**Fix:** use an explicit staging/file repository like the lab, avoid repository order ambiguity, and inspect `dependencyInsight`.

### Error 11. Only checking `gradle help`

`help` passing does not prove dependencies compile or run.

**Fix:** run `compileJava`, `run`, integration tests, and inspect the actual graph.

### Error 12. Only running source tests on a newer JDK

Production consumer uses JDK 17 while library binary contains major 65 classes.

**Fix:** set `--release 17` in producer, check `javap` on the published JAR, and run the binary consumer on Java 17.

### Error 13. Failing to verify mode with `dependencyInsight`

Both modes print identical output, creating false confidence they tested two sources.

**Fix:** inspect graph/selection reason; the negative control in section 16 demonstrates source/binary independence.

### Error 14. Using `--refresh-dependencies` to turn off composite

Refresh affects dependency resolution caches; it does not disable global source substitution.

**Fix:** remove `includeBuild` or set `useGlobalDependencySubstitutionRules=false` on the target configuration.

### Error 15. Using `--offline` before the repo is populated

Producer publication has not written artifacts yet; binary consumer fails to resolve.

**Fix:** publish first; only use offline when dependencies/caches/repositories are ready and toolchains/plugins need no network.

### Error 16. Overwriting the same release version

CI tested one file, deployed another.

**Fix:** immutable candidate artifacts, SHA-256, and staging promotion; never rebuild/overwrite after QA.

### Error 17. Reading the wrong `build.gradle.kts`

Producer/consumer have separate settings, repositories, and catalogs; root consumer does not configure the producer.

**Fix:** check each build boundary and exact paths `producer/`, `consumer/`.

### Error 18. Wrong project path in explicit substitution

Root project of an included build has path `:`, not `:greeting-lib`.

**Fix:** use `project(":")` for single-project producers or the exact subproject path.

### Error 19. Consumer source test passes yet published binary API breaks

Compiling consumer source against the new library passes, yet an older compiled consumer expects a removed method descriptor.

**Fix:** add ABI compatibility tests and runtime binary linkage checks.

### Error 20. Assuming publication differing from source is a Gradle bug

Composites use project/default configurations, while published metadata can be customized differently.

**Fix:** understand Gradle's documented limitations, test the published consumer separately, and adjust publication contracts.

### Error 21. Using changing/snapshot dependencies and misreading caches

A newly published artifact is ignored as the consumer resolves a cached version.

**Fix:** enforce immutable versions, pick unique staging versions, verify checksums, and refresh deliberately when justified.

### Error 22. Testing binary inside the same composite where `runtimeClasspath` is still substituted

**Fix:** use a separate `sourceMode=false` build or a configuration disabling global substitutions, and verify selected components.

## 30. Practice Exercises with Answers

### Exercise 1. On Which Key Does Composite Substitution Match?

Producer has `group=dev.example` and `rootProject.name=greeting-lib`. Consumer requests `dev.example:greeting-lib:1.0.0`.

**Answer:** Default Gradle substitution matches `dev.example:greeting-lib`; version does not prove the source project matches release 1.0.0.

### Exercise 2. Why Not Use `project(":producer")`?

**Answer:** Producer is an included build, outside the consumer's project hierarchy. Use external module coordinates and `includeBuild` to substitute with source.

### Exercise 3. Looking at the Dependency Declaration

Both modes use:

~~~kotlin
implementation("dev.example:greeting-lib:1.0.0")
~~~

**Question:** How then does it switch sources?

**Answer:** Consumer settings toggles `includeBuild("../producer")` via `-PsourceMode=true/false`; the dependency notation stays untouched.

### Exercise 4. Wrong Producer Root Name

Producer settings sets `rootProject.name="producer"`.

**Answer:** Default substitution fails to match `greeting-lib`. Rename `rootProject.name` or declare explicit module-to-project substitution.

### Exercise 5. Not Published Yet

Running `gradle -p consumer -PsourceMode=false run` reports `Could not find dev.example:greeting-lib:1.0.0`.

**Answer:** Binary mode lacks the artifact in the repository; run `gradle -p producer publishLibPublicationToLabRepository` and inspect `repo`.

### Exercise 6. Consumer Stdout

With valid source/binary matching the lab project:

~~~bash
gradle -p consumer -PsourceMode=true run --quiet
~~~

**Answer:**

~~~text
CONTRACT_OK=Hello, consumer!
~~~

### Exercise 7. Before Release, Should You Run Only Source Mode?

**Answer:** No. Source mode does not verify published JAR/POM/module metadata; you need binary consumer tests from staging.

### Exercise 8. Negative Control

Publish producer `Hello`, then edit local source to `Hi` without republishing.

**Answer:** Source mode fails the contract, while binary mode still passes from the repo, proving both sources are independent.

### Exercise 9. Wrong Dependency Graph

Source mode output still shows an external module with no project substitution.

**Answer:** Check settings `sourceMode`, included path, producer group/name, and `dependencyInsight`; never mark source tests as passing before verifying the mode.

### Exercise 10. Publication `artifactId` Differs from `project.name`

**Answer:** Use explicit substitution or align identities if reasonable, then verify the mapping targets the right project.

### Exercise 11. Java Bytecode

Published class is major 65, consumer runs Java 17.

**Answer:** Fails to run; Java 17 supports major 61, so target release 17 or intentionally bump the runtime contract.

### Exercise 12. POM and `module.json` Differ from Source Variants

**Answer:** Composite does not prove publication metadata. Inspect generated files and run a binary consumer from the repository.

### Exercise 13. ABI Compatibility

New consumer source compiles against the candidate library, yet an old binary consumer calls a deleted method.

**Answer:** You need runtime binary compatibility/ABI tests against a precompiled consumer; source compile tests are not enough.

### Exercise 14. `useGlobalDependencySubstitutionRules`

Inside a composite, you want to resolve the published artifact for one dedicated configuration.

**Answer:** Set `resolutionStrategy.useGlobalDependencySubstitutionRules = false` on the configuration resolving the published module, ensuring variants/attributes and launchers use that exact classpath.

### Exercise 15. Version Drift

Consumer requests 1.0.0 while included producer has version 1.1.0-SNAPSHOT.

**Answer:** Source mode can select the producer via group/name match; pin the release candidate commit/tag and test binary 1.0.0 separately.

### Exercise 16. Unshared Repositories

Producer has Maven Central, consumer only has local repo; source producer has external deps.

**Answer:** Included builds maintain separate repository configurations; resolve producer's dependencies inside the producer build rather than assuming root consumer supplies repos.

### Exercise 17. Does Gradle TestKit Replace Consumer Binary Tests?

**Answer:** No. TestKit tests Gradle plugins/build logic; binary consumer tests still must resolve published artifacts and run application/library contracts.

### Exercise 18. SHA After Publish Differs from Before QA

**Answer:** Halt promotion; check whether the upload modified bytes or a rebuild/overwrite happened. Release gates require immutable staged artifacts.

### Exercise 19. Consumer `run` Succeeds, Tests Only Ran on Java 21

Production requires Java 17; is there enough evidence?

**Answer:** No. Run the binary consumer on Java 17 and inspect class major versions and transitive deps, not only building on Java 21.

### Exercise 20. Two-Lane CI

Source consumer passes, binary consumer fails due to a missing resource.

**Answer:** Release fails; fix packaging/artifact policy, publish a new candidate to staging, and rerun both lanes.

## 31. Pull Request / Release Pipeline Checklist

| Goal | Passing Criterion |
| --- | --- |
| Producer identity | `group`, project name, artifactId, version clearly verified |
| Source build | Valid included build path, proper Java toolchain/plugins |
| Dependency notation | Consumer preserves `group:name:version` just like external consumers |
| Source mode | `includeBuild` intentionally enabled; `dependencyInsight` confirms project substitution |
| Binary mode | `includeBuild` disabled or substitution off; `dependencyInsight` confirms published module |
| Repository | Isolated local/staging repository; exact GAV holds artifacts |
| Publication | Primary JAR complete, POM + Gradle Module Metadata valid |
| Compile contract | Consumer compiles against both source and binary |
| Runtime contract | Consumer run/integration tests pass in both modes |
| Bytecode/JDK | Published class target matches lowest supported Java runtime |
| Transitives | API/runtime dependencies resolve cleanly from publication |
| Version identity | Source checkout/commit/tag matches candidate without substitution illusion |
| Caches | Snapshot/changing dependency/refresh policies controlled |
| ABI | Separate binary compatibility checks if library promises backward compatibility |
| Integrity | Candidate artifact SHA-256 recorded and verified after publish |
| CI gate | Promote only when both source lane and binary lane pass |
| Regression | Negative control or periodic check proves modes remain independent |
| Production safety | Lab publishes locally; production uses staging and immutable releases |

**Conclusion:** Composite builds solve **co-developing a consumer and library from source** wonderfully via dependency substitution, yet they **do not fully represent the published artifact**. To verify a release, keep the **same consumer dependency coordinates** across two modes: once including the producer source, and once genuinely resolving the published JAR/POM/Module Metadata from a repository. Inspect selection reasons so a “binary test” isn't silently substituted, run compile + runtime contracts on the target JDK, check publication metadata/bytecode, and promote only **the exact artifact** that passed QA.

## 32. Official References

- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html) — included builds, source substitution, module-to-project mapping, disabling global rules per configuration, publication/default variant limitations.
- [Gradle — Dependency Substitution](https://docs.gradle.org/current/userguide/resolution_rules.html#sec:dependency_substitution_rules) — rules for substituting module/project dependencies.
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html) — `group:name:version`, configurations, external modules.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — `dependencies`, `dependencyInsight`.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — MavenPublication, repositories, POM/module metadata, and generated publish tasks.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — API/implementation separation, outgoing compile/runtime variants.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html) — consumer attributes and selected variants.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — Java compiler/toolchain releases, Test/JavaExec launchers.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — verifying downloaded artifact checksums/signatures.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html) — managing resolved versions.
- [Gradle — Java Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — `run` and runtime classpath.
- [Oracle javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html) — `--release` and Java 17 compilation.
- [Oracle javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html) — class-file major/minor, `-verbose`.

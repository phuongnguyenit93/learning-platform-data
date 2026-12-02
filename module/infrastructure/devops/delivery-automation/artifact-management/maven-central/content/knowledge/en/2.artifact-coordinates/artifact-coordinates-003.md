# Distinguishing Main JAR, Sources JAR, and Javadoc JAR

When publishing a Java library to Maven Central, a single version typically includes **three files ending in `.jar`**: the main JAR, sources JAR, and Javadoc JAR. All three are archive files in JAR format, yet serve three distinct purposes: providing compiled code, providing source code, and providing API documentation. Distinguishing them properly helps publishers create complete distributions and helps users understand what IDEs or build systems download each file for.

After this lesson, learners can:

- Identify all three JAR types from filename, internal contents, and `classifier`.
- Explain why applications need the main JAR to compile/run, whereas sources and Javadoc mainly serve reading, debugging, and API lookup.
- Configure Maven or Gradle to generate and attach the JARs to the **exact same version** of a library.
- Inspect the release package before signing and submitting to Maven Central.

## 1. One GAV, Multiple Files With Distinct Roles

A JVM library is fundamentally identified by three **GAV** coordinates:

| Component | Example | Meaning |
|---|---|---|
| `groupId` | `com.example` | Publisher's namespace; real releases must use a namespace you are authorized to use. |
| `artifactId` | `date-utils` | Module/library name. |
| `version` | `1.2.0` | Specific release version. |

With the illustrative GAV `com.example:date-utils:1.2.0`, a version directory in a Maven repository may contain:

```text
com/example/date-utils/1.2.0/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
└── date-utils-1.2.0-javadoc.jar
```

`date-utils-1.2.0.jar` is the **primary artifact** of a module with `jar` packaging; by convention, this file **has no classifier**. The remaining two files share that exact GAV while adding a `classifier`:

- **`sources`**: `date-utils-1.2.0-sources.jar`.
- **`javadoc`**: `date-utils-1.2.0-javadoc.jar`.

`classifier` identifies an artifact variant, not a new version, a new `artifactId`, or part of `groupId`. All three files share the `jar` extension. In Maven, file type (typically `jar`) and classifier are two separate concepts. Full display formats in some tools place `type` and `classifier` in different positions; the filename is the most intuitive way to recognize them.

The `.pom` file in the example **is not a fourth JAR**: the POM stores release metadata, dependency info, and project details. Build tools use the POM to look up and resolve dependencies; it contains no library bytecode. When artifacts are signed, the repository can also hold `.asc` signature files and checksum files; those files do not alter the roles of the three JARs either.

## 2. Comparing the Three JAR Types

| Criterion | Main JAR | Sources JAR | Javadoc JAR |
|---|---|---|---|
| Common name | `artifactId-version.jar` | `artifactId-version-sources.jar` | `artifactId-version-javadoc.jar` |
| Classifier | None | `sources` | `javadoc` |
| Typical contents | `.class`, runtime resources, `META-INF/` | `.java` or `.kt`, relevant source resources | `.html`, CSS, JavaScript, search index |
| Consumer / audience | Compiler, JVM, build tools, dependent apps | Developers, IDEs, debuggers, source readers | Developers, IDEs, API doc viewers |
| Provides compiled classes for apps to call APIs? | **Yes** | **No** | **No** |
| What happens if missing? | Library dependents usually cannot compile/run | Program still runs; harder to read code and debug in IDEs | Program still runs; packaged API docs unavailable |

### 2.1. Main JAR: Code Actually Linked and Executed

Consider a source class:

```java
package com.example.dateutils;

import java.time.LocalDate;

/** Date handling utilities. */
public final class DateFormatter {
    private DateFormatter() {}

    /** Returns the ISO-8601 representation of a date. */
    public static String toIso(LocalDate date) {
        return date.toString();
    }
}
```

After compilation, the main JAR will contain entries like:

```text
META-INF/MANIFEST.MF
com/example/dateutils/DateFormatter.class
```

The `.class` file holds **Java bytecode** loaded by the JVM when an application calls `DateFormatter.toIso(...)`. The JAR may also hold configs, resources, service provider info, and runtime files. Normally, a library's JAR **does not bundle all third-party dependencies inside itself**; dependencies are declared in POM/metadata and resolved by build tools. A *fat JAR* or *uber JAR* is a different packaging model, not an inherent requirement of a main JAR.

A library's main JAR **does not necessarily run with `java -jar`** either: that command fits only when an artifact declares an entry point and is packaged as an executable application. Libraries are typically used by declaring dependencies and calling classes/methods from another program.

### 2.2. Sources JAR: Source Code Matching the Release

The sources JAR contains source files for reading and reference, such as:

```text
com/example/dateutils/DateFormatter.java
```

When users set breakpoints, open method definitions, or select *Go to Declaration* in an IDE, the sources JAR enables the IDE to display **actual source code** instead of showing only class signatures or bytecode decompiled from `.class`. For Kotlin libraries, source files can carry the `.kt` extension.

The sources JAR **is not placed on the classpath in place of the main JAR**: `.java` source inside is not bytecode the JVM can load. Nor does it make consuming applications run faster or alter runtime behavior. The quality of a sources JAR depends on whether packaged sources match the **exact commit/contents** that built the main JAR. If sources belong to the wrong version, the IDE can show lines differing from executing bytecode, causing confusion while debugging.

Before releasing, verify that sources going into the sources JAR do not accidentally contain private keys, tokens, secret configs, or internal files. For public libraries, the sources JAR can be downloaded and read just like any other public artifact.

### 2.3. Javadoc JAR: HTML API Documentation

The Javadoc JAR contains **generated API documentation**, usually built from Javadoc comments and public class/method declarations. For the example class above, contents may include:

```text
index.html
com/example/dateutils/package-summary.html
com/example/dateutils/DateFormatter.html
stylesheet.css
```

Documentation viewers or IDEs can open these pages to explain parameters, return types, API purpose, and usage notes. `/** ... */` comments in source are the input to the Javadoc tool; **the Javadoc JAR holds generated documentation output**, not a copy of all `.java` files.

The Javadoc JAR is still a JAR file because JAR is a ZIP archive format; inside it is primarily HTML and presentation assets. Never run `java -jar ...-javadoc.jar` to execute a library. Having a Javadoc JAR also does not guarantee useful documentation: you must write meaningful comments, choose the right API scope, and verify doc generation succeeds.

## 3. What Happens When an Application Declares a Dependency?

A Maven application can declare:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>date-utils</artifactId>
    <version>1.2.0</version>
</dependency>
```

With Gradle Kotlin DSL, the equivalent usage is:

```kotlin
dependencies {
    implementation("com.example:date-utils:1.2.0")
}
```

Both declarations **request the primary artifact by default** along with dependency metadata; they do not turn sources or Javadoc into executable libraries. IDEs may additionally download `sources` or `javadoc` variants to assist code reading and documentation lookup, depending on configuration and repository availability. Thus, seeing an IDE download `-sources.jar` does not mean two JARs are running simultaneously on the JVM.

Common observations:

1. **Main JAR present, sources JAR missing:** program compiles/runs, yet the IDE may show only method signatures or decompiled code.
2. **Main JAR present, Javadoc JAR missing:** program compiles/runs, yet packaged API docs are unavailable for IDE lookup.
3. **Sources and Javadoc present yet main JAR missing:** those auxiliary files do not supply `.class` files as substitutes; ordinary dependencies cannot function properly.
4. **Wrong classifier name**, such as `-source.jar` instead of `-sources.jar`: systems/IDEs looking for the standard `sources` classifier fail to match the file automatically.

## 4. Generating All Three JARs in Maven

For a Maven project with `<packaging>jar</packaging>`, the default packaging lifecycle produces the main JAR. To attach the two auxiliary files, declare plugins for sources and Javadoc in `pom.xml`. The snippet below illustrates the `<build>` section; plugin versions are pinned for reproducible builds:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-source-plugin</artifactId>
            <version>3.3.1</version>
            <executions>
                <execution>
                    <id>attach-sources</id>
                    <phase>package</phase>
                    <goals>
                        <goal>jar-no-fork</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <phase>package</phase>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

When running:

```shell
mvn clean package
```

with `artifactId=date-utils` and `version=1.2.0`, the `target/` directory is expected to contain:

```text
target/
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
└── date-utils-1.2.0-javadoc.jar
```

`maven-source-plugin` attaches the file with classifier `sources`; `maven-javadoc-plugin` attaches the file with classifier `javadoc` to the same Maven project. If API or Javadoc comment issues cause doc generation to fail, fix the root cause before releasing. This example focuses on the three JARs; a POM eligible for Maven Central publishing also needs appropriate project metadata, license/SCM info, and artifact signing per the publishing workflow.

## 5. Generating All Three JARs in Gradle

For a **Java Library** project using Gradle Kotlin DSL (`build.gradle.kts`), you can enable tasks generating both the sources JAR and Javadoc JAR:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("date-utils")
                description.set("Date handling utilities")
            }
        }
    }
}
```

In the snippet above, `withSourcesJar()` creates the `sources` variant and `withJavadocJar()` creates the `javadoc` variant. `from(components["java"])` binds artifacts of the Java component to the Maven publication so they publish alongside the main JAR under the same GAV. Plugins/tasks for Maven Central publishing and GPG signing are configured additionally in real workflows; this snippet illustrates **building and attaching the exact three JARs**.

You can run `./gradlew clean build` to verify the build or `./gradlew publishToMavenLocal` to test the Maven publication in the local repository (on Windows you can use `gradlew.bat`). With the configuration above, these JAR files are expected in `build/libs/`:

```text
build/libs/
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
└── date-utils-1.2.0-javadoc.jar
```

Real releases must ensure artifacts attach to the right publication. Never create a publication holding only the main JAR and assume Gradle will automatically append the two auxiliary files to that publication.

## 6. Inspecting Before Signing and Publishing to Maven Central

**Step 1 — Check names and coordinates.** Verify the three JARs share the same `artifactId` and `version`, with only sources and Javadoc carrying their respective classifiers. The POM must point to the exact module GAV, declaring required dependencies and metadata. For real projects, `groupId` must belong to a namespace with verified ownership.

**Step 2 — Inspect contents of each JAR.** The `jar` tool included with the JDK can list files:

```shell
jar tf target/date-utils-1.2.0.jar
jar tf target/date-utils-1.2.0-sources.jar
jar tf target/date-utils-1.2.0-javadoc.jar
```

Replace `target/` with `build/libs/` when using Gradle. In the output, the main JAR must contain compiled API `.class` files; the sources JAR must contain matching `.java` files; the Javadoc JAR must contain `index.html` and API doc pages. Looking only at the three filenames without inspecting inside can miss empty JARs or mispackaged contents.

**Step 3 — Cross-check against source and API.** Use a controlled source revision to produce all three JARs. Spot-check a representative public class: `.class` exists in the main JAR, `.java` exists in the sources JAR, and the corresponding doc page exists in the Javadoc JAR. If the project exposes no public API or intentionally omits certain docs, verify against the project's actual structure rather than imposing hypothetical filenames.

**Step 4 — Test the user path.** Install the test release into Maven local or a test repository, create a sample app declaring only the GAV, and confirm build tools resolve the main JAR and dependencies. In an IDE, try opening a class's source and docs to verify attachments link properly.

**Step 5 — Finalize the release package.** Only after contents are verified should you sign required artifacts (typically main JAR, sources JAR, Javadoc JAR, and POM) and run verification steps in the Maven Central publishing workflow. Maven Central stores releases by immutable version; if a bug is found post-publish, standard practice is releasing a **new version** instead of overwriting old version contents.

### Common Mistakes

| Symptom | Cause to check | Remediation |
|---|---|---|
| IDE shows only decompiled code | Missing `-sources.jar`, wrong classifier, or sources file version mismatch | Generate sources JAR from exact source and attach classifier `sources` to publication |
| API documentation unavailable | Missing `-javadoc.jar`, doc generation failed, or missing public API comments | Run Javadoc task, inspect HTML pages, and attach classifier `javadoc` |
| `ClassNotFoundException` despite `-sources.jar` existing | Missing main JAR or required runtime dependencies | Check main JAR, POM, and dependency tree |
| Three JARs have different versions | Built/published from mismatched runs or version configs | Use a single consistent version and release build |
| Repository directory has all JARs yet consumer cannot fetch sources | File not attached properly to Maven publication or non-standard name/classifier | Check publication contents, actual filenames, and coordinates in repository |

## 7. Self-Check Exercise

A repository holds four files:

```text
calc-kit-2.4.0.jar
calc-kit-2.4.0-sources.jar
calc-kit-2.4.0-javadoc.jar
calc-kit-2.4.0.pom
```

Answer:

1. Which file provides bytecode so another application can call `Calculator.add()`? **`calc-kit-2.4.0.jar`**.
2. Which file lets an IDE open the `Calculator` class definition as source code? **`calc-kit-2.4.0-sources.jar`**.
3. Which file contains HTML pages describing the `Calculator` API? **`calc-kit-2.4.0-javadoc.jar`**.
4. Which file declares dependencies and release metadata? **`calc-kit-2.4.0.pom`**.
5. If an IDE fails to download the sources JAR, does the application's runtime necessarily break? **No**; runtime depends primarily on the main JAR and required dependencies.

When building a JVM library for distribution via Maven Central, think of **the main JAR as the runnable product inside consuming applications**, **the sources JAR as the source reference for humans and IDEs**, and **the Javadoc JAR as the API documentation bundle for lookup**. All three files belong to one GAV version; classifiers distinguish their roles during consumption and publishing.

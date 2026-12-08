# Javadoc, sources JAR, and accompanying library documentation

**Topic:** Gradle Build Tool  
**Knowledge area:** Java Projects

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Javadoc HTML**, **Javadoc JAR**, **sources JAR**, **binary JAR**, README, usage guides, LICENSE, and documentation inside metadata when releasing a Java library.
2. Write useful Javadoc for a **public API** in Java 17, properly using `@param`, `@return`, `@throws`, `@since`, `@deprecated`, and inline tags such as `{@link ...}` and `{@code ...}`.
3. Use the **javadoc**, **sourcesJar**, **javadocJar**, and **jar** tasks, along with the **withSourcesJar()** and **withJavadocJar()** APIs of Gradle's Java Plugin / Java Library Plugin.
4. Understand default outputs, **archive classifiers**, and how to inspect files inside each JAR/ZIP without confusing sources with bytecode or HTML docs.
5. Create a standalone **Gradle Groovy DSL + Java 17** project that produces a library, Javadoc site, two standard documentation JARs, and a separate guide ZIP.
6. Package **LICENSE into the binary JAR** when project licensing policy calls for it, and attach README/guides in a documentation archive if genuinely needed.
7. Use **maven-publish** and **from components.java** to publish the main JAR and documentation variants; understand the limits of custom artifacts attached directly to a publication.
8. Analyze risks of broken Javadoc, source data leaks, duplicate packaged artifacts, missing metadata, IDEs failing to fetch sources, or consumers having only binaries.
9. Design a verification workflow for a library before pushing to a repository/CI.

**Key message:** A developer-friendly library consists of more than `.class` files. The **binary JAR** is for execution, the **sources JAR** lets readers/IDEs browse source code, **Javadoc** specifies the API contract, and README/LICENSE/guides plus metadata tell users how to install, use, upgrade, and comply with terms. Each part has its own role, Gradle configuration, and distribution path.

## 1. Map of artifacts and documentation types

Suppose a library has Maven coordinates:

~~~text
group    = edu.example
artifact = docs-library
version  = 1.0.0
~~~

After building/publishing, we may see:

| Artifact or document | Example name | Contents | How it is used |
|---|---|---|---|
| **Binary JAR** | docs-library-1.0.0.jar | `.class` bytecode, resources, manifest, and packaged legal files if configured | Classpath/module path to compile/run consuming apps |
| **Sources JAR** | docs-library-1.0.0-sources.jar | `.java` sources (and relevant sources from the source set) | IDEs download/attach to browse source, debug, and navigate |
| **Javadoc HTML** | build/docs/javadoc/index.html | HTML pages for the Java API | Read locally or hosted on a documentation website |
| **Javadoc JAR** | docs-library-1.0.0-javadoc.jar | HTML, CSS, JS, and Javadoc files packaged into a JAR | Repositories/IDEs fetch version-matched API docs |
| **README** | README.md | Purpose, installation, quick examples, limitations | Git repository, release pages, overview |
| **Usage guide** | docs/USAGE.md | Detailed guides, scenarios, and migration | Read in repository/site/attachments |
| **LICENSE / NOTICE** | LICENSE, NOTICE | Usage rights, copyright, and required legal notices | Ensures compliant distribution; not generated API docs |
| **Extra Docs ZIP** | docs-library-1.0.0-docs.zip | Selected README, guides, and legal files | Downloaded manually if provided by publisher |
| **POM and Gradle Module Metadata** | .pom, .module | Coordinates, dependencies, variants/publication metadata | Build tools resolve and identify the module |

**Note:** Javadoc JARs and sources JARs are **not dependencies to add to `runtimeClasspath`**. IDEs or lookup tools fetch them when needed. Running a Java application does not require `sources.jar` or `javadoc.jar`, aside from very specialized workflows that inspect them directly.

### 1.1. Do not confuse documentation with dependency metadata

- **Javadoc** documents how to call public classes/methods.
- **Sources JAR** supplies source code for reading.
- **POM/Gradle Module Metadata** describes how a component is resolved and which modules it depends on.
- **README** provides onboarding and usage instructions.
- **LICENSE** governs legal rights; Javadoc does not replace a license.
- **Release notes/changelog** document changes across versions, which cannot be deduced from a sources JAR.

If a user downloads only the binary JAR, they can compile against it yet may struggle to understand the API. Conversely, publishing `javadoc.jar` without a binary JAR normally still leaves consumers unable to compile or run the library.

### 1.2. Classifiers vs. module versions

For Maven artifacts sharing `group:artifact:version`:

~~~text
docs-library-1.0.0.jar          -> main artifact, no classifier
docs-library-1.0.0-sources.jar  -> classifier sources
docs-library-1.0.0-javadoc.jar  -> classifier javadoc
docs-library-1.0.0-docs.zip     -> classifier docs, extension zip
~~~

A classifier identifies **an accompanying artifact kind for the same release**, not a different version. Do not create a separate `artifactId` like `docs-library-sources` merely to represent a standard Maven sources archive.

## 2. What is Javadoc?

**Javadoc** is a tool that generates API documentation from Java sources and special doc comments. The JDK supplies the `javadoc` tool; Gradle's Java Plugin supplies the **javadoc** task to invoke it with configured sources, classpath, destination, and options.

A regular comment:

~~~java
// Uppercase the name.
public String upper(String value) {
    return value.toUpperCase();
}
~~~

does not automatically become API documentation. A Javadoc comment uses syntax **`/**`** starting with two asterisks and ending with **`*/`**:

~~~java
/**
 * Converts a string to uppercase.
 *
 * @param value the input string
 * @return the converted string
 */
public String upper(String value) {
    return value.toUpperCase();
}
~~~

Documentation describes the **API usage contract**: parameter meaning, return values, nullability, possible exceptions, immutability, thread-safety, and key assumptions. Do not merely restate the method name with "This method does something."

### 2.1. Commonly used tags

| Syntax | Purpose | Note |
|---|---|---|
| `@param` | Describes a parameter or type parameter | Do not omit parameters on public APIs |
| `@return` | Describes the return value | Omit on constructors and `void` methods |
| `@throws` / `@exception` | Conditions under which the method throws an exception | Explain the condition, not just the exception name |
| `@since` | Version in which the API appeared | Version conventions must stay consistent |
| `@deprecated` | Reason for deprecation and replacement API | Pair with Java `@Deprecated` and removal lifecycle |
| `{@link SomeClass}` | Links to a type/member in API docs | Target name/type must resolve during generation |
| `{@code text}` | Displays inline code and escapes content as code | Ideal for class/method names and special characters |
| `@see` | "See also" reference link | Useful for closely related APIs |
| `@implNote` | Implementation note when genuinely needed | Avoid accidentally turning internals into a contract |
| `@apiNote` | Guidance on using the API | Use where appropriate in Javadoc style |

**Note on Markdown:** Javadoc tags live inside `.java` files, not Gradle commands. The `javadoc` task processes them when generating HTML. Do not put `@param` tags in README expecting Gradle to generate method pages from them.

### 2.2. Public Javadoc should be accurate and helpful

Complete example:

~~~java
package edu.example.text;

/**
 * Utilities for producing greeting messages.
 *
 * <p>This class is stateless and may be called concurrently
 * from multiple threads with independent arguments.</p>
 *
 * @since 1.0.0
 */
public final class Greeter {

    private Greeter() {
    }

    /**
     * Builds a greeting with leading and trailing whitespace trimmed.
     *
     * <p>Example: {@code hello(" Lan ")} returns
     * {@code "Xin chào, Lan!"}.</p>
     *
     * @param name recipient name; must not be null or blank
     * @return Vietnamese greeting ending with an exclamation mark
     * @throws IllegalArgumentException if name is null or blank
     * @since 1.0.0
     * @see #hello(String)
     */
    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
~~~

This Javadoc clearly states:
- The `name` input must be valid.
- The output strips leading/trailing whitespace and appends an exclamation mark.
- Null/blank causes the method to throw `IllegalArgumentException`.
- Includes an example verifiable in Java 17.
- The method relies on no mutable global state.

**Never write Javadoc that contradicts the code.** If the method throws `IllegalArgumentException`, do not document `@throws NullPointerException`. When changing behavior, update docs alongside the source; outdated docs can be worse than missing docs.

### 2.3. `package-info.java`

When a package has multiple public types, place the package description in `package-info.java`:

~~~java
/**
 * String greeting API with consistent input handling.
 *
 * <p>Primary entry point: {@link edu.example.text.Greeter}.</p>
 *
 * @since 1.0.0
 */
package edu.example.text;
~~~

Save it in the exact folder **`src/main/java/edu/example/text/package-info.java`**. Javadoc uses this to build the package summary page. Do not write a `package-info.java` with the wrong package or outside the source set expecting the `javadoc` task to discover it.

### 2.4. Public/protected and the actual API

Standard Javadoc focuses on APIs that users can call from outside the package, rather than dumping every private implementation detail. The `javadoc` command offers visibility options, typically targeting `public`/`protected` depending on goals.

With the Java Library Plugin, `api`/`implementation` dependencies and JPMS exports also shape public API design, yet **they do not automatically restrict Javadoc to only the packages you consider stable**. Review published public classes, avoid exposing internal packages via unintended public classes, and do not assume omitting Javadoc makes a method "private."

### 2.5. Linking to external APIs

Javadoc supports intra-project links via `{@link Type}` or `{@link #method()}`, and can use link options to point to external JDK/API docs. For external links, ensure documentation URLs match the Java version and are reachable in the build environment; in offline CI, fetching link metadata can fail or slow builds down.

Do not disable all `doclint` checks to hide broken links or malformed HTML and claim documentation quality PASSES. To fix warnings, fix the Javadoc comments first; adjust options only after understanding why.

## 3. Java Plugin and built-in documentation tasks

The core Java Plugin creates the **javadoc** task for the `main` source set. The Java Library Plugin extends the Java Plugin, so it includes this task too.

A basic Java build:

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

With main sources under `src/main/java`, Gradle knows the sources and compile classpath needed to generate Javadoc.

### 3.1. The `javadoc` task

Run:

~~~bash
./gradlew javadoc
~~~

HTML API docs are placed by default under:

~~~text
build/docs/javadoc/
    index.html
    edu/example/text/Greeter.html
    ...
~~~

Actual HTML/class filenames depend on packages and the JDK doclet. `index.html` is the entry point for viewing the docs. If there are no Java sources or documentable APIs, the output may be empty or differ from expectations; that does not mean Gradle invents a public API.

### 3.2. Configuring charset and encoding

When sources contain Vietnamese characters:

~~~groovy
tasks.named('javadoc', Javadoc) {
    options.encoding = 'UTF-8'
    options.charSet = 'UTF-8'
    options.docEncoding = 'UTF-8'
}
~~~

- **encoding** governs how the `javadoc` tool reads input sources.
- **charSet** is the charset declared in the generated HTML output.
- **docEncoding** controls the encoding used when writing documentation files.
- `.java`/README files must be saved in actual UTF-8; build script settings alone cannot repair files saved in the wrong encoding.

With Java 17, keep `@param`/`@return`/`@throws` accurate. Javadoc warnings can fail the build depending on options, doclint, and toolchain. Do not set `options.failOnError = false` as a permanent workaround without inspecting warnings.

### 3.3. Custom output path

Example using the lazy destination property of the `Javadoc` task:

~~~groovy
tasks.named('javadoc', Javadoc) {
    destinationDirectory = layout.buildDirectory.dir('api-docs')
}
~~~

HTML files then go to `build/api-docs` instead of the default. **Do not** change this path in the lab if following the default path table; this snippet is an optional alternative.

### 3.4. Javadoc requires the proper dependency classpath

If the public API exposes types from an external library, Javadoc must resolve those types. The Java Plugin supplies the source set's classpath to the `javadoc` task. Missing dependencies or mixing up `api`/`implementation`/`compileOnlyApi` can prevent Javadoc from resolving classes.

Javadoc does not automatically download undeclared libraries just because `{@link SomeClass}` appears in a comment. If a class is missing from source/classpath, fix dependencies or links rather than deleting the tag and pretending the problem is solved.

## 4. Creating a sources JAR with `withSourcesJar()`

In the Java / Java Library Plugin:

~~~groovy
plugins {
    id 'java-library'
}

java {
    withSourcesJar()
}
~~~

The `withSourcesJar()` API performs two important actions:

1. Registers the **sourcesJar** task packaging sources of the `main` feature.
2. Registers a **documentation variant** on the Java component and wires `sourcesJar` into **assemble**.

For project `docs-library` version `1.0.0`, the typical output is:

~~~text
build/libs/docs-library-1.0.0-sources.jar
~~~

To build standalone:

~~~bash
./gradlew sourcesJar
~~~

To inspect contents:

~~~bash
jar --list --file build/libs/docs-library-1.0.0-sources.jar
~~~

Expected source entries include:

~~~text
edu/example/text/Greeter.java
edu/example/text/package-info.java
~~~

**`sources.jar` contains `.java` files**, not a JAR meant for running the application. IDEs normally download the source artifact from the module repository, enabling Ctrl/Cmd+click into methods, viewing doc comments, and source-level debugging (when class and source match versions).

### 4.1. Why not write a custom `sourcesJar` task yourself?

You may see older build scripts like:

~~~groovy
tasks.register('sourcesJar', Jar) {
    archiveClassifier.set('sources')
    from sourceSets.main.allSource
}
~~~

This is a **manually created task**, not recommended alongside `withSourcesJar()`. In modern Gradle's Java Plugin, `withSourcesJar()` already handles task creation, naming, `assemble`, and documentation variants. Creating another task with the same name can cause name collisions or hard-to-manage publications.

**Use the built-in API first**, and write custom tasks only when requirements clearly diverge (code generation, nonstandard languages, selective packaging).

### 4.2. Should generated sources go into the sources JAR?

If the public API includes Java sources produced by a generator task (such as a code generator), the sources JAR needs a consistent policy:
- Published sources must match the published bytecode.
- Generated sources must carry the producer dependency (Provider/task output), never reading an uncreated directory.
- Consider security and licensing if generated code contains sensitive details.
- Never treat every `build/` directory as publishable source.

When needed, configure source sets and tasks using proper Gradle APIs so the source producer and JARs share task dependencies. Do not merely copy an arbitrary output folder expecting `sourcesJar` to infer task ordering.

### 4.3. Source artifacts and source mapping

**A sources JAR does not guarantee 100% accurate debugging** if:
- The compiler generates bridge/synthetic methods.
- Sources were transformed/shaded before packaging the JAR.
- Binaries and sources have mismatched versions.
- Annotation processors/code generation introduce bytecode differences.

IDEs require sources and binaries from **the same release**; never publish new sources alongside old binaries under the same version.

## 5. Creating a Javadoc JAR with `withJavadocJar()`

In the Java / Java Library Plugin:

~~~groovy
plugins {
    id 'java-library'
}

java {
    withJavadocJar()
}
~~~

This API:
1. Uses the **javadoc** task to generate HTML for the `main` feature.
2. Registers the **javadocJar** task packaging the `javadoc` output into a JAR with classifier **javadoc**.
3. Attaches a documentation variant to the Java component and wires the task into **assemble**.

For project `docs-library` version `1.0.0`:

~~~text
build/libs/docs-library-1.0.0-javadoc.jar
~~~

Build:

~~~bash
./gradlew javadocJar
~~~

Inspect:

~~~bash
jar --list --file build/libs/docs-library-1.0.0-javadoc.jar
~~~

Inside you typically see:

~~~text
index.html
edu/example/text/Greeter.html
...
~~~

**A Javadoc JAR is not a Java sources JAR.** It contains HTML/doc assets, not used directly for Java runtime class loading.

### 5.1. Running `javadoc` alone vs. calling `javadocJar`

| Task | Direct output |
|---|---|
| **javadoc** | HTML docs tree in `build/docs/javadoc` (default) |
| **javadocJar** | JAR compressing the HTML docs tree, depending on the `javadoc` producer |
| **sourcesJar** | JAR containing Java sources |
| **jar** | Binary JAR of the library |
| **assemble** | Assembly artifacts, including `jar` and enabled docs JARs |
| **publish** | Artifacts/metadata to configured publication(s) and repositories |

Invoking `javadocJar` automatically causes `javadoc` to run first if outputs are not ready. You do not need to write `dependsOn(javadoc)` manually when using `withJavadocJar()`.

### 5.2. `javadocJar` does not automatically include README

A `README.md` at project root is not part of `javadoc` task outputs, so **it is not automatically inside `javadocJar`**. To publish guides, you have options:
- Host README/guides on a documentation site and link from README/POM.
- Create a separate docs ZIP archive with an explicit classifier.
- Include valid supplementary docs in Javadoc via `doc-files` or copy specs with proper ownership.

Do not stuff `README` into `javadocJar` assuming every IDE will render it as Java API docs; IDEs normally look for `index.html` and package-structured pages.

## 6. What should library documentation include?

A library package aimed at users should answer these questions:

| Document | Recommended content |
|---|---|
| **README.md** | Problem solved by the library, version, Java compatibility, how to add dependency, quick start, API docs link |
| **Javadoc** | Public types/methods, `@param`/`@return`/`@throws`, version introduced, deprecation lifecycle |
| **Sources JAR** | Exact source of the release, sufficient for IDE navigation/debugging |
| **LICENSE** | License governing code and artifacts; must be exact legal text chosen by the owner |
| **NOTICE** | Copyright/attribution notices when required by license policy or third-party materials |
| **CHANGELOG.md** | Breaking changes, deprecations, fixes, migration notes per version |
| **docs/** | Use-case guides, threading, performance, migration, FAQ |
| **POM/Module Metadata** | Group, artifact, version, dependencies, license/developer/SCM metadata where appropriate |
| **Examples** | Compilable/runnable Java 17 samples, reliable output, test instructions |
| **Security policy** | How to report security issues, supported versions; depending on release scale |

**Not every document belongs in a single JAR.** README/changelog usually serve the repository/site; LICENSE or NOTICE are sometimes placed in `META-INF` of the binary; sources/Javadoc are published under standard classifiers; extra guides can be a ZIP or website. Organize based on consumers and legal requirements of the project.

### 6.1. LICENSE is not text for AI to guess

Copyright and licensing depend on **the owner, third-party code, and distribution terms**. The lab example has an illustrative LICENSE for tutorial testing; before real publication, replace it with the license chosen by the owner and verify third-party notice obligations.

Do not:
- Declare Apache-2.0/MIT in the POM while the LICENSE file says something else.
- Strip a dependency's NOTICE just to shrink an artifact.
- Claim third-party vendor sample code carries redistribution rights.
- Package secrets, private keys, or internal endpoints inside a sources JAR.

### 6.2. POM metadata does not replace README

Maven POM and Gradle Module Metadata help build tools understand the module. A POM can declare:
- name, description, url,
- licenses,
- developers,
- scm,
- dependencies,
- groupId/artifactId/version.

These fields are essential for public publishing, yet cannot replace a clear quick start. Conversely, a readable README does not let Gradle resolve transitive dependencies if published metadata is wrong.

## 7. Complete Lab: Java 17 library with Javadoc, sources, and docs

We build a Groovy DSL project with no external libraries. After building, we get:
- Binary JAR containing `Greeter.class`.
- Sources JAR containing `Greeter.java` and `package-info.java`.
- HTML docs from `javadoc`.
- Javadoc JAR containing the HTML pages.
- An extra docs ZIP containing `README.md`, `docs/USAGE.md`, and `LICENSE`.
- A Maven publication written to **a local directory under `build/`** for testing, without uploading to Maven Central.

### 7.1. Requirements

Requires **JDK 17**, a Gradle version compatible with Java 17, and the project's Gradle Wrapper (recommended). The `javadoc` tool is part of the JDK; **a JRE alone lacks the `javadoc` tool**.

If the project lacks a Wrapper yet, use an installed compatible Gradle to run **`gradle wrapper`** once, then use `./gradlew` or `.\gradlew.bat`. The examples need no Maven Central access to resolve library source dependencies; a Gradle distribution may need to be downloaded the first time the Wrapper is generated/run.

Structure:

~~~text
docs-library/
├── settings.gradle
├── build.gradle
├── README.md
├── LICENSE
├── docs/
│   └── USAGE.md
├── consumer/
│   └── demo/
│       └── Main.java
├── gradlew                       # generated by Wrapper
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    └── main/
        └── java/
            └── edu/example/text/
                ├── Greeter.java
                └── package-info.java
~~~

**Note:** `consumer/demo/Main.java` is a standalone Java program used to test the built artifact with `javac`/`java`. It does **not** belong to the Gradle library's `main` sourceSet and is not automatically included in the binary JAR.

### 7.2. `settings.gradle`

~~~groovy
rootProject.name = 'docs-library'
~~~

### 7.3. `build.gradle` — complete

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'edu.example'
version = '1.0.0'
description = 'Greeting library demonstrating API documentation'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }

    // Two standard Gradle documentation tasks/variants.
    withSourcesJar()
    withJavadocJar()
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

tasks.named('javadoc', Javadoc) {
    options.encoding = 'UTF-8'
    options.charSet = 'UTF-8'
    options.docEncoding = 'UTF-8'
}

// When distributing the binary, attach the project's own legal file.
tasks.named('jar', Jar) {
    from('LICENSE') {
        into 'META-INF'
        rename { 'LICENSE.txt' }
    }
}

// Separate guide archive; does not replace sourcesJar/javadocJar.
def docsZip = tasks.register('docsZip', Zip) {
    group = 'documentation'
    description = 'Packages illustrative README, guides, and license'

    archiveClassifier.set('docs')

    from('README.md')
    from('docs') {
        into 'guides'
    }
    from('LICENSE') {
        into 'legal'
    }
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            // Includes binary + sources + Javadoc variants.
            from components.java

            // Extra ZIP attached directly as a custom artifact.
            artifact docsZip

            pom {
                name = 'Docs Library'
                description = 'Java 17 library demonstrating artifacts and Javadoc'
            }
        }
    }
    repositories {
        maven {
            name = 'demo'
            url = layout.buildDirectory.dir('demo-repo')
        }
    }
}
~~~

**Meaning of each section:**

1. **`java-library`** provides Java compilation, Javadoc, and the library Java component.
2. **`maven-publish`** provides `MavenPublication` and the `publish` task.
3. **`group`/`version`** determine module identity and archive naming by convention.
4. **`withSourcesJar`/`withJavadocJar`** add tasks and documentation variants to the Java component.
5. **`tasks.named('javadoc', Javadoc)`** configures the tool without executing it during configuration.
6. **`jar.from('LICENSE')`** places the legal file at `META-INF/LICENSE.txt` inside the binary JAR.
7. **`docsZip`** creates a separate guide ZIP with classifier `docs`.
8. **`from components.java`** adds the main JAR, sources JAR, and Javadoc JAR to the publication.
9. **`artifact docsZip`** adds the extra ZIP under the same Maven coordinates with classifier `docs`; this is a custom artifact outside the standard documentation variants model.
10. **The `demo` repository** is a local `build/demo-repo` directory for self-verification without uploading artifacts over the network.

**Do not** add `artifact tasks.named('sourcesJar')` or `artifact tasks.named('javadocJar')` again to the same `MavenPublication` in this example. They are already part of `components.java` via `withSourcesJar()`/`withJavadocJar()`; attaching them again can cause duplicate classifier/extension errors or warnings.

**Do not add `repositories { mavenCentral() }`** in this example, because library sources use no external modules. If you add external Java dependencies, configure dependency repositories in the proper place; do not confuse **where Java libraries are resolved from** with **where `maven-publish` publishes to**.

### 7.4. File `Greeter.java`

**`src/main/java/edu/example/text/Greeter.java`**

~~~java
package edu.example.text;

/**
 * Simple greeting API with clear input-handling rules.
 *
 * <p>This class holds no mutable state.</p>
 *
 * @since 1.0.0
 */
public final class Greeter {

    private Greeter() {
    }

    /**
     * Returns a greeting for the recipient.
     *
     * <p>Example: {@code hello(" Lan ")} returns
     * {@code "Xin chào, Lan!"}.</p>
     *
     * @param name name to greet; must not be null or blank
     * @return Vietnamese greeting with leading/trailing whitespace stripped
     * @throws IllegalArgumentException if name is null or blank
     * @since 1.0.0
     */
    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        return "Xin chào, " + name.strip() + "!";
    }
}
~~~

**Logic verification:** For `" Lan "`, `isBlank()` returns `false`; `strip()` returns `"Lan"`; the method returns `"Xin chào, Lan!"`. For `null` or whitespace-only strings, the method throws `IllegalArgumentException` before calling `strip()`.

The `final` class and `private` constructor express the utility class pattern: callers invoke static methods rather than instantiating the class.

### 7.5. File `package-info.java`

**`src/main/java/edu/example/text/package-info.java`**

~~~java
/**
 * APIs for creating greetings in Java 17.
 *
 * <p>Use {@link edu.example.text.Greeter#hello(String)}
 * to produce messages and refer to the method Javadoc
 * for name-handling rules.</p>
 *
 * @since 1.0.0
 */
package edu.example.text;
~~~

The package comment contributes to the package summary page in the `javadoc` task output. The reference link to `Greeter#hello(String)` points to an actual method in the same source set.

### 7.6. `README.md`

**`README.md`**

~~~markdown
# Docs Library

Small Java 17 library demonstrating public API and release documentation.

## Installation once published to a repository

Group: edu.example
Artifact: docs-library
Version: 1.0.0

Consumer Gradle Groovy DSL:

    repositories {
        maven {
            url = uri('/path/to/local/demo-repo')
        }
    }

    dependencies {
        implementation 'edu.example:docs-library:1.0.0'
    }

The repository path is an example; replace it with the real published location.

## Usage

    import edu.example.text.Greeter;
    System.out.println(Greeter.hello("Lan"));

Result: Xin chào, Lan!

## Documentation

- API Javadoc: build/docs/javadoc/index.html during local build
- Sources JAR and Javadoc JAR are published alongside the binary JAR
- Guide: docs/USAGE.md
~~~

Inside README, four-space indented blocks are valid Markdown code blocks. The example repository path is merely illustrative; when a consumer runs elsewhere, it must point to the actual repository where the publication was pushed.

### 7.7. `docs/USAGE.md`

**`docs/USAGE.md`**

~~~markdown
# Docs Library Usage Guide

## Rules

Greeter.hello(name) strips leading/trailing whitespace and prepends a Vietnamese greeting.
If name is null or blank, the method throws IllegalArgumentException.

## Examples

- hello("Lan") -> "Xin chào, Lan!"
- hello("  Minh  ") -> "Xin chào, Minh!"
- hello("   ") -> IllegalArgumentException

## Compatibility

The demo project uses a Java 17 toolchain.
For a real release, test supported Java runtimes
and document version/JDK limits.

## Troubleshooting

If Greeter cannot be imported, verify repository coordinates,
group/artifact/version, and consumer runtime/compile classpaths.
~~~

README onboards newcomers quickly, while USAGE goes deeper. **You do not need** to cram all of this into every method's Javadoc comment; different document types serve different needs.

### 7.8. `LICENSE` used in the example

**`LICENSE`**

~~~text
Tutorial-only example licensing notice.

This file is illustrative and does not grant a real-world
license for unrelated code. Before distributing a real library,
the copyright holder must choose and include an appropriate
complete license and any required notices.
~~~

This file is **illustrative tutorial content**, not a standard license text suitable for real distribution. For a real product, **replace it with a valid LICENSE** approved by the owner and check NOTICE/attribution obligations. The lab intentionally avoids declaring a POM license that contradicts the file content, and does not present this sample as ready for public release.

### 7.9. Building the binary JAR, sources, Javadoc, and ZIP

Linux/macOS:

~~~bash
./gradlew clean jar sourcesJar javadoc javadocJar docsZip
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean jar sourcesJar javadoc javadocJar docsZip
~~~

If the build succeeds, expected outputs are:

~~~text
build/
├── classes/java/main/
│   └── edu/example/text/Greeter.class
├── docs/javadoc/
│   ├── index.html
│   └── edu/example/text/Greeter.html
├── libs/
│   ├── docs-library-1.0.0.jar
│   ├── docs-library-1.0.0-sources.jar
│   └── docs-library-1.0.0-javadoc.jar
└── distributions/
    └── docs-library-1.0.0-docs.zip
~~~

Auxiliary files generated by Javadoc/doclet may vary by JDK; the tree above lists key files to verify.

**Use JDK's `jar` tool to inspect contents:**

~~~bash
jar --list --file build/libs/docs-library-1.0.0.jar
jar --list --file build/libs/docs-library-1.0.0-sources.jar
jar --list --file build/libs/docs-library-1.0.0-javadoc.jar
jar --list --file build/distributions/docs-library-1.0.0-docs.zip
~~~

**Expected entries:**

| Archive | Verification entry |
|---|---|
| Binary | `edu/example/text/Greeter.class` |
| Binary | `META-INF/LICENSE.txt` |
| Sources | `edu/example/text/Greeter.java` |
| Sources | `edu/example/text/package-info.java` |
| Javadoc | `index.html` |
| Javadoc | `edu/example/text/Greeter.html` |
| Docs ZIP | `README.md` |
| Docs ZIP | `guides/USAGE.md` |
| Docs ZIP | `legal/LICENSE` |

**Note:** `jar --list` can read ZIP archives created in standard ZIP format, so it works for `docs.zip` in the lab. You can also use `unzip -l` where `unzip` is installed. Exact entry ordering, timestamps, manifest details, and remaining assets should not be hardcoded as fixed stdout of a build task.

### 7.10. Inspecting source and HTML locally

Open **`build/docs/javadoc/index.html`** in a browser or IDE file viewer. Locate `Greeter`, the `hello(String)` method signature, parameter description, return value, `IllegalArgumentException` condition, and `@since`.

If Vietnamese characters render improperly in HTML:
1. Check that `.java` files are saved in UTF-8.
2. Check `options.encoding`, `charSet`, and `docEncoding` on the `javadoc` task.
3. Verify JDK toolchain/locale where needed.
4. Rebuild `javadoc` after fixing sources/encoding.

Do not assume opening HTML cleanly is enough if public API docs are incomplete or Javadoc warnings were ignored.

### 7.11. Java 17 consumer using the real binary JAR

**`consumer/demo/Main.java`**

~~~java
package demo;

import edu.example.text.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.hello(" Lan "));
    }
}
~~~

After creating **`build/libs/docs-library-1.0.0.jar`**, compile a consumer **using only the binary JAR**. Linux/macOS from project root:

~~~bash
mkdir -p build/consumer-classes
javac -encoding UTF-8 \
  -cp build/libs/docs-library-1.0.0.jar \
  -d build/consumer-classes \
  consumer/demo/Main.java
java -cp "build/consumer-classes:build/libs/docs-library-1.0.0.jar" demo.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build\consumer-classes | Out-Null
javac -encoding UTF-8 -cp build\libs\docs-library-1.0.0.jar -d build\consumer-classes consumer\demo\Main.java
java -cp "build\consumer-classes;build\libs\docs-library-1.0.0.jar" demo.Main
~~~

**Java application stdout**:

~~~text
Xin chào, Lan!
~~~

This proves **the binary JAR is sufficient to compile and run consumers** in this lab. You do not need `sources.jar` or `javadoc.jar` on `-cp`. Although the Windows console may need UTF-8 configuration to display accents properly, the Java string printed has the exact Unicode content above.

### 7.12. Test-publishing to a local repository directory

Run:

~~~bash
./gradlew publish
~~~

The Maven Publish Plugin creates the tasks needed for publication `mavenJava` and repository `demo`. Outputs are written **under `build/demo-repo`**, without uploading to Maven Central or an external host.

A path you may observe:

~~~text
build/demo-repo/edu/example/docs-library/1.0.0/
    docs-library-1.0.0.jar
    docs-library-1.0.0-sources.jar
    docs-library-1.0.0-javadoc.jar
    docs-library-1.0.0-docs.zip
    docs-library-1.0.0.pom
    docs-library-1.0.0.module
    ...
~~~

Checksum files, module metadata, and auxiliary files depend on publishing setup/Gradle version. Do not be surprised by `.sha256`/`.sha512` or metadata files, and do not treat the listed filenames as an exhaustive fixed set.

### 7.13. Example Maven publication

In `build.gradle`:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifact docsZip
            pom {
                name = 'Docs Library'
                description = 'Illustrative Java 17 library'
            }
        }
    }
}
~~~

**`from components.java`** has special significance: the Java component knows the binary artifact along with **documentation variants** registered by `withSourcesJar()`/`withJavadocJar()`, plus dependency metadata.

By contrast, **`artifact docsZip`** attaches a custom archive directly to `MavenPublication`. According to Gradle documentation, artifacts attached this way are published **outside the variant metadata model (out of context)**: consumers will not automatically discover `docs.zip` as a variant through dependency resolution. Users can download the `docs`-classified archive directly, or you can design a dedicated outgoing documentation variant if metadata-driven consumption is needed.

**Do not equate** a file existing inside a Maven repository with every dependency consumer automatically downloading or understanding that file's purpose.

### 7.14. Is `mavenLocal()` needed?

The lab publishes to a dedicated `build/demo-repo` so real files are easy to see. To consume that repository from another project:

~~~groovy
repositories {
    maven {
        url = uri('../docs-library/build/demo-repo')
    }
}

dependencies {
    implementation 'edu.example:docs-library:1.0.0'
}
~~~

This is a **consumer snippet**; adjust the relative path for your consumer project's location. It resolves the **binary module** via published coordinates and metadata. Sources/Javadoc are normally fetched by IDEs through supported artifact/variant mechanisms rather than separate `implementation` lines.

**`publishToMavenLocal`** is a different task that writes to the user's Maven Local repository; it is not the same as publishing to `build/demo-repo` in this lab. Using an isolated local repo in the lesson avoids polluting the user's `~/.m2/repository`.

## 8. Maven Publish Plugin: sources and Javadoc follow the Java component

### 8.1. Why use `from components.java`?

~~~groovy
java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
~~~

This is the standard configuration per Gradle docs for publishing a **binary + source + Javadoc** library. Documentation variants are linked to the component, and the Maven Publish Plugin emits the corresponding files.

When a library has `api`/`implementation` dependencies, the Java component also carries the dependency/variant metadata model for consumers. Therefore, **`from components.java`** is usually far better than manually listing artifacts and omitting dependency metadata.

### 8.2. Do not attach sources/Javadoc twice

Bad example:

~~~groovy
java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifact tasks.named('sourcesJar')
            artifact tasks.named('javadocJar')
        }
    }
}
~~~

This is an **anti-pattern**; do not copy it into the lab. When documentation variants are already present on the Java component, attaching the same artifacts manually can cause duplicate classifier/extension errors or publication conflicts.

Use `artifact(...)` only for **genuinely extra** documents/archives, such as `docsZip`. If you want to adjust standard documentation variants, inspect the `AdhocComponentWithVariants` and `withVariantsFromConfiguration` APIs rather than dropping the component and rebuilding from scratch.

### 8.3. Library publication vs. application distribution

- Libraries usually publish a binary JAR with dependency metadata and companion archives.
- Applications can produce start scripts/distributions via the `application` plugin.
- A Javadoc JAR only aids API lookup; **it does not** bundle runtime dependencies into a fat JAR.
- A sources JAR does not turn a binary library into a Maven source dependency needing recompilation by default.

If you want a runnable application together with its dependencies, that is a packaging/distribution problem distinct from releasing a Java library with Javadoc.

### 8.4. POM metadata and public releasing

For real-world publishing to Maven Central or an enterprise repository, you may need:
- Complete name/description/url,
- Proper LICENSE and POM `<licenses>`,
- Developer/SCM information,
- Artifact signing,
- Changelog, source archive, and Javadoc,
- Credentials via environment/secret manager,
- Immutable release policies and version compatibility.

**Do not use the demo publication as-is for public release.** The LICENSE is only an illustrative notice; the POM lacks full metadata required by repository policies; and the demo repository is just a local build folder.

Maven Central has updated its publishing workflow following the retirement of the legacy OSSRH protocol. Follow your repository provider's current publishing guide rather than assuming pointing `maven-publish` at an old URL suffices. For this lab, local publishing requires no credentials at all.

## 9. When do Javadoc/sources tasks need customization?

### 9.1. Multi-source-set projects

A Java Plugin project may have `main`, `test`, `integrationTest`, generated source sets, etc. However, **`withSourcesJar()` and `withJavadocJar()` apply to the `main` feature**. They do not automatically publish extra source sets or test sources.

To document another API variant, design tasks, outgoing variants, and publications for that source set. Do not mix test source code into the production library's sources JAR simply because it also sits under `src/`.

### 9.2. Avoid accidentally publishing internal implementation docs

When packaging sources:
- Audit public/private code, secrets, and configuration file paths.
- Distinguish open-source repositories from proprietary source code.
- Publish only what is authorized for release.
- Never place keys, tokens, or sensitive test fixtures inside sources JARs, READMEs, or docs ZIPs.

**Important:** A sources JAR can contain internal implementation sources too (depending on the source set), **not solely public API types**. The word "sources" does not imply a "public only" filter. If licensing prohibits publishing implementation source, design an appropriate release policy or do not publish a sources artifact publicly.

### 9.3. Customizing the HTML doclet

Gradle's `Javadoc` task allows configuring:
- source files and classpath,
- title/header/links,
- encoding/charset,
- `destinationDirectory`,
- custom doclets/options when needed.

Example configuring headings:

~~~groovy
tasks.named('javadoc', Javadoc) {
    options.windowTitle = 'Docs Library API 1.0.0'
    options.docTitle = 'Docs Library'
    options.encoding = 'UTF-8'
    options.charSet = 'UTF-8'
    options.docEncoding = 'UTF-8'
}
~~~

This is an **optional snippet** to augment/tune the task; it does not replace the lab's entire `build.gradle`. Verify option compatibility against your actual Gradle/JDK version.

### 9.4. Do not use HTML docs as a runtime dependency

Never declare:

~~~groovy
// Wrong target for Java runtime:
dependencies {
    implementation files('build/libs/docs-library-1.0.0-javadoc.jar')
}
~~~

The Javadoc JAR contains HTML/docs, not the required public bytecode classes. For a Java consumer, `implementation` must point to the **binary library module/JAR**. IDEs manage attaching sources/docs automatically where supported.

### 9.5. Binary compatibility and API docs

A Javadoc-documented API is also a contract with users. If changing a method signature, throw behavior, nullability, or types:
- Follow your project's SemVer/versioning policy.
- Write migration guides for breaking changes.
- Use `@Deprecated` together with `@deprecated` Javadoc when phasing out an API.
- Update Javadoc, README, examples, and tests in the same change.
- Ensure sources/Javadoc artifacts are published under **the exact same version** as the matching binary.

**Generating Javadoc from new code while publishing it under an old binary version** is a serious release bug: IDEs may navigate users to methods that do not exist.

## 10. Broken or missing Javadoc: how to diagnose

### Issue 1 — `javadoc` task not found

**Likely causes:** Project has not applied `java`/`java-library`/`application`, command was run on a root project lacking a Java source model, or wrong project path in a multi-project build.

**Fix:** Check the `plugins` block of the right subproject, run `./gradlew :lib:tasks --all` to find `javadoc`, and confirm the Java Plugin is applied.

### Issue 2 — Javadoc HTML is empty or missing public classes

**Possible causes:** Sources are not under `src/main/java`, class belongs to a different source set, class/package was not selected by the `javadoc` task, or visibility options hide it.

**Fix:** Inspect `sourceSets.main`, `Javadoc.source`, packages, visibility, and the task execution report. Do not move test/private code into public Javadoc improperly.

### Issue 3 — Javadoc fails because `@link` cannot resolve

**Cause:** Wrong type/member name, or the `javadoc` classpath lacks the type referenced by the link.

**Fix:** Correct the link to the exact Java signature, inspect dependencies/Java compilation and doclint output. Do not disable warnings globally just to make the build green.

### Issue 4 — Vietnamese characters garbled

**Cause:** `.java` file not saved in UTF-8; mismatched `encoding`/`charSet`/`docEncoding`; terminal/browser rendering mismatch.

**Fix:** Save sources in UTF-8, configure matching options, and rebuild docs. Inspect the HTML file directly after building.

### Issue 5 — `javadoc` exists, `javadocJar` does not

**Cause:** Only the Java Plugin is applied without calling `java.withJavadocJar()` or registering a custom task.

**Fix:** Use `withJavadocJar()` for the Java main feature; run `./gradlew javadocJar` and check `build/libs`.

### Issue 6 — `sourcesJar` does not exist

**Cause:** `withSourcesJar()` was not called, or task name/configuration error.

**Fix:** Use `withSourcesJar()`, run `./gradlew sourcesJar`, and verify main feature sources.

### Issue 7 — Sources/Javadoc JARs exist yet are not published

**Cause:** Maven publication does not use `components.java`, docs variants were skipped, or `publish` targets the wrong publication/repository.

**Fix:** Use `from components.java`, check `java { withSourcesJar(); withJavadocJar() }`, inspect `./gradlew tasks --all` and the published repo folder. Do not duplicate `sourcesJar`/`javadocJar` artifacts when the component already includes them.

### Issue 8 — Duplicate artifact with `sources`/`javadoc` classifier

**Cause:** Calling `withSourcesJar()`/`withJavadocJar()` while also manually declaring `artifact` with the same classifiers in one `MavenPublication`.

**Fix:** Keep documentation variants managed by the Java component; remove the duplicate manual attachments.

### Issue 9 — `sources.jar` contains `.class` or binary JAR contains `.java` unintentionally

**Cause:** Wrong task type/`from` paths or copying the wrong source/classes outputs.

**Fix:** Inspect archives with `jar --list`. `sourcesJar` takes source set source files; `jar` takes compiled classes/resources.

### Issue 10 — `docs.zip` publishes yet IDEs do not auto-download it like Javadoc

**Cause:** Custom artifacts added via `artifact docsZip` are normally not modeled as standard documentation variants in module metadata; IDEs also rely on conventions for the `javadoc` classifier.

**Fix:** Stick to standard `withJavadocJar()`/`withSourcesJar()`; custom docs can be linked from README/site. If Gradle variants must be discoverable, design an outgoing configuration/documentation variant with proper metadata.

### Issue 11 — Consumers cannot download artifacts

**Cause:** Wrong group/artifact/version, repository URL/credentials, unpublished artifact, or repo lacks the artifact. IDE source download may also be disabled.

**Fix:** Inspect POM/`.module` and filenames in the repository, verify repository config in the consumer, check settings and artifact resolution. Separate binary dependency resolution errors from "download sources" issues.

### Issue 12 — Javadoc succeeds yet docs do not match the released version

**Cause:** Javadoc comments, `@since`, or README/changelog were not updated, or docs were accidentally published from another branch.

**Fix:** Use a release pipeline tied to the source commit/version, verify all artifacts are built from the same invocation, and review diffs.

### Issue 13 — Maven Central rejects release

**Cause:** Publication lacks required metadata/signatures/license/sources/Javadoc or violates repository protocol rules at release time.

**Fix:** Follow the repository provider's current checklist, supply complete POM metadata and valid signing/credentials, and test local publishing first. Never assume every Maven repository shares identical acceptance criteria.

### Issue 14 — `javadocJar` slows down builds

**Cause:** HTML generation takes time; every source/Javadoc input change triggers regeneration.

**Fix:** Leverage Gradle incremental/up-to-date checks, scope public docs reasonably, and use CI caching where safe; do not drop Javadoc just to bypass doc quality issues if publishing a library. You can separate release tasks from dev tasks per project policy.

### Issue 15 — Sources leak unpublished information

**Cause:** `withSourcesJar()` packages `main` sources, which may include internal configs, generated secrets, or third-party code lacking redistribution rights.

**Fix:** Audit archive contents before publishing and structure source layouts/release policies carefully; never publish sources carelessly just because the API is one line.

### Issue 16 — `LICENSE` is in README/repo yet missing from the binary artifact

**Cause:** Root repository files are not automatically packaged by the `Jar` task. Some licenses require notice/license text alongside binary distributions.

**Fix:** Read the actual license terms, configure `jar.from('LICENSE')` into `META-INF` when appropriate, verify with `jar --list`, and never apply inaccurate license labels.

### Issue 17 — Local build publishes yet remote release is absent

**Cause:** `publish` in the lab writes to `build/demo-repo`, not an external repository.

**Fix:** Distinguish `publish`, `publishToMavenLocal`, repository names, and URLs. Add remote repositories/credentials only once the owner has established a release process.

## 11. Designing a documentation quality verification workflow

### 11.1. Pre-publish checklist

1. Do all public types/methods have Javadoc describing behavior with `@param`/`@return`/`@throws` matching code?
2. Are there links to nonexistent packages/classes/members or unaddressed warnings?
3. Do Java source UTF-8, HTML charset, and Javadoc encoding match?
4. Is Java 17 (or the promised target JDK) configured in the build toolchain?
5. Does the sources JAR contain exact sources matching the binary version?
6. Does the Javadoc JAR contain `index.html` and required API pages?
7. Does the binary JAR contain the right classes/resources and zero sensitive data?
8. Can the README quick start be copied, compiled, and run in a clean consumer?
9. Do `docs/USAGE.md`/changelog explain breaking changes, limits, and migration?
10. Do LICENSE/NOTICE contain valid text and comply with packaging/distribution rules?
11. Are POM name/description/license/developer/SCM/URL complete per repository policy?
12. Does the Maven publication use **`from components.java`** without duplicate sources/javadoc attachments?
13. Do extra artifacts have unique, non-conflicting classifiers/extensions?
14. Did you inspect the staging/local repo directory after `publish`, rather than only checking for `SUCCESS`?
15. Can a consumer resolve the binary module by `group:artifact:version`?
16. Can IDEs fetch sources/Javadoc when supported by repo/metadata?
17. Have you verified source/Javadoc files **contain no secrets or unlicensed assets**?
18. Does CI run Javadoc generation and archive artifacts/HTML previews for review?
19. Were all artifacts of the release built from the same commit, version, and Java toolchain?
20. Is there a plan to retain/host docs for older versions so links do not break?

### 11.2. Sample CI verification command sequence

~~~bash
./gradlew clean build javadoc sourcesJar javadocJar docsZip
./gradlew publish
jar --list --file build/libs/docs-library-1.0.0-sources.jar
jar --list --file build/libs/docs-library-1.0.0-javadoc.jar
~~~

In CI, you can separate stages for unit tests, docs generation, artifact validation, and finally release/publish. **Do not publish publicly merely because local `publish` succeeded.** Remote releases typically require approvals, signing, and environment secrets.

### 11.3. README and Javadoc should be versioned together

For example, upgrading a library from 1.0.0 to 2.0.0 and renaming a method:
- Changelog records the breaking change and migration steps.
- Public API Javadoc reflects the new method.
- README quick start no longer calls the removed method.
- Sources JAR and binary JAR are built from the same commit.
- POM/module metadata publishes version 2.0.0 accurately.
- Hosted online API docs (if any) keep 1.0.0 available for users who have not upgraded.

**Good habit:** Review documentation like code. Changing a method signature without updating the quick start causes compilation errors for users even when the binary release itself is valid.

## 12. Self-check exercises

**Exercise 1.** How do `javadoc` and `javadocJar` outputs differ? Which task generates HTML, and which packages HTML?

**Exercise 2.** For a `java-library` project, which two APIs add `sources.jar` and `javadoc.jar` to the Java component by convention?

**Exercise 3.** An IDE wants to open a library's source code in the debugger; which artifact does it need? Is the binary JAR enough for Java execution?

**Exercise 4.** When calling `withSourcesJar()` and `withJavadocJar()`, `MavenPublication` already uses `from components.java`. Should you add `artifact sourcesJar` and `artifact javadocJar` again?

**Exercise 5.** Where does the `javadoc` task output by default in the Java Plugin? Which API can change it?

**Exercise 6.** Why might Vietnamese characters in Javadoc comments render improperly even though Java sources compile cleanly?

**Exercise 7.** A public method accepts `name` and throws `IllegalArgumentException` if null or blank. Which two Javadoc tags are key to documenting input and error?

**Exercise 8.** Does `javadocJar` automatically include `README.md` and `docs/USAGE.md`? If they need to be distributed, what are your options?

**Exercise 9.** Does attaching `artifact docsZip` directly to `MavenPublication` guarantee a discoverable Gradle documentation variant for every consumer?

**Exercise 10.** A Java library publishes `binary.jar` while `sources.jar` was built from another commit. Why is that dangerous?

**Exercise 11.** A module has a `LICENSE` file at root, yet the binary JAR lacks `LICENSE`. Why didn't Gradle copy it automatically? How do you fix it when required by the license?

**Exercise 12.** A user adds `implementation files('docs-library-1.0.0-javadoc.jar')` and then fails to import `Greeter`. What is the cause?

**Exercise 13.** When test-publishing to `build/demo-repo`, are you publishing to Maven Central?

**Exercise 14.** If a library also has `test` and `integrationTest` sourceSets, does `withSourcesJar()` automatically put all test sources into `sources.jar`?

**Exercise 15.** Why don't POM metadata and README replace each other?

**Exercise 16.** Should you publish a sources JAR of proprietary code containing secrets simply because `withSourcesJar` is easy to enable?

**Exercise 17.** A project targets Java 17 while a machine has only a JRE, no JDK/toolchain. Why can the `javadoc` task fail?

**Exercise 18.** When changing Javadoc output via `destinationDirectory`, does `javadocJar` still work properly under standard Java Plugin wiring?

**Exercise 19.** Explain how `sources`, `javadoc`, and `docs` classifiers differ from `group`/`artifact`/`version`.

**Exercise 20.** Outline a verification sequence for a release confirming binary, source, Javadoc, and docs archive belong to the **same** version `1.0.0`.

### Suggested answers

1. **`javadoc`** generates the HTML tree; **`javadocJar`** packages that tree into a JAR.
2. **`withSourcesJar()`** and **`withJavadocJar()`** on the `java` extension.
3. **Sources JAR** for source attachment; **binary JAR** is what applications need to compile and run.
4. **No**; they are already documentation variants via `components.java`; re-attaching can duplicate artifacts.
5. Default **`build/docs/javadoc`**; use `Javadoc.destinationDirectory` to override.
6. Source encoding or Javadoc `encoding`/`charSet`/`docEncoding` are inconsistent.
7. **`@param`** and **`@throws`**, along with meaningful behavioral prose.
8. **Not automatically**; use README/site, a docs ZIP, or `doc-files`/custom build logic.
9. **No**; directly attached artifacts sit outside variant metadata; design a variant if discoverability is needed.
10. IDEs see sources out of sync with bytecode, breaking method/line mapping and debugging.
11. The `Jar` task packages only configured outputs/resources; add `from('LICENSE')` into `META-INF` when appropriate.
12. The Javadoc JAR contains HTML, not `Greeter.class`; use the binary JAR/module.
13. **No**; that is a local directory under `build`, with no remote release.
14. **Not by default**; `withSourcesJar` targets the `main` feature.
15. POM supports build resolution/metadata; README explains usage; each serves a distinct purpose.
16. **No**; review licensing, distribution rights, secrets, and source policy first.
17. The `javadoc` tool is part of the JDK; a valid Java toolchain must exist.
18. **Yes**, provided standard wiring keeps `javadoc` as producer and `javadocJar` consumes its output.
19. Classifiers distinguish companion archives of the same module version; `group`/`artifact`/`version` identify the module release.
20. Run tasks producing `jar`/`sourcesJar`/`javadocJar`/`docsZip`, inspect entries with `jar --list`, verify filenames/versions under `build/libs` and `distributions`, publish locally, and cross-check POM/`.module` against artifacts.

## Official References

- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `Javadoc` task, sources/Javadoc outputs, and Java source sets.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): Java component model, publishing, and API/library design.
- [Gradle API — JavaPluginExtension](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/JavaPluginExtension.html): `withSourcesJar`, `withJavadocJar`, documentation variants.
- [Gradle DSL — Javadoc task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.javadoc.Javadoc.html): Javadoc source, classpath, options, and destination.
- [Gradle API — StandardJavadocDocletOptions](https://docs.gradle.org/current/javadoc/org/gradle/external/javadoc/StandardJavadocDocletOptions.html): `encoding`, `charSet`, `docEncoding`, and HTML options.
- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): lazy `destinationDirectory` and file/archive tasks.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `from components.java`, `MavenPublication`, POM metadata, sources/Javadoc publications.
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html): custom artifacts and difference between metadata variants and directly attached artifacts.
- [Gradle API — MavenPublication](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html): artifact source, classifier, and extension.
- [JDK 17 — javadoc Tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html): Javadoc comments, doclet, tags, and CLI tool.
- [JDK 17 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/javadoc/doc-comment-spec.html): Javadoc tags, HTML, and API contracts.

**Key takeaways:** **`javadoc`** generates HTML API docs; **`withJavadocJar()`** packages HTML into a JAR with classifier `javadoc`; **`withSourcesJar()`** packages sources into a JAR with classifier `sources`. **`from components.java`** publishes binary and documentation variants cleanly. README, LICENSE, guides, and docs ZIPs are supplementary documents requiring deliberate management; a custom artifact does not automatically become a documentation variant in metadata. Inspect Javadoc, archive entries, published POM/`.module`, and a Java 17 consumer before releasing a library.

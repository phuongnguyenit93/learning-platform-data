# Managing Dependency Versions and Annotation Processors

## 1. Goals of a Modern Java Practice Environment

A Java project depends on more than just the **JDK version**. Build outcomes are also shaped by **direct libraries**, **transitive dependencies**, **compiler plugins**, **annotation processors**, Maven/Gradle versions, repositories, and IDE/CI settings.

A particularly important change when moving from JDK 21/22 to **Java 23** is **`javac`'s default behavior for annotation processing**: starting in **JDK 23**, the compiler **no longer scans the classpath and executes processors automatically unless an explicit annotation-processing option is provided**. This change reduces the risk of a JAR sitting incidentally on the classpath executing arbitrary code during compilation. The new policy **remains in effect across JDK 24, 25 LTS, 26, and 27**.

This lesson belongs to the **Practice Environment** chapter, module `JAVA_VERSION_JAVA23`, focusing on **"Managing Dependency Versions and Annotation Processors."** Within the broader focus on Markdown Javadoc, tooling, libraries, and language evolution around Java 23, the goal is not to preserve legacy workarounds, but to establish **reproducible, transparent, and secure builds** on modern JDKs.

**Core principle:** Separate **compile-time dependencies**, **runtime dependencies**, and **build-time-only processors**; pin and review versions, verify the compiler JDK and `--release` target, and **permit only explicitly approved processors to execute**.

### Learning Outcomes

After this lesson, you can:

1. Explain the difference between **build JDK**, **target release**, **runtime JDK**, and **dependency version**.
2. Describe accurately how annotation processing changed in **JDK 23 / JDK-8321314**.
3. Distinguish `-processor`, `--processor-path`, `--processor-module-path`, `-proc:full`, `-proc:only`, and `-proc:none`.
4. Build a minimal processor using **`javax.annotation.processing`**, generate Java sources with **`Filer`**, and execute it selectively.
5. Configure **Maven 3 + Maven Compiler Plugin 3.x**, and recognize how processors are declared in **Maven 4 + Compiler Plugin 4.x**.
6. Configure **Gradle `annotationProcessor`**, Java toolchains, dependency locking, and dependency verification.
7. Diagnose **version conflicts**, missing processors, stale generated sources, misconfigured classpaths, or processors incompatible with the compiler JDK.
8. Build CI verification and supply-chain checklists for upgrading from Java 23 to **JDK 25 LTS / JDK 27**.

## 2. Four Version Groups That Must Be Managed Independently

| Component | Example | Impact |
| --- | --- | --- |
| **Build/compiler JDK** | `javac 25` or `javac 27` | Compiler rules, annotation processing policy, `jdk.compiler` APIs, bug fixes. |
| **Artifact minimum Java release** | `javac --release 21` | Language syntax, Java SE APIs, and class-file target permitted in **product source code**. |
| **Artifact runtime JDK** | JDK 21, 25 LTS, 27 per compatibility matrix | Execution JVM, standard library, GC, security/runtime behavior. |
| **Dependencies and build tooling** | MapStruct processor, Maven Compiler Plugin, Gradle wrapper, business libraries | Compile/runtime behavior, generated code, transitive versions, and security. |

For instance, a team can use **JDK 25 LTS to compile** a Java library that must still run on **JDK 21**:

```bash
java -version
javac -version
javac --release 21 -d build/classes src/com/example/App.java
```

In that setup:

- JDK 25 governs the **running `javac`**, so JDK 23+ annotation processing rules apply.
- `--release 21` prevents **application sources** from referencing Java SE APIs added in JDK 23–25.
- **The annotation processor itself** runs as **a Java program inside compilation**; it must be compatible with the **running compiler JDK**, not just the app's `--release` target.
- The finished artifact still requires **real integration tests on JDK 21**; `--release` does not guarantee third-party dependencies support Java 21.

**Do not equate:**

- `sourceCompatibility` / `targetCompatibility` with `--release`; `--release` also checks **API availability** for the target release.
- `JAVA_HOME` with Gradle/Maven Java toolchains or IDE JVMs; verify the **actual compiler selected**.
- Dependency updates with compiler plugin updates; they have separate lifecycles and versions.
- Putting versions in a catalog/BOM with **locking the entire graph**; a catalog/BOM alone does not guarantee every transitive artifact is immutable.

## 3. Java 23's Change: Annotation Processing No Longer Auto-Activates

### 3.1. Behavior Before and After JDK 23

Per [Oracle JDK 23 Release Notes — JDK-8321314](https://www.oracle.com/java/technologies/javase/23all-relnotes.html):

| Release | When `javac` sees a processor JAR on the user classpath **with no annotation processing flags** | Recommended Action |
| --- | --- | --- |
| **JDK 21–22** | Previously the compiler could **auto-discover** processors via service metadata and run them. | Even though it ran, explicit configuration was already best practice for upgrades. |
| **JDK 23** | **Does not auto-run** processors when explicit annotation processing options are absent. | Explicitly specify processors / processor path / `-proc` options. |
| **JDK 24–27** | **Continues JDK 23's default policy**. | Maintain explicit configuration rather than relying on classpath auto-scanning. |

**Security rationale:** An annotation processor is **Java code executed by the compiler during the build**. If the compiler executes every processor found incidentally on the classpath, any dependency carrying hidden service registration metadata can run code. The new policy requires **opt-in**.

**What did NOT change:** Java **did not remove annotation processing**. Standard APIs—**`javax.annotation.processing.Processor`**, `AbstractProcessor`, `ProcessingEnvironment`, `RoundEnvironment`, `Filer`, and `javax.lang.model.*`—continue to work on newer JDKs.

> Do not confuse the standard JDK package `javax.annotation.processing` with enterprise library namespaces `javax.*`/`jakarta.*`. The annotation processor SPI is still named `javax.annotation.processing.Processor`, even when generating code for `jakarta.persistence.*` annotations.

### 3.2. How to Enable Processing Explicitly in `javac`

Per the JDK 27 `javac` manpage, annotation processing is requested when **at least one** appropriate explicit configuration option is passed, such as:

- `-processor demo.processor.GreetingProcessor`: **names the exact processor class** to run, bypassing default discovery.
- `--processor-path path` (or `-processorpath path`): sets the **search path for processors and their dependencies**, separate from `-classpath` used for application sources.
- `--processor-module-path path`: locates **modular processors**, used when packaged and declared as JPMS service providers.
- `-proc:only`: runs annotation processing **without performing final class compilation**.
- `-proc:full`: **runs annotation processing and then compiles**. Use only when deliberately opting into processing; do not mistake it for a permission filter.
- `-proc:none`: **disables annotation processing**, compiling sources only.

None of these are preview flags; `--enable-preview` is not needed. Processor configuration should restrict execution to **approved processor class names + a processor path containing only vetted artifacts**.

### 3.3. Why `-proc:full` Alone Is Not Recommended

```bash
# Restores running auto-discovered processors from the classpath:
# NOT recommended as a long-term default configuration.
javac -proc:full -classpath "lib/*" App.java
```

This command opts into processing, yet if you **omit `-processor`** and **do not isolate the processor path**, the compiler can discover **any processor JAR on the user classpath**. The main risk is **executing unvetted processors**.

Better practice:

```bash
# Keep application libraries and processors on separate paths.
javac --release 23 \
  -classpath "lib/app-api.jar" \
  --processor-path "processors/approved-processor.jar" \
  -processor com.example.build.ApprovedProcessor \
  -d build/classes \
  src/com/example/App.java
```

This is an **illustrative configuration pattern** assuming those files and classes exist. It demonstrates **path separation and explicit processor identification**, not a pre-built demo inside this workspace.

## 4. Diagram of the Three Key Classpaths

```mermaid
flowchart LR
    A["Java Sources"] --> B["javac • JDK 23/25/27"]
    C["Compile classpath\nAPIs imported by source"] --> B
    D["Processor path\nProcessor + dependencies"] --> E["Approved annotation processor"]
    B --> E
    E --> F["Generated .java\nFiler / SOURCE_OUTPUT"]
    F --> B
    B --> G["Application .class files"]
    G --> H["Runtime JVM"]
    I["Runtime dependencies"] --> H
```

| Path / Scope | Contents | Should it automatically enter the runtime artifact? |
| --- | --- | --- |
| **Compile classpath** | API classes/annotations needed for compilation. | Not necessarily; depends on `implementation`/`compileOnly` or Maven scope. |
| **Processor path** | Annotation processors and **their support dependencies**. | **Should not enter runtime automatically** just because the build used the processor. |
| **Runtime classpath/module path** | Libraries actually required when running the application. | Yes, per packaging and deployment. |
| **Test classpath/processor path** | Test frameworks and test annotation processors. | Never ship in the product unless explicitly required. |

For example, **MapStruct** provides an **API/annotation artifact** `org.mapstruct:mapstruct` so sources can use `@Mapper`, and a separate **processor artifact** `org.mapstruct:mapstruct-processor` to generate mapper implementations during compilation. Declaring only the runtime API while omitting the **processor path** causes mapper implementations **not to be generated**, leading to missing-class errors at runtime.

**Note:** Some tools such as **Lombok** bundle annotation definitions and the processor **inside the same JAR**, so Maven/Gradle may place the same artifact on both **compile-only** and the **processor path**. Always check the documentation for the actual processor you use; never assume every tool is packaged like MapStruct.

## 5. Managing Dependency Versions: Direct, Transitive, and Conflicts

### 5.1. What Is a Dependency Graph?

Suppose an application depends on:

```text
app
├── library-A:2.0
│   └── json-core:3.1
├── library-B:5.0
│   └── json-core:3.4
└── annotation-processor:1.6
    └── processor-helper:2.2
```

This is a **hypothetical graph**. Maven or Gradle must resolve **which version of `json-core` wins** so runtime uses a consistent artifact; meanwhile, the processor has its own graph running during compilation.

Risks:

1. **`NoSuchMethodError`/`NoClassDefFoundError`** at runtime when the resolved API differs from the version compiled against.
2. **Processor build failures** when a transitively resolved library inside the processor graph is incompatible.
3. **Non-reproducible builds** when using dynamic versions, SNAPSHOTs, or shifting repositories.
4. **Supply-chain compromise** when an artifact is tampered with or an unvetted version enters.
5. **Test and production resolving different graphs** due to profiles, plugins, repository mirrors, or OS/platform differences.

**Never rely on "just pick the highest version" while ignoring compatibility.** Align versions via BOMs/platforms where available, inspect the dependency graph, and run tests against the real APIs.

### 5.2. Recommended Versioning Policies

| Component | Recommended Rule |
| --- | --- |
| Direct business libraries | Use **explicit approved versions** or a controlled BOM. |
| Processors and processor helpers | **Pin matching versions within the ecosystem** (e.g., MapStruct API & processor). |
| Maven/Gradle plugins | Pin plugin versions; use **Maven Wrapper** / `gradlew` when supported. |
| Transitive dependencies | Audit the graph; use BOMs/platforms and dependency locking where appropriate. |
| Repositories | Approved sources, HTTPS, checksum/signature verification, and mirror policies. |
| Security | Scan vulnerabilities **including processors and build plugins**, not just runtime JARs. |
| Runtime JDK | Record vendor/build/patch level; test on the deployment JDK. |
| Test dependencies | Isolated scope/versions; never leak into final artifacts. |

**Distinguish:**

- **BOM**: coordinates/recommends versions via dependency management; **does not add artifacts** to the app on its own.
- **Gradle Version Catalog**: centralizes coordinates and typed accessors; **does not lock the transitive graph**.
- **Gradle Dependency Locking**: writes **resolved versions** to a lockfile for enabled configurations, making resolution repeatable.
- **Checksum/signature verification**: verifies **artifact identity/integrity**; does not guarantee the code lacks known CVEs.
- **Vulnerability scanning**: checks security advisories; does not verify the downloaded bytes came from the legitimate publisher.

## 6. Correctly Interpreting `--release` and Annotation Processor Versions

### 6.1. A Frequently Confused Case

An application must run on JDK 21, while a processor was compiled to Java 25 bytecode:

```text
Compiler JVM: JDK 21
Application target: --release 21
Processor JAR: compiled for Java 25
Outcome: processor can fail with UnsupportedClassVersionError
```

`--release 21` **cannot allow a JDK 21 JVM to execute Java 25 class files**. For a processor JAR to run on a JDK 21 compiler, the processor vendor must publish a JDK 21-compatible binary—or the build team must raise the **compiler JDK** if workflow rules permit.

An alternative configuration:

```text
Compiler JVM: JDK 25
Application target: --release 21
Processor JAR: supports running on JDK 25
Outcome: can compile application source targeting Java 21
         if generated sources and dependencies also stick to Java 21 APIs
```

After compiling, you must still **test the artifact on JDK 21** to confirm runtime compatibility. Compiler plugins or processors emitting bytecode directly may bypass `--release` checks, so do not rely solely on the main source's class-file version.

### 6.2. If the Application Needs Java 25 Features

**Scoped Values** became final in JDK 25, **Stream Gatherers** in JDK 24, and **Markdown Javadoc `///`** in JDK 23. Pick the target according to the APIs actually required:

| Requirement | Sensible Minimum Target |
| --- | --- |
| Java SE 21 only, virtual threads | `--release 21`. |
| Generating Markdown Javadoc while app code remains Java 21 | Run `javadoc` ≥ 23 for comments while keeping bytecode baseline at `--release 21`. |
| Using final `Stream.gather` / `ClassFile` | `--release 24` or higher. |
| Using final `ScopedValue` / module imports / compact source files | `--release 25` or higher. |
| Using JDK 27 previews | `--release 27 --enable-preview` **inside an isolated JDK 27 experiment**, not as a shared baseline. |

**Annotation processing is not a preview feature.** Never add `--enable-preview` just because MapStruct, Lombok, Dagger, or a custom `Processor` failed to run; inspect the processor path and JDK compatibility instead.

## 7. Hands-On Without External Dependencies: Writing Your Own Annotation Processor

The example below uses **standard Java SE/JDK APIs** across **four Java files**. Goal: observe the source annotation, the processor executing inside `javac`, and the generated source file. To practice, create these files in a **personal test directory**; this document provides the Markdown guide without placing Java files inside the repository.

### 7.1. Expected Layout

```text
annotation-demo/
└── src/
    └── demo/
        ├── GenerateGreeting.java
        ├── HelloService.java
        ├── App.java
        └── processor/
            └── GreetingProcessor.java

Build output (created when running the demo):
build/
├── processor-classes/
├── greeting-processor.jar
├── generated/demo/HelloServiceGreeting.java
└── classes/demo/App.class
```

### 7.2. File `src/demo/GenerateGreeting.java`

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {}
```

`RetentionPolicy.SOURCE` fits annotations **useful only at compile time**: they do not need to appear in application class files. It does not turn an annotation into a processor—a `Processor` implementation is still required.

### 7.3. File `src/demo/processor/GreetingProcessor.java`

```java
package demo.processor;

import demo.GenerateGreeting;
import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.GenerateGreeting")
public final class GreetingProcessor extends AbstractProcessor {

    @Override
    public SourceVersion getSupportedSourceVersion() {
        // Simple demo using only stable annotation processing APIs.
        // Does not imply every future language feature has been tested.
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return true;
        }

        for (Element element : roundEnv
                .getElementsAnnotatedWith(GenerateGreeting.class)) {

            if (!(element instanceof TypeElement type)) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateGreeting must target a class",
                        element);
                continue;
            }

            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String outputSimpleName =
                    type.getSimpleName() + "Greeting";
            String outputName = pkg + "." + outputSimpleName;

            try {
                JavaFileObject generated =
                        processingEnv.getFiler()
                                     .createSourceFile(outputName, type);
                try (Writer writer = generated.openWriter()) {
                    writer.write("package " + pkg + ";\n");
                    writer.write("public final class "
                            + outputSimpleName + " {\n");
                    writer.write("    public static String value() {\n");
                    writer.write("        return \"xin chao\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Cannot generate " + outputName
                                + ": " + e.getMessage(),
                        element);
            }
        }
        return true;
    }
}
```

**Technical details:**

- `@SupportedAnnotationTypes` declares which annotations are handled; `process(...)` receives compiler-driven rounds.
- `processingEnv.getFiler().createSourceFile(...)` is the **proper API for generating Java sources**; never write arbitrarily into `src/main/java` via raw file I/O.
- Passing the **originating element** `type` to `createSourceFile` gives build tools provenance info for incremental processing.
- `roundEnv.processingOver()` marks the final round; processors must not create new source files during it.
- `SourceVersion.latestSupported()` lets the demo run on newer compilers when processing logic needs no special new syntax; **production processors must test against target JDKs** instead of blindly claiming support for every future release.
- `getElementsAnnotatedWith(...)` reads compiler-analyzed model elements; **never use runtime reflection** to inspect uncompiled source code.
- Generating duplicate filenames throws `FilerException`; never "fix" it by swallowing errors or overwriting outputs manually.

This processor is **intentionally minimal** and lacks production features such as name-collision handling, processor options, internationalization, rich diagnostics, and incremental metadata.

### 7.4. File `src/demo/HelloService.java`

```java
package demo;

@GenerateGreeting
public final class HelloService {}
```

### 7.5. File `src/demo/App.java`

```java
package demo;

public final class App {
    public static void main(String[] args) {
        System.out.println(HelloServiceGreeting.value());
    }
}
```

**`HelloServiceGreeting` does not exist in the input sources**: the processor generates `build/generated/demo/HelloServiceGreeting.java`. Because the application depends on the generated file before compilation finishes, this makes an effective smoke test for JDK 23+ annotation processing behavior.

## 8. Building the Demo with `javac`: Before and After Enabling the Processor

The commands below target **Bash on Linux/macOS**. On Windows PowerShell, replace `\` line continuations with single-line commands or PowerShell backticks; `/` paths work in Java tools, provided directory names match.

### 8.1. Build the Processor into a Standalone JAR

Inside `annotation-demo`:

```bash
java -version
javac -version

mkdir -p build/processor-classes build/generated build/classes

javac --release 23 \
  -d build/processor-classes \
  src/demo/GenerateGreeting.java \
  src/demo/processor/GreetingProcessor.java

jar --create \
  --file build/greeting-processor.jar \
  -C build/processor-classes .
```

**The compiler must be JDK 23+** to accept `--release 23`. If you also want the processor JAR to run on a JDK 21 compiler, compile the processor with **`--release 21`** (and ensure its code uses no newer APIs). Java 23 **is not LTS**; in new projects, JDK 25 LTS can serve as an appropriate compiler and target.

Because this first `javac` command compiles only **the annotation and processor class** without selecting a processor, it **does not invoke the processor itself**.

### 8.2. Deliberately Disable Processing to Observe the Failure

Run against a clean output directory before the successful compile:

```bash
javac --release 23 \
  -proc:none \
  -classpath build/greeting-processor.jar \
  -d build/classes \
  src/demo/HelloService.java \
  src/demo/App.java
```

**Expected: compile error** resembling `cannot find symbol: HelloServiceGreeting`. This is an **intentional negative test**, not instructions for building an app. Omitting `-proc:none` while also omitting processor options on **JDK 23+** likewise prevents default processor discovery/execution.

**Caution:** If `build/classes` or `build/generated` already holds files from a prior build, classpath/sourcepath lookup can cause a false pass. **Clean the demo's own generated directories** before running negative cases; in real projects, run `mvn clean test` or `./gradlew clean test` in the project workspace.

### 8.3. Compile Successfully When Specifying the Exact Processor

```bash
javac --release 23 \
  -classpath build/greeting-processor.jar \
  --processor-path build/greeting-processor.jar \
  -processor demo.processor.GreetingProcessor \
  -XprintRounds -XprintProcessorInfo \
  -s build/generated \
  -d build/classes \
  src/demo/HelloService.java \
  src/demo/App.java

java -classpath build/classes demo.App
```

Expected:

```text
xin chao
```

`-XprintRounds` and `-XprintProcessorInfo` also print the **annotation processing rounds and participating processors**; diagnostic formatting is not a stable contract across JDK releases.

**Why are both `-classpath` and `--processor-path` passed?**

- `-classpath build/greeting-processor.jar`: lets **application sources** resolve `demo.GenerateGreeting` inside the JAR.
- `--processor-path build/greeting-processor.jar`: lets the **compiler** locate `demo.processor.GreetingProcessor` and its dependencies.
- `-processor demo.processor.GreetingProcessor`: **selects the specific processor** instead of letting the compiler run arbitrary processors on the path.
- `-s build/generated`: specifies where **generated Java sources** are written.
- `-d build/classes`: specifies where **compiled class files** are written.

**No `--enable-preview` is needed** for annotation processing. This entire example uses stable APIs across JDK 23–27.

### 8.4. Using `-proc:only` to Inspect Generation Alone

```bash
javac --release 23 \
  --processor-path build/greeting-processor.jar \
  -classpath build/greeting-processor.jar \
  -processor demo.processor.GreetingProcessor \
  -proc:only \
  -s build/generated \
  src/demo/HelloService.java
```

This runs **generation** without **producing final compiled classes** as in a full compile pipeline. It helps diagnose processors or separate generation phases when supported by a build tool; never treat it as a substitute for full application compilation.

**Do not base a production build on `-proc:only` and forget to compile the generated sources.** In normal workflows, running processing and compilation together lets the compiler coordinate rounds accurately.

## 9. Processor Discovery and Module Path: Know How to Select, Not Broadly Enable

### 9.1. Service Provider Discovery

A processor JAR may publish:

```text
META-INF/services/javax.annotation.processing.Processor
```

Example contents:

```text
demo.processor.GreetingProcessor
```

This is a **Java Service Provider configuration**. When `-processor` is omitted, the compiler can read this file to **discover processors on the specified processor path**. However, our demo **explicitly passes `-processor`**, so it **needs no service file** and avoids executing unlisted processors.

In production builds, you can use service discovery **on a tightly scoped processor path**, while still maintaining a **processor name allowlist** where supported by the build tool. Leaving a processor JAR only on the runtime/application classpath does not satisfy JDK 23+'s security model.

### 9.2. When Is `--processor-module-path` Used?

`--processor-module-path` locates **modular annotation processors** packaged and declared as providers under **JPMS**, e.g., a module declaring `provides javax.annotation.processing.Processor with ...;`.

A module descriptor might contain:

```java
module demo.processor {
    requires java.compiler;
    provides javax.annotation.processing.Processor
            with demo.processor.GreetingProcessor;
}
```

This snippet **illustrates a descriptor** for a *properly modularized* processor, not a mandatory addition to the classpath demo in Section 7. Moving the demo onto the module path requires adjusting package exports/reads, processor module packaging, and class paths.

**Do not blindly populate both `--processor-path` and `--processor-module-path`**. Choosing classpath-processor vs. modular-processor depends on how the artifact is packaged and how your build system supports it. Maven 4 introduces distinct dependency types to express this explicitly.

## 10. Maven 3: Pin Compiler Plugin and Processors Explicitly

### 10.1. Example `pom.xml` with MapStruct

This example uses **Maven 3** and **Maven Compiler Plugin 3.16.0** (the current plugin version in Apache Maven documentation as of November 2026). MapStruct `1.6.3` is an **illustrative pinned version**, **not a claim that it is the newest MapStruct release**; real projects must verify approved versions compatible with their JDK and frameworks.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mapstruct-demo</artifactId>
  <version>1.0.0</version>

  <properties>
    <!-- App still supports JDK 21 even when compiler uses JDK 25. -->
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <mapstruct.version>1.6.3</mapstruct.version>
  </properties>

  <dependencies>
    <!-- API/annotations used by application source. -->
    <dependency>
      <groupId>org.mapstruct</groupId>
      <artifactId>mapstruct</artifactId>
      <version>${mapstruct.version}</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.16.0</version>
        <configuration>
          <release>${maven.compiler.release}</release>
          <!-- Explicitly name approved processor by FQCN. -->
          <annotationProcessors>
            <annotationProcessor>
              org.mapstruct.ap.MappingProcessor
            </annotationProcessor>
          </annotationProcessors>
          <!-- Processor + dependencies on a dedicated path. -->
          <annotationProcessorPaths>
            <path>
              <groupId>org.mapstruct</groupId>
              <artifactId>mapstruct-processor</artifactId>
              <version>${mapstruct.version}</version>
            </path>
          </annotationProcessorPaths>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

**Why not just set `<proc>full</proc>`?** Configuring `<annotationProcessors>` restricts **which processor class names** run, and `<annotationProcessorPaths>` restricts **the processor source path**. Using `<proc>full</proc>` alone can re-enable broad service discovery rather than least-privilege execution.

Run a real project having matching sources and POM:

```bash
./mvnw -version
./mvnw clean verify
./mvnw dependency:tree
```

If a project **lacks a Maven Wrapper**, invoke an approved `mvn` installation; **do not assume `./mvnw` exists in every repository**. On Windows, the wrapper script is typically `mvnw.cmd`.

### 10.2. Always Unit-Test Generated Code

Example interface:

```java
package com.example;

import org.mapstruct.Mapper;

@Mapper
public interface PersonMapper {
    PersonDto map(Person source);
}
```

`Person` and `PersonDto` here are **model classes/records supplied by the application**, omitted from the short snippet. In a real MapStruct build, define them, then inspect the **generated implementation** `PersonMapperImpl` under `target/generated-sources/annotations` and write tests verifying field mapping, null handling, and conversions.

**Do not commit generated sources simply because an IDE failed to recognize a class.** Ensure the Maven build runs annotation processing first and the IDE imports/reloads the project model properly. If a project policy requires committing generated sources, establish automated drift detection and synchronized regeneration.

### 10.3. Dependency Management / BOM Is Not a Lockfile

Maven `dependencyManagement` and BOMs help enforce **intentional versions**. However, Maven 3 does not provide a built-in lockfile equivalent to Gradle dependency locking. To make builds reproducible:

- Pin Maven, compiler, plugin versions, and the JDK toolchain.
- Use **maven-enforcer-plugin** to enforce Java versions, plugin versions, release dependencies, or **dependencyConvergence** where suitable.
- Capture and compare `dependency:tree` outputs and artifact checksums via CI or artifact repositories.
- Restrict SNAPSHOTs, version ranges, and repository mirrors.
- Review the processor path **separately** from the runtime dependency tree.

Do not assume a BOM prevents **swapping bytes behind identical coordinates**; provenance and checksum/signature verification provide that layer of defense.

## 11. Maven 4: Know the New Processor Declaration Instead of Copying Maven 3 Config

With **Maven 4 and Maven Compiler Plugin 4.x**, current Apache Maven documentation recommends declaring processors via **dependency types**:

```xml
<!-- Dependencies section only for a Maven 4 pom.xml.
     Requires Maven 4 + compatible maven-compiler-plugin 4.x. -->
<dependencies>
  <dependency>
    <groupId>org.mapstruct</groupId>
    <artifactId>mapstruct</artifactId>
    <version>1.6.3</version>
  </dependency>

  <dependency>
    <groupId>org.mapstruct</groupId>
    <artifactId>mapstruct-processor</artifactId>
    <version>1.6.3</version>
    <type>classpath-processor</type>
  </dependency>
</dependencies>
```

Types to know:

| Maven 4 dependency type | Meaning |
| --- | --- |
| **`processor`** | Plugin **infers** whether to place it on the processor classpath or module path. |
| **`classpath-processor`** | **Explicitly places** it on the processor classpath. |
| **`modular-processor`** | **Explicitly places** it on the processor module path. |

**Prefer explicit types** when you know how the artifact is packaged, because `processor` auto-detection can guess wrong. In Compiler Plugin 4.x, Maven 3's `annotationProcessorPaths` element is **deprecated**; do not adopt it as a new pattern for Maven 4.

**Important for learners:** Maven 4 and plugin 4.x have their own release cadence and compatibility requirements. Never drop `<type>classpath-processor</type>` into a POM running Maven 3 expecting Maven 3 to understand it. **Choose the configuration matching your actual tool version** and check plugin versions before migrating.

**Reference:** [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html).

## 12. Gradle Kotlin DSL: Separating API, Processor, and Toolchain

Gradle provides a dedicated **`annotationProcessor`** configuration; it **does not automatically run processors sitting on `compileClasspath`**. This separates processor paths properly both before and after the JDK 23 change.

### 12.1. Example `build.gradle.kts`

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        // JDK used for javac/test tasks; requires a supporting Gradle version.
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    // Artifact still supports Java 21.
    options.release.set(21)

    // Execute only the approved processor.
    options.compilerArgs.addAll(
        listOf("-processor", "org.mapstruct.ap.MappingProcessor")
    )
}

dependencies {
    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}

dependencyLocking {
    lockAllConfigurations()
}
```

**Expected behavior:**

- `implementation` exposes **`org.mapstruct.Mapper`** to the compiler and runtime.
- `annotationProcessor` places the **MapStruct processor + transitive helpers** on the processor path.
- `options.compilerArgs -processor ...` specifies the exact processor to run.
- The toolchain picks **JDK 25** for build tasks; `options.release` constrains **application code** to Java 21.
- Dependency locking covers resolved configurations; **you must generate and commit the lock state**, not just add this block and assume versions are locked.

**MapStruct version 1.6.3 is merely an example with valid coordinates**; check project-approved versions and JDK/plugin compatibility when deploying. If other source sets generate code, configure processors per scope/source set (including `testAnnotationProcessor`).

### 12.2. Running and Inspecting the Graph via Gradle Wrapper

```bash
./gradlew --version
./gradlew clean test --info

# Inspect processor dependencies and transitive graph.
./gradlew dependencies --configuration annotationProcessor

# Find why a specific version was resolved:
./gradlew dependencyInsight \
  --dependency mapstruct \
  --configuration compileClasspath

# Generate/write lock state for resolved configurations.
./gradlew dependencies --write-locks
```

Verify that last command in **multi-project builds**: `dependencies` often inspects a single project; run tasks across all relevant subprojects so every used configuration is locked. **Commit `gradle.lockfile`** and review diffs on version bumps.

Across Gradle/Kotlin DSL releases, consult the toolchain/JDK compatibility matrix; running the Gradle daemon on JDK 25 **does not mean every older Gradle release supports JDK 25**. Keep the wrapper at a version documented to support your compiler JDK.

### 12.3. Where Do Generated Sources Live?

With the Gradle Java plugin, generated Java sources normally appear under:

```text
build/generated/sources/annotationProcessor/java/main/
build/generated/sources/annotationProcessor/java/test/
```

Exact paths may vary by plugin, source set, task, or output configuration. This is **generated output**, not hidden code to copy into `src/main/java`. A properly configured IDE marks the generated-sources directory or imports the model directly from Gradle.

**Never use "add output folder to VCS and copy classes manually" as a long-term fix.** Fix the dependency configuration or toolchain first.

## 13. Gradle Version Catalogs, BOMs, and Dependency Locking

### 13.1. What Does a Version Catalog Do?

`gradle/libs.versions.toml` centralizes library coordinates:

```toml
[versions]
mapstruct = "1.6.3"

[libraries]
mapstruct-api = { module = "org.mapstruct:mapstruct", version.ref = "mapstruct" }
mapstruct-processor = { module = "org.mapstruct:mapstruct-processor", version.ref = "mapstruct" }
```

In `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.mapstruct.api)
    annotationProcessor(libs.mapstruct.processor)
}
```

**Benefit:** the same version is used consistently for both API and processor; version upgrades are clear in PR reviews.

**Limitation:** a version catalog **does not lock transitive dependencies**. On conflicts, Gradle resolves versions using constraints, platforms, and resolution rules—inspect with `dependencyInsight`.

### 13.2. BOMs/Platforms and the Processor Graph

A dependency BOM aligns a coordinated group of libraries, yet for processors you must also consider the **processor configuration** separately. To apply platform constraints to the processor graph, declare the platform on that configuration explicitly when appropriate.

```kotlin
// Illustrative example: using a project-approved BOM.
dependencies {
    implementation(platform("org.example:approved-bom:1.0.0"))
    // When aligning versions on the processor path:
    annotationProcessor(platform("org.example:approved-bom:1.0.0"))
}
```

**These are placeholder coordinates** showing Gradle syntax, not a downloadable BOM. In real projects, substitute a **real, approved BOM**, and omit it if your libraries/processors publish no matching BOM.

### 13.3. Dependency Locking

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

When writing lock state, Gradle generates `gradle.lockfile` recording resolved artifact versions per configuration. Best practices:

1. Generate lock state from a build environment using trusted repositories.
2. Commit the lockfile to VCS.
3. Review **diffs of processor versions and transitives** during upgrades.
4. Run CI builds from a clean checkout against the committed lock state.
5. Assess vulnerability, license, and behavior changes before approving updates.
6. Avoid `1.+`, `latest.release`, or `-SNAPSHOT` in production without explicit governance.

**Lockfiles protect version resolution, not byte integrity.** Pair them with **dependency verification** to validate checksums and signatures.

### 13.4. Dependency Verification

Gradle supports:

```text
gradle/verification-metadata.xml
```

This metadata stores artifact checksums and/or signatures. One workflow generates it in a trusted environment, commits it, and enforces verification in CI. **Never blindly auto-accept every new checksum in an unreviewed pull request**: if an upstream source is compromised, auto-approving malicious checksums defeats the check.

See [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/securing_dependencies.html) and [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 14. Annotation Processing and Generated Sources: Avoiding Stale Caches

### 14.1. Processing Rounds

A processor may execute across multiple **rounds**:

```mermaid
flowchart TD
    A["javac loads input sources"] --> B["Round 1: Processor sees annotations"]
    B --> C["Filer creates generated .java"]
    C --> D["Round 2: Compiler sees generated source"]
    D --> E{"More new sources?"}
    E -->|"Yes"| D
    E -->|"No"| F["Final processing round"]
    F --> G["Compile classes + package artifact"]
```

If a processor creates a file with the same fully qualified name across two rounds, or two processors emit the same type, `FilerException` occurs. **Follow the `Filer` contract**, pass originating elements, and create each intended output **once**.

### 14.2. Gradle Incremental Annotation Processing

Gradle supports incremental processing for processors declaring matching metadata:

| Category | Meaning | Example |
| --- | --- | --- |
| **Isolating** | Generated output maps to a single annotated element; changing that input reprocesses only that element. | One annotated class generates one mapper class. |
| **Aggregating** | Processor combines info from multiple elements into shared output. | Module-wide registry or metadata aggregator. |
| **Non-incremental / dynamic** | Lacks incremental metadata, violates constraints, or determines mode dynamically at runtime. | Gradle may fall back to full recompilation. |

Do not claim the processor in Section 7 is **Gradle incremental isolating** simply because it calls `createSourceFile(output, originatingElement)`. Real incremental processors must declare **metadata** in `META-INF/gradle/incremental.annotation.processors` and obey all Gradle rules covering input access, `Filer`, annotation retention, and resource tracking.

**Measure performance instead of guessing:** run `./gradlew compileJava --info` to see whether a processor invalidates full compilation; inspect build cache keys, generated outputs, ABI changes, and non-source inputs.

### 14.3. Generated Sources and Clean Builds

Common symptoms:

- `clean` build fails while incremental build passes: **stale generated sources or classes remain on disk**.
- IDE compiles while CI fails: the IDE may enable processing automatically while CI lacks processor configuration.
- CI passes yet runtime misses generated implementations: wrong processor classpath or packaging omitted generated `.class` files.
- Processor upgrade changes generated output: incremental cache was not invalidated properly or an **ABI/semantics change** occurred.

Checklist:

1. Keep generated files managed by the **compiler/build tool** under the build output directory.
2. Clean CI builds must **never rely on artifacts left on a developer's machine**.
3. Write tests asserting that generated types **exist and behave correctly**.
4. Never fall back silently to stale generated sources.
5. Share build caches only when input, toolchain, and dependency metadata match.
6. If generated code embeds timestamps, local paths, or unstable hashes, fix the generator for **deterministic output**.

## 15. Diagnosing 10 Common Errors After Changing JDKs or Processors

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `cannot find symbol: ...Impl` / `Generated...` | Processor **did not run** because JDK 23+ skips auto-discovery, or processing was disabled. | Set processor path and processor FQCN; check `-XprintRounds`. |
| `Annotation processing is disabled` or empty generated dir | Build plugin/IDE passed `-proc:none`, or processor is undeclared. | Place processor in dedicated scope and inspect actual compiler args. |
| `UnsupportedClassVersionError` starting processor | Processor JAR uses a **class-file version newer than the compiler JVM**. | Upgrade compiler JDK or pick a compatible processor build. |
| `NoClassDefFoundError` inside processor | Missing **transitive processor dependency** on the processor path. | Read stack trace and processor graph; do not dump it into app runtime blindly. |
| `NoSuchMethodError` in processor or app | Version conflict, mismatched API/SDK support, or stale generated code vs. runtime libs. | Inspect `dependency:tree`/`dependencyInsight`, pin compatible versions, clean rebuild. |
| `FilerException: Attempt to recreate a file` | Processor emitted the same type across rounds, or two processors collide. | Fix round handling; check duplicate class names and service registrations. |
| `IllegalAccessError` on `com.sun.tools.javac.*` | Processor accesses **javac internals**, broken by module encapsulation / JDK update. | Upgrade to a vendor-supported processor or replace tool; avoid broad permanent `--add-opens`. |
| Generated class exists locally, missing in CI | IDE runs APT implicitly; CI lacks processor config or uses stale cache. | Reproduce via clean build using the exact wrapper/JDK; inspect outputs. |
| Duplicate generated sources | Both IDE and build tool run separate generators, or generated source was committed/compiled twice. | Standardize on one generation pipeline; fix source roots and output dirs. |
| Processor much slower after upgrade | Incremental processing disabled, larger annotation graph, or new version overhead. | Check compiler logs, cache hits, isolating/aggregating metadata, and benchmark. |
| `ModuleNotFoundException` / processor not found | Used `--processor-module-path` on a classpath JAR, or module lacks provider declaration. | Inspect JAR descriptor/service metadata; use the matching path option. |
| Tests run before mapper generation | Incorrect task ordering or tests rely on prior build artifacts. | Ensure compile task runs generation before tests; verify from clean. |

**Never fix issues by "permanently deleting all caches."** Clean once to **isolate the bug**, then declare **proper inputs, outputs, and dependencies** so incremental builds work reliably.

## 16. Annotation Processor Security and Dependency Supply Chain

### 16.1. What Can an Annotation Processor Do During a Build?

An annotation processor runs inside the **compilation process**, not inside an automatic sandbox. It can read any files accessible to the build process, run arbitrary Java logic, and—depending on the environment—access network or process APIs. Therefore:

- A processor JAR **is executable build-time code**, not passive metadata read by the compiler.
- CI builds holding secrets or credentials face higher **supply-chain impact** if a processor is compromised.
- `-proc:full` with broad classpath scanning weakens control over **which processors execute**.
- Version pinning and checksums do not replace **security review** or vulnerability scanning.
- Never pull critical build tooling from unvetted repositories.

### 16.2. Minimum Security Principles

1. **Explicit allowlist:** specify approved processors with `-processor` or equivalent build-tool configuration.
2. **Isolate processor path:** prevent runtime dependencies from accidentally becoming processors.
3. **Pin/review versions:** processors, annotations, compiler plugins, wrappers, and transitives.
4. **Verify origin:** artifact provenance, checksums/signatures, licenses, and security advisories.
5. **CI least privilege:** never expose production tokens to compile jobs that do not need them; restrict network and workspace access.
6. **Deterministic output:** avoid generators depending on wall-clock time, environment secrets, or undeclared external files.
7. **Audit generated code:** generated code becomes application code—test its behavior and check security.
8. **Review compiler compatibility:** especially processors calling `com.sun.tools.javac.*`, which are unsupported internals outside public Java SE APIs.
9. **Fail closed:** missing processors or expected generated classes must fail the build rather than shipping incomplete artifacts.
10. **Govern dependency updates:** monitor CVEs/advisories and roll out updates with testing and rollback plans.

**Do not imply `-proc:none` secures the whole build system**: Maven/Gradle plugins, scripts, and toolchains can still execute code. It is **one defense-in-depth layer**, not a security sandbox.

## 17. Upgrade Testing Matrix from JDK 21 to JDK 23/25/27

| Test | JDK 21 (baseline) | JDK 23 (origin of change) | JDK 25 LTS / 27 (current) |
| --- | --- | --- | --- |
| `javac` without processor flags; processor JAR on classpath only | Could auto-run under legacy policy. | **Does not auto-run**. | **Does not auto-run**. |
| `-processor FQCN` + matching `--processor-path` | Runs selected processor. | Runs selected processor. | Runs selected processor. |
| `-proc:none` | No processing. | No processing. | No processing. |
| `-proc:only` | Runs generation without final class compile. | Same. | Same. |
| `-proc:full` | Depends on JDK 21 update support; do not rely on old default. | Enables processing + compile. | Continues to be supported. |
| JDK 25 toolchain + `--release 21` | N/A if compiler is truly 21; uses JDK 25 toolchain. | Only when compiler version matches. | Produces Java 21 bytecode if generated code is also compatible. |
| Maven 3 `annotationProcessorPaths` + `annotationProcessors` | Explicit processor. | Explicit processor. | Continues working with compatible plugin/JDK. |
| Gradle `annotationProcessor` | Dedicated path. | Dedicated path. | Continues working with a JDK-compatible Gradle wrapper. |
| Compile missing processor & clean output | Might generate via legacy scan at baseline. | **Negative test fails** when App needs generated class. | Continues failing unless configured. |
| Security test with unapproved processor on app classpath | Might execute unintentionally. | No auto-run without flags; still lock down explicit config. | Still requires allowlist and verification. |

**Read the matrix with migration in mind:** reverting to JDK 21 to rely on legacy classpath scanning is not recommended. **The right target is an explicit configuration running cleanly on modern compiler JDKs**. When an app still needs a JDK 21 runtime, you can build with JDK 25 targeting `--release 21`.

### 17.1. Recommended CI Gates

- **Build reproducibility:** identical wrapper, JDK, dependency graph, and approved repositories produce verifiable results.
- **Processor execution:** logs and allowlists verify the exact processors that ran.
- **Generation correctness:** generated classes are present in the artifact and pass unit/integration tests.
- **No stale output:** `clean test` passes from a fresh checkout without IDE caches.
- **Compatibility:** compile for target release and run smoke tests on the **minimum supported runtime JDK**.
- **Security:** scan dependencies, processors, and build plugins; verify provenance and zero secret exposure.
- **Performance:** monitor compile times and incremental/cache hit ratios after processor upgrades.
- **Failure handling:** annotation processing errors must fail the pipeline without falling back to stale outputs or skipped tests.

## 18. Controlled Upgrade Process for Dependencies and Processors

### 18.1. Execution Flow

```mermaid
flowchart TD
    A["Inventory JDK, plugins, dependencies, processors"] --> B["Pick compiler JDK + --release target"]
    B --> C["Pin/review API + processor versions"]
    C --> D["Separate compile/runtime/processor paths"]
    D --> E["Specify processor allowlist"]
    E --> F["Clean build + inspect generated .java"]
    F --> G["Unit/integration + minimum runtime tests"]
    G --> H["Vulnerability/provenance checks"]
    H --> I["CI + canary, review lock/BOM diffs"]
    I --> J["Release + monitor + rollback"]
```

### 18.2. Step-by-Step Checklist

1. Record the **build JDK** via `java -version`/`javac -version` and the build-tool wrapper version.
2. Inventory source annotations, processor classes, JAR coordinates, and owners.
3. Determine the **minimum supported Java release**; set `--release` rather than adjusting only `source`/`target`.
4. Update compiler/Gradle/Maven plugins compatible with the chosen JDK.
5. Keep annotation APIs on the compile path and processors on the **processor path**.
6. Put processors on an **allowlist**; avoid broad `-proc:full` classpath scanning as a primary fix.
7. Pin versions in POM/version catalog/BOM/platform; review the transitive graph.
8. Enable dependency locking/verification or equivalent resolution/provenance controls.
9. Generate outputs from a **clean workspace**, inspect generated sources and tests, and ensure no stale files mix in.
10. Run tests on both the target JDK (25 LTS/27) and the minimum runtime JDK.
11. Inspect logs/diagnostics after processor updates, watching for `FilerException`, compiler internals, and incremental processing notices.
12. Perform vulnerability, license, and security reviews; limit build environment privileges.
13. Update CI/IDE docs so developers never need secret local workarounds to enable APT.
14. Publish the release, monitor for API/serialization/runtime regressions, and keep a tested rollback version ready.

### 18.3. When to Upgrade to JDK 25 LTS Instead of Staying on JDK 23

**JDK 23 is not an LTS release**; Java 25 is the current LTS in the release roadmap and Java 27 is already out. For new systems, prioritize a **vendor-supported JDK** compatible with your dependencies and processors rather than anchoring production on 23 just to study a 2024 change.

**JDK 23's explicit annotation processing policy** remains in force on newer JDKs; thus **you do not need to run JDK 23 to apply this lesson**.

## 19. Practice Exercises

1. Explain why moving from JDK 21 → 23 can make `GeneratedMapperImpl` disappear even when source code did not change.
2. In Section 7's demo, compile `App.java` with `-proc:none` and a clean output folder. Distinguish **processor did not run** from **processor ran and generated invalid code**.
3. Run the demo with `-processor demo.processor.GreetingProcessor` and `--processor-path`; locate `HelloServiceGreeting.java`.
4. Add `-XprintRounds -XprintProcessorInfo`; describe why the compiler executes multiple annotation processing rounds.
5. Change `HelloServiceGreeting` to collide with an existing type, observe `FilerException`, and propose a collision-free naming strategy.
6. Remove `-classpath build/greeting-processor.jar` while keeping `--processor-path`; explain why application sources fail to resolve `@GenerateGreeting`.
7. Remove `--processor-path` while keeping `-processor`; explain why the compiler fails to find the processor or uses the wrong path.
8. Try `-proc:only` and confirm the generated source exists while final compiled application classes do not.
9. Configure Maven 3 with `annotationProcessorPaths` and `annotationProcessors`; confirm the MapStruct processor does not land on the runtime classpath just for being declared as a processor.
10. Compare Maven 3's `annotationProcessorPaths` with Maven 4's `<type>classpath-processor</type>`; why can't you copy one directly into the other plugin line?
11. Configure Gradle `annotationProcessor`, Java toolchain 25, and `options.release=21`; explain why compile JDK differs from minimum runtime JDK.
12. Declare aligned MapStruct versions in `libs.versions.toml`; use `dependencyInsight` to trace a hypothetical conflict.
13. Enable dependency locking, create `gradle.lockfile`, then bump a dependency without updating the lock; observe the CI failure and lock diff review process.
14. Run Gradle `compileJava --info` before and after editing an annotated input; contrast isolating, aggregating, and non-incremental processors.
15. Design a pipeline combining dependency verification and vulnerability scanning; explain why checksums alone do not guarantee zero vulnerabilities.
16. Place an unapproved processor on the user classpath and run `-proc:full` inside an isolated test sandbox; analyze the risk of arbitrary code execution. **Never download or run genuinely untrusted JARs**.
17. Construct a matrix of JDK 21/23/25/27 and processors compiled for 21/25; mark which cells can raise `UnsupportedClassVersionError`.
18. Write a runbook for when a generated mapper exists locally on a developer machine yet is missing in CI: check compiler args, processor path, generated outputs, and caches.
19. Explain why `--enable-preview` does not fix a missing processor and why `--release 21` does not force a processor to run on Java 21.
20. Draft a versioning/update policy for an app using MapStruct, Lombok, a Maven plugin, and a Gradle subproject; list owners and mandatory checks.

## 20. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Annotation processing was removed in Java 23." | **No**. Only **default auto-discovery** when processing is unconfigured was turned off. |
| "With a processor JAR on the classpath, JDK 27 runs it automatically." | **No**, not without opt-in flags; it must be configured explicitly. |
| "Adding `-proc:full` is safe and sufficient." | Without limiting path/allowlist, it can run **every auto-discovered processor on the classpath**. |
| "`-proc:none` only suppresses warnings." | It **disables processing completely**, potentially dropping generated sources. |
| "`-proc:only` compiles the application successfully." | It runs **processing only**, skipping final normal class compilation. |
| "`--processor-path` replaces `-classpath` in all cases." | The two paths serve **processors** versus **source APIs**. |
| "`-processor` takes an annotation name." | `-processor` takes the **fully qualified processor class name**, not an annotation name. |
| "A Java 25 compiler with `--release 21` runs Java 25 processors on JDK 21." | Processors run on the **compiler JVM**; a Java 21 runtime only executes compatible artifacts. |
| "A BOM or version catalog automatically pins every transitive version." | **No**. Always verify the resolved graph and lock state. |
| "Gradle `implementation` automatically runs processors." | The Java plugin provides a separate **`annotationProcessor`** configuration. |
| "Processor JARs must be shipped at runtime." | Usually **no**; ship only generated classes and genuine runtime APIs. |
| "Maven 3 understands `<type>modular-processor</type>` like Maven 4." | **Never assume that**. The new mechanism belongs to Maven 4 + Compiler Plugin 4.x. |
| "JDK 23 is non-LTS so its annotation processing rule no longer matters." | **False**. The rule introduced in 23 persists across JDK 24–27. |
| "Annotation processors are always incremental in Gradle." | Processors must opt in and satisfy Gradle's contract, or full recompiles happen. |
| "Generated sources need no tests because a tool produced them." | **False**. They become real application code and can introduce bugs or security regressions. |
| "`-Djava.locale.providers=COMPAT` or `--add-opens` is a universal fix for JDK upgrades." | Unrelated to annotation processing failures; avoid unjustified legacy workarounds. |
| "Locking versions alone protects against swapped artifacts." | You also need checksum/signature verification and repository controls. |
| "IDE build passing means clean CI will pass." | IDE settings/caches may differ; clean CI is the authoritative verification. |

## 21. Official Sources and Takeaways

### 21.1. JDK and Annotation Processing

- [Oracle JDK 23 Release Notes — Annotation processing disabled by default, JDK-8321314](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): the specific change introduced in Java 23.
- [Inside Java — Quality Outreach: Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/): guidance on transitioning from implicit classpath scanning to opt-in.
- [Oracle JDK 23 — `javac` manpage](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `-proc`, `-processor`, and processor paths.
- [Oracle JDK 27 — `javac` manpage](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): confirmation that explicit annotation processing rules and syntax remain current.
- [Oracle JDK 27 — `AbstractProcessor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html), [`Filer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html), [`RoundEnvironment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): standard APIs for processors, rounds, and source generation.
- [Oracle JDK 27 — `SourceVersion`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/SourceVersion.html): reporting supported source versions.

### 21.2. Maven and Gradle

- [Apache Maven Compiler Plugin 3.x](https://maven.apache.org/plugins/maven-compiler-plugin/): plugin versions, `annotationProcessors`, `annotationProcessorPaths`, and release property.
- [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): `processor`, `classpath-processor`, and `modular-processor` in Maven 4.
- [Apache Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): direct/transitive dependencies, scopes, dependency management, and BOMs.
- [Apache Maven Enforcer — Built-In Rules](https://maven.apache.org/enforcer/enforcer-rules/): Java/plugin versions, dependency convergence, and upper-bound checks.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, `annotationProcessor`, and incremental processing.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `compileOnly`, `implementation`, and processor configuration.
- [Gradle — Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting compiler/test JDKs independently of the Gradle daemon.
- [Gradle — Version Catalogs & Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html): distinguishing coordinate centralization from version resolution.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): managing resolved transitive versions and saving lockfiles.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html): how checksums, signatures, and vulnerability scanning differ.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): verifying your Gradle wrapper supports the target build/runtime JDK.

### 21.3. Conclusion

**Remember:** Starting in **JDK 23**, `javac` **no longer runs annotation processors found on the classpath automatically without explicit annotation-processing configuration**. Across **JDK 23–27**, explicitly place processors on **`--processor-path`** or configure **Maven `annotationProcessorPaths` / Maven 4 processor dependency types / Gradle `annotationProcessor`**, ideally **specifying an allowlisted processor FQCN**. Separate **compiler JDK**, **artifact `--release`**, **runtime JDK**, and **processor/dependency versions**; use BOMs/catalogs to manage coordinates while pairing them with **dependency graphs, lockfiles, checksum/signature verification, and security reviews** for real build control. Verify through **clean CI, generated-source smoke tests, and integration tests on the minimum runtime**, rather than restoring broad `-proc:full` classpath scanning as a permanent fix. Java 23 was the historical turning point; this explicit, least-privilege rule **remains essential for Java 25 LTS and Java 27**.

# Annotation Processing and Declaring Processors in the Right Gradle Configuration

**Annotation processing** is part of Java compilation: `javac` can load small programs called *annotation processors*, letting them inspect types/annotations in source code and generate additional Java source, resources, or metadata. Gradle orchestrates this through `JavaCompile` tasks, especially `compileJava` and `compileTestJava`. What often causes errors is not a malformed annotation, but declaring the **annotation API** and the **processor implementation** in the **wrong Gradle configuration**.

For example, with **MapStruct**: source code imports `@Mapper` from `org.mapstruct:mapstruct`, while generating the `PersonMapperImpl` class is performed by `org.mapstruct:mapstruct-processor`. The two artifacts serve different roles:

```kotlin
dependencies {
    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}
```

Or with **Lombok**, the same artifact contains both annotation types and processor logic, so it is typically declared **twice in two scopes**:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.48")
    annotationProcessor("org.projectlombok:lombok:1.18.48")
}
```

The two Lombok lines are not redundant declarations: the first serves **source compilation**, and the second serves **processor execution**. Omitting either line can prevent `@Getter` from being recognized or prevent getters from being generated.

This lesson belongs to the **Compilation and Resources** section of Build Tool Gradle. After learning it, you will accurately distinguish annotations from annotation processors; understand JSR 269 and processing rounds; choose among `annotationProcessor`, `testAnnotationProcessor`, `compileOnly`, `implementation`, `testCompileOnly`, and `testImplementation`; run a **Java 17 + Gradle Kotlin DSL + MapStruct + JUnit 5** project; inspect generated sources, diagnose the processor path, recognize changes introduced in JDK 23, and optimize incremental compilation.

## 1. An Annotation Does Not Mean the Compiler Automatically Knows How to Generate Code

A Java annotation is metadata defined with `@interface`:

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {
    String value();
}
```

This is a **Java file defining an annotation**; no processor has been written yet. It can be applied to a class:

```java
package demo;

@GenerateGreeting("Hello")
public class Example {
}
```

However, simply having `@GenerateGreeting` in source **does not make the Java compiler automatically create `ExampleGreeting.java`**. You need a `javax.annotation.processing.Processor` with logic that reads the annotation and instructs `Filer` to create the corresponding file.

Besides annotation processing, there are several other mechanisms that use annotations:

- **Compile-time validation**: processor checks rules and emits diagnostics.
- **Source generation**: creates new Java sources (MapStruct, Dagger, AutoService…).
- **Metadata/resource generation**: generates service descriptors, configuration, or build resources.
- **AST compiler transformation**: Lombok modifies the compiler AST via its own mechanism; it does not necessarily emit a `Getter.java` file on disk.
- **Runtime reflection**: some frameworks inspect annotations with `RUNTIME` retention while the application runs; this is not compile-time annotation processing.

**Distinguish retention from processor:** `RetentionPolicy.SOURCE` means the annotation is not retained in the class file, yet it can still be processed by a processor during compilation. `RetentionPolicy.RUNTIME` allows reading via reflection at runtime; it **does not require** a processor to run and does not directly dictate the Gradle configuration.

## 2. How Does `javac` Run Annotation Processing in Rounds?

The Java annotation processing API is commonly referred to as **JSR 269** (Pluggable Annotation Processing API). Its main components:

| Component | Role |
| --- | --- |
| `javax.annotation.processing.Processor` | Contract invoked by the compiler to execute a processor |
| `AbstractProcessor` | Base class helping implement `Processor` |
| `ProcessingEnvironment` | Access to compiler utilities, options, filer, messager |
| `RoundEnvironment` | Set of elements examined in a processing round |
| `Element`, `TypeElement` | Models of declarations/type information |
| `Filer` | Creates Java source/class/resource outputs |
| `Messager` | Emits warnings/errors/notes at compile time |
| `META-INF/services/javax.annotation.processing.Processor` | Service descriptor allowing `javac` to discover processors on the processor path |

General cycle:

```text
src/main/java: @Mapper, @GenerateGreeting, ...
            |
            v
javac reads sources + compile classpath
            |
            v
Reads separate processor path
            |
            v
Discovers Processor implementations
            |
            v
Round 1: processor analyzes elements -> generates sources/resources
            |
            v
Round 2: newly generated sources may carry other annotations -> processed next
            |
            v
Final round: no new generated sources left to examine
            |
            v
javac compiles original sources + generated sources into .class
```

A processor can be invoked **multiple times in a single invocation**. Therefore, when writing your own processor, do not repeatedly create the same `Filer.createSourceFile(...)` file in every round; inspect elements and handle the lifecycle properly. Otherwise, you can hit `FilerException` because the file already exists.

### Where Do Processors Run?

Processors are **executed inside the compiler environment**, not inside the running application JVM after the build completes. A processor can use file I/O and its own Java code to produce sources/metadata; it is not an annotation executed by the application itself.

That is why the processor path is part of **trusted build-time executable code**. Use processors only from trusted sources and verify dependencies/versions just as you do for Gradle plugins.

## 3. There Are at Least Three Distinct Classpaths

| Classpath/path | Who uses it? | Typically related Gradle configurations |
| --- | --- | --- |
| **Main compile classpath** | Compiler must recognize imported types in `src/main/java` | `implementation`, `api`, `compileOnly` |
| **Main annotation processor path** | Compiler loads and executes processors for `compileJava` | `annotationProcessor` |
| **Main runtime classpath** | JVM when the application runs | `implementation`, `runtimeOnly`, and appropriate runtime dependencies |
| **Test compile classpath** | Compiler compiling `src/test/java` | `testImplementation`, `testCompileOnly`, and main outputs |
| **Test annotation processor path** | Compiler loads processors for `compileTestJava` | `testAnnotationProcessor` |
| **Test runtime classpath** | JVM and test engine running tests | `testImplementation`, `testRuntimeOnly`, and main/test outputs |

An annotation type such as `org.mapstruct.Mapper` must be visible to the source compiler, while the compiler needs the **processor implementation** from `mapstruct-processor` to generate `PersonMapperImpl`.

**The processor path does not automatically become the compile classpath.** Declaring:

```kotlin
dependencies {
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}
```

does not replace the dependency containing the **annotation types** imported by Java source. Conversely:

```kotlin
dependencies {
    implementation("org.mapstruct:mapstruct:1.6.3")
}
```

allows importing `@Mapper` but **does not automatically place `mapstruct-processor` on the processor path**.

Gradle separates these two roles because compiler code and generated-code APIs have different lifecycles, classloading, risks, and caching behavior.

## 4. Choosing the Right Configuration: Decision Table

| Scope | Purpose | Typically appears on | Example |
| --- | --- | --- | --- |
| `implementation` | API/source library needed at compile **and runtime** | Main compile + runtime | `org.mapstruct:mapstruct` when using `Mappers.getMapper` at runtime |
| `api` | Dependency in the public ABI of a `java-library` | Library and consumer compile API | Public method returning an external API type |
| `compileOnly` | Types/annotations needed to compile main, not placed on runtime automatically | Main compile | `org.projectlombok:lombok` annotations |
| `annotationProcessor` | Java processor code run during main `compileJava` | Main processor path | `mapstruct-processor`, Lombok processor |
| `runtimeOnly` | Module needed only when the application runs | Main runtime | A runtime provider/driver |
| `testImplementation` | Test source needs it at compile and run | Test compile + test runtime | Appropriate JUnit Jupiter API/engine |
| `testCompileOnly` | Types/annotations needed only when compiling tests | Test compile | Lombok annotations used in test sources |
| `testAnnotationProcessor` | Processor handling `src/test/java` | Test processor path | Lombok/MapStruct processor for test-specific sources |
| `testRuntimeOnly` | Component needed only when running tests | Test runtime | JUnit Platform launcher |
| `compileOnlyApi` | Public compile-time-only contract in a Java library | Library + consumer compile API | Public compile-only annotation/type |

**Classification rules:**

- Does source need `@Annotation`? → Provide the annotation API on the appropriate **compile classpath**.
- Does the compiler need to run a processor? → Provide the implementation on the appropriate **processor path**.
- Does runtime code call that library? → Pick `implementation`/`runtimeOnly` based on source usage.
- Do only test sources use the annotation? → Use **test** scopes.
- Does the public API of a `java-library` expose an external type? → Consider `api`/`compileOnlyApi` for that type, **do not expose the processor itself**.

### Not Every Annotation API Is `compileOnly`

Lombok annotation types usually are not needed at runtime. MapStruct, however, is commonly used with its runtime factory:

```java
PersonMapper mapper = Mappers.getMapper(PersonMapper.class);
```

The `Mappers` class resides in the **MapStruct API artifact**. If you use this call at runtime, `org.mapstruct:mapstruct` must be present at runtime; thus `implementation` is the right choice in the example. Do not replace `implementation` with `compileOnly` simply because `@Mapper` is an annotation.

## 5. Gradle Java Plugin Conventions and JavaCompile Tasks

In `build.gradle.kts`:

```kotlin
plugins {
    java
}
```

The Gradle Java plugin creates the corresponding tasks:

```text
src/main/java        -> compileJava        -> build/classes/java/main
src/test/java        -> compileTestJava    -> build/classes/java/test
src/main/resources   -> processResources
src/test/resources   -> processTestResources
```

`compileJava` has a dedicated property:

```kotlin
// Task configuration snippet, not a complete build.gradle.kts:
tasks.named<JavaCompile>("compileJava") {
    // Gradle configures the processor path automatically via the Java plugin.
    // Property to inspect/access: options.annotationProcessorPath
}
```

The purpose of the `annotationProcessor` configuration is to supply JARs for Gradle to place on **`JavaCompile.options.annotationProcessorPath`** during main compilation. For `compileTestJava`, the Java plugin provides the separate configuration `testAnnotationProcessor`.

Both `annotationProcessor` and `testAnnotationProcessor` are created by Gradle when applying the Java plugin; **you do not need a legacy third-party `apt` plugin just to use Java annotation processors** in modern Gradle versions.

Note: normally you declare processors with:

```kotlin
dependencies {
    annotationProcessor("group:processor-artifact:version")
}
```

rather than manually passing `-processorpath`/JAR filenames inside `options.compilerArgs`. Manually assembling the processor path easily misses transitive dependencies, gets Windows/Linux separators wrong, and makes it hard for Gradle to track task inputs.

## 6. Complete MapStruct Example with Java 17 and Kotlin DSL

This example clarifies **Java API at compile/runtime** vs. **processor executed only during compilation**. The project has class `Person`, DTO `PersonDto`, and interface `PersonMapper`. MapStruct generates `PersonMapperImpl.java`; Java main invokes the mapper and prints the result.

### 6.1. Requirements and Structure

Required:

- JDK/toolchain for Java 17 compatible with the Gradle Wrapper version;
- Gradle Wrapper properly generated/committed in the project;
- Maven Central reachable, or artifacts already present in the Gradle cache;
- No Lombok plugin or third-party annotation-processing plugin needed.

```text
mapstruct-gradle-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/java/demo/
    │   ├── Person.java
    │   ├── PersonDto.java
    │   ├── PersonMapper.java
    │   └── Main.java
    └── test/java/demo/
        └── PersonMapperTest.java
```

`build/` does not exist before the first build; Gradle creates the outputs directory. Do not commit `build/generated` like handwritten source code unless your architecture/project policy genuinely requires a separate published generated artifact.

### 6.2. `settings.gradle.kts`

```kotlin
rootProject.name = "mapstruct-gradle-demo"
```

### 6.3. `build.gradle.kts` — Complete File

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    // Contains @Mapper and Mappers.getMapper() used at runtime.
    implementation("org.mapstruct:mapstruct:1.6.3")

    // Contains the processor code that generates PersonMapperImpl.
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")

    // JUnit belongs only to test sources/test runtime.
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.test {
    useJUnitPlatform()
}
```

**Why `application`?** It is a core Gradle plugin that automatically applies the Java plugin, creates the `run` task, and provides `application { mainClass.set(...) }`. Configurations such as `implementation`, `annotationProcessor`, and `testImplementation` come from the Java plugin.

**Why MapStruct 1.6.3?** It is a documented stable release of MapStruct providing the two artifacts `mapstruct` and `mapstruct-processor`. Pinning the same version for both artifacts in this lesson avoids API/processor mismatch risks. If a project uses a newer version, check release notes and compatibility before upgrading.

**Why haven't we added `testAnnotationProcessor` yet?** The test only uses the mapper generated from **main Java source**; it does not declare a new mapper annotation in `src/test/java`. The main processor already processed `PersonMapper` during `compileJava`.

### 6.4. `src/main/java/demo/Person.java`

```java
package demo;

public final class Person {
    private final String name;
    private final int age;

    public Person(String name, int age) {
        this.name = name;
        this.age = age;
    }

    public String getName() {
        return name;
    }

    public int getAge() {
        return age;
    }
}
```

`Person` is the source model. MapStruct recognizes public getters by JavaBeans conventions to read `name` and `age`.

### 6.5. `src/main/java/demo/PersonDto.java`

```java
package demo;

public final class PersonDto {
    private String name;
    private int age;

    public PersonDto() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
```

The DTO has a no-argument constructor and setters. By not using Lombok, the example avoids depending on the ordering/interaction between two separate processors. Only the MapStruct processor is needed to generate the mapping code.

### 6.6. `src/main/java/demo/PersonMapper.java`

```java
package demo;

import org.mapstruct.Mapper;

@Mapper
public interface PersonMapper {
    PersonDto toDto(Person source);
}
```

This is a handwritten interface. There is no `PersonMapperImpl.java` source file created by the developer before the build. `@Mapper` requires `org.mapstruct:mapstruct` on the main compile classpath, while `mapstruct-processor` on the main annotation processor path will **generate the implementation**.

### 6.7. `src/main/java/demo/Main.java`

```java
package demo;

import org.mapstruct.factory.Mappers;

public final class Main {
    public static void main(String[] args) {
        PersonMapper mapper = Mappers.getMapper(PersonMapper.class);
        PersonDto dto = mapper.toDto(new Person("Ada", 37));

        System.out.println(dto.getName() + "; age=" + dto.getAge());
    }
}
```

`Mappers.getMapper` is a MapStruct API invoked **at runtime**, so `mapstruct` must be present on the application runtime classpath. `PersonMapperImpl` is generated during `compileJava`, compiled into `.class`, and then the factory locates the implementation class by MapStruct naming convention.

### 6.8. `src/test/java/demo/PersonMapperTest.java`

```java
package demo;

import org.junit.jupiter.api.Test;
import org.mapstruct.factory.Mappers;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PersonMapperTest {
    @Test
    void mapsNameAndAge() {
        PersonMapper mapper = Mappers.getMapper(PersonMapper.class);

        PersonDto dto = mapper.toDto(new Person("Grace", 42));

        assertEquals("Grace", dto.getName());
        assertEquals(42, dto.getAge());
    }
}
```

Test compilation uses `@Test` and `Assertions` from JUnit Jupiter via `testImplementation`. It uses the **mapper implementation generated in main**, so it **does not need `testAnnotationProcessor`** in this demo.

### 6.9. Commands and Stdout

Linux/macOS:

```bash
./gradlew clean compileJava --console=plain
./gradlew run --quiet
./gradlew test --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean compileJava --console=plain
.\gradlew.bat run --quiet
.\gradlew.bat test --console=plain
```

Once Gradle resolves the artifacts and builds successfully, **the stdout from Java `Main.main`** is:

```text
Ada; age=37
```

This is output from `System.out.println` in the Java source. Gradle may print logs, warnings, or progress depending on console/version; do not claim the entire terminal always contains only one line. A passing JUnit test may produce no stdout from the test itself.

### 6.10. Verifying the Generated File

After `compileJava`:

```text
build/
├── generated/
│   └── sources/
│       └── annotationProcessor/
│           └── java/
│               └── main/
│                   └── demo/
│                       └── PersonMapperImpl.java
└── classes/
    └── java/
        └── main/
            └── demo/
                ├── Person.class
                ├── PersonDto.class
                ├── PersonMapper.class
                ├── PersonMapperImpl.class
                └── Main.class
```

The exact path depends on configured Gradle plugins/tasks; with the standard Java plugin, **`build/generated/sources/annotationProcessor/java/main` is the default**. Do not look for generated code under `src/main/java` unless you intentionally changed the output directory.

Illustration of MapStruct-generated source (**illustrative snippet, not byte-for-byte output**):

```java
package demo;

public class PersonMapperImpl implements PersonMapper {
    @Override
    public PersonDto toDto(Person source) {
        if (source == null) {
            return null;
        }

        PersonDto dto = new PersonDto();
        dto.setName(source.getName());
        dto.setAge(source.getAge());
        return dto;
    }
}
```

Real generated source may include comments, `@Generated`, imports, and different formatting depending on version/options. What matters is that the class implements the interface, copies `name`/`age`, and is compiled by `javac` into bytecode.

## 7. Intentional Error Experiments: Removing One Dependency at a Time

Use a copy of the practice project; do not experiment on a production branch.

| Removal/change | Consequence |
| --- | --- |
| Remove `implementation("org.mapstruct:mapstruct:...")` | `PersonMapper.java` cannot find `org.mapstruct.Mapper`; `Main.java` also cannot find `Mappers` |
| Remove `annotationProcessor("org.mapstruct:mapstruct-processor:...")` | Source `@Mapper` may still compile, but **`PersonMapperImpl` is not generated**; main can fail when the runtime factory looks up the implementation |
| Put `mapstruct-processor` in `implementation` instead of `annotationProcessor` | Compiler may not run the processor per standard Gradle configuration; source generator is not guaranteed to run |
| Put `mapstruct-processor` only in `testAnnotationProcessor` | Serves only the test compiler; does not generate mappers for `src/main/java` |
| Remove JUnit `testImplementation` | `PersonMapperTest.java` fails to compile because `org.junit.jupiter.api` is absent from test compile classpath |
| Remove JUnit Platform launcher | Depending on Gradle/JUnit versions, test discovery/execution may lack the launcher or emit warnings/errors |
| Add `-proc:none` | Disables annotation processing even when a processor is declared |
| Delete generated file then run `compileJava` when custom config falsely marks task up-to-date | Must check task outputs/inputs and build lifecycle; with the standard Java plugin, generated outputs are tracked by Gradle |

One subtle point about MapStruct: `Main.java` **does not reference `PersonMapperImpl` directly by name at compile time**. Thus when the processor is missing, `compileJava` may still PASS, yet `Mappers.getMapper(PersonMapper.class)` throws an exception at runtime because the implementation is missing. Conversely, if Java source writes:

```java
// Incident illustration example:
PersonMapper mapper = new PersonMapperImpl();
```

then the compiler immediately reports `cannot find symbol: PersonMapperImpl` during compilation because the generated class was never created. Both are symptoms of the same problem—the processor did not run—differing only in **when the failure is detected**.

## 8. Lombok: Same Artifact in Both `compileOnly` and `annotationProcessor`

Lombok is popular for annotations like `@Getter`, `@Setter`, `@Builder`, and `@RequiredArgsConstructor`. For Java sources, configuration needs no extra plugin:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    compileOnly("org.projectlombok:lombok:1.18.48")
    annotationProcessor("org.projectlombok:lombok:1.18.48")
}
```

Example source:

```java
package demo;

import lombok.Getter;

public final class Book {
    @Getter
    private final String title;

    public Book(String title) {
        this.title = title;
    }
}
```

In other Java classes after the compiler runs Lombok:

```java
Book book = new Book("Gradle");
System.out.println(book.getTitle());
```

This is a **code snippet used after full Lombok configuration**, not a complete standalone Java file. It relies on the getter generated by Lombok in bytecode/AST. Lombok integrates deeply with `javac`, so it does not necessarily create `BookWithGetter.java` under the generated source directory.

### Why Not `implementation("lombok")`?

When getters/builders are generated by Lombok into bytecode, the application **does not need** the Lombok runtime library just to call already-generated getters/builders. `compileOnly` keeps Lombok off the runtime classpath. `annotationProcessor` is still required so the compiler executes Lombok.

If code directly calls a runtime API of some other library, evaluate its scope separately based on runtime usage; do not force `compileOnly` onto all annotations.

### Lombok in Test Sources

If `src/test/java` contains test classes that themselves use `@Getter` or `@Builder`, add:

```kotlin
dependencies {
    testCompileOnly("org.projectlombok:lombok:1.18.48")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.48")
}
```

If tests **only call getters generated by Lombok in main classes**, there is no need to re-declare the test processor just for that. Main `compileJava` already completed code generation before test compilation.

## 9. Test Processors Must Be Declared Separately When Test Sources Have Mappers

Consider a project using MapStruct and JUnit where **test source itself** defines a mapper:

```java
// src/test/java/demo/TestOnlyMapper.java
package demo;

import org.mapstruct.Mapper;

@Mapper
public interface TestOnlyMapper {
    PersonDto toDto(Person source);
}
```

This is an **additional file snippet** for the MapStruct example; to actually exercise the implementation in tests, write a test calling `Mappers.getMapper(TestOnlyMapper.class)` and assert the result.

Add:

```kotlin
dependencies {
    // If main implementation already provides the MapStruct API to test compile,
    // no need to repeat testImplementation for mapstruct just to see @Mapper.
    testAnnotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}
```

If test sources in another project **do not yet have the MapStruct API on the test compile classpath**, also declare `testImplementation("org.mapstruct:mapstruct:1.6.3")` or the appropriate test scope. The deciding factor is the **actual test compiler classpath**, not an assumption that the main processor is automatically inherited by tests.

When compiling tests, generated code normally goes under:

```text
build/generated/sources/annotationProcessor/java/test/demo/TestOnlyMapperImpl.java
```

Meanwhile main processor outputs remain under `.../main`. The two generated-source sets have distinct boundaries.

### Do Not Blindly Duplicate Processors for Tests

`testAnnotationProcessor` is not always needed:

- Tests only call public methods generated from main sources: **not needed**.
- Tests declare new `@Mapper`, `@AutoValue`, or `@Getter` annotations in test sources themselves: **needed** if you want the compiler to run the processor during `compileTestJava`.
- Tests only inspect reflection metadata of `RUNTIME` annotations: may need the annotation runtime library, which **does not imply** needing an annotation processor.
- Tests use a generated implementation in an external dependency: it is already inside the external JAR if the library author built it properly; the consumer **does not need to re-run** the library's processor.

## 10. JDK 23+ Changes Default `javac` Annotation Processing

Prior to Java 23, a `javac` invocation could **implicitly search for processors** on the classpath when no processor path was explicitly configured; thus some older tutorials only added a processor to `implementation` and saw code generation happen to work.

**Starting in JDK 23**, `javac` by default **does not implicitly enable annotation processing** unless at least one explicit configuration/activation option is supplied:

- `-processor` to specify processor classes;
- `--processor-path` or `-processorpath` to set the processor search path;
- `--processor-module-path` for modular processors;
- `-proc:full` (process annotations and compile) or `-proc:only` (process annotations only).

`-proc:none` always **disables** annotation processing.

Important consequence for Gradle: **declaring processors with `annotationProcessor` on the Java plugin is the standard and safer path**, because Gradle supplies an explicit processor path instead of relying on `javac` scanning the compile classpath arbitrarily. With actual Gradle/JDK versions, inspect compiler invocations via `--info` if you suspect plugins/custom tasks are overriding configuration.

Do not fix a JDK 23 failure by discarding Gradle's separation and dumping every processor into `implementation`. That uses the wrong scope and may not activate the processor as expected.

### Toolchain JDK vs. Daemon JVM

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

specifies the compiler/JDK used for Java tasks; it **does not automatically change the JDK running the Gradle Daemon** and does not put processor artifacts on the path. If IDE/CI uses toolchain 23 or 25 while local uses 17, annotation processing behavior that relied on old defaults can differ significantly.

**Rule:** Align Gradle Wrapper, JVM running Gradle, Java toolchain, processor version, and plugin versions. When upgrading JDKs, verify processor compatibility, especially for processors deeply integrated with `javac` internals like Lombok.

## 11. Reading Generated Sources and Changing the Output Directory

The Java plugin places generated sources by default at:

```text
build/generated/sources/annotationProcessor/java/main
build/generated/sources/annotationProcessor/java/test
```

These are **outputs of `JavaCompile`**, not a new `src/main/java` that you must manage manually. Gradle normally compiles generated sources in the same invocation, and Gradle IDE integrations recognize this location when imported properly.

If you want to change the output folder for the main processor:

```kotlin
// Snippet added to a build.gradle.kts that already has the Java plugin.
tasks.named<JavaCompile>("compileJava") {
    options.generatedSourceOutputDirectory.set(
        layout.buildDirectory.dir("generated/custom-apt/main")
    )
}
```

This changes where **generated Java sources** produced by annotation processors are written. Change it only with a real requirement; Gradle defaults are usually sufficient.

**Do not confuse `options.generatedSourceOutputDirectory` with `destinationDirectory`:**

- `generatedSourceOutputDirectory`: Java sources generated by processors.
- `destinationDirectory`: compiled `.class` bytecode.
- `options.annotationProcessorPath`: processor JARs, not where outputs are stored.

Do not manually add a generated source file to Git while keeping the processor generating that same file on every build. That can cause duplicate classes or stale code. In a typical project, `build/` should be in `.gitignore`, and generated sources are **reproducible products of the compiler task**.

### Generated Resources That Are Not Java Sources

A processor may also emit `META-INF/services/...` or metadata. Depending on the Filer API and how Gradle passes output locations, those resources may land in class output or another task output directory. Do not assume every annotation processor output is a `.java` file under `build/generated/sources`.

If a processor creates files outside locations tracked by Gradle, incremental/up-to-date checks can become inaccurate. Prefer processors that honor Filer/compiler outputs, and do not perform direct file I/O into the source tree unless explicit design/task tracking is in place.

## 12. How Gradle Decides Whether to Recompile

A Java compile task has multiple inputs:

```text
Java source files
    + compileClasspath (ABI / compile inputs)
    + annotationProcessorPath
    + compiler arguments & processor options
    + Java toolchain / compiler
    + declared external resource inputs
    -> compiled classes + generated sources/resources
```

Gradle provides **incremental Java compilation** and **compile avoidance**, yet annotation processors can make input/output graph changes harder than ordinary `JavaCompile`:

1. **Processor path is a sensitive input**: changing a processor's implementation can change generated code even when the public API of the processor JAR is unchanged.
2. **Processors may be incremental or non-incremental**: only processors that properly declare and follow Gradle's incremental processing contract can benefit from incremental optimization.
3. **Isolating processors** typically produce outputs depending on a single annotated element; **aggregating** processors can produce outputs depending on multiple elements.
4. **External files/configs outside Java sources** read by a processor must be declared properly as task inputs so Gradle knows when to recompile.
5. **Compiler args/processor options** affecting generated code are important inputs.
6. **Non-deterministic processors** (timestamps/randomness/unstable output order) hurt reproducibility and build caching.

Do not assume every version of Lombok/MapStruct is incremental merely because you placed the dependency in the right scope. That depends on the exact processor version, Gradle version, compiler, and which APIs the processor uses.

### Why Keep the Processor Path Separate from the Main Compile Classpath?

Gradle can analyze the public ABI of ordinary compile dependencies to skip recompiling when only a private method body changes. With a **processor JAR**, however, changing a method body inside the processor can alter generated sources. Therefore Gradle treats the processor path as a runtime-sensitive input; mixing processors into `compileClasspath` can degrade compile avoidance or allow unintended processor discovery/execution in older versions.

**Right optimization:** keep processor code on `annotationProcessor`, annotation APIs on compile scope, and avoid pulling application runtime dependencies onto the processor path.

## 13. Configuring Processor Options with `-A...`

Many processors accept options via compiler arguments:

```text
-AoptionName=value
```

With MapStruct:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.addAll(
        listOf(
            "-Amapstruct.unmappedTargetPolicy=ERROR",
            "-Amapstruct.suppressGeneratorTimestamp=true",
            "-Amapstruct.suppressGeneratorVersionInfoComment=true"
        )
    )
}
```

This is an **additional snippet** for the MapStruct project, not a standalone build file. Explanation:

- `mapstruct.unmappedTargetPolicy=ERROR`: instructs MapStruct to fail on unmapped target properties under that policy.
- `suppressGeneratorTimestamp=true`: omits timestamps in generated code to improve reproducibility.
- `suppressGeneratorVersionInfoComment=true`: omits version-info comments when appropriate.

**Pass only `-A...` options supported by your processor**, and attach them to the right task (`compileJava`, `compileTestJava`, or a custom `JavaCompile`). An unknown option may trigger an unsupported/unrecognized compiler error or be silently ignored by the processor. Do not assume `-A...` is a universal Gradle DSL property across frameworks.

You can use `tasks.withType<JavaCompile>().configureEach { ... }` when intentionally applying options to main, test, and custom source sets. In this example, however, only the main mapper uses MapStruct, so scoping to `compileJava` is clearer.

## 14. Diagnosing Whether a Processor Is Running

Useful commands in the MapStruct project:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration annotationProcessor
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencies --configuration testAnnotationProcessor
./gradlew dependencyInsight --configuration annotationProcessor --dependency mapstruct-processor
./gradlew compileJava --info --rerun-tasks
```

Windows PowerShell:

```powershell
.\gradlew.bat dependencies --configuration annotationProcessor
.\gradlew.bat compileJava --info --rerun-tasks
```

- `compileClasspath`: checks the **annotation API** (in the demo, `org.mapstruct:mapstruct`).
- `annotationProcessor`: checks whether the processor implementation resolves.
- `testAnnotationProcessor`: may be empty even when the main processor runs properly.
- `dependencyInsight`: shows which path pulls in the processor module and which version is selected.
- `--rerun-tasks`: forces relevant tasks to re-run even if previously UP-TO-DATE, useful for observing the compiler.
- `--info`: more detailed Gradle logs; does not always print every compiler argument or processor name.

### `-XprintRounds` and `-XprintProcessorInfo`

To inspect annotation processing rounds directly from `javac`, temporarily add:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.addAll(
        listOf("-XprintRounds", "-XprintProcessorInfo")
    )
}
```

Then:

```bash
./gradlew compileJava --rerun-tasks --console=plain
```

These flags belong to `javac` and their output varies by JDK/compiler/processor. They are **not performance tuning settings** to leave enabled permanently. In different compiler environments or IDE builds not delegated to Gradle, these flags might not behave identically to Gradle CLI runs.

In particular, **`dependencies --configuration annotationProcessor` only shows resolved JARs**; it does not prove `process()` actually ran. To verify, inspect generated files/compiled classes or processor logs and run the program/test exercising the generated output.

## 15. Inspecting the Processor Path via the Gradle API

`JavaCompile` exposes `options.annotationProcessorPath`. While debugging:

```kotlin
// Configuration illustration snippet, not a standalone file.
tasks.named<JavaCompile>("compileJava") {
    doFirst {
        val path = options.annotationProcessorPath
        println("Processor path files:")
        path?.files?.forEach { file ->
            println(file.name)
        }
    }
}
```

This snippet is for **observation** during practice. However, reading `Project`/Gradle model state in `doFirst` or task closures may be incompatible with the Configuration Cache in larger builds. For long-term diagnostics, prefer Gradle dependency reports or a typed task with modeled inputs, and check Configuration Cache requirements for your Gradle version.

**Do not fix** a processor issue with:

```kotlin
options.annotationProcessorPath = configurations.compileClasspath.get()
```

just to make a processor work. That destroys the separation between compiler APIs and executable processors, drags unnecessary libraries onto the processor path, and can degrade build performance. To fix a missing processor, place the right artifact in `annotationProcessor`.

### Do Not Add Generated Source Directory to `src/main/java`

Gradle already knows `JavaCompile`'s generated-source output. If you mechanically add:

```kotlin
sourceSets.main {
    java.srcDir("build/generated/sources/annotationProcessor/java/main")
}
```

you can create output dependency cycles, cause the compiler to scan generated sources from a previous run, or trigger duplicate class errors. Only add generated directories produced by **another task** when task dependencies/providers are wired properly—not the default processor outputs of `compileJava` itself.

## 16. Writing Your Own Processor: Separating API / Processor / Consumer Modules

To understand how an annotation processor works, imagine a multi-project build:

```text
:annotations
    src/main/java/demo/annotation/GenerateGreeting.java

:processor
    src/main/java/demo/processor/GreetingProcessor.java
    src/main/resources/META-INF/services/javax.annotation.processing.Processor

:app
    src/main/java/demo/app/Example.java
```

**Three distinct roles:**

- `:annotations`: contains the Java annotation definition (imported by consumer code to compile).
- `:processor`: contains the `Processor` executed at compile time.
- `:app`: source using the annotation; the Gradle compiler runs the processor to generate classes.

An `app/build.gradle.kts` might declare:

```kotlin
plugins {
    application
}

dependencies {
    compileOnly(project(":annotations"))
    annotationProcessor(project(":processor"))
}
```

This is an **architectural snippet**, not a runnable project since full `GreetingProcessor` source, service descriptor, and Java main are omitted. Its purpose is to show module-level separation. The `:processor` project typically must **depend on the annotation API** to compile, and `app`'s processor path must include any dependencies the processor needs when executed by `javac`.

### Processor Skeleton Example

```java
package demo.processor;

import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.TypeElement;

@SupportedAnnotationTypes("demo.annotation.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GreetingProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {
        // Must use Filer to generate actual sources/resources.
        // This skeleton does NOT generate any classes yet.
        return false;
    }
}
```

This is a **compiler plugin skeleton**, not a complete processor or runnable demo with output. It only illustrates the types/annotations involved in JSR 269.

For `javac` to discover the processor on the processor path, the JAR needs a service descriptor:

```text
META-INF/services/javax.annotation.processing.Processor
```

with contents:

```text
demo.processor.GreetingProcessor
```

When writing a real processor, use `processingEnv.getFiler().createSourceFile(...)`, generate source in the right package, pass originating elements to support incremental processing where applicable, handle `IOException`, avoid recreating files across rounds, and avoid reading arbitrary files unknown to Gradle.

**Do not force the compiler to find the processor via `implementation(project(":processor"))`**. The processor module is strictly build-time; app runtime should not pull in processor classes unless the app's own contract truly requires them.

## 17. Java vs. Kotlin Sources: Kotlin DSL Does Not Mean Kotlin Compilation

These two things are completely different:

- **`build.gradle.kts`** is a build configuration written in Kotlin DSL.
- **`src/main/java`** contains Java sources; Gradle uses `JavaCompile` and `annotationProcessor`.
- **`src/main/kotlin`** contains Kotlin sources, processed by the Kotlin Gradle Plugin / Kotlin compiler; Java annotation processing configurations **do not automatically replace** KAPT or KSP for Kotlin declarations needing code generation.

If a project uses Kotlin sources and a library requires annotation processing, check official support for:

- `kapt` (Kotlin Annotation Processing Tool) when the processor is supported via KAPT;
- **KSP** if the processor offers a compatible KSP implementation;
- Kotlin compiler plugins, when a library uses that mechanism instead of JSR 269.

**Do not choose `annotationProcessor` for `@Mapper` on a Kotlin interface and assume a JSR 269 processor will handle Kotlin sources identically to Java.** That depends on the Kotlin compilation pipeline, applied plugins, and whether the library supports KAPT/KSP.

In mixed Java/Kotlin projects, `JavaCompile`, Kotlin compile tasks, kapt/KSP tasks, and separate generated directories can coexist. Analyze each task/source set before adding dependencies.

## 18. Java Module System (JPMS) and Processors

Java 9+ distinguishes:

- **Compile module path** containing named modules required by source via `module-info.java`.
- **Annotation processor path** for classpath-style processors (ServiceLoader discovery).
- **Processor module path** (`--processor-module-path`) for modular processors in `javac`.

When sources form a JPMS module, `module-info.java` may need `requires static` for a compile-only annotation module or ordinary `requires` for an API with runtime behavior. This **does not mean** the processor implementation must be an application runtime module.

Illustrative example:

```java
module demo.app {
    requires org.mapstruct;
}
```

This is a **`module-info` snippet**, and exact module names should be verified against the MapStruct artifact/version in use. Lombok may need separate module metadata or `requires static lombok;` in modular sources; consult the Lombok/JPMS compatibility docs for your specific version.

Do not blindly add processor JARs to the application's `module-info.java` simply because Gradle compilation needs to run them. Processors run in the **compiler environment**, not as default application runtime dependencies.

When encountering `module not found`, distinguish app module path, `annotationProcessorPath`, processor module path, and Gradle variant selection; these are different contexts.

## 19. Incremental Annotation Processing: Isolating and Aggregating

Code-generating processors fall into two models in Gradle's incremental API:

**Isolating:** Each output is determined by a primary annotated source element, e.g., `UserMapperImpl` generated mainly from `UserMapper`. When an unrelated element changes, not all outputs need to be regenerated if the processor follows the incremental contract.

**Aggregating:** An output aggregates information from multiple annotated elements, e.g., a registry/index listing all classes annotated with `@Command`. Adding an element may require updating the aggregated output.

**Non-incremental:** The processor has not declared/complied with an incremental contract, so Gradle may force fuller recompilation.

When you **write a processor**, register incremental support only if the output logic truly satisfies Gradle's constraints. Reporting incorrect incremental metadata can trick Gradle into skipping a task while generated files are stale.

When you **use an existing processor**, pick a compatible version, check Gradle `--info` logs if compilation reports a processor forcing full recompilation, and avoid arbitrarily altering output directories or the processor path. Do not try to fake incremental behavior by manually marking generated files as source inputs.

### Inputs Outside Java Sources

A processor reading `config/mapper.yml`, `schema.json`, or another filesystem resource can produce different generated code when that resource changes. If the processor does not register that path properly as a Gradle input, the build cache or up-to-date checks can return stale outputs.

Solutions:

1. Per the processor's documentation, declare the resource as an input to `JavaCompile` or the relevant codegen task.
2. For processors you develop yourself, use proper resource-handling APIs so Gradle tracks the dependency.
3. Prefer processors with incremental support and clear documentation.
4. Do not disable caching across the entire build when inputs/outputs can be modeled accurately.

## 20. Source Generators and Code Generators Are Not Necessarily Annotation Processors

Many tools "generate code" via different mechanisms:

| Tool | Mechanism | Typical Gradle configuration/tasks |
| --- | --- | --- |
| MapStruct | JSR 269 processor | `annotationProcessor` on `compileJava` |
| Lombok (Java) | Compiler-integrated annotation processing / AST transformation | `compileOnly` + `annotationProcessor` |
| Dagger compiler | JSR 269 processor | Annotation API + separate processor |
| KAPT | Kotlin compiler + Java APT bridge | `kapt` via Kotlin plugin |
| KSP | Kotlin Symbol Processing | `ksp` via KSP Gradle plugin |
| OpenAPI/Protobuf generator | Typically a schema-to-source task | Dedicated plugin/task with `SourceTask`/outputs, not `annotationProcessor` |
| Java records / compiler language features | Java compiler language constructs | No annotation processor needed just because sources use records |

**Rule:** Look up the specific generator mechanism in the tool's documentation. If a tool runs `protoc` or an OpenAPI generator from a schema, you cannot fix it merely by adding `annotationProcessor("...")`.

## 21. Common Errors and Remedies

| Error/symptom | Scope to check | Common cause | Fix |
| --- | --- | --- | --- |
| `package org.mapstruct does not exist` | Main `compileClasspath` | Missing `mapstruct` API | Add `implementation("org.mapstruct:mapstruct:...")` |
| `cannot find symbol: PersonMapperImpl` | `annotationProcessor`, generated output | Processor did not run or mapper not processed | Add `mapstruct-processor` to `annotationProcessor`, check compiler args |
| Runtime factory cannot find `PersonMapperImpl` | Main generated classes and `runtimeClasspath` | Compilation did not generate implementation or packaged artifact lacks classes | Check `compileJava` and JAR contents |
| `package lombok does not exist` | Main `compileClasspath` | Missing Lombok annotation types | Add `compileOnly("lombok")` |
| Lombok `@Getter` present yet caller says getter missing | Main processor path | Only `compileOnly` declared, processing disabled, or JDK incompatibility | Add `annotationProcessor`, verify toolchain/version |
| Test compile missing generated class for test mapper | `testAnnotationProcessor` | Processor declared only for main | Add `testAnnotationProcessor` when test sources define annotations |
| Processor added to `implementation` yet JDK 23 generates no code | `annotationProcessor`/`javac` options | Relied on implicit discovery now disabled | Explicitly declare processor path |
| `-proc:none` left in compiler args | `JavaCompile` options | Annotation processing intentionally disabled | Remove flag or design compilation properly |
| `Processor not found` | Processor JAR/service descriptor | Wrong artifact, missing descriptor, bad classpath, or wrong processor name | Check `META-INF/services`, processor path |
| `FilerException: Attempt to recreate a file` | Processor logic/rounds | Processor generates the same file across rounds or generated source scanned as handwritten | Fix processor and generated directory wiring |
| No `.java` generated file visible even though Lombok works | Processor mechanism | Lombok modifies AST, does not necessarily emit `.java` files | Inspect bytecode/getters; do not expect `Getter.java` |
| `PersonMapperImpl.java` exists yet runtime still fails | Class output/JAR/runtime | Generated source not compiled/packaged, wrong classpath | Inspect `build/classes`, `jar tf`, `runtimeClasspath` |
| Processor runs in IDE but fails in CI | Gradle Wrapper/JDK/IDE compiler differences | IDE uses separate APT settings, Gradle config incomplete | Delegate IDE build/test to Gradle, fix Gradle declarations |
| Build slows down after adding processor | Incremental processor support/inputs | Non-incremental processor, oversized processor path | Check `--info`, slim path, upgrade processor |
| Compiler option `-A...` has no effect | Wrong option or applied to wrong `JavaCompile` task | Option name/version mismatch | Check processor/compile task docs |
| Generated code depends on timestamps | Nondeterministic generator | Generated output differs every build despite unchanged source | Use timestamp-suppressing options if supported |
| Annotation processor breaks on JDK upgrade | Processor/JDK compatibility | Relies on compiler internal APIs or lacks new JDK support | Upgrade processor, check release notes and Java toolchain |
| Sources are `.kt` yet `annotationProcessor` does not run | Kotlin compiler pipeline | Kotlin sources are not processed directly by `JavaCompile` | Use kapt/KSP if supported by processor |
| `module-info.java` present and processor/module missing | JPMS module/processor paths | Module path and processor path confused | Check each path separately; do not randomly add `requires` |
| Generated source not updated when external file changes | Processor reads input unknown to Gradle | Missing caching/incrementality inputs | Declare external resource input or fix processor |
| `annotationProcessor` resolves yet no generated source appears | Processor did not match annotations or emits no `.java` | Not every processor generates `.java` | Check rounds, diagnostics, and documented outputs |

**Classify by failure phase:**

- **Configuration/dependency resolution**: missing repository, nonexistent artifact version, module conflict.
- **Compile time**: annotation type not found, processor did not run, invalid generated source.
- **Runtime**: generated class absent from distribution, missing classloader/provider API, incorrect metadata.
- **Incremental/cache issue**: task stays UP-TO-DATE despite changed external input, generated files not tracked accurately.

Do not lump all four cases under "Gradle isn't picking up annotations".

## 22. Reliable Step-by-Step Debugging Approach

When a mapper/code generation fails to work, proceed in order:

1. **Identify the source set**: main, test, custom integration test, or Kotlin?
2. **Identify the annotation API artifact**: which module do sources import the annotation/types from?
3. **Identify the processor implementation artifact**: which JAR holds the processor class? Does it have a service descriptor?
4. **Compare resolved dependencies**: `compileClasspath` vs. `annotationProcessor`, or test equivalents.
5. **Check compiler version/toolchain**: Java 17, JDK 23+ default processing rule, processor compatibility.
6. **Inspect `-proc:none`/custom compiler args**: was processing accidentally disabled or processor path overridden?
7. **Force recompilation to observe**: `./gradlew compileJava --info --rerun-tasks`.
8. **Inspect generated outputs**: `.java`, `.class`, and resource files depending on processor type.
9. **Check runtime packaging**: does the JAR/distribution contain the generated implementation?
10. **Exercise via actual test/runner**: application code or tests must invoke the processor-generated output.
11. **Fix scope and options on the right task**: main vs. test, Java vs. Kotlin.
12. **Verify incremental/cache behavior** after a clean build works, rather than "fixing" by endlessly deleting `build/`.

Commands to verify actual state:

```bash
./gradlew :app:dependencies --configuration annotationProcessor
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration testAnnotationProcessor
./gradlew :app:compileJava --info --rerun-tasks
./gradlew :app:test --console=plain
```

These are **command snippets for a multi-project with subproject `:app`**. For the single-project demo in Section 6, omit the `:app:` prefix. On Windows use `.\gradlew.bat`.

## 23. Security, Reproducibility, and Version Management

An annotation processor is **executable code running inside the build**, not inert data. It can read sources, filesystem, environment variables, or open network connections depending on the permissions of the Gradle/Java compiler process.

Best practices:

- Use processors from trusted repositories; avoid plugins/artifacts from unknown origins.
- Pin processor versions; with MapStruct, keep `mapstruct` and `mapstruct-processor` aligned.
- When using a Version Catalog, declare **annotation API** and **processor artifact** separately to avoid confusion.
- Use Gradle dependency locking when teams need consistent resolved versions and dependency verification to validate artifact bytes.
- Avoid leaking secrets into compiler args, processor options, or logs.
- Never let a processor arbitrarily write into `src/main/java` or modify tracked sources during compilation.
- Keep generated code in Gradle-managed build outputs and commit artifacts only under an explicitly designed release process.
- Aim for reproducible generation: suppress timestamps/build-path metadata when supported by the processor.
- Test when upgrading compilers/JDKs or changing processor versions; processors using compiler internal APIs are particularly sensitive.

### Version Catalog Example

```toml
# gradle/libs.versions.toml
[versions]
mapstruct = "1.6.3"

[libraries]
mapstruct-api = { module = "org.mapstruct:mapstruct", version.ref = "mapstruct" }
mapstruct-processor = { module = "org.mapstruct:mapstruct-processor", version.ref = "mapstruct" }
```

Usage in a `build.gradle.kts` with the Java plugin:

```kotlin
dependencies {
    implementation(libs.mapstruct.api)
    annotationProcessor(libs.mapstruct.processor)
}
```

**Version Catalogs manage declarations**; they do not automatically place `mapstruct-processor` onto the `annotationProcessor` path. **The scope must still be right.** Both library aliases may point to the same version, yet their compiler/runtime meanings differ.

## 24. How to Choose Between `implementation`, `compileOnly`, and `annotationProcessor`

| Question | Choice |
| --- | --- |
| Which annotation or API types do sources import? | Put the artifact containing those types on the compile classpath |
| Is that API invoked by code at runtime? | `implementation` or `runtimeOnly` depending on source usage |
| Does the annotation exist only for compile time, with no runtime calls? | `compileOnly` is usually suitable |
| Must the compiler execute `Processor` code? | `annotationProcessor` |
| Do tests themselves declare mappers/annotations needing codegen? | `testAnnotationProcessor` plus the right test compile dependency |
| Do tests only use classes generated from main? | Main processor is enough; tests only need test libraries |
| Is the project a Java library exposing annotation library types in public ABI? | Consider `api`/`compileOnlyApi`, depending on runtime contract |
| Are sources in Kotlin rather than Java? | Check kapt/KSP/appropriate compiler plugin |
| Does the processor lack incremental support? | Accept/measure the cost, upgrade version, or switch tools |
| Does a tool generate files from schemas via an independent task? | Create/apply a codegen task; do not force it into `annotationProcessor` |

A general rule: **choose Gradle scopes by asking "who needs this dependency, and when?"**. When the compiler needs types, use compile scope. When the compiler needs to **run** processor code, use `annotationProcessor` scope. When the application JVM needs types at runtime, use runtime scope. When used only in tests, move to test scopes.

## 25. Self-Check Exercises

**Question 1.** In a Gradle Java project, you declare `implementation("org.mapstruct:mapstruct:1.6.3")` without `annotationProcessor`. Will `@Mapper` be recognized, and is `PersonMapperImpl` guaranteed to be generated?

**Answer:** The annotation type is on the compile classpath so the source usually compiles. However, without the MapStruct processor on the processor path, **implementation generation is not guaranteed**; modern Gradle should not rely on implicit discovery.

**Question 2.** Why does Lombok typically have two declarations sharing the same Maven coordinates?

**Answer:** `compileOnly` provides `@Getter` to the Java compiler, while `annotationProcessor` provides Lombok's code executed by the compiler. The two classpaths serve different roles.

**Question 3.** Test `PersonMapperTest` in the demo only calls the mapper generated from main sources. Must we add `testAnnotationProcessor`?

**Answer:** No. `PersonMapperImpl` was already generated by main `compileJava`. The test declares no new mapper.

**Question 4.** A file `src/test/java/demo/TestOnlyMapper.java` has `@Mapper`. Which scope supplies the processor to the test compiler?

**Answer:** `testAnnotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")`. The test compiler also needs the MapStruct annotation API on the test compile classpath.

**Question 5.** No `.java` file is generated, yet Lombok getters work fine. Is the processor broken?

**Answer:** Not necessarily. Lombok modifies the compiler AST and results may appear only in compiled classes. Inspect getters/class bytecode instead of expecting a generated Java file model for every processor.

**Question 6.** On JDK 23, simply adding a processor JAR to the compile classpath—does it still guarantee annotation processing runs automatically?

**Answer:** No. Default `javac` policy changed; declare the processor path explicitly via Gradle `annotationProcessor`.

**Question 7.** `./gradlew dependencies --configuration annotationProcessor` shows `mapstruct-processor`. Does that prove `process()` actually executed?

**Answer:** Not yet. It proves the artifact resolved for that configuration, not that the processor matched annotations and produced outputs. Verify compilation tasks, generated files, rounds/logs, and runtime behavior.

**Question 8.** You add `options.compilerArgs.add("-proc:none")` while Maven artifacts resolve properly. Will MapStruct generate the implementation?

**Answer:** No. `-proc:none` disables annotation processing.

**Question 9.** A processor reads `schema.json` outside Java sources, but Gradle does not know it is a task input. What bug can occur?

**Answer:** Gradle may consider the task up-to-date even when the schema changes, yielding stale generated output. Declare/model external inputs properly, or use a processor/task conforming to Gradle incremental APIs.

**Question 10.** Should you commit `build/generated/sources/annotationProcessor/java/main` to Git to "make sure" mappers are available?

**Answer:** In a normal project, no. This is generated build output; it should be regenerated during compilation and kept out of version control, unless a separate artifact process is explicitly designed.

**Question 11.** Sources are written in Kotlin under `src/main/kotlin`, while the build script is `build.gradle.kts`. Can this be treated as `JavaCompile` annotation processing just because the DSL is also Kotlin?

**Answer:** No. Kotlin DSL is the **build configuration language**; Kotlin sources are processed by the Kotlin compiler and require kapt/KSP/appropriate compiler plugins if using annotations/code generation on Kotlin sources.

**Question 12.** Why shouldn't you put all processor artifacts into `implementation` "just to be safe"?

**Answer:** It bloats compile/runtime classpaths, may fail to activate processors properly, degrades compile avoidance, and pulls unnecessary build-time code into the artifact/runtime graph.

## 26. Checklist for Real-World Projects

- [ ] Accurately identify the annotation API artifact and processor implementation artifact.
- [ ] Identify main/test/custom source sets and which compiler processes the sources.
- [ ] Place main processors in `annotationProcessor`, without relying on implicit compile-classpath scanning.
- [ ] Declare annotation types on the compile classpath with `implementation`/`compileOnly`/appropriate scope.
- [ ] Avoid pulling processor code into runtime when the application does not use it.
- [ ] Add `testAnnotationProcessor` only when test sources actually need a processor.
- [ ] Align Gradle Wrapper/JDK toolchain/processor versions; check JDK 23+ changes when upgrading the compiler.
- [ ] Ensure generated source/class/resource outputs are tracked by Gradle and do not overwrite handwritten sources.
- [ ] Inspect `dependencies` for `annotationProcessor` and `compileClasspath` separately; do not mix them.
- [ ] Run `compileJava`, inspect generated classes, and exercise them in real tests/runtime calls.
- [ ] Avoid `-proc:none` when generated code is needed.
- [ ] Check incremental annotation processing support and external processor inputs if build cache/up-to-date issues arise.
- [ ] Do not confuse Java annotation processing with kapt/KSP or other generator tasks.
- [ ] Review security/reproducibility, pin processor versions, and verify artifact integrity.

## Official Documentation

- [Gradle — Java Library Plugin: Declaring an annotation processor](https://docs.gradle.org/current/userguide/java_library_plugin.html): distinguishing `compileOnly` and `annotationProcessor`; annotation API and processor implementation.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `annotationProcessor`, `testAnnotationProcessor`, `JavaCompile`, and incremental annotation processing.
- [Gradle — JavaCompile CompileOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html): `annotationProcessorPath` and `generatedSourceOutputDirectory`.
- [Gradle — Incremental Java compilation / Annotation processing](https://docs.gradle.org/current/userguide/java_plugin.html#sec:incremental_annotation_processing): isolating/aggregating processors and limitations.
- [Gradle — Caching Java projects](https://docs.gradle.org/current/userguide/caching_java_projects.html): compile avoidance, processor classpath, and caching.
- [MapStruct — Installation (Gradle)](https://mapstruct.org/documentation/installation/): `mapstruct` and `mapstruct-processor` artifacts.
- [MapStruct — Reference Guide 1.6](https://mapstruct.org/documentation/1.6/reference/html/): `@Mapper`, generated implementations, compiler options, and Java project integration.
- [Project Lombok — Gradle Setup](https://projectlombok.org/setup/gradle): `compileOnly` + `annotationProcessor` and test equivalents.
- [OpenJDK — Annotation Processing Change from JDK 23](https://inside.java/2024/06/18/quality-heads-up/): `javac` policy requiring explicit annotation-processing configuration.
- [Oracle — JDK 26 javac Manual](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-processorpath`, `--processor-module-path`, `-proc:none/only/full`, `-XprintRounds`, and Filer outputs.
- [Oracle — javax.annotation.processing.Processor](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/annotation/processing/Processor.html): processing rounds, Processor lifecycle, and discovery.

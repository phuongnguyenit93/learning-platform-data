# Checking Java Requirements and Record Support by Version

When using Jackson to convert JSON into Java objects, choosing the right library version is only part of the problem. The runtime environment must understand the application's bytecode, the compiler must support the Java syntax in use, the build configuration must enable the right language level, and the Jackson version must be capable of mapping that data type.

This lesson focuses on how to verify those conditions, especially for **Java records**. A record is a data type commonly used as an immutable DTO; during deserialization, Jackson needs to recognize record components and invoke the canonical constructor to instantiate the object.

## 1. Distinguishing Java requirements from Jackson capabilities

Two independent questions must be answered:

1. **Does Java support the application's syntax and bytecode?** This depends on the JDK used to compile, source/release settings, and the JRE/JDK used at runtime.
2. **Does the Jackson version support mapping that data type?** This depends on the `jackson-databind` version, accompanying modules, and mapper configuration.

A project may run on a modern JDK yet still use a Jackson version too old to map records. Conversely, Jackson may support records while the project's compiler still sets `--release` to Java 11, preventing source code declaring records from compiling.

The compatibility chain can be visualized as follows:

```text
Java source code
    │
    ▼
JDK/compiler + source/release
    │
    ▼
Application bytecode
    │
    ▼
Actual JRE/JDK at runtime
    │
    ▼
Jackson databind + core + annotations + modules
    │
    ▼
JSON ↔ Java record mapping
```

Each layer has its own requirements. Looking only at `java -version` output is not enough to conclude that the entire project supports records.

## 2. Which Java version supports records?

A record is a special kind of class suited for representing data with fixed state. Java automatically generates members from record components, including accessors, equals, hashCode, toString, and the canonical constructor.

Example:

```java
public record UserDto(long id, String displayName) {}
```

Records have key version milestones:

| Java version | Record status | Development implication |
| --- | --- | --- |
| Java 8–13 | Records not in standard language | Cannot declare records with a standard Java compiler |
| Java 14 | First preview | Preview must be enabled at compile and runtime; should not be treated as a stable foundation |
| Java 15 | Second preview | Still depends on preview flags and matching JDK version |
| Java 16 and later | Standard (final) | Records can be used without enabling preview |

Records were introduced as a preview feature in Java 14 and Java 15, then became a standard feature in Java 16. For new projects or codebases requiring long-term stability, use Java 16 or later; in real systems, follow the LTS chosen by the project, such as Java 17 or Java 21.

Do not pick Java 14/15 preview just to try records in a deployed application. Preview features can change across JDK releases and require enabling flags at both compile time and runtime. If an application must support multiple environments, using standard records from Java 16 onward is much easier to control.

### 2.1. How does a record differ from a regular DTO class?

A traditional DTO class may be declared as follows:

```java
public class UserDto {
    private final long id;
    private final String displayName;

    public UserDto(long id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

For the same data, a record is more concise:

```java
public record UserDto(long id, String displayName) {}
```

Records fit when data is treated as a value that does not need state mutation after creation. Record components are final and records cannot extend another class. Records can still implement interfaces, declare additional methods, and validate data in a compact constructor.

Jackson needs to read component names and instantiate the record via its canonical constructor. This differs from many mutable JavaBeans, which are typically instantiated via a no-arg constructor and populated through setters.

## 3. Which Jackson version supports records?

Built-in record support in Jackson Databind was added in **Jackson 2.12**. With Jackson 2.12 or later and a Java runtime with standard records (Java 16+), Jackson can recognize record components and deserialize via the canonical constructor without writing a custom deserializer for normal cases.

Reference table:

| Jackson | Built-in record support | How to interpret |
| --- | --- | --- |
| Jackson prior to 2.12 | No built-in record support like newer releases | Do not assume ObjectMapper can bind records normally |
| Jackson 2.12 and later | Supports records | Works with records when Java environment and configuration are compatible |
| Jackson 3.x | Continues supporting records; higher minimum Java requirement | Review upgrade guide and new major version API namespaces |

**Practical condition for safe record usage:** source code using records is compiled with Java 16 or later, the application runs on Java 16 or later, and jackson-databind is 2.12 or later. If the project chooses Jackson 3.x, it must satisfy the 3.x line's Java baseline (Java 17 or later) and handle API/package changes during upgrade.

This table describes record feature milestones and does not replace a full compatibility matrix for every release. Each Jackson version also has its own minimum JDK requirement, which can vary by release line. When checking a specific project, inspect artifact metadata and release notes for the exact version you plan to use.

### 3.1. Why is jackson-databind required?

Jackson is commonly split into three artifacts:

- **jackson-core**: parser and generator, operating at the JSON token level.
- **jackson-annotations**: annotations describing mapping rules.
- **jackson-databind**: mapping between JSON and Java objects, including ObjectMapper and record binding capabilities.

The built-in record support milestone belongs to Databind. Seeing only jackson-core in the dependency tree does not prove the application has record data binding. You must determine the actual jackson-databind version on the runtime classpath.

Related artifacts must have consistent version management. Do not arbitrarily pair jackson-databind from one minor release with jackson-core or jackson-annotations from another minor release.

### 3.2. Records do not need a no-arg constructor

With a record:

```java
public record ProductDto(
    long id,
    String name,
    BigDecimal price
) {}
```

Jackson uses the canonical constructor matching the component list to instantiate the object. This is why records can deserialize without declaring a no-arg constructor, setters, or mutable fields.

Normally, `@JsonCreator` is not needed just for Jackson to recognize a record's canonical constructor. Add annotations only when describing special mapping or addressing a specific rule.

Record component names are provided by Java via record metadata. This differs from ordinary classes with multi-argument constructors, where recognizing parameter names can depend on compiler flags, annotations, or a parameter-names support module. Do not confuse record support with ParameterNamesModule.

## 4. Quick Java and Jackson verification matrix

When reviewing a project configuration, use the following table for orientation:

| Condition | Conclusion |
| --- | --- |
| Java 11 + Jackson 2.12+ | Jackson has record support, but Java 11 cannot compile/run standard records; conditions not met |
| Java 16+ + Jackson prior to 2.12 | Java understands records, but older Databind lacks built-in record support; upgrade Jackson or use another mapping approach |
| Java 16+ + Jackson 2.12+ | Basic conditions met for record binding; still verify actual dependencies and configuration |
| Java 17+ + Jackson 3.x | Matches Jackson 3.x Java baseline; handle major version changes |
| JDK 21 compiler with --release 11 | Cannot declare records in source compiled targeting release 11 |
| Compiled with Java 21, run on Java 11 | May hit UnsupportedClassVersionError if bytecode targets Java 16/17/21 |

This matrix evaluates only the main prerequisites. An application can still fail if the runtime classpath contains multiple Jackson versions, required modules are not registered, or Spring Boot provides a mapper configured differently from standalone examples.

## 5. Checking which Java version is actually used

Check the terminal, build tool, and application JDKs separately. The following commands can be run from the project directory.

### 5.1. Checking Java and the compiler

```bash
java -version
javac -version
```

- `java -version` shows the Java runtime invoked by `java` in `PATH`.
- `javac -version` shows the compiler invoked by `javac` in `PATH`.

These two commands can return different versions if multiple JDKs are installed or `PATH` is configured inconsistently. If `javac` does not exist, the terminal may only be pointing to a JRE or have an improperly configured JDK.

### 5.2. Checking the JDK used by Gradle

With Gradle Wrapper on Linux/macOS:

```bash
./gradlew -version
```

With Windows PowerShell:

```powershell
.\gradlew.bat -version
```

The output shows the Gradle version and the JVM running Gradle. This is the Gradle daemon's JVM, not necessarily the compiler JDK if the project configures a separate Java Toolchain.

If the project uses the Java plugin, inspect the toolchains detected by Gradle with the corresponding task:

```bash
./gradlew javaToolchains
```

Also read `build.gradle`, `build.gradle.kts`, convention plugins, and settings in `gradle.properties` to see which toolchain the project selects. Do not conclude the compiler uses the same JDK as Gradle solely from `gradlew -version`.

### 5.3. Checking the JDK used by Maven

```bash
mvn -version
```

The output shows which Java version runs Maven. Next, inspect `pom.xml`, Maven Compiler Plugin, Maven Toolchains Plugin (if present), and parent/BOM configurations. Maven running on one JDK does not mean the compiler is configured for the release required by the project.

### 5.4. Distinguishing four version levels

| Level | Question to answer |
| --- | --- |
| Build JVM | Which JDK runs Gradle/Maven? |
| Compiler/toolchain | Which JDK compiles the source code? |
| Source/release | Up to which Java version is syntax allowed in source code? |
| Runtime JVM | Which Java version runs bytecode in deployment? |

For example, a developer machine has JDK 21, yet the Gradle toolchain selects JDK 17 and `options.release = 17`. As a result, source code can only use Java 17 APIs/syntax and bytecode is compatible with Java 17; having JDK 21 in the terminal does not automatically make the application Java 21.

## 6. Checking Java configuration in Gradle

### 6.1. Java Toolchain

Toolchain configuration selects the compiler JDK:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This snippet instructs Gradle to use a Java 17 toolchain for relevant Java tasks. The toolchain can be pre-installed or provisioned by Gradle per environment settings.

Toolchain answers **which JDK is used to compile**. It does not by itself satisfy every deployment runtime requirement and does not replace defining the bytecode target.

### 6.2. Release configuration

You can constrain language level, standard APIs, and bytecode using `options.release`:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

When needed, combine toolchain and release for explicit configuration:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

If using standard records, release must be Java 16 or higher. Choose Java 17 or 21 depending on the application's baseline.

### 6.3. SourceCompatibility and targetCompatibility

Some projects configure:

```groovy
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
```

These two properties describe the source level and bytecode target in Gradle configuration. They do not select the compiler JDK. Moreover, setting source/target alone does not provide the full platform API restriction of `--release`; on modern JDKs, `options.release` usually expresses compatibility targets more clearly.

Read the final configuration after convention plugins are applied, as a module may inherit or be overridden by shared plugins. When multiple configuration files exist, do not read a single line in a module's `build.gradle` and stop there.

## 7. Checking Java configuration in Maven

Maven commonly declares the Java level via a property:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

This property is used by the Maven Compiler Plugin to compile targeting release 17. Older projects may use `maven.compiler.source` and `maven.compiler.target`; inspect the plugin version and effective POM configuration to confirm the final value.

You can inspect configuration after parent POMs and profiles are applied:

```bash
mvn help:effective-pom
```

If the project uses Maven Toolchains, inspect `toolchains.xml` and the corresponding plugin configuration. `mvn -version` only reports the JVM running Maven, whereas toolchains can pick a different JDK for the compiler.

## 8. Checking the actual Jackson version

Do not look only at versions declared directly in one file. Dependencies may be inherited from Spring Boot, the Jackson BOM, convention plugins, or transitive dependencies of other libraries.

### 8.1. Gradle: viewing the dependency tree

To inspect runtime dependencies:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To trace which dependency pulls in `jackson-databind` and which version is selected:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

If other modules need checking, run similarly with dependency names such as `jackson-core`, `jackson-annotations`, or `jackson-datatype-jsr310`.

Read all of the following details:

- Directly requested version.
- Final version selected by Gradle.
- Which dependencies request other versions.
- Whether any rule, constraint, platform/BOM, or resolution strategy alters the outcome.
- Whether `compileClasspath` and `runtimeClasspath` differ.

For errors occurring only when running the application, the runtime classpath is particularly important. A correct compile classpath does not guarantee the runtime classpath is also correct if separate configurations exist.

### 8.2. Maven: viewing the dependency tree

Use:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

You can broaden the filter to other Jackson artifacts or inspect the entire dependency tree. Check conflict/omitted lines to see which version Maven selected.

To view configuration after parent POMs, profiles, and dependency management are merged, use effective POM:

```bash
mvn help:effective-pom
```

### 8.3. Spring Boot and BOMs

Spring Boot usually manages Jackson versions via dependency management. If the application already uses the Spring Boot BOM, prefer letting the BOM manage related artifacts rather than setting per-module versions.

For example, upgrading only `jackson-databind` while keeping `jackson-core` or `jackson-annotations` on an older version can cause compatibility errors at runtime. When an override is needed, use a consistent version management mechanism and recheck the entire dependency tree.

A dependency name written in `build.gradle` or `pom.xml` is not necessarily the final loaded version. **The version resolved on the classpath is what the application actually uses.**

## 9. Testing records with Jackson

After confirming Java and Jackson meet prerequisites, create a small test verifying both serialization and deserialization.

### 9.1. Sample record

```java
import java.math.BigDecimal;

public record ProductDto(
    long id,
    String name,
    BigDecimal price
) {}
```

### 9.2. Round-trip check

```java
ObjectMapper mapper = new ObjectMapper();

ProductDto original = new ProductDto(
    101L,
    "Keyboard",
    new BigDecimal("1250000.00")
);

String json = mapper.writeValueAsString(original);

ProductDto restored = mapper.readValue(json, ProductDto.class);

if (!original.equals(restored)) {
    throw new IllegalStateException("Record round-trip failed");
}
```

This test checks:

1. Does the compiler accept record syntax?
2. Can the runtime load and instantiate the record?
3. Does Jackson serialize record components to JSON?
4. Does Jackson deserialize JSON through the canonical constructor?
5. Are types like BigDecimal preserved properly?

For simple records, a properly configured ObjectMapper can usually perform mapping without setters or a no-arg constructor.

### 9.3. Testing with JUnit

The check can be turned into an automated test:

```java
class RecordMappingTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void shouldSerializeAndDeserializeRecord() throws Exception {
        ProductDto original = new ProductDto(
            101L,
            "Keyboard",
            new BigDecimal("1250000.00")
        );

        String json = mapper.writeValueAsString(original);
        ProductDto restored = mapper.readValue(json, ProductDto.class);

        assertEquals(original, restored);
    }
}
```

In a Spring Boot application, add a test using the real `ObjectMapper` bean injected from the Spring context. That tests the application's actual configuration, including modules, customizers, and options applied by Spring Boot.

### 9.4. Testing JSON names different from component names

Records can still use annotations to express a JSON contract:

```java
public record UserRequest(
    long id,
    @JsonProperty("display_name") String displayName
) {}
```

Corresponding JSON:

```json
{
  "id": 42,
  "display_name": "An"
}
```

If legacy JSON names are supported during a transition period, consider `@JsonAlias` to accept alternative names when reading. Test both canonical names and compatibility names; do not assume the serializer writes out all aliases.

## 10. Notes when using records with other data types

### 10.1. Collections and generics

Records can contain collections or generics like regular classes:

```java
public record OrderDto(
    long id,
    List<String> items,
    Map<String, String> attributes
) {}
```

Jackson still needs accurate generic type information. When reading JSON directly into a standalone generic collection, use `TypeReference` or `JavaType`; record support does not eliminate type erasure issues.

### 10.2. Java dates and times

A record with `java.time` components:

```java
public record EventDto(
    String name,
    LocalDate eventDate,
    Instant createdAt
) {}
```

In Jackson 2.x, the standard module for Java Time is `jackson-datatype-jsr310` with `JavaTimeModule`. Ensure the module is registered in a standalone mapper or properly configured in Spring Boot.

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule());
```

Record binding and Java Time binding are two distinct capabilities. Jackson recognizing the canonical constructor does not mean every extended component type already has a suitable serializer/deserializer.

### 10.3. Nulls and primitive values

Records can have primitive components:

```java
public record AccountDto(long id, boolean active) {}
```

Primitives cannot hold `null`. If JSON sends `null` or omits a property, the outcome depends on deserialization features and configuration. For input data that needs to distinguish missing, null, and default values, consider wrapper types like `Long` or `Boolean`, or design an explicit request model.

Do not use Java-generated default values as a substitute for validation. After Jackson instantiates the DTO, the application still needs to validate data according to business rules.

## 11. Jackson 2.x and 3.x: upgrade notes

Major versions can change Java requirements, packages, APIs, and framework integration. Do not treat changing a version number in dependencies as a complete upgrade.

| Topic | Jackson 2.x | Jackson 3.x |
| --- | --- | --- |
| Java baseline | Depends on specific 2.x release; many apps use Java 8+ but must verify the exact artifact | Java 17 or later |
| Common namespace | `com.fasterxml.jackson.*` | `tools.jackson.*` |
| Records | Built-in support from 2.12 | Continues supporting records |
| Upgrade | Stay on 2.x ecosystem and check minor/patch alignment | Major upgrade; review migration guide and framework compatibility |

When upgrading from 2.x to 3.x:

1. Identify the minimum Java runtime of the application and deployment environment.
2. Check whether the Spring Boot/framework version supports the new Jackson line.
3. Read Jackson's official migration guide for the target major version.
4. Audit package imports, dependency coordinates, modules, and custom serializers/deserializers.
5. Check deprecated APIs or behavioral changes.
6. Run serialize/deserialize tests for DTOs, records, collections, dates/times, enums, polymorphism, and legacy payloads.
7. Inspect the runtime dependency tree to ensure 2.x and 3.x artifacts are not mixed.

Do not unilaterally upgrade Jackson in a stably running Spring Boot application without verifying Spring Boot's compatibility matrix. The framework may depend on APIs of a specific major version.

## 12. Recognizing errors caused by wrong version or environment

Common symptoms:

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Compiler reports `record` keyword unrecognized | Old JDK compiler or source/release too low | Check `javac -version`, toolchain, and `options.release`/`maven.compiler.release` |
| `UnsupportedClassVersionError` | Runtime JVM lower than bytecode level required | Check Java running the app and class file major version |
| Jackson cannot instantiate record | Old Databind, class is not a record at runtime, or mapping/constructor mismatch | Check runtime `jackson-databind`, JDK, and JSON types |
| `NoSuchMethodError` in Jackson packages | Jackson artifacts out of sync or library expects different API | View dependency tree of core, annotations, databind, and modules |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing artifact/module or classpath differs from build environment | Check runtime classpath and packaged dependencies |
| Errors with `LocalDate`/`Instant` | Missing or unregistered Java Time module, unsuitable format | Check `jackson-datatype-jsr310` and mapper configuration |
| Test with custom mapper passes while Spring Boot API fails | Test mapper differs from runtime bean or application customizers | Write test using Spring context and inject the real mapper |

Do not rely solely on exception names to conclude the cause. Read the `Caused by` chain, classes/packages appearing in the stack trace, and actual loaded artifact versions.

### 12.1. Inspecting bytecode when suspecting an outdated runtime

You can inspect a class's major version using `javap`:

```bash
javap -verbose -classpath build/classes/java/main com.example.UserDto
```

Common class file major versions:

| Java | Class file major version |
| --- | ---: |
| Java 8 | 52 |
| Java 11 | 55 |
| Java 16 | 60 |
| Java 17 | 61 |
| Java 21 | 65 |

For example, class file major version 61 requires a Java 17 or higher runtime. Running on Java 11 prevents the runtime from loading that class and can throw `UnsupportedClassVersionError`.

With records, inspecting bytecode helps when a newer compiler builds classes while the deployment environment still uses an older JDK. Inspect the exact failing application or library class, not just a sample class in tests.

## 13. Verification process before adopting records

When starting a module or upgrading dependencies, proceed in order:

### Step 1 — Identify deployment runtime

Record the JDK on local machines, CI, containers, and live runtime environments. If environments differ, treat the lowest version as the compatibility limit.

### Step 2 — Identify compiler and release level

Read the Gradle toolchain or Maven toolchain, along with `options.release` or `maven.compiler.release`. Ensure the release level is sufficient to compile standard records.

### Step 3 — Identify resolved Jackson version

Check `jackson-databind`, `jackson-core`, `jackson-annotations`, and related modules on the runtime classpath. Locate version sources from BOMs, Spring Boot, dependency constraints, or overrides.

### Step 4 — Cross-check record milestones

If using records, Java 16+ and Jackson Databind 2.12+ (or a newer major version compatible with its Java baseline) are required. For Jackson 3.x, verify Java 17+ and the migration guide.

### Step 5 — Write a test on the real mapper

Test serializing/deserializing a simple record. If running in Spring Boot, inject the real `ObjectMapper` bean. Add tests for generics, dates/times, nulls, JSON field names, and legacy payloads if the application uses them.

### Step 6 — Verify after packaging

Verify that the Java runtime and dependencies inside the packaged artifact/container match the tested configuration. A successful build on a developer workstation is not enough to prove the deployment environment is compatible.

## 14. Java and Jackson selection checklist

Before deciding to use records, check the following:

- [ ] Is the JDK running the application Java 16 or later?
- [ ] Does the compiler/toolchain JDK support records?
- [ ] Is source/release set to Java 16 or later?
- [ ] Do CI and deployment environments meet that Java level?
- [ ] Does the runtime classpath include jackson-databind 2.12 or later?
- [ ] Are jackson-core, jackson-annotations, and Jackson modules version-managed consistently?
- [ ] If using Jackson 3.x, has the project met Java 17+ and migration requirements?
- [ ] Do tests using the application's actual ObjectMapper pass?
- [ ] Have date/time, collection, generic, null, and enum components been tested?

If any condition remains unverified, record it as an uncertainty rather than concluding the project supports records.

## 15. Hands-on exercise

Suppose a Spring Boot application accepts JSON to create a user. Perform the following steps:

1. Run `java -version`, `javac -version`, and the command showing the Gradle/Maven JVM.
2. Locate toolchain and release configuration in build files or convention plugins.
3. Inspect the dependency tree to identify the resolved `jackson-databind` version.
4. Create a `UserRequest` record containing `username`, `email`, and `createdAt`.
5. Serialize the record to JSON and deserialize the JSON back.
6. Register the Java Time module if the mapper does not automatically configure it.
7. Write a test through the Spring context to use the application's real mapper.
8. Lower release to Java 11 in an experimental branch and observe the compiler rejecting record syntax.
9. Use the dependency tree to check whether another library pulls in an older Jackson version.
10. Write a summary stating the runtime JDK, compiler release, Jackson Databind version, related modules, and test results.

The exercise is complete when you can explain why the application supports or does not yet support records at each layer, citing evidence from build configuration and the dependency tree.

## 16. Key principles to remember

- Records were a Java preview feature in Java 14/15 and became standard in Java 16.
- Jackson Databind has had built-in record support since version 2.12.
- Using standard records requires a Java 16 or higher compiler and runtime; Jackson 3.x requires Java 17 or higher.
- The JDK running Gradle/Maven, compiler toolchain, source/release level, and deployment runtime are distinct values that can differ.
- Versions declared in build files are not necessarily the actual resolved versions.
- Keep Jackson artifacts on a consistent version line using an appropriate BOM or dependency management.
- With Spring Boot, inspect the framework-configured mapper and the Jackson version managed by the BOM.
- Verify compatibility via round-trip tests on the real runtime classpath before concluding compatibility.

When verifying record support, work from the JDK and compilation settings through to the resolved Jackson Databind version, and finish with a test executed in the application's actual environment.

# `implementation`, `api`, and Java Library API Boundaries in Gradle

When building a Java library consumed by other modules, Gradle needs to distinguish between two sets of dependencies: **libraries that your module uses internally for implementation** and **libraries whose types appear in the public interface so consumers must see them at compile time**. The `java-library` plugin supports this distinction via `implementation` and `api`.

If a library exposes a method returning `com.google.gson.JsonObject` while internally using `org.apache.commons.lang3.StringUtils`, the typical choice is:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("com.google.code.gson:gson:2.13.1")
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

In this case, a project consuming the library receives Gson on its **compile classpath** per the API contract, but does not automatically receive Commons Lang on its compile classpath merely because the library uses it internally. However, the consumer's **runtime classpath** will still normally include Commons Lang because the library code needs it at runtime.

This lesson clearly explains the principles, API/ABI boundaries, classpaths and Gradle variants, a **working two-module example with Java 17+ and Gradle Kotlin DSL**, trial-and-error experiments to understand impact, metadata publishing rules, and diagnostic steps.

## 1. Two Questions That Decide Dependency Scope

For each dependency `X` of a library, ask:

1. Does **the library's own source code** need `X` at compile time or runtime?
2. Does **the library's public contract** use a type from `X` that the consumer's compiler must see?

If `X` only supports a method body or internal helpers, `implementation` is typically appropriate. If a public method, constructor, superclass, interface, generic signature, or public annotation requires the consumer compiler to know a type from `X`, consider `api`, or `compileOnlyApi` if it is only needed at compile time.

### Comparative Example

```java
package demo.catalog;

import com.google.gson.JsonObject;
import org.apache.commons.lang3.StringUtils;

public final class CatalogService {
    // Gson is part of the public API:
    public JsonObject create(String name) {
        String formatted = StringUtils.capitalize(name);
        JsonObject result = new JsonObject();
        result.addProperty("label", formatted);
        return result;
    }
}
```

- `JsonObject` is in the **return type of a public method**: Gson is an API dependency.
- `StringUtils` is inside the **method body**: Commons Lang is an implementation dependency.
- You cannot determine scope solely from `import` lines, library popularity, or how many times a library is called.

A dependency can belong to the public API even if it appears only once in a signature, and still remain an implementation dependency even if called hundreds of times in private code.

## 2. How Does `java` Differ from `java-library`?

| Gradle Plugin | Kotlin DSL | Functionality |
| --- | --- | --- |
| Java | `plugins { java }` | Source sets, `compileJava`, `test`, `jar`, `implementation`, `compileOnly`, `runtimeOnly`… |
| Java Library | `plugins { `java-library` }` | Includes Java plugin capabilities and adds `api`, `compileOnlyApi`, and API/runtime variants for libraries |

For a standalone runnable application, `application` or `java` is usually sufficient. For a module **exposing a Java library** that other modules/projects compile against, `java-library` is the standard choice.

`api` **is not a built-in Kotlin function available in every build script**. The `api("group:module:version")` accessor is provided by the Gradle Kotlin DSL when a plugin creates the `api` configuration. If you use `plugins { java }` and call `api(...)`, you may encounter `Unresolved reference: api`; in that case, check the plugin before checking Maven Central.

**`java-library` does not automatically identify API classes by package name.** Placing classes in an `internal` package is a design convention; it does not mean Gradle hides those classes by default. Dependency boundaries are described via the public ABI and variants.

## 3. The Library's Classpaths and the Consumer's Classpaths Are Not Identical

Suppose `:catalog-lib` has:

```kotlin
dependencies {
    api("com.google.code.gson:gson:2.13.1")
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

The table below describes the standard Gradle Java Library model when a consumer uses `implementation(project(":catalog-lib"))`.

| Where the dependency is used | Gson, declared `api` | Commons Lang, declared `implementation` |
| --- | --- | --- |
| **Library's** compile classpath | Yes | Yes |
| **Library's** runtime classpath | Yes | Yes |
| **Consumer's** compile classpath | **Yes** via API variant | **Not automatically exposed** via library API |
| **Consumer's** runtime classpath | Normally yes | Normally yes |

`implementation` **does not mean "needed only at compile time"**; that is closer to `compileOnly`. Nor does it **mean "the consumer never sees the JAR"**. It hides internal dependencies from the **consumer compile API**, while the consumer's runtime still needs those implementation libraries to execute the library's code.

### Why Are They Different?

```text
:catalog-lib (java-library)
    api ---------> Gson
    implementation -> Commons Lang
             |
             |  consumer uses project(":catalog-lib")
             v
:consumer.compileClasspath
    catalog-lib API variant + Gson

:consumer.runtimeClasspath
    catalog-lib runtime variant + Gson + Commons Lang
```

This is a **logical** diagram, not an exact printout of every artifact. Another dependency of the consumer might bring Commons Lang onto the compile classpath along a separate path. If you see a different result, use `dependencies` and `dependencyInsight` to inspect the resolved dependency graph.

## 4. API and ABI: Places That Expose Dependencies

ABI (*Application Binary Interface*) is the information in class files that the compiler needs to compile or link consuming code. In Java, public/protected signatures and certain type/annotation information can be part of the ABI.

| Usage of `ExternalType` | Could it be an API dependency? | Reason |
| --- | --- | --- |
| `public ExternalType get()` | Yes | Public return type |
| `public void put(ExternalType value)` | Yes | Public parameter type |
| `public Api(ExternalType value)` | Yes | Public constructor |
| `public List<ExternalType> all()` | Yes | Generic argument in signature |
| `public class Api extends ExternalBase` | Yes | Superclass required by compiler |
| `public interface Api extends ExternalInterface` | Yes | Public superinterface |
| Public field/bound/annotation using an external type | Possibly yes | Compiler needs to see type metadata |
| ExternalType used only inside a private method body | Usually no | Consumer does not compile the method body |
| ExternalType used only as an internal parser/formatter | Usually no | Implementation detail |

**Do not oversimplify this to "only look for the word public".** In certain cases, the Java compiler still needs class files from a dependency you might consider private, such as type annotations on private members or overload resolution. Gradle's `java-library` documentation explicitly notes this exception. If the consumer compiler genuinely needs that class file, place the dependency in the compile API variant using `api` or `compileOnlyApi` as appropriate.

An external type appearing in a public contract often introduces **long-term coupling**: replacing Gson with Jackson can become a breaking change if users have already compiled code against Gson types.

## 5. Complete Example: `:catalog-lib` and `:consumer`

This example uses **Java 17**, Gradle Kotlin DSL, and two libraries from Maven Central. It avoids Spring or annotation processors so that the results accurately reflect the difference between the two configuration scopes.

### 5.1. Directory Structure

```text
api-boundary-demo/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── catalog-lib/
│   ├── build.gradle.kts
│   └── src/main/java/demo/catalog/CatalogService.java
└── consumer/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
```

The project needs a Java 17-compatible Gradle Wrapper and network access or cache to download dependencies. If a Wrapper is not yet present, it can be generated from an appropriate Gradle installation per official documentation; do not hand-write Wrapper files.

### 5.2. `settings.gradle.kts`

```kotlin
rootProject.name = "api-boundary-demo"
include("catalog-lib", "consumer")
```

`include` defines two subproject paths: `:catalog-lib` and `:consumer`. The settings file does not declare `api` or `implementation`; dependencies belong in project build scripts/plugins.

### 5.3. `catalog-lib/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // Gson appears in the public return type.
    api("com.google.code.gson:gson:2.13.1")

    // Commons Lang is used only internally in the implementation.
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

This is a library module. Having both dependencies present when compiling the library is normal; the difference lies in the **consumer-facing compile API**.

### 5.4. `catalog-lib/src/main/java/demo/catalog/CatalogService.java`

```java
package demo.catalog;

import com.google.gson.JsonObject;
import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class CatalogService {
    public JsonObject create(String rawName) {
        String trimmed = StringUtils.trimToEmpty(rawName);
        String label = StringUtils.capitalize(
                trimmed.toLowerCase(Locale.ROOT));

        JsonObject result = new JsonObject();
        result.addProperty("label", label);
        return result;
    }
}
```

- Gson's `JsonObject` appears in the public method `create`.
- Commons Lang's `StringUtils` is called only inside the method body.
- `Locale.ROOT` prevents lowercasing from depending on the host machine's locale.
- `CatalogService` builds the JSON object, while `:consumer` handles turning it into output text.

### 5.5. `consumer/build.gradle.kts`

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
    mainClass.set("demo.app.Main")
}

dependencies {
    // The consumer does not declare Gson or Commons Lang itself.
    implementation(project(":catalog-lib"))
}
```

`application` creates the `run` task and applies Java capabilities. The consumer module obtains the API dependency through `:catalog-lib`'s metadata.

### 5.6. `consumer/src/main/java/demo/app/Main.java`

```java
package demo.app;

import com.google.gson.JsonObject;
import demo.catalog.CatalogService;

public final class Main {
    public static void main(String[] args) {
        CatalogService service = new CatalogService();
        JsonObject item = service.create("  HELLO  ");
        System.out.println(item.get("label").getAsString());
    }
}
```

The consumer **imports `com.google.gson.JsonObject` directly**, even though `consumer/build.gradle.kts` only declares a project dependency on `:catalog-lib`. This is expected behavior because Gson is an API dependency of the producer.

### 5.7. Running and Verifying

Linux/macOS:

```bash
./gradlew :consumer:compileJava
./gradlew :consumer:run --quiet
```

Windows PowerShell:

```powershell
.\gradlew.bat :consumer:compileJava
.\gradlew.bat :consumer:run --quiet
```

When dependencies can be downloaded and the project is configured as above, the **stdout produced by Java `Main`** is:

```text
Hello
```

`StringUtils.trimToEmpty("  HELLO  ")` returns `"HELLO"`; `toLowerCase(Locale.ROOT)` returns `"hello"`; `StringUtils.capitalize` returns `"Hello"`. The Gradle console may include its own output depending on settings/version, so do not assume the entire terminal contains strictly one line.

If you run `./gradlew :consumer:jar`, the consumer JAR **does not automatically bundle all dependency JARs inside it**. The Application plugin's `run` task is provided with the runtime classpath; for standalone distribution, use an Application distribution or properly designed packaging. Do not use this to misjudge `api`/`implementation`.

## 6. Experiment 1: Misplacing Gson in `implementation`

In **`catalog-lib/build.gradle.kts`**, temporarily change:

```kotlin
api("com.google.code.gson:gson:2.13.1")
```

to:

```kotlin
implementation("com.google.code.gson:gson:2.13.1")
```

Keep the Java sources unchanged and run:

```bash
./gradlew :consumer:compileJava
```

In this demo project where Gson is not brought in by any other dependency:

- `:catalog-lib:compileJava` can still succeed: the library has Gson on its **own compileClasspath**.
- `:consumer:compileJava` will fail when the compiler needs `JsonObject`, because Gson **is not exposed in the compile API variant** of the library.
- The error message may be `package com.google.gson does not exist`, `cannot access JsonObject`, or a related class file error. Do not assume the exact error message string is identical across all JDKs.

**Proper fix:** restore `api("com.google.code.gson:gson:2.13.1")` in the module that owns the public method signature. Forcing every consumer to declare Gson directly just to mask a producer's broken API metadata is not a good solution for a library designed to expose Gson.

## 7. Experiment 2: Consumer Uses Commons Lang Directly

Keep Commons Lang as `implementation` in the library, then try adding this in `Main.java`:

```java
// Intentional error snippet: add this import and call this class in Main.
import org.apache.commons.lang3.StringUtils;
```

If the consumer directly calls `StringUtils` while only depending on `:catalog-lib`, the consumer compiler will **not automatically see Commons Lang through `catalog-lib`'s API**. When the consumer genuinely wants to use this library, the consumer must declare **its own dependency**:

```kotlin
dependencies {
    implementation(project(":catalog-lib"))
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

The fact that the consumer needs Commons Lang **does not mean** `:catalog-lib`'s public API should expose Commons Lang. Keep the `implementation` scope in the library if Commons Lang is not part of the library's public contract.

A crucial distinction: Commons Lang may still **appear on the consumer's `runtimeClasspath`** so `CatalogService` can run, but its presence at runtime does not grant the consumer permission to **compile** source code importing `StringUtils` when the dependency has not been exposed/declared to the compiler.

## 8. Four Frequently Confused Configuration Roles

The Gradle Java Library plugin creates several configurations with distinct roles:

| Role | Examples | Usage |
| --- | --- | --- |
| **Declarable** | `api`, `implementation`, `compileOnly`, `runtimeOnly` | Declare dependencies inside `dependencies { ... }` |
| **Resolvable** | `compileClasspath`, `runtimeClasspath` | Gradle resolves these into dependencies/files for the compiler and JVM |
| **Consumable** | `apiElements`, `runtimeElements` | The library exposes variants for consumers to select |

When a consumer compiles against a Java library:

```text
Consumer compileClasspath
    requests Java API usage
        |
        v
Producer apiElements
    contains library artifact/API
    and dependencies exposed via api / compileOnlyApi
```

When the consumer runs:

```text
Consumer runtimeClasspath
    requests Java runtime usage
        |
        v
Producer runtimeElements
    contains library runtime artifact
    and matching runtime dependencies from api,
    implementation, runtimeOnly
```

This is a conceptual diagram; Gradle also evaluates attributes (usage, category, Java version, library elements...), constraints, and capabilities. Do not add dependencies directly to `apiElements` or call `implementation.resolve()` as though they were resolvable configurations. To inspect actual resolved files, look at `compileClasspath` and `runtimeClasspath`.

**A project dependency is a declaration, not a fixed list of JARs.** `implementation(project(":catalog-lib"))` can select different variants depending on compile or runtime needs.

## 9. Distinguishing `api`, `implementation`, `compileOnlyApi`, and Other Scopes

| Java Library Scope | Library compile? | Consumer compile? | Consumer runtime? | Intent |
| --- | --- | --- | --- | --- |
| `api` | Yes | Yes | Yes | Public compile API and runtime |
| `implementation` | Yes | Not automatically exposed | Yes | Internal implementation needed at runtime |
| `compileOnly` | Yes | Not automatically exposed | No | Library compile-time only |
| `compileOnlyApi` | Yes | Yes | Not automatically included | Public compile-only contract |
| `runtimeOnly` | Not automatically a compile dependency | No | Yes | Needed only at runtime |
| `testImplementation` | For test compile/execution | Not part of main public API | Not part of main production runtime | Testing only |

### When to Use `compileOnlyApi`?

There are types that the consumer compiler must know about due to a public contract, yet the dependency does not need to be brought into runtime. Examples include **compile-time annotations** or a contract provided separately by another environment. In such cases, `compileOnlyApi` may be right:

```kotlin
plugins {
    `java-library`
}

dependencies {
    // The following artifact name is an illustrative placeholder only:
    compileOnlyApi("com.example:contract-annotations:1.0")
}
```

**Do not run the snippet above with the placeholder**; choose an actual artifact appropriate for your project. `compileOnlyApi` is not a way to hide runtime libraries. If code needs the class at runtime, you must ensure the runtime supplies it via an appropriate mechanism.

### `compileOnly` vs. `compileOnlyApi`

- `compileOnly`: **the library itself** needs the type at compile time; the consumer does not automatically receive the compile API dependency.
- `compileOnlyApi`: **both the library and the consumer compiler** need the type, but it is not automatically provided at runtime.

For a Java annotation processor, `annotationProcessor` must be added separately for the processor code executed by the compiler; the annotation classpath and processor path are not the same thing. However, **annotation processing does not automatically turn an annotation into `api`**. Scope still depends on whether types appear in the public contract or are used only internally.

## 10. How API Boundaries Affect Recompilation and Compile Avoidance

One benefit of `implementation` is shrinking the **compile classpath** of consuming modules and preventing accidental dependencies. This also enables Gradle to make better *compile avoidance* decisions.

For example, suppose a library changes only an internal formatting algorithm while the method signature remains:

```java
public JsonObject create(String rawName);
```

If the **ABI does not change**, consumers theoretically do not need to recompile solely because the method body or an implementation library changed. Gradle Java compile avoidance and ABI snapshots can leverage this boundary.

However, do not overgeneralize:

- Changes to public signatures, generic bounds, superclasses, or compiler-required annotations... can change the ABI.
- Changes in compiler options, annotation processors, task inputs, Gradle version, or build caching may still trigger recompilation.
- Some implementation changes can still cause the consumer compiler to need class files (for instance, type annotations in private metadata).
- **Runtime dependencies must still be correct**. Skipping consumer recompilation does not mean the code can run with missing or mismatched runtime artifacts.

The generally desired outcome: **consumers compile faster with fewer dependencies**, while accidental reliance on transitive libraries is caught early.

## 11. API Leakage via Generics, Inheritance, and Annotations

Several easily misclassified examples:

```java
// Generic type arguments are still part of the public signature:
public java.util.List<ExternalType> findAll();
```

```java
// The superclass type is also a dependency of the public binary contract:
public class PublicAdapter extends ExternalBase {
}
```

```java
// Public method parameter:
public void submit(ExternalRequest request);
```

If `ExternalType`, `ExternalBase`, or `ExternalRequest` comes from another library, the consumer compiler may need that dependency. You cannot hide them merely by using `implementation`.

Conversely:

```java
public String label() {
    return ExternalStringHelper.normalize(source);
}
```

If `ExternalStringHelper` is called only within the implementation body and the consumer compiler does not need its type, `implementation` is usually the appropriate scope.

**Exception:** The Java compiler occasionally needs the class file of a type appearing in what seems to be a private location; Gradle docs cite examples involving type annotations and overload metadata. When the consumer's compiler reports `class file for ... not found`, verify the actual dependency ABI requirements before choosing `api` or `compileOnlyApi`.

## 12. Designing an API Without Direct Reliance on Third-Party Types

Using Gson in a public API is not inherently wrong. However, if you want the freedom to swap serialization libraries later, you can expose a **DTO/record** owned by the library itself.

**Exposing Gson types:**

```java
public com.google.gson.JsonObject find(String id);
```

Consumers are coupled to Gson at compile time. Switching to Jackson changes the public signature, may force consumers to update their code, and constitutes a breaking API change.

**Using a public DTO owned by the library:**

```java
package demo.catalog;

public record CatalogItem(String id, String label) {
}
```

And:

```java
package demo.catalog;

public interface CatalogReader {
    CatalogItem find(String id);
}
```

The implementation can still use Gson, without it appearing in any public method signature:

```kotlin
dependencies {
    implementation("com.google.code.gson:gson:2.13.1")
}
```

This separation carries mapping overhead and additional types; the right choice depends on your public API contract. Do not create DTOs just to satisfy a mechanical rule, yet **consciously decide the degree of coupling** before publishing.

**`implementation` is not a security mechanism.** Consumers can still add Gson or Commons Lang to their own projects. It is a mechanism for **compile/runtime dependency exposure**, not JVM access control or JAR encryption.

## 13. API Boundaries When Publishing a Java Library

In a multi-project build, Gradle knows the public/runtime variants of `:catalog-lib` directly. When a library is published to a Maven repository, how dependencies are exposed depends on metadata:

- **Gradle Module Metadata** can preserve multiple variants/attributes and rich dependency information.
- **Maven POM** has simpler compile/runtime scopes. A standard Java library publication maps `api` to a compile dependency and `implementation` to an appropriate runtime dependency.
- For libraries **outside the Gradle ecosystem**, POMs may not represent the exact public API/implementation separation the author intended. Consumers should inspect the resolved graph.

An **optional** snippet, not required for the demo project:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "demo.catalog"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

This shows how to publish a Java component; it does not yet specify an actual repository and credentials. To inspect metadata before uploading to a registry, you can run the POM generation task, such as `./gradlew generatePomFileForMavenJavaPublication`, once this configuration is in place.

**Do not promote all `implementation` dependencies to `api` just to make the POM look simpler.** Doing so exposes internal dependencies as compile-time APIs to consumers.

## 14. Relationship to the Java Module System (JPMS)

Gradle scopes and Java 9+ `module-info.java` **are not the same mechanism**. However, when using Java modules, a typical intent-based mapping is:

| JPMS Declaration | Corresponding Gradle Configuration |
| --- | --- |
| `requires com.example.module;` | `implementation` |
| `requires transitive com.example.module;` | `api` |
| `requires static com.example.module;` | `compileOnly` |
| `requires static transitive com.example.module;` | `compileOnlyApi` |

An illustrative `module-info.java`:

```java
module demo.catalog {
    requires transitive com.google.gson;
    requires org.apache.commons.lang3;

    exports demo.catalog;
}
```

Module names and whether a dependency is treated as a named or automatic module must be **verified against the actual artifact/version**, not mechanically inferred from Maven coordinates. This snippet illustrates the mapping and compiles only in a project with an appropriately configured Java module path.

Gradle **does not automatically synchronize** `module-info.java` with `api`/`implementation`; build authors are responsible for keeping them consistent. JPMS `exports` restricts package visibility in the module system, whereas Gradle dependency scopes restrict **the set of JARs on the consumer's compile/runtime classpaths** without automatically blocking access to public classes by package.

## 15. Gradle Commands to Inspect Public Compile/Runtime Boundaries

From the complete project root in section 5:

```bash
./gradlew :catalog-lib:dependencies --configuration compileClasspath
./gradlew :catalog-lib:dependencies --configuration runtimeClasspath
./gradlew :consumer:dependencies --configuration compileClasspath
./gradlew :consumer:dependencies --configuration runtimeClasspath
```

Interpreting the results by purpose:

| Command | What to Observe |
| --- | --- |
| Library `compileClasspath` | Gson **and** Commons Lang because the library itself uses both |
| Library `runtimeClasspath` | Gson and Commons Lang because library code needs them at runtime |
| Consumer `compileClasspath` | Project dependency on catalog-lib, and Gson via API; Commons Lang does not appear by default via the library |
| Consumer `runtimeClasspath` | Project dependency and runtime dependencies, including Gson and Commons Lang |

To investigate **why** a module appears:

```bash
./gradlew :consumer:dependencyInsight --configuration compileClasspath --dependency gson
./gradlew :consumer:dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
```

In PowerShell:

```powershell
.\gradlew.bat :consumer:dependencyInsight --configuration compileClasspath --dependency gson
.\gradlew.bat :consumer:dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
```

These reports display the **resolved dependency graph** and may include transitive paths, selected versions, variants, or conflict reasons. Do not guess JAR order, indentation, or versions from the DSL alone; Gradle may resolve versions according to constraints and metadata.

**Do not use `configurations.implementation.get().resolve()`** to view the compile classpath. `implementation` is a **declarable** scope, not a resolvable configuration. Inspect `compileClasspath`/`runtimeClasspath` instead.

### Using `javap` to Observe Public Signatures

After compiling:

```bash
./gradlew :catalog-lib:classes
javap -public -classpath catalog-lib/build/classes/java/main demo.catalog.CatalogService
```

In the class output, you will see information similar to:

```text
public final class demo.catalog.CatalogService {
  public demo.catalog.CatalogService();
  public com.google.gson.JsonObject create(java.lang.String);
}
```

This is an **illustrative excerpt**; `javap` formatting may vary across JDKs. The key observation is that `JsonObject` is present in the public signature, whereas `StringUtils` is neither a return type, parameter, nor public superclass of the class.

## 16. Common Errors

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `Unresolved reference: api` in Kotlin DSL | Only the Java plugin is applied or the API configuration does not exist | For a library, apply `java-library` |
| Library compiles PASS, consumer compile FAILS due to missing external class | Public API uses a type declared only as `implementation` | Switch to `api`, or `compileOnlyApi` if compile-only |
| Consumer can import internal library locally but CI fails | Transitive compile classpath mismatch or consumer omitted direct dependency | Declare the proper dependency in the consumer and use the Wrapper |
| Consumer compile classpath is bloated | Overuse of `api` | Audit the public ABI and move internal libs to `implementation` |
| Consumer runtime error `NoClassDefFoundError` | Missing runtime dependency, wrong artifact/distribution, or binary incompatibility | Inspect `runtimeClasspath` and packaging setup |
| Consumer compiles, but `java -jar` lacks Commons Lang | Default JAR does not bundle dependencies automatically | Use Application distribution or proper runtime classpath |
| External type in generic signature but dependency missing | Generic arguments are still part of the public contract | Review `List<ExternalType>` and `api` |
| `compileOnlyApi` used for a runtime-needed dependency | Compile API succeeds, but JVM lacks the class | Choose `api` or an appropriate runtime contract |
| Runtime version differs from compile version | Variant, constraint, or version conflict | Run `dependencyInsight` per configuration |
| Changing an implementation dependency triggers consumer rebuild | Different ABI/task inputs, plugins, or compiler option changes | Inspect build logic and ABI snapshots rather than assuming a bug immediately |
| Module descriptor mismatches API scope | JPMS `requires` and Gradle DSL out of sync | Check `requires transitive`, `exports`, and Gradle variants |
| Old tutorial uses `compile` configuration | Legacy configuration removed in Gradle 7+ | Migrate to `implementation` or `api` as appropriate |

When a consumer fails to compile, **do not hastily add every dependency to `api` just to make the error go away**. Determine which types genuinely belong to the public contract, which dependencies are only needed at runtime, and which dependencies the consumer is using directly.

## 17. Checklist When Reviewing Java Library Dependencies

- [ ] Module that is genuinely a Java library applies `java-library`.
- [ ] Public method/constructor/field/supertype/generic signatures have been audited.
- [ ] Third-party types actually appearing in the public ABI are declared with the appropriate scope.
- [ ] Library implementation-only dependencies use `implementation` instead of `api`.
- [ ] Types needed for consumer compilation but not runtime have been evaluated for `compileOnlyApi`.
- [ ] Consumers using external libraries directly declare their own dependencies.
- [ ] Both `:consumer:compileClasspath` **and** `:consumer:runtimeClasspath` have been verified.
- [ ] `:consumer:compileJava`/tests are run to catch missing API dependencies.
- [ ] If the library is published, metadata/POM has been checked for proper compile/runtime scopes.
- [ ] If `module-info.java` is used, `requires transitive` has been reconciled with API exposures.
- [ ] `api` is not used as a security measure or as a substitute for public API design.

## 18. Self-Check Questions

**Q1.** `:lib` calls Commons Lang `StringUtils` inside a private helper and never mentions it in the public API. Should you use `api` or `implementation`?

**A:** Usually `implementation`. The library still compiles and runs with Commons Lang without exposing it to the consumer's compiler.

**Q2.** `:lib` has a public method `JsonObject parse(String)`. Why might consumer compilation fail if Gson is only `implementation`?

**A:** The public return type contains `JsonObject`, whereas `implementation` dependencies are not added to the consumer compile API variant. If Gson is part of the public contract, use `api`.

**Q3.** The consumer wants to import `StringUtils` for its own text processing. Should Commons Lang be promoted to `api` in the library?

**A:** Not necessarily. The consumer should declare Commons Lang directly because that is the consumer's own requirement.

**Q4.** Do `api` and `implementation` dependencies both appear on the consumer's runtime classpath?

**A:** Normally yes, via the Java library's runtime variant. The key difference is **compile API exposure**.

**Q5.** Does `List<ExternalType>` as a public return type count as exposing an external dependency?

**A:** Potentially yes. The compiler may require `ExternalType` because it is part of the generic method signature, even though the outer type is JDK's `List`.

**Q6.** How does `compileOnlyApi` differ from `api`?

**A:** Both expose the required type to the consumer's compiler, but `compileOnlyApi` does not automatically bring that dependency into the runtime variant.

**Q7.** Why can an `implementation` dependency still cause a `NoClassDefFoundError` when running the consumer?

**A:** If the runtime distribution is missing the artifact, library code may fail to locate the class at execution time even though the consumer compiler did not need to see it.

**Q8.** Does changing an implementation library without changing the public ABI always allow consumer `compileJava` to be skipped?

**A:** Not guaranteed. Gradle can avoid recompilation based on ABI, but other inputs, plugin configurations, and compiler conditions may still change.

**Q9.** In `module-info.java`, which scope does `requires transitive` typically correspond to?

**A:** `api`; however, the JPMS descriptor and Gradle dependencies are not automatically kept in sync by Gradle.

**Q10.** Which commands verify that Commons Lang is present at runtime but absent from the consumer's compile API?

**A:** Compare `:consumer:dependencies --configuration compileClasspath` against `--configuration runtimeClasspath`, then use `dependencyInsight` per configuration when you need to trace the reason.

## 19. Official Documentation

- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): API/implementation separation, ABI, compiler exceptions, and `compileOnlyApi`.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): declarable, resolvable, and consumable configurations.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): API/runtime variants, attributes, and consumer selection.
- [Gradle — Dependency Management for Java Projects](https://docs.gradle.org/current/userguide/dependency_management_for_java_projects.html): configuration scopes in Java libraries.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): project dependencies.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publishing Java components and metadata.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.

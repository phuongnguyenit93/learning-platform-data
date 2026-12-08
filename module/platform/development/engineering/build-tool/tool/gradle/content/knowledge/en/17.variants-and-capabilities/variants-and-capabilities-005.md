# Capabilities and Resolving Conflicts Between Libraries Sharing the Same Functionality in Gradle

A Java application can pull in **two libraries with different Maven coordinates that nonetheless perform the exact same role**: two SLF4J providers, two logging bridges, two backends for the same SPI, or an old library alongside its new replacement module. Because they have **different group/name coordinates**, normal version selection does not automatically conclude that they are mutually exclusive. The result can be multiple providers, duplicate classes, unpredictable load order, or inconsistent runtime behavior.

Gradle solves this with **capabilities**: identifiers stating **what functionality** a component or variant provides. If two components or variants in the same resolved dependency graph declare that they provide **the same capability** without a valid selection rule, Gradle detects the conflict and usually **fails resolution with an error** rather than silently keeping both.

This lesson belongs to the *Variants and Capabilities* section: it focuses on the meaning of capabilities, how to attach capabilities to projects or external modules, how Gradle detects conflicts, how to select one implementation, differences from attributes/variants/version conflicts, a hands-on **Gradle Kotlin DSL + Java 17** lab with no external libraries, and a diagnostic workflow.

## 1. The Problem: Duplicate Functionality Without Duplicate Module Names

Consider a hypothetical dependency graph:

```text
:app
├── org.example:logging-api:1.0
├── com.vendor:console-backend:2.0
└── org.other:file-backend:3.0
```

Both backends might provide `org.example:logging-backend`, even though their module names differ. Relying solely on coordinates, Gradle cannot infer that console backend and file backend **must be mutually exclusive**. Having both on the runtime classpath can cause service provider collisions or behavior the application was not designed to support.

A **shared capability** expresses the rule:

```text
console-backend ─┐
                 ├── provides org.example:logging-backend
file-backend ────┘

=> the same resolved dependency graph may keep
   at most one provider for the shared capability
```

This is a **logical constraint on functionality**, not a rule that all libraries in the same category must exclude each other. If an application is genuinely designed to use **two database drivers for two different database engines**, they **should not** be given an exclusive capability just because both names contain "driver."

### Four concepts to distinguish

| Concept | Question it solves | Example |
| --- | --- | --- |
| **Module coordinate (GAV)** | Which module and version is this? | `org.slf4j:slf4j-api:2.0.17` |
| **Version conflict** | Two dependency paths request **the same module** at different versions | `com.acme:core:1.0` and `com.acme:core:2.0` |
| **Variant/attributes** | Which **variant form** of one component is needed by usage/Java version/feature? | `java-api` vs. `java-runtime` |
| **Capability conflict** | Two **different providers** supply the same mutually exclusive functionality | `simple-backend` and `advanced-backend` both provide `org.acme:logging-backend` |

**Do not use "version conflict" as a catch-all for every dependency error.** Version conflicts are normally handled by Gradle's version selection rules; capability conflicts require selecting the right **provider** (or variant), which cannot be solved merely by bumping versions blindly.

## 2. Capability Identity and Default Capabilities

A capability has a **(group, name, version)** triple, for example:

```text
group   = org.example
name    = formatter-backend
version = 1.0
```

In Gradle, group/name indicates **the kind of functionality provided**, while version describes the **version of that capability**. It does not have to match the artifact name or library version, though clear and consistent conventions are important when multiple teams model a shared capability.

Every component normally has an **implicit/default capability** matching its coordinates—for instance, `org.apache.commons:commons-lang3:3.17.0` defaults to a capability with that same group/name/version. This helps Gradle identify variants belonging to the same component.

When declaring an **additional capability**, such as `org.example:formatter-backend:1.0`, you can attach it to the producer project's **outgoing variants**. Caution: **once you explicitly define capabilities on an outgoing configuration, re-declare the default capability if you want to keep it**. If you forget, consumers may no longer be able to resolve the variant by its default GAV capability as expected.

### A capability is not a Java annotation

A capability does not generate interfaces, discover implementations via reflection, or guarantee two providers share the same Java API. It is **metadata for Gradle's dependency resolution decisions**.

To be interchangeable at runtime, implementations must **genuinely be compatible** with the consumer's contract: the same SPI/API, consistent configuration, and no reliance on proprietary classes existing only in the excluded backend. Capabilities assist **detection and selection**, not rewriting Java code.

## 3. One Component, Many Variants; One Variant, Many Capabilities

Gradle resolves dependencies via *variant-aware resolution*. For example, a Java library usually publishes:

```text
Component: org.example:codec:1.0
  ├── apiElements      [usage=java-api, default capability]
  └── runtimeElements  [usage=java-runtime, default capability]
```

Compile consumers typically select `apiElements`; runtime consumers typically select `runtimeElements`. These variants are not two independent libraries arbitrarily mixed in a single resolution graph.

A component can also publish **feature variants**, such as `postgresSupport` or `testFixtures` with dedicated capabilities that consumers request when needed. In the Gradle API, **capabilities live on variants**, not just on project names.

| Decision needed | Primary mechanism |
| --- | --- |
| Need API JAR or runtime JAR? | Attribute matching, typically `org.gradle.usage` |
| Need `test-fixtures` or `postgres-support` feature? | Consumer **`requireCapability`** for the feature variant |
| Two differently named libraries supply an exclusive backend? | Shared capability on variants + **capability conflict resolution** |
| Need a Java library variant compatible with the JVM? | Variant attributes, toolchain/compatibility metadata |
| Want to pick a version of the same module? | Version selection / constraints / platforms |

**Key takeaway:** `requireCapability` to request a **variant with a specific capability** differs from `resolutionStrategy.capabilitiesResolution.withCapability` to **resolve a conflict among multiple candidates**.

## 4. When Should a Shared Capability Actually Be Declared?

Valid cases:

- **A single backend for an SPI**, e.g., the system specifies only one formatter backend per process.
- **Two interchangeable bridges** that cannot be loaded together while preserving semantics, such as certain logging bridge modules.
- **Old/new modules providing equivalent APIs** after a module rename or relocation, when you need to catch both coordinates entering the graph.
- **Mutually exclusive feature variants**, e.g., `standard` vs. `fips` when library policy allows only one.
- A library with **multiple classifiers/feature modes** where consumers must pick a specific mode.

Cases that should NOT automatically exclude each other:

- Two JDBC drivers serving **two different database types** in the same application.
- Two logger APIs that do not share a contract; a consuming library might legitimately need both APIs.
- Two JSON libraries genuinely used independently for separate use cases.
- Two Gradle plugins performing complementary tasks rather than acting as alternative providers.

**"Same functionality" must be defined by an architectural contract**, not merely because artifact names contain `logging` or `db`. Assigning capabilities carelessly can force Gradle to drop a needed dependency, causing runtime failures or broken builds.

## 5. The Capability Conflict Resolution Lifecycle

```text
1. Consumer requests dependencies for runtimeClasspath
2. Gradle receives module/project metadata and selects variants
3. Gradle builds the dependency graph + tracks capabilities
4. Detects A and B both provide the same capability X
5. No valid rule: resolution FAILS
6. Valid rule present: selects one appropriate candidate
7. Recomputes affected graph, discarding unselected candidate
8. Consuming tasks receive the resolved classpath
```

This happens **during dependency resolution**; it does not mean `build.gradle.kts` is read by the Java compiler as Java source, nor is it a task dependency cycle.

Different dependency graphs (such as `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`) can contain **different candidates**. A rule applied only to `runtimeClasspath` does not automatically apply to `testRuntimeClasspath` or custom configurations.

Without shared capability metadata, Gradle **may not know** two libraries replace each other. In that case you must add metadata or fix upstream publications; calling `withCapability` without any variant declaring that capability will not manufacture a conflict on its own.

## 6. Complete Example: Two Java Providers for One SPI

This example **uses no external dependencies**. It demonstrates Gradle detecting two providers with conflicting capabilities and then selecting one provider. The Java code runs on Java 17.

Four subprojects:

- `:spi`: publishes only the `MessageFormatter` interface.
- `:upper`: an implementation converting text to uppercase.
- `:bracket`: an alternative implementation wrapping text in `[...]`.
- `:app`: compiles only against `:spi` and uses `ServiceLoader` to load an implementation at runtime.

Both implementations are **intentionally mutually exclusive by exercise design**. Both publish capability `org.example.capdemo:formatter-backend:1.0`. When app requests both, Gradle reports a conflict until a resolution rule is added.

### 6.1. Directory layout

```text
capability-demo/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── spi/
│   ├── build.gradle.kts
│   └── src/main/java/demo/spi/MessageFormatter.java
├── upper/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/provider/UpperFormatter.java
│       └── main/resources/META-INF/services/demo.spi.MessageFormatter
├── bracket/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/provider/BracketFormatter.java
│       └── main/resources/META-INF/services/demo.spi.MessageFormatter
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
```

The exercise requires a **valid Gradle Wrapper** and a JDK/toolchain 17 compatible with the Gradle version in use. The `META-INF/services` files are **text files** containing the implementation class name; they are essential for `ServiceLoader` to discover the provider.

### 6.2. `settings.gradle.kts`

```kotlin
rootProject.name = "capability-demo"
include("spi", "upper", "bracket", "app")
```

Each project has its own `build.gradle.kts`. This build needs no repositories because all dependencies are project dependencies.

### 6.3. `spi/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

group = "org.example.capdemo"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

### 6.4. `spi/src/main/java/demo/spi/MessageFormatter.java`

```java
package demo.spi;

public interface MessageFormatter {
    String format(String input);
}
```

This is the public SPI. `:app` compiles against `:spi` without referencing `:upper` or `:bracket` classes in Java source.

### 6.5. `upper/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

group = "org.example.capdemo"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":spi"))
}

// The two variants typically consumed by Java consumers.
listOf("apiElements", "runtimeElements").forEach { variant ->
    configurations.named(variant) {
        // Keep the default capability of component :upper.
        outgoing.capability("org.example.capdemo:upper:1.0")

        // Declare that :upper is a formatter backend.
        outgoing.capability("org.example.capdemo:formatter-backend:1.0")
    }
}
```

**Why are both `outgoing.capability` lines needed?**

- `org.example.capdemo:upper:1.0` preserves the project's **implicit/default identity capability** once explicit capabilities are configured.
- `org.example.capdemo:formatter-backend:1.0` is the **shared functionality** that will conflict with `:bracket`.
- Attaching capabilities to **both `apiElements` and `runtimeElements`** lets compile and runtime consumers see the accurate metadata on their respective variants.

The `outgoing.capability` lines do not generate JARs or Java classes; that remains the responsibility of the Java plugin and source code.

### 6.6. `upper/src/main/java/demo/provider/UpperFormatter.java`

```java
package demo.provider;

import demo.spi.MessageFormatter;
import java.util.Locale;

public final class UpperFormatter implements MessageFormatter {
    @Override
    public String format(String input) {
        return input.toUpperCase(Locale.ROOT);
    }
}
```

### 6.7. Service file in module `:upper`

Create **`upper/src/main/resources/META-INF/services/demo.spi.MessageFormatter`** with the **exact** content:

```text
demo.provider.UpperFormatter
```

The filename must match the fully qualified name of interface `demo.spi.MessageFormatter`. The content must match the compiled implementation class name. This is the Java `ServiceLoader` convention.

### 6.8. `bracket/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

group = "org.example.capdemo"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":spi"))
}

listOf("apiElements", "runtimeElements").forEach { variant ->
    configurations.named(variant) {
        // Preserve component's own GAV capability.
        outgoing.capability("org.example.capdemo:bracket:1.0")

        // Same capability as :upper => mutual exclusion.
        outgoing.capability("org.example.capdemo:formatter-backend:1.0")
    }
}
```

The difference between the two modules is their **default capability** (`upper` vs. `bracket`); the shared capability (`formatter-backend`) has the exact same group/name with version `1.0`.

### 6.9. `bracket/src/main/java/demo/provider/BracketFormatter.java`

```java
package demo.provider;

import demo.spi.MessageFormatter;

public final class BracketFormatter implements MessageFormatter {
    @Override
    public String format(String input) {
        return "[" + input + "]";
    }
}
```

### 6.10. Service file in module `:bracket`

Create **`bracket/src/main/resources/META-INF/services/demo.spi.MessageFormatter`**:

```text
demo.provider.BracketFormatter
```

Modules `:upper` and `:bracket` can coexist **in the same repository** and compile independently. Conflict occurs only when **the same resolved dependency graph** attempts to select both providers sharing the capability.

### 6.11. `app/build.gradle.kts`: intentionally requesting both

```kotlin
plugins {
    application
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
    // Only the SPI contract is on the application's compile classpath.
    implementation(project(":spi"))

    // Two alternative providers requested at runtime.
    runtimeOnly(project(":upper"))
    runtimeOnly(project(":bracket"))
}
```

**Why `runtimeOnly`?** `:app` does not import `UpperFormatter` or `BracketFormatter`; it only uses `MessageFormatter`. Providers are loaded at runtime via `ServiceLoader`, so they do not need to be on the app's main compile classpath.

### 6.12. `app/src/main/java/demo/app/Main.java`

```java
package demo.app;

import demo.spi.MessageFormatter;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        MessageFormatter formatter = ServiceLoader
                .load(MessageFormatter.class)
                .findFirst()
                .orElseThrow(() ->
                        new IllegalStateException("No formatter provider"));

        System.out.println("Result: " + formatter.format("gradle"));
    }
}
```

`Main.java` compiles using `:spi` alone. At execution time, `ServiceLoader` reads service configuration resources to locate an implementation. If no valid runtime provider exists, the code throws `No formatter provider`.

**Do not rely on `findFirst()` ordering when two providers exist.** The exercise intentionally uses this API to make the difference easy to see, but in real applications, classpath/service lookup order is not a reliable basis for choosing a business provider. That is why capabilities enforce picking one implementation.

## 7. Lab Step 1: Observe the Capability Conflict Error

From the root project, run on Linux/macOS:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:run --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
.\gradlew.bat :app:run --console=plain
```

When Gradle resolves `:app:runtimeClasspath`, it detects:

```text
project :upper   provides org.example.capdemo:formatter-backend:1.0
project :bracket provides org.example.capdemo:formatter-backend:1.0

=> Cannot choose both candidates for the same capability
```

The block above is a **paraphrase of the error meaning**, not a guarantee of character-for-character error text. In the `dependencies` report, Gradle can print `FAILED` and capability conflict details; `:app:run` fails during classpath resolution **before Java main ever runs**. Therefore there is no `Result: ...` stdout from the program at this step.

**Note:** `dependencies` is a reporting task: in some cases it prints `FAILED` entries instead of returning a failing exit code like `run`. Read the report output, do not rely solely on exit codes.

### Inspecting producer variants

```bash
./gradlew :upper:outgoingVariants --variant runtimeElements
./gradlew :bracket:outgoingVariants --variant runtimeElements
```

Under `Capabilities` for each `runtimeElements`, you should see the project's own capability **and** the shared `formatter-backend` capability. `outgoingVariants` does not modify the project; it reports which variants/capabilities the project is ready to expose to consumers.

## 8. Lab Step 2: Specify the Selected Provider

To **select `:upper`** on conflict, append the following block to the **end of `app/build.gradle.kts`** (keeping everything else unchanged):

```kotlin
import org.gradle.api.artifacts.component.ProjectComponentIdentifier

// Applies only to :app's runtimeClasspath in this example.
configurations.named("runtimeClasspath") {
    resolutionStrategy.capabilitiesResolution
        .withCapability("org.example.capdemo:formatter-backend") {
            val winner = candidates.firstOrNull { candidate ->
                val component = candidate.id
                component is ProjectComponentIdentifier &&
                    component.projectPath == ":upper"
            }

            if (winner != null) {
                select(winner)
                because("Use one formatter backend: :upper")
            }
        }
}
```

**Note on `import`:** in `build.gradle.kts`, import statements must go at the **very top**, before `plugins`. When adding this snippet, move `import org.gradle.api.artifacts.component.ProjectComponentIdentifier` to the top of the file; put only the **`configurations.named(...)` block** at the bottom.

Explanation:

- `withCapability("org.example.capdemo:formatter-backend")`: applies the policy **for the capability with that group/name**, without needing a version in the argument.
- `candidates`: the set of variants/components actually competing for the capability in the graph.
- `ProjectComponentIdentifier` and `projectPath == ":upper"`: accurately identifies the project provider instead of parsing fragile log strings.
- `select(winner)`: chooses a candidate **actually present among the conflict candidates**.
- `because(...)`: records a meaningful reason so readers of dependency reports understand why this provider was selected.
- If `:upper` is absent from `candidates`, the example **does not blindly select** `:bracket`; the conflict continues to demand a proper policy.

After adding the policy, run:

```bash
./gradlew :app:run --console=plain --quiet
```

If Java files and service descriptors are accurate, stdout **from Java main** is:

```text
Result: GRADLE
```

`UpperFormatter` uses `toUpperCase(Locale.ROOT)`, so `"gradle"` becomes `"GRADLE"`. `:bracket` is excluded from the app's runtimeClasspath for this exclusive capability.

With a suitable Gradle Wrapper, JDK, and standard plugins, the build loads the right Java provider. **Gradle's console output** may still include Gradle messages despite `--quiet`; the block above is the line printed by the application.

### Trying `:bracket` instead

Change the condition to:

```kotlin
component.projectPath == ":bracket"
```

and update `because` accordingly. Run `:app:run`, and the program's stdout will be:

```text
Result: [gradle]
```

This verifies that **capability resolution swaps the library on the runtime classpath**, without changing `Main.java` source code.

## 9. Do Not Confuse `select`, `selectHighestVersion`, and `requireCapability`

| API | Meaning | Appropriate use case |
| --- | --- | --- |
| `resolutionStrategy.capabilitiesResolution.withCapability("g:n") { select(candidate) }` | On conflict: pick **a specific candidate** | Preferring an approved logger/backend |
| `withCapability("g:n") { selectHighestVersion() }` | On conflict: pick the candidate with the **highest capability version** | Old/new libraries are compatible replacements with a trustworthy version scheme |
| `capabilities { requireCapability("g:n") }` in a dependency declaration | Request a **variant with the specified capability** from that component | Selecting features like `test-fixtures`, `db-support`, etc. |
| `components.withModule<Rule>("g:m")` or `components.all<Rule>()` | Fix/enrich variant metadata before resolution | External modules lacking capability metadata |

**`selectHighestVersion()` does not necessarily pick the module with the highest artifact version in every case.** Capability version is separate metadata and may not reflect quality or compatibility between two implementations. For example, picking a logging provider because its capability version is `4.0` instead of an architecturally approved `2.0` provider could be wrong.

If your goal is to **exclude a specific unapproved implementation**, choose the candidate via the API and record `because`. Do not add a global `selectHighestVersion()` rule for all capability conflicts without understanding the consequences.

### `requireCapability` serves feature variant requests

**Snippet example** consuming a feature published by a producer:

```kotlin
dependencies {
    implementation("org.example:client:1.0") {
        capabilities {
            requireCapability("org.example:client-json-support")
        }
    }
}
```

This runs only if the corresponding artifact/variant actually exists; `org.example:client:1.0` is an **illustrative placeholder**. It requests a special feature from a component—it **does not resolve** conflicts between two distinct external modules sharing functionality.

## 10. Capability Conflicts and Version Conflicts Are Not the Same

Two requests:

```text
org.demo:core:1.0
org.demo:core:2.0
```

are **two versions of the same module**. Gradle has dedicated version conflict resolution (constraints, platforms, strict versions, selection rules).

Two requests:

```text
org.vendor:logging-backend-A:1.0
org.other:logging-backend-B:3.0
```

are **two differently named modules**, and will not automatically be recognized as mutually exclusive without shared capability metadata.

Distinguish the fixes:

- **Version conflict**: inspect `dependencyInsight`, constraints/BOMs, rich versions, and compatibility.
- **Capability conflict**: inspect which components publish which capabilities, pick the right **implementation/variant**, or fix metadata.
- **Duplicate classes on classpath without a capability conflict**: may need appropriate capabilities attached to external modules, or addressing duplicated/shaded artifacts directly.
- **Task dependency cycle**: completely unrelated; use the task graph / `--dry-run`, not capability resolution.

Do not use `force("module:version")` pretending to resolve two **differently named modules** providing the same functionality: forcing one module's version does not tell Gradle which alternative provider component to remove.

## 11. External Modules Lacking Capability Metadata: Component Metadata Rules

Not all libraries published via Maven POMs declare capabilities. A Maven POM describes group/name/version and dependencies, yet **lacks a full equivalent field for Gradle capabilities**. A library might also have been released before Gradle feature metadata existed.

Gradle lets a **component metadata rule** add capabilities to variants of external modules **after loading metadata and before resolution**.

A well-known example: the two libraries `log4j:log4j` and `org.slf4j:log4j-over-slf4j` both provide the Log4j 1.x API/bridge as mutual replacements. If both enter the graph, they can compete over the same classes/contract rather than working independently. You can attach a `org.example.legacy:log4j-bridge` capability to both so Gradle detects the collision.

### Illustrative Kotlin DSL rule example (not a Java program)

```kotlin
import org.gradle.api.artifacts.ComponentMetadataContext
import org.gradle.api.artifacts.ComponentMetadataRule

abstract class LegacyLog4jBridgeRule : ComponentMetadataRule {
    override fun execute(context: ComponentMetadataContext) {
        val id = context.details.id
        val legacy = id.group == "log4j" && id.name == "log4j"
        val bridge = id.group == "org.slf4j" &&
            id.name == "log4j-over-slf4j"

        if (legacy || bridge) {
            context.details.allVariants {
                withCapabilities {
                    addCapability(
                        "org.example.legacy",
                        "log4j-api-bridge",
                        id.version
                    )
                }
            }
        }
    }
}
```

Register the rule in a Java project's build script **after `plugins`**, with `imports` at the top:

```kotlin
dependencies {
    components {
        withModule<LegacyLog4jBridgeRule>("log4j:log4j")
        withModule<LegacyLog4jBridgeRule>("org.slf4j:log4j-over-slf4j")
    }
}
```

Here capability group/name `org.example.legacy:log4j-api-bridge` is just a name **chosen by this lesson**, not a built-in capability Gradle automatically applies to every version of those two libraries. The rule **adds no dependencies**; it merely attaches capability metadata to those modules **if they are actually requested** in the resolved graph.

If the graph pulls in both providers and they publish the same capability after metadata adjustment, Gradle detects a conflict. You can then use `capabilitiesResolution.withCapability("org.example.legacy:log4j-api-bridge") { ... }` to select the approved provider.

**Do not run legacy Log4j 1.x libraries in production just to practice this feature.** The example is a historical case about metadata and API compatibility; real projects must choose supported logging stacks and versions and remediate security vulnerabilities per project policy.

### Metadata rule design notes

- Narrow the scope using `withModule` for specific modules; avoid applying `components.all<Rule>()` globally unless needed.
- Use rules only when **metadata is missing or wrong**; prefer fixing upstream publishing metadata if you own the library.
- Rules modify **variant metadata**, affecting both selection and diagnostics—not just renaming a line.
- Ensure metadata rules **do not depend on arbitrary mutable state**, and use appropriate isolated/cacheable forms for your Gradle version in long-lived builds.
- Modifying metadata does not verify that two JARs actually share ABI or compatible behavior; the development team is responsible for the functional model.

Modern Gradle versions provide `@CacheableRule` for properly designed component metadata rules; for practice, first focus on rule correctness and avoiding side effects.

## 12. Attaching Capabilities to Your Own Project or Library

For a Java library producer, Gradle docs show the declaration pattern on **outgoing configurations**:

```kotlin
configurations {
    named("apiElements") {
        outgoing.capability("com.example:my-library:1.0")
        outgoing.capability("com.example:shared-service:1.0")
    }
    named("runtimeElements") {
        outgoing.capability("com.example:my-library:1.0")
        outgoing.capability("com.example:shared-service:1.0")
    }
}
```

This is a **Gradle Kotlin DSL snippet** for a Java library with the corresponding `group/name/version`; it is not a standalone file without plugins, sources, and project setup. `com.example:my-library:1.0` is the **default/own capability**; `com.example:shared-service:1.0` is the additional capability.

Attach capabilities to both `apiElements` and `runtimeElements` because those are the two variants Java consumers commonly pick. Attaching only to `runtimeElements` means conflicts are detected when resolving `runtimeClasspath` but not identically on `compileClasspath`—which may be right or wrong depending on your contract. For a backend **only relevant at runtime**, attaching capabilities to runtime variants can leave compile graphs unaffected; for full drop-in library replacements, usually consider both API and runtime variants.

**Another option:** use `java.registerFeature(...)` to register a feature variant with a distinct capability (similar to `java-test-fixtures`) when an independent API/feature is truly published. Not every feature should be forced into a separate module.

### Capabilities when publishing

Capabilities are richly represented in Gradle Module Metadata, whereas **Maven POM has no full equivalent mechanism**. Therefore, if consumers only read POM/Ivy metadata, they can **lose capability information** and lose the conflict protection provided by metadata-aware Gradle-to-Gradle resolution.

If a library supports multiple build tools, test publications in real consumer contexts. When needed, apply metadata rules on the Gradle consumer side to restore appropriate exclusivity.

## 13. Selection Rules: Global or Per-Configuration?

The example in section 8 applied only to `:app:runtimeClasspath`. You may also have **`testRuntimeClasspath`** containing different providers or custom configurations for integration tests.

A broader rule in the project:

```kotlin
configurations.configureEach {
    resolutionStrategy.capabilitiesResolution
        .withCapability("org.example.capdemo:formatter-backend") {
            // Select candidate per architectural policy.
            // Do not call select if no valid candidate is present.
        }
}
```

This is a **scope illustration**, not a runnable policy since it omits the selection logic. If applying across multiple configurations, **repeat the same verified selection criteria** and keep in mind that compile/test/runtime candidates can differ. If placing the rule in a shared convention plugin, write tests verifying it does not accidentally eliminate providers in other source sets.

Selection approaches:

1. **By approved project/module**: `select(candidate)` when that candidate is present in `candidates`.
2. **By capability version**: `selectHighestVersion()` when semver/versioning of the **capability itself** meaningfully compares providers.
3. **Do not auto-select**: leave the conflict error intact and require consumers to decide explicitly; often safest for multi-purpose libraries.

Only pass `select("group:artifact")` notations accepted by Gradle and matching **an actually present candidate**. Passing a string absent from the graph **will not add a new dependency**. To avoid confusion between external modules and project components, inspect `candidates` and call `select(candidate)` via the API as in the lab.

## 14. Capability Conflicts vs. `exclude` / Substitution

When two providers appear together, several options exist:

| Approach | What does it do? | When appropriate? | Limitations |
| --- | --- | --- | --- |
| **Capability conflict + select** | Expresses two modules as mutually exclusive and picks one candidate | Meaningful policy for alternative providers | Requires capability metadata and proper selection |
| **Exclude transitive dependency** | Drops a module along one dependency path | Dependency is genuinely unwanted or upstream metadata is wrong | Easily pulled back via another path; may drop a needed module |
| **Dependency substitution** | Replaces one module with another module/project | Relocating a module or swapping implementation globally | Changes dependency identity; does not model shared functionality |
| **Force version** | Forces a version of one module | Version issue on the **same module** | Does not resolve competition between differently named modules |
| **Declare only one provider** | Avoids conflict upfront | You control all dependencies with no other transitives | Fails to detect if another dependency later pulls in the second provider |

In the lab, the proper instructional approach is **declaring a shared capability and selecting one candidate**. In a real project, if only one provider is requested and no second transitive path exists, you may not need a resolution rule. Even then, capability metadata serves as a useful "guardrail" if dependencies change later.

**Do not use `exclude(group = ..., module = ...)` to hide an error you do not understand.** Exclusion is not a contract: if code calls classes from the excluded module, compilation may fail or runtime may throw `NoClassDefFoundError`. Provider selection must rest on true **interchangeability** of implementations.

## 15. Diagnosing When Gradle Reports a Conflict

Key commands:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency upper
./gradlew :upper:outgoingVariants --variant runtimeElements
./gradlew :bracket:outgoingVariants --variant runtimeElements
./gradlew :app:run --info
```

On Windows PowerShell, run `.\gradlew.bat` instead of `./gradlew`.

- `dependencies --configuration runtimeClasspath`: inspects the **resolved dependency graph** and modules marked `FAILED` due to conflict.
- `dependencyInsight`: if the graph resolves or the report has enough info, shows which path requested a module, plus variant and selection reasons. When a graph fails resolution due to conflict, some reports may be incomplete, so read the primary failure message too.
- `outgoingVariants`: direct way to check **capabilities published by a producer project**.
- `--info`: adds task/resolution details, though it does not fix errors.
- `--stacktrace`: useful when errors happen inside plugins/CI and you need to locate the exception origin.

**Do not run `./gradlew tasks --all` to diagnose capability conflicts:** that lists tasks rather than concrete classpaths; many configurations resolve only when a task requests files.

### 7-step workflow

1. **Reproduce** with the exact Gradle Wrapper, module, configuration, and CI/IDE command.
2. **Read the error**: distinguish capability conflict from version conflict, no matching variant, missing artifact, or runtime duplicate classes.
3. **Inspect the graph** with `dependencies --configuration ...` to see whether the two providers arrive directly or transitively.
4. **Inspect metadata** on producers (`outgoingVariants`) or external component metadata rules / published Gradle Module Metadata.
5. **Confirm exclusivity**: do the two artifacts really share an API/SPI or belong mutually exclusively? If not, fix capability modeling rather than forcing a choice.
6. **Pick the fix**: fix upstream metadata, drop redundant dependency, `withCapability { select(...) }`, or redesign feature usage.
7. **Test thoroughly**: compile, unit/integration tests, runtime startup, packaging, and classpaths across related configurations; do not conclude success just from resolution passing.

After resolving a conflict on `:app:runtimeClasspath`, test other paths needing the provider, such as `:app:testRuntimeClasspath`, to avoid discrepancies between tests and production. If the application has worker processes or separate CLIs, check the actual distribution too.

## 16. What Might the Error Message Say?

An error stating:

```text
Cannot select module A because it conflicts with capability
'org.example.capdemo:formatter-backend:1.0'
also provided by module B.
```

gives you three facts:

1. **Different providers** are competing for one capability.
2. Which capability group/name/version appears in metadata.
3. Gradle needs a decision: adjust the graph or **select a provider**.

This is a **paraphrase of diagnostic content**, not verbatim output across all Gradle versions. If the error says `No matching variant`, do not rush to add `selectHighestVersion`—the real issue may be mismatched attributes or Java versions, not a capability conflict.

A runtime error like:

```text
ServiceConfigurationError: Provider ... not found
```

typically means inspecting `META-INF/services` files, class names, and runtime artifacts. That differs from a capability conflict: Gradle may have picked the right provider, yet its JAR was packaged without the resource or class.

## 17. Common Configuration Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Two backends still coexist despite functional conflict | Missing shared capability metadata | Attach matching capability to variants or use a component metadata rule |
| Adding a capability breaks resolving the project's default variant | Forgot the default capability when declaring explicit capabilities | Re-declare the producer's GAV capability alongside the extra capability |
| `withCapability` written, yet conflict goes undetected | Providers do not actually publish that capability | Check `outgoingVariants`/metadata rules and the resolved graph |
| `selectHighestVersion` picks an unwanted backend | Capability version does not reflect preferred provider | Pick the approved module/candidate and record `because` |
| `select("A")` fails because A is not a candidate | Resolution only picks from actual candidates | Inspect candidates; add the needed dependency properly or handle conflict differently |
| `requireCapability` cannot find feature | Producer does not publish a capability with that group/name | Check feature variant metadata and exact capability name |
| App compiles, yet runtime still has two providers | Capability attached only to API variant, missing on runtime variant | Attach capability to variants used in the runtime graph |
| Tests use a different backend than production | Rule applied only to `runtimeClasspath`, not test runtime | Configure `testRuntimeClasspath`/test source sets deliberately |
| Runtime `ClassNotFoundException` after picking one provider | Selected provider is not a real drop-in replacement for the dropped module | Check SPI/ABI/actual runtime paths; fix modeling or dependency graph |
| Gradle misses capability metadata from Maven POM | POM does not fully express Gradle capabilities | Publish Gradle Module Metadata or add consumer component metadata rules |
| Conflicting `log4j` bridges despite Gradle PASS | Alternative functionality was never modeled | Identify incompatible JARs and add proper metadata instead of relying on classpath order |
| `force` fails to resolve two backends | Force only picks a version of the same module | Use capability selection/substitution where appropriate |
| Running `dependencies` does not show task execution order | Dependency graph differs from task graph | Use `--dry-run` for tasks and `dependencies` for libraries |
| App runs `:upper` yet source imports `BracketFormatter` | App depends on an implementation-specific type at compile time | Refactor to a shared SPI or keep needed dependencies rather than treating providers as arbitrarily interchangeable |

## 18. Capabilities Do Not Replace Runtime Tests and Security Checks

Gradle can pick a provider and the build can **still fail functionally**. A minimal verification strategy should cover:

- **Compile test**: client code does not depend on implementation-specific classes when backends may swap.
- **Service discovery test**: `ServiceLoader` finds the exact single intended implementation.
- **Behavior test**: both implementations satisfy the shared SPI contract including edge cases.
- **Runtime classpath test**: no duplicate classes or dangerous bridges remain.
- **Distribution test**: actual ZIP/TAR/JAR/launcher packages do not omit the selected provider.
- **Migration test**: swapping providers/versions produces compatible results with existing config and data.

**Gradle capabilities are not a security sandbox**: they do not isolate code, scan vulnerabilities, guarantee binary compatibility, or audit licenses. If the chosen provider has a security flaw, resolving the capability cleanly does not eliminate it.

When a library **is consumed by others** via Maven/Gradle, prefer publishing clean metadata with clear documentation on "mutually exclusive implementations," rather than silently forcing a choice on all consumers via an undocumented rule.

## 19. Self-Check Questions

**Q1.** `org.example:backend-a:1.0` and `org.other:backend-b:2.0` implement the same SPI. Does Gradle automatically detect they are mutually exclusive just because both names contain `backend`?

**Answer:** No. Gradle needs shared capability metadata or another resolution rule. Module names alone do not express functional semantics.

**Q2.** How does a capability conflict differ from a version conflict?

**Answer:** A version conflict involves multiple version requests for the same module. A capability conflict involves multiple providers/variants declaring the same capability, possibly across completely different groups and names.

**Q3.** Why might adding `outgoing.capability("org.example:formatter:1.0")` require re-declaring the default GAV capability?

**Answer:** Once explicit capabilities are defined on an outgoing configuration, the implicit capability is no longer automatically retained in the same way. To let consumers continue selecting the project by its default identity capability, re-declare it.

**Q4.** Is `requireCapability("org.example:library-extra")` used to freely resolve conflicts between two backends?

**Answer:** Not primarily. It requests a **variant/feature capability** on a specific dependency. When multiple candidates already share a capability and conflict, use capability resolution strategy to select a provider.

**Q5.** Should you use `selectHighestVersion()` by default to choose between two SLF4J providers released by different vendors?

**Answer:** No. Capability versions may not reflect functional priority, compatibility, or security policy; explicitly choose the approved provider.

**Q6.** In the lab, why can `:app` compile before resolving the runtime conflict?

**Answer:** App only imports `MessageFormatter` from `:spi`; the two providers are `runtimeOnly`, so they do not appear on the app's compileClasspath.

**Q7.** The conflict on `:app:runtimeClasspath` is resolved. Will `testRuntimeClasspath` automatically use the exact same provider?

**Answer:** No. Each resolvable configuration has its own graph and rules; inspect test runtime and apply consistent policies where needed.

**Q8.** An external POM lacks capability metadata. Which API lets you attach a capability to each variant when Gradle resolves it?

**Answer:** A component metadata rule using `context.details.allVariants { withCapabilities { addCapability(...) } }`, registered for the target modules via `components.withModule`.

**Q9.** Why can excluding all of backend B to silence a capability error be dangerous?

**Answer:** If B also provides other classes or behavior that A does not replace, runtime failures can occur. Confirm interchangeability and the real dependency graph before dropping a provider.

**Q10.** Which command shows what capabilities a Java project publishes on its runtime variant?

**Answer:** `./gradlew :project:outgoingVariants --variant runtimeElements`. To inspect which dependencies consumers actually resolved, run `dependencies --configuration runtimeClasspath` and `dependencyInsight`.

## 20. Practical Summary

**A capability is a contract stating "this component/variant provides functionality X."** Giving mutually exclusive providers the same capability lets Gradle proactively **reject an invalid classpath**. Configuration authors can then select the right provider per project policy.

When working with multi-module Java applications:

1. Design a shared **API/SPI** first, avoiding compile-time ties to implementation classes if backends may change.
2. Identify **which functionalities must have at most one provider** in each runtime graph.
3. Verify capabilities in Gradle Module Metadata; if missing, add them to outgoing variants or external metadata rules.
4. Run dependency reports to reproduce and verify conflicts rather than guessing from build files.
5. Resolve using an actually present candidate with a clear reason; avoid highest-version shortcuts for incomparable providers.
6. Test **runtime behavior** beyond successful resolution, reviewing test, runtime, and distribution classpaths too.

## Official Documentation

- [Gradle — Capabilities](https://docs.gradle.org/current/userguide/component_capabilities.html): mechanics, default capabilities, outgoing capabilities, external metadata, and selection.
- [Gradle — Dependency Constraints and Conflict Resolution](https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html): difference between version conflicts and capability conflicts.
- [Gradle — Modifying Dependency Metadata](https://docs.gradle.org/current/userguide/component_metadata_rules.html): component metadata rules, `allVariants`, `withCapabilities`, `addCapability`.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): attributes, API/runtime variants, `outgoingVariants`, dependency selection.
- [Gradle — Feature Variants](https://docs.gradle.org/current/userguide/how_to_create_feature_variants_of_a_library.html): `registerFeature`, `capability`, `requireCapability`.
- [Gradle — Using Resolution Rules](https://docs.gradle.org/current/userguide/resolution_rules.html): excludes/substitution and capability usage.
- [Gradle Kotlin DSL — CapabilitiesResolution](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts/-capabilities-resolution/index.html): `withCapability` and resolution scope.
- [Gradle Kotlin DSL — CapabilityResolutionDetails](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.artifacts/-capability-resolution-details/index.html): `candidates`, `select`, `because`, `selectHighestVersion`.
- [Java 17 — ServiceLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html): mechanism for loading SPI implementations on the classpath.

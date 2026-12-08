# Diagnosing No Matching Variant and Ambiguous Variants Errors in Gradle

## 1. The Problem to Solve

In Gradle, two dependencies with the **same module coordinates** are not necessarily consumed in the same way. A library can publish distinct **variants** for API compilation, runtime, JVM version, operating system, artifact format, or a custom feature. Gradle compares what the consumer requests with what the producer offers to select **one appropriate variant**.

Two primary matching errors occur:

1. **No matching variant** — no variant offered by the producer is compatible with the attributes and capabilities requested by the consumer.
2. **Ambiguous variants** — two or more variants remain compatible, yet Gradle lacks enough rules or attribute values to decide which one to pick.

Example error shapes (exact wording depends on Gradle Wrapper, plugins, and metadata):

```text
No matching variant of project :producer was found.
The consumer was configured to find ...
...
Variant '...': incompatible because ...
```

Or:

```text
Cannot choose between the following variants of project :producer:
  - eastElements
  - westElements
...
All of them match the consumer attributes ...
```

**Never "fix" errors by guessing JAR filenames, tweaking versions randomly, or disabling transitive dependencies.** Compare along the chain: **consumer requests → producer variants → compatibility → disambiguation → capability/artifact**.

After this lesson, you will be able to:

- Read `org.gradle.usage`, `org.gradle.category`, `org.gradle.jvm.version`, `org.gradle.libraryelements`, and custom attributes.
- Know the differences between **dependency declaration configurations**, **consumer resolvable configurations**, and **producer consumable configurations**.
- Use `outgoingVariants`, `resolvableConfigurations`, `dependencies`, and `dependencyInsight --all-variants` for their exact purposes.
- Reproduce and fix both opposing errors in a Gradle multi-project demo without external plugins.
- Distinguish **variant selection failure**, **capability conflict**, **version conflict**, **artifact download failure**, and **toolchain failure**.
- Choose the right place to fix: consumer attributes, producer variants/metadata, plugin compatibility, capability requirements, or resolution rules.

## 2. Foundational Concepts

### 2.1. Component and variant

A **Component** is a resolved unit, such as module `com.example:library:1.0` or project `:library`. A component can offer multiple variants. Each variant carries:

- **Attributes**: typed key/value pairs describing usage or artifact properties.
- **Capabilities**: one or more functions provided by the module, used to identify equivalent or conflicting providers.
- **Artifacts**: JAR files, classes directories, ZIPs, or other outputs.
- **Dependencies/constraints**: which can differ between API and runtime variants.

Names like `apiElements`, `runtimeElements`, and `eastElements` help reading/debugging, **not selection priority**. Gradle selects based on attributes, capabilities, and rules—it does not infer "a name containing runtime fits better."

### 2.2. Consumer vs. producer

| Role | Examples | Meaning |
| --- | --- | --- |
| Consumer resolvable configuration | `compileClasspath`, `runtimeClasspath`, custom `incomingPayload` | Holds **requested** attributes; resolution picks dependency variants |
| Producer consumable configuration | `apiElements`, `runtimeElements`, custom `eastElements` | Publishes attributes, capabilities, artifacts, dependencies |
| Dependency scope / bucket | `implementation`, `api`, `testImplementation` | Where dependencies are declared; **not directly resolved** |
| Artifact selection after graph selection | JAR file or classes directory | Picks the right artifact after the graph/component variant is selected |

Modern Gradle separates three roles: `canBeDeclared`, `canBeResolved`, and `canBeConsumed`. For custom configurations, pick **one clear role** rather than enabling all three. In the `java-library` example:

- `implementation` is the bucket for **declaring** dependencies.
- `compileClasspath` is the configuration **resolvable** for compilation.
- `apiElements` is a **consumable** variant of the library.

Therefore, **do not pass `implementation` as the configuration name to `dependencyInsight`** when the plugin marks it as a non-resolvable bucket; pick `compileClasspath`/`runtimeClasspath` or another appropriate resolvable configuration.

### 2.3. Typical JVM ecosystem attributes

| Attribute | Producer example | Consumer example | What to inspect |
| --- | --- | --- | --- |
| `org.gradle.usage` | `java-api`, `java-runtime` | Compile wants API; runtime wants runtime | Trying to use a runtime artifact as API or vice versa? |
| `org.gradle.category` | `library`, `platform`, `verification` | Library or platform requested | Misusing `platform(...)`/BOM? |
| `org.gradle.jvm.version` | `8`, `11`, `17`, `21` | Consumer requires running on a specific JDK/JVM version | Producer requires newer Java than consumer allows? |
| `org.gradle.libraryelements` | `jar`, `classes` | Suitable format/file for compilation | Are plugin/artifact types compatible? |
| `org.gradle.dependency.bundling` | `external`, `embedded` | How dependencies are packaged | Mismatch when consumer expects a bundling style? |
| `org.gradle.jvm.environment` | `standard-jvm`, `android` | JVM environment | Do not assume values are always incompatible; Gradle has rules |
| Custom `com.example.flavor` | `east`, `west` | `east`, `west`, or unspecified | Missing distinguishing value or nonexistent value? |

Do not assume **every differing attribute** is incompatible: Gradle applies **compatibility rules**. For example, on JVM version, a library targeting Java 11 is normally usable by a Java 17 consumer; the reverse (library requires 21, consumer only allows 17) is usually incompatible. When multiple compatible JVM targets exist, JVM ecosystem rules usually prefer the **highest compatible** version.

## 3. In What Order Does Gradle Select a Variant?

Conceptually:

```text
Consumer resolvable configuration
  attributes, required capabilities
                |
                v
Producer component with consumable variants
                |
                v
Filter variants by compatibility rules
       |                         |
       | 0 candidates            | >=1 candidates
       v                         v
NO MATCHING VARIANT     Rank match strength and
                        run disambiguation rules
                                   |
                         +---------+---------+
                         |                   |
                       1 left              >1 left
                         |                   |
                         v                   v
                  SELECTED VARIANT    AMBIGUOUS VARIANTS
                         |
                         v
             Resolve variant artifacts/dependencies
```

Gradle's actual algorithm has more steps than this diagram: checking which attributes the consumer specifies, handling extra producer-only attributes, precedence, and ecosystem/plugin-defined disambiguation rules. It does not simply count differing fields or pick the shortest name or highest version.

**Keywords for reading errors:**

- `incompatible`: a variant was eliminated due to an incompatible requirement.
- `compatible` / `matches`: variant is usable, though not necessarily selected if other candidates remain.
- `disambiguation`: rule selecting one among multiple compatible variants.
- `capability`: provided ability; used to request features or detect conflicts between modules.
- `attribute`: typed key/value; **matching type matters too**, not just the displayed string.

## 4. CLI Diagnostics: Inspect Both Sides Before Editing

Suppose a build has `:consumer` and `:producer`. The commands below use the Gradle Wrapper; use full paths so you do not target the wrong project.

```bash
# Actual Gradle version and JVM of the build
./gradlew --version

# Which variants, capabilities, and artifacts does the producer offer?
./gradlew :producer:outgoingVariants
./gradlew :producer:outgoingVariants --all
./gradlew :producer:outgoingVariants --variant apiElements

# Which attributes does the consumer request on a resolvable configuration?
./gradlew :consumer:resolvableConfigurations
./gradlew :consumer:resolvableConfigurations --configuration compileClasspath

# Dependency graph of a resolvable configuration:
./gradlew :consumer:dependencies --configuration compileClasspath

# For a specific module dependency:
./gradlew :consumer:dependencyInsight --dependency producer \
  --configuration compileClasspath --all-variants
```

`--variant apiElements` above is **valid only when the producer actually has a variant named `apiElements`** (e.g., applying `java-library`). In the custom demo in section 7, the right names are `eastElements` or `westElements`; use `--variant eastElements` instead. `compileClasspath` is valid only when the consumer has a JVM plugin creating that configuration; the custom demo in section 7 uses `incomingPayload`.

On Windows PowerShell, replace `./gradlew` with `.\gradlew.bat`. Do not paste Bash `\` line continuations into PowerShell; write each command on a single line when testing on Windows.

### 4.1. `outgoingVariants` inspects the producer side

This report shows:

- Consumable **primary variants**, such as `apiElements` and `runtimeElements`.
- **Attributes** published by each variant.
- Default or additional **capabilities**.
- **Artifacts** carried by the variant.
- **Secondary variants** usable for artifact selection, such as a classes directory.

Use `--all` to reveal legacy or attributeless configurations. Attributeless entries appear with a special marker and are usually not selected by variant-aware selection. If a producer has **multiple consumable configurations with identical attributes and capabilities**, modern Gradle may report an invalid variant model right on the producer; this **differs** from the consumer having two variants with distinct attributes lacking disambiguation criteria.

### 4.2. `resolvableConfigurations` inspects the consumer side

This report shows:

- Which configurations actually have `canBeResolved`.
- Attributes requested by the consumer.
- Configurations it `extendsFrom`.
- Compatibility/disambiguation rule info where provided by Gradle.

`--configuration <name>` narrows down to the exact failing configuration. Do not confuse `compileClasspath` with `runtimeClasspath`: they usually have different `org.gradle.usage`, so the same module can pick different variants or pass on one and fail on the other.

### 4.3. Limitations of `dependencyInsight --all-variants`

`dependencyInsight` shows **which dependency path requested a module**, the selected version, and variant selection details. `--all-variants` asks to show all considered variants, yet per Gradle API behavior it works only if the configuration **was not already resolved before the task ran**. In builds with plugins performing eager resolution, the report may lack complete data.

If dependency resolution **fails before the report finishes**, do not assume no error exists just because `dependencyInsight` prints partial output. Return to **the producer/consumer reports + original error message**, and add `--info`/`--stacktrace` if needed.

### 4.4. Do not modify data before identifying the error category

| Symptom | First thing to check |
| --- | --- |
| `No matching variant` | Which consumer attribute eliminated all producer variants? Does the producer offer a compatible variant? |
| `Cannot choose between variants` | Which attribute differentiates the remaining variants? Is the consumer missing a disambiguating value? |
| `No variants exist` | Has the producer created a **consumable** configuration with valid attributes? |
| `Conflict found for capability` | Are two modules/variants in the graph supplying the exact same capability? |
| `Could not find group:name:version` | Repository, module coordinates, metadata, or access permissions; likely not variant matching |
| `Could not download artifact` | Artifact/network/credentials/checksum after selection; not variant ambiguity |
| `No matching toolchains found` | JDK/toolchain provisioning; distinguish from JVM variant incompatibility |

## 5. Error: **No Matching Variant** — Reading the Incompatibility

A common JVM example:

```text
Consumer requests:
  org.gradle.usage       = java-runtime
  org.gradle.jvm.version = 17

Producer publishes:
  runtimeElements:
    org.gradle.usage       = java-runtime
    org.gradle.jvm.version = 21
```

The consumer is constrained to binaries compatible with Java 17, while the producer runtime requires Java 21. Under standard JVM compatibility rules, a Java 21-targeted variant is **incompatible** with a Java 17 consumer. Result: `No matching variant` if no other suitable variant exists.

**Distinguish:** the JVM running the Gradle daemon, the **Java toolchain** used to compile/test, and `org.gradle.jvm.version` **in variant metadata** can all be different numbers. Never "fix" this by changing `JAVA_HOME` randomly. Instead verify:

1. `./gradlew --version`: JVM running Gradle.
2. `./gradlew javaToolchains` if the project/plugin provides it: detected JDKs.
3. Producer's `outgoingVariants`: the JVM version it actually publishes.
4. Consumer's `resolvableConfigurations`: the version the consumer requests.
5. Which version sources, bytecode, and runtime require under product policy.

**Valid fixes** are building/publishing a Java 17-compatible variant, or upgrading the application's runtime/toolchain requirement to Java 21 **if** the app and infrastructure allow it. Never fake the consumer attribute to 21 just to pass resolution when production actually runs on Java 17.

### 5.1. Mismatched `usage`, `category`, and format

Other examples:

- Consumer requests `java-api` to compile, yet producer only publishes a specialized `verification` artifact.
- Consumer requests `category=platform` via `platform("g:n:v")`, while producer only has `category=library`.
- Consumer needs a specialized artifact/library format that the producer does not provide.
- Consumer specifies custom attribute `com.example.flavor=north` while producer only offers `east`/`west` with no compatibility rule.

Not every difference is guaranteed to fail: ecosystems have rules, and producers can offer multiple variants with accepted values. Read **each variant's incompatibility explanation** instead of guessing from names.

### 5.2. When the producer lacks a proper consumable variant

A Gradle project might only define configurations to **resolve inputs** without publishing outputs carrying attributes/capabilities. Consumer `project(":producer")` does not automatically turn arbitrary `files(...)` or task outputs into an outgoing variant. For custom artifacts, the producer needs a clear **consumable configuration** with attributes, capabilities, and artifact outputs. For Java code, prefer `java-library`/`java` to create standard `apiElements` and `runtimeElements`.

A `No variants exist` line usually points you toward **producer publishing/configuration roles**, not "the module failed to download from Maven Central."

## 6. Error: **Ambiguous Variants** — Missing Distinguishing Information

Suppose a producer offers two variants:

| Variant | `com.example.kind` | `com.example.flavor` |
| --- | --- | --- |
| `eastElements` | `payload` | `east` |
| `westElements` | `payload` | `west` |

The consumer only requests:

```text
com.example.kind = payload
```

Both variants satisfy `kind=payload`. The consumer has not stated whether it wants `flavor=east` or `west`, and for this custom String attribute **no default rule picks one flavor over the other**. Without a tie-breaker, selection fails with **ambiguity**.

Why doesn't the name `eastElements` decide? Because variant names are only for log display; the engine compares attributes, capabilities, and rules. Never rely on declaration order in the producer or alphabetical naming.

**Usually the best fix:** specify the missing attribute on the consumer if its requirement is clear (e.g., `com.example.flavor=east`), or design the producer to publish only meaningful variants with complete attributes. If multiple consumers share a sensible default, you can register an **`AttributeDisambiguationRule`** for the custom attribute—designed and tested inside a convention/binary plugin rather than scattered ad-hoc workarounds.

## 7. Multi-Project Demo: Reproduce Both Errors, Then Fix Them

This demo uses **modern Gradle Kotlin DSL**, only the **core Gradle plugin**, and a plain text file. It needs no Java sources, Maven Central, or network access to resolve external dependencies. A Gradle Wrapper should be ready; if starting from scratch, use an installed Gradle temporarily to generate the Wrapper, keeping the four standard Wrapper files.

Structure:

```text
variant-diagnostics-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── producer/
│   ├── build.gradle.kts
│   └── payload.txt
├── consumer/
│   └── build.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

`settings.gradle.kts`:

```kotlin
rootProject.name = "variant-diagnostics-lab"
include("producer", "consumer")
```

Root `build.gradle.kts`:

```kotlin
plugins {
    base
}
```

`producer/payload.txt`:

```text
example payload
```

### 7.1. Producer publishes two consumable variants with different flavors

Complete `producer/build.gradle.kts`:

```kotlin
import org.gradle.api.attributes.Attribute

plugins {
    base
}

group = "com.example"
version = "1.0"

val kind = Attribute.of("com.example.kind", String::class.java)
val flavor = Attribute.of("com.example.flavor", String::class.java)

listOf("east", "west").forEach { selectedFlavor ->
    configurations.create("${selectedFlavor}Elements") {
        isCanBeDeclared = false
        isCanBeResolved = false
        isCanBeConsumed = true

        attributes {
            attribute(kind, "payload")
            attribute(flavor, selectedFlavor)
        }

        outgoing.artifact(layout.projectDirectory.file("payload.txt"))
    }
}
```

Explanation:

- `eastElements` and `westElements` are **two primary consumable variants**, not secondary artifact variants.
- Both have `kind=payload`, while `flavor` differs so they have two distinct attribute sets.
- Both expose **the same `payload.txt` file** so the demo focuses purely on **variant selection** without building artifacts from source.
- Gradle assigns the project's default capability (identified by group, name, and version) when no custom capability is declared.
- `isCanBeDeclared=false` / `isCanBeResolved=false` / `isCanBeConsumed=true` express the exact role. Use a modern Gradle Wrapper supporting `canBeDeclared` and the matching Kotlin DSL; do not paste verbatim into very old Gradle builds lacking this API.

Inspect the producer:

```bash
./gradlew :producer:outgoingVariants
./gradlew :producer:outgoingVariants --variant eastElements
```

In the report, look for **two variants `eastElements` and `westElements`**, both with `com.example.kind=payload` and `com.example.flavor=east/west`. Exact capability lines and paths printed by Gradle can vary by version; **do not treat this report as fixed verbatim stdout**.

### 7.2. Consumer requests only kind — ambiguous error

Complete `consumer/build.gradle.kts` (initial state):

```kotlin
import org.gradle.api.attributes.Attribute
import org.gradle.api.tasks.Copy

plugins {
    base
}

val kind = Attribute.of("com.example.kind", String::class.java)

val incomingPayload = configurations.create("incomingPayload") {
    isCanBeDeclared = false
    isCanBeResolved = true
    isCanBeConsumed = false

    attributes {
        attribute(kind, "payload")
    }
}

dependencies {
    add(incomingPayload.name, project(":producer"))
}

tasks.register<Copy>("resolvePayload") {
    from(incomingPayload)
    into(layout.buildDirectory.dir("selected"))
}
```

Because `incomingPayload` only requests `kind=payload`, Gradle has no reason to choose `eastElements` over `westElements`. Run from root:

```bash
./gradlew :consumer:resolvableConfigurations --configuration incomingPayload
./gradlew :producer:outgoingVariants
./gradlew :consumer:resolvePayload
```

The first two report commands inspect both sides. `resolvePayload` attempts to resolve the project dependency to copy the file, so **expect `BUILD FAILED` due to ambiguous variants**. The message will explain it cannot choose between `eastElements` and `westElements`. **Do not expect verbatim wording across all Gradle versions**, as formatting evolves.

Comparison point:

```text
Consumer:
  com.example.kind = payload
Producer candidates:
  eastElements: kind=payload, flavor=east
  westElements: kind=payload, flavor=west
Result: two candidates remain -> ambiguity
```

### 7.3. Fix ambiguity using a consumer attribute

In the **same `consumer/build.gradle.kts` file**, add an attribute definition below `kind`:

```kotlin
val flavor = Attribute.of("com.example.flavor", String::class.java)
```

And replace the `attributes` block inside `incomingPayload` with:

```kotlin
attributes {
    attribute(kind, "payload")
    attribute(flavor, "east")
}
```

These are **edit snippets**; do not paste a second `incomingPayload` into the build script. Now:

- `eastElements` matches `kind=payload` and `flavor=east`.
- `westElements` is incompatible with `flavor=east` by default for a custom String attribute without a compatibility rule.
- Only `eastElements` remains, so Gradle selects `payload.txt`.

Re-run:

```bash
./gradlew :consumer:resolvePayload
```

When the build succeeds, the file is copied to:

```text
consumer/build/selected/payload.txt
```

Contents (from `payload.txt`, not Gradle stdout):

```text
example payload
```

Verify on Linux/macOS:

```bash
cat consumer/build/selected/payload.txt
```

PowerShell:

```powershell
Get-Content consumer\build\selected\payload.txt
```

This example uses **a single output file**; in production, serving an identical file for both variants provides no way to distinguish flavors by content. When distributing real binaries, each variant needs artifacts and dependencies matching the functionality its attributes advertise.

### 7.4. Intentionally trigger a no matching error with `flavor=north`

Change only the consumer attribute from `east` to `north`:

```kotlin
attributes {
    attribute(kind, "payload")
    attribute(flavor, "north")
}
```

The producer only has `east` and `west`, not `north`. Run:

```bash
./gradlew :consumer:resolvePayload
```

Expected result: build **FAILS with a no matching variant message**. The report explains how every candidate differs on `com.example.flavor`. This is not a Maven repository error or a missing file: `producer/payload.txt` still exists, yet **no variant is permitted to supply it for the current request**.

Two valid fixes:

1. If the consumer **truly wants east or west**, replace `north` with a value supported by the publisher.
2. If **`north` is needed as a new product**, the producer must publish a `northElements` variant with the right artifacts and dependencies before the consumer requests it.

Do not add a rule saying "north is compatible with every flavor" when payloads differ functionally; doing so makes the build pass while silently delivering the wrong artifact.

### 7.5. Windows and limits of the demo

On Windows, replace `./gradlew` with `.\gradlew.bat`:

```powershell
.\gradlew.bat :producer:outgoingVariants
.\gradlew.bat :consumer:resolvableConfigurations --configuration incomingPayload
.\gradlew.bat :consumer:resolvePayload
```

Do not use Bash line continuations in PowerShell. The demo illustrates only **attribute/candidate selection**; it does not run a Java compiler or fetch third-party dependencies. Configuration role APIs follow modern Gradle documentation; if a project uses an older Wrapper, check API versions and upgrade per policy rather than dropping flags arbitrarily. Do not run demos inside a production workspace.

## 8. Analyzing the Demo's States in One Table

| What does the producer offer? | What does the consumer demand? | Compatible candidates remaining | Result |
| --- | --- | --- | --- |
| east/west, both kind=payload | kind=payload; no flavor requested | east + west | **Ambiguous**, missing criterion |
| east/west | kind=payload, flavor=east | east | **Selects eastElements** |
| east/west | kind=payload, flavor=west | west | **Selects westElements** |
| east/west | kind=payload, flavor=north | None | **No matching variant** |
| No consumable variant with right role/attributes | kind=payload | No valid outgoing variant | **No variants exist** or corresponding failure |
| Two consumable variants with **identical attributes/capabilities** | kind=payload | Invalid producer model | May **fail outgoing variant model validation**, distinct from normal ambiguity |

Lesson learned: having many variants **does not itself cause errors**. Gradle selects cleanly when attributes or disambiguation rules are clear. A module having both `apiElements` and `runtimeElements` is completely normal when consumer and ecosystem distinguish `org.gradle.usage`.

## 9. JVM Scenario: Java 21 Producer, Java 17 Consumer

This is an **analytical scenario** for practicing reading Gradle errors, not a required extension of the section 7 demo.

```text
Consumer compileClasspath/runtimeClasspath:
  org.gradle.jvm.version = 17
Producer runtimeElements:
  org.gradle.jvm.version = 21
```

If the consumer must run on Java 17, a library requiring JVM 21 is incompatible. Valid paths forward:

- **Producer:** if the code is genuinely Java 17-compatible, configure the Java toolchain/release target and republish accurate artifacts and metadata; verify with real tests/runtime rather than changing only a metadata attribute.
- **Consumer:** if business/runtime permits, upgrade the Java target to 21, update CI/server environments and Gradle/Java/plugin compatibility, and verify.
- **Dependency choice:** locate a library version or variant supported by the publisher for Java 17; inspect `dependencyInsight` to see which version is actually selected.
- **Do not fake it:** never set `org.gradle.jvm.version=21` on the consumer while still deploying to Java 17, or edit `.module` files to claim Java 21 bytecode is 17. That only makes Gradle select an unrunnable artifact.

A similar error can happen with **Gradle plugins**: a published plugin variant requests a newer Gradle Plugin API version than the build's Gradle Wrapper. That error differs from a Java toolchain mismatch. Check `./gradlew --version`, the Gradle plugin compatibility matrix, and any `org.gradle.plugin.api-version` message; pick a plugin version supporting the Wrapper or upgrade the Wrapper per process.

## 10. When to Fix on the Consumer vs. Producer

| Observation | Preferred place to fix | Example |
| --- | --- | --- |
| Consumer lacks a custom flavor to pick among multiple variants | Consumer resolvable configuration/dependency attributes | Request `flavor=east` |
| Consumer requests a feature/JVM/usage unsupported by producer | Consumer requirement **or** producer publication per real contract | Pick a supported variant or publish a new variant |
| Producer only created `canBeResolved`, forgot `canBeConsumed` | Producer build logic | Create consumable configuration with proper role |
| Producer publishes two variants with identical attributes/capabilities | Producer | Differentiate with meaningful attributes or drop duplicate variant |
| Producer publishes without Gradle Module Metadata for variants | Publisher or verified metadata rule | Fix `maven-publish`/`java-library`; add rule for legacy modules |
| Consumer requests wrong `category=platform`/`library` | Consumer dependency notation | Use `platform(...)` when module is actually a BOM/platform |
| Multiple compatible variants share a consistent business default | Attribute schema / convention plugin | Tested `AttributeDisambiguationRule` |
| Two modules in the graph both provide one capability | Consumer graph/policy | Select the right implementation or capability resolution rule |
| Plugin refuses to run on current Gradle Wrapper | Build tools / versioning | Upgrade Wrapper or choose a compatible plugin version |

Do not edit both sides at once before knowing the root cause: you will lose track of which change actually solved the problem.

## 11. Compatibility Rules and Disambiguation Rules: Do Not Overuse

### 11.1. What does compatibility mean?

`AttributeCompatibilityRule<T>` decides whether a producer value is acceptable for a consumer's requested value. It is **not responsible for choosing** between two candidates that are both already compatible.

Business **modeling example only**: consumer `flavor=stable` might accept producer `stable` and `lts`. If you declare a compatibility rule allowing both, you will also need a way to choose **one of them** when both exist.

### 11.2. What does disambiguation mean?

`AttributeDisambiguationRule<T>` expresses preference when multiple compatible candidate values remain. For example, if an organization always prefers `lts` for consumers without a flavor preference, a rule can provide that default selection. However:

- The rule must apply to an **attribute registered in the attributes schema** of the right resolution context.
- The rule must reflect a clear business policy and be tested not to break other consumers' needs.
- A disambiguation rule cannot make an **incompatible** variant suddenly compatible without a compatibility rule.
- Never alter standard JVM compatibility rules just to pick a JAR in a currently failing build.
- When both producer and consumer are under your control, requesting explicit attributes is usually easier to read and audit than global custom rules.

### 11.3. Custom attributes can be forgotten or declared with the wrong type

An attribute key has both a name and a type, for example:

```kotlin
val flavor = Attribute.of("com.example.flavor", String::class.java)
```

If one plugin declares it as `String` while another plugin declares the same name with type `Named`, you hit a schema/attribute type error rather than a simple "no matching variant." Centralize attribute definitions in a shared convention/binary plugin instead of writing ad-hoc copies of the same key. For `Named` attributes, create values with `ObjectFactory.named(...)` per the API rather than passing raw strings everywhere.

## 12. Capabilities: When Errors Look Like Variant Mismatch Yet Have a Different Root Cause

**Capabilities** describe functionality provided by a component or variant. Two modules with different GAVs can supply the **same capability**, such as two logging implementations. Gradle fails with a **capability conflict** if the graph includes both implementations for the same role.

This is **not the same error** as "two compatible variants of the same producer that Gradle cannot pick between."

| Case | Meaning | Right action |
| --- | --- | --- |
| Two variants of the same module, both matching attributes | Ambiguous variant selection | Add requested attribute, disambiguation rule, or fix publication |
| Consumer calls `requireCapability(...)`, yet variant does not supply it | Unsatisfied capability requirement | Request the right capability or have publisher expose the feature |
| Two modules in the graph share a capability | Capability conflict | Pick one implementation or use capability resolution by policy |
| Two consumable variants have identical attributes and capabilities | Invalid non-distinct producer model | Fix attributes/capabilities or remove redundant variant |

For genuine capability conflicts, Gradle provides `capabilitiesResolution.withCapability(...)` and `select(...)`/`selectHighestVersion()`. Yet **never use `selectHighestVersion()` unconditionally**: with logging frameworks, the highest version is not guaranteed to be the right implementation. Decisions must align with application/consumer needs, runtime testing, and avoiding multiple bindings on the same classpath.

If a feature is published under a separate capability, consumers can write `requireCapability("group:feature")` on the dependency via the Gradle API. However, **capabilities do not replace attributes** describing JVM target, usage, or artifact format. A variant with the right capability can still be rejected for incompatible attributes.

## 13. Gradle Module Metadata and Limitations of Maven POM / Ivy

Variants with rich attributes and capabilities are represented best in **Gradle Module Metadata**. Maven POMs mainly express Maven scopes and dependencies; Gradle can **derive variants** from Maven metadata, yet cannot assume a POM holds custom attributes like `com.example.flavor` or every published feature variant.

Therefore, if `project(":producer")` works locally while an external consumer fetching GAV coordinates from a Maven repository fails to pick a variant:

1. Inspect how the producer published `.module`/POM.
2. Verify the repository serves the metadata and the Gradle consumer reads it.
3. Ensure versions and artifacts were published together with no stale legacy files.
4. If a legacy module cannot be rebuilt, consider justified **component metadata rules**; remember these rules live on the consumer side and do not fix upstream metadata at the publisher.
5. Do not force `@jar` or file dependencies to "bypass variant errors" without accounting for transitive dependencies—artifact-only notation drops metadata and causes wrong runtime behavior.

**Caution:** an error reporting a missing file is not an attribute mismatch. If the variant matched and the artifact URL returned 404, that is **artifact retrieval**; inspect repositories, checksums, credentials, and publications rather than tweaking attributes.

## 14. Common Mistakes in Custom Configurations

### 14.1. Consumer has no attributes

A custom `resolvable` configuration with empty attributes can lead to undirected selection or fail to participate in variant-aware resolution as expected. Declare **at least one meaningful attribute** stating what artifact type is needed; Gradle best practices recommend attributes on both consumable and resolvable configurations.

Do not work around this by calling `configurations.getByName("...").files` during configuration to "see if files are there"; eager resolution causes configuration ordering bugs and obscures diagnostics.

### 14.2. Producer declares the wrong role

A configuration marked `canBeResolved=true` with `canBeConsumed=false` only resolves inputs for the producer; it is not a consumable variant for other projects. For custom publishing, enable `canBeConsumed`, disable unneeded roles, and declare attributes/artifacts. If the producer builds outputs that the consumer cannot see, run `outgoingVariants` **on the producer** instead of visually browsing build folders.

### 14.3. Producer has two consumable configs with identical attributes and capabilities

Modern Gradle requires distinct variants. Two configurations with **identical attributes + capabilities** fail model validation before consumer selection even starts. Add **genuinely meaningful attributes** instead of inventing a dummy `com.example.random` key to dodge validation—or merge the publication if both artifacts really belong to one variant.

### 14.4. Wrong configuration name or running reports on the wrong project

`./gradlew :producer:outgoingVariants` and `./gradlew :consumer:resolvableConfigurations` serve different ends. Running `outgoingVariants` at root when variants live in subprojects shows nothing from the producer. Passing `--configuration implementation` on a Java project fails because `implementation` is not resolvable by default. Use `./gradlew projects` and `./gradlew :consumer:tasks --all` to confirm project and task paths.

### 14.5. Changing only version trades one error for another

`force("group:module:version")` or dependency constraints control **version selection**. They do not create variants with the right `org.gradle.usage` or `org.gradle.jvm.version`. Change versions only if another release actually provides the needed variant; inspect reports explaining the selected version and check that release's metadata.

### 14.6. Arbitrarily disabling transitivity or using file dependencies

`transitive=false`, `files("library.jar")`, and `@jar` can hide metadata, variants, and dependencies from Gradle, yet "getting past resolution" does not prove the classpath is valid. Especially with features, capabilities, and Java runtime, it can turn a selection error into a runtime `ClassNotFoundException`. Never treat these as default fixes.

## 15. Investigation Workflow in a Real Build

**Step 1 — Preserve the first error message.** Re-run with the exact Gradle Wrapper and configuration. Save the lines showing **consumer was configured to find**, each **incompatible because** variant, or **cannot choose between**. Do not keep only the final two `BUILD FAILED` lines.

**Step 2 — Identify the consumer configuration.** Is it `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, a custom resolvable config, or a Gradle plugin's classpath? Picking the wrong configuration reads the wrong attributes.

**Step 3 — Identify the producer.** Is it `project(":lib")`, an external GAV module, or a Gradle plugin? For project dependencies, run `:lib:outgoingVariants`; for external modules, inspect `dependencyInsight` and repository metadata.

**Step 4 — Build a comparison table.** Record every attribute requested by the consumer, every producer candidate, and the reason each was rejected. Do not confuse compatibility of one attribute with overall compatibility.

**Step 5 — Classify:**

- No compatible variant ⇒ fix **attribute/capability mismatch** or producer publication.
- Multiple variants remain ⇒ add **disambiguation** via appropriate attributes or rules.
- No outgoing variants ⇒ check **producer `canBeConsumed`/attributes**.
- Capability conflict between two modules ⇒ pick an implementation per policy.
- Artifact download failure ⇒ fix repository/artifact metadata.
- Toolchain failure ⇒ fix Java toolchain provisioning/version, not just attributes.

**Step 6 — Choose a minimal, explainable fix.** For instance, fix `com.example.flavor` on the consumer rather than altering attributes across all configurations or enabling an overly broad compatibility rule for every library.

**Step 7 — Verify at two levels.** Re-run the failing resolution/task, then run actual compile, tests, and runtime. With Java 17 consumers, do not stop at `BUILD SUCCESSFUL` if runtime classes were actually published for Java 21.

**Step 8 — Verify publishing/CI.** If the producer publishes externally, use a separate consumer build to test GAVs, metadata, and variants fetched from the Maven repository instead of relying solely on local project dependencies. Record the Gradle Wrapper version, Java/toolchain, plugin versions, and resolved graph.

## 16. Quick Troubleshooting Table

| Symptom | Possible cause | How to verify/fix |
| --- | --- | --- |
| `No matching variant ... Java 17` | Producer only publishes Java 21 bytecode/JVM target | Check `org.gradle.jvm.version`; publish Java 17 compatible or upgrade runtime safely |
| `Cannot choose between east/west` | Consumer omits `flavor` | Add clear attribute or policy-backed rule |
| `No variants exist` | Producer lacks a valid consumable configuration | Check `canBeConsumed`, attributes, and outgoing artifacts |
| `Variant ... incompatible usage` | `java-api` vs `java-runtime` or wrong custom usage | Inspect consumer compile/runtime purpose and producer usage |
| `Variant ... incompatible category` | `library` vs `platform`/`verification` | Use right dependency notation / plugin publication |
| Multiple variants share identical attributes | Publisher model fails to distinguish variants | Fix attributes/capabilities or merge variants |
| `No matching capability` | Consumer requests a feature the producer does not provide | Check capabilities and published metadata |
| `Capability conflict` between modules | Two providers supply the same functionality | Pick the right implementation; avoid duplicate classpath entries |
| Gradle plugin incompatibility | Plugin requests newer Gradle API version than Wrapper | Check `org.gradle.plugin.api-version` and compatibility matrix |
| `No matching toolchains found` | Required JDK for task is not installed/provisioned | Fix toolchain resolver / Java setup; do not confuse with variant error |
| Variant matches, then download returns 404 | Artifact missing from repository | Fix publishing/repository, not attributes |
| Project dependency passes, Maven GAV fails | Missing/different `.module`/POM metadata published | Inspect publication and test with an independent consumer |
| `dependencyInsight --all-variants` lacks data | Configuration resolved eagerly or resolution failed | Use producer/consumer reports; check plugins for eager resolution |
| Runtime errors after `@jar` | Stripped module metadata and transitives | Return to normal module dependency and publish variants properly |
| CI fails while local passes | Different Wrapper/plugin/JDK/repo metadata or init scripts | Pin Wrapper and verify on a clean runner |
| `outgoingVariants` shows no variant | Wrong project, missing consumable config, or missing attributes | Run on the right path; check roles and producer model |
| `resolvableConfigurations` lacks `implementation` | `implementation` is a declaration bucket, not resolvable | Inspect `compileClasspath`/`runtimeClasspath` |
| Added rule selects the wrong variant | Compatibility/disambiguation rule too broad | Scope to specific attribute; test across multiple consumers |

## 17. Acceptance Checklist

- [ ] Identified the **resolving configuration** and the **selected producer component**.
- [ ] Captured logs of **consumer requested attributes** and **producer offered variants/capabilities**.
- [ ] Distinguished **no match** from **ambiguity** instead of treating both as "missing JAR."
- [ ] Did not rely on variant **name** or declaration order for selection.
- [ ] Ran `outgoingVariants` on the right producer project and `resolvableConfigurations` on the right consumer.
- [ ] Tried `dependencyInsight --all-variants` where appropriate, understanding early-resolution limits.
- [ ] Custom configurations have explicit `canBeDeclared/canBeResolved/canBeConsumed` roles and clear attributes.
- [ ] When fixing Java compatibility, actual bytecode and runtime/CI targets align.
- [ ] When adjusting `category`/`usage`/`libraryelements`, plugin semantics remain intact.
- [ ] Capability conflicts (across modules) are not confused with ambiguous variants of one component.
- [ ] When fixing a publisher, metadata/artifacts/variants are republished and tested via an external consumer.
- [ ] Did not use `@jar`, `files(...)`, or `transitive=false` to hide variant selection bugs.
- [ ] Re-ran actual tasks, compile/test/runtime, and clean CI rather than stopping once reports look tidy.

## 18. Key Takeaways

- **No matching variant**: find **which attribute/requirement eliminated all candidates**, or check whether the producer actually published a suitable variant.
- **Ambiguous variants**: add **distinguishing information or rules**; never rely on names or declaration order.
- **`outgoingVariants` inspects the producer**, **`resolvableConfigurations` inspects the consumer**, and **`dependencyInsight --all-variants` explains dependency/variant selection**.
- **JVM/usage/category/libraryelements** follow ecosystem rules; custom attributes must be modeled consistently.
- **Capability conflicts** typically involve multiple providers sharing functionality, unlike two matching variants of a single producer.
- **Both producer and consumer share responsibility**: producers publish accurate variants/metadata; consumers request accurate usage/targets and capabilities.
- Never alter attributes solely to make a build pass if the selected artifact cannot actually execute in the target environment.

## Official Documentation

- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): compatibility, disambiguation, and two-sided reports.
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): JVM attributes and declaring custom attributes/rules.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencyInsight` and `--all-variants`.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): configuration roles, mandatory attributes, and anti-patterns.
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): `canBeDeclared`, `canBeResolved`, `canBeConsumed`.
- [Gradle — Capabilities](https://docs.gradle.org/current/userguide/component_capabilities.html): shared capability conflicts and solutions.
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, Ivy, and Gradle Module Metadata.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java runtime/toolchain configuration.

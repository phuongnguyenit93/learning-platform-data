# Attributes, Schema, and Producer–Consumer Matching Rules in Gradle

When an application depends on another project or module, Gradle does not only ask **"does this library exist?"**. It must also ask **"among the forms this library provides, which one fits the current need?"**. When compiling Java, the consumer needs the API for the compile classpath; when running, the consumer needs the runtime components; in multi-platform projects, it may need Android, JVM, Linux, Windows, or a variant built for a specific Java version.

Gradle solves this using **variant-aware dependency resolution**. Producers publish **variants** along with **attributes** describing each variant. Consumers declare required attributes on a **resolvable configuration**. Gradle matches them using the **attribute schema**, **compatibility rules**, **disambiguation rules**, and attribute precedence to select the right variant—or report a clear diagnostic error when no safe selection can be made.

This lesson belongs to the **Variants and Capabilities** section of the Gradle Build Tool track, focusing specifically on **"Attributes, schema, and producer–consumer matching rules"**. It covers core concepts, the selection algorithm, standard attributes, writing custom schemas/rules, runnable Java 17 examples, and diagnostic tooling.

## 1. Minimal Model: Component → Variants → Artifacts and Dependencies

A **component** (for example `org.example:shared-lib:1.0` or project `:lib`) can provide multiple **variants**. Each variant typically carries:

- A set of **attributes** describing purpose, environment, and artifact form.
- One or more **artifacts** (JAR, classes directory, documentation files, etc.).
- **Dependencies** and dependency constraints belonging to that variant.
- One or more **capabilities** indicating what functionality the component/variant provides.

Conceptual example from the Java Library plugin:

```text
Component: :lib
├── variant apiElements
│   ├── org.gradle.category=library
│   ├── org.gradle.usage=java-api
│   ├── org.gradle.libraryelements=jar
│   ├── artifact: lib.jar
│   └── dependencies: parts needed for the consumer's API
│
└── variant runtimeElements
    ├── org.gradle.category=library
    ├── org.gradle.usage=java-runtime
    ├── org.gradle.libraryelements=jar
    ├── artifact: lib.jar
    └── dependencies: parts needed at runtime
```

The same JAR may appear in both variants, yet the **associated dependency graphs** are not necessarily identical. For instance, the Java Library plugin distinguishes `api` and `implementation` to decide which dependencies are exposed on the consumer's compile classpath.

**A variant is not a version.** One component version `1.0` can have multiple variants. Selecting `runtimeElements` instead of `apiElements` does not mean upgrading the component from version `1.0` to `2.0`.

**Nor is a variant synonymous with a single file.** After choosing a variant to build the dependency graph, Gradle performs an artifact selection step, which may use **secondary variants** like a classes directory or an appropriate artifact transform.

## 2. Producer and Consumer Are Symmetric Roles

**Producer** is the project/module **providing** what can be consumed; **consumer** is the project/configuration **requesting** what it needs.

```mermaid
flowchart LR
    C["Consumer: resolvable configuration"] --> CA["Requested attributes"]
    P["Producer: component"] --> V1["Variant A + attributes"]
    P --> V2["Variant B + attributes"]
    P --> V3["Variant C + attributes"]
    CA --> M{"Compatibility + disambiguation"}
    V1 --> M
    V2 --> M
    V3 --> M
    M -->|"Selected"| X["Matching artifacts + dependencies"]
    M -->|"Incompatible / ambiguous"| E["Resolution failure with diagnostics"]
```

Real-world example:

- `:app` is the consumer, having `compileClasspath` with `org.gradle.usage=java-api`.
- `:lib` is the producer, publishing `apiElements` (`java-api`) and `runtimeElements` (`java-runtime`).
- When `:app:compileJava` needs its classpath, Gradle selects the variant suitable for obtaining the API.
- When `:app:run` needs its runtime classpath, Gradle selects the variant intended for running the application.
- The very same dependency declaration `implementation project(':lib')` can resolve with **different attributes** at compile time and runtime.

This is why Gradle does not require you to write `project(path: ':lib', configuration: 'apiElements')` for every scenario. The consumer describes **needs**, the producer describes **capabilities/offerings**, and Gradle matches them by rule.

### Configuration role table

| Role | Primary flag | Examples | Purpose |
| --- | --- | --- | --- |
| **Declarable / dependency scope** | `canBeDeclared=true` | `implementation`, `api` | Place to declare dependencies; not where files are resolved. |
| **Resolvable** | `canBeResolved=true` | `compileClasspath`, `runtimeClasspath` | Consumer: holds requested attributes; resolves dependencies into concrete results. |
| **Consumable** | `canBeConsumed=true` | `apiElements`, `runtimeElements` | Producer: publishes a variant for other projects/modules. |

In modern design, a configuration should normally hold **a single role**: do not turn one into a declaration bucket, consumer, and producer at the same time. Newer Gradle versions offer factories like `configurations.dependencyScope(...)`, `configurations.resolvable(...)`, and `configurations.consumable(...)`; older versions may require setting `canBeDeclared`, `canBeResolved`, and `canBeConsumed` flags manually.

**Configuration name is not the primary matching criterion.** Gradle does not pick `runtimeElements` by default merely because the consumer has `runtime` in its name. It matches by attributes/capabilities according to the resolution model. Variant names are mainly helpful for reading reports and error messages.

## 3. Attributes Are Typed Keys, Not Arbitrary Strings

Each attribute is identified by a **name** and a **value type**:

```groovy
// build.gradle — Groovy DSL snippet
import org.gradle.api.attributes.Attribute

def TIER = Attribute.of('com.example.tier', String)
def LEVEL = Attribute.of('com.example.level', Integer)
```

Here:

- `com.example.tier` is a namespaced **attribute name**.
- `String` is the **type**; values can be `'basic'`, `'premium'`, etc.
- `com.example.level` takes `Integer`; you cannot silently pass a string `'17'` instead of the integer `17`.
- Producer and consumer must agree on **both name and type**. Matching just the name string with different types does not form a compatible contract.

Gradle also defines many attributes whose type is a sub-interface of `Named`, such as `Usage`, `Category`, `LibraryElements`, and `Bundling`. Values for `Named` attributes should be created via `ObjectFactory`:

```groovy
// Configuration snippet
def runtimeUsage = objects.named(Usage, Usage.JAVA_RUNTIME)
def libraryCategory = objects.named(Category, Category.LIBRARY)
```

When you see:

```text
org.gradle.usage = java-runtime
```

that is **how reports render** the value name. In the API, the standard key is `Usage.USAGE_ATTRIBUTE`, of type `Usage`; do not replace it with a new attribute of the same name typed as `String`.

### Attribute containers on both sides

The producer publishes offerings:

```groovy
// Inside a consumable configuration, illustrative
attributes {
    attribute(TIER, 'premium')
}
```

The consumer declares requests:

```groovy
// Inside a resolvable configuration, illustrative
attributes {
    attribute(TIER, 'premium')
}
```

Both use the same key `TIER`. However, placing an `attribute` on a **dependency declaration** can also add per-dependency requirements; thus when debugging, check both the configuration's attributes **and** any overrides on the dependency or artifact view if present.

## 4. Standard Attributes to Know in the Gradle Ecosystem

| Attribute | Common type/values | Interpretation |
| --- | --- | --- |
| `org.gradle.usage` | `java-api`, `java-runtime` | Whether artifacts/dependencies are for compiling or running. |
| `org.gradle.category` | `library`, `platform`, `documentation`, `verification` | Whether this is a library, dependency platform, documentation, or verification output. |
| `org.gradle.libraryelements` | `jar`, `classes`, `resources` | Expected library element format. |
| `org.gradle.dependency.bundling` | `external`, `embedded`, `shadowed` | Whether dependencies are supplied externally or embedded/shaded. |
| `org.gradle.jvm.version` | Integers such as `8`, `11`, `17` | Minimum Java version required by the producer variant to run. |
| `org.gradle.jvm.environment` | `standard-jvm`, `android` | JVM environment targeted by the variant. |
| `org.gradle.docstype` | `sources`, `javadoc`, or other doc types | Distinguishes documentation artifact kinds. |
| `org.gradle.plugin.api-version` | Gradle plugin API version | Helps plugin variants express compatibility with the running Gradle version. |

Default values and rules depend on the ecosystem/plugin. In the JVM world, notable rules are:

- `java-runtime` can be **compatible** when a consumer needs `java-api` in certain cases, though the reverse is not inferred. When both API and runtime variants qualify, Gradle prefers the requested **usage** via disambiguation rules.
- For `org.gradle.jvm.version`, a producer targeting Java **less than or equal to** what the consumer can run is typically compatible. Gradle usually prefers the **highest compatible** version when multiple variants qualify.
- `org.gradle.libraryelements=jar` can be compatible with a `classes` request under JVM rules; whether the consumer ultimately receives a JAR or a classes directory also involves **artifact selection**.
- `org.gradle.category=library` does not unconditionally substitute for `category=platform`; these are two component types with different purposes.
- For `org.gradle.jvm.environment`, multiple values can be compatible and preference rules select the better match.

**Do not assume general rules from value names.** For instance, `premium` is not automatically compatible with `basic` simply because humans think "premium includes basic." You must express that relationship with a **compatibility rule** if Gradle does not already provide one.

### JVM version and Java toolchain

`JavaLanguageVersion.of(17)` in `java.toolchain` tells Gradle to select a Java 17 compiler/toolchain for tasks; the Java plugin also publishes or requests JVM variant information accordingly. If you manage bytecode by other means, ensure `targetCompatibility` / `options.release` and published JVM metadata stay consistent.

**Do not manually set `org.gradle.jvm.version=8` on a JAR compiled to class files requiring Java 17** just to dodge a resolution error. Gradle might accept the variant, only for a real JVM 8 to throw `UnsupportedClassVersionError`. Metadata must reflect real capabilities.

## 5. What Steps Does Variant Matching Follow?

A memorable description is:

1. **Find candidates:** which consumable variants does the producer offer?
2. **Compatibility:** compare consumer requests with producer attributes. Equal values are usually compatible; differing values may be allowed or rejected by rules.
3. **Disambiguation:** if multiple candidates remain, pick the "best" one using rules and attribute precedence.
4. **Conclusion:** a single matching variant is selected, or Gradle reports none/ambiguous with diagnostic details.
5. **Artifact resolution:** after graph selection, Gradle chooses the artifact/secondary variant or transform to satisfy the physical format.

This is a learning model; the actual algorithm includes steps for counting matching attributes, handling missing attributes, extra attributes, and attribute precedence.

```mermaid
flowchart TD
    A["Consumer needs attributes and capabilities"] --> B["Fetch variants from producer"]
    B --> C["Eliminate incompatible candidates"]
    C --> D{"Any candidates left?"}
    D -- "None" --> E["No matching variant"]
    D -- "One" --> F["Select variant"]
    D -- "Multiple" --> G["Apply disambiguation / precedence"]
    G --> H{"Only one left?"}
    H -- "Yes" --> F
    H -- "No" --> I["Ambiguous variants"]
    F --> J["Resolve variant artifacts + dependencies"]
```

### 5.1. What question does a compatibility rule answer?

**"Can this producer variant satisfy the consumer's request?"** For instance, if the consumer can run on Java 17 and the producer provides Java 11 bytecode, it is normally acceptable. Conversely, producer Java 21 bytecode cannot run in a Java 17-only environment and is rejected.

A compatibility rule can allow **different values** to still be compatible. It does not say "always choose this variant." When multiple compatible candidates remain, **disambiguation** is needed.

### 5.2. What question does a disambiguation rule answer?

**"When multiple variants are all compatible, which one should be chosen?"**

For example, a producer provides Java 8 and Java 11; the consumer runs Java 17. Both are compatible. JVM rules normally prefer **Java 11** because it is the highest version still runnable on Java 17, assuming no other attribute/rule overrides it.

A custom rule might prefer `premium` over `basic` among compatible candidates. That is a system-specific policy, **not a built-in Gradle default** for those names.

### 5.3. Why is a missing attribute not always rejected?

Suppose a consumer requests `com.example.tier=premium`, while a producer from older metadata does not publish `com.example.tier`. Gradle treats the candidate as **lacking information**, rather than automatically assuming it has value `basic` or is definitely incompatible.

Missing attributes affect matching and disambiguation; among multiple candidates, variants with explicit or specifically compatible values are typically distinguished by other rules. Therefore, **do not treat a missing attribute as "equivalent to a wildcard"** when designing a new ecosystem.

When extending plugins or publishing modules externally, **explicitly declare attributes on consumable variants**, even if only one variant exists, so users do not have to rely on fallback or legacy selection.

### 5.4. Attribute precedence also matters

When multiple attributes have disambiguation rules, the check order can decide which candidate gets eliminated first. In the JVM ecosystem, `org.gradle.usage` takes higher precedence than `org.gradle.libraryelements`. So do not design logic around a packaging attribute like `jar` while overlooking the primary `java-api` vs `java-runtime` need.

You can define **attribute precedence** in a schema, though you should only customize it if you are developing an ecosystem/plugin with a clear policy and have tested interactions; regular applications do not need to rewrite standard Java rules.

## 6. Illustration: What Do compileClasspath and runtimeClasspath Select?

Suppose a Java Library producer has:

| Variant | `org.gradle.usage` | `org.gradle.jvm.version` | Meaning |
| --- | --- | --- | --- |
| `apiElements` | `java-api` | `17` | API for compilation. |
| `runtimeElements` | `java-runtime` | `17` | Components for program execution. |

A Java 17 consumer has two configurations:

| Consumer | Requested `org.gradle.usage` | Typical result |
| --- | --- | --- |
| `compileClasspath` | `java-api` | Selects **apiElements** for dependency graph resolution. |
| `runtimeClasspath` | `java-runtime` | Selects **runtimeElements** for runtime resolution. |

During compilation, the Java plugin may use the secondary variant `classes` instead of a JAR if suitable. That **does not change the distinction** between the API/runtime graphs: choosing a variant to resolve dependencies and choosing an artifact file are two related but distinct decisions.

If a Java Library producer only targets Java 21, a consumer requesting Java 17 may encounter:

```text
No matching variant of project :lib was found
...
Incompatible because this component declares a component compatible with Java 21
and the consumer needed Java 17
```

This is an **illustrative message shape**; exact wording varies with Gradle version and attributes. Fix it properly by using a library built for a compatible Java version, upgrading runtime/toolchain in a controlled manner, or building a compatible variant. Do not fake metadata just to force Gradle's selection.

## 7. Runnable Example 1: Java 17 Producer `:lib` and Consumer `:app`

This example uses no external plugins, needs no Maven Central, and illustrates **standard Java variants**. Prepare JDK 17 and a Gradle Wrapper supporting JDK 17, such as Gradle 8.10.2.

Project structure:

```text
gradle-variant-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── lib/
│   ├── build.gradle
│   └── src/main/java/demo/lib/Greeter.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
```

Wrapper files are generated by Gradle and should not be hand-authored with fake contents. If a suitable Gradle is already installed on the machine, generate them once from the root using:

```bash
gradle wrapper --gradle-version 8.10.2
```

Then run `./gradlew` on Linux/macOS or `gradlew.bat` on Windows. If your team already maintains a Wrapper, keep the approved version.

**`settings.gradle`:**

```groovy
rootProject.name = 'gradle-variant-lab'
include 'lib', 'app'
```

**`build.gradle` (root):**

```groovy
// Root build left empty: each subproject applies plugins for its role.
```

**`lib/build.gradle` (producer):**

```groovy
plugins {
    id 'java-library'
}

group = 'demo.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

**`lib/src/main/java/demo/lib/Greeter.java`:**

```java
package demo.lib;

public final class Greeter {
    private Greeter() {
    }

    public static String message(String name) {
        return "Hello, " + name + "!";
    }
}
```

**`app/build.gradle` (consumer):**

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':lib')
}

application {
    mainClass = 'demo.app.Main'
}
```

**`app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.lib.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.message("Gradle variants"));
    }
}
```

Run from root:

```bash
./gradlew -q :app:run
```

The stdout line printed by the Java application is:

```text
Hello, Gradle variants!
```

Step-by-step explanation:

1. `:lib` applies `java-library`, so Gradle creates default **outgoing variants** such as `apiElements` and `runtimeElements`.
2. `:app` applies `application`, creating **resolvable configurations** like `compileClasspath` and `runtimeClasspath`.
3. `implementation project(':lib')` declares a dependency on component `:lib` without specifying a producer configuration name.
4. When compiling `:app`, Gradle selects the compile variant (usage `java-api`) and constructs the appropriate classpath.
5. When running `:app:run`, Gradle resolves the runtime classpath with usage `java-runtime`.
6. `Greeter.message(...)` is compiled under Java 17 and invoked successfully via the project dependency.

### 7.1. Verifying directly with the Java compiler/runtime

If you want to run Java 17 **without Gradle**, after creating all the Java files above:

```bash
mkdir -p manual-lib manual-app
javac -d manual-lib lib/src/main/java/demo/lib/Greeter.java
javac -cp manual-lib -d manual-app app/src/main/java/demo/app/Main.java
java -cp manual-lib:manual-app demo.app.Main
```

Stdout is still:

```text
Hello, Gradle variants!
```

On Windows, the classpath separator is `;` and the final command is:

```powershell
java -cp "manual-lib;manual-app" demo.app.Main
```

This checks that **the Java code itself runs**. It does not simulate Gradle's variant resolution; the variant behavior is shown in the build configuration and diagnostic tasks below.

### 7.2. Inspecting producer outgoing variants

```bash
./gradlew :lib:outgoingVariants -q
```

Key fields to look for in the output:

```text
Variant apiElements
  ...
  org.gradle.usage = java-api

Variant runtimeElements
  ...
  org.gradle.usage = java-runtime
```

This is an **explanatory excerpt**, not full stdout. Gradle also displays category, bundling, JVM version, library elements, capabilities, artifacts, and secondary variants depending on version. The artifact name in the lab root project may include `lib-1.0.0.jar`.

### 7.3. Inspecting consumer requests

```bash
./gradlew :app:resolvableConfigurations -q
```

Locate `compileClasspath` and `runtimeClasspath`; inspect `org.gradle.usage`, `org.gradle.jvm.version`, `org.gradle.libraryelements`, and `org.gradle.category`.

You can filter the command using task options available in your Gradle version if needed, but do not infer attributes solely from configuration names.

### 7.4. Inspecting the dependency graph

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency lib
```

Output varies with Gradle version, though you should see `project :lib` in the graph and the variant selected for runtime. `dependencyInsight` is especially helpful when investigating why a variant/version was chosen.

## 8. Attribute Schema: Shared "Rules of the Game" for an Attribute Name

An **attribute schema** is the set of definitions and rules Gradle uses to **match** attributes during dependency resolution. It is not an XML Schema, JSON Schema, or a config file you must store somewhere.

In a build script or plugin, the key API is:

```groovy
import org.gradle.api.attributes.Attribute

def TIER = Attribute.of('com.example.tier', String)

dependencies.attributesSchema {
    attribute(TIER)
}
```

This snippet **registers the attribute name+type** in the current dependency handler's schema. However, it does not yet say that `'premium'` is compatible with `'basic'`; with only the default behavior, two different values are usually incompatible for a custom String attribute.

To customize the logic, add:

```groovy
dependencies.attributesSchema {
    attribute(TIER) {
        compatibilityRules.add(TierCompatibilityRule)
        disambiguationRules.add(TierDisambiguationRule)
    }
}
```

This is a **skeleton snippet**: you must supply two real rule classes, with a full example given in section 10. Do not copy this snippet by itself before declaring the classes.

### Who should declare the schema?

- **Ecosystem plugins:** should register their custom attributes and rules so all consumers and producers share the same semantics.
- **Producer projects:** declare attributes describing the variants they publish; use standard keys/types and consistent schemas.
- **Consumer projects:** must apply appropriate schemas/rules when requesting custom variants. Consumer-side rules are especially important because **selection** happens when the consumer resolves.
- **Projects using standard Gradle plugins:** usually **do not need to write** schemas for `Usage`, `Category`, `LibraryElements`, or JVM version; core ecosystem plugins already provide the rules.

When publishing custom variants as a library for an organization or community, ensure consumers also know how to interpret the attributes through a shared plugin or convention. Publishing a custom attribute without publishing its compatibility/disambiguation contract makes it hard for users to resolve when multiple variants appear.

## 9. Writing Proper Compatibility and Disambiguation Rules

Two key interfaces:

```groovy
import org.gradle.api.attributes.AttributeCompatibilityRule
import org.gradle.api.attributes.CompatibilityCheckDetails
import org.gradle.api.attributes.AttributeDisambiguationRule
import org.gradle.api.attributes.MultipleCandidatesDetails
```

### Compatibility rule

```groovy
// Illustrative class snippet: a premium consumer may accept a basic producer.
class TierCompatibilityRule implements AttributeCompatibilityRule<String> {
    @Override
    void execute(CompatibilityCheckDetails<String> details) {
        if (details.consumerValue == 'premium' &&
                details.producerValue == 'basic') {
            details.compatible()
        }
    }
}
```

This rule states that **basic can be used when the consumer asks for premium** under a hypothetical contract. You must decide whether that logic fits your real domain; in an actual product, the reverse direction might make more sense. Calling `compatible()` does not mean "preferred over all other variants."

When writing rules:

- Read `consumerValue` and `producerValue` in the right direction.
- Keep conditions narrow; never call `compatible()` unconditionally for every value.
- Avoid filesystem reads, network calls, or side effects inside rules; rules must be deterministic and easy to test.
- Ensure the rule does not break security constraints or real runtime compatibility.

### Disambiguation rule

```groovy
// Illustrative class snippet: given multiple choices, prefer premium.
class TierDisambiguationRule
        implements AttributeDisambiguationRule<String> {

    @Override
    void execute(MultipleCandidatesDetails<String> details) {
        if (details.candidateValues.contains('premium')) {
            details.closestMatch('premium')
        }
    }
}
```

`candidateValues` holds the attribute values of the remaining compatible candidates; `closestMatch(...)` indicates the preferred value among them. This rule **cannot turn** an incompatible variant into a compatible one. If the `premium` candidate was already eliminated by another attribute, disambiguation cannot "resurrect" it.

Important: **do not alter rules of built-in `org.gradle.usage` or JVM version** just to make an error disappear. In the Java ecosystem, doing so can cause compile classpaths to pull runtime-only dependencies or select bytecode requiring a newer JDK than the actual runtime machine.

## 10. Runnable Example 2: Custom Attribute + Two Variants + Two Rules

This example is **independent** of the Java 17 project in section 7. It uses two TXT files with clear contents so you can observe **which variant gets selected**, without downloading dependencies from the internet.

Layout:

```text
custom-tier-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── assets/
│   ├── build.gradle
│   └── variants/
│       ├── basic.txt
│       └── premium.txt
└── consumer/
    └── build.gradle
```

**`settings.gradle`:**

```groovy
rootProject.name = 'custom-tier-lab'
include 'assets', 'consumer'
```

**`build.gradle` (root):**

```groovy
// No plugins needed at root for this example.
```

**`assets/variants/basic.txt`:**

```text
BASIC
```

**`assets/variants/premium.txt`:**

```text
PREMIUM
```

**`assets/build.gradle` — producer:**

```groovy
import org.gradle.api.attributes.Attribute
import org.gradle.api.attributes.Category

def TIER = Attribute.of('com.example.tier', String)

dependencies.attributesSchema {
    attribute(TIER)
}

def docsCategory = objects.named(Category, Category.DOCUMENTATION)

// Two consumable configurations = two variants.
configurations {
    basicElements {
        canBeConsumed = true
        canBeResolved = false
        canBeDeclared = false
        attributes {
            attribute(Category.CATEGORY_ATTRIBUTE, docsCategory)
            attribute(TIER, 'basic')
        }
    }

    premiumElements {
        canBeConsumed = true
        canBeResolved = false
        canBeDeclared = false
        attributes {
            attribute(Category.CATEGORY_ATTRIBUTE, docsCategory)
            attribute(TIER, 'premium')
        }
    }
}

// Source files already exist in repo; no task needed to generate them.
artifacts {
    add('basicElements', file('variants/basic.txt'))
    add('premiumElements', file('variants/premium.txt'))
}
```

The two variants differ in **`com.example.tier`**, while both are documentation (`Category.DOCUMENTATION`). `artifacts` attaches each file to its corresponding configuration. In a real build, if a file is generated by a task, bind the artifact to the producer task/provider so Gradle knows the task dependency; here the files are pre-committed so no producer task is needed.

**`consumer/build.gradle` — consumer, schema, and rules:**

```groovy
import org.gradle.api.attributes.Attribute
import org.gradle.api.attributes.Category
import org.gradle.api.attributes.AttributeCompatibilityRule
import org.gradle.api.attributes.CompatibilityCheckDetails
import org.gradle.api.attributes.AttributeDisambiguationRule
import org.gradle.api.attributes.MultipleCandidatesDetails

// Hypothetical example: a gold-tier consumer can use basic or premium.
class GoldCompatibilityRule implements AttributeCompatibilityRule<String> {
    @Override
    void execute(CompatibilityCheckDetails<String> details) {
        if (details.consumerValue == 'gold' &&
                ['basic', 'premium'].contains(details.producerValue)) {
            details.compatible()
        }
    }
}

// When multiple tiers are compatible, prefer premium.
class PreferPremiumRule implements AttributeDisambiguationRule<String> {
    @Override
    void execute(MultipleCandidatesDetails<String> details) {
        if (details.candidateValues.contains('premium')) {
            details.closestMatch('premium')
        }
    }
}

def TIER = Attribute.of('com.example.tier', String)
def docsCategory = objects.named(Category, Category.DOCUMENTATION)

// Rules are registered on the CONSUMER side resolving dependencies.
dependencies.attributesSchema {
    attribute(TIER) {
        compatibilityRules.add(GoldCompatibilityRule)
        disambiguationRules.add(PreferPremiumRule)
    }
}

configurations {
    docsBasic {
        canBeResolved = true
        canBeConsumed = false
        canBeDeclared = false
        attributes {
            attribute(Category.CATEGORY_ATTRIBUTE, docsCategory)
            attribute(TIER, 'basic')
        }
    }

    docsGold {
        canBeResolved = true
        canBeConsumed = false
        canBeDeclared = false
        attributes {
            attribute(Category.CATEGORY_ATTRIBUTE, docsCategory)
            attribute(TIER, 'gold')
        }
    }
}

dependencies {
    docsBasic project(':assets')
    docsGold project(':assets')
}

// Diagnostic task: resolves both resolvable configurations.
tasks.register('showSelected') {
    group = 'learning'
    doLast {
        println 'basic=' + configurations.docsBasic.singleFile.text.trim()
        println 'gold=' + configurations.docsGold.singleFile.text.trim()
    }
}
```

**Run:**

```bash
./gradlew -q :consumer:showSelected
```

With the two TXT files and exact rules above, the task's stdout is:

```text
basic=BASIC
gold=PREMIUM
```

Line-by-line explanation:

1. `docsBasic` requests `tier=basic`. The producer has an exact match `basicElements`, while `premiumElements` is not accepted by this compatibility rule for `basic`. The result is `basic.txt`.
2. `docsGold` requests `tier=gold`, whereas the producer has no variant with value `gold`.
3. `GoldCompatibilityRule` allows **both basic and premium** to satisfy the `gold` request.
4. Because **two compatible candidates** remain, `PreferPremiumRule` marks `premium` as the closest match.
5. Gradle selects `premiumElements`, and the task reads `premium.txt`.

There is no "magic" in the name `docsGold`: attributes and rules resolve the variants, while configuration names simply organize the configuration.

### 10.1. Experiment: removing the compatibility rule

If you **only** remove `compatibilityRules.add(GoldCompatibilityRule)` on the consumer, `docsGold` requests `gold` while the producer only has `basic` and `premium`. With a custom String attribute and no rule relating different values, Gradle finds no compatible variant and reports **no matching variant**. `docsBasic` can still resolve.

### 10.2. Experiment: removing the disambiguation rule

If you keep the compatibility rule but remove `disambiguationRules.add(PreferPremiumRule)`, `docsGold` has **multiple compatible variants** with no unique choice; Gradle reports **ambiguous variants** instead of assuming `premium` is superior by name. This illustrates that disambiguation is not decorative.

### 10.3. Experiment: changing the consumer to request `premium`

If you change:

```groovy
attribute(TIER, 'premium')
```

in `docsGold`, the producer has a `premiumElements` variant with an **exact value match**, so no custom compatibility rule is needed to allow `gold`. This is why you should request the exact value when you know what you need, and only use fallback rules when a compatibility contract exists.

### 10.4. Inspecting producer and consumer reports

```bash
./gradlew :assets:outgoingVariants -q
./gradlew :consumer:resolvableConfigurations -q
```

Look for:

- Producer side: `basicElements` and `premiumElements`, sharing `org.gradle.category=documentation` and differing in `com.example.tier`.
- Consumer side: `docsBasic` and `docsGold`, same category, different requested tier.
- When resolution occurs, schema rules on the consumer govern how they match.

This is a small controlled model. On different Gradle/plugin versions, report formatting may vary; do not validate exercises by matching Gradle's entire stdout verbatim.

## 11. Writing the Equivalent Example in Kotlin DSL

The model does not depend on Groovy. Kotlin DSL uses different generic syntax and lambdas:

**`assets/build.gradle.kts` (config snippet):**

```kotlin
import org.gradle.api.attributes.Attribute
import org.gradle.api.attributes.Category

val tier = Attribute.of("com.example.tier", String::class.java)
dependencies.attributesSchema.attribute(tier)

val docsCategory = objects.named(Category::class.java, Category.DOCUMENTATION)

val basic = configurations.consumable("basicElements") {
    attributes {
        attribute(Category.CATEGORY_ATTRIBUTE, docsCategory)
        attribute(tier, "basic")
    }
    outgoing.artifact(file("variants/basic.txt"))
}

val premium = configurations.consumable("premiumElements") {
    attributes {
        attribute(Category.CATEGORY_ATTRIBUTE, docsCategory)
        attribute(tier, "premium")
    }
    outgoing.artifact(file("variants/premium.txt"))
}
```

This snippet uses `configurations.consumable` in Gradle versions supporting that API (Gradle 8.4+); do not mix it into the same project where `basicElements`/`premiumElements` were already created with Groovy DSL.

**`consumer/build.gradle.kts` (config snippet):**

```kotlin
import org.gradle.api.attributes.Attribute
import org.gradle.api.attributes.Category

val tier = Attribute.of("com.example.tier", String::class.java)
val docsCategory = objects.named(Category::class.java, Category.DOCUMENTATION)

dependencies.attributesSchema.attribute(tier)

val docsBasic = configurations.resolvable("docsBasic") {
    attributes {
        attribute(Category.CATEGORY_ATTRIBUTE, docsCategory)
        attribute(tier, "basic")
    }
}

dependencies {
    add(docsBasic.name, project(":assets"))
}
```

This Kotlin snippet only illustrates **declaring type-safe attributes and configuration roles**; it does not yet implement `GoldCompatibilityRule`/`PreferPremiumRule`. To get the `gold` behavior from the Groovy example, add Kotlin classes implementing `AttributeCompatibilityRule<String>` and `AttributeDisambiguationRule<String>` and register them in the consumer's schema; do not expect Kotlin to infer any `gold`-to-`premium` relationship automatically.

Equivalent rule registration syntax in Kotlin:

```kotlin
dependencies.attributesSchema {
    attribute(tier) {
        compatibilityRules.add(GoldCompatibilityRule::class.java)
        disambiguationRules.add(PreferPremiumRule::class.java)
    }
}
```

This is solely a **syntax snippet**: the two classes must be supplied as in a valid Kotlin plugin or build logic. The point is not to confuse **DSL syntax** with **matching semantics**.

## 12. Comparing Compatibility and Disambiguation in a Table

Suppose a producer has three variants with attribute `tier`:

| Variant | `tier` |
| --- | --- |
| `basicElements` | `basic` |
| `premiumElements` | `premium` |
| `enterpriseElements` | `enterprise` |

Consumer wants `gold`; schema accepts only basic/premium for gold; disambiguation prefers premium.

| Candidate | Compatible with `gold`? | Reason | Outcome |
| --- | --- | --- | --- |
| `basicElements` | Yes | Allowed by compatibility rule. | Enters disambiguation round. |
| `premiumElements` | Yes | Allowed by compatibility rule. | **Selected** because premium is preferred. |
| `enterpriseElements` | No | No rule accepts it. | Eliminated before selection. |

**Key mental distinction:**

- Compatibility changes **the set of eligible candidates**.
- Disambiguation selects **one candidate from the remaining set**.
- If zero candidates remain: **no matching variant**.
- If multiple tied candidates remain: **ambiguous variants**.
- If only one candidate remains: disambiguation does not need to choose among multiple candidates.

The lab project in section 10 only creates two variants (basic/premium), so there is no enterprise variant; the table above is an additional scenario for practicing reasoning.

## 13. Difference Between "Attribute Mismatch" and "Missing Capability"

Because this lesson belongs to the Variants and Capabilities group, note that **capability** plays a distinct role.

- **Attribute:** describes the *form/usage* of the component needed by the consumer, e.g., `usage=java-api`, `tier=premium`.
- **Capability:** describes the *functionality/identity* provided by the component/variant; used to request a specific feature or detect multiple modules providing the same capability.
- **Module/version:** describes *which component and which version* is requested.
- **Artifact:** actual file/data downloaded or produced by a task.

For example, a producer has `debug` and `release` variants both providing the default capability. Attributes select debug vs. release as needed. A specialized feature variant may publish a different capability so consumers can opt into that feature. When two different modules publish the same capability, Gradle can detect a **capability conflict**: that is not a "usage mismatch" error.

With the Java Library plugin, the default capability is typically tied to `group:name:version`. Custom configurations published as variants in the same project share the default capability unless you declare otherwise.

**Do not use a custom attribute to mask a capability conflict.** First determine whether it is a functional conflict between modules or an artifact-form selection issue within one component.

## 14. Gradle Module Metadata, Maven POM, and Variant Metadata Limits

Gradle Module Metadata (`.module` file) can publish **variants, attributes, dependencies, and capabilities** in much greater detail than traditional Maven POM metadata.

With a Maven POM:

- POMs express dependency scopes and artifact coordinates, but **lack a native rich variant model like Gradle's**.
- Gradle can **derive variants** from POM information to integrate into variant-aware resolution.
- However, custom attributes not published/represented by suitable metadata may not reach consumers as the plugin author expected.

So if a producer is published to a Maven repository and the consumer cannot see `com.example.tier`, do not assume Gradle is broken. Check:

1. Did the producer publish the right consumable variants and attributes?
2. Did the publication attach variants to the published component?
3. Does the artifact have `.module` metadata, and does the repository serve that file?
4. Is the consumer configured to read Gradle Module Metadata in its repository configuration?
5. Is any rule modifying metadata or performing version substitution?
6. Does the consumer share the same schema, attribute type, and rules?

**Do not hand-edit `.module` files to "fix" mismatches** without understanding the publishing model; prefer Gradle's plugins and publishing APIs. Note that direct project dependencies between subprojects do not require publishing to see each other's variants.

## 15. Secondary Variants and Artifact Transforms Are Not the Same Selection Step

A Java Library can have `apiElements` and `runtimeElements` as **primary graph variants**, containing secondary artifact variants such as `classes` or `resources`.

Conceptual flow:

```text
Consumer compileClasspath
        │
        ▼
Select API graph variant (apiElements)
        │
        ▼
Select suitable artifact:
- library JAR, or
- classes directory if supported, or
- artifact transform if a conversion rule exists
```

Key points:

- Secondary variants mainly serve **artifact selection** and do not necessarily carry separate dependency graphs like primary variants.
- Artifact transforms can convert an existing artifact format into one the consumer needs—for example, from a raw JAR to an instrumented JAR.
- They do not mean Gradle "recompiles a dependency for Java 17" upon seeing a mismatched `org.gradle.jvm.version`.
- **Do not fix real JVM compatibility issues** with a regular artifact transform; that is a bytecode/API target issue.

When debugging a `No matching variant` error, determine whether it happens during **graph selection** or **artifact resolution**. Error messages, attributes, available variants, and transform chains provide different clues.

## 16. Debugging with Official Gradle Reports

Essential commands in a multi-project build:

```bash
# Which variants does the producer provide?
./gradlew :lib:outgoingVariants -q

# View a specific variant only (if Gradle supports this option).
./gradlew :lib:outgoingVariants --variant apiElements

# Which attributes does the consumer request?
./gradlew :app:resolvableConfigurations -q

# View a configuration's dependency graph.
./gradlew :app:dependencies --configuration runtimeClasspath

# Why was a dependency chosen?
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency lib

# Extra detail on resolution failure.
./gradlew :app:dependencies --configuration runtimeClasspath --info
./gradlew :app:dependencies --configuration runtimeClasspath --stacktrace
```

Choose `compileClasspath` or `runtimeClasspath` matching the task that actually failed. Reports print values from both producer and consumer; never inspect only one side.

### Checklist for reading a no matching variant error

For an error like:

```text
No matching variant of project :lib was found
...
The consumer was configured to find ...
...
Variant 'apiElements' ...
Variant 'runtimeElements' ...
```

Check in order:

1. Which **category** does the consumer request? `library`, `platform`, `documentation`?
2. Which **usage** does the consumer request? `java-api`, `java-runtime`, or another ecosystem's usage?
3. Which **JVM version** does the consumer request? Does the producer have compatible minimum bytecode?
4. Does the producer actually have outgoing variants / consumable configurations?
5. Do the producer's attributes have the **exact same name and type** as the consumer's?
6. Is a custom compatibility rule needed to allow different values when valid?
7. Is an extra attribute eliminating remaining candidates or causing ambiguity?
8. Is a capability requested that the producer does not provide?
9. Does the published module include complete Gradle Module Metadata?
10. Are plugins and the Gradle Wrapper compatible with the metadata in use?

**Do not work around it by calling `compileClasspath.files` at the top level of a build script and hardcoding files.** That can force eager dependency resolution, break laziness, and hide producer–consumer modeling bugs.

### Checklist for reading an ambiguous variants error

If the message says multiple variants match:

1. Inspect **all attributes** of the candidates, not just variant names.
2. Identify which value the consumer left unspecified, preventing disambiguation.
3. If the consumer knows its exact need, **declare the missing attribute on the resolvable configuration**.
4. If a fallback policy exists, write a clear **disambiguation rule**.
5. Ensure the producer does not publish **two consumable variants with the exact same attributes and capabilities** without a valid way to distinguish them.
6. Write tests covering one candidate, multiple candidates, and zero compatible candidates.

In many projects, adding **one specific attribute** on the consumer is clearer and safer than writing a global rule selecting by name.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming version `1.0` = one variant | Misunderstands API/runtime or JVM variants of the same module. | Distinguish component version from variants. |
| Using the name `runtimeElements` as a selection criterion | Couples to internal producer details. | Use appropriate attributes and capabilities. |
| Creating a consumable configuration **without attributes** | Consumers may not see the variant in variant-aware resolution. | Publish at least one meaningful attribute. |
| Two consumable variants sharing identical attributes/capabilities | Indistinguishable; Gradle may reject or report ambiguity. | Declare distinguishing attributes or fix variant model. |
| Producer and consumer using the same custom attribute name with **different types** | Schema/type mismatch. | Share a single standard `Attribute<T>` definition in a plugin/convention. |
| Writing only a compatibility rule without handling multiple candidates | Ambiguous variants. | Add consumer requirement or disambiguation rule. |
| Writing only a disambiguation rule when all candidates are incompatible | Still no matching variant. | Adjust requests/producer; only add compatibility when genuinely valid. |
| Setting `org.gradle.jvm.version=8` on a Java 17 JAR | Resolution may pass, but running on Java 8 throws class version errors. | Build genuinely compatible bytecode or request the right runtime. |
| Altering `Usage` rules of the core Java plugin | Can pull runtime-only dependencies onto compile classpath. | Stick to standard rules first; extend only with justification. |
| Mistaking `implementation` for a resolvable configuration | Tries to resolve the wrong scope. | Use `compileClasspath`/`runtimeClasspath` or a proper resolvable config. |
| Forgetting `dependencies.attributesSchema` for custom matching | Rules are not registered where resolution needs them. | Apply the schema on the consumer/plugin. |
| Consumer requests a variant whose metadata the producer did not publish | Local project works, published module fails. | Configure Gradle Module Metadata publication properly. |
| Confusing secondary `classes` artifact with another module version | Debugs the wrong resolution layer. | Separate graph variant selection from artifact selection. |
| Treating capability errors as `Usage` mismatches | Tweaking attributes will not resolve module conflicts. | Diagnose capability requirements/conflicts separately. |
| Using `--refresh-dependencies` to fix a JVM mismatch | Re-fetches metadata but remains incompatible. | Adjust actual Java target, plugin, or consumer attributes. |

## 18. Designing Custom Attributes for Real Systems

An enterprise plugin might build `com.company.distribution` with values `slim`, `full`, and `offline`. Before rolling it out:

1. **Choose a stable namespace.** Avoid generic keys like `flavor`; use `com.company.distribution` to avoid ecosystem collisions.
2. **Choose the type deliberately.** `String` is simple but prone to typos. Use a custom `Named` type when you want a contract with type-safe names.
3. **Define producer semantics.** Every variant must actually provide artifacts and dependencies matching the attributes it publishes.
4. **Define consumer semantics.** If `offline` is needed, does a `slim` artifact truly satisfy it?
5. **Define compatibility from domain rules.** Relax matching only when the producer is genuinely compatible.
6. **Define disambiguation for multiple candidates.** Rules must be predictable and never invert priorities arbitrarily.
7. **Test tricky combinations.** One matching candidate, multiple candidates, missing attribute, wrong type, incompatible JVM version, capability conflict.
8. **Publish valid metadata.** If consumers fetch the module from a repository, verify variant metadata remains intact.
9. **Use Gradle TestKit or small integration builds.** Assert selected files and attributes rather than merely checking that the build does not error.
10. **Document the policy clearly.** Consumers, producers, and plugins must implement the same contract so project A does not interpret `premium` as "strictly requires more" while project B interprets it as "accepts anything."

**Avoid depending on unpublished mutable state.** If a rule reads environment state or external files to decide compatibility, the build becomes hard to reproduce and breaks configuration caching. Variant attribute values themselves should carry the exact decision data.

### When do you NOT need a custom schema?

- Standard Java Libraries with no variants beyond `apiElements`/`runtimeElements`.
- Standard Java plugin consumers with `compileClasspath`/`runtimeClasspath`.
- Differences are solely **versions** rather than component forms, e.g., `commons-lang3:3.14` vs `3.15`; that is version resolution/constraints, not custom attributes.
- Differences are **whether an optional dependency is used**, not a different variant of the same component.
- The real need is **capability conflict resolution** rather than attribute matching.

Fewer rules are usually better, because more rules make cross-ecosystem interactions harder to predict.

## 19. Comprehension Check Exercises and Answers

**Question 1.** Component `lib:1.0` has `apiElements` and `runtimeElements`. Are they two different versions?

**Answer:** No. They are two variants of the same component/version, with different purposes and dependency sets.

**Question 2.** Consumer `compileClasspath` asks for `Usage=java-api`. Producer offers `apiElements=java-api` and `runtimeElements=java-runtime`. Which is usually chosen?

**Answer:** `apiElements`, because it is the closest match for compile usage; the Java ecosystem also has compatibility rules supporting certain fallbacks when needed.

**Question 3.** Consumer runs Java 17; producer has variants targeting Java 8 and 11. Both share runtime usage and other attributes are compatible. Which version does Gradle normally prefer?

**Answer:** The variant targeting Java **11**, because both can run on 17 and JVM rules prefer the **highest compatible** version.

**Question 4.** Producer only has a variant requiring Java 21; should a Java 17 consumer force `TargetJvmVersion=17` on the producer to get past it?

**Answer:** No. Metadata must reflect real bytecode; build a compatible artifact or upgrade the runtime environment appropriately.

**Question 5.** Will naming a producer configuration `superRuntime` automatically make Gradle choose it for runtime consumers?

**Answer:** No. Names are mainly for reporting/diagnostics; matching relies on attributes and capabilities.

**Question 6.** What is the core difference between a compatibility rule and a disambiguation rule?

**Answer:** Compatibility states **which candidates are acceptable**; disambiguation chooses the **best candidate among those already accepted**.

**Question 7.** Consumer requests `gold`; producer has `basic` and `premium`. Without custom rules, does Gradle automatically understand that `gold` is higher than `premium`?

**Answer:** No. With custom String attributes, value names do not create an automatic hierarchy; you must define appropriate compatibility and disambiguation rules.

**Question 8.** If compatibility allows both basic and premium, but there is no disambiguation rule, what can happen?

**Answer:** Multiple variants are compatible, so resolution can fail with **ambiguous variants**.

**Question 9.** If zero candidates are compatible, will adding a disambiguation rule "prefer premium" fix the error?

**Answer:** No. Disambiguation only evaluates candidates remaining after compatibility filtering.

**Question 10.** Why should the consumer declare `Category.CATEGORY_ATTRIBUTE` instead of only custom `tier`?

**Answer:** To express the **component category** the consumer needs (e.g., documentation), reducing ambiguity when a producer offers libraries, platforms, and docs together.

**Question 11.** Does `implementation project(':lib')` directly name `apiElements`?

**Answer:** No. The dependency references the component, while the resolved configuration (`compileClasspath`, `runtimeClasspath`) carries attributes for Gradle to choose the variant.

**Question 12.** Can the same Gradle module provide a classes directory at compile time and a JAR at runtime?

**Answer:** Yes. Artifact selection / secondary variants can pick the appropriate output after the graph variant is selected.

**Question 13.** Are `Attribute.of('com.example.tier', String)` and `Attribute.of('com.example.tier', Integer)` equivalent?

**Answer:** No. Attributes have both a name and a **type**; producer and consumer must agree on both.

**Question 14.** In the Java 17 multi-project build in section 7, which command shows that the producer has `apiElements` and `runtimeElements`?

**Answer:** `./gradlew :lib:outgoingVariants -q`.

**Question 15.** Which command displays the attributes requested by the consumer?

**Answer:** `./gradlew :app:resolvableConfigurations -q`, then inspect `compileClasspath`/`runtimeClasspath`.

**Question 16.** Which command helps inspect a specific dependency and why it was selected?

**Answer:** `./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency lib`, substituting the dependency name if different.

**Question 17.** When publishing a custom attribute `com.company.flavor` to a Maven repository, is a POM alone guaranteed to carry full variant metadata?

**Answer:** No. Gradle Module Metadata can carry full variants/attributes/capabilities; POMs have no native equivalent model.

**Question 18.** If a module is selected but lacks the right artifact format, is fixing a graph compatibility rule guaranteed to solve it?

**Answer:** Not guaranteed. It could be an **artifact selection / secondary variants / transform** issue; inspect the error message and actual artifact attributes.

## 20. Reference Documentation

- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): component/variant model, compatibility/disambiguation algorithm, primary and secondary variants, outgoing/resolvable reports.
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): built-in JVM attributes, custom `Attribute<T>`, attribute schemas, and rule examples.
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): declarable/resolvable/consumable roles and new factory APIs.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): mandatory meaningful attributes when creating custom variants, avoiding selection by configuration name.
- [Gradle — How to Share Artifacts Between Projects](https://docs.gradle.org/current/userguide/how_to_share_outputs_between_projects.html): custom outgoing variants and producer–consumer artifacts.
- [Gradle — Artifact Transforms](https://docs.gradle.org/current/userguide/artifact_transforms.html): selecting artifacts after dependency graph resolution and converting formats by attributes.
- [Gradle — Capabilities](https://docs.gradle.org/current/userguide/component_capabilities.html): distinguishing component-provided capabilities from attributes used for variant matching.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`, `implementation`, `apiElements`, `runtimeElements`, and compile/runtime classpath differences.

**Conclusion:** The **producer** publishes variants with **attributes + artifacts + dependencies + capabilities**; the **consumer** requests attributes on a resolvable configuration; the **schema** defines how values compare; **compatibility rules** determine acceptable candidates; and **disambiguation rules** choose among them. Reading this information via `outgoingVariants`, `resolvableConfigurations`, and `dependencyInsight` is the core skill for fixing Gradle dependency selection errors without blindly forcing Java versions, configuration names, or JAR files.

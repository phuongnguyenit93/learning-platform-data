# Java Module System and key configuration points in a Gradle build

The **Java Platform Module System (JPMS)**, introduced in Java 9, adds a boundary layer on top of packages and the traditional classpath: an application can be split into **named modules**, declaring which modules read which modules, which packages are public, which packages stay internal, and which services are provided or consumed. Using JPMS properly in Gradle requires coordinating **`module-info.java`**, **Gradle dependency configurations**, selecting the **module path instead of the classpath**, application launch settings, testing strategies, and handling unmodularized libraries.

For example: an `:app` application calls a public API of a `:library`. If `:library` has `module-info.java` yet forgets to `exports` the package containing the API, `:app` may still resolve the dependency in Gradle, yet the Java compiler will **refuse access to the package**. Conversely, if a module descriptor writes `requires demo.greeter` yet Gradle fails to place that module on the **module path**, compilation will fail as well. **Gradle dependencies and JPMS readability are two distinct contract layers that must stay aligned.**

This lesson covers the mental model, `module-info.java` directives, Gradle's automatic module path inference, a **runnable three-subproject Java 17 example** (requiring no external dependencies), `application.mainModule` setup, automatic/unnamed module libraries, unit/black-box testing, module packaging, diagnostic tools, and common errors.

## 1. Before JPMS: what could the classpath do, and what did it lack?

Traditional Java applications typically run with:

```bash
java --class-path "libs/*:build/classes/java/main" demo.Main
```

The classpath separator is `:` on Unix and `;` on Windows; the example above uses Unix syntax. In traditional mode, classes on the classpath belong to the **unnamed module**. A JAR containing a `public` class can generally be referenced by any other class on the classpath (subject to Java access modifiers), with no module descriptor governing package-level exports.

JPMS adds the mechanism:

```bash
java --module-path path/to/modules --module demo.app/demo.app.Main
```

Where:

- **`--module-path`** (`-p`): location of named modules; the Java launcher reads descriptors to resolve modules and relationships.
- **`--module`** (`-m`): the module name to execute and optionally the fully qualified main class.
- **`module-info.java`**: declares module name, `requires`, `exports`, `opens`, `uses`, `provides`.
- **`java.base`**: the foundational module implicitly read by every module, so you never have to write `requires java.base;`.

The goal is not just changing `java` command syntax. JPMS provides:

1. **Strong encapsulation**: only packages explicitly exported or opened according to rules are exposed outside the module.
2. **Explicit readability**: a named module must declare the modules its code depends on.
3. **Reliable configuration**: the JVM can detect missing modules or package conflicts earlier, before running deep into runtime.
4. **Service binding**: modules explicitly declare where service providers are consumed and supplied.
5. **Optional smaller runtime images**: tools like `jlink` can assemble custom runtimes from compatible modules if the dependency graph and module types meet requirements.

**JPMS is not mandatory for every Java project.** A Java 17 application without `module-info.java` still runs normally on the classpath; Gradle's Java plugin does not automatically force every project to become a named module.

## 2. Named module, automatic module, unnamed module

| Kind | How it is formed | Stable module name? | Explicit `exports`/`requires`? | Gradle module-path inference |
| --- | --- | --- | --- | --- |
| **Explicit named module** | Source has `module-info.java`, JAR has `module-info.class` | Yes, defined by descriptor | Yes | Recognizes `module-info.class` |
| **Automatic module with manifest name** | JAR has `Automatic-Module-Name` without descriptor | Yes, specified by manifest | Automatically exports packages and reads eligible modules per JPMS | Recognizes manifest entry |
| **Plain JAR / legacy classpath library** | Neither `module-info.class` nor `Automatic-Module-Name` | On classpath: unnamed module; on module path JVM can derive an automatic name, though unreliable | No explicit descriptor | Gradle normally keeps it on the **classpath** during inference |
| **Unnamed module** | Classes/JARs placed on the classpath | No name available for `requires` | Package visibility per classpath/access rules | Result of placing libraries on the classpath |

**Frequently misunderstood detail:** The JDK can derive an automatic module name from **the JAR filename when placed manually on the module path**. However, Gradle's **`inferModulePath`** algorithm relies on reliable signals like `module-info.class` or `Automatic-Module-Name`. Therefore, a plain Maven JAR lacking those markers is **not automatically moved onto the module path by Gradle** merely because the JVM could turn it into an automatic module if forced there.

**A named module cannot `requires` an unnamed module.** If your source sits inside a named module while a dependency stays only on the classpath/unnamed module, you need a migration/adaptation strategy—not just adding `requires group.artifact;` hoping Gradle fixes it.

## 3. `module-info.java` is the module's contract

A module descriptor lives at:

```text
src/main/java/module-info.java
```

Example:

```java
module demo.catalog {
    requires java.logging;
    exports demo.catalog.api;
    opens demo.catalog.model;
}
```

Meaning:

- `module demo.catalog`: the **module name** recognized by the Java module system; not a Maven group/name or Gradle project path.
- `requires java.logging`: this module has permission to read public exported packages of `java.logging` for the Java logging API.
- `exports demo.catalog.api`: **public types** in that package are accessible at compile/runtime to other modules reading `demo.catalog`.
- `opens demo.catalog.model`: grants deep reflective access to that package under JPMS rules; distinct from exporting to the compiler.
- Packages that are neither exported nor opened can still be used by code **inside the same module**, while remaining encapsulated from external modules.

This is an **illustrative `module-info.java`**. For the compiler to accept `exports`/`opens` in a complete project, matching packages/classes must exist. The full lab in section 7 uses descriptors matching its actual sources.

### Common directives

| Directive | Mechanism | When to use |
| --- | --- | --- |
| `requires M;` | Current module reads module `M` | Internal dependency or regular dependency |
| `requires transitive M;` | Module reads `M`, and modules reading current module also implicitly read `M` | Public API exposes types from `M` |
| `requires static M;` | Requires `M` at compile time, optional at runtime | Compile-time-only types/annotations |
| `requires static transitive M;` | Compile-time-only dependency exposed to relevant consumers | Public compile-time contract |
| `exports pkg;` | Allows other modules to access public types in the package | Public Java API |
| `exports pkg to M;` | Exports package only to module `M` | Selective API for friends/specific components |
| `opens pkg;` | Grants deep reflective access to the package | Intentional serialization/ORM/DI reflection |
| `opens pkg to M;` | Opens reflection only to module `M` | Framework needing reflective field/constructor access |
| `uses api.Service;` | Module consumes service interface via `ServiceLoader` | Service consumer |
| `provides api.Service with impl.Provider;` | Module supplies provider implementation | Plugin/provider module |
| `open module M { ... }` | Grants deep reflective access to every package in the module | Temporary migration; avoid in new designs |

`exports` and `opens` address **two different needs**: one enables **normal compile-time access**, while the other enables **deep reflection**. Never open an entire module just to compile a public API.

## 4. How does Gradle configure the module path?

With the Java plugin or `java-library`, Gradle exposes the property:

```kotlin
java {
    modularity.inferModulePath.set(true)
}
```

**This value already defaults to `true` in modern Gradle versions** (since Gradle 7.0). Writing it explicitly can help for clarity or when a build previously disabled it.

Gradle moves dependency entries from the traditional classpath to the **module path** on relevant Java tasks when:

1. Inference **is not disabled** (on the Java extension or task).
2. **The source set is considered modular** — typically `src/main/java/module-info.java` is present, or an automatic-module project configured as supported by Gradle.
3. Dependency JARs/classes directories contain **`module-info.class`** or manifest **`Automatic-Module-Name`**.

Gradle then places modular dependencies on `--module-path` for `javac`, `java`, `javadoc`, and relevant JVM tasks; remaining entries stay on the classpath, keeping in mind named modules cannot read the unnamed module automatically.

### What minimal configuration do you need?

For a pure Java project (no external dependencies), you normally only need:

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

and `src/main/java/module-info.java`. There is no need to assemble `--module-path` manually by concatenating JAR paths. Gradle detects modular source sets when projects/plugins are configured properly.

If you use the `application` plugin to **run a modular application**, you also need `application.mainModule` (section 7). A project producing only a library JAR does not need `mainModule`.

### When to turn off inference?

When migrating a legacy build, using a third-party plugin managing its own module path, or diagnosing manual JPMS flags, you can use:

```kotlin
java {
    modularity.inferModulePath.set(false)
}
```

Or on a single `JavaCompile` task:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    modularity.inferModulePath.set(false)
}
```

The second snippet requires the Java plugin; `JavaCompile` is a task type from the Gradle API. **Disabling inference does not make `module-info.java` disappear**; the compiler still sees the module descriptor and can fail if dependencies are not arranged properly. This is an option for manual module-path control, not a default fix for JPMS errors.

## 5. Gradle dependency configurations and JPMS `requires` must align

For `java-library`, the typical mapping of intent is:

| `module-info.java` | `build.gradle.kts` | Why |
| --- | --- | --- |
| `requires other.module;` | `implementation(...)` | Current module needs library without propagating readability to consumers |
| `requires transitive other.module;` | `api(...)` | Public API depends on `other.module`; consumers need it to compile |
| `requires static other.module;` | `compileOnly(...)` | Needed at compile time, optional at runtime |
| `requires static transitive other.module;` | `compileOnlyApi(...)` | Public compile-time contract without forcing runtime dependency |
| Runtime service/provider unused at compile time | `runtimeOnly(...)` | Provider needed at runtime, not on compiler classpath |

**There is no strict one-to-one mapping enforced across every plugin/variant**, yet the table gives the standard Gradle guidance for Java libraries. Importantly, **Gradle does not currently verify that `requires` and dependency declarations always match**. You must keep both layers consistent yourself.

A common mistake:

```kotlin
// library/build.gradle.kts
dependencies {
    implementation(project(":contracts"))
}
```

paired with descriptor:

```java
module demo.greeter {
    requires transitive demo.contracts;
}
```

JPMS declares that consumers must read `demo.contracts`, yet Gradle's `implementation` scope keeps that dependency off the **consumer's `compileClasspath`**. The matching way to align with the public contract is `api(project(":contracts"))`.

Conversely, if you use `api(project(":contracts"))` while the descriptor says `requires demo.contracts;` without `transitive`, the consumer compiler on the module path will still report that the consuming module **does not read** `demo.contracts` when consumer code references types from it. These are two distinct errors:

- Missing Gradle API dependency exposure → missing artifact on the compile classpath/module path.
- Missing JPMS transitive readability → artifact is present on the module path, yet the consuming module lacks permission to read it.

## 6. Distinguishing module name, Gradle project path, and Maven coordinates

| Concept | Example | Where it is used |
| --- | --- | --- |
| Gradle subproject path | `:library` | `project(":library")`, `./gradlew :library:jar` |
| JPMS module name | `demo.greeter` | `module demo.greeter { ... }`, `requires demo.greeter;`, `--module demo.greeter/...` |
| Maven coordinates | `org.example:greeter:1.0` | `implementation("org.example:greeter:1.0")` for external artifacts |
| Java package | `demo.greeter.api` | `exports demo.greeter.api;`, `import demo.greeter.api.GreeterFactory;` |
| Java main class | `demo.app.Main` | `mainClass.set("demo.app.Main")` |

**These names may match, though they do not have to.** Gradle locates artifacts by project path or coordinates, whereas JPMS resolves modules by the name declared in `module-info.class` or `Automatic-Module-Name`. Writing `requires library;` merely because the subproject is `:library` fails if its descriptor declares `module demo.greeter`.

JPMS module names normally follow reverse-domain convention, such as `com.company.api`; avoid Maven artifactId hyphens inside module names.

## 7. Complete example: three Java modules with Gradle Kotlin DSL

The example comprises three subprojects, **requiring no downloads from Maven Central**:

1. **`:contracts`**: provides the `Greeter` interface in JPMS module `demo.contracts`.
2. **`:library`**: provides `GreeterFactory` with an internal implementation, in JPMS module `demo.greeter`.
3. **`:app`**: runnable Java program in JPMS module `demo.app`.

`:library` exposes **`:contracts`'s type in a public method signature**, so it must declare both:

- `api(project(":contracts"))` in Gradle.
- `requires transitive demo.contracts;` in its JPMS module descriptor.

Application `:app` only declares `requires demo.greeter;`, yet via JPMS transitive readability and Gradle's API variant, it can still use the `Greeter` interface.

### 7.1. Full directory tree

```text
jpms-gradle-demo/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/...
├── contracts/
│   ├── build.gradle.kts
│   └── src/main/java/
│       ├── module-info.java
│       └── demo/contracts/api/Greeter.java
├── library/
│   ├── build.gradle.kts
│   └── src/main/java/
│       ├── module-info.java
│       ├── demo/greeter/api/GreeterFactory.java
│       └── demo/greeter/internal/DefaultGreeter.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/
        ├── module-info.java
        └── demo/app/Main.java
```

Requirements: a Gradle Wrapper version supporting Java 17 toolchains and JPMS inference (Gradle 7+ or compatible current release), JDK 17 or configured toolchain provisioning, and an OS capable of running `./gradlew`/`gradlew.bat`. A root `build.gradle.kts` is not required for this demo.

### 7.2. File `settings.gradle.kts`

```kotlin
rootProject.name = "jpms-gradle-demo"

include("contracts", "library", "app")
```

Project paths are `:contracts`, `:library`, `:app`; module names live in each `module-info.java` and **are not Gradle paths**.

### 7.3. `contracts/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

### 7.4. `contracts/src/main/java/module-info.java`

```java
module demo.contracts {
    exports demo.contracts.api;
}
```

Module `demo.contracts` exports only `demo.contracts.api` so other modules can use its public types. `requires java.base` is omitted because JPMS reads `java.base` implicitly.

### 7.5. `contracts/src/main/java/demo/contracts/api/Greeter.java`

```java
package demo.contracts.api;

public interface Greeter {
    String greet(String name);
}
```

This is a minimal Java interface. Other modules can import it if they read `demo.contracts` and the package is exported.

### 7.6. `library/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // Public API of :library returns Greeter from :contracts.
    api(project(":contracts"))
}
```

`java-library` enables `api`. Using `implementation(project(":contracts"))` lets `:library` itself compile, yet consumer compilers will not receive `:contracts` via the API variant as needed for the public signature.

### 7.7. `library/src/main/java/module-info.java`

```java
module demo.greeter {
    requires transitive demo.contracts;

    exports demo.greeter.api;
}
```

Two design decisions here:

- `requires transitive demo.contracts`: code inside `library` reads `demo.contracts`, and modules reading `demo.greeter` also read `demo.contracts` via transitive readability.
- `exports demo.greeter.api`: public factory is accessible from other modules.

**No `exports demo.greeter.internal;`**. Code in `demo.greeter.internal` can still be used by the factory because they share the same module; consumers cannot import the internal class directly even though the class itself is declared `public`.

### 7.8. `library/src/main/java/demo/greeter/internal/DefaultGreeter.java`

```java
package demo.greeter.internal;

import demo.contracts.api.Greeter;

public final class DefaultGreeter implements Greeter {
    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

The class is declared `public` so the factory in another package **within the same module** can instantiate it. It remains outside the module's public API because package `demo.greeter.internal` is not exported.

### 7.9. `library/src/main/java/demo/greeter/api/GreeterFactory.java`

```java
package demo.greeter.api;

import demo.contracts.api.Greeter;
import demo.greeter.internal.DefaultGreeter;

public final class GreeterFactory {
    private GreeterFactory() {
    }

    public static Greeter create() {
        return new DefaultGreeter();
    }
}
```

Return type `Greeter` is a **public contract**. That is why `requires transitive demo.contracts` and `api(project(":contracts"))` must go together.

### 7.10. `app/build.gradle.kts`

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":library"))
}

application {
    // Exact JPMS module name from app/src/main/java/module-info.java.
    mainModule.set("demo.app")

    // Fully qualified Java class containing public static void main.
    mainClass.set("demo.app.Main")
}
```

`application` applies the Java plugin, creating `run` and distribution tasks. For modular apps, **both `mainModule` and `mainClass` matter**: Gradle uses them to launch `main` inside the right module via the Java launcher.

### 7.11. `app/src/main/java/module-info.java`

```java
module demo.app {
    requires demo.greeter;
}
```

You **do not need** `requires demo.contracts;` here because `demo.greeter` declared `requires transitive demo.contracts;`. However, the app still needs the `contracts` module resolved onto the module path; **Gradle's `api(project(":contracts"))`** ensures that dependency is exposed via the consumer compile variant.

### 7.12. `app/src/main/java/demo/app/Main.java`

```java
package demo.app;

import demo.contracts.api.Greeter;
import demo.greeter.api.GreeterFactory;

public final class Main {
    public static void main(String[] args) {
        Greeter greeter = GreeterFactory.create();
        System.out.println(greeter.greet("Gradle"));
    }
}
```

In `:app` source, `Greeter` comes **from module `demo.contracts`**, read transitively via `demo.greeter`. The code does not import `DefaultGreeter`, respecting the API boundary published by `:library`.

### 7.13. Running and verifying

On Linux/macOS:

```bash
./gradlew :app:compileJava --console=plain
./gradlew :app:run --quiet
```

On Windows PowerShell:

```powershell
.\gradlew.bat :app:compileJava --console=plain
.\gradlew.bat :app:run --quiet
```

With a compatible Gradle Wrapper/JDK and the files exactly as above, **stdout of Java `Main`** is:

```text
Hello, Gradle!
```

This is the only line printed by `Main.main`. The Gradle console may include its own build info, warnings, or progress depending on the environment. Do not expect total terminal output to always be a single line.

`:app:run` compiles required prerequisite projects and then launches the app via the Application plugin. **No manual `javac --module-path ...` commands are needed in the build script** because Gradle understands Java module descriptors and project dependencies.

### 7.14. Verifying module descriptors in artifacts

Run:

```bash
./gradlew :contracts:jar :library:jar :app:jar
```

Then inspect the JARs in `contracts/build/libs`, `library/build/libs`, and `app/build/libs`. You can use the JDK tool:

```bash
jar --describe-module --file library/build/libs/library.jar
```

The path `library.jar` **is exact only if the default archive name was not changed and no version suffix is set**. If the project sets `version`, the filename becomes `library-<version>.jar`. Check the actual JAR filename before running `jar --describe-module`.

The descriptor inside the JAR should list module `demo.greeter`, `requires transitive demo.contracts`, and `exports demo.greeter.api`. If the JAR lacks `module-info.class`, verify source paths and `compileJava`/packaging tasks.

## 8. Before–after experiments: why is `requires transitive` needed?

Start from the working project in section 7.

**Experiment A:** in `library/src/main/java/module-info.java`, change:

```java
requires transitive demo.contracts;
```

to:

```java
requires demo.contracts;
```

Keep `api(project(":contracts"))` in Gradle. When `:app` imports `Greeter` from `demo.contracts`, `javac` reports that package `demo.contracts.api` **is not visible** because `demo.app` does not read `demo.contracts` transitively. The dependency artifact may still be on the module path; the issue is **JPMS readability**.

The proper fix for a public API returning `Greeter` is **restoring `requires transitive demo.contracts;`**. You could also add `requires demo.contracts;` directly in `:app` if the app intentionally has a direct dependency on `contracts`, yet that does not absolve the library from exposing its public API contract cleanly to other consumers.

**Experiment B:** restore `requires transitive`, yet in `library/build.gradle.kts` change:

```kotlin
api(project(":contracts"))
```

to:

```kotlin
implementation(project(":contracts"))
```

The library can still compile, yet `:app` lacks `:contracts` on its compile module path via the API variant. That is a **Gradle dependency exposure** error. Fix it by keeping `api` since `Greeter` appears in `GreeterFactory.create()`'s public signature.

**Lesson:** `requires transitive` is a **Java module readability** rule, while `api` is a **Gradle consumer compile dependency exposure** rule. Neither replaces the other.

## 9. Boundary experiment: unexported `internal` package

In `app/src/main/java/demo/app/Main.java`, try adding the import:

```java
// Deliberately erroneous example; do not keep in the working build:
import demo.greeter.internal.DefaultGreeter;
```

Even though `DefaultGreeter` is declared `public`, package `demo.greeter.internal` is not exported by `demo.greeter`. The modular Java compiler blocks the import from `:app`.

The error message may look like:

```text
package demo.greeter.internal is not visible
(package demo.greeter.internal is declared in module
 demo.greeter, which does not export it)
```

This is an **illustrative error format**, not guaranteed character-for-character across all JDK versions. After the experiment, remove the import and restore `Main.java` from section 7.

Do not "fix" this by exporting `demo.greeter.internal` just so consumers can use it. If behavior needs to be exposed, add a public API in `demo.greeter.api`. That is JPMS's core benefit: **module-level package visibility**, rather than relying solely on the `public` class modifier.

## 10. `exports` vs. `opens`: compiler access vs. deep reflection

Java access modifiers, module exports, and module opens solve different problems.

```java
module demo.customer {
    exports demo.customer.api;
    opens demo.customer.model;
}
```

- With `exports demo.customer.api;`, consumer compilers can access **public classes** in that package if the consumer module reads `demo.customer`.
- With `opens demo.customer.model;`, frameworks using reflection (ORM, serializers, DI) get deep reflective access to fields/constructors in the package according to Java reflection rules.
- **`opens` does not allow consumers to compile regular imports** like `exports`; it serves runtime reflective access.
- `exports ... to some.module` or `opens ... to some.module` restricts access to an explicit list of named modules.

Example opening only to a framework:

```java
module demo.customer {
    requires framework.module;

    exports demo.customer.api;
    opens demo.customer.model to framework.module;
}
```

This is a **conceptual descriptor**: `framework.module` is an illustrative name, not a confirmed JDK or Maven module. Before using it for real, check the framework's actual JPMS module name, how it performs reflection, and its real module dependencies.

### Temporary reflection workarounds via JVM flags

When migrating legacy code, you may temporarily try:

```bash
java --add-opens demo.customer/demo.customer.model=ALL-UNNAMED ...
```

Or when targeting a known runner:

```kotlin
// Snippet inserted into build.gradle.kts that already applies the application plugin.
tasks.named<JavaExec>("run") {
    jvmArgs(
        "--add-opens",
        "demo.customer/demo.customer.model=ALL-UNNAMED"
    )
}
```

`JavaExec` is a Gradle task type; this example **only works if that module/package actually exists**. The `ALL-UNNAMED` target applies to code on the classpath/unnamed module. For a framework running as a named module, target the **exact module name** instead of `ALL-UNNAMED`.

**Do not treat `--add-opens` or `--add-exports` as permanent default solutions.** They weaken strong encapsulation. First fix descriptors or adjust how the framework uses reflection per its official documentation.

## 11. `uses` and `provides`: `ServiceLoader` via module descriptors

JPMS models services not only through traditional `META-INF/services`, but also via module directives:

```java
// In the consumer module calling ServiceLoader.load(Formatter.class):
module demo.app {
    requires demo.spi;
    uses demo.spi.Formatter;
}
```

```java
// In the provider module containing the implementation:
module demo.formatter.impl {
    requires demo.spi;
    provides demo.spi.Formatter
        with demo.formatter.impl.UpperFormatter;
}
```

These snippets are **illustrative**, not part of the runnable project in section 7. Real projects need the `Formatter` interface, a matching provider class, and module `demo.spi`.

Key points:

1. The **service consumer** module declares `uses ServiceType` when using module-based service loading.
2. The **provider** module declares `provides ServiceType with ImplementationClass`; the provider implementation can reside in an **unexported** package, since the module descriptor declares the binding.
3. Appropriate Gradle dependencies (often `runtimeOnly` for providers unused at compile time) must place the provider artifact/module onto the runtime module graph.
4. **Test actual service discovery**; having the JAR on the classpath/module path does not guarantee the provider is discovered if metadata or the module graph is wrong.
5. `ServiceLoader` in the Java module world differs from calling `Class.forName` manually or importing the implementation class.

### `runtimeOnly` for service providers

A consumer compiling against an SPI:

```kotlin
dependencies {
    implementation(project(":spi"))
    runtimeOnly(project(":provider"))
}
```

This is a **Gradle snippet** for SPI architecture; running it requires full source files, module descriptors, and `ServiceLoader` calls. Do not put the provider JAR into `api` just to make the service available when consumer sources never reference the implementation type.

## 12. External libraries: explicit, automatic, and legacy JARs

Real projects rarely use only the JDK and internal project modules. When adding third-party libraries, check **which JPMS metadata each version provides**.

An illustrative example following Gradle documentation:

```kotlin
dependencies {
    implementation("com.google.code.gson:gson:2.13.1")
    implementation("org.apache.commons:commons-lang3:3.10")
    implementation("commons-cli:commons-cli:1.4")
}
```

Depending on exact artifact versions:

- Gson has an **explicit module descriptor**, e.g. named `com.google.gson`.
- Commons Lang 3.10 has **`Automatic-Module-Name`**, `org.apache.commons.lang3`; Gradle handles it as an automatic module.
- Commons CLI 1.4 lacks module metadata in Gradle's example, so it stays on the classpath/unnamed module.

In a modularized module:

```java
module demo.my.library {
    requires com.google.gson;
    requires org.apache.commons.lang3;
    // Cannot requires the unnamed module from commons-cli 1.4.
}
```

This is an **illustrative descriptor** and compiles only in a project with matching packages/sources/dependencies. The library examples and versions above reflect how Gradle categorizes JAR types; **inspect module descriptors/manifests of the exact artifact versions you use** since metadata can change in newer releases.

### Why is a legacy JAR hard to use from a named module?

When Gradle leaves that JAR on the classpath, its classes reside in the **unnamed module**. An explicit named module cannot simply `requires` the unnamed module because it has no name to require. Resolution options, in order of preference:

1. **Upgrade or replace the library** with a version providing explicit `module-info.class` or manifest `Automatic-Module-Name`.
2. **Create an adapter/wrapper module** with a stable name using proper build/publish mechanisms, preserving licenses without arbitrarily tampering with original artifacts.
3. **Use an artifact transform** to inject a module descriptor if you own/control the build and understand the dependency/export consequences.
4. **Keep the legacy component on the classpath** behind a dedicated boundary if that fits your architecture; part of the app may need to run on the classpath rather than forcing every package into named modules.
5. Use narrow, thoroughly tested JVM `--add-reads`/`--add-opens` workarounds only when immediate replacement is impossible.

**Never guess a module name from a JAR filename.** A library declaring `Automatic-Module-Name` is stable unlike filename-derived names; changing versions or classifiers can alter filenames and shift derived names unexpectedly.

## 13. Giving your own unmodularized library an automatic module name

If a library you publish **is not ready to add `module-info.java`**, yet you want to give modular Gradle/JDK consumers a stable name, add a manifest entry:

```kotlin
plugins {
    `java-library`
}

tasks.named<Jar>("jar") {
    manifest {
        attributes("Automatic-Module-Name" to "demo.legacy.adapter")
    }
}
```

This is a valid minimal Kotlin DSL build file for a module with Java sources. It does not make the library an **explicit named module**: there is no `module-info.class`; the JVM treats the JAR as an **automatic module** when placed on the module path, with broader default exports/reads.

**Advantage**: chooses a stable module name so consumers can write `requires demo.legacy.adapter;`. **Limitation**: lacks strict `exports`/`opens` encapsulation of an explicit module; dependencies and compatibility still require separate attention.

Once ready to enforce strict API boundaries, introduce `module-info.java` using the exact same name published in the manifest to avoid breaking module name changes. Never put an `Automatic-Module-Name` that differs from the explicit module descriptor name in the same JAR.

## 14. Testing modular projects: white-box vs. black-box

This is one of the **most easily misunderstood areas**. According to Gradle's Java testing documentation, a source set **without its own `module-info.java`** is normally treated like a traditional Java library during compilation and test execution: dependencies can remain on the **classpath**. Thus for the default `test` source set, if you only have `src/main/java/module-info.java` and **no** `src/test/java/module-info.java`, Gradle can execute tests in **classpath/white-box** mode.

### 14.1. White-box unit tests on the classpath

Example library with JUnit 5 tests:

```kotlin
// Snippet added to library/build.gradle.kts
repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

With file **`library/src/test/java/demo/greeter/api/GreeterFactoryTest.java`**:

```java
package demo.greeter.api;

import demo.contracts.api.Greeter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreeterFactoryTest {
    @Test
    void createsGreeter() {
        Greeter greeter = GreeterFactory.create();
        assertEquals("Hello, Gradle!", greeter.greet("Gradle"));
    }
}
```

Run:

```bash
./gradlew :library:test --console=plain
```

This extension requires Maven Central to fetch JUnit. Because the test source set **has no test module descriptor**, you are testing library behavior **without necessarily verifying strong encapsulation on a JPMS runtime**. Passing unit tests do not prove the module works cleanly as a named module for external consumers.

### 14.2. Black-box integration tests

To verify JPMS boundaries faithfully, create an **independent consumer named module** as a test harness. In section 7's example, `:app` itself acts as a modular consumer verifying integration; it can import only `demo.greeter.api`, not internal classes.

Another pattern is creating an `:integration-tests` subproject or custom source set with its own `module-info.java`, `requires demo.greeter`, matching test framework dependencies, and running on the module path. This verifies exports and readability from the consumer's perspective.

**Do not assume all JUnit test frameworks automatically work cleanly on the module path simply by adding `module-info.java` to tests.** JUnit engines/launchers, test discovery, reflective access, and test task JVM arguments often need explicit configuration.

### 14.3. White-box via `--patch-module`

When tests must access internals while still executing inside a modular runtime, JPMS allows **patching test classes into the module under test**. Compiler/JVM flags may include `--patch-module`, `--add-reads`, and `--add-opens` depending on the test framework.

Gradle **does not provide a single automatic white-box module-patching preset that fits every framework**, so compile/run test flags must be designed for real requirements and verified on supported JDK/Gradle versions. Do not copy tutorial flags blindly into production without verifying target modules and paths.

### When to choose which approach?

| Test type | Are JPMS boundaries strictly enforced? | Best suited for |
| --- | --- | --- |
| Default unit tests, test sources without module descriptor | Usually no, classpath white-box | Unit testing logic, including internals |
| Named module integration test / consumer subproject | Yes, when compiled/run on module path | Verifying exports, requires, service loading |
| Module patching tests | Yes, with targeted patching/opening | Testing internals inside module under JPMS rules |

**Testing takeaway:** maintain at least one modular integration/consumer test when publishing a Java module API. Green classpath test suites alone do not prove named-module consumers will compile.

## 15. `application.mainModule` vs. `application.mainClass`

In a regular Java application project:

```kotlin
application {
    mainClass.set("demo.app.Main")
}
```

Gradle launches the app on the classpath. When the main source set is a named module, also declare the **JPMS module name**:

```kotlin
application {
    mainModule.set("demo.app")
    mainClass.set("demo.app.Main")
}
```

- `mainModule` **is not** the Gradle project name or Maven artifactId; it must match `module demo.app { ... }` in the descriptor.
- `mainClass` is the **fully qualified Java class** with the entry point.
- Gradle's Application plugin uses both to configure `run` and application distributions for modular apps per plugin capabilities.
- `java -jar app.jar` is not equivalent to `./gradlew :app:run` by default. Plain JARs may lack runtime dependencies, launchers may run on the classpath instead, and JPMS metadata must be handled explicitly.
- Gradle's Application plugin provides `installDist`, `distZip`, and `distTar`; before releasing, **test the launcher inside the real distribution**, not just `run` in development.

Example building distributions:

```bash
./gradlew :app:installDist
./gradlew :app:distZip
```

Outputs typically land in `app/build/install` and `app/build/distributions`, though exact distribution names depend on Application plugin and project archive settings.

### Module version in `module-info.class`

Gradle lets you stamp the module version via `JavaCompile` options, rather than writing a version inside `module-info.java` syntax:

```kotlin
// In build.gradle.kts with the Java plugin applied:
version = "1.2.0"

tasks.named<JavaCompile>("compileJava") {
    options.javaModuleVersion.set(provider { project.version.toString() })
}
```

This is an optional snippet; avoid pairing it with unversioned examples unless needed. `javaModuleVersion` affects module metadata generated by the compiler; **it is not** Gradle's dependency locking or version conflict resolution mechanism. In larger builds, ensure the version provider is deterministic and does not capture `Project` improperly during task execution; here task configuration wires a provider of the build version.

## 16. `jlink` and `jpackage`: not automatic just from applying the Java plugin

JPMS enables custom runtime images:

- `jlink`: links a set of named modules into a custom runtime image.
- `jpackage`: creates platform-native installers/app images.
- `jdeps`: analyzes module/package dependencies.
- `jar --describe-module`: inspects a JAR's module descriptor or automatic module metadata.

However:

- Gradle's Java/Java Library/Application plugins **do not automatically turn `build` into a `jlink` or `jpackage` pipeline**.
- You must design custom tasks or adopt supporting plugins while managing toolchains, module paths, and outputs.
- `jlink` has strict limits around automatic modules; never claim any legacy JAR can feed a runtime image just because it runs on the module path.
- Generated images are tied to OS/CPU/JDK vendor; do not treat them as universal cross-platform Java artifacts.
- Even when third-party plugins add a `jlink` task, verify compatibility and runtime behavior thoroughly.

Those topics belong to **packaging and deployment**; the first prerequisite remains getting modular compile and run right in Gradle.

## 17. Common diagnostic commands

From section 7's project:

```bash
./gradlew --version
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :library:dependencies --configuration compileClasspath
./gradlew :app:compileJava --info
./gradlew :app:run --info
./gradlew :library:jar
```

From the JDK:

```bash
java --list-modules
jar --describe-module --file library/build/libs/library.jar
```

If the JAR filename contains a version suffix, substitute the real filename. `java --list-modules` lists **modules in the runtime image**, not modules sitting in your `build` directory. `jar --describe-module` reads module metadata inside a JAR, whereas `dependencies` reports Gradle's resolved dependency graph; **none of these tools fully replaces the others**.

### Classifying errors by layer

| Command/tool | Layer it helps inspect |
| --- | --- |
| `dependencies --configuration compileClasspath` | Were the right project/external dependencies resolved for compile? |
| `dependencies --configuration runtimeClasspath` | Are runtime dependencies/providers present? |
| `compileJava --info` | Java compiler invocation, Gradle inputs, and compilation task details |
| `run --info` | `JavaExec` runtime, JVM options, and task graph |
| `jar --describe-module` | Which JPMS name and exports/requires does the JAR contain? |
| `jdeps` with matching module path | Which modules/packages does an artifact actually reference? |
| `java --show-module-resolution ...` | Which modules is runtime resolving, and from where? |
| IDE delegating run/test to Gradle | Determines whether bug lies in IDE model vs. Gradle build |

### Using `jdeps`

Conceptual example after building JARs:

```bash
jdeps --module-path contracts/build/libs:library/build/libs \
      --list-deps library/build/libs/library.jar
```

This is a **Unix example** assuming unversioned JAR names and existing module directories. On Windows, `--module-path` entries are separated by `;` instead of `:`; supply real paths and all transitive modules. `jdeps` fails if required modules are missing, so pass a complete module path when analyzing.

### Using `java --show-module-resolution`

When launching a modular application directly via `java`, you can add:

```bash
java --show-module-resolution --module-path modules \
     --module demo.app/demo.app.Main
```

This command **illustrates structure**: `modules` is a placeholder folder holding packaged modules, not a folder automatically created by the Gradle example. For section 7's Gradle project, `./gradlew :app:run --info` is easier to reproduce without manually stitching a module path.

## 18. JPMS troubleshooting table in Gradle

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `module not found: demo.greeter` | Wrong module name, JAR lacks metadata, Gradle dependency did not reach module path | Inspect `module-info.java`, project dependency, and `inferModulePath` |
| `package ... is not visible` | Module does not read dependency or package not `exports`ed | Check `requires` and `exports` in the right direction |
| `module demo.app does not read demo.contracts` | Missing `requires` or `requires transitive` on API dependency | Align descriptor with Gradle `api` |
| Public API returns `Greeter`, consumer lacks `demo.contracts` | Gradle used `implementation` instead of `api` for public dependency | Switch library dependency to `api` and preserve JPMS transitivity |
| Importing `public` class in `internal` fails to compile | Package is not `exports`ed | Access via public API; export only if truly a contract |
| `InaccessibleObjectException` during reflection | Package not `opens` to caller/module | Add narrow `opens` or configure framework; avoid opening everything |
| `Cannot access ... from unnamed module` | Named module depends on legacy library on classpath | Upgrade to modular version, wrap/transform, or revise architecture |
| `java.lang.module.FindException` | Missing module, bad descriptor, or duplicate names | Check module path, module names, and JAR metadata |
| `java.lang.module.ResolutionException` | Invalid module graph, package conflict/split package | Audit dependencies/module graph, eliminate split packages |
| `java.lang.LayerInstantiationException` | Often split packages or module layer config | Check duplicate packages and module path entries |
| Gradle `run` uses classpath despite main descriptor | Missing `application.mainModule` or altered run config | Set proper `mainModule`, check `JavaExec` invocation |
| `jar --describe-module` misses expected descriptor | `module-info.java` in wrong path, wrong `Jar` config, or stale artifact | `clean jar`, inspect source set and exact JAR |
| `java.modularity.inferModulePath` disabled | Legacy config or plugin override | Re-enable inference where appropriate; drop conflicting manual paths |
| Unit tests PASS yet modular app FAILS | Tests ran on classpath/white-box without enforcing JPMS | Add modular integration/consumer named-module tests |
| JUnit finds no tests on module path | Test launcher/engine, `opens`, patching, or module readability issue | Check Java testing docs, test runtime classpath/module flags |
| IDE disagrees with Gradle CLI | IDE module model and task delegation differ | Use Wrapper and delegate build/test to Gradle; align IDE settings |
| Two libraries contain the same package | **Split package** across named modules | Separate packages; avoid shading duplicate classes across modules |
| Plugin produces plain JAR yet Gradle doesn't treat as module | Missing `module-info.class` or manifest `Automatic-Module-Name` | Emit proper metadata; do not guess module name from JAR filename |

Errors such as `ClassNotFoundException`, `NoClassDefFoundError`, or reflection access failures **are not always caused by JPMS**; they can also stem from missing runtime dependencies, version conflicts, or packaging issues. Distinguish module path/classpath, resolved dependencies, and runtime distribution before editing code.

## 19. Workflow to migrate from a classpath project to a modular build

A practical migration plan can follow these steps:

1. **Choose boundaries based on architecture**, not merely Gradle subproject counts. One subproject can correspond to one named module; avoid stuffing multiple modules into one source set without a specialized build strategy.
2. **Audit external dependencies**: do they have `module-info.class`, `Automatic-Module-Name`, or only legacy JARs? Check exact versions in use.
3. **Design stable module names** and public packages; identify unexported internal packages.
4. **Add `src/main/java/module-info.java`** per named module with minimal `requires` and `exports`.
5. **Align Gradle scopes** with JPMS: `requires` ↔ `implementation`, `requires transitive` ↔ `api`, `requires static` ↔ `compileOnly`, `requires static transitive` ↔ `compileOnlyApi` as appropriate.
6. **Use a suitable Java toolchain** (Java 17+ per project) and keep default `inferModulePath` unless there is a clear reason to disable it.
7. **Run compile/consumer tests** in dependency order: foundational modules first, applications last; inspect compile graphs instead of constructing module paths manually.
8. **Configure `application.mainModule` and `mainClass`** for modular applications.
9. **Run black-box modular integration tests** to verify exports/readability alongside white-box unit tests.
10. **Handle reflection deliberately**, opening only necessary packages to exact framework modules.
11. **Inspect actual packaging/distributions** with `jar --describe-module`, launchers, and runtime dependencies.
12. **Keep a rollback path** in case a legacy library, annotation processor, or test framework lacks adequate module support.

### Things to avoid

- Do not add `module-info.java` to every project just for the sake of "having modules everywhere."
- Do not `exports` every package, as that forfeits most encapsulation benefits.
- Do not rely on `open module` or sweeping `--add-opens` flags as a long-term default.
- Do not guess JPMS module names from Maven artifactIds.
- Do not put every Gradle dependency into `api`; expose only public contracts.
- Do not conclude modular runtime is sound merely because unit tests on the classpath PASS.
- Do not mix multiple module descriptors inside a single `main` source set in ways the Java plugin was not designed to handle without custom config.
- Do not hardcode JAR path strings manually when Gradle module inference and project dependencies already suffice.

## 20. Self-check questions

**Question 1.** A Java Library project has `src/main/java/module-info.java`, and modern Gradle has `inferModulePath` enabled. Do you need to manually add `options.compilerArgs += "--module-path"`?

**Answer:** Usually no. Gradle detects modular source sets and places dependency entries having `module-info.class`/`Automatic-Module-Name` accordingly via module inference. Configure manually only for verified special cases.

**Question 2.** A Java project lacks `module-info.java` yet uses JDK 17. Is it already an explicit named module?

**Answer:** No. Java 17 supports JPMS without automatically making source sets explicit named modules. The project can still run on the classpath.

**Question 3.** `:library` exports `demo.greeter.api` without exporting `demo.greeter.internal`. Can `:app` import a `public` class in the internal package on the module path?

**Answer:** No. Java's `public` access modifier does not bypass module-level export restrictions.

**Question 4.** A public method in `:library` returns `demo.contracts.api.Greeter`. Why are both `requires transitive demo.contracts` and `api(project(":contracts"))` required?

**Answer:** `requires transitive` grants **JPMS readability** to consumers; `api` handles **Gradle compile dependency exposure**. Both must reflect the public contract using types from `contracts`.

**Question 5.** When do you use `opens` instead of `exports`?

**Answer:** When a framework needs **deep reflection** on a package without allowing consumer compilers to import public classes from it directly. `opens` does not replace `exports` for compile-time APIs.

**Question 6.** A third-party JAR lacks `module-info.class` and `Automatic-Module-Name`. Where does Gradle `inferModulePath` normally place it?

**Answer:** On the classpath, in the unnamed module. A named module cannot `requires` the unnamed module; use an upgrade, wrapper, transform, or migration strategy.

**Question 7.** Is `mainModule.set("demo.app")` the Gradle project path `:app`?

**Answer:** No. `demo.app` is the JPMS module name from `module-info.java`. `:app` is the Gradle subproject path.

**Question 8.** Why can a JUnit unit test PASS in Gradle even when `exports` in the production module is wrong?

**Answer:** When the test source set lacks a module descriptor, Gradle normally runs tests on the classpath in white-box mode; module encapsulation is not enforced. Add a modular integration/consumer build test.

**Question 9.** A JAR has `Automatic-Module-Name` without `module-info.class`. Is it an explicit module or an automatic module?

**Answer:** An automatic module with a stable name from the manifest; it lacks explicit `exports`/`requires` descriptors unlike an explicit module.

**Question 10.** Can `jar --describe-module` inspect a JPMS module name?

**Answer:** Yes. Run it against the built JAR. If the JAR has no descriptor yet declares a manifest automatic name, the output reports the automatic module info per the JDK.

**Question 11.** Does `java --list-modules` list every dependency JAR in `build/libs`?

**Answer:** No. It lists modules inside the active runtime image. To inspect build artifacts, check `jar --describe-module`, the module path, and Gradle dependency reports.

**Question 12.** A framework loading classes via reflection throws `InaccessibleObjectException`. What is the first step toward a proper fix?

**Answer:** Identify the exact package, module, and caller, and check if the framework supports JPMS; add a narrow `opens pkg to framework.module` where appropriate. Use `--add-opens` only as a verified workaround.

## 21. Official References

- [Gradle — Java Library Plugin: Building Modules for the Java Module System](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_modular): `module-info.java`, `requires`, module path inference, automatic/unnamed modules, JPMS/Gradle scope mapping.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `java.modularity.inferModulePath` and standard source sets/tasks.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html#sec:application_modular): configuring `mainModule` and `mainClass`, `run`, distributions.
- [Gradle — Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html#sec:java_testing_modules): classpath/white-box testing, named-module black-box tests, and module patching.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): how Gradle selects compilers/JDKs for Java tasks.
- [Oracle — Java SE 17: Modules and module declarations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7): semantics of module directives.
- [Oracle — The java Command (JDK 17)](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `--module-path`, `--module`, `--show-module-resolution`, `--add-opens`.
- [Oracle — The javac Command (JDK 17)](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): compilation modes, JPMS options, and module readability.
- [Oracle — jar Tool (JDK 17)](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html): `--describe-module` for inspecting module JAR metadata.

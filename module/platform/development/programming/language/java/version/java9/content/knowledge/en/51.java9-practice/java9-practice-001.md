# Splitting an Application into API, Implementation, and Launcher Modules (Java 9+)

## 1. Problem Statement and Target Outcome

Suppose an application needs to send greetings without hardcoding a dependency on the concrete greeting provider class. We split it into **three named modules** of the Java Platform Module System (JPMS):

- **`academy.api`:** publishes the `GreetingService` contract. Other components know which method to invoke without needing to know the concrete implementation class.
- **`academy.greeter`:** implements `GreetingService` with `VietnameseGreeter`. This module registers the service provider, yet **does not export** the package containing the implementation class.
- **`academy.app`:** depends on the API and discovers the provider at runtime using `ServiceLoader`. The app does not declare `requires academy.greeter;`.

Expected outcome: compile all three modules, run the application via the **module path**, print `Xin chào, Java!`, package them into modular JARs, and verify it still runs.

```text
                 Compile-time readability
 academy.app ------------------------------> academy.api
     |                                           ^
     | uses academy.api.GreetingService          |
     |                                           | requires academy.api
     v                                           |
 ServiceLoader  --- finds service provider ---> academy.greeter
                                                |
                                                | provides GreetingService
                                                | with VietnameseGreeter
                                                v
                                       Implemented in its own package;
                                       no need to export that package
```

Java 9 introduced **`module-info.java`, the module path, `requires`, `exports`, `uses`, `provides`, and service binding within the module graph**. These mechanisms still apply on current JDKs. This practice uses JDK 17+ as the baseline so the code and compilation commands work directly in modern projects.

### When should you split like this?

This layout suits plugins, backends with multiple providers, applications that swap implementations by environment, or libraries that need to publish a stable API. If a tiny program has only a few classes and no need for boundaries or services, splitting it into multiple modules can add build complexity without real benefit. A module is a unit of **dependency readability, packaging, and encapsulation**, not a separate JVM instance: all three modules in this example run inside the same JVM.

## 2. JPMS Keywords You Must Understand First

Each **named module** has a `module-info.java` descriptor at the root of the module source tree.

| Directive | Written in which module? | Effect |
| --- | --- | --- |
| `exports academy.api;` | `academy.api` | Exposes the API package so modules that read it can access `public` types in the package |
| `requires academy.api;` | `academy.app` and `academy.greeter` | Declares that the module needs to read `academy.api` to use the `GreetingService` interface |
| `uses academy.api.GreetingService;` | `academy.app` | Declares that the module is a **consumer** of the service; supports `ServiceLoader` and service binding |
| `provides academy.api.GreetingService with academy.greeter.VietnameseGreeter;` | `academy.greeter` | Registers the service provider class in the implementation module |
| `opens package.name;` | Only when reflection access to the package is actually needed | Allows reflective access under JPMS rules; **not needed** for this `ServiceLoader` demo |
| `requires transitive academy.api;` | Intermediate module when its consumers should also implicitly read the API | Differs from plain `requires`; **not needed** in the current three-module layout |

**Readability vs. accessibility:** Because the app has `requires academy.api`, the app module *reads* the API module. However, for `public` types in an API package to be accessible via `import`, that package must also be `exports`-ed. A class in a non-exported package of a provider can still be instantiated by `ServiceLoader` through a valid `provides` directive without the app importing it directly.

**Module path vs. classpath:** `--module-path` locates *named modules*, reads their descriptors, and resolves the module graph. Placing `module-info.java` or modular JARs on the classpath and running `java Main` follows a different model; it does not exercise JPMS boundaries as intended here.

## 3. Complete Directory Tree

Create the project `jpms-greeting-demo` as follows. Each directory directly under `src` must match the **module name**:

```text
jpms-greeting-demo/
└── src/
    ├── academy.api/
    │   ├── module-info.java
    │   └── academy/api/GreetingService.java
    ├── academy.greeter/
    │   ├── module-info.java
    │   └── academy/greeter/VietnameseGreeter.java
    └── academy.app/
        ├── module-info.java
        └── academy/app/Main.java
```

The `mods/` directory for bytecode and `dist/` directory for JARs will be created by the build commands; you do not need to create them upfront. **`academy.api` is the module name**, whereas `academy/api` is the package path matching `package academy.api;`. Do not confuse module names with package names or file names.

## 4. Writing the API Module: A Contract Unaware of Implementations

File **`src/academy.api/module-info.java`**:

```java
module academy.api {
    exports academy.api;
}
```

File **`src/academy.api/academy/api/GreetingService.java`**:

```java
package academy.api;

public interface GreetingService {
    String greet(String name);
}
```

The interface specifies the behavior of accepting `name` and returning a `String`. The API module does not import or `requires` any app or provider module, allowing implementations to be swapped without creating circular dependencies.

Design note: a public API should stay small and focused. Avoid leaking internal implementation types into `GreetingService` signatures, as that forces clients to know details outside the contract. As a library grows, API changes must consider source and binary compatibility for consuming modules.

## 5. Writing the Implementation Module: requires + provides

File **`src/academy.greeter/module-info.java`**:

```java
module academy.greeter {
    requires academy.api;

    provides academy.api.GreetingService
        with academy.greeter.VietnameseGreeter;
}
```

File **`src/academy.greeter/academy/greeter/VietnameseGreeter.java`**:

```java
package academy.greeter;

import academy.api.GreetingService;

public final class VietnameseGreeter implements GreetingService {
    @Override
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

**Why `requires`?** The provider must read the module containing the interface in order to `implements GreetingService`.

**Why `provides ... with ...`?** The module descriptor registers the *service → provider* relationship for service discovery. When a provider module declares `provides`, `ServiceLoader` can locate and instantiate the provider if the module is resolved into the appropriate layer.

**Why not `exports academy.greeter;`?** The app only needs to see the `GreetingService` interface. It does not need to import, instantiate with `new`, or even know the name `VietnameseGreeter`. Omitting `exports` on this package keeps the implementation from becoming part of the public API, though encapsulation alone does not turn a module into a security sandbox.

The provider class in this example is `public`, has a default public no-argument constructor (since no explicit constructor is declared), and implements the interface. This is the simplest form of service provider conforming to the current JDK `ServiceLoader` contract. If a provider needs external configuration, design an explicit provider factory or initialization mechanism; this demo uses a no-argument constructor for clarity.

## 6. Writing the Application Module: requires + uses + ServiceLoader

File **`src/academy.app/module-info.java`**:

```java
module academy.app {
    requires academy.api;

    uses academy.api.GreetingService;
}
```

File **`src/academy.app/academy/app/Main.java`**:

```java
package academy.app;

import academy.api.GreetingService;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        GreetingService greeting = ServiceLoader.load(GreetingService.class)
                .findFirst()
                .orElseThrow(() -> new IllegalStateException(
                        "No GreetingService implementation found"));

        System.out.println(greeting.greet("Java"));
    }
}
```

Key points:

1. The app **requires `academy.api`** because it imports and uses `GreetingService`.
2. The app **uses `academy.api.GreetingService`** because it is a named module calling `ServiceLoader.load(...)` to discover the service; omitting `uses` can trigger `ServiceConfigurationError` per the API contract.
3. The app **does not require `academy.greeter`**. The provider is an implementation choice bound at runtime.
4. `ServiceLoader.load(GreetingService.class)` discovers providers within the corresponding class loader or module layer as defined by `ServiceLoader`. `findFirst()` returns a provider if present; since this example has **only one provider**, the result is deterministic.
5. In systems with multiple providers, **do not rely on provider discovery order** to pick the primary implementation. Define an explicit selection mechanism based on configuration or metadata, validate permitted providers, and handle the zero-provider case.

`ServiceLoader` is not like `Class.forName("...VietnameseGreeter")`: the app module does not hardcode implementation class names or rely on opening internal packages for reflection. You also do not need `META-INF/services/...` files when the provider is a **named module** declaring `provides` as shown here.

## 7. Compiling All Three Modules in One Command

Open a terminal at the root of `jpms-greeting-demo`. Verify that both `javac` and `java` come from a compatible JDK:

```bash
javac -version
java -version
```

To compile all source modules, run:

```bash
javac -encoding UTF-8 --release 17 --module-source-path src -d mods --module academy.api,academy.greeter,academy.app
```

In this practice, this command runs on any JDK 17+ that supports targeting Java 17. If you are on JDK 17, `--release 17` is valid; if you are on JDK 24/25, it constrains the platform APIs and class-file version to Java 17.

Option breakdown:

| Component | Meaning |
| --- | --- |
| `-encoding UTF-8` | Reads source files containing Vietnamese text using UTF-8 |
| `--release 17` | Compiles for Java 17, covering language features, class-file target, and compatible platform APIs |
| `--module-source-path src` | Specifies `src` as the root containing source modules `academy.api`, `academy.greeter`, `academy.app` |
| `-d mods` | Writes `.class` files into output root `mods`, organized into per-module directories |
| `--module academy.api,academy.greeter,academy.app` | Instructs the compiler to compile these modules from the module source path; this is a list of **module names** |

Once complete, verify the output:

```text
mods/
├── academy.api/
│   ├── module-info.class
│   └── academy/api/GreetingService.class
├── academy.greeter/
│   ├── module-info.class
│   └── academy/greeter/VietnameseGreeter.class
└── academy.app/
    ├── module-info.class
    └── academy/app/Main.class
```

Each `mods/<module>` directory is an **exploded module** containing a compiled descriptor. This represents the bytecode of three modules, not three separate JVMs or three OS processes.

## 8. Launching the Application with JPMS

Run from the **project root directory**:

```bash
java --module-path mods --module academy.app/academy.app.Main
```

Output:

```text
Xin chào, Java!
```

The format for `--module` (`-m`) is `module-name/fully.qualified.MainClass`. Here the app launches as a **named module**; Java reads the descriptors from `mods` and resolves the module graph.

Notice something important: the app does not `requires academy.greeter`; it only `uses GreetingService`. When launched via the standard `java` launcher with the provider module present and observable on the module path, **service binding** adds the provider module to the resolved graph so `ServiceLoader` can find it. In this example, this is verified runtime behavior: the provider from `academy.greeter` is loaded and prints the greeting.

You can inspect module resolution rather than guessing what happened:

```bash
java --show-module-resolution --module-path mods --module academy.app/academy.app.Main
```

This command prints additional resolution and binding details, so stdout contains **multiple lines that depend on the JDK version and module graph**; the application output line at the end remains `Xin chào, Java!`. Do not treat the exact order or formatting of those diagnostic log lines as a stable API.

### What happens if the provider is missing?

Suppose a distribution contains only `academy.api` and `academy.app`, **without `academy.greeter`** or any other compatible provider on the runtime module path or layer. Both the app and API modules still resolve because the app does not directly require the implementation module, yet `ServiceLoader.findFirst()` finds no provider; this example explicitly throws `IllegalStateException("No GreetingService implementation found")`.

This shows why API dependencies and **deployment** dependencies differ. An app may have no source-level dependency on a provider, yet the release distribution must still ship the right implementation. In practice, verify before deployment that the runtime image or module path includes an approved provider module.

## 9. Packaging into Modular JARs

Use the `jar` tool included with the JDK. The following commands run after `javac` and assume `mods` contains all compiled `.class` files:

```bash
mkdir dist
jar --create --file dist/academy.api.jar -C mods/academy.api .
jar --create --file dist/academy.greeter.jar -C mods/academy.greeter .
jar --create --file dist/academy.app.jar --main-class academy.app.Main -C mods/academy.app .
```

`mkdir dist` works in POSIX terminals; PowerShell also has an equivalent `mkdir dist` command. If the directory already exists, skip creating it or use the appropriate command to ensure it exists. After packaging:

```text
dist/
├── academy.api.jar
├── academy.greeter.jar
└── academy.app.jar
```

`jar --create` packages the compiled modules into JARs; because each JAR contains `module-info.class`, they are **explicit modular JARs**, not automatic modules. `--main-class academy.app.Main` records the entry point inside the app JAR's module descriptor, allowing execution by **module name alone**:

```bash
java --module-path dist --module academy.app
```

Stdout:

```text
Xin chào, Java!
```

This command has been tested with all three modular JARs. If `--main-class` was omitted during packaging, launch with the fully qualified class name: `java --module-path dist --module academy.app/academy.app.Main`.

Use `jar --describe-module` to verify the packaged descriptors:

```bash
jar --describe-module --file dist/academy.api.jar
jar --describe-module --file dist/academy.greeter.jar
jar --describe-module --file dist/academy.app.jar
```

The output will show:

- `academy.api`: `exports academy.api`;
- `academy.greeter`: `requires academy.api` and `provides academy.api.GreetingService with academy.greeter.VietnameseGreeter`;
- `academy.app`: `requires academy.api`, `uses academy.api.GreetingService`, and `main-class academy.app.Main`.

Lines such as `requires java.base mandated` indicate the implicit mandatory dependency on the base platform module, not an error. Absolute JAR paths and the ordering of some lines vary by environment; verify the essential directives.

## 10. Why Doesn't the App Module Need to Require the Implementation Module?

If the app wrote:

```java
module academy.app {
    requires academy.api;
    requires academy.greeter;
}
```

then the application explicitly names the implementation module in its descriptor. That can be intentional when an app genuinely uses an implementation directly, but it **reduces the ability to swap providers independently**. In the service-based design, the app writes:

```java
module academy.app {
    requires academy.api;
    uses academy.api.GreetingService;
}
```

and the provider advertises itself:

```java
module academy.greeter {
    requires academy.api;
    provides academy.api.GreetingService
            with academy.greeter.VietnameseGreeter;
}
```

Using `provides` does not turn the provider into a library that the app can import at will. The `GreetingService` interface remains the sole communication contract. This decoupling pays off when adding a second provider or switching implementations without modifying application code.

**Control point:** because the provider is selected at runtime, application distribution must validate which providers are allowed and how to select one if multiple are present. `ServiceLoader.findFirst()` works for a single-provider demo; with multiple providers, never use the first discovered item as a business or security policy.

### When you do not need ServiceLoader

When an app **intentionally depends on one known implementation** and has no need for plugins or replaceability, declaring `requires academy.greeter` and exporting the required package can be simpler, though that establishes a direct dependency model. Both models are valid for different needs. Do not add `uses`/`provides` merely because a project has `module-info.java`; use them only when you want *service-based discovery*.

## 11. Extension: Compiling Modules Individually and Build Dependencies

In multi-module projects, build tools typically compile the API first and implementations/apps afterward. When module sources live in separate projects, the general workflow is:

1. Compile `academy.api` first to produce the API bytecode and module descriptor.
2. Place the compiled API module on the **compiler module path** when building `academy.greeter` and `academy.app`.
3. Package each modular JAR independently and place them on the runtime module path according to the target distribution.

Key point: `requires academy.api` in the descriptor and `--module-path` on the compile command complement each other. One defines the **module relationship**, while the other tells the toolchain **where to find the module**. Do not assume `requires` automatically downloads dependencies from Maven Central or configures libraries; Gradle or Maven (if used) must still declare dependencies and build configuration separately.

This practice chooses **multi-module compilation in a single command** so you do not depend on a build tool and can directly observe `--module-source-path` in action. In real projects, Gradle/Maven can orchestrate compilation, packaging, and testing, while you remain responsible for keeping module descriptors, module paths, and service provider packaging accurate.

## 12. Runtime Images and Service Binding at Release Time

Some systems build a **custom runtime image** with `jlink` or package installers with `jpackage`. This is distinct from building JARs:

- `javac` produces class files.
- `jar` creates modular JARs.
- `java --module-path ... --module ...` runs modules using the installed JDK.
- `jlink` creates a custom runtime image containing a selected set of modules.
- `jpackage` packages an application into an installable/runnable distribution, which may include a runtime image.

For service-based systems like this example, note that **provider modules may lie outside the normal `requires` transitive closure**. Under current behavior, `jlink` does not perform service binding unless instructed; `--bind-services` pulls in observable providers for declared services. Alternatively, pass `--add-modules` to explicitly list the required provider modules. Never assume that because a service works on a full JDK, a custom runtime image automatically includes its providers.

An important recent change: **starting in JDK 25, `jpackage` no longer includes service binding in its runtime image by default**; when needed, pass the `jlink` option via `--jlink-options --bind-services` (while keeping any other desired jlink options). Because this behavior is **currently in effect**, test the actual packaged image on the target release JDK. Avoid blindly enabling every provider if your product should ship only approved implementations.

Before deployment, verify at minimum that: the app launches via the actual module path or runtime image; the provider is discoverable; all libraries and module dependencies match; filesystem permissions and runtime configs are valid; and missing-provider errors report clearly.

## 13. Common Errors and Diagnostics

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `module not found: academy.api` | Compiling/running the app module without the API module on the module path or module source path | Check `mods`/`dist`, `module-info.class`, and `--module-path` directory |
| `package academy.api is not visible` | Missing `requires academy.api` or missing `exports academy.api` | Fix the relevant module descriptor; verify the interface is `public` |
| Compiler reports `module not found on module source path` | Wrong `src/<module-name>/module-info.java` or module name mismatches directory name | Align directory names, module descriptors, and `--module-source-path src` |
| `ServiceConfigurationError` while loading service | Named app module is missing `uses`, or provider configuration is invalid | Declare `uses` in the app; declare `provides ... with ...` and a valid provider class in the implementation |
| `No GreetingService implementation found` | Provider JAR/module is missing from the runtime path or was not resolved/bound; no provider exists | Check provider packaging, module resolution, and runtime image contents |
| `ClassNotFoundException` / `Could not find or load main class` | Launched via classpath instead of module entry point, or wrong package/class name | Use `java --module-path ... --module academy.app/academy.app.Main` |
| Provider compiles, yet is missing when running a packaged image | Runtime image excludes the provider module | Configure `jlink --bind-services` or `--add-modules` explicitly; inspect image contents |
| Two providers exist and greeting changes unpredictably | Using `findFirst()` and relying on discovery order | Design explicit provider selection, handle multiple or missing providers |
| `jar --describe-module` omits `provides`/`uses` | `module-info.class` was not packaged properly | Package compiled bytecode from the modular build and inspect descriptors before release |
| Merging all classes into one JAR and renaming it “modular” | Loses module boundaries, descriptors, and per-module dependency graphs | Preserve module boundaries or intentionally redesign the module graph |

To isolate issues, inspect in order: **source descriptors → compiler output → modular JAR descriptors → runtime module resolution → service lookup**. Do not work around module path, `requires`, or `uses` mistakes by converting everything to `open module ...` or scattering `--add-opens` flags.

## 14. Practice Exercises and Self-Check Questions

1. Why does `academy.app` need `requires academy.api` while not needing `requires academy.greeter` in the `ServiceLoader` example?
2. Would removing `exports academy.api` from the API module cause a readability error or an accessibility error?
3. If you remove `uses academy.api.GreetingService` from the app, what can happen when calling `ServiceLoader.load`?
4. If you remove `provides ... with ...` from the implementation, can `ServiceLoader` still discover the provider via its module descriptor?
5. Why does `academy.greeter` need `requires academy.api` even though the app does not need `requires academy.greeter`?
6. Where do `mods/academy.greeter/module-info.class` and `dist/academy.greeter.jar` store service provider metadata?
7. Remove `academy.greeter.jar` from the runtime module path, predict the output or error, then put it back and compare.
8. Replace `VietnameseGreeter` with another provider inside the implementation module; do you need to change the API/app or only the implementation and distribution?
9. When multiple providers exist, why should `findFirst()` not serve as the business rule for selecting a provider?
10. Why might a custom runtime image lack a provider even when the same app works fine on a full JDK?

### Extension Exercise

Add another implementation module, such as `academy.greeter.english`, declaring `provides academy.api.GreetingService with ...EnglishGreeter;`. Keep the API and app decoupled. To control selection, replace `findFirst()` with provider selection driven by **metadata or an identifier designed into the API**, handling missing or duplicate identifiers cleanly; never use `ServiceLoader` iteration order as selection criteria. Test both a single-provider distribution and a multi-provider distribution.

**Key takeaway:** the API module defines the *contract* via `exports`; the implementation module registers *how* via `provides`; the app module declares *what service it needs* via `uses` and loads it with `ServiceLoader`. `javac --module-source-path` builds named modules, `jar` packages descriptors, and `java --module-path --module` launches against the module graph. Independent implementation swapping requires getting both **module boundaries** and **runtime distribution** right.

## Applicable Official Documentation

- [Java SE 25 — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): `uses`, `provides`, module providers, discovery, and service loading.
- [Java SE 25 — ModuleDescriptor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleDescriptor.html): module directives and descriptors.
- [Java SE 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--module`, `--release`, `-d`.
- [Java SE 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `--module`, `--show-module-resolution`.
- [Java SE 25 — jar](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): modular JARs, `--main-class`, `--describe-module`.
- [Dev.java — Creating Runtime and Application Images with jlink](https://dev.java/learn/jlink/): service binding in custom runtime images.
- [Java SE 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): `jpackage` service binding changes starting in JDK 25.

# Selecting Root Modules, Module Path, and Services to Include in an Image

> **Version scope — November 29, 2026.** This lesson belongs to the **Runtime Image Linking** chapter of the Java 24 module. [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) was introduced in **JDK 24** and remains relevant on current JDKs, though **allowing direct linking from the runtime image depends on the configuration used when the vendor built the JDK**; not every distribution omits the `jmods` directory. This guide prioritizes the official `jlink` tool and JPMS mechanisms on **JDK 25 LTS and later**, avoiding legacy instructions like `--compress=2` in JDK 27 (use `--compress=zip-6` instead). `--enable-preview` is not needed to create a runtime image.

## 1. The Problem: Creating a Minimal Image That Still Runs Correctly

A full JDK includes many standard modules, tool modules, and resources that not every application needs. For applications organized under the **Java Platform Module System (JPMS)**, `jlink` can assemble **the root modules you select and all required dependencies** into a dedicated runtime image. If you include the application modules in the image, it also becomes a self-contained **application image** holding both the runtime and application code.

The goal is not solely reducing size. An image missing a module may **start normally yet fail when reaching a specific execution branch**, especially when the application uses `ServiceLoader`, reflection, JDBC drivers, charsets, locales, logging providers, or dynamically loaded plugins.

After this lesson, you will be able to:

1. Distinguish **root modules**, **dependency closure**, **module path**, and **service provider modules**.
2. Know when to use `--add-modules demo.app`, when to use `--add-modules demo.app,demo.provider`, and when to use `--bind-services`.
3. Discover providers via `jlink --suggest-providers`, cross-checking results against `uses`/`provides ... with` and `ServiceLoader`.
4. Choose a valid module path for `jlink` on JDK builds **either with `jmods` or capable of linking directly from the runtime image** via JEP 493.
5. Build three runnable images from a Java 25+ example, inspect which modules are packaged, and test behavior with and without providers.
6. Understand platform limits, optional modules, automatic modules, `jpackage` on JDK 25+, and a safe image update workflow.

## 2. Key Concepts Before Running `jlink`

### 2.1. Root Modules and Dependency Closure

The command:

```bash
jlink --module-path mods --add-modules demo.app --output image-app
```

instructs `jlink` to:

- Take `demo.app` as the **root module**.
- From `requires` declarations in module descriptors, find the dependent modules needing resolution, then continue **recursively** until obtaining the **transitive dependency closure**.
- Include the resolved modules in the image along with the required runtime parts, such as `java.base`.

`--add-modules` **does not** mean packaging only the single listed module. Modules in the `requires` closure are still added. Conversely, **a module that merely provides an implementation for a service might not lie in the `requires` closure**, and thus will not appear automatically in the image unless explicitly specified or included via service binding.

Example diagram:

```text
--add-modules demo.app
      │
      ├── requires demo.spi
      │         └── requires java.base (implicit)
      └── uses demo.spi.GreetingService
                │
                └── DOES NOT automatically imply requires demo.provider

module demo.provider:
      requires demo.spi
      provides demo.spi.GreetingService
          with demo.provider.VietnameseGreeting
```

**Do not** add `demo.provider` to `requires` just for service discovery: consumers should normally depend on the **SPI/contract** via `requires`, while implementations are discovered via `ServiceLoader`. If choosing a fixed provider when building the image, you can add the **provider module** itself to `jlink`'s root list.

### 2.2. Module Path — Where the Tool Searches for Modules

`--module-path` (short form `-p`) points to **locations containing observable modules**. `jlink` can read:

- **Modular JARs** containing `module-info.class`.
- **JMODs** if the JDK/library is distributed as `.jmod`.
- **Exploded module directories** after compilation, e.g., `mods/demo.app/` containing `module-info.class` and class files.

`jlink` **does not support including automatic modules in an image**. A JAR lacking `module-info.class` can be placed on the module path by the `java` launcher to become an automatic module at normal runtime, but **cannot be linked directly** by `jlink` as an explicit named module. For such libraries, locate a modular release, create a proper descriptor, or change packaging strategy; do not treat renaming a JAR as sufficient.

**Do not confuse the two flags:** `--module-path mods` is **where to search**; `--add-modules demo.app` is **the module name to resolve**. Directories on the module path do not automatically become root modules.

### 2.3. Service Binding Is an Independent Decision

JPMS pattern:

```java
// Consumer module-info.java
uses demo.spi.GreetingService;

// Provider module-info.java
provides demo.spi.GreetingService
        with demo.provider.VietnameseGreeting;
```

- `uses` declares that the consumer uses a **service type**.
- `provides ... with` declares one or more corresponding implementation classes.
- `ServiceLoader.load(GreetingService.class)` looks up providers **within the resolved module configuration**.
- According to JDK 25/27 `jlink` documentation, **by default `jlink` does not perform service binding**. Providers that **are not `requires` dependencies** may be absent.
- `--bind-services` requests service binding (conceptually matching `Configuration.resolveAndBind`), pulling in matching provider modules and their dependencies.

There is no rule that **every** service provider must be packaged: the right criterion is **which providers are actually required by the product**.

## 3. Decision Table: Choosing Roots, Module Path, and Services

| Scenario | Roots | Module path | Service strategy |
|---|---|---|---|
| App uses only modules declared via `requires`, no external SPI providers | `demo.app` | `mods` + JDK module source | `--bind-services` not needed. |
| App uses one specific SPI implementation | `demo.app,demo.provider` | Contains `demo.app`, `demo.spi`, and `demo.provider` | **Add the provider explicitly** for a predictable image. |
| App needs all providers available at link time | `demo.app` | Contains **all desired provider modules** | Use `--bind-services`, then inspect the actual list since JDK providers may also be pulled in. |
| App uses JDBC drivers/JCA providers/charsets or plugins via `ServiceLoader` | App + specific providers | Place provider modules on module path | Prefer testing `--suggest-providers` and testing actual features. |
| App uses `requires static X` | App, add `X` when optional feature is needed | Contains `X` if linking it | `requires static` does not force `jlink` to add `X` unless it is a root or resolved for another reason. |
| Library is a non-modular JAR/automatic module | Cannot be added directly as root | Needs explicit modular module | Modularize or choose `jpackage` with a dedicated runtime and application classpath. |

`--bind-services` **does not** "add everything on the module path." It only adds provider modules relevant to services used in the currently resolved graph, and continues processing services from newly added modules according to module resolver rules. Even so, on a full JDK with many built-in providers, the result can be significantly larger than an image with explicitly chosen roots.

## 4. JEP 493: Why Can JDK 24 Omit the `jmods` Directory?

Before JEP 493 was implemented, a common JDK distribution contained both:

```text
JDK/
├── bin/java, bin/jlink, ...
├── lib/modules            # active runtime image
└── jmods/*.jmod           # packaged modules for jlink
```

**JEP 493** allows a vendor to build the JDK in a mode where `jlink` can **obtain JDK modules directly from the runtime image itself**, rather than forcing a **duplicate copy in JMOD format**. When a vendor chooses this mode, the distribution can **omit `jmods/`** while `jlink` continues working.

Check on the **JDK actually in use**, instead of guessing from version numbers:

```bash
java -version
jlink --version
jlink --help
```

The end of `jlink --help` output on builds with support will display a line similar to:

```text
Capabilities:
    Linking from run-time image enabled
```

Other builds may report `disabled` and use `$JAVA_HOME/jmods` as before. **JEP 493 was introduced in JDK 24, but must be enabled when BUILDING the JDK; it is not a runtime flag enabled on every JDK.** For example, Eclipse Temurin 24 enabled this capability in their distribution, while presence/absence of `jmods` must still be checked per specific distribution.

**Consequences for module path:**

- If the JDK supports **linking from runtime image**, JDK modules can be taken directly from the current runtime; typically only `--module-path mods` is needed for **application modules**.
- If the JDK uses **packaged JMODs**, `jlink` documentation notes `$JAVA_HOME/jmods` as the default/appended path when `java.base` is not in `--module-path`; you can specify that directory explicitly when needed.
- **Do not write scripts requiring `$JAVA_HOME/jmods` to exist** on all JDK 25+ installations, as many distributions are JMOD-less per JEP 493.
- If attempting to **cross-link an image for another OS/CPU**, the build host's current runtime image does not contain native runtime components of the target platform; you need JMODs published **specifically for the target platform** and matching the exact compatible build/version.

### Limitations of Runtime-Image Linking

JEP 493 carries a specific restriction: when linking from a runtime image without packaged JMODs, you cannot create a new image containing `jdk.jlink` to continue running `jlink` in **multi-hop** fashion. In some cases `--bind-services` can pull in `jdk.jlink` via JDK providers, causing linking to fail on this type of JDK. When encountering that situation, **select the required provider modules as explicit roots** and avoid overly broad service binding.

**Do not confuse JEP 493's goal:** it **reduces the source JDK distribution size** by avoiding duplicated JMOD data. How much **smaller the application image** becomes is still governed by the **root modules, service providers, resources, and `jlink` plugins**, not simply by JEP 493.

## 5. Hands-On Example: A Three-Module Application Using `ServiceLoader`

This example uses **three explicit named modules**, no frameworks, and no preview features:

| Module | Role | Module descriptor |
|---|---|---|
| `demo.spi` | Defines the `GreetingService` service contract. | `exports demo.spi;` |
| `demo.provider` | Provides a Vietnamese greeting implementation. | `requires demo.spi; provides ... with ...;` |
| `demo.app` | Calls `ServiceLoader` to discover implementations. | `requires demo.spi; uses demo.spi.GreetingService;` |

Create the directory tree inside **a separate study folder** on your machine:

```text
runtime-link-lab/
├── src/
│   ├── demo.spi/
│   │   ├── module-info.java
│   │   └── demo/spi/GreetingService.java
│   ├── demo.provider/
│   │   ├── module-info.java
│   │   └── demo/provider/VietnameseGreeting.java
│   └── demo.app/
│       ├── module-info.java
│       └── demo/app/Main.java
└── mods/                     # created after compilation
```

### 5.1. SPI: `demo.spi`

**`src/demo.spi/module-info.java`**

```java
module demo.spi {
    exports demo.spi;
}
```

**`src/demo.spi/demo/spi/GreetingService.java`**

```java
package demo.spi;

public interface GreetingService {
    String greet(String name);
}
```

`exports demo.spi` allows other modules to read the public `GreetingService` type. It **does not** require including the provider module in the image.

### 5.2. Provider: `demo.provider`

**`src/demo.provider/module-info.java`**

```java
module demo.provider {
    requires demo.spi;
    provides demo.spi.GreetingService
            with demo.provider.VietnameseGreeting;
}
```

**`src/demo.provider/demo/provider/VietnameseGreeting.java`**

```java
package demo.provider;

import demo.spi.GreetingService;

public final class VietnameseGreeting implements GreetingService {
    public VietnameseGreeting() { }

    @Override
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

Worth noting: `demo.provider` **does not need `exports demo.provider`** just for service loading to work. The `provides ... with` module descriptor publishes the implementation via the service mechanism. The consumer only knows the interface and does not need to depend directly on the implementation.

### 5.3. Consumer: `demo.app`

**`src/demo.app/module-info.java`**

```java
module demo.app {
    requires demo.spi;
    uses demo.spi.GreetingService;
}
```

**`src/demo.app/demo/app/Main.java`**

```java
package demo.app;

import demo.spi.GreetingService;
import java.util.List;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        List<GreetingService> services =
                ServiceLoader.load(GreetingService.class)
                        .stream()
                        .map(provider -> provider.get())
                        .toList();

        System.out.println("Provider count: " + services.size());
        for (GreetingService service : services) {
            System.out.println(service.greet("Lan"));
        }
    }
}
```

The application **does not throw an error when providers are missing**. Printing `Provider count: 0` makes the difference between linking strategies clear. In real products, if a provider is **mandatory**, check `services.isEmpty()` and fail startup cleanly instead of continuing with a non-functional service.

### 5.4. Compiling and Checking the Module Graph

Inside `runtime-link-lab/`, open a terminal with **JDK 25 LTS or later**:

```bash
java -version
javac -version
jlink --version

javac --release 25 --module-source-path src -d mods \
      --module demo.spi,demo.provider,demo.app

java --module-path mods --module demo.app/demo.app.Main
```

In **PowerShell**, do not use `\` for line continuation like Bash:

```powershell
java -version
javac -version
jlink --version

javac --release 25 --module-source-path src -d mods --module demo.spi,demo.provider,demo.app
java --module-path mods --module demo.app/demo.app.Main
```

With regular `java`, the module resolver can **bind service providers** from observable modules on the module path, so when `demo.provider` is in `mods`, you may see:

```text
Provider count: 1
Xin chào, Lan!
```

**Do not use the result of `java --module-path mods ...` to conclude that `jlink` automatically includes providers.** The Java launcher and `jlink` have **different default service-binding behaviors**. We will verify the difference using three images in the next section.

### 5.5. Checking Dependencies Before Linking

To list module dependencies, you can use:

```bash
jdeps --module-path mods --module demo.app --print-module-deps
```

The primary output depends on `demo.spi` and `java.base`. However, **`jdeps` is a static dependency analysis tool** and does not infer every dependency discovered dynamically via reflection, `ServiceLoader`, or framework-generated code. Therefore, cross-check **`uses`/`provides`, `ServiceLoader`, and feature tests**.

To verify that the descriptor was written properly by the compiler:

```bash
java --describe-module demo.app
```

Note: the command above only finds modules already observable by the launcher; if `demo.app` only resides in `mods`, you must add `--module-path mods`:

```bash
java --module-path mods --describe-module demo.app
```

Check the `uses demo.spi.GreetingService` entry, and similarly run `java --module-path mods --describe-module demo.provider` to see `provides`. If the consumer's `module-info.java` lacks `uses`, `ServiceLoader.load(...)` may throw `ServiceConfigurationError` even when the provider is present in the image.

## 6. Three Ways to Link: No Provider, Specific Provider, or All Providers

All commands below run **from the `runtime-link-lab/` directory** after `mods/` exists. They use a minimal module path layout suitable when `jlink` can take JDK modules from JMODs or the runtime image as supported by the distribution.

### 6.1. Image A — Selecting Only Root `demo.app`

```bash
jlink --module-path mods \
      --add-modules demo.app \
      --launcher app=demo.app/demo.app.Main \
      --output image-no-provider
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app --launcher app=demo.app/demo.app.Main --output image-no-provider
```

Test run:

**Bash (Linux/macOS):**

```bash
./image-no-provider/bin/java --list-modules
./image-no-provider/bin/java --module demo.app/demo.app.Main
```

**PowerShell (Windows):**

```powershell
.\image-no-provider\bin\java.exe --list-modules
.\image-no-provider\bin\java.exe --module demo.app/demo.app.Main
```

Expected application output:

```text
Provider count: 0
```

This is a **valid image**: `demo.app` and `demo.spi` are inside the image, but `demo.provider` is **not** a root, is not in the `requires` closure, and `jlink` does not bind services by default. `--launcher` creates a launcher command (`image-no-provider/bin/app` on Unix, corresponding launcher script on Windows), though we use `java --module` in these checks to avoid OS-specific launcher path differences.

If you see `demo.provider` in `--list-modules` at this step, recheck the root list, module graph, and image output: **`jlink` should not silently include this provider just because `uses` is present**.

### 6.2. Image B — Adding a Specific Provider Root

```bash
jlink --module-path mods \
      --add-modules demo.app,demo.provider \
      --launcher app=demo.app/demo.app.Main \
      --output image-explicit-provider
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app,demo.provider --launcher app=demo.app/demo.app.Main --output image-explicit-provider
```

Run:

```bash
./image-explicit-provider/bin/java --module demo.app/demo.app.Main
./image-explicit-provider/bin/java --list-modules
```

PowerShell:

```powershell
.\image-explicit-provider\bin\java.exe --module demo.app/demo.app.Main
.\image-explicit-provider\bin\java.exe --list-modules
```

Application output:

```text
Provider count: 1
Xin chào, Lan!
```

Image B **precisely controls** adding `demo.provider` (along with its `requires` dependencies). This is typically the right choice when an application requires a fixed provider, especially on a JEP 493 JDK **without JMODs** where you want to avoid overly broad service binding accidentally pulling in other JDK tools.

### 6.3. Image C — Adding Providers via `--bind-services`

```bash
jlink --module-path mods \
      --add-modules demo.app \
      --bind-services \
      --launcher app=demo.app/demo.app.Main \
      --output image-bound-services
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app --bind-services --launcher app=demo.app/demo.app.Main --output image-bound-services
```

Before trying this, read the **JEP 493 limitation in Section 4** carefully: if your JDK is linking directly from its runtime image and `--bind-services` pulls in the `jdk.jlink` module, the command may **fail with a message about `jdk.jlink`**. That is a documented limitation, not a reason to delete business providers or arbitrarily drop in mismatched JMODs. When hitting that error, **fall back to Image B**, i.e., specify the needed providers explicitly.

If creating Image C succeeds, run:

```bash
./image-bound-services/bin/java --module demo.app/demo.app.Main
./image-bound-services/bin/java --list-modules
```

PowerShell:

```powershell
.\image-bound-services\bin\java.exe --module demo.app/demo.app.Main
.\image-bound-services\bin\java.exe --list-modules
```

Demo output when `demo.provider` is bound:

```text
Provider count: 1
Xin chào, Lan!
```

**Do not assume Image C only contains the three modules of the example.** Services used by JDK modules in the graph can pull in additional providers, such as `jdk.charsets` or security providers. Image C being **larger** than Image B is not a bug if the graph resolved extra providers.

## 7. Discovering Providers Before Deciding to Link

Do not guess a provider module's name merely from the implementation package. **Inspect module metadata** to decide:

```bash
jlink --module-path mods --suggest-providers demo.spi.GreetingService
```

On typical JDKs/builds supporting this feature, the output lists modules that **`provides demo.spi.GreetingService`**, which in this example is `demo.provider`. The `--suggest-providers` command **only lists suggestions** and does not automatically add providers to the output image. This command is useful for built-in JDK SPIs as well, for example:

```bash
jlink --suggest-providers java.security.Provider
```

On current JDKs, you may receive numerous suggestions such as cryptography, authentication, naming, or smart-card modules, depending on the distribution. **Do not blindly include all of them in the image**: select only the providers your application actually needs and is permitted to distribute.

### Checking Producer/Consumer via Descriptors

To inspect JPMS declarations before linking:

```bash
java --module-path mods --describe-module demo.app
java --module-path mods --describe-module demo.provider
```

You should see, respectively:

```text
# Abbreviated, not full JDK dependency output:
demo.app:
    requires demo.spi
    uses demo.spi.GreetingService

demo.provider:
    requires demo.spi
    provides demo.spi.GreetingService with demo.provider.VietnameseGreeting
```

**Takeaways when selecting modules:**

- No `uses` in consumer → review descriptor and `ServiceLoader` call site.
- No `provides` or invalid implementation → `--bind-services` **cannot fix** the implementation automatically.
- Provider only sits in a plain JAR on an external classpath → you cannot expect `jlink` to pull it in as a named module.
- If plugins must be installable **after** shipping the image, the application can remain extensible via an external module path at launch, provided distribution, trust policy, and startup are designed appropriately; this **differs** from a self-contained image bundling all providers.

### Service Discovery Is Not Class Reflection

`ServiceLoader` uses structured service declarations. By contrast, code like:

```java
Class.forName("com.vendor.DriverImpl");
```

can load classes by string name in ways `jdeps` cannot deduce. `--bind-services` **does not** automatically bring every reflection-discovered class into the image. If an application also uses reflection, dynamic proxies, plugins, or resource lookups, verify the corresponding modules through **actual testing**, not just the `requires` list.

## 8. When Selecting Root Modules, Also Consider Optional Modules

### `requires`, `requires transitive`, and `requires static`

Suppose module `demo.app` has:

```java
module demo.app {
    requires demo.spi;
    uses demo.spi.GreetingService;
}
```

`jlink` resolves `demo.spi` because it is a regular dependency. For more complex descriptors:

| JPMS declaration | Resolution relationship | With `jlink` |
|---|---|---|
| `requires X;` | Current module reads `X`. | `X` is in the dependency closure and must be observable. |
| `requires transitive X;` | Current module reads `X`; readability extends to modules depending on the current module. | `X` remains in the closure; `transitive` governs readability, not service binding. |
| `requires static X;` | Dependency needed only at compile time; may not be resolved at runtime. | If a runtime feature needs `X`, **explicitly add `X` as a root** or include it in the graph for another reason. |
| `uses Service;` | Registers a service consumption point. | **Does not guarantee providers** are packaged when `jlink` does not bind services. |
| `provides Service with Impl;` | Registers a provider supplied by this module. | Provider takes effect when the **provider module is resolved in the image**. |

**The `requires static` trap:** with libraries using compiler plugins, annotation processors, or optional runtime plugins, code may compile cleanly yet runtime features may be absent if the module is not included in the image. Adding `--bind-services` does not resolve all `requires static` dependencies; verify each feature individually.

### Do Not Choose `ALL-MODULE-PATH` to Build a Small Image

`--add-modules ALL-MODULE-PATH` is unsuitable for minimal images because it can pull **too many modules** into the output. Starting in **JDK 24**, per Oracle release notes, using the `ALL-MODULE-PATH` token **requires** specifying `--module-path` explicitly, unlike some older usages. Even so, this lesson prioritizes **specific roots** and measuring the actual graph; do not treat `ALL-MODULE-PATH` as a standard build recipe.

Similarly, `--limit-modules` restricts the **universe of observable modules**; it is not an automatic analyzer that selects enough modules for every branch of your program. Setting too narrow a limit can cause needed modules/services to vanish or fail resolution. Start with proper roots and module path; only tune limits once a comprehensive test suite is in place.

## 9. Verifying the Three Images via Module Lists and Functionality

After linking succeeds, compare:

| Check | Image A: `image-no-provider` | Image B: `image-explicit-provider` | Image C: `image-bound-services` |
|---|---|---|---|
| Has `demo.app` | **Yes** | **Yes** | **Yes**, if linking succeeded |
| Has `demo.spi` | **Yes**, via `requires` | **Yes** | **Yes** |
| Has `demo.provider` | **No** | **Yes**, as root | **Yes**, via `--bind-services` |
| `ServiceLoader` finds implementations | 0 | 1 | 1 |
| May pull in extra JDK service providers | Does not auto-bind | Does not auto-bind | **May include many** |
| Identical size across all machines? | No | No | No |

To check specific modules without relying on `grep`/`findstr`, simply inspect the full `--list-modules` output:

```bash
./image-no-provider/bin/java --list-modules
./image-explicit-provider/bin/java --list-modules
./image-bound-services/bin/java --list-modules
```

Skip the last command if Image C was not created. `--list-modules` only reflects **the list of modules inside the image**; it does not prove all runtime or reflective paths work.

### What Must Be Checked at Minimum?

1. **Main module and dependencies present:** `demo.app`, `demo.spi`, `java.base` exist.
2. **Required provider present:** `demo.provider` is present in Image B or C, and absent in Image A.
3. **Application runs:** produces the expected message and provider count.
4. **Infrequently used code paths:** test SPIs, JDBC/crypto/charset/locale, or other plugins used by the app.
5. **Failure by design:** an image without a provider should report or behave clearly rather than silently losing critical functionality.
6. **Synchronized with builds:** rebuild the image when upgrading the JDK or dependencies; do not let an old image run new module code absent from the graph.

If a framework uses a provider and `--list-modules` shows that provider present yet `ServiceLoader` still fails to find it, check **`uses`/`provides`, module layers, class loaders, and whether the client queries the exact service type**. A module's presence in the image does not guarantee every service contract is properly registered.

## 10. Optimizing Size Without Losing Functionality

Only after proving the graph/modules/services are correct should you consider stripping unneeded resources:

```bash
# Syntax compatible with current JDK 27 jlink:
jlink --module-path mods \
      --add-modules demo.app,demo.provider \
      --no-header-files --no-man-pages \
      --strip-debug --compress=zip-6 \
      --launcher app=demo.app/demo.app.Main \
      --output image-optimized
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app,demo.provider --no-header-files --no-man-pages --strip-debug --compress=zip-6 --launcher app=demo.app/demo.app.Main --output image-optimized
```

**Version note:** `--compress=zip-6` is the syntax documented in **JDK 27**; JDK 25 LTS documentation still describes legacy levels `0`, `1`, and `2`. For a guide usable across **JDK 25+**, you may **omit `--compress` entirely** and enable compression only after checking `jlink --help` on the exact JDK running. Do not use `--compress=2` as a "current standard" example for JDK 27 because it is marked deprecated.

Trade-offs of each option:

- `--no-header-files` / `--no-man-pages`: usually safe for deployment runtimes that do not use C/C++ API headers or system man pages.
- `--strip-debug`: strips debug information from the image; assess impact on stack traces, diagnostics, or tools needing debug symbols.
- `--compress`: saves disk space, but can affect CPU when loading resources; measure **cold start and footprint** rather than size alone.
- `--include-locales=vi,en`: only meaningful when adding `jdk.localedata` as a root; test number, date, and time formatting with actual locales.

Example selecting specific locales:

```bash
jlink --module-path mods \
      --add-modules demo.app,demo.provider,jdk.localedata \
      --include-locales=vi,en \
      --output image-with-locales
```

Adding `jdk.localedata` **is an explicit additional root module decision**, because you cannot expect `java.base` to pull in all needed locale data via `requires`.

**Do not compare sizes between Image A and Image C as a universal savings figure.** JDK vendors, OS, CPU, GC/runtime settings, modules, and compression all affect size. Measure the actual image on the exact target.

## 11. Relation to `jpackage` When Deploying Applications

`jlink` builds a runtime/application image directly from the module graph. `jpackage` helps produce an **app image or installer package** with a platform-appropriate launcher, file layout, and metadata. It also **invokes `jlink`** to generate the runtime if no runtime image is provided.

A notable current change: **starting in JDK 25**, `jpackage` **no longer automatically service-binds** providers when creating a runtime image. For applications using SPIs, do not rely on `jpackage`'s behavior from older JDKs.

Example using this lesson's modules:

```bash
jpackage --type app-image --name GreetingApp \
         --module-path mods \
         --module demo.app/demo.app.Main \
         --add-modules demo.provider \
         --dest dist
```

On PowerShell:

```powershell
jpackage --type app-image --name GreetingApp --module-path mods --module demo.app/demo.app.Main --add-modules demo.provider --dest dist
```

Specifying `--add-modules demo.provider` here tells `jpackage` which provider to include in the runtime. If broad service binding is desired, Oracle documentation illustrates:

```bash
# Illustrative option example, not recommended by default:
jpackage --type app-image --name GreetingApp \
         --module-path mods \
         --module demo.app/demo.app.Main \
         --jlink-options --bind-services \
         --dest dist
```

**Consideration:** if `--jlink-options` is passed to `jpackage`, your custom values replace **`jpackage`'s default `jlink` options** (such as stripping debug/headers/man pages). Specify all options actually needed, and evaluate the `jdk.jlink` risk if using a JDK with JEP 493 runtime-image linking. For products needing only specific providers, **explicitly adding roots** is easier to control.

**`jlink` images and `jpackage` bundles serve different purposes:** a `jlink` runtime image runs on its own via `bin/java` or a generated launcher; `jpackage` handles OS-standard application distribution and can produce native installers. Neither tool compiles all bytecode into native machine code in the sense of GraalVM Native Image.

## 12. Common Mistakes When Selecting Modules

| Symptom | Possible cause | Resolution |
|---|---|---|
| `Module demo.app not found` | `demo.app` not on `--module-path`; wrong path; compilation did not produce `module-info.class`. | Check `mods/demo.app` and the `javac --module-source-path` invocation. |
| `Module demo.spi not found, required by demo.app` | Missing dependency module on module path; JAR placed in wrong directory. | Add `demo.spi` to `mods` or the corresponding modular JAR. |
| `jlink` reports it cannot process an automatic module | Dependency JAR lacks an explicit descriptor. | Modularize the dependency, pick a JPMS-supporting release, or change packaging strategy; do not try to force `jlink` to link an automatic module. |
| Image runs yet `ServiceLoader` finds 0 providers | Provider root not added, services not bound, or provider not registered. | Check `uses`/`provides`, use `--suggest-providers`, add provider root, and test. |
| `--bind-services` makes the image very large | Service binding pulls in many JDK providers and dependencies. | Add only truly needed providers to `--add-modules`. |
| Linking fails due to `jdk.jlink` on a JMOD-less JDK | JEP 493 runtime-image linking does not support re-including `jdk.jlink` in the generated image. | Limit broad service binding; specify explicit roots. |
| Script reports `$JAVA_HOME/jmods` not found | Vendor released a JDK capable of direct runtime-image linking, omitting `jmods`. | Check `jlink --help`; let `jlink` use runtime modules instead of forcing a nonexistent path. |
| `ALL-MODULE-PATH` rejected when `--module-path` is missing | JDK 24+ requires specifying module path explicitly with this token. | Use explicit roots, or specify module path if `ALL-MODULE-PATH` is genuinely needed. |
| `--compress=2` triggers deprecation warning | JDK 27 moved to `zip-0 ... zip-9`. | Use the new syntax per the JDK's `jlink --help`, or omit the option to use default. |
| Image runs on build machine but fails on another OS | Image contains JVM, native libs, and launchers for a **specific platform**. | Build the image for the target OS/architecture; cross-linking requires matching target JMODs. |
| Updated code but forgot to rebuild image | Image already contains the older module version; external `--module-path` may be shadowed by system modules inside the image. | Build a new image with the application release; verify `bin/java --list-modules` and functionality. |

### Which Diagnostic Commands to Run?

```bash
java -version
jlink --help
java --module-path mods --describe-module demo.app
java --module-path mods --describe-module demo.provider
jlink --module-path mods --suggest-providers demo.spi.GreetingService

# After linking:
./image-explicit-provider/bin/java --list-modules
./image-explicit-provider/bin/java --module demo.app/demo.app.Main
```

**Windows note:** the last two commands require `.\image-explicit-provider\bin\java.exe` in PowerShell. Do not run the system-wide `java` and assume you tested the custom runtime: you must invoke **the exact executable inside the image**.

## 13. Safe Deployment and Testing Checklist

1. **Record baseline:** JDK version, vendor, OS, CPU architecture, `--add-modules` list, `--module-path`, and `Linking from run-time image enabled/disabled` status.
2. **Verify descriptors:** `requires`, `requires static`, `uses`, `provides`, explicit modules, and dependencies present on the module path.
3. **Select minimal roots:** main module plus modules strictly required at runtime, including actually used providers and optional dependencies.
4. **Choose service binding intentionally:** if enabling `--bind-services`, audit the list of added modules; if disabled, directly verify providers added as roots.
5. **Create a fresh image:** use a nonexistent `--output` directory; do not overwrite a running image. Add `--launcher` if a startup shortcut is desired.
6. **Run using the runtime inside the image:** `image/bin/java --list-modules`, `image/bin/java --module ...`, or the launcher created by `jlink`.
7. **Test features:** SPI, reflection, database drivers, security providers, locale/charset, networking, logging, and branches untouched by simple smoke tests.
8. **Measure size and startup:** compare on the same JDK/build and same machine; control compression options. Do not trade away critical functionality for an unmeasured MB number.
9. **Manage artifacts:** integrate the image into the release pipeline with digest/version; when the JDK releases patches or dependencies change, **rebuild and test the image**. The application team owns keeping the custom runtime image updated.
10. **Assess security/operations:** minimal images still need JDK and native library security patches; lacking diagnostic tool modules may impact operations and needs planning.

### Exercises with Suggested Answers

1. **Why does Image A have `demo.spi` but not `demo.provider`?** Because `requires demo.spi` forces SPI resolution; `uses` is not equivalent to `requires demo.provider`, and `jlink` does not service-bind by default.
2. **If you only want one specific implementation, choose Image B or C?** Usually **B**, because explicitly specifying the provider avoids pulling in unneeded modules.
3. **How do you verify `demo.provider` is actually in the image?** Run `image/bin/java --list-modules` and then execute the `ServiceLoader` path in the app.
4. **Can a JDK omit the `jmods` directory starting in JDK 24?** Yes, if the vendor built it with **JEP 493** support; verify via `jlink --help`, rather than guessing from the JDK version number.
5. **Does `--bind-services` replace `requires`?** No; it adds providers based on service usage, whereas `requires` governs readability and dependencies.

## 14. Additional Practice Questions

1. An application requires `java.sql` and a JDBC driver providing `java.sql.Driver`. Identify the API module, provider module, and roots to include in the image without enabling global `--bind-services`.
2. Suppose you add `demo.provider.en` and `demo.provider.vi`. If users should choose a language at runtime, which roots will you add and how will you test `ServiceLoader`?
3. A library module declares `requires static com.vendor.feature` and uses it when a feature flag is enabled. Why might static analysis be insufficient to determine the final image?
4. If `jlink --help` says `Linking from run-time image enabled` and `$JAVA_HOME/jmods` does not exist, how do you link Image B?
5. A JDK with runtime-image linking fails with an error about `jdk.jlink` when running `--bind-services`. How would you re-select root/provider modules?
6. Why is `--module-path mods` not synonymous with `--add-modules ALL-MODULE-PATH`? Why should `ALL-MODULE-PATH` be avoided for minimal images?
7. Why cannot an image linked for Linux x64 run directly on Windows x64, even though all `.class` files are written in Java?
8. If `jpackage` on JDK 25+ creates an image missing a JDBC provider that appeared automatically on an older JDK, how do you investigate and fix it?
9. What happens if you edit `demo.provider` after linking Image B and only update files inside `mods/`? Explain why a new image must be built.
10. If size optimization is needed on JDK 27, compare an image with `--compress=zip-6` against one without compression; which measurements matter besides disk size?

## 15. Official Sources and Reference Documentation

- [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): goal of reducing JMOD data duplication, JDK build-time enablement conditions, and runtime-image linking restrictions.
- [Oracle — `jlink`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): `--module-path`, `--add-modules`, `--bind-services`, `--suggest-providers`, `--launcher`, compression, and current options.
- [Oracle — `jlink`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): `jlink` syntax on JDK 25 LTS and option differences compared to JDK 27.
- [Dev.java — Creating Runtime and Application Images with JLink](https://dev.java/learn/organizing/jlink/): explains root modules, default service binding, automatic modules, launchers, and OS-specific images.
- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): change requiring `--module-path` when using `ALL-MODULE-PATH` starting in JDK 24.
- [Eclipse Adoptium — JEP 493 enabled in Eclipse Temurin 24](https://adoptium.net/en-GB/news/2025/03/eclipse-temurin-jdk24-JEP493-enabled): vendor build example without JMODs, checking capability, and `jdk.jlink` limitation when using service binding.
- [Oracle — Packaging Overview, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): starting in JDK 25, `jpackage` no longer auto-binds services; how to add providers and use `--jlink-options --bind-services` when needed.
- [Oracle — `ServiceLoader` API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): principles of service providers and loading services in named modules.
- [Oracle — `jdeps` tool, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): static module dependency analysis, helpful for picking roots but not a substitute for runtime testing.
- [Oracle — `java` launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `--module`, `--list-modules`, and launching named modules.

**Remember:** To build a correct runtime image, choose **root modules** with `--add-modules`, let `jlink` pull in `requires` dependencies, and supply a **module path** containing observable modules. **Service providers** are an independent choice: add provider modules explicitly for a controlled image, or use `--bind-services` after understanding graph expansion. **JEP 493** lets some JDK 24+ distributions link from their own runtime image without needing a `jmods` directory, yet it does not change module-selection rules or the need to test the linked image.

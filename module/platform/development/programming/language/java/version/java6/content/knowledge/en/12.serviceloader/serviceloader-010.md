# Integrating Native Java SPI with Modern Project Module Structures

## 1. Objectives and scope

**Java Service Provider Interface (SPI)** lets a program choose implementations against an interface or abstract class without importing or instantiating each implementation directly. The standard mechanism provided by the JDK includes:

- **Service contract:** the shared type known to the consumer, e.g., `TextTransformer`.
- **Service provider:** a class implementing the contract, e.g., `UppercaseTransformer`.
- **Provider registration:** a `META-INF/services/<fully-qualified service name>` file in classpath JARs, or `provides ... with ...` in a named module's `module-info.java`.
- **Discovery:** `ServiceLoader.load(ServiceType.class)`, then iterating providers on demand.

**Native SPI is still used in modern Java.** What changed in Java 9 is that the JPMS module system added service declarations via `uses` and `provides`, while real-world projects also organize builds into Gradle/Maven modules. This lesson focuses on placing contracts, providers, and consumers into modules with clear responsibilities, packaging them properly, running on Java 17+, and avoiding confusion between classpath and module path.

After this lesson, you will be able to:
1. Distinguish **Gradle/Maven modules**, **JPMS named modules**, and **JARs on the classpath**.
2. Design boundaries `service-api` → `service-provider` and `app`, without letting the app depend directly on implementations.
3. Integrate SPI with `META-INF/services` for the classpath and `uses`/`provides` for JPMS.
4. Run a multi-project Gradle example where the provider is a **runtime-only** dependency.
5. Inspect artifacts/runtime, handle missing or duplicate providers, and decide when `ClassLoader` or `ModuleLayer` is needed.

## 2. Three concepts of "module" that are not synonymous

| Concept | Example | What does it govern? |
| --- | --- | --- |
| **Gradle subproject / Maven module** | `:service-api`, `:service-provider`, `:app` | How sources, builds, dependencies, tests, JARs, and versions are split. |
| **JPMS named module** | `module demo.spi { ... }` in `module-info.java` | Module identity in the JVM; `requires`, `exports`, `uses`, `provides`, and access encapsulation. |
| **Classpath / unnamed module** | JARs on `-cp` or the runtime classpath | Classes not described as JPMS named modules; SPI registration normally goes through `META-INF/services` resources. |

A Gradle subproject **does not automatically become a JPMS named module**. To be an explicit named module, it needs `module-info.java` compiled into `module-info.class` and must be packaged/run via the appropriate module path.

Conversely, a Gradle multi-project build can still run completely on the classpath and use SPI with `META-INF/services`. This mechanism remains JDK-supported; **it is not obsolete knowledge**. Add JPMS only when the project genuinely needs runtime Java module boundaries, modular JAR distribution, or runtime images.

## 3. Recommended module architecture

Suppose an application has multiple text transformations. Design three modules:

```text
                     (compile contract)
  +---------------------+         +---------------------+
  | app                 | ------> | service-api         |
  | module demo.app     |         | module demo.spi     |
  | uses TextTransformer|         | public interface    |
  +---------------------+         +---------------------+
           |                                 ^
           | runtimeOnly provider            | compile contract
           v                                 |
  +---------------------+                    |
  | service-provider    | -------------------+
  | module demo.provider|
  | provides ... with...|
  +---------------------+
```

**Boundary semantics:**
- `service-api` holds stable interfaces and only types shared by consumer and provider. It does not depend on implementations.
- `service-provider` depends on `service-api`, implements business logic, and registers providers. Exporting the implementation package is unnecessary when running as a named module.
- `app` depends on `service-api` to compile and declares `uses`. Providers are supplied at **runtime** without adding `requires demo.provider` to the app's `module-info.java`.
- Independent provider modules can be added without modifying implementation-lookup code in the app; when multiple providers exist, the consumer needs a selection policy.

**Two different dependency edges:** `implementation project(':service-api')` in Gradle describes build-time artifacts; `requires demo.spi` in `module-info.java` describes modules read during JPMS compilation/execution. Keep both declarations consistent. `runtimeOnly project(':service-provider')` puts the provider JAR on the runtime path without letting the app import implementations.

## 4. Multi-project Gradle + JPMS example on Java 17+

This example uses **Gradle Groovy DSL**, Java 17+, and the JDK `ServiceLoader` API, requiring no external application libraries. In real projects with a Gradle Wrapper, use `./gradlew` or `gradlew.bat`; without a wrapper, use an installed compatible Gradle version.

### 4.1. Directory layout

```text
spi-demo/
  settings.gradle
  build.gradle
  service-api/
    src/main/java/
      module-info.java
      demo/spi/TextTransformer.java
  service-provider/
    build.gradle
    src/main/java/
      module-info.java
      demo/provider/UppercaseTransformer.java
    src/main/resources/
      META-INF/services/demo.spi.TextTransformer
  app/
    build.gradle
    src/main/java/
      module-info.java
      demo/app/Main.java
```

The `META-INF/services/...` resource in the provider module is **optional for JPMS**, yet included here so the same artifact can also run with classpath-style SPI. It serves its own role and does not replace `module-info.java` in the JPMS example.

### 4.2. Subproject declarations and Java configuration

`settings.gradle`:

```groovy
rootProject.name = 'spi-demo'
include 'service-api', 'service-provider', 'app'
```

Root `build.gradle`:

```groovy
subprojects {
    apply plugin: 'java'

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(17)
        }
        modularity.inferModulePath = true
    }
}
```

This configuration applies the Java plugin to all three subprojects, so `service-api` needs no separate `build.gradle` in this minimal example. `modularity.inferModulePath` instructs Gradle to classify dependencies carrying module info so source sets with `module-info.java` use the module path. Java toolchains pick a consistent compilation JDK. Modern Gradle versions natively support Java modules; when using builds with custom convention plugins, put equivalent settings inside the convention instead of repeating them arbitrarily.

### 4.3. service-api: defining only the public contract

`service-api/src/main/java/module-info.java`:

```java
module demo.spi {
    exports demo.spi;
}
```

`service-api/src/main/java/demo/spi/TextTransformer.java`:

```java
package demo.spi;

public interface TextTransformer {
    String id();
    String transform(String text);
}
```

`exports demo.spi` grants consumer and provider modules access to `TextTransformer`. If the API includes types from external modules, you may need `requires`/`requires transitive` accordingly; this example uses only `java.base` types, so `requires java.base` is not needed.

### 4.4. service-provider: implementing and publishing the provider

`service-provider/build.gradle`:

```groovy
dependencies {
    implementation project(':service-api')
}
```

`service-provider/src/main/java/module-info.java`:

```java
module demo.provider {
    requires demo.spi;
    provides demo.spi.TextTransformer
        with demo.provider.UppercaseTransformer;
}
```

`service-provider/src/main/java/demo/provider/UppercaseTransformer.java`:

```java
package demo.provider;

import demo.spi.TextTransformer;
import java.util.Locale;

public final class UppercaseTransformer implements TextTransformer {
    public UppercaseTransformer() {
    }

    @Override
    public String id() {
        return "uppercase";
    }

    @Override
    public String transform(String text) {
        return text.toUpperCase(Locale.ROOT);
    }
}
```

Because the module declares `provides ... with ...`, `ServiceLoader` can locate the provider without the consumer importing `demo.provider.UppercaseTransformer`. The `demo.provider` package **does not need to be exported**: the module system grants the required permission to instantiate the provider through the service mechanism. The provider declared here is a public class with a public no-argument constructor, compatible with the classpath mechanism as well.

### 4.5. app: knowing only the interface, declaring uses

`app/build.gradle`:

```groovy
apply plugin: 'application'

dependencies {
    implementation project(':service-api')
    runtimeOnly project(':service-provider')
}

application {
    mainModule = 'demo.app'
    mainClass = 'demo.app.Main'

    // Explicitly resolve the provider module when running the example.
    applicationDefaultJvmArgs = ['--add-modules=demo.provider']
}
```

`runtimeOnly` is deliberate: the app needs the API at compile time, yet does not need to compile directly against provider classes. `--add-modules=demo.provider` ensures the demo resolves the provider from the module path into the boot module layer; it **does not mean** the app needs `requires demo.provider`. In a runtime that binds provider modules via service/module resolution, forcing `--add-modules` may be unnecessary; verify in practice when building an image or distribution.

`app/src/main/java/module-info.java`:

```java
module demo.app {
    requires demo.spi;
    uses demo.spi.TextTransformer;
}
```

**Do not omit `uses`:** a named module calling `ServiceLoader.load(TextTransformer.class)` must declare the service it uses. Missing `uses` causes a configuration error during loading. `requires demo.spi` is for reading the interface; `uses demo.spi.TextTransformer` declares the intent to discover providers.

`app/src/main/java/demo/app/Main.java`:

```java
package demo.app;

import demo.spi.TextTransformer;
import java.util.List;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        List<TextTransformer> matches =
                ServiceLoader.load(TextTransformer.class)
                        .stream()
                        .map(ServiceLoader.Provider::get)
                        .filter(p -> "uppercase".equals(p.id()))
                        .toList();

        if (matches.size() != 1) {
            throw new IllegalStateException(
                    "Expected exactly one uppercase provider; found "
                            + matches.size());
        }

        TextTransformer selected = matches.get(0);
        System.out.println("provider=" + selected.id());
        System.out.println("result=" + selected.transform("Java SPI"));
    }
}
```

`toList()` exists since Java 16 and works on Java 17+. The consumer uses `ServiceLoader` to obtain providers; the example selects by `id()` and checks for **exactly one** match to avoid relying on provider order as plugins grow. `ServiceConfigurationError` can still arise during iteration if a registered provider is invalid.

### 4.6. Classpath SPI registration so the artifact also runs traditionally

Create the file at the **exact path** `service-provider/src/main/resources/META-INF/services/demo.spi.TextTransformer` with contents:

```text
demo.provider.UppercaseTransformer
```

This is a **UTF-8 text resource**, and the file name must be the fully qualified name of the service interface. By default, Gradle's Java plugin includes files under `src/main/resources` in the JAR while preserving `META-INF/services/...`.

- When the provider is on the **classpath/unnamed module**, `ServiceLoader` reads this service-configuration resource.
- When the provider is in an **explicit named module** on the module path, `provides ... with ...` in `module-info.class` is the primary registration; duplicate declarations in a service file for the same provider are ignored, avoiding double loading.
- Only add `META-INF/services` to a JAR if you genuinely support classpath execution. Never add the file just to "enable" JPMS: `provides` is the declaration for named modules.

For classpath-mode providers, the registered class must be public, implement the service, and have a public no-argument constructor; the `public static provider()` factory mechanism applies only to providers in appropriate named modules, not as a constructor substitute for classpath registration.

### 4.7. Running and expected output

From the `spi-demo` directory, with a Gradle Wrapper:

```bash
./gradlew :app:run --console=plain
```

On Windows PowerShell/CMD, run the equivalent:

```powershell
.\gradlew.bat :app:run --console=plain
```

If the project has no Wrapper and Gradle is installed, use `gradle :app:run --console=plain`.

The two stdout lines printed by the **Java program** (Gradle also prints task/build output):

```text
provider=uppercase
result=JAVA SPI
```

Execution flow:
1. Gradle compiles `demo.spi`, `demo.provider`, and `demo.app`, separating JARs/classes per subproject.
2. The app runs as named module `demo.app` and is resolved together with `demo.provider` in the runtime module layer.
3. `ServiceLoader.load(TextTransformer.class)` discovers provider metadata from JPMS `provides` (and any other visible providers), then instantiates on demand during traversal.
4. The app verifies exactly one provider with `id="uppercase"`; `"Java SPI"` is transformed into `"JAVA SPI"`.

If another provider with `id="uppercase"` is added at runtime, the example explicitly throws an error instead of arbitrarily picking one. In larger projects, you can design a registry with unique keys, explicit priorities, or fail-fast checks per business constraints.

## 5. When a project does not use JPMS: applying native SPI on the classpath

Many modern Java systems are structured into multiple Gradle subprojects or Maven modules **without declaring `module-info.java`**. They still use standard SPI:

```text
api.jar            -> demo.spi.TextTransformer
provider.jar       -> demo.provider.UppercaseTransformer
                      META-INF/services/demo.spi.TextTransformer
app.jar            -> ServiceLoader.load(TextTransformer.class)
runtime classpath  -> api.jar + provider.jar + app.jar
```

Integration steps:
1. Put the service interface in the API module and implementations in provider modules.
2. Build the app depending on the API at compile time, adding providers only at runtime. In Gradle, use `runtimeOnly project(':service-provider')`.
3. Package `META-INF/services/<FQCN>` inside the provider JAR with provider FQCNs.
4. Ensure the runtime classpath has the interface, provider, and resource file; call `ServiceLoader.load(...)` from the consumer.
5. Run smoke tests verifying at least one provider or the exact count/keys required by business rules.

With Maven, the mindset is identical: separate API/provider/consumer artifacts and declare provider dependencies with runtime scope where appropriate. **A Maven module name in a reactor does not automatically become a JPMS module name.**

If you decide to migrate to JPMS, add `module-info.java` with `exports`/`requires`/`uses`/`provides`, then verify the module path and actual access rules. You do not necessarily have to convert all third-party libraries at once if they are not yet named-module compatible; evaluate each dependency and packaging mechanism.

## 6. ClassLoader, ModuleLayer, and discovery scope

In a typical classpath environment:

```java
ServiceLoader<TextTransformer> byContext =
        ServiceLoader.load(TextTransformer.class);
```

The single-argument overload uses the **Thread Context ClassLoader (TCCL)** as its starting point. This helps plugins/containers, yet may differ from the loader that defined `TextTransformer`. In applications with dedicated plugin loaders, pass it explicitly:

```java
ClassLoader pluginLoader = /* class loader managed by the plugin system */;
ServiceLoader<TextTransformer> explicit =
        ServiceLoader.load(TextTransformer.class, pluginLoader);
```

Both snippets are **API examples**; `pluginLoader` must be supplied by your system. The class loader must see both the service contract and the provider with matching runtime identity. If host and plugin each hold separate copies of `demo.spi.TextTransformer` in different loaders, Java treats them as two distinct types and the provider fails with `not a subtype`.

If a plugin system constructs multiple **named modules in a dedicated ModuleLayer**, discover by layer:

```java
ServiceLoader<TextTransformer> inLayer =
        ServiceLoader.load(pluginLayer, TextTransformer.class);
```

This snippet assumes `pluginLayer` is already a valid `ModuleLayer`. This overload searches providers in named modules of that layer and parent layers; it **does not scan classpath unnamed modules**. Never assume one Gradle subproject corresponds to one `ModuleLayer`: layers are a runtime concept, resolved and defined explicitly.

When temporarily swapping TCCL for code using default SPI, always restore it in `finally`:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    ServiceLoader<TextTransformer> loader =
            ServiceLoader.load(TextTransformer.class);
    // Use loader strictly within the established context scope.
} finally {
    thread.setContextClassLoader(previous);
}
```

This is also a snippet inside a method that already has `pluginLoader`. Never leave a modified TCCL in a thread pool, as later requests could pick the wrong provider or retain references to unloaded class loaders.

## 7. Inspecting build artifacts and runtime

Checking that sources look right is not enough: most SPI issues surface after **packaging** and running in a real runtime.

### 7.1. Inspecting named modules

Build the JARs (when the project has a Wrapper):

```bash
./gradlew :service-api:jar :service-provider:jar :app:jar
```

Inspect the provider JAR's module descriptor with `jar --describe-module --file <JAR-path>`; an illustrative command when no custom `version`/`archiveBaseName` is set:

```bash
jar --describe-module --file service-provider/build/libs/service-provider.jar
```

You should see module `demo.provider` and the declaration `provides demo.spi.TextTransformer with demo.provider.UppercaseTransformer`. Actual JAR names may include a version; check the exact file name in the build directory before running.

Inspect classpath resources (if classpath mode is supported):

```bash
jar --list --file service-provider/build/libs/service-provider.jar
```

The listing must contain `META-INF/services/demo.spi.TextTransformer` and `demo/provider/UppercaseTransformer.class`. This shows default paths; depending on the build, artifact names may vary.

### 7.2. Integration checklist

| Inspection layer | Question |
| --- | --- |
| Contract | Do consumer and provider use **one** service type, same package, and same runtime class identity? |
| Gradle/Maven dependencies | Does consumer compile against API; is provider in **runtime** without being hardcoded as a compile dependency? |
| JPMS descriptors | Does `demo.spi` have `exports`; does app have `requires` and `uses`; does provider have `requires` and `provides`? |
| JPMS resolution | Is the provider JAR actually on the module path and resolved into the module layer at runtime? |
| Classpath resources | Is `META-INF/services/<FQCN>` inside the final JAR; are provider class names exact; can the loader read the resource? |
| Provider construction | Is the provider class public with a public no-arg constructor in the example; are provider dependencies present at runtime? |
| Runtime behavior | Does the app discover the right provider, handle 0/multiple providers, and avoid relying on arbitrary order? |
| Packaging | When building a fat/shaded JAR, does the packaging tool preserve and **merge** service files from multiple dependencies/providers? |

**Especially for fat JARs/shading:** if multiple JARs carry `META-INF/services/demo.spi.TextTransformer`, a naive copy step may keep only one file. Configure your packaging tool to merge service-configuration file contents. With executable/nested framework JARs, verify how class loading and resource lookup behave in practice; framework or Gradle "modules" do not automatically mean JPMS. A typical Spring Boot project running as an executable JAR can still use classpath SPI, yet you should not assume that executable JAR runs as a JPMS named module.

## 8. Lazy loading, lifecycle, and provider selection

`ServiceLoader.load(...)` creates the discovery loader, while providers are normally found and instantiated **lazily** during traversal. `ServiceLoader` caches loaded providers per instance. Thus:
- `iterator()`/`stream()` starts traversing providers on demand.
- `ServiceLoader.Provider.type()` lets you inspect provider types before calling `get()` to instantiate.
- `findFirst()` is reasonable when any provider suffices, yet should not serve as a business priority rule when multiple providers exist.
- `reload()` clears the cache; it **does not add JARs to the classpath/module path** and does not replace classes already loaded by the JVM.
- `ServiceLoader` is not thread-safe. Do not share a loader across threads while calling `reload()` without coordination.

Illustrative snippet to inspect provider types before instantiation (placed in a consumer method):

```java
ServiceLoader<TextTransformer> loader =
        ServiceLoader.load(TextTransformer.class);
loader.stream()
        .map(ServiceLoader.Provider::type)
        .map(Class::getName)
        .sorted()
        .forEach(System.out::println);
```

Output depends on the providers actually resolved. `stream()` does not bypass error checking: a broken provider can still throw `ServiceConfigurationError` during locating/loading.

**Manage lifecycle properly:** when genuinely supporting hot-swapped plugins via `URLClassLoader` or `ModuleLayer`, the application must also manage resources, threads, and references to old provider instances and loaders. SPI handles only discovery—it does not isolate plugins, enforce permissions, or hot-reload already-loaded implementations.

## 9. Common integration pitfalls

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `findFirst()` empty or empty list | Forgot `META-INF/services` on classpath or `provides`/module resolution in JPMS | Inspect final artifact and startup module path/classpath. |
| `ServiceConfigurationError: Provider ... not found` | Wrong class name, provider JAR/dependency missing at runtime | Check FQCN, `runtimeOnly` dependencies, JAR contents, and class loader. |
| `... not a subtype` | Host and plugin loaded two copies of the service contract, or provider implements wrong interface | Share one API artifact/runtime type; avoid bundling duplicate APIs inside plugins. |
| Named module consumer load fails | Missing `uses` in `module-info.java` or module cannot read API | Add appropriate `uses`, `requires`, and `exports`. |
| Works in IDE, fails in release | Different runtime classpath/module path, resource lost during shade/bootJar | Test the released artifact with the real launcher; verify service-file merging. |
| External provider not seen | Wrong TCCL, explicit loader sees only one side, module layer did not resolve provider | Pick the exact loader/layer; avoid relying on uncontrolled defaults. |
| Two providers share an ID; behavior varies across machines | Relying on `ServiceLoader` order | Select by capability/ID and fail on duplicates, as in the main example. |
| `reload()` does not see new JAR | Only resets cache; class loader/module layer was not updated | Design explicit plugin and loader/layer lifecycle. |
| Runtime image missing provider | Provider module omitted from image or not bound/resolved | Check `jlink`/module graph configuration and test the built image. |

To inspect service files via a class loader (valid only for classpath providers), snippet inside a method handling `IOException`:

```java
ClassLoader cl = Thread.currentThread().getContextClassLoader();
var resources = cl.getResources(
        "META-INF/services/demo.spi.TextTransformer");
while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

This snippet **cannot** enumerate all providers registered via `provides` in named modules: JPMS metadata is not necessarily a `META-INF/services` resource file.

## 10. Principles for real-world projects

1. **Start from a stable contract.** Keep the API module minimal; expose only types consumers need. Maintain independent provider extensibility.
2. **Choose the deployment model first.** Classpath, named modules, or runtime plugin layers? Build-level module structure does not automatically dictate runtime mode.
3. **Keep dependencies unidirectional.** Provider → API; consumer → API; providers appear at runtime. Never put implementation classes in the API module or hardcode imports in the consumer.
4. **Use matching registration:** `META-INF/services` for classpath; `uses` and `provides` for JPMS. Both can be supported for dual-mode distribution if tested in practice.
5. **Select providers intentionally.** Handle 0/1/many providers with selection rules based on ID/capability/config; fail fast on missing or duplicate entries rather than relying on deployment order.
6. **Test the packaged output.** Run smoke tests against the real JAR/distribution/container/runtime image, not only IDE unit tests. Verify provider files/descriptors and dependency paths.
7. **Ensure plugin quality and safety.** Providers are code executed in-process with the application's privileges; verify artifact sources, dependencies, and version compatibility. `ServiceLoader` does not sandbox untrusted code.
8. **Limit long-lived loader state.** Manage TCCL/threads, caches, `reload`, and resources; never call `ServiceLoader.loadInstalled` as a substitute for application plugin lookup: that overload uses the platform class loader and normally skips providers on the application classpath/module path.

## 11. Self-check exercises

**Question 1.** A project has three Gradle subprojects without `module-info.java`. Can it use `ServiceLoader`?

**Answer:** Yes. That is still a modular architecture at the build level; classpath SPI registered via `META-INF/services/<FQCN>` works when the provider JAR is on the runtime classpath.

**Question 2.** In JPMS, does the app need `requires demo.provider` to call `ServiceLoader.load(TextTransformer.class)`?

**Answer:** No. The app needs `requires demo.spi` and `uses demo.spi.TextTransformer`. The provider declares `provides`, is supplied at runtime, and is resolved in the appropriate module layer.

**Question 3.** Both a service file and `provides` register the same provider in a dual-mode JAR. On the module path, will the provider be loaded twice because of the two declarations?

**Answer:** No. Per `ServiceLoader`'s contract, service-file entries referring to providers already deployed in named modules are ignored to prevent duplicates.

**Question 4.** The application has the provider JAR, yet `findFirst()` is empty. Name two things to check.

**Answer:** Check registration (`META-INF/services` or `provides`) and whether the JAR/provider module is actually present, visible, and resolved in the active runtime. If multiple class loaders exist, check TCCL and service type identity.

**Question 5.** Does `ServiceLoader.reload()` automatically add new provider modules to the module graph?

**Answer:** No. `reload()` only clears the existing ServiceLoader's cache; changing class loaders/module layers is handled separately by the plugin/runtime system.

## 12. Currently supported reference documentation

- [Java SE 17 API — ServiceLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html) — contract and both registration mechanisms, named/unnamed module discovery, `stream`/`reload` APIs, configuration errors.
- [Gradle — Building Modules for the Java Module System](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_modular) — `module-info.java`, `requires` and Gradle dependencies, module path inference.
- [Gradle Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — `mainModule`, `mainClass`, `applicationDefaultJvmArgs`, `run` task.
- [Java SE 17 API — ModuleLayer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ModuleLayer.html) — named module layer scope when building plugin runtimes.

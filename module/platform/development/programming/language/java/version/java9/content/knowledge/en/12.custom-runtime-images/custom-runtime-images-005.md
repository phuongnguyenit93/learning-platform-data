# Including Service Providers in an Image with `--bind-services`

## 1. Why Is `--bind-services` Needed?

When creating a runtime image with `jlink`, the tool only includes modules belonging to the resolved module graph along with their required dependencies. A module providing a service is usually not directly required via `requires` by the application module: the application depends only on the service interface and discovers implementations with `ServiceLoader` at runtime.

This creates a gap between two phases:

- **At application runtime:** `ServiceLoader` discovers implementations that are registered and present in the runtime.
- **At image creation time:** `jlink` must know which provider modules need to be included in the image. Simply having the provider's JAR file on the module path is not enough to guarantee it gets linked.

The `--bind-services` option instructs `jlink` to also resolve modules that provide services declared as used by modules in the current graph. Those provider modules and their dependencies are included in the image. This mechanism relies on the module system's service declarations, so the application does not need to depend directly on each implementation.

`--bind-services` has been supported since Java 9 and remains a valid option in current JDKs. The example below uses stable module syntax and can be compiled with JDK 17 or later.

## 2. Four Components to Distinguish

| Component | Role |
| --- | --- |
| `uses <Service>` | Consumer module declares the type of service it needs. |
| `provides <Service> with <Provider>` | Provider module registers an implementation for the service. |
| `ServiceLoader.load(Service.class)` | Application code discovers and instantiates providers available in the runtime. |
| `jlink --bind-services` | During image linking, finds providers for services declared with `uses` and includes those providers and their dependencies in the image. |

The application module must `requires` the module containing the service interface. It declares `uses` for that interface, but does not need to `requires` the provider module. This is what allows swapping implementations without modifying the application's direct dependencies.

## 3. Three-Module Example

Let's create a `GreetingService` service, an application module that consumes the service, and a module that provides the implementation.

```text
src/
├── com.acme.spi/
│   ├── module-info.java
│   └── com/acme/spi/GreetingService.java
├── com.acme.app/
│   ├── module-info.java
│   └── com/acme/app/Main.java
└── com.acme.provider/
    ├── module-info.java
    └── com/acme/provider/EnglishGreetingService.java
```

**Interface module — `com.acme.spi/module-info.java`:**

```java
module com.acme.spi {
    exports com.acme.spi;
}
```

**Interface — `GreetingService.java`:**

```java
package com.acme.spi;

public interface GreetingService {
    String greet(String name);
}
```

**Application module — `com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires com.acme.spi;
    uses com.acme.spi.GreetingService;
}
```

The `uses` line is the crucial declaration for the application module. It tells the module system that the application needs providers of `GreetingService`.

**Application — `Main.java`:**

```java
package com.acme.app;

import com.acme.spi.GreetingService;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        GreetingService service = ServiceLoader.load(GreetingService.class)
            .findFirst()
            .orElseThrow(() -> new IllegalStateException("No provider found"));

        System.out.println(service.greet("Java 9"));
    }
}
```

The application knows only the `GreetingService` interface. It does not import `EnglishGreetingService` and does not declare `requires com.acme.provider`.

**Provider module — `com.acme.provider/module-info.java`:**

```java
module com.acme.provider {
    requires com.acme.spi;
    provides com.acme.spi.GreetingService
        with com.acme.provider.EnglishGreetingService;
}
```

The `provides ... with ...` declaration registers the implementation with the module system. The package containing the provider class does not need `exports` merely for `ServiceLoader` to use the declared provider.

**Implementation — `EnglishGreetingService.java`:**

```java
package com.acme.provider;

import com.acme.spi.GreetingService;

public class EnglishGreetingService implements GreetingService {
    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

The provider class in this example is `public` and has a default no-argument constructor. This is the simple provider form that `ServiceLoader` can instantiate.

## 4. Compiling Modules and Creating the Runtime Image

From the directory containing `src/`, run in PowerShell on Windows with a full JDK. The `JAVA_HOME` variable must point to the JDK directory so the `jmods` path exists.

```powershell
New-Item -ItemType Directory -Force mods | Out-Null

javac -d mods --module-source-path src -m com.acme.spi,com.acme.app,com.acme.provider

jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.acme.app --bind-services --output runtime-image

.\runtime-image\bin\java -m com.acme.app/com.acme.app.Main
```

`javac` compiles the three modules into `mods/`. When running `jlink`:

1. `--module-path` points to the JDK system modules and the newly compiled application modules.
2. `--add-modules com.acme.app` selects the application module as the root of the graph to link.
3. `--bind-services` finds provider modules matching the `uses` declarations in the resolved graph.
4. `--output runtime-image` creates a custom runtime image containing the application, service API, discovered provider, and required dependencies.

Program output:

```text
Hello, Java 9!
```

The `runtime-image` directory must not already exist or must be empty when running `jlink`. On Linux/macOS, the separator between `--module-path` entries is `:`, for example `"$JAVA_HOME/jmods:mods"`; on Windows it is `;` as shown in the PowerShell command above.

## 5. What Happens If `--bind-services` Is Omitted?

If you only run:

```powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.acme.app --output runtime-without-binding
```

then `com.acme.app` and its dependency `com.acme.spi` are linked, but `com.acme.provider` does not automatically become a dependency just because that module is present in `mods/`. When running this image, `ServiceLoader` finds no provider; the example above will throw `IllegalStateException` with the message `No provider found`.

You can explicitly request the provider to be included:

```powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.acme.app,com.acme.provider --output runtime-with-explicit-provider
```

These two approaches address different needs:

- Use `--bind-services` when you want to link providers according to service declarations, especially when there are multiple implementations or providers have their own dependencies.
- Use `--add-modules` when you already know the exact modules that must be in the image and want to specify them directly.

`--bind-services` does not put every module on the module path into the image. It only adds provider modules matching services declared as used by modules in the resolved graph, along with those providers' dependencies.

## 6. Conditions for Services to Be Discovered

- **The consumer module must declare `uses`.** For a named module, calling `ServiceLoader.load(...)` without a matching `uses` declaration can result in `ServiceConfigurationError` because the module did not declare permission to use that service.
- **The provider module must declare `provides`.** The service name and implementation must match the interface the application uses.
- **The provider must be on the module path when running `jlink`.** `--bind-services` cannot locate a module that is not present in the provided module sources.
- **The provider must be a linkable module.** `jlink` builds images from modules; a classpath-only JAR or automatic module does not become a linkable module merely by having a `META-INF/services` file.
- **Provider dependencies must be checked.** If a provider needs another module, that module must also be on the module path for `jlink` to resolve successfully.
- **Do not rely on provider ordering.** When multiple implementations exist, `ServiceLoader` can return multiple providers. The example's use of `findFirst()` only illustrates the single-provider case; do not treat discovery order as a stable provider selection rule.

Adding `--bind-services` can make the image larger because providers and their dependencies are included in the runtime. If you want a smaller image, check which services actually declare `uses`, which providers are present on the module path, and whether a narrower set of providers can be chosen.

## 7. Troubleshooting Common Errors

| Symptom | Causes to Check |
| --- | --- |
| `ServiceLoader` finds no provider | Check `uses`, `provides`, service type, module path, and usage of `--bind-services` or `--add-modules`. |
| `ServiceConfigurationError` reports module does not declare `uses` | Add `uses <Service>` to `module-info.java` of the module calling `ServiceLoader`. |
| `jlink` reports provider module not found | Check that the module is compiled, the module name in `module-info.java`, and the `mods/` path in `--module-path`. |
| `jlink` reports an error when linking a library JAR | Check whether that JAR is an explicit module; `jlink` does not directly package classpath-only libraries. |
| Image runs, yet provider does not appear | Verify the provider declares `provides` properly, the service is declared with `uses` by the application module, then rebuild the image with `--bind-services` or specify the provider via `--add-modules`. |

## 8. Pre-Release Image Checklist

1. The application module `requires` the module containing the service interface and declares `uses` for that interface.
2. Each provider module properly declares `provides <Service> with <Provider>`.
3. The provider modules and their dependencies are on the module path of the `jlink` command.
4. Choose `--bind-services` to automatically link providers by service, or use `--add-modules` to specify concrete providers.
5. Run the application using the `java` inside the newly created runtime image and verify actual service behavior.

`--bind-services` handles selecting provider modules during runtime image creation. `ServiceLoader` remains responsible for discovering and using implementations when the application runs; the two mechanisms work together, operating at different stages.

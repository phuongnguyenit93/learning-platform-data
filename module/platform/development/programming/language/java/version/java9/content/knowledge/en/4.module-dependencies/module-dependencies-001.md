# `requires` Relationships and Direct Readability in JPMS

In the Java Platform Module System (JPMS), `requires` declares that a module depends on another module. This declaration creates a *readability* relationship: code in the dependent module can reference public types belonging to packages that the read module has exported (`exports`). Readability and package accessibility are two separate conditions; having `requires` does not mean every package of the other module becomes a public API.

## 1. What is Readability?

A named module can only use types from another module when the current module can read the module providing that type and the package containing the type is exported to the caller. Readability relationships are formed from `requires` directives in `module-info.java` and are extended according to `requires transitive` rules.

For example, if `com.example.app` declares `requires com.example.service`, then `com.example.app` directly reads `com.example.service`. This relationship is not automatically bidirectional: `com.example.service` cannot read `com.example.app` just because of that.

```text
com.example.app  --requires-->  com.example.service
       app reads service
       service does not automatically read app
```

Readability is part of the module graph resolved at compile time or when initializing a module layer. It is not a class import operation and does not automatically load every class in the dependency.

## 2. `requires` Creates Direct Readability

Basic syntax in `module-info.java`:

```java
module com.example.app {
    requires com.example.service;
}
```

At compile time and runtime, the module finder must locate `com.example.service` on the module path or in the module sources used by the runtime. If a required dependency is not found, compilation or resolution reports an error, typically `module not found` or a message stating that the module cannot be resolved.

Every normal module also reads `java.base` via an implicit relationship. Therefore, you do not need to write `requires java.base;` in the module descriptor. The descriptor may show this dependency with the `MANDATED` modifier when inspected via API or tools.

### Readability Alone Is Not Enough to Access Types

Suppose `com.example.service` declares:

```java
module com.example.service {
    exports com.example.service.api;
}
```

The application reads the service module and can access public types in `com.example.service.api`. The package `com.example.service.internal` remains internally encapsulated if it is not exported. Even if the application knows the class name, `requires` does not grant access to unexported packages.

Distinguishing common directives:

| Directive | Role |
| --- | --- |
| `requires` | Creates direct readability to a dependent module. |
| `exports` | Allows modules that read the package to access public types in that package. |
| `opens` | Allows deep reflection on a package at runtime according to package-opening rules. |

`exports` is an access contract at the source/bytecode level; `opens` serves frameworks or libraries that need deep reflection. Do not use `opens` as a replacement for `exports` when you want to expose a regular Java API.

## 3. `requires transitive` Propagates Readability to Dependent Modules

`requires transitive` is used when the public API of a module exposes types belonging to another module. Every module that reads the intermediate module will also read the dependency marked `transitive`.

Example graph:

```text
com.example.app
       | requires
       v
com.example.geometry.core
       | requires transitive
       v
com.example.geometry.api
```

`com.example.app` directly declares a dependency on `geometry.core`. Because `geometry.core` exposes the `geometry.api` dependency using `requires transitive`, the application also reads `geometry.api` without needing to declare a separate `requires` line.

This is especially useful when the API of `geometry.core` returns or accepts parameters belonging to `geometry.api`. Without propagating readability, consumers of `geometry.core` would have to declare an additional dependency on `geometry.api` themselves just to compile against the library's public signatures.

Do not mark every dependency as `transitive`. Doing so turns the dependency into part of the module contract that consumers must care about, increases the dependency surface, and makes architectural changes harder. Only use it when types from the dependency actually appear in the exported API or there is a clear contract reason.

## 4. Runnable Example: Propagating Readability via `requires transitive`

The example consists of three modules. `geometry.core` exposes an API that uses `Point` from `geometry.api`; the application only declares `requires geometry.core` yet can still use `Point` thanks to `requires transitive`.

```text
src/
├── com.example.geometry.api/
│   ├── module-info.java
│   └── com/example/geometry/api/Point.java
├── com.example.geometry.core/
│   ├── module-info.java
│   └── com/example/geometry/core/GeometryService.java
└── com.example.geometry.app/
    ├── module-info.java
    └── com/example/geometry/app/Main.java
```

**`src/com.example.geometry.api/module-info.java`**

```java
module com.example.geometry.api {
    exports com.example.geometry.api;
}
```

**`src/com.example.geometry.api/com/example/geometry/api/Point.java`**

```java
package com.example.geometry.api;

public record Point(int x, int y) {
}
```

**`src/com.example.geometry.core/module-info.java`**

```java
module com.example.geometry.core {
    requires transitive com.example.geometry.api;
    exports com.example.geometry.core;
}
```

**`src/com.example.geometry.core/com/example/geometry/core/GeometryService.java`**

```java
package com.example.geometry.core;

import com.example.geometry.api.Point;

public final class GeometryService {
    public Point origin() {
        return new Point(0, 0);
    }
}
```

**`src/com.example.geometry.app/module-info.java`**

```java
module com.example.geometry.app {
    requires com.example.geometry.core;
}
```

**`src/com.example.geometry.app/com/example/geometry/app/Main.java`**

```java
package com.example.geometry.app;

import com.example.geometry.api.Point;
import com.example.geometry.core.GeometryService;

public class Main {
    public static void main(String[] args) {
        Point origin = new GeometryService().origin();
        System.out.println("Origin: " + origin.x() + ", " + origin.y());
    }
}
```

Run from the directory containing `src`:

```powershell
javac --release 17 --module-source-path src -d out -m com.example.geometry.api,com.example.geometry.core,com.example.geometry.app
java --module-path out -m com.example.geometry.app/com.example.geometry.app.Main
```

STDOUT:

```text
Origin: 0, 0
```

Point to observe: `Main` imports `Point`, yet `com.example.geometry.app` does not declare `requires com.example.geometry.api`. Compilation is still valid because `geometry.core` exposed the readability relationship to `geometry.api` via `requires transitive`.

If you change the line in `geometry.core`'s descriptor to `requires com.example.geometry.api;`, `geometry.app` will no longer have readability to `geometry.api`. In that case, the code in `Main` using `Point` will not compile until the application declares the direct dependency or the library restores the appropriate transitive contract.

## 5. `requires static`: Needed at Compile Time, Optional at Runtime

`requires static` declares a dependency that is required at compile time but does not have to be present at runtime. If the dependency is present on the module path, that by itself does not guarantee the module is resolved into the runtime layer. When optional features need to be enabled, the dependency must be present in the resolved graph—for example, added as a root via `--add-modules` or pulled in by another root module.

```java
module com.example.report {
    requires static com.example.metrics.api;
}
```

Common cases are annotation libraries or optional integrations. `requires static` does not automatically make classes using the dependency safe when the dependency is missing. If bytecode enters a branch requiring that class, the application can still encounter a `NoClassDefFoundError` or a corresponding linkage error.

The example below isolates references to the metrics API in `MetricsBridge`. The startup class checks the module layer before calling the bridge; if the module is not resolved, the bridge class is not invoked.

**`src/com.example.metrics.api/module-info.java`**

```java
module com.example.metrics.api {
    exports com.example.metrics.api;
}
```

**`src/com.example.metrics.api/com/example/metrics/api/Metrics.java`**

```java
package com.example.metrics.api;

public final class Metrics {
    private Metrics() {
    }

    public static String status() {
        return "Metrics enabled";
    }
}
```

**`src/com.example.report/module-info.java`**

```java
module com.example.report {
    requires static com.example.metrics.api;
}
```

**`src/com.example.report/com/example/report/Main.java`**

```java
package com.example.report;

public class Main {
    public static void main(String[] args) {
        ModuleLayer layer = Main.class.getModule().getLayer();
        boolean available = layer != null
                && layer.findModule("com.example.metrics.api").isPresent();

        if (available) {
            System.out.println(MetricsBridge.status());
        } else {
            System.out.println("Metrics module is absent.");
        }
    }
}
```

**`src/com.example.report/com/example/report/MetricsBridge.java`**

```java
package com.example.report;

import com.example.metrics.api.Metrics;

final class MetricsBridge {
    static String status() {
        return Metrics.status();
    }
}
```

Compile both modules from the directory containing `src`:

```powershell
javac --release 17 --module-source-path src -d out -m com.example.metrics.api,com.example.report
```

When you want to enable metrics, add the optional module to the runtime graph:

```powershell
java --module-path out --add-modules com.example.metrics.api -m com.example.report/com.example.report.Main
```

STDOUT:

```text
Metrics enabled
```

To test the case without metrics, place only the application module on the module path:

```powershell
java --module-path out/com.example.report -m com.example.report/com.example.report.Main
```

STDOUT:

```text
Metrics module is absent.
```

In the second run, `com.example.metrics.api` is absent from the runtime graph; the application still starts because the dependency is `static` and the branch using `MetricsBridge` is not called. If the optional feature is actually used, you must ensure the corresponding module is resolved and present at runtime.

`requires static transitive` combines both meanings: the dependency is required at compile time, optional at runtime, and readability is propagated to dependent modules. Only use this combination when the API contract truly requires it; propagating an optional dependency to consumers may force them to handle types that the runtime does not guarantee are always present.

## 6. Readability Graph and the Resolution Process

The runtime does not just read individual `requires` lines in isolation. When resolving a set of root modules, JPMS finds required dependencies and computes the closure of the graph. Transitive relationships continue to be followed across multiple dependency layers.

For example, if `app` reads `service`, `service` reads `repository`, and `repository` transitively reads `domain`, the readability of `app` can include modules brought into the closure via the respective required and transitive edges. You should not infer readability solely from an isolated descriptor while ignoring the actual runtime configuration.

The dependency graph of named modules must be acyclic. If A needs B and B needs A according to `requires` declarations, compilation or resolution reports a module cycle error. Extract the shared contract into a third module or invert the dependency via an abstraction/service when you need to break a dependency cycle.

`requires` also does not guarantee that a module will be found in every environment. The module path used at compile time and runtime must provide the exact required modules. A dependency present on the compile module path but missing from the runtime module path can prevent the application from resolving or linking.

## 7. Checking Readability at Runtime

For runtime diagnostics, `Module.canRead(Module other)` reports whether a current module can read another module in the running configuration. `Module.isExported(String packageName, Module other)` can help check whether a package is exported to the target module.

```java
Module app = Main.class.getModule();
Module api = Point.class.getModule();

System.out.println("Reads API: " + app.canRead(api));
System.out.println("API package exported: "
        + api.isExported("com.example.geometry.api", app));
```

The snippet above is diagnostic code and assumes `Main` and `Point` have already been compiled and loaded successfully. It does not replace module descriptor declarations and should not be used to mask poorly designed dependencies.

## 8. Common Errors and How to Handle Them

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| `module not found` | The required module is not on the module path or the module name is wrong. | Check the name in `module-info.java`, the JAR location, and `--module-path`. |
| `module X does not read module Y` | There is no appropriate direct or transitive readability relationship. | Check the `requires` chain from the current module to Y. |
| Package is not exported | The module is read, but the package is not in `exports` or a qualified export does not target the caller. | Check `exports` and the list of target modules. |
| `NoClassDefFoundError` at runtime | An optional or runtime dependency is missing when code needs that class. | Check `requires static`, the runtime module path, and the execution path calling the optional class. |
| Circular dependence | The `requires` graph contains a cycle. | Extract a shared abstraction or adjust the dependency direction. |

Do not fix readability errors by exporting every package or opening modules broadly. Fix the dependency relationships properly and expose only the necessary packages.

## 9. Design Principles

1. Use `requires` for dependencies that the module needs directly in its implementation or internal API.
2. Use `requires transitive` when a dependency is part of the public contract that consumers of the intermediate module must read to compile and use the API.
3. Use `requires static` for optional compile-time dependencies while isolating execution paths that need that dependency and ensuring the module is resolved when the feature is enabled.
4. Keep dependencies unidirectional and the graph acyclic. Place shared abstractions in a separate module if multiple modules need the same contract.
5. Distinguish readability from exports/opens. Each module should export the minimal public packages and open for reflection only when there is a clear need.
6. Verify the module path at both compile time and runtime. A successful build does not prove the runtime has all required modules.

Understanding `requires` properly helps determine which module is allowed to reference types from another module, control dependencies propagated through APIs, and avoid over-exposing internals. `requires transitive` is part of the module contract; `requires static` is for dependencies required only at compile time. Choosing the right relationship keeps the JPMS graph clear and helps applications run reliably across different module path environments.
# Selecting Root Modules and Transitive Dependencies

When the JVM launches a modular application, it does not load every module just because JARs are sitting on the module path. Java starts from a set of **root modules**, then resolves the modules they require, and continues following required dependencies. The result is a **module configuration** consisting of the resolved modules and the readability relationships between them.

Two things must be distinguished:

- **Resolution** determines which modules are included in the configuration.
- **Readability** determines which modules code inside a module can read according to the JPMS graph.

The `requires` directive creates a dependency that must be resolved. `requires transitive` also propagates readability of that dependency to modules that depend on the module declaring it. Selecting root modules via the launcher, such as `-m` and `--add-modules`, determines the starting point of the process.

## 1. What Is a Root Module?

A root module is a module chosen as a starting point when creating a module configuration. When running a modular application with:

~~~powershell
java --module-path mods -m com.example.app/com.example.app.Main
~~~

the launcher selects `com.example.app` as the root module. The JVM reads that module's descriptor, finds the dependencies declared with `requires`, and continues resolving the dependencies of the newly discovered modules.

Root module does not mean the only module loaded. It is the starting point for computing the set of required modules.

Another module can be selected as a root even if no module declares `requires` on it. This is how a plugin, adapter, or optional component is brought into the runtime configuration when the application needs to use it through another mechanism.

The examples in this lesson launch a named module with `-m`. When launching a main class from the classpath, the launcher applies different default root rules; you can use `--show-module-resolution` to observe the actual root set.

## 2. The Module Path Is a Search Location, Not a List of Resolved Modules

Example directory:

~~~text
mods/
├── com.example.app/
├── com.example.orders/
├── com.example.pricing/
├── com.example.shared/
└── com.example.audit/
~~~

Having all five modules present on the module path only means the module finder can locate them. It does not guarantee all five are resolved into the configuration.

If the root is `com.example.app` and the dependency graph does not lead to `com.example.audit`, the audit module may not be resolved. When audit is needed in the runtime configuration, add it as a root using `--add-modules`.

This differs from the classpath: classes/JARs on the classpath are loaded into the unnamed module via class loading; the module path participates in searching for and resolving named modules according to descriptors and the root set.

## 3. How Java Computes the Dependency Closure

Suppose the modules declare:

~~~java
// module-info.java of com.example.app
module com.example.app {
    requires com.example.orders;
}
~~~

~~~java
// module-info.java of com.example.orders
module com.example.orders {
    requires com.example.pricing;
    requires transitive com.example.shared;
}
~~~

~~~java
// module-info.java of com.example.pricing
module com.example.pricing {
    requires com.example.shared;
}
~~~

When `com.example.app` is the root, Java follows this logic:

1. Start with root `com.example.app`.
2. Read its descriptor and add the required dependency `com.example.orders`.
3. Read the descriptor of orders; add `com.example.pricing` and `com.example.shared`.
4. Read the descriptor of pricing; the dependency `com.example.shared` is already in the set, so it does not need to be added again.
5. Continue until no new required dependencies remain.

The resulting configuration contains:

~~~text
com.example.app
    └── com.example.orders
          ├── com.example.pricing
          │     └── com.example.shared
          └── com.example.shared
~~~

This is the root's dependency closure. Each module is resolved only once within the same configuration, even if multiple dependency paths lead to it.

If a required dependency cannot be found on the module path or in the corresponding module finders, resolution fails before the main method runs. Common errors are `FindException` or a module-not-found message, depending on the API and the phase where the error is detected.

## 4. requires and requires transitive Have Different Roles

Both directives declare a module dependency and both participate in computing the dependency closure. The important difference lies in whether readability is propagated:

| Directive | Dependency Resolved | Client Module Reads Dependency |
|---|---|---|
| `requires B;` | Yes | A direct client requiring A reads B only as A reads B; clients of A do not automatically gain readability to B |
| `requires transitive B;` | Yes | Any module reading A also reads B through the transitive relationship |

For example, orders declares:

~~~java
module com.example.orders {
    requires transitive com.example.shared;
}
~~~

App only needs:

~~~java
module com.example.app {
    requires com.example.orders;
}
~~~

Source code in app can use the public API exported by `com.example.shared`, because orders propagates readability of shared to modules that read orders. App does not need to add `requires com.example.shared` solely to gain readability to shared in this case.

If orders declares a dependency on pricing with an ordinary `requires com.example.pricing;`, app still has no readability to pricing just because orders reads pricing. Pricing is still resolved in the configuration, but app cannot implicitly import pricing's API.

**Core point:** dependency resolution follows `requires` relationships; readability is additionally extended by `requires transitive`. A module may already be resolved while another module's code is still not permitted to read it.

`requires transitive` also does not automatically export the dependency's packages. Packages must still be exported by their owning module according to JPMS rules. Readability and package accessibility are two separate conditions.

## 5. requires static and Optional Dependencies

`requires static` declares a dependency that is required at compile time but may be absent at runtime:

~~~java
module com.example.app {
    requires static com.example.optional.compiler;
}
~~~

This is the choice for dependencies needed only in certain situations, such as annotations or compile-time-only APIs. At runtime, a module declared with `requires static` does not have to be present for the configuration to resolve.

Ensure that running code does not invoke classes or methods of that dependency when the dependency is absent. If the code genuinely needs the dependency at runtime, use a regular `requires`.

Quick comparison:

- `requires B`: B is a mandatory dependency when resolving the module at runtime.
- `requires transitive B`: B is a mandatory dependency and readability is propagated to modules reading the current module.
- `requires static B`: B is needed at compile time but may be absent in the runtime configuration.
- `requires static transitive B`: combines optionality at runtime with propagating readability when the dependency is present; use only when the public API actually exposes types from B.

## 6. Adding Extra Roots with --add-modules

The `--add-modules` option adds root modules to the resolution process:

~~~powershell
java --add-modules com.example.audit --module-path mods -m com.example.app/com.example.app.Main
~~~

In this example, app remains the main module. `com.example.audit` is added to the root set even though app does not declare `requires com.example.audit`. The JVM resolves audit along with audit's dependencies.

You can use `--add-modules` when:

- A plugin or adapter needs to be brought into the configuration.
- A module providing a provider/service needs to be included in the resolved module set.
- You want to enable an optional feature that the application discovers by module name or a registry mechanism.
- You need to diagnose differences between the default dependency closure and a configuration with extra roots.

The launcher also supports special tokens:

| Value | Meaning |
|---|---|
| `--add-modules com.example.audit` | Adds the specified module as a root |
| `--add-modules ALL-MODULE-PATH` | Adds all observable modules on the module path as roots |
| `--add-modules ALL-SYSTEM` | Adds all system modules as roots |
| `--add-modules ALL-DEFAULT` | Adds the launcher's default root set |

Use JPMS module names, not Gradle project names, Maven `artifactId`, or JAR filenames if they differ from the module name.

Do not add `ALL-MODULE-PATH` out of habit. Resolving every module can pull unnecessary dependencies into the configuration and expose conflicts such as split packages or multiple incompatible module versions.

## 7. --limit-modules Differs from --add-modules

These two options serve different purposes:

- `--add-modules` adds root modules so they are resolved along with their dependency closure.
- `--limit-modules` limits the set of modules that the module finder can observe during resolution.

Example limiting the observable module set:

~~~powershell
java --limit-modules java.base,com.example.app --module-path mods -m com.example.app/com.example.app.Main
~~~

The available set will be limited to the specified modules and their required dependencies. If a required module falls outside the observable set, the application cannot resolve successfully.

Use `--limit-modules` to test whether an application accidentally depends on unwanted system or external modules. It is not a replacement for `requires` and does not automatically add optional modules to the root set.

## 8. Complete Example: Transitive Dependencies and Optional Roots

The example below has five named modules:

- `com.example.app`: main application, root when run with `-m`.
- `com.example.orders`: orders API, requires pricing and propagates readability to shared.
- `com.example.pricing`: price calculation, requires shared.
- `com.example.shared`: shared API.
- `com.example.audit`: standalone audit module, not in app's default dependency closure.

Source structure:

~~~text
src/
├── com.example.shared/
│   ├── module-info.java
│   └── com/example/shared/api/Shared.java
├── com.example.pricing/
│   ├── module-info.java
│   └── com/example/pricing/api/Pricing.java
├── com.example.orders/
│   ├── module-info.java
│   └── com/example/orders/api/Orders.java
├── com.example.audit/
│   ├── module-info.java
│   └── com/example/audit/api/Audit.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

**Shared module:**

~~~java
module com.example.shared {
    exports com.example.shared.api;
}
~~~

~~~java
package com.example.shared.api;

public final class Shared {
    private Shared() {
    }

    public static String version() {
        return "shared-v1";
    }
}
~~~

**Pricing module:**

~~~java
module com.example.pricing {
    requires com.example.shared;
    exports com.example.pricing.api;
}
~~~

~~~java
package com.example.pricing.api;

import com.example.shared.api.Shared;

public final class Pricing {
    private Pricing() {
    }

    public static String label() {
        return "price-for-" + Shared.version();
    }
}
~~~

**Orders module:**

~~~java
module com.example.orders {
    requires transitive com.example.shared;
    requires com.example.pricing;
    exports com.example.orders.api;
}
~~~

~~~java
package com.example.orders.api;

import com.example.pricing.api.Pricing;
import com.example.shared.api.Shared;

public final class Orders {
    private Orders() {
    }

    public static String summary() {
        return "orders:" + Shared.version() + ":" + Pricing.label();
    }
}
~~~

**Audit module:**

~~~java
module com.example.audit {
    requires com.example.shared;
    exports com.example.audit.api;
}
~~~

~~~java
package com.example.audit.api;

public final class Audit {
    private Audit() {
    }

    public static String name() {
        return "audit";
    }
}
~~~

**App module:**

~~~java
module com.example.app {
    requires com.example.orders;
}
~~~

Main class:

~~~java
package com.example.app;

import com.example.orders.api.Orders;
import com.example.shared.api.Shared;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        Module app = Main.class.getModule();
        Module pricing = ModuleLayer.boot()
                .findModule("com.example.pricing")
                .orElseThrow();

        System.out.println(
                "orders-readable=" + app.canRead(Orders.class.getModule())
        );

        System.out.println(
                "shared-readable-via-transitive="
                        + app.canRead(Shared.class.getModule())
        );

        System.out.println(
                "pricing-resolved="
                        + ModuleLayer.boot().findModule("com.example.pricing").isPresent()
        );

        System.out.println("pricing-readable=" + app.canRead(pricing));

        System.out.println(
                "audit-resolved="
                        + ModuleLayer.boot().findModule("com.example.audit").isPresent()
        );

        System.out.println(Orders.summary());
    }
}
~~~

App imports and uses `Shared` even though app's module descriptor only requires orders. This is valid because orders declares `requires transitive com.example.shared`. App does not import Pricing; orders only declares an ordinary `requires` on pricing.

Compile all five modules with JDK 17 or later, from the project root directory:

~~~powershell
javac --release 17 --module-source-path src -d mods -m com.example.shared,com.example.pricing,com.example.orders,com.example.audit,com.example.app
~~~

Run app with the default root `com.example.app`:

~~~powershell
java --module-path mods -m com.example.app/com.example.app.Main
~~~

Stdout:

~~~text
orders-readable=true
shared-readable-via-transitive=true
pricing-resolved=true
pricing-readable=false
audit-resolved=false
orders:shared-v1:price-for-shared-v1
~~~

The output shows that orders, pricing, and shared were resolved according to the dependency closure. App can read shared thanks to `requires transitive`. Pricing was also resolved, but app cannot read pricing because orders declared a regular `requires`. Audit is on the module path, yet it was not resolved because it is not part of the dependency closure and was not selected as a root.

Run again and add audit as a root:

~~~powershell
java --add-modules com.example.audit --module-path mods -m com.example.app/com.example.app.Main
~~~

Stdout:

~~~text
orders-readable=true
shared-readable-via-transitive=true
pricing-resolved=true
pricing-readable=false
audit-resolved=true
orders:shared-v1:price-for-shared-v1
~~~

Only the resolution status of audit changed. App does not need to add `requires com.example.audit` if it does not directly read audit's API; selecting audit as a root and granting readability to app are two separate decisions.

## 9. Observing Module Resolution

When you need to see how the JVM selects roots and follows dependencies, use:

~~~powershell
java --show-module-resolution --module-path mods -m com.example.app/com.example.app.Main
~~~

The beginning of the output looks like:

~~~text
root com.example.app
com.example.app requires com.example.orders
com.example.orders requires com.example.pricing
com.example.orders requires com.example.shared
com.example.pricing requires com.example.shared
~~~

If `--add-modules com.example.audit` is added, the log will show audit as an additional root and list its dependencies.

You can inspect the active configuration in code with:

~~~java
ModuleLayer.boot().modules().stream()
        .map(Module::getName)
        .sorted()
        .forEach(System.out::println);
~~~

Or check a specific module:

~~~java
boolean present =
        ModuleLayer.boot().findModule("com.example.audit").isPresent();
~~~

The methods above inspect the boot layer. If the application creates its own module layers using the `ModuleLayer` API, inspect that layer instead of assuming every module resides in the boot layer.

## 10. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Module is on the module path, yet `FindException` occurs at runtime | Module is not observable or a required dependency could not be resolved | Check the module path, module name, and `requires` clauses |
| Optional module does not appear in the boot layer | Not in the dependency closure and not selected as a root | Add it with `--add-modules` or design appropriate service binding |
| App cannot import API of a transitive dependency | Intermediate dependency uses regular `requires` instead of `requires transitive` | Declare transitive if the intermediate module's public API genuinely exposes types from the dependency |
| Dependency is resolved, yet app cannot read it | Present in dependency closure, but no readability edge exists to that module | Check direct `requires` or `requires transitive` along the dependency path |
| Adding `ALL-MODULE-PATH` causes runtime failure | Resolves extra unnecessary modules, causing conflicts or split packages | Add only the specific roots the application needs |
| `--limit-modules` prevents the app from starting | A required dependency lies outside the observable module set | Add the required module to the limit set or remove the inappropriate limit |
| App runs in IDE but fails with the launcher | IDE automatically adds root modules, module path, or VM options | Compare the actual launch commands, especially `-m`, `--add-modules`, and module path |

## 11. Runtime Configuration Design Checklist

- Identify the main module selected as root when launching with `-m`.
- List direct dependencies in `module-info.java` using `requires`.
- Compute the dependency closure by following each module's `requires` directives.
- Use `requires transitive` only when a module's public API needs to propagate readability to a dependency.
- Use `requires static` for dependencies needed at compile time that may be absent at runtime.
- Add optional modules with `--add-modules` when they must be resolved despite having no `requires` path from the root.
- Avoid adding the entire module path when only one or a few optional modules are needed.
- Use `--limit-modules` to restrict the observable module set, not as a root selector.
- Use `--show-module-resolution` to verify roots and the dependency closure.
- Inspect the right module layer when the application creates custom layers.
- Distinguish between a resolved module, a module that code can read, and a package that a module can access; these are related concepts but not identical.

Selecting root modules determines the starting point of the runtime configuration. Java follows mandatory dependencies to resolve the entire required module graph; `requires transitive` controls how readability is propagated through module APIs, while `--add-modules` allows optional modules to be brought into the configuration. When these three mechanisms are clearly distinguished, a modular application can launch with just the right set of modules, easy to verify and with minimal unexpected dependencies.

# Distinguishing Observable Modules from Resolved Modules

## 1. Two Concepts Describing Different Stages

In the Java Platform Module System (JPMS), **observable module** and **resolved module** describe two different states in the process of discovering and selecting modules.

- **Observable module:** a module definition that can be found by a `ModuleFinder` in the configured search locations. That module is a candidate the system can consider during resolution.
- **Resolved module:** a module selected into a `Configuration` after the resolution algorithm processes the set of root modules and their dependency relationships.

A module can be observable without being resolved. Placing a module on the module path lets the system locate its definition; that does not mean the module automatically participates in the running configuration.

For example, the module path has three modules:

- `com.example.app`: main application.
- `com.example.lib`: library that the application declares in `requires`.
- `com.example.metrics`: standalone module, not requested by the application.

All three modules are observable because `ModuleFinder` finds them on the module path. If `com.example.app` is the only root module, the configuration resolved via `requires` directives will contain the application, the library, and the necessary platform dependencies; `com.example.metrics` may still remain unresolved.

**Key takeaway:** observable means the system *can find* the module; resolved means the module *has been selected into the configuration*.

## 2. Which Modules Are Observable?

A module is observable when a module finder in the current search context can locate its definition. Common sources include:

### 2.1. Platform Modules in the Runtime Image

The JDK provides platform modules in the runtime image. You can obtain a module finder for this source with:

~~~java
ModuleFinder systemFinder = ModuleFinder.ofSystem();
~~~

Examples: `java.base`, `java.logging`, `java.sql`, and other modules provided by the runtime image of the JDK in use.

Not every platform module is resolved into every application. They are observable, yet are only selected when they belong to the root set, are a required dependency, or are brought in through another resolution mechanism.

### 2.2. Modules on the Module Path

Use `ModuleFinder.of(...)` to find modules in one or more locations:

~~~java
ModuleFinder applicationFinder =
    ModuleFinder.of(Paths.get("mods"));
~~~

The module path can contain:

- **Modular JAR:** a JAR with a `module-info.class` descriptor.
- **Exploded module:** a directory containing `module-info.class` at its root along with compiled packages.
- **Automatic module:** a JAR without a module descriptor that is placed on the module path. The JDK generates a descriptor automatically for that JAR according to module naming rules.

A JAR placed on the classpath belongs to the corresponding class loader's unnamed module. That JAR does not automatically become a named module just because it is present in the application. The same JAR without a descriptor can be treated as an automatic module if placed on the module path.

### 2.3. Module Finder Is for Discovery, Not Resolution

Two commonly used methods:

~~~java
Optional<ModuleReference> reference =
    applicationFinder.find("com.example.metrics");

Set<ModuleReference> allReferences =
    applicationFinder.findAll();
~~~

- `find(name)` checks whether the finder locates a module by name.
- `findAll()` returns the module definitions observed by the finder.

The result of `find` or `findAll` is evidence that a module can be found. It does not indicate whether the module is included in the application's resolved configuration.

## 3. How Are Modules Resolved?

JPMS resolves modules based on a set of **root modules**. The root set defines the starting point for building the configuration.

Basic workflow:

1. Determine the root modules to resolve.
2. Locate the definition of each root module in the observable module sources.
3. Read the `requires` directives in the descriptor.
4. Continue locating and resolving the mandatory dependencies of the selected modules.
5. Validate the module graph, such as module names, mandatory dependencies, and package conflicts.
6. Create a `Configuration` containing the resolved modules and the readability relationships between them.

If a mandatory dependency cannot be found in the appropriate sources or parent configuration, resolution fails. A module neither selected as a root nor depended on by the roots may remain observable without appearing in the configuration.

### 3.1. Where Do Root Modules Come From?

When launching an application by module name:

~~~bash
java --module-path mods -m com.example.app/com.example.app.Main
~~~

`com.example.app` is the root module requested for launch. The modules it declares in `requires` will be examined next during resolution.

Additional roots can be supplemented with the `--add-modules` option:

~~~bash
java --module-path mods --add-modules com.example.metrics -m com.example.app/com.example.app.Main
~~~

Now `com.example.metrics` is added to the root set. Provided its definition and required dependencies are valid, the module is included in the configuration.

Some commonly used special values:

- `--add-modules ALL-MODULE-PATH`: adds all observable modules on the module path as roots.
- `--add-modules ALL-SYSTEM`: adds observable system modules as roots.

The `--limit-modules` option can restrict the set of modules considered in the runtime environment. It is useful when you need to constrain the application's module universe.

### 3.2. Role of requires

`requires` directives create dependency relationships in the module graph. Example:

~~~java
module com.example.app {
    requires com.example.lib;
}
~~~

When `com.example.app` is a root, the system must find and resolve `com.example.lib` because it is a mandatory dependency.

The `transitive` modifier propagates readability to modules reading the current module. It affects the readability graph and the set of dependencies to process.

The `static` modifier indicates a dependency that is mandatory at compile time yet optional at runtime. Therefore, during runtime resolution, a dependency declared only with `requires static` does not have to be present unless requested by another relationship.

### 3.3. Service Binding Can Add Modules

When resolution includes service binding, modules providing services matching `uses` directives can be added to the configuration via `provides`.

The API has two notable resolution methods:

- `Configuration.resolve(...)`: resolves the module graph based on roots and dependency relationships.
- `Configuration.resolveAndBind(...)`: performs resolution with service binding, potentially adding provider modules.

Consequently, the list of modules in the actual configuration can be broader than direct `requires` dependencies. When reading `--show-module-resolution` output, distinguish root/requires lines from binds lines added due to service binding.

## 4. Complete Example: Observable but Not Resolved

The example has three modules. The application depends only on the library; the metrics module is standalone and not requested.

### 4.1. Source Structure

~~~text
src/
├── com.example.app/
│   ├── module-info.java
│   └── com/example/app/Main.java
├── com.example.lib/
│   ├── module-info.java
│   └── com/example/lib/Message.java
└── com.example.metrics/
    ├── module-info.java
    └── com/example/metrics/Metrics.java
~~~

### 4.2. Application Module Descriptor

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.lib;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.lib.Message;

public class Main {
    public static void main(String[] args) {
        System.out.println("app uses " + Message.value());
    }
}
~~~

### 4.3. Library Module Descriptor

File `src/com.example.lib/module-info.java`:

~~~java
module com.example.lib {
    exports com.example.lib;
}
~~~

File `src/com.example.lib/com/example/lib/Message.java`:

~~~java
package com.example.lib;

public class Message {
    public static String value() {
        return "resolved dependency";
    }
}
~~~

### 4.4. Metrics Module Descriptor

File `src/com.example.metrics/module-info.java`:

~~~java
module com.example.metrics {
    exports com.example.metrics;
}
~~~

File `src/com.example.metrics/com/example/metrics/Metrics.java`:

~~~java
package com.example.metrics;

public class Metrics {
}
~~~

The metrics module has a valid descriptor yet is not requested by `com.example.app`.

### 4.5. Compiling All Three Modules

Run from the directory containing `src`:

~~~bash
javac --module-source-path src -d mods -m com.example.app,com.example.lib,com.example.metrics
~~~

After compilation, the `mods` directory contains three exploded modules. All three definitions can be found by the module finder.

### 4.6. Running the Application with app as the Only Root

~~~bash
java --module-path mods -m com.example.app/com.example.app.Main
~~~

Output:

~~~text
app uses resolved dependency
~~~

The application runs because `com.example.app` and its `com.example.lib` dependency are resolved. `com.example.metrics` is unnecessary for the application, so it is not selected into the configuration by the requires relationships.

### 4.7. Inspecting via Java API

Create a `Probe.java` file outside the modules:

~~~java
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Paths;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class Probe {
    public static void main(String[] args) {
        ModuleFinder finder = ModuleFinder.of(Paths.get(args[0]));

        Set<String> observable = finder.findAll().stream()
            .map(ref -> ref.descriptor().name())
            .collect(Collectors.toCollection(TreeSet::new));

        Configuration appConfiguration =
            ModuleLayer.boot().configuration().resolve(
                ModuleFinder.ofSystem(),
                finder,
                Set.of("com.example.app")
            );

        Set<String> resolved = appConfiguration.modules().stream()
            .map(module -> module.name())
            .collect(Collectors.toCollection(TreeSet::new));

        System.out.println("Observable on module path: " + observable);
        System.out.println("Resolved from app root: " + resolved);
        System.out.println("metrics observable: "
            + finder.find("com.example.metrics").isPresent());
        System.out.println("metrics resolved from app root: "
            + appConfiguration.findModule("com.example.metrics").isPresent());

        Configuration withMetricsRoot =
            ModuleLayer.boot().configuration().resolve(
                ModuleFinder.ofSystem(),
                finder,
                Set.of("com.example.app", "com.example.metrics")
            );

        System.out.println("metrics resolved when added as root: "
            + withMetricsRoot.findModule("com.example.metrics").isPresent());
    }
}
~~~

Compile and run the probe program:

~~~bash
javac -d probe Probe.java
java -cp probe Probe mods
~~~

Output:

~~~text
Observable on module path: [com.example.app, com.example.lib, com.example.metrics]
Resolved from app root: [com.example.app, com.example.lib, java.base]
metrics observable: true
metrics resolved from app root: false
metrics resolved when added as root: true
~~~

The output shows:

- `finder.findAll()` finds all three modules on the module path.
- `Configuration.modules()` lists only the modules resolved in the configuration built from the `com.example.app` root.
- `com.example.metrics` is observable yet not resolved.
- When metrics is added as a root, `Configuration.findModule(...)` confirms the module is resolved.

The example uses `Configuration.resolve(...)` to clearly illustrate `requires` dependencies. If `resolveAndBind(...)` is used or JVM startup is observed, service binding may add other provider modules.

## 5. Tools for Inspecting Observable and Resolved Modules

### 5.1. Listing Observable Modules

Use:

~~~bash
java --module-path mods --list-modules
~~~

The `--list-modules` option lists the observable modules seen by the launcher in the current search configuration, including system modules and modules on the module path.

This command is useful when you need to confirm whether a module is found. It does not prove that every listed module participates in the application's configuration.

### 5.2. Viewing Resolution at Launch

Use:

~~~bash
java --show-module-resolution --module-path mods -m com.example.app/com.example.app.Main
~~~

The `--show-module-resolution` option prints information about roots, requires relationships, and service bindings during startup. This is a practical way to see which modules are brought into the runtime configuration.

Output may differ across JDKs due to differing sets of installed system modules and service providers. Focus on the root names, requires lines, and binds lines relevant to your application.

### 5.3. Inspecting via API

| API | Question Answered |
|---|---|
| `ModuleFinder.find(name)` | Does the finder locate a module definition by name? |
| `ModuleFinder.findAll()` | Which module definitions does the finder observe? |
| `Configuration.modules()` | Which modules are in the configuration? |
| `Configuration.findModule(name)` | Does the configuration contain a module by name? |
| `ModuleLayer.boot().configuration()` | What is the configuration of the current boot layer? |

Do not use `ModuleFinder.findAll()` to conclude that a module has been resolved. To check resolved status, inspect `Configuration.modules()` or `Configuration.findModule(name)` on the exact configuration under inspection.

## 6. Distinguishing from Readability, Exports, and Class Loading

These concepts are related yet not synonymous:

| Concept | Meaning |
|---|---|
| Observable | Module definition can be found via a module finder |
| Resolved | Included in a configuration after the resolution process |
| Readable | A module has a readability relationship to another module |
| Exported | Package is exposed to other modules per the exports directive |
| Loaded | Class has been loaded into the JVM by a class loader |

A resolved module does not mean every other module can read it. Readability is determined by module graph relationships, specifically `requires` and `requires transitive` directives.

A readable module also does not mean every package in it is accessible. Packages must be appropriately exported; deep reflection rights are governed by `opens`.

A resolved module also does not mean every class in the module has been loaded or initialized. Class loading happens on demand as the program runs.

## 7. Common Errors and How to Handle Them

| Symptom | Cause | Resolution |
|---|---|---|
| Module does not appear in `ModuleFinder.findAll()` | Wrong module path, wrong name, or module location not searched by the finder | Check the path, module descriptor name, and the finder in use |
| Module appears in `--list-modules` but is absent from configuration | Module is observable yet is neither a root nor a required dependency | Use `--add-modules` if you want to select that module as a root |
| Launch reports root module not found | Wrong root name or module is not observable in the current module path | Check the name after `-m`, the module path, and `--list-modules` output |
| Resolution fails due to missing dependency | A requires directive points to a module that cannot be found | Place the dependency on the module path or fix the descriptor to match the actual dependency |
| Configuration contains more modules than expected | Additional roots, transitive dependencies, or service binding | Read root, requires, and binds lines in `--show-module-resolution` |
| `Configuration.findModule()` returns empty | Module does not belong to the configuration being inspected | Check the right configuration, root set, and dependencies |
| Confusing a JAR on the classpath with an observable module | JARs on the classpath belong to the unnamed module | Place modular JARs or automatic modules on the module path when using JPMS |
| Package conflict during resolution | Two named modules contain the same package, causing an invalid split package in the configuration | Organize packages so each package belongs to an appropriate single named module |

## 8. Practical Rules

- Treat the module path as the place providing discoverable module definitions.
- Clearly identify root modules before analyzing the module graph.
- Use `ModuleFinder` to check observability and `Configuration` to check resolution results.
- When an application needs a module even though it is not declared via requires, consider `--add-modules` or an appropriate root configuration.
- Check service binding if the runtime brings extra provider modules into the configuration.
- Distinguish resolved from readable, exported, and loaded when diagnosing errors.
- Use `--list-modules` to inspect the observable set and `--show-module-resolution` to inspect resolution at runtime.

## 9. Key Takeaways

A module can exist on the module path and be found by the JVM yet not participate in the running application. It becomes resolved only when selected as a root, required by an already-selected module, or added via a resolution mechanism such as service binding.

Therefore, when investigating module errors:

1. Check whether the module is observable.
2. Check the root set of the configuration.
3. Check requires directives and service binding.
4. Check whether the module is actually in the configuration.
5. Only then check readability, exports, and class loading.

Following this ordered analysis clearly pinpoints whether the failure occurred while finding the module definition or while building the module graph.
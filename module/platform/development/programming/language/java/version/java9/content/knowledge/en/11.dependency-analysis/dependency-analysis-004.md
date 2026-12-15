# Checking Descriptors and Redundant Dependencies with jdeps --check

JPMS (Java Platform Module System) uses module descriptors to declare the modules a module needs to read, exported packages, and service relationships. Over time, a descriptor can retain a `requires` directive that is no longer needed or a qualified export whose grantee module does not actually use it.

The `jdeps` tool included with the JDK provides the `--check` option to analyze compiled modules. This option helps compare the current descriptor against dependencies inferred from bytecode, inspect the reduced dependency graph, and detect unused qualified exports.

Two items need to be distinguished:

- **Redundant requires:** compare the `Module descriptor` section with `Suggested module descriptor`. A `requires` present in the current descriptor but absent from the suggestion may not be needed for the static dependencies that `jdeps` observes.
- **Unused qualified exports:** `jdeps` can explicitly list in `Unused qualified exports` packages that are exported with restrictions to modules that do not use those packages.

`jdeps` only analyzes and reports information. The tool does not modify `module-info.java` or overwrite JARs on its own.

## 1. What Is jdeps --check Used For?

`jdeps` is Java's dependency analysis tool, distributed with the JDK. The `--check` option analyzes one or more named modules specified by module name.

Basic syntax:

~~~bash
jdeps --module-path mods --check com.example.app
~~~

Where:

- `jdeps` is the JDK dependency analysis tool.
- `--module-path mods` specifies where to locate the application and library modules to analyze.
- `--check` requests analysis of the named module(s).
- `com.example.app` is the module name in the module descriptor, which does not necessarily match the JAR filename.

You can check multiple modules in one run using a comma-separated list of module names:

~~~bash
jdeps --module-path mods --check com.example.app,com.example.api
~~~

When clear output is needed, run one module at a time so it is easy to compare each module's descriptor against its corresponding suggestion.

### 1.1. Important Output Sections

Depending on the JDK version and the checked module, the output may include these sections:

| Output section | Meaning |
|---|---|
| Module descriptor | Directives currently present in the compiled module descriptor |
| Suggested module descriptor | Descriptor proposed based on dependency analysis |
| Transitive reduced graph | Module graph after removing readability edges inferred indirectly |
| Unused qualified exports | Qualified exports where the target module does not use the exported package |

Example descriptor section:

~~~text
[Module descriptor]
  requires com.example.api;
  requires mandated java.base (@24.0.2);
  requires java.sql (@24.0.2);
~~~

These are the current `requires` that `jdeps` read from the compiled module.

Suggested section:

~~~text
[Suggested module descriptor for com.example.client]
  requires com.example.api;
  requires mandated java.base;
~~~

If `java.sql` appears in `Module descriptor` but not in `Suggested module descriptor`, `jdeps` found no required bytecode dependency on `java.sql` within the analysis scope of that module. This is a signal to review removing `requires java.sql`.

The `mandated java.base` line is the foundational dependency mandated implicitly by the module system. Do not treat it as a redundant `requires` added by the project author.

### 1.2. What Is the Transitive Reduced Graph?

A module can read another module indirectly through `requires transitive`. For example, if A reads B and B declares `requires transitive C`, then A can also read C through the module graph.

The `Transitive reduced graph` presents the graph after removing readability edges already implied by other transitive edges. This section helps reveal the required dependency relationships in the module configuration without repeating every implicitly readable edge.

Do not confuse the reduced graph with the list of all JARs or libraries packaged in the application. It is a graph of module readability relationships.

## 2. Checking Unneeded requires Directives

A module may have used a library previously and then had its source code changed. The `requires` directive can still remain in `module-info.java` even though current bytecode no longer references that module.

For example, the client module declares:

~~~java
module com.example.client {
    requires com.example.api;
    requires java.sql;
}
~~~

Suppose the classes of `com.example.client` only call APIs in `com.example.api` and use no classes from `java.sql`. `jdeps` may suggest a descriptor without `requires java.sql`.

### 2.1. Reading the Suggested Module Descriptor Section

When running:

~~~bash
jdeps --module-path out --check com.example.client
~~~

Compare the two sections:

~~~text
[Module descriptor]
  requires com.example.api;
  requires mandated java.base (@24.0.2);
  requires java.sql (@24.0.2);

[Suggested module descriptor for com.example.client]
  requires com.example.api;
  requires mandated java.base;
~~~

In this example:

- `com.example.api` remains in the suggestion because client bytecode uses APIs from that module.
- `java.sql` is in the current descriptor but absent from the suggestion.
- `java.base` is the foundational platform module and is marked `mandated`.

The suggestion indicates that `requires java.sql` may be redundant with respect to the analyzed bytecode.

### 2.2. Do Not Remove requires Based on a Single Output Line

`jdeps` analyzes static dependencies observable from compiled classes and module descriptors. It cannot infer every runtime need determined by external configuration.

Before removing a `requires`, check:

- Whether the application loads classes by string name via reflection.
- Whether a framework reads configuration to load implementations or drivers.
- Whether service providers are discovered via `uses`/`provides` or service configuration.
- Whether the module exposes public APIs using types from the dependent module.
- Whether other profiles, plugins, or execution paths were excluded from the analysis run.

A dependency absent from direct bytecode can still be used dynamically. Treat `Suggested module descriptor` as a prompt for review, then run tests across realistic runtime configurations.

## 3. Detecting Unused Qualified Exports

A qualified export restricts an exported package to one or more specific modules.

Example:

~~~java
module com.example.api {
    exports com.example.api to
        com.example.client,
        com.example.legacy.client;
}
~~~

In this example, both `com.example.client` and `com.example.legacy.client` are permitted to access package `com.example.api`.

If `com.example.legacy.client` does not use that package, the qualified export to that module may be obsolete. When checking the API module:

~~~bash
jdeps --module-path out --check com.example.api
~~~

`jdeps` may display:

~~~text
[Unused qualified exports in com.example.api]
  exports com.example.api to com.example.legacy.client
~~~

This indicates that the qualified export to `com.example.legacy.client` is not used within the scope of modules analyzed by `jdeps`.

### 3.1. Why Must You Check the API Module?

To find redundant `requires`, you typically check consumer modules because you need to know which modules a consumer actually uses.

To find unused qualified exports, check the module that owns the exported package. `jdeps` needs the source module's descriptor and the grantee modules present on the module path.

Do not run `--check` only on the main application and conclude that all qualified exports of libraries have been checked. Check API-providing modules as well when your goal is to audit exports.

### 3.2. Unused Qualified Export Does Not Mean Immediate Removal

Before removing a qualified export:

- Confirm whether the target module is still supported in other releases.
- Check external plugins or applications not present on the current module path.
- Confirm that the target module does not still use the package via another deployment configuration or version.
- Evaluate compatibility impact if the package was a published contract for that module.

`jdeps` knows only the modules and bytecode within the analysis scope. It does not know every module that may be deployed in the future.

Additionally, `--check` focuses on identifying unused qualified exports. The absence of warnings does not mean all unqualified exports are in use; unrestricted exports cannot be fully evaluated from a single existing module set alone.

## 4. Complete Example: Finding Redundant requires and Unused Qualified Exports

The example uses three modules:

- `com.example.api` provides an API package and exports it to two clients.
- `com.example.client` uses the API but declares an unnecessary `requires java.sql`.
- `com.example.legacy.client` reads the API module but does not use the exported package.

Directory structure:

~~~text
src/
├── com.example.api/
│   ├── module-info.java
│   └── com/example/api/
│       └── Formatter.java
├── com.example.client/
│   ├── module-info.java
│   └── com/example/client/
│       └── Main.java
└── com.example.legacy.client/
    ├── module-info.java
    └── com/example/legacy/
        └── LegacyMain.java
~~~

### 4.1. API Module

File `src/com.example.api/module-info.java`:

~~~java
module com.example.api {
    exports com.example.api to
        com.example.client,
        com.example.legacy.client;
}
~~~

File `src/com.example.api/com/example/api/Formatter.java`:

~~~java
package com.example.api;

public final class Formatter {
    private Formatter() {
    }

    public static String upper(String value) {
        return value.toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

The API module exports package `com.example.api` to two client modules.

### 4.2. Client Module with Redundant Dependency

File `src/com.example.client/module-info.java`:

~~~java
module com.example.client {
    requires com.example.api;
    requires java.sql;
}
~~~

File `src/com.example.client/com/example/client/Main.java`:

~~~java
package com.example.client;

import com.example.api.Formatter;

public class Main {
    public static void main(String[] args) {
        System.out.println(Formatter.upper("module check"));
    }
}
~~~

`Main` only uses `Formatter`. No classes from `java.sql` are referenced in this module's bytecode.

### 4.3. Legacy Client Module Not Using the Exported Package

File `src/com.example.legacy.client/module-info.java`:

~~~java
module com.example.legacy.client {
    requires com.example.api;
}
~~~

File `src/com.example.legacy.client/com/example/legacy/LegacyMain.java`:

~~~java
package com.example.legacy;

public class LegacyMain {
    public static void main(String[] args) {
        System.out.println("legacy client does not use the API package");
    }
}
~~~

This module reads `com.example.api` but neither imports nor calls any type in package `com.example.api`. Therefore, the qualified export to this module is a candidate for removal after confirming deployment scope.

### 4.4. Compiling All Three Modules

From the directory containing `src`, create the output directory:

~~~bash
mkdir -p out
javac -d out --module-source-path src -m com.example.api,com.example.client,com.example.legacy.client
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -d out --module-source-path src -m com.example.api,com.example.client,com.example.legacy.client
~~~

Run the client to verify the program works:

~~~bash
java --module-path out -m com.example.client/com.example.client.Main
~~~

Stdout output:

~~~text
MODULE CHECK
~~~

### 4.5. Checking the Consumer Descriptor

Run:

~~~bash
jdeps --module-path out --check com.example.client
~~~

Illustrative output on JDK 24:

~~~text
com.example.client
  [Module descriptor]
    requires com.example.api;
    requires mandated java.base (@24.0.2);
    requires java.sql (@24.0.2);
  [Suggested module descriptor for com.example.client]
    requires com.example.api;
    requires mandated java.base;
  [Transitive reduced graph for com.example.client]
    requires com.example.api;
    requires mandated java.base;
~~~

How to read it:

- `Module descriptor` contains `requires java.sql`.
- `Suggested module descriptor` no longer contains `requires java.sql`.
- `com.example.api` is retained because the client uses `Formatter`.
- `java.base` is the `mandated` platform dependency.

In this example, `java.sql` is a redundant dependency for `com.example.client`'s bytecode. After reviewing dynamic execution paths and runtime configuration, you can edit `module-info.java` to remove `requires java.sql`.

### 4.6. Checking the API Module Descriptor

Run:

~~~bash
jdeps --module-path out --check com.example.api
~~~

Illustrative output:

~~~text
com.example.api
  [Module descriptor]
    requires mandated java.base (@24.0.2);
  [Suggested module descriptor for com.example.api]
    requires mandated java.base;
  [Transitive reduced graph for com.example.api]
    requires mandated java.base;
  [Unused qualified exports in com.example.api]
    exports com.example.api to com.example.legacy.client
~~~

Module `com.example.client` uses the API package, so the qualified export to it remains necessary. Module `com.example.legacy.client` does not use the package, so `jdeps` lists the corresponding qualified export as unused.

Module paths and version annotations in the output vary by project location and running JDK. The section headers and directives are the key basis for comparison.

## 5. Updating Descriptors After Review

If you confirm `java.sql` is not needed for runtime or public API, update the client's `module-info.java`:

~~~java
module com.example.client {
    requires com.example.api;
}
~~~

If you confirm the legacy client is no longer a supported grantee module, update the API descriptor:

~~~java
module com.example.api {
    exports com.example.api to com.example.client;
}
~~~

After editing:

1. Recompile all related modules.
2. Re-run the application and integration tests.
3. Run `jdeps --check` on both the consumer and the API module.
4. Confirm the suggested descriptor no longer flags dependencies needing review.
5. Confirm qualified exports have no redundant targets within the supported module scope.

`jdeps` does not perform these changes automatically. Developers must decide and edit `module-info.java`, then recompile to produce the updated descriptor.

## 6. Limitations of jdeps --check

### 6.1. Static Analysis Does Not See Every Dynamic Dependency

`jdeps` analyzes bytecode and module metadata. Some dependencies created at runtime may not appear as ordinary class references:

- Classes loaded via `Class.forName` with names read from configuration files.
- Plugins discovered from directories or external metadata.
- Drivers, implementations, or adapters selected via configuration.
- Reflection accessing classes or members by name.
- Resources and services looked up via runtime mechanisms.

Before removing a `requires`, check these execution paths. If a dependency only serves an optional profile or plugin, clearly document that configuration's scope.

### 6.2. Module Path Scope Affects Results

If the module being analyzed or a dependent module is missing from the module path, `jdeps` cannot build the full graph. Include the necessary application and library modules on the module path.

System modules come from the running JDK unless an alternative system module configuration is specified. When analyzing an application targeting a different runtime, use the matching JDK or appropriate system module path.

### 6.3. Do Not Confuse --check with Other jdeps Options

| Option | Purpose |
|---|---|
| `--check module` | Prints the descriptor, analyzed dependencies, reduced graph, and unused qualified exports |
| `--list-deps` | Lists analyzed module dependencies |
| `--list-reduced-deps` | Lists dependencies after removing implied readability edges |
| `--print-module-deps` | Prints a comma-separated list of module names, useful when preparing `jlink` |
| `--missing-deps` | Finds missing dependencies |
| `--generate-module-info dir` | Generates an initial `module-info.java` for unmodularized JARs |

If the goal is to audit existing descriptors and find unused qualified exports, use `--check`. If the goal is to get the module list required for a custom runtime image, `--print-module-deps` is more suitable.

## 7. Workflow for Reviewing Suggested Dependencies

1. Identify the exact module and artifact version to inspect.
2. Ensure related modules are present on the module path.
3. Run `jdeps --check` for each consumer to view the current descriptor and suggested descriptor.
4. Compare `requires` between the two sections to identify dependencies for review.
5. Run `jdeps --check` on API-providing modules to check for unused qualified exports.
6. Check dependencies used via reflection, services, configuration, plugins, or resources.
7. Confirm that `requires transitive`, `requires static`, and service directives still match the module contract.
8. Edit `module-info.java` once the engineering decision is made.
9. Recompile and run tests on the target runtime.
10. Re-run `--check` to verify the descriptor after editing.

## 8. Checklist

- [ ] Used `jdeps` from a JDK matching the target runtime.
- [ ] The module under inspection is on the module path.
- [ ] Read the `Module descriptor` section.
- [ ] Compared against the `Suggested module descriptor` section.
- [ ] Reviewed `requires` present in the descriptor but absent from the suggestion.
- [ ] Accounted for `requires mandated java.base`.
- [ ] Read `Transitive reduced graph` when checking readability relationships.
- [ ] Ran `--check` on API modules to check for unused qualified exports.
- [ ] Considered dynamic dependencies via reflection, services, plugins, and configuration.
- [ ] Did not remove dependencies based on a single static analysis result alone.
- [ ] Recompiled and ran tests after editing descriptors.

## 9. References

- [Java SE 26 — jdeps command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html): `--check` syntax, module path, dependency graph, and analysis options.
- [Java Language Specification, Java SE 26 — Module Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html): `requires`, `exports`, qualified exports, and module descriptors.
- [Java Platform Module System — Module Resolution](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.7.5): how the module system resolves modules and readability relationships.
- [Dev.java — Organizing Code into Modules](https://dev.java/learn/organizing/modules/): practical guide to JPMS and module design.

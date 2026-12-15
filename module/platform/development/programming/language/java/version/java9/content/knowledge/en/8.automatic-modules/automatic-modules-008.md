# Gradually Migrating a Library to an Explicit Descriptor in JPMS

## Objective

A Java library can be used in a modular system before the library itself has a module descriptor file. When a JAR lacks `module-info.class` yet is placed on the module path, Java can treat it as an **automatic module**. This supports an incremental migration process.

The goal of this article is to migrate a library from an automatic module to an **explicit module** with `module-info.java`, while preserving the stability of the module name applications are already using.

After this article, you will be able to:

- Identify the module name of an existing JAR.
- Keep the module name stable using Automatic-Module-Name.
- Analyze dependencies and generate a draft module descriptor.
- Design requires, exports, requires transitive, requires static, uses, provides, and opens.
- Migrate from an automatic module to an explicit module without consumers having to change their dependency name.
- Verify the modular JAR and dependent applications before releasing.

## 1. Automatic modules as a transitional step

JPMS was introduced in Java 9. A library might not yet have `module-info.java` and still be usable by modular applications if the JAR is placed on the module path. In that case, the module finder can treat the JAR as an automatic module.

Automatic modules have several broad behaviors to support migration:

- Have a module name for consumers to declare `requires`.
- Export all packages of the JAR to modules that read it.
- Can read other modules according to automatic module rules.
- Do not yet express an API contract clearly bounded by a module descriptor.

For example, a library JAR is published without `module-info.class`. A modular application can still declare:

~~~java
module com.acme.app {
    requires com.acme.math;
}
~~~

If the JAR is recognized as module `com.acme.math`, the application can import public types in the library's packages.

This is a useful compatibility mechanism when a library and consuming applications cannot migrate simultaneously. However, an automatic module does not make clear which packages are supported APIs and which are purely internal implementation. Moving to an explicit module lets the library define that contract.

## 2. Stabilizing the module name before releasing a descriptor

The module name must remain stable across library releases. If a JAR has neither a module descriptor nor a self-declared name, Java derives the automatic module name from the JAR file name. Derived names can change when artifact names or versions change.

For example, the file names:

~~~text
acme-math-1.2.0.jar
acme-math-1.3.0.jar
~~~

could produce different automatic module names if the module name is derived solely from the file name.

To keep the name fixed, add the Automatic-Module-Name attribute to the manifest:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.acme.math
~~~

When the JAR is placed on the module path, the automatic module name is `com.acme.math`. Applications can declare `requires com.acme.math` without depending on the JAR file name.

When the library later gains `module-info.java`, keep the same name:

~~~java
module com.acme.math {
    exports com.acme.math.api;
}
~~~

The name in the explicit descriptor must keep the exact identifier published to consumers. Do not rename the module just because the library has moved from an automatic to an explicit module.

## 3. Inventorying the library before adding module-info.java

Before writing the descriptor, determine what the library actually contains and which modules it depends on.

### Inspecting the existing JAR

Use:

~~~bash
jar --describe-module --file libs/acme-math.jar
~~~

For a JAR without a descriptor but with Automatic-Module-Name, the output indicates it is an automatic module and shows the recognized name.

If there is no Automatic-Module-Name, determine the automatic module name derived from the JAR name. Publish a stable name before consumers depend long-term on a derived name.

### Analyzing dependencies

Use `jdeps` to analyze classes and dependencies:

~~~bash
jdeps --multi-release 17 --recursive --summary libs/acme-math.jar
~~~

You can ask `jdeps` to generate a draft module-info.java:

~~~bash
jdeps --generate-module-info build/generated-module-info libs/acme-math.jar
~~~

The tool can suggest package exports and `requires` based on the dependencies it detects. The generated output is only a starting point: it does not fully know API design intent, which packages should stay internal, which dependencies belong to the public contract, or which packages are only accessed by frameworks via reflection.

Therefore, read and edit the suggested descriptor. Do not blindly place every package found by the tool into exports.

### Listing packages and dependencies

| Component | Question to Answer |
|---|---|
| API packages | Are consumers permitted to import and use them long-term? |
| Implementation packages | Can they be kept internal to the module? |
| Direct dependencies | Does library code use types from the dependency? |
| Dependencies in public signatures | Do consumers need to read the dependency to use the API? |
| Service providers | Does the library register implementations for a service? |
| Reflection | Do frameworks need deep access to packages or members? |
| Split packages | Is a package split across another JAR or module? |

Inspect dependencies at both compile time and runtime. A library may call a dependency directly in its implementation without needing to make that dependency part of its public API.

## 4. Designing an explicit module descriptor

The module descriptor is the `module-info.java` file at the root of the module's source. Minimal example:

~~~java
module com.acme.math {
    exports com.acme.math.api;
}
~~~

This descriptor states that:

- The module is named `com.acme.math`.
- Package `com.acme.math.api` is the exported API.
- Other packages are not exported unless a corresponding directive is present.
- `java.base` is implicitly required.

### requires: declaring dependencies

If the library's implementation uses another module, declare `requires`:

~~~java
module com.acme.math {
    requires com.acme.units;
    exports com.acme.math.api;
}
~~~

The name in `requires` is a module name, not a JAR name or package name. The dependency must be present on the module path at compile time and runtime according to its usage scope.

### requires transitive: dependencies part of the API contract

Use `requires transitive` when types from a dependency appear in public API signatures and consumers need to read that dependency to use the API.

~~~java
module com.acme.math {
    requires transitive com.acme.units;
    exports com.acme.math.api;
}
~~~

Consumers only need `requires com.acme.math` yet can also read `com.acme.units` through the transitive relationship.

Do not use `transitive` merely because the library has a dependency. If a dependency is only called inside the implementation and does not appear in the API contract, a regular `requires` is more appropriate.

### requires static: dependencies needed only at compile time

~~~java
module com.acme.math {
    requires static com.acme.annotations;
    exports com.acme.math.api;
}
~~~

`requires static` is for dependencies needed at compile time that may be optional at runtime, such as annotations processed only during the build. If runtime logic genuinely needs the dependency, the dependency must still be present at runtime.

### exports: exposing only API packages

An automatic module exports all packages. When migrating to an explicit module, intentionally select which packages to expose:

~~~java
module com.acme.math {
    exports com.acme.math.api;
}
~~~

Package `com.acme.math.internal` is not exported in this example. Another module reading `com.acme.math` still cannot use the internal package via standard modular APIs.

You can use qualified exports when a package is intended only for specific modules:

~~~java
module com.acme.math {
    exports com.acme.math.spi to com.acme.plugin;
}
~~~

This exposes an SPI to the specified target module. Use it when there is a clear consumer boundary.

### uses and provides: ServiceLoader integration

If the library consumes a service, declare the service contract:

~~~java
module com.acme.math {
    exports com.acme.math.spi;
    uses com.acme.math.spi.Strategy;
}
~~~

If another module provides an implementation:

~~~java
module com.acme.math.fast {
    requires com.acme.math;
    provides com.acme.math.spi.Strategy
        with com.acme.math.fast.FastStrategy;
}
~~~

`uses` declares the module consumes the service; `provides ... with ...` declares the provided implementation. If consumers need to implement the service themselves, the package containing the service interface must be exported. When migrating to an explicit module, verify service provider metadata and module descriptors so service discovery continues to work.

### opens: opening only packages needing deep reflection

Automatic modules permit broader access. Explicit modules encapsulate more strictly by default. If a framework needs deep reflection into a model package, open that specific package to the framework module:

~~~java
module com.acme.math {
    exports com.acme.math.api;
    opens com.acme.math.model to com.acme.orm;
}
~~~

`opens` does not replace `exports`. `exports` is for normal API access; `opens` is for runtime deep reflection. Open only the packages and modules genuinely required, rather than opening the entire module out of habit.

## 5. Why migrating to an explicit module can break consumers

An automatic module exports every package. When migrating to an explicit module, only packages with `exports` are exposed.

Suppose a consumer previously imported:

~~~java
import com.acme.math.internal.FastCalculator;
~~~

If package `com.acme.math.internal` is not exported in the new descriptor, the consumer will no longer be able to access that package via JPMS, even though class `FastCalculator` remains public.

This is usually a sign the consumer was relying on implementation details. Before releasing the descriptor:

1. Find the packages consumers actually import.
2. Classify packages into supported API and internal implementation.
3. If consumers need that functionality long-term, design a stable public API instead of exporting all internals.
4. If a package must be exposed to a specific plugin, consider qualified exports.
5. Test representative consumers on the module path with the new descriptor.

A descriptor change can expose hidden dependencies that the automatic module previously allowed. Treat it as an API contract change and test before releasing.

## 6. Phased migration process

### Phase 1: Publish a stable automatic module name

If the library does not yet have a stable module name, add `Automatic-Module-Name` to the manifest. Release an intermediate version so consumers can switch to `requires` with the stable name.

Example:

~~~text
Automatic-Module-Name: com.acme.math
~~~

At this stage, the library still need not contain `module-info.class`. Modular consumers use the name `com.acme.math` as an automatic module.

### Phase 2: Inventory dependencies and packages

- Use `jar --describe-module` to confirm the module name.
- Use `jdeps` to analyze dependencies.
- Identify API packages, internal packages, services, and reflection needs.
- Check for split packages and duplicate module names among dependencies on the module path.
- Note any consumers using internal packages.

You can use `jdeps --generate-module-info` to create a draft, but manual review is required.

### Phase 3: Write module-info.java

Keep the name `com.acme.math`. Add the necessary `requires`, `exports` for API packages, `uses`/`provides` for services, and narrowly scoped `opens` for frameworks.

Example:

~~~java
module com.acme.math {
    requires com.acme.units;
    exports com.acme.math.api;
    exports com.acme.math.spi;
    uses com.acme.math.spi.Strategy;
}
~~~

The descriptor above is illustrative. Keep only directives that truly match the library's dependencies and contract.

### Phase 4: Compile and package the explicit module

Compile the library with the target JDK:

~~~bash
javac --release 17 -d out src/module-info.java src/com/acme/math/api/Calculator.java
~~~

For projects with multiple packages or many source files, configure source path/module source path or use a build tool to compile everything. Package:

~~~bash
jar --create --file build/libs/com.acme.math.jar -C out .
~~~

Inspect the packaged descriptor:

~~~bash
jar --describe-module --file build/libs/com.acme.math.jar
~~~

The output should show the name `com.acme.math` and the expected exported packages. If the output still identifies the JAR as an automatic module, check whether `module-info.class` is at the root of the JAR.

### Phase 5: Test consumers without changing the dependency name

A modular consumer already declared:

~~~java
module com.acme.app {
    requires com.acme.math;
}
~~~

Keep the consumer's module descriptor unchanged, swap the automatic JAR for the explicit JAR, and re-run:

~~~bash
javac --release 17 --module-path libs -d app-out --module-source-path app-src -m com.acme.app
java --module-path "libs;app-out" -m com.acme.app/com.acme.app.Main
~~~

The consumer still requires `com.acme.math`. If API packages and the dependency contract are preserved properly, the consumer source code can continue compiling and running.

### Phase 6: Verify dependencies and real behavior

- Run `jdeps --check` on the packaged module.
- Check the deployment module path with `java --validate-modules`.
- Run library and consumer tests.
- Test `ServiceLoader` if `uses`/`provides` are present.
- Test reflection-using frameworks if `opens` is present.
- Test the application running with an actual module path.
- Check the build's dependency tree to avoid pulling in multiple versions or colliding module names.

Only release when the descriptor, artifact, and consumer tests are consistent.

## 7. Runnable example: automatic module to explicit module

The following example simulates two versions of the same library. The consumer application keeps its module descriptor and source code unchanged; only the library artifact is replaced.

### Library source

File `com/acme/math/api/Calculator.java`:

~~~java
package com.acme.math.api;

public final class Calculator {
    public int add(int left, int right) {
        return left + right;
    }
}
~~~

In the initial version, the library has no `module-info.java`. The JAR manifest contains:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.acme.math
~~~

Compile the library class:

~~~bash
javac --release 17 -d auto-classes src/com/acme/math/api/Calculator.java
~~~

Package the automatic JAR using the manifest containing the `Automatic-Module-Name` attribute:

~~~bash
jar --create --file com.acme.math-auto.jar --manifest MANIFEST.MF -C auto-classes .
~~~

### Consumer source

File `app-src/com.acme.app/module-info.java`:

~~~java
module com.acme.app {
    requires com.acme.math;
}
~~~

File `app-src/com.acme.app/com/acme/app/Main.java`:

~~~java
package com.acme.app;

import com.acme.math.api.Calculator;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Calculator().add(20, 22));
    }
}
~~~

Compile and run the consumer with the automatic module:

~~~bash
javac --release 17 --module-path com.acme.math-auto.jar -d app-out --module-source-path app-src -m com.acme.app
java --module-path "com.acme.math-auto.jar;app-out" -m com.acme.app/com.acme.app.Main
~~~

Stdout:

~~~text
42
~~~

### Adding an explicit descriptor to the same library

New `module-info.java` file:

~~~java
module com.acme.math {
    exports com.acme.math.api;
}
~~~

Compile the library:

~~~bash
javac --release 17 -d explicit-classes src/module-info.java src/com/acme/math/api/Calculator.java
~~~

Package:

~~~bash
jar --create --file com.acme.math-explicit.jar -C explicit-classes .
~~~

Inspect:

~~~bash
jar --describe-module --file com.acme.math-explicit.jar
~~~

Key output:

~~~text
com.acme.math
exports com.acme.math.api
requires java.base mandated
~~~

Use the explicit JAR instead of the automatic JAR, keeping consumer source unchanged:

~~~bash
javac --release 17 --module-path com.acme.math-explicit.jar -d app-out --module-source-path app-src -m com.acme.app
java --module-path "com.acme.math-explicit.jar;app-out" -m com.acme.app/com.acme.app.Main
~~~

Stdout is still:

~~~text
42
~~~

The example was compiled with `javac --release 17` and run on JDK 24. Both stages print `42`. The module name `com.acme.math` and consumer source code did not change; the difference is that the second JAR contains an explicit module descriptor.

## 8. Verifying the descriptor after migration

The following commands are useful in a pipeline:

~~~bash
jar --describe-module --file build/libs/com.acme.math.jar
jdeps --module-path build/libs --check com.acme.math
java --validate-modules --module-path build/mods
~~~

- `jar --describe-module` confirms name, exports, requires, uses/provides, and main class metadata if present.
- `jdeps --check` verifies descriptor dependency consistency and outputs the dependency graph.
- `java --validate-modules` checks modules found on the module path, including issues such as split packages.

Beyond these commands, compile and run at least one real consumer. A descriptor may be syntactically valid yet still lack exports, requires, or opens that the consumer ecosystem needs.

## 9. Common errors during migration

| Symptom | Cause | Resolution |
|---|---|---|
| Consumer reports module not found | Name in `requires` differs from JAR/module descriptor name, or module path is missing the artifact | Use `jar --describe-module` and check the module path |
| Consumer cannot access a package that previously worked | Explicit module does not yet `exports` that package | Determine whether the package is API or implementation; export only supported API |
| Consumer cannot read a type in a public signature | Missing `requires transitive` on the API-providing module | Add `transitive` only when the dependency truly belongs to the API contract |
| Framework cannot access private fields | Missing `opens` for the package needing reflection | Open the right package to the right framework module |
| ServiceLoader does not find implementation | Missing `uses`/`provides` or mismatched provider metadata | Check the service contract and service declarations |
| Module resolver reports split package | Package is split across multiple named modules | Consolidate the package into one module or redesign the namespace |
| Module name changes with JAR name | Previously the automatic module name was derived from the file name | Publish a stable `Automatic-Module-Name` and preserve that name in the descriptor |
| `jdeps` suggests an overly broad descriptor | The tool infers only from dependencies and does not know the API contract | Manually review `exports`/`requires` |

## 10. Principles for releasing modular libraries

- Preserve the module name already published to consumers when migrating from an automatic to an explicit module.
- Export only packages belonging to the supported API.
- Declare dependencies according to their role: `requires`, `requires transitive`, or `requires static`.
- Declare `uses`/`provides` for services if the library uses the service mechanism.
- Open reflection with narrowly scoped `opens` when frameworks genuinely need it.
- Do not let packages be split across named modules in the same module layer.
- Inspect the packaged JAR, not just the source descriptor.
- Compile and run a representative consumer with the new explicit JAR.
- Verify the runtime dependency graph and module path matching the deployment environment.

## Conclusion

Migrating a library to an explicit module should be a controlled change to the module contract. Stabilize the name with `Automatic-Module-Name`, inventory dependencies and packages, design `module-info.java` with appropriate `exports`/`requires`, and test consumers before and after swapping the artifact.

The key verification point is that the module name remains unchanged and consumers still compile and run with the new descriptor. At that point, the library has transitioned from an automatic module to an explicit module, with clearly exposed APIs and better-controlled implementation boundaries in modern Java.
# `requires transitive`, `requires static`, and API boundaries

In Java 27, the **Java Platform Module System (JPMS)** allows a library to expose usable packages and explicitly declare which modules it depends on. The two special modifiers of `requires`—**`transitive`** and **`static`**—directly affect the **dependency graph**, **client code compilation**, and **runtime module resolution**.

Misunderstanding `requires transitive` easily causes a public API to return a type that consuming modules cannot access. Misunderstanding `requires static` easily results in an application that starts in development but fails when accessing a type absent at runtime.

This lesson belongs to the **Modules and Library Packaging** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and related topics** module. The content is based on JPMS rules and JDK tools applicable in Java SE 27; outdated packaging mechanisms are not used as design guidance.

After this lesson, you will be able to:

- Distinguish `requires`, `requires transitive`, `requires static`, and combining the two modifiers.
- Read the **readability** graph accurately and understand why `public` visibility alone is insufficient to access a type from another module.
- Choose `requires transitive` when a dependency's type is part of the library's **public API**.
- Use `requires static` for dependencies that may genuinely be absent at runtime, without assuming a module placed on the module path is already resolved.
- Distinguish `requires` from `exports`, `opens`, and encapsulation boundaries.
- Compile, run, and inspect an application composed of multiple named modules with JDK 27.

## 1. What boundaries does JPMS add beyond packages?

A **named module** has a name and a `module-info.java` declaration, for example:

```java
module com.example.billing {
    requires java.logging;
    exports com.example.billing.api;
}
```

This declaration carries two sets of meaning:

1. `requires java.logging;` creates a module dependency so `com.example.billing` can **read** module `java.logging`.
2. `exports com.example.billing.api;` exposes types with appropriate visibility in that package to modules that read `com.example.billing`.

For a class in module `A` to use a `public` type `X` belonging to module `B`, normally **two conditions** must both hold:

- **Readability:** `A` reads `B` via `requires` or another appropriate read relationship.
- **Accessibility:** the package containing `X` is **exported** by `B` to `A`, and the type/member itself satisfies Java's access rules.

`public` **does not bypass** an unexported package. Conversely, having only `requires B` does not grant access to `B`'s internal packages.

Any module other than `java.base` always has an implicit dependency on `java.base`; there is no need to write `requires java.base;`. Do not use `requires static java.base;`, as the `static` modifier on `java.base` is rejected by the language.

## 2. Four ways to declare dependencies

Suppose `api.module` uses `dependency.module`:

| Declaration inside `api.module` | When compiling `api.module` | At runtime, must the dependency be resolved? | Does a client module read the dependency through `api.module`? |
|---|---|---|---|
| `requires dependency.module;` | Module must be provided | **Yes**, as a standard dependency | **No**, not from this line alone |
| `requires transitive dependency.module;` | Module must be provided | **Yes** | **Yes**, transitively |
| `requires static dependency.module;` | Module must be provided | **No**; optional at runtime | **No**, not from this line alone |
| `requires static transitive dependency.module;` | Module must be provided | **No**; optional at runtime | **Yes** at compile time; at runtime only if that module is resolved |

The `static` and `transitive` modifiers can appear together; `requires transitive static dependency.module;` is also valid syntax. Being **optional at runtime** and **propagating readability** are two independent axes of a declaration.

**Note:** the table above describes dependencies and readability, **not** automatic exporting of the dependency's packages. The dependency module must still `exports` the appropriate packages if client modules are to access types inside it.

## 3. `requires transitive`: bringing a dependency into the API contract

Consider three modules `demo.app`, `demo.api`, and `demo.types`:

```mermaid
flowchart LR
    A["demo.app"] -->|"requires"| B["demo.api"]
    B -->|"requires transitive"| C["demo.types"]
    A -.->|"implied readability"| C
```

The module descriptors:

```java
// In module demo.types:
module demo.types {
    exports demo.types;
}
```

```java
// In module demo.api:
module demo.api {
    requires transitive demo.types;
    exports demo.api;
}
```

```java
// In module demo.app:
module demo.app {
    requires demo.api;
}
```

Here:

- `demo.api` reads `demo.types`.
- `demo.app` reads `demo.api` **and** gets implied readability to `demo.types`, even though `demo.app`'s descriptor has no `requires demo.types;`.
- Readability to `demo.types` can continue propagating if `demo.types` also declares other `requires transitive` dependencies.
- `demo.app` can only use appropriate packages exported by `demo.types`; internal packages do not become public.

This is **transitive readability**, not "copying module C's source code or classes into module B."

### 3.1. Why do public APIs often need `requires transitive`?

Suppose module `demo.types` provides:

```java
package demo.types;

public record Money(long cents) {}
```

And module `demo.api` publishes:

```java
package demo.api;

import demo.types.Money;

public interface InvoiceCalculator {
    Money calculate(int quantity);
}
```

Clients of `demo.api` need to know the `Money` type when calling `calculate(...)`, declaring variables, or interacting with the return signature:

```java
import demo.api.InvoiceCalculator;
import demo.types.Money;

Money result = calculator.calculate(3);
```

If `demo.api` only has `requires demo.types;`, then **client modules do not get implied readability** to `demo.types`. With only `requires demo.api;`, importing `demo.types.Money` in a client module will be rejected by the compiler. `requires transitive demo.types;` expresses that the dependency contributes to the library's **public contract**, so clients need to read that module.

Conversely, if `demo.api` uses a data-processing library **only internally in its implementation** without exposing its types in the API, `requires dependency.module;` is usually sufficient and avoids unnecessary dependency propagation.

### 3.2. Signature forms that easily leak dependencies unintentionally

Review components in exported APIs such as:

- Return types and parameter types of `public`/`protected` methods.
- `public`/`protected` fields, constructors, superclasses, and implemented/extended interfaces.
- Generic type arguments, wildcard bounds, and type parameter bounds.
- Checked exceptions in `throws` clauses.
- Public annotation types and metadata that API consumers must process.

For example, `List<Money> calculate(...)` **still exposes the `Money` type**, even though the outer type in the signature is `java.util.List`. Placing another module's type inside a generic parameter **does not** eliminate the type dependency.

## 4. `requires static`: mandatory at compile time, optional at runtime

Defined by JLS §7.7.1: the `static` modifier makes a dependency **mandatory at compile time** but **optional at runtime**.

```java
module demo.api {
    requires static demo.annotations;
    exports demo.api;
}
```

This means:

1. When compiling `demo.api`, the compiler must see the definition of module `demo.annotations` and any types referenced in source code.
2. When running an application using `demo.api`, the module resolver **does not automatically locate and add** `demo.annotations` to the module graph just because of `requires static`.
3. If `demo.annotations` is already brought into the graph by another regular dependency or `--add-modules`, `demo.api` will have a readability edge to it under module resolution rules.
4. If executing code or reflection actually needs a type that is absent at runtime, the program **can fail** when loading or linking the type, or when executing the branch needing that type. `requires static` does not create a fallback automatically and does not turn a dependency into a library that is "present whenever needed."

Appropriate usage example: a library uses an annotation with `RetentionPolicy.SOURCE` to assist compile-time checks, without referencing the annotation at runtime.

### 4.1. "Present on the module path" does not mean "resolved"

Distinguish between:

| Concept | Meaning |
|---|---|
| **Observable module** | A module that can be found in source/module path/system modules at the corresponding phase |
| **Resolved module** | A module actually included in the graph built from the root modules |
| **Readable module** | A module that the current module has permission to read in the graph |
| **Exported package** | A package whose owning module grants language-level type access to modules with appropriate readability |

A module can be **observable** yet not resolved at runtime. Merely placing `demo.annotations` on `--module-path` does not force the runtime resolver to add it to the graph just for `requires static demo.annotations;`.

If you genuinely want to add an available optional module to the root set at startup:

```bash
java --module-path mods --add-modules demo.annotations --module demo.app/demo.app.Main
```

This illustrative command **does not fix source code on its own**. Depending on the case, a regular dependency of another module might also bring `demo.annotations` into the graph. If another module requires `demo.annotations` unconditionally and the module artifact does not exist, startup can fail during resolution.

### 4.2. Do not treat every "occasionally used" library as `requires static`

If the startup path **always** instantiates a class or executes an operation requiring that dependency, declaring `requires static` does not magically make it optional. A genuinely optional feature also requires:

- Separating types and execution paths that depend on the optional library.
- Checking presence/suitability via an intentional mechanism and handling the absent case.
- Running, testing, and packaging **both with** and **without** that dependency.

Do not use `requires static` to disguise a dependency that is effectively mandatory.

## 5. Combining `static` with `transitive`

Declaration:

```java
module demo.api {
    requires static transitive demo.optionaltypes;
    exports demo.api;
}
```

Combines both policies:

- **Compile time:** `demo.api` requires `demo.optionaltypes`; client modules reading `demo.api` receive implied readability to `demo.optionaltypes` transitively.
- **Runtime:** `demo.optionaltypes` is **not** required to be resolved solely because of this line. Only if it is actually resolved via another root/dependency does the corresponding transitive readability apply in the runtime graph.

This combination can be necessary when an API contract references a type from an optional module **while some ways of using the API never load that type at runtime**. However, this design needs careful review: a client calling a method whose signature involves the optional type can hit runtime errors if that module is absent.

**Recommendation:** if a type is a mandatory core part of the API, usually use `requires transitive` instead of `requires static transitive`. If only an advanced feature needs the dependency, consider extracting the integration into a separate module with an appropriate API or service provider. Do not assume "static + transitive" always makes a dependency both public and safe when missing.

## 6. `requires` does not replace `exports` or `opens`

JPMS separates **module readability** from **package accessibility**:

| Directive | Primary effect | What it does not do automatically |
|---|---|---|
| `requires M;` | Current module reads `M` | Does not expose its own packages or `M`'s packages |
| `requires transitive M;` | Clients receive propagated readability to `M` | Does not automatically export unexported packages of `M` |
| `exports p;` | Modules reading the current module can access public types in `p` | Does not automatically add `requires` for clients |
| `exports p to M;` | Exports package `p` only to module `M` | Does not grant other modules the same access |
| `opens p;` / `opens p to M;` | Allows deep reflection into package `p` within the specified scope | Does not replace `exports` for normal source access |

Example describing a library module with a public package and an internal package:

```java
module com.example.storage {
    requires java.logging;
    exports com.example.storage.api;
}
```

If `com.example.storage.internal` is not exported, a `public` class in that package **does not become an external module API**. Adding `requires transitive com.example.storage` in another module does not alter this encapsulation rule either.

When a framework needs reflection into a specific package, use `opens package.name to framework.module;` if clearly justified. Do not open an entire module just to fix a single access error.

**Note:** `exports p to M` or `opens p to M` directives must be declared in the module that owns **package `p`**; a client module cannot force another module to export a package using `requires`.

## 7. Complete example with four named modules

The following example simultaneously demonstrates:

1. `demo.app` only `requires demo.api` yet still accesses `demo.types.Money` because `demo.api requires transitive demo.types`.
2. `demo.api` uses an annotation from `demo.annotations` at compile time via `requires static`.
3. The program still runs **without** module `demo.annotations` at runtime, because the annotation has `SOURCE` retention and the program does not need that type at runtime.

### 7.1. Directory layout

```text
src/
  demo.annotations/
    module-info.java
    demo/annotations/BuildChecked.java
  demo.types/
    module-info.java
    demo/types/Money.java
  demo.api/
    module-info.java
    demo/api/InvoiceService.java
  demo.app/
    module-info.java
    demo/app/Main.java
```

Each directory directly under `src` matches the **module name**. Inside each module are `module-info.java` and the source package path.

### 7.2. Data type module: `demo.types`

File `src/demo.types/module-info.java`:

```java
module demo.types {
    exports demo.types;
}
```

File `src/demo.types/demo/types/Money.java`:

```java
package demo.types;

public record Money(long cents) {
    public Money {
        if (cents < 0) {
            throw new IllegalArgumentException("Số tiền không được âm");
        }
    }
}
```

`Money` is a public record, yet consuming modules can only access it if they **read** `demo.types` and `demo.types` exports the package containing the record.

### 7.3. Compile-time annotation module: `demo.annotations`

File `src/demo.annotations/module-info.java`:

```java
module demo.annotations {
    exports demo.annotations;
}
```

File `src/demo.annotations/demo/annotations/BuildChecked.java`:

```java
package demo.annotations;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface BuildChecked {}
```

`BuildChecked` in this example is just a **marker annotation**; by itself it runs no validator or annotation processor. `SOURCE` means the annotation is not retained in the compiled class file, making it ideal for illustrating a compile-only dependency.

### 7.4. Public library module: `demo.api`

File `src/demo.api/module-info.java`:

```java
module demo.api {
    requires transitive demo.types;
    requires static demo.annotations;

    exports demo.api;
}
```

File `src/demo.api/demo/api/InvoiceService.java`:

```java
package demo.api;

import demo.annotations.BuildChecked;
import demo.types.Money;

@BuildChecked
public final class InvoiceService {
    public Money total(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Số lượng không được âm");
        }
        return new Money(100L * quantity);
    }
}
```

The `total(...)` method returns `Money`, so `demo.types` is part of the API exposed to clients. `BuildChecked` appears only in source code and does not participate in the runtime logic of `InvoiceService`.

### 7.5. Application module: `demo.app`

File `src/demo.app/module-info.java`:

```java
module demo.app {
    requires demo.api;
}
```

File `src/demo.app/demo/app/Main.java`:

```java
package demo.app;

import demo.api.InvoiceService;
import demo.types.Money;

public final class Main {
    public static void main(String[] args) {
        Money result = new InvoiceService().total(3);
        System.out.println("Total: " + result.cents());
    }
}
```

`demo.app` **does not declare** `requires demo.types;`, yet still uses `Money` thanks to the transitivity of `demo.api`. There are no references to `demo.annotations` in the application code.

## 8. Compiling and running the example with JDK 27

The commands below run from the directory containing `src/`. After creating all files according to the structure in section 7:

```bash
javac --module-source-path src -d mods --module demo.annotations,demo.types,demo.api,demo.app
java --module-path mods --module demo.app/demo.app.Main
```

Output:

```text
Total: 300
```

`javac --module-source-path src` recognizes module sources by directory; `-d mods` generates output per module. `java --module-path mods --module demo.app/demo.app.Main` runs class `demo.app.Main` in module `demo.app`. Preview features do not need to be enabled.

### 8.1. Running without placing `demo.annotations` in runtime

To verify the `requires static` dependency, copy only the three modules actually needed at runtime into the `runmods` directory. **PowerShell** example (run inside your practice directory, not the Java 27 module source directory in the learning repository):

```powershell
New-Item -ItemType Directory -Force -Path runmods | Out-Null
Copy-Item -Recurse -Path mods/demo.types -Destination runmods/demo.types
Copy-Item -Recurse -Path mods/demo.api -Destination runmods/demo.api
Copy-Item -Recurse -Path mods/demo.app -Destination runmods/demo.app

java --module-path runmods --module demo.app/demo.app.Main
```

The output is still `Total: 300`. `runmods` **does not contain** `demo.annotations`, yet the application does not load an annotation used only in source code. This proves *runtime optionality* for this specific example; it does **not** prove that every `requires static` module can be omitted without error.

On Linux or macOS, replace the copy step with copying the three corresponding module directories in the shell. The decisive point is that **the runtime module path contains only `demo.types`, `demo.api`, and `demo.app`**.

### 8.2. What happens if `requires transitive` is changed to `requires`?

Try editing **in your own practice copy**:

```java
// Replacing "requires transitive demo.types;" in demo.api:
requires demo.types;
```

After recompiling the modules, `demo.app` no longer receives implied readability to `demo.types`, so `import demo.types.Money;` in `Main.java` will fail to compile. There are two solutions with different design meanings:

1. **Restore `requires transitive demo.types;` in `demo.api`** if `Money` is a component clients use through the API the library intends to expose.
2. **Add `requires demo.types;` to `demo.app`** if the application intentionally owns that direct dependency rather than relying on a transitive API. In that case, the app module is more tightly coupled to library structure details.

Do not use `--add-reads` or encapsulation-breaking flags as a default substitute for a proper module descriptor. They have specialized use cases (diagnostics/testing/integration), not sustainable API design.

## 9. API boundaries: export only what is intentional

Consider a library with the logical structure:

```text
com.example.payment/
  module-info.java
  com/example/payment/api/PaymentService.java
  com/example/payment/internal/DatabaseAdapter.java
```

Descriptor:

```java
module com.example.payment {
    requires java.sql;
    exports com.example.payment.api;
}
```

Package `com.example.payment.internal` is not exported. Even though `DatabaseAdapter` is declared `public` in that package, client modules still cannot access that type through normal compilation. This is **module-level strong encapsulation**.

When designing a library module:

- Export packages containing the **contract** that clients are permitted to use.
- Keep implementation classes, adapters, serializers, and storage details in unexported packages when they are not part of the API.
- Avoid putting internal types into `public`/`protected` signatures in exported packages; `public` alone does not make a type in an internal package usable by clients.
- If a framework needs deep reflection, open the **minimal package** with `opens ... to ...` rather than automatically exporting everything.
- When referencing types from a third-party module in the API, evaluate `requires transitive` and its impact on library versioning and compatibility.

## 10. Implementation dependencies should not be propagated gratuitously

Not every dependency in a library should use `requires transitive`. For example:

```java
module com.example.reports {
    requires java.logging;
    requires transitive com.example.reportmodel;
    exports com.example.reports.api;
}
```

Suppose:

- `com.example.reports.api.ReportService` accepts or returns `com.example.reportmodel.Report`.
- `java.logging.Logger` is used only inside the library's implementation code.

Then:

- `requires transitive com.example.reportmodel;` makes sense because `Report` is a type belonging to the client API.
- `requires java.logging;` is sufficient because clients do not need to use `Logger` just to call the reporting API.

This mindset prevents consumers of a library from unintentionally depending on a host of modules that only serve implementation details. However, do not change a dependency to `static` just because you do not want it propagated; `static` is about **runtime optionality**, not keeping a dependency private. To avoid propagating a dependency, use a regular `requires`.

## 11. Risks when a public API depends on optional types

A design worth careful consideration:

```java
module com.example.clientapi {
    requires static transitive com.example.optionalmodel;
    exports com.example.clientapi;
}
```

If public signatures in `com.example.clientapi` contain types from `com.example.optionalmodel`:

- Clients can compile when that optional dependency **is present**.
- At runtime when the optional module is **not resolved**, operations that must load, use, or link the optional type can fail.
- Code paths that never touch the optional type **may** continue working, but that depends on the code, linking, and related libraries; you cannot promise the entire API is safe when the dependency is missing.

If many users only need the core application, a more controllable solution is often **splitting out an integration module**:

```mermaid
flowchart LR
    A["com.example.core: core contract"] --> B["Core application"]
    C["com.example.optional.integration"] --> A
    C --> D["Additional library module"]
```

Applications depending only on core do not need to put the additional library's types on the compile/runtime path. The integration module can be installed or brought into the graph when the user actually selects that feature. When using `ServiceLoader`, declare and test `uses`/`provides` properly per contract; `requires static` alone does not configure a plugin mechanism.

## 12. Reading the module graph instead of guessing from JARs

A JAR on the module path can be **observable** without being in the runtime graph. Mental workflow:

```mermaid
flowchart TD
    A["Select root modules"] --> B["Resolve mandatory requires"]
    B --> C["Add transitive dependencies and compute readability"]
    C --> D{"Is optional module resolved from elsewhere?"}
    D -->|Yes| E["Create appropriate readability edge"]
    D -->|No| F["Do not add solely for requires static"]
    E --> G["Check exported packages and access permissions"]
    F --> G
```

This is a high-level diagram and does not simulate all details of the resolution algorithm. The `java.lang.module` specification details the **enumeration** and **readability graph** steps, along with the optionality of `requires static`.

Do not conflate the following layers:

1. **Module path:** where the JVM can find module definitions.
2. **Module resolution:** the process of selecting which modules participate in the graph.
3. **Readability:** dependency edges within the graph.
4. **Exports/opens:** package access and deep reflection permissions.
5. **Java accessibility:** `public`, `protected`, and type/member access rules.

The fact that a JAR contains a certain class does not automatically make that class accessible to code in a named module.

## 13. Inspecting dependencies and module descriptors with JDK tools

### 13.1. Viewing descriptors and the runtime graph

After compiling the example in section 7:

```bash
java --module-path mods --describe-module demo.api
java --show-module-resolution --module-path mods --module demo.app/demo.app.Main
```

The first command displays `demo.api`'s descriptor, including dependencies and exported packages. The second prints module resolution information at startup; you can observe `demo.app` requiring `demo.api`, and `demo.api` pulling in `demo.types`.

Do not interpret `demo.annotations` appearing **on the module path** as proof that it has been included in the runtime graph. For applications with different roots or options, the set of resolved modules can change.

### 13.2. Using `jdeps` to inspect API dependencies

`jdeps` analyzes dependencies on compiled classes/JARs/modules:

```bash
jdeps --module-path mods --api-only --module demo.api
```

`--api-only` focuses on dependencies that can appear in signatures of `public`/`protected` members, such as parameters, return types, or `throws`. It helps detect accidental exposure of dependency types through the API. It **does not** replace design reviews or testing client modules through actual compilation.

### 13.3. Compile-time warnings

Relevant warning groups can be enabled:

```bash
javac -Xlint:exports -Xlint:module --module-source-path src -d mods --module demo.annotations,demo.types,demo.api,demo.app
```

`-Xlint:exports` helps detect issues related to module exports; `-Xlint:module` provides warnings about the module system. When depending on an **automatic module**, consider adding `-Xlint:requires-transitive-automatic` to detect cases where `requires transitive` points to an automatic module lacking a stable module descriptor contract.

Do not fix warnings by exporting all packages just to silence them. Identify which APIs are genuinely intended to be public.

## 14. Library packaging: module path vs. class path

For a **modular JAR** library, `module-info.class` resides at the root of the JAR and defines the module. The following example assumes classes have been compiled into `mods/demo.api`:

```bash
jar --create --file demo.api.jar -C mods/demo.api .
```

If all four modules from the exercise are compiled, each module directory can be packaged similarly into its own JAR. When run on the **module path**, the JVM reads the descriptor and enforces JPMS rules.

If a JAR is placed on the **class path** instead of the module path, code typically belongs to the **unnamed module** and does not participate in named-module configuration in the same way. Therefore, do not assume testing on the class path verifies `requires transitive`/`requires static`. For libraries targeting JPMS, at a minimum test a **named-module consumer** running on the module path.

**Automatic modules** are helpful when moving a library without `module-info.class` onto the module path, but their names and exported packages are not guaranteed to stay stable once the library is formally modularized. For new library designs, prefer explicit descriptors and intentionally managed module names rather than relying long-term on names inferred from JAR filenames.

## 15. Common errors

| Situation | Cause | Remedy |
|---|---|---|
| App imports API type but `javac` reports package not visible | App reads `demo.api` but does not read the module containing the return type | Choose `requires transitive` when part of the public API; or have app declare direct dependency |
| `requires transitive` is present yet class is still inaccessible | Module containing the class **does not export** the package, or class lacks appropriate visibility | Check `exports` and type modifiers |
| Marking every dependency as `transitive` | Propagates implementation dependencies unnecessarily | Use `transitive` only when the API policy requires it |
| Using `requires static` for a library always called at runtime | Dependency is not resolved automatically; class-loading/linking errors can occur | Use regular `requires` if the dependency is mandatory |
| Seeing optional module on module path and assuming it is in runtime graph | Confusing observable with resolved | Check roots, `--add-modules`, and `--show-module-resolution` |
| Using `requires static transitive` to "guarantee optional API always runs" | Readability and code presence at runtime are two different things | Test absence; consider splitting out an integration module |
| `public` class in internal package is still rejected | Package is not exported | Export package only if it is truly public API |
| Using `opens` instead of `exports` for normal Java source code | `opens` is for reflection, not compile-time access like `exports` | Use the right directive for each access kind |
| Using `--add-exports` to fix encapsulation errors in production | Hides flawed API boundaries and creates coupling | Fix descriptor/API signatures or redesign packages |
| Works on class path but fails on module path | The two modes have different module models | Compile and test on the module path |
| Public method returns type from an internal-only module | Leaks implementation detail and forces dependency onto clients | Use an API-owned DTO/contract or declare `transitive` intentionally |

## 16. Pre-release API review checklist

1. **Package boundaries:** Do `exports` packages genuinely contain public API? Are any internal packages exported by mistake?
2. **Readability:** Can a client module that only `requires` the library compile when using all types in public API signatures?
3. **Transitive:** Does every `requires transitive` have a concrete justification from an API signature or usage contract?
4. **Static:** Is a `requires static` dependency genuinely allowed to be absent at runtime? Has the absent environment been tested?
5. **Combined:** If `requires static transitive` is used, which API paths remain usable when the dependency is unresolved?
6. **Exports:** Are the needed packages of dependencies actually exported to clients?
7. **Reflection:** Can minimally scoped `opens package to framework.module` be used instead of opening the entire module?
8. **Build and testing:** Have the compile-time module path, runtime module graph, and missing optional module scenarios all been tested?
9. **Compatibility:** Would renaming a module, moving packages between modules, or removing a `requires transitive` break client code?
10. **Tools:** Have `javac -Xlint:exports`, `jdeps --api-only`, and `java --show-module-resolution` been checked where appropriate?

**Rule of thumb:** `requires` answers "which modules does this module need to read"; `transitive` answers "do client modules receive this read edge implicitly"; `static` answers "can this dependency be absent at runtime"; and `exports`/`opens` determine **package access boundaries**. Do not use one directive to substitute for another's responsibility.

## 17. Official references

- [Java SE 27 — JLS §7.7: Module Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.7): `module-info.java` syntax, directives, and module declarations.
- [Java SE 27 — JLS §7.7.1: Dependences](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.7.1): `requires`, `transitive`, `static`, and dependency declaration errors.
- [Java SE 27 — JLS §7.7.2: Exported and Opened Packages](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.7.2): `exports` and `opens` boundaries.
- [Java SE 27 — java.lang.module: Module Resolution](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/package-summary.html): resolver, readability graph, and runtime optional dependencies.
- [Java SE 27 — ModuleDescriptor.Requires.Modifier](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleDescriptor.Requires.Modifier.html): `TRANSITIVE` and `STATIC` modifiers in runtime descriptors.
- [Java SE 27 — javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--module-source-path`, `--module`, and `-Xlint`.
- [Java SE 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--module-path`, `--module`, `--add-modules`, and `--show-module-resolution`.
- [Java SE 27 — jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): module dependency analysis and `--api-only`.

# Combining `static` with `transitive` for the Right Purpose in JPMS

In the Java Platform Module System (JPMS), `static` and `transitive` are two modifiers of the `requires` directive. They solve two different problems: `static` determines whether a dependency is mandatory at runtime; `transitive` determines whether module readability is propagated to dependent modules. When a dependency is needed only at compile time yet must remain visible to consumers of the module's API, you can combine them into `requires static transitive`.

## 1. Position of `requires` in the Module Descriptor

Every named module declares the modules it depends on in `module-info.java`. A basic directive has the form:

```java
module com.acme.catalog {
    requires com.acme.money;
}
```

`requires com.acme.money` creates a direct dependency from `com.acme.catalog` to `com.acme.money`. The dependent module must be locatable at compile time and must be resolved in the runtime environment of the application using that module. The `requires` directive does not bundle the dependency's code into the JAR; artifact distribution is still determined by the build system and how the application is deployed.

In JPMS, three concepts must be distinguished:

- **Dependency:** this module needs another module to compile or run.
- **Readability:** this module has permission to read public types in packages exported by another module.
- **Resolution:** the JVM determines the set of modules placed into the module layer at startup.

`static` adjusts whether a dependency is mandatory across the compile-time/runtime phases. `transitive` adjusts readability for downstream dependent modules. These two modifiers do not replace each other.

## 2. Meaning of `transitive`

When module `A` declares `requires transitive B`, every module that reads `A` is also permitted to read `B`. This is how module `A` announces that dependency `B` is part of the API contract that consumers of `A` need to access.

For example, the catalog library's API returns the `Money` type provided by module `com.acme.money`:

```java
module com.acme.catalog.api {
    requires transitive com.acme.money;
    exports com.acme.catalog.api;
}
```

```java
package com.acme.catalog.api;

import com.acme.money.Money;

public interface ProductPrice {
    Money price();
}
```

An application that only declares `requires com.acme.catalog.api;` still gets readability to `com.acme.money`, so it can use the `Money` type appearing in the API without declaring an extra direct dependency just to read that type. Module `com.acme.money` must still export the package containing `Money`; `transitive` does not automatically export packages and does not open internal packages.

The readability graph can be visualized as follows:

```text
com.acme.app
    | requires
    v
com.acme.catalog.api
    | requires transitive
    v
com.acme.money
```

`transitive` is appropriate when types or contracts of the dependency appear in the public API and consumers of the module need to read that dependency. It is not the default choice for every implementation dependency.

## 3. Meaning of `static`

When a module declares `requires static B`, module `B` is a mandatory dependency during compilation but does not have to be present during module resolution at runtime.

Example:

```java
module com.acme.catalog {
    requires static com.acme.annotations;
    exports com.acme.catalog.api;
}
```

The compiler must still locate `com.acme.annotations` on the module path at compile time to verify the types and annotations used. When running the application, this module can be absent if runtime functionality does not need to load or invoke its classes.

`static` does not mean the dependency is ignored at compile time. Nor does it automatically make the dependency optional in Maven or Gradle; build tool dependency configuration and the module descriptor are two separate configuration layers.

### Conditions for Omitting a Dependency at Runtime

The fact that the module resolver allows a missing dependency does not guarantee every program can run without it. If bytecode actually needs to load a class from that module, call its methods, instantiate its objects, or use that type along a runtime execution path, the application may encounter a linkage or class-loading error, such as `NoClassDefFoundError`.

Therefore, `requires static` is best suited for dependencies that can be omitted at runtime, such as source-only annotations with `RetentionPolicy.SOURCE`, tools, or compile-time-only contracts. If a dependency provides essential runtime types for the API, the application must still distribute that dependency, or the module should declare a mandatory runtime dependency.

## 4. Combining `static` and `transitive`

The common syntax is:

```java
requires static transitive com.acme.annotations;
```

This directive combines two effects:

1. **`static`:** the dependency must be present when compiling the module, but may be absent when resolving the application at runtime.
2. **`transitive`:** other modules depending on the current module also gain readability to this dependency.

Thus, `requires static transitive B` is appropriate when a module needs a dependency to compile and wants consumers of its API to read that dependency as well, while the dependency can be absent at runtime. A fitting case is a compile-time annotation with `SOURCE` retention, used in the API or in the API consumer's source code without needing to exist in runtime bytecode.

Do not use this combination just to reduce the number of `requires` lines. If types from `B` are part of the runtime API, or the module's code needs `B` at runtime, consider `requires transitive B` to accurately represent a mandatory dependency.

## 5. Comparing the Options

| Directive | Mandatory at Compile Time | Mandatory at Runtime | Propagated Readability | Typical Use Case |
|---|---:|---:|---:|---|
| `requires B` | Yes | Yes | No | Direct dependency; only the current module needs to read it. |
| `requires transitive B` | Yes | Yes | Yes | Runtime dependency appearing in the public API. |
| `requires static B` | Yes | No | No | Optional compile-time dependency for the module's own consumers. |
| `requires static transitive B` | Yes | No | Yes | Compile-time dependency that needs readability propagated, yet is not needed at runtime. |

Choose based on two independent questions: is the dependency needed at runtime, and do consumers of the module need readability to the dependency? Answer both questions before picking modifiers.

## 6. Complete Example: Propagating a Compile-Time Annotation

The example below has three modules:

- `com.acme.annotations` provides the `CompileTimeMarker` annotation with `RetentionPolicy.SOURCE`.
- `com.acme.api` uses the annotation and declares `requires static transitive com.acme.annotations`.
- `com.acme.app` only has `requires com.acme.api`, yet can still import and use the annotation thanks to propagated readability.

Source structure:

```text
workspace/
└── src/
    ├── com.acme.annotations/
    │   ├── module-info.java
    │   └── com/acme/annotations/CompileTimeMarker.java
    ├── com.acme.api/
    │   ├── module-info.java
    │   └── com/acme/api/Api.java
    └── com.acme.app/
        ├── module-info.java
        └── com/acme/app/Main.java
```

**Annotation module — `src/com.acme.annotations/module-info.java`:**

```java
module com.acme.annotations {
    exports com.acme.annotations;
}
```

**Annotation — `src/com.acme.annotations/com/acme/annotations/CompileTimeMarker.java`:**

```java
package com.acme.annotations;

import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.SOURCE)
public @interface CompileTimeMarker {
}
```

`RetentionPolicy.SOURCE` means the annotation is used by the compiler from source but is not retained in class files. This is the specific reason the example can omit the annotation module at runtime.

**API module — `src/com.acme.api/module-info.java`:**

```java
module com.acme.api {
    requires static transitive com.acme.annotations;
    exports com.acme.api;
}
```

**API class — `src/com.acme.api/com/acme/api/Api.java`:**

```java
package com.acme.api;

import com.acme.annotations.CompileTimeMarker;

public final class Api {
    @CompileTimeMarker
    public String message() {
        return "static + transitive";
    }
}
```

**Application module — `src/com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires com.acme.api;
}
```

**Runner class — `src/com.acme.app/com/acme/app/Main.java`:**

```java
package com.acme.app;

import com.acme.api.Api;
import com.acme.annotations.CompileTimeMarker;

public class Main {
    @CompileTimeMarker
    public static void main(String[] args) {
        System.out.println(new Api().message());
    }
}
```

### Compile and Run

Execute from the `workspace/` directory using JDK 17 or later:

```shell
javac --module-source-path src -d out -m com.acme.annotations,com.acme.api,com.acme.app
```

The compile command places all three modules on the module source path. `com.acme.app` does not declare `requires com.acme.annotations`; it can read the annotation because the API module declared a `static transitive` dependency.

To verify that the dependency can be absent at runtime, create a runtime directory containing only the API and app modules, without copying `com.acme.annotations`:

```shell
mkdir runtime
cp -R out/com.acme.api out/com.acme.app runtime/
java --module-path runtime -m com.acme.app/com.acme.app.Main
```

Stdout output:

```text
static + transitive
```

The example was compiled with JDK 24 and run with a module path containing only `com.acme.api` and `com.acme.app`; the annotation module was omitted from the runtime image. The result confirms that a source-retention annotation can have readability propagated at compile time while not needing to be present at runtime.

## 7. When Not to Use `static transitive`

- **Mandatory runtime dependencies:** if the API returns or accepts parameter types needed at runtime, do not declare it static merely to allow a missing JAR. Use `requires transitive` if API consumers also need to read that module.
- **Internal-only dependencies:** if module consumers do not need to read the dependency, do not add `transitive`. Use `requires` or `requires static` depending on runtime requirements.
- **Dependencies that are strictly implementation details:** avoid leaking internal dependencies into the module contract. Keep implementation packages unexported and declare only necessary readability.
- **Dependencies absent from the module path at compile time:** `requires static` still requires the compiler to observe the module; add the appropriate compile-time dependency to the module path.
- **Expecting dependencies to be bundled automatically:** `requires transitive` and `requires static transitive` do not copy JARs or modules into the artifact. Packaging/runtime image configuration must be handled separately.

## 8. Common Errors and How to Handle Them

| Misconception or Error | Consequence | Resolution |
|---|---|---|
| Thinking `static` means the dependency is unnecessary at compile time. | `javac` cannot resolve the module or annotation. | Place the module on the module path at compile time. |
| Using `transitive` for every dependency. | Readability spreads unnecessarily, coupling the API module to implementation details. | Propagate only dependencies that API consumers actually need to read. |
| Using `static` for essential runtime dependencies. | Class-loading or linkage errors may occur at runtime if the dependency is missing. | Use a mandatory runtime dependency and package it. |
| Assuming `transitive` automatically exports all packages. | Consumers still cannot read unexported packages. | Export the proper packages in the dependency's module descriptor. |
| Assuming `static transitive` automatically fetches the dependency at runtime. | The application lacks the module when code needs to use it. | Distribute the module at runtime when execution paths require that module. |
| Confusing JPMS with Maven/Gradle dependency scopes. | Build configuration and module graph become inconsistent. | Check both build tool dependencies and `module-info.java`. |

## 9. Selection Checklist

- Determine whether the dependency is used in source/API and whether it is required at runtime.
- If the dependency is mandatory at runtime, use `requires` or `requires transitive`.
- If the dependency is needed only at compile time and may be absent at runtime, consider `requires static`.
- Add `transitive` only if consumers of the current module need readability to the dependency.
- Use `requires static transitive` when both conditions hold; a typical example is a compile-time annotation used directly by consumers.
- If the dependency appears in the runtime API, ensure it is present in the runtime image regardless of whether the descriptor uses static.
- Verify compilation with the module path and test execution with the exact set of modules intended for deployment.

## References

- [Java Language Specification — Module Declarations and Dependencies (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.7.1)
- [Java Platform Module System — Module Resolution (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleLayer.html)
- [The `javac` Command — Module Source Path (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
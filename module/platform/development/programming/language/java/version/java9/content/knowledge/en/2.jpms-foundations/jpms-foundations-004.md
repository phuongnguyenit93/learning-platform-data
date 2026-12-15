# Module Readability and Type Accessibility in JPMS

## Objectives

In the Java Platform Module System (JPMS), a class declared `public` is not necessarily usable from another module. Accessing across a module boundary must satisfy two sets of conditions:

- **Readability:** whether the calling module can read the module containing the type to be used.
- **Accessibility:** whether the package containing the type is exported to the calling module, and whether the type/member satisfies Java's access modifier rules.

Readability is declared with `requires`; `exports` exposes a package; `public`, `protected`, package-private, and `private` continue to govern access at the language level. When frameworks need deep reflective access, `opens` plays a separate role at runtime.

## 1. Conditions to Use a Type from Another Module

Suppose application `com.acme.app` wants to use class `Point` belonging to module `com.acme.geometry`.

Providing module:

~~~java
module com.acme.geometry {
    exports com.acme.geometry.api;
}
~~~

Calling module:

~~~java
module com.acme.app {
    requires com.acme.geometry;
}
~~~

API type:

~~~java
package com.acme.geometry.api;

public final class Point {
    public Point(int x, int y) {}
}
~~~

The application can use `Point` when three conditions are satisfied simultaneously:

1. `com.acme.app` reads `com.acme.geometry`.
2. `com.acme.geometry` exports package `com.acme.geometry.api` to `com.acme.app`.
3. `Point` and the invoked constructor have appropriate access rights under Java's rules.

| Control Layer | Mechanism | Question |
|---|---|---|
| Readability | `requires` and its variants | Can the calling module read the providing module? |
| Module accessibility | `exports` | Is the package exposed to the calling module? |
| Java accessibility | `public`, `protected`, package-private, `private` | Is the type or member allowed to be accessed under language rules? |

`requires` does not automatically export packages. Likewise, `exports` does not automatically create a readability relationship from the calling module to the providing module. Both sides must be configured properly.

## 2. Module Readability

Readability is a relationship in the module graph. One module reads another when the dependency is declared and the module is successfully resolved.

### `requires`: Direct Dependency

~~~java
module com.acme.app {
    requires com.acme.geometry;
    requires java.sql;
}
~~~

A `requires` declaration states that the current module needs to read the listed modules. The compiler uses this relationship when checking types and APIs; the module resolver uses the dependency graph when launching a modular application.

`java.base` is implicitly required by every module, so declaring `requires java.base` is normally unnecessary.

### `requires transitive`: Propagating Readability to Consumers

Suppose the public API of `com.acme.geometry` has a type from `com.acme.units` in a method signature. A consumer only declares `requires com.acme.geometry` but also needs to read `com.acme.units` to use that API.

Geometry can declare:

~~~java
module com.acme.geometry {
    requires transitive com.acme.units;
    exports com.acme.geometry.api;
}
~~~

When another module requires `com.acme.geometry`, `requires transitive` causes that consumer to also read `com.acme.units`.

Notes:

- `requires transitive` propagates readability of the dependency to modules that depend on the current module.
- It does not automatically export the dependency's packages. `com.acme.units` must still export the packages the consumer needs to use.
- Use `transitive` only when the dependency is part of the API contract that consumers must read directly, such as when a type from the dependency appears in a public signature.

### `requires static`: Optional Dependency at Runtime

~~~java
module com.acme.geometry {
    requires static com.acme.annotations;
    exports com.acme.geometry.api;
}
~~~

`requires static` declares a dependency required at compile time that may be absent at runtime. Suitable cases are annotations or tools needed only at compile time. If execution logic actually calls that dependency, it still must be present at runtime; in that case use an ordinary `requires`.

### Readability Does Not Propagate Across Every `requires`

Suppose `app` declares `requires service` and `service` declares `requires model`. `app` reads `service`, but does not by default read `model` merely because `service` reads `model`. If a type from `model` appears in an API that the consumer must use, `service` may need to declare `requires transitive model`.

Choose `requires transitive` based on the API contract; do not use it for every dependency.

## 3. `exports`: Exposing Packages

A module can contain many packages, but only exported packages become APIs usable from other modules that read that module.

~~~java
module com.acme.geometry {
    exports com.acme.geometry.api;
}
~~~

Package `com.acme.geometry.api` is exported. Package `com.acme.geometry.internal` stays internal without a corresponding `exports` directive. This lets a library change its implementation with minimal impact on consumers.

### Qualified Exports

A package can be exported only to specified modules:

~~~java
module com.acme.geometry {
    exports com.acme.geometry.spi to com.acme.plugin;
}
~~~

This is a qualified export. `com.acme.plugin` is allowed to access package `com.acme.geometry.spi` if it reads `com.acme.geometry`. Other modules are not granted access by this directive.

Qualified exports are useful for SPIs or contracts among a controlled set of modules. For a broadly public API, use regular `exports`.

### `exports` Does Not Make Every Type Public

~~~java
package com.acme.geometry.api;

public class Point {
    public Point() {}

    public int x() {
        return 10;
    }

    int internalCode() {
        return 42;
    }
}
~~~

If the package is exported, external modules can use the `public` class `Point`, invoke the `public` constructor, and call `x()`. They still cannot call `internalCode()` because this method has package-private access.

JPMS decides whether a package can be accessed across a module boundary; Java access modifiers decide which types and members are accessible within that package.

## 4. Java Access Modifiers Still Apply

| Modifier | Primary Scope |
|---|---|
| `public` | Calling code has readability, package is exported, and other Java rules are met |
| `protected` | Same package or subclass access rules |
| No modifier (package-private) | Within the same package only |
| `private` | Within the declaring class and nestmate cases permitted by Java |

Common scenarios:

- `public` class in an unexported package: other modules cannot use that class across JPMS.
- `public` class in an exported package with a package-private constructor: the consumer sees the type but cannot invoke the constructor.
- `private` members cannot be called directly from Java code outside the class under normal access control.
- `protected` members remain subject to subclass rules; `exports` does not bypass this rule.

With named modules, a package must not be arbitrarily split across multiple modules. Avoid split packages because they can cause compilation or module resolution to fail.

## 5. `exports` vs. `opens`

`exports` serves regular API access across module boundaries. `opens` serves deep reflection access at runtime.

~~~java
module com.acme.domain {
    exports com.acme.domain.api;
    opens com.acme.domain.model to com.acme.orm;
}
~~~

Package `com.acme.domain.api` is exposed so modules reading `domain` can use `public` types. Package `com.acme.domain.model` is opened to `com.acme.orm` so the framework can use reflection to access non-public members when object mapping is needed.

`opens` does not replace `exports` for importing and calling ordinary APIs in source code. Conversely, `exports` does not grant permission for deep reflection on `private` fields or methods.

If all packages need to be opened for reflection, `open module` can be declared. That is a broader scope; for frameworks, open only the specific packages to the specific target modules.

## 6. When a Condition Is Missing

| Scenario | Cause | What to Check |
|---|---|---|
| Dependency module not found at runtime | Module is missing from module path or not resolved | Check `--module-path` and module name |
| Package not visible in calling module | Missing `requires` or module is not readable | Check `module-info.java` of the calling module |
| Module reads dependency but cannot access package | Package is not `exports`ed to the consumer | Check `exports` or qualified exports |
| `public` type is usable but method cannot be called | Member's modifier does not permit access | Check access modifiers |
| Framework cannot access `private` fields | Package is not opened for deep reflection | Check `opens` with appropriate scope |
| Consumer cannot read dependency type in API signature | Readability is not propagated across the API contract | Consider `requires transitive` |

Exact error messages may vary by JDK version and compilation setup. Causes typically fall into one of three groups: unreadable module, unexported package, or Java access modifier disallowing access.

## 7. Runnable Example with Two Modules

This example illustrates readability, `exports`, and Java access modifiers. The `geometry` module exports an API package and keeps an `internal` package private; `app` reads `geometry` and uses `Point`.

Directory structure:

~~~text
src/
├── com.acme.geometry/
│   ├── module-info.java
│   ├── com/acme/geometry/api/Point.java
│   └── com/acme/geometry/internal/DebugInfo.java
└── com.acme.app/
    ├── module-info.java
    └── com/acme/app/Main.java
~~~

**Geometry module — `src/com.acme.geometry/module-info.java`:**

~~~java
module com.acme.geometry {
    exports com.acme.geometry.api;
}
~~~

**Public type in API package — `src/com.acme.geometry/com/acme/geometry/api/Point.java`:**

~~~java
package com.acme.geometry.api;

public final class Point {
    private final int x;
    private final int y;

    public Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    public int x() {
        return x;
    }

    public int y() {
        return y;
    }

    String internalCode() {
        return x + ":" + y;
    }
}
~~~

**Public type in internal package — `src/com.acme.geometry/com/acme/geometry/internal/DebugInfo.java`:**

~~~java
package com.acme.geometry.internal;

public final class DebugInfo {
    public static String describe() {
        return "internal";
    }
}
~~~

`DebugInfo` is `public`, but its package is not exported.

**Application module — `src/com.acme.app/module-info.java`:**

~~~java
module com.acme.app {
    requires com.acme.geometry;
}
~~~

**Runner class — `src/com.acme.app/com/acme/app/Main.java`:**

~~~java
package com.acme.app;

import com.acme.geometry.api.Point;

public class Main {
    public static void main(String[] args) {
        Point point = new Point(3, 4);
        System.out.println("x=" + point.x() + ", y=" + point.y());
    }
}
~~~

Open a terminal in the directory containing `src/`, use JDK 17 or later, and run:

~~~bash
javac --release 17 -d out --module-source-path src -m com.acme.geometry,com.acme.app
java --module-path out -m com.acme.app/com.acme.app.Main
~~~

Exact stdout:

~~~text
x=3, y=4
~~~

The application runs because `app` declares `requires geometry`, `geometry` exports the `api` package, and `Point` along with the invoked members have `public` access.

### Trying to Remove Each Condition

The following changes are for diagnostics:

- Remove `requires com.acme.geometry` from `app`'s module descriptor: `app` cannot read `geometry` and thus cannot reference `Point`.
- Remove `exports com.acme.geometry.api` from `geometry`: `app` has readability, but the API package is not exported.
- Import `com.acme.geometry.internal.DebugInfo`: even though `DebugInfo` is `public`, the `internal` package is not exported so `app` cannot use it.
- Call `point.internalCode()`: the API package is exported and `Point` is `public`, but the package-private method does not allow code in package `app` to call it.

These tests were compiled with JDK 24. The valid case runs with stdout `x=3, y=4`; the cases with missing readability, accessing an unexported package, and calling a package-private method are all rejected by the compiler as expected.

## 8. Readability on the Classpath and Module Path

JPMS continues to support Java code running from the classpath to maintain compatibility:

- Code on the classpath belongs to the unnamed module of the corresponding class loader.
- The unnamed module can read resolved named modules.
- Named modules do not automatically read the unnamed module.
- A JAR with a module descriptor placed on the module path can be resolved as an explicit module; a JAR without a descriptor can be treated as an automatic module on the module path.

For modular applications, declare dependencies explicitly in module descriptors. When part of a system still runs on the classpath, understand the unnamed module boundary so you do not assume classpath and named-module dependency relationships are identical.

Do not export internal packages just to make external code compile. Determine whether that package is genuinely a supported contract, then decide on `exports`, qualified exports, or keeping the package internal.

## 9. Diagnostic Workflow

When the compiler reports that a type or package is inaccessible, check in order:

1. **Identify the module owning the type:** inspect the library's package and module descriptor.
2. **Check readability:** has the calling module declared `requires`? Is the dependency on the module path?
3. **Check `exports`:** is the package exported? If it is a qualified export, is the calling module in the allowed list?
4. **Check the type:** is the class, interface, or record `public`?
5. **Check the member:** does the constructor, method, or field have a modifier permitting access?
6. **Check reflection:** if a framework accesses private members, is the package `opens`ed to the framework module?
7. **Check runtime:** does the runtime module path match the compile configuration and required dependencies?

JDK tools can be used to inspect modules and dependencies:

~~~bash
java --show-module-resolution --module-path out -m com.acme.app/com.acme.app.Main
jar --describe-module --file geometry.jar
jdeps --module-path libs --check com.acme.app
~~~

These commands help inspect module resolution, JAR descriptors, and dependency consistency. Adjust module descriptors before considering command-line permission flags. `--add-exports` and `--add-opens` can be helpful during migration or framework integration, but should not serve as permanent replacements for a well-designed module contract.

## 10. Modular API Design Principles

- Export packages containing stable APIs that consumers need.
- Keep implementation packages unexported if there is no need to expose them.
- Use qualified exports only when needing to restrict specific consumers.
- Use `requires transitive` when a dependency is part of an API signature that consumers must read.
- Use `requires static` for dependencies needed only at compile time and genuinely optional at runtime.
- Use narrowly scoped `opens` for frameworks needing deep reflection.
- Continue using Java access modifiers to control types and members inside exported packages.

A modular API is easier to maintain when consumers see only intentionally published packages and types. Readability, `exports`, and access modifiers are complementary layers of control; each must be declared appropriately for its role.

## Conclusion

Readability answers whether the calling module is permitted to read the providing module. `exports` decides which packages are exposed across the module boundary. Java access modifiers decide which types and members can be called. For reflection, `opens` grants deep runtime access according to the declared scope.

When a type is inaccessible, check `requires`, `exports`, and type/member modifiers in turn. This separation speeds up error diagnosis, yields clear JPMS API design, and keeps internal implementations encapsulated in modern Java.

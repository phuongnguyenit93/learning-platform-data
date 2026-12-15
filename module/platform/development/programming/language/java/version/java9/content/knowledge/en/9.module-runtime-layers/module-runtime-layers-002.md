# Checking Readability and Package Access with `Module`

JPMS (Java Platform Module System) controls how modules see and use one another across three distinct dimensions:

- **Readability:** whether the current module can read the target module. The inspection API is `Module.canRead(Module)`.
- **Export — package exposure:** whether a package of the source module is exported to the calling module. The inspection APIs are `Module.isExported(String)` and `Module.isExported(String, Module)`.
- **Open — opening a package for reflection:** whether the source module allows the calling module deep reflection into the package. The inspection APIs are `Module.isOpen(String)` and `Module.isOpen(String, Module)`.

These three APIs answer different questions. A module may be able to read another module without being able to access an unexported package; a package may be open for reflection without being exported in the module descriptor; and the export/open check methods do not verify readability on their own.

These `Module` APIs have existed since Java 9 and reflect module state at runtime. They are useful when writing frameworks, plugin loaders, diagnostic tools, or checking access permissions before using reflection.

## 1. Obtaining the `Module` Objects to Inspect

Before calling the methods, you need the exact two `Module` objects: the calling module and the module containing the package to check.

**Get the module of the current class:**

```java
Module caller = Main.class.getModule();
```

**Get the module of an already-loaded class:**

```java
Module target = SecretInfo.class.getModule();
```

Or when only the class name is known at runtime:

```java
Module target = Class
    .forName("com.acme.secret.api.SecretInfo")
    .getModule();
```

**Get a module by name in a layer:**

```java
Module target = ModuleLayer.boot()
    .findModule("com.acme.secret")
    .orElseThrow();
```

`ModuleLayer.boot().findModule(...)` returns an `Optional<Module>`. The module must be present in the layer being queried; if it has not been resolved into the boot layer, the result is empty. When running the example below, `com.acme.other` is added as a root with `--add-modules`.

Note the check direction: `caller.canRead(target)` asks **whether caller reads target**. Reversing the two objects answers a different question.

## 2. Checking Readability with `canRead`

Syntax:

```java
boolean canRead = caller.canRead(target);
```

`canRead` returns `true` if the calling module reads the target module in the current readability graph.

Readability relationships can come from:

- Direct `requires` directives in `module-info.java`.
- Readability relationships propagated through `requires transitive`.
- Rules for automatic modules and unnamed modules.
- Readability edges added at runtime via mechanisms such as `Module.addReads` or corresponding startup options.

A named module always reads itself. An unnamed module reads all modules. Therefore, when checking code running on the classpath, `canRead` typically returns `true` for every target module.

Example:

```java
Module caller = Main.class.getModule();
Module target = SecretInfo.class.getModule();

System.out.println(caller.canRead(target));
```

If `com.acme.inspector` declares:

```java
module com.acme.inspector {
    requires com.acme.secret;
}
```

then `caller.canRead(target)` returns `true` when `target` is the `com.acme.secret` module.

If a module has no read relationship with another module, the result is `false`, even if the source module's package is exported unconditionally to all modules. `canRead` does not check whether packages are exported or open.

## 3. Checking Exports with `isExported`

There are two commonly used overloads.

**Check if a package is exported unconditionally:**

```java
boolean exportedToEveryone =
    target.isExported("com.acme.secret.api");
```

The single-parameter overload checks whether the package is exported unconditionally to all modules. A qualified export limited to specific modules will not cause this overload to return `true`.

**Check if a package is exported to a specific module:**

```java
boolean exportedToCaller =
    target.isExported("com.acme.secret.spi", caller);
```

The two-parameter overload is useful when the module descriptor uses a qualified export:

```java
module com.acme.secret {
    exports com.acme.secret.api;
    exports com.acme.secret.spi to com.acme.inspector;
}
```

In this case:

- `com.acme.secret.api` is exported unconditionally.
- `com.acme.secret.spi` is exported only to `com.acme.inspector`.
- Any other module not listed in the `to` clause does not receive that export permission.

**Important runtime detail:** `Module.isExported(packageName, other)` checks whether the package is exported **or open** to the target module. Similarly, the single-parameter overload checks whether the package is exported or open unconditionally. Therefore, if a package is only declared with `opens` to `caller`, `isExported(packageName, caller)` can still return `true` at runtime.

This does not turn `opens` into an `exports` directive in the module descriptor and does not allow source code to import that package at compile time. If you need to know specifically whether the module descriptor declares `exports` or `opens`, inspect `Module.getDescriptor().exports()` and `Module.getDescriptor().opens()` rather than inferring solely from `isExported`.

The `isExported` methods do not check whether the calling module reads the source module. Also check `canRead` when you need to verify the full access conditions across named modules.

## 4. Checking Open Packages with `isOpen`

`isOpen` checks whether a package is open for deep reflection.

**Check if a package is open unconditionally:**

```java
boolean openToEveryone =
    target.isOpen("com.acme.secret.model");
```

**Check if a package is open to a specific module:**

```java
boolean openToCaller =
    target.isOpen("com.acme.secret.model", caller);
```

Example module descriptor:

```java
module com.acme.secret {
    opens com.acme.secret.model to com.acme.inspector;
}
```

This directive allows code belonging to `com.acme.inspector` to use deep reflection on types in package `com.acme.secret.model`, such as accessing private fields or private constructors after `trySetAccessible()` succeeds.

`isOpen` differs from `isExported` in purpose:

- Export exposes an API for normal access from other modules, subject to Java access modifiers.
- Open permits deep reflection on types in the package.
- A package opened to a specific module is also considered exported to that module at runtime, but does not become a package that external source code can import.
- `isOpen` does not check whether the target module reads the source module.

An `open module` opens all of its packages for deep reflection at runtime. However, that does not automatically make all packages compile-time exported APIs in the module descriptor. An unnamed module also has its packages treated as exported and opened at runtime.

## 5. Complete Example: Checking All Three States Across Modules

The example has three named modules:

- `com.acme.secret`: module containing an API, an SPI, and an internal model.
- `com.acme.inspector`: module performing the checks.
- `com.acme.other`: standalone module that does not read `com.acme.secret`.

Structure:

```text
src/
├── com.acme.secret/
│   ├── module-info.java
│   └── com/acme/secret/
│       ├── api/SecretInfo.java
│       ├── spi/InternalSpi.java
│       └── model/Account.java
├── com.acme.inspector/
│   ├── module-info.java
│   └── com/acme/inspector/Main.java
└── com.acme.other/
    ├── module-info.java
    └── com/acme/other/Other.java
```

**Source module descriptor — `src/com.acme.secret/module-info.java`:**

```java
module com.acme.secret {
    exports com.acme.secret.api;
    exports com.acme.secret.spi to com.acme.inspector;
    opens com.acme.secret.model to com.acme.inspector;
}
```

**Unconditionally exported API package — `SecretInfo.java`:**

```java
package com.acme.secret.api;

public final class SecretInfo {
    public static String version() {
        return "1.0";
    }
}
```

**SPI package exported only to inspector — `InternalSpi.java`:**

```java
package com.acme.secret.spi;

public interface InternalSpi {
    String execute();
}
```

**Model package opened for reflection — `Account.java`:**

```java
package com.acme.secret.model;

public final class Account {
    private final String id = "A-101";

    private Account() {}
}
```

**Inspector module descriptor — `src/com.acme.inspector/module-info.java`:**

```java
module com.acme.inspector {
    requires com.acme.secret;
}
```

**Standalone module — `src/com.acme.other/module-info.java`:**

```java
module com.acme.other {
}
```

**Inspection program — `src/com.acme.inspector/com/acme/inspector/Main.java`:**

```java
package com.acme.inspector;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;

public final class Main {
    public static void main(String[] args) throws Exception {
        Module caller = Main.class.getModule();
        Module secret = Class
            .forName("com.acme.secret.api.SecretInfo")
            .getModule();
        Module other = ModuleLayer.boot()
            .findModule("com.acme.other")
            .orElseThrow();

        System.out.println("inspector reads secret: "
            + caller.canRead(secret));
        System.out.println("inspector reads other: "
            + caller.canRead(other));
        System.out.println("other reads secret: "
            + other.canRead(secret));

        System.out.println("api exported to all: "
            + secret.isExported("com.acme.secret.api"));
        System.out.println("api exported to other: "
            + secret.isExported("com.acme.secret.api", other));
        System.out.println("spi exported to all: "
            + secret.isExported("com.acme.secret.spi"));
        System.out.println("spi exported to inspector: "
            + secret.isExported("com.acme.secret.spi", caller));
        System.out.println("spi exported to other: "
            + secret.isExported("com.acme.secret.spi", other));

        System.out.println("model open to all: "
            + secret.isOpen("com.acme.secret.model"));
        System.out.println("model open to inspector: "
            + secret.isOpen("com.acme.secret.model", caller));
        System.out.println("model open to other: "
            + secret.isOpen("com.acme.secret.model", other));
        System.out.println("api open to inspector: "
            + secret.isOpen("com.acme.secret.api", caller));
        System.out.println("model exported to inspector at runtime: "
            + secret.isExported("com.acme.secret.model", caller));
        System.out.println("model exported to all: "
            + secret.isExported("com.acme.secret.model"));

        Class<?> accountType =
            Class.forName("com.acme.secret.model.Account");
        Constructor<?> constructor =
            accountType.getDeclaredConstructor();

        if (!constructor.trySetAccessible()) {
            throw new IllegalStateException("Constructor is not open");
        }
        Object account = constructor.newInstance();

        Field id = accountType.getDeclaredField("id");
        if (!id.trySetAccessible()) {
            throw new IllegalStateException("Field is not open");
        }

        System.out.println("deep reflection: " + id.get(account));
    }
}
```

Compile from the project root directory using JDK 17 or later:

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --module-source-path src -d out -m com.acme.secret,com.acme.inspector,com.acme.other
```

**Bash:**

```bash
mkdir -p out
javac --module-source-path src -d out -m com.acme.secret,com.acme.inspector,com.acme.other
```

Run the application and add `com.acme.other` as a root so it is present in the boot layer:

```bash
java --module-path out --add-modules com.acme.other -m com.acme.inspector/com.acme.inspector.Main
```

Output:

```text
inspector reads secret: true
inspector reads other: false
other reads secret: false
api exported to all: true
api exported to other: true
spi exported to all: false
spi exported to inspector: true
spi exported to other: false
model open to all: false
model open to inspector: true
model open to other: false
api open to inspector: false
model exported to inspector at runtime: true
model exported to all: false
deep reflection: A-101
```

How to interpret the output:

- `inspector` reads `secret` because its descriptor has `requires com.acme.secret`.
- `inspector` does not read `other`, and `other` does not read `secret`, because there are no corresponding readability edges.
- `api` is exported unconditionally, so both `isExported(api)` and `isExported(api, other)` are `true`. That result does not automatically grant readability to `other`.
- `spi` has a qualified export, so only `inspector` receives export access.
- `model` is opened only to `inspector`. Therefore `isOpen(model, inspector)` is `true`, whereas `isOpen(model)` and `isOpen(model, other)` are `false`.
- `isExported(model, inspector)` also returns `true` at runtime because the package is open to `inspector`. However, `isExported(model)` remains `false` because the package is neither open nor exported unconditionally.
- `trySetAccessible()` succeeds for the private constructor and private field, so the program reads the value `A-101`.

This example shows that you cannot use a single boolean to draw conclusions about all access permissions. You must check the exact relationship required by the operation about to be performed.

## 6. Distinguishing Runtime Results from the Module Descriptor

`Module` methods inspect runtime state. This state can reflect:

- `requires`, `exports`, and `opens` directives in the module descriptor.
- Default rules for unnamed modules, automatic modules, or open modules.
- Dynamic changes added via `Module.addReads`, `Module.addExports`, and `Module.addOpens`.
- Startup options such as `--add-reads`, `--add-exports`, and `--add-opens`.

If you need to check **what the module descriptor declares**, retrieve the descriptor:

```java
var descriptor = target.getDescriptor();

if (descriptor != null) {
    System.out.println(descriptor.exports());
    System.out.println(descriptor.opens());
}
```

`ModuleDescriptor.exports()` and `ModuleDescriptor.opens()` report the directives in the descriptor. They are not an aggregated check of runtime state after all dynamic changes. For an unnamed module, `getDescriptor()` may return `null`.

In particular, do not use `isExported` to infer that the descriptor definitely has an `exports` directive: an opened package is also considered exported at runtime according to this API.

## 7. Common Errors and How to Diagnose Them

**Calling `target.canRead(caller)` instead of `caller.canRead(target)`**

Identify who is performing the operation and which module contains the package. `canRead` is called on the module that needs readability.

**`canRead` is true, yet the class still cannot be imported**

Readability only indicates that the module reads the target module. The package must still be exported to the caller, and the class/member must still satisfy Java access modifiers.

**`isExported` returns true, yet no `exports` directive is found in the descriptor**

Check `opens`: a package opened to the caller is also treated as exported at runtime. If you need to distinguish directives, inspect `getDescriptor().exports()` and `getDescriptor().opens()`.

**`isOpen` is false even though the class is public**

Public does not mean the package is open for deep reflection. If a framework needs to access private members or bypass normal access checks, the package must be opened to the framework module via `opens` or an appropriate runtime mechanism.

**Using the single-parameter overload for qualified exports/opens**

`isExported(packageName)` and `isOpen(packageName)` query unconditional permissions. For directives with a `to` clause, you must pass the exact target `Module` object to the two-parameter overload.

**Looking up a module not present in the layer**

`ModuleLayer.findModule` searches only within the layer on which it is called (and its parents). Confirm that the module was resolved into that layer; you may need to add root modules with `--add-modules` at startup.

**Checking the wrong package**

The first argument is the fully qualified package name, such as `com.acme.secret.model`, not a class name or directory path. The package must belong to the module being inspected.

## 8. Access-Checking Checklist

1. Obtain the correct `Module` for the caller and the module containing the target class/package.
2. Use `caller.canRead(target)` to check readability.
3. Use `target.isExported(packageName, caller)` to check package access at runtime.
4. Use `target.isOpen(packageName, caller)` when deep reflection is needed.
5. For qualified exports/opens, always pass the exact target module to the two-parameter overload.
6. Do not infer an `exports` directive solely from `isExported`; an opened package is also treated as exported at runtime.
7. If you need static declarations, inspect `ModuleDescriptor`; if you need current runtime state, inspect `Module`.
8. When reflection fails, check `isOpen` and handle the result of `trySetAccessible()` before accessing the member.

`canRead`, `isExported`, and `isOpen` are three complementary checks. Using the right method and the right module direction helps accurately diagnose readability errors, package access errors, and deep reflection failures in modular Java applications.
# Comparing API Exporting (`exports`) with Opening for Reflection (`opens`) in JPMS

In the Java Platform Module System (JPMS), a module can restrict which packages other modules are permitted to use. Two directives that are often confused are **exports** and **opens**. Both are declared in **module-info.java**, but they serve two different types of access:

- **exports** exposes a package so other modules can use regular Java APIs, such as importing public types and calling accessible members.
- **opens** allows deep reflective access at runtime, including inspecting and accessing non-public members when access is enabled.

Understanding both directives properly helps design clean public APIs, keep internal implementations encapsulated, and still integrate with frameworks that require reflection.

## 1. Core Differences

| Criterion | exports | opens |
|---|---|---|
| Purpose | Expose a package's API to other modules | Allow reflection deep access into a package at runtime |
| Primary effective phase | Compile time and runtime | Runtime |
| Allows importing public types from the package | Yes, if the consuming module also reads the providing module | No |
| Allows accessing public members under Java rules | Yes, within the exported package and readable module | Does not automatically grant regular API access |
| Allows deep reflection into private/package-private/protected members | Not via `exports` alone | Yes, when the package is opened to the reflecting module |
| Can restrict receiving modules | Yes, via qualified exports | Yes, via qualified opens |
| Can apply to all packages in a module | Individual packages can be exported; there is no "export all packages" directive | Can use `open module` to open all packages for reflection |

Two important conditions:

1. The consuming module must read the providing module. For named modules, this relationship is typically declared with `requires`.
2. Package and member permissions must match the kind of operation. `requires` only establishes readability; it does not automatically export or open packages.

`exports` and `opens` do not replace each other. An exported package can still deny deep reflection into private members. An opened package still cannot be imported as a regular Java API from another module.

## 2. `exports`: Exposing an API to Other Modules

The `exports` directive publishes a module's package. Modules reading the providing module can use public types in that package according to Java access rules.

### 2.1. Unrestricted Exports

Example:

~~~java
module com.example.domain {
    exports com.example.domain.api;
}
~~~

The package `com.example.domain.api` becomes the module's public API. Another module wanting to use this package must read `com.example.domain`, typically via:

~~~java
module com.example.client {
    requires com.example.domain;
}
~~~

After that, code in the `client` module can import public types from the exported API package:

~~~java
package com.example.client;

import com.example.domain.api.CustomerView;

public class Client {
    public static void print(CustomerView customer) {
        System.out.println(customer.name());
    }
}
~~~

Exporting a package does not make every member in the package public. Java access rules still apply: `private`, package-private, and `protected` types and members remain subject to their respective access rules.

### 2.2. Qualified Exports: Exposing Only to Specified Modules

If an API is intended only for specific modules, qualified exports can be used:

~~~java
module com.example.domain {
    exports com.example.domain.api to com.example.client, com.example.admin;
}
~~~

Only modules `com.example.client` and `com.example.admin` receive access to this API package. Other modules, even if they declare `requires com.example.domain`, cannot access that package as a regular API.

This is a way to narrow the API surface when a module has a package meant exclusively for a group of internal modules.

### 2.3. Does `exports` Allow Reflection?

`exports` permits regular access to public types in an exported package. Reflection can also use public members permitted under Java access rules.

However, `exports` does not grant deep reflection rights to enable access to private members. For example, a framework might obtain a `Field` representing a private attribute, but calling `trySetAccessible()` to bypass access checks still requires the package to be opened.

## 3. `opens`: Allowing Deep Reflective Access at Runtime

Frameworks such as dependency injection containers, object mappers, serializers, or binding tools may need to read or set private fields, invoke non-public constructors, or inspect annotations on internal members.

The `opens` directive grants the permission required for deep reflection within the opened package.

### 3.1. Opening a Package to All Modules

~~~java
module com.example.domain {
    opens com.example.domain.model;
}
~~~

The package `com.example.domain.model` is opened for reflection from other modules. This package still does not become an API importable at compile time.

### 3.2. Qualified Opens: Opening Only to Frameworks That Need Permission

In practice, restrict the modules permitted to perform reflection whenever possible:

~~~java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.model to com.example.framework;
}
~~~

In this example:

- `com.example.domain.api` is a public API that can be used normally by modules reading `com.example.domain`.
- `com.example.domain.model` is not exported, so the framework cannot import types in this package as an API.
- `com.example.domain.model` is opened specifically to `com.example.framework`, so the framework can perform deep reflection at runtime.

Qualified `opens` enables framework integration without opening an entire package to every module.

### 3.3. `open module`: Opening All Packages for Reflection

You can declare:

~~~java
open module com.example.domain {
    exports com.example.domain.api;
}
~~~

A module declared with the `open` modifier opens all of its packages for deep reflection at runtime. The `exports` directive is still necessary if you want to publish an API for regular access.

`open module` has a broader scope than qualified `opens`. Use it only when most packages genuinely need deep access by frameworks or libraries.

## 4. Runnable Example: Exporting an API and Opening an Internal Package for Reflection

The following example has two modules:

- `com.example.domain` provides the `CustomerView` API while keeping its implementation in the internal package `com.example.domain.model`.
- `com.example.framework` reads `domain`'s API and uses reflection to read a private field of the implementation.

### 4.1. Project Structure

~~~text
src/
├── com.example.domain/
│   ├── module-info.java
│   └── com/example/domain/
│       ├── api/
│       │   ├── CustomerView.java
│       │   └── Customers.java
│       └── model/
│           └── CustomerRecord.java
└── com.example.framework/
    ├── module-info.java
    └── com/example/framework/app/
        └── Main.java
~~~

### 4.2. Domain Module Descriptor

File `src/com.example.domain/module-info.java`:

~~~java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.model to com.example.framework;
}
~~~

`domain` exports its API package and opens only the `model` package to `framework`.

### 4.3. Public API

File `src/com.example.domain/com/example/domain/api/CustomerView.java`:

~~~java
package com.example.domain.api;

public interface CustomerView {
    String name();
}
~~~

File `src/com.example.domain/com/example/domain/api/Customers.java`:

~~~java
package com.example.domain.api;

import com.example.domain.model.CustomerRecord;

public final class Customers {
    private Customers() {
    }

    public static CustomerView create(String name, String email) {
        return new CustomerRecord(name, email);
    }
}
~~~

`CustomerView` and `Customers` belong to the exported package. Clients can import and call them without knowing where the implementation lives.

### 4.4. Internal Implementation

File `src/com.example.domain/com/example/domain/model/CustomerRecord.java`:

~~~java
package com.example.domain.model;

import com.example.domain.api.CustomerView;

public final class CustomerRecord implements CustomerView {
    private final String name;
    private final String email;

    public CustomerRecord(String name, String email) {
        this.name = name;
        this.email = email;
    }

    @Override
    public String name() {
        return name;
    }
}
~~~

The package `com.example.domain.model` is not exported. Module `framework` cannot import `CustomerRecord` to use as a regular Java API. However, `framework` can receive the object via the `CustomerView` interface and obtain its runtime class with `getClass()`.

### 4.5. Framework Module Descriptor

File `src/com.example.framework/module-info.java`:

~~~java
module com.example.framework {
    requires com.example.domain;
}
~~~

`requires` lets `framework` read module `domain`. Reflection permission for the `model` package is granted separately by `opens` in module `domain`.

### 4.6. Using the API and Reflection

File `src/com.example.framework/com/example/framework/app/Main.java`:

~~~java
package com.example.framework.app;

import com.example.domain.api.CustomerView;
import com.example.domain.api.Customers;

import java.lang.reflect.Field;

public class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        CustomerView customer = Customers.create("Ada", "ada@example.com");

        // Access the public API through the exported interface.
        System.out.println("API name: " + customer.name());

        // Obtain the private field from the runtime implementation.
        Field email = customer.getClass().getDeclaredField("email");

        // The model package is opened to the framework module.
        boolean opened = email.trySetAccessible();
        System.out.println("Reflection open: " + opened);

        if (opened) {
            System.out.println("Private email: " + email.get(customer));
        }
    }
}
~~~

`trySetAccessible()` returns `true` when deep access is successfully enabled. This API has been available since Java 9 and is suitable for checking reflective accessibility without relying on catching exceptions from `setAccessible(true)`.

### 4.7. Compiling and Running

From the directory containing `src`, create the output directory before compiling:

~~~bash
mkdir -p out
javac -d out --module-source-path src -m com.example.domain,com.example.framework
java --module-path out -m com.example.framework/com.example.framework.app.Main
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -d out --module-source-path src -m com.example.domain,com.example.framework
java --module-path out -m com.example.framework/com.example.framework.app.Main
~~~

Stdout output:

~~~text
API name: Ada
Reflection open: true
Private email: ada@example.com
~~~

This example uses current JPMS syntax and reflection APIs, compiling/running on Java 17 or later. Both modules are compiled together so the compiler can resolve the `framework` module named in the qualified `opens`.

### 4.8. Trying to Close the Package Again

If you remove the following directive from `com.example.domain/module-info.java`:

~~~java
opens com.example.domain.model to com.example.framework;
~~~

After recompiling, the `CustomerView` API remains usable because the API package is still exported. However, `trySetAccessible()` on the private field in the `model` package will return `false`, because this package is no longer open to `framework`.

In that case, the first two lines of stdout remain:

~~~text
API name: Ada
Reflection open: false
~~~

The program does not read the private field because the `if (opened)` branch is not executed. This clearly demonstrates that API usage rights and deep reflection rights are two independent permissions.

## 5. Adding Runtime Permission with `--add-opens`

When integrating a library or framework whose module descriptor cannot yet be modified, you can grant package opening permissions on the JVM command line:

~~~bash
java --add-opens com.example.domain/com.example.domain.model=com.example.framework --module-path out -m com.example.framework/com.example.framework.app.Main
~~~

Syntax:

~~~text
--add-opens source-module/package=target-module
~~~

Where:

- `source-module` is the module owning the package to open.
- `package` is the package for which deep reflection is permitted.
- `target-module` is the module receiving reflective access.

`ALL-UNNAMED` can be used as the target when granting permission to code running in the unnamed module on the classpath:

~~~bash
java --add-opens com.example.domain/com.example.domain.model=ALL-UNNAMED --module-path out -cp tools.jar com.example.tools.Main
~~~

`--add-opens` only changes reflective permissions at runtime. It does not make a package an importable API at compile time. If a framework needs regular API access, use `exports` and an appropriate module readability relationship.

Restrict the packages and receiving modules. Broadly opening packages in runtime configuration reduces the encapsulation JPMS provides.

## 6. When to Use `exports`, `opens`, or Both?

| Need | Appropriate Directive | Example |
|---|---|---|
| Expose public interfaces, classes, or APIs | `exports` | A library API for applications to use |
| Expose an API only to specific internal modules | `exports ... to ...` | A package dedicated to an admin module |
| Allow frameworks to read private fields or invoke non-public constructors via reflection | `opens` | An entity package for an ORM or serializer |
| Allow reflection for only one framework | `opens ... to ...` | A `model` package opened specifically to a framework module |
| Framework needs both public API and deep reflection into implementation packages | Combine `exports` and `opens` | Export API package, open `model` package |
| Most packages need deep reflection | `open module` | A module deeply integrated with a framework needing access to many packages |

Design principles:

- Treat exported packages as part of the API contract; changing or removing them can break dependent modules.
- Keep implementation packages unexported if other modules do not need to use them directly.
- Open only packages that frameworks genuinely need to reflect upon.
- Prefer qualified `exports` and qualified `opens` to narrow receiving modules.
- Do not use `open module` just to fix a reflection error in a single package.
- If a library needs API access, export the API; if it needs access to private members, open the corresponding package.

## 7. Common Errors and How to Resolve Them

| Error or Symptom | Cause | Resolution |
|---|---|---|
| `package ... is not visible` or compiler reports package is not exported | Target module has not exported the package or consuming module does not read source module | Check `exports` and `requires` |
| `IllegalAccessError` at runtime | Module descriptor or runtime access boundaries do not match what the code was compiled against | Check the actual descriptor of the running module and exported packages |
| `trySetAccessible()` returns `false` | The package containing the member is not opened to the module invoking reflection | Use qualified `opens` or `--add-opens` for the exact module/package |
| `InaccessibleObjectException` when enabling deep access | Framework calls an API to enable access, but the package is not opened to the framework's module | Open the package selectively with `opens ... to ...` |
| Framework can read public types but not private fields | Package is exported but not opened | Keep `exports` for the API and add `opens` for the package needing reflection |
| `opens` is declared, yet source code still cannot import classes in the package | `opens` only grants runtime reflection permission, not compile-time API export | Add `exports` if the class needs to become part of the API |
| `requires` is declared, yet package access is still denied | `requires` only establishes readability, not export/open permissions | Check directives in the source module's descriptor |

When troubleshooting errors, determine first whether the failing operation is regular Java API access or deep reflection. Only then choose the corresponding directive. This avoids opening packages broadly just to silence error messages.

## 8. Module Descriptor Review Checklist

- [ ] Consuming module declares `requires` for the providing module.
- [ ] Package containing the public API has `exports`.
- [ ] Qualified exports list only the exact modules that need to use the API.
- [ ] Internal implementation packages are not exported unnecessarily.
- [ ] Packages requiring deep reflection have `opens`.
- [ ] Qualified `opens` grant permission only to the necessary frameworks.
- [ ] `opens` is not confused with `exports`.
- [ ] `open module` is not used if only a few packages need to be opened.
- [ ] Examples or runtime configurations are verified against the supported JDK.

## 9. References

- [Java Language Specification, Java SE 26 — Module Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html): syntax and semantics of `exports`, `opens`, `open module`, and `requires`.
- [Java SE 26 API — AccessibleObject.trySetAccessible()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html#trySetAccessible()): checking and enabling reflective access.
- [Java SE 26 — java command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): runtime options such as `--add-opens`.
- [Dev.java — Organizing Code into Modules](https://dev.java/learn/organizing/modules/): practical guide to JPMS and module descriptors.

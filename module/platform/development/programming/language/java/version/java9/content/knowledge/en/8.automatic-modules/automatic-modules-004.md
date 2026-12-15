# Readability and Package Exports of Automatic Modules

In the Java Platform Module System (JPMS), an **automatic module** is a named module synthesized implicitly from a JAR that lacks an explicit module descriptor. When such a JAR is placed on the **module path**, Java treats it like a named module with broad default rules to support libraries that have not yet been modularized.

Automatic modules have three important characteristics:

- They **read all modules resolved in the module configuration**.
- They **export all of their own packages** to modules that read them.
- Their packages are also open for deep reflection at runtime.

These rules allow legacy modules to be consumed by JPMS applications without first adding `module-info.java`. In return, automatic modules do not enforce strict package boundaries like explicit modules. Understanding readability direction, export scope, and naming accurately helps prevent accidental dependencies or unintended API exposure.

## 1. When is an automatic module formed?

A JAR becomes an automatic module when placed on the module path without providing an explicit module descriptor. Such a descriptor can be `module-info.class` at the JAR root or a valid descriptor within a multi-release JAR structure.

Example:

~~~text
legacy-utils-2.4.0.jar
├── com/example/legacy/api/LegacyService.class
├── com/example/legacy/internal/Secret.class
└── META-INF/
    └── MANIFEST.MF
~~~

The JAR above has no `module-info.class`. When placed on the module path, Java creates an implicit module descriptor for it. You can inspect this with a JDK tool:

~~~powershell
jar --describe-module --file mods/legacy-utils-2.4.0.jar
~~~

For a JAR that does not declare `Automatic-Module-Name`, the output looks like:

~~~text
No module descriptor found. Derived automatic module.

legacy.utils@2.4.0 automatic
requires java.base mandated
contains com.example.legacy.api
contains com.example.legacy.internal
~~~

The `automatic` token indicates this is an automatic module. The `contains` lines list the packages discovered in the JAR.

Distinguish three cases:

- **Explicit module**: has a `module-info.class` descriptor; readability, exports, and opens relationships are explicitly declared.
- **Automatic module**: a JAR without an explicit descriptor placed on the module path; Java synthesizes an implicit descriptor with broad read/export/open rules.
- **Unnamed module**: classes/JARs located on the classpath. It has no JPMS name for a named module to use in a `requires` clause.

The same JAR can be handled differently depending on placement: on the module path it can be an automatic module; on the classpath it belongs to the unnamed module.

## 2. Name of an automatic module

The module name is determined in order:

1. If the manifest contains the `Automatic-Module-Name` attribute, Java uses that value.
2. If this attribute is absent, the name is derived from the JAR file name.

Example manifest:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy.utils
~~~

In that case, even if the artifact is named `legacy-utils-2.4.0.jar`, the JPMS module name is `com.example.legacy.utils`.

If the attribute is not declared, the name is typically derived by dropping the `.jar` extension, stripping a recognized version suffix, and converting separators in the file name into dots. For example:

~~~text
legacy-utils-2.4.0.jar  ->  legacy.utils
json-parser-3.1.jar     ->  json.parser
~~~

File-name-based derivation can cause artifact renames to change the module name. When a library is used by multiple modular applications, a stable `Automatic-Module-Name` should be provided even before the library gets an explicit descriptor.

This manifest attribute only stabilizes the automatic module's **name**. It does not synthesize custom `requires`, `exports`, `opens`, `uses`, or `provides` directives as `module-info.java` does.

## 3. Readability of automatic modules

An automatic module can read all modules resolved in the current runtime configuration. This allows an unmodularized library to reference other modules without having a descriptor declaring each `requires` relationship.

For example, an automatic module named `legacy.bridge` can contain a class calling an API of the explicit module `com.example.provider`. If `com.example.provider` has been resolved into the module configuration, the automatic module can read it.

However, distinguish **module path** from **module configuration**:

- Placing a JAR on the module path makes that module discoverable by the module finder.
- Whether the module is resolved depends on the root module set and dependency relationships.
- An automatic module only reads modules present in the resolved configuration. It does not automatically force every JAR on the module path to be resolved.

If an explicit module needs to use an automatic module, it still must declare `requires` using the automatic module's name:

~~~java
module com.example.client {
    requires legacy.utils;
}
~~~

Readability is asymmetric: an automatic module reads resolved modules, but a consuming explicit module does not automatically read every dependency that the automatic module can read. If the client's own code directly uses APIs from another explicit module, the client still needs the corresponding `requires` relationship.

### Adding modules to the configuration

When an automatic module calls a class belonging to an explicit module not in the normal dependency graph, you may need to add that explicit module as a root at launch:

~~~powershell
java --add-modules com.example.provider --module-path "provider-out;mods;client-out" -m com.example.client/com.example.client.Main
~~~

`--add-modules` instructs the launcher to resolve the named module together with the configuration. Once `com.example.provider` is in the configuration, the automatic module can read it.

If `--add-modules` is omitted and no other dependency causes the provider to be resolved, the provider's classes may not be found at runtime. Therefore, do not assume every JAR on the module path is automatically available to every automatic module.

## 4. Automatic modules export all packages

With an explicit module, a package is exposed only when the descriptor has a corresponding `exports`. An automatic module applies a broader rule: all of its packages are exported.

Suppose a JAR has two packages:

~~~text
com.example.legacy.api
com.example.legacy.internal
~~~

An explicit module declares:

~~~java
module com.example.client {
    requires legacy.utils;
}
~~~

Code in the client can import public types from both packages:

~~~java
import com.example.legacy.api.LegacyService;
import com.example.legacy.internal.Secret;
~~~

Even a package named `internal` is exported under automatic module rules. A package name by itself does not create an encapsulation boundary; only `exports` directives in an explicit descriptor control which packages are accessible via JPMS.

This means an automatic module cannot protect implementation details merely by placing classes in an internal package. If a public type resides in that package, modules reading the automatic module can access it.

## 5. Packages of an automatic module are also open for reflection

Automatic modules also allow deep reflection into their packages. Frameworks or other modules can use reflection to access private fields, constructors, or methods when Java access rules permit and the reflection target belongs to the proper module context.

Example:

~~~java
Field field = Secret.class.getDeclaredField("value");
boolean accessible = field.trySetAccessible();
~~~

With the `Secret` class residing in an automatic module, `trySetAccessible()` can return `true` without declaring `opens` in `module-info.java`, because an automatic module has no explicit list of closed/open packages.

This is convenient for legacy libraries used alongside reflection-based frameworks. However, it reduces encapsulation: every package is opened for deep reflection, not just the packages a framework actually needs.

## 6. Complete example: explicit client using an automatic module

The following example creates a library without `module-info.java`, then uses it from an explicit module. The client accesses both the API package and the internal package, and reads a private field via reflection.

Directory structure:

~~~text
legacy-src/
└── com/example/legacy/
    ├── api/
    │   └── LegacyService.java
    └── internal/
        └── Secret.java

client-src/
└── com.example.client/
    ├── module-info.java
    └── com/example/client/
        └── Main.java
~~~

**Legacy library `LegacyService.java`:**

~~~java
package com.example.legacy.api;

public final class LegacyService {
    private LegacyService() {
    }

    public static String message() {
        return "automatic-module-readable";
    }
}
~~~

**Type in the internal package `Secret.java`:**

~~~java
package com.example.legacy.internal;

public final class Secret {
    private final String value;

    public Secret(String value) {
        this.value = value;
    }
}
~~~

The library has no `module-info.java` and declares neither `exports` nor `opens`.

**Client descriptor `module-info.java`:**

~~~java
module com.example.client {
    requires legacy.utils;
}
~~~

The name `legacy.utils` is derived from the file `legacy-utils-2.4.0.jar`. If the JAR declares `Automatic-Module-Name`, the exact name from the manifest must be used instead of the derived name.

**Client code `Main.java`:**

~~~java
package com.example.client;

import com.example.legacy.api.LegacyService;
import com.example.legacy.internal.Secret;

import java.lang.reflect.Field;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        System.out.println(LegacyService.message());

        Secret secret = new Secret("automatic-module-data");
        System.out.println(
                "internal-package-exported=" + secret.getClass().getPackageName()
        );

        Field value = Secret.class.getDeclaredField("value");
        System.out.println("deepReflection=" + value.trySetAccessible());
    }
}
~~~

Compile the legacy library into classes/JAR. The commands below use PowerShell and assume you are in the project root directory:

~~~powershell
New-Item -ItemType Directory -Force legacy-classes, mods, out | Out-Null

javac -d legacy-classes legacy-src/com/example/legacy/api/LegacyService.java legacy-src/com/example/legacy/internal/Secret.java

jar --create --file mods/legacy-utils-2.4.0.jar -C legacy-classes .
~~~

Then compile the explicit client on the module path:

~~~powershell
javac --module-path mods --module-source-path client-src -d out -m com.example.client
~~~

Run the application:

~~~powershell
java --module-path "mods;out" -m com.example.client/com.example.client.Main
~~~

Exact stdout:

~~~text
automatic-module-readable
internal-package-exported=com.example.legacy.internal
deepReflection=true
~~~

The output confirms:

- The client reads the automatic module via `requires legacy.utils`.
- Package `com.example.legacy.internal` is also exported even though the library has no `exports`.
- Reflection can enable access to the private field because packages of an automatic module are open for deep reflection.

If the same JAR is put on the classpath instead of the module path, it belongs to the unnamed module. In that case an explicit module cannot declare `requires legacy.utils` to read it; you must organize dependencies appropriately for the classpath or move the JAR onto the module path.

## 7. Example of readability from an automatic module to an explicit module

The broad readability of an automatic module can be useful during migration. Suppose you have:

- Explicit module `com.example.provider` exporting package `com.example.provider.api`.
- Automatic module `legacy.bridge` with a class calling `Provider.message()`.
- Explicit client `com.example.client` declaring only `requires legacy.bridge`.

Provider descriptor:

~~~java
module com.example.provider {
    exports com.example.provider.api;
}
~~~

API class:

~~~java
package com.example.provider.api;

public final class Provider {
    private Provider() {
    }

    public static String message() {
        return "named-module-readable";
    }
}
~~~

Class `Bridge` compiled and packaged into a JAR without `module-info.java`:

~~~java
package com.example.bridge.api;

import com.example.provider.api.Provider;

public final class Bridge {
    private Bridge() {
    }

    public static String message() {
        return Provider.message();
    }
}
~~~

The client only needs to declare:

~~~java
module com.example.client {
    requires legacy.bridge;
}
~~~

At runtime, add the provider to the configuration:

~~~powershell
java --add-modules com.example.provider --module-path "provider-out;mods;client-out" -m com.example.client/com.example.client.Main
~~~

Stdout:

~~~text
named-module-readable
~~~

Automatic module `legacy.bridge` can read the provider because `com.example.provider` was resolved. If the provider is not resolved and no other dependency pulls it into the configuration, the provider's class will not be available at runtime. This example demonstrates that an automatic module's broad readability still depends on module resolution.

## 8. Comparing explicit modules, automatic modules, and unnamed modules

| Characteristic | Explicit module | Automatic module | Unnamed module |
|---|---|---|---|
| Typical location | Module path | Module path | Classpath |
| Module name | Declared in `module-info.java` | Manifest or derived from JAR name | No stable JPMS name |
| Descriptor | `module-info.class` | Implicitly synthesized descriptor | None |
| Readability | Per `requires` | Reads every module in configuration | Reads modules in configuration per unnamed module rules |
| Package exports | Per `exports` | All packages | Explicit named-module export boundaries do not apply |
| Deep reflection | Per `opens` or runtime grants | All packages open | Named-module encapsulation boundaries do not apply |
| API control | Explicit | Broad, low encapsulation | No module descriptor for control |

An automatic module is a named module, so an explicit module can reference it with `requires`. An unnamed module has no name to declare that way.

## 9. Limitations and usage notes

Automatic modules are primarily a bridge for migrating legacy libraries to JPMS. Their broad rules introduce several risks:

- **Overly broad readability**: an automatic module reads every resolved module in the configuration, making library dependencies harder to see from a descriptor.
- **Overly broad exports**: every package is exposed via JPMS. An `internal` package no longer acts as a protective boundary.
- **Overly broad reflection openness**: frameworks can reflect deeply into packages the library did not explicitly choose to open.
- **Mutable module name**: if derived from the JAR file name, renaming an artifact can break `requires` in consumers.
- **Split packages**: two modules containing the same package name can cause errors during configuration resolution. Do not use automatic modules to merge JARs with overlapping packages.
- **Unresolved dependencies**: a JAR on the module path that is not in the module configuration cannot have its classes used by the automatic module at runtime.

If you need a stable API, clear dependencies, and tight encapsulation, migrate the library to an explicit module. When doing so, identify API packages to `exports`, packages to open to frameworks via qualified `opens`, and dependencies that actually require `requires`.

## 10. Roadmap for migrating from automatic to explicit module

You can migrate incrementally:

1. **Stabilize the module name** via the manifest `Automatic-Module-Name` while the library lacks a descriptor.
2. **Audit packages** and determine the public API actually meant to be provided.
3. **Resolve split packages** across JARs before creating an explicit descriptor.
4. **Add `module-info.java`** with the necessary `requires`, `exports`, `opens`, `uses`, and `provides` relationships.
5. **Test on the module path** to catch unexported packages or undeclared dependencies.
6. **Test reflection-based frameworks** and open only the required packages to the right modules.
7. **Update consumers** if module names or API boundaries intentionally change.

Once a JAR has an explicit descriptor, its module name and access rules are governed by the descriptor. The `Automatic-Module-Name` manifest entry no longer determines the module name in that case.

## 11. Checklist when using automatic modules

- Confirm the JAR truly has no explicit module descriptor.
- Place the JAR on the module path if you want to use it as an automatic module.
- Check the module name with `jar --describe-module`.
- Prefer manifest `Automatic-Module-Name` so the name does not depend on the artifact file name.
- Declare `requires` with the exact automatic module name in explicit consumers.
- Remember that an automatic module reads resolved modules; it does not automatically resolve every JAR on the module path.
- Use `--add-modules` when a dependency must be brought into the configuration and is not pulled in by other dependencies.
- Assume every package is exported and open for reflection; do not rely on an `internal` name to protect implementation details.
- Avoid split packages across modules.
- Plan to migrate to an explicit module when you need strict control over dependencies, APIs, and reflection permissions.

Automatic modules enable unmodularized libraries to participate in JPMS applications with minimal changes. Broad readability, exporting all packages, and open reflection provide high compatibility, but also loosen module boundaries. When clear control over APIs and dependencies is required, an explicit module with an intentionally designed descriptor is the right long-term state.
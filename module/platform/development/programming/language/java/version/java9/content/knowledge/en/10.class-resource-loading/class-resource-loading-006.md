# Impact of Package Encapsulation on Resource Lookup

## 1. Overview

In the Java Platform Module System (JPMS), a package is both an organizational unit for Java types and an encapsulation boundary for a named module. This boundary affects how code in other modules finds and reads resources located inside the module.

Common resources include:

- Configuration files such as `config.properties`, `application.yml`.
- Text files, email templates, templates, or JSON/XML data.
- Images, fonts, localization files, and data embedded in a JAR.
- Resource files placed in the same package as a class so that class can load them via a relative path.

On the traditional classpath, applications commonly locate resources using `Class.getResource`, `ClassLoader.getResource`, or their corresponding stream-reading methods. When a resource resides in a named module, JPMS applies package encapsulation rules. Therefore, a resource can exist inside the JAR yet still not be found by code in another module.

Points to remember:

- `exports` exposes public types in a package to other modules.
- `opens` allows other modules to access a package via deep reflection and allows the corresponding resource APIs to read resources inside the package.
- A package that is exported but not opened can still hide the resources inside it.
- Resources at the module root, not belonging to any package, are not subject to the same package encapsulation rules.
- `ClassLoader.getResource` has its own rule: ordinary resources in a named module's package are returned only when the package is opened unconditionally. Resources ending with `.class` have an exception.

## 2. How Are Resources Organized by Package?

In a named module, resource paths typically mirror package names:

~~~text
com.example.assets/
├── module-info.java
├── com/
│   └── example/
│       └── assets/
│           ├── api/
│           │   ├── AssetApi.class
│           │   └── api-info.txt
│           ├── internal/
│           │   └── secret.properties
│           └── templates/
│               └── invoice.html
└── config.properties
~~~

Examples:

- `com/example/assets/api/api-info.txt` resides in package `com.example.assets.api`.
- `com/example/assets/internal/secret.properties` resides in package `com.example.assets.internal`.
- `config.properties` resides at the module root, belonging to no Java package.

For resources inside a package, permission to find and read from another module depends on the package's open state. Resources at the module root can be read without opening a specific package.

When packaging as a modular JAR, the resource structure must be preserved. `module-info.class` resides at the JAR root, while resources keep paths matching their locations in the module.

## 3. Three Commonly Used Resource Lookup APIs

### 3.1. Class.getResource

`Class.getResource(String name)` looks up a resource relative to the target class:

- If the name does not start with `/`, the path is treated as relative to the class's package.
- If the name starts with `/`, the leading `/` is stripped and the path is treated as absolute from the resource root.
- Returns a `URL` if found, or `null` if not found or not accessible.

Example:

~~~java
URL relative = AssetApi.class.getResource("api-info.txt");
URL absolute = AssetApi.class.getResource(
    "/com/example/assets/api/api-info.txt"
);
~~~

If `AssetApi` is in package `com.example.assets.api`, the relative call looks up:

~~~text
com/example/assets/api/api-info.txt
~~~

The absolute call looks up the exact specified path from the module/classpath root.

For resources in a named module, the package containing the resource must be opened to the calling module. Simply exporting the package is not enough.

### 3.2. ClassLoader.getResource

`ClassLoader.getResource(String name)` looks up a resource by path from the class loader's root:

~~~java
URL resource = AssetApi.class
    .getClassLoader()
    .getResource("com/example/assets/api/api-info.txt");
~~~

Unlike `Class.getResource`, the resource name passed to `ClassLoader.getResource` has no leading `/`. Adding it makes it part of the resource name and usually causes lookup to fail.

For ordinary resources located in a named module's package, the package must be **opened unconditionally** for this API to return the resource. A directive `opens package to com.example.app;` or an `--add-opens` targeting only a specific module is not equivalent to an unconditional open for the purpose of `ClassLoader.getResource`.

There is an important exception: resource names ending with `.class` are not encapsulated by this resource rule. Thus, `ClassLoader.getResource(".../SomeType.class")` can return the resource even when the corresponding package is not opened. This does not mean the package is exported or that other code is permitted to use the Java types in that package.

### 3.3. Module.getResourceAsStream

Since Java 9, `Module.getResourceAsStream(String name)` provides a way to read a resource directly from a module:

~~~java
Module module = AssetApi.class.getModule();

try (InputStream input =
         module.getResourceAsStream(
             "com/example/assets/internal/secret.properties")) {
    if (input != null) {
        // Read resource content.
    }
}
~~~

The resource name is a `/`-separated path. A leading `/`, if present, is ignored.

For resources inside a package, that package must be opened to the module of the code calling the method. If the package is not opened to the caller, the method returns `null`. Resources not in any package, such as `config.properties` at the module root, can be read without opening a package.

This method returns an `InputStream`, not a `URL`. Close the stream after reading, preferably with try-with-resources.

## 4. `exports` and `opens` Affect Resources Differently

Suppose the asset module declares:

~~~java
module com.example.assets {
    exports com.example.assets.api;
}
~~~

The `exports` directive allows other modules to access public types in the API package. It does not open the package for deep reflection and does not make resources in the package public.

If the application module needs to read `api-info.txt` located in package `com.example.assets.api`, declaring only `exports` is insufficient. You must open the package:

~~~java
module com.example.assets {
    exports com.example.assets.api;
    opens com.example.assets.api;
}
~~~

You can open it only to a specific module:

~~~java
module com.example.assets {
    exports com.example.assets.api;
    opens com.example.assets.api to com.example.app;
}
~~~

Two forms of `opens`:

| Directive | Scope |
|---|---|
| `opens package.name;` | Opens the package unconditionally to other modules |
| `opens package.name to module.one, module.two;` | Opens the package only to the listed modules |

A module can also be declared as an open module:

~~~java
open module com.example.assets {
    exports com.example.assets.api;
}
~~~

An open module implicitly opens all packages for runtime/reflection access. Separate `opens` directives are not declared inside an open module. This approach is broader and usually unnecessary if only a few packages containing resources need to be shared.

**Do not use `exports` as a substitute for `opens`.** If the goal is to expose Java types to other source code, use `exports`. If the goal is to allow deep reflection or reading resources inside a package from another module, use `opens` with the appropriate scope.

## 5. Access Rules by API

| Resource location | Class.getResource / Module.getResourceAsStream | ClassLoader.getResource |
|---|---|---|
| Resource at named module root, not in a package | Readable | Readable |
| Resource in a non-open package | Blocked when caller is in another module | Blocked |
| Resource in a package opened unconditionally with `opens p;` | Readable | Readable |
| Resource in a package opened only to caller with `opens p to m;` | Module `m` can read | Insufficient for unconditional open |
| `.class` file in a non-open package | Follows API/module lookup and caller permissions | `ClassLoader.getResource` has an exception and can return it |

The table above describes resources in a named module when accessed from another module. For code reading a resource from its own module, caller and module rules apply according to the specific calling context.

A helpful rule of thumb:

- `Class.getResource` and `Module.getResourceAsStream` check whether the package is open to the caller.
- `ClassLoader.getResource` requires the package containing the resource to be opened unconditionally, except for `.class` resources.
- Resources not belonging to a package are not restricted by package `opens` directives.

## 6. Complete Example: Resources in Closed and Open Packages

The following example has two named modules:

- `com.example.assets` contains APIs and resources.
- `com.example.app` reads resources from the asset module.

### 6.1. Directory Structure

~~~text
src/
├── com.example.assets/
│   ├── module-info.java
│   ├── config.properties
│   └── com/example/assets/
│       ├── api/
│       │   ├── AssetApi.java
│       │   └── api-info.txt
│       ├── closed/
│       │   ├── Hidden.java
│       │   └── secret.txt
│       └── opened/
│           ├── OpenMarker.java
│           └── public.txt
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

### 6.2. Asset Module

File `src/com.example.assets/module-info.java`:

~~~java
module com.example.assets {
    exports com.example.assets.api;
    opens com.example.assets.opened;
}
~~~

In the example:

- Package `com.example.assets.api` is exported but not opened.
- Package `com.example.assets.closed` is neither exported nor opened.
- Package `com.example.assets.opened` is opened unconditionally.
- `config.properties` resides at the module root.

File `src/com.example.assets/com/example/assets/api/AssetApi.java`:

~~~java
package com.example.assets.api;

public final class AssetApi {
    private AssetApi() {
    }
}
~~~

File `src/com.example.assets/com/example/assets/closed/Hidden.java`:

~~~java
package com.example.assets.closed;

public final class Hidden {
}
~~~

File `src/com.example.assets/com/example/assets/opened/OpenMarker.java`:

~~~java
package com.example.assets.opened;

public final class OpenMarker {
}
~~~

Create the resource files with the following contents:

| Path | Content |
|---|---|
| `com/example/assets/api/api-info.txt` | `api-only-exported` |
| `com/example/assets/closed/secret.txt` | `closed-secret` |
| `com/example/assets/opened/public.txt` | `opened-public` |
| `config.properties` | `root-config` |

### 6.3. Application Module

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.assets;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.assets.api.AssetApi;
import java.io.InputStream;
import java.net.URL;
import java.nio.charset.StandardCharsets;

public final class Main {

    private static String read(InputStream input) throws Exception {
        if (input == null) {
            return "<null>";
        }
        try (input) {
            return new String(
                input.readAllBytes(),
                StandardCharsets.UTF_8
            );
        }
    }

    private static String read(URL url) throws Exception {
        if (url == null) {
            return "<null>";
        }
        try (InputStream input = url.openStream()) {
            return new String(
                input.readAllBytes(),
                StandardCharsets.UTF_8
            );
        }
    }

    public static void main(String[] args) throws Exception {
        String api = "com/example/assets/api/api-info.txt";
        String closed = "com/example/assets/closed/secret.txt";
        String opened = "com/example/assets/opened/public.txt";
        String root = "config.properties";
        String classFile = "com/example/assets/closed/Hidden.class";

        Module module = AssetApi.class.getModule();
        ClassLoader loader = AssetApi.class.getClassLoader();

        System.out.println(
            "Module.api.txt=" + read(module.getResourceAsStream(api))
        );
        System.out.println(
            "Class.relative.api.txt="
                + read(AssetApi.class.getResource("api-info.txt"))
        );
        System.out.println(
            "Class.root="
                + read(AssetApi.class.getResource("/config.properties"))
        );
        System.out.println(
            "Loader.root=" + read(loader.getResource(root))
        );
        System.out.println(
            "Module.closed.txt=" + read(module.getResourceAsStream(closed))
        );
        System.out.println(
            "Module.opened.txt=" + read(module.getResourceAsStream(opened))
        );
        System.out.println(
            "Module.root=" + read(module.getResourceAsStream("/" + root))
        );
        System.out.println(
            "Class.closed.txt="
                + read(AssetApi.class.getResource("/" + closed))
        );
        System.out.println(
            "Class.opened.txt="
                + read(AssetApi.class.getResource("/" + opened))
        );
        System.out.println(
            "Loader.api.txt=" + read(loader.getResource(api))
        );
        System.out.println(
            "Loader.closed.txt=" + read(loader.getResource(closed))
        );
        System.out.println(
            "Loader.opened.txt=" + read(loader.getResource(opened))
        );
        System.out.println(
            "Loader.closed.class=" + (loader.getResource(classFile) != null)
        );
    }
}
~~~

### 6.4. Compiling and Packaging the Modular JAR

Compile both modules:

~~~bash
javac --release 17 --module-source-path src -d out -m com.example.assets,com.example.app
~~~

Javac compiles Java files and produces class files. It does not automatically copy ordinary resource files from the source tree into the output directory. Make sure resources are copied to the proper locations before packaging.

On Windows PowerShell:

~~~powershell
Copy-Item -Recurse src/com.example.assets/com out/com.example.assets/
Copy-Item src/com.example.assets/config.properties out/com.example.assets/
~~~

On Linux or macOS:

~~~bash
cp -R src/com.example.assets/com out/com.example.assets/
cp src/com.example.assets/config.properties out/com.example.assets/
~~~

In Maven or Gradle projects, place resources in the standard build resource directory, such as `src/main/resources`, so the build tool copies them into the module output and JAR.

Package the asset module:

~~~bash
jar --create --file assets.jar -C out/com.example.assets .
~~~

Verify that the resources are in the JAR:

~~~bash
jar --list --file assets.jar
~~~

The output should contain `module-info.class`, the class files, and resources such as `config.properties`, `secret.txt`, and `public.txt`.

### 6.5. Running the Application

On Windows PowerShell:

~~~powershell
java --module-path "assets.jar;out/com.example.app" -m com.example.app/com.example.app.Main
~~~

On Linux or macOS:

~~~bash
java --module-path assets.jar:out/com.example.app -m com.example.app/com.example.app.Main
~~~

Output:

~~~text
Module.api.txt=<null>
Class.relative.api.txt=<null>
Class.root=root-config
Loader.root=root-config
Module.closed.txt=<null>
Module.opened.txt=opened-public
Module.root=root-config
Class.closed.txt=<null>
Class.opened.txt=opened-public
Loader.api.txt=<null>
Loader.closed.txt=<null>
Loader.opened.txt=opened-public
Loader.closed.class=true
~~~

Explanation:

- `api-info.txt` is in a package that is exported but not opened, so the resource is still blocked.
- `secret.txt` is in a non-open package, so ordinary resource APIs from the application module cannot read it.
- `public.txt` is in an unconditionally opened package, so Module, Class, and ClassLoader APIs can all read it.
- `config.properties` resides at the module root, so no package needs to be opened.
- `Hidden.class` can still be retrieved via `ClassLoader.getResource` due to the exception for `.class` resources.

## 7. Selectively Opening Packages at Runtime

If you do not want to open a package unconditionally in the module descriptor, you can open it to a specific module using `--add-opens` at launch time.

Example:

~~~bash
java --module-path assets.jar:out/com.example.app --add-opens com.example.assets/com.example.assets.closed=com.example.app -m com.example.app/com.example.app.Main
~~~

On Windows PowerShell, use a semicolon in the module path:

~~~powershell
java --module-path "assets.jar;out/com.example.app" --add-opens com.example.assets/com.example.assets.closed=com.example.app -m com.example.app/com.example.app.Main
~~~

After opening the package to `com.example.app`, two results change:

~~~text
Module.closed.txt=closed-secret
Class.closed.txt=closed-secret
~~~

However:

~~~text
Loader.closed.txt=<null>
~~~

This is an important distinction: a targeted `--add-opens` allows Module/Class resource lookups from that module, but does not make the package unconditionally open for `ClassLoader.getResource`.

If the application needs `ClassLoader.getResource` to read ordinary resources in a package, use an unconditional open directive:

~~~java
opens com.example.assets.closed;
~~~

Only open the packages that are needed to minimize access scope. `--add-opens` is a runtime option; it does not alter the module descriptor packaged in the JAR.

## 8. Choosing an API Based on Needs

| Need | Appropriate API |
|---|---|
| Load a resource relative to a class's package | `SomeClass.class.getResource("file.txt")` |
| Load a resource by absolute path | `SomeClass.class.getResource("/path/file.txt")` |
| Find a resource via class loader | `classLoader.getResource("path/file.txt")` |
| Read a resource directly from a named module | `module.getResourceAsStream("path/file.txt")` |
| Read a resource as a stream relative to a class | `SomeClass.class.getResourceAsStream("file.txt")` |
| List multiple resources with the same name | `ClassLoader.getResources("path/file.txt")` |

These APIs return `null` or empty results when a resource does not exist, the path is wrong, or module encapsulation rules block access. Distinguish path errors from package access-permission errors.

## 9. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Resource exists in JAR but returns `null` | The package containing the resource is not open to the caller | Add `opens` for the right package and scope |
| `exports` is declared yet resource still cannot be read | Exporting a package exposes public types, not resources | Use `opens` for the package containing the resource |
| `Class.getResource` cannot find the file | Incorrect relative or absolute path | Check the class's package and leading `/` on the resource name |
| `ClassLoader.getResource` cannot find the resource | Leading `/` included or package is only selectively opened | Remove the leading `/`; open the package unconditionally if the ClassLoader API is required |
| Module API returns `null` | Resource resides in a package not open to the calling module | Open the package to the caller with `opens p to caller;` or `--add-opens` |
| Resource works in IDE but disappears when packaged as JAR | Build compiles classes without copying resources into output | Place resources in the source resource directory or configure the build's resource-copying step |
| Using `--add-exports` to open resources | Confusing export with open | Use `opens` or `--add-opens` |
| Using `--add-opens` with javac | `--add-opens` is a runtime option | Configure it on the `java` command; compile-time type access uses exports/readability |
| `.class` resource still found when package is closed | ClassLoader has an exception for resources ending in `.class` | Do not infer from this result that the package is exported/opened |

## 10. Design Principles

- Place resources near the package or module that owns them so paths remain easy to manage.
- Use module-root resources for data that truly does not belong to a specific package.
- Export packages containing public APIs; do not export packages solely to share resources.
- Open resource packages selectively using `opens p to consumer;` when using Module/Class APIs.
- If `ClassLoader.getResource` is required, clearly account for its unconditional-open requirement.
- Avoid using `open module` if only one or two packages need access.
- Preserve the resource structure when packaging a modular JAR.
- Use Maven/Gradle or an explicit copy step to ensure resources are included in the output.
- Always test resource loading after packaging the JAR, not only when running from an IDE directory.
- Choose the lookup API that matches your purpose and how the module opens its packages.

## 11. Resource Verification Checklist

- Identify which package the resource belongs to, or whether it is at the module root.
- Verify that the path inside the JAR has exact casing and `/` separators.
- Identify the API in use: Class, ClassLoader, or Module.
- For `Class.getResource`, check relative vs. absolute paths.
- For `ClassLoader.getResource`, do not prepend a leading `/`.
- Verify that the package containing the resource is opened with the proper scope.
- Do not confuse `exports` with `opens`.
- Confirm that resources are actually copied into the output and modular JAR.
- Test both open-package and closed-package scenarios.
- Inspect the final JAR again using `jar --list --file`.

## 12. References

- [Class.getResource — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Class.html#getResource(java.lang.String)) — relative and absolute path rules.
- [ClassLoader.getResource — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ClassLoader.html#getResource(java.lang.String)) — finding resources via class loader and named-module resource encapsulation rules.
- [Module.getResourceAsStream — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html#getResourceAsStream(java.lang.String)) — reading resources directly from a module.
- [Java Language Specification — Module Declarations](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.7) — syntax for exports, opens, and open modules.
- [Java Archive Tool — jar](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html) — packaging and inspecting modular JAR contents.

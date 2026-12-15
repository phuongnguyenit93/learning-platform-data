# Distinguishing Missing Resources from Access-Restricted Resources in Java

When reading configuration files, templates, images, or metadata located inside a Java module, a call such as `Class.getResource(...)` or `Module.getResourceAsStream(...)` can return `null`. This result **does not always mean the file does not exist**. In a named module, the resource might reside in a package that is closed to the calling module.

Two situations must be distinguished:

- **Not found:** the resource name is wrong, the file was not packaged, the path is wrong, or the resource is not in the module/class loader being queried.
- **Restricted by encapsulation:** the resource exists inside the named module, but the package containing it is not opened to the calling module under JPMS rules.

Standard lookup APIs typically use the same `null` return value for both cases. To diagnose accurately, inspect how the resource name is constructed, the package's `opens` state, and the actual contents of the module artifact.

## 1. How Are Resources Named and Looked Up?

Resources are data bundled with a program, for example:

- `application.properties`, `messages.properties`.
- JSON, XML, or YAML files.
- HTML templates, images, fonts, and static data files.
- Metadata files packaged inside a JAR or module directory.

A resource is not necessarily a Java class. It is located by a path-like name using forward slashes `/` as separators.

Example module structure:

```text
com.acme.assets/
├── module-info.class
└── com/acme/assets/
    ├── api/AssetAnchor.class
    ├── internal/InternalMarker.class
    └── publicdata/PublicMarker.class
```

Resources are placed next to classes in the corresponding packages:

```text
com/acme/assets/internal/secret.txt
com/acme/assets/publicdata/banner.txt
```

A resource name is a path inside the module/JAR, not an absolute path on disk. Do not use Windows `\\` backslashes in resource names.

## 2. Distinguishing Resource Lookup APIs

Lookup APIs have different naming and encapsulation rules. Choose the right API based on where the resource resides.

### `Class.getResource` and `Class.getResourceAsStream`

These two methods locate resources associated with a class:

```java
URL url = AssetAnchor.class.getResource(
    "/com/acme/assets/publicdata/banner.txt"
);

InputStream input = AssetAnchor.class.getResourceAsStream(
    "/com/acme/assets/publicdata/banner.txt"
);
```

Naming rules:

- A name starting with `/` is an absolute path from the resource root.
- A name not starting with `/` is a path relative to the class's package.

For example, if the class is in package `com.acme.assets.api`:

```java
AssetAnchor.class.getResource("help.txt");
```

will look up `com/acme/assets/api/help.txt`.

In a named module, non-`.class` resources located in a module's package are found only when that package is opened to the module of the code calling the method. If the package is not opened to the caller, the method returns `null`, even if the file genuinely exists in the JAR or module directory.

`getResource` returns a `URL`; `getResourceAsStream` returns an `InputStream`. Both can return `null` when not found or when the caller is not permitted to see the resource.

### `Module.getResourceAsStream`

This method looks up a resource directly within a specific module:

```java
Module assets = AssetAnchor.class.getModule();

try (InputStream input =
        assets.getResourceAsStream(
            "com/acme/assets/publicdata/banner.txt")) {
    if (input == null) {
        System.out.println("Resource unavailable");
    } else {
        System.out.println(
            new String(input.readAllBytes(), StandardCharsets.UTF_8)
        );
    }
}
```

The resource name is resolved from the module root. A leading `/` is ignored, though passing a name without it is standard practice.

If the resource belongs to a package in a named module, the package must be opened to the caller's module. Otherwise, the method returns `null`. If the resource does not belong to any package of the module, this package encapsulation rule does not apply. For instance, `META-INF/MANIFEST.MF` is not encapsulated like a Java package.

The method can throw `IOException` if an I/O error occurs. A `null` value can still indicate either that the resource is absent or that the package is not open to the caller.

### `ClassLoader.getResource` and `ClassLoader.getResourceAsStream`

These methods look up resources via a class loader:

```java
ClassLoader loader = AssetAnchor.class.getClassLoader();

URL url = loader.getResource(
    "com/acme/assets/publicdata/banner.txt"
);
```

Unlike `Class.getResource`, names passed to `ClassLoader` do not have a leading `/`.

In a named module, for non-`.class` resources located inside a module's package, `ClassLoader.getResource` finds the resource only when the package is opened **unconditionally**. A qualified open such as:

```java
opens com.acme.assets.publicdata to com.acme.consumer;
```

can allow `Class.getResource` or `Module.getResourceAsStream` from `com.acme.consumer` to read the resource, but is insufficient for `ClassLoader.getResource`. ClassLoader does not use the caller's module to evaluate qualified opens; it requires the package to be open to all modules.

There is an exception for resources whose names end with `.class`: class resources are not subject to the same encapsulation restrictions as ordinary data resources. Resources outside packages, such as at the module root or in `META-INF`, are also not subject to package-opening rules in this way.

### Quick Comparison Table

| API | Name format | Package open requirement in named module | Result when not found/inaccessible |
|---|---|---|---|
| `Class.getResource` | Leading `/` is absolute; without `/` is relative to class package | Open to caller's module | `null` |
| `Class.getResourceAsStream` | Same as `Class.getResource` | Open to caller's module | `null` |
| `Module.getResourceAsStream` | Relative to module root; leading `/` may be omitted | Open to caller's module if resource is in a package | `null` |
| `ClassLoader.getResource` | Path from root, no leading `/` | Package must be opened unconditionally | `null` |
| `ClassLoader.getResourceAsStream` | Path from root, no leading `/` | Package must be opened unconditionally | `null` |

## 3. Why `null` Is Not Enough to Conclude a Resource Is Missing

Suppose an application calls:

```java
InputStream input = assets.getResourceAsStream(
    "com/acme/assets/internal/secret.txt"
);
```

If `input == null`, there are at least two possibilities:

1. `secret.txt` was not packaged or the resource name is incorrect.
2. The file exists in the module, but package `com.acme.assets.internal` is not opened to the caller's module.

Because the API uses the same `null` result, simply checking the returned variable cannot distinguish the two cases.

You can check package-open status:

```java
Module caller = Main.class.getModule();
Module assets = AssetAnchor.class.getModule();

boolean openToCaller = assets.isOpen(
    "com.acme.assets.internal",
    caller
);
```

If `openToCaller` is `false`, resources in that package may be restricted by encapsulation. However, this **does not prove the resource exists**. The package could be closed and the file could also be missing at the same time.

If `openToCaller` is `true` yet lookup still returns `null`, inspect the resource name, packaging location, actual module/class loader, and any URL construction issues.

## 4. `opens` Differs from `exports` When Reading Resources

In JPMS:

- `exports` exposes public types in a package for code in other modules to use at compile time and runtime.
- `opens` permits deep reflection and allows module-resource lookup APIs to see the package from the corresponding caller.

Example:

```java
module com.acme.assets {
    exports com.acme.assets.api;
    opens com.acme.assets.publicdata to com.acme.consumer;
}
```

Here:

- Consumer can import public types in `com.acme.assets.api`.
- Consumer is allowed to look up resources in `com.acme.assets.publicdata` using caller-sensitive APIs such as `Class.getResource` and `Module.getResourceAsStream`.
- Package `com.acme.assets.internal` is not opened, so data resources in that package are restricted to the consumer.

Merely exporting a package does not substitute for opening the package when reading non-class resources in a named module.

If a specific framework or module needs to read resources, open only the necessary packages and restrict them with qualified opens:

```java
opens com.acme.assets.templates to com.acme.template.engine;
```

Do not open the entire module just to expose a single resource.

## 5. Runnable Example: Existing Closed Resource vs. Truly Missing Resource

The example consists of two named modules:

- `com.acme.assets`: contains resources and decides which packages are opened.
- `com.acme.consumer`: reads resources and checks access status.

Source layout:

```text
src/
├── com.acme.assets/
│   ├── module-info.java
│   └── com/acme/assets/
│       ├── api/AssetAnchor.java
│       ├── internal/InternalMarker.java
│       ├── internal/secret.txt
│       ├── publicdata/PublicMarker.java
│       └── publicdata/banner.txt
└── com.acme.consumer/
    ├── module-info.java
    └── com/acme/consumer/Main.java
```

**Asset module descriptor — `src/com.acme.assets/module-info.java`:**

```java
module com.acme.assets {
    exports com.acme.assets.api;
    opens com.acme.assets.publicdata to com.acme.consumer;
}
```

Package `com.acme.assets.internal` is not opened. Package `com.acme.assets.publicdata` is opened restrictedly to the consumer.

**Reference anchor class for the module — `AssetAnchor.java`:**

```java
package com.acme.assets.api;

public final class AssetAnchor {
}
```

**Class in internal package — `InternalMarker.java`:**

```java
package com.acme.assets.internal;

public final class InternalMarker {
}
```

**Class in opened package — `PublicMarker.java`:**

```java
package com.acme.assets.publicdata;

public final class PublicMarker {
}
```

Create the two resource files with contents:

`src/com.acme.assets/com/acme/assets/internal/secret.txt`:

```text
SECRET-RESOURCE
```

`src/com.acme.assets/com/acme/assets/publicdata/banner.txt`:

```text
PUBLIC-RESOURCE
```

**Consumer module descriptor — `src/com.acme.consumer/module-info.java`:**

```java
module com.acme.consumer {
    requires com.acme.assets;
}
```

**Verification program — `src/com.acme.consumer/com/acme/consumer/Main.java`:**

```java
package com.acme.consumer;

import com.acme.assets.api.AssetAnchor;
import java.io.InputStream;
import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReader;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;

public final class Main {
    private static String read(InputStream input) throws Exception {
        if (input == null) {
            return "null";
        }

        try (input) {
            return new String(
                input.readAllBytes(),
                StandardCharsets.UTF_8
            );
        }
    }

    public static void main(String[] args) throws Exception {
        Module caller = Main.class.getModule();
        Module assets = AssetAnchor.class.getModule();

        String internal =
            "com/acme/assets/internal/secret.txt";
        String publicData =
            "com/acme/assets/publicdata/banner.txt";
        String missing =
            "com/acme/assets/internal/missing.txt";

        System.out.println("consumer reads assets: "
            + caller.canRead(assets));
        System.out.println("internal open to consumer: "
            + assets.isOpen("com.acme.assets.internal", caller));
        System.out.println("publicdata open to consumer: "
            + assets.isOpen("com.acme.assets.publicdata", caller));

        System.out.println("Class.getResource internal: "
            + (AssetAnchor.class.getResource("/" + internal) != null));
        System.out.println("Class.getResource public: "
            + (AssetAnchor.class.getResource("/" + publicData) != null));
        System.out.println("Class.getResource missing: "
            + (AssetAnchor.class.getResource("/" + missing) != null));

        System.out.println("Module.getResourceAsStream internal: "
            + read(assets.getResourceAsStream(internal)));
        System.out.println("Module.getResourceAsStream public: "
            + read(assets.getResourceAsStream(publicData)));
        System.out.println("Module.getResourceAsStream missing: "
            + read(assets.getResourceAsStream(missing)));

        ClassLoader loader = AssetAnchor.class.getClassLoader();
        System.out.println("ClassLoader.getResource internal: "
            + (loader.getResource(internal) != null));
        System.out.println("ClassLoader.getResource public qualified-open: "
            + (loader.getResource(publicData) != null));

        try (ModuleReader reader = ModuleFinder
                .of(Path.of(args[0]))
                .find("com.acme.assets")
                .orElseThrow()
                .open()) {

            System.out.println("ModuleReader.find internal: "
                + reader.find(internal).isPresent());
            System.out.println("ModuleReader.find missing: "
                + reader.find(missing).isPresent());
            System.out.println("ModuleReader.read internal: "
                + read(reader.open(internal).orElse(null)));
        }
    }
}
```

Compile from the root directory containing `src/`:

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --module-source-path src -d out -m com.acme.assets,com.acme.consumer
New-Item -ItemType Directory -Force out/com.acme.assets/com/acme/assets/internal, out/com.acme.assets/com/acme/assets/publicdata | Out-Null
Copy-Item src/com.acme.assets/com/acme/assets/internal/secret.txt out/com.acme.assets/com/acme/assets/internal/
Copy-Item src/com.acme.assets/com/acme/assets/publicdata/banner.txt out/com.acme.assets/com/acme/assets/publicdata/
```

**Bash:**

```bash
mkdir -p out
javac --module-source-path src -d out -m com.acme.assets,com.acme.consumer
mkdir -p out/com.acme.assets/com/acme/assets/internal
mkdir -p out/com.acme.assets/com/acme/assets/publicdata
cp src/com.acme.assets/com/acme/assets/internal/secret.txt out/com.acme.assets/com/acme/assets/internal/
cp src/com.acme.assets/com/acme/assets/publicdata/banner.txt out/com.acme.assets/com/acme/assets/publicdata/
```

`javac` compiles Java files but does not automatically copy arbitrary resource files in the source tree. Therefore, you must place the `.txt` files at the right package paths of the exploded module after compilation.

Run the application:

```bash
java --module-path out -m com.acme.consumer/com.acme.consumer.Main out
```

Output on OpenJDK 24:

```text
consumer reads assets: true
internal open to consumer: false
publicdata open to consumer: true
Class.getResource internal: false
Class.getResource public: true
Class.getResource missing: false
Module.getResourceAsStream internal: null
Module.getResourceAsStream public: PUBLIC-RESOURCE
Module.getResourceAsStream missing: null
ClassLoader.getResource internal: false
ClassLoader.getResource public qualified-open: false
ModuleReader.find internal: true
ModuleReader.find missing: false
ModuleReader.read internal: SECRET-RESOURCE
```

How to read the output:

- `secret.txt` exists, but the `internal` package is not open to the consumer. Caller-sensitive APIs return `null`.
- `banner.txt` exists, and the `publicdata` package is qualified-open to the consumer. `Class.getResource` and `Module.getResourceAsStream` can read it.
- `missing.txt` does not exist, so lookups also return `null`.
- `ClassLoader.getResource` finds neither package resource because `publicdata` is only qualified-open, not unconditionally open.
- `ModuleReader.find` locates `secret.txt` and does not find `missing.txt`. This distinguishes an existing but restricted file from a file absent from the module artifact.

## 6. Using `ModuleReader` to Verify a Resource Exists in a Module Artifact

`ModuleReader` belongs to the `java.lang.module` API introduced in Java 9. It reads the contents of a module reference, typically obtained via `ModuleFinder`.

**Finding a module on the module path:**

```java
ModuleReference reference = ModuleFinder
    .of(Path.of("out"))
    .find("com.acme.assets")
    .orElseThrow();
```

**Checking if a resource exists:**

```java
try (ModuleReader reader = reference.open()) {
    boolean exists = reader
        .find("com/acme/assets/internal/secret.txt")
        .isPresent();

    System.out.println(exists);
}
```

`find(name)` returns `Optional<URI>`:

- Present `Optional`: the module reader located the resource.
- `Optional.empty()`: the resource was not found in that module reference.
- `IOException`: an I/O error occurred or the reader is already closed.

To open the content:

```java
try (ModuleReader reader = reference.open()) {
    try (InputStream input = reader
            .open("com/acme/assets/internal/secret.txt")
            .orElseThrow()) {
        System.out.println(
            new String(input.readAllBytes(), StandardCharsets.UTF_8)
        );
    }
}
```

In the example, `ModuleReader` finds and reads `secret.txt` even though the package is not open to the consumer. This is an API for reading module artifact contents, useful for packaging, inspection, and diagnostics tools. It does not change `opens` and does not automatically make resources visible via `Class.getResource` or `ClassLoader.getResource`.

`ModuleReader.list()` can also list resource names inside the module:

```java
try (ModuleReader reader = reference.open()) {
    reader.list()
        .filter(name -> name.endsWith(".txt"))
        .forEach(System.out::println);
}
```

If the module is loaded from a runtime image, a custom module layer, or a source other than an ordinary directory/JAR, how you obtain `ModuleReference` may differ. `ModuleFinder.of(path)` in the example works for module paths containing exploded modules or modular JARs.

## 7. Diagnostic Procedure When Lookup Returns `null`

When a resource lookup fails, check in order:

1. **Confirm the resource name.** Check casing, file extension, leading `/`, and relative/absolute path conventions of the API in use.
2. **Confirm the module or class loader.** Obtain the module from the actual class via `SomeClass.class.getModule()`; do not assume the resource resides in the system class loader.
3. **Confirm the resource was packaged.** For exploded modules, check that the file is under the right package directory in the output. For modular JARs, inspect the JAR contents.
4. **Identify the package containing the resource.** Take the portion before the last `/` and replace `/` with dots. For example, `com/acme/assets/internal/secret.txt` belongs to package `com.acme.assets.internal`.
5. **Check open status for the exact caller.** Use `targetModule.isOpen(packageName, callerModule)`. For `ClassLoader.getResource`, check whether the package is unconditionally open with `targetModule.isOpen(packageName)`.
6. **If still unclear, use `ModuleReader`.** If the reader finds the resource while the lookup API returns `null`, the resource exists in the artifact and the issue lies in access rules or lookup method. If the reader does not find it, recheck packaging and filename.

Note: checking `isOpen` only tells you about package-open permissions. It does not confirm that the file exists. Cross-check against the module artifact contents to reach an accurate conclusion.

## 8. Special Cases and Common Mistakes

**Confusing leading `/` across APIs**

`Class.getResource` uses a leading `/` to denote an absolute path. `ClassLoader.getResource` and `ModuleReader.find` accept names from the root, usually without a leading `/`. Applying the wrong rule can prevent the resource from being found.

**Using `exports` to expose resources**

Exporting a package is insufficient for data resources in a named module. Use `opens` for the package and modules needing access.

**Using qualified opens with ClassLoader**

Qualified opens serve caller-sensitive lookups such as `Class.getResource` and `Module.getResourceAsStream`. `ClassLoader.getResource` requires the package to be opened unconditionally for non-`.class` resources.

**Resources outside packages**

Resources at the module root or inside `META-INF` do not belong to a Java package under package encapsulation rules. Do not infer that every resource requires `opens`.

**Confusing `canRead` with permission to read resources**

`caller.canRead(target)` only checks the readability relationship. It does not confirm that the package containing the resource is open to the caller. A consumer may read a module yet still be unable to read resources in a closed package.

**Resources on the classpath vs. resources in a named module**

When running on the classpath, code belongs to an unnamed module and named-module encapsulation rules do not apply in the same way. When migrating an application to the module path, the same resource call may start returning `null` if the package has not been opened. Check the module descriptor when repackaging a library as a named module.

**Class resources vs. data resources**

Resources ending with `.class` have an exception in class loader encapsulation rules. Do not take a successful `.class` file lookup as evidence that a `.properties` file in the same package is also accessible.

**Not closing streams or readers**

Close `InputStream` after reading. Close `ModuleReader` with try-with-resources; subsequent operations on a closed reader fail with `IOException`.

## 9. Implementation and Diagnostic Checklist

1. Use the right API for the resource source: `Class`, `Module`, `ClassLoader`, or `ModuleReader`.
2. Use `/`-separated resource names and follow leading `/` rules properly.
3. Verify the resource is copied into the exploded module or packaged in the modular JAR.
4. Check whether the package containing the resource belongs to a named module.
5. For `Class.getResource` and `Module.getResourceAsStream`, verify the package is open to the caller module.
6. For `ClassLoader.getResource`, verify the package is opened unconditionally; qualified open is not enough.
7. Do not treat `null` as sole proof that a resource does not exist.
8. Use `ModuleReader.find/open` when you need to verify module artifact contents independently of standard access rules.
9. Close streams and readers properly, and handle `IOException`.

When distinguishing a missing resource from an access-restricted resource, inspect both the **artifact contents** and **package-open permissions**. A `null` result only indicates that the current lookup API cannot supply the resource; it does not tell you why.

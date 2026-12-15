# Accessing Resources via `Class`, `ClassLoader`, or `Module`

Java allows reading resources packaged with an application or library without needing to know whether they reside in a regular directory or inside a JAR. The three commonly used APIs are `Class`, `ClassLoader`, and `Module`. Choose the API based on where the resource belongs and module boundaries:

- `Class` fits when the resource sits alongside a specific class and needs a path relative to that class's package.
- `ClassLoader` fits when you need to look up a resource from the root path, list multiple resources with the same name, or work with a framework-provided class loader.
- `Module` fits when you want to read a resource belonging directly to a named module and respect JPMS encapsulation rules.

Since Java 9, resources inside named modules are also governed by `opens` rules. A package that is `exports`-ed for public APIs does not necessarily allow another module to read `.properties`, `.xml`, or `.txt` files located inside that package.

## 1. Where Are Java Resources Stored?

Resources are files that are not necessarily Java source code, for example:

- `application.properties`, `messages.properties`.
- JSON, XML, YAML, CSV, or templates.
- Images, fonts, audio, and embedded data.
- Default configuration files located next to a class.

At runtime, resources are typically obtained from the classpath, module path, runtime image, or a source provided by a custom class loader. When packaged in a JAR, a resource's entry name is its relative path inside the archive, using `/` separators.

Example structure:

```text
com.example.assets/
├── module-info.java
└── com/example/assets/
    ├── Asset.java
    └── settings.txt
```

Inside the JAR, `settings.txt` must reside at `com/example/assets/settings.txt`. `javac` compiles `.java` files but does not automatically copy `.txt` or `.properties` files; the build tool or packaging step must place resources at the right location in the output.

## 2. Reading Resources with `Class`

`Class` provides two methods:

- `getResource(String name)` returns a `URL` or `null`.
- `getResourceAsStream(String name)` returns an `InputStream` or `null`.

The key detail is how the path is interpreted:

**A name starting with `/` is an absolute path from the resource root.** The leading `/` is stripped during lookup.

```java
URL absolute = Asset.class.getResource("/com/example/assets/settings.txt");
```

**A name not starting with `/` is a path relative to the class's package.**

```java
URL relative = Asset.class.getResource("settings.txt");
```

If `Asset` belongs to the `com.example.assets` package, the relative name above looks up `com/example/assets/settings.txt`.

### When to Use `Class`?

Use `Class` when the resource belongs to a specific type and you want to avoid depending on the classpath root location:

```java
try (InputStream input = Asset.class.getResourceAsStream("settings.txt")) {
    if (input == null) {
        throw new IllegalStateException("Missing settings.txt");
    }
    // Read input content here.
}
```

This is convenient for libraries because configuration files can be placed right next to the owning class. When refactoring the package name, the relative path follows the new package automatically.

## 3. Reading Resources with `ClassLoader`

`ClassLoader` looks up resources by path from the root, not relative to any specific class's package.

```java
ClassLoader loader = Asset.class.getClassLoader();
URL url = loader.getResource("com/example/assets/settings.txt");
InputStream input = loader.getResourceAsStream("com/example/assets/settings.txt");
```

With `ClassLoader`, do not prepend a leading `/` to the resource name. `getResource("/com/example/assets/settings.txt")` usually fails to find the file because a class loader does not strip the leading `/` like `Class.getResource` does.

Key methods:

| Method | Result |
| --- | --- |
| `getResource(name)` | First matching `URL` or `null` |
| `getResourceAsStream(name)` | First matching `InputStream` or `null` |
| `getResources(name)` | `Enumeration<URL>` containing the discovered results |

`getResources` is useful when multiple JARs provide files with the same name, such as metadata or extension registration files. The application must decide how to merge or select among results rather than assuming only one file exists.

### Which Class Loader to Choose?

```java
ClassLoader definingLoader = Asset.class.getClassLoader();
ClassLoader contextLoader = Thread.currentThread().getContextClassLoader();
ClassLoader systemLoader = ClassLoader.getSystemClassLoader();
```

- The class's loader is appropriate when the resource belongs to the library or module that loaded that class.
- The thread context class loader is typically used by frameworks and host applications to locate resources provided by the application or plugins.
- The system class loader searches for resources on the launch application's classpath/module path.

Not every class has a non-`null` class loader: classes loaded by the bootstrap class loader, such as `String`, return `null` from `getClassLoader()`. If obtaining a class loader from an arbitrary class, handle this case or use the appropriate `Class`/`ClassLoader.getSystemResource` API.

## 4. Reading Resources Directly with `Module`

Java 9 added `Module.getResourceAsStream(String name)`. This method reads a resource directly from the module represented by the `Module` object.

```java
Module module = Asset.class.getModule();
try (InputStream input = module.getResourceAsStream(
        "com/example/assets/settings.txt")) {
    if (input == null) {
        throw new IllegalStateException("Resource is missing or not accessible");
    }
    // Read input content here.
}
```

The resource name is a path from the module root using `/` separators without a leading `/`. The method returns `null` if the resource is not found or is not accessible under module encapsulation rules; I/O errors can be reported via `IOException`.

`Module.getResourceAsStream` is useful when you already have a module object and want to read a resource belonging specifically to that module. It also makes the code express clearly which module the resource comes from rather than depending on class loader search order.

## 5. `exports` and `opens` Rules When Using JPMS

For ordinary resources located in a package of a named module, JPMS controls access via the package's open status:

- `exports` allows other modules to access `public` types exposed in the package. `exports` does not by itself allow reading non-class resources located in that package.
- `opens` allows deep reflective access and reading resources in the package at runtime.
- Qualified `opens package.name to consumer.module;` opens the package only to the specified modules.
- Unqualified `opens package.name;` opens the package to all modules at runtime.

Example descriptor of a module containing resources:

```java
module com.example.assets {
    exports com.example.assets;
    opens com.example.assets to com.example.app;
}
```

`exports` lets the application import the `Asset` class. `opens` lets `com.example.app` read the `settings.txt` resource located in the `com.example.assets` package.

### Key Differences Among the Three APIs

When a package is only conditionally opened to `com.example.app`:

| Lookup from `com.example.app` | Result | Reason |
| --- | --- | --- |
| `Asset.class.getResource("settings.txt")` | Accessible | `Class` checks the calling module's permissions; the package is opened to app |
| `Asset.class.getModule().getResourceAsStream("com/example/assets/settings.txt")` | Accessible | `Module` checks the calling module's permissions; the package is opened to app |
| `Asset.class.getClassLoader().getResource("com/example/assets/settings.txt")` | Not accessible | `ClassLoader` has no calling module to apply qualified opens; resources in a named module are found via a class loader only when the package is opened unconditionally |

Therefore, if you want to use `ClassLoader.getResource` to find a resource in a named module's package, the package must be opened unconditionally, for example:

```java
module com.example.assets {
    exports com.example.assets;
    opens com.example.assets;
}
```

If the package is not opened, `Class` and `Module` API calls from other modules may also return `null`. An exported package that is not opened remains encapsulated for ordinary resources. Class-file resources have special exceptions; the rules here focus on data files such as `.txt` and `.properties`.

Do not open an entire module or more packages than needed just to read one file. Qualified `opens` keeps the access scope narrower.

## 6. Complete Example: A Resource in a Named Module

This example has two modules:

- `com.example.assets` contains the `Asset` class and the `settings.txt` file.
- `com.example.app` reads the resource via `Class`, `ClassLoader`, and `Module`.

### Directory Structure

```text
src/
├── com.example.assets/
│   ├── module-info.java
│   └── com/example/assets/
│       ├── Asset.java
│       └── settings.txt
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

`src/com.example.assets/module-info.java`:

```java
module com.example.assets {
    exports com.example.assets;
    opens com.example.assets to com.example.app;
}
```

`src/com.example.assets/com/example/assets/Asset.java`:

```java
package com.example.assets;

public final class Asset {
    private Asset() { }
}
```

`src/com.example.assets/com/example/assets/settings.txt`:

```text
theme=dark
```

`src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.assets;
}
```

`src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.assets.Asset;
import java.io.InputStream;
import java.net.URL;
import java.nio.charset.StandardCharsets;

public class Main {
    private static String read(InputStream input) throws Exception {
        if (input == null) {
            return "<not found or not accessible>";
        }
        try (InputStream in = input) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8).trim();
        }
    }

    public static void main(String[] args) throws Exception {
        String path = "com/example/assets/settings.txt";
        URL relative = Asset.class.getResource("settings.txt");
        URL absolute = Asset.class.getResource("/" + path);
        URL viaLoader = Asset.class.getClassLoader().getResource(path);

        System.out.println("relative Class URL = " + (relative != null));
        System.out.println("absolute Class URL = " + (absolute != null));
        System.out.println("ClassLoader URL = " + (viaLoader != null));
        System.out.println("Class resource = "
                + read(Asset.class.getResourceAsStream("settings.txt")));
        System.out.println("Module resource = "
                + read(Asset.class.getModule().getResourceAsStream(path)));
    }
}
```

### Compiling and Running

Run from the root directory containing `src/` with JDK 17 or later:

```bash
mkdir -p out
javac --module-source-path src -d out -m com.example.assets,com.example.app
cp src/com.example.assets/com/example/assets/settings.txt \
   out/com.example.assets/com/example/assets/
java --module-path out --module com.example.app/com.example.app.Main
```

`javac` creates package directories and class files but does not copy `settings.txt`. The `cp` command places the resource at the proper package path in the exploded module. On PowerShell, the equivalent copy step is:

```powershell
Copy-Item src/com.example.assets/com/example/assets/settings.txt `
    out/com.example.assets/com/example/assets/
```

Output:

```text
relative Class URL = true
absolute Class URL = true
ClassLoader URL = false
Class resource = theme=dark
Module resource = theme=dark
```

`Class` and `Module` can read it because `com.example.assets` opens the package scoped to `com.example.app`. `ClassLoader` cannot read it because the package is only qualified-open, not unconditionally open.

### Experimenting with `opens` Changes

**Case 1 — no `opens`:** keep `exports com.example.assets;` but remove the `opens` directive. Both `Asset.class.getResource(...)` and `Module.getResourceAsStream(...)` from the application then return `null`; the class loader also cannot find the resource. `exports` is insufficient to read data files inside a package.

**Case 2 — unconditional open:** replace the qualified open with:

```java
opens com.example.assets;
```

When run again, all three lookup methods find the resource:

```text
relative Class URL = true
absolute Class URL = true
ClassLoader URL = true
Class resource = theme=dark
Module resource = theme=dark
```

This is an important distinction when designing modular libraries: if only one specific module needs to read a file, qualified `opens` combined with `Class` or `Module` usually provides a more appropriate access scope.

## 7. Handling `URL`, `InputStream`, and Multiple Results

### Always Close Streams

`getResourceAsStream` returns a stream that must be closed. Use try-with-resources:

```java
try (InputStream input = Main.class.getResourceAsStream("defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("defaults.properties not found");
    }
    properties.load(input);
}
```

Do not keep streams open longer than necessary; this is especially important when reading resources from JARs.

### Do Not Assume a URL Is a File on Disk

A URL may use the `file:`, `jar:`, `jrt:` scheme or a scheme provided by a custom class loader. You should not convert every URL into a `File` by taking `url.getPath()` or `new File(url.toURI())`.

If you need to read the content, use `url.openStream()` inside try-with-resources. If you need to display or store the location, keep it as a URL.

### Listing All Same-Named Resources

```java
Enumeration<URL> resources = loader.getResources("META-INF/example/extensions");
while (resources.hasMoreElements()) {
    URL resource = resources.nextElement();
    System.out.println(resource);
}
```

`getResource` returns only a single result; `getResources` returns all results found by the class loader. When multiple libraries provide the same resource, define merge, priority, or deduplication rules appropriate for the application.

## 8. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `Class.getResource("settings.txt")` returns `null` | Relative name is searched in the class's package; the file is elsewhere | Check the package path or use an absolute name starting with `/` |
| `ClassLoader.getResource("/config/app.properties")` returns `null` | ClassLoader does not strip a leading `/` | Use `config/app.properties` |
| `Module.getResourceAsStream` returns `null` | Wrong path, file was not packaged, or package is not open to the calling module | Check the module descriptor and resource location in the output/JAR |
| Resource works on classpath but fails on module path | JPMS is enforcing encapsulation rules | Open the right package using qualified or unqualified `opens` |
| Package is `exports`-ed but resource still cannot be read | `exports` exposes Java APIs; it does not replace `opens` for data resources | Add `opens` with the proper scope if another module needs to read resources |
| Works in IDE but fails when run from JAR | Build did not copy resources into the JAR or entry path is wrong | Inspect JAR contents using `jar --list --file app.jar` |
| Reading stream fails or keeps file/JAR locked | Stream was not closed | Use try-with-resources |
| Converting URL to `File` fails | Resource resides inside a JAR or non-filesystem source | Use `URL.openStream()` or `getResourceAsStream()` |

## 9. Which API Should You Choose?

| Need | API to use |
| --- | --- |
| Config file located next to a class | `Class.getResource` or `getResourceAsStream` |
| Path resolved from the resource root | `ClassLoader.getResource` |
| Reading a resource from a specific named module | `Module.getResourceAsStream` |
| Finding all same-named files provided by multiple libraries | `ClassLoader.getResources` |
| Framework needing to find resources provided by host application | Context class loader, per the framework's contract |

## Key Takeaways

- `Class.getResource`: a name with a leading `/` is absolute; without a leading `/` is relative to the class's package.
- `ClassLoader.getResource` and `Module.getResourceAsStream`: use a path from the root without a leading `/`.
- `Class` and `ClassLoader` return URLs; `getResourceAsStream` methods return streams.
- `Module.getResourceAsStream` reads resources belonging to a specific module and respects JPMS encapsulation.
- `exports` is not synonymous with `opens`; data resources in a named module's package generally require the package to be open to the calling module.
- Qualified `opens` is suitable when only one module needs access; `ClassLoader` only finds resources in unconditionally opened packages.
- Always check for `null`, close streams, and do not assume a URL corresponds to a filesystem file.

## References

- [Java SE 17 API — `Class.getResource`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#getResource(java.lang.String))
- [Java SE 17 API — `ClassLoader.getResource`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html#getResource(java.lang.String))
- [Java SE 17 API — `Module.getResourceAsStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Module.html#getResourceAsStream(java.lang.String))
- [Java Language Specification — Module Declarations and `opens`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7.2)

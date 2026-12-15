# Browsing Module Contents with `ModuleReader`

## Objective

The Java Platform Module System (JPMS) provides `java.lang.module.ModuleReader` to read the contents of a located module. This API enables applications to list resources, find a resource's URI, open an input stream, or retrieve contents as a `ByteBuffer` without manually unpacking JARs or assuming the module resides on the filesystem.

`ModuleReader` is typically used together with `ModuleFinder` and `ModuleReference`: the finder locates the module, the reference represents that module, and `ModuleReference.open()` opens a reader to inspect its contents. This is a low-level API for working with module contents; it does not replace a class loader and does not load or initialize classes itself.

## 1. Role of ModuleReader in JPMS

Common workflow:

```text
ModuleFinder
    │ finds on module path
    ▼
ModuleReference
    │ open()
    ▼
ModuleReader
    ├── list()   → lists resource names
    ├── find()   → finds resource URI
    ├── open()   → opens InputStream
    └── read()   → reads ByteBuffer
```

- `ModuleFinder` searches for modules in locations such as module path directories, exploded modules, or modular JARs.
- `ModuleReference` holds the descriptor and reference metadata for a discovered module.
- `ModuleReader` provides operations to read module contents and must be closed after use.

Example of obtaining a reader:

```java
ModuleReference reference = ModuleFinder.of(Path.of("mods"))
        .find("com.example.assets")
        .orElseThrow();

try (ModuleReader reader = reference.open()) {
    // Inspect module contents here.
}
```

`ModuleReference.open()` can throw `IOException`. Use try-with-resources to ensure the reader is closed even if reading encounters an error.

## 2. Key Methods

| Method | Return type | Purpose |
|---|---|---|
| `list()` | `Stream<String>` | Lists resource names in the module |
| `find(String name)` | `Optional<URI>` | Finds the URI of a resource if present |
| `open(String name)` | `Optional<InputStream>` | Opens a stream to read a resource |
| `read(String name)` | `Optional<ByteBuffer>` | Reads a resource into a buffer |
| `release(ByteBuffer buffer)` | `void` | Releases a buffer obtained from `read()` |
| `close()` | `void` | Closes the reader and releases associated resources |

Resource names are typically relative paths using `/` as the separator, such as `com/example/assets/config/message.txt`. Do not prepend a leading `/`. Invalid resource names may cause methods to throw `IllegalArgumentException`.

### `list()` — Listing Resource Names

`list()` returns a `Stream<String>` containing the resource names in the module. Results may include `.class` files, configuration files, packaged resources, and directory entries depending on the module reader's storage format. Do not assume any ordering of results; if deterministic ordering is needed, sort them.

The stream may hold resources of the reader, so close the stream with try-with-resources:

```java
try (var names = reader.list()) {
    names.filter(name -> name.endsWith(".txt"))
            .sorted()
            .forEach(System.out::println);
}
```

Do not retain the stream for use after the reader is closed. When only checking for a specific name, you can use `anyMatch` and close the stream immediately.

### `find()` — Obtaining a URI

`find(name)` returns an `Optional<URI>` if the reader can locate the resource. The URI can be useful for logging, diagnostics, or passing to suitable APIs.

```java
Optional<URI> uri = reader.find("com/example/assets/config/message.txt");
System.out.println("uriPresent=" + uri.isPresent());
```

Do not assume the URI always uses the `file:` scheme or can be converted directly into a `Path`. For resources inside a modular JAR, the URI may represent a location within the JAR. If the goal is to read content, prefer `open()` or `read()` on `ModuleReader` itself.

### `open()` — Reading with InputStream

`open(name)` returns an `Optional<InputStream>`. This approach fits when you want sequential reading, stream processing, or decoding text with a specific charset.

```java
try (InputStream input = reader.open(resourceName).orElseThrow()) {
    String text = new String(input.readAllBytes(), StandardCharsets.UTF_8);
    System.out.println(text);
}
```

Close the `InputStream` after reading. If the resource does not exist, the result is `Optional.empty()`; handle that case before calling `orElseThrow()` in production applications.

### `read()` and `release()` — Reading with ByteBuffer

`read(name)` returns an `Optional<ByteBuffer>`. This approach is useful when downstream APIs accept a `ByteBuffer` or when direct byte manipulation is needed.

```java
ByteBuffer buffer = reader.read(resourceName).orElseThrow();
try {
    byte[] bytes = new byte[buffer.remaining()];
    buffer.get(bytes);
    System.out.println(new String(bytes, StandardCharsets.UTF_8));
} finally {
    reader.release(buffer);
}
```

**You must call `release(buffer)` for buffers returned by `read()`**, even when processing the buffer throws an error. An implementation may use dedicated memory or resources; do not retain the buffer after releasing it. If you need the data longer, copy it into an application-owned structure such as `byte[]` or a separate buffer.

Both `open()` and `read()` return `Optional` because the resource may not exist. `read()` does not mean the content is necessarily heap-backed; handle the buffer per the API contract and call `release()` properly.

## 3. Complete Example: Reading a Resource in a Modular JAR

This example creates a `com.example.assets` module containing a text file, packages the module into a JAR, and uses a `com.example.reader` module to locate and read the resource via `ModuleReader`.

Directory structure:

```text
project/
├── src/
│   ├── com.example.assets/
│   │   ├── module-info.java
│   │   ├── com/example/assets/AssetMarker.java
│   │   └── com/example/assets/config/message.txt
│   └── com.example.reader/
│       ├── module-info.java
│       └── com/example/reader/Main.java
├── out/
└── mods/
    └── com.example.assets.jar
```

### Module Containing the Resource

**`src/com.example.assets/module-info.java`**

```java
module com.example.assets {
    exports com.example.assets;
}
```

**`src/com.example.assets/com/example/assets/AssetMarker.java`**

```java
package com.example.assets;

public final class AssetMarker {
    private AssetMarker() {}
}
```

**`src/com.example.assets/com/example/assets/config/message.txt`**

```text
ModuleReader resource sample
Line two
```

### Module Reading the Resource

**`src/com.example.reader/module-info.java`**

```java
module com.example.reader {
}
```

The reader application does not need to declare `requires com.example.assets` because it does not invoke Java classes from the assets module. It discovers the module using `ModuleFinder`, then reads contents via `ModuleReader`.

**`src/com.example.reader/com/example/reader/Main.java`**

```java
package com.example.reader;

import java.io.InputStream;
import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReader;
import java.lang.module.ModuleReference;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public class Main {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: Main <module-path>");
            return;
        }

        ModuleReference reference = ModuleFinder.of(Path.of(args[0]))
                .find("com.example.assets")
                .orElseThrow();
        String resource = "com/example/assets/config/message.txt";

        try (ModuleReader reader = reference.open()) {
            try (var names = reader.list()) {
                boolean listed = names.anyMatch(resource::equals);
                System.out.println("listed=" + listed);
            }

            System.out.println("uriPresent=" + reader.find(resource).isPresent());
            System.out.println("missingPresent="
                    + reader.find("com/example/assets/config/missing.txt").isPresent());

            try (InputStream input = reader.open(resource).orElseThrow()) {
                String text = new String(input.readAllBytes(), StandardCharsets.UTF_8)
                        .trim().replace("\n", "|");
                System.out.println("open=" + text);
            }

            ByteBuffer buffer = reader.read(resource).orElseThrow();
            try {
                byte[] bytes = new byte[buffer.remaining()];
                buffer.get(bytes);
                String text = new String(bytes, StandardCharsets.UTF_8)
                        .trim().replace("\n", "|");
                System.out.println("read=" + text);
            } finally {
                reader.release(buffer);
            }
        }
    }
}
```

### Compiling and Packaging

Run from the `project` directory in Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force out, mods
javac --module-source-path src -d out -m com.example.assets,com.example.reader
New-Item -ItemType Directory -Force out/com.example.assets/com/example/assets/config
Copy-Item src/com.example.assets/com/example/assets/config/message.txt out/com.example.assets/com/example/assets/config/message.txt
jar --create --file mods/com.example.assets.jar -C out/com.example.assets .
```

`javac` compiles Java code but does not automatically copy arbitrary resource files from the source tree to the output. Therefore, the example copies `message.txt` into the exploded module before packaging the JAR. Maven, Gradle, or equivalent build processes usually have a dedicated resource-processing step.

On Linux or macOS, you can create directories with `mkdir -p out mods out/com.example.assets/com/example/assets/config`; replace `Copy-Item` with `cp src/com.example.assets/com/example/assets/config/message.txt out/com.example.assets/com/example/assets/config/message.txt`. The `javac` and `jar` commands stay the same.

### Running with the Modular JAR

```powershell
java --module-path out -m com.example.reader/com.example.reader.Main mods
```

Stdout on JDK 24.0.2:

```text
listed=true
uriPresent=true
missingPresent=false
open=ModuleReader resource sample|Line two
read=ModuleReader resource sample|Line two
```

To test with the exploded module instead of the JAR:

```powershell
java --module-path out -m com.example.reader/com.example.reader.Main out/com.example.assets
```

The reader still locates and reads the same resource. Thus, the same API can work with module contents packaged in a modular JAR or an exploded module directory.

## 4. Handling Missing Resources and I/O Errors

Do not assume every resource name exists. The `find`, `open`, and `read` methods return `Optional.empty()` when the resource cannot be found. You can check beforehand:

```java
Optional<URI> location = reader.find(resourceName);
if (location.isEmpty()) {
    System.out.println("Resource not found: " + resourceName);
}
```

In real applications, distinguish:

- **Not found:** `Optional.empty()`; this may be normal if the resource is optional.
- **Unreadable:** `IOException` may occur when opening the reader, opening a stream, or reading content.
- **Invalid name:** `IllegalArgumentException` may be thrown.
- **Closed reader:** do not continue using the reader after closing; finish all operations before exiting try-with-resources.

Do not catch every exception and return an empty string. If a resource is required, report an error containing the module name and resource name for accurate diagnostics.

## 5. ModuleReader and Standard Resource Loading

`ModuleReader` is not the only option for reading resources. If application code already has a class in the module and only needs a resource associated with that class, familiar APIs like `Class.getResourceAsStream()` or `ClassLoader.getResourceAsStream()` are usually simpler.

`ModuleReader` is a better fit when an application needs to work with **module contents discovered by name or path**, prior to loading classes of that module. For example:

- modular JAR inspectors or analyzers;
- installers/plugin managers that need to list metadata and resources before activating a plugin;
- diagnostic tools for module path contents;
- build or deployment systems that need to verify packaged resources.

Do not use `ModuleReader` just to replace `Class.getResourceAsStream()` in normal business code if the application already knows the class owning the resource.

## 6. Lifecycle and Resource Management

Safety rules:

1. Locate `ModuleReference` using `ModuleFinder`.
2. Open `ModuleReader` with `reference.open()` inside try-with-resources.
3. Close streams returned by `reader.open()` after reading.
4. Close streams returned by `reader.list()` after iterating.
5. Call `reader.release(buffer)` in a `finally` block for every buffer obtained from `reader.read()`.
6. Do not use the reader or associated streams/buffers after closing or releasing.

`ModuleReader` is an abstraction over module contents; it does not convert URIs into file paths on its own and does not require the application to unpack modular JARs. Using the reader's methods keeps code independent of how modules are stored.

## 7. Pitfalls to Avoid

- **Confusing `ModuleReader` with a class loader:** the reader reads contents; the class loader is responsible for loading classes into the JVM.
- **Assuming `find()` reads content:** `find()` only returns a URI if the location is found. Use `open()` or `read()` to obtain bytes.
- **Assuming the URI is always a file URI:** resources may reside inside a modular JAR. Do not always use `Path.of(uri)` or `Files.readAllBytes`.
- **Forgetting to close `ModuleReader`:** may hold open file handles or provider resources.
- **Forgetting to close the stream from `list()`:** the stream may hold resources until closed.
- **Forgetting `release()` after `read()`:** the implementation may manage buffers backed by resources that need to be returned.
- **Assuming `javac` copies resource files:** configure the build tool's resource step or copy into the exploded module before packaging.
- **Treating `Optional.empty()` as an I/O error:** a missing resource differs from a read failure causing `IOException`.
- **Treating ModuleReader as a sandbox mechanism:** reading module contents does not establish a security boundary or restrict code execution privileges.

## 8. Checklist for Browsing Module Contents

- [ ] Located the correct module using `ModuleFinder` and verified its name in the descriptor.
- [ ] Opened the reader using `ModuleReference.open()`.
- [ ] Resource names use relative paths with `/` and no leading `/`.
- [ ] Closed streams from `list()` and `open()`.
- [ ] Called `release()` for every `ByteBuffer` returned by `read()`.
- [ ] Handled `Optional.empty()` for nonexistent resources.
- [ ] Handled `IOException` and invalid resource names.
- [ ] Did not assume URIs are ordinary file paths.
- [ ] Verified that resources are actually packaged in the modular JAR or exploded module.

## References

1. [Java SE 25 API — ModuleReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleReader.html), `list`, `find`, `open`, `read`, `release`, and `close`.
2. [Java SE 25 API — ModuleReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleReference.html), opening a `ModuleReader` from a module reference.
3. [Java SE 25 API — ModuleFinder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleFinder.html), finding modules from the module path.
4. [Java SE 25 API — ModuleDescriptor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleDescriptor.html), module descriptor metadata.
5. [The javac Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) and [The jar Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html), compiling modules and packaging modular JARs.

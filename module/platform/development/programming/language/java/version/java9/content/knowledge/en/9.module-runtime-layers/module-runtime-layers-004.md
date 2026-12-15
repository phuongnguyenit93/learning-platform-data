# ModuleReference, ModuleDescriptor, and ModuleReader

In the Java Platform Module System (JPMS), the three types `ModuleReference`, `ModuleDescriptor`, and `ModuleReader` work together to locate a module, describe its structure, and read resources inside that module. They are commonly used when building module analysis tools, inspecting the module path, reading metadata, or working with module contents independently of storage location.

These APIs belong to the `java.lang.module` package and remain in use in current Java versions.

## 1. Roles and Relationships

| Type | Role | Questions Answered by the API |
|---|---|---|
| `ModuleDescriptor` | Describes module metadata and directives | What is the module's name, which modules does it depend on, which packages does it export/open, and which services does it provide or use? |
| `ModuleReference` | Represents a discovered module and holds its descriptor along with an optional location | Where was this module found and how can a reader be opened for it? |
| `ModuleReader` | Reads resources contained within the module's content | Which resources does the module contain and how can resource contents be retrieved? |

Typical workflow:

1. Use `ModuleFinder` to find modules in the runtime image or locations on the module path.
2. Obtain a `ModuleReference` from the search result.
3. Call `reference.descriptor()` to read metadata as a `ModuleDescriptor`.
4. Call `reference.open()` to create a `ModuleReader`.
5. Use the reader to find, list, or read resources; close resources after use.

`ModuleReference` is not a running `Module` object inside a `ModuleLayer`. It is a reference to the module's content and the descriptor of that content. Likewise, `ModuleReader` reads resources; it does not resolve dependencies or load classes into the JVM.

## 2. ModuleDescriptor: Describing a Module

`ModuleDescriptor` is an immutable metadata object describing a named module. A descriptor can be obtained from a `ModuleReference`, parsed from a `module-info.class` file, or created in memory using a builder.

### 2.1. Key Information

Commonly used methods:

| Method | Meaning |
|---|---|
| `name()` | Module name, e.g. `java.base`. |
| `modifiers()` | Module modifiers. |
| `isOpen()` | Indicates whether this is an open module. |
| `isAutomatic()` | Indicates whether the descriptor represents an automatic module. |
| `requires()` | Set of modules on which this module declares dependencies. |
| `exports()` | Packages exported to other modules. |
| `opens()` | Packages opened for deep reflection access at runtime. |
| `uses()` | Services that the module consumes. |
| `provides()` | Services for which the module provides implementations. |
| `packages()` | Set of package names belonging to the module. |
| `version()`, `rawVersion()` | Module version if present. |
| `mainClass()` | Main class if declared by the descriptor. |

The returned collections are unmodifiable sets. Iterate or query them rather than attempting to modify them directly. `Optional` is used for information that may not exist, such as version, main class, or location.

### 2.2. Understanding Directives

- **`requires`** declares dependencies between modules. `requires transitive` allows modules that depend on the current module to also read the transitive dependency. `requires static` denotes a dependency needed at compile time that may be absent at runtime.
- **`exports`** exposes public types in a package to other modules. Export does not equate to opening deep reflection access.
- **`opens`** allows deep reflection access into a package at runtime. This is the mechanism typically required by frameworks that need to inspect fields or constructors. `open module` opens all packages of the module for deep reflection.
- **`uses`** declares services consumed by the module.
- **`provides`** declares services and their corresponding provider classes; this mechanism is used with Java `ServiceLoader`.

For `exports` or `opens` with a target list, the directive applies only to the specified modules. An empty target set indicates that the directive is not restricted to a specific list of modules.

### 2.3. Creating a Descriptor with a Builder

Primary factory methods:

- `ModuleDescriptor.newModule(name)`: creates a builder for a regular named module.
- `ModuleDescriptor.newOpenModule(name)`: creates a builder for an open module.
- `ModuleDescriptor.newAutomaticModule(name)`: creates a builder for an automatic module descriptor.

The builder provides operations such as `requires(...)`, `exports(...)`, `opens(...)`, `uses(...)`, `provides(...)`, `packages(...)`, `version(...)`, and `mainClass(...)`. Call `build()` to produce an immutable descriptor. The builder validates metadata; duplicate directives or invalid names can cause descriptor creation to fail.

Automatic modules remain part of JPMS: they allow JARs without `module-info.class` to be placed on the module path during migration. `isAutomatic()` helps identify this case. When designing new modules, an explicit descriptor expresses dependencies and package boundaries more clearly.

Example of creating a descriptor in memory:

```java
ModuleDescriptor descriptor = ModuleDescriptor.newModule("com.example.orders")
        .requires("java.logging")
        .exports("com.example.orders.api")
        .uses("com.example.orders.spi.PaymentGateway")
        .provides("com.example.orders.spi.PaymentGateway",
                List.of("com.example.orders.internal.DefaultPaymentGateway"))
        .packages(Set.of(
                "com.example.orders.api",
                "com.example.orders.spi",
                "com.example.orders.internal"))
        .build();
```

This snippet creates metadata in memory. It does not create a `module-info.class` file, JAR, implementation classes, or directory layout for the module. Declared packages and classes must match the actual module content when the descriptor is used to describe a real module.

### 2.4. Reading a Descriptor from `module-info.class`

`ModuleDescriptor.read(...)` parses a descriptor from the bytes of a `module-info.class` file. Overloads accept an `InputStream` or `ByteBuffer`; overloads with an additional `Supplier<Set<String>>` allow supplying the module's actual package set.

A package finder is useful when you need the complete list of packages, including packages that are neither exported nor opened. `module-info.class` itself describes directives, but does not necessarily list every package present in the module's contents. When using an `InputStream`, the caller is responsible for closing the stream. If the buffer comes from `ModuleReader.read`, you must call `release(buffer)` after processing.

## 3. ModuleReference: Reference to a Discovered Module

`ModuleReference` is an abstract class representing a module along with its descriptor. Its constructor is protected; in normal applications, you obtain instances from `ModuleFinder` rather than instantiating them directly.

Three key methods:

- `descriptor()`: returns the module's `ModuleDescriptor`.
- `location()`: returns an `Optional<URI>` describing the module's location if known. Do not assume a value is always present or that the URI always uses the `file:` scheme; modules in the runtime image may use `jrt:` URIs.
- `open()`: opens the module's content and returns a `ModuleReader`; this operation may throw `IOException`.

Example of finding a module in the runtime image:

```java
ModuleReference reference = ModuleFinder.ofSystem()
        .find("java.base")
        .orElseThrow();

ModuleDescriptor descriptor = reference.descriptor();
System.out.println(descriptor.name());
```

`ModuleFinder.ofSystem()` finds modules belonging to the runtime image. `ModuleFinder.of(Path...)` finds modules in the provided locations, such as modular JARs or exploded module directories on the module path. `find(name)` returns an `Optional<ModuleReference>`; `findAll()` returns the discovered modules.

Advanced applications can create custom implementations by subclassing `ModuleReference` and providing an appropriate `ModuleReader` for custom module storage. Most applications only need to use the references returned by `ModuleFinder`.

## 4. ModuleReader: Reading Resources in a Module

`ModuleReader` is an interface extending `Closeable`. It provides a way to access resources without forcing the caller to know whether the module resides in a JAR, a directory, or the runtime image.

Resource names typically use relative paths with forward slashes, such as `module-info.class` or `java/lang/Object.class`. Do not concatenate resource names with local filesystem paths.

| Method | Result and Usage |
|---|---|
| `find(name)` | Returns `Optional<URI>` if the resource exists. The URI might not be a file URI. |
| `open(name)` | Returns `Optional<InputStream>` for sequential reading. Close the stream after use. |
| `read(name)` | Returns `Optional<ByteBuffer>` to read contents as a buffer. |
| `release(buffer)` | Releases the buffer obtained from `read` after processing finishes. |
| `list()` | Returns a `Stream<String>` containing resource names. The stream must be closed. |
| `close()` | Closes the reader and releases associated resources. |

Choose the method based on your needs:

- Only need to know if a resource exists and its URI: use `find`.
- Need to read data as a stream: use `open` and try-with-resources for the `InputStream`.
- Need to access data via a `ByteBuffer`: use `read`, then call `release` in a `finally` block.
- Need to inventory contents: use `list` and close the stream with try-with-resources.

An `Optional.empty()` result means the resource was not found. You should not assume every resource exists. `find` returns a URI to locate a resource; if the goal is to obtain bytes, `open` or `read` is usually more appropriate. A URI returned by a reader is not guaranteed to be a filesystem path that can be passed directly to `Files`.

Readers, streams, and buffers have their own lifecycles. Close the reader when finished; close streams returned by `open`; close streams returned by `list`; and release every buffer obtained from `read`. Do not continue using a buffer after it has been released. Do not share a single reader across multiple threads unless the specific implementation guarantees thread safety.

## 5. Complete Example: Finding a Module, Reading Its Descriptor, and Creating a New Descriptor

The standalone program below runs on Java 17 or later. It finds the system module `java.base`, reads the `module-info.class` resource via `ModuleReader`, parses that resource using `ModuleDescriptor.read`, and then creates another descriptor using the builder.

**ModuleMetadataDemo.java**

```java
import java.io.IOException;
import java.lang.module.ModuleDescriptor;
import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReader;
import java.lang.module.ModuleReference;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.Set;
import java.util.stream.Stream;

public class ModuleMetadataDemo {
    public static void main(String[] args) throws IOException {
        ModuleReference reference = ModuleFinder.ofSystem()
                .find("java.base")
                .orElseThrow();

        ModuleDescriptor actual = reference.descriptor();
        System.out.println("module=" + actual.name());
        System.out.println("automatic=" + actual.isAutomatic());

        try (ModuleReader reader = reference.open()) {
            System.out.println("module-info.class found="
                    + reader.find("module-info.class").isPresent());

            try (Stream<String> names = reader.list()) {
                System.out.println("Object.class listed="
                        + names.anyMatch("java/lang/Object.class"::equals));
            }

            ByteBuffer bytes = reader.read("module-info.class").orElseThrow();
            try {
                ModuleDescriptor parsed = ModuleDescriptor.read(bytes);
                System.out.println("parsed descriptor=" + parsed.name());
            } finally {
                reader.release(bytes);
            }
        }

        ModuleDescriptor declared = ModuleDescriptor.newModule("com.example.orders")
                .requires("java.logging")
                .exports("com.example.orders.api")
                .uses("com.example.orders.spi.PaymentGateway")
                .provides("com.example.orders.spi.PaymentGateway",
                        List.of("com.example.orders.internal.DefaultPaymentGateway"))
                .packages(Set.of(
                        "com.example.orders.api",
                        "com.example.orders.spi",
                        "com.example.orders.internal"))
                .build();

        System.out.println("declared module=" + declared.name());
        System.out.println("requires java.logging=" + declared.requires().stream()
                .anyMatch(requirement -> requirement.name().equals("java.logging")));
        System.out.println("exports API=" + declared.exports().stream()
                .anyMatch(export -> export.source().equals("com.example.orders.api")));
    }
}
```

Compile and run:

```bash
javac --release 17 ModuleMetadataDemo.java
java ModuleMetadataDemo
```

Stdout output:

```text
module=java.base
automatic=false
module-info.class found=true
Object.class listed=true
parsed descriptor=java.base
declared module=com.example.orders
requires java.logging=true
exports API=true
```

In the example:

- `ModuleFinder.ofSystem()` finds a reference to `java.base`.
- `reference.descriptor()` reads metadata without opening resources.
- `reference.open()` creates a reader; the reader is closed automatically when exiting the try-with-resources block.
- `find` checks the presence of `module-info.class`; `list` checks resource names inside the module.
- `read` obtains the descriptor's bytes. `ModuleDescriptor.read` parses the buffer, and then `release` returns the buffer to the reader even if parsing raises an error.
- The builder creates a new descriptor, and queries on `requires()` and `exports()` confirm that the metadata was recorded.

Results depend on the contents of the running runtime image; this example uses standard resources from the `java.base` module, present in a full JDK.

## 6. When Should You Use Each API?

- Use **`ModuleDescriptor`** when you need to inspect dependencies, modifiers, package boundaries, service declarations, version, or main class without reading individual resources.
- Use **`ModuleReference`** when you need to hold onto a module discovered by `ModuleFinder`, retrieve its descriptor, or open a reader for the module's contents.
- Use **`ModuleReader`** when you need to list, find, or read module resources independently of the storage format.

The three APIs have distinct responsibilities. If you only need metadata, reading the descriptor is usually sufficient. Only open a reader when you need to access module contents; opening a reader creates additional resources that must be managed.

## 7. Common Mistakes and How to Avoid Them

1. **Assuming `location()` always has a URI:** the return value is an `Optional`; check before using it. The URI is also not guaranteed to be `file:`.
2. **Confusing a descriptor with a running module:** `ModuleDescriptor` only describes metadata. It does not represent a `Module` instance inside a `ModuleLayer`.
3. **Confusing `exports` with `opens`:** export controls access to public types; open permits deep reflection at runtime.
4. **Forgetting to close readers or streams:** use try-with-resources for `ModuleReader`, `InputStream`, and `Stream<String>`.
5. **Forgetting to release buffers:** every `ByteBuffer` obtained from `ModuleReader.read` must be returned using `release` after processing.
6. **Treating a URI from `find` as a file path:** the URI may use a different scheme. Use `open` or `read` if you need to retrieve contents.
7. **Assuming a builder creates a physical module:** `ModuleDescriptor.Builder` only creates metadata. To have an executable module, the module's contents and descriptor must be packaged or laid out properly according to JPMS.
8. **Not checking `Optional`:** a module or resource might not exist; handle the empty case instead of assuming a result is always present.

## 8. Summary

`ModuleDescriptor` describes a module; `ModuleReference` represents a discovered module; `ModuleReader` accesses resources inside a module. In the standard JPMS workflow, `ModuleFinder` provides the starting point, the reference supplies the descriptor and reader, and the caller is responsible for managing the reader, streams, and buffers according to their lifecycles.
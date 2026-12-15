# Looking Up Symbols in Path-Loaded Libraries, Class Loader Libraries, and Platform Libraries

To call a native function using the Foreign Function & Memory API (FFM API), Java needs to know the address of that function in the process. A function name exported from a native library is called a **symbol**. `SymbolLookup` provides ways to find symbols from different sources: libraries loaded directly by path or name, libraries already loaded by a class loader, and platform libraries provided to the process by the operating system.

The FFM API became a standard API in Java 22 and now resides in the `java.lang.foreign` package of the `java.base` module. The examples in this lesson use `SymbolLookup`, `Linker`, `MemorySegment`, and `MethodHandle` from the current standard API. There is no need to use old incubator or preview classes.

## 1. What Are Symbols and `SymbolLookup`?

A native function exported from a library can be looked up by its symbol name. For example, a C library might provide the function:

```c
int add(int left, int right) {
    return left + right;
}
```

When the library is loaded into the process, the operating system's dynamic loader manages the symbols exported by the library. Java needs to look up the address of the `add` symbol before creating a native call.

`SymbolLookup` is an interface in `java.lang.foreign` used to look up symbols by name:

```java
Optional<MemorySegment> address = lookup.find("add");
```

The `find(String name)` method returns an `Optional<MemorySegment>`:

- Present if the lookup finds the symbol.
- Empty if the symbol does not exist in that lookup source.

The returned `MemorySegment` represents the symbol's address. When the symbol is a native function, this segment is passed to `Linker.downcallHandle(...)` to create a `MethodHandle`. `SymbolLookup` itself only finds the address; it does not describe the function signature. The signature must still be accurately described using a `FunctionDescriptor`.

Three main lookup sources are used in this lesson:

| Symbol source | API | Role |
| --- | --- | --- |
| Library loaded by path or name | `SymbolLookup.libraryLookup(...)` | Loads a native library and looks up symbols within that library. |
| Library loaded by class loader | `SymbolLookup.loaderLookup()` | Looks up symbols in native libraries already loaded by the caller's class loader. |
| Platform libraries | `Linker.defaultLookup()` | Looks up symbols in the set of platform libraries provided to the process by the operating system. |

## 2. Looking Up Symbols in a Library Loaded by Path

### 2.1. Using `SymbolLookup.libraryLookup(Path, Arena)`

When the exact location of the native library file is known, use the overload taking a `Path`:

```java
SymbolLookup lookup = SymbolLookup.libraryLookup(
    Path.of("/opt/myapp/native/libmathops.so"),
    arena
);
```

The path must point to a native library file compatible with the running operating system and architecture. With this API, you should pass an absolute path to unambiguously identify the file to load. The file extension varies by platform, such as `.so` on Linux, `.dylib` on macOS, and `.dll` on Windows.

The library is loaded via the operating system's dynamic loader. The passed `Arena` manages the lifetime of the lookup and the loaded library. When the arena is closed, the segments representing symbols from that lookup become invalid and library resources are released according to the FFM API mechanism. Therefore, all calls using functions from the library must complete before closing the arena.

### 2.2. Example: Finding and Calling the `add` Function

Suppose the native library exports the C function `add(int, int)` and the library file is at a platform-appropriate path. A Java program can find the symbol and create a downcall as follows:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

public class PathLookupExample {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup lookup = SymbolLookup.libraryLookup(
                Path.of("/opt/myapp/native/libmathops.so"),
                arena
            );

            MemorySegment addAddress = lookup.find("add")
                .orElseThrow(() -> new IllegalArgumentException(
                    "Symbol add not found in libmathops"
                ));

            MemoryLayout cInt = linker.canonicalLayouts().get("int");
            MethodHandle add = linker.downcallHandle(
                addAddress,
                FunctionDescriptor.of(
                    cInt,
                    cInt,
                    cInt
                )
            );

            int result = (int) add.invokeExact(10, 20);
            System.out.println(result); // 30
        }
    }
}
```

`FunctionDescriptor.of(...)` describes a function returning `int` and taking two `int` parameters. The descriptor must match the real signature of the native function. `invokeExact` invokes the function with the exact described types; the example declares `throws Throwable` to handle any throwables `MethodHandle` may throw.

The example retrieves the layout of the C `int` type from `linker.canonicalLayouts()` to use the size and alignment matching the current ABI. This approach describes native C types directly rather than assuming every C type matches a Java layout across all platforms.

The path in the example is an illustrative Linux path. When running on Windows or macOS, replace it with the absolute path to the corresponding library file. The library must also be compiled for the same architecture and ABI as the JVM.

### 2.3. Using a Library Name Instead of a Path

If you want the dynamic loader to locate the library by name using the platform's search configuration, you can use the overload taking a `String`:

```java
try (Arena arena = Arena.ofConfined()) {
    SymbolLookup lookup = SymbolLookup.libraryLookup("mathops", arena);

    MemorySegment addAddress = lookup.find("add")
        .orElseThrow(() -> new IllegalArgumentException("add not found"));

    // Use addAddress to create a downcall handle as in the previous example.
}
```

The library name is mapped according to the platform's naming conventions and loaded via the system's library search mechanism. For instance, the logical name `mathops` typically corresponds to `libmathops.so` on Linux or `mathops.dll` on Windows. The library location must be on the search path used by the platform's dynamic loader.

Choose the `Path` overload when the application needs to specify the exact file to load. Choose the `String` overload when the library is deployed using the runtime environment's standard library search mechanism.

## 3. Looking Up Symbols in Libraries Loaded by a Class Loader

### 3.1. `SymbolLookup.loaderLookup()`

An application might already have loaded a native library using `System.load(...)` or `System.loadLibrary(...)`, for instance to integrate with JNI or another component in the application. If the library was loaded by the class loader of the class performing the lookup, the FFM API can look up symbols in that library via:

```java
SymbolLookup lookup = SymbolLookup.loaderLookup();
```

`loaderLookup()` does not load any additional library file. It provides a lookup over the native libraries already loaded by the caller's class loader. Thus, this lookup is useful when the application wants to use symbols from a library already present in the runtime environment.

### 3.2. Example: Using a Library Loaded with `System.load`

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;

public class LoaderLookupExample {
    public static void main(String[] args) throws Throwable {
        // System.load requires an absolute path.
        System.load("/opt/myapp/native/libmathops.so");

        // Look up symbols in libraries loaded by this class's class loader.
        SymbolLookup lookup = SymbolLookup.loaderLookup();
        MemorySegment addAddress = lookup.find("add")
            .orElseThrow(() -> new IllegalArgumentException("add not found"));

        Linker linker = Linker.nativeLinker();
        MemoryLayout cInt = linker.canonicalLayouts().get("int");
        MethodHandle add = linker.downcallHandle(
            addAddress,
            FunctionDescriptor.of(
                cInt,
                cInt,
                cInt
            )
        );

        int result = (int) add.invokeExact(3, 4);
        System.out.println(result); // 7
    }
}
```

`System.loadLibrary("mathops")` can be used when the library is installed in the runtime environment's library search path. Both `System.load` and `System.loadLibrary` remain current Java APIs for loading native libraries; `loaderLookup()` enables FFM to look up symbols in libraries loaded per class loader.

### 3.3. Class Loader Scope

This lookup depends on the class loader that loaded the library:

- Libraries loaded by the caller's class loader can be found via `loaderLookup()` from that caller.
- A library loaded by a different class loader does not automatically become visible to the current class loader.
- The lookup does not replace the library loading step. If the library has not been loaded yet, it must be loaded using an appropriate mechanism first.

The lifetime of a library loaded with `System.load` or `System.loadLibrary` is tied to the class loader's native library management mechanism. When designing applications with multiple class loaders or plugins, identify which class loader owns the library and which class loader performs the lookup.

## 4. Looking Up Symbols in Platform Libraries

### 4.1. `Linker.defaultLookup()`

Some symbols belong to platform libraries that are loaded or provided to the process by the operating system. The FFM API provides the linker's default lookup via `Linker.defaultLookup()`:

```java
Linker linker = Linker.nativeLinker();
SymbolLookup platformLookup = linker.defaultLookup();
```

This lookup searches for symbols in the set of platform libraries that the linker resolves for the current operating system. For example, on many platforms, standard C functions such as `strlen` can be found via the default lookup.

`defaultLookup()` does not take an `Arena` because the application is not directly loading a new library file through this lookup. The symbols are available from the process's native environment. The exact set of symbols depends on the operating system, architecture, and linker; do not assume every function from every system library can be found.

### 4.2. Example: Looking Up `strlen`

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class PlatformLookupExample {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        SymbolLookup platformLookup = linker.defaultLookup();

        MemorySegment strlenAddress = platformLookup.find("strlen")
            .orElseThrow(() -> new IllegalArgumentException(
                "The current platform does not provide symbol strlen via defaultLookup"
            ));

        MemoryLayout sizeT = linker.canonicalLayouts().get("size_t");
        MethodHandle strlen = linker.downcallHandle(
            strlenAddress,
            FunctionDescriptor.of(sizeT, ValueLayout.ADDRESS)
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment text = arena.allocateFrom("Java FFM");
            long length = (long) strlen.invoke(text);
            System.out.println(length); // 8 ASCII bytes
        }
    }
}
```

`strlen` takes the address of a C string terminated by a `\0` byte and returns `size_t`. The example retrieves the `size_t` layout from `Linker.canonicalLayouts()` to match the current ABI, rather than assuming this type always has the same size on every platform. `Arena` only manages the allocated native string; the `strlen` symbol is found from the platform lookup.

## 5. Comparing and Choosing a Lookup Source

| Scenario | Recommended API | Lifetime and notes |
| --- | --- | --- |
| The application knows the exact library file to load | `SymbolLookup.libraryLookup(Path, arena)` | The lookup and library are tied to the arena; close the arena after all calls finish. |
| The library resides in the system's standard search path | `SymbolLookup.libraryLookup(String, arena)` | The name is mapped according to platform conventions; results depend on the dynamic loader configuration. |
| The library was already loaded with `System.load` or `System.loadLibrary` by the current class loader | `SymbolLookup.loaderLookup()` | Does not reload the library; lookup scope depends on the caller's class loader. |
| Functions available in the process's platform libraries | `Linker.defaultLookup()` | Does not load custom libraries; symbols are platform-dependent. |

Choose the lookup source based on where library ownership lies. When the application directly manages a native library, `libraryLookup` paired with `Arena` ties the library's lifetime to the scope of work. When a library has already been loaded by a class loader, `loaderLookup` allows reusing it. For platform symbols, use `defaultLookup` and verify that the symbol actually exists on the target platform.

## 6. Handling Missing Symbols

`find` returns an `Optional<MemorySegment>`, so you must handle the case where the symbol does not exist. You can use `orElseThrow` to fail fast with a clear message:

```java
MemorySegment address = lookup.find("calculate")
    .orElseThrow(() -> new IllegalStateException(
        "The library does not export symbol calculate"
    ));
```

If a symbol is not found, check the following in order:

1. Whether the library is the right file, version, and architecture.
2. Whether the library was loaded successfully and is still within a valid lifetime.
3. Whether the symbol name is exact, including case sensitivity and compiler export rules.
4. Whether the symbol is exported to the dynamic symbol table or hidden by visibility settings.
5. Whether the lookup is using the right source: `libraryLookup`, `loaderLookup`, or `defaultLookup`.

With C++ libraries, function names may be altered by the compiler according to name mangling rules. If you want to look them up by a simple name like `add`, provide a wrapper function with C linkage, such as declaring `extern "C"` in C++ code along with appropriate platform export directives.

## 7. Native Access and Symbol Lifetime

Loading native libraries and calling native functions belong to the JVM's native access domain. Restricted FFM methods require native access to be explicitly granted. For applications on the classpath, you can launch with:

```bash
java --enable-native-access=ALL-UNNAMED -cp out PathLookupExample
```

For modular applications, only enable permission for modules that actually need to use native access:

```bash
java --enable-native-access=com.example.app -m com.example.app/com.example.PathLookupExample
```

Starting in JDK 24, the JVM warns when an application uses native access without having it explicitly enabled under the current default policy. Applications should explicitly configure the modules requiring this permission for consistent behavior across JDK versions.

Pay special attention to the lifetime of symbols and libraries:

- With `libraryLookup`, keep the arena open for the entire time you use symbols and downcall handles created from that library. Do not continue invoking handles after the arena closes and the library's lifetime ends.
- With `loaderLookup`, ensure the class loader owning the library remains alive and the library has not been unloaded with the class loader's lifecycle.
- With `defaultLookup`, symbols belong to the process's platform library set; you must still verify the symbol exists on the target operating system.
- Do not retain a native address or method handle and use it after the library containing the function has reached the end of its lifetime.

Furthermore, finding a symbol does not mean Java knows the function's true signature. A `FunctionDescriptor` with the wrong return type, parameter order, pointer size, or ABI rules can lead to corrupted data, memory corruption, or abnormal JVM termination. Cross-check the native header and library documentation before creating a downcall handle.

## 8. Key Takeaways

`SymbolLookup` locates a symbol's address from a specific source. Use `libraryLookup(Path, Arena)` when you need to load a library file by path, `libraryLookup(String, Arena)` when you want to load by name via the system search mechanism, `loaderLookup()` when the library has already been loaded by the caller's class loader, and `Linker.defaultLookup()` when looking up symbols from the process's platform libraries.

`find()` returns an `Optional<MemorySegment>`, so always handle missing symbols. Once the address is found, use `FunctionDescriptor` and `Linker.downcallHandle(...)` to describe and create the native call. Always keep libraries, symbols, and handles within valid lifetimes; verify the ABI and native access before running.

## References

- [SymbolLookup — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/SymbolLookup.html)
- [Linker — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Linker.html)
- [FunctionDescriptor — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html)
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472)

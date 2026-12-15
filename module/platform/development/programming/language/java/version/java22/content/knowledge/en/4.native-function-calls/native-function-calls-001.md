# Calling C Libraries Using Linker, SymbolLookup, and FunctionDescriptor

Java 22 finalized the Foreign Function & Memory API (FFM) in the `java.lang.foreign` package. This API allows Java to call native functions according to the platform's ABI without writing JNI classes or using the preview FFM APIs from earlier releases.

Calling a C function from Java typically involves four tasks: loading the native library, looking up the target function's address, describing the function signature according to C calling conventions, and creating and invoking a `MethodHandle`. The three components `Linker`, `SymbolLookup`, and `FunctionDescriptor` work together to carry out this workflow.

## 1. Roles of the Components

| Component | Role |
| --- | --- |
| `Linker` | Represents the linker for the current native ABI. It creates a `MethodHandle` to call a native function address. |
| `SymbolLookup` | Looks up a symbol, such as a C function name, within a specified library or symbol scope. The result is a `MemorySegment` representing the symbol's address. |
| `FunctionDescriptor` | Describes the return type and parameters of a native function using `MemoryLayout`s. The description must match the actual C function signature. |
| `Arena` | Manages the lifetime of native memory regions. In the example, the arena keeps the symbol address valid during the function call. |
| `MethodHandle` | Represents the linked invocation. Java invokes this handle using `invokeExact`. |

The processing flow can be visualized as follows:

```mermaid
flowchart TD
    A[Compiled C library] --> B[SymbolLookup finds symbol]
    B --> C[MemorySegment holds function address]
    C --> D[FunctionDescriptor describes C signature]
    D --> E[Linker creates MethodHandle]
    E --> F[invokeExact calls native function]
    F --> G[Result returned to Java]
```

`Linker` does not infer function signatures from the library on its own. The developer must provide a `FunctionDescriptor` that matches the C declaration, including the return type, each parameter's type, and the ABI convention used by the library.

## 2. Preparing a Small C Library

The example below creates an `add` function that takes two 32-bit integers and returns their sum. The function must be exported so that `SymbolLookup` can find it.

Create the file `mathops.c`:

```c
#include <stdint.h>

#if defined(_WIN32)
    #define EXPORT __declspec(dllexport)
#else
    #define EXPORT __attribute__((visibility("default")))
#endif

EXPORT int32_t add(int32_t left, int32_t right) {
    return left + right;
}
```

Compile it into a shared library. Choose the command appropriate for your operating system and place the resulting file in your application's `native` directory:

```bash
# Linux
cc -fPIC -shared mathops.c -o native/libmathops.so

# macOS
cc -dynamiclib mathops.c -o native/libmathops.dylib

# Windows, using the Visual Studio Developer Command Prompt
cl /LD mathops.c /Fe:native/mathops.dll
```

The filename must match the library name that Java looks up. `System.mapLibraryName("mathops")` converts the logical name into a platform-specific filename, such as `libmathops.so`, `libmathops.dylib`, or `mathops.dll`.

## 3. Finding a Symbol and Creating a MethodHandle

File `CallNative.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

public class CallNative {
    public static void main(String[] args) throws Throwable {
        Path libraryPath = Path.of(
                "native",
                System.mapLibraryName("mathops")
        ).toAbsolutePath();

        Linker linker = Linker.nativeLinker();

        try (Arena arena = Arena.ofConfined()) {
            // Load the library and look up the address of the C function named "add".
            SymbolLookup symbols = SymbolLookup.libraryLookup(libraryPath, arena);
            MemorySegment addAddress = symbols.find("add")
                    .orElseThrow(() -> new UnsatisfiedLinkError(
                            "Symbol add not found in " + libraryPath
                    ));

            // C: int32_t add(int32_t left, int32_t right)
            FunctionDescriptor descriptor = FunctionDescriptor.of(
                    ValueLayout.JAVA_INT, // Return type
                    ValueLayout.JAVA_INT, // First parameter
                    ValueLayout.JAVA_INT  // Second parameter
            );

            MethodHandle add = linker.downcallHandle(addAddress, descriptor);

            int result = (int) add.invokeExact(20, 22);
            System.out.println("20 + 22 = " + result);
        }
    }
}
```

When run successfully, the program prints:

```text
20 + 22 = 42
```

### Step 1: Obtain the Native Linker

```java
Linker linker = Linker.nativeLinker();
```

`Linker.nativeLinker()` obtains the linker corresponding to the native ABI of the current process. The ABI specifies how arguments are passed, how return values are received, data alignment, and machine-level details when calling functions. Therefore, the application must load a library compiled for the exact operating system and CPU architecture it is running on.

### Step 2: Load the Library and Look Up the Symbol

```java
try (Arena arena = Arena.ofConfined()) {
    SymbolLookup symbols = SymbolLookup.libraryLookup(libraryPath, arena);
    MemorySegment address = symbols.find("add").orElseThrow();
}
```

`SymbolLookup.libraryLookup(Path, Arena)` loads the library from the given path and creates a symbol lookup for that library. `find("add")` returns an `Optional<MemorySegment>`: present when the symbol exists and empty when it is not found. Using `orElseThrow` ensures an error is reported immediately at the lookup step.

Here, `MemorySegment` represents the native function address, not an ordinary Java data region. The passed-in arena manages the lifetime of the library load and symbol. Keep the arena open for the entire duration you use this address; once the arena is closed, do not continue calling handles based on the invalidated address.

If the library was already loaded by another mechanism, `SymbolLookup.loaderLookup()` can look up symbols from libraries loaded by the class loader. For examples that manage the library path directly, `libraryLookup` makes it explicit which library is being used.

### Step 3: Describe the Signature with FunctionDescriptor

```java
FunctionDescriptor descriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,
        ValueLayout.JAVA_INT,
        ValueLayout.JAVA_INT
);
```

`FunctionDescriptor.of(returnLayout, argumentLayouts...)` takes the return layout first, followed by the layout of each parameter in the exact order of the C declaration. `ValueLayout.JAVA_INT` describes a 32-bit integer, matching `int32_t` in the example.

For C functions returning `void`, use `FunctionDescriptor.ofVoid(argumentLayouts...)`. For C pointers, the corresponding layout is `ValueLayout.ADDRESS`; the Java-side value is typically represented as a `MemorySegment`.

Do not assume every C integer type has the same size as the Java type of the same name. For example, the size of `long` in C depends on the ABI and operating system. When describing platform-dependent C types, retrieve the canonical layout from the linker:

```java
var cLayouts = linker.canonicalLayouts();
var cLongLayout = cLayouts.get("long");
```

The layouts in `canonicalLayouts()` reflect how the current native ABI represents standard C types. Choose the right layout based on the C declaration and verify the actual types used by the library.

### Step 4: Create and Invoke the Downcall Handle

```java
MethodHandle add = linker.downcallHandle(address, descriptor);
int result = (int) add.invokeExact(20, 22);
```

`downcallHandle` links the function address with the signature descriptor and returns a `MethodHandle`. The name *downcall* denotes a call going down from Java into native code. `invokeExact` requires the argument types and return type at the call site to match the handle's type exactly; in the example, the handle has the type `(int, int)int`.

## 4. Running the Program

Compile the Java class:

```bash
javac --release 22 CallNative.java
```

Run the program and enable native access for code on the classpath:

```bash
java --enable-native-access=ALL-UNNAMED -cp . CallNative
```

If the application runs as a named module, replace `ALL-UNNAMED` with the module name permitted to call native APIs, for example:

```bash
java --enable-native-access=com.example.app -m com.example.app/com.example.app.CallNative
```

The FFM API contains operations subject to native access restrictions. The `--enable-native-access` flag explicitly declares which modules are permitted to perform those operations. When packaging the application, configure this flag in the launch command or corresponding runtime configuration.

## 5. Notes When Working with Native Data

- **Match the C signature:** The return type, parameter types, parameter order, and ABI in `FunctionDescriptor` must match the exported function exactly. A mismatched layout can corrupt data, corrupt memory, or cause the process to terminate abnormally.
- **Lifecycle management:** Do not use a `MemorySegment` or `MethodHandle` tied to a library address after the arena managing them has been closed. If a C function retains a pointer for use after returning, the pointed-to memory must remain alive for the entire time C uses it.
- **C strings:** A C string is typically a sequence of bytes terminated by a NUL byte (`\0`), whereas Java's `String` does not use that representation. Encode strings using the encoding required by the library and allocate native memory with the appropriate terminator byte. `Arena.allocateFrom(String)` creates a memory region containing a NUL-terminated UTF-8 string.
- **Pointers and null values:** Use `ValueLayout.ADDRESS` in the descriptor for pointer parameters. Check the library's conventions regarding null pointers, memory ownership, and whether the function frees or retains the pointer.
- **Library compatibility:** The library must match the operating system, CPU architecture, and ABI of the Java process. Additionally, its dependent libraries must be discoverable by the operating system.
- **Linking errors:** `UnsatisfiedLinkError` usually indicates the library could not be loaded or the symbol was not found. `WrongMethodTypeException` can occur when the call signature of `invokeExact` does not match the handle's type.
- **Safety boundary:** FFM allows working directly with native addresses and memory; the JVM cannot automatically guarantee every access is valid. Only pass addresses, sizes, and data that have been validated against the library's contract.

## 6. When to Use This Workflow?

The `Linker` + `SymbolLookup` + `FunctionDescriptor` workflow is suitable when a Java application needs to leverage an existing C library, call OS APIs, or integrate with a native component without writing JNI classes manually. A `MethodHandle` can be reused once linked instead of looking up the symbol and creating the handle on every call.

For reliable calls, start from the C header or the library's ABI documentation, determine the exact data types and memory ownership, and then describe them with the corresponding layouts. The `add` example only passes integers and is therefore straightforward; functions taking structs, arrays, or pointers require more careful layout descriptions and memory lifecycle management.

The FFM API in `java.lang.foreign` has been a standard API since Java 22. When developing on modern JDKs, prefer this API over old incubator FFM examples or code based on pre-Java 22 preview APIs.

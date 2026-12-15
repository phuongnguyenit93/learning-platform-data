# Creating Downcall Handles and Calling Native Functions via MethodHandle

The Foreign Function & Memory API (FFM) lets Java directly call functions written in C or a compatible native language without declaring `native` methods via JNI. Calling from Java into native code is known as a **downcall**. FFM creates a `MethodHandle` representing that call; when the handle is invoked, the JVM and native linker convert Java arguments into the representation required by the platform's ABI and invoke the native function.

FFM was standardized in Java 22 under JEP 454 in the `java.lang.foreign` package. This API is final, so preview flags do not need to be enabled. This lesson focuses on finding a function's address, describing its signature with `FunctionDescriptor`, creating a downcall handle, and invoking it with `MethodHandle.invokeExact`.

## 1. Workflow for Creating and Calling a Downcall Handle

A typical native call consists of the following steps:

1. Obtain the `Linker` matching the running operating system and CPU architecture.
2. Look up the native function's symbol in a loaded library.
3. Describe the function's return type and parameters using `FunctionDescriptor`.
4. Call `Linker.downcallHandle(...)` to create a `MethodHandle`.
5. Invoke the handle with arguments whose Java types match the described signature.

```mermaid
flowchart TD
    A[Native library] --> B[SymbolLookup.find]
    B --> C[MemorySegment: function address]
    D[FunctionDescriptor: return and arguments] --> E[Linker.downcallHandle]
    C --> E
    E --> F[MethodHandle]
    F --> G[MethodHandle.invokeExact]
    G --> H[Native function]
    H --> I[Return value to Java]
```

Key API classes:

| Component | Role |
| --- | --- |
| `Linker` | Knows the platform ABI and creates links between Java and native functions |
| `SymbolLookup` | Looks up symbol addresses in native libraries |
| `MemorySegment` | Represents a function address or a native memory region |
| `FunctionDescriptor` | Describes the return type and parameter types of a native function |
| `MethodHandle` | Represents the linked native call |
| `Arena` | Manages native memory lifetimes and the lifetime of libraries loaded via `libraryLookup` |

## 2. Creating a C Function for Java to Call

We create a small native library containing an `add_ints` function that takes two C integers and returns their sum.

```c
// native_math.c
#if defined(_WIN32)
    #define EXPORT __declspec(dllexport)
#else
    #define EXPORT __attribute__((visibility("default")))
#endif

EXPORT int add_ints(int left, int right) {
    return left + right;
}
```

The function has the C signature:

```c
int add_ints(int left, int right);
```

This is a simple function for illustration. In real applications, a native function may process images, perform numerical computations, call system libraries, or reuse an existing C library.

### 2.1. Compiling the Native Library

Library names and formats depend on the operating system. You can use GCC or Clang on Linux/macOS and MSVC on Windows.

**Linux:**

```bash
cc -fPIC -shared native_math.c -o libnative_math.so
```

**macOS:**

```bash
cc -dynamiclib native_math.c -o libnative_math.dylib
```

**Windows, from the Visual Studio Developer Command Prompt:**

```bat
cl /LD native_math.c /Fe:native_math.dll
```

After this step, the working directory contains the library file for your operating system. The library must be compiled for the same architecture the JVM is running on, such as x64 for an x64 JVM.

## 3. Finding the Symbol and Creating a Downcall Handle in Java

The following code loads the library from a path passed to the program, looks up the `add_ints` symbol, creates a function descriptor, and calls the native function.

```java
// Main.java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

public class Main {
    public static void main(String[] args) throws Throwable {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Pass the path to the native library as the first argument");
        }

        // Obtain the linker for the current OS and CPU ABI.
        Linker linker = Linker.nativeLinker();

        // Obtain the canonical layout of C int for the current platform ABI.
        MemoryLayout cInt = linker.canonicalLayouts().get("int");
        if (cInt == null) {
            throw new IllegalStateException("Native linker does not provide C int layout");
        }

        // Arena manages the lifetime of the library and symbols obtained from it.
        try (Arena arena = Arena.ofConfined()) {
            Path libraryPath = Path.of(args[0]).toAbsolutePath();
            SymbolLookup library = SymbolLookup.libraryLookup(libraryPath, arena);

            // Look up the address of the C function named add_ints.
            MemorySegment addAddress = library.find("add_ints")
                    .orElseThrow(() -> new IllegalStateException(
                            "Symbol add_ints not found in library"));

            // C function: int add_ints(int left, int right)
            FunctionDescriptor descriptor = FunctionDescriptor.of(
                    cInt,   // Return type: int
                    cInt,   // First parameter: int
                    cInt    // Second parameter: int
            );

            // Create a MethodHandle bound to the specific native function address.
            MethodHandle addInts = linker.downcallHandle(addAddress, descriptor);

            System.out.println("MethodHandle type: " + addInts.type());

            // Corresponding Java signature is (int, int) -> int.
            int result = (int) addInts.invokeExact(20, 22);
            System.out.println("20 + 22 = " + result);
        }
    }
}
```

Expected output:

```text
MethodHandle type: (int,int)int
20 + 22 = 42
```

### 3.1. Obtaining the Native Linker

```java
Linker linker = Linker.nativeLinker();
```

`Linker.nativeLinker()` returns the linker matching the ABI of the operating system and processor on which the current JVM is running. The ABI (Application Binary Interface) defines argument passing, return value handling, data alignment, and calling conventions.

You cannot use a linker to arbitrarily call a library compiled for a different architecture. The native library must be compatible with the JVM's platform.

### 3.2. Finding the Native Function Symbol

```java
SymbolLookup library = SymbolLookup.libraryLookup(libraryPath, arena);
MemorySegment addAddress = library.find("add_ints").orElseThrow();
```

`SymbolLookup.libraryLookup(Path, Arena)` loads the library from the path and creates a symbol lookup for that library. The `find` method returns an `Optional<MemorySegment>`; the found segment represents the symbol's address.

If the symbol name is not found, `find` returns `Optional.empty()`. Common causes are mismatched function names, the library not exporting the function, or C++ code altering the symbol name due to name mangling. When exporting C functions from C++, declare the function with `extern "C"` to preserve the symbol name with C linkage.

For common system libraries already loaded with the JVM, `linker.defaultLookup()` provides a default symbol lookup. For libraries distributed by the application itself, `libraryLookup` by path explicitly specifies the library to load.

### 3.3. Describing the Signature with FunctionDescriptor

```java
FunctionDescriptor descriptor = FunctionDescriptor.of(
        cInt,
        cInt,
        cInt
);
```

`FunctionDescriptor` describes the signature of a native function in the order:

```text
FunctionDescriptor.of(returnLayout, argumentLayout1, argumentLayout2, ...)
```

For `int add_ints(int left, int right)`, the descriptor has one return layout and two parameter layouts. If the C function returns `void`, use `FunctionDescriptor.ofVoid(...)`:

```java
FunctionDescriptor resetDescriptor = FunctionDescriptor.ofVoid(cInt);
```

Do not guess C types solely from variable names or Java types. The same C type can map differently depending on the ABI. For example, C `long` is 64-bit on Linux/x64 but typically 32-bit on Windows/x64; `size_t` also depends on the data model. `linker.canonicalLayouts()` provides canonical layouts for C types supported by the linker, such as `int`, `long`, `size_t`, `float`, `double`, and `void*`.

Some common mappings:

| C Type | Common FFM Layout | Java Carrier Type |
| --- | --- | --- |
| `int` | `ValueLayout.JAVA_INT` | `int` |
| `short` | `ValueLayout.JAVA_SHORT` | `short` |
| `float` | `ValueLayout.JAVA_FLOAT` | `float` |
| `double` | `ValueLayout.JAVA_DOUBLE` | `double` |
| `char*`, `void*` | `ValueLayout.ADDRESS` | `MemorySegment` |
| `size_t`, `long` | Layout retrieved from `canonicalLayouts()` | ABI-dependent |

For C structs (`struct`), you must describe them using `MemoryLayout.structLayout(...)` and calculate padding, alignment, and field order accurately. Never replace a native struct with an arbitrary list of Java fields and assume the memory layout is identical.

### 3.4. Creating a Downcall Handle

```java
MethodHandle addInts = linker.downcallHandle(addAddress, descriptor);
```

This call combines the function address and descriptor to create a `MethodHandle`. The handle's type is inferred from the descriptor. In the example above, the handle type is:

```text
(int, int) -> int
```

There are two common overloads:

| Creation method | Handle signature | Usage |
| --- | --- | --- |
| `downcallHandle(address, descriptor)` | Includes only the native function's parameters | The function address is bound directly into the handle |
| `downcallHandle(descriptor)` | Adds `MemorySegment` as the first parameter | Pass the function address each time the handle is invoked |

Example with the second overload:

```java
MethodHandle genericAdd = linker.downcallHandle(descriptor);
int result = (int) genericAdd.invokeExact(addAddress, 20, 22);
```

This handle can be used with different symbols as long as they share the same ABI signature. In application code, the overload with a bound address is usually easier to read when calling a specific function.

### 3.5. Invoking a MethodHandle with invokeExact

```java
int result = (int) addInts.invokeExact(20, 22);
```

`invokeExact` invokes the handle with an exact signature. The argument types and result type at the call site must match the handle's `MethodType`. If the handle expects `int`, pass an `int` value; do not substitute `long`, `Integer`, or another type.

With `MethodHandle`, the invocation expression is statically type-checked at the call site. The `(int)` cast in the example helps the compiler determine the return type of the `invokeExact` call. This method is declared to throw `Throwable`, so the example allows `main` to declare `throws Throwable`; real applications can catch and translate errors according to application rules.

## 4. Compiling and Running the Java Program

After building the native library for your operating system, compile the Java class:

```bash
javac Main.java
```

When running code that uses FFM, enable native access for the module containing code that calls restricted methods. For programs running on the classpath:

**Linux:**

```bash
java --enable-native-access=ALL-UNNAMED -cp . Main ./libnative_math.so
```

**macOS:**

```bash
java --enable-native-access=ALL-UNNAMED -cp . Main ./libnative_math.dylib
```

**Windows:**

```bat
java --enable-native-access=ALL-UNNAMED -cp . Main .\native_math.dll
```

`ALL-UNNAMED` applies to code running on the classpath. If the application uses named modules, enable access for the specific module, for example:

```bash
java --enable-native-access=com.example.nativeapp -m com.example.nativeapp/com.example.Main ./libnative_math.so
```

The `--enable-native-access` option is different from `--enable-preview`: FFM has been final since Java 22, whereas native access is a permission required to call certain restricted APIs because they can execute native code or create unsafe links.

## 5. Managing the Lifetime of Libraries and Native Addresses

In the example, both `SymbolLookup` and the symbol segment are created inside an `Arena`:

```java
try (Arena arena = Arena.ofConfined()) {
    SymbolLookup library = SymbolLookup.libraryLookup(libraryPath, arena);
    MemorySegment address = library.find("add_ints").orElseThrow();
    // Create the handle and call the function here.
}
```

The lifetime of a library loaded via `libraryLookup` is tied to the passed-in arena. When the arena is closed, the library is released from that lookup and associated symbol segments become invalid. Therefore:

- Create and use downcall handles while the arena remains open.
- Do not store handles or addresses to invoke after the arena has closed.
- Do not close the arena while a native call is still executing.
- `Arena.ofConfined()` is suitable when the arena and its resources are used on a single thread. If multiple threads need concurrent access, choose a shared-scope arena and design appropriate synchronization.

Closing an arena manages Java-side resources, but does not automatically free memory regions that a C function allocated with `malloc`. If a native function returns a pointer to C-managed memory, the application must follow the library's memory ownership contract, determining who frees it and when access is allowed. Do not use `MemorySegment.reinterpret` to guess a pointer's size.

## 6. Native Access Requirements on Modern JDKs

`Linker.downcallHandle(...)` and `SymbolLookup.libraryLookup(...)` are restricted methods. These methods can create invalid links to native functions; if the descriptor does not match the real signature, the consequence may be a JVM crash or memory corruption.

Since Java 22, the runtime warns when code calls restricted methods without native access enabled. JEP 472 adjusts the warning mechanism in Java 24 so that JNI and FFM have a more consistent policy. On modern JDKs, enable native access intentionally:

```bash
java --enable-native-access=ALL-UNNAMED -cp . Main ./libnative_math.so
```

For modular applications, prefer granting permission only to modules that genuinely need to call native code. Current JDKs still warn by default when applications invoke restricted native operations without enabling permission; future JDK releases are expected to tighten this and deny those operations by default. Therefore, configuring native access during development prepares the application for this change.

## 7. Common Errors When Calling Native Code

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `find` does not locate symbol | Wrong function name, symbol not exported, or C++ name mangling | Check export name; with C++ use `extern "C"` when C linkage is needed |
| Unable to load library | Wrong path, wrong library format, missing native dependency, or wrong architecture | Check absolute path, dependencies, and architecture of JVM/library |
| Warning or `IllegalCallerException` related to native access | Module not granted native access permission | Use `--enable-native-access=ALL-UNNAMED` for classpath or specify exact module name |
| `WrongMethodTypeException` | Argument or return type at `invokeExact` does not match MethodHandle | Inspect `handle.type()` and pass exact primitive/reference types |
| JVM crash or corrupted data | Wrong function descriptor, ABI mismatch, invalid pointer, or memory lifecycle violation | Verify C signature and ABI, use canonical layouts, check pointer ownership and scope |
| Access error after arena closes | Using a symbol or resource tied to an expired arena | Keep arena open for the entire duration of native calls |

## 8. Safety Principles When Creating Downcall Handles

Downcall handles do not automatically discover the full true signature of a C function. Developers must supply an accurate descriptor. Before calling a native function, verify:

1. Does the symbol name match the exported function?
2. Do the return type, parameter count, and parameter order match the native declaration?
3. Do the layouts match the platform's ABI, alignment, and padding?
4. Do all passed-in pointers have valid addresses, sizes, access permissions, and lifetimes?
5. Is the library from a trusted source and compiled for the right platform?

Only load native libraries from trusted sources. Native functions run in the same process as the JVM; memory access errors or invalid behavior in the library can terminate the entire Java process.

## 9. Summary

To call a native function via FFM, obtain a `Linker`, find the function address with `SymbolLookup`, describe the ABI with `FunctionDescriptor`, create a `MethodHandle` with `downcallHandle`, and invoke it with `invokeExact`. Keep libraries and symbols within the lifetime of an `Arena`, map C types according to the actual ABI, and enable native access for modules that require it.

FFM is a standard API since Java 22 in `java.lang.foreign`. When writing code today, use this final API and avoid old examples based on pre-Java 22 incubator releases or the `jdk.incubator.foreign` package.

## 10. References

- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [Package java.lang.foreign — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/package-summary.html)
- [Linker — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.html)
- [SymbolLookup — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/SymbolLookup.html)
- [FunctionDescriptor — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html)
- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472)
- [Restricted Methods — Java SE 27](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
- [Significant Changes in JDK 24 — Oracle](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)

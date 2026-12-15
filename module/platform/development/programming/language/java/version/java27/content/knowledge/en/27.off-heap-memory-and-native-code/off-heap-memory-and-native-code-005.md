# Linker, SymbolLookup, and Calling Native Functions

When a Java application needs to call a C library for image processing, hardware communication, specialized SDKs, or OS function integration, the **Foreign Function & Memory API (FFM API)** can be used. In Java 27, the official API in package `java.lang.foreign` enables Java to **locate the address of a native function**, **describe the C signature**, **create a `MethodHandle`**, and invoke that function with data residing in an appropriate memory region.

Three central components:

- **`SymbolLookup`:** locates a symbol (a function name or global variable) in a library and returns its address as a `MemorySegment`.
- **`FunctionDescriptor`:** describes how native arguments and return values are represented in memory according to the platform's ABI.
- **`Linker`:** turns a native address and signature into a `MethodHandle` for Java to call native code (downcall), or creates a callback stub for native code to call back into Java (upcall).

This lesson belongs to the **Off-Heap Memory and Native Code** chapter, module **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. The FFM API has been official since **JDK 22 (JEP 454)** and continues to be supported in Java 27. The examples do not require preview; however, FFM operations capable of executing native code must be **granted native access permission** under the current mechanism. Content avoids relying on legacy incubator/preview APIs or unchecked memory address manipulation.

## 1. When Is Calling Native Code Actually Necessary?

Before using FFM, check whether Java already provides a suitable API:

| Need | Prefer Existing Java API When Available | When to Consider FFM? |
|---|---|---|
| String processing or length calculation | `String.length()`, `codePointCount`, UTF-8 API | A C library mandates a `char*` API |
| Files, directories, networking | `java.nio.file`, `java.net` | Platform functionality not present in Java is needed |
| Hashing, digital signatures, encryption | JCA/JCE | Must integrate a vetted specialized cryptographic library |
| Vendor-supplied C/C++ library | No suitable Java wrapper exists | The native SDK is the official interface |
| Specialized computation over a C ABI | Existing Java APIs or Java libraries | Clear, measured benefit from the native library |

FFM eliminates having to write a JNI C bridge layer for **some** scenarios, yet **does not make native code as safe as pure Java code**. C functions can read/write invalid addresses, use expired pointers, or crash the JVM if descriptors, memory ownership, or API contracts are misdeclared.

## 2. Call Flow from Java to a C Function

Consider the C declaration:

```c
size_t strlen(const char *s);
```

The `strlen` function reads consecutive bytes up to the first NUL byte (`0x00`) and returns the number of bytes preceding NUL. Java cannot invoke this function directly with a `String` variable the way it invokes a Java method.

Workflow:

```mermaid
flowchart LR
    A["Java Program"] --> B["Linker.nativeLinker()"]
    B --> C["SymbolLookup.find('strlen')"]
    C --> D["MemorySegment: function address"]
    A --> E["FunctionDescriptor: size_t (char*)"]
    D --> F["Linker.downcallHandle(...)"]
    E --> F
    A --> G["Arena: native region holding C string"]
    F --> H["MethodHandle.invokeExact(...)"]
    G --> H
    H --> I["C function runs per platform ABI"]
    I --> J["Result returned to Java"]
```

This flow is called a **downcall** (Java calling native). In the reverse direction, native calling Java via a function pointer created by `Linker.upcallStub(...)` is called an **upcall**.

Do not equate **finding a symbol name** with **guaranteeing the signature is right**: a bare symbol address does not carry enough metadata for `Linker` to verify the C function's parameter count, return type, and calling convention.

## 3. `Linker.nativeLinker()` and the ABI Concept

`Linker.nativeLinker()` returns a linker for the **current OS and CPU architecture**:

```java
import java.lang.foreign.Linker;

Linker linker = Linker.nativeLinker();
System.out.println(linker.canonicalLayouts().keySet());
```

The **ABI (Application Binary Interface)** defines rules such as:

- How arguments are passed via registers and the stack.
- How return values are passed, plus alignment and layout of values/structs in memory.
- Sizes and mappings of C types such as `int`, `long`, `size_t`, and `void*`.
- Calling conventions and how variadic-argument functions are represented.

Critical examples:

| C Type | Always Matches One Java Type? | Notes |
|---|---|---|
| `int` | Typically maps to `ValueLayout.JAVA_INT` on common ABIs | Verify target ABI contract |
| `size_t` | **No** | Usually 64-bit on 64-bit platforms, 32-bit on 32-bit platforms |
| `long` | **No** | Can be 32-bit on 64-bit Windows, 64-bit on 64-bit Linux |
| `double` | Usually uses `ValueLayout.JAVA_DOUBLE` | Still requires matching ABI/calling convention |
| `void*` / `char*` | `ValueLayout.ADDRESS` | Corresponding Java carrier is `MemorySegment` |

`linker.canonicalLayouts()` provides canonical layouts for C types supported by the linker. **The set of names and mappings can differ by platform**; do not assume every linker exposes the same list of names or force every C type to `JAVA_LONG`.

A production application must bind against the **actual headers/ABI of the target library**, not infer types from symbol names or assumptions from a developer workstation.

## 4. Native Access Permissions in Java 27

Creating a `Linker` or calling `SymbolLookup.find(...)` to look up symbols is not always a restricted operation. However, operations that can lead the JVM into untrusted native code — notably:

- `Linker.downcallHandle(...)`.
- `Linker.upcallStub(...)`.
- `SymbolLookup.libraryLookup(...)`.
- Certain dangerous memory operations such as `MemorySegment.reinterpret(...)`.

These methods are marked **restricted**. When running native code from the **class path / unnamed module**, grant permission explicitly:

```bash
java --enable-native-access=ALL-UNNAMED NativeStrlenDemo.java
```

If code invoking restricted methods resides in a **named module** `com.example.nativebridge`:

```bash
java --enable-native-access=com.example.nativebridge \
     --module-path mods \
     --module com.example.nativebridge/com.example.nativebridge.Main
```

The multi-line command above illustrates Unix shell syntax; in PowerShell, write it on **one line** to avoid line-continuation differences.

**Important point for JDK 27:** per Oracle documentation, when permission is not enabled, the default `--illegal-native-access=warn` mode **still permits the call to proceed while emitting a warning**. You can use `--illegal-native-access=deny` to reject it with `IllegalCallerException`; Oracle plans to make deny the default in a future release. Therefore, **always grant permission explicitly for FFM code that invokes native functions**, without relying on warnings currently allowing execution.

`--enable-native-access=ALL-UNNAMED` grants permission to **all code in unnamed modules**. When deploying an application with its own modules, grant narrow permission to the exact module performing downcalls. This is a **native execution permission policy**, not a mechanism to prevent a native library from crashing or to verify whether a library is malicious.

## 5. `SymbolLookup`: Where to Find Symbols?

`SymbolLookup` is a functional interface whose primary method is `find(String)`:

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.util.Optional;

Linker linker = Linker.nativeLinker();
SymbolLookup lookup = linker.defaultLookup();

Optional<MemorySegment> address = lookup.find("strlen");
System.out.println(address.isPresent());
```

`find` returns an `Optional<MemorySegment>`. If you know a symbol must exist and want to fail fast with a clear message, use `findOrThrow("strlen")`, without turning that into a promise that the symbol exists on every operating system.

A **function symbol address** is represented as a **native `MemorySegment` of size 0**. It is an **address to pass to the linker**, not an arbitrarily sized data region on which to call `getString()` or read bytes directly.

### 5.1. Three Main Symbol Sources

| API | Where Does It Search? | Lifecycle / Characteristics |
|---|---|---|
| `linker.defaultLookup()` | Common libraries provided by the linker, typically including the C runtime | OS/CPU-dependent; does not guarantee every symbol |
| `SymbolLookup.libraryLookup(nameOrPath, arena)` | Native library loaded by name or path | Library and symbols are bound to the **arena's scope**; restricted |
| `SymbolLookup.loaderLookup()` | Libraries loaded via JNI `System.load`/`loadLibrary` for the caller's class loader | Does not automatically see libraries loaded solely via `libraryLookup` |

Example **specific to many Linux systems using glibc** (not a portable library name):

```java
import java.lang.foreign.Arena;
import java.lang.foreign.SymbolLookup;

try (Arena libraryArena = Arena.ofConfined()) {
    SymbolLookup libc = SymbolLookup.libraryLookup(
            "libc.so.6", libraryArena);
    var strlenAddress = libc.findOrThrow("strlen");
    // Only use strlenAddress and handles tied to this
    // library while libraryArena remains alive.
}
```

On macOS or Windows, the names, paths, and loading mechanisms for the C runtime **differ**. Do not hardcode `libc.so.6` in a library claiming cross-platform support. Loading a DLL/shared library can also execute native initialization code; only load libraries from trusted locations and publishers, and control search paths to prevent **DLL/shared-library hijacking**.

### 5.2. Chaining Lookups by Priority

`SymbolLookup.or(other)` searches the left lookup first, then falls back to the other lookup:

```java
SymbolLookup primary = linker.defaultLookup();
SymbolLookup fallback = SymbolLookup.loaderLookup();
SymbolLookup combined = primary.or(fallback);

var function = combined.find("some_function");
```

If both sources contain a symbol with the same name, **the first source takes precedence**. Maintain a clear policy: chaining lookups indiscriminately can accidentally pick up a function from a different library, especially when multiple native library versions coexist.

## 6. `FunctionDescriptor`: Translating a C Signature into Layouts

C declaration:

```c
size_t strlen(const char *s);
```

On **Linux/x64 or a matching 64-bit ABI** where `size_t` is 64 bits, it can be described as:

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.ValueLayout;

FunctionDescriptor strlenDescriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_LONG,  // 64-bit size_t return on this ABI.
        ValueLayout.ADDRESS     // const char *s.
);
```

The **first** parameter of `FunctionDescriptor.of(returnLayout, args...)` is the **return** layout. Subsequent parameters describe the native function's arguments in order. If the function returns `void`, use `FunctionDescriptor.ofVoid(...)`.

Another C function example:

```c
void consume_data(const void *data, int count);
```

Illustrative descriptor:

```java
FunctionDescriptor desc = FunctionDescriptor.ofVoid(
        ValueLayout.ADDRESS, ValueLayout.JAVA_INT
);
```

This is **only a descriptor**; it neither holds a function address nor invokes any library on its own. `Linker` must be used to bind the descriptor to an **actual address**.

**Highest warning:** a wrong descriptor is not like a typical Java method type mismatch. It can cause native code to read the wrong registers/stack, access invalid memory, corrupt data, or crash the JVM. Before invoking:

1. Read the official C header matching the exact version of the loaded library.
2. Determine the ABI, type sizes, alignment, and calling convention.
3. Check pointers, constness, buffer contracts, lengths, and memory ownership.
4. Verify error-reporting rules and result lifetimes.

## 7. `Linker.downcallHandle(...)` and `MethodHandle`

Once you have the symbol address and descriptor:

```java
import java.lang.foreign.*;
import java.lang.invoke.MethodHandle;

Linker linker = Linker.nativeLinker();
MemorySegment strlenAddress =
        linker.defaultLookup().findOrThrow("strlen");

MethodHandle strlen = linker.downcallHandle(
        strlenAddress,
        FunctionDescriptor.of(ValueLayout.JAVA_LONG,
                              ValueLayout.ADDRESS));
```

Creating a `downcallHandle` is a **restricted operation**, not a verification that the C code is safe. Once linked successfully, the method handle is **bound to the function address** and has a Java signature matching the declared layouts.

For `size_t strlen(char*)` on the example ABI:

```text
C:     size_t strlen(const char *);
Java:  (MemorySegment)long
```

Calling with `invokeExact`:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment cString = arena.allocateFrom("Hello");
    long count = (long) strlen.invokeExact(cString);
    System.out.println(count); // 5
}
```

`MethodHandle.invokeExact` checks the **exact** argument and return types at the call site: here you must pass `MemorySegment` and receive `long`. A type mismatch can cause `WrongMethodTypeException` or method-handle signature errors. Getting the types right on the Java side **does not** prove the C-side ABI descriptor is right.

`invokeExact` declares `throws Throwable`, so the enclosing method must handle or declare it appropriately. Do not swallow every `Throwable` as if it were an ordinary business error; some failures signal severe integration mistakes.

## 8. Complete Example: Calling `strlen` on JDK 27

Create `NativeStrlenDemo.java` (a standalone single file):

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.charset.StandardCharsets;

public class NativeStrlenDemo {

    // Demo assumes C size_t is 64 bits wide.
    // Must verify ABI and symbol availability on the target platform.
    static MethodHandle createStrlenHandle() {
        Linker linker = Linker.nativeLinker();
        SymbolLookup symbols = linker.defaultLookup();
        MemorySegment address = symbols.findOrThrow("strlen");

        FunctionDescriptor signature = FunctionDescriptor.of(
                ValueLayout.JAVA_LONG,
                ValueLayout.ADDRESS
        );
        return linker.downcallHandle(address, signature);
    }

    static long nativeByteLength(MethodHandle strlen, String input)
            throws Throwable {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment cString = arena.allocateFrom(input);
            return (long) strlen.invokeExact(cString);
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle strlen = createStrlenHandle();

        String ascii = "Hello";
        String unicode = "Café";

        System.out.println("C strlen(Hello): "
                + nativeByteLength(strlen, ascii));
        System.out.println("C strlen(Café): "
                + nativeByteLength(strlen, unicode));
        System.out.println("Java String.length(Café): "
                + unicode.length());
        System.out.println("UTF-8 bytes(Café): "
                + unicode.getBytes(StandardCharsets.UTF_8).length);
    }
}
```

Run on a **64-bit** system whose C runtime exposes `strlen` via `defaultLookup()` and where `size_t` has a 64-bit layout (such as common Linux/x64):

```bash
java --version
java --enable-native-access=ALL-UNNAMED NativeStrlenDemo.java
```

Expected output:

```text
C strlen(Hello): 5
C strlen(Café): 5
Java String.length(Café): 4
UTF-8 bytes(Café): 5
```

The output shows that `strlen` counts **bytes before NUL**, whereas `String.length()` counts **UTF-16 code units**. For `Café`, the character `é` takes 2 bytes in UTF-8, so C returns 5 while Java `String.length()` returns 4.

**Example scope:** does not claim to run unchanged on 32-bit ABIs or systems that do not export `strlen` via default lookup. If `size_t` is 32 bits, the return descriptor must match that type's size and carrier; consult `linker.canonicalLayouts()` and ABI documentation before modifying. If the symbol is missing, `findOrThrow` reports not found; never attempt to invoke a `NULL` address.

`--enable-preview` is not needed for the official FFM API. If the application runs inside a **named module**, replace `ALL-UNNAMED` with the exact permitted module name.

## 9. C String Data and Encoding Pitfalls

`arena.allocateFrom(String)` allocates native memory, encodes the Java `String` into **UTF-8**, and appends a **NUL terminator** per the API contract.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment text = arena.allocateFrom("Hi");
    System.out.println(text.byteSize());  // 3: 'H', 'i', 0.
}
```

Several caveats:

- A C string ends at the **first NUL byte**. If a Java string contains `'\0'` in the middle, `strlen` stops there rather than counting the entire Java string.
- Not every C library expects UTF-8. A function might require ASCII, UTF-16 on Windows, or a proprietary encoding. Follow the native API specification; never guess.
- Do not pass a Java `String` directly for `ADDRESS`; allocate/copy into native memory when a function expects a C pointer.
- Do not use `strlen` to measure the size of a **binary buffer** that may contain `0x00`; use an **address + length** passing convention.
- If a C function retains the pointer after returning, do not close the arena holding the data while the library is still using it.

`MemorySegment` also provides `getString(offset)` to read a C string from valid memory, but **do not call `getString` on a 0-byte function symbol segment** or a pointer whose region size and lifetime have not been verified. When receiving a pointer from C, understand ownership and data bounds before dereferencing.

## 10. Memory Lifetime: `Arena` and Native Pointers

`Arena` controls the **lifetime** and **thread-access permissions** of native memory segments it allocates:

| Arena | Manually Closeable? | Multi-Thread Access? | Suitable Scenario |
|---|---|---|---|
| `Arena.ofConfined()` | Yes, by owner thread | No | Short-lived buffer for a single task |
| `Arena.ofShared()` | Yes, coordinated across threads | Yes | Shared native memory with managed synchronization |
| `Arena.ofAuto()` | No; GC decides release | Yes | When deterministic cleanup timing is unnecessary |
| `Arena.global()` | No; memory persists long-term | Yes | Regions intentionally living for the entire process |

With `Arena.ofConfined()`:

```java
MemorySegment expired;
try (Arena arena = Arena.ofConfined()) {
    expired = arena.allocate(16);
    expired.set(ValueLayout.JAVA_INT, 0, 42);
    System.out.println(expired.get(ValueLayout.JAVA_INT, 0)); // 42.
}

// Here the arena is closed; accessing the expired region throws
// IllegalStateException in checked MemorySegment operations:
// expired.get(ValueLayout.JAVA_INT, 0);
```

The Java API checks lifetime/bounds when **Java accesses the segment under the MemorySegment contract**. However, if a native function receives a pointer and continues using it after the arena closes, the JVM cannot track every access made by C code. That is a native **use-after-free** bug and can lead to crashes or memory corruption.

When `SymbolLookup.libraryLookup(name, arena)` loads a library bound to an arena, symbols and downcall handles using code from that library must also respect **the library's lifetime**. Do not cache a handle beyond the lifetime of the arena keeping the library loaded.

### 10.1. A Shared Arena Does Not Create Thread Safety Automatically

`Arena.ofShared()` permits multiple threads to access a segment, yet **does not** make read-modify-write operations at the same address atomic, nor does it make a native library thread-safe. If two threads concurrently call a C library with global mutable state, adhere to the library's own thread-safety documentation.

When native code and Java mutate the same memory region, use a synchronization model matching the protocol and platform; do not assume Java `volatile` alone enforces all JMM guarantees on C-managed memory.

## 11. Passing Pointers: `MemorySegment` Is Not Unbounded Memory

In FFM:

- A `ValueLayout.ADDRESS` parameter is typically represented by `MemorySegment`.
- A native address returned by a lookup carries only **symbol address** information, without granting permission to read data there.
- A C pointer returned by a native function can be modeled as a **0-byte segment**, because Java does not automatically know the byte size or lifetime of the pointed-to region.
- `MemorySegment.NULL` represents a null pointer; check for it per the function contract.

**Unsafe** pattern to avoid:

```java
// Never treat a returned pointer as a 1 GiB buffer:
// MemorySegment pointer = (MemorySegment) someHandle.invokeExact(...);
// MemorySegment unsafe = pointer.reinterpret(1_000_000_000L);
// unsafe.get(ValueLayout.JAVA_BYTE, 0);
```

`reinterpret(...)` is **restricted** because it lets the caller declare new bounds/lifetime on a segment without the JVM having proof that the native region actually has that size.

For native APIs returning pointers, establish clearly:

1. Who allocated the memory and who must call the free function?
2. How many bytes long is the buffer; is it NUL-terminated or accompanied by a separate length field?
3. Until when does the pointer remain alive?
4. Is mutating the data allowed?
5. Can another thread or callback modify the buffer while it is being read?

Only use `reinterpret` when backed by a reliable native contract with proper ownership/cleanup handling. If Java can allocate via `Arena` and pass the pointer to C for **synchronous processing within a single call**, that approach is usually far easier to manage.

## 12. Address-Bound Downcalls vs. Unbound Downcalls

`Linker` provides two basic forms:

```java
// 1. Handle bound to a specific function address:
MethodHandle fixed = linker.downcallHandle(
        address,
        FunctionDescriptor.of(ValueLayout.JAVA_LONG, ValueLayout.ADDRESS));

// 2. Unbound handle taking the address as its first argument when invoked:
MethodHandle unbound = linker.downcallHandle(
        FunctionDescriptor.of(ValueLayout.JAVA_LONG, ValueLayout.ADDRESS));
```

Using the 64-bit `strlen` ABI example:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment str = arena.allocateFrom("Hello");
    long count1 = (long) fixed.invokeExact(str);
    long count2 = (long) unbound.invokeExact(address, str);
    System.out.println(count1 == count2); // true.
}
```

Both `downcallHandle` overloads are **restricted methods**. With an unbound handle, **the caller is responsible** for ensuring the function address is valid and live at invocation time; passing an arbitrary pointer risks crashing the JVM.

In typical applications, if a library exposes a fixed set of functions, creating and reusing address-bound `MethodHandle` instances scoped to the library's lifecycle is easier to control.

## 13. Specific Native Libraries: `libraryLookup` and Lifetime

In production systems, a symbol may not exist in `defaultLookup()` and instead live in a vendor's **dedicated shared library**. In that case:

```java
import java.lang.foreign.*;
import java.lang.invoke.MethodHandle;

// Example specific to Linux with glibc.
try (Arena libraryArena = Arena.ofConfined()) {
    SymbolLookup libc =
            SymbolLookup.libraryLookup("libc.so.6", libraryArena);

    Linker linker = Linker.nativeLinker();
    MethodHandle strlen = linker.downcallHandle(
            libc.findOrThrow("strlen"),
            FunctionDescriptor.of(ValueLayout.JAVA_LONG,
                                  ValueLayout.ADDRESS));

    // Input allocation arena is nested inside the library's lifetime.
    try (Arena inputArena = Arena.ofConfined()) {
        MemorySegment cString = inputArena.allocateFrom("Hello");
        long count = (long) strlen.invokeExact(cString);
        System.out.println(count);
    }
} // Do not use handles pointing into this library after libraryArena closes.
```

In this snippet, the code sits inside a method declaring `throws Throwable` because `invokeExact` can throw `Throwable`.

To avoid lifetime bugs, design a **native adapter module** that holds ownership:

```mermaid
flowchart TD
    A["NativeAdapter opens library arena"] --> B["libraryLookup + create downcall handles"]
    B --> C["Each request opens its own input arena"]
    C --> D["Synchronous downcall"]
    D --> E["Close input arena after native returns"]
    E --> F["Subsequent requests while adapter lives"]
    F --> G["Stop native calls, wait for tasks to finish"]
    G --> H["Close library arena"]
```

If the library stores callbacks/function pointers for later invocation, or spawns background native threads, closing the library arena requires additional steps to **unregister callbacks / stop workers**. Do not treat `close()` as an automatic cleanup mechanism for every native object managed by the library.

## 14. Calling Back from C into Java: `upcallStub`

Beyond downcalls, `Linker.upcallStub(target, descriptor, arena)` creates a native function pointer targeting Java code represented by a `MethodHandle`—for instance, a C library requiring a comparator callback for sorting.

General sequence:

1. Write a Java method matching the C callback signature.
2. Obtain a `MethodHandle` via `MethodHandles.lookup().findStatic(...)` or equivalent.
3. Build a `FunctionDescriptor` matching the callback ABI.
4. Call `linker.upcallStub(...)` to receive a `MemorySegment` representing the function pointer.
5. Pass that pointer to a downcall or callback-registration function.
6. Ensure the **arena holding the upcall stub stays alive** until native code can no longer invoke the callback.

`upcallStub` is also a **restricted operation**. Callbacks invoked from native code carry risks around exceptions, threads, reentrancy, and lifetimes; never let an arbitrary Java exception propagate across the native boundary without an explicit handling policy. When callbacks are needed, consult official documentation and an appropriate binding generator for your SDK.

## 15. Complex ABI Cases: `struct`, Variadic Functions, and Native Errors

### 15.1. C Structs and Alignment

A C struct containing `int` and `long` is not always described simply by summing the sizes of the two types. The ABI may insert **padding** for alignment.

```c
struct Sample {
    int id;
    double value;
};
```

In FFM, `MemoryLayout.structLayout(...)` and `MemoryLayout.paddingLayout(...)` describe layouts when required, but must be verified against the native library's compiler/ABI. Do not assume layouts are identical across Linux/x64, Windows/x64, and ARM merely because the C declaration looks similar.

### 15.2. Variadic Functions

Functions like `printf(const char *fmt, ...)` require a descriptor for a **specialized call shape** and `Linker.Option.firstVariadicArg(index)` indicating the first variadic argument. Merely listing layouts in a descriptor without declaring the variadic boundary can violate the ABI.

For production integrations, prefer native APIs with **fixed, explicit signatures** rather than forcing Java to invoke variadic functions with complex ABI rules directly.

### 15.3. Native Errors Do Not Automatically Become Java Exceptions

A C function can return an error code, return `NULL`, or set `errno`. A native call completing normally at the `MethodHandle` level **does not** mean the C operation succeeded.

FFM provides `Linker.Option.captureCallState("errno")` alongside an appropriate captured-state layout to read `errno` for monitored native calls. Check each function's specific contract — many functions **do not** use `errno` or only set it in specific failure cases.

When using `captureCallState(...)`, the downcall handle's Java signature gains an extra memory-segment argument to store the captured state per the API documentation. Never read `errno` from a different thread or subsequent call assuming it still holds the error of the earlier operation.

## 16. Security, Permissions, and Limits of FFM

FFM enables powerful operations outside the heap, so establish a clear **trust boundary**:

| Risk | Manifestation | Mitigation |
|---|---|---|
| **ABI/signature mismatch** | Misread stack/registers, JVM crash | Verify against C headers, ABI, library version |
| **Loading wrong native library** | Malicious code executes at library load | Trusted sources/paths, artifact verification, supply-chain checks |
| **Native buffer overflow** | Native writes beyond allocated bounds | Enforce pointer + length contracts; fuzz/native tests |
| **Use-after-free** | Native retains pointer after arena closes | Design lifetime, ownership, and unregister flows |
| **Arbitrary reinterpret** | Java trusts non-existent bounds | Use only when size/lifetime are guaranteed |
| **Off-heap data race** | Concurrent unsynchronized native reads/writes | Synchronize per both Java and native contracts |
| **Sensitive data exposure** | Secrets lingering in native buffers | Appropriate clearing/zeroing policies, access control |
| **Overly broad permissions** | Entire classpath allowed to call restricted native APIs | Use named modules and grant narrower native access |
| **Off-heap allocation failure** | Native memory exhausted while heap is free | Quotas, size limits, metrics, error handling |

**MemorySegment checks bounds/lifetimes for Java operations**, yet cannot enforce those checks on **arbitrary pointer operations performed inside C**. Native code can still corrupt the JVM process.

Never load an untrusted native library just to "parse data" via FFM. If you must run risky third-party native code, consider isolating it in a separate **process** with appropriate OS permissions/sandboxing.

## 17. Performance and Integration Design

FFM avoids some JNI glue layers, yet there is **no guarantee every downcall is faster than pure Java**. Costs can include:

- Initial lookup/linkage and creating `MethodHandle` instances.
- Marshalling/unmarshalling between Java values and C layouts.
- Allocating/copying data from `String` or `byte[]` into native memory.
- Crossing the Java-to-C boundary on each call.
- Synchronization, lifetime management, and callbacks if required by the library.

Deliberate optimization guidelines:

1. Create the `Linker`, lookups, and `MethodHandle` instances once **for the library's lifecycle**, reusing them where valid.
2. Allocate buffers in appropriately scoped arenas; do not put `Arena.global()` into every call, which causes unbounded memory retention.
3. For large data, avoid redundant cross-boundary copies; look for native APIs that process chunks or batches.
4. Do not optimize with `Linker.Option.critical(...)` without thoroughly understanding execution-time and callback constraints — long or blocking native calls can impact the JVM.
5. Run rigorous benchmarks and monitor **native memory, crashes, throughput, GC, and end-to-end latency**.

FFM is appropriate when a native library delivers genuine value or ABI integration is required. To compute the length of an ordinary Java `String`, never call C `strlen`; the example in Section 8 exists purely to illustrate FFM architecture.

## 18. Common Mistakes

| Mistake | Possible Outcome | Fix |
|---|---|---|
| Using legacy preview/incubator FFM APIs instead of current `java.lang.foreign` | API no longer matches Java 27 | Use official FFM from JDK 22 onward |
| Omitting `--enable-native-access` and treating warnings as permanently harmless | Warnings or `IllegalCallerException` depending on configuration | Grant native access explicitly to the right module |
| Calling `strlen` with a `JAVA_LONG` return descriptor on a 32-bit `size_t` ABI | ABI mismatch, potential severe failure | Inspect `canonicalLayouts` and headers |
| Assuming `findOrThrow` verifies a function's type | Symbol name exists, yet signature is wrong | Verify descriptor independently from C contract |
| Calling `getString` on a 0-byte symbol address | No valid data region | Only pass symbol addresses to the linker |
| Using `String.length()` to predict UTF-8 `strlen` length | Wrong for multi-byte Unicode or embedded NUL | Distinguish UTF-16 code units, UTF-8 bytes, and NUL |
| Passing `MemorySegment.ofArray(bytes)` as a C pointer to every downcall | Heap segments are not accepted as native pointers by default | Allocate native memory and copy appropriately |
| Closing the arena before native finishes processing | Native uses an expired pointer | Design ownership and lifetime; await task completion |
| Retaining a handle from `libraryLookup` after the library arena closes | Function pointer to code may become invalid | Ensure handle lifetime does not exceed library lifetime |
| Assuming `Arena.ofShared()` makes a native library thread-safe | Data races / native crashes can still occur | Synchronize per the native contract |
| Ignoring error codes/`errno` or NULL pointers | Consuming invalid data | Check errors per contract |
| Measuring performance via a single native call | Noisy conclusions or ignoring copy/marshalling costs | Benchmark realistic workloads |

## 19. Exercises and Comprehension Checks

**Exercise 1 — ABI Analysis.** Write the C prototype of `strlen` and explain why `size_t` is not automatically Java `long` on every platform. Explain how to use `Linker.canonicalLayouts()` and ABI documentation to pick an accurate descriptor.

**Exercise 2 — Lookup.** Write a program that looks up `strlen` using `linker.defaultLookup().find(...)` and handles `Optional.empty()` with a clear message. Why must you never pick an unrelated address as a fallback?

**Exercise 3 — Unicode and NUL.** Predict the result of `strlen("Café")` when using `arena.allocateFrom(...)` with UTF-8, compared against `String.length()`. Then test a string containing an embedded NUL: why does `strlen` only count up to the first NUL byte?

**Exercise 4 — Lifetime.** A C library stores a pointer received from Java to process on a background thread. What happens if Java allocates the buffer using `Arena.ofConfined()` and closes the arena right after the downcall? Propose a way to ensure native finishes before closing or to separate ownership cleanly.

**Exercise 5 — Native Access.** Show the command to run an FFM program in an unnamed module and another command granting access to the named module `com.example.nativebridge`. Explain why enabling permission does not make loading arbitrary libraries safe.

**Exercise 6 — Refactor Adapter.** Create an adapter with a public Java method taking a `String` and returning `long`; internally the adapter handles lookup, descriptor, arena, and missing-symbol errors. External callers must not see `MemorySegment` or ABI details.

### Suggested Test Matrix

| Scenario | Expectation |
|---|---|
| `strlen("Hello")` on a supported ABI | Returns 5 |
| `strlen("Café")` with UTF-8 | Returns byte count, not character count |
| Symbol does not exist | Lookup returns empty or reports missing symbol |
| Native access disabled in deny mode | Restricted method rejected |
| Arena closed, Java accesses its segment | Rejected by lifetime check |
| Another thread uses a confined segment | Rejected by thread confinement |
| Native code wants to retain pointer beyond scope | Ownership design must change before calling |
| Shared library version changes | Re-verify ABI and symbol availability |
| C library returns error code or NULL | Adapter translates into clear Java result/error |
| Concurrent execution | Respects thread safety of both arena and native library |

## 20. Checklist for Designing a Native Call Layer in Java 27

1. Is native code truly necessary, or does a Java API already meet the goal?
2. Does the library have a suitable **C ABI** and trustworthy version/headers?
3. Are symbol names, lookup sources, OS/CPU, and symbol availability clearly verified?
4. Does `FunctionDescriptor` match exact **sizes, alignment, return type, arguments, and variadic rules**?
5. Is `--enable-native-access` applied to the exact right module without relying on default warnings?
6. Are native library sources and load paths restricted to prevent library hijacking?
7. Do native inputs match required encoding, NUL termination, buffer size, and alignment?
8. Who owns each memory segment/pointer? Which arena closes, when, and by which thread?
9. Are callbacks or background native tasks retaining pointers/handles after calls return?
10. When receiving a pointer from native code, are null, size, and lifetime checked before reading?
11. Are error codes and library `errno`/return conventions handled?
12. Have tests run across target platform ABIs, including error and boundary cases?
13. Are native memory, latency, library failures, and graceful shutdown monitored?
14. Does the adapter hide native details so the rest of the application uses a clean Java API?

**Conclusion:** `SymbolLookup` finds **symbol addresses**, `FunctionDescriptor` describes **native ABI signatures**, and `Linker` creates **MethodHandle** instances to call C from Java or upcall from C into Java. In Java 27, this is the official and current native integration path, yet primary responsibility still rests with the adapter designer: **accurate ABI, accurate byte layout, sound lifetimes, controlled native access permissions, and trusted libraries**. The API clarifies the boundary; it cannot eliminate all risks from native code.

## 21. Official References

- [Java SE 27 — Foreign Function & Memory API](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html): FFM overview and stable components.
- [Java SE 27 — Linker API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): `nativeLinker`, `defaultLookup`, `downcallHandle`, `upcallStub`, canonical layouts, and ABI.
- [Java SE 27 — SymbolLookup API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SymbolLookup.html): `find`, `findOrThrow`, `libraryLookup`, `loaderLookup`, and `or`.
- [Java SE 27 — FunctionDescriptor API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html): `of`, `ofVoid`, argument/return layouts, and Java method types.
- [Java SE 27 — Arena API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): memory scopes, confined/shared/auto/global arenas, and lifecycles.
- [Java SE 27 — MemorySegment API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): native pointers, bounds, lifetime, and restricted reinterpret.
- [Java SE 27 — Calling a C Library Function with FFM](https://docs.oracle.com/en/java/javase/27/core/calling-c-library-function-foreign-function-and-memory-api.html): official `strlen` example from Oracle.
- [Java SE 27 — Restricted Methods and Native Access](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): list of restricted calls, launcher flags, warn/deny policies.
- [Java SE 27 — Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html): managing off-heap resources.
- [Java SE 27 — Checking Native Errors Using errno](https://docs.oracle.com/en/java/javase/27/core/checking-native-errors-using-errno.html): `Linker.Option.captureCallState` and C error reporting.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): context on standardizing FFM in JDK 22.

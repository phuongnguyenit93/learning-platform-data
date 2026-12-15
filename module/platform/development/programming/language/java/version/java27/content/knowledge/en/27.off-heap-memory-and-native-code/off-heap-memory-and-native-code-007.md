# Native Access Permissions, Portability, and Packaging Native Libraries

Java can invoke C/C++ code and operate on memory outside the Java heap to integrate devices, codecs, computation libraries, OS features, or third-party SDKs. In Java 27, the **Foreign Function and Memory API (FFM)** in `java.lang.foreign` is the official API for working with native memory and functions; **Java Native Interface (JNI)** remains a supported API for compatibility scenarios and deep JVM integration.

However, native code is not fully protected by the JVM the way Java bytecode is. A mismatch in ABI, pointers, memory lifetime, or loaded libraries can crash the JVM process or corrupt data. Therefore, native integration in Java 27 requires designing three aspects together:

1. **Native access permissions:** which modules are allowed to invoke restricted native operations (*restricted operations*) and how the launcher is configured.
2. **Portability:** distinguishing cross-platform Java bytecode from native binaries that depend on OS, CPU architecture, ABI, toolchain, and accompanying libraries.
3. **Packaging and distribution:** shipping the right native artifacts, configuring safe load paths, declaring least-privilege permissions, building appropriate launchers/runtimes, and testing on actual target platforms.

This lesson belongs to the **Off-Heap Memory and Native Code** chapter, module **Java 27 and Related Knowledge**. It focuses on APIs and tools **supported by Java SE 27**, without teaching legacy FFM preview versions or unsupported internal APIs. C/FFM examples require a native toolchain and matching libraries when executed for real; examples using only `Arena` can run without external libraries.

## 1. Learning Objectives

After studying this lesson, you will be able to:

- Distinguish JNI, FFM, off-heap memory, and calling OS library functions.
- Explain why certain FFM methods and native-library loading methods are **restricted**.
- Use `--enable-native-access=M1,M2` for **named modules**, or `--enable-native-access=ALL-UNNAMED` for code on the classpath.
- Understand `--illegal-native-access=allow|warn|deny` and why testing with `deny` is recommended.
- Identify the **module performing native operations**, without confusing it with `java.base` which houses the API.
- Distinguish loading libraries via `System.load`, `System.loadLibrary`, and `SymbolLookup.libraryLookup`.
- Manage the scopes of `Arena`, `MemorySegment`, and symbol addresses in native calls.
- Know constraints around OS, 32/64-bit architecture, ABI, layout, encoding, ownership, and shared library dependencies.
- Plan native artifact distribution for Linux, Windows, and macOS using launchers, `jlink`/`jpackage` when appropriate.
- Use `jnativescan`, real smoke tests, and a release checklist to reduce runtime failures and security risks.

## 2. How Do Native Code and Off-Heap Differ?

### 2.1. Off-Heap Does Not Necessarily Involve Native Calls

**Off-heap memory** is memory outside the Java heap. A program can allocate native memory via FFM, manipulate integers, and close the region without **loading a custom C/C++ library**.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class OffHeapOnlyDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment value = arena.allocate(ValueLayout.JAVA_INT);

            value.set(ValueLayout.JAVA_INT, 0, 42);
            System.out.println(value.get(ValueLayout.JAVA_INT, 0));
        }
    }
}
~~~

This FFM example uses **bounds- and lifetime-checked allocation and access**. In Java SE 27, `Arena.ofConfined()`, `allocate`, and `MemorySegment.get/set` as shown **are not** restricted methods requiring native access permission. Still, off-heap allocations consume OS resources; "no permission needed" should not be read as "unlimited resources."

### 2.2. Calling Native Functions Is a Higher-Risk Boundary

When a Java program loads a shared library and links to a C function, the JVM generally **cannot prove** whether the actual function signature matches the Java-declared `FunctionDescriptor`. Wrong argument types, calling conventions, struct sizes, pointers, or memory lifetimes can cause undefined behavior and crashes.

~~~text
Java code
  |
  | FFM (downcall) or JNI (native method)
  v
Native library .so / .dylib / .dll
  |
  | ABI, system libraries, kernel, CPU
  v
Memory and resources outside the JVM's full control
~~~

Native access permissions are part of the **integrity by default** goal: operators know which modules can cross the JVM safety boundary and explicitly grant permission to them.

### 2.3. JNI Is Not Automatically "Removed"

JNI remains the current interface for native code that must interact with the JVM, Java objects, callbacks, or long-standing existing bindings. FFM reduces the need to write manual JNI glue layers in many cases of calling C libraries and managing off-heap memory.

Do not conclude that JNI was removed from Java 27 or that every JNI application must migrate to FFM immediately. Evaluate **migration cost, API compatibility, JNIEnv usage, callback structure, and library constraints**. What is no longer suitable is using old FFM preview APIs, assuming native loading is always implicitly permitted, or relying on unsupported JDK-internal APIs.

## 3. Why Is Native Access Restricted?

### 3.1. What Are Restricted Methods?

Certain Java platform operations are classified as **restricted** because if misused, they can break the integrity of the Java process. Examples:

| Category | Java 27 Examples | Primary Risk |
|---|---|---|
| JNI library loading | `System.load`, `System.loadLibrary`, `Runtime.load*` variants | Executes native initialization code as the loader loads the library |
| FFM library loading | `SymbolLookup.libraryLookup(String, Arena)`, `Path` overloads | Loads native code; symbols/addresses have separate lifetimes |
| Downcall linking | `Linker.downcallHandle(...)` | Java cannot independently verify the ABI and real C signature |
| Upcall stub creation | `Linker.upcallStub(...)` | C code can call Java callbacks through pointers |
| Changing segment bounds | `MemorySegment.reinterpret(...)` | Can assign sizes/lifetimes not matching real memory |
| Pointer-dereferencing layouts | `AddressLayout.withTargetLayout(...)` | Accesses memory via addresses that cannot be verified |
| Dynamic module permission | `ModuleLayer.Controller.enableNativeAccess(Module)` | Propagates permission to invoke restricted operations |

The exact list can vary across JDK releases; check the **API documentation of the exact runtime version** when writing tools or release configurations.

### 3.2. Not Every Method in java.lang.foreign Is Restricted

`Arena.ofConfined()`, `MemorySegment.get/set` on valid memory, basic layouts, and `MemorySegment.ofArray` are ordinary FFM operations. Only calling **a specific restricted method** triggers the native access policy.

Example:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(32);
    memory.set(ValueLayout.JAVA_BYTE, 0, (byte) 7);
}
~~~

You do not need `--enable-native-access` merely because you import `java.lang.foreign`. Conversely, creating a downcall handle or loading a library with a restricted API requires appropriate permission configuration.

### 3.3. Granting Permission Does Not Make Native Code Safe

`--enable-native-access` only permits a module to use operations that can cross the safety boundary. It **does not**:

- Verify whether a library is trustworthy.
- Verify ABI signatures, struct padding, or pointer ownership.
- Guarantee native code cannot crash the JVM.
- Bypass operating system file access permissions.
- Grant `root`/Administrator privileges.
- Resolve DLL dependencies, linker loader paths, or CPU architecture mismatches.

Therefore, native access must be treated as a **sensitive application privilege**, even though it is not an OS administrator privilege.

## 4. Granting Native Access via the java Launcher

### 4.1. Named Modules: Granting Permission by Module Name

Suppose module `com.example.bridge` contains the class calling `SymbolLookup.libraryLookup` or `System.loadLibrary`, while module `com.example.app` uses the bridge's API.

~~~text
com.example.app
      |
      | requires
      v
com.example.bridge
      |
      | restricted FFM/JNI operation
      v
Native library
~~~

Run command:

~~~bash
java --enable-native-access=com.example.bridge \
     --module-path mods \
     --module com.example.app/com.example.app.Main
~~~

This option is part of **JVM startup**, not a Java statement in source code. If both modules actually invoke restricted APIs, the list can include both names:

~~~bash
java --enable-native-access=com.example.bridge,com.example.app \
     --module-path mods \
     --module com.example.app/com.example.app.Main
~~~

Do not add `com.example.app` if only `com.example.bridge` performs native access. The module needing permission is **the module containing code calling the restricted operation / native method**, not `java.base` just because FFM classes live there.

### 4.2. Classpath: ALL-UNNAMED

Traditional classpath applications lack their own named modules. Grant permission to code in unnamed modules using:

~~~bash
java --enable-native-access=ALL-UNNAMED \
     -cp app.jar com.example.Main
~~~

`ALL-UNNAMED` covers every unnamed module, making it **broader** than granting to a single named module. It may be necessary in legacy applications or small tools, yet for services with many third-party libraries, consider the module path and grant narrow permission to controlled modules.

You do not need to create `module-info.java` just to test the memory read/write FFM code in Section 2. The configuration above is needed when **restricted/native operations are actually performed**.

### 4.3. There Is No `requires native access` Directive

Example descriptor:

~~~java
module com.example.bridge {
    exports com.example.bridge;
}
~~~

There is no `requires native` or `opens native` syntax to automatically request native permissions. `requires` controls **JPMS readability**; `exports` and `opens` control forms of package access. Native access is a **separate runtime privilege** granted by the launcher or runtime mechanisms designed for that purpose.

Editing `module-info.java` to export internal packages is not a fix for missing native access. Conversely, granting native access does not allow a module to read another module without readability.

### 4.4. Checking Permission at Runtime

~~~java
public class NativeAccessCheck {
    public static void main(String[] args) {
        Module module = NativeAccessCheck.class.getModule();

        System.out.println("Module: " +
                (module.isNamed() ? module.getName() : "ALL-UNNAMED"));
        System.out.println("Native access enabled: " +
                module.isNativeAccessEnabled());
    }
}
~~~

`Module.isNativeAccessEnabled()` reports whether the module is permitted to invoke restricted methods. Returning `false` does not mean all FFM APIs are unusable; ordinary segment management operations remain available.

Do not treat `isNativeAccessEnabled()` as a comprehensive validation check on a loaded native binary. It reflects only **module permission**, not library ABI, checksums, or runtime behavior.

## 5. --illegal-native-access and Transitioning to Strict Configuration

### 5.1. Three Modes in Java SE 27

Java 27 lets you control the response to **illegal native access** with:

| Option | When an Ungranted Module Performs a Restricted Operation |
|---|---|
| `--illegal-native-access=allow` | Allows execution without emitting a warning from this mechanism |
| `--illegal-native-access=warn` | Allows execution, warning once per offending module |
| `--illegal-native-access=deny` | Rejects the operation, throwing `IllegalCallerException` |

In Java SE 27, **`warn` is the default mode** per launcher documentation; future releases may switch the default to `deny`. `--illegal-native-access` is marked as a transitional option and **expected to be removed in a future release**, so do not build a long-term operational strategy around `allow`.

### 5.2. Recommended Compatibility Testing Workflow

In test/CI environments, run:

~~~bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.bridge \
     --module-path mods \
     --module com.example.app/com.example.app.Main
~~~

Goals:

1. All expected restricted code must belong to granted modules.
2. Any dependency performing native operations without explicit declaration will surface early.
3. No need to wait until the JDK flips the default to uncover issues.

If another legitimate module genuinely needs permission, add **that exact module** after reviewing the risk. Do not switch to `allow` to hide warnings in production without analyzing where the native access originates.

### 5.3. Warnings Do Not Mean Code Is Safe

Under the default `warn` mode, ungranted restricted operations **can still run**. The fact that a program currently runs does not prove the configuration is ready for a future Java runtime with stricter enforcement.

For JNI, library loading and native method binding can trigger corresponding warnings/exceptions; for FFM, restricted methods like `libraryLookup` and `downcallHandle` fall under the policy.

### 5.4. Launching via Manifest, Options Files, or Environment

Beyond the command line, the Java launcher supports:

- `JDK_JAVA_OPTIONS`: supplies launcher options via environment variable; manage transparently since it affects every `java` invocation in that environment.
- Argument files like `@runtime-options.txt`: group launcher configuration under deployment management.
- Executable JAR manifest attribute `Enable-Native-Access: ALL-UNNAMED` for documented supported cases.
- Custom runtime images/launchers with options embedded during creation/packaging.

Example argument file contents:

~~~text
--enable-native-access=ALL-UNNAMED
--illegal-native-access=deny
~~~

Run:

~~~bash
java @runtime-options.txt -jar app.jar
~~~

When using named modules, prefer targeted launcher options over a manifest attribute that applies broadly to unnamed modules.

## 6. Distinguishing JNI, FFM, and Library Loading Mechanisms

### 6.1. FFM: Load, Look Up Symbols, Create Downcalls

Current components:

- `SymbolLookup.libraryLookup(...)`: loads a library and looks up symbols, with overloads by name or `Path`.
- `Linker.nativeLinker()`: represents the linker for the system's native ABI.
- `FunctionDescriptor`: describes the native function's signature at the FFM boundary.
- `Linker.downcallHandle(...)`: creates a `MethodHandle` to invoke a C function via a symbol address.
- `Arena` and `MemorySegment`: manage native data and memory lifetimes.

To use downcalls **correctly**, you must match data types, calling conventions, parameter counts, struct-return rules, pointer lifetimes, and the actual binary's ABI. Never take a "reasonable-looking" descriptor and invoke a function blindly: many mismatches do not raise Java exceptions and instead cause memory corruption.

### 6.2. JNI: Declaring Native Methods and Loading Libraries

Java structure example:

~~~java
package com.example.bridge;

public final class NativeMath {
    static {
        System.loadLibrary("mathbridge");
    }

    public static native int add(int left, int right);
}
~~~

`System.loadLibrary("mathbridge")` takes a **logical library name** without a `lib` prefix, extension, or path. The runtime/OS finds and loads the library accordingly; the native binary must supply the JNI implementation for the Java method.

A JNI implementation in C normally has a signature tied to the declared class/package and uses a JNI header generated by tools like `javac -h`. Do not assume an ordinary C function `int add(int, int)` automatically satisfies JNI conventions; that is why FFM and JNI have **two distinct binding models**.

### 6.3. System.load, loadLibrary, and FFM libraryLookup

| API | Input | Primary Mechanism |
|---|---|---|
| `System.load(String absoluteFilename)` | Absolute path to library | Loads library via JNI / class loader mechanism |
| `System.loadLibrary(String libname)` | Logical name, no path/prefix/extension | Searches via JVM/OS native library lookup rules |
| `SymbolLookup.libraryLookup(String name, Arena)` | Library name per OS/provider rules | Loads library and creates lookup tied to arena lifetime |
| `SymbolLookup.libraryLookup(Path path, Arena)` | `Path` to binary | Finds and loads library by path, creates lookup |
| `SymbolLookup.loaderLookup()` | No library parameter | Looks up symbols in JNI-loaded libraries associated with the class loader |
| `Linker.defaultLookup()` | No specific library specified | Finds common symbols exposed by the platform native linker |

`System.loadLibrary` and `SymbolLookup.libraryLookup` **are not equivalent**; their lifecycles, lookup visibility, and class-loader associations differ. `loaderLookup()` targets libraries loaded via JNI; per the API, it does not automatically see every library loaded solely through `libraryLookup(...)`.

### 6.4. Missing Library Errors vs. Missing Permission Errors Differ

Various failure cases:

- **`IllegalCallerException`**: module lacks native access permission in deny mode.
- **`UnsatisfiedLinkError`**: library not found/cannot be loaded, missing dependencies, wrong architecture, or missing required JNI symbol.
- **ABI incompatibility**: can cause crashes or corrupted memory rather than a clean Java exception.
- **`IllegalStateException`/`WrongThreadException`** in FFM: operating on a closed segment/arena or from the wrong thread when confined.
- **OS permission errors**: file exists without read/execute/map permission, or blocked by OS policy/signing/quarantine.

When debugging, distinguish "module not granted native access" from "permission granted, yet suitable binary could not be found."

## 7. Runnable Example: Checking Permissions and Memory Lifecycle

The following example **does not** load a third-party native library, helping separate two concepts: restricted operation permissions and ordinary native memory allocation.

Save to `NativeMemoryRightsDemo.java`:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class NativeMemoryRightsDemo {

    public static void main(String[] args) {
        Module self = NativeMemoryRightsDemo.class.getModule();

        System.out.println("Module = " +
                (self.isNamed() ? self.getName() : "ALL-UNNAMED"));
        System.out.println("Native access = " +
                self.isNativeAccessEnabled());

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment data = arena.allocate(ValueLayout.JAVA_INT);

            data.set(ValueLayout.JAVA_INT, 0, 2027);
            System.out.println("Off-heap value = " +
                    data.get(ValueLayout.JAVA_INT, 0));
        }
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac NativeMemoryRightsDemo.java
java NativeMemoryRightsDemo
~~~

`--enable-native-access` is not needed to run the illustrated `Arena.allocate` and `MemorySegment.get/set` operations. Also run:

~~~bash
java --illegal-native-access=deny NativeMemoryRightsDemo
~~~

The example still allocates and safely manages memory because it **invokes no restricted operations**.

This does not negate off-heap risks: over-allocating can exhaust native memory, and holding arenas open too long can retain resources unnecessarily.

## 8. FFM Example with an Actual Native Library

The following example illustrates how a simple C binary becomes a callable library from Java via FFM. It has **platform dependencies**, so it will not run out of the box on every machine with `javac` alone.

### 8.1. Native C Library: Defining a Small ABI

Suppose the C file contains:

~~~c
// mathbridge.c
#if defined(_WIN32)
#define BRIDGE_API __declspec(dllexport)
#else
#define BRIDGE_API __attribute__((visibility("default")))
#endif

BRIDGE_API int bridge_add(int a, int b) {
    return a + b;
}
~~~

Compile into a shared library using a toolchain **matching the OS/architecture**. Illustrative examples:

~~~bash
# Linux, with a C toolchain supporting shared libraries:
cc -shared -fPIC -o libmathbridge.so mathbridge.c

# macOS, with an appropriate C toolchain:
cc -dynamiclib -o libmathbridge.dylib mathbridge.c
~~~

On Windows, use a compiler and DLL export flags appropriate for your toolchain to produce `mathbridge.dll`. No single C compiler command works across all platforms. If building as C++, export C ABI symbols via `extern "C"` and control name mangling.

### 8.2. Java FFM: Loading the Library, Finding the Symbol, and Downcalling

Save to `FfmNativeBridgeDemo.java`:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FfmNativeBridgeDemo {

    public static void main(String[] args) throws Throwable {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java FfmNativeBridgeDemo <absolute-library-path>");
            return;
        }

        Path library = Path.of(args[0]).toAbsolutePath().normalize();
        if (!Files.isRegularFile(library)) {
            throw new IllegalArgumentException(
                    "Native library is missing: " + library);
        }

        // Only load binaries from trusted deployment paths.
        try (Arena libraryArena = Arena.ofConfined()) {
            SymbolLookup symbols =
                    SymbolLookup.libraryLookup(library, libraryArena);

            Linker linker = Linker.nativeLinker();

            MethodHandle add = linker.downcallHandle(
                    symbols.findOrThrow("bridge_add"),
                    FunctionDescriptor.of(
                            ValueLayout.JAVA_INT,
                            ValueLayout.JAVA_INT,
                            ValueLayout.JAVA_INT));

            int result = (int) add.invokeExact(20, 22);
            System.out.println("20 + 22 = " + result);
        }
    }
}
~~~

Two key points:

- `SymbolLookup.libraryLookup` and `Linker.downcallHandle` are **restricted methods**, so the calling module must be granted native access.
- `libraryArena` governs the lifetime of the library lookup and associated symbols. Do not retain a `MethodHandle` or native address obtained from the lookup and use it after the arena closes if doing so invalidates the symbol/library.

In this illustrative native bridge, C `int` is assumed to match the configured layout and target platform's calling convention; when integrating real libraries, verify the ABI first rather than inferring from C type names.

### 8.3. Running on the Classpath

After compiling `FfmNativeBridgeDemo.java` and building the library for your platform:

~~~bash
javac FfmNativeBridgeDemo.java

java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     FfmNativeBridgeDemo /absolute/path/to/libmathbridge.so
~~~

The path in this example is a **placeholder for Linux**. On Windows/macOS, substitute the exact library filename and path. Do not pass the placeholder path and conclude FFM does not support that platform.

Try omitting `--enable-native-access=ALL-UNNAMED` under `deny` mode to see how calling restricted methods from an ungranted unnamed module is caught. No Java source changes are needed just to switch this permission.

### 8.4. Choosing a Named Module for the Native Bridge

If you move the FFM-calling class into a named module `com.example.bridge`, the command takes the form:

~~~bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.bridge \
     --module-path mods \
     --module com.example.app/com.example.app.Main
~~~

This is a **structural template** for a modular application with properly built `module-info.java` and module path; it is not directly runnable without first creating those modules.

Important: grant permission to the module containing `libraryLookup`/`downcallHandle`. If an external dependency also calls restricted methods from another module, evaluate and grant permission separately for that module.

## 9. Portability: Java Bytecode and Native Binaries Have Different Boundaries

### 9.1. Three Compatibility Layers

| Layer | Compatibility Conditions |
|---|---|
| **Java API/bytecode** | Java version, class file version, module graph, supported JDK vendor/behavior |
| **Native binary** | OS, CPU architecture, ABI, bitness, calling convention, loader, native dependencies |
| **Java ↔ native interface** | C signatures, layouts, alignment, pointer lifetime, encoding, thread ownership, error mapping |

A Java JAR can move from Linux to Windows if it only uses cross-platform APIs. Yet a `libmathbridge.so` file **does not automatically become a DLL** when you copy the JAR to Windows. You must build the DLL and supply its corresponding OS dependencies.

### 9.2. Library Names by Platform

Common examples:

| Platform | Shared Library Type | Logical `mathbridge` Example |
|---|---|---|
| Linux | ELF shared object, usually `.so` | `libmathbridge.so` |
| macOS | Mach-O dynamic library, usually `.dylib` | `libmathbridge.dylib` |
| Windows | PE dynamic-link library, `.dll` | `mathbridge.dll` |

These are common conventions, **not a guarantee that every library follows that exact naming**. Versioned sonames, symlinks, static linking, and linker name resolution can differ.

If using `System.loadLibrary("mathbridge")`, let the JVM/OS apply the platform's library naming rules. If you need to display the mapped name under the current implementation, `System.mapLibraryName("mathbridge")` is a handy API, though results must still be verified on the running platform and provider.

### 9.3. Architecture and Bitness

Builds are commonly distributed separately:

~~~text
linux-x86_64/
linux-aarch64/
windows-x86_64/
windows-aarch64/
macos-x86_64/
macos-aarch64/
~~~

This is an **illustrative release-artifact categorization pattern**, not an exhaustive list of every CPU a Java runtime or driver supports. Check your actual target OS and toolchain.

A 64-bit JVM cannot arbitrarily load a library built solely for 32-bit. Even when OS and architecture match, a native binary may require specific versions of libc, a C++ runtime, or system libraries.

`System.getProperty("os.arch")` and `System.getProperty("os.name")` can help log or select artifacts within a **known and tested matrix**, yet are insufficient to identify the entire ABI or C runtime. Never guess full artifact names purely from those two properties without testing actual loading.

### 9.4. ABI and Differences Between C and Java

Dangerous assumptions when writing `FunctionDescriptor`:

- Java `long` is a 64-bit integer, whereas C `long` is not always 64 bits across all ABIs.
- `size_t`, `wchar_t`, and `bool` can have different representations across platforms.
- Structs have **padding, alignment**, and pass-by-value/by-reference rules.
- Calling conventions and struct-return rules can vary across OSes/architectures.
- `char *` may hold UTF-8, an ANSI code page, or raw binary data; UTF-8 is not guaranteed.
- Endianness must be agreed upon when working with binary protocols or serialized data.
- Pointers can be borrowed pointers, owned pointers, or library-managed buffers.

`Linker.canonicalLayouts()` provides layouts matching C types known to the native linker on the running ABI. For complex libraries, binding generators like `jextract` or equivalent code generators can reduce manual mistakes; still verify against the actual header and binary version.

### 9.5. A Stable C ABI Is Better Than Depending Directly on C++ Layouts

When you control the design of the native library, export a **small, versioned C ABI** as the boundary:

~~~c
// api.h - conceptual illustration
#ifndef MATH_BRIDGE_API_H
#define MATH_BRIDGE_API_H

#ifdef __cplusplus
extern "C" {
#endif

int bridge_api_version(void);
int bridge_add(int a, int b);

#ifdef __cplusplus
}
#endif

#endif
~~~

Do not directly expose C++ STL classes, exception types, or internal allocators across a binary boundary if long-term portability is the goal. C++ ABIs and name mangling vary across compilers, standard libraries, and versions.

In production, separate public headers, implementations, symbol visibility, and proper semantic versioning. An API returning buffers must specify **which side allocates and which side frees**; never use one allocator to free memory allocated by another unless the contract allows it.

## 10. Native Memory Lifetime, Thread Ownership, and API Safety

### 10.1. Arena Controls Segment Lifetime

Common arena types:

| Arena | How Lifetime Is Managed | Thread Access |
|---|---|---|
| `Arena.ofConfined()` | Can be explicitly closed | Owner thread only |
| `Arena.ofShared()` | Can be explicitly closed | Accessible from multiple threads; needs appropriate synchronization |
| `Arena.ofAuto()` | Memory freed automatically when unreachable per GC | Usable from multiple threads |
| `Arena.global()` | Effectively unbounded lifetime until process exit | Usable from multiple threads |

`Arena.ofConfined()` typically fits short native computations running on one thread with `try`-with-resources. `Arena.ofShared()` is needed when multiple threads share a segment, though it does not automatically synchronize data. `Arena.global()` is inappropriate for a request path creating many large short-lived buffers because it retains memory indefinitely.

### 10.2. Two Types of Checked Constraints

FFM enforces:

- **Spatial bounds:** accesses cannot exceed valid `MemorySegment` limits.
- **Temporal bounds:** accesses cannot use a segment after its scope closes.

~~~java
MemorySegment saved;

try (Arena arena = Arena.ofConfined()) {
    saved = arena.allocate(ValueLayout.JAVA_INT);
    saved.set(ValueLayout.JAVA_INT, 0, 10);
}

// After scope.close(): the following operation is no longer valid.
// int x = saved.get(ValueLayout.JAVA_INT, 0);
~~~

Accessing a segment belonging to a confined arena from another thread can throw `WrongThreadException`. For memory returned by native code as a raw address, overriding size/lifetime via restricted APIs like `reinterpret` can break safety guarantees if the declared metadata is wrong.

### 10.3. Native Functions May Retain Pointers After Java Returns

If a native API is permitted to retain a pointer for use after the call, you cannot always allocate buffers in `Arena.ofConfined()` and close them as soon as the function returns. You need a lifecycle contract:

- Does the function copy data immediately or keep the pointer?
- How long does native code retain the pointer?
- Who calls the resource release function?
- Are there callbacks from native threads after the arena or Java object closes?
- Does the native library require all calls on the same OS thread?

If an `Arena` is closed before the library finishes using the pointer, native code can hit use-after-free and crash even if Java used `try`-with-resources with valid syntax.

### 10.4. Do Not Substitute Native Access Permissions for Resource Limits

Off-heap allocations can surpass Java heap thresholds without directly showing up in normal heap metrics. You must:

- Cap per-allocation sizes and total native memory per request/service.
- Close arenas explicitly and avoid keeping many arenas alive too long.
- Measure resident set size (RSS), native memory, and container limit behavior.
- Never turn untrusted input directly into arbitrary lengths/pointers.
- Limit concurrent native calls if the library is not thread-safe.

Native memory is still real process memory, capable of causing the OS to kill the process when limits are exceeded.

## 11. Packaging Native Libraries with Java Applications

### 11.1. A JAR Does Not Turn a Shared Library into a Cross-Platform Binary

A Java JAR file is a ZIP archive holding classes/resources and metadata. Native libraries still require **binaries built for the exact OS/architecture** and accessible to the native loader.

Example cross-platform release structure:

~~~text
release/
├── app.jar
├── native/
│   ├── linux-x86_64/
│   │   └── libmathbridge.so
│   ├── linux-aarch64/
│   │   └── libmathbridge.so
│   ├── macos-aarch64/
│   │   └── libmathbridge.dylib
│   └── windows-x86_64/
│       └── mathbridge.dll
└── LICENSES/
~~~

A release for **a single specific target** may bundle only that target's native binary to reduce size and confusion. Simply placing files under the same distribution directory **is not enough** for `System.loadLibrary` to reliably find them; the application still needs an explicit lookup strategy or path.

### 11.2. Loading via a Controlled Absolute Path

For libraries distributed with the application, you can configure an absolute path and call:

~~~java
import java.nio.file.Path;

public final class NativeLoader {
    private NativeLoader() {}

    public static void loadTrustedLibrary(Path nativeFile) {
        Path absolute = nativeFile.toAbsolutePath().normalize();
        System.load(absolute.toString());
    }
}
~~~

This example **must only receive a deployed, controlled path**, not arbitrary input from an HTTP request. It illustrates calling `System.load`, without verifying binary provenance, signatures, file permissions, or symlinks. With FFM, you can use `SymbolLookup.libraryLookup(absolute, arena)` per library and lifetime contracts.

`Path.normalize` succeeding does not prove a file is safe against symlink manipulation; if an attacker could alter paths at load time, lock down storage locations and permissions to prevent **TOCTOU**.

### 11.3. Libraries Inside JAR Resources May Require Extraction

OS native loaders generally require an actual file on disk that can be mapped/loaded. Placing `libmathbridge.so` inside a JAR as a resource **does not guarantee** `System.loadLibrary("mathbridge")` will automatically load from inside the JAR.

If you choose a resource-extraction strategy before loading:

- Create an application-owned extraction directory with appropriate permissions.
- Select the exact binary matching OS/architecture/ABI.
- Verify checksums/signatures from a trusted release source.
- Guard against archive path traversal, symlink attacks, and file replacement during load.
- Use clear naming/versioning to prevent collisions across processes or versions.
- Note that systems may block executing/mapping libraries from certain locations (e.g., `noexec` mounts, quarantine, or code-signing policies).
- Clean up resources per lifecycle; never delete a file in active use by the loader assuming every OS behaves identically.

For typical desktop/server applications, distributing native binaries as **external files alongside the JAR in the installation/app image** is usually easier to inspect and control than writing a complex extractor.

### 11.4. java.library.path Is Not the Answer for Every Loader

`-Djava.library.path=...` can influence how the JVM searches for libraries in `System.loadLibrary`, depending on implementation and environment. Yet it does not automatically resolve native dependencies **inside** a shared library; the OS loader may resolve transitive dependencies using other rules such as Windows DLL search order, ELF RPATH/RUNPATH, or macOS install names.

Do not rely on modifying `System.setProperty("java.library.path", ...)` **after the application has started** expecting the JVM to re-read it as desired. Choose launcher and packaging configurations tested on each target.

## 12. jpackage, jlink, and Launchers with Native Access Permissions

### 12.1. jpackage Creates Platform-Specific Application Distributions

`jpackage` in JDK 27 can build an app image or native installer for the host platform:

- Windows: formats such as `exe`, `msi`.
- macOS: `pkg`, `dmg`.
- Linux: `deb`, `rpm`.
- `app-image`: application layout containing a launcher and runtime/dependencies per configuration.

**jpackage does not support cross-platform packaging in a single build:** you must run it on the corresponding target platform. Native libraries make per-OS/architecture CI builds even more essential.

### 12.2. App Image Example for a Classpath Application

Suppose directory `dist` holds `app.jar` and native artifacts for the target platform being built. Template command:

~~~bash
jpackage \
    --type app-image \
    --name NativeBridgeApp \
    --input dist \
    --main-jar app.jar \
    --main-class com.example.Main \
    --java-options "--enable-native-access=ALL-UNNAMED"
~~~

`--input` packages input files into the application image; `--java-options` configures VM flags when the launcher starts. **This command does not by itself resolve the native library load path**, nor does it provide a real `app.jar` or C binary within this lesson's context. The application must know where native artifacts reside inside the generated layout or receive an absolute path from trusted configuration.

For modular applications, you can use `--module-path` and `--module module/name.Main`, and narrow the JVM option to:

~~~text
--enable-native-access=com.example.bridge
~~~

This applies only if module `com.example.bridge` is present and is the module executing restricted operations.

### 12.3. Using jlink to Build a Custom Runtime

`jlink` builds a runtime image from named modules and their dependencies. A custom runtime packages the right JDK modules and reduces reliance on a preinstalled JRE on target machines, yet **does not build third-party native libraries for every platform**.

Template example:

~~~bash
jlink \
    --module-path mods \
    --add-modules com.example.app \
    --launcher native-app=com.example.app/com.example.app.Main \
    --output runtime-image
~~~

In this case, `mods` must contain the application module and appropriate dependencies, and the runtime image is built for the host platform. Native access flags must still be applied through supported launcher/VM configuration at runtime, or via packaging options inside the runtime image where appropriate.

**Do not conflate** `--enable-native-access` with `requires`: one grants runtime native access permission, while the other declares module dependencies.

### 12.4. Granting Narrower Permissions When Packaging

A well-controlled release should specify:

~~~text
Application launcher:
  --enable-native-access=com.example.bridge

Module graph:
  com.example.app -> com.example.bridge

Native artifact:
  native/<target-os>-<target-arch>/libmathbridge...

Policy:
  --illegal-native-access=deny   (used in compatibility tests)
~~~

For launchers packaged as native app binaries, end users do not manually type `java` commands. Therefore, the engineering team must **document the options in the packaging configuration** and test the packaged artifact directly, not only inside an IDE.

## 13. Detecting Native Access When Upgrading Libraries

### 13.1. jnativescan Is a Current JDK Tool

`jnativescan` is a static analysis tool that helps locate uses of restricted methods and `native` declarations inside JARs. Example:

~~~bash
jnativescan --class-path app.jar
~~~

To obtain the list of modules needing native access when scanning a module path:

~~~bash
jnativescan \
    --module-path mods \
    --add-modules com.example.app \
    --print-native-access
~~~

The output helps identify modules expected for `--enable-native-access=...`. When scanning a classpath, code in unnamed modules can be reported as `ALL-UNNAMED`.

### 13.2. Static Analysis Has Limits

Do not assume `jnativescan` guarantees detecting every native behavior that can happen at runtime. Dynamically generated code, reflection, dynamically loaded dependencies, native code calling other native libraries, indirect calls, or classpath variations can make runtime behavior differ from static scan results.

Combine in your workflow:

1. `jnativescan` with the exact module/classpath and target release.
2. Running integration/smoke tests with `--illegal-native-access=deny`.
3. Monitoring warnings in test environments for rarely executed code paths.
4. Auditing the dependency tree and updating vendor native binaries.
5. Using JFR events such as `jdk.NativeLibraryLoad` and `jdk.NativeLibraryUnload` when observing native library lifecycles.

### 13.3. Do Not Grant ALL-UNNAMED Reflexively

If a scan detects a single library invoking native code on the classpath, you might need `ALL-UNNAMED` under the current deployment. Yet that **grants permission to everything on the classpath**, not only that single JAR.

If your threat model is sensitive and the stack supports the module path, consider moving that library onto the module path (as an explicit module or automatic module when suitable), then granting permission by module name. For automatic modules, names can depend on JAR filenames or metadata; verify stability before placing them in startup configs.

## 14. Native Binary Supply Chain Security

### 14.1. Loading a Library Is Code Execution

Never treat a shared library like a harmless data file. Having the OS loader load a binary can trigger initialization hooks and execute native code before Java calls any business function.

Accordingly:

- Only load libraries from trusted release sources with version control and provenance.
- Verify artifact checksums/signatures as part of the release process.
- Apply restricted filesystem permissions to directories holding binaries.
- Avoid search paths controlled by untrusted users.
- Audit licenses, SBOMs, CVEs, and updates to embedded native dependencies.
- Ship dedicated builds per OS/architecture and record build metadata.
- Avoid loading libraries directly from download folders, unprotected caches, or request-supplied paths.

### 14.2. Why System.load(path) Is Not Automatically Safe

~~~java
// Never take this directly from untrusted HTTP input:
System.load(userSuppliedAbsolutePath);
~~~

Even though `System.load` requires an absolute path, a valid path can still point to a malicious binary. If the process has permission to load that DLL/SO, native code executes with the process's privileges.

Control the **data source**, directory permissions, immutability of binaries after verification, and deployment lifecycle. Do not view `normalize()` or `Files.exists()` as a sandbox preventing an attacker from swapping a symlink between check and load.

### 14.3. Security Does Not Stop at Java Modules

A native module can access system resources that Java's module system cannot sandbox. Risk-reduction policies should include:

- OS process isolation / container boundaries.
- Running under a least-privilege account.
- Filesystem permissions and restricted network capabilities.
- CPU/RSS/memory and file-descriptor limits where possible.
- Isolating native components into separate processes over IPC if code is not fully trusted or fault isolation is required.
- Audit logging and crash reporting, avoiding leaking sensitive data in dumps/logs.

If a library carries a high crash risk yet the business demands availability, process isolation can be far more valuable than adding exception handling: Java exceptions cannot catch native segmentation faults.

## 15. Practical Scenarios and Decision Making

### 15.1. Device SDK Provides Only a Windows DLL

A reasonable design:

- The public Java API defines a `DeviceClient` interface.
- A native adapter uses JNI or FFM to call the SDK.
- The adapter is packaged only for the Windows/architecture combinations supported by the vendor.
- Linux/macOS do not attempt to load the DLL; the feature reports unsupported or uses an alternative implementation.
- The launcher grants native access solely to the adapter module.
- CI runs smoke tests on the target Windows environment, not just Java compilation on Linux.

Conclusion: the Java API can be shared, while **runtime capability** depends on the native SDK.

### 15.2. Image Processing Library with Linux and macOS Builds

FFM can be chosen if the library provides a clean C ABI and well-managed header/API versions. Ship separate native artifact bundles, verify struct/ABI sizes, and check host dependencies such as libc or frameworks.

Do not use `os.name` as a reason to load just any file with the same name: you must still verify architecture and artifact provenance.

### 15.3. Only a Large Off-Heap Memory Region Is Needed

If you are not actually calling a native library, use `Arena`/`MemorySegment` to allocate, access, and close memory with proper lifetimes. Do not package non-existent DLL/SO files, and do not grant `ALL-UNNAMED` just because you see the keyword "off-heap."

Evaluate whether `ByteBuffer.allocateDirect` or standard Java collection/I/O APIs are simpler; choose based on the real problem rather than replacing every storage abstraction simply because FFM is "newer."

### 15.4. Long-Standing JNI Integration Emitting Warnings on JDK Upgrade

Rewriting immediately in FFM is not mandatory. Instead:

1. Run `jnativescan` to identify the involved JARs/modules.
2. Inspect the specific warnings when loading JNI and binding native methods.
3. Grant `--enable-native-access` to the exact module or `ALL-UNNAMED` depending on deployment.
4. Run tests with `--illegal-native-access=deny`.
5. Re-verify native library dependencies and ABIs for the current OS/JDK runtime.
6. Plan a migration to FFM only if the benefits and feasibility outweigh costs and risks.

JNI remains a documented option; the problem to fix is **unclear permission configuration, dependencies, and ABIs**.

## 16. Common Mistakes

| Mistake or Misconception | Consequence | Fix |
|---|---|---|
| Using `Arena.allocate` and assuming native access is always required | Granting overly broad permissions unnecessarily | Distinguish ordinary FFM APIs from restricted ones |
| Passing only `--enable-native-access=java.base` | Granting the wrong module | Grant to the module **calling** restricted operations |
| Thinking `requires` in `module-info.java` grants native permission | Still emits warnings/exceptions | Use the launcher option to grant native access |
| Seeing the app run in `warn` mode and assuming config is valid | Can break when switched to `deny` | Smoke test with `--illegal-native-access=deny` |
| Relying long-term on `--illegal-native-access=allow` | Masks warnings and accrues migration debt | Grant narrow permissions and address root causes |
| Calling `System.loadLibrary` with `libfoo.so` | Name violates contract | Pass logical name `foo` or use `System.load` with a path |
| Assuming a library inside a JAR will auto-load | Loader fails to find the file | Package externally or extract with controls |
| Assuming `java.library.path` solves every dependency | OS loader still misses transitive libraries | Check RPATH / install names / DLL dependencies |
| Copying `.so` to Windows | Incompatible binary format | Build and ship a proper `.dll` |
| Using a Linux x86_64 binary on ARM64 | Incompatible architecture | Release per target and smoke test |
| Declaring C `long` as Java `long` on every OS | Wrong ABI, wrong data, or crash | Use canonical layouts and check the ABI |
| Retaining pointers after `Arena` closes | Use-after-free | Design ownership/lifetime properly |
| Using `MemorySegment.reinterpret` carelessly | Accesses beyond real bounds | Use only with trusted metadata, understanding restricted APIs |
| Closing arena while native callbacks still use memory | Crash or data corruption | Wait for native completion before closing |
| Loading binaries from user-supplied paths | Potential malicious code execution | Only load trusted artifacts and lock down directories |
| Assuming `jpackage` builds once for all OSes | Package fails on other targets | Run CI builds on each platform |
| Testing only Java compilation without testing binary loading | Runtime crash / `UnsatisfiedLinkError` | Run smoke/integration tests per OS/arch |
| Thinking native access guarantees memory safety | ABI mismatches still crash | Verify layouts/contracts and restrict OS privileges |
| Assuming `jnativescan` detects every dynamic native path | Runtime misses | Combine static scanning with runtime tests |
| Using old preview FFM APIs in Java 27 | Wrong signatures / fails to compile | Use official `java.lang.foreign` of JDK 27 |

## 17. Release Checklist for Applications with Native Libraries

Before releasing:

1. **Identify the native boundary**: which FFM/JNI methods invoke restricted operations, and which modules contain them?
2. **Select least privilege**: is `--enable-native-access=<module>` or `ALL-UNNAMED` genuinely required?
3. **Test with `deny`**: do all native integration paths run under `--illegal-native-access=deny`?
4. **Scan dependencies**: run `jnativescan` on the exact classpath/module path and target Java release.
5. **Lock down the ABI**: are C headers, calling conventions, data layouts, alignment, encoding, and error conventions fixed?
6. **Manage ownership**: who allocates/frees memory, how long does native retain pointers, and when can arenas/libraries close?
7. **Maintain a build matrix**: are OS/architecture/libc/C runtime/versions of native artifacts listed?
8. **Package completely**: are shared-library dependencies, runtime/JDK modules, and license files included?
9. **Configure the loader**: are native load paths controlled rather than depending on arbitrary working directories?
10. **Verify integrity**: do binaries have provenance/checksums/signatures and non-attacker-writable directories?
11. **Launcher options**: do executable JARs, `jlink`/`jpackage`, or service/container configs pass the native access flags?
12. **Post-packaging smoke tests**: does the real distribution run on target machines/VMs/containers, not only in the IDE?
13. **Resource limits**: are native memory, file descriptors, concurrency, and memory leaks monitored?
14. **Crash recovery**: are logging, dump policies, and fault isolation in place if native code can crash the JVM?
15. **Update strategy**: can a native library with a CVE be updated without breaking the ABI or invalidating signatures?

## 18. Self-Check Questions

1. Does off-heap memory necessarily imply calling C/JNI functions?
2. Why does `Arena.ofConfined().allocate(...)` not necessarily require `--enable-native-access`?
3. Name at least three current restricted operations related to FFM/JNI.
4. If `com.example.bridge` calls `SymbolLookup.libraryLookup`, why don't you simply grant permission to `java.base`?
5. What is the difference between `--enable-native-access=ALL-UNNAMED` and granting to a named module?
6. Does `--illegal-native-access=warn` reject the operation immediately? What about `deny`?
7. Why does running successfully under default `warn` not prove an application is ready for future policies?
8. What does `Module.isNativeAccessEnabled()` reflect, and what does it not reflect?
9. What is the difference between `System.load` and `System.loadLibrary`?
10. Why does `SymbolLookup.loaderLookup()` not necessarily see libraries loaded solely via `libraryLookup`?
11. When creating an FFM downcall, why can't Java automatically verify that the function descriptor matches the real C ABI?
12. Why cannot `libmathbridge.so` be used as-is on Windows even though the Java JAR is identical?
13. Why can the sizes of C `long` and Java `long` break a binding?
14. How do `Arena.ofConfined` and `Arena.ofShared` differ in thread ownership?
15. Why is `try`-with-resources insufficient if native code retains a pointer and the arena closes too early?
16. Does placing a `.dll` inside a JAR guarantee `System.loadLibrary` will find it?
17. Does `jpackage` automatically build cross-platform native binaries from a single build?
18. What does `jnativescan` help identify, and what limits require runtime tests to compensate?
19. Why must you never load a library from an arbitrary path supplied by an HTTP request?
20. If an older JNI library emits warnings, must it be rewritten in FFM immediately?
21. Beyond `--enable-native-access`, what three deployment conditions are needed for an FFM application to run on a new host?

## 19. Official References for Java SE 27

- [Oracle Java SE 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): restricted FFM methods, granting module permissions, and illegal native access policies.
- [Oracle Java SE 27 — Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html): current FFM guide, native linker, segments, and arenas.
- [Java SE 27 API — Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): confined/shared/auto/global, lifetimes, and thread ownership.
- [Java SE 27 API — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): memory access, bounds, and scope.
- [Java SE 27 API — SymbolLookup](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SymbolLookup.html): libraryLookup and loaderLookup, symbols, and lifetime management.
- [Java SE 27 API — Linker](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): downcalls, ABI, function descriptors, canonical layouts, and upcalls.
- [Java SE 27 API — Module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): `isNativeAccessEnabled()` and module identity.
- [Java SE 27 API — System](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html): `load`, `loadLibrary`, and `mapLibraryName`.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-native-access`, `--illegal-native-access`, and launcher options.
- [Java SE 27 — jnativescan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): scanning native usage in JARs/module graphs.
- [Java SE 27 — jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): app-image, runtime/launcher, and platform packaging.
- [Java SE 27 — jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): building runtime images for named modules.
- [Oracle Java SE 27 Migration Guide — Restrictions on Accessing Native Code](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): JNI/FFM restriction changes and migration steps.
- [Java SE 27 — JNI Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/intro.html): JNI remains supported, conventions, and integrity risks.

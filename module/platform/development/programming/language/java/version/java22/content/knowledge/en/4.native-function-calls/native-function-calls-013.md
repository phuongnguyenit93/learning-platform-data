# Checking Portability, Packaging Libraries, and Choosing FFM per JNI Integration Point

## Calling Native Functions in Modern Java

Module `JAVA_VERSION_JAVA22` covers features introduced in Java 22 that remain useful in modern Java. The Foreign Function & Memory (FFM) API was finalized in JDK 22 and has been a standard API since. FFM allows Java to directly call functions using the native ABI and access off-heap memory through types such as `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MemorySegment`, and `Arena`.

FFM is the preferred choice when calling a native function with a suitable C interface. However, JNI remains a supported interface and continues to be necessary for integrations that depend directly on the JVM, such as native code deeply manipulating Java objects or a native application embedding the JVM. Therefore, when upgrading a system that uses JNI, evaluate each integration point individually to decide whether to keep JNI, migrate to FFM, or combine both.

Crucially, FFM does not make native libraries platform-independent. Java bytecode can run across multiple operating systems, but native library files are still compiled for a specific operating system, CPU architecture, and ABI.

## 1. Understanding Native Library Portability Properly

A native library is typically distributed as a shared library:

| Platform | Common Format | Architecture Examples |
| --- | --- | --- |
| Linux | `.so` | x86-64, AArch64 |
| Windows | `.dll` | x64, ARM64 |
| macOS | `.dylib` or framework | Intel x86-64, Apple Silicon ARM64 |

These are common formats, not a sufficient rule to determine every compatibility case. An `.so` file compiled for Linux/AArch64 cannot be loaded on Windows/x64. Even two libraries that are both Linux/x86-64 may be incompatible if they depend on different ABIs or runtimes.

When checking portability, determine at least the following factors:

- **Operating system and CPU architecture:** Linux, Windows, macOS; x86-64 or ARM64.
- **ABI and calling convention:** rules for passing parameters, return types, data alignment, symbol names, and platform linking rules.
- **Native runtime:** glibc or musl version on Linux, required C/C++ runtime on Windows, or system libraries that a `.dylib` depends on in macOS.
- **Data types and structures:** sizes of `long`, `size_t`, pointers, alignment, padding, byte order, and string representation.
- **Exported symbols:** functions to be called must have names and export visibility that Java can look up.
- **Transitive dependencies:** a native library may require additional shared libraries when loaded.

For example, C `long` is 8 bytes on many Linux/x64 ABIs but 4 bytes on Windows/x64. Thus, you cannot simply look at the type name and map C `long` to Java `long` across every OS. With FFM, obtain C type layouts from `Linker.nativeLinker().canonicalLayouts()` when you need to describe the running ABI accurately.

A single JAR containing Java classes can still be shared across multiple platforms, while accompanying native libraries need corresponding variants for each target. Artifacts can be organized by classifiers such as `linux-x86_64`, `linux-aarch64`, `windows-x86_64`, `macos-aarch64`, and `macos-x86_64`. The application selects the right variant at runtime or packages each variant into separate installers.

## 2. Designing a Stable Native Interface Before Packaging

FFM reduces the need to write JNI glue classes for simple C functions, but it still requires a stable native interface. If a library is written in C++, create a thin C interface layer rather than trying to directly call C++ symbols with mangled names or complex data types.

A suitable C interface typically has these traits:

- Exports functions with stable names, using `extern "C"` when compiled with C++.
- Uses fixed-width types like `int32_t`, `uint64_t` when the protocol requires fixed bit widths.
- Passes strings using an explicit convention, such as NUL-terminated UTF-8 or pointer-plus-length pairs.
- Clearly specifies which side allocates and frees memory; provides corresponding `create`/`destroy` or `allocate`/`free` functions when needed.
- Never lets C++ exceptions cross the C ABI boundary. Translates errors into status codes or well-defined result structs.
- Defines ABI versioning and compatibility checks when the library can be updated independently of the Java application.

Example of a C function with a stable interface:

```c
#include <stdint.h>

#if defined(_WIN32)
    #define API __declspec(dllexport)
#else
    #define API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

API int32_t native_add(int32_t left, int32_t right) {
    return left + right;
}

#ifdef __cplusplus
}
#endif
```

This function takes no Java objects, requires no `JNIEnv*`, and uses two 32-bit integers. This is the type of interface suitable for direct FFM linking. For more complex functions, accurately describe pointers, struct layouts, memory ownership rules, and calling conventions in `FunctionDescriptor` and the corresponding `MemoryLayout`s.

## 3. Loading Libraries and Looking Up Symbols with FFM or JNI

The two APIs load libraries and look up symbols differently.

### Loading Directly with FFM

`SymbolLookup.libraryLookup(Path, Arena)` loads a library from a path and creates a symbol lookup. The lookup's lifetime is bound to the passed `Arena`. When the arena closes, the library associated with the lookup may be unloaded; therefore, do not use symbols or method handles after the arena has closed.

Java example calling `native_add`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

static int add(Path libraryPath, int left, int right) throws Throwable {
    Linker linker = Linker.nativeLinker();

    try (Arena arena = Arena.ofConfined()) {
        SymbolLookup library = SymbolLookup.libraryLookup(libraryPath, arena);
        MemorySegment address = library.findOrThrow("native_add");

        MethodHandle add = linker.downcallHandle(
            address,
            FunctionDescriptor.of(
                ValueLayout.JAVA_INT,
                ValueLayout.JAVA_INT,
                ValueLayout.JAVA_INT
            )
        );

        return (int) add.invokeExact(left, right);
    }
}

// Example call: int result = add(Path.of("path-to-native-library"), 20, 22);
// result = 42
```

The example assumes the C function uses two parameters and a return value whose ABI representation corresponds to 32-bit integers. When using other C types or structs, obtain the right layouts from the native linker and describe the function signature accurately. The library path in the example must be replaced with the path to a binary suitable for the running platform.

### Loading Libraries with JNI

JNI typically loads libraries using `System.loadLibrary` or `System.load`:

```java
final class NativeBridge {
    static {
        System.loadLibrary("nativecore");
    }

    static native int calculate(int left, int right);
}
```

`System.loadLibrary("nativecore")` takes the logical library name, without prefixes, extensions, or platform paths. The JVM maps that name according to operating system conventions, such as `libnativecore.so` on Linux or `nativecore.dll` on Windows. `System.load(...)` takes an absolute path to the library file.

### Using FFM with Libraries Already Loaded by JNI

A library can contain both JNI functions and separately exported C functions. If the library was already loaded via `System.loadLibrary`, `SymbolLookup.loaderLookup()` can find symbols in libraries associated with the calling code's class loader:

```java
System.loadLibrary("nativecore");

SymbolLookup symbols = SymbolLookup.loaderLookup();
MemorySegment address = symbols.findOrThrow("native_add");
```

This is useful when migrating functions one by one to FFM while retaining JNI native methods that are still needed. However, JNI symbols such as `Java_package_Class_method` are entry points following JNI conventions; they cannot be treated like ordinary C functions with signature `int(int, int)`. FFM requires a function with a suitable C ABI and a `FunctionDescriptor` matching its actual signature.

If a library relies on `JNI_OnLoad` to register native methods or initialize JNI state, continue loading the library via `System.loadLibrary` so the JVM executes that lifecycle hook, and then use `loaderLookup()` for separately exported C symbols. Do not assume loading the library via `libraryLookup` replaces the JNI initialization workflow.

## 4. Packaging Libraries for Multiple Platforms

Packaging a Java application does not automatically compile or convert native libraries to other platforms. The release pipeline must build and test separate native binaries for every supported target.

An artifact structure can be organized as follows:

```text
application/
  app.jar
  native/
    linux-x86_64/
      libnativecore.so
    linux-aarch64/
      libnativecore.so
    windows-x86_64/
      nativecore.dll
    macos-aarch64/
      libnativecore.dylib
    macos-x86_64/
      libnativecore.dylib
```

At startup, the application identifies the supported target and selects the right binary. If native libraries are embedded in a JAR as resources, the application must extract them to a filesystem location before calling `libraryLookup(Path, arena)` or `System.load`. The extraction directory must have appropriate access permissions; never load an arbitrary binary from a directory where other users could replace it.

When packaging, pay attention to:

1. **Build per target:** compile native libraries for each operating system and architecture, using the right ABI and target runtime version.
2. **Package dependencies:** include or declare dependent native libraries in a manner appropriate for the operating system. Check both direct libraries and transitive dependencies.
3. **Binary routing:** explicitly define rules for selecting the library from OS and architecture; handle unsupported targets with clear error messages.
4. **Keep names and symbols consistent:** export the right symbols, maintain ABI compatibility across updates, and avoid unplanned library renames.
5. **Protect artifacts:** verify release provenance, signatures, or checksums of binaries; never load libraries from untrusted paths.
6. **Test in clean environments:** run on machines or images close to the user environment, without relying on libraries accidentally present on the build machine.

`jlink` creates custom runtime images containing the required JDK modules. `jpackage` builds installers or application images for the target platform. Both tools help package the runtime and Java application; the application's native libraries still need to be included in the artifact and placed where the OS loader can find them. `jpackage` bundles for multiple operating systems must be built on each respective target platform.

Example creating an application image on each corresponding build machine:

```bash
# Run on the corresponding Windows, macOS, or Linux build machine
jpackage --type app-image \
  --name NativeDemo \
  --input input \
  --main-jar app.jar
```

The command above illustrates creating an application image. It does not generate `.dll`, `.so`, or `.dylib` variants; the release pipeline must supply the appropriate native binaries and verify their load locations in the resulting image.

### Checking Dependencies and Architecture

In addition to checking filenames, verify that binaries actually have the right architecture and dependencies. Depending on the OS, you can use `file` and `readelf` on Linux, `otool -L` on macOS, or `dumpbin /DEPENDENTS` on Windows. These tools help detect binaries with the wrong architecture, missing runtimes, or missing shared libraries before packaging.

A release test matrix should have at least one row for each supported OS/CPU/ABI combination:

| Target | Native Binary | Checks to Perform |
| --- | --- | --- |
| Linux x86-64 | x86-64 `.so` | libc ABI, dependencies, symbols, and load permissions. |
| Linux AArch64 | AArch64 `.so` | ARM64 binary, libc ABI, and dependencies. |
| Windows x64 | x64 `.dll` | Exported symbols, C/C++ runtime, and dependent DLLs. |
| macOS Apple Silicon | ARM64 `.dylib` | ARM64 architecture, dependencies, and signing for distribution. |
| macOS Intel | x86-64 `.dylib` | x86-64 architecture, dependencies, and signing for distribution. |

Only list targets that the project genuinely supports. Never assume a binary runs on every Linux distribution simply because it is x86-64; glibc levels or system dependencies may still differ.

## 5. Choosing FFM vs. JNI per Integration Point

FFM and JNI solve the same problem of linking Java with native code, yet they have different programming models. You do not need to migrate an entire library just because one function can use FFM.

| Integration Need | Usually Appropriate Choice | Reason |
| --- | --- | --- |
| Calling C functions with simple, clear signatures | FFM | Can create a `MethodHandle` directly from a symbol and `FunctionDescriptor`, without writing native methods and JNI glue classes. |
| Accessing buffers, structs, or native memory | FFM | `MemorySegment`, `Arena`, `MemoryLayout`, and `VarHandle` provide a bounds- and lifetime-checked memory model. |
| Calling C APIs of an existing library | FFM | Can link directly if symbols are exported and the ABI is accurately described. |
| Library only provides JNI-convention entry points | Keep JNI or add a C ABI layer | JNI entry points expect `JNIEnv*` and JNI signatures; they are not standalone C functions to call with FFM. |
| Native code deeply manipulates Java objects, fields, methods, or exceptions | JNI is usually better suited | JNI provides `JNIEnv` and direct functions to access the JVM object model. |
| Native application creates and embeds a JVM | JNI Invocation API | This is the interface for native programs to launch or manage a JVM. |
| Calling back from native code into Java | FFM upcall or JNI | FFM provides upcall stubs for callbacks with supported signatures; JNI fits when callbacks need to interact with the JVM via `JNIEnv`. |
| Ecosystem or platform only supports JNI integration | Keep JNI | FFM support must be confirmed on the target runtime; do not assume all Java platforms have the same support level. |

FFM does not automatically replace every capability of JNI. Conversely, JNI does not need to be stripped out of parts that work stably and need direct JVM access. Evaluating per function or group of functions limits change scope and makes verification easier.

### What FFM Improves

- Eliminates declaring `native` methods and writing C/C++ glue classes just to forward calls to a simple C function.
- Allows describing native signatures with `FunctionDescriptor` and invoking them via `MethodHandle`.
- Allows describing data layouts with `MemoryLayout`, managing memory regions via `Arena` and `MemorySegment`.
- Allows using `SymbolLookup` to look up symbols from native libraries or libraries already loaded via JNI.
- Allows creating upcall stubs so native code can call a Java function with a matching signature.

Bounds and lifetime checks on `MemorySegment` reduce several common memory access bugs. However, FFM does not make native code completely safe: a C function can still dereference bad pointers, write past memory regions, or crash the JVM. Signatures, ABIs, memory ownership, and callback lifetimes must still be designed accurately.

### When to Keep JNI

Keep JNI when native code needs to use `JNIEnv` directly to create or inspect Java objects, call methods, access fields, manage global/local references, handle Java exceptions, or attach native threads to the JVM. The JNI Invocation API is also required when a native program must launch the JVM.

If an existing library only provides JNI functions, you can continue using them while adding a thin C ABI layer for new operations. Never invoke JNI entry points directly from FFM by guessing their signatures: those functions are designed to be called by the JVM with JNI-convention arguments.

## 6. Migrating Incrementally from JNI to FFM

A practical roadmap can be executed in the following steps:

1. **Inventory native call sites:** locate `native` declarations, `System.loadLibrary`, `System.load`, wrapper classes, libraries, and native dependencies. On modern JDKs, the `jnativescan` tool can scan the classpath or module path to locate JNI usage and restricted methods.
2. **Classify each function:** determine whether a function uses only the C ABI or requires `JNIEnv`, Java object manipulation, thread management, or JVM management. The former group is a candidate for migrating to FFM.
3. **Stabilize the C interface:** if the library only has a C++ API, JNI entry points, or hard-to-map data types, create a small C wrapper with exported symbols and explicit memory rules.
4. **Write FFM bindings:** describe signatures with `FunctionDescriptor`, find symbols with `SymbolLookup`, create downcall handles, and manage memory with `Arena`.
5. **Let both integration paths coexist:** keep JNI for functions still tied to the JVM while migrating suitable functions to FFM. If sharing a library already loaded via JNI, consider `SymbolLookup.loaderLookup()`.
6. **Test per target:** run tests with the exact binary, native runtime, and target architecture; test missing-library and missing-symbol cases as well.
7. **Monitor and remove redundant wrappers:** only remove JNI wrappers after all callers have migrated, tests pass, and no consumers depend on them.

A small change can start with a stateless computation function. Only afterward migrate APIs taking structs, strings, buffers, or callbacks. For complex APIs, split the work into small steps to easily verify layouts and memory ownership.

## 7. Native Access in Modern JDKs

FFM has restricted methods because loading libraries, creating function links, and working with native pointers can affect JVM integrity. On JDK 22, the runtime warns when code calls restricted methods without native access enabled; configure `--enable-native-access` for modules needing these methods to run without warnings.

Starting in JDK 24, JNI operations such as declaring `native` methods or calling `System.loadLibrary`, `System.load`, `Runtime.loadLibrary`, and `Runtime.load` are also subject to native access restrictions. Consequently, when upgrading the JDK, check both existing JNI and new FFM code.

For applications using named modules, you can enable native access selectively:

```bash
java --enable-native-access=com.example.nativebridge \
     --illegal-native-access=deny \
     -m com.example.app/com.example.app.Main
```

For applications running on the classpath:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -cp app.jar com.example.Main
```

`--enable-native-access` grants the specified module permission to perform native access. `ALL-UNNAMED` applies to code on the classpath; when possible, move the native bridge to a named module to narrow permissions. `--illegal-native-access=deny` on JDKs supporting this option helps detect ungranted native access operations during testing. Do not treat `warn` mode as confirmation that your configuration is ready for future JDKs.

When packaging, ensure the native access option is passed to the actual Java process, such as via launcher configuration, executable JAR manifest, or runtime image options. Do not add the option only to development run commands and forget the installer configuration.

## 8. Pre-Release Checklist

- [ ] Every native library has a binary matching each supported OS, CPU architecture, and ABI.
- [ ] Symbols are exported and C signatures match `FunctionDescriptor` or JNI declarations.
- [ ] Sizes, alignment, struct layouts, byte order, and string rules have been verified.
- [ ] Required native dependencies and C/C++ runtimes are bundled or explicitly documented.
- [ ] Library load locations are deterministic, have appropriate permissions, and prevent unauthorized binary replacement.
- [ ] Lifetimes of `Arena`, `MemorySegment`, symbols, and callbacks never exceed their valid scopes.
- [ ] Modules needing native access have permission enabled; `--illegal-native-access=deny` has been tested on supported JDKs.
- [ ] Tests have run on clean machines or images for every release target.
- [ ] Remaining JNI paths have documented reasons for continued use and maintenance plans.

## Conclusion

The portability of a native integration depends on the ABI and distributed binaries, not just Java bytecode. Design a stable C interface, build and package libraries per target, verify dependencies and symbols, and choose FFM for functions with suitable ABIs. Keep JNI for parts requiring direct JVM access or depending on JNI conventions. Migrating integration point by integration point lets you leverage FFM while keeping compatibility and release risks under control.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472)
- [Java SE 27 — java.lang.foreign](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html)
- [Java SE 27 — SymbolLookup](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SymbolLookup.html)
- [Java SE 27 — JNI Introduction](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/intro.html)
- [Java SE 27 — JNI Design Overview](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/design.html)
- [Java SE 27 — JNI Invocation API](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/invocation.html)
- [Java SE 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
- [Java SE 26 — jpackage Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)

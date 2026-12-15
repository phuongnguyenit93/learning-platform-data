# Packaging Native Libraries for the Right OS, Architecture, and Loading Mechanism

## 1. Why Must Native Libraries Be Packaged Separately per Platform?

Java applications can call C, C++, or machine code via the Java Native Interface (JNI). JNI is useful when using system libraries, devices, codecs, algorithms, or existing native dependencies. However, native files are not portable like JARs: they are compiled for a specific operating system, CPU architecture, and ABI.

A DLL built for Windows x64 cannot be loaded directly on Linux x64. Similarly, a Linux library linked against glibc may fail to run on musl environments; a macOS x86_64 binary does not natively run as an arm64 binary.

When creating a runtime/application image, check four layers:

1. **Operating system:** Windows, Linux, or macOS.
2. **CPU and JVM architecture:** x86_64/AMD64, AArch64/ARM64, or another supported architecture.
3. **ABI and dependent libraries:** Windows runtime, glibc/musl, macOS deployment target, C/C++ runtime, and other shared libraries.
4. **Loading mechanism:** library name, search path, class loader, native access permissions, and launcher configuration.

`jlink` builds a Java runtime from modules; it does not compile, convert, or automatically locate your application's native binaries. `jpackage` can place native libraries into the application payload, but the application must still load the right file and the operating system must find that file's native dependencies.

## 2. Building a Binary Matrix by OS and Architecture

Do not place a single binary into every release package. Build and store separate artifacts for each supported target:

| Target | Typical filename | Points to verify |
| --- | --- | --- |
| Windows x86_64 | `codec.dll` | PE architecture, MSVC runtime, dependent DLLs |
| Windows ARM64 | `codec.dll` | ARM64 binary, runtime and dependencies matching architecture |
| Linux x86_64 | `libcodec.so` | ELF x86-64, glibc/musl, and SONAME dependencies |
| Linux AArch64 | `libcodec.so` | ELF AArch64, ABI, and native dependencies |
| macOS x86_64 | `libcodec.dylib` | Mach-O x86_64, deployment target, and install name |
| macOS Apple Silicon | `libcodec.dylib` | Mach-O arm64 or universal binary, code signing |

A directory structure you can use in a repository or artifact staging area:

~~~text
native/
  windows-x86_64/
    codec.dll
  windows-aarch64/
    codec.dll
  linux-x86_64/
    libcodec.so
  linux-aarch64/
    libcodec.so
  macos-x86_64/
    libcodec.dylib
  macos-aarch64/
    libcodec.dylib
~~~

Keep only the targets the product actually supports. Architecture names returned by the JVM can be `amd64`, `x86_64`, `aarch64`, or `arm64`; normalize aliases into consistent artifact keys in your build/release pipeline.

You can read runtime properties to select the variant:

~~~java
String osName = System.getProperty("os.name")
        .toLowerCase(java.util.Locale.ROOT);
String archName = System.getProperty("os.arch")
        .toLowerCase(java.util.Locale.ROOT);

System.out.println("OS: " + osName);
System.out.println("JVM architecture: " + archName);
~~~

`os.arch` describes the architecture of the running JVM, not necessarily the physical hardware architecture if the JVM runs through a compatibility layer. Distribute binaries matching the actual JVM and do not infer solely from the machine name. If the target is not in the built and tested matrix, fail with a clear message rather than picking an arbitrary library.

## 3. ABI and Native Dependency Differences by Operating System

### Windows

- The DLL must match the JVM process architecture.
- Dependent DLLs, such as the Visual C++ runtime, must be present on the machine or distributed per application policy.
- The Windows loader has its own DLL search order; finding the primary DLL does not guarantee its dependent DLLs are found.
- Do not place untrusted libraries in search directories writable by other applications.

### Linux

- Verify ELF format, architecture, SONAME, and shared libraries needed by the binary.
- Determine whether the binary was built for glibc or musl. Do not assume a glibc binary runs on Alpine/musl.
- Choose a glibc baseline compatible with supported Linux distributions.
- RPATH/RUNPATH, `$ORIGIN`, dynamic linker cache, and `LD_LIBRARY_PATH` affect dependency resolution.

### macOS

- Verify Mach-O architecture, minimum deployment target, and the dylib's install name.
- Apple Silicon and Intel require matching binaries; a universal binary can hold multiple slices but must still be verified with macOS tools.
- Native libraries inside an app bundle must follow code signing, hardened runtime, and notarization processes suited to the distribution method.
- `DYLD_LIBRARY_PATH` may be restricted by macOS security protections; do not rely on it as a universal packaging solution.

The ABI is part of the deployment contract. Building successfully on a development machine does not prove a binary runs on every machine with the same OS and architecture.

## 4. Declaring Native Methods and Loading Libraries via JNI

Example Java class calling a native function:

~~~java
package com.example.nativecodec;

public final class NativeCodec {
    static {
        System.loadLibrary("codec");
    }

    private NativeCodec() {
    }

    public static native int version();
}
~~~

`System.loadLibrary("codec")` takes the **logical name** of the library. Do not pass platform prefixes, extensions, or paths. The JVM maps this name per operating system, for example:

| Platform | Typical mapped name |
| --- | --- |
| Windows | `codec.dll` |
| Linux | `libcodec.so` |
| macOS | `libcodec.dylib` |

You can inspect the mapped name via:

~~~java
System.out.println(System.mapLibraryName("codec"));
~~~

`System.loadLibrary` locates the library using the JVM/class loader native library search path. Meanwhile, `System.load` takes an absolute path to the native file:

~~~java
System.load("C:\\Program Files\\NativeApp\\native\\codec.dll");
~~~

The path above illustrates Windows. When using `System.load`, construct a platform-appropriate path and pass an absolute path; do not pass a relative filename.

## 5. Generating JNI Headers and Building Native Binaries

Modern JDKs use the `javac -h` option to generate JNI headers from `native` declarations. Do not use the old `javah` tool that was removed from the JDK.

Compile the Java class and generate the header:

~~~powershell
javac -h build\include -d build\classes src\com\example\nativecodec\NativeCodec.java
~~~

The generated header describes the native function signature. For `public static native int version()`, the corresponding C declaration looks like:

~~~c
#include <jni.h>
#include "com_example_nativecodec_NativeCodec.h"

JNIEXPORT jint JNICALL
Java_com_example_nativecodec_NativeCodec_version(JNIEnv *env, jclass type) {
    return 1;
}
~~~

Always take the exact symbol name from the header generated by `javac -h`, especially when package names, overloads, or method signatures change.

Compile C/C++ into a shared library using the native toolchain for each target. For example on Linux:

~~~bash
cc -fPIC -shared \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -Ibuild/include \
  src/nativecodec.c \
  -o build/native/linux-x86_64/libcodec.so
~~~

Include paths and compiler flags vary by JDK, OS, and toolchain. Windows uses headers in `include/win32` with an appropriate compiler; macOS uses headers in `include/darwin`. Build separately for each target or use a properly configured and tested cross-compiler.

Do not release the build machine's native binary for a different architecture. In CI, produce artifacts across an OS/CPU matrix and attach build metadata so the compiler, ABI, dependencies, and target of each file are known.

## 6. Including Native Libraries in an Application Image with jpackage

The application's native libraries must reside in the application payload or be installed via a dedicated mechanism. For a classpath application, the `--input` directory can contain JARs and a native directory:

~~~text
input/
  app.jar
  native/
    windows-x86_64/
      codec.dll
~~~

Packaging on Windows x64:

~~~powershell
jpackage --type app-image --name NativeApp --input input --main-jar app.jar --main-class com.example.app.Main --java-options '--java.library.path=$APPDIR/native/windows-x86_64' --dest dist
~~~

`jpackage` includes files from the input directory into the application image. `$APPDIR` is a token expanded at runtime by `jpackage`'s launcher to the directory containing the application payload. The example packages only the Windows x64 variant; Linux/macOS pipelines must select their matching native directory.

For a modular application, you can add the native directory to the application payload via `--app-content`:

~~~powershell
jpackage --type app-image --name NativeApp --module-path mods --module com.example.app/com.example.app.Main --app-content native --java-options '--java.library.path=$APPDIR/native/windows-x86_64' --dest dist
~~~

Verify that the `native` directory is placed at the exact location referenced by the launcher option. Inspect the application image after packaging rather than assuming staging paths and installation paths are identical.

When building an app bundle on macOS, check `--app-content` layout requirements: additional content must reside in the Resources directory or a valid location inside Contents so the bundle can be properly signed and notarized.

`jlink` only builds the Java runtime. Do not place application native libraries into `jmods` or treat `--add-modules` as a way to package DLL/SO/DYLIB files. `jpackage --input` and `--app-content` are the mechanisms for putting application files into the payload.

## 7. Loading Native Libraries from the Application Image Directory

When using `System.loadLibrary`, you can configure the native directory via `java.library.path` at JVM startup. With a launcher generated by `jpackage`, `$APPDIR` lets you reference the payload location without hard-coding installation paths:

~~~powershell
jpackage --type app-image --name NativeApp --input input --main-jar app.jar --java-options '--java.library.path=$APPDIR/native/windows-x86_64' --dest dist
~~~

Then Java code can use:

~~~java
static {
    System.loadLibrary("codec");
}
~~~

Set `java.library.path` at JVM startup. Do not rely on modifying `System.setProperty("java.library.path", ...)` after the JVM has already initialized to reconfigure the native library search path.

If you need to pick a specific file based on application configuration, you can use `System.load` with the absolute path to the resolved binary:

~~~java
Path nativeFile = appNativeDirectory.resolve(
        System.mapLibraryName("codec"));
System.load(nativeFile.toAbsolutePath().toString());
~~~

`appNativeDirectory` must be resolved from the application's install/payload directory in a way appropriate to the launcher and OS. Do not accept arbitrary library paths from untrusted input.

## 8. When Native Libraries Are Packaged Inside a JAR

The JVM does not load DLL/SO/DYLIB files directly from a resource stream inside a JAR. If you choose to store binaries per target inside a JAR, you must:

1. Select the resource path based on OS and JVM architecture.
2. Read the resource via `getResourceAsStream`.
3. Write the file to a private temporary directory with appropriate permissions.
4. Call `System.load` with the absolute path of the extracted file.
5. Ensure any native dependencies of the primary file are also found by the OS.

Example extraction code:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public final class NativeResourceLoader {
    private NativeResourceLoader() {
    }

    public static void load(String resourcePath, String libraryName)
            throws Exception {
        String mappedName = System.mapLibraryName(libraryName);
        Path directory = Files.createTempDirectory("native-app-");
        Path library = directory.resolve(mappedName);

        try (InputStream input =
                     NativeResourceLoader.class.getResourceAsStream(resourcePath)) {
            if (input == null) {
                throw new IllegalStateException(
                        "Native resource not found: " + resourcePath);
            }
            Files.copy(input, library, StandardCopyOption.REPLACE_EXISTING);
        }

        System.load(library.toAbsolutePath().toString());
    }
}
~~~

Example calling the loader with a resource path chosen from a list of supported targets:

~~~java
NativeResourceLoader.load(
        "/native/windows-x86_64/codec.dll",
        "codec");
~~~

This is a Windows x64 example. Each target must have a resource with the right filename and format. The temporary directory must be protected so other users cannot replace the binary before it is loaded. For libraries with accompanying native dependencies, configure dependency search paths per OS rules; extracting only the primary file may not suffice.

## 9. Distinguishing Java Library Path from OS Dependency Paths

`java.library.path` helps the JVM locate the **primary library** when calling `System.loadLibrary`. Once the primary library is found, the operating system's dynamic loader proceeds to locate the libraries it depends on.

| Platform | Mechanisms typically involved with native dependencies |
| --- | --- |
| Windows | Windows DLL search order, application directory, system directories, and safe DLL directory APIs |
| Linux | ELF RPATH/RUNPATH, SONAME, loader cache, and `LD_LIBRARY_PATH` |
| macOS | `install_name`, `@rpath`, `@loader_path`, `@executable_path`, and OS security protections |

Therefore, adding a directory to `java.library.path` does not automatically fix missing secondary dependency errors. Design native binaries with proper dependency paths at build time and verify on target machines.

Adding directories writable by untrusted users to the native search path is not recommended. Loading native code means executing machine code with the privileges of the Java process.

## 10. Native Access Restrictions in Modern JDKs

Starting in JDK 24, JNI operations are subject to native access restrictions. Affected cases include:

- Calling `System.loadLibrary`, `System.load`, `Runtime.loadLibrary`, or `Runtime.load`.
- Declaring `native` methods.

If the module performing these operations has not been granted native access, modern JDKs emit warnings by default. The application must explicitly declare modules permitted to access native code using the `--enable-native-access` launcher option.

For a modular application:

~~~powershell
jpackage --type app-image --name NativeApp --module-path mods --module com.example.app/com.example.app.Main --app-content native --java-options '--enable-native-access=com.example.app' --dest dist
~~~

If a separate module `com.example.nativecodec` contains the library-loading calls or `native` method declarations, grant access to that module rather than granting it only to the main module:

~~~text
--enable-native-access=com.example.app,com.example.nativecodec
~~~

For a classpath application, use `ALL-UNNAMED`:

~~~powershell
jpackage --type app-image --name NativeApp --input input --main-jar app.jar --java-options '--enable-native-access=ALL-UNNAMED' --dest dist
~~~

Grant permission only to modules that actually need JNI. Do not enable `ALL-UNNAMED` for a modular application if you can grant access precisely by module name. Native access does not verify whether a binary has the right ABI or is safe; it only confirms the application is permitted to perform restricted native operations.

JDK 16 did not yet enforce native access restrictions like JDK 24+. If an application was developed starting in Java 16 yet runs on a newer JDK, check and configure native access permissions for the target runtime.

## 11. Scanning and Verifying Native Dependencies

Modern JDKs provide `jnativescan` to scan JARs/module paths and detect usage of native functionality, including calls to restricted methods and declarations of `native` methods.

Example scanning a classpath application:

~~~powershell
jnativescan --class-path "input\app.jar;input\lib\*"
~~~

For a modular application:

~~~powershell
jnativescan --module-path "mods;lib-modules" --add-modules com.example.app
~~~

To print the list of modules needing native access:

~~~powershell
jnativescan --module-path "mods;lib-modules" --add-modules com.example.app --print-native-access
~~~

`jnativescan` analyzes bytecode; it does not verify that the actual native binary matches the OS/CPU, ABI, or dependencies. Combine static scanning with native binary inspection and integration tests.

Common binary inspection tools:

| Platform | Inspection command | Goal |
| --- | --- | --- |
| Windows | `dumpbin /headers codec.dll` | Check PE machine/architecture |
| Windows | `dumpbin /dependents codec.dll` | View DLL dependencies |
| Linux | `file libcodec.so` | Identify format and architecture |
| Linux | `readelf -h libcodec.so` | Check ELF class and machine |
| Linux | `readelf -d libcodec.so` | Check NEEDED, RPATH, and RUNPATH |
| macOS | `file libcodec.dylib` | Check Mach-O architecture |
| macOS | `otool -L libcodec.dylib` | View install name and dependencies |
| macOS | `lipo -info libcodec.dylib` | Check slices of a universal binary |

Run inspection tools only on trusted binaries. When checking dependencies on Linux, prefer `readelf` to inspect metadata; do not execute an untrusted library merely to see whether it loads.

## 12. Class Loaders and Native Library Lifecycle

The JVM manages native libraries per class loader. A JNI native library cannot be loaded simultaneously into multiple different class loaders; if the same file is loaded in another class loader, the JVM can throw `UnsatisfiedLinkError`.

This frequently arises in plugin applications, application servers, or multi-classloader environments:

- Place library loading in a shared class loader if multiple modules/classes need the same native code.
- Avoid having each plugin reload the same native library on its own.
- Control native library versions and filenames to avoid conflicts.
- Do not assume native library unloading occurs immediately when references to a class loader are dropped.

Native code may also hold global references, threads, or off-heap resources. Design a clear lifecycle and provide a resource-closing function if the library requires one.

## 13. Diagnosing Common Errors

| Error/symptom | Possible cause | What to check |
| --- | --- | --- |
| `UnsatisfiedLinkError: no ... in java.library.path` | JVM cannot find the primary library | Check `loadLibrary` name, `java.library.path`, and launcher |
| `Can't load ... wrong ELF class` or bad image | Wrong architecture/bitness or invalid file format | Check with `file`, `readelf`, `dumpbin`, or `lipo` |
| `UnsatisfiedLinkError: ... symbol not found` | Missing JNI symbol or mismatched native method name/signature | Compare header from `javac -h` with exported symbols |
| Primary DLL/SO/DYLIB exists yet still fails to load | Missing secondary native dependency or incompatible ABI | Check `dumpbin /dependents`, `readelf -d`, `otool -L` |
| Native access warning on newer JDK | Module has not been granted native access | Add `--enable-native-access` for the module calling restricted operations |
| `IllegalCallerException` when loading native library | Native access not enabled per runtime policy | Check module calling `System.load*` and launcher options |
| `Native Library ... already loaded in another classloader` | Same JNI library loaded by multiple class loaders | Move loading to a shared class loader |
| Works on build machine but fails on client machine | Build machine has different native dependencies or runtime | Test on clean machine/container matching target |

Do not work around ABI errors by renaming files or adding arbitrary directories to the search path. Identify the exact binary, dependency, class loader, and launcher option causing the error.

## 14. Native Library Packaging Workflow

1. Identify the OS, JVM architecture, and ABI of each supported target.
2. Build separate native binaries with the appropriate toolchain; record compiler, runtime dependencies, and version.
3. Use `javac -h` to generate JNI headers, build the library, and verify symbols.
4. Place binaries in directories organized by OS/architecture or package as controlled resources.
5. Use `jpackage --input` or `--app-content` to place native files into the application payload.
6. Configure `java.library.path` using launcher tokens such as `$APPDIR`, or use `System.load` with an absolute path.
7. On JDK 24+, grant `--enable-native-access` to the exact modules or `ALL-UNNAMED` if running on the classpath.
8. Scan bytecode with `jnativescan` and inspect binaries with OS tools.
9. Test library loading and native features on a clean machine for each OS/CPU target.
10. On macOS, complete code signing/notarization; on Windows/Linux, verify native runtime dependencies and corresponding installation policies.

**Remember:** A native library is a platform-specific artifact tied to OS, architecture, and ABI. `jlink` does not package or convert application native libraries; `jpackage` only includes files in the application payload. Use `System.loadLibrary` with logical names or `System.load` with absolute paths, configure OS dependency loading, and grant native access on JDK 24 and later. Release only after testing on the exact runtime image and each target platform.

## 15. When Should You Consider the Foreign Function and Memory API?

JNI remains a stable and widely supported mechanism, especially when a library already has JNI bindings or needs to interact with existing native code. For new projects, consider the Foreign Function and Memory (FFM) API in the `java.lang.foreign` package.

The FFM API was finalized as a standard API in JDK 22. It allows Java to look up symbols in native libraries, describe function signatures using `FunctionDescriptor`, invoke functions via `Linker`, and manage native memory using `MemorySegment` and `Arena`. This avoids writing intermediate JNI glue layers and `native` method declarations for many C function calls.

Illustrative snippet calling a C function taking no parameters and returning an int:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

public class FfmNativeExample {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup library = SymbolLookup.libraryLookup(
                    Path.of("native", "libcodec.so"), arena);

            MemorySegment address =
                    library.find("codec_version").orElseThrow();

            MethodHandle version = linker.downcallHandle(
                    address,
                    FunctionDescriptor.of(ValueLayout.JAVA_INT));

            int nativeVersion = (int) version.invokeExact();
            System.out.println(nativeVersion);
        }
    }
}
~~~

The `libcodec.so` path illustrates Linux; Windows and macOS must choose the target's exact filename and binary. When using FFM, the library must still be distributed with the application or present at the configured path. FFM does not convert binaries across OS/CPU architectures and does not resolve OS ABI dependencies.

FFM is subject to native access restrictions. On modern JDKs, modules calling restricted FFM methods still need permission granted via `--enable-native-access`. Choose FFM when a new design needs to call foreign functions or manage native memory directly; continue using JNI when compatibility with existing libraries/bindings is the primary requirement.

## Official References

- [Java Native Interface Specification — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jni/index.html)
- [System API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html)
- [Runtime API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html)
- [JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472)
- [JEP 454: Foreign Function and Memory API](https://openjdk.org/jeps/454)
- [Foreign Function and Memory API — JDK 26](https://docs.oracle.com/en/java/javase/26/core/foreign-function-and-memory-api.html)
- [The jnativescan Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jnativescan.html)
- [The jpackage Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)

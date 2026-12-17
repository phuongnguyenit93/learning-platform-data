# Loading Native Libraries and Distinguishing java.library.path from Classpath

JNI (Java Native Interface) allows Java code to call functions implemented in native libraries, usually written in C or C++. The JVM must locate and load the library file matching the operating system and CPU architecture before native calls can execute. Two configurations commonly confused during this step are `java.library.path` and `classpath`.

`classpath` specifies where the Java runtime searches for application classes and resources. `java.library.path` is the native library search path that the JVM uses when handling `System.loadLibrary()`. A directory containing `.class` files may be on the classpath, yet that does not cause the JVM to find `.dll`, `.so`, or `.dylib` files in that directory. Conversely, adding a native library directory to `java.library.path` does not help the JVM find Java classes in that directory.

To load native libraries reliably, you need to understand logical library names, platform-specific name-to-file mapping rules, the differences between `System.loadLibrary()` and `System.load()`, how the operating system locates dependent libraries, and the relationship between class loaders and native libraries. This lesson progresses from basic configuration to a complete JNI example and a diagnostic workflow for `UnsatisfiedLinkError`.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of JNI and why an application needs to load native libraries.
2. Distinguish classpath, module path, and `java.library.path`.
3. Distinguish `System.loadLibrary()` from `System.load()`.
4. Understand how `System.mapLibraryName()` maps a logical name to a platform filename.
5. Configure native library paths at JVM startup.
6. Create, compile, and load a simple JNI library.
7. Distinguish between the JVM locating the primary library and the OS loader locating dependent libraries.
8. Identify common causes of `UnsatisfiedLinkError`.
9. Understand the relationship between native libraries and class loaders.
10. Build a verification workflow for safety, compatibility, and operation of native libraries.

## 1. JNI and Native Libraries in the JVM

### 1.1. JNI Is the Bridge Between Java and Native Code

Normal Java code runs inside the JVM using classes, objects, exceptions, and the garbage collector. Certain features need to call OS libraries or code already implemented in C/C++, such as:

- Integrating with native image, audio, or codec processing libraries.
- Calling OS APIs that lack a suitable Java abstraction.
- Integrating hardware devices or SDKs with a native interface.
- Reusing existing C/C++ libraries.
- Executing compute or I/O tasks through a native implementation.

JNI defines the interface for Java and native code to communicate. On the Java side, a method is declared with the `native` keyword. On the C/C++ side, the function is implemented according to JNI conventions, receiving parameters such as `JNIEnv*` and class/object handles.

Minimal example:

~~~java
public final class NativeMath {
    static {
        System.loadLibrary("native_math");
    }

    public static native int add(int left, int right);
}
~~~

The `native` declaration only informs the JVM that the method's implementation resides outside Java bytecode. For the method to be callable, the application must load the proper library and the library must provide a native implementation matching the class, method, and signature.

### 1.2. Native Libraries Are Platform-Specific Executable Binaries

A native library is typically a shared library or dynamic-link library:

| Platform | Filename Example |
|---|---|
| Linux | `libnative_math.so` |
| macOS | `libnative_math.dylib` |
| Windows | `native_math.dll` |

These are common naming conventions; exact naming rules, binary formats, and compatibility also depend on the toolchain and platform.

A native library must match the operating system and process architecture. A Linux ELF file cannot be loaded directly as a Windows DLL. Nor can 32-bit and 64-bit binaries be arbitrarily mixed in the same process.

### 1.3. Loading a Library Is Separate from Calling a Method

Conceptual flow:

~~~text
Java class is loaded
        |
        v
Static initializer or application code runs
        |
        v
System.loadLibrary("native_math")
        |
        v
JVM locates the native library file
        |
        v
OS dynamic loader loads binary and dependencies
        |
        v
JVM registers/resolves native implementation
        |
        v
Java invokes native method
~~~

You can load the library in a static initializer to ensure it is loaded before native methods are invoked. However, if the class is initialized in a complex class-loader environment, pay attention to which class loader owns the library and when loading occurs.

### 1.4. JNI Does Not Turn Native Code into Java Code

Once loaded, native code executes in the same process as the JVM. It is not managed by the garbage collector like Java objects and is not memory-safety-checked by the JVM like Java bytecode.

Bugs such as invalid address writes, use-after-free, or buffer overflows in C/C++ can corrupt the process or crash the JVM. JNI requires careful management of lifetimes, references, exceptions, and native resources.

## 2. What Is Classpath?

### 2.1. Classpath Specifies Where to Find Java Classes and Resources

Classpath is the list of directories and archives (typically JARs) that the Java launcher or class loaders use to find application classes and resources.

Example:

~~~bash
java -cp app/classes:lib/common.jar com.example.Main
~~~

On Windows, the path list separator is typically a semicolon:

~~~powershell
java -cp "app\classes;lib\common.jar" com.example.Main
~~~

Classpath can contain:

- Directories with package structure and `.class` files.
- JARs containing classes and resources.
- Multiple directories/JARs joined by the OS path separator.

Classpath is not a list of native library directories. Adding a directory containing `native_math.dll` to `-cp` does not cause `System.loadLibrary("native_math")` to automatically find that DLL.

### 2.2. Class Loaders Use Classpath

The application class loader typically locates classes from the classpath supplied to the Java launcher. Custom class loaders may fetch classes from JARs, the network, encrypted archives, or other sources.

When a class is not found, the application may encounter:

- `ClassNotFoundException` when code requests loading a class by name and the lookup fails.
- `NoClassDefFoundError` when the JVM needs a class that definition/initialization cannot provide.

This is the Java class lookup failure category. It is distinct from failing to locate a native library.

### 2.3. Module Path Is Also for Locating Java Code

Modular applications can use `--module-path` so the JVM locates modules and classes within modules. Module path still serves Java module/class resolution; it does not replace `java.library.path`.

Example:

~~~bash
java --module-path mods -m com.example.app/com.example.Main
~~~

If a modular application needs JNI, you must still ensure the native library is loaded via an appropriate native library mechanism.

## 3. What Is `java.library.path`?

### 3.1. Native Library Search Path

`java.library.path` is a system property typically initialized by the JVM to represent native library search directories. When an application calls:

~~~java
System.loadLibrary("native_math");
~~~

The JVM uses the logical name `native_math` to locate the corresponding library according to platform rules and the native library search path.

On HotSpot, the search path is set up at JVM startup from runtime and environment configuration sources. It can be explicitly configured using the system property:

~~~bash
java -Djava.library.path=./native -cp app/classes com.example.Main
~~~

For multiple directories, use the platform path separator:

- Linux/macOS: typically colon `:`.
- Windows: typically semicolon `;`.

Examples:

~~~bash
# Linux
java -Djava.library.path=./native:/opt/vendor/lib -cp app/classes com.example.Main
~~~

~~~powershell
# Windows
java -Djava.library.path=".\native;C:\vendor\lib" -cp "app\classes" com.example.Main
~~~

### 3.2. Inspecting the Active Value

You can print the property from within the application:

~~~java
System.out.println(System.getProperty("java.library.path"));
~~~

Or view properties at startup:

~~~bash
java -XshowSettings:properties -version
~~~

This value confirms what configuration the JVM received. It does not prove that all files in the path exist, match the architecture, or can load their dependencies.

### 3.3. Configure Before JVM Startup

Set `-Djava.library.path` on the command line or in the process launch configuration. Do not rely on calling `System.setProperty("java.library.path", ...)` after the JVM is already running to update the native search path. JVM internals may have already initialized or cached the search path earlier; mutating the property at runtime is not a reliable configuration mechanism.

If the application needs to select a library from a dynamic location, use `System.load()` with a resolved absolute path, or an appropriate class-loader/native-loading mechanism.

### 3.4. `java.library.path` Is Not the Operating System `PATH`

These two concepts may both participate in loading, but they have different roles:

- `java.library.path` helps the JVM locate the primary native library when handling `System.loadLibrary()`.
- `PATH` on Windows, `LD_LIBRARY_PATH` on Linux, or equivalent mechanisms on macOS may affect how the OS loader finds library dependencies, depending on the platform and security policies.
- RPATH/RUNPATH, install names, loader caches, and binary configuration can also determine where dependencies are searched.

Therefore, finding `libnative_math.so` does not guarantee a successful load if that file depends on another shared library that the OS loader cannot locate.

## 4. `System.loadLibrary()` and `System.load()`

### 4.1. `System.loadLibrary()` Takes a Logical Name

`System.loadLibrary(String libname)` accepts a logical library name, typically without the `lib` prefix and without a file extension.

Example:

~~~java
System.loadLibrary("native_math");
~~~

The JVM maps this name according to the platform to find the matching file. Typically:

| Platform | Logical Name | File Searched |
|---|---|---|
| Linux | `native_math` | `libnative_math.so` |
| macOS | `native_math` | `libnative_math.dylib` |
| Windows | `native_math` | `native_math.dll` |

Do not pass a literal filename such as `libnative_math.so` directly to `loadLibrary` unless that happens to be the logical name under a specific platform rule—normally that is wrong.

### 4.2. `System.mapLibraryName()`

You can ask the JVM to map a logical name to a platform filename:

~~~java
String mapped = System.mapLibraryName("native_math");
System.out.println(mapped);
~~~

The returned value depends on the OS/JVM. This API is useful when you need to inspect the filename the JVM expects.

### 4.3. `System.load()` Takes an Absolute Path

`System.load(String filename)` loads a library from an absolute file path:

~~~java
import java.nio.file.Path;

Path library = Path.of("native", System.mapLibraryName("native_math"))
                   .toAbsolutePath();

System.load(library.toString());
~~~

With `System.load()`, the application specifies the exact file. The path must be an absolute path. This approach is useful when the library sits alongside the application or is extracted into a dedicated versioned directory.

Do not confuse `System.load()` with adding a directory to the classpath. It loads a native binary by file path, not Java classes.

### 4.4. Comparison

| Criterion | `System.loadLibrary()` | `System.load()` |
|---|---|---|
| Input | Logical library name | Absolute path to file |
| OS name mapping | Performed by JVM | Application specifies exact file |
| Depends on `java.library.path` | Usually yes | Not used to find the primary file |
| Example | `loadLibrary("native_math")` | `load("/opt/app/lib/libnative_math.so")` |
| Best suited for | Configuring native path at startup | Application managing exact file locations |

Both require a compatible binary and dependencies that the OS loader can find.

## 5. Distinguishing the Three Path Types

| Configuration | Used to Find | Example |
|---|---|---|
| `-cp` / `-classpath` | Java classes and resources | `app/classes`, `lib/app.jar` |
| `--module-path` | Java modules | `mods/` |
| `-Djava.library.path` | Primary native library for `System.loadLibrary()` | `./native`, `C:\vendor\bin` |
| OS loader path/config | Native library dependencies | `PATH`, `LD_LIBRARY_PATH`, RPATH/RUNPATH |

For example, an application with the structure:

~~~text
my-app/
  app/
    classes/
      com/example/Main.class
  native/
    libnative_math.so
    libvendor_runtime.so
  lib/
    common.jar
~~~

Can be run with:

~~~bash
java \
  -Djava.library.path=./native \
  -cp "app/classes:lib/common.jar" \
  com.example.Main
~~~

Here:

- `app/classes` and `lib/common.jar` are used by the class loader to find Java code.
- `./native` is used by the JVM to locate the primary library when calling `System.loadLibrary()`.
- If `libnative_math.so` depends on `libvendor_runtime.so`, the OS loader must also locate that dependency under OS rules.

If only `-cp` is configured without `-Djava.library.path`, Java classes can still be found, but `System.loadLibrary()` may fail.

## 6. Complete JNI Example on Linux

The example below creates a Java class with a native method, generates the JNI header, compiles a shared library, and loads the library using `java.library.path`.

### 6.1. Project Structure

~~~text
jni-demo/
  src/
    org/example/NativeMath.java
  native/
    native_math.c
  out/
~~~

### 6.2. Write the Java Class

File `src/org/example/NativeMath.java`:

~~~java
package org.example;

public final class NativeMath {
    static {
        System.loadLibrary("native_math");
    }

    private NativeMath() {
    }

    public static native int add(int left, int right);

    public static void main(String[] args) {
        System.out.println("20 + 22 = " + add(20, 22));
    }
}
~~~

The static initializer loads the library before the class is first used. The native method `add` has no Java body; its implementation lives in C.

### 6.3. Generate the JNI Header

Set `JAVA_HOME` to point to the JDK in use and create the output directories:

~~~bash
mkdir -p out native
javac -h native -d out src/org/example/NativeMath.java
~~~

The `-h` option instructs `javac` to generate a header containing JNI declarations for native methods. The generated header file in `native` will typically be named:

~~~text
native/org_example_NativeMath.h
~~~

Using headers generated by the exact JDK building the project helps prevent writing the wrong JNI function name or signature.

### 6.4. Write the C Implementation

File `native/native_math.c`:

~~~c
#include "org_example_NativeMath.h"

JNIEXPORT jint JNICALL
Java_org_example_NativeMath_add(
    JNIEnv *env,
    jclass type,
    jint left,
    jint right
) {
    return left + right;
}
~~~

Because the native method is static, the second parameter is `jclass`. If the method were an instance method, the corresponding parameter would be `jobject`.

### 6.5. Compile the Shared Library

On Linux x86-64, use a compatible C compiler:

~~~bash
cc -fPIC -shared \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -Inative \
  -o native/libnative_math.so \
  native/native_math.c
~~~

`-fPIC` generates position-independent code; `-shared` produces a shared library. The JNI include directories provide headers such as `jni.h` and platform-specific headers.

On macOS, use the `darwin` platform header and an appropriate linker option such as `-dynamiclib` to produce a `.dylib`. On Windows, use a DLL-producing toolchain and the `win32` platform header. Exact compiler/linker flags depend on the toolchain, JDK, and architecture.

### 6.6. Run the Application

From the project root directory:

~~~bash
java \
  -Djava.library.path="$PWD/native" \
  -cp out \
  org.example.NativeMath
~~~

Expected output:

~~~text
20 + 22 = 42
~~~

If the JVM cannot find the primary native library file, it typically reports an `UnsatisfiedLinkError` with the library name or search path information.

## 7. OS Loader and Dependent Libraries

### 7.1. Finding the Primary Library Is Not Enough

A shared library can link against other shared libraries. For instance, `libnative_math.so` might depend on `libvendor_runtime.so`. The JVM finds the primary library via the native library search path, yet the OS loader must still resolve dependencies.

Therefore, loading can fail even when the primary file exists in the right directory.

### 7.2. Linux

On Linux, the dynamic linker/loader uses rules such as RPATH/RUNPATH, the loader cache, and environment variables like `LD_LIBRARY_PATH`. Exact search order depends on the binary, dynamic loader, and security modes.

You can inspect binary dependencies using appropriate system tools, for example:

~~~bash
ldd native/libnative_math.so
~~~

Only run dependency-analysis tools on trusted binaries. For untrusted binaries, prefer tools that read static metadata and use an isolated environment.

### 7.3. macOS

On macOS, the dynamic loader uses install names, rpaths, and library search tokens such as `@rpath`, `@loader_path`, and `@executable_path`. The `DYLD_LIBRARY_PATH` environment variable may be restricted or ignored in certain security contexts and launch methods.

You can inspect dependencies and install names with tools like `otool -L`.

### 7.4. Windows

On Windows, the DLL loader follows its own search rules, influenced by module location, system directories, application directories, `PATH`, and APIs that alter the DLL search order. Exact behavior also depends on the Windows version and how the process is launched.

If the primary DLL exists but a dependent DLL is missing from the appropriate search path, loading still fails. You can use PE/DLL dependency analysis tools and check the process's `PATH`.

### 7.5. Do Not Use a Single Path to Solve Every Dependency Layer

When troubleshooting errors, separate two questions:

1. Did the JVM find the primary native library file?
2. Did the OS loader find every dependency that file needs?

`java.library.path` mainly addresses the first question when using `System.loadLibrary()`. The second question must be resolved according to the operating system's loader rules.

## 8. Class Loaders and Native Libraries

### 8.1. Libraries Are Bound to a Class Loader

In the JVM's JNI model, a native library is loaded within a class loader context. Native methods belong to classes defined by a specific class loader; the JVM maintains this association to manage method resolution and library lifecycles.

A native library cannot be arbitrarily loaded repeatedly by multiple independent class loaders. If the same library file is already loaded by one class loader, attempting to load it from another class loader can trigger an `UnsatisfiedLinkError` stating that the library is already loaded in another class loader.

### 8.2. Why Do Server Applications Hit This Issue?

Server applications, plugin hosts, or containers may create multiple class loaders to isolate applications. If multiple applications attempt to load the same native library, library-ownership conflicts can occur.

Design options:

- Place the shared JNI layer in a shared parent class loader.
- Ensure only one class loader owns the native library.
- Use a Java service as a facade for modules needing native functions.
- Manage plugin lifecycles without assuming a library can be arbitrarily unloaded/reloaded.
- Avoid bundling duplicate copies of the same native library and loading them concurrently from different class loaders.

### 8.3. Native Library Unloading Differs from Regular Class Unloading

A class loader can become eligible for garbage collection when no strong references remain. However, whether the native library is unloaded depends on JVM rules, class loader state, and active native methods. You should not rely on dropping references to a class loader as a mechanism for immediate unloading.

If you need to update a native binary, prefer a process restart/redeploy workflow or appropriate versioned library names, rather than assuming you can replace a file currently loaded by a running process.

### 8.4. Custom Class Loaders

A custom class loader can override native library lookup via `findLibrary()` to return an appropriate native path. This API is meant for class loader implementations, must return a valid absolute path, and must comply with the JVM's library management rules.

Do not create a custom class loader just to fix a standard path configuration issue. Use `java.library.path` or `System.load()` first as appropriate.

## 9. Common Errors When Loading Native Libraries

### 9.1. Primary Library Not Found

Example error:

~~~text
java.lang.UnsatisfiedLinkError:
no native_math in java.library.path
~~~

Possible causes:

- Wrong logical name passed to `System.loadLibrary()`.
- Directory containing the binary is missing from the native search path.
- Incorrect platform prefix/suffix.
- Path contains spaces or special characters without proper command-line quoting.
- File lacks read permissions or is inaccessible.
- `-Djava.library.path` placed after the main class, causing it to be treated as an application argument instead of a JVM option.

How to verify:

1. Print `System.getProperty("java.library.path")`.
2. Check the expected filename via `System.mapLibraryName()`.
3. Confirm the file exists in the right directory.
4. Confirm JVM options appear before the main class name.
5. Test `System.load()` with an absolute path to distinguish primary-file lookup errors from loader/dependency errors.

### 9.2. Library Found, Missing Dependency

The error message typically mentions a missing dependent shared object or DLL. In that case:

- Verify the primary library exists.
- Inspect dependencies using the OS-appropriate tool.
- Check RPATH/RUNPATH, `PATH`, or loader configuration.
- Confirm the dependency matches the expected version and architecture.
- Check transitive dependencies, not only direct dependencies.

Adding the primary library's directory to `java.library.path` does not necessarily resolve the OS loader's dependency search.

### 9.3. Architecture or Binary Format Mismatch

Errors such as `wrong ELF class`, `bad CPU type`, or `not a valid Win32 application` usually indicate an incompatible binary:

- 64-bit JVM loading a 32-bit library.
- Binary built for a different CPU architecture.
- File is a static archive or object file rather than a shared library.
- Corrupted binary or incompatible format.

Verify the JVM and binary architectures with system tools before rebuilding.

### 9.4. Native Method Implementation Not Found

The library may load successfully, but calling a native method throws an error like:

~~~text
java.lang.UnsatisfiedLinkError:
' int org.example.NativeMath.add(int, int) '
~~~

Possible causes:

- JNI function name does not match package/class/method.
- Wrong signature or parameter types.
- Native header generated from a different Java source version.
- Native method renamed or overloaded without updating the C implementation.
- JNI registration via `RegisterNatives` declared an incorrect signature or function pointer.

Use `javac -h` to generate headers, compare function prototypes, and ensure the binary is built from the matching source and headers.

### 9.5. Library Already Loaded by Another Class Loader

The message may state that the native library is already loaded in another class loader. Check:

- Which plugin/application loaded the library first?
- Are multiple class loaders attempting to own the library?
- Can the native wrapper be placed in a shared parent class loader?
- Can native calls be centralized into a facade/service?

Do not attempt to reload the same binary from every plugin class loader.

### 9.6. Incorrect JVM Option Ordering

Correct:

~~~bash
java -Djava.library.path=./native -cp app/classes com.example.Main
~~~

Incorrect for configuring the JVM:

~~~bash
java -cp app/classes com.example.Main -Djava.library.path=./native
~~~

In the incorrect example, the string after the main class name is passed to the program as an application argument. The JVM does not apply it as a startup system property.

### 9.7. Errors Do Not Always Appear at Startup

If a library is only loaded inside the static initializer of a lazily used class, the application may start normally and fail only on the first request that triggers that class.

Therefore, smoke tests should actively exercise the native code path rather than only checking that the process starts.

## 10. Diagnostic Workflow for `UnsatisfiedLinkError`

### Step 1 — Classify the Error

Read the message to determine whether the error occurred while:

- Locating the primary library file.
- Loading the binary or its dependencies.
- Resolving a native method.
- Reloading the library from another class loader.

Do not treat every case as a classpath issue.

### Step 2 — Confirm JVM and OS Details

Collect:

- JDK vendor and version.
- JVM architecture and OS architecture.
- Exact command line.
- Class loader owning the native class.
- Native binary format, architecture, and dependencies.

### Step 3 — Inspect Both Search Paths Separately

Print:

~~~java
System.out.println("java.class.path = "
        + System.getProperty("java.class.path"));
System.out.println("java.library.path = "
        + System.getProperty("java.library.path"));
~~~

If using the module path, verify how the application is launched. Those two properties do not represent the entirety of class loading in modular or custom class loader apps, but they verify baseline configuration.

### Step 4 — Verify the Primary File

For `System.loadLibrary("native_math")`, check the mapped filename:

~~~java
System.out.println(System.mapLibraryName("native_math"));
~~~

Locate the exact file in the native search directories and check access permissions.

### Step 5 — Inspect OS Loader Dependencies

If the primary file exists, use platform tools to inspect dependencies:

- Linux: `ldd` or an appropriate ELF inspection tool.
- macOS: `otool -L`.
- Windows: PE/DLL dependency analysis tool.

Check both transitive dependencies and the actual loader search path.

### Step 6 — Check JNI Symbols and Signatures

If the library loads but the method fails to resolve:

- Regenerate the JNI header from current Java source.
- Compare package, class, method, and signature.
- Check static vs. instance method signature.
- Check overloads and `RegisterNatives` if used.
- Rebuild the library from matching source and JDK headers.

### Step 7 — Check Class Loader Ownership

If the message mentions the library is already loaded by another class loader, map the class loaders of the plugins/modules. Move library ownership into a single shared loader or design a native service facade.

### Step 8 — Verify in the Real Deployment Environment

Developer machines and production can differ in OS, architecture, container image, installation directory, and loader paths. Run a native smoke test inside the actual target image or host.

## 11. Packaging and Deploying Native Libraries

### 11.1. Separate Directory Layout

You can package Java artifacts and native artifacts in a structured layout:

~~~text
distribution/
  app.jar
  lib/
    common.jar
  native/
    linux-x86_64/
      libnative_math.so
    linux-aarch64/
      libnative_math.so
    windows-x86_64/
      native_math.dll
    macos-aarch64/
      libnative_math.dylib
~~~

Select only the platform-appropriate binary at deployment time. Do not place multiple files with the same name for different architectures in the same search path and rely on search order.

### 11.2. Configuration via Launcher/Service

Example shell launcher:

~~~bash
#!/usr/bin/env sh
APP_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec java \
  -Djava.library.path="$APP_DIR/native/linux-x86_64" \
  -cp "$APP_DIR/app.jar:$APP_DIR/lib/common.jar" \
  com.example.Main
~~~

On Windows, service wrappers or PowerShell scripts must configure path separators and path quoting properly.

### 11.3. Versioning Native Artifacts

Java artifacts and native libraries must be released compatibly. When changing JNI signatures, struct layouts, calling conventions, or native ABIs, build and deploy them together.

Record:

- Native library version.
- OS/CPU architecture.
- Compiler/toolchain.
- JDK/JNI headers used to build.
- Shared library dependencies.
- Artifact hash or provenance in the release pipeline.

### 11.4. Do Not Drop Binaries Arbitrarily into System Directories

Libraries should be distributed with the application or installed in a managed location with explicit permissions. Avoid relying on a native file that happens to exist on a developer's machine or in a poorly controlled global `PATH` directory.

## 12. Safety and Reliability of JNI

### 12.1. Native Code Runs with Process Privileges

A native library can read/write process memory, make OS calls, and interact with off-heap resources. If a library has bugs or is replaced by an untrusted binary, the entire process is affected.

Load libraries only from trusted sources and controlled paths. Do not take a native library name or path from user input and load it arbitrarily.

### 12.2. Managing JNI References

JNI distinguishes local references and global references. Local references are typically scoped to the native call/thread; global references must be freed with the appropriate API when no longer needed.

Retaining global references too long can prevent Java objects from being reclaimed and cause heap retention. Manage lifecycles explicitly.

### 12.3. Exceptions and Resource Lifecycles

Native code must check for pending Java exceptions after JNI calls that can throw. Do not arbitrarily invoke JNI functions while an exception is pending; return control to Java according to the proper contract.

For file descriptors, native allocations, mutexes, or OS handles, ensure clear cleanup paths, including when native operations fail.

### 12.4. Native Crashes and Diagnostics

Memory-safety bugs in native code can crash the process rather than throwing a Java exception. In that event, inspect HotSpot's fatal error log, core dump, and native stack alongside the matching source and build symbols.

JNI enables native integration, but expands the failure surface beyond bytecode checks and garbage collection. Keep the native surface small, validate inputs, and test on target platforms.

## 13. Pre-Release Checklist for JNI Libraries

- [ ] Java classes and native method signatures are synchronized.
- [ ] JNI headers are generated from current source using `javac -h`.
- [ ] Native binary matches the target OS and CPU architecture.
- [ ] Filename matches `System.mapLibraryName()` or absolute path is configured properly.
- [ ] `java.library.path` is placed before the main class name when using `System.loadLibrary()`.
- [ ] Classpath/module path contains only Java classes/modules.
- [ ] OS loader can locate all transitive dependencies.
- [ ] Read permissions and execution policies are properly configured.
- [ ] Library-owning class loader is clearly defined.
- [ ] Multiple plugins do not independently attempt to load the same native library.
- [ ] Smoke tests actively invoke native methods.
- [ ] Tests cover load failures, native method errors, and native resource cleanup.
- [ ] Artifacts are tagged with version, platform, and architecture.
- [ ] Native binaries come from trusted sources and are controlled in the pipeline.

## 14. Mistakes to Avoid

1. **Assuming classpath finds native libraries.** Classpath is for Java classes/resources; native libraries use a separate search path.
2. **Assuming `java.library.path` finds JARs.** It is for native libraries, not a substitute for classpath or module path.
3. **Assuming `PATH` and `java.library.path` are the same.** They belong to different loader layers and affect different resolution steps.
4. **Assuming `System.loadLibrary` takes a filename with an extension.** It typically takes a logical name without prefix/suffix.
5. **Assuming `System.load` takes a logical name.** It takes an absolute path to the native file.
6. **Assuming changing a system property at runtime always updates the native search path.** Configuration should be set at startup or use `System.load` with a specific path.
7. **Assuming that if the primary library file exists, loading will definitely succeed.** The OS loader must also find dependencies, and the binary must be compatible.
8. **Assuming native libraries are located identically across all OSes.** Dynamic loader rules differ across Linux, macOS, and Windows.
9. **Assuming the same native library can be loaded independently from every class loader.** JNI libraries have ownership tied to a class loader and can conflict on duplicate loads.
10. **Assuming class loading success proves native methods have implementations.** The library can load while JNI symbols/signatures are still mismatched.
11. **Assuming `UnsatisfiedLinkError` is always caused by a missing path.** It can also result from dependencies, architecture, symbols, or class loaders.
12. **Assuming native libraries are managed like Java objects.** Binaries run in the process and do not reside on the Java heap.
13. **Assuming dropping references to a class loader immediately unloads the library.** Unloading depends on JVM lifecycle and rules; immediacy is not guaranteed.
14. **Assuming a JAR containing a DLL is automatically extracted and loaded.** Applications need an explicit packaging/extraction/loading mechanism.
15. **Assuming a native crash can be caught like a Java exception.** Memory corruption can crash the JVM/process.
16. **Assuming a single binary works across all platforms.** Binaries must be built and distributed for each OS, architecture, and ABI.
17. **Assuming options placed after the main class name still act as JVM options.** JVM options must precede the main class name.
18. **Assuming a smoke test only needs to verify that the application starts.** You must actually invoke native methods to verify the entire load and linkage chain.

## Conclusion

`classpath` and `java.library.path` serve two different purposes. Classpath/module path helps the JVM find Java classes and modules; `java.library.path` helps the JVM find the primary native library when the application calls `System.loadLibrary()`. The OS loader then resolves dependent libraries according to platform-specific rules.

`System.loadLibrary("native_math")` uses a logical name and OS mapping rules. `System.load()` loads a file from an absolute path. When a library fails to load, classify the error: primary file not found, missing dependency, architecture/format mismatch, unresolved JNI symbol, or class-loader conflict.

In deployment, build native artifacts for the target OS/architecture, set search paths at startup, verify OS loader dependencies, and maintain clear single-class-loader ownership of the library. JNI code runs inside the JVM process, so control binary provenance, manage reference lifecycles and native resource cleanup, and run smoke tests in the real target environment.

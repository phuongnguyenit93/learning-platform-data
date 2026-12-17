# Native Method Mapping and Causes of UnsatisfiedLinkError

Java can call functions written in C, C++, or other native languages through the Java Native Interface (JNI). When a class declares a native method, the JVM must locate a matching implementation in a loaded native library. Resolving that implementation depends on the class name, method name, parameter signature, symbol export mechanism, library loading mechanism, and the class loader owning the library.

`UnsatisfiedLinkError` occurs when the JVM cannot satisfy a required native linkage. The error can happen while loading the library or while resolving the implementation for a native method. These two situations have different root causes and investigation paths. Simply adding a directory to `java.library.path` can fix a missing library file, but it will not fix a misnamed symbol, an incompatible ABI, or a missing native dependency.

This lesson belongs to the **JNI and native code** chapter of the `RUNTIME_JVM_RUNTIME` module. The content focuses on how the JVM maps Java methods to native functions, explicit method registration, and how to classify and diagnose `UnsatisfiedLinkError`.

## 1. Where Does JNI Sit in the Call Path?

JNI is the standard interface for Java code to interact with native code. It defines:

- How Java declares and invokes native methods.
- Java data types corresponding to JNI types.
- How native code accesses Java objects, fields, and methods.
- How references, exceptions, and thread states are managed.
- How libraries are loaded and implementations are registered.

Java example:

~~~java
package com.example;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public native int add(int left, int right);
}
~~~

The `add` method has no Java body. When code invokes `new NativeMath().add(2, 3)`, the JVM must find the native function linked to `com.example.NativeMath.add(int, int)`.

High-level call path:

~~~text
Java call site
     |
     v
Native method declaration
     |
     v
JVM native method resolution
     |
     +---- JNI symbol lookup
     |        or
     +---- RegisterNatives mapping
     |
     v
Exported function in shared library
     |
     v
Native implementation (C/C++)
~~~

The JVM does not infer C/C++ functions from source filenames. The native library must be built for the target platform, contain the matching symbol or registration, and be loadable by the dynamic linker along with its dependencies.

## 2. Declaring Native Methods and JNI Types

### 2.1 The `native` Keyword

A method is marked `native` and has no body:

~~~java
public native long checksum(byte[] data);
~~~

The method remains a member of the Java class. It has an access modifier, parameters, return type, and method descriptor like any other method. The difference is that its execution body resides in a native library.

A class can contain both regular Java methods and native methods. A static initializer typically loads the library before methods are called:

~~~java
public final class NativeCodec {
    static {
        System.loadLibrary("codec");
    }

    public native byte[] encode(byte[] input);
    public static native int nativeVersion();
}
~~~

If the library is not loaded or the implementation is not registered before the first call, the JVM will be unable to find the native method.

### 2.2 Java Types and JNI Types

JNI defines types matching Java primitive types:

| Java | JNI |
|---|---|
| `boolean` | `jboolean` |
| `byte` | `jbyte` |
| `char` | `jchar` |
| `short` | `jshort` |
| `int` | `jint` |
| `long` | `jlong` |
| `float` | `jfloat` |
| `double` | `jdouble` |
| `void` | `void` |
| `Object`/reference | `jobject` or specialized reference types |

Types such as `jstring`, `jarray`, `jbyteArray`, `jclass`, and `jthrowable` are JNI reference types. Do not assume they are direct pointers to internal Java object structures. JNI manages reference handles and requires native code to use the JNI API to operate on them.

### 2.3 Instance Methods vs. Static Methods

For an instance native method, the JNI function receives a `jobject` representing the receiver:

~~~c
JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint left,
                                jint right) {
    return left + right;
}
~~~

For a static native method, the second parameter is a `jclass`:

~~~java
public static native int nativeVersion();
~~~

~~~c
JNIEXPORT jint JNICALL
Java_com_example_NativeCodec_nativeVersion(JNIEnv *env,
                                           jclass declaringClass) {
    return 1;
}
~~~

The first parameter `JNIEnv *env` provides JNI functions to access objects, create strings, call methods, manage references, and handle exceptions. The second parameter is either the receiver object or the declaring class, depending on whether the method is an instance or static method.

### 2.4 Export Conventions of JNI Functions

A conventional JNI function typically uses:

- `JNIEXPORT` to export the symbol properly on the platform.
- `JNICALL` to apply the calling convention defined by JNI.
- The matching JNI return type.
- A function name resolved by the VM or explicitly registered.
- `JNIEnv *` and `jobject`/`jclass` parameters preceding the Java parameters.

If writing the implementation in C++, you must prevent C++ name mangling on standard-named JNI symbols. The common approach is wrapping prototypes in `extern "C"` or compiling the JNI entry point file under C linkage rules:

~~~cpp
extern "C" {
JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint left,
                                jint right) {
    return left + right;
}
}
~~~

If the compiler exports a C++-mangled symbol name, the JVM may fail to find the standard JNI symbol even though the function is present in the binary.

## 3. Method Descriptors and JNI Symbol Names

### 3.1 Descriptors Describe Method Signatures

The JVM uses descriptors inside class files to describe parameter and return types. Basic notations:

| Descriptor | Type |
|---|---|
| `Z` | `boolean` |
| `B` | `byte` |
| `C` | `char` |
| `S` | `short` |
| `I` | `int` |
| `J` | `long` |
| `F` | `float` |
| `D` | `double` |
| `V` | `void` (return type only) |
| `Lpkg/Type;` | Reference type |
| `[T` | Array of type `T` |

Examples:

~~~text
int add(int, int)
Descriptor: (II)I

long checksum(byte[])
Descriptor: ([B)J

String join(String, String)
Descriptor: (Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
~~~

Descriptors are essential when registering native methods via `RegisterNatives`, inspecting class files, or verifying overloads.

### 3.2 JNI Naming by Symbol Convention

With traditional symbol lookup, the native function name is formed as:

~~~text
Java_<escaped-class-name>_<escaped-method-name>
~~~

The class name uses the escaped binary name; `/` package separators are replaced with `_`. The method name is also escaped according to JNI rules.

For example, class `com.example.NativeMath`, method `add` produces a symbol name like:

~~~text
Java_com_example_NativeMath_add
~~~

Native symbol names do not always look identical to Java method names. Certain characters are escaped:

| Character in Name | JNI Escape Form |
|---|---|
| `/` | `_` |
| `_` | `_1` |
| `;` | `_2` |
| `[` | `_3` |
| Special Unicode character | `_0` followed by 4-digit hex code |

Therefore, you should not guess symbol names manually when class or method names contain underscores, Unicode characters, or complex package structures.

### 3.3 Overloaded Native Methods

If a class has multiple native methods with the same name but different parameters, the symbol name requires a long suffix encoding the parameter types to distinguish overloads. The suffix is generated from the escaped parameter descriptor; the return type is not used to distinguish overloads in Java.

Example:

~~~java
public native int parse(byte[] input);
public native int parse(String input);
~~~

The two methods named `parse` require long symbol names corresponding to their parameters. For the `String` parameter, the descriptor portion includes `Ljava/lang/String;`, escaped per JNI rules.

Do not construct symbol names manually from memory via string concatenation. Obtain exact names from headers generated by `javac -h` or by consulting the JNI specification.

### 3.4 Generating Headers with `javac -h`

`javac -h` generates native headers from Java source/class files and is the reliable way to get exact prototypes and JNI symbol names:

~~~bash
javac -h native/include -d build/classes src/com/example/NativeMath.java
~~~

The generated header contains prototypes with `JNIEXPORT`, `JNICALL`, JNI types, and the corresponding symbol names. Include this header in your native build to reduce name or parameter-type mismatches.

Simple build workflow:

1. Write the Java class declaring native methods.
2. Run `javac -h` to generate JNI headers.
3. Include the header in the C/C++ implementation file.
4. Build into a shared library matching target OS/CPU/ABI.
5. Ensure the library and its dependencies can be loaded by the dynamic linker.
6. Run the Java process with the appropriate library path configuration.

## 4. Native Method Resolution Mechanisms

The JVM has two main ways to bind a native method to its implementation:

1. Looking up an exported JNI symbol by naming convention.
2. Registering function pointers explicitly using `RegisterNatives`.

### 4.1 Traditional Symbol Lookup

When a native method has not been explicitly registered, the JVM searches for an implementation by JNI symbol name across the loaded native libraries associated with the class loader. If the symbol does not exist, is misnamed, or is not exported, calling the native method can fail with `UnsatisfiedLinkError`.

Example implementation:

~~~c
#include "com_example_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint left,
                                jint right) {
    return left + right;
}
~~~

The header generated by `javac -h` serves as the reference for the prototype. If the Java method changes its parameters without rebuilding the native library, the descriptor or symbol may no longer match.

### 4.2 Dynamic Registration with `RegisterNatives`

Instead of exporting each symbol under a long mangled name, a native library can register function pointers with the JVM:

~~~c
static jint nativeAdd(JNIEnv *env,
                      jobject self,
                      jint left,
                      jint right) {
    return left + right;
}

static const JNINativeMethod methods[] = {
    {"add", "(II)I", (void *) nativeAdd}
};

JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM *vm, void *reserved) {
    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **) &env, JNI_VERSION_1_8) != JNI_OK) {
        return JNI_ERR;
    }

    jclass clazz = (*env)->FindClass(env, "com/example/NativeMath");
    if (clazz == NULL) {
        return JNI_ERR;
    }

    if ((*env)->RegisterNatives(
            env,
            clazz,
            methods,
            sizeof(methods) / sizeof(methods[0])) != JNI_OK) {
        return JNI_ERR;
    }

    return JNI_VERSION_1_8;
}
~~~

This is a C example following the JNI interface style; in real implementations, check pending exceptions and manage references properly. If `FindClass` or `RegisterNatives` fails, the JNI call may leave a pending exception; `JNI_OnLoad` must return an appropriate error code.

`JNINativeMethod` contains:

- The Java method name, e.g., `add`.
- The full descriptor, e.g., `(II)I`.
- A function pointer to the native implementation.

Dynamic registration is useful when:

- You want to hide internal function names from the symbol table.
- Class/method names are complex or produced by code generation.
- You want to validate mappings immediately when the library loads.
- You want centralized mapping management in `JNI_OnLoad`.

It does not eliminate the requirement for accurate descriptors. A wrong name or descriptor causes registration to fail; check return codes and JNI exceptions.

### 4.3 `JNI_OnLoad` and `JNI_OnUnload`

If a library exports `JNI_OnLoad`, the JVM calls it when the library is loaded. It is commonly used to:

- Return the JNI version required by the library.
- Obtain the `JNIEnv` for the calling thread.
- Look up classes and register native methods.
- Initialize required native state.

`JNI_OnLoad` must return a JNI version supported by the VM. If it returns an invalid version or initialization fails, loading the library can fail.

`JNI_OnUnload` may be called by the VM when the class loader owning the library is garbage collected and the library is unloaded under runtime conditions. Do not assume this callback runs immediately when the application stops calling native methods. Critical resource cleanup needs an explicit lifecycle API rather than relying on unload timing.

## 5. Loading Native Libraries

### 5.1 `System.loadLibrary`

`System.loadLibrary` takes a logical name, not a full file path:

~~~java
static {
    System.loadLibrary("nativemath");
}
~~~

The JVM maps the logical name to a platform-specific library filename. Common examples:

| Platform | Typical Filename |
|---|---|
| Linux | `libnativemath.so` |
| macOS | `libnativemath.dylib` |
| Windows | `nativemath.dll` |

Use `System.mapLibraryName("nativemath")` to inspect the filename expected by the JVM on the current runtime.

### 5.2 `System.load`

`System.load` takes an absolute path:

~~~java
static {
    System.load("/opt/app/native/libnativemath.so");
}
~~~

The path must point to a valid native file for the current OS/architecture. `System.load` does not translate a logical name according to platform conventions.

Do not implicitly build relative paths against the working directory. If the library location needs to be configured per deployment environment, pass an absolute path via configuration or use an explicit packaging mechanism.

### 5.3 `java.library.path`

`java.library.path` is the property the JVM uses to search for libraries when `System.loadLibrary` is called under the default mechanism. You can inspect it with:

~~~bash
java -XshowSettings:properties -version
~~~

Or print it directly:

~~~java
System.out.println(System.getProperty("java.library.path"));
~~~

You can set the property at startup:

~~~bash
java -Djava.library.path=/opt/app/native -jar service.jar
~~~

Setting the property after the JVM has already initialized class loaders or after a failed load does not reliably update the library search mechanism as intended. Path configuration should be passed at startup.

### 5.4 Library Path vs. OS Dependency Search Path

Locating the primary library file does not mean the dynamic linker can load it. A shared library may depend on other libraries:

- Linux: `.so` dependencies are located by the dynamic linker via mechanisms such as RUNPATH/RPATH, the loader cache, and relevant environment variables.
- macOS: `.dylib` dependencies are resolved via install names, rpaths, and dynamic loader rules.
- Windows: DLL dependencies are resolved according to loader search order rules and runtime configuration.

`java.library.path` helps the JVM locate the requested library; it does not replace the OS's dependency search path.

## 6. Class Loaders and Native Library Ownership

A native library is associated with the class loader that loaded it. This matters in application servers, plugin frameworks, OSGi-like environments, or applications that create multiple class loaders.

Key points to keep in mind:

- Two class loaders can define two classes with the same name, yet they are distinct classes inside the JVM.
- A native library already loaded by one class loader cannot be arbitrarily loaded again by another class loader.
- Attempting to load the same native library through a different class loader can trigger an `UnsatisfiedLinkError` stating the library is already loaded in another class loader.
- Unloading a class loader does not guarantee the native library is immediately unloaded; it still depends on references, runtime rules, and unloading conditions.

~~~text
Application server
   |
   +-- WebAppClassLoader A
   |      |
   |      +-- NativeCodec
   |      +-- libcodec.so loaded
   |
   +-- WebAppClassLoader B
          |
          +-- NativeCodec
          +-- attempts to load same libcodec.so
~~~

If two independent web applications both attempt to load a native library that holds global state, class-loader ownership errors or native state collisions can occur. Typical mitigations are loading the library in a shared parent class loader designed to own it, or isolating it into a separate process/service if isolation is required.

Do not simply copy the library file into another folder to bypass the error. Two copies can still collide on symbols, global state, or OS resources.

## 7. Where Can `UnsatisfiedLinkError` Occur?

`UnsatisfiedLinkError` is a `LinkageError`. It does not have a single cause. Before applying a fix, determine whether the failure occurred during library loading or during native method resolution.

### 7.1 Library Not Found During Load

Example message:

~~~text
java.lang.UnsatisfiedLinkError: no nativemath in java.library.path
~~~

Meaning: the JVM could not find the library matching the logical name in the configured search locations.

Check:

- Did `System.loadLibrary` pass the right logical name without prefixes/suffixes?
- What filename does `System.mapLibraryName` return?
- Was the file inside `java.library.path` at JVM startup?
- Do filename and letter casing match on case-sensitive OSes?
- Are you running the right container/image and working environment?

### 7.2 Unable to Load the Library File or Its Dependencies

The primary file may exist yet fail to load because:

- A native dependency is missing.
- The binary format is invalid.
- The CPU architecture is incompatible.
- The ABI or calling convention does not match.
- A dependency symbol is not exported.
- Required C/C++ runtime libraries are missing.
- The file lacks read/execute permissions or is blocked by policy.

Messages may include `Can't load`, `wrong ELF class`, `not a valid Win32 application`, `image not found`, or the name of a missing dependency. Some platforms report only a generic message; use native tools to inspect the binary.

### 7.3 Library Loaded Successfully, Native Method Not Found

Example:

~~~text
java.lang.UnsatisfiedLinkError:
    'int com.example.NativeMath.add(int, int)'
~~~

Common meaning: the library loaded, but the JVM could not find a symbol or registration matching the method.

Check:

- Are the class binary name and package correct?
- Does the method name match case-sensitively?
- Is the method overloaded?
- Was the native library rebuilt after changing parameters?
- Is the symbol exported in the dynamic symbol table?
- Did a C++ compiler name-mangle the symbol?
- Did `RegisterNatives` register the exact descriptor and class?

### 7.4 Name Mismatch Due to Overloading or Escaping

A method may work when not overloaded and then fail after adding another method with the same name. The reason is that the symbol requires the long-name form containing the parameter descriptor. Similarly, classes or methods containing underscores or special characters must be escaped accurately.

Use `javac -h` headers and inspect actual symbols in the binary. Do not fix it by arbitrarily renaming methods without first confirming the symbol mismatch.

### 7.5 Native Library Already Loaded by Another Class Loader

A message may state that the library is already loaded in another class loader. This is an ownership/class-loader isolation issue, not simply a missing file on disk.

Check where `System.loadLibrary` is called, which class loader owns the class calling load, and the application/plugin lifecycle. Design clear single-owner placement for the native library.

### 7.6 `JNI_OnLoad` or Registration Failure

If `JNI_OnLoad` returns an unsupported version, fails to find a class, or fails to register methods, loading/initializing the native binding can fail. Check:

- Returned JNI version.
- Class name passed to `FindClass`.
- Method name and descriptor in `JNINativeMethod`.
- Return values of `GetEnv` and `RegisterNatives`.
- Pending exceptions after JNI calls.

Registration errors do not always produce the same message as symbol lookup failures. Read the actual exception and native logs.

## 8. Distinguishing JNI Errors from Other Native Runtime Errors

Not every failure when calling native code is an `UnsatisfiedLinkError`.

| Symptom | Likely Cause | Investigation Group |
|---|---|---|
| `no ... in java.library.path` | Library not found | Library path, filename, packaging |
| Native method not found or method signature in ULE | Binding not found | JNI symbol, overload, `RegisterNatives` |
| `wrong ELF class` / binary format error | Architecture/format mismatch | Build target, 32/64-bit, OS |
| Missing dependent library | Shared library dependency missing | OS dynamic linker, RPATH/RUNPATH/PATH |
| `already loaded in another classloader` | Native library ownership conflict | Class loader lifecycle |
| `JNI_ERR`/exception in `JNI_OnLoad` | Initialization/registration failure | JNI version, `FindClass`, descriptor |
| JVM crash or `EXCEPTION_ACCESS_VIOLATION` | Native memory corruption, ABI mismatch, or bug | Core dump, `hs_err` log, native debugger |
| `NoSuchMethodError` during `RegisterNatives` | Descriptor/class mismatch in registration table | Java method signature and registration table |
| `IllegalCallerException`/native-access warning on newer JDKs | Native access policy/API restriction | Module/native access configuration |

`UnsatisfiedLinkError` is a linkage error. Segmentation faults, heap corruption, or use-after-free bugs typically happen after binding succeeds and the native implementation has begun executing. When the JVM crashes, examine `hs_err_pid` logs, core dumps, and native stacks; changing the library path will not fix memory corruption.

## 9. Checking Java Declarations and Descriptors

### 9.1 Using `javap`

`javap` can display method descriptors inside a class file:

~~~bash
javap -classpath build/classes -p -s com.example.NativeMath
~~~

Illustrative output:

~~~text
public native int add(int, int);
  descriptor: (II)I
~~~

Cross-check the descriptor against:

- The header generated by `javac -h`.
- The `JNINativeMethod` table if using `RegisterNatives`.
- The method declaration of the class actually loaded at runtime.

### 9.2 Checking the Actual Loaded Class

In applications with multiple class loaders, the same class name may be defined multiple times. Log:

~~~java
System.out.println(NativeMath.class.getClassLoader());
System.out.println(NativeMath.class.getName());
~~~

If there are multiple plugins or web applications, log the class loader identity alongside where the library is loaded. Do not compare class names alone.

### 9.3 Verifying the Method Is Actually `native`

Use `javap -p -s` to inspect modifiers and descriptors. If the packaged class differs from the current source, the Java class and native library may have been built from out-of-sync versions.

Inspect the actual deployed artifacts, not just source files in the workspace.

## 10. Inspecting Shared Libraries and Exported Symbols

### 10.1 Linux

~~~bash
file libnativemath.so
ldd libnativemath.so
nm -D --defined-only libnativemath.so
readelf -Ws libnativemath.so
~~~

- `file` identifies binary format and architecture.
- `ldd` displays dependencies resolved by the dynamic linker in the current environment.
- `nm -D` and `readelf -Ws` list exported dynamic symbols.

Do not run `ldd` on untrusted binaries in sensitive environments; use an appropriate safe ELF analysis tool when binary provenance is unverified.

### 10.2 macOS

~~~bash
file libnativemath.dylib
otool -L libnativemath.dylib
nm -gU libnativemath.dylib
~~~

`otool -L` lists dependencies and install names; `nm` checks exported symbols.

### 10.3 Windows

~~~powershell
dumpbin /HEADERS nativemath.dll
dumpbin /DEPENDENTS nativemath.dll
dumpbin /EXPORTS nativemath.dll
~~~

Verify PE architecture, DLL dependencies, and exported functions. Use the Developer Command Prompt/Visual Studio tools matching the build toolchain.

### 10.4 Checking Architecture and ABI

The JVM and native library must agree on:

- Operating system.
- CPU architecture.
- 32-bit/64-bit process model.
- ABI/calling convention.
- Exchanged data types and struct layouts.
- C/C++ runtime or native dependency versions.

A DLL/`.so` built for ARM64 cannot be loaded as an x86-64 library. A 32-bit binary cannot be loaded into a standard 64-bit JVM process.

Do not check filenames alone. A binary can have the expected name yet target the wrong architecture or miss a dependency.

## 11. Diagnostic Workflow for `UnsatisfiedLinkError`

Follow these steps in order so load failures and method-mapping failures are not conflated:

1. **Capture the full stack trace:** determine whether the error occurred at `System.loadLibrary`, `System.load`, or the native method call site.
2. **Read the message verbatim:** distinguish `no library in java.library.path`, dependency failure, class-loader conflict, and native method signature errors.
3. **Identify the runtime:** record JDK vendor/version, OS, architecture, and 32/64-bitness.
4. **Verify library name:** check the argument to the load call and `System.mapLibraryName`.
5. **Verify search paths:** inspect `java.library.path` and OS dependency paths.
6. **Verify the file:** confirm the file exists, has the right format, architecture, and access permissions.
7. **Check dependencies:** run OS tools (`ldd`, `otool`, `dumpbin`) in the deployment environment.
8. **Check Java declaration:** run `javap -p -s` to get the actual class name, method, and descriptor.
9. **Check symbols:** use `javac -h`, `nm`, `readelf`, `otool`, or `dumpbin` to confirm the symbol is exported.
10. **Check registration:** if using `RegisterNatives`, check names, descriptors, class loaders, function pointers, and return codes.
11. **Check class loaders:** identify the loader owning the class and the loader that loaded the native library.
12. **Create a minimal reproduction:** load the exact library and call the exact method in a process using the same JDK/OS/container.
13. **Fix the right root-cause layer:** library packaging/path, dependency/ABI, symbol mapping, or class-loader ownership.
14. **Test on the target environment:** verify cold start, multiple class loaders if applicable, and all overloads.

## 12. Enabling Logs and Observing Library Loading

### 12.1 Inspecting Properties and Runtime

~~~bash
java -XshowSettings:properties -version
~~~

In code, you can log:

~~~java
System.out.println("java.library.path="
        + System.getProperty("java.library.path"));
System.out.println("mappedName="
        + System.mapLibraryName("nativemath"));
System.out.println("os.name=" + System.getProperty("os.name"));
System.out.println("os.arch=" + System.getProperty("os.arch"));
~~~

### 12.2 JNI Diagnostics

Some HotSpot/JDK builds support `-verbose:jni` to print JNI-related diagnostic output:

~~~bash
java -verbose:jni -Djava.library.path=/opt/app/native -jar service.jar
~~~

Unified logging may provide tags related to library loading on supported HotSpot releases. Use:

~~~bash
java -Xlog:help
~~~

to inspect the tags and levels actually supported by the runtime. Do not assume all JDKs share identical tags or output formats.

Verbose logging can produce substantial output. Enable it selectively during investigation and disable it once no longer needed.

## 13. Designing Safe `JNI_OnLoad` and `RegisterNatives`

### 13.1 Step-by-Step Checks

A `JNI_OnLoad` implementation should:

1. Check `GetEnv` and the JNI version.
2. Look up classes by internal name, e.g., `com/example/NativeCodec`.
3. Validate the found class.
4. Register methods with exact descriptors.
5. Check return codes and pending exceptions.
6. Handle local references according to their lifecycle.
7. Return the JNI version only after initialization succeeds.

Do not ignore errors from `RegisterNatives`. If registration fails, continuing initialization as if it succeeded causes delayed failures that are harder to pinpoint.

### 13.2 `FindClass` and Class Loader Context

`FindClass` locates classes using the current JNI context. Inside `JNI_OnLoad`, class lookup is generally associated with the class loader that loaded the library. On a native-created thread attached to the VM, the context class loader and `FindClass` resolution rules can differ.

If native code needs to retain a class for later use, create a global reference and manage its lifetime. Do not store local references across JNI call boundaries or across threads.

### 13.3 Reference and Exception Management

JNI local references are generally valid only within the scope of the corresponding native call/thread frame. In native loops creating many objects, delete local references or use local frames to avoid growing the reference table.

Global references keep objects/classes alive until deleted via the JNI API. Global references must not be forgotten; they can cause retention and prevent class loader unloading.

When a JNI function raises a Java exception, the exception becomes pending on the thread. Native code must check exceptions per JNI rules and must not arbitrarily call JNI functions while an exception is pending.

## 14. Common Error Examples

### 14.1 Wrong Library Name

~~~java
System.loadLibrary("libnativemath.so"); // Wrong way to pass a logical name on Linux
~~~

With `System.loadLibrary`, pass the logical name:

~~~java
System.loadLibrary("nativemath");
~~~

If an absolute file path is needed:

~~~java
System.load("/opt/app/native/libnativemath.so");
~~~

Do not mix filenames containing prefixes/suffixes with logical names.

### 14.2 C++ Name Mangling

A C++ implementation:

~~~cpp
JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint a,
                                jint b) {
    return a + b;
}
~~~

Without `extern "C"` or a header specifying C linkage, the compiler may export a mangled name. The JVM looks for the standard JNI symbol and fails to find it. Use generated headers and verify exported symbols.

### 14.3 Method Parameters Changed Without Rebuilding the Native Library

Java:

~~~java
public native long checksum(byte[] input);
~~~

Later changed to:

~~~java
public native long checksum(byte[] input, int length);
~~~

The descriptor changed from `([B)J` to `([BI)J`. If the native library still holds the old mapping, the symbol or registration no longer matches. Rebuild the native code alongside the Java declaration and update artifacts together.

### 14.4 Missing Dependency

`libnativemath.so` may exist yet require `libmathcore.so`, which is absent from the loader path. The JVM finds the primary library, but the OS dynamic linker cannot complete loading dependencies. Use `ldd`/`otool`/`dumpbin` to identify missing dependencies and fix packaging or loader configuration.

### 14.5 Loading the Same Library from Multiple Class Loaders

Plugin A and plugin B both call `System.loadLibrary("codec")`. If the native library is already owned by A's loader, B's loader may be denied loading the same library. Design a shared class loader to own the library, or isolate the native capability into a service with a clear boundary.

## 15. Pre-Release Checklist for Native Libraries

- Java native declarations and native headers are generated from the same source version.
- Descriptors are verified with `javap -p -s`.
- Native function prototypes match headers generated by `javac -h`.
- C++ entry points have proper C linkage.
- `JNIEXPORT`/`JNICALL` and parameter/return types are accurate.
- Overloaded methods have accurate mappings or use `RegisterNatives`.
- `JNI_OnLoad` checks JNI version, `FindClass`, `RegisterNatives`, and exceptions.
- Shared libraries are built for the exact OS, CPU architecture, bitness, and ABI.
- All native dependencies are packaged and discoverable by the OS loader.
- `System.loadLibrary` uses logical names; `System.load` uses absolute paths.
- `java.library.path` is configured at JVM startup.
- Class loader ownership of the native library is clearly defined in plugin/container environments.
- Global/local references and native resources have clear lifecycles.
- Library loading and all native methods are tested inside the production image/container.
- Sufficient logging exists to distinguish library-load failures from method-resolution failures.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Having a `.so`/`.dll` file means the JVM can call it. | The file must match format/architecture, dependencies must resolve, and symbols/registrations must match. |
| `java.library.path` governs all native dependencies. | It helps the JVM find the primary library; the OS dynamic linker has its own dependency search paths. |
| The C function name only needs to match the Java method name. | JNI symbols also encode class/package names, escaping rules, and parameter descriptor suffixes for overloads. |
| Java overloads differing only by return type can be resolved by JNI suffixes. | Java does not allow overloading by return type alone; descriptors/symbols reflect parameters. |
| `System.loadLibrary` accepts a file path. | It accepts a logical name; use `System.load` for absolute paths. |
| Changing `java.library.path` in code after startup always takes effect. | Configuration should be supplied at JVM startup; the lookup mechanism may already be initialized. |
| `RegisterNatives` does not need descriptors. | Accurate descriptors are a required part of the mapping. |
| `JNI_OnLoad` is just an unimportant optional callback. | It is commonly where JNI versions are validated and native methods registered; failures here can abort loading. |
| The same native library can be loaded independently by every class loader. | Native libraries have ownership tied to a class loader; loading from another loader can fail. |
| Every native error is an `UnsatisfiedLinkError`. | Native crashes, memory corruption, and access violations are a different class of errors that typically occur after binding succeeds. |
| JNI references are Java object pointers that can be retained arbitrarily. | References are handles governed by JNI rules; local/global references have lifetime and thread constraints. |

## 17. Key Takeaways

- JNI connects native methods in Java to implementations in shared libraries; the JVM requires both successful library loading and accurate binding.
- Native methods have JVM descriptors; descriptors underpin signature verification and method registration.
- Traditional JNI symbols are formed from class/package/method names and escaping rules; overloads require long names encoding parameter types.
- `javac -h` generates accurate headers; use them instead of guessing symbol names or prototypes.
- `RegisterNatives` registers method names, descriptors, and function pointers; always check return codes and exceptions.
- `JNI_OnLoad` is the standard place to verify JNI version and register native methods; `JNI_OnUnload` is not a deterministic cleanup callback.
- `System.loadLibrary` takes a logical name; `System.load` takes an absolute path.
- `java.library.path` locates the primary library, while library dependencies are resolved by the OS dynamic linker under its own rules.
- Native libraries are bound to a class loader; plugin/application server environments need a single designated owner.
- `UnsatisfiedLinkError` can stem from missing libraries, missing dependencies, architecture/ABI mismatches, unexported symbols, overload mismatches, registration failures, or class-loader conflicts.
- Use `javap`, `javac -h`, `nm`/`readelf`, `otool`, `dumpbin`, JDK properties, and JNI logs to isolate each layer of cause.
- If the JVM crashes after calling native code, investigate native memory/ABI/core dumps rather than treating it as a symbol lookup error.

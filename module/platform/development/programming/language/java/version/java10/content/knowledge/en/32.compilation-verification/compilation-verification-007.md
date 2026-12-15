# `javac -h` and the Current JNI Header Generation Workflow (Java 10+)

## 1. The Problem: From a `native` Java Method to a Real C Function

In Java, the declaration:

```java
public static native int add(int a, int b);
```

only states that the method **is implemented in native code**. The Java compiler can compile that declaration into bytecode, yet it **does not write the C function, build a `.so`/`.dylib`/`.dll` library, or automatically link a library file**. For Java Native Interface (JNI) to find the right function, an **ABI contract** between Java and C/C++ is needed: symbol name, parameter types, return type, how the receiver is passed, and lifecycle rules.

In the current workflow, the tool that generates the **C/C++ JNI header** directly is:

```bash
javac -h build/headers -d build/classes src/example/jni/NativeCalculator.java
```

The `-h` option generates header files while **compiling Java source**. C/C++ code then **includes the generated header**, implements the JNI functions, compiles into a native library, and Java loads that library at runtime.

### Direct Connection to Java 10

- **JEP 313 — Remove the Native-Header Generation Tool (javah)** was delivered in **JDK 10**: the `javah` tool was removed from the JDK.
- `javac -h` has been supported **since JDK 8** and **remains the official approach documented by `javac` in current JDKs**.
- Do not follow the historical `javah -jni ...` workflow for new projects. Nor should you assume `javah` exists in a modern JDK 17/21/25/27.
- `javac -h` **does not remove JNI**; it simply combines header generation and compilation in the same tool.

**Lesson objectives:** understand `-h`, header structure, and JNI signatures in detail; practice with Java 17+ and a C implementation matching the header; inspect compiled output with `javap`; build libraries on Linux, macOS, or Windows; run under JDK 24+ native-access policy; and avoid mistakes with classpath, library path, and CI/CD lifecycles.

**Special Note:** all technical recommendations here rely on JNI and `javac -h` still supported on modern JDKs; we do not instruct using the removed `javah` tool or unstable internal JVM interfaces.

## 2. The Current JNI Workflow in One Diagram

```text
src/example/jni/NativeCalculator.java
       |
       | javac --release 17 -h build/headers -d build/classes
       |
       +--> build/classes/example/jni/NativeCalculator.class
       |
       +--> build/headers/example_jni_NativeCalculator.h
                                     |
                                     | #include in native/mathbridge.c
                                     v
                             C compiler + linker
                                     |
             +-----------------------+-----------------------+
             |                       |                       |
             v                       v                       v
   Linux: libmathbridge.so   macOS: libmathbridge.dylib   Windows: mathbridge.dll
             |                       |                       |
             +-----------------------+-----------------------+
                                     |
                         System.loadLibrary("mathbridge")
                                     |
                           JVM resolves native symbol
                                     |
                            Java method calls C function
```

Distinguish **four types of artifacts**:

| Artifact | Generating Tool | Where Used |
| --- | --- | --- |
| `NativeCalculator.class` | `javac -d` | Java classpath/module path |
| `example_jni_NativeCalculator.h` | `javac -h` | C/C++ compiler, via `#include` |
| `mathbridge.c` | Written by developer | C compiler/linker |
| `libmathbridge.so`, `libmathbridge.dylib`, or `mathbridge.dll` | Native linker | Loaded by JVM at runtime |

The `.h` file contains only **C declarations and constants**. It does **not** execute by itself, does not contain a compiled native library, and does not belong on the Java classpath.

## 3. Exact Syntax of `javac -h`

Per the Java SE 27 `javac` manual:

```text
-h directory
```

Specifies the location to write **generated header files**. When enabled, `javac` generates a header for each class that:

1. has **at least one `native` method**, or
2. has **at least one constant annotated with `@java.lang.annotation.Native`**.

The destination directory and needed subdirectories can be created if they do not exist. With named modules, output layout may include directories reflecting module and package per JDK rules. **Do not hardcode a single file path across all modules/build tools**: inspect actual files produced in the `-h` destination.

### 3.1. `-h` Differs from `-d`

```bash
javac -h build/headers -d build/classes \
      src/example/jni/NativeCalculator.java
```

- `-h build/headers`: outputs **C header files**.
- `-d build/classes`: outputs **Java `.class` files**.
- Do not mix headers and classes into the same directory when designing build pipelines.
- Do not pass a single filename to `-h`: the argument must be a **directory**.
- Do not pass a `.class` file to `javac -h` to "generate a header after compilation"; that was the job of the removed `javah` tool. **`javac` compiles source files.**

### 3.2. How Does `--release 17` Relate?

In the current example:

```bash
javac --release 17 -encoding UTF-8 \
      -d build/classes -h build/headers \
      src/example/jni/NativeCalculator.java
```

`--release 17` ensures the compiler compiles the Java source with Java 17 API/bytecode compatibility. It **does not cross-compile the corresponding C library for another architecture**.

A JNI native library binary is built for a **specific OS/architecture/ABI**, unlike portable `.class` files. Running on Linux, macOS, and Windows requires a **matching native build per platform**.

### 3.3. Case with Only `@Native`

`java.lang.annotation.Native` marks a constant field so the compiler emits its definition into the header. Example:

```java
import java.lang.annotation.Native;

public final class Constants {
    @Native public static final int ABI_LEVEL = 3;
}
```

The code above is **illustrative**. Even if a class has no native methods, `javac -h` can generate a header containing a macro for the constant field. In the lab below, a single class has both a `@Native` constant and two native methods so we observe both kinds of entries in the same header.

`@Native` **does not** turn a field into a native allocation, is not related to JNI library loading, and does not force every Java field to be exported to C.

## 4. Preparing the Java 17+ Lab

The sample is structured so that:

- the **Java source and header** can be compiled and checked with JDK 17+ **without a C compiler**;
- the **native C** part requires only a compiler suitable for your OS;
- header verification output can be checked deterministically on the tested JDK;
- native execution has clear expected output, reached **only after you actually build the shared library**.

### 4.1. Project Layout

Starting from an empty lab directory:

```text
jni-lab/
├── src/
│   └── example/
│       └── jni/
│           └── NativeCalculator.java
├── native/
│   └── mathbridge.c
├── HeaderAudit.java
└── build/
    ├── classes/
    ├── headers/
    └── native/
```

`build/*` holds tool-generated outputs. `HeaderAudit.java` checks the header without requiring the native library; `NativeCalculator.java` is the Java class **with native methods**; `mathbridge.c` implements the functions declared in the generated header.

### 4.2. Main Source: `NativeCalculator.java`

Save the exact file `src/example/jni/NativeCalculator.java`:

```java
package example.jni;

import java.lang.annotation.Native;

public final class NativeCalculator {
    @Native public static final int ABI_VERSION = 3;

    static {
        System.loadLibrary("mathbridge");
    }

    public static native int add(int left, int right);
    public native String hello();

    public static void main(String[] args) {
        System.out.println("abi=" + ABI_VERSION);
        System.out.println("sum=" + add(7, 5));
        System.out.println("message=" + new NativeCalculator().hello());
    }
}
```

**Component breakdown:**

1. `package example.jni` participates in constructing the JNI symbol name.
2. `@Native ... ABI_VERSION = 3` exports this constant into the C header.
3. `static { System.loadLibrary("mathbridge"); }` instructs the JVM to load the native library by **logical name** `mathbridge` when the class initializes.
4. `static native int add(int,int)` has no Java body; C implements it and receives the class (`jclass`) as receiver.
5. `native String hello()` is an instance method; C receives the object (`jobject`) as receiver and returns a `jstring`.
6. `main` serves as a harness to test after building the native library.

**Warning:** running `NativeCalculator.main` **before the native library exists** fails during class initialization; that is expected behavior, not a `javac -h` failure.

### 4.3. Compiling and Generating Headers in One Step

Inside `jni-lab`, on a POSIX shell:

```bash
mkdir -p build/classes build/headers build/native
javac --release 17 -encoding UTF-8 \
      -d build/classes -h build/headers \
      src/example/jni/NativeCalculator.java
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path build/classes,build/headers,build/native
javac --release 17 -encoding UTF-8 -d build/classes -h build/headers src/example/jni/NativeCalculator.java
```

Verify both artifacts:

```text
build/classes/example/jni/NativeCalculator.class
build/headers/example_jni_NativeCalculator.h
```

**These paths were verified on OpenJDK 24.0.2 in this classpath lab (without a named module).** With a modular project or different compiler pipeline, header output may be nested under a module directory.

There is no need to invoke `javah`.

## 5. What Does the Generated JNI Header Actually Contain?

In the JDK 24.0.2 lab, `build/headers/example_jni_NativeCalculator.h` contains the core contents:

```c
/* DO NOT EDIT THIS FILE - it is machine generated */
#include <jni.h>
/* Header for class example_jni_NativeCalculator */

#ifndef _Included_example_jni_NativeCalculator
#define _Included_example_jni_NativeCalculator
#ifdef __cplusplus
extern "C" {
#endif
#undef example_jni_NativeCalculator_ABI_VERSION
#define example_jni_NativeCalculator_ABI_VERSION 3L

/*
 * Class:     example_jni_NativeCalculator
 * Method:    add
 * Signature: (II)I
 */
JNIEXPORT jint JNICALL Java_example_jni_NativeCalculator_add
  (JNIEnv *, jclass, jint, jint);

/*
 * Class:     example_jni_NativeCalculator
 * Method:    hello
 * Signature: ()Ljava/lang/String;
 */
JNIEXPORT jstring JNICALL Java_example_jni_NativeCalculator_hello
  (JNIEnv *, jobject);

#ifdef __cplusplus
}
#endif
#endif
```

**This header accurately reproduces the meaningful content produced on the tested JDK.** Newer JDKs may vary comments, whitespace, guard formatting, or layout, while the JNI ABI must follow the spec.

### 5.1. `#include <jni.h>`

`jni.h` defines JNI types and macros:

- `JNIEnv` / `JavaVM`;
- `jint`, `jlong`, `jboolean`, `jobject`, `jclass`, `jstring`, and array types;
- `JNIEXPORT` for symbol visibility when required by native linkers;
- `JNICALL` specifying the appropriate calling convention.

**You must supply include paths to `jni.h` and OS-specific `jni_md.h`** when compiling C. Passing only the `javac -h` output directory without JDK include directories causes `jni.h: No such file or directory`.

### 5.2. Include Guard and `extern "C"`

The include guard prevents duplicate declarations. When compiling as C++, `extern "C"` declares symbols with C linkage, preventing C++ name mangling.

**Include the generated header in the C/C++ implementation source** so the compiler checks prototypes and linkage instead of typing function signatures manually in the native file.

### 5.3. Constant Macro

```c
#define example_jni_NativeCalculator_ABI_VERSION 3L
```

Generated from `@Native public static final int ABI_VERSION = 3`. This lets native code share the constant value. If `ABI_VERSION` changes in Java, **regenerate the header and rebuild the C library** so both sides stay in sync.

### 5.4. Native Method Signatures

```text
add(int,int) -> int:
  descriptor (II)I

hello() -> java.lang.String:
  descriptor ()Ljava/lang/String;
```

`(II)I`: two primitive `int` parameters, returning `int`. `()Ljava/lang/String;`: no Java parameters, returning an object reference of type `java.lang.String`.

These are **JVM type descriptors**, not C function parameter lists. On the C side, hidden parameters `JNIEnv *` and `jclass`/`jobject` are prepended.

### 5.5. Why Do Symbol Names Look So Long?

```text
Java_example_jni_NativeCalculator_add
Java_example_jni_NativeCalculator_hello
```

JNI encodes package, class, and method names using mangling rules. **Renaming a package, class, or native method without rebuilding the native library causes `UnsatisfiedLinkError`**, even when Java compiles cleanly.

Exact rules for underscores, Unicode characters, and overloaded methods go beyond simply replacing dots with `_`; always let `javac -h` generate the names and inspect the header.

## 6. Distinguishing `JNIEnv*`, `jclass`, and `jobject`

Header excerpt:

```c
JNIEXPORT jint JNICALL Java_example_jni_NativeCalculator_add
  (JNIEnv *, jclass, jint, jint);

JNIEXPORT jstring JNICALL Java_example_jni_NativeCalculator_hello
  (JNIEnv *, jobject);
```

Shows:

| C Parameter / Type | Role |
| --- | --- |
| `JNIEnv *env` | Interface for native code to invoke JVM JNI functions; bound to the current thread context |
| `jclass cls` | Hidden receiver when the Java method is `static native` |
| `jobject self` | Hidden receiver when the Java method is **instance `native`** |
| `jint a, jint b` | Two Java `int` values converted to the matching JNI type |
| `jstring` | Java `String` reference, **not a C `char *`** |

`JNIEnv*` is **not** a pointer you can pass freely to another native thread and reuse. Native threads attaching to the JVM via the JNI Invocation API must obtain that thread's own environment; JNI references also obey local/global reference rules.

### 6.1. Mapping Common Java Types to JNI

| Java | JNI C Type |
| --- | --- |
| `boolean` | `jboolean` |
| `byte` | `jbyte` |
| `char` | `jchar` |
| `short` | `jshort` |
| `int` | `jint` |
| `long` | `jlong` |
| `float` | `jfloat` |
| `double` | `jdouble` |
| `String` | `jstring` |
| `Object` | `jobject` |
| `Class<?>` | `jclass` |
| `int[]` | `jintArray` |
| `byte[]` | `jbyteArray` |
| `String[]` | `jobjectArray` |

For reference types, the JNI ABI uses opaque handles/references. **Do not** cast `jstring` to `const char *` to read it as a C string. Use proper JNI functions and release resources per lifecycle rules.

### 6.2. Primitives and Reference Values Are Different

`jint` represents a Java integer value under the JNI contract. In contrast, `jobject`/`jstring` are not direct pointers to object memory layouts that C can dereference freely. The GC may relocate objects; JNI handles and access functions preserve valid interaction when used per spec.

**Do not** use `sizeof(jobject)` or pointer arithmetic to measure Java object size, and do not assume a `jstring` means C owns UTF-8 bytes.

## 7. Writing the Native C Implementation

Save `native/mathbridge.c`:

```c
#include "example_jni_NativeCalculator.h"

JNIEXPORT jint JNICALL Java_example_jni_NativeCalculator_add(
        JNIEnv *env, jclass cls, jint left, jint right) {
    (void) env;
    (void) cls;
    return left + right;
}

JNIEXPORT jstring JNICALL Java_example_jni_NativeCalculator_hello(
        JNIEnv *env, jobject self) {
    (void) self;
    return (*env)->NewStringUTF(env, "Hello from C");
}
```

**Explanation:**

- `#include "example_jni_NativeCalculator.h"` imports **the prototypes generated by `javac`**.
- `JNIEXPORT` and `JNICALL` preserve ABI export and calling conventions.
- `add` receives `JNIEnv *`, `jclass`, and two `jint`s; since this lab does not use `env`/`cls`, `(void)` avoids compiler warnings.
- `hello` receives `JNIEnv *` and the current instance's `jobject`.
- `(*env)->NewStringUTF(env, "Hello from C")` constructs a **Java `String`** from a valid ASCII string. Never return a raw `char *` or a pointer to the C stack.
- In C (as opposed to C++), JNI functions are invoked via `(*env)->Function(env, ...)`.

`NewStringUTF` expects JNI **Modified UTF-8**, not arbitrary raw UTF-8 byte streams. For non-ASCII/Unicode strings, check the JNI contract and handle errors and memory carefully. This lesson uses an ASCII literal for clarity of output and method.

### 7.1. Why Do We Not Call `free` on `NewStringUTF`'s Result?

`NewStringUTF` allocates a **JVM-managed Java string object** and returns a local reference from the native method. C code does not own a `malloc`-style C string buffer to `free` here.

Conversely — when calling `GetStringUTFChars` to obtain a native character buffer/view — there is a **matching `ReleaseStringUTFChars` rule**. Do not assume the GC automatically frees every native JNI resource immediately.

### 7.2. Never Edit the Generated Header

Some developers see a C compiler mismatch and edit prototypes inside the `.h` file "to make it compile." That breaks the Java/C ABI contract, and the next `javac -h` build overwrites it anyway.

**The source of truth is the Java native method declaration and the latest generated header.** Update the Java signature as designed, regenerate the header, update the C source to match, and re-verify all three artifacts.

### 7.3. How Does C++ Differ from C?

JNI supports native implementations in either C or C++. In C++, `JNIEnv` methods are normally invoked with C++ member syntax such as `env->NewStringUTF(...)`, whereas C uses `(*env)->NewStringUTF(env, ...)`.

**The demo file is `.c` using C syntax**, so the build commands below invoke a C compiler. If switching to `.cpp`, use a C++ compiler, keep the `extern "C"` JNI linkage provided in the generated header, and update `JNIEnv` calls to C++ syntax. Do not copy C bodies verbatim assuming identical JNI syntax.

## 8. Building the Native Library on Linux, macOS, and Windows

**Two prerequisites first:**

1. **JDK headers** (`$JAVA_HOME/include/jni.h` and the platform-specific `jni_md.h`).
2. A C compiler/linker for the target OS/CPU.

Having `javac` does not guarantee GCC/Clang/MSVC is installed. **`javac -h` itself does not require a C compiler**, whereas creating the native library does.

### 8.1. Linux — GCC/Clang

From `jni-lab`:

```bash
cc -std=c11 -fPIC -shared \
   -I"$JAVA_HOME/include" \
   -I"$JAVA_HOME/include/linux" \
   -I"build/headers" \
   -o build/native/libmathbridge.so \
   native/mathbridge.c
```

- `-fPIC`: generates position-independent code required for shared libraries.
- `-shared`: links into a shared object.
- `-I .../include` and `-I .../include/linux`: locates `jni.h` and `jni_md.h`.
- `-I"build/headers"`: locates the generated header.
- `-o libmathbridge.so`: follows Linux naming conventions for logical name `mathbridge`.

**Do not** place `.so` files onto the Java classpath; the JVM locates native libraries via the native-library search path or explicit load paths.

### 8.2. macOS — Clang

```bash
cc -std=c11 -dynamiclib \
   -I"$JAVA_HOME/include" \
   -I"$JAVA_HOME/include/darwin" \
   -I"build/headers" \
   -o build/native/libmathbridge.dylib \
   native/mathbridge.c
```

macOS uses the `darwin` platform include directory and library filename `libmathbridge.dylib`. JDKs/compilers/toolchains have architecture and code-signing requirements; ensure the library matches the JVM's architecture (e.g., arm64 vs. x86_64).

### 8.3. Windows — MSVC Developer Command Prompt

Open a **Developer Command Prompt** configured with the MSVC toolchain, inside `jni-lab`:

```bat
cl /nologo /LD /I"%JAVA_HOME%\include" /I"%JAVA_HOME%\include\win32" /I"build\headers" native\mathbridge.c /link /OUT:build\native\mathbridge.dll
```

- `/LD`: builds a DLL.
- `JNIEXPORT` from JDK headers exports symbols on Windows.
- `/I` points the compiler to `jni.h`, `jni_md.h`, and the generated header.
- `/OUT` produces `mathbridge.dll`, the filename `System.loadLibrary("mathbridge")` looks for on Windows.

**Note:** `cl` is not available in a fresh PowerShell session by default; use a Developer Command Prompt or load the Visual Studio build environment first. This lesson does not assume a C compiler is present solely because a JDK is installed.

### 8.4. Native Library Filename Differences by OS

| OS | Logical Name Passed to Java | Typical Filename |
| --- | --- | --- |
| Linux | `mathbridge` | `libmathbridge.so` |
| macOS | `mathbridge` | `libmathbridge.dylib` |
| Windows | `mathbridge` | `mathbridge.dll` |

`System.loadLibrary("mathbridge")` applies the OS naming convention automatically; **do not pass `"libmathbridge.so"` or a full file path to `loadLibrary`**. If you genuinely want to load by **absolute path**, use `System.load(path)`, which has a different contract.

### 8.5. Do Not Confuse Library Search Path with Compiler Include Path

- C compiler `-I...`: where to find **headers**.
- `javac -h...`: where to **write generated headers**.
- `javac -d...`: where to **write class files**.
- `java -cp...`: where to **find Java classes**.
- `-Djava.library.path=...`: where the **JVM searches for native libraries** loaded by logical name.

These are five **separate mechanisms**. Never try to fix `UnsatisfiedLinkError: no mathbridge in java.library.path` by adding a `.dll` to the Java classpath.

## 9. Running Java with the Built Native Library

Once the library is compiled for your OS, from `jni-lab`:

```bash
java --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=build/native \
     -cp build/classes example.jni.NativeCalculator
```

The `\` line continuation is for POSIX shells. In PowerShell, run on one line:

```powershell
java --enable-native-access=ALL-UNNAMED -Djava.library.path=build/native -cp build/classes example.jni.NativeCalculator
```

**Expected stdout once you have built the native library from the C source in this lesson:**

```text
abi=3
sum=12
message=Hello from C
```

**Verification scope:** I verified `javac -h`, the generated header, JNI prototypes, and the Java header-audit program on OpenJDK 24.0.2. The test machine **had no C compiler in `PATH`**, so I do not claim end-to-end execution of `mathbridge.c`. The three stdout lines above are **inferred directly from the C implementation once the library is built and loaded**, not captured from a machine lacking a C compiler.

### 9.1. Why Is `--enable-native-access=ALL-UNNAMED` Needed?

Starting in **JDK 24**, **JEP 472 — Prepare to Restrict the Use of JNI** brings native library loading and binding under *integrity by default*:

- Calls such as `System.loadLibrary` and native method bindings are subject to **restricted native access**.
- On JDK 24, invoking them without permitting native access can emit **warnings**; subsequent JDKs may tighten enforcement per current policy.
- For Java code running on the **classpath / unnamed module**, use `--enable-native-access=ALL-UNNAMED`.
- For a **named module**, prefer granting selectively with `--enable-native-access=example.module` rather than opening every module.
- This is an **intentional opt-in permission for native code**; it does not make JNI memory-safe.

`--enable-native-access` is documented in current JEPs to prepare for stricter defaults. **Do not** rely on `--illegal-native-access=allow` as a long-term workaround; when native code is legitimate, grant native access to the exact scope needed.

### 9.2. Native Code Can Crash the Process

C/C++ JNI code can:

- dereference invalid pointers;
- read/write out of bounds;
- retain stale references;
- create data races or deadlocks;
- violate GC safepoint/threading contracts;
- crash the JVM outright rather than throwing a normal Java exception.

Therefore, **native access must be governed as a higher-risk capability than pure Java bytecode**. Build native libraries from trusted sources, distribute them under control, and test against the exact runtime and architecture.

### 9.3. JVM and Native Library Must Match Architecture

A `64-bit JVM` requires a compatible native library ABI. For example, a 32-bit DLL cannot load into a 64-bit Windows JVM. Likewise, macOS arm64 and x86_64 require matching-architecture binaries or an appropriate universal binary.

When deploying across platforms, build each library separately in a CI matrix and bundle the matching artifact per target. **`javac --release 17` does not compile C code for other targets.**

## 10. Verifying the Header with Java 17+ Even Without a C Compiler

To verify the `javac -h` workflow **automatically and independently of a native toolchain**, we can write a Java program that inspects the generated header.

Save `HeaderAudit.java` at the root of `jni-lab`:

```java
import java.nio.file.Files;
import java.nio.file.Path;

public final class HeaderAudit {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("build/headers/example_jni_NativeCalculator.h");
        String header = Files.readString(file);

        System.out.println("headerExists=" + Files.isRegularFile(file));
        System.out.println("includesJni=" +
                header.contains("#include <jni.h>"));
        System.out.println("hasAddSymbol=" +
                header.contains("Java_example_jni_NativeCalculator_add"));
        System.out.println("hasHelloSymbol=" +
                header.contains("Java_example_jni_NativeCalculator_hello"));
        System.out.println("addSignature=" +
                header.contains("Signature: (II)I"));
        System.out.println("helloSignature=" +
                header.contains("Signature: ()Ljava/lang/String;"));
        System.out.println("staticReceiver=" +
                header.contains("(JNIEnv *, jclass, jint, jint);"));
        System.out.println("instanceReceiver=" +
                header.contains("(JNIEnv *, jobject);"));
        System.out.println("nativeConstant=" +
                header.contains(
                        "#define example_jni_NativeCalculator_ABI_VERSION 3L"));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 -d build/classes HeaderAudit.java
java -cp build/classes HeaderAudit
```

**Exact stdout verified on OpenJDK 24.0.2** after running `javac -h`:

```text
headerExists=true
includesJni=true
hasAddSymbol=true
hasHelloSymbol=true
addSignature=true
helloSignature=true
staticReceiver=true
instanceReceiver=true
nativeConstant=true
```

On another JDK with **different header comment/whitespace formatting**, `contains(...)` assertions in this program might need adjustment. This is a **test tailored to the verified example/header layout**, not a universal JNI ABI specification test across every compiler version.

### 10.1. Why Doesn't `HeaderAudit` Throw `UnsatisfiedLinkError`?

`HeaderAudit` only reads the **generated header text file**; it does not call `NativeCalculator.main()`, does not invoke `add`/`hello`, and does not initialize class `NativeCalculator`. Consequently, the static initializer `System.loadLibrary("mathbridge")` **never executes**.

This separates **compile/header QA** from **native runtime integration QA** in a pipeline.

### 10.2. Inspecting Descriptors with `javap`

```bash
javap -classpath build/classes -s -p example.jni.NativeCalculator
```

In the tested JDK's output:

```text
public static native int add(int, int);
  descriptor: (II)I

public native java.lang.String hello();
  descriptor: ()Ljava/lang/String;
```

This is an **excerpt** from the full output, not the entire stdout. `javap -s -p` verifies the Java class ABI seen by the JVM alongside reading the generated header.

Whenever a Java signature changes, regenerate the header and rebuild the native library immediately. Never mix a new `.class` file with an old `.so` during JNI testing.

## 11. JNI Naming, Overloading, and Descriptor Notation

### 11.1. Components of a Native Symbol

A standard JNI symbol name has the form:

```text
Java_<mangled-class-name>_<mangled-native-method-name>
```

When overloads must be disambiguated by parameters, a **`__` suffix** with the encoded argument descriptor can be appended.

In this lesson:

```text
package: example.jni
class:   NativeCalculator
method:  add

=> Java_example_jni_NativeCalculator_add
```

This comes from `javac -h`, not an arbitrary hand-written rule. The JNI specification defines special escaping rules:

- `/` in the internal binary name becomes `_`;
- literal `_` in original names must be escaped as `_1`;
- certain Unicode characters are escaped as `_0xxxx`;
- overloads encode parameters according to spec.

Never blindly run `replace('.', '_')` and assume no collisions; **read the generated header**.

### 11.2. An Overloaded Method Can Change the Symbol

Suppose you add:

```java
// Illustrative snippet, not part of runnable NativeCalculator.java.
public static native int add(int a, int b, int c);
```

When overloaded, JNI names can gain descriptor-encoded suffixes to distinguish them. If the native source still exports only the un-suffixed symbol, linking can fail or bind the wrong symbol under JVM lookup rules.

**Never guess the new name.** Re-run `javac -h`, inspect both the header and `javap -s`, update the C source, recompile/relink, and run runtime tests.

### 11.3. Generic Erasure and the Native ABI

Certain Java generic types do not exist at runtime in the same form as in source; JVM descriptors use **erased types**. Across JNI, rely on **bytecode signatures**, not how an IDE renders generic types.

Similarly, JNI does not provide Java-style overload resolution on the C side. C functions and symbols must follow the exact rules dictated by the JVM and generated header.

### 11.4. Native Symbol Lookup and `RegisterNatives`

JNI also supports registering native implementations dynamically via `RegisterNatives` instead of relying purely on standard exported symbol names. This is a supported JNI mechanism, adding responsibility for maintaining a method name/signature table and managing classloader/lifetime rules.

This introductory lesson uses **name-based JNI exports** because they are transparent and easy to trace from `javac -h` to the C function. If a framework or library uses `RegisterNatives`, the absence of `Java_...` exported symbols **does not by itself prove the methods are unlinked**.

## 12. JNI Threading, References, and Memory Management

### 12.1. `JNIEnv*` Cannot Be Shared Across Threads

The JNI specification defines `JNIEnv*` as a per-thread context. When native code spawns non-JVM threads that need to call into Java, use the JNI Invocation API such as `AttachCurrentThread`, manage attach/detach properly, and obtain a valid environment for that thread.

Never store `JNIEnv*` in a global variable and reuse it directly across arbitrary native threads.

### 12.2. Local vs. Global References

Objects passed into or created by JNI are typically local references scoped to that native call/frame. If you must retain a reference beyond the native method's return, create a global reference with the appropriate API and delete it when finished.

**Never** cache a `jobject` local reference as a permanent pointer. The GC may move or reclaim the object according to JNI reference semantics.

### 12.3. String/Array Pinning and Releases

APIs such as `GetStringUTFChars`, `GetByteArrayElements`, or `GetPrimitiveArrayCritical` carry strict allocate/pin/copy and release contracts. Forgetting `Release...` can leak resources or stall GC.

This lesson uses `NewStringUTF` to stay simple, but do not assume JNI is always as trivial as adding two integers.

### 12.4. Checking for Pending Exceptions

Many JNI calls can fail or leave a pending Java exception (e.g., out-of-memory). If a native function keeps executing JNI operations while an exception is pending without obeying JNI rules, severe errors can result.

In real C code, check return values and call `ExceptionCheck`/`ExceptionOccurred` as needed. Never treat a `NULL` pointer returned by a JNI call as a valid Java object.

### 12.5. Call Only Trusted JNI Code

A native library can access and corrupt memory across the entire process. Govern:

- library provenance;
- code reviews and native memory safety;
- compiler sanitizers and test tools where appropriate;
- binary dependencies and target architecture;
- library loading paths protected from untrusted tampering;
- per-module native access policies;
- crash handling and observability.

Never silence JNI issues by granting overly broad access flags or loading libraries from directories writable by untrusted parties.

## 13. Common Errors: Symptoms and Fixes

| Symptom | Common Cause | Action |
| --- | --- | --- |
| `javah: command not found` | Tool **removed in Java 10** | Use `javac -h` |
| `javac: invalid flag: -h` | Different compiler, typo, or unsupported JDK | Check `javac -version` and `javac --help` |
| No `.h` generated | Class lacks native method/`@Native`, different output path, source not compiled | Check class/source and `-h` directory |
| Empty or stale header | Incremental build skipped recompiling sources; stale output | Regenerate from current source; clean build |
| C reports `jni.h: No such file` | JDK headers not included | Add `-I"$JAVA_HOME/include"` |
| C reports `jni_md.h: No such file` | Missing OS-specific include path | Add `-I"$JAVA_HOME/include/linux"` (or `darwin`/`win32`) |
| C reports conflicting types | C signature mismatches header | Align implementation with generated prototype |
| `UnsatisfiedLinkError: no mathbridge in java.library.path` | JVM cannot locate shared library by logical name | Verify filename, native path, permissions, architecture |
| `UnsatisfiedLinkError: ...add...` | Library loaded, but expected symbol missing or ABI stale | Compare generated symbol against native exports |
| `wrong ELF class` or `%1 is not a valid Win32 application` | Architecture/ABI mismatch | Build for matching target OS/CPU |
| JNI native access warnings on JDK 24+ | Native access not opted in | Grant `--enable-native-access` to exact module/classpath |
| `IllegalCallerException` on native access | Stricter `--illegal-native-access` policy | Grant native access to proper module; don't bypass security |
| Java prints `abi=3` then fails | `System.loadLibrary` or native binding failed before next line | Check stack trace, OS loader errors, and symbol exports |
| Running wrong JNI library version | `java.library.path`/OS dependencies point to old file | Pin version/digest; verify actually loaded library |

In particular, a `.dll`/`.so` with the right filename can still **fail to load if its own transitive native dependencies are missing**. OS loader errors for missing native dependencies differ from Java classpath errors.

### 13.1. `UnsatisfiedLinkError` Has Two Main Categories

**Category A — cannot find or load the native library:**

```text
java.lang.UnsatisfiedLinkError: no mathbridge in java.library.path
```

This is an **illustrative error pattern**, not required output of this lesson. Check file location, prefix/extension, OS architecture, loader dependencies, permissions, and `java.library.path`.

**Category B — library loaded, but native method implementation not found:**

```text
java.lang.UnsatisfiedLinkError: 'int example.jni.NativeCalculator.add(int, int)'
```

Similar errors appear when exported symbols differ, method signatures drift, or the library no longer matches `.class`. Regenerate headers, rebuild C code, and inspect actual exports.

**Do not** try to fix Category B by changing `java.library.path` if the DLL already loaded properly.

### 13.2. Inspecting Native Exports

Helpful OS utilities:

- Linux: `nm -D build/native/libmathbridge.so` or `readelf -Ws`.
- macOS: `nm -gU build/native/libmathbridge.dylib`.
- Windows Developer Command Prompt: `dumpbin /EXPORTS build\native\mathbridge.dll`.

Look for `Java_example_jni_NativeCalculator_add` and `Java_example_jni_NativeCalculator_hello`. Exact formatting/decorations depend on toolchain and architecture, yet these are the symbols required by the demo's generated header.

If a library uses `RegisterNatives` instead of exported JNI names, verify its registration table separately; not every JNI library exports `Java_...` symbols.

## 14. CI/CD Workflow: Keeping Java and Native ABIs Synchronized

A reliable pipeline should follow this order:

1. **Pin the JDK toolchain**: vendor, feature/update/build; log `javac -version`.
2. **Compile Java + generate JNI headers**: `javac -h ... -d ...` from canonical source.
3. **Verify header contents**: class names, prototypes, descriptors, constants if any.
4. **Compile C/C++** against fresh generated headers and the chosen toolchain's JDK headers.
5. **Link the native library** per OS/architecture matrix.
6. **Verify exported JNI symbols** (or `RegisterNatives` setup where applicable).
7. **Package/deploy `.class`/`.jar` and native binaries from the same release**.
8. **Run native integration tests** on an actual JVM with proper native-access flags.
9. **Monitor** `UnsatisfiedLinkError`, stderr warnings, loader dependencies, and crash diagnostics.
10. **Do not publish** when Java/C ABIs mismatch or native tests have not run on supported targets.

### 14.1. Headers Are Generated Artifacts, Not Primary Editable Source

Place generated headers under `build` (or your build tool's generated-sources directory). Model the dependency graph:

```text
compileJava --(-h)--> generatedHeader
                              |
                              v
                         compileNative
                              |
                              v
                          linkLibrary
                              |
                              v
                       integrationTest
```

Whenever a native method parameter changes, native build steps must re-run. **Never reuse a header from an earlier release** after Java source/class changes.

### 14.2. Incremental Builds and Stale Outputs

A subtle bug: the build tool sees Java source as "up to date," skips `compileJava`, and the C compiler reads an **old header** from build cache.

Mitigations:

- declare header generation as an explicit output/dependency of the Java compile task;
- ensure the header directory is included in build artifacts for that build;
- clean/regenerate automatically when packages or native method signatures change;
- if using remote build cache, key entries on **Java sources, JDK toolchain, and compiler options**;
- run `javap -s -p` or an ABI checker when JNI interfaces change;
- never copy generated headers manually from another workspace as primary source inputs.

### 14.3. Maven/Gradle and `-h`

Maven Compiler Plugin and Gradle `JavaCompile` usually provide ways to pass extra **compiler arguments** to `javac`. You can configure `-h <generated-header-directory>` and make the C/C++ build step depend on Java compilation.

However, **do not assume a build tool configures JNI header generation properly unless you set it up**. Inspect the actual compiler invocation and outputs on the target JDK. Do not suggest legacy `javah` plugins as a modern solution.

### 14.4. Modular JARs and Named Modules

With JPMS, `javac -h` can place generated headers under a directory structure reflecting the **module**. Configure `--enable-native-access=module.name` appropriately when a Java module performs restricted native operations on newer JDKs.

Do not blindly copy `ALL-UNNAMED` into a modularized application without reviewing scope. Conversely, **Java classpath** execution has no named module for targeted grants: `ALL-UNNAMED` expresses that scope when needed.

### 14.5. Native Libraries in Containers

A Linux container image running JNI needs:

- a JDK/runtime image matching the Java bytecode;
- `libmathbridge.so` compiled for that Linux architecture;
- any required native dependencies;
- appropriate loader path and read/execute permissions;
- policy-compliant native-access startup flags;
- a smoke test run inside the **final image**.

Never build a DLL on Windows and copy it into a Linux container. Never assume `--release 17` makes native binaries cross-platform.

## 15. Modern JNI and Foreign Function & Memory API (FFM)

JNI **remains supported** on modern JDKs. However, for tasks that merely call external native libraries, the **Foreign Function & Memory API** was standardized in **Java 22 / JEP 454** and may be worth evaluating.

| Use Case | Is JNI Suitable? | Considering FFM |
| --- | --- | --- |
| Native code needs callbacks / access to Java objects, classes/methods | Often suitable | Depends on design |
| Integrating a C library with a clean ABI, mostly primitives/structs | Can be used | Can avoid much JNI glue |
| Existing codebase already uses native methods/JNI headers | Remains suitable | Migration not automatically required |
| Java directly managing scoped native memory | JNI still has options | Modern FFM `Arena`/`MemorySegment` |
| Reducing crash risk in native glue | JNI is not memory-safe | FFM improves some contracts, though restricted native ops remain |

**`javac -h` is the right tool when choosing JNI native methods.** It does not generate headers for FFM downcalls, which is a different interop model. Do not use old incubator FFM APIs from experimental JDKs in new projects now that the standard API exists.

Starting in JDK 24, both JNI and FFM fall under **native access restrictions**. Choice of technology does not eliminate security review, native library distribution, or ABI testing.

## 16. Self-Check Practice and Extensions

### Exercise 1 — Changing the `@Native` Constant

Change `ABI_VERSION=3` to `4`, re-run `javac -h`, and observe `#define ... ABI_VERSION 4L`. If C code uses that macro value, rebuild the library.

**Goal:** understand that the generated header is an artifact of the **current Java source version**.

### Exercise 2 — Changing the `add` Method

Change `int add(int,int)` to `long add(long,long)` and regenerate the header.

Observe:

- Java descriptor changes from `(II)I` to `(JJ)J`.
- JNI C types shift from `jint` to `jlong`.
- The old C implementation no longer matches the prototype.

**Goal:** understand that the native ABI is a type-sensitive contract, not just a Java-side edit.

### Exercise 3 — Renaming the Package

Rename `example.jni` to `example.nativebridge` and move the Java file to the matching source path. Regenerate the header and observe how exported symbol names change.

**Goal:** learn that package/class renames break native symbols unless build and deployment stay synchronized.

### Exercise 4 — Running Without the Native Library

After generating the header but before building `mathbridge`, run `NativeCalculator.main`.

**Expected result:** native library load failure (typically `UnsatisfiedLinkError`). This illustrates the gap between **the compiler generating a header** and **the runtime having a library**.

### Exercise 5 — Diagnosing a Path Error

Place the built library in `build/native` but omit `-Djava.library.path`. Note the error message and check where the JVM searches for libraries.

**Goal:** distinguish Java `-cp` from the native library path.

### Exercise 6 — Verifying JNI Receivers

Inspect the generated header: static `add` receives `jclass`; instance `hello` receives `jobject`.

**Goal:** understand the hidden parameters omitted from Java source declarations.

### Exercise 7 — Linux vs. Windows Builds

Compare `libmathbridge.so` and `mathbridge.dll`. Check `System.mapLibraryName("mathbridge")` to see how the runtime OS maps names if needed.

**Goal:** never carry native binaries arbitrarily across OS/architectures.

### Exercise 8 — JDK 24+ Native Access

Run integration tests with and without `--enable-native-access=ALL-UNNAMED` on JDK 24 under an appropriate JVM policy; observe stderr native-access warnings or errors.

**Goal:** govern native access as an explicit privilege. Avoid permissive flags indiscriminately in production.

### Exercise 9 — Simulating a Stale Header

Keep the old header, alter the Java signature, and try compiling the native code; it may or may not compile depending on the drift, yet the runtime ABI can break. Do not treat C compiling against an old header as proof of compatibility with new Java code.

**Goal:** CI needs regeneration + integration tests, not isolated builds of each side.

### Exercise 10 — Reading Descriptors

Run `javap -s -p` on a class with a native method taking `String` and `int[]`. Compare against `jstring` and `jintArray` in the header.

**Goal:** understand how bytecode descriptors and JNI C types correspond to Java signatures.

## 17. Common Misconceptions

**Misconception 1 — "Java 10 has `javah`, so just use it."**  
False. **JDK 10 removed `javah`**; use `javac -h`.

**Misconception 2 — "`javac -h` compiles C files too."**  
False. It compiles Java and generates headers; the C compiler/linker is a separate step.

**Misconception 3 — "`-h` and `-d` both output class files."**  
False. `-h` writes headers, `-d` writes class files.

**Misconception 4 — "Every Java class always gets a generated header."**  
False. A class must contain a native method or at least one `@Native` constant processed by the compiler.

**Misconception 5 — "Renaming a Java package while keeping the old `.so` works fine."**  
Not guaranteed. JNI symbol names encode binary class/method names.

**Misconception 6 — "Call `System.loadLibrary("libmathbridge.so")` on all OSes."**  
False. `loadLibrary` takes a logical library name; OS mapping adds prefixes and extensions.

**Misconception 7 — "Putting the `.so` on `-cp` is enough."**  
False. Java classpath and native library path are separate mechanisms.

**Misconception 8 — "`jni.h` is the generated header in `build/headers`."**  
False. `jni.h` belongs to the JDK includes; your project header is a separate file produced by `javac -h`.

**Misconception 9 — "The C function takes the exact parameter count written in Java."**  
False. `JNIEnv*` and `jclass`/`jobject` are prepended.

**Misconception 10 — "`jstring` is literally `char *`."**  
False. It is a Java string reference; JNI functions must be used.

**Misconception 11 — "`JNIEnv *` can be shared freely across all threads."**  
False. Thread-attached contexts and reference lifetimes must obey the JNI specification.

**Misconception 12 — "A new header automatically makes the old `.so` compatible."**  
False. You must rebuild and test the Java/C ABI together.

**Misconception 13 — "`javac --release 17` lets a `.dll` run on Linux."**  
False. Java bytecode targets and native ABI portability are completely different.

**Misconception 14 — "`UnsatisfiedLinkError` means the Java source is wrong."**  
Not necessarily. It may be a missing native library, wrong architecture, loader path, symbol mismatch, or missing native dependency.

**Misconception 15 — "Modern JDKs removed JNI; everything must be rewritten in FFM."**  
False. JNI remains supported, though JDK 24+ requires configuring native-access restrictions.

**Misconception 16 — "`ALL-UNNAMED` is always security-optimal for every module."**  
No. Named modules enable selective grants.

**Misconception 17 — "Having C source guarantees identical stdout on every OS."**  
No. You must build/link with the right toolchain/OS/architecture and run real integration tests.

**Misconception 18 — "Edit the generated `.h` to fix an ABI mismatch."**  
No. Fix the Java source, regenerate the header, and rebuild the native library.

## 18. Knowledge Check Questions

**Q1.** Does `javah` still work on JDK 21/25/27?  
**A:** No; the tool was removed in **JDK 10** — use `javac -h`.

**Q2.** What does `-h` in `javac` mean?  
**A:** Specifies the directory where native headers are generated.

**Q3.** What is `-d` in the same command?  
**A:** Specifies the output directory for compiled Java class files.

**Q4.** Can a header be generated for a class with only a `@Native` constant?  
**A:** Yes, per current `javac -h` documentation.

**Q5.** Why can `NativeCalculator.class` exist while Java still throws `UnsatisfiedLinkError`?  
**A:** Compiling classes/headers does not build or load the native library.

**Q6.** What are the two JNI symbols in this lesson?  
**A:** `Java_example_jni_NativeCalculator_add` and `Java_example_jni_NativeCalculator_hello`.

**Q7.** Why does static native `add` receive `jclass` while instance native `hello` receives `jobject`?  
**A:** Because the hidden JNI receiver depends on whether the method is static or instance.

**Q8.** What is descriptor `(II)I`?  
**A:** A method taking two `int`s and returning `int`.

**Q9.** Does the project header require `#include <jni.h>`?  
**A:** Yes, to bring in JDK JNI types and macros.

**Q10.** What is the typical Linux library filename for `System.loadLibrary("mathbridge")`?  
**A:** `libmathbridge.so`.

**Q11.** Can you replace `JNIEnv*` with `void*` to avoid including JNI headers?  
**A:** No. You must adhere strictly to JNI prototypes and ABI.

**Q12.** Is changing a Java signature from `int` to `long` without rebuilding the native library safe?  
**A:** No; it risks ABI mismatch, linkage failures, or corrupted behavior.

**Q13.** Which policy affects JNI on JDK 24+?  
**A:** Native access restrictions under JEP 472; opt in with `--enable-native-access` for the exact scope.

**Q14.** How do `-Djava.library.path` and `-cp` differ?  
**A:** One configures native library lookup; the other configures Java class loading.

**Q15.** Does `HeaderAudit` require the native library?  
**A:** No. It only reads the header file emitted by `javac`.

**Q16.** Which tool checks the actual Java ABI alongside headers?  
**A:** `javap -s -p` to inspect descriptors, combined with the generated header and integration tests.

**Q17.** Should you commit generated headers into source control and keep hand-editing them?  
**A:** No; treat them as generated artifacts reproducible from Java source and manage build dependencies properly.

**Q18.** If C source compiles on Windows, does that prove it runs on Linux?  
**A:** No. You must build, link, and test on the Linux target.

**Q19.** Do JNI and FFM use the same header-generation workflow?  
**A:** No. `javac -h` serves JNI native methods; FFM uses a different downcall/memory model.

**Q20.** When a Java/C ABI mismatch occurs in CI, what is the proper fix sequence?  
**A:** Align Java declaration and C source → run fresh `javac -h` → rebuild native library → check symbols → run integration tests on target.

## 19. Takeaways

1. **Java 10 / JEP 313 removed `javah`; `javac -h` is the current tool to generate JNI headers.**
2. **`javac -h` generates headers while compiling Java**, but it **does not** compile C/C++ into native libraries.
3. `-h` is the header directory; `-d` is the class output directory.
4. Headers are generated for classes with **native methods** or `@Native` constants; names, prototypes, and ABI follow compiler/JNI rules.
5. Inspect the generated header to see **`JNIEnv*`, `jclass`/`jobject`, `jint`/`jstring`**, and mangled native symbols.
6. Native source must **include the generated header**, follow the C ABI, and link into `.so`/`.dylib`/`.dll` per OS/CPU.
7. `System.loadLibrary("mathbridge")` takes a **logical name**; native library path differs from Java classpath.
8. Starting in **JDK 24 / JEP 472**, manage **native access opt-in** for classpath/named modules rather than relying on older default permissions.
9. **Regenerate headers and rebuild native code** whenever Java signatures, packages, or `@Native` constants change; verify with `javap -s` and integration tests.
10. **Do not confuse header checks with running JNI end-to-end**: the native side requires a real C compiler/linker and runtime environment.
11. JNI remains supported, while the FFM API from JDK 22 is an alternative for suitable use cases.

## Official, Still-Effective References

- OpenJDK **JEP 313 — Remove the Native-Header Generation Tool (javah)**, delivered in Java 10: https://openjdk.org/jeps/313
- Oracle **JDK Migration Guide — Removed Native-Header Generation Tool (javah)**: https://docs.oracle.com/en/java/javase/17/migrate/removed-tools-and-components.html
- Oracle **Java SE 27 — The javac Command** (`-h`, `-d`, `--release`): https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html
- Oracle **Java SE 27 — The javap Command** (`-s`, `-p`): https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html
- Oracle **Java Native Interface Specification — Design Overview**, native method resolution, naming, Java/native linkage: https://docs.oracle.com/en/java/javase/26/docs/specs/jni/design.html
- Oracle **Java Native Interface Specification — JNI Functions**, `JNIEnv`/`NewStringUTF`/refs: https://docs.oracle.com/en/java/javase/26/docs/specs/jni/functions.html
- Oracle **Java Native Interface Specification — Invocation API**, `JNI_OnLoad`, classloaders/native libraries: https://docs.oracle.com/en/java/javase/26/docs/specs/jni/invocation.html
- OpenJDK **JEP 472 — Prepare to Restrict the Use of JNI**, introduced in JDK 24: https://openjdk.org/jeps/472
- Oracle **JDK Migration Guide — Native Access Restrictions**: https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html
- OpenJDK **JEP 454 — Foreign Function & Memory API**, standardized in JDK 22: https://openjdk.org/jeps/454

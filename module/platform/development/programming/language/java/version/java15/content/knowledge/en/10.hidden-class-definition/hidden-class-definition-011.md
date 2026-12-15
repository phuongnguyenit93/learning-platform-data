# Defining Hidden Classes: IllegalAccessException, IllegalArgumentException, and Linkage Errors

> **Scope:** Java 15 introduced hidden classes via JEP 371 and the `MethodHandles.Lookup.defineHiddenClass` API. This remains the official API in Java 17+ and modern Java releases. This lesson focuses on **three error groups when defining a hidden class**: insufficient privileges (`IllegalAccessException`); invalid package/class-kind inputs (`IllegalArgumentException`); and JVM-level errors such as `ClassFormatError`, `VerifyError`, and `LinkageError`. **Class initialization errors** must also be distinguished, because the `initialize` parameter can trigger them right at the call site.

## 1. What Does Defining a Hidden Class Actually Do?

Java API:

~~~java
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(
                classFileBytes,
                true,
                MethodHandles.Lookup.ClassOption.NESTMATE
        );
Class<?> hiddenClass = hiddenLookup.lookupClass();
~~~

This is an **illustrative code snippet**: it assumes a valid `lookup` and `byte[] classFileBytes` already exist; it is not a standalone program.

`defineHiddenClass(byte[] bytes, boolean initialize, ClassOption... options)` resides in `java.lang.invoke.MethodHandles.Lookup`:

1. Accepts **bytes of a valid Java class file** (not a `.java` source string).
2. Validates `Lookup`'s **privileges**, the **package** of the class in the bytes, and class file format requirements.
3. The JVM creates a new **hidden class** in the **same runtime package, module, defining loader, and protection domain** per the API contract, and then **links** that class.
4. If `initialize == true`, the JVM **initializes** the class (runs `<clinit>` if present).
5. On success, the API returns a new `Lookup` whose lookup class is the hidden class; use `lookupClass()` to obtain the `Class<?>`. `Class.isHidden()` will be `true`.

A hidden class has no **binary name** for other classes to identify via constant pools like named classes, yet still has a class object, instances, method handles, and members accessible under valid privileges. That property is distinct from the error categories in this lesson.

**Important:** errors can occur at different stages. Having `defineHiddenClass` finish creating a class **does not guarantee** that every symbolic reference in every method will resolve successfully later, because the JVM may perform **lazy resolution on demand**. Conversely, mandatory errors when creating/linking the class can surface right at the call site.

## 2. Error Classification Diagram

~~~text
Lookup.defineHiddenClass(bytes, initialize, options)
  |
  +-- Lookup lacks full privilege access
  |     -> IllegalAccessException           [checked exception]
  |
  +-- Class in bytes is in a different package from lookup,
  |   or class file carries ACC_MODULE (module-info)
  |     -> IllegalArgumentException         [runtime exception]
  |
  +-- Bytes lack a valid ClassFile structure
  |     -> ClassFormatError                 [LinkageError]
  |
  +-- Class-file version unsupported by JVM
  |     -> UnsupportedClassVersionError     [ClassFormatError]
  |
  +-- Bytecode fails verification
  |     -> VerifyError                      [LinkageError]
  |
  +-- Superclass/interface has invalid type relationship,
  |   inheritance cycle, or fails to link for another reason
  |     -> IncompatibleClassChangeError,
  |        ClassCircularityError, or corresponding LinkageError
  |
  +-- initialize=true parameter
  |     -> Runs class initializer
  |     -> If <clinit> throws a non-Error exception:
  |        ExceptionInInitializerError
  |        (a LinkageError, usually preserving the original exception as cause)
  |
  +-- Success
        -> New Lookup on hidden class
        -> returnedLookup.lookupClass().isHidden() == true
~~~

This is a **conceptual diagnostic diagram**, not an implication that every error occurs in a fixed order or that a linker error can appear at only one exact moment.

### Quick Decision Table

| Category | Error type | Typical condition | Resolution |
| --- | --- | --- | --- |
| **Privileges** | `IllegalAccessException` | `Lookup` lacks **full privilege access** | Supply/obtain the right lookup inside a privileged class; do not attempt to cross module boundaries |
| **Input, context** | `IllegalArgumentException` | Class in bytes belongs to a different package from lookup; bytes describe a module instead of a class/interface | Fix the package or class file source |
| **File format** | `ClassFormatError` | Bytes do not describe a valid class file structure | Check byte source, file, bytecode generation, and checksum |
| **Version** | `UnsupportedClassVersionError` | Class file has a major/minor version unsupported by the current JDK | Use a compatible runtime or compile with the proper `--release` |
| **Verification** | `VerifyError` | Bytecode violates JVM safety/type rules | Fix the bytecode generator, stack map frames, descriptors, control flow |
| **Linking** | `LinkageError` (and subclasses) | JVM cannot link the class or its dependencies | Inspect classpath/module path, binary versions, superclass/interfaces, and cause |
| **Initialization** | `ExceptionInInitializerError` | `initialize=true`, static initializer throws a non-`Error` exception | Fix `static` logic and root cause; do not confuse with missing privileges |

The first three types in the topic **are not at the same level**: `IllegalAccessException` is a checked exception; `IllegalArgumentException` is an unchecked runtime exception; and `LinkageError` extends `Error`, representing a VM/linking-level error that normally should not be treated as a trivially recoverable business event.

## 3. `IllegalAccessException`: Lookup Privileges Are Insufficient

### Exact Condition

Under the `Lookup.defineHiddenClass` contract, the lookup used to call the method must have **full privilege access**. That is necessary because the JVM places the new hidden class into the lookup class's module.

A lookup obtained via:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

normally has full privilege access for the **valid calling class** where the call is made. By contrast:

~~~java
MethodHandles.Lookup publicOnly =
        MethodHandles.publicLookup();
~~~

only carries minimal public access; it is **insufficient** to define a hidden class.

Illustrative example (assuming `bytes` is valid):

~~~java
// Code snippet inside a method declaring throws IllegalAccessException:
MethodHandles.publicLookup().defineHiddenClass(bytes, false);
~~~

The result is **`IllegalAccessException`**, because privileges are insufficient — it does **not** mean `bytes` is malformed, nor does it necessarily mean the class in `bytes` is declared `private`.

### Why Not Just Call `publicLookup()` or `lookup.in(...)`?

`Lookup` is a **capability** carrying class/module context alongside a privilege set. Transformation methods such as `in(...)` or `dropLookupMode(...)` can **lose** privileges and do not automatically restore full privilege. Specifically:

- `MethodHandles.publicLookup()` lacks full privilege.
- `MethodHandles.lookup()` must be called from the actual **class authorized** to create the hidden class.
- `MethodHandles.privateLookupIn(target, callerLookup)` is a separate API with its own module and package access checks. Do not assume **every** lookup it returns retains enough full privilege for `defineHiddenClass`, especially across modules or when a lookup is restricted.
- To create a class in another package/module, the right approach is designing a **trusted definition point** inside the target package/module or using a mechanism authorized by that owner, rather than trying to forge an "omnipotent lookup" from unauthorized code.

You can check:

~~~java
// Illustrative code snippet:
System.out.println(MethodHandles.lookup().hasFullPrivilegeAccess());
System.out.println(MethodHandles.publicLookup().hasFullPrivilegeAccess());
~~~

When calling `MethodHandles.lookup()` from normal valid application code, these print `true` and `false`, respectively. The `hasFullPrivilegeAccess()` API reflects the lookup's actual privileges; check the real lookup object rather than guessing from class names or access modifiers.

### Diagnosing When This Error Occurs

1. Identify **which call** actually threw `IllegalAccessException`. `defineHiddenClass`, `privateLookupIn`, and `findConstructor` can all throw the same exception type under different conditions.
2. Log contextual lookup details such as `lookup.lookupClass()`, `lookup.lookupModes()`, and `lookup.hasFullPrivilegeAccess()` in appropriate internal logs without logging secrets.
3. Check whether the lookup passed through `in(...)`, `dropLookupMode(...)`, or was handed over from another plugin.
4. Move the class-definition step to a trusted component with full privilege and the right package; do not work around it by disabling module controls.

**Do not confuse:** `IllegalAccessException` (checked) differs from `IllegalAccessError` (an error during resolution/linking/runtime). The latter can occur when bytecode attempts to access a member no longer permitted at runtime; investigate symbolic access/modules/ABI rather than merely swapping `Lookup` objects.

## 4. `IllegalArgumentException`: Bytes and Lookup Are Not in the Same Package

### Exact API Condition

`Lookup.defineHiddenClass` requires the **class declared in the class-file bytes** to belong to the **same package** as the lookup class. Otherwise, the method throws `IllegalArgumentException`. The API also notes the case where bytes do not describe an ordinary class/interface, such as `ACC_MODULE` (`module-info.class` structure).

Example:

~~~text
app.Host                    (lookup class; package app)
other.GeneratedTask         (class recorded in bytes; package other)

Host.lookup().defineHiddenClass(bytesOfOtherGeneratedTask, false)
  -> IllegalArgumentException
~~~

You cannot solve this by **changing the byte file path** to `app/GeneratedTask.class` while the class file still encodes the name `other/GeneratedTask`. The package is determined by the **actual class name inside the class file**, not where you place the file on the filesystem.

### Distinguishing Three Often-Confused Factors

- **Source package:** the `package app;` line in `.java`.
- **Class-file internal name:** a form like `app/GeneratedTask` stored in the `CONSTANT_Class_info` of `this_class` in the compiled class file.
- **Runtime package:** governed by the package name and defining class loader/module; `defineHiddenClass` uses the lookup class's context and defines the hidden class in the same runtime package per contract.

If a bytecode generator rewrites a class name, ensure **all related class file structures remain valid**, rather than manually patching the `this_class` text segment. Corrupting bytes can turn the error into `ClassFormatError` or `VerifyError` instead of `IllegalArgumentException`.

### Why Does `public` Not Solve It?

A class compiled with the `public` modifier in package `other` is still in a **different package** from `app.Host`. `public` does not alter `defineHiddenClass`'s package condition. Likewise, the `NESTMATE`/`STRONG` options are not switches to bypass this requirement.

### Other Input Cases

- `bytes == null` or `options == null`: the API specifies `NullPointerException`.
- Corrupted bytes not conforming to class file format: `ClassFormatError`, **do not lump** into `IllegalArgumentException`.
- Bytes compiled with a class-file version newer than the JVM supports: `UnsupportedClassVersionError`, **not** a package error.
- Under-privileged lookup: `IllegalAccessException` even when the class bytes have the right package.

Do not arbitrarily alter module packages or bypass access controls just to "make it run".

## 5. Linkage Errors: Distinguishing Class Creation, Verification, Resolution, and Initialization

### 5.1. `ClassFormatError` — Malformed Class File Structure

The JVM must read a valid `ClassFile` structure: magic bytes, constant pool, field/method tables, attributes, and format constraints. If given an arbitrary byte array that is not a class file, `defineHiddenClass` can throw `ClassFormatError` per the API contract.

~~~java
byte[] notAClass = {0x01, 0x02, 0x03};
~~~

This is not a valid class file. **`ClassFormatError` is a subclass of `LinkageError`**; do not catch `IllegalArgumentException` expecting it to handle all malformed bytes.

In practice, recheck how bytes are read (not accidentally reading `.java` source/text/JSON), bytecode generation, file length, and class file checksums.

### 5.2. `UnsupportedClassVersionError` — Unsupported Class File Version

A class file has a **major/minor version**. If the runtime does not support the version in the bytes, the API can throw `UnsupportedClassVersionError`, a branch of `ClassFormatError`/`LinkageError`.

For example, Java 17 typically uses class-file major version 61; Java 15 uses major version 59. These are **illustrative milestones**; in real environments, check with `javap -verbose` or build tool metadata.

Do not fix this by arbitrarily editing the 2 version bytes of a newer file into an older version. The **proper solution** is to use a JDK supporting the class file or recompile with `javac --release <target>` and target-compatible APIs.

### 5.3. `VerifyError` — Bytecode Fails Verification

A class file can be **structurally** valid yet invalid under JVM type and execution-flow rules, such as stack manipulation, method descriptors, access/type constraints, or mismatched stack map frames.

When JVM verification fails, `VerifyError` can occur. This is a **bytecode/runtime error**, not a checked exception of `Lookup`. The bytecode generator must be fixed and tested on the target JDK.

### 5.4. `IncompatibleClassChangeError` and `ClassCircularityError`

The `defineHiddenClass` specification mentions typical cases:

- `IncompatibleClassChangeError` when a type declared as **superclass** is actually an interface, or a type declared as **superinterface** is not an interface.
- `ClassCircularityError` when a circular inheritance/implementation cycle exists while resolving types.

These are consistency errors in class structure and linked dependencies. They cannot be fixed merely by granting full privilege to the lookup.

### 5.5. Resolution/Linkage Errors Caused by Dependencies

Symbolic references in a class file may refer to superclasses, interfaces, fields, methods, or other classes. When a dependency is missing or binary versions are incompatible, the JVM can throw errors in the `LinkageError` family, such as:

- `NoClassDefFoundError`: a required class cannot be found/defined at runtime or was previously marked with failed initialization.
- `NoSuchMethodError` / `NoSuchFieldError`: bytecode references a member absent from the actual runtime definition.
- `IllegalAccessError`: symbolic access is not permitted at runtime.
- `IncompatibleClassChangeError`: a type/member contract changed incompatibly.

**Important note:** some symbolic references are resolved **lazily**. Therefore, `defineHiddenClass(bytes, false)` returning successfully **does not prove** that every method of the hidden class will execute without error. Failures may trigger at `find...`, on invoke, or when the class is actually used, depending on dependencies and JVM resolution strategy.

### 5.6. Class Initialization: `ExceptionInInitializerError` Differs from Verification

If `initialize=true`, `defineHiddenClass` also asks the JVM to **initialize** the new hidden class. Code in static field initializers or `static { ... }` blocks can throw exceptions.

~~~java
public class BrokenInitializer {
    static {
        if (System.nanoTime() != Long.MIN_VALUE) {
            throw new IllegalStateException("init failed");
        }
    }
}
~~~

This is **illustrative code**, not a full runnable program. The `if` ensures the compiler accepts that the initializer can complete normally along static analysis paths; when the condition holds at runtime, it throws the exception.

If a static initializer throws a non-`Error` exception, the JVM normally wraps it in **`ExceptionInInitializerError`**. This is a subclass of `LinkageError` and holds the root cause via `getCause()`. If the initializer throws an `Error`, propagation rules differ; it is not guaranteed that every initializer failure is an `ExceptionInInitializerError`.

If `initialize=false`, the JVM **does not proactively run `<clinit>` immediately at definition time**. However, the class is still linked, and later use can trigger the failing initialization. Once initialization fails, subsequent attempts to use that runtime class identity can result in `NoClassDefFoundError`.

### 5.7. Do Not Use `catch (Exception e)` Expecting to Catch All Linkage Errors

Simplified hierarchy:

~~~text
Throwable
├── Exception
│   ├── RuntimeException
│   │   └── IllegalArgumentException
│   └── IllegalAccessException
└── Error
    └── LinkageError
        ├── ClassFormatError
        │   └── UnsupportedClassVersionError
        ├── VerifyError
        ├── IncompatibleClassChangeError
        │   └── IllegalAccessError
        ├── ClassCircularityError
        ├── NoClassDefFoundError
        └── ExceptionInInitializerError
~~~

Hence:

- `catch (IllegalAccessException e)` handles declared privilege errors.
- `catch (IllegalArgumentException e)` handles invalid input/package cases.
- `catch (LinkageError e)` can be used at a **class-generation boundary** to log and propagate the failure to an orchestrator, but should not **swallow the error** and continue as if the class had been created successfully.
- `catch (Exception e)` **does not catch** `LinkageError`, `VerifyError`, `ClassFormatError`, etc.
- `catch (Throwable e)` also catches severe conditions like `OutOfMemoryError`; avoid using it broadly to "self-recover".

## 6. Runnable Demo: Distinguishing Privileges, Package, Malformed Class-Files, and Initializers

The following example is designed for **JDK 17+** and produces **intentional, controlled** error scenarios. No bytecode-generation library outside the JDK is required.

Create the file tree:

~~~text
project/
├── HiddenErrorsDemo.java
├── ValidTemplate.java
├── FailingInitTemplate.java
└── foreign/
    └── ForeignTemplate.java
~~~

Run the compile commands below inside the `project/` directory.

### File 1 — `ValidTemplate.java`

~~~java
public class ValidTemplate {
    public static String message() {
        return "ready";
    }
}
~~~

This is a valid class file in the **unnamed package**. The demo reads `ValidTemplate.class` bytes to create a new hidden class; it does not need to instantiate the named `ValidTemplate` class.

### File 2 — `FailingInitTemplate.java`

~~~java
public class FailingInitTemplate {
    static {
        if (shouldFail()) {
            throw new IllegalStateException("init failed");
        }
    }

    private static boolean shouldFail() {
        return true;
    }
}
~~~

This is a valid class file in the unnamed package, yet `<clinit>` throws `IllegalStateException` at runtime. The compiler accepts the `static` block because the condition is not a compile-time constant expression.

### File 3 — `foreign/ForeignTemplate.java`

~~~java
package foreign;

public class ForeignTemplate {
    public static void work() {
    }
}
~~~

This class belongs to **package `foreign`**, distinct from `HiddenErrorsDemo`'s package. Its bytes are used solely to reproduce `IllegalArgumentException`.

### File 4 — `HiddenErrorsDemo.java`

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenErrorsDemo {
    public static void main(String[] args) throws Throwable {
        byte[] valid = Files.readAllBytes(
                Path.of("ValidTemplate.class"));
        byte[] foreign = Files.readAllBytes(
                Path.of("foreign", "ForeignTemplate.class"));
        byte[] failingInit = Files.readAllBytes(
                Path.of("FailingInitTemplate.class"));

        MethodHandles.Lookup trusted = MethodHandles.lookup();

        // 1. Public lookup lacks full privilege access.
        try {
            MethodHandles.publicLookup()
                    .defineHiddenClass(valid, false);
        } catch (IllegalAccessException expected) {
            System.out.println("ACCESS: IllegalAccessException");
        }

        // 2. Class bytes belong to package foreign, lookup is in unnamed package.
        try {
            trusted.defineHiddenClass(foreign, false);
        } catch (IllegalArgumentException expected) {
            System.out.println("PACKAGE: IllegalArgumentException");
        }

        // 3. Bytes are not a valid ClassFile.
        try {
            trusted.defineHiddenClass(
                    new byte[]{0x01, 0x02, 0x03}, false);
        } catch (ClassFormatError expected) {
            System.out.println("FORMAT: ClassFormatError");
        }

        // 4. Major version 32767 exceeds current JDKs.
        byte[] futureVersion = valid.clone();
        futureVersion[6] = (byte) 0x7f;
        futureVersion[7] = (byte) 0xff;
        try {
            trusted.defineHiddenClass(futureVersion, false);
        } catch (UnsupportedClassVersionError expected) {
            System.out.println("VERSION: UnsupportedClassVersionError");
        }

        // 5. Initialization error when initialize=true.
        try {
            trusted.defineHiddenClass(failingInit, true);
        } catch (ExceptionInInitializerError expected) {
            System.out.println(
                    "INIT: " + expected.getCause()
                            .getClass().getSimpleName());
        }

        // 6. Success case.
        MethodHandles.Lookup hiddenLookup =
                trusted.defineHiddenClass(valid, false);
        Class<?> hiddenType = hiddenLookup.lookupClass();

        MethodHandle message = hiddenLookup.findStatic(
                hiddenType,
                "message",
                MethodType.methodType(String.class));

        System.out.println("HIDDEN: " + hiddenType.isHidden());
        System.out.println("CALL: " + (String) message.invokeExact());
    }
}
~~~

### Compiling and Running

~~~bash
javac ValidTemplate.java FailingInitTemplate.java foreign/ForeignTemplate.java HiddenErrorsDemo.java
java HiddenErrorsDemo
~~~

**Expected stdout, matching the program's deliberate conditions:**

~~~text
ACCESS: IllegalAccessException
PACKAGE: IllegalArgumentException
FORMAT: ClassFormatError
VERSION: UnsupportedClassVersionError
INIT: IllegalStateException
HIDDEN: true
CALL: ready
~~~

Explanation:

1. `publicLookup()` lacks full privilege, so the API throws `IllegalAccessException`.
2. `ForeignTemplate` is a valid class file yet belongs to package `foreign`, so the **same package** condition fails, causing `IllegalArgumentException`.
3. A three-byte array is not a `ClassFile`, so the JVM reports `ClassFormatError`, a kind of `LinkageError`.
4. The original class bytes are valid; we only changed **major version** to `0x7fff` (32767), unsupported by modern JDKs, yielding `UnsupportedClassVersionError`. Editing this byte is solely for **error illustration**, never a way to make production bytecode compatible.
5. `FailingInitTemplate` has an initializer throwing `IllegalStateException`; with `initialize=true`, the JVM runs the initializer of the **new hidden class** and reports `ExceptionInInitializerError` whose cause is `IllegalStateException`. The code prints only the cause name.
6. `trusted.defineHiddenClass(valid, false)` creates a valid hidden class. `findStatic` receives the created `Class<?>` rather than using a binary name from another class, and the method handle invokes `message()` returning `ready`.

**Execution requirement:** the working directory must contain the `.class` files generated by `javac`. If run from another directory, `NoSuchFileException` is simply a file-path error, not a `defineHiddenClass` error. This codebase uses no preview features. No assumptions are made about the dynamic suffix of the hidden class name.

A Java 15 compatibility check (with a JDK supporting `--release 15`) is:

~~~bash
javac --release 15 ValidTemplate.java FailingInitTemplate.java foreign/ForeignTemplate.java HiddenErrorsDemo.java
~~~

The example does not require an old Java 15 runtime; run it on a modern JDK maintained and updated by your project.

## 7. Reading Stack Traces at the Right Stage

### Case A — Insufficient Privileges

~~~text
java.lang.IllegalAccessException: ...
    at java.base/java.lang.invoke.MethodHandles$Lookup.defineHiddenClass(...)
~~~

What to inspect is the **`Lookup` origin**: who created it, whether it has `hasFullPrivilegeAccess()`, and whether it was restricted by `in`/`dropLookupMode`. This is not necessarily a class-file bytes error.

### Case B — Class Bytes in a Different Package

~~~text
java.lang.IllegalArgumentException: ...
    at java.base/java.lang.invoke.MethodHandles$Lookup.defineHiddenClass(...)
~~~

Inspect the internal class name inside the bytes, the actual package of the lookup class, and the associated loader/module. Do not wrongly fix it by renaming the file path.

### Case C — Format/Verification/Linking Errors

~~~text
java.lang.VerifyError: ...
    at ...
~~~

Or:

~~~text
java.lang.NoClassDefFoundError: ...
    at ...
Caused by: ...
~~~

Read the **specific error type** and cause chain, rather than seeing the word `Error` and blaming `IllegalArgumentException`. Depending on the stage, errors can appear during `defineHiddenClass` or at a subsequent method invocation.

### Case D — Initializer

~~~text
java.lang.ExceptionInInitializerError
    at ...
Caused by: java.lang.IllegalStateException: init failed
    at ...
~~~

In this case, inspect the code in the **static initializer**/static field initialization and the root cause. `initialize=false` may defer when the error occurs, yet **does not make broken initializer code valid**.

**The stack traces above are illustrative patterns**, not verbatim predictions of every line. Line numbers, module names, and stack frame order vary with JDK versions and how classes are generated.

## 8. Investigation Workflow in Projects Using Generated Classes

An applicable checklist:

1. **Pinpoint when the error occurs:** while reading the file, calling `defineHiddenClass`, calling `find...`, invoking a method handle, or on first class use?
2. **Record the exact exception:** `IllegalAccessException`, `IllegalArgumentException`, or a **subclass of `LinkageError`**? For initializers, inspect `getCause()`.
3. **Inspect the Lookup:** `lookupClass()`, `lookupModes()`, `hasFullPrivilegeAccess()`; do not log sensitive data. Remember full privilege is a distinct requirement for `defineHiddenClass`, stricter than some other lookup operations.
4. **Inspect the bytes:** the byte source must be a **class file**, not source/zip/text; check length, `CAFEBABE` magic, class-file version, and truncated files.
5. **Verify the package:** read `this_class` using `javap -v` or a reliable bytecode tool; compare package with the lookup class.
6. **Verify dependent classes:** superclasses/interfaces must exist and have proper types; binary versions and module graphs must not conflict.
7. **Verify bytecode verification:** if `VerifyError`, check the generator, stack frames, descriptors, and control flow.
8. **Check the initialize flag:** `true` runs static initialization during definition; `false` defers until needed. Do not flip the flag just to mask bugs.
9. **Isolate in a test environment:** reproduce with a minimal class file like the demo; do not load and execute untrusted bytes in production.
10. **Cross-check tools/builds:** ensure the compiler/bytecode generator emits a class-file version matching the running JDK.

You can inspect class files before execution:

~~~bash
javap -v ValidTemplate.class
javap -v foreign/ForeignTemplate.class
~~~

In the output, pay attention to `major version`, `this_class`, internal class name, superclass, and interfaces. This is an **offline** class file inspection step; it does not replace checking `Lookup` or runtime JVM resolution.

### Error Handling in Frameworks

At a supervised **plugin/code-generation** boundary, errors can be classified as:

~~~java
// Illustrative inside a method, assuming lookup and bytes exist.
try {
    MethodHandles.Lookup created =
            lookup.defineHiddenClass(bytes, false);
    // Store created or created.lookupClass() for use.
} catch (IllegalAccessException e) {
    // Wrong capability/lookup; report privilege configuration error.
    throw new IllegalStateException("Lookup lacks full privilege", e);
} catch (IllegalArgumentException e) {
    // Wrong class-file package/type; report input/generator error.
    throw new IllegalStateException("Invalid hidden-class context", e);
} catch (LinkageError e) {
    // Class file, VM verification, or binary dependency error.
    // Log diagnostic info and let the error propagate.
    throw e;
}
~~~

Note that the snippet above **is not a standalone runnable application**; it demonstrates classification at a trusted boundary. For `Error`s, it is recommended to **report and abort the related operation** rather than swallowing the error and continuing with a potentially invalid class state.

## 9. Common Misconceptions

| Misconception | Why it is wrong | Resolution |
| --- | --- | --- |
| "`IllegalAccessException` happens because the class bytes declare `private`" | Usually the lookup lacks **full privilege** | Check `hasFullPrivilegeAccess()` and lookup source |
| "`publicLookup()` is enough to create a public class" | `defineHiddenClass` does not use a public-only condition | Use a properly granted full-privilege lookup |
| "`IllegalArgumentException` means all bytes are malformed" | Wrong package/type differs from `ClassFormatError` | Separate package validation errors from bytecode structure errors |
| "Putting files in the same directory makes them the same package" | Package is recorded inside the bytes and lookup context | Inspect declared package / internal name |
| "`UnsupportedClassVersionError` only requires editing the version number on the class file" | Newer bytecode/APIs may be incompatible | Recompile for the right target or upgrade the JDK |
| "`VerifyError` is an ordinary Java source error" | Can result from a generator emitting invalid bytecode even if application source compiles | Inspect classfile/stack maps/descriptors |
| "`catch (Exception)` catches all LinkageErrors" | `LinkageError` belongs to the `Error` branch | You may catch `LinkageError` at boundaries to log, but do not swallow it |
| "`initialize=false` guarantees the class never fails initialization" | Initialization still runs when the class is used | Fix the static initializer and dependencies |
| "`NESTMATE` automatically grants full privilege" | The option does not fix an under-privileged lookup | Obtain a full-privilege lookup before calling |
| "Success at `defineHiddenClass` means all references resolved" | Resolution may be deferred | Test runtime calls and dependencies |
| "Use the hidden class name to resolve linkage errors manually" | Hidden classes have no binary name lookupable by ordinary loaders | Use runtime `Lookup`/`Class<?>`/method handles per contract |

## 10. Practice Exercises

**Exercise 1.** Given valid class file `byte[]`, why can `MethodHandles.publicLookup().defineHiddenClass(bytes, false)` fail even when the class file is declared `public`?

**Answer:** `defineHiddenClass` requires **full privilege access** on `Lookup`. `publicLookup()` lacks this privilege, so it throws checked `IllegalAccessException`.

**Exercise 2.** `Host` resides in package `com.app`. A bytecode generator produces class `com.runtime.Task`. Which error group is directly caused by the different package?

**Answer:** `IllegalArgumentException` if `com.app.Host`'s lookup has valid privileges yet the class bytes describe a class in another package. Generate bytes in the same package as the lookup or use a trusted definition point in the target package, rather than merely moving the file.

**Exercise 3.** A class file begins with arbitrary bytes instead of a `ClassFile` structure; should you expect `IllegalArgumentException` or `ClassFormatError`?

**Answer:** `ClassFormatError` is the specified error for bytes that are not a class file; it belongs to `LinkageError`.

**Exercise 4.** Two library versions differ such that the runtime cannot find a method referenced by the bytecode. Is this `IllegalAccessException` from `defineHiddenClass`?

**Answer:** No. This is typically a **linking/resolution error**, such as `NoSuchMethodError` when resolution occurs. Check binary compatibility/classpath/module path, not just lookup privileges.

**Exercise 5.** A hidden class has a static initializer that throws `IllegalStateException`. What is the difference between `initialize=true` and `initialize=false`?

**Answer:** `true` triggers initialization immediately in `defineHiddenClass`, which can throw `ExceptionInInitializerError`; `false` does not proactively run the initializer immediately, yet the error can still occur when the class is first used.

**Exercise 6.** Why should you not fix every error with `catch (Throwable) { }`?

**Answer:** Because it hides VM/LinkageError/OutOfMemoryError conditions and leaves the system running in an invalid state. Classify specifically, log with root causes, and let severe errors be handled at an appropriate boundary.

## 11. Official Sources and Knowledge Still in Use

- **JEP 371 — Hidden Classes (Java 15):** https://openjdk.org/jeps/371
- **Oracle Java SE 17 — MethodHandles.Lookup.defineHiddenClass():** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)
- **Oracle Java SE 17 — Class.isHidden():** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#isHidden()
- **Oracle Java SE 17 — LinkageError and subclasses:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/LinkageError.html
- **JVM Specification — Linking:** https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html
- **JVM Specification — Class file format:** https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html

**Conclusion:** distinguish **`Lookup` privilege errors** (`IllegalAccessException`), **class bytes outside a valid definition context** (`IllegalArgumentException`), and **class file / JVM linking or initialization errors** (`ClassFormatError`, `VerifyError`, `LinkageError`, `ExceptionInInitializerError`). Pinpointing the exact stage and error type leads to the right solution: providing valid capabilities, generating bytes in the right package, fixing bytecode/dependencies, or fixing static initializers.
# Lookup.defineHiddenClass and Class File Byte Arrays in Java 15+

## 1. Objective

Since **Java 15**, Java SE provides the API `MethodHandles.Lookup.defineHiddenClass(byte[] bytes, boolean initialize, ClassOption... options)` to create a **hidden class** directly from a byte array containing a valid **JVM class file** structure. This is an **official** Java feature (JEP 371) that remains present in modern Java. It is useful for frameworks, language runtimes, bytecode generators, or dynamic deployment mechanisms that need to define executable classes without publishing a **binary name** that other classes can look up like ordinary classes.

This lesson explains:

1. What the `byte[]` accepted by the API must contain; where it can come from; how to distinguish bytecode from source code.
2. What privilege context `MethodHandles.Lookup` provides, and why the hidden class must belong to the **same package** as the lookup class.
3. The meaning of the `initialize` parameter, the return value, `Class.isHidden()`, and how to use method handles to invoke methods on the new class.
4. The two options `NESTMATE` and `STRONG` along with their effects on access permissions and class lifecycle.
5. How to compile and run a Java 15+ example using solely the **standard library**, with deterministic stdout.
6. Common errors: malformed class bytes, unsupported class file versions, mismatched packages, insufficient lookup privileges, lost references, or failing class initializers.

**Modern scope:** `defineHiddenClass` remains supported; do not use legacy internal mechanisms such as `Unsafe.defineAnonymousClass`. Java 15 is a non-LTS release and is no longer an appropriate runtime for new deployments; you can compile the example with `--release 15` and run it on a modern supported JDK/JVM, such as Java 21.

## 2. What Is a Hidden Class?

An **ordinary class** defined with a binary name can be referenced by other classes in their constant pools and is typically looked up using `Class.forName("package.Name")` or `ClassLoader.loadClass(...)`.

A **hidden class** created by the JVM via `defineHiddenClass` is different:

- It is still a real **class/interface** on the JVM: it can have methods, constructors, fields, a static initializer, and a corresponding `Class<?>`; its bytecode is verified, linked, and executable.
- `Class.isHidden()` returns `true`.
- It **has no valid binary name for other classes to reference by name** in the constant pool. `Class.getName()` has a form similar to `demo.HiddenTask/0x...`, containing a `/` and a JVM-assigned suffix. The suffix is an implementation detail and must not be hard-coded.
- You cannot retrieve that same hidden class using `Class.forName`, `ClassLoader.loadClass`, or `Lookup.findClass` with the name returned by `getName()`.
- You can still retain the `Class<?>` reference, retain the `Lookup` returned by the API, create method handles, invoke methods, or instantiate objects given the right privileges and constructor type.
- By default, a hidden class **can be unloaded independently** of the class loader marked as its defining loader when no necessary references remain. Unloading behavior depends on reachability and GC, with no guaranteed timing.

**Hidden does not mean a security boundary.** Do not use hidden classes to run untrusted bytecode expecting it to be isolated, or treat them as a way to keep code secret. `Lookup` privileges, module permissions, class loaders, protection domains, and the bytecode itself still matter greatly.

### When to Use It?

Frameworks that generate code at runtime, language interpreters/JITs, or dynamic deployment tools may need to define many short-lived helper classes without wanting those classes to become named APIs callable by external applications. That is an appropriate scenario to consider hidden classes.

If you just need an ordinary Java class imported by other parts of the codebase, use a normal `class`/`interface`. If you need to load plugins with published names looked up via a class loader, hidden classes are usually not the right model.

## 3. API Signature: What Does Each Parameter Mean?

```java
MethodHandles.Lookup hiddenLookup =
        callerLookup.defineHiddenClass(bytes, initialize, options);
```

This is an **illustrative snippet**, not a standalone program. In it:

| Component | Data type | Role |
| --- | --- | --- |
| `callerLookup` | `MethodHandles.Lookup` | The class/module/package context and privileges of the defining call |
| `bytes` | `byte[]` | **Complete valid class file structure** according to the JVM Specification |
| `initialize` | `boolean` | If `true`, the JVM **initializes the class** (including static initialization) during the call; if `false`, immediate initialization is not forced |
| `options` | `ClassOption...` | Can be omitted; the primary options are `NESTMATE` and `STRONG` |
| Return value | `MethodHandles.Lookup` | A new lookup whose **lookup class is the newly defined hidden class** |

Unlike `Lookup.defineClass(byte[])` which returns a regular `Class<?>`, `defineHiddenClass` **returns a `Lookup` on the hidden class**. To obtain the class object, call `hiddenLookup.lookupClass()`; then use `hiddenLookup.findStatic(...)`, `findConstructor(...)`, or other access APIs as needed.

### 3.1. Privilege and Package Requirements

`defineHiddenClass` requires the calling `Lookup` to have **full privilege access**; otherwise, it may throw `IllegalAccessException`. In a normal class under your control, `MethodHandles.lookup()` called directly from that class is typically the proper way to obtain a Lookup. `MethodHandles.publicLookup()` lacks the privilege level needed to define a hidden class.

The internal name of the class represented in `bytes` must belong to the **same package** as the **lookup class**. With a lookup inside `demo.HiddenClassDemo`, the class file of `demo.HiddenTask` is a valid example; bytes of `other.HiddenTask` are rejected (`IllegalArgumentException`). This constraint protects access rights: you cannot arbitrarily "inject" classes into any package using a Lookup that has no authority there.

The JVM defines the hidden class with the same **runtime package**, **module**, and **protection domain** as the lookup class; the lookup class's class loader is recorded as the defining loader. Creating a hidden class is **not** equivalent to calling `ClassLoader.defineClass(...)` to add a named class to the loader's ordinary lookup table.

### 3.2. The Byte Array Must Be a Real Class File

`bytes` must contain an exact **binary class file**, not UTF-8 Java source text:

- Correct: reading a `.class` file produced by `javac`, extracting bytes of a `.class` resource inside a JAR, or generating a valid class file using a bytecode tool.
- Wrong: `"class X {}".getBytes(UTF_8)`; these are bytes of **source code**, lacking the JVM `ClassFile` structure.
- A valid `.class` file starts with the magic bytes **`CA FE BA BE`**, followed by version, constant pool, access flags, class information, methods, and attributes. Having only the right magic bytes **does not guarantee** the entire class file is valid.
- The class file needs a major/minor version supported by the current JVM. For example, compiling with `--release 15` yields **major version 59**.
- The bytecode and the references it uses must also **verify/link** successfully. Arbitrary data even with a `.class` extension can still throw errors.

Do not convert a binary class file through `new String(bytes)` and then `getBytes()`: Unicode strings and encodings can alter bytes. Use `Files.readAllBytes`, `InputStream.readAllBytes`, or a bytecode generator that returns a proper `byte[]`.

## 4. Complete Example: Reading `.class` File Bytes and Defining a Hidden Class

The example uses **two Java files in the same package `demo`**. We compile both, yet the main program **does not use the name `HiddenTask` to instantiate objects or call methods**. It only reads the class file as **resource bytes**, passes the bytes to `defineHiddenClass`, and uses the returned Lookup to call a static method.

### 4.1. Directory Structure

```text
project/
└── src/
    └── demo/
        ├── HiddenTask.java
        └── HiddenClassDemo.java
```

After compiling with `-d out`, `out/demo/HiddenTask.class` and `out/demo/HiddenClassDemo.class` will exist.

### 4.2. File `src/demo/HiddenTask.java`

```java
package demo;

class HiddenTask {
    static {
        System.out.println("HiddenTask initialized");
    }

    public static String greet(String name) {
        return "Hello, " + name;
    }
}
```

This class is **only a template for the compiler to emit bytes**. When calling `defineHiddenClass` with its bytes, the JVM defines a **new** class with its own identity and hidden name. The class is not `public`, and declaring it in package `demo` satisfies the lookup's same-package rule.

The static initializer prints one line so the effect of `initialize = true` can be observed.

### 4.3. File `src/demo/HiddenClassDemo.java`

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HiddenClassDemo {
    public static void main(String[] args) throws Throwable {
        byte[] classBytes;

        // Resource name relative to package demo.
        try (InputStream in = HiddenClassDemo.class
                .getResourceAsStream("HiddenTask.class")) {
            if (in == null) {
                throw new IOException("Missing HiddenTask.class resource");
            }
            classBytes = in.readAllBytes();
        }

        MethodHandles.Lookup callerLookup = MethodHandles.lookup();

        // Define + initialize; no ClassOption needed for this example.
        MethodHandles.Lookup hiddenLookup =
                callerLookup.defineHiddenClass(classBytes, true);

        Class<?> hiddenType = hiddenLookup.lookupClass();

        System.out.println("isHidden=" + hiddenType.isHidden());
        System.out.println("samePackage="
                + hiddenType.getPackageName()
                    .equals(HiddenClassDemo.class.getPackageName()));
        System.out.println("nameHasSlash="
                + hiddenType.getName().contains("/"));

        MethodHandle greet = hiddenLookup.findStatic(
                hiddenType,
                "greet",
                MethodType.methodType(String.class, String.class));

        String result = (String) greet.invokeExact("Java");
        System.out.println("result=" + result);
    }
}
```

**Notice the key lines:**

1. `getResourceAsStream("HiddenTask.class")` retrieves bytes from the **classpath**, in package `demo`; this approach is also convenient when the file is packaged in a JAR. Fetching a resource **is not loading a class by name**. `InputStream.readAllBytes()` has been available since Java 9.
2. `MethodHandles.lookup()` is called inside `HiddenClassDemo`, creating a valid lookup in package `demo` with this class's privileges.
3. `defineHiddenClass(classBytes, true)` defines **and initializes** the hidden class. The print statement in the static initializer therefore executes immediately, **before** the `isHidden` lines.
4. `hiddenLookup.lookupClass()` returns the `Class<?>` of the hidden class. Checking `isHidden()` is the standard way; `getName()` has a `/`, but **do not compare the entire name** because the suffix is unstable.
5. `hiddenLookup.findStatic(...)` accesses `greet(String)` on the hidden class. `MethodType.methodType(String.class, String.class)` represents the signature **returning `String`, taking one `String`**.
6. `invokeExact` requires the call-site signature to match the method handle's type exactly; the `(String)` cast on the result is intentional. `main` declares `throws Throwable` for the example because `MethodHandle.invokeExact` can throw `Throwable`.

### 4.4. Compiling and Running

In the `project` directory (the directory containing `src`), use a modern JDK whose compiler supports `--release 15`, such as JDK 21:

```bash
javac --release 15 -encoding UTF-8 -d out src/demo/HiddenTask.java src/demo/HiddenClassDemo.java
java -cp out demo.HiddenClassDemo
```

**Exact stdout:**

```text
HiddenTask initialized
isHidden=true
samePackage=true
nameHasSlash=true
result=Hello, Java
```

The first line is caused by `initialize = true`. Next, `Class.isHidden()` confirms the dynamically created class, the following two lines confirm the package and hidden naming rule, and finally the method handle invokes `greet` and returns the string `Hello, Java`.

**Why not print `hiddenType.getName()` directly in expected output?** The suffix of a hidden class's name can vary across JVMs/runs. If you print the entire name, you will see a form similar to `demo.HiddenTask/0x...`, but there is no fixed suffix string to put in a test.

**Checking the version:** from the same directory, run:

```bash
javap -verbose -classpath out demo.HiddenTask
```

In the output, find `major version: 59`. That is the class file version produced by `--release 15`, **not** the Java version of the running JVM. All APIs used in the example exist in Java 15 or earlier. If your JDK compiler does not support target 15, check `javac --help` and choose a supported version rather than blindly dropping compatibility options.

## 5. Why Do You Need to Keep the Returned `Lookup`?

A hidden class **does not have a normally lookupable binary name**, so you cannot rely on `Class.forName(hiddenType.getName())` to locate it again. You must keep an appropriate reference:

- The returned `MethodHandles.Lookup` to continue looking up constructors, methods, and fields in the hidden class.
- The `Class<?>` of the hidden class to read metadata and call APIs requiring a class object.
- A `MethodHandle` or an instance of the hidden class if you want to invoke behavior after the factory method finishes.

A class file named `demo.HiddenTask` can simultaneously be loaded by the class loader as an **ordinary class**, but doing so produces a `Class<?>` **different** from the hidden class obtained from the same class bytes. Do not use the source name `HiddenTask` to assume you can directly access the defined hidden class.

If a framework creates thousands of hidden classes, references must be managed to avoid holding onto classes/method handles longer than necessary. When no longer strongly reachable, a hidden class not using `STRONG` can become eligible for GC unloading; there is **no** guarantee that the JVM must unload it immediately or in a specific order.

## 6. Should `initialize` Be `true` or `false`?

### `initialize = true`

The class is defined, linked, and **initialized** right inside the `defineHiddenClass` call. If the class has a static initializer, it executes before the call returns. If the static initializer throws an error, the call can fail due to a class initialization error. The example in section 4 uses `true` to make the `HiddenTask initialized` line easy to observe.

### `initialize = false`

The class is defined and linked, but **not initialized immediately merely because of the `defineHiddenClass` call**. Later, when an action triggers class initialization according to the Java Language Specification—for example, the first invocation of an appropriate static method—the JVM can initialize the class. Creating a `MethodHandle` generally does not mean the static initializer has run; invoking the handle may trigger it.

Choose `false` when the runtime needs to control the timing of initialization; choose `true` when you want the class ready with initialized static state. Do not use `false` as a way to skip initialization altogether: if the class's code needs to execute, initialization still follows JVM rules.

**Note:** creating a hidden class is **different** from creating a Java object or invoking a constructor. Class initialization (*class initialization*) and instance construction (*instance construction*) are two separate stages.

## 7. `ClassOption.NESTMATE` and `ClassOption.STRONG`

`ClassOption` is an enum nested in `MethodHandles.Lookup`. You can pass zero options, or one/multiple options:

```java
MethodHandles.Lookup hidden = lookup.defineHiddenClass(
        classFileBytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE
);
```

This is an **illustrative code snippet** requiring `lookup` and `classFileBytes` already initialized inside a method.

| Option | Default if omitted | When passed |
| --- | --- | --- |
| `NESTMATE` | The hidden class has its own nest consisting of itself | The hidden class is added to the **same nest** as the lookup class, allowing access to private members under nestmate privileges |
| `STRONG` | The hidden class can be unloaded independently even while the loader remains reachable | The hidden class has a **strong** link with the defining class loader, like an ordinary class; longer lifetime while the loader remains reachable |

### 7.1. Nestmate Does Not Mean Bypassing All Access Checks

Java supports **nest-based access control**: classes in the same nest can access each other's private members. `NESTMATE` places the hidden class into the nest of the **lookup class**, which is useful for generated bytecode that needs to work with a host's private implementation.

Conditions for successful invocation still include **valid bytecode**, proper references, lookup privileges, and verification/linking steps. Do not assume passing `NESTMATE` automatically fixes a class file in the wrong package or allows private access on **any** arbitrary class.

### 7.2. `STRONG` and Memory Lifecycle

Do not use `STRONG` out of habit. Hidden classes are often beneficial because they can be unloaded when the framework no longer needs them. `STRONG` ties them closely to the loader's lifecycle, which can prolong retention of metadata/classes and contribute to memory pressure if many classes are created.

Conversely, if a hidden class must live alongside a runtime component for the entire lifetime of the loader, `STRONG` may be appropriate. Define lifecycle requirements clearly, measure memory usage in a real environment, and do not assume GC will run at a specific time.

## 8. Comparing `defineHiddenClass` with Ordinary Class Definition

| Property | `Lookup.defineClass(bytes)` | `Lookup.defineHiddenClass(bytes, initialize, ...)` |
| --- | --- | --- |
| Result | `Class<?>` | `Lookup` on the hidden class |
| Name for class loader lookup | Ordinary class with binary name | Hidden class **cannot be looked up by name** in the usual way |
| Input data | Class file byte array | Class file byte array |
| Package | Same package as lookup class | Same package as lookup class |
| Privilege requirement | Lookup with appropriate `PACKAGE` access | Lookup with **full privilege access** |
| Initialization during call | `defineClass` does not automatically run the initializer | Controlled via `initialize` |
| Dynamic nestmate | Uses class file metadata and ordinary class rules | Has `NESTMATE` option |
| Unloading | Subject to ordinary class loader constraints | Independently unloadable by default; `STRONG` changes the constraint |
| Suited for | Classes needing a name / linked by other components | Runtime implementation classes needing distinct identity without a public name |

`ClassLoader.defineClass` is a different mechanism from `Lookup.defineClass`, though both target defining ordinary named classes by binary name. With hidden classes, creation privileges are controlled via `Lookup`, and the class is marked hidden as soon as the JVM defines it.

## 9. Practical Error Handling

| Error / symptom | Common cause | What to check |
| --- | --- | --- |
| `ClassFormatError` | `byte[]` does not form a valid `ClassFile` structure | Read the `.class` file in binary mode, do not pass text source, do not decode/re-encode |
| `UnsupportedClassVersionError` | Class file major/minor version exceeds what the JVM supports | Use `javap -verbose` to inspect major version, check `java -version`, compile for the right target/runtime |
| `IllegalArgumentException` | Class file declares an internal name in a different package from the lookup class, or bytes do not describe a valid class/interface | Compare `package` in source/class file with the lookup class's package; verify the right file |
| `IllegalAccessException` | Lookup lacks **full privilege access** | Obtain lookup from a valid class, check `hasFullPrivilegeAccess()`; avoid `publicLookup()` |
| `VerifyError` | Bytecode violates verifier rules | Check the bytecode generator, stack maps, and method signatures |
| `LinkageError` and subclasses | Unable to link class, invalid supertype, missing dependency, or linking conflict | Check classpath/module path, supertypes, and dependencies of the class bytes |
| `ExceptionInInitializerError` | Class initializer threw an error during initialization | Check the static initializer, `initialize` parameter, and exception cause |
| `NoSuchMethodException` in `findStatic` | Name, parameter types, or return type passed to `MethodType` do not match | Use `javap`, inspect the signature in `findStatic` |
| `WrongMethodTypeException` at `invokeExact` | Java signature at the call site does not match the method handle **exactly** | Declare exact casts/argument types; use `invoke` if controlled conversion is desired |
| `NullPointerException` or resource error | Class file resource not found; `in == null` handling missing | Verify the resource actually exists on the classpath/JAR and check the relative path |
| `ClassNotFoundException` when looking up hidden name | Hidden class cannot be found again by ClassLoader/`Class.forName` by name | Retain `Lookup`, `Class<?>`, or `MethodHandle` from definition time |

Do not catch `Exception` and return `null` to "ignore" bytecode errors. Verify/link errors indicate mismatched class bytes or dependencies that must be fixed at the root. Not all `Error` types inherit from `Exception`; understand error categories and runtime recovery limits.

### Notes on Untrusted Data

Defining a class from bytes means allowing **executable code** to be run by the JVM in the privilege context of that class. **Do not accept arbitrary class-file bytes from untrusted clients or plugins and call `defineHiddenClass` directly** as if it were a harmless data parser. Hidden classes do not provide a sandbox and do not restrict I/O, networking, or execution permissions on their own.

If an application needs untrusted plugins, it must have an appropriate trust and isolation model at the process/system level; hidden classes do not replace those controls.

## 10. Using `byte[]` Outside the Build Directory

In the example, the `HiddenTask.class` resource lies in `out/demo`. However, `defineHiddenClass` itself **does not care** where you obtain the bytes, as long as the entire byte array is a valid class file in the same package:

- **On disk:** `Files.readAllBytes(Path.of("out", "demo", "HiddenTask.class"))` reads bytes directly; this depends on the working directory and build path.
- **In a JAR:** `HiddenClassDemo.class.getResourceAsStream("HiddenTask.class")` reads bytes from the classpath, as in the example; preferable when packaging.
- **From a bytecode generator:** a library/tool generates a byte array with `ClassFile` structure; you must ensure internal name, version, constant pool, stack maps, and dependencies are valid.
- **From a compiler at runtime:** you can use the Java Compiler API if the environment includes a compiler (JDK); however, it produces class file bytes rather than directly turning source strings into hidden classes via `defineHiddenClass`. Design an in-memory output manager properly if you do not want temporary files.

In modern JDKs, the **Class-File API** is a standardized option for manipulating class files on Java versions that support it. However, that API **is not part of Java 15**, so if your target is compiling with `--release 15`, use bytes generated by `javac` as in the example or a compatible, maintained bytecode library. Avoid `sun.*` internal tools or removed methods.

**Do not use `Class.forName` or `ClassLoader.loadClass` as a way to retrieve the newly created hidden class.** If you genuinely need to load the same class by an ordinary binary name, that is a different requirement and may call for ordinary class-definition mechanisms.

## 11. Pre-Project Adoption Checklist

1. **Input data:** Is `bytes` a complete valid JVM `ClassFile`, read/generated in binary form; has the class file version been checked?
2. **Package:** Is the internal name of the class bytes in the same package as the lookup class?
3. **Privileges:** Does the Lookup have **full privilege access** and the right module/trust context?
4. **Initialization:** Does `initialize` match your needs? Could the static initializer have side effects or throw errors?
5. **Access:** Have you retained `hiddenLookup` or an appropriate reference and called `findStatic`/`findConstructor` with exact signatures?
6. **Lifecycle:** Do you genuinely need `STRONG`, or do you want the hidden class to be independently unloadable by GC?
7. **Nestmate:** Enable `NESTMATE` only if generated bytecode needs nest privileges and the design genuinely permits it?
8. **Safety:** Do the class-file bytes come from a trusted source? Are generated class counts, verify errors, and JVM memory monitored?
9. **Verification:** Have you compiled with the appropriate JDK/compiler, run on a supported JVM, and verified `Class.isHidden()`, output, method signatures, and initialization state?
10. **Compatibility:** Avoid relying on the hidden name suffix, `Class.forName`, loader discovery, or assuming the JVM will unload the class immediately.

## 12. Official Documentation

- **Java SE 15 — `MethodHandles.Lookup.defineHiddenClass`**: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- **Java SE 25 — `MethodHandles.Lookup`**, to verify the API's presence in modern JDKs: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- **Java SE 15 — `MethodHandles.Lookup.ClassOption`** (`NESTMATE` and `STRONG`): https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html
- **Java SE 25 — `Class.isHidden()`**, `Class.getName()`, and metadata: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html
- **OpenJDK JEP 371 — Hidden Classes**: https://openjdk.org/jeps/371
- **JVM Specification — `ClassFile` format, magic, version, and attributes**: https://docs.oracle.com/javase/specs/jvms/se15/html/jvms-4.html

This knowledge still applies in modern Java. For new applications, choose a vendor-supported JDK/JVM, keep class bytes and Lookups within a trusted boundary, and test against the intended runtime environment.
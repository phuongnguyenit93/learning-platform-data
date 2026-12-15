# Loading and Running Transformed Results in a Test Environment

After transforming a class file, the next step is to inspect the output byte array, load the class into the JVM, and invoke the behavior under test. With the Class-File API stabilized in Java 24, the output of `ClassFile.transformClass(...)` is a `byte[]`; you can verify the bytecode first, then use a separate `ClassLoader` to define the class and test it without overwriting `.class` files currently used by the application.

The Class-File API was previewed in Java 22 (JEP 457), previewed a second time in Java 23 (JEP 466), and finalized in Java 24 (JEP 484). The examples below use the official Java 24+ API without `--enable-preview`. Class-loading mechanisms via `ClassLoader` and `MethodHandles.Lookup` are stable Java APIs, not preview features.

## 1. Testing Workflow After Transformation

A sound testing workflow consists of these steps:

1. Read the input class file and apply a `ClassTransform` to obtain a new `byte[]`.
2. Call `ClassFile.verify(byte[])` to catch structural and bytecode errors detectable by the Class-File API.
3. Load the byte array using a test class loader or `MethodHandles.Lookup` matching package requirements.
4. Instantiate objects or invoke methods to trigger class linking and initialization when needed.
5. Verify outputs, exceptions, and side effects against the application's contract.
6. Re-run on the exact JDK version, classpath/module path, and dependencies targeted for deployment.

`verify()` is an early check and does not replace actually loading and running the class. The JVM still performs verification, linking, and dependency resolution when the class is used. A class file may pass verification yet fail at runtime due to missing dependencies, module access violations, missing runtime methods, or errors in static initializers.

## 2. Preparing a Sample Class for Testing

Create `src/demo/Greeter.java`:

```java
package demo;

public class Greeter {
    private final String prefix;

    public Greeter(String prefix) {
        this.prefix = prefix;
    }

    public String greet(String name, int count) {
        return prefix + ", " + name + " x" + count;
    }
}
```

Compile the sample class and the test driver in the next section using JDK 24 or later:

```bash
javac -d out src/demo/Greeter.java src/RunTransformedClass.java
```

The sample class depends only on `java.lang.String`, so it can be loaded inside a test class loader without sharing internal classes of the `demo` package with the application's class loader.

## 3. Using a Dedicated Class Loader to Define New Bytecode

`ClassLoader#defineClass(String, byte[], int, int)` turns a byte array into a `Class<?>`. Because this method is `protected`, applications typically create a subclass to expose a class-defining helper for test code:

```java
final class ByteArrayClassLoader extends ClassLoader {
    ByteArrayClassLoader(ClassLoader parent) {
        super(parent);
    }

    Class<?> define(String binaryName, byte[] classBytes) {
        Class<?> type = defineClass(
                binaryName, classBytes, 0, classBytes.length);
        resolveClass(type);
        return type;
    }
}
```

`binaryName` is the fully qualified binary name, such as `demo.Greeter`; this name must match `this_class` in the class file. Using the overload that accepts the class name lets the JVM verify that the program is defining the intended class. Do not use the `defineClass(byte[], int, int)` overload: it has long been deprecated and replaced by the form taking a binary name.

A new class loader can define a class with the same binary name as a class already defined by another loader. Those two classes remain two distinct types because class identity is determined by both the binary name and the defining class loader. For instance, `demo.Greeter` loaded by the application loader cannot be cast directly to `demo.Greeter` loaded by `ByteArrayClassLoader`.

In the example, we call `define(...)` directly to define the test byte array. If you merely called `loadClass(name)` under default delegation, the class loader would query its parent first; the parent could return the old class of the same name and cause the test to accidentally execute untransformed bytecode.

## 4. Complete Program: Transform, Verify, Load, and Invoke a Method

Create `src/RunTransformedClass.java`. To focus on loading and running, the example uses `ClassTransform.ACCEPT_ALL` as a round-trip transform preserving the class file elements. In a real project, replace the `transform` variable with the transformation under test from the previous lesson; the verify, load, and assertion parts stay the same.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.List;

public class RunTransformedClass {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: RunTransformedClass <class-file>");
            return;
        }

        Path input = Path.of(args[0]);
        ClassFile classFile = ClassFile.of();

        // 1. Parse the original class file.
        ClassModel original = classFile.parse(input);
        String binaryName = original.thisClass()
                .asInternalName()
                .replace('/', '.');

        // 2. Apply the transform under test.
        ClassTransform transform = ClassTransform.ACCEPT_ALL;
        byte[] transformedBytes = classFile.transformClass(original, transform);

        // 3. Verify the new bytecode before loading.
        List<VerifyError> errors = classFile.verify(transformedBytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Transformed class failed verification: " + errors);
        }

        // 4. Load in a new class loader to isolate from same-named class in parent.
        ByteArrayClassLoader loader = new ByteArrayClassLoader(
                RunTransformedClass.class.getClassLoader());
        Class<?> transformedClass = loader.define(binaryName, transformedBytes);

        // 5. Instantiate and invoke the method via reflection.
        Constructor<?> constructor =
                transformedClass.getConstructor(String.class);
        Object instance = constructor.newInstance("Hello");

        Method greet = transformedClass.getMethod(
                "greet", String.class, int.class);
        Object actual = greet.invoke(instance, "Lan", 2);

        // 6. Assertion checking behavior.
        String expected = "Hello, Lan x2";
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected: " + expected + ", actual: " + actual);
        }

        System.out.println("Class: " + transformedClass.getName());
        System.out.println("Defining loader: "
                + transformedClass.getClassLoader());
        System.out.println("Result: " + actual);
        System.out.println("Transformed class test passed.");
    }

    static final class ByteArrayClassLoader extends ClassLoader {
        ByteArrayClassLoader(ClassLoader parent) {
            super(parent);
        }

        Class<?> define(String binaryName, byte[] classBytes) {
            Class<?> type = defineClass(
                    binaryName, classBytes, 0, classBytes.length);
            resolveClass(type);
            return type;
        }
    }
}
```

Run with the compiled class file:

```bash
java -cp out RunTransformedClass out/demo/Greeter.class
```

Expected output:

```text
Class: demo.Greeter
Defining loader: RunTransformedClass$ByteArrayClassLoader@...
Result: Hello, Lan x2
Transformed class test passed.
```

The address portion after `@` for the class loader varies per run. The `newInstance()` constructor call is the first active use in this example and triggers class initialization if the class has a static initializer. Calling `defineClass()` or `resolveClass()` by itself does not execute `<clinit>`.

## 5. Integrating into JUnit or a Test Framework

In JUnit, you can place the transform and load steps inside each test method, creating a fresh class loader for each run:

```java
@Test
void transformedGreeterReturnsExpectedText() throws Exception {
    byte[] transformedBytes = transformGreeter();

    var errors = ClassFile.of().verify(transformedBytes);
    assertTrue(errors.isEmpty(), () -> errors.toString());

    var loader = new ByteArrayClassLoader(getClass().getClassLoader());
    Class<?> type = loader.define("demo.Greeter", transformedBytes);

    Object instance = type.getConstructor(String.class)
            .newInstance("Hello");
    Object result = type.getMethod("greet", String.class, int.class)
            .invoke(instance, "Lan", 2);

    assertEquals("Hello, Lan x2", result);
}
```

`transformGreeter()` and `ByteArrayClassLoader` are test fixture helpers. The example illustrates how to structure tests; add JUnit imports and actual helpers according to the framework your project uses.

Some principles when adding to a test suite:

- Create a new loader for every redefinition of the same class name. A single loader cannot define the same binary name a second time; doing so throws `LinkageError`.
- Do not store `Class`, instances, `Method`, or the loader in static fields if you want the JVM to be able to reclaim the class after the test finishes. Class unloading depends on GC and does not happen immediately when a test ends.
- Test expected return values, expected exceptions, and edge-case inputs. If the transform adds instrumentation, verify how many times instrumentation is called and the ordering of side effects.
- If the transformed class implements an interface provided by the test harness, that interface must be loaded by a shared parent loader so both sides share the exact same type. Prefer `public` interface APIs as the communication boundary.

## 6. When to Use `MethodHandles.Lookup.defineClass`?

A separate class loader creates a separate runtime package. Therefore, even if two classes share the same package name, a class defined by a child loader does not have package-private access to a class in the same package defined by the parent loader. If the transformed class needs access to package-private members or must reside in the same runtime package as an existing class, consider `MethodHandles.Lookup#defineClass(byte[])`.

```java
import java.lang.invoke.MethodHandles;

// Must be called from code in the target package or using a lookup with appropriate access.
MethodHandles.Lookup lookup = MethodHandles.lookup();
Class<?> generated = lookup.defineClass(transformedBytes);
```

`Lookup#defineClass` has the following conditions:

- The lookup must have `PACKAGE` access.
- The package name in the class file must match the package of the lookup class.
- The new class shares the same class loader, runtime package, and protection domain as the lookup class.
- The method does not run the class initializer; `<clinit>` runs later when the class is initialized.

If you need a lookup for another anchor class, `MethodHandles.privateLookupIn(anchorClass, MethodHandles.lookup())` can obtain a suitable lookup when module rules permit. The module containing the target package must open the package as required for access; avoid adding broad `opens` directives unless necessary.

Choosing a loading mechanism by goal:

| Loading Approach | When Suitable | Key Limitations |
| --- | --- | --- |
| Custom `ClassLoader#defineClass` | Wanting to isolate class identity of test variants, defining multiple versions with the same name in different loaders | Separate runtime package; does not share package-private access with the parent loader |
| `MethodHandles.Lookup#defineClass` | New class needs the same loader/package as an anchor class and may require package-private access | Requires a lookup with `PACKAGE` access; class file must be in the same package as the lookup class |
| `MethodHandles.Lookup#defineHiddenClass` | Frameworks generating auxiliary implementations that do not need to be looked up by ordinary binary name | Requires full-privilege lookup, same package; returns a `Lookup` for the hidden class rather than loading a normal named class |

Hidden classes are better suited for runtime-generated implementations such as framework-internal proxies or adapters. For ordinary application testing, a custom class loader or a separate JVM process is usually easier to observe and manage.

## 7. Running in a Separate JVM Process When Closer to Deployment

A custom class loader is handy for testing multiple class variants inside the same JVM. However, if you need to verify startup, classpath/module path, system configuration, native libraries, or cross-JDK compatibility, write the byte array to a separate output directory and run a test harness in another JVM process.

One way to organize directories:

```text
build/
├── classes/              # original classes of the test harness
└── transformed-test/     # transformed bytecode
    └── demo/
        └── Greeter.class
```

Write the byte array using `Files.createDirectories(...)` and `Files.write(...)`, then run the test harness via `ProcessBuilder` with the JDK and classpath/module path to test. Do not overwrite class files in a build directory or deployment directory currently used by another process.

A separate process is appropriate when:

- You need to run the exact target JDK instead of the JDK executing the test suite.
- You need to verify module descriptors, `exports`, `opens`, service bindings, or classpath ordering.
- You want to isolate static state, system properties, shutdown hooks, and native state between runs.
- You want to test behavior across JVM startup, class loading, and process exit.

For class files intended to run on a lower JDK, compile and test on that exact JDK. A newer JDK can parse newer class files that an older runtime cannot load; parsing successfully on a developer machine does not prove compatibility at deployment time.

## 8. Distinguishing Verify, Load, Link, and Runtime Errors

Errors typically surface at different stages:

| Stage | Error Examples | Common Causes |
| --- | --- | --- |
| Parse/verify | `IllegalArgumentException`, list of `VerifyError` | Malformed class file, invalid bytecode or metadata |
| Define/load | `ClassFormatError`, `UnsupportedClassVersionError`, `NoClassDefFoundError` | Byte array is not a valid class file, major version is too new, supplied name mismatches, or missing dependency |
| Link/access | `VerifyError`, `LinkageError`, `IllegalAccessError`, `NoSuchMethodError` | Incompatible stack maps, class hierarchy, APIs, or access permissions |
| Initialize | `ExceptionInInitializerError` | Static initializer throws an exception |
| Invoke | `InvocationTargetException` via reflection | Target method throws an exception; inspect `getCause()` for the root error |

Do not lump every error into a single "invalid class file" message. Log the class name, JDK, class loader, failing stage, and root cause to isolate the problem accurately.

## 9. Limitations and Security Considerations

- **A class loader is not a security sandbox.** A class loaded by a custom loader still executes with the privileges of the JVM process and can access resources the process is permitted to use. Do not run untrusted bytecode inside the same JVM merely because you used a custom class loader.
- For bytecode supplied by users or external systems, execute it inside a separate process or container with minimal OS privileges, CPU/memory/time limits, and appropriate filesystem and network restrictions.
- `ClassFile.verify()` does not prove logic is safe, does not check all side effects, and does not replace functional testing.
- A new class loader changes class identity. Avoid direct casts between two versions with the same name defined by different loaders; communicate through interfaces or DTOs loaded by a shared parent loader.
- Do not define classes in the `java.*` package. With `defineClass`, the supplied binary name must match the name inside the class file.
- If a class requires package-private access to another class, place them in the same runtime package (same package and defining loader), or use `Lookup#defineClass` with appropriate privileges.
- Do not confuse linking with initialization: `resolveClass()` links the class; constructor invocation or the first active use triggers initialization under JVM rules.

## 10. Checklist for Testing Transformation Results

- [ ] The byte array is produced by the intended transform and has a reasonable size.
- [ ] `ClassFile.verify(bytes)` returns no errors.
- [ ] The binary name passed to `defineClass` matches `this_class`.
- [ ] The target JDK supports the class file's major/minor version.
- [ ] All dependencies can be located by the class loader and module layer.
- [ ] The class is defined in a loader matching class-identity and package-access requirements.
- [ ] Constructors and static initializers run properly without unintended side effects.
- [ ] Transformed methods return expected results and handle exceptions according to contract.
- [ ] Tests cover happy paths, boundary inputs, missing dependencies, and runtime failures.
- [ ] Untrusted bytecode is executed in an isolated process/container environment.

## References

- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): `transformClass`, `verify`, and class file processing options.
- [ClassTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html): `ACCEPT_ALL` and class transformations.
- [ClassLoader — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassLoader.html): `defineClass`, `loadClass`, `resolveClass`, and the delegation model.
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineClass`, `defineHiddenClass`, and lookup access conditions.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484): official API since Java 24 to parse, generate, and transform class files.

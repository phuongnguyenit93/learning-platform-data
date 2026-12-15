# Hidden Classes: Package, Access Permissions, and Invalid Class Files

A **hidden class** is a class or interface defined by the JVM from bytecode at runtime, typically for frameworks, dynamic code generators, or internal implementations that create many short-lived classes. The `MethodHandles.Lookup.defineHiddenClass` API was introduced in Java 15 (JEP 371) and **remains a supported API in modern Java**. Examples in this lesson use Java 17+ to match JDK releases widely used today.

This lesson focuses on three easily confused contracts: **(1) the bytecode must belong to the same package as the lookup class; (2) the lookup must have appropriate privileges, while `private` access depends on the nest; (3) malformed bytecode must be rejected by the JVM**, never treated as a valid hidden class. Tests must separate package errors, access errors, and class-file structure errors.

## 1. What Does "Hidden" Mean, and What Does It Not Mean?

Define a hidden class with:

~~~java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(
                classFileBytes, false);
Class<?> hiddenClass = hiddenLookup.lookupClass();
~~~

This is an **illustrative snippet**, placed inside a method capable of handling `IllegalAccessException`, where `classFileBytes` contains a complete valid class file. The API returns a `Lookup` pointing to the new class; `hiddenClass.isHidden()` returns `true`.

- A hidden class has no **valid binary name for other classes to reference by name**. The JVM generates an internal name with a unique suffix; `Class.getName()` typically returns a string like `demo.hidden.Template/0x...`. The suffix is unstable and **must not be hard-coded**.
- `Class.forName(hiddenClass.getName())`, `ClassLoader.loadClass(...)`, or `Lookup.findClass(...)` **cannot locate a hidden class by that name**. To use it, retain the `Class<?>`, `Lookup`, or `MethodHandle` returned at definition time.
- "Hidden" is **not** the `private` modifier and **not** a security sandbox. A hidden class still has a loader, package, module, and protection domain, and it remains subject to access control rules and bytecode verification.
- Setting `initialize = true` causes the JVM to initialize the class upon definition; `false` only defers initialization and **does not bypass definition or linking**. If the bytecode is invalid, setting `false` does not make it valid.
- By default, a hidden class can be unloaded independently by the JVM when no suitable references remain. `ClassOption.STRONG` ties its lifetime more strongly to the class loader; this option **grants neither package nor private access**. Avoid holding `Class`/`MethodHandle`/`Lookup` indefinitely if the dynamically generated class is meant to be unloadable.

Key distinction: `Lookup.defineClass(byte[])` creates a **named class** and requires `PACKAGE` access; `Lookup.defineHiddenClass(byte[], ...)` creates a **hidden class** and requires **full privilege access**. The two APIs differ in security requirements and name-lookup capabilities.

## 2. The Package Contract: Matching the Name in Bytecode to the Lookup Class

When `defineHiddenClass` is called, the JVM reads `this_class` from the `ClassFile` structure. The class name in the bytecode must share the **same package name** as `lookup.lookupClass()`; the JVM uses the lookup class's class loader, runtime package, module, and protection domain to define the hidden class.

Examples:

| Lookup class | Class in `byte[]` (name embedded in `this_class`) | Result |
| --- | --- | --- |
| `demo.hidden.HiddenLab` | `demo.hidden.Template` | Valid if other conditions are met |
| `demo.hidden.HiddenLab` | `demo.other.ForeignTemplate` | `IllegalArgumentException` due to different package |
| `demo.hidden.HiddenLab` | `Template` in the unnamed package | `IllegalArgumentException` due to different package |
| `demo.hidden.HiddenLab` | Truncated/corrupted bytecode | `ClassFormatError` (inspect structural error, do not infer package) |

A **runtime package** is not merely a directory path or a `package` line in a Java source file: at the JVM level, a runtime package's identity is also bound to its **defining class loader**. When defining a hidden class with a valid lookup, the JVM assigns the loader and module matching the lookup class. You cannot place a `.class` file in another folder to "bypass" the package name encoded in `this_class`.

Additional notes:

- `Class.getPackageName()` on a hidden class still returns its actual package, e.g. `demo.hidden`; this should be asserted in tests.
- The `/0x...` suffix of `Class.getName()` is JVM-generated for hidden classes, **not a package**; do not use this suffix for package comparisons.
- One valid source class file can be used to define **multiple distinct hidden classes**. Do not write tests expecting names or identities of separate hidden classes to be equal.
- Matching package names **as strings** is not enough to infer access rights between two arbitrary classes defined by **two different class loaders**. Always check the runtime package and actual loader environment.

## 3. Lookup Privileges, Package-Private, and Private/Nestmate Access

`MethodHandles.Lookup` is a capability object bound to a lookup class and `lookupModes`. `defineHiddenClass` requires a lookup with **full privilege access** — meaning both `PRIVATE` **and** `MODULE` access. If privileges are insufficient, the API throws `IllegalAccessException`, even when `byte[]` is a valid class file.

- `MethodHandles.lookup()` called **directly inside the owning class** normally yields a lookup with full privileges for that class.
- `MethodHandles.publicLookup()` only has limited public access and **cannot be used** to define a hidden class.
- `lookup.in(Other.class)` can drop privileges; it is not a way to "escalate privileges." `dropLookupMode(...)` likewise only removes privileges.
- `MethodHandles.privateLookupIn(target, callerLookup)` has module and `opens` requirements. In particular, when teleporting a lookup **across a module boundary**, the returned lookup may lose `MODULE` access, so even if it has private access to the target, it still **lacks full privilege** to define a hidden class. The clean solution is usually to have a class inside the **target module** expose a trusted factory.

### Same Package vs. Same Nest

| Member to access | Hidden class in same runtime package | Effect of `ClassOption.NESTMATE` |
| --- | --- | --- |
| `public` | Follows normal JVM/module access rules; the hidden class itself still cannot be looked up by name | Not required for public access |
| No modifier (*package-private*) | Accessible if in the same runtime package | Not required |
| `protected` | Depends on same package or subclass relationship and JVM rules | Does not automatically bypass `protected` rules |
| `private` of **another class** | Same package alone is insufficient | Grants `private` access **if the hidden class is added to the same valid nest** |

A hidden class is **by default in its own nest**. Passing `MethodHandles.Lookup.ClassOption.NESTMATE` places it in the nest of the **lookup class**; members of the same nest can then access each other's `private` members. Do not confuse `NESTMATE` with automatic `private` access across the entire package or all modules.

Additionally, the `Lookup` returned by `defineHiddenClass` has full privilege on the **newly defined hidden class**. That does not mean it can access `private` members of any other class; nest and member access rules still apply. If a framework accepts bytecode from untrusted sources, never grant privileged lookups or `NESTMATE` indiscriminately. The bytecode verifier is not a sandbox.

## 4. Standalone Runnable Program: 5 Contracts to Test

The example below uses **JDK 17+** and needs no external libraries. Create three files with the exact names and directories shown. The first file creates a lookup directly within package `demo.hidden`.

**File `src/demo/hidden/HiddenLab.java`:**

~~~java
package demo.hidden;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class HiddenLab {
    static String packageMessage() {
        return "package-ok";
    }

    private static String secret() {
        return "private-ok";
    }

    static byte[] classBytes(String resource) throws IOException {
        ClassLoader loader = HiddenLab.class.getClassLoader();
        try (InputStream input = loader.getResourceAsStream(resource)) {
            if (input == null) {
                throw new IOException("Missing class resource: " + resource);
            }
            return input.readAllBytes();
        }
    }

    static String invokeStaticString(
            MethodHandles.Lookup lookup,
            Class<?> owner,
            String name) throws Throwable {
        MethodHandle handle = lookup.findStatic(
                owner, name, MethodType.methodType(String.class));
        return (String) handle.invokeExact();
    }

    public static void main(String[] args) throws Throwable {
        byte[] local = classBytes("demo/hidden/Template.class");
        MethodHandles.Lookup host = MethodHandles.lookup();

        // Success: bytecode is in the right package and host has full privilege.
        MethodHandles.Lookup hiddenLookup =
                host.defineHiddenClass(local, false);
        Class<?> hidden = hiddenLookup.lookupClass();
        System.out.println("hidden=" + hidden.isHidden());
        System.out.println("package=" + hidden.getPackageName());
        System.out.println("package member=" +
                invokeStaticString(hiddenLookup, hidden, "message"));

        // Same package but NOT same nest: lacks private access.
        try {
            invokeStaticString(hiddenLookup, HiddenLab.class, "secret");
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println(
                    "private without NESTMATE=IllegalAccessException");
        }

        // With NESTMATE: hidden class joins HiddenLab's nest.
        MethodHandles.Lookup nestmate = host.defineHiddenClass(
                local, false, MethodHandles.Lookup.ClassOption.NESTMATE);
        System.out.println("private with NESTMATE=" +
                invokeStaticString(nestmate, HiddenLab.class, "secret"));

        // Hidden class cannot be found by its JVM-generated dynamic name.
        try {
            Class.forName(hidden.getName());
            throw new AssertionError("Expected ClassNotFoundException");
        } catch (ClassNotFoundException expected) {
            System.out.println("Class.forName=ClassNotFoundException");
        }

        // Lookup lacks full privileges.
        try {
            MethodHandles.publicLookup().defineHiddenClass(local, false);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("public lookup=IllegalAccessException");
        }

        // Valid class file but from a different package.
        byte[] foreign = classBytes("demo/other/ForeignTemplate.class");
        try {
            host.defineHiddenClass(foreign, false);
            throw new AssertionError("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            System.out.println("other package=IllegalArgumentException");
        }

        // Truncated/corrupted bytecode, not a valid ClassFile structure.
        try {
            host.defineHiddenClass(new byte[] {0, 1, 2, 3}, false);
            throw new AssertionError("Expected ClassFormatError");
        } catch (ClassFormatError expected) {
            System.out.println("invalid bytes=ClassFormatError");
        }
    }
}
~~~

**File `src/demo/hidden/Template.java`:**

~~~java
package demo.hidden;

final class Template {
    static String message() {
        return HiddenLab.packageMessage();
    }
}
~~~

Class `Template` calls the non-`public` method `packageMessage` on `HiddenLab`, serving as a practical example of **package-private access**. Once defined as a hidden class in the same runtime package, this code is allowed to invoke that method.

**File `src/demo/other/ForeignTemplate.java`:**

~~~java
package demo.other;

public final class ForeignTemplate {
}
~~~

Compile and run from the directory containing `src`, using JDK 17 or newer:

~~~bash
javac --release 17 -d out src/demo/hidden/HiddenLab.java src/demo/hidden/Template.java src/demo/other/ForeignTemplate.java
java -cp out demo.hidden.HiddenLab
~~~

**Expected stdout** using these files in a standard Java 17+ environment:

~~~text
hidden=true
package=demo.hidden
package member=package-ok
private without NESTMATE=IllegalAccessException
private with NESTMATE=private-ok
Class.forName=ClassNotFoundException
public lookup=IllegalAccessException
other package=IllegalArgumentException
invalid bytes=ClassFormatError
~~~

Notice that the program **does not** print `hidden.getName()` because the suffix can vary between runs. Every failure branch catches the **expected exception type**; if it unexpectedly succeeds, the program throws `AssertionError` so the test does not falsely report PASS.

For the `private` case, both hidden classes are defined from the **same bytes**. The branch without `NESTMATE` cannot obtain a method handle to `HiddenLab.secret()`; the branch with `NESTMATE` gains access because it belongs to the right nest. This demonstrates that permission errors are independent of whether the class file itself is valid.

## 5. Classifying Invalid Class Files and When the JVM Rejects Them

Not every `defineHiddenClass` failure means "corrupted bytecode." Per the API contract, distinguish:

| Situation | Error type to test | Interpretation and remediation |
| --- | --- | --- |
| `byte[]` does not form a valid `ClassFile` structure (bad magic, truncated, corrupted constant pool) | `ClassFormatError` | Fix bytecode generation/reading; ensure no partial reads |
| Major/minor class-file version unsupported by current JVM | `UnsupportedClassVersionError` | Use the right target JDK or emit the proper class-file version; do not edit headers arbitrarily |
| `this_class` belongs to a different package than the lookup class | `IllegalArgumentException` | Regenerate the embedded class name or place the factory/lookup in the appropriate package |
| Bytecode does not represent a normal class/interface, e.g. `ACC_MODULE` flag | `IllegalArgumentException` | Do not use `module-info.class` as a hidden class |
| Lookup lacks full privilege | `IllegalAccessException` | Call from an authorized owner or fix lookup provisioning design |
| Structurally valid class file whose bytecode fails verification | `VerifyError` | Check stack map frames, types, control flow, and code generator |
| Declared superclass is an interface or superinterface is a class | `IncompatibleClassChangeError` | Inspect generated hierarchy and dependencies |
| Class/interface introduces direct or indirect inheritance circularity | `ClassCircularityError` | Fix the inheritance graph |
| Cannot link for another reason | `LinkageError` or appropriate subclass | Check classpath/module path, references, and linking |
| `bytes` or a required parameter is `null` | `NullPointerException` | Validate inputs before calling |
| Attempting to find a hidden class via `Class.forName` | `ClassNotFoundException` **from the name lookup call**, not a class-creation error | Keep `Class`/`Lookup`/`MethodHandle`; avoid name lookup |

**Important distinction:** `UnsupportedClassVersionError` is a subclass of `ClassFormatError` in the JVM error hierarchy. If you want to assert the exact error class in tests, use `assertThrowsExactly` (when supported by the test framework) or inspect the exception class directly. `VerifyError` and `LinkageError` are `Error` subclasses because the JVM is defining/linking classes; do not catch broad `Exception` and mistake them for data errors.

`defineHiddenClass` defines and **links** the class; some references, instructions, and initialization may be checked or resolved later when the code executes. Hence tests should not only check "defined successfully" but also invoke actual methods on the hidden class. If `initialize=true` and the static initializer fails, `ExceptionInInitializerError` may be observed; that is an initialization issue, distinct from `ClassFormatError`.

Do not hard-code tests against internal HotSpot message strings for these errors: the **exception type** and trigger conditions matter far more than messages that may vary across JVMs, vendors, or versions.

## 6. JUnit Integration: Splitting Each Branch into Independent Tests

Once you have the three example files from Section 4, you can add the following test class at **`src/test/java/demo/hidden/HiddenClassContractTest.java`** with JUnit Jupiter and your build tool configured. This is a **JUnit project test class**, not run directly via the `java` command.

~~~java
package demo.hidden;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.lang.invoke.MethodHandles;
import org.junit.jupiter.api.Test;

class HiddenClassContractTest {
    @Test
    void samePackageProducesHiddenClass() throws Exception {
        byte[] bytes = HiddenLab.classBytes(
                "demo/hidden/Template.class");
        Class<?> hidden = MethodHandles.lookup()
                .defineHiddenClass(bytes, false)
                .lookupClass();

        assertTrue(hidden.isHidden());
        assertEquals("demo.hidden", hidden.getPackageName());
    }

    @Test
    void differentPackageIsRejected() throws IOException {
        byte[] bytes = HiddenLab.classBytes(
                "demo/other/ForeignTemplate.class");

        assertThrows(IllegalArgumentException.class, () ->
                MethodHandles.lookup().defineHiddenClass(bytes, false));
    }

    @Test
    void publicLookupCannotDefineHiddenClass() throws IOException {
        byte[] bytes = HiddenLab.classBytes(
                "demo/hidden/Template.class");

        assertThrows(IllegalAccessException.class, () ->
                MethodHandles.publicLookup()
                        .defineHiddenClass(bytes, false));
    }

    @Test
    void malformedClassFileIsRejected() {
        byte[] bytes = {0, 1, 2, 3};

        assertThrows(ClassFormatError.class, () ->
                MethodHandles.lookup().defineHiddenClass(bytes, false));
    }
}
~~~

To make tests meaningful:

1. Use the **same JDK runtime** that the product actually supports and a test runner supporting that JDK; with `--release 17`, the runtime JDK must be Java 17+.
2. Separate fixtures for `Template.class`, `ForeignTemplate.class`, and malformed byte arrays; change **one condition** per test so failures are diagnostic.
3. Test **both the success case and failure branches** rather than asserting only `isHidden()`. Specifically for `NESTMATE`, test both denial without the option and access granted with it.
4. Do not write tests assuming a fixed suffix on the hidden class name; you may check `isHidden()`, `getPackageName()`, and that `Class.forName` fails to find it.
5. When testing class-file version or verifier errors, generate controlled fixtures with a reliable bytecode assembler/generator, store the generated fixture with its version config, and test on the matching JDK. Do not create fixtures by randomly flipping header bytes and assuming it triggers only one specific error.

Test frameworks typically support `assertThrows` for JVM errors (you can pass `ClassFormatError.class` or `VerifyError.class`). It checks for the specified type or any subtype; if you need to distinguish subclasses precisely, use the exact-type assertion supported by your framework version.

## 7. Notes When Writing Hidden-Class Generation Code in Real Projects

**Do not confuse privileges with packages:** if the input is `demo.other.ForeignTemplate.class`, switching from `publicLookup()` to a privileged lookup only resolves the privilege check; it does not change `this_class` into `demo.hidden`. Conversely, bytecode with the right package still fails if the lookup lacks full privilege.

**Do not use hidden classes to expose public APIs by name:** third-party code cannot declare `extends SomeHidden`, fields, or parameter types referencing a hidden class name via the normal constant pool. If you need a stable/named API, consider an ordinary class or a public interface implemented by the hidden class, passing valid object instances or method handles.

**Do not rely on file paths to determine packages:** compilers and generators embed `this_class` inside the bytecode; reading a file from `demo/hidden` whose bytecode actually specifies `demo/other` will still be rejected.

**Do not grant full privileges to untrusted data:** full-privilege `Lookup` and `NESTMATE` are sensitive capabilities. Validate bytecode sources, restrict where lookups are issued, and bound module scopes; class verification protects JVM program validity, not security against malicious code.

**Do not use superseded approaches:** avoid internal/unsupported anonymous-class APIs in `sun.misc.Unsafe`. For hidden-class needs today, use `Lookup.defineHiddenClass` or `defineHiddenClassWithClassData` (available since Java 16 when attaching class data) and official module/lookup mechanisms.

**Do not swallow errors with overly broad exceptions:** `IllegalArgumentException` indicates wrong package/class kind; `IllegalAccessException` indicates insufficient privileges; `ClassFormatError` indicates invalid bytecode structure; `VerifyError` indicates bytecode constraint violations. Useful diagnostic context includes the lookup class, module, expected package, bytecode source, and class-file version, without leaking sensitive payloads or secrets.

## 8. Testing Checklist Before Marking PASS

- [ ] Call `MethodHandles.lookup()` in the authorized class/module; `lookup.hasFullPrivilegeAccess()` is true at definition time.
- [ ] Bytecode is valid, class-file version is supported by the target JVM, and `this_class` belongs to the lookup class's package.
- [ ] Tests verify `hidden.isHidden()`, `hidden.getPackageName()`, and do not depend on the suffix of `hidden.getName()`.
- [ ] Tests confirm `package-private` methods work in the same runtime package; `private` tests clearly distinguish with vs. without `NESTMATE`.
- [ ] Tests cover under-privileged lookup -> `IllegalAccessException`; wrong package -> `IllegalArgumentException`; corrupted bytes -> `ClassFormatError`.
- [ ] For bytecode generators, also test version, verifier, linkage, and initialization errors as appropriate—both at definition time and at execution time.
- [ ] Do not use `Class.forName` or `ClassLoader.loadClass` to retrieve the hidden class; use the retained `Class`, `Lookup`, or `MethodHandle`.
- [ ] Run the suite on the actual JDK supported by the application, matching module boundaries and class loaders used in deployment.

Only when the three branches—**different package**, **insufficient lookup privilege**, and **malformed class file**—are tested independently do failure signals carry clear diagnostic meaning. Only once same-package execution, package-private access, and `NESTMATE` work properly do you have solid confirmation that hidden classes work validly on your target JDK.

## Official Documentation

- [Java SE 25 – MethodHandles.Lookup.defineHiddenClass, privileges, package, NESTMATE, and exceptions](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...))
- [Java SE 25 – MethodHandles.Lookup and module access checks](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Java SE 25 – Class.isHidden()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#isHidden())
- [Java Virtual Machine Specification – The class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html)
- [Java Virtual Machine Specification – Loading, Linking, and Initializing](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html)
- [OpenJDK JEP 371 – Hidden Classes (Java 15)](https://openjdk.org/jeps/371)

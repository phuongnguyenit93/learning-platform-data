# Testing Valid Access, Wrong Package, and Insufficient Privileges When Defining Hidden Classes (Java 15+)

## 1. Lesson objectives

Since Java 15, **hidden classes** have been an official JVM feature. A common use case is a framework generating an implementation class at runtime without wanting that class to have a binary name discoverable by ordinary class-loading mechanisms. The central API is:

~~~java
MethodHandles.Lookup.defineHiddenClass(
        byte[] bytes,
        boolean initialize,
        MethodHandles.Lookup.ClassOption... options)
~~~

The method returns a **new `MethodHandles.Lookup`** whose `lookupClass()` is the newly created hidden class. It does **not** arbitrarily take any class file and define it in any package: Java checks **`Lookup` privileges**, **the package of the class name inside the class file**, and bytecode verification/linkage rules.

This topic focuses on **three distinct test branches**:

1. **Valid access:** `Lookup` has *full privilege* and the bytes belong to **the same package** as `lookupClass()`. Expected result: hidden class creation succeeds, and a `MethodHandle` can be obtained for an appropriate method.
2. **Wrong package:** `Lookup` has sufficient privileges, yet the class file contains a class name from a different package. Expected result: `IllegalArgumentException`.
3. **Insufficient privileges:** bytes are valid and in the right package, yet `Lookup` lacks full privileges. Expected result: `IllegalAccessException`.

Because the parent section is **Access and nests**, this lesson also tests another easily confused condition: **same package does not mean same nest**. For a hidden class to access `private` members of the host class via nestmate permissions, `ClassOption.NESTMATE` must be specified when appropriate.

The practice code uses APIs **still supported in modern Java**, runs on **JDK 17 or later**, and requires neither preview mode nor internal APIs.

## 2. Concepts to understand before testing

### Lookup is the access-checking context

`MethodHandles.lookup()` returns a `Lookup` based on **the class actually invoking the method** (*caller-sensitive*). The `Lookup` object carries the class context, module context, and **lookup modes** used to check permissions when creating a `MethodHandle` or defining a class.

~~~java
MethodHandles.Lookup owner = MethodHandles.lookup();

Class<?> context = owner.lookupClass();
boolean hasAllRights = owner.hasFullPrivilegeAccess();
~~~

In current API terminology, **full privilege access** requires having both **`PRIVATE` and `MODULE`** modes. That is a prerequisite for `defineHiddenClass(...)`. Conversely, `publicLookup()` intentionally has limited capabilities, and `dropLookupMode(...)` only **reduces** privileges and never restores them.

A `Lookup` is not a "password" stored as a string. It is a **capability object**: passing a privileged `Lookup` or `MethodHandle` to other code can unlock operations the recipient could not perform on its own.

### Package, runtime package, module, and nest are distinct

| Concept | Meaning when testing hidden classes |
| --- | --- |
| **Package recorded in the class file** | The internal name of the class must belong to the package matching `lookupClass()` of the `Lookup` used to define it. This is a condition on the class bytes, not merely the file's location on disk. |
| **Runtime package** | The JVM views a package in relation to its defining class loader; runtime packages govern `package-private` access. |
| **Module** | A hidden class is defined in the lookup class's module. Cross-module access between named modules is further governed by JPMS `reads`, `exports`, and `opens` rules. |
| **Nest** | A group of classes allowed to access each other's `private` members via the nestmate mechanism. **Sharing a package or module does not automatically create a nest relationship.** |

Under the Java Language Specification / JVM rules, a `private` member is generally available only to the class itself and valid nestmates. Therefore, **defining a hidden class successfully** and **accessing the host class's private members successfully** are **two separate checks**.

## 3. Error outcomes to predict upfront

| Isolated scenario | Byte data | `Lookup` | Expected outcome |
| --- | --- | --- | --- |
| Success | Class file `demo.access.HiddenAccessChecks$Template` | `MethodHandles.lookup()` called from `demo.access.HiddenAccessChecks` | `defineHiddenClass` succeeds, `isHidden()==true`. |
| Wrong package | Class file `demo.foreign.ForeignTemplate` | Same `owner` **with full privilege** | `IllegalArgumentException`. |
| Insufficient privilege (public-only) | Local bytes **in right package** | `MethodHandles.publicLookup()` | `IllegalAccessException`. |
| Insufficient privilege after dropping mode | Local bytes **in right package** | `owner.dropLookupMode(PRIVATE)` | `IllegalAccessException`. |
| Not a nestmate | Hidden class created successfully, **without** `NESTMATE` | Hidden class's `Lookup` | Looking up host's `private` fails with `IllegalAccessException`. |
| Nestmate | Hidden class created with `ClassOption.NESTMATE` | Newly created hidden class's `Lookup` | Can create a handle to host's `private` when other access conditions hold. |

**Important when designing tests:** keep **only one invalid condition** in each negative test case. If an operation uses both wrong-package bytes and an under-privileged `Lookup`, do not assert that Java must report the "wrong package" exception first: checks happen in a specific order, and one failure can mask the failure you meant to measure.

Do not assume that putting a source file in an arbitrary directory creates a wrong package. A class file's package is determined by the `package ...;` declaration in code and the class name inside the class file. In the hands-on exercise, the two files genuinely have **two different packages**.

## 4. Why is a wrong-package error an IllegalArgumentException?

Suppose the host class declares:

~~~java
package demo.access;
~~~

and calls `MethodHandles.lookup()`. The bytecode of a hidden class passed to `owner.defineHiddenClass(...)` must describe a class in **`demo.access`**. If the bytes actually belong to:

~~~java
package demo.foreign;
public class ForeignTemplate { }
~~~

then the package requirement is not met. Even though `owner.hasFullPrivilegeAccess()` is `true`, that definition attempt is rejected with `IllegalArgumentException`.

This is an **API input constraint**, not something you can work around by renaming the byte array variable or moving the `.class` file to another folder. Java inspects **the class name inside the class file**, not the variable name or resource path string.

To validly create a hidden class in `demo.foreign`, the caller needs a **`Lookup` genuinely authorized in the proper context of that package**, along with the API's other conditions. You cannot take a `publicLookup()` and arbitrarily pick a target package to bypass checks.

## 5. Why is insufficient privilege an IllegalAccessException?

### 5.1. publicLookup is insufficient to define a hidden class

`MethodHandles.publicLookup()` is intended for limited public lookups. It **lacks** full privilege access and has no permission to define hidden classes via `defineHiddenClass`.

~~~java
MethodHandles.publicLookup().defineHiddenClass(localBytes, false);
// IllegalAccessException, even when localBytes is valid and in the right package.
~~~

This is only an **illustrative snippet**, assuming `localBytes` has been loaded as in the complete program in Section 8.

### 5.2. Reducing the privileges of a valid Lookup

~~~java
MethodHandles.Lookup owner = MethodHandles.lookup();
MethodHandles.Lookup reduced =
        owner.dropLookupMode(MethodHandles.Lookup.PRIVATE);

boolean full = reduced.hasFullPrivilegeAccess(); // false
reduced.defineHiddenClass(localBytes, false);   // IllegalAccessException
~~~

Removing the `PRIVATE` mode means the lookup no longer has **full privilege access**. Even though the bytes are still in the right package, `defineHiddenClass` is rejected. `dropLookupMode` can affect remaining modes according to API rules; **do not guess from raw bit values**—check `lookupModes()` / `hasFullPrivilegeAccess()` and follow the Javadoc rules.

No `in(Target.class)` or `dropLookupMode(...)` call can turn a restricted lookup into a full-privilege lookup. `MethodHandles.privateLookupIn(...)` also performs its own privilege/module checks and is **not an arbitrary privilege-escalation mechanism**.

## 6. Same package does not automatically grant private access: testing nests

After defining:

~~~java
MethodHandles.Lookup hidden = owner.defineHiddenClass(localBytes, true);
~~~

we receive a `Lookup` with full privileges **for the new hidden class**. However, if `NESTMATE` is not selected, the hidden class defaults to a nest of its own. For instance, looking up the private method `HiddenAccessChecks.secret()` through `hidden.findStatic(...)` still throws `IllegalAccessException`.

~~~java
hidden.findStatic(
        HiddenAccessChecks.class,
        "secret",
        MethodType.methodType(String.class));
// Not in the same nest: IllegalAccessException.
~~~

If there is a legitimate need for the hidden class to be a **nestmate** of the host class:

~~~java
MethodHandles.Lookup nestmate = owner.defineHiddenClass(
        localBytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE);
~~~

then the hidden class joins the nest containing the lookup class, and can create handles to access `private` members of nest members under appropriate conditions. That still does **not** allow accessing `private` members of every class in the module.

**Distinguishing the two options:**

- `NESTMATE`: controls nest membership and private access under nestmate rules.
- `STRONG`: affects the lifetime relationship between the hidden class and the defining class loader. It **does not grant private access** and does not substitute for `NESTMATE`.

That is why the test suite needs **both cases**: a hidden class without `NESTMATE` must be denied access to the host's private member; a hidden class created with `NESTMATE` succeeds on the corresponding access.

## 7. Designing tests that fail meaningfully

A good negative test does not merely print "UNEXPECTED" and keep running. It should **fail immediately** if:

- No exception is thrown in a case expected to throw one.
- The thrown exception is **a different type** than expected (e.g., a resource loading error or class file error mistaken for an access error).
- A positive test creates a class successfully yet fails an invariant such as `isHidden()` or cannot invoke its method.

Example using a helper:

~~~java
@FunctionalInterface
interface CheckedAction {
    void run() throws Throwable;
}
~~~

and `expect(label, expected, action)` to verify **the exact exception type**. The helper throws `AssertionError` if no exception is thrown or the wrong type is caught. Positive cases use `verify(label, condition)` to throw `AssertionError` if an invariant fails. Consequently, the test suite **does not depend on the JVM flag `-ea`**, which applies only to Java's `assert` keyword.

Each case records one pass, and the final line prints the total number of passed checks. The complete program below contains **13 checks**.

## 8. Complete example: two packages, compilation, and testing on Java 17+

Create this exact directory structure:

~~~text
project/
  src/
    demo/
      access/
        HiddenAccessChecks.java
      foreign/
        ForeignTemplate.java
~~~

### File 1 — src/demo/access/HiddenAccessChecks.java

~~~java
package demo.access;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Objects;

public class HiddenAccessChecks {
    private static int passed = 0;

    private static String secret() {
        return "PRIVATE_OK";
    }

    public static class Template {
        public static String message() {
            return "PUBLIC_OK";
        }
    }

    @FunctionalInterface
    interface CheckedAction {
        void run() throws Throwable;
    }

    private static byte[] readBytes(String resource) throws IOException {
        try (InputStream in = Objects.requireNonNull(
                HiddenAccessChecks.class.getResourceAsStream(resource), resource)) {
            return in.readAllBytes();
        }
    }

    private static void verify(String label, boolean condition) {
        if (!condition) {
            throw new AssertionError(label);
        }
        passed++;
        System.out.println(label + "=PASS");
    }

    private static void expect(
            String label, Class<? extends Throwable> expected, CheckedAction action)
            throws Throwable {
        try {
            action.run();
        } catch (Throwable failure) {
            if (expected.isInstance(failure)) {
                passed++;
                System.out.println(label + "=" + expected.getSimpleName());
                return;
            }
            throw new AssertionError(label + ": wrong exception", failure);
        }
        throw new AssertionError(label + ": exception was expected");
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup owner = MethodHandles.lookup();
        byte[] localBytes = readBytes("HiddenAccessChecks$Template.class");
        byte[] foreignBytes = readBytes("/demo/foreign/ForeignTemplate.class");

        verify("ownerFull", owner.hasFullPrivilegeAccess());

        MethodHandles.Lookup hidden = owner.defineHiddenClass(localBytes, true);
        Class<?> hiddenClass = hidden.lookupClass();
        verify("validHidden", hiddenClass.isHidden());
        verify("validSamePackage",
                hiddenClass.getPackageName().equals(owner.lookupClass().getPackageName()));
        verify("validSameModule",
                hiddenClass.getModule() == owner.lookupClass().getModule());

        MethodHandle message = hidden.findStatic(
                hiddenClass, "message", MethodType.methodType(String.class));
        verify("validCall", "PUBLIC_OK".equals((String) message.invokeExact()));

        expect("wrongPackage", IllegalArgumentException.class,
                () -> owner.defineHiddenClass(foreignBytes, false));
        expect("publicLookup", IllegalAccessException.class,
                () -> MethodHandles.publicLookup().defineHiddenClass(localBytes, false));

        MethodHandles.Lookup reduced =
                owner.dropLookupMode(MethodHandles.Lookup.PRIVATE);
        verify("reducedFull", !reduced.hasFullPrivilegeAccess());
        expect("reducedLookup", IllegalAccessException.class,
                () -> reduced.defineHiddenClass(localBytes, false));

        expect("withoutNestmate", IllegalAccessException.class,
                () -> hidden.findStatic(
                        HiddenAccessChecks.class, "secret", MethodType.methodType(String.class)));

        MethodHandles.Lookup nestmate = owner.defineHiddenClass(
                localBytes, true, MethodHandles.Lookup.ClassOption.NESTMATE);
        verify("nestHost",
                nestmate.lookupClass().getNestHost() == HiddenAccessChecks.class);
        MethodHandle secret = nestmate.findStatic(
                HiddenAccessChecks.class, "secret", MethodType.methodType(String.class));
        verify("withNestmate", "PRIVATE_OK".equals((String) secret.invokeExact()));

        expect("findHiddenByName", ClassNotFoundException.class,
                () -> Class.forName(hiddenClass.getName()));

        System.out.println("ALL_TESTS_PASS=" + passed);
    }
}
~~~

### File 2 — src/demo/foreign/ForeignTemplate.java

~~~java
package demo.foreign;

public class ForeignTemplate {
    public static String message() {
        return "FOREIGN";
    }
}
~~~

From the `project/` directory, create the `out` folder and compile **both source files** at language level Java 17:

~~~bash
mkdir out
javac --release 17 -encoding UTF-8 -d out src/demo/access/HiddenAccessChecks.java src/demo/foreign/ForeignTemplate.java
java -cp out demo.access.HiddenAccessChecks
~~~

Run these commands in a terminal from the project directory; on Windows, PowerShell and `cmd` recognize these paths when using `/` in Java commands. No Maven, Gradle, or external dependencies are needed.

**Exact expected stdout:**

~~~text
ownerFull=PASS
validHidden=PASS
validSamePackage=PASS
validSameModule=PASS
validCall=PASS
wrongPackage=IllegalArgumentException
publicLookup=IllegalAccessException
reducedFull=PASS
reducedLookup=IllegalAccessException
withoutNestmate=IllegalAccessException
nestHost=PASS
withNestmate=PASS
findHiddenByName=ClassNotFoundException
ALL_TESTS_PASS=13
~~~

Key parts of the test suite:

1. **`ownerFull`:** `MethodHandles.lookup()` called directly inside `HiddenAccessChecks` has full privilege access in that class's context.
2. **`validHidden`:** given the bytes of `HiddenAccessChecks$Template.class`, `defineHiddenClass` creates a new class and `isHidden()` returns `true`.
3. **`validSamePackage` / `validSameModule`:** verifies the hidden class shares the lookup class's package/module context. This run uses the classpath and unnamed module.
4. **`validCall`:** `hidden.findStatic(...)` retrieves `message()` from the hidden class, and `invokeExact()` returns `PUBLIC_OK`.
5. **`wrongPackage`:** actual bytes of `demo.foreign.ForeignTemplate` are rejected even though `owner` holds full privileges. The exact exception is `IllegalArgumentException`.
6. **`publicLookup`:** same local bytes, yet the public lookup lacks full privilege and throws `IllegalAccessException`.
7. **`reducedFull` / `reducedLookup`:** drops `PRIVATE` mode; no longer having full privilege, `defineHiddenClass` throws `IllegalAccessException`.
8. **`withoutNestmate`:** the hidden class succeeds, yet does not share a nest with the host, so `private static secret()` cannot be looked up.
9. **`nestHost` / `withNestmate`:** with `ClassOption.NESTMATE`, the hidden class shares the host's nest, and creating a handle to `secret()` succeeds.
10. **`findHiddenByName`:** `Class.forName(hiddenClass.getName())` cannot locate the hidden class because its name is not a binary name searchable by class loaders under normal loading.

The total `13` is the count of `verify` or `expect` checks recording valid conditions. If any check fails, the program throws `AssertionError` and does not print the final summary line.

### Why are two .java files needed?

`HiddenAccessChecks` and `ForeignTemplate` declare **two different packages**. If you only used a resource path string like `"foreign/..."` while the bytecode remained in the same package, you would not truly be testing the **wrong package** condition.

`Template` is written as a `public static class` so it provides a simple `public static` method without conflicting with the goal of the valid test case. `javac` generates `HiddenAccessChecks$Template.class` next to the host class; `readBytes(...)` loads those exact bytes from the classpath. `ForeignTemplate.class` resides under `out/demo/foreign/` and is read via the absolute resource path `/demo/foreign/ForeignTemplate.class`.

`readBytes` uses `try-with-resources` and `Objects.requireNonNull` so **a missing-resource failure is not mistaken for a Lookup permission error**. In production code, always verify the class bytes come from a trusted source before defining and initializing them.

## 9. Reading results accurately: privilege errors are not class-file errors

The following errors belong to **different stages**:

| Error / symptom | Where does the issue typically lie? |
| --- | --- |
| `IllegalAccessException` on `defineHiddenClass` | `Lookup` lacks full privilege (such as public lookup or after dropping privileges). |
| `IllegalArgumentException` on `defineHiddenClass` | Class file belongs to a different package than the lookup class; or an input condition on `bytes` where the API specifies `IllegalArgumentException`. |
| `ClassFormatError` | `bytes` does not have a valid class file structure. |
| `UnsupportedClassVersionError` | Class file version in bytes is not supported by the runtime. |
| `VerifyError` / `LinkageError` | JVM cannot verify/link the class under the applicable rule. |
| `IllegalAccessException` on `findStatic` | Target method is inaccessible from the `Lookup`'s context, including different nests with `private` members. |
| `NoSuchMethodException` on `findStatic` | Requested name or `MethodType` does not match the target member. |
| `WrongMethodTypeException` when invoking handle | Call-site types in `invokeExact` are incompatible with the `MethodHandle`. |
| `ClassNotFoundException` on `Class.forName` | Trying to look up a hidden class by name instead of retaining `Class<?>` / `Lookup`. |

**Do not catch `Exception` and treat every case as "insufficient privileges."** In the program, `expect` checks for **one specific exception class** per case, and any unexpected exception is flagged as a failure. This ensures JDK upgrades or bytecode changes do not mask real bugs.

## 10. Common misunderstandings about access and nests

### Does sharing a runtime package allow private access?

**No.** Package-private and private are two distinct access levels. Sharing a runtime package can enable accessing members *with no access modifier* under valid conditions, yet **does not automatically establish a nest relationship**. The `withoutNestmate` case demonstrates this.

### If the Lookup returned by defineHiddenClass has full privilege, why can't it access the host's private members?

The new `Lookup` carries the context of **the hidden class**. Its full privilege applies to the lookup class and **nestmates of the lookup class**. When `NESTMATE` was not chosen, the host is not in the hidden class's nest; therefore, looking up the host's `private` members is still denied.

### Can a class file from another package be "fixed" by moving directories?

**No.** A class file records the class's internal name. Moving a `.class` file from `demo/foreign` to `demo/access` on disk does not turn it into a valid `demo.access.*` class. You need class bytes with the matching name/package, properly generated/compiled and verified.

### Can using privateLookupIn alone bypass all restrictions?

**No.** `MethodHandles.privateLookupIn(Target.class, callerLookup)` requires `callerLookup` to have appropriate privileges, and for targets in another module also depends on **`reads`/`opens`** relationships. It does not grant permission to bypass the module system. A lookup with private access to a target is not automatically permitted to define hidden classes if it no longer holds **full privilege**, especially after crossing a module boundary.

### Should you rely on `Class.forName` to recover a hidden class?

**No.** A hidden class has no normal binary name to load by name. Retain the returned `Lookup`, `lookupClass()`, looked-up `MethodHandle`s, or related objects according to your lifecycle design. Do not rely on the suffix of a hidden class's name because the JVM generates non-stable identifiers.

## 11. Checklist for writing regression tests in a project

- **Test the positive case first:** use valid bytes, matching package, and a full-privilege lookup; verify `isHidden()`, module/package, and invoking a method.
- **Isolate each failure:** keep a full-privilege lookup when testing wrong package; keep valid bytes when testing insufficient privilege.
- **Assert exact exceptions:** for `defineHiddenClass`, expect `IllegalArgumentException` for wrong package and `IllegalAccessException` for lacking full privilege. Do not use a broad catch that hides differences.
- **Test nests separately:** test without `NESTMATE` and then with `NESTMATE` against the same `private` member of the host.
- **Do not initialize untrusted bytecode:** `initialize=true` can run static class initializers; hidden classes are **not a sandbox**.
- **Control lifecycle:** `ClassOption.STRONG` governs lifetime/unloading, not access permissions. Do not mix access tests and unloading tests together.
- **Run on the target JDK:** use `javac --release 17` or the project's supported language level; run tests on the actual runtime, because you cannot compile newer class file versions and expect an older JVM to load them.
- **Do not leak privileged `Lookup`s:** handing a privileged `Lookup` or `MethodHandle` to untrusted code can expand its access capabilities.
- **Use official APIs:** `MethodHandles.Lookup.defineHiddenClass(...)` has been official since Java 15 and remains supported; there is no need for obsolete internal class-definition APIs.

## 12. Currently valid references

1. [Java SE 24 — `MethodHandles.Lookup` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass` requirements, full privilege, same package, exception types, and member access.
2. [Java SE 24 — `MethodHandles` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, and `privateLookupIn(...)`.
3. [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): design and usage scope of the hidden classes feature standardized since Java 15.
4. [Java Language Specification — Access Control](https://docs.oracle.com/javase/specs/jls/se24/html/jls-6.html#jls-6.6): distinguishing public, protected, package-private, and private.
5. [Java Virtual Machine Specification — Access Control (`5.4.4)](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-5.html#jvms-5.4.4): JVM access constraints, including nestmate checking.

**Conclusion:** `Lookup` determines **whether you have permission to define a hidden class**; the actual package in the bytes determines **whether you are allowed to define it in that context**; the nest relationship determines **whether the hidden class can access the host's `private` members**. All three conditions must be tested **separately** to avoid misdiagnosis.
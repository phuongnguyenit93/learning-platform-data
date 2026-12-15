# Same-Package Constraint with the Lookup Class When Defining Hidden Classes (Java 15)

> **Objective:** Understand and properly apply the rule that **class file bytes must declare a package matching `MethodHandles.Lookup.lookupClass()`'s package** when calling `Lookup.defineHiddenClass(...)`; know the difference between package name and runtime package, `Lookup` privilege requirements, common errors, and how to obtain a lookup for the target package. This lesson uses **official APIs from Java 15 that remain supported in modern Java**, with a compilable/runnable **Java 17+** program. Avoid legacy techniques, internal APIs, and assumptions not guaranteed by the JVM.

## 1. A Hidden Class Is Created in the Context of a Lookup

A **hidden class** is a class/interface dynamically defined by the JVM from bytecode without an ordinary binary name for other code to look up via `Class.forName` or `ClassLoader.loadClass`. JEP 371 standardized this capability in **JDK 15**; frameworks needing to generate implementations at runtime can use it.

Main API:

~~~java
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(classBytes, true);

Class<?> hiddenClass = hiddenLookup.lookupClass();
~~~

Where:

- `classBytes` is a `byte[]` containing a **valid JVM class file**. The file may come from a compiler or a spec-compliant bytecode generator.
- `lookup` is a capability describing the **class, package, module, class loader, and access privileges** of the defining side.
- `initialize` controls **class initialization** during definition; it **does not instantiate an object** or call a constructor.
- `hiddenLookup` is a **new** lookup whose context class is the newly defined hidden class; `lookupClass()` returns the hidden class's `Class<?>`.
- A hidden class has a special runtime name and **cannot be looked up by name** like an ordinary class; you must retain the `Class`, `Lookup`, or method handles to use it.

**Key distinction:** the API neither accepts an arbitrary class file nor simply loads a file into an arbitrary class loader. It defines a class **in the lookup class's package** under strict verification rules.

## 2. What Does the "Same Package" Contract Actually Mean?

The Javadoc of `Lookup.defineHiddenClass(byte[], boolean, ClassOption...)` requires that the **class name declared in the bytes be in the same package as `lookup.lookupClass()`**.

Suppose:

~~~java
package demo.host;

public class Host {
    // MethodHandles.lookup() called inside here.
}
~~~

Then `MethodHandles.lookup()` called in `Host` creates a lookup with:

~~~java
lookup.lookupClass() == Host.class; // true
lookup.lookupClass().getPackageName(); // "demo.host"
~~~

A class file from:

~~~java
package demo.host;

public class SamePayload {
}
~~~

is in the **right package**. However, a class file from:

~~~java
package demo.other;

public class OtherPayload {
}
~~~

is in a **different package**. When calling `defineHiddenClass(bytesOfOtherPayload, false)` with `Host`'s lookup, the JVM throws **`IllegalArgumentException`**.

The rule is evaluated against the **class name stored inside the class file structure** (the internal name, e.g. `demo/other/OtherPayload`). Moving `OtherPayload.class` to the `demo/host` directory or renaming the file on disk **does not change** the internal name. Having a `public` modifier on `OtherPayload` also does not bypass the package constraint.

**The class bytes do not need the same class name as the lookup class.** `Host` and `SamePayload` have different class names; only the **package name** must match. Once defined successfully, the JVM turns the class's identity into a distinct hidden class; the fact that the bytecode's original name does not become a normal lookupable binary name is an intentional property.

## 3. Runtime Package Also Involves the Class Loader and Module

**Package name in source** and **runtime package** are not completely identical concepts:

- A Java package name is the portion such as `demo.host` declared in source and encoded in the class file.
- In the JVM, package access permissions are tied to the **defining class loader** and module/runtime package context, not just a string name.
- A hidden class is defined with the **defining class loader, runtime package, and protection domain** from the lookup class's context.
- Two classes both written with `package demo.host;` but defined by **two independent class loaders** do not automatically become members of the same runtime package capable of accessing each other's package-private members.

Therefore, when debugging, ask **who the actual lookup class is, which loader loaded it, and what package the bytes declare**, rather than looking only at file paths.

Example check after a successful definition:

~~~java
Class<?> defined = hiddenLookup.lookupClass();

System.out.println(defined.isHidden());          // true
System.out.println(defined.getPackageName());     // "demo.host"
System.out.println(
        defined.getClassLoader() == Host.class.getClassLoader()); // true
~~~

This snippet is placed in a method belonging to `Host`, with `hiddenLookup` already validly defined. It only illustrates meaningful observations; the complete program is in section 5.

## 4. Two Conditions Must Hold Simultaneously

| Condition | How to verify | Error when unmet |
| --- | --- | --- |
| Class file contains a class in the **same package** as `lookup.lookupClass()` | Check the package from the class file's internal name and the lookup class | `IllegalArgumentException` |
| Lookup has **full privilege access** | `lookup.hasFullPrivilegeAccess()` | `IllegalAccessException` |
| Bytes have valid class file structure supported by the runtime JDK | Use a valid compiler/bytecode generator; verify JDK target | `ClassFormatError`, `UnsupportedClassVersionError`, `VerifyError`, or other `LinkageError`s depending on cause |
| Parameters are non-`null` and class file does not have a disallowed structural kind | Follow the API contract | `NullPointerException` or `IllegalArgumentException` depending on the error |

`MethodHandles.lookup()` called in code with appropriate authority normally creates a lookup with full privilege access in the caller's module. However, **`MethodHandles.publicLookup()`** is only a restricted public lookup; it **cannot** be used to define a hidden class.

~~~java
MethodHandles.Lookup owner = MethodHandles.lookup();
System.out.println(owner.hasFullPrivilegeAccess()); // true

MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
System.out.println(publicOnly.hasFullPrivilegeAccess()); // false
~~~

**Matching package alone is not enough**, because a lookup in the right package lacking full privilege still fails. **Having sufficient privileges alone is not enough**, because bytes from another package are still rejected.

Do not confuse `Lookup.defineHiddenClass(...)` with `Lookup.defineClass(byte[])`: the second API creates a **normally named class** and requires `PACKAGE` access, whereas **hidden classes require full privilege access**. Both still enforce the package declared in the bytes.

## 5. Standalone Runnable Java 17+ Program for Verification

To avoid depending on an external bytecode-generation library, we compile four real classes with `javac` and read bytes from the `.class` files. The experiment runs on the **classpath in the same unnamed module**, so package errors and privilege errors can be clearly distinguished along separate paths.

File tree:

~~~text
demo/
  host/
    Host.java
    SamePayload.java
  other/
    OtherAnchor.java
    OtherPayload.java
~~~

### 5.1. `demo/host/SamePayload.java`

~~~java
package demo.host;

public class SamePayload {
    public String greet() {
        return "same-ok";
    }
}
~~~

### 5.2. `demo/other/OtherPayload.java`

~~~java
package demo.other;

public class OtherPayload {
    public String greet() {
        return "other-ok";
    }
}
~~~

### 5.3. `demo/other/OtherAnchor.java`

~~~java
package demo.other;

public class OtherAnchor {
}
~~~

`OtherAnchor` is a normal class that helps obtain a lookup **in package `demo.other`** when permitted. It contains no business logic.

### 5.4. `demo/host/Host.java`

~~~java
package demo.host;

import demo.other.OtherAnchor;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Files;
import java.nio.file.Path;

public class Host {
    static String call(MethodHandles.Lookup hidden) throws Throwable {
        Class<?> type = hidden.lookupClass();
        Object instance = hidden.findConstructor(type,
                MethodType.methodType(void.class)).invoke();
        return (String) hidden.findVirtual(type, "greet",
                MethodType.methodType(String.class)).invoke(instance);
    }

    public static void main(String[] args) throws Throwable {
        byte[] same = Files.readAllBytes(
                Path.of("out/demo/host/SamePayload.class"));
        byte[] other = Files.readAllBytes(
                Path.of("out/demo/other/OtherPayload.class"));
        MethodHandles.Lookup original = MethodHandles.lookup();
        MethodHandles.Lookup hidden = original.defineHiddenClass(same, true);

        System.out.println("lookupPackage="
                + original.lookupClass().getPackageName());
        System.out.println("hiddenPackage="
                + hidden.lookupClass().getPackageName());
        System.out.println("isHidden=" + hidden.lookupClass().isHidden());
        System.out.println("sameLoader=" + (hidden.lookupClass().getClassLoader()
                == Host.class.getClassLoader()));
        System.out.println("samePackageCall=" + call(hidden));

        try {
            original.defineHiddenClass(other, false);
            System.out.println("differentPackage=UNEXPECTED");
        } catch (IllegalArgumentException expected) {
            System.out.println("differentPackage=IllegalArgumentException");
        }

        try {
            MethodHandles.publicLookup().defineHiddenClass(same, false);
            System.out.println("publicLookup=UNEXPECTED");
        } catch (IllegalAccessException expected) {
            System.out.println("publicLookup=IllegalAccessException");
        }

        MethodHandles.Lookup restricted = original.in(OtherAnchor.class);
        System.out.println("restrictedFull=" + restricted.hasFullPrivilegeAccess());
        try {
            restricted.defineHiddenClass(other, false);
            System.out.println("restrictedLookup=UNEXPECTED");
        } catch (IllegalAccessException expected) {
            System.out.println("restrictedLookup=IllegalAccessException");
        }

        MethodHandles.Lookup otherLookup = MethodHandles.privateLookupIn(
                OtherAnchor.class, original);
        System.out.println("targetPackage="
                + otherLookup.lookupClass().getPackageName());
        System.out.println("targetFull=" + otherLookup.hasFullPrivilegeAccess());
        MethodHandles.Lookup otherHidden =
                otherLookup.defineHiddenClass(other, true);
        System.out.println("otherPackageCall=" + call(otherHidden));

        try {
            Class.forName(hidden.lookupClass().getName());
            System.out.println("byName=UNEXPECTED");
        } catch (ClassNotFoundException expected) {
            System.out.println("byName=ClassNotFoundException");
        }
    }
}
~~~

### 5.5. Compiling and Running

Standing in the **directory containing `demo`**, run:

~~~bash
javac --release 17 -encoding UTF-8 -d out demo/host/Host.java demo/host/SamePayload.java demo/other/OtherAnchor.java demo/other/OtherPayload.java
java -cp out demo.host.Host
~~~

`javac` outputs class bytes in `out/demo/host` and `out/demo/other`; the relative paths in `Host` depend on running `java` from the exact root directory of the example. These are **four source files**, not a single `Host.java` containing all classes.

**Verified exact stdout:**

~~~text
lookupPackage=demo.host
hiddenPackage=demo.host
isHidden=true
sameLoader=true
samePackageCall=same-ok
differentPackage=IllegalArgumentException
publicLookup=IllegalAccessException
restrictedFull=false
restrictedLookup=IllegalAccessException
targetPackage=demo.other
targetFull=true
otherPackageCall=other-ok
byName=ClassNotFoundException
~~~

The output lines can be compared verbatim. No `--enable-preview`, `--add-opens`, or `jdk.internal` usage is needed to run this example.

## 6. Explaining the Same-Package Experiment

In `Host`:

~~~java
MethodHandles.Lookup original = MethodHandles.lookup();
MethodHandles.Lookup hidden =
        original.defineHiddenClass(same, true);
~~~

- `original.lookupClass()` is `demo.host.Host`; its package is `demo.host`.
- `SamePayload.class` also declares `demo.host` in the class file.
- `original` was created in `Host` and has full privilege access.
- Because both conditions hold, the JVM creates the hidden class; `hidden.lookupClass().isHidden() == true`.
- The hidden class is defined with the lookup class's class loader; the example prints `sameLoader=true`.
- `Host.call(hidden)` uses **method handles for the constructor** and `greet()` to prove the new class can be instantiated and invoked; the result is `same-ok`.

Do not infer from `initialize=true` that an object has already been created. It controls **class initialization**, while the constructor must be invoked separately.

`hidden.lookupClass().getName()` represents the special runtime name with the hidden class's suffix. It is **not** a lookupable binary name; therefore `Class.forName(hidden.lookupClass().getName())` fails with `ClassNotFoundException`. If a framework needs to use the class after creation, keep `Class<?>`/`Lookup`/`MethodHandle` rather than storing the name and searching for it later.

## 7. Explaining the Wrong-Package and Insufficient-Lookup Experiments

### Different Package: `IllegalArgumentException`

~~~java
original.defineHiddenClass(other, false);
~~~

The `other` bytes were compiled from `demo.other.OtherPayload`, whereas `original` points to `demo.host.Host`. Because they are not in the same package, the JVM rejects the call with **`IllegalArgumentException`**.

The following actions **do not fix** the package condition:

- Moving or renaming `OtherPayload.class` on disk.
- Setting `initialize=false` instead of `true`.
- Adding `ClassOption.NESTMATE` or `ClassOption.STRONG`.
- Using `publicLookup()` or simply making `OtherPayload` a `public` class.
- Catching the exception and trying to find the class with `Class.forName`.

To fix it properly, **generate class bytes whose package matches the lookup** or **obtain a valid lookup belonging to the package declared by the bytes**.

### Under-Privileged Lookup: `IllegalAccessException`

~~~java
MethodHandles.publicLookup().defineHiddenClass(same, false);
~~~

`publicLookup()` does not have full privilege access. The experiment returns **`IllegalAccessException`**. This is independent of which package the bytes belong to; determine lookup privileges before choosing how to create the class.

### `Lookup.in(...)` Does Not Escalate Privileges

~~~java
MethodHandles.Lookup restricted = original.in(OtherAnchor.class);
System.out.println(restricted.hasFullPrivilegeAccess()); // false
~~~

`in` changes the lookup class used as the lookup context, but it can **reduce privileges**. In the experiment, `restricted` has a lookup class in `demo.other` yet lacks full privilege; `restricted.defineHiddenClass(other, false)` throws **`IllegalAccessException`**. There is no shortcut of "matching package automatically grants all privileges".

## 8. Obtaining a Same-Package Lookup with `privateLookupIn` When Conditions Permit

In the experiment, `Host` and `OtherAnchor` belong to the **same unnamed module** (running on the same classpath). The following is valid:

~~~java
MethodHandles.Lookup original = MethodHandles.lookup();
MethodHandles.Lookup otherLookup =
        MethodHandles.privateLookupIn(
                OtherAnchor.class, original);

MethodHandles.Lookup otherHidden =
        otherLookup.defineHiddenClass(other, true);
~~~

At that point `otherLookup.lookupClass()` is `OtherAnchor.class` in `demo.other`; `other` contains the class bytes of `OtherPayload`, also in `demo.other`. Because they are in the same module and the caller has sufficient privileges, `otherLookup.hasFullPrivilegeAccess() == true` in the experiment, so `defineHiddenClass` succeeds and `greet()` returns `other-ok`.

**Do not overgeneralize this conclusion across multiple modules:** `privateLookupIn` has module protection conditions. When caller and target belong to **two different named modules**, the caller module must **read** the target module and the target package must **`opens`** to the caller module for deep reflection. Even when a cross-module private lookup is returned, that lookup **has `MODULE` access stripped**, so it **lacks the full privilege access required** for `defineHiddenClass`.

Therefore, "having opened the package for reflection" **does not mean** having permission to define hidden classes in that module. The clean approach is for trusted code **in the target module/package** to own or execute the definition, rather than assuming a cross-module lookup can create classes arbitrarily.

### Why Not Switch Lookup Using `Lookup.in`?

`Lookup.in(Target.class)` is **not** equivalent to `privateLookupIn(Target.class, caller)`. The `in` method changes the lookup context within currently held privileges; it does not verify new deep-reflection capabilities of the caller or restore lost `PRIVATE`/`MODULE` privileges. Always check actual capabilities and handle `IllegalAccessException`.

## 9. Same Package Does Not Mean Same Nest

In Java, being in the same package matters for **package-private members**. However, it **does not automatically grant permission to access `private` members of another class**.

When a hidden class needs to join the lookup class's nest, the API supports the current option:

~~~java
MethodHandles.Lookup hidden = lookup.defineHiddenClass(
        bytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE);
~~~

`NESTMATE` allows the hidden class to become a **nestmate** under JVM rules, so bytecode can interact with private members in the same nest when permitted. However, this option **does not change the package of the class bytes**, and does not compensate for missing `Lookup` privileges.

| Question | Answer |
| --- | --- |
| If class bytes are in a different package, will adding `NESTMATE` succeed? | **No**, it still violates the package condition |
| Does a same-package hidden class naturally join `Host`'s nest? | **No**, only when using the appropriate nest membership mechanism |
| Does same package grant permission to call any private method? | **No**, private still undergoes nest/access checks |
| Does using `STRONG` fix privilege/package errors? | **No**, it controls the strong association with the defining loader, relating to lifecycle/unloading |

Use these options only when your framework design genuinely needs them; for simply defining a class in the same package, no options need to be passed.

## 10. Distinguishing `defineHiddenClass` and `defineClass`

| Property | `defineHiddenClass(byte[], boolean, ...)` | `defineClass(byte[])` |
| --- | --- | --- |
| Available since Java | **15** | **9** |
| Return value | `MethodHandles.Lookup` for the hidden class | `Class<?>` of a normal class |
| Class name | Hidden name, not a normally lookupable binary name | Ordinary binary name |
| Required privilege | **Full privilege access** | **PACKAGE access** |
| Package in bytes | Must match lookup class package | Must match lookup class package |
| Best suited for | Frameworks/runtimes creating isolated implementations | When a normally named class is needed, lookupable/referenceable by name |
| Lifecycle | Hidden class mechanism with unloading/strong loader-link options | Ordinary named class management mechanism |

Both have the same-package constraint, yet you **must not infer the same privilege requirement**. `defineHiddenClass` is not a general class-loader replacement for arbitrarily injecting code into any package.

A hidden class **is not a sandbox**: bytecode can execute logic and affect resources under its JVM privileges. Only load class bytes from a trusted origin or a controlled bytecode generation pipeline.

## 11. Common Mistakes and How to Diagnose Them

1. **Taking a lookup from a class outside the target package and trying to define the target class.** Check `lookup.lookupClass().getPackageName()` and the internal class name in the bytes.
2. **Renaming the `.class` file and assuming the package changed.** The name inside the class file is the primary source of truth; recompile/regenerate bytes for the right package.
3. **Seeing a `public` class and assuming that suffices.** Access to a public class differs from permission to define a new class in its package.
4. **Using `publicLookup()` because the method to call is public.** The hidden-class definition API requires full privilege access, not just permission to call public methods.
5. **Using `Lookup.in` as an operation that grants `PRIVATE`/`MODULE`.** `in` only preserves or restricts privileges, never escalates them.
6. **Assuming `privateLookupIn` across modules always has enough privilege to define.** Cross-module lookups lose `MODULE` access; check `hasFullPrivilegeAccess()` and redesign ownership.
7. **Adding `NESTMATE` to fix a package error.** The option affects nest relationships, not the package name.
8. **Using `initialize=true` and assuming an instance already exists.** Class initialization and object construction are two distinct stages.
9. **Saving the hidden class name for `Class.forName` later.** Hidden classes cannot be looked up by ordinary binary name; retain `Class/Lookup`.
10. **Treating every `LinkageError` as a package error.** Bytecode might fail version, verifier, dependency, or superclass/interface checks; classify by the actual exception.
11. **Failing to control bytecode sources.** Defining classes from untrusted bytes is not a way to isolate dangerous behavior.
12. **Inferring the same runtime package merely from matching `package` strings.** You must account for the defining class loader and module.

When debugging, log the **exception type**, **lookup class/package/module/loader**, and the class name the byte generator intended to create; there is no need to dump entire bytecode buffers or sensitive data. To inspect the package of a normally compiled class file, you can use the JDK tool:

~~~bash
javap -classpath out demo.host.SamePayload
javap -classpath out demo.other.OtherPayload
~~~

These are two ordinary source classes; the command only inspects class file information. It does not mean a hidden class can be looked up with `javap` after `defineHiddenClass`.

## 12. Framework Design: Choosing the Owning Package Deliberately

A straightforward flow:

~~~text
Trusted code in the intended target package/module
      |
      | MethodHandles.lookup() with sufficient privileges
      v
Lookup with full privilege access
      |
      | Class bytes declaring the same package
      v
defineHiddenClass(bytes, initialize, options)
      |
      v
Lookup of hidden class -> Class<?> -> method handles/instance
~~~

Decisions that should be stated clearly in the design:

- **Which package owns the new class?** If `framework.internal` needs to create a class in `app.domain`, it cannot simply use `framework.internal`'s lookup with bytes claiming `app.domain`.
- **Who is allowed to hold the full-privilege lookup?** This is a sensitive capability; do not share it directly with untrusted plugins or uncontrolled libraries.
- **How is the bytecode generated?** Use a compiler or valid class-file generator consistent with the package, superclass, interfaces, and JDK target.
- **Is a hidden class genuinely needed?** For normal application logic, a regular class/record/interface/lambda or high-level proxy API may be more suitable.
- **When should the static initializer run?** `initialize=true` can execute code in `<clinit>` during definition; use only valid and trusted bytes.
- **Is `NESTMATE` needed?** Add it only when the bytecode needs private access within the corresponding nest.
- **What lifecycle is required?** `STRONG` controls the relationship with the class loader; it does not fix package/privilege errors.

Designing modules with clear ownership avoids passing high-privilege lookups through multiple integration layers, reduces risk, and makes tests easier to write.

## 13. Practice Exercises and Passing Criteria

**Exercise 1 — Same package.** Compile `Host` and `SamePayload` together in `demo.host`. **Pass** when you observe `isHidden=true`, `hiddenPackage=demo.host`, `sameLoader=true`, and `samePackageCall=same-ok`.

**Exercise 2 — Mismatch.** Keep `Host`'s lookup but use `OtherPayload` bytes belonging to `demo.other`. **Pass** when catching `IllegalArgumentException` and clearly explaining that the package name is checked **inside the class file**, not the file path/name.

**Exercise 3 — Low-privilege lookup.** Use `publicLookup()` and `original.in(OtherAnchor.class)`. **Pass** when explaining the `IllegalAccessException` and `restrictedFull=false` results without confusing them with a package error.

**Exercise 4 — Switching context properly.** Within the same unnamed module, use `privateLookupIn(OtherAnchor.class, original)` and then define `OtherPayload`'s bytes. **Pass** when achieving `targetFull=true` and `otherPackageCall=other-ok`.

**Exercise 5 — Module boundary.** Describe the case where caller and target reside in two named modules, even if the target package `opens` to the caller. **Pass** when recognizing that a cross-module private lookup **does not retain sufficient full privilege** to define a hidden class.

**Exercise 6 — Lookup and nest.** Answer: Does `ClassOption.NESTMATE` fix a package mismatch? Can a same-package hidden class automatically access private methods of `Host`? **Pass** when both answers are **no**, accompanied by an explanation of package vs. nest boundaries.

**Exercise 7 — No lookup by name.** Try `Class.forName(hidden.lookupClass().getName())`. **Pass** when predicting `ClassNotFoundException` and knowing to retain the lookup/class object to use the hidden class.

## 14. Official Sources

- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): official hidden class feature since JDK 15, goals and contextual constraints.
- [Oracle Java SE 25 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): specification of `defineHiddenClass`, package requirements, full privilege access, `Lookup.in`, `defineClass`, `NESTMATE`, and `STRONG`.
- [Oracle Java SE 25 — MethodHandles](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, `privateLookupIn`, module conditions.
- [Oracle Java SE 25 — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): hidden name is not a binary name, `Class.isHidden()`.
- [JVM Specification 25 — Loading, Linking and Initializing](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html): runtime package, class loader, and class definition/linking process.

**Remember:** `Lookup.defineHiddenClass` requires **two independent conditions**: the class bytes must declare the **same package as the lookup class**, and the lookup must have **full privilege access**. A package error is typically `IllegalArgumentException`; an under-privileged lookup is `IllegalAccessException`. `Lookup.in` does not automatically expand privileges; `privateLookupIn` depends on module boundaries; `NESTMATE` does not substitute for the package condition. Use the right class bytes and the right lookup in the intended package, then retain the resulting `Lookup/Class` for use.
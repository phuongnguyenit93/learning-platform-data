# Diagnosing `IllegalAccessException` and `InaccessibleObjectException` in Java

`IllegalAccessException` and `InaccessibleObjectException` both relate to Java rejecting an access operation, but they occur at different steps. `IllegalAccessException` is a checked exception thrown when a reflection API or `MethodHandles.Lookup` does not have permission to perform the operation. `InaccessibleObjectException` is an unchecked exception commonly encountered when `setAccessible(true)` attempts to bypass access checks, yet JPMS has not opened the target module's package to the calling module.

To fix the error properly, first identify the calling module, the module containing the target class, the package, the member, and the kind of access being requested. Then choose `exports` for public APIs or `opens` for deep reflection, with the narrowest possible scope.

## 1. Two Exceptions Represent Two Different Situations

| Exception | Kind | Common Occurrence | Meaning |
|---|---|---|---|
| `IllegalAccessException` | Checked exception | `Field.get/set`, `Method.invoke`, `Constructor.newInstance`, or lookup operations using `MethodHandles.Lookup`. | Access checks for the current operation do not permit the caller to access the requested member or type. |
| `InaccessibleObjectException` | Unchecked exception (`RuntimeException`) | `AccessibleObject.setAccessible(true)` cannot enable bypassed access due to module/package boundaries. | The caller is requesting deep reflection, but the target module has not opened the package to the caller. |

`IllegalAccessException` requires code to handle it or declare `throws`. `InaccessibleObjectException` can arise at runtime and usually requires adjusting the module descriptor, JVM configuration, or how the library performs access.

Do not infer solely from the exception name that every access error is caused by JPMS. Inspect the full message and the first application frame in the stack trace to locate the exact failing operation.

## 2. `IllegalAccessException`: The Current Operation Is Not Permitted

Reflection does not automatically grant access to a member simply because the program found that member. For example, `getDeclaredField` can return a `Field` representing a `private` field, yet calling `Field.get` must still obey access rules.

```java
Field field = Person.class.getDeclaredField("name");
Object value = field.get(person);
```

If the caller does not have permission to read the field under Java and module rules, `field.get(person)` throws `IllegalAccessException`. Similarly, `Method.invoke` and `Constructor.newInstance` can throw this exception when the caller is not permitted to invoke the member.

Common causes:

- The member is `private` or `protected` and the caller does not satisfy Java access conditions.
- The class or package resides in another module, and that package has not been exported to the caller module.
- The caller is using a `MethodHandles.Lookup` without sufficient access modes to look up or invoke the member.
- A reflection library is accessing an internal API or an unpublished member of a dependency.

With `Method.invoke`, distinguish `IllegalAccessException` from `InvocationTargetException`: the first states that the caller is not permitted to invoke the method; the second wraps an exception thrown by the target method itself after it was invoked.

## 3. `InaccessibleObjectException`: Deep Reflection Blocked by the Module System

Java reflection can locate non-public members via `getDeclaredField`, `getDeclaredMethod`, or `getDeclaredConstructor`. However, to bypass normal access checks, a program may need to call:

```java
field.setAccessible(true);
```

In JPMS, the target module must open the package containing the member to the calling module for deep reflection to be allowed. If the package is not open and `AccessibleObject`'s conditions are not met, `setAccessible(true)` throws `InaccessibleObjectException`.

When you do not want to handle this exception, the current `trySetAccessible()` API is a suitable alternative:

```java
if (field.trySetAccessible()) {
    Object value = field.get(person);
    System.out.println(value);
} else {
    System.out.println("Package is not open for deep reflection");
}
```

`trySetAccessible()` returns `false` if bypassed access could not be enabled. Even if it succeeds, subsequent reflective operations can still fail for other reasons, such as passing the wrong target object or an incompatible value.

Do not use `isAccessible()` to check access rights. That method has been deprecated since Java 9; use `canAccess(object)` to check current access rights and `trySetAccessible()` when you genuinely need to enable deep reflection.

## 4. Distinguishing `exports` and `opens`

This is the most important point when diagnosing errors in JPMS:

| Declaration | What Does It Permit? | What Does It Not Permit? |
|---|---|---|
| `exports package.name;` | Other modules read and use `public` types/members of the package, given appropriate readability. | Does not grant deep reflection into `private` or package-private members. |
| `exports package.name to caller.module;` | Only the named module can use the package's `public` API. | Does not open the package for deep reflection. |
| `opens package.name;` | Allows reflection deep access into the package at runtime from other modules. | Does not make the package an API importable at compile time. |
| `opens package.name to caller.module;` | Only the named module gets deep reflection into the package. | Does not grant that permission to other modules. |
| `open module module.name { ... }` | Opens all packages of the module for deep reflection at runtime. | Does not automatically export all packages as public APIs. |

`exports` is for public APIs. `opens` is for reflection requiring deep access, such as a framework mapping private fields. The two declarations serve different purposes and cannot substitute for one another.

For example, a module owning a model can export its public API and separately open a package to a framework:

```java
module com.acme.model {
    exports com.acme.model.api;
    opens com.acme.model.entity to com.acme.framework;
}
```

Module `com.acme.framework` can deep-reflect on package `com.acme.model.entity` at runtime. That package does not thereby become an API that can be freely imported at compile time. If the framework needs to use `public` types in the package, configure an appropriate `exports` as well.

Avoid using `open module` just to fix an error in a single package: it opens every package of the module for deep reflection. Prefer `opens package to module` with the exact package and exact caller.

## 5. How to Read Error Messages

The message of `InaccessibleObjectException` usually identifies the member, the module containing the class, and the caller module. Example message format:

```text
Unable to make private ... accessible:
module com.acme.model does not "opens com.acme.model.entity"
to module com.acme.framework
```

You can read the message in order:

1. **Member:** which field/method/constructor is being accessed?
2. **Target module:** the module containing the class/member—in the example, `com.acme.model`.
3. **Target package:** the package that needs to be opened—in the example, `com.acme.model.entity`.
4. **Caller:** the module performing reflection—in the example, `com.acme.framework`.
5. **Action:** open the right package to the right caller, or change the access approach to use a public API.

For `IllegalAccessException`, the message may be shorter and may not state whether the package is unexported or the member is disallowed. Identify the declaring class and the caller's module with diagnostic code:

```java
Module caller = Main.class.getModule();
Module target = field.getDeclaringClass().getModule();
String packageName = field.getDeclaringClass().getPackageName();

System.out.println("caller module: " + caller.getName());
System.out.println("target module: " + target.getName());
System.out.println("package: " + packageName);
System.out.println("exported to caller: " +
        target.isExported(packageName, caller));
System.out.println("open to caller: " +
        target.isOpen(packageName, caller));
```

If `getName()` returns `null`, the corresponding module is the unnamed module, typically code running on the classpath. This is the basis for choosing `ALL-UNNAMED` in launcher options when the caller truly is classpath code.

## 6. Complete Example: From Two Exceptions to `--add-opens`

This example has two named modules:

- `com.acme.model` exports the `com.acme.model` package, but does not open that package for deep reflection.
- `com.acme.app` depends on `model` and attempts to read a `private` field via reflection.

Source structure:

```text
workspace/
└── src/
    ├── com.acme.model/
    │   ├── module-info.java
    │   └── com/acme/model/Person.java
    └── com.acme.app/
        ├── module-info.java
        └── com/acme/app/Main.java
```

**Model module — `src/com.acme.model/module-info.java`:**

```java
module com.acme.model {
    exports com.acme.model;
}
```

**Model class — `src/com.acme.model/com/acme/model/Person.java`:**

```java
package com.acme.model;

public final class Person {
    private final String name = "Ada";
}
```

**Application module — `src/com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires com.acme.model;
}
```

**Runner class — `src/com.acme.app/com/acme/app/Main.java`:**

```java
package com.acme.app;

import com.acme.model.Person;
import java.lang.reflect.Field;
import java.lang.reflect.InaccessibleObjectException;

public class Main {
    public static void main(String[] args) throws Exception {
        Person person = new Person();
        Field field = Person.class.getDeclaredField("name");

        try {
            field.get(person);
        } catch (IllegalAccessException ex) {
            System.out.println("IllegalAccessException");
        }

        try {
            field.setAccessible(true);
            System.out.println("Deep reflection enabled");
            System.out.println(field.get(person));
        } catch (InaccessibleObjectException ex) {
            System.out.println("InaccessibleObjectException");
        }
    }
}
```

### Compiling

Run from the `workspace/` directory using JDK 17 or later:

```shell
javac --module-source-path src -d out -m com.acme.model,com.acme.app
```

### Running When the Package Is Not Open

```shell
java --module-path out -m com.acme.app/com.acme.app.Main
```

Stdout:

```text
IllegalAccessException
InaccessibleObjectException
```

The package is exported with `exports`, so the application can compile and use the public `Person` class. However, the `name` field is `private`; `exports` does not permit deep reflection, so `setAccessible(true)` fails.

### Running with Opening Permission for the Right Package and Right Module

```shell
java --module-path out --add-opens com.acme.model/com.acme.model=com.acme.app -m com.acme.app/com.acme.app.Main
```

Stdout:

```text
IllegalAccessException
Deep reflection enabled
Ada
```

`--add-opens source.module/package=target.module` opens the package at runtime to the target module. Here, `com.acme.model/com.acme.model` is the module/package owning the field and `com.acme.app` is the caller module. The first `field.get(person)` still throws `IllegalAccessException` because access has not yet been enabled on the field; once `setAccessible(true)` succeeds thanks to the opened package, the read operation returns `Ada`.

The example was compiled and run on JDK 24.0.2. The result confirms that the two exceptions arise in two separate operations and that package-opening permission resolves the deep reflection error specifically.

## 7. Choosing Fixes by Scenario

| Scenario | Appropriate Handling |
|---|---|
| Application needs to use `public` types from another module. | Target module exports the package via `exports`; caller module declares `requires` for readability. |
| Framework needs to read/write `private` fields in a module you manage. | Add `opens package to framework.module` to `module-info.java` of the class-owning module. |
| Cannot edit the module descriptor of a third-party dependency. | Add `--add-opens source.module/package=caller.module` to the launch command if deep reflection is genuinely required. |
| Reflection code runs on the classpath (unnamed module). | If needed, use `--add-opens source.module/package=ALL-UNNAMED`; apply only for classpath callers. |
| Framework uses `trySetAccessible()` and gets `false`. | Check whether the package is opened to the framework module; handle the inaccessible branch rather than assuming it always succeeds. |
| `MethodHandles.privateLookupIn` throws `IllegalAccessException`. | Check that the caller has an appropriate lookup, readability to the target module, and that the target package is open to the caller. |
| Direct code already compiled, yet runtime throws `IllegalAccessError`. | Check changes to module descriptors, classpath/module path, and binary versions; this is a `LinkageError`, distinct from the two reflection exceptions above. |

Do not use `--add-exports` as a substitute for `--add-opens` when a framework needs access to private members. `--add-exports` grants access to a package's `public` API; `--add-opens` grants runtime deep reflection access.

## 8. Related Launcher Options

| Option | Purpose |
|---|---|
| `--add-exports module/package=target` | Exports a source module's package to a target module for accessing `public` types/members. |
| `--add-opens module/package=target` | Opens a source module's package for deep reflection at runtime. |
| `--add-reads module=target` | Adds a readability relationship from a source module to a target module. |
| `--patch-module module=files` | Supplements or replaces contents of a module when patching is needed; not a standard solution for access errors. |

Example opening a JDK package for code running on the classpath:

```shell
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
```

Use this option only when a library genuinely needs deep reflection into `java.lang`. It is better to update the library to use supported public APIs or configure the application's own modules. Do not open an entire module if only one package is needed.

The JDK has enforced strong encapsulation for platform internal APIs since Java 17. Do not rely on `--illegal-access` to restore old broad access behavior; use supported APIs and open packages intentionally when needed.

## 9. Practical Diagnostic Workflow

1. Read the full exception, nested causes, and stack trace; identify the failing reflection or method-handle API.
2. Identify the declaring class, package, and target module; identify the caller module or unnamed module.
3. Check whether the member is `public`, `protected`, package-private, or `private`, and whether the caller is requesting regular access or deep reflection.
4. Inspect module descriptors: `requires` for readability, `exports` for public APIs, `opens` for deep reflection.
5. Choose the smallest fix: use a public API, export the exact package, open the exact package to the framework, or add a specifically scoped launcher option.
6. Re-run on the exact target JDK, module path, and deployment command; verify the exception disappears and functionality still works.
7. If the error involves a JDK internal API, look for a replacement API and check whether dependencies still rely on internal packages.

Commands that assist with inspecting modules:

```shell
java --module-path out --describe-module com.acme.model
jar --describe-module --file dependency.jar
jdeps --jdk-internals application.jar
```

`--describe-module` and `jar --describe-module` show module names, dependencies, and exported or opened packages in descriptors. `jdeps --jdk-internals` helps detect reliance on JDK internal APIs; it does not replace checking reflective access permissions at runtime.

## 10. Practices to Avoid

- Do not open an entire module with `open module` just to fix one private field in one package.
- Do not open packages to `ALL-UNNAMED` if the caller is actually a named module.
- Do not confuse `exports` with `opens`; public APIs and deep reflection have separate boundaries.
- Do not catch generic `Exception` and silently ignore access errors. Log the module, package, and member so the root cause can be diagnosed.
- Do not treat `trySetAccessible()` returning `false` as if data can still be read; explicitly handle the inaccessible branch.
- Do not use reflection to access JDK internal APIs when supported public APIs exist.
- Do not add `--add-opens` to every environment by default; document the reason, package, caller, and required scope.

## References

- [Java API — `AccessibleObject`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Java API — `InaccessibleObjectException`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html)
- [Java Language Specification — Module Declarations](https://docs.oracle.com/en/java/javase/24/docs/specs/jls/jls-7.html)
- [Java Launcher — `--add-exports`, `--add-opens`, and module options](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html)
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)

# Differences Between Ordinary Access and Deep Reflection

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** JDK Encapsulation  
**Applies to:** Java 16 and later; the module system and reflection continue to apply in modern JDKs.

The Java module system distinguishes between a module exposing an API for other modules to use and allowing frameworks to deeply access non-public members using reflection. Two mechanisms often confused are `exports` and `opens`.

- **Ordinary access:** follows Java access rules. The target module must be read by the calling module; the package containing the public type must be exported to the target module.
- **Deep reflection:** allows frameworks to bypass ordinary Java access checks to read or invoke `private`, `protected`, or package-private members. The package containing the member must be open to the reflection-calling module, unless the calling module and the declaring module are the same module.

Calling `getDeclaredField()` or `getDeclaredMethod()` only locates the declared member; that operation itself does not automatically grant access to private members. When a framework needs to suppress access checks, the module system and package encapsulation state still apply.

## 1. What is ordinary access?

Ordinary access uses APIs that a module actively exposes. For example, a library module exports an API package:

```java
module com.example.domain {
    exports com.example.domain.api;
}
```

A client module can declare the dependency:

```java
module com.example.client {
    requires com.example.domain;
}
```

Then use the public types in the exported package:

```java
import com.example.domain.api.Customer;

public final class CustomerService {
    public String displayName(Customer customer) {
        return customer.displayName();
    }
}
```

Here:

- Module `com.example.client` reads module `com.example.domain` via `requires`.
- Package `com.example.domain.api` is exported.
- Public types and members can be accessed according to ordinary Java rules.
- `private` members inside `Customer` remain protected.

`exports` does not make every member in the package public. It only makes the package accessible according to ordinary access rules; `public`, `protected`, package-private, and `private` modifiers still retain their meaning.

## 2. Ordinary reflection still obeys access checks

The Reflection API can locate and invoke public members without needing the package to be open for deep reflection:

```java
import java.lang.reflect.Method;

static Object callPublicMethod(Object target) throws ReflectiveOperationException {
    Method method = target.getClass().getMethod("displayName");
    return method.invoke(target);
}
```

`getMethod()` locates public methods, while `Method.invoke()` still performs access permission checks. If the public class and method reside in an appropriately exported package, ordinary reflection operations can proceed without `setAccessible(true)`.

This is close to calling a public method directly in Java code. Reflection changes how a program looks up and invokes members at runtime; it does not disable module encapsulation by default.

## 3. How does deep reflection bypass access checks?

Deep reflection is commonly used by frameworks when they need to:

- Read or write `private` fields for object mapping.
- Invoke non-public constructors or methods.
- Construct objects from data without calling public constructors/factories.
- Perform serialization, dependency injection, or mapping based on internal metadata.

Example of a framework looking up a private field:

```java
import java.lang.reflect.Field;

static Object readPrivateField(Object target, String fieldName)
        throws ReflectiveOperationException {
    Field field = target.getClass().getDeclaredField(fieldName);

    if (!field.trySetAccessible()) {
        throw new IllegalAccessException(
            "Package is not open for deep reflection: "
                + field.getDeclaringClass().getPackageName()
        );
    }

    return field.get(target);
}
```

`getDeclaredField()` finds fields declared by the class, including non-public fields. `trySetAccessible()` asks the JVM for permission to suppress access checks. Only when this operation succeeds can the framework read the private field as shown above.

Deep reflection is a permission controlled by the module system. It is not a way to arbitrarily access any field of any class in the JVM.

## 4. Distinguishing exports and opens

`exports` and `opens` serve two different purposes:

| Mechanism | Ordinary Access | Deep Reflection | When Applied |
| --- | --- | --- | --- |
| `exports p` | Yes, for public/protected APIs per Java rules | Does not automatically grant private access | Compile time and runtime |
| `exports p to m` | Yes, only to module `m` | Does not automatically grant private access | Compile time and runtime |
| `opens p` | Does not grant ordinary Java access when package is not exported | Yes, for deep reflection from other modules | Runtime |
| `opens p to m` | Does not grant ordinary Java access | Yes, only to module `m` | Runtime |
| `open module x` | Does not automatically export packages to other Java code | Opens all packages of the module for deep reflection | Runtime |

Example of a module exposing an API and opening only an internal package to a framework:

```java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.internal to com.example.mapper;
}
```

Meaning:

- Ordinary Java clients use APIs in `com.example.domain.api`.
- Framework module `com.example.mapper` can use deep reflection on classes in `com.example.domain.internal`.
- Other packages remain closed to deep reflection from other modules.

`opens` does not replace `exports`. If source code needs to directly import and call a public type from a package, that package must be exported in the module graph. Conversely, if a framework only needs deep reflection at runtime, opening the exact package is more appropriate than exporting the entire package.

## 5. Example of a module opening the exact package to a framework

Suppose an application has two modules:

```text
com.example.domain
  ├── com.example.domain.api
  └── com.example.domain.internal

com.example.mapper
  └── framework mapping objects via reflection
```

Domain module:

```java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.internal to com.example.mapper;
}
```

The framework module reads the domain module to receive public API types and objects passed through the API:

```java
module com.example.mapper {
    requires com.example.domain;
}
```

Internal class:

```java
package com.example.domain.internal;

public final class Account {
    private final String accountNumber;

    public Account(String accountNumber) {
        this.accountNumber = accountNumber;
    }
}
```

The framework in module `com.example.mapper` receives an `Account` object via an API or callback, then reads the field:

```java
package com.example.mapper;

import java.lang.reflect.Field;

public final class AccountMapper {
    public static String readAccountNumber(Object account)
            throws ReflectiveOperationException {
        Field field = account.getClass().getDeclaredField("accountNumber");
        if (!field.trySetAccessible()) {
            throw new IllegalAccessException("Cannot access accountNumber");
        }
        return (String) field.get(account);
    }
}
```

The `com.example.domain.internal` package does not need to be exported just so the framework can deep-reflect into private fields. The `opens ... to com.example.mapper` directive grants exact reflection permission to the specified module.

In real designs, if a framework needs to construct objects, consider public constructors/factories or SPIs first. Deep reflection creates coupling to a class's internal structure; renaming a field or changing a constructor can break framework configuration.

## 6. trySetAccessible, setAccessible, and canAccess

Current APIs to use:

| API | Behavior |
| --- | --- |
| `trySetAccessible()` | Attempts to suppress access checks; returns `true` on success, `false` if module access disallows it |
| `setAccessible(true)` | Requests suppressing access checks; may throw `InaccessibleObjectException` if not permitted |
| `canAccess(target)` | Checks whether the current caller can access the member on target |
| `getDeclaredField()` / `getDeclaredMethod()` | Looks up declared members without suppressing access checks |

Example handling `trySetAccessible()`:

```java
Field field = type.getDeclaredField("secret");

if (field.canAccess(instance)) {
    Object value = field.get(instance);
} else if (field.trySetAccessible()) {
    Object value = field.get(instance);
} else {
    throw new IllegalAccessException(
        "The declaring package is not open to this module"
    );
}
```

For static fields or constructors, the target argument to `canAccess()` must be `null`. For instance fields or methods, pass the corresponding object. Passing a mismatched target type or `null` for an instance member causes `IllegalArgumentException`.

Do not rely on `isAccessible()` in new code; this API has been deprecated since Java 9 and does not accurately answer "can the caller access this member". Use `canAccess()` and `trySetAccessible()` to express intent clearly.

## 7. InaccessibleObjectException and how to handle it

When code calls `setAccessible(true)` but the module has not opened the required package, the JVM may throw `InaccessibleObjectException`:

```java
import java.lang.reflect.Field;

static Object readStringInternals(String value)
        throws ReflectiveOperationException {
    Field field = String.class.getDeclaredField("value");
    field.setAccessible(true); // May throw InaccessibleObjectException.
    return field.get(value);
}
```

This example is only meant to illustrate blocked behavior. Do not use reflection into internal fields of `String` in production applications. Internal JDK structures are not stable APIs; storage types can change across versions.

When encountering this exception:

1. Identify the class/module declaring the member.
2. Identify the package containing the member.
3. Identify the module invoking reflection.
4. Check whether the package is open to the calling module.
5. Prefer public APIs or narrow package-opening mechanisms.
6. Only use `--add-opens` as a transitional measure when the module descriptor or library cannot yet be modified.

Do not catch `InaccessibleObjectException` and continue as though the field were read successfully. If a framework cannot operate without reflection permission, report a configuration error naming the module/package that must be opened.

## 8. Using --add-opens when launch-time configuration is needed

`--add-opens` opens a source module's package to a target module at runtime:

```sh
java --add-opens com.example.domain/com.example.domain.internal=com.example.mapper \
     -m com.example.app/com.example.app.Main
```

If the framework runs on the classpath (belonging to the unnamed module), the target `ALL-UNNAMED` can be used:

```sh
java --add-opens java.base/java.lang=ALL-UNNAMED \
     -jar legacy-app.jar
```

The argument has the form:

`--add-opens source-module/package=target-module`

The example above opens `java.lang` in `java.base` to all unnamed modules. This is a broad permission; use it only when a legacy library genuinely needs it and there is a plan to remove it. For modular applications, prefer opening the package to the exact framework module instead of `ALL-UNNAMED`.

`--add-opens` is a runtime option. It does not make the package directly importable in source code like an exported package.

## 9. Do not confuse --add-opens with --add-exports

The two options have different purposes:

| Option | What permission does it grant? | Does it allow private deep reflection? |
| --- | --- | --- |
| `--add-exports source/package=target` | Allows ordinary access to public types/members in the package | No |
| `--add-opens source/package=target` | Opens the package for deep reflection at runtime | Yes |

Examples:

- A library needs to import a public class in an unexported package: consider `--add-exports` or updating the module descriptor.
- A framework needs to access private fields via reflection: the package needs `opens` or `--add-opens`.

Do not use `--add-exports` to fix `InaccessibleObjectException` when a framework needs to access private members. That option does not open a package for deep reflection.

## 10. Strong encapsulation of modern JDKs

Java 16 made strong encapsulation of JDK internal components the default per JEP 396. Java 17 continued strengthening encapsulation of internal APIs per JEP 403. Therefore, applications should not rely on reflection being able to arbitrarily access internal packages such as `java.lang`, `java.util`, or other implementation packages.

Points to remember:

- Documented public APIs are the compatibility contract applications should use.
- Internal packages/classes are not stable APIs even if reachable via reflection on a specific runtime.
- `--add-opens` can assist migration for legacy libraries, but creates dependencies on implementation details.
- `--illegal-access` is no longer a useful way to widen access on modern JDKs; starting in Java 17 this option does not restore legacy reflection access behavior.
- Certain special internal APIs remain maintained for compatibility reasons, but should not be treated as an invitation to adopt new internal API dependencies.

Do not build new architectures around reading private fields of JDK classes. Look for public APIs, standard replacement APIs, or upgrade frameworks that already support the module system.

## 11. When to use opens in module-info.java?

Prefer scoped `opens` directives when your module actively supports a framework:

```java
module com.example.application {
    requires com.example.mapper;

    exports com.example.application.api;
    opens com.example.application.persistence to com.example.mapper;
}
```

Only the `com.example.application.persistence` package is open to `com.example.mapper`. Other API packages still follow normal export and access modifiers.

The `open module` directive opens every package of the module for deep reflection:

```java
open module com.example.legacy {
    requires com.example.mapper;
}
```

This is useful in certain legacy applications requiring framework reflection across many packages, but its scope is substantially broader. For new modules, use `opens package to framework.module` for each needed package to keep encapsulation clear.

An `open` module does not automatically export packages for ordinary Java access. Deep reflection and ordinary access remain two separate mechanisms.

## 12. Choosing alternatives to deep reflection when possible

Deep reflection carries maintenance costs: frameworks depend on field names, class structures, and package-opening permissions. Consider these alternatives:

| Need | Preferred Option |
| --- | --- |
| Reading object data | Getters or public accessors |
| Creating objects | Public constructors/factories or builders |
| Framework integration | Supported SPIs, annotation processors, or mapping configurations |
| Intentional private member access within the same module | Reflection or method handles with explicit module control |
| Accessing JDK APIs | Documented public Java SE APIs |
| Checking JDK internals dependencies | Dependency analysis and library upgrades |

`MethodHandles.privateLookupIn()` is also subject to module access rules; it is not a shortcut to bypass an unopened package. When using method handles for deep access, the package must be open to the calling module and the caller's module must read the module declaring the target class.

## 13. Deep reflection diagnostic checklist

1. Is the member to be accessed part of a public API or a private implementation detail?
2. Is the code using `getMethod()` or `getDeclaredMethod()`/`getDeclaredField()`?
3. Is locating a member being confused with having permission to access the member?
4. Has the source module exported the package for ordinary access?
5. Is the package opened to the exact framework module when deep reflection is needed?
6. Does `trySetAccessible()` return `false` or does `setAccessible(true)` throw `InaccessibleObjectException`?
7. Can getters, constructors, factories, or SPIs be used instead of deep reflection?
8. If `--add-opens` is needed, have the exact source package and target module been scoped down?
9. Is `ALL-UNNAMED` being used too broadly?
10. Are `--add-exports` and `--add-opens` being confused?
11. Has the framework been upgraded to support the Java module system?
12. Does the application still depend on JDK internal APIs?

**Key takeaway:** Ordinary access relies on `requires`, `exports`, and Java modifiers; deep reflection requires packages to be opened with `opens` or `--add-opens`. `getDeclaredField()` only locates a member and does not grant access. Use `trySetAccessible()` to check access-enabling capability, handle `InaccessibleObjectException` at its root cause, and prefer public APIs. On modern JDKs, strong encapsulation is the default; do not rely on reflection into JDK internals or the obsolete `--illegal-access` option.

## Official documentation

- [JEP 261 — Module System: exports, opens, and module access](https://openjdk.org/jeps/261).
- [JEP 396 — Strongly Encapsulate JDK Internals by Default, Java 16](https://openjdk.org/jeps/396).
- [JEP 403 — Strongly Encapsulate JDK Internals, Java 17](https://openjdk.org/jeps/403).
- [Java SE 26 API — `AccessibleObject`, `trySetAccessible`, `canAccess`, and `setAccessible`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Java SE 26 API — `InaccessibleObjectException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html).
- [Java SE 26 API — `Module`, `isExported`, and `isOpen`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html).
- [Java SE 26 API — `MethodHandles.privateLookupIn`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)).

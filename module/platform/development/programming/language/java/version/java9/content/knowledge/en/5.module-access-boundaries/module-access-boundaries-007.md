# `canAccess` and `trySetAccessible` in Reflective Code

Since Java 9, the Reflection API has two methods that help check and handle member access rights explicitly: `AccessibleObject.canAccess(Object)` and `AccessibleObject.trySetAccessible()`. They are especially important when an application uses the Java Platform Module System (JPMS), because deep reflective access to `private` members also depends on module boundaries and the `opens` state of the package.

`canAccess` answers the question **can the calling code access this member right now?**. `trySetAccessible` attempts to enable the flag to bypass standard Java access checks for the reflected object; the method returns `true` if successful and `false` if module access rules do not allow it.

## 1. Where the Two Methods Live in the Reflection API

`AccessibleObject` is the superclass of reflective objects representing class members, including:

- `Field`: data fields.
- `Method`: methods.
- `Constructor`: constructors.

Thus, `canAccess` and `trySetAccessible` can be used with all three object types above.

```java
Field field = Customer.class.getDeclaredField("name");
Method method = Customer.class.getDeclaredMethod("calculate");
Constructor<?> constructor = Customer.class.getDeclaredConstructor(String.class);
```

`getDeclaredField`, `getDeclaredMethod`, and `getDeclaredConstructor` look up members declared directly in the class, including non-`public` members. Finding a member does not mean the calling code already has permission to read, write, or invoke it.

## 2. `canAccess(Object obj)` — Checking Current Access Rights

`canAccess` checks whether the calling class can access the reflected member under current Java access rules. The method only checks; it does not enable access and does not change the state of the reflected object.

```java
boolean accessible = field.canAccess(customer);
```

Result:

- `true`: the calling class can access the member at the time of the check. This may be because normal access rules permit it or because the bypass-check flag was enabled previously.
- `false`: current access rights do not allow the calling class to access the member.

### Passing the Receiver Object Properly

The `obj` parameter describes the object on which an instance member would be accessed:

| Reflected Member | Value Passed to `canAccess` |
| --- | --- |
| Instance field | Instance of the class declaring the field |
| Instance method | Instance of the class declaring the method |
| `static` field or method | `null` (parameter is ignored for static members) |
| Constructor | `null` |

If you pass `null` for an instance field or method, or pass an object incompatible with the member's declaring class, the method throws `IllegalArgumentException`. For constructors, `obj` must be `null`.

Example:

```java
Customer customer = new Customer("Ada");
Field name = Customer.class.getDeclaredField("name");
Method instanceMethod = Customer.class.getDeclaredMethod("display");
Method staticMethod = Customer.class.getDeclaredMethod("createDefault");
Constructor<?> constructor = Customer.class.getDeclaredConstructor(String.class);

name.canAccess(customer);          // instance field
instanceMethod.canAccess(customer); // instance method
staticMethod.canAccess(null);       // static method
constructor.canAccess(null);        // constructor
```

The lines above illustrate how to pass the receiver; the member names must exist in the actual class you inspect.

## 3. `trySetAccessible()` — Attempting to Enable Deep Access

`trySetAccessible()` attempts to set the `accessible` flag to bypass Java language access checks for the current reflected object.

```java
boolean enabled = field.trySetAccessible();
```

- Returns `true` if permission to bypass access checks was enabled successfully.
- Returns `false` if that permission could not be enabled under module encapsulation rules.

When it returns `true`, subsequent reflective operations on that object can access the member through the permitted mechanism. When it returns `false`, do not assume the member can be read or invoked; operations like `Field.get` or `Method.invoke` can still throw `IllegalAccessException`.

`trySetAccessible` changes only the state of the `Field`, `Method`, or `Constructor` instance you call it on. It does not alter the member's modifier in source code, does not open the package to all modules, and does not grant permission to other reflective objects.

## 4. JPMS: `exports` and `opens` Have Different Roles

For classes belonging to different modules, deep reflective access is governed by JPMS:

- `exports` allows other modules to access `public` types in the exported package under normal Java access rules.
- `opens` allows code in specified modules deep reflective access to types and members in the package at runtime, including non-`public` members.

Therefore, exporting a package does not automatically make `trySetAccessible()` succeed for a `private` field in that package. When deep reflection between two named modules is needed, the package containing the target class must be opened to the calling module.

### Scoped Package Opening with `opens`

Example of a module containing data classes:

```java
module com.example.model {
    exports com.example.model;
    opens com.example.model to com.example.reflector;
}
```

`exports` serves compile-time public API usage; `opens` grants runtime deep reflection permission to `com.example.reflector`. You can specify `opens` for the exact package and exact module that needs permission.

### Opening a Package at Launch Time with `--add-opens`

If `module-info.java` cannot be edited, you can configure package opening permissions at runtime:

```bash
java --module-path out \
  --add-opens com.example.model/com.example.model=com.example.reflector \
  --module com.example.reflector/com.example.reflector.Main
```

The syntax is `--add-opens source.module/package=target.module`. This is a runtime configuration; it does not edit the JAR's descriptor. Prefer declaring scoped `opens` in the descriptor when reflective access is a stable part of the application's design. Use `--add-opens` for integration, testing, or necessary deployment configuration.

Do not open entire packages or entire modules more broadly than needed. Opening packages widens the reflective access surface and reduces the encapsulation JPMS provides.

## 5. Complete Example: Checking and Enabling Access to a `private` Field

This example has two modules. `com.example.model` contains the `Customer` class; `com.example.reflector` looks up the `private name` field, checks access rights, and attempts to enable deep access.

### Directory Structure

```text
src/
├── com.example.model/
│   ├── module-info.java
│   └── com/example/model/Customer.java
└── com.example.reflector/
    ├── module-info.java
    └── com/example/reflector/Main.java
```

### `com.example.model/module-info.java`

```java
module com.example.model {
    exports com.example.model;
    opens com.example.model to com.example.reflector;
}
```

### `com.example.model/com/example/model/Customer.java`

```java
package com.example.model;

public final class Customer {
    private final String name;

    public Customer(String name) {
        this.name = name;
    }
}
```

### `com.example.reflector/module-info.java`

```java
module com.example.reflector {
    requires com.example.model;
}
```

### `com.example.reflector/com/example/reflector/Main.java`

```java
package com.example.reflector;

import com.example.model.Customer;
import java.lang.reflect.Field;

public class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        Customer customer = new Customer("Ada");
        Field name = Customer.class.getDeclaredField("name");

        System.out.println("canAccess before = " + name.canAccess(customer));
        boolean enabled = name.trySetAccessible();
        System.out.println("trySetAccessible = " + enabled);
        System.out.println("canAccess after = " + name.canAccess(customer));

        if (enabled) {
            System.out.println("name = " + name.get(customer));
        }
    }
}
```

### Compiling and Running

Run from the root directory containing `src/` using JDK 9 or later. Create the output directory before compiling:

```bash
mkdir -p out
javac --module-source-path src -d out -m com.example.model,com.example.reflector
java --module-path out --module com.example.reflector/com.example.reflector.Main
```

On PowerShell, the equivalent command to create the directory is:

```powershell
New-Item -ItemType Directory -Path out -Force | Out-Null
```

Output when the package is opened to the calling module:

```text
canAccess before = false
trySetAccessible = true
canAccess after = true
name = Ada
```

Initially `canAccess` returns `false` because the field is `private` and the bypass-check flag has not been enabled. `trySetAccessible` succeeds because `com.example.model` opens the package to `com.example.reflector`. Afterward `canAccess` returns `true` and `Field.get` reads the value.

### When the Package Is Not Open

If you remove the line `opens com.example.model to com.example.reflector;` from `com.example.model`'s `module-info.java`, then recompile into a clean output directory, the output is:

```text
canAccess before = false
trySetAccessible = false
canAccess after = false
```

The program does not call `Field.get` because `enabled` is `false`. This is a safe way to handle situations where deep access is not granted.

If access is still needed for that run, keep the descriptor without `opens` and run with the option:

```bash
java --module-path out \
  --add-opens com.example.model/com.example.model=com.example.reflector \
  --module com.example.reflector/com.example.reflector.Main
```

The output when running with `--add-opens` is identical to the case where `opens` was declared: `trySetAccessible = true` and the value `Ada` is read successfully.

## 6. Handling Results and Exceptions

| Situation | How to Handle |
| --- | --- |
| `canAccess` returns `true` | The member can be accessed in its current state; perform the appropriate reflective operation. |
| `canAccess` returns `false` | Check modifiers, receiver, and module boundaries before accessing. |
| `trySetAccessible` returns `true` | Proceed with the reflective operation; only the current reflective object has the flag enabled. |
| `trySetAccessible` returns `false` | Do not perform operations requiring deep access; consider `opens` or `--add-opens` if the design permits. |
| `canAccess` receives an invalid receiver | Fix the passed object; the method throws `IllegalArgumentException`. |
| `get`/`invoke` operation is not permitted | Handle `IllegalAccessException`; re-check access rights before the operation. |

`trySetAccessible` lets you handle an unopened package with an explicit conditional branch. The `setAccessible(true)` method still exists in the API, but it can throw `InaccessibleObjectException` if permission cannot be enabled; use it only when the application intentionally wants to handle that exception.

## 7. Distinguishing `canAccess` from `isAccessible`

`AccessibleObject.isAccessible()` has been deprecated since Java 9. The method name is misleading: it reflects whether the bypass-check flag has been enabled, not whether the calling class has permission to access the member under current rules.

For new code:

- Use `canAccess(receiver)` to check current access rights.
- Use `trySetAccessible()` when you genuinely need to enable deep access and want to handle failure via a boolean return value.

Do not use `isAccessible()` instead of `canAccess()`, and do not call `trySetAccessible()` mechanically on every member. Public APIs should be used under normal Java access rules.

## 8. Design and Security Notes

1. **Prefer public APIs.** Deep reflection should be reserved for frameworks, serializers, dependency injection, or integrations with specific requirements.
2. **Open the right package and right module.** Qualified `opens` narrows the permission scope compared to opening an entire module.
3. **Check the boolean before reading or invoking.** If `trySetAccessible()` returns `false`, do not proceed with operations that require deep access.
4. **Do not confuse readability with reflection access.** `requires` allows a module to read another module; `exports` and `opens` control package access for their respective purposes.
5. **Do not rely on internal JDK packages.** Internal packages are not stable public APIs; current module encapsulation protects them from unauthorized access.
6. **Keep access permissions to the minimum scope.** Do not open packages broadly just to work around one access error; identify the exact calling module and required members.

## 9. Key Takeaways

- `canAccess(obj)` checks current accessibility without modifying permissions.
- `trySetAccessible()` attempts to enable bypassing access checks and returns `true` or `false`.
- For instance fields/methods, pass the corresponding receiver; for static members and constructors, pass `null`.
- In JPMS, `exports` serves public APIs; `opens` serves runtime deep reflection.
- If a package is not open, consider qualified `opens` or a clearly scoped `--add-opens`.

## References

- [Java SE 17 API — `AccessibleObject`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Java SE 17 API — `Field`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Field.html)
- [Java Language Specification — Module Declarations and `opens`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7.2)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)

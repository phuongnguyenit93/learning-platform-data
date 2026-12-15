# getMethod() and getDeclaredMethod(): Public Scope, Inheritance, and Directly Declared Members

> **Chapter:** Reflection Contracts — **Module:** Java 18 and API contracts still applicable on modern JDKs.  
> **Audience:** Readers who already know classes, inheritance, and interfaces in Java and want to use reflection accurately when reading APIs or building tools.

## What will you learn?

After this lesson, you will be able to:

1. Choose `Class.getMethod(...)` when you need to find a **`public` method searchable from a type**, including methods declared in a superclass or superinterface.
2. Choose `Class.getDeclaredMethod(...)` when you need to find a **method declared by that class/interface itself**, regardless of whether it is `public`, `protected`, package-private, or `private`.
3. Use `Method.getDeclaringClass()` to determine where a method is actually declared.
4. Distinguish between **finding a method** and **being permitted to invoke a method** via reflection.
5. Understand why lookups with the same name still throw `NoSuchMethodException` when parameter types differ.

This is a Java Reflection contract that remains valid on modern JDKs. The topic does not rely on removed Java APIs or behavior specific to an old version.

## 1. Two different questions lead to two different APIs

Given a `Class<?> type`:

```java
Method publicMethod = type.getMethod("doWork", String.class);
Method ownMethod    = type.getDeclaredMethod("doWork", String.class);
```

Both take a **method name** and a list of **`Class<?>` for each parameter type**, but the two methods use two different search criteria.

| Criterion | `getMethod(name, parameterTypes)` | `getDeclaredMethod(name, parameterTypes)` |
| --- | --- | --- |
| Visibility scope | `public` methods only | All access levels: `public`, `protected`, package-private, `private` |
| Method declared directly in the inspected type | Yes, if `public` | Yes, even if not `public` |
| `public` method inherited from superclass | Yes | No |
| `public` method inherited from superinterface | Yes, per method inheritance rules | No |
| `private` method declared in superclass | No | No — must look up on the superclass itself |
| Search basis | The set of `public` methods findable from that type | Only methods **declared directly** in that type |
| When no match | Throws `NoSuchMethodException` | Throws `NoSuchMethodException` |

**`declared` means "directly declared," not "accessible."** Therefore, a `private` method can be found by `getDeclaredMethod`, yet calling `Method.invoke` from elsewhere is still not permitted.

The name and each parameter type must match the reflective signature exactly; lookup does not automatically perform type conversion, boxing, widening, or varargs argument packing like a regular method call. Return types are not passed to these two APIs.

## 2. Experiment: superclass, subclass, and interface

We create three types in package `model` and an observer program in package `app`. Placing the program outside package `model` clearly demonstrates the access boundary for `private` methods.

File structure:

```text
reflection-demo/
└── src/
    ├── model/
    │   ├── Parent.java
    │   ├── Tagged.java
    │   └── Child.java
    └── app/
        └── ReflectionContractsDemo.java
```

**`src/model/Parent.java`**

```java
package model;

public class Parent {
    public String greet(String name) {
        return "Hello, " + name;
    }

    protected String protectedParent() {
        return "protected";
    }

    private String privateParent() {
        return "private";
    }
}
```

**`src/model/Tagged.java`**

```java
package model;

public interface Tagged {
    default String tag() {
        return "tagged";
    }

    static String helper() {
        return "helper";
    }
}
```

**`src/model/Child.java`**

```java
package model;

public class Child extends Parent implements Tagged {
    public String own() {
        return "own";
    }

    private String secret() {
        return "secret";
    }
}
```

Here `Child` does not redeclare `greet(String)` or `tag()`; they come from `Parent` and `Tagged`. Conversely, `own()` and `secret()` are declared directly in `Child`.

**`src/app/ReflectionContractsDemo.java`**

```java
package app;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import model.Child;
import model.Parent;
import model.Tagged;

public final class ReflectionContractsDemo {
    private static void inspect(
            Class<?> type,
            boolean declaredOnly,
            String name,
            Class<?>... parameterTypes) {

        String operation = declaredOnly ? "getDeclaredMethod" : "getMethod";
        try {
            Method method = declaredOnly
                    ? type.getDeclaredMethod(name, parameterTypes)
                    : type.getMethod(name, parameterTypes);

            System.out.printf(
                    "%s.%s(%s) -> %s [%s]%n",
                    type.getSimpleName(),
                    operation,
                    name,
                    method.getDeclaringClass().getSimpleName(),
                    Modifier.toString(method.getModifiers()));
        } catch (NoSuchMethodException e) {
            System.out.printf(
                    "%s.%s(%s) -> NoSuchMethodException%n",
                    type.getSimpleName(),
                    operation,
                    name);
        }
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        inspect(Child.class, false, "greet", String.class);
        inspect(Child.class, true,  "greet", String.class);
        inspect(Child.class, false, "own");
        inspect(Child.class, true,  "own");
        inspect(Child.class, false, "secret");
        inspect(Child.class, true,  "secret");
        inspect(Child.class, false, "tag");
        inspect(Child.class, true,  "tag");
        inspect(Child.class, false, "protectedParent");
        inspect(Parent.class, true, "protectedParent");
        inspect(Child.class, true,  "privateParent");
        inspect(Parent.class, true, "privateParent");
        inspect(Child.class, false, "helper");
        inspect(Tagged.class, false, "helper");
        inspect(Child.class, false, "greet", CharSequence.class);

        Method greet = Child.class.getMethod("greet", String.class);
        System.out.println("invoke greet -> " + greet.invoke(new Child(), "Lan"));

        Method secret = Child.class.getDeclaredMethod("secret");
        System.out.println("canAccess secret -> " + secret.canAccess(new Child()));
    }
}
```

From the `reflection-demo` directory, compile and run with a modern JDK (Java 18 or later):

```shell
javac -encoding UTF-8 -d out src/model/Parent.java src/model/Tagged.java src/model/Child.java src/app/ReflectionContractsDemo.java
java -cp out app.ReflectionContractsDemo
```

Expected output:

```text
Child.getMethod(greet) -> Parent [public]
Child.getDeclaredMethod(greet) -> NoSuchMethodException
Child.getMethod(own) -> Child [public]
Child.getDeclaredMethod(own) -> Child [public]
Child.getMethod(secret) -> NoSuchMethodException
Child.getDeclaredMethod(secret) -> Child [private]
Child.getMethod(tag) -> Tagged [public]
Child.getDeclaredMethod(tag) -> NoSuchMethodException
Child.getMethod(protectedParent) -> NoSuchMethodException
Parent.getDeclaredMethod(protectedParent) -> Parent [protected]
Child.getDeclaredMethod(privateParent) -> NoSuchMethodException
Parent.getDeclaredMethod(privateParent) -> Parent [private]
Child.getMethod(helper) -> NoSuchMethodException
Tagged.getMethod(helper) -> Tagged [public static]
Child.getMethod(greet) -> NoSuchMethodException
invoke greet -> Hello, Lan
canAccess secret -> false
```

The final `greet` lookup fails because it asked for `CharSequence.class` instead of `String.class`, even though `String` is a `CharSequence`. The two classes are not equivalent in a method signature.

### Reading the results by declaration source

- **`greet(String)`:** is `public` on `Parent`, so `Child.class.getMethod(...)` finds it. `Child.class.getDeclaredMethod(...)` does not find it because `Child` does not redeclare this method.
- **`own()`:** declared by `Child` and `public`, so both APIs find it.
- **`secret()`:** declared by `Child` but `private`, so only `getDeclaredMethod` finds it.
- **`tag()`:** a `public` `default` method inherited from `Tagged`, so it is present in `getMethod` lookup on `Child`.
- **`protectedParent()`:** not `public`, and not declared by `Child`; to inspect its declaration, you must look up on `Parent.class`.
- **`privateParent()`:** not inherited; `getDeclaredMethod` on `Parent.class` is required to find it.
- **`helper()`:** `static` methods in an interface **are not inherited by implementing classes**; look it up on `Tagged.class` itself.

## 3. Decision diagram: search by public API or by declaration site?

```mermaid
flowchart TD
    A["Need to find a method by name and parameter types"] --> B{"Need public API including inherited methods?"}
    B -- "Yes" --> C["type.getMethod(name, parameterTypes)"]
    B -- "No: need method declared on type" --> D["type.getDeclaredMethod(name, parameterTypes)"]
    C --> E{"Matching public method?"}
    D --> F{"Matching method directly declared by type?"}
    E -- "Yes" --> G["Receive Method"]
    F -- "Yes" --> G
    E -- "No" --> H["NoSuchMethodException"]
    F -- "No" --> H
    G --> I["Check declaring class and access permission before invoke"]
```

If the goal is to **list all methods** rather than find a single signature, the corresponding APIs are `getMethods()` and `getDeclaredMethods()`. The plural methods return arrays and **do not guarantee ordering**; filter/sort them if you need stable reporting.

### Common scenario table

| Need | Choice | Reason |
| --- | --- | --- |
| Framework invoking a `public` endpoint inherited from a base controller | `getMethod` | Cares about the public API reachable on the subclass |
| Inspecting a `private` method on the target class itself | `getDeclaredMethod` | Only `declared` APIs find non-`public` methods |
| Finding a `public` method overridden by a subclass | Either API can find it | The overriding method is a new declaration in the subclass |
| Finding a `public` method that only exists on a superclass | `getMethod` on subclass or `getDeclaredMethod` on superclass | Depends on whether searching by inherited API or declaration site |
| Finding a `default` method from an interface not overridden by the class | `getMethod` on the class | Inherited via the interface |
| Finding a `static` method declared in an interface | Call on `SomeInterface.class` | Interface static methods are not inherited by implementing classes |

## 4. Finding does not mean permission to `invoke()`

Both `getMethod` and `getDeclaredMethod` **only locate and return a `Method` object**. When executing `method.invoke(receiver, args)`, Java still enforces access control.

In the example, `app.ReflectionContractsDemo` finds `Child.secret()` with `getDeclaredMethod`, yet:

```java
Method secret = Child.class.getDeclaredMethod("secret");
Child child = new Child();

System.out.println(secret.canAccess(child)); // false
// secret.invoke(child); // throws IllegalAccessException
```

The reason is that `secret()` is `private` to another class, and the observer program has no access privilege. For instance methods, `Method.canAccess(obj)` takes an appropriate receiver; for `static` methods, pass `canAccess(null)`.

Modern JDKs enforce **strong encapsulation** for modules. Calling `setAccessible(true)` is not a guaranteed way to cross every boundary; it can be rejected (e.g., `InaccessibleObjectException`). `trySetAccessible()` can return `false` when access cannot be enabled. If you write a framework, design public contracts or appropriate module configurations instead of assuming every `private` member is callable.

In particular, a method with the `public` modifier is also not automatically callable from **every module** if its containing type/package is not exported to the calling module. `getMethod` defines the method lookup scope; access permission is a separate evaluation step.

## 5. Common pitfalls with signatures and inheritance

### 5.1. Parameter types match exactly, without normal conversions

Example declarations:

```java
public void send(int count) { }
public void send(Integer count) { }
public void collect(String... values) { }
```

When looking up from the class containing these methods:

```java
type.getMethod("send", int.class);          // send(int)
type.getMethod("send", Integer.class);      // send(Integer)
type.getMethod("collect", String[].class);  // collect(String...)
```

`type.getMethod("collect", String.class)` will not find the method because varargs are represented by an **array parameter** in the method signature. Similarly, `List<String>` has no separate class token: for a `List<String>` parameter, look up with `List.class` due to **type erasure**. You can use `Method.getGenericParameterTypes()` to inspect generic type metadata when needed.

### 5.2. Inheritance differs from redeclaration

If you add to `Child`:

```java
@Override
public String greet(String name) {
    return "Child: " + super.greet(name);
}
```

then `Child.class.getDeclaredMethod("greet", String.class)` **will find it**, because `Child` now directly declares an overriding method. `getDeclaringClass()` of the `Method` object found by either API will also be `Child.class` for this signature.

### 5.3. Bridge and synthetic methods generated by the compiler

When extending generic types or overriding with a covariant return type, the compiler may generate a **bridge method** to preserve polymorphism at the bytecode level. Reflection can observe compiler-generated methods in `getDeclaredMethods()`, including methods that do not appear verbatim in source code. To analyze them:

```java
for (Method method : Child.class.getDeclaredMethods()) {
    System.out.printf("%s bridge=%s synthetic=%s%n",
            method.getName(),
            method.isBridge(),
            method.isSynthetic());
}
```

This snippet only illustrates checking flags; the `Child` class in the basic experiment does not necessarily have bridge methods. When writing annotation scanners or generators, inspect `isBridge()` and `isSynthetic()` according to your purpose, and do not depend on the order of `getDeclaredMethods()` results.

### 5.4. `getMethod` does not cover every member visible in source code

`Class` also provides dedicated APIs for **constructors** (`getConstructor`/`getDeclaredConstructor`) and **fields** (`getField`/`getDeclaredField`). The `getMethod`/`getDeclaredMethod` APIs only search for **methods**. Likewise, `static` methods declared in interfaces are not inherited by implementing classes, as shown with `Tagged.helper()`.

## 6. Workflow for choosing APIs in real projects

When handling APIs via reflection:

1. **Identify the question:** Are you treating the class as a **type providing a public API**, or do you want to read **the physical declarations on that class itself**?
2. **Choose the right API:** `getMethod` for `public` including inherited methods; `getDeclaredMethod` for members declared directly on the target type.
3. **Pass the exact parameter types:** use `int.class`, `String.class`, `String[].class`, etc., matching the actual erased declaration.
4. **Check the origin:** print `method.getDeclaringClass()`, `getModifiers()`, `isBridge()`, and `isSynthetic()` to interpret the result.
5. **Check access before invoking:** `canAccess` and module/package contracts must align.
6. **Classify errors accurately:** `NoSuchMethodException` means **signature not found within the API's search scope**; `IllegalAccessException` usually means **found but lacking permission to invoke**; errors thrown by the method itself during `invoke` may be wrapped in `InvocationTargetException`.

Example: A library wanting to call `public void process(Request)` on a controller, even when the controller inherits it from a base class, should choose `controllerType.getMethod("process", Request.class)`. A convention checker requiring every controller to declare its own `validate()` needs `getDeclaredMethod("validate")` on each controller.

## 7. Self-check

**Q1.** `Base` declares `public void ping()`, and `Derived extends Base` does not override it. How do `Derived.class.getMethod("ping")` and `Derived.class.getDeclaredMethod("ping")` differ?

> `getMethod` finds `Base.ping()`; `getDeclaredMethod` throws `NoSuchMethodException` because `Derived` does not directly declare `ping()`.

**Q2.** `Derived` declares `private void reset()`. Which API finds it, and is it guaranteed to be callable?

> `getDeclaredMethod("reset")` finds it; `getMethod("reset")` does not. Invoking it still has to pass access-control checks.

**Q3.** Why does `getMethod("run", Integer.class)` fail to find a method declared as `run(int)`, even though a normal Java call can perform boxing/unboxing?

> Reflection method lookup compares parameter types by runtime signature; `Integer.class` and `int.class` are two different types.

**Q4.** Which API on an implementing class can find an interface `default` method that the class does not override?

> `getMethod` can find the `public` method inherited from the interface; `getDeclaredMethod` on the implementing class will not find it because the class does not declare it directly.

**Q5.** `getDeclaredMethod` returns a `Method` with the `private` modifier. Why can `invoke` still fail?

> Because lookup and access permission are two separate contracts. You can get `IllegalAccessException` if the caller is not permitted to access it; module encapsulation also restricts opening access.

## API documentation for cross-checking on your JDK

- [Oracle Java SE API — `Class.getMethod(String, Class<?>...)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#getMethod(java.lang.String,java.lang.Class...)): find a `public` method by signature.
- [Oracle Java SE API — `Class.getDeclaredMethod(String, Class<?>...)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#getDeclaredMethod(java.lang.String,java.lang.Class...)): find a directly declared method, any access level.
- [Oracle Java SE API — `Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `getDeclaringClass()`, `isBridge()`, `invoke()`, and `getGenericParameterTypes()`.
- [Oracle Java SE API — `AccessibleObject`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `canAccess()`, `trySetAccessible()`, and reflective access permissions.

**Remember:** Ask **"do I want the `public` API including inherited methods?"** or **"do I want declarations located directly on this type?"** before picking a reflection lookup method. After finding the `Method`, verify accessibility and invoke separately.

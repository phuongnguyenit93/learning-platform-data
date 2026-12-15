# Method.invoke() with Overriding: Virtual Dispatch Still Selects Implementation by Receiver

## 1. Problem: does holding a superclass `Method` mean calling superclass code?

In Java, **overriding** allows a subclass to provide a new implementation of an overridable instance method. When invoking such a method, the JVM selects the implementation according to the **actual runtime type of the receiving object (receiver)**. This remains true when the call is performed through the Reflection API via `java.lang.reflect.Method.invoke(...)`.

Suppose `Base` declares `describe()` and `Child` overrides it. We obtain the `Method` object from `Base.class`, yet pass a `Child` object to `invoke()`:

```text
Method m = Base.class.getDeclaredMethod("describe")
                 |  declaration metadata: Base.describe()
                 v
          m.invoke(new Child())
                 |  actual receiver: Child
                 v
          Child.describe() is executed
```

**Contract to remember:** `Method` identifies the looked-up method (name, parameter list, declaring class, ...); for an overridable instance method, the invocation step still performs *virtual dispatch* to select the implementation matching the receiver. Having `getDeclaringClass()` equal `Base.class` **does not force** `invoke()` to run `Base`'s method body.

This topic belongs to the **Reflection Contracts** chapter of the `JAVA_VERSION_JAVA18` module, helping verify reflection and MethodHandle behavior on your current JDK. Java 18 changed Core Reflection internals (JEP 416), yet the method-selection rules of the public API must still be understood under Java contracts. This lesson uses only APIs and behavior still supported on modern JDKs.

## 2. Complete example: a `Method` obtained from `Base` still runs `Child`'s override

Save the following code as `ReflectionDispatchDemo.java` and run on a modern JDK:

```java
import java.lang.reflect.Method;

public final class ReflectionDispatchDemo {
    public static class Base {
        public String describe() {
            return "Base.describe";
        }

        public String format(Object value) {
            return "Base.format(Object): " + value;
        }

        public static String category() {
            return "Base.category";
        }

        public final String stable() {
            return "Base.stable";
        }
    }

    public static class Child extends Base {
        @Override
        public String describe() {
            return "Child.describe";
        }

        // Different parameter list: overload, does not override format(Object).
        public String format(String value) {
            return "Child.format(String): " + value;
        }

        // Same signature as Base's static method: hiding, not overriding.
        public static String category() {
            return "Child.category";
        }
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Base receiver = new Child();

        Method virtual = Base.class.getDeclaredMethod("describe");
        System.out.println(virtual.getDeclaringClass().getSimpleName());
        System.out.println(virtual.invoke(receiver));

        Method overload = Base.class.getDeclaredMethod("format", Object.class);
        System.out.println(overload.invoke(receiver, "hello"));

        Method staticMethod = Base.class.getDeclaredMethod("category");
        System.out.println(staticMethod.invoke(null));

        Method finalMethod = Base.class.getDeclaredMethod("stable");
        System.out.println(finalMethod.invoke(receiver));
    }
}
```

Expected output:

```text
Base
Child.describe
Base.format(Object): hello
Base.category
Base.stable
```

Step-by-step explanation:

1. `virtual.getDeclaringClass()` returns `Base.class`: the `Method` object genuinely represents the `Base.describe()` declaration.
2. `virtual.invoke(receiver)` runs `Child.describe()` because `receiver` points to a **`Child` object**. The declared type of the Java variable (`Base`) does not erase the object's actual runtime type.
3. `overload` represents the exact signature `format(Object)`. `Child` only has `format(String)`, which is an **overload**, not an override. Hence `Base.format(Object)` executes, even though the actual argument value is a `"hello"` string.
4. `category()` is `static`; the same-named method in `Child` merely *hides* `Base`'s method. Invoking through `Base`'s `Method` runs `Base.category()`; there is no virtual dispatch.
5. `stable()` is `final` and cannot be overridden; even with a `Child` receiver, the implementation remains `Base.stable()`.

In the example, all reflected methods are `public` and in accessible classes, so there is no need to alter access checks with `setAccessible(true)`.

## 3. Separating three steps: finding `Method`, checking receiver, selecting implementation

A common reasoning error is merging **looking up the method via reflection** with **executing the method**. They have distinct roles:

| Step | Rule | Meaning in the example |
|---|---|---|
| Lookup `Method` | `getDeclaredMethod("describe")` picks the declaration by name and parameter type list | Selects `Base.describe()` |
| Check receiver | For instance methods, the object must be compatible with the declaring class and non-`null` | `new Child()` is a `Base`, so valid |
| Invoke method | For overridable instance methods, apply dynamic method lookup on the actual receiver | Runs `Child.describe()` |

This matches a regular Java call:

```java
Base receiver = new Child();
System.out.println(receiver.describe()); // Child.describe
```

With reflection, we explicitly specify the `Method` before calling:

```java
Method m = Base.class.getDeclaredMethod("describe");
System.out.println(m.invoke(receiver));   // Child.describe
```

Both snippets produce the same result in this overriding case. **`Method.invoke()` is not a tool that automatically bypasses virtual dispatch.**

### `getDeclaredMethod()` and `getMethod()` differ at the lookup step

`Class.getDeclaredMethod(name, parameterTypes...)` searches for a method **declared directly** in the specified class or interface; it does not automatically search inherited declarations. `Class.getMethod(...)` searches for a matching `public` method, including inherited methods per API rules.

```java
Method fromBase = Base.class.getDeclaredMethod("describe");
Method fromChild = Child.class.getDeclaredMethod("describe");

System.out.println(fromBase.getDeclaringClass());  // class ReflectionDispatchDemo$Base
System.out.println(fromChild.getDeclaringClass()); // class ReflectionDispatchDemo$Child

Child child = new Child();
System.out.println(fromBase.invoke(child));        // Child.describe
System.out.println(fromChild.invoke(child));       // Child.describe
```

Choosing a `Method` declared on `Base` or `Child` does not change the outcome when the receiver is `Child` and the instance method is overridden. However, **the receiver must be compatible with the declaring class**: a `Method` obtained from `Child.class` cannot be invoked on an object that is only `new Base()`.

```java
Method childMethod = Child.class.getDeclaredMethod("describe");
childMethod.invoke(new Base()); // IllegalArgumentException: receiver is not a Child
```

This example illustrates a runtime error; do not place the last line in a program expected to succeed without handling the exception.

## 4. Cases commonly confused with overriding

Not every pair of same-named methods participates in virtual dispatch. Determine the exact class-hierarchy relationship before predicting results:

| Case | Virtual dispatch to override by receiver? | Explanation |
|---|---|---|
| Properly overridden instance method | **Yes** | Implementation selected at call time by receiver's actual class |
| `abstract` method in superclass/interface, implemented by subclass | **Yes** | Receiver provides the concrete implementation |
| `static` method with same name in subclass | **No** | Static method hiding; invokes the declaration represented by `Method` |
| `final` method | **No override exists** | No overriding implementation to select |
| `private` method with same name in subclass | **No** | Private superclass method is not overridden; access checks still apply |
| Two overloads with different parameter types | **Not overriding** | `Method` was already chosen by parameter types at lookup |

### Overloading is decided before `invoke()` receives arguments

Consider two methods:

```java
public String format(Object value) { /* ... */ }
public String format(String value) { /* ... */ }
```

If you already called `getMethod("format", Object.class)`, the resulting `Method` is the version taking `Object`. Subsequently passing an object whose runtime type is `String` to `invoke(...)` **does not cause reflection to re-select** the `format(String)` overload. To use the `String` overload, you must retrieve the right `Method` using `String.class`.

Distinguishing the two mechanisms prevents bugs in serialization, dependency injection, and RPC frameworks: **overload resolution** determines the signature being called; **override dispatch** determines the method body at call time on the receiver.

### Interfaces also participate in dispatch

A `Method` obtained from an interface can still be invoked on an implementing class object. Example:

```java
interface Greeting {
    String say();
}

final class GreetingImpl implements Greeting {
    @Override
    public String say() {
        return "Hello";
    }
}

Method say = Greeting.class.getMethod("say");
System.out.println(say.invoke(new GreetingImpl())); // Hello
```

This snippet is an example placed in valid Java context with reflection imports and checked exception handling. The same rule also applies when an implementing class overrides an interface **`default` method**: `Method.invoke()` with an implementing class receiver selects the appropriate override.

## 5. Why does a superclass `Method` not let you invoke fixed `super.method()`?

Suppose `Child.describe()` wants to call `super.describe()` from inside its own method body. In Java source, `super.describe()` uses a special invocation mechanism, distinct from a normal virtual call:

```java
public String describeBoth() {
    return super.describe() + " / " + describe();
}
```

When standing **outside** and holding only a `Method` from `Base.class`, the following expression **does not** force the JVM to skip `Child`'s override:

```java
Method baseMethod = Base.class.getDeclaredMethod("describe");
baseMethod.invoke(new Child()); // Still Child.describe
```

If you genuinely need to model a `super`-style call in a tool with appropriate access rights, explore `java.lang.invoke.MethodHandles.Lookup.findSpecial(...)`. That API expresses special method invocation semantics and enforces its own access checks. You cannot simply substitute `Method.invoke()` for `findSpecial` or assume every caller is allowed to invoke superclass implementations directly.

In regular applications, a more maintainable option is clear API design: put shared behavior in a helper method with its own name (e.g., `protected baseDescription()`), and let overrides call that shared helper explicitly when needed.

## 6. Access, arguments, and exceptions do not vanish under reflection

Dynamic dispatch only explains **which method body runs**. `Method.invoke()` still enforces checks on access, receiver, arguments, and exceptions:

| Situation | Typical outcome | Handling hint |
|---|---|---|
| `null` receiver for instance method | `NullPointerException` | Supply a real object |
| Receiver is not an instance of declaring class | `IllegalArgumentException` | Check `method.getDeclaringClass().isInstance(receiver)` for instance methods |
| Wrong argument count/types | `IllegalArgumentException` | Pick the exact signature, prepare exact arguments |
| Method inaccessible from caller | `IllegalAccessException` | Use public APIs or design appropriate module access |
| Invoked method body throws exception | `InvocationTargetException` | Inspect `getCause()` for the underlying exception |
| Method not found at lookup | `NoSuchMethodException` | Check name, parameter types, `getMethod` vs. `getDeclaredMethod` |

Example of an override deliberately throwing an error:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public class InvocationExceptionDemo {
    public static class Base {
        public void execute() { }
    }

    public static class Child extends Base {
        @Override
        public void execute() {
            throw new IllegalStateException("Error from Child.execute");
        }
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Method method = Base.class.getDeclaredMethod("execute");
        try {
            method.invoke(new Child());
        } catch (InvocationTargetException ex) {
            System.out.println(ex.getCause().getClass().getSimpleName());
            System.out.println(ex.getCause().getMessage());
        }
    }
}
```

Result:

```text
IllegalStateException
Error from Child.execute
```

`InvocationTargetException` is the wrapper created by the reflection API when the target method throws an exception; it does not mean dispatch picked the wrong method. For `void` methods, `Method.invoke()` returns `null`.

### Access permissions on modern JDKs

Being able to find a `Method` does not guarantee permission to call it. Java access control checks and module boundaries still apply. Arbitrarily calling `setAccessible(true)` is not guaranteed to succeed on components not opened (`opens`) in the Java Platform Module System; bypassing access checks can be rejected, for instance with `InaccessibleObjectException`.

For application code, prefer `public` methods on accessible types, or declare appropriate `exports`/`opens` when designing frameworks. Do not depend on internal access mechanisms or arbitrary module-opening flags just to force a reflection call to succeed.

## 7. Verifying the contract with minimal test cases

The following tests focus on observable behavior, independent of which underlying mechanism the JVM uses to implement reflection:

| Test | `Method` obtained from | Receiver | Expectation |
|---|---|---|---|
| Instance override | `Base.describe()` | `new Child()` | `Child.describe` |
| No override | `Base.format(Object)` | `new Child()` | `Base.format(Object): hello` |
| Static hiding | `Base.category()` | `null` | `Base.category` |
| `final` method | `Base.stable()` | `new Child()` | `Base.stable` |
| Wrong receiver kind | `Child.describe()` | `new Base()` | `IllegalArgumentException` |
| Override throws error | `Base.execute()` | `new Child()` throwing `IllegalStateException` | `InvocationTargetException`, cause is `IllegalStateException` |

For automated tests, compare **return values or exception types** rather than inspecting JDK internals, stack frames, bytecode details, or `Method.invoke` speed. After JEP 416, Core Reflection's implementation may use MethodHandles internally; the observable contract in the cases above remains what to safeguard across JDK upgrades.

A JUnit test can express the core condition as follows (placed in a test class that already has `Base`/`Child` and proper JUnit imports):

```java
@Test
void invokingBaseMethodDispatchesToChildOverride() throws Exception {
    Method method = Base.class.getDeclaredMethod("describe");
    Base receiver = new Child();

    assertEquals(Base.class, method.getDeclaringClass());
    assertEquals("Child.describe", method.invoke(receiver));
}
```

The test intentionally checks **two facts at once**: `Method` still represents the superclass declaration, while the executing method body comes from the subclass. This is direct proof of the contract to remember.

## 8. Self-check questions

1. Does `Base.class.getDeclaredMethod("describe").invoke(new Child())` execute on `Base` or `Child`? Why does `getDeclaringClass()` still return `Base.class`?
2. If `Child` only adds `format(String)` while `Base` has `format(Object)`, why does passing a `String` to `Base.format(Object)`'s `Method` still not call `Child.format(String)`?
3. Why does a `Method` for a `static` method with the same name as one in a subclass not perform virtual dispatch?
4. When an overriding method throws `IllegalStateException`, which exception does the caller of `Method.invoke()` observe directly and how does it extract the original exception?
5. Why can `Base.class.getDeclaredMethod(...).invoke(child)` not be used to force invoking a `super` implementation?

**Remember:** `Method` describes the chosen method to call; the **actual receiver** determines which override executes when the method is an instance method with virtual dispatch. Clearly separating signature lookup, access checking, and implementation selection ensures proper use of reflection on modern JDKs.

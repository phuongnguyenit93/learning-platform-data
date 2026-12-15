# Method.invoke(): Passing a Receiver for Instance Methods and Rules for Static Methods

## Lesson objective

Within the **Reflection Contracts** group of the Java 18 module, this lesson focuses on a rule that remains valid on modern JDKs: the first parameter of `java.lang.reflect.Method.invoke(Object obj, Object... args)` has a different meaning depending on whether the invoked method is **instance** or **static**.

After this lesson, you will be able to:

- Identify which receiver is valid when invoking an instance method via reflection.
- Explain why when invoking a static method, the `obj` argument is ignored and `null` can be passed.
- Distinguish instance method dispatch (dynamic dispatch) from static method selection.
- Predict errors related to the receiver, arguments, access permission, and exceptions thrown inside the target method.
- Write a small verification test on your current JDK, avoiding misunderstandings caused by boxing, varargs, or module boundaries.

> **Version context:** `Method.invoke` is not a new Java 18 API. It is a reflection contract that remains useful when learning and verifying behavior on modern JDKs. The examples use standard supported Java APIs without relying on internal or obsolete reflection mechanisms.

## 1. Signature of `Method.invoke` and the meaning of the two argument groups

The key method to remember:

~~~java
Object invoke(Object obj, Object... args)
        throws IllegalAccessException, InvocationTargetException;
~~~

You obtain a `Method` object representing the **target method**, then call `invoke` to execute that target method.

- `obj` is the **receiver** passed to the reflective call. If the target method is an instance method, it is the object on which the method runs. If the target method is static, this value is ignored.
- `args` is the list of **arguments to the target method** in exact declaration order. It does not include the receiver.
- The return type of `invoke` is declared as `Object`: primitive return values are boxed; a `void` method yields `null`.

For example, if you have `customer.updateScore(5)`, the reflection equivalent in meaning is `method.invoke(customer, 5)`. For `Math.max(2, 7)`, you can write `method.invoke(null, 2, 7)` because `max` is a static method.

| Target method kind | Role of `obj` | Allowed to pass `null`? | Requirements on `args` |
| --- | --- | --- | --- |
| Instance | Object receiving the call | **No**; `null` causes `NullPointerException` | Match declared parameter count and types, with allowed invocation conversions |
| Static | Ignored; not used to resolve class or instance | **Yes**; this is the clearest way to write it | Same as instance: arguments must still be valid |
| Zero-parameter instance | Still must pass a valid receiver | **No** | Can call `invoke(receiver)` |
| Zero-parameter static | Ignored | **Yes** | Can call `invoke(null)` |

**Reading note:** `obj` is the parameter of `Method.invoke`, whereas `this` (for an instance method) is the reference inside the target method. They are related because a valid receiver becomes the executing object, not two separate arguments that you need to pass.

## 2. Receiver of an instance method

For an instance method, `Method.invoke` requires an actual object compatible with the class or interface **declaring that method**.

- If `Method` is obtained from class `Account`, the receiver can be an `Account` or an object of a subclass of `Account`.
- If `Method` represents an interface instance method, the receiver can be an object of a class implementing that interface.
- A `null` receiver is invalid: Java throws `NullPointerException`.
- A receiver that is not an instance of the method's declaring class/interface causes `IllegalArgumentException`.
- The receiver does not need to have the exact same runtime class as the `Method` object's declaring class; a valid inheritance/`implements` relationship is what matters.

This contract does not depend on whether the receiver happens to have a field with the same name or a method with the same signature. Two **unrelated types** will not substitute for each other just because they look alike.

### Complete example: valid instance and wrong receiver

Create file `MethodInvokeDemo.java`:

~~~java
import java.lang.reflect.Method;

public class MethodInvokeDemo {
    public static class Counter {
        private int count = 10;

        public int add(int delta) {
            count += delta;
            return count;
        }

        public static String label(String value) {
            return "ID:" + value;
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Method add = Counter.class.getMethod("add", int.class);
        Counter counter = new Counter();

        Object result = add.invoke(counter, 5);
        System.out.println(result); // 15 (Integer after boxing)

        try {
            add.invoke(null, 1);
        } catch (NullPointerException expected) {
            System.out.println("instance: null receiver");
        }

        try {
            add.invoke(new Object(), 1);
        } catch (IllegalArgumentException expected) {
            System.out.println("instance: wrong receiver type");
        }

        Method label =
                Counter.class.getMethod("label", String.class);

        System.out.println(label.invoke(null, "A"));         // ID:A
        System.out.println(label.invoke(new Object(), "B")); // ID:B
    }
}
~~~

Run on your JDK:

~~~sh
javac MethodInvokeDemo.java
java MethodInvokeDemo
~~~

Output:

~~~text
15
instance: null receiver
instance: wrong receiver type
ID:A
ID:B
~~~

In `add.invoke(counter, 5)`, `counter` is a valid receiver and `5` is the `delta` parameter of `add`. The call `add.invoke(null, 1)` fails before executing the body of `add`; it does not mean "automatically instantiate a Counter object."

## 3. Rules for static methods

A static method belongs to its **declaring class** rather than running on an instance receiver. Therefore, under the `Method.invoke` contract:

1. `obj` is **completely ignored** for a static method; passing `null` is normal.
2. If a non-`null` object is passed, that object is also ignored, even if it does not belong to the method's declaring class.
3. The `Method` you hold determines **which static method** is invoked; the runtime type of `obj` does not cause Java to re-select a static method.
4. If the class declaring the static method **has not yet been initialized**, the reflective call triggers class initialization before executing the method.

Example from the program above:

~~~java
Method label = Counter.class.getMethod("label", String.class);

label.invoke(null, "A");         // ID:A
label.invoke(new Object(), "B"); // ID:B; receiver is ignored
~~~

Writing `label.invoke(null, "A")` should be preferred in real code: it clearly shows you are intentionally invoking a **static method**. The fact that an incompatible object is still accepted in the `obj` slot is an API rule, not a recommendation to use one.

**Do not confuse:** ignoring the receiver **does not mean** the static method's arguments are also ignored. For instance, `label.invoke(null, 42)` throws an argument type error, because `label`'s declared parameter is `String`.

### Class initialization when invoking static methods

Distinguish three actions:

- Obtaining a `Method` object via `getMethod(...)` is a metadata lookup operation.
- Passing `null` to `Method.invoke` for a static method chooses a receiver **without needing an instance**.
- Actually **invoking** the static method can cause the JVM to initialize the declaring class if that class has not been initialized yet.

Therefore, `method.invoke(null)` can still run static initializers or encounter class initialization errors. Passing `null` is not a mechanism to skip class initialization.

To verify this boundary reliably, also control how the class is loaded: `Class.forName("class.Name")` by default can initialize the class during lookup; the form `Class.forName(name, false, loader)` lets you request loading the class without initializing it yet.

## 4. Instance dispatch and static hiding

When `Method` represents an overridable instance method, calling `invoke` follows **dynamic dispatch**: the JVM can execute the override in the receiver's class.

By contrast, static methods are **not overridden** like instance methods. When a subclass declares a static method with the same signature, that is **method hiding**. Which class the `Method` object was obtained from determines which static version gets invoked.

Example:

~~~java
import java.lang.reflect.Method;

public class DispatchDemo {
    public static class Parent {
        public String kind() {
            return "Parent instance";
        }

        public static String category() {
            return "Parent static";
        }
    }

    public static class Child extends Parent {
        @Override
        public String kind() {
            return "Child instance";
        }

        public static String category() {
            return "Child static";
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Method instance = Parent.class.getMethod("kind");
        Method parentStatic = Parent.class.getMethod("category");
        Method childStatic = Child.class.getMethod("category");

        Child child = new Child();

        System.out.println(instance.invoke(child));
        System.out.println(parentStatic.invoke(child));
        System.out.println(childStatic.invoke(null));
    }
}
~~~

Result:

~~~text
Child instance
Parent static
Child static
~~~

- `instance.invoke(child)` runs `Child.kind()` because `kind` is an overridden instance method.
- `parentStatic.invoke(child)` still runs `Parent.category()`; `child` is ignored when invoking a static method.
- `childStatic.invoke(null)` runs `Child.category()` because the `Method` object points to the static method declared in `Child`.

This is a good test when learners assume "passing a Child as the receiver makes Java select every method from Child." That statement is false for static methods.

## 5. Argument rules, boxing, and varargs

A valid receiver is not enough for `invoke` to succeed. The `args` arguments must match the signature of the **target method**.

### Finding the exact signature

~~~java
Method add = Counter.class.getMethod("add", int.class);
~~~

`getMethod("add", int.class)` searches for primitive parameter `int`. Replacing `int.class` with `Integer.class` looks for a **different signature** and can trigger `NoSuchMethodException`. Reflection does not perform overload resolution from runtime values of `args` like normal Java call syntax; you must retrieve the exact `Method` first.

When executing `invoke`, Java can perform **unboxing** and **widening primitive conversion** permitted by the contract. For example, a method taking `long` can receive an `Integer` argument and convert it to `long`. Java does not perform arbitrary narrowing primitive conversions such as coercing `Long` down to `int`.

~~~java
Method add = Counter.class.getMethod("add", int.class);
Counter counter = new Counter();

add.invoke(counter, Integer.valueOf(2)); // valid: unboxing Integer -> int
// add.invoke(counter, Long.valueOf(2));  // IllegalArgumentException
// add.invoke(counter, (Object) null);    // IllegalArgumentException
~~~

### Two varargs layers to distinguish

`Method.invoke` itself is declared with `Object... args`. However, that **does not** mean Java automatically packs an arbitrary list of arguments into the varargs array of the **target method**.

Suppose we have:

~~~java
public static String merge(String... parts) {
    return String.join("/", parts);
}
~~~

You retrieve the method with:

~~~java
Method merge = Example.class.getMethod("merge", String[].class);
~~~

The corresponding `Method` object has **one parameter** of type `String[]`. To pass that array as **one argument** via `invoke`, cast to `Object`:

~~~java
Object result = merge.invoke(null, (Object) new String[] {"a", "b"});
// "a/b"
~~~

In this example, `Example` is the class declaring `merge`. The `(Object)` cast tells the compiler that the `String[]` array is a single element in `invoke`'s `Object...` list. Do not assume `merge.invoke(null, "a", "b")` will pack two strings into a `String[]` array to call the target method.

## 6. Exceptions and return values

Key exceptions occur at different layers:

| Situation | Exception / result |
| --- | --- |
| `obj == null` when invoking an instance method | `NullPointerException` |
| `obj` has wrong type for an instance method | `IllegalArgumentException` |
| Wrong argument count, incompatible type, or passing `null` to a primitive parameter | `IllegalArgumentException` |
| Insufficient permission to access the target method | `IllegalAccessException` |
| **Target method body** throws an exception | `InvocationTargetException` wrapping the cause from the target method |
| Class initialization of a static method fails | May throw `ExceptionInInitializerError` |
| Target method returns `int` or another primitive type | `Object` receives a boxed value such as `Integer` |
| Target method returns `void` | `invoke` returns `null` |

Example separating **reflection call errors** from **business code errors**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public class FailureDemo {
    public static class Service {
        public void fail() {
            throw new IllegalStateException("business error");
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Method fail = Service.class.getMethod("fail");

        try {
            fail.invoke(new Service());
        } catch (InvocationTargetException e) {
            Throwable cause = e.getCause();
            System.out.println(cause.getClass().getSimpleName());
            System.out.println(cause.getMessage());
        }
    }
}
~~~

Result:

~~~text
IllegalStateException
business error
~~~

`IllegalStateException` came from `Service.fail()`, so it is wrapped by `InvocationTargetException`. By contrast, `fail.invoke(null)` runs into a receiver problem before executing the body, so it does not become `InvocationTargetException` in this scenario.

**When handling errors:** use `InvocationTargetException.getCause()` to inspect the target method's error. Do not lump every reflection exception into "the method ran and failed," because receiver, access, or argument errors happen before the method executes.

## 7. Access permissions still apply

`Method.invoke` does not automatically bypass visibility rules or module encapsulation. Having a `Method` object does not guarantee you have permission to execute the method it represents.

- `getMethod(...)` finds matching `public` methods, including inherited public methods.
- `getDeclaredMethod(...)` finds methods declared directly in the class, including `private` ones, yet finding metadata **does not mean** permission to invoke.
- `IllegalAccessException` can occur when `invoke` lacks sufficient access permission.
- `trySetAccessible()` or `setAccessible(true)` must obey access rules and **strong encapsulation** of the Java module system. You cannot unconditionally open deep access into packages not appropriately `opens`-ed.

Example checking permission without assuming deep access always succeeds:

~~~java
Method method = SomeType.class.getDeclaredMethod("hidden");

if (method.trySetAccessible()) {
    // Only invoke when suppressing access checks is permitted.
    Object value = method.invoke(receiver);
} else {
    System.out.println("Access could not be enabled");
}
~~~

In this snippet, `SomeType` and `receiver` are illustrative placeholders. When testing in practice, substitute an appropriate type and instance. `trySetAccessible()` returns `false` when access cannot be enabled under the rules; in some cases the method can also throw an environment-specific security exception.

Prefer public APIs with explicit contracts. When your own application needs to reflect across module boundaries, configure `exports`/`opens` as specifically needed; avoid designing solutions that depend on accessing internal JDK classes.

## 8. Systematic verification on your JDK

You can use the following table to build test scenarios. Each scenario should run on the same JDK version your application deploys on, recording the declaring class, method modifiers, receiver type, and argument list.

| Verification | Call form | Expected observation |
| --- | --- | --- |
| Instance valid type | `add.invoke(new Counter(), 2)` | Calls `Counter.add` body |
| Instance wrong type | `add.invoke(new Object(), 2)` | `IllegalArgumentException` |
| Instance null | `add.invoke(null, 2)` | `NullPointerException` |
| Static null receiver | `label.invoke(null, "x")` | Calls `Counter.label` |
| Static unrelated receiver | `label.invoke(new Object(), "x")` | Still calls the same `Counter.label` |
| Instance dynamic dispatch | `Parent.kind` invoked on `Child` | Result of `Child`'s override |
| Static hiding | `Parent.category` invoked with `Child` receiver | Still result of `Parent.category` |
| Primitive parameter | `add.invoke(counter, Integer.valueOf(2))` | Valid unboxing, boxed result |
| Target code throws error | `fail.invoke(new Service())` | `InvocationTargetException` with exact `getCause()` |
| Inaccessible member | `invoke` without enabling appropriate access | `IllegalAccessException` when access check fails |

### Mistakes to avoid

**1. "A static method requires a receiver of the right class."** False: `obj` is ignored when the target method is static. What must still be right are declared arguments and access permissions.

**2. "`obj == null` is always valid because `invoke` is reflection."** False: `null` is allowed in the receiver slot for static methods; for instance methods, it throws `NullPointerException`.

**3. "Passing a subclass object always runs the subclass's method."** True only under dynamic dispatch rules for overridable instance methods. Static methods are already fixed by the `Method` object.

**4. "Reflection automatically casts any argument type."** False: only permitted invocation conversions occur; primitive narrowing is not applied automatically.

**5. "Having `getDeclaredMethod` means you can freely invoke private methods."** False: access permissions and module boundaries are still checked.

## 9. Review questions

**Q1.** Why does static `Counter.label` still run when calling `label.invoke(new Object(), "X")`?

**Answer:** Because the `obj` argument is ignored for static methods. The `Method` object identifies `Counter.label`; `"X"` is the first parameter of the target method.

**Q2.** Given `Method kind = Parent.class.getMethod("kind")`, what is the result of `kind.invoke(new Child())`?

**Answer:** If `Child` overrides `kind`, Java invokes `Child`'s override via instance method dynamic dispatch.

**Q3.** Why is `add.invoke(counter, Long.valueOf(5))` not equivalent to `add(5)` when `add` takes `int`?

**Answer:** `invoke` does not allow narrowing primitive conversion from `long` to `int`. Reflective invocation requires arguments matching the signature and allowed conversion rules.

**Q4.** What happens if an instance method is successfully invoked, but its own body throws `IllegalArgumentException`?

**Answer:** The exception thrown by the **target method** is wrapped inside `InvocationTargetException`. This differs from `IllegalArgumentException` thrown directly by `invoke` due to an invalid receiver or argument.

## Summary

- `Method.invoke(obj, args)` uses `obj` as a **mandatory receiver** for instance methods; the receiver must be type-compatible and non-`null`.
- For **static** methods, `obj` is **ignored**, and may be `null` or an object of an unrelated type. The invoked method is the one represented by the `Method` object.
- Instance methods can use dynamic dispatch when the receiver belongs to an overriding subclass; static methods are not selected by receiver.
- A valid reflective call must still obey argument signatures, type conversions, access control, and exception contracts.
- Verification on the current JDK must clearly distinguish errors originating in `invoke` from exceptions thrown by the target method itself.

**Reference material:** Java API `java.lang.reflect.Method.invoke`, `java.lang.reflect.AccessibleObject.trySetAccessible`; Java Language Specification on method invocation, method overriding, and method hiding. Consult the API docs for the exact JDK version you run when verifying behavior in a project.

# canAccess(receiver): Checking Accessibility and Receiver Rules for Static vs. Instance Members

> **Chapter:** Reflection Access Control  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Objective:** Use `AccessibleObject.canAccess(Object receiver)` according to its contract, distinguish `true`/`false` return values from `IllegalArgumentException`, choose the correct receiver for `static` fields/methods, instance fields/methods, and constructors; understand the effects of caller, visibility, JPMS, and the accessible flag on modern JDKs.

## 1. Why Is canAccess(receiver) Important?

Reflection lets Java discover and use class members at runtime. For example:

~~~java
Field field = SomeType.class.getDeclaredField("name");
Method method = SomeType.class.getDeclaredMethod("read");
Constructor<SomeType> constructor =
        SomeType.class.getDeclaredConstructor();
~~~

Obtaining a `Field`, `Method`, or `Constructor` object **does not mean** the current code is guaranteed to be allowed to read the field, invoke the method, or instantiate an object with that constructor.

Sometimes a framework wants to check accessibility before operating. The appropriate API is:

~~~java
boolean allowed = reflectedMember.canAccess(receiver);
~~~

Here `reflectedMember` is a `Field`, `Method`, or `Constructor<?>`. The easiest mistake to make is in the `receiver` parameter:

- **Instance field/method:** must pass a suitable instance object.
- **`static` field/method:** must pass `null`.
- **Constructor:** must pass `null`, because a constructor does not have a receiver instance yet.

If you pass the wrong receiver, `canAccess` does not simply return `false`; it **throws `IllegalArgumentException`**.

Although the learning module covers Java 18, `AccessibleObject.canAccess(Object)` was introduced in **Java 9**. Java 18 includes JEP 416, which reimplements core reflection using Method Handles, yet it **does not** change the receiver contract or the meaning of `canAccess`. This knowledge remains actively used on modern JDKs.

## 2. Identifying Which Objects Support canAccess

`AccessibleObject` is the base class of the reflective objects corresponding to:

| Reflective Object | Lookup Example | Primary Operation |
|---|---|---|
| `Field` | `getDeclaredField("count")` | `get(receiver)`, `set(receiver, value)` |
| `Method` | `getDeclaredMethod("run")` | `invoke(receiver, args...)` |
| `Constructor<?>` | `getDeclaredConstructor(...)` | `newInstance(args...)` |

Each of these objects has the final method `canAccess(Object obj)` inherited from `AccessibleObject`.

The API checks **the current caller's access permission to the reflected member**, taking the receiver into account for instance members. It does not check whether a subsequent `Method.invoke` call will succeed in terms of arguments, exceptions thrown by the method, or business state.

A public method can still throw an exception at runtime. An accessible constructor can still fail inside the constructor body. `canAccess` only addresses the question of reflective access and receiver validity.

## 3. Receiver Rules: Table to Remember

| Reflected Member | Receiver to Pass to `canAccess` | Invalid Receiver |
|---|---|---|
| `static` field | `null` | Any non-`null` object |
| `static` method | `null` | Any non-`null` object |
| Instance field | Instance of the declaring class or subtype | `null` or object of an incompatible type |
| Instance method | Instance of the declaring class or subtype | `null` or object of an incompatible type |
| Constructor | `null` | Any non-`null` object |

For instance members, the receiver type condition is close to:

~~~java
declaringClass.isInstance(receiver)
~~~

That is, the receiver can be a direct instance or an object of a subclass. If the member is declared on an interface, an object implementing the interface can also be a valid receiver according to type compatibility.

**Important:** A type-valid receiver **does not guarantee** `canAccess` returns `true`. Java still checks access based on caller, visibility, module, and the accessible flag state. Conversely, an invalid receiver throws `IllegalArgumentException` before a meaningful boolean result can be produced.

### 3.1. Do Not Pass `this` Mechanically

In generic code, do not pass `this` for every member type:

~~~java
// Wrong if member is static or a constructor:
boolean accessible = member.canAccess(this);
~~~

Classify the member first. For `Field` or `Method`, use `Modifier.isStatic(member.getModifiers())`. For `Constructor`, the receiver is always `null`.

## 4. Complete Example: One Java File and All Member Types

Create a UTF-8 file `CanAccessReceivers.java`:

~~~java
import java.lang.reflect.AccessibleObject;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

class Sample {
    public static int staticCount = 10;
    public int instanceCount = 20;
    private int secret = 30;

    public Sample() {}

    private Sample(String ignored) {}

    public static void ping() {}
    public void tick() {}
    private void hidden() {}
}

class SampleChild extends Sample {}

public class CanAccessReceivers {
    private static void show(
            String label,
            AccessibleObject member,
            Object receiver) {
        try {
            System.out.println(label + "=" + member.canAccess(receiver));
        } catch (IllegalArgumentException exception) {
            System.out.println(label + "=IllegalArgumentException");
        }
    }

    public static void main(String[] args) throws Exception {
        Sample sample = new Sample();
        SampleChild child = new SampleChild();

        Field staticField = Sample.class.getDeclaredField("staticCount");
        Field instanceField = Sample.class.getDeclaredField("instanceCount");
        Field secretField = Sample.class.getDeclaredField("secret");

        Method staticMethod = Sample.class.getDeclaredMethod("ping");
        Method instanceMethod = Sample.class.getDeclaredMethod("tick");
        Method privateMethod = Sample.class.getDeclaredMethod("hidden");

        Constructor<Sample> publicCtor =
                Sample.class.getDeclaredConstructor();
        Constructor<Sample> privateCtor =
                Sample.class.getDeclaredConstructor(String.class);

        show("staticField/null", staticField, null);
        show("staticField/object", staticField, sample);

        show("instanceField/object", instanceField, sample);
        show("instanceField/subclass", instanceField, child);
        show("instanceField/null", instanceField, null);
        show("instanceField/unrelated", instanceField, new Object());

        show("staticMethod/null", staticMethod, null);
        show("staticMethod/object", staticMethod, sample);
        show("instanceMethod/object", instanceMethod, sample);
        show("instanceMethod/null", instanceMethod, null);

        show("publicCtor/null", publicCtor, null);
        show("publicCtor/object", publicCtor, sample);

        show("privateField/before", secretField, sample);
        show("privateMethod/before", privateMethod, sample);
        show("privateCtor/before", privateCtor, null);

        System.out.println("enablePrivateField="
                + secretField.trySetAccessible());
        show("privateField/after", secretField, sample);
    }
}
~~~

Compile with a modern JDK:

~~~shell
javac -encoding UTF-8 -d out CanAccessReceivers.java
~~~

Run:

~~~shell
java -cp out CanAccessReceivers
~~~

Expected output when running this exact file on the classpath (unnamed module):

~~~text
staticField/null=true
staticField/object=IllegalArgumentException
instanceField/object=true
instanceField/subclass=true
instanceField/null=IllegalArgumentException
instanceField/unrelated=IllegalArgumentException
staticMethod/null=true
staticMethod/object=IllegalArgumentException
instanceMethod/object=true
instanceMethod/null=IllegalArgumentException
publicCtor/null=true
publicCtor/object=IllegalArgumentException
privateField/before=false
privateMethod/before=false
privateCtor/before=false
enablePrivateField=true
privateField/after=true
~~~

### 4.1. Why Do Private Members Initially Return false?

`CanAccessReceivers` and `Sample` are **two separate top-level classes**, even though they are in the same source file and the same default package. Code in `CanAccessReceivers` does not have direct Java language access to `private` members of `Sample`.

`getDeclaredField`/`getDeclaredMethod`/`getDeclaredConstructor` can still retrieve metadata about private members; that does not mean there is permission to use them.

If `Sample` were placed as a nested class inside `CanAccessReceivers`, the result could differ because **nestmate access** allows classes belonging to the same nest to access each other's private members. Thus, when testing private rules, use separate top-level classes as shown in the example.

### 4.2. Why Does trySetAccessible Succeed in the Example?

Both classes belong to the same unnamed module. Under conditions the module permits, `trySetAccessible()` can enable the flag that suppresses Java language access checks on **that reflected Field object**. After enabling it, `secretField.canAccess(sample)` returns true.

Do not generalize that `trySetAccessible()` always succeeds for private members of other modules. In named modules with strong encapsulation, a package may need appropriate `opens`.

## 5. Static Fields: Only Use canAccess(null)

Example:

~~~java
Field f = Sample.class.getDeclaredField("staticCount");

System.out.println(f.canAccess(null));          // true
System.out.println(f.canAccess(new Sample()));  // IllegalArgumentException
~~~

A `static` field is associated with the class, not with a specific instance. Therefore, `canAccess` requires a `null` argument.

A common mistake is passing an object simply because that object "has the field":

~~~java
// Violates the canAccess contract for static members:
f.canAccess(sample);
~~~

Even though `sample` is a valid instance of the field's declaring class, this is still an **invalid** receiver.

### 5.1. Notable Difference from Field.get

For a static field, `Field.get(Object obj)` allows the object parameter to be ignored; the caller can pass `null`. The `canAccess` contract is **stricter** regarding the receiver: the argument must be `null`.

~~~java
Field f = Sample.class.getDeclaredField("staticCount");

// When access is permitted:
Object value = f.get(null);     // Read static field
boolean access = f.canAccess(null);
~~~

Do not copy a receiver from a `Field.get(object)` call or from a generic framework into `canAccess` without checking whether the member is static.

## 6. Static Methods: canAccess(null) Differs from Method.invoke(obj)

For a static method:

~~~java
Method m = Sample.class.getDeclaredMethod("ping");
System.out.println(m.canAccess(null));           // true
System.out.println(m.canAccess(new Sample()));   // IllegalArgumentException
~~~

`Method.invoke(Object obj, Object... args)` ignores the `obj` parameter for static methods. However, `canAccess` requires passing `null` for static methods.

Example distinguishing the two contracts:

~~~java
Method m = Sample.class.getDeclaredMethod("ping");

// Static Method.invoke ignores obj:
m.invoke(new Object());

// Static canAccess requires receiver to be null:
System.out.println(m.canAccess(null));

// Wrong:
m.canAccess(new Object());  // IllegalArgumentException
~~~

The two APIs answer different questions. Do not infer that because `invoke` ignores the object for static methods, `canAccess` ignores it too.

In normal practice, you should still use `m.invoke(null)` for static methods so the code is clear and avoids confusion.

## 7. Instance Fields and Methods: A Correctly Typed Object Is Required

For an instance field:

~~~java
Field field = Sample.class.getDeclaredField("instanceCount");
Sample sample = new Sample();

System.out.println(field.canAccess(sample)); // true
~~~

For an instance method:

~~~java
Method method = Sample.class.getDeclaredMethod("tick");
System.out.println(method.canAccess(sample)); // true
~~~

Passing `null`:

~~~java
field.canAccess(null);  // IllegalArgumentException
method.canAccess(null); // IllegalArgumentException
~~~

Passing an object that is not an instance of the declaring class:

~~~java
field.canAccess("not a Sample");  // IllegalArgumentException
~~~

With a subclass object:

~~~java
SampleChild child = new SampleChild();
System.out.println(field.canAccess(child)); // true in this example
~~~

Here `field` is declared by `Sample`, and `SampleChild` extends `Sample`. The receiver type check succeeds; Java then evaluates the caller's access permission.

### 7.1. getDeclaringClass() and getClass() Are Not the Same

`field.getDeclaringClass()` is the class that **declared** the field, not necessarily the runtime class of the receiver.

~~~java
Field field = Sample.class.getDeclaredField("instanceCount");
Sample child = new SampleChild();

System.out.println(field.getDeclaringClass().getName()); // Sample
System.out.println(child.getClass().getName());          // SampleChild
System.out.println(field.canAccess(child));               // true
~~~

If you use `receiver.getClass() == field.getDeclaringClass()` for custom validation, you will falsely reject subclasses. `Class.isInstance` matches the receiver rules better.

## 8. Constructors: Do Not Pass an Instance

`Constructor` is the reflective object corresponding to object creation; checking whether a constructor can be invoked does not involve an existing receiver instance.

~~~java
Constructor<Sample> ctor = Sample.class.getDeclaredConstructor();

System.out.println(ctor.canAccess(null));           // true
System.out.println(ctor.canAccess(new Sample()));   // IllegalArgumentException
~~~

For the private constructor in the example:

~~~java
Constructor<Sample> privateCtor =
        Sample.class.getDeclaredConstructor(String.class);

System.out.println(privateCtor.canAccess(null)); // false
~~~

`Constructor.newInstance(Object... initargs)` takes **constructor arguments**, not a receiver:

~~~java
Constructor<Sample> ctor = Sample.class.getDeclaredConstructor();
Sample sample = ctor.newInstance();
~~~

Do not pass an instance to `canAccess` just to test whether "the object can be created". For constructors, the rule is always `canAccess(null)`.

## 9. Distinguishing Returning false from IllegalArgumentException

The `canAccess` contract has two layers:

**Layer A — Valid receiver check:**

- Static field/method or constructor → receiver must be `null`.
- Instance field/method → receiver must be a compatible instance and non-`null`.
- If wrong → `IllegalArgumentException`.

**Layer B — Access permission check:**

- If the accessible flag is already enabled, it can return `true`.
- Otherwise, evaluate Java language access of the **caller**, member visibility, declaring class, and module.
- Return `true` if permitted, `false` if not permitted.

| Scenario | Result |
|---|---|
| Public instance field, valid receiver, caller permitted | `true` |
| Private instance field, valid receiver, caller in different class/nest not permitted | `false` |
| Public instance field, `null` receiver | `IllegalArgumentException` |
| Public instance method, wrong receiver object type | `IllegalArgumentException` |
| Public static field, any non-`null` receiver object | `IllegalArgumentException` |
| Public static method, `null` receiver and caller permitted | `true` |
| Constructor, any non-`null` receiver object | `IllegalArgumentException` |
| Private constructor, `null` receiver, caller lacks permission | `false` |

Do not write:

~~~java
if (!method.canAccess(null)) {
    // "Not allowed" — wrong if method is an instance method!
}
~~~

This call can throw an exception before entering the `if` branch. To check safely, distinguish static vs. instance first and choose the right receiver.

### 9.1. Do Not Catch IllegalArgumentException and Treat It as false

Wrong behavior:

~~~java
try {
    return method.canAccess(null);
} catch (IllegalArgumentException exception) {
    return false;
}
~~~

This snippet can mask a programming bug (passing the wrong receiver) as a "no permission" conclusion. Instead, determine the member kind properly and ensure the receiver is valid. In general public APIs, surface invalid usage clearly.

## 10. canAccess Depends on the Caller

`canAccess` is a check **for the code calling this method**, not a fixed "public/true" property of the member across the entire JVM.

For example, a private field of class `Account` can be validly accessed by code **inside class `Account` itself**, while another helper class that is not a nestmate has no permission.

The same `Field` object can return different results when `canAccess` is called from two different classes, if the accessible flag has not been enabled and the callers have different Java language access.

Key points to remember:

- The caller is the class making the `canAccess(...)` call.
- Not the class where `getDeclaredField(...)` was previously executed.
- Not always the class that created the target object.
- If you move the check to a helper in another package/module, the result may change.

### 10.1. Avoid "Preflight" Checks in a Different Caller Than the Operation Caller

Suppose framework A calls `canAccess` on behalf of framework B, and then B calls `Field.get`. A's result is not necessarily proof of B's Java language access rights.

When possible, check close to the point where the operation runs. If your architecture has a helper layer, understand that the check is based on the helper as caller; consider designing APIs that do not rely on reflecting non-public members.

### 10.2. The protected Instance Member Case

In a different package, a subclass may have access to a `protected` instance member under Java language rules, but the receiver is restricted to types compatible with the subclass.

Two-file example:

~~~java
// src/base/Base.java
package base;
public class Base {
    protected int score = 7;
}
~~~

~~~java
// src/app/Child.java
package app;
import base.Base;
import java.lang.reflect.Field;

public class Child extends Base {
    public static void main(String[] args) throws Exception {
        Field score = Base.class.getDeclaredField("score");

        Child child = new Child();
        Base base = new Base();

        System.out.println(score.canAccess(child));
        System.out.println(score.canAccess(base));
    }
}
~~~

Compile/run on the classpath:

~~~shell
javac -encoding UTF-8 -d out src/base/Base.java src/app/Child.java
java -cp out app.Child
~~~

Expected output:

~~~text
true
false
~~~

Both `child` and `base` are instances of the declaring class `Base`, so **both are type-valid receivers**. Yet the caller `Child` in a different package only has Java `protected` access for receivers conforming to the subclass `protected` rule. Thus, a type-valid receiver alone is not enough for `canAccess` to return `true`.

Do not try to use `trySetAccessible()` to bypass an application's `protected` rules when you can design a public API or call a method under normal language access rights.

## 11. canAccess and the Accessible Flag Are Different Concepts

Three easily confused APIs:

| API | Role | Changes Access State? |
|---|---|---|
| `canAccess(receiver)` | Asks whether the caller can access the member with this receiver | No |
| `trySetAccessible()` | Attempts to enable access-check suppression if the module allows | Yes, on that reflective object if successful |
| `setAccessible(true/false)` | Requests enabling/disabling access-check suppression | Yes, or throws an error if enabling is not permitted |

Example:

~~~java
Field secret = Sample.class.getDeclaredField("secret");
Sample target = new Sample();

System.out.println(secret.canAccess(target)); // false

boolean enabled = secret.trySetAccessible();
System.out.println(enabled);                  // true in classpath example
System.out.println(secret.canAccess(target)); // true once enabled

secret.setAccessible(false);
System.out.println(secret.canAccess(target)); // false
~~~

The `trySetAccessible()` method is **not** merely a check; when it succeeds, it **modifies the accessible flag** on the reflected object.

`setAccessible(true)` can throw `InaccessibleObjectException` when access cannot be enabled. `trySetAccessible()` returns `false` instead of this exception when access cannot be opened, though code still needs to handle other errors that may arise according to contract and runtime context.

### 11.1. Do Not Use isAccessible() to Answer Modern Questions

`AccessibleObject.isAccessible()` has been deprecated since Java 9 because its name is misleading. It only reports whether the accessible flag is enabled to suppress access checks, **not** whether the current caller can access the member.

A public method can be completely valid to access while its accessible flag is still `false`. Therefore, use `canAccess(receiver)` when you want to check accessibility, rather than relying on the deprecated API.

## 12. Impact of Module exports and opens

Since Java 9, JPMS defines module boundaries. `canAccess` still applies both Java visibility and module permissions. In a named module, packages are not open for deep reflection by default.

Distinguish:

- `exports p;`: allows other modules to compile against and access **public types/members** in package `p` according to Java module rules.
- `opens p;`: allows deep reflection on types/members in package `p` subject to caller module conditions.
- `opens p to some.module;`: opens the package only to the specified module.
- `open module ...`: opens all packages for deep reflection, generally discouraged if only one package is needed.

Example API-providing module:

~~~java
module catalog.core {
    exports com.example.catalog;
}
~~~

And calling module:

~~~java
module inspector.app {
    requires catalog.core;
}
~~~

If `com.example.catalog.Product` is a public class with a public method, the caller `inspector.app` can use reflection on public members when access rules are met. However, `exports` **does not** mean other modules are allowed to enable private access for every member of `Product`.

If an external framework intentionally needs to read private fields, the module owning the package can open it selectively:

~~~java
module catalog.core {
    exports com.example.catalog;
    opens com.example.catalog to inspector.app;
}
~~~

In that case, `trySetAccessible()` on private members can succeed from `inspector.app`.

Points to keep separate:

1. `canAccess(receiver)` does not open a package on its own.
2. `setAccessible(true)` cannot bypass arbitrary module boundaries.
3. `trySetAccessible()` can return `false` when a package is not appropriately opened.
4. A valid `null`/instance receiver is still required even when the accessible flag is enabled.
5. When reflection accesses across modules, the `AccessibleObject` contract has a difference from Java source access: reflective access checks **assume readability**; do not equate them with source compilation results between two modules.

### 12.1. Do Not Make --add-opens Your Default Architectural Solution

The `--add-opens module/package=target.module` option can help with diagnostics or migration in environments where you control JVM flags. For code in your own project, prefer targeted `opens` declarations in `module-info.java` or build an adequate public API.

`--illegal-access` is not recommended: this option is obsolete and is no longer a mechanism to open JDK modules deeply in modern Java releases. Do not rely on internal reflection hooks to bypass strong encapsulation.

## 13. What Happens After canAccess Returns true?

`true` is not a promise that the subsequent operation is guaranteed to succeed. Situations that can still fail:

- `Method.invoke` passed the wrong number or types of arguments → argument error.
- The invoked method throws an exception → reflection wraps it in `InvocationTargetException`.
- `Field.set` on a non-modifiable field → can fail even when reading is permitted.
- Constructor is permitted to be called, yet code inside throws an exception.
- Receiver was valid at check time, but the actual call passes a different object or `null`.
- Application code requires other business permissions/validations outside Java language access.

Example:

~~~java
Method method = String.class.getDeclaredMethod(
        "substring", int.class);

String value = "Java";

if (method.canAccess(value)) {
    try {
        System.out.println(method.invoke(value, 1)); // "ava"
    } catch (ReflectiveOperationException exception) {
        throw new RuntimeException("Invocation failed", exception);
    }
}
~~~

If you change argument `1` to an out-of-bounds index, the accessible method can still throw `StringIndexOutOfBoundsException`, which reflection wraps in `InvocationTargetException`.

### 13.1. final Fields and Records Do Not Become Mutable

Even though `setAccessible(true)` can enable the access flag in some cases, it does not grant arbitrary write capability to non-modifiable final fields defined by the Javadoc, including static final fields and final fields belonging to hidden classes or records.

`canAccess` concerns whether a reflected object can be used under access checks; it is not an API that verifies full mutability of a field.

## 14. Utility Function to Select the Receiver for Field/Method/Constructor

If a tool processes multiple kinds of reflective members, you can write a helper to select the proper receiver before calling `canAccess`.

~~~java
import java.lang.reflect.AccessibleObject;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

public final class ReflectionAccessCheck {

    public static boolean canUse(
            AccessibleObject member,
            Object instance) {

        if (member instanceof Constructor<?>) {
            return member.canAccess(null);
        }

        if (member instanceof Field field) {
            if (Modifier.isStatic(field.getModifiers())) {
                return field.canAccess(null);
            }
            requireReceiver(field.getDeclaringClass(), instance);
            return field.canAccess(instance);
        }

        if (member instanceof Method method) {
            if (Modifier.isStatic(method.getModifiers())) {
                return method.canAccess(null);
            }
            requireReceiver(method.getDeclaringClass(), instance);
            return method.canAccess(instance);
        }

        throw new IllegalArgumentException(
                "Unsupported reflected member: " + member);
    }

    private static void requireReceiver(
            Class<?> declaringClass,
            Object instance) {

        if (!declaringClass.isInstance(instance)) {
            throw new IllegalArgumentException(
                    "Expected receiver instance of "
                            + declaringClass.getName());
        }
    }
}
~~~

What is right here:

- Constructor → `canAccess(null)`.
- Static field/method → `canAccess(null)`.
- Instance field/method → check `Class.isInstance` first, then `canAccess(instance)`.
- Incompatible receiver → detect and report the programming error, rather than silently returning `false`.

**Important limitation:** This helper queries the access of **class `ReflectionAccessCheck`**, which is the direct caller of `canAccess`. If other code in a different package/module uses the helper and then accesses the member itself, the result will not necessarily match a `canAccess` call made directly in that code. The helper is useful when it performs the reflection operation itself or when you have clearly designed the trust boundary.

Because it uses pattern matching for `instanceof`, the example requires a JDK supporting the feature finalized in Java 16. If your project targets Java 17+ or a modern JDK baseline, this syntax fits; for older targets, use a traditional cast.

## 15. Diagnostic Workflow When canAccess Returns false or Throws

When a framework reports that a member cannot be accessed:

1. Determine whether the reflective object is a `Field`, `Method`, or `Constructor`.
2. Print `getDeclaringClass().getName()` and `getModifiers()` to know the declaring class and modifiers.
3. Use `Modifier.isStatic(...)` if it is a field/method.
4. Choose the receiver: static/constructor → `null`; instance → matching object.
5. If `IllegalArgumentException` still occurs, inspect the receiver error or member kind first.
6. If `false` is returned, check the visibility of the member and its declaring class.
7. Check which class is actually calling `canAccess`; a different helper/caller can change the result.
8. If using named modules, inspect `exports` and `opens` on the owning module.
9. If deep reflection is needed, call `trySetAccessible()` intentionally and handle `false`.
10. Do not use the deprecated `isAccessible()` instead of `canAccess`.
11. Verify the real operation path: `Field.get`, `Method.invoke`, or `Constructor.newInstance`.
12. Separate access permission errors from argument errors, method-body exceptions, and final field errors.
13. Record the JDK version, class/module/package, and call path so diagnostics are reproducible.

For convenient observation:

~~~java
import java.lang.reflect.Member;
import java.lang.reflect.Modifier;

static void describe(Member member) {
    System.out.println("declaring=" + member.getDeclaringClass().getName());
    System.out.println("modifiers=" + Modifier.toString(member.getModifiers()));
}
~~~

When working with `Field`/`Method`/`Constructor`, all of them implement the `Member` interface, so this helper can be used to read metadata.

Do not log sensitive data from private fields when you only need to inspect access control; metadata is usually enough to locate the issue.

## 16. Common Misconceptions

| Misconception | Correct Rule |
|---|---|
| `canAccess(null)` can check every member | For instance fields/methods, it throws `IllegalArgumentException` |
| Static fields/methods can pass an instance to `canAccess` | Must pass `null` |
| Constructors need a test object passed in | Constructors require `null` |
| Wrong receiver object type returns `false` | Wrong type → `IllegalArgumentException` |
| `canAccess` returns `true` because the member was found via `getDeclared...` | Obtaining metadata does not grant usage rights |
| Private members always return `false` | Caller in the same class/nest or the accessible flag can make it `true` |
| `canAccess` is a fixed property of the member | Depends on caller, receiver, accessibility, and module |
| `trySetAccessible()` only checks without changing anything | It can enable the accessible flag |
| `isAccessible()` is an equivalent way to check access | Deprecated; only reflects the accessible flag |
| `exports` permits deep reflection into private members | Requires appropriate `opens` to enable cross-module check suppression |
| Static `Method.invoke` allows an object so `canAccess` does too | The two APIs have different contracts |
| `canAccess` true guarantees `invoke`/`set` succeeds | Arguments, body exceptions, or final fields can still make the operation fail |
| JEP 416 newly added `canAccess` in Java 18 | `canAccess` existed since Java 9; JEP 416 changed the core reflection implementation |

## 17. Practice Exercises

### Exercise 1 — Receiver Matrix

Run `CanAccessReceivers.java`. Record the results for static field/method, instance field/method, and constructor with a `null`, compatible-type, and incompatible-type receiver.

**Passing criteria:** Accurately explain cases of `true`, `false`, or `IllegalArgumentException`.

### Exercise 2 — Subclass Receiver

Create a subclass of `Sample` and pass a subclass object to `canAccess` for a public instance field or method declared on `Sample`.

**Passing criteria:** Does not require the receiver's runtime class to equal the declaring class; checks appropriate inheritance compatibility.

### Exercise 3 — Private Access and Nestmates

Move `Sample` into a nested class inside the test class, then compare private field access with the case of two separate top-level classes.

**Passing criteria:** Recognize why the result can change when the caller becomes a nestmate.

### Exercise 4 — Protected Receiver Across Packages

Run the `Base` and `Child` example. Test one receiver as `Child` and one receiver as `Base`.

**Passing criteria:** Explain why both are type-valid while protected instance access can differ.

### Exercise 5 — JPMS exports and opens

Create two named modules: one module has a public type with a private field, the other uses reflection. Try `exports` alone, then add `opens ... to ...`.

**Passing criteria:** `canAccess` for the private field is initially `false` from the external module caller; `trySetAccessible` enables only when the package is appropriately opened.

### Exercise 6 — Public Method That Fails on Invoke

Use `Method.invoke` to call a public method with an invalid argument after `canAccess` returns `true`.

**Passing criteria:** Distinguish valid access permission from `InvocationTargetException` or operation argument errors.

## 18. Checklist When Using canAccess in a Framework

- [ ] Distinguished `Field`, `Method`, and `Constructor`.
- [ ] For static fields/methods, always call `canAccess(null)`.
- [ ] For constructors, always call `canAccess(null)`.
- [ ] For instance fields/methods, have a non-null receiver.
- [ ] Receiver is an instance of the declaring class or a valid subtype.
- [ ] Do not collapse receiver `IllegalArgumentException` into a `false` result.
- [ ] Understand the current caller is the class invoking `canAccess`.
- [ ] Do not treat the result as a permanent global property of the member.
- [ ] Do not confuse `getDeclared...` with access permission.
- [ ] Do not use deprecated `isAccessible()`.
- [ ] Use `trySetAccessible` intentionally only when deep reflection is genuinely needed.
- [ ] Checked `exports`/`opens` across named modules.
- [ ] Do not default to `--add-opens` as a long-term architectural solution.
- [ ] Separate access checks from `final` field writability and invoked code exceptions.
- [ ] Have tests covering classpath/module path and protected/nestmate cases where appropriate.
- [ ] Verified against the Javadoc on the exact JDK version being run.

## 19. Official References

1. [AccessibleObject — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html): contract for `canAccess(Object)`, receiver, `trySetAccessible`, `setAccessible`, module access, and deprecated `isAccessible`.
2. [Field — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Field.html): `get`/`set` and receiver semantics for static fields.
3. [Method — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html): `invoke`, receivers for static and instance methods, and exceptions.
4. [Constructor — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Constructor.html): `newInstance` and constructor access.
5. [Modifier — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Modifier.html): `isStatic`, `isPublic`, modifier bits.
6. [Java Language Specification `6.6 — Access Control](https://docs.oracle.com/javase/specs/jls/se27/html/jls-6.html#jls-6.6): public/protected/package/private access.
7. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): changed core reflection implementation in Java 18 without changing the receiver contract.
8. [JEP 261 — Module System](https://openjdk.org/jeps/261): background on `exports`/`opens` and strong encapsulation.

**Expected outcome:** You know how to use `canAccess(null)` for static members and constructors, pass an appropriate instance for instance fields/methods, properly recognize `IllegalArgumentException` on wrong receivers vs. `false` when access is denied. You also understand that reflection access depends on caller, accessible flag, and module boundaries; JEP 416 changed the implementation in Java 18 rather than altering these rules.

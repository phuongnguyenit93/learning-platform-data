# Looking Up Static, Virtual, and Constructor Methods with MethodHandles.Lookup

## 1. Objective and Context

`java.lang.invoke.MethodHandle` is a typed reference to a behavior that can be invoked at runtime. In modern Java, the standard way to obtain a handle pointing to a method or constructor is through `MethodHandles.Lookup`. This lesson focuses on **three specific lookups**:

- **`findStatic`**: looks up a `static` method — invoked without a receiver object.
- **`findVirtual`**: looks up an instance method — the handle accepts an extra **receiver** as its first argument and uses dynamic method dispatch.
- **`findConstructor`**: looks up a constructor — the handle is invoked to allocate **a new object**.

All three APIs have existed since Java 7 and **continue to be supported in Java 17+**. The explanations and examples prioritize Java 17, Java Platform Module System (JPMS) access rules, and current typed-invocation rules.

**When should you use them?** When a framework, mapper, plugin, or runtime component must select behavior from verified metadata or configuration. For calls already known at compile time, direct Java code, lambdas, or method references are usually simpler.

## 2. Three Building Blocks Before Looking Up

### 2.1. `MethodHandles.Lookup` — lookup privileges

~~~java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

`MethodHandles.lookup()` returns a `Lookup` whose access privileges correspond to **the class where it is called**. It cannot by default read or invoke every private member of every class. The `find...` operations use these privileges to verify access to the target.

- `lookup()`: used for lookups anchored in the current class's context.
- `publicLookup()`: used for publicly accessible members in an appropriate class/module context.
- `privateLookupIn(targetClass, callerLookup)`: intended for cases genuinely needing private access when permitted; in modular environments, the package may need `opens` under JPMS rules. Do not treat this API as a way to bypass security boundaries.

### 2.2. `MethodType` — method signature

~~~java
import java.lang.invoke.MethodType;

// Method returning int, taking two ints:
MethodType twoIntsToInt =
        MethodType.methodType(int.class, int.class, int.class);

// Method returning String, taking one String:
MethodType stringToString =
        MethodType.methodType(String.class, String.class);

// No arguments, returning String:
MethodType noArgsToString =
        MethodType.methodType(String.class);
~~~

These are **snippets placed inside a Java method**, not a standalone Java file. Formula:

~~~text
MethodType.methodType(RETURN_TYPE, PARAMETER_TYPE_1, PARAMETER_TYPE_2, ...)
~~~

For example, `MethodType.methodType(int.class, int.class, int.class)` prints as `(int,int)int`. Order and types are exact: `int.class` differs from `Integer.class`; `String.class` differs from `Object.class`. `MethodType` does not contain the method **name**; the name is passed separately to `findStatic` and `findVirtual`.

### 2.3. `MethodHandle` — looked-up behavior

~~~java
// Illustrative snippet after creating a handle:
MethodType actual = handle.type();
System.out.println(actual);
~~~

Every handle has a fixed, immutable type. To call it via `invokeExact`, the call site must match **the argument count, every parameter type, and the return type** of `handle.type()`. `invoke` allows certain conversions via `asType`, though not arbitrary ones. These rules are essential when comparing the three handle kinds below.

## 3. Comparison Table of the Three Lookups

| API | Target behavior | `MethodType` passed at lookup | Resulting `MethodHandle` type |
| --- | --- | --- | --- |
| `lookup.findStatic(C.class, "m", type)` | `static R m(P...)` | `(P...)R` | `(P...)R`; no receiver |
| `lookup.findVirtual(C.class, "m", type)` | Instance `R m(P...)` | `(P...)R`; **receiver omitted** | `(C,P...)R`; receiver prepended |
| `lookup.findConstructor(C.class, ctorType)` | `new C(P...)` | `(P...)void` | `(P...)C`; returns new instance |

`C` is the target class being looked up; `P...` are the declared parameter types, and `R` is the return type. The table shows the standard non-varargs case. A method or constructor declared with varargs can produce a **variable-arity** handle under specific rules; when fixed-arity invocation is needed, see `asFixedArity()`.

Three common pitfalls:

1. **`findVirtual` adds the receiver to the *resulting handle*, not to the `MethodType` used for lookup.**
2. **`findConstructor` takes `void.class` as the return type when looking up**, but the invoked handle returns an instance of class `C`.
3. **`findStatic` has no receiver**; do not use `findVirtual` to look up a method declared `static`.

## 4. Looking Up Static Methods: `findStatic`

API signature:

~~~java
MethodHandle findStatic(
        Class<?> refc, String name, MethodType type)
        throws NoSuchMethodException, IllegalAccessException;
~~~

Suppose a class has the method:

~~~java
public static int add(int a, int b) {
    return a + b;
}
~~~

Lookup:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle addHandle = lookup.findStatic(
        Example.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));
~~~

This snippet illustrates usage **inside an application that already defines class `Example`** containing `public static int add(int,int)`. If the class/type mismatches or access is denied, lookup fails; this snippet is not a standalone runnable program.

`addHandle.type()` is `(int,int)int`. Invoking the handle:

~~~java
int answer = (int) addHandle.invokeExact(4, 5);
System.out.println(answer); // 9
~~~

Calling `invokeExact` requires a `throws Throwable` context or appropriate `catch`, because invoking a handle can propagate exceptions from the target. The `(int)` cast in the expression ensures the compiler generates a call site with **return type int**, matching the handle's type.

### Finding the right overload

Suppose a class has:

~~~java
public static int combine(int x, int y) {
    return x + y;
}

public static String combine(String x, String y) {
    return x + y;
}
~~~

`findStatic` does not pick an overload from arguments passed at a later call; it resolves by **name + exact `MethodType`**. For example:

~~~java
MethodHandle numbers = lookup.findStatic(
        Example.class, "combine",
        MethodType.methodType(int.class, int.class, int.class));

MethodHandle strings = lookup.findStatic(
        Example.class, "combine",
        MethodType.methodType(
                String.class, String.class, String.class));
~~~

Both snippets still assume `Example` and `lookup` are declared in scope. Supplying `Integer.class` instead of `int.class` for a primitive method fails to match the signature. If you want to adapt types after finding the right handle, consider the `asType(...)` adapter or `invoke(...)` according to allowed conversion rules.

**Static methods have no dynamic override dispatch:** a static method is not overridden in the virtual dispatch sense. When polymorphism depending on the **actual runtime object** is required, use an instance method via `findVirtual`.

## 5. Looking Up Instance Methods: `findVirtual`

API signature:

~~~java
MethodHandle findVirtual(
        Class<?> refc, String name, MethodType type)
        throws NoSuchMethodException, IllegalAccessException;
~~~

Example looking up `String.substring(int)`:

~~~java
MethodHandle substring = MethodHandles.lookup().findVirtual(
        String.class,
        "substring",
        MethodType.methodType(String.class, int.class));
~~~

The lookup `MethodType` is `(int)String` because `substring` is an instance method taking one `int` argument and returning `String`. However, the returned handle has type **`(String,int)String`**: the first parameter is the receiver — the string on which the method is called.

~~~java
String piece = (String) substring.invokeExact("abcdef", 2);
System.out.println(piece); // cdef
~~~

This example must be placed inside a method declaring `throws Throwable` or handling exceptions; it is not a standalone Java file. Pass the receiving `String` before the `int` argument. Omitting the receiver or passing an `Object` holding a string without matching the call-site type causes `invokeExact` to fail type matching.

### Dynamic method dispatch (virtual dispatch)

Suppose:

~~~java
class Message {
    public String say(String name) {
        return "Hello " + name;
    }
}
class LoudMessage extends Message {
    @Override
    public String say(String name) {
        return "HEY " + name;
    }
}
~~~

When looking up `Message.say(String)` via `findVirtual(Message.class, ...)`, the handle has type `(Message,String)String`. At execution time, if the actual receiver is `new LoudMessage()`, the JVM invokes the overridden `say` in `LoudMessage`. The **static receiver type at the call site** must still match `Message` when using `invokeExact`.

This is a major difference from `findStatic`: the target instance method is dispatched based on the object's runtime class according to Java overriding and interface rules. For special `super` calls, private methods, or different invocation semantics, do not assume `findVirtual` substitutes for `findSpecial`.

### Pre-binding the receiver when needed

~~~java
// virtualSay has type (Message,String)String;
// created is an existing Message instance.
MethodHandle fixed = virtualSay.bindTo(created);

// fixed has type (String)String:
String result = (String) fixed.invokeExact("Lan");
~~~

`bindTo` creates a new handle with the first reference argument (here the receiver) fixed. It does not invoke the target immediately. Variables `virtualSay` and `created` in this fragment are declared in the complete program in Section 7.

## 6. Looking Up Constructors: `findConstructor`

API signature:

~~~java
MethodHandle findConstructor(Class<?> refc, MethodType type)
        throws NoSuchMethodException, IllegalAccessException;
~~~

Suppose the class is:

~~~java
public class Message {
    public Message(String prefix) {
        // Initialize object state.
    }
}
~~~

Looking up the constructor taking `String`:

~~~java
MethodHandle ctor = MethodHandles.lookup().findConstructor(
        Message.class,
        MethodType.methodType(void.class, String.class));
~~~

**Why `void.class`?** The lookup type describes the constructor's *JVM signature*: `(String)void`. Yet the **resulting** handle performs *object creation* and has type **`(String)Message`**. Therefore:

~~~java
Message message = (Message) ctor.invokeExact("Hello");
~~~

These are illustrative fragments that must be placed in proper scope with class `Message` and a method declaring `throws Throwable`. Unlike `findVirtual`, a constructor **does not take an existing instance as receiver**; it allocates a new instance. Java constructors are not inherited like instance methods.

Practical notes:

- Zero-argument constructor: use `MethodType.methodType(void.class)` for lookup; the handle has type `()C`.
- Overloaded constructors: exact parameter types are required in `MethodType`; overloads are not inferred from call-time argument values.
- Check access rights on both the constructor and its class before lookup; a private constructor cannot be arbitrarily obtained via `publicLookup()`.
- You cannot instantiate an interface or abstract class by looking up a constructor as you would for a concrete instantiable class.
- When polymorphic dispatch among already-created classes is needed, use instance methods/`findVirtual`; a constructor is always tied to the specific class looked up.

## 7. Complete Runnable Java 17+ Example

The following example exercises all three lookups, prints handle types, demonstrates virtual dispatch, invokes a constructor, and illustrates an `invokeExact` type mismatch. It requires only **JDK 17+** and has no external dependencies.

Create the file **`LookupMethodsDemo.java`**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class LookupMethodsDemo {
    public static int add(int a, int b) {
        return a + b;
    }

    public static class Message {
        private final String prefix;

        public Message(String prefix) {
            this.prefix = prefix;
        }

        public String say(String name) {
            return prefix + " " + name;
        }
    }

    public static class LoudMessage extends Message {
        public LoudMessage() {
            super("unused");
        }

        @Override
        public String say(String name) {
            return "HEY " + name;
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // Static: exact name and signature (int,int)int.
        MethodHandle staticAdd = lookup.findStatic(
                LookupMethodsDemo.class, "add",
                MethodType.methodType(
                        int.class, int.class, int.class));
        System.out.println("static type: " + staticAdd.type());
        System.out.println(
                "static call: " + (int) staticAdd.invokeExact(4, 5));

        // Virtual: lookup type (String)String;
        // resulting handle type (Message,String)String.
        MethodHandle virtualSay = lookup.findVirtual(
                Message.class, "say",
                MethodType.methodType(String.class, String.class));

        System.out.println("virtual type correct: " +
                virtualSay.type().equals(MethodType.methodType(
                        String.class, Message.class, String.class)));

        Message normal = new Message("Hello");
        Message loud = new LoudMessage();

        System.out.println("virtual normal: " +
                (String) virtualSay.invokeExact(normal, "Lan"));
        System.out.println("virtual override: " +
                (String) virtualSay.invokeExact(loud, "Lan"));

        // Constructor: lookup type (String)void;
        // resulting handle type (String)Message.
        MethodHandle construct = lookup.findConstructor(
                Message.class,
                MethodType.methodType(void.class, String.class));

        System.out.println("constructor type correct: " +
                construct.type().equals(MethodType.methodType(
                        Message.class, String.class)));

        Message created = (Message) construct.invokeExact("Hi");
        System.out.println("constructor: " + created.say("Minh"));

        // bindTo fixes the receiver of the virtual handle:
        // (Message,String)String -> (String)String.
        MethodHandle boundSay = virtualSay.bindTo(created);
        System.out.println("bound type: " + boundSay.type());
        System.out.println("bound call: " +
                (String) boundSay.invokeExact("An"));

        // invokeExact requires the return type to match as well.
        try {
            Object wrong = staticAdd.invokeExact(4, 5);
            System.out.println(wrong);
        } catch (WrongMethodTypeException ex) {
            System.out.println("wrong type: " +
                    ex.getClass().getSimpleName());
        }
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac --release 17 LookupMethodsDemo.java
java LookupMethodsDemo
~~~

`stdout`:

~~~text
static type: (int,int)int
static call: 9
virtual type correct: true
virtual normal: Hello Lan
virtual override: HEY Lan
constructor type correct: true
constructor: Hi Minh
bound type: (String)String
bound call: Hi An
wrong type: WrongMethodTypeException
~~~

Explanation of each group:

1. `findStatic` finds `add(int,int)`; the handle preserves `(int,int)int` and returns `9` when invoked.
2. `findVirtual` looks up `Message.say(String)` with a type **excluding the receiver** at lookup time. The `type().equals(...)` check proves the handle prepended `Message`.
3. Both `normal` and `loud` are declared as type `Message` so the `invokeExact` call site matches the receiver parameter. Because `loud` has runtime class `LoudMessage`, the call dispatches to the overridden `say`, printing `HEY Lan`.
4. `findConstructor` takes `(String)void` while the handle returns `Message`. The resulting `created` instance works like any normal Java object.
5. `bindTo(created)` fixes the receiver and changes the handle's type to `(String)String`.
6. `Object wrong = staticAdd.invokeExact(4, 5)` expects call-site return `Object`, whereas the handle returns `int`. The JVM throws `WrongMethodTypeException`; the example catches it intentionally to print a clear message.

`main` uses `throws Throwable` for illustration because `invokeExact` is declared to propagate any exception from the target. In production code, handle errors at the proper application boundary and log the specific cause.

## 8. Common Errors During Lookup

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `NoSuchMethodException` from `findStatic` | Wrong name, wrong type, method is not static, or overload mismatch | Verify actual method and `MethodType`, ensure `findStatic` is appropriate |
| `NoSuchMethodException` from `findVirtual` | Name/signature mismatch or static method | Pass only declared parameters in `MethodType`; do not add receiver here |
| `NoSuchMethodException` from `findConstructor` | No constructor with matching parameter list; wrong return type | Use `void.class` when constructing the lookup type, match the right overload |
| `IllegalAccessException` during lookup | Class, method, or constructor is inaccessible given Lookup/module rights | Check public/private, package, `exports`/`opens`, and Lookup context |
| `WrongMethodTypeException` at `invokeExact` | Wrong arity, receiver, parameter type, **or return type** | Print `handle.type()` and match the call-site descriptor exactly |
| `ClassCastException` or type error with `invoke` | Adapter exists but runtime value is incompatible | Review `asType`/boxing/unboxing/reference casting rules |
| Subclass override is not invoked as expected | Looked up `static` by mistake or used different invocation semantics | Use `findVirtual` on an instance method with the appropriate runtime receiver |
| Passing wrong receiver class to `invokeExact` | Handle requires the lookup class receiver type, while call site uses another type | Declare the receiver variable matching `handle.type()`; use `asType` for controlled adaptation |
| Constructor lookup succeeds, but calling with `Object` return fails | `invokeExact` does not implicitly widen return type from `C` to `Object` | Cast directly `(C) ctor.invokeExact(...)` or use `invoke`/controlled adapter |
| `publicLookup()` cannot read a member in a module | Member is not public or package is not exported appropriately | Design a valid public API or grant access intentionally via module directives |

**Distinguishing failure timing:** errors regarding name, signature, and privileges occur **when looking up the handle**; call-site type errors occur **when invoking the handle**. Do not simply catch `Exception` and return `null`, which hides root causes; report errors with enough context—class, method name, and `MethodType`—without exposing sensitive data.

## 9. Lookup, Access Control, and Modern Design

### Access privileges are not elevated automatically

`Lookup` can be viewed as a capability: it carries permission to inspect and locate members based on its origin context. A legitimately created `MethodHandle` pointing to a private member can later be invoked even by code that lacks the privileges to look up that member itself. Therefore:

- Never distribute a broad `Lookup` or a handle to a sensitive method to untrusted components.
- Never build a mechanism accepting arbitrary class names, method names, and types from user input to look up and invoke without allowlisting and authorization checks.
- For modular applications (`module-info.java`), review module relationships, package `exports`, and `opens`; ensure public APIs define intentional boundaries.
- Caching/storing handles does not replace evaluating business security policies at usage time; business permissions must still be enforced independently.

### Maintainable framework pattern

A common implementation flow:

~~~text
Validated metadata
  -> Identify class, operation kind, name, and MethodType
  -> Lookup.findStatic / findVirtual / findConstructor
  -> Verify handle.type() and caller contract
  -> Cache handle under a sufficiently specific key where appropriate
  -> Invoke within permitted scope and handle errors explicitly
~~~

Do not guess performance: MethodHandle can be well optimized by the JVM at stable call sites, yet lookup, adaptation, boxing, type checking, and dynamic call patterns carry overhead. If optimizing a hot path, measure with a reliable benchmark before concluding it is faster than reflection or direct calls.

`MethodHandle` is a typed executable reference, not an API for listing all methods or inspecting annotations. When class structure discovery is needed, `Class` and `java.lang.reflect` remain appropriate; from a selected, accessible `Method`, you can use `Lookup.unreflect` if you need a handle.

### Scope of this lesson

`findSpecial` serves invocation semantics distinct from ordinary virtual dispatch; `findGetter`/`findSetter` target fields, and `VarHandle` addresses variable/atomic access modes. These are related APIs, not the three method/constructor lookups covered here. Do not treat `findVirtual` as a catch-all term for every method invocation mechanism.

## 10. Checklist When Using the Three APIs

1. Classify the behavior: **static**, **instance virtual**, or **constructor**.
2. Use the appropriate `Lookup` based on actual caller/module privileges; do not bypass access controls.
3. Specify the exact member name and `MethodType` matching the signature; distinguish `int` from `Integer`, declaring class, and overloads.
4. For `findStatic`: do not include a receiver in the lookup type or invocation arguments.
5. For `findVirtual`: **the lookup type excludes the receiver**, whereas invoking the handle requires passing the receiver first; overriding depends on the receiver's runtime class.
6. For `findConstructor`: **use `void.class` in the lookup type**, while the handle returns an instance of the constructed class.
7. Check `handle.type()` before calling `invokeExact`; match the **call-site return type** as well.
8. Separate **lookup** errors (`NoSuchMethodException`, `IllegalAccessException`) from **invocation** errors (`WrongMethodTypeException`, target exceptions).
9. Never share sensitive capabilities indiscriminately; validate dynamic metadata and caller access policies.
10. Prefer ordinary Java code when runtime behavior selection is unnecessary; benchmark before adding complex caches and adapters.

**Takeaway:**

~~~text
findStatic:      (P...)R    -> (P...)R
findVirtual:     (P...)R    -> (C,P...)R
findConstructor: (P...)void -> (P...)C
~~~

The left column shows the `MethodType` passed during lookup; the right shows the resulting handle type. This is the single most important formula to avoid getting the receiver and constructor return type wrong.

## Current References

- [Java SE 17 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findStatic`, `findVirtual`, `findConstructor`, and access control.
- [Java SE 17 — MethodHandle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): `type()`, `invokeExact`, `invoke`, `bindTo`, and type conversions.
- [Java SE 17 — MethodType](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodType.html): parameter types and return types.
- [Java SE 17 — MethodHandles](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): creating `Lookup` and handle combinators.

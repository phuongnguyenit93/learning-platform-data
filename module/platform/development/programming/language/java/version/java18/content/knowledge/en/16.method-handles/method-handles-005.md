# findVirtual(): Receiver as the First Parameter and Virtual Dispatch Preserved

> **Chapter:** MethodHandle  
> **Module:** `JAVA_VERSION_JAVA18` — exploring Java API contracts still useful on modern JDKs, including `MethodHandles.Lookup`, `MethodType`, and `MethodHandle.invokeExact()`. Examples use APIs supported from Java 18 onward.

## Lesson Objectives

After this lesson, you will be able to:

1. Create a `MethodHandle` via `MethodHandles.Lookup.findVirtual()` and read its signature correctly.
2. Explain why the **receiver is the handle's first parameter**, even though the receiver is absent from the Java method's declared parameter list.
3. Demonstrate that a handle pointing to an instance method still performs **virtual dispatch**: when a subclass overrides it, the executed implementation depends on the actual receiver instance.
4. Distinguish the **receiver type in `MethodType`**, the **static type at the call site**, and the **actual runtime class of the object**.
5. Understand `invokeExact()`, `invoke()`, `bindTo()`, and common pitfalls without confusing signature checking with dispatch.

## 1. How Does findVirtual() Look Up an Instance Method?

`MethodHandles.Lookup.findVirtual(Class<?> refc, String name, MethodType type)` locates an **instance method invocable under virtual invocation rules** on the reference type `refc`.

Example:

```java
class Animal {
    public String speak(String message) {
        return "Animal: " + message;
    }
}
```

Create the handle (assuming `Animal` is accessible from `Lookup`):

```java
MethodHandle speak = MethodHandles.lookup().findVirtual(
        Animal.class,
        "speak",
        MethodType.methodType(String.class, String.class));
```

Meaning of the three arguments to `findVirtual`:

| Argument | Value | Meaning |
| --- | --- | --- |
| `refc` | `Animal.class` | Reference type used to look up the method and determine the receiver type in the handle |
| `name` | `"speak"` | Name of the method to find |
| `type` | `MethodType.methodType(String.class, String.class)` | **Return type `String`** and **one declared parameter of type `String`**; no receiver yet |

When lookup succeeds, `speak.type()` is:

```text
(Animal,String)String
```

You can read it as:

```text
     (Animal, String) -> String
        |       |          |
    receiver  message   return
```

**Why does `Animal` appear?** Because the handle acts like a function taking both the target object and the declared arguments:

```java
// Ordinary Java syntax:
String value = animal.speak("hello");

// Equivalent handle invocation:
String valueViaHandle = (String) speak.invokeExact(animal, "hello");
```

In a direct Java call, the receiver is the expression before the dot. In an unbound `MethodHandle`, that object becomes **parameter index 0** in the handle's `MethodType`. This is a core contract of `findVirtual()`.

**Do not add `Animal.class` to the `MethodType` passed to `findVirtual()`.** The receiver parameter is added to the **returned handle's type**, not counted as a declared parameter of `Animal.speak(String)`.

The following example looks up the wrong signature because the receiver was mistakenly added to the declared parameter list:

```java
// Wrong: looks for speak(Animal, String), which is not declared.
lookup.findVirtual(
        Animal.class,
        "speak",
        MethodType.methodType(String.class, Animal.class, String.class));
```

In this example, the call throws `NoSuchMethodException` because `speak(Animal, String)` does not exist.

## 2. A Handle Created on a Superclass Still Calls Subclass Overrides

Suppose we extend the example:

```java
class Dog extends Animal {
    @Override
    public String speak(String message) {
        return "Dog: " + message;
    }
}

class Cat extends Animal {
    @Override
    public String speak(String message) {
        return "Cat: " + message;
    }
}
```

Even though the handle was created with `findVirtual(Animal.class, "speak", ...)`, the actual runtime type of the receiver still determines which overridden method executes:

```java
Animal first  = new Dog();
Animal second = new Cat();

String a = (String) speak.invokeExact(first, "hello");
String b = (String) speak.invokeExact(second, "hello");

// a = "Dog: hello"
// b = "Cat: hello"
```

Why?

- **Lookup** resolves the method by name, signature, and access privileges based on `Animal.class`.
- **Handle type** keeps the receiver as `Animal`: `(Animal,String)String`.
- **Invocation** applies virtual invocation semantics. If the actual receiver is `Dog`, `Dog`'s override is chosen; if `Cat`, `Cat`'s override is chosen.
- If a subclass **does not override**, the inherited implementation from `Animal` is used.

Key conclusion: **the handle signature is fixed, while the overridden target is selected dynamically based on the actual receiver**. `MethodType` and virtual dispatch solve two different concerns.

```mermaid
flowchart TD
    A["findVirtual(Animal.class, speak, (String)String)"] --> B["Handle: (Animal,String)String"]
    B --> C{"Actual receiver at invoke"}
    C -->|new Animal| D["Animal.speak(String)"]
    C -->|new Dog| E["Dog.speak(String) override"]
    C -->|new Cat| F["Cat.speak(String) override"]
    C -->|non-overriding subclass| G["Inherited Animal.speak(String)"]
```

Virtual dispatch here follows standard Java overriding rules. A `final` method cannot be overridden by subclasses, so all valid receivers use that non-overridden implementation. Dispatch mechanics do not magically turn `private` or `static` methods into overridden methods.

## 3. Complete Example: Verifying Receiver and Virtual Dispatch

Create a single file `src/demo/FindVirtualDemo.java`:

```java
package demo;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class FindVirtualDemo {

    public static class Animal {
        public String speak(String message) {
            return "Animal: " + message;
        }
    }

    public static class Dog extends Animal {
        @Override
        public String speak(String message) {
            return "Dog: " + message;
        }
    }

    public static class Cat extends Animal {
        @Override
        public String speak(String message) {
            return "Cat: " + message;
        }
    }

    public static class Lizard extends Animal {
        // Does not override speak(String).
    }

    public interface Greeting {
        String greet(String name);
    }

    public static class FriendlyGreeting implements Greeting {
        @Override
        public String greet(String name) {
            return "Hello " + name;
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle speak = MethodHandles.publicLookup().findVirtual(
                Animal.class,
                "speak",
                MethodType.methodType(String.class, String.class));

        System.out.println("lookup.type=" + speak.type());

        Animal animal = new Animal();
        Animal dogAsAnimal = new Dog();
        Animal catAsAnimal = new Cat();
        Animal lizardAsAnimal = new Lizard();

        System.out.println("animal=" +
                (String) speak.invokeExact(animal, "Mai"));
        System.out.println("dog=" +
                (String) speak.invokeExact(dogAsAnimal, "Mai"));
        System.out.println("cat=" +
                (String) speak.invokeExact(catAsAnimal, "Mai"));
        System.out.println("lizard=" +
                (String) speak.invokeExact(lizardAsAnimal, "Mai"));

        // Static type Dog does not match receiver Animal for invokeExact.
        Dog dog = new Dog();
        try {
            String unused = (String) speak.invokeExact(dog, "Mai");
            System.out.println("unexpected=" + unused);
        } catch (WrongMethodTypeException expected) {
            System.out.println("exact.dogTyped=WrongMethodTypeException");
        }

        // invoke(...) can adapt parameter type Dog -> Animal.
        String adapted = (String) speak.invoke(dog, "Mai");
        System.out.println("invoke.adapted=" + adapted);

        // bindTo binds the receiver, so the new handle no longer needs Animal.
        MethodHandle bound = speak.bindTo(dog);
        System.out.println("bound.type=" + bound.type());
        System.out.println("bound=" + (String) bound.invokeExact("Mai"));

        // findVirtual also works for interface instance methods.
        MethodHandle greet = MethodHandles.publicLookup().findVirtual(
                Greeting.class,
                "greet",
                MethodType.methodType(String.class, String.class));

        Greeting greeting = new FriendlyGreeting();
        System.out.println("interface.type=" + greet.type());
        System.out.println("interface=" +
                (String) greet.invokeExact(greeting, "Mai"));
    }
}
```

From the directory containing `src`, using JDK 18 or later:

```sh
javac -encoding UTF-8 -d out src/demo/FindVirtualDemo.java
java -cp out demo.FindVirtualDemo
```

Expected output:

```text
lookup.type=(Animal,String)String
animal=Animal: Mai
dog=Dog: Mai
cat=Cat: Mai
lizard=Animal: Mai
exact.dogTyped=WrongMethodTypeException
invoke.adapted=Dog: Mai
bound.type=(String)String
bound=Dog: Mai
interface.type=(Greeting,String)String
interface=Hello Mai
```

Reading the output:

1. All first four calls use the **exact same** `MethodHandle`, with type `(Animal,String)String`. Only the actual receiver changes. `Dog` and `Cat` override, so their respective methods are chosen; `Lizard` does not override, so it uses `Animal`'s method.
2. `exact.dogTyped` illustrates a **call-site signature error**, not a dispatch error. The static type of the expression `dog` is `Dog`, which differs from the first parameter `Animal` required by `invokeExact`.
3. `invoke.adapted` shows that `invoke()` can adapt the reference argument `Dog` to `Animal`. After adaptation, dispatch still calls `Dog.speak()`.
4. `bound.type` shows that `bindTo(dog)` bound the receiver into the handle and removed the receiver parameter from the new handle's parameter list. It **does not disable virtual dispatch**: because the bound object is a `Dog`, the executed method is still `Dog.speak()`.
5. `interface.type` shows that `findVirtual` also supports interface instance methods; the handle takes `Greeting` as receiver, while the `FriendlyGreeting` implementation executes at runtime.

## 4. Distinguishing Three Kinds of Types: refc, Static Type, and Runtime Type

In the snippet:

```java
MethodHandle speak = MethodHandles.publicLookup().findVirtual(
        Animal.class, "speak",
        MethodType.methodType(String.class, String.class));

Animal receiver = new Dog();
String result = (String) speak.invokeExact(receiver, "Mai");
```

we must distinguish:

| Layer | Value in Example | What It Determines |
| --- | --- | --- |
| `refc` at lookup | `Animal.class` | Type used to resolve name, signature, access rights, and the handle's receiver type |
| Handle `MethodType` | `(Animal,String)String` | Argument/result contract of the handle |
| Static type of receiver expression at call site | `Animal` | Together with expected return type, forms the signature that `invokeExact` must match |
| Runtime type of receiver | `Dog` | Which overridden implementation is invoked via virtual dispatch |

If you change only the variable declaration:

```java
Dog receiver = new Dog();
String result = (String) speak.invokeExact(receiver, "Mai");
```

now the call site requests signature `(Dog,String)String`. The handle still has type `(Animal,String)String`, so `invokeExact()` throws `WrongMethodTypeException`. This is not because `Dog` isn't an `Animal`; on the contrary, `Dog` is a valid subtype for the Java method's receiver. The issue is that **`invokeExact` requires the call-site signature to match the handle signature completely**, including the receiver type.

The simple fix is declaring the variable as `Animal`, or casting the receiver right at the call site:

```java
Dog dog = new Dog();

String value = (String) speak.invokeExact((Animal) dog, "Mai");
// "Dog: Mai" — casting changes the expression's static type at the call site,
// without turning the Dog instance into an Animal at runtime.
```

Alternatively, if you need to accept different signatures with valid conversions, you can use `invoke()` or create an adapted handle via `asType()`. Do not view type-adaptation APIs as a way to alter overriding rules.

### Return Type Is Also Part of invokeExact

```java
Animal animal = new Dog();

// Correct: handle returns String and call site expects String.
String ok = (String) speak.invokeExact(animal, "Mai");

// Wrong: call site expects Object, differing from the handle's String return type.
Object wrong = speak.invokeExact(animal, "Mai");
```

The `wrong` call compiles because `invokeExact` is *signature-polymorphic*, yet at runtime it requests `(Animal,String)Object`, which mismatches `(Animal,String)String`, throwing `WrongMethodTypeException`.

## 5. How Does findVirtual Differ from findStatic(), bindTo(), and findSpecial()?

| Mechanism | Target / Object | Receiver in Handle | Implementation Selection Behavior |
| --- | --- | --- | --- |
| `findVirtual(Animal.class, "speak", (String)String)` | Instance method, via virtual mechanism | Yes: `Animal` first | Applies overrides based on runtime receiver |
| `findStatic(Utility.class, "format", (String)String)` | `static` method | No receiver | Calls resolved static method, no virtual dispatch |
| `speak.bindTo(dog)` | A handle with receiver bound to a specific object | Receiver is bound, no longer a call-site argument | Retains the original handle's semantics; here chooses `Dog`'s override |
| `findSpecial(...)` | Call with `invokespecial` semantics when caller has appropriate access | Has receiver per special invocation contract | Can invoke a specific implementation such as `super`, subject to access conditions and lookup context |

`findSpecial()` is a separate API for special invocation semantics and carries strict access rules; do not replace `findVirtual()` with `findSpecial()` merely to try to "lock in" an implementation without understanding caller and superclass contracts.

Similarly, `bindTo()` is not like `findStatic()`. After binding a `Dog` to the `speak` handle, the new handle has signature `(String)String`, yet still invokes an **instance method** on the bound `Dog` object. The absence of the receiver from the argument list simply reflects the *binding* step.

### When findVirtual Is Called on a Subclass

You can also create:

```java
MethodHandle dogHandle = MethodHandles.publicLookup().findVirtual(
        Dog.class,
        "speak",
        MethodType.methodType(String.class, String.class));
```

`dogHandle.type()` is `(Dog,String)String`: the receiver is now declared as `Dog` because `refc` is `Dog.class`. If a subclass of `Dog` further overrides `speak()`, this handle still honors virtual dispatch for that subtype receiver. The handle's receiver type constrains what objects are accepted at the call site, rather than forcing runtime execution to call only the implementation declared on `Dog`.

## 6. Lookup, Access Checks, and Exceptions

Two categories of failures must be distinguished: **failing to create a handle** and **failing to invoke a valid handle**.

### During findVirtual()

```java
MethodHandles.Lookup lookup = MethodHandles.publicLookup();

// If no matching method exists:
lookup.findVirtual(
        Animal.class, "doesNotExist",
        MethodType.methodType(String.class, String.class));
// -> NoSuchMethodException
```

`findVirtual()` can throw `NoSuchMethodException` when no matching method is found, or `IllegalAccessException` when the lookup lacks permission to access the selected method. The mere presence of a `private` method with the right name does not mean `publicLookup()` is allowed to create a handle for it.

`Lookup` carries access privileges tied to its creation context. `publicLookup()` suits publicly accessible APIs; `MethodHandles.lookup()` carries the caller class's privileges under the API contract; `privateLookupIn()` can grant deep lookup access when access conditions and named-module `opens` declarations are satisfied. Do not assume internal JDK packages are open for deep reflection.

### During invokeExact() or invoke()

Once a handle is created successfully:

- `invokeExact()` checks the call-site signature against the handle's `MethodType`; on mismatch, it throws `WrongMethodTypeException`.
- `invoke()` applies type conversions per `asType()` when possible; not all types are guaranteed to convert.
- A `null` receiver for an instance method can result in `NullPointerException` when the invocation runs.
- If the target method throws an exception, invoking via `MethodHandle` propagates that exception to the caller without wrapping it in `InvocationTargetException` as `Method.invoke()` does.
- `invokeExact()` and `invoke()` are declared `throws Throwable`, so calling code must adopt an appropriate handling or declaration strategy.

| Signal | Common Origin | How to Inspect |
| --- | --- | --- |
| `NoSuchMethodException` | `findVirtual` cannot resolve name/signature | Verify `refc`, name, return type, and parameter types **excluding receiver** |
| `IllegalAccessException` | `Lookup` lacks permission to create handle | Check modifiers, package, module, `exports`/`opens`, and lookup class |
| `WrongMethodTypeException` | `invokeExact` receives mismatched call-site signature | Print `handle.type()`, check static types of receiver, parameters, and **return type** |
| `ClassCastException` | Invalid reference conversion in an adaptation path, depending on invocation mechanism | Check actual object type and adapters |
| `NullPointerException` | Instance invocation on a `null` receiver (or thrown by target code) | Inspect receiver and stack trace |
| Exception from `speak()` body | Selected override raised an error | Handle per target method contract, preserving the cause chain |

**Notably:** `WrongMethodTypeException` is not evidence that virtual dispatch picked the wrong subclass. It arises because the **call-site type contract mismatches the handle**, which can occur before the target method begins executing.

## 7. Applying This When Building Dynamic Dispatchers

Suppose an event processor has multiple implementations extending `EventHandler`:

```java
public class EventHandler {
    public void handle(String event) {
        System.out.println("default: " + event);
    }
}

public class AuditHandler extends EventHandler {
    @Override
    public void handle(String event) {
        System.out.println("audit: " + event);
    }
}
```

The system can create **a single handle** based on the base class:

```java
MethodHandle dispatch = MethodHandles.publicLookup().findVirtual(
        EventHandler.class,
        "handle",
        MethodType.methodType(void.class, String.class));

EventHandler handler = new AuditHandler();
dispatch.invokeExact(handler, "LOGIN");
```

Because `dispatch.type()` is `(EventHandler,String)void`, the static types of `handler` and the argument match the handle. At runtime, `AuditHandler.handle()` is invoked via virtual dispatch. You can swap to another implementation without recreating the handle merely because the object's class changed.

Note that this is a standalone illustration, with `EventHandler` and `AuditHandler` placed in their respective public class Java files in a real project. This example focuses on handle polymorphism, without assuming an instance method handle is always faster than a direct Java call.

### When Should You Use findVirtual()?

- When the method to invoke is an **instance method**, possibly part of a superclass or interface API.
- When the system learns the name/signature at runtime and needs to store a handle for repeated invocation.
- When you want to preserve **standard Java polymorphism** across overriding implementations.
- When you can determine and control the `MethodType`, especially with `invokeExact()`.

If types and methods are statically known in code, a direct Java call is usually simpler. If metadata such as annotations or method listings are needed, `java.lang.reflect.Method` may fit better. Both reflection and MethodHandle APIs enforce access control; choosing one API does not bypass module boundaries.

## 8. Self-Check

**Question 1.** `Animal.speak(String)` returns `String`. Why does `findVirtual(Animal.class, "speak", MethodType.methodType(String.class, String.class))` produce a handle of type `(Animal,String)String`?

> Because the `MethodType` passed to lookup describes the method's **declared** return type and parameters, whereas `findVirtual` prepends the receiver `Animal` as the first parameter of the resulting handle.

**Question 2.** A handle is looked up on `Animal.class`, but the actual receiver is `new Dog()` which overrides `speak()`. Which implementation is called?

> `Dog.speak()`, because `findVirtual` creates a handle with virtual dispatch semantics based on the actual receiver type.

**Question 3.** `Dog dog = new Dog();`, and the handle has type `(Animal,String)String`. Why is `(String) handle.invokeExact(dog, "Hi")` wrong even though `Dog extends Animal`?

> `invokeExact()` requires an exact call-site type. The expression `dog` has static type `Dog`, so the call site requests `(Dog,String)String`, differing from the handle. You can cast `(Animal) dog` at the call site or use `invoke()` when conversion is permitted.

**Question 4.** After calling `speak.bindTo(new Dog())`, what is the new handle's signature and does it still call the overridden method?

> The new signature is `(String)String` because the receiver is bound. The original handle's virtual dispatch semantics still apply, so `Dog.speak()` is called.

**Question 5.** `WrongMethodTypeException` occurs when `invokeExact()` has result type `Object` while the handle returns `String`. Should you inspect `Dog`'s override code first?

> First inspect the call-site types and `handle.type()`, because this is a signature mismatch, not an outcome of virtual dispatch.

**Question 6.** Why can `publicLookup().findVirtual(...)` throw `IllegalAccessException` even when the method exists?

> Finding a matching name/signature is not enough. `Lookup` must have valid access rights to the member under Java access control and module boundaries.

## References

- [Java SE API — `MethodHandles.Lookup.findVirtual()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#findVirtual(java.lang.Class,java.lang.String,java.lang.invoke.MethodType)): contract for instance method lookup, receiver types, and access checks.
- [Java SE API — `MethodHandle`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact()`, `invoke()`, `bindTo()`, `asType()`.
- [Java SE API — `MethodType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): representing parameters and return types of method handles.
- [Java SE API — `WrongMethodTypeException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): invocation signature mismatch error.
- [Java Language Specification, §15.12.4.4 — Locate Method to Invoke](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.4): rules for selecting an implementation on instance method invocation.

**Takeaway:** `findVirtual()` prepends the **receiver to the front of the handle's `MethodType`**; `invokeExact()` requires an **exact call-site signature match**; and **virtual dispatch** continues to select the implementation according to the **actual runtime class of the receiver**.

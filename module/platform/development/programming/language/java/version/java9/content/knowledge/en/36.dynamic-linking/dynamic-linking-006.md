# Connecting the Object Model with `MethodHandle`

A `MethodHandle` is a strongly typed reference to an invocable operation. In the Java object model, that operation can be an instance method, a static method, an interface method, a constructor, or a field getter/setter. `MethodHandles.Lookup` locates members and verifies access rights; `MethodType` describes the signature; `MethodHandle` holds the linked operation so it can be invoked later.

This connection allows frameworks and applications to construct dynamic invocations based on classes, objects, and data types while retaining runtime type checking. Once a handle is obtained, code can pass, store, combine, adapt, or bind a receiver to the handle instead of looking up the member by name on every call.

## 1. From the Object Model to a Typed Invocation

The Java object model has these core elements:

- **Class:** declares fields, methods, constructors, and inheritance relationships.
- **Object:** an instance with its own state; invoking an instance method usually requires that object as the receiver.
- **Static member:** belongs to the class, requiring no receiver instance.
- **Inheritance and overriding:** subclasses can override the implementation of a virtual method.
- **Interface:** describes a method contract implemented by classes.
- **Encapsulation:** fields and methods can be `private`, `protected`, package-private, or `public`.

`MethodHandle` connects directly to those elements. A handle with a defined signature, such as `(Person, String)String`, can represent calling `Person.greet(String)` on a specific `Person` object or one of its subclasses.

```text
Class + member + access rights
              |
              v
     MethodHandles.Lookup
              | findVirtual / findStatic / findConstructor / findGetter ...
              v
         MethodHandle
              | typed invocation / bindTo / asType / composition
              v
       Java object behavior
```

The key point is that a handle is not merely a method name string. It is a resolved executable reference with specific parameter types, return type, and access rights.

## 2. Three Concepts to Understand

### `MethodHandles.Lookup` — permission to find members

`Lookup` represents the access privileges of the code performing member lookup. Create a lookup in the calling class via:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
```

A lookup can find `public` members and other members that the calling class has permission to access. For `private` members, a lookup with appropriate private access is needed, typically created inside the owning class or via `privateLookupIn` when module access permits.

`Lookup` cannot be used as a way to bypass encapsulation. Member lookup privileges are subject to access modifiers and the Java Platform Module System; `exports` and `opens` still carry their distinct meanings.

### `MethodType` — signature of the operation

`MethodType` describes the return type and list of parameter types:

```java
MethodType greetType =
    MethodType.methodType(String.class, String.class);
```

The snippet above describes a method taking a `String` and returning a `String`. For an instance method, the receiver is not included in the `MethodType` passed to `findVirtual`; the receiver becomes the first parameter of the resulting handle.

### `MethodHandle` — the resolved operation

`MethodHandle` is an immutable reference to an invocable operation. You can inspect its actual signature via `handle.type()`, and then invoke the handle repeatedly with suitable objects.

```java
System.out.println(handle.type());
```

Looking up a handle can fail immediately if the name, type, or access rights are invalid. Invoking a handle can fail if the call site type or runtime object is incompatible.

## 3. Mapping Object Members to MethodHandle

Common `Lookup` factories:

| Java Member | How to look up | Resulting handle type |
| --- | --- | --- |
| Virtual instance method | `findVirtual(C.class, name, type)` | `(C, args...)Return` — receiver is the first parameter. |
| Interface method | `findVirtual(I.class, name, type)` | `(I, args...)Return` — invocation still dispatches on the actual object. |
| Static method | `findStatic(C.class, name, type)` | `(args...)Return` — no receiver. |
| Constructor | `findConstructor(C.class, type)` | `(args...)C` — the `MethodType` used to look up the constructor has return type `void`. |
| Instance field getter | `findGetter(C.class, name, fieldType)` | `(C)FieldType`. |
| Instance field setter | `findSetter(C.class, name, fieldType)` | `(C, FieldType)void`. |
| Static field getter | `findStaticGetter(C.class, name, fieldType)` | `()FieldType`. |
| Static field setter | `findStaticSetter(C.class, name, fieldType)` | `(FieldType)void`. |

For `final` fields, a setter handle cannot be created as a normal write operation. For `private` members, the lookup must hold appropriate access rights.

## 4. Instance Methods and Receivers

Example of a class with an instance method:

```java
class Person {
    public String greet(String prefix) {
        return prefix + "person";
    }
}
```

Look up the handle:

```java
MethodHandle greet = lookup.findVirtual(
    Person.class,
    "greet",
    MethodType.methodType(String.class, String.class));
```

The `MethodType` passed in contains only the declared parameter of `greet`: `(String)String`. However, the resulting handle type has the form `(Person, String)String`, because the `Person` receiver is prepended.

```java
Person person = new Person();
String result = (String) greet.invokeExact(person, "Hello ");
```

The receiver is the object on which the method call operates. An unbound handle can be used with many compatible instances.

## 5. Inheritance and Dynamic Dispatch

`findVirtual` binds to the virtual method resolved on the reference type, yet when invoking the handle, the JVM still applies dynamic dispatch according to the actual runtime class of the receiver. Therefore, a handle looked up on a superclass can invoke a subclass's overridden implementation.

```java
class Employee extends Person {
    @Override
    public String greet(String prefix) {
        return prefix + "employee";
    }
}

Person employee = new Employee();
String result = (String) greet.invokeExact(employee, "Hello ");
```

The `greet` handle still has receiver type `Person`, so a variable declared with type `Person` can be passed directly. The actual object is an `Employee`, so `Employee`'s overridden implementation is invoked.

This is the bridge between `MethodHandle` and Java's polymorphism model: the handle captures the lookup and call signature, while virtual dispatch still relies on the receiver object.

## 6. Interface Methods and Concrete Implementations

Methods can be looked up on an interface:

```java
MethodHandle label = lookup.findVirtual(
    Named.class,
    "label",
    MethodType.methodType(String.class));

Named value = new Employee("Binh", 25);
String text = (String) label.invokeExact(value);
```

The handle type is `(Named)String`. When the receiver is a concrete implementation, the call dispatches to that class's corresponding method.

There is no need to create a separate handle for each implementation if they all conform to the same interface signature. This is useful when building handlers based on interfaces or plugins.

## 7. Static Methods and Constructors

### Static method

A static method has no receiver. The handle signature corresponds directly to the method's parameters:

```java
MethodHandle category = lookup.findStatic(
    Person.class,
    "category",
    MethodType.methodType(String.class, int.class));

String result = (String) category.invokeExact(20);
```

The handle type is `(int)String`.

### Constructor

Constructors are looked up with `findConstructor`. The `MethodType` passed to look up a constructor must have a `void` return type, while the resulting handle returns the newly constructed object:

```java
MethodHandle constructor = lookup.findConstructor(
    Person.class,
    MethodType.methodType(void.class, String.class, int.class));

Person person = (Person) constructor.invokeExact("An", 20);
```

The resulting handle type is `(String, int)Person`. This allows frameworks to instantiate objects from class metadata and constructor signatures without writing a separate constructor call branch for each class.

## 8. Field Getters and Setters Connect to Object State

A `MethodHandle` can also represent reading or writing a field. For an instance field, the receiver is the first parameter.

```java
MethodHandle getter = privateLookup.findGetter(
    Person.class, "age", int.class);
MethodHandle setter = privateLookup.findSetter(
    Person.class, "age", int.class);

setter.invokeExact(person, 21);
int age = (int) getter.invokeExact(person);
```

The getter has type `(Person)int`; the setter has type `(Person, int)void`. This directly connects to object state while maintaining clear data types.

For static fields, use `findStaticGetter` and `findStaticSetter`; the handle takes no receiver. Do not use a setter for `final` fields or fields to which the lookup lacks write access.

## 9. Binding a Receiver with `bindTo`

When an instance handle is used repeatedly on the same object, you can bind the receiver:

```java
MethodHandle personGreet = greet.bindTo(person);
String result = (String) personGreet.invokeExact("Welcome ");
```

Before binding, the handle type is `(Person, String)String`. After binding, the first receiver parameter is fixed and the remaining type is `(String)String`.

`bindTo` only binds the first parameter when that parameter is a compatible reference type. For cases where values need to be inserted at other positions, `MethodHandles.insertArguments` can be used.

Binding ties the handle to a specific object. If you need to process multiple instances, keep the unbound handle and pass the receiver on each call.

## 10. `invokeExact`, `invoke`, and `asType`

Handle invocation methods have different typing rules.

### `invokeExact`

`invokeExact` requires the static type at the call site to match the handle's type exactly, including parameter types, order, and return type. The method is signature-polymorphic, so the Java expression types at the call site matter greatly.

```java
String result = (String) greet.invokeExact(person, "Hello ");
```

Casting the result to `String` gives the call site the exact expected return type. Leaving a return type or argument type different from the handle's descriptor can cause the runtime to throw `WrongMethodTypeException`.

### `invoke`

`invoke` permits type conversions supported by the `MethodHandle` mechanism, similar to adapting a handle. Permitted conversions can include boxing/unboxing, primitive widening, and appropriate reference casts. It does not mean every data type is automatically convertible.

### `asType`

`asType` creates a new handle with a target type by adapting the original handle's type:

```java
MethodHandle genericGreet = greet.asType(
    MethodType.methodType(Object.class, Object.class, Object.class));

Object result = (Object) genericGreet.invokeExact(
    (Object) person, (Object) "Dynamic ");
```

The new handle accepts `Object`, adapts the receiver and argument to the required types, and calls the original handle. `asType` does not modify the original handle.

When the target type cannot be adapted from the original type, `asType` or calling the adapted handle can throw `WrongMethodTypeException`; a reference cast on an incompatible runtime object can throw `ClassCastException`.

## 11. Combining MethodHandles

A `MethodHandle` does not only have to be invoked in isolation. The `MethodHandles` class provides combinators to build operation pipelines:

- `filterArguments` inserts a conversion or check step before calling the main handle.
- `filterReturnValue` transforms the result after invocation.
- `collectArguments` combines inputs from another handle.
- `foldArguments` uses the result of one handle to prepare the subsequent call.
- `guardWithTest` selects one of two handles based on a test result.
- `insertArguments` fixes one or more arguments at specified positions.

Conceptually: one handle takes a `String`, another handle validates the string, and a main handle processes the data. They can be combined to create a new operation without writing a dedicated adapter class for every combination.

Combinators also have explicit type signatures. When combining handles, check input and output `MethodType`s to ensure handle compatibility.

## 12. `findSpecial` and Special Invocations

`findVirtual` uses dynamic dispatch. In certain cases needing special invocation semantics such as `super` calls or a specific default method, `Lookup.findSpecial(...)` creates a handle with semantics akin to the `invokespecial` bytecode instruction.

`findSpecial` requires specifying `specialCaller` and is subject to strict access checks. It is not a general replacement for `findVirtual`; use it only when special invocation semantics are required and the caller lookup has valid privileges.

## 13. From MethodHandle to Dynamic Linking

`MethodHandle` is a resolved, typed invocation target. When an application needs to vary the invocation target at runtime, a handle can be installed as the target of a `CallSite`.

- `ConstantCallSite` holds a fixed target after creation.
- `MutableCallSite` allows updating the target; publishing changes to other threads must follow the API's synchronization mechanism.
- `VolatileCallSite` provides volatile semantics for the target.

`invokedynamic` uses a bootstrap method to produce a `CallSite`; the call site supplies the target `MethodHandle` for the dynamic invocation instruction. This is a higher linking layer: `MethodHandle` represents the operation, while `CallSite` manages the target used at a dynamic call point.

There is no need to use `CallSite` if you only need to look up a method handle once and call it repeatedly. Use it when a call site's target needs to be chosen or changed based on runtime state.

## 14. Access Rights and Java Modules

`Lookup` enforces member access control. `MethodHandle` does not automatically bypass `private`, package boundaries, or module encapsulation.

- `public` members require normal public access conditions, including readability and package exports across named modules.
- `private` members require a lookup with appropriate private access.
- `privateLookupIn(targetClass, callerLookup)` can obtain a private lookup when the caller has sufficient privileges and module conditions are met.
- Across named modules, the target package must be opened to the caller module; `exports` does not substitute for `opens` for private access.

If `findVirtual`, `findStatic`, `findGetter`, or `findSetter` lacks proper access rights, handle lookup can throw `IllegalAccessException`. If the member name or type does not exist, `NoSuchMethodException` or `NoSuchFieldException` may be thrown.

## 15. Complete Example: Connecting Classes, Objects, and MethodHandle

The following program demonstrates constructors, instance methods, override dispatch, interface methods, static methods, private field getters/setters, receiver binding, and generic handle types. Save the entire content to `Main.java`.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class Main {
    interface Named {
        String label();
    }

    static class Person implements Named {
        private final String name;
        private int age;

        Person(String name, int age) {
            this.name = name;
            this.age = age;
        }

        public String greet(String prefix) {
            return prefix + name;
        }

        @Override
        public String label() {
            return "Person:" + name;
        }

        public static String category(int age) {
            return age >= 18 ? "adult" : "minor";
        }
    }

    static final class Employee extends Person {
        Employee(String name, int age) {
            super(name, age);
        }

        @Override
        public String greet(String prefix) {
            return prefix + "Employee " + super.greet("");
        }

        @Override
        public String label() {
            return "Employee";
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle constructor = lookup.findConstructor(
            Person.class,
            MethodType.methodType(void.class, String.class, int.class));
        Person person = (Person) constructor.invokeExact("An", 20);
        System.out.println("constructor handle: " + person.greet("Hello "));

        MethodHandle greet = lookup.findVirtual(
            Person.class,
            "greet",
            MethodType.methodType(String.class, String.class));
        System.out.println("virtual method handle: "
            + (String) greet.invokeExact(person, "Hi "));

        Person employee = new Employee("Binh", 25);
        System.out.println("overridden virtual dispatch: "
            + (String) greet.invokeExact(employee, "Hi "));

        MethodHandle label = lookup.findVirtual(
            Named.class,
            "label",
            MethodType.methodType(String.class));
        Named named = employee;
        System.out.println("interface method handle: "
            + (String) label.invokeExact(named));

        MethodHandle category = lookup.findStatic(
            Person.class,
            "category",
            MethodType.methodType(String.class, int.class));
        System.out.println("static method handle: "
            + (String) category.invokeExact(17));

        MethodHandles.Lookup privateLookup =
            MethodHandles.privateLookupIn(Person.class, lookup);
        MethodHandle getAge = privateLookup.findGetter(
            Person.class, "age", int.class);
        MethodHandle setAge = privateLookup.findSetter(
            Person.class, "age", int.class);
        setAge.invokeExact(person, 21);
        System.out.println("private field handle: "
            + (int) getAge.invokeExact(person));

        MethodHandle boundGreet = greet.bindTo(person);
        System.out.println("bound receiver: "
            + (String) boundGreet.invokeExact("Welcome "));

        MethodHandle genericGreet = greet.asType(
            MethodType.methodType(Object.class, Object.class, Object.class));
        Object genericResult = (Object) genericGreet.invokeExact(
            (Object) person, (Object) "Dynamic ");
        System.out.println("adapted handle: " + genericResult);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout:

```text
constructor handle: Hello An
virtual method handle: Hi An
overridden virtual dispatch: Hi Employee Binh
interface method handle: Employee
static method handle: minor
private field handle: 21
bound receiver: Welcome An
adapted handle: Dynamic An
```

This example demonstrates that a handle looked up on `Person` still dispatches to `Employee`; the interface handle also invokes the actual object's implementation. The constructor creates an instance, the getter/setter connect to private state, and `bindTo` and `asType` change how the handle is invoked.

## 16. Common Mistakes

1. **Forgetting the receiver of an instance method.** A handle type from `findVirtual` has the receiver as its first parameter; the `MethodType` passed to the factory does not contain that receiver.
2. **Adding a receiver for a static method.** `findStatic` has no receiver; passing an extra argument breaks the signature.
3. **Using the wrong return type when looking up a constructor.** `findConstructor` takes a `MethodType` with return type `void`, while the resulting handle returns an instance of the class.
4. **Confusing `findVirtual` with `findSpecial`.** Virtual methods use dynamic dispatch; special invocation has specific semantics such as `super`.
5. **Assuming a handle looked up on a superclass bypasses overrides.** Virtual handles still dispatch according to the actual class of the receiver.
6. **Calling `invokeExact` with mismatched static types.** Argument types and return type at the call site must match the handle's descriptor exactly.
7. **Assuming `invoke` accepts every type.** Only conversions supported by the `MethodHandle` mechanism are performed.
8. **Binding the wrong receiver.** `bindTo` fixes the first reference parameter; inspect `handle.type()` before and after binding.
9. **Accessing private members with an insufficiently privileged lookup.** Use a lookup with valid privileges and respect module openness.
10. **Looking up the handle repeatedly on every call.** When the member and type are already known, retain the handle for reuse instead of looking it up continuously.
11. **Assuming MethodHandle is always faster than reflection.** Performance depends on the JVM, call site, optimization eligibility, and usage pattern; benchmark on real workloads.
12. **Ignoring the handle type after composition.** Combinators and `asType` produce new signatures; inspect `type()` to catch mismatches.

## 17. Key Takeaways

1. `Lookup` locates members and verifies privileges; `MethodType` describes signatures; `MethodHandle` holds resolved operations.
2. `findVirtual` links instance/interface methods and prepends the receiver as the handle's first parameter.
3. Virtual dispatch still follows the object's actual class, so subclass overrides are invoked.
4. `findStatic` has no receiver; `findConstructor` takes a `void`-returning `MethodType` while its handle returns the new object.
5. `findGetter` and `findSetter` connect handles to object field state.
6. `bindTo` fixes the receiver; `asType` creates a new handle with an adapted type.
7. `invokeExact` requires exact call site types; `invoke` permits supported conversions.
8. `MethodHandle` instances can be combined using combinators; `CallSite` manages targets for dynamic linking when the invocation target must change at runtime.
9. `MethodHandle` access checks still follow Java access modifiers and the Java module system.

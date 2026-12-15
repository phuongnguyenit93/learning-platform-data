# findGetter(), findSetter(), findStaticGetter(), and findStaticSetter(): Reading and Writing Fields via Handles

## 1. Lesson Objectives

In Java, `java.lang.invoke.MethodHandle` is a strictly typed reference to an operation executable by the JVM. Beyond method invocations, a `MethodHandle` can also represent **reading or writing a field**. Instead of looking up a `Field` and calling Core Reflection's `get()/set()`, you can create handles directly using four methods on `MethodHandles.Lookup`:

- `findGetter()`: reads an **instance** field.
- `findSetter()`: writes an **instance** field.
- `findStaticGetter()`: reads a **static** field.
- `findStaticSetter()`: writes a **static** field.

Each handle has a concrete signature as a `MethodType`: with or without a **receiver** parameter, with or without a **new value** parameter, and the operation's return type. This must be understood clearly before calling `invokeExact()` or `invoke()`.

This lesson belongs to the **MethodHandle** chapter of the `JAVA_VERSION_JAVA18` module. The module explores changes from Java 18 that remain useful on modern JDKs, including UTF-8 by default, Simple Web Server, Javadoc snippets, and API contracts around name resolution, reflection, and MethodHandle. JEP 416 in Java 18 changed how Core Reflection is implemented on top of method handles; however, the four lookup methods in this lesson are **stable public APIs still usable on modern JDKs**, not tricks exploiting old implementation details.

Following the goal of learning only knowledge still applicable today, this lesson does not use Java internals, `Unsafe`, tricks for mutating `final` fields, or deprecated ways to bypass module boundaries.

After this lesson, you will be able to:

1. Choose the right factory between instance/static and getter/setter.
2. Deduce a handle's `MethodType` from the field's declaring class and field type.
3. Call `invokeExact()` with matching parameter and return types.
4. Obtain handles from `lookup()` and distinguish privileges of `publicLookup()` and `privateLookupIn()`.
5. Predict errors for wrong name, wrong type, wrong static/instance kind, insufficient access, or `final` fields.
6. Explain class initialization when invoking static field handles.
7. Know when `VarHandle` is better suited than `MethodHandle` for `volatile`/atomic operations.
8. Write a verification program on a real JDK.

## 2. Four Factories on `MethodHandles.Lookup`

Public API signatures:

~~~java
MethodHandle findGetter(
        Class<?> refc, String name, Class<?> type)
        throws NoSuchFieldException, IllegalAccessException;

MethodHandle findSetter(
        Class<?> refc, String name, Class<?> type)
        throws NoSuchFieldException, IllegalAccessException;

MethodHandle findStaticGetter(
        Class<?> refc, String name, Class<?> type)
        throws NoSuchFieldException, IllegalAccessException;

MethodHandle findStaticSetter(
        Class<?> refc, String name, Class<?> type)
        throws NoSuchFieldException, IllegalAccessException;
~~~

Parameters across all four methods carry the same meaning:

| Parameter | Meaning |
| --- | --- |
| `refc` | `Class<?>` used to resolve the field, e.g. `Counter.class`. |
| `name` | Field name, e.g. `"value"`; case-sensitive. |
| `type` | **Field type**, e.g. `int.class`, `String.class`, or `int[].class`. |
| Return value | A `MethodHandle` whose `MethodType` is determined by the read/write operation. |

**The `type` parameter is not a `MethodType`.** You pass the field's type as a `Class<?>`. `MethodType` is the **resulting** signature of the handle, which can be queried via `handle.type()`.

### 2.1. Deducing handle signatures

Suppose we have two fields:

~~~java
final class Counter {
    int value;
    static String state;
}
~~~

Let `C` be the class containing the field and `T` be the field type:

| Factory | Field | `MethodHandle.type()` | Java Equivalent |
| --- | --- | --- | --- |
| `findGetter(C, "value", int.class)` | Instance | `(C)int` | `int x = c.value;` |
| `findSetter(C, "value", int.class)` | Instance | `(C, int)void` | `c.value = n;` |
| `findStaticGetter(C, "state", String.class)` | Static | `()String` | `String s = C.state;` |
| `findStaticSetter(C, "state", String.class)` | Static | `(String)void` | `C.state = s;` |

**Only handles for instance fields take a receiver** as their first parameter. Static fields belong to the class, so a static getter takes no parameters and a static setter takes only one new value.

Notations `(C)int` and `(C, int)void` in the table are conceptual: the JVM uses `Class` and `MethodType` objects, without receiver variable names or field names inside `MethodType`.

### 2.2. Verifying via `MethodType.methodType`

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle getter =
        lookup.findGetter(Counter.class, "value", int.class);

MethodHandle setter =
        lookup.findSetter(Counter.class, "value", int.class);

MethodHandle staticGetter =
        lookup.findStaticGetter(Counter.class, "state", String.class);

MethodHandle staticSetter =
        lookup.findStaticSetter(Counter.class, "state", String.class);

System.out.println(getter.type().equals(
        MethodType.methodType(int.class, Counter.class))); // true

System.out.println(setter.type().equals(
        MethodType.methodType(void.class, Counter.class, int.class))); // true

System.out.println(staticGetter.type().equals(
        MethodType.methodType(String.class))); // true

System.out.println(staticSetter.type().equals(
        MethodType.methodType(void.class, String.class))); // true
~~~

`MethodType.methodType(returnType, parameterTypes...)` puts the **return type first**, unlike the parameter order when calling a setter or getter. For an instance getter, the return type is `int.class` and the receiver parameter is `Counter.class`.

If `Counter` is not accessible to the current `lookup`, the lookup method will fail. The snippet above assumes the code has sufficient access to resolve the fields.

## 3. `findGetter()`: Reading an Instance Field

Given the field:

~~~java
public class Reading {
    public int count = 10;
}
~~~

With a lookup having appropriate privileges:

~~~java
MethodHandle getCount = MethodHandles.lookup()
        .findGetter(Reading.class, "count", int.class);
~~~

Create an instance and invoke:

~~~java
Reading reading = new Reading();
int current = (int) getCount.invokeExact(reading);
System.out.println(current); // 10
~~~

The handle takes **one argument** of type `Reading` and returns primitive `int`. Do not call `getCount.invokeExact()` without the receiver, and do not pass `Reading.class` instead of a receiver.

### 3.1. The receiver is not a class object

~~~java
int x = (int) getCount.invokeExact(reading);
~~~

`reading` is an instance created from `Reading`, not a `Class<Reading>` object. For an instance field method handle, the JVM operates on the instance passed to it.

If the receiver is `null`, invoking the instance field reader fails when accessing the field, typically with `NullPointerException`, just like reading `reading.count` when `reading == null`.

### 3.2. Getter types can be reference or primitive

~~~java
class Person {
    public String name;
    public long id;
    public int[] scores;
}
~~~

Lookups:

~~~java
MethodHandle name = lookup.findGetter(
        Person.class, "name", String.class);
MethodHandle id = lookup.findGetter(
        Person.class, "id", long.class);
MethodHandle scores = lookup.findGetter(
        Person.class, "scores", int[].class);
~~~

Corresponding signatures: `(Person)String`, `(Person)long`, and `(Person)int[]`. Array type `int[].class` is a **single field type**; it does not mean the getter takes an additional index parameter.

## 4. `findSetter()`: Writing an Instance Field

Given a mutable field:

~~~java
public class Reading {
    public int count = 10;
}
~~~

Create the setter and use it:

~~~java
MethodHandle setCount = MethodHandles.lookup()
        .findSetter(Reading.class, "count", int.class);

Reading reading = new Reading();
setCount.invokeExact(reading, 42);
System.out.println(reading.count); // 42
~~~

The handle has signature `(Reading, int)void`:

- First argument: `Reading` receiver.
- Second argument: `int` value to write.
- Return type: `void`; it **does not return the written value**.

If you need to read the value before or after writing, create a separate getter or use another appropriate API. A setter handle does not provide compare-and-set.

### 4.1. Setters are not for `final` fields

~~~java
public class ImmutableItem {
    public final int id = 7;
}
~~~

The following call is disallowed even if the lookup can see the field:

~~~java
MethodHandle setId = lookup.findSetter(
        ImmutableItem.class, "id", int.class);
~~~

By the `Lookup.findSetter` contract, if the field is `final`, lookup **fails with `IllegalAccessException`**. Likewise, `findStaticSetter` rejects `static final` fields.

There exist Reflection mechanisms under very narrow conditions for field manipulation in restricted contexts, yet you **should not resort to tricks for modifying `final` fields**. In this lesson, treat `findSetter` and `findStaticSetter` as write operations for **non-final** fields. For immutable state, replace the object or use properly designed constructors/factories.

## 5. `findStaticGetter()`: Reading a Static Field

Given the declaration:

~~~java
public class Settings {
    public static String mode = "idle";
}
~~~

Look up and invoke:

~~~java
MethodHandle getMode = MethodHandles.lookup()
        .findStaticGetter(Settings.class, "mode", String.class);

String current = (String) getMode.invokeExact();
System.out.println(current); // idle
~~~

There is no receiver. `Settings.class` appears only at **lookup time**, not as an argument to `invokeExact()`.

### 5.1. Static getters can also read `final` fields

~~~java
public class Settings {
    public static final String APP_NAME = "demo";
}
~~~

~~~java
MethodHandle getAppName = lookup.findStaticGetter(
        Settings.class, "APP_NAME", String.class);

String name = (String) getAppName.invokeExact();
~~~

**Reading** a `final` field is valid if access privileges permit it. Only **writing** via `findStaticSetter` is rejected.

### 5.2. Class initialization

According to the specification, when a static getter handle is **invoked**, the field's declaring class is initialized if not already initialized. The same applies to a static setter handle.

Do not confuse "looking up the handle" with "performing the field access" as happening at the same moment. If a class has a static initializer with I/O or side effects, separate lookup from invoking the getter/setter when verifying behavior.

## 6. `findStaticSetter()`: Writing a Static Field

Given a mutable static field:

~~~java
public class Settings {
    public static String mode = "idle";
}
~~~

~~~java
MethodHandle setMode = MethodHandles.lookup()
        .findStaticSetter(Settings.class, "mode", String.class);

setMode.invokeExact("active");
System.out.println(Settings.mode); // active
~~~

The signature is `(String)void`: one new-value argument, no receiver, and no return value.

### 6.1. A static setter is not a method call

`findStaticSetter(Settings.class, "mode", String.class)` creates a handle equivalent to writing a static field, not calling a method named `mode`. Therefore:

- Do not use `findStatic(...)` to look up a field.
- Do not pass a `MethodType` to `findStaticSetter`; the third argument is `String.class`.
- Do not pass `Settings.class` or a `Settings` instance when invoking a static setter.

### 6.2. With `static final`

~~~java
public static final int LIMIT = 100;
~~~

`findStaticGetter(..., "LIMIT", int.class)` can read the value given access; `findStaticSetter(..., "LIMIT", int.class)` must be rejected with `IllegalAccessException`.

Do not expect opening a module or using a private lookup to bypass this rule. Non-`final` is a distinct requirement in the setter factory contract.

## 7. Complete Java Example: Four Factories and Expected Errors

Create a file `FieldHandlesDemo.java` with the full code below. The example needs no frameworks or libraries outside the JDK and runs on modern Java.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class FieldHandlesDemo {

    private static final class Sample {
        private int value = 7;
        private static String label = "idle";

        private final long serial = 9L;
        private static final int LIMIT = 100;
    }

    public static void main(String[] args) throws Throwable {
        // Sample is in the same module and nest; this illustrates
        // obtaining a lookup with private access on the target class.
        MethodHandles.Lookup access =
                MethodHandles.privateLookupIn(
                        Sample.class, MethodHandles.lookup());

        MethodHandle getValue =
                access.findGetter(Sample.class, "value", int.class);
        MethodHandle setValue =
                access.findSetter(Sample.class, "value", int.class);

        MethodHandle getLabel =
                access.findStaticGetter(Sample.class, "label", String.class);
        MethodHandle setLabel =
                access.findStaticSetter(Sample.class, "label", String.class);

        // Verify all four handle types before invoking.
        boolean getterType = getValue.type().equals(
                MethodType.methodType(int.class, Sample.class));
        boolean setterType = setValue.type().equals(
                MethodType.methodType(void.class, Sample.class, int.class));
        boolean staticGetterType = getLabel.type().equals(
                MethodType.methodType(String.class));
        boolean staticSetterType = setLabel.type().equals(
                MethodType.methodType(void.class, String.class));

        System.out.println("types: " + getterType + " "
                + setterType + " " + staticGetterType + " "
                + staticSetterType);

        Sample sample = new Sample();

        // Instance getter/setter: must pass receiver.
        int before = (int) getValue.invokeExact(sample);
        setValue.invokeExact(sample, 21);
        int after = (int) getValue.invokeExact(sample);

        System.out.println("instance before: " + before);
        System.out.println("instance after: " + after);

        // Static getter/setter: no receiver.
        String labelBefore = (String) getLabel.invokeExact();
        setLabel.invokeExact("active");
        String labelAfter = (String) getLabel.invokeExact();

        System.out.println("static before: " + labelBefore);
        System.out.println("static after: " + labelAfter);

        // final instance field can be read with permission,
        // but findSetter refuses to issue a write handle.
        MethodHandle getSerial =
                access.findGetter(Sample.class, "serial", long.class);
        long serial = (long) getSerial.invokeExact(sample);
        System.out.println("final instance read: " + serial);

        try {
            access.findSetter(Sample.class, "serial", long.class);
        } catch (IllegalAccessException expected) {
            System.out.println("final instance setter blocked");
        }

        try {
            access.findStaticSetter(Sample.class, "LIMIT", int.class);
        } catch (IllegalAccessException expected) {
            System.out.println("final static setter blocked");
        }

        // Using an instance factory on a static field: wrong kind.
        try {
            access.findGetter(Sample.class, "label", String.class);
        } catch (IllegalAccessException expected) {
            System.out.println("wrong field kind blocked");
        }

        // Right name but wrong requested field type.
        try {
            access.findGetter(Sample.class, "value", long.class);
        } catch (NoSuchFieldException expected) {
            System.out.println("wrong field type not found");
        }

        // invokeExact requires exact call-site type match.
        try {
            int impossible = (int) getValue.invokeExact((Object) sample);
            System.out.println(impossible);
        } catch (WrongMethodTypeException expected) {
            System.out.println("invokeExact wrong signature");
        }

        // invoke allows type adaptation within asType limits.
        int adapted = (int) getValue.invoke((Object) sample);
        System.out.println("invoke adapted: " + adapted);
    }
}
~~~

Compile and run:

~~~bash
javac FieldHandlesDemo.java
java FieldHandlesDemo
~~~

Expected output:

~~~text
types: true true true true
instance before: 7
instance after: 21
static before: idle
static after: active
final instance read: 9
final instance setter blocked
final static setter blocked
wrong field kind blocked
wrong field type not found
invokeExact wrong signature
invoke adapted: 21
~~~

### 7.1. Why not use `publicLookup()` for private fields?

The example uses `private` fields. `MethodHandles.publicLookup()` only supports restricted access to public members of public classes in unconditionally exported packages. It lacks permission to access `Sample`'s private fields. `MethodHandles.privateLookupIn(...)` in the example relies on a caller lookup with sufficient privileges in the same module, so it can produce an appropriate lookup.

Even when the same class has access to private members, **do not pass a private lookup to untrusted code**: `Lookup` is a capability granting privileges, not just harmless configuration.

### 7.2. Why is wrong kind not a wrong-name error?

`Sample.label` exists and has type `String`, yet it is **static**. The call:

~~~java
access.findGetter(Sample.class, "label", String.class);
~~~

uses the wrong factory. The `findGetter` contract specifies `IllegalAccessException` when the field is static. To read `label`, use `findStaticGetter`.

Similarly:

- `findSetter` rejects static fields and final fields.
- `findStaticGetter` rejects **non-static** fields.
- `findStaticSetter` rejects **non-static** or **final** fields.

### 7.3. Why does `invokeExact((Object) sample)` fail?

The instance getter handle has type `(Sample)int`, whereas the call site:

~~~java
int x = (int) getValue.invokeExact((Object) sample);
~~~

carries static argument type `Object`. `invokeExact` does not automatically downcast from `Object` to `Sample`, so it throws `WrongMethodTypeException`.

With the same argument, `invoke` can create an adaptation equivalent to `asType` if the conversion is valid:

~~~java
int x = (int) getValue.invoke((Object) sample);
~~~

However, if the runtime object is not actually a `Sample`, the runtime cast fails. `invoke` is more flexible than `invokeExact`, but it does not turn every mismatched signature into a valid one.

## 8. `invokeExact()`, `invoke()`, and `handle.type()`

Every MethodHandle has an immutable type established at creation. Read `handle.type()` before writing the call site.

### 8.1. `invokeExact` requires an exact match

Given a `(Sample)int` handle:

~~~java
Sample sample = new Sample();
int value = (int) getValue.invokeExact(sample);
~~~

The `(int)` cast expresses the **call site's** return type. Replacing it with:

~~~java
Object value = getValue.invokeExact(sample);
~~~

may **compile** (because the method is signature-polymorphic), yet the call site at runtime requests return type `Object` instead of `int`. The handle type then mismatches, throwing `WrongMethodTypeException`.

Similarly, if a getter handle has type `(Sample)String`, writing `(Object) handle.invokeExact(sample)` requests return type `Object`; to invoke exact, use `(String)` and then assign to an `Object` variable if needed:

~~~java
String name = (String) getName.invokeExact(sample);
Object boxed = name;
~~~

### 8.2. Setters return `void`

With `setValue.type() == (Sample, int)void`:

~~~java
setValue.invokeExact(sample, 24);
~~~

Do not try to capture a return value from a setter. A call site requesting a return type other than `void` cannot invoke `invokeExact` with a matching signature.

### 8.3. `invoke` adapts, but not arbitrarily

`MethodHandle.invoke` can adapt arguments and return types according to `asType`. For example, reference casts can occur safely at runtime; boxing/unboxing and certain primitive conversions also follow defined rules.

However, `invoke` **does not**:

- Look up a different field if the requested field name/type was wrong.
- Turn a getter into a setter.
- Bypass the access checks performed during lookup.
- Write to a `final` field rejected by setter factories.
- Turn a multi-step read-write sequence into an atomic update.

For call paths where types can be controlled at compile time, `invokeExact` provides the clearest contract. When types are only known dynamically, `invoke`, `asType`, or an appropriate adapter can be used once `MethodType` is clearly understood.

## 9. Lookup Determines Access Privileges at Handle-Creation Time

### 9.1. `MethodHandles.lookup()`

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

`lookup()` returns a lookup bound to the **actual class calling** that method, carrying access privileges appropriate for the caller. It is not automatically allowed to read/write private fields of arbitrary classes in the JVM.

Example looking up a public instance field of a public class in an accessible package:

~~~java
public class PublicData {
    public int number;
}
~~~

~~~java
MethodHandle getNumber = MethodHandles.lookup()
        .findGetter(PublicData.class, "number", int.class);
~~~

If the caller has normal Java access to `PublicData.number`, the lookup succeeds.

### 9.2. `MethodHandles.publicLookup()`

~~~java
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
~~~

This lookup has restricted privileges: access to public members of public classes in unconditionally exported packages, per the module contract. Do not use it to look up private fields.

### 9.3. `MethodHandles.privateLookupIn()`

When you must access a private field in another class and the caller is permitted by module policy, you can create a private lookup:

~~~java
MethodHandles.Lookup base = MethodHandles.lookup();

MethodHandles.Lookup privateAccess =
        MethodHandles.privateLookupIn(Target.class, base);

MethodHandle fieldGetter = privateAccess.findGetter(
        Target.class, "secret", String.class);
~~~

The condition is not simply "having the class name is enough." With a caller lookup in module `M1` and a target class in a different module `M2`, the `privateLookupIn` specification requires:

1. The caller lookup has sufficient `PRIVATE` and `MODULE` access modes.
2. Module `M1` reads `M2`.
3. `M2` **opens the package containing the target class to M1** via an appropriate `opens` directive or equivalent runtime configuration.

Thus `exports` on a package is not enough for deep reflection on private fields, and `privateLookupIn` is not a shortcut around Java module boundaries.

Conceptual descriptor example:

~~~java
// module-info.java of demo.data
module demo.data {
    exports demo.api;
    opens demo.model to demo.inspector;
}
~~~

~~~java
// module-info.java of demo.inspector
module demo.inspector {
    requires demo.data;
}
~~~

Module `demo.inspector` can be granted deep lookup privileges into classes in `demo.model` if the full contract is satisfied. Using `opens demo.model to demo.inspector` is more specific than opening the entire module.

### 9.4. Once the handle is created

Factory methods check access **at lookup time**. A created MethodHandle is a capability that can be invoked according to its signature without re-resolving the member name on each call.

Consequently:

- Do not expose sensitive handles or private lookups to untrusted code.
- Do not assume another module can call `findGetter` itself just because your module succeeded in creating a handle.
- Once a handle is shared, callers of the handle must still conform to `MethodType`, without re-running access checks as if performing a new lookup.

## 10. Field Resolution, Field Hiding, and Receiver

Fields differ from methods in that **there is no dynamic dispatch via overriding**. A subclass can declare a field with the same name as a superclass (*field hiding*), yet those are **two independent fields**. A handle created for one field continues to access that exact field when invoked with a compatible receiver.

Example:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

public class FieldHidingDemo {
    public static class Parent {
        public int size = 10;
    }

    public static class Child extends Parent {
        public int size = 20;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle parentSize = lookup.findGetter(
                Parent.class, "size", int.class);
        MethodHandle childSize = lookup.findGetter(
                Child.class, "size", int.class);

        Child child = new Child();

        int fromParent = (int) parentSize.invokeExact((Parent) child);
        int fromChild = (int) childSize.invokeExact(child);

        System.out.println(fromParent); // 10
        System.out.println(fromChild);  // 20
    }
}
~~~

The two handles represent two distinct fields:

- `parentSize.type()` is `(Parent)int`.
- `childSize.type()` is `(Child)int`.
- Even though the actual receiver is `Child` in both calls, the first handle reads `Parent.size` and the second reads `Child.size`.

Do not extrapolate from `Method.invoke()`'s method overriding behavior to think field handles have similar dynamic dispatch. Fields are resolved when the handle is looked up; the receiver only identifies the **object** holding the corresponding field slot.

### 10.1. Inherited fields and protected access

`refc` specifies the class or interface used to resolve the field. An inherited `public` field can be found through a subclass according to JVM resolution rules. However, `protected` access across packages has special rules: the handle's receiver type may be **narrowed** to the lookup class or one of its subclasses.

Therefore, instead of assuming the receiver always equals `refc` in every context, inspect `handle.type()` after lookup, especially with protected fields and inheritance. Receiver narrowing is part of access control, not an arbitrary constraint of `invokeExact`.

## 11. Comparing Field Handles with Reflection and VarHandle

| API | Primary Purpose | Type and Access Contract |
| --- | --- | --- |
| `java.lang.reflect.Field.get/set` | Read/write fields via Core Reflection | Uses `Object` for receiver/value; requires access evaluation and boxing/unboxing |
| `Lookup.findGetter/findSetter` | Create direct field method handles for instance fields | Explicit receiver and field type in signature |
| `Lookup.findStaticGetter/findStaticSetter` | Create direct field method handles for static fields | Signature has no receiver |
| `Lookup.findVarHandle/findStaticVarHandle` | Access variables using different **access modes** | Supports `get`, `set`, `getVolatile`, `setVolatile`, `compareAndSet`, and more when applicable |

Do not claim one API is always faster than another across all JVMs. Performance depends on how handles are held, the JIT, constant-folding eligibility, boxing, adapters, and workload characteristics. The definite advantage of `MethodHandle` is its explicit `MethodType` signature and ability to compose into invocation pipelines using method-handle combinators.

### 11.1. Getter/setter does not perform atomic read-modify-write

Suppose two threads simultaneously execute:

~~~java
int before = (int) getValue.invokeExact(shared);
setValue.invokeExact(shared, before + 1);
~~~

These are **two separate operations**. They do not form an atomic increment just because both go through `MethodHandle`. Lost updates can occur when multiple threads mutate the same field.

When atomic compare-and-set is needed, use `VarHandle` (or an appropriate synchronization/atomic abstraction):

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class AtomicCounter {
    private volatile int count;

    public static void main(String[] args) throws Exception {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        VarHandle counter = lookup.findVarHandle(
                AtomicCounter.class, "count", int.class);

        AtomicCounter holder = new AtomicCounter();

        boolean updated = counter.compareAndSet(holder, 0, 1);
        int result = (int) counter.getVolatile(holder);

        System.out.println(updated); // true
        System.out.println(result);  // 1
    }
}
~~~

`VarHandle` introduces **variable type** and **coordinate types**:

- Instance field `count` has variable type `int` and coordinate type `AtomicCounter`.
- Static fields have no receiver coordinate.
- The access mode determines the signature and memory-ordering semantics of the operation.

`compareAndSet` supports conditional atomic updates. For `final` fields, write and atomic update modes are unsupported. To read the variable, read modes can still be used if lookup permissions allow.

### 11.2. When a field is `volatile`

Field method handles execute bytecode operations equivalent to reading/writing the field. If the field is declared `volatile`, the field-access operation carries the corresponding memory visibility guarantees under the Java Memory Model. However, if you need to **explicitly choose** memory-ordering modes such as `getAcquire`, `setRelease`, `getVolatile`, or perform atomic updates, `VarHandle` expresses intent much more clearly.

Never assume a field handle is an atomic updater. Only with explicit synchronization or atomic primitives can you reason safely about multi-threaded read-modify-write sequences.

## 12. Error Contracts and Diagnostics

The four factories declare two important checked exceptions:

- `NoSuchFieldException`: lookup found no field matching the requested name/type.
- `IllegalAccessException`: access check failed or the field's kind did not match the chosen getter/setter; setters also reject `final`.

`null` arguments in factory calls throw `NullPointerException` per contract. Once a handle is obtained, errors at **invoke** time are separate from errors at **lookup** time.

| Symptom | Stage | Common Cause | Check / Fix |
| --- | --- | --- | --- |
| `NoSuchFieldException` | Lookup | Wrong name, wrong `Class<?>` type, no matching field | Inspect field declaration and `type`, distinguish `int.class`/`Integer.class` |
| `IllegalAccessException` on `findGetter` | Lookup | Insufficient privilege or using instance getter on a static field | Check lookup class, JPMS, and `static` modifier |
| `IllegalAccessException` on `findSetter` | Lookup | Missing privilege, static field, or `final` field | Use the right factory; do not seek setters for final fields |
| `IllegalAccessException` on `findStaticGetter` | Lookup | Missing privilege or non-static field | Switch to `findGetter` if it is an instance field |
| `IllegalAccessException` on `findStaticSetter` | Lookup | Missing privilege, non-static field, or `final` field | Use the right factory and write only mutable fields |
| `IllegalAccessException` from `privateLookupIn` | Lookup | Missing lookup modes, missing readability/opens | Check module graph, qualified opens, and caller lookup |
| `WrongMethodTypeException` | Invoke | Call-site descriptor differs from `handle.type()` in `invokeExact` | Check receiver, value, and return type |
| `ClassCastException` | Invoke/adapter | `invoke` can adapt type, yet actual object cannot be cast | Check runtime type of receiver/value |
| `NullPointerException` | Invoke | Instance receiver is null or null unboxed during adaptation | Pass a valid receiver |
| Class initialization error | Invoke static field | Static initialization failed on first field use | Check static initializer; do not blame lookup |

**Do not simply catch `Exception` and ignore it.** A field-resolution framework should distinguish wrong name/type, missing permission, static/instance mismatch, and call-site errors to report accurate diagnostics.

### 12.1. Short debugging workflow

1. Confirm whether the field is genuinely **instance** or **static**.
2. Confirm the **exact declared name and type** of the field (including primitives/arrays).
3. Verify the caller lookup has sufficient access and the target package is opened properly.
4. For setters, confirm the field is not `final`.
5. Create the handle and **print/compare `handle.type()`**.
6. Check that `invokeExact` arguments have the right compile-time types.
7. If using `invoke`, check whether adaptation requires casts or boxing/unboxing that could fail.
8. For static fields, check for side effects or failures in class initialization.

## 13. Practical Checklist for the Four Field Factories

When reviewing code:

- [ ] Distinguished instance vs. static field before picking the factory.
- [ ] The `type` parameter is a `Class<?>` matching the field type, not a method's return type.
- [ ] Used `MethodType` to verify parameter count/order and return type.
- [ ] Instance handles accept a receiver; static handles do not.
- [ ] Getters return the field type; setters return `void`.
- [ ] No setters are looked up for `final` fields.
- [ ] `invokeExact` uses exact compile-time types, including the call-site return type.
- [ ] Access checks are handled via the appropriate `Lookup`, without assuming `lookup()` accesses every private member.
- [ ] For cross-module private access, verified readability and `opens` per the `privateLookupIn` contract.
- [ ] Sensitive private lookups or handles are not leaked to untrusted code.
- [ ] Considered `VarHandle` when atomic updates or specialized memory ordering are needed.
- [ ] Tested negative cases: wrong kind, wrong type, final field, wrong MethodType.
- [ ] Avoided treating `MethodHandle` as a way to bypass Java access control or JPMS.

## 14. Self-Assessment Exercises

### Exercise 1 — Deducing an instance getter signature

Class:

~~~java
class Account {
    public long balance;
}
~~~

What `MethodType` does `lookup.findGetter(Account.class, "balance", long.class)` return?

**Answer:** `(Account)long`. It has one receiver parameter of type `Account` and returns primitive `long`.

### Exercise 2 — Does an instance setter return a value?

For field `String title` in `Book`, what is the handle signature from `findSetter(Book.class, "title", String.class)`?

**Answer:** `(Book, String)void`. A setter takes the receiver and the new value, returning nothing.

### Exercise 3 — Does a static getter take a receiver?

~~~java
class Flags {
    public static boolean enabled;
}
~~~

What `MethodType` does `findStaticGetter(Flags.class, "enabled", boolean.class)` have?

**Answer:** `()boolean`. Invoke `(boolean) handle.invokeExact()` without passing an instance or `Flags.class`.

### Exercise 4 — How many parameters does a static setter take?

What handle type does `findStaticSetter(Flags.class, "enabled", boolean.class)` create?

**Answer:** `(boolean)void`. Pass only a single new boolean: `handle.invokeExact(true);`.

### Exercise 5 — Static/instance mismatch error

Given `public static int count`, code calls `lookup.findGetter(C.class, "count", int.class)`. What is the lookup result?

**Answer:** `IllegalAccessException` because `findGetter` is only for instance fields. Use `findStaticGetter`.

### Exercise 6 — Setter on final fields

~~~java
class Config {
    final String name = "fixed";
    static final int MAX = 10;
}
~~~

Can `findSetter(..., "name", String.class)` and `findStaticSetter(..., "MAX", int.class)` produce write handles?

**Answer:** No. Both setter factories reject `final` fields with `IllegalAccessException`, even when the lookup can read those fields.

### Exercise 7 — Wrong type at lookup

A field is declared `int score`; code calls `findGetter(C.class, "score", Integer.class)`. Does it auto-box to resolve the field?

**Answer:** No. `type` must match the field's exact type `int.class`. If no field matches the requested type, lookup fails (`NoSuchFieldException`).

### Exercise 8 — Wrong type at invokeExact

A getter has type `(Counter)int`. Code writes:

~~~java
Counter counter = new Counter();
Object result = getter.invokeExact(counter);
~~~

Why can this fail?

**Answer:** The call site requests return type `Object`, while the handle returns `int`. `invokeExact` requires an exact match and throws `WrongMethodTypeException`. Fix it to `int result = (int) getter.invokeExact(counter);`.

### Exercise 9 — Field hiding

`Parent.size` and `Child.size` are two fields with the same name. Does a handle created from `Parent.class` automatically switch to `Child.size` when given a `Child` receiver?

**Answer:** No. It continues reading the field resolved on `Parent`. Fields have no dynamic dispatch like method overriding.

### Exercise 10 — Atomic operations

Two threads both use a getter to read `count`, compute `count+1`, and call a setter. Is the total guaranteed to increase by two?

**Answer:** No. Those are two separate operations and lost updates can occur. Use `VarHandle.compareAndSet` in a retry loop or an appropriate synchronization/atomic abstraction.

### Exercise 11 — Cross-module access

Module `demo.inspector` has `requires demo.data`, yet `demo.data` does not open `demo.model`. Is `privateLookupIn(Model.class, MethodHandles.lookup())` from inspector guaranteed to work?

**Answer:** No. Across modules, `privateLookupIn` requires the caller lookup to have appropriate access, the caller module to read the target, and the target module to **open the package to the caller**. `requires` or `exports` alone is insufficient for deep private access.

### Exercise 12 — Class initialization of static fields

If a class has a static initializer, does merely calling `findStaticGetter` mean the field value has already been read?

**Answer:** Not yet. Lookup creates the handle; when the getter is invoked, the field's declaring class is initialized if needed before accessing the field. Do not confuse lookup time with invocation time.

## Summary

- `findGetter`, `findSetter`, `findStaticGetter`, and `findStaticSetter` are four public factory methods on `MethodHandles.Lookup` for reading/writing fields.
- Handle signatures are respectively **`(C)T`**, **`(C, T)void`**, **`()T`**, and **`(T)void`**; `C` is the receiver type and `T` is the field type.
- The factory's `type` parameter is a `Class<?>` representing the **field type**; inspect `handle.type()` to see the resulting `MethodType`.
- `invokeExact` requires call-site argument and return types to match strictly; `invoke` can perform valid adaptations.
- Setter factories reject `final`; static/instance mismatch or missing access causes `IllegalAccessException`. Wrong field name/type causes `NoSuchFieldException`.
- Lookup is tied to caller privileges. `publicLookup()` is restricted; `privateLookupIn()` succeeds only when access and module policy requirements are met.
- Field access has no dynamic dispatch like method overriding; field hiding creates independent members.
- Static field handles initialize the declaring class at invocation time if needed, not necessarily at lookup time.
- `MethodHandle` getters/setters do not automatically provide atomic read-modify-write. When access modes like `getVolatile` or `compareAndSet` are needed, consider `VarHandle`.
- This knowledge remains useful on modern JDKs without relying on internals or outdated tricks for mutating `final` fields.

## Official References

1. [Oracle — MethodHandles.Lookup, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): factories `findGetter`, `findSetter`, `findStaticGetter`, `findStaticSetter`, returned handle types, access errors, and `final`.
2. [Oracle — MethodHandle, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): `type()`, `invokeExact()`, `invoke()`, signature polymorphism, and `WrongMethodTypeException`.
3. [Oracle — MethodHandles, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, and `privateLookupIn()`, caller privileges, and JPMS requirements.
4. [Oracle — MethodType, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html): modeling return type and parameter list of a MethodHandle.
5. [Oracle — VarHandle, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html): variable/coordinate types, memory-ordering modes, `compareAndSet`, and restrictions on `final` fields.
6. [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Core Reflection refactored in Java 18; avoid depending on implementation details.

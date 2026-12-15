# Looking Up Field Getters and Setters with MethodHandles.Lookup

## 1. Concept: Direct Field Access via MethodHandle

In Java, **MethodHandle** is an object representing an executable invocation with a concrete type signature. When you need to read or write a known **field** by name, declaring class, and data type, **MethodHandles.Lookup** provides methods to create handles for field-access operations:

- **findGetter(...)** creates a handle to **read an instance field**.
- **findSetter(...)** creates a handle to **write an instance field**.
- **findStaticGetter(...)** creates a handle to **read a static field**.
- **findStaticSetter(...)** creates a handle to **write a static field**.

These methods look up **actual fields**, and do not search for JavaBeans accessor methods named **getName()**, **setName(...)**, or **isActive()**. This is an important distinction: a field named **name** differs from a method named **getName**. If you want to invoke an accessor method, use **findVirtual/findStatic** with the appropriate **MethodType**, or call the regular Java API.

Example of an instance field:

~~~java
class Counter {
    int count;
}
~~~

From a context with access rights to **Counter.count**:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle getter =
        lookup.findGetter(Counter.class, "count", int.class);
MethodHandle setter =
        lookup.findSetter(Counter.class, "count", int.class);
~~~

The two snippets above are **illustrative** code, not a standalone runnable program; the second snippet requires importing **java.lang.invoke.MethodHandle** and **MethodHandles**, placed inside a method that handles or declares lookup exceptions. **getter** reads **count** on a `Counter` instance; **setter** modifies that exact field. They do not call arbitrary getter/setter methods on the class.

**When is this useful?** Serialization libraries, dependency injection containers, mappers, metadata-driven frameworks, runtime adapters, and tools interacting with verified fields may benefit from creating a handle once and invoking it many times. If the class and field are known at the call site and normal access is available, **object.field** syntax or public accessors are typically clearer and easier to maintain.

## 2. Lookup Syntax and Actual Handle Signatures

All four methods take **Class<?> refc**, **String name**, and **Class<?> type**:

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

These are **abbreviated API declarations for study**, not code to place inside a program. Parameter meanings:

- **refc**: the class/interface from which field resolution is performed.
- **name**: the **field** name, case-sensitive; without any **get** or **set** prefix.
- **type**: the **exact declared Java type of the field**. For example, **int.class** differs from **long.class** and **Integer.class**; **String.class** differs from **Object.class** even though `Object` is a superclass.
- **Lookup**: the object carrying the calling class's access privileges; locating a field does not automatically grant permission to access it.

For a field of type **T** on an object of type **R**, the four handle kinds have the following **MethodType** signatures:

| Field kind | Lookup API | Signature of MethodHandle.type() | How to invoke |
| --- | --- | --- | --- |
| **T field;** | findGetter(R.class, "field", T.class) | **(R)T** | Pass receiver, receive value |
| **T field;** | findSetter(R.class, "field", T.class) | **(R,T)void** | Pass receiver and new value |
| **static T field;** | findStaticGetter(R.class, "field", T.class) | **()T** | Pass no receiver |
| **static T field;** | findStaticSetter(R.class, "field", T.class) | **(T)void** | Pass only the new value |

**Receiver** is the instance containing the instance field. Static fields have no receiver in their signature. For example, for an **int stock** field on **Product**:

- Getter: **(Product)int**.
- Setter: **(Product,int)void**.
- A **static String stage** field: getter **()String**, setter **(String)void**.

**The return type of a setter is always void**. Do not expect a setter to return the newly assigned value. A getter's return type is the field's exact type.

A MethodHandle has a concrete signature inspected via **handle.type()**. This specification differs from the **MethodType** used to look up methods:

~~~java
// Field: pass the field's Class<?> directly.
lookup.findGetter(Product.class, "stock", int.class);

// Method: pass a MethodType describing method parameters and return type.
lookup.findVirtual(
        Product.class,
        "getStock",
        java.lang.invoke.MethodType.methodType(int.class));
~~~

The second snippet is valid only when **Product actually declares or inherits an accessible `getStock()` method returning `int`**. Field access and method invocation can differ in logic: a getter method may validate, compute, cache, or trigger side effects, whereas a field getter simply reads the corresponding field.

## 3. findGetter and findSetter for Instance Fields

Suppose:

~~~java
class Account {
    int points;
}
~~~

With a Lookup having access rights to **Account.points**:

~~~java
MethodHandle readPoints =
        lookup.findGetter(Account.class, "points", int.class);
MethodHandle writePoints =
        lookup.findSetter(Account.class, "points", int.class);

// readPoints.type(): (Account)int
// writePoints.type(): (Account,int)void
~~~

This is an illustrative example requiring a **lookup** variable, proper imports, and a context that may throw exceptions. A proper invocation looks like:

~~~java
Account account = new Account();
writePoints.invokeExact(account, 25);
int points = (int) readPoints.invokeExact(account);
~~~

This code must be placed in a method declaring **throws Throwable** or handling MethodHandle exceptions. **invokeExact** requires an exact call-site signature: the first argument is **Account**, the second is primitive **int** when writing, and the getter returns **int**.

If the field is **int points** but you request **long.class**:

~~~java
lookup.findGetter(Account.class, "points", long.class);
~~~

Lookup does not widen `int` to `long` when resolving a field. It looks for a field named **points** of type **long**, which does not match the **int** declaration, so the lookup fails with **NoSuchFieldException**. If you need the result widened from `int` to `long` when invoking, look up the handle with the exact `int` type first, then consider **asType(...)** or convert the result per Java rules.

### Reading and writing fields does not enforce business invariants

A field getter/setter handle does not execute the logic inside public accessors. For example, **setPoints(int)** may reject negative values whereas a field setter for **points** writes directly if the Lookup has permission. Therefore:

- Do not use field setters to bypass domain-object validation or invariants.
- Do not assume a field setter triggers framework change notifications unless the framework is explicitly designed and verified to do so.
- Types and access rights are checked at **lookup time**, yet **business values and semantics** must still be validated before writing.

## 4. findStaticGetter and findStaticSetter for Static Fields

Static fields belong to the class, so the handles take no instance receiver. For example:

~~~java
class RuntimeConfig {
    static String mode = "dev";
}
~~~

With a Lookup having access rights:

~~~java
MethodHandle getMode =
        lookup.findStaticGetter(
                RuntimeConfig.class, "mode", String.class);
MethodHandle setMode =
        lookup.findStaticSetter(
                RuntimeConfig.class, "mode", String.class);

// getMode.type(): ()String
// setMode.type(): (String)void

setMode.invokeExact("prod");
String mode = (String) getMode.invokeExact();
~~~

This is an illustrative example, not a standalone program. The signature **()String** takes zero parameters and returns `String`; **(String)void** takes one `String` and returns no value.

**Do not use instance findGetter/findSetter to access static fields**. Using the wrong lookup kind can throw **IllegalAccessException**. When invoking a static field handle, the declaring class is initialized per JVM rules if not already initialized.

**Design warning:** A mutable static field is shared state. Having a handle to write it does not make operations thread-safe in concurrent environments, does not add synchronization, and does not guarantee atomicity for compound updates.

## 5. Access Rights: Lookup Is a Capability, Not a Way to Bypass Private

**MethodHandles.lookup()** returns a Lookup with privileges matching **the calling class at the site where the Lookup was created**. During lookup, the JVM checks whether that Lookup is permitted to perform the equivalent field operation. Access checks normally occur **at handle creation time**, not in full on every invocation.

Common cases:

- **public field on an accessible public class**: can use an appropriate Lookup or **MethodHandles.publicLookup()**.
- **private field**: a Lookup from code lacking access fails with **IllegalAccessException**.
- **package-private/protected**: governed by Java access rules and Lookup context, not merely knowing the field name.
- **module boundary**: in modular Java applications using JPMS, private access via **privateLookupIn** is subject to module rules, package **opens**, and the original Lookup's privileges.
- **final field**: a getter is allowed when the Lookup has read access; **findSetter** or **findStaticSetter** for a **final** field cannot create a normal direct setter, even when the field is readable.

### Controlled use of privateLookupIn

From Java 9 onward, you can use:

~~~java
MethodHandles.Lookup base = MethodHandles.lookup();
MethodHandles.Lookup memberLookup =
        MethodHandles.privateLookupIn(Target.class, base);

MethodHandle fieldGetter =
        memberLookup.findGetter(Target.class, "secret", String.class);
~~~

This illustrative snippet works only when **base actually has permission to create a Lookup for Target**. It is not a universal bypass around access restrictions: when `Target` is in another module, `Target`'s package must be appropriately **opened**, and `base` must meet the API's privilege requirements. Otherwise, **privateLookupIn** throws **IllegalAccessException**. Avoid fixing access failures by indiscriminately opening internal packages or using deep reflection against module contracts.

**Do not distribute high-privilege Lookups or handles accessing private fields to untrusted code.** An already-created handle can carry read/write authority beyond the object's intended public interface. Frameworks should restrict where handles are created, stored, and shared.

### final is a boundary to respect

~~~java
class ImmutableId {
    final long id = 123L;
}
~~~

With a Lookup that has read permission:

~~~java
MethodHandle idGetter =
        lookup.findGetter(ImmutableId.class, "id", long.class);
// Getter is valid when read access is permitted.

lookup.findSetter(ImmutableId.class, "id", long.class);
// IllegalAccessException: cannot create a normal direct setter for a final field.
~~~

This is an illustration; the `findSetter` line intentionally demonstrates the failure and should not sit in normal execution flow without exception handling. Similarly, **static final** fields can be read with a static getter but have no valid normal static setter. Do not treat deep-reflection mutation of `final` fields as a routine option: special constraints apply, and modern JDKs increasingly restrict writing `final` fields. For records, component fields are also `final`; construct a new instance when updated data is needed.

## 6. Java 17+ Example: Lookup, Read, Write, Error Checks, and Access Control

The standalone program below uses only standard JDK libraries, includes **instance**, **static**, **private**, and **final** fields, and illustrates the difference between **handle-lookup errors** and **handle-invocation errors**. **Item** is nested inside the main class; using **privateLookupIn** is permitted in this example thanks to access context between nestmates.

Save as **FieldLookupDemo.java**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.WrongMethodTypeException;

public class FieldLookupDemo {
    private static final class Item {
        private final long id;
        private String title;
        private int stock;
        private static String stage = "dev";

        Item(long id, String title, int stock) {
            this.id = id;
            this.title = title;
            this.stock = stock;
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup =
                MethodHandles.privateLookupIn(
                        Item.class, MethodHandles.lookup());

        MethodHandle titleGet =
                lookup.findGetter(Item.class, "title", String.class);
        MethodHandle titleSet =
                lookup.findSetter(Item.class, "title", String.class);
        MethodHandle stockGet =
                lookup.findGetter(Item.class, "stock", int.class);
        MethodHandle stockSet =
                lookup.findSetter(Item.class, "stock", int.class);
        MethodHandle stageGet =
                lookup.findStaticGetter(Item.class, "stage", String.class);
        MethodHandle stageSet =
                lookup.findStaticSetter(Item.class, "stage", String.class);
        MethodHandle idGet =
                lookup.findGetter(Item.class, "id", long.class);

        Item item = new Item(7L, "Pen", 3);

        System.out.println("getterType=" + titleGet.type());
        System.out.println("setterType=" + titleSet.type());
        System.out.println("staticGetterType=" + stageGet.type());
        System.out.println("staticSetterType=" + stageSet.type());

        System.out.println("before=" + (String) titleGet.invokeExact(item));
        titleSet.invokeExact(item, "Notebook");
        stockSet.invokeExact(item, 9);
        stageSet.invokeExact("prod");

        System.out.println("after=" + (String) titleGet.invokeExact(item));
        System.out.println("stock=" + (int) stockGet.invokeExact(item));
        System.out.println("id=" + (long) idGet.invokeExact(item));
        System.out.println("stage=" + (String) stageGet.invokeExact());

        try {
            lookup.findSetter(Item.class, "id", long.class);
        } catch (IllegalAccessException expected) {
            System.out.println("finalSetter=denied");
        }

        try {
            MethodHandles.publicLookup().findGetter(
                    Item.class, "title", String.class);
        } catch (IllegalAccessException expected) {
            System.out.println("publicLookup=denied");
        }

        try {
            lookup.findGetter(Item.class, "stock", long.class);
        } catch (NoSuchFieldException expected) {
            System.out.println("wrongFieldType=NoSuchFieldException");
        }

        try {
            long wrong = (long) stockGet.invokeExact(item);
            System.out.println(wrong);
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrongCallSite=WrongMethodTypeException");
        }
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac FieldLookupDemo.java
java FieldLookupDemo
~~~

Output:

~~~text
getterType=(Item)String
setterType=(Item,String)void
staticGetterType=()String
staticSetterType=(String)void
before=Pen
after=Notebook
stock=9
id=7
stage=prod
finalSetter=denied
publicLookup=denied
wrongFieldType=NoSuchFieldException
wrongCallSite=WrongMethodTypeException
~~~

The program was tested with **JShell on JDK 24** using the exact class body and produced the lines above. The APIs it uses are also supported in JDK 17. The **javac** and **java** commands above show how to run it as a standard Java file.

**Explanation:**

1. **titleGet.type()** is **(Item)String**: requires an `Item` and returns `String`. **titleSet.type()** is **(Item,String)void**: takes an `Item` and a `String`, returning nothing.
2. The handles for the **static stage** field take no `Item`. **stageSet.invokeExact("prod")** writes `stage`; **stageGet.invokeExact()** reads it.
3. **privateLookupIn** is created within a scope authorized to access the nested `Item` class; thus reading/writing **private title, stock, and stage** succeeds.
4. **final long id** is only read in the program. Attempting to create a direct setter for the `final` field fails and is caught as **IllegalAccessException**.
5. **publicLookup()** lacks permission to find private fields of a private nested class, so it is denied.
6. **stock** actually has type `int`; requesting a field lookup with **long.class** fails to match, throwing **NoSuchFieldException**.
7. **stockGet** returns `int`. The line **long wrong = (long) stockGet.invokeExact(item)** requests a **long** call-site return type, mismatching the **(Item)int** getter, so it throws **WrongMethodTypeException**.

**Note:** **main throws Throwable** is convenient for standalone examples because **invokeExact** can propagate exceptions from the target; production code should define its own error-handling, access-control, and data-update policies.

## 7. A Successful Lookup Is Not Enough: invokeExact, invoke, and Adaptation

After obtaining a getter/setter, **handle.type()** is the exact source of truth for the required parameters.

~~~java
// stockGet.type() == (Item)int
int exact = (int) stockGet.invokeExact(item);

// The following call requests (Item)long and will fail to match:
// long wrong = (long) stockGet.invokeExact(item);
~~~

This illustrative snippet reuses **stockGet** and **item** from the complete example. With **invokeExact**:

- **Receiver type** must match the exact type required by the handle; a cast at the call site may be required if the receiver is declared with a superclass type.
- **Primitives and wrappers** are not interchanged automatically; for example, `int` differs from `Integer`.
- **Return type must also match**, not just argument count and parameter types.
- **Setters** return `void`, so invoking them as a statement is appropriate; do not try to treat a setter as returning a value.

**MethodHandle.invoke(...)** allows certain API-defined adaptations equivalent to **asType(...)**; not every cast or conversion is guaranteed to be supported. When an adaptation is invalid, **WrongMethodTypeException** can occur; reference-casting or unboxing failures can occur at runtime. Do not use adaptation to mask choosing the wrong field type during lookup.

Example when an application API needs an `Integer` return value:

~~~java
MethodHandle boxedGetter = stockGet.asType(
        java.lang.invoke.MethodType.methodType(
                Integer.class, Item.class));

// boxedGetter.type() == (Item)Integer
Integer stockValue = (Integer) boxedGetter.invokeExact(item);
~~~

This snippet works only because the **int → Integer** adaptation is permitted. The original **stockGet** still has signature **(Item)int**; **asType** returns a different adapter handle. **asType** does not turn a field setter into a getter or alter which field is accessed.

## 8. Combining with Reflection: unreflectGetter and unreflectSetter

When you already hold a **java.lang.reflect.Field** object, you can convert it to a MethodHandle using:

~~~java
java.lang.reflect.Field field =
        Item.class.getDeclaredField("stock");

MethodHandle reflectedGetter = lookup.unreflectGetter(field);
MethodHandle reflectedSetter = lookup.unreflectSetter(field);
~~~

This is an **illustrative snippet inside FieldLookupDemo**, reusing the **lookup** variable that already has read/write access to `Item`'s private fields. Outside that context, an appropriately privileged Lookup is required. **unreflectGetter** and **unreflectSetter** check the access rights of both the **Field** and the Lookup; holding a `Field` object does not automatically bypass access control.

**Choosing the right API:**

- Already know **Class**, **field name**, and **field type Class** → prefer **findGetter/findSetter** for simplicity without creating an intermediate `Field` object.
- Already hold a **Field** from metadata scanning/reflection → **unreflectGetter/unreflectSetter** can bridge to MethodHandle.
- Want to call **getX()/setX(...)** **methods** → use **findVirtual/unreflect** for `Method` rather than field APIs.

**Caution with final:** **unreflectSetter** has very narrow exceptions tied to the `Field`'s writability and runtime rules; do not treat it as a general way to mutate arbitrary `final` fields. **Static final** fields have no normal usable setter. When a new immutable object is needed, instantiate a new object via a constructor/factory instead of forcing a field mutation.

## 9. When Should You Use VarHandle Instead of Field MethodHandle?

Since **Java 9**, **java.lang.invoke.VarHandle** provides a richer variable-access model. If you need **compare-and-set**, **get-and-add**, or explicit control over field-level memory-ordering semantics, `VarHandle` is generally better suited than plain getter/setter MethodHandles.

Corresponding lookup APIs:

~~~java
java.lang.invoke.VarHandle stock =
        lookup.findVarHandle(Item.class, "stock", int.class);
java.lang.invoke.VarHandle stage =
        lookup.findStaticVarHandle(Item.class, "stage", String.class);
~~~

This snippet uses the same **Item** and **lookup** from the sample program, and requires importing or fully qualifying `VarHandle`. It illustrates that **VarHandle has a variable type and coordinate types**, rather than a `void`-returning `MethodType` like a setter MethodHandle.

An atomic operation on an integer field can be written as:

~~~java
// Item item from the sample program; stock is a VarHandle for int stock.
int before = (int) stock.get(item);
int oldValue = (int) stock.getAndAdd(item, 1);
boolean changed = stock.compareAndSet(item, oldValue + 1, 20);
~~~

This is an illustrative snippet, not part of the main program's stdout. **getAndAdd** performs atomic addition when that access mode is supported for the variable type; **compareAndSet** succeeds only when the current value matches the expected value. **Reading `before`, computing, and calling `set` as separate statements** does not magically become atomic. For concurrency, select appropriate access modes and synchronization by design; field types, finality, and access modes carry specific restrictions.

There is no need to rewrite all field-access code to VarHandle: when simple permitted reads/writes suffice, MethodHandle getters/setters remain current and useful APIs. VarHandle is the right choice when the task requires **variable** operations with explicit synchronization or atomic semantics.

## 10. Common Errors and How to Distinguish Them

| Scenario | Typical result/consequence | Fix |
| --- | --- | --- |
| Looking up `int` field **stock** with **long.class** | **NoSuchFieldException** at lookup | Pass **int.class** matching the declaration |
| Looking up an instance field with **findStaticGetter** or a static field with **findGetter** | **IllegalAccessException** due to mismatched access kind | Use the matching instance/static API |
| Using `publicLookup` to find a private field | **IllegalAccessException** | Access via public API or a genuinely authorized Lookup |
| Using an insufficiently privileged Lookup under JPMS | **IllegalAccessException** | Check module exports/opens and Lookup rights |
| Creating a setter for a `final` field | **IllegalAccessException** for a direct setter | Keep immutability; construct a new object |
| Passing method name **getName** to **findGetter** | No such field exists, typically **NoSuchFieldException** | Look up field **name** or invoke the method via **findVirtual** |
| Passing **Integer.class** for a field declared `int` | Wrong field type, typically **NoSuchFieldException** | Use **int.class**, and adapt the handle afterward |
| Calling **invokeExact** with a return type different from the getter's | **WrongMethodTypeException** | Inspect `handle.type()` and cast to the exact type |
| Calling an instance getter with a `null` receiver | **NullPointerException** on field access | Ensure the receiver object is non-null |
| Mutating a field with invariants while bypassing the setter method | Domain state may become invalid | Respect the class's API/validation |
| Handing a private field handle to an untrusted plugin | May leak internal access | Restrict sharing of Lookup/MethodHandle |
| Concurrent updates using **counter = get() + 1** | Non-atomic read-modify-write | Use proper synchronization, VarHandle atomic modes, or concurrency primitives |
| Confusing lookup errors with invocation errors | Catching the wrong exception type, hard to debug | Separate `NoSuchFieldException`/`IllegalAccessException` from `WrongMethodTypeException` and runtime exceptions |

### Reading errors by phase

**At lookup time:**

- **NoSuchFieldException**: no field with the exact name and type was found during the lookup; possibly a typo or changed field type.
- **IllegalAccessException**: the field exists, but permissions, access kind, or finality forbid the requested handle.
- **NullPointerException** may occur if **refc/name/type** arguments are null.

**At invocation time:**

- **WrongMethodTypeException**: call-site signature does not match the handle, especially with **invokeExact**.
- **NullPointerException**: null receiver, or an adapted conversion attempted to unbox null.
- **ClassCastException**: an invalid reference cast during invocation or adapter execution.
- Environment/runtime errors or class-initialization errors can also surface; do not catch every `Throwable` and assume it means "field not found."

## 11. Safe, Testable Application Workflow

When building a mapper or framework that accesses fields from metadata:

1. **Identify the field first**: target class, actual field name, declared type, and whether it is instance or static. Do not guess names from accessor conventions.
2. **Choose a Lookup with valid privileges**: request private access only if module design and caller permissions allow it.
3. **Create the right getter/setter**: use **findGetter/findSetter** or static variants; do not attempt to create setters for `final` fields.
4. **Inspect `handle.type()`** to verify the actual signature, including receiver and primitive/wrapper types.
5. **Cache handles appropriately**: avoid repeating lookups on hot paths; key caches by class/name/type and proper classloader context without inadvertently turning a privileged handle into a public API.
6. **Invoke with exact types**: prefer **invokeExact** when the signature is known, or use controlled adaptation where needed.
7. **Protect domain invariants**: if getter/setter methods enforce validation, do not bypass them with direct field access solely for speed.
8. **Test failure paths as well**: wrong field name/type, denied access, static/instance mismatch, `final`, null receiver, wrong call-site type, and concurrency if data is shared.

### Self-check questions

1. **Does `findGetter(Product.class, "price", BigDecimal.class)` look up `getPrice()` or the `price` field?** → **The `price` field**; to call `getPrice()`, use a **method** lookup.
2. **What arguments and return value does an instance getter for `int count` have?** → Takes the receiver and returns `int`: **(R)int**.
3. **What is the signature of an instance setter for `String name`?** → **(R,String)void**.
4. **Does a static getter accept a receiver?** → No: signature **()T**.
5. **What happens if a field is declared `int` but you request `Long.class`?** → Field type mismatch, **NoSuchFieldException**; not a valid conversion at lookup time.
6. **Can you obtain a getter for a `final` field?** → Yes, if read access is permitted; a normal direct setter is denied.
7. **Can `privateLookupIn` always access every private field in another module?** → No; privileges and module/opens rules must be satisfied.
8. **When is `VarHandle` preferable to getter/setter `MethodHandle`?** → When you need access modes, CAS, or atomic updates on variables.

**Takeaway:** **Lookup.findGetter/findSetter** creates a MethodHandle to read/write a **field** matching exact **Class, name, type, and access rights**. Getter/setter signatures include the receiver for instance fields and omit it for static fields. **MethodHandle.type()** and **invokeExact** enforce call-site type safety; **final**, **private**, module boundaries, and business invariants must still be respected.

**Maintained API references:**

- [Java SE 17 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — specification of `findGetter`, `findSetter`, and static variants.
- [Java SE 26 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — latest reference, access rules, and `unreflectGetter`/`unreflectSetter`.
- [Java SE 26 — MethodHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html) — `invokeExact`, `invoke`, and `MethodType`.
- [Java SE 26 — VarHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes and atomic operations.

# `Field.get()`, `Field.set()`, and Primitive Accessors: Receiver, Value, and Type Conversion Limits

## 1. Lesson objective

In the **Reflection Contracts** chapter of `JAVA_VERSION_JAVA18`, we verify the behavior of `java.lang.reflect.Field` when reading and writing fields. Java 18 changed the internal implementation of core reflection inside the JDK (JEP 416); public contracts regarding receiver, value types, access checks, and type conversions remain essential to understand on modern JDKs.

After this lesson, you will be able to:

- Call `Field.get(Object receiver)` and `Field.set(Object receiver, Object value)` with the proper signatures, including for `static` fields.
- Explain why `get(...)` returns a wrapper when the field is primitive, while `set(...)` performs unboxing and **only** allows appropriate widening conversions.
- Select `getInt`, `getLong`, `setInt`, `setByte`, and other primitive accessors, predicting valid calls versus `IllegalArgumentException`.
- Distinguish receiver errors, value-type errors, JPMS access errors, and restrictions on `final` fields.
- Build verifiable tests with concrete outputs instead of inferring from Java source casts.

**Scope:** Presents only API contracts still applicable on supported JDKs. Does not use internal APIs, access-bypass tricks, or ways of mutating `final` fields that rely on legacy behavior.

## 2. What is `Field` and how do you obtain a `Field` object?

A `Field` describes a member field of a class or interface, including name, type, modifiers, and declaring class. `Field` **does not** hold per-instance values; values are read from the corresponding receiver when an accessor is called.

Example:

```java
class Account {
    public int balance = 100;
    public static String unit = "VND";
}

Account account = new Account();
java.lang.reflect.Field balance =
        Account.class.getDeclaredField("balance");

System.out.println(balance.getName());        // balance
System.out.println(balance.getType());        // int
System.out.println(balance.get(account));     // Integer(100), prints 100
```

Two common ways to locate fields:

- `getDeclaredField("name")` finds a field **declared directly** in the class, regardless of `public`, `private`, or `protected`; it does not automatically grant read/write permission.
- `getField("name")` finds a `public` field (including inherited `public` fields).

`getDeclaredField(...)` and `getField(...)` can throw `NoSuchFieldException`. After obtaining `Field`, access checks and receiver type checks still run when calling `get` or `set`.

## 3. Receiver: which object is read or written?

The two actual signatures are:

```java
Object Field.get(Object obj) throws IllegalArgumentException, IllegalAccessException;
void Field.set(Object obj, Object value)
        throws IllegalArgumentException, IllegalAccessException;
```

`obj` is the **receiver**. For instance fields, the receiver must be an instance of the field's declaring class (or an appropriate subtype). For `static` fields, `obj` is ignored by `Field.get` and `Field.set`; the clearest argument to pass is `null`.

| Target field | Receiver | Outcome |
| --- | --- | --- |
| `Account.balance` — instance `int` | `new Account()` | Valid if access permissions allow. |
| `Account.balance` | `null` | `NullPointerException`. |
| `Account.balance` | `new Object()` | `IllegalArgumentException` because it is not an appropriate instance. |
| `Account.unit` — `static String` | `null` | Valid if access permissions allow. |
| `Account.unit` | Any object | Receiver is ignored by `Field.get`/`set`; still reads/writes the `static` field if access allows. |

Example:

```java
Field unit = Account.class.getDeclaredField("unit");
System.out.println(unit.get(null));       // VND
unit.set(null, "USD");                    // Writes to static field
System.out.println(Account.unit);         // USD
```

**Do not confuse receiver with `value`:** receiver identifies the **instance holding the field**; `value` is the value to write. For example, `balance.set(account, 125)` writes `125` to `account.balance`, where `125` is boxed into `Integer` when passed to the `Object` parameter.

Another point to note: reading or writing a `static` field via reflection can trigger initialization of the declaring class if that class has not yet been initialized. If initialization fails, you may receive `ExceptionInInitializerError`. This is independent of receiver selection rules.

## 4. Contract of `get(Object)`: boxing primitive values

`get(receiver)` has return type `Object`.

- Reference fields such as `String`, `Integer`, or `Object`: returns the stored reference, which may be `null`.
- Primitive fields such as `byte`, `int`, `boolean`, or `double`: the value is **boxed** into its corresponding wrapper (`Byte`, `Integer`, `Boolean`, `Double`, ...).
- `get` does not turn `Byte` into `Integer` just because calling code expects an `int` value.

Example:

```java
class Data {
    public byte small = 7;
    public Integer boxed = 42;
    public String label = null;
}

Data data = new Data();
Field small = Data.class.getDeclaredField("small");
Field boxed = Data.class.getDeclaredField("boxed");
Field label = Data.class.getDeclaredField("label");

Object a = small.get(data);               // Byte
Object b = boxed.get(data);               // Integer
Object c = label.get(data);               // null

System.out.println(a.getClass());         // class java.lang.Byte
System.out.println(b.getClass());         // class java.lang.Integer
System.out.println(c == null);            // true
```

Because `small.get(data)` is a `Byte`, the statement `Integer x = (Integer) small.get(data);` throws `ClassCastException`; reference casting **differs** from primitive widening from `byte` to `int`. If you know the field is `byte` and want an `int` result, use `small.getInt(data)`.

## 5. Primitive getters: reading into a widenable target type

`Field` provides eight primitive getters: `getBoolean`, `getByte`, `getShort`, `getChar`, `getInt`, `getLong`, `getFloat`, `getDouble`.

These methods read the value of a **primitive field** and convert it to the return type via identity or **widening primitive conversion**. There is no narrowing; `boolean` does not convert to numeric types.

The following table lists **readable source field types** for each getter:

| Getter | Accepted primitive field types |
| --- | --- |
| `getBoolean(obj)` | `boolean` |
| `getByte(obj)` | `byte` |
| `getShort(obj)` | `byte`, `short` |
| `getChar(obj)` | `char` |
| `getInt(obj)` | `byte`, `short`, `char`, `int` |
| `getLong(obj)` | `byte`, `short`, `char`, `int`, `long` |
| `getFloat(obj)` | `byte`, `short`, `char`, `int`, `long`, `float` |
| `getDouble(obj)` | `byte`, `short`, `char`, `int`, `long`, `float`, `double` |

For example, if a field has type `char` with value `'A'`, `getInt(receiver)` returns `65`, while `getShort(receiver)` throws `IllegalArgumentException`. A `long` field read via `getDouble` can lose precision, even though widening is valid under the Java contract.

```java
class Values {
    public byte small = 7;
    public char letter = 'A';
    public long large = 9_007_199_254_740_993L;
}

Values v = new Values();
Field small = Values.class.getDeclaredField("small");
Field letter = Values.class.getDeclaredField("letter");
Field large = Values.class.getDeclaredField("large");

System.out.println(small.getInt(v));      // 7
System.out.println(letter.getInt(v));     // 65
System.out.println(large.getLong(v));     // 9007199254740993
System.out.println(large.getDouble(v));   // May round
```

Primitive getters **do not automatically unbox reference fields**. For instance, for a field declared as `Integer`, use `field.get(receiver)` to receive `Integer`; do not call `field.getInt(receiver)` assuming the JDK must unbox the wrapper.

## 6. `set(Object, Object)`: unboxing then widening to the field type

When writing, the conversion direction is **from the `value` argument to the target field type**.

For reference fields, the value must be assignment-compatible (or `null`). For primitive fields, `Field.set(obj, value)` unboxes `value`'s wrapper and checks whether it can convert to the target type via identity or widening primitive conversion.

Example:

```java
class Counter {
    public int count;
    public byte flag;
    public long total;
    public String tag;
}

Counter counter = new Counter();
Field count = Counter.class.getDeclaredField("count");
Field flag = Counter.class.getDeclaredField("flag");
Field total = Counter.class.getDeclaredField("total");
Field tag = Counter.class.getDeclaredField("tag");

count.set(counter, Byte.valueOf((byte) 12));  // byte -> int: valid
total.set(counter, Integer.valueOf(100));     // int -> long: valid
tag.set(counter, null);                      // reference can accept null

// These throw IllegalArgumentException:
// flag.set(counter, Integer.valueOf(1));    // int -> byte: narrowing
// count.set(counter, Long.valueOf(10L));     // long -> int: narrowing
// count.set(counter, null);                  // cannot unbox null
// count.set(counter, "123");                 // String is not a numeric wrapper
```

An integer value that appears to fit, such as `1`, **does not** make narrowing valid. Syntactic exceptions for compile-time constant assignment (e.g., `byte b = 1;`) do not apply as shortcuts to `Field.set`. Reflection checks the actual type of the value at runtime.

For references, `tag.set(counter, "ok")` is valid because `String` is assignable to `String`; `tag.set(counter, new Object())` throws `IllegalArgumentException`. If the field type is `Integer`, `set(receiver, Integer.valueOf(5))` is the clear expression; that does not turn an `Integer` field into a primitive `int` field.

## 7. Primitive setters: valid widening directions

Corresponding to getters, `Field` has eight primitive setters: `setBoolean`, `setByte`, `setShort`, `setChar`, `setInt`, `setLong`, `setFloat`, `setDouble`. Considering the **target primitive field**, this table shows which setters can write to which field types:

| Setter with source value | Accepted target primitive field types |
| --- | --- |
| `setBoolean(obj, boolean)` | `boolean` |
| `setByte(obj, byte)` | `byte`, `short`, `int`, `long`, `float`, `double` |
| `setShort(obj, short)` | `short`, `int`, `long`, `float`, `double` |
| `setChar(obj, char)` | `char`, `int`, `long`, `float`, `double` |
| `setInt(obj, int)` | `int`, `long`, `float`, `double` |
| `setLong(obj, long)` | `long`, `float`, `double` |
| `setFloat(obj, float)` | `float`, `double` |
| `setDouble(obj, double)` | `double` |

The getter and setter tables have **opposite read/write directions**:

- Reading a `byte` field with `getInt` is valid: `byte → int`.
- Writing a `byte` field with `setInt` is invalid: `int → byte`.
- Writing an `int` field with `setByte` is valid: `byte → int`.
- Reading an `int` field with `getByte` is invalid: `int → byte`.

`char` does not widen to `short`, and `short` does not widen to `char`, even though both use 16 bits. `boolean` stands apart from all numeric types.

> **Precision limits:** Widening does not guarantee preserving exact arithmetic precision. Converting a sufficiently large `long` to `float` or `double` can round; choose the right type when data requires full integer precision.

## 8. Standalone demo: verifying receivers and type conversions

Save file `ReflectionFieldContracts.java` as UTF-8:

```java
import java.lang.reflect.Field;

public final class ReflectionFieldContracts {
    static final class Data {
        public byte small = 7;
        public char letter = 'A';
        public int count = 10;
        public long large = 9_007_199_254_740_993L;
        public boolean active = true;
        public Integer boxed = 99;
        public String label = "draft";
        public static long shared = 100L;
        public final int stable = 5;
    }

    @FunctionalInterface
    interface ReflectiveAction {
        void run() throws ReflectiveOperationException;
    }

    static void expectIllegalArgument(
            String title, ReflectiveAction action)
            throws ReflectiveOperationException {
        try {
            action.run();
            throw new AssertionError("Expected IllegalArgumentException: " + title);
        } catch (IllegalArgumentException expected) {
            System.out.println(title + " -> IllegalArgumentException");
        }
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Data data = new Data();

        Field small = Data.class.getDeclaredField("small");
        Field letter = Data.class.getDeclaredField("letter");
        Field count = Data.class.getDeclaredField("count");
        Field large = Data.class.getDeclaredField("large");
        Field boxed = Data.class.getDeclaredField("boxed");
        Field label = Data.class.getDeclaredField("label");
        Field shared = Data.class.getDeclaredField("shared");
        Field stable = Data.class.getDeclaredField("stable");

        System.out.println("get(small) wrapper: "
                + small.get(data).getClass().getSimpleName()); // Byte
        System.out.println("getInt(small): " + small.getInt(data)); // 7
        System.out.println("getInt(letter): " + letter.getInt(data)); // 65

        count.set(data, Byte.valueOf((byte) 12)); // unbox, widen byte -> int
        System.out.println("count after set(Byte): " + count.getInt(data)); // 12
        count.setInt(data, 13);
        System.out.println("count after setInt: " + count.getInt(data)); // 13

        expectIllegalArgument("small.setInt",
                () -> small.setInt(data, 1)); // int -> byte
        expectIllegalArgument("count.set(Long)",
                () -> count.set(data, Long.valueOf(14L))); // long -> int
        expectIllegalArgument("count.set(null)",
                () -> count.set(data, null)); // primitive cannot be null
        expectIllegalArgument("letter.getShort",
                () -> letter.getShort(data)); // char -> short
        expectIllegalArgument("boxed.getInt",
                () -> boxed.getInt(data)); // reference Integer is not int
        expectIllegalArgument("wrong receiver",
                () -> count.get(new Object()));

        try {
            count.get(null);
            throw new AssertionError("Expected NullPointerException");
        } catch (NullPointerException expected) {
            System.out.println("instance receiver null -> NullPointerException");
        }

        shared.setInt(null, 101); // int -> long, receiver null for static
        System.out.println("shared: " + shared.getLong(null)); // 101

        label.set(data, null); // allowed for reference fields
        System.out.println("label is null: " + (label.get(data) == null));

        System.out.println("large.getLong: " + large.getLong(data));
        System.out.println("large.getDouble: " + large.getDouble(data));
        System.out.println("stable (read only): " + stable.getInt(data));
    }
}
```

Compile and run on the JDK you are verifying:

```shell
java -version
javac -version
javac -encoding UTF-8 ReflectionFieldContracts.java
java ReflectionFieldContracts
```

Some **expected** output lines:

```text
get(small) wrapper: Byte
getInt(small): 7
getInt(letter): 65
count after set(Byte): 12
count after setInt: 13
small.setInt -> IllegalArgumentException
count.set(Long) -> IllegalArgumentException
count.set(null) -> IllegalArgumentException
letter.getShort -> IllegalArgumentException
boxed.getInt -> IllegalArgumentException
wrong receiver -> IllegalArgumentException
instance receiver null -> NullPointerException
shared: 101
label is null: true
large.getLong: 9007199254740993
large.getDouble: 9.007199254740992E15
stable (read only): 5
```

This demo intentionally places fields in a nested class and calls from the enclosing class so access is permitted under class/nest rules. The `getDouble` output is an example of valid rounding when widening from `long`; number formatting may vary.

If the program throws `AssertionError` before an expected message, check your JDK, source version, and test assumptions rather than marking the entire lesson verified.

## 9. Exceptions: classifying by cause

| Symptom | Common condition | What to check |
| --- | --- | --- |
| `NullPointerException` | `get(null)` or `set(null, ...)` on an instance field. | Check whether receiver is non-`null`. |
| `IllegalArgumentException` | Receiver incompatible with declaring class; wrong value type; primitive accessor requires narrowing. | Inspect `getDeclaringClass()`, `getType()`, value runtime type, and widening table. |
| `IllegalAccessException` | Access check disallows reading/writing field, or write is forbidden under API limits. | Check visibility, module boundaries, and `final`. |
| `InaccessibleObjectException` | Attempting `setAccessible(true)` while module strong encapsulation forbids it. | Check `opens` declarations/proper access permissions; do not try to bypass. |
| `ExceptionInInitializerError` | Initialization of `static` field's declaring class fails when reflection triggers it. | Inspect static initialization logic. |
| `NoSuchFieldException` | Field not found by name/rules of `getField` or `getDeclaredField`. | Check name, declaring class, and whether the field is inherited. |

Distinguish three commonly confused groups:

1. **Wrong receiver:** `Field` is right, yet `obj` is `null` or not of an appropriate object type.
2. **Wrong data type:** receiver is right, yet Java has no matching identity/widening conversion between source and target types.
3. **Insufficient access permission:** receiver and data type may be right, yet Java/JPMS access rules forbid the operation.

Do not treat every error by calling `setAccessible(true)`: that call does not fix a wrong receiver, does not relax widening rules, and does not make every `final` field writable.

## 10. Checking access permissions on named modules

With JPMS, seeing a class or retrieving `Field` metadata does not mean permission to touch every field. The API distinguishes regular access from **deep reflection** on non-`public` members.

- `exports package.name` exposes `public` types in the package per module access rules.
- `opens package.name to other.module` allows deep reflection from the specified module; scope should be opened narrowly per design needs.
- `trySetAccessible()` returns `true` if reflective access could be enabled for the `Field` object, or `false` when not possible (other API-defined errors may still occur).

Example of application code using metadata in a controlled manner:

```java
Field field = SomeType.class.getDeclaredField("internalCount");
if (field.trySetAccessible()) {
    Object value = field.get(instance);  // Still checks receiver and type.
    System.out.println(value);
} else {
    System.out.println("Package/module does not permit deep reflection");
}
```

This is an **illustrative pattern**, where `SomeType` and `instance` represent the application's actual type/object. When a package resides in another named module, the module maintainer should explicitly configure `opens` as needed; altering `Field` accessibility should not be viewed as a trick to evade module rules.

### `final` fields on modern JDKs

Treat `final` fields as **read-only via reflection** in normal application code. Reflective write access to `final` is conditional and increasingly restricted on modern JDKs, especially for `static final`, record `final` fields, or hidden classes. Do not rely on `setAccessible(true)` to mutate `final`: JDK configurations and invariant-preservation constraints can block the operation, and newer JDKs may issue warnings or further restrictions.

If state changes are needed in an application, design setter APIs, construct new objects, or use supported initialization/serialization mechanisms instead of overwriting invariants via reflection.

## 11. Building a contract-based test matrix yourself

A reflection test should clearly state **source/target field type**, **accessor type**, **receiver**, and **expected outcome**. Example:

| Field | Operation | Expected | Reason |
| --- | --- | --- | --- |
| `byte small` | `getInt(obj)` | Succeeds | Widening `byte → int`. |
| `byte small` | `setInt(obj, 3)` | `IllegalArgumentException` | Narrowing `int → byte`. |
| `int count` | `set(obj, Byte.valueOf((byte) 3))` | Succeeds | Unboxing then widening `byte → int`. |
| `int count` | `set(obj, Long.valueOf(3L))` | `IllegalArgumentException` | Narrowing `long → int`. |
| `char letter` | `getInt(obj)` | Succeeds | Widening `char → int`. |
| `char letter` | `getShort(obj)` | `IllegalArgumentException` | No `char → short` widening. |
| `boolean active` | `getInt(obj)` | `IllegalArgumentException` | `boolean` does not convert to numbers. |
| `Integer boxed` | `getInt(obj)` | `IllegalArgumentException` | Primitive getter requires appropriate primitive field. |
| `String label` | `set(obj, null)` | Succeeds | References can accept `null`. |
| `static long shared` | `getLong(null)` | Succeeds | Static field needs no instance receiver. |
| `int count` | `get(null)` | `NullPointerException` | Instance field missing receiver. |

You can add `getFloat`/`getDouble` tests for large `long` values to demonstrate valid widening conversions even when results may round. When verifying across multiple JDKs, record `java -version` and compare only behavior guaranteed by the API contract.

## 12. Self-check questions

**Q1.** Does `Field.get(obj)` on a `byte` field return `int` because Java normally promotes small numeric types in expressions?

**Answer:** No. It returns `Byte` because the field type is `byte`. To read as `int`, use `getInt(obj)` with valid widening.

**Q2.** Why does `field.set(obj, 1)` not necessarily write to a `byte` field, even though `byte value = 1;` compiles?

**Answer:** The expression `1` is boxed into `Integer` when passed to the `Object` parameter. Reflection does not apply the special compile-time narrowing rule for integer constants; `int → byte` is not widening. You can pass `Byte.valueOf((byte) 1)` or use `setByte`.

**Q3.** Why is `getLong(obj)` valid on an `int` field while `setLong(obj, 123L)` is not?

**Answer:** The getter converts from the field's `int` type to return type `long` (widening), whereas the setter must convert from argument `long` to target field `int` (narrowing).

**Q4.** For an instance field, do `receiver == null` and a wrong-class receiver throw the same exception?

**Answer:** No. A `null` instance receiver causes `NullPointerException`; a receiver of an incompatible type causes `IllegalArgumentException`.

**Q5.** Does succeeding with `getDeclaredField(...)` alone allow reading a `private` field of another named module?

**Answer:** No. Retrieving metadata and permission to access the value are two different things; visibility, `exports`/`opens`, and JPMS rules still apply.

## References

- Java SE API — `java.lang.reflect.Field`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html
- Java SE API — `java.lang.reflect.AccessibleObject`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html
- Java Language Specification — Widening Primitive Conversion: https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.2
- OpenJDK JEP 416 — *Reimplement Core Reflection with Method Handles*: https://openjdk.org/jeps/416

The Java SE 25 links are reference docs for modern APIs; when testing, cross-check against the documentation matching the **exact JDK version you are running**.

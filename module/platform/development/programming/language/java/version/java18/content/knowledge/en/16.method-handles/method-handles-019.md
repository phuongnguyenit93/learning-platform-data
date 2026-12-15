# Practicing the Static, Virtual, Constructor, and Field Invocation Matrix with Type and Result Verification

> **Chapter:** MethodHandle  
> **Module:** JAVA_VERSION_JAVA18 — practicing verification of `MethodHandle` API contracts and behavior on the target JDK. Java 18 introduced JEP 416 to reimplement Core Reflection on top of Method Handles; the `java.lang.invoke` APIs in this lesson remain supported on modern JDKs.  
> **Goal:** Create all seven handle kinds using `MethodHandles.Lookup`, inspect actual `MethodType`s, invoke with `invokeExact`, verify state/results, and diagnose type mismatches, missing members, or insufficient access privileges.

## 1. What Is a MethodHandle and Why Verify Its Type?

A `MethodHandle` is a typed object representing an invocable operation: a static method, an instance (virtual) method, a constructor, a field read, or a field write. Every handle has a `MethodType` consisting of **parameter types in exact order** and a **return type**.

Unlike `java.lang.reflect.Method.invoke(Object, Object...)`, which takes arguments as an `Object[]` and has its own boxing/dispatch mechanism, `MethodHandle.invokeExact(...)` requires the **invocation type at the call site** to match `handle.type()` identically—including the return type expected by the source expression.

Therefore, when testing a handle, verify **two aspects**:

1. **Type:** `handle.type()` matches the expected signature.
2. **Behavior:** the return value, object state, or field changed as expected.

Seeing a handle constructed successfully is not enough to prove the call site is typed properly. Conversely, checking only printed output without verifying types easily masks distinctions among receivers, constructors, and setters.

## 2. Two Kinds of Signatures: Lookup Type vs. Returned Handle Type

In `MethodHandles.Lookup`, the `MethodType` parameter passed to `findStatic`, `findVirtual`, and `findConstructor` describes the **member to locate**. The returned `MethodHandle.type()` may differ because the API prepends a receiver or turns a constructor into a factory.

Suppose class `Account` declares:

~~~java
public static int triple(int value) { return value * 3; }
public int add(int delta) { points += delta; return points; }
public Account(String id, int points) { ... }
public int points;
public static int threshold;
~~~

Matrix:

| Operation | Lookup | Type Used at Lookup | Returned Handle Type |
| --- | --- | --- | --- |
| Static method | `findStatic(Account.class, "triple", …)` | `(int)int` | `(int)int` |
| Virtual method | `findVirtual(Account.class, "add", …)` | `(int)int` | `(Account,int)int` |
| Constructor | `findConstructor(Account.class, …)` | `(String,int)void` | `(String,int)Account` |
| Read instance field | `findGetter(Account.class, "points", int.class)` | Field type: `int.class` | `(Account)int` |
| Write instance field | `findSetter(Account.class, "points", int.class)` | Field type: `int.class` | `(Account,int)void` |
| Read static field | `findStaticGetter(Account.class, "threshold", int.class)` | Field type: `int.class` | `()int` |
| Write static field | `findStaticSetter(Account.class, "threshold", int.class)` | Field type: `int.class` | `(int)void` |

The notation `(A,B)R` means a handle accepting arguments of types `A` and `B` and returning `R`. `()int` takes no parameters. `void` is a return type, not a value castable to `Object`.

**Three rules worth remembering:**

- `findVirtual`: do **not** include the receiver in the lookup `MethodType`; when invoking the handle, you **must** pass the receiver first.
- `findConstructor`: use return type `void.class` during lookup; when invoking the handle, the result is an instance of the instantiated class.
- `findGetter`/`findSetter` and static variants: the third argument is the **field type** (`Class<?>`), not a `MethodType`.

## 3. Preparing the Lookup and Example Classes

Before jumping into the full lab, recall that `Lookup` governs access privileges:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

`lookup()` creates a lookup object bound to the caller class's context. Access permissions are checked **when creating the `MethodHandle`**, not re-checked on every handle invocation. In this example, the practice members are `public` and declared in easily accessible nested classes; no `setAccessible(true)` or JVM module-opening flags are needed.

When working with another library or module, lookup can fail due to visibility or module boundaries. `publicLookup()` uses only appropriate public privileges; `privateLookupIn(...)` requires corresponding access/module conditions. Never use internal JDK tricks to bypass access checks.

## 4. Static Method: No Receiver

Target:

~~~java
public static int triple(int value) {
    return value * 3;
}
~~~

Look up handle:

~~~java
MethodHandle triple = lookup.findStatic(
        Account.class,
        "triple",
        MethodType.methodType(int.class, int.class));
~~~

Types:

~~~text
lookup MethodType: (int)int
handle.type():     (int)int
~~~

Exact invocation:

~~~java
int result = (int) triple.invokeExact(7);
// result == 21
~~~

Do not pass an `Account` instance before `7`. For static methods, no receiver exists in the handle's parameter list.

## 5. Virtual Method: Receiver Added to the Handle

Target:

~~~java
public int add(int delta) {
    points += delta;
    return points;
}
~~~

Look up handle:

~~~java
MethodHandle add = lookup.findVirtual(
        Account.class,
        "add",
        MethodType.methodType(int.class, int.class));
~~~

Actual types:

~~~text
lookup MethodType: (int)int
handle.type():     (Account,int)int
~~~

Exact invocation:

~~~java
Account account = new Account("A", 10);
int result = (int) add.invokeExact(account, 5);
// result == 15; account.points == 15
~~~

The `account` receiver in the first position is mandatory. If the handle points to an overridable virtual method, invoking it on a subclass receiver dispatches to the implementation matching the **runtime type of the receiver**, just like standard Java virtual dispatch.

For example, if `BonusAccount` overrides `add(int)` to double `delta` before calling `super.add(delta * 2)`, then:

~~~java
Account account = new BonusAccount("B", 10);
int result = (int) add.invokeExact(account, 3);
// result == 16: BonusAccount's implementation executes.
~~~

The static type at the call site remains `Account` because the handle expects `(Account,int)int`. Do not write `add.invokeExact((BonusAccount) account, 3)` without adapting the handle: `invokeExact` sees receiver type `BonusAccount` at the call site, mismatching `Account` in `handle.type()`.

## 6. Constructor: Lookup with void, Invocation Returns Object

Target:

~~~java
public Account(String id, int points) {
    this.id = id;
    this.points = points;
}
~~~

Look up handle:

~~~java
MethodHandle create = lookup.findConstructor(
        Account.class,
        MethodType.methodType(void.class, String.class, int.class));
~~~

Compare the two types:

~~~text
lookup MethodType: (String,int)void
handle.type():     (String,int)Account
~~~

`void` in the lookup argument describes the JVM constructor descriptor; the returned handle acts as a factory returning the new object.

~~~java
Account account = (Account) create.invokeExact("A", 10);
// account.id() == "A"; account.points == 10
~~~

Do not call `findConstructor` with `MethodType.methodType(Account.class, String.class, int.class)`: the return type passed to the lookup factory must be `void.class`.

## 7. Fields: Reading and Writing Instance/Static with Exact Types

### 7.1. Instance getter

~~~java
MethodHandle getPoints =
        lookup.findGetter(Account.class, "points", int.class);

// type: (Account)int
int points = (int) getPoints.invokeExact(account);
~~~

The receiver is the sole parameter, and the return value has the field's type.

### 7.2. Instance setter

~~~java
MethodHandle setPoints =
        lookup.findSetter(Account.class, "points", int.class);

// type: (Account,int)void
setPoints.invokeExact(account, 25);
~~~

A setter requires the receiver and the new value. `invokeExact` in the statement above has **return type `void`**. Do not write `Object ignored = setPoints.invokeExact(account, 25)`: then the call site requests return type `Object`, mismatching the handle's `void`.

### 7.3. Static getter and static setter

~~~java
MethodHandle getThreshold =
        lookup.findStaticGetter(Account.class, "threshold", int.class);
MethodHandle setThreshold =
        lookup.findStaticSetter(Account.class, "threshold", int.class);

// Getter: ()int — no receiver.
int before = (int) getThreshold.invokeExact();

// Setter: (int)void — no receiver.
setThreshold.invokeExact(90);
int current = (int) getThreshold.invokeExact(); // 90

// Restore shared state after test.
setThreshold.invokeExact(before);
~~~

For static fields, pass no receiver. If a field is `final`, `findSetter` or `findStaticSetter` is normally rejected with `IllegalAccessException`: Java forbids writing final fields through these factories. When atomic or concurrent operations on mutable fields are needed, look at `VarHandle` instead of relying on getter/setter handles.

## 8. Complete Example: Type Matrix and Assertions

Save the code below into `HandleMatrixDemo.java`. Every member and scenario uses APIs available on Java 18 and modern JDKs; no external libraries are needed.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class HandleMatrixDemo {
    public static class Account {
        private final String id;
        public int points;
        public static int threshold = 40;

        public Account(String id, int points) {
            this.id = id;
            this.points = points;
        }

        public String id() {
            return id;
        }

        public static int triple(int value) {
            return value * 3;
        }

        public int add(int delta) {
            points += delta;
            return points;
        }

        public void fail() {
            throw new IllegalStateException("Error from target method");
        }
    }

    public static final class BonusAccount extends Account {
        public BonusAccount(String id, int points) {
            super(id, points);
        }

        @Override
        public int add(int delta) {
            return super.add(delta * 2);
        }
    }

    private static void checkType(
            String label, MethodHandle handle, MethodType expected) {
        if (!handle.type().equals(expected)) {
            throw new AssertionError(label + ": expected "
                    + expected + ", got " + handle.type());
        }
        System.out.println(label + " type = " + handle.type());
    }

    private static void check(String label, int expected, int actual) {
        if (expected != actual) {
            throw new AssertionError(label + ": expected "
                    + expected + ", got " + actual);
        }
        System.out.println(label + " = " + actual);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // 1. Static: (int)int.
        MethodHandle triple = lookup.findStatic(
                Account.class,
                "triple",
                MethodType.methodType(int.class, int.class));
        checkType("static", triple,
                MethodType.methodType(int.class, int.class));
        check("static result", 21, (int) triple.invokeExact(7));

        // 2. Constructor: lookup (String,int)void;
        //    actual handle has type (String,int)Account.
        MethodHandle create = lookup.findConstructor(
                Account.class,
                MethodType.methodType(
                        void.class, String.class, int.class));
        checkType("constructor", create,
                MethodType.methodType(
                        Account.class, String.class, int.class));
        Account account = (Account) create.invokeExact("A", 10);
        if (!account.id().equals("A")) {
            throw new AssertionError("Constructor did not set id properly");
        }
        check("constructor state", 10, account.points);

        // 3. Virtual: lookup (int)int;
        //    actual handle has type (Account,int)int.
        MethodHandle add = lookup.findVirtual(
                Account.class, "add",
                MethodType.methodType(int.class, int.class));
        checkType("virtual", add,
                MethodType.methodType(
                        int.class, Account.class, int.class));
        check("virtual result", 15, (int) add.invokeExact(account, 5));

        // 4. Instance getter: (Account)int.
        MethodHandle getPoints = lookup.findGetter(
                Account.class, "points", int.class);
        checkType("instance getter", getPoints,
                MethodType.methodType(int.class, Account.class));
        check("instance getter result", 15,
                (int) getPoints.invokeExact(account));

        // 5. Instance setter: (Account,int)void.
        MethodHandle setPoints = lookup.findSetter(
                Account.class, "points", int.class);
        checkType("instance setter", setPoints,
                MethodType.methodType(
                        void.class, Account.class, int.class));
        setPoints.invokeExact(account, 25);
        check("instance setter state", 25,
                (int) getPoints.invokeExact(account));

        // 6-7. Static field getter ()int and setter (int)void.
        MethodHandle getThreshold = lookup.findStaticGetter(
                Account.class, "threshold", int.class);
        MethodHandle setThreshold = lookup.findStaticSetter(
                Account.class, "threshold", int.class);
        checkType("static getter", getThreshold,
                MethodType.methodType(int.class));
        checkType("static setter", setThreshold,
                MethodType.methodType(void.class, int.class));

        int oldThreshold = (int) getThreshold.invokeExact();
        try {
            setThreshold.invokeExact(90);
            check("static setter state", 90,
                    (int) getThreshold.invokeExact());
        } finally {
            setThreshold.invokeExact(oldThreshold);
        }

        // Virtual dispatch: receiver has runtime type BonusAccount,
        // yet static type at invokeExact remains Account.
        Account bonus = new BonusAccount("B", 10);
        check("virtual override", 16,
                (int) add.invokeExact(bonus, 3));

        // invokeExact must match return type too.
        try {
            long wrongReturnType = (long) triple.invokeExact(7);
            throw new AssertionError(
                    "Expected WrongMethodTypeException, got "
                            + wrongReturnType);
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong return type: WrongMethodTypeException");
        }

        // invoke can apply permitted asType conversions:
        // returned int widens to long.
        long adapted = (long) triple.invoke(7);
        if (adapted != 21L) {
            throw new AssertionError("invoke adaptation incorrect");
        }
        System.out.println("invoke adapted result = " + adapted);

        // Wrong name/descriptor is caught at lookup time.
        try {
            lookup.findStatic(
                    Account.class, "triple",
                    MethodType.methodType(int.class, long.class));
            throw new AssertionError("Expected NoSuchMethodException");
        } catch (NoSuchMethodException expected) {
            System.out.println("wrong lookup method: NoSuchMethodException");
        }

        try {
            lookup.findGetter(Account.class, "missing", int.class);
            throw new AssertionError("Expected NoSuchFieldException");
        } catch (NoSuchFieldException expected) {
            System.out.println("missing field: NoSuchFieldException");
        }

        // final field can be read with permission, yet cannot obtain
        // a setter via findSetter.
        try {
            lookup.findSetter(Account.class, "id", String.class);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("final field setter: IllegalAccessException");
        }

        // Exception from target method propagates directly; not wrapped
        // in InvocationTargetException like Method.invoke().
        MethodHandle fail = lookup.findVirtual(
                Account.class, "fail",
                MethodType.methodType(void.class));
        checkType("fail", fail,
                MethodType.methodType(void.class, Account.class));
        try {
            fail.invokeExact(account);
            throw new AssertionError("Expected IllegalStateException");
        } catch (IllegalStateException expected) {
            System.out.println("target failure: IllegalStateException");
        }

        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Compile and run:

~~~bash
javac HandleMatrixDemo.java
java HandleMatrixDemo
~~~

Key output lines:

~~~text
static type = (int)int
static result = 21
constructor type = (String,int)Account
constructor state = 10
virtual type = (Account,int)int
virtual result = 15
instance getter type = (Account)int
instance getter result = 15
instance setter type = (Account,int)void
instance setter state = 25
static getter type = ()int
static setter type = (int)void
static setter state = 90
virtual override = 16
wrong return type: WrongMethodTypeException
invoke adapted result = 21
wrong lookup method: NoSuchMethodException
missing field: NoSuchFieldException
final field setter: IllegalAccessException
fail type = (Account)void
target failure: IllegalStateException
ALL CHECKS PASSED
~~~

The type formatting shown by `MethodType.toString()` may shorten class names depending on display conventions; the standard check in code is `handle.type().equals(expected)`. If any comparison fails, the program throws `AssertionError` instead of printing plausible-looking output.

## 9. invokeExact, invoke, and asType: When to Use Each?

| API | Call-Site Type Requirement | When to Use |
| --- | --- | --- |
| `invokeExact(...)` | **Exact match** of parameter types and return type against `handle.type()`. | Code knows the signature upfront and wants strict/predictable typed call sites. |
| `invoke(...)` | Permits conversions compatible with `MethodHandle.asType`. | Call site needs supported boxing, unboxing, primitive widening, or reference casts. |
| `asType(MethodType)` | Creates a handle adapted to the new type if conversions are permitted. | Want to normalize a handle's type **once** before invoking on a hot path. |

Example where `invokeExact` fails **solely due to return type**:

~~~java
MethodHandle mh = lookup.findStatic(
        Account.class, "triple", MethodType.methodType(int.class, int.class));

// Exact:
int ok = (int) mh.invokeExact(7);

// Wrong: call site expects long return, while handle returns int.
long wrong = (long) mh.invokeExact(7); // WrongMethodTypeException
~~~

In the same scenario, `invoke` can widen `int -> long`:

~~~java
long value = (long) mh.invoke(7); // 21L
~~~

Or convert the handle beforehand:

~~~java
MethodHandle toLong = mh.asType(
        MethodType.methodType(long.class, int.class));
long value = (long) toLong.invokeExact(7); // 21L
~~~

Not every conversion is permitted. `invoke` does not fix wrong argument counts or turn an instance method into static; type errors still trigger `WrongMethodTypeException` or conversion cast failures.

## 10. Error Matrix and Classification

| Case | Stage | Typical Error | How to Handle |
| --- | --- | --- | --- |
| Look up nonexistent static method or wrong descriptor | Lookup | `NoSuchMethodException` | Check name, return type, and every parameter in `MethodType`. |
| Look up constructor with wrong parameters | Lookup | `NoSuchMethodException` | Use `MethodType` with `void` return type and exact constructor parameters. |
| Look up field with wrong name or wrong type | Lookup | `NoSuchFieldException` | `findGetter`/`findSetter` use exact field name and `Class<?>`. |
| Member inaccessible | Lookup | `IllegalAccessException` | Check Lookup privileges, visibility, module exports/opens per API. |
| Create setter for final field | Lookup | `IllegalAccessException` | Use setters only for mutable fields; preserve immutability. |
| Wrong argument count in invokeExact | Call site | `WrongMethodTypeException` | Compare `handle.type()` with symbolic call-site type. |
| Wrong return type, including `void` setter | Call site | `WrongMethodTypeException` | Keep setter as void statement; cast getter/method return to exact type. |
| Null receiver for instance member | Invocation | `NullPointerException` | Pass a valid receiver. |
| Target method throws an exception | Target | The target method's own exception | Inspect original exception; `MethodHandle` does not wrap in `InvocationTargetException`. |

With `Method.invoke`, errors from the target method are typically wrapped in `InvocationTargetException`. With `MethodHandle`, throwables from the target propagate directly, so the two APIs observe exceptions differently.

## 11. Using bindTo for Fixed Receivers

When an application repeatedly invokes the same instance, you can bind the receiver to a virtual handle:

~~~java
MethodHandle unbound = lookup.findVirtual(
        Account.class, "add",
        MethodType.methodType(int.class, int.class));
// unbound.type(): (Account,int)int

Account account = new Account("bound", 5);
MethodHandle bound = unbound.bindTo(account);
// bound.type(): (int)int

int result = (int) bound.invokeExact(3); // 8
~~~

`bindTo` removes the receiver from the handle's parameter list without changing the target implementation or cloning the object. This fits workloads where a fixed receiver is meaningful; avoid it for registries swapping receivers on every request if creating new handles outweighs the benefit.

## 12. Verification Practices on Modern JDKs

1. **Read the type right after lookup:** print `System.out.println(handle.type())` or assert `MethodType.equals()`.
2. **Distinguish lookup signature from handle signature:** especially for virtual methods and constructors.
3. **Remember the receiver:** static methods and static fields need none; virtual methods and instance fields require one.
4. **Verify both return values and side effects:** setters return `void`, so read the field afterward to confirm writes.
5. **Use exact static types at call sites:** `invokeExact` does not widen parameter or return types automatically.
6. **Restore shared static state:** avoid polluting subsequent test cases.
7. **Pick a Lookup with least-necessary privileges:** access checks run at handle creation; avoid opening private APIs needlessly.
8. **Never claim "faster than reflection" unconditionally:** benchmark with realistic call-site shapes and target counts when performance matters.
9. **If field operations require atomicity:** look at `VarHandle`; getter/setter handles do not make `read-modify-write` atomic.
10. **Separate JEP 416 from API features:** JEP 416 changed Core Reflection's implementation in Java 18 without changing the meaning of these lookup/invoke examples.

## 13. Practice Exercises

**Exercise 1 — Type matrix.** Write down `handle.type()` for all seven handles before running `HandleMatrixDemo`. Compare the lookup-type and handle-type columns, explaining why constructor and virtual types differ.

**Exercise 2 — Return type casting.** Change `(int) triple.invokeExact(7)` to `(long) triple.invokeExact(7)` to observe `WrongMethodTypeException`. Then try `invoke` and `asType` with a `long` return.

**Exercise 3 — Virtual override.** Add a subclass overriding `add(int)` with different behavior. Invoke through the same handle looked up on `Account.class` with a subclass receiver and verify dispatch follows runtime type.

**Exercise 4 — Fields.** Add an instance field `String note` and a static field `long requests` (non-final). Predict and verify handle types: `(Account)String`, `(Account,String)void`, `()long`, `(long)void`. Use a `long` literal like `5L` at the setter call site.

**Exercise 5 — Access and errors.** Try looking up a nonexistent method name, a field with the wrong type, and a setter on a final field. Classify `NoSuchMethodException`, `NoSuchFieldException`, and `IllegalAccessException`. Propagate an exception out of a target method through a handle and compare with `Method.invoke`.

## 14. Self-Check Questions

1. What components does `MethodHandle.type()` report?
2. Why does `findVirtual` omit the receiver from its input `MethodType`, yet the returned handle adds the receiver?
3. Does `findStatic` add a receiver to the handle's type?
4. Why does `findConstructor` take return type `void` while the handle returns an object?
5. How does `findGetter` differ from `findStaticGetter` in parameter count?
6. What return type do `findSetter` and `findStaticSetter` handles have?
7. Should you cast the return to `Object` for a setter when calling `invokeExact`?
8. Does `WrongMethodTypeException` belong to the lookup stage or the invocation stage?
9. Why can a static receiver type `BonusAccount` cause `invokeExact` to fail when the handle expects `Account`?
10. Why can an overridden method be invoked through a handle looked up on the superclass?
11. Why can't you create a normal setter handle for a `final` field?
12. How does `MethodHandle.invoke` differ from `invokeExact` in type conversion capability?
13. How does an exception from a target method propagate out of a `MethodHandle`?
14. How does `bindTo` change a `MethodType`?

## Official References

- [Oracle JDK 18 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findStatic`, `findVirtual`, `findConstructor`, and getter/setter factories; access rights and handle types.
- [Oracle JDK 18 — `MethodHandle`](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandle.html): `type()`, `invokeExact`, `invoke`, `asType`, `bindTo`, and type errors.
- [Oracle JDK 26 — `MethodHandle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): confirms signature-polymorphic invocation contracts remain supported on modern JDKs.
- [Oracle JDK 26 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): checking access rules and current lookup APIs.
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context, distinguishing Core Reflection implementation changes from MethodHandle API contracts.

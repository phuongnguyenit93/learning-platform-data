# WrongMethodTypeException, ClassCastException, and NullPointerException: Distinguishing Structural Errors from Value Errors

> **Scope:** This lesson belongs to the **MethodHandle** chapter of the `JAVA_VERSION_JAVA18` module. Since Java 18, JEP 416 reimplemented core reflection on top of method handles, yet `java.lang.invoke.MethodHandle` was already a public API and continues to apply on modern JDKs. This lesson focuses on `MethodHandle.type()`, `invokeExact`, `invoke`, and `asType` to distinguish **structural signature errors** (`WrongMethodTypeException`), **runtime object type errors** (`ClassCastException`), and **null value errors** (`NullPointerException`). Examples use only officially supported Java APIs, without relying on JIT internals or internal APIs.

## 1. Why Are These Three Exceptions Easily Confused?

When invoking a method via `MethodHandle`, at least three distinct pieces of information are involved:

1. **Handle type:** A fixed `MethodType`, including return type and parameter type list. Readable via `handle.type()`.
2. **Call-site type:** The invocation type determined by compiler/JVM from argument expressions and the result type context where `invokeExact` or `invoke` is called.
3. **Runtime value:** The actual object or primitive passed; for references, this may be `null` or an instance of a concrete class.

Two lines of code can both pass `"Java"` to a handle accepting `String`, yet behave differently when the **static type at the call site** differs:

~~~java
String text = "Java";
Object sameText = text;

// Assume length has type (String)int:
int a = (int) length.invokeExact(text);      // Valid.
int b = (int) length.invokeExact(sameText);  // WrongMethodTypeException.
~~~

On the second line, the runtime value is still `String`. The error occurs because the call site demands signature `(Object)int`, whereas the handle has signature `(String)int`. `invokeExact` never converts reference types based on runtime values.

With `invoke`, the JDK can adapt types between the call site and the handle:

~~~java
int c = (int) length.invoke(sameText); // Valid: runtime Object is String.
~~~

Yet this adaptation **does not mean** any value can convert:

~~~java
Object other = Integer.valueOf(10);
int d = (int) length.invoke(other); // ClassCastException when casting to String.
~~~

Diagnostic diagram:

~~~text
               Invoke MethodHandle
                      |
                      v
         Are call-site and handle signatures
                 compatible?
               /                 \
             No                  Yes
              |                   |
              v                   v
  WrongMethodTypeException   Convert arguments / receiver
                                  |
                        +---------+---------+
                        |                   |
                 Wrong runtime class   Unusable null value
                        |                   |
                        v                   v
               ClassCastException    NullPointerException
                                            |
                                            v
                          (or target code itself dereferences null)
~~~

This diagram is a general diagnostic model, **not a mandatory ordering** for every adapter. The exact exception depends on the invocation method, signature, adapter chain, and target code.

## 2. Reading `MethodType` Properly Before Invoking

A `MethodHandle` has a type described by `MethodType`:

~~~java
MethodHandle length = MethodHandles.lookup().findVirtual(
        String.class,
        "length",
        MethodType.methodType(int.class)
);
System.out.println(length.type()); // (String)int
~~~

`findVirtual` takes the target method's `MethodType` **without listing the receiver** (here `String.length()` declares no parameters). The resolved handle has receiver `String` as its first parameter because calling an instance method needs a target object. Hence `length.type()` is `(String)int`.

For a static method, the handle has no added receiver:

~~~java
MethodHandle parse = MethodHandles.lookup().findStatic(
        Integer.class,
        "parseInt",
        MethodType.methodType(int.class, String.class)
);
System.out.println(parse.type()); // (String)int
~~~

Even though both handles have type `(String)int`, `length` invokes `String.length()` whereas `parse` invokes `Integer.parseInt(String)`. The type describes only the invocation shape; it does not prove the **semantics** of the method.

| Check | API | Question Answered |
|---|---|---|
| Full type | `handle.type()` | What parameters does the handle expect and what does it return? |
| Parameter count | `handle.type().parameterCount()` | How many arguments must the call site supply? |
| Parameter type at index `i` | `handle.type().parameterType(i)` | Is position `i` `String`, `int`, or something else? |
| Return type | `handle.type().returnType()` | What result type must the call site expect? |
| Build expected signature | `MethodType.methodType(...)` | Does the handle match the desired structural contract? |

Example validating type before selecting an invocation strategy:

~~~java
MethodType expected = MethodType.methodType(
        int.class, String.class
);
if (!length.type().equals(expected)) {
    throw new IllegalArgumentException(
            "Unexpected handle type: " + length.type());
}
~~~

Structural errors can be caught early when creating or adapting handles; you do not have to wait until `invokeExact` fails.

## 3. `WrongMethodTypeException`: Incompatible Invocation Structure

`java.lang.invoke.WrongMethodTypeException` is a **method type / signature** error. It does not mean an argument passed at runtime has invalid content or belongs to the wrong runtime class.

### 3.1. `invokeExact` requires exact match of both parameters and return type

`MethodHandle.invokeExact` is a *signature-polymorphic* method. The compiler builds the **call-site descriptor** from the static type of each argument and the result usage context; the JVM requires this descriptor to match `handle.type()` identically.

Example with a `(String)int` handle:

~~~java
String message = "Java";
int ok = (int) length.invokeExact(message); // Right: (String)int.

Object messageAsObject = message;
int wrongArgument =
        (int) length.invokeExact(messageAsObject);
        // WrongMethodTypeException: call site (Object)int.
~~~

Changing the variable's **static** type to `Object` is enough to break the signature match, even though the value is still `String`. Once you know the actual type and have checked it appropriately, express the right call site:

~~~java
int fixed = (int) length.invokeExact((String) messageAsObject);
~~~

The `(String) messageAsObject` cast is a **Java cast at the call site**, evaluated before calling `invokeExact`. If the runtime object is an `Integer`, that cast itself throws `ClassCastException`; this is not `invokeExact` converting values.

**The return type is also part of the signature.** These two calls are not equivalent:

~~~java
int n = (int) length.invokeExact("Java");    // Right: returns int.
long m = (long) length.invokeExact("Java");  // WrongMethodTypeException.
~~~

On the second line, the return type requested at the call site is `long`. `invokeExact` does not widen the return type from `int` to `long`. When needed, receive the exact `int` and widen in Java:

~~~java
int raw = (int) length.invokeExact("Java");
long widened = raw; // Java performs int -> long after the call.
~~~

Similarly, using `length.invokeExact("Java");` as a statement discarding the result produces a call site with `void` return type, mismatching the handle's `int` and throwing `WrongMethodTypeException`.

### 3.2. `invoke` adapts types, yet is not arbitrary conversion

`MethodHandle.invoke` is also signature-polymorphic, yet allows transformations equivalent to `asType` adaptation between the call site and the handle.

~~~java
Object candidate = "Java";
int n = (int) length.invoke(candidate);  // Object -> String: valid.
~~~

Because a reference conversion from `Object` to `String` can be performed with a runtime cast, the JVM can build an adapter for call site `(Object)int`. If the runtime object is a `String`, the call succeeds; if it is an `Integer`, the adapter throws `ClassCastException`.

Conversely, if no conversion between the two **signature types** can be established under `asType` rules, `invoke` also throws `WrongMethodTypeException`, even before examining values.

Concrete example of unadaptable types:

~~~java
MethodHandle identityInt = MethodHandles.identity(int.class);
// type: (int)int.

try {
    MethodHandle bad = identityInt.asType(
            MethodType.methodType(boolean.class, int.class));
    throw new AssertionError("Expected WrongMethodTypeException");
} catch (WrongMethodTypeException expected) {
    System.out.println("Cannot adapt int return to boolean");
}
~~~

To turn `(int)int` into `(int)boolean`, the adapter would have to convert a primitive `int` result into `boolean`; `asType` does not support that conversion. Creating the adapter fails structurally.

### 3.3. How to fix `WrongMethodTypeException`

- Print `handle.type()` and compare static types of arguments at the call site.
- Check the **requested return type**, including standalone statement calls.
- With `invokeExact`, cast the result explicitly and ensure every parameter type matches.
- If a conversion supported by the Java MethodHandle API is intentionally desired, use `invoke` or build an explicit adapter with `asType`.
- Do not "fix" it by catching the exception and casting objects outside while the call site itself still has the wrong signature.
- If the signature comes from `findVirtual` or `findStatic`, distinguish whether a receiver appears in `MethodHandle.type()`.

## 4. `ClassCastException`: Adapter Converts Reference, Yet Value Is Wrong Class

`ClassCastException` typically indicates a **reference cast** that is structurally allowed yet fails on a concrete runtime object.

Example:

~~~java
MethodHandle length = MethodHandles.lookup().findVirtual(
        String.class, "length",
        MethodType.methodType(int.class)
);

Object value = Integer.valueOf(2026);
int n = (int) length.invoke(value); // ClassCastException.
~~~

The `invoke` call site uses `Object` while the handle expects `String`. Reference conversion `Object → String` is a cast that can be attempted, so it is not a `WrongMethodTypeException`. When inspecting the runtime object, `Integer` is not a `String` and the cast fails.

### 4.1. Building an adapter with `asType` and verifying the difference

~~~java
MethodHandle adapted = length.asType(
        MethodType.methodType(int.class, Object.class)
);
System.out.println(adapted.type()); // (Object)int.

int ok = (int) adapted.invokeExact((Object) "Java"); // 4.

Object wrongValue = Integer.valueOf(7);
int wrong = (int) adapted.invokeExact(wrongValue);
// ClassCastException when adapter casts Object -> String.
~~~

Here **`invokeExact` is still called with the exact `(Object)int` signature** of the adapter. The `ClassCastException` happens inside the **adapter**, because the actual value is not a `String`. This proves that `invokeExact` does not guarantee that every exception after a call-site descriptor match originates from target code.

### 4.2. `ClassCastException` does not come only from adapters

Target methods or application-supplied transformers can also throw `ClassCastException`, for instance:

~~~java
static int parsePayload(Object payload) {
    String text = (String) payload; // May throw ClassCastException.
    return text.length();
}
~~~

When invoked via `MethodHandle`, exceptions from target code normally propagate directly per the MethodHandle API contract; they are not automatically wrapped in `InvocationTargetException` as with `java.lang.reflect.Method.invoke`.

Therefore, merely seeing `ClassCastException` does not tell you whether the **adapter** or the **target method body** performed the failing cast. Inspect the stack trace, argument types, and adapters in use.

## 5. `NullPointerException`: Null Value Fails Execution Requirements

`NullPointerException` can occur even when the **call-site signature matches completely**. Two common sources are:

1. Attempting to **unbox `null`** into a primitive.
2. Calling an instance method on a `null` receiver, or target code dereferencing a null reference.

### 5.1. Unboxing null when `invoke` adapts `Object → int`

~~~java
MethodHandle identityInt = MethodHandles.identity(int.class);
// type: (int)int.

Object absent = null;
int result = (int) identityInt.invoke(absent);
// NullPointerException when adapter needs to unbox null to int.
~~~

The call site has type `(Object)int`. `invoke` can adapt it to `(int)int` by unboxing from a compatible wrapper. With `Integer.valueOf(7)`, conversion succeeds:

~~~java
int ok = (int) identityInt.invoke((Object) Integer.valueOf(7));
// ok == 7.
~~~

For `null`, no corresponding primitive value exists. `NullPointerException` is a **runtime value error**, not a structural inability to adapt.

### 5.2. Null receiver on an instance method

~~~java
MethodHandle length = MethodHandles.lookup().findVirtual(
        String.class, "length",
        MethodType.methodType(int.class)
);

String missing = null;
int result = (int) length.invokeExact(missing);
// NullPointerException: receiver of String.length() is null.
~~~

Call site `(String)int` matches `length.type()` exactly. However, invoking `length()` requires a valid `String` instance. A `null` reference of static type `String` still cannot serve as receiver for an instance method.

### 5.3. Distinguishing null for references vs. null for primitives

If a handle takes a reference parameter such as `String`, a `null` argument can be **type-compatible**. The target method may handle null or throw `NullPointerException` per its logic:

~~~java
static String label(String input) {
    return input == null ? "(none)" : input;
}
~~~

A handle to `label(String)` can be invoked with `(String) null` and return `"(none)"`. There is no rule saying every `MethodHandle` receiving null throws `NullPointerException`.

| Scenario | Types Compatible? | Possible Outcome |
|---|---|---|
| `invokeExact`: `String` receiver, value `null` | Yes | `NullPointerException` when instance method needs receiver |
| `invoke`: target parameter `int`, `Object` argument holding `null` | Adapter can be built | `NullPointerException` during unboxing |
| Reference parameter `String` and body handles null | Yes | Can return a normal result |
| Reference parameter `String` and body calls `input.length()` | Yes | `NullPointerException` inside target code |
| `invokeExact`: call site uses `Object` when handle needs `String` | Mismatch | `WrongMethodTypeException`, even when value is null |

Looking at the exception class alone is not enough to determine whether null came from an input, receiver, adapter, or data inside the target. In every case, inspect the call site, handle type, and stack trace.

## 6. Complete Program Reproducing All Three Errors

Create `MethodHandleErrorDemo.java`. The example uses `String.length` and `MethodHandles.identity(int.class)`, both supported modern Java APIs.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class MethodHandleErrorDemo {

    public static void main(String[] args) throws Throwable {

        MethodHandle length = MethodHandles.lookup().findVirtual(
                String.class,
                "length",
                MethodType.methodType(int.class)
        );
        MethodHandle identityInt = MethodHandles.identity(int.class);

        System.out.println("length.type(): " + length.type());
        System.out.println("identityInt.type(): " + identityInt.type());

        // Succeeding case with invokeExact.
        String good = "Java";
        int lengthValue = (int) length.invokeExact(good);
        System.out.println("Success: " + lengthValue);

        // 1. Structural error: Object at call site, String in handle.
        try {
            Object sameValue = "Java";
            int ignored = (int) length.invokeExact(sameValue);
            System.out.println(ignored);
        } catch (WrongMethodTypeException expected) {
            System.out.println("WrongMethodTypeException: call-site type");
        }

        // 2. Structurally adaptable, runtime object has wrong class.
        try {
            Object wrongValue = Integer.valueOf(10);
            int ignored = (int) length.invoke(wrongValue);
            System.out.println(ignored);
        } catch (ClassCastException expected) {
            System.out.println("ClassCastException: runtime reference");
        }

        // 3a. Adapter can unbox Object -> int, yet value is null.
        try {
            Object missingNumber = null;
            int ignored = (int) identityInt.invoke(missingNumber);
            System.out.println(ignored);
        } catch (NullPointerException expected) {
            System.out.println("NullPointerException: unboxing null");
        }

        // 3b. Call site matches, yet instance receiver is null.
        try {
            String missingReceiver = null;
            int ignored = (int) length.invokeExact(missingReceiver);
            System.out.println(ignored);
        } catch (NullPointerException expected) {
            System.out.println("NullPointerException: null receiver");
        }

        // Same signature: with valid data, invoke adapts cleanly.
        Object validValue = "Hello";
        int adaptedValue = (int) length.invoke(validValue);
        System.out.println("Adapted success: " + adaptedValue);
    }
}
~~~

Compile and run from the directory containing the source file, using JDK 18 or later:

~~~shell
javac -encoding UTF-8 MethodHandleErrorDemo.java
java MethodHandleErrorDemo
~~~

Expected output:

~~~text
length.type(): (String)int
identityInt.type(): (int)int
Success: 4
WrongMethodTypeException: call-site type
ClassCastException: runtime reference
NullPointerException: unboxing null
NullPointerException: null receiver
Adapted success: 5
~~~

### Analyzing Each Case

| Demo Line | Handle Type | Call-Site Type | Runtime Value | What Is Verified |
|---|---|---|---|---|
| `length.invokeExact(good)` | `(String)int` | `(String)int` | `"Java"` | Matches both signature and value |
| `length.invokeExact(sameValue)` | `(String)int` | `(Object)int` | `"Java"` | **WrongMethodTypeException** despite right runtime class |
| `length.invoke(wrongValue)` | `(String)int` | `(Object)int` | `Integer(10)` | **ClassCastException** when adapter checks runtime type |
| `identityInt.invoke(missingNumber)` | `(int)int` | `(Object)int` | `null` | **NullPointerException** when unboxing is required |
| `length.invokeExact(missingReceiver)` | `(String)int` | `(String)int` | `null` | **NullPointerException** due to instance method receiver |
| `length.invoke(validValue)` | `(String)int` | `(Object)int` | `"Hello"` | Adapter succeeds with valid runtime object |

**Key point:** `WrongMethodTypeException` is governed by **signature types**, `ClassCastException` typically concerns **actual runtime reference classes**, and `NullPointerException` concerns an **unusable null value in a concrete operation**. The second and third exceptions can also be thrown by target code itself, so always read the context.

## 7. `asType`: Separating Adapter-Creation Errors from Adapter-Execution Errors

`MethodHandle.asType(MethodType newType)` returns a handle adapted to `newType` using supported conversions. There can be **two distinct failure times**.

### 7.1. Cannot build adapter because signature conversion is unsupported

~~~java
MethodHandle original = MethodHandles.identity(int.class);
// (int)int

MethodType requested = MethodType.methodType(
        boolean.class, int.class
);

try {
    MethodHandle incompatible = original.asType(requested);
    throw new AssertionError("Unexpected adapter: " + incompatible);
} catch (WrongMethodTypeException expected) {
    System.out.println("No legal int -> boolean result conversion");
}
~~~

The failure happens during **adapter creation**: return type `int` cannot be converted to `boolean` by `asType`. No runtime data has been passed yet.

### 7.2. Adapter builds cleanly, yet runtime value is incompatible

~~~java
MethodHandle original = MethodHandles.lookup().findVirtual(
        String.class, "length", MethodType.methodType(int.class)
);

MethodHandle adapter = original.asType(
        MethodType.methodType(int.class, Object.class)
);
// adapter.type() == (Object)int

int ok = (int) adapter.invokeExact((Object) "Java"); // 4

Object bad = Integer.valueOf(5);
int failure = (int) adapter.invokeExact(bad); // ClassCastException
~~~

Building the adapter succeeded because casting `Object → String` is a supported runtime operation. However, not **every instance of `Object`** is a `String`. For `Integer`, the cast fails when the adapter runs.

### 7.3. Why isn't `asType` like arbitrary casting?

`asType` defines rules for reference conversions, boxing/unboxing, and certain primitive conversions, while rejecting incompatible signatures. Do not assume it automatically:

- Parses `"123"` into the number `123`.
- Range-checks numbers and narrows them to arbitrary primitives.
- Converts arbitrary wrappers like `Long` into `Integer`.
- Replaces `MethodHandles.Lookup` access checks.
- Converts `null` into a valid receiver instance.

Other adapter APIs, such as `MethodHandles.explicitCastArguments`, have **their own conversion rules**. When special conversions are needed, read the corresponding API contract instead of assuming they behave like `invoke` or Core Reflection's `Method.invoke`.

## 8. Distinguishing Lookup Failures from Invocation Failures

Not every exception when using `MethodHandle` is one of the three focus exceptions of this lesson.

| Stage | Illustrative API | Typical Error | How to Handle |
|---|---|---|---|
| Member lookup | `lookup.findVirtual`, `findStatic` | `NoSuchMethodException` | Check name, parameter types, return type, static/instance |
| Lookup access check | `lookup.findVirtual`, `privateLookupIn` | `IllegalAccessException` | Check access modes, module, and package `opens` |
| Building adapter | `handle.asType(newType)` | `WrongMethodTypeException` | Check conversions between the two `MethodType`s |
| Exact invocation | `handle.invokeExact(...)` | `WrongMethodTypeException` | Match call-site descriptor for both parameters and result |
| Adapted invocation | `handle.invoke(...)` | `WrongMethodTypeException` if unadaptable | Compare `handle.type()` with call-site type |
| Adapter reference cast | `invoke` or `asType` adapter | `ClassCastException` | Inspect runtime object's class |
| Adapter unbox | `invoke` or `asType` adapter | `NullPointerException` | Check for null before unboxing |
| Instance method call | Instance handle with null receiver | `NullPointerException` | Validate receiver |
| Target code execution | Body of any method | Exception thrown by body | Inspect stack trace and target logic |

### How MethodHandle differs from `Method.invoke` in exception propagation

In core reflection, when the target method throws an exception, `java.lang.reflect.Method.invoke` wraps the target exception in `InvocationTargetException`.

With `MethodHandle.invoke` / `invokeExact`, exceptions thrown by target code propagate per the handle invocation contract, **without automatically wrapping them in `InvocationTargetException`** just for passing through a method handle. The two APIs also differ in signature and adaptation rules. Therefore, when migrating a dispatcher from reflection to method handles, revisit error classification and reporting.

Target code example:

~~~java
public static int validate(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("Negative input");
    }
    return value;
}
~~~

If you obtain a `(int)int` handle for `validate` and invoke it with `-1`, `IllegalArgumentException` originates from **target logic**. Do not mistake it for an adapter error; examine the preserved stack trace and message.

## 9. Designing Pre-Invocation Validation in Real Applications

A plugin mechanism, RPC dispatcher, or data-mapping pipeline may build `MethodHandle`s at startup and invoke them repeatedly. Separate deployment/wiring bugs from user data errors.

### 9.1. Structural checks during setup

If the application requires a `(String)int` handle, compare `MethodType` upon registration:

~~~java
static void requireLengthContract(MethodHandle handle) {
    MethodType expected = MethodType.methodType(
            int.class, String.class
    );

    if (!handle.type().equals(expected)) {
        throw new IllegalArgumentException(
                "Expected " + expected + ", got " + handle.type());
    }
}
~~~

This early check ensures configuration bugs surface immediately rather than waiting for live requests. If adapters are permitted, configure explicitly which transformations are allowed.

### 9.2. Value validation at data boundaries

When data arrives from JSON, configuration, or plugins, define type and null policies **before** feeding it into the handle:

~~~java
static String requireText(Object value) {
    if (!(value instanceof String text)) {
        throw new IllegalArgumentException(
                "Expected a non-null String");
    }
    return text;
}
~~~

Pattern matching with `instanceof` is supported on JDK 18 and later. This helper actively turns invalid input data into a domain-contract message instead of letting a low-level runtime adapter throw cryptic `ClassCastException` or `NullPointerException`.

After validation:

~~~java
String checked = requireText(input);
int size = (int) length.invokeExact(checked);
~~~

This snippet assumes `input` is the received data value and `length` is the `(String)int` handle shown earlier. Validation guarantees static type `String` at the call site and excludes `null` per application requirements.

### 9.3. Log enough to find the root cause without leaking data

| Information | Should Log? | Reason |
|---|---|---|
| `handle.type()` | Yes | Shows the handle's contract |
| Code path / call site and expected parameter types | Yes | Identifies structural mismatches |
| Runtime class of argument (or `"null"` tag) | Yes, when appropriate | Distinguishes wrong class from null |
| Exception class and stack trace / cause | Yes | Identifies adapter vs. target code |
| Raw contents of tokens, user info, or secrets | Restrict | Unnecessary for classifying type errors |
| `toString()` of arbitrary objects | Not by default | May leak data or trigger unintended logic |

A full stack trace is usually far more helpful than catching all three exceptions and logging a generic `"invoke failed"`.

## 10. Subtle Cases on Modern JDKs

### 10.1. Same runtime value, different static type

~~~java
String s = "OK";
Object o = s;

int good = (int) length.invokeExact(s);
int bad  = (int) length.invokeExact(o);   // WrongMethodTypeException.
int fine = (int) length.invoke(o);        // Can adapt.
~~~

`invokeExact` cares about the **static type** at the call site; `invoke` can apply an adapter. Do not look at runtime `s.getClass()` and conclude all calls behave alike.

### 10.2. Assigning result to a wider type can change the descriptor

~~~java
int a = (int) length.invokeExact("Hi");  // (String)int.
long b = (long) length.invokeExact("Hi"); // (String)long, wrong signature.
~~~

To widen, widen **after** the call returns `int`:

~~~java
long c = (int) length.invokeExact("Hi");
~~~

On the last line, `(int)` makes the call site request the right return type; widening to `long` is handled afterward by Java.

### 10.3. Null can be rejected before target executes

If `identityInt` has type `(int)int` and `invoke` receives `Object null`, the adapter cannot unbox null. `NullPointerException` occurs without `identityInt` executing any business logic. Contrast with a null receiver: there the call site matches completely, yet calling the instance method requires dereferencing the receiver.

### 10.4. A MethodHandle with a bound receiver still has an exact type

Example:

~~~java
MethodHandle bound = length.bindTo("Hello");
System.out.println(bound.type()); // ()int.

int n = (int) bound.invokeExact(); // 5.
~~~

After `bindTo`, the receiver is fixed inside the handle and is no longer a call-site parameter. Attempting `bound.invokeExact("Hello")` violates `()int` even though the string looks valid. Whenever replacing a receiver/null or building a new adapter, **re-read `type()` on the new handle**; never reuse assumptions about the old type.

### 10.5. Do not confuse API differences with Java 18 implementation changes

JEP 416 changed how core reflection works inside the JDK. It **did not turn** `Method.invoke` into a signature-polymorphic method and did not remove `MethodHandle`'s `invokeExact` / `invoke` rules. Sharing internal implementation machinery does not mean two public APIs share exception types, boxing rules, adaptation, or access checks.

Do not design error handling around assumptions about `jdk.internal.*` classes, JIT caches, or internal bytecode frames; rely on `MethodType`, API contracts, and testing on your target JDK.

## 11. Diagnostic Checklist in Proper Order

When encountering an error in dynamic invocation, check step by step:

1. **Handle creation:** Which API produced `handle`? Did `findVirtual`, `findStatic`, `bindTo`, or `asType` alter parameter count/types?
2. **Read signature:** Print `handle.type()`. For instance handles, the receiver usually comes first unless already bound.
3. **Read call site:** What is the static type of each argument? Is the requested return type `int`, `long`, `Object`, or `void`?
4. **Identify mode:** `invokeExact` must match exactly; `invoke` can adapt per the `asType` contract.
5. **Check adaptability:** If the signature cannot be transformed, classify `WrongMethodTypeException` as a structural/config bug.
6. **Check runtime object:** Does the reference belong to the class the adapter expects? If not, look at `ClassCastException`.
7. **Check null:** Was null passed to a primitive after unboxing, as an instance receiver, or into target code?
8. **Identify exception origin:** Adapter, receiver access, or target method logic? Read the stack trace rather than only the exception name.
9. **Fix at the right layer:** Fix structure for type errors, validate data for class/null errors, fix business logic when target code throws.
10. **Re-verify:** Test valid values, wrong classes, null, wrong call-site signatures, and unadaptable adapters.

| Signal | Error Type to Check First | What to Check |
|---|---|---|
| Value has right class yet `invokeExact` still fails | `WrongMethodTypeException` | Call-site static types, **including return type** |
| `asType` from `int` return to `boolean` return fails immediately | `WrongMethodTypeException` | Conversion rules between `MethodType`s |
| `invoke` accepts `Object` signature yet hits `Integer` instead of `String` | `ClassCastException` | Runtime type and adapter cast |
| `invoke` converts `Object null` to `int` | `NullPointerException` | Null before unboxing |
| `invokeExact` uses `String null` as receiver | `NullPointerException` | Receiver validity |
| Failure occurs after target executes | Exception from body, which may match any of the three above | Stack trace and target logic |

## 12. Self-Check Exercises

1. A handle has type `(String)int`. Why does `invokeExact((Object) "Java")` throw `WrongMethodTypeException` even though the runtime value is a `String`?
2. Why can `long n = (long) handle.invokeExact("Java")` throw `WrongMethodTypeException` if the handle returns `int`? Fix it without changing the handle.
3. How does `invoke` differ from `invokeExact` when the call site passes `Object` while the handle requires `String`?
4. Why can a `(Object)int` adapter be created successfully from a `(String)int` handle, yet still throw `ClassCastException` when called with an `Integer`?
5. If `MethodHandles.identity(int.class).invoke((Object) null)` is called with return type `int`, which exception typically occurs? Is it a structural or value error?
6. For an instance handle `(String)int`, why does receiver `String null` not produce `WrongMethodTypeException` yet still fail?
7. Use `asType` to request converting an `int` result to `boolean`, and explain why `WrongMethodTypeException` occurs before invoking the handle.
8. After `bindTo("Hello")` on a `String.length()` handle, what is the new type? Is `invokeExact("Hello")` still valid?
9. When target code itself throws `ClassCastException`, how do you distinguish it from an adapter exception?
10. Why shouldn't you catch all `Throwable`s and always report "wrong argument" when `MethodHandle.invoke` fails?
11. When migrating from `Method.invoke` to `MethodHandle.invokeExact`, what assumptions about exceptions and signatures must change?
12. Extend the complete program in Section 6: add a wrong return-type case for `invokeExact` and an invalid `asType` adapter case; compare the exceptions, stack traces, and failure timings.

**Takeaway:** `WrongMethodTypeException` typically indicates the **current signature cannot be used** to invoke or construct an adapter; `invokeExact` requires matching both arguments and return type. `ClassCastException` typically occurs when a reference conversion is **structurally valid** yet the runtime object is not an instance of the expected class. `NullPointerException` occurs when **null** cannot be unboxed, acts as an instance receiver, or is dereferenced in target code. All three can be thrown at multiple layers, so inspect `handle.type()`, call-site types, runtime values, and stack traces before choosing a fix.

## Official References

- [Java SE 25: `MethodHandle` — `invokeExact`, `invoke`, `asType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Java SE 25: `MethodType` — describing method handle types](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html).
- [Java SE 25: `WrongMethodTypeException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html).
- [Java SE 25: `MethodHandles` — `lookup`, `identity`, `explicitCastArguments`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html).
- [Java SE 25: `ClassCastException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassCastException.html).
- [Java SE 25: `NullPointerException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/NullPointerException.html).
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).

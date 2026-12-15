# MethodHandle — Typed Reference to an Invocable Behavior

## 1. What is MethodHandle?

In modern Java, `java.lang.invoke.MethodHandle` is **a typed, executable reference** to an underlying behavior, such as a method, constructor, field read/write operation, or a chain of transformed and composed operations. It allows a program to **select behavior at runtime** while still precisely representing the parameter types and return type.

For example, instead of calling `Math.max(3, 7)` directly, a program can obtain a handle representing `Math.max(int, int)` and invoke that handle. The key point is that the handle has type `(int, int)int` — taking two `int` values and returning an `int` — and the JVM checks this contract at invocation time.

`MethodHandle` belongs to the `java.lang.invoke` package, was introduced in Java 7, and **remains a current API** in Java 17+. It is used in dynamic language infrastructure, `invokedynamic`, bootstrap mechanisms, and certain dynamic linking/behavior patterns. In ordinary application code, prefer direct calls, method references, or lambdas when the behavior is already known at compile time; choose `MethodHandle` when **you need to construct, look up, or transform invocations at runtime**.

### Quick comparison

| Mechanism | When is it appropriate? | Key characteristics |
| --- | --- | --- |
| Direct call `object.run(x)` | Class/method already known at compile time | Readable, checked normally by the compiler |
| Method reference `Type::method` or lambda | Need to pass behavior as a functional interface | Type is determined by the functional interface |
| `java.lang.reflect.Method` | Need to inspect annotations, modifiers, names, or dynamic members | A reflection object; `invoke` works through `Object`/argument arrays |
| **`MethodHandle`** | Need an invocation with a specific `MethodType` that can be transformed/combined | Function type described at runtime; `invokeExact` requires an exact match |

A `MethodHandle` **is not a Java method itself** and does not carry a "method name" as part of its type. Two handles with the same type can point to two different behaviors. Creating a handle also **does not invoke** that behavior.

## 2. Function Type: MethodType

Each handle has an immutable signature (`MethodType`) accessed via `handle.type()`. It consists of **an ordered list of parameter types** and **a return type**:

~~~text
(int, int)int       takes 2 ints, returns int
(String, int)String takes String + int, returns String
()String            no parameters, returns String
(Object)void        takes Object, returns no value
~~~

Create a function type with `MethodType.methodType(returnType, parameterTypes...)`:

~~~java
import java.lang.invoke.MethodType;

MethodType sumType = MethodType.methodType(
        int.class, int.class, int.class);
System.out.println(sumType);  // (int,int)int

MethodType noArgs = MethodType.methodType(String.class);
System.out.println(noArgs);   // ()String
~~~

This is an **API-illustrative snippet** (it must be placed inside a method to compile). `MethodType` uses `Class<?>` to describe exact types, including primitives, references, and `void.class` for the return type. A handle's type can differ from the original Java declaration signature due to the **instance receiver** and adapters/transformers.

For example:

- A static method `static int add(int a, int b)` produces a handle of type `(int,int)int`.
- An instance method `String.substring(int beginIndex)` produces a handle via `findVirtual` with type **`(String,int)String`**: the receiver object (`this`) becomes the handle's first parameter.
- A constructor `Person(String name)` is looked up using constructor type `(String)void`, but the returned handle has type **`(String)Person`**, because invoking the handle *creates an object*.

**Important note:** the type passed to `Lookup.findVirtual` **does not include the receiver**; `Lookup` automatically prepends the receiver to the resulting handle's type. Conversely, `handle.type()` includes the receiver for an unbound instance method.

## 3. Creating a MethodHandle with MethodHandles.Lookup

`MethodHandles.Lookup` is an access-checked behavior lookup factory. It creates handles for members that the looking-up code is permitted to access.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodHandles.Lookup lookup = MethodHandles.lookup();

// Example inside a method that throws ReflectiveOperationException:
MethodHandle max = lookup.findStatic(
        Math.class,
        "max",
        MethodType.methodType(int.class, int.class, int.class));
~~~

Common creation methods:

| Creation method | Target being looked up | Typical handle type |
| --- | --- | --- |
| `lookup.findStatic(C.class, "m", type)` | `static` method | Actual method parameters → result |
| `lookup.findVirtual(C.class, "m", type)` | Instance method called via normal dispatch | `(C, params...)return`; includes receiver |
| `lookup.findConstructor(C.class, constructorType)` | Constructor; lookup type must return `void` | `(params...)C` |
| `lookup.findGetter(C.class, "f", F.class)` | Read instance field | `(C)F` |
| `lookup.findSetter(C.class, "f", F.class)` | Write instance field | `(C,F)void` |
| `lookup.findStaticGetter/findStaticSetter` | `static` field | No receiver |
| `lookup.unreflect(method)` | Convert an accessible `java.lang.reflect.Method` into a handle | Depends on method kind and access rights |
| `MethodHandles.constant(type, value)` | Behavior returning a constant value | `()type` |
| `MethodHandles.identity(type)` | Behavior returning its exact argument | `(type)type` |

The `find...` methods may throw `NoSuchMethodException`, `NoSuchFieldException`, or `IllegalAccessException` when the member/type does not match or access is not permitted. A `MethodHandle` can also be created by factories/combinators **without** pointing to a single source method.

### Access Rights Tied to Lookup

- `MethodHandles.lookup()` receives lookup privileges based on the **calling class**. Code in the same class can find its own private members.
- `MethodHandles.publicLookup()` uses only appropriate public accessibility; do not assume it can see private methods or non-public classes.
- `MethodHandles.privateLookupIn(targetClass, lookup)` works only when the caller has appropriate privileges and the **module/package allows deep reflection** under JPMS, for example via `opens`. It is **not a way to bypass permissions**.
- Access checking for the target member generally occurs at **handle creation time**, not on every handle invocation. Therefore, a handle pointing to a private member is a **sensitive capability**: do not pass it indiscriminately to untrusted code.

Do not create a `Lookup` with private privileges and store it in a public object or hand it to an external plugin unless you intend to grant lookup privileges for the corresponding private members.

## 4. Invoking a Handle: invokeExact, invoke, and invokeWithArguments

### invokeExact — call-site type must match exactly

~~~java
MethodHandle max = MethodHandles.lookup().findStatic(
        Math.class, "max",
        MethodType.methodType(int.class, int.class, int.class));

int result = (int) max.invokeExact(3, 7);
System.out.println(result); // 7
~~~

This snippet is placed inside a method declaring `throws Throwable`. The handle's type is `(int,int)int`; the type generated by the compiler for the **call site** must also be `(int,int)int`. The return type depends on the **compile-time context**; the `(int)` cast is a crucial part of producing the exact call-site descriptor.

The following example **fails** even though both arguments are correct:

~~~java
// WRONG return type at the call site:
Object value = max.invokeExact(3, 7);
// JVM sees call site (int,int)Object, while handle has (int,int)int.
// Result: WrongMethodTypeException at runtime.
~~~

`invokeExact` is declared with special syntax (`signature-polymorphic`): the compiler does not check a specific target signature at compile time because the handle is a runtime value. **The JVM performs an exact check** at execution time.

### invoke — allows compatible conversions

~~~java
Object value = max.invoke((byte) 3, 7);
System.out.println(value); // 7 (boxed into Integer)
~~~

`invoke` can convert arguments/results according to `asType` compatibility rules: for example widening from `byte` to `int`, boxing/unboxing, or valid reference casting. It **does not** automatically parse a string `"42"` into the number `42` or call arbitrary conversion methods you might expect.

### invokeWithArguments — dynamic invocation via Object

~~~java
Object result = max.invokeWithArguments(3, 7);
System.out.println(result); // 7
~~~

This method is convenient when inputs are already in a `List<?>` or `Object[]` array and the argument count/values are determined at runtime. It uses dynamic conversion via `Object`, typically incurs higher overhead, and surfaces type errors later than a statically typed call site. Do not use it to replace routine typed invocations in bulk.

| Invocation method | Requirement | Common type error |
| --- | --- | --- |
| `invokeExact` | Exact match of every parameter type **and** return type at the call site | `WrongMethodTypeException` |
| `invoke` | JVM can adapt via `asType` rules | `WrongMethodTypeException` or appropriate cast/unboxing error |
| `invokeWithArguments` | Dynamic arguments via `Object`/`List`, self-adapting | Type/arity error at runtime; generally less efficient |

All three forms can propagate exceptions thrown by the target behavior. `invokeExact`/`invoke` declare `throws Throwable`; in real application APIs, handle or explicitly surface target failures rather than **swallowing** `Throwable` arbitrarily.

## 5. Transforming a Handle Without Modifying the Original Method

A core strength of `MethodHandle` is creating **new adapters** from an existing handle. Handles are **immutable**: an adapter does not mutate its target.

### Binding the receiver with bindTo

From `String.toUpperCase()`, create a handle of type `(String)String`:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle upper = lookup.findVirtual(
        String.class, "toUpperCase", MethodType.methodType(String.class));

// From (String)String to ()String:
MethodHandle fixedReceiver = upper.bindTo("java");
String text = (String) fixedReceiver.invokeExact();
System.out.println(text); // JAVA
~~~

`bindTo` fixes the **first reference parameter** and removes that parameter from the new handle's type. For an instance method, this parameter is normally the receiver. `bindTo` **does not** invoke the target at bind time, and cannot be used directly to bind a leading primitive parameter; to fix multiple or primitive arguments, use `insertArguments`.

### insertArguments

~~~java
// add has type (int,int)int:
MethodHandle addTen = MethodHandles.insertArguments(add, 0, 10);
int fifteen = (int) addTen.invokeExact(5);
System.out.println(fifteen); // 15
~~~

The snippet above assumes a handle `add` for `static int add(int,int)` already exists. `insertArguments(add, 0, 10)` inserts the constant `10` at the first argument position, turning `(int,int)int` into `(int)int`.

### asType — compatible signature adaptation

~~~java
MethodHandle valueOf = lookup.findStatic(
        String.class, "valueOf", MethodType.methodType(
                String.class, int.class));

// Original: (int)String. New: (Integer)Object.
MethodHandle adapted = valueOf.asType(
        MethodType.methodType(Object.class, Integer.class));

Object text = (Object) adapted.invokeExact(Integer.valueOf(9));
System.out.println(text); // 9
~~~

`asType` creates an adapter with a new `MethodType` and handles **supported type conversions**, such as `Integer → int` followed by `String → Object`. Not all type pairs are compatible: an adapter may be rejected at creation time or raise `ClassCastException`/`NullPointerException` at runtime when a concrete value is invalid.

### Composing behaviors with combinators

`MethodHandles` also provides:

- `filterReturnValue(target, filter)`: passes the result of `target` as input to `filter`.
- `filterArguments(target, pos, filters...)`: transforms arguments before calling target.
- `permuteArguments(target, newType, order...)`: reorders/permutes arguments according to a mapping.
- `dropArguments(target, pos, types...)`: adds ignored parameters.
- `asCollector`/`asSpreader`: converts between individual arguments and an array in compatible cases.

For example, an `add(int,int)` handle returning `int` and a `String.valueOf(int)` handle returning `String` can be composed to obtain `(int,int)String` without writing an extra wrapper method:

~~~java
MethodHandle stringifyResult =
        MethodHandles.filterReturnValue(add, valueOf);
String answer = (String) stringifyResult.invokeExact(2, 3);
System.out.println(answer); // 5
~~~

These are **illustrative fragments** using the `add`, `lookup`, and `valueOf` variables created earlier; the complete program below places them in proper scope.

## 6. Standalone Runnable Java 17+ Program

The following example combines static methods, instance methods, constructors, field getters, binding, adapters, and type-error checks. No libraries outside the JDK are needed.

Create a file **`MethodHandleDemo.java`**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class MethodHandleDemo {
    public static int add(int a, int b) {
        return a + b;
    }

    public record Person(String name) {}

    public static final class Box {
        public int count = 9;
    }

    private static String secret() {
        return "noi-bo";
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // 1. Static: (int,int)int.
        MethodHandle add = lookup.findStatic(
                MethodHandleDemo.class, "add",
                MethodType.methodType(int.class, int.class, int.class));
        System.out.println("type: " + add.type());
        System.out.println("add: " + (int) add.invokeExact(2, 3));

        // 2. Bind one argument: (int)int.
        MethodHandle addTen =
                MethodHandles.insertArguments(add, 0, 10);
        System.out.println("addTen: " + (int) addTen.invokeExact(5));

        // 3. Instance method: (String,int)String.
        MethodHandle substring = lookup.findVirtual(
                String.class, "substring",
                MethodType.methodType(String.class, int.class));
        System.out.println("substring: " +
                (String) substring.invokeExact("method-handle", 7));

        // 4. Fix receiver: ()String.
        MethodHandle upper = lookup.findVirtual(
                String.class, "toUpperCase",
                MethodType.methodType(String.class));
        MethodHandle boundUpper = upper.bindTo("java");
        System.out.println("bound: " +
                (String) boundUpper.invokeExact());

        // 5. Constructor: look up with (String)void; handle is (String)Person.
        MethodHandle construct = lookup.findConstructor(
                Person.class, MethodType.methodType(
                        void.class, String.class));
        Person person = (Person) construct.invokeExact("Lan");
        System.out.println("construct: " + person.name());

        // 6. Field read: (Box)int.
        MethodHandle getter =
                lookup.findGetter(Box.class, "count", int.class);
        Box box = new Box();
        System.out.println("getter: " + (int) getter.invokeExact(box));

        // 7. Combinator: (int,int)String.
        MethodHandle stringify = lookup.findStatic(
                String.class, "valueOf",
                MethodType.methodType(String.class, int.class));
        MethodHandle composed =
                MethodHandles.filterReturnValue(add, stringify);
        System.out.println("composed: " +
                (String) composed.invokeExact(2, 3));

        // 8. invoke with valid type conversions.
        Object flexible = stringify.invoke((byte) 7);
        System.out.println("invoke: " + flexible);

        // 9. asType creates a dedicated adapter: (Integer)Object.
        MethodHandle adapted = stringify.asType(
                MethodType.methodType(Object.class, Integer.class));
        Object adaptedResult =
                (Object) adapted.invokeExact(Integer.valueOf(9));
        System.out.println("asType: " + adaptedResult);

        // 10. invokeExact does not implicitly adapt int -> Object at the call site.
        try {
            Object unexpected = add.invokeExact(2, 3);
            System.out.println(unexpected);
        } catch (WrongMethodTypeException ex) {
            System.out.println("wrong type: " +
                    ex.getClass().getSimpleName());
        }

        // 11. Lookup inside the same class is allowed to obtain a private method.
        MethodHandle privateHandle = lookup.findStatic(
                MethodHandleDemo.class, "secret",
                MethodType.methodType(String.class));
        System.out.println("private: " +
                (String) privateHandle.invokeExact());
    }
}
~~~

Compile and run in the directory containing the file (JDK 17+):

~~~bash
javac MethodHandleDemo.java
java MethodHandleDemo
~~~

Or using the JDK single-file source-code launcher:

~~~bash
java MethodHandleDemo.java
~~~

Expected `stdout`:

~~~text
type: (int,int)int
add: 5
addTen: 15
substring: handle
bound: JAVA
construct: Lan
getter: 9
composed: 5
invoke: 7
asType: 9
wrong type: WrongMethodTypeException
private: noi-bo
~~~

Key observations:

1. `add.type()` confirms the handle is `(int,int)int` even though it was looked up by name at runtime.
2. `insertArguments` turns a two-argument invocation into a one-argument invocation.
3. `findVirtual` automatically prepends the `String` receiver to the handle's type; `bindTo` fixes that receiver.
4. `findConstructor` returns a `Person` object, even though the constructor type used during lookup has return type `void`.
5. `findGetter` reads the state of the exact `Box` instance passed in.
6. `filterReturnValue` builds a behavior chain: add two numbers, then convert `int` to `String`.
7. `invoke` widens `byte` to `int` and adapts the `String` result to `Object` according to the call-site type.
8. `invokeExact` fails when the expected return type becomes `Object` even though the arguments are correct; the `catch` is intentional in this example to observe the error clearly.
9. The method handle to the `private` method is created **right inside the class that has access rights**; do not infer that external classes can create it too.

This is a learning example using `throws Throwable` to keep signature-polymorphic calls concise. In production systems, establish meaningful business exception-handling boundaries and never expose a private handle to untrusted components.

## 7. Type Mismatch vs Access Denied: Distinguishing Root Causes

| Error or symptom | When does it happen? | How to fix |
| --- | --- | --- |
| `NoSuchMethodException` on `findStatic/findVirtual` | Wrong name, wrong parameter count/types, wrong return type, or static/instance mismatch | Verify method signature and `MethodType`; `findVirtual` omits the receiver in the lookup type |
| `NoSuchFieldException` | Wrong field name or type | Check the exact field name and primitive/reference type |
| `IllegalAccessException` during lookup | `Lookup` lacks privilege; class/module constraints | Look up through an appropriately privileged `Lookup`, or design `exports/opens` if genuinely needed |
| `WrongMethodTypeException` at invocation | Call-site type/arity incompatible with handle | Print `handle.type()`; check **both return type** and receiver |
| `ClassCastException` or `NullPointerException` | Adapter/cast/unboxing is valid at the type level, but runtime value is incompatible or `null` cannot be unboxed | Check values, actual runtime types, nullability, and the `asType` contract |
| Confusing `findVirtual` with `findStatic` | Forgot leading receiver for an instance method | Pass the receiver or use `bindTo(receiver)` |
| Trying to assign `MethodHandle` directly to a functional interface | Two different abstractions | Use a lambda/wrapper, or `LambdaMetafactory` when building specialized dynamic infrastructure |
| Using `invokeWithArguments` in a hot loop | Unnecessary boxing/array/dynamic type conversion | Consider `invokeExact`/typed adapters, and benchmark before optimizing |
| Assuming a handle tracks a new method after class changes | Handle is bound to the resolved behavior | Clarify class loader lifecycle, bootstrap, caching, and recreation strategy |

Do not hand a private handle or privileged `Lookup` to third parties merely because the method works: access rights were checked at creation time, so sharing the handle effectively shares the capability to invoke that behavior.

## 8. When Is MethodHandle Useful in Modern Java Applications?

Suitable scenarios:

- **Frameworks/dynamic infrastructure:** selecting accessors or processing logic from validated metadata, then caching a typed handle instead of looking it up repeatedly.
- **Converters and adapters:** composing structured processing via `filterArguments`, `filterReturnValue`, `insertArguments`, and `asType`.
- **Language runtime integration:** bootstrap mechanisms and `invokedynamic` call sites linked to method handles.
- **Controlled interop:** converting an accessible method from Core Reflection via `unreflect` when a typed invocation model is needed.

Limitations to keep in mind:

1. **No guarantee of always being faster than reflection or direct calls.** Lookup cost, adapters, boxing, call-site stability, JVM JIT optimizations, and caching determine performance. Measure with an appropriate benchmark before drawing conclusions.
2. **Do not overuse for ordinary calls.** Lambdas or method references are usually clearer and easier to maintain when the signature is known.
3. **Do not use MethodHandle to break encapsulation.** `Lookup` rules and the module system still apply.
4. **Do not confuse with VarHandle.** When you need `volatile` memory access semantics, `compareAndSet`, or atomic operations on fields/arrays, the dedicated API is `java.lang.invoke.VarHandle`. A method handle can point to a field operation, but does not make that operation atomic.
5. **Do not guess types from names.** Always inspect `handle.type()` and design call sites, adapters, and conversions based on the actual signature.

### Short checklist before using a handle

1. Is the target behavior static, instance, constructor, or field?
2. Does the lookup `MethodType` have the right parameter types and return type? For instance methods, have you accounted for the receiver in the **post-lookup handle type**?
3. Does the caller's `Lookup` have valid access rights to the target class/member/module?
4. Do you intend to call `invokeExact`, `invoke`, or `invokeWithArguments`? Does the call site match the return type as well?
5. If transforming with `asType`/`bindTo`/`insertArguments`, have you checked the **new** handle type?
6. Where is the handle cached/shared, who can invoke it, and could data or private capabilities leak?
7. Does the benefit of dynamic dispatch justify the added complexity over ordinary Java calls?

**Takeaway:** `MethodHandle` = **invocable behavior + explicit `MethodType` + access-checked handle creation via `Lookup`**. It lets you construct and transform dynamic calls, while still enforcing exact signatures and type conversion rules at execution time.

## Current Java References

- [Java SE 17 — MethodHandle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): handle types, `invokeExact`, `invoke`, `invokeWithArguments`, `bindTo`, and `asType`.
- [Java SE 17 — MethodHandles](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup`, combinators, and factories.
- [Java SE 17 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): creating handles for static/virtual/constructor/field targets and access checking.
- [Java SE 17 — MethodType](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodType.html): describing function signatures.

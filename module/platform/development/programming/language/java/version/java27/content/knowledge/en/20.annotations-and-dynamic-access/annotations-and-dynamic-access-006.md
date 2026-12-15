# MethodHandle, lookup, and alternatives to reflection in Java 27

In the **Annotations and dynamic access** chapter, Java allows programs to locate and invoke behavior at runtime rather than always hardcoding `object.method(...)` calls in source code. Two key mechanisms are the **Reflection API** (`java.lang.reflect`) and the **Method Handle API** (`java.lang.invoke`).

A **`MethodHandle`** is a typed object describing an invokable operation: calling an instance method, calling a `static` method, calling a constructor, reading/writing a field, or performing a transformation composed from other handles. **`MethodHandles.Lookup`** is an object carrying access context/permissions used to *find or create* handles. **`MethodType`** describes the exact return type and parameter type list of a handle.

In Java 27, Method Handles are an official and useful API for frameworks, dynamic libraries, runtime annotation handlers, command routers, or composable invocation mechanisms. However, **MethodHandle does not replace every purpose of reflection**: reflection remains suited for class/member discovery, reading annotations, and traversing type structures, whereas MethodHandle typically suits **executing an already-discovered operation**, especially when the same operation is invoked repeatedly.

This lesson focuses on currently supported APIs, distinguishes Java and JPMS access permissions, and avoids claiming that MethodHandle automatically bypasses module boundaries or is always faster than every reflective call.

## 1. Why is MethodHandle needed when Java already has the Reflection API?

With a static call, the compiler knows which method will execute:

```java
String text = "MethodHandle";
String prefix = text.substring(0, 6);
System.out.println(prefix); // Method
```

With reflection, we can obtain a `Method` from its name and parameter types:

```java
import java.lang.reflect.Method;

Method method = String.class.getMethod(
    "substring", int.class, int.class
);

String value = (String) method.invoke("MethodHandle", 0, 6);
System.out.println(value); // Method
```

`Method.invoke` accepts flexible arguments via varargs and returns `Object`; primitive values are boxed/unboxed as needed. If the target method throws an exception, reflection typically wraps that exception in `InvocationTargetException`.

With MethodHandle:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle substring = lookup.findVirtual(
    String.class,
    "substring",
    MethodType.methodType(String.class, int.class, int.class)
);

String value = (String) substring.invokeExact("MethodHandle", 0, 6);
System.out.println(value); // Method
```

A `MethodHandle` has an **explicit method type** and uses specialized invocation methods `invokeExact` or `invoke`. The JVM can optimize execution of handle chains under suitable conditions. Still, performance depends on how handles are constructed, call sites, JIT compilation, target type polymorphism, and workload.

### 1.1. Quick comparison of the three approaches

| Criterion | Normal Java call | `Method.invoke` | `MethodHandle` |
| --- | --- | --- | --- |
| Method selection | Determined by Java code/compiler | Looks up `Method` via metadata | Looks up handle by name and `MethodType`, or creates from reflective member |
| Argument types at call site | Checked by compiler | Accepts varargs/`Object` | `invokeExact` requires exact signature; `invoke` performs adaptation |
| Annotation/member discovery | Not primary purpose | Very suitable | Provides no direct annotation-scanning API |
| Exceptions from target method | Thrown directly | Wrapped in `InvocationTargetException` | Thrown directly from handle invocation |
| Call composition | Write additional Java code | Not a strength | Combinators such as `bindTo`, `asType`, `filterReturnValue`, `guardWithTest` |
| Access checks | Checked by compiler/JVM | Reflection + JPMS | Permissions tied to `Lookup` at handle creation + runtime rules |
| Performance | Usually best baseline choice | Depends on call path and JDK optimizations | Potential for optimization, not guaranteed faster |

**Principle:** If a call can be written directly and types are known in code, you usually should not replace it with a MethodHandle merely to “optimize”.

## 2. Three core components: `MethodHandle`, `MethodType`, `Lookup`

The process can be visualized as:

```text
MethodHandles.lookup()
        |
        v
      Lookup  -- findVirtual / findStatic / findConstructor / unreflect -->
        |                                                    |
        +-------------- access check -----------------------+
                                                             |
                                                             v
                                                       MethodHandle
                                                       type() -> MethodType
                                                             |
                                     invokeExact / invoke / bindTo / asType
                                                             |
                                                             v
                                                       Result or error
```

### 2.1. `MethodType`: function from parameter list to return type

`MethodType` is specified using:

```java
MethodType.methodType(ReturnType.class, Parameter1.class, Parameter2.class);
```

Example:

```java
import java.lang.invoke.MethodType;

MethodType addType =
    MethodType.methodType(int.class, int.class, int.class);

// (int,int)int
System.out.println(addType);

MethodType logType =
    MethodType.methodType(void.class, String.class);

// (String)void
System.out.println(logType);
```

Note the order: the **first** argument of `methodType(...)` is the return type. Subsequent arguments are parameter types.

Do not confuse `MethodType` with generic type tokens or `java.lang.reflect.Type`. It describes a **JVM method signature** using concrete `Class<?>` types; generic type arguments like `List<String>` and `List<Integer>` are erased at runtime to `List` in an applicable method descriptor.

### 2.2. Handle type for instance methods includes the receiver

Suppose:

```java
String value = "Hello";
String result = value.substring(1, 3);
```

When calling `findVirtual(String.class, "substring", methodType(String.class, int.class, int.class))`:

- **The `MethodType` passed to `findVirtual`** describes the method declaration `substring(int,int) -> String`, **without the receiver**.
- **The resulting handle** has type `(String,int,int)String`: the receiver is the first parameter when invoking the handle.

```java
var handle = MethodHandles.lookup().findVirtual(
    String.class,
    "substring",
    MethodType.methodType(String.class, int.class, int.class)
);

System.out.println(handle.type()); // (String,int,int)String
```

For `static` methods, there is no implicit receiver. For constructors, the handle returns the created instance rather than `void`.

### 2.3. `Lookup` carries permission to find members

`MethodHandles.lookup()` creates a `Lookup` according to the **calling code's context at the call site**. Consequently, the same lookup call for a private method can succeed when executed inside an authorized class, yet fail when executed from another package or module.

Do not treat `Lookup` as a “master key” to the entire JVM. Its permissions depend on caller, class/nest/module relationships, modifiers, and JPMS rules.

## 3. Complete example: finding instance methods, static methods, and constructors

The following example runs standalone with no frameworks:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Objects;

public class MethodHandleBasicsDemo {
    public static final class Greeting {
        private final String prefix;

        public Greeting(String prefix) {
            this.prefix = Objects.requireNonNull(prefix);
        }

        public String greet(String name) {
            return prefix + ", " + name;
        }

        public static String normalize(String value) {
            return value.strip();
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // (String)Greeting: constructor takes String, returns Greeting.
        MethodHandle ctor = lookup.findConstructor(
            Greeting.class,
            MethodType.methodType(void.class, String.class)
        );

        Greeting greeting = (Greeting) ctor.invokeExact("Hello");

        // (Greeting,String)String: receiver is Greeting.
        MethodHandle greet = lookup.findVirtual(
            Greeting.class,
            "greet",
            MethodType.methodType(String.class, String.class)
        );

        String message = (String) greet.invokeExact(greeting, "Java 27");
        System.out.println(message); // Hello, Java 27

        // (String)String: static method has no receiver.
        MethodHandle normalize = lookup.findStatic(
            Greeting.class,
            "normalize",
            MethodType.methodType(String.class, String.class)
        );

        String cleaned = (String) normalize.invokeExact("  JPMS  ");
        System.out.println(cleaned); // JPMS
    }
}
```

Key points:

1. `findConstructor` takes a `MethodType` with return type `void.class`, because **constructors in Java have no declared return type**. The returned handle yields an instance, so `ctor.type()` is `(String)Greeting`.
2. `findVirtual` takes a method type **excluding the receiver**, while the handle call must pass the receiver.
3. `findStatic` uses the exact signature of the `static` method.
4. `invokeExact` calls have receiver, arguments, and **call-site result type** matching `handle.type()`.
5. `main` declares `throws Throwable`, because `MethodHandle.invokeExact` can propagate any `Throwable` from the target method. In real applications, handle exceptions per business contracts rather than throwing everything outward.

### 3.1. When not found or access denied

- Wrong method/constructor name or signature: `NoSuchMethodException` (or the corresponding field lookup error).
- Member exists but `Lookup` lacks permission: `IllegalAccessException`.
- Mismatched arguments or return type at invocation: usually `WrongMethodTypeException` for descriptor mismatch; certain adaptations can cause `ClassCastException`.
- `null` receiver for an instance operation: can cause `NullPointerException` during execution.
- Target method itself throws an exception: that exception propagates directly per handle invocation semantics.

Errors are detected at **two distinct times**: when **creating the handle** and when **invoking the handle**. Do not lump everything into a contextless “reflection failed” exception.

## 4. `invokeExact`: exact match for both parameters and return type

`MethodHandle.invokeExact(...)` is a **signature-polymorphic** method. The compiler and JVM use the types at the **call site** to determine the required method descriptor. It is not regular varargs and does not automatically apply flexible conversions like `Method.invoke`.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

var add = MethodHandles.lookup().findStatic(
    Math.class,
    "addExact",
    MethodType.methodType(int.class, int.class, int.class)
);

// Handle has type (int,int)int.
int sum = (int) add.invokeExact(3, 4);
System.out.println(sum); // 7
```

If a call expression expects return type `long` while the handle actually returns `int`, the descriptors do not match:

```java
// Wrong even though primitive int can widen to long in normal Java calls:
// long sum = (long) add.invokeExact(3, 4);
// Can throw WrongMethodTypeException at runtime.
```

Similarly, do not pass an `Integer` object into a call site expecting exact `int` if you use `invokeExact` without explicitly converting it to primitive `int`.

### 4.1. `void` and contexts ignoring the return value

Even **ignoring the return value** affects the call-site type:

```java
// Handle add returns int, yet the call below appears as a void call.
// add.invokeExact(3, 4); // Wrong descriptor; may throw WrongMethodTypeException.
```

Either consume the result with the right type or adapt the handle with the appropriate API. When troubleshooting handle type errors, print `handle.type()` and compare it with the Java types actually required at the call site.

### 4.2. The compiler does not always know what a handle points to

A `MethodHandle` variable has **static type `MethodHandle`**, without encoding `MethodType` as a generic type parameter. Thus the compiler may allow an `invokeExact` expression to compile, yet at runtime the JVM reports a mismatch against `handle.type()`.

**The type contract here is strongly checked at runtime**, rather than the compiler proving the entire target signature at compile time.

## 5. `invoke`: type adaptation via `asType` rules

`MethodHandle.invoke(...)` is also signature-polymorphic, but can automatically apply conversions permitted by the `asType` mechanism.

```java
var add = MethodHandles.lookup().findStatic(
    Math.class,
    "addExact",
    MethodType.methodType(int.class, int.class, int.class)
);

int exact = (int) add.invokeExact(3, 4);
long adapted = (long) add.invoke(3, 4);

System.out.println(exact);   // 7
System.out.println(adapted); // 7
```

On the second line, `invoke` adapts the `int` return value to `long` for the call site.

Core differences:

| API | Condition | Best fit |
| --- | --- | --- |
| `invokeExact` | Call-site descriptor matches `handle.type()` exactly | Hot paths with known types, strict contract |
| `invoke` | Call-site descriptor can be adapted to `handle.type()` via `asType` | When valid conversions are needed |
| `invokeWithArguments` | Accepts dynamic list/varargs arguments via flexible invocation | Dynamic code passing arguments as `Object`, usually with overhead |

Invalid conversions still fail. **`invoke` does not search for another overload by name**, does not pick a different method, and does not legalize arbitrary type casts.

### 5.1. `asType`: adapting a handle once

Instead of letting each call site express adaptation, you can create another handle with an adapted method type:

```java
import java.lang.invoke.MethodType;

var add = MethodHandles.lookup().findStatic(
    Math.class,
    "addExact",
    MethodType.methodType(int.class, int.class, int.class)
);

var addAsLong = add.asType(
    MethodType.methodType(long.class, int.class, int.class)
);

long result = (long) addAsLong.invokeExact(20, 22);
System.out.println(result); // 42
```

`addAsLong` still invokes `Math.addExact(int,int)`, yet exposes return type `long` via valid conversion. If the requested conversion cannot be performed under API rules, creating the adapter may fail with `WrongMethodTypeException` or executing the conversion may throw the corresponding error.

**Do not confuse `asType` with casting an arbitrary object**. Each adaptation follows specific rules for primitive conversions, reference casting, boxing/unboxing, and `void`.

## 6. `Lookup`: controlling permissions by call context

This is the most important aspect when using MethodHandle in frameworks and modular applications. A `Lookup` is a **capability object**: once it authorizes looking up a member, the resulting handle can be invoked even if code holding the handle later could not directly access that member in Java syntax.

```java
import java.lang.invoke.MethodHandles;

class Vault {
    private String secret() {
        return "only Vault can call this directly";
    }

    MethodHandles.Lookup lookupForTrustedCode() {
        return MethodHandles.lookup();
    }
}
```

`lookupForTrustedCode()` illustrates a **design risk**: returning a powerful `Lookup` to untrusted code allows that code to obtain handles it could not create in its own context. **Do not expose a `Lookup` with private privileges unless intentional and risk-assessed.**

### 6.1. `MethodHandles.lookup()` and `publicLookup()`

- `MethodHandles.lookup()` creates a lookup for the **caller class** at the call site, with corresponding access rights.
- `MethodHandles.publicLookup()` creates a lookup restricted to **publicly accessible public members**, suited for utilities working with public APIs exported unconditionally under module rules.

```java
var publicLookup = MethodHandles.publicLookup();

var length = publicLookup.findVirtual(
    String.class,
    "length",
    MethodType.methodType(int.class)
);

int size = (int) length.invokeExact("Java");
System.out.println(size); // 4
```

**Do not use `publicLookup()` expecting to obtain private methods**. Searches must obey visibility, and in JPMS applications packages must be appropriately exported. For qualified exports, a lookup tied to a specific module/caller may be required.

### 6.2. `Lookup.in(...)` does not escalate permissions

```java
var narrowed = MethodHandles.lookup().in(SomeClass.class);
```

`in` changes the lookup class and **can only reduce** privileges relative to the original lookup; it does not grant arbitrary access to `SomeClass`. It is not a way around `private` or `opens`. When authorized private access to another class is needed, see `privateLookupIn`.

### 6.3. Lookup permission differs from invocation permission once a handle is obtained

Java performs access checks when resolving members/handles via `Lookup`, alongside runtime checks where applicable. Do not treat a handle like a method name that gets re-checked arbitrarily elsewhere. A validly issued handle can be **handed off** for other code to invoke, so any API accepting/returning handles must treat them as capabilities to protect.

## 7. `privateLookupIn`: controlled private access

When a library or framework is **authorized** to inspect private members of a target class, the current API is:

```java
MethodHandles.Lookup targetLookup =
    MethodHandles.privateLookupIn(Target.class, callerLookup);
```

`privateLookupIn` does not bypass encapsulation by itself. The source lookup must hold appropriate permissions (including private/module access conditions); if the two classes belong to different modules, **the caller module must read the target module** and **the package containing `Target` must be `opens` to the caller module**, per JPMS rules.

### 7.1. Same-module example

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class PrivateAccessDemo {
    static final class Account {
        private String format(String id) {
            return "ACC-" + id;
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup caller = MethodHandles.lookup();
        MethodHandles.Lookup accountLookup =
            MethodHandles.privateLookupIn(Account.class, caller);

        var format = accountLookup.findVirtual(
            Account.class,
            "format",
            MethodType.methodType(String.class, String.class)
        );

        Account account = new Account();
        String output = (String) format.invokeExact(account, "42");
        System.out.println(output); // ACC-42
    }
}
```

This snippet places the target class as a nested class in the same program, making permission straightforward. `privateLookupIn` is especially useful when needing a lookup with the context of another class when module conditions permit.

### 7.2. Module descriptor example for frameworks

Suppose a framework lives in module `com.example.mapper`, and the class to map lives in package `com.example.domain.model` of module `com.example.domain`.

**Module containing the model:**

```java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.model to com.example.mapper;
}
```

**Framework module:**

```java
module com.example.mapper {
    requires com.example.domain;
}
```

The framework can use `privateLookupIn` when it holds a valid lookup and satisfies module/package conditions. The example only illustrates **access permission rules**; in a real architecture, a general-purpose framework typically should not declare `requires` on every application module. You may need service APIs, module layers, or injection mechanisms to establish proper read edges.

`exports` grants normal Java code access only to **public APIs**; it **does not automatically grant** private lookup permission. `opens` grants runtime deep reflection/lookup permission but **does not allow importing public types** like `exports`.

### 7.3. When `privateLookupIn` fails

Common causes:

1. Caller lookup lacks the required privileges.
2. Caller module does not read the module containing target.
3. Target package is not open to the caller module.
4. Target class or class loader/module layer is not in an accessible configuration.
5. Code is trying to access a nonexistent member or wrong `MethodType`.

Do not sprinkle `--add-opens` everywhere to make errors vanish. Prefer adjusting module descriptors according to the contract or using public APIs. `--add-opens` can help during migration/testing, as a specifically scoped runtime permission.

## 8. `findVirtual`, `findStatic`, `findConstructor`, `findSpecial`

Fundamental handle-finding methods of `Lookup`:

| Lookup API | Purpose | Resulting handle type |
| --- | --- | --- |
| `findVirtual(refc, name, methodType)` | Invoke instance method | Prepends receiver to parameter list |
| `findStatic(refc, name, methodType)` | Invoke static method | Keeps declared parameter and return types |
| `findConstructor(refc, methodType)` | Create object | Return type is the constructed instance's type |
| `findSpecial(refc, name, methodType, specialCaller)` | Perform `invokespecial`-style call (e.g., super/default method) | Per special invocation semantics and permissions |
| `findGetter` / `findSetter` | Read/write field | Creates handle with corresponding getter/setter type |
| `unreflect(Method)` | Create handle from reflective `Method` | Depends on static/instance and member |
| `unreflectConstructor(Constructor)` | Create handle for constructor found via reflection | Return type is the constructed class |

`findSpecial` involves **special caller** permissions and super/default method call semantics. It does not simply mean “find any private method” and should not be chosen over `findVirtual` merely because a method is non-public.

### 8.1. Field getter handle

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

class Reading {
    public final int value;

    Reading(int value) {
        this.value = value;
    }
}

MethodHandle getter = MethodHandles.lookup()
    .findGetter(Reading.class, "value", int.class);

int result = (int) getter.invokeExact(new Reading(42));
System.out.println(result); // 42
```

For `final` fields, you cannot arbitrarily create a setter as if the field were mutable. When variable access and atomic operations are needed, consider **`VarHandle`**.

## 9. `VarHandle`: the right choice for variable access

`VarHandle` lives in `java.lang.invoke` yet **differs** from `MethodHandle`. It describes a data location readable/writable through **access modes** such as `get`, `set`, `getVolatile`, `setVolatile`, `compareAndSet`, and `getAndAdd`, depending on variable kind and mode validity.

An example of atomic operations on a field:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleDemo {
    static final class Counter {
        volatile int value;
    }

    public static void main(String[] args) throws Throwable {
        VarHandle value = MethodHandles.lookup()
            .findVarHandle(Counter.class, "value", int.class);

        Counter counter = new Counter();

        boolean changed = value.compareAndSet(counter, 0, 1);
        System.out.println(changed); // true

        int old = (int) value.getAndAdd(counter, 5);
        int now = (int) value.getVolatile(counter);

        System.out.println(old); // 1
        System.out.println(now); // 6
    }
}
```

`findVarHandle` also checks access permissions against `Lookup`; it cannot be used to bypass private fields in a module not opened to the caller.

### 9.1. When to use VarHandle instead of reflection Field

- When you need variable operations with precise memory-order semantics: plain, opaque, acquire/release, volatile.
- When you need atomic operations such as CAS or get-and-add.
- When building concurrent data structures or low-level frameworks with clear justification.

For ordinary business logic, prefer field access via public APIs, `AtomicInteger`, or JDK concurrent classes where appropriate. **VarHandle does not automatically make an entire algorithm thread-safe**; you must understand the memory model and multi-variable invariants.

### 9.2. Field method handles and VarHandle are two distinct tools

`findGetter` creates a `MethodHandle` to read a field. `findVarHandle` creates a `VarHandle` to execute access modes; from a `VarHandle`, you can obtain method handles for individual access modes via related APIs, though that does not make every field writable or every operation atomic.

Do not use VarHandle just to read a simple property when an ordinary Java getter suffices.

## 10. Converting from Reflection API to MethodHandle with `unreflect`

Libraries often need to **discover** methods and annotations via reflection, then invoke the selected method repeatedly.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Method;

Method method = String.class.getMethod("toUpperCase");

MethodHandle upper = MethodHandles.publicLookup()
    .unreflect(method);

String result = (String) upper.invokeExact("java");
System.out.println(result); // JAVA
```

`Class.getMethod`, `getDeclaredMethods`, `Method.getAnnotation`, and reflection APIs are the right tools for **reading metadata**. `unreflect` takes a reflective `Method` to produce an executable handle.

**`unreflect` does not automatically bypass access checks.** Permissions still depend on `Lookup` and the applicable Reflection/JPMS rules. Do not assume holding a `Method` suffices to arbitrarily obtain a private handle.

### 10.1. `setAccessible` and `InaccessibleObjectException`

When reflection needs to bypass Java access checks, `AccessibleObject.setAccessible(true)` is also subject to JPMS limits. If the target module does not open the package to the calling module, runtime may throw `InaccessibleObjectException`.

`privateLookupIn` and `setAccessible` are not two “backdoors” around the module model; both must obey access rights and open packages.

## 11. Combining MethodHandles into new invocations

A strength of MethodHandle is the ability to **build new handles from existing handles** without manually generating classes. Common transformations:

| Combinator / adapter | Meaning |
| --- | --- |
| `bindTo(receiver)` | Binds the receiver / first reference parameter |
| `insertArguments(target, pos, values...)` | Pre-binds arguments at specified positions |
| `dropArguments(target, pos, types...)` | Adds accepted parameters that are ignored |
| `filterArguments(target, pos, filters...)` | Transforms inputs before calling target |
| `filterReturnValue(target, filter)` | Transforms target's result |
| `guardWithTest(test, target, fallback)` | Picks one of two handles based on a predicate |
| `asType(newType)` | Creates an adapter converting call-site types |
| `asCollector` / `asSpreader` | Converts between an array argument and individual arguments |
| `permuteArguments` | Reorders or reuses parameters according to a mapping |

Each combinator has strict requirements on parameter and return types. **Do not guess** parameter positions after each transformation: inspect `handle.type()` to verify.

### 11.1. `bindTo`: fixing the receiver

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

var length = MethodHandles.lookup().findVirtual(
    String.class, "length", MethodType.methodType(int.class)
);

var javaLength = length.bindTo("Java 27");

// Initially: (String)int. After bindTo: ()int.
System.out.println(javaLength.type()); // ()int

int size = (int) javaLength.invokeExact();
System.out.println(size); // 7
```

`bindTo` is commonly used to create a callback for a specific object. It also retains a reference to the bound receiver for as long as the handle remains reachable; mind object lifetimes when caching handles long-term.

### 11.2. `insertArguments`: fixing parameters

```java
var add = MethodHandles.lookup().findStatic(
    Math.class,
    "addExact",
    MethodType.methodType(int.class, int.class, int.class)
);

// Bind the second argument = 10.
var plusTen = MethodHandles.insertArguments(add, 1, 10);

System.out.println(plusTen.type()); // (int)int
int result = (int) plusTen.invokeExact(32);
System.out.println(result); // 42
```

`insertArguments` allows binding primitive arguments of the appropriate type. Unlike `bindTo`, it is not restricted to the first reference argument.

### 11.3. `filterReturnValue`: transforming results in a pipeline

```java
var upper = MethodHandles.lookup().findVirtual(
    String.class,
    "toUpperCase",
    MethodType.methodType(String.class)
);

var length = MethodHandles.lookup().findVirtual(
    String.class,
    "length",
    MethodType.methodType(int.class)
);

// upper: (String)String; length: (String)int
var upperLength = MethodHandles.filterReturnValue(upper, length);

// upperLength: (String)int
int result = (int) upperLength.invokeExact("hello");
System.out.println(result); // 5
```

This combinator pipes the `String` result of `upper` as input to `length`. If return/parameter types are incompatible with `filterReturnValue`'s contract, creating the handle fails.

Combinators are useful in frameworks or runtimes needing cacheable/reusable transformations, though they can hurt readability if overused for simple business logic.

## 12. Annotation discovery + MethodHandle execution: practical example

Within one system, annotations and MethodHandle play complementary roles: annotations describe **metadata**; reflection discovers; MethodHandle creates invocations.

The following example finds handlers annotated with `@Action`, checks their signatures, and caches handles bound to an instance. Standalone code, runnable on modern Java:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import java.util.HashMap;
import java.util.Map;

public class ActionDispatcherDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Action {
        String value();
    }

    static final class Handlers {
        @Action("greet")
        public String greet(String name) {
            return "Hello, " + name;
        }

        @Action("shout")
        public String shout(String value) {
            return value.toUpperCase();
        }
    }

    static Map<String, MethodHandle> discover(Handlers target)
            throws IllegalAccessException {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodType expected =
            MethodType.methodType(String.class, String.class);

        Map<String, MethodHandle> routes = new HashMap<>();

        for (Method method : Handlers.class.getDeclaredMethods()) {
            Action annotation = method.getAnnotation(Action.class);
            if (annotation == null) {
                continue;
            }

            // unreflect instance method: (Handlers,String)String
            // bindTo target: (String)String
            MethodHandle handle = lookup.unreflect(method).bindTo(target);
            if (!handle.type().equals(expected)) {
                throw new IllegalArgumentException(
                    "Invalid action signature: " + method.getName()
                );
            }

            if (routes.putIfAbsent(annotation.value(), handle) != null) {
                throw new IllegalArgumentException(
                    "Duplicate action: " + annotation.value()
                );
            }
        }

        return Map.copyOf(routes);
    }

    public static void main(String[] args) throws Throwable {
        Map<String, MethodHandle> routes =
            discover(new Handlers());

        MethodHandle greet = routes.get("greet");
        if (greet == null) {
            throw new IllegalStateException("Missing greet handler");
        }

        String result = (String) greet.invokeExact("Java 27");
        System.out.println(result); // Hello, Java 27
    }
}
```

Analysis:

1. `@Retention(RUNTIME)` ensures the annotation can be read via the Reflection API at runtime.
2. `getDeclaredMethods()` is used to **discover** methods; return order is **not guaranteed**, so code does not depend on iteration order.
3. `getAnnotation(Action.class)` checks metadata.
4. `lookup.unreflect(method)` obtains a handle based on a valid lookup's permissions.
5. `bindTo(target)` removes the receiver from the method type to get a uniform `(String)String` signature.
6. Checking `handle.type()` makes the handler contract explicit; `putIfAbsent` catches duplicate actions.
7. `Map.copyOf` creates a structurally unmodifiable map; handles and receivers remain referenced for the map's lifetime.
8. `invokeExact` calls with the exact signature; no need to re-lookup the method on every request.

**In production:** add authorization checks for actions, business exception handling, input/output format publishing, handler registration/unregistration mechanisms, class loader/module rules, and cache lifetimes. Annotations are not an authorization mechanism; request senders are not automatically permitted to call any method just because the method carries an annotation.

## 13. JPMS and strong encapsulation

In applications with `module-info.java`, access permissions must simultaneously account for:

- **Readability:** Does the caller module read the target module?
- **Exports:** Is the public API package exported to the caller module?
- **Opens:** Is the target package opened for deep reflection/private lookup?
- **`Lookup` permissions:** Which context/capabilities did the lookup object carry when created?

Reference table:

| Goal | Typically requires |
| --- | --- |
| Call public method on public class in exported package | Readability + exports + type/member access |
| Create public handle via `publicLookup` | Public type/member and package publicly accessible per JPMS |
| Deep reflection into private field in another module | Target package opened to caller module and appropriate reflection access |
| `privateLookupIn` across modules | Caller lookup has required rights; caller module reads target; target package opened to caller |
| Call private method using a validly issued handle | Possessing the valid handle; treat this as a sensitive capability |
| Import type from a package that is only `opens`, not `exports` | **Insufficient** for direct Java source access |

### 13.1. Do not use options opening JDK internals as a long-term design

Some migrating systems use `--add-opens` for experimentation or to keep legacy frameworks running. With Java 27, do not build new libraries relying on unsupported access into internal JDK packages. Prefer public JDK APIs or explicit module `opens` contracts between modules you control.

`privateLookupIn` is also **not** a way to evade JDK strong encapsulation. If a package is not opened, requesting private access fails per API rules.

## 14. Exceptions and contextual error reporting

Distinguish **lookup**, **adaptation**, and **target execution** errors:

| Stage | Example error | Handling |
| --- | --- | --- |
| Finding method | `NoSuchMethodException` | Check name, overload, `MethodType`, receiver/static |
| Access check | `IllegalAccessException` | Check `Lookup`, modifiers, JPMS exports/opens |
| Adaptation/call-site type | `WrongMethodTypeException` | Print `handle.type()`, compare with call-site descriptor |
| Reference casting | `ClassCastException` | Validate input and conversion contract |
| Invalid/null receiver | `NullPointerException` or related type error | Check receiver and target method |
| Method execution | Any `Throwable` from target | Handle as business error; not wrapped in `InvocationTargetException` by default |

For diagnosable error messages, log (without leaking secrets) fields such as:
- Operation/handler name.
- Target class, method name, and expected `MethodType`.
- Actual `handle.type()`.
- Involved module/package names if an access error occurred.
- Request correlation ID if running in a server.

Do not unconditionally log entire argument payloads: arguments may contain tokens or sensitive data.

### 14.1. Distinguishing method reflection from handles when target throws

```java
// Reflection:
try {
    method.invoke(receiver, args);
} catch (java.lang.reflect.InvocationTargetException ex) {
    Throwable original = ex.getCause();
    // Handle actual cause.
}
```

In the MethodHandle mechanism, exceptions from the target are thrown directly; when calling `invokeExact`, the API declares `throws Throwable`, so design catch/throws boundaries appropriately for the application. Do not blindly cast every `Throwable` to `Exception` if the error-handling contract is unclear.

## 15. Performance: should you replace the Reflection API with MethodHandle?

**There is no rule that “MethodHandle is always faster than Reflection”.** Modern JDKs have optimized many reflection call paths, and core reflection itself is reimplemented using MethodHandles since Java 18 (JEP 416). Actual differences depend on:

- Whether the handle is looked up **once and cached**, or looked up anew on every request.
- Whether the call site has stable types or constantly changes.
- Whether `invokeExact` is used with a matching descriptor vs. complex adaptation.
- Boxing/unboxing, spreaders/collectors, or `invokeWithArguments`.
- Number of combinators, JIT inlining opportunities, and degree of polymorphism.
- Whether reflection caches `Method`, target method size, and business cost vs. call overhead.
- Warm-up time, GC, and specific JDK/JVM configuration.

### 15.1. Avoiding misleading comparisons

A poor benchmark:

```java
for (int i = 0; i < n; i++) {
    var handle = MethodHandles.lookup().findVirtual(...);
    handle.invoke(...);
}
```

It measures repeated **lookup cost**, whereas a real framework can cache handles after checking annotations at startup.

Another benchmark measuring only a tiny addition can exaggerate invocation overhead while the real application performs database calls or I/O. Measure representative workloads, warm up the JVM, and use JMH or an equivalent benchmarking tool when reliable numbers are needed.

### 15.2. When is it useful?

- Framework dispatch calling the same handler repeatedly.
- Libraries needing to compose operations with well-typed signatures.
- Runtime code generation or `invokedynamic`-related APIs.
- Where reflection performs initial discovery and cached handles handle frequent execution.

For infrequent operations, simple reflection that is easy to debug and already fast enough may be the better choice.

## 16. Lambdas, method references, and `LambdaMetafactory`

A lambda such as:

```java
java.util.function.Function<String, Integer> length = String::length;
```

is represented by a clearly typed functional interface. The compiler/runtime may use `invokedynamic` and `LambdaMetafactory`-related mechanisms to produce the implementation object, yet you **do not need to call `LambdaMetafactory` yourself** merely to use lambdas.

`java.lang.invoke.LambdaMetafactory` is an advanced API for frameworks needing to connect method handles with a functional interface under strict contracts. It imposes limits on implementation handle kinds, signatures, and accessibility conditions; arbitrary handles cannot be turned into lambdas with a simple cast.

| Need | Typically suitable choice |
| --- | --- |
| Writing a callback with known types | Lambda or method reference |
| Calling ordinary Java methods | Direct invocation |
| Reading metadata and annotations | Reflection |
| Creating callable targets by runtime name/signature | MethodHandle + Lookup |
| Building functional interfaces from complex dynamic linking | `LambdaMetafactory` with clear technical justification |
| Reading/writing variables and CAS | VarHandle or appropriate concurrent API |

Do not turn normal business code into method handle chains just because lambdas in the JVM involve `invokedynamic`.

## 17. Security: `Lookup` and handles are transferable access capabilities

The major risk is not MethodHandle “bypassing Java security” but **code accidentally holding and handing out the power to create and invoke handles**.

Protect the system with these principles:

1. Never return a `Lookup` with private rights to untrusted plugins/callers.
2. Restrict package `opens` to modules that genuinely require deep reflection.
3. Do not treat annotations as automatic permission lists: only register vetted handlers.
4. Validate method signatures and inputs before invoking.
5. Use an allowlist for operation names callable across network/API boundaries.
6. Do not arbitrarily open JDK or application private members just to fix access errors.
7. When caching handles bound to receivers, assess the risk of retaining objects longer than desired lifetimes.
8. Manage class loader/module layer lifecycles when hot-reloading plugins; cached handles can keep classes/class loaders reachable.
9. Keep exceptions and telemetry diagnosable without leaking secrets into logs.

A valid handle can act as a **capability** carrying authority to invoke behavior absent from the public API. Holding and issuing handles is part of API design and trust boundaries.

## 18. When to use and when to avoid?

Decisions can follow these questions:

| Question | Recommended direction |
| --- | --- |
| Are method name and types known at compile time? | Direct call, use interfaces/lambdas |
| Need to enumerate methods or read `@Annotation`? | Reflection |
| Need to call the same discovered member repeatedly? | Reflection to discover, cached MethodHandle to invoke if beneficial |
| Need public members in a modular library? | Ensure `requires`/`exports`, use appropriate Lookup |
| Need private access across modules? | Can use `privateLookupIn` **only when** module/package grants permission |
| Only want to get/set a field? | Normal getter/setter; VarHandle when memory semantics or atomic access is needed |
| Need to build composable adapters? | MethodHandle combinators |
| Framework only runs a few operations at startup? | Simple reflection may suffice |
| Task is mainly I/O or heavy business logic? | Optimize the costly part first; do not assume invocation is the bottleneck |
| API needs access control? | Design contracts, module boundaries, and authorization; do not grant implicit authority via handles |

## 19. Common errors and fixes

| Misconception/error | Why it is wrong | Fix |
| --- | --- | --- |
| Passing the receiver in the input `MethodType` of `findVirtual` | `findVirtual` prepends the receiver to the handle's type automatically | Declare only the instance method's actual parameters |
| Using `void` return type when calling an `int`-returning handle via `invokeExact` | Return type is part of the call-site descriptor | Cast/receive the exact return type or adapt explicitly |
| Expecting `invokeExact` to box/widen automatically | It requires exact descriptor matching | Use `invoke`/`asType` if valid adaptation is needed |
| Thinking `invoke` will search for another overload | The handle already points to a specific target | Look up the target with exact name/signature |
| Thinking `lookup.in(Target.class)` grants private access | `in` never escalates privileges | Use `privateLookupIn` with valid rights and module `opens` |
| Calling `publicLookup()` to get private methods | Public lookup lacks those rights | Access only public APIs or grant controlled permissions |
| Thinking `setAccessible(true)` or `privateLookupIn` bypasses JPMS | Strong encapsulation is still enforced | Export/open packages properly and establish read edges |
| Assuming `unreflect(Method)` skips all access checks | Still requires a sufficiently privileged Lookup | Verify caller and member permissions |
| Caching bound handles in a static map forgetting object lifetimes | Handles keep receivers/classes reachable | Design cache lifecycles; evict when unused |
| Reading annotations with pure MethodHandles | MethodHandles are callables, offering no metadata discovery APIs | Use the Reflection API |
| Using VarHandle without understanding memory ordering | Can introduce races or broken invariants | Use Atomic classes/concurrent collections or proper concurrency design |
| Benchmarking lookup + invoke every iteration and concluding the API is slow | Measures unrepresentative repeated lookup cost | Cache handles and benchmark the hot path |
| Catching `InvocationTargetException` around `invokeExact` | Target exceptions are not wrapped by Reflection API | Catch and handle target errors directly |
| Thinking MethodHandle replaces authorization | Being able to call a target does not mean the business caller is authorized | Control operations and arguments at boundaries |

## 20. Self-check questions

**1.** What handle type does `findVirtual(String.class, "length", MethodType.methodType(int.class))` return?

**Answer:** `(String)int`; a `String` receiver parameter is prepended when invoking the handle.

**2.** How does `invokeExact` differ from `invoke`?

**Answer:** `invokeExact` requires the call-site descriptor to match `handle.type()` exactly, including return type. `invoke` can adapt types according to `asType` rules.

**3.** Can `MethodHandles.lookup()` always find private methods of any class?

**Answer:** No. Permissions depend on caller/nest/module/visibility. `privateLookupIn` must also obey permission rules and JPMS `opens`.

**4.** A framework wants to list all methods annotated with `@Action`: which API should it use?

**Answer:** Reflection to discover annotations; a MethodHandle can be created afterward if repeated invocation is needed.

**5.** When is `VarHandle` appropriate?

**Answer:** When needing field/array access with specific access modes and memory semantics, especially atomic/volatile operations; not needed for ordinary properties.

**6.** Can a handle returned by `bindTo(receiver)` affect GC?

**Answer:** Yes. The handle retains a reference to the bound receiver, so long-term caching of the handle can extend the receiver's lifetime.

## 21. Checklist for adopting MethodHandle in real systems

- [ ] Is there a clear technical reason to use dynamic invocation instead of direct calls/lambdas?
- [ ] Is the input `MethodType` accurate: return type, primitive/reference, static/instance?
- [ ] Is it understood that the receiver is the first parameter of a virtual handle?
- [ ] Does the caller hold a `Lookup` with appropriate privileges without granting overly broad permissions?
- [ ] Are JPMS `requires`, `exports`, and `opens` placed on the right modules and packages?
- [ ] Do all `invokeExact` call sites have exact parameter and return types?
- [ ] Are lookup, adaptation, and target execution errors handled separately?
- [ ] If reading annotations, are the Reflection API and valid retention used?
- [ ] Are handles cached with proper lifecycles, avoiding unintended retention of objects/class loaders?
- [ ] Are operations callable via untrusted input restricted?
- [ ] Have realistic workloads been benchmarked before optimizing on the expectation that MethodHandle is faster?
- [ ] Has the call path been tested in modular JARs resembling production?

**Remember:** *`MethodType` states what types a handle accepts and returns; `Lookup` determines which handles you have permission to create; `MethodHandle` represents an invokable and composable operation*. Reflection discovers, MethodHandle executes and composes in a controlled way — the two APIs complement each other rather than being mutually exclusive alternatives.

## Official references

- [Java SE 27 API — `MethodHandle`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): method types, `invokeExact`, `invoke`, `invokeWithArguments`, adaptation, and exceptions.
- [Java SE 27 API — `MethodHandles`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html): lookup factories and combinators.
- [Java SE 27 API — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): lookup context, access modes, `findVirtual`, `findStatic`, `findConstructor`, `privateLookupIn`, and `unreflect`.
- [Java SE 27 API — `MethodType`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodType.html): JVM method signature types.
- [Java SE 27 API — `VarHandle`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): field/array access modes and memory ordering.
- [Java SE 27 API — `AccessibleObject`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html): reflection access checks and JPMS.
- [Java SE 27 API — `LambdaMetafactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/LambdaMetafactory.html): dynamically creating functional interfaces under API contracts.
- [JLS 27 §15.12.3 — Compile-Time Step 3: Is the Chosen Method Appropriate?](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.12.3): invocation rules and signature-polymorphic methods.
- [JLS 27 §7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.7): readability, exports, and opens.
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): reflection implementation change in modern JDKs.

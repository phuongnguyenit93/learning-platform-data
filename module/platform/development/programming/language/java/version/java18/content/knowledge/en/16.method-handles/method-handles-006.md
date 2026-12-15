# findConstructor(): void Type in the Lookup Request and Object Type in the Returned Handle

## 1. Purpose and Common Point of Confusion

`MethodHandles.Lookup.findConstructor(...)` belongs to the `java.lang.invoke` API and lets you look up a constructor and obtain a `MethodHandle` that creates an object when invoked. An important part of this API contract is that **two different method types** appear in the same operation:

- **The type passed for lookup** (`MethodType`): must have **return type `void`**, describing the signature of the constructor to locate.
- **The type of the returned handle** (`handle.type()`): has **return type equal to the constructed class**, because invoking the handle both creates an object and returns a reference to that object.

For example, if class `User` has constructor `User(String, int)`, the right call is:

```java
MethodType requested = MethodType.methodType(
        void.class, String.class, int.class);

MethodHandle constructor = MethodHandles.lookup()
        .findConstructor(User.class, requested);
```

However, the actual type of `constructor` will be:

```text
Constructor lookup request:  (String, int)void
Returned handle:             (String, int)User
```

Do **not** pass `MethodType.methodType(User.class, String.class, int.class)` as the `type` argument of `findConstructor()`. The `User` return type appears **only after** a successful lookup, on the returned handle.

This lesson belongs to the **MethodHandle** chapter of the `JAVA_VERSION_JAVA18` module. The module studies changes since Java 18 that remain useful on modern JDKs, including verifying Reflection and MethodHandle contracts. This content uses standard supported APIs; it does not rely on old internal implementation details or deprecated APIs.

## 2. Why Does a Constructor Involve Two Related Types?

At the Java language level, the expression:

```java
User user = new User("Lan", 21);
```

creates an object and returns a reference of type `User`. At the JVM declaration level, however, a constructor is a special initialization method `<init>` whose descriptor ends with `V` (`void`); it initializes an already-allocated object and **does not directly declare a `User` return value like a normal method**.

`findConstructor` combines object allocation with invoking the constructor. Therefore the API uses:

1. **`(String, int)void` to identify the constructor** in class `User`.
2. **`(String, int)User` to represent the object-creation invocation** on the returned `MethodHandle`.

Diagram:

```text
Lookup.findConstructor(
    User.class,
    MethodType.methodType(void.class, String.class, int.class)
)
                   │
                   │ Find constructor User(String, int)
                   ▼
          MethodHandle constructor
          type = (String, int)User
                   │
                   │ constructor.invokeExact("Lan", 21)
                   ▼
           New object: User
```

Note that `MethodType` describes an invocation signature and contains no method name. The **class to instantiate** is supplied via the `refc` argument (`User.class` in the example); the **parameter type list** and `void` reside in `type`.

### Component-by-Component Contract

| Component | Example | Meaning |
|---|---|---|
| `refc` | `User.class` | Class whose constructor is looked up |
| Input `type` | `(String,int)void` | Parameter signature of the constructor; return type **must be `void`** |
| Returned `MethodHandle` | `(String,int)User` | Invocation taking two arguments, constructing and returning a `User` |
| `handle.type().returnType()` | `User.class` | Actual result type of the handle |
| `handle.type().parameterArray()` | `String.class`, `int.class` | Parameter types matching the resolved constructor |

There is no `this` parameter or existing `User` object to pass to a constructor handle. Unlike handles pointing to **instance methods**, a constructor handle allocates a fresh receiver itself to initialize.

## 3. Complete, Self-Contained Java Example

Save the file `ConstructorHandleDemo.java` and run it on a modern JDK. The example uses only built-in JDK APIs and needs no external dependencies.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class ConstructorHandleDemo {

    public static final class User {
        private final String name;
        private final int age;

        public User(String name, int age) {
            if (age < 0) {
                throw new IllegalArgumentException("age must be >= 0");
            }
            this.name = name;
            this.age = age;
        }

        public String summary() {
            return name + " (" + age + ")";
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // Type used to LOOK UP the constructor: return type is void.
        MethodType request = MethodType.methodType(
                void.class, String.class, int.class);

        MethodHandle ctor = lookup.findConstructor(User.class, request);

        // Type of the HANDLE: return type becomes User.
        MethodType actual = ctor.type();
        System.out.println(request);                    // (String,int)void
        System.out.println(actual);                     // (String,int)User
        System.out.println(actual.returnType() == User.class);

        // invokeExact: call-site arguments and result type must match.
        User first = (User) ctor.invokeExact("Lan", 21);
        System.out.println(first.summary());

        // The handle can be reused to instantiate multiple new objects.
        User second = (User) ctor.invokeExact("Minh", 24);
        System.out.println(second.summary());
        System.out.println(first == second);
    }
}
```

Expected output:

```text
(String,int)void
(String,int)User
true
Lan (21)
Minh (24)
false
```

In the statement:

```java
User first = (User) ctor.invokeExact("Lan", 21);
```

the `(User)` cast directly on the `invokeExact(...)` call is critical: it sets the call-site return type to `User`. The literal `21` has type `int`, so the call-site signature is `(String,int)User` and matches `ctor.type()`.

The code also shows that the handle returns **a new object on every invocation**: `first == second` is `false`. `findConstructor(...)` only locates and prepares the handle; it does **not** instantiate a `User` during lookup.

### Checking the Contract with Type Comparisons

```java
MethodType lookupType = MethodType.methodType(
        void.class, String.class, int.class);

MethodHandle ctor = MethodHandles.lookup()
        .findConstructor(User.class, lookupType);

MethodType expectedHandleType = MethodType.methodType(
        User.class, String.class, int.class);

System.out.println(lookupType.returnType() == void.class); // true
System.out.println(ctor.type().equals(expectedHandleType)); // true
System.out.println(ctor.type().equals(lookupType));         // false
```

`MethodType` is an immutable representation of a method signature. Calling `equals(...)` compares type structure, making it suitable for verifying contracts.

## 4. Why Passing `User.class` as Return Type During Lookup Fails

For a constructor taking `(String,int)`, there are two distinct situations:

```java
// CORRECT: return type of the type passed to findConstructor is void.
lookup.findConstructor(
        User.class,
        MethodType.methodType(void.class, String.class, int.class));
```

```java
// CONTRACT VIOLATION: request return type is User.
lookup.findConstructor(
        User.class,
        MethodType.methodType(User.class, String.class, int.class));
```

The second case violates `findConstructor(...)`'s return-type precondition and throws `IllegalArgumentException`. Do not interpret that error as "no constructor returning User exists": constructors do not declare a return type like ordinary methods.

Another error is looking up a constructor with a **nonexistent parameter type list**:

```java
// User only has User(String, int), not User(String, long).
lookup.findConstructor(
        User.class,
        MethodType.methodType(void.class, String.class, long.class));
```

Since `User(String,long)` is not declared, lookup fails with `NoSuchMethodException`. `findConstructor` searches for an **exact parameter signature**; it does not implicitly convert `long.class` to `int.class` during lookup.

Points to distinguish:

| Case | Cause | Typical Outcome |
|---|---|---|
| Request has return type `User.class` | Violates contract requiring `void` return type | `IllegalArgumentException` |
| Request uses `void` properly but wrong parameter types | No matching constructor exists | `NoSuchMethodException` |
| Constructor exists but caller lacks permission | `Lookup` access check fails | `IllegalAccessException` |
| Lookup succeeds but `invokeExact` uses mismatched type | Call-site signature differs from `handle.type()` | `WrongMethodTypeException` |
| Constructor runs and throws an exception | Error raised inside target code itself | Constructor's exception propagates to caller |

The last point matters when comparing with `java.lang.reflect.Constructor.newInstance(...)`: the reflection API wraps exceptions thrown by the target constructor in `InvocationTargetException`, whereas a method handle normally propagates target exceptions directly.

## 5. `invokeExact()` Must Match the **Returned** Handle's Type, Not the Request Type

A common mistake is seeing `void.class` in the lookup request and invoking the handle as a void-returning function:

```java
MethodHandle ctor = lookup.findConstructor(
        User.class,
        MethodType.methodType(void.class, String.class, int.class));

// This call requests (String,int)void at the call site,
// whereas ctor actually has type (String,int)User.
ctor.invokeExact("Lan", 21);
```

Because `invokeExact` is *signature-polymorphic*, the call-site type is determined by how the expression is compiled. When used as a standalone statement discarding the result, the call above requests return type `void`, which differs from the handle's `User` return type. At runtime, that triggers `WrongMethodTypeException`.

Similarly, assigning the result to `Object` with an `(Object)` cast does **not** make `invokeExact` widen the return type automatically:

```java
// Requests return type Object at the call site, so it mismatches.
Object wrong = (Object) ctor.invokeExact("Lan", 21);
```

To keep `invokeExact` and store into an `Object` variable, use the `User` result signature at the call site and upcast afterward:

```java
Object correct = (Object) (User) ctor.invokeExact("Lan", 21);
```

Another option is changing the handle type via an `asType(...)` adapter, or calling `invoke(...)` for permitted conversions. These are separate mechanisms that do not alter the contract of `findConstructor()`.

### When Using `invoke()`

`invoke(...)` is also signature-polymorphic, but it can apply conversions per `asType(...)` rules instead of requiring an exact match like `invokeExact(...)`.

```java
MethodHandle ctor = lookup.findConstructor(
        User.class,
        MethodType.methodType(void.class, String.class, int.class));

// Integer is unboxed to int; User is widened to Object.
Object result = ctor.invoke("Ha", Integer.valueOf(27));

System.out.println(result instanceof User); // true
```

Not all conversions are accepted. If an argument cannot convert to the type required by the handle, invocation can still fail (for example with `WrongMethodTypeException` or `ClassCastException` depending on the situation).

### When You Want an Adapter with an Explicit Type

```java
MethodType genericType = MethodType.methodType(
        Object.class, String.class, Integer.class);

MethodHandle adapted = ctor.asType(genericType);

// After adaptation, the exact type is (String,Integer)Object.
Object value = (Object) adapted.invokeExact(
        "Ha", Integer.valueOf(27));

System.out.println(adapted.type());      // (String,Integer)Object
System.out.println(value instanceof User); // true
```

`adapted` is a handle whose caller-facing type differs from `ctor`, yet still constructs a `User` when invoked. The adapter handles unboxing `Integer` to `int` and returning the resulting reference as `Object`. If high performance is required, build and reuse the adapter instead of recreating it on every call; measure concrete effectiveness on the target JDK.

## 6. Differences Between Constructor Handles and Instance Method Handles

An ordinary instance method requires a **receiver**; a constructor handle does not take a pre-existing receiver.

Assuming `User` has a `summary()` method, we can look up both handles:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle makeUser = lookup.findConstructor(
        User.class, MethodType.methodType(
                void.class, String.class, int.class));

MethodHandle summary = lookup.findVirtual(
        User.class, "summary", MethodType.methodType(String.class));

System.out.println(makeUser.type()); // (String,int)User
System.out.println(summary.type());  // (User)String

User user = (User) makeUser.invokeExact("Lan", 21);
String text = (String) summary.invokeExact(user);
System.out.println(text);            // Lan (21)
```

In `summary`'s handle, the first parameter `User` is the receiver. In the constructor handle, `User` appears as the **return type** because the handle creates a new instance.

You can visualize it as:

```text
Constructor handle: (String, int) --> new User
Instance method:    (User)        --> String
                       ^
                 existing receiver
```

This distinction prevents mistakenly adding `User.class` to `findConstructor`'s parameter list. The `refc` argument already identifies the class to instantiate, while `type.parameterArray()` holds only the **declared constructor parameters**.

## 7. Overloaded Constructors and Resolving Signatures

Suppose a class has two constructors with different parameter lists:

```java
public static final class Service {
    private final String endpoint;
    private final int timeoutMillis;

    public Service(String endpoint) {
        this(endpoint, 1000);
    }

    public Service(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }

    public String description() {
        return endpoint + ":" + timeoutMillis;
    }
}
```

The two lookups represent two distinct contracts:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle withOneArg = lookup.findConstructor(
        Service.class, MethodType.methodType(void.class, String.class));

MethodHandle withTwoArgs = lookup.findConstructor(
        Service.class, MethodType.methodType(
                void.class, String.class, int.class));

Service a = (Service) withOneArg.invokeExact("https://example.test");
Service b = (Service) withTwoArgs.invokeExact(
        "https://example.test", 3000);

System.out.println(a.description()); // https://example.test:1000
System.out.println(b.description()); // https://example.test:3000
```

Overload resolution occurs at **handle lookup** time based on the declared parameter type list. When calling `withOneArg`, passing an extra `int` will not make the JVM switch to the two-argument constructor. Each handle has a fixed signature; to call a different constructor, look up a different handle or use a valid adapter on the desired handle.

When building `MethodType`, use exact declared primitives (`int.class` rather than `Integer.class`); `Integer` and `int` are distinct parameter types during lookup. Boxing/unboxing conversions (when permitted) occur only when **invoking or adapting** a handle, never causing lookup to choose a different constructor.

## 8. Access Privileges and Module Boundaries

`findConstructor(...)` enforces access control according to the **`MethodHandles.Lookup` object in use**. The mere existence of a constructor does not mean every caller can obtain a handle to invoke it.

- `MethodHandles.lookup()` creates a lookup with access privileges appropriate to the **caller class's context**. It does not grant blanket access to every type in the JVM.
- `MethodHandles.publicLookup()` is suitable when looking up publicly accessible members; Java Platform Module System boundaries still apply.
- `MethodHandles.privateLookupIn(targetClass, lookup)` supports obtaining a deep-access lookup when the caller holds appropriate privileges. Whether a private constructor can be found depends on the source lookup's access and the target class's package/module, particularly `opens` rules for named modules.

For instance, from another module, a `public` constructor of a `public` class in an appropriately **exported** package can be found with a lookup having adequate access. Conversely, a `private` constructor does not become accessible simply by switching from `publicLookup()` to `lookup()`.

Do not rely on JVM flags that broadly open modules or internal APIs to "force" lookups to succeed. If a system needs to instantiate objects via non-public constructors, design explicit access privileges or provide a public factory.

### Comparison with the Reflection API

| Task | Reflection API | MethodHandle API |
|---|---|---|
| Find constructor | `Class.getConstructor(...)` / `getDeclaredConstructor(...)` | `Lookup.findConstructor(refc, type)` |
| Represent signature | `Constructor<?>` holds constructor metadata, no return type like `MethodType` | Request uses `(... )void`; handle has type `(... )refc` |
| Instantiate object | `Constructor.newInstance(args...)` | `handle.invokeExact(...)` / `handle.invoke(...)` |
| Access privileges | Checked via `Constructor.newInstance` and `trySetAccessible()` | Checked according to `Lookup` privileges when finding handle |
| Exception from target constructor | Usually wrapped in `InvocationTargetException` | Normally propagated directly to caller |
| Call-site type checking | `Object...` arguments | `MethodType` and `invokeExact`/`invoke` signatures |

A `Constructor<?>` returned by `getDeclaredConstructor(...)` may represent a `private` constructor the caller is not yet permitted to invoke. Likewise, `findConstructor(...)` performs access checks before returning a handle; the two APIs serve different needs and switching APIs should not be viewed as a way to bypass access controls.

## 9. Accurate Error Handling

In practice, failures fall into three categories:

1. **Lookup request errors**: request return type is not `void`; parameter list matches no constructor.
2. **Access privilege errors**: constructor exists, yet the current lookup is not allowed to access it, including named-module rules.
3. **Invocation-time errors**: `invokeExact` signature mismatch, unconvertible argument, or exception raised by constructor logic.

Example illustrating this categorization:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

try {
    lookup.findConstructor(User.class,
            MethodType.methodType(User.class, String.class, int.class));
} catch (IllegalArgumentException invalidRequest) {
    System.out.println("Request must have void return type");
}

try {
    lookup.findConstructor(User.class,
            MethodType.methodType(void.class, String.class, long.class));
} catch (NoSuchMethodException noMatchingConstructor) {
    System.out.println("No User(String, long) constructor");
}
```

In the Section 3 example, `User`'s constructor validates `age` and throws `IllegalArgumentException` when negative. A call with a valid signature can still fail due to **business logic inside the constructor**:

```java
MethodHandle ctor = lookup.findConstructor(
        User.class,
        MethodType.methodType(void.class, String.class, int.class));

try {
    User invalid = (User) ctor.invokeExact("Lan", -1);
} catch (IllegalArgumentException fromConstructor) {
    System.out.println(fromConstructor.getMessage());
    // age must be >= 0
}
```

Having `findConstructor` return a valid handle does not mean all argument values satisfy business constraints. When diagnosing issues, first determine whether the failure happened at **lookup** or **invocation**, then decide whether to fix the signature, access setup, or input data.

## 10. Caching Handles and Performance on Modern JDKs

If a framework instantiates millions of objects of the same class, re-querying metadata and creating handles on every request adds **lookup/preparation** cost to the hot path. Typically you should:

1. Call `findConstructor` during component initialization or mapping setup.
2. Store the type-checked `MethodHandle` in a lifecycle-managed shared structure.
3. On the hot path, invoke the handle with the exact type, avoiding recreating `MethodType` or adapters unnecessarily.
4. Test call correctness and benchmark on the actual JDK before choosing among Reflection, constructor handles, or a public factory.

JEP 416 in Java 18 changed Core Reflection's internal implementation to rely on method handles, yet it does not promise `MethodHandle` is **always** faster than `Constructor.newInstance(...)` in every scenario. Performance also depends on whether the JIT can inline/fold the handle, reference storage, argument passing, boxing, adapters, warmup, and the constructor's own execution time. Do not extrapolate current speeds from old JDK measurements.

## 11. Verifying the Contract with Test Cases

The test cases below separate the **request type** from the **handle type**, avoiding testing only the returned object:

| Check | Action | Expectation |
|---|---|---|
| Request return type | `request.returnType()` | `void.class` |
| Handle return type | `ctor.type().returnType()` | `User.class` |
| Parameter list preserved | Compare `request.parameterArray()` and `ctor.type().parameterArray()` | Both `String.class`, `int.class` |
| Exact `invokeExact` call | `(User) ctor.invokeExact("Lan", 21)` | Returns a new `User` object |
| Second constructor call | Obtain two results, compare references | Two distinct references |
| Request with wrong return type | Request `(String,int)User` | `IllegalArgumentException` |
| Request with wrong parameters | Request `(String,long)void` | `NoSuchMethodException` |
| `invokeExact` with different return type | Directly receive `Object` instead of `User` | `WrongMethodTypeException` |
| Constructor rejects negative age | Call `(User) ctor.invokeExact("Lan", -1)` | `IllegalArgumentException` thrown by constructor |

Simple assertion examples; place inside a method with appropriate exception handling:

```java
MethodType request = MethodType.methodType(
        void.class, String.class, int.class);
MethodHandle ctor = MethodHandles.lookup()
        .findConstructor(User.class, request);

if (request.returnType() != void.class) {
    throw new AssertionError("Request must be void");
}
if (ctor.type().returnType() != User.class) {
    throw new AssertionError("Handle must return User");
}
if (!ctor.type().equals(
        MethodType.methodType(User.class, String.class, int.class))) {
    throw new AssertionError("Incorrect handle type");
}
```

Test on your target JDK version, especially in systems using named modules, because lookup privileges depend on encapsulation and caller context. The contract of `void` in the request and the constructed type in the handle is a stable invariant to safeguard across JDK upgrades.

## 12. Self-Check Questions

1. Why is `findConstructor(User.class, MethodType.methodType(User.class, String.class))` an invalid request even though the constructor creates a `User`?
2. Given a valid request of type `(String,int)void`, why does the returned handle have type `(String,int)User`?
3. When calling `invokeExact`, what return type must be used at the call site? What happens if `Object` is used directly instead of `User`?
4. Does `findConstructor(...)` instantiate an object as soon as lookup succeeds? Which step creates the object?
5. How does a constructor handle differ from a handle obtained via `findVirtual(...)` in receiver position and return type?
6. How do a mismatched constructor signature, insufficient access privileges, and an exception thrown by the constructor itself differ?

**Takeaway:** `findConstructor()` requires a `MethodType` with **return type `void`** to locate the right constructor; the returned `MethodHandle` has **return type equal to the class being instantiated** so invoking it creates and returns a new object. When calling `invokeExact()`, match the **actual handle's** type—never use the `void` request type to infer the invocation signature.

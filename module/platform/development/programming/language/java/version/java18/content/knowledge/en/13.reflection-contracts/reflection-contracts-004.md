# Looking Up Overloaded Methods by Exact Parameter Types Instead of Argument Runtime Types

## 1. Objective: identify the signature before reflection lookup

In the **JAVA_VERSION_JAVA18** module, the **Reflection Contracts** topic focuses on how to verify Java contracts that still apply on modern JDKs. Java 18 does not change this core principle: when using `Class.getMethod(String, Class<?>...)` or `Class.getDeclaredMethod(String, Class<?>...)`, Java **looks up by method name and exact declared parameter type list**, without re-running the compiler's overload selection algorithm based on argument values.

Suppose a public API has:

```java
public String describe(Number value);
public String describe(Object value);
```

The value `Integer.valueOf(42)` has runtime type `Integer.class`; it can be passed to a `Number` or `Object` parameter. However, neither overload above **has a declared `Integer` parameter**:

```java
Class<?> runtimeType = Integer.valueOf(42).getClass(); // Integer.class
// getMethod("describe", runtimeType) -> NoSuchMethodException
```

That is not a bug in `Integer` or reflection. The error comes from using the **runtime type of the value** instead of the **parameter type in the API signature**.

After this lesson, you will be able to:

1. Select an exact overload via the `Class<?>` of each declared parameter.
2. Distinguish `getMethod` and `getDeclaredMethod`, look up, and invoke methods.
3. Correctly handle subtypes/interfaces, primitives and wrappers, `null`, and arrays/varargs.
4. Recognize the impact of generic type erasure, bridge methods, and access permissions.
5. Write tests proving overload selection is **fixed** and repeatable on modern JDKs.

## 2. Two different mechanisms: the compiler selects overloads, reflection looks up signatures

### 2.1. Overloading in a normal Java call

When writing:

```java
Number number = Integer.valueOf(42);
service.describe(number);
```

The compiler uses the **static type** of the expression `number`, which is `Number`, to select the `describe(Number)` overload. If replaced with a variable of static type `Integer` and an overload `describe(Integer)` exists, the compiler can pick the more specific overload. This is compile-time overload resolution according to Java language rules (including allowed conversions and varargs).

After choosing the signature, instance method **overriding** can still dispatch to a subclass implementation at runtime. Overloading and overriding are two different mechanisms: one selects the signature; the other selects the implementation of the chosen signature.

### 2.2. Reflection does not select overloads from arguments

With reflection, you specify the exact signature to retrieve:

```java
Method selected = Service.class.getMethod("describe", Number.class);
Object result = selected.invoke(service, Integer.valueOf(42));
```

The `getMethod` step only matches the signature (`describe(Number)`). The `invoke` step simply calls `selected` with the `Integer` value, because `Integer` is a subtype of `Number` and can be passed to a `Number` parameter.

**No step** inside `invoke` calls `getMethod` again or re-selects `describe(Integer)`, `describe(Object)`, etc. A reflection call may pass arguments compatible with multiple overloads, yet `Method` represents **the exact single signature that was looked up**.

### 2.3. Quick comparison table

| Action | Based on what data? | Automatically chooses closest overload? |
| --- | --- | --- |
| Call `service.describe(value)` in Java code | Static type and compiler overload rules | Yes, at compile time |
| `type.getMethod("describe", Number.class)` | Name and exact `Class<?>` of declared parameter | No |
| `type.getDeclaredMethod("describe", Number.class)` | Same signature, but only within the inspected class | No |
| `method.invoke(receiver, value)` | Selected `Method` and argument passability | No |
| `value.getClass()` | Runtime type of a non-null object | Not the signature published by the API |

Practical rule: **look up by declared contract; invoke with values**.

## 3. `getMethod` and `getDeclaredMethod` differ in scope

### 3.1. `getMethod(String, Class<?>...)`

`getMethod` searches for a **public method** with the exact name and parameter type list, including public methods inherited from a superclass or interface. If no matching signature exists, it throws `NoSuchMethodException`.

```java
Method m = Example.class.getMethod(
        "process", CharSequence.class, int.class);
```

The two `Class<?>` arguments after the method name are the **declared parameter types in exact order**; they are not the types of the objects you intend to pass in `invoke`.

### 3.2. `getDeclaredMethod(String, Class<?>...)`

`getDeclaredMethod` only searches for a method **declared in that exact class**, including `private`, `protected`, package-private, and `public`, but **does not search methods that are only inherited**.

```java
Method internal = Example.class.getDeclaredMethod(
        "internal", String.class);
```

Finding a method does not mean being permitted to call it. Whether `Method.invoke` succeeds still depends on access-control checks, module relationships, and an appropriate receiver. On modern JDKs, module strong encapsulation means `setAccessible(true)` is not a universal path to call private methods in any module.

### 3.3. Return type is not part of the lookup list

`getMethod` does not accept a parameter describing the return type; retrieve the method by name + parameter types and then inspect `getReturnType()` if the contract needs to verify the result. Bridge methods or covariant return cases from the compiler may appear; do not pass a dummy return value as an "argument" to `getMethod`.

## 4. Common pitfalls: subtypes, interfaces, primitives, null, and varargs

### 4.1. Runtime subtype does not substitute for parent parameter type

```java
public String process(Number value) { return "number"; }

Number value = Integer.valueOf(7);

// Right: signature has Number.
Method found = Target.class.getMethod("process", Number.class);

// Wrong: Target does not expose process(Integer).
Target.class.getMethod("process", value.getClass());
```

At the invocation step, `found.invoke(target, value)` is still valid because `Integer` is assignable to `Number`. Lookup and invocation must be evaluated separately.

### 4.2. Interfaces further show `getClass()` is not the signature

```java
public String render(CharSequence value) {
    return value.toString();
}

String text = "hello";

// Right: method is declared with interface CharSequence.
Method m = Target.class.getMethod("render", CharSequence.class);
String result = (String) m.invoke(target, text);

// Wrong: text.getClass() is String.class, not CharSequence.class.
Target.class.getMethod("render", text.getClass());
```

This situation is especially common with `List`, `Map`, `Runnable`, proxies, or framework-generated implementations: the implementation class may change, while the API's interface signature stays stable.

### 4.3. Primitive `int.class` is not wrapper `Integer.class`

```java
public String count(int n) { return "count=" + n; }

// Right during lookup:
Method m = Target.class.getMethod("count", int.class);

// Wrong even if the actual argument later is Integer.
Target.class.getMethod("count", Integer.class);

// Right during invocation: Method.invoke can unbox Integer to int.
String result = (String) m.invoke(target, Integer.valueOf(5));
```

`int.class` and `Integer.class` are two distinct `Class` objects. **Autoboxing/unboxing can participate at the invocation step**, but it does not cause `getMethod("count", Integer.class)` to find the `count(int)` signature.

In `Method.invoke`, valid conversions include unboxing and primitive widening within the scope supported by reflection; there is no arbitrary narrowing or converting a `String` to a number just because its content looks numeric.

### 4.4. `null` has no runtime type to call `getClass()` on

```java
Object value = null;

// value.getClass() throws NullPointerException.
// Choose the specific signature from the contract:
Method m = Target.class.getMethod("render", CharSequence.class);
Object result = m.invoke(target, new Object[] { null });
```

If an API has `process(String)` and `process(Object)`, a `null` value can match both. Reflection does not infer the "best" overload from `null`; the caller itself must choose `String.class` or `Object.class`.

Caution: `Method.invoke` is a varargs method. `new Object[] { null }` makes explicit that you are passing **one argument whose value is null**, rather than a `null` argument array or zero arguments.

### 4.5. Varargs in a declaration is an array parameter in the signature

```java
public String join(String prefix, String... parts) {
    return prefix + ":" + String.join("|", parts);
}

// Reflective signature is (String, String[]), not (String, String).
Method m = Target.class.getMethod(
        "join", String.class, String[].class);

Object result = m.invoke(target,
        new Object[] { "P", new String[] { "a", "b" } });
```

`Method.invoke` does not re-run the varargs transformation of normal Java calls to pack `"a"` and `"b"` into a `String[]` for the target method. Explicitly construct the array at the declared parameter position; the outer `Object[]` is the argument list for `Method.invoke`.

### 4.6. Parameter order and count are part of the signature

`getMethod("put", String.class, Integer.class)` differs from `getMethod("put", Integer.class, String.class)`. A two-parameter signature is not the same as a one-parameter signature even if runtime values could be wrapped in an array/list. Reflection **does not reorder parameters, add default arguments, or arbitrarily convert objects**.

## 5. Program to verify overload lookup by exact signature

Save the example as `ExactOverloadLookupDemo.java` and run on JDK 18+. The program intentionally includes lookups **with no matching method** to prove lookup does not perform overload resolution based on runtime arguments.

```java
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Arrays;
import java.util.List;

public final class ExactOverloadLookupDemo {
    public static final class Target {
        public String process(Number value) {
            return "NUMBER:" + value;
        }
        public String process(Object value) {
            return "OBJECT:" + value;
        }
        public String render(CharSequence value) {
            return value == null ? "TEXT:null" : "TEXT:" + value;
        }
        public String count(int value) {
            return "COUNT:" + value;
        }
        public String widen(long value) {
            return "LONG:" + value;
        }
        public String join(String prefix, String... parts) {
            return prefix + ":" + String.join("|", parts);
        }
        public String accept(List<String> values) {
            return "LIST:" + values.size();
        }
        public String choose(String value) {
            return "STRING";
        }
        public String choose(Object value) {
            return "OBJECT";
        }
        private String secret(String text) {
            return "SECRET:" + text;
        }
    }

    public static void main(String[] args) throws Exception {
        Target receiver = new Target();
        Class<?> type = Target.class;

        // Integer can be passed to Number/Object; there is no Integer overload.
        Integer value = Integer.valueOf(42);
        expectMissing(type, "process", value.getClass());
        Method number = type.getMethod("process", Number.class);
        Method object = type.getMethod("process", Object.class);
        assertResult("NUMBER:42", number.invoke(receiver, value));
        assertResult("OBJECT:42", object.invoke(receiver, value));

        // String is an implementation of interface CharSequence.
        String text = "hello";
        expectMissing(type, "render", text.getClass());
        Method render = type.getMethod("render", CharSequence.class);
        assertResult("TEXT:hello", render.invoke(receiver, text));

        // Primitive lookup, while invoke can unbox and widen.
        expectMissing(type, "count", Integer.class);
        Method count = type.getMethod("count", int.class);
        assertResult("COUNT:5", count.invoke(receiver, Integer.valueOf(5)));
        Method widen = type.getMethod("widen", long.class);
        assertResult("LONG:5", widen.invoke(receiver, Integer.valueOf(5)));

        // Null has no runtime type: caller selects the signature.
        Method chooseString = type.getMethod("choose", String.class);
        Method chooseObject = type.getMethod("choose", Object.class);
        assertResult("STRING",
                chooseString.invoke(receiver, new Object[] { null }));
        assertResult("OBJECT",
                chooseObject.invoke(receiver, new Object[] { null }));

        // Varargs signature still has a String[] array parameter.
        Method join = type.getMethod("join", String.class, String[].class);
        if (!join.isVarArgs()) {
            throw new AssertionError("Expected varargs method");
        }
        expectMissing(type, "join", String.class, String.class);
        assertResult("P:a|b", join.invoke(receiver,
                new Object[] { "P", new String[] { "a", "b" } }));

        // List<String> is erased to List.class in the signature.
        List<String> values = List.of("a", "b");
        expectMissing(type, "accept", values.getClass());
        Method accept = type.getMethod("accept", List.class);
        assertResult("LIST:2", accept.invoke(receiver, values));

        // getDeclaredMethod sees private; getMethod only finds public.
        Method secret = type.getDeclaredMethod("secret", String.class);
        if (!Modifier.isPrivate(secret.getModifiers())) {
            throw new AssertionError("Unexpected access modifier");
        }
        expectMissing(type, "secret", String.class);

        System.out.println("EXACT_SIGNATURE_TESTS=PASS");
    }

    private static void expectMissing(
            Class<?> type, String name, Class<?>... params) throws Exception {
        try {
            type.getMethod(name, params);
            throw new AssertionError("Unexpected method: "
                    + name + Arrays.toString(params));
        } catch (NoSuchMethodException expected) {
            System.out.println("EXPECTED_NO_SUCH_METHOD=" + name);
        }
    }

    private static void assertResult(String expected, Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected " + expected + " but got " + actual);
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ExactOverloadLookupDemo.java
java ExactOverloadLookupDemo
```

The final output must contain `EXACT_SIGNATURE_TESTS=PASS`. The `EXPECTED_NO_SUCH_METHOD=...` lines are **passing negative tests**: if `getMethod` inferred `process(Number)` from `Integer.class` or `render(CharSequence)` from `String.class`, the test would fail.

The program does not use `setAccessible(true)` to invoke the private method. It only demonstrates that `getDeclaredMethod` and `getMethod` have different search scopes.

### 5.1. Why can the same `Integer` invoke two overloads?

```java
Method asNumber = Target.class.getMethod("process", Number.class);
Method asObject = Target.class.getMethod("process", Object.class);

asNumber.invoke(receiver, Integer.valueOf(42)); // process(Number)
asObject.invoke(receiver, Integer.valueOf(42)); // process(Object)
```

The same runtime argument can invoke two different implementations because **the `Method` is chosen beforehand**. If the goal is to emulate compiler overload resolution, you must build an algorithm checking convertibility, specificity, varargs, ambiguity, and `null` cases yourself. Do not do this manually if the API contract already explicitly publishes the signature.

### 5.2. Inherited public methods

```java
class Parent {
    public String show(CharSequence text) {
        return "parent:" + text;
    }
}
class Child extends Parent {}

// Right: getMethod finds public inherited method.
Method inherited = Child.class.getMethod("show", CharSequence.class);

// Does not find methods not directly declared by Child.
Child.class.getDeclaredMethod("show", CharSequence.class); // lookup error
```

In the first result, `inherited.getDeclaringClass()` is `Parent.class`. This is a distinct difference between the scope of `getMethod` and `getDeclaredMethod`, unrelated to the runtime type of passed arguments.

## 6. Generic types, erasure, and bridge methods

### 6.1. Generic parameters do not create `List<String>.class`

```java
public void save(List<String> entries) { /* ... */ }

// Runtime signature after erasure contains java.util.List.
Method m = Service.class.getMethod("save", List.class);

Class<?>[] erased = m.getParameterTypes();
java.lang.reflect.Type[] generic = m.getGenericParameterTypes();
```

`getParameterTypes()` returns `Class<?>[]` representing types after erasure (`List.class`). `getGenericParameterTypes()` can show `List<String>` from declaration metadata, yet `getMethod` still takes `List.class`. In Java, two overloads differing only in `List<String>` and `List<Integer>` cannot be declared in the same class because they have the same erasure.

`values.getClass()` for `List.of(...)` is usually an internal implementation class, not `List.class`, so it cannot replace the `save(List)` signature.

### 6.2. Bridge methods generated by the compiler

With generic interfaces or covariant returns, the compiler may generate bridge methods to preserve bytecode compatibility:

```java
interface Converter<T> {
    T convert(T input);
}
final class StringConverter implements Converter<String> {
    @Override
    public String convert(String input) {
        return input.trim();
    }
}
```

When iterating `getDeclaredMethods()`, you may encounter `convert(String)` alongside a bridge method `convert(Object)`. Check `method.isBridge()` and `method.isSynthetic()` when building a list of business methods:

```java
for (Method method : StringConverter.class.getDeclaredMethods()) {
    if (method.isBridge() || method.isSynthetic()) continue;
    // Consider only methods intentionally exposed by the API.
}
```

Do not assume a generated bridge method is a business overload declared in source code. Looking up by `Object.class` may find the bridge, but that is no substitute for selecting the intended API signature.

### 6.3. The class loader is also part of type identity

Two classes with the same fully qualified name defined by **different class loaders** are two distinct `Class<?>` objects. `getMethod` matches type identity, not type name strings. This matters in plugin frameworks and module environments:

```java
// Meaningful only if Class<?> is loaded by the API's loader.
Class<?> parameter = Class.forName(typeName);
Method found = apiType.getMethod(methodName, parameter);
```

If `typeName` is resolved through the wrong loader, lookup can fail even though the displayed name matches. Obtain `Class<?>` from the API contract or the appropriate class loader; do not arbitrarily guess the signature from a value's runtime type.

## 7. Finding a `Method` does not mean you can invoke it

The two steps have different failure categories and should not be collapsed into one generic message.

### 7.1. Lookup step

```java
Method m = Target.class.getMethod("count", int.class);
```

If **name + count + order + parameter types** is not found, `getMethod` throws `NoSuchMethodException`. Changing `int.class` to `Integer.class` changes the signature; there is no primitive/wrapper conversion during lookup.

### 7.2. Invocation step

```java
Object answer = m.invoke(target, Integer.valueOf(5));
```

Once a `Method` is obtained, `invoke` checks the receiver, access permission, argument count, and convertibility of arguments to declared types. Typical errors:

- `IllegalArgumentException`: wrong argument count; unconvertible types; or receiver is not an instance of the declaring class.
- `IllegalAccessException`: caller lacks permission to invoke the corresponding method under access checks.
- `InvocationTargetException`: **the target method itself threw an exception**; use `getCause()` to see the root error, and do not mistake it for a lookup error.
- `NullPointerException`: when invoking an instance method with a `null` receiver; or earlier if you call `value.getClass()` on `null`.

Example separating target errors from reflection errors:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

Method m = Target.class.getMethod("process", Number.class);
try {
    Object result = m.invoke(target, Integer.valueOf(42));
    System.out.println(result);
} catch (InvocationTargetException wrapped) {
    // The method was called, but code inside the method threw an error.
    Throwable cause = wrapped.getCause();
    System.err.println("Target threw: " + cause);
}
```

If `process` throws an exception internally, `invoke` wraps it in `InvocationTargetException`. That is completely different from `NoSuchMethodException`, which occurs **before there is any `Method` to call**.

### 7.3. Module boundaries on modern JDKs

`getDeclaredMethod` lets you *find* non-public methods, but permission to *invoke* is not automatic. `method.trySetAccessible()` can return `false` when a module does not open the appropriate package; `setAccessible(true)` can throw `InaccessibleObjectException` in strongly encapsulated environments.

For application code, prefer public APIs exported by modules, or design an explicit adapter/interface. Do not rely on workarounds opening entire modules in production just to invoke a private overload. This lesson focuses on choosing the **public contract**; module accessibility is an independent check.

## 8. A reusable lookup workflow

To avoid errors, separate determining the signature from obtaining runtime values:

```text
API contract description:
  methodName = "render"
  parameterTypes = [CharSequence.class]
                |
                v
type.getMethod(name, parameterTypes)
                |
                v
Fixed Method: render(CharSequence)
                |
                v
Obtain runtime value: "hello" (String)
                |
                v
method.invoke(target, value)
                |
                v
Check result or invoke error
```

If a framework uses configuration to describe signatures, it should store **declared parameter types** (or metadata allowing resolution to those `Class<?>` objects), rather than storing only a method name and inferring the signature from `arg.getClass()`.

### 8.1. Contract-based lookup helper

```java
import java.lang.reflect.Method;

static Method requirePublicMethod(
        Class<?> owner, String name, Class<?>... formalTypes)
        throws NoSuchMethodException {
    return owner.getMethod(name, formalTypes);
}

// Explicit single resolution; the Method can be cached if loader lifecycle allows.
Method formatNumber = requirePublicMethod(
        Target.class, "process", Number.class);
```

In plugin/hot-reload systems, if caching `Method`, account for class loader lifecycle; retaining a `Method` longer than necessary can pin an old class loader in memory.

### 8.2. When the signature is unknown, inspect metadata

```java
for (Method method : Target.class.getMethods()) {
    if (!method.getName().equals("process")) continue;

    System.out.println(method.toGenericString());
    System.out.println(Arrays.toString(method.getParameterTypes()));
}
```

`toGenericString()` is useful for diagnostic logs; do not parse log strings back to make application decisions. If inspection is needed, use `getParameterTypes()`, `getDeclaringClass()`, `isVarArgs()`, `isBridge()`, and `isSynthetic()` directly. When using `getMethods()`, do not assume element order is stable or reflects source declaration order.

### 8.3. When multiple overloads are compatible

For example, `process(Number)` and `process(Object)` can both accept `Integer`, yet there is no `process(Integer)` overload. If metadata only tells you the runtime value is `Integer`, that is **not enough to uniquely select** a method per business requirements.

The safe choice is requiring configuration to state explicitly whether `process(Number)` or `process(Object)` is meant. Only implement overload resolution yourself if the problem genuinely requires emulating the Java language, with a full specification and test suite for widening, boxing, varargs, null, and ambiguity.

## 9. Diagnostic and contract testing table

| Observation | Common cause | Correct fix |
| --- | --- | --- |
| `NoSuchMethodException` with `Integer.class` | Method declares `int` or `Number`, not `Integer` | Pass `int.class` or `Number.class` per signature |
| `NoSuchMethodException` with `String.class` | Method declares `CharSequence` or another interface | Pass exact `CharSequence.class` |
| `NoSuchMethodException` with class of `List.of(...)` | Method declares `List`; runtime class is an implementation | Pass `List.class` |
| `NullPointerException` when getting argument type | Argument value is `null` | Get formal type from contract; do not call `null.getClass()` |
| Cannot find `join(String, String)` | Second formal parameter is `String[]` due to varargs | Look up `String.class, String[].class` |
| `IllegalArgumentException` on `invoke` | Wrong argument count or unconvertible argument type | Build `Object[]` with exact count and compatible types |
| `getDeclaredMethod` misses inherited public method | Searches only methods declared on that class | Use `getMethod` or look up on appropriate superclass |
| `getMethod` misses private method | Searches only public methods | Use `getDeclaredMethod` for metadata; check access separately |
| `InvocationTargetException` | Target method ran and threw an exception | Inspect `getCause()` and handle business error |
| Unexpected method after listing | Compiler-generated bridge or synthetic method | Check `isBridge()`/`isSynthetic()` |
| Same class name yet lookup still fails | `Class<?>` came from a different class loader | Resolve types using the class loader owning the API |

### 9.1. Minimal verification test suite

Include both positive and negative cases:

1. **Subtype:** `Integer` invokes `process(Number)` when looked up with `Number.class`; lookup with `Integer.class` must fail if no such overload exists.
2. **Interface:** `String` invokes `render(CharSequence)`, while lookup with `String.class` must fail if `render(String)` does not exist.
3. **Primitive:** `count(int)` is looked up with `int.class` and invoked with `Integer` after unboxing; lookup with `Integer.class` must fail.
4. **Widening on invocation:** `widen(long)` can be invoked with `Integer` via unboxing + widening; lookup still must use `long.class`.
5. **Null:** explicitly choose `choose(String)` or `choose(Object)` and invoke with one null argument; do not infer type from value.
6. **Varargs:** look up `join(String, String[])` and pass `String[]`; verify `isVarArgs()`.
7. **Generics:** `accept(List<String>)` is looked up with `List.class`, not the implementation class of `List.of(...)`.
8. **Access:** `getDeclaredMethod` sees a private method; `getMethod` does not find it.
9. **Inheritance:** `getMethod` finds an inherited public method; `getDeclaredMethod` on the child does not find a method belonging only to the parent.

**Completion criterion:** every positive case invokes the right method and every negative case fails with the **expected** error, independent of method listing order or runtime names of implementation classes.

## 10. Design principles and conclusion

In real applications, reflection fits cases where classes or methods are only known at runtime, such as mapping frameworks, plugins, or adapters. However, when Java code already knows the API type, statically typed calls or interfaces are usually easier to read, compiler-checked, and easier to maintain than reflection.

When reflection is required, keep these principles:

- **The signature is the contract:** take `Class<?>` from the API's declared parameter types.
- **Values are inputs:** verify compatibility with the selected signature, but do not use `arg.getClass()` to substitute for the signature.
- **Separate lookup and invocation:** `NoSuchMethodException` differs from `IllegalArgumentException` or `InvocationTargetException`.
- **Primitives, varargs, and generics have distinct representations:** `int.class` differs from `Integer.class`; varargs are arrays; generics undergo erasure.
- **Do not rely on compiler details:** watch out for bridge/synthetic methods and class loaders in extensible systems.
- **Respect module boundaries:** being able to look up does not imply permission to invoke.
- **Write verification tests:** especially when supporting multiple JDKs, providers, or implementations of the same interface.

This is a longstanding reflection contract in Java that **continues to apply on modern JDKs**. It prevents subtle bugs where a runtime value is valid for invoking a method yet cannot be used to identify the exact overload published by the API.

### References

- [Class.getMethod / Class.getDeclaredMethod — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): looking up public and declared methods by name and parameter type list.
- [Method.invoke — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): invocation preconditions, conversions, exceptions, and `isBridge()`/`isVarArgs()`.
- [AccessibleObject — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): checking accessibility across the module system.
- [Java Language Specification — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): overload resolution in Java calls.
- [Java Language Specification — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): erasure of generic types.

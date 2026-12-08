# Null Values, Primitive Types, and Type Conversions in Advice Data (AOP)

When an **advice** receives data at a join point in **Aspect-Oriented Programming (AOP)**, that data can appear in many forms: a reference argument is `null`, a parameter declared as `int` is represented as `Integer` in an `Object[]` array, a method returns `void`, a value has a runtime type different from its declared type, or an exception is wrapped by reflection. If an advice casts blindly without distinguishing these cases, it can fail **before** the business method is called or **after** the method has already produced side effects.

Therefore, when using data in advice, three separate questions must be answered:

1. **Which join point did the pointcut select?** What are the declared signature, overload, join point kind, and applicability scope?
2. **How is data bound into the advice?** What are the AOP model's semantics for static types, runtime types, named parameters, `null`, and primitives?
3. **Does the advice preserve the contract?** If it only observes, does it forward exactly once, preserve results and exceptions, and avoid introducing `null` or incompatible types?

Different AOP mechanisms do not support the same set of join points or the same *binding* rules. This lesson explains the Java foundations and general AOP principles, using a JDK dynamic proxy to illustrate one form of interception **through interface methods**. This does not claim that proxies are equivalent to all weaving mechanisms or that there is a single shared pointcut syntax.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **`null` values**, **reference types**, **primitive types**, **wrapper classes**, and situations with no return value.
- Explain boxing/unboxing when primitive data passes through dynamic APIs such as `Object[]`, while understanding why a method's declared signature does not change.
- Resolve overloads based on declared parameter types rather than the runtime class of passed objects.
- Use reference casts, `instanceof` checks, numeric conversions, widening, and narrowing under proper conditions without masking errors.
- Analyze how `null` affects dynamic pointcuts, argument binding, `this`/`target`, return binding, and exception binding.
- Identify `NullPointerException` on unboxing, `ClassCastException` on bad casts, numeric loss from narrowing, and returning incompatible result types.
- Apply verification checks for success, failure, `null` results, primitive values, and call paths bypassing the AOP mechanism.
- Keep observational advice independent from business rules and avoid exposing sensitive data.

## 2. Four Layers of an Interception

Do not treat "advice data" as a single variable. One invocation can involve:

| Layer | Example | Meaning |
| --- | --- | --- |
| **Static signature** | `compute(int, Object)` | Parameter types and order of the method selected by Java |
| **Runtime arguments** | `[7, "A"]` in a mechanism returning `Object[]` | Values of the exact execution; `int` may be boxed as `Integer` |
| **Pointcut/binding conditions** | "select `compute(int,Object)`; bind second argument" | Determines where advice applies and which variables receive data |
| **Advice contract** | read arguments, forward, log result/error | Determines whether intended execution is preserved or altered |

For instance, a method declaring an `Object` parameter can receive a `String` object. This **does not turn that method into an overload taking `String`**. Likewise, an `Object` variable holding `Integer` does not change the signature of an `int` method into `Integer`.

A weaver may generate strongly typed code at the interception point; a dynamic proxy may transfer data via `Object[]`. Reasoning about **static types and dynamic representation** still applies, though binding details must be checked against the tool.

## 3. What `null` Is and Is Not

`null` is a special value assignable to **reference-type variables** in Java:

```java
String name = null;
Integer count = null;
Object payload = null;
```

Meanwhile, primitive-type variables cannot hold `null`:

```java
int amount = 3;
// int other = null; // Compile error.
```

**`null` is not an object.** It has no instance methods to invoke and no runtime class that can be queried with `getClass()`. The fact that `null` can be passed to a reference parameter does not mean the application accepts `null` at the business level.

### 3.1. `null` in Argument Binding

Suppose:

```java
String normalize(String text)
```

If a caller passes `null`, the advice may receive a `String` value equal to `null` **if the binding mechanism allows that case**. The advice must not immediately execute `text.length()`. It must handle or reject it according to contract:

```java
if (text == null) {
    // Record missing-data state, do not dereference.
} else {
    int length = text.length();
}
```

This snippet illustrates a check branch only; it does **not** mandate that advice automatically convert `null` to an empty string. In some business domains, those two values carry different meanings.

### 3.2. `instanceof` and `null`

The expression `value instanceof String` returns `false` if `value == null`. Thus:

```java
Object value = null;
System.out.println(value instanceof String); // false
```

Consequence in AOP: a pointcut condition **checking the runtime object type** may handle `null` differently from a condition selecting a **declared signature having a `String` parameter**. Do not assume every type expression in every pointcut language follows Java's `instanceof` rule; many AOP languages have specific binding rules when an argument is null. Read the condition specification and test directly.

### 3.3. `null` in Overloading

```java
void accept(String value);
void accept(Object value);
```

In Java, `accept(null)` selects the `String` version, because `String` is more specific than `Object` among these candidates. However, if you have `accept(String)` and `accept(Integer)`, calling `accept(null)` has no single most-specific overload and causes a compile error; `accept((String) null)` or `accept((Integer) null)` selects the method unambiguously.

Crucially: **overload selection happens on the calling-code side**. A pointcut matching the `accept(String)` signature inspects the already-selected method, rather than guessing the type of `null` at runtime.

### 3.4. `null` Is Not the Same as `void`

- Method `String find()` returning `null`: the call **returns normally**, with a reference result of `null`.
- Method `void update()` completing: **there is no result value** such as `String` or `Integer` for the caller to receive.
- Method `String find()` throwing an error: **there is no normal return value** for that invocation.

Some reflection APIs represent `Method.invoke` for a `void` method using `null`. That is an **API representation convention**, not turning `void` into a method returning a null object. Do not lump every `result == null` into the same business bucket of "not found".

## 4. Primitive Types and Wrapper Classes

Java has eight primitive types:

| Primitive Type | Wrapper | Notes |
| --- | --- | --- |
| `boolean` | `Boolean` | Not a numeric type |
| `byte` | `Byte` | 8-bit signed integer |
| `short` | `Short` | 16-bit signed integer |
| `char` | `Character` | UTF-16 code unit, not a full Unicode character in every sense |
| `int` | `Integer` | 32-bit signed integer |
| `long` | `Long` | 64-bit signed integer |
| `float` | `Float` | Single-precision floating point |
| `double` | `Double` | Double-precision floating point |

A primitive value **is not a reference object**. However, many dynamic Java APIs use `Object` or `Object[]`, so primitive values can be **boxed** into their corresponding wrappers.

```java
int raw = 12;
Integer boxed = raw;     // Autoboxing.
int again = boxed;       // Unboxing.
Object context = boxed;  // Holds Integer wrapper.
```

### 4.1. Boxing in Advice via Proxy/Reflection

An interface:

```java
interface CounterPort {
    int increment(int delta);
}
```

When a JDK dynamic proxy receives the call `increment(5)`, the `InvocationHandler` typically sees a `Method` with declared parameter type `int.class`, while the element in `Object[] args` contains `Integer.valueOf(5)`.

All of these statements are simultaneously true:

1. **The signature is still `increment(int)`.**
2. **The value is passed through `Object[]` as an `Integer` wrapper.**
3. **The primitive type can be recovered via unboxing** when the value is non-null and the wrapper matches.
4. **The number of arguments** in the array and their order must be verified before casting if the pointcut can select multiple overloads.

Illustrative example:

```java
int delta = (Integer) args[0];
```

This assumes `args != null`, there is at least one element, `args[0]` is a non-null `Integer`, and the signature matches. If another interception point slips past the filter, the assumption may fail. Do not assume every numeric `Object` can be cast to `Integer`.

### 4.2. When Is `args` `null`?

Under JDK dynamic proxy's `InvocationHandler` contract, **the argument array can be `null` when the method has no parameters**. This is a property of the proxy mechanism, not "the first argument has a null value".

Distinguish:

```text
args == null        -> may represent a zero-parameter method
args.length == 1    -> there is one element (that element might be null)
args[0] == null     -> there is an argument at index 0 whose value is null
```

If a method takes no parameters, reading `args[0]` directly can throw an error. In AOP models where advice parameters are bound by explicit signature, the tool may handle matching for you; in a hand-written interceptor, the responsibility to check lies with you.

## 5. Unboxing `null`: Failure Before Business Logic Runs

This is one of the easiest mistakes to break an advice.

```java
Integer wrapped = null;
// int value = wrapped; // Throws NullPointerException at runtime.
```

Because `int` cannot hold `null`, unboxing a `null` `Integer` to `int` throws `NullPointerException`. The error can also occur in seemingly harmless arithmetic expressions or comparisons:

```java
Integer count = null;
// if (count > 0) { ... } // Implicit unboxing -> NullPointerException.
```

If advice executes such an expression **before `proceed`**, the target method may **never be called**. In that case, the observed failure comes from the advice, not necessarily from business logic.

### 5.1. Proper Checking

If `null` is valid under the parameter contract, keep the value as a wrapper and branch explicitly:

```java
Integer count = (Integer) args[0];
if (count == null) {
    System.out.println("count is absent");
} else {
    System.out.println("count=" + count.intValue());
}
```

If `null` is invalid data, the business layer or data-validation boundary should **be responsible for deciding how to reject it**. Observational advice should not silently convert `null` to `0`, because that changes the meaning of the result.

### 5.2. `Optional` Does Not Solve Everything Either

`Optional<T>` can express value presence or absence in suitable APIs, yet does not make every Java method automatically null-safe. Nor does `Optional` replace handling primitive types, overloads, `void` results, or errors caused by proxies/weavers supplying invalid data.

When working with numbers, `OptionalInt`, `OptionalLong`, and `OptionalDouble` exist for certain API designs, but you should not change business interfaces solely to avoid null checks in advice.

## 6. Reference Casting: Cast and `instanceof`

Suppose an interceptor receives `Object value`. The following expressions have different meanings:

```java
String text = (String) value;             // Cast: fails if value is not a compatible String.
boolean isText = value instanceof String; // Runtime type check.
```

If `value == null`, casting `(String) value` **succeeds** and results in `null`; `instanceof String` is `false`. However, if `value` is `Integer`, casting to `String` throws `ClassCastException`.

A safe syntax when you truly need to read information from a `String`:

```java
if (value instanceof String text) {
    System.out.println("Length=" + text.length());
} else if (value == null) {
    System.out.println("Value is null");
} else {
    System.out.println("Other type");
}
```

This Java 17 snippet **illustrates** type checking; it is not a complete program. The `instanceof` check avoids dereferencing `null` and prevents invalid casts when the branch is not taken.

### 6.1. Casting Does Not Convert Object Types

Casting `(String) value` requires the runtime value to be compatible with `String`; it **does not convert `Integer 42` into `String "42"`**. If you genuinely need a descriptive string, `String.valueOf(value)` returns `"null"` when the reference parameter is `null`, or the object's string representation otherwise.

This distinction is especially important in logging advice: converting to a string for observation **differs** from permission to modify the argument passed to the target method.

### 6.2. Type Checking Is Not Data Validation

An object being a `String` proves only its object kind; it does not prove the string is a valid order code, non-sensitive, or permitted in logs. Likewise, an `Integer` does not mean the number lies within the business-accepted domain.

Advice should not perform authentication/authorization based on simple casts and `instanceof` if security boundaries require stronger conditions.

## 7. Numeric Conversions: Widening, Narrowing, and Wrappers

Java supports several primitive conversions, yet not every conversion is safe with respect to magnitude or precision.

### 7.1. Primitive Widening

```java
int small = 12;
long wide = small;      // Widening int -> long.
double approx = wide;   // Widening long -> double, may lose precision.
```

Calling a conversion **widening** does not mean every large integer preserves exact precision when converted to floating point. For example, `long` can hold integer values that `double` cannot represent with full precision.

### 7.2. Primitive Narrowing

```java
long large = 3_000_000_000L;
int narrow = (int) large;  // Information loss; result is no longer 3_000_000_000.
```

If an advice "normalizes" a monetary amount, identifier, or size via narrowing without checking range, data can be silently corrupted. For converting `long` to `int` when overflow detection is required, `Math.toIntExact(long)` throws `ArithmeticException` if the value does not fit in an `int`.

### 7.3. Wrappers Do Not Share Equivalent Numeric Inheritance

`Integer` and `Long` both extend `Number`, but that does **not** make casting `(Long) (Object) Integer.valueOf(5)` valid. That cast throws `ClassCastException`.

When numeric conversion is genuinely needed:

```java
Object data = Integer.valueOf(5);
long converted = ((Number) data).longValue();
```

This is a **value conversion** via `Number`, not a wrapper-to-wrapper cast. It requires checking `data != null`, `data instanceof Number`, and precision/range requirements. `Number.longValue()` does not guarantee zero information loss for all `Number` subclasses.

### 7.4. Method Signature Type Does Not Change When Widening Occurs at the Call Site

For instance, suppose there are two overloads `calculate(int)` and `calculate(long)`. The call `calculate(4)` normally selects `int` when both are available. If only `calculate(long)` exists, Java can widen `int` to `long` at the **call site**. A signature-based pointcut must match the **actual method chosen by the compiler**, rather than guessing the overload from the object type in `Object[]`.

When a proxy receives a method declared with `long`, that method's primitive argument is represented by a corresponding `Long` in the handler's array; just because the original source code had the literal `4` does not guarantee the handler receives an `Integer`.

## 8. Static and Dynamic Type Binding in Pointcuts

An AOP mechanism may allow combining:

- Conditions on **method/field signatures**;
- Conditions on **runtime types of arguments**;
- Conditions on **runtime type of the target object**, when the join point has a target;
- Binding matching facts into **advice variables**;
- Conditions on annotations, control flow, or other supported state.

However, the phrase "binding a `String`" can mean two things:

1. **Bind the argument at a specific position of a method declaring `String`**, even when `null` is permitted by contract.
2. **Match only when the actual argument has runtime type `String`**, which is a dynamic condition that may exclude `null` depending on tool semantics.

Do not conflate the two meanings. Some pointcut languages also have specific rules for primitive types, boxing, reference binding, and `null`. Syntax like `args(name)` if supported by a tool **does not necessarily** behave identically to hand-written `name instanceof T` in Java.

### 8.1. Do Not Infer "Data Availability" from Variable Names

Suppose an advice declares a parameter `String orderId`. The variable name `orderId` only has meaning if the **binding rules** have linked it to the right piece of data at the join point. Tools do not automatically hunt for a local variable with the same name in target source code.

If two parameters are both `String`, swapping binding positions may cause no type error while producing wrong data. This is a different bug from `NullPointerException` or `ClassCastException`, and requires dedicated testing.

### 8.2. Overly Broad Types Can Cause Advice to Misinterpret Information

An advice declaring a parameter of type `Object` can receive many kinds of values, including `null`. If it needs string length and casts every value to `String`, the breadth of the selector itself creates runtime risk. There are two valid strategies depending on intent:

- **Narrow the pointcut** to select only the signatures or argument types the advice is allowed to handle.
- **Keep the pointcut broad but handle types via safe branches**, without assuming every argument belongs to one class.

Whichever path you pick, do not widen a pointcut just for "easier observation" and accidentally attach behavior-changing advice to unsuitable join points.

## 9. Return Values in Advice: `null`, Primitives, and `void`

When around advice or an interceptor returns a result to the caller, the **return contract** is just as important as the input contract.

### 9.1. Methods Returning References

If a method is declared `String find()`, a `null` result may be type-valid (even if business rules forbid it). Observation-only advice should generally **return the exact result** received from the inner operation.

When logging the result, handle `null` before calling `result.toString()` or dereferencing. `String.valueOf(result)` can be safer for technical logs, though you still must protect sensitive data and string-building costs.

### 9.2. Methods Returning Primitives

If a method is declared `int count()`, the caller expects a primitive result. In a JDK dynamic proxy, the handler returns `Object`; the proxy must **unbox** the appropriate wrapper value before returning to the caller. If the handler returns **`null`** for a primitive-returning method, proxy unboxing can throw `NullPointerException`. If it returns an incompatible object type, the proxy can throw `ClassCastException`.

This means an around advice cannot treat `null` as "I do not want to intervene" for all return types. If there is no valid replacement result, you must **forward the target's exact result** or follow an explicit error-path contract.

### 9.3. `void` Methods

With `void save()`, there is no business return value. A normal proxy handler can return `null` for a `void` method under the `InvocationHandler` contract without causing the same problem as a primitive type. However, this does not turn `save()` into `Object save()`; calling code still cannot obtain a return value from a `void` method.

Distinguish three cases:

| Signature | Valid Result | Common Mistake in Advice |
| --- | --- | --- |
| `String name()` | A `String` or `null` at the Java type level | Calling `toString` on `null` |
| `int count()` | An `int` value (represented via `Integer` in proxies) | Handler returning `null` or wrong wrapper |
| `void update()` | No return value | Treating reflection API's `null` as a "business result" |

### 9.4. After-Returning and After-Throwing Are Not Interchangeable

A call returning `null` normally takes the **after-returning** branch, not **after-throwing**. If an after-returning advice requires binding a specific type, the binding condition may restrict which results the advice receives; check the technology's rules.

Conversely, if the target throws an error, there is no normal return value to bind to a result parameter. After-throwing advice can receive the error object according to the supported exception-type contract.

## 10. Casting Exceptions vs. Business Exceptions

A `ClassCastException` occurring **inside an advice body** may be a technical bug in the aspect; it does not prove the target processed bad data. An `IllegalArgumentException` occurring when `Method.invoke` receives incompatible arguments may also originate from the forwarding layer, not from the target method body.

Distinguish the sources:

| Origin | Example | Meaning |
| --- | --- | --- |
| **Binding/cast in advice** | `(String) Integer.valueOf(2)` | Wrong type assumption in advice |
| **Unboxing in advice** | `int n = (Integer) null` | Cannot convert `null` to primitive |
| **Reflection invocation** | Argument array has wrong length or type | Parameter passing error before target runs |
| **Target** | `throw new IllegalArgumentException(...)` in business code | Original error of the invoked logic |
| **Proxy result unboxing** | Handler returns `null` for `int` | Result conversion error at proxy boundary |
| **Cleanup/logging advice** | Logging code itself throws an error | May replace or mask the original error |

### 10.1. `InvocationTargetException` Is Not the Original Business Error

When using `Method.invoke`, exceptions thrown by the target method body are usually wrapped in `InvocationTargetException`. To preserve the original exception through a proxy, the handler can do:

```java
try {
    return method.invoke(target, args);
} catch (java.lang.reflect.InvocationTargetException ex) {
    throw ex.getCause();
}
```

This is a **snippet used inside a method declaring `throws Throwable`**, not a standalone program. If you only log the wrapper, the advice may misdiagnose the error kind. Still, do not catch every `Throwable` and assume it came from the target: errors originating in the advice itself or in the forwarding mechanism must also be distinguished.

### 10.2. Advice Must Not Swallow Cast Errors and Return Arbitrary Results

A dangerous pattern is:

```java
try {
    return proceed();
} catch (ClassCastException ex) {
    return null;
}
```

This is Java-style pseudocode: `proceed()` must be defined by the AOP mechanism. Returning `null` to mask an error is unsafe if the method has a primitive return type; it can also turn a programming bug into a fake business result.

The fix is to **clarify the selected points and binding types** rather than falling back arbitrarily when a bad cast is encountered.

## 11. Java 17 Example: `null`, Primitive Boxing, and Advice Results

The example below uses a **JDK dynamic proxy** to illustrate receiving data in a handler, dispatching by signature, observing `null`, controlled unboxing, and forwarding results/exceptions. Everything uses only JDK 17 with no external libraries.

Save the complete code as `AdviceDataDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class AdviceDataDemo {
    interface Calculation {
        int add(int left, int right);
        Integer doubleOrNull(Integer number);
        String describe(Object payload);
    }

    static final class Calculator implements Calculation {
        @Override
        public int add(int left, int right) {
            if (left < 0) {
                throw new IllegalArgumentException("left must be non-negative");
            }
            return left + right;
        }

        @Override
        public Integer doubleOrNull(Integer number) {
            return number == null ? null : number * 2;
        }

        @Override
        public String describe(Object payload) {
            return payload == null ? "<null>" : payload.toString();
        }
    }

    private static Object invokeTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException error) {
            throw error.getCause();
        }
    }

    static Calculation withAdvice(Calculation target) {
        return (Calculation) Proxy.newProxyInstance(
            Calculation.class.getClassLoader(),
            new Class<?>[] { Calculation.class },
            (proxy, method, args) -> {
                System.out.println("[ENTER] " + method.getName()
                        + " args=" + Arrays.toString(args));

                if (method.getName().equals("add")) {
                    if (!Arrays.equals(method.getParameterTypes(),
                            new Class<?>[] { int.class, int.class })) {
                        throw new IllegalStateException("Wrong signature");
                    }

                    // int in the signature is boxed to Integer in Object[].
                    int left = (Integer) args[0];
                    int right = (Integer) args[1];
                    System.out.println("[BIND] add=" + left + "+" + right);
                } else if (method.getName().equals("doubleOrNull")) {
                    Integer number = (Integer) args[0];
                    System.out.println("[BIND] number=" + number);
                } else if (method.getName().equals("describe")) {
                    Object payload = args[0];
                    String type = payload == null
                            ? "null" : payload.getClass().getSimpleName();
                    System.out.println("[BIND] runtimeType=" + type);
                }

                try {
                    Object result = invokeTarget(method, target, args);
                    System.out.println("[RETURN] " + String.valueOf(result));
                    return result;
                } catch (Throwable error) {
                    System.out.println("[THROW] "
                            + error.getClass().getSimpleName());
                    throw error;
                }
            }
        );
    }

    public static void main(String[] args) {
        Calculation monitored = withAdvice(new Calculator());

        System.out.println("CALLER add=" + monitored.add(2, 3));
        System.out.println("CALLER missing=" + monitored.doubleOrNull(null));
        System.out.println("CALLER double=" + monitored.doubleOrNull(4));
        System.out.println("CALLER describe=" + monitored.describe("A"));
        System.out.println("CALLER null=" + monitored.describe(null));

        try {
            monitored.add(-1, 1);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER error=" + error.getMessage());
        }

        System.out.println("DIRECT add=" + new Calculator().add(1, 1));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 AdviceDataDemo.java
java AdviceDataDemo
```

Expected output:

```text
[ENTER] add args=[2, 3]
[BIND] add=2+3
[RETURN] 5
CALLER add=5
[ENTER] doubleOrNull args=[null]
[BIND] number=null
[RETURN] null
CALLER missing=null
[ENTER] doubleOrNull args=[4]
[BIND] number=4
[RETURN] 8
CALLER double=8
[ENTER] describe args=[A]
[BIND] runtimeType=String
[RETURN] A
CALLER describe=A
[ENTER] describe args=[null]
[BIND] runtimeType=null
[RETURN] <null>
CALLER null=<null>
[ENTER] add args=[-1, 1]
[BIND] add=-1+1
[THROW] IllegalArgumentException
CALLER error=left must be non-negative
DIRECT add=2
```

### 11.1. Key Points of the Example

1. `Calculation.add(int,int)` declares primitive types. `Method.getParameterTypes()` still reports `int.class`, while the handler receives `Integer` in `Object[]`. Casting `(Integer)` and unboxing is appropriate once the signature has been verified.
2. `doubleOrNull(Integer)` uses a reference type: it can accept `null` and return `null`. Both cases go through the normal return branch, not an exception.
3. `describe(Object)` receives the string `"A"` yet its signature remains `Object`; `runtimeType=String` is information about the **value**.
4. `describe(null)` must not call `payload.getClass()` directly. The advice branches so it does not throw on `null`.
5. `add(-1,1)` shows an error thrown by the **target**, unwrapped from `InvocationTargetException` and forwarded to the caller. The advice only logs the error class and preserves the exception.
6. `new Calculator().add(1,1)` invokes the target object directly, **bypassing the proxy**, so there is no `[ENTER]` or `[RETURN]`. This illustrates proxy scope, not all AOP technologies.
7. `Arrays.toString(args)` works for an interface whose demo methods all have parameters. When extending a handler for **zero-parameter** methods, you must handle `args == null` before accessing elements.
8. The example prints caller data solely to teach binding; in real applications, protect identifiers, tokens, private contents, and potentially sensitive data.

### 11.2. Why Doesn't the Example Call the Advice a Full Pointcut?

Filtering by `method.getName()` inside the handler is just **programmer-written Java logic**. A full pointcut language can support multiple join point kinds, declaration conditions, runtime types, annotations, and composition rules. This dynamic proxy intercepts only **method calls through a representative interface**.

Thus, the example's output proves only: **if a call passes through the proxy, what data can be observed and how it can be forwarded**. It does not prove that field accesses, constructors, static/private methods, or internal calls are received by advice.

## 12. Java 17 Example: Error When a Handler Returns `null` for a Primitive

Another bug appears at the return-value boundary. To see it clearly, save the complete code as `PrimitiveReturnDemo.java`:

```java
import java.lang.reflect.Proxy;

public class PrimitiveReturnDemo {
    interface NumberPort {
        int value();
    }

    public static void main(String[] args) {
        NumberPort invalid = (NumberPort) Proxy.newProxyInstance(
                NumberPort.class.getClassLoader(),
                new Class<?>[] { NumberPort.class },
                (proxy, method, input) -> null
        );

        try {
            System.out.println(invalid.value());
        } catch (NullPointerException error) {
            System.out.println("NULL_FOR_INT NullPointerException");
        }

        NumberPort valid = (NumberPort) Proxy.newProxyInstance(
                NumberPort.class.getClassLoader(),
                new Class<?>[] { NumberPort.class },
                (proxy, method, input) -> Integer.valueOf(7)
        );

        System.out.println("VALID " + valid.value());
    }
}
```

Commands:

```bash
javac -encoding UTF-8 PrimitiveReturnDemo.java
java PrimitiveReturnDemo
```

Output:

```text
NULL_FOR_INT NullPointerException
VALID 7
```

**Why?** `NumberPort.value()` declares `int`. The handler has return type `Object`, and the proxy class must convert that value to `int`. It cannot unbox `null`; `Integer.valueOf(7)` is compatible and yields `7`.

This is JDK dynamic proxy behavior. An AOP tool with result binding and type checking during weaving may detect the error at a different time; do not assume every technology throws the same error type at the same execution point. The rule to remember is that **the return path of an advice must match the return-type contract of the join point**.

## 13. When Advice Actively Modifies Arguments

Some around advice can proceed with replacement arguments, though **that capability and its rules depend on the model**. When supported, before replacing data consider:

- Does the replacement argument match the type and contract of the selected method's parameter?
- If substituting `null` for a primitive parameter, at which stage does the mechanism reject it?
- If converting a `long` to `int`, is overflow checked?
- If replacing a wrapper with another runtime type, does the mechanism perform conversion or throw an error?
- Does modifying arguments lose transaction IDs, idempotency keys, or audit data?
- If proceeding multiple times with different values, will side effects repeat?

Never use "cast to the required type" as an arbitrary data-repair tool. `((Number) value).intValue()` can truncate fractions or overflow depending on the numeric class; it is not equivalent to domain-range validation.

### 13.1. Overload Signatures Are Not Re-Resolved Automatically

In Java, `handle(Object)` does not automatically become `handle(String)` just because an around advice replaces the argument value with a `String` object. Normally, the execution point has already been chosen based on the join point's signature/structure. If calling a different overload is required, that is **an explicit separate dispatch operation**, not a normal binding type conversion.

## 14. Generics, Type Erasure, and Bridge Methods

Java removes most generic type parameter information during compilation (*type erasure*). Consider:

```java
interface Handler<T> {
    T handle(T value);
}

class TextHandler implements Handler<String> {
    @Override
    public String handle(String value) {
        return value;
    }
}
```

This is **illustrative code**, not a standalone executable file. The compiler may generate a *bridge method* to preserve polymorphic behavior after erasure. A bytecode/reflection analysis tool may see the additional synthetic method, whereas a source reader sees only `handle(String)`.

Issues for advice:

1. `Method.getParameterTypes()` returns the erased/declared types at the reflected class level; it does not automatically recover every source generic parameter `T`.
2. A bridge `handle(Object)` point may forward to `handle(String)`; whether join points/advice count once or twice depends on the technology and woven point kinds.
3. Compiler-inserted generic casts on the execution path can throw `ClassCastException` at a different place than you expect.
4. If an advice expects `String`, distinguish pointcuts by **original interface signature**, **implementation method**, and **runtime value**.

`Method.isBridge()` and `Method.isSynthetic()` help inspect certain compiler-generated methods in Java Reflection. However, do not exclude them unconditionally from every policy; the desired point set must be defined according to business contracts and actual AOP capabilities.

## 15. `this`, `target`, and Absent Objects

Beyond `args`/result, an advice may need the executing object or the target object. Some models distinguish `this` and `target` by join point kind:

- At a method call point, the object containing the calling code and the object receiving the call can be two distinct objects.
- At an instance execution point, they can coincide per technology semantics.
- For static operations or join points without a receiver, **do not assume a target instance always exists**.
- With JDK proxies, the handler is passed a proxy reference in the `proxy` parameter, which does not mean that parameter always represents the **actual target**; the target may be an object the handler holds for forwarding.

Therefore, calling `target.getClass()` inside advice requires a real, non-null target. If the join point's metadata already suffices for logging, there is no need to dereference an object that might be absent.

## 16. Numbers, Precision, and Business Data

Casting inside advice can distort sensitive domains:

- **Monetary amounts:** `float`/`double` have limited binary representation; rounding rules and units must be clearly defined. Do not arbitrarily substitute `Double` for `BigDecimal` in a payment policy.
- **Identifiers:** converting `long` to `int` can lose data; IDs are not always quantities meant for arithmetic.
- **Durations:** `Duration`, nanoseconds, and milliseconds differ in units; narrowing can overflow.
- **Quantities:** a `null` `Integer` may mean "not provided", whereas `0` means zero was explicitly provided.
- **Rates/ratios:** converting `double` to `int` drops fractional parts without performing intended business rounding.
- **Booleans:** a `null` `Boolean` can express three-valued logic; `boolean` has only two states.

A measurement advice can convert data into an appropriate representation for an observability system, yet must **not alter business input data** without authorization.

### 16.1. Boxing Also Has a Cost

On hot call paths, allocating wrappers, argument arrays, and using reflection/proxies can add overhead. The JVM can optimize part of this, yet you should not claim "boxing always allocates" or "there is zero cost because wrappers are cached."

When performance matters, benchmark the exact execution path and AOP tool in a near-production environment; do not extrapolate cost from a single log statement or small example.

## 17. Testing Case by Case

A test matrix should verify **correct pointcut matching**, **correct binding**, and **preserved result contracts**:

| Test Case | Expectation |
| --- | --- |
| Valid `String` argument | Advice receives exact string; target runs exactly once |
| `null` reference argument | Advice does not dereference erroneously; handles per contract |
| Primitive `int` argument | Binding has declared type `int` and appropriate runtime representation |
| `null` `Integer` wrapper | No careless unboxing |
| Two overloads `f(int)`, `f(Integer)` | Pointcut selects exact intended signature |
| `Object` argument holding runtime `String` | Does not confuse `Object` signature with `String` |
| Return value `String` `null` | Normal return branch, does not report a throw |
| `void` method | Does not fabricate a non-existent result value |
| Primitive-returning method with handler returning `null` | Error detected at return-type boundary |
| Wrong wrapper cast | Error detected, not swallowed or arbitrarily replaced |
| Out-of-range `long` to `int` conversion | Overflow checked if contract requires exactness |
| Target throws exception | Advice records and forwards original error |
| Advice throws before forwarding | Target verified not to run; advice error distinguished |
| Call bypassing proxy / unwoven code | Does not assume advice was applied |
| Two concurrent calls | Data of each advice execution does not cross-contaminate |
| Sensitive data | Does not print or store values outside policy |

### 17.1. Diagnostic Procedure When `NullPointerException` Occurs in Advice

1. Identify whether `null` belongs to an **argument**, **target**, **`args` array**, **result**, or **technical context**.
2. Check the real method signature: is that parameter declared primitive or reference?
3. Check for dereferencing or **implicit unboxing**.
4. If the handler reads `args[0]`, check element count and position.
5. If `null` is in the result, check whether the method returns a reference, primitive, or `void`.
6. Determine whether the error occurred **before `proceed`**, **inside the target**, or **after receiving the result**.
7. Fix the condition/binding or null-handling contract; do not silently convert `null` into a default value when the business domain forbids it.
8. Retest paths where the pointcut does not apply as well.

### 17.2. Diagnostic Procedure for `ClassCastException`

1. Inspect the actual runtime class of the value (when non-null) and the cast's target type.
2. Inspect `Method.getParameterTypes()` along with parameter count/order; are there overloads?
3. Check which wrapper the primitive value was boxed into.
4. Distinguish **wrapper casting** from **primitive/numeric value conversion**.
5. Check generic erasure/bridges if a generic method is involved.
6. Verify whether the data was replaced by another around advice in the chain.
7. Narrow the pointcut or add proper type-handling branches; do not simply catch the error and return `null`.
8. Re-verify the result/exception and side effects of the original call.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `null` as an object with a runtime class | Bad dereference or wrong type assumption | Handle `null` separately |
| Using `instanceof T` to assert declared signature is `T` | Mistakenly matches overload taking `Object` | Check signature and runtime criteria separately |
| Casting `(Integer) args[0]` when pointcut selects all overloads | Bad cast or missing element | Filter signature / check `args` first |
| Assuming `Object[]` holds primitives directly | Misunderstands boxing mechanism | Understand corresponding wrappers |
| Unboxing a `null` `Integer` | `NullPointerException` | Check `null`, keep reference type when needed |
| Treating `int` and `Integer` as identical signatures | Wrong pointcut selected | Distinguish primitive and wrapper |
| Using `(Long) objectInteger` | `ClassCastException` | Convert numbers safely, no cross-wrapper casts |
| Narrowing `long` to `int` arbitrarily | Overflow / data loss | Check range or use `Math.toIntExact` |
| Returning `null` from handler for `int`-returning method | Proxy unboxing error | Return matching wrapper / keep original value |
| Treating `void` as a business `null` result | Wrong state recorded | Distinguish `void` signature from reference returning `null` |
| Catching all errors and returning `null` | Masks original error, breaks contract | Forward appropriate exceptions |
| Modifying parameters when asked only to log | Alters business behavior | Leave inputs/outputs intact |
| Believing correct binding means correct weaving | Misses direct call paths | Verify interception mechanism and scope |
| Logging all of `args` or `result` | Information leak | Log minimally, redact sensitive data |
| Storing call data in shared aspect fields | Context mix-up under concurrency | Use per-execution variables |

## 19. Applied Exercises and Answers

### Exercise 1 — Null and Primitives

Given:

```java
Integer x = null;
// int y = x;
```

Is the second line (if uncommented) valid at compile time, and what happens at runtime?

**Answer:** The line is syntactically and type-valid due to unboxing from `Integer` to `int`; at runtime it throws `NullPointerException` because `x` is `null`. Advice should not perform unconditional unboxing if inputs can be `null`.

### Exercise 2 — Is `null` an Error?

Method `String find()` returns `null` normally. Must after-success advice take the after-throwing branch?

**Answer:** No. That is a normal-returning invocation. Whether `null` binds to an advice parameter of a specific type depends on the technology, but you should not label a result "exception" simply because its value is `null`.

### Exercise 3 — Boxing in Proxies

A method is declared `long process(long amount)`, and the caller passes literal `3`. In a JDK proxy handler, what are typically the declared parameter type and the corresponding argument representation?

**Answer:** The target signature has parameter `long` (reflection returns `long.class`); after Java widens the primitive literal at the call to the `long` parameter, the `Object[]` element is represented as `Long`. Do not assume `Integer` simply because the original literal was an `int` value.

### Exercise 4 — Sideways Cast Between Wrappers

`Object o = Integer.valueOf(9)`. Does the expression `(Long) o` convert the value 9 into a `Long`?

**Answer:** No. It throws `ClassCastException` at runtime. If a `long` value is needed, you can use `((Number)o).longValue()` after verifying type/range, or unbox and widen under an explicit design.

### Exercise 5 — `args == null` vs. `args[0] == null`

In a JDK proxy, a zero-parameter method is invoked; the handler expects to read `args[0]`. Why is this dangerous?

**Answer:** For a zero-parameter method, the `args` array may be `null`. There is no index 0 element to read. You must match/check the signature and array shape before accessing elements.

### Exercise 6 — Primitive Return

A proxy handler for an interface with method `int total()` returns `null` to indicate "no data". What happens?

**Answer:** The proxy must unbox the result to `int`; `null` cannot be unboxed and can cause `NullPointerException`. You must honor the return-type contract; if an API needs to represent missing data, a reference type or suitable result design must be defined in the contract, not by returning arbitrary `null` in a handler.

### Exercise 7 — Runtime Type Differs from Signature

A class has `send(Object)` and `send(String)`, and calling code invokes `send((Object)"A")`. Does a pointcut selecting the signature `send(String)` apply solely because the passed object is a `String`?

**Answer:** No. The call site selects `send(Object)`; the runtime type of a value and the declared type of an overload are two different criteria. A separate dynamic condition can inspect the runtime value if supported by the technology.

### Exercise 8 — Precision

An advice receives a `long` and casts it to `(int)` before forwarding to match another API. What risks must be checked?

**Answer:** Values outside the `int` range can lose high-order bits. If this conversion is permitted, you must check range (`Math.toIntExact` when appropriate), units, business meaning, and the input contract; this should not be done in purely observational advice.

### Exercise 9 — Advice Error or Target Error?

An advice casts `args[0]` to `String`, yet the actual argument is `Integer`. Is the target method guaranteed to have run?

**Answer:** No. The cast can throw `ClassCastException` directly inside the advice before `proceed`. You must distinguish error origins by throw site and execution path, rather than blaming the target method for every exception.

### Exercise 10 — Choosing Test Cases

You have a pointcut matching the name `process`, and an advice reading element 0 as `Integer`. Name at least three cases to test.

**Answer:** Test overload `process(int)` (primitive gets boxed), `process(Integer)` with `null` (must not blindly unbox), `process(String)` (must not match or must be handled differently), and `process()` (`args` array may be `null`). Also test return values/exceptions and paths bypassing the AOP mechanism.

## 20. Takeaways

- **`null` applies only as a reference value**, not a primitive or an object with a runtime type.
- **Declared method types** and **objects representing values in handlers/advice** are two distinct layers of information; primitives may be boxed inside `Object[]`.
- `int` and `Integer` are two different types. **Unboxing `null`** causes errors, sideways casts between wrappers are not numeric conversions, and narrowing can lose information.
- **Signature-based pointcuts** differ from conditions on runtime argument types; binding semantics for `null`, primitives, and results depend on the AOP mechanism.
- Returning `null`, `void` methods, and exception-throwing paths **are not equivalent**. Methods returning primitives require a compatible value at the return boundary.
- **Observation-only advice should preserve arguments, results, exceptions, and execution counts**; if type conversion or data alteration is needed, an explicit contract is required.
- Test matching and non-matching cases, `null`, boxed primitives, overloads, conversion failures, return values, and weaving/proxy scope.

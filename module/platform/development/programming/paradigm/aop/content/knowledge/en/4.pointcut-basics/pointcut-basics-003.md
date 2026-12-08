# Matching Return Types, Parameter Lists, and Visibility in Pointcuts

## 1. Goal of Matching Method Signatures

In Aspect-Oriented Programming (AOP), a **pointcut** describes the set of *join points* (interceptable execution points) that a cross-cutting policy wants to select. For method-related join points, a common selection strategy relies on the **method signature**: method name, declaring type, return type, parameter list, and visibility.

For example, we want to time operations that return `String`, take exactly one `String` parameter, and have `public` visibility. This condition differs from "select every method with `find` in its name." Return type and parameter list distinguish groups of methods sharing the same name, while visibility helps identify observation points along the object's usage interface.

Important point: **matching a signature is not synonymous with executing advice**. An expression can describe the desired method accurately, yet the AOP mechanism in use may not be able to intercept that method. Therefore, two independent tasks must be understood:

1. **Matching:** Does the pointcut condition match the description of a join point?
2. **Interception/weaving:** Does the tool actually route that call or execution through advice?

This article discusses matching return types, parameters, and visibility in general AOP; all illustrative expressions will be clearly marked as **conceptual patterns**, because real pointcut languages are not completely identical.

## 2. What Information Makes Up a Method Signature?

Consider a Java class:

~~~java
class ProductCatalog {
    public String find(String sku) { return sku; }
    public String find(String sku, int limit) { return sku + limit; }
    protected Number total(int quantity, long price) {
        return quantity * price;
    }
    private void refreshCache() { }
}
~~~

The example above is structural illustrative code (containing no `main` to run directly).

From the signature of `find(String sku)`, we identify:

- **Visibility:** `public`.
- **Declared return type:** `String`.
- **Method name:** `find`.
- **Parameter list:** one element of type `String`.
- **Declaring class:** `ProductCatalog`.
- **Parameter variable name:** `sku`, which only helps readers understand meaning; variable names are not used to overload Java methods and are normally not required data for signature matching.

To express conditions intuitively, imagine the template:

~~~text
[visibility] [return-type] [declaring-type].[method-name]([parameter-pattern])
~~~

This is **explanatory notation**, not syntax guaranteed to work in every AOP engine. Depending on technology, a pointcut may use name patterns, conditional operators, annotations, runtime filtering expressions, or a programmatic API to carry out the same selection intent.

A method signature also does not tell us everything happening at runtime. A method can call many other methods, throw exceptions, or be overridden in a subclass. Avoid confusing "a signature describing a point" with "the business logic inside the point."

## 3. Matching Return Type: Exact or by Type Relationship?

**Declared return type** is the type appearing before the method name. For example:

~~~java
public String label() { return "ok"; }
public Object data() { return "ok"; }
public int quantity() { return 3; }
public Integer boxedQuantity() { return 3; }
public void reset() { }
~~~

These methods may all produce the same runtime kind of result on certain calls, but their *declared* return types differ. `label()` declares `String`, whereas `data()` declares `Object` even though it returns a `String` object in the example. A pointcut matching declared type `String` should not assume `data()` matches just because the current return value is a string.

### 3.1. Exact Type Match

An **exact** match condition for `String` selects methods with the corresponding declared return type, if the engine applies this rule. In Java Reflection, we can check:

~~~java
method.getReturnType() == String.class
~~~

For `void`, use `void.class`; for primitive types, `int.class` differs from `Integer.class`. The pattern `Number` differs from `int`, and `Integer` is not automatically equated with `int` when matching signatures using `Class<?>`.

### 3.2. Matching by Type Hierarchy

Another mechanism may allow conditions based on subtype or assignability. For example, `Number.class.isAssignableFrom(Integer.class)` is `true`; however, `Number.class.isAssignableFrom(int.class)` is `false`. If a tool supports broader type conditions, verify the *direction of the type relationship* and its declaration-matching behavior. Do not automatically translate reflection rules into pointcut syntax across engines.

An `Object` condition is also not synonymous with "any return type" under normal assignability rules, since primitives and `void` require separate consideration.

### 3.3. Declared Type vs. Runtime Value

`Object load()` might return `new String("x")` on the current call and another type next time. **Signature-based pointcuts** generally decide using the static description of the method, not the kind of object just returned. If a policy wants to decide based on the actual result, that can be handling logic inside **after-execution advice**, rather than the same signature-only condition.

### 3.4. Covariant Return and Bridge Methods

Java allows overriding methods to return an appropriate subtype:

~~~java
class Parent {
    Number value() { return 1; }
}
class Child extends Parent {
    @Override
    Integer value() { return 2; }
}
~~~

When inspecting declared signatures in `Parent` and `Child`, the return types differ. The compiler may also generate a **bridge method** to support polymorphism or generic erasure. A bytecode-analyzing tool may see synthetic methods that the author did not directly write. When pointcuts select by signature, verify how the engine handles bridge/synthetic methods, and whether an operation could be recorded twice. Java Reflection provides `Method.isBridge()` and `Method.isSynthetic()` for analysis.

## 4. Matching Parameter Lists: Count, Order, and Type

A method's parameters are distinguished by **count** and **types in order**. The following three methods are three different overloads:

~~~java
void send(String value) { }
void send(String value, int attempts) { }
void send(int attempts, String value) { }
~~~

If a pointcut requires exactly `(String, int)`, it matches neither `(String)` nor `(int, String)`. This is one of the most common mis-selection mistakes when method names coincide.

Some common condition forms:

| Intent | Interpretation |
| --- | --- |
| No parameters | Select methods with an empty parameter list `()` |
| Exactly one `String` | List containing a single element of type `String` |
| Exactly `(String, int)` | Two parameters in exact order and types |
| First parameter `String`, rest arbitrary | Requires a mechanism to represent a variable-length tail |
| Any parameter list | Condition unrestricted in count/types |
| Parameter in the `Number` hierarchy | Must clarify exact match vs. subtype |

Wildcard symbols like `*` or `..` frequently appear in some pointcut languages, but **their meaning and valid positions depend on the tool**. Do not assume `(..)` always means the same thing across technologies; notations like `String, ..` or `*, String` may also be supported differently.

### 4.1. Primitives Differ from Wrappers

`int` differs from `Integer`; `long` differs from `Long`. Java allows boxing/unboxing at many call sites, yet **declared parameter types** remain distinct. Selecting signature `process(Integer)` does not naturally match every `process(int)` just because Java calls can autobox.

### 4.2. Arrays and Varargs

Declaring `accept(String... values)` uses varargs on the caller side, but its reflected signature has **one parameter of type `String[]`**. You can check `Method.isVarArgs()` if you need to distinguish varargs intent; calling `getParameterTypes()` reveals an array type.

Similarly, `accept(String[])` and `accept(String...)` share the same parameter representation at the JVM signature level, so you cannot overload both declarations in the same class simply using ellipsis.

### 4.3. Generics and Type Erasure

With `List<String>` and `List<Integer>`, generic information may remain in metadata, but Java **erasure** makes both runtime parameter types `List` in many comparisons. Reflection's `getParameterTypes()` returns raw classes; `getGenericParameterTypes()` yields generic information if metadata is retained. An AOP engine may match post-erasure signatures or use generic metadata according to its own rules. Do not claim every pointcut distinguishes `List<String>` from `List<Integer>`.

### 4.4. Parameter Names Are Not a Primary Key

`pay(int amount)` and `pay(int value)` share the same overload signature by parameter types; renaming a variable does not create a new overload. In practice, parameter-name metadata may not be preserved as in source depending on compilation settings, so matching pointcuts by parameter type and order is more reliable than matching by variable name.

### 4.5. Signature Patterns Differ from Binding Actual Values

There is a difference between requiring **"only methods with a `String` parameter"** and **"only calls where the actual `String` value meets some condition."** The first relies on the signature; the second needs runtime context or conditions inside advice. Combining both requires specifying the exact selection time, especially with `null`, subtypes, and overloads.

## 5. Matching Visibility: `public`, `protected`, Package-Private, `private`

Java has four visibility levels to understand when selecting join points:

| Visibility | Declaration | Main Meaning in Java | Things to Remember When Applying Pointcuts |
| --- | --- | --- | --- |
| **public** | `public` | Broad access subject to module/type constraints | Often appears on API contracts, though not guaranteed all calls are intercepted by proxies |
| **protected** | `protected` | Access within package and subclasses per Java rules | May require interception inside class/subclass; depends on mechanism |
| **package-private** | No access modifier written | Access within the same package | Not a keyword `package-private` in source |
| **private** | `private` | Access only per Java private rules | Override-based proxies typically cannot override private methods |

**Visibility** is a property of a Java declaration; **interceptability** also depends on the AOP mechanism. An engine that only observes calls passing through a public interface cannot thereby execute advice on any `private` method inside the original object. Conversely, a bytecode-weaving system may support join points unobservable by proxies, if its join point model and weaving region allow.

### 5.1. Do Not Confuse with Other Modifiers

`static`, `final`, `abstract`, and `synchronized` are not among the four visibility levels. For instance, `public final boolean ready()` is still **public**. However, `final` can restrict proxy mechanisms that need to override methods; `static` is not a normal instance call. These details matter when evaluating interceptability, but must not substitute for filtering by `public`/`protected`/package-private/`private`.

### 5.2. Declaring Class vs. Member Actually Observed

A public method in a non-public class, an inherited method, or an overridden method can be represented differently at the caller, interface, and implementation. When applying a pointcut, determine whether the engine uses the **signature seen at the call site**, the **implementation signature**, or the **join point at execution**. Results do not always align.

With Java Reflection:

- `Class.getMethods()` returns public methods accessible via the Reflection API, including inherited members.
- `Class.getDeclaredMethods()` returns methods declared directly in the class, at all visibility levels, excluding purely inherited methods.
- `Method.getModifiers()` combined with `Modifier.isPublic()`, `isProtected()`, and `isPrivate()` checks visibility. If all three are false, it is package-private in standard Java.

Even if Reflection locates a private method, that **does not prove** an AOP tool can apply advice to every private execution.

## 6. Java 17+ Example: Testing Pointcuts Across All Three Axes

The example below uses **Reflection to simulate the signature-selection step**: each predicate represents a specific pointcut; the program lists matching methods. This is a standalone runnable Java 17+ example, **not a weaving system, nor does it run advice**. Omitting advice execution is intentional: first we must verify the **selector** accurately to avoid confusing it with the interception mechanism.

Create file `SignaturePointcutDemo.java`:

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Arrays;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class SignaturePointcutDemo {
    static class Catalog {
        public String find(String code) { return code; }
        public String find(String code, int limit) { return code + limit; }
        protected Number total(int quantity, long price) {
            return quantity * price;
        }
        private void refresh() { }
        static int version() { return 1; }
        public final boolean ready() { return true; }
    }

    static boolean types(Method method, Class<?> result, Class<?>... parameters) {
        return method.getReturnType() == result
                && Arrays.equals(method.getParameterTypes(), parameters);
    }

    static String signature(Method method) {
        String parameters = Arrays.stream(method.getParameterTypes())
                .map(Class::getSimpleName)
                .collect(Collectors.joining(", "));
        return method.getName() + "(" + parameters + ")";
    }

    static void report(String rule, Predicate<Method> pointcut) {
        String matches = Arrays.stream(Catalog.class.getDeclaredMethods())
                .filter(pointcut)
                .map(SignaturePointcutDemo::signature)
                .sorted()
                .collect(Collectors.joining(", "));
        System.out.println(rule + ": "
                + (matches.isEmpty() ? "(none)" : matches));
    }

    public static void main(String[] args) {
        report("public String(String)", method ->
                Modifier.isPublic(method.getModifiers())
                        && types(method, String.class, String.class));
        report("public String(String,int)", method ->
                Modifier.isPublic(method.getModifiers())
                        && types(method, String.class, String.class, int.class));
        report("protected Number(int,long)", method ->
                Modifier.isProtected(method.getModifiers())
                        && types(method, Number.class, int.class, long.class));
        report("private void()", method ->
                Modifier.isPrivate(method.getModifiers())
                        && types(method, void.class));
        report("public int()", method ->
                Modifier.isPublic(method.getModifiers())
                        && types(method, int.class));
        report("package-private int()", method ->
                !Modifier.isPublic(method.getModifiers())
                        && !Modifier.isProtected(method.getModifiers())
                        && !Modifier.isPrivate(method.getModifiers())
                        && types(method, int.class));
        report("public boolean()", method ->
                Modifier.isPublic(method.getModifiers())
                        && types(method, boolean.class));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 SignaturePointcutDemo.java
java SignaturePointcutDemo
~~~

Verified output:

~~~text
public String(String): find(String)
public String(String,int): find(String, int)
protected Number(int,long): total(int, long)
private void(): refresh()
public int(): (none)
package-private int(): version()
public boolean(): ready()
~~~

**Output explanation:**

1. `public String(String)` matches only `find(String)`; overload `find(String,int)` does not have exactly one parameter.
2. `public String(String,int)` selects the two-parameter overload in the exact order.
3. `protected Number(int,long)` selects `total(int,long)`, regardless of the actual number returned.
4. `private void()` selects `refresh()`, even though private methods cannot be intercepted by proxies under every mechanism. **Successful matching does not prove advice will run.**
5. `public int()` does not select `version()` because `version()` is package-private.
6. `package-private int()` selects `version()`; the `static` modifier does not make it public.
7. `public boolean()` selects `ready()` even though the method also has the `final` modifier.

`Arrays.equals(method.getParameterTypes(), parameters)` compares declared types and parameter order strictly. `getDeclaredMethods()` is used to inspect private/protected methods of `Catalog` itself. `sorted()` makes the print order deterministic, avoiding dependence on the order returned by Reflection.

To turn a predicate's selection result into a pointcut in a real AOP mechanism, you still need to bind it to **join points supported by the tool** and test advice along actual call paths. This program only verifies Java syntax and **signature-selection logic**.

## 7. Combining Three Axes in a Practical Pointcut

A pointcut can combine multiple conditions using logical AND:

~~~text
P(method) =
    method.access == PUBLIC
    AND method.declaredReturnType == String
    AND method.name == "find"
    AND method.parameterTypes == [String, int]
~~~

This is a **selection algorithm description**, not ready-to-run syntax in any particular engine. That condition selects `public String find(String,int)` while excluding `find(String)` due to parameter count, and `protected Number total(int,long)` due to name, return type, and visibility.

To select multiple signatures, use logical OR between defined conditions; to exclude utility methods, use NOT where the tool supports it. Note: overly broad pointcuts (e.g., all public methods returning `String`) can sweep in unrelated getters and helpers; overly narrow pointcuts (only one overload) can miss calls that business policy requires auditing.

A practical habit is building a **must-match / must-not-match table** before implementing:

| Method | Matches `public String find(String,int)`? | Why |
| --- | --- | --- |
| `public String find(String,int)` | Yes | All conditions match |
| `public String find(String)` | No | Missing `int` parameter |
| `protected String find(String,int)` | No | Different visibility |
| `public Object find(String,int)` | No for exact match | Different declared return type |
| `public String find(int,String)` | No | Different parameter order |
| `public String lookup(String,int)` | No | Different name |

This table illustrates an **exact-match selector on all parts**, not a conclusion about any specific pointcut syntax. When an engine allows wildcards or subtype selection, rows may produce different results under that policy.

## 8. Call and Execution Boundaries When Matching Signatures

AOP can describe two different interception points:

- **Method call join point:** where code calls a method. It is tied to the caller side and call information.
- **Method execution join point:** where the method body actually executes. It is tied to the callee/implementation side.

If a variable is declared by an interface while the actual object is an implementation, the signature seen by the caller may differ from the signature reflected on the implementation method, especially with overrides and covariant return types. Additionally, dynamic dispatch may choose a method body different from what a reader guesses from the variable name.

Illustrative example:

~~~java
interface Reader {
    Object read();
}
class JsonReader implements Reader {
    @Override
    public String read() { return "json"; }
}
~~~

By declaration, `Reader.read()` returns `Object`, while `JsonReader.read()` returns `String`. If a tool distinguishes **call** from **execution**, filtering by return type requires knowing which join point it attaches to, rather than assuming a single signature exists across every layer.

This is also why you should not take a set of Reflection predicates verbatim and assume they are equivalent to both forms of pointcuts. Reflection inspects a specific `Method`, whereas an AOP engine may define resolution rules by call site, execution site, declaring type, or runtime type.

## 9. Interception Limits by Tool

### 9.1. Selectable Does Not Mean Interceptable

A Reflection program can find `private void refresh()`. Yet an **interface-based proxy** can only intercept calls passing through its interface. If `refresh()` is only called internally on the target, the proxy never sees that path. Methods marked `final` can also pose limits for a proxy that needs to override methods, even when `public`.

A **bytecode weaving** mechanism can reach deeper inside method bodies if it truly supports the corresponding join point kind and the class lies within the woven region. You cannot infer weaving capabilities just because a tool calls itself "AOP."

### 9.2. Differences in Modifiers and Access Scope

`private`, package-private, `protected`, and `public` follow Java access rules, yet signature resolution, reflection invocation, class visibility, module boundaries, classloaders, and how proxies/weavers operate can introduce additional limits. On JDKs with strong encapsulation/modules, "knowing a `Method` exists" is not synonymous with "always permitted to access/instrument at runtime."

### 9.3. Overload, Override, Bridge, Synthetic

Name-only pointcuts easily match wrong overloads. For overrides, an engine may consider the declared signature and implementation type. For bridge/synthetic methods, check the tool's filtering rules before computing metrics or audits to avoid double counting. These are advanced details, yet they can cause bugs when cross-cutting behavior demands exact invocation counts.

### 9.4. Generics and Varargs Do Not Retain Source Form

Bytecode-level signatures can differ from how a reader interprets source with generics and varargs. Pointcut conditions must rely on the exact metadata kind the engine supports. If the engine processes erased types, trying to select `List<String>` strictly may not mean what you expect.

### 9.5. Distinguishing Static Selection from Dynamic Decisions

`return type` and `parameter types` filters based on declarations can generally be evaluated before a call runs. Runtime content checks, such as `quantity > 0`, require argument data at execution time, or handling inside advice. Do not equate **matching a method with an `int` parameter** with **filtering calls that pass a positive `int` value**.

## 10. Designing and Testing Maintainable Pointcuts

A workflow you can apply for selection along these three axes:

1. **State the exact cross-cutting behavior:** What auditing, tracing, metrics, or access constraint is desired? If the policy applies only to API interfaces, describe that boundary first.
2. **List sample signatures:** Include same-name overloads, different return types, swapped parameter orders, and different visibility levels. This is your initial verification suite.
3. **Choose type-matching rules:** Exact match, subtype, or wildcard? What do primitives, wrappers, arrays, and generics mean here?
4. **Choose the join point kind:** Call or execution, and does the method belong to an interface or implementation? Does interception support `private`/`final`/`static`?
5. **Verify matching independently:** As in the Reflection program above to clarify intended logic; when moving to an AOP engine, add real tests on the engine.
6. **Run across real boundaries:** Verify how many times advice runs on matching/non-matching calls; check direct target calls, self-invocation, and other overloads.
7. **Check results and side effects:** Purely observational advice must not accidentally alter return values, exceptions, business invocation counts, or leak sensitive data.

Minimum test table for a pointcut selecting `public String find(String,int)`:

| Test Case | Matching Expectation | Advice Expectation When Engine Supports the Point |
| --- | --- | --- |
| Call matching overload with `("X", 2)` | Match | Runs once according to policy |
| Call `find("X")` | No match | Does not run |
| Call same-name method with different visibility | No match | Does not run |
| Call same-name method with different return type | No match for exact type | Does not run |
| Call target directly bypassing proxy | Signature still matches theoretically | May not run because boundary was bypassed |
| Internal call `this.find(...)` | Signature may match | Depends on proxy/weaving; must verify |
| Bridge method or multiple advices present | Depends on selector and engine | Must not produce unintended duplicate audits |

## 11. Common Mistakes When Matching Signatures

- **Confusing `Object` with all return types:** Primitives and `void` require separate handling; distinguish exact match from assignability.
- **Relying on the type of a runtime return value:** A signature describes the *declared* type, not a specific value returned on one run.
- **Ignoring parameter order:** `(String,int)` differs from `(int,String)`.
- **Mixing up primitives and wrappers:** `int` and `Integer` are two distinct declared types.
- **Treating varargs as an arbitrary number of parameters:** `String...` corresponds to one `String[]` array parameter in the JVM.
- **Forgetting generic erasure and bridge methods:** Can cause mis-selection or duplicate recording in bytecode-based models.
- **Treating package-private as a written source modifier:** It occurs when `public`/`protected`/`private` are omitted.
- **Assuming `public` is always interceptable and `private` behaves identically across engines:** Interceptability depends on proxy/weaving and execution point.
- **Applying wildcard patterns without verifying syntax:** Symbols and semantics must come from the documentation of the tool in use.
- **Testing only predicates and skipping real advice tests:** Correct matching alone does not prove the pointcut runs along real call paths.

## 12. Self-Check Questions

**Question 1.** `public String get(String)` and `public String get(String,int)` share the same name. Which method does a pointcut requiring exactly one `String` parameter select?  
**Answer:** Only `get(String)`; the other overload has a different parameter count.

**Question 2.** `public Object get()` always returns a `String` object in a running program. Will a rule matching exact declared return type `String` select `get()`?  
**Answer:** No; the declared return type is `Object`.

**Question 3.** `private void refresh()` can be found by Reflection via `getDeclaredMethods()`. Is that enough to conclude every proxy engine can run advice on that method?  
**Answer:** No. Reflection inspects metadata; interception depends on the join point model and proxy/weaving technique.

**Question 4.** What is the main difference between `String... values` and `String[] values` when comparing JVM signatures?  
**Answer:** Both have a single parameter of type `String[]`; separate varargs metadata can be used to detect the declaration/call-site behavior.

**Question 5.** What else must be checked beyond the signature to know advice runs properly?  
**Answer:** Join point kind (call/execution), proxy/weaving scope, actual call paths, advice ordering, and invocation count.

## 13. Takeaways

Signature-matching pointcuts select methods by **return type, parameter list, and visibility**, typically combined with method name and declaring type. When writing rules, distinguish **exact match from type-relationship match**, **declared type from runtime data**, **primitives from wrappers**, **overloading from overriding**, and **signature matching from actual interception**. Designing a table of methods that must/must not be selected, and then testing on the actual AOP mechanism in use, helps advice apply to the right scope while keeping business code clean.

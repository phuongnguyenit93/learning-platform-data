# Comparing Actual Signatures Against Pointcut Expressions

## 1. Goal and Essence of Signature Comparison

When an advice fails to run, runs on the wrong method, or runs too broadly, the first question is not "is the advice written properly?" but **does the occurring join point actually match the pointcut?** To answer this, compare three independent components:

1. **Join point to intercept:** is the event under consideration a *method call* (`call`), *method execution* (`execution`), field read/write, or another event?
2. **Actual signature:** method name, declaring type, return type, parameter type list, visibility, `static`, and other details that the weaver actually sees.
3. **Pointcut expression:** signature pattern, code location conditions, runtime object/argument conditions, annotations, and boolean combinations.

A method can exist, be called successfully, and still **not** match a pointcut. Conversely, a pointcut using overly broad wildcards can match hundreds of unintended locations. This is a general AOP diagnostic problem; the examples use **AspectJ pointcut syntax** for concrete rules and verifiability. Do not extrapolate that syntax verbatim to every AOP tool: each system supports only the join point set and weaving mechanism it defines.

### Common Symptoms

- No `before()` log appears even though code inside the method executed.
- A pointcut expected to match one overload matches multiple overloads or misses an overload.
- `call(...)` and `execution(...)` pointcuts emit different event counts.
- A method invoked via an interface type, subclass, or internal call yields confusing results.
- An expression is syntactically valid yet has no matching join points in the woven class set.

**Investigation principle:** observe the actual signature and join point kind first; compare each part of the pattern; finally check weaving scope and dynamic conditions. Do not use the result of a single log line to deduce every cause.

## 2. Java Signatures, Join Point Signatures, and Where Events Occur

Consider the Java snippet:

```java
package demo;

public class OrderService {
    public String place(String code) {
        return "placed:" + code;
    }

    public String place(int number) {
        return "numeric:" + number;
    }

    public void cancel(String code) {
        System.out.println("cancel:" + code);
    }
}
```

The three methods can be distinguished by these characteristics:

| Method | Return Type | Declaring Type | Name | Parameter Types |
| --- | --- | --- | --- | --- |
| `place(String)` | `java.lang.String` | `demo.OrderService` | `place` | `java.lang.String` |
| `place(int)` | `java.lang.String` | `demo.OrderService` | `place` | `int` |
| `cancel(String)` | `void` | `demo.OrderService` | `cancel` | `java.lang.String` |

**Java distinguishes overloads by name and parameter type list**, not by return type alone. However, an AspectJ **pointcut signature pattern** can also constrain return type, modifiers, and declaring type. Hence `execution(String demo.OrderService.place(String))` is a tighter filter than `execution(* demo.OrderService.place(..))`.

A **join point** is an observable event where advice can attach, not identical to a method declaration line:

- `call(String demo.OrderService.place(String))`: matching call point, tied to the **call site** (code location making the call).
- `execution(String demo.OrderService.place(String))`: start of execution of the matching method body, tied to the **method body**.
- `get(* demo.OrderService.someField)` / `set(* demo.OrderService.someField)`: field read/write events matching the field pattern, not getter/setter calls.
- `within(demo.OrderService)` checks where the join point's code is **lexically defined**; `withincode(* demo.OrderService.place(..))` checks that the join point lies inside that method's code.

For example, the call `service.place("A01")` inside `demo.Main.main`: for a `call` join point, `within(demo.Main)` can be true while `within(demo.OrderService)` is false. For an `execution` join point of `place`, the situation reverses. Therefore, looking only at the called method name is insufficient to conclude whether an expression matches.

## 3. Reading Signature Pattern Syntax Precisely

General form for methods in AspectJ:

```text
execution(modifiers-pattern? return-type-pattern
          declaring-type-pattern?method-name-pattern(parameter-pattern)
          throws-pattern?)
```

Not every part has to be written explicitly. Examples:

| Pattern | Interpretation |
| --- | --- |
| `execution(* *(..))` | Method execution with any return type, name, and parameter count/types. |
| `execution(String demo.OrderService.place(String))` | Only methods whose specified components match the pattern. |
| `execution(* demo.OrderService.place(..))` | Any `place` overload on the matching declaring type. |
| `execution(* demo.OrderService.place())` | Only the zero-argument overload. |
| `execution(* demo.OrderService.place(*))` | Exactly one parameter, of any type. |
| `execution(* demo.OrderService.place(String, ..))` | First parameter is `String`, followed by 0 or more other parameters. |
| `execution(public !static * demo.OrderService.*(..))` | Public non-static methods within the stated type and name scope. |
| `execution(* demo..*.place(..))` | Matching types within the `demo` namespace and subpackages per type pattern rules. |

Distinguish each symbol accurately:

- `*` in return-type or name position: stands for any element at that **position**. `place*` matches names starting with `place`, not automatically limited to the exact name `place`.
- `()`: zero parameters; `(*)`: **one** parameter of any type; `(..)`: **0 or more** parameters of any type; `(String, ..)`: one or more parameters, where the first must be `String`.
- `..` in a **package/type pattern** works differently from `..` in a **parameter list**. Do not read every `..` as a generic wildcard.
- `+` in a *type pattern*, e.g., `demo.BaseService+`, selects the base type and its subtypes. Do not confuse `+` with Java's addition operator.
- `!` negates permitted patterns/conditions; `&&` requires both; `||` allows either. Use parentheses to avoid precedence misunderstandings.
- Fully qualified type names like `java.lang.String` eliminate class-name ambiguity; short names should only be used when the compilation environment and imports resolve uniquely.

Common point of confusion:

```text
execution(* demo.OrderService.place(*))
execution(* demo.OrderService.place(..))
```

The first line matches both `place(String)` and `place(int)` because each method has exactly one parameter. The second line can also match zero-arg or multi-arg overloads. To select only a `String` parameter, write `String` instead of `*`.

**Return type is also part of matching.** `execution(void demo.OrderService.place(..))` does not match the two `place` methods above because they return `String`. A matching method name cannot "save" a wrong return-type pattern.

## 4. Transparent Comparison Table Before Testing

Suppose class `demo.OrderService` has only the three methods from Section 2 and all of them are woven for `execution`. Using ✓ for match:

| Pointcut | `place(String)` | `place(int)` | `cancel(String)` | Explanation |
| --- | :---: | :---: | :---: | --- |
| `execution(String demo.OrderService.place(String))` | ✓ | ✗ | ✗ | Exact name, return type, and parameter. |
| `execution(* demo.OrderService.place(..))` | ✓ | ✓ | ✗ | Name `place`, all overloads. |
| `execution(* demo.OrderService.place(*))` | ✓ | ✓ | ✗ | One parameter without type constraint. |
| `execution(* demo.OrderService.*(String))` | ✓ | ✗ | ✓ | Any name, exactly one `String` parameter. |
| `execution(void demo.OrderService.*(..))` | ✗ | ✗ | ✓ | Constrains return type to `void`. |
| `execution(* demo.OrderService.*())` | ✗ | ✗ | ✗ | No zero-parameter methods exist. |

This table checks **signature patterns**. When an actual pointcut adds `&& within(...)`, `&& args(...)`, `&& target(...)`, annotations, or `cflow(...)`, add a column for each condition; the overall expression result is the corresponding intersection/union/negation. A single false `&&` condition makes the entire pointcut fail to match.

## 5. How to Gather Evidence of Actual Signatures

### 5.1. From Source Code: Record Every Component

For each suspect method, write it out in full context:

```text
public java.lang.String demo.OrderService.place(java.lang.String)
public java.lang.String demo.OrderService.place(int)
public void demo.OrderService.cancel(java.lang.String)
```

This is a record **for analysis**, not pointcut syntax to copy verbatim. Variable names `code`, `number` do not participate in parameter type matching. Nor may you substitute the runtime value's type for the declared signature: `place(Object)` does not become `place(String)` merely because the runtime argument is a `String`.

### 5.2. Using Java Reflection to Inspect Runtime-Loaded Declarations

The following standalone program runs on JDK 17+ with no AOP libraries required:

**File `SignatureInspector.java`**

```java
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Arrays;
import java.util.Comparator;

public class SignatureInspector {
    static class Example {
        public String place(String code) { return code; }
        public String place(int number) { return Integer.toString(number); }
        protected void cancel(String code) {}
    }

    public static void main(String[] args) {
        Method[] methods = Example.class.getDeclaredMethods();
        Arrays.sort(methods, Comparator.comparing(Method::getName)
                .thenComparing(m -> Arrays.toString(m.getParameterTypes())));

        for (Method m : methods) {
            String params = Arrays.stream(m.getParameterTypes())
                    .map(Class::getSimpleName)
                    .reduce((a, b) -> a + ", " + b)
                    .orElse("");
            System.out.printf("%s %s %s(%s)%n",
                    Modifier.toString(m.getModifiers()),
                    m.getReturnType().getSimpleName(),
                    m.getName(),
                    params);
        }
    }
}
```

Run:

```bash
javac SignatureInspector.java
java SignatureInspector
```

Output:

```text
protected void cancel(String)
public String place(String)
public String place(int)
```

`getDeclaredMethods()` returns methods declared directly on the class, potentially including private and compiler-generated methods; **it does not automatically include inherited methods**. `getMethods()` shows accessible public methods, including inherited ones. `Method` metadata is very useful for verifying names, modifiers, return types, and parameter types; however, **Reflection does not replace observing woven join points**. A method shown by Reflection can still lack advice because it is outside weaving scope, `call` has no woven call site, or another pointcut condition fails.

When suspecting overloads, generics, or bridge methods, also print `m.isBridge()`, `m.isSynthetic()`, and `m.toGenericString()`. Further inspect bytecode with `javap -p -s -c demo.OrderService` when you need descriptors and actual invocations. In `javap`, descriptors like `Ljava/lang/String;` are JVM format, not text to paste directly into AspectJ patterns.

### 5.3. From an Already-Woven AspectJ Join Point

Inside diagnostic advice, `thisJoinPointStaticPart.getKind()` and `getSignature().toLongString()` reveal the join point kind and signature. `thisJoinPoint.getArgs()` shows the argument **values** at that event. When printing values, beware they may contain sensitive data, large objects, or `toString()` calls with side effects.

**Keep two layers of evidence separate:** Reflection/bytecode verifies members and call instructions; join point metadata verifies the event actually captured by the weaver. Do not treat either layer as absolute proof for the other.

## 6. Native AspectJ Example: Reproducing a Mismatch and Fixing the Pointcut

This example uses **AspectJ source weaving** (`.aj` file, `ajc` compiler), requiring no container/framework. Structure:

```text
demo/
  OrderService.java
  Main.java
  Trace.aj
```

**File `demo/OrderService.java`**

```java
package demo;

public class OrderService {
    public String place(String code) {
        return "placed:" + code;
    }

    public String place(int number) {
        return "numeric:" + number;
    }

    public void cancel(String code) {
        System.out.println("cancel:" + code);
    }
}
```

**File `demo/Main.java`**

```java
package demo;

public class Main {
    public static void main(String[] args) {
        OrderService service = new OrderService();
        System.out.println(service.place("A01"));
        System.out.println(service.place(7));
        service.cancel("A01");
    }
}
```

**File `demo/Trace.aj`**

```java
package demo;

public aspect Trace {
    before(): execution(String demo.OrderService.place(String)) {
        System.out.println("[pointcut] place(String)");
    }
}
```

Install an **AspectJ compiler `ajc` supporting Java 17** (AspectJ 1.9.8 or later) and ensure the matching `aspectjrt.jar` is on the classpath. On Unix-like systems with `ASPECTJ_HOME` pointing to the AspectJ installation directory, use:

```bash
ajc -17 -classpath "$ASPECTJ_HOME/lib/aspectjrt.jar" -d out demo/OrderService.java demo/Main.java demo/Trace.aj
java -cp "out:$ASPECTJ_HOME/lib/aspectjrt.jar" demo.Main
```

On Windows, change the classpath separator from `:` to `;` and use shell-appropriate environment variable syntax. This command assumes `ajc` is on `PATH`; running plain `javac` will not compile `aspect`/`before` syntax in `.aj` files.

Expected stdout of the sources above when weaving succeeds:

```text
[pointcut] place(String)
placed:A01
numeric:7
cancel:A01
```

Key observations: the advice runs before `place(String)`; `place(int)` is not intercepted despite sharing the name; `cancel(String)` is not intercepted despite sharing the parameter type. **This is evidence of pattern matching, not proof that every kind of invocation is instrumented.**

Try independent changes one by one (editing only the expression in `Trace.aj` each time, recompiling, then running):

1. `execution(* demo.OrderService.place(..))`: prints the log before **both** `place` overloads.
2. `execution(* demo.OrderService.place(String))`: logs only the `String` overload; drops the return-type constraint while keeping the parameter restriction.
3. `execution(* demo.OrderService.place())`: no log; valid expression, but no zero-parameter overload exists.
4. `execution(void demo.OrderService.place(String))`: no log; wrong return type.
5. `execution(* demo.OrderService.*(String))`: logs for `place(String)` **and** `cancel(String)`.

These experiments intentionally alter **one condition** at a time: if you change return type, name, and parameters together, you cannot tell which component altered the join point set. Record the pattern, expected join points, and actual results in a table and compare.

## 7. When the Signature Is Right Yet the Pointcut Still Fails to Match

### 7.1. Confusing `call` and `execution`

`call(...)` selects the event at the **calling** code; `execution(...)` selects entry into the **method body**. For a call site in class A calling a method on class B:

- `call(...) && within(A)` can match if the call site is in A.
- `execution(...) && within(B)` can match if the method body is defined in B.
- Weaving scope including B without A can produce different results for `execution` vs. `call`.
- One method body may run many times from many call sites; woven sites and observed event counts must be distinguished.
- `call` does not observe every control transfer the same way `execution` does: for example, `super` calls to instance methods follow special join point rules.

When diagnosing, clearly mark **the file containing the call**, **the file containing the method**, and **which classes were compiled/woven**, rather than inferring from the method name.

### 7.2. Declared Type, Interfaces, Inheritance, and Dispatch

Java has a **static type** at the call site and an **actual runtime type** of the object. Signature expressions (especially in `call`) can depend on the signature seen by the compiler at the call site; `execution` relates to the method body actually executing. Especially when methods are declared on interfaces or superclasses, collect:

- The variable type receiving the call (e.g., `Service`) and the object type (e.g., `DefaultService`).
- Where the method is declared/overridden, and the signatures of both declaration and override.
- Whether the type pattern is `BaseService`, `BaseService+`, or `ConcreteService`.
- Whether the join point is `call` or `execution` and which bytecode was woven.

Do not apply a blanket rule like "switch to the runtime class name and it will definitely match." Test a method-name-only pointcut with wildcards in a narrow scope first, then add precise type patterns.

### 7.3. `args(...)` Is Not the Parameter List of `execution(...)`

`execution(* demo.OrderService.place(String))` checks the **declared signature**. `args(String)` checks **matching argument context/runtime values at the join point** according to pointcut semantics. For example, a method declared as `handle(Object)` receiving a `String` makes dynamic argument checks differ from requiring signature `handle(String)`. This matters especially with polymorphism or `null` arguments; do not equate runtime values with declared parameter types.

Similarly, `this(SomeType)` checks the currently executing object in the join point context, whereas `target(SomeType)` checks the target object. At a method call, the two objects can differ; in a `static` context, no `this` instance exists. If `execution(...) && this(...) && target(...)` fails to match, verify each component individually rather than only the method signature.

### 7.4. Lexical Location and Control-Flow Conditions

`within(TypePattern)` filters by the lexical code defining the join point; `withincode(MethodPattern)` filters join points lexically inside the code of a specific method/constructor. `cflow(P)` selects join points in the dynamic control flow of `P` (including `P`); `cflowbelow(P)` excludes `P` itself. Thus, two calls to the same method from two different call paths can yield different results even with identical signatures.

For example, `execution(* demo.OrderService.*(..)) && cflow(execution(* demo.Main.trigger(..)))` requires both the target method and the control-flow context of `trigger`. Without a matching `trigger` on the stack, a matching signature alone is insufficient.

### 7.5. Annotations, Overloads, Varargs, and Generics

- `@annotation(Tracked)` requires annotations per supported join point rules; distinguish annotations on methods from annotations on **types**, **parameters**, or **runtime arguments**. Check annotation targets, `@Retention`, and weaving paths rather than inferring from names.
- `String... values` in Java is a varargs parameter, represented in bytecode essentially as an array `String[]`. When patterns fail to match, check the compiled signature and how the pointcut expresses the parameter type.
- For `List<String>` and `List<Integer>`, Java generics undergo **type erasure**; do not assume runtime can distinguish all type arguments as in source code. Rely on bytecode descriptors and weaver capabilities.
- Overrides with covariant return types or implementing generic interfaces can cause the compiler to generate **bridge/synthetic methods**. Reflection output or `javap -p -v` helps identify them; actual advice execution counts depend on join point, bytecode kind, version, and weaving scope.
- Constructors use different patterns from methods: e.g., `execution(demo.OrderService.new(..))` selects constructor execution; do not look for a method named `OrderService`. Field reads/writes also have dedicated patterns.
- Modifiers such as `private`/`protected`/`static` affect signature patterns and join point visibility depending on the weaving mechanism. One AOP tool not supporting private methods does not mean AspectJ syntax `execution(private * *(..))` is invalid.

## 8. Layer-by-Layer Debugging Workflow

Follow this order and record evidence at every step:

1. **Pin down the symptom:** which method should trigger advice, at call or execution, and how many times? If overloads exist, list all of them.
2. **Verify the actual running classes:** right build/classpath, right classloader, and right bytecode? If you edited source without rebuilding, all subsequent comparisons may be meaningless.
3. **Extract the signature:** read the declaration, using Reflection/`javap` if needed; record modifiers, return type, declaring type, name, parameter types, annotations, and bridge/synthetic flags.
4. **Decompose the pointcut:** mark `call`/`execution`, separate method pattern, lexical scope, runtime context, annotations, and control-flow conditions.
5. **Build a pass/fail table per component:** each `&&` conjunct gets a column. If a component fails, explain *why* without randomly editing other components.
6. **Narrow a test pattern:** in a controlled environment, start from `execution(* demo.OrderService.*(..))` on a specific target class, confirm events fire, then add name, return type, parameters, and modifiers one by one. Avoid `execution(* *(..))` across an entire live program due to excessive events and logs.
7. **Check weaving:** were target classes compiled/woven, using compile-time, post-compile, or load-time weaving, was the class loaded before the weaver became active, and did any include/exclude filter drop it? Enable weave diagnostics appropriate to the compiler/weaver, such as `ajc -showWeaveInfo` when available, instead of inferring from missing logs.
8. **Compare event counts:** build a minimal call site, run one method at a time, inspect `thisJoinPointStaticPart` at confirmed woven points. Separate pointcut bugs from advice bugs (exceptions, filters inside advice body, logger levels).
9. **Restore proper constraints:** once the cause is clear, rewrite the pointcut tightly enough, backed by matching and non-matching tests, then rerun on the real binary.

### Sample Diagnostic Sheet

```text
Target:              demo.OrderService.place(String)
Join point kind:     execution
Measured signature:  public java.lang.String demo.OrderService.place(java.lang.String)
Pointcut tested:     execution(void demo.OrderService.place(String))
Return type:         FAIL — actual String, expression requires void
Declaring type:      PASS
Method name:         PASS
Parameters:          PASS
Weaving:             class compiled/woven, verified separately
Conclusion:          pointcut mismatch due to return-type pattern
Fix:                 execution(String demo.OrderService.place(String))
```

A similar sheet applies to scope errors: `call(...) && within(demo.OrderService)` on a call inside `demo.Main` has a matching method signature yet fails lexical scope. Keep the two conclusions separate.

## 9. Fixes That Easily Introduce New Bugs

| Hasty Fix | Why It Is Dangerous | Verified Approach |
| --- | --- | --- |
| Replacing with `execution(* *(..))` and leaving it in production | Matches too broadly, floods logs, and adds overhead. | Restrict package/type first, then tighten return/name/params. |
| Switching `call` to `execution` without defining the goal | Changes event semantics and weave location, shifting when advice runs. | Decide whether you want to observe call sites or method bodies. |
| Concluding the pattern is wrong from missing logs | Class may be unwoven; advice may error or logs may be filtered. | Verify build, weaving, and test a minimal pointcut. |
| Comparing `args(String)` with `Object` parameter and calling it a contradiction | Confuses dynamic argument type with declared signature. | Record both parameter type and runtime argument type. |
| Reading `(..)` as "one parameter of any type" | Matches 0 or multiple parameters as well. | Use `(*)` when expecting exactly one parameter of any type. |
| Reading generic source code only | Erasure/bridge methods make bytecode differ from expectations. | Use Reflection and `javap` to verify the binary. |
| Assuming every method visible in Reflection gets advice | Reflection lists methods; it does not prove join points are woven. | Check weave info and run tests with concrete call sites. |

## 10. Practice Exercises and Self-Check

Given these methods (assuming they have `execution` join points within weaving scope):

```java
public String find(String id) { return id; }
public String find(long id) { return Long.toString(id); }
public void find() {}
public boolean find(String id, int limit) { return true; }
```

Predict how many methods match each expression:

1. `execution(* *.find(..))` → **4**; no constraints on return type or parameters.
2. `execution(String *.find(*))` → **2**; the two single-parameter overloads returning `String`.
3. `execution(* *.find(String))` → **1**; exactly one `String` parameter.
4. `execution(* *.find(String, ..))` → **2**; `find(String)` and `find(String, int)`.
5. `execution(void *.find())` → **1**; zero-parameter method returning `void`.

Each result is based strictly on the assumed **signature pattern**; adding context conditions or weaving limits can shrink the actual matched set. Practice by placing these methods in a separate class, weaving with an aspect, and comparing your prediction matrix against observed events.

## 11. Pre-Conclusion Checklist

- [ ] Distinguished `call`, `execution`, or another join point kind.
- [ ] Recorded the *full* signature (modifiers, return type, declaring type, name, parameter types).
- [ ] Decoded `*`, `()`, `(*)`, `(..)`, `..` in type patterns, and `+` accurately.
- [ ] Considered overloads, inheritance/interfaces, generic erasure, and bridge methods where relevant.
- [ ] Evaluated `within`, `withincode`, `this`, `target`, `args`, annotations, and `cflow` independently if present.
- [ ] Verified target classes/call sites are woven and the right binary is running.
- [ ] Tested at least one method that **must match** and one method that **must not match**.
- [ ] Fixed pointcut is narrow enough to avoid misplaced logs and unnecessary advice overhead.

**Conclusion:** signature comparison is a structured match across *join point kind + actual signature + pointcut conditions + weaving scope*. Once you know which specific component failed to match, you can fix the expression with minimal edits, predict affected methods accurately, and verify the result with a repeatable test case.

## Further Reading

- [AspectJ Programming Guide — Pointcuts](https://eclipse.dev/aspectj/doc/released/progguide/semantics-pointcuts.html): semantics of pointcut designators and signature patterns.
- [AspectJ Programming Guide — Join Points and Pointcuts](https://eclipse.dev/aspectj/doc/released/progguide/language-joinPoints.html): examples of `call`/`execution` and composite conditions.
- [AspectJ Development Guide — ajc](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html): compiler options, printing weaving info, and managing input class sets.
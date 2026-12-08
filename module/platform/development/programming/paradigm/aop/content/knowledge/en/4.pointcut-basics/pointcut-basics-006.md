# Wildcards and Tool-Specific Pattern Expressions in AOP Pointcuts

## 1. Why Do Pointcuts Need Wildcards and Pattern Expressions?

In **Aspect-Oriented Programming (AOP)**, a **pointcut** determines which **join points** are selected for applying **advice**. A join point is a point in the execution model where an AOP mechanism permits interception, such as a method call or method execution if supported by the tool.

If every method had to be specified by full name, pointcuts would become long, repetitive, and hard to maintain. **Wildcards** and **pattern expressions** allow describing a set of names, types, signatures, or program locations with general rules.

For example, a requirement might be described verbally:

> Record timing for all public methods of service classes in a group of packages, regardless of method name and parameter count.

Instead of writing dozens of expressions for individual methods, a pointcut language may provide notation to describe the corresponding set. However, **no unified wildcard set or pointcut syntax exists across all AOP solutions**. Each tool defines its own syntax, join point kinds, name/type matching rules, operator precedence, and weaving mechanism.

This article distinguishes **general principles** from **tool-specific syntax**, and then uses **AspectJ** as an example of an officially documented AOP pointcut language. The AspectJ expressions below take effect only when using a tool and weaving scope supporting those semantics; they are not standalone runnable Java code.

### Learning Outcomes

After this lesson, you should be able to:

1. Understand why wildcards are useful yet carry the risk of selecting unintended join points.
2. Distinguish name patterns, type patterns, signature patterns, and context-based conditions.
3. Read the meaning of `*`, `..`, `+`, and logical operators in **AspectJ syntax**.
4. Distinguish patterns selecting *method call* vs. *method execution*, along with the meanings of `within`, `args`, `this`, and `target`.
5. Verify the selected join point set yourself using must-match/must-not-match cases, and avoid confusing pointcut expressions with Java regex or ordinary globs.

## 2. From Selection Goal to a Pointcut Expression

Consider the reasoning flow:

```text
Policy goal
    |
    v
Which event needs interception?
    |        (call, execution, field access, ...)
    v
Which static structure needs filtering?
    |        (package, declaring type, signature, modifier, ...)
    v
Which dynamic context needs filtering?
    |        (runtime object type, argument values, control flow, ...)
    v
Pointcut expression in tool syntax
    |
    v
Weaving / interception at supported join points
    |
    v
Advice runs for executions that actually match
```

Three layers of information are easily confused:

| Layer | Example | Role |
| --- | --- | --- |
| **Point kind** | Method execution | Selects the kind of interceptable event |
| **Static pattern** | Method named `save*`, belonging to type `*Service` | Selects by program structure |
| **Dynamic condition** | Object/arguments on a specific run | Filters actual occurrences that qualify |

A wildcard such as `*` usually operates **within a grammatical position**, rather than automatically scanning every activity in the program. Before reading `*`, ask: **is it standing in for a method name, return type, type name, or parameter type?**

## 3. Example Syntax Used in This Article: AspectJ

To have verifiable semantics, this section uses pointcut expression syntax from **AspectJ**. It is an AOP language/mechanism for Java with its own pointcut model and weaving.

An expression typically takes the form:

```aspectj
execution(public * com.example.service.OrderService.placeOrder(..))
```

You can read it from the outside in:

- `execution(...)`: selects **method execution**, when the corresponding method body runs.
- `public`: requires a matching modifier.
- `*` after `public`: accepts **any return type**.
- `com.example.service.OrderService`: declaring type name in the pattern.
- `placeOrder`: method name.
- `(..)`: accepts **zero, one, or more parameters** of any types.

In the example, package/class names are **hypothetical names for explanation**; the snippet above is an **AspectJ expression**, not a Java line you can place directly inside `main()`.

Two limits to keep in mind:

1. A valid expression is **not enough** to guarantee advice runs. There must be join points of the right kind and code within weaving scope.
2. When another tool also uses `execution` or `*`, do not assume it supports all the same syntactic elements and join point kinds.

## 4. The `*` Wildcard: Meaning Depends on Position

In AspectJ type, name, and signature patterns, `*` is the basic wildcard symbol. Yet its exact reading changes with expression structure.

### 4.1. Standing In for Any Return Type

```aspectj
execution(* com.example.OrderService.find(..))
```

`*` before the type name means the method's return type can be `void`, a primitive type, or a reference type, provided the rest of the pattern matches.

If you want only methods returning `boolean`:

```aspectj
execution(boolean com.example.OrderService.isValid(..))
```

Do not confuse `*` in the **return type** position with `*` used as the **method name** in another example.

### 4.2. Standing In for the Method Name

```aspectj
execution(* com.example.OrderService.*(..))
```

The `*` right before `(..)` sits in the **method name** position, so this pattern selects method executions of any name in the corresponding type, with any return type and parameter list.

You can use `*` as part of a name:

```aspectj
execution(* com.example.OrderService.find*(..))
```

Names like `find`, `findById`, and `findAll` can match the `find*` part, whereas `save` does not. Here, `*` represents a character sequence of **zero or more characters** within the name segment permitted by the pattern.

**Be careful:** `find*` does not mean selecting only methods that are *truly read-only*. If business code has a method `findAndDelete`, it can still match by name. Name patterns do not verify business semantics.

### 4.3. Type Name Patterns

```aspectj
within(com.example.service.*Service)
```

The expression above uses `*Service` to match type names ending with `Service` in the matching package. This is a **type** pattern, not a method name pattern.

A single `*` in a type name pattern does not arbitrarily cross every package separator dot. Therefore, do not assume `com.example.service.*Service` automatically covers subpackages as well.

### 4.4. Any Single Parameter Type

```aspectj
execution(* com.example.OrderService.find(*))
```

`*` inside the parameter list, under AspectJ signature-pattern semantics, means **exact one parameter of any type**.

Comparison:

| Parameter Pattern | Meaning |
| --- | --- |
| `()` | No parameters |
| `(*)` | Exactly one parameter, any type |
| `(*,*)` | Exactly two parameters, each any type |
| `(java.lang.String)` | Exactly one `String` parameter |
| `(..)` | Any number of parameters, including none |
| `(java.lang.String,..)` | First parameter is `String`, followed by any number of parameters |

This is one of the most common mistakes: **`(*)` is not synonymous with `(..)`**.

## 5. The `..` Notation: Two Important Roles

In AspectJ syntax, `..` appears in at least two distinct contexts. Do not read every double dot loosely as "anything."

### 5.1. Skipping Zero or More Package Components in a Type Pattern

```aspectj
within(com.example.service..*)
```

In a type pattern position, `..` allows matching across package levels or nested types per AspectJ rules. Under standard intent, the pattern above includes types under the `com.example.service` namespace, including matching sublevels.

Compare:

```aspectj
within(com.example.service.*)
within(com.example.service..*)
```

The first pattern has only a single type-name wildcard in the stated package. The second allows expressing a broader scope across subpackages. This is why `..` frequently appears in package-based selection policies.

Hypothetical example:

| Type Name | `com.example.service.*` | `com.example.service..*` |
| --- | --- | --- |
| `com.example.service.OrderService` | Match | Match |
| `com.example.service.payment.PaymentService` | No | Match |
| `com.example.repository.OrderRepository` | No | No |

This meaning is described per **AspectJ type-pattern syntax**; how another tool handles nested packages may differ.

### 5.2. Skipping Zero or More Parameters in a Signature Pattern

```aspectj
execution(* com.example.OrderService.update(..))
```

In `update(..)`, `..` means a **parameter list of arbitrary length**, including empty.

```aspectj
execution(* com.example.OrderService.update(java.lang.String,..))
```

The second pattern requires **at least one parameter**, where the first parameter is `String`, and permits any additional parameters after it.

Compare four hypothetical signatures:

| Method | `update()` | `update(*)` | `update(..)` | `update(String,..)` |
| --- | --- | --- | --- | --- |
| `update()` | Yes | No | Yes | No |
| `update(String)` | No | Yes | Yes | Yes |
| `update(int)` | No | Yes | Yes | No |
| `update(String,int)` | No | No | Yes | Yes |

`String` in the table abbreviates `java.lang.String`. The table assumes all other parts of the pointcut correspond properly to the method.

### 5.3. Do Not Confuse `..` with `.*` in Regular Expressions

In Java regex, `.*` means **zero or more of any character** according to regular expression rules. In AspectJ, `..` in a **package pattern** or **parameter list** carries its own semantics.

Do not convert `com.example..*` into a Java regex and claim the match result equals the tool's pointcut. Regex can be used inside application code, yet it is a **different** pattern language.

## 6. The `+` Notation: A Type Together with Matching Subtypes

Some AspectJ expressions use `+` **after a type pattern** to represent that type and its subtypes:

```aspectj
execution(* com.example.PaymentService+.*(..))
```

Under AspectJ subtype-pattern semantics, `PaymentService+` includes `PaymentService` and matching subtypes, including implementing classes if `PaymentService` is an interface.

This is useful when a policy must apply consistently to a whole family of types. Still, distinguish:

- **The declared type the pattern targets**, such as `PaymentService+`.
- **The concrete runtime type** of the object when running, which may be an implementing class.
- **The selected join point kind**, here execution per signature pattern.

Do not assume that merely having an object of a subtype guarantees every call on it is intercepted: results also depend on weaving scope, point kind, and other conditions.

### 6.1. `+` Is Not a Method Name Wildcard

`PaymentService+` is a **subtype type pattern**. Do not use `+` arbitrarily after a method name like `find+` to express a partial name in Java regex style; that is not the corresponding semantics of this symbol in AspectJ syntax.

## 7. Logical Operators for Combining Conditions

When a single pattern is not precise enough, logical operators combine pointcuts:

- `&&` — **AND**: both conditions must hold.
- `||` — **OR**: at least one condition holds.
- `!` — **NOT**: excludes points satisfying the negated condition.
- `(...)` — uses **parentheses** to explicitly group conditions.

Example:

```aspectj
execution(* com.example..*Service.*(..))
    && !within(com.example..*Generated*)
```

This is an AspectJ expression split across lines for readability. It selects method execution points matching `*Service` while excluding join points defined inside types matching `*Generated*` via the `within` condition.

An example combining two groups:

```aspectj
execution(* com.example.order..*Service.*(..))
    || execution(* com.example.payment..*Service.*(..))
```

If you want to exclude points defined in a set of types from **both branches**, place parentheses explicitly:

```aspectj
(
    execution(* com.example.order..*Service.*(..))
    || execution(* com.example.payment..*Service.*(..))
)
&& !within(com.example..*Generated*)
```

Parentheses can decide the selected points. Instead of relying on memory of operator precedence in each DSL, writing parentheses and naming sub-pointcuts helps readers verify intent more easily.

### 7.1. Combining Broad Patterns with Exclusion Conditions

A broad pattern helps cover many places, but risks unwanted effects. Exclusion patterns improve precision **only when the exclusion set is meaningful and maintained**.

For especially important policies, prefer stable structural signals—types or annotations with clear contracts—over relying entirely on name suffixes like `*Service` or `*Generated*`.

## 8. Structured Signature Patterns: Do Not Read Them as a Single Glob

In AspectJ, a **method signature pattern** can contain positions such as:

```text
[modifiers] return-type declaring-type.method-name(parameter-patterns)
```

An example:

```aspectj
execution(public * com.example.api.*Service.find*(java.lang.String,..))
```

Reading each component:

1. `execution`: join point kind.
2. `public`: required modifier.
3. `*`: any return type.
4. `com.example.api.*Service`: type with matching name in the specified package.
5. `find*`: method name starting with `find`.
6. `java.lang.String,..`: first parameter is `String`, followed by zero or more parameters.

If one component fails to match, the entire expression fails to match. Therefore, when debugging expressions, split them into individual questions about modifiers, return type, declaring type, method name, and parameters.

### 8.1. Comparison Example by Parameter Count and Return Type

Suppose the following methods exist in `com.example.api.OrderService`:

```java
void save();
void save(String id);
boolean save(String id, int quantity);
String find(String id);
```

This is **signature illustration code**, not a standalone Java class.

| AspectJ Expression | Methods Matching in the Set Above |
| --- | --- |
| `execution(* com.example.api.OrderService.save(..))` | All three `save` methods |
| `execution(* com.example.api.OrderService.save())` | Only `save()` |
| `execution(* com.example.api.OrderService.save(*))` | Only `save(String)` |
| `execution(boolean com.example.api.OrderService.save(..))` | Only `save(String,int)` returning `boolean` |
| `execution(* com.example.api.OrderService.find*(..))` | Only `find(String)` |

Do not just read "`save` with wildcard" and ignore the wildcard's position. The `*` before the declaring type and the `*` inside parameters solve **two different requirements**.

## 9. How Do Name Patterns and Location Conditions Differ?

A pointcut can select the join point kind using `execution` or `call`, and filter static context further using `within` or `withincode`, if the tool provides those designators.

### 9.1. `execution(...)` and `call(...)`

```aspectj
execution(* com.example.PaymentGateway.pay(..))
call(* com.example.PaymentGateway.pay(..))
```

- `execution` selects **execution of the matching method body**, on the callee side.
- `call` selects **the call site invoking the matching method**, on the caller side.

A method can be called from many places. When specific call sites must be observed, `call` expresses a different requirement from `execution`. Some AOP mechanisms support only a subset of join point kinds, so you cannot swap designators and assume the tool works.

### 9.2. `within(TypePattern)` Restricts Lexical Scope

```aspectj
within(com.example.checkout..*)
```

In AspectJ semantics, `within` selects join points belonging to **code defined inside matching types**. It focuses on **location in code structure**, not "every runtime object belonging to this package."

Example selecting **calls to** `pay` originating from code inside the checkout type group:

```aspectj
call(* com.example.PaymentGateway.pay(..))
    && within(com.example.checkout..*)
```

This differs from selecting all **executions** of `pay`, because the `call` pointcut attaches to caller-side code.

### 9.3. `withincode(Signature)` Filters by Code Location Containing the Point

```aspectj
call(* com.example.PaymentGateway.pay(..))
    && withincode(* com.example.CheckoutService.checkout(..))
```

Under AspectJ semantics, the example targets call join points of `pay` inside the code defined by the matching `checkout(..)` method. `withincode` does not simply mean "every call occurring anywhere in the runtime call tree starting from `checkout`."

### 9.4. `args`, `this`, `target`, and `cflow` Are Not Just Name Wildcards

The following designators can inspect **dynamic context**:

```aspectj
args(java.lang.String,..)
this(com.example.CheckoutService)
target(com.example.PaymentGateway+)
cflow(execution(* com.example.CheckoutService.checkout(..)))
```

- `args` describes argument types/matching in the join point context; it may support binding arguments depending on declaration.
- `this` relates to the current object per AspectJ's join point model.
- `target` relates to the target object.
- `cflow` relates to **dynamic control flow**, including points occurring within the dynamic extent of a selected root point.

Do not confuse dynamic designators with wildcards based solely on class names in code. For example, `within` inspects **lexical location**, whereas `cflow` inspects **runtime call progression**. Level of support and checking cost vary by tool and woven points.

## 10. Name Patterns, Regex, and Globs: Three Different Languages

A common source of errors is carrying syntax from one language into another:

| Expression System | Example | Illustrated Meaning |
| --- | --- | --- |
| **AspectJ name pattern** | `save*` | Name with prefix `save` in an appropriate name position |
| **Java regex** | `save.*` | Regular expression matching `save` followed by zero or more characters |
| **File glob** | `*.java` | Filename ending in `.java` under the corresponding glob rules |

All three might match simple strings like `save` and `saveAll`, yet **their syntax is not interchangeable**. In regex, a dot is a special character; in AOP type-name expressions, a dot usually separates package/type components and carries different semantics.

Common false assumptions:

- **`*` does not automatically mean "everything across multiple packages."**
- **`(*)` is not synonymous with "any parameter list."**
- **`..` is not regex `.*`.**
- **`+` in a type pattern does not mean regex "one or more repetitions of a character."**
- **`?` cannot be assumed to be a single-character wildcard in every AOP DSL.**
- **`**` does not automatically mean "recursively across all packages" as in file-glob habits.**

Always consult the documentation of the exact pointcut language, including the version in use. Examples of AspectJ in this article illustrate one **concrete** syntax set, not an absolute representative for all tools.

## 11. Runnable Java 17 Example: Selecting Methods by Name Pattern and Parameter Count

To verify the idea of **a pattern expression selecting a set of methods**, we can use plain JDK with `java.lang.reflect.Proxy`. This example constructs a `save*`-style name rule by checking the `"save"` prefix, then checks parameter count via reflection.

**This is an illustrative filter written by the application itself**, not an AspectJ parser or pointcut engine. An AOP tool with its own DSL also determines its own syntax, join points, weaving, and match conditions.

Create `PointcutPatternDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class PointcutPatternDemo {
    interface Store {
        void save(String id);
        void saveAll(String id);
        void delete(String id);
    }

    static final class SimpleStore implements Store {
        @Override
        public void save(String id) {
            System.out.println("business:save " + id);
        }

        @Override
        public void saveAll(String id) {
            System.out.println("business:saveAll " + id);
        }

        @Override
        public void delete(String id) {
            System.out.println("business:delete " + id);
        }
    }

    static Object dispatch(Store target, Method method, Object[] args)
            throws Throwable {
        boolean nameMatches = method.getName().startsWith("save");
        boolean oneParameter = method.getParameterCount() == 1;
        boolean selected = nameMatches && oneParameter;

        if (selected) {
            System.out.println("advice:before " + method.getName());
        }
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        } finally {
            if (selected) {
                System.out.println("advice:after " + method.getName());
            }
        }
    }

    public static void main(String[] args) {
        Store target = new SimpleStore();
        Store proxy = (Store) Proxy.newProxyInstance(
                Store.class.getClassLoader(),
                new Class<?>[] { Store.class },
                (ignored, method, values) -> dispatch(target, method, values)
        );

        proxy.save("A");
        proxy.saveAll("B");
        proxy.delete("C");
    }
}
```

Compile/run with JDK 17 or later:

```bash
javac PointcutPatternDemo.java
java PointcutPatternDemo
```

Expected output:

```text
advice:before save
business:save A
advice:after save
advice:before saveAll
business:saveAll B
advice:after saveAll
business:delete C
```

### 11.1. Output Analysis

- `save` and `saveAll` both have the `save` prefix, corresponding to the idea of name pattern `save*` with a zero-or-more-character wildcard.
- Both methods take exactly **one parameter**, so they satisfy the additional condition.
- `delete` also takes one parameter, yet **does not** match the name; the method still runs business logic without receiving the two advice lines.
- The `before`/`after` logic resides in the call interceptor, so `SimpleStore` code does not call it directly.

If you add a zero-parameter `saveAll()` to the interface and target, it will match the name condition but **fail** the single-parameter condition—similar to how a real pointcut pattern must match **all conditions**, not just the name.

### 11.2. Intentional Limitations of the Example

- The `*` character is never parsed by a DSL parser; the program uses `startsWith("save")` to illustrate **a simple rule**.
- A JDK proxy intercepts only calls to interface methods **passing through the proxy**. Direct calls to `target` or internal calls on the same object do not automatically go through the handler.
- `Method.getParameterCount()` reflects declared parameter count; it differs from applying dynamic `args` conditions in a pointcut language.
- `finally` is used to illustrate post-call processing; with real advice, timing and handling of return values/exceptions depend on tool-specific semantics.

The example lets you see **name condition + signature condition + call-interception behavior**, while the earlier AspectJ expressions explain the real syntax of one concrete AOP tool.

## 12. Writing Focused and Maintainable Pointcuts

Shorter and broader patterns are easier to write, yet also easier to apply wrong advice to too many methods.

Suppose the goal is recording metrics for public methods in a group of services while excluding points defined in internal test types. An illustrative AspectJ expression:

```aspectj
execution(public * com.example.business..*Service.*(..))
    && !within(com.example.business..*Test*)
```

You should audit every condition:

1. **Join point kind:** do you truly want method execution?
2. **Modifier:** is `public` the true business boundary needing observation?
3. **Declaring type:** do monitored classes consistently follow the `Service` suffix?
4. **Package:** are subpackages needed? Are related modules missed?
5. **Exclusions:** are classes with `Test` in their name truly the ones to exclude? Are there test classes named differently?
6. **Weaving scope:** have the classes been processed by the tool?
7. **Advice impact:** if advice alters results or rejects execution, is the risk greater than merely recording metrics?

A design can use **named pointcuts** to express intent more clearly. The example below is an **AspectJ syntax snippet** placed inside an appropriate aspect declaration, not a standalone compilable program:

```aspectj
pointcut businessOperations():
    execution(public * com.example.business..*Service.*(..));

pointcut measuredOperations():
    businessOperations()
    && !within(com.example.business..*Test*);
```

The benefit of named pointcuts is separating **purpose** from **technical expression**, enabling reuse and easier review. Yet a named pointcut does not automatically guarantee selecting all the right methods: the matched set still needs testing.

## 13. Common Pattern Scenarios and Interpretations

The following table uses **AspectJ syntax**, with hypothetical packages and types:

| Intent | Illustrative Expression | Notes |
| --- | --- | --- |
| Every method execution | `execution(* *(..))` | Very broad, depends on weaving scope |
| `save` methods with arbitrary parameters | `execution(* *.save(..))` | Exact name pattern `save` |
| Methods starting with `find` | `execution(* *.find*(..))` | Matches by name, does not confirm read-only behavior |
| Methods with one parameter of any type | `execution(* *.*(*))` | Differs from `(..)` |
| Types in one package | `within(com.example.api.*)` | Does not include subpackages by default |
| Types in a package and subpackages | `within(com.example.api..*)` | Lexical scope of types |
| Method call named `pay` | `call(* *.pay(..))` | Call-site side |
| Only method executions returning `boolean` | `execution(boolean *.*(..))` | Return-type constraint |
| Implementation types in a type family | `execution(* com.example.PaymentService+.*(..))` | `+` is a subtype pattern |
| Exclude a region of code | `execution(* *(..)) && !within(com.example.generated..*)` | Must keep exclusion condition semantically accurate |

Do not copy the table into a project just because an expression looks reasonable. Selecting the right join points also depends on execution point kind, tool limitations, and access to code needing weaving.

### 13.1. What Are the Risks of "Broad First, Narrow Later"?

An expression such as `execution(* *(..))` can touch a vast number of methods in woven code, including points where advice must not run. This causes overhead and can produce heavy logging or unintended recursion if the aspect logs via a method that also lies inside the matched set.

Define clear boundaries: packages, types, meaningful markers, or verified sub-pointcuts. **A broad pattern is not automatically best** just because it uses fewer characters.

## 14. Static Point Conditions vs. Runtime Conditions

Name/signature wildcards primarily describe **static structure**. Yet some pointcuts also use runtime conditions such as actual object type, arguments, or control flow.

Example:

```aspectj
execution(* com.example.TransferService.transfer(..))
    && args(java.lang.String, long)
```

The expression above illustrates combining **method execution** with an **argument type/structure** condition under AspectJ's `args` semantics.

Do not assume `args` is always the exact same match as signature `(String,long)`: designators inspecting runtime objects or values can carry different semantics from signature patterns, especially with overloads, subtypes, reference parameters, and bound data.

If the requirement is "only when amount exceeds 1000," that condition depends on **runtime values of the call**. It cannot be deduced from name or signature wildcards. You must use corresponding dynamic pointcut/advice features if the tool supports them and determine the evaluation timing clearly.

### 14.1. Cost of Dynamic Conditions

An expression with many static conditions can be optimized out early by the tool at places that cannot possibly match. Runtime conditions may still have to be evaluated on every potential invocation. On very "hot" paths, this difference affects execution overhead and advice frequency.

Avoid putting expensive I/O or network calls inside point-selection conditions without strong reason. Pointcuts should keep clear intent; complex logic often belongs in an appropriate policy layer with performance testing.

## 15. Testing Pointcuts: Check Both Matched and Excluded Sets

A correct pointcut must not only catch desired methods; it must also **avoid accidentally catching** other methods. Before deploying, build a table of matching and non-matching cases.

Example goal: `find*` method executions on `*Repository` types under `com.example.data`, with any parameter list.

Illustrative pattern:

```aspectj
execution(* com.example.data..*Repository.find*(..))
```

Prediction table by name/signature, assuming join points can be woven:

| Method | Prediction | Reason |
| --- | --- | --- |
| `com.example.data.OrderRepository.find(String)` | Match | Type and method name match |
| `com.example.data.archive.ArchiveRepository.findAll()` | Match | Subpackage included, `find*` name |
| `com.example.data.OrderRepository.save(String)` | No | Name does not start with `find` |
| `com.example.api.OrderRepository.find(String)` | No | Package outside pattern |
| `com.example.data.OrderReader.find(String)` | No | Type name lacks `Repository` suffix |

The table illustrates only **structural conditions**, and does not by itself prove runtime behavior. Actual verification means executing the corresponding call cases, observing advice execution counts, and comparing against the join point set reported/recorded by the tool.

### 15.1. Debugging Workflow When an Expression Fails to Match

1. **Read compiler/weaver messages carefully:** syntax errors differ from valid expressions that match nothing.
2. **Simplify the expression:** start from a known concrete signature pattern, then add wildcards or conditions one by one.
3. **Check actual package/declaring type:** pay attention to inherited classes, interfaces, nested classes, generated classes, and subpackages.
4. **Check overload/return type/modifiers:** same method name does not mean same signature.
5. **Check join point kind:** `call` and `execution` are not interchangeable.
6. **Check weaving/interception scope:** did the call pass through a point supported by the tool?
7. **Check dynamic conditions:** `args`, `this`, `target`, `cflow` if present.
8. **Check effects from other advice:** outer advice may reject the call or alter execution path.
9. **Test negative cases:** ensure the pattern does not match unwanted regions.

Do not fix a missing-point error by widening wildcards to the maximum; that can accidentally extend the policy into unauthorized areas.

## 16. Common Mistakes and Fixes

**Mistake 1 — Using `(*)` when intending any parameter list.** In AspectJ signature patterns, `(*)` selects strictly **one** parameter. Use `(..)` when intending zero or more parameters.

**Mistake 2 — Using `*` for a type name and assuming subpackages are included.** Understand the difference between `package.*` and `package..*` in that specific type-pattern syntax.

**Mistake 3 — Treating `save*` as Java regex `save.*`.** Both may describe a prefix in simple cases, yet the expression languages differ; do not copy verbatim between them.

**Mistake 4 — Applying `+` to method name patterns.** `+` is used for subtype relationships in type patterns, not general syntax for repeating characters in a name.

**Mistake 5 — Overusing `execution(* *(..))`.** Overly broad patterns can touch many methods, increasing overhead and causing unintended side effects.

**Mistake 6 — Omitting parentheses when combining OR with exclusions.** A `!within(...)` condition may apply to only one branch if grouped wrongly. Use explicit `(...)`.

**Mistake 7 — Confusing `within` with an object's runtime type.** `within` describes the lexical scope of code at the join point, while `this`/`target` carry semantics tied to the relevant objects.

**Mistake 8 — Confusing `call` and `execution`.** The same method name can yield points on two different sides; design must decide whether to intercept the call site or execution body.

**Mistake 9 — Testing only points that must match.** You must also test points that **must not match**; broad wildcards can cause unintended effects.

**Mistake 10 — Forgetting tool capabilities.** A syntactically correct expression does not guarantee every class is woven or every call passes through a proxy; watch out especially for self-invocation and library code.

## 17. Practice Questions with Answers

**Question 1. In AspectJ syntax, does `execution(* *.save(*))` select `save()`?**

No. The parameter area `(*)` requires strictly one parameter; `save()` has zero parameters. To match any number of parameters, use `(..)`.

**Question 2. What is the difference between `com.example.api.*` and `com.example.api..*`?**

In AspectJ type patterns, the `..` form can span matching subpackage levels, whereas trailing `.*` expresses only a direct type-name component matching the pattern.

**Question 3. In `execution(* com.example.*Service.find*(java.lang.String,..))`, what does the first `*` mean?**

It sits in the **return type** position, allowing any return type. `*Service` is the type-name pattern part, and `find*` is the method-name pattern part.

**Question 4. What is `PaymentService+` used for?**

It is an AspectJ subtype type pattern describing `PaymentService` and matching subtypes. It is not a rule meaning "any name starting with PaymentService."

**Question 5. Why can `execution(* *.pay(..))` and `call(* *.pay(..))` observe differently?**

Because `execution` describes executing the method body, whereas `call` describes the call site. A method can have many call sites, while `execution` belongs to the boundary of the invoked body.

**Question 6. Write a pattern in AspectJ syntax to select method executions whose name starts with `find`, in types ending with `Repository` under package `com.example.data` and its subpackages.**

```aspectj
execution(* com.example.data..*Repository.find*(..))
```

This pattern must be checked against real types/signatures and actual weaving scope before using it for critical policies.

**Question 7. A name-based pointcut matched, yet advice did not run. Can you conclude the wildcard syntax is wrong?**

No. Check join point kind, dynamic conditions, woven code scope, proxy paths, and enclosing advice. "Matching the signature pattern" is only part of the conditions required for advice to actually run.

## 18. Takeaways and Syntax References

- **Wildcards are parts of a grammar, not a promise that every character or behavior is matched.**
- In the AspectJ examples, `*` stands for names/types by position, `..` handles package scope or parameter counts depending on context, `+` expands subtypes, and `&&`, `||`, `!` combine conditions.
- **Static patterns and dynamic conditions complement each other**: an expression can be valid yet not apply to every run.
- **The tool determines both syntax and interception capability.** When moving to another AOP tool, re-read its grammar and supported join point kinds.
- **Evaluate pointcuts with both positive and negative cases**, observe runtime behavior, and verify actual weaving scope to avoid applying advice outside its designed scope.

References to verify **specifically the AspectJ syntax** illustrated in this article:

- [AspectJ Quick Reference — Pointcuts, Type Patterns, Advice](https://eclipse.dev/aspectj/doc/latest/progguide/quickreference.html)
- [AspectJ Programming Guide — Pointcuts and Pattern Syntax](https://eclipse.dev/aspectj/doc/released/progguide/semantics-pointcuts.html)

These two documents describe the syntax and capabilities of **one specific AOP tool**. The general takeaway to keep is: choose the right points, understand how pattern expressions work, verify real behavior, and avoid applying advice outside its designed scope.

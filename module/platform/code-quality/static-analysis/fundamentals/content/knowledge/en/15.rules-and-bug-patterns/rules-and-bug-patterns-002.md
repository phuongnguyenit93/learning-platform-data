# Suspicious Syntactic Patterns and Type-Dependent Patterns

In the **Rules and Bug Patterns** chapter, a static analyzer can start by recognizing **suspicious shapes in source code**: an extra semicolon after `if`, an empty `catch` block, a self-assignment, or an equality check with `==` where the developer may have intended content comparison. However, not every pattern can be accurately identified using tokens or syntactic structure alone. Many rules must know **what type an expression has, which declaration a name resolves to, and which overload a method call binds to**.

This lesson belongs to the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, focusing on how static analysis tools for Java source code/bytecode implement rules, interpret warnings, curb false positives, and integrate checks into the IDE, build, and CI. The direct topic is **"Suspicious Syntactic Patterns and Type-Dependent Patterns"**: accurately classifying what needs only an AST, what requires type/symbol resolution, and what additionally requires CFGs, data flow, aliasing, or library contracts.

After this lesson, you can:
- Distinguish rules based on **tokens/text**, **purely syntactic AST**, **type/symbol-aware AST**, and **behavioral/data-flow analysis**.
- Explain why a syntactic pattern may look suspicious yet **does not by itself prove** the program has a bug.
- Analyze Java examples such as `if (ready);`, `String == String`, `List<Integer>.remove(1)`, `a + b`, and `Optional.get()` calls.
- Know when static type resolution, overloads, shadowed fields, generics, and dynamic dispatch must be resolved before drawing conclusions.
- Design a rule with detection conditions, valid exceptions, positive/negative test cases, and actionable reporting.
- Triage warnings by **likelihood of occurrence**, program semantics, and tool limitations.

## 1. What Is a Bug Pattern?

A **bug pattern** is a code structure or relationship frequently associated with programming mistakes. A **rule** (*detection rule*) is the set of criteria a tool uses to recognize that structure or relationship and emit a warning.

Example:

```java
static void notifyUser(boolean enabled) {
    if (enabled);                // The ; is an empty statement
    {
        System.out.println("Notification sent");
    }
}
```

If `enabled == false`, the program still prints the message, because the `if` body is merely an **empty statement** (`;`). The `{ ... }` block afterward is an **independent block** that executes after the `if` statement. This is a suspicious syntactic pattern: a semicolon immediately following the condition may be a typo.

A tool might report: "The `if` statement has an empty body; check for an extra semicolon." However, developers sometimes intentionally use empty bodies in valid constructs. **The rule detects a hazard**; it cannot infer human intent from the `;` character alone.

### Levels of Information Required by Rules

| Analysis level | Required input | What question can it answer? | Examples |
| --- | --- | --- | --- |
| **Text/token** | Characters, token stream | Does a specific string or keyword pattern appear? | Finding a `TODO` comment |
| **Syntax / AST** | Parsed syntax tree | Does the `if` statement have an `EmptyStatement` body? | Warning on `if (enabled);` |
| **Symbol/type-aware** | AST + name bindings, expression types, call signatures | Are both operands of `==` of type `String`? | Warning on identity comparison when content comparison may be intended |
| **Flow/data-flow aware** | CFG, def–use, state at each point | Can a receiver be `null` **on this path**? | Warning on NPE after branches |
| **Interprocedural/heap/security aware** | Call paths, aliasing, API models, source–sink | Can data from HTTP reach a SQL sink? | Warning on SQL injection accounting for data flow |

These are **capability layers**, not necessarily five separate engines. One rule can combine multiple layers; a tool may resolve some types without performing whole-program analysis.

## 2. Why Searching Character Strings Is Not Enough

Consider:

```java
static void example() {
    String documentation = "if (ready);"; // This is just a string literal
    // if (ready);                        // This is just a comment
    System.out.println(documentation);
}
```

A simple checker searching for `if (...) ;` with regex can report matches inside a **string literal** or **comment** even though there is no `if` statement in the program. Regex does not inherently understand Java grammar, escapes, text blocks, comments, and statement boundaries.

A **parser** builds an AST to distinguish these entities. In the opening example, the syntax tree can be visualized as:

```text
MethodDeclaration: notifyUser
  Parameter: boolean enabled
  Block
    IfStatement
      Condition: enabled
      Then: EmptyStatement
    Block
      ExpressionStatement
        MethodInvocation: System.out.println(...)
```

With an AST, the rule does not have to guess which condition a `;` belongs to: it checks whether `IfStatement.thenStatement` has type `EmptyStatement`.

Pseudocode:

```text
visit(IfStatement node):
    if node.thenStatement is EmptyStatement:
        report(
            location = node.thenStatement.location,
            message = "if has an empty body; review the semicolon"
        )
```

**This is rule pseudocode**, not the exact API of PMD, Error Prone, or a specific parser. Each framework has its own node types, visitors, and source-location accessors.

### Tokens, AST, and Semantics Are Three Different Things

An AST rule knows the **shape of a statement** without yet knowing what behavior the author intended. A rule with semantic information knows **types/symbols** yet still does not prove **every execution path** of the program.

For example, `a == b` is an equality node in the AST. Only type information reveals whether `a` and `b` are integers, `String`, enums, custom objects, or other primitives; the meaning and suspiciousness of the comparison change accordingly.

## 3. Suspicious Patterns That Usually Need Only Syntax

### 3.1. Semicolon After `if`

```java
static void charge(boolean authorized) {
    if (authorized);
    {
        System.out.println("Charge started");
    }
}
```

Syntactic analysis:

1. `if (authorized)` has an empty statement as its body.
2. The following block is the next statement in the method.
3. Printing the message does not depend on `authorized`.

Fix if the **intent** is to execute only when authorized:

```java
static void charge(boolean authorized) {
    if (authorized) {
        System.out.println("Charge started");
    }
}
```

**Do not automatically remove `;` in every case.** For instance, `while (condition);` might intentionally wait for a condition in illustrative code, even though busy-waiting carries performance/visibility risks. A good rule should describe the **actual effect of the pattern**, not just say "this character is wrong."

### 3.2. Empty `catch` Block

```java
try {
    processMessage();
} catch (Exception ignored) {
}
```

An AST-level rule can detect a `CatchClause` with an empty `Block`. Yet one cannot claim every empty `catch` is a bug. Sometimes **ignoring an exception is intentional**, though there must be clear justification regarding the exception type and impact.

Questions to ask:
- Which exception is caught? Does it include `InterruptedException` or errors that should not be silently swallowed?
- Are retry, cancellation, rollback, and logging behaviors broken?
- Is there a comment, contract, or alternate handling path explaining the omission?

If distinguishing `Exception`, `InterruptedException`, checked exceptions, and subtypes is needed, the rule has **begun requiring type information**. The "empty block" part is syntactic; the "swallowing an exception that must be handled" part is semantic.

### 3.3. Assignment Inside an `if` Condition

Java permits a `boolean`-typed assignment expression as a condition:

```java
static boolean decide(boolean enabled) {
    if (enabled = true) {  // Assigns true, rather than comparing
        return true;
    }
    return false;
}
```

The assignment `enabled = true` evaluates to `true`, so the true branch is always taken. The AST sees an **assignment** operator inside the condition.

Fix if the author meant to test the variable:

```java
if (enabled) {
    return true;
}
```

However, assignment in a condition can be intentional, for example:

```java
boolean result;
if ((result = isReady())) {
    System.out.println("Ready");
}
```

A rule saying "every assignment in a condition is wrong" will produce false positives. One can restrict it to **highly error-prone shapes** such as assigning a `true`/`false` literal in `if`, or report it only as a suggestion. Type analysis also helps determine how the assignment expression is valid, though the operator pattern in the AST suffices to raise the initial suspicion.

### 3.4. Self-Assignment of a Variable Name

```java
static int keep(int number) {
    number = number;
    return number;
}
```

This self-assignment leaves the local variable's value unchanged. An AST `Assignment` node whose two sides have the same identifier yields a **rule candidate**.

Still, comparing **names as strings** is not always enough. Consider a constructor:

```java
final class Account {
    private String id;

    Account(String id) {
        id = id;          // Both identifiers refer to parameter id
    }
}
```

This is a common bug where a parameter **shadows** a field; `this.id` remains unassigned and keeps its default `null`. Fix with:

```java
Account(String id) {
    this.id = id;
}
```

To distinguish whether `id` is a parameter or a field, the tool needs **symbol resolution**. Even a pattern that looks "purely syntactic" may need symbol information to explain the root cause and generate a safe quick fix.

## 4. When Is Knowing Types Mandatory?

Java determines many operations from **static types** at compile time:

- `+` can be numeric addition or string concatenation.
- `==` compares numeric/boolean primitive values, yet compares **reference identity** when operands are references.
- An overloaded call name such as `remove(1)` can pick an overload based on argument type.
- Names like `get`, `equals`, or `close` do not determine semantics without knowing the class and signature.
- Generic types, boxing/unboxing, varargs, and method references affect which method is selected.
- Fields with the same textual name can belong to two distinct symbols, including under inheritance or shadowing.

A **type-aware rule** uses types computed by the compiler/front-end, usually alongside **symbol binding** to identify the target declaration. "Knowing types" is not merely spotting the keyword `String` in source: `var`, generic inference, casts, method return types, and imported classes can keep types implicit in the text.

### Example with `var`

```java
var name = new String("Ada");
var other = new String("Ada");

boolean same = name == other;
```

The word `String` does not appear on the variable declaration lines, yet the compiler infers both `name` and `other` to have type `String`. A rule searching text for `String a == String b` will miss it; a rule with a semantic model still recognizes both operands as having type `java.lang.String`.

## 5. Classic Pattern: `==` on `String`

```java
String first = new String("ok");
String second = new String("ok");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

For reference types:
- `==` tests whether two expressions hold the same **reference value** (including when both are `null`).
- `String.equals(...)` compares **string contents** per `String`'s contract.

If the business question is "do two strings have the same content?", `==` is usually a bug pattern worth flagging.

### A Type-Aware Rule

Pseudocode:

```text
visit(BinaryExpression node):
    if node.operator in {EQUALS, NOT_EQUALS}:
        leftType  := resolvedType(node.left)
        rightType := resolvedType(node.right)

        if isJavaLangString(leftType)
           and isJavaLangString(rightType)
           and not comparesToNull(node):
               report(
                   "String references are compared by identity; " +
                   "check whether content equality is intended"
               )
```

Here `resolvedType` and `isJavaLangString` are **conceptual** operations, not the exact API of any framework.

The rule above might recommend:

```java
String expected = "READY";
String actual = input();

boolean equalContent = expected.equals(actual); // Safe if actual is null
```

If both operands may be null and the goal is **equal contents, including both null**, one can use:

```java
boolean equalContentOrBothNull =
        java.util.Objects.equals(first, second);
```

### Why Not Flag Every `==` on References?

- `name == null` is a valid null check; do not replace it with `name.equals(null)`.
- Identity comparison can be intentional: caches, intern pools, sentinel objects, or same-instance checks.
- For `enum`, `==` is usually appropriate since enum constants have unique identities within the loaded class scope.
- For matching primitive types, `==` checks primitive values, not reference identity.
- Java's string literal interning can make some `==` checks evaluate to `true`, yet that **does not** turn `==` into a general content-equality check.

Therefore the rule should state **"potential confusion between identity and content equality"**, not **"every `==` on String is a proven bug"**.

## 6. Pattern Requiring Overload Resolution: `List<Integer>.remove(1)`

Java has two commonly used overloads on the `List` interface:

```java
E remove(int index);
boolean remove(Object value);
```

Consider:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3));

numbers.remove(1);                   // Removes element at index 1: value 2
System.out.println(numbers);         // [1, 3]

numbers.remove(Integer.valueOf(1));  // Removes element with value 1
System.out.println(numbers);         // [3]
```

Because the literal `1` has type `int`, `remove(1)` selects the `remove(int index)` overload. By contrast, `Integer.valueOf(1)` is an `Integer` object and `remove(Integer.valueOf(1))` selects `remove(Object)` under Java's overload-resolution rules.

This is a pattern **prone to business-logic bugs**: the author may think they are removing the number 1, when in fact they remove the **element at index 1**.

### Why Does the Rule Need Types and Signatures?

A purely syntactic AST sees only:

```text
MethodInvocation
  receiver: numbers
  methodName: remove
  argument: 1
```

Looking at the name `remove` alone cannot tell whether the called method belongs to `List`, a custom class, or another library. A type/symbol resolver adds:

```text
Receiver static type: java.util.List<java.lang.Integer>
Argument type: int
Resolved declaration: java.util.List.remove(int)
Return type after generic substitution: java.lang.Integer
```

A specialized rule can warn when:
1. Receiver is `List<Integer>` (or a sufficiently clear compatible case).
2. The call resolves to `remove(int)`.
3. The code shows signs the author wanted to remove a **value** rather than an index, or the rule emits an advisory warning.

**Intent cannot be inferred with absolute certainty.** `numbers.remove(1)` is completely valid if the author genuinely wanted to remove the second element. A good message states clearly **which overload was selected** and how to invoke the alternative method, rather than claiming it is a definite bug.

### Generics and Boxing Make Regex Analysis Error-Prone

```java
List<String> names = new ArrayList<>(List.of("A", "B"));
names.remove(1); // Removes at index 1; may be completely intentional
```

The `remove(1)` shape also appears with `List<String>`. If the rule targets mistaking an `Integer` for a value to remove, determining the **generic element type** helps filter out unsuitable warnings.

In bytecode, generic type arguments may undergo **type erasure** and do not necessarily remain in full as runtime types; bytecode analyzers can use generic signature metadata when available, yet should not assume it is always complete or unconditionally trustworthy in every situation.

## 7. Same `+` Operator, Two Different Meanings

```java
int a = 2;
int b = 3;
int numeric = a + b;             // 5

String left = "2";
String right = "3";
String combined = left + right; // "23"

String mixed = "Sum=" + a + b;  // "Sum=23"
String grouped = "Sum=" + (a + b); // "Sum=5"
```

A rule aiming to detect **string concatenation mistaken for numeric addition** must know:
- Operand types and the operator chosen by the compiler.
- Expression grouping tree according to precedence and parentheses.
- Where String conversion begins.
- Code intent: this may be intentional formatting.

One cannot just search for `a + b` and declare a bug. The AST separates operator grouping; semantic types reveal whether the operation at each node has type `int` or `String`.

For instance, `"Sum=" + a + b` associates left-to-right as `("Sum=" + a) + b`; after the first concatenation, the next operation also concatenates strings. This issue involves both **syntactic structure** and **type semantics**.

### Numeric Types Also Govern Overflow and Integer Division

```java
int total = 5;
int count = 2;
double averageWrong = total / count;     // 2.0 (int division before assignment)
double averageRight = (double) total / count; // 2.5
```

Having a `double` target variable does not automatically turn `int / int` into floating-point division. To warn about losing fractional parts, the analyzer must know each operand's type, conversions, and context; yet `2.0` could be what the developer wanted. **Warnings should describe the actual conversion occurring**, rather than unconditionally assuming intent.

## 8. Same Name `equals`, Semantics Depend on Type and Contract

Do not apply a blanket rule "use `equals` instead of `==`" to every object. Consider `BigDecimal`:

```java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");

System.out.println(x.equals(y));      // false: different scales
System.out.println(x.compareTo(y) == 0); // true: same numeric value
```

For `BigDecimal`, `equals` checks both value and scale, whereas `compareTo` compares by numeric order. If business logic requires numeric comparison, `compareTo(...) == 0` may be suitable; if scale is meaningful, `equals` may be right.

A rule warning on `BigDecimal.equals` must know the call actually targets a `BigDecimal` receiver, understand the API contract, and **must not** blindly apply to other classes' `equals`.

Example with `Optional`:

```java
Optional<String> result = findUserName();
String name = result.get();
```

If `result` is `Optional.empty()`, `get()` throws `NoSuchElementException`. Yet from **type `Optional<String>` and name `get`** alone, one cannot know whether the call path is buggy; one needs abstract runtime state or control paths.

```java
if (result.isPresent()) {
    String name = result.get(); // On this path, Optional holds a value
}
```

If `result` remains the same object and is not reassigned or mutated per the model, `isPresent()` guards `get()`. A syntax-only rule matching "`Optional.get()` exists" easily over-reports. A rule classifying **possible exceptions** more accurately must use **CFG/data-flow**.

## 9. Type-Aware Analysis Is Still Not Enough for Nullness

Knowing a receiver has type `String` **does not mean** knowing it is non-null. Both methods below call `String.length()`, yet their paths differ:

```java
static int unsafeLength(String value) {
    return value.length(); // Risk of NPE if caller passes null
}

static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length(); // No NPE due to null receiver
}
```

A **type-aware rule** recognizes that `length()` belongs to `String`. To determine NPE risk, the analyzer additionally needs:
- Initial nullness of the parameter from contracts/annotations/callers.
- The condition `value == null` and `return` edge.
- State at the exact dereference point.
- Assignments, aliases, or side effects that could alter the value before the call.

A simple nullness abstract domain has `NULL`, `NON_NULL`, `MAYBE_NULL`. On the path to `length()` in `safeLength`, after the guard, the value is refined to `NON_NULL`. Conversely, in `unsafeLength`, without a non-null contract, the conclusion is typically **possibly null**.

This is a key boundary of the lesson: **patterns requiring type information** differ from **patterns requiring data-flow information**. The more program relationships needed to reach a conclusion, the further the rule moves beyond a simple AST pattern.

## 10. A Method Name Alone Does Not Determine Behavior

Consider two methods with the same name:

```java
final class Cache {
    void clear() {
        // Clears internal cache
    }
}

final class SecurityContext {
    void clear() {
        // Clears authentication state in this example
    }
}
```

In the AST, both calls `cache.clear()` and `context.clear()` have `methodName == "clear"`. A rule targeting a specific API must rely on **declaring type** and the corresponding signature/overload. Flagging every `clear()` leads to many false positives.

### Overload Resolution and Dispatch Are Two Separate Problems

In Java, the compiler chooses the **overload signature** using static types and applicability rules (widening, boxing/unboxing, varargs, generic inference). Yet for **overridable instance methods**, the runtime implementation also depends on the **receiver's dynamic type**.

```java
interface Processor {
    String process(String input);
}

final class TrimProcessor implements Processor {
    @Override
    public String process(String input) {
        return input.trim();
    }
}

static String run(Processor processor, String input) {
    return processor.process(input);
}
```

With static type `Processor`, the symbol resolver identifies the call as belonging to the `Processor.process(String)` contract. Yet knowing which implementation runs at runtime may require **call-graph/points-to analysis**. If `processor` or `input` can be null, checking for NPE also requires nullness and path tracking.

Do not confuse:
- **Overload resolution**: selecting a method by signature at compile time.
- **Virtual dispatch**: selecting an implementation matching dynamic type at runtime.
- **Type inference**: inferring expression types in Java's type system.
- **Value/data-flow analysis**: inferring possible values at a program point.

A type-aware rule can accurately identify the **referenced API**, yet does not necessarily know all behavior inside the call.

## 11. Shadowing, Field Hiding, and Qualified Names

Identical text patterns can correspond to **different symbols**:

```java
class Base {
    int count = 1;
}

class Derived extends Base {
    int count = 2;

    void printCounts() {
        System.out.println(this.count);  // Derived.count
        System.out.println(super.count); // Base.count
    }
}
```

`this.count` and `super.count` both use the name `count` yet read **two different fields** on the same object when a subclass hides a superclass field. An analyzer matching only the string `"count"` can conflate distinct fields.

Similarly, a local variable or parameter can shadow a field. Rules checking self-assignment, uninitialized fields, or heap reads/writes must use **resolved declarations**, not just token names.

For a call like `System.out.println`, seeing the text `System` is not enough to prove it is `java.lang.System` if another class in scope shares the name. A rule concerned with console output should check the **actual symbol owner** of the call.

## 12. From Source Code to Bytecode: What Do Rules Still See?

Some tools operate on **source ASTs**, some read compiled **bytecode**, and some combine multiple representations.

| Example | In source code | In bytecode | What to watch out for |
| --- | --- | --- | --- |
| `if (enabled);` | AST represents empty then-statement | `;` may no longer exist as a distinct syntactic entity | Purely syntactic rules usually fit source |
| `a + b` | Expression with type and structure | Numeric ops become appropriate instructions; string concatenation may lower to runtime mechanisms | Must map expressions and operator kinds accurately |
| `String.equals` | Call with symbol resolution | Call with method reference/signature | Must determine owner and relevant execution targets |
| `List<Integer>.remove(1)` | May use generic type arguments and overload | Call has chosen signature; generic info may be erased | Bytecode knows chosen overload yet not always intent/generic element |
| `obj.field` | Field access AST | `getfield`/`putfield` or corresponding static access | Needs field identity and receiver type |
| Null dereference | Can be represented via AST/CFG paths | Can build bytecode CFG and track stack | Needs nullness and exception models, not just a single instruction |

For example, an empty `;` is a **syntactic entity** that can vanish when the compiler generates bytecode because it has no runtime effect. A bytecode-only analyzer can hardly reconstruct the original source intent in that case.

Conversely, bytecode provides firm evidence of **which overloaded method was selected** at compile time, even when source uses complex `var` or generics. However, generated code, compiler transformations, and optimizations can complicate mapping back to source locations. Source mapping, debug information, or an analyzer aware of both layers is needed to report errors on lines developers can edit.

## 13. When to Move from Pattern Matching to CFG/Data-Flow?

A syntax/type rule can typically answer **"which pattern is present?"**; a behavioral rule must answer **"what can that pattern lead to along execution paths?"**.

Security example:

```java
void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String raw = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = '" + raw + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Read results
    }
}
```

A rule matching only `executeQuery(...)` flags both **fixed** SQL and request-concatenated SQL. Knowing `statement` is `java.sql.Statement` identifies the right API, yet **is not enough** to prove untrusted input flows to the sink.

A security analysis rule needs:
1. **Source model:** `request.getParameter(...)` data can be user-controlled.
2. **Taint propagation:** `raw` flows through string concatenation into `sql`.
3. **Sink model:** `Statement.executeQuery(String)` accepts SQL structure.
4. **Control flow and calls:** is the source–sink path feasible?
5. **Sanitization/parameterization:** is the value passed safely via a placeholder or concatenated into SQL syntax?

Fix when `raw` is a **value parameter** of the query:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, raw);
    try (ResultSet rows = statement.executeQuery()) {
        // Read results
    }
}
```

This illustrates the distinction between an **API call pattern** and a **data-flow bug pattern**. Not every `executeQuery` is SQL injection, and not every string concatenation creates a vulnerability; the pattern must be placed in **data and sink context**.

### Type Names Do Not Replace Path Conditions

A `get(int index)` method on `List` can throw `IndexOutOfBoundsException`. A type-aware analyzer knows the API and contract; determining error likelihood requires knowing `index` and `size()` at the call site. That requires **range analysis**, branch conditions, or some form of abstract interpretation.

## 14. Rule Pipeline: From Source Code to Actionable Warnings

A conceptual pipeline:

```mermaid
flowchart TD
    A[Java source / class files] --> B[Parse AST or decode bytecode]
    B --> C[Resolve symbols, types, and signatures]
    C --> D[Select candidate patterns]
    D --> E{Deep analysis needed?}
    E -->|No| F[Create structure-based finding]
    E -->|Yes| G[CFG / data-flow / alias / API model]
    G --> H[Check conditions and paths]
    H --> F
    F --> I[Filter exceptions and deduplicate]
    I --> J[Report: location, cause, evidence, guidance]
```

Real tools may build a symbol table before certain AST passes, analyze CFGs on demand, or split across different passes. The diagram shows only **information dependencies**.

### Four Questions When Designing a Rule

1. **Which pattern?** AST nodes, operators, calls, types, or data relationships to recognize.
2. **Why suspicious?** Actual Java behavior and common programming mistakes.
3. **When not to report?** Valid cases with different intent: `null` checks, intentional identity checks, proven-safe guards, unrelated APIs.
4. **Evidence and fix?** A warning must lead the reader from the code line to the **root cause**, not merely say "bad style."

Example documentation for rule `JAVA_STRING_REFERENCE_COMPARE`, an illustrative self-chosen ID:

```text
Title:
  Reference equality used between Strings

Match:
  Binary operation == or !=
  Both operands resolved as java.lang.String
  Exclude comparison against null
  Skip selected contexts when identity semantics are explicit

Report:
  Explain == compares references, not contents
  Show operands and source location

Suggested review:
  Use .equals / Objects.equals if content equality was intended
  Keep == if same-instance comparison is intentional

Limitations:
  Cannot infer programmer intent from this rule alone
```

This rule name is **only an example in this lesson**, not a claim that it is an official rule ID of any tool.

## 15. Designing Rule Test Cases: Positive, Negative, and Borderline

A rule must be tested on **where it reports** and **where it must not report**. For the `String == String` rule:

| Case | Example | Illustrative rule expectation | Reason |
| --- | --- | --- | --- |
| **Positive** | `String a, b; boolean x = a == b;` | Warn | Possible confusion of reference/content equality |
| **Negative** | `boolean x = a == null;` | Do not warn | Null check with `==` is valid |
| **Negative** | `int a, b; boolean x = a == b;` | Do not warn | Primitive value comparison |
| **Negative** | `DayOfWeek a, b; boolean x = a == b;` | Do not warn | Identity is appropriate for enum comparison |
| **Borderline** | `String a = interned1, b = interned2; a == b` | Policy decision | Identity check may be intentional |
| **Borderline** | `String a, b; a != b` | Usually warn with same logic | Also reference identity, not content comparison |

**Positive tests** confirm the engine recognizes the designed pattern. **Negative tests** prevent overly broad rules. **Borderline tests** force designers to decide between coverage and false positives.

### Dedicated Test for Type Resolution

```java
var left = new String("A");
var right = new String("A");

boolean suspicious = left == right; // Expect warning even though declared with var
```

If a rule only looks for the word `String` at declarations, this test exposes missing type resolution.

### Dedicated Test for Symbol Binding

```java
final class User {
    String name;

    User(String name) {
        name = name;        // Expect self-assignment rule to identify parameter properly
    }
}
```

A good rule can suggest `this.name = name` **only when context proves a matching field exists**, rather than blindly rewriting any `x = x` into `this.x = x`.

### Testing Whether Fixes Change Behavior

A quick fix is a source transformation. It requires stricter criteria than detection:
- Only modify when replacement semantics match the target.
- Preserve evaluation order and side effects of both operands.
- Consider nullness: `a.equals(b)` can NPE if `a` is null.
- Check imports, generics, overloads, and compilation after applying.
- Do not alter intentional identity comparisons.

For example, with possibly null `String a, b`, changing `a == b` to `a.equals(b)` **does not preserve behavior** when `a == null`. If content equality treating two nulls as equal is desired, `Objects.equals(a,b)` is usually more suitable. Yet that also **changes identity semantics to content semantics**, so it should not be applied automatically without evidence of intent.

## 16. Common Sources of False Positives

| Source | Example | How to triage |
| --- | --- | --- |
| **Overly broad syntactic rule** | Every empty `catch` treated as a bug | Check exception type, contract, and intentional omission |
| **Missing proper type resolution** | Treating every `remove(1)` as buggy index deletion of `Integer` | Check receiver, generic type, and actual overload |
| **Not distinguishing intentional identity from equality** | `String == String` to check pooling | Check contract, comments, and correctness |
| **Missing CFG/path information** | Reporting NPE after `if (x == null) return;` | Trace branches and whether variable is reassigned |
| **Overly coarse alias/heap model** | Merging states of two different fields | Check read/write paths and pointed-to objects |
| **Missing library/framework model** | Assuming nullable API despite non-null contract | Check version, annotations, and call paths |
| **Code generation or bytecode transforms** | Reports on generated code hard to edit directly | Inspect generator source and analyzer config |

A tool can emit a warning that is **accurate under a coarse model yet never happens in the program**. That is called a false positive within the verified application scope. Conversely, an overly narrow rule can miss bugs: regex misses `var`, the analyzer fails to model framework callbacks, or a rule inspects one call form while missing another overload.

**Do not equate "no warnings" with "proven safe."** Inspection scope, enabled rules, and analysis depth all bound the results.

## 17. Prioritizing Warnings: Severity Differs from Confidence

A notice saying "possible SQL injection" and one saying "`if` statement has an empty body" can differ in **impact** and **certainty**.

- **Severity / impact:** if the issue truly occurs, how large is its impact on correctness, data, security, or the system?
- **Confidence:** is the rule's evidence strong enough to believe the pattern is a real bug?
- **Reachability:** is the flagged site executed from relevant entrypoints?
- **Actionability:** does the author know what to change and how to verify it?
- **Cost:** cost of fixing or checking, and risk that a fix changes behavior.

For example, `if (authorized);` typically has **clear syntactic evidence** of an empty body; yet concluding it is a business bug requires knowing intent. A SQL injection warning has high security impact, but if generated solely from an `executeQuery` pattern without seeing source–sink flow, **confidence in a specific vulnerability may be low**.

Ideally, messages should separate:

```text
Rule: Empty body after if
Location: Payment.java:42
Observed syntax: IfStatement then = EmptyStatement
Possible consequence: following block executes unconditionally
Action: inspect/modify the if body if this was unintentional
Confidence: high about syntax; not a proof of programmer intent
```

Line numbers and file names are **illustrative examples**, not actual findings from a scanned project.

## 18. Bringing Rules into the Java IDE, Build, and CI

Tools like PMD, Error Prone, SpotBugs, and specialized source/bytecode analyzers have different scopes and rule designs. Do not assume they all share the same AST, understand generics/flow sensitivity equally, or can generate safe quick fixes.

**In the IDE**, prioritize rules that:
- Give fast warnings on the file currently being edited.
- Have sufficiently high confidence for clear mistakes like empty `if` or abnormal imports/symbols.
- Quickly explain Java semantics and offer jump-to-definition to inspect types/overloads.
- Auto-fix only cases that do not unintentionally alter behavior.

**In the build**, prioritize consistency:
- Use a controlled rule set and analyzer version.
- Run after dependencies, annotation processors, and generated sources are processed as needed by the tool.
- Define which warning levels fail the build; do not assume every style suggestion must block builds.
- Record Java source level, classpath, and type-resolution settings. Analyzing with missing dependencies can misidentify symbols or skip rules.

**In CI**, prioritize practical adoption:
- Report new bugs on changed code, with a sensible baseline for legacy backlog.
- Retain results and metadata so reviewers can trace (location, rule ID, severity, message, version).
- Classify true positives, evidenced false positives, and insufficient information.
- Measure impact of rule/config changes: how many new warnings, confirmed issues, and suppressions.
- Use unit/integration tests or fuzzing for warnings **dependent on runtime behavior**.

### A 7-Step Triage Process

1. **Read the rule's question.** Is it spotting odd syntax or concluding a runtime error possibility?
2. **Verify nodes and symbols.** Which operator, static type, overloaded method, or field was selected?
3. **Read CFG/data paths if needed.** Do guards, returns, exceptions, aliases, or path conditions exclude the bug?
4. **Check contracts.** Is this intentional identity comparison, a valid overload, or a contract-violating API access?
5. **Create a small example or boundary test.** Verify Java semantics for the warned case.
6. **Choose an action.** Fix the bug, improve rule/model precision, adjust priority, or suppress locally if justified.
7. **Record the decision.** Log rule ID, rationale, build version, and regression tests if a bug was fixed.

This approach avoids both changing code over an ungrounded hint and ignoring a security warning with a feasible execution path.

## 19. Self-Check: From Code Shape to Semantics

**Exercise 1 — Syntax or Type?**

```java
void run(boolean ready) {
    if (ready);
    {
        System.out.println("Started");
    }
}
```

What minimum information does a tool need to detect the pattern? If `ready == false`, what string is printed? How to fix if the condition should guard printing?

**Exercise 2 — Why Not Use a Simple Regex?**

```java
String help = "if (valid);";
// if (valid);
```

Why is searching text for `if (valid);` not enough to identify an `IfStatement`?

**Exercise 3 — Comparing `String`**

```java
String x = new String("A");
String y = new String("A");
boolean same = x == y;
```

What is `same`? How do you compare contents? Give one case where `==` on String may be intentional.

**Exercise 4 — `List` Overload**

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));
values.remove(1);
```

Which elements remain in the list? To remove the **Integer value 10**, which call should be written?

**Exercise 5 — Operation Types**

```java
int a = 5;
int b = 2;
double x = a / b;
double y = (double) a / b;
```

What are `x` and `y`? Why does the receiving variable's type not automatically determine the division?

**Exercise 6 — Needing Data-Flow Information**

```java
static int measure(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Can a rule looking only at type `String` and call `length()` conclude an NPE at the call? What additional information is needed?

**Exercise 7 — AST and Symbols**

```java
final class Profile {
    private String name;

    Profile(String name) {
        name = name;
    }
}
```

What is the main issue? Why is symbol resolution more useful than comparing identifier names?

**Exercise 8 — Security Pattern**

A rule sees `Statement.executeQuery(...)` in code. Can it conclude SQL injection yet? List at least three missing kinds of information needed to distinguish fixed SQL from SQL concatenated with untrusted input.

**Exercise 9 — Testing a Rule**

You are developing a rule warning on `String == String`. Name two tests that **must not warn** and one test that **should warn**. When should the warning be kept advisory rather than a build blocker?

### Answer Hints

1. Needs an AST recognizing `IfStatement` with `EmptyStatement` as its then-body. Even when `ready == false`, `"Started"` is still printed. To make it conditional, remove `;` and place the print statement inside the `if` block.
2. Text can appear inside strings/comments rather than statement structures. A parser/AST separates actual program tokens properly.
3. `same == false`, because two `new String` calls create two distinct objects. For content equality use `x.equals(y)` or `Objects.equals(x,y)` depending on nullness. `==` can be right when intentionally checking **same instance**.
4. Remains `[10, 30]` because `remove(int)` removes at index 1. To remove value 10, use `values.remove(Integer.valueOf(10))`.
5. `x == 2.0`; `y == 2.5`. `a / b` performs `int` division before converting the result to `double`; casting an operand makes the division floating-point.
6. No. One must analyze the CFG, the returning `value == null` branch, and the remaining `value != null` condition. Without reassignments or other effects, the receiver at the call is non-null.
7. Both `name` identifiers in `name = name` refer to the constructor parameter; field `this.name` remains unassigned. Symbol resolution identifies bindings accurately and helps suggest `this.name = name`.
8. Not yet. One needs data source, input propagation across expressions and calls, sink/API kind, path conditions, appropriate parameterization/sanitization, and reachability.
9. Do not warn on `a == null` and `intA == intB`. Warn on `String a, b; a == b` as potential confusion of content with identity. Keep advisory when code may intentionally compare identity and the rule has not verified business intent.

**Takeaway:** A **suspicious syntactic pattern** is typically recognized by an AST, whereas a **type-dependent pattern** must know expression types, symbols, and selected method signatures. Concluding **possible runtime failure** sometimes requires going further to CFGs, data flow, aliasing, and API contracts. A high-quality rule does more than match a code shape: it explains **why that shape can be hazardous, when it is completely valid, and what evidence supports a fix**. That is the foundation for using Java static analysis in the IDE, build, and CI without equating every warning with a confirmed bug.

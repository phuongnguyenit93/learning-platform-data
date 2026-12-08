# Static Imports and Short Names

## 1. Role in Internal DSLs

An internal (or embedded) Domain-Specific Language (DSL) is built using the syntax of a host programming language. In Java, a development team can create classes, methods, objects, and fluent expressions so users can describe a rule or workflow in domain terminology.

A common issue is that class and method names make expressions longer than the intent they aim to express. For example, a call might require writing out full class names:

```java
Rule rule = RuleDsl.rule("paid-order")
    .when(Conditions.all(
        Conditions.equalTo("status", "PAID"),
        Conditions.greaterThan("amount", 0)
    ))
    .then(Actions.markEligible());
```

Java provides `static import` to allow referencing `static` members directly without specifying the containing class name. Combined with short, meaningful names and a fluent API, this technique can make internal DSLs more concise:

```java
import static example.rules.RuleDsl.rule;
import static example.rules.Conditions.all;
import static example.rules.Conditions.equalTo;
import static example.rules.Conditions.greaterThan;
import static example.rules.Actions.markEligible;

Rule rule = rule("paid-order")
    .when(all(
        equalTo("status", "PAID"),
        greaterThan("amount", 0)
    ))
    .then(markEligible());
```

Both snippets produce the same rule structure if the underlying APIs are defined identically. The second snippet repeats class names far less, allowing readers to focus on the concepts `rule`, `when`, `all`, `equalTo`, and `markEligible`.

Static imports and short names are API presentation techniques. They do not create new syntax in Java, do not alter method semantics, and do not turn Java into a language with its own parser. The DSL remains governed by Java's syntax, type system, and compilation rules.

## 2. What Is a Static Import in Java?

`import static` is a declaration that allows using a `static` member of a type by its simple name within a source file. This feature has existed since Java 5.

Without static import:

```java
double larger = Math.max(12.5, 18.0);
double circleArea = Math.PI * radius * radius;
```

With static import:

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;

double larger = max(12.5, 18.0);
double circleArea = PI * radius * radius;
```

The members still belong to `java.lang.Math`; static import simply lets `max` and `PI` be used directly within the scope of the source file containing the import declaration.

### 2.1. Importing a Specific Member

Syntax:

```java
import static package_name.TypeName.memberName;
```

Example:

```java
import static java.lang.Math.sqrt;
import static java.lang.Math.PI;

double diagonal = sqrt(3 * 3 + 4 * 4);
double circumference = 2 * PI * radius;
```

Importing individual members clarifies which names are brought into scope and reduces the risk of name collisions. This is usually the right choice when only a few functions or constants are needed.

### 2.2. Static Import on Demand

Syntax:

```java
import static package_name.TypeName.*;
```

Example:

```java
import static java.lang.Math.*;

double result = max(10, min(20, 15));
double circumference = 2 * PI * radius;
```

The `*` allows referencing accessible `static` members of the specified type. It does not import instance members, does not import types from other packages, and does not automatically bring members of related types into scope.

Static import on demand keeps declarations short, but can make it harder for readers to tell which class a function comes from. For DSLs with many generic-sounding functions like `all`, `any`, `equalTo`, `value`, or `of`, explicit imports usually make the code easier to trace.

### 2.3. Which Members Can Be Statically Imported?

Accessible `static` members can be statically imported, including:

- `static` methods.
- `static` fields, including `public static final` constants.
- Enum constants, because every enum constant is a `static` field of its enum type.
- `static` member types.

Instance methods or instance fields cannot be statically imported. For example, `String.length()` is an instance method, so you cannot write `import static java.lang.String.length;` to call `length()` standalone.

Static imports still obey Java access rules. A `private` member or a member inaccessible from the import's location does not become accessible simply by using `import static`.

### 2.4. Static Imports Do Not Create Aliases

Java does not allow aliasing a member inside a static import statement. The following example is not valid Java syntax:

```java
// Invalid in Java:
import static java.lang.Math.max as larger;
```

If a different name is needed, you can create a wrapper method with the desired name in a DSL class:

```java
public final class NumberDsl {
    private NumberDsl() {}

    public static int larger(int left, int right) {
        return Math.max(left, right);
    }
}
```

Then:

```java
import static example.dsl.NumberDsl.larger;

int result = larger(12, 20);
```

Wrappers should be created when the new name carries clear domain meaning or hides a useful technical detail. Do not create batches of wrappers just to change a few characters.

## 3. Creating Short Names for an Internal DSL

Static imports only remove the type qualifier from calls. The readability of a DSL still depends primarily on method names, parameters, return types, and how expressions compose.

### 3.1. Prefer Domain Vocabulary

Names should describe what the user wants to do in the domain. Example:

| Technical or Overly Generic Name | Clearer Domain-Aligned Name |
|---|---|
| `executeOperation()` | `approveOrder()` |
| `setFlag(true)` | `markEligible()` |
| `checkValue()` | `isPaid()` |
| `processData()` | `groupOrdersByCustomer()` |
| `createObject()` | `rule("paid-order")` |

Domain names help readers understand intent without tracing the implementation. However, names must be accurate. Do not name an operation `validate` if it actually checks only one minor condition or produces other side effects.

### 3.2. Short Yet Meaningful

Short names are useful when they are familiar vocabulary, have clear meaning, and are used consistently. Names like `all`, `any`, `not`, `eq`, `gt`, `source`, or `where` can fit well in a domain with clear conventions.

Conversely, cryptic abbreviations like `proc`, `cfg`, `val`, `op1`, or single letters can shorten expressions while increasing reading and maintenance costs. If a name cannot be understood in the context of the call, use a longer name.

A practical rule of thumb is to use short names for fundamental, common concepts with stable semantics, and full names for rare, easily confused, or high-impact operations.

### 3.3. Follow a Consistent Naming Style

Functions playing the same role should follow a consistent convention. For example, if a team uses verbs for actions, keep consistency across `filter`, `groupBy`, `sortBy`, and `aggregate`. If a team uses condition-describing names like `isPaid`, `hasAddress`, and `isOverdue`, avoid arbitrarily mixing in differently structured names.

In Java, method and variable names typically use `lowerCamelCase`; type names use `UpperCamelCase`; constants typically use `UPPER_SNAKE_CASE`. Internal DSLs should still respect Java conventions unless there is a clear reason to choose otherwise.

## 4. Building DSL Classes with Static Methods

A common implementation pattern is grouping factory methods that create expressions or domain objects into a utility class with a private constructor. These functions are typically factory methods.

Illustrative example:

```java
package example.rules;

public final class Conditions {
    private Conditions() {
    }

    public static Condition equalTo(String field, Object value) {
        return new ComparisonCondition(field, Operator.EQUALS, value);
    }

    public static Condition greaterThan(String field, Number value) {
        return new ComparisonCondition(field, Operator.GREATER_THAN, value);
    }

    public static Condition all(Condition... conditions) {
        return new AllCondition(conditions);
    }
}
```

The types `Condition`, `ComparisonCondition`, `Operator`, and `AllCondition` are hypothetical domain types. Actual implementations depend on the DSL's model.

When importing the functions:

```java
import static example.rules.Conditions.all;
import static example.rules.Conditions.equalTo;
import static example.rules.Conditions.greaterThan;

Condition condition = all(
    equalTo("status", "PAID"),
    greaterThan("amount", 0)
);
```

The snippet expresses the condition structure close to how users state it: all sub-conditions must hold. `all` returns an object representing the composite condition, rather than filtering data immediately when the expression is constructed.

### 4.1. Grouping Functions by Responsibility

Do not dump every static DSL method into one giant class. You can split them by conceptual groups:

| Class | Responsibility | Example Methods |
|---|---|---|
| `RuleDsl` | Creating and declaring rules | `rule`, `when`, `then` |
| `Conditions` | Creating condition expressions | `all`, `any`, `not`, `equalTo`, `greaterThan` |
| `Actions` | Creating actions | `markEligible`, `reject`, `notify` |
| `Fields` | Referencing domain fields | `field`, `attribute` |
| `Values` | Creating or normalizing domain values | `value`, `literal` |

The names in this table are only examples. Class boundaries should follow the domain model and actual responsibilities. Too many tiny function groups can make imports cumbersome; an overly broad class causes member names to collide and become hard to find.

### 4.2. Complete Expressive Example of an Internal DSL

Assuming the library provides factory methods and fluent objects, users can write:

```java
import static example.rules.RuleDsl.rule;
import static example.rules.Conditions.all;
import static example.rules.Conditions.equalTo;
import static example.rules.Conditions.greaterThan;
import static example.rules.Actions.markEligible;

Rule paidOrder = rule("paid-order")
    .when(all(
        equalTo("status", "PAID"),
        greaterThan("amount", 0)
    ))
    .then(markEligible());
```

This code shows the interplay between the two techniques:

- Static imports let factory methods be called directly by simple names.
- The fluent API allows chaining instance methods such as `.when(...)` and `.then(...)` on the returned object.

The two techniques play different roles. Static imports shorten class names at static call sites; fluent APIs organize sequences of operations on an object. They can be combined to produce a more natural DSL syntax.

## 5. Distinguishing Static Imports from Fluent Calls

Both forms often appear side by side in an internal DSL, though their Java mechanisms differ.

| Characteristic | Static Import | Fluent API |
|---|---|---|
| Purpose | Allows using static member names without the type qualifier | Chains multiple operations via object return values |
| Mechanism | Java import and name-resolution rules | Instance or builder method calls |
| Example | `all(a, b)` | `rule("x").when(condition).then(action)` |
| Required element | Accessible static member | Object exposing appropriate methods |
| Usable standalone? | Yes | Yes |

Combined example:

```java
import static example.rules.Conditions.equalTo;

Rule rule = RuleDsl.rule("paid-order")
    .when(equalTo("status", "PAID"))
    .then(Actions.markEligible());
```

Here `equalTo` is called via a static import, while `when` and `then` are instance calls on a `RuleBuilder` object (the assumed return type of `RuleDsl.rule`).

## 6. Static Imports in a DSL API: Key Choices

### 6.1. Explicit Imports or Wildcard Imports?

Two styles:

```java
import static example.rules.Conditions.equalTo;
import static example.rules.Conditions.greaterThan;
import static example.rules.Conditions.all;
```

versus:

```java
import static example.rules.Conditions.*;
```

Explicit imports offer clear benefits:

- Readers know where short functions come from.
- IDEs and code reviews easily identify which members are used.
- Reduces the risk that adding a new import makes a call ambiguous or hard to resolve.
- Makes it easier to control the API surface used by a file.

Wildcards can be convenient when a DSL class provides a small, stable group of functions commonly used together. However, as classes grow or multiple classes share common method names, wildcards increase collisions and reduce traceability.

For library code or long-lived codebases, prefer explicit imports for important function groups. If a project chooses wildcards, maintain consistent conventions and keep the number of static import groups manageable.

### 6.2. One Facade Class or Multiple DSL Classes?

A single facade class can create a simple experience:

```java
import static example.dsl.Dsl.*;
```

The benefit is fewer import statements. The drawback is that the `Dsl` class can become a dumping ground for too many functions, where generic names collide and responsibilities become hard to separate.

Multiple domain-focused classes can make imports longer:

```java
import static example.dsl.Rules.rule;
import static example.dsl.Conditions.all;
import static example.dsl.Actions.notifyOwner;
```

In return, the origin and responsibility of each function are clearer. A middle ground is offering a facade for common cases while keeping specialized classes so users can import selectively.

### 6.3. Colliding Method Names

Many DSLs have very common names such as `of`, `value`, `all`, `any`, `not`, `get`, or `create`. Importing multiple same-named members from different types can make calls confusing or unresolvable.

Example illustrating a collision:

```java
import static example.rules.Conditions.value;
import static example.config.ConfigValues.value;

// Calling value(...) may be ambiguous if both methods match.
```

When a collision occurs, you can qualify the type name where needed:

```java
Condition condition = Conditions.value("status");
ConfigValue config = ConfigValues.value("region");
```

Or adjust the API design so names reflect the domain clearly, such as `fieldValue(...)` and `configValue(...)`. Avoid forcing unrelated concepts to share identical short names.

### 6.4. Purposeful Overloading

Java permits method overloading, allowing a DSL to offer forms like:

```java
equalTo("status", "PAID");
equalTo("retryCount", 3);
equalTo("enabled", true);
```

Overloading is convenient when calls share the same meaning and differ only in input types. However, too many overloads—especially involving `null`, generics, or boxing—can make calls ambiguous or produce confusing errors. Favor simple signatures, clear parameter types, and readable error messages.

## 7. Constants and Enums in DSLs

Static imports can also shorten references to constants or enum constants. This is useful when an internal DSL represents statuses, operators, or measurement units.

Enum example:

```java
package example.orders;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

Using the qualified name:

```java
if (status == OrderStatus.PAID) {
    // handle paid order
}
```

Statically importing a single enum constant:

```java
import static example.orders.OrderStatus.PAID;

if (status == PAID) {
    // handle paid order
}
```

You can import all enum constants:

```java
import static example.orders.OrderStatus.*;
```

This shortens expressions, but if multiple enums define `NEW`, `ACTIVE`, or `UNKNOWN`, the origin of a value can become unclear. For important or collision-prone statuses, keeping the type name like `OrderStatus.PAID` is often clearer.

## 8. Scope and Name Resolution Rules

A static import applies only within the compilation unit containing the import declaration. It does not propagate automatically to other files, packages, or callers of the current code.

Example:

```java
// OrderRules.java
import static example.rules.Conditions.equalTo;

class OrderRules {
    Condition condition = equalTo("status", "PAID");
}
```

Another Java file cannot use `equalTo(...)` simply because `OrderRules.java` imported it. That file must declare its own import or use the qualified name.

During name resolution, Java also considers members declared in the current type, inherited members, type imports, and static imports. If a name collides or cannot be resolved uniquely, the compiler reports an error. Therefore, static imports should not be treated as a mechanism for creating a global DSL namespace.

Practical guidelines:

- Use explicit imports when names are important or prone to collision.
- Keep type names where emphasizing the origin of a constant or method matters.
- Avoid wildcard imports from multiple DSL classes with common names.
- Do not turn a sensible instance call into a static method just to avoid qualification.
- When an IDE auto-adds imports, verify that the imported member comes from the right domain and carries the intended meaning.

## 9. Short Names and DSL Readability

The goal of an internal DSL is to make domain intent easy to recognize. Excessive shortening can strip away essential information.

Compare:

```java
rule("paid-order")
    .when(all(eq("status", "PAID"), gt("amount", 0)))
    .then(markEligible());
```

with:

```java
r("p").w(a(e("s", "P"), g("a", 0))).t(m());
```

The second snippet has fewer characters, yet readers cannot immediately recognize the concepts. Short names are valuable only when meaning and readability remain intact.

### 9.1. Naming by Role

In a rule-declaration DSL, names can be organized by role:

| Role | Example Names | Meaning |
|---|---|---|
| Starting a declaration | `rule` | Creates a rule |
| Condition | `when` | Declares applicability conditions |
| Outcome | `then` | Declares actions when condition holds |
| Logical combinators | `all`, `any`, `not` | Combines Boolean expressions |
| Comparisons | `equalTo`, `greaterThan` | Creates comparison conditions |
| Actions | `markEligible`, `reject` | Creates domain actions |

Names can resemble natural language, but the entire DSL does not need to imitate full English prose. The goal is a structure that is easy to read and understand, not mimicking prose.

### 9.2. Limit Hidden State and Side Effects

Static methods used to construct expressions should have predictable behavior. For example, `equalTo("status", "PAID")` should return a condition describing the comparison, not silently query a database or mutate global state.

Pure factory methods usually make a DSL easier to test: identical inputs produce identical descriptions, independent of call order or hidden state. Side-effecting actions should be represented explicitly and executed only at runtime.

### 9.3. Keep Data Types Clear

Short names should not come at the expense of type checking. Generic APIs and domain types allow the compiler to catch errors early:

```java
Condition<String> statusIsPaid = equalTo("status", "PAID");
Condition<Integer> retriesAllowed = lessThan("retryCount", 5);
```

This illustrates the concept; concrete types should match the library's design. If every value is erased to `Object` too early, the DSL loses part of Java's static-checking benefit.

## 10. Designing APIs That Work Well with Static Imports

For static imports to yield an approachable DSL, the API classes must be designed deliberately.

### 10.1. Expose Only Necessary Factory Methods

Do not mark every helper function `public static`. Internal helpers should remain package-private or private. The larger the public API surface, the higher the risk of name collisions and compatibility burdens.

### 10.2. Use Meaningful Return Types

Instead of returning `Object` or `String` from every operation, use domain types such as `Condition`, `Action`, `RuleBuilder`, or `PipelineStep`. Return types guide users to chain calls properly and allow the compiler to verify structure.

### 10.3. Avoid Generic Names in Broadly Imported Classes

Names like `create`, `get`, `value`, `of`, and `run` collide frequently. If they appear across multiple DSL groups, use more specific names or separate import groups. Short names can be retained on specialized facades, provided the context stays clear.

### 10.4. Document Expected Usage

Each group of static functions should include examples showing how to import and combine them. Javadoc should explain domain meaning, valid conditions, return values, and side effects. For DSLs, usage examples are often just as important as method signatures.

### 10.5. Test Examples Like Real User Code

DSL snippets in documentation should be compiled in tests or a sample project. This detects when a method is renamed, a signature changes, or a static import becomes invalid.

## 11. Complete Example of DSL Classes and Usage

The following example focuses on API form. Condition and action representation classes are simplified to highlight naming and imports.

```java
package example.dsl;

public final class TextConditions {
    private TextConditions() {}

    public static Condition contains(String field, String fragment) {
        return new TextCondition(field, "contains", fragment);
    }

    public static Condition startsWith(String field, String prefix) {
        return new TextCondition(field, "startsWith", prefix);
    }
}
```

Composite condition class:

```java
package example.dsl;

public final class Conditions {
    private Conditions() {}

    public static Condition all(Condition... conditions) {
        return new AllCondition(conditions);
    }

    public static Condition any(Condition... conditions) {
        return new AnyCondition(conditions);
    }
}
```

DSL consumer:

```java
import static example.dsl.Conditions.all;
import static example.dsl.TextConditions.contains;
import static example.dsl.TextConditions.startsWith;

Condition customerFilter = all(
    contains("email", "@example.com"),
    startsWith("customerCode", "VIP-")
);
```

The classes `Condition`, `TextCondition`, `AllCondition`, and `AnyCondition` are hypothetical domain types that must be defined in a real implementation. The example shows how static imports allow grouping functions by source class while letting users write expressions like a small language inside Java.

## 12. Common Mistakes

### 12.1. Wildcard Importing Too Many Classes

When multiple classes provide functions named `of`, `value`, `all`, or `get`, wildcards make code hard to trace and can cause name-resolution errors. Import selectively or qualify type names where needed.

### 12.2. Choosing Overly Short Names

Names like `x`, `v`, `f`, or `p` can make expressions hard to understand without strong context. Favor short yet familiar words with stable meanings.

### 12.3. Confusing Static Imports with Aliases

Static imports do not rename members. If an API name does not fit the domain, design a wrapper or deliberately rename the API.

### 12.4. Making Every Function Static

Not every operation is a factory. If an action requires object state, permissions, or runtime dependencies, forcing it into a static method can make the API hard to control and test.

### 12.5. Using Static Imports to Hide Origin

If `max`, `value`, or `of` appears across multiple domains, unqualified calls may leave readers unsure which function is being used. Keep the class name when origin matters.

### 12.6. Trading Clarity for Fewer Lines of Code

An internal DSL should be easy to read in reviews, logs, and documentation. A short expression that forces readers to check multiple classes can cost more to maintain than a qualified form.

## 13. Guidelines and Practical Conventions

When designing an internal DSL in Java, you can apply these conventions:

1. Identify domain concepts and desired phrasing before choosing method names.
2. Use `public static` methods for factories or utility functions that truly belong in the public API.
3. Group functions by domain responsibility so users can import from clearly named classes.
4. Prefer explicit imports for important or collision-prone names.
5. Use limited wildcards when a small, stable facade class provides a cohesive set of functions.
6. Choose short, familiar, unambiguous names; avoid cryptic abbreviations.
7. Use domain return types and generics where appropriate to preserve static checks.
8. Keep side-effecting calls explicit; expression-building factories should be predictable.
9. Qualify type names when doing so clarifies origin or avoids collisions.
10. Compile and test DSL examples in documentation as part of API testing.

Static imports should be a deliberate presentation choice. When omitting a class name obscures meaning, keep the class name. When simple names make domain expressions clearer, static imports can significantly improve DSL readability.

## 14. Self-Check Questions

1. What does `import static` do in Java? How does it differ from a regular type import?
2. Distinguish single-member static import from static import on demand. When should each be preferred?
3. Why can a static import neither import an instance method nor support aliasing?
4. How do static imports support internal DSLs? Do they change Java's syntax or semantics?
5. Distinguish static imports from a fluent API using a code snippet containing both static and instance calls.
6. Why are names like `x`, `v`, or `proc` generally unsuitable for a long-lived DSL API?
7. What can happen when wildcard-importing multiple classes that define methods with the same name?
8. Design a utility class with static methods for a domain you know, write the import statements, and compose a short, readable DSL expression.

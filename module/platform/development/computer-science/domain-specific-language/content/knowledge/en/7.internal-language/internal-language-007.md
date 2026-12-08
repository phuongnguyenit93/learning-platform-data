# Limits of Grammar

## An Internal DSL's Grammar Depends on the Host Language

An internal domain-specific language (internal DSL or embedded DSL) is built inside an existing programming language. Designers provide APIs, data types, functions, classes, and supporting constructs so users can express domain concepts. DSL programs are still processed by the host language's lexer, parser, and compiler.

This creates a fundamental constraint: **an internal DSL cannot arbitrarily define a new grammar outside what the host language permits**. It can feel like a dedicated language through naming and API structure, yet the actual syntax must still follow the host language's rules.

For example, in Java, a library can provide a fluent API allowing you to write:

```java
Rule freeShipping = rule("Free shipping")
    .when(allOf(
        orderTotal().atLeast(money(1_000_000, VND)),
        customerSegment().is(VIP)
    ))
    .then(set(shipmentFee(), money(0, VND)));
```

The library can name functions close to business language, yet users still have to write dots, parentheses, commas, semicolons where required, and obey Java expression rules. A library cannot introduce a `WHEN` keyword or invent a new statement with arbitrary structure as if it were part of Java.

By contrast, an external DSL with its own frontend can define syntax like:

```text
RULE "Free shipping"
WHEN order.total >= 1000000 VND
  AND customer.segment IS VIP
THEN shipment.fee = 0 VND
```

Both expressions can describe the exact same rule, but only the second is parsed according to a dedicated grammar defined by the DSL. When using an internal DSL, host-language limits must be treated as part of API design decisions.

## What Does Grammar Mean in This Context?

A grammar is the set of rules determining how small elements combine into valid structures. At the lexical level, a language specifies which tokens exist: identifiers, keywords, numbers, strings, operators, and delimiters. At the syntactic level, it specifies how tokens combine into expressions, statements, declarations, and blocks.

An internal DSL can change *how* host language elements are used via a library, but cannot arbitrarily alter:

- Which characters and tokens the host language's lexer recognizes.
- Which words are reserved keywords and which can be used as names.
- Which expression and statement forms the parser accepts.
- Operator precedence and associativity.
- Where function calls, lambdas, declarations, or blocks can appear.
- Rules for parentheses, delimiters, statement termination, and scope.
- Host-language rules for name resolution, overloading, typing, and expression evaluation.

A good DSL API leverages built-in constructs deliberately. A poor API forces users to fight host syntax, write excessive parentheses, or read confusing chains of calls.

## Common Syntactic Constraints

### Cannot Invent New Keywords

Host language keywords are fixed by the language specification. An ordinary library cannot turn a function name into a new keyword or tell the parser to accept an undefined construct.

In Java, `when`, `then`, or `rule` can serve as method names if they do not conflict with identifier and keyword rules in the Java version in use. However, they remain identifiers within a Java expression rather than special syntax tokens.

Example:

```java
rule("VIP discount")
    .when(customerIsVip())
    .then(applyDiscount(10));
```

Here `rule`, `when`, and `then` are method calls. The compiler does not understand them as dedicated DSL grammar constructs; it simply checks them against Java method invocation rules.

If designers want `WHEN ... THEN ...` syntax without parentheses or dots, a custom parser or compiler-level language extension is required. When DSL text is placed inside a string and passed to a separate parser, the string's contents are already a sub-language with its own frontend, even if hosted inside Java code.

### Cannot Freely Choose Delimiters and Symbols

A custom language might choose `:` to open a block, a keyword to close a block, or a special symbol to join conditions. An internal DSL must use whatever tokens the host language permits in the corresponding syntactic position.

For instance, Java requires parentheses for function calls:

```java
condition.and(otherCondition);
```

This cannot be replaced by arbitrary syntax like:

```text
condition AND otherCondition
```

unless `AND` is a method or expression written in a valid Java construct. Even when a host language supports operator overloading, which symbols are allowed and how the parser interprets them remain dictated by the host language.

### Function Call Syntax Can Make Expressions Verbose

Internal DSLs typically rely on method calls, builders, or factory functions. Each call requires parentheses and may require positional or named arguments according to host language rules.

A simple query can become a chain of calls:

```java
query()
    .select(customerName())
    .from(orders())
    .where(orderStatus().is(PAID))
    .groupBy(customerId())
    .having(sum(orderTotal()).greaterThan(money(10_000_000, VND)))
    .execute();
```

This API style can be readable to programmers familiar with fluent APIs, yet it still carries Java's syntactic shape. Parentheses, dots, and nested calls can distance expressions from how domain experts describe requirements.

### Cannot Define Arbitrary Block Structures

An external DSL can define blocks with custom keywords and rules. An internal DSL must use block constructs supported by the host language, such as lambdas, closures, blocks, or callback-accepting functions.

In Java, a builder can use a lambda:

```java
workflow("Order fulfillment", flow -> {
    flow.step("Validate order", this::validateOrder);
    flow.step("Capture payment", this::capturePayment);
    flow.step("Arrange shipment", this::arrangeShipment);
});
```

Lambdas help group operations and can make a DSL feel more natural. However, `{}` braces, `;` semicolons, parameter types, and return rules still belong to Java. If a DSL requires block syntax unlike Java lambdas, a library cannot modify the parser to create it.

### Line Breaks and Statement Terminators Are Constrained

Some languages use newlines to separate statements; some require terminators; some make semicolons optional in certain positions. An internal DSL must accept the host language's policy.

In Java, semicolons terminate many statements. Line breaks generally serve only for formatting and do not automatically end an expression in ways a DSL designer can customize. This affects how long rules or declaration lists are laid out.

### Cannot Arbitrarily Change Operator Precedence

Precedence and associativity determine how an expression is grouped without parentheses. For example, in many languages multiplication precedes addition, and comparisons have different precedence from logical operators.

If an internal DSL wants symbols like `+`, `*`, `&&`, or `||` to carry custom meaning, it must still follow the precedence and parsing rules set by the host language. A library cannot instruct the parser to group expressions according to a custom precedence table.

Example in Java:

```java
boolean result = a || b && c;
```

Under Java rules, this is parsed as `a || (b && c)`. A DSL API cannot alter this grouping. If business intent requires a different grouping, the author must use parentheses or explicit function structures:

```java
boolean result = anyOf(a, allOf(b, c));
```

In languages with operator overloading, designers can change what operation an operator performs on custom types, but cannot necessarily alter its precedence or associativity. This capability depends on each host language.

## Limits Imposed by Specific Host Languages

The degree of freedom for an internal DSL varies by language. Some languages offer flexible expression syntax, concise lambdas, extension methods, or operator overloading; others enforce stricter function-call syntax.

| Host Language | Internal DSL Capabilities | Notable Limitations |
|---|---|---|
| Java | Fluent APIs, builders, lambdas, method references, generics, annotations | No user-defined operator overloading; function-call and parenthesis syntax is explicit; cannot add new keywords or statements via a regular library |
| Kotlin | Extension functions, lambdas with receivers, infix functions, operator overloading, named arguments | Still bound by Kotlin grammar; keywords, precedence, and statement structure are fixed by the language; some DSL syntax can become confusing with nested receivers |
| Scala | Functions, implicits/givens, extension methods, operator notation, flexible method syntax | Parser rules, character-based operator precedence, and the type system can introduce complexity; users must understand Scala conventions |
| Ruby | Blocks, method chaining, symbols, dynamic dispatch, near-natural-language syntax | Flexibility can defer errors to runtime; DSL relies on conventions and runtime behavior; method names still follow Ruby syntax |
| Python | Functions, decorators, context managers, operator overloading, fluent APIs | Cannot add arbitrary statement syntax via a library; indentation and Python grammar govern structure; many structural or type errors may appear only at runtime without extra tooling |

This table summarizes general language capabilities; exact details depend on language versions and libraries. Do not assume that having operator overloading or extension functions means you can define an entirely new grammar.

## Keyword and Identifier Constraints

Host languages enforce their own identifier rules. A word may be reserved, carry special meaning in a given context, or clash with library names.

When designing a DSL API, consider:

- Does a function name collide with a host language keyword?
- Can domain names be confused with common classes, variables, or methods?
- Are prefixes or namespaces needed to prevent collisions?
- Can static imports, extension methods, or aliases shorten names?
- Can overloaded names across multiple types make calls ambiguous?
- Does the IDE suggest the right DSL elements or clutter completion with unrelated APIs?

For instance, in Java, `record` became a restricted keyword in Java 16; an API must use names compatible with target Java versions. The name `when` works as an identifier in Java yet may carry special meaning in another host language. Consequently, DSL APIs must respect the version and rules of the actual compilation environment.

## Constraints from Host Expressions and Type Models

Expressiveness is not limited solely by characters and delimiters. The host language's expression structure and type system also shape how the domain is modeled.

### Expressions and Statements Differ Across Languages

Some languages allow nearly every construct to return a value; others draw a sharp line between expressions and statements. If a DSL wants a rule block used in an expression position where the host language only allows statements, designers must use lambdas, functions, or suitable wrappers.

For example, in Java, a lambda can be an expression lambda or a block lambda:

```java
Function<Order, Boolean> eligible = order -> order.total().isPositive();

Consumer<Order> action = order -> {
    order.setPriority(Priority.HIGH);
    audit(order);
};
```

The lambda type determines whether it returns a value or executes an action. The DSL must design functional interfaces and method signatures matching each usage site.

### Overload Resolution Can Create Ambiguous Calls

Internal DSLs often use overloading to keep APIs concise. Yet when multiple methods share a name with closely related parameter types, the compiler may fail to resolve the intended overload or readers may struggle to predict which method gets called.

Hypothetical example:

```java
where(isEligible(null));
```

If a library has multiple overloads taking `Customer`, `Order`, or another type, passing `null` can make the call ambiguous. Likewise, lambdas without explicit parameter types can sometimes be hard to resolve when overloads accept different functional interfaces.

You can mitigate this by using distinct method names, clear wrapper types, bounded generics, or explicit types at call sites.

### Host Types Do Not Automatically Match Domain Types

A domain has concepts like Money, Percentage, Temperature, Distance, AccountId, or OrderStatus. Representing all of them as `String`, `int`, or `double` leaves many domain rules unexpressed in types.

An internal DSL can define value objects or dedicated types for clarity:

```java
Money total = Money.of(1_000_000, Currency.VND);
Percentage discount = Percentage.of(10);
```

This strengthens type checking yet still follows the host language's object construction and method syntax. An external DSL might allow domain literals like `1000000 VND`, whereas a typical Java internal DSL needs constructors or factory methods to express the same idea.

### Generics and Type Inference Have Limits

Generics and type inference make DSL APIs concise, yet host-language inference rules sometimes fall short when resolving types in deeply nested expressions. Users may have to add explicit type arguments or split expressions into intermediate variables.

In an API with deeply nested lambdas, parameter types can become hard to infer if generic signatures are complex. Adding new overloads or abstractions can also change how the compiler resolves existing calls.

## Constraints on Semantics and Evaluation Timing

Even when API syntax reads naturally, an internal DSL inherits how the host language evaluates expressions, invokes functions, and handles side effects. This is a major constraint because DSL meaning can be affected by host behaviors outside the domain.

### Evaluation Order and Short-Circuiting

If a DSL uses the host language's logical operators, evaluation order and short-circuiting follow that language. If it uses functions such as `allOf(a(), b())`, you must consider whether arguments are evaluated eagerly before the function runs or passed as lambdas to defer execution.

In Java, the call:

```java
allOf(checkInventory(), chargePayment());
```

evaluates its arguments before invoking `allOf`. Even if `checkInventory()` returns false, `chargePayment()` has already run. If the intent is to run the second check only when the first holds, the API must accept `Supplier<Boolean>` or an expression structure that does not execute eagerly.

Lambda example:

```java
allOf(
    () -> checkInventory(),
    () -> chargePayment()
);
```

Even this requires clearly defining evaluation order, short-circuiting, and side effects. Never assume a function named `allOf` automatically shares the exact semantics of the host language's `&&` operator.

### Side Effects and Declarativeness

A rule DSL typically wants expressions to *describe* conditions and actions rather than execute immediately during configuration. Yet if the API uses ordinary Java functions, calls can run immediately and produce side effects.

Example:

```java
rule("Payment")
    .when(paymentCaptured())
    .then(chargeCustomer());
```

If `paymentCaptured()` and `chargeCustomer()` execute immediately, the rule may run while constructing the DSL rather than inside the rule engine runtime. The API must cleanly separate *constructing an expression* from *evaluating an expression*, usually via descriptor objects, deferred lambdas, or an AST.

### Impact on Program Analyzability

If an internal DSL lets users call any arbitrary host-language function, tooling cannot fully analyze program meaning from API structure alone. Functions might read files, make network calls, mutate state, or depend on external data.

To enable static analysis, optimization, or policy checking, teams typically restrict the API and store logic as structured data. This makes the DSL easier to analyze while limiting arbitrary host-logic calls.

## Techniques to Mitigate Grammar Constraints

An ordinary library cannot eliminate host-language constraints, yet an API can be designed to lessen their impact.

### Fluent APIs and Method Chaining

A fluent API organizes method calls into a chain where each method returns an object enabling the next step.

```java
query()
    .from(orders())
    .where(status().is(PAID))
    .orderBy(createdAt().descending())
    .limit(20);
```

This creates a reading cadence close to a descriptive sentence, reduces intermediate variables, and helps IDEs suggest next steps. Avoid overly long chains, inconsistent method names, or builder states that permit invalid call orders.

### Builder Pattern and State-Typed APIs

The Builder pattern breaks complex construction into steps. Different return types can constrain valid next steps:

```java
interface RuleStart {
    RuleCondition when(Condition condition);
}

interface RuleCondition {
    RuleAction then(Action action);
}

interface RuleAction {
    Rule build();
}
```

Users must call `when` before `then`, and only then `build`. This design uses Java's type system to eliminate certain invalid states at compile time. It does not change Java's grammar, yet leverages Java's grammar and type system to provide a well-ordered API.

### Lambdas and Closures

Lambdas can represent scopes or groups of actions:

```java
workflow("Order")
    .step("Validate", order -> validate(order))
    .step("Ship", order -> arrangeShipment(order));
```

In languages with receiver lambdas or more flexible closures, syntax can feel closer to a standalone DSL. Still, phrasing remains bounded by host-language rules and callback types defined by the API.

### Static Imports, Extension Methods, and Aliases

Some languages allow bringing functions or extension methods into scope to reduce prefixes and make expressions concise. Java has static imports; Kotlin has extension functions; other languages have module imports or namespace aliases.

These techniques cut syntactic noise without creating new grammatical structures. Weigh name-collision risks and whether readers can tell where functions originate.

### Operator Overloading When Supported by the Host Language

Languages such as Kotlin, Scala, Python, or C++ allow forms of operator overloading. This can bring DSL expressions closer to mathematical or logical notation.

Hypothetical example in a language supporting overloading:

```text
order.total >= minimumTotal && customer.isVip()
```

Operators can map to methods on domain types. However, operator overloading does not let you invent arbitrary symbols, does not necessarily alter precedence, and can make operator meaning surprising. Use it when the operation matches reader intuition.

### Annotations, Decorators, and Metadata

Annotations or decorators attach metadata to classes, functions, or program elements:

```java
@RuleDefinition(name = "VIP discount")
@When("customer.segment == VIP")
@Then("discount.rate = 10")
public class VipDiscountRule {
}
```

This is an illustrative example. Annotations declare metadata-style configuration, while strings inside annotations are still parsed by a separate parser or library logic. Annotation processors can verify certain conditions at compile time, yet do not alter Java grammar itself.

## When Should You Switch from an Internal DSL to an External DSL?

If a team constantly has to work around host-language syntax, that is often a sign that an internal DSL no longer fits the need.

Common warning signs:

- Users have to write excessive parentheses, builder calls, or wrapper types for simple rules.
- Java or host-language syntax prevents domain experts from reading or editing rules directly.
- Domain-specific keywords, block structures, literals, or operators are needed that the host language cannot express naturally.
- Programs must be checked and analyzed independently of the host compiler or runtime.
- The same language must run across multiple platforms or backends.
- DSL logic needs to be stored as data files, reviewed, and versioned independently of application code.
- The internal API grows increasingly complex trying to simulate another grammar via method calls.

Moving to an external DSL requires investing in a lexer/parser, AST, semantic analyzer, diagnostics, formatter, and tooling. Therefore, do not switch merely because internal syntax looks slightly imperfect. Weigh gains in readability, verification, governance, and deployment independence against frontend engineering costs.

## Distinguishing an Internal DSL from an External DSL Embedded in Strings

A commonly confused case is Java code containing a string with custom syntax:

```java
String ruleText = """
    RULE "VIP discount"
    WHEN customer.segment IS VIP
    THEN discount.rate = 10%
    """;

Rule rule = dslParser.parse(ruleText);
```

The surrounding Java is the host language; `ruleText` is parsed by a dedicated parser according to the DSL's grammar. This is an **external DSL embedded or passed in a string**, not a pure internal DSL relying strictly on Java syntax.

This distinction matters because a dedicated parser can define arbitrary keywords and structures inside the string, yet takes full responsibility for syntax errors, source locations, type checking, and IDE integration. Java code merely loads, configures, or invokes the DSL frontend.

Another option is using annotation processors, compiler plugins, or macro systems if the host language and tooling permit. These mechanisms can extend or transform code at certain stages, yet carry their own constraints, depend on the compiler, and should not be mistaken for unrestricted grammar customization across arbitrary programs.

## Process for Designing an Internal DSL Accounting for Grammar Limits

To avoid building an API that looks good on paper yet is awkward in the host language, design from realistic usage examples.

1. **Identify writers and readers:** programmers, domain experts, or both; how familiar are they with the host language?
2. **Collect representative tasks:** pick common rules, complex cases, and exceptional scenarios.
3. **Draft expressions in host-language syntax:** use real constructs such as method calls, lambdas, builders, or supported operator overloading.
4. **Mark syntactic noise:** spot which parentheses, dots, parameter types, or nested structures obscure intent.
5. **Select suitable abstractions:** fluent APIs, builders, lambdas, extension methods, domain types, or declarative structures.
6. **Check parser and type-system limits:** never assume a library can alter keywords, precedence, scope, or compiler type inference.
7. **Check semantics and evaluation timing:** separate expression construction from execution, and clarify evaluation order and side effects.
8. **Test with target users:** ask them to read, write, edit, and explain expressions without the author beside them.
9. **Evaluate the migration threshold:** if host syntax clearly gets in the way, compare the cost of an external DSL or hybrid model.

For instance, if Java expressions grow long from nesting `allOf`, `anyOf`, and `not`, the team can refine API names or adopt a structured builder. If users need syntax resembling plain English or Vietnamese sentences, renaming functions may fall short; testing a dedicated grammar is worthwhile then.

## Conclusion

Grammar limits are a core constraint when building internal DSLs. An internal DSL can create domain vocabulary and APIs while leveraging host-language data types, functions, lambdas, and tooling, yet it remains bound by the host language's tokens, keywords, delimiters, expression forms, operator precedence, and evaluation rules.

Techniques like fluent APIs, builders, lambdas, extension methods, static imports, and operator overloading can make expressions more natural within what the host language allows. When syntax, user needs, or static-analysis requirements exceed those bounds, an external DSL with its own frontend may be the right choice. The decision should rest on realistic expressions, clarity, verifiability, and long-term ownership cost.

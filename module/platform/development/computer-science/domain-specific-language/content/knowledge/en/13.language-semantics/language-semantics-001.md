# Static Semantics

## 1. What Is Static Semantics in a DSL?

Static semantics is the set of rules that determine whether a program is meaningfully valid before it is executed. These rules are checked against the source code, the syntax tree, or the parsed program model. They complement the syntactic grammar: a piece of code can be structurally valid yet still lack valid meaning within the language's domain.

For example, a rule DSL might allow the syntax:

~~~text
rule large-order {
    when order.total > 10000000
    then require_manual_review()
}
~~~

The code may satisfy the grammar, yet there are still questions that must be checked:

- Is the variable `order` declared in the current scope?
- Is `order` a data type that has a `total` property?
- Is `total` a numeric value that can be compared with the integer `10000000`?
- Does the function `require_manual_review` exist and can it be called in this context?
- Is the rule `large-order` declared with a duplicate name?
- Does the action return a type compatible with the position where it is used?

These questions belong to static semantics. They are typically resolved before the program runs, during the analysis, type checking, or compilation phase.

Static semantics is particularly important for a DSL because the language often represents business rules, infrastructure configurations, queries, or workflows. A small mistake such as using the wrong currency unit, referencing the wrong property, or calling a nonexistent action can lead to incorrect results in a real system.

## 2. Distinguishing Syntax, Static Semantics, and Dynamic Semantics

These three concepts answer three different questions:

| Aspect | Question | Example |
|---|---|---|
| Syntax | Is the program written according to the structure permitted by the grammar? | Does a `rule` block have complete braces and keywords? |
| Static semantics | Are the elements in the program used validly according to the language rules? | Are variables declared, and are data types compatible? |
| Dynamic semantics | When executed, what behavior and results does the program produce? | Is the rule triggered when an order reaches the threshold? |

Example:

~~~text
let quantity: Integer = "three";
~~~

If the grammar permits variable declarations and string literals in this position, the statement may be syntactically valid. However, it violates static semantics if `Integer` cannot accept a value of type `String`. The program must be rejected before execution.

Another example:

~~~text
let quantity: Integer = 3;
let available: Integer = 0;
let average = quantity / available;
~~~

The variables and the division operation may be valid in terms of types, and thus pass static checks. At runtime, however, division by zero can cause an error. This is a dynamic semantics issue because it depends on actual values at execution time.

The boundary is not always absolute. Some languages can check for division by zero when the denominator is a known constant, while still needing a runtime check if the value comes from external data. The core point is that static semantics checks properties that can be determined from the program and the information available prior to execution.

## 3. Rules That Typically Belong to Static Semantics

A DSL may define many kinds of static rules:

| Rule Group | What Is Checked | Example |
|---|---|---|
| Declarations and identifiers | Names must be declared and not duplicated in scopes where duplicates are forbidden | Do not reference an undeclared variable |
| Scope | Names may only be used where they are in effect | A local variable cannot be used outside its block |
| Type system | Expression types match the context in which they are used | Do not add a `String` to a `Money` value |
| Function signatures | Argument counts and types match | A function expecting `Region` cannot receive `Order` |
| Pre-checkable domain rules | Declared values or static structure satisfy constraints | Do not declare two rules with the same identifier |
| Structural completeness | Required fields or branches are provided | An action must specify a `destination` |
| Permissions and capabilities | Elements are only called in permitted contexts | A function accessing sensitive data can only be used in an authorized policy |

Not every business rule can be checked statically. For instance, whether an account has sufficient balance usually depends on runtime data. However, the language can check in advance that the balance expression is compared against a monetary value of the same currency type.

## 4. Name Resolution and Scope

### 4.1. What Is Name Resolution?

Name resolution is the process of determining which declaration a name in a program refers to. When encountering a name such as `order`, `customer`, or `calculateFee`, the analyzer must locate the corresponding variable, function, type, module, or property.

Example:

~~~text
let threshold: Money<VND> = money(5000000, VND);

rule review-order {
    when order.total > threshold
    then require_manual_review()
}
~~~

Inside the rule, `threshold` must be resolved to a declaration in an accessible scope. If no such declaration exists, the program has an undefined name error.

### 4.2. Scope

Scope determines where a name is in effect. A DSL may have:

- Global scope: declarations usable across the entire program or module.
- Module scope: declarations visible only within the module.
- Block scope: declarations valid within a block.
- Function scope: parameters and local variables that exist only inside a function.
- Rule or workflow scope: context variables that exist only within a rule or processing step.

Example:

~~~text
let currency = VND;

rule domestic-order {
    let threshold = money(1000000, currency);
    when order.total > threshold
    then approve()
}

rule international-order {
    when order.total > threshold
    then request_review()
}
~~~

If `threshold` is only declared in the scope of `domestic-order`, the rule `international-order` cannot use that name. A static checker must detect this error instead of waiting until the rule is triggered.

### 4.3. Name Shadowing and Duplicate Declarations

Some languages allow a declaration inside a child scope to shadow a name from a parent scope:

~~~text
let limit = 100;

rule special-case {
    let limit = 50;
    when order.quantity > limit
    then request_review()
}
~~~

In `rule special-case`, `limit` may refer to the value `50`. If the DSL permits shadowing, this rule must be clearly documented. If it does not permit shadowing, the checker should report a duplicate declaration or invalid shadowing error.

Name resolution results should not implicitly depend on file traversal order. If the DSL supports multiple modules, rules must specify imports, namespaces, aliases, lookup order, and circular dependency handling.

## 5. Type Systems and Type Checking

### 5.1. Data Types Prevent Meaningless Expressions

A type system defines which values can be used in each position and which operations are valid. It helps catch errors early, such as:

- Adding a date to an address.
- Comparing VND currency with USD currency without conversion.
- Calling a function with missing or mismatched argument types.
- Assigning a nullable result to a variable that requires a non-null value.
- Using an action where a Boolean-returning expression is required.

DSL example:

~~~text
let quantity: Integer = 3;
let unitPrice: Money<VND> = money(120000, VND);
let total: Money<VND> = quantity * unitPrice;

when total > money(500000, VND) {
    require_manual_review();
}
~~~

The checker can verify that:

- `quantity` has type `Integer`.
- `unitPrice` has type `Money<VND>`.
- Multiplying `Integer` by `Money<VND>` yields `Money<VND>`.
- Both sides of the comparison have type `Money<VND>`.
- The `when` condition has type `Boolean`.

If the final literal is replaced with `money(500000, USD)`, the program must be rejected or require an explicitly declared currency conversion.

### 5.2. Type Rules Can Be Described with Typing Judgments

In type theory, a typing judgment is commonly written as:

\[
\Gamma \vdash e : T
\]

This notation means: in declaration environment Γ, expression `e` has type `T`. Environment Γ contains information about variables, functions, types, and active declarations.

For example, if Γ specifies that `quantity` has type `Integer` and `unitPrice` has type `Money<VND>`, a typing rule can deduce:

\[
\frac{
  \Gamma \vdash quantity : Integer
  \qquad
  \Gamma \vdash unitPrice : Money<VND>
}{
  \Gamma \vdash quantity \times unitPrice : Money<VND>
}
\]

This rule illustrates that multiplying a quantity by a unit price produces a monetary value in the same currency. A real-world DSL may have a simpler or richer type system, but it must consistently define how the type of each expression is derived.

### 5.3. Static Typing and Dynamic Typing

In a statically typed language, expression types are determined or checked before execution. In a dynamically typed language, many type errors only surface when the program runs.

| Approach | Characteristics | Advantages | Trade-offs |
|---|---|---|---|
| Static typing | Checks types before running | Early detection, IDE support, and optimizations | May require type annotations or inference rules |
| Dynamic typing | Checks types during execution | Flexible with changing data and structures | Some errors only appear when a branch is executed |
| Gradual typing | Combines statically typed regions and flexible regions | Enables incremental adoption | Requires defining checks at the boundary between regions |

Business configuration DSLs typically benefit from static typing for core concepts such as money, dates, identifiers, statuses, and condition outcomes. Certain input data may still only have a concrete type known at runtime; in such cases, runtime checks are required at the data ingestion boundary.

## 6. Type Inference and Expression Types

Not every DSL requires the author to annotate the type of every variable. The checker can infer types (type inference) from the assigned expression or the usage context.

Example:

~~~text
let quantity = 3;
let unitPrice = money(120000, VND);
let total = quantity * unitPrice;
~~~

If the literal `3` is inferred as `Integer`, `money(...)` returns `Money<VND>`, and multiplication has a defined rule, the checker can infer that `total` has type `Money<VND>`.

Type inference keeps a DSL concise, but it should not make types unpredictable. When there is insufficient information, the compiler should report that the type cannot be inferred rather than silently choosing an unsafe type.

Example:

~~~text
let result = empty();
~~~

If `empty()` can return a list of any element type, the checker cannot determine the list type from this call alone. The user may need to provide an explicit type annotation:

~~~text
let result: List<Order> = empty();
~~~

### 6.1. Contextual Expression Checking

Some expressions can be checked based on the type required by their context. For example, a lambda can infer its parameter type from the function receiving it:

~~~text
orders.filter(order => order.status == "PAID")
~~~

If `filter` takes a function `Order -> Boolean`, the checker can infer that `order` has type `Order` and that the comparison expression returns `Boolean`.

Conversely, when multiple overloads or candidate types exist, the checker needs clear selection rules. If a unique match cannot be chosen, it should require a type annotation or report an ambiguity error.

## 7. Checking Function Signatures and Overloads

A function in a DSL has a signature consisting of its name, parameter count, parameter types, and return type. The static checker must verify that a call matches a valid signature.

Example:

~~~text
function isEligible(customer: Customer): Boolean;
function calculateFee(order: Order): Money<VND>;

let eligible = isEligible(currentCustomer);
let fee = calculateFee(currentOrder);
~~~

If a user writes `calculateFee(currentCustomer)`, the checker detects that an argument of type `Customer` is incompatible with the `Order` parameter.

A DSL may support overloading, meaning multiple functions with the same name but different signatures:

~~~text
function format(value: Date): String;
function format(value: Money): String;
~~~

When encountering `format(order.createdAt)`, the checker selects the overload accepting `Date` if `createdAt` has type `Date`. If multiple overloads match equally well, the program has an ambiguous call error.

Overload resolution rules should specify:

- Are implicit type conversions allowed?
- Which conversions are considered safe?
- Is an exact type match preferred over a supertype?
- Can a `null` value match multiple overloads?
- How are generic types inferred from arguments and return types?

Overly broad implicit conversions can hide bugs. For business-domain DSLs, explicit conversions should generally be required for critical quantities such as currencies, time zones, or units of measure.

## 8. Checking Properties and Domain Structure

Beyond primitive types, DSLs often have domain types such as `Order`, `Customer`, `Product`, `Region`, or `Money`. Static semantics can check which members can be accessed and which structures are required.

Example:

~~~text
when order.customer.status == "ACTIVE"
    and order.total > money(1000000, VND)
then approve()
~~~

The checker must know that:

- `order` has type `Order`.
- `Order` has properties `customer` and `total`.
- `customer` has property `status`.
- `status` has a type comparable to `String` or the corresponding enum.
- `total` has type `Money<VND>`.
- `approve()` can be called in an action position.

If the DSL uses a schema to define structures, the checker can load the schema and validate property paths. When the schema changes, schema versioning or compatibility policies are needed so existing programs are not interpreted unexpectedly.

### 8.1. Static Domain Constraints

Some business conditions can be checked in advance because their values are already known in the program:

~~~text
policy "domestic-shipping" {
    allowedRegions = ["NORTH", "CENTRAL", "SOUTH"];
    defaultRegion = "MOON";
}
~~~

If the checker knows the valid set of values for `Region`, it can detect that `defaultRegion` is not in the allowed set. Conversely, if `region` comes from an API request at runtime, validating the actual value must occur at runtime.

The boundary between static validation and runtime validation depends on what data is available at check time. A rule should not be called static if its outcome depends on mutable data that the compiler cannot know.

## 9. Static Checking Steps in a DSL Processing Pipeline

A typical pipeline can be organized as follows:

~~~mermaid
flowchart TD
    A["Source code"] --> B["Lexer"]
    B --> C["Parser"]
    C --> D["AST"]
    D --> E["Name resolution"]
    E --> F["Type checking"]
    F --> G["Static validation"]
    G --> H["IR / Code generation"]
    H --> I["Runtime"]
~~~

Main steps:

1. **Lexer:** recognizes tokens and source positions.
2. **Parser:** validates structure against the grammar and produces the AST.
3. **Name resolution:** finds the declaration corresponding to each name.
4. **Type checking:** infers and checks expression types.
5. **Static validation:** validates domain constraints and structural rules determinable before execution.
6. **IR or code generation:** produces an intermediate representation or target code if the program is valid.

The exact order may vary. For example, the parser might build part of the symbol table while reading, while type checking might need information from multiple modules. Some compilers perform multiple analysis passes to handle forward declarations or cross-module dependencies.

What matters is that phases have clear contracts: syntax errors, name errors, type errors, and static constraint errors must be categorized and reported with accurate source locations.

## 10. Symbol Tables and Checking Environments

A symbol table is a data structure that stores information about declared identifiers. It may contain:

- Variable, function, type, or module names.
- Data types and signatures.
- Scopes or namespaces.
- Declaration locations in source code.
- Access permissions or export visibility.
- Metadata for checking and IDE suggestions.

Simple model example:

~~~java
public record Symbol(
        String name,
        Type type,
        SymbolKind kind,
        SourceLocation declarationLocation) {
}

public enum SymbolKind {
    VARIABLE,
    FUNCTION,
    TYPE,
    MODULE
}
~~~

When the checker encounters an identifier, it looks it up in the current scope's symbol table and then walks parent scopes or imported namespaces according to the DSL's rules. If not found, it emits a diagnostic for an undeclared name.

For multi-module DSLs, symbol tables can be partitioned per module and linked via an import graph. Circular imports must be detected if the language disallows them, and behavior must be defined when two modules export the same name.

## 11. Static Semantic Error Diagnostics

A good checker does not merely say a program is wrong; it helps the author locate the exact issue and how to fix it.

A diagnostic typically includes:

- A stable error code.
- Severity level: `error`, `warning`, or `info`.
- A concise message.
- Start and end positions in the source code.
- Context or related symbol names.
- A fix hint when possible.

Example:

~~~text
ERROR DSL-TYPE-014: Cannot compare Money<VND> with Money<USD>.
  at rules/discount.dsl:12:18
  Expression: order.total > money(100, USD)
  Hint: Convert currencies explicitly or compare values with the same currency.
~~~

The message clearly specifies the type error, location, and remediation direction. It is far more useful than a generic error like `Invalid expression`.

### 11.1. Error, Warning, and Lint

Not every issue needs to fail the program:

| Level | Meaning | Example |
|---|---|---|
| Error | The program is invalid and cannot continue compiling under the contract | Nonexistent function name, type mismatch |
| Warning | The program is valid but risky or uses a construct slated for removal | Using deprecated syntax |
| Info | A suggestion to make code clearer | An expression can be written more concisely |
| Lint | Team quality or style rule | Rule name does not follow naming convention |

Static semantics should focus on language-level validity. Lints can supplement with style rules and recommendations. Mixing everything into hard errors makes it hard for users to distinguish real errors from team formatting preferences.

### 11.2. Multiple Errors and Error Recovery

A compiler can report multiple errors in a single checking pass rather than stopping immediately at the first error. However, after a syntax error or name resolution error, subsequent steps may lack enough information to continue checking.

The checker can use an internal error type or `unknown` type to keep analyzing the rest of the program without generating a cascade of spurious errors. For instance, if `customer` is undeclared, the checker should avoid emitting noisy follow-on errors for every subsequent property access such as `customer.name`, `customer.email`, and `customer.status`.

## 12. Limitations of Static Checking

Static checking cannot know every value or every runtime situation. A program that is valid in static semantics can still fail at runtime due to:

- Input data failing business conditions.
- External services being unavailable.
- Missing files or resources.
- Runtime access permissions being denied.
- Concurrency conflicts or timeouts.
- A computation that is type-valid but invalid for a specific value.

For example, a checker can verify that `order.customerId` has type `CustomerId` and `loadCustomer` accepts `CustomerId`. It cannot guarantee that the customer actually exists in the database at runtime.

Therefore, static checking and runtime checking complement each other:

- Static checking detects errors early that can be deduced from the program and schemas.
- Runtime checking validates live data and actual execution conditions.
- Storage-layer constraints protect data against concurrent writes and contention.
- Operational procedures capture errors that cannot be detected before execution.

One should never promise that a program passing the static checker is guaranteed to run successfully or safely in all environments.

## 13. Designing Static Semantics for a New DSL

When building a DSL, clearly define what is checked before execution:

1. **Define namespaces and scopes.** Where are names declared, how can they be imported, and is shadowing allowed?
2. **Design the type model.** Are there primitive types, domain types, generics, nullables, or union types?
3. **Define expression rules.** Which types does each operator accept and return?
4. **Specify type conversions.** Which conversions are automatic and which must be explicit?
5. **Define function signatures.** How are parameters, return types, overloads, and generics handled?
6. **Select statically checkable domain constraints.** Distinguish statically declared data from data known only at runtime.
7. **Build the symbol table and checker.** Preserve source location information for accurate error reporting.
8. **Design diagnostics.** Error codes, severities, messages, and hints should be consistent.
9. **Create a test suite.** Include valid programs, syntax errors, name errors, type errors, and edge cases.
10. **Document the contract.** State clearly which conditions are checked pre-execution and which are validated at runtime.

For example, if a DSL is used for pricing, the type system can distinguish `Money<VND>`, `Money<USD>`, `Percentage`, and `Quantity`. The checker can then catch adding a percentage to money, or comparing two different currencies, before the program is deployed.

## 14. Testing the Static Checker

A static checker must be tested with both valid and invalid programs. Each rule should have conforming examples and violating examples:

~~~text
# Valid: both sides share the same currency type
let total: Money<VND> = money(500000, VND);
when total > money(100000, VND) {
    approve();
}

# Invalid: comparing two different currencies
when total > money(100, USD) {
    approve();
}
~~~

Common test categories:

- Unit tests for each name resolution and type inference rule.
- Golden tests for diagnostics, line/column positions, and fix hints.
- Integration tests for imports, namespaces, and cross-module dependencies.
- Regression tests for bugs the checker previously mishandled.
- Property-based tests for automatically generated expressions and type combinations.
- Performance tests with large programs or many modules.

When changing the grammar or type system, verify whether previously valid programs are still accepted under the compatibility policy. A modified checker can inadvertently reject valid programs or accept invalid ones.

## 15. Common Design Mistakes

### Checking Only Syntax

A program that parses successfully is not necessarily meaningful. Without name resolution and type checking, many errors only appear when a rule executes. Define the minimal static rules for the domain.

### Using Overly Generic Types

If every value is treated as `Object` or `String`, the checker cannot catch unit, currency, and domain-type mistakes. Use specific types for important concepts.

### Overly Broad Implicit Conversions

Automatically converting `String` to a number or `USD` to `VND` without an exchange rate can mask bugs. Only allow conversions when there is a clear rule and no loss of meaning.

### Unspecified Scope and Resolution Order

If the same name can refer to multiple declarations without clear precedence rules, programs become unpredictable. Specify namespaces, imports, shadowing, and duplicate declarations.

### Confusing Static Validation with Runtime Validation

A checker cannot guarantee that an external record exists or that a service will respond. Partition responsibilities according to when data becomes available.

### Confusing Diagnostics

Error messages lacking source positions or merely saying "syntax error" make fixes difficult. Attach source spans, stable error codes, and expression context.

### Generating Cascading Errors

A single undeclared identifier can trigger a flood of false type errors. The checker needs recovery mechanisms and an `unknown` type to reduce noise.

## 16. Conclusion

Static semantics defines the conditions a DSL program must satisfy prior to execution. It encompasses name resolution, scoping, type checking, function signatures, domain structure, and constraints determinable from source code and available metadata. As a result, many bugs are caught early and authors receive diagnostics right where the problem occurs.

A sound design distinguishes syntax, static semantics, and dynamic semantics; defines a consistent type system and scoping rules; structures a clear analysis pipeline; and provides error messages with accurate locations and stable codes. Static checking does not replace runtime checking, since actual data and environment state are only known when the program runs.

When designing a DSL, ask yourself: which errors can be detected from the program before it runs, what information is needed to prove validity, and what must still be checked at runtime? Answering these questions clearly keeps the language safe, understandable, and well suited to its problem domain.

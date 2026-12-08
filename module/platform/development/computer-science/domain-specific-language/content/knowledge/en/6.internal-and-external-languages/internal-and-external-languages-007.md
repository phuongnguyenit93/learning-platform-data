# Comparing Type Safety Between Internal and External DSLs

## Learning Objectives

After this lesson, learners can:

- Explain type safety and distinguish it from syntax checking, static type checking, and business rule validation.
- Describe how an internal (or embedded) DSL leverages the host language's type system.
- Describe how an external DSL builds its own type system and semantic checker.
- Compare error detection timing, expressiveness, error message quality, tooling, and implementation cost between the two approaches.
- Identify cases where a DSL appears type-safe yet can still accept invalid data or fail at runtime.
- Choose a type-checking strategy suited to the domain, users, and execution environment.

## 1. Context: Internal DSLs and External DSLs

A Domain-Specific Language (DSL) provides expressions tailored to a field or group of tasks. When designing a DSL, a team must decide whether the language will be based on the syntax of an existing programming language or have independent syntax.

An **internal DSL (or embedded DSL)** is built inside a host language. It leverages functions, objects, data types, generics, operators, and mechanisms of the host language to create specialized expressions. For example, Gradle Kotlin DSL uses Kotlin to describe build configurations; LINQ in C# lets queries be expressed using C# constructs.

An **external DSL** has its own syntax, separate from the syntax of a host programming language. A dedicated tool reads and processes that language. SQL, CSS, and regex are familiar examples. An external DSL typically requires a grammar, parser, and corresponding semantic processor or runtime.

The two approaches differ in where syntax is defined and where programs are checked. This difference affects type safety, yet does not predetermine which DSL is safer. An internal DSL can leverage a strong type system in its host language; an external DSL can build a very strict static type system of its own. Conversely, both can be designed loosely and catch errors only at runtime.

## 2. What Is Type Safety?

Type safety is the degree to which a language or system prevents programs from performing invalid operations on data types. For example, adding two integers may be valid; taking the length of a string may be valid; however, invoking an integer-only operation on an order object value must be rejected unless appropriate conversion rules exist.

In practice, type safety is not merely declaring variables with types. A type-safe system must ensure expressions are constructed and processed according to defined typing rules. Depending on the language, checking can happen before execution, during execution, or a combination of both.

### 2.1. Static Type Checking and Dynamic Type Checking

- **Static type checking:** the system checks types prior to execution, typically during compilation or program analysis. Type-mismatch errors can be detected early.
- **Dynamic type checking:** the system checks types when expressions are executed. A program may be accepted before running yet raise a type error on a specific branch or input.

Static checking helps catch many errors early and supports development tooling. Dynamic checking is more flexible when types are only known from actual data, though some errors only surface when the program reaches the relevant case.

A DSL can combine both approaches. For example, the compiler can check types of known expressions, while the runtime continues validating data received from external files or services.

### 2.2. Valid Syntax Does Not Mean Valid Types

Syntax specifies which constructs may be written. Syntax checking answers the question: does the input string follow the grammar?

Type checking answers the question: are the values and operations in that construct compatible with each other?

For example, a grammar might accept the expression:

~~~text
total + "free"
~~~

This expression can be syntactically valid if the grammar permits addition between any two expressions. However, if `total` has a numeric type and `"free"` has a string type, the type checker can reject it because addition is not defined for that pair of types.

A successful parse only proves the input has a valid structure. It does not prove the expression makes sense or can execute safely.

### 2.3. Valid Types Do Not Mean Valid Business Logic

An expression can be completely valid in terms of types yet still violate domain rules. For example, subtracting two monetary values of the same `Money` type may be type-valid, yet the refund amount could exceed the amount collected. Similarly, a date value may have the right `Date` type yet fall outside the range permitted by business policy.

Therefore, at least four layers of checking should be distinguished:

| Checking Layer | Question | Example Error |
|---|---|---|
| Syntax | Does the structure match the grammar? | Missing closing brace |
| Name resolution | Does the name exist in context? | Referencing non-existent field `order.prcie` |
| Types and static semantics | Are operands and operations compatible? | Adding `Money` and `Customer` |
| Domain rules and runtime | Is the concrete value valid in the real scenario? | Refund exceeds collected amount |

A good DSL defines which layer is checked at which time and returns errors specific enough for the author to fix.

### 2.4. Why Does Type Safety Matter for DSLs?

DSLs are commonly used to describe rules, queries, configurations, or workflows. A mistyped expression can cause configuration failures, produce incorrect results, or trigger errors while processing live data.

Type safety can:

- Catch nonsensical operations early.
- Prevent accessing non-existent properties or invoking operations on the wrong object kind.
- Reduce bugs caused by mixing up units, states, or data kinds.
- Support autocompletion, navigation, and refactoring in IDEs.
- Clarify the contract between DSL authors and the execution engine.

The level of safety should match the consequences of an error. A color configuration DSL may tolerate some errors caught when loading configuration; a DSL controlling payments, access permissions, or production workflows needs stricter validation.

## 3. Type Safety in Internal DSLs

### 3.1. Internal DSLs Leverage the Host Language's Type System

Because an internal DSL is expressed as code in a programming language, the host language's compiler or type checker can check many expressions. If the DSL API is designed with concrete types, users can receive errors right at compile time.

For example, a query DSL embedded in Kotlin can provide typed functions and expression types. A DSL in Java can use generics and interfaces to restrict valid operations. C# can use types, extension methods, and expression trees to build queries.

The major advantage is that the team does not have to build an entire type system from scratch. The host language's type system, compiler, IDE, refactoring tools, and libraries already exist.

### 3.2. Example: Typed Expressions in an Embedded DSL

Suppose a DSL needs to represent integer expressions. We can model expressions with a type parameter:

~~~kotlin
sealed interface Expr<T>

data class IntLiteral(val value: Int) : Expr<Int>
data class TextLiteral(val value: String) : Expr<String>

data class Add(
    val left: Expr<Int>,
    val right: Expr<Int>
) : Expr<Int>

fun add(left: Expr<Int>, right: Expr<Int>): Expr<Int> =
    Add(left, right)
~~~

Here, `Expr<Int>` represents an expression yielding an integer; `Expr<String>` represents an expression yielding a string. The `add` function only accepts two integer expressions. When a programmer tries to pass a `TextLiteral` where `Expr<Int>` is required, the Kotlin compiler can report an error before the program runs.

Example usage:

~~~kotlin
val price = IntLiteral(120)
val quantity = IntLiteral(3)
val total = add(price, quantity)
~~~

The call below will not satisfy the function's parameter types:

~~~kotlin
val invalid = add(IntLiteral(120), TextLiteral("three"))
~~~

The snippets above illustrate type design ideas, not a complete DSL library. The key point is that API signatures express domain constraints directly within the host language's type system.

### 3.3. Using Dedicated Types to Distinguish Business Concepts

A common mistake is using the same primitive type for different concepts. For example, customer IDs and order IDs are both represented as `String`. The compiler cannot distinguish the two values if the API only requires `String`.

An internal DSL can create dedicated types:

~~~kotlin
@JvmInline
value class CustomerId(val value: String)

@JvmInline
value class OrderId(val value: String)

data class Order(
    val id: OrderId,
    val customerId: CustomerId
)

fun loadOrder(id: OrderId): Order = TODO()
~~~

When using `CustomerId` where `OrderId` is needed, a type error can be caught at compile time. This approach distinguishes two concepts even when the underlying storage representation is a string for both.

The idea can be extended with `Money`, `Percentage`, `EmailAddress`, `PositiveQuantity`, or dedicated state types. Specialized types make DSL signatures reflect domain vocabulary and reduce mix-ups between values sharing the same physical form.

### 3.4. Encoding Valid States Using Types

Some internal DSLs can use generic types or state types to restrict the sequence of operations. For example, a workflow API can distinguish a draft order from a confirmed order:

~~~kotlin
sealed interface OrderStage
data object Draft : OrderStage
data object Confirmed : OrderStage

class Order<S : OrderStage> internal constructor(
    val id: OrderId
)

fun confirm(order: Order<Draft>): Order<Confirmed> =
    Order(order.id)
~~~

The signature of `confirm` indicates that the operation takes a draft order and returns a confirmed order. A fully designed API might not expose confirmed-only operations on `Order<Draft>`.

This technique is commonly called **typestate**. It puts part of the state-transition rules into the type system so the compiler can check them.

However, typestate does not automatically verify every business condition. For example, an order may only be confirmed when stock is available and the payment method is valid. Conditions that depend on live data still need to be checked at runtime or in another validation layer.

### 3.5. Generics and Expression Types Help Constrain Operations

Generics allow an API to express relationships between input and output types. For example, a filter function can accept a boolean expression and a collection of elements of type `T`, and return a collection of elements of the same type `T`.

~~~kotlin
data class Field<T>(val name: String)
data class Predicate<T>(val description: String)

fun <T> greaterThan(field: Field<Int>, value: Int): Predicate<T> =
    Predicate("$field > $value")
~~~

This is only a sketch of the idea. In a real DSL, signatures should clearly express the type of the object containing the field, the field's value type, and the result type. Well-designed generics eliminate many invalid combinations right at the API level.

Designers can also use sealed classes, interfaces, variance, extension functions, type inference, or marker types to restrict valid structures.

### 3.6. Advantages of Type Safety in Internal DSLs

- **Reusing the compiler:** many type errors are caught by the host language's existing tools.
- **Early feedback:** errors can appear right in the IDE or during compilation.
- **Autocompletion and navigation:** the IDE understands expression types and can suggest matching fields, functions, and methods.
- **Safer refactoring:** renaming DSL types or functions can be assisted by tools finding and updating call sites.
- **Leveraging libraries:** the DSL can use the host language's type system, generics, collections, and abstractions.
- **Lower implementation cost:** teams can focus on the domain API instead of writing a standalone parser and type checker.

### 3.7. Limitations and Risks of Internal DSLs

An internal DSL is not automatically safe simply because the host language has a strong type system.

**Overly generic APIs:** if every value is accepted as `Any`, `Object`, `dynamic`, or a generic catch-all type, the compiler no longer has enough information to verify domain operations.

~~~kotlin
fun setValue(target: Any, value: Any) {
    // Compatibility checking may be pushed to runtime.
}
~~~

**Unsafe casts:** manual casts, unchecked casts, reflection, or untyped data access can break guarantees created by the API.

**External data:** values read from JSON, CSV, databases, or HTTP usually must be parsed and validated. Having an object in code with type `Order` does not prove the original input data was a valid order.

**Unencoded domain constraints:** an API might allow adding two `Money` values without checking currency units; might allow negative quantities if only `Int` is used; or might allow invoking operations in an invalid state if types are too broad.

**Technical error messages:** compiler errors may talk about generics, overloads, or parameter types, whereas DSL users need to know that “quantity must be greater than 0”.

**Syntax constrained by the host language:** if the host language does not permit a suitable expression style, the DSL can become hard to read or require many parentheses and function calls. This does not directly reduce type safety, but can make the API awkward and encourage authors to work around checks.

## 4. Type Safety in External DSLs

### 4.1. External DSLs Must Define Their Own Checking Process

An external DSL has its own syntax, so the host language's compiler does not directly understand DSL content. A processing tool typically needs these stages:

1. Read source strings.
2. Perform lexical and syntactic analysis.
3. Build an Abstract Syntax Tree (AST).
4. Resolve names and scopes.
5. Check types and static semantics.
6. Interpret, generate code, or create an execution plan.
7. Check conditions depending on actual data at runtime.

The parser can confirm that an expression conforms to the grammar, yet the type checker must understand the type of each expression and the rules of each operator. This is a responsibility the external DSL development team must design and implement.

### 4.2. Example: Type Checking for an Expression DSL

Suppose an external DSL allows writing:

~~~text
let quantity = 3
let unitPrice = 120
let total = quantity * unitPrice
~~~

The parser can create an AST containing variable declarations and a multiplication. The type checker determines that `quantity` and `unitPrice` are integers, and multiplying two integers yields an integer, so the final expression is valid.

If the author changes it to:

~~~text
let quantity = 3
let unitPrice = "one hundred twenty"
let total = quantity * unitPrice
~~~

The grammar may still accept this text. However, the type checker must determine that multiplying `Int` and `String` is unsupported, and report an error at the multiplication expression.

A helpful message could be:

~~~text
Type error at line 3:
  quantity * unitPrice
Expected: numeric operand
Found: String for unitPrice
~~~

This message requires the tool to preserve source locations in the AST and know the type of each variable. A parser alone does not provide all of that information.

### 4.3. Building a Custom Type System

An external DSL can choose a type system suited to the domain:

- **Primitive types:** integers, floating-point numbers, strings, booleans, dates/times.
- **Domain types:** order, customer, money, address, product.
- **Composite types:** lists, sets, records, optionals, results.
- **Enumerated types:** order status, payment type, priority level.
- **Function types:** input types and result type of an expression or action.
- **Parameterized types:** for example `List<Order>` or `Option<Customer>`.

The type system must define assignment, type conversions, type compatibility, type inference, and missing-value handling. It does not need to support every feature of a general-purpose language; only what is needed for tasks in the domain.

### 4.4. Type Checking on the AST

A common implementation approach is attaching types to each AST node after parsing. For example, an AST for addition may have two child nodes. A recursive checker determines the type of each child node and looks up the rule for addition.

A simple rule can be described as:

~~~text
type(42) = Int
type("hello") = String
type(left + right) = Int
    if type(left) = Int and type(right) = Int
~~~

If a condition is not satisfied, the checker produces a type error and prevents the expression from proceeding to the execution stage.

In more complex DSLs, the type checker may need a type environment, symbol table, name scopes, parameterized types, and inference rules. Some DSLs use a single-pass type checker; others need multiple passes to resolve references or dependencies.

### 4.5. Checking Against Schema and Context

Query or configuration DSLs often depend on an external schema. For example, the expression `order.total` is only valid if the current schema has an `order` object and a `total` field with a known type.

The type checker must be supplied with schema or domain model information. If the schema changes, checking results may change too. Therefore, schema versions, metadata loading, and checking timing must be defined.

A query DSL may check:

- Whether the table, object, or field name exists.
- What the field's type is.
- Whether the comparison is compatible.
- Whether functions receive the right count and types of arguments.
- Whether the result value fits the usage context.

For example, if `order.createdAt` has type `DateTime`, comparing it to an arbitrary string must be rejected or require an explicit conversion. If the system automatically converts strings to dates, conversion rules and parse errors must be defined.

### 4.6. Levels of Type Safety an External DSL Can Provide

An external DSL is not required to be a dynamically typed language. Teams can choose one of these strategies:

| Strategy | Behavior |
|---|---|
| No separate type checking | Parser only builds structure; many errors appear only at execution |
| Dynamic type checking | Checks types when evaluating expressions |
| Static type checking | Analyzes and rejects mistyped expressions before execution |
| Static combined with runtime checking | Checks what is known ahead of time; validates live data and conditions at runtime |
| Schema-driven types | Checks expressions against a target environment's schema or metadata |

For example, a rule DSL can type-check expressions right when a rule is saved, yet still must validate actual order data when applying the rule.

### 4.7. Advantages of Type Safety in External DSLs

- **Freedom to design the type system:** the language can select type concepts close to the domain without being constrained by a host language.
- **User-friendly syntax:** keywords and constructs can be designed for readability by domain experts.
- **Domain-aligned error messages:** tools can explain errors using business terminology, source locations, and fix suggestions.
- **Environment-independent analysis:** the same DSL can be checked across multiple platforms if typing rules are specified consistently.
- **Pre-execution checking:** tools can reject mistyped configurations or rules before deployment to operations.
- **Supporting multiple interfaces:** the same AST and type model can be used by a text editor, visual interface, or API.

### 4.8. Costs and Risks

**Must build and maintain the type checker yourself:** the team must specify rules, handle errors, test edge cases, and keep behavior consistent across versions.

**A parser does not replace a type checker:** a strict grammar can still accept expressions that are invalid in type or business logic.

**Schema information can become stale:** an expression valid against an old schema may be wrong under a new schema. Tools must detect version mismatches or re-verify before execution.

**Scalability of the type system:** adding generics, overloads, type inference, higher-order functions, or optional types increases checker complexity. If the language grows without control, error messages can become cryptic and analysis performance can degrade.

**Gap between static checks and live data:** the checker can only prove what the type model and available input information allow. It cannot foresee every value from external services or every environmental condition.

## 5. Direct Comparison of Internal and External DSLs

| Criterion | Internal DSL | External DSL |
|---|---|---|
| Where syntax is defined | Host language syntax and DSL API | Dedicated grammar |
| Where type checking happens | Primarily via the host language's compiler/type checker and additional library checks | Dedicated type checker in the DSL tool |
| Initial cost | Often lower if host language is suitable | Higher due to needing parser, AST, and checker |
| Static checking capability | Leverages host type system; depends on API quality | Can build custom static checking to a chosen degree |
| Freedom of type system | Constrained or shaped by the host language | Can be designed close to the domain |
| Error messages | May be technical compiler errors | Can be tailored to the language and business domain |
| IDE and refactoring | Usually leverages host-language tooling | Requires language server or plugin integration for a comparable experience |
| External data | Still needs parsing and validation at boundaries | Parser and checker typically handle DSL source data; domain data still needs validation |
| Usability for non-programmer experts | Depends on familiarity with the host language | Can design dedicated, more approachable syntax |
| Cross-platform deployment | Depends on host runtime and ecosystem | Can be more independent if multiple backends exist |
| Version control | Tied to host language API and versions | Team manages the DSL's grammar, type system, and runtime |
| Key risks | Overly generic APIs or abuse of escape hatches | Inaccurate checker, cryptic errors, or stale schemas |

This table should not be read as an absolute rule. An internal DSL can build custom validators and friendly error messages; an external DSL can perform only dynamic type checking. Actual safety depends on implementation, not merely on the internal or external label.

## 6. The Same Problem Through Two Implementations

Suppose the sales domain has a rule: a percentage discount may only be applied to an order when the percentage is within the range 0 to 100.

### 6.1. Expressed as an Internal DSL

An embedded API can define dedicated types:

~~~kotlin
@JvmInline
value class Percentage private constructor(val value: Int) {
    companion object {
        fun of(value: Int): Percentage {
            require(value in 0..100)
            return Percentage(value)
        }
    }
}

data class OrderId(val value: String)

fun applyDiscount(
    orderId: OrderId,
    percentage: Percentage
) {
    // Submit request to apply discount.
}

val discount = Percentage.of(15)
applyDiscount(OrderId("ORD-100"), discount)
~~~

The `Percentage` type disallows constructing values via a public constructor; the factory function checks the range. The `applyDiscount` function strictly requires `OrderId` and `Percentage`, so it will not mistakenly accept an arbitrary string or an unvalidated numeric type.

However, this example may still need additional checks: does the order exist, is the order eligible for discounts, does the caller have permission, and can the program reach the service? The type system settles part of the contract, while state-dependent conditions still must be handled.

### 6.2. Expressed as an External DSL

An external syntax might allow:

~~~text
discount order "ORD-100" by 15 percent
~~~

The parser confirms the statement structure. Next, the name resolver identifies `order` and the object's type; the type checker verifies that `15 percent` has type `Percentage` and operands match; the validator checks that the value lies within 0 to 100. Finally, the runtime looks up the order and verifies remaining business rules.

If the author enters:

~~~text
discount order "ORD-100" by "fifteen" percent
~~~

the parser may still read the text, yet the checker must report that the percentage value must be a number. If `150 percent` is entered, the type is structurally still `Percentage`, yet domain validation must reject it because the value is out of range.

### 6.3. Comparing Guarantees

| Case | Internal DSL | External DSL |
|---|---|---|
| Passing a string where a percentage is required | Compiler can reject if API uses `Percentage` type | Dedicated type checker must detect |
| Out-of-range percentage value | Constructor or factory must check | Validator or domain type must check |
| Invalid order ID | Must parse/validate when constructing `OrderId` or accessing data | Must check literal syntax and validate ID |
| Non-existent order | Runtime must check | Runtime must check |
| Already-shipped order cannot be discounted | Domain/runtime rule must check | Domain/runtime rule must check |

Both implementations can achieve equivalent guarantees if they define the same types, rules, and data validations. Differences lie in tooling and where rules are expressed.

## 7. Design Principles to Increase Type Safety

### 7.1. Model Types After Domain Concepts

Avoid using one general type for values with different meanings. For example, `OrderId`, `CustomerId`, and `ProductId` should be distinct types if swapping them could cause bugs.

Similarly, you can use `Money` instead of `Double`, `Percentage` instead of an arbitrary floating-point number, `EmailAddress` instead of an unvalidated string, and dedicated state types for workflow stages.

### 7.2. Prefer Representing Only Valid States

If the domain has a finite set of states, use enums or explicit representative types. If only certain operations are permitted in each state, consider typestate or state-separated APIs.

For external DSLs, enumerated types and state-transition rules can be defined in the type checker. An expression invoking an action is only valid when the source state matches.

### 7.3. Minimize Overly Broad Types and Arbitrary Casts

Types like `Any`, `Object`, `dynamic`, free-form strings, or schemaless key-value maps discard information the checker needs. If you must use them at system boundaries, convert early into validated domain types.

Do not use casts to silence compiler errors without proving the data actually has the right type.

### 7.4. Separate Parsing, Type Checking, and Domain Validation

Designing a clear pipeline helps report errors with accurate root causes:

~~~text
DSL Source
   |
   v
Parser
   |
   v
AST
   |
   v
Name and type resolution
   |
   v
Domain rule checking
   |
   v
Execution plan / target code
   |
   v
Runtime validation and execution
~~~

With an internal DSL, part of the pipeline is handled by the host language's compiler. Still, parsing input data, validating domain values, and execution may require separate layers.

### 7.5. Validate at Data Boundaries

Data from files, users, APIs, message queues, or databases can be malformed or violate rules. Do not treat external data as valid merely because after parsing it gets assigned to a broad type.

One approach is using unvalidated types at the boundary, then converting to validated types only once all necessary conditions pass. For example, an input string is parsed into `OrderId`; the system can then check format or confirm the ID exists depending on requirements.

### 7.6. Specify Typing Rules with Examples

For every DSL operation, document:

- Accepted input types.
- Result type.
- Type conversion or coercion rules.
- Handling of null or missing values.
- Error conditions and corresponding messages.
- Valid and invalid cases.

For example, comparing `Date` with `Date` may be valid; `Date` with `String` requires explicit conversion; `Money` with `Money` may only be compared if currency units are compatible.

### 7.7. Make Errors Actionable

A good message should state location, expression, expected type, actual type, and how to fix it. For DSLs aimed at business experts, express errors in domain vocabulary.

Example:

~~~text
Cannot compare Order Total with Order Creation Date.
Order Total has type Money; Order Creation Date has type DateTime.
Please choose a monetary field or compare the date with a date value.
~~~

Clear error messages help users fix the real cause and reduce the need to understand internal compiler details.

## 8. Testing Type Safety

### 8.1. Testing Valid Expressions

For each type and operator, include cases proving valid combinations are accepted. For example:

- `Int + Int` returns `Int`.
- `Money + Money` returns `Money` if units match.
- `Date < Date` returns `Boolean`.
- An existing field is accessed in the right context.

### 8.2. Testing Mistyped Expressions

Create negative cases to verify the checker rejects invalid combinations:

- `Int + String`.
- `Money * Customer`.
- Accessing a non-existent field.
- Calling a function with the wrong number of arguments.
- Passing `CustomerId` to a parameter expecting `OrderId`.
- Comparing values of incompatible types.

For internal DSLs, these cases can be tested via compile tests or tests verifying snippets fail to compile. For external DSLs, parser and type-checker tests should verify both the error type and source location.

### 8.3. Testing Domain Rules and Runtime Data

Type checking does not replace business testing. You must test:

- Boundary values such as 0, negative numbers, and maximum limits.
- Missing or null values.
- Incompatible units.
- States that disallow operations.
- Schema data changes.
- Non-existent or unreachable resources.
- Errors from external services.

### 8.4. Testing Cross-Version Consistency

When changing the type system or schema, test old DSL sources. If an expression previously valid is now rejected, determine whether that is an intentional change or a compatibility regression.

For internal DSLs, changing API signatures can break compilation of user code. For external DSLs, changing the grammar or type checker can render old configuration files invalid. Migration rules and applicable versions must be clearly documented.

## 9. When Should You Choose an Internal or External DSL?

### 9.1. Internal DSLs Are Usually Suitable When

- DSL authors are programmers familiar with the host language.
- The existing ecosystem offers a good type system and development tools.
- Domain tasks can be expressed clearly via APIs, functions, or builders.
- Reusing types, libraries, and the compiler is important.
- The team wants to reduce the cost of building a custom parser and tools.

If high safety is required, design APIs using domain types, generics, sealed types, or typestate; avoid APIs accepting every value under a generic catch-all type.

### 9.2. External DSLs Are Usually Suitable When

- Users need dedicated syntax readable in business terms.
- The DSL must be written or edited by people unfamiliar with the host programming language.
- Syntax must remain stable and independent of implementation languages.
- Multiple runtimes or multiple backends must be supported.
- The language needs constructs that cannot be conveniently expressed in the host language's syntax.

If type safety is required, treat the type checker as a core component of the DSL tooling. Specify the type system, schema, semantic checks, error messages, and version compatibility from the outset.

### 9.3. Combining Both Approaches

A system can use an external DSL for users to describe rules, then parse into an AST or typed model in a general-purpose language. Execution can be built in Kotlin, Java, C#, or another language.

Conversely, an internal DSL can read external configuration, parse it into data, and convert it into validated domain types. This is common when convenient configuration syntax is desired while keeping a typed execution API.

The important boundary is preventing unvalidated data from flowing deep into processing logic merely because it was parsed into a generic structure.

## 10. Decision Process

When choosing an implementation approach, the team can walk through these questions:

1. Who will write and maintain the DSL: programmers or domain experts?
2. Does the host language have a type system expressive enough for the domain's concepts?
3. Do users need custom syntax or syntax close to business language?
4. Which errors must be caught before running and which depend on live data?
5. Are schemas and metadata available at checking time?
6. How strict does typing need to be?
7. Are IDE support, autocompletion, refactoring, and domain error messages required?
8. Who will build and maintain the parser, type checker, or DSL API?
9. Does the DSL need to run across multiple platforms or versions?
10. Is the cost of maintaining the type system justified by the error-reduction benefits?

The decision can be recorded in a short table:

| Factor | Choice or Requirement |
|---|---|
| Primary users | Programmers / domain experts / both |
| Implementation approach | Internal / external / hybrid |
| Checking level | Static / dynamic / static combined with runtime |
| Domain types | Primitives / dedicated types / parameterized types |
| Schema | Fixed / versioned / dynamically loaded |
| Validation timing | Compile time, save time, deploy time, runtime |
| Error messages | Technical / domain-oriented / combined |
| Compatibility | Versioning and migration policy |

## 11. Common Misconceptions

### “Internal DSLs Are Always Type-Safe Because They Use a Statically Typed Language”

Incorrect. If the API uses `Any`, `Object`, `dynamic`, unsafe casts, or only checks data at runtime, many errors can still slip past the compiler. Type safety depends on API design and data boundaries.

### “External DSLs Cannot Do Static Type Checking”

Incorrect. External DSLs can have their own grammar, AST, type system, and type checker. Many tools can reject mistyped expressions before execution.

### “The Parser Accepting Means the Expression Is Valid”

Incorrect. The parser primarily checks structure. Whether names exist, types are compatible, and domain rules are valid belong to other analysis steps.

### “If the Compiler Reports No Errors, Business Logic Is Guaranteed Correct”

Incorrect. The compiler checks what is encoded in the type system and API. It does not automatically know whether an order actually exists, whether the user has permission to act, or whether current policy permits the transaction.

### “More Complex Types Always Mean Safer”

Not necessarily. An overly complex type system can be hard to learn, hard to maintain, and produce confusing error messages. The goal is encoding meaningful distinctions and preventing common misuse at reasonable cost.

## 12. Self-Check Exercises

### Exercise 1: Distinguishing Checking Layers

A DSL has the statement:

~~~text
set order.total = "one hundred"
~~~

Explain what the parser, type checker, and business validator will check. Identify why this statement can be syntactically valid yet mistyped.

### Exercise 2: Designing Domain Types

A system has `CustomerId`, `OrderId`, and `ProductId`, yet currently all use strings. Propose dedicated types for the three concepts and describe one bug the compiler can prevent when APIs require exact types.

### Exercise 3: Comparing Two Implementations

Express an order-filtering condition in two ways:

- An embedded DSL API in Kotlin, Java, or C#.
- An external DSL syntax of your own design.

Point out where type checking occurs, who is responsible for implementing the checker, and how error messages may differ.

### Exercise 4: Finding Limits of Static Checking

A DSL only allows cancelling orders in the `PENDING` state. The expression passes type checking, yet at runtime the order has already transitioned to `SHIPPED`. Explain why this error cannot be eliminated by static type checking alone and propose the required validation step.

### Exercise 5: Planning a Type-Safety Strategy

A team wants to let business specialists write pricing rules in text files. Propose a pipeline from parser to runtime, the domain types needed, how to check percentage values, and how to report errors. Also state how to manage versioning when field names in the schema change.

## Conclusion

Type safety is the ability to prevent invalid operations on data types. Internal DSLs can leverage the host language's compiler and type system, especially when APIs purposefully use domain types, generics, and typestate. External DSLs can build custom type systems and type checkers to validate ASTs, schemas, and domain rules prior to execution. Both approaches still need validation of input data and runtime-dependent business conditions. Therefore, actual safety is determined by specified rules, checker implementation, error message quality, and testing processes—not merely by whether a DSL is internal or external.

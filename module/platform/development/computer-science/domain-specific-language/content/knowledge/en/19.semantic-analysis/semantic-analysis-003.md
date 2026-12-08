# Type Constraints

In a Domain-Specific Language (DSL), an expression can be syntactically valid yet still invalid because its values and operations are type-incompatible. For example, adding a date to an address, passing a string to a function expecting a monetary amount, or assigning a payment status to a datetime attribute are all cases that can be parsed syntactically but make no sense under the DSL's type system.

**Type constraints** are conditions that the types of expressions, variables, parameters, attributes, and results must satisfy for a program to be meaningful. During semantic analysis, the compiler or interpreter collects these constraints, determines whether they can all hold simultaneously, and reports errors if conflicts arise.

Type constraints help a DSL prevent nonsensical operations, maintain domain model consistency, and catch errors early. They also form the foundation for type inference, function call checking, generics, overloading, and data validation at runtime boundaries.

## 1. What is a type constraint?

The type of an expression describes the kind of value the expression can produce along with the operations permitted on that value. A type constraint is a relational condition between one or more types.

For example, with addition:

```text
order.quantity + extraQuantity
```

if the DSL defines integer addition, both operands must have types compatible with `Integer`, and the result has type `Integer`. The constraint can be represented conceptually as:

```text
type(order.quantity) = Integer
type(extraQuantity) = Integer
type(result) = Integer
```

In practice, a DSL may allow more combinations, such as `Integer + Decimal -> Decimal`. In that case, the constraint does not require the two types to be strictly equal, but rather requires them to belong to an allowed set of combinations.

### 1.1. Constraints vs. type declarations

A type declaration states what type a component has:

```text
quantity: Integer
```

A type constraint states which relationships must hold when that component is used:

```text
quantity + 1       // valid if Integer addition is supported
quantity + "one"   // invalid if there is no addition between Integer and String
```

Declarations provide inputs to the checker; constraints specify how that information must remain compatible across program operations.

### 1.2. Type constraints belong to semantic analysis

The parser verifies that token structures conform to the grammar. The type checker uses the AST alongside symbol and scope information to determine the type of each expression, then checks constraints. Consequently, type errors are generally classified as static semantic errors.

Example:

```text
when order.total > "high"
```

The expression may be syntactically valid. However, if `order.total` has type `Money` and the right-hand literal has type `String`, the type checker must reject the comparison unless the DSL defines a valid conversion.

## 2. Where type constraints commonly arise

Constraints appear in almost every construct that uses values:

- **Assignments:** the type of the right-hand value must be compatible with the type of the left-hand variable or attribute.
- **Operators:** operand types must be supported by the operator.
- **Function calls:** argument types and count must match the function signature.
- **Return values:** the result of a function body must be compatible with the declared or inferred return type.
- **Conditionals:** a condition expression must have type `Boolean` or a condition type permitted by the DSL.
- **Collections:** elements must match the element type; keys and values must match the map's key and value types.
- **Attributes:** values read or written must comply with the attribute's type and access rights.
- **Conditional branches:** value-producing branches must have result types that can be unified or joined.
- **Domain declarations:** relationships, states, and data units must match the domain model.

Example of a rule:

```text
rule bulkDiscount {
    when order.quantity >= 10
    then order.discount = order.total * 0.1
}
```

The checker must confirm that `quantity` can be compared to an integer; `total` has a monetary type; `0.1` is a rate or decimal number; multiplying money by a rate yields money; and `discount` accepts that result type.

## 3. Type compatibility

Two types are compatible when a value of one type can be used in a position expecting the other according to the DSL's rules. Compatibility may be based on type equality, subtyping, implicit conversion, or a domain-specific rule.

### 3.1. Exact compatibility

Under a strict policy, the source type must equal the target type:

```text
let quantity: Integer = 12       // valid
let quantity: Integer = "12"     // invalid
```

This approach is predictable because the compiler never has to guess conversion intent. It suits business DSLs that must prevent malformed data from being silently accepted.

### 3.2. Subtype compatibility

If `Dog` is a subtype of `Animal`, a `Dog` value can be used where `Animal` is expected:

```text
let pet: Animal = dog
```

This is substitution by subtyping. The reverse direction is generally unsafe: an `Animal` value is not necessarily a `Dog`.

### 3.3. Conversion-based compatibility

Some DSLs permit implicit conversions, such as `Integer` to `Decimal`. In such cases, the type checker looks up a published conversion and determines the resulting type.

```text
let average: Decimal = itemCount / 2.0
```

Not every programmable conversion should be treated as a valid implicit conversion. Converting `String` to `Date`, `Money` to `Integer`, or `CustomerId` to `OrderId` requires explicit rules or must be written explicitly.

### 3.4. Structural compatibility

Some DSLs use structural typing: two types are compatible if they share the required structure or set of attributes, even without sharing the same type name.

For instance, a function requiring a value with `name: String` and `email: EmailAddress` can accept any record satisfying that contract. This is flexible, but requires clear rules on optional attributes, mutability, subtyping, and deep field checking.

## 4. Constraints in assignments

An assignment establishes a relationship between the target type and the assigned value's type. For the declaration:

```text
let total: Money = order.total
```

the compiler must check whether the type of `order.total` can be assigned to `Money`.

### 4.1. Direction of compatibility

Typically, if the right-hand expression has type `S` and the left-hand position expects type `T`, we check:

```text
S <: T
```

The notation `S <: T` indicates that `S` is a subtype of, or substitutable for, `T` under the language's type relation. For invariant or domain types, rules may require stricter compatibility.

### 4.2. Assigning to attributes

Example:

```text
entity Customer {
    age: Integer
    email: EmailAddress
}

customer.age = 30
customer.email = "not-an-email"
```

The first assignment is valid. The second assignment is invalid if `EmailAddress` is a distinct domain type and the DSL does not allow arbitrary strings to be assigned directly. The user must construct or validate an `EmailAddress` value according to the rules.

### 4.3. Assignments that alter state

Type checking alone does not guarantee an assignment is permitted in business terms. An attribute may have the right type yet be immutable in the current state, read-only, or modifiable only by a specific workflow. Type checking must coordinate with permission checks and domain constraints, without conflating those checks.

## 5. Constraints for operators

Each operator specifies which operand types it supports and what result type it produces. Rules can be modeled as operator signatures.

| Operator | Example operand types | Result type |
|---|---|---|
| `+` | `Integer`, `Integer` | `Integer` |
| `+` | `Decimal`, `Decimal` | `Decimal` |
| `+` | `Money`, `Money` with same currency | `Money` |
| `*` | `Money`, `Percentage` | `Money` |
| `>` | Two `Date` values | `Boolean` |
| `and` | `Boolean`, `Boolean` | `Boolean` |
| `not` | `Boolean` | `Boolean` |

Valid examples:

```text
order.total + shipping.fee
order.createdAt > cutoffDate
order.isPaid and order.total > 0
```

Potentially invalid examples:

```text
order.createdAt + customer.name
order.total and order.isPaid
```

### 5.1. Operator overloading

An operator can have multiple signatures. For example, `+` might add numbers, concatenate strings, or add two `Money` values of the same currency. When encountering an expression, the type checker searches for a signature matching the actual operand types.

If multiple signatures match, clear overload selection rules are needed. If no signature matches or multiple candidates tie, the compiler must report an error rather than picking arbitrarily.

### 5.2. Logical operators and strict Booleans

A DSL may require conditions to be strictly `Boolean`:

```text
when order.isPaid and order.total > 0
```

Do not automatically treat `0`, empty strings, or empty collections as `false` unless the DSL explicitly defines truthiness. Strict Booleans keep business conditions clear and reduce confusion between data and decisions.

### 5.3. Evaluation order is not a type constraint

Precedence, associativity, and short-circuiting are syntactic/semantic rules governing evaluation behavior. They interact with type checking but do not replace type constraints. An expression may be well-typed yet still require parenthesization or a well-defined evaluation order.

## 6. Constraints in function calls

Every function has a signature describing its name, parameters, parameter types, return type, and possibly generic parameters.

```text
function calculateTax(amount: Money, rate: Percentage): Money
```

When called:

```text
calculateTax(order.total, 0.1)
```

the compiler must verify the argument count, each argument's type, and permitted conversions. If `0.1` is inferred as `Decimal` while the parameter expects `Percentage`, the DSL needs an explicit conversion rule or must require an explicit percentage literal.

### 6.1. Parameter count and order

For a two-parameter function, the call must supply both values in the right order, or by parameter name if the DSL supports named arguments.

```text
calculateTax(rate = 0.1, amount = order.total)
```

Named arguments help avoid ordering mistakes, but they do not bypass type checking. Parameter names must be resolved and each value must be compatible with its corresponding parameter type.

### 6.2. Return types

If a function declares a `Money` return type, every return branch must yield a value compatible with `Money`:

```text
function discountFor(order: Order): Money {
    if order.isPremium {
        return order.total * 0.2
    }
    return order.total * 0.1
}
```

If one branch returns `String`, the type checker must report an error. If the function omits an explicit return type, the DSL may infer it from `return` statements, provided the inferred types share a valid common type.

### 6.3. Side-effecting functions and the Unit type

An action like `sendEmail(...)` may not produce a useful value. A DSL can use `Unit` or `Void` for that result. If an expression expects a `Boolean` value and receives `Unit`, the type constraint is violated.

## 7. Subtyping and type relationships

Subtyping defines substitutability between types. If `S` is a subtype of `T`, a value of type `S` can be used where `T` is expected whenever the type system's conditions are met.

### 7.1. Nominal typing

With nominal typing, type relationships rely on explicit inheritance declarations or named relationships:

```text
entity Employee extends Person {
    employeeId: EmployeeId
}
```

`Employee` is a subtype of `Person` because the declaration explicitly states that relationship. Another type with the same attributes that does not declare the relationship is not considered a subtype.

### 7.2. Structural typing

With structural typing, compatibility is based on structure. Any value providing the attributes and behavioral signatures required by a type can be accepted.

```text
type Named = {
    name: String
}
```

A record with `name: String` can be compatible with `Named` without declaring `extends`. This is useful for data and schema DSLs, though clear rules are needed for mutable attributes and deep compatibility.

### 7.3. Liskov substitution principle

When using subtyping, a subtype value must be able to substitute for a supertype value without breaking the contract expected at the usage site. If a subtype tightens input preconditions too strictly or weakens output guarantees, substitution can become unsafe.

The type checker can enforce some signature rules, while the business correctness of a subtype also depends on semantics and domain model design.

## 8. Variance in generic types

Generic types take type parameters, such as `List<Order>` or `Handler<Customer>`. When evaluating subtype relationships among generic types, variance must be defined.

### 8.1. Invariance

With invariant generics, `List<Dog>` is not considered a subtype of `List<Animal>`, even if `Dog` is a subtype of `Animal`. This prevents adding a `Cat` into a list intended to hold only `Dog` instances.

### 8.2. Covariance

Covariance allows subtyping to follow the same direction as the type parameter. If `Dog <: Animal`, a read-only `Producer<Dog>` can be used where `Producer<Animal>` is expected, provided the API does not allow writing `Animal` values into the producer.

### 8.3. Contravariance

Contravariance reverses the type relationship direction. A handler capable of processing any `Animal` can also process a `Dog`, so `Handler<Animal>` can be used where `Handler<Dog>` is expected if the function's semantics permit it.

| Variance | Relationship when `Dog <: Animal` | General example |
|---|---|---|
| Invariant | No relation inferred between `Box<Dog>` and `Box<Animal>` | Readable and writable collection |
| Covariant (`out`) | `Producer<Dog> <: Producer<Animal>` | Source that only returns values |
| Contravariant (`in`) | `Consumer<Animal> <: Consumer<Dog>` | Receiver that only consumes values |

Not every DSL needs generic variance. However, if generics are supported, the specification must clarify whether type parameters are invariant, covariant, or contravariant so the type checker decides compatibility consistently.

## 9. Type inference and unknown constraints

A DSL may let users omit certain type annotations. The compiler must then infer types from how values are created and used.

Example:

```text
let quantity = 10
let label = "priority"
```

The compiler can infer `quantity: Integer` and `label: String` based on the literals.

### 9.1. Type variables

During inference, the compiler can create unknown type variables, often denoted `α`, `β`, or `T`.

```text
let value = expression
```

Initially, the type of `value` may be `α`. Once `expression` is known to have type `Money`, the compiler adds the constraint `α = Money` and solves the type variable.

### 9.2. Unification

Unification is the process of making two type expressions compatible by solving for unknown type variables.

Example:

```text
α = Integer
List<α> = List<Integer>
```

`α` can be unified with `Integer`. However, if the same type variable must simultaneously equal both `Integer` and `String`, the system detects a contradiction.

### 9.3. Subtype constraints

Not all type systems rely solely on equality. With subtyping, the compiler may generate conditions like `α <: Animal` instead of `α = Animal`. The constraint solver must handle type relations matching the language model.

### 9.4. Constraints from multiple usage sites

Example:

```text
let value = readValue()
print(value)
let total: Money = value
```

Different usage sites can impose multiple conditions on the type of `value`. Type inference combines them to find a valid type or reports an error when they cannot all be satisfied together.

## 10. Types of conditional branches and combined expressions

When an expression has multiple branches producing values, the branches must share a suitable common type.

```text
let result = if order.isPaid {
    order.total
} else {
    Money(0, order.currency)
}
```

Both branches can return `Money`, so the type of `result` is `Money`.

If one branch returns `Money` and the other returns `String`, the compiler must find a defined common type or report an error. Some languages use the least upper bound (LUB), the closest common supertype in the subtype hierarchy; a DSL may use another rule as long as it is consistent.

### 10.1. Result type of collection literals

For a list:

```text
values = [1, 2, 3]
```

the compiler can infer `List<Integer>`. If the list is `[1, 2.5]`, the outcome depends on numeric promotion rules: it may be `List<Decimal>` if `Integer` promotes to `Decimal`, or an error if the DSL requires exact homogeneity.

### 10.2. Types with null and optionals

If one branch returns `Money` and another returns `null`, the resulting type may be `Money?` or `Optional<Money>`. The constraint must capture potential absence so usage sites handle `null` before treating the value as a guaranteed `Money`.

## 11. Nullability and type constraints

Nullability describes whether a type can hold a `null` or missing value. A DSL can distinguish non-null types from nullable types:

```text
customer.email: EmailAddress
customer.backupEmail: EmailAddress?
```

`email` must have a value; `backupEmail` may be absent. When passing `EmailAddress?` to a function requiring `EmailAddress`, the type checker must require a check or handling for `null`.

### 11.1. Type narrowing

After a check:

```text
if customer.backupEmail != null {
    sendEmail(customer.backupEmail)
}
```

the compiler can narrow the type of `backupEmail` inside the true branch from `EmailAddress?` to `EmailAddress`. This mechanism is known as type narrowing or flow-sensitive typing.

### 11.2. Flow-sensitive checks

Narrowing is safe only if the value cannot change in a way that invalidates the guarantee between the check and the usage. For mutable variables, properties with dynamic getters, or data shared across threads, the compiler may need to re-check or disallow persistent narrowing.

### 11.3. Null differs from business values

`null`, an empty string, the number `0`, and a status like `UNKNOWN` do not necessarily carry the same meaning. Type constraints should preserve meaningful domain distinctions to avoid accepting bad data.

## 12. Refinement types and domain constraints

Basic types are sometimes insufficient to describe validity conditions. For example, `Integer` can hold any integer, yet a product quantity must be non-negative; `Percentage` might need to lie between 0 and 100.

A refinement type combines a base type with a logical predicate:

```text
type PositiveInteger = Integer where value > 0
type DiscountRate = Decimal where value >= 0 and value <= 1
```

When assigning or passing a value where `PositiveInteger` is expected, the compiler or runtime must prove or check the condition `value > 0`.

### 12.1. Static vs. dynamic checking for refinements

If the value is a known literal, the compiler can check it immediately:

```text
let count: PositiveInteger = 5    // valid
let invalid: PositiveInteger = 0  // static error
```

If the value comes from runtime data, the condition must be validated when the data is read or before use. A constructor or validator can be provided that returns a refined value only when the predicate holds.

### 12.2. Domain types

Domain types express business meaning more clearly than raw storage types:

- `CustomerId` and `OrderId` may both be stored as strings, yet cannot be swapped arbitrarily.
- `Money` encompasses both an amount and a currency.
- `Percentage` represents a ratio with a specific value range.
- `EmailAddress` is a string that has passed format validation.
- `Duration` and `Instant` represent two distinct time concepts.

Type constraints prevent accidentally mixing values that share the same representation but have different meanings.

## 13. Units of measurement and typed operations

In engineering, scientific, or financial DSLs, units of measurement are a vital part of the type system.

Example:

```text
distance: Meter
duration: Second
speed = distance / duration
```

The result has unit `Meter / Second`. Adding `Meter` to `Second` is invalid, even though both may be represented as floating-point numbers.

### 13.1. Currencies

`Money(100, VND)` and `Money(100, USD)` should not be added directly without conversion rules. Monetary addition may require matching currencies:

```text
Money<VND> + Money<VND> -> Money<VND>
```

Currency conversion requires an exchange rate, rate source, and effective timestamp; that is additional business semantics rather than a simple type cast.

### 13.2. Scale and precision

For `Decimal`, the compiler/runtime must define precision, scale, rounding mode, and overflow behavior. Two values of type `Decimal` might still be incompatible in a calculation if their units or precision differ.

## 14. Generic constraints and type parameter bounds

Generics allow writing structures usable across many types. However, a generic body can use only the operations guaranteed by its type parameter bounds.

Example:

```text
function max<T: Comparable>(left: T, right: T): T {
    if left > right { left } else { right }
}
```

The constraint `T: Comparable` states that type `T` must support comparison. Without that bound, the compiler cannot assume `left > right` is valid for arbitrary types.

### 14.1. Interface or trait constraints

A DSL can require a type parameter to implement an interface or trait:

```text
function serialize<T: Serializable>(value: T): String
```

When calling the function with type `Order`, the compiler checks whether `Order` satisfies `Serializable`. If not, the call is rejected.

### 14.2. Multiple constraints

A type parameter may require multiple capabilities:

```text
function summarize<T: Comparable & Serializable>(items: List<T>): String
```

The syntax here is illustrative. The DSL must specify syntax and constraint combination rules, and emit specific errors when a capability is missing.

### 14.3. Type constraints vs. value constraints

Generic constraints typically restrict types, such as requiring `T` to be `Comparable`. Refinement or predicate constraints restrict concrete values. These two forms serve different purposes and may require two separate checking mechanisms.

## 15. Overload resolution and type constraints

When multiple functions share the same name, the compiler must select the overload matching the argument types.

```text
function format(value: Money): String
function format(value: Date): String
function format(value: Customer): String
```

The call `format(order.total)` selects the overload taking `Money` if `order.total` has that type.

### 15.1. Candidate ranking

An overload resolution policy might rank candidates as follows:

1. Exact type match.
2. Subtype match.
3. Match via allowed implicit conversion.
4. Higher-cost conversions if defined by the DSL.

The best candidate must be uniquely determined. If two candidates tie in suitability, the compiler should report an ambiguous call error.

### 15.2. Avoid selecting overloads via arbitrary casts

If both `format(String)` and `format(Date)` could accept an input after different implicit conversions, selection must follow published rules. Never let the outcome depend on function declaration order.

### 15.3. Diagnostics for failed overload resolution

Good error messages should list the signatures tried and explain why each candidate was rejected, e.g., the second argument required `Percentage` but received `String`. This helps users fix the exact type rather than merely seeing "no matching function".

## 16. Type constraint solvers

In DSLs with type inference or generics, the compiler often generates a set of constraints and then solves them.

A general process:

1. Traverse the AST and determine types of literals, identifiers, and basic nodes.
2. Introduce type variables for expressions with unknown types.
3. Add constraints from assignments, operators, function calls, and usage contexts.
4. Solve constraints using equality, subtype, or conversion rules.
5. Assign the inferred types back to nodes.
6. Report errors if constraints conflict or are under-constrained.

### 16.1. Constraint generation example

```text
let amount = order.total
let tax = amount * rate
calculateTax(tax)
```

Suppose `order.total: Money`, `rate: Percentage`, and `calculateTax` expects `Money`. The checker may generate:

```text
type(amount) = Money
type(tax) = type(amount) * type(rate)
type(calculateTax.argument1) = Money
type(tax) must be compatible with Money
```

If the multiplication signature defines `Money * Percentage -> Money`, all constraints are satisfied. If `rate` is `String`, the solver finds no valid operator and reports an error at the multiplication expression.

### 16.2. Conflicting constraints

Example:

```text
let value = 10
value = "ten"
```

If the DSL mandates that a variable has a single stable type, the first assignment yields `type(value) = Integer`; the second yields `type(value) = String`. These two constraints conflict, making the program invalid.

If the DSL allows dynamic variables, the interpretation differs: a binding's type may change at runtime depending on its value. In that case, the single-type inference rule above does not apply; the language must clearly specify its variable model.

### 16.3. Under-constrained types

Sometimes the compiler cannot determine a unique type:

```text
let empty = []
```

The list's element type is unknown. The DSL can require a type annotation `List<Order>`, infer it from the surrounding usage context, or assign a bottom/universal type such as `List<Never>` if the type system defines one.

Avoid guessing an arbitrary type silently, as that can alter how subsequent usages are checked.

## 17. Type constraints and external data

Type declarations inside a DSL do not guarantee that actual data from JSON, databases, APIs, or plugins conforms to those declarations. Validation is required at data ingestion boundaries.

Example schema:

```text
CustomerInput {
    name: String
    age: Integer where age >= 0
    email: EmailAddress?
}
```

When receiving data:

```json
{
  "name": "Lan",
  "age": "twenty",
  "email": null
}
```

the validator must detect that `age` is a string instead of an integer. `email` may be valid if the type permits `null`. Error messages should state the field path, expected type, actual type, and violated domain condition.

### 17.1. Shallow vs. deep validation

Shallow validation checks only the outer shape, such as whether a value is an object or a list. Deep validation verifies every nested property and element. The DSL must specify the validation depth and timing, especially for large collections or lazy data.

### 17.2. Validate once or check on use?

If data is immutable after validation, validation results can be trusted throughout the object's lifetime. If data is mutable or comes from a changing source, it must be re-checked at usage points or wrapped to enforce the type contract.

## 18. Type constraints and runtime checks

Not all constraints can be resolved statically. When types or values are only known at execution time, the runtime must enforce the corresponding checks.

For instance, a DSL might allow passing a `Dynamic` parameter into a function expecting `Money`. The runtime checks the actual value before invoking the function. If incompatible, it raises a `TypeError` or returns an error result type.

### 18.1. Combining static and dynamic checks

A practical strategy:

- Statically validate declarations, expressions, and signatures that have sufficient information.
- Record constraints that cannot be resolved before execution.
- Insert runtime checks at dynamic data or plugin boundaries.
- Report errors with the original expression's source span when a runtime check fails.

### 18.2. Do not confuse type errors with business errors

A `Money` value may have the right type yet exceed a budget. That is a business-constraint error, not a type error. Conversely, passing a `String` where `Money` is expected is a type error.

Separating these two categories improves error messages, handling policies, and monitoring tools.

## 19. Diagnosing type constraint errors

A type diagnostic should identify which expression failed the constraint and which types were involved.

Example:

```text
Type mismatch at rules/shipping.dsl:18:24
Expected: Money
Found: String
Expression: order.total + "free"
Reason: operator "+" has no applicable signature for Money and String.
```

A good diagnostic can include:

- The location of the offending expression or argument.
- The expected type and the actual type.
- The unsatisfied constraint or signature.
- The declaration location of related types or functions.
- Conversion or rewrite suggestions when determinable.

### 19.1. Reporting at the right location

If the wrong type originates from an argument, point to that argument. If the problem lies in a function signature or generic declaration, add a related location pointing to that declaration.

### 19.2. Avoiding cascading errors

An ill-typed expression can prevent parent expressions from having determinable types. The type checker should use an error type or unknown type to continue analysis cleanly, avoiding a flood of secondary errors that do not help the user.

### 19.3. Grounded fix suggestions

The compiler may suggest `toMoney(...)` or `parseInteger(...)` if the DSL provides an appropriate conversion function. It should never automatically insert conversions that silently alter semantics or data without the author's awareness.

## 20. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Comparing types solely by representation | Easy to mix up `CustomerId`, `OrderId`, `Money`, and plain numbers | Use distinct domain types and explicit compatibility relations |
| Overly broad implicit coercions | Bad data gets silently accepted | Restrict conversions and require explicit casts |
| Undefined overload resolution | A call might pick different targets unpredictably | Specify ranking rules and report ambiguity |
| Ignoring nullability | Null errors surface at runtime | Model optional types and flow narrowing |
| Unspecified generic variance | Generics might allow unsafe writes | Define invariant/covariant/contravariant rules |
| Mixing type errors with business errors | Diagnostics point to the wrong root cause | Separate type constraints from domain constraints |
| Under-specified type inference | Identical expressions may be interpreted inconsistently | Specify inference, unification, and ambiguity handling |
| Checking data only at declaration time | External data can violate types | Validate at runtime boundaries |
| Dropping source locations | Hard to pinpoint where constraints failed | Attach spans and related locations to type diagnostics |

## 21. Type constraint checking workflow in a DSL

A type checker can be organized into the following steps:

1. **Collect declarations:** read entity types, attributes, functions, rules, and generic parameters.
2. **Resolve names:** determine which symbol each identifier refers to.
3. **Assign basic types:** determine types of literals, identifiers, and property accesses.
4. **Generate constraints:** add conditions from assignments, operators, calls, branches, and collections.
5. **Solve constraints:** apply equality, subtyping, variance, and conversion rules.
6. **Check refinements:** validate value ranges statically where provable; otherwise require runtime validation.
7. **Attach result types:** record resolved types on the AST or semantic model.
8. **Emit diagnostics:** report conflicting or unresolved constraints.
9. **Prepare runtime checks:** mark points requiring dynamic validation.

Not every compiler requires a general-purpose constraint solver. A DSL with a simple type system can check nodes directly. When generics, subtyping, and complex inference exist, an explicit constraint model helps structure the algorithm cleanly.

## 22. Testing type constraints

The test suite should verify valid cases, invalid cases, and boundary cases.

Useful test categories:

- Same-type assignments and subtype assignments.
- Incompatible type assignments.
- Operators across all supported and unsupported type combinations.
- Function calls with valid/invalid argument counts and types.
- Return types across multiple branches.
- Generic constraints and variance.
- Type inference with single and multiple constraints.
- Conflicting or under-constrained rules.
- Nullability and type narrowing.
- Refinement types with boundary values.
- Currencies, units of measurement, and precision.
- External data violating schemas.
- Runtime checks and diagnostics with source locations.

For complex type transformations or overloading, tests should verify that the same program always selects the same signature and yields the same result type according to the specification.

## 23. Principles for designing DSL type constraints

When designing a type system, apply the following principles:

1. **Clearly define types and type relationships.** Specify base types, domain types, subtyping, optionals, and generics.
2. **Publish operator and function signatures.** Define input types, result types, and supported overloads.
3. **Regulate conversions.** Distinguish implicit from explicit conversions and limit coercions.
4. **Model the business domain.** Use `Money`, `Percentage`, `CustomerId`, or refinement types when representations match but meanings differ.
5. **Specify nullability.** Do not conflate `null`, missing, empty, and unknown when the domain distinguishes them.
6. **Specify generic variance.** Indicate whether type parameters are invariant, covariant, or contravariant.
7. **Define type inference.** State how constraints are generated, solved, and reported when ambiguous.
8. **Validate at data boundaries.** Verify external sources and plugins before use.
9. **Keep diagnostics structured.** Include expected type, actual type, location, and cause.
10. **Separate type errors from domain errors.** A valid type does not guarantee a value satisfies all business rules.

## 24. Conclusion

Type constraints are the conditions determining which values and expressions can be safely combined under a DSL's type system. They appear in assignments, operators, function calls, return values, collections, conditional branches, generics, and domain data.

A type checker can employ exact compatibility, subtyping, structural typing, conversions, inference, and unification to solve these constraints. Mechanisms such as nullability, refinement types, units of measurement, and generic constraints help model the data served by the DSL more accurately.

A reliable DSL defines its constraints clearly, checks them before effects occur, validates data at runtime boundaries, and delivers actionable diagnostics. As a result, type errors are caught at the right time, operations carry clearer meaning, and the domain model is consistently protected.

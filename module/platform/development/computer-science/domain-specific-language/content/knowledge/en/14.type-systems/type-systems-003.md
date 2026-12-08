# Type Compatibility and Type Conversion

In a **Domain-Specific Language (DSL)**, the type system specifies what kinds of values a program can use, which operations are allowed, and how data is passed between components. Two important concepts of a type system are **type compatibility** and **type conversion**.

Type compatibility determines whether a value or expression of one type can be used at a location expecting another type. Type conversion is the process of transforming a value from a source type into a target type according to a defined rule. The two concepts are related but not identical: one type can be compatible with another via a subtype relationship without transforming the value; in other cases, the system must perform a specific conversion.

Clearly designing these rules helps a DSL detect errors before execution, limit data loss, ensure consistent behavior between the interpreter and compiler, and help authors understand which values can be passed into variables, parameters, properties, or operations.

## 1. Data Types and Usage Contexts

A data type describes the set of values an expression can produce along with the valid operations on those values. For example:

- Integer represents whole numbers.
- Decimal or Real represents numbers with a fractional part.
- Boolean represents true or false.
- String represents text.
- Date and Duration represent calendar dates and time intervals.
- List<T> represents a list of values with element type T.
- A domain type such as Customer or Order represents a business object.

An expression is type-checked within a context. For instance, a variable has a type declaration, a function parameter has an input type, a function has a return type, and an operator has operand type requirements.

DSL example:

~~~text
let quantity: Integer = 3
let unitPrice: Decimal = 12500.50
let total: Decimal = unitPrice * quantity
~~~

In the example, the assignment to quantity requires an Integer value; multiplication needs a rule determining how Integer and Decimal combine; the result assigned to total has type Decimal. If the DSL does not define multiplication between these two types, the program must be rejected or the author must perform an explicit conversion.

A typing judgment is often written as:

\[
\Gamma \vdash e : T
\]

This notation means: in typing environment \(\Gamma\), expression \(e\) has type \(T\). The typing environment stores type information about variables, functions, resources, and identifiers currently in scope.

## 2. What Is Type Compatibility?

Two types are considered compatible in a context if a value of the source type can be safely used where the target type is required according to the language's rules. The word "safely" must be understood according to the DSL's contract: without corrupting data types, causing unspecified loss of information, or violating invariants required by the target type.

For example, if Integer is a subtype of Number, an Integer value can be used where a Number is needed. This is a compatibility relationship based on subtyping. The value does not necessarily need to be changed into a different object.

Conversely, a string like "42" is not automatically an integer. If the DSL allows converting from String to Integer, it must specify that conversion, such as parsing the string according to a numeric format. The fact that a string can contain digits does not mean String and Integer are directly compatible.

### 2.1. Context-Dependent Compatibility

A type may be accepted in an assignment but not accepted in another operation. For example, an Integer can be assigned to a Number variable, yet that does not mean every operation between Number and String is valid.

Contexts that typically require separate compatibility rules:

- Assigning a value to a variable or property.
- Passing an argument to a function parameter.
- Returning a result from a function.
- Combining operands of an operator.
- Adding an element to a collection.
- Assigning an object to a variable of an interface or supertype.
- Comparing two values.

Therefore, DSL documentation should describe acceptable source and target types for each context, rather than merely stating in general that two types are "compatible."

## 3. Type Equivalence, Subtyping, and Assignability

Three concepts often arise when examining compatibility: type equivalence, subtyping, and assignability.

### 3.1. Type Equivalence

Two types are equal when the system treats them as the same type under the language's identity or structural rules. There are two common ways to define this:

- **Nominal equivalence**: two types are considered the same type based on their names and declaration locations according to the language's rules.
- **Structural equivalence**: two types are considered the same type if their structure and component types correspond according to the rules.

Example of structural types:

~~~text
type Point2D = {
    x: Decimal
    y: Decimal
}

type Coordinate = {
    x: Decimal
    y: Decimal
}
~~~

If the DSL uses structural typing, Point2D and Coordinate can be compatible because both have two fields x and y of type Decimal. If the DSL uses nominal typing, they can still be two separate types because they are declared under two different names.

Nominal typing helps distinguish business concepts with identical structure but different meanings—for instance, CustomerId and OrderId may both be stored as String, yet they should not be mistakenly passed for one another. Structural typing is flexible when working with records, object literals, or shape-based interfaces.

### 3.2. Subtype Relationship

The notation:

\[
S <: T
\]

is read as S is a subtype of T. A value of type S can be used where T is required if the subtype relationship ensures the behaviors that T requires.

Example:

~~~text
type Animal
type Dog extends Animal

let pet: Animal = Dog()
~~~

Dog is a subtype of Animal, so a Dog can be used as an Animal. This is substitution by type relationship, usually without changing the underlying object.

A good subtype relationship should follow the substitution principle: wherever a program expects a value of the supertype, providing a value of the subtype must not break valid expectations of the supertype. If the subtype weakens input conditions or violates the output contract, the subtype relationship may be unsafe.

### 3.3. Assignability

Assignability is the rule determining whether an expression can be assigned to a variable or property of a target type. This rule may include:

- The source and target types are equal.
- The source type is a subtype of the target type.
- An allowed implicit conversion exists.
- The source type is a literal type that can be safely inferred or narrowed from context.

For example, a DSL might allow:

~~~text
let count: Number = 12
~~~

because Integer is a subtype of Number or is implicitly converted under numeric widening rules. Yet the DSL might reject:

~~~text
let count: Integer = 12.75
~~~

because converting Decimal to Integer can lose the fractional part. The author must specify how to round or use a checked conversion.

## 4. What Is Type Conversion?

Type conversion is the transformation of a value of source type S into a value of target type T. A conversion can be represented as a function:

\[
convert_{S \rightarrow T}: S \rightarrow T
\]

If every source value can be converted into a target value according to a deterministic rule, the conversion can be total. If some values cannot be converted, the conversion is partial and must represent the possibility of failure.

Examples:

- Integer to Decimal: can usually be total if Decimal accurately represents the supported Integer range.
- Decimal to Integer: can lose the fractional part or overflow; requires rounding rules and overflow handling.
- String to Integer: succeeds only when the string has a valid integer format.
- Integer to Boolean: should not automatically assume 0 is false and non-zero is true unless the DSL specifies so.

Type conversion can happen automatically or be explicitly requested by the author.

## 5. Implicit and Explicit Conversion

### 5.1. Implicit Conversion

Implicit conversion, also called coercion, is performed automatically by the system when an expression is used in a context requiring another type and the DSL's rules permit it.

Example:

~~~text
let small: Integer = 12
let amount: Decimal = small
~~~

If the DSL defines that Integer can widen to Decimal, the second assignment needs no separate conversion syntax.

Advantages:

- Reduces repetitive syntax.
- Keeps expressions short and natural.
- Useful for safe, common conversions such as widening an integer to a wider numeric type.

Risks:

- Readers may not notice the system is changing types.
- Multiple conversion paths can make overload resolution ambiguous.
- Conversions can lose precision or alter values if rules are not restricted.
- Two implementations may behave differently if coercion rules are not precisely specified.

A DSL should restrict implicit conversion to cases with predictable behavior that are considered safe under the type's contract.

### 5.2. Explicit Conversion

Explicit conversion requires the author to indicate the conversion intent in source:

~~~text
let raw: Decimal = 19.8
let rounded: Integer = toInteger(raw)
~~~

Or:

~~~text
let rounded: Integer = raw as Integer
~~~

The exact syntax depends on the DSL. Some languages use a cast, while others use named conversion functions such as toInteger, parseDecimal, or formatDate.

Explicit conversion is useful when the conversion can lose information, can fail, or carries business meaning that should be visible in source. Function names like floor, ceil, round, or truncate also express intent more clearly than a generic cast when converting Decimal to Integer.

### 5.3. Comparison

| Criterion | Implicit conversion | Explicit conversion |
|---|---|---|
| Who requests the conversion? | The system according to rules | The DSL author |
| Syntax | Usually no dedicated marker | Has a cast or conversion function |
| Conciseness | High | Lower |
| Visibility | Can be hard to spot | Shows intent clearly |
| Suitable cases | Safe, unambiguous conversions | Risky conversions or those needing a policy choice |

## 6. Widening and Narrowing Conversions

Among numeric types, two common groups of conversions are widening and narrowing.

### 6.1. Widening Conversion

Widening converts a value to a type with a broader representation range or capability to hold the source value according to the system's rules.

Illustrative examples:

~~~text
Integer -> Long
Integer -> Decimal
Float -> Double
~~~

Widening is often allowed implicitly because it can preserve values within a defined range. However, a "wider type" does not always mean every value is represented exactly. For example, a floating-point type may not accurately represent every very large integer. Therefore, a DSL should define rules based on the actual value domain of types, not merely type names.

### 6.2. Narrowing Conversion

Narrowing converts to a type with a smaller representation range or fewer capabilities. The conversion may lose fractional parts, overflow the range, or fail to represent the source value.

Examples:

~~~text
Decimal -> Integer
Long -> Short
Double -> Float
~~~

If the DSL allows narrowing, it must specify:

- Whether to round, truncate the fractional part, or reject non-integers.
- When a value exceeds limits, whether to report an error, saturate at the maximum value, or wrap around.
- Whether checking occurs at compile time when the value is known or only at runtime.
- At which source position a conversion error is reported.

Overflow behavior should not depend on an underlying platform or arithmetic library unfamiliar to DSL users.

## 7. Numeric Conversion and Promotion in Expressions

When an operator takes two operands of different types, the system must determine the result type and how each operand is handled. This rule is commonly called numeric promotion.

Example:

~~~text
let quantity: Integer = 3
let unitPrice: Decimal = 12.50
let total = quantity * unitPrice
~~~

The DSL may specify that Integer is widened to Decimal before multiplication:

\[
3 \times 12.50 \Rightarrow 3.0 \times 12.50 = 37.50
\]

The result has type Decimal. This rule must be consistent across addition, subtraction, division, and comparison.

A simple promotion table might be:

| Left Type | Right Type | Result Type | Rule |
|---|---|---|---|
| Integer | Integer | Integer | Integer arithmetic |
| Integer | Decimal | Decimal | Widen Integer to Decimal |
| Decimal | Integer | Decimal | Widen Integer to Decimal |
| Decimal | Decimal | Decimal | Decimal arithmetic |
| String | Integer | Invalid | No arithmetic addition between these two types |

The table is only an example. A real DSL must separately specify division, modulo, overflow, precision, and literal types.

### 7.1. Integer Division and Decimal Division

The following two expressions can yield different results:

~~~text
let a = 5 / 2
let b = 5.0 / 2
~~~

If Integer division returns Integer via integer division, a may equal 2. If numeric promotion converts operands to Decimal when one side is Decimal, b may equal 2.5.

The language must clearly specify:

- Result type of division.
- Rounding or truncation of the remainder.
- Behavior when dividing by 0.
- Result type when one or both operands are Decimal.

### 7.2. Literals and Contextual Typing

Numeric literals can sometimes be inferred from the target type. For example, the literal 1 might be accepted in a context expecting Byte if the value falls within the Byte range. However, an already declared Integer variable is not necessarily narrowed automatically to Byte.

~~~text
let small: Byte = 1
let count: Integer = 300
let another: Byte = count
~~~

The DSL might accept the first line because literal 1 is checked within the Byte range, yet reject the last line because count is a general Integer value and could exceed Byte limits. This rule must be clearly defined to avoid depending on compiler guesswork.

## 8. Conversions Between Strings and Other Data Types

Conversions between String and other data types are usually not like numeric widening. They are typically text parsing or formatting operations.

### 8.1. Parsing String into a Value

Examples:

~~~text
let count: Integer = parseInteger("42")
let startedAt: Date = parseDate("2026-11-15")
let timeout: Duration = parseDuration("30s")
~~~

Parsing operations can fail if the string is malformed, out of range, or invalid under a locale. Therefore, the result should be represented as a fallible value, such as Result<Integer, ParseError> or Option<Integer> depending on policy.

A DSL might use checked syntax:

~~~text
let parsed = tryParseInteger(input)
if parsed.isSuccess {
    use parsed.value
} else {
    report parsed.error
}
~~~

### 8.2. Formatting Values into String

Converting values to strings also requires clear rules. For instance, whether dates format according to ISO 8601 or locale; how many decimal places Decimal formats with; whether Boolean uses "true"/"false" or other labels.

An implicit String conversion should not be used for every type if the result depends on locale, timezone, or display formatting. In particular, a display string is not necessarily in a format that can be parsed back accurately.

### 8.3. Parsing vs. Casting

Casting usually relies on type relationships or known representations between types. Parsing reads text content and constructs a new value according to the target type's grammar.

For example:

- Integer to Number can be widening.
- Number to Integer can be a narrowing cast.
- String "42" to Integer is parsing.
- Integer 42 to String is formatting.

Making this distinction helps name APIs properly and helps users understand what kinds of errors can occur.

## 9. Reference Conversions and Subtyping

For object types, interfaces, or domain types, type conversion can be an upcast or downcast.

### 9.1. Upcast

An upcast converts a reference from a specific type to a supertype or interface it implements:

~~~text
type Animal
type Dog extends Animal

let dog: Dog = Dog()
let animal: Animal = dog
~~~

Upcasts are normally safe because every Dog must satisfy Animal's contract. Usually no new object needs to be created; the variable animal simply views the same object under a more abstract type.

### 9.2. Downcast

A downcast converts a reference from a supertype to a subtype:

~~~text
let animal: Animal = loadAnimal()
let dog: Dog = animal as Dog
~~~

This conversion is valid only if the actual object is a Dog. Otherwise, it can fail at runtime. The DSL should provide a safe checking mechanism:

~~~text
if animal is Dog {
    let dog: Dog = animal as Dog
    dog.fetch()
}
~~~

Or use pattern matching to check and bind the variable in a single operation:

~~~text
match animal {
    Dog dog => dog.fetch()
    Cat cat => cat.purr()
    _ => log("Unknown animal")
}
~~~

If the DSL supports unchecked downcasts, possible runtime errors must be clearly documented. For systems requiring high type safety, checked casts or pattern matching should be preferred.

## 10. Nullable, Optional Types, and Conversion

A value may not exist. The type system needs to represent that possibility rather than assuming every variable always holds a normal value.

For example, the type String? can represent a String or null. The type Option<String> can explicitly represent two cases: Some(value) and None.

~~~text
let nickname: String? = findNickname(userId)
~~~

If a position requires a non-nullable String, String? should not be automatically assigned there without checking:

~~~text
let displayName: String = nickname
~~~

The assignment above can be rejected because nickname might be null. The author must handle it:

~~~text
let displayName: String = nickname ?? "Guest"
~~~

Or:

~~~text
if nickname != null {
    show(nickname)
}
~~~

Compatibility between nullable and non-nullable is usually directional:

- Non-null String can be used where String? is required.
- String? cannot automatically be used where String is required.

This rule prevents null access errors and forces authors to handle missing data. If the DSL uses Option instead of null, it must specify how to unwrap, map, default, and propagate errors.

## 11. Type Compatibility of Collections and Generics

Collections carry type parameters, such as List<Dog> or List<Animal>. An important question is whether List<Dog> can be used as List<Animal>.

If uncontrolled covariance is allowed, a program could add a Cat into a list intended to hold only Dogs through a List<Animal> reference, breaking the invariant of the original list.

Example:

~~~text
let dogs: List<Dog> = [Dog()]
let animals: List<Animal> = dogs
animals.add(Cat())
~~~

If that assignment is accepted and the list is mutable, dogs could contain a Cat even though its type promises every element is a Dog. This is why many type systems keep List<T> invariant.

### 11.1. Invariance

List<S> is compatible with List<T> only when S and T are equivalent according to generic rules. This is a safe choice for mutable collections when the same type is used for both reading and writing.

### 11.2. Covariance

A generic type is covariant if whenever S <: T, then G<S> <: G<T>. Covariance suits structures that only provide values for reading. For example, a read-only source of Dog can also be used as a read-only source of Animal.

### 11.3. Contravariance

A generic type is contravariant if the subtype relationship reverses: whenever S <: T, then G<T> <: G<S>. This typically suits consumers that only accept input values. A function capable of handling any Animal can also be used where handling Dog is needed.

| Variance | Relationship when S <: T | Common Use Case |
|---|---|---|
| Covariant | G<S> <: G<T> | Read-only source, producer |
| Contravariant | G<T> <: G<S> | Input-only consumer |
| Invariant | No relationship inferred | Collection with both reads and writes |

Some languages allow declaring variance directly on type parameters; others infer it from how parameters are used. A DSL with generics must specify this clearly so the compiler and users can predict assignability.

## 12. Function Type Compatibility

A function type can be represented as:

\[
Function<A, B>
\]

meaning a function that accepts A and returns B. When comparing two function types, parameter types and return types do not necessarily share the same compatibility direction.

Under standard variance rules, a function type is:

- **Contravariant** in parameter types: a function accepting a more general type can be used where a function accepting a more specific type is needed.
- **Covariant** in return type: a function returning a more specific type can be used where a more general result type is accepted.

For example, if Dog <: Animal:

- A function accepting Animal can handle Dog.
- A function returning Dog can be used where only an Animal result is required.

This makes callbacks and functional APIs flexible while preserving type contracts. However, if the DSL has multiple parameters, generic constraints, or effects, the rules must be extended accordingly.

## 13. Union Types, Intersection Types, and Compatibility

Some DSLs or host languages support union and intersection types.

A **union type** represents a value belonging to one of multiple types:

~~~text
type Identifier = Integer | String
~~~

An Identifier variable can hold an Integer or a String. When using it, the author typically must check branches or use pattern matching to determine the specific value.

An **intersection type** represents a value satisfying multiple contracts simultaneously:

~~~text
type AuditableService = Service & Auditable
~~~

An AuditableService value must satisfy both Service and Auditable. This type can be useful when combining capabilities or interfaces.

Compatibility with unions and intersections requires clear rules. For example, a Dog value can be assigned to Animal | String because Dog is a subtype of Animal. Yet when reading a value of a union type, the program cannot assume it is Animal without excluding the String branch.

## 14. Structural and Nominal Compatibility in DSLs

A DSL can choose nominal typing, structural typing, or a combination.

Nominal example:

~~~text
type CustomerId = String
type OrderId = String

let customerId: CustomerId = "C-100"
let orderId: OrderId = customerId
~~~

If CustomerId and OrderId are two distinct nominal types, the final assignment can be rejected even though both are backed by String. This prevents mistakenly passing a customer ID where an order ID is required.

Structural example:

~~~text
type HasName = {
    name: String
}

type User = {
    name: String
    email: String
}
~~~

If User has at least the structure that HasName requires, a User can be used where HasName is expected under structural subtyping rules.

A DSL can combine both approaches: domain types use nominal typing to preserve business boundaries, while records or interfaces use structural typing to increase reusability.

## 15. Dynamic Types, Static Types, and Runtime Conversion

In a statically typed DSL, the compiler or validator checks compatibility before the program runs. For example, adding String and Boolean can be rejected during semantic analysis.

In a dynamically typed DSL, some type decisions are made only at runtime. An expression may be accepted during parsing yet raise an error if the actual value does not support the operation.

Some DSLs use static typing while still having dynamic values or an Any type. In that case, the compiler may not know the exact type until runtime and must insert runtime type checks.

| Checking Approach | Timing | Benefits | Trade-offs |
|---|---|---|---|
| Static type checking | Before execution | Early error detection, IDE support | May restrict dynamic expressions |
| Dynamic type checking | At runtime | Flexible with changing data | Errors may surface late |
| Hybrid | Partly before, partly at runtime | Balances safety and flexibility | Must clearly specify what is checked where |

If the DSL allows Any values, converting to a specific type should use runtime checks or a conversion with an error result. An Any value should not be assumed to always match the target type.

## 16. Type Inference and Type Conversion

Type inference allows the system to deduce types from expressions and context without requiring users to declare every type.

~~~text
let count = 3
let message = "ready"
~~~

The compiler can infer count is Integer and message is String. If count is later assigned to a Decimal variable, compatibility or coercion rules still need to be applied.

Type inference does not mean the system should arbitrarily choose any conversion just to make a program valid. The compiler should determine expression types according to inference rules first, then check compatibility in the usage context.

For literals or generics, context may participate in the inference process. For example, a numeric literal might be inferred directly as the target type if the value is within the allowed range. Such rules must be defined so results do not depend on checking order or implementation quirks.

## 17. Overload Resolution and Type Conversion

A DSL may allow multiple functions with the same name taking different parameter types:

~~~text
function format(value: Integer): String
function format(value: Decimal): String
function format(value: Date): String
~~~

When the user calls format(x), the compiler must select the matching overload. If multiple implicit conversions exist, several candidates may become valid simultaneously.

An overload resolution policy typically needs to determine:

1. Does the candidate have the right number of parameters?
2. Are argument types directly compatible with parameter types?
3. If type conversion is required, which conversions are permitted?
4. How are exact match, subtype, and implicit conversion prioritized?
5. If multiple candidates are equally good, does the compiler report ambiguity or apply tie-breaking rules?

For example, if x has type Integer and there are overloads for both Integer and Decimal, an exact match is usually preferred over widening Integer to Decimal. Without priority rules, adding a new overload can make existing calls ambiguous.

## 18. Fallible Conversions and Result Representation

Not every conversion succeeds. Converting String to Integer, Decimal to Byte, or a supertype to a subtype can fail.

A conversion can be modeled as a result with two branches:

\[
convert: S \rightarrow Result<T, ConversionError>
\]

Example:

~~~text
let parsed: Result<Integer, ParseError> = parseInteger("42")
~~~

If parsing succeeds, the result contains Integer 42. If the string is malformed, the result contains an error. The author can handle it:

~~~text
match parseInteger(input) {
    Success(value) => use(value)
    Failure(error) => report(error)
}
~~~

Some languages use exceptions, Option, nullable types, or try-casts instead of Result. Whichever approach is chosen, the DSL must clearly distinguish:

- A valid target value.
- A nonexistent or unconvertible value.
- A format error.
- An out-of-range or overflow error.
- An error caused by an incorrect runtime type.

## 19. Designing Type Conversion Rules for a DSL

When defining a type system, the development team can build a directed compatibility table. For example:

| Source Type | Target Type | Default | Notes |
|---|---|---|---|
| Integer | Decimal | Allowed implicitly | Only when value is preserved in Decimal range |
| Decimal | Integer | Requires explicit | Choose round, floor, ceil, or truncate |
| String | Integer | Requires parsing | Can fail |
| Dog | Animal | Allowed via subtype | Upcast |
| Animal | Dog | Explicit check | Can fail at runtime |
| String? | String | Not directly allowed | Requires null handling |
| List<Dog> | List<Animal> | Depends on variance | Mutable lists are usually invariant |

Design process:

1. List the DSL's data types and each type's value domain.
2. Define type equivalence and subtype relationships.
3. Identify contexts requiring compatibility checks: assignment, function calls, returns, operators, and collections.
4. List supported conversions by source-to-target direction.
5. Classify each conversion as implicit or explicit.
6. Determine whether each conversion preserves values, can lose information, or can fail.
7. Define errors, overflow, rounding, null, and out-of-range values.
8. Define numeric promotion and overload resolution.
9. Write valid, invalid, and edge-case examples.
10. Ensure the interpreter, compiler, and IDE tools apply the same rules.

## 20. Comprehensive Example: Type System for an Ordering DSL

Suppose an order-modeling DSL has the types:

~~~text
type CustomerId = String
type OrderId = String
type Quantity = Integer
type Money = Decimal

type OrderLine = {
    sku: String
    quantity: Quantity
    unitPrice: Money
}

type Order = {
    id: OrderId
    customerId: CustomerId
    lines: List<OrderLine>
    total: Money
}
~~~

A declaration:

~~~text
let quantity: Quantity = 2
let unitPrice: Money = 125000.50
let lineTotal: Money = quantity * unitPrice
~~~

The type system can allow Integer to widen to Decimal when computing lineTotal. However, it does not allow assigning CustomerId to OrderId merely because both have String as their underlying representation.

If data is read from a file:

~~~text
let rawQuantity: String = "2"
let quantity: Quantity = parseInteger(rawQuantity)
~~~

the parse operation must handle errors. If the DSL defines Quantity as a domain type with a positive constraint, even after parsing Integer succeeds, it must check quantity > 0. Type compatibility only verifies that the value has Integer form; it does not automatically guarantee all business invariants of Quantity.

If a function takes Order:

~~~text
function calculateTotal(order: Order): Money
~~~

the argument must have a type compatible with Order. An arbitrary map with fields looking like Order will not necessarily be accepted if the DSL uses nominal typing. If it uses structural typing, it may be accepted when it satisfies the full structure and rules.

This example shows that a type system can combine basic types, domain types, generics, numeric conversion, data parsing, and business validation. Each layer must have clear responsibilities so errors are caught at the right stage.

## 21. Type Error Messages and User Experience

A good type system does not merely reject invalid programs; it also explains the cause and suggests how to fix it.

An overly generic message:

~~~text
Type error
~~~

A more helpful message:

~~~text
service.dsl:12:18
Cannot assign Decimal to Integer.
The value may contain a fractional part.
Use round(), floor(), ceil(), or an explicit checked conversion.
~~~

A diagnostic should indicate:

- Location of the expression or value.
- Actual type and expected type.
- Context causing the type requirement, such as assignment or function argument.
- Reason for incompatibility if determinable.
- Suitable conversion suggestion without silently picking a lossy policy.

If an error stems from a multi-step conversion chain, the tool can explain the invalid conversion path. For ambiguous overloads, it should list the candidates and indicate which conversions make them simultaneously valid.

## 22. Common Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Allowing all implicit conversions | Data loss and unpredictable behavior | Allow only safe, unambiguous coercions |
| Treating String parsing like a normal cast | Ignores format errors and out-of-range data | Use parsing with an error result |
| Not distinguishing widening from narrowing | Can silently truncate or overflow | Require explicitness for risky conversions |
| Using underlying representation instead of domain types | Easy to mix up CustomerId and OrderId | Use nominal types when business meanings differ |
| Not defining numeric promotion | Interpreter and compiler may yield different results | Specify operand and result types |
| Allowing covariance on mutable collections | Wrong-typed elements can enter the collection | Use invariance or read-only interfaces |
| Ignoring nullability | Null errors appear at runtime | Represent optionality and check on unwrap |
| Not defining overload priority | Calls become ambiguous when adding overloads | Specify candidate priority ordering |
| Unchecked downcasts | Can fail at runtime | Use checked casts or pattern matching |
| Checking types without checking domain invariants | Type-valid values can violate business rules | Separate type checking from domain validation |

## 23. Criteria for a Good Compatibility and Conversion System

An easy-to-understand type system should tell authors which values can be used where, which conversions occur automatically, and which conversions must be stated explicitly. Those rules must be consistent across variable assignment, function calls, returns, operators, generics, and domain constructs.

Key questions to answer:

- Are two types considered equal by name or by structure?
- Which subtype relationships are supported and do they preserve substitutability?
- Which contexts permit implicit conversion?
- Does a conversion preserve values or can it lose information?
- How do parsing and casting differ?
- How are overflow, rounding, null, and runtime errors handled?
- Do generics have covariance, contravariance, or invariance?
- By what rules does overload resolution select a candidate?
- Do the interpreter and compiler enforce the exact same rules?

Type compatibility determines whether a value can be used in a context; type conversion determines how to produce a value of the target type when needed. When subtyping, coercion, casting, and conversion errors are clearly specified, a DSL can maintain type safety while still offering flexible and predictable expressiveness.

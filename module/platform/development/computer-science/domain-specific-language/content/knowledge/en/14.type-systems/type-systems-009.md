# Static Type Checking in DSLs

## Learning Objectives

After this lesson, learners can:

- Explain static type checking and its role in a DSL's type system.
- Distinguish syntax checking, name resolution, static type checking, and runtime data validation.
- Describe typing environments, typing judgments, and how types are checked for expressions, statements, functions, and properties.
- Read basic typing rules and understand how a checker infers the type of an expression.
- Distinguish explicit static type checking from type inference.
- Design rules for domain types, collections, functions, optional values, and type conversions.
- Construct error messages with clear location and context.
- Recognize limitations of static type checking and identify what still requires runtime validation.

## 1. What Is Static Type Checking?

Static type checking is the process of analyzing a program before execution to determine whether expressions and operations obey the language's typing rules. An ill-typed expression is rejected before the program runs or before the DSL configuration is accepted.

In a DSL, a type describes the kind of value a component represents. For example:

- Integer represents whole numbers.
- Decimal represents decimal numbers.
- String represents text.
- Boolean represents true or false values.
- Date represents calendar dates.
- Money represents monetary amounts together with currency unit rules.
- Order represents an order in a sales domain.

An operation is valid only with the types specified by the DSL. Adding two numbers may be valid; adding a customer to a date normally makes no sense. A static type checker detects such cases before the expression is executed.

DSL example:

~~~text
let quantity: Integer = 3
let unitPrice: Money = 120000 VND
let total: Money = unitPrice * quantity
~~~

If the DSL defines multiplying Money by Integer to yield Money, the `total` declaration is valid. However, if one writes:

~~~text
let total: Money = unitPrice + "free"
~~~

the type checker can reject it because addition between Money and String is undefined.

Static type checking does not mean a program is guaranteed correct in every respect. It only checks properties that the type system and available information allow proving prior to execution. Conditions depending on live data, system state, access permissions, or external services may still need checking at runtime.

## 2. Distinguishing Checking Phases

A DSL tool typically performs several analysis phases. Each phase answers a different question.

~~~text
DSL Text
    |
    v
Lexer: recognize tokens
    |
    v
Parser: check syntactic structure
    |
    v
AST: abstract syntax tree
    |
    v
Name and scope resolution
    |
    v
Static type checking
    |
    v
Static domain constraint checking
    |
    v
Code generation / plan creation / interpretation
    |
    v
Runtime data validation and execution
~~~

### 2.1. Lexical Checking

The lexer converts character sequences into tokens such as IDENTIFIER, INTEGER, STRING, PLUS, or WHEN. For example, it can recognize the string `total` as an identifier. The lexer does not yet know whether that identifier is declared or what type it has.

### 2.2. Syntax Checking

The parser determines whether tokens combine according to the grammar. For example, an assignment statement may require a variable name, an equals sign, and an expression:

~~~text
assignment ::= IDENTIFIER "=" expression
~~~

The text `total = 10` can be syntactically valid. The text `total =` can be syntactically invalid due to a missing right-hand expression.

### 2.3. Name Resolution

Name resolution determines which declaration a referenced name represents in the current scope.

For example, if an expression references `order.total`, the tool must determine whether `order` exists in the current environment and whether `total` is a declared property of type Order. If the name does not exist, that is a name resolution error; it can be reported before or alongside type checking.

### 2.4. Static Type Checking

Once it is known what names refer to, the checker determines the type of each expression and validates operations, assignments, function calls, property accesses, and conditions.

For example, `order.total` may have type Money. If the DSL requires a `when` condition to be Boolean, the expression `when order.total` is rejected because Money is not Boolean.

### 2.5. Semantic and Runtime Validation

An expression can be well-typed yet violate business rules. For instance, subtracting Money from Money is a valid operation, yet refunding more than the collected amount may be forbidden. Similarly, an Order with the right type that has already transitioned to `SHIPPED` cannot be cancelled.

These rules can be checked statically if data and conditions are known, yet often require runtime validation because they depend on live state.

## 3. Typing Environment and Typing Judgments

To check an expression, the tool must know existing names and their types. This information is usually stored in a **type environment**, commonly denoted Γ (Gamma).

Example:

~~~text
Γ = {
  quantity: Integer,
  unitPrice: Money,
  customer: Customer,
  isActive: Boolean
}
~~~

The typing environment states that quantity has type Integer, unitPrice has type Money, customer has type Customer, and isActive has type Boolean.

A formal way to express the result of type checking is a **typing judgment**:

~~~text
Γ ⊢ expression : Type
~~~

This notation reads: in typing environment Γ, `expression` has type `Type`.

Examples:

~~~text
Γ ⊢ quantity : Integer
Γ ⊢ unitPrice : Money
Γ ⊢ isActive : Boolean
~~~

Typing judgments help specify language rules precisely. They also serve as the basis for implementing a recursive type checker over the AST.

### 3.1. How Is the Typing Environment Constructed?

A typing environment can be built from:

- Variable and parameter declarations in the DSL program.
- Domain models or metamodels.
- Schemas of data accessed by the DSL.
- Built-in functions and operators.
- Type and function libraries provided by the tooling.
- Execution context, such as the current object or environment variables.

For example, a rules DSL can pre-populate an `order` variable of type Order. The checker knows Order's properties such as id, total, status, and customer from a schema or type model.

### 3.2. Scope

Names can be declared in different scopes: global, module, function, block, or lambda expression. When entering a new scope, the typing environment can be extended with new declarations.

Example:

~~~text
let total: Money = 100000 VND

rule "discount" {
    let rate: Percentage = 10%
    when order.total > total
    then order.discount = order.total * rate
}
~~~

Inside the rule block, `rate` is a local name. The tool must determine which variable `total` in the condition expression refers to if there are multiple declarations with the same name across scopes.

### 3.3. Name Shadowing

A DSL can allow local declarations to reuse names from outer scopes. If permitted, shadowing rules must be clear: the innermost declaration can shadow outer declarations.

Some DSLs choose to forbid duplicate names to reduce confusion. Whichever option is chosen, the name resolver must accurately determine which declaration is used before type checking the expression.

## 4. Typing Rules for Basic Expressions

A type checker is typically implemented by traversing the AST bottom-up: checking child nodes, obtaining their result types, and then determining the parent node's type.

### 4.1. Literals

Literals are values written directly in source. Each kind of literal has a default type or a type inferred from syntax.

| Literal | Common Type |
|---|---|
| 42 | Integer |
| 3.14 | Decimal |
| "hello" | String |
| true | Boolean |
| 2026-11-15 | Date, if date syntax is supported |
| 10ms | Duration, if the DSL defines duration suffixes |

Literal types must be defined consistently. For instance, an integer larger than Integer's range may require BigInteger or be rejected.

### 4.2. Identifiers

For an identifier `x`, the checker looks up the typing environment:

~~~text
Γ(x) = T
----------------
Γ ⊢ x : T
~~~

If `x` is absent from the environment, the tool reports an undeclared or unresolved name error. If the name exists, its type is used to check the enclosing expression.

### 4.3. Numeric Addition

A simple rule for integer addition:

~~~text
Γ ⊢ left : Integer
Γ ⊢ right : Integer
-------------------------------
Γ ⊢ left + right : Integer
~~~

This rule states that if both operands have type Integer, the addition expression has type Integer.

The DSL can additionally define:

~~~text
Integer + Decimal -> Decimal
Money + Money -> Money
String + String -> String
~~~

Every operation must have explicit rules. Do not assume any pair of types can be added merely because the host language has a corresponding operator.

### 4.4. Comparisons

Comparisons can take two compatible values and return Boolean:

~~~text
Γ ⊢ left : T
Γ ⊢ right : T
T supports comparison
--------------------------------
Γ ⊢ left > right : Boolean
~~~

The condition `T supports comparison` expresses that not every type has a greater-than or less-than ordering. For example, comparing two dates may be valid; comparing a customer to a monetary amount usually makes no sense.

A DSL may permit comparing different types when clear rules exist, such as DateTime with DateTimeOffset after timezone normalization. That rule must be explicitly defined rather than relying on unclear implicit conversions.

### 4.5. Logical Operators

If `and` and `or` require two Boolean operands:

~~~text
Γ ⊢ left : Boolean
Γ ⊢ right : Boolean
--------------------------------
Γ ⊢ left and right : Boolean
~~~

The `not` operator takes a Boolean and returns Boolean:

~~~text
Γ ⊢ value : Boolean
-------------------------------
Γ ⊢ not value : Boolean
~~~

If the DSL allows truthiness, such as treating 0 as false, that is a separate conversion rule. For business DSLs, requiring explicit Boolean values usually keeps expressions clearer and reduces confusion.

### 4.6. Property Access

Suppose Order has property `total` of type Money:

~~~text
Γ ⊢ order : Order
Order has property total : Money
---------------------------------
Γ ⊢ order.total : Money
~~~

If Order has no `price` property, the expression `order.price` is rejected. If a property can be absent, the result type can be `Optional<T>` or a nullable type depending on the DSL's type system.

### 4.7. Assignment

For assignment:

~~~text
Γ ⊢ target : T
Γ ⊢ value : S
S assignable to T
-------------------------------
Γ ⊢ target = value : Unit
~~~

The `assignable to` condition determines whether type S can be assigned to a target of type T. If the DSL has no Unit type, an assignment statement may produce no value or have another specified result type.

For example, assigning Integer to a Decimal variable can be allowed if safe widening conversion exists. Assigning String to Money should generally be rejected unless an explicit parse or conversion operation is specified.

## 5. Type Checking Statements and Control Structures

Not only standalone expressions require type checking. Control structures also impose type requirements.

### 5.1. Conditions

An `if` statement can require a Boolean condition:

~~~text
if order.total > 1000000 {
    applyDiscount(order)
}
~~~

The expression `order.total > 1000000` must have type Boolean. If the author writes:

~~~text
if order.total {
    applyDiscount(order)
}
~~~

the tool rejects it if Money is not permitted as a condition.

### 5.2. Loops

A `for` loop can require an iterable value:

~~~text
for line in order.lines {
    print(line.product.name)
}
~~~

If `order.lines` has type `List<OrderLine>`, the loop variable `line` inside the loop body has type `OrderLine`. The checker uses this element type to check `line.product.name`.

If `order.lines` has a non-iterable type, the loop is rejected.

### 5.3. Conditional Branches

For multi-branch conditional expressions:

~~~text
if order.status == "NEW" {
    processNew(order)
} else {
    processExisting(order)
}
~~~

The condition must be Boolean. If the DSL allows `if` expressions to produce values, both branches may need to return compatible types. For instance, if `if` produces a Discount value, both `then` and `else` branches must return Discount or a defined common type.

### 5.4. Blocks

A block can contain multiple statements. If the DSL distinguishes statements from expressions, a statement block may have no value type. If a block returns the value of its last expression, the type checker must specify that rule clearly.

## 6. Checking Function Calls and Type Signatures

A function has a signature describing its name, parameter types, and result type. Example:

~~~text
calculateTax(amount: Money, rate: Percentage) -> Money
~~~

When encountering a call:

~~~text
calculateTax(order.total, 8%)
~~~

the checker must verify:

- Does the function name exist in the current environment?
- Is the number of arguments correct?
- Is each argument type compatible with its corresponding parameter?
- What is the result type of the call?

### 6.1. Typing Rule for Function Calls

If function `f` has signature:

~~~text
f: (T1, T2, ..., Tn) -> R
~~~

then the call `f(e1, e2, ..., en)` is valid when:

~~~text
Γ ⊢ e1 : T1
Γ ⊢ e2 : T2
...
Γ ⊢ en : Tn
~~~

The result of the call has type `R`.

### 6.2. Argument Count

If a function requires two parameters yet the author passes only one argument, that is a function call error. If optional parameters or parameters with default values exist, the signature must accurately describe valid argument counts.

### 6.3. Function Overloading

A DSL can allow multiple functions with the same name and different signatures:

~~~text
format(value: Date) -> String
format(value: Money) -> String
format(value: Integer) -> String
~~~

When checking `format(order.createdAt)`, the tool selects the version taking Date. If multiple overloads match, the DSL needs clear selection rules or must report an ambiguity error.

Overloads should not be chosen arbitrarily based on declaration order, because results can change when libraries are extended.

## 7. Static Type Checking and Type Inference

Static type checking does not force authors to declare types for every variable. Tools can infer types from literals, expressions, and function signatures.

### 7.1. Explicit Type Declarations

~~~text
let quantity: Integer = 3
let customerName: String = "An"
~~~

The author states the desired type. The type checker verifies whether the initializer value is compatible.

### 7.2. Type Inference

~~~text
let quantity = 3
let customerName = "An"
~~~

The tool infers quantity has type Integer and customerName has type String based on the literals.

### 7.3. Inference from Expressions

~~~text
let subtotal = unitPrice * quantity
~~~

If unitPrice has type Money, quantity has type Integer, and multiplication `Money × Integer` is defined to return Money, subtotal has type Money.

### 7.4. Inference Needs Clear Limits

An expression may lack enough information to infer a unique type. Example:

~~~text
let empty = []
~~~

An empty list does not indicate its element type. The DSL may require an annotation:

~~~text
let empty: List<Order> = []
~~~

Or allow inference when the type is determined from usage context. Both approaches must be specified.

### 7.5. Checking Consistency of Inferred Types

If a variable is inferred as Integer, subsequently assigning a String to it can be rejected:

~~~text
let count = 3
count = "three"
~~~

A DSL might allow variables to change types dynamically, yet then it no longer maintains the same static type guarantees for that variable. If static typing is desired, the variable's type must be fixed and all subsequent assignments checked against it.

## 8. Subtypes, Compatibility, and Type Conversions

Two types do not have to be identical to be used interchangeably. A type system can define subtyping or type conversions.

### 8.1. Subtypes

Suppose Manager is a subtype of Employee:

~~~text
Manager <: Employee
~~~

This means a Manager value can be used where Employee is expected if the DSL applies subtype substitution rules.

Example:

~~~text
approve(request, manager)
~~~

If `approve` requires an Employee and `manager` has type Manager, the call can be valid.

### 8.2. Widening and Narrowing Conversions

Some conversions are safe for every value of the source type:

- Integer to Decimal can be a widening conversion if Decimal can represent all Integer values.
- Decimal to Integer is usually a narrowing conversion because the fractional part can be lost.

The DSL must specify which conversions are automatic, which require explicit syntax, and which are disallowed.

### 8.3. Implicit Conversions

Implicit conversion can make expressions concise, yet too many implicit conversions make meaning hard to predict.

For example, if String automatically converts to Date, the expression:

~~~text
order.createdAt > "2026-01-01"
~~~

might be accepted. However, date formats, timezones, and parse errors must be specified. A DSL may require explicit date literals to avoid locale dependencies.

### 8.4. Domain Types and Units of Measure

Some values share the same physical representation yet have different meanings:

- Money and Decimal.
- Distance and Duration.
- CustomerId and OrderId.
- Percentage and Integer.

If the same primitive type is used, the checker struggles to prevent mix-ups. Domain-specific types express meaning and restrict operations.

Examples:

~~~text
Money + Money -> Money
Money * Integer -> Money
Distance / Duration -> Speed
CustomerId == CustomerId -> Boolean
CustomerId == OrderId -> invalid
~~~

These are illustrative rules. The DSL must define valid operations for each domain type rather than assuming all numeric types are interchangeable.

## 9. Type Checking Collections and Parameterized Types

Collections store multiple values. Collection types typically carry element types:

- `List<Integer>`
- `Set<Customer>`
- `Map<String, Money>`

### 9.1. Element Types

If `order.lines` has type `List<OrderLine>`, iterating yields elements of type `OrderLine`:

~~~text
for line in order.lines {
    print(line.quantity)
}
~~~

If `line.quantity` has type Integer, `line.quantity + 1` can be valid.

### 9.2. Checking Collection Literals

~~~text
let numbers = [1, 2, 3]
~~~

The tool can infer type `List<Integer>`.

If elements do not share the same type:

~~~text
let values = [1, "two", true]
~~~

the DSL must decide whether to allow mixed-type collections. It can reject them, infer a unified type like `List<Any>`, or require declaring a union type. The choice affects safety when accessing elements.

### 9.3. Parameterized Types

A type such as `List<T>` has type parameter `T`. When checking:

~~~text
List<Integer> + List<Integer> -> List<Integer>
~~~

rules may require both collections to have the same element type.

### 9.4. Variance

In some type systems, whether `List<Manager>` can be used where `List<Employee>` is expected depends on the collection type's variance rules. If a collection is read-only, subtyping can be safe in one direction. If the collection permits adding elements, allowing substitution can cause type errors.

A DSL does not need to support complex variance. However, if parameterized types and subtyping exist, specify rules clearly to prevent unsafe assignments.

## 10. Optional Values, Null, and Result Types

A property may lack a value. The type system needs to represent that state clearly.

### 10.1. Optional Types

If `customer.email` can be absent, its type may be `Optional<String>`:

~~~text
let email: Optional<String> = customer.email
~~~

String-only operations cannot be called directly on `Optional<String>` without checking or extracting the value.

### 10.2. Checking Presence

~~~text
if customer.email is present {
    sendEmail(customer.email.value)
}
~~~

Inside the conditional branch, some type systems can narrow the type (type narrowing) from `Optional<String>` to `String`. This mechanism is also called flow-sensitive typing or smart cast depending on the language.

### 10.3. Null Safety

If the DSL permits null, specify:

- Which types can receive null.
- Whether properties can be accessed on nullable values.
- What result type null comparisons produce.
- How absent values are handled during assignment or parameter passing.
- Whether safe-access or default operators exist.

Example:

~~~text
customer.email?.length
~~~

The `?.` operator can return `Optional<Integer>` or nullable Integer. Representation must be consistent across the type system.

## 11. Control-Flow-Based Type Inference

Some type systems can use program conditions to narrow a variable's type within each branch.

Example:

~~~text
if value is String {
    print(value.length)
}
~~~

If before the condition `value` had type `String | Integer`, inside the `then` branch the checker can deduce `value` has only type `String`. This is control-flow-based type narrowing.

Another example:

~~~text
if order.payment is present {
    process(order.payment)
}
~~~

Inside the `then` branch, `payment` can be treated as present.

Flow-sensitive typing makes a DSL more expressive yet increases checker complexity. The tool must specify how type information changes across branches, loops, assignments, and control-flow merge points.

## 12. Schema-Based Static Type Checking

Many query, reporting, and rule DSLs depend on structured data. For example, a DSL may reference:

~~~text
order.customer.address.city
order.lines.quantity
order.total
~~~

To check such expressions, the tool needs a schema describing:

~~~text
Order {
    customer: Customer
    lines: List<OrderLine>
    total: Money
}

Customer {
    address: Address
}

Address {
    city: String
}

OrderLine {
    quantity: Integer
}
~~~

From the schema, the type checker can infer:

| Expression | Type |
|---|---|
| order.customer | Customer |
| order.customer.address | Address |
| order.customer.address.city | String |
| order.lines | List<OrderLine> |
| order.lines[0].quantity | Integer, if indexing is permitted |
| order.total | Money |

### 12.1. Nonexistent Field Names

If an author types `order.prcie`, the checker consults the schema, sees no `prcie` property, and reports an error. The tool can suggest `price` or `total` if similar names exist.

### 12.2. Versioned Schemas

When schemas change, checking results can change. DSL source valid against schema version 1 may no longer be valid against version 2.

Therefore, the tool must specify:

- Which schema version the DSL source targets.
- Where metadata is loaded from.
- Whether checking uses the schema at save time or at runtime.
- What happens when the schema is unavailable.
- How changes are reported and migrated when fields or types change.

### 12.3. Undetermined Types Due to Dynamic Schemas

If a schema is known only when connecting to a data source, part of checking may be deferred. The tool can support a static checking mode against a selected schema and re-verify at execution time to detect actual schema mismatches.

## 13. Static Type Checking Strategies

Not every DSL needs the same level of complexity. Pick a strategy matching the language's scope.

### 13.1. Explicit Types

Authors declare types for variables, parameters, and return values. This is easy to understand and catches mismatches right at declarations, though programs can be more verbose.

### 13.2. Local Inference

The tool infers types from literals, operators, and function calls within expression scope. This reduces annotations while keeping static typing.

### 13.3. Schema-Driven Types

Object and field types come from a schema or metamodel. Well suited for query DSLs and business data rule DSLs.

### 13.4. Contextual Typing

The expected type at a usage site helps infer an expression's type. For example, if a function parameter expects Date, a date literal can be interpreted as type Date.

### 13.5. Combining Static and Dynamic

Parts knowable ahead of time are checked statically; parts depending on data or environment are checked at runtime. This is a common strategy in DSLs integrating external systems.

## 14. Architecture of a Type Checker

A type checker can be organized into components:

~~~text
AST
 |
 v
Symbol Resolver
 |
 v
Type Environment
 |
 v
Expression Type Checker
 |
 v
Statement / Function Checker
 |
 v
Constraint Checker
 |
 v
Typed AST + Diagnostics
~~~

### 14.1. Symbol Resolver

Resolves names, builds symbol tables, and links each reference node to its corresponding declaration.

### 14.2. Type Environment

Stores types of variables, parameters, functions, fields, domain types, and built-in components. Environments can be extended by scope.

### 14.3. Expression Type Checker

Traverses each expression node and computes its result type based on child node types and operator rules.

### 14.4. Statement Checker

Checks assignment statements, conditionals, loops, declarations, returns, and action calls.

### 14.5. Constraint Checker

Checks additional constraints such as multiplicity, domain types, relationships between properties, or conditions verifiable only after the full model is constructed.

### 14.6. Typed AST

After checking, the tool can produce a typed AST attaching types to each expression. Code generation or interpretation stages use this information instead of re-inferring types.

## 15. Pseudocode for a Type Checker

A simple recursive checker can return the type of each AST node:

~~~text
function inferType(expression, environment):
    match expression:
        case IntegerLiteral(value):
            return Integer

        case StringLiteral(value):
            return String

        case Variable(name):
            if environment contains name:
                return environment.typeOf(name)
            else:
                report UnknownName(name)
                return ErrorType

        case Add(left, right):
            leftType = inferType(left, environment)
            rightType = inferType(right, environment)

            if leftType == Integer and rightType == Integer:
                return Integer

            if leftType == Money and rightType == Money:
                return Money

            report InvalidOperands("+", leftType, rightType)
            return ErrorType

        case GreaterThan(left, right):
            leftType = inferType(left, environment)
            rightType = inferType(right, environment)

            if comparable(leftType, rightType):
                return Boolean

            report IncomparableTypes(leftType, rightType)
            return ErrorType
~~~

`ErrorType` is a special type used to continue analysis after an error without producing excessive cascading errors. Recovery must be designed not to mask root errors.

### 15.1. Checking Assignment Statements

~~~text
function checkAssignment(target, value, environment):
    targetType = inferType(target, environment)
    valueType = inferType(value, environment)

    if isAssignable(valueType, targetType):
        return success

    report AssignmentTypeMismatch(
        expected = targetType,
        actual = valueType
    )
~~~

### 15.2. Checking Conditions

~~~text
function checkCondition(condition, environment):
    conditionType = inferType(condition, environment)

    if conditionType != Boolean:
        report ExpectedBoolean(conditionType)
~~~

The pseudocode only illustrates structure. A real checker must handle subtyping, overloading, generics, null, name resolution errors, source positions, and conversion rules.

## 16. Quality of Type Error Messages

A helpful type checker does not merely return "type error." It helps authors know which expression is wrong, which type was expected, and how to fix it.

Messages should include:

- File and source location.
- Relevant expression or statement.
- Expected type.
- Actual type.
- Violated rule.
- Fix suggestion when one can be given reliably.

Poor example:

~~~text
Type mismatch.
~~~

Clearer example:

~~~text
rules.dsl:12:18
Cannot assign String to order.total.
Expected type: Money
Actual type: String
Use a Money value or convert the string using an explicit parseMoney operation.
~~~

### 16.1. Distinguishing Expected and Actual Types

Messages should avoid swapping the two types. For the assignment `total = "free"`, the expected type on the right-hand side is a type compatible with `total`, such as Money; the actual type of the literal is String.

### 16.2. Including Domain Context in Errors

Instead of merely saying "Expected Boolean," the tool can say "The condition after `when` must return true or false; the expression `order.total` has type Money." Such messages help domain experts understand the problem without knowing compiler internals.

### 16.3. Fix Suggestions Require Caution

If a field name is close, the tool can suggest similar names. If types are incompatible, suggest a conversion only when an explicit conversion exists. Do not automatically fix or cast in a way that alters business meaning.

## 17. Limitations of Static Type Checking

Static type checking is very useful, yet does not prove program correctness in all situations.

### 17.1. Data Known Only at Runtime

An expression of type Integer can still receive a negative value when data is loaded from an external system. If the domain requires positive quantities, a PositiveInteger type with a validating constructor or a runtime validator is needed.

### 17.2. Mutating State

An Order may have type Order at all times, yet its status changes from NEW to SHIPPED. Basic static typing does not automatically prove a cancel operation is valid at runtime.

### 17.3. External Resources

Type checking does not guarantee the payment service is up, the user is authorized, or a referenced record still exists.

### 17.4. Schema Drift

If live data differs from the schema used during checking, an accepted expression may fail at runtime. Schema versioning and validation at integration boundaries are needed.

### 17.5. Overly Broad Types

If the DSL permits Any, Dynamic, or undetermined types in many places, the checker cannot catch operations where it lacks information. Overly broad types reduce the benefit of static checking.

### 17.6. Not a Replacement for Testing

Type checking does not prove algorithms are correct, results match policy, or all edge cases are handled. Unit tests, integration tests, and business validation are still necessary.

## 18. Static Type Checking vs. Dynamic Type Checking

| Criterion | Static Type Checking | Dynamic Type Checking |
|---|---|---|
| Timing | Before execution | When the expression runs |
| Error detection | Can catch known type mismatches early | Caught only when the relevant path executes |
| Required info | AST, declarations, schema, or typing environment | Actual runtime values and types |
| Flexibility | Constrained by type system and available info | Flexible with changing data and types |
| Tooling | Type checker, compiler, IDE | Runtime checks, interpreter, validator |
| Limitations | Cannot know all future states and data | Errors may appear late and only on certain paths |

The two approaches can be combined. For instance, a DSL can statically verify that `order.total` is Money and comparing against Money is valid; at runtime, it still checks whether the monetary amount falls within policy limits.

## 19. Testing the Type Checker

A type checker is a component with well-defined rules and therefore must be tested with both valid and invalid cases.

### 19.1. Testing Valid Expressions

Examples:

- Integer + Integer yields Integer.
- Money + Money yields Money if units are compatible.
- Date > Date yields Boolean.
- Calling a function with the right argument count and types.
- Accessing an existing property on the corresponding type.
- Using a subtype where a supertype is accepted if subtyping is supported.

### 19.2. Testing Ill-Typed Expressions

Examples:

- Integer + String.
- Money * Customer.
- Assigning String to a Money property.
- Using Money as a Boolean condition.
- Calling a function with the wrong number of arguments.
- Accessing a nonexistent property.
- Passing OrderId where CustomerId is required.

### 19.3. Testing Type Inference

Test literals, nested expressions, empty lists, overloads, and return types. Verify which cases can be inferred and which must require type annotations.

### 19.4. Testing Scope and Shadowing

Test names in global, local, function, and block scopes. If shadowing is supported, confirm the right declaration is used. If forbidden, confirm an error is reported at the duplicate declaration.

### 19.5. Testing Errors and Source Locations

Each type error should point to the offending expression, not just the top of the file. For nested expressions, messages should pinpoint the wrong operand or function call site.

### 19.6. Testing Schemas and Versions

Run the same DSL source against different schema versions to confirm changed or removed fields are reported properly. Test cases where schemas fail to load or mismatch versions.

### 19.7. Regression Testing

When adding operators, domain types, or overloads, re-run previous cases to ensure existing typing rules do not change unintentionally.

## 20. Performance and Incremental Analysis

For small DSLs, the type checker can traverse the entire AST every time the user edits content. For large DSLs or interactive IDEs, optimization may be needed.

### 20.1. Reusing Type Information

If part of the AST has not changed and its typing environment has not changed, the tool can cache inference results to avoid recomputing.

### 20.2. Incremental Analysis

Incremental type checking re-checks only parts affected by edits. This requires tracking dependencies between expressions, declarations, schemas, and types.

For example, changing the type of variable `unitPrice` can affect every expression using that variable. The tool must mark dependent nodes for re-checking.

### 20.3. Avoiding Premature Optimization

For small DSLs, a simple, clear recursive checker is usually easy to maintain. Add caching or incremental analysis only when program sizes or IDE experience genuinely demand it.

## 21. Designing a DSL Type System: Key Decisions

When designing static type checking, the development team should determine:

1. Which primitive types does the DSL have?
2. Are dedicated domain types like Money, OrderId, or Percentage needed?
3. Which expressions return which types?
4. Which operations are supported for each type?
5. Are there subtypes, generics, unions, or function types?
6. Can types be nullable or optional?
7. Which conversions are automatic and which must be explicit?
8. Do variables have fixed types or can they change types?
9. Do field types come from a metamodel or an external schema?
10. At what stage are type errors detected?
11. What must the runtime still validate?
12. Will error messages use technical terminology or business terminology?

A small yet consistent type system is usually more useful than a feature-rich type system without clear rules.

## 22. Comprehensive Example: Type Checking a DSL Rule

Consider the rule:

~~~text
rule "high_value_order" {
    when order.total >= 10000000
         and order.customer.isActive == true
    then applyDiscount(order, 5%)
}
~~~

Suppose the schema and built-in function are:

~~~text
Order.total: Money
Order.customer: Customer
Customer.isActive: Boolean

applyDiscount(order: Order, rate: Percentage) -> Unit
~~~

### 22.1. Name Resolution

The tool determines:

- `order` is a variable of type Order.
- `total` is a Money property of Order.
- `customer` is a Customer property of Order.
- `isActive` is a Boolean property of Customer.
- `applyDiscount` is a provided function.

### 22.2. Checking the Comparison Expression

The expression `order.total >= 10000000` must determine whether literal `10000000` is interpreted as Money or Integer. If the DSL supports contextual currency literals, the checker applies that rule. Otherwise, the author must use an explicit unit literal:

~~~text
order.total >= 10000000 VND
~~~

The comparison result has type Boolean.

### 22.3. Checking the Logical Expression

`order.customer.isActive` has type Boolean; `true` also has type Boolean. The `and` operation between two Boolean expressions yields Boolean. Therefore, the `when` condition is valid.

### 22.4. Checking the Action Call

`order` has type Order; `5%` has type Percentage. The signature of `applyDiscount` requires Order and Percentage, so the call is type-valid.

### 22.5. What Still Needs Runtime Checking

Even though the expression is type-valid, the system may still need to verify:

- Does the order exist?
- Is the customer still active at processing time?
- Is the order eligible for the discount under current policy?
- Does the executor have permission to apply discounts?
- Is the order update service available?

This example illustrates that static type checking verifies value structure and compatibility, whereas business validity may depend on runtime state.

## 23. Common Misconceptions

### Static type checking means compilation

Not quite. Static type checking can occur in a compiler, language server, configuration validator, or when saving a DSL model. The core point is checking before execution.

### Having type declarations eliminates type errors

Incorrect. Type declarations only supply information. The tool must still check assignments, function calls, operations, property accesses, and boundary data.

### Type inference is dynamic type checking

Incorrect. Type inference can happen completely statically. Authors do not need to declare every type, yet the tool still determines types before execution.

### A well-typed expression is guaranteed business-valid

Incorrect. Type Money does not prove an amount is valid under policy; type Order does not prove the order is in a state permitting the operation.

### More implicit conversions always make a language easier to use

Not necessarily. Unclear implicit conversions can mask unit errors, format errors, or data loss. Support only conversions with clear rules and predictable results.

## 24. Self-Check Exercises

### Exercise 1: Distinguishing Phases

A DSL has the expression:

~~~text
order.prcie + "free"
~~~

Distinguish errors that can occur in the name resolution phase and the type checking phase. Assume Order has no `prcie` field and has a `price` field of type Money.

### Exercise 2: Building a Typing Environment

Given the declarations:

~~~text
quantity: Integer
unitPrice: Money
customer: Customer
~~~

Write the typing environment Γ and determine the type of `quantity * 2` if the DSL defines `Integer × Integer` returning `Integer`.

### Exercise 3: Writing a Typing Rule

Describe the typing rule for comparing two Date values with the greater-than operator. What type is the result? What happens if one operand is String?

### Exercise 4: Checking Function Calls

A function has signature:

~~~text
ship(order: Order, address: Address, priority: Boolean) -> Shipment
~~~

Identify errors in the calls:

~~~text
ship(order, address)
ship(order, "Hanoi", true)
ship(order, address, true)
~~~

Assume the variables `order` and `address` have the declared types.

### Exercise 5: Type Inference

Given:

~~~text
let count = 3
let next = count + 1
~~~

Determine the types of `count` and `next`. If the initial value of `count` is changed to `"three"`, what error can appear on the next expression?

### Exercise 6: Optional and Null

A property `customer.email` has type `Optional<String>`. Propose how to check before calling the `length` operation and explain why direct access should not be allowed without confirming the value exists.

### Exercise 7: Domain Types

A system uses Integer for CustomerId and OrderId. Explain one bug this design might miss and propose separate domain types so the type checker can detect it.

### Exercise 8: Limitations of Static Checking

A rule calling `cancel(order)` passed type checking. At runtime, the order had already transitioned to `SHIPPED`. Explain why a basic type checker cannot detect this automatically and propose the appropriate checking layer.

### Exercise 9: Schema Changes

Schema version 1 has field `order.total`; version 2 renames it to `order.grandTotal`. Describe how tooling should manage schema versions, report errors, and support migrating DSL source.

### Exercise 10: Designing a Checking Strategy

A DSL allows business specialists to write pricing rules. Propose primitive types, domain types, operator rules, type inference approach, and conditions requiring runtime validation.

## Conclusion

Static type checking analyzes a DSL before execution to determine whether expressions, assignments, function calls, and control structures obey the type system. Tooling uses typing environments, name resolution, and inference rules to determine the type of each node in the AST. A type system can include primitive types, domain types, collections, functions, subtypes, and optional values. A good checker reports errors early, clearly states expected and actual types, and helps authors fix the exact issue. However, static type checking does not replace validating data, state, and business rules that depend on runtime. DSL design must clearly define the boundary between what can be proven before execution and what must be checked when the system actually processes data.

# Functions and Operations in DSLs

A Domain-Specific Language (DSL) often lets users describe conditions, computations, data transformations, and actions using expressions close to domain concepts. When a DSL program is executed, the runtime must determine how to invoke functions, pass arguments, compute return values, and apply operators.

A **function** encapsulates a callable operation. A function can accept zero or more inputs, perform a computation or action, and return a result. An **operation** is an action expressed via an operator or specialized syntax, such as addition, comparison, property access, logical combination, or checking for value presence.

Functions and operations form the bedrock of DSL execution. The language must define function signatures, how arguments bind to parameters, expression evaluation order, operator precedence, type conversion rules, error behavior, and permitted side effects. If these rules are unclear, the same program may yield different results across interpreters, backends, or runtime environments.

## 1. Functions in a DSL

### 1.1. What is a Function?

A function is a named or referenceable construct that takes zero or more input values and can produce a result. Example:

~~~text
function calculateTax(amount: Money, rate: Decimal): Money {
    return amount * rate
}
~~~

The function `calculateTax` takes a monetary amount and a rate, then returns the tax amount. When executing the call:

~~~text
calculateTax(order.total, 0.08)
~~~

the runtime must locate the function definition, evaluate the arguments, bind each value to its corresponding parameter, execute the function body, and return the result to the call site.

### 1.2. Function Signature

A **function signature** describes the characteristics needed to invoke a function. Depending on the DSL, a signature may include:

- Function name.
- Number and order of parameters.
- Parameter names.
- Type of each parameter.
- Required or optional parameters.
- Default values.
- Return type.
- Generic type parameters or type constraints.
- Information about side effects or potential errors.

Example:

~~~text
function convertCurrency(
    amount: Money,
    target: Currency,
    at: Instant = clock.now()
): Result<Money, ConversionError>
~~~

The signature indicates that the function accepts `Money`, `Currency`, and an optional `Instant`; the result can succeed with `Money` or fail with `ConversionError`.

### 1.3. Declaration and Invocation

A declaration describes what a function can do:

~~~text
function isEligible(customer: Customer): Boolean {
    return customer.tier == GOLD
}
~~~

An invocation asks the runtime to execute the function:

~~~text
let eligible = isEligible(currentCustomer)
~~~

Declaration and invocation are two distinct concepts. A function can be declared without ever being called; a call is only valid when the runtime or compiler can locate a matching function.

### 1.4. Value-Returning Functions and Action Functions

Some functions produce a result:

~~~text
function totalWithTax(order: Order): Money {
    return order.total + calculateTax(order)
}
~~~

Some functions primarily perform an action:

~~~text
function sendReceipt(order: Order): Unit {
    emailGateway.send(order.customer.email, renderReceipt(order))
}
~~~

The `Unit` type signifies there is no useful data result. A DSL may also use `Void` or a dedicated `action` syntax.

Computation functions should be distinguished from actions with side effects. This helps readers understand whether a call merely produces a value or alters external state.

## 2. Parameters and Arguments

### 2.1. Parameters and Arguments Differ

A **parameter** is the name and type declared in the function definition. An **argument** is the expression or value supplied at the call site.

~~~text
function add(left: Integer, right: Integer): Integer {
    return left + right
}

let result = add(10, 20)
~~~

`left` and `right` are parameters; `10` and `20` are arguments. When the function runs, the runtime binds the argument values to the corresponding parameters.

### 2.2. Positional Arguments

With positional calls, argument order determines which parameter receives which value:

~~~text
applyDiscount(order, 0.15)
~~~

The first argument binds to `order` and the second binds to `rate` if the function signature declares them in that order.

The advantage is concise syntax. The drawback is that calls become hard to read when there are many parameters of the same type.

### 2.3. Named Arguments

A DSL may permit specifying parameter names:

~~~text
createShipment(
    order = currentOrder,
    priority = HIGH,
    insurance = true
)
~~~

Named arguments improve readability and allow omitting optional parameters. The runtime must verify that parameter names exist, are not passed multiple times, and that no required parameters are missing.

### 2.4. Default Parameters

Parameters can have default values:

~~~text
function formatMoney(
    amount: Money,
    includeCurrency: Boolean = true
): String
~~~

The following two calls can be equivalent:

~~~text
formatMoney(total)
formatMoney(total, true)
~~~

The DSL must define when default values are evaluated. If a default is a constant, it can live in metadata. If a default calls a function or reads context, it is typically evaluated at call time.

### 2.5. Optional Parameters and Absent Values

An optional parameter is not necessarily synonymous with a nullable parameter. A DSL may distinguish:

- Providing no argument.
- Providing a null value.
- Providing an empty `Optional` value.

These cases carry different meanings and should be clearly represented in function signatures.

### 2.6. Variadic Parameters

A function can accept multiple arguments of the same kind:

~~~text
function maximum(values: List<Decimal>): Decimal
~~~

Or the DSL may support variadic syntax:

~~~text
maximum(12, 18, 9, 25)
~~~

If variadic parameters are supported, it is necessary to specify how arguments are collected into a list, element types, the position of the variadic parameter, and how it interacts with named arguments.

### 2.7. Pass by Value vs. Pass by Reference

The DSL must define how arguments are passed:

- Pass by value: the function receives the evaluated value of the expression.
- Pass by reference: the function can access or mutate the referenced object.
- Pass by copy: the runtime creates a copy according to type rules.
- Pass by name or lazy: the expression is evaluated only when the function uses it.

Many DSLs should favor predictable pass-by-value semantics, especially for immutable types. If a function can mutate an object, side effects should be explicit in its contract.

## 3. Execution Process of a Function Call

### 3.1. Basic Steps

A function call is typically executed in these steps:

1. Identify the function or overload being called.
2. Evaluate arguments in the specified order.
3. Validate and bind arguments to parameters.
4. Create a frame or context for the call.
5. Assign parameter values and initialize local variables.
6. Execute the function body.
7. Handle return or error.
8. Return the result to the call site and release call resources.

This is a conceptual model. An interpreter may use stack frames; a bytecode runtime may use an operand stack or registers; a code-generating backend may rely on the target's calling convention.

### 3.2. Evaluating Arguments Before Entering the Function

Example:

~~~text
calculateTax(order.total, getTaxRate(customer))
~~~

The runtime needs to evaluate `order.total` and `getTaxRate(customer)` before executing `calculateTax`, if the DSL uses eager evaluation.

The evaluation order of the two arguments must be defined. If `getTaxRate` has side effects, changing the order can cause the program to yield a different result.

### 3.3. Binding Parameters

After obtaining argument values, the runtime creates the call environment:

~~~text
Parameter environment:
  amount = Money(100000, VND)
  rate   = Decimal(0.08)
~~~

Parameters may be stored in a stack frame, activation record, or context structure depending on implementation.

### 3.4. Executing the Function Body

A function body can contain expressions, variable declarations, conditionals, loops, other function calls, and domain operations.

One function can call another. Each nested call creates its own execution context and follows rules for returning a result to its caller.

### 3.5. Return

Upon encountering `return`, the runtime terminates the current invocation and delivers the result value back to the call site:

~~~text
function square(value: Decimal): Decimal {
    return value * value
}
~~~

If the function declares return type `Decimal`, every valid termination path must supply a compatible result according to DSL rules.

### 3.6. Functions Without a Return Value

A function can complete normally without returning data:

~~~text
function recordAudit(event: AuditEvent): Unit {
    auditLog.append(event)
}
~~~

If the DSL uses `Unit`, a call can stand alone as a statement. If a function returns no result yet is used where a value is expected, the compiler or runtime must report an error.

## 4. Variable Scope and Call Lifetime

### 4.1. Local Variables

Variables declared inside a function typically live only for that invocation:

~~~text
function calculate(order: Order): Money {
    let subtotal = order.total
    let fee = calculateFee(order)
    return subtotal + fee
}
~~~

`subtotal` and `fee` belong to the environment of that `calculate` call. They do not automatically become global variables.

### 4.2. Stack Frames

In a stack-based interpreter or runtime, each call can create a stack frame containing:

- Parameters.
- Local variables.
- Return address or continuation point.
- Temporary values.
- Error-handling info.
- Reference to outer frame or lexical environment.

When the function ends, the frame is reclaimed per runtime rules.

### 4.3. Recursion

A function can call itself:

~~~text
function factorial(n: Integer): Integer {
    if n <= 1 {
        return 1
    }
    return n * factorial(n - 1)
}
~~~

Each recursive call has its own parameters and local variables. The runtime must limit depth or provide a handling strategy to avoid stack overflow when input is too large or the base condition is never met.

### 4.4. Nested Functions and Closures

A DSL may support functions declared inside other functions:

~~~text
function makeThreshold(minimum: Decimal): Function<Decimal, Boolean> {
    function above(value: Decimal): Boolean {
        return value >= minimum
    }
    return above
}
~~~

The function `above` references `minimum` from the outer environment. If the function is returned and executed after `makeThreshold` finishes, the runtime must retain the necessary lexical environment. The pair of function and retained environment is commonly called a closure.

### 4.5. Captured Mutable Variables

If a closure captures a mutable variable, the DSL must determine whether the closure sees the value at creation time or the latest value at call time. For concurrent execution, synchronization and thread-safety rules are also needed.

## 5. Built-In and User-Defined Functions

### 5.1. Built-In Functions

Runtimes typically provide a library of **built-in functions** for common operations:

- Math: `abs`, `min`, `max`, `round`.
- Strings: `length`, `trim`, `contains`, `replace`.
- Date-time: `dateAdd`, `startOfMonth`, `durationBetween`.
- Collections: `map`, `filter`, `sum`, `count`.
- Conversions: `parseInteger`, `formatDate`, `toString`.
- Business domain: `calculateTax`, `isEligible`, `normalizeAddress`.

These functions must have documented signatures and semantics. Identical names across two DSLs do not guarantee identical behavior.

### 5.2. User-Defined Functions

Users can declare functions using the DSL's syntax:

~~~text
function shippingCost(order: Order): Money {
    if order.total >= 1000000 VND {
        return Money.zero("VND")
    }
    return Money.of(30000, "VND")
}
~~~

The compiler or interpreter treats this function as part of the program, while still needing to specify how definitions are stored, linked, and executed.

### 5.3. Native or External Functions

A DSL function can map to an implementation written in Java or another language:

~~~text
external function lookupCustomer(id: CustomerId): Optional<Customer>
    providedBy "customer-service"
~~~

The runtime needs to register providers, validate signatures, and handle errors across the system boundary.

### 5.4. Function Registry

A function registry can manage:

- Function names.
- Signatures and overloads.
- Implementations.
- Modules or providers.
- Invocation permissions.
- Metadata on purity, effects, and errors.
- API versions.

A registry allows the resolver and runtime to share the same definitions rather than performing ad-hoc lookups in multiple places.

### 5.5. Avoiding Implicit Environment Dependencies

Built-in functions like `now()`, `random()`, or `currentUser()` depend on the environment. The sources of the clock, random generator, and identity context must be defined. This is especially important when reproducing results, testing, or re-running a rule.

## 6. Pure Functions and Functions with Side Effects

### 6.1. Pure Functions

A **pure function** has two properties:

- Same inputs always produce the same output.
- Produces no externally observable side effects.

Example:

~~~text
function double(value: Decimal): Decimal {
    return value * 2
}
~~~

This function computes solely from its argument. It is easier to test, cache, and optimize.

### 6.2. Functions with Side Effects

A function may:

- Write to a database.
- Send an email.
- Update state.
- Call an API.
- Write logs.
- Read a clock or environment data.

Example:

~~~text
function charge(payment: Payment): ChargeResult {
    return paymentGateway.charge(payment)
}
~~~

Two calls with the same arguments can produce different results or create two transactions. The runtime must enforce permissions, retries, and idempotency per the contract.

### 6.3. Why Distinguish Them?

The compiler can optimize pure functions by precomputing or reusing results. Those optimizations can be invalid for functions with side effects.

For example, one cannot arbitrarily drop an email-sending call just because its return value is unused.

### 6.4. Effect Declarations

A DSL can describe effects:

~~~text
function charge(payment: Payment): ChargeResult
    effects [Network, ExternalState]
~~~

Effect metadata tells the compiler or runtime which resources a function can access. Syntax and effect systems vary by DSL; what matters is explicitly declaring permissions and side effects.

### 6.5. Determinism

Functions depending on time, randomness, or external data can be nondeterministic. If the system requires replay, auditing, or caching, environmental inputs must be recorded or passed as explicit parameters.

## 7. Operations in a DSL

### 7.1. What is an Operation?

An operation combines one or more operands to produce a result or mutate state. Operations can be written with symbols:

~~~text
total + shippingFee
order.total >= threshold
isMember and hasCoupon
~~~

Some DSLs also express operations with keywords or functions:

~~~text
between(age, 18, 65)
contains(tags, "priority")
~~~

### 7.2. Unary, Binary, and N-ary Operators

| Kind | Operand Count | Example |
|---|---:|---|
| Unary | 1 | `not active`, `-amount` |
| Binary | 2 | `left + right`, `a == b` |
| Ternary | 3 | `condition ? first : second` |
| N-ary | May be more than 3 | Function `min(1, 2, 3)` or domain-specific syntax |

A DSL does not need to support every kind of operator. It should pick notations appropriate for its users and domain.

### 7.3. Common Operator Groups

| Group | Example | Typical Result |
|---|---|---|
| Arithmetic | `+`, `-`, `*`, `/`, `%` | Numeric value or domain type |
| Comparison | `==`, `!=`, `<`, `<=`, `>`, `>=` | Boolean |
| Logical | `and`, `or`, `not` | Boolean |
| String | `concat`, `contains`, `startsWith` | String or Boolean |
| Collection | `in`, `contains`, `index` | Boolean or element |
| Null-safe | `?.`, `??` | Optional value or fallback value |
| Domain | `overlaps`, `before`, `within` | Boolean or domain type |

### 7.4. Type-Dependent Operator Semantics

The `+` symbol can carry different meanings:

- Adding two `Integer`s.
- Adding two `Money` values of the same currency.
- Concatenating two `String`s if the DSL allows it.
- Merging two collections.

The compiler or runtime must select rules based on operand types, not merely on the `+` character.

## 8. Operator Precedence and Associativity

### 8.1. Precedence

The expression:

~~~text
2 + 3 * 4
~~~

is typically understood as `2 + (3 * 4)`, because multiplication has higher precedence than addition.

If a DSL does not define precedence, mixed expressions can cause confusion or require mandatory parentheses.

### 8.2. Illustrative Precedence Table

A DSL may use the following order:

| Level | Operator Group | Example |
|---:|---|---|
| 1 | Access and call | `a.b`, `f(x)` |
| 2 | Unary | `not x`, `-x` |
| 3 | Multiplication/division | `*`, `/`, `%` |
| 4 | Addition/subtraction | `+`, `-` |
| 5 | Comparison | `<`, `<=`, `==`, `!=` |
| 6 | AND | `and` |
| 7 | OR | `or` |
| 8 | Conditional | `if/then/else` or `?:` |

This is only an example. The compiler must obey the precedence table defined for the specific DSL.

### 8.3. Associativity

Left-associative:

~~~text
10 - 3 - 2
~~~

is interpreted as `(10 - 3) - 2` if the operator is left-associative.

Right-associative:

~~~text
a = b = c
~~~

may be interpreted as `a = (b = c)` if assignment is right-associative and the DSL allows chained assignment.

### 8.4. Non-Associative Exceptions

Some comparison operators can be specified as non-associative. Example:

~~~text
a < b < c
~~~

The DSL must decide whether this means `(a < b) and (b < c)`, or is rejected to avoid misunderstanding.

### 8.5. Parentheses and Grouping Expressions

Parentheses allow authors to make grouping explicit:

~~~text
(2 + 3) * 4
~~~

The parser usually constructs an AST reflecting the expression grouping. Parentheses do not necessarily create a separate runtime operation, though they can be retained in source metadata.

## 9. Operand Evaluation Rules

### 9.1. Eager Evaluation

With eager evaluation, operands are evaluated before applying the operator:

~~~text
calculate() + 10
~~~

The runtime calls `calculate()`, retrieves its result, and then adds 10.

### 9.2. Left-to-Right Evaluation Order

A DSL can specify that operands are evaluated left to right. In that case:

~~~text
first() + second()
~~~

`first()` is called before `second()`. This rule must be stated explicitly if functions have side effects.

### 9.3. Lazy Evaluation

With lazy evaluation, an expression is evaluated only when its value is actually needed. This commonly appears in:

- Short-circuiting AND and OR.
- Lazy parameters.
- Conditional expressions.
- Lazy collections or sequences.

### 9.4. Conditional Evaluation

~~~text
if customer != null then customer.email else ""
~~~

Only the selected branch is evaluated if the DSL defines conditionals lazily. This avoids accessing `customer.email` when `customer` is null.

### 9.5. Side Effects and Order

If two expressions have side effects, evaluation order can change the outcome. Thus, the runtime needs a deterministic rule and the optimizer must preserve observable order.

## 10. Logical Operations and Short-Circuiting

### 10.1. AND

With short-circuiting AND, if the left-hand side is false, the right-hand side does not need to be evaluated:

~~~text
customer != null and customer.isActive
~~~

If `customer` is null, the runtime stops at the left-hand side and does not access `isActive`.

### 10.2. OR

With short-circuiting OR, if the left-hand side is true, the right-hand side does not need to be evaluated:

~~~text
isAdministrator or hasSpecialPermission()
~~~

If `isAdministrator` is already true, `hasSpecialPermission` is not called.

### 10.3. Short-Circuiting and Side Effects

Because the right-hand side may not execute, mandatory actions should not be placed on the right-hand side of a logical expression if the author expects them to always happen.

~~~text
isValid and recordAudit()
~~~

If `isValid` is false, `recordAudit` is not called due to short-circuiting. If auditing is required in all cases, write it as a separate statement.

### 10.4. Eager Boolean Evaluation

Some DSLs may choose eager Boolean evaluation, meaning both sides are always evaluated. This differs from short-circuiting and must be clearly specified. The interpreter and backend should not choose differently on their own.

### 10.5. Three-Valued Logic

If the DSL has null or unknown values, logic may have three states: `true`, `false`, and `unknown`. In that case, truth tables for AND, OR, and NOT must be defined. For example, `false AND unknown` may yield `false`, whereas `true AND unknown` may yield `unknown`.

This model is useful in data queries with null values, though users must understand that `unknown` differs from `false`.

## 11. Arithmetic Operators and Domain Types

### 11.1. Addition and Subtraction

Addition and subtraction must specify:

- Which types are compatible.
- What type the result has.
- Whether implicit conversions are permitted.
- How overflow is handled.
- How units and precision are handled.

For example, adding `Money` of the same currency may be valid, whereas adding `USD` and `VND` requires explicit conversion rules.

### 11.2. Multiplication and Division

Multiplying `Money` by `Decimal` can produce `Money`. Dividing `Money` by `Money` of the same currency can produce `Decimal`. Division by zero must be specified as an error, exception, or special value.

### 11.3. Modulo

Modulo typically applies to integers, though a DSL may support other numeric types. The sign of the result and behavior on division by zero must be specified.

### 11.4. Rounding

Monetary calculations require rounding rules:

- Half up.
- Half even.
- Down or truncate.
- Scale by currency.

Rounding behavior should not implicitly depend on the backend or underlying arithmetic library.

### 11.5. Overflow

When a result exceeds numeric type bounds, the DSL may:

- Report an error.
- Throw a runtime exception.
- Use wider integer representations.
- Saturate at maximum or minimum values.
- Use modular arithmetic.

The policy must be consistent across compiler, interpreter, and backend.

### 11.6. Dimensions and Units

If the DSL has unit types, operations must obey unit algebra:

~~~text
Distance / Duration -> Speed
Speed * Duration -> Distance
~~~

Adding `Distance` to `Duration` is invalid. Unit checking can happen during type analysis or in a separate semantic pass.

## 12. Comparison and Equality Operators

### 12.1. Ordering Comparisons

The operators `<`, `<=`, `>`, and `>=` require a valid ordering relation. `Date` can be compared chronologically; `Money` can be compared when currencies match; `Customer` may have no natural ordering.

### 12.2. Equality

The `==` operator must specify whether comparison is based on:

- Value (**value equality**).
- Identity (**identity equality**).
- Structural contents.
- Business key.

For example, are two `Customer` objects with the same ID considered equal, or must they be the same instance? The DSL must choose the appropriate rule.

### 12.3. Null Equality

If null is supported, it must be specified whether:

~~~text
value == null
~~~

always returns `Boolean` or can return `unknown`. Some DSLs have a dedicated operator to check null or presence.

### 12.4. Equality and Collections

`contains`, `distinct`, and set membership depend on equality rules. If a domain type lacks stable equality, results of collection operations can become unpredictable.

### 12.5. String Comparison

String comparison can depend on case sensitivity, Unicode normalization, and locale. The DSL should specify ordinal, case-insensitive, or locale-aware comparison.

## 13. Access and Collection Operators

### 13.1. Property Access

~~~text
customer.address.city
~~~

The runtime can read `customer`, `address`, and `city` in sequence. Each step needs a defined type and absent-value handling.

### 13.2. Null-Safe Navigation

A DSL may support:

~~~text
customer?.address?.city
~~~

If an intermediate member is null, access can return `Optional` or `null` without throwing an error. The result type must reflect possible absence.

### 13.3. Null Coalescing

The `??` operator can supply a fallback value:

~~~text
customer.nickname ?? customer.name
~~~

The right-hand side is typically evaluated only if the left-hand side is absent. Handling of `null` and `Optional` must be defined.

### 13.4. Indexing

~~~text
orders[0]
~~~

Indexing must specify:

- Whether indexing is 0-based or 1-based.
- Permitted index types.
- Out-of-bounds behavior.
- Empty collection handling.
- Result type.

### 13.5. Slicing

Some DSLs support slicing:

~~~text
orders[2..5]
~~~

It must be specified whether the upper bound is inclusive, whether negative indices are allowed, and how out-of-bounds ranges behave.

### 13.6. Membership

~~~text
customer.id in approvedCustomerIds
~~~

The `in` operator checks whether an element belongs to a collection. The runtime must use the equality rules corresponding to the element type.

## 14. Operator Overloading

### 14.1. Concept

Operator overloading allows a type to define custom meanings for existing operators:

~~~text
Money + Money -> Money
Distance + Distance -> Distance
~~~

The same `+` symbol can map to different implementations depending on operand types.

### 14.2. Operator Mapping

A DSL may define:

~~~text
operator + for Money, Money returns Money
    using addMoney
~~~

When the compiler encounters addition of two `Money` values, it selects the `addMoney` implementation.

### 14.3. Required Rules

Operator overloading must define:

- Which operators can be overloaded.
- Operand counts and types.
- Result types.
- How implementations are chosen when multiple overloads exist.
- Evaluation order.
- Permitted side effects.
- Equality and ordering rules if applicable.

### 14.4. Avoiding Surprising Overloads

One should not define `+` on `Customer` to mean sending an email or deleting data. Readers generally expect arithmetic or concatenation operators to behave predictably.

Operators should retain meanings close to intuition or the mathematical properties of the type.

### 14.5. Algebraic Consistency

If `Money` supports addition, addition should follow properties and rules fitting the monetary model. If the equality operator is overloaded, it should be consistent with collection hash/equality when the DSL provides such structures.

### 14.6. When to Use Functions Instead of Operators?

For complex domain operations, named functions are usually clearer:

~~~text
convertCurrency(amount, targetCurrency)
~~~

rather than obscure custom operators. Operator overloading works best when symbols have natural, stable meanings.

## 15. Higher-Order Functions and Functions as Values

### 15.1. First-Class Functions

A DSL may treat functions as values: stored in variables, passed as arguments, or returned from other functions.

~~~text
let predicate = customer -> customer.tier == GOLD
~~~

The value `predicate` is a function taking `Customer` and returning `Boolean` if the DSL supports lambdas.

### 15.2. Higher-Order Functions

A **higher-order function** accepts another function or returns a function:

~~~text
function filter<T>(
    items: List<T>,
    predicate: Function<T, Boolean>
): List<T>
~~~

Usage:

~~~text
let goldCustomers = filter(customers, c -> c.tier == GOLD)
~~~

### 15.3. `map`

`map` applies a function to each element and builds a resulting collection:

~~~text
let names = map(customers, c -> c.name)
~~~

If the input is `List<Customer>` and the lambda returns `String`, the result is `List<String>`.

### 15.4. `filter`

`filter` retains elements for which the predicate returns true:

~~~text
let activeOrders = filter(orders, order -> order.isActive)
~~~

Element order is usually preserved for `List`, though rules must be specified separately for `Set` or unordered collections.

### 15.5. `reduce` or `fold`

`reduce` combines elements into a single value:

~~~text
let total = reduce(
    orders,
    Money.zero("VND"),
    (acc, order) -> acc + order.total
)
~~~

If the combining operation is associative and free of side effects, the runtime can consider parallel processing. Otherwise, order must be preserved.

### 15.6. Lambdas and Closures

A lambda is an optionally anonymous function. It can capture outer variables. The runtime must define capture timing, lifetimes, and rules when closures are invoked asynchronously.

## 16. Asynchronous Functions and Time-Bounded Operations

### 16.1. Async Functions

A DSL can allow functions to perform asynchronous work:

~~~text
async function loadCustomer(id: CustomerId): Customer
~~~

The call may return a `Future` or `Promise` rather than `Customer` immediately.

### 16.2. Await

~~~text
let customer = await loadCustomer(customerId)
~~~

`await` waits for the asynchronous result per the runtime model. The DSL must specify in which async contexts `await` is valid and how errors are propagated.

### 16.3. Ordering and Concurrency

Two independent tasks can run in parallel:

~~~text
let customerTask = loadCustomer(id)
let orderTask = loadOrders(id)

let customer = await customerTask
let orders = await orderTask
~~~

The runtime needs to manage tasks, cancellation, timeouts, and exceptions. If tasks mutate shared state, synchronization or transactions are required.

### 16.4. Asynchronous Errors

Errors may surface when a task completes rather than immediately at the call site. Function contracts should express errors through exceptions, `Result`, or equivalent types.

### 16.5. Timeouts and Cancellation

A workflow or integration DSL needs to specify behavior when an operation times out or is cancelled. The runtime should not let tasks run indefinitely when execution limits require timeouts.

## 17. Error Handling in Functions and Operations

### 17.1. Exceptions

A function can throw an exception when encountering a condition where it cannot continue:

~~~text
function parseAge(value: String): Integer {
    if not isNumeric(value) {
        throw InvalidAge(value)
    }
    return toInteger(value)
}
~~~

The DSL must determine how exceptions propagate across calls, where they can be caught, and how the runtime records source info.

### 17.2. Result Types

Another approach is representing success or failure in the return type:

~~~text
function parseAge(value: String): Result<Integer, ParseError>
~~~

Callers must handle both branches. This makes errors part of the type contract.

### 17.3. Optional and Errors Are Different

`Optional` represents a value that may be absent. `Result` represents an operation that may fail. `Optional` should not be used to hide all errors, because "no result found" differs from "service failed".

### 17.4. Mathematical Errors

Operations can fail due to:

- Division by zero.
- Overflow.
- Square root of out-of-domain values.
- Lossy conversions.
- Incompatible units.
- `NaN` or infinity values if numeric types permit them.

The DSL must specify whether errors are detected statically or dynamically and how they are represented.

### 17.5. Catching Errors

~~~text
try {
    let result = convertCurrency(amount, target)
    save(result)
} catch ConversionError as error {
    recordFailure(error)
}
~~~

If the DSL supports `try/catch`, it must specify which error types are catchable, catch block scope, handler ordering, and behavior when a handler itself fails.

### 17.6. Do Not Swallow Errors

A handler should not silently discard critical errors. If continuing execution, it must log or transition error state per the contract so operators can observe it.

## 18. Functions and Operations in Domain Context

### 18.1. DSL Context

DSL functions may require a context containing:

- Current user.
- Evaluation timestamp.
- Default currency unit.
- Rule input data.
- Granted services or repositories.
- Trace ID and audit info.

Context must be passed via an explicit mechanism. Implicit global dependencies make testing and replay difficult.

### 18.2. Domain Functions

Functions like `isEligible`, `calculateShipping`, or `canRefund` express domain concepts. Their signatures and semantics should be defined jointly by domain experts and the implementation team.

### 18.3. Unit Rules

A `calculateDistance` function can return `Distance`; an `estimateDuration` function can take `Distance` and return `Duration`. The type system can prevent passing the wrong units.

### 18.4. State Rules

An `approveOrder` function may only be valid when the order status is `PENDING`. If status is only known at runtime, the runtime must verify it before mutating state.

### 18.5. Idempotency

Functions performing external actions may be retried. For instance, `chargePayment` should not create two transactions if the same request is resent. An idempotency key or deduplication mechanism per contract is needed.

### 18.6. Transactions

If a function performs multiple data operations, transaction boundaries, rollbacks, and failure behavior must be defined. Multiple consecutive calls should not be assumed to automatically belong to the same transaction.

## 19. Permissions and Limits on Function Calls

### 19.1. Function Whitelisting

A DSL should not automatically allow calling every accessible method in the host language. The runtime should provide a whitelist of allowed functions tailored to the DSL's purpose.

### 19.2. Capabilities

A function can require capabilities such as `DatabaseRead`, `NetworkCall`, or `SendEmail`. The execution context grants only required capabilities.

### 19.3. Runtime Permission Checks

The compiler can verify that a function is registered, while user permissions and system state must be verified when the action executes.

### 19.4. Cost Limits

A function can run for a long time, recurse deeply, or process huge collections. The runtime can limit:

- Execution duration.
- Number of function calls.
- Recursion depth.
- Memory.
- Number of processed elements.
- Number of service calls.

### 19.5. Do Not Invoke Arbitrary Implementations

If functions are supplied by plugins, the registry must check source and version. Arbitrary implementations should not be loaded or run simply because a function name appears in the DSL.

## 20. Execution Performance of Functions and Operations

### 20.1. Call Overhead

A function call may require lookup, frame creation, parameter passing, and result handling. The runtime can optimize small or frequent calls while preserving semantics.

### 20.2. Inlining

Inlining replaces a function call with the function body at the call site when appropriate:

~~~text
function square(x) = x * x
let result = square(5)
~~~

The compiler can turn this into direct multiplication. Inlining can reduce overhead but increases code size and is not always beneficial.

### 20.3. Memoization

For pure functions with stable inputs, the runtime can cache results:

~~~text
memoize calculateTaxTable
~~~

The cache key must include every input affecting the result. Functions depending on clocks, permissions, mutable data, or side effects should not be memoized without explicit invalidation policies.

### 20.4. Vectorization

Some data DSLs can apply operations over entire collections or data columns:

~~~text
orders.total * 1.08
~~~

Instead of calling a function per element, the backend can generate vectorized calculations or SQL expressions. Null semantics, overflow, and ordering must still be preserved.

### 20.5. Lazy Collection Evaluation

Lazy sequences compute elements only when needed. This can reduce memory usage, though it changes when side effects and errors appear. The DSL must specify this clearly.

### 20.6. Measure Before Optimizing

Do not assume every function call is expensive. Measure execution time and call counts on realistic workloads before choosing inlining, caching, or batching.

## 21. Diagnostics Related to Functions and Operations

### 21.1. Function Not Found Errors

The runtime or compiler cannot locate a function by name in the current scope. Diagnostics must indicate the name, module, or registry being searched.

### 21.2. No Matching Overload

The name exists, but no signature accepts the supplied arguments. Messages should state expected and actual types.

### 21.3. Argument Count Mismatch

Diagnostics should state the required parameter count and supplied argument count, while distinguishing optional parameters.

### 21.4. Return Type Mismatch

A call may return `Optional<Money>` while the usage site expects `Money`. Messages should explain how to unwrap or handle absent values.

### 21.5. Unsupported Operator

If a type does not define an operation, diagnostics should state the operator and the type of each operand.

### 21.6. Runtime Evaluation Errors

Division by zero or out-of-bounds index access may only be caught at runtime if values are dynamic. Runtime diagnostics should include source locations or source maps.

### 21.7. Stable Error Codes

Some illustrative codes:

| Code | Meaning |
|---|---|
| `FUNC_NOT_FOUND` | Function not found |
| `FUNC_NO_MATCHING_OVERLOAD` | No matching signature |
| `FUNC_ARGUMENT_COUNT` | Wrong number of arguments |
| `FUNC_ARGUMENT_TYPE` | Incompatible argument type |
| `FUNC_RETURN_TYPE` | Incompatible return type |
| `FUNC_PERMISSION_DENIED` | No permission to call function |
| `OPERATOR_NOT_DEFINED` | Operator not defined for types |
| `OPERATOR_DIVIDE_BY_ZERO` | Division by zero |
| `OPERATOR_OVERFLOW` | Numeric overflow |
| `OPERATOR_INDEX_OUT_OF_RANGE` | Index out of range |
| `OPERATOR_UNIT_MISMATCH` | Incompatible units |

Error codes help IDEs, CLIs, and logging systems categorize issues without parsing message text.

## 22. Testing Functions and Operations

### 22.1. Function Unit Tests

Each function needs tests for normal, boundary, and invalid inputs. For pure functions, input-output relationships can be verified directly.

### 22.2. Testing Signatures and Argument Binding

Test:

- Positional arguments.
- Named arguments.
- Default parameters.
- Optional parameters.
- Wrong counts and wrong types.
- Overloads.

### 22.3. Testing Evaluation Order

Use functions with logging or counters to verify argument evaluation order and short-circuiting match the specification.

### 22.4. Testing Truth Tables

If the DSL has three-valued Booleans, test all combinations of AND, OR, and NOT with `true`, `false`, and `unknown`.

### 22.5. Testing Arithmetic and Units

Test overflow, division by zero, rounding, currencies, scale, and dimensional unit operations.

### 22.6. Testing Side Effects

Verify that functions writing data, sending messages, or calling APIs execute the exact number of times and in the exact order expected.

### 22.7. Testing Interpreter and Backend

If a DSL has multiple execution paths, the same program and context should yield equivalent results per contract. Differential testing can detect discrepancies between interpreter and generated code.

### 22.8. Testing Errors and Source Mapping

Verify runtime errors map back to the exact call or operator in the DSL, accompanied by sufficient diagnostic info for investigation.

## 23. Comprehensive Example: Order Pricing Calculation

Suppose a DSL supports types `Money`, `Decimal`, `Order`, and `Customer`. Functions:

~~~text
function subtotal(order: Order): Money
function discountRate(customer: Customer): Decimal
function shippingFee(order: Order): Money
function calculateTotal(order: Order, customer: Customer): Money
~~~

Definition:

~~~text
function calculateTotal(order: Order, customer: Customer): Money {
    let base = subtotal(order)
    let rate = discountRate(customer)
    let discount = base * rate
    let shipping = shippingFee(order)
    return base - discount + shipping
}
~~~

### 23.1. Analyzing the Call

When running `calculateTotal`, the runtime:

1. Evaluates `order` and `customer`.
2. Binds both values to parameters.
3. Calls `subtotal` and receives `Money`.
4. Calls `discountRate` and receives `Decimal`.
5. Multiplies `base` by `rate` to compute `discount`.
6. Calls `shippingFee` and receives `Money`.
7. Computes `base` minus `discount` plus `shipping`.
8. Returns `Money` to the caller.

### 23.2. Type Checking

Multiplying `Money` by `Decimal` must be defined to return `Money`. Subtracting and adding `Money` require matching currencies. If currencies differ, the runtime or type checker must require an explicit conversion.

### 23.3. Side Effects

If `subtotal` only reads data and `discountRate` is pure, they can have predictable semantics. If `shippingFee` calls a shipping service, it can suffer network errors or depend on external state.

### 23.4. Domain Errors

If `rate` exceeds 1 when policy caps discounts at 100%, validation must detect it. If `rate` comes from dynamic configuration, the check must run at runtime.

### 23.5. Reproducing Results

To reproduce the computation, the context needs to retain order data, customer data, currency, timestamp, and any external info influencing the result.

## 24. Common Mistakes

### 24.1. Failing to Specify Evaluation Order

Two implementations may evaluate arguments in different orders and produce differing behavior when side effects exist. Order must be part of the DSL specification.

### 24.2. Treating Every Function as Pure

Functions calling a database or sending email cannot be optimized like pure computations. Effect metadata or explicit contracts are required.

### 24.3. Overloading Operators Arbitrarily

When `+` or `==` carries unexpected meanings, programs become hard to read. Use named functions for complex domain actions.

### 24.4. Confusing Optional and Errors

Not finding data can be a valid result; a service error is a different situation. Return types should represent this clearly.

### 24.5. Placing Actions Inside Logical Expressions

Short-circuiting may cause the action not to be called. Mandatory actions should be written as separate statements.

### 24.6. Failing to Bound Recursion and Loops

Recursive functions or processing large collections can exhaust resources. The runtime needs appropriate limits.

### 24.7. Relying on a Generic Numeric Type for Every Unit

`Decimal` does not distinguish money, percentages, distances, and durations. Domain types or unit metadata help avoid invalid operations.

### 24.8. Divergence Between Interpreter and Backend

If the interpreter uses short-circuiting while the backend evaluates eagerly, the same program can behave differently. A shared semantic contract and equivalence testing are necessary.

## 25. Process for Designing Functions and Operations

A process can include:

1. Identify domain operations to provide.
2. Design function names and signatures.
3. Choose parameter and return types.
4. Define required, optional, and default parameters.
5. Specify evaluation order and argument passing.
6. Classify pure functions, functions with side effects, and required capabilities.
7. Define operators, precedence, and associativity.
8. Specify type conversions, nulls, units, and math errors.
9. Register built-in or external providers.
10. Design diagnostics, timeouts, retries, and error handling.
11. Test calls, operators, side effects, and backends.
12. Version APIs and track runtime compatibility.

## 26. Self-Assessment Questions

1. Distinguish function declaration, function signature, and function call.
2. How do parameters differ from arguments?
3. What steps does the runtime perform when invoking a function?
4. Why must argument evaluation order be specified?
5. How do pure functions differ from functions with side effects?
6. How does short-circuiting work for AND and OR?
7. How do precedence and associativity affect expression interpretation?
8. When is operator overloading useful and when should named functions be used?
9. How does `Optional` differ from `Result`?
10. What does the runtime need to control when executing async functions?
11. Why should `Money` and `Distance` not simply be treated as `Decimal`?
12. How can you ensure an interpreter and a backend execute identical semantics?

## Conclusion

Functions and operations define how a DSL performs computations and actions. Function signatures describe parameters, types, and results; the runtime evaluates arguments, binds parameters, runs the body, and returns results. Operations combine operands according to defined type rules, precedence, associativity, and evaluation order.

A reliable DSL must distinguish pure functions from functions with side effects, clearly specify short-circuiting, conversions, nulls, units, math errors, and asynchronous behavior. Domain functions and operators need understandable contracts, controlled invocation permissions, and diagnostics traceable back to source. When interpreters, optimizers, and backends adhere to the same semantics, DSL programs yield consistent results, are easier to test, and integrate more safely with real-world systems.

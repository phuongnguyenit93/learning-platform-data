# Semantic Errors in a DSL

A program in a Domain-Specific Language (DSL) may conform to all lexical and syntactic rules yet still lack valid meaning. For instance, an expression might add a date to a customer name, call a function with the wrong number of parameters, reference a non-existent property on a data type, or declare a rule that violates a business domain constraint.

Such issues belong to **semantic errors**. They occur when the program structure has been parsed, yet the meaning of that structure violates the rules of the language, type system, or problem domain. Semantic errors may be detected before execution, during compilation, or only at runtime, depending on what information the system has available at each stage.

Diagnosing semantic errors helps users understand why a formally well-structured construct cannot be accepted or executed properly. A good DSL compiler needs to distinguish semantic errors from syntax errors, classify their causes, attach them to source locations, and avoid emitting many cascading errors from a single root issue.

## 1. What is a semantic error?

### 1.1. Valid syntax does not mean a valid program

Consider the expression:

~~~text
customer.total + "free shipping"
~~~

The parser can recognize this expression as an addition between two operands. Its syntax is valid if the grammar allows addition expressions. However, if `customer.total` has type `Money` and the string has type `String`, addition may be undefined.

The parser only confirms that tokens combine according to the grammar. The semantic analyzer determines whether the expression makes sense under type and domain rules.

Another example:

~~~text
rule Discount {
    when order.total > 1000000
    then applyDiscount(150)
}
~~~

This DSL snippet can parse successfully. Yet if `applyDiscount` only accepts a rate from 0 to 100, the value `150` violates a domain constraint. This is a semantic error or static validation error depending on how the DSL defines values and check timing.

### 1.2. Program semantics

*Semantics* describes the meaning and behavior of DSL constructs. It answers questions such as:

- What type of value does an expression produce?
- Is an operation allowed for those types?
- Which declaration does a referenced name refer to?
- Does the called function exist and receive the right arguments?
- Does the rule satisfy domain conditions?
- Is the value within allowed bounds?
- Can the action be performed in the current context?
- Can the program execute under the existing data model and permissions?

Semantics can be defined through typing rules, expression evaluation rules, API contracts, domain invariants, and execution policies.

### 1.3. Semantic errors are not limited to type errors

Type errors are an important category of semantic errors, but not the entirety. The following can also be semantic errors:

- Using a variable before it is initialized.
- Calling a function with the wrong number or types of arguments.
- Returning a value incompatible with the return type.
- Declaring two elements that violate a uniqueness rule.
- Creating a date range whose end date precedes its start date.
- Applying an action disallowed in the current state.
- Violating business constraints such as an out-of-bounds discount rate.
- Using a non-Boolean expression in a condition position.
- Referencing an element that does not exist in the defined data model.

### 1.4. Static semantics and dynamic semantics

Semantic checks can be divided into two broad groups:

| Group | Check timing | Example |
|---|---|---|
| Static semantics | Before execution, when sufficient info is available | Incompatible operand types in addition |
| Dynamic semantics | At runtime, depending on live data or environment | Insufficient account balance for payment |

The boundary between the two groups depends on DSL design. If a value is constant at compile time, the system can check it statically. If the value is only available from live data, checking may have to happen at runtime.

## 2. Distinguishing lexical, syntax, name resolution, type, and domain semantic errors

Different DSL processing phases typically produce different error categories. Proper classification helps diagnostics point to the root cause instead of using a generic message.

| Error category | Question the system must answer | Example |
|---|---|---|
| Lexical | Do characters form valid tokens? | Unclosed string quote |
| Syntax | Are tokens arranged per the grammar? | Missing `then` keyword or closing brace |
| Name resolution | Does a referenced name point to a valid declaration? | Undeclared variable `taxRate` |
| Type | Are values and operations type-compatible? | Adding `Money` and `Customer` |
| Domain semantics | Does the construct satisfy business rules? | Discount rate of 150% when limit is 100% |
| Execution | Can the action complete in the live environment? | Payment service unresponsive |

Categories can be related. For example, if a name fails to resolve, the type checker cannot know the expression's type. In that case, the name error is the root cause; any subsequent type error may merely be a consequence.

### 2.1. Example of valid syntax but invalid semantics

~~~text
let deliveryDate: Date = customer.name
~~~

Suppose `customer.name` has type `String`. Variable declaration syntax may be valid, and both `customer` and `name` resolve, yet a `String` value cannot be assigned to `Date` unless the DSL has an appropriate conversion. This is a type compatibility error.

### 2.2. Example of valid type but domain violation

~~~text
let discountRate: Decimal = 1.75
~~~

`Decimal` is a valid type, yet if the domain specifies that discount rates lie between 0 and 1, `1.75` violates the constraint. This is neither a syntax error nor necessarily a basic type error; it is a domain constraint error.

### 2.3. Example valid at compile time but failing at runtime

~~~text
when account.balance >= payment.amount
then transfer(payment.amount)
~~~

If the balance changes between the check and the transfer, the action can still fail. This is an execution and data-consistency issue that cannot always be caught by static checking.

## 3. Phases of semantic analysis

A DSL pipeline typically separates parsing from determining meaning. A general flow:

~~~mermaid
flowchart TD
    A["DSL Source"] --> B["Lexer"]
    B --> C["Parser"]
    C --> D["AST"]
    D --> E["Build symbols and scopes"]
    E --> F["Name resolution"]
    F --> G["Type checking"]
    G --> H["Domain constraint checking"]
    H --> I["IR or checked model"]
    I --> J["Execution or code generation"]
    B -.-> K["Diagnostic"]
    C -.-> K
    F -.-> K
    G -.-> K
    H -.-> K
    J -.-> K
~~~

This is one common organization. Small DSLs may merge some steps; large DSLs may split them into multiple distinct passes.

### 3.1. Building the declaration model

After the parser builds an AST, the compiler collects declarations of types, variables, functions, modules, and rules. These are placed in a symbol table or equivalent model.

The goal is to gather enough information to resolve references and verify relationships among elements.

### 3.2. Name resolution

The resolver finds the target corresponding to each name. If not found, ambiguous, or inaccessible, the compiler emits a diagnostic and may create an error symbol to continue.

### 3.3. Type checking

The type checker determines expression types and checks whether operations, calls, assignments, and return values are valid.

### 3.4. Domain constraint checking

The semantic analyzer can check domain-specific conditions such as amount limits, workflow state transitions, inter-field relationships, date-range validity, or authorization to apply an action.

### 3.5. Producing the checked model

Once required checks succeed, the compiler can produce an IR or semantically validated model. The backend and runtime use this structure for code generation or execution.

The backend should not have to re-interpret basic semantic rules that earlier passes could already verify.

## 4. Data type errors

### 4.1. Type-incompatible operations

Each operator has permitted operand types. Examples:

| Operator | Commonly supported types | Invalid example |
|---|---|---|
| Numeric addition | `Integer`, `Decimal`, or compatible numeric types | `10 + Customer` |
| Date comparison | `Date` with `Date` | `Date > Money` |
| Logical AND | `Boolean` with `Boolean` | `true and "yes"` |
| String concatenation | `String` with explicitly converted types | `String + Payment` |
| Index access | Collection and valid index type | `Date[2]` |

A DSL may define operations differently from general-purpose languages. For instance, adding two `Money` values may be valid only when they share the same currency.

### 4.2. Type mismatch in assignment

~~~text
let customerCount: Integer = "twenty"
~~~

Without an explicit conversion, assigning a `String` to an `Integer` is invalid.

The diagnostic should state:

- Target type required by the declaration.
- Actual type of the expression.
- Location of the incompatible expression.
- Supported explicit conversion, if one exists.

### 4.3. Function parameter type mismatch

~~~text
function applyDiscount(rate: Decimal, order: Order)

applyDiscount(order, 0.10)
~~~

The function name is found and the argument count is right, yet the type order is wrong. The diagnostic should indicate the parameter position and corresponding expected type.

### 4.4. Return type mismatch

~~~text
function calculateTotal(order: Order): Money {
    return order.customer
}
~~~

If `order.customer` has type `Customer`, the returned value is incompatible with `Money`.

### 4.5. Uninferable type

A generic or empty expression may not provide enough information to determine its type.

~~~text
let empty = []
~~~

If the DSL has no default empty-list type and no target context, the compiler may require an explicit type annotation:

~~~text
let empty: List<Customer> = []
~~~

It should not pick an arbitrary type if doing so alters downstream behavior.

### 4.6. Nullable types and absent values

If a field may lack a value, the type system should represent that explicitly, such as `Optional<T>` or a nullable type.

~~~text
let email: Optional<String> = customer.email
sendEmail(email)
~~~

If `sendEmail` requires a `String`, passing `Optional<String>` directly is invalid. The user must check presence or supply a fallback value.

### 4.7. Null and comparison rules

The DSL must define how null is handled:

- Is there a separate `Null` type?
- Is assigning `null` permitted for every type?
- Does null comparison use regular equality or a dedicated operator?
- Do operations on null produce an error, null, or a special Boolean result?

If rules are unclear, the same expression may be interpreted differently by the parser, type checker, and runtime.

## 5. Type conversion errors

### 5.1. Implicit and explicit conversions

Some type systems allow implicit conversions between compatible types, such as `Integer` to `Decimal`. Other conversions must be written explicitly:

~~~text
let amount: Money = parseMoney(input)
~~~

Implicit conversions make syntax concise but can hide data loss or alter meaning. A DSL should restrict permitted conversions and document them.

### 5.2. Loss of precision

~~~text
let whole: Integer = decimalValue
~~~

If `decimalValue` is `12.8`, converting to `Integer` may round or truncate the fractional part. The system must specify behavior and require explicit conversion when information loss is possible.

### 5.3. Undefined conversions

Not all types can convert to one another. For example, a `Customer` cannot automatically become `Money`. Diagnostics should avoid suggesting casts merely to make an expression compile.

### 5.4. User-defined conversions

A DSL may allow registering converters:

~~~text
converter String to Money using parseMoney
~~~

When multiple converters match equally well, converter selection can be ambiguous. The semantic analyzer needs precedence rules or must require the user to specify the converter.

### 5.5. Fallible conversions

Parsing a string into a number can fail when data is malformed. If input is only known at runtime, the conversion result should represent possible failure, such as `Result<Integer, ParseError>`, instead of assuming success.

## 6. Function call and operator errors

### 6.1. Argument count

~~~text
function calculateTax(amount: Money, region: Region): Money

calculateTax(order.total)
~~~

The call is missing the `region` argument. This is a signature error detectable after name resolution.

### 6.2. Parameter names and named arguments

If the DSL supports named arguments:

~~~text
calculateTax(amount = order.total, country = "VN")
~~~

the parameter name `country` must exist in the signature. If the function only declares `region`, `country` is an invalid argument name.

### 6.3. No matching overload

A function name may have multiple signatures. The semantic analyzer must choose an overload based on argument types and conversion rules. If no signature matches, the diagnostic should list supported signatures.

### 6.4. Ambiguous overload

If two overloads both match the same arguments equally, the system needs a unique tie-breaking rule or must report an ambiguity error. It should not rely on declaration order unless that order is part of the DSL contract.

### 6.5. Undefined operator for type

~~~text
customerA + customerB
~~~

If `Customer` does not define addition, the expression is invalid. If the DSL permits operator overloading, the semantic analyzer must determine which function the operator maps to and validate its signature.

## 7. Declaration and control-flow errors

### 7.1. Uninitialized variable

~~~text
let total: Money
if order.isPaid {
    total = order.total
}
applyDiscount(total)
~~~

If the conditional branch does not execute, `total` has no value. Dataflow analysis can detect that the variable is not assigned along all paths before use.

### 7.2. Duplicate or invalid declarations

A DSL may require unique names within a scope, or require a kind of declaration to appear only once. Violating those rules is a semantic error of the declaration environment.

### 7.3. Missing or mismatched return

~~~text
function getCustomer(id: CustomerId): Customer {
    if id.isValid {
        return database.findCustomer(id)
    }
}
~~~

If the function must return `Customer` on every path, the invalid-`id` branch lacks a return value. The compiler may require returning `Optional<Customer>`, throwing an error, or handling the remaining branch per DSL rules.

### 7.4. Return type incompatible with function

~~~text
function isEligible(customer: Customer): Boolean {
    return customer.name
}
~~~

If `customer.name` has type `String`, the return value does not match `Boolean`.

### 7.5. Break or continue outside a loop

If the DSL has loops, `break` and `continue` are only valid in defined contexts. Using them outside a loop can be a semantic error even when the parser recognizes the keywords properly.

### 7.6. Unreachable code

~~~text
return result
applyDiscount(0.10)
~~~

If `return` terminates the function, the following statement cannot execute. A DSL may emit a warning about unreachable code. Depending on policy, a warning does not necessarily fail the program.

### 7.7. Non-Boolean condition

~~~text
if order.total {
    applyDiscount(0.10)
}
~~~

If the condition requires `Boolean` but `order.total` is `Money`, the expression is invalid. The DSL should require an explicit comparison.

## 8. Business domain constraints

### 8.1. Difference between primitive types and domain types

A `Decimal` can represent many numbers, yet not every number is valid as a discount rate. `Money` can represent an amount, yet negative values may be invalid for certain operations.

Domain constraints add conditions on values or relationships among multiple values.

### 8.2. Value domains

Examples:

~~~text
discountRate: Decimal between 0 and 1
quantity: Integer greater than 0
age: Integer between 0 and 130
~~~

If a constant value falls outside the domain, the compiler can catch it immediately. If the value is loaded from runtime data, a validator or the runtime must check it before executing actions.

### 8.3. Inter-field invariants

A date range requires an end date no earlier than its start date:

~~~text
type DateRange {
    start: Date
    end: Date
    invariant end >= start
}
~~~

Both fields may have valid `Date` types while the object still violates the invariant if `end` is less than `start`.

### 8.4. State-dependent constraints

An action may only be valid in certain states:

~~~text
when order.status is PAID
then ship(order)
~~~

If `ship` is only allowed when an order is paid, the compiler can check it when the state is constant or statically constrained. If the state comes from live data, the runtime must verify it before executing.

### 8.5. Business authorization constraints

A workflow DSL might stipulate that only a user with role `MANAGER` may approve orders above a threshold. If roles are derived from static configuration, part of the check can be done upfront. If it depends on the logged-in user, the check must happen at execution time based on verified identity.

### 8.6. Unit constraints

Two numeric values can still be incompatible if their units differ:

~~~text
distance: 10 km
duration: 30 minutes
~~~

`distance` cannot be added to `duration`. Some operations produce new unit types, such as `distance` divided by `duration` yielding speed. A DSL can use dimensional analysis to catch unit mismatches before execution.

### 8.7. Currency

`Money` typically pairs an amount with a currency code. Adding `100 VND` to `10 USD` should not be permitted without an explicit exchange-rate conversion rule.

If currency conversion depends on transaction-time rates, conversion may require runtime data and a defined rate source.

## 9. Date/time and interval errors

### 9.1. Invalid date

A date literal may be syntactically valid yet non-existent:

~~~text
date = 2026-02-30
~~~

If the DSL knows the Gregorian calendar and checks literals statically, it can report an invalid date during analysis.

### 9.2. Time zones

A timestamp without a time zone can be ambiguous across environments. The DSL needs to specify which time zone naive datetimes use or require the user to provide an offset.

### 9.3. Reversed interval

~~~text
between 2026-12-01 and 2026-11-01
~~~

If the DSL requires the start point to be no later than the end point, this is a domain constraint error.

### 9.4. Relative time

The expression `last 30 days` depends on the evaluation timestamp and time zone. It is not necessarily an error, but the compiler must treat it as a dynamic expression and avoid evaluating it as a constant unless a clock or time context is provided.

### 9.5. Daylight saving time and non-existent local times

A local time may not exist or may occur twice during daylight saving transitions. If the DSL supports local times, it must define how these cases are handled and emit diagnostics or require an explicit policy.

## 10. Constants and statically evaluable expressions

### 10.1. Constant expressions

A constant expression depends only on values known at compile time:

~~~text
let maxRetries = 2 + 3
~~~

The compiler can compute `5`. This process is called constant folding.

### 10.2. Detecting errors during constant evaluation

~~~text
let invalid = 10 / 0
~~~

If the DSL defines division by zero as an error and both operands are constants, the compiler can report the error prior to execution.

### 10.3. Avoid over-evaluating

~~~text
let result = 10 / runtimeValue
~~~

If `runtimeValue` is unknown, the compiler cannot conclude the division will fail. It can insert a runtime check or require error handling depending on DSL semantics.

### 10.4. Overflow and precision

A constant expression may exceed a numeric type's range. The compiler must define whether overflow is an error, saturating, or modular arithmetic. For `Decimal` types used for money, clear scale and rounding rules are necessary.

### 10.5. Impure computations

Functions with side effects should not be evaluated at compile time merely because arguments look constant. Constant evaluation should be restricted to pure, explicitly permitted operations.

## 11. Errors in conditional and logical expressions

### 11.1. Combining non-Boolean values

~~~text
when customer.age and order.isPaid
~~~

If `age` is `Integer`, the `and` expression is invalid when the operator requires `Boolean` on both sides.

### 11.2. Negation

~~~text
not order.total
~~~

If `total` is `Money`, the `not` operator cannot apply unless the DSL defines truthiness rules. For business DSLs, requiring explicit Booleans is usually easier to understand.

### 11.3. Comparing incompatible types

~~~text
customer.birthDate > order.total
~~~

`Date` and `Money` have no valid comparison relation. The diagnostic should name both types and the offending operator.

### 11.4. Null comparisons

With nullable values, ordinary comparisons may not yield a standard two-valued Boolean. The DSL must specify null propagation, three-valued logic, or require checking for null first.

### 11.5. Tautological or unsatisfiable conditions

A constant condition may be detected:

~~~text
when true
then applyDiscount(0.10)
~~~

This is not necessarily an error. However, the compiler can warn that the condition is always true, causing the rule to fire every time. Warnings should reflect risk or anomalies rather than automatically treating every constant condition as an error.

## 12. Errors in rule and workflow models

### 12.1. Rule missing required components

A rule may require at least one condition and one action. If the AST lets the parser build a rule missing needed parts due to optional syntax, semantic validation can detect the incomplete construct.

### 12.2. Action inappropriate for context

An action like `refund` may only be valid after `payment` succeeds. If a workflow declares `refund` in a pre-payment state, that is a model error or state-constraint error.

### 12.3. Unreachable state

A workflow may contain a state with no incoming transitions. This can be a warning or error depending on DSL requirements. The semantic analyzer can use a state graph to check reachability.

### 12.4. State with no exit path

A state may create an infinite loop or lack a terminating transition. If the DSL requires every workflow to have a completion path, the system can report an error.

### 12.5. Conflicting transition conditions

Two transitions from the same state may have conditions that can never be simultaneously true or can both be true without priority rules. The former can prevent a branch from ever executing; the latter can introduce nondeterminism.

### 12.6. Duplicate or conflicting actions

A rule may apply two incompatible actions, such as both locking and unlocking the same account in the same step without defined ordering. Semantic validation can catch some conflicts based on action contracts.

## 13. Data- and environment-dependent runtime errors

### 13.1. Live data violates assumptions

A program may pass static checks yet live data is missing fields, malformed, or out of range.

~~~text
let age = customer.age
when age >= 18
then allowPurchase()
~~~

If `customer.age` is null or input data lacks `age`, the runtime must handle it according to null and data validation policies.

### 13.2. Missing resources

A data source name may be valid per the schema, yet the actual table or file was deleted. This is a runtime environment or resource error unless the compiler can query authoritative metadata during checking.

### 13.3. Changed permissions

A user may have permissions at compile time yet lose them before execution. The runtime must verify permissions when actions execute, especially for sensitive operations.

### 13.4. External service failures

Calls to APIs, databases, or payment services can fail due to timeouts, network errors, or rejections. These do not necessarily mean the DSL has invalid semantics, but they are execution errors that must be represented and diagnosed.

### 13.5. Distinguishing program errors from data errors

If the DSL requires field `total` to be `Money` yet an input record contains a `String`, the error may belong to data validation. If the program tries to add `Money` to `Customer`, the error belongs to the program. Separating the two sources helps identify where fixes are needed.

## 14. Designing diagnostics for semantic errors

### 14.1. Structure of a diagnostic

A useful diagnostic typically contains:

- Stable error code.
- Severity level: error, warning, or information.
- Short, clear message.
- Primary source location.
- Related locations if applicable.
- Expected type and actual type if type-related.
- Fix suggestions or related documentation.

Example conceptual structure:

~~~text
Diagnostic {
    code: "SEM_TYPE_MISMATCH"
    severity: Error
    message: "Cannot assign String to variable of type Date"
    primarySpan: source:8:24-8:36
    related: []
    expectedType: Date
    actualType: String
}
~~~

### 14.2. State expected and actual clearly

Saying "type error" is not helpful enough. Users need to know what type was required and what type was actually inferred.

Example:

~~~text
Cannot pass order.customer to parameter orderId.
Expected type: OrderId
Actual type: Customer
~~~

### 14.3. Attach errors to the offending operator or expression

For the expression:

~~~text
order.total + customer
~~~

the error span can be the `+` operator or the `customer` operand depending on policy. Diagnostics should pick the span that helps the user see which operation is undefined.

### 14.4. Multi-location diagnostics

An error may involve two or more places:

- Type declaration and usage site.
- Function parameter and passed argument.
- Two fields violating an invariant.
- Two conditional branches returning different types.

The diagnostic should indicate a primary location and related locations rather than concatenating everything into one long message.

### 14.5. Stable error codes

Illustrative codes:

| Code | Meaning |
|---|---|
| `SEM_TYPE_MISMATCH` | Actual type incompatible with expected type |
| `SEM_INVALID_OPERATOR` | Operator undefined for operands |
| `SEM_ARGUMENT_COUNT` | Wrong number of arguments |
| `SEM_RETURN_MISMATCH` | Return type mismatch |
| `SEM_UNINITIALIZED_VALUE` | Variable used without assignment on all paths |
| `SEM_UNREACHABLE_CODE` | Code cannot be executed |
| `SEM_DOMAIN_CONSTRAINT` | Domain constraint violation |
| `SEM_INVALID_RANGE` | Invalid value or time range |
| `SEM_UNIT_MISMATCH` | Incompatible measurement units |
| `SEM_CONSTANT_EVALUATION` | Error evaluating constant expression |
| `SEM_INVALID_STATE_TRANSITION` | Invalid state transition |

Error codes should be independent of wording and display language so IDEs, CLIs, and CI can handle them reliably.

### 14.6. Distinguishing errors and warnings

Not every anomaly makes a program unexecutable.

| Severity | Typical usage |
|---|---|
| Error | Program cannot be accepted or executed safely |
| Warning | Valid construct showing signs of anomaly or risk |
| Information | Hint or information helping understand the program |

For example, an unused variable can be a warning; assigning a `String` to `Date` is usually an error. Exact policy depends on the DSL and deployment environment.

## 15. Recovery and avoiding cascading errors

### 15.1. Root errors and secondary errors

An error early in an expression can deprive later checks of needed information. For example, if `customer` fails to resolve, the system cannot know the type of `customer.address`.

Do not keep emitting a cascade of type errors for every sub-component if they all stem from the same unknown name.

### 15.2. Error type

The compiler can use a special error type to mark expressions that already failed. Later checks recognize this type and avoid emitting duplicate diagnostics.

~~~text
unknownCustomer.address + 10
~~~

If `unknownCustomer` does not exist, the resolver emits one name error. Later passes can assign `ErrorType` to the expression and continue analyzing independent sections.

### 15.3. Continuing to check independent parts

~~~text
let first = 10 + "text"
let second = customer.total
let third = 20 + 30
~~~

The compiler can report a type error on `first`, a name or property error on `second`, and still determine that `third` has a valid type.

### 15.4. Limiting error counts

A program can generate thousands of diagnostics from a single root error or malformed data. The compiler should set reasonable bounds, group repeated errors, and halt a pass when insufficient information remains to proceed safely.

### 15.5. Do not mask root errors

Recovery should not turn a real error into a false success. The IR may retain error nodes to continue analysis, yet the backend must not execute a program with severe semantic errors unless an explicitly defined mode allows it.

## 16. Dataflow and state analysis

### 16.1. Definite assignment

Definite assignment analysis checks whether a variable is assigned a value on every path before being read.

~~~text
let result: Money
if condition {
    result = order.total
}
return result
~~~

If `condition` may be false, `result` has an unassigned path. The semantic analyzer can report an error.

### 16.2. Branch analysis

If both branches assign:

~~~text
let result: Money
if condition {
    result = order.total
} else {
    result = Money.zero()
}
return result
~~~

then the variable is assigned along all paths under a simple control-flow model.

### 16.3. Nullability analysis

A variable may be assigned null on one branch and a concrete value on another. The type checker can track nullability states to warn on unchecked accesses.

### 16.4. Workflow state analysis

For workflow DSLs, current states can be modeled as graph nodes. The semantic analyzer checks transitions, terminal states, and unreachable branches.

### 16.5. Flow analysis does not prove every behavior

Static analysis usually uses approximate models. It may warn conservatively or miss environment-dependent bugs. Diagnostics should convey an appropriate level of certainty, avoiding claiming a program is definitely broken when only a potential risk was detected.

## 17. Checking domain constraints and validation

### 17.1. Static validation

If a value is known ahead of time:

~~~text
discountRate = 1.5
~~~

and the DSL restricts rates to between 0 and 1, the compiler can detect it immediately.

### 17.2. Runtime validation

If a value comes from input:

~~~text
discountRate = request.discountRate
~~~

the actual data must be checked before applying it. A schema can describe limits while the runtime validates received values.

### 17.3. Object invariants

A domain object can have invariants:

~~~text
type Transfer {
    source: Account
    destination: Account
    amount: Money

    invariant source.id != destination.id
    invariant amount > Money.zero()
}
~~~

Both accounts must differ and the amount must be positive. An object can have valid field types everywhere yet still violate an overall invariant.

### 17.4. Invariants involving external data

A rule may require a customer to exist or an account to be active. If that data lives in another system, the compiler may be unable to verify it at compile time. The runtime must query or validate against an authoritative data source.

### 17.5. Distinguishing validation from authorization

Validation verifies whether data or structure meets rules. Authorization verifies whether a principal has permission to perform an action. A DSL may describe both, yet permission checks must rely on authoritative identities and policies at the appropriate time.

## 18. Diagnostics in IDEs, CLIs, and language servers

### 18.1. Editor display

An IDE can underline offending expressions, display expected and actual types on hover, and offer quick fixes.

### 18.2. Justified quick fixes

For example, if a DSL has a single safe conversion, the IDE can propose inserting an explicit conversion. If multiple conversions exist or editing risks data loss, the IDE should display options and explain them rather than changing code automatically.

### 18.3. Navigating to type definitions

When reporting incompatible types, the IDE can link to the type declaration or function signature. This helps users inspect the contract the expression must satisfy.

### 18.4. Machine-readable diagnostics

A tool can output a JSON structure:

~~~json
{
  "code": "SEM_TYPE_MISMATCH",
  "severity": "error",
  "message": "Cannot assign String to Date",
  "range": {
    "start": { "line": 7, "character": 22 },
    "end": { "line": 7, "character": 35 }
  },
  "expectedType": "Date",
  "actualType": "String"
}
~~~

This format is illustrative. If the tool integrates the Language Server Protocol, it can map the fields to the protocol's `Diagnostic` structure.

### 18.5. Diagnostics in CI

CI can collect diagnostics by code, severity, file, and position. Certain warnings can be configured as errors in release pipelines. However, CI policy should not alter the underlying language semantics.

## 19. Designing user-oriented error messages

### 19.1. Avoid overly technical messages

Messages like "No applicable method found" or "Type inference failed" can be helpful for compiler authors yet insufficient for DSL users.

State the domain operation being performed and the condition not met.

### 19.2. State expected and actual types

Example:

~~~text
Parameter amount of calculateTax expects Money,
but expression order.quantity has type Integer.
~~~

### 19.3. State specific constraints

~~~text
Value of discountRate is 1.25.
Allowed range: from 0 to 1.
~~~

This message is better than "Invalid value" because the user sees the limit and the offending value.

### 19.4. Explain context-dependent errors

~~~text
Action refund is only allowed when payment.status is PAID.
Current status was determined to be PENDING.
~~~

If status can change at runtime, the message should indicate this is a runtime check or evaluation-time condition, avoiding asserting a static error without sufficient grounds.

### 19.5. Localization

Error codes should be stable, while messages can be translated. User-written type names, field names, and expressions should be preserved verbatim so users can cross-reference their source.

### 19.6. Locations and index units

If source contains Unicode, the compiler and editor must agree on offset calculations. One component might count UTF-8 bytes while another counts UTF-16 code units. Without proper conversion, error underlines can appear at the wrong offsets.

## 20. Semantic errors in DSLs with units of measurement

### 20.1. Numeric types alone are insufficient for meaning

A `Decimal` value may represent money, percentages, weights, or ratios. If a DSL only uses generic numeric types, many domain-invalid operations can still pass type checking.

### 20.2. Dimensional checking

Units can be attached to types:

~~~text
Distance
Duration
Speed
~~~

Valid operations can be described:

~~~text
Distance / Duration -> Speed
Speed * Duration -> Distance
~~~

Adding `Distance` to `Duration` is rejected because dimensions are incompatible.

### 20.3. Unit conversion

Converting `1 km` to `1000 m` can be a deterministic conversion. Converting `USD` to `VND` requires an exchange rate and reference timestamp. Both conversion kinds have distinct properties and require clear contracts.

### 20.4. Rounding and precision

When computing money or percentages, scale, rounding mode, and rounding timing must be specified. Two expressions with the same type but different rounding policies can produce different business results.

## 21. Semantic errors in query and data DSLs

### 21.1. Non-existent field in schema

A query may parse cleanly yet reference a field absent from the data schema:

~~~text
select customer.fullName from Customers
~~~

If the schema only has `firstName` and `lastName`, the system can report that `fullName` does not exist and suggest how to concatenate fields if the DSL supports it.

### 21.2. Incompatible comparison types

~~~text
where order.createdAt > 100
~~~

If `createdAt` is `Date`, comparing against `Integer` is invalid without a conversion rule.

### 21.3. Inapplicable aggregate function

~~~text
sum(customer.name)
~~~

If `sum` only accepts numeric types, passing a `String` is a type error. A good diagnostic points out that `sum` requires a numeric type and field `name` has type `String`.

### 21.4. Grouping and aggregation

A query may require every non-aggregated field to appear in the `group by` clause. This is a semantic constraint of query DSLs, even when every field exists and has a valid type.

### 21.5. Schema evolution

If a data schema is updated after a DSL was compiled, a previously valid reference can become invalid. The system must define when schema checks happen, how metadata is cached, and how stale schema versions are detected.

## 22. Testing semantic error diagnostics

### 22.1. Testing each error category

For every semantic rule, prepare valid and invalid examples. For example:

- Compatible and incompatible type assignments.
- Valid and invalid function signatures.
- Variables assigned on all paths vs. uninitialized.
- In-range and out-of-range values.
- Matching and mismatching unit operations.
- Workflows with and without terminal paths.

### 22.2. Testing source locations

Do not test only the error code. Confirm that the source span points accurately to the offending expression, operator, parameter, or literal.

### 22.3. Testing absence of cascading errors

With an unresolved name or an `ErrorType` expression, verify the compiler does not emit a flood of secondary diagnostics for every child node.

### 22.4. Testing multiple independent errors

A program may contain multiple independent errors. The compiler should detect them in the same analysis pass when possible.

### 22.5. Testing static and dynamic boundaries

Out-of-range constants should be caught statically if the DSL commits to checking them. Values known only at runtime must be checked at runtime. Do not emit static errors when information is insufficient.

### 22.6. Testing diagnostic stability

Error codes, severities, and data structures should remain stable across wording changes or message translations. This lets IDEs and CI rely on the machine-readable contract.

## 23. Common mistakes

### 23.1. Treating every post-parser error as a type error

Domain constraints, control flow, permissions, and states can also cause semantic errors. Classify according to actual cause.

### 23.2. Pushing all checks to runtime

Errors detectable statically should be reported early. Waiting until runtime means users may only discover errors when a rare rule triggers.

### 23.3. Attempting to statically check unknown data

Conversely, do not assume the compiler knows values depending on databases, clocks, or external services. Use runtime validation for those conditions.

### 23.4. Allowing overly broad implicit conversions

Automatic conversions can lose data, change units, or mask business bugs. Allow only safe conversions with clear rules.

### 23.5. Reporting secondary errors instead of root errors

If a root name or type already failed, subsequent errors may merely be consequences. Use `ErrorSymbol` or `ErrorType` to control diagnostics.

### 23.6. Diagnostics showing only internal codes

Users need to understand which expression failed and how to fix it. Error codes should accompany messages and contextual info.

### 23.7. Treating warnings as always harmless

A warning about a workflow lacking an exit path or an always-true condition can significantly impact business logic. Set severities based on consequences and the DSL contract.

## 24. Workflow for building a semantic analyzer

An implementation workflow may include:

1. **Define semantics:** describe the behavior of each DSL construct and domain rules.
2. **Identify data to check:** types, declarations, states, units, bounds, and permissions.
3. **Build declaration model:** collect symbols, scopes, types, and signatures.
4. **Resolve names:** bind references to declarations.
5. **Infer and check types:** determine expression types and operation validity.
6. **Check control flow:** definite assignment, returns, unreachable code, and states.
7. **Check domain constraints:** values, invariants, units, and business conditions.
8. **Classify errors:** separate root errors, secondary errors, warnings, and runtime errors.
9. **Create structured diagnostics:** code, severity, location, expected type, and related info.
10. **Produce the checked model:** pass to the backend only when required conditions are satisfied.

## 25. Comprehensive example: order promotion rule

Suppose a DSL has the types:

~~~text
Order
Customer
Money
Decimal
Boolean
~~~

A rule:

~~~text
rule MemberDiscount {
    when customer.tier is GOLD
         and order.total >= 2000000 VND
    then applyDiscount(order, 0.10)
}
~~~

Suppose the function signature is:

~~~text
function applyDiscount(order: Order, rate: Decimal): Money
~~~

### 25.1. Valid case

If `customer` and `order` are declared with proper types, `tier` is a valid property, `total` is `Money`, the constant `2000000` has unit `VND`, and `applyDiscount` receives the right two arguments, the rule passes the corresponding semantic checks.

### 25.2. Comparison type mismatch

~~~text
order.total >= customer.name
~~~

If `total` is `Money` and `name` is `String`, the comparison is undefined. The diagnostic should state both types and the offending operator.

### 25.3. Domain constraint violation

~~~text
applyDiscount(order, 1.50)
~~~

If valid rates lie in `[0, 1]`, `1.50` violates the bound. Since this is a constant, the error can be detected statically.

### 25.4. Unit mismatch

~~~text
order.total >= 2000 kg
~~~

The two sides have incompatible dimensions. This is a unit error, even though both values might be stored numerically.

### 25.5. Invalid state

If `applyDiscount` is only permitted before an order is paid, yet the rule is configured for state `SHIPPED`, semantic validation can detect the conflict with the action contract.

### 25.6. Runtime-dependent value

If the discount rate is read from external configuration, the compiler may not know the actual value. The runtime must validate the rate before applying it and return a domain error if the config exceeds bounds.

This example shows that a semantic analyzer must combine type systems, units, domain constraints, and state context. No single check alone replaces all of those rules.

## 26. Self-assessment questions

1. Why can a syntactically valid program still be semantically invalid?
2. Distinguish type errors from domain constraint errors.
3. Which errors can be detected statically and which require runtime checking?
4. Why can implicit conversions cause business bugs?
5. What does definite assignment check?
6. How does `ErrorType` help avoid cascading errors?
7. Why can two values of the same `Decimal` type still be incompatible in units?
8. Distinguish data validation from authorization.
9. What information should a semantic error diagnostic include?
10. When should the compiler generate IR or permit backend execution?

## Conclusion

Semantic errors occur when a DSL construct has been parsed yet its meaning conflicts with the type system, language rules, or business domain. Errors can involve data types, conversions, function signatures, control flow, uninitialized values, units, date/time, invariants, and workflow states. Some errors can be caught statically; those depending on live data or environment require runtime checks.

The semantic analyzer must resolve names, determine types, verify constraints, and produce structured diagnostics. Good messages state the location, expected type or condition, actual value, and remediation. Recovery mechanisms must curb cascading errors while preserving failed state so the backend does not mistakenly execute an invalid program. When semantic rules are well-defined and checked at the right time, a DSL becomes easier to understand, safer, and more predictable.

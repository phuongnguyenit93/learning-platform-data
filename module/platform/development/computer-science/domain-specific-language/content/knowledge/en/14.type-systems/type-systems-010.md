# Dynamic Type Checking

In a Domain-Specific Language (DSL), the system must know what kind of value something is before performing an operation or action on it. Some DSLs determine types primarily before execution; some DSLs allow values to determine or change types at execution time. When a program checks the type of a value at runtime, that is **dynamic type checking**.

Dynamic type checking gives a DSL flexibility when data is known only at execution time, when configuration comes from external sources, or when an expression can receive multiple kinds of values. In return, some type errors surface only when the program reaches the offending branch or data. Therefore, a DSL must clearly specify checking timing, type conversions, behavior on mismatches, and the error information users receive.

## 1. What Is Dynamic Type Checking?

Dynamic type checking is the process of determining and checking the type of a value while the program is running. Instead of relying solely on types inferred from source code prior to execution, the runtime inspects the actual value, determines its type, and decides whether the operation is valid.

For example, an expression DSL might allow:

```text
customer.age + 1
```

During execution, the runtime reads the value of `customer.age`. If the value is an integer, addition can be valid. If the actual value is a string such as `"twenty"`, the runtime must reject the addition or apply a conversion rule if the DSL explicitly defines one.

Dynamic type checking typically includes:

- Determining the actual type of each value.
- Checking operand types before executing an operation.
- Checking arguments when calling a function or action.
- Checking elements when reading from or writing to a collection.
- Checking the return value of a function or expression.
- Reporting an error when a type fails to meet an operation's requirement.

Dynamic type checking does not necessarily mean the entire language is dynamically typed. A DSL can check most expressions before running yet still validate data arriving from APIs, configuration files, or external systems at runtime.

## 2. Distinguishing Dynamic Typing from Dynamic Type Checking

The two concepts often appear together, but they are not synonymous:

- **Dynamic typing:** types are attached to values at runtime; a variable or storage location can sequentially reference values of different types, depending on language rules.
- **Dynamic type checking:** the runtime verifies whether an operation matches the actual type of a value.

A dynamically typed language usually requires runtime type checking because not every type is determined before execution. However, a language with static type declarations can still perform dynamic checking at untrusted data boundaries.

Example in Python:

```python
value = 10
value = "ten"

print(value + 1)  # Runtime TypeError
```

The variable `value` sequentially references an integer and then a string. When addition is executed, the runtime detects that the actual type does not support addition with an integer under the corresponding rules.

Conversely, in a DSL with static type declarations, the field `age: Integer` can be checked before running. Yet if the value is read from JSON, the runtime must still confirm the received data is actually an integer before placing it into the model.

## 3. Types of Values at Runtime

To perform dynamic type checking, the runtime needs a way to determine the type or kind of a value. Implementation varies by language and execution environment.

### 3.1. Type Tags or Type Information Accompanying Values

A common approach is storing each value along with a type tag or information allowing the runtime to identify the value's kind.

Conceptual model example:

```text
RuntimeValue
├── type: Integer
└── payload: 42

RuntimeValue
├── type: String
└── payload: "hello"

RuntimeValue
├── type: Boolean
└── payload: true
```

When encountering addition, the runtime reads the type tags of both operands to select the right operation or raise an error. An actual runtime may use tagged unions, object headers, pointers to type descriptors, or another mechanism; it does not have to store an explicit `type` field as in the diagram.

### 3.2. Primitive Types and Domain Types

DSLs typically need both basic types and types carrying business meaning:

| Type Group | Example | Meaning and Common Checks |
|---|---|---|
| Boolean | `true`, `false` | Used in conditions; do not automatically treat 0 as false unless DSL specifies |
| Integer | `Integer` | Addition, subtraction, multiplication, integer division, and range limits |
| Float/Decimal | `Decimal` | Precision, rounding, overflow, and numeric operations |
| String | `String` | Concatenation, search, comparison, and character encoding |
| Date/Time | `Date`, `Instant` | Time comparison, timezones, and adding durations |
| Money | `Money` | Monetary amount with currency, conversion, and rounding |
| Enumeration | `OrderStatus` | Accepts only defined values |
| Domain object | `Customer`, `Order` | Property access, relationships, and permissions |
| Collection | `List<Order>`, `Set<Tag>` | Element types, count, ordering, and uniqueness |
| Function | `(Order) -> Boolean` | Parameter types, return type, and argument count |

Domain types help the runtime check business meaning instead of checking only storage representation. For instance, two values may both be represented as decimals, yet one is `Money` and the other is `Percentage`; adding them should not be allowed merely because they share the same representation.

### 3.3. Dynamic Typing Does Not Eliminate Type Definitions

Even when types are checked at runtime, a DSL still needs definitions of supported types, relationships between them, and valid operations. Without such rules, the runtime cannot decide whether an operation is valid.

## 4. Type Checking in the DSL Execution Pipeline

A DSL can check types across multiple stages. With dynamic checking, an important portion takes place in the runtime:

```text
DSL text / input data
          |
          v
Lexer and parser
          |
          v
AST or intermediate representation
          |
          v
Static analysis (if any)
          |
          v
Runtime receives actual values
          |
          v
Determine value types
          |
          v
Check types for operation
       /       \\
      v         v
   Valid      Invalid
     |             |
     v             v
 Execute       Emit type error
operation      or handle by rule
```

For example, the parser may accept `record.amount + adjustment` because the syntax is valid. At runtime, `record.amount` might be `Money`, while `adjustment` is `String`. The dynamic type checker detects the incompatibility before invoking addition.

## 5. Type Checking for Operators

Each operator must specify which operand types it accepts and what result type it produces.

### 5.1. Arithmetic Operations

Example of a simple typing policy:

| Operator | Input Types | Result Type |
|---|---|---|
| `+`, `-` | Two compatible numeric values | Appropriate numeric type |
| `*` | Two compatible numeric values | Appropriate numeric type |
| `/` | Two compatible numeric values | Numeric or Decimal per DSL rules |
| `%` | Two integers if DSL specifies integer modulo | Integer |

Example:

```text
price * quantity
```

If `price` is `Money` and `quantity` is `Integer`, the DSL can define multiplication to return `Money`. Yet if both are `Money`, multiplication may make no business sense or require a specialized result type. The runtime must check the exact pair of types, not merely whether both are numbers.

### 5.2. Comparisons

Comparisons also require compatible types:

```text
order.total >= minimumTotal
order.status == PAID
customer.name == "Lan"
```

`Money` can be compared when sharing the same currency or when the DSL has conversion rules; `OrderStatus` can be compared with an enum value of the same type; `String` can be compared with `String` under defined text rules.

The following expression should be rejected unless a published conversion rule exists:

```text
order.total >= "one million"
```

### 5.3. Logical Operators

In a DSL requiring strict Booleans, `and`, `or`, and `not` accept only Boolean operands:

```text
order.isPaid and order.total > 0
not customer.isBlocked
```

Do not automatically treat 0, empty strings, or empty collections as false if the DSL does not define truthiness. Clear Boolean rules make business conditions predictable.

## 6. Type Checking During Property Access and Function Calls

### 6.1. Property Access

When evaluating `order.total`, the runtime must determine the type of `order`, verify that type has a `total` property, and then determine the type of the returned value.

Example:

```text
order.total
```

If `order` is actually a `Customer`, accessing `total` may be invalid. The runtime must report a contextual error rather than returning an undetermined value or ignoring the error.

With optional property access such as `customer.address?.city`, the DSL must define how to handle `address` being null or missing. The result can be an optional value, null, or an error depending on semantics.

### 6.2. Calling Functions and Actions

When calling a function, the runtime must verify:

- Is the called value actually a function or callable?
- Does the argument count match?
- Is the actual type of each argument compatible with the parameter?
- How are optional values or default values handled?
- Does the return type match where it is used?

DSL example:

```text
notifyCustomer(order)
```

If `notifyCustomer` requires `Customer` yet receives `Order`, the runtime must catch the error before invoking the action. If a function has side effects such as sending an email, type checking should occur before the effect is executed.

### 6.3. Return Types

A function may return different types depending on execution branches if the DSL permits it. When the result is used in an expression requiring a specific type, the runtime must check the actual return type.

For instance, a function declared by contract to return `Money` has one branch returning `String`; the runtime can catch the contract violation when the function returns its result.

## 7. Type Checking for Collections

Collections raise questions about element types and checking timing. A DSL may declare `List<Order>`, yet live data from JSON or a plugin may contain non-`Order` elements.

### 7.1. Checking When Creating Collections

When creating a list, the runtime can check each element:

```text
orders = [orderA, orderB, orderC]
```

If the list is declared as `List<Order>`, each element must be compatible with `Order` according to DSL typing rules.

### 7.2. Checking When Reading Elements

Some systems defer checking until access time. For example, an external collection can be wrapped by an adapter that checks types whenever an element is read. Errors then surface at the usage site rather than when data is loaded.

### 7.3. Checking When Writing Elements

With mutable collections, add or update operations must also respect the element type:

```text
orders.add(newOrder)
```

If `newOrder` is `Customer`, the runtime must reject the operation. Checking only at collection creation without checking writes allows the collection's typing to be broken after initialization.

### 7.4. Nested Collections

For `Map<String, List<Order>>`, the runtime may need to check key types, value types, and each element inside the lists. Specify whether checking is deep or shallow, especially when data is large or lazily accessed.

## 8. Type Checking and Null or Missing Values

Null values are a common source of errors because they do not represent a normal value of a domain type. A DSL must decide whether null is a separate type, a special value, or a representation of an optional property.

### 8.1. Null Is Not Synonymous with All Missing Values

Distinguish:

- Property not provided.
- Property not applicable.
- Value unknown.
- Intentional null value.
- Empty string or empty collection.

These cases may need distinct types or states. Do not merge them into a single general value if business rules need to distinguish them.

### 8.2. Checking Before Use

Example:

```text
if customer.email != null {
    sendReceipt(customer.email)
}
```

The runtime must determine whether the null comparison expression is valid and whether the inner branch can use the email value as non-null. Some DSLs can use type narrowing: after checking, the type of `customer.email` inside the branch narrows from `EmailAddress?` to `EmailAddress`.

### 8.3. Optional Types

An optional type can represent a value that may be present or absent:

```text
EmailAddress? = EmailAddress | Null
```

A function call requiring `EmailAddress` should not directly accept `EmailAddress?` without checking or handling null. The runtime must apply the same rule everywhere.

## 9. Coercion and Type Conversion

When two types do not match, a DSL can reject the operation or convert a value. Distinguish **coercion** (implicit conversion under language rules) from **explicit conversion** (requested explicitly by the author).

### 9.1. Implicit Conversion

For instance, a DSL may permit converting `Integer` to `Decimal` when adding to a decimal number. However, automatically converting `String` to `Integer` can cause surprises or data bugs.

```text
quantity + 1.5
```

If `quantity` is `Integer`, the DSL can promote it to `Decimal` according to published numeric promotion rules. Rules must state precision, overflow, and result type.

### 9.2. Explicit Conversion

Examples:

```text
toInteger("42")
toDecimal("12.50")
toDate("2026-11-15")
```

Explicit conversion functions tell the author data is being reinterpreted. If conversion fails, the DSL must specify returning an error, an optional value, or a result type such as `Result<Integer, ParseError>`.

### 9.3. Avoid Arbitrary Coercion

Converting `"false"` to Boolean, `"0"` to a number, or `[]` to false may make sense in some languages yet is not a universal rule. A DSL serving business rules should generally prefer explicit conversions so malformed data is not silently accepted.

### 9.4. Numeric Promotion

When combining numeric types, a DSL can define a promotion order, such as `Integer` to `Decimal`. However, `Money`, `Percentage`, or `Duration` should not be treated merely as numeric types. Operations must obey domain meaning and units.

## 10. Type Checking in Polymorphic Functions and Dynamic Dispatch

A DSL can support polymorphism: the same operation name works with multiple data types. The runtime must select execution behavior based on actual types.

Example:

```text
format(customer)
format(order)
format(invoice)
```

There can be separate implementations for `Customer`, `Order`, and `Invoice`. Dynamic dispatch selects the implementation matching the object's actual type.

Distinguish dynamic dispatch from coercion. Dispatch selects behavior defined for a type; coercion transforms a value into another type. The DSL should specify priority order when multiple overloads match, how ambiguous cases are handled, and whether subtypes take precedence over supertypes.

For instance, if `format(Entity)` and `format(Order)` exist, a runtime value of type `Order` usually selects the specialized `format(Order)` overload if DSL semantics specify dispatching on actual type.

## 11. Type Guards and Runtime Type Narrowing

A type guard is a construct or function checking the actual type of a value. When the check succeeds, the system can allow using the value as a more specific type within a certain scope.

Hypothetical DSL example:

```text
if value is Customer {
    notifyCustomer(value)
}
```

In the true branch, the runtime has confirmed `value` is `Customer`, so `notifyCustomer` can accept that value. In the false branch, the value is not treated as `Customer`.

### 11.1. Explicit Type Checks

Some DSLs have functions or operators such as `is`, `instanceOf`, or `hasType` to check types. The result is usually Boolean or a result capable of narrowing types.

### 11.2. Structural Checks

Instead of checking a concrete class, a DSL can check whether an object has required properties or behaviors. For instance, a value is accepted as `AddressLike` if it has `street`, `city`, and `postalCode` with corresponding types.

Structural checking is flexible, though required properties, optional properties, nested types, and getters with side effects must be clearly defined.

### 11.3. Type Narrowing Is Valid Only Within Safe Scope

If a value can change between checking and using, the type guard may no longer hold. The DSL must ensure the value remains stable within the scope or re-check on use. This is especially important when accessing shared data or under concurrency.

## 12. Type Checking at Data Boundaries

Even when a DSL has static type analysis, external data may not match declarations. Boundaries typically requiring dynamic checks:

- Reading JSON, YAML, CSV, or file data.
- Receiving responses from HTTP APIs.
- Receiving data from databases or message queues.
- Calling plugins or third-party extension functions.
- Reading environment variables or runtime configuration.
- Receiving user-entered input.

For example, expected schema:

```text
CustomerInput {
    name: String
    age: Integer
}
```

Yet actual JSON data might be:

```json
{
  "name": "Lan",
  "age": "twenty"
}
```

The JSON parser can read the structure, yet the validator must detect `age` is a string instead of an integer. The error should report the path such as `$.age`, expected type, and actual type. Do not coerce the string to a number if the content cannot convert or policy forbids it.

## 13. Handling Dynamic Type Errors

A dynamic type error occurs when an operation is invalid for the value's actual type at runtime.

Example:

```text
customer.age + "years"
```

If the DSL does not define addition between `Integer` and `String`, the runtime must raise a type error.

### 13.1. Helpful Error Messages

A good diagnostic should provide:

- Location in the DSL file or location in input data.
- Name of the offending operation.
- Actual type received.
- Required type or type group.
- Call context or related data path.
- Fix suggestion if it can be determined safely.

Example:

```text
TypeError at rules/shipping.dsl:18:24
Operator "+" does not accept Integer and String.
Left operand: order.quantity (Integer)
Right operand: adjustment (String)
Expected: compatible numeric values.
```

Messages must use terminology consistent with DSL documentation. If a value comes from external data, paths such as `$.order.quantity` or the data source name can be added.

### 13.2. Fail Fast and Result-Based Error Handling

Two common approaches:

- **Fail fast:** halt the operation immediately when an invalid type is detected. Suitable when continuing could corrupt data or cause side effects.
- **Return typed errors:** expressions return `Result<T, TypeError>` or a similar type so the caller decides how to handle it.

Do not silently replace a mis-typed value with `null`, `0`, or an empty string, as such behavior can mask data errors.

### 13.3. Errors in Workflows or Rule Engines

If an error occurs midway through a multi-step workflow, the DSL must determine what state the current step transitions into, whether retries occur, whether rollback or compensation runs, and whether the error propagates to the caller. A type error in a conditional expression should usually be distinguished from a condition simply returning false.

## 14. Dynamic Type Checking and Type Safety

Dynamic type checking prevents invalid operations, yet does not automatically guarantee the entire program is safe.

### 14.1. Type Safety

A system is considered type-safe when typing rules ensure the program does not execute operations outside its type contract without detection or handling. For a dynamic DSL, the runtime must check before executing type-sensitive operations.

Type safety also depends on how the DSL handles casts, memory access, plugins, native extensions, and side effects. Merely attaching a type tag to a value is not enough to guarantee safety if the runtime can be bypassed or data is misinterpreted.

### 14.2. Shallow and Deep Checking

Shallow checking verifies the outer type, such as confirming a value is `List`. Deep checking also verifies each element's type, nested fields, and inner constraints.

Deep checking is more reliable for untrusted data, yet can cost time and memory. The DSL must consider data size, collection laziness, and whether data can mutate after validation.

### 14.3. Trust Boundaries

Type checking should happen at boundaries where data enters the system and at points where operations must uphold contracts. If data can mutate after checking, re-validate or use immutable structures to preserve guarantees.

## 15. Combining Static and Dynamic Type Checking

Many DSLs combine both approaches:

- Statically check expressions that have sufficient type information before running.
- Dynamically check input data, plugin results, or values of unknown type.
- Use type guards to narrow types inside conditional branches.
- Re-verify contracts when calling external functions or actions.

For example, the declaration:

```text
entity Order {
    total: Money
    status: OrderStatus
}
```

can be checked statically in the DSL. Yet when the runtime reads an object from JSON, it must verify `total` can convert into a valid `Money` and `status` belongs to the permitted enum.

### 15.1. Gradual Typing

Gradual typing allows combining statically typed regions with dynamically typed regions. Part of a program can declare concrete types; another part uses dynamic or unknown types. Runtime checks are inserted at boundaries where values cross from dynamic regions into typed contracts.

General example:

```text
function calculateTax(amount: Money): Money

dynamicValue = readFromExternalSource()
calculateTax(dynamicValue)
```

Before invoking `calculateTax`, the runtime must confirm `dynamicValue` is a valid `Money` or convert it under explicit rules. Otherwise, the call is rejected with a type error.

Gradual typing can be useful as a DSL evolves from flexible configuration toward a system with more type declarations. However, checking boundaries and runtime overhead must be clearly specified.

## 16. Performance of Dynamic Type Checking

Dynamic type checking has runtime cost because the runtime must determine types, check compatibility, and possibly perform conversions.

Factors affecting cost:

- Number of operations requiring checks.
- Depth of data structures.
- Whether types must be resolved through descriptors or hierarchies.
- Whether collections are checked element by element.
- Whether coercion or dynamic dispatch is needed.
- Whether checks can be cached or optimized from known type info.

Costs can be reduced by:

- Checking data at ingestion boundaries rather than repeating unnecessary checks.
- Using domain types and immutable structures after validation.
- Caching type resolution results when data and schemas do not change.
- Leveraging type info already known from static analysis.
- Avoiding repeated deep checks on large collections when validity can be guaranteed by data contracts.

However, optimizations must not remove necessary checks. If data can mutate or sources are untrusted, cached checks can become stale.

## 17. Comprehensive Example: Dynamic Type Checking in a Rules DSL

Suppose a DSL has the rule:

```text
rule applyBulkDiscount {
    when order.quantity >= 10
    then order.discount = order.total * 0.1
}
```

Expected types:

| Expression | Expected Type |
|---|---|
| `order` | `Order` |
| `order.quantity` | `Integer` |
| `10` | `Integer` |
| `order.total` | `Money` |
| `0.1` | `Percentage` or `Decimal` per specification |
| `order.total * 0.1` | `Money` if `Money × Percentage` multiplication is defined |
| `order.discount` | `Money` |

When the runtime receives an order from an external system, it must verify the actual types of `quantity` and `total`. If `quantity` is the string `"12"`, the DSL can reject it or convert explicitly per schema; it should not guess. If `total` is VND yet `discount` requires USD, the assignment must be rejected or a defined conversion rule applied.

A processing flow can be:

1. Read order data from the external source.
2. Validate structure and types of fields.
3. Construct an `Order` object or runtime value with type information.
4. Evaluate condition `order.quantity >= 10`.
5. If true, evaluate the discount calculation.
6. Check result type and currency before assignment.
7. Execute the update according to rule engine permissions and transactions.
8. If any step violates the type contract, emit a diagnostic and apply the defined error policy.

This example shows that dynamic type checking can occur at many points: when ingesting data, evaluating operators, calling actions, and writing results into the domain model.

## 18. Common Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Checking types only at value creation | Mutable collections or changing data can hold wrong-typed elements | Check write operations too or use immutable collections |
| Overly broad auto-coercion | Invalid data is accepted and produces unexpected results | Limit coercion and prefer explicit conversion |
| Not distinguishing false from type error | Ill-typed rules may be treated as unsatisfied conditions | Separate Boolean results from execution errors |
| Ignoring currency or units | Syntactically valid arithmetic gives wrong business results | Use domain types and unit checks |
| Checking only outer types | Nested data can still be mis-typed | Clearly define shallow/deep validation |
| Diagnostic only says "invalid value" | Hard to find the root cause | Report actual type, expected type, and location |
| Unsafe type narrowing | Values can change after checking | Restrict scope or re-check on use |
| Incorrectly caching check results | New data may go unvalidated | Tie cache to schema version and data state |

## 19. Design Principles for Dynamic Type Checking in DSLs

When building a runtime, the following principles can be applied:

1. **Define the type system clearly.** Describe basic types, domain types, subtypes, optionals, and collections.
2. **Specify operations per type pair.** Each operator and function must state input types, result types, and invalid cases.
3. **Check before side effects.** Validate argument types and conditions before calling APIs, writing data, or mutating state.
4. **Validate data at trust boundaries.** Validate JSON, plugins, APIs, and external data sources against schemas.
5. **Restrict implicit coercion.** Permit only meaningful conversions with concrete rules.
6. **Separate type errors from business results.** `false`, `null`, `unknown`, and `TypeError` should not be conflated.
7. **Provide contextual diagnostics.** State location, actual type, expected type, and data source.
8. **Consider collections and nested data.** Specify checks at creation, reading, and writing.
9. **Manage performance under control.** Cache or skip redundant checks only when types are guaranteed not to change unexpectedly.
10. **Combine static and dynamic checking.** Catch ahead-of-time errors early while protecting runtime boundaries.

## 20. Conclusion

Dynamic type checking is the runtime determination of a value's actual type and verification of whether an operation matches that type. It is especially useful when a DSL works with data known only at runtime, external configurations, plugins, dynamic collections, or expressions with multiple value forms.

A good dynamic type-checking system needs a well-defined type system, operator and function rules, conversion policies, null handling, collection checks, type guards, and helpful diagnostics. Checking should happen before irreversible effects, especially when data arrives from untrusted sources.

Combining static checking with dynamic checking typically yields the right balance: catching errors inferable from source code early while validating values that appear only at runtime. The goal is that every DSL construct executes only when actual values satisfy the exact type contract published by the language.

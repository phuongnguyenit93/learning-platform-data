# Null Values

## 1. What Is a Null Value?

In the type system of a Domain-Specific Language (DSL), **null** usually represents that a value is absent or does not yet have a concrete value at a given position. It differs from an ordinary value such as 0, an empty string, or false.

For example:

~~~text
customer.middle_name = null
order.note = ""
order.total = 0 VND
promotion.enabled = false
~~~

These four cases have different meanings:

- middle_name has no middle name value.
- note is a string that is present but contains zero characters.
- total has a monetary value of zero.
- enabled has the Boolean value false.

If a DSL treats all of these cases as equivalent, the program loses important information. For example, an order with a total of 0 can still be a valid order; an empty note still differs from no note being provided at all.

Null appears in many contexts: input data, configuration, query results, optional fields, unassigned variables, return values, or object properties. Therefore, a DSL must define null at the data type level, syntax level, static checking level, and runtime behavior level.

## 2. Distinguishing Null from Easily Confused States

Null should not be used as a catch-all representation for every kind of missing information. The following states can differ:

| State | Meaning | Example |
|---|---|---|
| Null | An explicit null value is represented | note = null |
| Missing / absent | The field does not appear in the data | No note key in the object |
| Empty string | A string is present with length 0 | note = "" |
| Zero | Numeric value equal to 0 | quantity = 0 |
| False | Boolean value false | enabled = false |
| Unknown | Value is not yet known or cannot be determined | Lookup result pending |
| Not applicable | Field does not apply in this situation | shipping_address for in-store pickup |

A system may choose to merge some states if the business allows it, but that decision must be explicit. They should not be merged accidentally merely because a data type or current API makes it convenient.

### 2.1 Null and Missing

Suppose a DSL reads a configuration object:

~~~json
{
  "retry_limit": null
}
~~~

The key retry_limit is present and carries the value null. If the object has no retry_limit key, the state is missing. The two cases can carry distinct meanings:

- Missing: use the system default value.
- Null: the configurator intentionally requested no limit or disabled the feature.

That is only an illustrative policy. In another DSL, null might be invalid and missing might be the only way to use the default.

When designing a DSL for configuration, APIs, or data exchange, decide clearly whether three states must be distinguished: not provided, provided as null, and provided as a specific value.

### 2.2 Null and Empty Strings

An empty string is still a string value:

~~~text
display_name = ""
~~~

Null is not a string:

~~~text
display_name = null
~~~

If the DSL needs to inspect content, it may provide separate checks:

~~~text
display_name is null
display_name == ""
display_name is blank
~~~

is blank may treat whitespace-only strings as blank, whereas comparison with an empty string does not. Unicode normalization and whitespace handling should be clearly defined if this rule is used.

## 3. Null in the Type System

A type system must define which types can hold null and which cannot.

### 3.1 Non-Nullable and Nullable Types

A non-nullable type accepts only values of that type:

~~~text
age: Integer
~~~

If age is a non-nullable type, the value null is invalid.

A nullable type permits both values of the base type and null:

~~~text
middle_name: String?
~~~

The question mark is a common convention to denote a nullable type; a specific DSL may use different syntax. Under this interpretation, middle_name can be String or null.

This can be modeled conceptually as:

\[
Nullable(T) = T \cup \{null\}
\]

This is a conceptual expression: a nullable type contains the values of T along with a null value. In a concrete type system, the implementation may be a tagged union, option type, nullable reference, or a custom mechanism.

### 3.2 Null Type

Some languages treat null as a literal with its own type, sometimes called the Null type or a bottom-like type. The null literal can be assigned to a compatible nullable type, but cannot be assigned to a non-nullable type.

Examples:

~~~text
String? name = null       // valid
Integer? count = null     // valid
String name = null        // type error if String is non-nullable
~~~

A DSL can infer the type of null from context. For instance, in an assignment to a String? variable, the null literal is understood as the empty value of that nullable type. However, an expression consisting solely of null without a target type can be ambiguous.

~~~text
let x = null
~~~

Without other type information, the compiler needs a policy: reject because a type cannot be inferred, assign a special Null type, or require an explicit type declaration.

### 3.3 Null Is Not a Business Data Type

Null should not replace domain types such as:

- UnknownCustomer
- NotProvided
- NotApplicable
- PendingResult
- Unavailable

If a state has its own business meaning, it should be represented by an explicit type or state. Null should only be used when truly expressing that there is no value under the type's contract.

## 4. Representing Null in a DSL

A DSL typically uses the keyword null:

~~~text
customer.middle_name = null
~~~

The lexer recognizes null as a keyword or literal token. The parser creates a null literal node in the AST. The semantic analyzer verifies whether the usage position accepts null.

### 4.1 Null Literals in the AST

The AST can have a dedicated node:

~~~java
sealed interface Expression {}

record NullLiteral() implements Expression {}
record StringLiteral(String value) implements Expression {}
record IntegerLiteral(long value) implements Expression {}
~~~

Another approach is creating a LiteralExpression with a general type and value:

~~~java
record LiteralExpression(
    Type type,
    Object value
) implements Expression {}
~~~

If Object value is used, consistency between type and value must be ensured. A null literal should not have type String yet be handled like an Integer in the backend.

### 4.2 Null as a Keyword vs. Identifier

If null is a reserved literal, users cannot use null as an ordinary variable name. This is a common choice because it reduces ambiguity.

If the DSL allows an identifier named null, the parser must use context to distinguish them. This rarely brings enough benefit to justify the complexity.

### 4.3 Null in JSON and YAML

If a DSL uses JSON or YAML as a configuration format, it must follow the rules of that format or explicitly publish extensions.

JSON has the lowercase literal null:

~~~json
{
  "middle_name": null,
  "nickname": ""
}
~~~

YAML has multiple ways to write null depending on version and parser, such as null or `~`. If configuration files must remain consistent across multiple tools, choose a standard notation and check parser library behavior.

Do not assume every configuration format distinguishes null and missing in the same way.

## 5. Compile-Time Null Checking

A statically typed DSL can detect many null-related errors before execution.

Example:

~~~text
let name: String = null
~~~

If String is non-nullable, the semantic analyzer must reject the assignment.

Conversely:

~~~text
let name: String? = null
~~~

is valid if String? is a nullable type.

### 5.1 Assigning a Nullable Value to a Non-Nullable Type

~~~text
let optional_name: String? = customer.middle_name
let required_name: String = optional_name
~~~

The second assignment is unsafe because optional_name might be null. The DSL should require a check or supplying a fallback value before converting to a non-nullable type.

### 5.2 Assigning a Non-Nullable Value to a Nullable Type

~~~text
let required_name: String = "An"
let optional_name: String? = required_name
~~~

This assignment is usually safe: every String is a valid value of String?. This is widening from a narrower value set to a broader value set.

### 5.3 Type Inference with Null

Cases that must be defined:

| Expression | Issue to Resolve |
|---|---|
| let x = null | No target type to infer from |
| let x: String? = null | Target type is clear |
| let x = if c then null else "A" | Infer unified type as String? |
| list = [null, "A"] | Infer nullable element type |
| function(null) | Which overload to select if multiple nullable types exist? |

When multiple overloads accept different nullable types, a null literal can cause ambiguity. Explicit casting or type declaration syntax may be required.

## 6. Flow-Sensitive Null Checking

Some type systems allow narrowing a type after a null check. This technique is commonly called flow-sensitive typing or smart cast.

Example:

~~~text
if customer.middle_name is not null
  print(customer.middle_name.length)
~~~

Inside the if branch, the system can infer middle_name is non-null and allow accessing length without another check.

### 6.1 Type Narrowing

Initially:

~~~text
middle_name: String?
~~~

After the condition:

~~~text
middle_name is not null
~~~

In the true branch, the type can be narrowed to String. In the else branch, the remaining value is null if the expression only has two possibilities: String and null.

### 6.2 Checking with Equality

A DSL might allow:

~~~text
if value != null
  use(value)
~~~

However, it must be determined whether equality comparison with null provides sufficient information to narrow the type. If equality can be overloaded or have side effects, flow analysis needs a clear rule.

### 6.3 Aliasing and Value Mutation

Smart casts are safe only if the value cannot change in a way that invalidates the checked condition. For example:

~~~text
if account.owner is not null
  update_account()
  print(account.owner.name)
~~~

If update_account can modify account.owner, the value could become null after the check. The DSL must choose a policy:

- Allow smart casts only on immutable variables.
- Use a snapshot of the checked value.
- Require re-checking after calls with side effects.
- Disallow smart casts when aliases may mutate.

The compiler should not be allowed to infer non-null if the runtime cannot guarantee the condition still holds.

## 7. Ways to Handle Null in Expressions

A DSL can provide several operators for handling nullable values.

### 7.1 Explicit Null Checks

~~~text
if value is null
  use_default()
else
  process(value)
~~~

This is easy to read and allows handling each case separately.

### 7.2 Null Coalescing

The null coalescing operator typically takes the form `??`:

~~~text
display_name = customer.nickname ?? customer.legal_name
~~~

If the left side is non-null, the result is the left side. If the left side is null, the result is the right side.

Semantics must specify whether the right side is evaluated lazily. Typically, this operator evaluates the right side only when the left side is null, avoiding unnecessary operations.

### 7.3 Safe Navigation

Safe navigation can use `?.`:

~~~text
city = customer.address?.city
~~~

If customer.address is null, the expression returns null without accessing city. If non-null, it returns the city value.

The result type typically becomes nullable, even if city inside is non-nullable, because the entire access chain can stop at a null object.

### 7.4 Non-Null Assertion

Some languages allow a non-null assertion operator:

~~~text
print(customer.nickname!)
~~~

The `!` operator asserts that the author believes the value is non-null. If that assumption is wrong, runtime errors can occur.

This bypasses type protection and should be used sparingly. A DSL may choose not to provide this operator, or allow it only in controlled contexts.

### 7.5 Default-Value Functions

Some APIs provide functions:

~~~text
value.or_else("Unknown")
~~~

or:

~~~text
value.or_else_get(compute_default)
~~~

The two forms may differ in when the default value is computed. The first may eagerly evaluate its argument; the second invokes the function only when needed.

## 8. Operator Semantics with Null

An important part of the type system is defining how each operator behaves when an operand is null.

### 8.1 Equality and Inequality Comparisons

There are multiple models:

**Null equality:** `null == null` returns true; `null ==` a non-null value returns false.

**Unknown comparison:** any ordinary comparison involving null produces unknown.

**Error on null:** comparison is disallowed and raises an error.

No single rule fits every DSL. What matters is choosing one and documenting it.

If the DSL uses null equality rules:

| Expression | Result |
|---|---|
| null == null | true |
| null == "A" | false |
| null != "A" | true |

If the DSL uses SQL-style three-valued logic, the results differ; the next section explains that model.

### 8.2 Ordering Comparisons

Expressions:

~~~text
null < 10
null >= 10
~~~

must have defined behavior. One choice is returning unknown; another is a type or data error. Do not assume null is 0 or smaller than every value unless the business specifies it.

### 8.3 Arithmetic

With null propagation:

~~~text
null + 5 = null
null * 2 = null
~~~

This is a usable policy, though not mandatory. A DSL may reject the operation when an operand is null to avoid silently propagating missing data.

If null propagation is chosen, nested expressions must be considered: one null can turn the entire result into null. Users need to know how to handle this with coalescing or explicit checks.

### 8.4 Boolean Logic

If Boolean can be nullable, AND, OR, and NOT with null must be defined. Three-valued logic can be used:

| A | NOT A |
|---|---|
| true | false |
| false | true |
| unknown | unknown |

For AND:

| A | B | A AND B |
|---|---|---|
| true | true | true |
| true | false | false |
| true | unknown | unknown |
| false | true | false |
| false | false | false |
| false | unknown | false |
| unknown | true | unknown |
| unknown | false | false |
| unknown | unknown | unknown |

For OR:

| A | B | A OR B |
|---|---|---|
| true | true | true |
| true | false | true |
| true | unknown | true |
| false | true | true |
| false | false | false |
| false | unknown | unknown |
| unknown | true | true |
| unknown | false | unknown |
| unknown | unknown | unknown |

Three-valued logic is often useful when a DSL works with potentially missing data. However, it makes condition results true, false, or unknown. If statements, rule engines, and filters must define how unknown is handled.

## 9. Null and Three-Valued Logic in SQL

SQL is a familiar example of three-valued logic. In many SQL comparisons, if an operand is NULL, the result is UNKNOWN rather than TRUE or FALSE.

Example:

~~~sql
SELECT *
FROM customer
WHERE middle_name = NULL;
~~~

The condition above is not used to find rows with NULL values. One must use:

~~~sql
SELECT *
FROM customer
WHERE middle_name IS NULL;
~~~

Similarly, IS NOT NULL is used to find present values.

### 9.1 How WHERE Handles UNKNOWN

In SQL, WHERE keeps rows only when the condition evaluates to TRUE. Both FALSE and UNKNOWN are excluded.

Example:

~~~sql
SELECT *
FROM order_record
WHERE amount > 100;
~~~

If amount is NULL, the expression `amount > 100` returns UNKNOWN and the row is not selected.

### 9.2 NOT and UNKNOWN

In three-valued logic:

~~~sql
NOT UNKNOWN = UNKNOWN
~~~

Therefore, negating a condition with NOT does not necessarily turn null cases into the opposite result as in two-valued Boolean logic.

### 9.3 NOT IN and Null

A common pitfall:

~~~sql
customer_id NOT IN (1, 2, NULL)
~~~

If the list on the right contains NULL, the result of NOT IN can evaluate to UNKNOWN for non-matching values, causing the query to return no rows contrary to the author's expectation. When building a DSL that generates SQL, this rule must be clearly understood and NOT IN should not be assumed to be a simple negation of IN in all null cases.

It may be necessary to strip nulls from the comparison set, use NOT EXISTS, or define different semantics and translate carefully.

## 10. Optional, Maybe, and Union Types

Some ecosystems represent potentially absent values using wrapper types rather than allowing every reference to hold null.

Examples:

- Java: Optional<T> for results that may lack a value.
- Kotlin: `T?` represents a nullable type.
- Rust: Option<T> with Some(value) or None.
- Haskell: Maybe a with Just value or Nothing.
- TypeScript: `T | null` or `T | undefined`.

What these approaches share is that presence or absence of a value is expressed in the type, though semantic details differ.

### 10.1 Option/Maybe

This can be modeled as:

~~~text
Option<T> =
    Some(T)
  | None
~~~

Then null does not need to be allowed everywhere. A customer lookup function can return Option<Customer>:

~~~text
find_customer(id) -> Option<Customer>
~~~

The caller must handle Some or None:

~~~text
match find_customer(id)
  Some(customer) -> process(customer)
  None -> report_not_found()
~~~

### 10.2 Nullable References and Optional Are Not Completely Identical

Nullable references usually allow null directly inside a variable. Optional is an object or type representing the two states of presence/absence.

Optional can help APIs express intent more clearly, yet it does not automatically solve every issue:

- Optional itself could be null if the language permits it.
- Nested Optionals can represent multiple states but are hard to understand.
- Optional does not inherently distinguish missing from explicit null unless designed to do so.
- Serializing Optional requires dedicated rules.

A DSL should pick a model suited to its domain and clearly document how it maps to implementation-language types.

## 11. Functions and Nullable Parameters

A function can accept a nullable parameter:

~~~text
greet(name: String?)
~~~

Semantics must determine how the function handles null. It may:

- Use a default name.
- Skip the name greeting.
- Return an error because the name is required in a specific situation.
- Return a nullable result.

### 11.1 Optional Parameters vs. Nullable Parameters

These two concepts are not the same:

~~~text
function greet(name: String = "Guest")
~~~

Callers can omit the parameter and the function uses the default.

~~~text
function greet(name: String?)
~~~

Callers must provide an argument, though the argument may be null.

~~~text
function greet(name: String? = null)
~~~

Callers can omit the parameter or pass null. If distinguishing the two cases is needed, this signature is insufficient; a dedicated presence-representing type is required.

### 11.2 Nullable Returns

A lookup function may return null when nothing is found:

~~~text
find_customer(id) -> Customer?
~~~

The caller must check the result before accessing properties. Another API might return Result<Customer, NotFoundError> to distinguish not-found from infrastructure errors.

Do not use null for all forms of failure if the caller needs to know the cause.

## 12. Null in Collections and Data Structures

Null can appear inside lists, maps, or objects:

~~~text
values = [1, null, 3]
settings = {
  "timeout": null,
  "retry": 3
}
~~~

The type system must decide:

- Does List<Integer> permit null elements?
- Do maps permit null values?
- Can map keys be null?
- Does a nullable field differ from a missing field?
- When iterating a collection, how are null elements handled?

If a list permits null, the element type can be List<Integer?>. If a list disallows null, null values must be rejected upon creation or element insertion.

### 12.1 Null in Collections and Filtering

Example:

~~~text
values.filter(value -> value > 0)
~~~

If value can be null, the comparison needs a rule. Nulls can be filtered first:

~~~text
values
  .filter(value -> value is not null)
  .filter(value -> value > 0)
~~~

Or the DSL has null-safe operators. However, null elements should not be silently dropped if the user did not request it.

### 12.2 Map Lookup

When querying a map, distinguish:

- Key does not exist.
- Key exists and value is null.
- Key exists and value is a normal value.

A single get returning null cannot distinguish the first two cases if the map allows null values. The API can provide containsKey, lookup returning Option, or a tagged result.

## 13. Null in Databases and Data Mapping

Databases often have nullable columns. When a DSL reads or writes data, it must define how DSL null maps to database NULL.

### 13.1 Nullable and NOT NULL Columns

Schema:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    middle_name VARCHAR(100) NULL,
    email VARCHAR(255) NOT NULL
);
~~~

middle_name can hold SQL NULL; email must have a value. If the DSL allows `email = null`, an error may occur when writing to the database. It is better to validate constraints beforehand or translate database errors into clear diagnostics.

### 13.2 Default Values and NULL

In SQL, defaults are usually applied when a column is omitted from an INSERT statement or when the DEFAULT keyword is used under supported syntax. Explicitly passing NULL does not necessarily trigger the default.

Therefore, a DSL generating SQL must distinguish:

- Omitting the column in INSERT.
- Writing NULL.
- Writing DEFAULT.
- Writing a specific value.

If the DSL collapses all of these into null, data behavior may differ from user intent.

### 13.3 Mapping from Database to Objects

When reading a row:

- SQL NULL can be mapped to a null reference.
- It can be mapped to Optional.empty().
- It can be mapped to a dedicated state.

Ensure the target type permits null values. With Java primitives like int or boolean, null cannot be stored directly; wrapper types Integer/Boolean or an optional type must be used.

## 14. Null in Serialization and APIs

Exchange formats have their own rules:

### 14.1 JSON

JSON distinguishes an absent key from a key with a null value:

~~~json
{}
~~~

differs from:

~~~json
{
  "middle_name": null
}
~~~

For update APIs, the difference can be critical:

- Not sending the field: do not change the current value.
- Sending null: clear the current value.
- Sending a string: set a new value.

This is a common API contract, though it must be verified for each specific endpoint.

### 14.2 JSON Schema

JSON Schema can allow null in type:

~~~json
{
  "type": ["string", "null"]
}
~~~

This allows a string value or null. Whether a property must appear is specified separately with required. Thus, allowing null is not synonymous with being required or optional.

### 14.3 Protobuf and Other Schemas

Some schemas or protocols have their own rules for representing presence, optional fields, and defaults. Do not assume every format maps null like JSON.

When a DSL generates or reads data, determine:

- Is field presence preserved or lost?
- Are defaults applied when a field is absent?
- Is null directly supported?
- Are wrappers or oneof needed to distinguish states?

## 15. Null Safety and API Design

A safe DSL should make clear where null can appear and help users handle it before access.

### 15.1 Prefer Non-Null by Default

A commonly helpful policy is making types non-nullable by default; users must mark nullable when truly needed.

Example:

~~~text
name: String
middle_name: String?
~~~

This saves most expressions from needing null checks. However, this policy is effective only if input data, libraries, and integration boundaries are properly validated.

### 15.2 Do Not Trust External Data

Even if the DSL declares a field as non-nullable String, JSON or a database may still supply null. The runtime must validate data at the boundary before constructing typed objects.

Do not rely on annotations or type declarations if the data parser does not perform corresponding checks.

### 15.3 Design Null-Safe Operators with Restraint

Safe navigation and coalescing can make code shorter, but too many hidden operators can mask missing data. For required fields such as money amounts or order status, explicit checks and diagnostics may be more appropriate.

### 15.4 Do Not Use Null as an Arbitrary Control Signal

Avoid APIs where null can have multiple meanings depending on the call site: ignore, delete, use default, not found, or error. Use enums, Option, Result, or dedicated commands when distinction is needed.

## 16. Null Propagation and Access Chains

Some DSLs choose to propagate null through expressions. Example:

~~~text
customer.address.city
~~~

If customer.address is null, accessing city can:

- Cause a null dereference error.
- Return null.
- Return a structured error result.

If safe navigation is used:

~~~text
customer.address?.city
~~~

the runtime can return null when address is null.

### 16.1 Safe Navigation Chains

~~~text
customer.address?.city?.name
~~~

Each safe step can propagate null to the end of the chain. The result type is usually String? if name is String.

### 16.2 Null Propagation Can Hide Bugs

If customer is required to exist, returning null when customer is missing can mask significant data errors. Safe navigation should be used for genuinely optional properties, not to bypass all checks.

### 16.3 Optional Chaining and Function Calls

If the DSL supports:

~~~text
customer.address?.normalize()
~~~

it must specify whether normalize is called when address is null. Usually it is not called and the result is null, but the result type and error behavior must be documented.

## 17. Null and Control Flow

Null can affect if, while, filter, and other control flow constructs.

### 17.1 If Conditions

If a condition has type Boolean? instead of Boolean, the DSL must specify:

- Reject at compile time.
- Treat unknown as false.
- Raise an error at runtime.
- Require handling all three cases.

A clear option is allowing only non-nullable Boolean in if:

~~~text
if customer.is_active
  approve()
~~~

If an expression returns Boolean?, the author must handle null first:

~~~text
if customer.is_active ?? false
  approve()
~~~

### 17.2 Filters

If a predicate returns unknown, the filter must decide whether to keep, discard, or error on that element. SQL WHERE discards both false and unknown; another DSL may choose differently.

### 17.3 Pattern Matching

Pattern matching can handle null as a branch:

~~~text
match value
  null -> use_default()
  some(item) -> process(item)
~~~

If the type is nullable, the compiler can check branch exhaustiveness. If only the some branch is present without null, it can report an exhaustiveness error before running.

## 18. Null and Composite Data Types

Null can affect objects, records, tuples, and generic types.

Example:

~~~text
Customer {
  id: Integer
  middle_name: String?
  email: String
}
~~~

Here, middle_name can be null; id and email cannot be null as declared. The runtime needs to validate data when creating Customer.

### 18.1 Nullable Generics

A collection type can distinguish:

~~~text
List<String>
List<String?>
List<String>?
~~~

These three types have different meanings:

- List<String>: non-null list, every element non-null.
- List<String?>: non-null list, elements may be null.
- List<String>?: list may be null, but if present, elements are non-null.

If the DSL permits nested types, clearly document which layer the question mark applies to.

### 18.2 Nested Nullables

~~~text
List<String?>?
~~~

The list can be null and elements inside the list can also be null. Access, filtering, and serialization operations must preserve both layers of state accurately.

## 19. Null Across Multiple Backends

If a DSL has multiple backends, the same null expression must have consistent semantics or document its support limits.

Example:

~~~text
customer.middle_name is null
~~~

A Java backend can emit a null reference check. A SQL backend uses IS NULL. A JavaScript backend may need to distinguish null from undefined.

Differences to consider:

- Java has null references; primitive types cannot hold null.
- SQL uses NULL and three-valued logic in comparisons.
- JavaScript has both null and undefined.
- JSON has null and missing properties.
- Some languages use Option/Maybe instead of direct null.

Backends should not choose their own semantics independently. The IR should represent null tests, missing tests, or optional access clearly enough so each backend produces equivalent behavior.

If a target cannot distinguish two states that the DSL requires, the backend should reject the construct or clearly document the limitation. It should not silently merge states.

## 20. Testing Null Values

Null must be tested as part of the type system and runtime.

### 20.1 Static Type Tests

- Is assigning null to a nullable type valid?
- Is assigning null to a non-nullable type rejected?
- Does assigning `T?` to `T` require a check?
- Is type inference of null consistent?
- Do overloads taking multiple nullable types cause ambiguity?
- Are smart casts invalidated when values can mutate?

### 20.2 Operator Tests

- Comparing null with null.
- Comparing null with a non-null value.
- Do arithmetic operations propagate null?
- AND/OR/NOT with unknown.
- Does coalescing evaluate the right-hand side lazily?
- Does safe navigation short-circuit at the right point?

### 20.3 Data Structure Tests

- Missing fields and null fields.
- Null elements inside lists.
- Nonexistent keys and keys with null values.
- Nested objects with null properties.
- Are defaults applied properly?

### 20.4 Integration Tests

- Reading SQL NULL into DSL types.
- Writing null to nullable and NOT NULL columns.
- Serializing null fields into JSON.
- Distinguishing omitted fields and null-sent fields in update APIs.
- Translating nullable types across backends.

### 20.5 Edge-Case and Property Tests

Property-based testing can be used to verify properties:

- Safe navigation never dereferences a null value.
- Coalescing returns the left side when the left side has a value.
- Coalescing returns the right side when the left side is null.
- Null is never turned into zero without a conversion rule.
- Serialization and re-parsing preserve presence/null per the contract.

## 21. Common Pitfalls

### Treating null like zero or false

This loses the distinction between missing data and a valid value.

**Fix:** use nullable types or separate states and define explicit operator rules.

### Merging missing with null

A configuration omitting a field may need to use a default, whereas explicit null may request clearing or disabling the value.

**Fix:** preserve presence information when the business needs to distinguish them.

### Allowing null on every type

If every variable can be null, users must check in too many places and errors surface only at runtime.

**Fix:** consider non-null by default, explicit nullability, and boundary validation.

### Overusing non-null assertions

Non-null assertion operators turn static type errors into runtime errors.

**Fix:** prefer checks, pattern matching, coalescing, or stateful result types.

### Leaving Boolean unknown undefined

If conditions can be null, if statements or rule engines may behave inconsistently.

**Fix:** choose two-valued Boolean or three-valued logic and specify how it works in control flow.

### Using null for all errors

Not found, timeout, unauthorized, and data not yet arrived are different states.

**Fix:** use Result, Error, or structured domain states when explaining the cause is needed.

### Assuming backends handle null identically

Java, SQL, JavaScript, and JSON differ on null, missing, and undefined.

**Fix:** define semantics at the DSL level, preserve presence in the IR, and test each target.

## 22. Process for Designing Null in a DSL

When adding null to a type system, you can follow these steps:

1. **Gather domain scenarios:** identify which fields can genuinely lack a value.
2. **Classify states:** distinguish null, missing, empty, unknown, and not applicable.
3. **Choose a type model:** nullable types, Option/Maybe, or union types.
4. **Specify syntax:** null literal, nullable marker, and presence declarations.
5. **Define static checking:** assignments, function calls, type inference, and flow narrowing.
6. **Define operators:** equality, ordering, arithmetic, Boolean logic, coalescing, and safe navigation.
7. **Define control flow:** how if, filter, match, and rules handle unknown.
8. **Define boundaries:** mapping with JSON, databases, APIs, and other targets.
9. **Define errors:** distinguish valid null from missing data or infrastructure errors.
10. **Write examples and tests:** test null, missing, edge cases, and multiple backends.

It is unnecessary to support every null-safe operator if the DSL has no need for them. A simple, consistent, well-documented model is usually easier to use than overlapping null-handling mechanisms.

## 23. Comprehensive Example

Suppose a DSL manages customer information:

~~~text
type Customer {
  id: Integer
  name: String
  middle_name: String?
  email: String?
  age: Integer?
}

let customer = load_customer(1001)

if customer is null
  report "Customer not found"
else
  let display_name =
    customer.middle_name
      ?.trim()
      ?? customer.name

  if customer.age is not null
    require customer.age >= 18
~~~

In this example:

- customer can be null if no record is found.
- middle_name and email are nullable properties.
- name and id are non-nullable properties by declaration.
- Safe navigation prevents calling trim when middle_name is null.
- Null coalescing uses name as the fallback value.
- age is checked before comparison.

The specification must clarify whether load_customer returns Customer? or a separate Result, whether trim can fail, and whether a failed require stops the program or emits a diagnostic.

## 24. Self-Check Questions

1. How does null differ from zero, false, and empty string?
2. Distinguish null from missing in a configuration object.
3. How does a nullable type represent its value set?
4. Why might a null literal fail type inference without context?
5. How does flow-sensitive typing help handle nullables?
6. What behaviors do null coalescing and safe navigation have?
7. Distinguish two-valued Boolean logic from three-valued logic.
8. Why does SQL use IS NULL instead of `= NULL`?
9. Distinguish nullable parameters from optional parameters with default values.
10. Why does `List<String?>` differ from `List<String>?`?
11. When serializing JSON, why is it necessary to distinguish absent fields from null fields?
12. What differences must be considered when translating null across multiple backends?

Null values are part of a DSL's type contract and behavior. By clearly distinguishing null from other missing-information states, specifying checks and handling in every expression, and preserving meaning across data boundaries, a DSL reduces unpredictable errors and helps users express intent accurately.

# Composing Transformations When Output Types Match Input Types

In declarative programming, a specification is often built from multiple small transformations. One step parses a string to produce a date; the next computes remaining days; the final step classifies the result. We can compose those steps into a pipeline if the output type of the preceding step is compatible with the input type of the following step.

This is **function composition**. If `f` transforms `A` into `B`, and `g` transforms `B` into `C`, we can compose them into a transformation from `A` to `C`. Data types verify the connection between steps, while semantic contracts determine whether the output value actually satisfies the requirements needed by the next step.

This composability appears in Java `Function` and `Stream`, SQL/CTE query chains, data processing pipelines, DSLs, and validation specifications. Describing each small operation with clear inputs, outputs, and conditions makes the system easier to read, test, reuse, and optimize.

## 1. Basic Model: Output of the Previous Step Is Input to the Next

Suppose there are two functions:

\[
f: A \rightarrow B
\]

\[
g: B \rightarrow C
\]

The output of `f` has type `B`, matching the input type required by `g`. We can form the composite function:

\[
(g \circ f): A \rightarrow C
\]

When invoking the composite function with value `a`, the system computes `f(a)` first and feeds that result into `g`:

\[
(g \circ f)(a) = g(f(a))
\]

```text
       A                 B                 C
       |                 |                 |
       v                 v                 v
   +-------+         +-------+         +-------+
   |   f   | ------> |   g   | ------> | result|
   +-------+         +-------+         +-------+
    A -> B            B -> C             A -> C
```

The basic connection condition is that type `B` returned by `f` must be compatible with type `B` accepted by `g`. When that condition is met, the compiler or type system can check the pipeline before execution.

### 1.1. A Familiar Example

An amount-processing pipeline might consist of:

1. Reading an input string and parsing it into `BigDecimal`.
2. Combining the amount with a currency code to create `Money`.
3. Formatting `Money` into a display string.

Types of each step:

```text
String -> BigDecimal -> Money -> String
```

Each step's output matches the next step's input, so the transformations can be composed into a pipeline.

### 1.2. Composition Order

The notation `g ∘ f` means executing `f` first, then executing `g`. The notation is written right-to-left following mathematical convention.

In code, APIs like `andThen` usually read left-to-right in execution order. Distinguish notation conventions from method names to avoid reversing steps.

## 2. Java Example with `Function`

Java provides `Function<T, R>` to represent a transformation that takes `T` and returns `R`.

```java
record Money(BigDecimal amount, Currency currency) {}

Function<String, BigDecimal> parseAmount =
    text -> new BigDecimal(text);

Function<BigDecimal, Money> attachCurrency =
    amount -> new Money(amount, Currency.getInstance("VND"));

Function<Money, String> formatMoney =
    money -> money.amount() + " " + money.currency().getCurrencyCode();
```

The type signatures are:

```text
parseAmount:     String    -> BigDecimal
attachCurrency:  BigDecimal -> Money
formatMoney:     Money     -> String
```

We can compose them:

```java
Function<String, String> displayAmount =
    parseAmount
        .andThen(attachCurrency)
        .andThen(formatMoney);

String display = displayAmount.apply("125000.50");
```

`andThen` takes a function to run after the current function. Therefore, `parseAmount.andThen(attachCurrency)` has type `Function<String, Money>`; chaining `andThen(formatMoney)` produces `Function<String, String>`.

### 2.1. `andThen` and `compose`

Two methods express the same function composition idea in opposite reading directions.

```java
Function<String, Money> first =
    parseAmount.andThen(attachCurrency);

Function<String, Money> same =
    attachCurrency.compose(parseAmount);
```

- `f.andThen(g)`: run `f` then run `g`.
- `g.compose(f)`: run `f` first to produce input for `g`.

Both examples create a `String -> Money` function.

### 2.2. Identity Function

The identity function takes a value and returns that exact value:

\[
id_A: A \rightarrow A
\]

In Java:

```java
Function<String, String> identity = Function.identity();
```

With respect to composition, `id` does not change the pipeline:

\[
f \circ id_A = f
\]

\[
id_B \circ f = f
\]

The identity function is useful when building pipelines with optional steps or when a default transformation of the same type is needed.

## 3. Type Compatibility Is a Connection Condition, Not the Whole Contract

A compiler can confirm that one function returns `int` and the next accepts `int`. However, the `int` type does not say whether the value is positive, within limits, or compliant with policy.

Example:

```java
Function<String, Integer> parseQuantity = Integer::parseInt;
Function<Integer, String> describeQuantity =
    quantity -> "Quantity: " + quantity;

Function<String, String> pipeline =
    parseQuantity.andThen(describeQuantity);
```

The two functions compose by type. However, `parseQuantity` can still accept a string representing a negative number. If the next step requires a positive quantity, `Integer` does not express that condition sufficiently.

We can make the contract explicit using a value object:

```java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}

Function<String, PositiveQuantity> parsePositiveQuantity =
    text -> new PositiveQuantity(Integer.parseInt(text));

Function<PositiveQuantity, String> describePositiveQuantity =
    quantity -> "Quantity: " + quantity.value();

Function<String, String> safeDescription =
    parsePositiveQuantity.andThen(describePositiveQuantity);
```

`PositiveQuantity` carries a clearer invariant. Even so, parsing can still fail if the string is not an integer; the pipeline needs an appropriate error contract if input data is untrusted.

### 3.1. Preconditions and Postconditions

Each transformation should state clearly:

- **Precondition:** conditions the input must satisfy.
- **Postcondition:** conditions guaranteed on the output when the transformation succeeds.
- **Effect:** exceptions, I/O, or state changes that may occur.

Example:

```text
parsePositiveQuantity:
  input: String
  precondition: string representing an integer
  output: PositiveQuantity
  postcondition: value > 0
  effect: may return a parse error or domain value error
```

Two functions can connect by type yet fail to connect semantically if the postcondition of the first does not satisfy the precondition of the second. In that case, you need a validator, an adapter, or a richer output type.

## 4. When Output Types Do Not Match, Use an Explicit Adapter

Suppose the first step returns `String` and the next accepts `LocalDate`:

```text
String -> ? -> LocalDate -> Integer
```

You cannot compose the two steps directly if the types are incompatible. A conversion step is needed in between:

```java
Function<String, LocalDate> parseDate = LocalDate::parse;
Function<LocalDate, Integer> dayOfMonth = LocalDate::getDayOfMonth;

Function<String, Integer> pipeline = parseDate.andThen(dayOfMonth);
```

An adapter should not be added merely to silence compiler errors. It must represent a meaningful conversion and acknowledge any potential information loss.

### 4.1. Unit Conversion

A function returning Celsius temperature should not be connected directly to a function expecting Fahrenheit if both are represented as `double`. The compiler sees compatible types, but the unit semantics differ.

You can create distinct types:

```java
record Celsius(double value) {}
record Fahrenheit(double value) {}

Function<Celsius, Fahrenheit> toFahrenheit =
    c -> new Fahrenheit(c.value() * 9.0 / 5.0 + 32.0);
```

Distinct types prevent accidentally composing two values with the same primitive type but different meanings.

### 4.2. Timezone Conversion

`LocalDateTime` contains neither a timezone nor an offset. `Instant` represents a point on the timeline. Converting between them requires a `ZoneId` or an offset rule.

Do not silently pick a default timezone when an adapter can alter the actual point in time. Pass the required context in the input or configure it explicitly.

### 4.3. Adapters That Can Fail

Parsing, currency conversion, or code verification may fail to produce a result. If an adapter can fail, its output type should reflect that, such as `Optional<B>`, `Result<B, E>`, or an equivalent error type.

Do not coerce failures into default values like 0 or an empty string if doing so erases the meaning of the error.

## 5. Composing Checks Differs from Composing Transformations

A transformation has type `A -> B`. A predicate checks whether a value `A` satisfies a condition:

\[
p: A \rightarrow Boolean
\]

Two predicates accepting the same `A` can be combined with AND or OR:

```java
Predicate<String> notBlank = value -> !value.isBlank();
Predicate<String> shortEnough = value -> value.length() <= 80;

Predicate<String> validName = notBlank.and(shortEnough);
```

This is **condition composition** on the same input, distinct from function composition where the output of the preceding step becomes the input of the next.

| Mechanism | Types | Meaning |
| --- | --- | --- |
| Function composition | `A -> B`, `B -> C` | Combines two transformations into `A -> C`. |
| Predicate conjunction | `A -> Boolean`, `A -> Boolean` | Both conditions must hold for the same `A`. |
| Predicate disjunction | `A -> Boolean`, `A -> Boolean` | At least one condition holds for the same `A`. |
| Product/tuple | `(A, B) -> C` | Combines multiple inputs into one computation. |

### 5.1. Composing Validation

A request may need checks on name, email, and age. Predicates can be combined if all conditions read the same object:

```java
Predicate<Registration> hasName =
    request -> !request.name().isBlank();

Predicate<Registration> hasValidAge =
    request -> request.age() >= 18;

Predicate<Registration> accepted = hasName.and(hasValidAge);
```

If you need to collect all errors instead of stopping at the first failing condition, Boolean predicates may not suffice. In that case, use a validator returning a list of errors or a richer result type.

## 6. Combining Multiple Inputs via Tuples or Intermediate Types

Basic composition assumes the next step receives a single output value from the previous step. However, many business operations require multiple inputs.

For example, calculating a shipping fee needs both the order and the delivery zone:

```text
Order + DeliveryZone -> ShippingFee
```

This can be modeled with a record:

```java
record ShippingContext(Order order, DeliveryZone zone) {}

Function<ShippingContext, ShippingFee> calculateFee = context ->
    feePolicy.calculate(context.order(), context.zone());
```

If two independent transformations produce two values, they can be combined into a tuple before calling the next step:

```text
Request -> Customer
Request -> OrderDraft
Customer + OrderDraft -> Order
```

The first two branches can run independently if there are no dependencies or side effects. The step creating `Order` requires both results.

### 6.1. Currying

Currying turns a multi-parameter function into a chain of single-parameter functions:

```text
(A, B) -> C
```

can be represented as:

```text
A -> (B -> C)
```

Conceptual example in Java:

```java
Function<DeliveryZone, Function<Order, ShippingFee>> feeForZone =
    zone -> order -> feePolicy.calculate(order, zone);
```

When supplying `DeliveryZone`, you obtain a function still waiting for `Order`. This technique is useful when fixing part of a configuration and reusing the transformation.

## 7. Typed Composition in Java Streams

A Stream describes a sequence of transformations over elements. Each operation has a clear type relationship.

```java
List<String> customerNames = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customer)
    .map(Customer::name)
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .toList();
```

Step by step:

```text
Stream<Order>
  filter: Order -> boolean
Stream<Order>
  map: Order -> Customer
Stream<Customer>
  map: Customer -> String
Stream<String>
  map: String -> String
Stream<String>
  filter: String -> boolean
Stream<String>
  toList: -> List<String>
```

`filter` preserves the element type `T`; `map` can change the type from `T` to `R`; `flatMap` turns each `T` into a sub-stream and flattens them into `Stream<R>`.

### 7.1. `map`: One Input Produces One Output

```java
Stream<String> names = customers.stream()
    .map(Customer::name);
```

The function `Customer -> String` matches the stream's element type `Customer`. The output is `Stream<String>`.

### 7.2. `flatMap`: One Input Produces Multiple Outputs

```java
Stream<OrderItem> items = orders.stream()
    .flatMap(order -> order.items().stream());
```

The passed function has the shape `Order -> Stream<OrderItem>`. `flatMap` flattens the sub-streams into a single stream.

If `map` were used instead of `flatMap`, the result would be `Stream<Stream<OrderItem>>`, a nested structure with a different type and meaning.

### 7.3. `filter` Is a Predicate, Not a Mapper

```java
orders.stream()
    .filter(order -> order.total().signum() > 0)
```

The predicate takes `Order` and returns `boolean`. It keeps or discards elements without changing the element type in the stream.

## 8. Composing SQL Queries and CTEs Through Relational Schemas

In SQL, a query can produce an intermediate relation with defined columns and types. The next query uses that relation as input.

```sql
WITH paid_orders AS (
    SELECT customer_id, amount
    FROM orders
    WHERE status = 'PAID'
), customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM paid_orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
WHERE total_amount >= 1000000;
```

Type relationships:

```text
orders
  | select + filter
  v
paid_orders(customer_id, amount)
  | group + aggregate
  v
customer_totals(customer_id, total_amount)
  | filter
  v
result(customer_id, total_amount)
```

The `paid_orders` CTE provides columns `customer_id` and `amount`; `customer_totals` consumes them and produces `total_amount`. Output columns and their SQL types must fit downstream expressions.

### 8.1. Relational Schema Is the Contract Between Steps

If a CTE renames a column or changes its type, consuming queries may become invalid. When designing long CTE chains, name columns clearly and select only the columns needed.

### 8.2. A CTE Does Not Necessarily Mean Materialization

A CTE names a part of a query specification. The database optimizer may inline, materialize, or rewrite the CTE depending on the engine and query semantics. Do not assume every CTE creates a physical temporary table or always runs in literal textual order.

### 8.3. Relational Joins Can Change Cardinality

A join can produce multiple rows per input row. Therefore, you must understand whether the output relation is one-to-one, one-to-many, or many-to-many. Column types may stay valid while row counts and uniqueness change.

## 9. Composing Specifications in DSLs and Configuration

A DSL often provides typed expressions or configuration blocks connected by contracts.

For example, a document-processing pipeline might describe:

```text
source("orders.json")
  |> parseJson(Order)
  |> validate(OrderSchema)
  |> selectPaidOrders()
  |> aggregateByCustomer()
  |> write("customer-totals.csv")
```

Each stage has inputs and outputs:

| Stage | Input | Output |
| --- | --- | --- |
| `source` | Path | Byte or text stream |
| `parseJson` | Text | `Order` or collection of `Order` |
| `validate` | `Order` | `Validated<Order>` or errors |
| `selectPaidOrders` | `Validated<Order>` | Set of paid orders |
| `aggregateByCustomer` | Set of orders | Aggregated set by customer |
| `write` | Aggregated set | File write side effect |

A good DSL makes the type and effect of each stage clear. If `validate` returns `Result<Order, Errors>`, the next stage must know how to handle errors or accept only validated values.

## 10. Composing Fallible Functions: `Optional`, `Result`, and `Either`

Real-world functions do not always return a value `B`. Parsing can fail; lookups can miss data; validation can return multiple errors.

Instead of hiding errors with default values, you can represent results using a wrapper type:

```text
String -> Optional<Integer>
Integer -> String
```

`Optional.map` applies the transformation when a value is present and preserves emptiness when absent:

```java
Optional<String> raw = Optional.of("42");

Optional<String> label = raw
    .map(Integer::parseInt)
    .map(number -> "Value=" + number);
```

In this example, the first `map` applies `String -> Integer`, and the next applies `Integer -> String`.

### 10.1. `map` and `flatMap` Differ When the Function Already Returns a Wrapper

Suppose a parser returns `Optional<Integer>`:

```java
Function<String, Optional<Integer>> parseOptional = text -> {
    try {
        return Optional.of(Integer.parseInt(text));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
};
```

If you use `map` on `Optional<String>`, the result becomes `Optional<Optional<Integer>>`. Use `flatMap` to avoid nested wrappers:

```java
Optional<Integer> parsed = Optional.of("42")
    .flatMap(parseOptional);
```

`flatMap` composes a transformation whose result is already inside the same `Optional` abstraction.

### 10.2. `Result` or `Either` Preserves Error Information

In libraries or languages with `Result<T, E>`/`Either<E, T>`, a transformation can return success or error. `map`/`flatMap` operations typically propagate the success branch and preserve the error unchanged.

This lets pipelines clearly express:

```text
String
  -> Result<PositiveQuantity, ParseOrValidationError>
  -> Result<OrderItem, DomainError>
  -> Result<Order, DomainError>
```

Exact `Result` semantics depend on the library, but the goal is to keep errors in the data type rather than failing the pipeline in an opaque way.

## 11. Asynchronous Composition: `thenApply` and `thenCompose`

With `CompletableFuture`, a function can return an asynchronous result:

```text
A -> CompletableFuture<B>
```

If the next step takes `B` and returns `C`, use `thenApply`:

```java
CompletableFuture<String> label =
    loadCustomer(customerId)
        .thenApply(Customer::name);
```

If the next step also returns `CompletableFuture<C>`, use `thenCompose` to flatten nested futures:

```java
CompletableFuture<OrderHistory> history =
    loadCustomer(customerId)
        .thenCompose(customer -> loadHistory(customer.id()));
```

Using `thenApply` in the second case yields `CompletableFuture<CompletableFuture<OrderHistory>>`.

Asynchronous composition also involves executors, cancellation, timeouts, exception propagation, and completion order. Type compatibility connects the pipeline, but does not by itself define those operational policies.

## 12. Composition Does Not Mean Immediate Execution

A pipeline may only describe work until a terminal operation or execution engine runs it.

Java Stream example:

```java
Stream<String> names = customers.stream()
    .filter(Customer::active)
    .map(Customer::name);
```

Intermediate operations are typically lazy. Without a terminal operation, the pipeline does not traverse the source.

In SQL, a query also describes the result. The database plans and executes it when the query is submitted. The optimizer can change the execution plan as long as guaranteed semantics are preserved.

In a DSL, a builder may construct a specification or plan; a separate engine interprets and runs it. Therefore, distinguish between:

- **Composition:** combining smaller specifications into a larger specification.
- **Evaluation:** computing the result for a specific input.
- **Execution:** performing I/O or mutating state according to a plan.

## 13. Function Composition and Side-Effect Order

For a **pure function**, the output depends only on inputs and the function causes no externally observable state changes. Composing pure functions is easy to reason about because each step simply passes a value to the next.

Example:

```java
Function<Integer, Integer> addTax = amount -> amount + amount / 10;
Function<Integer, String> format = amount -> amount + " VND";

Function<Integer, String> invoiceText = addTax.andThen(format);
```

If functions have side effects, call order becomes part of the behavior:

```java
Function<Order, Order> saveOrder = order -> {
    repository.save(order);
    return order;
};

Function<Order, Order> sendNotification = order -> {
    emailClient.send(order.customerEmail());
    return order;
};
```

Composing `saveOrder.andThen(sendNotification)` means saving the order first and then sending the notification. Reversing the order could send a confirmation email before the data is persisted.

### 13.1. Do Not Hide Side Effects in Pure-Looking Transformations

A function named `calculateTotal` that silently writes to a database makes it hard for users to understand the pipeline's impact. Use names and types that reveal effects, or separate pure calculations from commands.

### 13.2. Composition Is Ordered, Not Commutative

Composition `g ∘ f` specifies that `f` runs before `g`. You cannot arbitrarily swap it to `f ∘ g` just because the types still connect; the two orders can yield different results.

### 13.3. Separate Calculation Pipelines from Execution Pipelines

A controllable design usually has:

1. A pipeline to parse and validate data.
2. A pure pipeline to compute decisions or plans.
3. A command handler to execute transactions and side effects.
4. An event publisher to send notifications outside the transaction via an appropriate mechanism.

As a result, calculations can be composed and optimized more independently, while side effects have clear boundaries.

## 14. Associativity of Composition and Limits on Reordering

Function composition is associative:

\[
h \circ (g \circ f) = (h \circ g) \circ f
\]

This means you can change how transformations are grouped without changing the logical execution order:

```text
f -> g -> h
```

It can be grouped as `(h ∘ g) ∘ f` or `h ∘ (g ∘ f)`. However, composition is **not commutative in general**:

\[
g \circ f \ne f \circ g
\]

Even when both sides happen to have the same input/output types, order can still change the outcome.

Example:

```text
f(x) = x + 2
g(x) = x * 3
```

For `x = 4`:

- `g(f(4)) = (4 + 2) * 3 = 18`.
- `f(g(4)) = (4 * 3) + 2 = 14`.

Therefore, you may only regroup by associativity; do not reverse order without a semantic proof.

For functions with exceptions or side effects, regrouping expressions must also preserve evaluation order and error propagation according to the language/runtime.

## 15. Generic Types and Transformation Reusability

Generics allow describing transformations without writing separate code for each concrete type.

```java
Function<String, Integer> length = String::length;
Function<Integer, Boolean> positive = value -> value > 0;

Function<String, Boolean> nonEmpty = length.andThen(positive);
```

`Function<T, R>` represents a function from `T` to `R`. When composing, the compiler infers intermediate types and checks compatibility.

### 15.1. Wildcards and Variance in Composition APIs

Java APIs can use wildcards such as `? super T` and `? extends R` to allow functions accepting supertypes of `T` or returning subtypes of `R` in certain contexts.

This increases flexibility but can also make generic signatures harder to read. When designing internal APIs, prefer clear types and use wildcards when they genuinely expand safe usability.

### 15.2. Do Not Cast to Mask an Unclear Contract

If you constantly need casts to connect steps, the type boundaries may be poorly modeled. Consider:

- Creating a shared value object or interface.
- Writing a checked adapter.
- Representing multiple result variants with a sealed hierarchy.
- Splitting the pipeline by data kind.

Unchecked casts can push errors to runtime and make specifications harder to understand.

## 16. Designing Stages with Clear Contracts

A pipeline stage should have:

- A name expressing its purpose.
- Input and output types.
- Preconditions and postconditions.
- Error-handling rules.
- Side effects, if any.
- Cost or execution characteristics, if important.

Example:

| Stage | Conceptual Signature | Contract |
| --- | --- | --- |
| Parse amount | `String -> Result<BigDecimal, ParseError>` | String must represent a valid decimal number. |
| Validate positive | `BigDecimal -> Result<PositiveMoney, ValidationError>` | Amount is greater than 0 and has a currency. |
| Authorize | `Actor × Account -> Result<Permission, AccessError>` | Actor has permission on the account. |
| Calculate fee | `Transfer × FeePolicy -> Money` | Uses the correct fee policy version. |
| Persist transfer | `Transfer -> Result<PersistedTransfer, PersistenceError>` | Uses a transaction and preserves invariants. |

Early stages can be pure or data-validation only. The authorization stage depends on security context. The persistence stage has side effects and needs clear execution boundaries.

## 17. Testing Composition

Do not test only individual functions in isolation; test how they are connected as well.

### 17.1. Testing Type Signatures

The compiler verifies whether input/output types match. With generic APIs or DSLs, you can add compile tests to confirm the pipeline rejects invalid connections.

### 17.2. Testing Step-by-Step Contracts

- Valid inputs produce outputs satisfying the postcondition.
- Invalid inputs become typed errors.
- Adapters do not lose unexpected information.
- Value objects uphold invariants after construction.

### 17.3. Testing End-to-End Pipelines

For the pipeline `String -> PositiveQuantity -> OrderItem`, verify:

- Valid strings produce the right `OrderItem`.
- Non-numeric strings produce a parse error.
- Zero or negative numbers produce a validation error.
- Errors in an earlier step are not turned into misleading defaults in a later step.

### 17.4. Property-Based Testing

For pure functions, you can verify properties such as:

- Parsing then formatting preserves values within the supported domain.
- The identity function leaves inputs unchanged.
- Composition yields results equivalent to calling each function in sequence.
- Output invariants always hold for all valid inputs.

Do not assume `format(parse(x)) == x` for every string; there may be whitespace normalization, decimal formatting, or equivalent representations. Define the domain and comparison criteria first.

### 17.5. Testing Effects and Ordering

If a stage writes to a database, publishes events, or makes HTTP calls, verify:

- Side-effect order matches the contract.
- Transaction rollback/commit behavior.
- Retries do not create duplicate side effects.
- The pipeline performs no unintended I/O when merely constructing a specification.
- Cancellation and timeouts propagate properly in asynchronous pipelines.

## 18. Common Design Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Composing type-incompatible functions | Compile error or dangerous cast | Add a meaningful adapter or change the contract type. |
| Types match but meanings do not | Wrong units, currency, or timezone | Use value objects/domain types and clear preconditions. |
| Hiding parse errors with defaults | Pipeline continues with bad data | Use `Result`, `Either`, `Optional`, or typed errors. |
| Using `map` when the function returns a wrapper | Creates `Optional<Optional<T>>` or `Future<Future<T>>` | Use `flatMap`/`thenCompose` when flattening is needed. |
| Confusing predicate with mapper | Treating Booleans as transformed data | Use `filter`/`and`/`or` according to their meaning. |
| Reordering functions because types still fit | Changes the result | Keep composition order; only reorder with a proof. |
| Putting side effects inside computation functions | Hard to optimize, retry, and test | Separate pure computation from commands. |
| Overly long pipeline with no intermediate names | Hard to debug and read contracts | Name stages or extract conceptual functions. |
| Creating too many meaningless wrapper types | Increases API complexity | Create domain types only when protecting a valuable distinction. |

## 19. Workflow for Composing a Specification

When building a declarative pipeline, follow these steps:

1. **Identify initial inputs:** where does data come from and is it trustworthy?
2. **Split into small transformations:** each transformation has one clear responsibility.
3. **Write signatures:** input and output types of each operation.
4. **Check connection points:** is the previous step's output compatible with the next step's input?
5. **Check semantic contracts:** does the previous step's postcondition satisfy the next step's precondition?
6. **Choose error types:** how are parse, validation, domain, or I/O errors represented?
7. **Mark side effects:** which steps read/write databases, files, caches, or networks?
8. **Compose in the right order:** do not confuse composition with condition combination or reordering.
9. **Consider lazy/parallel execution:** which parts can the engine defer or run concurrently?
10. **Test each stage and the full pipeline:** including boundaries, errors, ordering, and side effects.

## 20. Summary of Common Composition Mechanisms

| Environment | Composition Mechanism | Role of Types |
| --- | --- | --- |
| Java `Function` | `andThen`, `compose` | Output `R` of the previous function matches input `T` of the next. |
| Java `Predicate` | `and`, `or`, `negate` | Conditions all take the same input type. |
| Java Stream | `map`, `filter`, `flatMap` | Element types transform or flatten across the pipeline. |
| `Optional`/`Result` | `map`, `flatMap` | Composes transformations that may be missing or fail. |
| `CompletableFuture` | `thenApply`, `thenCompose` | Composes synchronous or asynchronous transformations. |
| SQL/CTE | Query output becomes relation input for the next query | Column schemas and types serve as the contract between steps. |
| DSL pipeline | Stages connected via input/output contracts | The engine checks or interprets types and effects per the DSL. |

## Conclusion

Specification composition allows chaining small transformations into larger pipelines when the output type of a preceding step is compatible with the input type of the following step. Given `f: A -> B` and `g: B -> C`, composition produces a transformation `A -> C` in the order `f` then `g`. Java `Function`, `Stream`, `Optional`, `CompletableFuture`, and SQL CTEs all embody forms of type-contracted composition.

Type compatibility is a necessary condition, not a sufficient one. You must also check preconditions, postconditions, value domains, error representations, and side effects. When steps are clearly specified, pipelines are easier to test and reuse, and engines can evaluate or optimize within guaranteed semantics. Preserve composition order, distinguish it from predicate combination, and separate pure calculations from state-mutating actions so specifications stay both clear and safe.

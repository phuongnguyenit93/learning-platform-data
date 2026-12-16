# Selecting Fields, Renaming, and Type Conversion

## 1. Why Do Three Small Transformations Matter?

In **DATAFLOW_PROGRAMMING**, data passes through processing nodes along the edges of a directed graph. Each node fires when its required inputs are ready, performs a transformation, and emits results to the next node. To build pipelines, join streams, or exchange data across services, nodes must agree on the **shape, field names, types, and meaning** of data crossing their ports.

An order source might emit the following record:

```json
{
  "order_id": "O-17",
  "total_usd": "125.50",
  "currency": "USD",
  "customer_email": "buyer@example.com",
  "debug_note": "request from mobile"
}
```

The downstream node only needs:

```json
{
  "orderId": "O-17",
  "amountCents": 12550,
  "currency": "USD"
}
```

To bridge these two contracts, the pipeline performs three tasks:

1. **Select (*projection*):** keep `order_id`, `total_usd`, `currency`; drop unnecessary fields.
2. **Rename:** adopt canonical `orderId` and an intermediate name `amountUsdText` reflecting that the amount is currently a USD string.
3. **Type conversion (*cast*):** validate `amountUsdText`, parse the decimal number, and convert it to a 64-bit integer `amountCents`, ensuring exact precision in cents.

These three operations typically form the basis of a *normalize* or *adapter* node, or a chain of `select → rename → cast` nodes. They keep data from multiple sources conforming to the same port contract, prevent type mismatches, and reduce superfluous data in the pipeline.

After this lesson, you will be able to distinguish the three transformations, decide on an appropriate order, write safe conversions, integrate them into asynchronous Java pipelines or event streams, and identify common schema pitfalls.

## 2. Visualizing the Pipeline on a Directed Graph

```mermaid
flowchart LR
    A["RawOrder Source"] --> B["Select\nKeep 3 fields"]
    B --> C["Rename\nNormalize names"]
    C --> D["Convert + Validate\nUSD text → cents long"]
    D --> E["CleanOrder Input Port"]
    D -.->|"Conversion error"| F["Error branch / DLQ"]
```

Arrows indicate data dependencies: the `rename` node needs the output from `select`, and the `convert` node can only run once the record has the fields it reads. For a single record, steps in the chain must follow their order; across multiple records, independent executions can be **pipelined** or parallelized according to runtime policy.

At the function level, the transformations can be expressed as:

\[
S: RawOrder\rightarrow SelectedOrder,
\]

\[
R: SelectedOrder\rightarrow RenamedOrder,
\]

\[
C: RenamedOrder\rightarrow CleanOrder\;\text{or error}.
\]

The successful processing chain is \(C\circ R\circ S\). A **fallible conversion** is not a total function from arbitrary strings to valid amounts: the contract must define the path when data is invalid, such as failing, returning a result type, or routing the record to an error branch.

| Node | Input Fields | Output Fields | Can Fail? |
|---|---|---|---|
| `select` | Full `RawOrder` | `order_id`, `total_usd`, `currency` | Yes, if a contract-required field is missing |
| `rename` | Three selected fields | `orderId`, `amountUsdText`, `currency` | Yes, on name collision or invalid mapping |
| `convert` | Canonical names, amount still string | `orderId`, `amountCents: long`, `currency` | Yes, on parse error, wrong unit, out of range, or precision violation |

An implementation may **fuse the three nodes into one function** to reduce allocations and overhead. Whether fused or separate, rules for inputs, outputs, and errors must be documented so other nodes can compose safely.

## 3. Selecting Fields: *Projection* Keeps Only Needed Data

**Select/projection** takes a record with field set \(F\) and retains a subset \(K\subseteq F\). It can be written as:

\[
\pi_{K}(r) = \{(k,r[k])\mid k\in K\}.
\]

For the order example:

```text
Input fields:  order_id, total_usd, currency, customer_email, debug_note
Selected:      order_id, total_usd, currency
Dropped:       customer_email, debug_note
```

Select **does not rename or convert types on its own**. If `total_usd` is the string `"125.50"`, it remains a string after select. This distinguishes select from the other two operations.

### 3.1. Choices That Must Be Specified

- **Allowlist:** pass through only declared fields; safer when the source schema frequently adds new fields.
- **Denylist:** drop a fixed set of fields; new fields added by the producer may unintentionally pass through without the consumer expecting them.
- **Required vs. optional fields:** missing `order_id` must raise an error, whereas missing `debug_note` does not matter if it is already dropped.
- **Nested fields:** specify syntax such as `customer.id`, behavior when `customer` is absent, and whether output remains nested or gets flattened.
- **Copy vs. reference:** if the input object is mutable, selecting by passing the same reference can let two branches mutate shared data; immutable DTOs are safer.

For example, when keeping identifiers to join tax-calculation and shipping branches, dropping `orderId` too early makes it hard to match asynchronous results belonging to the same processing instance. Thus, distinguish **fields for final business output** from **fields for pipeline correlation, routing, or observability**.

### 3.2. Benefits and Limitations

Select can shrink record size written to the network, queues, or memory, and prevent unnecessary propagation of personal data. However, performance improves significantly only if redundant fields are removed **before the expensive step**. If the system has already loaded and deserialized the entire large record, a later select cannot undo that prior loading cost. Check whether engines support **projection pushdown** to the source.

Do not select by "keeping everything and filtering later" if the goal is restricting sensitive data: data sent to intermediate stages can still appear in buffers or logs. Designing output ports with only needed fields limits data exposure from the start.

## 4. Renaming Fields: Standardizing Interfaces Between Nodes

**Rename** changes the *identifier name* of a field while preserving its **value and type**. We define a name mapping, for example:

```text
order_id  -> orderId
total_usd -> amountUsdText
currency  -> currency (unchanged)
```

After rename, `amountUsdText` is still the string `"125.50"`; naming it `amountCents` here would be misleading because conversion to cents **has not happened yet**.

| Scenario | How to Handle |
|---|---|
| `snake_case` to `camelCase` | Map consistently; do not guess ad-hoc names |
| Two fields both mapped to `id` | Detect collision and reject or require an explicit override rule |
| Source field does not exist | Distinguish required/optional and error or use an agreed default |
| Renaming `price` to `amountCents` | Insufficient if `price` is actually in USD; unit conversion is required |
| Renaming a field used in a join | Update port contract and correlation key mapping without losing record identity |

Some engines perform rename by building a new record; others use aliases or schema metadata. Therefore, renaming in a presentation layer does not necessarily alter the network payload; verify the **field names on the wire schema** and whether consumers have been updated.

### 4.1. Uniqueness of Output Names

Suppose an input has both `customer_id` and `customerId`. If you rename `customer_id → customerId` while keeping the old field, the output could contain **two competing values for the same name**. Depending on the engine, it will reject, keep one field, or silently overwrite. A safe contract should require unique output names and define conflict policies clearly.

For a reversible rename, a **one-to-one** mapping over retained fields is easiest to test. When intentionally merging two semantically distinct fields, that is a **data transformation or precedence rule**, no longer a simple rename.

## 5. Type Conversion: Validating Data and Preserving Meaning

**Type conversion** changes the representation of a value, such as `String → long`, `String → LocalDate`, or `Integer → BigDecimal`. Unlike rename, type conversion can change the underlying representation and can be **undefined** for some input values.

| From Type | To Type | Example | Risks to Check |
|---|---|---|---|
| `String` | `long` | `"12550" → 12550` | Malformed string, whitespace, overflow |
| `String` | `BigDecimal` | `"125.50" → 125.50` | Separators, syntax, precision |
| `BigDecimal` | `long` cents | `125.50 USD → 12550` | Rounding, unit mismatch, overflow |
| `long` | `int` | `500 → 500` | Value outside `int` range |
| `String` | `boolean` | `"true" → true` | Values other than `true/false`, case sensitivity |
| `String` | `LocalDate` | `"2026-12-06"` | Wrong format, invalid calendar date |
| `String` | `Instant` | ISO-8601 with zone | Missing offset/timezone, local-time confusion |
| `String` | `enum` | `"PAID" → PAID` | Unsupported code, enum versioning |

### 5.1. Safe, Conditional, and Lossy Conversions

**Value-preserving conversion** holds for all values in a given domain: for example, `int → long` in Java preserves the integer value. However, `long → int` preserves value only when the input fits within `int` range; casting directly truncates high bits and yields unexpected results. Use `Math.toIntExact(value)` to fail explicitly on overflow.

Converting `BigDecimal` to an integer may require **rounding**. If the contract requires exact cents, avoid using `double` to multiply currency and cast. For `"125.50"` USD:

```java
BigDecimal usd = new BigDecimal("125.50");
long cents = usd.movePointRight(2).longValueExact(); // 12550
```

`longValueExact()` throws `ArithmeticException` if the result is not an exact integer or overflows `long`. For instance, `"12.345"` USD does not have an integer number of cents and fails under this rule. If business rules allow rounding, declare **decimal places and `RoundingMode`** before converting; different systems may apply different rounding rules.

### 5.2. Define Policies for Invalid Inputs

Never turn arbitrary strings into numbers or arbitrary dates into timestamps via an ambiguous cast. A conversion contract should answer:

1. How are **missing**, `null`, empty, or whitespace-only inputs handled?
2. Are syntactically invalid inputs, like `"12abc"`, rejected or replaced with a default?
3. Are negative signs, scientific notation, thousand separators, or decimal commas allowed?
4. What value range is valid, and can the operation overflow?
5. Does the conversion **lose precision**? If so, what is the rounding policy?
6. On failure, will the pipeline **fail**, route to an error branch, retry, drop the token, or halt the entire stream?

For example, Java's `Boolean.parseBoolean("yes")` returns `false` without throwing an error. If the source allows strictly `"true"` and `"false"`, validate against the allowed set before converting to avoid turning corrupted data into a fake valid value.

### 5.3. Distinguish Type from Semantics

Having `amountCents` typed as `long` is necessary, yet you also need to know the **currency unit**, `currency` code, whether negative signs are allowed, and whether taxes/fees are included. Similarly, two timestamps may both be `long` while representing **milliseconds** vs. **seconds** since Unix epoch. Renaming without unit conversion only makes discrepancies harder to spot.

## 6. Does the Order of Select, Rename, and Convert Change the Result?

There is no single mandatory order for all pipelines. What matters is that **each step reads the right field names, the right types, and preserves enough data for subsequent steps**.

The illustrative example uses `select → rename → convert` because contract changes are easy to trace:

```text
RawOrder:
  order_id:String, total_usd:String, currency:String,
  customer_email:String, debug_note:String
      |
      v select(order_id, total_usd, currency)
SelectedOrder:
  order_id:String, total_usd:String, currency:String
      |
      v rename(order_id->orderId, total_usd->amountUsdText)
RenamedOrder:
  orderId:String, amountUsdText:String, currency:String
      |
      v convert/validate(amountUsdText -> amountCents:long)
CleanOrder:
  orderId:String, amountCents:long, currency:String
```

If you want to **convert before rename**, conversion must read `total_usd` under its old name and write to the specified field. If you want to **select after convert**, ensure sensitive excess fields are not exposed to the conversion stage. An engine may reorder transformations automatically **only when it can prove they are independent and semantics-preserving**.

For example, you cannot always push select past a step computing `total = price + tax` if select drops `tax`. Nor can you swap type conversion with a filter if the filter uses string comparison, because `"10" < "2"` is true lexicographically even though `10 < 2` is false numerically.

## 7. Java 17 Implementation: Three Strongly Typed Nodes

The following example builds exactly three layers: `select`, `rename`, and `convert`. Java `record`s express port contracts; `CompletableFuture` links them into a pipeline yielding an asynchronous result. The input `total_usd` is a string representing **USD**, and the output is `amountCents: long`.

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class TransformationsDemo {
    record RawOrder(String order_id, String total_usd,
                    String currency, String customer_email, String debug_note) {}

    record SelectedOrder(String order_id, String total_usd, String currency) {}
    record RenamedOrder(String orderId, String amountUsdText, String currency) {}
    record CleanOrder(String orderId, long amountCents, String currency) {}

    static SelectedOrder select(RawOrder input) {
        Objects.requireNonNull(input, "input");
        return new SelectedOrder(
                input.order_id(), input.total_usd(), input.currency());
    }

    static RenamedOrder rename(SelectedOrder input) {
        Objects.requireNonNull(input, "input");
        return new RenamedOrder(
                input.order_id(), input.total_usd(), input.currency());
    }

    static CleanOrder convert(RenamedOrder input) {
        Objects.requireNonNull(input, "input");
        String orderId = Objects.requireNonNull(input.orderId(), "orderId").strip();
        if (orderId.isEmpty()) {
            throw new IllegalArgumentException("orderId cannot be empty");
        }
        if (!"USD".equals(input.currency())) {
            throw new IllegalArgumentException("Only USD is supported");
        }
        String text = Objects.requireNonNull(
                input.amountUsdText(), "amountUsdText").strip();
        // BigDecimal parses decimal numbers exactly without going through double.
        BigDecimal usd = new BigDecimal(text);
        if (usd.signum() < 0) {
            throw new IllegalArgumentException("Negative amount is not supported");
        }
        // No silent rounding: accept only exact whole cents within long range.
        long cents = usd.movePointRight(2).longValueExact();
        return new CleanOrder(orderId, cents, input.currency());
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<CleanOrder> future =
                    CompletableFuture.supplyAsync(() -> new RawOrder(
                            "O-17", "125.50", "USD",
                            "buyer@example.com", "request from mobile"), executor)
                    .thenApply(TransformationsDemo::select)
                    .thenApply(TransformationsDemo::rename)
                    .thenApply(TransformationsDemo::convert);

            System.out.println(future.join());
            // CleanOrder[orderId=O-17, amountCents=12550, currency=USD]
        } finally {
            executor.shutdown();
        }
    }
}
```

Save as `TransformationsDemo.java`, compile and run with JDK 17 or later:

```bash
javac TransformationsDemo.java
java TransformationsDemo
```

This example demonstrates **connecting nodes by contract**: each method accepts the exact type produced by the preceding node. Attempting to call `convert(SelectedOrder)` is rejected by Java at compile time due to incompatible signatures. `RawOrder` is created inside `supplyAsync` to simulate an asynchronous source; in a real application, it could come from an API, message queue, or database.

`thenApply` only guarantees that the callback is triggered after the preceding future completes **normally**. It does not guarantee callbacks run on separate threads. If type conversion fails, the resulting future completes exceptionally and `join()` may throw `CompletionException`. The pipeline omits retries and error branches here to stay focused on the three transformations; production systems must define recovery conditions, dropping records, or routing to a dead-letter queue.

### 7.1. Can the Order Be Changed?

In the example, `select` only picks fields and `rename` only renames them. They could be fused to construct `RenamedOrder` directly from `RawOrder`. However, you cannot call `convert` on an unrenamed record because its signature is `convert(RenamedOrder)`; nor should you skip negative, currency, or range checks just to convert faster.

Because the Java DTOs are immutable `record`s whose components are `String` and `long`, there is no shared mutation across branches in this example. If components are mutable objects, a `record` is only **shallowly immutable**; the pipeline must decide whether defensive copying is needed.

## 8. Applying the Operations Across Multiple Records: Java Stream and SQL

For a collection of records already in memory, the same transformations can be applied via `Stream.map`:

```java
List<TransformationsDemo.CleanOrder> cleaned = rawOrders.stream()
        .map(TransformationsDemo::select)
        .map(TransformationsDemo::rename)
        .map(TransformationsDemo::convert)
        .toList();
```

This snippet assumes `rawOrders` is a declared `List<TransformationsDemo.RawOrder>` and runs in a context with access to the types/methods from the previous example. `Stream.map` transforms **each element into exactly one element**; it does not automatically throttle network calls or provide asynchronous execution. If `convert` throws an error, collecting with `toList()` can fail the entire run. To continue processing other records, use a result type representing `Success/Failure`, split branches, or apply dedicated error handling.

In relational databases, select and rename correspond to SQL **projection and aliasing**:

```sql
SELECT
    order_id AS orderId,
    CAST(total_usd AS DECIMAL(18, 2)) AS amountUsd,
    currency
FROM raw_orders;
```

This is a conceptual example: column names, `DECIMAL` type, how `CAST` handles invalid values, and rounding behavior **depend on the database engine**. `amountUsd` is still decimal USD; to obtain **integer cents**, you must convert units and check precision/range per contract. Do not assume a successful `CAST` satisfies all business rules.

## 9. Running on Continuous Streams and Reactive Streams

In a continuous event-emitting pipeline, the three transformations can be a chain of `map` nodes (per-element transformations) preserving logical order:

```mermaid
flowchart LR
    P["Publisher<RawOrder>"] --> S["Select"]
    S --> R["Rename"]
    R --> C["Convert + Validate"]
    C --> D["Subscriber<CleanOrder>"]
    C -.-> E["Error / separate branch"]
```

In Java `java.util.concurrent.Flow`, the `Flow.Processor<T,R>` interface is both a `Subscriber<T>` and a `Publisher<R>`. A processor accepting `RawOrder`, emitting `CleanOrder`, and propagating **demand** from the downstream consumer to the upstream producer is one way to implement this diagram. However, merely declaring `Flow.Processor<RawOrder,CleanOrder>` **does not automatically provide select/rename/convert logic or backpressure**; the implementation must handle callbacks properly, manage buffers, and regulate `Subscription.request(n)`.

Properties to distinguish:

| Property | One-to-One Select / Rename / Convert | Other Operations |
|---|---|---|
| Output count | Typically 1 per successful input | `filter` may emit 0, `flatMap` may emit many |
| Record shape | Changes schema/names/types | `join` combines multiple inputs |
| Node activation | When one valid element arrives and capacity allows | `join` also waits for correlated branches |
| Backpressure | Must propagate through pipeline and cap in-flight items | Does not arise automatically merely from using `map` |
| Parse/conversion error | Error policy decides whether to fail or route to separate branch | An exception must never silently become a valid element |

**Do not confuse `null` with emitting no token.** In Reactive Streams, `onNext(null)` is illegal. If a record fails conversion and the system wants to **drop** it, the transformer needs `filter`-like semantics or an `Optional/Result` representation and then chooses not to emit a token; never use `null` as a skip signal. If error counts are needed, emit a dedicated error event and decide whether the error terminates the whole stream.

### 9.1. Backpressure Does Not Replace Validation

Downstream calls `request(n)` to control how many elements it receives. Demand cannot validate `orderId` or currency units. Conversely, even if every record is valid, an upstream emitting faster than downstream can still fill queues. A pipeline needs **both a data contract and a rate contract**, especially when type conversion is computationally expensive or invokes external services.

## 10. Schema Evolution, Port Contracts, and Distributed Deployment

When producers and consumers are developed by different teams, select/rename/cast often acts as a **compatibility layer** between two data versions. For example, a new producer renames `order_id` to `orderId` or changes `total_usd` from a string to a JSON number. Keeping the old mapping can cause missing-field errors, misparsing, or wrong values.

| Producer Change | Consequence | Required Action |
|---|---|---|
| Add optional field | Unused by consumer, can be ignored | Select via allowlist and verify decoder tolerates new fields |
| Rename `order_id → orderId` | Old rename cannot find source port field | Create versioned mapping or forwarding adapter |
| Change `total_usd` from string to number | `String` parser no longer matches | Select schema version, read exact JSON type, avoid uncontrolled `toString()` parsing |
| Change USD to cents while keeping field name | May multiply by 100 a second time | Change contract, field name, and conversion policy by version |
| Remove field used as `correlationKey` | Join node fails to match tokens | Retain identifier or provide a contracted replacement key |

In distributed systems, validate at the **decoding boundary** and at the conversion node. A schema registry, producer–consumer contract tests, or graph validators can catch some compatibility issues, while **semantic** changes like currency units usually require business contract tests.

When logging error events, retain helpful fields such as `eventId`, `schemaVersion`, field name, and parse error code, while avoiding logging raw payloads containing private information. If the system retries on transient errors, distinguish **deterministic data errors** (such as unparseable `"abc"`) from recoverable infrastructure errors; infinite retries on schema errors only create futile loops.

## 11. Testing the Three Transformations

For the Java example contract, design these test cases:

| Compact Input | Expected Outcome | Explanation |
|---|---|---|
| `order_id=O-17, total_usd="125.50", currency=USD` | `orderId=O-17, amountCents=12550` | Fields, names, and units normalized |
| `total_usd="0"` | `amountCents=0` | Non-negative and exact whole cents |
| `total_usd="12.345"` | Conversion error | Cannot be represented as exact whole cents |
| `total_usd="not-a-number"` | Parse error | Invalid numeric syntax |
| `total_usd="-2.00"` | Domain range error | Example contract disallows negative amounts |
| `total_usd` too large | Overflow error | `longValueExact()` guards against truncation |
| `order_id="  "` | Key validation error | Must not emit a record missing an identifier |
| `currency=EUR` | Contract error | Only USD supported; must not treat EUR as USD |
| Contains `customer_email` or `debug_note` | Absent from `CleanOrder` | Select strips out-of-contract data |

Beyond valid/invalid value tests, verify **invariants**:

- Select does not alter retained field values and does not leak dropped fields.
- Rename preserves data and produces unique output field names.
- Convert yields exact cents for every contract-valid decimal, or fails in a controlled way.
- `orderId` is preserved across stages so downstream can trace and correlate data from the same instance.
- In streaming, output token counts and error behavior match the declared contract; handling a malformed record does not leak buffers or break demand.

Note that `new BigDecimal("125.500")` is still exact to the cent; `movePointRight(2).longValueExact()` **accepts** it because trailing digits are zeros. If the contract requires *at most two decimal digits syntactically*, add string-format validation before parsing. This is the difference between a **value constraint** and a **representation constraint**.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Naming `amountCents` before converting from USD | Consumer misunderstands unit | Use clear intermediate names; convert units in a validated node |
| Dropping `orderId` in select | Cannot join two branches of the same order | Retain correlation keys until the last stage that needs them |
| Using `double` then casting to `long` for money | Precision loss or silent fractional truncation | Use `BigDecimal` and `longValueExact`, or intentional rounding |
| Calling `Boolean.parseBoolean` on arbitrary strings | Invalid strings silently become `false` | Validate allowed literals before converting |
| Renaming two fields to the same name | Overwrite or lost data | Detect duplicate target names; separate merge logic |
| Comparing only `String`/`long` types | Misses units, schema, and value domain | Define business contracts on ports |
| Dropping invalid records via `null` in Flow | Violates `onNext` and complicates handling | Use `Result` or explicit error/filter branch semantics |
| Retrying conversion errors indefinitely | Queue backlog, repeated data failures | Separate deterministic data errors from transient failures |

## 13. Hands-On Exercises

**Exercise 1 — Draw the pipeline.** Source has fields `user_id`, `age_text`, `created_at`, `debug_ip`. Target needs `userId:String`, `age:int`, `createdAt:Instant`. List each `select`, `rename`, and `convert` step, specify data to retain, and identify error cases to test.

**Exercise 2 — Identify lossy conversions.** Why should `long → int` and `BigDecimal → double` not be treated as universally safe conversions? Choose APIs or checks to reject values that cannot be converted accurately.

**Exercise 3 — Transformation order.** A pipeline receives `price` as string, `tax` as string, and `currency` as string. The next node needs `totalCents = (price+tax)` in the same currency unit. What happens if select drops `tax` before computing the total? Should type conversion happen before or after addition?

**Exercise 4 — Continuous stream.** A processor converts `RawOrder` to `CleanOrder` but occasionally encounters `total_usd="abc"`. Choose and describe a policy: fail the stream with an error, send the record to an error branch, or drop the invalid record. How does that policy affect output count and backpressure?

**Exercise 5 — Schema change check.** The producer changes `total_usd:String` to `amountCents:long` while continuing to publish on the same topic. Propose a compatibility plan so older consumers do not multiply or divide units wrongly during rollout.

### Answer Hints

- **Exercise 1:** Select `user_id`, `age_text`, `created_at`; rename `user_id → userId`, `age_text → ageText`, `created_at → createdAt`; parse `ageText` to `int`, `createdAt` to `Instant` with an explicit format/timezone. Test missing fields, out-of-range age, malformed dates, missing offset, and verify `debug_ip` is dropped.
- **Exercise 2:** `long` can exceed `int` range; use `Math.toIntExact`. `BigDecimal → double` can lose decimal precision; keep `BigDecimal` when exact decimal values are required, or check error bounds and accept per contract when conversion is unavoidable.
- **Exercise 3:** Dropping `tax` in select prevents computing the total accurately. Keep both `price` and `tax`, parse into an exact numeric representation, and add in verified units; avoid string concatenation like `"10" + "2" → "102"`.
- **Exercise 4:** Emitting `onError` terminates the stream per contract and downstream receives an error state; routing to an error branch or filtering drops items from the main stream, reducing main-branch outputs and requiring coordinated demand and inter-branch buffering.
- **Exercise 5:** Define the new schema/version and unit explicitly; temporarily keep the old field or deploy a versioned adapter, testing new producer with old consumer and vice versa. Remove `total_usd` only after all consumers have migrated.

## 14. Summary

**Select** decides which fields are kept, **rename** standardizes names without altering values, and **type conversion** changes representation and may require validation, loss control, or error reporting. Composing dataflow nodes is safe only when data types, schemas, units, correlation keys, and activation rules agree across every port.

In **DATAFLOW_PROGRAMMING**, these three transformations commonly appear at source boundaries, in adapters, and before stream joins. When implementing with `CompletableFuture` or Reactive Streams, keep each node's contract clear, preserve record identity, handle conversion errors deliberately, and control backpressure in continuous pipelines. These practices keep data flowing meaningfully, reusably, and ready to scale to distributed execution.

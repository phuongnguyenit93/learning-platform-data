# Port Data Types and Node Composability

## 1. Why Do Dataflow Graphs Need Data Contracts?

In **DATAFLOW_PROGRAMMING**, nodes execute transformations once the data they depend on is ready. A directed edge connects an output of an upstream node to an input of a downstream node. However, **having an edge does not mean two nodes can exchange data correctly**: they must also agree on value types, the meaning of each field, activation rules, error representation, and conditions under which data flows across.

Suppose a `parseOrder` node outputs the total amount as a string `"12500"`, while a `charge` node expects a `long` amount in **USD cents**. Connecting the two nodes directly can cause a compile-time type error or a runtime conversion failure. Even if both pass `long`, `12500` might be interpreted by the sender as cents and by the receiver as **dollars**; the program still runs, but charges 100 times too much. That is why a **data contract** must cover both technical types and data semantics.

This is the core focus of the **Data and Contracts** chapter: learning how to define input/output ports, verify **composability**, add **adapters**, and preserve contracts when building pipelines, joining streams, scheduling, applying backpressure, or scaling to distributed processing with `CompletableFuture` and Reactive Streams.

By the end of this lesson, you should be able to:

- Describe a node's input/output contract, including types, structure, units, and data validity rules.
- Decide when two ports can be connected directly and when a converter/adapter node must be inserted.
- Distinguish **data type** compatibility, **semantic** compatibility, and **execution protocol** compatibility.
- Verify contracts in an asynchronous Java graph or a Reactive Streams pipeline.
- Design ways to detect failures when schemas change or when composing nodes maintained by different teams.

## 2. Nodes, Ports, Edges, and Type Signatures

A node is a unit of processing. Each node can have multiple **input ports** and **output ports**. An edge specifies which **output port** sends data to which **input port**; knowing that two vertices are connected is not enough if they have multiple ports with different types.

```mermaid
flowchart LR
    R["Read order\nout: RawOrder"] -->|"RawOrder"| V["Validate and normalize\nin: RawOrder\nout: ValidatedOrder"]
    V -->|"ValidatedOrder"| C["Compute charge\nin: ValidatedOrder\nout: ChargeRequest"]
    C -->|"ChargeRequest"| S["Send request\nin: ChargeRequest"]
```

The type signature of a simple node can be written as:

\[
f: T_{in} \rightarrow T_{out}.
\]

For a node with multiple inputs:

\[
g: (T_1,T_2,\ldots,T_n) \rightarrow R.
\]

An edge `f.out → g.in1` must satisfy the requirements of port `g.in1`, starting with compatibility between **the type `f` emits** and **the type `g` accepts**. If a port carries a multi-element stream, the node's signature must also describe the rules by which elements are consumed.

| Component | What must be defined | Example |
|---|---|---|
| Input port | Name, type, required input cardinality | `charge.order: ValidatedOrder` |
| Output port | Name, result type, possible multiple output kinds | `validate.ok: ValidatedOrder` |
| Edge | Source port, target port, handoff rules | `validate.ok → charge.order` |
| Node signature | Mapping from input types to output types | `parse: RawOrder → ValidatedOrder` |
| Activation semantics | When the node is allowed to consume data | Both branches present for `orderId` |
| Completion/error semantics | Success, failure, cancellation, or end of data | `Receipt` or `ValidationError` |

**Not every node has one input and one output.** A *fork* node may emit the same value to multiple ports; a *join* node may require one token from each port; a *filter* node may emit no token for a given input. Port contracts must describe all of these cases.

## 3. Type Contracts: Layers That Need Verification

A data type is not merely a name like `String`, `long`, or `Order`. In practice, there are multiple layers of checks with different levels of guarantees:

| Contract layer | Question to answer | Example failure |
|---|---|---|
| **Language-level type** | Does the value match the type accepted by the API? | Passing `String` into a `long` port |
| **Structure/schema** | Are required fields present with the right names and field types? | Missing `orderId`, `amountCents` is a string |
| **Value domain** | Does the value satisfy constraints? | Negative amount, blank ID, unknown currency code |
| **Units and meaning** | Do both sides interpret it the same way? | USD cents interpreted as USD |
| **Null/absent values** | How are missing values represented and handled? | `null` passed to an API requiring non-null |
| **Schema version** | Can both ends read each other's version? | Producer drops a field required by consumer |
| **Temporal/correlation** | Do records belong to the same key, window, or processing turn? | Tax from order A joined with shipping from order B |
| **Execution contract** | Single value or stream? Backpressure, errors, completion? | Node expects a single result but source emits unboundedly |

For example, a business contract might explicitly state:

```yaml
port: charge.request
type: ChargeRequest
fields:
  orderId: "non-empty string"
  amountMinor: "signed 64-bit integer, >= 0"
  currency: "ISO currency code; USD in this example"
semantics:
  amountMinor: "USD cents"
  correlationKey: orderId
  cardinality: "one request per logical order attempt"
  nullable: false
```

This is an **illustrative contract sketch**, not a standard schema ready to feed directly into a validator without further definition. Constraints like *non-empty* and currency units must be translated into actual validation code or a schema format that supports them. Using `long` avoids many floating-point rounding errors compared to `double` for integer minor-unit amounts, though overflow policies and rounding rules during calculations are still required.

### 3.1. `null`, Optional, Error, and No Token Are Four Different States

Suppose a node looks up a shipping address. We must distinguish:

- **Valid value:** a concrete `Address` exists.
- **Valid not-found:** a `NotFound` result or `Optional.empty()` per the contract.
- **Computation error:** lookup failed due to a timeout or unreachable service.
- **No token emitted:** a branch was filtered out or has not yet reached emission time.

If all of these are collapsed into `null`, the downstream node cannot tell whether to keep waiting, use a default, report an error, or skip. With `CompletableFuture<T>`, a future can complete normally with `null` if the contract allows it, or complete exceptionally; the two cases differ. With `Flow`/Reactive Streams, `onNext(null)` is **invalid**, so an explicit result type or event must be used to represent absence of a value.

## 4. Rules for Connecting Two Ports Directly

Suppose the output port has type \(T_{out}\), and the input port requires \(T_{in}\). In a language with **subtyping**, the usual condition for a direct connection is:

\[
T_{out}\; <: \;T_{in}
\]

This means every value produced by the output port can be safely accepted by the input port under the language's type assignment rules. The notation \(<:\) denotes the subtype relation; some type systems have different conversion rules, so practical checks must follow the actual API and data representation.

Example in Java:

```java
Number number = Integer.valueOf(42);  // Valid: Integer is a Number
// Integer exact = number;            // Invalid without checking/casting
```

An `Integer` producer can supply values to a consumer accepting `Number`. The reverse direction is **not guaranteed safe**: a `Number` producer could emit a `Double`, which an `Integer` consumer cannot handle.

| Output port | Input port | Connect directly? | Reason |
|---|---|---|---|
| `Integer` | `Number` | Usually yes | `Integer` is a subtype of `Number` |
| `Number` | `Integer` | Not guaranteed | Not every `Number` is an `Integer` |
| `ValidatedOrder` | `ValidatedOrder` | Yes by type | Still must check data rules and version |
| `RawOrder` | `ValidatedOrder` | No | Requires parsing, validation, and normalization |
| `Long` in cents | `Long` in USD | Java-type compatible, **semantically wrong** | Must convert units according to rules |
| `Publisher<Order>` | `Subscriber<Order>` | Connectable via `subscribe` | Requires a `Flow`-compliant implementation |
| `Publisher<Order>` | `Subscriber<Receipt>` | No | Different element types; needs `Processor<Order,Receipt>` |

Lossy conversions should not be allowed implicitly: `long → int`, `BigDecimal → double`, timezone-aware timestamp → timezone-less string, or dropping required DTO fields. If the contract permits a conversion, make it **explicit as an adapter node** with clear validation and error handling.

### 4.1. Compile-Time vs. Runtime Type Checking

With Java generics and explicit signatures, many port-wiring errors are caught at compile time. For example, `Function<RawOrder, ValidatedOrder>` cannot inadvertently receive a `Receipt` when types mismatch. However, if the graph is loaded from YAML/JSON, mapped via reflection, or sent over a network, **the compiler cannot see the full final structure**. In such cases, the graph builder or runtime must validate schemas and contracts before wiring or issuing tokens.

Even when static type-checking succeeds, rules like `amountCents >= 0`, `currency == "USD"`, or non-blank `orderId` still need a **validation** step if they are not already enforced by a properly constructed domain type.

## 5. Connecting Nodes with Adapters to Keep Boundaries Clear

An adapter is a node that transforms types or semantics so two ports become compatible. Consider a pipeline receiving raw data from an API:

```mermaid
flowchart LR
    R["RawOrder\namount = string"] --> A["Parse + validate\nRawOrder → ValidatedOrder"]
    A -->|"ValidatedOrder, USD cents"| B["BuildCharge\nValidatedOrder → ChargeRequest"]
    B -->|"ChargeRequest"| C["Charge service"]
    A -->|"validation error"| E["ValidationError sink"]
```

Adapters are appropriate when:

1. **Technical type conversion** such as `String → long`, `JSON → Order`, or `Instant → ISO-8601 string` according to explicit rules.
2. **Semantic normalization** such as currency units, timezones, scales, coordinate systems, or status code normalization.
3. **Schema adaptation** between two versions that can be made compatible via mapping.
4. **Result wrapping** into a sum result type (`Success`/`Failure`) or splitting into `ok/error` ports.

Conversion can fail: `"12x00"` is not a valid integer; a number may overflow `long`; data may be missing a required field. An adapter should return a structured error or emit an event to an error port instead of fabricating a fake value for downstream calculation.

**Keeping adapters small, independently contracted, and testable** makes it easy to rewire nodes when a source changes. Avoid scattering identical parsing/unit-conversion logic across multiple consumers, because implementations will gradually drift apart.

## 6. Joining Multi-Input Nodes: Matching Types Still Require Matching Turns

In dataflow, merging inputs requires not only compatible types, but also **matching correlation keys**. Suppose calculating the total amount requires tax and shipping fees:

```mermaid
flowchart LR
    O["Order"] --> T["Tax\nout: TaxResult"]
    O --> S["Shipping\nout: ShippingResult"]
    T -->|"TaxResult(orderId)"| J["Join / Total\nin: TaxResult + ShippingResult"]
    S -->|"ShippingResult(orderId)"| J
    J --> R["Invoice"]
```

We can define the signature:

\[
total: (TaxResult, ShippingResult) \rightarrow Invoice.
\]

But if `TaxResult(orderId=A)` arrives before `ShippingResult(orderId=B)`, simply having two inputs with the right types is **not enough** to compute an invoice. The `total` node also needs a **join contract by `orderId`**, and may need to verify the same calculation version, currency, data version, or time window.

| Join pattern | Input types | When can it emit a result? |
|---|---|---|
| **AND-join** | One value on each required port | Complete set of data for matching key/turn |
| **Merge** | Usually a shared element type or sum type | Any branch emits a valid token |
| **Zip** | Two streams `A`, `B` | Next element available from both sources |
| **Combine latest** | Two streams `A`, `B` | Once each source has a first value, emits whenever either changes |
| **Filter** | `T` in, `T` out | May emit 0 or 1 element per input |

A `merge` of `PaymentAccepted` and `PaymentRejected` can use a **sum type** like `PaymentEvent` with two variants. Avoid cramming both states into one DTO full of nullable fields that leaves downstream unsure which combinations of fields are valid.

### 6.1. Sum Types and Branch Selection in Java

Java 17 supports `sealed interface` and `record`, letting you represent a finite set of states cleanly:

```java
sealed interface PaymentEvent permits PaymentAccepted, PaymentRejected {}

record PaymentAccepted(String orderId, String receiptId)
        implements PaymentEvent {}

record PaymentRejected(String orderId, String reason)
        implements PaymentEvent {}
```

A consumer of the `PaymentEvent` port can handle each variant without assuming every event has a `receiptId`. When designing the contract, you must still specify when each event kind is emitted and how adding new states later will affect consumers.

## 7. Java 17 Example: A Type-Checkable Pipeline

The following example builds a pipeline for **a single order**, consisting of `RawOrder → ValidatedOrder → Receipt`. `RawOrder.amountCents` is a decimal string representing **USD cents** to illustrate type conversion; issuing a receipt in `issueAsync` is simulated and does not perform an actual payment.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;

public class PortContractDemo {
    record RawOrder(String orderId, String amountCents, String currency) {}
    record ValidatedOrder(String orderId, long amountCents, String currency) {}
    record Receipt(String orderId, long amountCents, String currency) {}

    static ValidatedOrder validate(RawOrder raw) {
        Objects.requireNonNull(raw, "raw order");
        if (raw.orderId() == null || raw.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (!"USD".equals(raw.currency())) {
            throw new IllegalArgumentException("Only USD is supported");
        }
        if (raw.amountCents() == null ||
                !raw.amountCents().matches("[0-9]+")) {
            throw new IllegalArgumentException("Invalid amountCents");
        }

        // parseLong rejects numbers beyond signed 64-bit range.
        long cents = Long.parseLong(raw.amountCents());
        return new ValidatedOrder(raw.orderId(), cents, raw.currency());
    }

    static CompletableFuture<Receipt> issueAsync(
            ValidatedOrder order, ExecutorService executor) {
        return CompletableFuture.supplyAsync(
                () -> new Receipt(
                        order.orderId(), order.amountCents(), order.currency()),
                executor);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Function<RawOrder, ValidatedOrder> validator =
                    PortContractDemo::validate;

            CompletableFuture<Receipt> result =
                    CompletableFuture.completedFuture(
                            new RawOrder("O-17", "12500", "USD"))
                    .thenApply(validator)
                    .thenCompose(order -> issueAsync(order, executor));

            System.out.println(result.join());
            // Receipt[orderId=O-17, amountCents=12500, currency=USD]
        } finally {
            executor.shutdown();
        }
    }
}
```

Save as `PortContractDemo.java`, compile/run with JDK 17 or later:

```bash
javac PortContractDemo.java
java PortContractDemo
```

In this example:

- `validate` accepts strictly `RawOrder`, checks constraints, and creates `ValidatedOrder`; **on error**, it throws an exception and the resulting future completes exceptionally.
- `thenApply(validator)` represents a synchronous transformation node that runs once the prior value is available; Java checks type compatibility at compile time.
- `thenCompose(order -> issueAsync(...))` represents a node returning a `CompletableFuture<Receipt>` that depends on the validated output and flattens the asynchronous future.
- The final result has type `CompletableFuture<Receipt>`, so a subsequent node expecting `Receipt` can be chained with `thenApply`; if the next node expects `TaxResult`, Java detects the type mismatch when edges are written with strict signatures.

The example intentionally omits complex error-handling structures so the data path stays clear. When data is invalid, `join()` throws `CompletionException` wrapping the cause. In real applications, define an error port or explicit result model to decide whether records are repaired, dropped, routed to an error queue, or reported back to the caller.

### 7.1. Why Generics Do Not Replace Business Contracts

`ValidatedOrder` represents constraints checked at construction time. However, `long` **does not inherently know** it represents cents, `String` **does not know** it is a currency code, and a Java object could be constructed through another path if permitted. If every node uses a generic `Map<String,Object>` or `Object`, connecting ports becomes flexible but loses compile-time type checking. Good design favors explicit data types, validating constructors/factories, and adapters at untrusted boundaries.

## 8. Single-Value Types Differ from Stream Types

A dataflow graph can process **one result per invocation** or **multiple sequential elements**. The two protocols have different requirements:

| Form | Common types | Additional contract |
|---|---|---|
| Synchronous value | `T` | Input is present, returns `R` or error |
| One-shot async result | `CompletableFuture<T>` / `CompletionStage<T>` | Normal completion, exceptional completion, cancellation, or timeout |
| Multi-element stream | `Flow.Publisher<T>` | `onNext`, `onError`, `onComplete`, `request(n)`, `cancel()` |
| Stream transformer | `Flow.Processor<T,R>` | Consumes `T`, emits `R`, propagates demand per implementation |

With `java.util.concurrent.Flow`, a producer of type `Flow.Publisher<RawOrder>` can emit elements to a `Flow.Subscriber<? super RawOrder>`. To connect to a consumer accepting `ValidatedOrder`, you need a processor capable of **reading `RawOrder` and emitting `ValidatedOrder`**:

```java
// Typed wiring sketch: requires objects properly implementing Flow.
Flow.Publisher<RawOrder> source = /* ... */;
Flow.Processor<RawOrder, ValidatedOrder> validator = /* ... */;
Flow.Subscriber<ValidatedOrder> sink = /* ... */;

source.subscribe(validator);
validator.subscribe(sink);
```

The snippet above is **typed pseudocode**, not a standalone compilable Java program because `/* ... */` stands in for concrete implementations. `Flow.Processor<T,R>` extends both `Flow.Subscriber<T>` and `Flow.Publisher<R>`; merely declaring a `Processor` type **does not automatically implement** callbacks and demand propagation. A real processor must obey the `Flow` contract: propagate demand from downstream to upstream under an appropriate policy, manage buffers, and emit completion and error signals properly.

**Type-safe does not mean stream-safe:** a `Publisher<Order> → Subscriber<Order>` edge has matching types, yet if the publisher ignores `request(n)`, emits `null`, or emits after `onComplete`, it still violates the protocol. If the source is faster than the sink, there must be backpressure or limits on buffering/in-flight work. If a source completes or fails, downstream must know when no more tokens will arrive.

## 9. Schema Compatibility When Nodes Run Across Multiple Processes

In distributed systems, data is typically serialized using JSON, Protobuf, Avro, or another format. Two processes may both define `Order` in source code yet run **two different schema versions**. In that case, edge correctness depends on the **wire contract** and actual decoding rules, not just Java class names.

Suppose producer and consumer exchange:

```json
{
  "orderId": "O-17",
  "amountCents": 12500,
  "currency": "USD"
}
```

| Producer schema change | Risk to old consumer | Careful rollout approach |
|---|---|---|
| Add optional field | Old consumer may not recognize new field | Check how format/decoder handles unknown fields |
| Rename `amountCents` | Old consumer may lose a required field | Keep old name or provide adapter/alias if format supports |
| Change numeric type to string | Old parser may fail to read | Planned versioning, test contracts before deployment |
| Remove `currency` field | Consumer may not know the unit | Keep field or define an agreed default beforehand |
| Change `amountCents` meaning to USD | **Business bug even when type/schema still matches** | Avoid silent semantic changes; use a new name/type/contract version |

The terms **backward compatibility** and **forward compatibility** require stating the direction: *new producer → old consumer* and *old producer → new consumer* are **two distinct checks**. There is no universal rule that "adding a field is always safe" for every format, decoder configuration, and data constraint.

A reliable contract change workflow includes: declaring schema versions, deciding which component deploys first, testing compatibility against versions actually running in production, deploying transitional bridges when needed, and retiring old paths only after corresponding consumers have migrated. All assumptions about defaults, units, new enum values, and missing-field behavior must be documented in the contract.

## 10. Verifying Connections at Each Stage

To catch errors early, composability can be verified in layers:

| Stage | What to check | Example |
|---|---|---|
| **Graph design** | Required ports satisfied, edge direction correct, type/schema compatible | Do not wire `RawOrder` into `charge.request: ChargeRequest` |
| **Compilation** | Generic signatures, constructors/factories, and return types | `Function<RawOrder,ValidatedOrder>` matches at both ends |
| **Runtime startup** | Producer/consumer schemas, versions, serializer configuration | `OrderV2` decodes cleanly in current consumer |
| **Data ingress** | Actual type/format, required fields, value domain, units | Valid amount and supported currency code |
| **Token join** | Matching key/session/turn, required inputs present | `TaxResult(O-17)` joins only with `ShippingResult(O-17)` |
| **Stream execution** | Demand, buffers, errors, completion, cancellation, and ordering | Do not emit beyond requested demand |

These checks address different classes of failures. A graph builder that checks only type equality can miss blank `String`s, null values, wrong units, or incompatible new versions.

### 10.1. Producer–Consumer Contract Testing

Build a minimal test suite around **port boundaries**, rather than testing processing functions in isolation:

1. **Valid cases:** valid producer data is accepted by consumer; output has the right type and semantics.
2. **Type/schema errors:** missing fields, wrong field types, renamed fields; failures caught at the boundary.
3. **Semantic errors:** negative amounts, unsupported units, wrong timezone dates, or mismatched keys.
4. **Absent values:** distinguish `null`, valid not-found results, branches emitting no token, and failed futures.
5. **Version upgrades:** new producer with old consumer, old producer with new consumer, and enum changes.
6. **Stream and load:** out-of-order events, redelivered tokens, upstream faster than downstream, mid-stream cancellation.

For distributed data, retain representative payload samples and test serialization/deserialization on **both sides**, because the serializer and schema policy themselves govern many compatibility failures. Use safe message identifiers for tracing instead of logging full sensitive payloads.

## 11. Practice Exercises

**Exercise 1 — Evaluate compatibility.** A port `report.amount` emits a `long` in **cents**, while `invoice.amount` accepts a `long` in **USD**. Are the two ports Java-type compatible? Should they be connected directly? Propose a new contract clarifying units and the conversion step.

**Exercise 2 — Identify required adapters.** Design the pipeline `String JSON → OrderDTO → ValidatedOrder → ChargeRequest`. Identify which boundary performs parsing, which validates value domains, and what happens if the payload lacks `currency`.

**Exercise 3 — Keyed stream join.** Branch A emits `TaxResult(orderId)`, branch B emits `ShippingResult(orderId)`. Tokens arrive in order: `tax(A)`, `shipping(B)`, `tax(B)`, `shipping(A)`. How should the `invoice` node retain data and trigger?

**Exercise 4 — Generics in Java.** Consider an `Integer` producer and a `Number` consumer, then reverse to a `Number` producer and an `Integer` consumer. Explain the compatibility direction and when an adapter/runtime check is required.

**Exercise 5 — Version compatibility.** Producer `OrderV2` drops `amountCents` and adds `amount` as a string. Consumer `OrderV1` requires `amountCents: long`. Identify the failure, migration plan, and test cases needed before rollout.

### Suggested Answers

- **Exercise 1:** Compatible on the `long` type, but incompatible on units. Use explicit types/field names such as `amountCents` and `amountUsd`, or a `Money` type holding `currency` and minor-unit value; if conversion is needed, use an adapter with explicit rounding rules and valid ranges.
- **Exercise 2:** Parse JSON into DTO; validate input data to build `ValidatedOrder`; map to `ChargeRequest` with contract-compliant units and fields. Missing `currency` must fail validation or follow an agreed default, never be guessed.
- **Exercise 3:** Retain tokens keyed by `orderId`; when `tax(B)` arrives, join with `shipping(B)`, and when `shipping(A)` arrives, join with `tax(A)`. Consume each matching token pair once per valid processing turn.
- **Exercise 4:** Passing `Integer` to `Number` is safe; passing `Number` to `Integer` is not guaranteed. If the consumer strictly needs `Integer`, perform runtime value checking/conversion via an adapter with a rejection or rounding policy.
- **Exercise 5:** The new producer no longer supplies a field required by the old consumer, risking decode/validation errors. Keep the old field during a transition period or add a V2→V1 adapter, test both rollout directions and old/new payloads, and retire V1 dependencies only afterward.

## 12. Summary

**Node composability in dataflow is governed by port contracts**: output types must match input types; structure, value domains, units, and semantics must align; and correlation keys, firing, error, and stream rules must also be compatible. Compile-time type checking catches many bugs, but does not replace runtime boundary validation and schema checks.

When building pipelines in **DATAFLOW_PROGRAMMING**, define ports and contracts first, wire compatible pairs directly, insert adapters wherever conversion is needed, and verify execution conditions such as `join`, `merge`, `CompletableFuture`, and Reactive Streams demand. This keeps graphs modular by node, scalable to distributed execution, and able to detect data mismatches before errors propagate to final stages.

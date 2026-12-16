# Schema Transformation and Ingress Contract Validation

In **dataflow** programming, each node receives data from input edges, transforms it, and passes results to downstream nodes. An edge operates reliably only when both sides agree on **what structure the data has, which fields are required, what types and units are used, which values are valid, and how contract violations are handled**. That set of rules is called a **data contract**.

In real-world systems, data providers may rename fields, switch numbers from strings to numeric types, add schema versions, or emit invalid events. If raw data flows straight into business nodes, errors can propagate across branches, corrupt joins, halt entire pipelines, or silently yield wrong results. Therefore, **schema transformation and ingress contract validation** are typically placed near the boundary where data enters a pipeline.

This lesson belongs to the **Data and Contracts** chapter of the `DATAFLOW_PROGRAMMING` module. We will build an ingestion path with versioned data, validation, and normalization into an internal schema; examine error-handling choices and schema evolution; and implement it in Java so it can later plug into `CompletableFuture`, Reactive Streams, or distributed systems.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **schema**, **data contract**, **structural validation**, **representation transformation**, and **business invariant validation**.
2. Design a node converting multiple source schemas into **one canonical internal model**.
3. Define explicit policies for missing fields, `null`, wrong types, wrong units, unsupported versions, duplicates, and invalid data.
4. Explain compatibility directions during schema evolution and how to release changes without breaking running consumers.
5. Separate accepted data from rejected data in a pipeline while observing input quality and controlling resources.

## 1. The Practical Problem: Same Meaning, Multiple Schemas

Suppose a pipeline receives order events from two versions of a sales system.

**Version 1 events** use `snake_case` field names, with quantity and unit price encoded as strings:

```json
{
  "schemaVersion": "1",
  "data": {
    "order_id": "ORD-42",
    "qty": "2",
    "unit_price_vnd": "120000",
    "created_at": "2026-12-06T11:30:00+07:00"
  }
}
```

**Version 2 events** rename fields and use JSON numeric types:

```json
{
  "schemaVersion": "2",
  "data": {
    "orderId": "ORD-43",
    "quantity": 1,
    "unitPriceVnd": 85000,
    "occurredAt": "2026-12-06T04:31:00Z"
  }
}
```

Both events describe an order, yet they **do not share the same input schema**. If the pricing node reads only `quantity`, it will fail to understand `qty`. If it treats `"2"` as a number without checking, conversion errors can strike mid-processing. If timezone offsets in `created_at` are stripped, event ordering and time windows can be computed wrongly.

We want downstream business nodes to receive **one canonical type**, for example:

```text
OrderEvent(
    orderId: String,
    quantity: int,
    unitPriceVnd: long,
    occurredAt: Instant
)
```

For version 1, the output is `OrderEvent("ORD-42", 2, 120000, 2026-12-06T04:30:00Z)`. For version 2, the output is `OrderEvent("ORD-43", 1, 85000, 2026-12-06T04:31:00Z)`. The rest of the pipeline no longer needs to recognize each source version.

### Processing Graph at the Boundary

```mermaid
flowchart LR
    A["Event source v1/v2"] --> B["Decode envelope and identify version"]
    B --> C{"Source schema valid?"}
    C -->|"Yes"| D["Transform to canonical OrderEvent"]
    D --> E{"Business invariants valid?"}
    E -->|"Yes"| F["Pricing / join / persist pipeline"]
    C -->|"No"| R["Rejected data channel"]
    E -->|"No"| R
    R --> G["Record error code, emit metrics, controlled reprocessing"]
```

This is a **logical graph**. Nodes may run in the same process via futures or across separate machines. The rejection branch needs a bounded path and explicit policy; never default to dumping all bad records into an unbounded queue.

## 2. How Does a Schema Differ from a Data Contract?

A **schema** describes shape and data types: field names, `required`, number/string/array types, nested structure, and constraints expressible in the schema language. A **data contract** is broader: beyond schemas, it establishes meaning and behavior between emitter and receiver.

| Contract aspect | Example | Why needed? |
| --- | --- | --- |
| **Structure** | Has `orderId`, `quantity`, `unitPriceVnd`, `occurredAt` | Prevents missing-field errors when nodes read data. |
| **Data types** | `quantity` is integer; `occurredAt` is datetime string with offset | Avoids ambiguous implicit conversions. |
| **Invariants** | `quantity > 0`, non-negative unit price | Stops nonsensical data from entering calculations. |
| **Units and meaning** | `unitPriceVnd` is in **VND**, not thousands of VND | Prevents financial scale errors even when values are numeric. |
| **Version** | `schemaVersion = "1"` or `"2"` | Selects the right decoder/transformer. |
| **Uniqueness/correlation** | `orderId` identifies the order; `eventId` supports deduplication | Ensures accurate branch joins and retries. |
| **Time** | `occurredAt` is when the event happened, with clear timezone | Computes event windows and ordering. |
| **Errors and operations** | Returns `INVALID_QUANTITY`; routes bad records to a side stream | One malformed record does not have to halt the whole stream. |
| **Compatibility** | Consumer supports v1/v2 during transition | Lets producer and consumer upgrade independently. |

Adding a `total` field to JSON does not specify whether it is **pre-tax or post-tax**, in **dong or cents**, or whether shipping is included. Such meanings must be documented and checked at the application level whenever schema tools cannot express them.

### Three Validation Layers to Separate

1. **Structural validation:** can the payload be decoded, is the version supported, are required fields present, and are types right?
2. **Schema normalization/transformation:** rename `order_id` to `orderId`, parse numeric strings into integers, normalize timestamps to `Instant`, construct the internal type.
3. **Semantic/domain validation:** `quantity` must be positive, `orderId` matches format, `unitPrice × quantity` does not overflow, timestamps satisfy business policies.

In practice, several steps may live in one function, yet **error reporting and responsibilities should stay distinct**. `"abc"` failing integer parsing is a representation error; `0` parsing as an integer yet failing order quantity rules is a business error.

## 3. Describing a Testable Canonical Contract

After transformation, canonical data can be serialized to JSON and validated against a JSON Schema. Illustrative example using JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "quantity", "unitPriceVnd", "occurredAt"],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[0-9]{1,12}$"
    },
    "quantity": { "type": "integer", "minimum": 1, "maximum": 10000 },
    "unitPriceVnd": { "type": "integer", "minimum": 0 },
    "occurredAt": { "type": "string", "format": "date-time" }
  },
  "additionalProperties": false
}
```

This schema enforces a **strict policy** on canonical data: forbidding unknown fields, listing mandatory fields, and rejecting zero/negative quantities. In real systems, strictness toward unknown fields requires judgment: some systems intentionally allow extensible metadata while keeping core business fields strictly enforced.

Note that `format: "date-time"` may be treated by validators as an **annotation** unless format assertion is enabled per configuration/dialect. When timestamps are mandatory constraints, use a validator configured to enforce formats or parse with a date-time library; never assume `format` in JSON Schema automatically verified the input.

**A schema alone cannot prove arithmetic correctness.** For instance, `unitPriceVnd` is a non-negative integer, yet `quantity × unitPriceVnd` may overflow `long`. Overflow checks, rounding policies, and cross-field consistency must be enforced at the appropriate processing layer.

## 4. Designing Controlled Schema Transformations

The key is **normalizing into a well-defined internal type** so subsequent nodes operate exclusively on that type.

| Source v1 | Source v2 | Canonical data | Transformation rule |
| --- | --- | --- | --- |
| `order_id` (string) | `orderId` (string) | `orderId: String` | Trim/normalize whitespace per policy and verify format. |
| `qty` (numeric string) | `quantity` (JSON integer) | `quantity: int` | Parse strictly, validate type and range. |
| `unit_price_vnd` (numeric string) | `unitPriceVnd` (JSON integer) | `unitPriceVnd: long` | Preserve **VND** unit, reject non-integer/out-of-range values. |
| `created_at` (ISO 8601 with offset) | `occurredAt` (ISO 8601 with offset) | `occurredAt: Instant` | Parse and convert to UTC absolute instant. |

### Safe Conversions vs. Lossy Conversions

- `"2"` → `2` is safe **when** the string is a valid integer format, within bounds, and units are explicit.
- `2026-12-06T11:30:00+07:00` → `2026-12-06T04:30:00Z` preserves the **exact instant**. If the input is merely `2026-12-06 11:30:00` without an offset, never assume UTC without an explicit contract.
- `"120000.50"` → `120000` by truncation **loses money**. If the contract mandates integer VND, reject it or require explicit rounding rules from the source.
- A price originally in **thousands of VND** must be multiplied by `1000` under control; renaming the field without converting units introduces massive scale errors.
- `null`, **absent** fields, and `""` (empty strings) can carry three distinct meanings. Never silently turn all of them into `0` or an arbitrary default.

In the *dataflow* model, these rules form **the contract of the edge connecting nodes**. For example, `LegacyOrder → Normalize` admits v1 records, while `Normalize → Calculate` admits only valid `OrderEvent`s. If a downstream node has to parse `qty` itself, the normalization boundary has been breached.

### Missing Fields, Unknown Fields, and Default Values

A simple policy for the order example:

| Case | Illustrative policy | Reason |
| --- | --- | --- |
| Missing `orderId` or `quantity` | Reject record | Missing mandatory information. |
| `quantity = null` | Reject | Do not equate `null` with quantity 0. |
| v1 has `qty = "3"` | Accept and convert to `3` | Explicit conversion rule exists. |
| v1 has `qty = "3.5"` | Reject | Not a valid integer quantity. |
| Unused extra field `campaignId` | Accept or reject per **per-version contract** | Must be consistent, especially for compatibility. |
| Unsupported `schemaVersion` | Route to version-error stream | Do not guess version from field names. |

Avoid "making it work" by catching exceptions and returning `0`, because a bogus default can travel through every downstream calculation without leaving an error trace. If missing fields are permitted, specify **why absence is allowed**, **what the default is**, and **who is responsible for supplying it**.

## 5. Java 17 Example: Converting v1/v2 into Canonical Data

The example below uses `Map<String, Object>` to illustrate processing **after JSON parsing**. Production applications should pair this with a properly configured JSON/schema validator at ingress. The code models outputs as `Accepted` or `Rejected` so callers can separate malformed records from valid ones instead of crashing the whole pipeline on a single conversion error.

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;

public class OrderContractDemo {
    record RawEvent(String schemaVersion, Map<String, Object> data) {}
    record OrderEvent(String orderId, int quantity,
                      long unitPriceVnd, Instant occurredAt) {}

    sealed interface Outcome permits Accepted, Rejected {}
    record Accepted(OrderEvent value) implements Outcome {}
    record Rejected(String code, String detail, String version) implements Outcome {}

    static class ContractError extends RuntimeException {
        final String code;
        ContractError(String code, String message) {
            super(message);
            this.code = code;
        }
    }

    static Outcome convert(RawEvent raw) {
        if (raw == null || raw.data() == null) {
            return new Rejected("INVALID_ENVELOPE", "Missing data", "unknown");
        }
        try {
            OrderEvent order = switch (raw.schemaVersion() == null
                    ? "" : raw.schemaVersion()) {
                case "1" -> fromV1(raw.data());
                case "2" -> fromV2(raw.data());
                default -> throw new ContractError(
                        "UNSUPPORTED_VERSION", "Unsupported version");
            };
            return new Accepted(order);
        } catch (ContractError error) {
            return new Rejected(error.code, error.getMessage(), raw.schemaVersion());
        }
    }

    // v1: numbers are encoded as strings.
    static OrderEvent fromV1(Map<String, Object> data) {
        String id = requiredString(data, "order_id");
        int quantity = parseIntString(requiredString(data, "qty"));
        long unitPrice = parseLongString(requiredString(data, "unit_price_vnd"));
        Instant at = parseInstant(requiredString(data, "created_at"));
        return validate(id, quantity, unitPrice, at);
    }

    // v2: numbers are encoded as JSON integers.
    static OrderEvent fromV2(Map<String, Object> data) {
        String id = requiredString(data, "orderId");
        long rawQuantity = requiredInteger(data, "quantity");
        if (rawQuantity > Integer.MAX_VALUE || rawQuantity < Integer.MIN_VALUE) {
            throw new ContractError("INVALID_QUANTITY", "quantity out of int range");
        }
        int quantity = (int) rawQuantity;
        long unitPrice = requiredInteger(data, "unitPriceVnd");
        Instant at = parseInstant(requiredString(data, "occurredAt"));
        return validate(id, quantity, unitPrice, at);
    }

    static String requiredString(Map<String, Object> data, String field) {
        Object value = data.get(field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new ContractError("INVALID_FIELD", "Wrong type/missing field " + field);
        }
        return s.trim();
    }

    static long requiredInteger(Map<String, Object> data, String field) {
        Object value = data.get(field);
        // Minimal example: parser must supply Integer or Long.
        if (value instanceof Integer i) return i.longValue();
        if (value instanceof Long l) return l;
        throw new ContractError("INVALID_FIELD", "Integer required at " + field);
    }

    static int parseIntString(String value) {
        long parsed = parseLongString(value);
        if (parsed > Integer.MAX_VALUE) {
            throw new ContractError("INVALID_QUANTITY", "Quantity exceeds int limit");
        }
        return (int) parsed;
    }

    static long parseLongString(String value) {
        if (!value.matches("[0-9]{1,18}")) {
            throw new ContractError("INVALID_NUMBER", "String is not a non-negative integer");
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException ex) {
            throw new ContractError("INVALID_NUMBER", "Integer out of long range");
        }
    }

    static Instant parseInstant(String value) {
        try {
            return OffsetDateTime.parse(value).toInstant();
        } catch (DateTimeParseException ex) {
            throw new ContractError("INVALID_TIME", "Timestamp requires explicit offset");
        }
    }

    static OrderEvent validate(String id, int quantity, long unitPrice, Instant at) {
        if (!id.matches("ORD-[0-9]{1,12}")) {
            throw new ContractError("INVALID_ORDER_ID", "Invalid orderId");
        }
        if (quantity < 1 || quantity > 10_000) {
            throw new ContractError("INVALID_QUANTITY", "quantity must be in [1, 10000]");
        }
        if (unitPrice < 0) {
            throw new ContractError("INVALID_PRICE", "unitPriceVnd must be >= 0");
        }
        try {
            Math.multiplyExact((long) quantity, unitPrice);
        } catch (ArithmeticException ex) {
            throw new ContractError("INVALID_TOTAL", "Total amount overflows long");
        }
        return new OrderEvent(id, quantity, unitPrice, at);
    }

    public static void main(String[] args) {
        List<RawEvent> events = List.of(
            new RawEvent("1", Map.of(
                "order_id", "ORD-42", "qty", "2",
                "unit_price_vnd", "120000",
                "created_at", "2026-12-06T11:30:00+07:00")),
            new RawEvent("2", Map.of(
                "orderId", "ORD-43", "quantity", 1,
                "unitPriceVnd", 85000L,
                "occurredAt", "2026-12-06T04:31:00Z")),
            new RawEvent("1", Map.of(
                "order_id", "ORD-44", "qty", "0",
                "unit_price_vnd", "120000",
                "created_at", "2026-12-06T11:32:00+07:00")),
            new RawEvent("3", Map.of())
        );

        for (RawEvent raw : events) {
            Outcome result = convert(raw);
            if (result instanceof Accepted ok) {
                OrderEvent order = ok.value();
                long total = Math.multiplyExact(
                        (long) order.quantity(), order.unitPriceVnd());
                System.out.printf("ACCEPT %s totalVnd=%d at=%s%n",
                        order.orderId(), total, order.occurredAt());
            } else if (result instanceof Rejected bad) {
                System.out.printf("REJECT version=%s code=%s%n",
                        bad.version(), bad.code());
            }
        }
    }
}
```

Expected output:

```text
ACCEPT ORD-42 totalVnd=240000 at=2026-12-06T04:30:00Z
ACCEPT ORD-43 totalVnd=85000 at=2026-12-06T04:31:00Z
REJECT version=1 code=INVALID_QUANTITY
REJECT version=3 code=UNSUPPORTED_VERSION
```

The example intentionally accepts only `Integer` or `Long` in v2 to highlight the difference between **JSON integers** and **numeric strings**. Depending on the actual parser library, a JSON number may decode as `BigInteger` or another numeric type; the adapter must support the chosen parser's numeric types while still **rejecting decimals or lossy casts**. The code checks `int` bounds before casting, returning `Rejected` with `INVALID_QUANTITY` for oversized quantities.

In the code above, `Rejected` carries an **error code and short message**, while `Accepted` carries the validated canonical type. We **avoid logging full sensitive payloads**. In production, string length limits, event byte-size limits, and JSON nesting depth should also be checked right at the boundary to prevent memory or CPU exhaustion from malformed inputs.

## 6. Where in the Pipeline Should Contracts Be Checked?

A helpful design rule is **validate as close as possible to the boundary between untrusted producers and business logic**, ensuring downstream nodes do not repeat all format checks.

```mermaid
flowchart TD
    P["Producer / external system"] --> E["Envelope + schemaVersion"]
    E --> V["Validate against source schema"]
    V --> T["Transform v1/v2 → OrderEvent"]
    T --> D["Validate invariants and units"]
    D -->|"Accepted<OrderEvent>"| B["Business nodes"]
    D -->|"Rejected"| Q["Quarantine / DLQ / return error"]
    V -->|"Rejected"| Q
    B --> J["Join / compute / sink"]
```

For distributed data, define the **scope of guarantees** at each stage:

- **Producer:** emits data matching the published schema; preserves `schemaVersion` and field meanings.
- **Boundary consumer:** validates structure for the matching version; transforms into the canonical model; rejects invalid fields.
- **Business nodes:** process verified values, while still checking invariants arising across multiple records or current state, such as `orderId` uniqueness.
- **Sink:** guards side effects, enforces appropriate delivery/write semantics, and handles idempotent retries when needed.

**Ingress validation does not replace all downstream checks.** For instance, two individual events may each pass schema validation yet collide on mismatched versions during an `orderId` join, or exceed aggregate limits. Each node should validate the conditions it understands and owns.

### Errors in Dataflow: Bad Records Do Not Have to Crash the Stream

Separate two distinct kinds of error signals:

1. **Expected data errors:** records missing fields, carrying bad versions, or violating constraints. Represent as `Rejected`, route to an error branch, and continue processing other records.
2. **System errors:** lost connections, out-of-memory errors, broken serializers, unavailable services. These may require bounded retries, pipeline failure, or operator alerts.

In Reactive Streams, `onError` is a **terminal signal for a subscription**, so throwing exceptions on every bad record stops the entire stream. To handle errors per record, operators can map each element into a result type like `Accepted/Rejected` or route to error branches as supported by the library. Separate **business decisions about a record** from **terminal stream failures**.

## 7. Schema Evolution and Version Compatibility

When systems deploy independently, producers and consumers cannot be assumed to upgrade simultaneously. **Schema evolution** is the practice of adapting contracts across versions while managing legacy data, new data, and existing consumers.

### Defining Compatibility Directions

| Term | Test question | Example |
| --- | --- | --- |
| **Backward compatible** | Can a **new** consumer read data from an **old** producer? | Consumer v2 still reads v1 events. |
| **Forward compatible** | Can an **old** consumer read data from a **new** producer? | Consumer v1 ignores a new optional field added by producer v2. |
| **Full compatible** | Readable in **both directions**? | Both sides handle changes in either direction per contract. |
| **Breaking change** | Can a previously valid consumer/producer pair no longer interoperate? | Changing `unitPriceVnd` from integer dong to decimal thousands of dong unannounced. |

**Compatibility cannot be judged by field names alone.** Renaming `qty` → `quantity` can be a breaking change for a consumer expecting `qty`, even though the meaning did not change. Even adding a field can break a consumer enforcing `additionalProperties: false`. Conversely, adding an optional field is much smoother when both sides agree on unknown-field policies.

### Safe Upgrade Strategy

A reliable sequence for moving from v1 to v2:

1. **Publish v2** clearly documenting changes: names, types, units, nullability, semantics, and constraints.
2. **Add the v2 adapter** on the consumer side while keeping v1 readable during transition.
3. **Run contract tests** covering valid and invalid v1/v2 events—missing fields, wrong types, malformed timestamps, out-of-range values.
4. **Monitor traffic by version** and `Rejected` rates; test first on canary traffic or staging.
5. **Migrate producers** to v2 on schedule; keep serving consumers needing v1 if compatibility obligations remain.
6. **Retire v1 support only** after confirming no v1 emitters remain and no stored v1 data needs re-reading, or a verified migration/replay path exists.

Keeping `schemaVersion` in the envelope lets you pick the adapter **per the published contract**. Guessing versions by probing whether `qty` or `quantity` is present easily fails when fields are missing, both appear, or records are malformed.

## 8. Schema Registries and Edge Contracts

In multi-producer/multi-consumer systems, a **schema registry** or contract repository can store schema definitions, versions, and compatibility checks. Yet a registry **does not automatically ensure** business contracts are sound: an integer `amount` field without a stated currency unit will still cause logic errors.

A helpful edge description for design reviews might look like:

```text
Edge: validateOrder -> calculateTotal
Type: OrderEvent
Version: canonical-v1 (internal schema)
Required: orderId, quantity, unitPriceVnd, occurredAt
Invariants: 1 <= quantity <= 10000; unitPriceVnd >= 0
Units: unitPriceVnd = integer VND
Time: occurredAt = Instant (original offset preserved on conversion)
Failure: never send Rejected onto this edge
Ordering: not globally guaranteed; use orderId when joining
```

This is an **example of contract documentation**, not mandatory framework configuration. It lets developers know exactly what values may traverse an edge, instead of guessing from variable names in code.

## 9. Ingress Contracts and Asynchronous Systems

Asynchronous APIs introduce further questions about **completion order**, **errors**, **resources**, and **cross-record correlation**.

### Using `CompletableFuture` for a Single Event

A future fits a single transformation or asynchronous request yielding one result:

```java
CompletableFuture<OrderContractDemo.Outcome> checked = rawFuture
        .thenApply(OrderContractDemo::convert);

CompletableFuture<Void> processed = checked.thenAccept(result -> {
    if (result instanceof OrderContractDemo.Accepted ok) {
        // Pass validated OrderEvent to the next step.
        System.out.println("Accepted: " + ok.value().orderId());
    } else if (result instanceof OrderContractDemo.Rejected bad) {
        // Record error code or route to error-handling channel.
        System.out.println("Rejected: " + bad.code());
    }
});
```

Here `rawFuture` is a `CompletableFuture<RawEvent>` supplied by the caller; the snippet assumes it already exists. `thenApply` does not create a multi-element stream. If `rawFuture` or system error handling fails exceptionally, downstream futures still fail exceptionally; `Accepted/Rejected` represents only **expected contract failures converted into data**.

### Multi-Event Streams and Backpressure

With Reactive Streams, a `Publisher<RawEvent>` emits multiple items, maps them via `convert` into `Outcome`, and routes `Accepted`/`Rejected` with library operators. Specify:

- **Where rejected records go:** dead-letter queue (*DLQ*), quarantine store, or error response to producer. What happens if the error branch backs up?
- **Ordering:** two records can complete out of order if validation/conversion runs asynchronously. If joining by `orderId`, carry a correlation key.
- **Backpressure:** if a producer emits 2,000 events/second while the validator processes only 1,500, backlog grows at about 500 events/second if unthrottled or unbounded. Over 60 seconds, that builds roughly **30,000 queued events** assuming steady rates.
- **Replay and deduplication:** resending events after network errors can create duplicates. Schema checks do not replace event identity, idempotency, or delivery guarantees.
- **Timeouts and retry policy:** contract-invalid data **usually cannot become valid by retrying unchanged**. Retries fit transient failures or after producers correct data via an explicit workflow.

A vital principle is that **the error path also needs a contract and resource bounds**. Routing all rejected events into an unbounded queue merely shifts the failure from the main path to the error path.

## 10. Observing Ingress Contract Quality

Good validation provides operational telemetry to detect schema drift and deployment bugs. Track:

| Metric | Meaning | How to use |
| --- | --- | --- |
| `events_received_total{version}` | Total records received by version | Track v1 → v2 migration progress. |
| `events_rejected_total{version,reason}` | Error records by reason code | Alert on sudden error spikes. |
| `validation_duration_seconds` | Validation and conversion latency | Monitor CPU cost, parsing, and bottlenecks. |
| `invalid_queue_depth` | Pending records on the error branch | Detect DLQ/quarantine overload. |
| `schema_unknown_version_total` | Records from unsupported versions | Catch producers deployed prematurely. |

Rejection rate can be approximated over an observation window:

\[
\text{rejectionRate} = \frac{\text{rejected records}}{\text{total validated records}}
\]

Avoid putting `orderId`, emails, full payloads, or arbitrary error messages into **metric labels**: cardinality can explode uncontrollably while risking data leaks. Prefer bounded error codes (`MISSING_FIELD`, `INVALID_NUMBER`, `UNSUPPORTED_VERSION`), normalized versions, and controlled source names. Payloads needed for investigation should live in stores with proper access controls and retention policies.

## 11. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Renaming a field without checking units | Type-valid numbers with wrong meaning | Document units and test with explicit unit-bearing values. |
| Calling `parseInt` and returning `0` on all errors | Bad records slip into the pipeline | Reject with an error code; default only when contracted. |
| Treating missing fields and `null` identically | Loses "unknown" state semantics | Define nullable/optional rules separately. |
| Guessing version from field names | Picks wrong adapter on malformed records | Require explicit `schemaVersion`/schema ID. |
| Casting `double` to `long` for money | Loses fractions or introduces rounding errors | Use integer minor units or decimals with exact rules. |
| Assuming schema validators verify all business rules | Misses cross-record invariants and overflows | Add invariant and contract checks at every responsible node. |
| Calling `onError` on every bad record | Terminates the entire subscription | Represent expected errors as `Rejected` data. |
| Leaving the error branch unbounded | On schema drift, DLQ grows without limit | Bound capacity, alert, and enforce overload policies. |
| Dropping legacy version support too early | Breaks replay or lagging producers | Verify live traffic and historical data needs first. |

## 12. Self-Check Exercises

**Question 1.** A producer sends `{"qty":"3"}` under schema v1. The receiver's canonical model has `quantity: int`. Which check or transformation is this?

**Answer:** First verify `qty` is a valid numeric string under the v1 contract, then **convert type** to integer and check `quantity > 0`. Renaming the field alone is insufficient.

**Question 2.** `created_at = "2026-12-06 11:30:00"` has no timezone. Can it be assumed UTC by default when converting to `Instant`?

**Answer:** **No**, unless the source contract explicitly mandates that offset-less timestamps are UTC. Without that rule, conversion can produce an incorrect instant.

**Question 3.** Consumer v2 can read v1 data, while consumer v1 cannot understand a new required field in v2. Which compatibility direction is satisfied?

**Answer:** **Backward compatibility** holds (new consumer reads old data), while **forward compatibility** does not (old consumer cannot read new data).

**Question 4.** A record has `quantity=2`, `unitPriceVnd=-500`. JSON parses and types match. Is the record valid?

**Answer:** **No.** It violates the business invariant `unitPriceVnd >= 0`. Passing type parsing does not imply valid business semantics.

**Question 5.** In a Reactive Streams pipeline, 1 contract-invalid record appears among 10,000 good records. To keep processing the good records, what should you consider?

**Answer:** Represent expected per-record errors as `Rejected` and route them to an appropriate error branch. Do not throw terminal `onError` by default for an expected data violation, as that terminates the subscription.

**Question 6.** A validator receives 2,000 events/second but processes only 1,500 events/second; the producer does not slow down and the queue is unbounded. Roughly how much does the backlog grow after one minute?

**Answer:** `(2000 - 1500) × 60 = 30000` events. Source throttling, bounded buffers, more capacity, or explicit overload policies are required.

## Key Takeaways

- **Schemas** define structure and types; **data contracts** also specify semantics, units, versions, invariants, and violation handling.
- **Schema transformation** should define explicit rules from each source version into **one canonical model** so business nodes process only normalized data.
- **Structural validation, representation transformation, and semantic validation** solve three distinct classes of problems, even if implemented inside one adapter.
- **A rejected record** needs a dedicated, resource-bounded path; expected contract violations do not have to terminate the entire stream.
- **Schema evolution** requires evaluating compatibility in both producer/consumer directions, contract testing, and monitoring live traffic before retiring legacy versions.
- **Backpressure, idempotency, and observability** are essential whenever validation/transformation runs on asynchronous or distributed pipelines.

When designing a dataflow edge, ask **what the receiver is entitled to trust about every token on that edge**. When the answer includes clear types, units, invariants, and error policies, the graph becomes far easier to compose, schedule, test, and evolve across versions.

# Distinguishing Null Values, Missing Data, and Absent Tokens

In **dataflow** programming, the question "is data available yet?" must be answered at multiple levels. A node may **not have received a token** on an input edge yet; or it may **have received a token** whose record lacks a required field; or it may **have received a token where the field is present with value `null`**. These three cases can cause the system to behave very differently, even when a UI or log makes all three appear as "no value".

This lesson belongs to the **Data and Contracts** chapter of the **DATAFLOW_PROGRAMMING** module. When tasks execute by data flow and dependencies are represented as a graph, distinguishing tokens, field presence, and field values is foundational to designing pipelines, stream-join operators, schedulers, backpressure, distributed processing, and implementations using `CompletableFuture` or Reactive Streams.

## 1. Three Concepts at Three Different Levels

A **token** is a unit of data or signal transmitted across an edge/input of a dataflow model. A token typically carries a payload (a value or record) and may include a correlation key, timestamp, and metadata. The exact meaning of a token is defined by the runtime or application contract.

Suppose a `CalculateDiscount` node receives an order token with a `couponCode` field. We must distinguish:

| Situation | Token on input? | Field `couponCode` present? | Field value | Typical meaning |
| --- | --- | --- | --- | --- |
| **No token** | Not yet | No payload to inspect | Not applicable | No input event/result has arrived for this turn yet |
| **Missing data** | Yes | **No** | Not applicable | Record does not contain the field in question |
| **Null value** | Yes | **Yes** | `null` | Field is present but holds no concrete value |
| **Present value** | Yes | Yes | e.g., `"WELCOME10"` | Actual value can be read and processed |

Check in this order: **is there a token**; if yes, **does the payload contain the field**; if the field exists, **is its value null**.

```mermaid
flowchart TD
    A["Node input"] --> B{"Token arrived?"}
    B -->|"No"| C["Insufficient data per port rule"]
    B -->|"Yes"| D{"Does payload have couponCode?"}
    D -->|"No"| E["Missing data: apply schema contract"]
    D -->|"Yes"| F{"Value equals null?"}
    F -->|"Yes"| G["Null value: apply nullability/business rule"]
    F -->|"No"| H["Has value: process normally"]
```

The key point: **null and missing data can still exist inside a token that has already arrived**. They do not automatically mean the node "lacks a token". Conversely, **no token** means no data object has arrived yet for this processing turn to inspect its fields.

### Practical Example

For a customer update event:

- Receiving `{"customerId":"C-12","phone":null}`: a token exists, and `phone` is present with a null value.
- Receiving `{"customerId":"C-12"}`: a token exists, but the `phone` field is **missing**.
- Receiving no event for `C-12`: **no customer-update token** arrived during the observation window.

These three cases can be treated interchangeably only if the **application contract explicitly defines them** as equivalent.

## 2. Null Value: Field Exists, Without a Concrete Value

In JSON, `null` is a valid JSON value:

```json
{
  "orderId": "O-101",
  "couponCode": null,
  "totalVnd": 250000
}
```

The token containing this record was emitted and arrived at the receiving node. The `couponCode` field **exists**, with value null. Null may represent "unknown", "not applicable", "cleared", or "no value supplied", but **which meaning applies must be decided by the data contract**.

Null is not the same as an empty string `""`, number `0`, boolean `false`, empty list `[]`, a field absent from an object, or no token on an edge. They are distinct states, even if a UI renders all of them as a blank box.

If the contract allows `couponCode: null` to mean "no promo code applied", the pricing node can immediately compute the base price. If the contract specifies that the discount code is required and non-null, **the token has still arrived**, but the node must report a validation error or route to an invalid-data branch; it must not wait for another token merely because the field is null.

### Language-Level Null Is Not Necessarily Stream Null

In Java, reference variables can hold `null`. However, Reactive Streams **forbids `onNext(null)`**: every element emitted by a Publisher must be non-null. To convey "this field is null", emit a **non-null token object** containing a nullable field.

```java
record CustomerUpdate(String customerId, String phone) {}

// CustomerUpdate object is non-null; phone property may be null.
CustomerUpdate token = new CustomerUpdate("C-12", null);

// Publisher can emit this token via onNext(token).
// Do NOT call onNext(null) to represent empty data.
```

In another dataflow model, a runtime might allow tokens to carry null directly. That rule must be confirmed from the runtime specification; never infer Reactive Streams rules from Java or vice versa.

## 3. Missing Data: Field Is Absent from the Payload

In a structured record, **missing/absent field** means the field does not appear:

```json
{
  "orderId": "O-101",
  "totalVnd": 250000
}
```

There is no `couponCode` key. This is a **schema/presence** difference, not a stream failing to deliver a token. Causes include optional fields, older schema versions, sources not yet supporting a new field, fields omitted during serialization, or invalid input records.

### Interpretation Rules Depend on the Contract Kind

| Message kind | What can a missing field mean? | What can a present `null` field mean? |
| --- | --- | --- |
| **Full snapshot event** | Optional field omitted, or schema violation if required | Valid null value or nullability violation |
| **Partial update** | Do not update that field, if defined by contract | Clear/set to null, if defined by contract |
| **Query result** | Column not requested or omitted from projection | Column returned with a null value |
| **Multi-version message** | Old producer has not sent the new field yet | Producer intentionally sent a null field |

For example, a profile update contract might define:

```text
PATCH customer C-12
{}                    -> leave phone unchanged
{"phone": null}       -> clear phone number
{"phone": "090..."}   -> set new phone number
```

**This is a convention of the PATCH example**, not the default semantics of all APIs, JSON, or storage engines. Some protocols lose the distinction between null and missing after mapping, or assign a different meaning to null.

### Detecting Missing Fields in Java

With `Map<String, Object>`, `map.get("phone") == null` is not enough to distinguish null from missing: both return `null`. Check `containsKey` before reading:

```java
import java.util.HashMap;
import java.util.Map;

public class FieldPresence {
    static String describe(Map<String, Object> data, String field) {
        if (!data.containsKey(field)) {
            return "MISSING";
        }
        Object value = data.get(field);
        return value == null ? "NULL" : "VALUE: " + value;
    }

    public static void main(String[] args) {
        Map<String, Object> presentNull = new HashMap<>();
        presentNull.put("phone", null);

        Map<String, Object> missing = new HashMap<>();
        missing.put("customerId", "C-12");

        Map<String, Object> presentValue = new HashMap<>();
        presentValue.put("phone", "0901234567");

        System.out.println(describe(presentNull, "phone"));  // NULL
        System.out.println(describe(missing, "phone"));      // MISSING
        System.out.println(describe(presentValue, "phone")); // VALUE: 0901234567
    }
}
```

`Optional.ofNullable(value)` also fails to preserve this distinction because both a null value and an absent field collapse into `Optional.empty()`. When business logic requires all three states, preserve **separate presence metadata** or use a type representing all three cases explicitly: `Missing`, `NullValue`, and `Present(value)`.

## 4. No Token: Input Has Not Received an Element for This Turn

In a dataflow graph, a processing node normally fires only when its **firing rule** is satisfied. For a node requiring tokens from both port A and port B, if only A's token has arrived, B still has no matching token. This is an **edge/input-port state**, unrelated to null fields inside a payload.

```mermaid
flowchart LR
    A["Source A"] -->|"token A arrived"| C["Join A and B"]
    B["Source B"] -.->|"no token B for this key yet"| C
    C --> D["Result"]
```

For example, order `O-101` arrives on the `orders` stream while no payment matching its key has arrived on `payments`:

| Time | Order token | Payment token with same `orderId` | Join node state |
| --- | --- | --- | --- |
| 09:00:00 | `Order(O-101)` | None yet | Waiting for payment token |
| 09:00:01 | Pending state stored | Receives `Payment(O-102)` | Still no token **matching O-101** |
| 09:00:03 | Pending state stored | Receives `Payment(O-101, note=null)` | Can join by key; handle `note=null` per schema |

At 09:00:03, **the payment token has arrived** even though `note` is null. If `note` is optional, null does not prevent joining. If a required field is unexpectedly null, the join or validation step reports invalid data; it should not silently treat it as "no token".

### No Token Does Not Mean End of Stream

A port having no token yet can occur because the source has not emitted an event, an upstream task has not finished, a filter dropped elements, downstream has not granted demand, or data is waiting for key correlation or a time window. In those cases, **silence alone cannot prove the source is exhausted or failed**.

In Reactive Streams, `onComplete()` and `onError(cause)` are terminal signals; they **are not data tokens delivered via `onNext`**. If an upstream completes without emitting a required token, the runtime/application applies a missing-data or completion policy to avoid waiting indefinitely.

## 5. Impact on Firing Conditions and Scheduling

Consider a `CalculateTotal` operator with ports `order` and `promotion`. Its rule is that **each processing turn needs one order token and one matching promotion token**:

```text
ready(orderId) =
    hasOrderToken(orderId)
    AND hasPromotionToken(orderId)

Once ready:
    validate payload fields
    apply null/missing rules
    calculate and emit output
```

- If **there is no `promotion` token**, the readiness condition is not met. The scheduler cannot run the computation requiring both tokens yet.
- If the `promotion` token has arrived with `percentage=null`, the **token-present** condition may be met. The node consults the contract: does null mean no promotion, an error, or a fallback value?
- If the `promotion` token arrived but is **missing `percentage`**, the node follows the schema's *required/optional/default* rules.

Some operators do not wait for every port. `merge` can emit as soon as any branch has a token; `zip` needs an element from each branch to form a pair; `combineLatest` needs at least one value from every branch before combining new values. **Readiness rules depend on the operator** and cannot be deduced merely from whether a payload has null or missing fields.

Separate two layers cleanly: **token readiness for the node to have enough inputs** and **schema/business validity of each token**. A token is enough to wake a node, even if validation subsequently rejects it; that is still a data arrival.

## 6. Building a Sufficiently Explicit Data Contract

A good contract addresses questions at both the **stream** and **payload** levels:

| Contract element | Questions to answer |
| --- | --- |
| Token cardinality | Does each key receive 0, 1, or many tokens? Ordered or unordered? |
| Correlation key | Which tokens belong to the same request, transaction, or window? |
| Readiness condition | Are all inputs required, at least one input, or a timeout/trigger? |
| Field presence | Is a field required or can it be omitted? |
| Nullability | Can a field be present with null? What does null mean? |
| Defaults | Does a default apply only when missing, when null, or both? |
| Completion and errors | What if a source ends without emitting a token? What if a token fails schema validation? |
| Versioning | Do producer and consumer preserve the missing/null distinction across versions? |
| Delivery | Can tokens duplicate or arrive out of order? Are idempotency/TTL needed? |

Example of an **illustrative contract** for a customer update message:

```yaml
message: CustomerPhonePatch
correlationKey: customerId
fields:
  customerId:
    required: true
    nullable: false
  phone:
    required: false
    nullable: true
semantics:
  phoneMissing: leave_existing_value_unchanged
  phoneNull: clear_existing_value
  phonePresent: replace_existing_value
delivery:
  mayBeRetried: true
```

This is a **conceptual specification** for this lesson, not standard configuration syntax for a particular framework. It explains why `phone=null` differs from omitting `phone`. If **no `CustomerPhonePatch` token has arrived**, the system has not received a request to update the phone number.

### Compatibility During Schema Upgrades

When adding a new field, older producers may omit it. Consumers must decide whether to accept the missing field, apply a default, or reject it. Pay special attention when automatic serializers/deserializers:

- Omit null-valued fields when serializing to JSON;
- Assign null to absent fields when mapping into POJOs;
- Assign default `0`/`false` to primitive fields;
- Collapse missing and null into `Optional.empty()`.

If business logic needs to distinguish all three states, check the **representation at system boundaries**, using field-presence metadata or a data type that explicitly represents presence. Inspecting Java objects after deserialization has already erased the distinction is not enough.

## 7. Java 17 Example: Separating Token State from Field State

This example models a token with `EventToken` and an asynchronous port with `CompletableFuture<EventToken>`. It illustrates **no token** while the future is pending; once a token arrives, it distinguishes **missing field**, **null field**, and **present value**.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

public class TokenAndFieldStates {
    record EventToken(String orderId, Map<String, Object> fields) {}

    static String fieldState(EventToken token, String field) {
        if (!token.fields().containsKey(field)) {
            return "MISSING";
        }
        Object value = token.fields().get(field);
        if (value == null) {
            return "NULL";
        }
        return "VALUE(" + value + ")";
    }

    public static void main(String[] args) {
        // Not completed yet => no result/token for this step yet.
        CompletableFuture<EventToken> input = new CompletableFuture<>();
        System.out.println("Token ready? " + input.isDone());

        CompletableFuture<Void> processed = input.thenAccept(token ->
            System.out.println("O-101: " + fieldState(token, "couponCode"))
        );

        // Token arrived; payload contains couponCode = null.
        Map<String, Object> nullFields = new HashMap<>();
        nullFields.put("couponCode", null);
        input.complete(new EventToken("O-101", nullFields));
        processed.join();

        // Two other tokens, each carrying a different field state.
        EventToken missing = new EventToken("O-102", Map.of());
        EventToken present = new EventToken(
            "O-103", Map.of("couponCode", "WELCOME10")
        );
        System.out.println("O-102: " + fieldState(missing, "couponCode"));
        System.out.println("O-103: " + fieldState(present, "couponCode"));
    }
}
```

Output:

```text
Token ready? false
O-101: NULL
O-102: MISSING
O-103: VALUE(WELCOME10)
```

Key points to understand:

1. `input.isDone() == false` represents a **pending future**. In this example, completing normally with a **non-null** `EventToken` represents receiving a token.
2. `input.complete(new EventToken(...))` makes the dependent step eligible to run. The token exists even though `couponCode` is null.
3. `Map.of()` produces a payload without `couponCode`: that is **missing**, not no token.
4. `Map.of("couponCode", "WELCOME10")` is a normal field with a value.

**Limitations to remember:** `CompletableFuture` represents a single asynchronous result, not a multi-event streaming port. Java allows `CompletableFuture.completedFuture(null)`: the future has **completed normally with a null result**; it must not be treated as pending. Exceptionally completed and cancelled futures also differ from "no token".

## 8. Reactive Streams: Never Use Null as an Absence Signal

In Reactive Streams, the following situations are distinct:

```text
1. No onNext sent right now
   -> no new token has arrived at subscriber yet

2. onNext(new EventToken("O-101", {"couponCode": null}))
   -> token arrived; couponCode is present with null

3. onNext(new EventToken("O-102", {}))
   -> token arrived; couponCode field is missing

4. onComplete()
   -> source completed normally, no further tokens

5. onError(cause)
   -> source terminated abnormally
```

These are **alternative situations**, not a mandatory sequence of signals within a single subscription. After `onComplete` or `onError`, no further `onNext` may occur on the same subscription.

Because `onNext(null)` is forbidden, you cannot "emit null to signal no token". If a data attribute is nullable, wrap it inside a non-null token object. To signal "no valid result", use a control branch or an explicit representation such as `Result`, `Optional`, or a contract-defined message; `Optional` alone may still fail to distinguish missing from explicit null.

With **backpressure**, a subscriber might not have requested demand yet, preventing upstream from emitting further elements even if data sits in a buffer. Not observing `onNext` therefore does not prove the source has no tokens or has ended.

### Three Levels When Aggregating Results

Suppose a pipeline is `Publisher<Order> -> validate -> enrich -> Subscriber`:

- Upstream **has not sent an Order yet**: `validate` has no token to validate yet.
- Upstream sends an `Order` **missing `customerId`**: `validate` received a token, so it can route to the data-error stream per contract.
- Upstream sends an `Order` **with `customerId=null`**: `validate` reads the field, enforces non-null, and can report a data error.
- Upstream sends a **valid `Order`**: `enrich` receives the token after validation and continues processing.

Do not turn the two schema-violation cases into a "waiting for input" state unless waiting is explicitly designed. Otherwise, the pipeline risks holding state indefinitely and losing traceability of bad data sources.

## 9. Common Mistakes in Pipelines and Distributed Systems

| Design mistake | Consequence | Fix |
| --- | --- | --- |
| Using `value == null` to detect missing fields | Conflates explicit null with absent field | Check presence first, then read value |
| Using null to mean "no token yet" | Conflates data with control events | Separate ports/events, pending state, and payload |
| Sending `onNext(null)` in Reactive Streams | Violates stream contract | Wrap nullable fields in a non-null token |
| Token has null required field, yet system waits for more | Pipeline hangs or leaks state forever | Validate schema and route invalid data |
| Missing field silently replaced by unagreed default | Wrong business outcomes, hides old producers | Define defaults, versioning, and boundary checks |
| Treating silence as stream complete | Drops late-arriving elements | Wait for terminal signal or explicit timeout policy |
| Turning every source read error into null | Masks outages as "no data" | Use error channel or result type carrying cause |
| Joining tokens with different keys while waiting | Mixes data from two requests | Enforce correlation keys, TTL, and bounded state |
| Losing presence across serialization | Null/missing distinction lost between services | Choose presence-aware schema/decoder; test compatibility |

In distributed systems, tokens can be delayed, duplicated, or out of order. **No token for a key** may simply mean it has not arrived yet, or it could be data loss from transport failure or filtering logic. Timeouts/TTLs, retries, and deduplication are **policies for handling** those uncertainties, not evidence of a null payload field.

When monitoring, measure tokens received, records missing required fields, null fields violating contracts, queue lengths, join timeouts, and errors separately. Avoid turning `orderId` or high-cardinality keys into metric labels unnecessarily; record them in controlled traces/logs instead.

## 10. Contract and Firing-Condition Design Checklist

Before connecting two dataflow nodes, answer:

1. **What is a token?** An event, record, future result, or group of elements?
2. **When does a port count as having a token?** One element, an element matching a key, or a completion signal?
3. **Which fields are required?** When absent, apply default, fail, or skip?
4. **Which fields are nullable?** Does null mean "none", "unknown", "clear", or another business state?
5. **When no token arrives on time, what happens?** Wait, timeout, emit partial result, or close branch?
6. **When a source ends or fails, what happens?** Are completion, error, and cancellation distinguished?
7. **After serialize/deserialize, is presence preserved?** Are missing, null, and value cases all tested?
8. **What if tokens arrive duplicated, out of order, or late?** Are keys, TTLs, idempotency, and state monitoring in place?

### Self-Check

**Question 1.** JSON token `{"price":0,"discount":null}` arrives at the total-calculation node. Is `discount` missing or null? Has a token arrived?

*Answer:* The token has arrived; `discount` is **present with null**. `price=0` is a valid numeric value. How `discount` is handled depends on the contract.

**Question 2.** A node receives `{"orderId":"O-5"}`, while the schema specifies `customerId` is required and non-null. Should it wait for another token to fill in the missing field?

*Answer:* This is a **token whose payload is missing a required field**. Unless the contract explicitly defines merging missing fields from a subsequent token, mark it invalid or route to the error branch rather than treating the token as absent.

**Question 3.** A `CompletableFuture<String>` completed normally with `null`. Is it accurate to say it has not received a result yet?

*Answer:* No. The future **completed** with a null result; this state differs from pending and from exceptional completion.

**Question 4.** A Reactive Streams subscriber sees no `onNext` for 20 seconds. Does that prove the source has no tokens or has completed?

*Answer:* No. The source may have no elements yet, elements may be buffered, downstream may not have requested demand, or the source is temporarily quiet. Inspect control signals and state.

**Question 5.** An update API defines "missing `phone` keeps existing; `phone=null` clears it". Can `{}` and `{"phone":null}` map to a POJO with only `String phone` without storing presence?

*Answer:* Both may yield `phone == null`, which **loses business semantics**. A mechanism preserving field presence or a data type with missing/null/value states is required.

## Key Takeaways

**No token** is an edge/stream-level state: the node has not received the element needed for the turn yet. **Missing data** is a payload-structure state: the token arrived, but the queried field is absent. **Null value** is a field-value state: the token arrived, the field exists, and it holds null.

A dataflow contract must separately define **token-based firing conditions**, **payload presence/nullability/default rules**, and **completion/error signals**. Distinguishing these layers properly enables accurate stream joins, clear error handling, controlled backpressure, and preserved data semantics across services.

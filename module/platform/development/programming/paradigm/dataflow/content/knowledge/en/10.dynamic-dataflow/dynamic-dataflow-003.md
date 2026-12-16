# Presence or Absence of Tokens

## Learning Objectives

After this lesson, the learner will be able to:

- Explain the role of token **presence** and **absence** in the dynamic dataflow model.
- Distinguish confirmed absent tokens from an empty channel, unarrived data, `null` values, and end-of-stream signals.
- Describe how presence conditions fire actors, control branches, and produce optional outputs.
- Design policies when one or more inputs are absent: wait, skip, emit a default result, emit a partial result, or fail.
- Analyze how tags/epochs, joins, timeouts, and watermarks help determine absence in asynchronous streams.
- Implement a Java example representing pending/present/absent/error states and avoiding confusion between "unknown" and "not present."
- Identify issues with progress, buffering, backpressure, replay, and determinism when data arrives unevenly.

In **Dataflow Programming**, a token is the unit of data passed between actors over channels. In dynamic flows, not every branch emits a token for every input: an actor may emit a result when a condition holds, skip an element when it fails, or emit only on new events. Consequently, **the presence or absence of a token can carry control meaning**, not just represent a data value.

For example, a monitoring pipeline emits an alert only when temperature exceeds a threshold. If temperature is normal, the alert branch emits no token. However, "no alert emitted" can mean several things: checked and confirmed no alert is needed, sensor has not sent data yet, sensor failed, or the stream has ended. Failing to distinguish these states can cause downstream operators to wait indefinitely or make wrong decisions.

## 1. Present Tokens and Absent Tokens

At a basic level, a present token carries a value:

\[
Present(v)
\]

An absent token indicates that **in the computational context under consideration, no valid value was emitted**:

\[
Absent
\]

The computational context can be a request turn, a logical tick, an iteration, a window, or a data key. Absence only has meaning when we know **which context is being discussed**.

### 1.1. Example: conditional alert branch

A source emits temperature samples. The `Threshold` actor emits a token only when temperature is 80 degrees or higher:

```mermaid
flowchart LR
    SOURCE["Temperature sample"] --> CHECK{"temperature >= 80?"}
    CHECK -->|"Yes"| ALERT["Present(Alert)"]
    CHECK -->|"No"| ABSENT["Absent in current tick"]
    ALERT --> SINK["Alert sink"]
```

Given the input sequence:

```text
Tick 1: 65  -> no alert token
Tick 2: 82  -> Present(Alert(82))
Tick 3: 77  -> no alert token
Tick 4: 91  -> Present(Alert(91))
```

The alert stream may contain only two tokens, at tick 2 and tick 4. This is a **sparse stream**. Emitting no token at tick 1 is not necessarily an error; it can be the valid output of filtering.

However, if a downstream actor needs to know **for every tick** whether an alert occurred, sending only present alerts is not enough. It needs additional information to know that tick 1 and tick 3 were already evaluated with no alert, rather than still waiting for results.

### 1.2. Absence is scoped

An `Absent` state must always be interpreted within a specific scope:

| Scope | Meaning of absence | Example |
| --- | --- | --- |
| A request | The request finished evaluation without producing a value on this branch | No alert for `R-101` |
| A logical tick | In this tick, the signal did not appear | Sensor has no sample at tick 12 |
| An iteration | This loop step emitted no result | Stopping condition prevented the update branch from emitting a token |
| A window | The window closed with no matching events | No transactions in the 10:00 minute |
| A key | Confirmed no corresponding record in the snapshot/version under consideration | No record for `customer-17` in the finalized batch |

Do not use an untagged, unkeyed, or timeless `Absent` if downstream needs to know which turn the absence belongs to.

## 2. Distinguishing Absence from Easily Confused States

This is the most important part of designing dynamic flows. **Having no token in a queue right now does not mean the token is absent in data semantics.**

| State | Meaning | Could data appear later? |
| --- | --- | --- |
| **Present(value)** | A token carrying a value exists | Not applicable to the same finalized slot; other slots may have other tokens |
| **Absent** | Confirmed this slot/context has no value | No, if the slot is finalized per contract |
| **Pending / unknown** | Not yet known whether a token exists; data may be in transit | Yes |
| **Null value** | A token exists, but its payload is `null` if the protocol allows | Value is present; `null` is content, not a missing token |
| **End-of-stream** | Source has terminated and will emit no future tokens on that stream | No, per termination contract |
| **Error** | Result cannot be determined due to processing/source failure | Retry or recovery may occur if policy allows |

For example, an empty queue at 10:00:00 might simply mean the producer has not emitted the next item yet. If the consumer concludes `Absent` immediately at that moment, it could miss a token arriving at 10:00:01. This is the mistake of inferring **data semantics** from **transient transport state**.

### 2.1. An empty queue is not absence

```mermaid
flowchart LR
    P["Producer"] --> Q["FIFO channel"]
    Q --> C["Consumer"]
    Q --> STATE{"Queue empty?"}
    STATE -->|"Yes"| WAIT["Pending: wait for token"]
    STATE -->|"No"| READ["Read token"]
```

If the producer is still active, an empty queue only indicates that **no data is ready to read yet**. The consumer must wait, receive a control signal, or apply a timeout; it cannot infer on its own that the producer decided not to emit data.

### 2.2. Null is a value; absence is the lack of a value

Suppose a token represents the `middleName` field of a profile:

```text
Present("An")   -> Token exists, middle name is An
Present(null)   -> Token exists, null payload (if schema allows)
Absent          -> Middle name slot is confirmed to have no value
Pending         -> Middle name information has not been received yet
```

In Java, many stream APIs disallow emitting `null` as an element. Even so, the data model should distinguish domain `null` from absence or pending using explicit types rather than implicit conventions.

### 2.3. End-of-stream is not a final absent token

`End-of-stream` (EOS) is a control signal about **the lifecycle of the entire stream**: the producer has finished. `Absent` speaks only about a specific slot/context. For instance, an event stream might emit no alerts for many ticks while remaining active; only when the source closes does it emit completion.

Conflating EOS with absence can make downstream think a single tick with no data means the source has ended, causing it to stop accepting subsequent events.

## 3. Presence Controls Actor Firing

In dynamic dataflow, actors can have different firing rules. Some actors need only one token; some need all inputs; some are triggered by the presence of a control signal.

### 3.1. Strict join: all inputs must be present

Actor `Combine` needs both `Price` and `Risk`. It fires only when both tokens exist with the same tag:

```mermaid
flowchart LR
    PRICE["Price(token R-1)"] --> J["Strict join"]
    RISK["Risk(token R-1)"] --> J
    J --> OUT["Decision(R-1)"]
```

If `Risk(R-1)` is confirmed absent, a strict join cannot produce a `Decision` under the "both values required" contract. The system must have a branch for handling absence, such as emitting `INCOMPLETE`, using an approved fallback, or completing the request with an insufficient-data result.

### 3.2. Presence-aware actor: recognizes both present and absent

An actor can wait until **all inputs are resolved**. Each slot holds one of `Present`, `Absent`, or `Error`; before sufficient information arrives, it remains `Pending`.

```mermaid
flowchart TD
    A["Slot A"] --> J["Presence-aware join"]
    B["Slot B"] --> J
    J --> CHECK{"All slots resolved?"}
    CHECK -->|"No"| WAIT["Wait / Pending"]
    CHECK -->|"Yes"| ROUTE{"Sufficient values?"}
    ROUTE -->|"Yes"| VALUE["Compute result"]
    ROUTE -->|"No"| PARTIAL["Absent policy"]
```

For example, `Price` is present but `Coupon` is absent. A presence-aware actor can calculate the price without a coupon because it knows no coupon exists for this request. If the coupon is merely pending, it must wait because the coupon may still arrive.

### 3.3. Event-driven actor: fires whenever an event arrives

An actor can fire whenever any of its ports receives a token, such as `Merge` or an independent event handler. In this case, it does not necessarily wait on all ports. This suits sparse event streams, but if results must combine multiple sources, the actor must maintain state and correlation keys to match correctly.

### 3.4. Guarded firing and conditional branches

An actor may fire only when a control token satisfies a guard:

\[
fire = present(control) \land guard(control.value)
\]

For example, an `Approved(orderId)` token triggers confirmation; a `Rejected(orderId)` token triggers refund. If no control token exists because the decision is unfinished, neither branch fires. If the decision finished without emitting either branch, that may indicate a contract bug or an `Absent` state that must be handled.

## 4. Policies When Tokens Are Absent

No single default behavior suits every operator. The policy depends on business semantics and tolerance for waiting on data.

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| **Wait** | Keep pending state until a token or resolution signal arrives | Data can arrive late and no deadline applies yet |
| **Skip / no output** | Emit no output for the absent slot | Filtering, branches that emit only when guard is true |
| **Default** | Use a defined default value | Missing field has a valid business default |
| **Partial result** | Emit result tagged with a missing-data flag | Dashboards or interim decisions are allowed |
| **Fallback** | Switch to an alternative source or calculation | Backup service or secondary data source |
| **Error / reject** | Terminate processing with an explicit error | Required data missing or schema violation |
| **Compensate** | Trigger compensating action for already executed steps | Multi-side-effect workflows |

### 4.1. Skipping differs from emitting a token carrying absence

These two approaches have different semantics:

```text
Filter:
  input -> if condition holds: emit Present(value)
           if false: emit no token

Presence-aware transform:
  input -> emit Present(value) or Absent(reason) for every tick
```

In the first approach, the output stream is sparse; downstream receives no token for filtered-out elements. In the second, downstream receives a resolved outcome for every context, including absence. The second approach is useful when needing to know that a slot has finished evaluation, though it adds tokens/metadata and requires tag management.

### 4.2. Defaults must be defined by the domain

Consider a shipping-fee calculation system:

- `Present(0)` means the fee was calculated and equals 0.
- `Absent` may mean shipping fee does not apply to this order type.
- `Pending` means the shipping service has not returned a result yet.
- `Error` means the fee could not be computed due to a service failure.

Do not turn every state into `0`. If `Pending` is converted to `0`, orders could be underquoted. If `Error` is treated as `Absent`, the system hides operational failures.

## 5. Tags and When Absence Is Confirmed

In dynamic flows, tokens typically carry `requestId`, `key`, `iteration`, `epoch`, or `windowId`. Absence must also attach to the same context so downstream does not misinterpret it.

For example, per monitoring tick:

```text
(device-7, tick=10, Present(temperature=82))
(device-7, tick=11, Absent(reason="no sample in tick"))
(device-7, tick=12, Present(temperature=77))
```

If tick 11 simply has no token arriving on the channel, the consumer cannot tell whether it is confirmed absence or delayed data. A `TickClosed(device-7, 11)` signal or watermark allows finalizing tick 11 as having no valid sample per policy.

### 5.1. Presence/absence per logical tick

A synchronous model may define that at every logical tick, a signal is either present or absent. Once the tick closes, an actor can use absence as a control value. This differs semantically from an asynchronous queue merely reporting "no item currently available."

```mermaid
sequenceDiagram
    participant S as Sensor source
    participant T as Tick coordinator
    participant A as Alert actor
    S->>T: Sample(tick=20, value=84)
    T->>A: Present(84, tick=20)
    S-->>T: No sample for tick=21
    T->>A: TickClosed(21)
    Note over A: Slot tick=21 finalized as Absent
```

In a real implementation, the coordinator needs a condition for closing a tick: the source confirmed completion, a watermark passed a threshold, or a deadline arrived. Relying solely on brief silence can misclassify a slow message as absence.

### 5.2. Event time and watermarks

In distributed streams, events can arrive late or out of order. A watermark represents event-time progress according to the runtime's convention. When a watermark crosses a window boundary, the engine may decide the window is eligible to emit results or finalize absence for a key/window per policy.

A watermark is not an absolute proof that no older event remains. An event arriving after a watermark can be:

- Routed to a late-data stream.
- Used to emit a correction/retraction for a prior result.
- Dropped according to a published policy.
- Sent to an error branch or stored for manual handling.

Therefore, absence inferred from a watermark is always tied to **accepted lateness** and a late-data policy.

### 5.3. Timeout does not equal business absence

A timeout only indicates the system waited past a time limit. It does not prove data does not exist. For example, a customer lookup API failing to respond within 2 seconds may be due to slow networking; one must not assume the customer has no profile.

Represent them distinctly:

```text
Pending -> no answer yet
Timeout -> wait duration exceeded
Absent  -> confirmed no record per contract
Error   -> unable to determine due to failure
```

A policy may turn `Timeout` into `Unknown` or `Error`; turn it into `Absent` only when the business accepts timeout as sufficient evidence and states so explicitly in the contract.

## 6. Combining Multiple Inputs When One Branch Can Be Absent

Consider an order decision requiring `Price` and `Coupon`:

```mermaid
flowchart LR
    ORDER["Order"] --> PRICE["Price service"]
    ORDER --> COUPON["Coupon lookup"]
    PRICE --> JOIN["Presence-aware combine"]
    COUPON --> JOIN
    JOIN --> RESULT["Final quote"]
```

There are three cases:

1. `Price=Present`, `Coupon=Present`: compute price applying the coupon.
2. `Price=Present`, `Coupon=Absent`: compute price without coupon, if absence is confirmed.
3. `Price=Present`, `Coupon=Pending`: wait, because the coupon may still arrive.

If `Price=Absent` when price is required, the result may be `Rejected` rather than a default price.

### 6.1. Truth table for two inputs

Suppose an operator requires both slots to be resolved; if one slot is absent it emits `NoResult`, and if one slot errors it emits an error:

| A | B | Operator outcome |
| --- | --- | --- |
| Pending | Present | Pending |
| Present | Pending | Pending |
| Pending | Absent | Pending |
| Present | Present | Compute result |
| Present | Absent | `NoResult` or fallback per contract |
| Absent | Present | `NoResult` or fallback per contract |
| Absent | Absent | `NoResult` |
| Error | Present | Error |
| Present | Error | Error |

Some operators can **short-circuit**: if A is already absent and the contract states missing A definitely yields no result, it can finish without waiting for B. However, if full status reporting across all branches is needed, it must continue collecting B or receive its completion signal. This choice affects state retention time and resources.

### 6.2. Do not mix absence across different turns

If `Price(R-1)` is present and `Coupon(R-2)` is absent, you cannot conclude `R-1` has no coupon. Each slot must be matched under the same `requestId`/`orderVersion`/`tick`. Tags are part of the data contract, not merely logging metadata.

## 7. Java 17: Representing Pending, Present, Absent, and Error

Do not use a single `Optional<T>` to represent every state of an asynchronous stream. `Optional.empty()` may fit a **completed result with no value**, but it does not clarify whether data is pending, ended, or failed. The following example uses explicit types for each slot of a request.

```java
import java.util.Objects;

public class PresenceDataflowDemo {
    sealed interface PriceSlot permits PricePending, PricePresent,
            PriceAbsent, PriceFailed {}
    record PricePending() implements PriceSlot {}
    record PricePresent(long cents) implements PriceSlot {}
    record PriceAbsent(String reason) implements PriceSlot {}
    record PriceFailed(String message) implements PriceSlot {}

    sealed interface CouponSlot permits CouponPending, CouponPresent,
            CouponAbsent, CouponFailed {}
    record CouponPending() implements CouponSlot {}
    record CouponPresent(long discountCents) implements CouponSlot {}
    record CouponAbsent(String reason) implements CouponSlot {}
    record CouponFailed(String message) implements CouponSlot {}

    sealed interface Outcome permits Waiting, Quote, NoQuote, Rejected {}
    record Waiting() implements Outcome {}
    record Quote(long finalCents) implements Outcome {}
    record NoQuote(String reason) implements Outcome {}
    record Rejected(String reason) implements Outcome {}

    static Outcome combine(PriceSlot price, CouponSlot coupon) {
        if (price instanceof PricePending || coupon instanceof CouponPending) {
            return new Waiting();
        }
        if (price instanceof PriceFailed failed) {
            return new Rejected("Price: " + failed.message());
        }
        if (coupon instanceof CouponFailed failed) {
            return new Rejected("Coupon: " + failed.message());
        }
        if (price instanceof PriceAbsent absent) {
            return new NoQuote("Missing required price: " + absent.reason());
        }
        if (coupon instanceof CouponAbsent) {
            // Coupon absence is an accepted, resolved state: no discount.
            return new Quote(((PricePresent) price).cents());
        }

        long amount = ((PricePresent) price).cents();
        long discount = ((CouponPresent) coupon).discountCents();
        if (discount < 0 || discount > amount) {
            return new Rejected("Invalid coupon discount");
        }
        return new Quote(Math.subtractExact(amount, discount));
    }

    public static void main(String[] args) {
        Outcome pending = combine(
            new PricePresent(125_000), new CouponPending());
        Outcome absent = combine(
            new PricePresent(125_000), new CouponAbsent("no matching coupon"));
        Outcome present = combine(
            new PricePresent(125_000), new CouponPresent(15_000));

        System.out.println(pending); // Waiting[]
        System.out.println(absent);  // Quote[finalCents=125000]
        System.out.println(present); // Quote[finalCents=110000]
    }
}
```

Run with JDK 17 or later:

```bash
javac PresenceDataflowDemo.java
java PresenceDataflowDemo
```

The example shows that `CouponPending` and `CouponAbsent` lead to different outcomes: pending makes the operator wait, while confirmed absence allows pricing without a discount. `PriceAbsent` is rejected because price is a required input.

**Scope limitation:** this is a decision function for already externally tagged slots of a single request. It does not manage queues, timeouts, watermarks, retries, or request lifecycles itself. The runtime must guarantee `combine` is never invoked with two slots from different requests and must release state once the request completes.

## 8. Presence/Absence and Dynamic Flow Operators

### 8.1. Filter: drops tokens when guard is false

`Filter` emits a token only when the predicate is true:

\[
filter(x)=\begin{cases}Present(x),& predicate(x)=true\\NoOutput,& predicate(x)=false\end{cases}
\]

Example:

```java
static boolean isHighTemperature(int celsius) {
    return celsius >= 80;
}
```

Filter typically does not emit an `Absent` token for every dropped element. Thus the output token count can be smaller than the input count, and downstream cannot infer how many items were dropped without a counter or another signal.

### 8.2. Switch/route: presence on the selected branch

An actor can emit a token to exactly one branch according to a guard:

```mermaid
flowchart TD
    IN["Order"] --> CHECK{"amount > limit?"}
    CHECK -->|"Yes"| REVIEW["Present on Review branch"]
    CHECK -->|"No"| AUTO["Present on AutoApprove branch"]
    REVIEW --> R["Manual review"]
    AUTO --> A["Auto approve"]
```

The unselected branch receives no token for that turn. If downstream needs to know which branch was chosen, emit a control token containing the route/decision or a completion marker, instead of leaving other branches waiting indefinitely.

### 8.3. Merge: accepts tokens from active branches

`Merge` forwards tokens from whichever branch emits. It does not require tokens on all branches. If one branch is silent, merge can still forward tokens from the remaining branch. Output ordering across branches may depend on scheduling and arrival time.

### 8.4. Optional inputs and defaults

An actor can declare an optional input. When the slot is confirmed absent, the actor uses a default value per contract:

```text
basePrice = Present(100000)
coupon    = Absent

finalPrice = basePrice - 0
```

An optional input does not mean **never having to wait**. If a coupon might arrive late, the actor needs an absence-finalizing signal, deadline, or watermark before applying the default.

## 9. Determinism and Presence-Based Selection

A process can remain deterministic if presence/absence rules are determined from input tokens and context. For example:

```text
If Present(temperature >= 80) -> emit Alert
If Present(temperature < 80)  -> emit NoAlert
If Absent(tick closed)        -> emit SensorMissing
```

With the same sequence of tokens/tags and the same rules, the process produces the same output sequence. However, if the process checks **which channel currently has data** and chooses a branch by arrival order, the outcome can become schedule-dependent.

### 9.1. Do not equate "arrived first" with "semantically present"

Suppose two sources A and B both supply signals for tick `T-10`:

```text
A(T-10) arrives at 10:00:00.010
B(T-10) arrives at 10:00:00.200
```

If an actor considers B absent at 10:00:00.050 simply because no token has been seen yet, it may emit a result missing B. When B arrives later, the system must revise the result or drop the token. A better approach is keeping B pending until a completion signal, watermark, or contractual timeout arrives.

### 9.2. Schedule may change while slot semantics stay invariant

In dynamic dataflow, two requests can run interleaved:

```text
R-1: Price Present, Coupon Pending -> wait
R-2: Price Present, Coupon Absent  -> emit Quote
R-1: Coupon Present                -> emit Quote
```

The fact that `R-2` finishes before `R-1` does not alter the logical result of each request as long as tags and slots are kept separate. If the join uses a shared `latestCoupon` variable without keying by request, two turns can mix data and produce schedule-dependent results.

## 10. Buffers, Backpressure, and Absent-Slot Lifecycles

Confirmed absence can help release waiting state, but only when the runtime knows **which slots have completed**. If a join stores pending state for millions of requests with no completion signal, timeout, or watermark, memory can grow without bound.

Countermeasures:

- Cap the number of pending requests/slots.
- Use appropriate timeouts for requests with deadlines.
- Use watermarks or close markers for windows/partitions.
- Distinguish source errors from valid absence.
- Release tokens and state after emitting results or finalizing errors.
- Apply backpressure when downstream cannot keep up with resolved slots.
- Track counts of `Pending`, `Present`, `Absent`, and `Error` slots as well as pending slot age.

**Backpressure does not create absence.** It regulates emission/consumption rate. When a publisher does not emit because demand is 0, the consumer must not conclude data for the current slot is absent; the publisher may simply be waiting for demand.

### 10.1. Timeouts, watermarks, and close markers

| Mechanism | What can it confirm? | Limitation |
| --- | --- | --- |
| Timeout | Waited past the configured duration | Does not prove data does not exist |
| Watermark | Event-time progress passed a threshold per policy | Very late events may still appear |
| Close marker | Producer/partition confirms scope end | Must be reliable and carry the right tag/partition |
| Explicit Absent token | Specific slot confirmed to have no value | Must ensure markers are not lost or mis-versioned |
| End-of-stream | Entire stream will emit no new tokens | Does not mean every key/window has results unless state is closed properly |

## 11. Testing and Observability

Tests should focus on the difference between **not yet arrived** and **confirmed not present**:

1. **Prolonged pending:** temporary lack of tokens; operator must not emit absence prematurely.
2. **Explicit absence:** receive absent marker for the right tag; operator applies the defined policy.
3. **Late tokens:** present token arrives before/after deadline or watermark; verify late-data policy.
4. **Conditional branches:** true guard emits only on the selected branch; remaining branch is closed or not awaited by a strict join.
5. **Null payload:** if schema allows null, verify null is not mistaken for a missing token.
6. **End-of-stream:** source termination is handled separately from slot absence.
7. **Errors and retries:** source errors are not turned into valid absence; retries do not cause duplicate side effects.
8. **Tag isolation:** absence of request A does not affect concurrently running request B.
9. **State cleanup:** once a slot is finalized, pending state is released and old tokens cannot enter a new turn.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `tokens_present_total` | Number of value tokens emitted |
| `slots_absent_total` | Number of slots confirmed absent |
| `slots_pending` | Number of unresolved slots |
| `slot_resolution_latency` | Time from slot open to present/absent/error |
| `late_tokens_total` | Tokens arriving after slot/window closure |
| `join_unmatched_slots` | Number of slots waiting for counterpart inputs |
| `default_applied_total` | Number of times default values were applied |
| `branch_skipped_total` | Number of times a branch was not activated |

These are illustrative metric names. Avoid using individual unique `requestId` or `deviceId` values as labels if cardinality can grow unboundedly; specific IDs belong in logs/traces.

## 12. Practice Exercises

### Exercise 1: Distinguishing states

A consumer reads a channel at 10:00:00, but the queue is empty. The producer is still active and emits a token at 10:00:01.

1. Is the state at 10:00:00 `Absent` or `Pending`?
2. What must happen for the consumer to conclude the tick's slot is absent?
3. Why does a timeout not necessarily prove a record does not exist?

### Exercise 2: Choosing an absence policy

An order has a required `Price` and an optional `Coupon`. `Price` is available; `Coupon` lookup returns one of three states: pending, absent, error.

Describe sensible behavior for the combining actor in each state. Why should `0` not be used as a replacement value for all states?

### Exercise 3: Presence per tick

A sensor source emits:

```text
tick 1: Present(70)
tick 2: no token
tick 3: Present(85)
```

If the system needs to produce one status per tick, propose a protocol to distinguish tick 2 absent from pending. What is the role of a tick-close marker or watermark?

### Exercise 4: Joining multiple requests

Two requests `R-1` and `R-2` execute interleaved. `Price(R-1)` is present, `Coupon(R-2)` is absent, `Coupon(R-1)` is present, and `Price(R-2)` is present.

1. Why cannot a single shared `couponAbsent` variable be used for both requests?
2. Which tag or key should be kept in the join state?
3. How is each request's state resolved?

### Exercise 5: Distinguishing operators

Given a temperature stream. Requirements:

1. Emit items only when temperature is 80 or above.
2. For every tick, explicitly emit `Alert` or `NoAlert`.
3. Wait for both sources to resolve present/absent before creating a snapshot.

Choose among `filter`, presence-aware transform, and join; explain the differences in token counts and firing conditions.

### Reference Answers

- **Exercise 1:** At 10:00:00 it is `Pending`: an empty queue only means no token is ready yet. The consumer finalizes absence only upon receiving a tick-close marker, a watermark crossing a threshold, or source protocol confirmation that the slot finished. A timeout is a wait limit, not proof of non-existence.
- **Exercise 2:** `Pending` waits; confirmed `Absent` calculates price with no coupon discount; `Error` reports an error or uses a business-approved fallback. `0` can be a valid zero-discount coupon, yet cannot simultaneously represent pending, absence, and error.
- **Exercise 3:** The source/coordinator emits `TickClosed(2)` or a watermark showing tick 2 completed within lateness bounds; the consumer then produces `Absent(tick=2)`. Before the marker, the slot stays pending. A watermark defines event-time progress per policy rather than guaranteeing no ultra-late events exist.
- **Exercise 4:** A shared variable can let R-2's absence affect R-1. Join state needs a key such as `(requestId, version)` and separate Price/Coupon slots per key. R-1 joins two present values; R-2 joins a present Price with an absent Coupon and applies the no-discount rule.
- **Exercise 5:** (1) `filter` creates a sparse stream and drops tokens when the guard is false; (2) presence-aware transform emits one present/absent status per tick; (3) join waits until slots from both sources resolve under the same tick/tag before emitting a snapshot.

## Summary

In dynamic dataflow, **the presence or absence of a token can control actor firing and processing branches**. It is vital to distinguish confirmed absence from pending, null, error, and end-of-stream. An empty queue only means no data is ready yet; concluding a slot has no token requires a tag/context together with a finalizing signal such as a completion marker, watermark, or source contract. When combining multiple inputs, each slot must be resolved under the exact request/tick/epoch and apply explicit wait, skip, default, partial result, or error policies. These rules allow dynamic flows to handle sparse data, conditional branches, and uneven inputs without confusing unarrived data with truly absent data.

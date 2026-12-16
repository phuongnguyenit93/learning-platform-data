# Conditional Branching, Routing, and Branch Merging

In **dataflow programming**, a token travels through a processing graph and may encounter a decision point: which branch should the data take next? For example, a transaction might be routed to additional verification if it exceeds a threshold; an order might follow an express or standard shipping flow; an event might be routed to a worker responsible for a specific customer. Once a branch completes its processing, the result can return to a common point to continue the pipeline.

This is the group of techniques known as **conditional branching**, **routing**, and **branch merging**. In the **DATAFLOW_PROGRAMMING** module, they relate to dynamic graphs, firing conditions, data dependencies, scheduling, backpressure, distributed processing, and implementations using Java or Reactive Streams libraries.

## 1. What Is Conditional Branching in a Dataflow Graph?

A conditional node reads a token's data or metadata, evaluates a predicate, and decides the next path. For example, an order processing service can classify orders based on total value:

```mermaid
flowchart TD
    A["Receive order"] --> B["Validate data"]
    B --> C{"Total amount >= threshold?"}
    C -->|"Yes"| D["Additional review"]
    C -->|"No"| E["Standard flow"]
    D --> F["Branch merge"]
    E --> F
    F --> G["Persist order status"]
```

For a single order token, only one of the two branches is chosen. Once that branch finishes, the result goes to the common **Branch merge** step. This is the familiar if/else structure, represented as nodes and edges of a processing graph.

A conditional branch has three parts:

1. **Predicate:** the expression determining the matching branch.
2. **Router/selector:** maps the predicate outcome to an output port or stream.
3. **Processing branches:** each branch performs its own transformation and may emit its result back to a common point.

### A branching graph does not necessarily mean a changing topology

Distinguish between:

- **Fixed topology, changing execution path:** both branches are already declared in the graph, but each token traverses only the selected branch. This is the common case for if/else, switch, filter, or router.
- **Data-driven task creation:** the number of branches or subtasks is known only after reading the token. For example, creating one task per line item in an order.
- **Mutating a running topology:** adding/removing operators or rewiring edges of an active pipeline. This is a stronger change that requires managing topology versions, state, and in-flight elements.

Thus, a flow with conditional branching can be **dynamic in the token's path**, even when the operator structure is known upfront.

## 2. Distinguishing Branch, Route, Filter, and Fan-Out

These operations look similar but carry different semantics:

| Operation | What happens to a token | Example |
| --- | --- | --- |
| **Branch / if-else** | Selects one of mutually exclusive branches | Express or standard shipping order |
| **Multi-way route / switch** | Selects one port among many based on key or data type | Routing events by `eventType` |
| **Filter** | Keeps tokens meeting a condition; non-matching tokens are excluded from that output stream | Keeping only valid transactions |
| **Fan-out / fork** | One token spawns multiple tasks or copies to be processed across multiple branches | Sending data concurrently to risk check and credit limit check |
| **Broadcast** | Sends the same information to multiple subscribers/branches per contract | Pushing new configuration to multiple workers |
| **Merge** | Combines outputs from multiple branches into a single common stream | Merging results from express and standard branches |
| **Join** | Combines interdependent results, usually requiring all corresponding inputs | Confirming an order only when both inventory and payment results arrive |

### Branch differs from fan-out

With **mutually exclusive branching**, a token takes exactly one path:

```mermaid
flowchart TD
    A["Token X"] --> B{"Select branch"}
    B --> C["Branch 1"]
    B --> D["Branch 2"]
    C --> E["One result for X"]
    D --> E
```

With **fan-out**, the same token can spawn multiple independent tasks:

```mermaid
flowchart TD
    A["Token X"] --> B["Risk check"]
    A --> C["Inventory check"]
    A --> D["Tax calculation"]
    B --> E["Join results"]
    C --> E
    D --> E
```

If all three fan-out branches are required, the join step must know when all three results are ready. If it is merely a mutually exclusive branch, the merge step must not wait on an unselected branch. This is a critical distinction to avoid hanging the pipeline.

### Filter differs from route

Filter usually removes elements that do not satisfy the condition from the operator's output. It does not automatically create a separate processing branch for rejected elements. If both cases are needed, use a two-port router or split into two streams:

```text
validEvents   = events where isValid(event)
invalidEvents = events where not isValid(event)
```

That way, invalid data can still be sent to a dead-letter stream where reasons are recorded for investigation, rather than disappearing from the system.

## 3. Building Stable Branch Selection Conditions

Branching conditions should be treated as part of the **data and business contract**. Clearly specify:

- Which field is used as input to the predicate?
- Is that field required, nullable, or potentially missing?
- In what unit is the threshold compared, and which branch receives boundary equality?
- What point-in-time snapshot is the condition evaluated against?
- Where does data go if it is invalid or configuration cannot be read?

For example, the condition:

```text
express = order.totalVnd >= 1_000_000
```

must explicitly define `totalVnd` as an integer in Vietnamese Dong, whether the threshold includes exactly 1,000,000, and how to handle a missing or null total field.

### Predicates should be pure with clear outcomes

A pure predicate (*pure function*) depends only on the inputs passed to it and produces no side effects. This ensures the same token with the same rule version yields the same decision, supporting retries, testing, and replay.

Avoid having a predicate call external services directly, read the system clock, or mutate shared state without recording the outcome. If a decision depends on external data such as credit limits or policy versions, treat that data as a **versioned input** to the decision, or record the chosen decision so it can be explained later.

For example, if an order is routed under policy `shipping-policy-v3`, the event should store `policyVersion` or decision metadata. When retrying a few minutes later, the system must not accidentally pick a different branch just because current configuration moved to `v4`.

### Multiple conditions: priority order must be explicit

With multiple branches, a router can use a priority order:

```text
if order.isCancelled:
    route CANCELLED
else if order.isFraudSuspected:
    route FRAUD_REVIEW
else if order.totalVnd >= expressThreshold:
    route EXPRESS
else:
    route STANDARD
```

If an order is simultaneously cancelled and suspected of fraud, which branch is taken depends on condition ordering. Design conditions to be mutually exclusive where possible, or document priority explicitly when they overlap.

When switching on event type, include a default branch for unknown types:

```text
switch event.type:
    PAYMENT_RECEIVED -> paymentFlow
    ORDER_CREATED    -> orderFlow
    ORDER_CANCELLED  -> cancellationFlow
    otherwise        -> unknownEventFlow
```

A default branch lets the system handle safely when producers send a new event type or malformed schema. Unrecognized types should not be silently dropped if business rules require auditing or error responses.

## 4. Branch Merging: Merge Is Not Join

After selecting a branch, the result usually needs to return to the common pipeline. However, the term "branch merging" can describe two different mechanisms:

**Merge:** forwards elements from multiple branches into a single stream. Whenever a branch emits an item, it can proceed without waiting on other branches.

**Join:** waits for and combines related results, such as those sharing the same `orderId`. It needs to know the exact set of required inputs and completion criteria.

| Criterion | Merge | Join |
| --- | --- | --- |
| Purpose | Combine multiple output sources | Produce a result from multiple related inputs |
| Are all branches required? | Not necessarily | Usually yes, per the join contract |
| Emission timing | When any branch has an item and downstream can accept | When all corresponding elements/conditions are met |
| Relationship between tokens | Can be independent | Usually matched by key, position, or window |
| Example | Merging logs from multiple workers | Joining an order with its payment by ID |

### Merging an if/else branch

In a mutually exclusive branch, only the selected branch produces a result for the current token. A merge point can accept outputs from both branches topologically, yet per execution only one branch emits:

```mermaid
flowchart LR
    A["Order"] --> B{"Route"}
    B -->|"EXPRESS"| C["Calculate express fee"]
    B -->|"STANDARD"| D["Calculate standard fee"]
    C --> E["Common result"]
    D --> E
    E --> F["Save order"]
```

If the merge is designed as a barrier waiting for both C and D, it will wait forever because the unselected branch emits no token. For this kind of graph, use an operator that combines **alternative results** (union/merge) or a shared result type; do not use a join that requires both inputs.

### Joining a fan-out

Conversely, if a token is split into two required tasks:

```mermaid
flowchart LR
    A["Order X"] --> B["Check inventory"]
    A --> C["Authorize payment"]
    B --> D["Join by orderId"]
    C --> D
    D --> E["Confirm order"]
```

`Confirm order` should run only when both inventory and payment results exist for the same `orderId`. If one branch fails, is cancelled, or never emits, the join needs a timeout, retry, compensation, or error-reporting policy. Absence of a token must not be treated as an empty success.

## 5. A Common Output Contract Across Branches

Branches may perform different work, yet when merged they should emit a **common result type**. For example:

```java
enum ShippingMode {
    EXPRESS, STANDARD
}

record ShippingResult(
    String orderId,
    ShippingMode mode,
    long feeVnd,
    String decisionId
) {}
```

Both the express and standard branches return `ShippingResult`. Downstream nodes do not need to know how each branch calculated the fee internally; they only depend on the output contract.

When each branch has a different payload, use a tagged union / sealed type:

```java
sealed interface ReviewResult
    permits Approved, NeedsManualReview, Rejected {}

record Approved(String orderId) implements ReviewResult {}
record NeedsManualReview(String orderId, String reason)
    implements ReviewResult {}
record Rejected(String orderId, String reason)
    implements ReviewResult {}
```

With an explicit tag/type, downstream knows which case produced the result and handles it by result type. Using an arbitrary map risks missing fields or misinterpreting payload types.

A branch-merge contract should include:

- **Correlation key:** e.g., `orderId`, so results from two different requests are not mixed;
- **Branch ID or decision:** which branch was selected;
- **Shared schema:** required fields, nullable fields, and data types;
- **Decision metadata:** rule/policy version and branch selection reason if auditing is needed;
- **Terminal semantics:** whether the chosen branch completed normally, failed, or was cancelled;
- **Idempotency key:** prevents duplicate side effects on retry.

## 6. Java 17 Example: Selecting One Branch with CompletableFuture

`CompletableFuture` lets you express an asynchronous decision and create only the work chain for the selected branch. `thenCompose` is appropriate when the result of a previous step determines which future executes next.

Example service selecting a shipping mode by total order value:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ConditionalRouteDemo {
    record Order(String id, long totalVnd) {}

    enum ShippingMode {
        EXPRESS, STANDARD
    }

    record ShippingResult(
        String orderId,
        ShippingMode mode,
        long feeVnd
    ) {}

    static ShippingMode chooseMode(Order order) {
        return order.totalVnd() >= 1_000_000
            ? ShippingMode.EXPRESS
            : ShippingMode.STANDARD;
    }

    static CompletableFuture<ShippingResult> quoteExpress(
        Order order, ExecutorService executor
    ) {
        return CompletableFuture.supplyAsync(
            () -> new ShippingResult(order.id(), ShippingMode.EXPRESS, 0),
            executor
        );
    }

    static CompletableFuture<ShippingResult> quoteStandard(
        Order order, ExecutorService executor
    ) {
        return CompletableFuture.supplyAsync(
            () -> new ShippingResult(order.id(), ShippingMode.STANDARD, 30_000),
            executor
        );
    }

    static CompletableFuture<String> process(
        Order order, ExecutorService executor
    ) {
        return CompletableFuture
            .supplyAsync(() -> chooseMode(order), executor)
            .thenCompose(mode -> {
                // Only the future of the selected branch is created and executed.
                if (mode == ShippingMode.EXPRESS) {
                    return quoteExpress(order, executor);
                }
                return quoteStandard(order, executor);
            })
            // Both branches converge at the same continuation.
            .thenApply(result ->
                "Order " + result.orderId()
                    + " uses " + result.mode()
                    + ", fee = " + result.feeVnd() + " VND"
            );
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Order expressOrder = new Order("O-100", 1_500_000);
            Order standardOrder = new Order("O-101", 250_000);

            System.out.println(process(expressOrder, executor).join());
            System.out.println(process(standardOrder, executor).join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Output:

```text
Order O-100 uses EXPRESS, fee = 0 VND
Order O-101 uses STANDARD, fee = 30000 VND
```

In this example:

1. `chooseMode` produces a decision from the order data.
2. `thenCompose` selects the future for the `EXPRESS` or `STANDARD` branch.
3. Only the selected branch runs; the other branch is not a pending task.
4. `thenApply` is the common step after branch convergence, receiving the same `ShippingResult` type.

`thenCompose` flattens `CompletableFuture<CompletableFuture<T>>` into `CompletableFuture<T>`, expressing a dependency where the next branch is known only after the condition result is available.

**Note:** this example illustrates dependency structure, not a real shipping system. In production, handle fees, timeouts, retries, service errors, and decision metadata. `join` in `main` only waits to print the demo; do not block processing threads in an asynchronous pipeline serving many requests.

### When multiple branches must run and then combine results

That is fan-out and join, not if/else. Example:

```java
CompletableFuture<InventoryResult> inventory =
    checkInventory(order, executor);

CompletableFuture<PaymentResult> payment =
    authorizePayment(order, executor);

CompletableFuture<Confirmation> confirmation =
    inventory.thenCombine(payment, (stock, paid) -> {
        if (!stock.available() || !paid.authorized()) {
            throw new IllegalStateException("Order cannot be confirmed");
        }
        return new Confirmation(order.id(), "CONFIRMED");
    });
```

Here both branches are launched; `thenCombine` waits for both futures to complete successfully. If one branch fails, the combined future also completes exceptionally unless a recovery policy is added.

## 7. Branching in Reactive Streams Pipelines

Reactive Streams defines the `Publisher`–`Subscriber` protocol, `request(n)`, `onNext`, `onComplete`, and `onError`; the standard interfaces themselves do not provide a full set of `filter`, `partition`, or `merge` operators as stream-processing libraries do. Those operators usually come from frameworks built on Reactive Streams.

A pipeline can express the routing idea as follows:

```text
orders
  -> validate
  -> route by totalVnd
       ├─ totalVnd >= threshold -> expressFlow
       └─ otherwise             -> standardFlow
  -> merge selected branch outputs
  -> persist
```

When using a specific library, choose operators with the right semantics:

- **filter(predicate):** keeps only items satisfying the predicate; does not emit a separate branch for rejected items.
- **partition or two complementary filters:** splits elements into two streams by predicate.
- **flatMap/concatMap:** maps each element to an inner publisher; `flatMap` typically allows interleaving, whereas `concatMap` preserves sequential processing order per library contract.
- **merge:** combines output streams that may emit interleaved items.
- **switchIfEmpty or equivalent:** selects a fallback source when the main stream completes without emitting items; distinguish empty completion from errors.

Operator names and details vary across libraries. Check how each operator handles cancellation, errors, prefetch, concurrency, and ordering.

### Backpressure during routing

A router does not eliminate backpressure requirements. If the `EXPRESS` branch processes slowly, that branch's buffer can grow even if the `STANDARD` branch still has capacity. Depending on the framework, demand may propagate backward through the branch, buffers may be bounded, or the system must pick an overflow policy.

If two branches have very different loads, monitor separately:

- Number of tokens routed into each branch;
- Queue depth and wait time of each branch;
- Processing rate and error rate by route type;
- Number of timed-out or cancelled requests;
- Number of results waiting at the merge point.

Do not use an unbounded buffer to mask a branch that is persistently slower than the incoming data rate.

## 8. Branch Completion States to Handle

A branch may fail to emit a result for several reasons. Branch merging must interpret states accurately:

| Branch state | Meaning | Common handling |
| --- | --- | --- |
| **Not selected** | Predicate routed the token to another branch | Do not wait on this branch; merge the alternative result from the selected branch |
| **Selected, pending** | Branch is processing or waiting on I/O | Wait according to timeout/cancellation policy |
| **Completed empty** | Branch was selected but emitted no items | Handle empty per contract: not-found result, fallback, or business error |
| **Completed with result** | Branch emitted a valid result | Forward the result to the merge point |
| **Failed** | Branch terminated with an error | Retry, fallback, dead-letter, or propagate error |
| **Cancelled** | Work is no longer needed or cancelled by downstream | Release resources and record cancelled status |

In particular, **not selected** differs from **selected but completed empty**. The former is a routing decision; the latter is the outcome of a branch that actually ran. If both are represented identically as a stream emitting no items, downstream may be unable to distinguish the reason.

An explicit result type can be used:

```java
sealed interface BranchOutcome<T>
    permits SelectedValue, SelectedEmpty, NotSelected {}

record SelectedValue<T>(T value) implements BranchOutcome<T> {}
record SelectedEmpty<T>(String reason) implements BranchOutcome<T> {}
record NotSelected<T>(String selectedBranch) implements BranchOutcome<T> {}
```

This is an illustrative type. An application can use `Optional`, `Either`, `Result`, sealed interfaces, or dedicated metadata, as long as enough information is preserved to distinguish the states the business cares about.

### Errors and fallbacks

If an express branch calls an external service and fails, options include:

- Retry with bounded attempts and backoff;
- Fall back to a backup service if policy allows;
- Send the request to a dead-letter queue for later handling;
- Report an error to the caller and terminate the request.

Do not automatically switch from `EXPRESS` to `STANDARD` when `EXPRESS` fails if doing so violates delivery-time commitments or cost rules. Fallback is a **business decision** that must be documented and auditable.

## 9. Conditional Branching in Distributed Systems

When branches execute across multiple workers or services, routing decisions and branch merging need additional metadata:

1. **Correlation ID:** attach the same `requestId`/`orderId` to all related results.
2. **Branch ID:** identifies which branch a result belongs to, avoiding mixing outputs from different executions.
3. **Decision version:** records the rule/config version used to make the decision.
4. **Idempotency key:** protects side effects when a branch is retried.
5. **Deadline/timeout:** avoids holding join state indefinitely when a branch fails to respond.
6. **State persistence:** stores the selected branch, completion status, and received results if recovery from failure is required.

### Correlating results by key

When multiple requests run concurrently, a join must not simply count "two results received." It must verify that the two results belong to **the same request**:

```text
joinState["O-100"] = {
    inventory: received,
    payment: pending
}

joinState["O-101"] = {
    inventory: received,
    payment: received
}
```

`O-101` is eligible for confirmation; `O-100` must still wait for payment. Inventory for `O-100` must never be joined with payment for `O-101`.

### Fan-out and branch-set completion

With dynamic branching, the branch count can be determined from runtime data. An aggregation step needs to know:

- When upstream **has finished creating the branch set**;
- How many branches are required;
- Which branches are optional or skipped;
- Under what condition the aggregated result may be emitted;
- How failed, duplicate, or late branches are handled.

Counting completed branches alone is insufficient if upstream can still create new branches. A signal or closed-set state (*fan-out closed*) is needed before concluding the join has received all results.

## 10. Testing Branching and Merging

Tests that cover only the common path will miss many bugs. Coverage should include:

| Test case | What to verify |
| --- | --- |
| Predicate true | Token goes to the right branch |
| Predicate false | Token enters the alternative branch |
| Value equals threshold | `>=` vs `>` rule is implemented accurately |
| Missing/null field | Schema validation or default applied, not routed randomly |
| Unknown event type | Enters default branch or dead-letter |
| Selected branch completes empty | Merge/fallback handles empty completion properly |
| Unselected branch | No join waits on that branch |
| Selected branch fails | Retry/fallback/error behaves per policy |
| Two interleaved requests | Correlation key prevents cross-matching |
| Retry of the same token | Side effects are not unintentionally duplicated |
| Slow branch and full buffer | Backpressure/timeout works properly |
| Late fan-out closure | Join does not emit results prematurely |

For pure predicates, test boundary value tables and use property-based tests if conditions have many combinations. For asynchronous pipelines, use simulated schedulers/clocks if supported by the framework to test timeouts, completion order, and cancellation without depending on machine wall-clock time.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using join for two mutually exclusive if/else branches | Merge node waits forever for the unselected branch | Use merge/union for alternative results |
| Using merge when results from multiple branches are all required | Result emitted prematurely with only partial data | Use a keyed join/barrier |
| Using only filter while expecting to process dropped items | Invalid data vanishes | Route into two streams or use a dead-letter stream |
| Predicate depends on mutable config without storing version | Retries may select a different branch | Attach decision/version to metadata |
| Matching results solely by arrival order | Results of two requests get mixed | Match by correlation key |
| Treating a failed branch as an empty branch | Failure cause lost, wrong output produced | Distinguish empty, error, and not-selected |
| Unbounded concurrency/buffer per branch | Slow branch drives up memory usage | Bound load and apply backpressure |
| Automatic fallback without business approval | Alters cost or service commitments | Define and record fallback policy |
| Join emits before fan-out is closed | Late-created branches are missed | Require a branch-set close signal before completing |

## 12. Self-Check Exercises

**Question 1.** An order selects only `EXPRESS` or `STANDARD`. Should the branch-merge step wait for both branches to emit a result?

*Answer:* No. These are mutually exclusive branches. Only the selected branch produces a result; use merge/union to bring the result back to the common stream.

**Question 2.** An order spawns two required tasks: inventory check and payment authorization. Should you use merge or join before confirming?

*Answer:* Join, because both results with the same order key are required. Merge only combines streams and does not automatically wait for both results.

**Question 3.** A branch is selected, succeeds, and emits no items. Is this state the same as an unselected branch?

*Answer:* No. The selected branch executed and completed empty; the unselected branch never ran. The contract should represent these two cases separately if downstream needs to distinguish them.

**Question 4.** A router uses `totalVnd >= 1_000_000`. Where does an order with a total of exactly 1,000,000 go?

*Answer:* The `EXPRESS` branch, because the condition uses `>=`. This is a boundary case that should be covered in tests.

**Question 5.** `InventoryReady` and `PaymentApproved` arrive at a join. Can they be matched by arrival order?

*Answer:* Not safely when multiple orders run concurrently. Match by `orderId` or the corresponding correlation key.

**Question 6.** An `EXPRESS` branch fails and the system falls back to `STANDARD`. What needs to be recorded?

*Answer:* Decision/fallback metadata, failure cause, policy version, correlation ID, and retry state for auditability and to prevent duplicate side effects.

## Takeaways

**Conditional branching** chooses a token's path via predicates; **routing** directs tokens to the right port; **fan-out** spawns multiple tasks; **merge** combines alternative or independent outputs; **join** waits for and combines related results. Distinguishing these mechanisms properly prevents waiting on unselected branches or emitting results with incomplete data.

In a reliable dataflow pipeline, make predicates and policy versions explicit, define a common output contract, use correlation keys, distinguish empty/error/cancelled states, set buffer limits, and specify branch-set completion criteria. When those decisions are explicit, a dynamic graph can route flexibly while preserving correctness, observability, and recoverability.

# Tagged Streams for Distinguishing Computation Instances

## Learning objectives

After this lesson, learners will be able to:

- Explain **tagged-token dataflow** and why a node needs to distinguish **firing instances** when multiple datasets traverse a graph concurrently.
- Represent a token as a **`(tag, value)`** pair and understand how multi-input nodes pair tokens belonging to the **same computation context**.
- Distinguish invocation tags, loop tags, element tags, and business keys; know when to join by key or window rather than arrival order.
- Compare single-pass DAG execution with **dynamic/tagged-token dataflow** having multiple simultaneously active computation instances and feedback loops.
- Design rules for generating, preserving, transforming, and retiring tags; recognize mismatch bugs, hung joins, duplicate data, and unbounded buffers.
- Build a Java example illustrating a tag-based join node and relate it to `CompletableFuture`, Reactive Streams, scheduling, backpressure, and distributed processing.

In **Dataflow Programming**, a graph expresses dependencies: when required inputs are present, a node performs its transformation and emits results to downstream nodes. In a simple model, we often picture **each edge holding one value for one computation**. In real-world systems, multiple requests, elements, or loop iterations can traverse **the same graph** at the same time. Relying solely on values and arrival order makes combining nodes prone to mixing results from different computations. **Tagging tokens** is one way to solve that context-identification problem.

## 1. The problem: one graph, multiple interleaved runs

Consider the expression:

\[
z=(a+b)\times(c-d)
\]

An expression-evaluation graph has two independent branches: `Add` computes `a+b`, `Subtract` computes `c-d`, and `Multiply` requires both results.

```mermaid
flowchart LR
    IN["Input"] --> SUM["Add a+b"]
    IN --> DIFF["Subtract c-d"]
    SUM --> MUL["Multiply"]
    DIFF --> MUL
    MUL --> OUT["Result z"]
```

With **one** dataset, the `Add` and `Subtract` results obviously pair together. Now suppose two requests arrive almost simultaneously:

| Run | `a` | `b` | `c` | `d` | `a+b` | `c-d` | Correct `z` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `R-101` | 2 | 3 | 10 | 4 | 5 | 6 | 30 |
| `R-102` | 7 | 1 | 20 | 8 | 8 | 12 | 96 |

Due to differing processing times and scheduling, tokens may reach `Multiply` in the order:

```text
From Add branch:       5 (R-101), 8 (R-102)
From Subtract branch: 12 (R-102), 6 (R-101)
```

If `Multiply` pairs the first element from each branch, it might compute **`5 × 12 = 60`** and **`8 × 6 = 48`**, both wrong. Addition and subtraction themselves computed accurately; the bug lies in the **rule for combining results across branches**.

A tagged design carries labels along:

```text
Add:      (R-101, 5),  (R-102, 8)
Subtract: (R-102, 12), (R-101, 6)

Multiply: pairs tokens sharing the same tag
          R-101 -> 5 × 6  = 30
          R-102 -> 8 × 12 = 96
```

Arrival order between the two runs can differ while still producing the **exact same logical pairing**. This is the core motivation behind *tagged-token dataflow*.

## 2. Tagged tokens and firing semantics

In a tagged model, a token can be visualized as:

\[
\operatorname{Token} = (\text{tag},\ \text{value})
\]

`value` is the actual data such as a number, record, vector, or intermediate result. `tag` identifies the **computation instance or context** to which the value belongs. In a more general model, a token's destination is also identified by the **node and input port**; the input port is the connection point, not necessarily part of the `tag` field itself.

For example:

```text
Token at LEFT  port of Multiply: (tag=R-101, value=5)
Token at RIGHT port of Multiply: (tag=R-101, value=6)
```

The `Multiply` node can **fire** for `R-101` when every required port holds a token carrying tag `R-101`. After computing, it emits token `(R-101, 30)` to the next node.

### 2.1. Tag-based token matching rule

For a two-input node `F`, the basic rule is:

\[
F((t,x),(t,y)) \longrightarrow (t,f(x,y))
\]

Two tokens with the **same tag `t`** can be paired to compute `f(x,y)`. Two tokens with different tags **must not be paired** merely because they arrived earlier or sit at the head of a queue. For a multi-port node, each port must hold a matching token according to the **node's specific firing rule**; some operators need only one port, some need all, and some need a window or set of tokens.

```mermaid
flowchart LR
    LA["LEFT: (R-101, 5)"] --> J["Join by tag"]
    LB["LEFT: (R-102, 8)"] --> J
    RA["RIGHT: (R-102, 12)"] --> J
    RB["RIGHT: (R-101, 6)"] --> J
    J --> OA["(R-101, 30)"]
    J --> OB["(R-102, 96)"]
```

The diagram illustrates two independent runs **sharing one node blueprint**. Note that the edges above can represent token streams flowing into the same port, rather than necessarily four separate physical edges.

### 2.2. What is a tag used for?

A tag must carry enough information to identify **which tokens are permitted to interact with each other**:

| Possible tag component | Meaning | Example |
| --- | --- | --- |
| `runId` / `requestId` | Distinguishes requests or jobs | `R-101`, `R-102` |
| `invocationId` | Distinguishes function calls or nested tasks | `call-17` |
| `iteration` / `epoch` | Distinguishes loop rounds or state generations | `0`, `1`, `2` |
| `elementIndex` / `sequence` | Distinguishes multiple items within the same run | `index=42` |
| `scope` / `path` | Distinguishes branches of recursive calls or subtasks | `root/left/3` |

A tag is often a **composite key**, such as:

```text
Tag(runId = "R-101", invocationId = "calc-total",
    iteration = 2, elementIndex = 17)
```

Not every system needs all fields above. Design granularity so that **tokens meant to combine share the same tag**, while **tokens that must not combine have different tags**.

**A tag is not synonymous with a timestamp, thread ID, or machine name.** One computation run can span multiple threads or machines; execution timing is not the logical identity of that run. Observability `traceId` or `correlationId` helps trace journeys similarly, yet a single trace ID may not suffice to separate **loops, subtasks, or individual elements**. When using business IDs like `orderId`, account for the fact that the same order can be updated multiple times.

## 3. From static dataflow to dynamic/tagged-token dataflow

### 3.1. Static view (*static dataflow*)

In a classical static dataflow model, a node **instance** is typically considered ready when every required input edge holds a token. To avoid multiple runs overwriting or mixing results, the runtime may cap active tokens per edge or enforce completion barriers between runs. This model is convenient for finite DAGs and single-run computations.

However, if the same graph structure is used for overlapping invocations, we need a way to distinguish them or instantiate separate copies of the graph.

### 3.2. Dynamic view with tagged tokens

In **dynamic/tagged-token dataflow**, multiple tokens bearing **different tags** can coexist within a region of the graph. Operators use tags to locate tokens sharing the same context. One logical node can fire repeatedly for different tags, even before the whole graph completes a prior run.

```mermaid
flowchart LR
    SOURCE["Multiple requests / loops"] --> SPLIT["Fan-out (preserve tag)"]
    SPLIT --> A["Branch A"]
    SPLIT --> B["Branch B"]
    A --> MATCH["Tag-based matching store"]
    B --> MATCH
    MATCH --> OUT["Per-run results"]
```

| Characteristic | Simple static dataflow | Tagged-token/dynamic dataflow |
| --- | --- | --- |
| Active computation runs | Usually easiest to model one run per graph region | Multiple interleaved runs on the same nodes/edges |
| Data identification | Port position and execution phase may suffice | Adds tags to identify token context |
| Multi-input nodes | Pairs tokens by single-run state | Pairs tokens with compatible tags across ports |
| Loop/nested call support | Usually requires external round coordination | Tags can carry iteration/invocation context |
| Overhead | Simple model, minimal metadata | Must store, match, and manage tag/token lifecycles |
| Risks | Limited overlap without extra mechanisms | Wrong tags, missing tokens, growing join-wait memory |

This is a **model comparison**, not a rule that every real framework falls cleanly into one column. A DAG engine can separate runs with `runId`; a streaming engine can partition by key; a static dataflow model can also be reused across externally coordinated batches.

## 4. Propagating, transforming, and retiring tags in the graph

Tags are part of execution semantics, so they cannot be added or stripped arbitrarily.

### 4.1. Fan-out typically preserves the tag

When the same token enters two independent branches, each branch receives the same **context** for that data:

```text
Input: (R-101, Order)

Branch A -> (R-101, PriceResult)
Branch B -> (R-101, RiskResult)

Join    -> (R-101, Decision)
```

If one branch drops the tag, the join can no longer tell which run that result belongs to. If one branch alters the tag differently from the other, the join may **wait forever** for a compatible pair.

### 4.2. Loops must distinguish iterations

Consider state updates:

\[
s_{k+1}=f(s_k,e_k)
\]

where `s_k` is the state at round `k` and `e_k` is the corresponding input. One tagging scheme is `(runId, iteration)`:

```text
(R-101, iteration=0, state=s0)
                  |
                  v
              update(s0,e0)
                  |
                  v
(R-101, iteration=1, state=s1)
                  |
                  v
              update(s1,e1)
                  |
                  v
(R-101, iteration=2, state=s2)
```

The key rule is that **round `k`'s output only becomes round `k+1`'s input through a deliberate tag transition**. If both `s0` and `s1` carry the same tag `R-101` and arrive at the same port, the runtime cannot tell which state belongs to which iteration.

```mermaid
flowchart LR
    SEED["Seed: state(0)"] --> UPDATE["Update state(k), event(k)"]
    EVENT["Event with same runId, iteration=k"] --> UPDATE
    UPDATE --> OUT["Round k output"]
    UPDATE --> NEXT["Advance tag: iteration=k+1"]
    NEXT -.->|"Delayed feedback"| UPDATE
```

This diagram depicts the **logical relationship across rounds**. A real runtime needs a state/delay node, initial tokens, and firing rules; merely drawing a back-edge does not guarantee a loop starts or converges.

### 4.3. Nested calls and recursion

If `R-101` invokes two subtasks `left` and `right`, each may emit multiple tokens. Using only `runId=R-101` cannot separate results of each subcall. A tag format like this can be used:

```text
R-101 / left  / iteration=0
R-101 / right / iteration=0
```

When aggregating two subtasks, there must be a **rule for folding back into the parent context**. This typically requires a collector node that understands child structure and completion signaling, rather than requiring `left` and `right` tags to be identical.

For recursive calls, tags may include the call path or instance ID so results from two branches at the same depth do not mix. A tag holding only **recursion depth** is usually insufficient, because two independent calls can exist at the same depth.

### 4.4. When to strip or merge tags?

Once a run finishes, the runtime must release waiting tokens and associated matching state. Dropping `iteration` or `elementIndex` is only safe at **well-defined aggregation boundaries**: e.g., when all items of a batch have arrived or a version-completion signal has been received. Stripping tags too early can mix results across different runs.

## 5. Distinguishing tag-based join, merge, and conditional branching

These operators mean different things even when diagrams look alike with multiple arrows entering one node:

| Operator | When can it emit a result? | Example |
| --- | --- | --- |
| **Two-port tag join** | When all required inputs carrying compatible tags arrive | Pair `Price(R-101)` with `Risk(R-101)` |
| **Merge/union** | When an item arrives from any source; need not wait for others | Combine error events from two services |
| **Conditional switch** | When a condition selects which branch gets the token | Valid orders continue; invalid orders go to error flow |
| **Conditional merge** | Receives result from **the chosen branch**; knows which branch will emit | Consolidate processing results by payment method |
| **Reduce/aggregate** | When enough items satisfy grouping/window/completion rules | Total revenue of a batch |

The easiest mistake to make is **a join waiting for all ports after a conditional branch**:

```mermaid
flowchart LR
    INPUT["Request"] --> CHOICE{"Valid?"}
    CHOICE -->|Yes| OK["Main processing"]
    CHOICE -->|No| ERR["Error handling"]
    OK --> MERGE["Merge chosen branch"]
    ERR --> MERGE
    MERGE --> SINK["Result"]
```

Each request executes **only one** branch. If a two-port join insists on both `OK(tag)` and `ERR(tag)`, it will wait forever for a token on the branch that **never ran**. Choose a semantically correct `merge` operator or send control metadata indicating which branch was skipped.

In streaming data, **business-key joins** can differ from execution-tag joins. For example, `Stock(orderId=R-101, version=3)` and `Risk(orderId=R-101, version=2)` share `orderId` yet differ in version; joining on `orderId` alone can produce inconsistent decisions. Conversely, an aggregation may **intentionally** combine data across multiple `runId`s by `customerId` and time window. Therefore, specify **compatibility rules** instead of treating every join as comparing a single ID field.

## 6. Java 17: implementing a tag-based join node

The following example implements a `MultiplyJoin` node with two ports, `LEFT` and `RIGHT`. Each token holds `Tag(runId, iteration)` and an integer. The node stores earlier arrivals; once both ports hold a token with the **same tag**, it computes the product and emits the result carrying that tag.

To keep the lesson focused, the example **assumes each port sends at most one token per pending tag** and uses `synchronized` to guard both maps against concurrent calls. It demonstrates the matching rule, without yet covering production deduplication, timeouts, or durable persistence.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public class TaggedJoinDemo {
    record Tag(String runId, int iteration) {}
    record Token(Tag tag, int value) {}

    static final class MultiplyJoin {
        private final Map<Tag, Integer> left = new HashMap<>();
        private final Map<Tag, Integer> right = new HashMap<>();

        public synchronized Optional<Token> onLeft(Token token) {
            if (left.containsKey(token.tag())) {
                throw new IllegalArgumentException("LEFT duplicate pending tag");
            }
            left.put(token.tag(), token.value());
            return emitIfReady(token.tag());
        }

        public synchronized Optional<Token> onRight(Token token) {
            if (right.containsKey(token.tag())) {
                throw new IllegalArgumentException("RIGHT duplicate pending tag");
            }
            right.put(token.tag(), token.value());
            return emitIfReady(token.tag());
        }

        private Optional<Token> emitIfReady(Tag tag) {
            if (!left.containsKey(tag) || !right.containsKey(tag)) {
                return Optional.empty();
            }
            int product = Math.multiplyExact(left.get(tag), right.get(tag));
            left.remove(tag);
            right.remove(tag);
            return Optional.of(new Token(tag, product));
        }
    }

    public static void main(String[] args) {
        MultiplyJoin join = new MultiplyJoin();
        Tag a = new Tag("R-101", 0);
        Tag b = new Tag("R-102", 0);

        System.out.println(join.onLeft(new Token(a, 5)));
        System.out.println(join.onRight(new Token(b, 12)));
        System.out.println(join.onRight(new Token(a, 6)));
        System.out.println(join.onLeft(new Token(b, 8)));
    }
}
```

Run with Java 17 or later:

```bash
javac TaggedJoinDemo.java
java TaggedJoinDemo
```

Illustrative output:

```text
Optional.empty
Optional.empty
Optional[Token[tag=Tag[runId=R-101, iteration=0], value=30]]
Optional[Token[tag=Tag[runId=R-102, iteration=0], value=96]]
```

Try replacing `new Tag("R-101", 0)` with `new Tag("R-101", 1)` on the `RIGHT` input: the round `0` result will **not emit yet**, because two tokens with different `iteration`s do not match. That is semantically sound: belonging to two different iterations means waiting for matching data rather than mis-pairing.

### 6.1. Why isn't this example production-ready?

`Map<Tag, Integer>` illustrates a **matching store**, yet has limitations:

1. **Duplicate tokens after emission:** once both values are removed from the maps, the same tag could be re-sent. The example does not remember completed tags, so duplicates could pair into a second output. Blocking this requires bounded completed/dedup state or sink-side idempotency.
2. **One side missing:** the lone token sits in the map forever. Deadlines, cancellation, completion signals, TTLs, or explicit cycle-closing rules are required.
3. **Multiple elements per tag and port:** a single-value map cannot represent multiple valid tokens for one tag. Add `elementIndex`, per-tag queues with explicit pairing rules, or windowing.
4. **Scale and memory:** the maps keep state on a single process's heap. Distributed execution requires partitioning, checkpoint/recovery, and proper tag routing.
5. **Computation errors:** overflow-checked multiplication via `multiplyExact` can throw an exception; error branches and cleanup decisions for pending tokens are needed.
6. **Side effects:** the demo only returns a value. Subsequent messaging or database writes require separate idempotency and delivery guarantees.

A complete runtime needs **policies for missing, duplicate, late, and version-changed tokens, as well as caps on open tags**. `synchronized` only protects memory within one JVM and cannot replace distributed consistency.

### 6.2. Combining with `CompletableFuture`

When handling a single request, `CompletableFuture` maintains the link between two branches directly via the future objects being combined:

```java
// Within one request, a and b are results of the same computation run.
CompletableFuture<Integer> a = CompletableFuture.supplyAsync(() -> 5);
CompletableFuture<Integer> b = CompletableFuture.supplyAsync(() -> 6);
CompletableFuture<Integer> result = a.thenCombine(b, Math::multiplyExact);
System.out.println(result.join()); // 30
```

We do not have to manually build tags for such a **single-run** DAG. Yet when multiple requests feed tokens into **the same stateful operator**, or when results travel through queues/brokers and return later, an equivalent context-identification mechanism via tags is needed. `CompletableFuture` does not by itself provide a matching store for discrete messages, nor backpressure for unbounded streams.

## 7. Tagged dataflow in pipelines and distributed systems

An order processing system receiving multiple events and running two branches can be illustrated as follows:

```mermaid
flowchart LR
    SOURCE["Order source"] --> ASSIGN["Attach tag (orderId, version)"]
    ASSIGN --> PRICE["Calculate price"]
    ASSIGN --> RISK["Score risk"]
    PRICE --> MATCH["Join by tag"]
    RISK --> MATCH
    MATCH --> SAVE["Persist decision with idempotency key"]
```

Flow:

1. The source assigns a well-defined tag to the event/task, e.g., `(O-101, version=7)`.
2. Each branch receives the same tag, performs its work, and emits `(tag, result)`.
3. Join matches results for the exact same order version. If one branch lags, it retains the other branch's result per buffer policy.
4. Once matched, join emits `(tag, Decision)` and frees waiting data.
5. The sink uses a stable operation key, e.g., `(orderId, version, decisionType)`, to handle retries per business rules.

**Tags solve computation-instance identification, not exactly-once delivery or idempotency.** An event can be redelivered with the same tag; if the sink reprocesses it unguarded, side effects can still duplicate.

### 7.1. Partitioning and scalability

A runtime can **partition by tag or a prefix of the tag** so tokens needing to join land on the same worker. For instance, `hash(runId)` routes both branches carrying `runId` to the same matching-state host, provided both apply identical partitioning rules and distinguish versions/iterations properly.

If `hash(tag)` is used yet branches mutate tags differently, the two halves may land on different workers. Choosing `hash(customerId)` instead of `orderId` concentrates one customer's orders onto one partition, risking hotspots. During partition rebalancing, pending join state must migrate or recover per engine mechanisms.

### 7.2. Tags and event time are distinct concepts

In streaming, `eventTime` records when an event occurred; **watermark** tracks event-time progress per system convention to decide when windows can close. A tag describes **the identity of a computation instance**. One token can carry both:

```text
tag = (orderId=O-101, version=7)
eventTime = 2026-12-01T10:00:02Z
value = RiskScore(0.12)
```

When joining by `orderId/version`, expiring incomplete pairs can rely on **processing-time timeouts** or **event-time windows** depending on the contract. Watermarks do not replace tags, and a tag does not by itself tell when late elements stop arriving. A runtime needs explicit rules for data arriving after a tag or window closes.

### 7.3. State, checkpoints, and replay

A matching store holds **pending state**. If a worker crashes after receiving `LEFT` but before `RIGHT`, recovery is only accurate if the runtime can rebuild `LEFT` from a checkpoint/replay or holds it in durable storage. During replay, both sides may receive duplicates. Explicit deduplication and delivery policies are therefore essential.

State lifecycles typically bind to `runId`, `iteration`, `window`, or `epoch`. Completed tags must not be retained indefinitely. Yet evicting them too soon can let a late token be mispaired as a brand-new run.

## 8. Buffering and backpressure

When tokens on one port arrive faster than matching tokens on the other, the matching store grows. Suppose one branch receives **800 tokens/second** while the counterpart branch only completes joins for **500 tags/second**. Under steady rates without drops or throttling, unmatched tags can grow by **300 tags/second** on average, or roughly **18,000 tags after 60 seconds**.

This is the count of **unmatched tags**, not a universal formula for every queue: in practice there may be multiple tokens per tag, late arrivals, or policy-driven drops.

Common design measures include:

- **Cap in-flight tags:** accept new work only when capacity permits, or put bounded queues ahead of the join.
- **Backpressure:** use downstream demand to curb upstream emission; in Reactive Streams, `Subscription.request(n)` regulates requested items, while a join operator must still bound retained pending state.
- **Timeouts/TTLs:** close incomplete tags after a defined deadline, log errors, or trigger compensation instead of holding forever.
- **Bounded concurrency:** cap pending API calls and timeouts; protect downstream services from fan-out surges.
- **Partitioning and load distribution:** ensure workers have concurrent capacity without creating single-key hotspots.
- **Monitor join lag:** track waiting-token age, open tag count, unmatched rates, timeouts, duplicates, and completion throughput.

An unavoidable trade-off: if sources keep emitting faster than join capacity over the long term, the system must **throttle ingestion, persist durably, shed load, or scale capacity**; merely enlarging in-memory buffers is not sustainable.

### 8.1. Risks of overly high tag cardinality

Many active tags mean many state entries. That is normal under thousands of concurrent requests, yet increases memory demand, TTL management, and checkpoint size. Never attach **per-request `runId` as a Prometheus metric label**: time-series cardinality will explode. Export aggregated metrics by operator/error type/partition, and keep specific IDs in logs or traces with bounded retention.

Tags should also avoid raw secrets or PII when unnecessary; stable, non-sensitive, well-scoped IDs are easier to manage.

## 9. Common design mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Pairing by arrival order between two sources | Mismatched pairs when one branch lags | Join by full tag or explicit correlation rule |
| Tag omits `iteration` | Mixes round `k` and `k+1` results | Identify iteration/epoch when needed |
| Using only `requestId` for multiple items | Tokens within the same request overwrite each other | Add `sequence`/`elementIndex`, or semantically ordered queues |
| One branch drops or alters tag wrongly | Join hangs forever | Propagate tags consistently, test each operator's contract |
| Join waits for both conditional branches | Never receives both tokens | Use conditional merge or explicit control signals |
| Unhandled missing tokens | Matching state grows without bound | Timeouts/TTLs, close signals, error paths |
| Retries emit duplicate tokens | Duplicate results or side effects | Deduplication, epoch/version, idempotent sinks |
| Partitioning solely by tag without checking skew | Hotspots, overloaded workers | Choose partition keys carefully, bound concurrency, balance load |
| Stripping tags before aggregation finishes | Data from distinct runs mixes together | Re-key or group only at boundaries with explicit contracts |

### Distinguishing four design questions

1. **Which node receives the token?** Answered by graph structure and input ports.
2. **Which computation instance does the token belong to?** Answered by the tag or correlation key.
3. **When is enough data ready to fire?** Answered by the semantics of `join`, `merge`, `window`, `reduce`, or `switch`.
4. **When can waiting data be released?** Answered by completion rules, timeouts, watermarks/checkpoints, and error policies.

Answering only question 2 while neglecting questions 3 and 4 still leaves tagged dataflow vulnerable to mis-pairing or memory leaks.

## 10. Practice exercises

### Exercise 1: pairing the right tokens

A `Join` node needs tokens from `LEFT` and `RIGHT` sharing tag `(runId, iteration)`:

| Arrival order | Port | Tag | Value |
| ---: | --- | --- | ---: |
| 1 | LEFT | `(A,0)` | 2 |
| 2 | LEFT | `(B,0)` | 3 |
| 3 | RIGHT | `(B,0)` | 10 |
| 4 | RIGHT | `(A,1)` | 20 |
| 5 | RIGHT | `(A,0)` | 5 |

Suppose join computes `LEFT + RIGHT`. Determine the emitted outputs in arrival order and which tokens remain waiting after the 5th event. If `LEFT(A,1)` arrives next, what will the new output be?

### Exercise 2: fixing a tag design

A system runs two requests `R-1`, `R-2`. Each request has three items `itemIndex=0,1,2`; each item goes through two branches and needs its results joined.

1. Is using only `runId` enough? Explain.
2. Propose a per-item tag.
3. If each request runs two reprocessing rounds over the same items, what must the tag add?

### Exercise 3: buffer sizing

A source emits 600 tokens/second on `LEFT`. `RIGHT` supplies matching data for only 420 tags/second. Assume each tag needs one pair, rates are steady, and no tokens are lost:

1. After 30 seconds, roughly how much does the unmatched tag count grow without throttling?
2. If memory must be bounded, list at least three mitigations.
3. When a tag times out having only `LEFT`, should it be silently deleted or trigger an error/compensation? What decides the choice?

### Exercise 4: spotting when two-port join is wrong

A filter node routes valid orders to `APPROVE` and invalid orders to `REJECT`. Why can a join requiring both `APPROVE(tag)` and `REJECT(tag)` not be used? Suggest a more semantically accurate operator.

### Reference answers

- **Exercise 1:** When token 3 arrives, emit `(B,0,13)`. Token 4 cannot pair yet because `LEFT(A,1)` is missing. When token 5 arrives, emit `(A,0,7)`. Remaining waiting token is `RIGHT(A,1)=20`; when `LEFT(A,1)` arrives, emit `(A,1, LEFT_VALUE + 20)` based on the new token's actual value.
- **Exercise 2:** `runId` is insufficient because three items of the same request can run interleaved. Use `(runId, itemIndex)`, e.g., `(R-1,2)`; when repeating rounds, extend to `(runId, itemIndex, iteration)` to separate iterations.
- **Exercise 3:** Grows by roughly `(600 - 420) × 30 = 5,400` tags. Mitigations include backpressure, bounding concurrent requests, timeouts/TTLs, scaling the slow branch, or durable backlog storage. Expiration handling depends on data-loss tolerances, business requirements, SLAs, and replay mechanisms; never default to silent deletion.
- **Exercise 4:** A single request traverses only one of the two branches, so a join requiring both outputs waits on a token that never arrives. Use a conditional merge/union or branch-indicating control signal.

## Summary

**Tagged-token dataflow** enables multiple computations to share a single graph while preserving relationships among intermediate results. Each token carries a **value and a context tag**; multi-input nodes use tags to pair related results accurately. With loops, nested invocations, or event streams, tags may need iteration, invocation, or sequence fields, along with rules for tag transitions and retiring waiting state. Correctness also depends on join/merge semantics, missing or duplicate data handling, scheduling, backpressure, and distributed recovery. These principles help implement asynchronous pipelines with `CompletableFuture`, Reactive Streams, or dataflow runtimes without conflating interleaved runs.

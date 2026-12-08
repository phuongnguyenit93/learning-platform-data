# Sampling, Rate Limiting, and Output Reduction When Observing Programs with Aspects (AOP)

## 1. Why Control Observation Data Volume?

An observational aspect can intercept many invocations and emit logs, traces, or metrics at selected join points. AOP's centralization benefits source code, yet it rapidly inflates emitted data volume if every call logs full details.

"Observe everything, emit everything" usually backfires. If a method is called 100,000 times per second and each call emits a 1 KiB log, a single application replica can produce roughly 100 MiB of logs per second, **not counting** metadata, serialization, network transport, and collectors. When monitoring adds pressure on CPU, memory, disk, or network, observation itself can slow down or destabilize the system.

Three mechanisms address distinct problems:

| Mechanism | Key Question | Decision Timing | Example |
| --- | --- | --- | --- |
| **Sampling** | Which events/traces are chosen for detailed observation? | By probability, stable key, condition, or operation outcome | Keep roughly 1% of successful traces |
| **Rate limiting** | How many events at most may be emitted in a time interval? | By budget/tokens and time | No more than 100 detailed logs/second for an error group |
| **Output reduction** | Once selected for emission, what does each record contain and how large is it? | When constructing/normalizing output data | Keep only error code, operation label, duration; collapse repeated stack traces |

**Sampling does not guarantee an absolute cap** because incoming load can spike suddenly. **Rate limiting does not guarantee a representative sample** because later events may be dropped systematically. **Truncation does not reduce event count** if a log line is still emitted per call. A well-designed observational Aspect typically combines all three while ensuring key measurements still reflect total traffic accurately.

This lesson focuses on **general AOP**, from basic mechanics to advanced design. The Java 17+ example uses a standard interface proxy as a concrete way to illustrate around advice; the principles do not depend on a specific AOP framework.

## 2. Identifying Exactly Where the Aspect Observes

Suppose there is a business operation `lookup(key)`. Around advice on the call can:

1. **Before execution:** capture start time via `System.nanoTime()`, retrieve trace/request context, and collect permitted business labels.
2. **Call the target method once:** preserve arguments, return type, and error behavior; avoid generating telemetry before knowing whether the operation actually ran.
3. **After returning or throwing:** update counts/latency; decide whether to emit detailed logs/traces based on sampling, quotas, and status.
4. **Finally:** clean up context, release telemetry resources, and leave the business outcome unchanged.

In a synchronous example, around advice wraps the entire work. However, if the method returns a `Future`, `CompletionStage`, or an event stream, when advice ends may only be **handle-return time**. To record true completion duration or async failures, attach callbacks or intercept the completion boundary; never assume `finally` around the call spans the task's full lifecycle.

A helpful orchestration flow:

~~~text
                  Invocation / completion
                            |
                   Record minimal counters
                            |
               Gather context and safe labels
                            |
               Sample according to policy / trace
                            |
                    Pass rate limiter?
                       /         \
                     Yes          No
                     |             |
              Bound fields       Record drop count
              and payload size   (metric/aggregate report)
                     |
               Emit to sink/queue
                     |
           Observe sink latency and errors
~~~

In practice, **head sampling** decisions can be computed at the start to avoid creating unnecessary spans/data loads. With **tail sampling**, you must observe or retain a bounded buffer until the outcome is known before deciding to emit. The diagram describes general decision order, not a requirement that every method pre-build full logs prior to filtering.

### 2.1. Distinguishing Telemetry Types That Cannot Be Equated

- **Aggregate metrics:** request counts, error counts, duration histograms, queue length; normally updated for **every event** using cardinality-controlled labels.
- **Detailed logs:** describe a specific occurrence; can be sampled, rate-limited, and trimmed, excluding mandatory retention/audit obligations.
- **Traces/spans:** record causality and timing across a trace; choosing whole traces or individual events must preserve context to avoid disconnected fragments.
- **Audit/security events:** may have completeness, ordering, or durability requirements different from diagnostic logs. Never subject mandatory events to regular sampling/drop policies without an explicit contract permitting it.

If 99% of request logs are dropped, `requests_total` must still increment for every request if the metric's purpose is counting real load. Counting only emitted records skews numbers so they no longer reflect total calls.

## 3. Sampling: Reducing Volume While Retaining Useful Signal

### 3.1. Head Sampling — Deciding Early

**Head sampling** decides whether to observe in detail at or near the start of an operation. Several options exist:

- **Bernoulli probability:** each request is selected independently with probability `p`, e.g., `p = 0.01` for roughly 1%. Actual record counts fluctuate over time; 1% does not mean exactly one record per 100 requests.
- **Every-Nth-request counter:** select one in every N calls. Easy to explain/test, yet sensitive to ordering and periodic traffic patterns, and usually unsuitable for guaranteeing statistically representative samples.
- **Hashing by trace ID or stable operation ID:** yields repeatable, consistent decisions for the same trace. Fits when multiple components must share the same decision; hash algorithm, rate, and inheritance rules must align.
- **Parent-based:** if a valid incoming trace context already carries a sampled decision, child spans inherit the policy by convention; explicitly design cases with no parent or an unsampled parent.

With stable hashing, one idea is:

~~~text
sample(traceId, p):
    if traceId is empty or untrusted: apply default policy
    h = stable_uniform_hash(traceId)
    return h < threshold(p)
~~~

This is **pseudocode**, not a Java API. The hash must distribute fairly uniformly over the valid ID space with consistent rules everywhere. Never hash sensitive data such as passwords or personal identifiers directly; logs should not retain raw IDs unnecessarily.

Sampling by `traceId` prevents spans within a single trace from deciding independently and fracturing traces. Even so, handle cases where one side changes probabilities, lacks context, or crosses components that do not support the policy.

### 3.2. Tail Sampling — Selecting by Outcome

**Tail sampling** decides after knowing the outcome: keep error traces, overly slow operations, or anomalous signals, while sparsely sampling short healthy traces. Its strength is capturing rare yet critical cases. In return, it must:

- Buffer or forward enough temporary data until the trace is known to have ended.
- Bound pending traces, buffer size, and retention time; long-lived or orphaned traces need expiration policies.
- Group spans sharing the same trace, sometimes routing them to the same decision point.
- Handle missing spans, late spans, worker crashes, memory pressure, and output quotas.

One caveat: claims of "keep all errors" hold only if the system has sufficient capacity from collection through sink, and errors are identified before events get dropped. When output quotas saturate, error-priority policies may need a separate fallback/priority channel, or else accept detail loss and report the drop rate clearly.

### 3.3. Adaptive Sampling and Bias

Probabilities can be tuned by load, operation group, or event type—for example, keeping higher rates for rare transactions and lower rates for health checks. Understand the consequences:

- Error-biased samples **do not represent the true error rate**. Never divide logged errors by total logged entries to infer an error rate.
- To estimate totals from independent Bernoulli samples with known probability `p`, weighting by `1/p` can be considered; apply this only when sampling assumptions hold, never extrapolating onto order-dependent rate-limited or conditional tail-sampled data.
- Adjusting rates across tenants or operations can starve low-volume groups if high-volume groups consume a shared budget.
- When continuously sampling a special subset of requests (e.g., all failing requests), attach metadata explaining why the sample was chosen so analysts do not mistake it for random traffic.

Rather than treating sampling as an "on/off" toggle, an Aspect should treat it as a **purposeful data-selection policy** whose probabilities/conditions are configured, monitored, and tested.

## 4. Rate Limiting: Setting an Emission Budget

Even after an event is selected, actual emission volume can still overwhelm capacity during traffic spikes. A **rate limiter** controls emission throughput.

### 4.1. Common Algorithms

| Mechanism | Principle | Caveats |
| --- | --- | --- |
| **Token bucket** | A bucket with capacity `B` refills tokens at rate `r`; each event consumes one or more tokens | Allows short bursts up to `B`, then caps at refill rate |
| **Leaky bucket / queue drain** | Enqueue into a bounded queue and drain at a steady rate | Smooths output yet adds latency; needs a full-queue strategy |
| **Fixed window counter** | Counts emissions within fixed time windows | Simple, yet can allow double bursts across window boundaries |
| **Sliding window** | Computes over a rolling interval using logs/small sub-buckets | Smoother, yet requires extra state and synchronization |
| **Concurrency cap** | Caps concurrent in-flight events/workers | Controls simultaneous work, **not** events-per-second rate |

With a token bucket, to achieve an **average rate** of `r` events/second and max burst `B`, set capacity `B` and refill tokens over time. When records vary widely in size, a **byte-based** or weighted-token limiter fits better than one token per event. Bandwidth cannot be inferred from log line counts alone.

### 4.2. Budget Scopes

A limiter can be applied per:

- **Method / join point:** stops a chatty operation from exhausting the entire quota.
- **Error category:** collapses repetitive errors while protecting other critical error groups.
- **Service / instance:** easy to implement, though the sum across many instances can exceed system-wide budgets.
- **Tenant:** prevents one tenant from monopolizing resources; note that large tenant counts inflate quota state.
- **System-wide:** requires distributed coordination or quota partitioning; must account for latency, network failures, clocks, and partitions.

If each of 10 instances has a quota of 100 events/second, the aggregate can reach around 1,000 events/second. That is a **per-instance limit**, not a global quota. Even within one instance, thread-local counters can inadvertently multiply quotas by thread count.

### 4.3. Block, Queue, or Drop?

On business paths, logging/telemetry usually needs to be **non-blocking** or block only within a tiny budget. When quota runs out:

- Drop detailed events and increment `telemetry_suppressed_total`.
- Summarize into reports like "suppressed N similar events in period".
- If information must be kept, use bounded queues with explicit backpressure or priority policies; never let queues grow unboundedly in memory.
- For events that must be durably stored, use a separate write path with durability/capacity contracts and handle failures per business requirements.

Never silently stall normal business calls for seconds just because a log sink is slow. Likewise, never silently turn "log write failed" into "business failed" when the contract forbids it.

### 4.4. Time and Concurrency

In-process interval limiters should use a **monotonic clock** such as `System.nanoTime()`; `System.currentTimeMillis()` is wall-clock time and can jump on clock adjustments. Across multiple threads, token consumption must be synchronized/atomic to avoid over-issuing. Distributed limiters require an appropriate time contract and global coordination; comparing `nanoTime()` across two machines directly is invalid.

When refilling tokens, handle integer overflow, long sleep/pause intervals, stalled clocks, and post-idle bursts. A "100 events/sec" quota must also specify allowed burst size and how record weights are calculated.

## 5. Output Reduction: Making Every Event More Meaningful

Even after sampling and rate limiting, a single record can be huge. **Output reduction** redesigns payloads to preserve diagnostic value in fewer bytes.

### 5.1. Record Only Necessary Fields

Instead of:

~~~text
DEBUG request=... fullHttpHeaders=... fullBody=... fullObjectGraph=... allStackFrames=...
~~~

A minimal structured event can look like:

~~~json
{"event":"lookup.completed","operation":"lookup","outcome":"error","error_type":"TimeoutException","latency_bucket":"100-500ms","trace_id":"<opaque-id>"}
~~~

This JSON example illustrates schema only; in a real system, `trace_id` must come from an approved context with dedicated protection policies. Fields like access tokens, session secrets, passwords, personal data, sensitive request bodies, and secret-bearing objects **must never enter logs** just to be truncated afterward. Apply **field allowlists and pre-emission redaction**, covering exception messages, argument `toString()`, and URLs/query strings.

Minimal information usually includes operation code, outcome, normalized error category, low-cardinality environment labels, and a valid correlation ID. Add extra fields only with a clear use case and appropriate access permissions.

### 5.2. Controlled Condensation

Several techniques:

- **Truncation:** cap code points/bytes for user strings; mind UTF-8 and surrogate pairs so Unicode characters are never broken. Include a `truncated=true` flag so data is not mistaken for the original.
- **Stack trace grouping:** group identical exception types and relevant frame clusters with occurrence counts, while keeping a path to capture full details when truly needed for investigation.
- **Aggregation:** count by operation, error code, and time window; emit one summary instead of thousands of identical messages.
- **Deduplication:** use normalized fingerprints, TTLs, and occurrence counts; avoid keying on full variable messages that explode into endless fake groups.
- **Cardinality reduction:** keep user IDs, full URL paths with dynamic IDs, and request IDs out of metric labels. Use route templates or finite error codes.
- **Batching / compact encoding / compression:** optimize collector/sink transport and storage where appropriate; monitor queues, latency, and data loss risks.
- **Lazy formatting:** build log strings or serialize objects only after sampling and quotas approve emission. Use a `Supplier<String>` or formatter callback to avoid expensive work for events that will be dropped.

Do not condense so aggressively that you lose essential distinctions between timeouts, validation errors, and system failures. Judge utility by real investigative questions, not merely percentage of bytes saved.

### 5.3. Be Careful with Program Outputs and Sinks

"Output reduction" in Aspect observation can apply to **logs, span attributes, event payloads, and metric labels**. It does not mean arbitrarily truncating **business return values** of methods. Around advice must respect the API contract: alter business results only if explicitly required by specification.

If telemetry enters a background queue, the Aspect must bound queue length and pending bytes. The system cannot treat data as "successfully exported" merely because it was enqueued; distinguish accepted, exported, retried, and dropped.

## 6. Combining Policies Inside One Aspect

A sound flow for a synchronous method:

1. Collect **minimal metadata**: operation, monotonic timestamp, valid trace context. Do not serialize all arguments.
2. Execute business logic with exact semantics, capturing outcome and error; increment core metrics for **every invocation**.
3. Determine whether the event is mandatory, high-priority, or eligible for sampling.
4. Make the sampling decision per context and policy. If not sampled, update only the appropriate "not sampled" counter.
5. Check the rate limiter at the right scope; if out of quota, record "suppressed by quota" without building the detailed payload.
6. For permitted events, select safe fields, normalize, redact, and truncate within byte limits; then dispatch to the sink in a controlled manner.
7. Report telemetry failures to an appropriate secondary channel without changing business success/failure unless contracted.

The ordering between **sampling and total counters** is critical: placing total counters inside the "sampled" branch causes metrics to report sampled counts rather than true totals. Placing serialization before sampling/quotas also wastes much of the CPU savings.

### 6.1. Counters to Keep Separate

Recommended counters with low-cardinality labels:

| Counter | When Incremented? | Purpose |
| --- | --- | --- |
| `invocations_total` | Every intercepted call | True execution volume |
| `invocation_failures_total` | Business logic throws error | Business error rate |
| `sample_candidates_total` | Selected by sampling policy | Understand sample selection |
| `telemetry_emitted_total` | Confirmed by sink per contract | Events actually emitted |
| `telemetry_throttled_total` | Sampled yet out of quota | Detail loss due to limiter |
| `telemetry_export_failures_total` | Export to sink fails | Evaluate observation pipeline reliability |

In a demo printing directly to `System.out`, "called println successfully" can serve illustratively as emitted count. In asynchronous systems, "accepted into queue" is not "exported"; the telemetry adapter must give exact semantics to each counter.

## 7. Java 17+ Example: Around Advice Combining All Three Mechanisms

The complete program below uses a **JDK dynamic proxy** to intercept interface calls. The Aspect:

- Increments total calls and total errors for **every** invocation, even when no log is printed.
- Deterministically samples **one in every two calls** so sample output is easy to verify. This sequential policy is for demo purposes; real systems should consider probabilities or stable hashing by trace ID.
- Uses a synchronized token bucket with capacity 1 event, refilling 1 token every 1,000 ticks of a **simulated clock**. Because the demo controls the clock, stdout is completely deterministic.
- Prints only the sanitized request ID and ok/error outcome; **never prints `secretPayload`** and skips formatting unselected fields.
- Distinguishes "not sampled" from "sampled but throttled by quota".

Create the file `ObservationAspectDemo.java`:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

public class ObservationAspectDemo {
    interface Service {
        String execute(String requestId, String secretPayload);
    }

    static final class ServiceImpl implements Service {
        @Override
        public String execute(String requestId, String secretPayload) {
            if ("r07".equals(requestId)) {
                throw new IllegalArgumentException("invalid request");
            }
            return "OK";
        }
    }

    static final class TokenBucket {
        private final LongSupplier nowNanos;
        private final long intervalNanos;
        private final int capacity;
        private long lastRefill;
        private int tokens;

        TokenBucket(int capacity, long intervalNanos, LongSupplier nowNanos) {
            if (capacity <= 0 || intervalNanos <= 0) {
                throw new IllegalArgumentException("invalid budget");
            }
            this.capacity = capacity;
            this.tokens = capacity;
            this.intervalNanos = intervalNanos;
            this.nowNanos = nowNanos;
            this.lastRefill = nowNanos.getAsLong();
        }

        synchronized boolean tryAcquire() {
            long now = nowNanos.getAsLong();
            long elapsed = now - lastRefill;
            if (elapsed < 0) {
                throw new IllegalStateException("clock moved backwards");
            }

            long refill = elapsed / intervalNanos;
            if (refill > 0) {
                tokens = (int) Math.min((long) capacity, tokens + refill);
                lastRefill += refill * intervalNanos;
            }

            if (tokens == 0) {
                return false;
            }
            tokens--;
            return true;
        }
    }

    static final class ObservationAspect implements InvocationHandler {
        private final Service target;
        private final TokenBucket limiter;
        private long calls;
        private long errors;
        private long candidates;
        private long emitted;
        private long throttled;

        ObservationAspect(Service target, TokenBucket limiter) {
            this.target = target;
            this.limiter = limiter;
        }

        @Override
        public synchronized Object invoke(
                Object proxy, Method method, Object[] args) throws Throwable {
            long ordinal = ++calls;
            boolean success = false;
            try {
                Object result = method.invoke(target, args);
                success = true;
                return result;
            } catch (InvocationTargetException e) {
                throw e.getCause();
            } finally {
                if (!success) {
                    errors++;
                }

                // Illustrative sampling: pick every second invocation.
                if (ordinal % 2 == 0) {
                    candidates++;
                    if (limiter.tryAcquire()) {
                        String id = safeId(String.valueOf(args[0]));
                        System.out.println("observe id=" + id
                                + " outcome=" + (success ? "ok" : "error"));
                        emitted++;
                    } else {
                        throttled++;
                    }
                }
            }
        }

        private static String safeId(String value) {
            String normalized = value.replaceAll("[^A-Za-z0-9_-]", "_");
            return normalized.length() <= 8
                    ? normalized : normalized.substring(0, 8);
        }

        synchronized String summary() {
            return "total=" + calls + " errors=" + errors
                    + " sampled=" + candidates + " emitted=" + emitted
                    + " throttled=" + throttled;
        }
    }

    public static void main(String[] args) {
        AtomicLong demoClock = new AtomicLong(0);
        TokenBucket bucket = new TokenBucket(1, 1_000, demoClock::get);
        ObservationAspect aspect =
                new ObservationAspect(new ServiceImpl(), bucket);

        Service service = (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                aspect);

        for (int i = 1; i <= 8; i++) {
            if (i == 5) {
                demoClock.set(1_000); // Refill before the fifth invocation.
            }
            String id = String.format("r%02d", i);
            try {
                service.execute(id, "PRIVATE-SECRET");
            } catch (IllegalArgumentException expected) {
                // One intentional business error on invocation r07.
            }
        }
        System.out.println(aspect.summary());
    }
}
~~~

Compile and run:

~~~bash
javac ObservationAspectDemo.java
java ObservationAspectDemo
~~~

**Exact stdout:**

~~~text
observe id=r02 outcome=ok
observe id=r06 outcome=ok
total=8 errors=1 sampled=4 emitted=2 throttled=2
~~~

Step-by-step execution explanation:

| Call | Sampled (every 2nd) | Token Available? | Outcome |
| --- | --- | --- | --- |
| r01 | No | Not checked | No log |
| r02 | Yes | Yes (initial token) | Emits log r02 |
| r03 | No | Not checked | No log |
| r04 | Yes | No | Increments throttled |
| r05 | No | Not checked; clock advances to 1,000 | No log |
| r06 | Yes | Yes (new token) | Emits log r06 |
| r07 | No | Not checked | Business error; still increments errors |
| r08 | Yes | No | Increments throttled |

The simulated clock uses nanosecond units **to test the algorithm**, not to represent real traffic load. In production, pass `System::nanoTime` and handle arithmetic/long durations, latency, and bursts appropriately. In the example, `synchronized` simplifies concurrency for readability; a production Aspect must scope locking carefully and avoid holding the advice monitor across the entire business invocation as in the demo. Sequence generation, counters, and limiter updates can be separated into `AtomicLong`/`LongAdder` plus a thread-safe bucket, locking only limiter state if needed.

Notice that **r07 failed yet was not logged in detail because it was not sampled; `errors=1` is still accurate**. This illustrates the difference between aggregate counts and log counts. If errors must always be logged in detail, design an error-priority policy with dedicated quota/fallback channels rather than simply raising the general sampling rate.

The example also demonstrates **output reduction via allowlist**: `secretPayload` is never logged; the request ID is normalized and capped at eight characters. In a real system, request IDs might still be sensitive under data policies; use an authorized correlation identifier rather than logging arbitrary client-supplied strings.

## 8. Advice Ordering and Duplicate Observation Risk

A system may employ multiple Aspects: a timing Aspect, a tracing Aspect, and an error-logging Aspect. Advice ordering affects counts:

~~~text
Overall observation Aspect
  -> Retry Aspect
      -> Business logic (may run 3 times)
~~~

If the overall Aspect sits outside retries, it records **one logical operation**; an Aspect inside retries may record **three attempts**. Neither counting style is inherently wrong: distinguish metric names clearly as `operations_total` and `attempts_total`. Avoid letting an outer Aspect's sampling accidentally suppress metrics inside an inner Aspect when per-attempt statistics are required.

Similarly, a call crossing two interception boundaries can produce two spans/logs for the same event. Use operation IDs, context flags, or consistent interception point design to avoid double counting. With proxies, interface method interception depends on calls traversing the proxy; direct internal calls are not necessarily intercepted. Other weaving mechanisms have different join-point sets; verify where advice actually runs.

Head sampling should normally be decided at the **trace/operation** level and propagated across branches. If every Aspect at every layer flips a coin independently, a trace can lose critical spans while still emitting surprisingly many events.

## 9. Asynchronous Observation, Context, and Callbacks

When a method returns `CompletionStage<T>`, around advice sees **the returned stage**, not automatically actual completion. To observe terminal outcomes, register a callback:

~~~java
// Illustrative snippet in advice; stage has type CompletionStage<T>.
CompletionStage<T> observed = stage.whenComplete((value, error) -> {
    // Increment total counters for the terminal outcome.
    // Then apply sampling, limiter, and emit safe metadata.
});
return observed;
~~~

This is an **illustrative snippet**, not a standalone program. Note:

- `whenComplete` may execute on the thread completing the stage, with no default guarantee of running on the calling thread. If the callback performs slow serialization/I/O or uses a blocking limiter, it can stall the entire pipeline.
- Callbacks do not necessarily retain `ThreadLocal` from call time. Propagate context/sampling decisions explicitly via the stage or a well-designed context propagation mechanism.
- If `whenComplete` throws an exception, it can affect the returned stage. Catch non-critical telemetry errors and preserve the result contract, or use an independent observer channel by design.
- A stage may time out or be cancelled at the handle level while the worker continues running; distinguish **logical completion** from **physical completion** before computing real task latency or releasing resources.
- If adding callbacks solely for logging, avoid capturing large payloads in closures or extending the lifetime of sensitive data.
- On streaming paths, item counts and request counts are different units of observation; sampling per subscription/request or per item requires an explicit contract. Never emit one log per item by default under very high throughput.

A safe design typically increments total counters early or at the appropriate completion milestone, while log selection, formatting, and publishing go through an adapter/queue with independent resources and quotas. Ensure async completion handlers do not emit terminal events twice when both a success callback and a timeout callback exist.

## 10. Security, Reliability, and Business Impact

### 10.1. Never Leak Data Through Telemetry

Observational aspects can access more arguments than manual business logging, making accidental exposure easy. Never use `Arrays.toString(args)`, full-field reflection, or default object-graph serialization. Follow the order: **field allowlist -> normalization/redaction -> size bounding -> emission**. For exceptions, emit only appropriate error types or error codes; messages may contain secrets, SQL, URLs, or request contents.

A hash of personal information is not automatically anonymous if the value domain is small or guessable. Prefer properly issued random correlation IDs, and enforce log retention and access controls.

### 10.2. Never Let Telemetry Become a Bottleneck

On hot paths, capturing stack traces, formatting strings, repeated clock reads, synchronous file writes, or network calls can cost more than the business logic itself. When a sink fails, a standard observational Aspect should prioritize preserving business semantics, reporting errors via metrics, circuit breakers, or bounded queues.

Never wrap business logic in an arbitrary `catch (Throwable)` that discards errors, and never swallow a task's `InterruptedException`. If catching errors inside self-managed telemetry code, keep `try`/`catch` tightly scoped around the emitter and specify which errors may be suppressed.

### 10.3. Emergencies and Data Prioritization

Under overload, prioritize: rare system errors, data-loss alerts, mandatory security events, and routine logs have different value. Reserve dedicated quotas for high-priority groups, keep core counters intact, and shed debug logs under load. However, if a policy requires **retaining every audit event**, never use sampling/dropping; provision durable write paths and handle congestion per contract.

If reporting "dropped 12,000 records", specify **due to sampling**, **due to quota exhaustion**, **due to full queue**, or **due to sink export failure**. Each cause has a different remediation and must not be lumped into an unexplained single number.

## 11. Designing a Practical Policy

An Aspect policy document should specify at least:

| Component | Decisions Needed | Illustrative Example |
| --- | --- | --- |
| Join point | Logical call or per attempt? Sync or async? | Wrap query API, measure terminal completion |
| Core data | Which counters/histograms are unsampled? | `requests_total`, `failures_total`, latency histogram |
| Sampling | Head/tail, probability, trace key, outcome overrides | 1% normal traces; prioritize errors |
| Rate limiter | Scope, rate, burst, record weights | 100 events/s, burst 200 per instance |
| Reduction | Allowlist, schema, byte cap, redaction, fingerprints | <=2 KiB/event, drop body, group repeated stacks |
| Overflow | Drop, summarize, bounded queue, or priority lane? | Count suppressed, summarize per window |
| Reliability | What happens to business logic if emitter fails? | Record export failure; leave outcome unchanged |
| Governance | Access permissions, retention, deletion, leak checks | Retention and access rules by data class |

These numbers **are illustrative only**, requiring tuning for the specific system's load, diagnostic needs, sink limits, and timing characteristics.

### 11.1. Rough Output Budget Calculation

Suppose one instance receives 50,000 requests/second, with an average detailed log of 1 KiB:

- Logging every request: about 50,000 KiB/second, excluding overhead.
- 1% head sampling: **expected** roughly 500 logs/second, or 500 KiB/second, though actual counts fluctuate.
- If a limiter further caps long-term average at 100 logs/second (after bursts), long-term output is about 100 KiB/second assuming 1 KiB per log.
- Reducing average payload to 300 bytes yields about 30,000 bytes/second long-term, excluding overhead, bursts, and queued backlogs.

This estimates **detailed log volume**, not total telemetry cost: counters, trace contexts, buffers, network, serialization CPU, and metadata still consume resources. Nor can these numbers alone prove diagnostic adequacy: verify error-investigation capability after data reduction.

### 11.2. Choosing the Right Priority Order

Split data into a **full quantitative tier** (low-cardinality counters and histograms) and a **selective detailed diagnostic tier** (logs/traces). Rare errors or mandatory alerts can route through a separate channel with an independent quota. A single global sampler plus a single global limiter easily allows one high-volume group to starve smaller yet critical groups.

When changing policies at runtime, monitor effectiveness and actual rates. Lowering `p` from 1% to 0.1% cuts log volume, yet also cuts the likelihood of seeing rare errors roughly tenfold if errors are sampled independently—so evaluate against real traffic.

## 12. Testing and Verifying Observational Aspects

Tests should focus on **provable behavior**, not merely seeing a few log lines appear:

1. **Business correctness:** when sampling rejects or the limiter runs out of quota, the original return value/exception must remain intact; the target method runs exactly once.
2. **Total counters:** invoke N times with M errors; `invocations_total = N` and `failures_total = M` even if every log is dropped.
3. **Deterministic sampling:** with a fake sampler, verify which invocations are selected; with trace-ID hashing, the same ID must produce consistent decisions.
4. **Quota:** use a fake clock to test token exhaustion, refills, bursts, window edges, clock anomalies, and heavy-weight events.
5. **Concurrency:** concurrent threads acquiring tokens never exceed quota; counters are thread-safe; no deadlocks between advice and emitter/queue.
6. **Reduction & privacy:** secrets never appear in output even on errors, objects with dangerous `toString()`, long Unicode strings, newline injection, or sensitive exception messages.
7. **Async:** separate handle return from terminal completion; measure exactly once across success/error/cancel/timeout; telemetry callbacks never break business futures.
8. **Overload & failure:** full queue, slow exporter, collector rejection, shutdown; verify suppressed/export-failure counts and memory bounds.
9. **Diagnostic quality:** for rare failure cases, verify policy still leaves enough evidence for investigation and metrics are not biased by sampling.
10. **Interception scope:** nested calls, retries, and self-calls do not create unintended duplicate or missing telemetry.

A good test uses a fake clock, a fake sink, a controllable sampler, and independent counters. Avoid relying solely on `Thread.sleep` and asserting log line order, as results fluctuate with thread scheduling.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Printing all arguments and return values via reflection | Data leaks, huge log lines | Use allowlists and safe schemas; lazy serialization |
| Incrementing `requests_total` only after sampling | Total metrics undercounted | Separate total counters from detailed logging branch |
| Letting each span decide sampling independently | Broken traces, hard to stitch | Propagate and inherit sampling context at trace level |
| Using fixed window and assuming bursts never occur | Double bursts across boundaries | Choose token bucket/sliding window, declare burst limits |
| Sharing one limiter across all event types | Routine events crowd out rare errors | Partition quotas by priority/bounded group |
| Synchronous logging inside advice's monitor | Higher tail latency, thread contention | Minimal locking, bounded queues, independent emitter |
| Treating enqueue as exported | Misstates reliability | Distinguish accepted, exported, and dropped |
| Slicing strings at arbitrary byte offsets | Broken UTF-8, lost semantics | Cut on character boundaries; attach `truncated` flag |
| Dropping telemetry errors without counting them | Blindness right during overload | Fallback counter/signal, monitor loss |
| Treating "1% sampling" as a hard rate cap | Logs still explode during traffic spikes | Combine with rate/byte limiters |
| Arbitrarily truncating business return values | Alters API contract | Reduce **telemetry output**, preserve business results |
| Counting retries as new requests without distinction | Misleading error/success rates | Separate operations and attempts with distinct metric names |

The three mechanisms complement one another: **sampling decides which events to keep**, **rate limiting controls emission speed or budget**, and **output reduction minimizes per-event cost**. When implemented in an Aspect, the best design simultaneously preserves business semantics, prevents silent loss of critical data, and reduces observation overhead to verifiable levels.
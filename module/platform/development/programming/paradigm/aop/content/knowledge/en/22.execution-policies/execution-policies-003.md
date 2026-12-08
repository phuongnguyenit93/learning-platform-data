# Retries and Idempotency Requirements for Operations in Aspects (AOP)

## 1. Objectives and the core problem

**Retry** is an execution policy that re-invokes an operation when an error assessed as transient occurs. With **Aspect-Oriented Programming (AOP)**, the policy can be placed in an `around advice` so multiple methods share rules for error classification, attempt counts, wait intervals, and time budgets.

However, automatically re-running a call carries serious risk: the previous attempt **may already have completed the business effect**, even though the caller received a timeout, lost response, or exception. If the next call creates another transaction, sends another email, or debits funds again, the retry mechanism has altered business semantics.

This lesson helps you:

- Distinguish **retry**, **idempotency**, **duplicate suppression**, and guarantees of **at-most-once / at-least-once / effectively-once**.
- Determine which errors may be retried, which must stop, and bound retries with `maxAttempts`, backoff, jitter, and deadlines.
- Design advice wrapping `proceed()` without losing the error cause, re-calling unsafe tasks, or multiplying retries across layers.
- Design **idempotency keys** and state storage to withstand duplicate calls, concurrent requests, crashes, and ambiguous outcomes.
- Understand how retry relates to transactions, external APIs, message handlers, asynchronous flows, and observability.
- Write and test an AOP interceptor in Java 17.

The scope is **general AOP**: join points, pointcuts, around advice, weaving or proxy interception, independent of a specific AOP library. API details for implementing advice may vary, but principles around side effects and responsibility boundaries remain constant.

## 2. Three concepts that must be separated

### 2.1. Retry does not mean the operation is safe

Retry only controls **calling again**:

```text
caller -> advice -> operation
                  <- transient error
                  -> operation (again)
                  <- success / error
```

For read-only or pure computations, retrying is usually easier to reason about. For a write operation, whether a subsequent attempt is safe depends on the **business contract and state design**, and must not be inferred solely from an exception type.

### 2.2. Idempotency is a property of effect outcomes

An operation `f` is **idempotent** when applying it repeatedly produces the same observable effect on the target state as applying it once, given the same data/contract:

```text
f(f(state, command), command) = f(state, command)
```

This is a conceptual model; concrete comparison must define what counts as the **business effect**. Examples:

| Operation | Safe to call again? | Explanation |
|---|---|---|
| Set account status to `ACTIVE` | Usually yes, if contract and conditions are stable | Setting the same value multiple times may not change final state |
| Increment balance by 100 | Not by default | Two increments produce a different result than one |
| Create order with a new ID each time | No | Can create two orders |
| Create order with unique business key, returning prior result on duplicate request | Potentially yes | Requires concurrency control, payload verification, transaction, and key store |
| Read record | Usually safe regarding side effects | Yet results may differ between reads due to concurrent updates |
| Send email | Not by default | Retrying after timeout may send two emails |

**Idempotent does not mean returning identical bytes on every call.** For instance, setting the same status might return different timestamps. If an API promises to replay the **exact same result** for an old key, you must explicitly specify how results are stored and returned.

Also, an operation leaving the same final database state might still emit two events, two emails, or two processing fees. When saying “safe to repeat”, account for **side effects outside the database** as well.

### 2.3. Delivery semantics and “exactly once”

- **At-most-once:** a request is never executed more than once but may be lost, with no retry; does not guarantee success.
- **At-least-once:** may be repeated to increase the chance of completion; the handler must be ready to receive duplicates.
- **Effectively-once:** multiple deliveries may occur, but idempotency/deduplication ensures *protected business effects* behave as if executed once, within stated assumptions.
- **Exactly-once:** a strong commitment depending on system, protocol, effect definition, and failure domain; a simple retry advice **cannot** guarantee this across arbitrary databases and external services.

Do not infer: “retrying with the same arguments” ⇒ “processed only once”; “received HTTP success” ⇒ “never duplicated”; “has a unique key” ⇒ “every external side effect happens exactly once”.

## 3. Which errors are worth retrying?

When a call fails, advice must **classify the cause** and completion state. Categories:

| Error category | Examples | Default decision |
|---|---|---|
| Likely transient | Connection reset, service overloaded, retryable lock contention | May retry **if** operation contract is safe and budget remains |
| Retry requested after specific interval | Rate-limit response with valid `Retry-After` | Consider waiting as requested, within remaining deadline |
| Permanent | Invalid input, missing permissions, disallowed business state | Do not retry |
| Programming error | `NullPointerException`, invariant bug, wrong data type | Do not retry by default; fix root cause |
| Unknown commit state | Timeout after sending write, lost response after commit | **Retry only with an idempotency protocol** or reliable state-query step |
| Cancellation/interruption | Caller cancel, deadline expired, thread interrupted | Stop per contract, preserve cancel signal |
| Prolonged resource exhaustion | Widespread system overload | Consider backpressure/circuit-breaker; unbounded retry worsens the situation |

Do not catch every `Exception` or `Throwable` and retry unconditionally. Serious `Error`s like JVM resource errors should not be masked by a loop. Likewise, do not retry based solely on `getMessage()` wording; use error types, normalized statuses, or tested predicates.

**A timeout error is ambiguous:** the client stopping its wait does not prove the server did not finish processing. This is precisely why writes with side effects need an idempotency key or identifiable status-query mechanism.

## 4. Four bounds of a retry policy

### 4.1. Maximum attempts

`maxAttempts = 3` usually means **1 initial attempt + at most 2 retries**, not 3 retries after the first attempt. Name configuration properties clearly and test off-by-one cases. Per-error-type retry caps can also be added.

### 4.2. Capped exponential backoff

A simple wait schedule:

```text
delay(attempt) = min(maxDelay, initialDelay * 2^(attempt - 1))
```

With `initialDelay = 100 ms` and `maxDelay = 2 s`, the waits after failures 1, 2, and 3 are 100 ms, 200 ms, and 400 ms (before hitting the cap). Implementations must guard against overflow when multiplying/exponentiating and against negative configuration values.

### 4.3. Jitter to prevent synchronized retries

If thousands of clients fail together and wait exactly 100 ms, they can retry simultaneously, causing a **thundering herd**. Jitter spreads retry times:

```text
cappedDelay = min(maxDelay, initialDelay * 2^retryIndex)
sleepTime  = random(0, cappedDelay)  // full jitter
```

Some systems use equal jitter or decorrelated jitter. Pick a formula suited to the workload and observe its effect; do not mistake random values for a guarantee that retries always occur at fixed intervals.

### 4.4. Deadlines and retry budgets

In addition to attempt counts, enforce an **end-to-end** deadline. Before each attempt and before sleeping, check remaining time. Account for each attempt's duration, DNS, network, processing, and backoff. Checking the deadline only before the first attempt without cancelling in-flight requests can let total time exceed the limit dramatically.

For clocks inside the JVM, use `System.nanoTime()` for elapsed duration (never wall-clock time to measure duration). Per-attempt client I/O timeouts or separate cancellation are still needed so a single attempt does not block too long.

**System-wide budget:** limit the fraction of traffic devoted to retries, concurrent retries, and queue sizes to avoid amplifying a systemic outage.

## 5. How does advice implement retry?

An `around advice` ideally wraps a **repeatable execution unit**, meaning it can call `proceed()` again if the interception mechanism allows. Each re-call is an attempt, while the outer business call remains **one logical operation**.

```text
Client
   |
   v
[Retry around advice]
   |-- attempt 1 -> proceed() -> temporary failure
   |-- backoff / budget check
   |-- attempt 2 -> proceed() -> success
   v
Result to client
```

Tool-independent pseudocode:

```text
around(call):
    policy = lookupPolicy(call.method)
    verifyOperationIsEligibleForRetry(call, policy)
    deadline = start + policy.totalTimeout

    for attempt = 1 .. maxAttempts:
        ensureNotCancelledOrInterrupted()
        ensureWithinDeadline()
        try:
            return proceed()                    // invoke target task
        catch error:
            if !isRetryable(error) or attempt == maxAttempts:
                throw error
            wait = calculateBackoffWithJitter(attempt)
            if wait cannot fit in remaining deadline:
                throw error or policy timeout
            waitCancellable(wait)

    unreachable
```

This is **pseudocode**, not compilable Java. Points that must be specified:

- Can `proceed()` be invoked multiple times in the AOP tool being used? Some interceptor APIs do not allow arbitrary replay, or allow invoking only once.
- **Are the arguments reusable?** An already-read `InputStream`, single-use iterator, one-shot publisher, or non-replayable request body will make later attempts differ from the first.
- **Logical identity** and the idempotency key must stay identical across attempts; never generate a new key on each attempt.
- If `proceed()` can mutate args, decide whether to make safe copies and preserve identity/correlation.
- Catching errors for retry must not swallow the original exception, turn a business failure into false success, or unintentionally invoke error handlers multiple times.
- Never sleep on an event-loop thread; choose an async scheduler with appropriate continuations.

For logging/tracing, clearly distinguish **logical operation** and **attempt**. For example, one logical span containing events `attempt=1,2`; if the system uses child spans per attempt, keep their relationship consistent. Do not count two attempts as two completed user transactions.

## 6. When is an idempotency key required?

An **idempotency key** is the stable identity of a logical business request, used to recognize re-submissions. The key is usually generated by the client before the first send and reused *identically* across all attempts/retries of that same request.

A strict contract must answer:

1. **Key scope:** is the key unique per tenant, user, operation, namespace, and time window? Identical keys from two different tenants must never collide.
2. **Payload binding:** same key with different parameters is a conflict error and must never return another request's result. Store a safe fingerprint/canonical representation per defined schema.
3. **Retention time:** how long is the key stored? TTL must cover retry windows, delayed queues, and processing time; if it expires too early, late retries can cause new side effects.
4. **State:** in progress, succeeded, definitively failed, or unknown commit. Each state has a different replay policy.
5. **Returned result:** return the same response, redirect to existing state, or signal `IN_PROGRESS`? This belongs to the API contract and cannot be guessed generically.
6. **Concurrency:** two simultaneous requests with the same key must be locked or arbitrated **atomically** so both do not execute the effect.

Illustrative state table:

| Stored state for key | Duplicate request with matching fingerprint | Meaning |
|---|---|---|
| `ABSENT` | Can acquire processing right | Request not seen yet or record expired |
| `IN_PROGRESS` | Return in-progress or wait bounded by deadline | Prevent two workers from creating side effects simultaneously |
| `SUCCEEDED` | Replay stored result/identifier | Do not re-run the effect-creating part |
| `FAILED_FINAL` | Replay final error per contract | Do not re-execute permanent failure |
| `UNKNOWN` | Reconcile before deciding | Unknown whether external side effect committed |

If storing fingerprints, avoid putting sensitive payloads into key stores or logs. Whether hashing protects privacy depends on the data domain and usage; choose algorithms and storage appropriate to the data type. Keys also need length limits, syntax validation, and exclusion of raw secrets from metric labels.

## 7. Persisting idempotency state and handling concurrency

An in-memory `ConcurrentHashMap` can illustrate duplicate suppression within **one running process**, but loses state on restart and does not coordinate across multiple instances. To protect high-value operations, the key store needs durability and appropriate atomic constraints: database unique constraints, transactional state records, or a dedicated service providing equivalent guarantees.

A common pattern when **side effects live in the same database**:

```text
BEGIN TRANSACTION
  INSERT (tenant, operation, idempotency_key, payload_fingerprint, status)
  with UNIQUE(tenant, operation, idempotency_key)

  if key already exists:
      verify fingerprint
      fetch status / result
      do not execute additional side effects

  if key acquired:
      write business effect
      save result / completion status
COMMIT
```

This is a conceptual architecture; transactions and unique constraints must be designed for the DB's actual isolation level. When storing the key and effect **in the same transaction**, commit of both parts can be tied together. If using two separate stores or calling an external system outside the transaction, this pattern does not automatically create cross-boundary atomicity.

To resolve two simultaneous requests with the same key, a common pattern is **insert with unique constraint**, handling conflicts by reading status and checking the fingerprint; or acquiring a row lock/lease with a fencing token for long-running work. Be careful with `IN_PROGRESS` states left behind after a crash: you need a recovery procedure, not simply deleting and re-running if it might already have committed.

**Do not treat a cache as the sole source of truth** when cache loss could cause duplicate transactions. If business requirements only tolerate “best effort”, documentation must state this limitation explicitly.

### 7.1. Commit happened, but response was lost

```text
Caller                   Service                   Database
  | ---- request(key=K) ---> |                         |
  |                          | ---- COMMIT order ----> |
  |          X response lost |                         |
  | -- retry (key=K) ------> |                         |
  | <-- replay receipt ----- | (no second order created)|
```

This is the classic scenario where retry “succeeds” with idempotency but causes duplicates without it. If the client generates a **new** key per attempt, the server cannot tell that both requests correspond to the same logical operation.

### 7.2. Effects outside the database

A DB transaction cannot roll back an email already sent or a payment command already accepted by a provider. Combine one or more techniques depending on the system:

- **Idempotency at destination:** pass the same key to the external service if it supports it with a well-defined contract.
- **Transactional outbox:** write the outbound task record in the same business transaction; the dispatcher may resend, while the consumer/destination must deduplicate.
- **Consumer inbox/deduplication:** record processed message IDs and effects with proper transaction boundaries.
- **State reconciliation:** after a timeout post-send, query by unique reference before deciding to resend.
- **Compensation:** if single-execution cannot be guaranteed, design controlled compensating actions; compensation is not equivalent to atomic rollback.

These techniques typically provide “single-effect” guarantees **within a defined scope**, not absolute exactly-once across every system.

## 8. Java 17 example: AOP retry and idempotency key

The following program uses a **JDK dynamic proxy** to build an around interceptor for calls through an interface. The `@Retryable` annotation configures total attempts; the interceptor only retries `TemporaryFailure`. A `Store` simulates recording results by idempotency key, deliberately throwing an error **after recording** on the first call to simulate a lost acknowledgment.

To make output deterministic and verifiable, a `Sleeper` is injected and `main` only **prints backoff durations** instead of actually sleeping. That is a demo choice, not how production manages wait times.

Save the complete program in **RetryAspectDemo.java**:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class RetryAspectDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @interface Retryable {
        int maxAttempts() default 3;
    }

    static final class TemporaryFailure extends RuntimeException {
        TemporaryFailure(String message) { super(message); }
    }

    @FunctionalInterface
    interface Sleeper {
        void pause(long millis) throws InterruptedException;
    }

    interface Command {
        @Retryable(maxAttempts = 3)
        String execute(String idempotencyKey);
    }

    static final class Store implements Command {
        final ConcurrentHashMap<String, String> receipts = new ConcurrentHashMap<>();
        final AtomicInteger invocations = new AtomicInteger();
        final AtomicInteger effects = new AtomicInteger();

        public String execute(String idempotencyKey) {
            int number = invocations.incrementAndGet();
            String receipt = receipts.computeIfAbsent(idempotencyKey,
                    key -> "receipt-" + effects.incrementAndGet());
            if (number == 1) {
                throw new TemporaryFailure("acknowledgment lost");
            }
            return receipt;
        }
    }

    static Object invoke(Method method, Object target, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static <T> T withRetry(Class<T> api, T target, Sleeper sleeper) {
        return api.cast(Proxy.newProxyInstance(
                api.getClassLoader(), new Class<?>[] { api },
                (proxy, method, args) -> {
                    Retryable policy = method.getAnnotation(Retryable.class);
                    if (policy == null) return invoke(method, target, args);
                    int maxAttempts = policy.maxAttempts();
                    if (maxAttempts < 1) throw new IllegalArgumentException("maxAttempts");
                    for (int attempt = 1; ; attempt++) {
                        try {
                            Object result = invoke(method, target, args);
                            System.out.println("attempt=" + attempt + " success");
                            return result;
                        } catch (TemporaryFailure ex) {
                            System.out.println("attempt=" + attempt + " transient");
                            if (attempt >= maxAttempts) throw ex;
                            long delay = Math.min(100L, 10L << Math.min(attempt - 1, 6));
                            sleeper.pause(delay);
                        }
                    }
                }));
    }

    public static void main(String[] args) {
        Store store = new Store();
        Command command = withRetry(Command.class, store,
                millis -> System.out.println("backoff_ms=" + millis));
        System.out.println("result=" + command.execute("request-42"));
        System.out.println("invocations=" + store.invocations.get());
        System.out.println("side_effects=" + store.effects.get());
        System.out.println("same_key=" + command.execute("request-42"));
        System.out.println("side_effects_after_same_key=" + store.effects.get());
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 RetryAspectDemo.java
java RetryAspectDemo
```

Exact output:

```text
attempt=1 transient
backoff_ms=10
attempt=2 success
result=receipt-1
invocations=2
side_effects=1
attempt=1 success
same_key=receipt-1
side_effects_after_same_key=1
```

Step-by-step explanation:

1. The first `execute("request-42")` uses `computeIfAbsent` to write `receipt-1` and increment `effects` to 1, then deliberately throws `TemporaryFailure`.
2. Advice catches the retryable error; because attempts remain, it computes a 10 ms backoff and invokes again with the same `args`, preserving the key `request-42`.
3. The second invocation returns the existing `receipt-1`. Total invocations are 2, while effects created remain 1.
4. When the client calls again with the same key, the interceptor starts a new logical invocation and succeeds on attempt 1; the key store still returns the old receipt. Side effects do not increase.

**Required limitations of this example:** `ConcurrentHashMap` lives in a single JVM, is not durable, does not check payload fingerprints when the same key has a different payload, and does not handle long-running in-progress states, crashes, or external transactions. `computeIfAbsent` illustrates synchronizing map value creation for the same key on the success path, **not** a replacement for database transactions and external services. `TemporaryFailure` was created intentionally; in reality, some timeouts give no definitive signal of commit. Injecting a fake `Sleeper` means the demo tests retry flow and delay math, not real wall-clock timing or task cancellation.

Additionally, the illustrative handler applies only to methods annotated on the `Command` interface; the proxy does not automatically intercept internal calls within `Store`. `Method.invoke` wraps business exceptions in `InvocationTargetException`, and `invoke` unwraps it so the policy checks the true underlying error type.

## 9. Advice ordering and transaction scope

When combining retry with authorization, transaction, timeout, circuit breaker, tracing, and audit, **wrapping order** determines what actually gets re-executed.

Two ways to order retry with transaction:

```text
A. Retry outside transaction (usually suitable if a new transaction is needed per attempt)
   Retry
      -> Begin Transaction
          -> Business Operation
      -> Commit/Rollback
   (on eligible error: next attempt starts a new transaction)

B. Transaction outside retry
   Begin Transaction
      -> Retry
          -> Business Operation (multiple times within same transaction)
   Commit/Rollback
```

In approach B, an error can cause the current transaction to be marked rollback-only or become unusable; retrying inside the same transaction can be pointless or dangerous. In approach A, ensure that after rollback all resources/connections/locks from the old attempt are released and the operation can genuinely re-run. **No single ordering fits every environment**: the transaction contract, error types, and commit visibility decide.

Other coordination aspects:

- **Authorization:** each attempt must obey valid permission context; never allow retries to bypass permission checks. If auth context expires, policies for refresh or stopping must be explicit.
- **Rate limit:** decide whether limits apply per logical request or per attempt; every attempt still consumes real resources.
- **Circuit breaker:** can sit outside to protect the logical call or inside to block individual attempts, depending on measurement/tripping goals. Avoid distorting circuit stats by counting retries as independent requests.
- **Timeout:** overall deadline goes outside retry; per-attempt timeout goes inside. Having only per-attempt timeouts can make end-to-end duration excessive.
- **Tracing/logging:** keep a constant correlation/idempotency key, adding attempt index; never put request secrets like idempotency keys into high-cardinality metric labels.
- **Audit:** “request accepted” differs from “attempt tried” and “effect committed.” Distinguish them so business audits are not duplicated.

Avoid **retry amplification**: an HTTP client retrying 3 times, a domain layer retrying 3 times, and a message worker retrying 3 times can cause up to 27 downstream attempts for a single initial request. Design retry ownership per layer, or propagate shared deadlines and retry budgets.

## 10. Asynchrony, cancellation, and scheduling

A synchronous around advice can receive a `CompletableFuture<T>` **immediately** before actual work finishes. If it only catches exceptions from `proceed()`, it will miss a future that completes exceptionally later.

Distinguish:

1. **Retrying future creation:** `proceed()` throws right before returning a handle; a synchronous loop can apply per policy.
2. **Retrying work inside the future:** the future completes with an error; retrying requires a **factory** creating a new attempt or re-invoking the operation per contract, attaching completion error handlers and scheduling the next attempt.
3. **Retrying a lazy publisher/stream:** work may begin at subscription, retry may mean resubscribe; streams with side effects or partial emissions are not automatically safe to repeat.
4. **Retrying message handlers:** consider ack/nack mechanics, visibility timeouts, redelivery, and consumer idempotency.

In asynchronous execution, never call `Thread.sleep` on an event loop. Use a scheduler with non-blocking timers, tracking deadlines and cancellation. If the caller cancels, decide whether to cancel the running attempt, prevent scheduling the next task, and how to reconcile potentially committed side effects.

**A cancelled task does not mean side effects rolled back.** Cancellation is usually only a request to cancel; an in-flight network call or commit step may still proceed. Idempotency/reconciliation is still needed when outcomes are unclear.

When propagating trace/security context through schedulers or executors, capture the right context per attempt and restore it on the execution thread. Switching threads does not automatically copy all `ThreadLocal`s. Never leave an old request's context on a pool thread after the attempt finishes.

## 11. Retry criteria before calls with side effects

To evaluate whether a join point may have retry attached, answer in turn:

**One: what kind of operation is this?** Pure computation, read, idempotent overwrite, increment, resource creation, notification, or multi-step? Is there a single-use file/stream/iterator or non-replayable input?

**Two: on error, could an effect already have occurred?** Distinguish failure before sending the request, failure with an explicit un-processed response, failure after commit, and ambiguous timeout. When caller-side info is insufficient, require an idempotency key or reconciliation.

**Three: who creates and holds the key?** The key must survive across attempts, retries over network/queues, and process restarts when required by contract; never generate a new key inside retry advice. If the key originates from user input, enforce namespace/ownership checks to prevent cross-principal collisions.

**Four: does the receiver actually deduplicate?** Unique constraints, stored result records, fingerprint checks, and concurrency handling must have well-defined behavior. If the target lacks support, write retries must not be assumed safe.

**Five: what are the budget and stopping rules?** Attempt counts, deadline, error conditions, jitter, quotas, and cancellation must be explicitly tested. Never “just retry until it succeeds.”

**Six: what terminal state is reported?** Distinguish success, failed-final, cancelled, and outcome-unknown. Never report “success” just because an advice re-sent a request.

## 12. Common design mistakes

| Symptom | Root cause | Fix |
|---|---|---|
| Duplicate orders created | Retried after timeout with a different key or no key | Stable logical key, durable dedup where effect is created |
| Charged twice | Increment/transfer operation not idempotent | Payment-side idempotency contract, status lookup |
| Same key with different payload gets old result | Fingerprint not stored or checked | Return conflict error, require identical logical request |
| Two workers process the same key | Check-then-insert without atomicity | Unique constraint/locking and controlled state transitions |
| Infinite retries and traffic spikes | Unbounded attempts, deadlines, and backoff | Budget + capped backoff + jitter + breaker/rate limit |
| Future error not retried | Advice only caught handle-creation errors | Observe completion and issue new attempts per contract |
| Retrying an already-broken transaction | Transaction wrapped all attempts | Consider separate transaction per attempt |
| Retries hide business errors | Catch-all and misclassified exceptions | Whitelist transient errors only, propagate final cause |
| Event-loop thread blocked | Backoff using synchronous sleep | Asynchronous/cancellable scheduler |
| Each attempt creates a new logical trace | Interceptor fails to preserve correlation | Preserve logical operation ID, attach attempt metadata |
| Non-reproducible failures | Uncontrolled random jitter in tests | Inject clock/sleeper/random, use deterministic fake schedule |
| Retried with un-replayable input | Single-use stream/file/iterator | Provide replayable source or forbid retry |

## 13. Testing before shipping to production

Important tests must simulate **real failure boundaries**:

1. **Transient before side effect:** attempt 1 fails, attempt 2 succeeds; assert attempt count, delays, and result.
2. **Permanent error:** invalid data/unauthorized; assert only one attempt and preserved exception.
3. **Exhausted maxAttempts:** all attempts fail with eligible error; assert stopping at exact bound and returning final error per contract.
4. **Timeout after commit:** write effect succeeds then response is lost; resend **same key**; assert effect count does not increase.
5. **Same key, different payload:** must return conflict error, not reuse the wrong result.
6. **Contention:** two or more workers send the same key concurrently; assert only one worker wins the right to create the effect.
7. **Crash/restart:** process dies after commit before returning response; durable storage still replays/reconciles properly.
8. **TTL and late retry:** verify expiration policy and protection window; prevent key cleanup from silently enabling duplicates within the guaranteed window.
9. **Total deadline:** slow attempts + backoff do not exceed the caller-promised budget; per-attempt timeouts take effect.
10. **Cancel/interrupt:** no further attempts issued after cancellation; thread interrupt is not swallowed.
11. **Nested retries:** simulate multiple layers, assert maximum downstream load does not explode.
12. **Async future:** exception occurs *after* returning the handle; wrapper genuinely observes completion instead of reporting early success.
13. **Multiple side effects:** DB, outbox, messages, and external APIs all have appropriate duplicate tests.
14. **Metrics and audits:** retries produce attempt metrics, without miscounting logical operations or business effects.

In Java, use fake clocks/schedulers/sleepers to test stopping conditions without real waiting. For concurrency tests, use `CountDownLatch` or barriers to create deterministic races instead of relying on `Thread.sleep`. Distinguish tests proving correctness inside one JVM from system tests covering multiple instances, crash recovery, or network uncertainty.

## 14. Decision checklist for a retry advice

- [ ] Clearly define the pointcut and method types the advice actually intercepts.
- [ ] Enable retry only for methods with a clear replay contract, or reliable idempotency/reconciliation.
- [ ] Idempotency key remains identical across all attempts of the same logical operation.
- [ ] Classify transient/permanent/unknown outcomes with clear criteria and tests.
- [ ] `maxAttempts` (including initial attempt), delay, jitter, total deadline, per-attempt timeout, and cancellation are bounded.
- [ ] Do not automatically retry single-use streams, non-repeatable inputs, or permanent business errors.
- [ ] Dedup store verifies payload fingerprints and handles concurrent requests with the same key atomically.
- [ ] Idempotency records and business effects sit in matching transaction boundaries; external effects have dedicated mechanisms.
- [ ] Ordering of retry/transaction/timeout/tracing is tested per attempt.
- [ ] Futures, publishers, and message handlers use proper completion signals and scheduling models.
- [ ] Avoid turning retry logs into leaks of tokens, private data, or unbounded-cardinality metrics.
- [ ] Include tests for **unknown post-commit outcomes**, crashes, concurrency, and cancellation.

## 15. Key takeaways

**Retry is a policy for repeating execution; idempotency is the contract protecting the effects of that repetition.** An AOP advice can organize attempts, handle transient errors, backoff, jitter, and deadlines very well, but cannot by itself make write operations safe. When an operation has side effects, correctness rests on **a stable logical request key, atomic duplicate control, transaction boundaries, reconciliation mechanisms, and target-system contracts**. Design both halves together before enabling retry broadly.
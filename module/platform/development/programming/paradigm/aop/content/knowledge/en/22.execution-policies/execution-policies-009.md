# Evaluating Each Policy's Impact on Errors and Side Effects in AOP

## 1. Goal: an execution policy alters more than control flow

In Aspect-Oriented Programming (**AOP**), an **aspect** can apply a policy across multiple **join points** selected by a **pointcut**. Around a business operation, there may be advices checking authorization, opening transactions, retrying transient errors, enforcing timeouts, caching, limiting load, logging, or recording outcomes.

A policy that looks like a minor extra step can alter multiple observable behaviors:

1. **Error types received by callers:** original errors propagated, wrapped, transformed, swallowed, or replaced by advice errors.
2. **Target execution count:** once, multiple times from retries, zero times from cache hit/denial/open circuit, or still running after timeout.
3. **Resource states:** transactions committed/rolled back/uncertain, locks held or freed, resources closed on time or leaked.
4. **Side effects:** data writes, emails, external service calls, message emissions, audits, metrics… occurring once, multiple times, partially, or not at all.
5. **Result reporting moment:** method return, transaction commit, async task completion, or signal from an external system.

This lesson focuses on **evaluating each policy's impact on errors and side effects**, then composing them into an advice chain with consistent behavior. Concepts apply to general AOP; how advice ordering is declared, join point kinds, and weaving semantics depend on the specific AOP tool.

### Three mandatory questions for every policy

Before implementing an advice, ask:

- **Errors:** which error types does the advice receive, create, swallow, wrap, transform, or propagate?
- **Side effects:** how many times can `proceed()` run, which parts can be undone, and which cannot?
- **Observable contract:** what do callers or measurement systems treat as success, failure, cancellation, or uncertain outcome?

For instance, if a retry advice calls `proceed()` three times, inner side effects can happen three times. If a timeout advice stops *waiting* after two seconds, background work may continue producing side effects after the caller already received a timeout error.

## 2. Evaluation model: join point, advice, policy, and effect

A **join point** is an execution point where AOP can intervene, such as executing a method or calling a method, depending on the AOP model. A **pointcut** selects join points; **advice** executes the policy at matched join points.

An around advice can be viewed as transforming a behavior:

~~~text
P(action) = new action wrapped by policy P

Examples:
Retry(Transaction(action))
Transaction(Retry(action))
Record(Retry(Transaction(action)))
~~~

These expressions describe **nesting order**, not source syntax of a library. When outer advice calls `proceed()`, control passes inward; when `proceed()` returns or throws, the outer layer resumes handling per its policy.

To evaluate a policy, define an impact profile:

| Evaluation dimension | Question |
| --- | --- |
| Entry | Does the policy allow `proceed()` to run? Can it reject/block/skip? |
| Execution count | Is `proceed()` called 0, 1, or multiple times? |
| Error channel | Are synchronous errors, async failures, commit errors, timeouts, and cancellations visible? |
| Error mapping | Does the policy rethrow, wrap, fall back, suppress, or raise new errors? |
| State & transaction | Does the policy run inside or outside transactions? Are there rollback-only, savepoints, or uncertain commits? |
| Side effects | Which effects occur before failure? Are they truly undone by transactions? |
| Ordering | Which advice sits outside to see the final outcome; which sits inside to observe each attempt? |
| Observability | Are logs, metrics, and audits measuring an attempt, an invocation, or a full operation? |

A policy safe in one context may be unsafe in another. You cannot claim “retry is always good”, “timeout always stops tasks”, or “transactions roll back everything” without verifying real boundaries.

## 3. Classify errors before evaluating policies

Never lump every non-success state into one generic exception bucket.

### 3.1. Errors before target execution

Examples include failed authorization, invalid input, or rate limits. Advice may **skip calling `proceed()`**. Thus target side effects do not occur, though advice-created side effects (logging, incrementing counters, querying auth) can still occur.

### 3.2. Errors inside the target behavior

Execution started and may have partially modified resources before throwing. Determine which transaction owns those effects and whether rollback covers them.

### 3.3. Errors at the completion phase

A method can return normally while commit fails, mandatory audit writes fail, or sending the response fails. **Normal return of a business function** does not prove all subsequent obligations succeeded.

### 3.4. Asynchronous failures

A method returns an incomplete `CompletionStage`/`Future`/`Publisher`. Errors occurring later do not automatically surface as synchronous exceptions from `proceed()`. Evaluation must separate **invocation completion** from **logical task completion**.

### 3.5. Timeouts, cancellations, and unknown outcomes

Timeouts often mean only that the observer ran out of patience; they **do not prove** the operation was cancelled or rolled back. A network error right at commit can leave an **unknown/in-doubt** outcome requiring state verification rather than blind retry.

### 3.6. Errors from the advice itself

Logging, metrics, caches, authorization checks, or transaction managers can all throw. Distinguish errors of the **target behavior** from errors raised by the **policy** so you do not misclassify errors, trigger unintended retries, or mask root causes.

A helpful outcome classification:

~~~text
outcome:
  SUCCESS          behavior completed per contract
  BUSINESS_REJECT  valid outcome, yet business-rejected
  RETRYABLE_ERROR  transient error, eligible for retry evaluation
  PERMANENT_ERROR  error that should not be retried per policy
  CANCELLED        cancellation signaled per API
  TIMED_OUT        configured wait limit exceeded
  UNKNOWN          cannot confirm success or failure
~~~

This is merely a mental model for classification. In real systems, outcomes depend on API contracts, transaction managers, and business states; not every status need be represented by an exception.

## 4. Evaluation table of common policies

| Policy | Impact on errors | Impact on side effects | Key check |
| --- | --- | --- | --- |
| Input validation | Can reject before `proceed()`; if misplaced, catches errors too late | Usually prevents target effects upon rejection | Does validation precede all relevant effects? |
| Authorization | Returns denial or skips `proceed()` | Prevents effects when unauthorized; denial audits may still occur | Can caches, fallbacks, or other paths bypass it? |
| Transaction | Commits, rolls back, or reports uncertain outcome | Undoes changes on participating transactional resources | Do external system calls truly participate in the transaction? |
| Retry | Can turn attempt errors into final success, or throw final error | Repeats `proceed()` and inner effects multiple times | Is the operation idempotent? Are attempts/deadlines bounded? |
| Timeout | Can raise timeout errors while work still runs | Effects may continue occurring after timeout | Does timeout actually cancel work? Who tracks late outcomes? |
| Circuit breaker | Rejects fast when open; passes real errors on probes | Target does not run when blocked | Are open-circuit rejections separated from backend failures? |
| Rate limit/bulkhead | Rejects or queues, potentially causing wait timeouts | Limits executions; admitted tasks may still be running | Are permit resources released on every termination path? |
| Cache | Cache hit skips target; cache faults may add new errors | Skips target effects on hits; cache writes add effects | Is cached behavior pure read or does it have mandatory effects? |
| Fallback | Converts errors into substitute values | Can hide partial effects already performed before the error | Is fallback compatible with the business contract? |
| Logging/metrics | Observers can throw, replacing original error if poorly designed | Creates observation effects; may duplicate per attempt | Best effort or mandatory? Per attempt or per operation? |
| Mandatory audit | Audit failure can fail the entire operation | Durable writes, possibly in separate or same transaction | Must failure audits survive rollback? |
| Idempotency/deduplication | Returns stored result or signals conflict | Prevents duplicate effects with proper atomic guarantees | Does the key have right scope, TTL, and uniqueness constraint? |

This table is a checklist of questions, not a claim that every framework behaves identically. The sections below analyze mechanisms and critical compositions.

## 5. Validation and authorization policies: impact before `proceed()`

A validation or access-control advice typically decides:

~~~text
if request invalid or unauthorized:
    reject
else:
    proceed()
~~~

Rejecting **before `proceed()`** keeps the target from running. That strength prevents business effects from unauthorized/invalid calls. Still, three risks remain:

1. **Pointcut misses real call paths:** a call bypassing interception skips validation/authorization; verify weaving mechanics and actual call paths.
2. **Misplaced order:** if an advice creates side effects or calls business logic outside the authorization layer, those effects can still run even when the inner call is denied.
3. **Logging and secondary failures:** permission lookups or denial audits can fail. Define behavior when auth systems are unavailable, defaulting fail-closed for sensitive actions.

Example:

~~~text
Authorization(Transaction(operation))
~~~

Rejects permissions before opening the inner transaction, saving resource work. With:

~~~text
Transaction(Authorization(operation))
~~~

the transaction opens before knowing whether the request is authorized; depending on the case, that may waste resources. Both can be functionally valid when no effect happens before authorization, yet they differ in cost and failure boundaries.

**Do not assume one order is always optimal:** for some operations, authorization depends on consistent data read inside the transaction. Distinguish coarse identity checks from record-specific authorization.

## 6. Transaction policy: classifying rollbackable effects

A transaction is not a “machine for undoing every side effect”. Rollback boundaries cover only resources genuinely participating in the transaction per the resource manager's contract.

### 6.1. Effects inside the transaction

For instance, updating two tables in one database transaction. When the transaction rolls back, uncommitted updates are undone per database guarantees.

### 6.2. Effects outside the transaction

For example, within one call:

~~~text
begin database transaction
update order status
send email to customer
error occurs
rollback database
~~~

The sent email is not “recalled” by database rollback. Retrying the whole call may send the email a second time.

The same holds for HTTP calls, external payments, messages sent directly to brokers, file writes, or non-enlisted resources.

### 6.3. Errors at commit

A business call may return normally while the subsequent commit fails. Logging “committed success” before commit produces inaccurate logs/audits.

Some commit failures leave an **uncertain** state: the commit acknowledgment was lost after changes were durably persisted. Retrying order creation without a deduplication key can create two orders.

### 6.4. Rollback and cleanup errors

Rolling back or closing resources can also throw. Transaction advice must preserve details of both the original error and secondary errors for diagnostics. If cleanup advice throws inside `finally`, it can mask the target error unless handled deliberately.

### 6.5. Questions for evaluating transactions

- Before which behavior does the transaction start, and after which does it commit?
- Is a new transaction created, or does it join an existing one?
- Which resources share the same atomicity boundary?
- Can rollback-only, savepoints, aborted states, or in-doubt commits occur?
- Must non-transactional logs/audits/events be preserved or deduplicated?
- After the transaction ends, does advice leave connections/locks/context bound to the thread?

## 7. Retry policy: retried errors and multiplied effects

A retry advice can call `proceed()` multiple times:

~~~text
for attempt in 1..maxAttempts:
    try:
        return proceed()
    catch error:
        if not retryable(error) or attempt is last:
            throw error
        apply backoff
~~~

When the target creates effects, the `proceed()` count becomes part of the **execution contract**. These effects can multiply across attempts: inserting records without unique keys, emitting messages, sending emails, charging payments, incrementing counters, writing per-attempt audits.

Retry is safe only when at least one condition holds:

- The behavior is idempotent under the business contract.
- Every failed attempt cleanly undid **all relevant effects**, leaving no non-transactional side effects.
- Durable deduplication/idempotency keys, unique constraints, or orchestration prevent duplication.
- Operations and side effects have reconciliation when outcomes are uncertain.

**Retryable** does not mean **retry safe**. A network glitch may be transient while the server already finished processing before the connection dropped. Evaluate both error recoverability *and* effect-repetition safety.

Essential bounds:

1. Max attempts and retry budgets to avoid infinite loops.
2. Backoff/jitter to avoid retry storms when systems are overloaded.
3. Total deadline so operations stay within promised latency.
4. Clear error classification, never unconditionally retrying invalid-data or policy/telemetry errors.
5. Contractual handling of cancellation and thread interruption.
6. Distinguishing per-attempt outcomes from the final post-retry outcome.

Deterministic errors like invalid input usually cannot be fixed by repeating the exact same invocation.

## 8. Transaction and retry ordering alters recoverability

These two chains differ fundamentally:

~~~text
Retry(Transaction(operation))
~~~

~~~text
Transaction(Retry(operation))
~~~

### 8.1. Retry outside Transaction

Each `proceed()` entering Transaction can create a fresh transaction:

~~~text
attempt 1 -> T1 begin -> operation fails -> T1 rollback
attempt 2 -> T2 begin -> operation succeeds -> T2 commit
~~~

This model typically fits retrying **an entire transactional unit of work** after an error renders the transaction unsafe to continue. It also lets retry see commit/rollback errors propagated by Transaction.

However, a new transaction occurs only if the wrapper actually **creates** one. If propagation joins an outer transaction, nesting syntax alone does not prove independent attempts.

### 8.2. Transaction outside Retry

~~~text
T1 begin
attempt 1 -> operation fails
attempt 2 -> operation succeeds
T1 commit?
~~~

Some systems mark T1 aborted/rollback-only after the first error. Retry catching the exception does not restore T1 to a valid state. Attempt 2 may fail, or final commit may roll back.

Furthermore, waiting on retry backoff inside a transaction holds locks and resources longer, aggravating contention.

### 8.3. Savepoints

To retry a sub-step inside the same transaction, savepoints can work **if** the resource manager supports recovering from that error type. Savepoints differ from top-level transactions, do not undo non-database effects, and cannot rescue errors that abort the whole transaction.

## 9. Timeout and cancellation policies: “stopped waiting” differs from “stopped running”

A timeout advice imposes a time limit on an operation. Distinguish:

- **Waiter timeout:** caller stops waiting and receives an error; work may keep running.
- **Network call timeout:** connection/request ends on caller side; server may have completed the effect.
- **Transaction timeout:** system may mark transaction rolled back/closed; specifics depend on resource manager.
- **Retry-chain deadline:** total limit across the whole operation, not just per attempt.

Scenario:

~~~text
t=0   client calls createPayment
t=2s  client times out and returns error to user
t=3s  server actually records payment
t=4s  client retries without an idempotency key
~~~

Retrying after timeout can create a second payment. Timeouts therefore require **cancellation semantics**, idempotency, and outcome verification.

A cancellation signal also does not always halt work: some APIs simply complete the future in cancelled state while already-started underlying tasks continue. Never log “operation rolled back” merely because cancellation was requested.

For async tasks, around advice wrapping a **future-returning method** usually finishes when the future returns, not when work completes. To enforce deadlines or log logical outcomes, observe the API's completion signal and ensure transaction/context lifecycles match.

## 10. Circuit breaker, bulkhead, and rate-limit policies: rejection errors

These policies often **skip calling `proceed()`**.

### Circuit breaker

When open, calls fail fast without touching the target system. That outcome differs from the backend processing and failing. In half-open state, probe calls run to check recovery.

Clarify **which errors trip the breaker**. Counting validation rejections or valid business rejections can trip breakers erroneously. With Retry inside Breaker, one breaker call can span multiple attempts; with Retry outside Breaker, each attempt hits the breaker independently and may be blocked per state. Align ordering with observation goals.

### Bulkhead and concurrency limits

A bulkhead bounds threads, semaphore permits, or active tasks. When capacity is full, policy queues or rejects.

Common pitfalls:

- If permits are not released in `finally` or completion callbacks accurately, capacity leaks away over time.
- Releasing permits as soon as a method returns a future lets actual async work exceed intended concurrency limits.
- Immediately retrying overload rejections worsens load.

### Rate limit

Rate limits cap **admitted** calls per window, not completed ones. Inside Retry, each attempt consumes quota; outside Retry, one multi-attempt operation spends one quota unit. Decide whether policy limits **user operations** or **total downstream requests**.

Hence a rate limiter cannot be evaluated solely by counting 429/rejection errors; verify quota-charging boundaries and actual executed effects.

## 11. Cache and fallback policies: success may bypass target logic

### 11.1. Cache

Example:

~~~text
Cache(operation)
~~~

On a cache hit, advice returns a value **without invoking operation**. Great for pure reads with proper freshness policies, dangerous if the operation also performs mandatory effects like auditing or access tracking.

Cache advice can alter failure behavior:

- Cache backend fails: fail-open to origin, or fail-closed with error?
- Origin fails: serve stale value or propagate error?
- Cache write fails: should that fail an already-succeeded operation?
- Cache key omits tenant/permissions: risk of wrong data or data leaks?

Cache misses paired with retries can also trigger thundering herds when concurrent requests hit origin together; evaluate load coordination, TTLs, and observability.

### 11.2. Fallback

Fallback can convert exceptions into substitute values:

~~~text
try:
    return proceed()
catch:
    return fallbackValue
~~~

Valid only when **permitted by the business contract**. Returning “empty success” when order placement failed hides unsaved orders; returning slightly stale cached data on a reference screen may be fine if users are informed.

An operation may have performed partial effects before throwing. Fallback does not undo those effects, so never treat fallback success as “nothing happened”.

Distinguish **backend failed**, **fallback applied**, and **end-user outcome**. If metrics inspect only the final return value, fallback-masked failures vanish from infrastructure error stats.

## 12. Logging, metrics, and audit policies: observation creates side effects too

Logging/metrics are observational concerns, yet exporters and recorders still:

- Allocate memory, retain references, spawn background tasks.
- Block when buffers fill or storage sinks slow down.
- Throw exceptions, altering error flow.
- Duplicate records due to retries or multi-layer aspects.
- Leak sensitive data if capturing overly broad join-point data.

Distinguish two categories:

**Best effort observer:** logging/metric failures must never unexpectedly alter business outcomes. When needed, catch observer exceptions and report via a safe fallback channel, avoiding loops back into the failing recorder.

**Mandatory audit:** legally or contractually required evidence recording. This step can validly fail an operation; design its transactions, durability, and deduplication explicitly. Never label it “just observation” and silently swallow failures.

### 12.1. Per-attempt vs. per-operation recorders

A useful composition:

~~~text
RecordFinal(
    Retry(
        RecordAttempt(
            Transaction(
                operation
            )
        )
    )
)
~~~

- `RecordAttempt` sits outside `Transaction` to observe each attempt's outcome **after transaction handling**.
- `Retry` can suppress an attempt error to issue a new attempt.
- `RecordFinal` outside `Retry` records the **final result** of the whole operation across all attempts.

If `RecordAttempt` logs failure on attempt 1 while attempt 2 succeeds, **the final operation records success**. No contradiction exists because the two records measure different units.

### 12.2. Recorder failures can trigger unwanted retries

If `RecordAttempt` sits **inside `Retry`** and throws after `Transaction` already committed, `Retry` may think the operation failed and re-run the entire business logic. This is especially hazardous: **committed business work re-executed merely due to a logging error**.

Thus isolate best-effort recorder errors. For mandatory audits, settle transactional boundaries and idempotency up front; never casually place throwing recorders inside Retry using generic exception rules.

### 12.3. Post-commit event emission and crash gaps

The sequence:

~~~text
database commit
process crash
publish event
~~~

can drop the event forever. Reordering to publish before commit can emit an event for a transaction that ultimately rolls back.

To tie database updates and event emission intent together, a common pattern is **transactional outbox**: save business data and an outbox record in the same transaction; a worker publishes events after commit with retries. Because crashes can cause duplicate sends, consumers still need idempotency/deduplication. Outbox alone does not create system-wide “exactly once”.

## 13. Java 17+ example: a retry can repeat non-transactional side effects

The following example simulates three advices with plain Java wrappers. It intentionally performs a **hypothetical non-transactional effect** before throwing a transient error on attempt 1. The transaction wrapper merely logs begin, commit, and rollback events for visibility: **this is not a real database transaction**, and side-effect records in the demo are not undone on rollback.

Create file **PolicyEffectDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class PolicyEffectDemo {
    @FunctionalInterface
    interface Action {
        String run();
    }

    static final class TransientFailure extends RuntimeException {
        TransientFailure() {
            super("temporary failure");
        }
    }

    static final List<String> events = new ArrayList<>();
    static int transactionNumber = 0;
    static int businessNumber = 0;

    static Action transaction(Action next) {
        return () -> {
            int tx = ++transactionNumber;
            events.add("tx " + tx + " begin");
            try {
                String result = next.run();
                events.add("tx " + tx + " commit");
                return result;
            } catch (RuntimeException failure) {
                events.add("tx " + tx + " rollback");
                throw failure;
            }
        };
    }

    static Action retry(Action next, int maxAttempts) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        return () -> {
            for (int attempt = 1; attempt <= maxAttempts; attempt++) {
                events.add("attempt " + attempt);
                try {
                    return next.run();
                } catch (TransientFailure failure) {
                    if (attempt == maxAttempts) {
                        throw failure;
                    }
                }
            }
            throw new AssertionError("unreachable");
        };
    }

    static Action recordFinal(Action next) {
        return () -> {
            try {
                String result = next.run();
                events.add("final success");
                return result;
            } catch (RuntimeException failure) {
                events.add("final failure");
                throw failure;
            }
        };
    }

    static Action business() {
        return () -> {
            int call = ++businessNumber;
            events.add("business " + call);
            // Simulate an effect outside the database transaction.
            events.add("external send " + call);
            if (call == 1) {
                throw new TransientFailure();
            }
            return "OK";
        };
    }

    public static void main(String[] args) {
        Action combined = recordFinal(retry(transaction(business()), 2));
        String result = combined.run();

        for (String event : events) {
            System.out.println(event);
        }
        System.out.println("caller " + result);
    }
}
~~~

Compile and run:

~~~bash
javac PolicyEffectDemo.java
java PolicyEffectDemo
~~~

Exact stdout:

~~~text
attempt 1
tx 1 begin
business 1
external send 1
tx 1 rollback
attempt 2
tx 2 begin
business 2
external send 2
tx 2 commit
final success
caller OK
~~~

**Conclusions from the example:**

- Retry invokes the target behavior **twice**.
- Attempt 1's transaction enters rollback; attempt 2's enters commit.
- “External send” appears **twice**; rollback in the model cannot revoke that effect.
- `RecordFinal` logs **one final success** because the operation succeeds after retry.
- If external send represents real money transfer, such duplication is a severe bug. Introduce idempotency/deduplication or structure effects under a safer protocol.

Do not use this demo code as a real transaction manager. It also omits commit failures, thread interruption, and concurrency. The takeaway is that **wrapper order determines how many times `proceed()` runs, while rollback acts only within resources it controls**.

## 14. Idempotency and preventing duplicate effects

An **idempotent** operation can be called multiple times with the same business intent without duplicating effects per contract.

Payment creation example:

~~~text
client uses idempotencyKey = payment-request-104
attempt 1: handler commits, yet response is lost
attempt 2: same key -> system finds stored result
           -> returns prior result without creating a second charge
~~~

To work reliably under concurrent requests, use durable atomic storage such as a unique constraint on the business key paired with transactional “create or read existing result” logic. Checking existence in a separate step before inserting without constraints remains vulnerable to races.

Distinguish:

| ID | Purpose |
| --- | --- |
| Correlation ID | Group logs/events for the same processing flow |
| Attempt ID | Identify each individual retry attempt |
| Idempotency key | Prevent duplicate execution of one business intent per contract |
| Transaction ID | Identify a resource-level transactional unit |

Never reuse a session-wide correlation ID as an idempotency key across operations: one session can legitimately contain multiple payments, whereas an idempotency key identifies **one deduplicated intent**.

Once a side effect executes, full undoing may be impossible. Design **compensation** instead of atomic rollback. Refunding a settled payment is a separate business action that can fail independently; it is not the same as the payment never having happened.

## 15. Error policies must preserve causes and transparency

Around advice commonly contains:

~~~text
try:
    return proceed()
catch failure:
    observe(failure)
    throw failure
finally:
    restore context
~~~

If `observe()` or `restore()` throws uncontrollably, they can **mask the original error**. Common problems:

- Logging failure turns an already-succeeded call into an exception.
- Resource cleanup failure hides the original exception.
- Overly broad fallbacks turn serious programming bugs into normal-looking values.
- Retries catching all `RuntimeException`s retry validation or recorder errors and repeat business work.
- Advice wraps all exceptions into one generic type, stripping callers' ability to distinguish retryable vs. permanent errors.

You need not always keep the exact same exception instance: some API boundaries deliberately translate error types. Always **preserve causal chains**, document error-mapping contracts, and avoid conflating business rejections with infrastructure failures.

In Java, secondary exceptions can be attached as suppressed exceptions where appropriate rather than discarding the original cause. For `Error`s or cancellation, follow runtime contracts instead of treating them as ordinary retryable exceptions.

## 16. Policy ordering determines who sees which error

Consider:

~~~text
Retry(Fallback(operation))
~~~

If Fallback catches errors and returns a substitute value, Retry **never sees an error** to retry. Conversely:

~~~text
Fallback(Retry(operation))
~~~

Retry exhausts its attempts first, then Fallback substitutes a value on the final error.

Similarly:

~~~text
Timeout(Retry(operation))
~~~

enforces an overall deadline across the retry chain, whereas:

~~~text
Retry(Timeout(operation))
~~~

gives each attempt its own timeout yet can push total duration past expectations without an outer deadline. This is a logical model; exact timeout behavior depends on implementation and task type.

For caching:

~~~text
Cache(Record(operation))
~~~

cache hits skip inner `Record`. To count **every request including cache hits**, place the recorder outside or instrument cache hits explicitly. Before enabling caching, verify target business effects can safely be skipped.

For circuit breakers:

~~~text
Retry(Breaker(operation))
~~~

retries may keep hitting an open breaker; issuing attempts without reaching the backend rarely helps. With:

~~~text
Breaker(Retry(operation))
~~~

one breaker call spans multiple backend attempts. Decide whether you are measuring **backend attempt failures** or **operation failures** before choosing order.

For recorders:

~~~text
RecordFinal(Retry(RecordAttempt(Transaction(operation))))
~~~

the outermost recorder sees the final outcome; the inner recorder sees each attempt after transaction completion. If `RecordAttempt` is best effort, its failures must not make `Retry` re-run committed work.

**Rule:** draw the advice chain in exact execution order, mark where errors can arise, and note every point that may skip `proceed()`, re-invoke `proceed()`, or alter outcomes.

## 17. Failure and effect matrix for reviewing each policy

Before deploying, build a table along actual failure points of the operation:

| Failure moment | Transaction | Retry | Timeout | Recorder/Audit | Side effects to inspect |
| --- | --- | --- | --- | --- | --- |
| Blocked before `proceed()` | Usually no tx needed if outer | Do not retry unconditionally | No background task necessarily exists | Log rejection reason per policy | No operation effect; advice still has effects |
| In validation/business logic | Roll back participating changes | Retry only safe transient errors | May still run until deadline | Mark attempt failure, separate business reject | Pre-error effects may persist |
| At commit | Outcome may be failure or unknown | Never blind-retry if commit may have succeeded | Timeout can obscure commit outcome | Log committed only after confirmation | Database may already reflect changes |
| Publishing externally | DB commit ≠ publish success | Retrying publish can duplicate messages | Send timeout ≠ not received | Audits/events need durable mechanisms | Emails/messages/payments outside tx |
| Observer/metrics fails | Usually unrelated to business rollback | Never let telemetry errors retry business logic | Slow logging can bottleneck | Clarify best effort vs. mandatory | Recording side effects may duplicate or drop |
| Caller timeout/cancel | Depends on tx manager/task | Stop new attempts once deadline passes | May stop waiting while task runs | Distinguish timeout from real failure | Effects may occur after error response |

A sample policy review profile:

~~~text
Policy: Retry
Join point: submitPayment(...)
Scope: one payment operation
proceed() count: 1 to 3
Retryable failures: explicitly defined infrastructure faults
Non-retryable: invalid input, business rejections
Transactional resource: database payment records
External effects: payment gateway call
Unknown outcome: possible on timeout / lost acknowledgment
Idempotency: payment request key, enforced at durable boundary
Logging: per-attempt separate from final outcome
Cancellation/deadline: no new attempt starts past deadline
QA: fault injection pre-commit, at commit, and post-send
~~~

This is **an analytical example**, not a claim that every payment system shares identical retry rules.

## 18. Measuring impact: metrics in the right units

A policy can raise attempt counts without raising original operation counts.

For example, 100 original operations arrive; 15 retry exactly once and all ultimately succeed:

- **`operations_total = 100`**.
- **`attempts_total = 115`**.
- **`operations_failed_total = 0`**.
- **`attempts_failed_total = 15`** if each retried operation's first attempt failed and all others succeeded.
- **`operations_retried_total = 15`**.

Using attempt failure count to report a 15% operation failure rate is wrong. Place recorders at matching boundaries:

- **Invocation duration:** time until one join-point call returns/throws.
- **Attempt duration:** duration of one attempt, potentially including commit/rollback.
- **Operation duration:** duration of the full operation including backoff/retries.
- **Async completion duration:** time until logical completion signal, not merely returning a future.

To avoid high metric cardinality, never put correlation IDs, attempt IDs, idempotency keys, or order IDs into time-series labels. Keep those IDs for querying logs and traces.

## 19. Testing policies with fault injection

To properly evaluate error and side-effect impacts, assert **event sequences and occurrence counts**, not merely that final output equals `"OK"`.

### Minimum scenarios

1. **Success on first attempt:** transaction commits once; final recorder records success once.
2. **Transient error before side effects:** retries within budget; final outcome and effect count match expectations.
3. **Error after side effects before commit:** verify which effects rolled back and which remain; retries must not duplicate unintended effects.
4. **Error at commit:** separate definitive failure from unknown; never mark committed success before confirmation.
5. **Permanent error:** no retries; caller sees clear root cause.
6. **Timeout while task still runs:** verify whether post-timeout effects occur and whether cancellation runs per contract.
7. **Best-effort recorder fails:** does not rerun business logic or mask original errors.
8. **Cache hit or open breaker:** `proceed()` runs 0 times; request metrics still update if required.
9. **Concurrent requests with same idempotency key:** at most one business effect executes per contract; others receive consistent result or conflict.
10. **Pre-existing outer transaction:** verify propagation policy, rollback-only, and whether Retry genuinely uses a new transaction.
11. **Async completion fails:** advice records outcome from completion signal when tracking full operations.
12. **Multiple matching aspects:** verify configured precedence/order, including paths bypassing instrumentation.

### Event log for testing

Inject a simple test recorder accumulating events:

~~~text
[
  "attempt=1",
  "tx=1 begin",
  "business=1",
  "external-effect=1",
  "tx=1 rollback",
  "attempt=2",
  "tx=2 begin",
  "business=2",
  "external-effect=2",
  "tx=2 commit",
  "final=success"
]
~~~

Then assert **ordering**, **side-effect counts**, **commit/rollback counts**, and **outcomes at each level**. For real transactions, still write integration tests against the resource manager; a log-printing fake wrapper cannot prove real database rollback, locking, and commit semantics.

### Risk matrix for decisions

Never assign just a blanket “pass” to an entire operation. Analyze severity per effect:

| Effect | If repeated | If lost | If occurring after timeout | Mitigation |
| --- | --- | --- | --- | --- |
| Data read | Usually higher cost | Missing results | Wasted resources | Timeouts, caching, rate limits |
| Balance/payment write | Financial loss or double charge | Unfulfilled obligation | User sees error despite debit | Idempotency, reconciliation, proper transactions |
| Email/notification | Spam/duplicate alerts | User misses notice | Confusion over status | Outbox, event IDs, consumer deduplication |
| Mandatory audit write | Duplicate rows skew analysis | Lost request trail | Late/hard-to-match audits | Durable store, unique keys, dedicated error handling |
| Diagnostic log/metric | Skews counts or increases cost | Blind spots | Timestamps misalign with outcome | Separate attempt/final, best effort, sensible sampling |

This risk table is technical guidance: exact severity and mitigations depend on domain, durability requirements, and external contracts.

## 20. Designing every policy safely and transparently

A pragmatic review workflow:

**Step 1 — Define outcomes first.** Is success method return, transaction committed, business approved, or async completion? Are timeout/unknown allowed as distinct states?

**Step 2 — List every effect.** Enumerate DB writes, messages, emails, payments, files, audits, cache writes, and metrics. Mark which roll back and which need idempotency or compensation.

**Step 3 — Document advice traits.** How many times can the policy call `proceed()`, block `proceed()`, raise new errors, or alter return values? Under what conditions does it bypass target logic?

**Step 4 — Draw the ordering tree.** Write as `Outer(Inner(operation))`; mark entry, return, commit, rollback, retry, and completion callbacks.

**Step 5 — Trace failure paths.** At every failure point, check which layer catches it, whether retry runs, which effects already happened, which recorder level logs it, and what state the caller receives.

**Step 6 — Check concurrency and asynchrony.** Are transactions/contexts scoped properly to threads/tasks? Does timeout actually cancel work? Can callbacks run after the original call returned?

**Step 7 — Specify uncertainty policies.** When unsure whether commit/publish happened, favor reconciliation and idempotency over unconditional repetition.

**Step 8 — Test and measure.** Inject faults at each boundary, assert event sequences and effect counts. In production, track retry, commit-failure, timeout, and deduplication metrics to detect harmful policies.

## 21. Common mistakes in applying AOP

**Mistake 1: Calling `proceed()` multiple times in retry without assessing effects.** Duplicates payments or messages. Classify errors and enforce idempotency where effects occur.

**Mistake 2: Treating database rollback as rolling back emails or HTTP calls.** Non-transactional side effects persist; design outboxes/deduplication or compensation.

**Mistake 3: Treating normal return as proof of commit.** Commit can fail after target returns. Committed-success recorders must observe the real commit boundary.

**Mistake 4: Putting a throwing recorder inside retry.** Telemetry faults can re-run committed business actions. Isolate best-effort errors or treat mandatory recorders as explicit business steps.

**Mistake 5: Assuming timeout equals successful cancellation.** Tasks can keep running; retries can overlap old tasks. Verify cancellation policies and idempotency.

**Mistake 6: Using fallbacks to mask all exceptions.** Critical failures get disguised as valid-looking data. Restrict fallbacks to permitted errors/contracts and track backend failures separately.

**Mistake 7: Caching behavior with mandatory effects.** Cache hits skip the operation and drop effects. Cache only when semantics permit, or move mandatory effects outside the cache branch.

**Mistake 8: Counting attempt failures as operation failures.** Distorts metrics because operations can recover. Measure both levels with consistent denominators.

**Mistake 9: Using `ThreadLocal` as permanent context for async tasks.** Threads get reused and callbacks run on different threads. Capture/restore context per execution scope; never stretch caller `ThreadLocal` until completion.

**Mistake 10: Failing to verify the aspect actually intercepts the join point.** Some call paths skip interception under the AOP model used. Test weaving, precedence, and real call paths.

## 22. Self-check exercises

**Question 1.** `Retry(Transaction(operation))` runs two attempts; attempt 1 calls an external payment service then hits a DB error and rolls back. Attempt 2 succeeds. Did rollback remove the first payment call?

**Answer:** No. Unless the payment service participates in the transaction, the first effect can still exist. Idempotency/reconciliation keyed to the payment intent is required.

**Question 2.** How does `Fallback(Retry(operation))` differ from `Retry(Fallback(operation))`?

**Answer:** With Fallback outside, Retry exhausts its policy first and Fallback converts only the final error into a substitute result. With Fallback inside, errors may be converted per attempt, leaving Retry with no error to retry.

**Question 3.** `Transaction(Retry(operation))` catches a transient error on attempt 1 and continues in the same transaction. Is commit guaranteed to work?

**Answer:** No. Some errors put transactions into aborted/rollback-only state. Roll back and open a new transaction if policy requires, or use a savepoint supported for that exact error.

**Question 4.** An open circuit breaker immediately returns an error. Is logging “backend processed and failed” accurate?

**Answer:** No. `proceed()` may not have been invoked at all. Log `"short-circuited/rejected"` and measure real backend failure rates separately.

**Question 5.** Advice invokes a logger, and the logger throws after the operation already committed. Outer retry sees the exception. What is the risk?

**Answer:** The operation may be re-invoked solely because logging failed, duplicating effects. Best-effort observers must isolate errors; mandatory audits need dedicated transaction/idempotency contracts.

**Question 6.** A future times out on the caller side, yet the server persisted the record. Should the outcome be labeled “definitely rolled back”?

**Answer:** No. Caller timeout does not prove server rollback. Assign unknown/in-doubt when unsure, and check state using a stable key.

**Question 7.** A cached endpoint returns a result directly without running business logic. What must be verified?

**Answer:** Target logic must be safe to skip, cached data must match permission/tenant context and freshness, and mandatory effects must not reside solely inside the skipped branch.

**Question 8.** Out of 100 operations, 15 retry once and all succeed, while the rest succeed immediately. How many total attempts and final operation failures occurred?

**Answer:** 115 attempts, 0 final operation failures. If all 15 initial attempts in the retry group threw errors, there were 15 attempt failures, not final failures.

## 23. Key takeaways

Evaluating an AOP policy starts from **execution boundaries, error classification, and the list of side effects**, then determines how advice calls or skips `proceed()` and interacts with sibling advices.

- Transactions guarantee atomicity only across participating resources and can suffer uncertain commits.
- Retries can turn attempt errors into final successes, yet can also duplicate side effects.
- Timeouts/cancellations do not prove tasks or effects stopped.
- Caches, circuit breakers, rate limits, authorization, and fallbacks can skip target logic entirely or alter caller-visible outcomes.
- Recorders must separate attempts from operations and never let telemetry errors trigger business retries.
- Idempotency, outboxes, deduplication, compensation, and reconciliation address risks that advice ordering alone cannot eliminate.

A policy is sound only when **errors propagate or transform per contract**, **side effects remain controlled across retries/timeouts/crashes**, and **logs/metrics accurately reflect what actually happened**.
# Managing Retries and Resuming Unfinished Cases

A Spring AI evaluation batch has 500 cases. After 320 cases finish, the provider starts returning 429s; the runner retries some requests, others time out, and then the CI machine gets terminated. When the job restarts, the team needs to know which cases already have trustworthy results, which need retrying, and which might have executed a tool action without persisting the outcome.

Re-running the entire dataset re-invokes completed cases, incurs extra cost, yields different answers due to model stochasticity, and repeats tool side effects. Continuing from the last sequential index is also unsafe: parallel cases finish out of order, so a cursor can skip or duplicate cases.

The solution combines **policy-driven retries** with **per-case/attempt checkpointing**. Retries handle recoverable errors; checkpoints persist completed states and evidence; resume recovers only the missing cases under the exact same evaluation configuration. All three mechanisms must be backed by stable identifiers, durable storage, attempt caps, timeouts, idempotency, and outcome selection rules.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, this workflow keeps relevance, fact-checking, RAG, and tool-calling evaluations reliable on large datasets while preserving metrics, traces, tokens, cost, and latency to compare prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish retrying a model/tool call, retrying an evaluation attempt, and intentionally repeating a case to measure variance.
2. Classify retryable, non-retryable, and unknown-outcome errors per each operation's contract.
3. Design retry budgets, exponential backoff, jitter, `Retry-After`, timeouts, and deadlines.
4. Avoid blind retries on state-mutating tools using idempotency keys and reconciliation steps.
5. Persist state by run, case, and attempt to recover after runner termination.
6. Design durable checkpoints and resume without re-running cases that already have accepted results.
7. Separate execution errors from quality FAILs and evaluator failures.
8. Organize claims/leases so multiple workers never accidentally process the same case.
9. Integrate retries and resume with bounded concurrency, provider rate limits, and cost controls.
10. Test timeouts, crashes, duplicate deliveries, retry exhaustion, and recovery using Java/JUnit.

## 2. Distinguishing Call Retries, Attempt Retries, and Run Resumes

Before writing code, align on the exact unit being retried.

| Operation | Scope | Example | Generates a New Answer? |
| --- | --- | --- | --- |
| **Call retry** | Single provider/tool call | ChatModel returns 429; resend request | Possibly, depending on operation |
| **Attempt retry** | Re-run one case's pipeline | Retrieval + generation + tool orchestration | Usually yes |
| **Evaluator retry** | Re-run scoring on saved evidence | Judge times out after answer was saved | No new answer needed |
| **Run resume** | Continue cases lacking terminal outcomes | CI job resumes after machine stop | Runs only missing cases per policy |
| **Repeated evaluation** | Intentionally re-run case to measure variance | Run 5 times with same prompt/model | Intentionally generates multiple answers |

**Never collapse these operations into a single `retryCount` variable.** One attempt may involve two ChatModel tries, one tool call, and one judge try; one case may have three execution attempts; one run may be resumed multiple times.

Track `modelCallAttempt`, `toolCallAttempt`, `evaluationAttemptId`, `caseAttemptId`, and `resumeSessionId` separately wherever those units apply.

### 2.1. Example of a Case with Multiple Attempts

~~~text
runId = eval-v5
caseId = REFUND-001

execution attempt #1
  retrieval: success
  model call #1: 429
  model call #2: timeout
  case outcome: TECHNICAL_ERROR

execution attempt #2
  retrieval: success
  model call #1: success
  answer persisted
  judge call #1: timeout
  case execution: COMPLETED
  factual correctness: NOT_EVALUATED

evaluator attempt #2
  reuse persisted answer + effective context
  judge call: success
  factual correctness: PASS
~~~

The second evaluator attempt does not need to re-run generation when only the judge failed and sufficient evidence was saved. Re-running the entire pipeline could change the answer, inflate tokens/cost, and break scoring continuity.

## 3. Classifying Errors Before Retrying

Retries help only when an error is **likely transient** and retrying is safe. Not every exception, HTTP status, or FAIL verdict should be retried.

| Scenario | Suggested Classification | Action |
| --- | --- | --- |
| HTTP 429 / provider rate limit | Transient, usually retryable | Honor `Retry-After`, backoff, and quotas |
| HTTP 503 / service temporarily unavailable | Transient, retryable | Bounded backoff |
| Connection reset before sending request | Usually retryable | Check client/network |
| Timeout after sending request | **Unknown outcome** | Check whether already processed/billed |
| HTTP 400 due to bad input/schema | Permanent | Fix input or code |
| HTTP 401/403 due to bad credentials/permissions | Usually permanent | Fix config/permissions |
| Model returns wrong answer | Quality FAIL | Save evidence; do not retry just for a prettier answer |
| Judge timeout | Evaluation error | Retry evaluator on persisted evidence |
| Read-only status tool timeout | Retryable if read-only | Cap attempts and enforce deadline |
| Transaction-creating tool timeout | Unknown outcome, side effect | Reconcile state/idempotency first |
| Result store transient failure | Persistence error | Idempotent write retry; do not re-call model |
| Runner killed | Interrupted/unknown | Recover from checkpoint and lease |

### 3.1. Classify by Contract, Not Just HTTP Status

HTTP 403 is not always an error: in a security test case, denying permission can be the expected behavior and score PASS. HTTP 404 can mean expected missing data, or a wrong endpoint. Classify based on the **operation contract**, not status code alone.

Likewise, a model returning schema-invalid JSON can be a quality/contract FAIL if the response was received and validated; do not retry endlessly until the model accidentally outputs valid JSON.

### 3.2. A Timeout Does Not Mean the Operation Never Happened

When a client times out, the request may have reached the provider/backend and executed while the response was lost. For generation, this can incur usage/cost even without an answer. For side-effect tools, the transaction may have committed.

Record `UNKNOWN_OUTCOME` whenever the outcome is unknown. Before retrying a side-effect operation, reconcile via operation ID/idempotency key or query backend state.

## 4. Retry Policies and Budgets

A retry policy should define:

- `maxTotalAttempts`: maximum total tries, **including the initial attempt**.
- `retryableErrorCodes`: error types eligible for retry.
- `initialBackoff` and `maxBackoff`.
- Jitter so multiple workers do not retry in lockstep.
- How `Retry-After` is honored.
- Per-call timeouts and overall deadlines.
- Retry budgets per case, provider, and full run.
- Operations forbidden from automatic retries.
- How attempts and stop reasons are recorded.

Hypothetical policy example:

~~~yaml
retryPolicy:
  maxAttemptsPerModelCall: 3
  maxAttemptsPerCase: 2
  initialBackoffMs: 500
  maxBackoffMs: 8000
  jitter: full
  honorRetryAfter: true
  perModelCallTimeoutMs: 20000
  caseDeadlineMs: 60000
  retryableCodes:
    - RATE_LIMIT
    - TEMPORARY_UNAVAILABLE
    - CONNECTION_RESET
  nonRetryableCodes:
    - INVALID_REQUEST
    - AUTHENTICATION_FAILED
    - PERMISSION_DENIED
    - INVALID_SCHEMA
  toolSideEffects:
    automaticRetry: false
    requireIdempotencyOrReconciliation: true
~~~

This is an illustrative configuration, not a default for Spring AI or any provider.

### 4.1. `maxAttempts` Differs from `maxRetries`

Some libraries treat `maxAttempts=3` as three total tries (one initial + two retries); other configs treat `maxRetries=3` as one initial + three retries. Verify the exact semantics of your library.

In the evaluation system's manifest, standardize on an unambiguous name like `maxTotalAttempts`.

### 4.2. Multi-Layer Retry Budgets

Capping retries per individual call is not enough. A 10,000-case run with three tries per case and four model calls per attempt can create massive load.

| Budget | Scope | Goal |
| --- | --- | --- |
| Per-call attempts | One model/tool/evaluator call | Prevent infinite retries on one request |
| Per-case attempts | One case execution | Prevent excessive full-pipeline replays |
| Per-provider retry budget | All calls sharing a quota | Prevent retry storms against a provider |
| Per-run retry budget | One evaluation run | Cap total extra calls generated |
| Cost budget | One run or stage | Stay within token/cost limits |
| Deadline budget | One case/run | Stop retrying when no useful time remains |

A run may stop retrying even when an individual case still has remaining attempts per policy, because a provider-wide budget or run deadline expired. Record the exact stop reason.

## 5. Exponential Backoff, Jitter, and `Retry-After`

If many cases receive 429 at once and wait exactly one second, they will resend together and stay throttled. Backoff spaces out retries; jitter adds randomness to break synchronization.

### 5.1. Exponential Backoff

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Where \(d_0\) is initial wait time, \(n\) is the failed retry index, and \(d_{\max}\) is the wait cap.

Example with \(d_0=500\) ms and \(d_{\max}=8\) seconds:

| Retry # | Backoff Before Jitter |
| ---: | ---: |
| 1 | 500 ms |
| 2 | 1,000 ms |
| 3 | 2,000 ms |
| 4 | 4,000 ms |
| 5+ | 8,000 ms |

### 5.2. Jitter

With full jitter, pick a random delay between 0 and that attempt's backoff cap:

\[
d_{\mathrm{actual}} \sim U(0,d_n).
\]

Some policies use equal jitter or decorrelated jitter. What matters is using a well-defined, capped strategy that never retries sooner than the provider requests.

### 5.3. Honoring `Retry-After`

Providers may return `Retry-After` as seconds or an HTTP date. If the SDK/client supplies a parsed value, prefer it. When the header asks to wait longer than local backoff, never send earlier just because a local cap is smaller.

If `Retry-After` exceeds the remaining case/run deadline, record `RETRY_DEFERRED_DEADLINE` or equivalent and finish the current execution. It can continue in a later resume session if policy permits.

### 5.4. Release Semaphores Before Backoff

If a semaphore limits active provider calls, release the permit after a call fails before sleeping for backoff. Holding the permit during sleep wastes usable concurrency and blocks other requests.

For asynchronous runners, schedule retries onto a delayed queue rather than occupying worker threads while sleeping.

## 6. Timeouts and Deadlines

| Limit | Scope | Example |
| --- | --- | --- |
| Connect timeout | Establishing connection | 3 seconds |
| Per-call timeout | One model/tool/evaluator call | 20 seconds |
| Case deadline | Retrieval + generation + tools + evaluation | 60 seconds |
| Run deadline | Entire batch | 30 minutes |

A case with three attempts at 20 seconds timeout each plus 5 seconds total backoff can exceed a 60-second deadline once retrieval/tools/evaluators are included. Compute remaining time before starting any call or retry wait.

### 6.1. Propagate Deadlines Downward

Pass remaining duration into the model/HTTP client, VectorStore, tool backend, evaluator, backoff, and persistence layer. Never start a 20-second model call when the case has only two seconds left.

### 6.2. Canceling a Task Does Not Guarantee the Request Stopped

`Future.cancel(true)` and `shutdownNow()` typically send interrupts. Blocking clients may not stop immediately. Use the HTTP client/SDK's native timeout and cancellation APIs and verify whether the request actually terminated.

Never mark a case cleanly stopped just because a Future was canceled. For side effects, status may need to stay `UNKNOWN_OUTCOME` until reconciled.

## 7. Three Retry Layers in a Spring AI Pipeline

An evaluation case can pass through retrieval, generation, tool orchestration, and evaluators. Decide which layer handles retries.

### 7.1. Retrying a Single Model Call

Use when a provider error is classified as transient and the request is safe to retry. Record each call attempt, model ID, status, retry reason, usage if returned, latency, and response ref.

If the provider SDK already retries internally, avoid wrapping another application-level retry without knowing total call counts. Two nested retry layers can multiply into unexpected attempt counts.

### 7.2. Retrying an Entire Case Execution

Use when the pipeline must restart because a mandatory stage failed and cannot resume from saved evidence—for instance, retrieval timed out before generation.

Never use case retries merely because an answer FAILED quality. If the goal is measuring candidate output accurately, retrying for a better answer corrupts results. To measure variance, use **repeated evaluation** with distinct attempts and dedicated aggregation rules.

### 7.3. Retrying the Evaluator Independently

If the answer, effective context, reference, and metadata were durably saved, a judge timeout can be retried without calling ChatModel again. Store `evaluationAttemptId`, `judgeVersion`, rubric version, and the prior error.

If the judge or rubric changes, that is a new scoring pass under a different configuration, not an equivalent retry. Store versions and never overwrite historical verdicts.

### 7.4. Retrying Tool Calls

- Read-only tools like `getOrderStatus`: transient connection errors can be retried if request semantics are safe.
- Side-effect tools like `refundOrder`, `createOrder`, or `sendEmail`: retry only if the backend supports idempotency or reliable reconciliation.
- Tools returning business outcomes like `DENIED` or `NOT_FOUND`: those may be valid outputs, not errors to retry.

If the model autonomously performs multi-round tool calls, retrying the entire `ChatClient.call()` can replay the whole tool chain. Understand how your framework/provider executes tools in your application version and protect the backend at the transaction layer.

## 8. Idempotency and Side-Effect Operations

An **idempotent operation** means repeating the same operation with the same identifier produces no extra side effects beyond the defined outcome—for example, a refund API accepting a unique transaction idempotency key.

### 8.1. Business-Scoped Idempotency Keys

~~~text
evaluationRunId / caseId / businessOperationId
eval-v5 / REFUND-017 / refund-attempt-1
~~~

The backend stores the key and outcome. If the same key arrives again, the backend returns the prior outcome or equivalent status instead of issuing a second refund.

Never generate a fresh key on each retry of the same logical operation, or the backend will treat it as a brand-new transaction.

### 8.2. Timeout After Commit

1. Runner calls `refundOrder` with idempotency key K.
2. Backend commits the transaction.
3. Response is lost due to a network timeout.
4. Runner does not know whether the refund happened.

Proper action:

- Mark attempt `UNKNOWN_OUTCOME`.
- Query backend by operation ID or idempotency key.
- If already committed, record the completed outcome and continue verification.
- If the backend confirms it never committed, retry only per policy.
- If reconciliation fails, route to manual review or terminal unknown; never send a fresh key "just to be sure."

### 8.3. Idempotency in the Result Store

Writing attempts/outcomes must also prevent duplicate writes. Use unique keys like `(runId, attemptId)` or `(runId, caseId, attemptNumber)`, conditional transactions/upserts, and never overwrite prior attempt evidence.

## 9. Per-Case Checkpointing, Not Just Cursor Checkpointing

A useful checkpoint answers which cases were selected, which attempt is active, whether answer/context/tool evidence was saved, which metrics are pending, and whether any tool actions require reconciliation.

### 9.1. Why Is a Cursor Checkpoint Insufficient?

Suppose a dataset is ordered 1–100 with runner concurrency 4. Cases finish in order 2, 3, 4, 1. Recording `lastCompletedIndex=4` when case 4 finishes could make the runner think case 1 finished and skip it. Recording only index 2 could re-run cases 3 and 4.

Therefore, **checkpoints must store state by `caseId`/`attemptId`** or a completion set reconcilable against the dataset snapshot. Cursors are merely data-loading optimizations, never the sole source of truth.

### 9.2. Illustrative Checkpoint Record

~~~json
{
  "runId": "support-eval-v5",
  "caseId": "REFUND-017",
  "caseStatus": "COMPLETED",
  "acceptedAttemptId": "REFUND-017-attempt-2",
  "attemptCount": 2,
  "retryableError": false,
  "retryBudgetAvailable": false,
  "lastStage": "EVIDENCE_PERSISTED",
  "evaluationStatus": {
    "relevance": "PASS",
    "groundedness": "PENDING",
    "factualCorrectness": "PENDING"
  },
  "evidenceRefs": {
    "answer": "secure-answer-ref",
    "effectiveContext": "secure-context-ref"
  },
  "updatedAt": "2026-05-18T10:15:00Z"
}
~~~

Data is illustrative only. Checkpoints and evidence must be stored durably; omit sensitive raw context from checkpoints when access-controlled references suffice.

### 9.3. Saving Progress by Stage

~~~text
case: REFUND-017
  eligibility: RECORDED
  retrieval: COMPLETED (evidenceRef=...)
  generation: COMPLETED (answerRef=...)
  tool: NOT_REQUIRED
  evaluation:
    relevance: PASS
    groundedness: PENDING
    factualCorrectness: PENDING
  aggregate: INCONCLUSIVE
~~~

If the runner stops during judging, resume can continue scoring directly from evidence. If the runner stops before persisting the answer, generation may need to re-run, after checking whether the prior attempt sits in an unknown state.

## 10. Append-Only Attempt History and Case Projection

A durable design separates **attempt history** from **current case state projection**.

### 10.1. Attempt History

Each attempt saves its own record:

- `runId`, `caseId`, `attemptId`, `attemptNumber`.
- `startedAt`, `endedAt`, worker/lease reference.
- `executionStatus`, `failureStage`, `errorCode`.
- `retryable`, `retryReason`, `backoffDuration`.
- Model/tool call IDs, trace ID if present.
- Answer/context/tool evidence refs.
- Token usage, latency, estimated cost.
- Lineage to prior attempts if needed.

Never delete an ERROR attempt just because a later attempt PASSED. History explains reliability and cost.

### 10.2. Case Projection

One record per `(runId, caseId)` holds eligibility, attempt count, remaining retry budget, accepted attempt, metric verdicts, terminal status, and lease/version. Projections can be rebuilt from attempt history; on updates, use optimistic locking so two workers never overwrite each other.

### 10.3. Never Blindly Apply "Latest Attempt Wins"

The newest attempt might time out while an earlier attempt already produced a valid answer. Policies for selecting the accepted attempt must depend on status and contracts, not timestamps alone.

If attempt #1 COMPLETED with durable evidence, a duplicate delivery creating attempt #2 should not automatically replace attempt #1. Keep #1 as accepted and mark #2 as duplicate/redundant.

## 11. Run Resume: Recovering Only Unfinished Cases

Resuming means continuing **the same logical evaluation run** under the identical manifest/dataset/rubric. Create a new `resumeSessionId` or execution segment to track each continuation while keeping the original `runId`.

### 11.1. Preconditions Before Resuming

1. Run manifest is readable and immutable.
2. Dataset snapshot/digest still matches.
3. Prompt/model/pipeline/rubric/judge versions match the run configuration.
4. Persisted outcomes are loaded and integrity-checked.
5. Prior leases have expired or been confirmed ownerless.
6. Unknown side effects have been reconciled or quarantined.
7. Retry budgets and run deadlines remain valid or were extended under an audited policy.
8. Provider quotas/credentials/fixtures are ready.

If candidate config changed (prompt/model/index/rubric), **start a new run**. Never resume an existing run with a different configuration and mix results into the same report.

### 11.2. Classifying Cases on Resume

| Persisted State | Resume Action |
| --- | --- |
| COMPLETED + complete evidence | Skip execution; resume any `PENDING` metrics |
| COMPLETED + quality FAIL | Keep FAIL; re-run only under explicit repeated/re-evaluation policy |
| ERROR retryable + budget remains | Re-enqueue for retry |
| ERROR permanent | Keep terminal error or route to manual review |
| SKIPPED per policy | Keep skip; reconsider only if eligibility changes in a new run |
| RUNNING with active lease | Do not re-claim |
| RUNNING with expired lease | Evaluate stale attempt; check for unknown outcomes first |
| NOT_STARTED | Enqueue |
| Evaluator error, sufficient evidence | Re-run evaluator only, not generation |
| Tool side effect UNKNOWN | Reconcile backend before deciding |

**Quality FAIL is not a transient error.** Resume must never automatically re-run every FAIL looking for a PASS. To measure variance, run deliberate repeated attempts and report the distribution.

### 11.3. Conceptual Resume Algorithm

~~~text
load immutable run manifest
verify dataset digest, rubric, prompt/model/pipeline versions
load planned case IDs and case projections

for each caseId:
    if SKIPPED by approved policy:
        keep terminal skip
    else if accepted execution evidence is complete:
        keep accepted attempt
        schedule only pending evaluator stages
    else if an active lease exists:
        leave it to current owner
    else if a stale attempt has unknown side effects:
        schedule reconciliation, not blind replay
    else if retry budget remains and error is retryable:
        enqueue retry
    else if case is NOT_STARTED:
        enqueue first execution
    else:
        preserve terminal error / manual review

run queued work under bounded concurrency and provider quotas
persist every attempt and checkpoint before acknowledging completion
recompute summary from durable records
~~~

This pseudocode describes behavior. Real execution requires atomic claims/transactions so two concurrent resume runners never pick up the same case.

## 12. Claims, Leases, and Multiple Workers

When a run is resumed by multiple workers or CI jobs, two processes can both read a case as PENDING and run it concurrently. Use an atomic claim mechanism.

### 12.1. Lease-Based Claiming

Each case can hold:

- `leaseOwner`: processing worker/job.
- `leaseUntil`: lease expiration timestamp.
- `leaseVersion`: fencing token/version incremented on every claim.
- `caseStatus`: PENDING/RUNNING/COMPLETED/ERROR, etc.
- `updatedAt`.

Workers claim cases via a conditional database update: update only when the case is PENDING/RETRY_WAIT or the previous lease expired. Other workers cannot claim while a lease remains valid.

### 12.2. Lease Expiry Does Not Prove the Old Worker Died

A worker may suffer a network partition or GC pause, let its lease expire, and another worker claims the case; then the old worker wakes up and tries to write its result. Use a **fencing token** or optimistic version to reject writes from stale owners.

Every update must verify the current lease/version, not just the worker name.

### 12.3. Claim Pseudocode

~~~sql
UPDATE evaluation_case_state
SET lease_owner = :workerId,
    lease_until = :leaseUntil,
    lease_version = lease_version + 1,
    status = 'RUNNING'
WHERE run_id = :runId
  AND case_id = :caseId
  AND (
       status IN ('NOT_STARTED', 'RETRY_WAIT')
       OR lease_until < CURRENT_TIMESTAMP
  );
~~~

This is illustrative SQL. Specific databases and dialects may require RETURNING, row locks, or different transaction semantics. A worker may proceed only if the claim updates exactly one row and returns the new fencing token.

### 12.4. Fenced Result Writes

When persisting an outcome, require `lease_version` to match the granted version. If a stale worker tries writing after the lease was reassigned, the database rejects it. A unique key on `attemptId` prevents duplicate inserts.

## 13. Durable Persistence and Safe Checkpointing

A case lifecycle can look like:

1. Claim case and persist RUNNING state.
2. Create `attemptId` and persist attempt STARTED.
3. Run retrieval/generation/tools.
4. Persist answer, context, and tool evidence refs.
5. Run evaluators and persist each verdict.
6. Persist accepted outcome and checkpoint.
7. Mark case terminal/ready-for-resume per policy.
8. Release lease.

If the process dies between steps 3 and 4, no answer evidence exists; check provider/side effects before replaying. If it dies after step 4 but before step 5, resume can continue straight at the evaluator.

### 13.1. Atomicity Between Evidence and Checkpoints

Never mark a case COMPLETED before its answer/evidence has been durably stored. If the checkpoint saves first and the artifact store fails afterward, resume will skip a case that lacks data for re-scoring.

Depending on architecture, you can:
- Write evidence and attempt state in the same database transaction if co-located.
- Use an `EVIDENCE_PENDING` state and finalize after the artifact store confirms.
- Use an outbox/event pattern to guarantee persistence events are retried.
- Verify artifact refs exist and match digests before marking accepted.

### 13.2. Atomic File Checkpoints

For a single runner writing JSON files, write to a temp file on the same filesystem, flush/close, and atomically rename where supported. Never overwrite a single file in place without a recovery copy. With multiple workers/processes, local files do not replace transactional/claim coordination.

### 13.3. Checkpoint Frequency

Batching writes lowers I/O, yet crashes require replaying cases since the last checkpoint. With tool side effects or expensive generation, persist attempts/evidence early. Checkpoint per case or in small batches with replay-safe operations.

## 14. Java: Retry Policy and Error Classification

The Java 17+ example illustrates a total-attempts policy, error classification, and jittered backoff. This is a test-harness utility; wire it to actual SDK/provider error types.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryPolicy {

    public record Failure(
            String code,
            boolean transientFailure,
            Duration retryAfter) {}

    private final int maxTotalAttempts;
    private final Duration initialBackoff;
    private final Duration maxBackoff;

    public RetryPolicy(
            int maxTotalAttempts,
            Duration initialBackoff,
            Duration maxBackoff) {

        if (maxTotalAttempts < 1) {
            throw new IllegalArgumentException(
                    "maxTotalAttempts must be >= 1");
        }
        if (initialBackoff.isNegative() || initialBackoff.isZero()
                || maxBackoff.compareTo(initialBackoff) < 0) {
            throw new IllegalArgumentException("Invalid backoff bounds");
        }

        this.maxTotalAttempts = maxTotalAttempts;
        this.initialBackoff = initialBackoff;
        this.maxBackoff = maxBackoff;
    }

    public boolean shouldRetry(
            Failure failure,
            int completedAttempts,
            Duration remainingDeadline) {

        Objects.requireNonNull(failure);
        Objects.requireNonNull(remainingDeadline);

        if (completedAttempts < 1) {
            throw new IllegalArgumentException(
                    "completedAttempts must be >= 1 after a failed call");
        }
        if (!failure.transientFailure()) return false;
        if (completedAttempts >= maxTotalAttempts) return false;
        if (remainingDeadline.isZero() || remainingDeadline.isNegative()) {
            return false;
        }

        Duration delay = nextDelay(completedAttempts, failure.retryAfter());
        return delay.compareTo(remainingDeadline) < 0;
    }

    public Duration nextDelay(
            int failedAttemptNumber,
            Duration retryAfter) {

        if (failedAttemptNumber < 1) {
            throw new IllegalArgumentException(
                    "failedAttemptNumber must be >= 1");
        }

        double multiplier = Math.pow(
                2.0, Math.min(failedAttemptNumber - 1, 30));

        long baseMillis = initialBackoff.toMillis();
        long capMillis = maxBackoff.toMillis();
        long exponentialMillis = (long) Math.min(
                capMillis, baseMillis * multiplier);

        // Full jitter: random value from 0 up to the exponential cap.
        long jitterMillis = exponentialMillis == 0
                ? 0
                : ThreadLocalRandom.current()
                        .nextLong(exponentialMillis + 1);

        Duration jittered = Duration.ofMillis(jitterMillis);

        // Never retry earlier than requested by the provider.
        if (retryAfter != null && retryAfter.compareTo(jittered) > 0) {
            return retryAfter;
        }
        return jittered;
    }

    public int maxTotalAttempts() {
        return maxTotalAttempts;
    }
}
~~~

In production code, guard against huge/overflowing `Duration`s and normalize `Retry-After` from HTTP responses. `shouldRetry` is only one condition: callers must also check provider-wide budgets, run budgets, cost budgets, and idempotency state.

### 14.1. Error Codes Must Be Normalized

Do not classify retries by substring-matching `"timeout"` inside raw exception messages. Build an adapter mapping SDK/provider errors to stable codes such as `RATE_LIMIT`, `TEMPORARY_UNAVAILABLE`, `INVALID_REQUEST`, `AUTHENTICATION_FAILED`, and `UNKNOWN_OUTCOME`.

Raw messages can expose URLs, headers, inputs, or sensitive details; keep them only in controlled logs if truly needed.

## 15. Java: Retry Executor That Does Not Retry Every Exception

The example uses interfaces to decouple the operation, failure predicate, and sleeper, allowing tests without wall-clock waiting.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.function.Predicate;

public final class RetryExecutor {

    @FunctionalInterface
    public interface Operation<T> {
        T execute(int attemptNumber) throws Exception;
    }

    @FunctionalInterface
    public interface Sleeper {
        void sleep(Duration duration) throws InterruptedException;
    }

    private final Sleeper sleeper;

    public RetryExecutor(Sleeper sleeper) {
        this.sleeper = Objects.requireNonNull(sleeper);
    }

    public <T> T execute(
            Operation<T> operation,
            Predicate<Exception> retryable,
            RetryPolicy policy) throws Exception {

        Objects.requireNonNull(operation);
        Objects.requireNonNull(retryable);
        Objects.requireNonNull(policy);

        for (int attempt = 1; ; attempt++) {
            try {
                return operation.execute(attempt);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception failure) {
                if (attempt >= policy.maxTotalAttempts()
                        || !retryable.test(failure)) {
                    throw failure;
                }

                Duration delay = policy.nextDelay(attempt, null);
                // Operation finished; caller may release provider permit.
                try {
                    sleeper.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
    }
}
~~~

This is a synchronous example. If the sleeper is interrupted, `InterruptedException` propagates; callers must preserve cancellation semantics (typically re-interrupting the thread if caught and handled). Never catch `Throwable` to retry `OutOfMemoryError`, `LinkageError`, or fatal JVM errors.

This executor is minimal to illustrate control flow; it passes `null` for `retryAfter` since no provider response adapter is wired in. In real integrations, extract `Retry-After` from the normalized response/exception and pass it to `RetryPolicy.nextDelay`. Do not ignore that header just because the sample executor lacks HTTP client wiring.

### 15.1. Do Not Sleep Inside Worker Pools on Large Batches

In high-volume runners, a thread sleeping during backoff still occupies a worker slot. Production systems can store `nextEligibleAt` and use a scheduler/delayed queue to re-dispatch work at the right time while keeping bounded queues and provider call limits.

## 16. Java: Attempt and Checkpoint State

~~~java
import java.time.Instant;
import java.util.List;

public final class EvaluationCheckpoint {

    public enum CaseStatus {
        NOT_STARTED, RUNNING, RETRY_WAIT,
        COMPLETED, ERROR, SKIPPED, CANCELLED,
        UNKNOWN_OUTCOME
    }

    public enum AttemptStatus {
        STARTED, SUCCEEDED, FAILED_RETRYABLE,
        FAILED_FINAL, UNKNOWN_OUTCOME, CANCELLED
    }

    public record AttemptRecord(
            String runId,
            String caseId,
            String attemptId,
            int attemptNumber,
            AttemptStatus status,
            String errorCode,
            String answerRef,
            String effectiveContextRef,
            String traceId,
            Instant startedAt,
            Instant endedAt) {}

    public record CaseCheckpoint(
            String runId,
            String caseId,
            CaseStatus status,
            String acceptedAttemptId,
            int totalAttempts,
            boolean retryableError,
            boolean retryBudgetAvailable,
            Instant nextEligibleAt,
            String leaseOwner,
            long leaseVersion,
            List<String> completedEvaluationIds,
            Instant updatedAt) {

        public CaseCheckpoint {
            completedEvaluationIds =
                    List.copyOf(completedEvaluationIds);
        }
    }

    private EvaluationCheckpoint() {}
}
~~~

In a real design, `AttemptRecord` is typically append-only; `CaseCheckpoint` is a projection updated with optimistic locking. `acceptedAttemptId` must be chosen by policy, never automatically assumed to be the newest attempt.

## 17. Resume Planner: Re-Queueing Only Eligible Cases

Defining a repository contract decouples business policy from a specific database:

~~~java
import java.util.List;
import java.util.Optional;

public interface EvaluationResumeRepository {

    Optional<EvaluationCheckpoint.CaseCheckpoint> findCase(
            String runId, String caseId);

    List<EvaluationCheckpoint.CaseCheckpoint> findCases(
            String runId);

    boolean claim(
            String runId,
            String caseId,
            String workerId,
            long expectedLeaseVersion);

    void appendAttempt(
            EvaluationCheckpoint.AttemptRecord attempt);

    void saveCheckpoint(
            EvaluationCheckpoint.CaseCheckpoint checkpoint);
}
~~~

This is an illustrative interface; JDBC/JPA implementations must ensure atomic claims and proper transaction semantics.

### 17.1. Rules for Selecting Resume Work

~~~java
import java.util.ArrayList;
import java.util.List;

public final class ResumePlanner {

    public enum Action {
        SKIP_ALREADY_COMPLETED,
        RESUME_EVALUATION_ONLY,
        RETRY_EXECUTION,
        RECONCILE_UNKNOWN_OUTCOME,
        WAIT_FOR_ACTIVE_LEASE,
        KEEP_TERMINAL,
        START_FIRST_ATTEMPT
    }

    public record Decision(String caseId, Action action, String reason) {}

    public static List<Decision> plan(
            List<EvaluationCheckpoint.CaseCheckpoint> checkpoints) {

        List<Decision> decisions = new ArrayList<>();

        for (var checkpoint : checkpoints) {
            Action action;
            String reason;

            switch (checkpoint.status()) {
                case COMPLETED -> {
                    action = checkpoint.completedEvaluationIds().isEmpty()
                            ? Action.RESUME_EVALUATION_ONLY
                            : Action.SKIP_ALREADY_COMPLETED;
                    reason = "Reuse persisted execution evidence";
                }
                case RETRY_WAIT -> {
                    action = Action.RETRY_EXECUTION;
                    reason = "Retry policy and budget must be rechecked";
                }
                case UNKNOWN_OUTCOME -> {
                    action = Action.RECONCILE_UNKNOWN_OUTCOME;
                    reason = "Check backend/provider outcome before replay";
                }
                case RUNNING -> {
                    action = Action.WAIT_FOR_ACTIVE_LEASE;
                    reason = "Do not duplicate a case with an active owner";
                }
                case NOT_STARTED -> {
                    action = Action.START_FIRST_ATTEMPT;
                    reason = "No execution attempt has been accepted";
                }
                case ERROR -> {
                    if (checkpoint.retryableError()
                            && checkpoint.retryBudgetAvailable()) {
                        action = Action.RETRY_EXECUTION;
                        reason = "Retryable error and budget remains";
                    } else {
                        action = Action.KEEP_TERMINAL;
                        reason = "Permanent error or retry budget exhausted";
                    }
                }
                case SKIPPED, CANCELLED -> {
                    action = Action.KEEP_TERMINAL;
                    reason = "Requires explicit policy to reopen";
                }
            }

            decisions.add(new Decision(
                    checkpoint.caseId(), action, reason));
        }

        return List.copyOf(decisions);
    }

    private ResumePlanner() {}
}
~~~

This is an illustrative planner; it does not directly check lease expiration, deadlines, retry budgets, manifest compatibility, or idempotency. Verify all of those before actually claiming or submitting a case. In particular, `ERROR` can be permanent or retryable; never automatically retry every ERROR.

### 17.2. Resume the Same Run; New Config Means a New Run

When continuing an interrupted job, preserve `runId` and the immutable manifest, creating a new `resumeSessionId`. When changing prompt, model, corpus/index, rubric, or dataset, create a new `runId`. If changing judges to re-score old evidence, create a separate evaluation session referencing the generation evidence and the new judge version.

## 18. Integrating with a Spring AI Pipeline

Assume the application has a `ChatClient` configured with advisors and a RAG pipeline:

~~~java
import org.springframework.ai.chat.client.ChatClient;

public final class SpringAiCaseProcessor {

    private final ChatClient chatClient;

    public SpringAiCaseProcessor(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String generate(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
~~~

This snippet shows a simple generation call. In a real evaluation pipeline, the processor must capture actual retrieved/effective context, tool invocation events, model usage, response metadata, and trace correlation according to your Spring AI version's instrumentation capabilities.

### 18.1. Never Wrap the Entire Pipeline Blindly in One Shared Retry

Semantically unsafe example:

~~~java
retryExecutor.execute(
        attempt -> fullRagAndToolWorkflow.execute(testCase),
        this::isTransient,
        policy);
~~~

If `fullRagAndToolWorkflow` contains a side-effect tool, retrying the entire method can re-execute a committed transaction. If the answer was already saved yet the judge failed, retrying the whole pipeline unnecessarily generates a new answer.

Instead, split by stage:

- Retrieval has its own retry policy if queries are safe.
- Generation has a call retry policy and attempt evidence.
- Tools have policies based on read-only/idempotency/reconciliation.
- Persistence retries idempotently.
- Evaluators retry independently on saved evidence.

### 18.2. When the SDK Already Retries

Check retry configurations in both the model provider SDK and Spring integration. If the SDK retries three times and the runner retries three times, one logical call can become up to nine requests. Record actual request counts when the SDK exposes them, or at least document retry settings at both layers.

## 19. Retries, Resume, and Observability

Every try must link to the same `runId`/`caseId` with its own `attemptId`. Where tracing is supported, give each attempt/call its own span/event and clear correlation ID.

### 19.1. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| `evaluation.retry.count` | Total retries by stage/reason |
| `evaluation.retry.exhausted` | Retry budget exhausted |
| `evaluation.case.resume.count` | Cases resumed from checkpoints |
| `evaluation.case.duplicate_claim` | Claims rejected because an owner already exists |
| `evaluation.case.unknown_outcome` | Operations with undetermined outcomes |
| `evaluation.case.checkpoint.failure` | Failed checkpoint writes |
| `evaluation.case.execution.status` | COMPLETED/ERROR/SKIPPED, etc. |
| `evaluation.evaluator.retry.count` | Independent scoring retries |
| `evaluation.provider.rate_limit` | 429/rate-limit events |
| `evaluation.cost.retry` | Estimated cost incurred from retries |

Use bounded-cardinality tags like stage, provider, error family, and status. Never place high-cardinality `caseId`, raw prompts, user IDs, or trace IDs in metric labels; store those IDs in access-controlled attempt records/evidence stores.

### 19.2. Measuring Latency Properly

Report per-provider-call latency, total attempt duration including backoff, time from first try to accepted outcome, queue/resume wait time, and evaluator duration separately.

Measuring only the final successful model call omits the retry latency the system actually experienced. For streaming, track time-to-first-token separately from total completion duration.

### 19.3. Tokens and Cost of Failed Attempts

Providers may process a request even when the response is lost. When usage is unavailable, record cost as `UNKNOWN`/`ESTIMATED` per policy rather than defaulting to 0. When providers return usage, store it per call attempt and sum generation, tool rounds, and evaluator/judge separately.

### 19.4. Missing Traces Must Also Be Reported Honestly

Sampling can omit traces for some attempts. Store `traceUnavailableReason` or an equivalent field; never invent a trace ID. On resume, a new attempt's trace differs from the old attempt's trace, yet both must link back to the same case and run.

## 20. Reporting Runs After Retries and Resume

A complete report must reflect both final outcomes and retry history:

~~~json
{
  "runId": "support-eval-v5",
  "runStatus": "COMPLETED",
  "resumeSessions": [
    {"sessionId": "initial", "startedAt": "2026-05-18T10:00:00Z"},
    {"sessionId": "resume-1", "startedAt": "2026-05-18T10:25:00Z"}
  ],
  "counts": {
    "selectedCases": 500,
    "completedCases": 485,
    "qualityPass": 440,
    "qualityFail": 30,
    "inconclusive": 15,
    "technicalError": 10,
    "skipped": 5,
    "retryAttempts": 42,
    "resumedCases": 173,
    "unknownOutcomes": 0
  },
  "execution": {
    "manifestRef": "run-manifest-ref",
    "datasetDigestRef": "dataset-digest-ref",
    "retryPolicyVersion": "retry-v2"
  },
  "artifacts": {
    "caseOutcomes": "case-outcomes.jsonl",
    "attemptHistory": "attempt-history.jsonl",
    "retryEvents": "retry-events.jsonl",
    "evaluationGaps": "evaluation-gaps.jsonl"
  }
}
~~~

Numbers are purely illustrative; group totals must match exact definitions of selected, eligible, completed, error, skipped, and unfinished cases. In real systems, assert invariants rather than copying sample numbers.

### 20.1. Invariants to Verify

- Every `attemptId` is unique within the storage scope.
- Every `caseId` belongs to the exact dataset snapshot of `runId`.
- Every case has one current case projection without conflicting accepted attempts.
- A case is never both `SKIPPED` and paired with an accepted generation attempt unless explicitly allowed by schema.
- `retryAttempts` counts retries only, excluding initial attempts and excluding repeated evaluations.
- `resumedCases` counts cases continued from checkpoints, not total re-run cases.
- `COMPLETED` is recorded only after required evidence is durably persisted.
- `UNKNOWN_OUTCOME` cases carry a reconciliation status or are listed explicitly.
- `runStatus=COMPLETED` never implies every quality verdict PASSED.
- Summary and attempt history must reconcile cleanly.

## 21. JUnit: Testing Retries and Resume

The tests below verify policy/planner logic with fake data without calling real providers.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class RetryPolicyTest {

    @Test
    void transientFailureRetriesWhileBudgetRemains() {
        var policy = new RetryPolicy(
                3, Duration.ofMillis(100), Duration.ofSeconds(2));

        var failure = new RetryPolicy.Failure(
                "RATE_LIMIT", true, Duration.ZERO);

        assertTrue(policy.shouldRetry(
                failure, 1, Duration.ofSeconds(10)));
    }

    @Test
    void permanentFailureDoesNotRetry() {
        var policy = new RetryPolicy(
                3, Duration.ofMillis(100), Duration.ofSeconds(2));

        var failure = new RetryPolicy.Failure(
                "INVALID_REQUEST", false, null);

        assertFalse(policy.shouldRetry(
                failure, 1, Duration.ofSeconds(10)));
    }

    @Test
    void exhaustedAttemptsDoNotRetry() {
        var policy = new RetryPolicy(
                3, Duration.ofMillis(100), Duration.ofSeconds(2));

        var failure = new RetryPolicy.Failure(
                "TEMPORARY_UNAVAILABLE", true, null);

        assertFalse(policy.shouldRetry(
                failure, 3, Duration.ofSeconds(10)));
    }

    @Test
    void retryAfterLongerThanDeadlinePreventsRetry() {
        var policy = new RetryPolicy(
                3, Duration.ofMillis(100), Duration.ofSeconds(2));

        var failure = new RetryPolicy.Failure(
                "RATE_LIMIT", true, Duration.ofSeconds(8));

        assertFalse(policy.shouldRetry(
                failure, 1, Duration.ofSeconds(5)));
    }
}
~~~

### 21.1. Testing the Resume Planner

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class ResumePlannerTest {

    private EvaluationCheckpoint.CaseCheckpoint checkpoint(
            String caseId,
            EvaluationCheckpoint.CaseStatus status,
            List<String> evaluationIds) {

        return new EvaluationCheckpoint.CaseCheckpoint(
                "run-1",
                caseId,
                status,
                null,
                1,
                false,
                false,
                null,
                null,
                0,
                evaluationIds,
                Instant.parse("2026-05-18T10:00:00Z"));
    }

    @Test
    void completedCaseWithEvidenceIsNotExecutedAgain() {
        var row = checkpoint(
                "A",
                EvaluationCheckpoint.CaseStatus.COMPLETED,
                List.of("eval-1"));

        var decision = ResumePlanner.plan(List.of(row)).get(0);

        assertEquals(
                ResumePlanner.Action.SKIP_ALREADY_COMPLETED,
                decision.action());
    }

    @Test
    void completedCaseCanResumePendingEvaluation() {
        var row = checkpoint(
                "A",
                EvaluationCheckpoint.CaseStatus.COMPLETED,
                List.of());

        var decision = ResumePlanner.plan(List.of(row)).get(0);

        assertEquals(
                ResumePlanner.Action.RESUME_EVALUATION_ONLY,
                decision.action());
    }

    @Test
    void unknownOutcomeRequiresReconciliation() {
        var row = checkpoint(
                "A",
                EvaluationCheckpoint.CaseStatus.UNKNOWN_OUTCOME,
                List.of());

        var decision = ResumePlanner.plan(List.of(row)).get(0);

        assertEquals(
                ResumePlanner.Action.RECONCILE_UNKNOWN_OUTCOME,
                decision.action());
    }

    @Test
    void retryableErrorWithBudgetIsScheduledAgain() {
        var row = new EvaluationCheckpoint.CaseCheckpoint(
                "run-1",
                "A",
                EvaluationCheckpoint.CaseStatus.ERROR,
                null,
                1,
                true,
                true,
                null,
                null,
                0,
                List.of(),
                Instant.parse("2026-05-18T10:00:00Z"));

        var decision = ResumePlanner.plan(List.of(row)).get(0);

        assertEquals(
                ResumePlanner.Action.RETRY_EXECUTION,
                decision.action());
    }

    @Test
    void notStartedCaseCanBeScheduled() {
        var row = checkpoint(
                "A",
                EvaluationCheckpoint.CaseStatus.NOT_STARTED,
                List.of());

        var decision = ResumePlanner.plan(List.of(row)).get(0);

        assertEquals(
                ResumePlanner.Action.START_FIRST_ATTEMPT,
                decision.action());
    }
}
~~~

`List.getFirst()` was introduced in Java 21. The examples use `get(0)` for Java 17 compatibility. Planner unit tests do not replace integration tests for lease/atomic claims, database crash recovery, and side-effect reconciliation.

## 22. Hands-On Exercise: Simulating an Interrupted Batch and Resuming

**Scenario:** an evaluation run of 200 cases for a RAG and tool-calling chatbot. The runner caps concurrency at 4 in-flight cases. After 90 cases complete, the provider returns 429s for a period; one tool case times out with an unknown outcome; the CI job is terminated.

### Part A — Designing the Retry Policy

1. Classify errors across provider, VectorStore, tools, judges, and persistence.
2. Set `maxTotalAttempts`, backoff, jitter, `Retry-After`, per-call timeouts, and case deadlines.
3. Define provider-wide/run-wide retry budgets and cost limits.
4. Specify which operations are read-only and which have side effects.

**Output:** `retry-policy-v1` and error taxonomy.

### Part B — Saving Attempts and Checkpoints

For each case, save run/case/attempt IDs, stage statuses, answer/context/tool refs, usage, traces, and timestamps. Store accepted outcomes separately from attempt history. Ensure evidence persists before marking a case COMPLETED.

**Output:** readable checkpoints after process termination.

### Part C — Simulating Failures and Retries

- A model call hits 429 and succeeds after backoff.
- A model call hits 400 and does not retry.
- A judge times out while the answer is already saved.
- A read-only tool times out and can retry.
- A side-effect tool times out after committing, requiring reconciliation.
- A transient result-store failure requiring idempotent writes.

**Output:** attempt history with full retry reasons and zero duplicate side effects.

### Part D — Stopping the Runner and Resuming

After several cases finish, terminate the process. Start a new resume session with the same run ID and manifest. Verify digests/configs, load checkpoints, handle stale leases, and enqueue only eligible cases. Cases with accepted evidence skip re-running generation; pending judges re-run only the evaluator.

**Output:** report containing `resumeSessionId`, `resumedCases`, retry counts, and the unknown-outcomes list.

### Part E — Verifying Integrity

Reconcile planned case IDs against case projections and attempt history. Check for duplicate claims, missing evidence, wrong accepted attempts, out-of-policy skips, and exceeded retry budgets. Ensure run status is PARTIAL if any case lacks a terminal outcome.

**Output:** validation report and consistent summary.

### Acceptance Checklist

- [ ] Retries separate transient, permanent, and unknown outcomes.
- [ ] `maxTotalAttempts` has clear semantics including the first try.
- [ ] Backoff is capped, jittered, and honors `Retry-After`.
- [ ] No retries occur after deadlines or budgets expire.
- [ ] Provider semaphores are released before backoff sleep.
- [ ] Evaluator retries do not re-run generation.
- [ ] Side-effect tools enforce idempotency/reconciliation.
- [ ] Each execution attempt has its own ID and append-only history.
- [ ] Checkpoints track by case/attempt rather than just a cursor.
- [ ] Resume verifies manifest, dataset digest, and rubric/config.
- [ ] Completed cases do not re-run generation outside policy.
- [ ] Stale leases use fencing/versions to block stale worker writes.
- [ ] Unknown outcomes are reconciled before replaying.
- [ ] Evidence persists before marking COMPLETED.
- [ ] Summary separates retries, resumes, repeated evaluations, and quality verdicts.
- [ ] Partial runs are never reported as completed.

### Self-Check Questions

1. How does a call retry differ from a case retry and a repeated evaluation?
2. Why should a model answer failing quality never be retried until it PASSes?
3. Which tries does `maxAttempts=3` typically include, and why standardize naming?
4. When a provider returns `Retry-After` of 10 seconds while a case has only 5 seconds left before deadline, how should it be handled?
5. Why should a semaphore never be held during backoff sleep?
6. Does a timeout after sending `refundOrder` prove the transaction never committed?
7. Which retries must share the same idempotency key?
8. Why is cursor checkpointing insufficient for parallel batches?
9. When generation completed yet the judge timed out, which stage should resume re-run?
10. When must a new `runId` be created instead of resuming an old run?
11. Does an expired lease prove the old worker is dead?
12. What scenario does a fencing token prevent?
13. Why is append-only attempt history essential for cost and reliability tracking?
14. If attempt #1 COMPLETED yet attempt #2 timed out, should attempt #2 automatically be chosen simply because it is newest?
15. How should you handle situations where both the provider SDK and application layer configure retries?
16. Why does a COMPLETED run not mean every case PASSED quality?

## 23. Common Mistakes

**Retrying every exception.** Wastes requests, increases cost, or triggers duplicate side effects.

**Retrying FAIL answers to get prettier outputs.** Corrupts evaluation; to measure variance, use repeated evaluation under its own policy.

**Capping retries only per case.** Total requests can explode; enforce provider/run/cost budgets.

**Backoff without jitter.** Multiple workers retry simultaneously and stay throttled.

**Ignoring `Retry-After`.** Sends requests too early and prolongs rate limiting.

**Holding semaphores while sleeping.** Wastes provider slots when no call is running.

**Wrapping an entire RAG/tool workflow in one retry loop.** Can replay side-effect tools or unnecessary generation.

**Assuming timeouts mean the action never executed.** Outcomes may be unknown; reconcile first.

**Saving only `lastCompletedIndex`.** Parallel batches finish out of order, skipping or duplicating cases.

**Overwriting old attempts with new attempts.** Destroys error traces, usage, and audit history.

**Resuming with a new prompt/model/rubric inside the same run.** Mixes results from incompatible manifests.

**Letting two workers claim the same case.** Requires atomic claims, leases, and fencing.

**Marking COMPLETED before persisting evidence.** Resume skips cases that can never be re-scored.

**Counting retries as repeated evaluations or vice versa.** The two measurements serve different goals and denominators.

**Assuming cancel stops the provider request.** Check client timeouts/cancellations and side-effect states.

## 24. Summary

Proper retry and resume management allows Spring AI evaluation runs to recover from 429s, timeouts, tool failures, judge errors, or runner crashes while preserving result integrity.

**Retries** require error classification, attempt caps, backoff/jitter, `Retry-After` compliance, deadlines, and budgets. **Idempotency/reconciliation** protects side-effect tools and resolves ambiguous timeouts. **Per-case/attempt checkpoints** persist progress durably; **append-only history** preserves errors, costs, and evidence; **resuming under the same manifest** executes only missing stages or cases. When generation is already saved yet an evaluator fails, retrying the evaluator over saved evidence is far better than re-running the entire pipeline.

When `runId`, `caseId`, `attemptId`, leases, evidence, and statuses are cleanly managed, teams can resume batches without dropping or silently duplicating cases, while retaining metrics, traces, tokens, latency, and cost for every try. A successfully recovered run must still report quality PASS/FAIL, technical errors, evaluation gaps, and unknown outcomes separately.

### References

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Java — Duration](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Duration.html)
- [Java — ThreadLocalRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)

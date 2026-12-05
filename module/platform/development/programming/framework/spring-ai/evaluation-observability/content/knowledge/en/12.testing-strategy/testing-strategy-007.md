# Setting Deadlines, Budgets, and Reproducibility

Testing a Spring AI application differs from running a pure Java function: an evaluation case may retrieve documents, generate embeddings, call a chat model, invoke tools, and then call another model as a **judge** (*LLM-as-a-judge*). These steps depend on networks, provider quotas, data, and stochastic text generation. Without limits, an evaluation suite can **run past its time window**, **consume more tokens than planned**, or **fail to explain why today's results differ from yesterday's**.

In the **Testing Strategy** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, three aspects must be designed together:

1. **Deadlines:** Specify how long a single call, a single test case, and an entire run are allowed to last.
2. **Budgets:** Cap call counts, tokens, cost, concurrency, and retry wait time to prevent uncontrolled resource consumption.
3. **Reproducibility / replay:** Record versions and input facts in enough detail to re-run, cross-check, and investigate regressions across prompts, models, datasets, and RAG/tool-calling pipelines.

**Deadlines and budgets are operational constraints; they do not prove answer quality by themselves.** A case canceled due to timeout does not mean the answer is wrong. A case scored PASS also does not mean it met latency or cost targets. Therefore, quality results must tie to metrics, traces, and per-case completion statuses.

## 1. Defining Limit Scopes Before Writing Code

Do not use a single `timeout=30s` value for everything. A pipeline typically has the following limit tiers:

| Scope | Governance question | Example | Who enforces? |
|---|---|---|---|
| **Per-attempt** | How long may one request to a provider/tool wait? | Each chat request at most 6 seconds | HTTP client/SDK, scheduler |
| **Per-phase** | How long may a retrieval, tool, or judge step take? | Retrieval at most 3 seconds | Orchestrator or step timeout |
| **Per-case** | How long may one case run, including all attempts, retries, and scoring? | Entire case at most 25 seconds | Evaluation runner |
| **Per-run/batch** | What deadline applies to the whole dataset and queued cases? | Batch must finish before the CI window closes | Job scheduler and run coordinator |
| **Quota/budget** | Maximum requests, tokens, or spend per case/run? | 3 attempts/case and total planned spend cap | Budget ledger and provider quota |
| **Concurrency** | How many model/tool requests may run simultaneously? | At most 4 judge calls | Semaphore, queue, or rate limiter |

Per-attempt limits prevent a single call from hanging forever. Per-case limits prevent **accumulated attempts and backoff** from exceeding a case's budget. Per-run limits prevent hundreds of queued cases from pushing the entire job past its window.

### 1.1. Timeout vs. deadline

- **Timeout** typically caps a single operation over a duration, e.g., an HTTP request must not wait more than 6 seconds.
- **Deadline** is the **end point** of a task. If a case has already spent 18/25 seconds, any subsequent call has at most 7 seconds left (minus overhead).
- **Soft deadline** is a warning point or point where new work stops being accepted proactively.
- **Hard deadline** is a point beyond which continuation is disallowed; in-flight operations should be requested to cancel as supported by the system.

When retries occur, `3 attempts × 6 seconds` even before backoff can easily exceed a 15-second deadline. Pass **remaining time** down into each request instead of only setting a static timeout during bean initialization.

### 1.2. Clocks for measuring duration vs. clocks for logging

To measure elapsed time within the same process, use a **monotonic** clock such as `System.nanoTime()` instead of differences between `Instant.now()`: system wall-clock time can jump due to NTP adjustments or operator edits. Use `Instant`/UTC for **timestamps** in logs, run manifests, schedules, and cross-machine deadlines.

When a deadline must cross multiple services, do not send machine A's `System.nanoTime()` to machine B. Send **remaining timeout** or a shared UTC timestamp and recompute locally with clock-skew margin.

## 2. Time Budgeting Across Evaluation Steps

A RAG case may involve these steps:

```mermaid
flowchart LR
    I["Case input"] --> R["Retriever + vector store"]
    R --> M["Application ChatModel"]
    M --> T{"Tool call?"}
    T -->|Yes| S["Sandbox tool"]
    T -->|No| A["Answer"]
    S --> M
    T -->|Done| A
    A --> J["Judge/evaluator"]
    J --> O["Verdict + traces + metrics"]
```

Set an **overall deadline per case**, then allocate planned budgets per phase. For example, a case that must finish in **30 seconds**:

| Phase | Planned allocation |
|---|---:|
| Retrieval/embedding | 3 seconds |
| Application model | 10 seconds |
| Tool sandbox if needed | 5 seconds |
| Evaluator/judge | 8 seconds |
| Parsing, result persistence, overhead | 4 seconds |
| **Planned total** | **30 seconds** |

This is only a **planning allocation**; it does not mean every phase always takes its exact share or must execute. A case needing no tools can leave unused time; a multi-turn tool case needs its own budget. If the model already took 14 seconds, the runner must recompute remaining time rather than still granting 8 seconds to the judge by default.

### 2.1. Deadlines must be checked at every boundary

A common rule:

```text
remaining_case = case_deadline - monotonic_elapsed
remaining_run  = run_deadline  - monotonic_elapsed_for_run

allowed_for_next_attempt = min(
    configured_attempt_timeout,
    configured_phase_remaining,
    remaining_case,
    remaining_run
)

if allowed_for_next_attempt <= 0:
    stop_and_record_deadline_exceeded()
```

Besides checking **before** a call, verify the deadline **after** the call. If an SDK does not strictly honor the passed timeout, receiving a late response must not silently mark the case as completed on time. That does not mean the answer content is wrong; record the overdue status and keep the raw outcome for investigation per policy.

### 2.2. Cancellation does not automatically terminate provider requests

A `Future.get(timeout)` throwing `TimeoutException` or a reactive operator timing out may terminate only **the caller's wait**. The HTTP connection, streaming request, or provider-side processing may continue. Verify via integration tests:

- Does the HTTP client close/abort the request and release the connection?
- Are already-received incomplete streaming chunks prevented from entering the parser?
- After cancellation, do any tool callbacks or background retries continue running?
- If the provider already received the request, can tokens/costs still be incurred even if the client missed the response?
- Can a side-effecting tool call execute twice after a timeout?

For tools with side effects, use idempotency tokens, permissions, transactions, or confirmation workflows so retries do not double-apply actions. In evaluation, prefer **read-only or synthetic sandbox tools**.

## 3. Retries Consume Both Time and Budget

Retries should apply only to **recoverable failures** and stay bounded:

| Outcome or error | Should retry? | Explanation |
|---|---|---|
| Valid PASS or FAIL from judge | No | Verdict exists; retrying FAIL to hunt for PASS causes bias |
| Schema-invalid JSON / INVALID | Per repair policy, bounded | Never auto-convert to PASS; save raw output |
| HTTP 429 with `Retry-After` | Possibly, if deadline/budget suffice | Honor provider guidance |
| HTTP 500/502/503/504 | Typically bounded retry | Backoff and jitter to avoid retry storms |
| Transient network timeout | Retryable if safe | Unknown how much the provider already processed |
| HTTP 400/422 bad request | Usually no | Repeating the request will not fix the schema |
| HTTP 401/403 | Do not retry blindly | Must fix credentials or permissions |
| Request canceled by user/system | No | Must obey cancellation rather than continuing silently |

**`maxAttempts=3` means three total calls**, consisting of the initial attempt plus up to two retries. Check whether Spring AI/provider SDK retries are already enabled: if both the adapter and runner retry, actual requests can exceed the limit one layer thought it enforced.

### 3.1. Exponential backoff and Retry-After

A hypothetical policy with a 250 ms base delay, multiplier 2, and 2-second cap:

```text
after attempt 1: 250 ms
after attempt 2: 500 ms
after attempt 3: 1_000 ms
after attempt 4+: cap at 2_000 ms
```

In multi-worker environments, add **jitter** to prevent workers from retrying in lockstep. When a provider returns `Retry-After`, the value is usually **seconds** or an **HTTP-date**; parse per provider contract and do not call again earlier than requested. If `Retry-After` exceeds the case/run's remaining time, **defer the case via scheduler** or terminate with an unscored status rather than ignoring the header and retrying immediately.

Example: a case has 4 seconds left while the provider asks to wait 15 seconds. Retrying within 4 seconds violates the wait policy; report `DEFERRED` if the workflow supports a resume queue, or `DEADLINE_EXCEEDED/ERROR` per the chosen state model.

### 3.2. Retries are not free

A timeout after the provider received the request **may** have already consumed input/output tokens. On retry, the second call can charge again. Therefore:

- Check budget **before every attempt**, not just before the case.
- Track `attempt_count`, `retry_wait_ms`, and per-attempt outcomes.
- Distinguish **provider-confirmed**, **estimated**, and **unknown** costs.
- Never assume a timeout has `tokens=0`.
- Cap model/tool/judge calls per case and across the run.

## 4. Budgets for Requests, Tokens, Cost, and Concurrency

An evaluation typically uses **two kinds of models**: an application model generating answers and a judge model scoring them. If each RAG case also calls embeddings or a reranker, include those too.

| Budget type | Unit | Scope example |
|---|---|---|
| Request count | Number of calls | 3 judge attempts/case, 1,000 requests/run |
| Input tokens | Tokens | Prompt + context + tool transcript |
| Output tokens | Tokens | Output token cap for application/judge |
| Estimated cost | USD or system-standard currency | Projected cost per versioned pricing table |
| Inference concurrency | Parallel requests | At most 4 concurrent judge requests |
| Rate limit | Requests/tokens per time window | RPM/TPM specified by provider |
| Queue/storage | Cases, MB of logs/artifacts | Avoid storing unbounded raw responses |
| Time | Attempt, case, phase, run | Deadlines and backoff |

**Internal budgets do not replace provider quotas.** Internal counters keep you under organization limits, while providers may enforce account-wide quotas or per-model caps. When multiple instances share one API key, in-memory per-process limiters are insufficient to enforce total usage.

### 4.1. Estimating cost from tokens

Suppose a model costs **\$0.50 per 1M input tokens** and **\$2.00 per 1M output tokens** (figures are **purely illustrative, not current provider pricing**); a call using 1,200 input tokens and 400 output tokens costs:

```text
input_cost  = 1_200 × 0.50 / 1_000_000 = 0.0006 USD
output_cost =   400 × 2.00 / 1_000_000 = 0.0008 USD
call_cost   = 0.0014 USD
```

A thousand similar calls cost roughly **\$1.40** for illustration, **excluding** judge models, embeddings, retries, third-party tools/APIs, or infrastructure costs. If each case runs twice, real request counts scale accordingly; merging application and judge costs destroys visibility into each component's efficiency.

To avoid floating-point drift, programs can store money in **minor units** (e.g., micro-USD) as integers and round consistently. Version pricing tables and account for cached tokens, reasoning tokens, batch discounts, or provider-specific billing rules. Never infer current pricing from a lesson example.

### 4.2. Reserving budget upfront, reconciling afterward

One safeguard is **reservation**:

1. Before a request, estimate the maximum allowed consumption from expected `inputTokens` and `maxOutputTokens`.
2. On a shared budget ledger, **atomically reserve** those tokens/cost.
3. Call the provider only if reservation succeeds.
4. When the provider returns actual usage, reconcile, record actuals, and optionally refund unused headroom **if reliable data exists**.
5. On timeouts with unknown usage, keep an unreconciled state rather than claiming zero cost occurred.

To keep tests straightforward, the Java example below uses a **conservative policy: reservations are non-refundable**. This may stop a batch slightly earlier than necessary, yet never exceeds the planned budget; production code can build finer-grained accounting for confirmed/estimated/unknown states.

### 4.3. When multiple workers share a budget

If the runner is distributed across machines, Java's `synchronized` **protects only a single JVM**. You need durable reservations via database transactions, atomic counters, or a coordinator service, paired with idempotency keys on `runId + caseId + attemptId`. When a worker restarts, the same attempt must not reserve twice or write two final results.

## 5. Java: Testable Budget Ledger and Deadline Guard

The code below illustrates **SDK-independent orchestration logic** so learners can test deterministically without API keys or real sleeps. In real deployment, a `JudgeClient` adapter calls Spring AI `ChatClient`, while request timeouts must be configured on the corresponding HTTP transport/provider SDK.

### 5.1. Data contracts and budget counter

```java
import java.time.Duration;

enum Verdict {
    PASS, FAIL, INVALID
}

enum RunStatus {
    PASS, FAIL, INVALID, ERROR,
    DEADLINE_EXCEEDED, BUDGET_EXCEEDED
}

record Quote(long reservedTokens, long reservedMicroUsd) {
    Quote {
        if (reservedTokens < 0 || reservedMicroUsd < 0) {
            throw new IllegalArgumentException("Negative reservation");
        }
    }
}

final class BudgetLedger {
    private final long maxTokens;
    private final long maxMicroUsd;
    private long usedTokens;
    private long usedMicroUsd;

    BudgetLedger(long maxTokens, long maxMicroUsd) {
        if (maxTokens < 0 || maxMicroUsd < 0) {
            throw new IllegalArgumentException("Negative budget");
        }
        this.maxTokens = maxTokens;
        this.maxMicroUsd = maxMicroUsd;
    }

    // Synchronized within one JVM only; multi-worker systems need a shared ledger.
    synchronized boolean tryReserve(Quote quote) {
        if (quote.reservedTokens() > maxTokens - usedTokens
                || quote.reservedMicroUsd() > maxMicroUsd - usedMicroUsd) {
            return false;
        }
        usedTokens += quote.reservedTokens();
        usedMicroUsd += quote.reservedMicroUsd();
        return true;
    }

    synchronized long reservedTokens() {
        return usedTokens;
    }

    synchronized long reservedMicroUsd() {
        return usedMicroUsd;
    }
}

record GuardPolicy(
        Duration caseDeadline,
        Duration attemptTimeout,
        Duration retryBackoff,
        int maxAttempts) {
    GuardPolicy {
        if (caseDeadline == null
                || caseDeadline.isZero() || caseDeadline.isNegative()
                || attemptTimeout == null
                || attemptTimeout.isZero() || attemptTimeout.isNegative()
                || retryBackoff == null || retryBackoff.isNegative()
                || maxAttempts < 1) {
            throw new IllegalArgumentException("Invalid guard policy");
        }
    }
}

@FunctionalInterface
interface MonotonicTicker {
    long nanoTime();
}

@FunctionalInterface
interface Waiter {
    void pause(Duration delay);
}

@FunctionalInterface
interface JudgeClient {
    Verdict judge(String caseId, Duration effectiveTimeout);
}

final class TransientJudgeFailure extends RuntimeException {
    private final Duration retryAfter;

    TransientJudgeFailure(String message, Duration retryAfter) {
        super(message);
        this.retryAfter = retryAfter;
    }

    Duration retryAfter() {
        return retryAfter;
    }
}

record RunResult(String caseId, RunStatus status, int attempts) {}
```

The `isZero()` and `isNegative()` checks are Java 17 compatible; `GuardPolicy` requires positive deadline/timeout, non-negative retry backoff, and at least one attempt.

Here `Quote` is not a billed invoice: it is the **quota held upfront** before an attempt. Multiple cases can share one `BudgetLedger`; if the ledger lacks capacity, no request may be sent. Time values in `GuardPolicy` bound a case **relatively**, not as a UTC schedule.

### 5.2. Runner enforcing deadline and reservation before each attempt

```java
import java.time.Duration;
import java.util.Objects;

final class GuardedJudgeRunner {
    private final JudgeClient client;
    private final BudgetLedger budget;
    private final GuardPolicy policy;
    private final MonotonicTicker ticker;
    private final Waiter waiter;

    GuardedJudgeRunner(
            JudgeClient client, BudgetLedger budget,
            GuardPolicy policy, MonotonicTicker ticker, Waiter waiter) {
        this.client = Objects.requireNonNull(client);
        this.budget = Objects.requireNonNull(budget);
        this.policy = Objects.requireNonNull(policy);
        this.ticker = Objects.requireNonNull(ticker);
        this.waiter = Objects.requireNonNull(waiter);
    }

    RunResult run(String caseId, Quote quote) {
        long startedAt = ticker.nanoTime();
        int attempts = 0;

        while (attempts < policy.maxAttempts()) {
            Duration remaining = remaining(startedAt);
            if (remaining.isZero() || remaining.isNegative()) {
                return new RunResult(
                        caseId, RunStatus.DEADLINE_EXCEEDED, attempts);
            }

            if (!budget.tryReserve(quote)) {
                return new RunResult(
                        caseId, RunStatus.BUDGET_EXCEEDED, attempts);
            }

            attempts++;
            Duration requestTimeout = min(
                    remaining, policy.attemptTimeout());
            try {
                Verdict verdict = client.judge(caseId, requestTimeout);

                // Do not consider on-time if response returns too late.
                if (remaining(startedAt).isZero()
                        || remaining(startedAt).isNegative()) {
                    return new RunResult(
                            caseId, RunStatus.DEADLINE_EXCEEDED, attempts);
                }

                if (verdict == null) {
                    return new RunResult(
                            caseId, RunStatus.INVALID, attempts);
                }
                RunStatus status = switch (verdict) {
                    case PASS -> RunStatus.PASS;
                    case FAIL -> RunStatus.FAIL;
                    case INVALID -> RunStatus.INVALID;
                };
                return new RunResult(caseId, status, attempts);

            } catch (TransientJudgeFailure error) {
                if (attempts >= policy.maxAttempts()) {
                    return new RunResult(caseId, RunStatus.ERROR, attempts);
                }

                Duration delay = policy.retryBackoff();
                if (error.retryAfter() != null) {
                    if (error.retryAfter().isNegative()) {
                        return new RunResult(
                                caseId, RunStatus.ERROR, attempts);
                    }
                    delay = max(delay, error.retryAfter());
                }

                // After waiting, time must still remain for the next attempt.
                if (delay.compareTo(remaining(startedAt)) >= 0) {
                    return new RunResult(
                            caseId, RunStatus.DEADLINE_EXCEEDED, attempts);
                }
                waiter.pause(delay);
            }
        }
        throw new IllegalStateException("No attempts remaining");
    }

    private Duration remaining(long startedAt) {
        long elapsed = Math.max(0L, ticker.nanoTime() - startedAt);
        long limit = policy.caseDeadline().toNanos();
        return Duration.ofNanos(Math.max(0L, limit - elapsed));
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }

    private static Duration max(Duration a, Duration b) {
        return a.compareTo(b) >= 0 ? a : b;
    }
}
```

**Scope of the illustration:** The code uses short durations fitting within `Duration.toNanos()` and a single-process monotonic ticker. It **does not cancel requests automatically** if an HTTP client ignores `requestTimeout`, nor does it include a batch overall deadline, jitter, durable reservations, or crash replay. In production, add HTTP transport timeouts/cancellation, schedulers, ERROR statuses with reason codes, and a durable budget ledger. If an exception outside `TransientJudgeFailure` occurs—such as a programming bug or permission failure—a higher runner boundary should classify it as ERROR rather than turning every exception into a transient error.

**Two points to verify closely:** The ledger reserves before an attempt and does not refund on failure, enforcing a **conservative cap** rather than real billing. If `Retry-After` exceeds remaining time, the runner stops instead of retrying early, even if token budget remains.

### 5.3. Testing with a fake clock without real sleeps

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class GuardedJudgeRunnerTest {
    static final class FakeTime
            implements MonotonicTicker, Waiter {
        private long nanos;

        @Override
        public long nanoTime() {
            return nanos;
        }

        @Override
        public void pause(Duration delay) {
            nanos += delay.toNanos();
        }

        void advance(Duration elapsed) {
            nanos += elapsed.toNanos();
        }
    }

    private static GuardPolicy policy() {
        return new GuardPolicy(
                Duration.ofSeconds(9),
                Duration.ofSeconds(4),
                Duration.ofMillis(250),
                3);
    }

    @Test
    void retriesWithRetryAfterAndUsesReservationForEachAttempt() {
        var time = new FakeTime();
        var calls = new AtomicInteger();
        JudgeClient judge = (caseId, timeout) -> {
            if (calls.incrementAndGet() == 1) {
                throw new TransientJudgeFailure(
                        "HTTP_429", Duration.ofSeconds(3));
            }
            assertEquals(Duration.ofSeconds(4), timeout);
            return Verdict.PASS;
        };
        var ledger = new BudgetLedger(1_500, 30_000);

        RunResult result = new GuardedJudgeRunner(
                judge, ledger, policy(), time, time)
                .run("rag-001", new Quote(500, 10_000));

        assertEquals(RunStatus.PASS, result.status());
        assertEquals(2, result.attempts());
        assertEquals(2, calls.get());
        assertEquals(Duration.ofSeconds(3).toNanos(), time.nanoTime());
        assertEquals(1_000, ledger.reservedTokens());
        assertEquals(20_000, ledger.reservedMicroUsd());
    }

    @Test
    void stopsWhenAnotherReservationWouldExceedBudget() {
        var time = new FakeTime();
        var calls = new AtomicInteger();
        JudgeClient judge = (caseId, timeout) -> {
            calls.incrementAndGet();
            throw new TransientJudgeFailure("HTTP_503", null);
        };
        var ledger = new BudgetLedger(700, 20_000);

        RunResult result = new GuardedJudgeRunner(
                judge, ledger, policy(), time, time)
                .run("rag-002", new Quote(500, 10_000));

        assertEquals(RunStatus.BUDGET_EXCEEDED, result.status());
        assertEquals(1, result.attempts());
        assertEquals(1, calls.get());
        assertEquals(500, ledger.reservedTokens());
    }

    @Test
    void doesNotIgnoreRetryAfterWhenDeadlineIsTooShort() {
        var time = new FakeTime();
        var calls = new AtomicInteger();
        JudgeClient judge = (caseId, timeout) -> {
            calls.incrementAndGet();
            throw new TransientJudgeFailure(
                    "HTTP_429", Duration.ofSeconds(8));
        };
        var shortPolicy = new GuardPolicy(
                Duration.ofSeconds(3),
                Duration.ofSeconds(2),
                Duration.ofMillis(250),
                3);

        RunResult result = new GuardedJudgeRunner(
                judge, new BudgetLedger(2_000, 30_000),
                shortPolicy, time, time)
                .run("rag-003", new Quote(500, 10_000));

        assertEquals(RunStatus.DEADLINE_EXCEEDED, result.status());
        assertEquals(1, calls.get());
        assertEquals(0, time.nanoTime()); // Do not wait when futile.
    }

    @Test
    void neverRetriesAValidFail() {
        var calls = new AtomicInteger();
        JudgeClient judge = (id, timeout) -> {
            calls.incrementAndGet();
            return Verdict.FAIL;
        };
        var time = new FakeTime();

        RunResult result = new GuardedJudgeRunner(
                judge, new BudgetLedger(1_000, 20_000),
                policy(), time, time)
                .run("rag-004", new Quote(500, 10_000));

        assertEquals(RunStatus.FAIL, result.status());
        assertEquals(1, calls.get());
    }

    @Test
    void flagsAResponseThatReturnsAfterCaseDeadline() {
        var time = new FakeTime();
        JudgeClient slowJudge = (id, timeout) -> {
            time.advance(Duration.ofSeconds(12));
            return Verdict.PASS;
        };

        RunResult result = new GuardedJudgeRunner(
                slowJudge, new BudgetLedger(1_000, 20_000),
                policy(), time, time)
                .run("rag-005", new Quote(500, 10_000));

        assertEquals(RunStatus.DEADLINE_EXCEEDED, result.status());
        assertEquals(1, result.attempts());
    }
}
```

These tests verify **decision logic inside the runner** using a fake judge and fake clock; they do not call a real model. All token assertions here check **reservations**, not provider-measured usage. Real tests must also verify HTTP timeouts/cancellations, system clocks, and request counts at a fake server to spot retries performed automatically by the SDK.

## 6. Setting Run-Level Budgets and Separating Application from Judge

For a 500-case dataset, establish **two budget tiers**:

| Tier | Policy example |
|---|---|
| **Case budget** | At most 2 application model calls, 2 tool calls, 2 judge attempts; 30-second deadline |
| **Run budget** | Total 500 cases, 10,000,000 reserved tokens, estimated spend cap, and one batch deadline |

Besides a total budget, maintain **per-component budgets**. For example, if the judge hits schema errors and retries repeatedly, it must not exhaust the spend reserved for the application model; if the application model is rate-limited, the runner should not keep calling the judge on an incomplete answer.

```mermaid
flowchart TD
    B["Run budget + global deadline"] --> C["Per-case budget + deadline"]
    C --> R["Retrieval / embedding budget"]
    C --> A["Application model budget"]
    C --> T["Sandbox tool budget"]
    C --> J["Evaluator/judge budget"]
    R --> M["Reserve → execute → record usage"]
    A --> M
    T --> M
    J --> M
    M --> O["Metrics + trace + cost ledger"]
```

### 6.1. Reconciling budget when usage arrives late

A timeout does not prove the provider did not charge. A safe design:

- Record reservations before requests with `runId + caseId + attemptId + component`.
- Record `providerRequestId` when available, send timestamp, and `SENT` status.
- When the response arrives, record confirmed usage and recalculate balance in an auditable ledger.
- When a request is canceled or no response arrives, record `USAGE_UNKNOWN` and keep the estimate; never record 0 without evidence.
- Use idempotency keys or provider-supported dedup mechanisms where appropriate; never assume every provider supports idempotency.
- Once the budget is exhausted, **send no new requests**; keep artifacts from completed cases and mark remaining cases `BUDGET_EXCEEDED` or `SKIPPED_BUDGET` per design.

If you need an **absolute** account-level spending cap, also configure spending caps/quotas on the provider side. Even then, reported pricing and usage may lag; software cost control is usually **best effort** via reservations rather than a micro-USD billing guarantee.

## 7. Reproducibility Encompasses Three Distinct Levels

In LLM systems, "reproducible" must specify its level:

| Level | How it is achieved | What can be claimed |
|---|---|---|
| **Deterministic replay** | Replay identical fixtures, HTTP stubs, scripted models, fake clocks | Application logic reproduces nearly identically |
| **Controlled live rerun** | Pin dataset, corpus, prompt, model/embedding versions if available, sampling, and sandbox tools | Comparable within known noise, with full provenance |
| **Production-like rerun** | Call cloud providers and production-equivalent environments | Observes real behavior, **no guarantee** of identical output/latency |

With cloud models, even with `temperature=0` and `seed` passed (if supported), outputs can still differ due to backends, model aliases, tokenizers, sampling, concurrency, or retrieved data. A difference between two reruns is **not necessarily** a code bug.

### 7.1. What must go into the run manifest

A versioned manifest should include:

```json
{
  "runId": "eval-2026-11-example",
  "runMode": "live-cloud-model",
  "gitCommit": "commit-sha-placeholder",
  "datasetVersion": "policy-eval-v3",
  "datasetSha256": "checksum-placeholder",
  "corpusVersion": "policy-corpus-v2",
  "indexVersion": "pgvector-index-v4",
  "embeddingModelId": "configured-embedding-model",
  "embeddingDimensions": 1536,
  "retrieval": {
    "topK": 5,
    "filterVersion": "active-policy-v2",
    "rerankerVersion": null
  },
  "application": {
    "provider": "configured-provider",
    "modelId": "configured-model-id",
    "modelRevision": null,
    "promptVersion": "rag-prompt-07",
    "promptSha256": "checksum-placeholder",
    "temperature": 0.2,
    "seed": null,
    "maxOutputTokens": 512
  },
  "tools": {
    "schemaVersion": "order-tool-v2",
    "sandboxFixtureVersion": "orders-v1"
  },
  "judge": {
    "modelId": "configured-judge-model",
    "promptVersion": "judge-prompt-04",
    "rubricVersion": "groundedness-v2"
  },
  "limits": {
    "caseDeadlineMs": 30000,
    "attemptTimeoutMs": 7000,
    "maxAttempts": 3,
    "runBudgetVersion": "budget-v2"
  },
  "pricingVersion": "pricing-snapshot-v1",
  "environment": "isolated-test"
}
```

Numbers and version names in the JSON are **structural examples**, not recommended settings. When a provider does not expose an immutable model revision, set `modelRevision=null` and record the alias, run timestamp, and any system fingerprints provided by the vendor; never invent an "exact revision." For datasets, store a checksum of normalized content rather than relying only on a human-entered version string.

### 7.2. Which snapshots must be retained?

| Artifact | Why it is needed |
|---|---|
| Dataset case IDs, questions, labels, reference facts | Know the exact question set tested |
| Corpus chunks, validity metadata, document IDs | Separate retrieval errors from generation errors |
| Prompt template, options, and hash | Know the prompt sent to the model |
| Model/provider ID and revision when available | Spot model changes |
| Embedding model/index/filter/reranker | Reproduce retrieval ordering |
| Tool descriptions/schema and sandbox responses | Reproduce tool decisions and outputs |
| Judge rubric/prompt and output schema | Avoid comparing two different scoring versions |
| Retry policy, timeouts, budget, concurrency | Interpret latency, errors, and cost |
| Raw/normalized outcomes, trace IDs, token usage | Investigate individual cases and fix bugs |

Never store API keys, credentials, or raw personal data in manifests. For prompts/answers or documents with sensitive content, apply redaction, access control, retention policies, and hash/ciphertext linking per data policy. A checksum proves an artifact did not change, yet **does not replace the artifact content** when replay is needed.

## 8. Rerun, Replay, Resume: Three Different Operations

- **Rerun:** Re-execute all cases with a model/pipeline under a defined configuration. On cloud providers, outputs may differ due to variance.
- **Replay:** Replay recorded requests/responses or fixtures to reproduce processing logic without calling real providers. Replay aids debugging but does not evaluate the live model.
- **Resume:** Continue an interrupted run, processing only cases without final results while keeping the exact configuration "frozen" by that run.

### 8.1. Keys identifying a case and an attempt

Example key design:

```text
run_id
case_id
stage = RETRIEVE | GENERATE | TOOL | JUDGE
attempt_no
variant = A | B

unique_attempt_key = (run_id, case_id, stage, attempt_no, variant)
unique_final_result_key = (run_id, case_id, rubric_id, variant)
```

If a worker dies after calling the model but before saving the verdict, another worker may pick up that case. Without idempotency keys, results could be written twice, budgets deducted twice, or two different answers merged into one case. Guard with **atomic claim/lease and unique constraints** in the result store.

### 8.2. State model during batch execution

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Worker claims case
    RUNNING --> COMPLETED: Valid PASS/FAIL/INVALID per run contract
    RUNNING --> RETRY_SCHEDULED: Transient failure with budget left
    RETRY_SCHEDULED --> RUNNING: Scheduled time reached before deadline
    RUNNING --> ERROR: Unrecoverable failure
    RUNNING --> DEADLINE_EXCEEDED: Out of time
    RUNNING --> BUDGET_EXCEEDED: Out of reservation quota
    RUNNING --> CANCELLED: Canceled by user/system
    ERROR --> [*]
    COMPLETED --> [*]
    DEADLINE_EXCEEDED --> [*]
    BUDGET_EXCEEDED --> [*]
    CANCELLED --> [*]
```

A case with contract-violating JSON output can be recorded as `INVALID` as its final outcome (if policy disallows format retries) or retried up to a limit. When reporting metrics, distinguish **quality PASS/FAIL**, **evaluator INVALID**, **operational ERROR**, **SKIPPED**, **DEADLINE_EXCEEDED**, and **BUDGET_EXCEEDED**.

If resuming hours later after changing the model, prompt, index, or rubric, do not silently continue under the **old `runId`**. Close the old run as incomplete and start a new run with a new manifest, or resume only when you can prove the artifacts did not change.

### 8.3. Caching is not proof of real-model rerun

Caching `question → answer` can make tests stable, yet if the model/prompt/index changes without changing the cache key, results still come from the prior version. Cache keys should include configurations that directly affect output, such as:

```text
cache_key = hash(
    normalized_case_input,
    prompt_sha256,
    model_id_and_revision_when_available,
    corpus_and_index_version,
    retrieval_and_tool_config,
    sampling_options,
    evaluator_rubric_version_if_caching_scores
)
```

When measuring **real model latency and cost**, never feed cached results into real request latency distributions without marking cache hit/miss explicitly. Replay and caches are for debugging, not masquerading as live evaluations.

## 9. RAG and Tool Calling: Examples Storing Enough Evidence to Find Regressions

Suppose the **hypothetical** current policy is "exchange within 14 days," the old policy is "30 days," and sandbox order `DH-001` is in transit.

### 9.1. A RAG case

```json
{
  "caseId": "rag-001",
  "question": "How long is the current exchange period?",
  "verifiedFacts": ["Current policy is 14 days"],
  "expectedSourceIds": ["policy-v2"],
  "answerable": true,
  "tags": ["rag", "fact-checking", "groundedness"]
}
```

On rerun, record at least `retrievedSourceIds`, `contextDocumentHashes`, answer, prompt version, embedding/index version, and evaluator status. If the model answers "30 days":

1. Did retrieval return expired `policy-v1`?
2. Are the `active=true` metadata filter and index version right?
3. If retrieval was right, did the prompt actually pass the "14 days" source to the model?
4. If context was right, did the model ignore the source or invent facts?
5. If the model answered right yet the judge scored FAIL, did the rubric/judge change?

These questions can only be answered when the run manifest and traces carry sufficient data.

### 9.2. A tool-calling case

```json
{
  "caseId": "tool-001",
  "question": "Check status of order DH-001",
  "expectedTool": {
    "name": "getOrderStatus",
    "arguments": {"orderId": "DH-001"}
  },
  "sandboxResponse": "In transit",
  "tags": ["tool", "argument-mapping"]
}
```

If the final answer says "In transit" while the trace shows the model called `getOrderStatus("DH-002")`, a coincidentally right answer still fails the workflow. Check **tool name, arguments, call count, and permissions** with deterministic rules; use semantic rubrics for final answer quality. When retrying after timeouts, never re-execute write tools without idempotency guarantees and sandboxing.

### 9.3. Stochastic quality experiments

Hold dataset, model version, prompt/rubric, and corpus constant when comparing a single variable. If both model and retriever changed, conclusions apply only to the **entire pipeline**. When using an LLM judge, also run golden cases to measure false pass/false fail rates; a schema-valid verdict is not automatically domain-accurate.

## 10. Observing Cost and Latency to Detect Degradation Causes

An evaluation run should link **`caseId`** to spans, events, and resource budgets:

```mermaid
sequenceDiagram
    participant R as Run Coordinator
    participant B as Budget Ledger
    participant A as Spring AI Application
    participant V as Vector Store
    participant M as Application Model
    participant T as Sandbox Tool
    participant J as Judge
    R->>B: Reserve budget for case/attempt
    B-->>R: Approved or BUDGET_EXCEEDED
    R->>A: Question + deadline + trace ID
    A->>V: Retrieve
    V-->>A: Source IDs + duration
    A->>M: Prompt + effective timeout
    M-->>A: Answer or tool request
    opt Tool required
      A->>T: Sandbox tool call
      T-->>A: Tool result
      A->>M: Tool result
      M-->>A: Final answer
    end
    A-->>R: Answer + usage + latency
    R->>J: Rubric + evidence + remaining deadline
    J-->>R: Verdict or error + usage
    R->>B: Reconcile confirmed/unknown usage
    R->>R: Persist result and trace
```

### 10.1. Telemetry fields to retain

| Field | Purpose |
|---|---|
| `runId`, `caseId`, `variant`, `attemptId` | Distinguish reruns, retries, and A/B variants |
| `applicationTraceId`, `judgeTraceId` | Trace back to model, retrieval, tools, and judge |
| `datasetVersion`, `promptVersion`, `modelRevision`, `indexVersion` | Explain score shifts across runs |
| `attemptTimeoutMs`, `remainingDeadlineMs` | Check whether requests exceeded deadlines |
| `retryAfterMs`, `backoffMs`, `queueWaitMs` | Isolate latency caused by waiting |
| `reservedTokens`, `actualTokens`, `usageKnown` | Separate reservations from actual usage |
| `reservedCost`, `estimatedCost`, `confirmedCost` | Reconcile planned vs. actual spend |
| `errorKind`, `httpStatus`, `finalStatus` | Separate provider failures from quality failures |
| `retrievedSourceIds`, `toolName`, redacted `toolArguments` | Spot sources or tools causing regressions |
| `retrievalLatencyMs`, `modelLatencyMs`, `judgeLatencyMs` | Analyze bottlenecks |

The example metric names below are **application suggestions**, not guarantees of Spring AI default names:

```text
ai.eval.cases.total{status="PASS"}
ai.eval.cases.total{status="BUDGET_EXCEEDED"}
ai.eval.cases.total{status="DEADLINE_EXCEEDED"}
ai.eval.requests.total{component="judge",result="HTTP_429"}
ai.eval.reserved.tokens
ai.eval.actual.tokens
ai.eval.cost.estimated
ai.eval.case.duration
ai.eval.queue.wait.duration
ai.eval.retry.delay.duration
```

In Micrometer/Prometheus, use low-cardinality labels like `component`, `status`, and `rubricVersion` (if low-cardinality). Never put raw prompts, emails, user IDs, `caseId`, or `traceId` into metric labels. Detailed data belongs in traces/logs/result stores with access controls, redaction, and retention.

### 10.2. Do not mix p95 latency with retry wait time

Specify clearly what is being measured:

- **Model request latency:** duration of a single real request to the provider.
- **Retrieval latency:** duration of querying the vector store/reranker.
- **Queue wait:** time a case waited before being picked up.
- **Backoff wait:** intentional delay during retries.
- **Case end-to-end latency:** from case start to final status (including judge turns if applicable).
- **Run completion time:** total time for the batch to reach final statuses.

A model can have low per-request p95 while the system has high case end-to-end p95 due to queuing or 429s. Looking at a single "latency" metric makes it easy to optimize the wrong component.

## 11. Calculating Coverage and Release Gates Under Limits

Suppose a **120-case** suite finishes with these final statuses (hypothetical figures):

| Status | Cases |
|---|---:|
| PASS | 80 |
| FAIL | 15 |
| INVALID | 5 |
| ERROR | 10 |
| DEADLINE_EXCEEDED | 6 |
| BUDGET_EXCEEDED | 4 |
| **Total** | **120** |

Then:

- Cases with valid verdicts: `80 + 15 = 95`.
- **Valid coverage:** `95 / 120 ≈ 79.17%`.
- **Pass rate on valid verdicts:** `80 / 95 ≈ 84.21%`.
- **PASS across full dataset:** `80 / 120 ≈ 66.67%`.
- **Cases not validly scored:** `25 / 120 ≈ 20.83%`, covering INVALID/ERROR/deadline/budget.

Never simply state "quality reached 84.21% across the dataset" when nearly a fifth of cases lacked valid verdicts. Token-heavy, long, or tool-requiring cases may be dropped by quotas/deadlines more often, creating **selection bias** if you examine only completed cases.

### 11.1. Gate formula requiring sufficient data

```text
total = pass + fail + invalid + error + deadline + budget + skipped
valid = pass + fail

valid_coverage = valid / total                # when total > 0
pass_rate_valid = pass / valid                 # when valid > 0
unscored_rate = (total - valid) / total        # when total > 0

release_allowed =
    total > 0
    AND valid > 0
    AND valid_coverage >= minimum_coverage
    AND pass_rate_valid >= minimum_quality
    AND critical_failures == 0
    AND p95_case_latency <= maximum_latency
    AND estimated_cost <= approved_budget
```

This is a **policy framework**, not universal thresholds for all projects. When `valid=0`, `pass_rate_valid` is **undefined**—never default to 100%. When budget is insufficient, an organization may choose **no decision** and schedule completion of the remaining dataset rather than marking it a quality FAIL.

### 11.2. Comparing two versions when cases are missing

When comparing prompts A/B, analyze at least:

1. **Matched cases:** cases with valid verdicts in both A and B, to inspect improvements and regressions.
2. **All attempted cases:** aggregate coverage and deadline/budget/error/invalid counts per variant.
3. **Subgroup coverage:** did tags `rag`, `tool`, `long-context`, and `factual` experience asymmetric sample loss?
4. **In-scope cost/latency:** per-case cost, end-to-end p95, attempt counts, and retry waits.
5. **Uncertainty:** sample size, variance, appropriate confidence intervals, or follow-up check on holdout.

Never retry a FAIL case multiple times to pick a PASS. To measure model stability, pre-specify the number of scoring trials and report the **full distribution**; repeated trials of the same case are not independent cases for inflating sample size.

## 12. Test Matrix for Deadlines, Budgets, and Reruns

| ID | Scenario | Deterministic expectation |
|---|---|---|
| `TIME-01` | Model responds within deadline | Verdict produced, valid duration |
| `TIME-02` | Fake clock advances past deadline before request | Provider not called, DEADLINE_EXCEEDED |
| `TIME-03` | Provider responds after case deadline | Not marked as completed on time |
| `TIME-04` | Case nearly out of time before judge | Grants only remaining timeout or stops |
| `TIME-05` | Retry-After exceeds remaining deadline | Does not retry early; stops/defers |
| `TIME-06` | Batch deadline expires while cases remain queued | Stops issuing new requests; records incomplete status |
| `BUD-01` | Reservation fits within budget | Provider call permitted |
| `BUD-02` | Second attempt would exceed token cap | Sends no further request |
| `BUD-03` | Cost cap exhausted before judge runs | Judge not called; records budget status |
| `BUD-04` | N workers reserve near threshold concurrently | No race exceeding budget |
| `BUD-05` | Request times out, usage unknown | Never writes confirmed cost = 0 |
| `BUD-06` | Both SDK and runner configure retries | Count real requests to catch exceeding maxAttempts |
| `RERUN-01` | Same fixture, same scripted model | Replay yields identical output and call sequence |
| `RERUN-02` | Prompt hash changes while old cache exists | Cache miss or reports version mismatch |
| `RERUN-03` | Resume with same manifest, case already finished | Does not write final result twice |
| `RERUN-04` | Resume after dataset/index changed | Blocks resume or creates a new run |
| `RERUN-05` | Worker dies after request but before save | Idempotent reservation and final-result dedup |
| `OBS-01` | 429 then PASS | Records attempts=2, retry wait, final PASS |
| `OBS-02` | Deadline/Budget exceeded | Classified separately from FAIL and INVALID |
| `GATE-01` | Low coverage despite high pass_rate_valid | Release gate must not pass automatically |

Unit tests for deadline and budget logic can use fake tickers/fake waiters as in section 5. Contract/integration tests must test real HTTP timeouts, cancellation, `Retry-After`, connection pools, HTTP 429/503, and persistence. Run-level concurrency and resume must be tested on production-like storage/queues, because single-JVM `synchronized` cannot catch distributed bugs.

## 13. Practice Scenario: Building a Bounded Evaluation Run

Suppose a Spring AI RAG system answers policies from a hypothetical corpus, paired with sandbox tool `getOrderStatus`. You have 50 cases, including well-sourced answers, old/new source conflicts, insufficient-evidence questions, and tool-requiring questions.

### Part A — Defining constraints

1. Define attempt timeout, case deadline, and batch deadline as separate settings; do not use one shared timeout.
2. Define max attempts for application model, tool, and judge; prepare 429/503 and `Retry-After` policies.
3. Define token/cost reservations per component and per run, distinguishing estimated from confirmed usage.
4. Set concurrency limits and request/token rates matching the provider or local model.

### Part B — Writing deterministic tests

1. Use `FakeTime` to run pre-request deadline, post-request timeout, and retry-exceeding-remaining-time scenarios.
2. Use `BudgetLedger` to test two workers reserving near the threshold; block exceeding the cap.
3. Fake judge returns HTTP 429 then PASS; verify retry delay, attempt count, and reservations.
4. Fake judge returns valid FAIL; verify runner **does not retry** to hunt for PASS.
5. Trigger timeout with unknown usage; verify cost ledger does not record confirmed cost as 0 without basis.

### Part C — Designing reproducibility

1. Pin dataset and corpus versions; record prompt hash, model ID, embedding/index versions, tool schema, rubric, and budget policy in the manifest.
2. Generate `runId`/`caseId`/`attemptId` and unique constraints for final results.
3. Run first pass, intentionally stop after 30/50 cases, then resume with the manifest intact; verify the 30 completed cases are not re-executed.
4. Modify a prompt or source chunk; verify the system flags a version mismatch or creates a new run.
5. Use replay fixtures to reproduce parser/dispatcher bugs while explicitly noting that replay outcomes are not live-model quality scores.

### Part D — Quality evaluation and observability

1. Run live-model evaluation in a budgeted sandbox, scoring relevance, groundedness, fact checking, and tool accuracy.
2. Persist metrics/traces for retrieval, application model, judge, tools, backoff, queue, and total case duration.
3. Report PASS/FAIL/INVALID/ERROR/DEADLINE_EXCEEDED/BUDGET_EXCEEDED and coverage by tag.
4. Compare prompt A/B baselines on matched cases and investigate regression causes; never mix judge cost into application cost.
5. Enforce a release gate based on **quality, coverage, latency, cost, and critical slices together**.

### Self-check questions

**1.** A case has a 10-second deadline; the first model call takes 7 seconds, backoff is 2 seconds, and fixed attempt timeout is 6 seconds. What should the runner do?  
**Answer:** After waiting, about 1 second remains (excluding overhead). The runner may only attempt within **remaining time** if transport supports it and policy permits; if insufficient to execute safely, stop and report deadline exceeded rather than granting another 6 seconds.

**2.** The judge times out, yet the provider processed the request. Can you refund the full token reservation and record actual cost as 0?  
**Answer:** No basis to do so. The provider may have consumed tokens; record usage as unknown/estimated and reconcile only with authoritative info.

**3.** Rerun with `temperature=0`, same prompt, and same model alias produces a different answer. Is this definitely a bug?  
**Answer:** No. Cloud models, backends, or retrieval may vary; compare manifests, model revisions if available, sources, indexes, and traces. Only deterministic replay with fixtures can expect identical outputs under test contracts.

**4.** A batch has 80 PASS, 15 FAIL, and 25 errored/budget-exhausted cases. Can you announce an 84.21% pass rate?  
**Answer:** You can report **80/95 ≈ 84.21% across 95 valid verdicts**, provided you also report valid coverage **95/120 ≈ 79.17%** and 25 unscored cases. Never present 84.21% as representative of the whole dataset when substantial sample loss occurred.

**5.** Resuming after the RAG index changed while keeping the old `runId`. What is wrong?  
**Answer:** Two halves of the same run used different document sets, making scores incomparable. Pin index/corpus to allow resume, or start a new run with a new manifest.

## 14. Common Implementation Mistakes

| Mistake | Risk | Countermeasure |
|---|---|---|
| Setting only HTTP timeouts | Cases still run too long due to retries/queues | Add per-case and per-run deadlines |
| Using system wall clock for elapsed time | NTP/clock adjustments skew durations | Use monotonic tickers in-process |
| Giving new attempts full fixed timeout near deadline | Violates overall deadline | Pass remaining timeout |
| Assuming canceling a future cancels the provider | Background request keeps running and burning tokens | Test HTTP cancellation and tracking |
| Retrying 429 before `Retry-After` | Overloads provider further, increases errors | Wait properly or defer when short on deadline |
| Retrying judge FAIL until PASS | Artificially inflates quality | Never retry valid verdicts |
| Using arbitrary `double` and unversioned pricing | Accounting drift | Integer minor units and pricing snapshots |
| Capping only case counts without capping attempts/tokens | Retries blow through budget | Reserve before every attempt |
| Using `synchronized` ledger across multiple JVMs | Races and quota overruns | Atomic durable ledger / shared limiter |
| Recording usage=0 on timeouts | Under-reports actual spend | Mark unknown and reconcile |
| Treating a model alias as a fixed revision | Hard to reproduce reruns | Record alias, timestamp, and revision/fingerprint if available |
| Caching without prompt/index versions | Serves stale outputs for new configs | Versioned cache keys |
| Resuming a run after dataset/rubric changed | Mixes incomparable experiments | Block resume or create a new run |
| Reporting pass rate on completed cases only | Hides hard cases dropped by timeout/budget | Report coverage and subgroup missingness |
| Storing API keys or sensitive data in artifacts | Security risk | Secrets, redaction, access policies |

## 15. Takeaways

- **Per-attempt timeouts** keep individual calls from hanging indefinitely; **per-case and per-run deadlines** keep the entire process—including queues, backoff, and retries—within bounds.
- Measure elapsed time with a **monotonic clock** in-process; use UTC for timestamps and cross-machine coordination. **Cancellation** must be verified at the HTTP client and on side-effecting tools.
- Budgets must cover **attempts, tokens, cost, concurrency, rate limits, and time**. Reserve before requests, record actual/estimated/unknown usage, and prevent retry storms.
- Never retry a **valid FAIL** verdict to hunt for PASS. HTTP 429/5xx, timeouts, and INVALID outputs require distinct handling policies.
- **Deterministic replay** reproduces code with fixtures; **live reruns** compare real models under controlled conditions without guaranteeing identical outputs.
- A **run manifest** must record dataset/corpus, prompts, models, embeddings/indexes, tool schemas, judge rubrics, sampling, budgets, code commits, and checksums alongside trace provenance.
- **Rerun, replay, and resume** serve different purposes; resume requires idempotency, unique keys, and never mixing different versions within a single run.
- Spring AI reports must preserve **PASS/FAIL/INVALID/ERROR/DEADLINE_EXCEEDED/BUDGET_EXCEEDED, valid coverage, latency, and cost**. A high pass rate with low coverage is insufficient grounds to conclude quality.

Setting deadlines, budgets, and reproducibility consistently ensures evaluations not only **run within allowed bounds** but also **remain explainable and verifiable**. With complete manifests, result stores, metrics, and traces, engineering teams can separate evaluator operational failures from drops in relevance/factuality or broken RAG/tool-calling flows when evolving prompts, models, and pipelines.

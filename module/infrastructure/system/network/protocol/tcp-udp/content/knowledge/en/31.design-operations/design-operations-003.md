# Budgeting Timeouts, Retries, Backoff, and Load Limits

A network service can experience timeouts when a peer is slow, packets are dropped, queues fill up, or a dependency is overloaded. Retries can help recover from transient failures, but unbounded retries usually make overload worse. If many clients retry immediately at once, request volume surges right when the service is least able to cope.

Sound operational design coordinates four mechanisms:

- **Timeouts and deadlines:** bound the time a single operation or an entire request is allowed to spend.
- **Retries and backoff:** conditionally retry after transient errors, with finite attempts and bounded wait times.
- **Jitter and retry budgets:** spread out retry timing and cap total retry traffic.
- **Load limits:** cap concurrency, request rate, queue size, and payload volume to protect resources.

Within the `NETWORK_PROTOCOL_TCP_UDP` module, this lesson connects TCP/UDP behavior to fault-tolerant client/server design. After this lesson, you will be able to budget end-to-end time, distinguish timeouts across stages, identify operations that are safe to retry, calculate backoff with jitter, enforce load limits, and diagnose when retries are amplifying an incident.

## 1. Timeouts, Deadlines, and Actual Request Duration

A **timeout** is a time limit for a specific operation. A **deadline** is the absolute point in time by which a request must complete. An end-to-end request typically passes through multiple steps:

~~~text
Client
  |
  +-- wait for slot in connection pool
  |
  +-- DNS lookup
  |
  +-- TCP connect
  |
  +-- TLS handshake
  |
  +-- send request
  |
  +-- wait for response / read data
  |
  v
Service A
  |
  +-- call Service B
  |      |
  |      +-- queue -> connect -> process -> response
  |
  +-- query database
  |
  v
Response back to client
~~~

If each step is given a long independent timeout, total elapsed time can far exceed user expectations. An end-to-end deadline ensures all steps share a single time budget.

For example, the client gives a request at most 2 seconds. If Service A already spent 700 ms before calling Service B, Service B only has about 1.3 seconds left, minus the time needed for A to process and send the response. Do not start a new dependency call with a fresh 2-second timeout as if the request had just begun.

### Deadline Propagation

When one service calls another, pass the deadline or remaining time via internal protocol context or headers. The receiving service computes:

~~~text
remaining_budget = propagated_deadline - current_time
~~~

The timeout of the next operation must be less than or equal to the remaining budget. Reserve time for post-dependency processing, response serialization, and returning the response to the caller.

If the protocol cannot carry an absolute deadline, pass the remaining timeout. When using relative timeouts, subtract time spent between hops; if each hop resets the full timeout, total request duration can still grow unboundedly.

## 2. Distinguish Different Timeout Types

Not all timeouts mean the same thing:

| Timeout type | What does it bound? | Example problem |
|---|---|---|
| Queue/pool wait timeout | Time waiting for a slot or connection | Pool exhausted, concurrency too high |
| DNS timeout | Time for name resolution | Slow or unresponsive resolver |
| Connect timeout | Time to establish a TCP connection | Route, firewall, unresponsive peer |
| TLS handshake timeout | Time for TLS negotiation | Slow peer, certificate or middlebox issue |
| Write timeout | Time to write request into socket | Full send buffer, peer not reading |
| Read/idle timeout | Time waiting for next data chunk | Slow server processing or stalled stream |
| Overall request deadline | Total end-to-end duration | Request breaches SLO or caller deadline |

Some HTTP libraries separate connect timeout and read timeout. Read timeout is often the maximum wait between successive data reads, not necessarily a cap on total time to read the entire response. If the server drips bytes slowly but steadily, total duration can exceed the expected read timeout.

Likewise, socket timeouts typically bound individual blocking operations; multiple sequential `recv()` calls can stretch total time past a single timeout. To enforce an overall deadline, the application must compute remaining time using a monotonic clock before each operation.

### Use a Monotonic Clock

To measure deadlines inside a process, use a monotonic clock such as `time.monotonic()` in Python. This clock does not jump when system time is resynchronized or adjusted by an administrator. Do not use wall-clock time such as `datetime.now()` to measure elapsed wait intervals.

~~~python
import time

deadline = time.monotonic() + 2.0

def remaining_seconds():
    return max(0.0, deadline - time.monotonic())

budget = remaining_seconds()
if budget <= 0:
    raise TimeoutError("Request deadline exceeded")
~~~

## 3. Budgeting End-to-End Timeouts

Start from the application's SLO or requirement, then allocate the budget across steps. For example, a request that must complete within 1.5 seconds:

| Stage | Illustrative budget |
|---|---:|
| Admission / connection pool wait | 100 ms |
| DNS, connect, and TLS | 250 ms |
| First backend call | 450 ms |
| Backoff if eligible for retry | 100 ms |
| Subsequent backend call | 400 ms |
| Processing and sending response | 200 ms |
| **Total** | **1.5 seconds** |

This is only an allocation example. Not every request has room for two attempts; if an earlier step takes longer, downstream budgets must shrink to fit the remaining deadline. Another design might give the entire 700 ms to a single backend call with no retries.

Principles:

1. Set an overall request deadline at the entry point.
2. Allocate stage timeouts based on real latency measurements.
3. Propagate the deadline or remaining budget to dependencies.
4. Reserve time for processing and sending the response after the dependency returns.
5. Do not start a retry if backoff plus the next attempt would exceed the deadline.
6. Cancel or stop waiting when the deadline expires; propagate cancellation if supported by the protocol.

Too-short timeouts cause false errors during normal latency fluctuations. Too-long timeouts hold connections, threads, memory, and queues longer, making recovery harder when peers slow down. Use latency histograms, percentiles, SLOs, and network conditions to choose values—never base them on a single ping.

## 4. TCP Timeouts Are Not Application Timeouts

TCP has its own retransmission mechanism. When a segment is not ACKed, the TCP stack can retransmit according to its retransmission timeout (RTO), adjusting wait times and congestion control algorithmically. Applications do not directly control individual TCP retransmissions through request retry logic.

There are two distinct timing layers:

- **TCP retransmission:** recovers lost segments within an existing TCP connection.
- **Application timeout/retry:** decides a business request has waited too long and whether to resend the operation.

A request may still be undergoing TCP retransmission when the application deadline expires. Closing the socket or canceling the task on the client does not guarantee the server stopped processing the request. The server may have already received and executed the side effect, while the response was lost in transit.

Consequently, a client timeout creates an **indeterminate outcome**: the operation may never have reached the server, may have arrived without being processed, or may have completed while the response failed to return in time. Never assume "timeout means the server did nothing."

## 5. When Should You Retry?

Retries are appropriate only when the failure is likely transient and the operation can be safely re-executed.

Cases commonly considered for retry:

- Connection reset or temporary inability to establish a connection.
- Timeouts caused by transient network or dependency slowdowns, if the request still has deadline remaining.
- HTTP 429 when the server allows retries and provides a wait directive.
- HTTP 502, 503, or 504 in certain gateway/service architectures.
- Specific database or message broker errors documented as transient.

Cases that generally should not be retried automatically:

- Invalid input data or validation failures.
- Missing permissions, failed authentication, or invalid tokens.
- Permanent configuration errors, invalid hostnames, or ports with no listener.
- Requests exceeding size limits or policies.
- Deterministic business failures such as an ineligible account.

Do not classify errors solely by generic exception names. Identify whether the failure happened during DNS, connect, TLS, write, read, or business response; the same `TimeoutError` can carry different meanings depending on where it occurred.

### Retries Must Respect the Deadline

If a request only has 80 ms left but planned backoff is 200 ms, do not sleep and retry. A retry makes sense only when enough time remains for both the backoff and an attempt with a realistic chance of finishing.

### Do Not Retry Every HTTP Error

| Outcome | Common handling |
|---|---|
| 400 Bad Request | Fix the request; do not retry as-is |
| 401 Unauthorized | Refresh credentials if the flow supports it, then retry with limits |
| 403 Forbidden | Do not keep retrying |
| 404 Not Found | Usually do not retry, unless the resource can appear under eventual consistency |
| 408 Request Timeout | May retry if the operation is safe and deadline remains |
| 429 Too Many Requests | Respect `Retry-After` and the retry budget |
| 500 Internal Server Error | Retry only if the operation is known to be safe and the error can be transient |
| 502/503/504 | May retry with backoff, attempt caps, and deadline checks |

Exact policies depend on the API and service contract. For instance, a 500 may be a permanent programming bug; a 404 may be temporary in an eventually consistent system. Rely on endpoint semantics rather than status codes alone.

## 6. Idempotency and Duplicate Execution Risk

An **idempotent** operation can be repeated without changing the final business outcome beyond the first execution. For example, reading data is usually idempotent; setting a resource to a specific state via PUT can be idempotent if the API is designed properly.

A **non-idempotent** operation can create additional side effects on each invocation. For example, a POST that creates an order or transfers money may create two transactions if the client retries after the first response is lost.

### Indeterminate Outcome Example

~~~text
Client                         Server
  |                              |
  |------ POST /orders --------->|
  |                              | creates order #123
  |<---- response lost ----------X
  |                              |
  | timeout                      |
  |                              |
  |------ POST /orders --------->|  retry
  |                              | creates order #124
  |<--------- 201 Created -------|
~~~

The client received only one response, yet the server may have created two orders.

### Idempotency Key

For non-idempotent operations that require retries, the API can support an idempotency key:

1. Client generates a unique key for a single business intent.
2. Every retry of that intent reuses the same key.
3. Server stores the key alongside processing state and result.
4. Upon receiving a key that already completed, the server returns the stored result instead of re-executing the side effect.
5. The key is retained long enough relative to the retry window and business requirements.

The key must be scoped appropriately to the caller and request payload. The server must handle two concurrent requests carrying the same key atomically; otherwise, near-simultaneous arrivals can still produce duplicate side effects.

An idempotency key does not provide system-wide absolute "exactly once." It is a deduplication mechanism with an explicit scope and retention window. External side effects, such as sending emails or calling another payment provider, also need idempotency or outbox/deduplication at their respective layers.

## 7. Exponential Backoff

Immediate retries cause many clients to generate fresh load together. Exponential backoff increases the wait duration after each failure:

~~~text
delay_n = min(max_delay, base_delay × 2^(n - 1))
~~~

For example, `base_delay = 100 ms`, `max_delay = 2 s`:

| Wait before retry | Delay without jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 onward | 2,000 ms |

Backoff slows retry rates during sustained errors. However, if all clients follow the same fixed schedule, they can wake up and retry in lockstep, creating a **thundering herd**.

## 8. Jitter Spreads Out Retry Timing

Jitter adds randomness to the wait duration. A common approach is full jitter:

~~~text
cap_n = min(max_delay, base_delay × 2^(n - 1))
delay = random(0, cap_n)
~~~

For example, if the third wait has a 400 ms cap, each client picks a random delay between 0 and 400 ms. Clients no longer resend in lockstep at the same timestamp.

Common variants:

- **Equal jitter:** combines a fixed portion with a random portion within the interval.
- **Decorrelated jitter:** computes the next delay based on the previous delay and a random bound, avoiding synchronized retry waves.

Choose one consistent algorithm and enforce an explicit cap. Jitter does not replace attempt limits or retry budgets.

### Respect `Retry-After`

A server may return `Retry-After` in HTTP 429 or 503 responses. The header can be a number of seconds or an HTTP-date. Clients should:

- Parse the format accurately.
- Never retry earlier than the server requested.
- Check whether that wait fits within the client's deadline and policy.
- If the wait exceeds the deadline, return an error to the caller instead of sleeping past the deadline.
- Still enforce load limits and retry budgets after waiting.

Never ignore `Retry-After` and keep retrying with shorter delays.

## 9. Attempt Caps and Retry Budgets

A retry policy must impose finite limits:

- `max_attempts`, including the initial attempt.
- `max_elapsed_time` or overall deadline.
- `max_backoff` so wait times do not grow indefinitely.
- Retry only errors classified as transient.
- Retry only operations with safe semantics or an idempotency key.

For example, a maximum of 3 attempts means one initial call and at most two retries. Do not label it "3 retries" if the actual configuration only allows 3 total attempts; variable names must be unambiguous to prevent misconfiguration.

### Retry Budget

A retry budget limits the ratio or count of retry requests relative to original requests over a time window. For example, a service allows retries up to 5% of original requests in a measurement window. Once the budget is exhausted, the client fails fast rather than adding load.

Retry budgets can be implemented via:

- A dedicated token bucket for retries.
- Retry-to-total-request ratio.
- Per-process, per-tenant, or per-service retry caps.
- Per-dependency retry caps so one failing backend does not starve retries for other dependencies.

Budgets must be observable via metrics. A sudden jump in retry rate may signal an incident or overly aggressive timeouts.

## 10. Avoid Multi-Layer Retry Amplification

If multiple layers retry independently, downstream call volume can multiply:

~~~text
API gateway: 3 attempts
  -> Service A: 3 attempts per gateway call
      -> Service B: 3 attempts per A call

Total calls Service B may receive: 3 × 3 × 3 = 27
~~~

A minor backend glitch can generate 27× the work per original request. With many concurrent clients, amplification grows even worse.

Design principles:

1. Pick one layer to own retries for a given dependency call.
2. Other layers propagate errors and deadlines rather than blindly retrying.
3. If multiple layers must retry, compute total combined attempts and share a single deadline.
4. Include request/correlation ID and attempt number in logs.
5. Track original requests against actual downstream call counts.

## 11. Circuit Breaker

A circuit breaker stops clients from continuously calling a failing dependency:

~~~text
             errors exceed threshold
       +-------------------------+
       |                         v
   +--------+                +--------+
   | CLOSED |                |  OPEN  |
   +--------+                +--------+
       ^                         |
       |                         | cooldown elapsed
       |                         v
       |                    +-----------+
       +---- probe succeeds | HALF-OPEN |
                            +-----------+
                                  |
                                  +-- probe fails -> OPEN
~~~

- **Closed:** requests are allowed through; the breaker monitors failures.
- **Open:** fails fast or routes to a fallback during the cooldown period.
- **Half-open:** permits a limited number of probes to check whether the dependency has recovered.

Circuit breakers reduce wasted requests, free client resources, and give backends room to recover. They do not replace retries, timeouts, or load limits; all of them must work together.

Do not trip a breaker on a single isolated error under low traffic or on business validation errors. Use measurement windows, minimum sample thresholds, and proper error classification. Succeeding in half-open closes the breaker; failing reopens it for a controlled cooldown.

## 12. Load Limits: Concurrency, Rate, and Queues

Three commonly confused limit types:

- **Concurrency limit:** number of requests executing simultaneously.
- **Rate limit:** number of requests or volume of data allowed per unit of time.
- **Queue limit:** number of requests or bytes allowed to wait before processing.

For example, a service might allow at most 100 running requests, at most 500 requests/second, and a wait queue of at most 200 requests. These three numbers protect resources in different ways.

### Concurrency Limits

Limit concurrency using semaphores or connection pools. When all slots are full:

- Wait in a bounded queue with a short timeout.
- Or reject early with an appropriate overload error.
- Never create unbounded queues.

Queue wait time must count against the end-to-end deadline. If a request spends nearly its entire deadline waiting in a queue before execution even begins, it has no chance to succeed.

### Rate Limiting with Token Buckets

A token bucket allows a sustained average rate plus bounded bursts:

- Tokens are added at a steady rate.
- Bucket capacity bounds burst size.
- Each request consumes tokens per policy.
- If tokens are unavailable, the request waits briefly within bounds or is rejected.

Rate limits can be scoped by IP, user, tenant, API key, or dependency. Global limits protect the service; per-tenant limits prevent one customer from starving others.

### Bounded Queues and Backpressure

Queues must be bounded by item count, bytes, or wait time. When full, the system should reject, shed load, or signal backpressure rather than accumulating unbounded data in memory.

In streams or pipelines, backpressure signals the producer to slow down. In HTTP request/response, returning 429 or 503 with `Retry-After` may be appropriate. Clients must respect these signals and refrain from immediate retries.

## 13. Size and Resource Limits

Load limits are about more than QPS:

| Resource | Limits that may be needed |
|---|---|
| Request body | Maximum byte size |
| Response body | Memory cap or streaming |
| Headers | Total header size and header count |
| Connections | Concurrent connections and idle timeout |
| Connection pool | Max connections and slot wait timeout |
| Workers/threads | Concurrent tasks |
| Queues | Item count, bytes, and wait time |
| UDP receive buffer | Capacity matched to arrival rate and processing speed |
| Retries | Attempts, deadline, retry budget |
| Dependencies | Per-backend concurrency and rate limits |

A single huge request can consume heavy CPU and memory even at low QPS. Therefore, rate limits should be paired with size and concurrency limits. For UDP, applications must bound datagram sizes, the number of messages undergoing reassembly, and total memory per peer.

## 14. TCP and UDP in Retry Policies

### TCP

TCP ensures ordered byte-stream delivery within a connection as long as the connection remains recoverable. TCP retransmissions recover lost segments; the application usually does not resend individual bytes. However, TCP does not know whether a business request was committed by the server.

On connect timeout or connection reset:

- If the request has not been sent, reconnecting may be safe if the error is transient and deadline remains.
- If part or all of the request was sent, the business outcome may be indeterminate.
- If the operation has side effects, an idempotency key or deduplication mechanism is required before retrying.
- Do not open unbounded new connections when the backend is overloaded; use connection pools, concurrency limits, and circuit breakers.

### UDP

UDP has no built-in handshake, ACK, retransmission, or congestion control in the base protocol. A UDP application seeking reliability must design:

- Message IDs or sequence numbers.
- ACKs/responses and timeouts.
- Finite retries, backoff, and jitter.
- Deduplication to discard duplicate messages.
- Bounded reassembly if messages span multiple datagrams.
- Congestion control/pacing to avoid overwhelming the network.

Do not immediately resend a datagram simply because no response arrived. The response may be delayed, filtered, or the server may not be designed to reply to every datagram. If retries create duplicates, the server must recognize the request ID and avoid executing side effects twice.

## 15. Example: Deadline-Aware Retry Policy

The Python example below illustrates a general policy. The `operation(timeout=...)` function must genuinely enforce the timeout across **one entire attempt** in the underlying library or protocol. Not every HTTP client interprets a single timeout parameter this way; an appropriate adapter is needed.

~~~python
import random
import time


class PermanentError(Exception):
    pass


class TransientError(Exception):
    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


def call_with_retry(
    operation,
    *,
    total_budget_s=1.5,
    max_attempts=3,
    attempt_timeout_s=0.35,
    base_delay_s=0.05,
    max_delay_s=0.20,
):
    deadline = time.monotonic() + total_budget_s

    for attempt in range(1, max_attempts + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Overall deadline exceeded")

        timeout = min(attempt_timeout_s, remaining)
        try:
            # operation must enforce timeout across the entire attempt.
            return operation(timeout=timeout)
        except PermanentError:
            raise
        except (TransientError, TimeoutError) as exc:
            if attempt == max_attempts:
                raise

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Overall deadline exceeded") from exc

            cap = min(
                max_delay_s,
                base_delay_s * (2 ** (attempt - 1)),
            )
            delay = random.uniform(0.0, cap)  # full jitter

            retry_after = getattr(exc, "retry_after", None)
            if retry_after is not None:
                delay = max(delay, retry_after)

            if delay >= remaining:
                raise TimeoutError(
                    "Insufficient deadline budget for another attempt"
                ) from exc

            time.sleep(delay)

    raise RuntimeError("Unreachable")
~~~

Characteristics of this policy:

- `max_attempts=3` means up to three total calls, including the initial attempt.
- The deadline is tracked with a monotonic clock.
- Each attempt receives a timeout no larger than the remaining budget.
- Backoff grows exponentially with full jitter.
- `Retry-After` is respected as a minimum wait duration.
- No new attempt begins if waiting would exceed the deadline.
- Errors classified as permanent are never retried.

In production, add retry budgets, metrics, cancellation, and concrete exception classification. If `operation()` only bounds connect timeout without bounding read/total time, this wrapper alone does not guarantee the actual deadline.

## 16. Choosing Timeout and Retry Values from Data

Do not copy timeouts from another service. Examine the latency distribution of the actual dependency:

1. Measure p50, p90, p95, p99, and timeout rates under normal load.
2. Break down latency into connect, TLS, queue wait, backend processing, and response.
3. Determine the end-to-end request SLO.
4. Allocate budget to each dependency according to criticality and hop count.
5. Run trials with bounded timeouts, watching false timeouts and resource occupancy.
6. Adjust by network region, client type, and workload where real differences exist.

For instance, if a dependency's normal p99 is 180 ms, setting a 50 ms timeout will trigger many false timeouts. Yet setting 10 seconds for a request with a 1-second SLO also makes no sense. Timeouts should reflect the latency distribution, acceptable variance, and caller deadline.

### Never Use Retries to Mask Persistent Failures

If a dependency consistently runs slower than the deadline, retries only increase load. Locate the bottleneck and adjust capacity, queues, queries, connection pools, or overload handling. Retries are for transient glitches, not a substitute for fixing operational issues.

## 17. Observing Timeouts and Retries

Logs and metrics must answer:

- At which stage did the request time out?
- What were the initial deadline and remaining budget at each dependency?
- How many attempts occurred for one original request?
- Which errors were retried, and why?
- What retry delay was chosen; was `Retry-After` present?
- How much retry budget remains?
- How are queue wait, in-flight requests, and pool utilization changing?
- Is the circuit breaker closed, open, or half-open?
- How many requests were rejected by rate/concurrency/queue limits?

Suggested metrics:

| Metric | Used to detect |
|---|---|
| Request latency histogram | Tail latency and SLOs |
| Timeout count by stage | DNS/connect/read/backend bottlenecks |
| Retry attempts/request | Retry amplification |
| Retry budget remaining | Retry budget consumption |
| Queue depth and queue wait | Pre-processing congestion |
| In-flight requests | Saturation/concurrency |
| Rate-limit rejects | Clients exceeding policy |
| Circuit breaker state | Dependency currently isolated |
| TCP retransmissions/resets | Transport issues |
| UDP loss/timeouts | Dropped datagrams or missing responses |

Attach correlation IDs and attempt numbers to logs. Avoid logging payloads, tokens, or sensitive data just to debug retries. Do not assign a single unique request ID per attempt if you need to correlate all attempts of one logical intent; maintain separate logical operation IDs and attempt IDs.

## 18. Testing Failure and Overload in the Lab

A test suite can validate the policy:

1. Stand up a test server responding normally with steady latency.
2. Add a slow-response mode exceeding connect/read timeouts.
3. Inject controlled transient errors, such as returning 503 for a fraction of requests.
4. Ramp concurrent load up to the concurrency limit.
5. Observe attempts, backoff, queue wait, deadlines, and circuit breaker state.
6. Verify requests never exceed the overall deadline.
7. Verify the retry budget prevents unbounded retry growth.
8. Verify non-idempotent requests are not executed twice when responses are lost.
9. Stop the test if it affects systems outside the lab.

In the lab, `tc netem` can add delay or loss to traffic, keeping in mind that qdiscs attach to egress on the configured interface. To simulate both directions, configure both sides. Never use `tc` to inject loss on production interfaces.

### Scenarios to Test

| Scenario | Expected outcome |
|---|---|
| Backend returns 503 once then recovers | Finite retry with backoff/jitter succeeds if deadline remains |
| Backend continuously times out | Attempts/deadline exhausted, breaker may open, no infinite retries |
| Client receives 429 with `Retry-After` | Does not retry before the requested interval |
| Queue full | Explicit reject/backpressure, memory does not grow unboundedly |
| Resource-creating POST loses response | Retry with same idempotency key does not create a second resource |
| UDP response lost | Retry with request ID, server deduplicates |
| Many clients fail simultaneously | Jitter and retry budget dampen synchronized retry waves |

## 19. Common Misconceptions

- **A timeout does not prove the operation was not executed.** The server may have committed while the response was lost.
- **TCP retransmission is not application retry.** TCP recovers segments; the application decides whether to resend a business request.
- **Socket timeouts are not always overall deadlines.** Many APIs bound individual blocking operations or idle intervals between reads.
- **Immediate retries can amplify outages.** Use backoff, jitter, finite attempts, and retry budgets.
- **Retries are only safe when operations are idempotent or deduplicated.** Side-effecting POSTs need idempotency keys where supported.
- **Max attempts is not max retries.** State explicitly whether the count includes the first call.
- **Independent retries at each layer can multiply downstream calls.** Designate one retry owner or budget total attempts.
- **`Retry-After` is a signal that must be respected.** Do not retry before the server-specified wait elapses.
- **Circuit breakers do not replace timeouts and load limits.** They stop calling failing dependencies, but still require deadlines and concurrency bounds.
- **Rate limits, concurrency limits, and queue limits are three distinct mechanisms.** Apply the right mechanism for the resource being protected.
- **Unbounded queues do not absorb infinite overload.** They merely convert overload into latency and memory pressure.
- **UDP does not automatically retransmit or perform congestion control.** Applications must design reliability and pacing when needed.

## Self-Check

1. How does an end-to-end deadline differ from a connect timeout?
2. Why must a monotonic clock be used to compute remaining budget?
3. A client times out after sending a POST to create an order. Why can an immediate retry create a duplicate order?
4. How do exponential backoff and full jitter work together?
5. What does `max_attempts=3` typically mean for total call count?
6. Why can retries at the gateway, Service A, and Service B cause the backend to receive 27 calls?
7. What are the states of a circuit breaker, and what is the purpose of half-open?
8. How does a concurrency limit differ from a rate limit and a queue limit?
9. Does TCP retransmission guarantee a business request was not executed twice?
10. What mechanisms must a UDP application add to support safe retries?

**Answer Hints:** (1) A deadline caps total request time across all steps; connect timeout caps only TCP connection setup. (2) Monotonic clocks do not jump on system clock adjustments, making elapsed-time tracking reliable. (3) The server may have created the order while the response was lost; retrying POST can create a second order. (4) Exponential backoff increases the cap per attempt; full jitter picks a random delay from 0 to the cap to spread out clients. (5) Three total calls: the initial call plus at most two retries. (6) Each layer can invoke the next up to three times, yielding 3 × 3 × 3 = 27. (7) Closed, open, and half-open; half-open lets limited probes check for recovery. (8) Concurrency caps active requests; rate caps requests per unit time; queue limits waiting requests. (9) No; TCP only recovers bytes within a connection, whereas the server may have committed a side effect before the response was lost. (10) Request IDs, ACKs/responses, timeouts, finite retries, backoff/jitter, deduplication, and congestion control/pacing.

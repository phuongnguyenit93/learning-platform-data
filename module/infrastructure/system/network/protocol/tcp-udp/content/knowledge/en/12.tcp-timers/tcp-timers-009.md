# End-to-End Request Deadlines and Retry Budgets

A network request can traverse many steps: waiting for a socket in a connection pool, resolving a domain name, opening a TCP connection, performing a TLS handshake, sending data, waiting for a response, and reading the body. Each step can take time or stall. If you only configure individual timeouts for each read or each connection attempt, total request duration can grow far beyond what users or callers tolerate.

Therefore, applications need to manage **end-to-end request deadlines** and **retry budgets**. A deadline bounds the time from when a request starts until a result must be returned or work canceled. A retry budget limits how many attempts and how much time may be spent retrying within the remaining time. Together, these two mechanisms keep service responses bounded, prevent holding resources indefinitely, and avoid adding load when the system is already overloaded.

This lesson places these mechanisms in the context of TCP and UDP: application-layer timeouts differ from TCP's retransmission timer; UDP does not retransmit on its own; and an application-level retry can repeat an operation even when the transport layer already delivered the data properly.

## 1. Distinguishing per-step timeouts from end-to-end deadlines

A **timeout** usually limits the wait time for a specific operation. Examples include TCP connect wait time, TLS handshake wait time, or time waiting for the next data from a socket.

A **deadline** is the latest point in time by which the entire request is allowed to continue. It spans every step, every attempt, and all backoff delays between attempts.

A **retry budget** is the allowance an application allocates for retries. It can be expressed as a maximum number of attempts, total time allowed for retries, a retry ratio over a time window, or a combination of these limits.

| Mechanism | Question answered | Example |
|---|---|---|
| Connect timeout | How long to open a connection? | Wait at most 300 ms for TCP connect. |
| Read/idle timeout | How long without data before treating it as abnormal? | No new bytes received within 500 ms. |
| Per-attempt timeout | How long can a single call run at most? | Each service call at most 800 ms. |
| Request deadline | By when must the entire request finish? | At most 2 seconds from receiving request to returning result. |
| Retry budget | How many resources may be spent on retries? | At most 2 retries and only while enough time remains. |

A timeout on a read operation is often an **idle timeout**: the clock resets whenever new data arrives. If the server trickles a small amount of data periodically, the read can continue for a very long time. An absolute deadline is never reset per byte; it still expires at the predetermined point in time.

### Why are per-step timeouts alone not enough?

Suppose a request makes three sequential calls, each with a 2-second timeout. If each call nearly hits its timeout, total time can reach roughly 6 seconds, not counting connection pool wait, DNS, and backoff. A 2-second timeout per step does not mean the entire request finishes in 2 seconds.

By contrast, a 2-second deadline forces every step to share the same budget. When one step uses more time, subsequent steps must use only the remaining budget or stop.

## 2. Using absolute deadlines and remaining time

When starting to handle a request, the application records the expiration timestamp:

~~~text
deadline = start_time + total_budget
remaining = deadline - current_time
~~~

Before every blocking operation, the application recalculates **remaining**. The operation's timeout must not exceed the remaining time:

~~~text
effective_timeout = min(step_timeout, remaining)
~~~

If remaining is less than or equal to 0, the request has expired. Do not initiate new connections, do not send additional attempts, and do not continue reading responses as if budget still remained.

Use a **monotonic clock** to measure elapsed time within a process. It does not jump backward or forward unexpectedly when the system clock is synchronized. Wall-clock time remains useful for logs and timestamps, but is not a good choice for measuring elapsed time or calculating timeouts within the same process.

### Example budget split

An API needs to respond within at most 2,000 ms. A development team might allocate initial targets as follows:

| Stage | Illustrative budget |
|---|---:|
| Connection pool wait and setup | 100 ms |
| TCP connection | 300 ms |
| TLS handshake | 300 ms |
| Send request and wait for first response | 800 ms |
| Reserve for processing result and replying | 200 ms |
| Reserved for backoff and one conditional retry | 300 ms |
| **Total** | **2,000 ms** |

This is only an allocation example, not a universal default. If connecting took 500 ms instead of 300 ms, the application must recalculate its budget. It can shrink response wait time, skip the retry, or terminate early. Never reset full timeouts from scratch when transitioning to the next step.

A practical rule is to reserve part of the budget for processing results, logging, and returning an error. Spending the entire deadline waiting on upstream leaves the service with no time to respond cleanly to its caller.

## 3. Deadlines must propagate across services

In a distributed system, a request often traverses multiple components:

~~~text
Client
  |
  v
API Gateway
  |
  v
Service A -----> Service B
  |                 |
  v                 v
Cache             Database
~~~

If the client waits at most 2 seconds while Service A calls Service B with a 5-second timeout, Service B may keep processing after the client has already given up. Service A may also hold sockets, worker threads, or request contexts waiting on work that no longer has value.

When calling another service, propagate the **deadline or remaining time** with the request context. The receiving service must apply that limit to its child operations. Each layer must use only the remaining time, never issuing a fresh full timeout.

Example:

~~~text
Initial deadline: 2,000 ms

Gateway processing:    150 ms
Service A processing:  250 ms
Remaining budget:    1,600 ms

Service A calls Service B with limit <= 1,600 ms
~~~

When passing deadlines across machines, account for system clock skew. A safe approach is for the RPC protocol to transmit remaining duration or timeout duration, and have the receiver create a local monotonic deadline. If transmitting an absolute timestamp, machines must synchronize clocks and still account for clock skew. Either way, the receiving layer must never extend the parent request's deadline.

Deadlines should also be tied to **cancellation**. When a request expires, the caller stops waiting and notifies child work to stop if the protocol or library supports it. Client-side cancellation does not automatically guarantee the server stopped processing; the server must inspect cancellation/deadline and release its own resources.

## 4. What does a retry budget include?

A retry consumes time and resources: waiting through backoff, creating or acquiring a socket, handshaking, sending data, server processing, and reading the response. Without limits, a minor fault can generate more requests than the system can handle.

A retry policy typically includes these components:

- **Maximum attempts:** state clearly whether the initial attempt counts. For example, 3 attempts usually means 1 initial try and at most 2 retries.
- **Per-attempt timeout:** dedicated cap for a single call.
- **Total request deadline:** cap covering all attempts plus backoff.
- **Backoff:** delay between attempts, typically increasing.
- **Jitter:** adding randomness to backoff so multiple clients do not retry simultaneously.
- **Retry conditions:** retry only on errors likely to be transient and operations safe to repeat.
- **Service-level retry budget:** limits total retry volume within a time window or as a ratio relative to original requests.

Retry budgets can be managed per request and service-wide. Per-request caps prevent a single request from trying infinitely; service-wide caps prevent thousands of concurrent requests from amplifying an outage.

### Exponential backoff and jitter

A common backoff formula is:

\[
d_n = \min(d_{max}, d_{base} \times 2^{n-1})
\]

Where **n** is the retry index, **d_base** is the initial wait, and **d_max** is the ceiling. If every client uses the exact same backoff schedule, they can wake up and resend simultaneously. Jitter staggers retry timestamps.

With **full jitter**, the sleep duration is chosen randomly in the range:

\[
sleep_n \sim Uniform(0, d_n)
\]

Example with d_base = 100 ms, d_max = 1,000 ms:

| Retry index | Max backoff before jitter | Full jitter range |
|---:|---:|---:|
| 1 | 100 ms | 0–100 ms |
| 2 | 200 ms | 0–200 ms |
| 3 | 400 ms | 0–400 ms |
| 4 | 800 ms | 0–800 ms |
| 5 onward | 1,000 ms | 0–1,000 ms |

Before sleeping, check remaining time. If backoff plus the minimum time needed for a new attempt exceeds the deadline, stop instead of sleeping only to send a request guaranteed not to finish in time.

### Retry only when sufficient budget remains

Suppose 250 ms remain, the chosen backoff is 150 ms, and an attempt needs at least ~200 ms to have a chance of completing. Do not retry because 350 ms total exceeds the remaining budget. Return a controlled timeout or upstream error instead.

Pseudocode:

~~~text
deadline = monotonic_now() + request_budget
attempt = 0

while attempt < max_attempts:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return DEADLINE_EXCEEDED

    attempt += 1
    timeout = min(per_attempt_timeout, remaining)
    result = call_once(timeout)

    if result.success:
        return result

    if not retryable(result.error):
        return result

    if not operation_is_safe_to_repeat:
        return result

    if attempt == max_attempts:
        return result

    delay = backoff_with_jitter(attempt)
    remaining = deadline - monotonic_now()
    if delay + minimum_useful_attempt_time >= remaining:
        return DEADLINE_EXCEEDED

    sleep(delay)

return LAST_ERROR
~~~

This is illustrative logic. In real code, `call_once` must accept cancellation/deadline, and every internal wait step must obey the same budget.

## 5. When is retrying safe?

Retrying makes sense only if the error is likely transient and resending causes no unintended side effects.

### Potentially transient errors

Situations where retrying may be considered:

- Connection reset or transient network error before processing outcome is known.
- Certain overload responses or temporary errors from upstream, if the API contract allows retries.
- DNS or dependent service temporarily unresponsive while deadline still remains.
- An attempt fails before the request was even sent to the server.

Do not blindly retry configuration, authentication, authorization, invalid input, or deterministic business errors. For instance, HTTP 401, 403, or 400 usually require fixing the request or credentials, not resending immediately.

### Idempotency and risk of duplicate execution

An **idempotent** operation is one where executing multiple times with the same inputs produces the same final effect as executing once. Data reads can usually be retried safely. Writes or payments may be unsafe if the server already processed them while the response was lost.

Example:

1. Client sends an order creation request.
2. Server persists the order successfully.
3. Response is lost on the return path.
4. Client hits timeout and resends the request.
5. If the server does not recognize duplicate requests, a second order may be created.

One way to handle this is a unique **idempotency key** for a logical operation. The client sends the same key across all attempts; the server stores the outcome associated with that key and returns the stored result when receiving the same operation again. Keys must be retained long enough and bound to appropriate request content to avoid improper reuse.

TCP guarantees in-order byte delivery within a live connection, but that does not solve the case where the application does not know whether the server committed the operation. Losing a response after server processing is an application-semantics problem that cannot be fixed by TCP retransmissions alone.

### Avoid retrying at multiple layers simultaneously

If the client retries 3 times, the gateway retries 3 times, and the service retries the database 3 times, one initial request can generate a huge number of downstream calls. Nested retry layers amplify load and slow the system down further.

Clearly assign which layer owns retries, propagate deadlines downward, and bound total attempts. Against an overloaded upstream, retry budgets, circuit breakers, or load shedding help the system fail fast instead of continuing to generate load.

## 6. How do application timeouts relate to TCP retransmissions?

TCP has its own timers to maintain connection reliability. When a segment is unacknowledged, TCP can retransmit via its retransmission timeout (RTO) mechanism. RTO is tuned from round-trip time estimates and RTT variation; it is not the deadline for the entire application request.

The two timing layers serve two different goals:

| Mechanism | Scope | Goal |
|---|---|---|
| TCP RTO/retransmission | Segments and TCP connection | Detect delayed or lost ACKs and resend needed data. |
| TCP keepalive | Low-activity connections | Detect whether a peer may have lost reachability after a long idle time. |
| TCP_USER_TIMEOUT (if OS-supported) | Sent data unacknowledged or undelivered within limit | Bound how long data may remain in an unacknowledged state. |
| Application read/connect timeout | One socket or library operation | Bound wait time at the application layer. |
| Request deadline | Entire processing flow | Bound how long the caller is willing to wait for a result. |

The application may exceed its deadline before TCP finishes retransmitting. When that happens, the library or application should cancel the operation and close or release resources properly. Stopping waiting without canceling work allows connections or background tasks to keep consuming resources.

Conversely, successful TCP retransmission does not mean the application met its deadline. A connection may eventually deliver every byte, yet too late for real-time requirements.

For UDP, the UDP layer has no retransmissions, ACKs, or RTO to ensure delivery. If an application needs retries, it must design its own timeouts and retry budgets. This typically requires adding request IDs, sequence numbers, duplicate bounds, and policies for handling late responses.

## 7. Timeout types that must be configured explicitly

Not every library uses the word "timeout" with the same meaning. When designing or reading configurations, distinguish:

| Timeout type | What is bounded? | Notes |
|---|---|---|
| Pool/acquire timeout | Wait time to acquire an available connection | Pool exhaustion can stall requests before a single byte is sent. |
| DNS timeout | Wait time for name resolution | Must count toward overall deadline if DNS runs inline with the request. |
| Connect timeout | Time to establish TCP connection | Affected by routes, firewalls, and SYN retransmissions. |
| TLS handshake timeout | Time to complete TLS handshake | Usually happens after TCP connect and before sending application data. |
| Write timeout | Wait time for write progress or completion | Succeeding into the local buffer does not mean the server processed it. |
| Read timeout | Wait time for data or next read | Often an idle timeout, not a total response time limit. |
| Total/request timeout | Total duration of the entire operation | Must include all steps, backoff, and retries. |

Some socket APIs provide `SO_RCVTIMEO` or `SO_SNDTIMEO`, but exact semantics depend on OS and API: they generally apply to individual socket-level receive/send calls and do not automatically enforce a deadline across multiple reads, multiple writes, or multiple RPC calls. Applications still need to track total deadlines explicitly.

## 8. Configuration and testing examples

### Testing with curl

`curl` can set limits on connection time and total execution time:

~~~bash
curl --connect-timeout 0.3 --max-time 2.0 https://example.com/
~~~

In this example, `--connect-timeout` bounds the connection setup phase; `--max-time` bounds total duration for the `curl` operation. This is a client-side testing tool, not a replacement for propagating deadlines across internal services.

When testing retries with `curl`, carefully read retry conditions and total time flags. Automatic retries must still be bounded by total deadline and should not be used on writes with side effects unless the server supports idempotency.

### Application handling pattern

A common implementation pattern creates the deadline once at the incoming request boundary and passes that context down to all child calls:

~~~text
handle_request(request):
    ctx = context_with_deadline(request.total_budget)
    return service(ctx, request)

service(ctx, request):
    if ctx.expired():
        return DEADLINE_EXCEEDED

    remaining = ctx.remaining()
    result = upstream_call(
        request,
        timeout = min(UPSTREAM_LIMIT, remaining),
        cancellation = ctx.cancellation
    )
    return result
~~~

In Go, common patterns are `context.WithTimeout` or `context.WithDeadline`, passing the context into network calls. In JavaScript, `AbortSignal` can propagate cancellation to APIs that support it. In Python, HTTP/RPC libraries have different timeout and cancellation mechanisms; verify whether a timeout applies to connect, read, or the whole request. Never assume a parameter named `timeout` is always an overall deadline.

### Observability when diagnosing

When a request times out, logs should show:

- request ID and initial deadline or budget;
- elapsed time and remaining time at each upstream call;
- attempt count, retry reason, and backoff duration;
- whether timeout occurred at pool, DNS, connect, TLS, write, read, or total deadline;
- which upstream was called and final outcome;
- whether the operation had been sent to the server, if determinable.

Useful metrics include latency percentiles, deadline exceeded rate, retries per original request, service-wide retry rate, connect timeout counts, and canceled request counts. Tracking only successful request latency hides requests timing out or retrying repeatedly.

## 9. Design and diagnostic workflow

When a service responds too slowly or retries continuously, proceed step by step:

1. **Define what needs protection:** how long is the caller willing to wait? That is the end-to-end deadline, including queueing and downstream calls.
2. **Set the deadline at the ingress boundary:** use an in-process monotonic clock and propagate remaining time to child steps.
3. **Budget timeouts per stage:** pool, DNS, connect, TLS, write, and read each have limits, none exceeding remaining deadline.
4. **Define retry criteria:** separate transient errors from configuration or business errors; verify whether the operation is idempotent or has an idempotency key.
5. **Bound retries:** set max attempts, jittered backoff, per-request retry budget, and service-level retry budget.
6. **Cancel expired work:** stop waiting, send cancellation where supported, and properly release sockets, workers, or pool connections.
7. **Measure and test:** test normal latency, tail latency, packet loss, connection resets, slow server responses, and cases where the server committed but the response was lost.

Scenarios to verify the design:

| Scenario | Expected behavior |
|---|---|
| TCP connect does not finish before connect timeout | End attempt; retry only if deadline remains and error may be transient. |
| TCP connects, but server sends zero bytes | Read timeout or total deadline ends request; do not wait indefinitely. |
| Server trickles bytes slower than idle timeout | Idle timeout may keep resetting; overall deadline must still terminate request. |
| UDP datagram is lost | Application retries only if app protocol defines timeouts, IDs, and deduplication. |
| Server completes work, but response is lost | Retry must use idempotency key or result lookup to prevent duplicate side effects. |
| Many clients time out together during upstream overload | Jittered backoff and retry budgets curb synchronized retry waves. |
| Parent request expires while child service runs | Deadline/cancellation propagates; child service stops cancelable work. |

## 10. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting per-call timeouts without an overall deadline | Total duration grows with number of steps and retries. | Use one deadline spanning the entire request. |
| Resetting total timeout on every retry | Requests can stretch indefinitely under continuous errors. | Compute remaining time from the original deadline. |
| Retrying immediately | Increases load right when upstream is struggling. | Exponential backoff with jitter and retry budgets. |
| Retrying all errors | Wastes resources on errors that cannot self-heal. | Classify errors and retry only suitable transient ones. |
| Retrying writes without duplicate protection | Can create duplicate orders, transactions, or side effects. | Use idempotency keys or design operations to be idempotent. |
| Giving every layer its own retry budget | Downstream call volume multiplies exponentially. | Clearly assign retry responsibility and propagate deadlines downward. |
| Assuming application timeout immediately halts TCP | Sockets or background tasks may continue holding resources. | Cancel operations and release resources using proper APIs. |
| Using TCP RTO as an API deadline | Transport-layer retransmission timing does not reflect business limits. | Manage deadlines separately at the application layer. |

## 11. Key takeaways

- A per-operation timeout bounds one step; a deadline bounds the entire request.
- A retry budget limits the count, duration, and extra load created by retries.
- Every step and every attempt must share the same deadline; effective timeout must not exceed remaining time.
- Use a monotonic clock to measure elapsed time within a process. When propagating context across services, pass deadlines or remaining budget and never extend the caller's deadline.
- Jittered backoff reduces synchronized retries; retries fit only transient errors and repeatable operations.
- TCP retransmissions serve byte-stream reliability; they do not replace application deadlines. UDP does not retransmit on its own.
- Client-side timeout does not prove the server did not execute the operation. For side-effecting operations, idempotency or result lookup is required.
- Canceling expired requests, bounding service-wide retries, and observing each stage help systems recover better when networks or upstreams slow down.

### Self-check

1. A request has a 1,500 ms deadline and has spent 900 ms. Why cannot a new attempt start with an 800 ms timeout?
2. A socket read timeout is 400 ms and the server sends one byte every 300 ms. Why can the read operation still last over 1 second? Which mechanism bounds total duration?
3. TCP successfully retransmitted a segment, yet the API still hit its deadline. Do these two events contradict each other? Explain each timer's scope.
4. A client sends a transaction creation request, the server commits successfully, but the response is lost. Why can retrying cause duplicate transactions and how do idempotency keys solve it?
5. If client, gateway, and service all retry multiple times, how can database load amplify? Propose a way to bound total attempts.
6. With UDP, what information and rules must the application add if it wants timeouts and retries while still detecting duplicate or late responses?

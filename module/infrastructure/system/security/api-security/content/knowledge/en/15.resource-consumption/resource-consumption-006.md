# Proper 429, Retry-After, and Backoff Handling

When a client sends too many requests within a time period, an API can return `429 Too Many Requests`. This response signals that the client must slow down or wait before retrying. If the server knows when it can accept the next request, it can include the `Retry-After` header. Clients must read this header and combine it with backoff to avoid continuing to overload the system.

Handling `429` is not merely adding a retry loop. Retrying too soon can worsen overload; synchronized retries can trigger a new burst right when quotas reset; retrying a non-idempotent operation can cause duplicate transactions. Therefore, the server must return clear limit signals, while the client must apply waiting strategies, jitter, attempt caps, and rules governing which requests are safe to resend.

In API Security, `429`, `Retry-After`, and backoff protect resources and availability. They must work alongside authentication, authorization, business quotas, idempotency, and monitoring to curb abuse while allowing legitimate clients to recover cleanly.

After this lesson, readers will be able to:

- Explain the meaning of `429 Too Many Requests` and distinguish it from `503 Service Unavailable`.
- Parse and emit `Retry-After` in valid HTTP formats.
- Design exponential backoff, caps, and jitter to mitigate retry storms.
- Retry only requests appropriate for idempotency and governed by clear retry budgets.
- Implement consistent rate limiting across multiple instances and return safe error responses.
- Test client retry behavior and server limit responses.

## 1. What does 429 Too Many Requests mean?

`429 Too Many Requests` is defined in RFC 6585. Servers use this status to indicate the client has sent too many requests in a given amount of time. How "client" and limits are defined depends on deployment policy: by IP, user, API key, access token, tenant, endpoint, resource, or a combination of factors.

For example, an API limits a user to 60 requests per minute on a search endpoint. Once exceeded, the server can return:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Request limit exceeded. Please retry later.",
  "code": "RATE_LIMIT_EXCEEDED",
  "requestId": "req-7f31"
}
```

`Retry-After: 30` advises the client to wait at least 30 seconds before retrying. The response body provides a stable error code for application handling without disclosing the rate-limit algorithm, internal keys, or sensitive protective thresholds.

Key points to remember:

- `429` is a rejection caused by request rate/volume exceeding the enforced policy.
- The `Retry-After` header can be included to indicate when to retry; it is optional in `429` responses.
- Per RFC 6585, `429` responses must not be stored by caches.
- `429` does not prove the caller is an attacker. Legitimate users can exceed quotas when apps call too rapidly or multiple processes share credentials.
- Clients must not automatically retry immediately upon receiving `429`.

## 2. Distinguishing 429 from 503 Service Unavailable

Both statuses can tell clients to wait before resending, yet their reasons and scopes differ.

| Status | Typical meaning | Example | Appropriate behavior |
|---|---|---|---|
| `429 Too Many Requests` | Caller or request scope exceeded its limit | User exceeded 60 requests/minute; tenant exhausted API quota | Slow down, wait per `Retry-After`, inspect quota |
| `503 Service Unavailable` | Server temporarily unable to serve | Maintenance, system-wide overload, unavailable dependency | Pause retries, back off, and honor `Retry-After` if present |

If only one user or API key exceeds a limit while the service remains healthy, `429` is usually appropriate. If the entire service lacks capacity or is under maintenance, `503` conveys the condition more accurately. Never use `429` as a catch-all error code for every overload incident.

`Retry-After` can also appear in `503` responses to indicate when service availability is expected to resume. Clients should interpret the status code and header together rather than blindly retrying every error based solely on the header.

## 3. Retry-After has two formats

Per HTTP semantics (RFC 9110), `Retry-After` can take one of two forms:

### 3.1. Delay-seconds

A non-negative integer indicating how many seconds the client should wait:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

The client waits 30 seconds before considering a retry. Servers should generally prefer this format when relative wait times are known, as clients do not need to account for clock skew between systems.

### 3.2. HTTP-date

An HTTP date/time timestamp:

```http
HTTP/1.1 503 Service Unavailable
Date: Wed, 21 Oct 2015 07:20:00 GMT
Retry-After: Wed, 21 Oct 2015 07:30:00 GMT
```

The client computes the wait interval until the specified timestamp. If the response includes `Date`, the client can compare both timestamps from the same server to reduce client clock skew impact. Without `Date`, the client uses its local clock and accepts potential skew.

### 3.3. Handling invalid values

Clients must handle missing, malformed, past, or excessively large header values:

- If missing or unparseable, fall back to default backoff with jitter; never retry immediately.
- If an HTTP-date is in the past, the wait may be treated as 0, though a small jitter should still be applied to avoid synchronized retries.
- If the value exceeds the application's deadline or maximum wait cap, stop and return an error to the caller instead of retrying earlier than instructed by the server.
- Guard against negative values, integer overflows, or values unrepresentable safely in timers.

Never assume `Retry-After` is always an integer in seconds. A client that parses only integers will mishandle responses using HTTP-dates.

## 4. How should servers choose Retry-After?

The server must determine the active limit and when the next request can be accepted. For fixed windows, if the current window ends in 18 seconds, the server can send `Retry-After: 18`. For token buckets, wait time depends on missing tokens and refill rate. For sliding windows, reopening time can be based on when the oldest request expires from the window.

Avoid returning a hardcoded constant unrelated to limiter state. If all clients receive `Retry-After: 1` while the system needs 30 seconds to recover, clients will return too early. Conversely, needlessly long waits degrade user experience and cause clients to give up.

A rate-limit response should:

- Return `429` for the limited caller/scope.
- Send `Retry-After` when a retry time can be estimated.
- Include a stable error code and request/correlation ID for diagnostics.
- Avoid exposing limiter keys, internal structures, or other users' data.
- Prevent caching of `429` responses.
- Enforce the same policy consistently across all instances, gateways, and matching endpoints.

### 4.1. Spring Boot example returning 429

Suppose the limiter returns the remaining duration until the user can retry:

```java
Duration remaining = rateLimitResult.retryAfter();
long retryAfterSeconds = Math.max(
        1,
        (remaining.toMillis() + 999) / 1000);

ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.TOO_MANY_REQUESTS,
        "Request limit exceeded. Please retry later.");
problem.setProperty("code", "RATE_LIMIT_EXCEEDED");

return ResponseEntity
        .status(HttpStatus.TOO_MANY_REQUESTS)
        .header(HttpHeaders.RETRY_AFTER,
                Long.toString(retryAfterSeconds))
        .cacheControl(CacheControl.noStore())
        .body(problem);
```

This handles response construction; `rateLimitResult` must come from the limiter that evaluated the request. For very large wait durations, bound numeric types and format headers safely. If refill time cannot be determined, omit `Retry-After` and let clients use backoff with jitter.

### 4.2. Rate limits must be consistent across instances

If an API runs on multiple pods/VMs, per-instance in-memory counters do not enforce a global limit. A user can send requests across instances and obtain a larger quota than intended.

Depending on requirements, use Redis or a shared store supporting atomic operations, an API gateway with distributed rate limiting, or a centralized quota service. Ensure quota checks and deductions are free of race conditions. When the limiter store fails, select fail-open or fail-closed based on risk and availability impact; sensitive or high-cost operations generally demand stricter protection.

## 5. What is exponential backoff?

Exponential backoff progressively increases wait time after each retry. Instead of retrying every second, the client waits 1 second, 2 seconds, 4 seconds, 8 seconds, and continues increasing up to a cap.

Basic formula:

\[
delay_n = \min(cap, base \times 2^n)
\]

Where:

- `base` is the initial wait duration, e.g., 500 ms.
- `n` is the number of retries already attempted, starting from 0.
- `cap` is the maximum wait duration, e.g., 30 seconds.

Example with `base = 1s`, `cap = 16s`:

| Retry attempt | Backoff without jitter |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 onward | 16 seconds |

Backoff reduces retry frequency during system trouble. However, if thousands of clients fail together and follow the exact same fixed schedule, they all retry at identical intervals. This phenomenon is called a retry storm or thundering herd.

## 6. Jitter prevents synchronized retries

Jitter adds randomness to wait times so clients desynchronize. One common strategy is **full jitter**:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

For example, if the max backoff on a retry attempt is 8 seconds, each client picks a random duration between 0 and 8 seconds. Requests spread out instead of colliding at the same instant.

Common variants:

| Strategy | Calculation | Characteristics |
|---|---|---|
| No jitter | `min(cap, base × 2^n)` | Simple to implement, but clients synchronize |
| Full jitter | `random(0, upperBound)` | Strong dispersion, reduces synchronized retry bursts |
| Equal jitter | `upperBound/2 + random(0, upperBound/2)` | Guarantees minimum wait, less dispersion than full jitter |
| Decorrelated jitter | Random based on prior wait and base, capped by `cap` | Wait durations vary flexibly across attempts |

### 6.1. Combining Retry-After with jitter

When the server sends `Retry-After`, the client must treat it as the instructed minimum wait time. Do not apply full jitter from 0 to backoff if that would cause the client to retry before the server-requested time.

One way to combine them:

```text
if valid Retry-After present:
    delay = retryAfter + random(0, postRetryJitter)
else:
    delay = random(0, min(cap, base * 2^attempt))
```

`postRetryJitter` can be a small configurable window to spread clients out after the server's permitted timestamp. If the server returns a very long wait, the client must still honor it or abort due to its deadline—never shorten the wait and retry earlier.

## 7. Retry only when requests are suitable

Retries can cause duplicate effects if the server processed the request but the response was lost. Clients must evaluate HTTP semantics and API contracts.

| Request | Safe to retry automatically? | Conditions |
|---|---|---|
| `GET` reading data | Usually yes | Request has no side effects and remains within deadline |
| `HEAD` | Usually yes | No business side effects |
| `PUT` | Possibly | Endpoint honors idempotency and payload remains identical |
| `DELETE` | Possibly | Endpoint has idempotent effect; subsequent responses handled per contract |
| `PATCH` | Not by default | Retry only if patch is designed idempotently or uses deduplication |
| `POST` creating transactions | Not by default | Requires an idempotency key or unique business identifier |

HTTP method is not the sole factor. A poorly designed GET endpoint might send emails or mutate data; a search POST might be read-only, though requiring a clear contract. Clients must rely on actual API behavior.

For non-idempotent operations like payments, order creation, OTP sends, or refunds, the server should support idempotency keys. Keys must be scoped by caller/tenant and action, bound to a payload fingerprint, have a retention period, and handle concurrent duplicates. Resending the same key with the same payload must return the same business result; reusing the key with a different payload must be rejected.

## 8. Retry budgets, deadlines, and attempt limits

Backoff must never turn a request into an infinite retry loop. Every client should enforce:

- **Maximum attempts:** Total attempts allowed—clearly define whether this includes the initial attempt or only retries.
- **Overall deadline/timeout:** Latest timestamp at which a result is still useful to the caller.
- **Per-attempt timeout:** Time limit for each individual call.
- **Retry budget:** Cap on total retries in a time window or retry ratio relative to original requests.
- **Cancellation:** When the user cancels or the parent request expires, pending retries must abort.
- **Circuit breaker:** Temporarily halt calls to a dependency experiencing sustained failures to avoid adding load.

For example, a request with a 5-second deadline should not wait for `Retry-After: 60` and then resend. The client should terminate with an appropriate error, surfacing the rate-limited state upstream or prompting the user to try later—never ignore the 60-second directive just because local timeouts are shorter.

Retry budgets must also be coordinated across layers. If the browser retries 3 times, the gateway retries 3 times, and the service retries 3 times, one original request can generate up to 27 downstream calls. Designate one layer responsible for retries or propagate budgets/deadlines end-to-end to avoid request amplification.

## 9. Errors you should never retry blindly

Not all errors are transient. Examples:

- `400 Bad Request`: Malformed request; resending verbatim without fixing will fail again.
- `401 Unauthorized`: Requires re-authentication or refreshing a token via allowed flows; do not repeatedly retry the same invalid credential.
- `403 Forbidden`: Caller lacks permission; retrying will not grant permission.
- `404 Not Found`: Resource does not exist or is hidden; do not repeatedly retry without an explicit eventual consistency reason.
- `409 Conflict`: Requires reading updated state or resolving the conflict per business rules.
- `422 Unprocessable Content`: Data violates rules; fix the data or preconditions.
- `429 Too Many Requests`: Wait per `Retry-After` or backoff with jitter and check quotas.
- `503 Service Unavailable`: Retry only if the operation is suitable and deadline permits, prioritizing `Retry-After`.

`500` or network errors may be transient, yet should not be retried unconditionally. Check the endpoint, idempotency, error type, deadline, and retry budget. When uncertain whether the server executed the operation, use idempotency keys or query transaction status before resending.

## 10. Java retry logic example

The example below illustrates delay calculation. Header parsing must support both delay-seconds and HTTP-date; `retryAfter` is an already-parsed and safely validated duration.

```java
Duration nextDelay(
        int attempt,
        Optional<Duration> retryAfter,
        Duration base,
        Duration cap) {

    long multiplier = 1L << Math.min(attempt, 20);
    long upperBoundMillis = Math.min(
            cap.toMillis(),
            Math.multiplyExact(base.toMillis(), multiplier));

    if (retryAfter.isPresent()) {
        long serverMinimum = Math.max(0, retryAfter.get().toMillis());
        long extraJitter = ThreadLocalRandom.current()
                .nextLong(0, 1001);
        return Duration.ofMillis(serverMinimum + extraJitter);
    }

    long fullJitter = ThreadLocalRandom.current()
            .nextLong(0, upperBoundMillis + 1);
    return Duration.ofMillis(fullJitter);
}
```

This illustrates delay selection only, not a complete retry engine. Production code must guard arithmetic additions/multiplications against overflow, cap header values, verify deadlines before scheduling, and avoid calling `Thread.sleep` on request threads. Reactive or high-concurrency servers should use async schedulers/retry engines with cancellation.

General processing flow:

```text
Send request
  ├─ Success → return result
  └─ Error
      ├─ Non-retryable → return error
      ├─ Request unsafe to resend → return error or check status
      ├─ Out of attempts / deadline / retry budget → stop
      └─ Compute delay from Retry-After or exponential backoff + jitter
          ├─ Delay exceeds deadline → stop
          └─ Schedule retry, preserving idempotency key and request intent
```

## 11. Client example handling 429 and Retry-After

An HTTP client should inspect status first, retrying only if the request qualifies:

```java
if (response.statusCode() == 429 || response.statusCode() == 503) {
    if (!retryPolicy.isRetryable(request)) {
        return response;
    }

    Optional<Duration> retryAfter = parseRetryAfter(
            response.headers(), clock);
    Duration delay = backoff.nextDelay(attempt, retryAfter);

    if (clock.instant().plus(delay).isAfter(deadline)) {
        return response;
    }

    scheduler.schedule(
            () -> retrySameIntent(request, idempotencyKey),
            delay);
}
```

This snippet is directional pseudocode because `retryPolicy`, `parseRetryAfter`, `backoff`, and `scheduler` depend on the HTTP client/framework used. Key principles:

- `parseRetryAfter` must handle both seconds and HTTP-dates.
- Retry only policy-approved status codes; never retry arbitrary `4xx`/`5xx`.
- Preserve the exact body, request intent, and idempotency key for the same operation.
- Never resend before the `Retry-After` timestamp.
- Never schedule a retry if the deadline or retry budget is exhausted.
- When the caller cancels the request, cancel any pending retry task.

For client libraries with built-in retry policies, inspect defaults carefully: some retry `429` without honoring `Retry-After`, or retry `POST` without idempotency keys. Verify configuration using simulated responses rather than relying on feature names.

## 12. Testing server and client

Tests must prove the server emits proper signals and the client honors them.

| Scenario | Server-side check | Client-side check |
|---|---|---|
| Within limit | Request succeeds normally | No retry |
| Limit exceeded | Returns `429`, stable error body | Does not retry immediately |
| Retry-After as seconds | Returns `Retry-After: 30` | Does not resend before 30 seconds |
| Retry-After as date | Returns valid HTTP-date | Parses timestamp properly and handles clock skew |
| Missing/malformed header | Response remains valid | Falls back to default backoff with jitter |
| Many clients limited together | Wait durations are well-grounded | Jitter disperses retry timestamps |
| 503 maintenance | May return Retry-After | Backs off and honors wait duration |
| Payment POST gets 429 | Creates no transaction if rejected per contract | Retries only with idempotency key or verified state |
| Deadline shorter than Retry-After | Returns accurate wait duration | Stops instead of retrying early |
| Retry budget exhausted | Server receives no extra calls | Client halts retries |
| Multiple instances | Consistent counters/limits | Does not exceed limits under distributed calls |
| Request cancelled | Releases unnecessary reservations | Pending retry is cancelled |

Timing tests should not rely on long sleeps in unit tests. Use mock clocks/schedulers or virtual time for reproducible retry timing verification. Integration tests must check actual sent request counts and data effects, especially for POST, PATCH, and payment flows.

## 13. Monitoring and operations

Servers should monitor:

- `429` response counts by endpoint, tenant, user/client, and limiter scope.
- Ratio of rate-limited requests to total requests.
- Client retry counts, actual wait durations, and retry success rates.
- Requests rejected by business quotas versus technical rate limits.
- Distributed limiter store health, latency, and counter sync errors.
- Retry storms, request fan-out, and anomalous spikes after reset boundaries.

Clients should log status codes, attempt counts, wait durations, and request/correlation IDs. Never log access tokens, API keys, cookies, or sensitive payloads. When multiple layers retry, use trace/correlation IDs to determine how many downstream calls one original request generated.

When tuning limits, account for legitimate peak-hour traffic, large tenants, batch clients, and requests behind shared NAT. Overly tight limits cause false positives; overly loose limits fail to protect resources. Roll out changes per client cohort or tenant and observe before broad rollout.

## 14. Implementation checklist

- [ ] Use `429` for limited callers/scopes and distinguish it from `503` when the service is temporarily unavailable.
- [ ] Emit `Retry-After` in valid delay-seconds or HTTP-date format.
- [ ] Wait durations reflect actual retry readiness; never emit arbitrary constants.
- [ ] `429` responses are uncached and never disclose sensitive limiter details.
- [ ] Rate limits are properly scoped and consistent across multiple instances.
- [ ] Clients parse both `Retry-After` formats and handle malformed headers and clock skew.
- [ ] Clients use exponential backoff with caps and jitter.
- [ ] When `Retry-After` is present, clients never retry earlier than instructed.
- [ ] Retry only requests with safe semantics or appropriate idempotency keys.
- [ ] Enforce maximum attempts, deadlines, retry budgets, and cancellation.
- [ ] Never blindly retry `400`, `401`, `403`, `404`, `409`, or `422`.
- [ ] Retries do not multiply across client/gateway/service layers.
- [ ] Tests cover timing, concurrency, multi-instance consistency, and data side effects.
- [ ] Metrics/alerts track `429`s, retry storms, and limiter errors.

## Conclusion

`429` signals that a request exceeded its limit; `Retry-After` guides when to retry; exponential backoff and jitter let clients recover without triggering synchronized traffic waves. A sound design bounds retries with attempt caps, deadlines, and budgets, retries only operations with suitable idempotency, and ensures limiter consistency across instances. Servers and clients must follow the same contract to protect resources while preserving a stable experience.

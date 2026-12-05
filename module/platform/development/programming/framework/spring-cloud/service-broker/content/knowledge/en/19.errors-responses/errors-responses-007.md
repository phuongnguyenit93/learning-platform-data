# Transient Provider Errors and Non-Retryable Failures

## Context

A service broker under the Open Service Broker API (OSB API) serves as the intermediary between the Platform and the provider that actually provisions resources. When provisioning databases, creating caches, updating plans, or reclaiming resources on cloud/Kubernetes, the broker may encounter errors from networking, quotas, credentials, policies, provider APIs, or resource state. Some failures are short-lived and self-healing; others will continue failing until configuration or the request is corrected.

Misclassifying errors causes two classes of incidents. If the broker fails to retry transient errors, an operation may fail even though the provider suffered only a few seconds of disruption. If the broker retries permanent errors, the system generates wasted load, increases costs, prolongs processing time, and risks duplicate side effects. Therefore, the broker must classify errors by root cause and business state rather than looking solely at the HTTP status returned by the provider.

In the `SPRING_CLOUD_SERVICE_BROKER` module, error policy must coordinate across three layers:

- **OSB API boundary:** convert failures into appropriate HTTP statuses and JSON error responses when the request has not yet been accepted as complete.
- **Operation lifecycle:** after returning `202 Accepted`, persist errors on the operation and expose them via `last_operation`.
- **Provider adapter/worker:** classify errors, apply bounded retries, reconcile uncertain outcomes, and guarantee idempotency.

## 1. Two Points in Time Where Errors Occur

The first thing to determine is whether the error occurs before or after the broker accepts an asynchronous operation.

### Errors Before Accepting the Operation

The broker has not returned 202 and has not committed to background execution. If the request is invalid, the caller is unauthorized, or the provider rejects it due to a clear business condition, the broker can return the corresponding HTTP error immediately in the request response.

Example:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 10

{
  "description": "The service provider is temporarily unavailable. Retry the request later."
}
~~~

A 503 response indicates the broker cannot currently process the request because a dependency is temporarily unavailable. The Platform may retry according to its own policy. The broker must not return 503 if the request actually has bad data or the caller lacks permission.

### Errors After Returning 202 Accepted

Once the broker has accepted the operation and returned 202, the initial HTTP request is over. If the provider fails while the worker is running, the broker cannot retroactively change the earlier 202 response into 503. Instead, the broker updates the operation:

- Keep state `in progress` when the error is considered transient and retry budget remains.
- Transition to `succeeded` once the provider reaches the target state and the broker verifies the result.
- Transition to `failed` when the error cannot be recovered automatically or the retry budget is exhausted.

The Platform reads the result via the `last_operation` endpoint:

~~~http
GET /v2/service_instances/db-42/last_operation?service_id=postgres&plan_id=standard&operation=provision-7f31a9
~~~

During retries, the response may be:

~~~json
{
  "state": "in progress",
  "description": "The provider is temporarily throttling requests; provisioning will continue."
}
~~~

Once automatic recovery is exhausted:

~~~json
{
  "state": "failed",
  "description": "The provider rejected the requested storage configuration. Review the service parameters and try a new operation."
}
~~~

`description` must be concise, safe, and helpful enough for the Platform/operator to understand the next step. Never include stack traces, access tokens, credentials, or raw provider responses in `last_operation`.

## 2. Classifying Errors by Recoverability

Classification should be based on root cause, remediability, and certainty regarding side effects.

| Error group | Examples | Should auto-retry? |
|---|---|---|
| Transient network error | Connection reset, short timeout, flaky DNS lookup | Conditionally, after evaluating whether side effects may have occurred |
| Provider overload/throttling | HTTP 429, certain 503s | Yes, honoring `Retry-After` and budget |
| Provider disruption | HTTP 502/503 or temporary gateway failure | Conditionally |
| Lock/version contention | Kubernetes `resourceVersion` conflict, temporary lock | Yes, after re-reading state and recomputing changes |
| Eventual consistency | Newly created resource not yet visible on immediate follow-up read | Bounded polling retry |
| Invalid request | Missing parameter, wrong format, out-of-range value | No |
| Unsupported plan/capability | Provider does not support the requested feature | No, until plan/configuration changes |
| Permission denied | Provider credential lacks IAM role or policy | Do not keep retrying; fix permissions |
| Hard quota | Account/region exhausted quota with no sign of imminent release | Do not auto-retry indefinitely |
| Conflicting business state | Instance has another update, binding belongs to another consumer | Do not retry immediately; resolve conflict first |
| Indeterminate outcome | Timeout after sending create/delete resource command | Reconcile before deciding to retry |

An error does not automatically become transient just because the provider returned 5xx. Conversely, an error with HTTP 409 or 429 may be recoverable if the cause is contention or throttling. Adapters must inspect error codes/provider reasons and operation context to classify accurately.

### Common Transient Errors

- TCP connection reset while the provider is undergoing maintenance.
- Provider API returns 429 due to request rate limits.
- Gateway returns 502/503 when upstream is temporarily unhealthy.
- DNS resolver temporarily unreachable.
- Kubernetes API returns conflict because `resourceVersion` changed; the broker can GET the latest resource and recompute the patch.
- Provider accepts the command, but the resource needs time to transition to `READY`.
- Database failover causes a brief read/write request failure.

### Errors That Should Not Be Retried with the Same Input

- Plan does not offer the requested capability.
- Parameter has wrong type, out-of-bounds value, or validation failure.
- Region does not support the resource type.
- Provider confirms a hard quota limit was reached and requires an operator to raise quota or change plans.
- Broker's service account lacks permission to create resources.
- Credentials were revoked or expired and the broker has no refresh mechanism.
- Security policy rejects the request.
- Instance or binding is in a state that disallows the operation.

Some errors can change category when conditions change. For example, quota may be freed after another resource is deleted; however, the broker should not poll/retry continuously without a signal that quota changed. Define recovery criteria, wait times, and maximum attempt limits.

## 3. Distinguishing Caller Errors from Broker Credential Errors

Do not map every provider HTTP 401/403 directly into 401/403 returned to the Platform. There are two distinct authentication boundaries:

1. The Platform calls the broker and supplies the Platform's credentials.
2. The broker uses its own credentials/service account to call the provider.

If the Platform sends wrong credentials to the broker, the broker returns 401 Unauthorized. If the Platform was authenticated, yet the broker's internal credentials expired or lack permissions at the provider, that is a broker-side operational error. Returning 401 to the Platform makes the Platform think its own credentials are wrong and may stop it from retrying or alert the wrong party.

Classification examples:

| Error source | Meaning | Behavior |
|---|---|---|
| Broker authentication returns 401 | Platform is unauthenticated | Return 401 |
| Broker authorization returns 403 | Platform lacks permission to call operation | Return 403 |
| Provider returns 401 because broker token expired | Internal credentials need refresh/rotation | Attempt refresh per policy; if unrecoverable, log operational error and report appropriate broker error |
| Provider returns 403 because IAM role lacks permission | Broker permission configuration is wrong | Stop futile retries, alert operator |

Do not force the Platform to rotate its credentials to fix a broker IAM issue. Error descriptions must also never reveal service account names, policy ARNs, tokens, or provider security details.

## 4. Decision Table for Provider HTTP Statuses

HTTP status is an input signal, not a complete retry policy. The adapter should combine status with provider error codes, operation phase, command idempotency, and resource state.

| Provider status | Common interpretation | Broker-side decision |
|---|---|---|
| 400 | Invalid provider request or schema | Check whether caused by caller input or broker bug constructing the request; do not retry same payload |
| 401 | Invalid/expired provider credentials | Refresh if supported; otherwise halt and alert operations |
| 403 | Missing permission or policy denial | Do not keep retrying; fix permissions/policy |
| 404 | Resource does not exist or wrong endpoint | Depends on operation: delete may already have achieved its goal; read/provision must verify scope and mapping |
| 409 | Conflict, version mismatch, resource already exists | Re-read state; distinguish resolvable contention from business conflict |
| 422 | Provider rejects configuration/request semantics | Usually input/capability error; do not retry same payload |
| 429 | Rate limit/throttling | Retry per `Retry-After` or backoff, within budget |
| 500 | Provider internal error | Possibly transient; classify reason and reconcile if outcome uncertain |
| 502 | Gateway received invalid upstream response | Usually transient; bounded retry |
| 503 | Provider/service temporarily unavailable | Bounded retry, honoring `Retry-After` |
| 504 | Gateway timeout | Outcome may be indeterminate; reconcile before repeating side effects |

### Do Not Mechanically Copy Provider Statuses to OSB

For example, the provider returns 403 because the broker service account lacks an IAM permission. If the broker returns 403 to the Platform, the Platform may think the caller is unauthorized and fail to notify the right operations team. The broker must translate the failure into an appropriate dependency/broker-side error—typically 5xx for synchronous requests or operation `failed` after 202.

Similarly, a provider 409 from a Kubernetes `resourceVersion` conflict can be resolved by fetching the new version and retrying the patch. In contrast, an OSB 409 sent to the Platform may denote a business state conflict on the service instance. Both share a status number, yet their meanings and responsible parties differ.

## 5. Rules for Choosing to Retry

Retry only when all of the following conditions are satisfied:

1. The error is classified as transient or has a clear recovery signal.
2. The operation is safe to repeat, or the broker has sufficient idempotency/reconciliation to prevent duplicate side effects.
3. The retry remains within the configured deadline and budget.
4. The provider has not requested waiting past the deadline.
5. The operation has not been cancelled or superseded by a newer operation.
6. Retrying will not breach provider quotas, rate limits, or concurrency limits.

If any condition is unmet, the broker should stop retrying or transition to reconciliation/manual intervention depending on the error type. There should be no "retry every exception" policy in workers.

### Retrying Read Operations vs. Side-Effecting Operations

`GET` calls for provider status are usually safe to retry, though they still require backoff and rate limiting. `PUT`/`POST` creating resources, `PATCH` modifying configuration, and `DELETE` with side effects demand greater caution.

Before retrying a resource creation command after a timeout, the broker must determine whether the provider already created the resource. You can use provider-supported idempotency tokens, deterministic resource names, tags carrying the operation ID, or state queries scoped by owner metadata.

For delete, a provider returning `NotFound` may be treated as succeeded if the broker verifies the exact resource ID and owner scope; never delete or treat as succeeded based merely on non-unique resource names.

## 6. Exponential Backoff, Jitter, and Retry-After

Aggressive retries can worsen provider overload. The broker should use exponential backoff with jitter, bounded by explicit min/max delays and an overall deadline.

A reference formula:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Where:

- `delay_base` is the initial wait duration.
- `n` is the number of retries already attempted.
- `delay_max` caps the maximum wait interval.
- `jitter` is a random component preventing workers from retrying in lockstep.

Policy example:

| Retry attempt | Illustrative base backoff |
|---|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |

This is only an example; production settings must be tuned to provider quotas, latency, operation deadlines, and worker count.

### Honoring Retry-After

If the provider returns 429 or 503 with `Retry-After`, the broker should wait at least until the time indicated by the provider, within its deadline and policy bounds. `Retry-After` may be expressed in seconds or as an HTTP date. Parse it safely, handle malformed values, and avoid retrying earlier simply because an internal backoff calculation is shorter.

If `Retry-After` exceeds the remaining deadline, the broker should keep the operation waiting under a long-term policy or terminate with an actionable failure; do not ignore the header and keep firing requests.

### Persisting Retry Timestamps Durably

For asynchronous operations, persist `retry_count` and `next_attempt_at` in the database. Workers should not use `Thread.sleep` inside a thread to wait for minutes. Instead, transition the operation to `RETRY_WAIT`, release the lease, and let the scheduler/queue redeliver it when due. After a restart, the scheduled retry time remains preserved.

## 7. Retry Budget and Deadlines

Retry count is not a goal in itself. The broker must enforce limits by:

- Maximum provider calls per phase.
- Total time an operation is allowed to run.
- Consecutive retries for the same error category.
- System-wide request budget toward a provider.
- Per-tenant/plan retry budgets if fairness protection is needed.

Illustrative policy example:

| Parameter | Example value | Purpose |
|---|---:|---|
| Max attempts | 6 | Cap calls within a single phase |
| Base delay | 1 second | Initial backoff |
| Max delay | 30 seconds | Avoid unbounded wait growth |
| Operation deadline | 15 minutes | Cap background processing duration |
| Reconcile attempts | 3 | Determine outcome after timeout |

Values must be configured per service/plan type and SLAs agreed with the Platform. Do not apply the same deadline to a multi-minute database creation and a few-second token revocation.

When the budget is exhausted:

- If the provider has already reached the target state, mark `succeeded`.
- If a terminal failure is clear, mark `failed` with a safe description.
- If the outcome remains indeterminate, transition to reconciliation/manual review per policy and alert operators; do not claim success or failure without evidence.

## 8. Handling Timeouts and Indeterminate Outcomes

A timeout does not prove the provider failed to execute the operation. Example:

1. Broker sends database creation request.
2. Provider receives it and creates the resource.
3. Response is lost on the network.
4. Broker observes a timeout.

If the broker immediately retries creation without provider-side idempotency, it may create a second database.

Safe procedure:

1. Persist the operation ID and idempotency token before calling the provider.
2. Send the command with the token or metadata linking the operation if supported by the provider.
3. On timeout, mark the outcome `UNKNOWN`/`RECONCILING`.
4. Look up the resource by token, deterministic name, or owner tag.
5. If the resource already exists and matches the target, record the resource ID and proceed.
6. If the provider confirms no side effect occurred, retry the command with the same identity.
7. If indeterminate, keep the state needing reconciliation and request intervention per SLA.

~~~mermaid
flowchart TD
    A[Provider call timeout] --> B[Mark result UNKNOWN]
    B --> C[Reconcile by operation token/resource tag]
    C --> D{Provider outcome known?}
    D -->|Resource reached target| E[Persist provider resource ID]
    E --> F[Continue operation]
    D -->|No side effect occurred| G[Retry same idempotent command]
    G --> C
    D -->|Partial or conflicting state| H[Compensate or manual review]
    D -->|Still unknown| I[Keep RECONCILING and alert]
~~~

Never generate a new operation ID just because a provider call timed out. The OSB operation ID represents the work requested by the Platform; provider retries must continue under the same operation and the same internal idempotency identity.

## 9. Circuit Breaker, Bulkhead, and Backpressure

When a provider continuously returns transient errors, per-operation retries can trigger a retry storm. A circuit breaker temporarily halts calls to the provider when error rates cross a threshold:

- **Closed:** allows requests through and monitors failures.
- **Open:** rejects or defers new calls during a cooldown period.
- **Half-open:** permits a few probes to check whether the provider has recovered.

Circuit breakers should be scoped appropriately per dependency/provider/region. An outage in region A should not necessarily block operations in region B.

Bulkheads limit concurrency so a slow provider cannot exhaust all workers or connection pools. Backpressure and queue partitioning help the broker control pending operations. When queue backlog grows large, the broker can slow job claims and return 503 before accepting new requests if durable operation persistence cannot be guaranteed.

Do not use an open circuit breaker to immediately mark an already-accepted operation `failed`. Accepted operations can remain in `RETRY_WAIT`/`WAITING_PROVIDER` until their deadline or retry budget expires.

## 10. Mapping Provider Errors to the OSB API

The broker must maintain the boundary between request errors and dependency errors:

| Scenario | If it occurs before accepting async | If it occurs after returning 202 |
|---|---|---|
| Invalid request parameters | 400 Bad Request with appropriate description | Not applicable; validation must finish before acceptance |
| Wrong Platform credentials | 401 Unauthorized | Worker does not re-authenticate Platform; this is a different broker/provider error |
| Platform lacks permission | 403 Forbidden | Never turn into a provider permission error |
| Instance/binding does not exist | 404/410 per corresponding OSB endpoint | Update operation per operation type; do not misuse status |
| Conflicting operation | 409 or 422 `ConcurrencyError` per contract | Do not create parallel side effects; persist result on operation |
| Async required but Platform disallowed | 422 with error `AsyncRequired` | Should not occur if broker accepts only after checking |
| Temporary provider throttling | 503 or appropriate response; optional `Retry-After` | Keep `in progress` and schedule retry |
| Temporary provider 5xx | 502/503 or appropriate broker error | Retry/reconcile; eventually `succeeded` or `failed` |
| Wrong broker provider credentials | 5xx and operational alert | Bounded refresh retry or `failed` if unrecoverable |
| Provider permanently rejects config due to caller input | 4xx matching OSB request semantics | Mark `failed` with safe description |

### Error Response Body

OSB error responses should contain a JSON object with a clear `description`. When the contract requires an error code, such as `AsyncRequired` or `ConcurrencyError`, populate the `error` field accordingly. Never copy raw provider responses verbatim into the body.

Example of a fixable request error:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "description": "The requested storage_size must be a positive integer."
}
~~~

Example of a temporary dependency failure:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 15

{
  "description": "The service provider is temporarily unavailable. Retry the request later."
}
~~~

Example of concurrency:

~~~http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "ConcurrencyError",
  "description": "Another operation is currently modifying this service instance. Retry after it completes."
}
~~~

HTTP statuses must reflect errors at the broker/Platform boundary. Never let a provider's 403 or 409 automatically dictate the OSB status when the root cause and responsible party differ.

A provider 400/422 should only be mapped to a Platform 4xx error when the broker verifies the cause truly stems from caller input or plan selection. If the broker itself constructed a malformed request, sent invalid fields, or used the wrong provider API version, that is a broker-side implementation bug; record it as a broker/provider-side error, return 5xx if the request is still synchronous or mark the operation `failed` if 202 was already returned, and alert the operations team.

## 11. Exception Modeling in Spring Cloud

The provider adapter should convert SDK/HTTP/client errors into strongly typed domain exceptions. Application services should not parse message strings or depend directly on individual SDK exception types.

A reference taxonomy:

~~~java
sealed class ProviderFailure extends RuntimeException
        permits ProviderTransientFailure,
                ProviderPermanentFailure,
                ProviderPermissionFailure,
                ProviderOutcomeUnknown {

    ProviderFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ProviderTransientFailure extends ProviderFailure {
    private final Duration retryAfter;

    ProviderTransientFailure(
            String message, Duration retryAfter, Throwable cause) {
        super(message, cause);
        this.retryAfter = retryAfter;
    }

    Duration retryAfter() {
        return retryAfter;
    }
}

final class ProviderPermanentFailure extends ProviderFailure {
    ProviderPermanentFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ProviderPermissionFailure extends ProviderFailure {
    ProviderPermissionFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ProviderOutcomeUnknown extends ProviderFailure {
    ProviderOutcomeUnknown(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This is illustrative Java; you can use records, sealed interfaces, or a hierarchy suited to your project's Java version. Exceptions should carry error category, normalized provider code, `retryAfter`, operation phase, and a safe description. Never put secrets or raw provider bodies in exception messages.

### Normalizing Inside the Provider Adapter

~~~java
ProviderResource createDatabase(CreateDatabaseCommand command) {
    try {
        return providerClient.createDatabase(
                command.request(),
                command.idempotencyToken());
    } catch (ProviderRateLimitException ex) {
        throw new ProviderTransientFailure(
                "Provider rate limit reached",
                ex.retryAfter(),
                ex);
    } catch (ProviderValidationException ex) {
        throw new ProviderPermanentFailure(
                "Provider rejected the database configuration",
                ex);
    } catch (ProviderAuthorizationException ex) {
        throw new ProviderPermissionFailure(
                "Broker provider credentials lack permission",
                ex);
    } catch (ProviderTimeoutException ex) {
        throw new ProviderOutcomeUnknown(
                "Provider outcome is unknown after timeout",
                ex);
    }
}
~~~

The SDK exception names here are placeholders, not built-in classes of every provider. Real adapters must map the specific error codes and responses of the cloud/Kubernetes client.

## 12. Retry Worker and Updating last_operation

The worker should branch based on failure category:

~~~java
void execute(Operation operation) {
    try {
        var result = providerWorkflow.resume(operation);
        operationService.recordProgress(operation.id(), result);
    } catch (ProviderTransientFailure ex) {
        if (retryPolicy.canRetry(operation, ex)) {
            operationService.scheduleRetry(
                    operation.id(),
                    retryPolicy.nextAttemptAt(operation, ex));
        } else {
            operationService.markFailed(
                    operation.id(),
                    "The provider remained unavailable after the retry limit.");
        }
    } catch (ProviderOutcomeUnknown ex) {
        operationService.scheduleReconciliation(
                operation.id(),
                "Provider outcome must be checked before retry.");
    } catch (ProviderPermissionFailure ex) {
        operationService.markFailed(
                operation.id(),
                "The broker could not access the provider. Contact the service operator.");
        alerting.notifyProviderPermissionFailure(operation, ex);
    } catch (ProviderPermanentFailure ex) {
        operationService.markFailed(
                operation.id(),
                "The provider rejected the requested configuration.");
    }
}
~~~

This snippet is illustrative pseudocode. In a real implementation, every state change must check operation version/fencing tokens and be persisted durably. Retry scheduling must not block worker threads with sleep; record `next_attempt_at` and let the scheduler/queue redeliver it.

If the provider failure is transient and budget remains, `last_operation` continues returning `in progress`. Once the budget is exhausted, the worker writes state `failed` and a safe description. If the provider actually completed while the broker timed out, reconciliation discovers it and marks `succeeded` instead of `failed`.

## 13. Do Not Retry Across Multiple Layers Simultaneously

A request can pass through several layers that each have retry mechanisms:

~~~text
Platform
  -> Broker HTTP client
      -> Application service
          -> Provider SDK retry
              -> HTTP transport retry
~~~

If each layer retries 3 times, the actual number of calls can multiply far faster than expected. For example, 3 attempts across three layers can generate up to 27 attempts for a single intent. This overloads providers and pushes operations past deadlines.

Designate a single layer responsible for business retries. An SDK may perform minimal retries for safe transport glitches, but the application layer must account for total attempts/deadlines and disable or constrain implicit SDK retries where needed. Platform HTTP request retries are a separate mechanism; the broker must still be idempotent so Platform retries do not create duplicate side effects.

Record attempt counts at the business layer alongside correlation metadata so every call can be traced to the same operation. Do not ambiguously mix Platform HTTP retries into provider retry counts.

## 14. Compensation and Failures After Partial Side Effects

Provision/update workflows can consist of multiple steps. Earlier steps may succeed before a later step fails:

1. Creating network rule succeeds.
2. Creating database succeeds.
3. Issuing credentials fails due to provider IAM.

The broker must decide whether to fix and resume, retry the credential step, or execute compensation to clean up created resources. Never mark `FAILED` and abandon an existing network/database without tracking it in the broker.

### Choosing Retry vs. Compensation

| State | Action |
|---|---|
| Transient failure on current step, prior steps remain valid | Retry only the current step |
| Provider executed the step, but response was lost | Reconcile; do not recreate |
| Permanent failure making target unreachable | Run compensation if workflow requires rollback |
| Compensation also hits transient failure | Bounded retry of compensation and persist state |
| Compensation cannot complete | Flag for operator intervention and alert |

For updates involving data migrations, rollback may be unsafe or impossible. In that case, forward recovery is needed: fix the root cause and continue driving the resource toward the target state. Error policies must be defined per workflow rather than assuming every failure rolls back.

## 15. Safe and Helpful Descriptions

Error descriptions are read by the Platform/operators, so they should explain the cause at an actionable level without exposing internal details.

| Do not return | Return instead |
|---|---|
| Full SDK stack trace | `"The provider is temporarily unavailable."` |
| Authorization header or token | `"The broker could not authenticate with the provider; contact the service operator."` |
| SQL query containing sensitive data | `"The provider rejected the requested database configuration."` |
| Raw cloud response containing account/resource metadata | `"The requested region does not support this service plan."` |
| Exception text containing secrets | Safe description derived from error category |

Full details can be retained in access-controlled internal logs tagged with operation ID and request correlation. Logs must also mask credentials, tokens, passwords, and sensitive parameters.

## 16. Testing Error Classification and Retries

Tests must verify not only provider call counts, but also operation state, OSB responses, and side effects.

| Case | Expected outcome |
|---|---|
| Provider returns 429 with `Retry-After` | Operation waits the full duration; does not retry early |
| Provider returns temporary 503 | Retries with backoff while budget remains |
| Provider returns 400 validation | Does not retry with the same payload |
| Provider returns 403 due to broker IAM | Does not mistakenly return caller 403; alerts operator |
| Provider returns 409 `resourceVersion` conflict | Fetches latest, recomputes, and performs bounded retry |
| Provider returns 409 business conflict | Does not retry until conflict is resolved |
| Provider timeout after create | Reconciles before calling create again |
| Provider timeout, yet resource is `READY` | Operation marked `succeeded` |
| Provider timeout and resource does not exist | Retries with the same idempotency token |
| Provider fails after 202 | `last_operation` stays `in progress` during retries, `failed` when terminal |
| Retry budget exhausted | No further provider calls issued |
| Circuit breaker open | Operation deferred; no retry storm generated |
| Provider credential expired | Bounded refresh or operational failure alert |
| Partial side effects | Retries appropriate phase or compensates |
| Broker restarts during `RETRY_WAIT` | `next_attempt_at` and attempt count preserved |
| Error description | Contains no stack traces, secrets, or raw provider responses |

### Testing Non-Retry of Permanent Failures

1. Mock provider adapter to throw `ProviderPermanentFailure`.
2. Send provision request.
3. Verify the provider call occurs only once for that phase.
4. Verify the operation transitions to `failed` if async was accepted, or returns the appropriate HTTP error if not yet accepted.
5. Verify no follow-up retry event/queue message is produced.
6. Verify the description is safe and internal logs contain correlation for investigation.

### Testing Timeouts with Indeterminate Outcomes

Simulate a provider creating the resource while the client experiences a timeout. Verify the worker transitions to reconciliation, locates the resource via the operation token/tag, and completes the same operation ID. Confirm the provider has no duplicate resources.

## 17. Observability and Operations

Metrics to track:

- Provider error counts by provider, region, and error category.
- Ratio of transient / permanent / unknown outcomes.
- Retry attempts and retry exhaustion counts.
- `Retry-After` wait durations.
- Operation age and count of operations in `RETRY_WAIT`/`RECONCILING`.
- Circuit breaker state and time spent in `OPEN`.
- Queue backlog, worker concurrency, and provider latency.
- Count of orphaned resources detected during reconciliation.

Logs should contain operation ID, instance ID, provider request/reference ID, error category, attempt number, retry deadline, and correlation ID. Avoid using instance ID/request identities as unbounded-cardinality metric labels. Use logs/traces to investigate specific operations.

Appropriate alerts:

- 429/503 error rate exceeding threshold in a region.
- Multiple operations exhausting retry budgets simultaneously.
- Operations stuck in `RECONCILING` too long.
- Provider credential permission failures.
- Circuit breaker opening repeatedly.
- Growing queue backlog while worker throughput drops.

## 18. Implementation Checklist

- [ ] Distinguish failures before accepting a request from failures after returning 202.
- [ ] Classify provider errors by root cause, not merely HTTP status.
- [ ] Separate Platform authentication from the broker's provider credentials.
- [ ] Do not retry invalid requests, denied permissions, or unsupported configurations.
- [ ] Retry transient failures with backoff, jitter, `Retry-After`, and deadlines.
- [ ] Enforce retry budgets per operation/phase.
- [ ] Reconcile after timeouts or indeterminate provider outcomes.
- [ ] Attach idempotency tokens/tags or resource lookup keys to provider side effects.
- [ ] Persist `retry_count`, `next_attempt_at`, and operation state durably.
- [ ] Never block worker threads with sleep during long retry waits.
- [ ] Use circuit breakers, bulkheads, and backpressure to prevent retry storms.
- [ ] Prevent multiplicative retries across Platform, application, SDK, and transport.
- [ ] After 202, expose failures via `last_operation`.
- [ ] Handle partial side effects with phase retries, compensation, or forward recovery.
- [ ] Ensure error descriptions never leak secrets, stack traces, or raw provider responses.
- [ ] Write tests verifying permanent failures trigger no retries and timeouts create no duplicate resources.

## Conclusion

Transient provider failures can be retried when the broker has reason to believe recovery will occur, repeating the operation is safe, and retry budget remains. Failures caused by invalid requests, unsupported plans, denied permissions, or hard quotas must not be continuously retried under the same conditions. A provider's HTTP status is only one signal; the broker must classify by root cause, authentication boundaries, and side-effect state. For synchronous requests, the broker returns an appropriate HTTP error; after returning 202, the broker keeps the operation `in progress` while retrying and records `failed` once the failure becomes terminal. Backoff, `Retry-After`, reconciliation, idempotency, circuit breakers, and safe descriptions allow a Spring Cloud service broker to recover gracefully without creating duplicate resources or overloading providers.

## References

- [Open Service Broker API specification — Asynchronous Operations](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#asynchronous-operations)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585)

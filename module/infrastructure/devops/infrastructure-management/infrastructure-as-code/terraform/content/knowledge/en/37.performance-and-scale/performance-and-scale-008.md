# Managing timeouts, retries, and service quotas per provider documentation

Terraform communicates with cloud APIs through providers to create, read, update, and delete resources. These operations can take a long time, hit rate limits, encounter transient errors, or fail due to service quotas. A cluster may take many minutes to become ready; an API may return throttling when multiple resources run concurrently; a resource creation might succeed in the cloud even if the provider misses the response before timing out.

For reliable pipelines, distinguish individual resource operation timeouts, HTTP request timeouts, state lock wait times, and CI job limits. Retries must also be applied properly: only recoverable errors should be retried, bounded by attempt limits and backoff intervals. API rate limits and resource quotas must be checked in the documentation for the exact provider, version, and service.

No single timeout or retry setting fits every resource. Providers expose different timeout blocks, retry arguments, polling behaviors, and defaults. Provider documentation and resource schemas are the authoritative reference for configuration.

## 1. Distinguishing types of timeouts

The word "timeout" covers several distinct time limits:

| Timeout type | Scope | Example on expiration |
|---|---|---|
| Resource operation timeout | A resource create/read/update/delete operation | Provider stops waiting for the resource to reach the expected state |
| HTTP/API request timeout | A single request between provider and API | Request receives no response within deadline |
| Polling timeout | Duration the provider tracks a long-running operation | Resource has not reached ready state before deadline |
| State lock timeout | Wait time to acquire backend state lock | Terraform aborts because another process holds the lock |
| CI job timeout | Entire job or pipeline stage | Runner kills the job while the provider is still waiting |
| Application/service timeout | Workload or health check wait time | Application request fails to finish on time |

These timeouts are not interchangeable. Raising a resource operation timeout does not necessarily raise HTTP request timeouts. Raising state lock timeout does not expand cloud API quotas. Raising CI job timeout cannot fix a request rejected due to permissions or invalid config.

## 2. Resource operation timeouts in Terraform

Some provider resources support a `timeouts` block to tune wait durations for documented operations. Other resources may not support this block or may support only a subset of operations.

Illustrative syntax example:

~~~hcl
resource "example_service" "main" {
  # Provider-defined resource attributes.

  timeouts {
    create = "45m"
    update = "30m"
    delete = "45m"
  }
}
~~~

This is a structural example, not a real resource to copy verbatim. Only use `timeouts` blocks and attributes confirmed in the documentation for that specific resource. A resource may support `create`/`delete` without supporting `update` or `read`.

Timeouts usually govern how long the provider waits for an operation to complete—such as polling an operation ID returned by the cloud API until the resource turns active. They do not necessarily bound each individual HTTP request inside that loop.

## 3. Reading documentation for the exact provider version

When checking timeouts, retries, or quotas, verify all of the following together:

- Provider name and source address.
- Provider version pinned in the dependency lock file.
- Terraform CLI version used by the pipeline.
- Specific resource/data source name and operation.
- Relevant cloud API version or service tier.
- Defaults, min/max bounds, and time units.
- Behavior upon timeout and built-in provider retry logic.

For example, a newer provider release may add timeout attributes or change defaults compared to the version pinned in your repository. Never copy settings from documentation for another version without verifying compatibility.

Declare version constraints in configuration and commit the dependency lock file so environments resolve the exact same provider version:

~~~hcl
terraform {
  required_providers {
    example = {
      source  = "example/vendor"
      version = "~> 2.4"
    }
  }
}
~~~

The provider name and version above are illustrative. Use your project's actual source address and constraint. When upgrading versions, review changelogs, migration notes, resource schemas, and timeout/retry changes before rollout.

## 4. Choosing timeouts from real provisioning timings

Do not set timeouts by picking arbitrarily huge numbers just to silence pipeline failures. Understand normal and abnormal service behavior:

- Time for the API to accept the request.
- Resource provisioning time.
- Network, identity, or policy convergence time.
- Provider polling and status-check intervals.
- Health check or readiness stabilization time.
- Variance across regions, accounts, and workload sizes.

Collect timings from multiple successful deployments. Use percentiles such as p50, p95, and p99 to understand the distribution; choose deadlines with reasonable headroom based on criticality and pipeline limits. If p99 climbs steadily, investigate capacity, quotas, or dependencies rather than just extending timeouts.

Too-short timeouts cause false failures during normal provisioning. Too-long timeouts delay feedback, hold state locks longer, and mask configuration errors for extended periods.

## 5. Distinguishing request timeouts from polling timeouts

Many cloud APIs immediately return an operation handle and process the resource asynchronously. A provider may:

1. Send a create or update request.
2. Receive an operation ID or resource ID.
3. Poll a status API periodically.
4. Check for terminal states such as ready, failed, or deleted.
5. Record the resource in state once confirmed per provider logic.

The initial HTTP call may take seconds while provisioning takes many minutes. Request timeout caps a single call; polling/operation timeout caps the overall wait. Read the docs to see which part a timeout block governs.

If a request timeout occurs after the cloud accepted the request, the outcome may be ambiguous. Check the resource ID, operation status, and cloud inventory before retrying creation to avoid duplicate resources or unexpected costs.

## 6. Retries for transient errors

Retries help when failures are likely to self-resolve after a brief pause, such as:

- HTTP 429 or throttling/rate-limit responses.
- HTTP 500, 502, 503, or 504 in certain scenarios.
- Connection resets or transient network glitches.
- Resources not yet visible due to eventual consistency.
- Operations still pending while the provider continues polling.

Retryability depends on the provider, SDK, request type, and operation state. Not all 5xx codes are safe to retry, and not all network errors mean the request never executed.

## 7. Errors that should not be retried blindly

The following errors typically require fixing the root cause before trying again:

- Invalid HCL configuration or missing required attributes.
- Authentication failure or expired credentials.
- Authorization denied or missing IAM/RBAC permissions.
- Invalid resource name, region, or identifier.
- Hard quota exhausted requiring resource cleanup or a quota increase.
- Service policy or validation rejecting the request.
- Unsupported CIDR, SKU, machine type, or configuration.
- Resource currently in a state that forbids the operation.

Repeatedly retrying a 403 or validation error only slows pipelines and adds log noise, requests, or lock contention. Classify errors before deciding to retry.

## 8. Exponential backoff and jitter

When an API returns throttling or transient errors, retries should space out progressively. Exponential backoff increases wait intervals exponentially; jitter adds randomness so multiple clients do not retry in lockstep.

Illustrative policy example:

~~~text
attempt = 1
base_delay = 1 second
max_delay = 30 seconds
max_attempts = 6

while attempt <= max_attempts:
    send request
    if request succeeds:
        stop successfully
    if error is not retryable:
        stop with diagnostic
    delay = min(base_delay * 2^(attempt - 1), max_delay)
    wait(delay with jitter)
    attempt = attempt + 1
~~~

This is an explanatory model, not a universal setting you can paste into any provider. Providers often implement retry and backoff inside their SDK. Avoid wrapping Terraform in outer shell or CI retry loops without understanding built-in retries, because layered retries multiply requests and stretch runtimes unpredictably.

## 9. Retry limits and retry budgets

Retries need firm bounds:

- Maximum attempt count.
- Overall deadline.
- Maximum backoff delay.
- Allowlist of retryable errors.
- Immediate abort on non-recoverable errors.
- Logging of attempt counts and reasons.

Retry budgets prevent a minor API hiccup from turning into a retry storm. When a service is overloaded, slowing down and letting it recover works better than unbounded retries.

If a provider honors `Retry-After` headers or uses custom backoff logic, rely on its documented behavior. Do not assume every provider honors headers or shares identical algorithms.

## 10. Idempotency and duplicate resource risks

Retrying a create operation requires care. If the initial request succeeded on the cloud side but the response was lost, a retry might:

- Fail with a resource-already-exists error.
- Create a second duplicate resource if names or APIs permit.
- Start a new operation while the old one continues running.
- Conflict with state because Terraform never recorded the ID.

Providers may use client tokens or idempotency keys to deduplicate repeated requests, depending on the service. Never invent or inject idempotency attributes unsupported by the provider schema.

After an ambiguous timeout, inspect resource IDs, operation IDs, tags, and audit logs. If the resource exists outside state, follow an import or refresh workflow before re-running apply.

## 11. Distinguishing API rate limits from service quotas

Two limits commonly confused:

| Limit | Meaning | Example |
|---|---|---|
| API rate limit | Request rate cap over a time window | Create/list/describe API calls per second |
| Concurrent operation limit | Cap on simultaneous in-flight operations | Pending cluster creations or snapshot tasks |
| Resource/service quota | Total cap on provisioned resources or capacity | VMs, IPs, volumes, or clusters per region |
| Capacity limit | Physical/real-time availability at request time | SKU or instance capacity unavailable in a zone |
| Account/project limit | Aggregate cap for an account or project | Total vCPUs or total load balancers |

Slowing request rates mitigates throttling but cannot free consumed resource quotas. Increasing resource quotas does not automatically raise API rate limits. Identify the exact limit type from error messages and service docs.

## 12. Investigating quotas by scope

Quotas may apply per:

- Account, subscription, or project.
- Region or availability zone.
- Resource type or SKU.
- API method/action.
- User, service principal, or credential.
- Time of day or rolling window.
- Total capacity, object count, or concurrent operations.

A pipeline can pass in staging yet throttle in production because production runs more resources and teams share the same quota. Another region may lack capacity even when account quotas show headroom.

When investigating, capture the account/project, region, resource type, API operation, request ID, and quota dimension cited in the error.

## 13. Reducing concurrency in Terraform

Terraform provides `-parallelism` to limit concurrent graph operations during plan/apply:

~~~bash
terraform plan -parallelism=5
terraform apply -parallelism=5
~~~

The default is typically 10. Lowering parallelism eases concurrent load on providers and APIs, especially when a root module manages many resources of the same type.

Parallelism is not an exact requests-per-second rate limiter. One graph operation can issue multiple API calls; providers may poll or retry internally. Lowering parallelism helps, though it does not guarantee staying under API rate limits.

Raising parallelism can shorten deployments when APIs have headroom, but can increase throttling and retries. Choose values based on observation and controlled tests.

## 14. Coordinating multiple pipelines sharing quotas

`-parallelism` only governs a single Terraform run. Independent pipelines, root modules, or repositories can still hammer the same API simultaneously within an account/region.

Coordination measures:

- Use CI concurrency groups or semaphores scoped by account/region/service.
- Limit how many pipelines apply concurrently.
- Schedule large resource rollouts.
- Isolate accounts/projects where isolation is needed.
- Avoid unnecessary bulk refresh, plan, and apply runs.
- Track throttling by API operation and workload.

State locks protect specific backend states only. Two separate states can still exhaust the same API quota; backend locks are not quota coordinators.

## 15. Provider retries and provider-specific configuration

Some providers expose retry counts, request timeouts, polling intervals, or throttling behavior via provider blocks or environment variables. Parameter names and semantics vary across providers and versions.

Before configuring:

1. Open documentation for the pinned provider version.
2. Check provider configuration and resource timeout sections.
3. Note defaults and supported bounds.
4. Check environment variables, if any, and precedence rules.
5. Determine whether settings apply globally or only to specific operations.
6. Test in a low-risk environment and observe request volume.

Never guess attribute names like `max_retries`, `request_timeout`, or `polling_interval` and add them to a provider block. Unsupported attributes cause schema/configuration errors or fail silently.

## 16. State lock timeout is a separate concern

With remote backends, Terraform may wait to acquire the state lock before reading/writing state. You can set the wait limit via the CLI flag:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

Lock timeout only governs how long Terraform waits for the state lock. It does not extend resource creation timeouts, change API retries, or expand cloud quotas.

If locks are frequently held too long, find the cause: slow applies, hung pipelines, concurrent manual runs, or stale locks left by crashes. Never run force-unlock before confirming the lock-holding process has exited and no state write is active.

## 17. Designing layered timeouts

A pipeline should align deadlines hierarchically:

~~~text
CI job deadline
  └── Terraform operation deadline
        └── Provider polling / request deadline
              └── Individual network request timeout
~~~

The CI job needs enough time for init, plan, policy checks, approvals, and apply. Resource operation timeouts must fit within remaining job time. Request timeouts cover single calls; polling deadlines cover the sequence of calls.

If a CI job times out before the provider timeout, the runner may be killed mid-operation, leaving cloud state ambiguous. If the provider timeout is too short, the job aborts prematurely and marks healthy provisioning as failed. Design deadlines across the whole chain rather than tweaking values in isolation.

## 18. Eventual consistency and convergence time

Some APIs update resources asynchronously across control-plane components. Immediately reading a newly created resource may return not-found or stale state briefly.

Providers may handle this via bounded retries for transient states. When docs note eventual consistency:

- Identify which APIs exhibit propagation lag.
- Distinguish transient not-found from an invalid identifier.
- Wait using provider-supported polling/backoff.
- Check terminal states and deadlines.
- Avoid creating duplicate resources just because the first read missed.

Do not insert long fixed `sleep` provisioners to replace provider polling. Fixed sleeps ignore actual status, slow pipelines down, and still fail to guarantee readiness.

## 19. Classifying errors from logs and request IDs

When an operation fails, capture:

- Resource address and active operation.
- Provider name/version.
- Account/project and region.
- API method or service operation.
- HTTP status and provider error code.
- Request ID/correlation ID.
- Retry count and wait durations if logged.
- Start time, timeout timestamp, and live cloud resource state.

Request IDs let cloud/platform teams trace service-side logs. Never paste credentials, tokens, state JSON, or raw debug logs into public tickets.

Terraform debug logging can be enabled via `TF_LOG` and written to disk via `TF_LOG_PATH`. Enable only during active investigation, restrict file permissions, and scrub sensitive values before sharing, as debug logs can expose request details and configuration values.

## 20. Actions by error category

| Symptom | Possible cause | Action |
|---|---|---|
| Operation timeout on create | Slow provisioning, unready dependency, or quota/capacity | Check operation status, resource inventory, and timeout docs |
| HTTP 429/throttling | Request rate exceeds limit | Lower concurrency, use backoff, and coordinate pipelines |
| Quota exceeded | Resource or capacity quota exhausted | Check quota dimension, free resources, or request increase |
| 403/AccessDenied | Missing permission or blocking policy | Fix IAM/RBAC/policy; do not retry repeatedly |
| Resource already exists after timeout | Previous request likely succeeded | Verify ID, state, and import path before retrying |
| Read returns not-found right after create | Eventual consistency or wrong identifier | Check operation status and retry per docs |
| State lock timeout | Another process holds the lock | Verify active process and backend lock |
| CI job timeout | Job deadline shorter than operation chain | Adjust pipeline deadline after measuring real timings |
| Capacity unavailable | Service lacks capacity in zone/SKU | Check approved regions/SKUs and fallback options |

Do not treat every error by raising timeouts and retry counts. Diagnose the exact error class before changing settings.

## 21. Safe throttling remediation example

Suppose a root module provisions multiple node pools and network resources in one region, and the pipeline hits HTTP 429 during apply:

1. Record the API operation, request ID, region, and timestamp.
2. Check provider version and throttling/retry documentation.
3. Verify whether the provider already retried internally.
4. Lower Terraform parallelism on the next run if graph concurrency is driving load.
5. Limit concurrent pipelines applying to the same account/region.
6. Run a fresh plan to inspect state after the partial run.
7. Apply the newly reviewed saved plan per standard workflow.

Do not wrap apply in a blind shell retry loop. The prior apply may have created partial resources and updated state; re-plan and verify live resources first.

## 22. Example timeout selection for slow provisioning

Suppose resource docs confirm `create` and `delete` timeout attributes. Deployment logs show `create` typically finishes in 12 minutes, with p95 at 24 minutes and p99 at 38 minutes. The team might set a 50-minute `create` deadline if CI job limits and provider bounds permit; `delete` follows a different distribution and must be measured and tuned separately.

Never reuse a `create` timeout for `delete` or `update`. Each operation has distinct behavior and timing. If p99 suddenly jumps from 38 to 70 minutes, investigate API latency, quotas, dependencies, and capacity before bumping the timeout.

These numbers illustrate decision methodology, not universal defaults for any service.

## 23. Service quotas and quota increase workflow

When a resource quota is exhausted:

1. Identify the exact quota name and scope.
2. Read the current limit, usage, and required headroom.
3. Check whether the quota supports self-service adjustment or requires a support ticket.
4. Estimate peak, growth, and standby environment demand.
5. Submit the request through the cloud account owner's process.
6. Wait for confirmation that the new quota is active.
7. Adjust rollouts/concurrency and re-test.

Do not assume a quota takes effect instantly upon ticket approval. Some quotas activate per region or resource type; capacity shortages cannot be solved through quota requests alone.

## 24. Monitoring and measuring effectiveness

To refine timeouts and retries, monitor:

- First-attempt operation success rate.
- Retry rate by provider, API, and resource type.
- HTTP 429/5xx counts.
- Create/update/delete p50, p95, and p99 durations.
- Polling duration and poll counts.
- State lock wait/timeout frequency.
- CI job duration and job timeout rate.
- Quota utilization and quota-exceeded counts.
- Concurrent pipelines per account/region.

If retries climb without lifting success rates, either the retry policy is mismatched or errors are non-transient. If operation timeouts rise alongside p99 provisioning times, inspect capacity/quotas and dependencies. If only CI timeouts rise, inspect job deadlines and queue times.

## 25. Best practices in Terraform repositories

- Pin provider versions and commit the dependency lock file.
- Document which provider version docs informed timeout/retry choices.
- Configure `timeouts` blocks only where confirmed by the resource schema.
- Set per-operation timeouts grounded in real measurements.
- Prefer documented built-in provider/SDK retries.
- Bound retries by attempt count, backoff, jitter, and deadline.
- Never retry validation, permission, or hard-quota errors without fixing the root cause.
- Lower `-parallelism` when evidence shows throttling.
- Coordinate pipelines sharing common quotas.
- Keep state lock timeouts distinct from resource timeouts and CI job timeouts.
- Protect debug logs and request metadata.
- Verify live resources/state after ambiguous timeouts before re-applying.

## 26. Review checklist before raising timeouts or retries

- [ ] Confirmed exact provider version and resource operation.
- [ ] Verified in docs that the resource supports `timeouts` blocks and chosen attributes.
- [ ] Separated request timeout, polling timeout, operation timeout, and CI timeout.
- [ ] Measured actual provisioning times using percentiles.
- [ ] Classified errors as transient vs. non-retryable.
- [ ] Checked whether the provider already performs built-in retries.
- [ ] Bounded backoff, jitter, retry count, and overall deadline.
- [ ] Distinguished API rate limits from resource/service quotas.
- [ ] Reviewed `-parallelism` and concurrently running pipelines.
- [ ] Verified live resource state when a previous apply timed out.
- [ ] Captured request IDs/logs needed for investigation without exposing secrets.
- [ ] Ensured CI job time covers the full operation and post-checks.

## 27. Best practices

Consult documentation for the exact provider version and resource before configuring timeouts, retries, or quotas. Derive operation timeouts from observed provisioning metrics; distinguish them from HTTP request timeouts, polling deadlines, state lock timeouts, and CI job timeouts. Apply bounded retries with backoff and jitter for transient errors; resolve validation, permission, or quota failures before retrying.

When throttling strikes, inspect provider retry behavior, lower concurrency thoughtfully, and coordinate quota-sharing pipelines. After an ambiguous timeout, check operations, cloud inventory, and Terraform state before re-issuing creates. Measure success rates, retries, operation durations, and quota usage after every change so adjustments remain evidence-driven.

Managing timeouts, retries, and quotas per provider documentation keeps Terraform pipelines reliable while surfacing genuine errors early. Proper configuration does not mean stretching every deadline—it means matching limits to API semantics, resource lifecycles, and operational realities.

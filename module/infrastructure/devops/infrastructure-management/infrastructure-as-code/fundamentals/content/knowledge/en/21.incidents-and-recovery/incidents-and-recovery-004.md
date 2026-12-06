# Retry Only Appropriate Operations and Control Side Effects

When an IaC deployment command or an API call fails, the common reflex is to run it again. That can quickly recover from a transient network glitch, yet it can also create duplicate resources, send notifications multiple times, issue unintended new credentials, or repeat a change that already succeeded on the service side. A timeout message does not always mean the operation never happened.

In distributed systems, a client can send a request, the server executes the change, and the response is lost on the return path. The client only sees a timeout and does not know the outcome. If a resource creation command is re-sent and the API does not support idempotency, the second attempt can create an extra object or trigger a conflict. Therefore, before retrying, classify the error, identify side effects, check safe repeatability, and bound the number of attempts.

The core rule is **retry only when there is reason to believe the error is recoverable and the subsequent execution will not cause unintended side effects**. When the outcome is unclear, query or reconcile state before re-sending a write operation.

## What Is a Retry and Why Does It Carry Risk?

A retry is re-executing an operation after the previous attempt did not return the expected outcome. Retries help overcome transient failures such as throttling, dropped connections, or brief service overload.

However, retries also increase request volume and can repeat side effects. For example:

- Re-sending a VM creation request may create a second VM if the first succeeded yet its response was lost.
- Re-sending a payment request may charge twice if the API lacks an idempotency key.
- Re-sending an email may deliver multiple identical copies.
- Re-running a user provisioning script may create duplicate accounts or grant permissions repeatedly.
- Re-running `terraform apply` while the previous apply is still running can cause state lock conflicts or race with provider operations.
- Retrying a delete operation may return "not found" on the next attempt even though the first delete succeeded.

Retrying does not automatically make an operation safe. Safety depends on operation semantics, how the API handles duplicate requests, and the ability to determine post-error state.

## Distinguish Operation Types Before Retrying

### Reading Data vs. Writing Data

Read operations can generally be retried more safely because they do not alter state on the target system. For example, querying VM status, reading tags, or fetching resource metadata can be retried on transient network errors.

Write operations can produce side effects: creating, updating, or deleting resources, sending emails, granting permissions, or creating transactions. Do not assume write operations are safe to retry. Know whether the API supports idempotency keys, conditional requests, unique constraints, or status lookup mechanisms.

| Operation type | Example | How to handle on timeout |
| --- | --- | --- |
| Read-only | GET resource, read inventory, fetch job status | Typically bounded retry with backoff for transient errors |
| Idempotent write | PUT setting configuration to a fixed value | Can retry with same target and payload while understanding API semantics |
| Write with idempotency key | Create operation with a unique key supported by the API | Retry with the exact same key and payload per API contract |
| Write without deduplication | POST creating a resource or sending a notification | Check state first; do not re-send blindly |
| Destructive operation | Delete database, destroy stack, revoke credentials | Verify outcome and follow approval workflow; do not auto-retry arbitrarily |

HTTP methods can suggest semantics yet are not enough to guarantee safety. A POST endpoint may support an idempotency key; a PUT endpoint may trigger secondary side effects. Always check the API contract and service documentation.

### Repeatable Operations vs. Execute-Once Operations

An idempotent operation reaches the same final state after one or multiple executions of the same request. For example, "set replica count to 4" is typically idempotent if the API simply sets the desired value. "Increment replica count by 1" is not idempotent because each run adds another replica.

Similarly:

- `ensure bucket versioning = enabled` can be designed to be idempotent.
- `create another bucket` is usually not idempotent if each call generates a new name.
- `set IAM policy to this document` can be idempotent when content is deterministic.
- `append a new statement to policy` can create duplicate statements if unchecked.
- `set desired capacity = 5` differs from `increment capacity by 1`.

Prefer operations that declare target state over relative operations based on an unknown current state.

## Classify Errors: Which Errors Are Retryable?

Not every error is transient. Retrying a misconfiguration, missing permission, or missing resource typically just repeats the same failure and adds load.

| Error group | Example | Handling direction |
| --- | --- | --- |
| Transient network error | Connection reset, DNS timeout, transient network failure | May retry with backoff; for writes, verify outcome first |
| Throttling/rate limit | HTTP 429, API throttling | Honor `Retry-After` if present; backoff and jitter |
| Temporary service unavailability | HTTP 503, some 5xx errors | Bounded retry if allowed by service contract |
| Authentication error | Expired credential, invalid token | Refresh identity/credential via standard mechanism, then controlled retry |
| Authorization error | AccessDenied, Forbidden | Do not retry repeatedly; fix policy or identity after verification |
| Input error | Validation error, bad format, missing field | Fix request; retrying with same input will not help |
| State conflict | 409 Conflict, state lock, version mismatch | Read fresh state, reconcile, or wait for owner; do not retry blindly |
| Not found | 404 or resource absent | Verify ID, account, region, and state; may be the result of a prior delete |
| Unknown outcome | Timeout after sending write command | Query operation/resource and reconcile before re-sending |

Specific error codes depend on the API. For example, 5xx errors are often transient, yet not every 5xx guarantees the request was never processed. Some services return an error after an operation started or partially completed.

### Separate Transient Errors from Permanent Errors

Transient errors are likely to resolve after waiting: throttling, service unavailable, or brief network disruptions. Permanent errors require changing inputs or permissions: wrong resource ID, policy denial, invalid configuration, or unsupported API action.

If unsure whether an error is retryable, check API documentation and record the error code, request ID, and operation ID. Avoid writing "retry on all errors" logic because it masks configuration bugs and can trigger a retry storm.

## A Timeout Does Not Mean the Operation Never Happened

This is the most critical scenario for write operations.

```text
Client sends resource creation request
          |
          v
Server receives and processes request
          |
          v
Resource is created successfully
          |
          v
Response is lost on the network
          |
          v
Client sees timeout and does not know outcome
          |
          +--> Blind retry may create a second resource
          |
          +--> Query/reconcile to determine outcome first
```

The client only knows it did not receive a response within the deadline. It does not know whether the server received the request, how far processing got, or whether changes were committed.

When encountering a timeout on a write operation:

1. Record the operation ID, request ID, idempotency key, or correlation ID if available.
2. Query the status API or inventory using known identifiers.
3. Check cloud audit logs or operation status if provided by the service.
4. Compare actual state against desired state.
5. If the operation already succeeded, record the result and do not recreate.
6. If definitely not executed, consider retrying per policy.
7. If status remains unknown, keep the operation in a pending/unknown state and investigate rather than sending infinite retries.

A well-designed system represents `unknown` or `pending` states instead of forcing every outcome into `success` or `failed`. This stops a client from treating a timeout as proof that the server changed nothing.

## Idempotency: The Foundation for Safe Retries

### Idempotency in APIs

An API may support an idempotency key: the client generates a unique key for one business intent and sends that same key on retries. The server stores the result or state tied to that key. On receiving a duplicate request with the same key, the server returns the prior outcome or continues the same operation per the API contract rather than producing new side effects.

Conceptual example:

```http
POST /v1/instances
Idempotency-Key: deploy-20261202-00421
Content-Type: application/json

{
  "name": "catalog-worker-01",
  "size": "small",
  "region": "ap-southeast-1"
}
```

If the response times out, the client can re-send the same idempotency key with the exact same payload if specified by the API. Do not generate a new key on each retry, because a new key may be treated as a brand-new resource creation request.

Idempotency keys must have clear scope and retention windows. An API may reject requests if the same key is reused with a different payload. Clients must keep the key stable across retries of the same operation and never reuse it for a different intent.

### Idempotency in Scripts

Scripts can build idempotency by:

- Using deterministic names/IDs for objects.
- Checking whether the object exists before creating.
- Comparing current configuration with desired configuration.
- Modifying only the differences.
- Using unique constraints or idempotency tokens if supported by the API.
- Storing operation records/checkpoints to recognize completed steps.
- Verifying post-operation state instead of trusting exit codes alone.

Checking "does the resource exist" requires enough detail to verify the right account, region, owner, and resource type. Checking only by name can mistake another team's resource for the one to manage.

### Idempotency in Databases

For record creation, unique keys or transactions can prevent duplicates. For instance, an operations table stores a unique `operation_id`; a transaction checks whether the operation was processed, writes the business change, and marks completion inside the same transaction.

Do not rely solely on in-memory caches or variables for deduplication if a process can restart or multiple workers process items concurrently. Deduplication records belong in shared storage with appropriate consistency guarantees.

### At-Least-Once, At-Most-Once, and Exactly-Once

In distributed systems, retries typically produce at-least-once semantics: requests may be sent multiple times until confirmation is received. Without retries, systems lean toward at-most-once at the risk of operations never executing.

End-to-end "exactly-once" is hard to guarantee across multiple systems and network boundaries. In practice, equivalent outcomes are achieved by combining repeatable delivery, idempotency, deduplication, transactions, and reconciliation. Verify the exact guarantees of each API or message broker rather than broadly claiming a pipeline runs exactly once.

## Controlling Retries with Backoff, Jitter, and Bounds

### Exponential Backoff

Exponential backoff increases wait intervals after each failure. For example, base delay grows exponentially:

\[
delay_n = \min(cap, base \times 2^n)
\]

Where `base` is the initial delay, `cap` is the maximum ceiling, and `n` is the retry count performed. Real implementations must guard against integer overflow and bound total duration.

### Jitter

If many clients retry on a fixed schedule, they can keep firing requests simultaneously after each interval and create traffic spikes. Jitter adds randomness to wait times to spread out requests.

A common approach is full jitter:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

When the server returns `Retry-After`, clients should honor that directive per the service contract while still applying overall time bounds and policy rules.

### Attempt Limits and Deadlines

Every retry policy should define:

- Maximum number of attempts.
- Maximum delay between attempts.
- Total operation deadline.
- Allowlist of retryable errors.
- Stop conditions when the caller cancels or the deadline expires.
- Handling of undetermined outcomes after the final attempt.

Never allow unbounded retries. An important request may need a short timeout and deferral to a later retry queue rather than blocking a worker indefinitely.

### Retry Budgets

A retry budget limits the extra request volume a system permits due to failures. For example, if the error rate spikes, the system can throttle retries to protect the service from being overwhelmed by retry traffic itself.

Retry budgets help prevent small faults from cascading into major outages. Track original request rates, retry request rates, average attempts, and the load share generated by retries.

## Avoiding Retry Storms and Stacked Retry Layers

A request may pass through multiple layers: application, SDK, proxy, service mesh, API gateway, and provider. If each layer independently retries multiple times, total requests can multiply rapidly.

For instance, if three layers each allow 3 attempts, one logical operation could generate up to 27 requests to the downstream service depending on nesting. This amplifies load and makes it difficult to identify which request caused side effects.

To keep this under control:

- Designate which layer owns primary retry responsibility.
- Read SDK/provider default retry settings before adding custom loops.
- Set an end-to-end deadline and propagate remaining time budgets downward.
- Avoid retrying simultaneously across all layers without justification.
- Use circuit breakers or load shedding when a service fails continuously.
- Track retry counts and request correlation IDs.

### Circuit Breakers

A circuit breaker temporarily halts sending requests to a service when the failure rate crosses a threshold. After a cooldown period, it permits a few probe requests in a half-open state to verify whether the service has recovered.

A circuit breaker differs from a retry: retries re-attempt a single operation; a circuit breaker decides whether new requests should even be sent to a failing dependency. Both mechanisms can work together to prevent overloading services.

### Bulkheads and Concurrency Limits

Bulkheads isolate resources allocated to each dependency or workload group. When an API slows down, the number of waiting workers is capped so the entire application's worker pool is not exhausted. Concurrency limits also curb simultaneous requests while a service is throttling.

## Controlling Side Effects in IaC Workflows

### Side Effects of Deployment Commands

An IaC command can:

- Create, update, replace, or delete resources.
- Modify IAM policies and access permissions.
- Generate or rotate credentials.
- Change network routes, DNS, or firewalls.
- Modify database parameters, storage, or backup policies.
- Call external APIs via providers or provisioners.
- Trigger downstream systems via events, webhooks, or controllers.

Consequently, retrying a deployment command is not equivalent to retrying a read command. Understand how providers and resources behave when requests are re-sent or when apply fails mid-run.

### Terraform Plan and Apply

`terraform plan` builds an execution plan from configuration, state, and provider-read information. Re-running plan is generally safer than apply because it mostly reads and computes, though data sources/providers still call APIs and plan outputs or artifacts can expose sensitive details.

`terraform apply` executes real changes. When apply hits an error or timeout, do not immediately re-run the same command before knowing how far the prior run progressed.

Proper handling workflow:

1. Determine whether the prior process/pipeline is still running.
2. Check state locks and operation status; never `force-unlock` while the old apply is active.
3. Read provider logs, request IDs, and the final error.
4. Check current state and actual resource status via provider/API.
5. Run a new plan so Terraform refreshes data and computes remaining changes.
6. Review create/update/replace/destroy actions before continuing apply.
7. If the new plan reflects desired state and is approved, execute via the standard apply workflow.

Do not assume a failed apply rolled back all operations. Some resources may have already been created or updated before the error occurred. Providers and Terraform may have recorded partial state; inspect instead of guessing and editing state manually.

### Do Not Use `force-unlock` as a Retry Button

State locks protect against concurrent writers modifying the same state. If a pipeline times out in the UI while the apply process is still running, `force-unlock` can let another writer start and create conflicts.

Consider `terraform force-unlock` only after verifying the lock belongs to a terminated operation, no active writer remains, and the exact lock ID is confirmed. Follow backend documentation and organizational runbooks. Never `force-unlock` simply because a command waited long on a lock or to retry faster.

### Lock Timeout Differs from Retrying Apply

`-lock-timeout` allows Terraform to wait to acquire a state lock for a specified duration. It does not make side-effecting apply operations idempotent and is not an automatic retry mechanism for failed applies.

Example:

```bash
terraform plan -lock-timeout=5m
```

This command waits up to the configured duration for the lock before failing. If the lock is not released, find the writer holding the lock and resolve per procedure rather than looping the command indefinitely.

### Saved Plans Can Become Stale

A saved plan is computed from state and data at creation time. If state or infrastructure changes before apply, Terraform may reject the old plan as stale. Do not try to bypass stale warnings or force old artifacts through.

Generate a new plan, inspect the updated changes, and re-obtain approval if contents or targets differ from the approved plan. Approvals must be bound to the exact plan artifact and environment.

## Retries for Providers and Cloud APIs

### Distinguish Provider Errors from Resource Errors

A provider may retry certain internal transient errors. However, not all resource operations share identical semantics. For instance, a resource creation API may return an operation ID and execute asynchronously; the client should poll the operation instead of re-sending a new creation request.

When reading logs, determine:

- Whether the API request was actually sent.
- Which request ID or operation ID the service returned.
- Whether the error occurred before the server received the request or after processing started.
- Whether the resource appears in inventory.
- Whether the provider has built-in retry/polling.
- Whether you can query by client token or stable name/ID.

Do not wrap Terraform in an outer shell retry loop if the provider already handles appropriate retries without understanding the consequences. An outer loop can trigger multiple logical applies, prolong locks, and obscure failures.

### Eventual Consistency

Some cloud API updates do not appear immediately across all read endpoints. After creating a resource, list or describe APIs may temporarily not return it, or an attribute may not have propagated across replicas.

In those cases, confirm via operation status, resource ID, or the endpoint designated in service documentation. Read retries with backoff may be appropriate; however, do not recreate the resource simply because a list query briefly misses it.

### Retrying a Delete Operation

Deletes can often be designed around "ensure the resource no longer exists," yet an API may return `NotFound` after a prior delete already succeeded. Scripts should decide whether `NotFound` counts as completion or error depending on the goal and API.

Before retrying a delete, verify the right resource ID, account, and region. Never run broad name-based or wildcard deletes in automated workflows without guardrails.

## Side Effects in Multi-Step Workflows

### One Step Succeeds, the Next Fails

A deployment workflow may consist of creating networking, creating a database, provisioning IAM, deploying an application, and updating DNS. If step four fails, the first three steps may already be complete. Re-running the entire workflow blindly can duplicate or alter things that are already right.

Design workflows with per-step state, operation IDs, checkpoints, and resume capability. When retrying, re-run only steps safe to retry; completed steps should be verified and skipped.

### Sagas and Compensating Actions

For distributed workflows lacking global transactions, a Saga pattern can be used: each step has a compensating action to run if a subsequent step fails.

For example, if creating a reservation succeeds yet payment fails, the system can cancel the reservation. However, compensation does not always fully reverse the original effect. A sent email cannot be "unsent"; a database migration may be irreversible once new data is written.

Before automatically running a compensating action, determine:

- Which steps completed and their evidence.
- Whether the compensating action is safe and idempotent.
- Whether irreversible data or side effects exist.
- Whether manual approval or a runbook is required.
- How the workflow proceeds if compensation itself fails.

### Transactional Outbox and Deduplication

If a database change must emit an event, a transactional outbox can write the business change and the event inside the same transaction. Workers reading the outbox may publish the event more than once; consumers must deduplicate by event ID or operation ID.

This pattern closes the gap between committing data and publishing events, yet consumers still must handle duplicate delivery. Do not assume a message broker or network guarantees end-to-end once-only processing.

## Designing a Retry Policy

A retry policy should be explicitly declared rather than letting each script pick arbitrary counts and wait intervals.

| Property | Question to answer | Illustrative config example |
| --- | --- | --- |
| Retryable errors | Which error codes are recoverable? | 429, select 5xx, connection reset |
| Max attempts | Maximum number of tries? | 4 attempts total |
| Initial delay | How long is the first wait? | 500 ms |
| Backoff | How does wait time grow? | Exponential |
| Jitter | Are clients spread out? | Full jitter |
| Maximum delay | Maximum wait per interval? | 8 seconds |
| Deadline | Total maximum duration for operation? | 30 seconds |
| Idempotency | Is there a deduplication key or mechanism? | Stable operation ID |
| Reconciliation | How is outcome verified? | Query resource/operation status |
| Exhausted behavior | What happens when retries run out? | Mark unknown/failed, alert, and escalate |

Numbers are illustrative only. Pick values based on SLAs, dependency timeouts, API limits, and side-effect severity. Do not reuse the exact same retry policy across read operations, resource creation, and data deletion.

### Bounded Retry Pseudocode Example

```text
function execute(operation):
    key = stable_id_for(operation)

    for attempt in 1..MAX_ATTEMPTS:
        result = call_api(operation, idempotency_key=key)

        if result.success:
            return result

        if result.is_ambiguous:
            state = query_operation_or_resource(key)
            if state.completed:
                return state.result
            if state.pending:
                wait_and_poll(state.operation_id)
                continue
            if state.unknown:
                return NEEDS_RECONCILIATION

        if not result.is_retryable:
            return FAILED

        if deadline_exceeded():
            return TIMED_OUT

        sleep(exponential_backoff_with_jitter(attempt))

    return RETRIES_EXHAUSTED
```

This is pseudocode. Real APIs may lack idempotency keys or operation queries. In those cases, build suitable deduplication or reconciliation mechanisms, or require operator decisions before re-sending writes.

## Bash Example: Retry Reads, Never Blindly Retry Writes

The example below illustrates polling the status of a previously created operation. It only retries the status read command and stops if the operation fails or exceeds polling attempts.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${OPERATION_ID:?OPERATION_ID is required}"

max_attempts=6
attempt=1
delay=2

while (( attempt <= max_attempts )); do
  status="$(cloudctl operation get \
    --id "$OPERATION_ID" \
    --query status \
    --output text)"

  case "$status" in
    SUCCEEDED)
      echo "Operation completed: $OPERATION_ID"
      exit 0
      ;;
    FAILED)
      echo "Operation failed: $OPERATION_ID" >&2
      exit 1
      ;;
    PENDING|RUNNING)
      ;;
    *)
      echo "Unknown operation status: $status" >&2
      exit 2
      ;;
  esac

  if (( attempt == max_attempts )); then
    break
  fi

  sleep "$delay"
  delay=$(( delay * 2 ))
  if (( delay > 16 )); then delay=16; fi
  attempt=$(( attempt + 1 ))
done

echo "Operation status polling timed out: $OPERATION_ID" >&2
exit 3
```

`cloudctl` is a hypothetical command for illustration, not a specific vendor CLI. The script above does not re-send a resource creation command; it only polls an existing operation ID. In production environments, add jitter, 429/5xx handling, an overall deadline, account/project verification, and a way to distinguish query failures from operation status.

## Observability and Alerting for Retries

Retries must be measured. Logging only the final error hides how many extra requests the system generated or which dependencies are degrading.

Record:

- Operation ID, request/correlation ID, and resource ID.
- Operation name and target dependency.
- Attempt count, wait intervals, and total duration.
- Error code and retryable/non-retryable classification.
- Final outcome: success, failed, pending, or unknown.
- Idempotency key as a non-sensitive identifier if permitted.
- Pipeline run, deployment ID, and environment.

Do not record secrets or sensitive payloads in retry logs. Track metrics such as retry rate, attempts per operation, retry exhaustion, timeouts, throttling, and percentage of unknown outcomes. A spike in retries can signal an overloaded dependency or a configuration bug.

## Runbook When an IaC Operation Fails

When a deployment pipeline fails or times out, proceed in order:

1. **Halt automatic retries if write outcome is unclear.** Avoid multiple jobs continuing to send the same operation.
2. **Identify running operations.** Check pipeline processes, provider operations, cloud request IDs, and state locks.
3. **Verify target.** Check account/project, region, backend, state key, workspace, and resource ID.
4. **Read and classify error.** Separate transient network/throttling/service issues from permission/input/conflict errors.
5. **Cross-check actual state.** Query resources, operation status, cloud audit logs, and Terraform state.
6. **Assess occurred side effects.** Determine which resources were created/updated/deleted and the impact on workloads/data.
7. **Choose action.** Retry appropriate operations; reconcile; resume workflow; execute compensating action; or escalate to an operator.
8. **Generate a new plan if needed.** With Terraform, refresh and review a fresh plan before applying further; do not reuse stale plans.
9. **Verify post-recovery.** Check resource status, health checks, logging, backups, and drift.
10. **Document root cause.** Save operation IDs, request IDs, retry counts, side effects, and handling decisions.

### When to Stop and Escalate

Escalate to an operator or incident commander when:

- It cannot be determined whether a prior write succeeded.
- There is risk of deleting data or replacing stateful resources.
- A state lock belongs to an operation with an unknown state.
- Multiple writers are modifying the same resource concurrently.
- Retries have exceeded budget or are generating heavy load on a dependency.
- Credentials, IAM policies, or networks were modified unexpectedly.
- Compensating actions may cause greater side effects.

Never use retries to mask a situation requiring a business decision or incident investigation.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Retry all errors | Repeats permanent errors and increases load | Classify errors and allowlist retryable errors |
| Retry immediately without waiting | Triggers retry storms and heavier throttling | Exponential backoff, jitter, and retry budgets |
| Generate a new idempotency key each attempt | Server treats every attempt as a new operation | Keep key stable for the same intent |
| Treat timeout as definite failure | Creates duplicate resources or side effects | Query/reconcile before re-sending |
| Retry at multiple layers | Request count multiplies exponentially | Pick one primary retry layer, propagate deadlines |
| Re-run `terraform apply` immediately | Lock conflicts or executing unreviewed actions | Verify operation/state, then generate a new plan |
| Force-unlock while apply is running | Two writers may update state concurrently | Verify owner and process before unlocking |
| Ignore 403/validation errors | Wastes requests without fixing cause | Fix permissions or inputs first |
| Fail to store operation IDs | Unable to check outcomes after timeouts | Log correlation and operation metadata |
| Trust checkpoints without checking reality | Misses steps altered after checkpoint | Reconcile checkpoints with resource state |

## Checklist for Designing Retryable Operations

- Is the operation a read, set-state, create, update, or delete?
- Does the API document retry semantics and idempotency?
- Is there a stable idempotency key or unique operation ID?
- Is the same key reused with the exact same payload across retries?
- On timeout, is there a way to query the operation/resource to determine outcome?
- Are transient errors, permanent errors, and conflicts distinguished?
- Does backoff include exponential growth, jitter, cap, and respect `Retry-After`?
- Are max attempts, total deadline, and retry budget defined?
- Do application, SDK, proxy, and provider layers have overlapping retries?
- Are concurrency limits, locks, or deduplication present when multiple workers run concurrently?
- Are side effects reversible; have compensating actions been tested?
- Do logs include operation ID, request ID, attempts, and outcome without leaking secrets?

## Checklist for Handling IaC Deployment Failures

- Is the old pipeline/apply still running or stopped?
- Which operation owns the state lock and is a writer still active?
- Are backend, workspace, account, and region correct?
- Did the provider/API partially create or update resources?
- Does state reflect completed resources?
- Should operation status or cloud audit logs be queried before retrying?
- Does the retry use the same idempotency key/operation ID if required by the API?
- Is a new plan needed because state or infrastructure changed?
- Does the new plan have unexpected destroy/replace or side effects?
- Were data, backups, IAM, and networking verified post-recovery?
- Have retry counts and error causes been documented?

Retry is a recovery tool, not a default response to every error. By properly classifying errors, designing for idempotency, checking status after timeouts, bounding backoff, and controlling side effects, teams can retry truly safe operations without duplicating changes or widening incidents. For IaC, that means verifying state and actual resources before re-applying, using only valid plans, and always reviewing the impact of the next execution.

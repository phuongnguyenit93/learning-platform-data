# Retrying After Failures and the Limits of Automatic Retries

An Infrastructure as Code (IaC) deployment can fail due to flaky networks, temporary API unresponsiveness, rate limits, state conflicts, or a resource failing to meet requirements. When this happens, teams often want to re-run to reach the desired state. Re-running can be safe if the operation is idempotent and the tool accurately understands the current state. However, if the prior run already created part of the resources, triggered a side effect, or completed on the service side while the response was lost, the next run may create duplicates, overwrite data, or cause outages.

To handle this properly, distinguish **retry** (re-attempting a single operation or request), **rerun** (re-running a step or the entire workflow), and **reconciliation** (comparing actual state against desired state and bringing them into alignment). These concepts are related but not interchangeable.

In the DEVOPS_IAC_FUNDAMENTALS module, idempotency and convergence are foundational for reproducing infrastructure consistently. They guide how modules, providers, CI/CD workflows, and state management are designed so teams can recover from errors while keeping impact under control.

## 1. How Do Retry, Rerun, and Reconciliation Differ?

**Retry** means resending a failed request or re-executing a failed operation. For example, a client calls a resource-creation API, receives a transient error, waits for an interval, and resends the request.

**Rerun** means re-executing a broader stage, such as re-running a CI job or an apply command after a deployment step was interrupted. A rerun may re-invoke multiple operations that already succeeded in the previous attempt, depending on how the tool and pipeline persist progress.

**Reconciliation** is the process of reading actual state, comparing it with desired state, and determining the changes needed for the two states to converge. Declarative IaC tools typically perform a form of reconciliation when planning and applying changes.

A retry may happen inside a provider without the operator seeing it. A rerun may invoke multiple APIs again. Reconciliation may conclude that no changes are needed, or discover that a resource was already created even though the previous run reported an error.

| Activity | Scope | Primary Question |
| --- | --- | --- |
| Retry | A single request or operation | Should this operation be re-sent after waiting? |
| Rerun | A job, deployment step, or full apply | Will re-running the workflow repeat or undo effects that already happened? |
| Reconciliation | Actual state versus desired state | What needs to be done to bring the system back to the declared state? |

Do not assume a successful retry means the entire deployment completed. Nor assume a rerun will automatically fix every half-finished state. Before running again, determine which operations already occurred and whether the tool can observe them.

## 2. Idempotency: Repeating Operations Without Multiplying Effects

An operation is **idempotent** if executing it once or multiple times with the same inputs leads to the same observable outcome. It can be expressed as:

\[
f(f(x)) = f(x)
\]

For example, an operation setting a server size to medium can be repeated many times. After the first execution, the server is already medium; subsequent runs require no further change.

Conversely, an operation increasing the number of servers by one unit on each call is not idempotent. Sending the request twice can scale from two servers to four instead of keeping it at three.

### 2.1. Declaring Desired State Rather Than Incremental Actions

In declarative IaC, teams describe the desired outcome, such as:

~~~hcl
resource "example_service" "api" {
  name     = "api"
  replicas = 3
}
~~~

This configuration means the service must have three replicas. When the tool reads the actual state as three replicas, a subsequent apply typically makes no change to this attribute. If actual state drops to two replicas and the provider can observe that attribute, the tool can propose restoring the count to three.

Compare this with an imperative operation:

~~~text
increase_replica_count_by_one()
~~~

If this operation is invoked again after a lost response, the system may add yet another replica. The same operational intent expressed differently yields a different level of safety on re-execution.

### 2.2. Idempotency Depends on the Entire Execution Path

A configuration that looks idempotent at the IaC layer can still trigger non-idempotent effects in a lower layer. For example:

- A resource is declared by desired state, yet its provisioner runs a command appending a line to a file on every apply.
- A bootstrap script creates a new user with a random name on every run.
- An API creates a new resource on every request instead of updating one with a stable identifier.
- A deployment step sends an email, emits a notification, or triggers billing every time the job re-runs.
- A data migration performs an additive operation without recording that the migration already ran.

Therefore, review idempotency across modules, providers, APIs, bootstrap scripts, and application deployment steps. Idempotency is not merely a property of a single configuration line.

## 3. Convergence: Driving Actual State to Desired State

Convergence describes a system's ability to move gradually toward the desired state through one or more reconciliation and adjustment cycles. A reconciliation loop typically includes:

1. Reading actual state from the platform or authoritative state source.
2. Comparing that state against the desired configuration.
3. Identifying drift and required changes.
4. Applying changes according to dependency order.
5. Re-reading state to verify the outcome.

~~~mermaid
flowchart TD
    A["Desired state"] --> C["Reconcile"]
    B["Actual state"] --> C
    C --> D{"Converged?"}
    D -->|Yes| E["Verify and finish"]
    D -->|No| F["Generate remediation plan"]
    F --> G["Apply changes"]
    G --> H["Re-read state"]
    H --> C
~~~

For example, IaC code requires a security group to allow traffic only from the application network. An operator manually edits the rule to allow another source. On the next reconciliation run, the tool detects drift and proposes restoring the rule to the declared configuration.

Convergence is achieved only when the tool can read and manage the relevant attributes, permissions allow making changes, dependencies are ready, and no other actor continuously overwrites the state. If an external system keeps modifying the same attribute back, the two sides can create a change loop instead of converging.

### 3.1. Idempotency and Convergence Complement Each Other

Idempotency concerns the outcome when repeating an operation with the same inputs. Convergence concerns the process of bringing a system from its current state to its desired state. An idempotent operation makes each reconciliation cycle safer, but does not guarantee convergence by itself: the operation could fail forever, lack permissions, or fail to resolve dependencies.

Conversely, a workflow can converge even when individual operations are not idempotent if it tracks progress and prevents duplicate effects. However, that approach is more complex and requires careful design.

## 4. Classifying Errors Before Deciding to Retry

Not every error should be retried. First determine which category the error belongs to and whether the prior operation might have already completed.

| Error Class | Examples | Typically Appropriate Handling |
| --- | --- | --- |
| Transient | Network timeout, connection reset, temporary 5xx errors | May retry with limits after waiting |
| Rate limiting | HTTP 429, API throttling | Honor `Retry-After` if present, slow down, and retry within limits |
| Conflict or busy | State lock held by another process, resource currently updating | Wait or resolve the conflict after identifying the owner |
| Invalid input | Wrong data type, invalid resource name, missing config | Fix configuration; retrying as-is rarely helps |
| Insufficient permissions or denied | 401, 403, policy blocking the operation | Fix identity or permissions via proper process; do not loop indefinitely |
| Missing resource or dependency | Wrong ID reference, dependent service not created yet | Check ordering, inputs, and dependencies |
| Quota or hard limit exhausted | Account out of VM quota or regional limits exceeded | Reduce demand, request quota increase, or choose another option |
| Unknown outcome | Client timed out, but API may have created the resource | Query state before resending create operations |
| Partial failure | Some resources updated while others failed | Reconcile state and infrastructure, then plan recovery |

An error code alone is not always enough to decide. For instance, HTTP 409 can signal a transient conflict or a logical conflict needing intervention. HTTP 404 may mean a resource does not exist yet, or it may indicate the wrong region or account. Inspect the response body, operation type, resource state, and API documentation.

## 5. Why Can Retries Cause Harm?

### 5.1. The First Request May Have Already Succeeded

A common scenario is when the API completes the operation, but the response fails to reach the client:

1. The pipeline sends a resource creation request.
2. The target service creates the resource successfully.
3. The connection drops before the client receives the response.
4. The client sees only a timeout and assumes the operation failed.
5. The client resends the resource creation request.

If the API creates a new resource per request, the retry may create a duplicate resource. This is an **indeterminate outcome**: the client does not know whether the first operation completed.

In this situation, look up by stable identifier, unique name, operation ID, or idempotency key if the API supports it. Once the resource is confirmed to exist, read its state and decide whether to update it, import it into state, or handle it via the tool's supported workflow.

### 5.2. Repeating Side Effects

A script may install a package declaratively, yet also send notifications, create external accounts, write data, or trigger another workflow. If that step re-runs, side effects can be duplicated.

For example, a command adding a user to an external system can create a new account on every run if it does not check identifiers first. A migration step adding to a balance or issuing a transaction can corrupt data if repeated.

To handle this, use upsert or set-state operations by stable identifier when the API supports them; record completed transaction IDs or migrations; and separate non-repeatable effects from routine reconciliation steps.

### 5.3. Retries Increase Load and Prolong Incidents

If many pipelines continuously retry while an API is overloaded, the extra traffic can slow recovery. Synchronized clients retrying at the exact same moment can also trigger load spikes.

Unbounded retries also keep jobs occupying workers, holding locks for too long, consuming quotas, or delaying other work. Therefore, every retry policy needs a maximum attempt count, total time cap, wait interval, and a stop mechanism.

### 5.4. Retries Can Mask Design Flaws

If a deployment step regularly fails due to missing dependencies, unready permissions, or bad configuration, increasing retry counts only delays surfacing the error. Retries are only appropriate when there is a reasonable basis to believe conditions will self-recover shortly.

Repeated failures require root-cause analysis: incorrect dependency ordering, missing health checks, overly short timeouts, insufficient quotas, provider bugs, or unsafe re-execution design.

## 6. Designing Bounded Retries

A retry policy should answer four questions: which errors are retryable, how many times at most to try, how long to wait between attempts, and when to stop for human review.

### 6.1. Exponential Backoff and Jitter

Exponential backoff increases the wait interval after each failure. A basic formula is:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where:

- \(d_0\) is the initial delay.
- \(n\) is the number of retries performed so far, starting at 0.
- \(d_{\max}\) is the maximum delay.

Jitter adds randomness to the wait interval so multiple clients do not retry simultaneously. A common approach is choosing a random wait between 0 and the computed backoff value. If the API returns `Retry-After`, the client should respect that guidance according to system policy.

Illustrative example with a one-second initial delay and an eight-second cap:

| Retry Attempt | Max Backoff Before Jitter |
| --- | ---: |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 onward | 8 seconds |

These numbers are illustrative only. Actual values should be based on service response times, timeouts, SLAs, and pipeline limits.

### 6.2. Limiting Attempts and Total Duration

A job should not retry forever. Cap the number of attempts, total duration, or both. Once the retry budget is exhausted, the job should stop with error details clear enough for operators to decide the next step.

Distinguish between per-request timeout and overall workflow deadline. An API call may have a short timeout, while waiting for a service to become ready takes longer. If each retry resets a timeout without an overall deadline, the pipeline may run far longer than expected.

### 6.3. Retry Only Safe-to-Repeat Operations

Before enabling automatic retries, verify:

- Does the API guarantee idempotency for this operation?
- Can the outcome be queried using an operation ID or resource identifier?
- If the response is lost after completion, will calling again produce additional effects?
- Does the provider handle error codes and unknown states properly?
- Are locks or concurrency limits needed when multiple processes run the operation?

If you cannot determine whether an operation completed and the API lacks idempotency keys, automatic retries may be unsafe. In that case, stop, inspect state via APIs or the console, and then decide how to proceed.

### 6.4. Circuit Breakers and Concurrency Limits

For a dependent service experiencing prolonged failures, a circuit breaker can pause sending requests after an error threshold. After a cooldown period, the system probes with a limited number of requests to test whether the service has recovered.

Limiting concurrent operations and queuing can prevent multiple pipelines from overloading APIs together. These mechanisms complement backoff; they do not replace error classification and retry limits.

## 7. Idempotency Keys and Operation Identifiers

Some APIs support idempotency keys: the client sends a unique key representing one logical operation. If the client resends the same request with the same key within the API's supported window, the service can return the prior result instead of executing a new creation.

Conceptual example:

~~~http
POST /resources
Idempotency-Key: deploy-2026-12-02-service-a-001
Content-Type: application/json

{
  "name": "service-a",
  "size": "medium"
}
~~~

The key must remain identical across retries of the same logical operation. A new operation must use a new key. Generating a new random key on every retry causes the service to treat each request as a separate operation and create duplicate resources.

Idempotency keys have their own constraints:

- The API must support and document how keys are handled.
- Keys may expire after a specific retention window.
- Services may validate request payloads; reusing a key with a different payload can be rejected.
- Keys must be persisted and passed consistently across retries, even if a CI job restarts.
- Keys do not replace verifying resource state and managing IaC state.

If an API does not support idempotency keys, use stable resource identifiers or create-or-update operations when offered by the API. However, watch for name collisions, ownership conflicts, and cases where a resource with the same name was created by another system.

## 8. Re-Running IaC After a Failed Apply

An apply run may create or update some resources and then fail at a subsequent step. State and actual infrastructure may no longer match the pre-run state. Recovery must be evidence-based.

### 8.1. Controlled Recovery Workflow

1. **Halt competing runs.** Ensure no other pipeline is applying to the same state or resource scope.
2. **Read logs and locate the failure point.** Record the last processed resource, error type, response code, and whether the request outcome is known.
3. **Inspect locks and state backend.** Check whether state is locked by a still-active process. Do not break a lock merely because a job shows failed; verify the lock-holding process has terminated.
4. **Reconcile state with the platform.** Read resource states via providers or APIs. Determine which resources were created, updated, deleted, or remain in progress.
5. **Classify each change.** Separate transient retryable errors, configuration fixes, permission issues, and indeterminate-outcome operations.
6. **Re-plan.** Use the tool's refresh and plan mechanisms to inspect remaining needed changes. Carefully review create, replace, and destroy actions.
7. **Handle unmanaged resources.** If a resource already exists outside state, use import or supported recovery workflows after verifying ownership and matching configuration.
8. **Re-run in a controlled manner.** Retry only operations confirmed safe; apply the new plan only after review.
9. **Verify convergence.** Re-read state, run policy checks, and execute smoke or integration tests.

### 8.2. Terraform Example

In Terraform, you can use a plan with refresh to see how providers re-read actual state. In certain situations, `terraform plan -refresh-only` shows discrepancies detected by providers and how state would be updated. This is a diagnostic and planning tool; inspect the output carefully before applying.

After reconciling, run `terraform plan` to see what Terraform intends to do. If a resource was created outside state, verify it is the right resource before considering `terraform import` or an `import` block. Never hand-edit state or delete resources just to make a plan look clean.

For example, suppose a VM creation API completed, but the client timed out before the provider recorded the result. If the VM is absent from state, the next plan may propose creating a new one. Before applying, the team must query the platform by name, ID, or operation ID to locate the created VM. If it belongs to this configuration, bring it into state through the proper workflow and replan.

Re-running `terraform apply` does not automatically guarantee all prior operations will be recognized. Safety depends on the provider, how the API processes requests, what was persisted to state, and any side effects outside the resource model.

### 8.3. Protecting State During Recovery

State is a crucial part of reconciliation. When multiple pipelines write state concurrently, one run can lose or overwrite updates just written by another. Use a locking-capable backend, read/write permissions, and appropriate backups.

If state is lost or corrupted, restore from a verified backup or use import workflows to rebuild resource mappings. Avoid creating a blank state and applying against existing infrastructure without a reconciliation plan, as the tool may mistake existing resources for resources to create anew.

## 9. Designing Scripts and Provisioners for Safe Re-Execution

Bootstrap scripts or provisioners are often where non-idempotent effects occur. Several principles reduce risk:

- Prefer commands setting the final state, such as ensuring a package is at a specific version, over commands that always install or create anew.
- Check state before creating auxiliary resources or writing data.
- Use stable names and identifiers for users, files, resources, and jobs.
- Record completed steps via inspectable state rather than relying solely on an in-memory job variable.
- Separate side-effecting operations—like sending notifications, issuing transactions, or migrations—from steps invoked frequently.
- If an operation cannot be safely repeated, add a pre-run verification step and a manual handling procedure for indeterminate outcomes.

For example, a script creating a directory can check if the directory exists and ensure proper ownership. A script appending configuration to the end of a file on every run will create duplicate entries. Replace that with managing the whole file from a template or updating an identified config block.

## 10. When Must Retries Stop and Require an Operator?

Automatic retries should stop when:

- Attempt counts are exhausted or the overall deadline is exceeded.
- The error cannot be fixed by waiting, such as misconfiguration or missing permissions.
- The outcome of a create or delete operation is unknown and cannot be queried safely.
- Duplicate resources, state conflicts, or multiple processes managing the same resource are detected.
- A change could cause data loss, replace critical resources, or disrupt service.
- Retries increase load, exhaust quotas, or prolong a dependency outage.

When stopping, the error message should state the failed step, affected resource, retry count, elapsed wait time, response code, verifiable state, and recommended next action. Logs must not contain secrets or sensitive data.

## 11. Checklist Before Enabling Automatic Retries

- Is the operation idempotent or does the API support idempotency keys?
- If the client loses the response, can the outcome of the first attempt be looked up?
- Which errors are treated as transient and which must stop immediately?
- Are retry counts, backoff, jitter, and overall deadlines bounded?
- Are `Retry-After` headers and service rate limits respected?
- Are concurrency limits and state locking enforced when multiple pipelines run?
- Do scripts, provisioners, or deployment steps have side effects?
- After a partial failure, does the workflow reconcile state against actual infrastructure?
- Is someone accountable for handling unknown outcomes or data-loss risks?
- After re-running, does the pipeline verify convergence and service health?

## Conclusion

Retries handle transient errors; reruns restart a step or workflow; reconciliation compares and drives actual state toward desired state. Idempotency makes repeating operations safer, while convergence additionally requires state observability, dependency handling, proper permissions, and control over external actors.

Automatic retries have limits. A timeout does not prove an operation never happened; an apply may have partially completed; an API may have created a resource despite a lost response; and scripts can repeat side effects. Therefore, recovery workflows must classify errors, apply backoff and retry budgets, check state and actual infrastructure, and generate a new plan before continuing. Only when post-deployment state is verified and required checks pass does the team have grounds to conclude the system has converged.

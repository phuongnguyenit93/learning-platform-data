# API Eventual Consistency and Resource Wait Times

When an Infrastructure as Code (IaC) tool sends a request to create or update a resource, the API may return success before every platform component sees the change. A read immediately after a write may fail to find the resource; a newly created service may not yet have received its network configuration or access permissions. This reflects **eventual consistency** and **asynchronous** provisioning operations.

If a pipeline assumes that a successful API response means the resource is ready for the next step, the workflow can fail intermittently. In the **DEVOPS_IAC_FUNDAMENTALS** module, understanding the lag between request acceptance, recorded state, and actual usability helps design safe waiting, retry, and convergence workflows while avoiding duplicate resources caused by unnecessary request retries.

## API Success Does Not Guarantee Resource Readiness

A resource management request typically passes through several milestones:

1. The client sends a create or update request.
2. The API validates and accepts the operation.
3. The platform persists the request or enqueues the job.
4. Internal services perform provisioning, configuration, and propagation.
5. The resource reaches an active state and related APIs can observe the new state.
6. Applications or dependent resources can consume that resource.

These milestones occur at different times. Depending on the API, the response may mean:

- **Synchronous completion:** the response indicates the operation completed per the API contract.
- **Accepted:** the API returns a code such as `202 Accepted` along with an operation ID or status URL.
- **Created but initializing:** the API returns an ID and a state such as `PENDING`, `PROVISIONING`, or `CREATING`.
- **Recorded but not yet propagated:** the API accepted the change, yet other endpoints or components cannot observe it immediately.

Always interpret responses according to the API documentation. A successful HTTP status code may only confirm the request was accepted; it does not automatically confirm the service is ready to serve traffic or that all replicas have updated.

## What Is Eventual Consistency?

**Eventual consistency** is a model in which an accepted change does not appear simultaneously across every replica or read endpoint. Given no new updates and normal system operation, replicas gradually converge to the same value.

For example, after creating a network resource, the creation API immediately returns an ID. Another query API might fail to find that ID briefly while data propagates. A `NotFound` read right after a write could be temporary propagation lag; it could also be a wrong ID, wrong account, wrong region, or a real error. Workflows must distinguish these cases before deciding to retry.

Some platforms expose provisioning states like `Creating`, `Updating`, `Succeeded`, `Failed`, or `Deleting`. These states help track progress, though their exact semantics and readiness guarantees depend on the service. A resource reporting successful provisioning may still require separate checks such as network reachability, health checks, or permission verification.

## Resource Wait Times and Readiness

**Wait time** is the duration a workflow spends waiting for a specific condition to be met. That condition should be explicitly defined, rather than sleeping for a fixed number of seconds and assuming everything is done.

Several readiness milestones can be distinguished:

| Milestone | Condition to Confirm | Example |
| --- | --- | --- |
| Request accepted | API has accepted the request | Received operation ID or resource ID |
| Resource visible | Query APIs see the object | Able to look up VPC or database by ID |
| Provisioning complete | Platform reports provisioning finished | `provisioningState = Succeeded` |
| Configuration propagated | Configuration propagated to relevant components | New routes or policies take effect |
| Service ready | Service passes operational checks | Health endpoint responds cleanly; database connection succeeds |

Not every task needs to wait for all milestones. Choose the condition matching the next dependent step. For example, subnet creation may only need the VPC to be visible and in a state permitting subnet creation; application deployment may require the service endpoint to be active and health checks to pass.

## IaC Dependencies Do Not Replace Readiness Checks

IaC tools typically build a dependency graph from references in configuration. In Terraform, referencing an attribute of one resource creates a dependency edge, ensuring the referenced resource's operation runs before the dependent resource's operation.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}
```

Terraform knows the subnet depends on the VPC and orders the operations. However, how long it waits after each API call depends on how the provider implements resource creation and the API contract. A provider may include a waiter for provisioning completion; for another service, creation may return sooner, leaving a subsequent verification step to discover the service is not yet ready.

`depends_on` likewise declares only dependency ordering between objects in the graph. It does not automatically perform health checks, guarantee all configuration has propagated, or replace waiters or readiness probes. If a later step requires a specific condition, represent that condition with an appropriate wait or check mechanism.

For example, a VM depending on a subnet will be created after the subnet, yet that does not mean the service inside the VM has booted. Similarly, creating a role before deploying a workload does not guarantee every authentication service sees the new permissions immediately.

## Designing Polling Instead of Fixed Waits

A simple approach is a fixed wait, such as `sleep 30`. This is easy to write but does not reflect actual state:

- If the resource is ready in 3 seconds, the workflow wastes 27 seconds.
- If the resource needs 90 seconds, the workflow proceeds too early at 30 seconds.
- When the platform is unusually slow, a fixed wait cannot distinguish still-processing from failed.

**Polling** checks the condition periodically and proceeds only when the desired state is reached or the timeout expires. Pseudocode example:

```text
deadline = current_time + timeout
delay = initial_wait

loop:
    status = query_resource_or_operation()

    if status is READY:
        proceed to next step

    if status is FAILED or terminal error state:
        stop and report error with context

    if current_time >= deadline:
        stop and report timeout

    wait delay
    increase delay with exponential backoff, capped at maximum
```

A practical polling policy should include:

- **Success condition:** a state or check clearly confirming the resource is ready.
- **Terminal failure condition:** unrecoverable error states such as `FAILED` or rejected operations.
- **Overall timeout:** a cap on total wait time so the pipeline does not hang indefinitely.
- **Increasing interval:** reduces API calls when resources take a long time to finish.
- **Jitter:** adds slight randomness to wait intervals so multiple clients do not poll in lockstep.
- **Rate limits:** respects quotas and `Retry-After` if provided by the API.
- **Diagnostic context:** logs operation ID, resource ID, final status, elapsed wait time, and latest error.

## Example of Polling with Exponential Backoff

The Python example below illustrates waiting on an operation. The `get_operation` function represents the platform's API client; in production code, implement it using the target service's endpoints and authentication.

```python
import random
import time


def wait_for_operation(get_operation, operation_id, timeout=300):
    deadline = time.monotonic() + timeout
    delay = 1.0
    max_delay = 15.0

    while True:
        operation = get_operation(operation_id)
        state = operation["status"].upper()

        if state in {"SUCCEEDED", "COMPLETED", "READY"}:
            return operation

        if state in {"FAILED", "CANCELLED", "REJECTED"}:
            raise RuntimeError(
                f"Operation {operation_id} ended in {state}: {operation}"
            )

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"Timed out waiting for operation {operation_id}; "
                f"last status={state}"
            )

        # Jitter avoids synchronized polling from many clients.
        sleep_for = min(delay * random.uniform(0.8, 1.2), remaining)
        time.sleep(sleep_for)
        delay = min(delay * 2, max_delay)
```

This is a skeletal example, not a ready-to-use client for every API. Success states, failure states, HTTP 429/5xx handling, and wait intervals must match the service's contract. Some APIs provide `Retry-After`; in those cases, honor it instead of choosing an arbitrary polling schedule. If an operation returns a resource ID rather than an operation ID, poll the resource read endpoint and inspect the resource's state.

## Distinguishing Request Retries from Status Polling

These two operations serve different purposes:

- **Request retry** resends an operation because the previous attempt may not have reached the server or hit a transient error.
- **Status polling** queries to see how a previously submitted operation is progressing.

Once an API returns an operation ID, generally poll that operation rather than resending a creation request. If a client times out before receiving a response, determine whether the API supports idempotency keys or request lookup mechanisms before resending a resource-creating request.

Not all errors should be retried. Authentication errors, invalid inputs, or missing permissions usually require fixing the root cause. Transient network errors, HTTP 429, or certain 5xx errors may be retried under a bounded backoff policy. Consult API documentation for exact classification; do not treat every `NotFound` immediately after creation as transient if the ID or query scope might be wrong.

## Example: Provisioning a Database Before Deploying an Application

Suppose a pipeline creates a managed database and then deploys an API that uses that database. A workflow lacking readiness checks might look like this:

```text
Send create database request
Receive request-accepted response
Read endpoint from response or query immediately
Deploy application
```

The application may start before the database finishes provisioning, DNS is published, or access permissions propagate. The result is connection errors during rollout.

A better workflow separates the conditions clearly:

```mermaid
flowchart TD
    A[Send create database request] --> B[Receive operation ID]
    B --> C[Poll provisioning status]
    C --> D{Provisioning succeeded?}
    D -- Not yet, in progress --> C
    D -- Failed or timed out --> E[Stop pipeline and report error]
    D -- Yes --> F[Read endpoint and connection details]
    F --> G[Check DNS, network, and access permissions]
    G --> H{Test connection succeeded?}
    H -- No --> I[Bounded wait or error handling]
    I --> G
    H -- Yes --> J[Deploy application]
    J --> K[Health check and post-deploy verification]
```

Provisioning completion and successful connectivity are separate conditions. If the database reports `Succeeded` yet connections cannot be established, the pipeline should apply a bounded wait policy or fail with sufficient diagnostic details.

## Using Appropriate Waiters and Readiness Checks

Before writing custom polling logic, check whether the tool or provider already includes waiters. Many SDKs offer waiters for common states; many IaC providers wait for resources to reach required states before returning. Leveraging built-in mechanisms avoids duplicating logic and benefits from the provider's API knowledge.

Then add readiness checks at the appropriate layer:

- **Control plane / management API layer:** resource exists and the operation completed.
- **Network layer:** DNS, routes, firewalls, and connectivity work.
- **Identity layer:** roles, policies, or tokens have taken effect in the target service.
- **Service layer:** endpoint returns expected health check responses.
- **Application layer:** workload is ready and basic functional checks pass.

In Kubernetes, readiness probes ensure the platform adds a Pod to serving endpoints only when the container meets application-declared readiness conditions. Readiness probes do not replace waiting for cluster provisioning or checking cloud provider management APIs; they check workload readiness inside the cluster.

## Timeouts, Limits, and Error Handling

Timeouts must fit service characteristics and pipeline time budgets. Overly short timeouts cause false failures during normal platform processing; overly long timeouts delay detecting real failures and tie up pipeline resources longer.

Distinguish:

- **Request timeout:** maximum time to wait for a single API call.
- **Operation timeout:** maximum time to wait for an entire create or update operation.
- **Readiness timeout:** maximum time to wait for practical usability conditions to be met.

These three limits can differ. A single API request should have a much shorter timeout than overall provisioning time; a polling loop repeats requests until the condition is met or the operation timeout expires. A separate readiness timeout can then govern endpoint or application checks.

When a timeout expires:

1. Record resource and operation IDs so operators can investigate.
2. Read the latest state if the API remains available.
3. Determine whether the operation is still running, failed, or unknown.
4. Do not blindly resend a creation request.
5. Allow the workflow to resume inspection or recovery via a separate controlled step.

A client-side timeout does not necessarily cancel the server-side operation. A request can continue executing after the pipeline stops waiting. Therefore, before retrying or re-running the entire pipeline, query the status of the previous operation or resource.

## Integrating with Terraform and CI/CD

In Terraform, providers are generally responsible for calling APIs and waiting for conditions supported by the resource implementation. Operators should read resource documentation and configure custom timeouts if available. Never assume all providers wait for the same readiness milestones or that all APIs share identical consistency semantics.

Some resources support create/update/delete timeout blocks. Illustrative syntax:

```hcl
resource "example_database" "app" {
  name = "orders-db"

  timeouts {
    create = "30m"
    update = "40m"
    delete = "30m"
  }
}
```

`example_database` here is an illustrative resource name, not a real resource from a specific provider. Use `timeouts` blocks and supported values only when confirmed by provider documentation. Increasing timeouts does not fix configuration, permission, or dependency errors; it merely gives the operation more time to complete.

In CI/CD, split workflows into stages with clear outputs and conditions:

1. Validate and test IaC configuration.
2. Generate a plan and review creates, replacements, and deletions.
3. Apply after policy-mandated approvals.
4. Wait for provisioning operations to complete per provider/API mechanisms.
5. Verify network, permission, and service readiness if the next step depends on them.
6. Deploy the application and run health checks.
7. Record operation IDs, resource IDs, wait times, and results for traceability.

Secrets used during connectivity checks must come from a secret manager or proper identity mechanism; never print passwords, tokens, or sensitive connection strings in pipeline logs.

## Common Mistakes

- **Using fixed `sleep` as proof of readiness.** Elapsed time does not prove a resource is ready. Check actual state or conditions.
- **Confusing request accepted with operation completed.** Read the API contract and poll operation IDs for asynchronous operations.
- **Confusing dependency ordering with readiness.** The IaC graph orders operations; service operational readiness requires dedicated checks.
- **Retrying creation after timeout without looking up the prior attempt.** The server may have created the resource even though the client missed the response.
- **Polling too aggressively.** This can exhaust quotas or increase load. Use backoff, jitter, and rate limiting.
- **Waiting indefinitely.** Every wait loop needs a timeout and clear error reporting.
- **Treating every read error as eventual consistency.** Wrong IDs, wrong regions, missing permissions, and config errors can also cause `NotFound` or query failures.
- **Checking only provisioning status.** A service may finish provisioning while DNS, networking, permissions, or the application remain unready.

## Self-Check Exercise

A load balancer creation API returns `202 Accepted` and an operation ID. After 10 seconds, querying the resource returns `NotFound`; after 25 seconds, the operation transitions to `Succeeded`, yet the health endpoint still does not respond.

| Question | Analysis |
| --- | --- |
| Should we resend the load balancer creation request upon receiving `NotFound` at 10 seconds? | No. Poll the operation ID first and verify the query scope; `NotFound` may occur because the resource is not yet visible. |
| Once the operation transitions to `Succeeded`, can we deploy the application immediately? | Not necessarily. Identify which condition the next step requires and verify the corresponding endpoint/health state. |
| What if the health endpoint still fails after timeout? | Stop with operation/resource IDs, final status, and check errors; do not create a second load balancer. |
| Why not simply wait 60 seconds? | The resource might be ready sooner or fail earlier; polling gives real signals and timeouts set an explicit bound. |

When designing dependent steps in IaC, clarify **whether you are waiting for the API to accept the request, for the resource to be created, for configuration to propagate, or for the service to actually become ready**. Selecting the right condition, using waiters or bounded polling, and querying state before retrying enable pipelines to handle normal lag while still catching real failures.

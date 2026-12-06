# Handling API Rate Limiting, Timeouts, and Eventual Consistency Errors

When Terraform creates or updates infrastructure, providers send requests to cloud platform APIs or external services. These requests can fail due to rate limits, timeouts, or reading stale data while the system is synchronizing changes. Consequently, a failed `terraform apply` does not necessarily mean the resource was not created; conversely, a successful apply does not guarantee every related read API immediately observes the new state.

In Terraform modules, being able to diagnose these scenarios helps operators distinguish transient errors from configuration errors, set appropriate wait limits, and recover state safely. One must consider the resource lifecycle, provider retry mechanisms, parallelism during an apply, and other pipelines sharing the same API.

## 1. Understanding the three common incident groups

### API rate limiting

Service providers typically limit the number of requests within a time window or the number of concurrent operations. Limits may apply per account, project, tenant, region, API type, user, or token. When thresholds are exceeded, the API may return HTTP `429 Too Many Requests`, sometimes accompanied by a `Retry-After` header. Some platforms use proprietary error codes or return `403` or `503` for throttling, so both the error code and response body should be read.

Terraform builds a dependency graph and can execute multiple independent operations in parallel. If a module creates hundreds of resources, bursts of requests can exceed quotas even when each individual resource is valid. Other concurrent pipelines or operators can also consume the same shared quota.

### Timeouts

Timeouts occur when a step does not finish within the allowed time. The API may be unresponsive, the network connection interrupted, the platform service taking longer to process, or Terraform failing to receive the final result before the provider or pipeline limit expires.

Importantly, a timeout does not prove the server-side operation failed. For example, the API may have received a database creation request and begun processing, while the response was lost in transit. Terraform sees a timeout even though the database may still be created successfully afterward. Re-running immediately without checking can trigger duplicate operations or name conflicts.

### Eventual consistency

Some distributed systems propagate updates across multiple components. After a write API returns success, another read API may not immediately see the change. This is eventual consistency: replicas or indexes converge to the same state after a delay.

For example, Terraform successfully creates an IAM role, yet listing roles or another service referencing that role does not see the new object yet. A data source reading immediately after creation may receive a not-found error even though the resource exists. This can be propagation delay rather than a missing dependency.

| Incident group | Common signs | First diagnostic question |
| --- | --- | --- |
| Rate limit / throttling | `429`, `TooManyRequests`, `Throttling`, `Rate exceeded`, or equivalent | How many concurrent requests are running and which processes share the quota? |
| Timeout | `context deadline exceeded`, request timeout, polling timeout, or dropped connection | Did the request reach the service and could the server-side operation still be running? |
| Eventual consistency | Creation succeeds but subsequent read returns `NotFound`, stale data, or unready state | Does the read API have propagation delay and does the provider have a state waiter? |

Messages are only directional indicators. Check the service's specific error code, request ID, timestamp, and provider logs before concluding the cause.

## 2. Reducing API pressure during parallel Terraform runs

By default, Terraform can execute up to 10 graph operations concurrently. You can reduce concurrency with the `-parallelism` flag:

```bash
terraform plan -out=tfplan
terraform apply -parallelism=4 tfplan
```

Reducing from the default down to 4 spreads out load during an apply. This is a useful operational measure when APIs have low quotas or modules create many independent resources. Test with a small value, observe throttling rates and deployment duration, and adjust incrementally.

`-parallelism` limits the number of concurrent graph operations within that Terraform process. It does not set an exact limit on the number of HTTP requests a provider emits inside a single operation, nor does it control other pipelines. If multiple workspaces or teams share a quota, coordinate concurrency limits in CI/CD, deployment schedules, or organizational orchestration.

State locking is also not an API rate limiter. State locks prevent multiple processes from modifying a single protected state simultaneously; different states can still send concurrent requests to the same API. Thus, a system with proper state locking can still hit throttling.

Before reducing parallelism, review module structure and dependencies. Do not add `depends_on` arbitrarily just to serialize everything: that eliminates parallelism, lengthens apply duration, and obscures true resource relationships. Use `-parallelism` or pipeline concurrency controls to intentionally throttle load.

## 3. Retries, backoff, and error classification

Retries suit transient errors where an operation can be safely retried. A common mechanism is exponential backoff: progressively increasing wait times after each failure, often adding jitter (random variation) so multiple clients do not retry at the exact same instant. If the response includes `Retry-After`, the client should respect that guidance within policy limits.

| Response type | Generally appropriate handling |
| --- | --- |
| `429` or provider throttling code | Wait per `Retry-After` if present; retry with backoff and bounded attempts |
| `408`, transient connection errors, or certain `5xx` | May retry with bounds if the operation is safe and provider treats it as transient |
| `400` from invalid configuration or parameters | Fix inputs; retrying the same request usually will not resolve it |
| `401` or `403` from auth and permissions | Check credentials, identity, policies, and permission scope; do not loop indefinitely |
| `404` immediately after creation | Verify eventual consistency delay and API behavior; do not assume every `404` is transient |
| Name conflict or resource already exists | Reconcile remote resource with state; decide whether to import, fix config, or resolve conflict |

Terraform providers typically have their own retry and polling mechanisms. How they are configured, which errors are retried, wait durations, and attempt counts depend on each provider and resource. Read the documentation for the exact provider version locked in `required_providers` and check changelogs on upgrades. Do not assume a similarly named retry attribute exists across all providers.

Do not wrap every Terraform command in an infinite retry loop. If the error is wrong permissions or configuration, re-running only adds load and slows diagnosis. If the API already created the resource but the response was lost, command-level retries can create duplicates. Let the provider handle retries for requests it understands, while operators re-evaluate state after uncertain failures.

## 4. Setting timeouts at the right layer

Timeouts exist at multiple layers, each controlling a different part:

1. **Connection or request timeout:** limits time to open a connection or wait for a single API response. Typically managed by the SDK or provider configuration.
2. **Resource operation timeout:** limits total time to create, update, or delete a resource, potentially including polling until the service reports completion.
3. **Pipeline timeout:** limits how long a CI/CD job or Terraform run is allowed to live.
4. **State lock wait timeout:** limits time spent waiting to acquire the state lock; does not extend API requests or resource creation time.

Some resources support a `timeouts` block. The example below uses `aws_instance`, a resource supporting create, update, and delete limits:

```hcl
resource "aws_instance" "worker" {
  ami           = var.ami_id
  instance_type = var.instance_type

  timeouts {
    create = "30m"
    update = "20m"
    delete = "20m"
  }
}
```

This block gives the provider extra time to finish the resource operation. It does not fix network errors, increase API quotas, or guarantee the service will succeed after 30 minutes. Support for `timeouts` and configurable operations is specific to each resource; if a resource schema does not support that block, Terraform will report a configuration error. Always check the resource documentation for the provider version in use.

`-lock-timeout=5m` only controls how long Terraform waits to acquire a state lock:

```bash
terraform apply -lock-timeout=5m
```

Do not increase `-lock-timeout` to handle API throttling or timeouts. Likewise, increasing resource timeouts does not help when credentials are wrong or the API keeps rejecting due to quota limits. Choosing the right layer makes wait limits meaningful and logs easier to analyze.

## 5. Handling eventual consistency in the Terraform graph

Terraform uses a dependency graph to determine operation order. Direct references to resource attributes usually create implicit dependencies:

```hcl
resource "aws_iam_role" "app" {
  name               = "app-runtime"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_instance_profile" "app" {
  name = "app-runtime"
  role = aws_iam_role.app.name
}
```

In this example, referencing `aws_iam_role.app.name` causes Terraform to create the role before the instance profile. However, a dependency only guarantees operation ordering in the graph; it does not force every read API across all platform components to see the change immediately after the create API returns.

If a resource depends on another resource without a direct reference expressing that relationship, `depends_on` can be used:

```hcl
resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = var.app_policy_arn
}

resource "aws_iam_instance_profile" "app" {
  name = "app-runtime"
  role = aws_iam_role.app.name

  # Only add when a real dependency is not already expressed.
  depends_on = [aws_iam_role_policy_attachment.app]
}
```

`depends_on` adds ordering in the graph. It is not a command to wait for API synchronization and does not make a read endpoint more reliable. If the API needs propagation time, check whether the provider has appropriate polling or retries; if the provider does not handle that scenario yet, consider a bounded wait step as a temporary workaround.

In some cases, the `time_sleep` resource from the HashiCorp Time provider can create an explicit wait interval:

```hcl
resource "time_sleep" "wait_for_role" {
  create_duration = "20s"
  depends_on      = [aws_iam_role.app]
}

resource "aws_iam_instance_profile" "app" {
  name = "app-runtime"
  role = aws_iam_role.app.name

  depends_on = [time_sleep.wait_for_role]
}
```

A fixed delay is only a fallback measure. If the system synchronizes in 2 seconds, 20 seconds causes unnecessary slowdowns; if the system takes 45 seconds, 20 seconds is still insufficient. Prefer state-based waiter/polling mechanisms provided by the provider. Only use `time_sleep` after confirming the error is caused by propagation delay, pick a bounded wait duration, and document the reason in configuration so it can be revisited.

Data sources should also be evaluated by when they are read. Terraform can read a data source during `plan` if inputs are already known, or defer until `apply` if it depends on values only available after resource creation. If the read API has not yet seen the new object, the data source may fail even when the dependency graph is correct. Identify which phase reads the data source, which inputs are unknown, and which API is returning stale data.

## 6. Recovering after a timeout or failed apply

When apply fails during an API operation, first determine the actual state of the resource on the provider side. Do not assume Terraform created nothing simply because the terminal reported a timeout. Follow this workflow:

1. Record the Terraform resource address, error timestamp, error message, request ID, and running operation.
2. Check the provider's console, API, or CLI tools to see whether the operation completed, is still running, or failed.
3. Read provider and service logs by request ID; distinguish throttling, network timeouts, auth errors, and state propagation errors.
4. Run a new plan to see what Terraform currently observes. Carefully read create, update, replace, and delete actions before re-applying.
5. If the resource already exists remotely but is not yet managed in state, verify the exact ID and resource address, then import it per the module's workflow.
6. If the operation is still running, wait for a stable state and refresh/re-plan before deciding the next step.

For example, if the API creates a security group but the response is lost, state may not record that security group's ID. A subsequent apply might try creating it again and hit a duplicate name error. In that case, reconcile the remote resource, configuration, and state; if the object is indeed the resource to be managed, import it into the appropriate Terraform address before continuing.

Do not directly edit the state file to manually insert IDs, and do not use `terraform state rm` as a generic error fix. Such state operations can cause Terraform to lose track of real resources or lead to unintended creation/deletion. Use controlled import and state management procedures, back up state per team policy, and review the plan after every change.

When needing to resynchronize existing information from the API, a refresh-only plan can show how external changes affect state:

```bash
terraform plan -refresh-only
```

Only apply refresh-only after understanding the proposed changes. Refresh updates Terraform's view of remote resources; it does not fix misconfiguration, does not make APIs converge faster, and does not replace importing when a resource is missing from state.

## 7. Collecting logs and diagnostic traces

When an error is hard to reproduce, enable Terraform logs during a controlled run. Example on a POSIX-style shell:

```bash
export TF_LOG=DEBUG
export TF_LOG_PATH=./terraform-debug.log
terraform apply -parallelism=4
```

In PowerShell, set environment variables for the current session as follows:

```powershell
$env:TF_LOG = "DEBUG"
$env:TF_LOG_PATH = ".\terraform-debug.log"
terraform apply -parallelism=4
```

Detailed logs may contain endpoint URLs, resource names, request payloads, or sensitive information depending on the provider. Restrict access, review and mask credentials/tokens before sharing, and unset log variables after investigating. Do not commit raw log files into public issues or source repositories.

When documenting an incident, save the following details:

- Terraform CLI version and locked provider versions.
- Workspace, account/project, region, and relevant resource addresses.
- Start time, error time, and operation elapsed time.
- HTTP code or service-specific error code, request/correlation ID, and secret-scrubbed messages.
- `-parallelism` value, number of concurrent deployment pipelines, and recent module changes.
- Resource state on the service side and post-incident plan results.

This data helps compare incidents across runs and determine whether quota limits, processing times, or synchronization delays vary with load.

## 8. Preventive and operational practices

A controlled deployment process should combine the following measures:

| Area | Recommended practice | Observable outcome |
| --- | --- | --- |
| Module design | Declare dependencies via references; avoid creating unnecessary resources | Clear graph, fewer redundant requests |
| API load | Choose appropriate `-parallelism`; coordinate concurrency across pipelines sharing quota | Throttling rate drops while deployment time remains acceptable |
| Retry | Use bounded retry/backoff per provider guidance; respect `Retry-After` when present | Transient errors recover without infinite retries |
| Timeout | Set resource timeouts to match actual processing times; keep pipeline timeouts wide enough | Operations have reasonable completion windows and terminate cleanly when exceeded |
| Eventual consistency | Prefer state-based waiters/polling; use fixed delays only when justified | Dependent resources proceed only once prerequisites are met |
| Recovery | Reconcile API with state before re-running; import existing resources when appropriate | No duplicate creation or lost resource management |
| Observability | Save request IDs, provider versions, timestamps, and scrubbed logs | Sufficient trace to find root causes and compare runs |

Before any major change, generate a plan and inspect the number of operations, replaced resources, and dependencies. When an apply hits an API error, identify the error category and remote status before deciding to retry. After recovery, monitor subsequent runs to see whether lowering parallelism, adjusting timeouts, or adding waiters actually solved the cause or merely delayed the symptoms.

## 9. Scenario exercise

A pipeline deploys 80 independent resources into the same project. Apply frequently fails with throttling messages during peak hours. Another team also deploys into that project. In another run, Terraform reports a timeout while creating a role; immediately afterward, a read API returns `NotFound`, yet tens of seconds later the role appears in the console.

Analyze and propose a handling plan:

1. What evidence helps confirm the first error is rate limiting rather than a configuration error?
2. Which `-parallelism` level would you test first, and which metrics would you measure to choose the next value?
3. Why might reducing parallelism in the current pipeline alone not fully solve the issue while another team is still deploying?
4. For the timed-out role creation, what needs to be checked before re-running apply?
5. Does `depends_on` guarantee the read API sees the role immediately after creation? Explain and state an appropriate workaround if the provider lacks the needed waiter.
6. When should a resource be imported into state, and why should state not be edited manually?

A sound plan must address API load, wait times, synchronization delays, and resource management state. No single timeout or `-parallelism` value fits every system; values should be grounded in quotas, actual processing times, shared pipelines, and provider behavior.

# API Rate Limits, Timeouts, and Parallelism Levels

When an Infrastructure as Code (IaC) tool creates or updates many resources, execution speed does not depend solely on the pipeline runner. Every operation must also call the provider's API, wait for the service to process it, and obey limits on request rates or resource counts. Sending too many requests at once can trigger API throttling errors; waiting too long can trigger timeouts; running too sequentially slows deployments even when resources do not depend on one another.

The dependency graph helps the tool identify which operations can run in parallel and which must wait. Setting appropriate parallelism limits, retries, backoff, and timeouts balances speed against stability. These settings must be evaluated alongside API quotas, concurrent pipelines, state locking, and failure recovery.

## 1. The Dependency Graph Controls Execution Order

Terraform constructs its dependency graph from resources, data sources, modules, and references in the configuration. Each node represents an operation or object to process; edges represent relationships where one node must wait for another node to finish.

For example, a virtual machine needs a subnet and a security group before it can be created:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.app_subnet_cidr
}

resource "aws_security_group" "app" {
  name   = "app-access"
  vpc_id = aws_vpc.main.id
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.app.id]
}
~~~

Terraform infers dependency edges from references such as `aws_vpc.main.id`, `aws_subnet.app.id`, and `aws_security_group.app.id`. The VPC must be created before the subnet and security group; the virtual machine must wait for the subnet and security group. The subnet and security group can be created concurrently once the VPC is ready.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet"]
    A --> C["Security group"]
    B --> D["Instance"]
    C --> D
~~~

This graph contains both sequential and independent nodes. If every operation runs one after another, wait times of independent branches accumulate. If operations run in parallel without limits, a surge of requests can hit the API simultaneously and exceed its serving capacity. The tool needs a parallelism limit to exploit independent branches in the graph while keeping load manageable.

### Implicit Dependencies and Explicitly Declared Dependencies

Implicit dependencies are inferred by Terraform from attribute references. This is usually best because data relationships are visible directly in the configuration.

When a behavioral dependency exists that cannot be expressed through a direct reference, the `depends_on` attribute can be used:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  depends_on = [
    aws_iam_role_policy_attachment.app
  ]
}
~~~

In this example, the virtual machine waits for the policy attachment to finish even though attachment attributes are not directly used in the instance configuration. Only add `depends_on` when there is a real relationship to wait on. Overly broad dependencies reduce the number of nodes that can run concurrently and can make `plan`/`apply` slower.

## 2. API Rate Limits and Quotas

Cloud providers typically limit the number of API requests within a time window to protect services and allocate resources. Limits may apply per account, region, service, API operation, caller identity, or a combination of those scopes.

Distinguish two types of limits:

- **Rate limit:** limits the number of requests in a time interval or allowed burst rate. Sending too quickly can cause temporary throttling.
- **Service quota:** limits the quantity of resources or capacity permitted, such as IP addresses, virtual machines, or load balancers. Retrying will not increase an exhausted quota.

For example, an API may allow a set number of requests per second. If Terraform simultaneously creates many resources and reads many data sources, request volume may exceed the limit. The service may return HTTP 429, `Throttling`, `RequestLimitExceeded`, or equivalent provider-specific responses.

Beyond rate limits, an operation may be rejected because a resource quota is exhausted. In that case, free existing resources, adjust the design, or request a quota increase via the provider's process. Increasing retries or slowing down requests will not resolve a hard quota limit.

### Sources of API Load

An IaC run can generate far more requests than the number of declared resources:

- Reading current state and refreshing resources.
- Reading data sources during the plan phase.
- Creating, updating, deleting, and checking resource status.
- Polling APIs to wait for asynchronous operations to complete.
- Reading metadata or checking permissions.
- Other pipelines operating in the same account or hitting the same API.
- Other tools such as autoscalers, controllers, and monitoring systems calling the same service.

Therefore, simply counting resources in code is insufficient to predict API load. One resource may require multiple requests; a wait operation can generate many polling requests.

### Example Throttling Scenario

Suppose a module uses `for_each` to create 80 security group rules. If many rules are processed concurrently, the provider may send a large burst of requests to the same API. At the same time, another pipeline is updating networking in the same account. The result can be some operations succeeding, some getting throttled, and the apply failing partially.

Terraform usually saves state for completed operations, yet resource status and provider results still require verification. Do not assume a failed apply means no operations took effect. Before re-running, inspect errors, state, and a fresh plan.

## 3. Tuning Parallelism in Terraform

Terraform provides the `-parallelism` CLI flag to cap the number of graph operations executed concurrently. The default is typically 10. You can lower this level when providers or APIs are prone to throttling:

~~~bash
terraform plan -parallelism=4
terraform apply -parallelism=4
~~~

Lowering parallelism reduces concurrent competing operations, though it also extends deployment time. Raising parallelism can shorten runs when many independent nodes exist, yet increases request bursts and resource contention.

The `-parallelism` option caps the number of graph operations Terraform executes concurrently; it is not an exact cap on individual HTTP requests. A provider or SDK may issue multiple internal requests per operation, and other pipelines or Terraform processes may still call the same API.

### Choosing an Initial Level

No single number fits every project. Start with a moderate setting and adjust based on observed data:

| Observed symptom | Adjustment direction |
|---|---|
| Frequent throttling/429 errors during bulk creation | Lower parallelism, inspect retries and load from other pipelines |
| API responds stably, runner waits long despite many independent nodes | Try increasing parallelism incrementally |
| Specific API operations throttle while others stay stable | Split deployment scope or adjust provider settings if supported |
| One slow dependent node stalls an entire branch | Inspect the dependency graph and that node's processing time |
| Multiple pipelines run concurrently on one account | Coordinate schedules or cap pipeline-level concurrency |
| Resource quota exhausted | Address quota or resource design; lowering parallelism is insufficient |

### Why You Should Not Use `depends_on` to Throttle Load

Adding artificial dependencies to force resources to run sequentially complicates the graph and obscures real relationships. If the goal is rate limiting, use the parallelism flag or pipeline/provider rate-limiting mechanisms. Use `depends_on` for genuine waiting relationships, not as an API throttle.

## 4. Retries and Backoff When APIs Temporarily Reject Requests

Some errors are transient and safe to retry: throttling, brief network glitches, overloaded services, or certain 5xx responses. Proper retries help operations ride out short service fluctuations.

However, not every error should be retried:

| Error type | Examples | Typically appropriate handling |
|---|---|---|
| Throttling | HTTP 429, ThrottlingException | Honor `Retry-After` if present, otherwise use backoff |
| Transient service error | HTTP 500, 502, 503, 504 | Bounded retry if the operation is safe to re-run |
| Transient network error | Connection reset, short timeout | Check operation status, then bounded retry |
| Authentication | HTTP 401, expired token | Fix or refresh credentials; blind retries will not solve it |
| Authorization | HTTP 403, AccessDenied | Fix policies or permission scopes |
| Invalid configuration | HTTP 400, validation error | Fix inputs or configuration |
| Service quota exhausted | QuotaExceeded or resource limit errors | Free resources or request quota increase |
| Resource conflict | ResourceAlreadyExists, conflict | Read actual state and resolve the conflict |

### Exponential Backoff

Instead of retrying immediately, the client waits progressively longer after each failure:

\[
t_n = \min(t_{\max}, t_0 \times 2^n)
\]

Where:

- \(t_0\) is the initial wait duration.
- \(n\) is the number of retries already performed.
- \(t_{\max}\) is the maximum wait cap per attempt.

For example, if the initial wait is 1 second, wait times can grow roughly 1, 2, 4, 8 seconds before hitting the cap. In practice, add **jitter** (randomization) so multiple runners do not retry simultaneously in lockstep.

If an API returns a `Retry-After` header, the client should respect that guidance within its retry policy limits. Every retry loop must cap either attempt count or total duration; otherwise, the pipeline could wait indefinitely.

### Avoiding Retry Amplification

If a pipeline, provider SDK, and wrapper script all perform their own retries, actual call counts can multiply exponentially. For instance, an inner layer retrying 5 times inside an outer layer retrying 5 times can produce far more calls than intended.

Establish which layer owns retries, the maximum attempt count, total duration, and logging behavior. For operations creating resources or mutating state, verify whether the provider uses idempotency tokens or mechanisms to detect whether an operation was already accepted. A timeout after sending a request does not prove the server never executed the operation.

Terraform providers and SDKs may implement their own retry/backoff logic for specific errors or API operations. Exact behavior depends on the provider and version; consult the corresponding documentation and logs. Do not assume every error from every API is automatically retried by Terraform.

## 5. Timeouts: Capping Wait Time at the Right Layer

Timeouts prevent steps from waiting indefinitely, but must be configured at the proper layer. An IaC workflow can have several kinds of timeouts:

| Timeout layer | What does it bound? | Example |
|---|---|---|
| DNS/connect timeout | Time to resolve names or establish a connection | Cannot reach endpoint |
| TLS handshake timeout | Time to complete TLS handshake | Slow proxy or endpoint response |
| HTTP request/read timeout | Time waiting for a response to one request | Unresponsive API |
| Resource operation timeout | Time waiting for create/update/delete operation to finish | Cloud resource provisioning |
| Polling/waiter timeout | Total time waiting for status condition | Instance transitioning to running |
| Pipeline/job timeout | Total duration a job or workflow is permitted to run | CI job times out |
| State lock timeout | Time waiting to acquire the state lock | Another apply holds the lock |

Too short a timeout can fail valid operations that take longer on the service side. Too long a timeout can tie up runners, state locks, and execution resources unnecessarily. Choose values based on real processing times and operational goals.

### Resource Timeouts in Terraform

Some provider resources support a `timeouts` block to configure wait durations for create, update, or delete operations. Illustrative syntax:

~~~hcl
resource "example_resource" "service" {
  name = "application-service"

  timeouts {
    create = "30m"
    update = "20m"
    delete = "30m"
  }
}
~~~

This illustrates the structure; not every resource supports all timeout fields. Always check documentation for the specific resource/provider before adding them. Some providers have their own defaults and may only support a subset of operations.

A resource timeout generally controls how long the provider waits for a lifecycle operation. It differs from the SDK's HTTP connection timeout and the overall pipeline timeout. Raising a resource timeout will not fix DNS, proxy, or blocked-connection issues.

### Timeouts and Asynchronous Operations

Many APIs accept a request, return an operation ID, and process work server-side. The provider continues polling to check whether the operation finished. If a timeout occurs, the resource may still be provisioning on the cloud side.

After a timeout:

1. Check logs to confirm whether the request was sent.
2. Look up the operation or resource by ID/name if available.
3. Inspect state and actual status on the platform.
4. Run a fresh `plan` to determine current state.
5. Re-run only after understanding whether the previous operation succeeded, failed, or is still in progress.

Never delete state or immediately create a new resource solely because an operation timed out. Doing so can sever the tool's link to a resource that actually succeeded.

### State Lock Timeout Is Not an API Timeout

Terraform may have to wait for a state lock because another process is operating on the same state. Lock wait duration can be configured with:

~~~bash
terraform apply -lock-timeout=5m
~~~

This option controls how long Terraform waits to acquire the state lock. It does not bound how long cloud APIs take to process resources. If the lock cannot be acquired within the allowed time, inspect the process holding the lock and operational procedures; do not run `force-unlock` blindly without verifying whether the lock is still actively in use.

## 6. Combining Parallelism, Retries, and Timeouts

These three mechanisms solve different problems:

- **Parallelism** controls how many operations can run simultaneously.
- **Retry/backoff** handles transient failures by retrying after an appropriate wait.
- **Timeouts** limit how long to wait for a connection, operation, or workflow.

Never substitute one mechanism for another. If an API throttles due to excessive concurrent load, merely increasing retry counts can prolong the pipeline while keeping load high. If an API is slow yet stable, lowering parallelism may not resolve a single resource timing out.

For example, an apply with 40 independent resources:

- Parallelism set to 4 to cap concurrent graph operations.
- Provider retries throttling errors using bounded backoff.
- Long-provisioning resources get appropriate timeouts if supported by the provider.
- The pipeline has a total timeout long enough for the full plan/apply and post-apply checks.
- State lock timeout is set separately to handle cases where another process holds state.

~~~mermaid
flowchart TD
    A["Terraform builds dependency graph"] --> B["Select ready nodes"]
    B --> C["Apply parallelism limit"]
    C --> D["Call provider/API"]
    D --> E{"Outcome"}
    E -->|Success| F["Update state and unlock dependent nodes"]
    E -->|Throttling or transient error| G["Bounded backoff and retry"]
    G --> D
    E -->|Permanent error| H["Stop and report error"]
    E -->|Timeout| I["Check remote operation status"]
    I --> J["Re-plan and decide next step"]
~~~

## 7. Multiple Pipelines Can Exhaust Quotas Even When Each Runs Slowly

The parallelism limit of one Terraform process does not coordinate other processes. Two pipelines each setting parallelism to 3 still generate six concurrent graph operations; add autoscalers or other tools, and total load climbs higher.

Furthermore, state locking only protects processes sharing the same state backend and locking mechanism. Two separate states can still call the same API in one account or region, consuming the same quota.

Organization-level load control strategies include:

- Capping concurrent deployment jobs in CI/CD.
- Staggering schedules across environments or accounts.
- Using concurrency groups to prevent pipelines from modifying the same resource scope at once.
- Splitting states along logical ownership boundaries while monitoring shared quotas.
- Using provider aliases or partitioning across accounts/regions when architecture permits.
- Monitoring throttling metrics and API usage to tune load levels.
- Coordinating with cloud administration teams when quota increases are needed.

Avoid splitting states too finely just to boost parallelism. Splitting states alters management boundaries, cross-state dependencies, and handoff processes; preserve the principle that each resource has one authoritative state.

## 8. Example: Tuning a Large Deployment

Suppose a module must create 60 virtual machines in one region. Each machine reads image metadata, creates an instance, attaches a volume, and waits for `running` state. The compute API begins returning throttling responses under concurrent requests.

A controlled response:

1. Save logs and the plan to identify which resources succeeded and which failed.
2. Check instance and volume quotas; verify whether the error is a rate limit or a resource quota.
3. Check whether other pipelines or autoscalers are hitting the same API.
4. Lower parallelism—for example, from default down to 4 or 3—and observe.
5. Confirm the provider retries throttling errors with bounded retries.
6. Check whether the resource `create` timeout covers realistic provisioning duration.
7. Run a new `plan` to identify remaining delta before continuing apply.
8. Track completion time, throttling rate, and retry counts to tune future runs.

Commands that can be used:

~~~bash
terraform plan -parallelism=4
terraform apply -parallelism=4
~~~

If errors persist, lower load further or cap concurrent CI jobs. If throttling stops yet some instances still take too long to become ready, investigate provisioning duration and resource timeouts. Do not raise timeouts to mask quota or permission errors.

## 9. Observing and Measuring Before Tuning

Do not choose parallelism or timeout values by guesswork. Gather metrics from Terraform, providers, CI/CD, and the cloud platform.

| Metric | Meaning | Decision use |
|---|---|---|
| Total plan/apply duration | Workflow completion time | Compare before/after tuning |
| Per-resource duration | Which nodes or resource types are slow | Identify bottlenecks in the DAG |
| 429/throttling error count | Severity of rate-limit breaches | Reduce bursts or coordinate load |
| 5xx error rate | Stability of the API service | Evaluate retries and deployment timing |
| Retry count and total wait time | Reliance on retries | Spot overloaded configs or unstable APIs |
| Timeouts by layer | DNS, connect, request, resource, or pipeline | Tune the right timeout |
| Concurrent job count | Total load from CI/CD | Set concurrency caps |
| Remaining quota | Permitted resource capacity remaining | Plan ahead or request quota increases |

Logs should capture API operation type, resource address, timestamp, duration, error code, and retry count. Never log tokens, private keys, secrets, or full payloads that may contain sensitive data. Use provider-returned request IDs to correlate with audit logs during investigations.

## 10. Safe Configuration Process

A practical process for configuring parallelism, retries, and timeouts follows these steps:

1. **Inspect the dependency graph:** review references, explicit dependencies, and independent branches.
2. **Inventory quotas and rate limits:** look up limits by API, account, region, operation, and caller identity.
3. **Measure a baseline:** run in a test environment with representative load; record duration, errors, and request counts if available.
4. **Set initial parallelism:** choose a conservative value fitting quotas and maximum concurrent pipelines.
5. **Define retries:** separate transient from permanent errors; use backoff, jitter, `Retry-After`, and total bounds.
6. **Set layered timeouts:** separate connect/request, resource operation, state lock, and pipeline/job timeouts.
7. **Test increasing load:** scale resource count or parallelism incrementally while watching throttling and completion times.
8. **Test mid-run failures:** verify re-run safety, state, and created resources before retrying the whole workflow.
9. **Document configuration:** record deployment parameters, rationale, and conditions for re-evaluation.
10. **Monitor periodically:** review quotas, provider updates, provisioning times, and concurrent pipeline counts.

In production, test changes to parallelism or retry limits on a small scope first. A setting that works smoothly for 5 resources can become unstable at 500 resources or when multiple teams deploy together.

## 11. Common Mistakes

**Increasing parallelism to speed up every deployment.** Higher concurrency can increase throttling, partial failures, and retry delays. Optimize based on API metrics and the dependency graph.

**Setting parallelism too low without checking the graph.** When most resources are independent, running nearly sequentially inflates total duration. Inspect dependencies before deciding.

**Using `depends_on` to force sequential execution.** This distorts the meaning of the graph and reduces parallelism. Use `-parallelism` or job concurrency caps for throttling.

**Retrying every error.** Permission errors, invalid inputs, and hard quotas do not resolve themselves after waiting. Classify errors before retrying.

**Retrying without jitter or bounds.** Multiple runners may fire retries in unison, amplifying load. Use jittered backoff and finite retry windows.

**Increasing timeouts to mask network errors.** Long timeouts do not fix DNS, routes, proxies, or firewalls. Identify the failing layer before changing numbers.

**Confusing resource timeouts with pipeline timeouts.** A resource may wait legitimately while the job gets killed by the overall limit. Set per-layer timeouts and ensure they align.

**Assuming a failed apply created no resources.** Some operations completed before the error, or the API accepted the request while the client timed out. Inspect state, plan, and platform before re-running.

**Forgetting load from other pipelines.** Capping parallelism in one Terraform process does not restrain other jobs hitting the same API. Coordinate concurrency at the CI/CD and account levels.

**Force-unlocking state just because a job looks slow.** The lock may still be held by an active process. Verify lock ownership and process status before intervening.

## 12. Summary

The dependency graph defines which operations can run concurrently. Parallelism caps active graph operations; API rate limits and quotas enforce provider-side limits; retry/backoff handles transient errors; timeouts cap wait durations at each layer.

Tune these mechanisms using the dependency graph, throttling telemetry, processing durations, quotas, and concurrent pipeline counts. Use bounded retries, separate transient errors from permanent ones, set timeouts at the proper layer, and inspect state after failures. This approach lets IaC exploit independent branches while keeping deployments stable and recoverable.

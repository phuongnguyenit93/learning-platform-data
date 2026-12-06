# Tuning -parallelism based on API limits and provider characteristics

Terraform executes resource operations according to its dependency graph. Independent operations can run concurrently; dependent operations must wait for upstream resources to finish. The `-parallelism` flag limits the number of graph operations Terraform processes concurrently in a single run. Its default value is `10`.

Increasing parallelism can reduce duration when there are many independent resources and provider/API capacity remains available. However, if cloud APIs enforce low rate limits, providers have long response times, or multiple pipelines target the same account, high concurrency can trigger throttling, retries, and failures. The right setting depends on provider characteristics, service limits, and metrics from actual runs.

## 1. Learning objectives

After this lesson, learners can:

- Explain how Terraform executes resource operations according to the dependency graph.
- Describe the meaning and default value of `-parallelism`.
- Distinguish concurrent graph operations from actual API requests.
- Recognize rate limits, throttling, retries, and signs of provider overload.
- Select parallelism based on API quotas, latency, dependency depth, and workload.
- Tune plan, apply, and destroy separately according to each phase's characteristics.
- Distinguish `-parallelism` from state locking and CI concurrency controls.
- Evaluate the impact of multiple workspaces/pipelines sharing one provider account.
- Measure performance in a controlled manner and adjust concurrency incrementally.
- Design a runbook for handling throttling and partial failures.

## 2. How Terraform executes in parallel

### 2.1. Dependency graph

Terraform builds a graph from resource references, data dependencies, provider configurations, and relationships declared via `depends_on`. The graph determines which operations must run first and which can run concurrently.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "app_a" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}

resource "aws_subnet" "app_b" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.2.0/24"
}

resource "aws_route_table" "app" {
  vpc_id = aws_vpc.main.id
}
```

`aws_vpc.main` must be created before the subnets and route table. Once the VPC is ready, the two subnets and route table are independent and can be processed concurrently if no other dependencies exist.

```text
                    VPC
                 /   |   \
                /    |    \
          Subnet A Subnet B Route table
```

### 2.2. Parallelism limits graph operations

`-parallelism=n` caps the number of graph operations Terraform processes concurrently during a graph walk. It does not force all resources to run simultaneously and never violates dependency ordering.

If the graph consists of a long dependency chain, most operations still run sequentially even with high concurrency. If the graph has hundreds of independent resources, concurrency can noticeably affect runtime.

### 2.3. Default value

Terraform CLI defaults to parallelism `10`. This can be adjusted using the `-parallelism` flag on supported commands such as `plan`, `apply`, and `destroy`.

```bash
terraform plan -parallelism=5
terraform apply -parallelism=5
terraform destroy -parallelism=2
```

The value must be a positive integer. `1` forces graph operations in the run to execute one at a time, which is useful when investigating provider/API throttling or intentionally reducing load.

### 2.4. Parallelism is not an exact API request count

A single provider graph operation may execute multiple API calls, polling loops, or retries before completing. Therefore:

- `-parallelism=5` does not mean the cloud API receives at most 5 requests.
- A long-running operation can occupy a slot while the provider waits for a resource to become ready.
- Retries can multiply API calls beyond the number of graph operations.
- Providers or SDKs may implement their own internal retry/concurrency mechanisms.

Use `-parallelism` as a concurrency throttle at the Terraform layer, not as an exact API quota configuration.

## 3. API limits and provider characteristics

### 3.1. Rate limits

Cloud APIs commonly limit requests along one or more dimensions:

- Account, subscription, or project.
- Region or endpoint.
- API service and operation type.
- Identity, tenant, or client.
- Requests per time window or concurrent in-flight requests.

Limits can differ across read, create, update, delete, and polling operations. A service may tolerate high read volumes while strictly throttling creation or mutation operations.

### 3.2. Provider latency

Providers call APIs and wait for results. One resource operation may encompass a create request, status polling, metadata reads, and readiness checks.

Latency traits affect how effective parallelism is:

- Fast, stable APIs can benefit from higher concurrency.
- APIs with long resource creation times can tie up operation slots for extended periods.
- Eventual consistency can force providers to retry or wait.
- Network latency or private endpoint congestion can prevent higher concurrency from improving throughput.

### 3.3. Provider retries and backoff

Providers/SDKs may retry upon receiving throttling, transient errors, or timeouts. Retry policies depend on the provider and version.

Backoff relieves pressure when APIs are overloaded. However, if concurrency remains too high, many operations can retry simultaneously and stretch out apply times.

Check provider documentation for available retry, timeout, or request behavior settings. Never assume all providers use the same algorithm or configuration variables.

### 3.4. Operations have different costs

| Operation | Common characteristics | Concurrency considerations |
|---|---|---|
| Data source/read | Many independent queries; may have separate read quotas | Monitor read throttling and refresh duration |
| Create | May provision resources and wait for completion | Monitor create quotas and wait times |
| Update | May trigger rollouts or control-plane changes | Limit when APIs or workloads are sensitive |
| Delete | May involve dependencies and asynchronous cleanup | Use cautious concurrency if delete quotas apply |
| Poll/wait | Many status requests over long durations | Review retries, polling intervals, and provider behavior |

Not all resources within the same provider have equal API cost. Certain resource types consume far more requests than others.

## 4. Signs that parallelism is too high

### 4.1. API throttling

Common symptoms:

- HTTP `429 Too Many Requests`.
- Provider errors such as `Throttling`, `Rate exceeded`, `TooManyRequests`, or quota-specific messages.
- HTTP `503` or transient service errors while many operations are running.
- Continuous retries, increasing wait times, or resource operation timeouts.
- Unstable plan/apply times even when HCL configuration is unchanged.

Exact error names vary by provider/API. Record the operation, region, resource type, and timestamp to pinpoint which quota is being hit.

### 4.2. Throughput stops improving

If raising parallelism does not reduce total duration, possible reasons include:

- The graph is predominantly a sequential dependency chain.
- Providers/APIs are throttling and retrying.
- Resource creation is waiting on control planes or external processes.
- The runner or network is the bottleneck.
- Other pipelines are consuming the same quota.

Higher concurrency does not automatically translate to higher throughput.

### 4.3. Errors appear outside Terraform as well

Excessive Terraform requests can affect other clients sharing the same account, subscription, project, or API quota. Monitor surrounding systems, not just logs from a single run.

### 4.4. Distinguishing throttling from configuration errors

Access denied, invalid parameters, quota exhaustion, resource conflicts, and throttling have distinct root causes. Lowering parallelism helps with rate limits, but will not fix an incorrect IAM policy or invalid resource configuration.

Read error codes and response details before choosing a remediation.

## 5. Choosing parallelism for a workload

### 5.1. Start from a baseline

Keep the default `10` as a baseline unless evidence warrants adjustment. Record:

- Total plan/apply/destroy duration.
- Number of resource operations and resource types.
- Throttling, retry, and timeout counts.
- API latency/error metrics if exposed by the service.
- Number of other concurrent pipelines/runs.
- Wait time caused by dependencies or resource provisioning.

Do not apply one fixed number across all modules or providers.

### 5.2. When to lower concurrency

Step concurrency down when throttling or transient errors appear:

```bash
terraform apply -parallelism=5
terraform apply -parallelism=3
terraform apply -parallelism=1
```

These are illustrative values for investigation, not universal quotas or recommendations. Change only one factor at a time and compare results.

### 5.3. When concurrency can be raised

You can try stepping up incrementally if:

- API metrics show remaining headroom.
- No unusual throttling or retries occur.
- The graph has many independent operations.
- The runner has sufficient CPU, memory, and network capacity.
- Other pipelines will not push aggregate load over quotas.

For example, testing `12` or `15` should only happen in an observable environment and time window. If latency/error rates rise or throughput fails to improve, revert to a stable level.

### 5.4. Different levels for plan, apply, and destroy

Plan typically reads many resources and data sources to refresh and compute proposed changes. Apply runs create/update/delete operations and polling. Destroy can issue bursts of delete requests or cleanup operations.

Thus, distinct settings may be appropriate:

| Phase | Factors to consider |
|---|---|
| Plan | Read API quotas, data source count, refresh latency |
| Apply | Create/update quotas, provisioning latency, retries |
| Destroy | Delete quotas, finalizers/cleanup, and dependency order |

You do not have to use the same value for every command. Base choices on each phase's metrics and risk profile.

## 6. Example concurrency selection

Suppose a root module creates many independent resources via a provider with relatively tight API quotas. The baseline of `10` triggers throttling during create operations.

| Run | Parallelism | Hypothetical illustrative result | Interpretation |
|---|---:|---|---|
| A | 10 | Heavy throttling; apply dragged out by retries | Concurrency exceeds API capacity at that time |
| B | 5 | Little throttling; more consistent duration | Reduced load lets provider complete operations smoothly |
| C | 3 | No throttling, slightly longer duration | Safer level; usable when API is busy |
| D | 8 | Throttling returns | Higher level exceeds current quota comfort |

The figures in this table are hypothetical to illustrate methodology. In practice, collect timings and API metrics from your own environment before selecting a configuration.

### 6.1. Do not compare total duration alone

Evaluate at least:

- Time until the final operation finishes.
- Request success and throttling rates.
- Retry and timeout counts.
- Re-runs required due to partial failures.
- Impact on other applications sharing the same API quota.

A run that finishes a few minutes faster while causing errors or disrupting other workloads may be the worse choice.

### 6.2. Find the critical path

If one resource must wait on another, lowering or raising parallelism may not change the critical path duration. Inspect the dependency graph and identify long provisioning chains.

When the bottleneck is a dependency or provisioning service, restructuring modules, rollout workflows, or service behavior can yield far greater impact than adjusting concurrency.

## 7. Setting parallelism in Terraform commands

### 7.1. Plan

```bash
terraform plan -parallelism=5 -out=network.tfplan
```

Limits graph operations during plan. This can reduce concurrent refresh/read operations, though it does not reduce all local Terraform processing.

### 7.2. Apply

```bash
terraform apply -parallelism=5 network.tfplan
```

When applying a saved plan, verify the CLI version and syntax in use. Keep plan artifacts protected because they may contain sensitive data.

### 7.3. Destroy

```bash
terraform destroy -parallelism=2
```

Low destroy concurrency can fit providers with strict delete quotas or controller-driven cleanup. Parallelism never overrides the dependency graph; Terraform still honors teardown order.

### 7.4. Using consistent values in CI

CI can pass explicit flags in job commands. Log the value used so reviewers can compare runs consistently.

```yaml
steps:
  - name: Plan infrastructure
    run: terraform plan -parallelism=5 -out=tfplan
  - name: Apply approved plan
    run: terraform apply -parallelism=5 tfplan
```

This is a generic YAML example; exact syntax depends on your CI platform and organizational approval/artifact practices.

### 7.5. Avoid hidden, hard-to-trace settings

Do not let wrapper layers silently inject `-parallelism` without operators knowing. If using `TF_CLI_ARGS` or `TF_CLI_ARGS_<subcommand>`, document them clearly in CI configuration and check argument precedence.

The concurrency value should appear in job logs or run metadata without exposing credentials.

## 8. Distinguishing parallelism, state locking, and CI concurrency

These three mechanisms control different scopes:

| Mechanism | Scope | Purpose |
|---|---|---|
| `-parallelism` | One graph walk in a single Terraform command | Cap concurrent operations within a run |
| State locking | One state/backend lock | Prevent multiple concurrent writes to the same state |
| CI concurrency control | Pipeline-defined groups of jobs/runs | Restrict multiple runs simultaneously hitting the same account/API or workspace |

### 8.1. State locks do not throttle account-wide API quotas

State locks prevent concurrent writes to the same state. Two Terraform runs using separate states can still hit the same cloud API simultaneously.

Consequently, state locking does not guarantee an organization's or account's aggregate request rate stays within quota.

### 8.2. Parallelism does not lock other Terraform runs

`-parallelism=3` in one run does not stop another pipeline from running concurrently with concurrency `10`. If both share a provider account, aggregate load can still be high.

### 8.3. Use CI concurrency groups when needed

Pipelines can serialize jobs by account, region, service, or workspace when runs compete for the same API quota or shared resources.

Do not serialize the entire organization if only one service has tight quotas. Scope groups to actual quota boundaries while keeping state locking enabled.

## 9. Impact of provider and resource design

### 9.1. Choose stable provider versions

Provider versions can alter API call patterns, retry behavior, waiters, or resource implementations. Pin versions in `required_providers` and commit `.terraform.lock.hcl` to reduce variance across environments.

When upgrading providers, read release notes and re-monitor latency/throttling. Do not assume newer versions always make fewer API calls.

### 9.2. Curb unnecessary refreshes thoughtfully

Plans may read many resources to refresh state. For very large root modules, refresh time can be considerable.

Do not use `-refresh=false` just to speed up plans when the goal is accurately evaluating current state. That option skips refresh and risks basing plans on stale state data.

Instead, review data source counts, module boundaries, provider behavior, and how root modules are split by ownership/lifecycle.

### 9.3. Avoid unnecessarily huge graphs

A single root module managing multiple unrelated systems can generate huge plans, bloated state, and many simultaneous API operations.

Consider splitting root modules when resource groups have independent lifecycles, owners, permissions, or change cadences. Splitting state clarifies blast radius but introduces cross-state contracts and orchestration; do not split solely to increase parallelism.

### 9.4. Reduce unnecessary operations

Review plans to spot:

- Resources replaced due to unstable arguments.
- Data sources repeatedly reading identical data.
- Resources recreated because `for_each` keys shifted.
- Overly broad provider refreshes.
- Modules or resources with no changes affected by dependency structure.

Reducing churn usually helps more than raising concurrent operations.

## 10. Managing throttling and retries

### 10.1. When encountering throttling

Response steps:

1. Save the run ID, command, provider version, and parallelism setting used.
2. Record the resource type, API operation, region, and error code.
3. Check API metrics/quotas and other pipelines running at the same time.
4. Lower parallelism on the next run if evidence points to rate limiting.
5. Check provider retry/backoff settings per version documentation.
6. Run plan to determine state after any partial apply.
7. Resume apply only after understanding which resources were created or changed.

Do not repeatedly re-run apply at the same concurrency while the API is actively throttling.

### 10.2. Partial failure

Terraform apply may complete some resource operations before another fails. State may have been partially updated per provider results.

After a failure:

- Read the error and inspect current state.
- Run a fresh plan to identify drift or remaining operations.
- Inspect remote resources directly if needed.
- Do not delete state entries to hide failures.
- Do not use targeted apply/destroy as a default workaround.

### 10.3. Retries do not replace load reduction

Retries help overcome transient errors, but they do not create additional API quota. If request rates continuously exceed limits, raising retry counts can prolong runs and add load to the service.

Tune concurrency, retries, and pipeline scheduling together.

### 10.4. Distinguishing rate limits from quota exhaustion

Rate limits typically cap request frequency over a time window. Quota exhaustion refers to total resource or object limits, such as hitting the maximum number of load balancers or IP addresses.

Lowering parallelism helps rate limits, not exhausted total quotas. For quota exhaustion, free unused resources or request a quota increase through your cloud provider's process.

## 11. Optimizing by phase

### 11.1. Plan

Plans can read many resources and data sources. Watch read API quotas, refresh latency, and data source counts. If only reads are throttled, check provider read behavior and other jobs calling the same API.

### 11.2. Apply

Applies typically create/update resources and wait for provisioning. Inspect write API quotas, resource dependencies, rollout behavior, and waiter times.

Do not raise concurrency if write APIs are constrained or if many resources share a single control plane.

### 11.3. Destroy

Destroy can trigger asynchronous cleanup, detaches, deletion protection, or controller operations. Lower values can aid stability while still preserving dependency order.

For critical resources, review destroy plans and verify external cleanup; parallelism does not guarantee safe teardown.

### 11.4. One profile per workflow

Operational profiles can be managed as follows:

| Workflow | Example profile | When to apply |
|---|---|---|
| Routine plan | 10 | Baseline, stable read APIs |
| Apply on tight-quota provider | 3-5 | Throttling occurs on write operations |
| Destroy on dependency-heavy service | 1-3 | Careful cleanup and low delete API quotas |

These illustrate categorization, not universal defaults. Profiles must be validated against metrics for your specific provider and account.

## 12. Controlled measurement and testing

### 12.1. Establish a baseline

Select a representative workload and record:

- Number of resources created/updated/deleted.
- Dependency depth and count of independent branches.
- Plan and apply durations.
- API request counts, latency, and error rates if metrics are available.
- Throttling/retries/timeouts.
- Number of concurrent Terraform runs.

### 12.2. Change one variable at a time

Keep code, provider version, workspace, and relative timing consistent where possible. Test one parallelism level, observe results, then adjust.

Do not simultaneously upgrade providers, refactor module structure, and change concurrency, or it becomes impossible to isolate what caused the difference.

### 12.3. Evaluate stability across multiple runs

A single run is not conclusive if API load varies by hour or tenant. Compare multiple equivalent runs and check both median/duration range and error rates.

### 12.4. Set stop criteria

Before testing, define abort conditions such as:

- Throttling exceeds internal thresholds.
- Provider timeouts rise noticeably.
- API error rates affect other systems.
- Runs fail repeatedly or result in partial applies.
- Duration fails to improve despite higher concurrency.

If stop criteria trigger, revert to the stable profile and investigate quotas/provider behavior.

## 13. Example runbook for selecting parallelism

```text
1. Confirm workspace, provider account, and provider version.
2. Read the plan to determine resource operation counts and dependency graph.
3. Run baseline with default parallelism of 10.
4. Collect duration, throttling, retry, and API metrics.
5. If throttling occurs: step down to 5, then 3 or 1 if needed.
6. If no throttling occurs and the graph has many independent branches: try stepping up incrementally.
7. Compare throughput, stability, and impact on other clients.
8. Record the chosen profile in CI configuration/runbook.
9. Re-evaluate when provider versions, resource mix, or quotas change.
```

This runbook is a decision-making process. Do not run concurrency experiments in production without an appropriate change window, monitoring, and rollback plan.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Raising parallelism to fix every slow run | Can increase throttling and retries | Identify the bottleneck first |
| Thinking `-parallelism=10` means 10 API calls | Misestimates provider load | Understand it caps concurrent graph operations |
| Using one setting for every provider | Mismatches varying quotas/latencies | Measure per provider, account, and workload |
| Ignoring other pipelines | Aggregate API load exceeds quota | Use CI concurrency controls scoped to quotas |
| Confusing state locks with API rate limits | State locks do not throttle other states | Combine state locking with run scheduling |
| Raising retries without lowering concurrency | Stretches runs and generates more requests | Tune concurrency and backoff together |
| Using `-refresh=false` to hide read throttling | Plans may rely on stale state | Optimize refreshes/data sources thoughtfully |
| Ignoring partial applies | Subsequent runs can make unexpected changes | Read state and generate a fresh plan after failure |
| Splitting root modules just for speed | Multiplies cross-state dependencies and operations | Split by real ownership/lifecycle |
| Not recording parallelism in CI | Hard to reproduce and compare runs | Make flags explicit in job configuration |

## 15. Review checklist

- [ ] Identified relevant provider, account/project, region, and API quotas.
- [ ] Understood that parallelism caps graph operations, not API request counts.
- [ ] Reviewed the dependency graph and critical path.
- [ ] Recorded baseline duration, throttling, retries, and timeouts.
- [ ] Evaluated plan, apply, and destroy separately when workloads differ.
- [ ] Adjusted parallelism only in observed increments.
- [ ] Checked provider retry/timeout settings in version-specific docs.
- [ ] Accounted for other Terraform runs sharing the same quota.
- [ ] Kept state locking enabled for supported backends.
- [ ] Scoped CI concurrency controls appropriately to API quotas.
- [ ] Avoided using `-refresh=false` to mask errors or skew plans.
- [ ] Verified partial applies using state and a fresh plan.
- [ ] Documented parallelism values in CI/runbooks.
- [ ] Defined stop criteria and rollback path to a stable profile.
- [ ] Triggered re-evaluation on provider upgrades and resource mix changes.

## 16. Self-assessment questions

1. What does Terraform `-parallelism` limit?
2. What is the default parallelism value?
3. Why does the number of graph operations not equal the number of API requests?
4. How does the dependency graph influence concurrency?
5. What signs indicate a provider/API is throttling?
6. Why can increasing parallelism make apply slower?
7. Why might plan, apply, and destroy need different concurrency levels?
8. How does state locking differ from `-parallelism` and CI concurrency controls?
9. Why can multiple Terraform runs across different states still exceed API quotas?
10. After a partial apply failure, what must be checked before re-running?
11. Why is `-refresh=false` not a general solution for read throttling?
12. Which metrics should be measured before selecting a parallelism profile?

Learners are ready to tune Terraform parallelism when they can read dependency graphs, understand provider quotas and retry behavior, measure throughput alongside API errors, and select per-workflow concurrency while preserving state locking, CI orchestration, and plan review.

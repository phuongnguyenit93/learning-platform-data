# Measuring init, refresh, plan, and apply timings before optimizing

## 1. Why measure before optimizing?

As a Terraform repository grows, a single deployment can take several minutes or tens of minutes. Teams often immediately consider increasing `-parallelism`, adding caching, or splitting modules. However, total runtime can be dominated by many different factors: downloading providers, accessing registries, reading state from the backend, calling APIs to refresh hundreds of resources, computing the dependency graph, API rate limits, or waiting for resources to finish provisioning in the cloud.

Without measuring first, configuration changes can make workflows more complex without improving runtime. Increasing concurrency may cause more API throttling; splitting state may reduce lock contention at the cost of more pipelines and operational overhead.

The goal of this lesson is to establish a repeatable measurement approach for the four phases—`init`, `refresh`, `plan`, and `apply`—pinpoint where time is actually spent, then test one controlled change at a time and compare before-and-after results.

## 2. Distinguishing the four phases

| Phase | Main work | Factors affecting duration |
| --- | --- | --- |
| `terraform init` | Initialize backend, download modules, select/install providers, and prepare metadata | Network, registry, Git, provider packages, cache, checksums, and access permissions |
| Refresh | Read actual state from provider APIs to update Terraform's view | Number of resources/data sources, API latency, throttling, provider behavior, and concurrency |
| `terraform plan` | Read configuration/state, refresh by default, compute dependency graph, and generate change plan | Refresh, expression complexity, number of resources, data sources, graph, and backend |
| `terraform apply` | Execute planned create/update/delete operations and write state | Provisioning time, API latency, dependency graph, health checks, locking, and state writes |

Refresh is usually part of `plan` and can occur during apply. Therefore, do not add separate refresh time to plan time if the plan measurement already includes refresh; doing so double-counts it.

`terraform apply` without a saved plan normally performs both planning and execution. To measure execution time separately, generate a saved plan first and apply that exact file.

## 3. Defining the measurement scope

Before running a benchmark, document exactly what is being measured. An `init` run on a fresh machine with an empty cache differs significantly from a subsequent init when providers and modules are already cached. A plan with no changes differs from a plan that must replace many resources. An apply creating new instances differs from an apply that only updates tags.

Each measurement should record at minimum:

- Commit SHA and working tree status.
- Terraform CLI version and runner OS/architecture.
- Provider versions in `.terraform.lock.hcl`.
- Backend, workspace, and state type in use; do not record secrets or state contents in the report.
- Number of resources/data sources, modules, and expected changes.
- Whether provider/module cache is cold or warm.
- Region/account, runner CPU/RAM, network path, and proxy.
- `-parallelism`, lock timeout, and relevant CLI flags.
- Run timestamp, success/failure outcome, and wall-clock duration.

Do not compare two runs that differ in commit, runner, cache, state, provider version, or change volume without explicitly noting the difference. If the environment changes, treat it as a variable in the measurement.

## 4. Overall measurement workflow

A basic benchmarking workflow:

1. Select a representative root module and workspace.
2. Fix the runner, Terraform version, provider lock file, and network path.
3. Record baselines with both an empty cache and a warm cache if you want to understand cache impact.
4. Measure `init` separately.
5. Measure a plan with refresh and a refresh-only plan to observe remote state reads.
6. Measure a no-op plan and a plan with representative changes.
7. Generate a saved plan and measure apply time separately in a safe environment.
8. Repeat multiple times to reduce noise from network/API variability.
9. Compare median, p95, operation counts, and errors/throttling.
10. Change only one factor per iteration and re-measure.

Never benchmark by applying destructive changes on production. Use a sandbox or a representative workload that can be safely created and destroyed, and follow the environment's approval process.

```mermaid
flowchart TD
  A[Fix commit, runner, Terraform, and provider versions] --> B[Measure init with cold and warm cache]
  B --> C[Measure refresh-only and no-op plan]
  C --> D[Measure plan with changes]
  D --> E[Measure apply using saved plan in sandbox]
  E --> F[Collect logs, API, backend, and runner metrics]
  F --> G{Bottleneck identified?}
  G -->|No| H[Add telemetry and repeat baseline]
  H --> F
  G -->|Yes| I[Test one controlled change]
  I --> J[Re-measure and compare median/p95]
  J --> K{Faster and still safe?}
  K -->|No| L[Rollback and document]
  K -->|Yes| M[Update performance budget]
```

## 5. Measuring wall-clock time on PowerShell and Bash

On Windows PowerShell, you can measure a command's duration with `Measure-Command`:

```powershell
$initTime = Measure-Command { terraform init -input=false }
$initTime.TotalSeconds

$planTime = Measure-Command { terraform plan -input=false -no-color }
$planTime.TotalSeconds
```

On Linux/macOS, you can use the `time` command:

```bash
/usr/bin/time -p terraform init -input=false
/usr/bin/time -p terraform plan -input=false -no-color
```

This measures the wall-clock duration of the entire process, not individual provider API calls. It is useful for comparing overall experience, but it must be combined with logs and metrics to locate the slow phase.

If a command fails, record both the duration and the exit code. Do not only measure successful runs, because retry delays and timeouts are also part of operational performance.

## 6. Designing cold cache and warm cache measurements

`terraform init` may download provider packages and module sources. Cold cache results typically include download overhead; warm cache runs may consist mainly of verification and metadata preparation.

Measure these two scenarios separately:

| Scenario | Condition | Question to answer |
| --- | --- | --- |
| Cold cache | Fresh runner or intentionally prepared empty cache | How long does a new machine/runner take to become ready? |
| Warm cache | Same provider/module versions already present in cache | How long do routine init runs take? |

Do not delete `.terraform` or a shared plugin cache just to simulate a cold run. Create a dedicated benchmark runner/workspace or use a separate, explicitly managed cache directory. The `.terraform` directory contains backend/module metadata; do not treat it as a harmless cache.

Document whether the cache covers provider plugins, module sources, and network proxy caches. A runner with a warm plugin cache but an empty module cache can still spend significant time downloading modules.

## 7. Measuring terraform init separately

`terraform init` performs multiple tasks. To analyze it, record the total duration and inspect the steps printed in the output: backend initialization, module installation, and provider installation.

Example non-interactive run:

```bash
terraform init -input=false -no-color
```

If the backend is already initialized and the goal is strictly to inspect dependency installation in a test environment, you can compare against:

```bash
terraform init -backend=false -input=false -no-color
```

The second command skips backend initialization; it does not represent a full real-world init workflow. Use it only to isolate part of the measurement in an appropriate working directory, not as a substitute for normal init in a workspace that requires a backend.

Record:

- Backend initialization duration.
- Number of provider packages installed and download size.
- Number of modules/sources downloaded.
- DNS/TLS/registry/Git timing if observable.
- Retry errors, timeouts, or checksum verification failures.

If init is slow mainly because of provider/module downloads, increasing `-parallelism` for plan/apply usually will not address the root cause.

## 8. Measuring refresh time

Terraform normally refreshes resources during plan to compare state with remote infrastructure. You can use a refresh-only plan to observe changes Terraform detects from the live system in isolation:

```bash
terraform plan -refresh-only -input=false -no-color
```

A refresh-only plan is still a plan operation and can execute many API reads. It does not automatically write changes to state; accepting refreshed changes into state requires reviewing and applying the refresh-only plan under a separate workflow.

You can compare this with a plan that skips refresh in a diagnostic environment:

```bash
terraform plan -refresh=false -input=false -no-color
```

`-refresh=false` uses existing state data without querying providers to refresh resources. Results may be stale and miss drift; do not use this type of plan as the basis for a production apply. The time difference between a plan with refresh and a plan without refresh is only an estimate of refresh impact under those measurement conditions.

When analyzing refresh, inspect the number of resources read, number of data sources, API latency, rate limits, and provider wait times. A single data source may perform multiple queries or pagination calls, so the number of HCL blocks does not always equal the number of API requests.

## 9. Measuring no-op plans and plans with changes

A no-op plan shows the cost of evaluating a stable configuration after refresh. A plan with changes also includes computing actions, replacements, and related dependencies.

Measure both types separately:

```bash
# Plan expected to have no changes
terraform plan -input=false -no-color

# Generate a saved plan for a prepared change in sandbox
terraform plan -input=false -no-color -out=tfplan
```

Do not use a plan with many destroys/replacements as representative of all plans. Record the count of `no-op`, `create`, `update`, `replace`, and `delete` resources from the plan output, along with the number of data sources and modules.

If a no-op plan is already slow, inspect refresh, backend/state, expressions, and the graph. If only large change plans are slow, examine dependent resources/data sources and evaluated expressions.

## 10. Measuring apply separately from plan

To measure execution time separately, create a saved plan and apply that exact plan in an approved environment:

```bash
terraform plan -input=false -no-color -out=tfplan
terraform apply -input=false -no-color tfplan
```

The duration of `terraform apply tfplan` reflects executing the saved plan, including provider operations, waiting for resources, and updating state. It excludes the initial planning time.

A saved plan can contain sensitive data. Store and transfer this file as a sensitive artifact, restrict read/download permissions, and set an appropriate retention policy. Delete the file per policy once complete, and never commit plan files to the repository.

If apply takes a long time, record which resources start or wait the longest, which API operations retry, cloud provisioning duration, and state write/lock times. A resource that takes 10 minutes for a cloud service to reach a ready state cannot be fixed solely by optimizing HCL.

## 11. Separating Terraform time from cloud provisioning time

Terraform can send a resource creation request very quickly and then wait for the API to report the resource as ready. For example, VMs, databases, load balancers, or clusters can take several minutes to provision.

Total apply time can consist of:

- Reading the saved plan and initializing providers.
- Acquiring the state lock and reading/writing the backend.
- Calling create/update/delete APIs.
- Polling or waiting in waiters for resources to become ready.
- Retrying on transient errors or throttling.
- Running provisioners or dependent operations.
- Writing state after operations complete.

When a resource takes a long time, correlate Terraform logs with cloud activity/audit logs and service events. If the cloud API shows the resource took 8 minutes to provision, optimizing Terraform expressions may only save a small fraction.

## 12. Reading Terraform logs to find bottlenecks

When standard output is insufficient, enable logging temporarily:

```bash
TF_LOG=INFO TF_LOG_PATH=terraform-info.log terraform plan -input=false -no-color
```

For a more detailed investigation:

```bash
TF_LOG=DEBUG TF_LOG_PATH=terraform-debug.log terraform plan -input=false -no-color
```

Terraform supports log levels such as `TRACE`, `DEBUG`, `INFO`, `WARN`, and `ERROR`. Detailed logs may include request metadata, URLs, resource attributes, or sensitive data depending on the provider. Restrict access, enforce retention, and review logs before sharing.

For deeper visibility, you can separate core and provider logs if supported by your Terraform version:

```bash
TF_LOG_CORE=DEBUG TF_LOG_PROVIDER=INFO TF_LOG_PATH=terraform.log terraform plan -input=false
```

Do not leave debug logging enabled permanently on production runners. Unset log environment variables after measuring and handle log files according to security policy.

## 13. Metrics to collect

Measuring total seconds alone is rarely enough to make decisions. Combine multiple metric groups:

| Group | Metrics | Purpose |
| --- | --- | --- |
| Timing | Wall-clock, median, p95, per-phase duration | Understand actual experience and variance |
| Configuration scale | Resources, data sources, modules, graph nodes, action count | Put timing in context of workload size |
| Provider/API | Request count, latency, retries, throttling/429, error rate | Detect service or provider limits |
| Backend/state | Lock wait, state read/write latency, object size | Detect backend or lock contention |
| Runner | CPU, RAM, disk I/O, network throughput | Detect execution resource limits |
| Cache | Provider/module cache hits, bytes downloaded | Evaluate cache/mirror benefit |
| Outcome | Exit code, diagnostics, operation success | Ensure speedups do not reduce reliability |

If direct telemetry per API request is unavailable, use provider/cloud audit logs and available platform metrics. Do not infer exact API latency solely from total Terraform duration.

## 14. Comparing results using median and p95

Execution times can fluctuate due to network, registry, API throttling, and runner load. A single measurement can easily lead to wrong conclusions.

Hypothetical example of five runs:

| Run | No-op plan (seconds) |
| --- | ---: |
| 1 | 48 |
| 2 | 44 |
| 3 | 52 |
| 4 | 46 |
| 5 | 90 |

The median is 48 seconds, reflecting the center of the sample set. The 90-second value could be an outlier caused by API retries or runner load; do not discard it without investigating the cause. With more samples, p95 helps track tail latency and the experience of slower runs.

Before/after comparisons require the same number of runs, cache conditions, and workloads. Report median, p95, min/max, and failure counts; do not cherry-pick the fastest run.

## 15. Standardizing baselines and recording results

A baseline can be stored as a table or internal benchmark artifact:

| Field | Example |
| --- | --- |
| Commit | `a1b2c3d` |
| Terraform | `1.10.x` |
| Runner | Linux x86_64, 4 vCPU, 8 GiB RAM |
| Cache | Warm provider/module cache |
| Backend | Remote backend, state locking enabled |
| Resources/data sources | 420 / 38 |
| Modules | 27 |
| Init | 12 s |
| Refresh-only plan | 61 s |
| No-op plan | 64 s |
| Saved-plan apply | 185 s |
| Parallelism | 10 |

These numbers are illustrative examples, not standard Terraform benchmarks. When saving real results, do not include tokens, secrets, state contents, or plan binaries in the report table.

A baseline should include owner, measurement date, commit, runner image, and reproduction steps. Re-measure after upgrading Terraform/providers, changing backends, changing runners, or significantly changing resource counts.

## 16. Identifying refresh or provider APIs as the bottleneck

Refresh can dominate plan time when state contains many resources or providers need many API calls to read state. Signs include:

- No-op plans remain slow even with zero changes.
- Logs show many resource or data source reads.
- Cloud/API metrics show high latency, throttling, or retries.
- Some data sources make multiple API calls or paginate.
- Plan time scales roughly linearly with managed resource count.

Investigation steps:

1. Measure a refresh-only plan and a no-refresh plan in a sandbox to estimate refresh overhead.
2. Identify resources/data sources with high latency or retries.
3. Check provider versions and API behavior changes.
4. Reduce duplicate data sources where outputs/state can be safely reused.
5. Avoid managing the same resource across multiple independent states or modules.
6. Coordinate with the API/provider owner if the limit lies in the remote service.

Do not disable refresh in production pipelines just to save time. A plan without refresh can miss drift and base change decisions on stale state.

## 17. Identifying backend and state locks as the bottleneck

A remote backend must read state, acquire locks, and write state. If the backend has high latency, state is large, or multiple jobs contend for the lock, wait times can become substantial.

Signs include:

- Logs show long waits for state locks.
- Pipelines in the same workspace frequently wait on one another.
- Backend storage shows high request latency or throttling.
- The state file is large and changes frequently.
- Multiple unrelated teams share a single state.

Remediation steps:

- Measure lock wait separately from actual plan/apply time.
- Reduce concurrent runs on the same state using queues or CI concurrency controls.
- Split state along sensible ownership/lifecycle boundaries when evidence supports it.
- Reduce unnecessary data in state through clear resource ownership design rather than manually editing state.
- Check backend region, network path, encryption, and service limits.

Do not disable state locking to save time. Locking protects consistency when multiple processes write state; disabling locks risks state corruption or overwrites.

## 18. Evaluating the dependency graph and HCL configuration

Terraform builds a dependency graph from resource/module references and explicit dependencies. A graph with a long dependency chain can force apply to wait sequentially even on a runner with many CPUs.

You can export the graph to inspect its structure:

```bash
terraform graph > terraform-graph.dot
```

The DOT graph helps locate long dependency chains, unnecessary resource dependencies, and overly broad `depends_on` declarations. It does not provide per-node execution times on its own; combine it with logs and telemetry to determine which nodes are actually slow.

Configuration factors that can complicate plans:

- Many nested `for` expressions over large collections.
- Data sources depending on many other resources.
- Deeply nested modules with unclear interfaces.
- Broad `depends_on` attributes serializing the graph.
- Many resources managed in a single state despite having different lifecycles or owners.

Do not optimize merely because the graph looks large. Evaluate operation counts, actual durations, and the benefit of changes before refactoring configuration.

## 19. Evaluating parallelism

Terraform defaults to allowing up to 10 concurrent graph operations for many plan/apply commands. This can be changed with `-parallelism=n`:

```bash
terraform plan -parallelism=10
terraform apply -parallelism=10
```

Increasing parallelism can shorten runtime when there are many independent operations and provider/API capacity remains available. However, if APIs enforce rate limits, raising concurrency can increase HTTP 429s, retries, transient failures, and total runtime.

Test across a small matrix in a sandbox—for example 5, 10, and 15—holding commit, runner, state, and workload constant. Record duration, retries, throttling, and errors at each level. Do not pick the highest setting solely because a single run was faster.

Lowering parallelism can improve stability with concurrency-sensitive providers/APIs. The goal is steady, safe throughput, not the maximum number of simultaneous requests.

## 20. Analyzing slow init from provider/module downloads

If init is slow, check provider/module sources and caching first:

- Are provider packages re-downloaded on every job?
- Does the runner have a plugin cache or network mirror?
- Do module sources point to a Git branch instead of a stable tag/commit?
- Does the registry/Git host have latency or rate limits?
- Does the runner traverse a proxy or TLS inspection appliance?
- Are multiple modules repeatedly referencing the same source with different versions?

Measures to try:

- Use a managed plugin cache with proper permissions.
- Use an internal provider mirror when network control is needed or to eliminate repeated downloads.
- Keep `.terraform.lock.hcl` in the repository and control provider versions.
- Pin module versions/refs to prevent downloading uncontrolled moving sources.
- Optimize VCS/registry integration and the runner network path.

Do not treat a cache as the source of truth for dependencies; lock files, checksums, and trusted registries/sources must still be verified.

## 21. Analyzing slow apply from provisioning and retries

Apply is often slow because one or more resources take time for the cloud service to finish. Distinguish between:

- Terraform has not sent the request because an upstream dependency has not completed.
- The provider is calling the API and waiting for a response.
- The cloud resource is in a provisioning/pending state.
- The provider is polling or retrying due to transient errors.
- The resource is experiencing throttling or quota/capacity limits.

Correlate Terraform logs with cloud activity logs, service events, and resource metrics. If a single resource accounts for most of the runtime, focus on that resource/provider/service rather than refactoring all modules.

Check quotas, AZ/region capacity, API rate limits, waiter behavior, and timeout settings. Do not lower timeouts just to make jobs fail faster; that can turn slow provisioning into false failures or leave resources in an unknown state.

## 22. Evidence-based optimization decisions

| Evidence | Optimization to try | What to monitor |
| --- | --- | --- |
| Init slow due to provider downloads | Plugin cache or provider mirror | Cache hits, checksums, download time, and package security |
| Init slow due to Git modules | Pin tags/commits, improve Git access or registry | Stable refs, auth, and clone time |
| Plan slow due to refresh/API | Reduce redundant queries, review data sources and provider/API | Drift visibility, API calls, retries, and correctness |
| Plan slow due to graph/expressions | Simplify expressions and unnecessary dependencies | Plan output and operation counts remain free of unintended changes |
| Apply slow due to API throttling | Adjust parallelism or coordinate rate limits | 429s, retries, throughput, and total runtime |
| Apply slow due to provisioning | Review service config, capacity, rollout, and readiness | Health, SLOs, and resource state |
| Long lock waits | CI queues or split state along ownership boundaries | Consistency, state count, and operational complexity |
| Runner CPU/RAM/disk saturated | Increase runner resources or improve I/O | Cost, utilization, and actual runtime |

Each change needs a hypothesis, expected metric impact, rollback plan, and stop criteria. Do not apply multiple changes simultaneously, or it will be difficult to tell which factor caused an improvement or regression.

## 23. Misleading optimization shortcuts

- Using `-refresh=false` in production pipelines: faster, but can miss drift.
- Using `-target` as a routine speedup mechanism: can skip related changes and leave infrastructure unconverged.
- Raising `-parallelism` without measuring API throttling: can increase total runtime.
- Deleting the lock file: loses stability and provider checksum verification.
- Repeatedly deleting `.terraform`/caches: forces init to re-download and skews benchmarks.
- Disabling state locking: increases risk of overwrites or corruption.
- Splitting state too small: lowers lock contention but multiplies backends, pipelines, and cross-state relationships.
- Shortening timeouts: does not make cloud provisioning faster.
- Comparing a single before run and a single after run: easily skewed by network and service load.

An optimization only counts when it reduces time under identical conditions without degrading correctness, security, or observability.

## 24. Setting performance budgets and tracking regressions

Once a baseline exists, teams can set time thresholds by workload type. For example, warm-cache init under 30 seconds, no-op plan under 90 seconds, or sandbox apply for a small change under 5 minutes. Thresholds must be grounded in real data and not copied blindly across all repositories.

In CI, stage durations can be recorded and alerted when median/p95 breaches thresholds over multiple consecutive runs. Avoid failing pipelines on a single slow run if normal environment variance exists; combine breach count, regression magnitude, and change type.

Track over time:

- Init cold/warm cache.
- Refresh-only plans and no-op plans.
- Plans with changes by action count.
- Apply by resource type and environment.
- Lock wait and API throttling.
- Failure/retry rates.

When Terraform/provider versions change, re-run representative benchmarks before broad rollout to detect regressions early.

## 25. Sample benchmark report

A concise report can be structured as:

| Phase | Baseline median | Post-change median | Delta | Notes |
| --- | ---: | ---: | ---: | --- |
| Init warm | 18 s | 7 s | -61% | Enabled plugin cache on runner |
| Refresh-only plan | 72 s | 70 s | -3% | Nearly unchanged; API latency dominates |
| No-op plan | 78 s | 75 s | -4% | Slight decrease following refresh |
| Saved-plan apply | 240 s | 238 s | -1% | Service provisioning dominates |

These numbers only illustrate formatting. An actual report should specify run count, median/p95, cache state, commit, Terraform/provider versions, runner, and workload. Do not claim percentage improvements if sample size or conditions are insufficient for comparison.

## 26. Checklist before optimizing Terraform performance

- [ ] Clearly identified whether measuring init, refresh, plan, or apply.
- [ ] Fixed commit, Terraform/provider versions, runner, and backend.
- [ ] Separated cold cache and warm cache runs.
- [ ] Measured multiple runs and recorded median/p95 along with errors/throttling.
- [ ] Distinguished standard plan with refresh from refresh-only and diagnostic no-refresh plans.
- [ ] Measured apply execution with a saved plan when isolating from plan time.
- [ ] Recorded resource, data source, module, and action counts.
- [ ] Observed runner CPU/RAM/disk/network.
- [ ] Checked backend lock wait and state read/write latency.
- [ ] Checked provider API latency, retries, rate limits, and cloud provisioning.
- [ ] Reviewed the dependency graph and unnecessary dependencies.
- [ ] Tested changes to `-parallelism`, cache, or state one factor at a time in a sandbox.
- [ ] Avoided using `-refresh=false`, `-target`, or disabling locking to mask issues.
- [ ] Protected debug logs and saved plans as sensitive data.
- [ ] Established baseline, performance budget, and rollback/regression criteria.

## 27. Conclusion

To optimize Terraform based on evidence, first measure `init`, refresh, `plan`, and `apply` separately. Init mainly involves backend, provider/module downloads, and caching; refresh depends on provider APIs; plan also computes the dependency graph and expressions; apply is affected by provisioning, concurrency, retries, state locking, and backend writes. Refresh is usually embedded inside plan/apply, so avoid double-counting it.

Keep benchmark conditions consistent, measure cold/warm caches, repeat runs, and compare median/p95 alongside resource/action counts. Combine wall-clock timing with Terraform logs, backend metrics, cloud audit/events, and runner utilization to locate bottlenecks. Only with supporting evidence should you test caching, mirrors, parallelism tuning, graph simplification, or state splitting. Never trade away refresh, locking, checksums, or artifact security just for a better timing number. Good optimization improves performance while preserving correctness, recoverability, and deployment reliability.

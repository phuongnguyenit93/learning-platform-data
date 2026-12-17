# Resource Abuse, Trigger Loops, and Pipeline Disruption

## Objectives and scope

A CI/CD pipeline is an automated execution system. Every event can spawn jobs; every job consumes runners, CPU, memory, storage space, bandwidth, API quotas, and team time. If trigger counts, concurrency, or execution durations are unbounded, a misconfiguration or intentional actor can exhaust resources, create prolonged queues, inflate costs, and delay releases.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on threat modeling **resource abuse, trigger loops, and pipeline disruption**. Scope covers trigger events, job fan-out, matrix builds, retries, runners, caches, artifacts, logs, webhooks, service quotas, and workflows that trigger one another.

The goal is not merely keeping a single build passing. The pipeline must preserve capacity for legitimate work, protect quotas and budgets, prevent one workload from starving others, and retain evidence to investigate anomalous behavior.

After studying this lesson, learners can:

- Identify resources, quotas, and dependent services needing protection in a pipeline.
- Recognize trigger sources capable of spawning many jobs or forming loops.
- Analyze attack paths leading to runner exhaustion, queue congestion, cost spikes, or loss of release capability.
- Design limits on job counts, execution duration, retries, concurrency, storage size, and request rates.
- Prevent workflows from repeatedly self-triggering while preserving legitimate build and deploy chains.
- Verify backpressure, deduplication, cancellation, and alerting mechanisms through controlled testing.
- Establish evidence collection and response procedures when a pipeline is abused or disrupted.

## 1. Understanding pipeline resources and availability goals

### 1.1. The pipeline is also a system whose availability must be protected

A pipeline may protect source code and artifacts well yet still fail if no runners remain to execute release jobs. Pipeline availability depends on multiple resources and services:

| Resource | How it is consumed | Consequences when exhausted or overloaded |
|---|---|---|
| Runners and workers | Too many concurrent jobs or jobs running too long | Legitimate jobs wait; releases are delayed |
| CPU and memory | Heavy builds, large matrices, non-terminating processes | Slow runners, OOM kills, or instability |
| Execution time / CI minute quotas | Looping workflows, infinite retries, unnecessary builds | Quota exhaustion or increased costs |
| Queues and concurrency slots | Arrival rate exceeds processing capacity | Increased latency, job expiration, or cancellation |
| Artifact storage | Uploading many builds or retaining files too long | Registry full, rising storage costs |
| Caches | Fragmented cache keys, continuous cache writes, or unbounded sizes | Storage growth, cache misses, and longer download times |
| Logs and telemetry | Overly verbose debugging or looping jobs writing huge logs | Higher costs, harder to locate critical events |
| API and registry quotas | Excessive polling, dependency downloads, uploads, or webhooks | Throttling, access blocks, or outages |
| Bandwidth and network connections | Downloading large images, dependencies, or artifacts | Slow builds, bottlenecked dependent services |
| Operations team attention | Repeated alerts and false failures | Alert fatigue, missing real incidents |

Inventory resources by layer: CI platform, runners, code repositories, dependency repositories, registries, secret managers, cloud APIs, deployment systems, and observability systems. For each resource, document measurement units, limits, owners, alerting methods, and scaling procedures.

### 1.2. Defining availability goals and service levels

Not all jobs share the same priority. A documentation check job can wait longer than an emergency security patch or production release.

Define appropriate operational goals:

- **Queue wait time:** elapsed time from event receipt until the job starts.
- **Completion time:** elapsed time from start until a result is produced.
- **Success rate:** percentage of jobs completing per policy, excluding duplicate runs.
- **Throughput:** number of jobs or pipelines completable within a time window.
- **Release latency:** time from approved commit until artifact release or deployment.
- **Recoverability:** time required to return the pipeline to normal operating state after an incident.

Set goals by job type and criticality. For example, release workflows can have a dedicated priority queue; scheduled workflows can be staggered to avoid synchronized load spikes. Do not set targets based solely on average runtime: track high percentiles such as p95 as well, because a few long-running jobs can tie up runners and cause congestion.

### 1.3. Defining resource limits and budgets

For each job, estimate or measure:

- Number of required runners or executors.
- CPU, memory, and disk space.
- Maximum duration.
- Retry count.
- Artifact count and total size.
- Allowed cache size.
- API call count and call rate.
- Number of spawned child jobs.
- Number of external environments or services accessed.

From there, set budgets per workflow, repository, team, or tenant. Limits at a single level may be insufficient if one repository spawns many distinct workflows. Conversely, an organization-wide quota can be consumed by one team if fair allocation is absent.

Distinguish **hard limits** from **soft limits**:

- Hard limits block, cancel, or reject work when thresholds are exceeded.
- Soft limits trigger alerts or require approval before proceeding.

Sensitive operations such as production deployments may require hard limits on concurrent jobs; a broad security scan might use soft limits combined with a controlled schedule.

## 2. Threat modeling triggers and resource consumption

### 2.1. Identifying actors and trigger sources

Actors or load sources can include:

- Users submitting numerous pull requests, pushes, or manual run requests.
- Pull requests from forks triggering resource-intensive workflows.
- Compromised accounts or tokens generating events in bulk.
- Buggy workflows causing a job to continuously spawn additional jobs or commits.
- Automated bots reacting to another bot's events.
- Webhooks re-delivered multiple times due to timeouts or acknowledgment errors.
- Dependencies or build scripts running indefinitely, downloading excessive data, or leaving non-terminating child processes.
- Overlapping scheduled runs generating large load bursts.
- External systems continuously polling status or downloading artifacts.

Do not assume every load spike is an attack. A major release, dependency outage, or config change can produce unusual yet legitimate load. The threat model should help distinguish source, intent, scope, and impact.

### 2.2. Cataloging trigger events

List every event capable of starting or continuing a pipeline:

| Event source | Examples | Risks to evaluate |
|---|---|---|
| Source code | Push, tag, pull request, merge | Multiple triggers from rapid consecutive changes |
| Workflow | Workflow completed, workflow called | Dependency chains capable of forming loops |
| Artifact | Package published, image updated | Build creates artifact, and artifact triggers build again |
| Deployment | Deployment succeeded or failed | Workflow reacts to deploy status and self-loops |
| Manual | Run button, API dispatch | Users or tokens generating excessive runs |
| Scheduled | Cron, periodic scan schedules | Many jobs starting at the exact same time |
| External webhook | Registry, ticketing, cloud events | Re-deliveries, retries, or unauthenticated sources |
| Automation | Bot creating commits, comments, or releases | Bot re-triggers the very workflow handling the bot |

For each source, document who can generate the event, authentication methods, filters, rate limits, deduplication keys, and downstream paths. In particular, record which workflows can emit new events.

### 2.3. Defining attack paths and impact

A threat scenario should describe:

- **Assets:** runners, quotas, registries, APIs, or release capacity.
- **Trigger source:** initiating event or action.
- **Conditions:** required permissions, configurations, or dependencies.
- **Propagation path:** which jobs spawn subsequent jobs, retries, or side loads.
- **Impact:** resource exhaustion, cost spikes, queue congestion, loss of release capability.
- **Controls:** existing limits or detection mechanisms.
- **Evidence:** logs, metrics, audit events, and relationships between runs.

For example, a workflow reacts to an artifact publish event. That workflow in turn publishes a new artifact to the same registry. The new publish event triggers the workflow again. Without a termination condition, one initial change can create an unbounded loop of runs.

### 2.4. Distinguishing misconfiguration, abuse, and attack

All three cases can exhibit identical symptoms:

- **Misconfiguration:** a workflow has overly broad triggers or unbounded retries.
- **Abuse:** users exercise legitimate functionality at frequencies or scales beyond intended design.
- **Intentional attack:** an actor deliberately generates events, jobs, or load to disrupt the pipeline or drive up costs.

You do not need to prove motive before protecting the system. When thresholds are exceeded, controls must immediately curb impact; root-cause classification can happen afterward using identity, history, and evidence.

## 3. Common resource abuse patterns

### 3.1. Unbounded job fan-out

A job can spawn many child jobs via matrices, workflow dispatches, APIs, or external orchestrators. If input element counts are uncapped, a small change can generate a massive number of jobs.

Examples of fan-out sources:

- Matrix across every runtime version, OS, architecture, and configuration.
- Scanning all repositories or packages across an organization.
- Spawning one job per file or component without capping counts.
- A job invoking child workflows from a list fetched from external data.
- A failing job spawning multiple re-check jobs simultaneously.

Risk goes beyond total job count. Fan-out can fill queues, occupy runners, produce thousands of artifacts, or exhaust API quotas.

Controls:

- Cap matrix element counts and child job counts.
- Validate input sizes before creating jobs.
- Use allowlisted component lists or split into fixed-size batches.
- Limit concurrent jobs per workflow and repository.
- Spawn jobs only for genuinely affected components, while ensuring filters never skip mandatory security checks.
- Require approval for wide-scope scans or builds.

### 3.2. Long-running builds or anomalous resource consumption

A job can run excessively long due to infinite loops, hung tests, slow dependency downloads, memory-heavy compilers, or uncleaned child processes.

Controls:

- Set timeouts at both job and step levels where supported by the platform.
- Set CPU, memory, and disk limits for runners or containers.
- Use watchdogs to detect stalled processes making no progress.
- Terminate child processes when jobs time out or are canceled.
- Isolate resource-intensive jobs into dedicated runner pools with quotas.
- Record duration and resource metrics per workflow to spot abnormal changes.
- Never infinitely auto-upgrade runner sizes or resources when jobs fail.

A timed-out job that leaves background processes behind can continue consuming resources. Inspect lifecycle management of containers, processes, volumes, and runners after jobs finish.

### 3.3. Retry storms

Retries help with transient errors, but infinite or simultaneous retries can worsen outages. For instance, a registry is overloaded; hundreds of jobs retry immediately together; incoming requests keep the registry congested.

Controls:

- Cap retry attempts and total retry duration.
- Retry only classified transient errors; never retry authentication, policy, or invalid-input errors.
- Use exponential backoff and jitter to spread out requests.
- Honor retry directives or wait headers from dependent services when present.
- Use circuit breakers to pause calls to failing services.
- Enforce retry limits across clients, workflows, and intermediary services to avoid multiplying retries across layers.

If every layer retries independently multiple times, total calls multiply rapidly. Calculate the total retry budget across the entire call chain rather than configuring each component in isolation.

### 3.4. Monopolizing queues and runner pools

One workflow can generate many low-priority jobs and consume all runners. Critical release, patching, or security check jobs get stuck waiting behind them.

Controls:

- Separate runner pools by trust tier and criticality.
- Enforce quotas or concurrency limits per repository, team, and workflow.
- Apply bounded priority policies, preventing one group from monopolizing resources.
- Set maximum queue wait ages and cancel obsolete queued jobs.
- Suppress duplicate jobs for the same commit and same purpose.
- Reserve standby capacity for critical operational and release tasks.

Do not grant high priority to every job. If all workflows carry high priority, prioritization ceases to work.

### 3.5. Filling artifact, cache, and log storage

Build tasks can continuously generate artifacts, new cache keys, or large logs. Without retention periods and size limits, storage grows steadily until causing failures or cost spikes.

Controls:

- Set retention by artifact type and usage purpose.
- Purge temporary builds per policy while keeping release artifacts and audit evidence.
- Cap upload sizes and artifact counts per run.
- Restrict cache keys to essential variables, avoiding timestamps or random values in keys.
- Set cache quotas per repository or team.
- Never cache secrets or data of different trust levels in the same namespace.
- Limit log verbosity and disable debug mode once investigations finish.
- Monitor storage growth rate, not just current total usage.

Do not delete audit logs or release evidence merely to free disk space. Retention policies must separate temporary data from required evidence.

### 3.6. Abusing APIs and dependent services

Continuous polling, repeated dependency downloads, excessive registry queries, or undeduplicated webhooks can push dependent services over quota.

Controls:

- Prefer event-driven triggers over frequent polling where possible.
- Cache responses with appropriate TTLs.
- Use pagination and bounded batch sizes.
- Enforce rate limits per identity and service.
- Limit concurrent requests.
- Respect provider quotas and throttling mechanisms.
- Log request IDs, status codes, and wait times to distinguish service errors from pipeline bugs.
- Do not retry immediately upon receiving throttling responses.

### 3.7. Resource waste from duplicate work

One commit can trigger multiple workflows executing the same check. Users can click rerun while the previous run is still active; webhooks can deliver the same event multiple times.

Controls:

- Generate idempotency keys from event source, commit, workflow, and operation.
- Deduplicate repeated events within an appropriate window.
- Use concurrency groups for work where only the latest run is needed.
- Cancel older jobs upon new commits when stale results have no value.
- Persist event processing states to avoid re-executing non-idempotent operations.
- Do not blindly deduplicate steps that must execute separately per environment or per artifact.

## 4. Trigger loops and how to prevent them

### 4.1. What is an event loop?

A trigger loop occurs when a workflow emits an event that re-triggers itself or another workflow, and the chain continues without a proper stopping condition.

General example:

```mermaid
flowchart TD
    A["Commit or external event"] --> B["Workflow A runs"]
    B --> C["Creates commit / tag / artifact"]
    C --> D["New event is emitted"]
    D --> E["Workflow B runs"]
    E --> F["Creates next change or artifact"]
    F --> D
```

Loops can arise from:

- A workflow creating a new commit, which re-triggers the workflow.
- A workflow publishing an artifact, the registry firing a webhook, and the webhook re-triggering the build.
- A deploy workflow updating status, and the status event triggering the deploy workflow again.
- A bot posting a comment, a workflow reacting to comments, and the bot posting again.
- Workflow A dispatching B; B sending a dispatch back to A.
- An automation step updating version or lockfile on every run without checking for real changes.

Loops may not happen instantaneously. An event chain traversing webhooks, queues, or schedules can form slow loops that are hard to spot by inspecting a single run.

### 4.2. Mapping an event dependency graph

Build a graph containing:

- **Nodes:** events, workflows, jobs, bots, artifacts, or services.
- **Edges:** actions producing the next event.
- **Conditions:** filters, branches, tags, actors, artifact types, or statuses.
- **Identities:** principals originating actions.
- **Stopping points:** conditions halting continuation of the chain.

Example:

| Component | Received event | Produced action | Next workflow |
|---|---|---|---|
| Validation workflow | Pull request | Generates report | Reporting workflow |
| Reporting workflow | New report artifact | Publishes report | Publish workflow |
| Publish workflow | New package | Sends webhook | Sync workflow |
| Sync workflow | Commit updated | Pushes commit | Validation workflow |

This table reveals loops spanning multiple repositories or services. Do not inspect a single workflow file in isolation; examine webhooks, bots, and APIs capable of emitting new events too.

### 4.3. Distinguishing user-generated vs. automation-generated events

Many platforms behave differently for events generated by user tokens, app tokens, or default workflow tokens. Do not rely on assuming a given token type will always block or always trigger downstream workflows.

Verify concretely:

- Which principal creates the commit, tag, release, or dispatch?
- Is the event emitted under a user, bot, or service account identity?
- Does the token hold permissions to trigger the next event?
- Does the platform apply special rules to workflow-generated events?
- Do webhooks re-deliver when no acknowledgment is received?
- Can the downstream workflow distinguish event origins?

Treat event identity and origin as security inputs. Filtering by bot name alone is insufficient if multiple automations share an identity or names can be spoofed.

### 4.4. Controlling loops with trigger conditions

Useful measures include:

- Listen only to required event types and branches.
- Use path filters to reduce unrelated builds, but never treat path filters as the sole security boundary.
- Separate build, publish, and deploy flows so each has explicit triggers.
- Exclude automation-generated changes when they do not require reprocessing.
- Create commits or artifacts only when content actually changes.
- Tag automation-originated commits, artifacts, or events with trusted metadata.
- Verify actor, repository, ref, event type, and review status before sensitive steps.
- Cap how many times an event can spawn downstream workflows.

Filters should rely on authenticated identities and platform-protected metadata, not on a self-declared string inside commit titles or messages.

### 4.5. Idempotency and deduplication

An idempotent operation can be executed multiple times with the same inputs without unintended changes to final state. This is vital for webhooks, retries, and job reruns.

For example, updating deployment status for the same deployment ID should return the existing outcome instead of creating a new deployment upon every duplicate request.

An idempotency key can be constructed from:

`hash(event_id, repository, commit, workflow, operation)`

The key must derive from authenticated data and have an appropriate retention window. If the key is too broad, two legitimate tasks can be wrongly merged. If the key includes timestamps or random values, duplicate events will fail to match.

For webhooks, record received and processed states; return fast responses for duplicates; execute operations once. For irreversible actions like publishing or deploying, check target state before retrying.

### 4.6. Limiting depth and hop counts

Across chained workflow calls, maintain:

- Correlation ID to link runs in the same chain.
- Event ID to identify a unique event.
- Parent run ID to know which workflow spawned the current workflow.
- Hop count or generation to cap chain depth.
- Maximum duration for the entire chain.
- Maximum dispatch count per event or per commit.

When limits are exceeded, stop the chain and log the reason. Depth limits do not replace event-source verification, but prevent logic bugs from creating unbounded chains.

## 5. Designing resource controls

### 5.1. Limiting concurrency and total job counts

Limit concurrency at multiple levels:

- **Job:** concurrent processes or child jobs.
- **Workflow:** concurrent runs of the same workflow.
- **Repository:** total load generated by one repository.
- **Team or tenant:** fair allocation across teams.
- **Organization:** total load caps and preserving standby capacity.

Choose behavior when limits are reached:

- Queue if the work remains valuable.
- Cancel older runs if only the latest result is needed.
- Reject or require approval for tasks exceeding budget.
- Reduce parallelism for non-urgent work.
- Route to an appropriate runner pool if capacity and permissions allow.

Do not cancel a job merely because a newer job arrives if the older job is executing an operation that must complete, such as a migration or an approved release. Clearly distinguish which operations are safe to cancel and which require completion or rollback mechanisms.

### 5.2. Timeouts, cancellation, and cleanup

Every job should have a maximum duration aligned with its goal. Steps may need shorter timeouts than the overall job to fail fast.

Upon cancellation or timeout:

- Terminate child processes and containers.
- Revoke temporary credentials where possible.
- Delete temporary workspaces and sensitive mounts.
- Prevent daemons or background processes from continuing to run.
- Log termination reason and consumed duration.
- Ensure interrupted operations do not leave inconsistent release states.

Cleanup must be idempotent so it can rerun safely. For deployment operations, distinguish canceling before changes, canceling mid-flight, and canceling after changes have applied.

### 5.3. Rate limiting and backpressure

Rate limits cap the rate at which requests are accepted or processed. Backpressure slows down or rejects load sources when downstream systems lose capacity.

Apply by:

- Principal or service account.
- Repository or team.
- Event type.
- API endpoint or dependent service.
- Resource type, such as publish, scan, or deploy.
- Short and long time windows.

When the system is overloaded:

- Return retry-after statuses with a wait interval.
- Place requests into a bounded queue.
- Reject duplicate events.
- Pause low-priority workflows.
- Reduce matrix job counts or batch sizes.
- Open circuit breakers for failing dependent services.

Queues must also be bounded. An unbounded queue merely shifts the problem from runners into memory and wait times.

### 5.4. Budgeted retries

A retry policy should define:

| Property | Question |
|---|---|
| Retryable errors | Which timeouts, throttles, or network errors count as transient? |
| Maximum attempts | At most how many attempts per operation? |
| Backoff | By what rule do wait intervals increase? |
| Jitter | Are clients spread out in retry timing? |
| Total duration | Do retries stay within the pipeline deadline? |
| Idempotency | Is the operation safe to repeat? |
| Circuit breaker | When should calls to the service be paused? |
| Evidence | Are attempt counts and reasons logged? |

Never auto-retry errors such as missing permissions, policy denials, wrong secrets, or invalid inputs. Those errors must be fixed at the source; retrying only adds load and obscures root causes.

### 5.5. Managing runner pools and priorities

Classify runners by:

- Trust level of executed code.
- Network access and internal resource permissions.
- CPU, memory, GPU, or disk requirements.
- Priority level and job purpose.
- Ability to destroy, rebuild, and clean.

Maintain quotas and fairness so one workflow cannot starve runners. Release, security patching, or recovery tasks can have dedicated standby pools. Self-hosted runners need bounded autoscaling; do not let an abnormal trigger burst spin up uncontrolled machine counts.

### 5.6. Artifact, cache, and log limits

Establish policies by data type:

- Test artifacts have short retention.
- Release artifacts are retained per operational and audit requirements.
- Caches have quotas, size limits, and trust-level namespaces.
- Logs have retention periods, size limits, and access controls.
- Audit evidence is protected from arbitrary deletion or overwriting.

Measure storage growth rates. If a workflow starts producing several times more artifacts or logs than baseline, early alerts can prevent storage exhaustion before release jobs are affected.

## 6. Example policy-based limit configuration

The example below is a **conceptual configuration model**, not direct syntax for a specific CI platform. Its purpose is to show necessary limits; when implementing, map each property to the corresponding platform feature.

```yaml
workflow_policy:
  triggers:
    allowed_events:
      - pull_request
      - push
    allowed_branches:
      - main
      - release/*
    ignore_automation_origin_when:
      operation: generated_report

  execution:
    max_parallel_jobs: 12
    max_matrix_entries: 24
    job_timeout_minutes: 30
    workflow_timeout_minutes: 90
    max_child_dispatches_per_run: 3

  retry:
    max_attempts: 2
    strategy: exponential_backoff_with_jitter
    retryable_errors:
      - transient_network
      - service_throttling

  deduplication:
    key_fields:
      - event_id
      - repository
      - commit
      - workflow
      - operation
    retention_minutes: 120

  storage:
    max_artifact_bytes_per_run: 500000000
    max_cache_bytes_per_repository: 2000000000
    test_artifact_retention_days: 7

  protection:
    require_approval_for_wide_matrix: true
    preserve_release_runner_capacity: true
    stop_on_dispatch_limit: true
```

Items to verify when translating into real configuration:

- Triggers accept only needed event types and branches.
- Matrix entry counts and child jobs are bounded before provisioning runners.
- Timeouts cover both jobs and workflow chains.
- Retries apply only to transient errors with a total budget.
- Deduplication keys derive from authenticated events.
- Storage quotas do not erase release evidence.
- Wide-scope scans require approval or run on dedicated schedules.
- Runner capacity for critical work is protected.

Do not use the numbers in the example as universal defaults. Set thresholds based on actual measurements, provider quotas, release SLAs, and criticality of each workload.

## 7. Early detection and monitoring

### 7.1. Metrics to track

| Category | Metrics | Anomaly indicators |
|---|---|---|
| Triggers | Event count by type, actor, repository | Sudden spike or same event repeating frequently |
| Queue | Queue depth, p50/p95 wait time | Queue growing continuously while runner count is constant |
| Jobs | Run counts, concurrent jobs, duration | One workflow spawning more jobs than baseline |
| Retries | Retry count, retry rate, retries per service | Many jobs simultaneously retrying one dependency |
| Runners | CPU, memory, disk, network, idle time | Pool saturated or runners failing to release |
| Storage | Artifact bytes, cache bytes, log bytes | Rapid growth or abnormally many new keys |
| API | Request rate, throttling, timeouts, error rate | Approaching or exceeding service quotas |
| Cost | Cost per repository, workflow, team | Spike unrelated to known releases |
| Release | Time from merge to deploy | Release jobs delayed by low-priority load |

Track across time and per actor/entity. Organization-wide job totals may look normal while a single repository generates anomalous load.

### 7.2. Detecting loops

Useful indicators:

- The same workflow triggered repeatedly with commits or artifacts sharing close lineage.
- Event chains sharing a correlation ID yet exceeding expected hop counts.
- A bot creating commits or comments and then receiving events from its own changes.
- Workflows A and B alternating in spawning new runs.
- Run counts rising with no corresponding source code changes.
- The same digest repeatedly published or deployed.
- Ratio of automation events to user events climbing abnormally.

Record event ID, parent run ID, actor, commit, artifact digest, and workflow version to reconstruct chains. Without lineage tracking, loop investigation struggles to distinguish loops from many independent requests.

### 7.3. Threshold- and baseline-based alerting

Do not apply one fixed threshold to every repository. Build baselines according to:

- Normal weekdays vs. release windows.
- Workflow type and repository size.
- Number of changes or affected components.
- Team activity levels.
- Actual runner quotas and capacities.

Combine absolute thresholds with deviation from baseline. For example, alert when a workflow's run rate multiplies over a short window, or when the release runner queue exceeds allowed wait time.

Alerts must identify load source, workflow, actor, queue, and affected resource. An alert saying merely "CI is slow" does not equip operators to pick the right action.

## 8. Verifying controls through bounded testing

### 8.1. Risk – control – evidence matrix

| Risk | Control | Safe test | Passing evidence |
|---|---|---|---|
| Matrix spawns too many jobs | Cap entry counts | Submit input exceeding threshold in sandbox | Job rejected before provisioning runners |
| Self-triggering workflow loop | Trigger filters, event origin, and hop limit | Use simulated events for a short chain | Chain halts at limit with log entry |
| Duplicate webhook deliveries | Idempotency and deduplication | Resend identical event ID | Only one operation executes |
| Retry storm | Retry budget, backoff, and circuit breaker | Simulate service returning throttling | Call count bounded with wait intervals |
| Job holds runner too long | Timeout and cleanup | Run test job exceeding duration limit | Job canceled, processes and runner cleaned |
| Abnormal artifact or log growth | Quotas and retention | Upload test data exceeding limits | Upload blocked or retention enforced |
| One team starves runners | Quotas and fairness | Generate test load from multiple teams | Other teams retain policy-allocated capacity |
| Dependent API overloaded | Rate limit and backpressure | Simulate controlled error responses | Pipeline throttles down or pauses properly |

### 8.2. Positive and negative testing

Positive tests confirm legitimate work still runs:

- A normal pull request spawns the exact needed number of jobs.
- A valid build, publish, and deploy chain completes.
- A new webhook is processed.
- Retries for transient network errors complete within budget.
- Critical release jobs still obtain runners per targets.

Negative tests confirm the system rejects or limits invalid actions:

- Oversized matrices are blocked.
- Duplicate events do not trigger a second operation.
- Workflows exceeding hop limits stop.
- Timed-out jobs are canceled.
- Retries exceeding budget do not continue.
- Over-quota uploads are rejected.
- Under-privileged callers cannot dispatch or trigger sensitive workflows.

Do not verify solely that the job shows failed status. Check that the runner does not keep running, spawns no unexpected child jobs, and leaves no unneeded artifacts or credentials behind.

### 8.3. Testing in controlled environments

Load and loop tests require strict boundaries:

- Run only in sandboxes or test repositories.
- Use mock data and minimal-privilege tokens.
- Cap job counts, durations, storage sizes, and request counts.
- Assign an observer and a test kill switch.
- Never generate load affecting production runner pools or services.
- Save metrics and logs to compare against expected outcomes.
- Clean up test resources upon completion.

The goal is proving limits work, not exhausting the real system.

## 9. Responding when a pipeline is abused or disrupted

### 9.1. Incident triage

Initial signs may include:

- Rapidly growing queues and release jobs failing to start.
- One workflow generating abnormal run counts.
- Runner pools saturated or many runners hung.
- API or CI quotas being consumed rapidly.
- Sudden spikes in artifacts, caches, or logs.
- Dependency services returning throttling or timeouts.
- A workflow chain emitting repeated events.

Determine blast radius: repositories, workflows, actors, runner pools, dependent services, release environments, and timeframe.

### 9.2. Containment and load shedding

Depending on cause:

1. Pause load-causing triggers or workflows per operational runbooks.
2. Restrict actors, tokens, or endpoints generating anomalous events.
3. Cancel duplicate, obsolete, or non-priority jobs.
4. Reduce concurrency and fan-out.
5. Pause retries against overloaded services.
6. Enable rate limits or circuit breakers.
7. Preserve runner capacity for security checks, patching, and critical releases.
8. Break looping automation chains by blocking the identified trigger edge.
9. Preserve logs, event IDs, and audits before purging data.

Do not mass-delete artifacts or audit logs to shed load. If storage must be freed, apply retention to temporary data per policy and document decisions.

### 9.3. Controlled recovery

Once the load source is blocked:

- Verify queues are draining and runners are freeing up.
- Confirm quotas, registries, caches, and dependent services have recovered.
- Run a small test workflow and a release workflow within approved scope.
- Re-enable triggers in batches rather than all at once.
- Confirm no loops or retry storms remain.
- Monitor metrics during a post-recovery stabilization period.
- Document root cause, impact, mitigations, and preventive changes.

If the incident involved an abused token, revoke or rotate affected credentials and audit actions taken under that identity.

### 9.4. Investigative evidence

Collect:

- Event ID, event type, actor, and receipt timestamp.
- Repository, branch, commit, and workflow version.
- Parent run ID, child run ID, and correlation ID.
- Job count, matrix size, concurrency, and retry count.
- Runner ID, runtime, and consumed resources.
- API request IDs, response codes, and throttling details.
- Artifact digests, sizes, and retention states.
- Rate limit, deduplication, cancellation, and circuit breaker decisions.
- Configuration or policy changes near incident onset.

Never write tokens, secrets, or sensitive data payloads into incident records. Use appropriate IDs or fingerprints to link credentials without exposing values.

## 10. Common mistakes

**Limiting runner counts without limiting job counts.** Queues can still swell, raising latency and consuming quotas. Limit both job creation rate and queued job counts.

**Using timeouts alone.** Timeouts do not stop fan-out, retry storms, or thousands of short jobs. Combine timeouts with concurrency, rate limits, deduplication, and quotas.

**Relying on bot names to break loops.** Names may not reflect true identities and multiple automations can share principals. Check authenticated actors, event origins, and relationships across runs.

**Retrying all errors.** Retrying auth or policy errors merely adds load. Classify errors and set budgets across the call chain.

**Using unbounded queues.** Queues only defer failure and can inflate wait times indefinitely. Enforce limits, expiration times, and priority policies.

**Canceling every old job when a new job arrives.** Certain release or deployment operations are unsafe to cancel mid-flight. Classify operations by cancelability and provide recovery mechanisms.

**Using caches without quotas.** Continuously changing cache keys can rapidly expand storage and add download overhead. Limit size, key counts, and retention.

**Deleting logs to cut costs without considering audit needs.** Critical evidence can be lost. Separate temporary debug data from required logs and evidence.

**Unbounded runner autoscaling.** Autoscaling can turn a trigger loop into a massive bill. Cap instances, budgets, and scaling circuit breakers.

## 11. Self-check list

Before putting a workflow into operation, confirm:

- [ ] Inventoried runners, quotas, APIs, storage, and dependent services.
- [ ] Defined queue wait time, completion time, and throughput targets.
- [ ] Listed every trigger source and principal capable of generating events.
- [ ] Mapped event and workflow graphs to spot circular call chains.
- [ ] Triggers are constrained by event type, branch, actor, and required context.
- [ ] Matrix, fan-out, child job counts, and concurrency are bounded.
- [ ] Jobs and workflows have timeouts; cancellation cleans processes and resources.
- [ ] Retries have error classification, attempt limits, backoff, and jitter.
- [ ] Webhooks and non-idempotent operations have deduplication keys.
- [ ] Rate limits, backpressure, and bounded queues are in place.
- [ ] Runner pools have quotas, fairness, and standby capacity for critical work.
- [ ] Artifacts, caches, and logs have appropriate quotas and retention.
- [ ] Metrics exist per actor, repository, workflow, queue, retry, and cost.
- [ ] Tested trigger loops and duplicate webhooks in a sandbox.
- [ ] Tested job cancellation, runner cleanup, and post-incident recovery.
- [ ] Runbooks exist to halt trigger sources, shed load, and recover step by step.
- [ ] Audit evidence suffices to link event, caller, workflow, job, and consumed resources.

## Conclusion

Resource abuse and trigger loops can disrupt pipelines even when source code and artifacts remain protected. The threat model must track event sources, workflow chains, job creation rights, and resources consumed per run. Limiting concurrency, fan-out, duration, retries, storage size, and service call rates keeps load under control; idempotency, deduplication, event origin checks, and depth limits prevent loops; metrics and audits enable evidence-based detection and recovery. When limits are verified in safe environments and aligned with availability goals, the pipeline can continue serving critical work even when a trigger source or dependent service fails.

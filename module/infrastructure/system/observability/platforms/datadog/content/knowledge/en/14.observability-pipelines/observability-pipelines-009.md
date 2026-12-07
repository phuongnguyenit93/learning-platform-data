# Deploying, Upgrading, and Monitoring Pipeline Health

A running Observability Pipelines Worker is not enough to conclude a pipeline is healthy. Sources might not be sending data, a new configuration might not be active yet, a processor might be dropping the wrong events, or a destination might be rejecting payloads. During an upgrade, these issues can occur even when the deployment tool reports success.

Operating a pipeline requires linking three layers of evidence: the runtime has the right version and configuration; components receive, process, and send properly; and fresh data arrives at the destination with the intended content and context. This is the basis for controlled rollouts, grouped upgrades, and detecting degradation before losing system investigation capability.

This lesson focuses on a logs path using Datadog Observability Pipelines. Specific deployment, remote configuration, buffering, health endpoint, and telemetry capabilities depend on Worker version, connectors, and environment. YAML structures in this lesson describe management intent, not schemas to load directly into the Worker.

## 1. Defining the deployment unit

Before installing or changing versions, document what the pipeline consists of:

```text
Log sources
  → protocol and source connector
  → Worker or Worker group
  → processors and branches
  → destination connector
  → where data can be consumed
```

The control plane manages intent and operational metadata per supported capabilities. The Worker executes the data plane in its deployed environment. The two are related, but neither replaces evidence from the other.

| Component | Information to manage |
| --- | --- |
| Worker runtime | Version/build, package or image, relevant OS/architecture |
| Pipeline configuration | Canonical source, revision, components, and processing order |
| Deployment scope | Environment, region, resource group, and owners |
| Sources/destinations | Endpoints, protocols, permissions, and data scope |
| Secrets | References, provisioning source, and rotation process |
| Persistent state | Buffers/checkpoints or runtime data per capabilities |
| Observability | Telemetry, local checks, and end-to-end probes |

A multi-Worker setup needs to know which subset of sources each instance handles. Do not track only total replica count while ignoring how data is distributed.

## 2. Desired state vs. actual state

### 2.1. Desired state

What is declared in the configuration source or management system: which artifact, which pipeline, instance count, and deployment parameters.

For example, a repository has a new image version and configuration revision B. That alone does not prove running processes are using both changes.

### 2.2. Actual state

Must be verified at runtime using information provided by the deployment:

- Which processes/containers are running.
- Which version/build is actually executing.
- Which configuration is loaded and whether apply errors exist.
- Which sources, processors, and destinations are active.
- Whether new data traverses the entire path.

During a rollout, one group may still run the old version while another has switched. An aggregate green status should not replace verifying each critical group.

### 2.3. Canonical management source

Package managers, machine images, container definitions, charts, operators, or GitOps can manage the runtime differently. Pick a durable source of change appropriate to your deployment.

Editing a resource managed by another controller directly may be overwritten. Editing the canonical source without applying it also does not change running Workers.

## 3. Prerequisites before deployment

### 3.1. Verify end-to-end compatibility

Check that the Worker version supports the exact planned sources, processors, destinations, and configuration options. Do not verify only that a source accepts HTTP while ignoring payload schemas and output semantics.

If the pipeline carries metrics or generates metrics from logs, verify that capability separately. Worker telemetry does not prove it handles every application metric.

### 3.2. Permissions and connectivity

Separate the relationships:

1. Sources are permitted to send to the Worker, or the Worker is permitted to read sources.
2. The Worker can exchange management information per deployment mechanism.
3. The Worker has permission to send to each destination.
4. The deployment system can pull artifacts and supply secrets.

DNS, proxies, TLS, and network policies must be tested from the Worker environment. A browser on an operator's laptop opening Datadog does not prove every required endpoint is reachable.

### 3.3. Resources

Estimate based on data volume, record size, processor work, and output capacity. Regexes, multi-layer parsing, lookups, and payload copying have different costs.

Required resources include CPU/RAM, network, and disk if disk-backed features are used. Disk buffer capacity does not substitute for fast enough I/O, and buffer limits do not equal total process memory limits.

### 3.4. Data identity

Standardize `service`, `env`, `version`, and source identifiers where meaningful. A collector or Worker should not stamp its own service or host onto every log if it is not the event's origin.

Use non-sensitive fixtures for testing. You do not need real keys, tokens, or customer payloads to prove a pipeline works.

## 4. Source design and availability

### 4.1. A single Worker is a single failure domain

If every source sends to only one Worker, stopping that Worker can disrupt the path. Upstream buffering and retry capabilities determine part of the impact.

Multiple Workers can improve availability when designed with an appropriate source distribution mechanism. Do not assume merely increasing replicas provides failover or proper work splitting.

### 4.2. The connector dictates how sources split

An active push source behind a load balancer behaves differently from a source read by multiple consumers. A file/checkpoint also has a different lifecycle than a message stream.

Determine:

| Question | Reason |
| --- | --- |
| Which instance receives a given record? | Understand processing scope and load balancing |
| Do multiple instances read concurrently? | Avoid unintended duplicates |
| When one instance stops, how do sources shift? | Understand disruption and retries |
| Where do read state and buffers live? | Know which data belongs to each instance |
| Does the data require ordering? | Avoid assuming global order from parallel processing |

### 4.3. Failover must preserve processing policy

A direct bypass path can skip mandatory masking or filtering steps. If a backup path is needed, design it with the same data contract, not just the same final endpoint.

Do not use "still able to forward" as the sole criterion if output content changed outside requirements.

## 5. Preparing an end-to-end fixture suite

A small suite can include:

| Sample | Meaning | Expectation |
| --- | --- | --- |
| A | Valid application event | Parsed and context kept accurately |
| B | Synthetic error | Error evidence retained per contract |
| C | Event identified as noise | Filtered out on the intended branch |
| D | Field requiring masking with fake value | Output no longer contains original fixture value in relevant locations |
| E | Schema-invalid data | Explicitly designed error/fallback behavior |
| F | Event after source or destination recovers | New data passes through and healthy state resumes |

Example test payload:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "pipeline_deployment_probe",
  "sequence": 1,
  "duration_ms": 1200,
  "message": "Synthetic pipeline deployment test"
}
```

Sources must emit valid timestamps per schema. `sequence` is a detail attribute for the test run and does not need to become a new metric tag on every record.

Define expected logical record counts per branch. If a pipeline fans out or splits one record into many, total output does not equal total input.

## 6. Small-scope initial deployment

```mermaid
flowchart LR
    P[Prepare runtime and configuration] --> V[Test fixtures with supported tools]
    V --> C[Deploy to a small lab scope]
    C --> R[Verify loaded version and configuration]
    R --> E[Verify data at destination]
    E --> O[Assess health and usage]
    O --> W[Expand when criteria pass]
```

### Step 1: test logic before connecting real sources

Use preview/test if supported by the product, with fixtures covering both matching and non-matching cases. A passing preview does not test networking, secrets, or real source/output connectors.

### Step 2: deploy the runtime

Provision artifacts, configuration, secret references, networking, and storage through the canonical management source. Confirm the runtime is active without crash loops and has loaded the expected configuration.

### Step 3: connect one clearly scoped source

Keep the old path or rollback plan per an approved cutover design. If running both in parallel for comparison, limit sources and duration, and account for duplicates that may appear.

Do not accidentally let both paths count as real traffic in reports or log-based metrics.

### Step 4: verify end-to-end

Send fixtures through the real source. Inspect results at the destination, including `service`/`env`, timestamp, fields, masking, and chosen branch.

Data reaching Datadog yet missing from a query can also stem from indexing/datasets, time range, permissions, or parsing. Separate transport failures from usability issues.

### Step 5: expand based on criteria

Based on health, resources, buffers, latency, and output content, roll out to the next group. Do not rely solely on a deployment tool reporting success.

## 7. Layering health monitoring

| Layer | Evidence | What it does not prove |
| --- | --- | --- |
| Liveness | Process is alive, not crash-looping | Sources/destinations are valid or data makes sense |
| Configuration | Runtime loaded expected revision per available info | Processors produce right business results |
| Readiness | Connector can accept per appropriate check | Data reached and was persisted at destination |
| Data flow | Input, output, errors, buffers exist per stage | Content was parsed/masked properly in all cases |
| End-to-end | Fixtures arrive at right destination matching contract | Coverage of all sources or all load conditions |

Do not let a single health endpoint replace all layers. If a deployment exposes a check endpoint, understand exactly which conditions its status reflects.

In orchestrators, too strict a probe can restart a Worker draining backlog; too lenient a probe can keep an instance unable to receive pipeline data. Design around real semantics and state lifecycles.

## 8. Signals to observe per component

### Sources

- Receive rate and workload variations.
- Connection or read-permission failures.
- Unexpectedly silent sources.
- Data rejected by protocol or schema at ingress.

Zero input can reflect inactivity, lost sources, or broken send paths. Additional signals are needed to tell them apart.

### Processors

- Parse or validation errors.
- Unmatched lookups or missing required fields.
- Filtered counts by event type when available.
- Processing time/cost and changing payload sizes.

A filter dropping heavily may be intentional; compare against rules and baseline. A processor running without technical errors can still assign the wrong service or convert units twice.

### Buffer

- Fill level and actual limits.
- Growth/drain trend and age of queued data.
- Dropped data or backpressure per configuration.
- Related memory/disk resources.

A small queue growing steadily can be more concerning than a large queue draining after a load spike.

### Destinations

- Successful send rate as defined by the connector.
- Auth errors, rejections, throttling, and transient errors.
- Retries and ambiguous outcomes.
- Whether each branch works properly.

One healthy output does not prove the remaining outputs are healthy. Cross-branch impact must be checked against actual architecture.

### Runtime

CPU, RAM, I/O, disk space, restarts, and resource conditions. Correlate with throughput, record size, and workload type rather than looking at absolute values alone.

Specific metric names depend on the deployment. Do not invent metric names and treat an empty query as a no-errors signal.

## 9. Buffers and recovery time

A simple steady-state model can be used:

```text
Backlog growth rate = ingress rate - egress rate
```

When ingress exceeds egress, approximate time to full:

```text
Time to full =
    remaining usable buffer capacity / backlog growth rate
```

Consistent-unit example: input 8 MiB/s, output 5 MiB/s, free usable buffer 3 GiB. Backlog grows at 3 MiB/s; 3 GiB equals 3072 MiB, so theoretical time to full is 1024 seconds, about 17 minutes 4 seconds.

This model omits overhead, compression, actual limits, jitter, and in-flight data. Use it to ask questions and confirm with measurements.

After the destination recovers, output must exceed input for backlog to shrink:

```text
Approximate drain time =
    backlog / (egress rate - ingress rate)
```

Recovering output merely equal to input stops backlog growth without draining old data. Thus, surplus capacity is required for recovery, not just steady-state operation.

## 10. Designing actionable alerts

| Condition | Action it should prompt |
| --- | --- |
| Worker unstable | Check runtime, configuration, resources, and rollout |
| Critical source silent | Check source, networking, permissions, and heartbeat |
| Parse errors spike after deploy | Check schema and related processors |
| Buffer growing continuously | Find source/processor/output bottleneck and recovery capacity |
| Data being dropped | Determine scope, full policy, and recoverability |
| Destination rejecting persistently | Check auth, endpoint, limits, and error responses |
| End-to-end fixture failing | Trace back to the last boundary with evidence |

Thresholds should reflect baselines and impact. A buffer at 70% means something very different when draining fast versus growing steadily with zero output.

Notifications should include pipeline, environment, branch/component, time window, and where to start checking. Ownership must be clear so source errors are not bounced between teams.

Health data sent through the same failing output can also be lost. Keep local inspection capability or a suitable complementary observation mechanism.

## 11. Preparing for upgrades

### Establish a baseline

Record version, configuration, throughput, errors, buffers, end-to-end latency, and resources over a window with representative activity.

A Worker with zero input during testing is insufficient to test the new version's processing behavior.

### Select the target artifact

Pick a specific version/build after reviewing release notes and compatibility with components in use. For containers or packages, record a reproducible artifact per organizational mechanisms.

Do not let each instance pull a different build depending on start time and call it the same upgrade wave.

### Verify configuration and state

Configuration sources are recoverable; secrets are referenced accurately; buffer or checkpoint migration/retention is verified per support.

Disk buffers do not automatically survive every kind of container recreation or node loss. Storage location, permissions, and lifecycle partly determine that capability.

### Set stop criteria

Examples: crash loops, critical data loss beyond expected windows, wrong output metadata, failing masking, new parse errors, or unexplained resource spikes.

Define criteria before expanding so decisions do not depend on gut feeling after changes.

## 12. Upgrading in groups

### Lab group

Run the fixture suite through the target version, checking kept, filtered, and error records. Test components matching production, and document anything not yet representative.

### Representative canary

Pick a small group with the right source/processor/destination types and real activity. If the fleet spans multiple runtime or connector types, a canary may be needed for each significant variation.

### Observe across sufficient cycles

Observation windows must cover batched sources, check/telemetry updates, and fresh data reaching destinations. There is no fixed number of minutes for all pipelines.

### Expand with limits

Verify runtime/configuration, per-component health, and end-to-end fixtures before the next wave. Document completed groups, unchanged groups, and exceptions with owners.

If halting a rollout, do not assume upgraded instances automatically revert to the prior version. Re-inventory actual state.

## 13. Shutdown, drain, and rollback

Before stopping a Worker, understand how sources can pause or shift traffic, how buffers can drain per supported mechanisms, and how much termination time the deployment system grants.

Do not assume a stop signal always guarantees flushing all data. A slow destination can prevent draining within the limit; decisions must match requirements and runtime capabilities.

Rollback must verify:

- Prior artifact/configuration is still available.
- Prior version is compatible with existing state.
- Storage/buffers/checkpoints can be used in a supported way.
- Sources/destinations and permissions still match.
- Mandatory data processing paths remain intact.

Do not wipe runtime state as a default fix for every error. Doing so can lose queued data or alter read offsets.

After rollback, verify version/configuration alongside new data. Reverting a version number is not enough if configuration or state differs from before.

## 14. Checking for loss, duplicates, and late arrivals

A successful send at a source may confirm only one hop. Retries after ambiguous responses can re-send; old data draining after a backlog can arrive late.

For bounded tests, you can keep `event_name` and `sequence` in logs for reconciliation. Never put unique sequence values into every metric tag to count via high cardinality.

Separate:

| Phenomenon | Questions |
| --- | --- |
| Missing record | Intentionally filtered, still buffered, dropped, or never generated by source? |
| Duplicate record | Retries, two collection paths, or multiple instances reading together? |
| Late record | Buffer, batched source, retries, or wrong source timestamp? |
| Output exceeds input | Valid fan-out/record split or unintended duplication? |

Network counters do not necessarily share units with logical record counts. One batch holds multiple logs; retries increase send counts while source event counts stay unchanged.

## 15. Handover deployment record

Example management intent:

```yaml
deployment_record:
  pipeline: learning-checkout-logs
  env: lab
  owner: observability-team
  worker_artifact: "<VERIFIED_ARTIFACT>"
  configuration_revision: "<REVISION>"
  scope: "<WORKER_GROUP>"
  verification:
    - runtime_matches_target
    - configuration_loaded
    - required_sources_active
    - required_destinations_healthy
    - synthetic_records_match_output_contract
    - buffer_and_resource_trends_acceptable
  recovery:
    artifact: "<VERIFIED_ARTIFACT>"
    configuration: "<RECOVERY_CONFIGURATION>"
    state_compatibility: "<VERIFIED_CONDITIONS>"
```

Do not put secret values in the record. Add queries, timestamps, fixture evidence, and any windows where data could be disrupted during changes.

A complete report must include exceptions. "Most Workers upgraded" is not enough if the remaining group handles a critical source.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Checking only process liveness | Misses source/output failures and wrong semantics | Multi-layer monitoring and end-to-end fixtures |
| Treating saved config as deployed | Runtime keeps running another version | Reconcile actual state |
| Canary lacks representative traffic | Bugs surface only after expansion | Select by connector and workload |
| Treating more replicas as automatic HA | Duplicate reads or unshifted sources | Design distribution alongside state |
| Ignoring buffers because space remains | Backlog grows until hitting limit | Track growth rate and data age |
| Treating output equal to input as recovered | Old queued data has not drained | Monitor surplus capacity and backlog |
| Rolling back by deleting state | Data loss or duplicate reads | Understand state compatibility/lifecycle |
| Recovering via a processing-bypass path | Violates output contract | Preserve data policies on backup paths |
| Missing in query assumed as delivery loss | Overlooks time range, dataset, or permissions | Check final boundary with evidence |

## 17. Lab exercise: deployment and monitoring

In an approved environment, or by design if no runtime is available yet:

1. Diagram source–Worker–destination along with the configuration management path.
2. Record artifacts, revisions, secret references, and owners.
3. Verify compatibility for every critical component.
4. Create fixtures covering keep, filter, mask, and schema errors.
5. Design verification layers for runtime, configuration, data flow, and end-to-end.
6. Perform or describe a small rollout, recording evidence at the destination.
7. Build a baseline and stop criteria for a canary upgrade.
8. Calculate buffer time-to-full and drain time from hypothetical rates in matching units.
9. Describe shutdown/drain, rollback, and state compatibility.
10. Write a report covering completed scope, exceptions, and unverified data limits.

This lesson is complete when you can prove a pipeline runs the right configuration and new data meets its contract at destinations. Deploying, upgrading, and monitoring Observability Pipelines health must work together so Datadog observability remains a trustworthy source of evidence as systems change or encounter incidents.
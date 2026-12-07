# Creating operational runbooks and telemetry recovery verification

The telemetry pipeline is the system carrying metrics, logs, traces, and profiles from their origin to where they can be queried, visualized, and alerted on. When this pipeline fails, business applications may still run smoothly while operators lose visibility into their state.

A useful operational runbook must help on-call engineers scope impact, locate the break, recover the exact failing component, and prove telemetry returned with accurate meaning. Seeing an Agent or Worker restart is just one milestone. New data may arrive while backlogs have not yet drained, events were lost, or retries produced duplicate records.

This lesson builds runbooks mapped to signal paths across Datadog and related Agents, SDKs, Collectors, or pipelines. Recovery verification uses scoped tests and pre/during/post-failure evidence, without assuming every delivery path shares identical buffering and replay capabilities.

## 1. Define runbook scope

Every runbook needs an explicit opening statement:

```text
This runbook covers telemetry from workload group X
failing to reach the right Datadog organization/site or arriving too late.
Scope includes sources, Agent/Collector, pipelines, and linked queries/alerts.
```

Do not lump every failure into "Datadog is down." Distinguish:

- Source failing to emit data.
- Receiver failing to ingest or process data.
- Delivery to destination failing.
- Queue growth, backlog, or drops.
- Data arriving yet unqueryable under current scope.
- Monitor evaluation or notifications misbehaving.
- Destination UI/platform issues outside the team's control.

A runbook does not need every config line. It must specify where to find evidence, which action fits which condition, and expected post-step outcomes.

## 2. Map the path for every signal

Illustrative architecture:

```text
Metrics:
  app/check → DogStatsD/Agent/Collector → intake → query → monitor

Logs:
  file/stdout/SDK → collector → processor/buffer → destination → index/search

Traces:
  SDK → Agent or Collector → intake → ingestion/retention → trace search

Profiles:
  profiler → configured upload path → profile search
```

Your diagram must match the live system. Signals can bypass the Agent, flow through a dedicated Worker, or fan out to multiple destinations.

For each arrow, document transport, endpoint or config source, identity, owner, and verification method. Never embed API keys or passwords in diagrams; reference only where secrets and permissions are managed.

The Datadog Agent routes outbound traffic to destinations varying by product and site. Runbooks must reference exact destinations for your site and enabled features rather than testing one hostname and assuming all signals pass. [Agent Network Traffic](https://docs.datadoghq.com/agent/configuration/network/)

Keep business traffic alongside telemetry paths. A successful request does not prove logs or traces shipped, and telemetry recovery does not prove the business service is healthy.

## 3. Build a minimal inventory table

| Field | What to record |
| --- | --- |
| Owner | Responsible team per hop and escalation path |
| Signals | Which metrics/logs/traces/profiles must be protected |
| Versions | Agent, SDK, Collector, Worker, runtime |
| Topology | Hosts/containers/nodes/clusters and deployment setups |
| Configuration | Authoritative management source, live version, last-known-good |
| Identity | Site/org, env, service, host/resource |
| Buffers | Location, type, capacity, limits, and lifecycle |
| Retries | Which component owns retries and stop conditions |
| Observability | Health, queues, errors, drops, lag, reference queries |
| Operations | Required privileges, tools, and recovery actions |
| Verification | Probes, windows, and pass criteria |

Distinguish "configured" from "tested." A destination configured with a disk buffer does not prove the volume is persistently mounted or survives pod replacement.

Record the last verified timestamp. Changes to SDKs, Agents, topology, pipelines, or secret delivery can invalidate older assumptions.

## 4. Define recovery across three milestones

Separate at least:

1. **New data arriving:** a fresh probe traverses the full pipeline.
2. **Freshness restored:** latency and backlog return to acceptable bounds.
3. **Verification complete:** loss/duplication quantified and consumers verified healthy.

Sample timeline:

```text
t0: failure begins
t_detect: detected and acknowledged
t_restore: direct root cause resolved
t_first: first new data verified at destination
t_fresh: freshness meets target
t_drained: backlog returns to defined baseline
t_verified: data quality and consumer checks complete
```

Milestones can occur in different orders in specific architectures. Record them as observations rather than forcing outcomes into a single rigid template.

"Telemetry RTO" must state which milestone it measures. Recovering a process in one minute while waiting another hour for fresh data are two very different outcomes.

Data-loss budgets must also be per signal: event counts, gap durations, critical trace sets, or profile periods. Never use one generic duration to measure every kind of telemetry loss.

## 5. Define data expectations per path

| Signal | Expected verification | Limitation to record |
| --- | --- | --- |
| Periodic gauge | Fresh points on cadence, right unit and tags | Cannot reconstruct unmeasured past state |
| Count/rate | Accurate interval totals | Must understand intervals and aggregation |
| Test logs | Expected event matchable by ID | Filters, quotas, rotation, and retries can affect |
| Test traces | Expected trace structure/parents and spans | Sampling, export, and indexing differ |
| Profiles | Fresh profiling intervals appear | Upload and engine follow distinct lifecycles |

Do not equate "sent successfully" with "queryable." Data may arrive yet be filtered out, excluded from indexing, or viewed under the wrong window.

For traces, Live Search inspects all ingested spans over a rolling 15-minute window, distinct from indexed spans. Runbooks must name which search mode to use when checking a new trace versus older records. [Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

For logs, index filters and exclusion filters determine what enters searchable indexes; absence from one index does not prove the log missed the pipeline. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/)

## 6. Design signals to detect pipeline failures

Combine multiple perspectives:

- Reporting cadence of always-on sources.
- Freshness of newest data at destination.
- Receive/send counts, errors, retries, queues, and drops at collectors.
- CPU, memory, disk usage, and restart status.
- End-to-end synthetic probes traversing the entire route.
- Monitor evaluation and notification path health.

Datadog handles missing data according to monitor settings. A brand-new monitor that has never evaluated valid data in the target scope is not proof that no-data alerting was tested. Test from valid active data and confirm transition behavior on loss. [Monitor Configuration](https://docs.datadoghq.com/monitors/configuration/)

Never use `default_zero()` or stale-value carry-forward to hide reporting gaps unless source semantics allow it. A green monitor may just reflect how missing data is handled.

Combine black-box probes from source to destination with white-box telemetry inside each hop; the two views complement each other. [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)

## 7. Prepare reference channels when observability itself breaks

If all pipeline health metrics travel exclusively over that same pipeline, a delivery outage blinds operators to fresh diagnostics.

Your runbook must list backup visibility sources for outages:

- Process/container or orchestrator health states.
- Scoped local logs.
- Protected internal telemetry endpoints.
- Counters/probe manifests at the test source.
- Local network/DNS/TLS checks from the sender.
- An independently designed backup alerting path if required by the org.

Do not assume every channel is independent. Two dashboards sharing one intake still go dark together. Another alert channel sharing one auth identity also carries shared dependencies.

Runbooks and contact lists must remain accessible during predicted outage scenarios. Document how emergency access works; never hardcode tokens inside runbooks to solve access problems.

## 8. On-call runbook template

```text
Title and scope:
Owner / backup escalation:
Doc version / last tested date:

Trigger conditions:
Potential impact:
Prerequisites and permissions:
Telemetry path diagram:
Config source and last-known-good revision:

1. Confirm site/org, scope, time range, freshness.
   Evidence:
   Expected outcome:

2. Identify first hop lacking valid recent evidence.
   Evidence:
   Next branch:

3. Apply scoped remediation.
   Authorized conditions:
   Expected side effects:
   Stop and rollback conditions:

4. Verify fresh data arrives.
5. Watch backlog, resources, retries/drops.
6. Reconcile loss/duplication and verify consumers.
7. Record timeline, limitations, and handoff.

Escalation:
Completion criteria:
Post-incident follow-ups and review date:
```

Every step needs an actionable outcome guiding the next decision. "Check Agent" is vague; "inspect Running Checks for integration X and verify samples in latest run" is executable and reportable.

Avoid defaulting to "restart" for every symptom. Restarts can destroy diagnostic state and drop memory-buffered telemetry, so justify every restart explicitly.

## 9. Initial triage during an incident

Start with these questions:

1. One signal affected or all signals?
2. One source/host/service or entire organization?
3. Missing completely, arriving late, or unqueryable?
4. Did onset align with deploys, network changes, secret rotation, or scaling?
5. Is the source still emitting data?
6. Which hop still shows fresh evidence?
7. Is backpressure or telemetry resource usage impacting the application?

Branching triage table:

| Observation | Priority branch |
| --- | --- |
| Source fails to emit probe | Source/instrumentation |
| Source emits, receiver misses | Transport, permissions, listener |
| Receiver gets it, processor drops/fails | Mapping/filters/processing errors |
| Queue grows, send fails | Network, auth, destination |
| Send succeeds, probe unqueryable | Site/org, time range, filters/indexes |
| Probe arrives, monitor silent | Query, scope, evaluation, notification |
| Fresh data arrives with high lag | Backlog or drain capacity |

This prioritizes evidence gathering rather than forcing rigid conclusions. Dual failures—like bad credentials plus a nearly full disk—can coexist.

## 10. Capture Agent status without immediate mutations

Example read-only commands on Linux with Datadog Agent:

```shell
sudo datadog-agent status
sudo datadog-agent configcheck
sudo datadog-agent hostname
```

`status`, `configcheck`, and `hostname` inspect runtime state and resolved configuration; adapt commands for your OS or container setup. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

Agent status presents Running Checks, config/load errors, hostname/clocks, forwarder, and signal subsections. Inspect samples, successful transactions, retry queues, and drops in the matching window. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

Do not stop at seeing service status `running`. An integration can fail inside a living process. Some successful forwarder transactions do not prove every telemetry type succeeds.

Runbooks must name exact processes/containers, including sidecars or companion components. After version upgrades, update section names and inspection commands if output formats changed.

Keep only needed excerpts. Config outputs may contain secrets; extract selectively and never auto-ship raw diagnostic bundles externally.

## 11. Recover from configuration, endpoint, and auth failures

When failure follows a change, compare live runtime config against the last-known-good state. Never read only repository files if rollout missed targets or runtime pulls overrides elsewhere.

Check:

- Target site and organization.
- Signal-matched endpoints and transports.
- Secret mount/injection accuracy.
- Credential validity, expiration, and provisioning status.
- Proxy/DNS/TLS from the exact sending runtime.
- Config reload timestamps and supported reload mechanisms.

Datadog troubleshooting guides checking proxy/connectivity, API key, site, and status when an Agent stops reporting. [Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/)

If rolling back, restore a verified known-good configuration instead of layering unverified tweaks. Confirm the reverted config loaded, then emit a fresh probe.

Never disable TLS verification as a "fix." Fix trust stores, proxies, or endpoints properly. Never fail over blindly to another Datadog site without pre-planned destination routing, permissions, config, and consumer updates.

## 12. Understand buffers and durability before restarting

Buffering does not automatically guarantee durability. Document for every buffer:

```text
When does data enter the buffer?
Which hop returns acknowledgment?
Is the buffer in RAM or on disk?
Does storage survive process/pod/node replacement?
Does full buffer block or drop?
What retry limits apply?
Where do checkpoints/state live?
Under what conditions is queued data unrecoverable?
```

Observability Pipelines separates memory vs. disk buffers and blocking vs. dropping when full. Memory buffers vanish across Worker restarts; disk buffers cut loss risk yet still depend on config and underlying storage lifecycle. Backpressure can propagate upstream to applications. [Buffering and Backpressure](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/)

In the OTel Collector, sending queues, retries, and `file_storage` are separate mechanisms. Persistent queues survive restarts yet remain bounded by disk, retry caps, and exporter behavior. [Collector Resiliency](https://opentelemetry.io/docs/collector/resiliency/)

Never claim "restarting loses zero data" solely because a buffer exists. Test exact restart modes and storage lifecycles. Process restarts, pod replacements, and node losses behave differently.

## 13. Estimate buffer capacity and drain duration

Under simplified assumptions:

```text
Backlog_bytes ≈ Input_bytes_per_second × Outage_seconds

Drain_seconds ≈ Backlog_bytes
                / (Output_bytes_per_second - New_input_bytes_per_second)
```

The drain formula applies only when outbound rate exceeds ongoing inbound rate and rates stay stable. Reserve headroom for bursts, metadata, serialization, retries, and buffer storage overhead.

Hypothetical example:

```text
Input: 8 MiB/second
Destination outage: 300 seconds
Accumulated backlog: ~2,400 MiB

After recovery:
Sustained output: 24 MiB/second
Ongoing input: 8 MiB/second
Net drain capacity: 16 MiB/second
Ideal drain time: 2,400 / 16 = 150 seconds
```

This is a lab estimate, not an operational SLA. If output merely equals input, backlogs never drain. If the destination throttles, adding Workers may not drain faster.

Compare against free memory/disk and upstream app impact. Larger buffers endure longer outages yet accumulate bigger backlogs and management overhead.

Track arrival/outbound rates, queue depth, and lag together; percentage of buffer full does not tell how old the oldest queued event has become.

## 14. Recover delivery without triggering secondary overload

Once the destination recovers:

1. Confirm one fresh probe passes through.
2. Verify retries succeed and queues begin shrinking.
3. Monitor CPU, memory, disk, network, and destination rate limits.
4. Confirm business traffic suffers no degradation.
5. Keep recovery pace aligned with end-to-end capacity.
6. Verify both old queued data and fresh data show accurate timestamps.

Never restart all collectors simultaneously just to force immediate retries without checking impact. Never purge queues just to clear health alerts; discarding queued telemetry is a formal decision requiring team documentation.

If backlogs continue growing post-recovery, locate the new bottleneck. Destination reachability may be restored while throttling, network bandwidth, serialization, or disk I/O still caps throughput.

When scaling up to drain, check stateful topologies and scrape ownership. Misconfigured scaling can duplicate data or split series/trace state unexpectedly.

## 15. Separate config recovery from data recovery

Config rollback repairs the pipeline going forward. It cannot recreate unmeasured gauges or uncreated spans.

Data can only be replayed if retained somewhere, readable, and acceptable at the destination. Before replaying, confirm:

- Which store actually retains the missing data.
- Exact missing interval and dataset scope.
- Timestamp limits, schemas, and intake constraints.
- Whether current filters/processors alter the meaning of old data.
- How consumers/monitors might react to late-arriving data.
- How replays/retries will be identified to reconcile duplicates.
- Expected resource and usage spikes.

Never replay wide history simply because a query missed records. First verify data truly missed the destination rather than sitting outside an index or query scope.

If an interval is unrecoverable, document scope, reason, and impact. "New stream is healthy" and "outage-window data is complete" are separate conclusions.

## 16. Build a probe suite with ground-truth controls

A minimal test suite might include:

| Probe | Source ground truth | Destination evidence |
| --- | --- | --- |
| Bounded gauge | Emitted value and time | Fresh point with expected scope/unit |
| Test count | Known interval count | Accurate aggregated result |
| Test logs | List of event IDs/sequences | Unique IDs, duplicates, arrival time |
| Test traces | Flow `A→B` and expected tree | Trace ID/parents and target spans |
| Profiles | Recorded workload intervals | Fresh profile under right service/version |

Use dedicated test namespaces/environments and bounded tags. Never inject unbounded event IDs into metric tags. For test logs, an ID attribute tracks a bounded test batch cleanly.

For sampled traces, know which traces are expected to survive. Never compare raw request counts against searchable traces and call the difference lost telemetry. Labs may use test sampling policies, provided differences from production are documented.

Store ground-truth manifests outside the pipeline under test per lab procedure. These are test artifacts, not production business data.

## 17. Design scoped recovery tests

Each test requires:

```text
Goal and hypothesis:
Environment / test source / destination:
Operator and observer:
Versions and configuration:
Input load, probe set, and ground truth:
Simulated fault:
Maximum duration:
Stop conditions:
Fault-clearance and recovery procedure:
Independent observation channel:
Targets for new data / freshness / backlog / loss-duplication:
Outcomes and follow-up actions:
```

Favor labs or isolated canary routes. Never induce broad outages to test one narrow hypothesis.

Announce planned tests per team protocol and route test alerts to dedicated channels when verifying notifications. Alert tests must stay clearly scoped so on-call engineers do not chase phantom incidents.

Never extrapolate one fault test across all failure modes. Blocking a destination for 60 seconds does not prove resilience to disk failure or node loss.

## 18. Suggested test matrix

| Scenario | What to prove | Limitation to remember |
| --- | --- | --- |
| Temporary test destination outage | Retries, queuing, and delivery recovery | Does not prove storage survives node loss |
| Collector process restart | Config and state resume cleanly | Differs from pod replacement |
| Pod/instance replacement | Identity, secrets, and storage per design | Do not assume durable disks |
| Faulty config rolled back | Good config active, probes pass | Does not backfill lost data |
| Bad test credential then restored | Auth detection, secret refresh, resume | Never tamper with live prod keys arbitrarily |
| Burst above normal load | Queuing, backpressure, drain duration | Respect stop conditions |
| Slow destination | Freshness and upstream app health | "Still accepting" does not mean sustainable |
| Lab buffer exhaustion | Block/drop behavior and alerting | Never fill shared production disks |
| Receiver identity change | No misattributed or doubled sources | Cross-check per source |
| Query/index edit | Separate ingestion from searchability | Never fix query bugs via delivery tweaks |

For disk tests, use isolated test mounts or quotas. Never fill shared filesystems as a routine test step.

Select scenarios matching real risk and architecture. Mark untested items explicitly; a matrix honest about "unverified" rows beats baseless assurances.

## 19. Pre/during/post-test sequence

### Pre-fault

Verify all hops healthy, baseline probes arriving, clocks synced, and owners watching independent controls. Record versions, configs, queues, lag, resources, and expected data counts.

If the baseline fails, do not inject faults. If you lack a tested way to clear the fault or roll back, the test is not ready to run.

### During fault

Log timestamps, input rates, retries, queues, disk usage, and app impact. Verify detection fires within target windows.

Abort immediately if blast radius spreads, resource caps trip, or unexpected business impact appears. Log manual interventions separately from automated system behaviors.

### Post-clearance

Verify fresh data, drain throughput, and freshness recovery. Reconcile outage-window datasets after processing completes; check duplicates and consumer health.

Finish by restoring test configs, disabling temporary debug logging, and confirming test probes stop emitting outside schedule.

## 20. Measure data loss and duplicate delivery

For a lab log set with exactly one event per unique ID:

```text
N_expected = source-confirmed IDs emitted within keep scope
N_unique = distinct expected IDs found at destination
N_raw = total raw records for those IDs at destination

Missing = N_expected - N_unique
Excess_copies = N_raw - N_unique
Completeness = N_unique / N_expected
```

Formulas hold only when scope, window, filters, and ID sets are exact; never apply them blindly to unsynchronized production streams or sampled traffic.

Example:

```text
Expected: 1,800 IDs
Unique received: 1,780 IDs
Raw records: 1,820
Missing: 20 IDs
Excess copies: 40
Completeness: ~98.89%
```

Seeing 1,820 raw records against 1,800 expected does not prove zero loss. Simultaneous loss and duplication must both be checked.

Retries can create duplicates depending on protocol and ack boundaries; never claim exactly-once casually. Conversely, two processing spans from two real business retries are not duplicate telemetry.

For metrics and profiles, use contract-matched checks: cadence and windows, accurate totals, counter resets, capture periods, units, and identities. Never force every telemetry type into event-ID counting.

## 21. Measure freshness accurately

Define terms clearly:

```text
Source age = observation time - event timestamp at source
Receive lag = intake timestamp - source timestamp, if both exist
Queue age = age of oldest queued data per supporting metrics
```

Skewed source clocks corrupt these numbers. Verify UTC/NTP sync and timestamp semantics before declaring delivery lag.

During replay, large bursts of older records arrive together. Rising throughput alone does not prove fresh data is current. Track fresh probes and historical backfills separately to verify both advance.

One fresh point inside a wide-window dashboard does not prove steady cadence returned. Monitor across multiple consecutive emission, flush, and evaluation cycles.

Set freshness thresholds by use case: fast incident detection differs from periodic reconciliation. Document exceptions instead of enforcing one rigid number everywhere.

## 22. Verify consumers and alerting pipelines

Once telemetry resumes:

1. Minimal query in right site/org shows fresh data.
2. Filters by env/service/source return expected sets.
3. Linked dashboards and notebooks render properly.
4. Monitors evaluate queries on new data with proper missing-data rules.
5. Test notification routes verify per agreed scope.
6. Linked SLOs/reports are audited if the gap affected compliance.
7. Log–trace and cross-signal links remain intact.

A monitor auto-resolving does not prove notification delivery works. Receiving one test alert also does not prove the underlying data query is scoped accurately.

Verify consumers with safe test data rather than triggering live business incidents. When explaining historical gaps, attach incident annotations or handoff notes rather than altering numbers to erase the outage.

## 23. Observe pipelines during recovery

Observability Pipelines exposes Health/Workers and component metrics tracking input/output, errors, resources, and intentional/unintentional discards. Use them to see which stage holds the backlog. [Monitoring Pipelines](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/monitoring_pipelines/)

OTel Collectors expose internal telemetry for CPU/memory, accepted/refused items, processor input/output, exporter sent/failed items, and queues. Match metric names and exporters against your running version. [Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)

Track side by side:

- Source emission volume.
- Receiver accepted volume.
- Processor output and policy-filtered volume.
- Queue depth and wait age.
- Successful sends, retries, and drops.
- Collector and destination resources.
- Destination probe freshness.

Do not expect every stage count to match 1:1 when pipelines transform, split, aggregate, or filter data. Document expected transforms to separate intentional deltas from silent loss.

## 24. Illustrative scenario: five-minute destination outage

A lab pipeline ingests 8 MiB/second with a buffer validated for its lifecycle. The test destination goes unavailable for 300 seconds; input continues within test bounds.

Observations:

1. Send errors and queues climb; source ground truth keeps emitting.
2. Detection alerts on the expected scope.
3. Destination recovers; first fresh probe arrives.
4. Outbound rate hits ~24 MiB/second while input stays at 8 MiB/second.
5. Backlog drains along expected slope; freshness returns to baseline.
6. ID reconciliation shows a small missing set and some duplicate records.
7. Consumers and test alert paths pass verification.

Conclusions must separate:

```text
New delivery stream: recovered
Backlog: drained under observed conditions
Outage-window data: partially incomplete
Cause of loss/duplication: verified or open at specific hop
Consumer criteria: pass/fail per item
```

If the test required zero event loss yet lost events, it fails the data-loss budget even with healthy processes and an empty queue. Fix buffering or revise justified budgets, then retest that scope.

Never treat the earlier 150-second drain estimate as a pass/fail gate if live rates fluctuated; report both assumptions and actual measured timeline.

## 25. Close incidents, hand off, and maintain runbooks

Handoff template:

```text
Scope and impact:
Start / detection / acknowledgment timestamps:
Root cause and evidence:
Remediation applied:
New-data / freshness / backlog milestones:
Missing, duplicate, or unverified data:
Verified consumers and notifications:
Remaining temporary overrides, owner, expiration:
Conditions requiring ongoing monitoring:
Long-term corrective actions:
Runbook updates and next test date:
```

Completion criteria should include:

- Fresh data arriving at expected scope and cadence.
- Backlogs, resources, retries/drops back within agreed bounds.
- Quality, identities, units, and key correlations verified.
- Missing/duplicate windows documented.
- Linked consumers verified.
- Temporary settings either ratified or reverted.
- Unfinished follow-ups assigned to owners.

Review runbooks post-incident or when architectures evolve. Stale commands, broken links, or wrong owners must be updated immediately through team doc governance.

Run walkthrough drills where someone unfamiliar with authoring the runbook executes it on a lab scenario. Whenever they must ask for unwritten context, add that context directly into the runbook rather than relying on tribal knowledge.

## 26. Lab exercise

Pick one telemetry path in a lab diagram. Do not alter production systems.

Execute:

1. Map source, collector, processor, buffer, destination, query, and monitor.
2. Record owners, configs/versions, identities, and verified durability properties.
3. Write a runbook with entry criteria, diagnostic branches, actions, recovery steps, and pass gates.
4. Design a probe suite with ground-truth controls.
5. Pick one small fault test with time caps and stop conditions.
6. Record milestones to fresh data, freshness recovery, backlog drain, and full verification.
7. Reconcile loss/duplication against the signal contract.
8. Verify consumers and draft the handoff note.
9. List failure modes that remain untested.

Reasoning prompt: the Agent restarted, dashboards show a fresh point, yet queues keep climbing; meanwhile, a monitor stays green because it turns missing data into zero. Explain why recovery cannot be declared yet and pick the next evidence to inspect.

Good runbooks turn recovery into a conditional sequence of observable checks. Recovery drills validate assumptions about buffering, retries, source behavior, and alerting long before teams rely on them in live incidents.
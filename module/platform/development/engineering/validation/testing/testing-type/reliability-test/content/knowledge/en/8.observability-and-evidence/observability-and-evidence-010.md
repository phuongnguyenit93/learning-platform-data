# Preserving Evidence Even When Fault Injectors or Load Generators Fail

In reliability testing, fault injectors, load generators, and telemetry collectors can all become failure sources themselves. A stalled load generator can push actual traffic below target configuration; a disconnected fault injector can leave faults unapplied or lingering after the test stops; a disk-full collector can drop logs right when the service fails. Observing only final outcomes can mislead teams into concluding the system is resilient or broken when the test tooling itself malfunctioned.

This lesson explains how to design evidence collection independent of the component under test. The goal is to preserve timelines, measurements, tool health, injected fault states, and business outcomes even when part of the test harness fails. A result is credible only when readers can tell what occurred, whether tooling executed as intended, which data windows remain intact, and which conclusions evidence still supports.

## 1. Separating the System Under Test from the Test Harness

A reliability test typically involves at least four component groups:

1. **System under test (SUT):** services, databases, queues, and dependencies being verified.
2. **Load generator:** generates requests per load model while tracking send rate, completion rate, and client errors.
3. **Fault injector:** injects or removes deliberate faults such as latency, disconnects, process kills, or route shifts.
4. **Evidence and observability stack:** collects metrics, logs, traces, control events, tool states, and data reconciliation results.

These four groups can interfere with each other. For example, a load generator sharing a host with a collector can starve CPU and delay collection. A fault injector sharing the management network with the SUT can lose control connectivity when network faults fire. If collectors run strictly inside the cluster under test, a cluster-wide failure can wipe out both the service and incident evidence together.

Therefore, when designing test architecture, explicitly determine:

- Which components are test targets and which strictly support testing.
- Which components share failure domains via co-located hosts, networks, deployment zones, credentials, or storage.
- Which evidence comes from inside the SUT vs. independently from outside.
- Who or what can stop load, clear injected faults, and confirm environment safety.
- If one evidence source disconnects, which backup source remains intact.

A sound design principle is avoiding placing all observability inside the same failure domain as the component under test. Not every system requires a wholly separate monitoring platform, yet at least one independent collection path must survive to track test state, outage timing, and tool health.

## 2. Building an Evidence Model Before Running

Evidence requirements must be defined before generating load or injecting faults. Deciding what to keep only after an incident risks discovering logs rotated away, metric resolution was too coarse, or collectors never tracked load generator status.

An evidence model should cover four layers:

| Layer | Question to Answer | Example Evidence |
|---|---|---|
| Test state | Which config ran, and in what phase? | Run ID, configuration, versions, start/end milestones |
| Tool state | Did tools actually drive load or faults as planned? | Heartbeats, sent requests, throughput, injector state |
| SUT behavior | How did the service respond? | SLIs, latency, errors, logs, traces, queues, resources |
| Data outcomes | Are transactions and data accurate post-incident? | Transaction IDs, confirmation states, invariant checks, checksums |

For every signal, document source, sampling cadence, retention, loss detection method, and owning system or person. For instance, throughput reported by the load generator proves what the tool observed sending; gateway request rate proves what reached the system. Cross-check both because network drops, retries, or generator saturation can diverge them.

Standardize lifecycle events for a test run:

- RUN_CREATED: generates run identifier and manifest.
- BASELINE_STARTED / BASELINE_COMPLETED: starts and ends baseline capture.
- LOAD_STARTED / LOAD_CHANGED / LOAD_STOPPED: actual load changes.
- FAULT_REQUESTED: fault application requested.
- FAULT_CONFIRMED: evidence confirms fault took effect.
- FAULT_REMOVED: fault removal requested.
- RECOVERY_CONFIRMED: recovered state confirmed.
- TOOL_DEGRADED / TOOL_FAILED: test tool degraded or lost capability.
- COLLECTOR_GAP: gap detected in collected data.
- RUN_COMPLETED / RUN_ABORTED: normal completion or safety-triggered halt.

Each event should include run ID, event ID, component name, event type, timestamp, before/after states, and correlation IDs if applicable. Store control events separately from application logs so when the SUT goes down, teams still know whether fault commands were sent and confirmed.

## 3. Collecting Evidence Outside the SUT Failure Domain

Internal telemetry remains vital for seeing inside the application. However, when processes or entire clusters stop, internal sources may fail to emit final events. Combine independent external sources:

- **External probes:** send test requests from outside the cluster to verify user accessibility.
- **Gateway or load balancer metrics:** measure actual traffic reaching service ingress and response ratios.
- **Host or infrastructure metrics:** observe servers, containers, networks, disks, and platform states from the control plane.
- **Independent collector:** receive telemetry from SUT and test tools over an isolated transport path or deployment domain.
- **Durable event store:** persist control events and test states in storage capable of surviving SUT failures.
- **Client-side records:** log per-request outcomes or identified samples from the load generator.

Not every metric needs duplication. Select signals proving acceptance criteria: does the service respond, did load actually arrive, was the fault applied, how long was the outage, and is data accurate?

Independent checks can use synthetic endpoints or test transaction flows. Simple health endpoints confirm only that a process answers; they do not prove business functions work. Therefore, supplement critical flows with synthetic transactions using clearly tagged test data reconcilable post-test.

### Using Multiple Angles to Isolate Fault Origins

When throughput drops, do not jump to assuming the SUT failed under load. Compare signals:

| Observation | Possible Interpretation |
|---|---|
| Load generator sends few requests; generator CPU hits limit; gateway also sees low traffic | Load generator may be the bottleneck |
| Generator sends enough; gateway receives enough; SUT completes few and queues grow | SUT or dependency may be saturating |
| Generator reports timeouts; gateway logs no matching requests | Failure may sit on network path or sender side |
| Gateway logs requests yet client gets no response | Responses may drop after SUT processing |
| SUT reports healthy yet synthetic transactions fail | Health check misses business functionality |
| Dashboard stops updating while external probes keep running | Telemetry collection or display pipeline may be broken |

These are diagnostic leads, not automatic conclusions. Cross-check timelines, request IDs, and tool states before attributing causes.

## 4. Monitoring Load Generator Health

Load generators are part of the measurement instrument. If the tool cannot sustain planned load, load and reliability test results lose validity.

Track both planned configuration and actual achieved load:

- Active workers, threads, virtual users, or processes.
- Scheduled requests, actually sent requests, and completed requests.
- Outbound send throughput and inbound response throughput.
- Client-side latency, timeouts, connection errors, and response parse errors.
- Generator CPU, memory, file descriptors, sockets, bandwidth, and ephemeral port limits.
- Internal queue depth, waiting tasks, and scheduling delays.
- Heartbeats, last report timestamp, and monotonically increasing sequence counters.

Crucially, distinguish **target rate** from **achieved rate**. Target rate is configured speed; achieved rate is what the tool actually emitted. Reporting only target rate can misrepresent a test as running at 10,000 req/s when the generator only sent 4,000 req/s.

Set health thresholds for generators, such as:

- Heartbeats must arrive within defined intervals.
- Sequence counters must advance continuously.
- Achieved rate must stay within an error margin of target rate.
- Internal generator error rate stays below threshold.
- Generator CPU, memory, and network retain sufficient headroom.
- No abnormal gap between scheduled and sent requests.

Exact thresholds depend on tooling and load profiles. Calibrate generators before treating them as proof of SUT limits. Test generators against a simple endpoint or known-capacity reference target to find tool ceilings.

If a generator saturates, mark the test invalid or inconclusive for the affected window. Never extrapolate SUT capacity from load levels the tool failed to generate.

## 5. Monitoring Fault Injectors and Confirming Fault States

Fault injectors must record both control intent and actual state. An API returning success proves only that the control plane accepted the command; it does not prove the fault hit the target resource or traffic path.

For every fault injection, archive:

1. Fault ID and run ID.
2. Target component, resource, or traffic scope.
3. Fault type, parameters, and planned duration.
4. Timestamp fault request was sent.
5. Control-plane acknowledgement outcome.
6. Independent evidence that the fault took effect.
7. Timestamp fault removal was requested and confirmed.
8. Final state of the affected resource.

For example, when simulating network latency, verify network counters or probes confirm higher latency on the chosen path. When stopping a node, confirm the node actually stopped serving and routers updated state. Without confirmation beyond command dispatch, you cannot assert fault injection occurred.

### Designing Auto-Cleanup When Injectors Lose Control

Injected faults can linger after an injector hangs or disconnects. This is particularly dangerous if tests stop while the environment stays degraded.

Measures to consider:

- Attach Time-To-Live (TTL) limits to fault configs so they auto-expire.
- Use time-bounded leases renewed only while the coordinator stays healthy.
- Run an independent watchdog monitoring injector heartbeats and clearing faults on loss.
- Provide cleanup routines executable from a separate control plane.
- Persist active fault state durably so recovery processes know what to revert.
- Verify actual post-cleanup state rather than trusting exit codes alone.

Before starting, define safe fallback actions if the injector loses contact. Depending on fault type, this could mean immediate removal, waiting for TTL expiry, halting load, or requiring operator intervention. Rules must align with fault severity and environment recoverability.

## 6. Protecting Data During Collector or Transport Outages

Collectors can disconnect, overload, fill disks, or restart. Keeping data strictly in memory risks losing the final events right before failure.

A fault-tolerant collection architecture typically combines:

- **Local durable spool:** temporarily write data to local disk before shipping.
- **Buffered forwarding:** queue unsent data and flush once connectivity restores.
- **Acknowledgements:** mark batches delivered only after destination confirms receipt.
- **Bounded retries with backoff:** avoid retry storms against struggling target collectors.
- **Sequence numbers:** detect missing, duplicate, or out-of-order records.
- **Capacity monitoring:** track spool usage, oldest queued record age, and queue growth rate.
- **Retention policies:** preserve raw data long enough for analysis and investigation.

Where supported, use at-least-once delivery with stable event IDs and deduplication at ingestion. Never assume every pipeline provides exactly-once guarantees. When reading data, deduplicate by ID and preserve origin metadata so single events are not double-counted.

When collectors suffer outages, document exact zero-data intervals. If spooled data backfills, verify sequence continuity and acknowledged record counts. Where full recovery fails, mark an explicit **telemetry gap** in the report. Never interpolate gaps into synthetic valid data without independent backing sources.

Monitor collectors like services: heartbeats, queue depth, successful/failed batch exports, oldest queued age, disk capacity, and sample drop rates. A green dashboard does not mean healthy collection if data stopped updating.

## 7. Synchronizing Time and Reconstructing Incident Timelines

Proving event sequence requires trustworthy timestamps across sources. Clock skew can make logs show responses arriving before requests left or distort failover durations.

Store simultaneously:

- UTC timestamps from synchronized system clocks.
- Monotonic timestamps or elapsed time since test start, if supported.
- Collector receipt timestamps.
- Sequence numbers preserving order within a single source.
- Run IDs, event IDs, and correlation IDs linking related records.

UTC enables cross-host and cross-region alignment; monotonic clocks measure intra-process intervals immune to wall-clock adjustments. Collector receipt timestamps expose delayed deliveries relative to actual emission.

A reconstructed timeline might look like:

~~~text
T+00:00  RUN_STARTED
T+02:00  BASELINE_STABLE
T+05:00  LOAD_TARGET_CHANGED
T+05:03  LOAD_ACHIEVED_CONFIRMED
T+08:00  FAULT_REQUESTED
T+08:02  FAULT_CONFIRMED
T+08:04  EXTERNAL_PROBE_FAILED
T+08:06  LOAD_GENERATOR_HEARTBEAT_LOST
T+08:07  SAFETY_WATCHDOG_STOPPED_LOAD
T+08:09  FAULT_REMOVAL_CONFIRMED
T+08:12  SERVICE_RECOVERY_CONFIRMED
T+08:15  DATA_RECONCILIATION_COMPLETED
~~~

This timeline is illustrative. In analysis, keep control requests, state confirmations, and observed impact timestamps distinct—they can differ significantly.

If a source has unreliable clocks, do not order events solely by its timestamps. Use sequences, receipt times, and independent reference milestones to establish provable order.

## 8. Manifests and Evidence Bundle Integrity

Each test run needs a manifest describing configuration and generated files. Manifests help readers identify datasets, spot missing files, and verify integrity post-capture.

Example manifest structure:

~~~json
{
  "run_id": "reliability-2026-12-10-001",
  "service": "order-api",
  "environment": "staging",
  "started_at_utc": "2026-12-10T02:00:00Z",
  "scenario": "dependency-latency-and-generator-failure",
  "sut_version": "build-reference",
  "load_profile": {
    "target_rate_per_second": 1200,
    "duration_seconds": 900
  },
  "faults": [
    {
      "fault_id": "fault-01",
      "type": "dependency-latency",
      "requested_at_utc": "2026-12-10T02:08:00Z",
      "confirmed": true
    }
  ],
  "artifacts": [
    {
      "path": "events.jsonl",
      "sha256": "recorded-during-export",
      "records": 1842
    },
    {
      "path": "generator-health.csv",
      "sha256": "recorded-during-export",
      "records": 900
    }
  ]
}
~~~

Values above illustrate structure. Real manifests should include tool versions, normalized configs, metric sources, retention durations, collector status, cleanup results, and known data limits.

After concluding a test:

1. Close write streams and verify pending batches flushed or were marked unsent.
2. Inventory expected vs. actual artifacts.
3. Compute checksums such as SHA-256 per exported file.
4. Record file sizes, record counts, start/end timestamps, and origins.
5. Check for sequence gaps, duplicates, and parse errors.
6. Store the manifest with the evidence bundle under proper access controls.
7. If transferring bundles to another store, re-verify checksums post-transfer.

Checksums prove file contents have not altered since calculation; they do not prove original contents were accurate or complete. Pair checksums with record-count checks, time-range checks, origin tracking, and cross-checks.

Keep secrets, tokens, passwords, personal data, and sensitive payloads out of manifests and artifacts unless strictly necessary. Use test data IDs or sanitized data. Document masking rules so analysts understand structure without exposing secrets.

## 9. Responding When Test Tooling Itself Fails

Before running, build a response matrix for each tooling failure mode. This separates SUT defects from harness defects and prevents unsafe test states from persisting.

| Scenario | Immediate Action | Evidence to Preserve | Classification |
|---|---|---|---|
| Load generator loses heartbeat | Stop or throttle load per safety policy | Last heartbeat, achieved rate, generator resources | Tool failure; intervals past last heartbeat do not count as valid load |
| Generator sends below target | Check CPU, network, workers, queues; reduce target or add calibrated generators | Target/achieved rate, resources, client errors | Invalid or inconclusive for unmet load target |
| Fault injector disconnects | Trigger watchdog/TTL; verify fault removal | Fault ID, final state, cleanup logs | Do not close test until environment state is confirmed |
| Collector disk full | Protect existing data, switch to spool or backup target | Disk usage, last batch, sequence gap | Evidence gap; re-evaluate criteria needing telemetry |
| Dashboard stops updating | Check raw sources and pipeline | Source timestamps, ingest timestamps, collector health | Possible display failure; insufficient to judge SUT |
| Orchestrator stops | Use independent watchdog to halt load/clear faults via lease | Last control event, resource states | Aborted if full verification impossible |
| Both generator and collector fail | Stop scenario via backup control plane if available | External probes, gateway, independent event store | Inconclusive if lacking evidence of load and SUT state |

Prioritize actions strictly. First protect environment and users; second halt load sources or clear faults per policy; third preserve remaining readable data; finally analyze root causes. Never force a scenario onward when injector state or actual traffic is unknown.

If a tool fails after a fault was confirmed, account for the fault still potentially affecting the SUT. If tooling fails before fault confirmation, never credit the SUT with surviving that fault. Final environment state must be verified via an independent source.

## 10. Classifying Outcomes: Pass, Fail, or Inconclusive

A test can generate abundant data yet still fail to support conclusions. Distinguish three outcomes:

- **PASS:** predefined acceptance criteria were fully tested; actual load and faults were confirmed; required evidence lacks conclusion-altering gaps; SUT meets targets.
- **FAIL:** test was valid and evidence shows at least one acceptance criterion was not met.
- **INCONCLUSIVE / INVALID:** tooling, measurement sources, or environment failed severely enough that test conditions cannot be confirmed or criteria cannot be evaluated.

For instance, if the load generator crashes mid-test and achieved rate plummets, zero SUT errors does not prove the SUT handles the target rate. That load target must be marked inconclusive or invalid. Conversely, if the gateway confirms full load and external probes plus independent metrics prove the SUT breached error limits during a valid fault window, the test can still be classified FAIL despite partial internal collector data loss, provided remaining criteria have reliable evidence.

Evaluate each criterion individually rather than assigning an overarching verdict too early:

| Criterion | Minimum Evidence | Outcome |
|---|---|---|
| Adequate load generated | Generator achieved rate and gateway ingress | PASS / FAIL / INCONCLUSIVE |
| Fault took effect | Injector state and independent signal along fault path | PASS / FAIL / INCONCLUSIVE |
| Availability | External probes or gateway success ratio | PASS / FAIL / INCONCLUSIVE |
| Latency | Client-side measurements paired with server/gateway data | PASS / FAIL / INCONCLUSIVE |
| Data correctness | Transaction list and invariant reconciliation | PASS / FAIL / INCONCLUSIVE |
| Cleanup | Post-removal fault state and environment check | PASS / FAIL / INCONCLUSIVE |

A telemetry gap does not always invalidate the entire test. Pinpoint which criteria are affected, whether independent sources cover them, and which time intervals cannot be judged. Reports must state limitations transparently instead of hiding them.

## 11. Practical Example: Generator Fails During Dependency Fault Injection

Suppose an order API runs at a 1,200 req/s target. The scenario injects latency into the payment service for a set window while tracking availability, latency, and created orders. After the fault injector confirms latency took effect, the load generator loses heartbeat.

A reliable response unfolds as follows:

1. Independent monitor detects overdue generator heartbeat and logs `TOOL_FAILED` with timestamp.
2. Watchdog requests load halt. If the generator fails to confirm, the backup control plane terminates sessions or blocks traffic via prepared controls.
3. System checks fault status by `fault_id`. If the injector is unreachable, TTL or lease expires to clear the fault config.
4. External probes and the gateway continue recording API availability as traffic drains.
5. Collectors flush received batches, verify sequences, and record missing data intervals.
6. After confirming fault removal, the team inspects service health, reconciles submitted order IDs, and identifies any ambiguous transactions.
7. The report logs when valid load ended, when the generator lost heartbeat, when the fault cleared, and which data intervals went missing.

Here, you cannot conclude the SUT handles faults at 1,200 req/s merely because errors stopped once the generator died. Criteria inside the confirmed fault window may still be evaluable, yet criteria requiring sustained load duration must be rerun since planned duration or volume was not achieved.

Crucially, preserve evidence of the tool failure as part of the test output. A tool malfunction does not invalidate prior collected data; it simply bounds the conclusions that data can support.

## 12. Evidence Packaging and Review Workflow

A post-test workflow can follow this checklist:

1. Confirm `RUN_COMPLETED` or `RUN_ABORTED` and termination reason.
2. Confirm load generator stopped, final achieved rate, and worker status.
3. Confirm all faults were removed or TTLs expired; inspect actual resource states.
4. Confirm collectors flushed buffers or logged unsent batches and sequence gaps.
5. Export metrics, logs, traces, control events, heartbeats, and transaction outcomes.
6. Validate timestamps, run IDs, event IDs, correlation IDs, and sequence continuity.
7. Generate manifest, checksums, and record counts per artifact.
8. Reconcile SLI/SLO criteria, actual load, actual faults, data state, and recovery.
9. Classify PASS, FAIL, or INCONCLUSIVE/INVALID per criterion.
10. Archive evidence bundle in a location with proper access controls and retention; log generating person or system.

Reports must specify which evidence came from the SUT, which from generators or injectors, which from independent sources, and which windows suffered telemetry gaps. If a tool failed, attach final status, watchdog events, cleanup actions, and environment verification results.

## 13. Completion Criteria

An evidence design for reliability testing is ready when:

- Run IDs and manifests uniquely identify config, versions, environment, and scenarios.
- Independent measurement sources confirm service health and actual load.
- Load generators are monitored via heartbeats, achieved rates, and host resources.
- Fault injectors log request, activation confirmation, removal confirmation, and final state.
- Watchdogs, TTLs, or recovery mechanisms handle lost injector or orchestrator connectivity.
- Collectors support buffering/spooling, sequence gap detection, and health reporting.
- Timestamps align across sources, collectors, and event streams.
- Evidence bundles carry manifests, checksums, record statistics, and data protection policies.
- PASS/FAIL/INCONCLUSIVE criteria are predefined and traceable to evidence.
- Safe-stop, cleanup, and data reconciliation procedures have been rehearsed.

Reliable evidence must survive even when parts of the test harness fail. When SUT, load generator, fault injector, and collector states are observed separately, events are persisted durably, and data gaps are reported transparently, teams can draw properly scoped conclusions and reconstruct incidents without relying on operator memory.

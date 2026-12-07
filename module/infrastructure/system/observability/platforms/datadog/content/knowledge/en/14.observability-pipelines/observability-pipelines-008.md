# Behavior When Destinations Are Slow, Buffers Fill, or Workers Restart

A pipeline working well when every destination responds fast is not enough to prove it can withstand incidents. When a destination slows down, data can accumulate. When a buffer hits its limit, the stream may block, reject, or drop data depending on capabilities and configuration. When a Worker restarts, how much data remains usable depends on where it was stored and which state was acknowledged.

In Datadog Observability Pipelines, behavior must be verified against the exact Worker version, source, processor, destination, and deployment model. Do not infer from the word "buffer" that data is retained infinitely, or from the word "retry" that every event arrives exactly once.

This lesson uses logs to illustrate failure conditions, capacity estimation, and lab drill methodology. It describes questions that must be verified; it does not declare a universal default configuration for every connector or every telemetry type.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish slow destinations, rejecting destinations, and lost connectivity.
- Trace data from source through buffer to destination, including ACK timing.
- Estimate time to buffer full and backlog drain time.
- Distinguish backpressure from dropping data under overload.
- Explain data retention across graceful restarts, crashes, and volume loss.
- Identify risks of duplication, loss, or reordering after retries and replays.
- Design small failure tests with end-to-end evidence.
- Verify recovery using data freshness and coverage rather than process status alone.

You should understand that the Worker receives telemetry, processes it, and forwards to one or more destinations. This lesson does not require inducing failures on production systems.

## 2. Defining success at each hop

Before testing failures, clarify the milestones of a record:

```text
Source creates record.
Source sends or places record into local queue.
Worker receives record.
Record passes through required processing steps.
Record is held in buffer per configured mechanism.
Destination accepts or stores per protocol semantics.
Users can search for the record at the destination.
```

A signal at the beginning of the chain does not prove all final steps completed.

| Evidence | What is known | What is not guaranteed |
| --- | --- | --- |
| Client send call returns no error | Client completed local operation per API | Worker received and retained record |
| Worker reports data received | Data reached corresponding counter scope | Processors and all destinations succeeded |
| Source receives ACK | Connector ACK condition was met | Every destination durably stored it, if protocol does not enforce that |
| Destination returns success | Destination met API or protocol acceptance milestone | Record is immediately indexed or searchable |
| Marked record is searchable | That record traversed the path to view | Entire history has zero gaps or duplicates |

When using the word "delivered", specify which milestone you mean.

## 3. ACK and durability are two related questions

An ACK is an acknowledgement message or status defined by protocol. Its meaning depends on the source, Worker, and destination.

Verify:

- Is the source ACKed after the Worker receives into memory or after another condition?
- Does the buffer used require writing to durable storage before ACK?
- How does a multi-destination topology define completion?
- Does the destination return success upon accepting a request or after finishing a specific storage step?
- When connectivity drops before receiving a response, can the sender know the outcome?

Do not assume ACK means data was durably written everywhere. Also do not assume every source has end-to-end acknowledgement.

### Source protocol affects waiting capability

A source using a protocol with feedback and retries reacts differently from a UDP source. TCP provides connection-oriented stream delivery, yet a successful socket write is still not confirmation of business processing at the destination.

With UDP, the Worker cannot reconstruct datagrams it never received. A large Worker buffer also cannot protect data lost before that ingress point.

To make claims about durability, you must specify how far data got, what mechanism held it, and which failure types were tested.

## 4. Slow destinations differ from failing destinations

| Scenario | Observable symptom | Question to check |
| --- | --- | --- |
| Destination responds slowly | Send latency rises, completion rate drops | How many requests does the Worker have in flight? |
| Destination rate-limits | Throttle responses or reduced throughput | How does the connector handle wait instructions and retries? |
| Destination unreachable | DNS, TCP, TLS, or timeout errors | Is the error in networking, destination verification, or address? |
| Destination rejects credentials | Authentication or permission errors | Are secrets, account, and destination scope accurate? |
| Destination rejects payload | Schema, size, or value errors | Which batch or record is invalid? |

Do not treat every error as transient and solvable by retries. A schema-invalid payload can keep failing on every attempt. A revoked credential requires fixing configuration, not extending timeouts.

Response classification, retry timing, limits, and error-record behavior depend on the connector. Verify them on your deployed version.

## 5. How a slow destination builds backlog

A simple model using consistent record units:

```text
λ: rate of records arriving at the buffering stage, records/second.
μ: rate of records completing out of that stage, records/second.
Q: number of queued records.
B: usable capacity of the buffer in record units.
```

If `λ > μ` persists with no drops or blocking yet:

```text
Backlog growth rate ≈ λ - μ.
Time to full ≈ (B - initial Q) / (λ - μ).
```

Example:

```text
Ingress: 2,000 records/second.
Destination completes: 1,500 records/second.
Usable buffer: 20,000 records.
Currently queued: 5,000 records.

Time to full ≈ (20,000 - 5,000) / 500 = 30 seconds.
```

Increasing the buffer buys more time to absorb the gap, without making the destination process faster.

### The model must use consistent units

A buffer sized in bytes cannot be plugged straight into a record formula. Varying record sizes, overhead, compression, and batching also affect actual capacity.

Do not use total disk capacity as `B` if the system needs reserve space or the buffer mechanism has overhead. Determine usable capacity from configuration and real measurement.

### Averages can hide bursts

Over one minute, the average rate may look acceptable while a few peak seconds push queues to their limit. Evaluate variance, batch sizes, and concurrent requests as well.

## 6. Full buffer: know the policy of the exact stage

A pipeline may have multiple buffers: at the source client, Worker ingress, processing stages, destinations, and downstream systems. They do not share the same units or policies.

Behaviors to verify per supported capabilities:

| Behavior | Consequence to evaluate |
| --- | --- |
| Block or slow ingress | Backpressure may propagate to sources |
| Reject new requests | Does the source retry, retain data, or drop? |
| Drop data per policy | Evidence is lost and clear drop metrics are needed |
| Stage temporarily elsewhere | What are that stage's limits and durability? |
| Process failure from resource exhaustion | How are in-flight data and other sources affected? |

Do not treat this as a list of options guaranteed to exist in every Worker version. The deployer's job is to verify which options actually exist and what behavior is configured.

### Fix the queue where it is filling

A destination buffer filling due to outbound networking is not solved by arbitrarily increasing UDP receive buffers. Client drops before sending are also not fixed merely by adding disk to the Worker.

Document the component, unit, limit, and full-buffer policy before changing values.

## 7. Backpressure can push load back toward sources

If the Worker waits on output and stops accepting as fast as before, a source capable of waiting can build queues or slow down sending.

The impact chain can look like:

```text
Destination slows down
→ Worker builds backlog
→ Worker stops accepting at old rate
→ source collector queues data
→ source hits limits or acts per its own policy.
```

Inspect the entire chain. The Worker reporting zero drops does not prove data was not dropped at an upstream collector.

### Telemetry paths can affect applications

If an application sends synchronously and waits long on the telemetry path, business latency can rise. If the client is asynchronous, pressure can show up in memory, queues, or drops.

Design resource budgets and client error observability. Do not assume a "non-blocking to the app" option both keeps all data and requires no buffer.

### UDP does not have the same upstream propagation mechanism

When a UDP sender keeps transmitting, the Worker cannot use application ACKs to tell it to wait if the source protocol lacks that mechanism. Under overload, packet loss can occur at layers before the Worker can count records.

This is a design condition, not a bug removable by a single retry flag on a destination.

## 8. Retries, timeouts, and duplication risk

Consider this sequence of events:

```text
Worker sends a batch.
Destination writes the batch.
Response is lost before Worker receives it.
Worker does not know the outcome and retries per policy.
```

The destination may receive it twice. Deduplication capability depends on protocols, identifiers, idempotency mechanisms, and supported configuration.

Do not call a data path exactly-once without evidence covering ambiguous-outcome cases like the one above.

### Timeouts do not always cancel destination work

The Worker stopping its wait does not mean the destination definitely stopped processing. A retried request can overlap with work the destination is still doing.

Too short a timeout can trigger excessive retries. Too long a timeout can tie up resources waiting. Choose based on destination behavior, latency budget, and connector capabilities.

### Retries do not retain indefinitely

You need to know where retrying data lives, which limits apply, whether there is a maximum age or termination condition, and what happens when limits are exceeded.

Backoff can reduce pressure during incidents; jitter, if supported, can keep multiple Workers from retrying in lockstep. Actual configuration must be verified rather than inferred from a destination name.

## 9. Multiple destinations: does one failing branch slow others?

Fan-out may create separate buffers or other constraints depending on topology. Even when logically separated, branches can still share CPU, RAM, disk, and network.

Test:

- When the Datadog branch is slow, does the storage branch still complete as designed?
- When the storage branch fails, how are source ACKs decided?
- Does one branch's full queue stall sources or other branches?
- Is an optional branch accidentally treated as mandatory?
- Do retries cause duplicates on only the affected branch or on multiple branches?

Do not assume success at one destination equals record success across the entire pipeline.

### Fallbacks must preserve data policy

If the Worker performs mandatory masking, a direct raw fallback path cannot be treated as an equivalent substitute when it skips masking.

If a backup destination or error retention path is needed, verify connectors, permissions, field contracts, and lifecycles. Do not assume a dead-letter destination exists out of the box for every flow.

## 10. Worker restarts: data can be in multiple states

At the moment of shutdown, a record may be:

```text
Not yet at the Worker, still at the source.
Received into memory.
Inside processors.
Placed into a buffer per configuration.
In flight to destination.
Accepted by destination, response not yet recorded by Worker.
Considered completed.
```

These states carry different risks. Having a disk buffer does not automatically protect every record that only passed through memory or was awaiting a response.

Verify which checkpoints or durability guarantees your version and topology provide. Do not make assumptions about synchronous per-record disk writes.

### Durable data also needs surviving storage media

If disk storage is used, know whether the data path resides on a volume retained across the deployment lifecycle. A path on an ephemeral container filesystem may vanish when the container is recreated.

A surviving persistent volume is also insufficient if the Worker is not remounted at the exact path, permissions break, or formats are incompatible with a new version.

## 11. Graceful shutdown, crashes, and node loss require separate tests

| Scenario | What to verify |
| --- | --- |
| Controlled stop | How does the Worker handle ingress, flush, or persist buffers? |
| Stop timeout exceeded then killed | What remains of in-flight records and written state? |
| Process crash | Is in-memory data lost or retried by sources per protocol? |
| Container recreated, same volume | Is the buffer still recognized and replayed cleanly? |
| Volume or node containing data lost | Is there another copy and recovery mechanism? |
| Version upgrade | Are buffer formats and state compatible across supported upgrade paths? |

One quick restart succeeding does not prove tolerance to disk loss. A new pod on another node also does not automatically bring local data from the old node.

### Give appropriate stop grace periods without assuming infinity

Platform grace periods should align with how the Worker shuts down. However, if destinations remain broken or backlog is huge, you cannot assume increasing grace always drains everything.

The goal may be safely persisting what is already buffered per supported mechanisms, rather than forcing every record to reach destinations before exit. That goal must be defined and tested.

## 12. After restarting: replays can alter ordering

Older buffered data may be sent while newer data keeps arriving. Multiple sources, batches, connections, or retries can affect ordering at destinations.

Do not use search appearance order as reliable proof of business sequence. Keep event timestamps, sources, and identifiers suitable for investigation.

### Duplicates must be reconciled by record set

In a lab, each event can carry a synthetic ID in a log attribute for reconciliation. Do not put that ID into custom metric tags for every event.

Equal record counts before and after do not prove zero loss: one dropped record and one duplicated record can cancel out in the total.

Even when comparing by ID, verify whether IDs are truly unique within source scope and test run. Maintain schemas and timestamps to avoid mixing multiple runs.

### Late-arriving data may land in older time windows

Replayed records typically must be queried according to the timestamp applied by the pipeline. If the timestamp reflects event time before the restart, a "last few minutes" window may miss them.

Check late-data intake capabilities and destination limits rather than assuming all replays are accepted.

## 13. Reconnecting does not mean the backlog is gone

When the destination returns, processing capacity must exceed the new-data rate to drain backlog.

Simple model:

```text
Q: backlog to drain.
λ: rate of new data arriving.
μ: completion rate after recovery.

If μ > λ:
Approximate drain time ≈ Q / (μ - λ).
```

Example: backlog 20,000 records, new data 2,000 records/second, destination completes 3,000 records/second:

```text
20,000 / (3,000 - 2,000) = 20 seconds.
```

If `μ = λ`, backlog does not shrink under a steady model. If `μ < λ`, it keeps growing even though connectivity no longer reports errors.

### Rapid draining can hit destination limits

An aggressive replay burst can trigger destination rate limiting or spike processing load. Check rate limits, concurrency, and system capacity per connector.

Do not crank up every retry and concurrency knob the moment a destination recovers. Keep sources and destinations within measured operational budgets.

## 14. Signals to observe over time

| Group | Questions |
| --- | --- |
| Input | Are records and bytes arriving, and do sources maintain coverage? |
| Processing | Are parse errors, transforms, or dropped records changing? |
| Buffer | How are size, queued data age, and growth/drain trending? |
| Destination | What are latency, throughput, errors, retries, and per-branch outcomes? |
| Resources | Are CPU, RAM, disk, I/O, and network under pressure? |
| Output | Are records arriving with right fields and still queryable? |
| Freshness | Has event latency to observation points returned to acceptable levels? |

Specific internal metric names and units depend on the deployed version. Do not build a dashboard using guessed names from conceptual tables.

### Data age differs from fill percentage

A queue with few records can still hold very old records. A queue with many records can just be a brief burst that just arrived.

Monitor both queue depth and data age per supported capabilities. Do not use a low fill percentage as sole proof that the pipeline meets timeliness requirements.

### Pipeline telemetry may use the same failing path

If alerting metrics travel through the same destination that stopped accepting, incident visibility may be degraded. Understand monitoring paths and maintain independent checks matching operational needs.

## 15. Small failure drills in a lab environment

Use a lab source, test destination, and bounded data volume. Never block shared endpoints or fill production disks to test behavior.

A synthetic reference record could look like:

```json
{
  "message": "Worker recovery lab event",
  "test_run": "worker-recovery-lab",
  "lab_event_id": "event-0001",
  "sequence": 1,
  "env": "lab"
}
```

Add timestamps per source contract and use a distinct ID for each event in the test set. The ID is a log attribute, not a tag on every metric.

### Test matrix

| Test | Lab fault condition | Required evidence |
| --- | --- | --- |
| Baseline | Destination responds normally | Accurate record set and fields |
| Slow destination | Test endpoint with controlled latency | Changes in queue, latency, and freshness |
| Unavailable destination | Pause the exact test destination per chosen scope | Retries and source behavior |
| Buffer reaches limit | Small supported limit on lab branch, finite load | Drops or backpressure matching config |
| Graceful restart | Stop using normal mechanism | Surviving records and re-intake behavior |
| Crash or forced kill | Only on an isolated lab Worker | Surviving, missing, and duplicate portions |
| Storage loss | Separate test with disposable lab resources | Confirmed limits of data protection |
| One branch failing | Other destinations keep running | Cross-impact per topology |

Not every test needs to run immediately. Select scenarios belonging to your system's durability requirements, ensuring safe environments and clean fault recovery.

Do not force buffers full by generating unbounded data. A suitable test limit and known event count make reconciliation much clearer.

## 16. Reconciling after every test

Record the expected event set and intentional transformations. After the system stabilizes, distinguish:

```text
Events that reached the destination.
Events that arrived multiple times.
Events not yet arrived but evidenced in buffer.
Events dropped per verified policy.
Events with unknown status due to missing evidence.
```

If the pipeline filters data, do not label every ID absent from the destination as unexpected loss. If the destination only exposes a subset of retained indexes, reconcile against index policies or an appropriate verification path.

Count both IDs and occurrence counts. Compare key fields to verify replay did not corrupt timestamps, units, IDs, or investigative data.

### Not seen yet does not mean permanently lost

Data may still be queued, in an older event window, or excluded by a query. Conversely, "it will arrive later" also needs buffer or retry evidence, not wishful thinking.

When undetermined, report the last verified hop and the limits of measurement.

## 17. Choosing actions by root cause

| Evidence | Remediation direction to consider |
| --- | --- |
| Destination rate-limiting | Tune rate and concurrency within supported options; inspect destination capacity |
| Credential or TLS failure | Fix exact identity, permissions, or trust; keep destination verification enabled |
| Invalid payload | Fix data contract, record limits, or mappings |
| Buffer only handles short bursts | Evaluate capacity and resources within budget |
| Sustained overload | Reduce unnecessary data or fix bottleneck capacity |
| Cardinality surge | Fix dynamic dimensions at the source or an appropriate processing step |
| Restart loses supposedly durable buffer | Inspect buffer type, volume, path, permissions, and restart mechanism |
| Replay causes duplicates | Inspect retries, ACKs, and destination idempotency capabilities |

Do not disable TLS, send to unapproved destinations, or bypass masking just to clear errors quickly. Those changes alter the data contract rather than simply fixing capacity.

When configuration changes are needed, test at small scope and record milestones. Keep a procedural rollback option, and do not assume buffers from two versions are freely interchangeable.

## 18. Verifying recovery against data service objectives

A Worker passing a health check only confirms what that health check measures. Recovery requires additional evidence:

- Destinations complete new data as designed.
- Backlog is shrinking or back to a suitable baseline.
- Freshness of critical sources meets expectations.
- No unpolicy drops or new errors remain.
- Records have accurate fields and scope at each destination.
- Source coverage has not silently dropped.
- Resources are not continuing to grow abnormally.

Record time windows that may have gaps or duplicates. Healthy new data does not prove all pre-incident data was backfilled.

Lower usage after an incident is also not automatically optimization. It can reflect drops, lost sources, or a branch still not receiving data.

## 19. Failure-behavior record template

```text
Worker / version / topology:
Sources and protocols:
Destinations and response mechanisms:
Verified ACK contract:

Buffer: location, units, and limits:
Durability and volumes across deployment lifecycle:
Behavior when full:
Retries / timeouts / termination conditions:
Cross-branch impact:

Ingress and completion rates in consistent units:
Target freshness:
Graceful shutdown behavior:
Crash / recreation / volume-loss behavior:
Supported upgrade paths:

Lab event set:
Evidence before, during, and after failure:
Arrived / duplicated / queued / dropped / unknown IDs:
Checked fields and timestamps:
Unguaranteed durability limits:
Operational actions and owners:
```

This template is a verification record, not a Worker configuration schema. Never enter secrets, tokens, or sensitive payloads.

## 20. Thinking exercise

A Worker receives 2,000 records/second, but the destination completes only 1,500. The usable buffer has 20,000 slots and currently holds 5,000 records. An operator doubles the buffer, restarts the container on an ephemeral filesystem, and sees a green health check. They conclude all data was preserved and delivered exactly once.

Answer the following:

1. Under the simple model, roughly how long until full before the change?
2. Does increasing the buffer fix a sustained capacity gap?
3. What must be known about where data is held before recreating the container?
4. Which recovery conditions has a green health check not verified?
5. When a batch is written by the destination yet its response is lost, what risk arises on retry?
6. If post-recovery throughput is 3,000 records/second and backlog is 20,000, roughly how long is drain time under the same assumptions?
7. Which IDs and fields must be reconciled to detect loss or duplicates?
8. Does one working branch prove the entire pipeline completed?

A complete answer separates ACKs, buffers, durability, and destination outcomes while keeping calculation assumptions explicit.

## 21. Self-check

1. How should slow destinations, authentication rejections, and payload rejections be handled differently?
2. Which milestone must ACK be tied to before calling data durable?
3. Through which mechanisms can a full buffer push pressure back to sources?
4. Why does a UDP source not have the same backpressure model as a feedback-capable source?
5. Under which ambiguous-outcome scenario can timeouts or retries cause duplicate data?
6. How do graceful restarts, crashes, and volume loss differ in required evidence?
7. When has connectivity recovered yet backlog cannot shrink?
8. Do equal record counts before and after prove zero loss or duplicates?
9. What evidence confirms freshness, coverage, and fields after recovery?

Answer in terms of a record's state and verified hops. A pipeline can be operated reliably when slowdowns, full buffers, and restarts are well understood, tested at suitable scope, and documented with their true limits.
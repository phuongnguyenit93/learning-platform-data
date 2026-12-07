# Distinguishing Unemitted, Delayed, and Failed-Collection Data

An empty chart or a zero-result search only tells you that you have not observed data within the scope being viewed. It is not enough to conclude that the application has no activity, the Agent is broken, or Datadog is processing slowly.

During initial collection, you must distinguish three situations: **the source has not generated data**, **data was generated but has not reached the observation point**, and **a collection or forwarding stage encountered an error**. In addition, data may have arrived but been excluded from results due to filters, permissions, timeframe, or data policies.

This lesson builds an evidence-based verification method. The approach applies to metrics, logs, and APM traces, helping you fix the right stage, avoid generating excessive test load, and avoid turning data gaps into wrong conclusions about the system.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish absent events, delayed data, and pipeline failures.
- Separate a zero value from having no data samples.
- Read generation, collection, and appearance timestamps to investigate latency.
- Design a small test with an identifying marker.
- Draw the boundary between stages with evidence and stages without evidence.
- Recognize data excluded by filters, sampling, retention expiration, or wrong search scope.
- State conclusions with an appropriate level of certainty.

You should know the basic data path: emitter, collection component, forwarding, Datadog, and user query. You do not need to generate heavy load or change production configuration to study this lesson.

## 2. Three States and Required Evidence

| State Under Review | Meaning | Supporting Evidence | Insufficient to Conclude |
| --- | --- | --- | --- |
| Not yet emitted | Condition to produce telemetry has not occurred or source has not reached emission point | Job schedule has not arrived, code branch not invoked, source confirms no matching event | An empty chart |
| Delayed | Data was generated and has not yet appeared at observation point at expected time | Record exists at source, queue or buffer holds data, data later observed arriving late | A single past retry |
| Collection or forwarding error | A stage fails to perform its expected work | Source read error, authentication error, connection refused, data dropped due to processing error | Process still running or another stream still having data |

These states can be interrelated. A network error can create a backlog, causing data to arrive late after connectivity recovers. If buffer limits are exceeded, some data may be lost and never arrive.

Therefore, do not force every case into a single label too early. You may need to record "forwarding error occurred; awaiting confirmation of which data was backfilled".

### A Separate Group of Causes to Check Independently

Data may have arrived but not belong to the set you are viewing:

- Wrong organization or site.
- Wrong `env`, `service`, `version`, or source filter.
- Timeframe does not cover the event timestamp.
- User lacks permission to view relevant data.
- Sampling, filters, or retention policy excluded the event.
- Data exceeded retention scope or corresponding queryability.

This is not necessarily a collection failure. Separating this group prevents modifying a pipeline that is working as designed.

## 3. No Data Samples Differs from a Zero Value

Suppose you monitor the number of jobs completed by a worker.

```text
Case A:
Source sends a sample confirming the number of jobs in the interval is 0.

Case B:
No samples are received during the interval.
```

In A, there is data about a state with zero jobs occurring under the designed measurement. In B, it is unknown whether the worker had no jobs, the worker stopped, the collection path failed, or the source only emits data when events occur.

### Periodic Sources vs. Event-Driven Sources

| Source Type | Example | Expectation About Gaps |
| --- | --- | --- |
| Periodic emission | A resource measurement or periodic heartbeat | Gaps exceeding expected intervals may signal something to investigate |
| Event-driven emission | Error logs or order completion events | Having no records can be completely normal when no events occur |
| Scheduled runs | Nightly job | Outside the schedule there may be no new data |
| Selectively sampled data | Sampled traces or filtered events | An actual event may not be in the retained dataset |

Do not apply the same rule of "no data after one minute is an error" to every source.

### Be Careful with Gap-Filling Display Modes

A query or chart may be configured to interpolate, hold previous values, or fill values for intervals with no samples. This display method can be helpful for analysis, but it does not turn a gap into a real source sample.

When investigating freshness, know whether the chart shows fresh data, aggregated data, or gap-filling. A continuous line on screen is not enough to prove the source is sending continuously.

## 4. Four Timestamps for Investigation

The path can be described using conceptual milestones:

```text
t_event: the event occurred or value was measured at the source.
t_collect: the collection component read or received the data.
t_receive: a downstream intake point received the data.
t_visible: data can be found in the view being checked.
```

Not every pipeline exposes all four timestamps to users. This is a model for asking questions; compute intervals only when you actually have evidence for the corresponding timestamps.

### Delayed Data Example

| Illustrative Milestone | Timestamp |
| --- | --- |
| Application writes event | 09:00:00 UTC |
| Collector reads record | 09:00:01 UTC |
| Downstream intake receives data | 09:03:04 UTC |
| User finds it in appropriate query | 09:03:10 UTC |

In the example, data was already at the source at 09:00. Not finding it at 09:01 does not prove the event had not occurred. Knowing data was held at the forwarding stage gives grounds to investigate latency at that stage.

The times above are illustrative only; they are not guaranteed or accepted latency levels for Datadog.

### Latency Only Makes Sense When Clocks and Semantics Align

If reliable timestamps exist, you can inspect:

```text
Latency from source to intake = t_receive - t_event
```

Before interpreting, check:

- Are timestamps in the same timezone or properly converted?
- Do the machines have clock skew?
- Is `timestamp` in the payload truly when the event occurred?
- Did a parsing step change how the time is interpreted?

A negative result can reflect clock skew or timestamp misinterpretation. It does not prove data traveled backward in time.

### Arrival Time Differs from Search Time

A newly ingested log may carry an older timestamp. If the query only looks at very recent time, the record can fall outside results even though it just arrived in the system.

When suspecting late arrival, expand the range around the known event time and check how the pipeline determines timestamps. Do not merely keep refreshing the "last few minutes" window.

## 5. Defining Expectations Before Calling Something Slow

To say data is delayed, you need a grounded expectation:

- Does the source emit periodically or per event?
- At what interval does the Agent or library batch data?
- Are there intermediate queues or buffers?
- How is data processed and made available for queries?
- Under normal conditions, what arrival times have been observed?
- What freshness level is needed for operating the service?

Do not pick an arbitrary wait time and treat exceeding it as a guaranteed failure. You can conclude "exceeded operational expectations and requires investigation", while the root cause still requires evidence.

### Two Different Types of Freshness

Age of the latest business event can be high because there is no activity. Age of the latest heartbeat measures an expectation that the source still emits a periodic signal.

```text
Age of latest event:
Now minus timestamp of the most recent business event.

Age of latest heartbeat:
Now minus timestamp of the most recent periodic signal.
```

The two metrics answer two different questions. For a low-traffic service, a heartbeat or source health check can help distinguish normal quiet periods from lost collection, if properly designed and observed.

## 6. Diagramming the Data Path and Placing Evidence at Each Stage

```mermaid
flowchart LR
    A[Business condition or run schedule] --> B[Data source]
    B --> C[Agent / SDK / collector]
    C --> D[Buffering and forwarding]
    D --> E[Ingestion and processing in Datadog]
    E --> F[Queryable data]
    F --> G[User with permissions and filters]
```

For each arrow, ask:

1. Is there evidence data reached the start of the stage?
2. Is there evidence it passed through the stage?
3. If not, could data be waiting, dropped, or is that stage failing?

Evidence should be concrete: a record, signs the receiver accepted a payload, instance status, forwarding errors, or search results in the exact scope.

"The application is still running" is too broad to prove an event was generated. "The Agent has CPU metrics" is also too broad to prove application logs or traces were received.

### Defining Solid Boundaries

Example:

```text
Confirmed:
The record is in the application file at 09:00 UTC.

Not yet confirmed:
The Agent read that record.

Next step:
Check the file source, read permissions, tailing status, and log filters.
```

Recording things this way helps choose the exact next step, instead of changing the API key, restarting the application, and widening queries simultaneously without knowing which change had an effect.

## 7. Checking the "Data Not Yet Emitted" Scenario

Start from the condition that creates data:

- Was the endpoint actually called?
- Did the scheduled job run?
- Was the branch that logs or creates metrics executed?
- Does the source only log on errors, and has the error scenario occurred?
- Is the application instrumented for the operation you want to observe?

A successful HTTP request does not prove all expected logs or spans were created. The code might only emit events in another branch or instrumentation may not cover that operation.

### Example: Searching for Error Logs Before Generating an Error

You enable log collection for an application and search only for `level:error`. The lab has only run successful requests so far, so there are no matching logs.

Before modifying the Agent, search for normal logs from the same service in that timeframe. If present, you have confirmed part of the pipeline. Then trigger an authorized error scenario if the test objective requires error logs.

### Example: Job Not Yet Scheduled to Run

A job only emits metrics during nightly processing. Having no new samples in the afternoon is insufficient to conclude collection is lost. Compare against the run schedule, actual execution, and periodic signal design if any.

The proper conclusion is "no events yet under known conditions", not "pipeline is definitely healthy". Confirming the pipeline still requires other evidence or an appropriate test.

## 8. Checking the "Data Delayed" Scenario

Latency can occur at multiple points:

| Stage | Example Causes to Examine | Evidence to Look For |
| --- | --- | --- |
| Source to collector | Application buffer, flush not yet triggered, reader hasn't caught up in file | Data present at source and collector status |
| Collector to destination | Network interruption, retries, backlog | Errors over time, queues or pending data if exposed |
| Ingestion and processing | Processing incomplete or data conditions unmet | Status and evidence appropriate to the product |
| To query results | Time window, resolution, or query method | Results with matching scope and time of appearance |

Do not assume the Agent holds all data indefinitely. Buffering and retry mechanisms have different limits per pipeline. Backlogs exceeding limits can cause data loss, not just higher latency.

### Strong Evidence of Late-Arriving Data

An event with a clear marker existed at the source at time T, did not appear in the properly scoped view at T plus an interval, and then later appeared with the same marker and original timestamp. Combining pipeline status can help identify the stage causing the delay.

However, one event arriving late does not prove every event in the same interval arrived. Check counts, coverage, or appropriate guarantees if completeness is required.

When computing latency statistics on received data, remember that permanently lost events are absent from that set. A low average latency does not automatically prove no data was lost.

## 9. Checking the "Collection or Forwarding Error" Scenario

Look for errors in the right component:

- Logs: file source, read permissions, path, format, and filters.
- Integration metrics: check configuration, instance, permissions, or authentication to the source.
- Traces: instrumentation, tracer target, Trace Agent intake, and forwarding.
- All relevant flows: site, organization, endpoint, proxy, DNS, and TLS along the actual connection path.

On some Linux deployments, the following commands help inspect status and integration configuration:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

Invocation and output vary by environment. Read the status of the exact Agent and instance, especially the last run, last successful run, and current errors.

### Distinguishing Source Errors from Destination Errors

A check reporting it cannot log into a database may be failing at the source account. Changing the Datadog API key will not fix that stage.

A check collecting successfully while the forwarder cannot reach the destination is an error at a downstream stage. Restarting the database is also not a grounded action from that evidence alone.

### Current Errors Differ from Historical Errors

Cumulative error counters may remain high after an issue has been fixed. Check timestamps, whether new errors continue occurring, and whether fresh data has arrived.

Similarly, a high total count of successful sends does not rule out a newly arisen error. Every conclusion must be tied to the investigation window.

## 10. Designing a Small Test with a Marker

When natural data is too sparse or hard to identify, generate a lab event within authorized scope. The test should have:

- Start and end times with timezone.
- Clear source, service, and environment.
- An identifying marker placed appropriately.
- Expectations about the data type to be created.
- Small quantity and a termination condition.

Illustrative source record example:

```json
{
  "timestamp": "2026-02-10T09:00:00Z",
  "service": "collection-lab",
  "env": "lab",
  "message": "collection verification event",
  "lab_event_id": "collection-check-001"
}
```

Here the `lab_event_id` marker helps find a specific event in logs. It does not automatically become a Datadog trace ID and does not create automatic trace linking.

Do not put a new ID per test into tags of every metric. Detailed identifiers belong in event data designed for finding individual records; metric tags should have controlled cardinality.

### Test Procedure

1. Record state and scope before creating the event.
2. Create one or a few events of the right type, containing no sensitive data.
3. Confirm they were created at the source.
4. Check appropriate collection and forwarding stages.
5. Search in Datadog with the right organization, timeframe, and context.
6. Record the appearance time or the last boundary with evidence.
7. End the test and return temporary diagnostic configs to their proper state.

Do not keep generating more load just because data is not visible yet. If a single marked event is enough to test the path, use that evidence to narrow down the issue.

## 11. Three Illustrative Outcomes of the Same Test

### Outcome A: No Record at the Source Yet

You expected the application to write a log, but checking code or source output shows the handling branch was never called.

Current conclusion: data emission is not yet confirmed. Next step is creating the right condition or checking instrumentation. There are no grounds yet to blame the logs pipeline.

### Outcome B: Present at Source, Appears Later

The record existed at the source at 09:00 UTC. The pipeline had a temporary forwarding error and retried. After connectivity recovered, the record appeared within the original event timeframe.

Conclusion: there is evidence of delayed data alongside a forwarding error in the investigation window. Continue checking for missing data and buffer limits; do not claim all data was backfilled solely from one record.

### Outcome C: Present at Source, Agent Cannot Read

The source already has the file and record, but the Agent reports no read permission for that path. Data has not reached the collection stage.

Conclusion: there is a collection error at source access permissions. After fixing permissions within the needed scope, verify the Agent reads new records and confirm end-to-end results.

The three outcomes show that the same empty screen can require very different actions.

## 12. Do Not Confuse Filtered Data with Waiting Data

A trace dropped due to sampling may never appear even though the request was processed. A log excluded by a rule may never reach the query set. Data that is too old may fall outside corresponding retention.

In these cases, waiting longer will not make data appear on its own. Check policies and when they apply.

Distinguish:

```text
Not yet arrived:
Data may still be in transit or queued.

Not retained in the observation set:
Data may have been dropped by policy or exceeded retention scope.

Not searched properly:
Data may exist, but query, permissions, or context do not match.
```

Each state requires evidence. Do not use sampling as the default explanation for every missing trace, nor disable filtering system-wide before knowing where data is being dropped.

## 13. Contextualizing Missing-Data Conclusions and Alerts

When designing dashboards or alerts, decide in advance how missing data should be interpreted. Depending on the monitor type and supported features, separate configuration or handling procedures for no-data may be needed.

Questions to answer:

- Is the source expected to emit data steadily?
- What wait interval reflects the required freshness?
- Who owns the source and who owns the pipeline?
- Does missing data need to wake someone on call or be investigated during business hours?
- Is there an independent signal to distinguish an application outage from a collection pipeline outage?

Do not fill in 0 values just to make a dashboard look complete if doing so hides potential telemetry loss. Also do not treat every interval without error logs as a sign of a healthy pipeline.

A useful missing-data alert should describe the violated expectation and initial investigation direction, rather than merely saying "no data".

## 14. Short Investigation Report Template

```text
Source / service / environment:
Organization / site:
Data type:
Timeframe and timezone:
Emission expectation and basis:

Confirmed emitted at source:
Collection evidence:
Forwarding evidence:
Query results and filters:
Relevant filtering / sampling / retention policies:

Last confirmed boundary:
Current classification:
What remains unknown:
Next verification step:
```

Example of a well-scoped conclusion:

> Confirmed lab record exists at source at 09:00 UTC. Not yet confirmed Agent read the record. File source has an access permission error message. Next step is checking Agent account permissions and source status after adjustment.

This conclusion is more specific than "logs are delayed" and clearly indicates what to do. It also avoids claiming a downstream stage failed when no data has reached that stage yet.

Do not include secrets or sensitive payloads in the report. Only enable debug within the needed scope, review output content, and stop temporary configurations once the test finishes.

## 15. Conceptual Practice Exercise

Classify the scenarios below and state the next piece of evidence to look for:

1. No error logs after running only successful requests.
2. Log exists in the file; Agent reports a read permission error.
3. Log has an old timestamp but just appeared after network recovery.
4. Request returns a response, but the application lacks instrumentation for the operation to be traced.
5. Traces exist in organization A; the investigator is viewing organization B.
6. A periodic metric has no new samples, yet the chart still connects the line via display settings.
7. A trace was dropped under the data retention policy of the pipeline in use.
8. The Agent has CPU metrics but no application logs.

For each case, write:

- What is already known.
- What is not yet proven.
- An appropriate provisional classification label.
- One check capable of distinguishing between hypotheses.

Your work meets expectations when you do not treat an empty screen as sole evidence, do not treat interpolated values as new samples, and do not use CPU data to confirm the entire logs or traces pipeline.

## 16. Self-Check

1. How does having no data samples differ from a sample with a value of 0?
2. Why is it important to know whether a source emits periodically or per event?
3. How do the four timestamps in this lesson help separate types of latency?
4. Why can a newly arrived log fall outside the "recent" window being viewed?
5. What evidence is needed to state that data was emitted at the source?
6. When backlogs have limits, why can a network error cause both delay and data loss?
7. Why does one late-arriving record not prove all data was backfilled?
8. In which cases will waiting longer not make data appear?
9. When should you conclude "insufficient evidence" instead of choosing a definitive cause?

Answer in terms of the emitter, timestamps, confirmed stages, and next verification step. This approach turns observed data into operational evidence rather than a screen for guessing.

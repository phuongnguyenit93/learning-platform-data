# Balancing searchability, access time, and usage

Keeping more logs does not guarantee faster investigations if users do not know where the data resides or have to wait on an untested restoration workflow. Reducing data volume also is not optimal if the dropped records are the sole evidence of a critical incident.

Retention design in Datadog must balance three sides: what questions can be asked of the data, how long it takes to get answers, and which resources/services are consumed across the full lifecycle. Decisions should rest on investigation workloads and operational requirements, not solely on retention days or record counts.

This lesson provides an evaluation framework to purposefully choose datasets, query tiers, and retrieval paths.

## 1. Three axes of the decision

| Axis | Question to answer | Example |
| --- | --- | --- |
| Searchability | What can be searched/filtered/grouped/computed and on which set? | Find a request, compare routes, read stack traces, analyze duration |
| Access time | How long from needing evidence to being able to use it? | Direct query vs. restore first and then query |
| Usage | Which stages do data and work pass through? | Ingestion, storage, queries, compute, archiving, restoration, and operational effort |

The three axes interact, yet there is no simple rule like “keep more is always better” or “slower is always cheaper.” A change such as removing duplicate collection or normalizing schema can improve multiple dimensions at once.

What matters is proving the approach satisfies real requirements.

## 2. What layers make up searchability?

### 2.1. Does the data exist?

If a log was dropped before entering any required tier, no query can recreate it. An aggregated metric also does not restore the raw message or stack trace of an individual request.

Start with an inventory of sources, forwarding paths, and filters/sampling.

### 2.2. Is the data accessible?

An archive object may still exist while read permissions or decryption mechanisms are no longer valid. A historical view may have expired. A dataset may lie outside the on-call responder's scope.

“Exists” and “usable when needed” are two different conditions.

### 2.3. Is the data queryable in the required way?

A log set may be readable raw yet lack parsed fields for effective filtering/grouping. A data tier may support some operations that monitors or other workflows cannot yet consume as required.

Verify actual queries/features on the exact dataset and account.

### 2.4. Is the data sufficiently representative and contextual?

A set keeping only errors helps read failures but lacks a traffic denominator. A set prioritizing slow requests may not represent system-wide latency.

A single request may need start logs, retries, final outcomes, or linked traces to be explained. Ask not only “are error logs still there?” but also whether enough context remains for decisions.

## 3. Access time differs from query time

Time to initial evidence can be described as:

```text
Time to evidence ≈
  identifying where data resides
  + waiting for data readiness or restoration
  + running and iterating necessary queries
  + connecting context to understand results
```

This is an operational model, not a Datadog timing SLA.

### 3.1. Directly queried data

Users still must pick the right dataset, filter, and window. A fast simple query does not mean a fast entire investigation if schema is unclear or service names changed.

### 3.2. Data requiring restoration

May require choosing archive, permissions, scope, and a rehydration/historical view job per supported capabilities. This wait time differs from query time once the view is ready.

Do not measure only the final query and call that the entire archive access time.

### 3.3. Incidents can bring many simultaneous readers

A normally sparsely queried workload can generate a burst of concurrent queries during an incident. Test that condition if this is how data is used for response.

### 3.4. Late-arriving data is another stage

Slow buffers or forwarders can delay log appearance even when the storage tier is ready. Retention/queries cannot fix an unsent source.

Keep event time, intake time, and query availability time clear to avoid setting false expectations.

## 4. Usage must be viewed end-to-end

```mermaid
flowchart LR
    S[Log sources] --> C[Collection and forwarding]
    C --> I[Intake and processing]
    I --> Q[Selected storage/query tier]
    I --> A[Archive if configured]
    Q --> U[Query and analysis activity]
    A --> R[Read/restore when needed]
    R --> U
```

Quantities that may need tracking:

| Stage | Example quantities |
| --- | --- |
| Source/collector | CPU, RAM, I/O, log volume, buffers, and retries |
| Network/forwarding | Data volume, related functions/jobs/streams |
| Intake/processing | Records or bytes per product definition |
| Storage/query | Retained set, retention period, and query capability |
| Query/compute | Frequency, window, concurrency, and compute work |
| Archive | Size, lifecycle, access, and restoration jobs |
| Operations | Configuration, permissions, checks, error handling, and documentation maintenance |

Items may be accounted for differently across services. Do not treat this table as a fixed billing formula.

## 5. Select policies by investigation scenario

### 5.1. Rapid response to production errors

Needs fresh logs usable within appropriate time, with enough context to read outcomes/retries and link to metrics/traces when available.

An option must be tested with active alerts or dashboards, not only looking up a single message.

### 5.2. Looking up an older request on demand

Can accept a different access workflow if timing and data meet requirements. Requires IDs/metadata for narrowing, historical read permissions, and a tested retrieval path.

### 5.3. Background jobs with long cycles

A failure may only be detected after a batch or reporting cycle. If retention is shorter than typical detection time, evidence can vanish before anyone knows to look.

Retention must relate to detection time, not only task execution time.

### 5.4. Development debugging

May need high detail within a narrow scope and short duration. After the goal ends, review continuing collection/retention rather than letting verbose settings inflate data indefinitely.

### 5.5. Shared infrastructure data

A change on a node, network, or shared service may need correlation across services. Keeping only per-application logs can miss key operational milestones.

Choose tiers and retention for that context based on investigation requirements, rather than assigning every source one policy just for configuration convenience.

## 6. Document requirements before choosing a data tier

A requirements table can include:

| Scenario | Data needed | Acceptable time to evidence | Mandatory queries/features |
| --- | --- | --- | --- |
| Recent checkout incident | Errors and near-present request context | Defined by on-call workflow | Detailed queries, correlation, and corresponding alerts |
| Old request tracing | Records plus historical context | Per work requirement | ID lookup and accurate time/source reading |
| Error trend analysis | Clearly defined, representative set | Per analysis schedule | Appropriate grouping/counting/measures |
| Test run debugging | Synthetic or authorized data | During the test run | Inspect fresh data and check schema |

Do not substitute a hypothetical product timeframe for actual requirements. Once requirements exist, measure real options.

### Mandatory conditions vs. optimization goals

Mandatory conditions include data presence, right permissions, and supported required features. Optimization goals can be reducing usage or operational toil once those conditions are met.

An option failing mandatory alerting capabilities cannot be considered passing simply because it retains longer.

## 7. Illustrative volume model

Suppose a source generates 100 GB/day in a chosen unit of measurement. Keeping all of it in one tier for seven days yields a simple pre-factor steady-state scale of:

```text
100 × 7 = 700 GB of retained data in the steady-state model
```

This can be understood roughly as 700 GB on the same measurement basis across seven even-load days. It is not physical disk usage or actual billing due to processing, compression, storage layout, and usage definitions.

If only a 10% subset needs the frequent-access tier by design, that portion has a modeled scale of:

```text
100 × 10% × 7 = 70 GB on the same measurement basis
```

The remainder does not vanish from total usage if still ingested, retained in another tier, or archived. Related stages and activities still count.

### What the model leaves unsaid

- Is the 10% data enough for incident response?
- How long does accessing the rest take?
- How much do query/compute or restoration consume?
- Is the filter accurate and stable?
- Are the two portions duplicated on send?
- Does the volume ratio hold on an incident day?

Models raise questions; they do not automatically pick the optimal option.

## 8. Options carry different trade-offs

| Decision | Potential benefit | What can be lost or must be checked |
| --- | --- | --- |
| Reduce repetitive logs at source | Less overhead, noise, and volume | Must preserve evidence of critical situations |
| Keep only selected fields | Smaller and easier to read | May lack identifiers or context needed later |
| Filter before intake | Reduces data from that stage onward | No data downstream via this path |
| Shrink frequent-search set | Reduces corresponding storage/query scope | Must know where remaining data resides |
| Use another query tier like Flex when fitting | Different storage/query model per workload | Features, performance, and query usage need verification |
| Archive and restore on demand | Designed historical data path | Permissions, lifecycle, and restoration time |
| Turn some info into metrics | Easier trend tracking and alerting | Does not retain detailed per-event logs |

Options can be combined, provided each tier has a clear purpose and owner.

## 9. Error-only and sampling: less volume does not mean identical capability

### 9.1. Error-only

Keeping all error logs can help, yet depends on accurate severity classification. A successful retry outcome or configuration event may sit at INFO.

If investigations need before/after context, error-only may fall short. Design additional event types to retain or another supported context-capture approach.

### 9.2. Sampling

A sampled set helps inspect representative cases if selection is appropriate. It does not guarantee catching a rare error or computing every ratio accurately.

If prioritizing errors/slow requests, the remaining detailed set is skewed when describing overall traffic. Metrics from suitable sources can measure scale, provided their generation point and inputs are understood.

### 9.3. Information loss cannot be inverted

If a field was dropped or a record kept nowhere, subsequent queries cannot recover it. A p95 does not recreate a stack trace; an error count does not recreate a specific request.

State clearly which questions remain answerable and which accept lacking detailed evidence.

## 10. Test access time using realistic scenarios

A test should measure from when the investigator starts, not only the execution time of the final query.

### Scenario A: fresh error

Generate synthetic data, confirm log arrival, query the right scope, and read needed context. If the workflow uses monitors/notifications, test those in authorized ways.

### Scenario B: historical request

Pick a fixture retained per design. An appropriately permissioned user must locate storage, pick the time range, and retrieve the record within acceptable response bounds.

### Scenario C: unknown request ID

Start from service and an incident timestamp, using grouping/measures or messages to narrow down. Broad queries like this differ from looking up a known exact ID.

### Scenario D: multiple concurrent investigators

Test or evaluate capacity at representative concurrency. Record errors, wait times, and resource configs, not just the average time of a single easy run.

### Scenario E: broken permissions or archive

Within authorized lab/design scope, determine detection and responsible handlers. A recovery path usable only by a special account unavailable on-call may not meet workflow needs.

## 11. Compare options with evidence

Build a table:

| Criterion | Requirement | Measurable evidence | Result |
| --- | --- | --- | --- |
| Right data scope | Per service/env/event contract | Fixtures and query suite | Pass/Fail/Unknown |
| Fresh detail search | Per on-call workflow | Queries, timing, and permissions | Pass/Fail/Unknown |
| Historical lookup | Per defined scenario | Direct read or restore test | Pass/Fail/Unknown |
| Mandatory features | Specific monitors/dashboards/analytics | Tested on the exact dataset | Pass/Fail/Unknown |
| Latency | Organizational tolerance | From need to evidence | Pass/Fail/Unknown |
| Usage | Per assumptions and account data | Volume, queries, storage, and ops | Record metrics with units |

Marking “Unknown” when untested is better than treating an existing config as proof of capability.

## 12. Metadata and schema cut investigation time

Keeping properly structured data makes search more effective without necessarily retaining every verbose message.

Commonly high-value fields:

- `service`/`env`/`version` per accurate source.
- Timestamp with explicit timezone/units.
- Event name and outcome per contract.
- Normalized route, error category, and dependency.
- Permitted correlation identifiers.
- Appropriate lifecycle host/container/resource metadata when relevant.

High-value fields should be chosen intentionally. Do not turn every ID into a metric tag or every free-form string into a grouping dimension just to make it “easy to search.”

Unnecessary sensitive data must be reduced at the right boundary. Retaining longer does not clarify collection purpose.

## 13. Retention must cover detection time

A bug discovered after a weekly batch job may require older data than a minute-by-minute investigation. Choose retention based on:

- When the event occurred.
- When the issue can be detected.
- When the team can start investigating.
- Time needed to cross-check or reproduce.
- Availability windows of other signals.

If traces expired while logs remain, conclusions must rely on remaining evidence. If only long-term aggregated metrics remain, do not expect per-request detail from them.

Archives can supplement historical paths, provided read-back is tested and access time is factored into requirements.

## 14. Manage policy transitions

When changing index sets, query tiers, or archives:

1. Document source policies and dependent objects.
2. Specify from what timestamp new data follows the change.
3. Verify where old history still lives.
4. Test a small scope with representative fixtures.
5. Reconcile data, queries/features, and access time.
6. Monitor actual volume and usage.
7. Update runbooks for on-call responders.
8. Maintain a rollback plan per product capabilities.

Routing/retention changes should not be assumed to rewrite or migrate all historical logs automatically. That requires a separate process if supported.

If overlapping paths are run for comparison, avoid treating duplicates as fresh traffic and set clear termination criteria.

## 15. Review after incidents and workload shifts

Valuable post-investigation questions:

- Which data actually helped make decisions?
- How long did finding the right place and scope take?
- Which missing records/fields slowed conclusions?
- Which retained datasets went unused?
- Which queries became more frequent than expected?
- Did any permissions or recovery paths exist only on paper?
- Did cost/volume grow from traffic, schema, or duplicate collection?

Use answers to refine policies. Do not keep an old option forever when it was designed for a smaller system phase.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Comparing retention days only | Ignores features and usability time | Map investigation scenarios and fulfillment conditions |
| Comparing storage price only | Misses query/compute/restore/ops | View full lifecycle with consistent units |
| Treating archive objects as immediately usable | Missing permissions or read workflow | Test a small restoration path |
| Treating error-only as full context | Misses retries/final outcome | Design purposeful event sets |
| Treating sampling as keeping all rare errors | Loses key evidence | Understand selection mechanics and detection needs |
| Treating index reduction as reducing all ingestion | Wrong usage expectations | Identify the rule's point of effect |
| Treating aggregated metrics as raw log substitutes | Cannot reconstruct situations | Keep each signal type in its right role |
| Treating fast queries as fast investigations | Skips finding sources, permissions, and restore waits | Measure from need to evidence |
| Switching tiers without documenting history | Users think data disappeared | Clear time/dataset map |

## 17. Lab exercise: trade-off design

Choose two log groups with different usage patterns:

1. Write investigation questions and required response times.
2. Identify mandatory data/fields and unused data.
3. Map the entire collection, query, and history/restoration path if any.
4. Document input sets, filters, sampling, and coverage.
5. Estimate volume in clear units without calling it a bill.
6. Select available data-tier options in the account.
7. Verify features, permissions, and timing with fixture evidence.
8. Reconcile actual usage against assumptions.
9. Document questions the chosen option can no longer answer.
10. Pick the policy with proven sufficiency and set review triggers.

This lesson is complete when you can explain which capabilities you preserve, where you accept wait times, and which resources you consume to obtain evidence. Datadog log retention design has value when it serves real operational decisions, with search and access limits clearly understood.
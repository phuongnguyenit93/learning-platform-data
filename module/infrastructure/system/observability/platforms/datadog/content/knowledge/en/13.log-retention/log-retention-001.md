# Distinguishing received, indexed, and archived logs

A log received by Datadog is not necessarily in the normally searchable dataset. A log excluded from indexing can still be sent to an archive if the archive configuration selects it. Likewise, the existence of an archive object does not mean a user can immediately query the record in Log Explorer.

The three concepts—received/ingested, indexed, and archived—describe different states or processing paths. They are not three separate types of logs: the same record can be received, indexed, and archived at the same time.

Understanding this distinction helps design investigation capabilities, interpret usage information, and diagnose missing data without modifying the wrong collection path.

## 1. Three core concepts

| Concept | Meaning | What is not automatically guaranteed |
| --- | --- | --- |
| Received/ingested | Data has entered the Datadog intake path through the corresponding mechanism | Being indexed, archived, or retained for querying across all time ranges |
| Indexed | Data falls within the indexing scope and is searchable under the relevant policy | Being retained permanently or definitely having an archive copy |
| Archived | Data is written via a configured archive path to a supported storage destination | Immediate querying with all tools or recoverability if permissions/data no longer exist |

Dataset and query capabilities also depend on the log products in use. This lesson focuses on the ingestion, indexing, and archive model; do not use these three labels to assume all account features behave identically.

## 2. A record can take multiple branches

```mermaid
flowchart LR
    S[Applications and log sources] --> C[Agent/forwarder/collector]
    C --> I[Datadog intake]
    I --> P[Pipeline processing]
    P --> X[Indexing selection and associated retention]
    P --> A[Archive selection]
    X --> Q[Query still-available data]
    A --> O[Archive storage]
    O --> R[Restore/analyze via supported mechanism]
```

This diagram illustrates functional roles. Specific products and paths have their own processing details, which must be checked during implementation.

Crucially, the index and archive branches should not be treated as the same filter. A rule that does not index a set of logs does not automatically mean the archive also drops that set, or vice versa.

### States of a record

| Received | Indexed | Archived | Implication to understand |
| --- | --- | --- | --- |
| Yes | Yes | Yes | Search path available per retention plus an archive copy per configuration |
| Yes | Yes | No | Queryable within the dataset's retention scope; no automatic archive fallback |
| Yes | No | Yes | Not in the corresponding index set, but can use supported archive workflows |
| Yes | No | No | Passed intake but has no automatic search/archive history via these two branches |
| No | Not via this path | Not via this path | Downstream processing cannot recover what never entered it |

If the same source also has a copy stored in another system, that is a separate data path/layer that must be identified, not evidence that Datadog received it.

## 3. Received: boundary with sources and transport

### 3.1. Steps before intake

A log can be dropped or lost before reaching Datadog:

- The application does not emit or has not flushed it.
- The Agent cannot read the file/stdout.
- The collector has include/exclude rules.
- The forwarder or network encounters an error.
- The buffer is full or the source rotated/deleted before being read.
- The payload or timestamp does not meet intake requirements.

Such a log cannot be recreated by a downstream archive pipeline.

### 3.2. HTTP accepted is evidence at one stage

An API response accepting a request must be interpreted according to the endpoint schema and mechanism. It does not confirm the business contract, that all fields parsed correctly, or that the data is present in all datasets.

To verify, generate a new identifiable record and trace it through to the corresponding usability state.

### 3.3. Live Tail can help confirm intake

A record appearing in Live Tail within its supported scope is useful evidence of the path reaching that observation stream. It does not guarantee the record will be indexed or searchable later.

Live Tail may have display limits or sampling. Do not use the number of visible lines to count all received logs.

## 4. Indexed: serving search by policy

### 4.1. Indexing selects the usable dataset

Indexing, routing, exclusion configurations, or related limits determine which logs belong to the corresponding index set for the product.

Identify:

- Source selection rules and conditions.
- Routing order/priority according to the mechanism in use.
- Exclusions or partial data selection.
- Retention period of that set.
- Query permissions and the selected dataset/index scope.

Do not assume an index name alone indicates it contains every log for a service.

### 4.2. Post-intake exclusion differs from pre-intake filtering

If the Agent drops a record before sending, Datadog never receives that record via this path. If data is received and then excluded from indexing by a policy, it has already crossed the intake boundary.

The two differ in downstream processing possibilities and the amount of data already generated/transported. Do not assume reducing indexing automatically reduces all upstream usage.

### 4.3. Retention defines the availability window

An index/dataset can have a retention policy based on product capabilities and account configuration. Once data falls outside the retention scope, normal queries may no longer find it.

Do not turn example day counts in a design into an assumption that every account has the same options. Choose policies based on investigation needs and the capabilities actually supported.

### 4.4. Finding one log does not prove full indexing

A single successful record only proves that specific case is present. To evaluate coverage, test multiple source types/outcomes and understand the selection rules.

Counts in Explorer must also be read in context of time range, query, permissions, and dataset. They are not automatically the total number of logs emitted by the entire application.

## 5. Archived: keeping data via a separate storage path

### 5.1. Purpose

Archiving provides a configured storage path, typically to a supported object storage service. Environments may use destinations such as S3, Azure Blob Storage, or Google Cloud Storage according to their respective capabilities.

The need may be keeping history for infrequent investigations or maintaining a data tier distinct from frequent search retention.

### 5.2. Archives have their own filters and permissions

Identify:

| Component | Question |
| --- | --- |
| Selection set | Which records are sent to the archive? |
| Destination | Which account/container/bucket/prefix? |
| Write identity | Which component is allowed to write where? |
| Data protection | Which encryption/permission/lifecycle settings apply? |
| Health | Are there write errors or unexpected latency? |
| Recovery | Who/which mechanism reads data back and brings it into analysis scope? |

An existing bucket does not prove logs are being written. An index rule excluding data also does not prove the archive selected and received it.

### 5.3. Archive is not necessarily the original raw log

Archived data passes through a processing stage depending on the feature and path. Know which schema, metadata, and content are actually written.

Do not assume it is a byte-for-byte copy of the application file before all parsers/data scrubbing. If a specific origin format is required, define a storage boundary that satisfies that requirement.

### 5.4. Object count differs from log count

One object can contain many logs, and data may be batched/compressed. Counting objects does not yield the number of records.

Archive storage size should also not be compared directly against an ingestion metric with different units/calculations to conclude data loss. Use the same population definition and metric.

## 6. How do index exclusions and archives interact?

Suppose a team chooses:

```text
Critical error logs:
  frequent search and archive

High-volume success logs:
  only a subset in the search set per policy
  archive within selected scope

Experimental debug:
  separate policy per purpose and allowed retention data
```

This is a design intent, not a default rule set or a requirement for every system to use the same approach.

Things that must be verified:

1. Do logs excluded from indexing still go to the archive per configuration?
2. Is the archive filter unintentionally narrower than intended?
3. Is any data filtered at the Agent before both branches?
4. Do downstream policies depend on fields created by a pipeline?
5. Are there limits/errors causing actual results to differ from rule logic?

A name like “archive all” in documentation does not replace verifying the actual filter and data.

## 7. Archived does not mean immediately queryable

A stored object and a dataset served by Log Explorer are two different states. Analyzing an archive may require rehydration/restoration or a corresponding tool supported by the product.

### Prerequisites for retrieval

- The object still exists and falls within the investigation scope.
- The processing identity has the required read permissions.
- Decryption keys/mechanisms are still available where applicable.
- The format and processing tool are supported.
- The correct time range and filter are selected.
- Suitable target scope, availability window, and query permissions exist.

Do not treat an archive as an unconditional recovery promise if lifecycle rules have deleted the object or permissions are gone.

### Do not assume all current configurations reapply automatically

When using a restoration workflow, understand which data is read and which steps are applied. Do not assume all current pipeline/index rules automatically rerun as intended or that all historical metadata automatically converts to current values.

Document the restoration method and limits before relying on an archive for an investigation.

## 8. Retention of each layer is independent

Different lifecycles can exist:

```text
Local source / cloud source retention
Buffer or forwarding stream
Datadog dataset/index retention
Archive object lifecycle
Data after restoration workflow
```

Increasing index retention does not automatically restore source logs deleted before intake. Keeping archives longer also does not automatically extend normal search retention.

### Hypothetical design example

A team may want recent data searchable quickly and older data stored in an archive tier. Day counts, recovery capabilities, and product options must be determined based on the account and actual requirements.

The goal is not merely “keep for a long time.” Know which data must be searchable within fast-response times and which data can require a prior restoration workflow.

## 9. Which timestamp is used for reconciliation?

A log can have:

```text
Event time: when the application recorded the event
Intake time: when it entered the platform
Archive delivery time: when data was written as an object
Query availability time: when users can search it in the dataset
```

These timestamps do not necessarily match. When reconciling counts or ranges, choose the same population and time rule.

### An easily confused scenario

A 10:00 event log is sent late at 10:05. The learner sees a new archive object created at 10:06 but searches Explorer only around 10:06. If the canonical time is event time, that window might not contain the log.

Also do not assume partition/object naming is always based on the exact timestamp you have in mind. Use metadata and supported retrieval mechanisms to identify datasets.

## 10. Verify using synthetic records

Design a small test run in an authorized environment. Example groups:

| Test group | Ingestion intent | Index intent | Archive intent |
| --- | --- | --- | --- |
| Lab error needing fast search | Received | Yes | Yes |
| Lab activity not needing index per test rule | Received | No per selected rule | Yes |
| Test source not archived | Received | Per configuration | No |
| Record dropped by source rule before send | Not through path | Not through path | Not through path |

Only apply cases authorized for configuration in the lab; do not change production source policies for a test exercise.

A record can use:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "retention_route_test",
  "sequence": 1,
  "message": "Synthetic retention path test"
}
```

Timestamp must be validly generated by the source per contract. Sequence belongs to the test content and does not need to become a metric tag.

### Step 1: confirm source and data receipt

Verify the source has the new record, the collector has no errors, and the appropriate intake observation view reflects it when available. Do not rely solely on the send request returning success.

### Step 2: confirm indexing/query

Search in the right dataset/index, time range, and permissions. Check selection rules, exclusions, and retention scope if a group does not appear.

### Step 3: confirm archive

Check write-path status where provided, new objects, and content evidence containing the test record using authorized tools/permissions.

A new object is not enough if you do not yet know it contains the group being verified. Conversely, archives can batch writes, so observe reasonable latency rather than expecting every log to create an object immediately.

### Step 4: confirm retrieval path if required

With stored fixtures and supported workflows, test retrieval via the restoration mechanism on a small scope. Record conditions, duration, permissions, and subsequent query scope.

An archive configuration whose read-back path has never been tested only has evidence of the write path, which is insufficient for historical investigation capability.

## 11. Symptoms and investigation directions

| Symptom | Investigation direction |
| --- | --- |
| Source has logs but no sign of receipt | Agent/forwarder, pre-intake filters, network, authentication, and timestamp |
| Visible in Live Tail but missing in Explorer | Index/dataset, exclusion, time range, permissions, and query latency |
| Visible in Explorer but test record missing from archive | Archive filter, write permissions, health, batching, and object scope |
| In archive but not directly searchable in Explorer | Query/restoration mechanism and actual data scope |
| Old indexed data is gone | Retention, time range, and selected dataset |
| Object has been deleted | Storage lifecycle; no automatic recovery capability |
| Counts differ across layers | Filters, sampling, time basis, batching, counting units, and malformed data |
| Cost did not drop as expected after exclusion | Which stage was reduced, and what intake/forwarding volume remains unchanged |
| Restore cannot be read | Permissions, keys, object, format, and workflow configuration |

## 12. Impact on metrics and alerts

Metrics generated from logs may use the appropriate ingested stream at the corresponding stage, not only the currently searched index set. Therefore, metric figures can differ from Explorer counts without immediate contradiction.

If filtering happens before intake, the downstream metric input set also changes. If only indexing/retention changes, the impact on each capability must be determined per product mechanism.

Log monitors have their own queries, windows, and data sources. Archives do not automatically make standard monitors continuously re-evaluate all historical data, and a newly restored record should not be assumed to have the same alerting semantics as a freshly emitted log.

Inspect monitor design alongside the data path, rather than inferring from a “retained” label.

## 13. Permissions and data protection at each layer

Data no longer in an index may still exist in an archive or cloud source. Ending queryability in one place does not automatically end the lifecycle of all copies.

Know who can:

- Configure ingestion and pipelines.
- Modify indexing/exclusion/retention.
- View data within each scope.
- Write/read/delete archive objects under granted permissions.
- Initiate restoration workflows and access results.

An archive is not automatically an immutable copy just because it sits in object storage. Immutability/deletion protection and lifecycle must be configured according to storage mechanisms and actual requirements.

Do not place keys or real data in fixtures. When sharing evidence, keep only necessary context and avoid exporting entire objects containing sources outside the investigation scope.

## 14. Usage and cost management

Distinguish these quantities:

```text
Data generated by the application
Data transported and ingested
Data retained in the query/index set
Data written to archive
Data read/restored for analysis
```

They can have different units, compression, aggregation methods, and usage accounting. Exact costs depend on products, configurations, and storage services.

Optimization methods must target the right stage:

- Reduce repetitive logs or unnecessary fields at the source.
- Select the index set based on search/response needs.
- Choose archive filters and lifecycles purposefully.
- Avoid duplicate forwarding.
- Monitor restoration workflows and read data scope.
- Keep sufficient evidence for critical incidents.

A cheaper design that cannot answer necessary operational questions has not achieved observability goals.

## 15. A readable policy sheet

Policies can be documented in a table for each log group:

| Item | What to record |
| --- | --- |
| Data group | Service/source/env and event type |
| Retention reason | Operational or investigation questions to answer |
| Pre-intake | Any filtering/scrubbing/sampling and where it occurs |
| Index/query | Selection scope, retention, permissions, and limits |
| Archive | Scope, destination, lifecycle, and owner |
| Restoration | Conditions, workflow, and tested evidence |
| Dependencies | Metrics, monitors, and reports using the data |
| Verification | New fixture and outcomes in each branch |

When changing rules, check both new data and historical readability under prior configurations. Do not assume future changes will rewrite what is already stored.

## 16. Common misconceptions

| Misconception | Appropriate understanding |
| --- | --- |
| Received means searchable forever | Querying depends on data policies and permissions |
| Not indexed means never reached Datadog | Data may have passed intake |
| Index exclusion automatically excludes archive | The two selection scopes must be verified separately |
| Having an archive means immediate direct search | May require restoration workflows/separate capabilities |
| One object equals one log | An object can contain batches and compressed data |
| Archive is the raw application file | Depends on the processing stage and written schema |
| Increasing retention recovers data lost before intake | Cannot recover data that never entered the path |
| Reducing indexing reduces all volume | Only affects the policy's specific stage |
| Having write configuration means recovery works | Must verify both the read path and permissions |

## 17. Lab exercise: distinguishing the three states

In an authorized environment:

1. Choose a synthetic log source and map its path to Datadog.
2. Document filters before intake, indexing, and archiving.
3. Generate test records with different expectations for each branch.
4. Confirm data receipt with appropriate evidence.
5. Verify indexed/query data under the right time range and scope.
6. Verify the archive contains the fixture content using authorized tools.
7. Explain a case that was received but not indexed.
8. Describe the conditions required to retrieve a log that exists only in the archive.
9. Reconcile retention across source, index, and object storage.
10. Document owners, limits, and a small restoration test if required by the design.

This lesson is complete when you know which state a log is in and how that data can still be used. Separating ingestion, indexing, and archiving helps design Datadog retention around real investigation needs while accurately understanding cost scope and recovery limits.
# Lifecycle of Ingestion, Pipelines, Processors, and Indexing

A log record may have been successfully sent by the Agent yet not appear in the search set you are viewing. A `level` field may exist in JSON, yet the displayed severity is incorrect. A policy excluding logs from an index still does not make it as if the data never went through ingestion. These situations need to be explained through the log processing lifecycle.

In Datadog, **ingestion**, **pipelines**, **processors**, and **indexing** must be separated. Each concept solves one part: receiving data, selecting the processing stream, transforming the record, and deciding searchability according to index policy.

This lesson builds the model from the source to the points of data consumption, while explaining ordering, verification checkpoints, and the impact of filtering at different locations. Product configuration and organization capabilities may vary; do not infer that every storage destination or feature is enabled by default.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish ingestion from processing and indexing.
- Explain which records a pipeline selects and what a processor does to those records.
- Identify order dependencies between parsing, remapping, and routing.
- Distinguish dropping data at the source from excluding it from an index.
- Describe the roles of live-tail/real-time paths, archives, and log-based metrics when configured.
- Investigate a record that does not appear in search results.
- Verify changes with fixtures and new data, without assuming historical data is automatically reprocessed.

You should already know that a log has a message, timestamp, and attributes along with metadata such as service, source, and tags.

## 2. A Lifecycle Map for Orientation

```mermaid
flowchart LR
    A[Application or log source] --> B[Source-side collection and processing]
    B --> C[Datadog ingestion]
    C --> D[Pipelines and processors]
    D --> E[Index routing and index policies]
    E --> F[Search indexed data by permissions and retention]
    D --> G[Other consumption paths when configured]
    G --> H[Real-time / archive / log-based metrics]
```

The diagram represents responsibility relationships; it does not claim every product has the exact same branches or internal processing details. What matters is that an unindexed record was not necessarily dropped before ingestion or before all other consumption paths.

For each question, identify the point you are checking:

```text
Did the source create the record?
Did the collector read and send it?
Did the platform ingest it?
Which processing did the record pass through?
Is it indexed and still within the search scope?
```

## 3. Before Ingestion: Sources and Collection Components

The application decides which events are written and what data is in the record. The Agent or forwarder reads the source and sends it according to configuration.

On the source side, there may be steps such as:

- Selecting files or containers to read.
- Merging multiline output into a single logical event.
- Dropping certain records based on rules.
- Masking data according to the implemented mechanism.
- Attaching initial service, source, and tags.

If a record is dropped before sending, downstream Datadog pipelines cannot process data they never received. Downstream archives or log-based metrics cannot automatically recover that record either.

### Clarify Record Boundaries Early

A Java stack trace that has already been sent as multiple separate events is not automatically understood by every downstream processor as a single exception. Record processing pipelines should not be assumed by default to be a tool for recovering every boundary lost at the source.

Choose multiline handling or single-line JSON formatting appropriately at the collection point, then verify parsing separately.

## 4. Ingestion: Data Is Received

Ingestion refers to the path by which data enters the platform via a supported mechanism. It is different from storing data in an index that users can search within a certain time window.

Once a collector succeeds in sending data, you still need to verify the right site and organization. If the wrong organization is used, data may go somewhere other than the screen you are looking at.

### What Ingestion Does Not Prove by Itself

- That the timestamp has been understood correctly as the event time.
- That severity or service has been normalized.
- That numeric fields have the right data type.
- That the record has been indexed.
- That the current user has matching permissions and filters.
- That all destinations such as archives are configured and received the record.

Do not use a successful send status to conclude that every subsequent step is complete.

### Ingestion Timestamp Differs from Event Timestamp

A log may arrive today but carry an old event timestamp. If a date remapper uses that timestamp, the record may fall outside the "recent" window you are searching.

When investigating, record the source time, send time, and query range. Do not label every record missing from the last 15 minutes as not ingested.

## 5. Pipeline: Selecting Scope and Organizing Processing Steps

A pipeline is a processing flow with a condition that selects logs and configured steps. It helps apply rules to the right type of source or service.

Example of a scope:

```text
source:checkout-json
```

The intent is to process logs belonging to the defined checkout JSON source. The filter needs to rely on fields available at the corresponding evaluation point.

### Why Is a Clear Scope Needed?

A parser for access logs is not suitable for every Java or JSON log. A remapper using the `application` field should not accidentally change the service of another source that happens to share the same field name with a different meaning.

Scoping pipelines makes changes verifiable and reduces unintended side effects.

### One Record Can Involve Multiple Pipelines

In the pipeline processing mechanism, matching flows can be applied according to configured order and conditions. Do not assume the first matching pipeline blocks all subsequent pipelines like some routing models.

Check ordering, attribute state, and processor semantics. If a later pipeline needs a field created by an earlier pipeline, that dependency must be explicitly designed.

Built-in integration pipelines are also part of the configuration to examine. Before adding a custom flow, identify what processing already exists to avoid two steps competing over the same field.

## 6. Processor: A Single Operation on a Record

A processor is a step that performs a specific task. Depending on supported capabilities, you may encounter:

| Processor group | Purpose | Example |
| --- | --- | --- |
| Parsing | Extract structure from content | Read timestamp, level, or duration from message |
| Remapping | Map source fields into standard semantic attributes | Use `level` as status or `application` as service |
| Attribute normalization | Standardize names and types | Convert a string duration to numeric per rules |
| Categorization or enrichment | Create groups for querying | Assign an outcome category from conditions |
| Supported calculations | Create derived values | Convert units or combine fields when supported |

Each type has its own conditions, options, and error behavior. Do not assume every processor overwrites existing fields or that every remapper shares the same precedence rules.

### Custom Fields Differ from Standard Attributes

A JSON attribute named `level` may exist without automatically becoming the standard status that filters rely on. A field named `application` does not automatically become the service either.

You need to determine when the platform detects fields automatically and when a remapper is needed. Avoid adding multiple competing remappers just to "make sure one of them works."

### Preserve Source Values When Verification Is Needed

If configuration supports an option to preserve the original field, weigh investigation needs against sensitive data. Keeping raw data and original attributes is useful for cross-checking, but it can increase data volume or retain unnecessary information.

Do not treat renaming or masking in one step as proof that every earlier copy has disappeared.

## 7. Example from Payload to Semantic Record

Suppose collection metadata includes:

```text
source: checkout-json
tag: env:lab
```

Source payload:

```json
{
  "ts": "2026-02-10T09:00:00Z",
  "level": "ERROR",
  "application": "checkout-api",
  "message": "Lab payment timed out",
  "elapsed_ms": "2500",
  "route": "/orders/123",
  "request_id": "lab-r001"
}
```

The timestamp above is only an example. When testing a new record, use a time suitable for the test window instead of sending an old date and searching near the current time.

A desired processing contract might be:

| Input | Desired output | Reason |
| --- | --- | --- |
| `ts` | Standard event timestamp | Accurate time-based search and correlation |
| `level` | Status `error` | Consistent severity |
| `application` | Service `checkout-api` | Associate with the service |
| `elapsed_ms` as string | Numeric duration attribute in ms | Aggregate or compare by value |
| Route containing ID | Normalized route attribute if needed | Group by operation type |
| `request_id` | Managed event attribute | Find specific records when permitted |

This is a description of outcomes, not an API payload or complete processor configuration.

### Order Matters

If a field has not been parsed yet, a processor reading that field may have no input. If service has not been normalized yet, index routing based on the new service may not match as expected.

For remappers or fields with special semantics, check the precedence rules of that specific processor. Do not simply assume the last step always overrides every earlier step.

## 8. Indexing: Policy-Driven Searchability

Indexing concerns placing logs into the storage and search scope of the corresponding index according to configuration, retention period, and access permissions.

An index is not just a display label. It is a post-processing data decision that must be managed alongside investigation needs, retention, and usage.

### Filter-Based Routing and Ordering

In the standard log index routing model, a record is routed to the first index whose filter matches in configuration order. Therefore, a broad index placed earlier can capture logs that you intended to send to a more specific index.

Design example:

```text
Production checkout index: specific filter.
Lab index: env:lab filter.
Default index: remaining scope per policy.
```

Do not put a catch-all filter first and expect later indexes to continue receiving the same record.

### Exclusion at an Index Does Not Mean Falling Through to a Later Index

If a record has already been routed to an index and is then excluded by that index's policy, do not assume it falls through to a subsequent index to be stored.

Inspect routing and exclusion as two related decisions. Do not treat a downstream catch-all index as an unconfigured fallback mechanism to rescue every excluded record.

## 9. Source Filtering Differs from Index Exclusion

| Location | What happens | Do downstream stages still have the data? |
| --- | --- | --- |
| Source or collector before sending | Record is dropped before ingestion for that stream | No record for downstream Datadog stages to use |
| Index policy | Record may have been ingested and processed but is not kept in that index | May still be present in other configured paths |
| User query | Record does not belong to the current query result | May still exist in the appropriate storage scope |

All three states can produce the same empty search screen, yet their causes and recoverability differ.

### Different Cost Impacts

Reducing data sent from the source can reduce data flowing through subsequent stages, while also losing the corresponding evidence. Excluding from an index does not make it as if ingestion never happened.

How usage and cost are calculated depends on the product, data type, and agreement. Do not treat "not indexed" as synonymous with "free" or "no longer anywhere."

## 10. Consumption Paths Beyond Index Search

Depending on configuration and permissions, logs after ingestion and processing can serve other purposes.

### Real-Time View

A real-time tool can help confirm data is arriving, but you must understand its limits, sampling/filtering, and permissions. Do not use seeing a few records as proof that all data is stored long-term.

### Metrics from Logs

Generating metrics from log sets can be configured depending on product capabilities. These metrics may not depend on the same records being retained in an index, if the processing path is configured that way.

However, if a record is dropped at the source before reaching the platform, the downstream metric-generation path does not have that data. Log-based metric tags also require cardinality control; request IDs should not become default dimensions.

### Archive

Archives must be configured with the appropriate scope, destination, permissions, and policy. Do not assume every log or every organization already has an archive.

Archived data may be data that has already passed through processing for the corresponding stream. Do not automatically treat it as a raw copy prior to all pipelines.

When archived data needs to be brought back into searchability, rehydration mechanisms or supported options have their own conditions and usage. They do not restore records that were never saved into that archive.

## 11. Retention and Historical Data

A log may have been indexed previously but is no longer within the active retention window. A log that exists only in an archive may require a separate step to search according to provided capabilities.

When old data is missing, ask:

- When was the record created and ingested?
- What is its standard timestamp?
- Which index received it?
- What was the retention policy at that time?
- Were any exclusions or quotas involved?
- Is there an appropriate archive and permission to use it?

Do not assume changing a filter today will bring back logs that were previously not kept. Nor assume changing a parser will automatically reprocess all history.

A configuration change needs a timestamp boundary to explain before-and-after data.

## 12. Investigating a Record Missing from Search

Use this verification sequence:

1. Confirm the record exists at the source and was not dropped before sending.
2. Check the collector's target source, read permissions, and forwarding status.
3. Confirm the destination site and organization.
4. Check whether the record entered the ingestion stream using appropriate evidence.
5. Inspect pipeline filters, order, and processor results on representative data.
6. Check timestamp, service, and fields used for searching.
7. Check index routing, exclusions, retention, and permissions.
8. If needed, check archives or other configured paths.

Do not simply widen the search range while ignoring that the service was remapped to a different name. Do not rotate an API key to fix a date remapper placing logs in the past.

### Record Confirmed Boundaries

Example:

```text
Confirmed Agent sent the new probe to the right organization.
Pipeline preview shows service normalized properly.
Not yet confirmed whether the destination index retains the record.
Next step: check index order and exclusions of the matched index.
```

This way of recording is more specific than "logs are lost" and helps the right person handle the next part.

## 13. Testing Pipelines with Intentional Fixtures

A sample set should include:

- Normal record with all fields present.
- Error record with different timestamp and severity.
- Record missing a field required by a processor.
- Invalid numeric value, such as duration equal to `N/A`.
- Malformed timestamp or one with a different timezone.
- Record from another source that must not be altered.
- Data containing content needing masking, using synthetic values for testing.

Define expected results for each sample: which fields are created, which records remain investigable, and which index is expected to receive them.

### Do Not Turn Parse Errors into Fake Normal Data

If duration cannot be read, assigning 0 can make the system look faster. If a timestamp is invalid, you need to know the fallback behavior and how errors are identified per configuration.

Choose intentional behavior and verify the output. Do not rely on the parser "reporting no error" without checking whether the created fields are actually correct.

### Preview Differs from the Live Path

A preview or processor test verifies part of the logic on samples. It does not prove the collector is sending the same data, the live pipeline receives the right scope, or the index is retaining the record.

After testing logic, use a few newly marked records to verify end-to-end.

## 14. Order of Changes Must Be Managed

Changes can affect other parts:

| Change | Dependencies to check |
| --- | --- |
| Change service | Queries, dashboards, index routing, and correlation |
| Change date remapper | Search windows, apparent latency, and time-based counts |
| Change status | Error filters, log-based metrics, and monitors/alerts |
| Change attribute name or type | Formulas, facets, measures, or dependent queries |
| Change pipeline filter | Which sources are or are not processed |
| Change index/exclusion | Searchability, retention, and usage |

Record the timestamp and scope of changes. If only part of the sources has switched formats, pipelines may need to support a transition period through explicit design.

Do not leave multiple competing rules unverified just because they share the appearance of "normalizing logs."

## 15. Scenario: Debug Logs Are Not Indexed

A lab source sends info, error, and debug logs. The organization is configured to ingest and process that source together, route into the lab index, and then apply an exclusion for debug per policy.

What can happen:

- The Agent sends successfully.
- The pipeline normalizes status and service.
- Info and error appear in the index set per configuration.
- Debug is not in that index's search set.
- Debug may still serve other paths if configured accordingly.

You should not conclude the Agent dropped debug just because index search lacks it. Nor should you claim debug was archived or turned into metrics without configuration evidence.

If you switch to dropping debug at the collector, the data path changes: debug no longer reaches downstream Datadog stages of that stream. The decision needs to be tied to cost goals and required evidence.

## 16. Sensitive Data Must Be Viewed Across the Entire Lifecycle

Logs may have multiple copies at the source, buffers, collectors, platform, and archives depending on the system. Masking a field in one pipeline does not automatically prove every copy before or outside that pipeline was handled.

Prefer not writing secrets in the first place. For data that must be processed, explicitly identify which step performs masking, which destinations still receive it, and associated access permissions.

Do not use index exclusion as the sole mechanism to "delete" sensitive data everywhere. It is an index policy, not a statement about the full data lifecycle.

In the lab, use identifiable synthetic values to test masking and routing. Do not send real secrets to test a rule.

## 17. Template Lifecycle Map for a Source

```text
Source / service / env:
Collector and sending path:
Pre-ingestion processing or dropping:
Site / organization:

Incoming metadata and payload:
Pipeline filter and order:
Processors and dependent fields:
Post-processing timestamp / status / service:
Sensitive attributes and processing steps:

First expected matching index:
Exclusion and retention:
Real-time path if used:
Archive if configured:
Log-based metrics if configured:

Fixtures and expected results:
Evidence of new record completing the path:
Limitations and data recoverability:
```

The template is an operational note, not an API schema. Do not put real secret values or full sensitive payloads into documentation.

## 18. Thought Exercise

A record with `level=ERROR` and `application=checkout-api` was sent by the collector. The project's pipeline filters by the new standard service, but service has not been remapped yet. A broad index at the top of the list captures all lab logs and excludes debug from the index. The user searches by today's date, while the date remapper uses an old timestamp in the payload.

Answer:

1. Which layers have evidence and which remain unclear?
2. Which unnormalized field does the pipeline filter depend on?
3. How can index order affect routing?
4. Why does a later index not receive by default a record excluded at an earlier index?
5. How can an old timestamp make search results empty?
6. What evidence is needed before saying the record is in the archive?
7. If you want to reduce ingest, how does changing at the source differ from index exclusion?
8. How would you use a new probe to test the live path?

An answer meets requirements when it separates ingestion, transformation, routing, and querying, without treating every unsearchable record as uningested.

## 19. Self-Check

1. How does ingestion differ from indexing in purpose and evidence?
2. How does a pipeline differ from a processor?
3. Why can the order of parsing and remapping determine the outcome?
4. Do custom fields `level` or `application` automatically become status or service?
5. Across which data paths does dropping at the collector differ from excluding from an index?
6. Why is an archive not by default a raw backup of every source?
7. Does changing configuration today automatically fix historical data?
8. Which stages of the live path does a processor preview not prove?
9. What dependencies must be checked when changing service, status, or timestamp?

Answer using a concrete record and the final confirmed stage. A clear lifecycle map helps you find the right data, explain retention policies, and adjust log processing to real operational needs.

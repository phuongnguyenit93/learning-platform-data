# Rehydrating data and using historical views

An incident may be discovered after logs are no longer in the frequent search set. If those records were properly archived and remain available, Datadog's supported rehydration workflow can bring a dataset back into analysis scope.

A historical view is the context for working with historical data restored via product capabilities. What must be controlled is which archive is read, which time range is selected, which conditions filter records, and how long the view remains available.

Rehydration does not recreate application events, does not restore content dropped before archiving, and does not automatically reopen every log ever generated. This lesson guides a workflow with clear scope, evidence, and limits.

## 1. Distinguish three ways of using older data

| Method | Data source | What to understand |
| --- | --- | --- |
| Query still-available data | Dataset/index or data tier currently queryable | Does not necessarily require rehydration |
| Rehydrate from archive | Valid archived data still retained | Requires selection and restoration per supported mechanism |
| Re-read/re-send from original source | Files, cloud streams, or source systems | A different processing path from archive rehydration |

Flex Logs or another queryable tier should not be equated with an archive. If data is already queryable via that tier, use the corresponding capability rather than assuming restoration from object storage is required.

A raw log file from the cloud is also not automatically a compatible Datadog Archive. The rehydration workflow requires the right source/schema supported by the system.

## 2. Model from archive to historical view

```mermaid
flowchart LR
    A[Archive still holding valid data] --> S[Select source, time, and conditions]
    S --> J[Read/scan and restore workflow]
    J --> H[Created historical view or query scope]
    H --> Q[Query and investigate historical data]
    Q --> R[Results, limits, and view lifecycle]
```

Each arrow requires conditions:

- The archive must contain the right records.
- The processing identity must be able to read the data.
- The configuration/workflow must be supported.
- The restoration job must complete to a usable degree.
- Queries must select the right view, time range, and historical schema.

Successfully creating a restore request does not mean data is already ready for analysis.

## 3. When should you rehydrate?

Situations that may fit:

- Investigating a request or error group outside the currently queryable data window.
- Gathering supplementary evidence for an older incident when the archive still covers the right scope.
- Comparing a past period against a deployment change discovered later.
- Verifying the archive write/read path using a small lab dataset.

Before starting, confirm the data is not already available in another dataset. Restoring an entire large span when only one service is needed can generate unnecessary work and usage.

### Write the question before the scope

A clear request:

```text
Need to read production checkout logs around a specific
deployment to investigate timeouts and retries.
```

A request like “bring back all logs from last month to look around” does not help define scope or completion criteria.

## 4. Input prerequisites

### 4.1. The archive has the right data

Know which logs the archive filter previously selected. If success logs were excluded before archiving, rehydration cannot reconstruct success context from that source.

If a field was scrubbed before archive write, do not expect to restore the original value. If logs were dropped by the Agent before intake, the downstream archive has no copy via that path.

### 4.2. The data still exists

Check storage lifecycles, object scopes, and related storage changes. Data already deleted or inaccessible does not return just because the archive configuration still has a name in Datadog.

Storage classes may have their own read conditions or latency. Check actual status per provider and active configuration.

### 4.3. Permissions and protection mechanisms

Archive write permission does not equal read permission for restoration. You may need list/read permissions on the proper scope, decryption-related permissions, and permission to use the historical view feature.

The identity initiating the request and the system identity reading the archive can be two different principals. When errors occur, identify the failing principal and action rather than widening all permissions.

### 4.4. Product and account capabilities

Confirm that archives, the rehydration workflow, view availability durations, and required query operations are supported in your account. Do not treat examples from another environment as assumptions about your own limits or options.

## 5. Choose the right archive

An organization can have multiple archives by environment, cloud account, source, or transition period.

Record:

| Item | Content |
| --- | --- |
| Archive | Identifier of the configuration in use |
| Historical source | Service/source/env and resource scope |
| Destination | Bucket/container/prefix or corresponding scope |
| Effective period | Period during which that archive received data |
| Past filter | Which log groups were selected into the archive |
| Owner | Team managing configuration and storage |
| Overlap | Does another archive also store the same event set? |

After a routing change, before-and-after data can reside in different archives. A new archive active today does not automatically contain the old archive's history.

### Avoid duplicate restoration

If two archives hold the same logs, selecting both can create duplicates in the analysis set depending on the workflow. Know the overlap rather than assuming the system automatically deduplicates by message.

## 6. Choose the time window

### 6.1. Start from an evidenced timestamp

Use incident time, deployment, trace, or related event markers. Add enough before/after context to explain progression and possible delays.

Do not pick a whole month simply because exact seconds are unknown. You can start with a reasonable range and expand when the question demands it.

### 6.2. Distinguish event time from archive write time

A log occurring at 10:00 but forwarded late may land in a later object. Object names or object creation times are not always a direct way to select exact event time.

Use the tool's time selection mechanism and understand which timestamp it applies. Verify the scanned/restored range, especially when backlogs or source clock skew exist.

### 6.3. Timezone must be stated explicitly

Record timestamps in UTC or with an explicit offset so others can reproduce them. A different display timezone does not mean the data is wrong; however, timestamps parsed incorrectly from the start can still persist in the archive.

Rehydration does not automatically fix all historical timing errors. If reprocessing is needed, determine the actual tools and semantics of the workflow.

## 7. Choose a sufficiently focused restore query

An illustrative scope:

```text
service:checkout-api env:prod
```

If an attribute is present in archived data and supported by queries, narrow further by route, request ID, or event:

```text
service:checkout-api env:prod @request_id:"incident-demo-001"
```

Values are examples. Use the actual historical schema, not only the schema running today.

### 7.1. Do not filter out context too early

Restoring only `status:error` can lose success logs, retries, or state transitions needed to understand the request's final outcome.

Scope according to the question. Looking up a specific request may require every related log of that request, not only error-level entries.

### 7.2. A narrow filter does not guarantee proportional scan reduction

Depending on how archive data is organized and how the tool operates, the system may still need to read/scan a substantial amount of data to find a small matching subset.

Do not estimate solely from the final desired log count. Check scope details, estimates, and actual usage where provided.

### 7.3. Old service names can differ from today's

A renamed service or changed pipeline mapping can cause current queries to miss older data. Review change catalogs and archive examples when authorized, keeping evidence of names used during the investigation period.

Do not rewrite history in your interpretation just to make everything match current names.

## 8. Initialize the historical view

Per supported UI/API capabilities, the workflow typically specifies archive, time range, conditions, and the scope of data created for querying.

Name it purposefully, such as:

```text
checkout-timeout-investigation-<period>
```

Do not put sensitive information or keys into the view name. The name should convey the topic and timeframe without opening every configuration.

Record:

- Responsible person/team.
- Investigation question.
- Source, time range, and query.
- Availability duration/lifecycle selected per actual capabilities.
- Criteria to know the job has sufficient data.
- Required access permissions.

Do not promise a historical view lasts indefinitely. The view's lifecycle and archive object lifecycles must be managed separately.

## 9. Monitor the restoration job

A workflow can pass through queued, reading/scanning, processing, and ready/failed stages per statuses provided by the product.

### 9.1. Request created differs from data ready

Do not run an empty query immediately after initialization and conclude the archive has no logs. Check job status and errors first.

If data arrives progressively or in parts, know when the set is sufficient for the question and when results are only partial.

### 9.2. Classify errors by stage

| Error group | What to check |
| --- | --- |
| Wrong source/scope selected | Archive, effective period, and filter |
| Cannot read objects | Permissions, remaining data existence, access path |
| Cannot decrypt | Key mechanism and related permissions |
| Incompatible format/configuration | Archive schema, tool capabilities, and source changes |
| Resource or job limits | Account capabilities/quotas/configurations |
| View ready but query empty | Dataset, time range, query, schema, and read permissions |

Do not create multiple duplicate jobs simply because one job has not finished yet. That can increase data/work without fixing the cause.

### 9.3. Record the completed scope

Results may cover only part of the range if errors or limits occurred. Reports must state which data has evidence rather than generically claiming “fully restored.”

## 10. Query the right historical view

Once data is ready:

1. Select the target historical view/dataset in the corresponding query interface.
2. Select a window containing the historical event time.
3. Start with the query used for restoration or an equivalent scope.
4. Open a representative log and verify source/timestamp.
5. Then add filters or groupings per the investigation question.

A view containing old data does not mean it will appear in today's “Last 15 minutes” window. Restoration time should not be confused with event time.

### Checks to perform

| Attribute | What to confirm |
| --- | --- |
| Service/env | Matches historical scope |
| Timestamp | Reflects stored source time |
| Event/request ID | Matches target identifier |
| Metadata | Host/container/version of that period, if present |
| Content | Not interpreted as new schema when data differs |
| Scope | Does the restored set carry enough context for the question? |

Usability of the view in monitors, dashboards, or APIs must be verified separately. Being queryable in one UI view does not guarantee every other object reads it the same way.

## 11. Interpret results within the restored set's limits

### 11.1. Counts are not automatically total historical traffic

If only checkout error logs were restored, that count lacks the denominator of all requests. One request can emit multiple logs, and some logs may never have entered the archive.

Do not use a selectively restored set to compute system-wide error rates without an appropriate population.

### 11.2. Past sampling or exclusions remain limitations

Rehydration does not recover records dropped before archive writes. Data selection active at that time is part of the conclusion.

### 11.3. Scrubbed information does not return automatically

If the archive holds placeholders instead of tokens or truncated content, restored data reflects that version. Do not assume archives are always raw pre-processing copies.

### 11.4. Other signals have different retention

Metrics, traces, and logs may not retain the same granularity for older periods. A trace ID inside a log does not guarantee the trace itself is still kept.

State available evidence and gaps clearly. Do not turn an unopenable link into a conclusion that the event never happened.

## 12. Example: investigating an old deployment

Suppose a team detects anomalies in checkout around a deployment past the frequent search window.

### Preparation

Identify deploy time, service/env, effective archive, and historical query. Pick a range covering before and after deploy suited to the hypothesis.

### Restoration

Initiate a clearly named/owned job, tracking permissions, read scope, and status. If pulling errors only, note immediately that the set cannot measure total traffic or completion rates.

### Analysis

In the historical view, inspect representative logs for timeouts and retries. Group by version or dependency when those fields exist in older data.

Cross-check against remaining available metrics/events. A message change may reflect changed logging rather than automatically proving a new failure.

### Conclusion

Document observations with scope: “Within archived and restored logs for this service/environment, timeout messages appear around the deploy timestamp; trace data from that period is no longer available, so internal mechanics are not fully confirmed.”

A clearly bounded conclusion is more valuable than a confident claim extending beyond the data.

## 13. Test the archive–rehydrate path with lab data

You can generate a new fixture in an authorized environment, verify it was archived, and test restoring a small scope per product capabilities. You do not need to wait weeks to test basic mechanics.

Conceptual fixture:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "rehydration_probe",
  "sequence": 1,
  "message": "Synthetic archive and restore test"
}
```

Workflow:

1. Source generates a valid timestamp and new record.
2. Confirm the record entered the archive with appropriate evidence.
3. Choose the fixture's archive, time range, and query.
4. Initialize a small view/job in an authorized scope.
5. Monitor until queryable status.
6. Find the fixture in the right view and event time.
7. Compare key fields against archived data.
8. Record lifecycle and how the view is closed out per policy.

If the record still exists in the frequent dataset, query only the historical view during comparison so copies across two scopes are not double-counted.

## 14. Usage and cost of restoration

A workflow can involve read/scanned volume, data brought into the view, retention duration, and storage/cloud operations. Specific accounting depends on account and services.

Purposeful controls:

- Start from a clear range and question.
- Select the right archive, avoiding unintended overlapping scopes.
- Use a query with enough context without useless breadth.
- Review estimates/status/usage when provided.
- Keep the view only as long as needed for the work per supported capabilities.
- Do not recreate the same job repeatedly to fix unclassified errors.

Few final matching logs do not guarantee few bytes were scanned. Read the tool's actual units and scope.

## 15. Lifecycles of historical views and archives

Upon finishing an investigation, record results, queries, and limits before the view expires. Data in the view has a separate lifecycle from archive objects.

Closing a view should not be taken as deleting all source objects; archive deletion/lifecycle also does not automatically mean closing a query set. Each operation must be interpreted within the system's actual scope.

If restoration is needed again later, the archive, permissions, and processing capabilities must still hold. A report merely stating “rehydration worked last time” does not replace managing these conditions.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Choosing current archive for pre-migration period | Target set is missing | Document effective periods and historical sources |
| Using today's service/schema names for old logs | Query matches nothing | Check metadata changes and historical examples |
| Treating job creation as ready | Empty or incomplete query | Monitor status and completion scope |
| Searching by restoration time | Misses old event time | Select the right historical window |
| Restoring everything before asking questions | Unnecessary large job | Scope to the decision being supported |
| Using error-only set for overall traffic rates | Wrong denominator | Document population and supplementary sources |
| Assuming archives are always complete/raw | Conclusions exceed data | Inspect filters, pipelines, and archive lifecycle |
| Running duplicate jobs on error | Increases work and duplicates | Classify errors and track one clear scope |
| Never testing read-back permissions | Can store but cannot investigate | Test write–read path with small fixtures |

## 17. Lab exercise: scoped rehydration

In an authorized environment, or by design if lacking execution permissions:

1. Write the historical question and sufficiency criteria.
2. Identify archive, source scope, and effective period.
3. Verify remaining data, read/decrypt permissions, and product capabilities.
4. Select range and query, stating what is intentionally excluded.
5. Describe or initialize a named, owned job/view.
6. Monitor status, errors, and completed portion.
7. Query the right view, event time, and historical schema.
8. Cross-check one record and the limits of the restored set.
9. Document usage management and view lifecycle.
10. Write an evidence-based conclusion without treating the chosen subset as every log that ever existed.

This lesson is complete when you can bring a purposeful archive subset into analysis and explain what it covers. Rehydration and historical views help reopen historical evidence in Datadog when the archive path is prepared, though reliability still depends on scope, permissions, schema, and completeness of stored data.
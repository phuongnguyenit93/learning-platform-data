# Searching data directly with Archive Search when available

When an event falls outside an index's retention period, repeating the same query in Log Explorer may no longer return data. If the logs were saved to an archive, evidence may still exist for investigation.

**Archive Search** lets you search logs directly in an archive without rehydrating first. In this lesson, you learn how to select the right archive, bound the scan scope, validate queries, and interpret results carefully. [Archive Search Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/)

The phrase “when available” is an important practical condition: you must check feature availability in your organization, user permissions, archive configuration, and readability from storage. Seeing a menu item does not prove the needed data was stored or is readable.

The archive names, IDs, timestamps, and events below are examples for a lab environment. This lesson does not execute an actual scan on a Datadog account.

## 1. Choose the right way to access historical data

| Need | Suitable starting point |
|---|---|
| Logs are still within a queryable index | Log Explorer |
| Find a few older events by request, order, or trace ID | Archive Search in Search mode |
| Need deep analytics or to use historical logs across the platform | Consider Search & Rehydration |
| No data has been archived yet | Check other storage sources and design retention for the future |

Archive Search has two usage modes: Search keeps temporary results on a dedicated page; Search & Rehydration brings matching results into longer retention for broader use within Datadog. Per current documentation, Search retains up to 100,000 logs for 24 hours. [Logs Archive Searches API Documentation](https://docs.datadoghq.com/api/latest/logs-archive-searches/)

This limit applies to temporary results, not a promise that the archive holds only 100,000 logs or that every matching log is displayed.

### An archive is where data was saved, not an unconditional recovery guarantee

A log missing from an index may be due to retention, exclusion, or quota. To find it via archive, that log must actually have been sent to archive storage and still reside there.

Distinguish three statements:

- “The organization has an archive.”
- “That archive receives the log type under investigation.”
- “Data from that exact time was written and remains readable.”

Only the third directly supports the current search.

Datadog allows archiving ingested logs—including non-indexed logs—to the organization's cloud storage. Archives have their own configurations and scopes. [Log Archives Documentation](https://docs.datadoghq.com/logs/log_configuration/archives/)

## 2. Check usage prerequisites layer by layer

Before writing a query, confirm these layers:

| Layer | What to confirm | Common mistake |
|---|---|---|
| Feature | Archive Search is available in the organization and current UI | Assuming every account has identical capabilities |
| Archive | Configured, right source, and right time period | Picking an archive with a similar name but different scope |
| Storage | Objects still exist and are in a supported storage class | Data was moved by lifecycle to a class not directly readable |
| Datadog permissions | Allowed to run this search type and read the target archive | Having index read permission and assuming archive read permission |
| Cloud permissions | Datadog can read the corresponding bucket or container | Checking only archive write permissions |
| Data | Has appropriate fields, tags, and timestamps | Using today's schema to search older logs |

Issues in these layers are not fixed by infinitely widening the time range.

### Search execution permissions and archive read permissions

Per RBAC documentation:

- `logs_archive_search` permits Search mode.
- `logs_write_historical_view` permits both Search and Search & Rehydration.
- Users also need `logs_read_archives` on each archive they want to search.

Feature action permissions and per-archive permissions must be checked together. [Logs RBAC Permissions Documentation](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/#logs_archive_search)

Example:

| User | Feature permission | `lab-apps` archive permission | Expected capability |
|---|---|---|---|
| A | Search | Yes | Can run Search on that archive |
| B | Search | No | Insufficient permission for that archive |
| C | Search & Rehydration | Yes | Can use both modes per configuration |
| D | Normal index read | Unconfirmed | Cannot infer Archive Search permission |

Restriction queries and data access limits still apply when reading results. Two users may not see the same set of records because of different access scopes. [Archive Search Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/#permissions)

### Cloud read permissions are a separate check path

For cloud archives, Datadog needs valid credentials and read permissions. Documentation details options such as IAM roles for S3, Microsoft Entra ID for Azure, and service accounts for Google Cloud Storage. [Rehydrating from Archives Documentation](https://docs.datadoghq.com/logs/log_configuration/rehydrating/#permissions-and-authentication)

Operators should verify the organization-managed configuration rather than changing a bucket to public or using a different key set just to test a query.

## 3. Check storage class before calling data “ready”

Archive Search depends on reading objects from the active storage class. Some storage options require processing before reading; the word “archive” in a cloud product does not automatically prove direct queryability.

For example, per Datadog documentation, S3 Glacier Instant Retrieval is supported, but do not generalize that to every class with “Glacier” in its name. Azure also has corresponding access tier limits. Check the support matrix for your exact provider and configuration. [Log Archives Storage Class Documentation](https://docs.datadoghq.com/logs/log_configuration/archives/#storage-class)

A practical checklist should ask:

```text
Do objects for the target date still exist?
Which class did lifecycle transition them into?
Can Datadog's identity list and read them?
If custom encryption exists, is the related access config still active?
Does Archive Search support the active class?
```

Do not draw a “no logs exist” conclusion from a storage read error.

If storage class changes or object restoration are needed first, that is a separate storage operational task with its own time and cost to evaluate. Continue the search only after the data is readable.

## 4. Define the investigation question before scanning

Sample scenario:

> On 2026-10-20, a checkout operation in the lab failed and was retried. Need to find logs related to order `ORD-LAB-2048` around 09:12 Vietnam time.

Assumptions:

- Application logs were sent to the `lab-apps` archive.
- This archive holds data from both `shop-api` and `payment-worker`.
- The target time is outside normal index retention.
- `env` is stored as a tag.
- Order ID is stored in the `order_id` attribute.
- Assumptions will be verified via log samples, not taken for granted.

Initial search parameters:

```text
Archive: lab-apps
Date: 2026-10-20
Expected local time: around 09:12, UTC+07:00
Initial UTC window: 02:00 to 02:30
Starting service: shop-api
Identifier: ORD-LAB-2048
Goal: reconstruct steps related to one checkout attempt
```

Local time must be converted accurately to the time used in queries. In this example, 09:12 at UTC+07:00 corresponds to 02:12 UTC on the same day.

### Start from a justified scope

Do not immediately choose “all archives for one year” when you already know the service, date, and ID.

A reasonable search progression:

1. The application archive likely to hold the event.
2. A 30-minute window around the reported time.
3. One service and one identifier.
4. Once context appears, widen services or time based on evidence.

If the exact time is unknown, record the uncertainty level. Secondary clues such as deployment time, business events, or tickets can help narrow before scanning.

## 5. Write queries matching the schema stored in the archive

Initial query:

```text
env:lab service:shop-api @order_id:"ORD-LAB-2048"
```

In log search syntax, normal attributes use the `@` prefix; reserved attributes like `service`, `status`, and `trace_id` do not. Use straight double quotes for quoted values. [Log Search Syntax Documentation](https://docs.datadoghq.com/logs/explorer/search_syntax/)

For structured IDs, targeting the exact field is usually clearer than searching for an ambiguous word across the entire message.

### Sample log to verify

```json
{
  "timestamp": "2026-10-20T02:12:01Z",
  "service": "shop-api",
  "env": "lab",
  "order_id": "ORD-LAB-2048",
  "request_id": "lab-checkout-r17",
  "event": {
    "name": "checkout_failed"
  },
  "status": "error",
  "message": "Checkout failed after dependency timeout"
}
```

Verify that records stored in the archive actually use the corresponding structure. If older logs used:

```json
{
  "order": {
    "id": "ORD-LAB-2048"
  }
}
```

then the condition to check is:

```text
@order.id:"ORD-LAB-2048"
```

These are two different paths. The fact that today's pipeline normalizes field names does not prove historical objects have the new field.

### Do not add error filters too early

If you only search:

```text
env:lab service:shop-api @order_id:"ORD-LAB-2048" status:error
```

you can miss start, retry, and completion steps. That query fits reading errors; it does not fit reconstructing an order's full event sequence.

Start with the identifier and needed scope. Once you understand the steps, add `status` or event name to answer specific questions.

## 6. Use Query Preview to inspect structure

Query Preview provides a sample of logs before running a full scan, helping verify syntax and data structure. [Datadog Archive Search Usage Example](https://www.datadoghq.com/blog/reduce-cdn-log-costs-with-searchable-archives/)

Per current documentation, preview samples up to 1,000 logs; that sample may not contain events matching the query. [Archive Search Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/#query-preview)

Therefore:

```text
Preview does not show the target order
≠
Archive does not contain that order
```

Appropriate uses for preview:

- Check whether timestamps have the expected format.
- See where `order_id` resides.
- Confirm whether `service` matches its historical name.
- Check whether `env` is a tag or an attribute.
- Spot a renamed field.
- Detect selecting the wrong archive or time period.

Conclusions not to draw yet:

- Exactly how many error events occurred over the entire period.
- Absence of a specific order or request.
- That all logs share the same schema.
- That rare fields were definitely not stored.

### Example adjustment after preview

Suppose preview reveals environment is stored in the `deployment.environment` attribute and there is no `env` tag.

The test query should change to match actual data:

```text
@deployment.environment:lab service:shop-api
@order_id:"ORD-LAB-2048"
```

Do not keep both `env:lab` and the new attribute “just to be safe” when the old tag does not exist. That can cause the query to match nothing.

After each edit, document what was learned from the sample to avoid revisiting the same hypothesis in the next search.

## 7. Launch a Search with controlled scope

In the UI, go to **Logs > Archive Search > New Search**, choose archive, time range, query, and Search mode, then launch. Results stream progressively to a dedicated page while scanning. [Archive Search Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/#launching-a-search)

An exercise configuration:

```text
Name: lab-order-2048-oct20
Archive: lab-apps
From: 2026-10-20T02:00:00Z
To: 2026-10-20T02:30:00Z
Query: env:lab service:shop-api @order_id:"ORD-LAB-2048"
Mode: Search
```

Before running, cross-check the question against configuration:

| Item | Check |
|---|---|
| Archive | Does it contain `shop-api` on that date? |
| Time range | Converted accurately to UTC? |
| Query | Uses stored field names? |
| Mode | Only reading temporary events or bringing into platform for analytics? |
| Scan estimate | Fits archive limits and investigation needs? |
| Name | Clear enough for others to recognize the purpose? |

If the configuration has a scan limit, documentation requires estimating before running; when the estimate exceeds the limit, narrow the time range. [Maximum Scan Size Documentation](https://docs.datadoghq.com/logs/log_configuration/archives/#define-maximum-scan-size)

### Monitor status, not only visible row count

During a search, appearing results are evidence of the portion of data already processed. Having no matching lines at a given moment does not mean the entire scan will yield no results.

Before describing a search as complete, check:

- Is the scan still running or finished?
- Are there read errors or limit statuses?
- Was it canceled?
- Was the temporary result limit reached?
- What scope was actually covered?

These points must accompany the displayed line count when reporting.

## 8. Reconstruct the event sequence from results

Suppose the first search returns five `shop-api` events:

| UTC | Service | Event | Request |
|---|---|---|---|
| 02:11:58 | shop-api | order_started | r17 |
| 02:12:00 | shop-api | payment_call_started | r17 |
| 02:12:01 | shop-api | checkout_failed | r17 |
| 02:12:10 | shop-api | checkout_retried | r18 |
| 02:12:12 | shop-api | checkout_completed | r18 |

This is hypothetical exercise data, not results run in Datadog.

What can be recorded:

- One service attempt failed before a retry.
- Request ID changed from r17 to r18.
- Order ID still links both attempts.
- The timeframe to inspect centers on a few seconds around 02:12.

What cannot yet be concluded:

- Which dependency actually failed.
- Whether duplicate processing occurred on the dependency side.
- Whether the error came from network, timeout configuration, or an external service.
- That every step was completely logged.

### Expand based on evidence

Because the assumed archive holds both `payment-worker` and `shop-api`, you can drop the service filter while keeping order and time:

```text
env:lab @order_id:"ORD-LAB-2048"
```

Suppose two more events are found:

| UTC | Service | Event | Relation |
|---|---|---|---|
| 02:12:01 | payment-worker | gateway_timeout | Attempt r17 |
| 02:12:11 | payment-worker | payment_captured | Attempt r18 |

Seven events yield a clearer hypothesis about timeout and retry. However, the `gateway_timeout` message remains an observation by the logging component, not automatically the root cause.

If `payment-worker` does not belong to the selected archive, dropping the service filter will not find it either. In that case, identify the other archive and run an appropriately scoped search there.

### Search by trace or request

Once you have the actual ID, use it to read related context:

```text
env:lab @request_id:"lab-checkout-r17"
```

Or with a normalized trace ID:

```text
trace_id:1234567890123456789
```

Keep the observed ID format intact; do not truncate, change number type, or convert representation just to match an example. Finding a log containing a trace ID also does not guarantee the corresponding trace still remains within retention to open.

## 9. Distinguish filtering results from scanning more data

After a search, narrowing rows on the results page helps read what was already found. When the question expands to data outside the initial scope, determine whether another scan must be run.

Example:

```text
First run:
shop-api, 02:00–02:30, order ORD-LAB-2048
```

If you now need:

```text
all services, 01:00–04:00, same order
```

that is a broader input scope. Do not treat removing a filter on the old results set as proof that the new portion was scanned.

A tracking log to avoid confusion:

| Run | Archive | Time | Original query | Goal |
|---|---|---|---|---|
| A | lab-apps | 02:00–02:30 | service + order | Confirm checkout sequence |
| B | lab-apps | 02:00–02:30 | order | See related services |
| C | lab-apps | 01:00–04:00 | order | Check earlier or later steps |

You do not necessarily need to run all three. Only widen when existing information has not answered the question and there is reason to believe the new scope contains evidence.

## 10. Understand analytical limitations of Search mode

Search results live on a dedicated page without full aggregation, visualization, and querying across other areas like dashboards or Log Explorer. When those capabilities are needed, consider rehydrating results. [Archive Search Limitations Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/#limitations)

Thus, the following two tasks differ:

| Task | Approach |
|---|---|
| Read seven logs to build an order's event timeline | Search is usually sufficient for the question |
| Compute latency distribution across millions of historical events | Needs a different analysis step, possibly rehydration |
| Build a dashboard comparing groups from searched data | Consider Search & Rehydration |
| Check an ID in a narrow window | Start with Search |

Do not extrapolate “this order had two error logs” into “the whole service had two errors that day.” The search selected a single order and a narrow window.

### Temporary results are not the entire analytical population

Suppose the results page retained 100,000 logs. That number alone does not prove only 100,000 matching logs exist in the archive.

Before using any total in a report, clarify:

- Is that displayed records, temporarily retained records, or another metric?
- Did the scan complete?
- Did any limits take effect?
- Did access permissions narrow what is visible?
- Did the query select a subset by service, ID, or event type?

These questions matter more than exporting a table of numbers.

## 11. Optimize scans via time range and archive structure

Returned log count and scanned data volume are two different quantities.

A query returning three logs may still have to read many files if data lacks structure to skip irrelevant portions. Do not promise that adding an ID condition will always reduce scanned bytes in proportion to returned lines.

Useful steps:

1. Determine the narrowest justified time window.
2. Select the archive containing the right sources.
3. Use service or environment if they help narrow scope.
4. Use specific IDs to locate relevant events.
5. Inspect scan estimates and actual scan metrics.
6. Widen step-by-step as needed.

### Partitions and Lookups

Archives can configure Partition Attributes to support filtering by low-cardinality dimensions such as `service` or `env`, and Lookup Attributes for high-cardinality identifiers like `trace_id`. These configurations help avoid reading irrelevant data portions. [Archive Configuration Documentation](https://docs.datadoghq.com/logs/log_configuration/archives/#archive-partition-attribute)

Design examples, not mandatory configurations:

| Type | Field to consider | Question served |
|---|---|---|
| Partition | `service` | Inspect only one service |
| Partition | `env` | Inspect only the environment under investigation |
| Lookup | `trace_id` | Find a specific trace |
| Lookup | `order_id` | Find a high-cardinality business identifier |

Usefulness depends on how data lookups are organized. If most questions start with a request ID, evaluate structures supporting that identifier rather than relying only on partitioning by status.

Acceleration mechanisms are applied at archive write time, so they do not retroactively speed up old data stored before the corresponding configuration. [Archive Search Optimization Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/#search-performance-and-optimization)

### Estimation exercise independent of pricing

Suppose one day's data has 240 GB to inspect, evenly distributed by hour in an idealized example:

```text
One hour ≈ 240 / 24 = 10 GB
Thirty minutes ≈ 5 GB
```

This is only an illustrative model. Actual files, load distribution, and data skipping can make scanned volume differ.

If every expansion re-runs the entire day, total scanned bytes across multiple attempts can exceed a deliberate search plan.

Archive Search is billed by scanned data; in real environments also consider cloud provider storage and data transfer fees. Do not assume temporary result storage with no index fee means a search is completely free. [Logs Archive Searches API Documentation](https://docs.datadoghq.com/api/latest/logs-archive-searches/), [Archive Search Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/#search-performance-and-optimization)

## 12. When to switch to Search & Rehydration?

Search fits when you need to read an event set and resolve a question while results remain available.

Consider Search & Rehydration when:

- Data is needed longer than the temporary retention window.
- More results are needed than Search limits allow.
- Logs must be used in Log Explorer, dashboards, or notebooks.
- Aggregations or deeper analysis are needed.
- Multiple people must work on the same historical dataset.

Rehydration brings archive data back into a queryable and analyzable form in Datadog according to the chosen query, time range, and retention. [Rehydrating from Archives Documentation](https://docs.datadoghq.com/logs/log_configuration/rehydrating/)

Before switching, determine:

```text
Which exact subset needs to be kept?
For how long?
Are all services needed or only specific sources?
What is the expected volume?
Who is permitted to read?
Are there any rehydration limits?
Who is responsible for using and closing out the work?
```

Do not rehydrate a month of data just to build a timeline for one order over a few minutes.

### Prepare before temporary results expire

If an investigation must continue longer, plan data retention early. A link to Search results is not a long-term evidence storage method.

Investigation records should preserve the query, time range, archive, and confirmed conclusions per the organization's documentation workflow. If further analysis in Datadog is needed, use an appropriate retention mode rather than expecting the temporary results page to last forever.

## 13. Interpret empty results, errors, and stopped scans accurately

| Situation | Cannot conclude | Check next |
|---|---|---|
| Preview misses the ID | ID does not exist in archive | Is the sample relevant enough, is the schema right |
| Search returns no rows while running | No results exist | Progress, scope, and error status |
| Search finishes empty | Application never emitted the event | Permissions, archive, schema, time, and storage path |
| Cannot read archive | Archive has no logs | Cloud identity, read permissions, storage class |
| Only partial logs for the order | Remaining steps did not occur | Other service, other archive, ID changed, or log not written |
| Hit limit | Retrieved all matching data | Limit type, scope to split, and retention mode |
| Results cannot be reopened much later | Archive data is lost | Temporary result expiration and re-searchability |
| Current query does not match old logs | Old service was inactive | Historical changes to field names, tags, and services |

Running Search jobs can be canceled; already retrieved logs are still retained per its result mechanism. Stopping early does not turn those partial results into a complete survey of the archive. [Manage Archive Search Documentation](https://docs.datadoghq.com/logs/explorer/archive_search/#manage-searches)

If you notice the wrong archive or timezone, stop to fix the scope rather than waiting for a scan that cannot answer the question.

### How to phrase a negative conclusion

Instead of:

> No checkout errors occurred that day.

Write within the verified scope:

> In the completed search on archive `lab-apps`, from 02:00 to 02:30 UTC, using the query for order `ORD-LAB-2048` and current access scope, no `checkout_failed` event was found.

The second phrasing lets readers evaluate the evidence and know what must change when re-checking.

## 14. Lab exercise and handoff template

### Controlled practice

Use a working lab archive and a test identifier verifiable from the emitting source. Production data is not needed to learn the workflow.

1. Confirm the archive has data from the test run.
2. Record timestamp, service, and ID from the test source.
3. Choose a narrow range with explicit timezone.
4. Inspect preview to verify schema.
5. Run Search and wait for the appropriate completion status.
6. Read relevant logs and build the timeline.
7. Expand one dimension based on evidence if needed.
8. Document data limitations.
9. Decide whether rehydration is needed to continue work.

Sample handoff document:

```text
Question:
How did checkout for order ORD-LAB-2048 proceed?

Archive:
lab-apps

Time range:
2026-10-20T02:00:00Z to 2026-10-20T02:30:00Z

Query:
env:lab @order_id:"ORD-LAB-2048"

Mode:
Search

Status:
Record completion status, errors, or actual limits

Observations:
List read events, services, timestamps, and related IDs

Interpretation:
Hypothesis supported by the events

Limitations:
Selected archive, access scope, result limits, and unverified portions

Next steps:
Sources to cross-check or rationale for rehydration
```

### Exercise A — fix the time range

The incident reporter states 09:12 Vietnam time, but the search selects 09:00–09:30 UTC. Why is an empty result meaningless?

The selected range is shifted seven hours from the initial assumption. Confirm the timezone and convert to the corresponding UTC window before evaluating whether the event is present.

### Exercise B — preview and rare events

Preview shows many `shop-api` logs but not the target order. Should you stop and conclude the order was not archived?

No. Preview is a sample for verification and may omit rare events. Confirm query, scope, and structure before deciding on an appropriate scan.

### Exercise C — historical dashboard needed

You found the needed logs with Search and want to create a latency timeseries by route from that set. What needs to change?

Search mode does not provide full aggregations or platform-wide use of results. Consider rehydrating the exact dataset with appropriate retention, then build the corresponding analysis.

### Self-check questions

1. How does Archive Search differ from index search in data source?
2. Why is “archive configured” insufficient to prove logs for a target date exist?
3. How do Search execution permissions differ from target archive read permissions?
4. How can a storage class render an archive not directly readable?
5. Is a preview missing the target log proof of absence?
6. Why distinguish the scan's original query from filters applied to already returned results?
7. How can returning three logs involve a large scan volume?
8. When do Partition Attributes or Lookup Attributes help?
9. When should you switch to Search & Rehydration?
10. What limitations must be stated when reporting an empty result?

You have mastered the topic when you can locate a historical event using a justified scope, verify archive readability conditions, and explain which portion of data the results represent.
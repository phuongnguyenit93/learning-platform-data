# Using Facets and Measures for Their Intended Purpose

Logs carry many attributes: service, route, status code, duration, response size, or operation identifiers. Not every numeric field should be averaged, and not every field appearing in a log needs to be turned into a prominent filter group.

In Datadog, facets help work with categorical dimensions; measures help analyze meaningful numeric quantities with appropriate types and units. Choosing correctly makes filtering, grouping, and aggregation easy to understand. Choosing poorly can produce a mathematically valid chart that fails to support operational decisions.

This lesson uses synthetic HTTP logs to explain the difference and how to verify data before creating analytical objects.

## 1. Which questions do facets and measures answer?

| Concept | Main question | Examples |
| --- | --- | --- |
| Facet | Which group or value does the record belong to? | Service, environment, route, outcome, status code |
| Measure | How large/small is the numeric quantity and how is it aggregated? | Duration, payload size, count of items processed |

A facet can be based on numeric values while being used categorically. HTTP statuses `200` and `503` are an example: grouping by code is meaningful, whereas averaging codes to `351.5` does not usefully describe request health.

A measure requires quantities with meaningful arithmetic. `duration_ms=1200` can be used to view average duration, max, or percentiles depending on supported analytics capabilities.

### 1.1. Three layers to keep separate

```text
Parsed attribute in the log
  → analytical metadata such as facet/measure
  → query, group by, and aggregation
```

Creating a facet does not automatically extract a field still sitting inside `message`. Creating a measure does not automatically turn string values into a numeric quantity with the right unit.

### 1.2. Not every search requires creating a new facet

Many parsed attributes can be searched using appropriate attribute syntax without creating a facet just so they exist. Specific filters, panels, or analytical operations may leverage facet/measure metadata depending on product capabilities.

Create analytical objects based on actual usage needs—do not create a facet for every field just because logs have many fields.

## 2. Illustrative dataset

Suppose there are four request-completion logs, strictly one record per request by contract:

| Record | Service | Route | HTTP status | Duration | Payload size |
| --- | --- | --- | --- | --- | --- |
| L1 | `checkout-api` | `/checkout` | 200 | 100 ms | 500 bytes |
| L2 | `checkout-api` | `/checkout` | 503 | 1,200 ms | 300 bytes |
| L3 | `inventory-api` | `/inventory` | 200 | 80 ms | 400 bytes |
| L4 | `checkout-api` | `/checkout` | 200 | 200 ms | 800 bytes |

A JSON log might look like:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "event_name": "http_request_completed",
  "http": {
    "route": "/checkout",
    "status_code": 503
  },
  "duration_ms": 1200,
  "payload_size_bytes": 300,
  "request_id": "lab-demo-002",
  "message": "Synthetic request completed"
}
```

This is synthetic data. The pipeline must parse the content and recognize `service`/`env` along with numeric types before analysis results match the table meaningfully.

### Assigning roles to fields

| Field | Suitable role in example | Reason |
| --- | --- | --- |
| `service` | Categorical dimension | Group by application |
| `env` | Categorical dimension | Separate lab/test/prod |
| `http.route` | Facet if used frequently | Compare endpoint types |
| `http.status_code` | Facet/categorical | Group HTTP outcomes |
| `duration_ms` | Measure | Has time unit and meaningful statistics |
| `payload_size_bytes` | Measure | Has size unit and can be summed per question |
| `request_id` | Detailed attribute for searching operations | Does not default to needing an overview facet for every ID |

## 3. Using facets to filter and group

### 3.1. Filtering a single value

With recognized fields, an example query:

```text
service:checkout-api env:lab
```

A custom/nested attribute can be filtered with the corresponding syntax:

```text
service:checkout-api env:lab @http.status_code:503
```

`service` and `env` in the example are appropriately recognized context; `http.status_code` is the active attribute. Check the actual field type rather than inferring from JSON formatting at the source.

### 3.2. Grouping by a single dimension

Grouping log counts by `service` in the dataset:

```text
checkout-api: 3 records
inventory-api: 1 record
```

Grouping by HTTP status:

```text
200: 3 records
503: 1 record
```

Facets help users select these groups in supported analytical views.

### 3.3. Multiple dimensions yield combinations that actually exist

Grouping by `service` and HTTP status gives:

| Service | Status | Log count |
| --- | --- | --- |
| `checkout-api` | 200 | 2 |
| `checkout-api` | 503 | 1 |
| `inventory-api` | 200 | 1 |

There is no inventory log with status 503 in the sample set. Distinguish having no matching records from a source emitting a status value of 0; logs are event records, not gauges.

### 3.4. Facets do not change the observation unit definition

Counts here equal request counts only because the contract states each completed request emits one selected log. If one request emits three error lines, counting those lines counts logs.

When you want request error rate, choose the appropriate event type or method. Faceting by status does not deduplicate requests.

## 4. Using measures to analyze numeric values

### 4.1. Duration

For the checkout logs in the table:

```text
Duration: 100, 1200, 200 ms
Average = (100 + 1200 + 200) / 3 = 500 ms
Max = 1200 ms
Min = 100 ms
```

Supported statistics, including percentiles when available, must be computed over the queried dataset. Do not assume this represents the distribution of all requests if the log source is filtered, sampled, or partially retained.

### 4.2. Size

Total payload across the three checkout logs is:

```text
500 + 300 + 800 = 1600 bytes
```

Summing is meaningful if each record represents a distinct payload per the contract. If the same payload is logged across multiple steps or records are duplicated, summing will double-count.

### 4.3. Not every operation is useful

- Average duration helps understand the mean of the observed selection.
- Sum duration is the total duration of recorded operations, not necessarily elapsed wall-clock system time because operations can run concurrently.
- Max payload is the largest size in the set, not total data volume.
- Average HTTP status is not an error rate with a clear denominator.

Choosing a measure does not mean all of its aggregations fit every question.

## 5. Data type is a prerequisite

### 5.1. Numeric differs from a string containing numbers

The representations:

```json
{"duration_ms": 1200}
```

and:

```json
{"duration_ms": "1200 ms"}
```

do not have the same type. The second field requires numeric parsing and unit assignment through an appropriate mechanism before numeric analysis.

A field accepting both numbers and strings like `unknown` makes the contract unstable. Do not replace missing/error values with `0` just to create a measure.

### 5.2. Booleans and identifiers

`true`/`false` describes state, not a quantity. An ID consisting of digits does not become a quantity to average either.

For example, `customer_ref="00123"` should preserve its identity per schema. Converting it to number `123` loses information and does not aid the analysis here.

### 5.3. Keep schemas consistent across sources

If two application versions use the same field with different types or units, a shared measure can mix incompatible data. Verify before changing schemas or onboarding a new source into the same pipeline.

## 6. Measure units

Measures can be declared with units according to product capabilities, such as time or size. Units make display and supported unit-aware operations unambiguous.

### 6.1. Declare the exact source unit

If the source sends `duration_ms=1200` and the measure is defined in milliseconds, a UI can display the equivalent `1.2 s` via supported formatting.

That differs from a source sending `1.2` seconds while the field remains declared as milliseconds. A unit label cannot fix a dataset that already mixes units.

### 6.2. Changing units requires checking data and queries

When switching from milliseconds to seconds at the source, plan for the field, pipeline, measure, and dependent objects. Older data may keep the same name while holding values under the prior convention.

Consider a new field when the representation meaning changes incompatibly. Record the cutover timestamp so historical readers do not mistake a 1000x drop for a performance improvement.

### 6.3. Searching by numeric thresholds

Once numeric typing and measure/filter capability are confirmed, an illustrative condition can be:

```text
service:checkout-api env:lab @duration_ms:>1000
```

It selects records whose duration exceeds the threshold in the example field's source unit. If the product supports unit-qualified threshold syntax, use matching metadata and verify values.

Do not assume every field named `duration` has the same unit or the same numeric filtering capability.

## 7. Filtering before aggregating changes the question

If a query selects:

```text
@duration_ms:>1000
```

and then takes average duration, the result is the average **among requests already slower than the threshold**, not the average across all requests.

Similarly, selecting status `503` and computing payload size only describes `503` records.

```mermaid
flowchart LR
    A[Queryable log set] --> F[Filter service, time, and conditions]
    F --> G[Group by facet]
    G --> M[Apply measure statistics]
    M --> R[Results for selected set]
```

When results differ from another dashboard, compare filters before concluding the measure is wrong. A diagnostic filter added earlier may still be active when returning to an overview.

## 8. Log count and measure sample count can differ

Suppose one more checkout completion log arrives but lacks `duration_ms`. Then:

```text
Checkout log count = 4
Valid duration observations = 3 under the corresponding analysis mechanism
```

Average duration from three valid values does not fully describe all four requests. Document coverage and handle missing data at the source/pipeline.

Cases to check:

| Situation | How to handle |
| --- | --- |
| Missing duration because unmeasured | Keep missingness explicit; do not fill with 0 |
| Value is a string violating schema | Parse/normalize or fix the source |
| Invalid negative value per contract | Flag data error |
| Logs are sampled | State the input set and representativeness limits |
| Duplicate records exist | Check source/forwarding and impact on sum/count |

Do not look only at a populated measure while ignoring logs that could not contribute to it.

## 9. Which dataset is being analyzed?

Measures in Explorer analyze data within the active query scope and access/retention limits. This is not automatically every log ever generated by the application.

Points to check:

- Was data filtered before intake?
- Does the retained/searchable set differ from the ingested set?
- Do selection/sampling policies affect which records remain visible?
- Is the query selecting the proper official timestamp?
- Do dataset/index or permissions restrict scope?
- Are there display/query limits to review?

A p95 calculated from logs that preferentially retain errors or slow requests should not be called all-traffic p95 without basis regarding the sample.

## 10. Comparing groups requires proper weighting

Using the table from earlier:

```text
Checkout average = 500 ms across 3 records
Inventory average = 80 ms across 1 record
```

The unweighted mean of the two group averages is 290 ms. The average across all records is:

```text
(100 + 1200 + 80 + 200) / 4 = 395 ms
```

These calculations answer two different questions: equal-weighted group mean versus observation-weighted mean.

Facets split groups; measures compute statistics. They do not turn an average of group averages into the overall average.

Percentiles also do not aggregate by averaging percentiles. To get statistics of the combined set, compute directly over the appropriate set and understand source structure and representativeness.

## 11. Cardinality and facet selection

A facet with many values is not always useless, but it can bloat result groups, make panels hard to read, and dilute analysis.

| Field | Common need |
| --- | --- |
| `service`/`env`/outcome | Stable categorization, broad use |
| Normalized route | Compare endpoint behavior |
| Bounded error categories | Summarize causes/conditions |
| Request ID | Find a specific operation |
| Free-form message | Read context, not a stable category |
| Full URL with unique IDs | Needs normalization if the goal is grouping routes |

Do not put every ID into an overview facet panel just because you can search by it. Consider users, frequency, and required analysis.

Log/facet cardinality should not be mechanically equated to custom metric counts. If you later generate metrics from logs using those fields as tags, metric tag combination count is a separate downstream decision to evaluate.

## 12. Creating a facet or measure with verification

### Step 1: inspect representative records

Open a recent log belonging to the right `service`/`env`. Check that the field is parsed, along with its exact full name, type, and actual values.

### Step 2: write down the question

Example:

```text
Route facet: want to break down counts/errors by endpoint type.
Measure duration_ms: want to compare numeric duration across selected requests.
```

### Step 3: choose type by meaning

HTTP codes are outcome categories despite looking numeric. Duration is a quantity. Request ID is a detailed identifier, not a measurement.

### Step 4: configure per UI capabilities

Choose the field path, display name, type, and appropriate unit when supported. Do not rename a source field just for a prettier display name if there is no schema need.

### Step 5: verify with known numbers

Using four synthetic logs, group counts by `service`/`status` and compute appropriate averages/sums. Cross-check one group by hand.

### Step 6: test missing data and variants

Add a missing or wrong-type field in lab and observe how it impacts counts and measure sample sizes. Document limits instead of forcing every row into a number.

### Step 7: document contract and dependent objects

If a field is used in dashboards or monitors, assign an owner for the schema, measure unit, and those queries.

## 13. Facets/measures do not replace permissions or data policies

Hiding a facet from a panel or picking a value does not restrict users from querying data outside that scope. Access control must be enforced through appropriate mechanisms.

Creating a facet/measure also does not recover a field never emitted or a log no longer in the queryable dataset. Distinguish analytics configuration from collection, parsing, and retention.

When sharing results, retain the query, time range, dataset/scope, and units. Do not export unrelated logs just to provide a small summary table.

## 14. Common mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Creating a facet hoping to parse `message` | Field remains unextracted | Fix source/pipeline first |
| Treating every numeric field as a measure | Meaningless avg/sum operations | Choose by data role |
| Averaging status codes | Fails to produce an error rate with a valid denominator | Group/count outcomes per contract |
| Mixing string and numeric durations | Missing measure samples or data errors | Keep schema and parsing consistent |
| Confusing units | Results off by a factor | Declare source unit and verify |
| Filtering slow requests then calling it overall average | Silent input set change | Name clearly and document filters |
| Calling log count request count | Retries/multi-line logs distort counts | Pick appropriate event unit |
| Filling missing duration with 0 | Artificially low average | Separate missingness from measured 0 |
| Unweighted average of group averages | Wrong overall comparison | Compute on the full set or weight properly |
| Making every ID an overview facet | Too many groups, hard to use | Choose per question; keep details for targeted search |

## 15. Hands-on exercise: choosing facets and measures

In a lab environment or authorized dataset:

1. Select six fields covering identity, outcome, and numeric quantities.
2. Classify which fields need a facet, a measure, or detailed search only.
3. Confirm the fields are parsed with the right types.
4. Create the analytical objects per product capabilities.
5. Group log counts by a facet.
6. Compute average/max or sum of a meaningful measure.
7. Cross-check results against a small known set.
8. Add or find a missing/wrong-type case and note its effect on sample count.
9. Explain the units and filter scope of the results.
10. Name one aggregation you should avoid even though arithmetic allows it.

This lesson is complete when you choose facets for categorization and measures for quantification per the source contract, and can explain the dataset being computed. This practice helps Datadog turn structured logs into clear analytics for system investigation and operations.
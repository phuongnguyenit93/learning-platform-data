# Identifying Usage Units for Each Enabled Product

Observability costs are not determined by a single general number such as "number of machines" or "amount of data". Within the same Datadog organization, one product may track hosts, while another measures bytes, record counts, sessions, test runs, or seats. A single product can also have multiple billing dimensions.

The first step in cost governance is to build an inventory: **which products are in use, which meters are used, and what unit each meter is counted in**. Without this inventory, comparing usage or forecasting from a single aggregate graph easily leads to incorrect conclusions.

This lesson explains how to identify units from the account, documentation, and applicable terms. The sample organizations, figures, and tables are learning scenarios; they do not describe a real account or a universally applicable price list.

## 1. Start from the product and billing dimension

A product is a user-recognizable group of capabilities, such as Log Management. A billing dimension is a specific measurement axis related to the usage or charges of that group.

Example:

```text
Log Management
├── Ingested Logs
├── Indexed Logs according to retention configuration
└── Other dimensions if used per plan

APM
├── APM hosts or corresponding resource model
├── Ingested span volume
└── Indexed spans
```

This is an illustrative model, not a claim that every organization has all of the lines above.

A line reading "Logs: 500" without a unit and scope is nearly unusable. It could mean 500 GB, 500 million indexed events, or another quantity.

A usable line needs to state:

```text
Product:
Billing dimension/meter:
Quantity:
Unit:
Period:
Scope:
View/source:
Applicable pricing model:
```

Do not merge multiple dimensions into a single quantity just because they appear under the same product tab.

## 2. Distinguish metric layers

| Layer | Question | Example |
| --- | --- | --- |
| Operational resources | What does the system currently have? | VM, pod, database, user |
| Raw usage | What did the meter record during the time window? | Hourly host count, ingested bytes |
| Aggregated usage | How are measurements combined? | Sum, average, high watermark |
| Billable usage | Which portion contributes to fee calculation? | After classification by the applicable model |
| Pricing block | How many units is the unit price listed per? | Per GB, per thousand sessions |
| Cost | Monetary amount per relevant terms and period | Estimated, projected, or finalized |

Do not substitute "pod count" for "billable infrastructure hosts" without a reconciliation rule. Do not substitute total users in the organization for a seats or active users meter that has its own definition.

A pricing block such as "per 1,000 sessions" also does not turn a session into a monetary unit. Keep the original quantity and conversion factor clear.

The path can be represented as:

```text
Resources and data
→ meter recording
→ aggregation by period/model
→ applying plan/commitment/allotment rules
→ fee calculation per terms
```

This lesson focuses on identifying the inputs and units along that path. An entire invoice cannot be inferred from a single count.

## 3. Determine "enabled" using multiple types of evidence

An item appearing in the menu is not sufficient proof of active billable usage. Conversely, no data showing on the current screen is not sufficient proof that all obligations for the product have ended.

Track status per product:

| Status | What to record |
| --- | --- |
| Collection configured with usage | Generated meters and owner |
| Configured but no usage visible yet | Window, latency, and causes to inspect |
| In trial | Trial status, end date, and related usage |
| Included in contract | Commitment/SKU and confirmation source |
| Collection paused | Portion of usage in the period and retained contents |
| Unclear | Verifier and specific question |

Do not use a single "enabled" checkmark to replace all of the statuses above.

Plan & Usage provides plan, usage, billing history, and trial information depending on account capabilities. Datadog documentation notes that trial usage may appear in the interface even though it is not charged during the trial period. [Plan & Usage](https://docs.datadoghq.com/account_management/plan_and_usage/).

Therefore, when seeing a new product in usage, check whether it belongs to paid usage, a trial, or another status before concluding that costs will increase accordingly.

You do not need to turn on a product yourself to find its units. Inventory work begins with existing sources and appropriate read permissions.

## 4. Use the right source for each question

| Question | Source to verify against |
| --- | --- |
| Which dimensions are currently accruing? | Account Bill Overview/Usage Details |
| What unit does the meter use? | Detail view, usage schema, and product documentation |
| Which model does the contract use? | Applicable subscription/order/contract |
| What is included? | Plan allotment and rules |
| What are the unit price/commitment? | Account terms and corresponding period |
| What is the finalized period amount? | Appropriate billing/invoice records |
| Who generates the usage? | Supported breakdown and attribution |

Subscription Details provides quantity, contract price, and on-demand price information for committed products as supported by the account. [Billing — Subscription Details](https://docs.datadoghq.com/account_management/billing/#view-your-subscription-details).

Public documentation helps explain definitions and models. It does not override specific terms when an account uses a different commercial configuration.

If you do not yet have permission to view a source, mark it "unconfirmed" along with who can confirm it. Do not fill in a rule remembered from another account just to make the table look complete.

Every important statement should include a source and verification date, especially when products or pricing models are changing.

## 5. Read Bill Overview and Usage with the right scope

Bill Overview currently describes filters by product category, billing dimension, sub-organization, and billing period. Product List places usage and cost side by side; product detail helps inspect sub-dimensions. [Bill Overview](https://docs.datadoghq.com/account_management/plan_and_usage/bill_overview/).

A reading sequence:

1. Select the right organization or set of sub-orgs.
2. Select the period and timezone/scope per the source.
3. List all relevant product/dimension rows.
4. Open detail to read the unit and sub-dimensions.
5. Record the source of the quantity along with its update timestamp.
6. Reconcile against the plan and contract model.

Usage Details distinguishes **All** usage from **Billable** usage depending on account capabilities. All may include non-billable usage, whereas Billable helps inspect the portion contributing to charges along with commitment/allotment/on-demand. [Usage Details](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/).

Keep a `view` column in the inventory table:

```text
view: all_usage
view: billable_usage
view: estimated_metric
view: projected_cost
```

Do not compare All from this month against Billable from last month and treat the difference as real growth.

Similarly, total cost to date and projected end-of-month are not the same type of number. Preserve the original labels when copying data into reports.

## 6. Create one row per meter to track

The template below is a learning documentation structure, not a Datadog API schema:

```yaml
product: Log Management
billing_dimension: Ingested Logs
organization: learning-org
pricing_model: needs verification per account
raw_measure: log bytes ingested
raw_unit: bytes
display_unit: GB per source definition
period: selected period
time_aggregation: total volume in period
scope: identified organization
view: usage type being viewed
source: verified screen or API
source_updated_at: source update timestamp
captured_at: capture timestamp
owner: responsible team
confidence: verified or pending
notes: limitations and unconfirmed items
```

Important fields:

| Field | What mistake does it prevent? |
| --- | --- |
| Dimension | Confusing a product with a single meter |
| Raw/display units | Confusing bytes, GB, or display scaling factors |
| Aggregation | Incorrectly summing a gauge or averaging a total |
| Period | Comparing two different windows |
| Scope | Confusing parent total with child usage |
| View | Confusing estimated, all, and billable |
| Model | Applying the wrong counting method |
| Owner/source | Not knowing whom to ask or where to verify |

If a product has three meters, create three rows or a clear sub-structure. Do not cram three quantities with different units into the same cell.

## 7. Infrastructure: hosts, containers, and time

In Datadog, a host has a monitored-resource definition, not merely the number of Agent processes. Billing documentation describes hosts as physical or virtual OS instances monitored through the corresponding mechanisms. [Billing — Hosts](https://docs.datadoghq.com/account_management/billing/#hosts).

When creating an Infrastructure Hosts row, record:

```text
Meter unit:
Host count by point in time/sampling interval.

Applicable model:
Have HWMP, MHP, or other specific terms been confirmed?

Identifier/scope:
Which hosts belong to this organization and product?
```

Pricing documentation distinguishes the high watermark plan from the hybrid monthly/hourly plan for host-based products. Host hours and a high watermark host count cannot be directly substituted for each other. [Billing Plans](https://docs.datadoghq.com/account_management/billing/pricing/#billing-plans).

For containers or Fargate tasks, create separate rows where applicable. They have separate sampling and time-conversion rules per documentation/plan. Do not infer "one pod equals one host" or "one task always equals one container". [Infrastructure Pricing Units](https://docs.datadoghq.com/account_management/billing/pricing/#infrastructure-monitoring).

Checks to perform:

- Are you summing hosts seen across multiple hours as if they were total unique hosts?
- Are you merging resources that belong to different product types?
- Are you counting short lifecycles using a single point-in-time snapshot?
- Are you using Kubernetes resource definitions instead of meter definitions?
- Have you verified included amounts or time-based calculation rules?

Do not pick a formula solely because the environment uses autoscaling. First determine which model the account actually applies.

## 8. Custom metrics: determine the pricing model before counting

Custom metrics currently have more than one model to distinguish.

### Timeseries/cardinality pricing

Cardinality-based documentation describes a custom metric as identified by the metric name and combination of tag values, including the host tag; billable usage is aggregated as the average of hourly distinct counts across the month. Metrics without Limits can introduce separate ingested and indexed volumes. [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Under this model, counting metric names is usually insufficient.

For a hypothetical example, suppose a gauge actually sends four combinations in one hour:

```text
learning.queue_depth{host:a,service:checkout,env:learning}
learning.queue_depth{host:b,service:checkout,env:learning}
learning.queue_depth{host:c,service:checkout,env:learning}
learning.queue_depth{host:d,service:checkout,env:learning}
```

One name does not mean only one timeseries. At the same time, do not assume every theoretical combination of tags exists; verify the recorded combinations and metric type rules.

### Metric Name pricing

Datadog also describes a model based on unique metric names and datapoint volumes, with Metric-Name, Indexed Points, and Ingested Points SKUs. It applies to contracts using Metric Name pricing and differs from Timeseries pricing. [Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Do not carry the statement "submission frequency does not affect metrics usage" from one model over to a datapoint-based model.

An inventory row needs to state clearly:

| Must confirm | Example entry |
| --- | --- |
| Model | Timeseries or Metric Name per contract |
| Primary meter | Indexed custom metrics, metric names, or points |
| Related meters | Ingested/indexed per active model |
| Aggregation | Hourly/monthly and SKU definition |
| Specific rules | Metric type, tag configuration, and allowances to verify |
| Source | Contract + usage dimension + appropriate docs |

This lesson does not use a specific baseline or multiplier to calculate charges for all metrics. You must read the rules of the model used by the account.

## 9. Logs: ingested volume differs from indexed event count

Two important quantities:

| Dimension | Which unit should be read? |
| --- | --- |
| Ingested Logs | Volume of logs ingested |
| Indexed Logs | Number of indexed log events, with corresponding retention/tier |

Pricing documentation describes ingestion in GB and indexing by event count with the selected retention. [Log Management Units](https://docs.datadoghq.com/account_management/billing/pricing/#log-management).

Two services with the same number of log events can send different amounts of bytes. Two services with the same bytes can also have different event counts.

Hypothetical example:

```text
Source A:
1,000 small records.

Source B:
1,000 much longer records.

Event counts may be equal.
Volumes are not necessarily equal.
```

When building the inventory, also note:

- Standard indexing, Flex, or related storage/query mechanisms.
- Retention of the indexed usage line.
- Are there additional scanning or analysis meters?
- Which dimension do allotments and commitments belong to?
- Can index breakdown help locate the generating source?

Log Management Billing describes tracking indexed log events and usage by index. [Log Management Billing](https://docs.datadoghq.com/account_management/billing/log_management/).

If using Flex Logs, inspect storage and compute components according to the actual selection; do not apply the entire reading pattern of Standard Indexed Logs to Flex. Flex documentation describes separating storage and compute along with different options. [Flex Logs](https://docs.datadoghq.com/logs/log_configuration/flex_logs/).

Reducing indexing does not automatically prove ingestion decreased proportionally. You need to observe the right meter at the relevant data step.

## 10. APM and profiling: a trace is not a single common billing unit

For APM, separate the host/resource dimension from span ingestion and span indexing. Billing documentation describes ingested spans in GB volume and indexed spans in span count; tiers/allotments apply depending on the plan. [APM Billing](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/).

A sample inventory:

```text
APM resource usage:
Host/task/serverless definition or applicable model.

Ingested span volume:
Read the exact bytes/GB of the dimension.

Indexed spans:
Read the number of spans indexed in the period.

Profiling:
Check profiled hosts/containers and bundles if used.
```

Do not take the trace count in a search screen as the indexed spans count. A single trace can contain multiple spans; an investigation screen also has its own scope and sampling.

If raw telemetry includes both span count and bytes, clearly note which field is being used. A label resembling "ingested spans" is not enough to infer the unit of an API field.

For Continuous Profiler, distinguish profiled resources from all running containers. A container not running the profiler is not considered the same type of profiled container just because it is on the same host. [APM and Profiling Notes](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/).

Do not assume enabling APM makes every profiling line separately priced or free. Verify the tier/bundle and actual meters.

## 11. RUM and Session Replay: sessions differ from users and page views

A RUM session is a user journey that can contain multiple page views and telemetry. It is not identical to a unique monthly user. [RUM & Session Replay Billing](https://docs.datadoghq.com/account_management/billing/rum/).

A RUM inventory needs to identify:

| Aspect | Question |
| --- | --- |
| Application | Browser, mobile, or both? |
| Plan/model | Which RUM model is in use? |
| Session meters | Are ingested and indexed/retained sessions separate? |
| Replay | Which billing dimension and quantity are relevant? |
| Sampling/retention | Which step is affected? |
| Pricing block | Is the original quantity displayed per thousand sessions? |

RUM without Limits separates session ingestion from indexing/retention. Therefore, the amount retained for investigation is not the amount ingested. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

Do not use the number of displayed replays to infer total RUM usage. Likewise, do not use page views from another analytics tool as a substitute for Datadog's session meter.

When one person opens multiple sessions across different intervals, "one user" and "many sessions" can both be true. The inventory must define the meter, not just the business entity name.

If both browser and mobile are involved in the same journey, verify how the SDK and plan handle them. Do not sum the screens independently without knowing whether they are separate populations or the same linked session.

## 12. Synthetic Monitoring: count executions, not just test definitions

A created test can run many times by schedule, locations, or CI. The number of test definitions cannot substitute for the number of test runs.

Pricing documentation describes API test runs and browser test executions with different pricing blocks. [Synthetic Monitoring Units](https://docs.datadoghq.com/account_management/billing/pricing/#synthetic-monitoring).

Hypothetical schedule example:

```text
10 test definitions
Each test runs every 5 minutes
3 locations
30 days
```

If estimating only scheduled runs under those assumptions:

```text
10 × (24 × 60 / 5) × 3 × 30 = 259,200 scheduled runs
```

This is not yet a reconciled billable quantity. You still must determine test types, steps, additional runs, and applicable counting rules.

Datadog provides estimated usage metrics for API and browser test runs; documentation also notes that counting browser runs relates to the number of steps. [Synthetic Estimated Usage](https://docs.datadoghq.com/synthetics/guide/monitor-usage/).

The inventory should separate:

- API, browser, and other test types in use.
- Scheduled executions and CI/manual executions to track.
- Locations and frequency as drivers.
- Test run definition/pricing block.
- Other dimensions in the plan if present.

Drivers explain why usage increases; they do not replace the official meter.


## 13. Databases, serverless, and additional products

For Database Monitoring, check database hosts and normalized queries according to the relevant dimensions/allowances. Database host count is not the number of SQL statements executed by the application. [Database Monitoring Billing](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/#database-monitoring).

For Lambda serverless, billing documentation describes active functions and invocations, along with related APM portions. Do not replace them with APM host counts from VM environments. [Serverless Billing](https://docs.datadoghq.com/account_management/billing/serverless/).

An extended inventory can start as follows:

| Group in use | Types of meters to look for in the account |
| --- | --- |
| Database Monitoring | Database hosts, normalized queries if applicable |
| Serverless | Active functions, invocations, and additional dimensions |
| Network | Hosts, devices, or flows per the exact product |
| Security/scanning | Protected entities or analyzed/scanned volume |
| Observability Pipelines | Pipeline-related volume per active dimension |
| CI/CD or Code Security | Committers, spans, or meters of the actual SKU |
| Incident Management | Seats or active users per model |
| AI application observability | Actual billing dimensions of the enabled product/SKU |

This table is a verification checklist, not a billing formula for every product in each group.

Estimated Usage Metrics lists many meter types such as pipeline ingested bytes, scanner scanned bytes, committers, or seats. Use them as leads, then verify the product's billable definition. [Estimated Usage Types](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/#types-of-usage).

Do not treat an AI model provider's token usage as a Datadog billable meter without a confirmed mapping. Similarly, Git commit counts do not automatically equal billable committers.

If a dimension is not yet fully explained, keep its status pending and record the question. Do not turn an estimated lead into a contract rule.

## 14. Also record the time aggregation method

A correct unit with the wrong aggregation still produces a wrong report.

| Measurement type | Example | Reading rule to verify |
| --- | --- | --- |
| Hourly count | Resources present during the hour | Average, watermark, or applicable time model |
| Accrued volume | Bytes/events during an interval | Sum over non-overlapping intervals |
| MTD cumulative counter | Month-to-date quantity | Do not re-sum MTD snapshots |
| Unique per period | Distinct names/accounts/identifiers | Requires exact unique definition |
| Capacity/seat | Capacity or seats per model | Do not infer from event counts |

Mathematical example purely to illustrate the difference:

```text
Three count values across three equal hours:
10, 10, 40

Sum of counts:
60

Average of counts:
20

Maximum:
40
```

These are not three equivalent ways of displaying one quantity. If each count is the number of resources for one hour, the sum can serve to calculate resource-hours under defined conditions; it does not mean 60 unique resources.

Another example:

```text
Day 1 MTD snapshot: 100 events
Day 2 MTD snapshot: 180 events
```

Do not sum them into 280 events across the two days. The Day 2 snapshot already includes the prior cumulative portion by MTD definition.

When exporting data, keep column names that clarify hourly increment, hourly count, or cumulative quantity. Do not force analysts to guess from a column named `usage`.

## 15. Host count, host-hours, and unique hosts in a month

Three numbers often conflated:

| Quantity | Description |
| --- | --- |
| Concurrent/period host count | Number of hosts recorded by the meter per interval |
| Host-hours | Amount of time hosts contribute per rules |
| Monthly unique host IDs | Number of distinct identifiers seen over the whole month |

A team replacing one host every hour can have many monthly unique IDs even while concurrent active hosts remain steady. An end-of-day snapshot can miss resources that ran and stopped earlier.

Therefore, for host-based products, record both the model and the time aggregation method. Datadog documentation distinguishes HWMP from MHP; do not assume a simple average or maximum always applies. [Host-Based Billing Models](https://docs.datadoghq.com/account_management/billing/pricing/#billing-plans).

The inventory should include a field:

```text
aggregation_rule:
Verified against the account model.
Not inferred from an open graph.
```

Do not try to reconstruct end-of-period quantities solely from the Infrastructure List at the current point in time. Operational lists and metering history serve different purposes.

Similarly, a pod lifecycle does not itself define a host-based meter's lifecycle. Map the exact resource type and product properly.

## 16. One resource can relate to multiple products

A single host can run the Agent, tracing, and profiling. It can appear in multiple usage groups with different meanings.

What to avoid:

```text
Infra hosts + APM hosts + profiled hosts
= total number of physical machines
```

That addition mixes product dimensions. It does not produce a new machine inventory and does not prove erroneous double-counting.

Conversely, the same host seen via the Agent and an integration may need to be properly identified to avoid mistaking multiple sources for multiple hosts. Billing documentation describes cases where an Agent and a cloud VM are counted as one instance within the corresponding host billing scope. [Host Counting](https://docs.datadoghq.com/account_management/billing/#hosts).

A reconciliation table can state:

| Resource | Product dimension | Relationship |
| --- | --- | --- |
| Sample host A | Infrastructure Hosts | Infrastructure monitoring |
| Sample host A | APM Hosts | Tracing per model |
| Sample host A | Profiled resources | Profiling if enabled |
| Data from A | Logs ingestion/indexing | Data usage in different units |

Keep rows separate and verify bundles/allotments. Do not jump to "one host can only relate to one charge line", nor assume every line generates an additional fee.

The goal of an inventory is to understand which meter measures what.

## 17. Commitments and allotments do not rename the original unit

A commitment is a contractual term for quantity or spend; an allotment is an amount included per plan rules. They affect fee calculation, but they do not make generated quantities disappear from All usage.

Hypothetical example:

```text
Actual indexed logs:
A quantity of events that were indexed.

Allotment/commitment:
A quantity covered by the applicable terms.

On-demand:
The portion to determine per the model's calculation.
```

Do not record `usage = 0` simply because no on-demand appears in the current view.

Also do not infer that reducing usage below a commitment immediately lowers the total committed fee proportionally. Distinguish usage, overage, and contractual terms. Log Management Billing documentation illustrates the difference between indexed event volume and monthly commitment. [Log Commitments](https://docs.datadoghq.com/account_management/billing/log_management/).

In the inventory, include separate columns:

```text
Observed usage:
Billable usage view:
Included/allotment:
Commitment:
On-demand quantity:
Price basis source:
```

Do not fill an allowance remembered from a default package into an account that uses different terms.

Units can also differ between screens and pricing blocks. Keep the original quantity, display scaling factor, and commitment unit so valid comparisons can be made.

## 18. Estimated usage serves early detection

Estimated usage metrics provide near real-time visibility, though Datadog documentation notes they do not always match billable usage. [Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Therefore, use them to:

- Spot a growing source.
- Monitor the impact of a change.
- Locate the relevant team/service scope where supported.
- Raise investigation questions before the billing period closes.

Do not use an estimated graph as documentation replacing reconciled figures.

A data row can record:

```text
quantity_type: estimated
dimension: verified name
unit: unit read from metric/schema
window: time window
source_updated_at: timestamp data became available
limitation: not yet end-of-period billable quantity
```

When using metrics, understand the metric type and appropriate query method. A space aggregation summing across groups does not replace time aggregation or monthly billing rules.

If a graph rises after a deploy, first inspect the graph's quantity and unit. A metric measuring bytes increasing does not directly indicate that indexed event counts increased at the same rate.

## 19. Delayed usage updates require a completeness watermark

The Usage Metering API provides hourly/daily/monthly data; current documentation states data can be delayed up to 72 hours. [Usage Metering](https://docs.datadoghq.com/api/latest/usage-metering/).

Thus, a 0 or low reading at the trailing edge of a window may simply be unupdated data.

A record needs at least two timestamps:

```text
Data period:
Time range the quantity describes.

Captured at:
Timestamp when the user retrieved the data.

Data complete through:
Known completeness watermark or delay to account for.
```

Do not conclude that a newly deployed change reduced billable usage solely from an incomplete current-day tail.

When comparing two periods:

1. Use the same source type and view.
2. Select windows with appropriate completeness.
3. Keep timezones and period boundaries consistent.
4. Check whether model, retention, or plan changes occurred between the two periods.
5. Document the comparison's limitations.

Estimated metrics and delayed billing reports can both be useful because they answer different questions. Do not force them to match instantaneously and then treat differences as collection bugs.

## 20. Parent, child organizations, and attribution

An inventory can aggregate multiple organizations, but scope must remain clear.

Example:

```text
Parent overall:
Already includes child usage per the selected view.

Child A:
Usage of A.

Child B:
Usage of B.
```

Do not add parent overall to child A and B again if the quantities already overlap.

Plan & Usage and Usage Details provide multi-org viewing capabilities per account scope. [Plan & Usage Reports](https://docs.datadoghq.com/account_management/plan_and_usage/#usage-reports).

Usage Attribution supports breaking down certain usage by tags, though not all products support attribution the same way. [Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

Record separately:

| Field | Meaning |
| --- | --- |
| Meter quantity | Quantity from product source |
| Organization scope | Where the quantity originates/aggregates |
| Attribution rule | How it is allocated to team/service |
| Coverage | Portion with tags, missing tags, or unsupported |
| Allocation limitation | Portion not reliably allocated |

Usage without a team tag is not zero usage. It is an unallocated portion requiring an owner or a clear handling rule.

Also do not treat one team's percentage of usage as its percentage of every type of organization cost. Bundles, commitments, and differing units may require additional mapping rules.

## 21. Name columns so others do not misinfer

Avoid generic columns:

```text
Product | Usage | Cost
```

If you must keep it compact, use at least:

```text
Product / Dimension
Quantity
Unit
Period
Aggregation
Scope
View
Model
Source
Owner
Status
```

Examples of clear column names:

| Ambiguous name | Context-appropriate name |
| --- | --- |
| Hosts | Hourly infrastructure host count |
| Logs | Ingested log bytes in period |
| Spans | Indexed span count in period |
| Metrics | Indexed custom timeseries per model |
| Sessions | Ingested RUM sessions per plan |
| Tests | API test runs per confirmed definition |
| Users | Seats or active users per SKU |

Do not assign a terse name and leave the entire meaning in the creator's memory. Inventories are typically used later by others for forecasting, investigation, or reporting.

A pending row should be immediately identifiable, not hidden in a footnote at the end of a file.

## 22. Example inventory for a learning organization

Suppose `learning-org` has confirmed using Infrastructure, custom metrics under Timeseries pricing, logs, APM, and Synthetic Monitoring.

This table illustrates structure only, not real usage:

| Product/dimension | Quantity to collect | Unit | How to read |
| --- | --- | --- | --- |
| Infrastructure Hosts | Read from usage with confirmed model | Hosts/host-hours per model | Do not replace with VM snapshot |
| Indexed Custom Metrics | Hourly distinct series and monthly aggregate | Custom timeseries | Confirmed Timeseries model |
| Ingested Logs | Volume in period | Bytes/GB per source | Separate from indexed event count |
| Indexed Logs | Events per retention/tier | Events | Keep retention in the row |
| APM resource usage | Quantity per environment model | Host/task or applicable meter | Do not mix with spans |
| APM ingested volume | Ingested span volume | Bytes/GB | Do not replace with trace count |
| APM indexed spans | Spans indexed in period | Spans | Reconcile against allowance |
| Synthetic API runs | Executions in period | Test runs | Do not count test definitions |

Later, suppose RUM is discovered to be in trial. Add the appropriate RUM rows, mark them as trial, and verify the relevant meters. Do not turn all quantities into billable just because they were added to the table.

If the custom metrics contract switches to Metric Name pricing, update the model and corresponding names/points rows for the applicable period. Do not merely rename the label while keeping the old Timeseries formula.

A maintained inventory must reflect product and contract changes, not just the state at initial creation.

## 23. Handling an unfamiliar meter

Suppose a new line appears with an unfamiliar product or SKU name.

Do not guess the unit from the name. Create a verification entry:

```text
Display name:
Dimension/SKU code if available:
Product:
Organization/period:
Observed quantity:
Displayed unit:
Source:
Unresolved questions:
Verifier:
Expected update date:
```

Good questions:

- Is the quantity a count, bytes, time, or capacity?
- Is it an increment or MTD cumulative?
- Does it include trial or non-billable usage?
- Is it an independent dimension or a sub-row of a total row?
- Does pricing apply per unit or per block?
- Did the model change during the period?
- Is there a detail/API source confirming the definition?

"Unverified" is a valid informational status. It is better than a formally precise number with the wrong meaning.

Once verified, document the evidence and applicability conditions. If the issue involves account-specific commercial terms, store the necessary details with appropriate access controls rather than publishing the entire contract.

## 24. Mistakes that break a usage inventory

| Mistake | Fix |
| --- | --- |
| One row for all of Datadog | Separate products and billing dimensions |
| Generic unit called "data" | Record bytes, events, spans, sessions, or true unit |
| Counting machines for all host-based usage | Verify resource definition and model |
| All custom metrics use cardinality | Confirm Timeseries vs. Metric Name pricing |
| Summing MTD snapshots | Use cumulative quantity or appropriate increments |
| Using trace count instead of spans/GB | Read the exact meter |
| Using page views instead of RUM sessions | Keep the product's session definition |
| Counting test definitions | Verify executions and run definition |
| Merging log ingest with indexing | Keep dimensions and units separate |
| Trial usage equals paid usage | Preserve trial status and view |
| Low end-of-window data means reduction | Check update latency |
| Parent total plus child totals | Avoid summing overlapping scopes |
| No team tag means no usage | Keep the unallocated portion |
| No on-demand means no charge | Verify commitment/allowance |
| Any usage graph equals the invoice | Record source type and completeness level |

Every fix starts by clarifying definitions before deciding on collection optimizations.

## 25. Practice exercise: inventorying enabled products

### Step 1 — Select scope

Record the organization/site, observation window, read permission source, and inventory owner. If multi-org, specify whether aggregated or per-child.

### Step 2 — List products and statuses

Use available usage, plan, and trial sources. Distinguish:

```text
Has usage
Configured but no usage visible yet
In trial
Has commitment/SKU
Unverified
```

You do not need to change plans, enable products, or send additional data to complete this step.

### Step 3 — Separate meters

For each product, record every dimension that needs tracking. Read the unit, aggregation, scope, and model.

If logs exist, distinguish ingested volume from indexed events. If metrics exist, identify the pricing model before writing a counting formula.

### Step 4 — Reconcile one quantity

Pick one meter with sufficiently complete data. Record the quantity, unit, period, and view from the original source.

Explain why it cannot be substituted with a similar-looking operational count.

### Step 5 — Record unknowns

Every unconfirmed line needs a question and an assignee—do not fill in 0 or borrow rules from another account.

### Step 6 — Hand off the inventory

A usable handoff includes:

```text
Product list and statuses:
Billing dimensions:
Units and aggregation rules:
Confirmed pricing models:
Sources/periods/data watermarks:
Owner:
Pending items:
Review date:
```

The exercise succeeds when every product actually in scope has clearly explained meters, or unknowns are documented for responsible verification.

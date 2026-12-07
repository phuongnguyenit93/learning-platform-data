# Metrics without Limits and Custom Metric Tag Indexing

A custom metric may need many tags to describe data, yet not every tag needs to be queried routinely. Values such as host or pod that change constantly can create many series combinations, whereas operational questions only require service, environment, and region.

Metrics without Limits™ lets you choose which tag keys remain queryable in Datadog, decoupling indexing from ingestion. This decision must be treated as a change to investigative capability, not merely an operation to reduce volume.

This lesson uses the hypothetical metric `learning.checkout.requests` to design configurations, estimate impact, and verify queries. The figures are learning data; API examples do not make changes on a real account.

## 1. Ingested tags and queryable tags are different

Datadog describes Metrics without Limits as a mechanism decoupling custom metric ingestion from indexing, with two options: Include tags and Exclude tags. Tags that are not indexed are no longer queryable per the configuration, while data continues to be ingested. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

A model:

```text
Application/Agent emits metric with tags
→ Datadog ingests data
→ tag configuration determines queryable dimensions
→ dashboards, monitors, notebooks, and APIs use those dimensions
```

| Concept | Meaning |
| --- | --- |
| Submitted tags | Tags emitted by the source along with the metric |
| Ingested volume | Volume recorded at ingestion per the model |
| Queryable tags | Keys/dimensions remaining usable in queries |
| Indexed volume | Volume remaining queryable per the model |
| Tag configuration | Include/Exclude mode and related attributes |

Do not use "indexed decreased" to infer "ingested decreased at the same rate."

If the goal is to stop transmitting a field out of the application, handle it at the source or appropriate collection path. Post-ingestion tag indexing does not replace that.

## 2. Tag key differs from tag value and query filter

Example tag set:

```text
env:learning
service:checkout
region:ap
version:lab-1
host:node-a
pod_name:checkout-abc
```

Tag configuration selects keys such as:

```text
env
service
region
version
```

rather than selecting a value like `env:learning`. The API defines a list of tag keys and the mode for processing them. [Create a Tag Configuration](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/).

Distinguish:

| Action | Example |
| --- | --- |
| Select queryable key | Keep `region` |
| Filter data in a query | `region:ap` |
| Restrict read access | Policy applied to identity/scope |

Keeping `env` does not mean keeping only the learning environment. Excluding `customer_id` from indexing also does not prove that field was never sent to Datadog.

Do not use cost/indexing configurations as a security boundary. Read permissions and scrubbing sensitive data require separate appropriate mechanisms.

## 3. Many combinations do not mean many metric names

Under Timeseries/cardinality pricing, a custom metric is identified by the metric name and combination of tag values, including the host tag per billing definitions. Counting metric names is not enough. [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Suppose the sample metric has the following combinations in one window:

| Region | Version | Host | Pod |
| --- | --- | --- | --- |
| ap | lab-1 | n1 | p1 |
| ap | lab-1 | n2 | p2 |
| ap | lab-2 | n3 | p3 |
| ap | lab-2 | n4 | p4 |
| eu | lab-1 | n5 | p5 |
| eu | lab-1 | n6 | p6 |
| eu | lab-2 | n7 | p7 |
| eu | lab-2 | n8 | p8 |

All share `env:learning` and `service:checkout`.

Consider projecting onto subsets of keys:

```text
env, service, region, version, host, pod_name:
8 combinations in the example.

env, service, region, version:
4 combinations.

env, service, region:
2 combinations.
```

This is an example of data dimensionality, not an end-of-period billable quantity or a guarantee that the estimator always returns those exact figures.

Keeping version can be worthwhile for canary or deploy investigations. The goal is preserving the granularity needed for decisions, not simply achieving the lowest combination count.

## 4. Dropping a key does not always reduce cardinality

In the table above, host and pod both distinguish the rows. Dropping only host while keeping a different pod per row can leave granularity similar.

Do not calculate "dropping one of six tags cuts volume by one-sixth." Check:

- Are the tags correlated?
- Does another key still distinguish the same rows?
- Which combinations actually appear?
- Does the window contain deploys or different workloads?
- Are there specific rules for the metric type and related configuration?

Billing documentation also explains that an additional tag does not always increase custom metric counts if it does not increase existing granularity. [Tag Cardinality Examples](https://docs.datadoghq.com/account_management/billing/custom_metrics/#counting-custom-metrics).

Keep labels of number types clear:

```text
Observed combinations
Estimate for proposed configuration
Post-change usage
Period billable quantity
```

Do not treat a short-term cardinality estimate as a guaranteed billing forecast.

## 5. Include and Exclude react differently to new keys

The API represents mode using `exclude_tags_mode`:

| Mode | Value | Behavior |
| --- | --- | --- |
| Include/allowlist | `false` | Keep keys in the list; other keys are not queryable |
| Exclude/blocklist | `true` | Exclude keys in the list; keep remaining submitted keys |

These are configuration semantics. [Update a Tag Configuration](https://docs.datadoghq.com/api/latest/metrics/update-a-tag-configuration/).

Two proposals:

```text
A — Include:
env, service, region, version

B — Exclude:
host, pod_name
```

For the current key set they may look similar, yet they behave differently when the application emits a new key:

| New key | Include four keys | Exclude only host/pod |
| --- | --- | --- |
| request_id | Not automatically added to queryable set | Can remain queryable per mode |
| deployment_ring | Requires review if intended to keep | May be kept per mode |

An allowlist defines the dimension set proactively. A blocklist fits when excluding known dimensions while still requiring governance of new tags.

Do not switch mode while keeping the same key list and expect unchanged results. The exact same list can take on the opposite meaning.

## 6. Identify questions before selecting tags

The checkout team in the example needs to:

```text
Compare request volume by environment.
Pinpoint the region experiencing load changes.
Compare deployed versions.
Maintain aggregate monitors by service.
```

Build a table:

| Key | Need | Proposal |
| --- | --- | --- |
| env | Separate environments | Keep |
| service | Service scope | Keep |
| region | Regional investigation | Keep |
| version | Deploy/canary investigation | Keep |
| host | No observed need for sample app metric | Verify assets before dropping |
| pod_name | Many ephemeral values | Verify before dropping |
| request_id | Does not serve sample aggregations | Review source design if present |

This is a decision for a specific metric. For infrastructure metrics or isolating individual instances, host may be an essential dimension.

A tag rarely used in normal weeks might be needed during rare incidents. Document that need before removing it.

Do not apply the same allowlist to every metric solely because they belong to one organization.

## 7. Inventory assets and consumers

Metrics Catalog provides metadata, tags, related assets, and query activity. A metric can be used in an asset even if not queried recently. [Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/).

Check:

| Usage location | What to look for |
| --- | --- |
| Dashboard | Filters, template variables, group-by |
| Monitor | Scope, evaluation groups, and notifications |
| Notebook | Investigation queries |
| SLO | Scope and calculation |
| API/automation | Consumer queries outside the UI |
| Runbook | Dimensions needed for rare scenarios |

Dependency ticket:

```text
Metric:
Asset/consumer:
Keys used in filters:
Keys used in grouping:
Purpose:
Owner:
Can the query be changed:
Verification result:
```

Do not search only for `by {host}`. A query may filter `host:node-a` without grouping by host. Both need inspection.

Combine product information with code/configs and owners within your assigned scope. A familiar asset list does not guarantee every API consumer has been identified.

## 8. Query activity is a clue for follow-up questions

The MWL interface suggests tags from recent query activity and assets. Documentation recommends keeping tags present in assets even when not actively queried. [Choosing Tags](https://docs.datadoghq.com/metrics/metrics-without-limits/#configuration-of-tags-for-a-single-metric).

Having no queries in the window can mean:

- The tag is no longer valuable.
- It is only used during rare incidents.
- It is used in periodic work longer than the window.
- The metric/tag is new without enough history.
- The inventory missed a consumer.

Ask "what decision does this dimension support?" instead of "no queries seen so drop it."

```text
Tag:
Query activity window:
Related assets:
Rare need:
Owner:
Decision:
Review date:
```

A missing owner is an issue to resolve, not proof that the data is unneeded.

## 9. MWL differs from fixing the source and changing queries

| Measure | Step changed |
| --- | --- |
| Stop sending tag from application | Pre-ingestion |
| Agent aggregation/filtering where supported | Before sending to Datadog |
| Metrics without Limits | Indexing/queryability |
| Query without grouping by tag | Single view |
| Access policy | Read permissions by identity/scope |

A graph with fewer lines does not prove indexed usage decreased. The tag may still be indexed even when a query does not use it.

If the goal is to reduce ingested volume, inspect the corresponding meter and source path. If a tag is sensitive, handle emission before it reaches ingestion.

Metrics Catalog distinguishes Agent-side management options from tag indexing; verify the support status of the exact mechanism you plan to use. [Metric Management Options](https://docs.datadoghq.com/metrics/catalog/).

Do not change the source and indexing at the same time when the goal is measuring MWL's isolated impact, unless the work has an explicit comparative design.

## 10. Confirm the billing model

### Timeseries/cardinality

Cardinality-based documentation distinguishes ingested and indexed custom metrics; only metrics configured with MWL contribute to ingested custom metrics volume under that model's rules. [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Lower indexed usage alone is insufficient to conclude total fees drop by the same percentage. Inspect all usage components, allowances, and commitments.

### Metric Name

Metric Name pricing has SKUs tied to metric names, indexed points, and ingested points. All submitted datapoints contribute to ingested volume under this model, not just metrics with MWL. [Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Tickets must record:

```text
Model/contract:
Ingested unit:
Indexed unit:
Related allowances/commitments:
Estimated usage source:
Billable usage source:
```

Do not apply "point frequency does not affect billing" across all organizations. Nor promise a dollar savings percentage from a cardinality reduction percentage when the model differs.

## 11. Baselines must include unit and window

A field named `indexed_volume` does not by itself state the unit. The metric volumes API describes volume meaning per pricing model; read the schema alongside account sources. [Metric Volumes API](https://docs.datadoghq.com/api/latest/metrics/list-all-metrics-with-volumes-and-query-activity/).

Keep fields:

| Field | Content |
| --- | --- |
| Metric/type | Exact existing name and type |
| Organization/site | Exact scope |
| Configuration | Current mode and keys |
| Ingested volume | Quantity, unit, window |
| Indexed volume | Quantity, unit, window |
| Workload | Traffic/deploys affecting values |
| Dependencies | Verified needs |
| Capture time | Timestamp of measurement |

Do not compare indexed volume from a low-traffic hour against ingested volume from a peak hour and attribute the difference to MWL.

`null`, missing data, and 0 are distinct. Do not turn every unreadable case into "zero usage."

When comparing before/after, keep source types and windows sufficiently comparable to understand impact.


## 12. Use the estimator for a proposed configuration

Tag Configuration Cardinality Estimator is a read operation:

```text
GET /api/v2/metrics/{metric_name}/estimate
```

Parameters include key list, Include/Exclude mode, and estimation window. The response contains `estimated_output_series`. [Cardinality Estimator API](https://docs.datadoghq.com/api/latest/metrics/tag-configuration-cardinality-estimator/).

Bash/cURL example for EU1, assuming an appropriate token is provided via the environment:

```bash
DD_API_BASE="https://api.datadoghq.eu"
METRIC_NAME="learning.checkout.requests"

if [ -z "${DD_BEARER_TOKEN:-}" ]; then
  printf '%s\n' 'Missing DD_BEARER_TOKEN' >&2
  exit 1
fi

curl --silent --show-error --get \
  --url "$DD_API_BASE/api/v2/metrics/$METRIC_NAME/estimate" \
  --header "Accept: application/json" \
  --header "Authorization: Bearer $DD_BEARER_TOKEN" \
  --data-urlencode "filter[groups]=env,service,region,version" \
  --data-urlencode "filter[exclude_tags_mode]=false" \
  --data-urlencode "filter[hours_ago]=0" \
  --data-urlencode "filter[timespan_h]=1" \
  --write-out '\nHTTP_STATUS=%{http_code}\n'
```

This is an estimation, not writing a tag configuration. Select the organization's exact site; the sample metric name must be replaced with an existing learning metric when practicing.

Keep results tied to the exact proposal used:

```text
Metric:
Mode:
Keys:
Window:
Estimated at:
Estimated output series:
Current comparable volume:
Workload conditions:
Reviewed dependencies:
Limitations:
```

Do not take the estimator output of proposal A and then save proposal B.

A test on a normal hour may not represent deploys or peak hours. Choose windows relevant to the workload; there is no need to loop endlessly trying to find the lowest possible number.

The estimator does not verify critical queries still work. It answers a volume question; observability verification is a separate step.

## 13. Distinguish no data from an estimate of 0

The estimator API documents 404 when the metric does not exist by name and 400 for invalid parameters or no data in the window, along with corresponding error messages. Read the body instead of guessing solely from status. [Estimator Errors](https://docs.datadoghq.com/api/latest/metrics/tag-configuration-cardinality-estimator/).

| Result | How to handle |
| --- | --- |
| Valid estimate | Record proposal, quantity, and window |
| No data | Choose a window with evidence of matching data |
| Metric not found | Check name, organization, and site |
| Invalid parameter | Verify against schema |
| Insufficient permissions | Identify permissions for the operation |
| Abnormal output | Keep unverified status; do not treat as savings |

Metrics Catalog notes requirements for sufficient metric history for the UI cardinality estimator. [Metrics Catalog — Metrics without Limits](https://docs.datadoghq.com/metrics/catalog/#metrics-without-limits).

If a newly created metric does not yet qualify, document what could not be estimated. Do not use an unrelated production metric solely to obtain a valid response.

MWL documentation instructs not saving a proposal when estimated indexed exceeds ingested. Verify metric type, unit, and configuration before proceeding. [Estimate Before Saving](https://docs.datadoghq.com/metrics/metrics-without-limits/#getting-started-with-metrics-without-limits).

An unreadable figure is not 0; an unusually low figure is not automatically a good outcome.

## 14. Save per-metric configuration with Include or Exclude

A JSON proposal keeping four keys for the sample count metric:

```json
{
  "data": {
    "type": "manage_tags",
    "id": "learning.checkout.requests",
    "attributes": {
      "metric_type": "count",
      "exclude_tags_mode": false,
      "tags": [
        "env",
        "service",
        "region",
        "version"
      ]
    }
  }
}
```

This is an illustrative payload for a create operation, not a log of successful application.

The API distinguishes:

| Operation | Method/path |
| --- | --- |
| Read tag configuration | `GET /api/v2/metrics/{metric_name}/tags` |
| Create | `POST /api/v2/metrics/{metric_name}/tags` |
| Update existing config | `PATCH /api/v2/metrics/{metric_name}/tags` |

Sources: [Read Configuration](https://docs.datadoghq.com/api/latest/metrics/list-tag-configuration-by-name/), [Create](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/), and [Update](https://docs.datadoghq.com/api/latest/metrics/update-a-tag-configuration/).

For Exclude mode, the attributes section uses the list to exclude:

```json
{
  "exclude_tags_mode": true,
  "tags": [
    "host",
    "pod_name"
  ]
}
```

Do not send the attributes snippet alone as the full request body when the operation requires the `data` envelope.

Execution principles:

1. Read the current state.
2. Identify the true metric type; do not change the type to bypass config errors.
3. Estimate using the exact mode/keys.
4. Review dependencies that must be preserved.
5. Perform the appropriate create or update when authorized.
6. Read back the configuration and verify outputs.

Write APIs require the `metric_tags_write` permission; authentication requirements follow the operation used. [Create Permissions](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/).

Do not mistake permission to read/query a metric for permission to edit indexing. Conversely, someone authorized to edit tag configurations still needs to understand the metric's consumers.

## 15. Read current configuration accurately

Read Tag Configuration returns the configuration by metric name. Documentation distinguishes a metric that exists without a tag configuration from a nonexistent metric; both may return status 404 with different messages. [Read Tag Configuration](https://docs.datadoghq.com/api/latest/metrics/list-tag-configuration-by-name/).

Therefore:

```text
No direct tag configuration
≠ metric has no data
≠ metric is definitely unaffected by any rule
≠ every tag is queryable by assumption
```

You must inspect per-metric configurations, rules, and actual queryable results in the environment.

When capturing a pre-change snapshot, keep both mode and keys. A list `env,service,region,version` without mode cannot reconstruct its meaning.

For metrics with percentiles or related attributes, preserve necessary attributes as well. Do not send a minimal payload that unintentionally alters unrelated features.

Distinguish the labels:

| Label | Content |
| --- | --- |
| Submitted | What the source is currently sending |
| Direct configuration | Per-metric direct configuration |
| Rules | Relevant group rules |
| Effective/queryable | What is actually active and usable |
| Proposal | Intended change |

A neat proposal in documentation does not prove the effective configuration changed.

## 16. Apply via UI and verify readback

For a custom metric in Metrics Catalog, the documented workflow is to open the metric, choose Manage Tags, Include or Exclude, inspect the volume preview, and Save. [Metrics without Limits in Catalog](https://docs.datadoghq.com/metrics/catalog/#metrics-without-limits).

Before saving, verify:

```text
Right organization/site?
Right metric?
Right Include vs. Exclude?
Right tag keys?
Read the proposal estimate?
Recorded pre-change configuration?
Identified consumers?
```

After saving, read back from the appropriate UI or API. Verify actual mode/keys, then test queryability and usage over a window.

Do not see a Save success toast and immediately write "no impact on monitors." Saving confirms one layer of outcome; consumer behavior is another layer.

If expected results do not appear, record the timestamp and check the configuration path. Do not edit multiple rules and data sources simultaneously and lose explainability.

A result table:

| Aspect | Before | Proposed | Readback |
| --- | --- | --- | --- |
| Mode | Read value | Expected value | Actual value |
| Keys | Old set | New set | Current set |
| Percentiles/other attributes | Old state | Explicitly kept or changed | Readback state |
| Queryable tags | Checked | Desired need | Result |
| Volume | Baseline | Estimate | Post-change observation |

## 17. Tag Indexing Rules for multiple metrics

Tag Indexing Rules apply by metric names or prefixes, with scope and Include/Exclude options. Current documentation describes evaluation order, Merge/Override, and an option to apply only to new metrics. [Tag Indexing Rules](https://docs.datadoghq.com/metrics/guide/tag-indexing-rules/).

When scaling from one metric to a namespace:

```text
One metric:
learning.checkout.requests

One namespace:
learning.checkout.*

Broad group:
Must inventory diverse consumers and metric types.
```

Do not apply a broad rule just because a test succeeded on a single count metric.

A namespace example might include:

| Metric | Need |
| --- | --- |
| requests | Aggregate traffic by region/version |
| queue_depth | Isolate troubled queue or instance |
| dependency_latency | Keep necessary dependency dimensions |
| canary_errors | Keep version/deployment ring |

A minimal key set for requests may be insufficient for the remaining metrics.

MWL documentation states that existing per-metric configurations take precedence over Tag Indexing Rules. Therefore, check individual configurations and effective outcomes, not just rule names. [Multiple Metrics Configuration](https://docs.datadoghq.com/metrics/metrics-without-limits/#configure-multiple-metrics-at-a-time).

A rule record:

```text
Name/purpose:
Names/prefixes:
Exceptions:
Apply-existing/new:
Mode and keys:
Order/interaction with other rules:
Per-metric configurations:
Preview:
Owner:
Verification method:
```

Do not treat "rule created" as proof that every metric in the namespace now has the right set of queryable tags.

## 18. Rule scope and order must be read concretely

Per Tag Indexing Rules documentation, patterns support a trailing `*`; rule order along with Merge/Override governs outcomes of overlapping rules. [Rule Scope and Precedence](https://docs.datadoghq.com/metrics/guide/tag-indexing-rules/).

Intentional scope example:

```text
learning.checkout.*
```

differs from an arbitrary substring. A preview showing zero affected metrics may mean a wrong pattern or no matching metrics; do not automatically assume "the rule affects nothing so it is safe."

When two rules overlap in scope, do not assume from the name that the "more specific" rule always wins. Read the order, behavior, exceptions, and per-metric configurations.

A test sheet has three groups:

| Metric group | Purpose |
| --- | --- |
| Should be affected by rule | Confirm rule takes effect properly |
| Outside scope | Confirm scope did not spill over |
| Has exception/direct config | Confirm expected effective outcome |

Rules applying to future metrics also need an owner. Without monitoring when new metrics with different needs join the namespace, old restrictions can become inappropriate.

Do not reorder rules solely to make one metric work again without checking other affected metrics.

## 19. Percentiles, metric type, and aggregations must be kept separate

MWL does not require changing metric type or dropping needed percentiles to reduce volume.

Create/Update APIs include the `include_percentiles` attribute for supported metric types. Legacy aggregation configuration fields are currently marked deprecated; do not copy an old payload and assume all fields remain required. [Create Schema](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/), [Update Schema](https://docs.datadoghq.com/api/latest/metrics/update-a-tag-configuration/).

Before changing:

```text
Current metric type:
Critical queries:
Any percentiles that must be kept?
Does the proposal change only tags or other attributes too?
Fields supported by the current API:
```

For a latency distribution, keeping region and version may be needed for p95 by region/version. Dropping version loses the ability to distinguish problematic releases even if service-wide p95 still has data.

Do not compute overall p95 by averaging group p95s and treat them as equivalent. A queryability config change does not give different aggregations the same meaning.

If the goal is solely to drop `pod_name`, keep percentile decisions out of scope unless analyzed separately.

## 20. Verify queries by question, not just by visible graphs

Prepare a set of queries or assets to preserve before making changes.

| Question | Required key |
| --- | --- |
| Does checkout learning have traffic? | env, service |
| Which region saw increased load? | region |
| Does the new version differ from the old version? | version |
| Does a specific pod have errors? | pod_name if this is a requirement of the metric |

With the proposal keeping four keys, the first three questions can be mandatory to preserve. The last needs an explicit decision: is there another data path sufficient for investigation, or must `pod_name` stay on this metric?

Sample queries for a count metric, to be verified against source semantics:

```text
sum:learning.checkout.requests{env:learning,service:checkout}.as_count()

sum:learning.checkout.requests{env:learning,service:checkout} by {region}.as_count()

sum:learning.checkout.requests{env:learning,service:checkout} by {version}.as_count()
```

Do not apply `.as_count()` to every metric type just because the example uses it.

Each query needs expected behavior and data for comparison:

```text
Query/asset:
Window:
Verification data:
Before result:
Expected after result:
After result:
Limitations:
```

A service-wide graph still showing data does not prove region filters or version-grouped monitors work.

Conversely, a query on an intentionally excluded key may stop serving its old purpose; do not treat that as an unexpected bug unless no decision was made to update the corresponding consumer.

## 21. No data, fewer groups, and equal totals are different outcomes

After a change, you may observe:

| Sign | Next question |
| --- | --- |
| Graph has no data | Which key does the query use; do data/window exist? |
| Fewer groups | Desired level of aggregation or lost needed dimension? |
| Total stays nearly the same | Are all critical comparisons still preserved? |
| Volume has not dropped | What other key preserves granularity, workload, or effective rule? |
| Volume plunged sharply | Did scope/queryability narrow unexpectedly? |

An equal total does not prove all investigative dimensions were kept. Two datasets can have identical total requests while only one distinguishes versions.

When totals change, inspect metric type, aggregation, missing data, window, and source. Do not assume MWL guarantees every custom expression before and after is equivalent.

For monitors, check scope, grouping, and evaluation status. Do not check only whether the monitor definition still exists.

For SLOs or long-lived notebooks, test the actual windows and operations serving the task. Opening a dashboard once does not represent every consumer.

## 22. Evaluate volume and cost outcomes per the right model

Record at least three layers:

```text
Estimator:
Pre-change estimate.

Observed usage:
Post-change volume, with unit and window.

Billing impact:
Reconciled against actual period and terms.
```

In the Timeseries model, monitor the appropriate indexed and ingested components. In the Metric Name model, read names/points and relevant allowances. Documentation separates the two models, so do not transfer one model's formula to the other. [Timeseries Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/), [Metric Name Billing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

A hypothetical result might read:

```text
Indexed quantity decreased in the selected windows.
Region/version queries were verified.
Ingested quantity continues to be monitored separately.
Full-period fee reduction is not yet concluded.
```

Do not write "70% cost reduction" just because the indexed estimate dropped 70%.

If commitments or included allowances exist, reducing one quantity may affect overages differently than total fees. Evaluate according to the active account rather than treating public pricing tables as every organization's invoice.

Keep operational value in the same report: which questions did the team keep or lose the ability to answer.

## 23. Rollback means verifiable configuration restoration

Before making changes, keep a record of mode, keys, related attributes, and rules/direct configurations that could interact.

If essential queries are affected:

1. Identify the exact metric and missing dimension.
2. Check the proposal alongside the actual configuration.
3. Decide to restore or add back the needed key.
4. Apply the authorized change at the right layer.
5. Read back mode/keys.
6. Verify queries and monitor usage.

Do not assume deleting a direct configuration always restores the prior state. Other rules may continue affecting the metric.

Nor promise that re-enabling a key automatically recreates all historical views as if nothing changed. Verify the required window and actual product behavior.

An incident record:

```text
Change timestamp:
Detection timestamp:
Affected asset/query:
Restored configuration:
Related rules:
Readback:
Tested window:
Result:
Unverified items:
```

Rollback needs to satisfy operational needs, not just make the key list look like an old snapshot.

## 24. Full scenario: keeping version to investigate canaries

The checkout team discovers their requests metric has many pod/host combinations. They need to cut unnecessary dimensions while still comparing canaries with previous releases.

### Identify needs

```text
Keep:
env, service, region, version

Review before excluding:
host, pod_name

Out of scope:
Distinguishing individual requests by ID on the metric.
```

The inventory shows the overview dashboard and service monitors need env/service. The canary notebook needs version and region. An older runbook uses pod_name, so the owner must decide whether an alternative consumer suffices or that key is still needed.

The team does not drop pod_name solely because the runbook was not opened this month.

### Draft proposals

Proposal A keeps env/service/region/version. Proposal B also drops version to yield even fewer combinations.

Decision table:

| Aspect | A | B |
| --- | --- | --- |
| Regional investigation | Keeps dimension | Keeps dimension |
| Canary investigation by version | Keeps dimension | Loses dimension in this metric |
| Indexed estimate | Must measure | Must measure |
| Fits current mission | Evaluate after verification | Fails canary requirement |

Do not pick B solely because its estimator output is smaller.

### Execute and verify

The team saves the baseline and proposal, chooses a window with data for both versions, runs the estimate, and applies within permitted scope.

Next, they read back the configuration, run total/region/version queries, and inspect consumers. If a namespace rule affects the outcome, check the effective configuration rather than randomly editing the proposal.

### Report

The report includes indexed/ingested quantities in proper units, verified queries, and cost items awaiting reconciliation per the model.

A successful result reduces unnecessary granularity while still answering canary questions. Lowest indexed count is not the sole criterion.

## 25. Common mistakes

| Mistake | How to handle |
| --- | --- |
| MWL stops sending tags | Separate ingestion from indexing |
| Tag list consists of key:value filters | Read schema by tag keys |
| Same list in Include/Exclude is equivalent | Read mode first |
| Dropping one key always cuts a fixed percentage | Check actual combinations and estimator |
| No queries in 30 days means unneeded | Check assets, rare needs, and owner |
| Global graph still renders is enough | Test filters, groups, and critical consumers |
| One namespace rule fits every metric | Inventory scope, types, and exceptions |
| No direct configuration means no other effect | Check rules and effective outcomes |
| Estimator error means 0 cardinality | Read status/body/window |
| Lower indexed equals lower fees at same rate | Check entire model and components |
| Changing type/percentiles together for convenience | Keep change scope clean |
| Restoring keys restores all history | Verify required windows |
| Unindexing a sensitive tag removes it from ingestion | Handle at appropriate source path |
| Deleting direct config always reverts to old state | Check remaining rules |

## 26. Practice exercise with a learning metric

### Preparation

Choose a custom metric with sufficient data in a permitted environment. Do not create customer data or secrets to test tags.

Record metric/type, organization/site, billing model, and owner. If the model is unconfirmed, mark pending and refrain from cost-savings conclusions.

### Inventory

List submitted keys, queryable keys, direct configuration, and related rules. Select three operational questions that must be preserved.

Create a dependencies table showing filters and group-bys, not just asset names.

### Estimation

Prepare two proposals with clear mode and keys. Estimate over windows with suitable data; tie results to the exact configuration used.

Explain why the lowest proposal may not fit operational needs.

### Execution when within permitted scope

Apply a chosen proposal. If write permissions are not granted, complete the design and note that no change was applied.

After writing, read back configuration and verify queryability and consumers. Do not mark "PASS" for untested items.

### Handoff

```text
Metric/type:
Organization/site:
Billing model:
Baseline and window:
Prior configuration:
Proposal/estimate:
Readback configuration:
Rules/exceptions:
Tested queries/assets:
Observed indexed/ingested usage:
Cost limitations:
Owner/rollback method:
Review date:
```

The exercise succeeds when tag choices have rationale, impacts are measured in clear units, and essential investigative capabilities are either verified or documented as unverified.

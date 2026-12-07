# Cardinality Explorer and Controlling Tags That Multiply Series

After a release, the business chart still shows nearly the same request count, yet custom metrics usage surged. The metric name did not change. What changed was the `route` tag: previously it held the endpoint category, whereas now it includes the order ID inside the path. A single metric name is generating far more identifier sets, even though dashboard viewers only see one aggregate line.

This lesson in the **Cost and Governance** chapter explains how to investigate that situation using Datadog's **Custom Metrics Tags Cardinality Explorer**. Learners will distinguish tag value counts from series counts, locate the source generating unbounded dimensions, evaluate the impact of dropping tags, and verify operational questions remain answerable.

The focus is custom metrics. Logs and APM traces can provide detailed evidence to support investigations, but metric tag policies must be evaluated according to Metrics semantics and usage. Numbers, service names, endpoints, and thresholds in examples are hypothetical for learning, not default configurations or invoice forecasts.

## 1. Start with the question: where is the series count growing?

A usage spike can stem from several changes:

| Hypothetical change | What to check |
|---|---|
| New service added | Do the new metric name and tag set match the design? |
| New running region added | Do new combinations reflect real infrastructure? |
| Transaction ID attached to a tag | Is each transaction creating a distinct identifier set? |
| Full URL attached | Do parameters or object IDs make values almost never repeat? |
| Host naming convention changed | Are old and new sources recognized as different entities? |
| Dynamic metric names generated | Were identifiers placed into the metric name instead of a controlled dimension? |

Not all growth is a bug. When an organization launches a new region, some new series are the reasonable cost of distinguishing behavior across regions. When every call produces a different tag value yet no query needs that dimension, review the instrumentation.

Therefore, an investigation goal should have two parts:

> Explain the source creating new series and identify the dimensions to keep so operations teams can continue detecting, isolating, and investigating incidents.

Aiming solely to make the number smaller can lead a team to delete a dimension needed for alerts. Accepting every tag "in case it might be useful" allows data to grow with no one accountable for its operational value.

A brief investigation ticket should state: which metric, when growth started, the unit being viewed, owning service, nearby changes, and operational questions to protect.

## 2. Metric name, tag value, series, and datapoint are four different concepts

Consider the following description:

```text
Metric name: checkout.queue.depth
Tags: env:lab, region:region-a, queue:payment
Consecutive measured values: 4, 6, 3, 8
```

In this simple model, values 4, 6, 3, and 8 are four points over time on the same identifier set. Changing measured values do not by themselves create four tag sets.

These concepts can be separated in a table:

| Concept | Example | Corresponding question |
|---|---|---|
| Metric name | `checkout.queue.depth` | Which quantity is being measured? |
| Tag key | `region` | Which dimension is used to distinguish? |
| Tag value | `region-a` | What is one specific value of that dimension? |
| Tag combination | lab / region-a / payment | Which identifier set actually appears? |
| Datapoint | Value 6 at time T | What value did the quantity have then? |

Under the cardinality-based pricing model, Datadog identifies a custom metric by metric name together with tag values, including host. Monthly usage uses the average of hourly distinct series counts; counting also depends on metric type and configuration. Thus, one metric name can correspond to many custom metrics. [Custom Metrics Billing Documentation](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

When recording evidence, state all dimensions considered. If an exercise considers only `env` and `region`, state that host and all other dimensions are ignored or held constant. Otherwise, readers might mistake the example number for full usage.

Also distinguish a tag with many values from data carrying high informational value. A unique `request_id` identifies a single request, yet if the job is merely summing errors by region, that identifier contributes nothing to the required aggregation.

## 3. Count observed combinations; do not multiply counts mechanically

The hypothetical dataset below considers only one metric name and two dimensions; all other attributes are held constant:

| Emitted point | `env` | `region` | Count value in example |
|---|---|---|---:|
| A | lab | region-a | 1 |
| B | lab | region-a | 1 |
| C | prod | region-a | 1 |
| D | prod | region-b | 1 |

There are two `env` values and two `region` values, yet only three identifier sets:

```text
lab, region-a
prod, region-a
prod, region-b
```

Point B shares the same identifier set as A. There is no lab/region-b combination in this set. Hence, `2 × 2 = 4` only describes combinations in a full Cartesian product model, not the combinations actually observed.

For an observed set S, the exercise's counting can be expressed as:

```text
Observation key = metric name + considered tag set
Series count in model = number of distinct keys appearing in S
```

This is a model for understanding combinations, not an implementation of Datadog's billing algorithm.

Adding `outcome` with two values can increase combinations if the same environment and region see multiple outcomes. Yet the increase depends on actual data. If one group only has success, you cannot fabricate failed entries into the data.

Multiplication helps forecast worst-case scenarios or design value domains, provided you state the assumption "every combination occurs." To evaluate an existing metric, prioritize observations and estimates grounded in the real dataset.

## 4. A tag with many values is not necessarily the first tag to drop

Consider the following hypothetical tag set:

| Host | Instance ID | Request ID |
|---|---|---|
| host-a | instance-a | req-001 |
| host-a | instance-a | req-002 |
| host-b | instance-b | req-003 |
| host-b | instance-b | req-004 |

Within this scope, host and instance have a one-to-one relationship. Dropping `instance_id` while keeping `host` and `request_id` does not merge two different requests into one set. Dropping `request_id` can merge the two rows of host-a into the same model key.

This example shows the need to distinguish:

- **Tag value count:** a per-key count.
- **Impact of dropping a tag:** how much the entire combination set changes.
- **Investigative value of a tag:** which questions remain or stop being answerable.

These three assessments can produce three different priority orders.

To reason about impact, pick a tag and imagine projecting the data onto the remaining dimensions. Rows differing only in the dropped tag will share the same key after projection. If every row still differs by another tag, the key count may not drop.

This also explains why dropping tags one by one may not reflect the impact of a group of changes. Two tags encoding the same identifier may need to be treated as a dependent group.

However, projection only addresses identifiers. How measured values combine after dropping a dimension still depends on metric type and meaning. Never use key-counting results as proof that aggregated values remain accurate; verify that separately.

## 5. Distinguish stable value sets from constantly churning value sets

Two tags both having 100 values in an hour can behave very differently:

| Hypothetical tag | First hour | Next hour | What to understand |
|---|---|---|---|
| `store_group` | 100 known groups | Same 100 groups | Stable value domain |
| `task_instance` | 100 ephemeral tasks | 100 new tasks | Continuously changing value set |
| `request_id` | One ID per request | New IDs keep accruing | Domain scales with request volume |
| `release` | A few releases | New values during rollouts | Grows with release events |

Do not conclude every dynamic tag must be deleted. Ephemeral tasks can be legitimate subjects of investigation. However, policy must state why task-level tracking is needed, for how long, and in which telemetry type.

A useful question is:

> If the system runs another week at the same business scale, will this tag's value set keep expanding with every event?

If yes, check whether the tag describes a group used for aggregation or a per-occurrence identifier.

A formal transformation also does not solve cardinality. Hashing each request ID into a different value still preserves roughly the same number of distinct values. Changing how an identifier is written does not reduce the number of groups.

Similarly, truncating strings arbitrarily can collide unrelated objects without creating meaningful groups. To group values, set rules grounded in operational questions—such as endpoint category, outcome group, or defined customer tier.

## 6. Pick a candidate in Metrics Catalog and open Cardinality Explorer

Metrics Catalog provides the metrics table, detail panels, and **Custom Metrics Tags Cardinality Explorer** to find tag keys tied to high or spiking cardinality. Value counts in the tags table help understand source structure; distinguish tags originally submitted from tags still configured as queryable. [Metrics Catalog Documentation](https://docs.datadoghq.com/metrics/catalog/).

Recommended workflow for learners:

1. Select the right organization and metric to investigate.
2. Record the time window and usage unit on screen.
3. Identify when growth started and noteworthy tags.
4. Inspect the structure of a few appropriately sanitized sample values.
5. Form a hypothesis about what generates the values.
6. Cross-check against application or infrastructure changes.
7. Draft a control plan and set of queries to protect.

This is a reasoning sequence; button names or UI placement are not required to stay identical.

A sufficiently concrete note might read:

```text
Metric: checkout.requests
Symptom: combination count rose after release T
Tag to investigate: route
New value pattern: /orders/<order_id>/confirm
Hypothesis: metric emitter uses raw request path
instead of normalized route name
Next evidence: inspect tag-emitting code and a small sample set
```

Do not turn "hypothesis" into "cause" merely because two charts rose together. A rollout can simultaneously scale replicas and change tagging. Find a change directly tied to the identifier set.

If expected features are not visible, verify metric type, permissions, and organization experience first. No configuration changes are needed to complete reading and hypothesis formation.

## 7. From suspect tag to verifiable root cause

A cardinality table points to where to look closely. To confirm the cause, connect observability data to where the metric is emitted.

Use this evidence chain:

```mermaid
flowchart LR
    A[Metric with growing series count] --> B[Noteworthy tag and value pattern]
    B --> C[Source emitting tag]
    C --> D[Code or config change]
    D --> E[Controlled test]
    E --> F[Post-change usage and queries]
```

In the `route` example, evidence could include:

| Observation | Inference that can be drawn |
|---|---|
| Values contain many different order IDs | Tag is carrying object identifiers |
| Metric-emitting code reads raw request path | Specific mechanism generates a wide value set |
| Previous version used route template | Change matches timing of the increase |
| Test data after normalization yields known routes | Hypothesis has verifiable results in test scope |
| Queries by endpoint category still return expected results | New representation still meets chosen needs |

Any single row alone may be insufficient. Linking them explains why the change created the impact.

If a metric arrives from multiple sources, separate sources during observation. Fixing one service does not ensure another worker or library was fixed too. An aggregate view can hide an older source continuing to emit uncontrolled tags.

If the source is not yet verified, record the gap explicitly:

> Not yet verified whether the tag is attached in the application, library, or collector. Not yet proposing removal across the entire namespace.

Documenting limitations prevents overly broad edits. It also points to the concrete next step instead of prolonging the investigation by opening more charts.

## 8. Normalize values into meaningful groups

One source-side fix is replacing per-event unique values with a stable group, provided that group serves operational questions.

Design examples:

| Hypothetical raw value | Expected grouped value | What remains answerable |
|---|---|---|
| `/orders/ORD-101/confirm` | `/orders/{order_id}/confirm` | Are errors rising for confirm operations? |
| `/orders/ORD-102/confirm` | `/orders/{order_id}/confirm` | Same operation group as above |
| `/orders/ORD-103/cancel` | `/orders/{order_id}/cancel` | How do cancel and confirm differ? |
| Arbitrary error messages | Defined error categories | Which error category is rising? |
| Filenames with timestamps | Job type or file type | Which job type is slow? |

This is an illustrative mapping table. For HTTP, take route templates from a known router mechanism whenever possible instead of guessing that every numeric segment or long string is an object ID.

An overly broad rule can collapse two endpoints with different meanings. An overly narrow rule can leak UUIDs, slugs, or query parameters. Test normal cases, error cases, unmatched routes, and new endpoints.

A descriptive data contract can read:

```text
Tag route:
- Obtain route name from router.
- Do not concatenate order_id or request_id into value.
- Unclassified cases use a defined fallback group.
- Fallback group has monitoring to catch misclassifications.
- Every new route must state which monitoring question it serves.
```

The fallback group must not become a bucket erasing all distinctions. If a large share of requests falls into `other`, series counts drop while the data becomes much less useful. Evaluate both classification accuracy and investigative utility.

Normalization is a data-model change. Check units, semantics, and dependent assets just as with any instrumentation change.

## 9. Separate aggregate metrics from identifiers used for investigation

Metrics are generally most valuable for comparing groups over time. Per-transaction identifiers often belong in more detailed event evidence, provided the system has storage and access paths meeting those needs.

Checkout design example:

```text
Metrics:
  payment counts by env, region, outcome, and operation type

Appropriately designed logs or traces:
  transaction ID, request ID, and context needed to investigate individual occurrences
```

This is a division of questions, not a requirement to send every identifier into logs or traces. Evaluate collection, sampling, retention, permissions, and searchability of the detailed path.

If a team drops `request_id` from a metric and says "when needed we can look up the trace," they must prove it on a test transaction set:

1. Correlation identifier or lookup method exists.
2. Evidence is collected within the agreed scope.
3. Evidence persists through the support window.
4. On-call has read permissions.
5. Retrieved contents suffice to answer the question.

Never make an unverified expectation the sole reason to strip a data dimension.

Some business needs genuinely require object-by-object comparison. In that case, define scope: all objects or a selected subset, continuous or on-demand queries, retention duration, and responsible owner. A different analytical model may be needed rather than pushing every identifier into every metric.

The goal is placing information where it creates clear value, with a verified access path.

## 10. Use Metrics without Limits to choose which tags remain queryable

Metrics without Limits lets you configure which tags remain usable in custom metric queries via Include or Exclude tags. Ingested and indexed are two separate parts: removing a tag from the queryable set does not mean the source stopped emitting that tag. Impact must be evaluated under the active usage model. [Metrics without Limits Documentation](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Compare two control approaches:

| Approach | Impact to evaluate | What to clarify |
|---|---|---|
| Fix emitter | Which data leaves the source | Deployment method, aggregation, and shared emitters |
| Configure queryable tags | Which dimensions remain queryable in platform | Which queries, monitors, and assets depend on that dimension |

The two approaches can complement each other. For example, queryable tag configuration can help control query indexing while app teams fix uncontrolled value generation. However, do not report reduced source data if only downstream query configuration changed.

Suppose the test metric carries tags:

```text
env, service, region, operation, outcome, request_id
```

An exercise proposal keeps dimensions serving operational comparisons while evaluating removing `request_id` from queryability. Before saving, the learner lists the question that will be lost:

> Can no longer use this metric to filter by a specific request ID.

If that was a required capability, resolve the need with an accepted design before making changes. If it was never a requirement of this metric, the proposal is easier to evaluate.

Include and Exclude differ in governance. Include requires knowing the exact dimensions to retain; Exclude requires continually monitoring new tags outside the exclusion list. Neither replaces identifying owners and intended uses.

## 11. Estimate impact and check dependent assets

An estimate helps evaluate options before applying them, yet remains an output grounded in tool data and assumptions. Record both the proposed configuration and the window used.

In Metrics Catalog, Related Assets helps identify dashboards, monitors, notebooks, or SLOs using the metric and related tags. The cardinality estimator for tag configurations currently requires metrics older than 48 hours; a new metric lacking an estimate does not mean zero impact. [Metrics Catalog Documentation](https://docs.datadoghq.com/metrics/catalog/).

A team-maintained dependency table might look like:

| Hypothetical asset | Tag usage | Pre-change assessment |
|---|---|---|
| Regional error dashboard | Group by `region` | Must preserve this capability |
| Single-env error monitor | Filter by `env` | Must verify condition stays valid |
| Rollout comparison notebook | Compare `version` | Must consult owner before dropping dimension |
| Internal tool API query | Filter by `operation` | Must confirm with consumer |
| Total requests chart | Does not group by identifier tag | May keep running despite losing a detail dimension |

The table lists example assets and does not guarantee automated tools discover every external dependency. Consult owners of scheduled queries, internal tools, and seasonal jobs.

Do not treat "not queried recently" as sole proof a metric or tag is useless. A reconciliation report may run only at period close; a recovery query may be used only during incidents.

Similarly, an aggregate chart still rendering a line does not prove underlying groups remain accurate. Meaningful verification opens queries with critical filters and group-bys, inspecting expected groups, values, and corresponding monitor states.

Estimate results should be recorded with clear units: "estimated indexed custom metrics" or "estimated points," never a generic label like "data reduction" for every case.

## 12. Dropping tags must preserve measurement meaning

Reducing distinct keys is only half the change. When multiple series collapse into one group, you must know which aggregation fits.

Consider a hypothetical example:

| Metric | Two per-instance values | Question after dropping instance |
|---|---|---|
| Event count in same window | 3 and 5 | Are these two disjoint event sets, making the sum 8? |
| Queue depth of two independent queues | 3 and 5 | Do we need total queued, average, or max? |
| Balance of one entity read by two sources | 3 and 3 | Are we double-measuring the exact same state? |
| p95 latency of two groups | 120 and 300 | Cannot treat the average of two p95s as overall p95 |

This table is a semantics exercise, not a description of a default Datadog aggregation function.

A collector-side modification must answer: by which operation are series combined, at what point in time, and with which metric type? Stripping a tag from text strings without redesigning aggregation can overlap data or destroy meaning.

Set three independent criteria:

```text
Identity:
  Do post-change groups have the intended structure?

Values:
  Does aggregation preserve the meaning of the measured quantity?

Usage:
  Do queries and alerts still answer the right questions?
```

Meeting only the identity criterion is insufficient for operational sign-off.

For host, container, or instance tags, determine specifically whether a metric measures an individual resource or an aggregatable business quantity. The same tag can be essential on infrastructure metrics yet unneeded on service-level aggregates.

Changing queryable tags via a platform feature does not replace semantic checks either. The metric owner must still define what results they need to see.

## 13. Check automatically added tags and shared sources

Not every tag is written right next to the metric-emitting call. Tags can come from Agent configuration, integrations, container environments, or library tagging hooks.

Datadog provides settings such as `DD_CHECKS_TAG_CARDINALITY` and `DD_DOGSTATSD_TAG_CARDINALITY` to control tag cardinality levels for their respective paths. Do not flip these settings as a blanket cost switch without knowing which tags are affected. [Assigning Tags Documentation](https://docs.datadoghq.com/getting_started/tagging/assigning_tags/).

A tag-source map can record:

| Where added | Question to check |
|---|---|
| Application code | Are identifiers or free text concatenated into tags? |
| Shared library | Did a change cause multiple services to emit a new tag? |
| Agent or integration | Are automatic host, device, or resource dimensions added? |
| Containers and orchestration | Are ephemeral labels injected into many metrics? |
| Collector or transform step | Does it duplicate, rename, or derive dimensions from event payloads? |
| Metrics generated from other telemetry | Which fields are selected as metric dimensions? |

This is a checklist of places to ask in an architecture; a concrete system may use only a subset.

If many metrics suddenly grow `container_id` after a config change, investigation differs from one metric emitting `request_id`. The former points toward shared tag-injection sources; the latter points toward specific instrumentation.

For shared changes, start with a defined group. Reducing series on a business metric does not guarantee infrastructure metrics can drop the same tag. Distinguish service-aggregation needs from locating a troubled resource.

Investigation findings should state scope too: "tag added by library X across three services," instead of just "remove tag X." Scope identifies implementers and assets needing verification.

## 14. Lower cardinality is not yet a monetary conclusion

Cardinality analysis explains data structure. Cost conclusions require usage model, unit, measurement period, and contract terms.

For organizations using Metric Name Pricing, Datadog switches certain charts and estimates from timeseries to point volume. Old cardinality-based estimated usage metrics no longer serve as the usage source for that model. Therefore, confirm whether you are viewing series counts, datapoints, or metric names before comparing. [Metrics Experience Changes for Metric Name Pricing](https://docs.datadoghq.com/metrics/guide/metric_name_pricing_experience/).

The following hypothetical report illustrates interpretation:

| Defined measure | Before | After |
|---|---:|---:|
| Tag sets in fixed sample | 20,000 | 200 |
| Total business events in sample | 20,000 | 20,000 |
| Route groups needed for monitoring | 8 | 8 |
| Actual period dollar amount | Pending | Pending |

From this, you can state the transformation cut tag sets in the sample by 99%, while example event counts and monitored route groups stayed unchanged.

You cannot yet state the bill dropped 99%. The table lacks unit prices, omits other metrics, excludes the full period, and has not verified usage impacts outside the sample. Nor does it show whether detailed queries still meet needs.

A decision-ready report should separate:

1. **Structural impact:** how series counts or dimensions changed.
2. **Operational impact:** whether required questions remain answerable.
3. **Usage impact:** how meters of the active model changed.
4. **Financial impact:** what actual or grounded estimated costs changed.

If data is incomplete in one part, mark "unverified" instead of filling blanks with the same percentage from another part.

## 15. Design a verifiable change

A small change should define criteria before applying. For `checkout.requests`, write a hypothetical ticket:

```text
Problem:
  route contains order IDs and generates many new values.

Test scope:
  lab environment, one application version, one metric.

Change:
  use route template obtained from the router.

Expectation:
  route group count stabilizes around endpoint set;
  still distinguishes confirm and cancel;
  still computes total events and errors by region.

Evidence:
  pre-known test dataset;
  before and after queries;
  usage indicator with units;
  start timestamp of change.

Stop condition:
  loss of critical group, miscounts, or broken protected monitor.
```

This ticket describes goals and verification, not a deployment command.

When authorized to practice on a system, evaluate the new flow using data after the change timestamp. A window mixing old and new tag structures can make viewers think the change failed or show temporary spikes hard to explain.

Also check for comparable load. If data drops while business traffic also drops, do not attribute the full drop to the tag fix.

An acceptance table should have two sections:

| Section | Contents |
|---|---|
| Structure and usage | Which tags remain, where new values group, which usage units changed |
| Observability function | Totals, groupings, ratios, monitors, and detailed investigation paths |

Never use configuration rollback as an excuse to skip verification. Rollback can restore how new data is emitted, yet it cannot recreate dimensions dropped during the test window. Small scope limits the impact of unknowns.

## 16. Prevent recurrence with tag contracts and owners

After resolving a spike, turn the lesson into a rule with an accountable owner. Fixing one metric and stopping lets new libraries or services reintroduce similar identifiers into another tag.

Datadog provides governance guidance covering usage visibility, accountability, action, and prevention. Cardinality Explorer is a tool within that workflow, not a substitute for data-decision owners. [Best Practices for Custom Metrics Governance](https://docs.datadoghq.com/metrics/guide/custom_metrics_governance/).

A hypothetical tag contract for payment metrics:

| Tag | Expected value domain | Purpose | Owner |
|---|---|---|---|
| `env` | Agreed environment list | Separate operational scope | Platform team |
| `region` | Deployment region list | Isolate regional faults | Operations team |
| `operation` | Defined operation types | Compare behavior | Application team |
| `outcome` | Controlled outcome groups | Count and alert on errors | Application team |
| `version` | Values per release convention | Correlate rollouts | Release team |

Contracts must also specify handling for unknown values, approvers for new dimensions, and evidence of usage need. Avoid having only a long forbidden list without a reasonable path to propose exceptions.

When applying policy to a group of metrics, Tag Indexing Rules support scoping by name or prefix and previewing affected metrics. Review scope, exceptions, and existing configurations before saving. [Tag Indexing Rules Documentation](https://docs.datadoghq.com/metrics/guide/tag-indexing-rules/).

A prefix can span diverse quantities with differing needs. Therefore, do not infer "same namespace means drop the same tags everywhere." Inspect metric groups, emitters, and critical queries inside that scope.

Monitor recurrence via signals such as spiking value counts, growing fallback groups, or usage shifts after rollouts. Choose metrics and thresholds based on your organization's real usage curves; illustrative thresholds in a lesson are not universal limits.

## 17. Practice: investigate a metric and verify an option

This exercise can be completed entirely on paper using the dataset below. If you have access to a permitted Datadog environment, compare the reading and design workflow on a test metric; production changes are not required.

### Hypothetical dataset

Hold metric name, host, observation window, and any attributes absent from the table fixed. Each row is one count event equal to 1:

| Row | `region` | `route` | `outcome` | `request_id` |
|---|---|---|---|---|
| 1 | region-a | /orders/101/confirm | success | req-001 |
| 2 | region-a | /orders/102/confirm | success | req-002 |
| 3 | region-a | /orders/103/confirm | failed | req-003 |
| 4 | region-a | /orders/104/cancel | success | req-004 |
| 5 | region-b | /orders/105/confirm | success | req-005 |
| 6 | region-b | /orders/106/confirm | failed | req-006 |
| 7 | region-b | /orders/107/cancel | success | req-007 |
| 8 | region-b | /orders/108/cancel | success | req-008 |

Operational requirements for the exercise: count total events, count errors by region, and distinguish confirm vs. cancel operations. Looking up request IDs via metrics is not required.

### Step 1: count and state hypotheses

In this set:

- 2 `region` values.
- 8 raw `route` values.
- 2 `outcome` values.
- 8 `request_id` values.
- 8 distinct tag sets.

The last item is not calculated as `2 × 8 × 2 × 8`. It is counted from the eight rows that actually occur.

Hypothesis to record: raw routes and request IDs are injecting per-event identifiers into the metric. Inspect emitting code and grouping design before deciding which change fits.

### Step 2: test each option on the model

**Option A: drop request ID only, keep raw route.**

Every row still has a unique route. Thus, in the sample set, the distinct count stays 8.

**Option B: normalize route only, keep request ID.**

Changing route to `/orders/{order_id}/confirm` or `/orders/{order_id}/cancel` leaves request IDs distinct. Distinct count stays 8.

**Option C: normalize route and drop request ID from the model's dimensions.**

Rows merge into six groups:

| Region | Operation type | Outcome | Count |
|---|---|---|---:|
| region-a | confirm | success | 2 |
| region-a | confirm | failed | 1 |
| region-a | cancel | success | 1 |
| region-b | confirm | success | 1 |
| region-b | confirm | failed | 1 |
| region-b | cancel | success | 2 |

Total count remains 8; each region has one failed event. Model tag sets drop from 8 to 6, or 25%.

This is a mathematical result for the sample set and stated count aggregation. It does not predict a real metric will drop exactly 25% in usage or cost.

### Step 3: evaluate remaining needs

For Option C, answer:

1. Can confirm and cancel still be distinguished?
2. Can errors still be counted per region?
3. Can `req-003` be found using the transformed metric?
4. Does losing capability #3 align with the stated requirements?
5. If real operations needed `req-003`, which evidence path must be designed and verified?

Questions 1–2 are satisfied in the grouped table. Question 3 is not satisfied by this metric. Question 4 depends on agreed requirements; in this exercise, individual request lookup is outside the metric's requirements.

### Step 4: compare against Cardinality Explorer usage

If a corresponding test metric exists, learners record name, timeframe, and notable tags from the tool, then compare with the model. Record current queryable configuration before reading a new estimate.

Do not force tool numbers to match the exercise if real data adds hosts, sources, or different observation intervals. The task is explaining differences and identifying what data was included.

Finished deliverables include: counting table, source hypothesis, one option, list of still-answerable questions, and an appropriate usage verification plan.

## 18. Self-assess investigation results

**Cardinality Explorer shows a tag with very many values. Can it be removed right away?**

You must check which questions the tag serves, how it correlates with other tags, and which assets depend on it. Value counts identify candidates; changing configurations still requires usage value and impact evidence.

**Dropping a high-cardinality tag did not lower series count—is the tool broken?**

Not necessarily. Other tags may still distinguish the rows. Also check whether you are viewing ingested or indexed, the time window, and applied configuration. The route/request ID exercise illustrates how a single isolated change may fail to merge keys.

**Is sending more datapoints on the same tag set the same as increasing cardinality?**

These are two different dimensions. Datapoints over time and distinct identifier sets must be read in separate units. Usage impact depends on the active model; do not carry rules from one model over to another.

**Does hashing request ID solve one tag value per request?**

If each ID still maps to a distinct value, group counts stay nearly unchanged. You must change the grouping method or where identifiers are stored, not just string formatting.

**Is a global dashboard still running after dropping a tag enough for sign-off?**

Not enough. Check queries with filters, group-bys, monitors, SLOs, and dependent workflows within the change scope. The aggregate line can remain while a critical isolation dimension disappeared.

**What makes an investigation conclusion actionable?**

It must state the metric and time range, relevant tags, value-generating source, control plan, observability capabilities to protect, and usage to measure. If any part remains unverified, state that explicitly rather than turning hypotheses into facts.

Effective cardinality control keeps valuable dimensions, explains resulting combinations, and verifies both usage and investigative capability after changes.

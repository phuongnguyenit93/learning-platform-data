# Checking Changes in Names, Tags, Units, and Published Data Before Upgrading

Metrics form a data contract between the application, the collection system, and data consumers. Dashboards, alerts, recording rules, and reports all depend on meter names, data types, tags, units, and how the exporter publishes samples. A code change might not break the application yet still leave dashboards empty, prevent alerts from firing, or merge two versions into a semantically invalid time series.

Before upgrading Micrometer, Spring Boot, an exporter, or instrumentation, inspect the current metric contract and compare it against the post-upgrade contract. The goal is to identify which changes are compatible, which create new series, and how to transition dashboards and queries without losing observability during rollout.

## 1. What Does a Metric Contract Include?

A meter is more than just a name. When evaluating changes, examine every attribute that affects identity and how data is interpreted:

| Attribute | Question to answer | Example |
| --- | --- | --- |
| Name | Does the canonical name change? | business.checkout.duration |
| Type | Counter, Gauge, Timer, or DistributionSummary? | Timer |
| Tags | Do keys/values change, get removed, or get added? | outcome=success |
| Base unit | What unit is the quantity measured in? | seconds, bytes |
| Description | Does the business meaning remain accurate? | Time to complete checkout |
| Distribution | Do histograms, percentiles, and SLO boundaries change? | 100 ms, 300 ms, 1 s |
| Naming convention | How does the exporter normalize the name? | business_checkout_duration_seconds |
| Temporality | Is the data cumulative or delta? | cumulative counter |
| Publication | Do the endpoint, protocol, and resource attributes change? | /actuator/prometheus |

Meter identity in a registry is typically based on the name and tag set. The same name with different tag keys or tag values creates a different series. A meter with the same identity whose type or semantics change can cause collisions or make data impossible to interpret consistently.

The metric contract should be managed like an API contract: with an owner, documentation, controlled changes, and compatibility testing.

## 2. Inventory the Metric Schema Before Upgrading

Before modifying dependencies or instrumentation code, capture a baseline of the current version:

1. List of meter names.
2. Meter types and base units.
3. Tag keys along with representative values.
4. Descriptions and business meaning.
5. Histogram buckets, percentiles, and SLO boundaries.
6. Metric names after each exporter's NamingConvention.
7. Publication endpoints or protocols.
8. Dashboards, alerts, recording rules, and queries referencing them.

You can list meters in the registry in a development environment:

~~~java
registry.getMeters().stream()
    .map(Meter::getId)
    .sorted(Comparator.comparing(Meter.Id::getName))
    .forEach(id -> System.out.println(
        id.getName() + " " + id.getType() + " " + id.getTags()
    ));
~~~

This snippet illustrates an in-memory inventory. For running systems, Actuator Metrics or the exposition endpoint provides a view closer to the data operators actually consume.

Prometheus endpoint:

~~~text
GET /actuator/prometheus
~~~

Actuator Metrics endpoint:

~~~text
GET /actuator/metrics
GET /actuator/metrics/business.checkout.duration
~~~

These two endpoints serve different purposes. The Metrics endpoint lets you look up a meter by its canonical Micrometer name; the Prometheus endpoint shows names and labels after applying the Prometheus NamingConvention. Do not take a name from one endpoint and assume the name at the other endpoint is identical.

## 3. Check Meter Name Changes

Renaming a meter changes its identity and typically creates a new time series in the backend. For example:

| Before upgrade | After upgrade | Impact |
| --- | --- | --- |
| orders.created | business.orders.created | Old queries no longer see the new series |
| http.client.requests | http.client.request | Dashboards may lose data if querying only the old name |
| checkout.duration | business.checkout.duration | New name requires updating alerts and recording rules |

Micrometer's canonical name and the name exported to the backend can differ because of NamingConvention. Prometheus typically converts dots to underscores and appends appropriate unit or type suffixes. Therefore, when upgrading a registry/exporter, check both layers:

- The canonical name registered in code.
- The actual name in exposition or the backend.

Do not rename a metric merely to make it look nicer without a clear benefit. If a rename is necessary, identify which dashboards and consumers use the old name, and plan a transition.

### Renaming While Preserving Semantics

If the new name is simply a new label for the same quantity, you can publish both names during a transition period or create a compatibility recording rule in the backend. Do not sum old and new data together if both measure the same event; doing so will double-count.

A safe transition approach:

1. Confirm the old and new names measure the same quantity.
2. Ensure the two meters are not both counting one event into the same aggregated query.
3. Update dashboards to prefer the new name with a fallback to historical data if needed.
4. Maintain compatibility queries while old data remains within retention.
5. Remove the old name once consumers have migrated and retention no longer requires the old series.

If the semantics change—for example, the old meter counted created orders while the new meter counts orders accepted after a risk check—use a new name and a new description. Do not treat two series as equivalent merely because they share the same unit.

## 4. Check Tag Key Changes

Tag keys are part of the schema. Renaming a key can produce a different series:

| Before | After | Consequence |
| --- | --- | --- |
| status=200 | http.status=200 | Queries filtering on status no longer match |
| env=production | environment=production | Dashboards may split into two groups |
| result=ok | outcome=success | Grouping/filtering and mappings must be updated |

A new tag key does not automatically replace an old key in stored data. During rollout, old instances may emit the old key while new instances emit the new key.

Verify:

- Are tag keys spelled accurately with consistent casing?
- Do tag values keep the same vocabulary?
- Did any tag shift from low-cardinality to high-cardinality?
- Was any tag removed, causing previously separated series to collapse together?
- Does a new tag increase the total number of series?
- Does the naming convention or exporter rename tags?

If a key must be renamed, use a compatibility window. You can add the new key in instrumentation or normalize it in the collector/query, then migrate consumers, and finally remove the old key.

Do not keep two keys for compatibility if they can hold conflicting values. For instance, `status=200` and `outcome=error` on the same sample make it unclear to dashboard users which dimension is authoritative. Define mapping rules and an authoritative source.

## 5. Check Tag Value Changes

Keeping the same tag key while changing the vocabulary is also a contract change:

| Old value | New value | Issue to address |
| --- | --- | --- |
| ok | success | Queries and dashboards filtering on ok |
| fail | error | Requires mapping or query migration |
| prod | production | May create two environment groups |
| GET | get | Backends are case-sensitive on values |

Tag values should form a finite, stable, and unambiguous set. Do not casually change capitalization, hyphens, or spelling across releases.

If you change the vocabulary, inventory the values currently emitted, define a one-to-one or many-to-one mapping, and update queries. Merging several old values into a single new value can reduce historical granularity.

Do not place dynamic data such as user IDs, order IDs, request IDs, exception messages, or full URLs into tags. A seemingly small change, such as switching from a URI template to a raw URL, can cause cardinality to grow with request volume.

## 6. Check Tag Additions/Removals and Cardinality Impact

Each combination of meter name and tag values can produce a time series. Adding a tag can multiply the series count; removing a tag can merge series that were previously distinct.

Suppose a meter has:

- 4 channel values.
- 5 outcome values.
- 3 regions.

The maximum number of combinations is 4 × 5 × 3 = 60 series per instance and meter name, excluding any other identifying tags.

Before adding a tag:

1. Estimate the number of possible values.
2. Calculate the multiplicative impact with existing tags and instance count.
3. Confirm the tag is genuinely needed for queries or alerts.
4. Confirm the tag does not contain per-request identifiers.
5. Evaluate memory, scrape payload, ingestion, and storage costs.

When removing a tag, check whether series will merge and whether queries can still break down data along the former dimension. Do not assume removing a tag is harmless simply because cardinality decreases.

## 7. Check Unit and Base Unit Changes

The unit must reflect the measured quantity. Micrometer Timers measure durations and exporters may normalize them to the backend's unit; DistributionSummary can describe bytes, items, or payload sizes.

Example of the same duration quantity:

| Representation | Equivalent value |
| --- | ---: |
| 250 milliseconds | 250 ms |
| 0.25 seconds | 0.25 s |
| 250000 microseconds | 250000 µs |

These values are physically equivalent but cannot be compared directly unless queries convert units. When changing from milliseconds to seconds, verify:

- Code records durations using an API with explicit units.
- Meter base unit and descriptive metadata.
- Exported backend name, especially suffixes like `_seconds` or `_bytes`.
- Dashboards divide/multiply by the proper factor.
- Alert thresholds are converted accordingly.
- Recording rules and SLOs use the same unit.

Example Timer declaration:

~~~java
Timer.builder("business.checkout.duration")
    .description("Time to complete checkout")
    .register(registry)
    .record(() -> checkoutService.execute(command));
~~~

Timer accepts durations via Micrometer's API and the registry exports in the unit dictated by the backend. For Prometheus, Timers are typically represented in seconds. Do not manually multiply or divide values before recording if the registry already normalizes units.

Example DistributionSummary with a base unit:

~~~java
DistributionSummary payloadSize = DistributionSummary.builder(
        "http.request.payload.size"
    )
    .baseUnit("bytes")
    .description("Request payload size")
    .register(registry);

payloadSize.record(payloadBytes);
~~~

When changing the base unit or changing recording from bytes to kilobytes, convert the input values and update the contract. Changing only the base unit metadata without converting recorded values will scale the data incorrectly.

## 8. Check Meter Type Changes

Changing the type is often more dangerous than renaming because users may treat the same name and tags as representing the same quantity:

| Before | After | Risk |
| --- | --- | --- |
| Counter | Gauge | Shifts from cumulative total to current state |
| Timer | DistributionSummary | Loses time semantics and unit normalization |
| Gauge | Counter | No longer reflects current state |
| Timer | Timer with changed boundary | Name stays the same while duration meaning changes |

Do not change the type under the same metric contract without a plan. If the nature of the quantity changes, pick a new name and update descriptions, queries, dashboards, and alerts.

For example:

- Counter is suited for counting how many times an event occurs.
- Gauge is suited for reading state at the time of observation.
- Timer is suited for measuring duration and providing count/total time/distribution.
- DistributionSummary is suited for measuring the distribution of numeric values such as payload size.

Timer and DistributionSummary can both produce count, sum, and histograms, but their semantics and units differ. Do not substitute one for the other merely because their exposition structures look similar.

## 9. Check Histograms, Percentiles, and SLO Boundaries

Histograms are a critical part of the metric schema. Changing percentile histograms, bucket boundaries, or SLO boundaries can affect p95/p99 queries and alerts.

Example configuration:

~~~java
Timer.builder("business.checkout.duration")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

Before upgrading, compare:

- Are histograms enabled in both versions?
- Are bucket boundaries identical?
- Are SLO thresholds preserved?
- Did client-side percentile configuration or windows change?
- Did the exporter change histogram type or bucket naming?
- Do queries aggregate buckets before computing quantiles?

With Prometheus classic histograms, buckets are represented as series with an `le` label. To compute a service-wide quantile, aggregate compatible buckets first:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, version) (
    rate(business_checkout_duration_seconds_bucket[5m])
  )
)
~~~

Do not average per-instance p95 values to infer a service-wide p95.

### When Buckets Change Between Versions

If old instances emit buckets at 100 ms, 300 ms, 1 s and new instances emit 200 ms, 500 ms, 2 s, aggregated queries may lack required buckets or produce an inconsistent distribution. During rollout:

1. Keep common buckets if possible.
2. If schemas are incompatible, separate queries by version or schema.
3. Do not merge two distributions as if they shared the same configuration.
4. Switch dashboards only after all instances use the new schema.
5. Record the cutover timestamp for accurate historical comparison.

## 10. Check NamingConvention and Exposition Data

Micrometer keeps canonical names at the API layer; each registry applies a NamingConvention to emit backend-appropriate names. As a result, one meter name may have different representations in Prometheus, Graphite, or another system.

Example canonical name:

~~~text
business.checkout.duration
~~~

Example Prometheus exposition normalizing name and unit:

~~~text
business_checkout_duration_seconds_count
business_checkout_duration_seconds_sum
business_checkout_duration_seconds_bucket
~~~

The exact name depends on meter type, base unit, registry version, and the active convention. Capture actual exposition as evidence rather than guessing suffixes.

Verify before and after upgrading:

- Normalized metric names.
- Suffixes for counters, timers, and histograms.
- Tag keys after conversion.
- Escaping or normalization of special characters.
- Collisions where two canonical names map to the same backend name.
- HELP/TYPE/UNIT metadata if supported by the backend.

Two distinct canonical meters can normalize to the same name in a backend. This is why inspecting exposition—not just `Meter.Id` entries in the registry—is essential.

## 11. Check Publication Data: Endpoint, Protocol, and Resource

An upgrade can alter how data is published:

| Mechanism | What to verify |
| --- | --- |
| Prometheus scrape | Endpoint, content type, metric names, labels, and scrape target |
| OTLP metrics | Endpoint, HTTP/gRPC protocol, resource attributes, and temporality |
| StatsD | Host/port, flavor, prefix, and flush interval |
| JMX | ObjectName, attribute names, and exporter mapping |
| Step registry | Step interval, scheduler, and publish timing |

Do not merely verify that the application registers meters. Confirm that data actually leaves the registry in the format the backend expects.

For Prometheus, check the endpoint:

~~~bash
curl -i http://localhost:8080/actuator/prometheus
~~~

For OTLP, verify the receiver endpoint, protocol, TLS/authentication, and export logs. HTTP endpoints and gRPC endpoints cannot be swapped simply by changing the port.

For push/step registries, verify the flush schedule and publish timing. Data may not appear immediately when a Counter increments or a Timer stops if the registry buffers data per step.

## 12. Cumulative vs. Delta Temporality

Some exporters/backends represent data cumulatively, while others use deltas per interval. This is a semantic difference, not just a formatting difference.

| Temporality | Meaning | Note |
| --- | --- | --- |
| Cumulative | Accumulated value since the series start | Requires handling resets on process restart |
| Delta | Value produced during one time interval | Must sum intervals properly to avoid double-counting |

When upgrading an exporter or collector, verify:

- Does output temporality change?
- Does the collector convert between delta and cumulative?
- Does resource identity stay stable across exports?
- Does a restart produce a reset or a new start timestamp?
- Does the backend understand the data type and aggregation temporality?

Do not apply queries written for cumulative counters directly to delta data unless the backend performs appropriate conversion. Doing so can cause incorrect rates or double counting.

## 13. Assess Impact on Dashboards, Alerts, and Recording Rules

Inventory every consumer of metrics before changing a schema:

- Dashboard panels and template variables.
- Alert rules and thresholds.
- Recording rules.
- SLO/error budget calculations.
- Metrics-based autoscaling rules.
- Operational reports or external data pipelines.

A tag change can break query matching. A unit change can shift thresholds by a factor of 1000. A type change can invalidate rates or aggregations.

Create a mapping table:

| Current consumer | Old metric | New metric | Action |
| --- | --- | --- | --- |
| Checkout latency dashboard | checkout_duration_seconds | business_checkout_duration_seconds | Update query and unit |
| Error rate alert | requests_total{status="5xx"} | http_requests_total{outcome="error"} | Map tags and verify semantics |
| Throughput recording rule | orders_created_total | business_orders_created_total | Update name, preserve rate window |

The names in this table are examples. Build the mapping using your system's real names. Do not update queries by guessing naming conventions.

## 14. Safe Transition Strategies

Not every change requires dual-publishing. Choose a strategy based on compatibility and how consumers can be updated.

### Keep the Contract Unchanged

If an upgrade does not change metric names, types, tags, units, distributions, or exposition, simply verify the contract and confirm post-upgrade data matches.

### Time-Bounded Dual-Publish

If a name or tag changes while semantics stay the same, you can emit both old and new schemas for a period:

1. Define the new metric while retaining the old metric.
2. Ensure both meters do not cause an aggregated query to double-count.
3. Migrate dashboards, alerts, and consumers to the new metric.
4. Compare both sides over a sufficiently long window to verify equivalence.
5. Stop the old metric once consumers have migrated.

Dual-publishing increases series count and ingestion cost. Keep it only as long as necessary and set a sunset date.

### Versioned Cutover

If both schemas cannot be emitted simultaneously, attach a version to the data and split queries by version. Once rollout finishes, update dashboards to use the new schema and keep historical queries for older data.

### Semantic Changes

If the new metric measures a different quantity, create a new metric name, new description, and new queries. Do not dual-publish them as two names for the same quantity if they are not equivalent.

## 15. Test the Metric Contract Before Rollout

You can assert `Meter.Id` in the registry:

~~~java
Meter meter = registry.find("business.checkout.duration")
    .tag("outcome", "success")
    .timer();

assertThat(meter).isNotNull();
assertThat(meter.getId().getName())
    .isEqualTo("business.checkout.duration");
assertThat(meter.getId().getTag("outcome"))
    .isEqualTo("success");
~~~

Check Prometheus exposition:

~~~java
String exposition = prometheusRegistry.scrape();

assertThat(exposition)
    .contains("business_checkout_duration_seconds_count")
    .contains("outcome=\"success\"");
~~~

This illustrates a contract check for a specific registry. Tests must use the same registry/exporter type as production to verify naming conventions and exposition.

### Comparing Baseline with Candidate

In an upgrade pipeline, you can save a metric schema snapshot from the current version and compare it against the candidate:

| Check | Expected outcome |
| --- | --- |
| Meter names | Unchanged outside the approved migration list |
| Meter types | Unchanged outside intentional changes |
| Tag keys | No missing keys or unexpected additions |
| Tag values | Controlled vocabulary |
| Units | Same quantity and scale |
| Histogram | Boundaries and SLOs reconciled |
| Exposition | Expected names, suffixes, and labels |
| Endpoint | Scrape/export works |
| Query | Dashboards/alerts return accurate data |

You do not necessarily need to snapshot every dynamic meter in a production application. Focus on critical metric contracts: request rate, error rate, latency, saturation, and business metrics used for SLOs.

## 16. Step-by-Step Upgrade Workflow

1. Record the current Micrometer, Spring Boot, registry, and exporter versions.
2. Collect the metric schema from both the registry and exposition.
3. Inventory dashboards, alerts, recording rules, and external consumers.
4. Review dependency release notes and migration notes to identify potentially impactful changes.
5. Run the candidate application in a test environment with the same metrics configuration.
6. Compare names, types, tags, units, histograms, and temporality.
7. Verify the publication endpoint or protocol.
8. Run query/dashboard tests against candidate data.
9. Deploy a canary or small group of instances.
10. Compare throughput, latency, error rate, cardinality, and export failures.
11. Migrate consumers per the dual-publish or versioned cutover plan.
12. Monitor post-rollout and remove compatibility paths at the end of the window.

## 17. Rollback and Handling Incorrect Post-Upgrade Data

If empty dashboards, missing labels, or wrong units are discovered after rollout:

- Determine whether the fault lies in instrumentation, registry, exporter, collector, or query.
- Compare exposition from old and new instances.
- Check which instances are emitting which schema.
- Verify unit conversions and histogram boundaries.
- Restore compatible exporter configuration or metric schema if possible.
- Roll back the application if semantics are wrong and no safe consumer-side fix exists.
- Preserve old data for comparison; do not hastily delete historical series or dashboards.

Rolling back code does not delete new series already ingested by the backend. Dashboards must continue handling data from both versions while they coexist.

If the change only affected names/tags and data is stored separately, compatibility queries can be maintained. If units or semantics were wrong, avoid combining old and new data in the same calculation without normalization.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking only that code compiles | Dashboards may lose series after deploy | Inspect actual exposition |
| Renaming a meter without updating queries | Dashboards/alerts have no data | Map consumers before migration |
| Changing tag keys/values without a transition period | Series split or queries drop data | Standardize vocabulary and cut over cleanly |
| Changing unit while keeping old threshold | Alerts misfire by a scale factor | Convert units and thresholds together |
| Changing Timer to DistributionSummary | Loses time semantics | Evaluate type and use a new metric name |
| Changing histogram buckets mid-rollout | Aggregated quantiles become unreliable | Keep a common schema or split queries by version |
| Dual-publishing and then summing both meters | Double-counts the same event | Select only one source per query |
| Testing only with SimpleMeterRegistry | Misses NamingConvention/exporter differences | Test with the production registry/exporter |
| Ignoring temporality | Incorrect rate or increase calculations | Verify cumulative/delta end-to-end |
| Deleting old metrics immediately upon new release | Loses comparison and rollback capability | Keep a time-bounded compatibility window |

## 19. Pre-Upgrade Checklist

- [ ] Saved baseline of metric names, types, tags, and units.
- [ ] Verified both canonical meter names and exposition names.
- [ ] Reconciled tag keys, tag values, and cardinality.
- [ ] Confirmed types and semantics did not change unintentionally.
- [ ] Checked base units, scaling, and thresholds.
- [ ] Compared histogram buckets, percentiles, and SLO boundaries.
- [ ] Checked cumulative/delta temporality.
- [ ] Verified endpoint, protocol, authentication, and export receiver.
- [ ] Mapped dashboards, alerts, recording rules, and consumers.
- [ ] Chose between keeping contract, dual-publishing, or versioned cutover.
- [ ] Verified no queries double-count during the transition period.
- [ ] Executed metric contract tests and exposition tests.
- [ ] Defined canary signals and rollback criteria.
- [ ] Set a sunset date for removing old metrics/schemas.

An upgrade is safe for observability only when post-upgrade data retains its meaning and is published under a contract that consumers understand. Check names, types, tags, units, histograms, temporality, and exposition before deploying; then migrate dashboards and alerts on a time-bounded schedule. Comparing the baseline with the candidate at both the registry and endpoint levels catches schema changes before they become operational incidents.

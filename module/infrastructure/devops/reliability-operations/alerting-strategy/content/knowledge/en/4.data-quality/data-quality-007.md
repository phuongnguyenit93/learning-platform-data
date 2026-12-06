# Evaluating Coverage by Service, Region, and User Cohort

An alerting system can work accurately on the metrics it receives and still miss a critical slice of the service. For example, a checkout dashboard might show normal overall error rates while one deployment region stops emitting telemetry, or a specific user cohort consistently hits errors masked by high traffic from another segment. Data quality assessment must therefore answer not only whether incoming data is valid, but also whether telemetry covers all services, regions, and user cohorts that need protection.

In `DEVOPS_ALERTING_STRATEGY`, coverage ensures that SLIs, SLOs, and alerts accurately reflect service health across the committed scope. An aggregate number is trustworthy only when you know which components contribute to it, which ones are missing, and whether data is fresh and representative. This lesson explains how to define expected scope, measure coverage across dimensions, validate telemetry quality, and detect blind spots within the monitoring pipeline itself.

## 1. What Coverage Means in Operational Monitoring

Coverage indicates what fraction of the intended monitoring scope has the required signals at sufficient quality for decision-making. This scope usually spans three primary dimensions:

- **Service:** APIs, workers, jobs, platform components, or business capabilities requiring monitoring.
- **Region:** regions, zones, clusters, or deployment locations serving users.
- **User cohort:** operationally meaningful segments such as customer tier, service plan, client platform, or business flow.

For example, a payment service runs in three regions serving two customer tiers. With only a service-wide aggregate metric, operations sees overall error rates but cannot tell when one region loses connectivity or one customer tier fails exclusively. Multi-dimensional coverage exposes those blind spots.

Do not equate coverage with raw metric count. A service emitting hundreds of infrastructure metrics yet lacking a transaction success rate still fails user-centric monitoring. Conversely, a small service with fewer metrics—yet complete SLIs, fresh data, and tested alerting paths—can achieve strong coverage.

To avoid confusion, separate these coverage layers:

| Layer | Question | Example Evidence |
| --- | --- | --- |
| Scope coverage | Which components must be monitored? | Catalog of services, active regions, and supported user cohorts |
| Instrumentation coverage | Do components emit the needed signals? | SLI metrics and required labels emitted by apps or probes |
| Collection coverage | Do signals reach metrics/logs/traces backends? | Targets scraped, data ingested, and no abnormal gaps |
| Semantic coverage | Is data sufficient to compute SLIs accurately? | Consistent numerators, denominators, units, and labels |
| Alerting coverage | Do signals have rules aligned with operational goals? | Rules with appropriate thresholds, windows, severities, and triggers |
| Response coverage | When issues arise, do alerts reach the right responders with guidance? | Valid routing, on-call rotation, runbooks, and delivery tests |

A data cell should only count as fully covered when it satisfies the criteria for the layer under evaluation. Having a metric without an owner or alert route may count as instrumented and collected, but not full operational coverage.

## 2. Defining Expected Scope Before Computing Ratios

To measure coverage accurately, you first need the denominator: what ought to be monitored. You cannot derive the expected inventory solely from collected telemetry, because components that lose telemetry vanish from both numerator and denominator, creating artificially high coverage percentages.

Draw the expected scope from an authoritative source such as a service catalog, deployment manifests, or a product catalog verified by owners. Each entry should specify at least:

- Stable service ID and display name; avoid using pod names or hostnames as service identities.
- Owning team, criticality tier, and associated user journeys.
- Active or committed regions/clusters.
- User cohorts or business flows requiring separate SLI tracking.
- Required SLIs and component signals needed to compute them.
- Applicable environments, lifecycle status, and effective start/end dates.

Not every `service × region × cohort` combination is valid. A service may not be deployed in a given region, or a cohort might not use a particular feature. Build an explicit list of **expected** combinations rather than taking the full Cartesian product of all label values. Mark non-applicable combinations explicitly as `not_applicable` instead of counting them as missing data.

For instance, if checkout runs in two regions and serves two customer tiers, scope may contain four service-region-cohort cells. If an internal worker runs in one region with no direct user cohorts, define its scope around its processing goals rather than forcing user-facing cohort labels onto it.

The expected catalog needs owners and an update process. When a new region launches, a service retires, or a new user segment is introduced, the denominator must update cleanly. Record effective dates so historical coverage reports are not recomputed retroactively against today's scope.

## 3. Designing Service, Region, and Cohort Dimensions

### Service

Service is the primary dimension for routing ownership and tying signals to SLOs. Use a stable label such as `service` or `service_name` standardized across apps, exporters, dashboards, and alerts. Do not invent a new service name per pod, container, or release version; put those diagnostic details in separate labels if needed.

For each service, define required SLIs by function. A transactional API may need success rate, latency, and throughput; a worker may need oldest job age, completion rate, and processing duration; a data pipeline may need freshness and processed record count. Do not force one generic metric set onto every service type if it fails to capture user outcomes.

### Region and Deployment Location

Region indicates where requests are served or where components execute. Distinguish `request_region` from `deployment_region` when requests can route across regions. Collapsing both into one label can mislead responders into blaming the wrong region.

Match regional granularity to remediation capability. If on-call teams shift traffic at the region level, track coverage at the region level. If faults isolate to zones or clusters, consider collecting those dimensions for diagnostics. Avoid adding excessive geographic dimensions if no operational action depends on them.

### User Cohort

User cohorts (or segments) should represent meaningful differences in user experience, SLA commitments, or handling logic—such as paid vs. free tiers, web vs. mobile apps, domestic vs. cross-border transactions, or retail vs. enterprise flows.

Cohorts must use a finite, well-defined, time-stable value catalog. Never put user IDs, email addresses, phone numbers, IP addresses, or personal identifiers into metric labels. High-cardinality values inflate storage and query costs while introducing privacy risks. When investigating an individual customer, use access-controlled logs or traces with appropriate retention policies.

Not every service requires cohorts. Split by cohort only when differences affect SLI evaluation, blast radius, thresholds, or operational response. When a cohort has very low traffic, sample counts may be too small for reliable ratios; surface an insufficient-traffic state rather than declaring the cohort healthy.

## 4. Measuring Coverage Across Dimensions

Before computing ratios, define a signal as **valid for coverage** only when it meets minimum criteria: matching service and labels, present within the inspection window, sufficiently fresh, containing all components needed for the SLI, and passing agreed quality checks. When operational alerting is also in scope, the cell must have a rule, route, owner, and runbook.

Useful ratios include:

**Service-level SLI coverage**

\[
C_{service}=\frac{\text{services with all required SLIs and valid data}}{\text{total in-scope services}}\times100\%
\]

**Service-region coverage**

\[
C_{region}=\frac{\text{expected service-region cells with valid signals}}{\text{total expected service-region cells}}\times100\%
\]

**Service-region-cohort coverage**

\[
C_{cohort}=\frac{\text{expected service-region-cohort cells with valid SLI data}}{\text{total expected service-region-cohort cells}}\times100\%
\]

These formulas measure SLI data coverage. To measure full operational coverage, tighten the numerator condition to require valid data, active rules, verified routing, named owners, ready runbooks, and tested delivery paths.

For example, suppose a catalog contains 10 in-scope services. Eight have all valid SLIs, giving 80% service coverage. Across those services, 20 service-region cells are expected and 18 have fresh, valid data, giving 90% region coverage. Out of 30 expected service-region-cohort cells, 24 have sufficient data, giving 80% cohort coverage. The three percentages differ because they answer different questions; never merge them into a single number without stating the denominator.

Alongside summary percentages, always surface the list of uncovered cells, their statuses, and their criticality. A 98% coverage score is still unacceptable if the missing 2% is your highest-priority production region. You can compute criticality- or traffic-weighted coverage as well, provided you report unweighted ratios and critical exceptions side by side. High weights on large services must never hide a smaller region carrying its own SLO commitment.

## 5. Distinguishing Complete Data from Actionable Data

A cell with a metric present does not always have enough data to evaluate an SLI. Distinguish these states:

| State | Meaning | Interpretation |
| --- | --- | --- |
| `covered` | Required signals are present, fresh, valid, and usable | Compute SLIs and enforce defined alert rules |
| `insufficient_traffic` | Telemetry arrives, but sample counts or requests in the window are too low | Do not conclude a 0% error rate; use synthetic probes or report insufficient samples |
| `stale` | Data exists, yet last update timestamp exceeds freshness bounds | Do not use outdated data to claim service health |
| `missing` | Expected signal absent within the inspection window | Investigate instrumentation, discovery, scraping, and ingestion |
| `invalid` | Data present, but fails schema, label, unit, or value rules | Quarantine or exclude per policy; investigate emitting source |
| `not_applicable` | Combination falls outside expected scope | Exclude from coverage denominator |

Above all, **a zero value differs from no data**. A 0% error ratio is valid when requests occurred and all succeeded. When there are zero requests, no series, or a dead exporter, the system lacks evidence to claim a 0% error rate. Replacing missing values with 0 can turn dashboards green while the monitoring pipeline is broken.

For low-traffic cohorts, report telemetry health separately from SLI evaluability. A cell can be properly instrumented and collected yet lack enough traffic for ratio stability. Synthetic probes can verify core user flows in that region, though they do not fully replace real user-cohort telemetry.

## 6. Checking Data Quality Dimensions

Evaluate coverage alongside data quality dimensions—a metric can be present yet wrong or misleading.

### Completeness

Verify required metrics and critical labels arrive intact. For instance, each SLI sample should carry `service`, `region`, `outcome`, and cohort if required. Track rates of samples missing labels, unscraped targets, and expected cells with no series.

### Validity

Check that label values belong to allowed catalogs, units match contracts, and payloads conform to schemas. `region="ap-southeast-1"` and `region="ap_southeast_1"` should not coexist as separate regions for one location. Ratios must fall in plausible bounds, and timestamps must not sit far in the future or older than retention bounds.

### Freshness

Monitor time since the last update, ingestion lag, and gaps between samples. A series can remain visible on a dashboard via its last retained value even after the emitter stops. Set freshness thresholds based on scrape intervals, traffic characteristics, and service detection targets.

### Consistency

Components of an SLI calculation must share label scopes and counting rules. For instance, successful requests and total requests must group by the exact same `service`, `region`, and `cohort`; never divide a regional numerator by a global denominator. Successful requests cannot exceed total valid requests under the same window and definition.

### Uniqueness and Cardinality Control

Check for duplicate targets or records double-counting the same transaction. Track series counts by service and label. Continuously varying labels like request IDs, session IDs, or user IDs cause cardinality spikes, raise costs, and slow down queries.

### Accuracy and Representativeness

Compare app telemetry against synthetic probes, transaction logs, or independent verification sources where possible. If only a subset of clients emits metrics, data may not represent all users. Compare traffic distributions across cohorts to detect cases where one cohort drops telemetry while overall volume looks normal.

## 7. Building a Coverage Matrix and Gap Report

A coverage matrix gives operations visibility into which services are monitored across every region and cohort. Illustrative example:

| Service | Region | Cohort | Telemetry Status | Valid SLI | Alert & Owner |
| --- | --- | --- | --- | --- | --- |
| checkout | ap-southeast-1 | standard | covered | Yes | Yes |
| checkout | ap-southeast-1 | enterprise | covered | Yes | Yes |
| checkout | ap-northeast-1 | standard | covered | Yes | Yes |
| checkout | ap-northeast-1 | enterprise | missing | No | No |
| identity | ap-southeast-1 | web | stale | No | Yes, investigate |
| identity | ap-northeast-1 | web | covered | Yes | Yes |

In this example, the `enterprise` cohort for `checkout` in `ap-northeast-1` is an obvious blind spot. Overall checkout error rate may still look normal because `standard` carries most of the traffic. Meanwhile, `identity` in `ap-southeast-1` has an alert rule configured but stale data; having a rule does not make stale data reliable.

Every identified gap should capture actionable context:

- Which cell is missing, and which service, region, and cohort does it belong to?
- Which SLI or label is absent, or how is the data malformed?
- What is the criticality and how much user traffic could be impacted?
- Does the root cause lie in instrumentation, discovery, scraping, ingestion, queries, or catalog configuration?
- Who owns remediation and when must it be resolved?
- Are interim mitigations like independent probes or manual checks acceptable?

Do not publish only a top-line percentage. Coverage dashboards should filter by service owner, criticality, region, cohort, environment, and data status, showing denominators, last update timestamps, and lists of `missing`, `stale`, `invalid`, or `insufficient_traffic` cells.

## 8. Detecting Missing Telemetry by Monitoring the Monitoring System

A trustworthy alerting platform must detect when the data it relies on disappears—known as monitoring the monitoring system. Without this layer, exporter crashes or ingestion pipeline failures can silence every business alert.

The Prometheus example below shows how to detect when an expected `checkout` series fails to appear for 10 minutes. It targets one specific service-region-cohort cell; in practice, generate equivalent rules or checks for every expected catalog combination:

```yaml
groups:
  - name: telemetry-coverage
    rules:
      - alert: CheckoutCohortTelemetryMissing
        expr: |
          absent_over_time(
            checkout_requests_total{
              region="ap-southeast-1",
              cohort="enterprise"
            }[10m]
          )
        for: 2m
        labels:
          service: checkout
          severity: warning
        annotations:
          summary: "Missing checkout telemetry for enterprise cohort"
          description: "Expected series absent in ap-southeast-1 over a 10m window."
```

`absent_over_time` returns a result when no matching series appear during the selected window. The selector must match actual metric names and expected label combinations. Overly broad selectors will stay silent as long as any single cohort still emits data, hiding another cohort's outage. Check each expected cell individually or diff the expected catalog against observed series.

Add scrape-health rules as well:

```yaml
- alert: CheckoutExporterScrapeFailing
  expr: up{job="checkout-exporter", region="ap-southeast-1"} == 0
  for: 2m
  labels:
    service: checkout
    severity: warning
```

`up == 0` catches targets that are discovered yet failing scrapes. If a target vanishes completely from service discovery, its `up` series can disappear too; add separate checks comparing expected targets or minimum counts to catch lost targets. Also monitor ingestion lag, queue depth, storage write errors, and Alertmanager/receiver health.

Never convert missing data to zero to avoid false alerts. When telemetry disappears, emit a dedicated data-quality alert, keep SLI status unknown, and route to the pipeline or service owner depending on cause. If lost telemetry could simultaneously hide a user-facing outage, reflect that risk in the alert severity.

## 9. Ensuring SLIs Do Not Mask Impacted Regions or Cohorts

An aggregate SLI can hide localized failures. For example, if 99% of traffic hits region A at 99.99% success while 1% hits region B at 80% success, the overall ratio still looks relatively healthy—yet users in region B suffer severe degradation.

For critical services, track all of the following:

- Overall SLI to reflect aggregate experience and service-wide SLOs.
- Per-region SLIs to catch localized routing, infrastructure, or dependency faults.
- Per-cohort SLIs where product tiers, contracts, or code paths diverge.
- Per-cell sample counts or traffic volumes to judge statistical reliability.
- Data coverage and freshness to verify dimensional breakdowns rest on complete data.

You do not need to page for every tiny cohort. Decide upfront which cohorts carry dedicated SLOs, which warrant separate thresholds, and which only appear on dashboards. When a cohort lacks sufficient samples, use synthetic probes or merge into a broader tier under approved rules—ensuring merges preserve operational goals and never mask cohorts with distinct commitments.

When writing SLI queries, numerator and denominator must share the exact same label grouping. Illustrative example:

```promql
sum by (service, region, cohort) (
  rate(checkout_requests_total{outcome="success"}[5m])
)
/
sum by (service, region, cohort) (
  rate(checkout_requests_total[5m])
)
```

This query computes success rate by `service`, `region`, and `cohort` assuming the metric carries those labels and `outcome="success"` matches the agreed definition of success. Handle zero-traffic or low-sample cells explicitly; never coerce undefined ratios into 0% or 100%. In production queries, confirm how retries, excluded requests, and business errors are counted per the SLI definition.

## 10. Testing Coverage Before Production Rollout

Testing must prove both present data and missing data are accurately recognized. Suggested workflow:

1. **Reconcile catalog:** pull expected services, regions, and cohorts; verify owners and applicability flags for each combination.
2. **Verify instrumentation:** send controlled test transactions or synthetic probes through each protected region and flow; confirm metrics carry required labels.
3. **Verify collection:** check target discovery, scraping, ingestion, and timestamps; inspect observation windows for gaps.
4. **Verify semantics:** validate numerators, denominators, units, outcomes, and grouping; ensure SLI queries never mix scopes.
5. **Test missing data:** intentionally stop an exporter or suppress a test series to confirm missing-telemetry alerts fire.
6. **Test low traffic:** simulate zero or sparse samples to confirm `insufficient_traffic` status rather than falsely reporting full health.
7. **Test end-to-end alerting:** verify coverage alerts route to teams able to fix instrumentation or pipelines, complete with dashboard and runbook links.
8. **Test recovery:** restore telemetry and confirm states return to normal, alerts resolve, and coverage dashboards update.

Use synthetic traffic or controlled test accounts when validating cohorts—never generate fake personal data or inject user identifiers into metric labels. Run tests across all committed regions and repeat whenever schemas, exporters, service discovery, or telemetry pipelines change.

## 11. Tracking Trends and Closing Gaps

Coverage is an ongoing operational metric, not a one-time pre-release gate. Useful tracking indicators include:

- Percentage of services with all required SLIs and assigned owners.
- Percentage of service-region and service-region-cohort cells with valid data.
- Percentage of cells with fresh data, missing-series rate, and missing-label sample rate.
- Percentage of cells with alert rules, routes, runbooks, and passing tests.
- Series count and cardinality per service/label, tracking sudden growth over time.
- Ingestion lag, scrape errors, disappeared targets, and telemetry outage durations.
- Share of traffic or users inside covered cells, reported separately from cell-count coverage.

Track changes over time. A service at 100% coverage today drops to 80% as soon as a new region launches or a new cohort ships. Tie catalog changes to coverage alerts so new blind spots surface before prolonged exposure.

When fixing a missing cell, remediate at the failing layer. Fix instrumentation if metrics aren't emitted; check service discovery if targets aren't found; inspect endpoints, permissions, and networking if scrapes fail; fix schemas or relabeling if labels arrive malformed; add and test rule/route configurations if data is healthy yet unalerted. Never shrink denominators or drop cells from the catalog solely to inflate coverage metrics—only mark cells `not_applicable` when business scope genuinely changes and owners confirm.

## 12. End-to-End Example: Finding a Regional and Cohort Blind Spot

Suppose `checkout` runs in two regions serving `standard` and `enterprise` cohorts. The catalog confirms all four cells are in scope. The global dashboard shows availability meeting SLO, yet the coverage report reveals `enterprise` in `ap-northeast-1` has had no series for 10 minutes.

Operations investigates step by step:

1. The catalog confirms this cell is active, so it cannot be excluded from the denominator.
2. Regional synthetic probes are passing, ruling out a total regional outage.
3. Application metrics contain data for `standard` but nothing for `enterprise`, isolating a cohort-level gap.
4. Inspecting instrumentation reveals a recent code change dropped the `cohort` label on the enterprise code path. A global query aggregating across cohorts still returned numbers, hiding the omission.
5. Engineering fixes the instrumentation, validates both cohorts, and adds rules comparing expected cells against observed series.
6. Synthetic request tests confirm metrics appear with the right region and cohort labels, SLIs use aligned denominators, and missing-telemetry alerts fire when a test series is suppressed.

Post-fix, service-level coverage stays 100%, and crucially service-region-cohort coverage returns to 100% with valid data. The report annotates the gap window so operations knows aggregate SLIs during that interval did not represent every user segment.

## 13. Key Principles to Remember

- Derive denominators from an expected catalog of services, regions, and cohorts; never infer scope solely from existing series.
- Measure service, region, cohort, and operational coverage separately; always publish denominators and missing cells.
- Create only meaningful dimension combinations with stable value catalogs that inform operational actions.
- Distinguish `zero`, `missing`, `stale`, `invalid`, `insufficient_traffic`, and `not_applicable`.
- Validate completeness, validity, freshness, consistency, uniqueness, accuracy, and representativeness before computing SLIs.
- Monitor the telemetry pipeline itself with scrape checks, missing-series checks, ingestion lag metrics, and lost-target detection.
- Never let global aggregates or traffic weighting hide missing data in critical regions or cohorts.
- Test every expected cell, including data loss, low-traffic, and recovery scenarios.
- Keep personal identifiers and high-cardinality values out of metric labels; use governed, finite cohorts.
- Fix gaps at the failing layer and update scope only when owners confirm genuine business changes.

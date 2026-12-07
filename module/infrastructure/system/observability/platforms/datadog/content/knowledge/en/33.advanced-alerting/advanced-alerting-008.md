# RUM, Synthetics, Database, and Network Monitors by Data Source

A slow checkout page can appear across multiple telemetry sources: RUM captures users waiting, Synthetics flags a failing test journey, the database shows waiting queries, and the network records abnormal connections. Each signal relates to user experience, yet each source observes a distinct dataset and slice of the system.

Choosing monitors by data source helps ask the right question, set accurate scope, and avoid drawing conclusions beyond the evidence. What matters is not merely picking a monitor name in the UI, but knowing which data is evaluated, how it is counted or measured, its update cadence, and what happens when data is missing.

This lesson guides choosing and coordinating monitors from RUM, Synthetic Monitoring, Database Monitoring, and network sources in Datadog. Illustrative configs and thresholds must be tuned with real data; this lesson creates no monitors and sends no notifications on your account.

After this lesson, you can:

- Choose a data source suited to the operational question.
- Distinguish RUM metrics from retained events.
- Read Synthetic monitors by assertions, schedule, retries, and locations.
- Distinguish database metrics from DBM Query Samples and Explain Plans.
- Pick the right network monitor type for connections, traffic, paths, or devices.
- Design scope, grouping, denominators, and missing-data policies per source.
- Connect alerts into an investigation path without mistaking correlation for causation.

## 1. Start from the Question and Observation Vantage Point

| Question | Suitable source to start with | Primary evidence |
| --- | --- | --- |
| Where are real users hitting errors or slowdowns? | RUM | Sessions, views, actions, resources, errors, or aggregated metrics |
| Can a user journey or endpoint run from a test location? | Synthetics | Test results, assertions, steps, locations, and run timestamps |
| Is the database or query waiting, running long, or changing plans? | Database metrics and DBM | Database metrics, Query Samples, Explain Plans |
| Do connections between two components show anomalies? | Cloud Network Monitoring | Connection data and client/server indicators |
| Is RTT, loss, or jitter rising along a path from source to destination? | Network Path | Probes and path telemetry |
| Does a router, switch, or interface have issues? | Network Device Monitoring and related metrics | Status, errors, traffic, or device metrics |

One signal can inform multiple questions, yet should not be asked to prove every layer.

For instance, an HTTP test returning the right status does not prove all users worldwide complete checkout. Normal database CPU does not prove no query group is blocked. Zero new RUM errors does not prove the SDK is still transmitting data.

### 1.1. Active Probing vs. Observing Real Activity

RUM and database/network sources generally observe activity collected from live systems. Synthetics generates test activity using chosen scripts and locations.

Both complement each other:

- Users hit journeys tests do not cover: RUM catches issues tests miss.
- No users active at night: active tests still catch broken ingress paths.
- Only one region or browser affected: proper scoping is required to see it.
- Internal components look unhealthy: cross-check impact instead of assuming from isolated status.

### 1.2. One Source Can Lead to Multiple Monitor Types

"Monitor by source" does not mean each product uses only one alert type.

RUM can use aggregated metrics or retained events. Databases have integration metrics and DBM data. Networking spans Agent checks, CNM, Network Path, and device metrics. Datadog's monitor catalog differentiates these types by underlying data and conditions. [Monitor Types](https://docs.datadoghq.com/monitors/create/types/)

## 2. A Shared Data Contract for Every Monitor

Before picking thresholds, fill in these details:

| Element | Question to answer |
| --- | --- |
| Target | Which application, test journey, database instance, client/server pair, or device? |
| Source | Metric, retained event, query snapshot, test result, or probe? |
| Unit | Event count, unique entities, seconds, bytes/sec, ratio, or status? |
| Scope | Which apps, envs, versions, hosts, regions, or endpoints? |
| Calculation | Count, unique count, percentile, average, ratio, or test condition? |
| Grouping | Which unit can own and remediate independently? |
| Timing | Which window, cadence, delay, or test schedule? |
| Missing data | Idle activity, unsampled, or lost ingestion path? |
| Action | What should recipients do first? |
| Follow-up evidence | Which Explorer, test result, query sample, or network view? |

Do not copy an identical five-minute window and NO DATA policy across every row. Every source has its own lifecycle and emission mechanics.

## 3. RUM Monitors: From Collected Experience

### 3.1. What Does RUM Observe?

RUM observes web/mobile user activity and experience within SDK scope and collection settings. Depending on events, you may track error counts, slow views, actions, resources, or app versions.

Monitors should clearly specify the represented user or activity slice:

```text
Application: storefront web
Environment: prod
Page or view: checkout
Cohort: specific version or browser group when investigating
Question: is error-view rate or experience metric exceeding the selected mark?
```

Do not call view counts "user counts," or error event counts "failed sessions," without matching definitions and counting logic.

### 3.2. Choosing Metrics vs. Retained Events

Datadog supports selecting full-traffic metrics or retained events depending on the RUM model in use. With RUM without Limits, metrics are computed ahead of retention filters on ingested data; retained events preserve granular attributes and event context. [Alerting With RUM Data](https://docs.datadoghq.com/real_user_monitoring/guide/alerting-with-rum/#choosing-between-monitoring-metrics-and-events)

| Source choice | Fits when | What to check |
| --- | --- | --- |
| Metrics | Tracking trends, availability, errors, or performance across ingested traffic | Available dimensions and metrics, calculation, update timing |
| Retained events | Conditions require specific attributes or event subsets | Do retention filters keep enough target data to alert on? |

"100% ingested data" does not recover sessions the SDK never emitted. Client-side sampling still governs the input dataset. [Best Practices for RUM Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/)

Document the monitor's source so investigators understand why aggregated numbers and viewable individual events can differ.

### 3.3. Count, Unique Count, and Measure

RUM monitors support counting events, counting unique facet values, or aggregating measures via average and percentiles. Multiple queries and formulas can be added depending on source and setup. [Real User Monitoring Monitor](https://docs.datadoghq.com/monitors/types/real_user_monitoring/#define-the-search-query)

Three distinct questions:

| Question | Quantity needed |
| --- | --- |
| How many errors were logged? | Count error events |
| How many sessions were affected? | Count matching sessions or unique session IDs |
| How fast do views load? | Measure on views, clear aggregation and unit |

Renaming a notification does not transform an event count into a percentage of affected users.

### 3.4. Design Ratios Using Matching Units

Example in an illustrative dataset:

```text
20 views
6 views had at least one error
30 total error events
```

Calculations:

- 6/20 = 30% of views had errors.
- 30/20 = 1.5 errors per view.
- 30/20 × 100 = 150 is not the percentage of errored views.

If the goal is errored-view rate, the numerator must count qualifying views rather than all error events. If the goal is average errors per view, name the quantity accurately.

Both queries must share the same app, environment, cohort, and time semantics.

### 3.5. Watch Session and View Lifecycles

Some RUM metrics are computed when a session or view begins; others when the entity becomes inactive. Dividing two metrics from different lifecycle points over short windows can yield unexpected ratios. [RUM Metrics — When Metrics Are Computed](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/#when-metrics-are-computed)

Before alerting on a ratio, inspect each metric's definition and denominator population. Do not assume every metric mentioning "session" covers the identical session set minute by minute.

### 3.6. Illustrative RUM Monitor Design

```text
Goal: detect rising checkout views with errors.
Source: verified metrics or retained view events.
Scope: application storefront, prod, view checkout.
Numerator: views with at least one error per team definition.
Denominator: views in the same set and lifecycle model.
Window: sized for enough traffic to make the ratio meaningful.
Grouping: stable version or browser, only when tied to action.
Condition: ratio exceeding historically cross-checked mark.
Missing data: distinguish low user traffic from SDK/pipeline loss.
Follow-up: RUM Explorer, relevant views/sessions, errors, and backend traces if linked.
```

This is a design specification, not an API payload.

### 3.7. When RUM Has No Data

Low-traffic pages at night may produce zero events. An outage preventing the page from loading the SDK can also drop RUM counts sharply. Thus, a falling-count monitor must factor in user rhythms and collection health.

With `below` conditions on grouped event monitors, do not assume a vanished group is always evaluated independently as zero. Check the no-data/below rules of that exact RUM monitor type and test the protected scope.

Synthetics can supplement visibility when real users are absent, provided they hit critical paths accurately.

## 4. Synthetic Monitors: From Active Test Results

### 4.1. Monitors Are Attached to Tests

Creating a Synthetic test automatically creates its associated monitor in Datadog. Conditions are managed in test configuration; Synthetic monitor creation happens within Synthetic Monitoring. [Synthetic Monitors](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/)

Therefore, define what the test verifies before thinking about alerts:

| Test type | Example conditions to verify |
| --- | --- |
| API HTTP | Status, body content, and response time of an endpoint |
| Browser | Journey completion and step-level assertions |
| DNS/TCP/SSL or other subtypes | Technical conditions per test type |
| Private location | Checks from a network able to reach internal targets |

A test checking only the landing page does not prove the entire order flow works. An endpoint returning an OK status with bad business content requires proper assertions to catch.

### 4.2. Single Run Results vs. Monitor Status

Synthetics applies schedules, fast retries, locations, and time-based rules to determine status. The minimum-duration timer starts after the final failed fast retry. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/)

Do not assume every Fail row in test results triggers its own alert. Nor assume a single Pass in one location recovers all alert conditions.

### 4.3. Choose Locations Around the Scope to Protect

An internal network test may reach an API over a different path than external users. A public location may hit regional DNS or routing issues.

Designs should answer:

- Which access path represents customers or dependent services?
- Does a single failing location warrant action?
- Must multiple locations fail together to respond?
- If only one region remains broken, does monitor recovery fit the goal?

Requiring all locations to fail before alerting accepts missing localized outages. That is an impact-scope decision, not merely a noise-reduction tweak.

### 4.4. Illustrative Synthetic Monitor Design

```text
Goal: verify users can enter and view the checkout page.
Test: browser journey with appropriate test account data.
Assertions: right page loaded, key steps completed, not merely opening a URL.
Locations: regions representing access paths requiring protection.
Schedule: frequent enough to detect within team lead-time targets.
Fast retries: absorb transient glitches per design.
Minimum duration: tuned alongside schedule and retries.
Location rule: reflects whether local or widespread outages should alert.
Follow-up: failed step, screenshot, waterfall, response, and linked traces.
```

Select test data and scripts that avoid side effects outside testing goals. When transactions must exercise real effects, document approved scope and authorization.

### 4.5. CI/CD Runs Are Not Equal to Scheduled Alerting

CI/CD-triggered Synthetic runs are not evaluated for Synthetic monitor alerts the way scheduled runs are. Manual runs on active tests can affect status under specific rules. [Synthetic Monitor — Run Types](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#test-runs-that-generate-alerts)

Do not use a passing pipeline quality gate to assume scheduled monitors recovered. Verify run type, environment, and configuration.

### 4.6. When Test Results Are Missing

Missing results can stem from paused tests, unreached schedules, or private locations failing to execute on time. Check the testing infrastructure itself, not only the target app.

If a private worker disconnects or overloads, missing test data does not prove the API went down. An independent check path helps tell them apart.

Separate three scenarios:

| Scenario | What to examine |
| --- | --- |
| Test ran and assertion failed | Run evidence and target behavior |
| Test did not run or has no results | Schedule, test state, location/worker, and ingestion |
| Test uses a different path than users | Ingress design, auth, DNS, proxies, and test data |

## 5. Database Monitors: Pick the Right Data Layer

### 5.1. Database Metrics and DBM Events Are Not One Single Source

| Data layer | Example questions |
| --- | --- |
| Integration/Agent metrics | Are connections, cache, replication lag, or resources exceeding limits? |
| DBM Query Metrics | Which queries drive time, execution count, or load in available data? |
| DBM Query Samples | Which queries are observed running, waiting, or running long? |
| DBM Explain Plans | Did plan characteristics or cost change notably? |

To alert on collected database metrics, pick a metric monitor with well-defined metrics. To alert on Query Samples or Explain Plans, DBM monitors offer selectors and queries over that data.

DBM monitors support Query Samples and Explain Plans, alongside starting presets like Waiting Queries or Long Running Queries. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/)

Do not assume having a database CPU dashboard means DBM query data is enabled and fully collected.

### 5.2. Query Samples Are Snapshots

Query Samples capture queries running or recently finished when observed; they do not necessarily represent every single execution. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/)

A long-running query has more chances to appear in snapshots than a tiny sub-millisecond query. Therefore, sample count is not execution count.

Know what the monitor computes:

- Count of sample events.
- Count of unique facet values.
- A measure across the sample set.
- A separately collected metric.

Name the alert after the editor's actual quantity. Avoid calling it "1,000 failed queries" when the query really counts samples or unique statements.

### 5.3. Choose Instance and Query Scope

A service may touch multiple databases, proxies, or clusters. A database `service` tag does not always match the API name.

Scope should clearly define:

- Engine and environment.
- Target instance or cluster.
- Database/schema/user if meaningful.
- Normalized query family or statement if appropriate.
- Wait state or duration type of interest.

Do not lump every database in the organization under one threshold across vastly different workloads.

### 5.4. Example Waiting-Queries Monitor

```text
Goal: detect unusual growth in waiting queries on the checkout database.
Source: DBM Query Samples.
Starting point: Waiting Queries preset in the UI.
Scope: prod and confirmed checkout instance/cluster.
Measurement: read exact count, unique count, or measure used by the preset.
Grouping: instance or database user when owned separately.
Window: aligned with collection cadence and reaction time.
Threshold: cross-checked against normal baselines and impact periods.
Follow-up: query samples, wait events, blockers, and database resources.
```

Do not take an example number from documentation as a universal threshold. Normal wait levels depend on workload, pooling, and connection counts.

### 5.5. Long-Running Queries Need Context

A batch query running for several minutes may be normal. A checkout-path query running for several seconds may already hurt users.

Tie monitor design to workload type rather than applying "duration > N" across all queries. Verify samples capture the target group adequately and correlated data opens on alert.

Verify duration units on both source and threshold in the UI. Do not infer units from APM or RUM into DBM.

### 5.6. Explain Plan Cost Is Neither Time Nor Money

Plan cost is a unitless measure comparing execution plans within database context. It is not milliseconds and not billing cost. [Query Samples — Explain Plan Cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost)

A higher cost can justify investigation, yet does not prove the query actually runs proportionally slower. Cross-check duration, row counts, data distribution, settings, and plans.

If alerting on plan cost, name it around plan or cost shifts observed and guide responders to contextual comparison.

### 5.7. Zero Samples Do Not Mean an Idle Database

Queries may fall outside samples, collection may pause, or scope may mismatch. Cross-check database metrics, activity, and collection health.

Event monitors with `below 1` or missing-data policies must be checked against intended groups. Do not assume `group by` creates a zero-valued group for every database in inventory.

## 6. Network Monitors: Similar Names, Different Vantage Points

Network encompasses a group of data sources. Picking the wrong type yields measurements that miss the original question.

| Source or monitor type | Primary observation | Typical question |
| --- | --- | --- |
| Agent TCP/HTTP checks | Endpoint check status from the Agent | Does the endpoint respond per check rules? |
| Cloud Network Monitoring | Connections and traffic between client/server | Do service pairs show unusual retransmits, timeouts, or traffic? |
| Network Path | Probe results and paths from source to destination | Are RTT, packet loss, or jitter rising along a test path? |
| Network Device Monitoring metrics | Devices and interfaces | Do interfaces, routers, or switches show errors or high utilization? |
| NetFlow | Flow records from supported devices | Which sources/destinations drive traffic and cross concern levels? |

Datadog's Network Monitoring catalog separates CNM, Network Device Monitoring, NetFlow, and Network Path. [Network Monitoring](https://docs.datadoghq.com/network_monitoring/)

Do not treat every metric containing "latency" as the same kind of time.

### 6.1. Agent Network Checks

Network monitors can evaluate Agent-run TCP or HTTP checks using consecutive pass/fail counts or check percentages by group. [Network Monitor](https://docs.datadoghq.com/monitors/types/network/)

The vantage point is wherever the Agent executes the check. A passing TCP check to a database shows reachability for that probe; it does not prove SQL queries run fast or the app holds valid credentials.

Design records should capture:

```text
Check execution source:
Endpoint and protocol:
Success criteria:
Run cadence:
Required fail/pass transitions:
Grouping and scope:
Action when check results are missing:
```

If you need browser journeys or complex multi-region API assertions, look at Synthetics instead of assuming Agent checks and Synthetic tests share identical capabilities.

### 6.2. Cloud Network Monitoring

CNM monitors use Network Analytics queries, selecting client/server grouping, metrics, N/A traffic handling, and result limits. Monitors can track throughput, retransmits, DNS failures, or connection metrics. [Cloud Networking Monitor](https://docs.datadoghq.com/monitors/types/cloud_network_monitoring/)

Illustrative filter example when data carries matching tags:

```text
client_service:checkout-api server_service:orders-db
```

This is Network Analytics/CNM filter syntax, not a curly-brace metric query. Substitute real values shown by facets and confirm both connection endpoints.

Illustrative design record:

```text
Goal: detect connection quality changes for checkout-api → orders-db.
Source: CNM.
Client scope: workload opening connections to the database.
Server scope: identified database/proxy endpoint.
Metric: select fitting metric from editor.
Grouping: region or stable client/server with response ownership.
Window: aligned to source cadence and target impact.
Coverage: verify Agent/system-probe and observed traffic.
Follow-up: Network Analytics, connection details, hosts, and related traces.
```

### 6.3. Retransmits Are Not Failed HTTP Requests

TCP retransmission reflects packet resending at the TCP layer. It can be a connection clue, yet one retransmission does not equal one failed HTTP request.

Similarly:

- Bytes are not transaction counts.
- TCP timeouts are not all application timeout types.
- RTT is not total database execution time.
- Low traffic can stem from few requests, broken paths, or missing collection.

Network Analytics defines throughput, volume, TCP, and connection metrics individually. Read the exact measure chosen. [Network Analytics — Metric Definitions](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/)

When computing percent retransmits, numerator and denominator must share scope, direction, and window; do not label that percentage "user error rate" or packet loss measured by another probe type.

### 6.4. N/A and Group Limits Can Create Blind Spots

Some traffic lacks service tags or chosen dimensions. Hiding N/A tidies charts yet can exclude traffic you have not classified yet.

When designing monitors:

1. Check traffic volume with and without tags.
2. Confirm queries still cover critical dependencies.
3. Review result limits and top-groups rules.
4. Separate critical scopes when guaranteeing evaluation of a specific endpoint pair.

Group limits form part of a monitor's real scope. Do not assume every infrastructure flow enters one query just because `group by` was used.

### 6.5. Network Path Monitors

Network Path monitors can evaluate Test Runs or Hops. Test Runs represent overall path results; Hops detail individual hops. Measures include end-to-end RTT, packet loss, and jitter. [Network Path Monitor](https://docs.datadoghq.com/monitors/types/network_path/)

For path-impact alerting, starting with explicit source-destination and end-to-end outcomes is usually more actionable than alerting on every hop.

For investigation, hop-level details isolate differing segments. Probe results still require reading by protocol and origin, then cross-checking application behavior. One test path's signal does not represent every user route.

### 6.6. Devices and Interfaces

If the question is whether an interface is down, dropping packets, or saturating bandwidth, NDM/device integration metrics can fit better than service-to-service CNM queries.

Scope should pinpoint stable devices and interfaces. Check port speed, inbound/outbound direction, units, and admin/operational states in collected data.

An administratively shut-down interface per maintenance differs from an expected-active interface losing link. Thresholds or status rules should follow device lifecycle and config.

### 6.7. Missing Network Data Does Not Mean Zero Problems

A missing connection can result from:

- No traffic generated.
- Query selecting wrong client/server.
- Unresolved tags.
- Agent or collector not covering that path.
- Device or probe not emitting data.
- Traffic shifting to another endpoint.

Do not turn missing data into zero throughput and treat it as certain proof the network was severed. Nor treat zero retransmits as healthy connectivity if the source is no longer observed.

## 7. Rules That Should Not Be Copied Across Sources

### 7.1. Same Five Minutes, Different Meanings

| Source | "Five minutes" can relate to |
| --- | --- |
| RUM | User-experience events or metrics with lifecycles and latency |
| Synthetics | Run schedule, fast retries, and required location duration |
| DBM | Snapshots or query data at collection cadence |
| CNM/Network Path | Traffic/probes and window aggregation |

A simultaneous fault can trigger sources at different timestamps. That is not inherently contradictory.

When building timelines, record event time, ingestion arrival time, and evaluation windows as needed.

### 7.2. One Count Differs from Another Count

| Count | Not automatically equal to |
| --- | --- |
| RUM error count | Affected users or sessions |
| Synthetic failed runs | Duration the monitor was ALERT |
| DBM query sample count | Total query executions |
| TCP retransmits | Failed business transactions |
| Network Path events | Application request count |

A metric name or "count" label is not enough to know the unit. Name monitors after the exact counted entity.

### 7.3. Percentiles Require Matching Datasets

`p75` RUM page performance, `p95` APM request duration, and a percentile on query samples cover different observation populations.

Do not compare numbers just because all share time units. Know start point, end point, sample population, and sampling for each measurement.

For instance, a user page wait includes frontend rendering and multiple requests; a TCP RTT reflects just part of a network hop. Database query duration covers a different segment entirely.

### 7.4. Grouped No Data Is Not Expected Inventory

RUM, DBM, and event sources generally need to see a group in incoming data to evaluate that group. To protect every expected app, database, or endpoint, verify the monitor detects and handles missing groups as required.

An inventory listing required resources may need independent reconciliation against reporting data. Do not assume vanished groups are automatically checked as zero.

## 8. Coordinating Sources into an Investigation Path

```mermaid
flowchart TD
    A["RUM: users hit errors or slowness"] --> C["Isolate app, version, journey"]
    B["Synthetics: test journey fails"] --> C
    C --> D["APM and logs: specific requests, spans, and errors"]
    D --> E["Database: queries, waits, plans, and resources"]
    D --> F["Network: client/server, path, devices"]
    E --> G["Confirm hypothesis and impact"]
    F --> G
```

This diagram shows a team-designed investigation sequence. Incidents do not have to light up every box.

### 8.1. Use Impact Sources and Diagnostic Sources in Their Proper Roles

RUM reflects user experience. Synthetics shows whether test journeys succeed. Database and network check dependency-layer hypotheses.

A diagnostic monitor does not necessarily need the same paging urgency as an impact monitor. Still, if that signal gives early warning of a known actionable condition, it can have its own workflow.

Design around actions and ownership rather than routing every alert to one channel.

### 8.2. Do Not Require All Sources to Fail Before Acknowledging Impact

For instance, a JavaScript regression can break RUM and fail browser tests while database and network stay green. Requiring all four sources to degrade before alerting misses this outage.

A database lock can also stall requests without raising TCP RTT noticeably. An OK network monitor does not refute database-wait evidence.

Combined conditions should only enforce relationships the team genuinely intends to require—never merely to reduce alert volume without checking for misses.

### 8.3. Preserve Context Across Source Transitions

An investigation log should keep or map:

| Context | Example |
| --- | --- |
| App or journey | Storefront checkout |
| Environment | Prod |
| Version | Related frontend or service release |
| Backend service | `checkout-api` |
| Database | Actual instance/cluster and database |
| Network | Matching client, server/proxy, region, and port |
| Time | Absolute timestamps and observation windows |

Do not blindly apply the same `service` tag across sources. Frontend app names, API services, and database identifiers often differ. Mapping must rest on actual architecture and telemetry.

## 9. End-to-End Scenario: Slow Checkout

### 9.1. Initial Signals

The team maintains four monitoring designs:

| Source | Goal |
| --- | --- |
| RUM | Detect degradation in user checkout experience |
| Browser Synthetic | Verify checkout journey from chosen locations |
| Database | Spot waiting or long-running queries on dependent database |
| Network | Observe `checkout-api` to database/proxy endpoint |

One morning, RUM shows a user cohort on a new release experiencing rising slow views. Browser tests also slow down at an order-confirmation step.

### 9.2. Establish Impact Scope

The on-call responder checks:

- All browsers or one subset?
- One region or multiple regions?
- Does RUM have sufficient volume and steady sampling?
- Which release and ingress path is the Synthetic test hitting?
- Did assertions fail on timing, content, or missing element?

Do not jump to "database slow" just because the order-submission step took long.

### 9.3. From Request to Database

Matching request traces spend considerable time inside a database operation. DBM shows rising waiting query samples on the linked instance.

The responder confirms:

- Instance matches the dependency in traces.
- Same timeframe.
- Relevant query family.
- Wait states and blockers in available data.
- Database metrics still reporting steadily.

This evidence strengthens the database-wait hypothesis. Sample counts are still not cited directly as affected user requests.

### 9.4. Cross-Check Network

CNM shows no obvious jump in retransmits or connection indicators across checked scope. This supports focusing investigation on the database, while still verifying coverage and exact queries.

Do not write "network definitely has zero issues" solely from one clean query. Write specifically: "No notable change observed in inspected metrics and endpoint pairs."

### 9.5. Verify After Action

After addressing the cause per procedure:

- DBM waits drop.
- Corresponding traces shorten.
- Browser tests pass under configured criteria.
- Fresh RUM data shows improvement in the affected cohort.
- Network stays monitored.
- Monitors recover under their individual rules.

Do not demand every monitor flip states at the exact same second. Differing windows, data lifecycles, and test schedules produce natural offsets.

### 9.6. An Alternative Outcome Branch

If DBM and network look normal, browser tests report a missing button on the new release, and RUM logs matching JavaScript errors, shift hypotheses toward frontend.

Data sources serve to differentiate hypotheses. Having built a database monitor does not make the database the default suspect in every incident.

## 10. Choose Grouping Granularity and Avoid Unowned Alerts

### 10.1. Group by Where Action Can Happen

| Source | Potentially useful grouping |
| --- | --- |
| RUM | App, version, or sufficiently large cohort |
| Synthetics | Test and location per impact design |
| Database | Instance, cluster, database user, or suitable query family |
| CNM | Service pair, region, or workload |
| Network Path | Source-destination or probe group |
| NDM | Device-interface |

Grouping helps when different groups route to different owners or actions. Grouping by overly short-lived identifiers produces noisy groups lacking baselines and clear handoff.

### 10.2. Check Group Limits and Top Values

Sources may cap group counts or returned results. With many dimensions, confirm real scope in the editor and preview.

A low-traffic critical endpoint may drop out of a broad aggregated query. Split critical scopes instead of just piling on dimensions.

### 10.3. Separate Notification Grouping from Calculation

A query may need fine detail for diagnosis while notifications group at an actionable level. Check both choices so you neither flood channels nor hide critical groups.

Alerting teams must know where to open group lists and group-specific evidence.

## 11. Data Costs and Alert Reliability

### 11.1. Retention and Sampling Shape What Can Be Investigated

For retained event sources, retention choices affect queryability and opening detailed evidence. With RUM metrics computed pre-retention, aggregated sets can be wider than retained viewable events.

Do not treat inability to open a matching event as proof the aggregated metric is wrong. Understand the source's data pipeline.

### 11.2. Test Cadence Affects Sensitivity and Run Volume

More frequent Synthetic tests shorten scheduled detection time while creating more runs. Retries and extra locations also multiply executions.

Scale cadence to critical journeys and required reaction speed. Do not multiply locations just to make alerts feel "more certain" when extra locations represent no additional risk.

### 11.3. Detailed Collection Needs Purpose

DBM samples, network flows, RUM events, and traces aid diagnostics, yet not every dimension needs grouping or retention at maximum detail.

Prioritize:

- Broad enough impact signals to know when to respond.
- Enough granular evidence to investigate key scenarios.
- Stable tags connecting context.
- Pipeline monitoring to catch blind spots.

Do not promote every ID into a dimension just to query per entity in every monitor. Weigh value, group limits, and collection cost.

## 12. Notifications and Runbooks by Source

General template:

```text
Source and monitor:
Scope/group:
Triggered condition:
Value and unit:
Observation timeframe:
Data status:
Impact to confirm:
Follow-up evidence to open:
Owner:
```

Source-specific additions:

| Source | Context to include |
| --- | --- |
| RUM | App, view/cohort, version, metrics vs. retained events |
| Synthetics | Test, failed step/assertion, locations, and run type |
| DBM | Instance, sample/plan source, query family or wait state |
| CNM | Client, server, measure, and traffic direction |
| Network Path | Source, destination, Test Runs vs. Hops data type |
| NDM | Device, interface, status, or relevant metric |

Runbooks should guide recipients from existing evidence to the first verification step. Avoid a generic "service broken" alert covering both rising RUM error rates and silent Synthetic locations.

Test notifications only verify delivery paths and formatting within test scope. Data logic must be verified separately via queries, previews, or controlled runs.

## 13. Workflow for Rolling Out a Multi-Source Monitor Suite

1. Select one critical user journey.
2. Map components and already-collected sources.
3. Choose an impact signal from RUM or Synthetics as fitting.
4. Pick database/network monitors with clear actions and diagnostic value.
5. Verify scopes and mappings across sources.
6. Document counts, measures, ratios, and timing definitions.
7. Check missing data and unseen groups.
8. Compare preview against normal periods and known impacts.
9. Test notifications to authorized targets.
10. Track post-rollout quality and keep owners updated.

Do not build every monitor at once. Completing one clean path from impact → actionable diagnostic evidence beats a long list of unlinked alerts.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Dividing RUM error events by views and calling it % errored views | Nonsensical ratio, can exceed 100% | Use matching units for numerator and denominator |
| Assuming RUM metrics and retained events share the exact same set | Hard-to-reconcile numbers and missing events | Document source, sampling, and retention |
| Treating one Synthetic Fail as an immediate alert | Ignores retries, duration, and locations | Read full test alerting rules |
| Treating passing CI tests as scheduled monitor recovery | Compares wrong execution type | Check run type and monitor status |
| Calling DBM sample count total query executions | Misjudges load or impact | Confirm measurement and snapshot nature |
| Treating Explain plan cost as ms | Wrong thresholds and conclusions | Read cost in plan context |
| Treating TCP RTT as full request latency | Misisolates layer | Cross-check traces and measure definitions |
| Calling retransmits user packet loss | Overstates data | Keep exact TCP-layer unit |
| Hiding N/A without checking coverage | Drops untagged traffic silently | Inspect tags and excluded data |
| Grouping by every available ID | Unmanageable groups or hits limits | Pick stable actionable units |
| Treating no data as success | Misses lost visibility | Design source-specific missing-data policies |
| Alerting only when all four sources turn red | Misses single-layer failures | Combine conditions only per true requirements |
| Calling async monitor state changes a bug | Ignores differing data cadences | Align timelines by window and lifecycle |

## 15. Lab Exercises

### Part A: Pick the Source Matching the Question

For each question, pick the starting source and explain its limits:

1. Mobile users on a new version see rising errors.
2. Login page must stay reachable when real users are absent.
3. A database has more waiting queries than normal.
4. Connections from an API service to a DB proxy show rising retransmits.
5. A switch interface shows operational errors.
6. Probes from one region to an endpoint show rising packet loss.

Do not stop at product names; note target, measure, and follow-up evidence.

### Part B: Check RUM Ratio Definitions

Given 50 views, 8 views with errors, and 24 error events:

1. What is the errored-view rate?
2. What is the average number of errors per view?
3. Why must both quantities carry different monitor names?
4. If retention keeps only a fraction of sessions, what must be checked before using retained events?

Illustrative results: 8/50 = 16% errored views; 24/50 = 0.48 errors per view. Real datasets must be verified by source and lifecycle.

### Part C: Design Synthetic Alerting Rules

A test runs from two locations. The team wants to catch local outages in a key location while dampening transient glitches.

Document:

- Journey and assertions.
- Test frequency.
- Fast retries.
- Minimum duration.
- Location rule.
- How to tell test failure apart from missing location results.
- Evidence to open upon alert.

Explain why requiring "both locations must fail" can miss the local-outage goal.

### Part D: Read DBM Data

Select one query sample in a learning environment and record:

- Instance/database.
- Wait state and duration in displayed units.
- Is this the total of all executions?
- Are corresponding Query Metrics available?
- What does Explain plan cost mean?
- If building a monitor, would you count events, unique values, or a specific measure?

Do not conclude the whole database is slow from one isolated sample.

### Part E: Choose a Network Monitor

Compare three designs:

```text
A. Agent checking TCP endpoint.
B. CNM observing client-service → server-service traffic.
C. Network Path measuring source → destination probes.
```

Record vantage point, output data, what each design confirms, and what it does not confirm.

### Part F: Multi-Source Incident Handover

Build a hypothetical timeline containing:

- Rising RUM errors.
- Browser Synthetic failing a step.
- Rising DBM waiting queries.
- CNM showing no clear change in observed scope.

Write conclusions split into three parts: observed, hypotheses, and unverified. Do not conclude the network is definitely fine or the database is definitely root cause purely from the status list.

## 16. Self-Check Questions

1. Why must monitor selection begin with data source and vantage point?
2. How do pre-retention RUM metrics differ from retained events?
3. Does "100% ingested traffic" include sessions the SDK never sent?
4. Why does error event count not equal affected session count?
5. Which settings decide when a Synthetic failure becomes an alert?
6. How do Query Samples differ from total query executions?
7. Is Explain plan cost measured in time or billing currency?
8. How do Agent network checks, CNM, and Network Path differ in vantage point?
9. Why does TCP RTT not represent full request duration?
10. When groups vanish, why check no-data/below policies?
11. What context must be preserved when pivoting from RUM to DBM or network?
12. Why avoid requiring all sources to fail before responding?

A source-aligned monitor suite succeeds when each condition has a clear quantity, proper scope, and concrete action. Connecting sources tests hypotheses and clarifies impact, while conclusion reliability depends on what each source genuinely observed.

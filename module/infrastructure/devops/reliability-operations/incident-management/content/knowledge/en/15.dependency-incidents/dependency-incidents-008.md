# Monitoring Provider Status While Independently Verifying Real Impact

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** A booking platform sees timely payment completion drop in region A. The payment provider's status page marks all components Operational; the latest support update reads “No known issue.” Internal dashboards still show 2xx responses, yet p99 climbed sharply, callbacks arrive late, and several transactions sit UNKNOWN. One engineer thinks the incident is over because the status page is green; another wants to declare a provider-wide outage. Both conclusions go beyond what available evidence proves.

Vendor-published status is an **important signal**, yet it reflects only the scope and definitions the vendor tracks. It never proves every customer account, endpoint, region, and journey is healthy. Conversely, one affected customer cohort does not automatically mean the vendor's entire platform is down.

The required capability is **tracking vendor status and actual internal impact in parallel**, correlating signals across matching scope and time, managing unknowns, and deciding when incidents reach mitigated/recovered/closed. This belongs to DEVOPS_INCIDENT_MANAGEMENT: detection, impact classification, Incident Command, investigation, mitigation, recovery verification, communication, and blameless postmortems.

**Learning outcomes:** After this lesson, learners will be able to:

1. Distinguish vendor status pages, component statuses, support updates, health APIs, maintenance notices, and customer-facing SLIs.
2. Identify exact products, endpoints, methods, accounts, tenants, regions, POPs, environments, and operation types.
3. Evaluate timestamps, timezones, freshness, aggregation windows, sampling, and data coverage.
4. Cross-check vendor status against RUM, synthetics, logs, metrics, traces, queues, and business ledgers.
5. Distinguish availability, latency, timely valid completion, correctness, and data fallout.
6. Detect “false green” statuses, missing telemetry, partial degradation, and account-specific issues.
7. Design dashboards, alerts, polling cadences, and owned incident timelines.
8. Communicate facts/unknowns and next checkpoints without exaggerating or downplaying impact.
9. Verify mitigation/recovery across cohorts and business journeys.
10. Drill, hand off, and continuously improve vendor status monitoring post-incident.

## 1. Two separate questions to track

In dependency incidents, always separate:

**The vendor question:** Which components/services does the provider announce as degraded, where, during what window, and what is their investigation/mitigation status?

**The user question:** Which of our journeys are impacted, how many logical operations fail to complete on time, is data state safe, and what consequences do customers still face?

These questions relate yet never replace each other. A vendor can report Operational while one merchant account is throttled; a consumer can time out from internal DNS/egress while the vendor is totally healthy; a component may be mitigated while callback/queue backlogs linger.

### 1.1. Four status layers

| Layer | Examples | Primarily answers |
| --- | --- | --- |
| **Vendor component state** | Operational, Degraded, Partial outage, Major outage, Maintenance | What is the vendor publishing about the component? |
| **Vendor support state** | Acknowledged, Investigating, Mitigating, Monitoring, Resolved | Where does our specific support case stand? |
| **Technical path state** | DNS/connect/TLS, latency, 429/5xx, pools, queues | Is the request path from our system working? |
| **Business/user state** | Timely valid completion, pending, UNKNOWN, duplicates, backlog | Are users finishing tasks accurately and safely? |

Never collapse these four layers into a single red/green indicator. Display them side by side while preserving separate definitions and sources.

### 1.2. Status is not root cause

“Degraded” is a status label, not an explanation why. “Operational” is a label under vendor criteria, not proof against account/regional errors. “Investigating” does not mean the vendor found root cause. Every causal conclusion needs concrete evidence.

## 2. Types of vendor status information

| Source | Typical contents | Limitations |
| --- | --- | --- |
| **Public status page** | Component status, incident notices, maintenance | Often aggregated, delayed, or silent on specific accounts |
| **Private/account status** | Tenant/account-specific health or notices | Covers only supported accounts and features |
| **Status API/feed** | Machine-readable component statuses and events | Requires understanding schemas, polling, caching, timestamps |
| **Support cases** | Investigation for specific accounts/request IDs | Reflects only that case and vendor-supplied info |
| **Email/notifications** | Maintenance, incident, mitigation notices | Can lag, fail forwarding, or lack clear timezones |
| **Vendor health endpoint** | Probes against a specific endpoint/operation | May bypass full business data paths |
| **Service dashboard/portal** | Usage, quotas, errors, account events | Metric definitions and retention may be limited |
| **Post-incident report** | Timeline, cause, mitigation, follow-up | Arrives post-event; scope may differ from internal impact |

### 2.1. Public status pages

Public status pages help to:

- See whether the vendor has declared an event;
- Identify which components and regions the vendor believes are affected;
- Track timelines, maintenance, and mitigation updates;
- Give support cases and stakeholders a shared reference.

They rarely replace telemetry per merchant/account, endpoint, API method, POP, or customer cohort.

### 2.2. Private support cases

Private cases yield sharper info on request IDs, account throttling, or tenants. Even so, case statements are **single-source evidence**—cross-check against your own user outcomes, logs, and data.

### 2.3. Maintenance notices

Maintenance may be planned, emergency, rolling, or regional. Inspect:

- Start/end times and timezone;
- Affected components, endpoints, accounts/regions;
- Expected impact: connection resets, latency, failovers, read-only modes, or quotas;
- Whether client-side actions are needed;
- Which channels carry schedule changes or completion notices.

Do not assume every maintenance window triggers an incident; likewise do not dismiss a notice simply because one isolated probe looks clean.

## 3. Understanding status semantics

Label names vary across vendors. The table below outlines conceptual interpretations rather than a universal taxonomy:

| Status | Typical interpretation | What to verify |
| --- | --- | --- |
| **Operational/Available** | Vendor detects no incident under published criteria | Scope, account, endpoint, metrics, freshness |
| **Degraded performance** | Some requests slow/failing or quality reduced | Magnitude, region, operation, customer impact |
| **Partial outage** | Subset of components/regions/features unavailable | What still works vs. what is down |
| **Major outage** | Broad degradation per vendor definition | Does scope include our accounts? |
| **Under maintenance** | Active maintenance work | Planned window, impact, rollback, completion |
| **Investigating** | Vendor is looking into symptoms | Which symptoms have they confirmed? |
| **Identified** | Vendor names a factor/condition | Hypothesis, finding, or confirmed cause? |
| **Monitoring** | Mitigation deployed and under observation | Which metrics, scope, and observation duration? |
| **Resolved** | Vendor closed event per their process | Any remaining backlogs, delayed effects, or account issues? |

### 3.1. “Resolved” does not mean “all consequences ended”

Vendors often close incidents once components recover. Requests accepted earlier may still sit:

- In queues or retry buffers;
- With results not yet returned to clients;
- Awaiting webhooks/callbacks;
- Needing transaction reconciliation;
- Lagging in downstream processing;
- Stranded in DLQs or expired jobs.

Your organization must manage these tasks with owners and business deadlines even after vendor status switches to Resolved.

### 3.2. “Identified” is not always the final RCA

A vendor may have spotted one contributing factor without proving the whole causal chain. Record exact confidence and timestamps; final RCAs often evolve post-incident.

## 4. Status scope: component, account, region, and operation

A green product-level status can mask a localized yet severe breakdown in your journey.

| Scope dimension | Examples | Questions |
| --- | --- | --- |
| Product/service | Payment API, Identity, Messaging | Which exact product is reported? |
| Component | Authorize, token issuance, webhooks, DNS | Which specific piece? |
| API version | v1/v2, SDK version | Is only one version affected? |
| Operation type | authorize, capture, refund, query | Which operations fail/slow? |
| Account/merchant | One merchant account or project | Is there account-specific throttling/blocking? |
| Tenant/customer | One tenant cohort | Is scope tenant-bounded? |
| Region/zone/POP | Region A, edge POP B | Is the fault localized? |
| Network path | Egress/NAT/resolver/ISP | Which path carries traffic? |
| Environment | Production/sandbox | Are test and live data separated? |
| Time window | A 5-minute spike or maintenance window | Is the status still fresh? |

### 4.1. Recording known vs. unknown scope

For example:

- **Confirmed affected:** production, merchant alias M1, authorize endpoint, egress region A.
- **Not observed:** COD flow and subscription renewals.
- **Unknown:** provider processing region, other merchant accounts.

Never infer the vendor's whole product is broken because one account fails. Likewise never assume other accounts are healthy without traffic or measurements.

### 4.2. User region is not processing region

Separate:

- User origin/edge region;
- Consumer workload region;
- DNS resolver/egress region;
- Vendor endpoint/POP;
- Provider processing region if disclosed.

Do not guess provider regions from hostnames, IPs, or user location without reliable confirmation.

## 5. Data paths for cross-checking status

~~~mermaid
flowchart LR
    U["User journey"] --> C["Consumer service"]
    C --> A["SDK / Adapter"]
    A --> N["DNS / Egress / TLS"]
    N --> V["Vendor endpoint"]
    V --> P["Provider processing"]
    P --> W["Webhook / callback"]
    W --> D["Business ledger / state"]
    C -.-> M["Internal metrics / logs / traces"]
    A -.-> M
    N -.-> M
    V -.-> S["Vendor status / support / portal"]
    P -.-> S
    D -.-> B["Business outcome"]
    M -.-> X["Incident evidence"]
    S -.-> X
    B -.-> X
~~~

This diagram highlights that vendor status is one branch of evidence; internal telemetry and business outcomes form the other branches. Join them using matching timestamps, scope, and identifiers.

### 5.1. Internal data sources

- **RUM:** real browser/mobile user experience by cohort and version;
- **Synthetics:** controlled probes measuring chosen steps;
- **Metrics:** rates, errors, durations, histograms, queues, saturation;
- **Logs:** errors, response metadata, config versions, operation states;
- **Traces:** hop timings, parent/child spans, retry attempts, error origins;
- **Business ledger:** payment/booking/order states, pending items, reconciliation;
- **Support/CS:** customer reports, case counts, impact descriptions;
- **Deployment/change records:** releases, configs, secrets, certs, routing.

### 5.2. Vendor sources

- Public/private status pages;
- Status APIs/webhooks/emails;
- Support case comments;
- Provider request lookups;
- Quota/usage/account dashboards;
- Maintenance/change notices;
- Post-incident reports.

Each source needs an **owner, access path, definition, freshness check, and known limits**.

## 6. Availability alone cannot describe health

A component returning 2xx can still break journeys:

- Responses arrive past user deadlines;
- API succeeds while business commits fail;
- Provider accepts while delivery lags;
- Requests queue with oldest age exceeding limits;
- Subset of tenants/regions fails while aggregate totals look fine;
- Low error rate hides high-value transactions stuck UNKNOWN.

### 6.1. Dimensions of health

| Dimension | Question | Illustrative metric |
| --- | --- | --- |
| Availability | Are valid contract replies returning? | Success/error rate per contract |
| Latency | Fast enough? | p50/p95/p99, threshold exceedance |
| Timeliness | Finishing before deadlines? | Timely valid completion |
| Correctness | Accurate and non-duplicated outcomes? | Duplicates/conflicts/data mismatches |
| Completeness | Did downstream work finish? | Callback/delivery/queue completion |
| Capacity | Headroom for load? | QPS, concurrency, quotas, saturation |
| Freshness | Are measurements recent? | Last ingest/last successful poll |
| Scope coverage | Are critical segments observed? | Cohort/region/tenant sample coverage |

### 6.2. Journey-based SLIs

Define distinct SLIs for logins, payment authorizations, bookings, notifications, and key flows. Example:

**Timely valid payment completion** = logical payment operations confirmed accurate and completed within deadline / eligible logical operations in the same window.

Denominators must accurately capture eligible operations, treating cancellations/abandonments/duplicates consistently per approved definition. Never replace logical operations with HTTP attempts.

### 6.3. Vendor API success vs. user success

Vendors measure 2xx HTTP replies; consumers measure final user outcomes. The two metrics answer different questions. If they cannot be linked cleanly, note the gap rather than substituting one for the other.

## 7. Green status page yet red user impact

This demands analytical rigor, not discarding either source.

### 7.1. Hypotheses to inspect

1. **Account-specific:** quotas, merchant settings, projects, tenants, or credentials.
2. **Endpoint/method-specific:** only authorize, capture, or webhooks slowed.
3. **Regional/POP-specific:** one POP/region/network path degraded.
4. **Latency degradation:** availability high while tail latency breaches deadlines.
5. **Partial failure:** subset of requests/tenants/versions failing.
6. **Local path:** consumer-side DNS, egress, NAT, TLS, pools, or SDK.
7. **Data-plane/control-plane mismatch:** API works while callbacks, status queries, or dashboards lag.
8. **Observability gap:** aggregated status page or internal telemetry missing samples.

### 7.2. Investigation approach

- Pinpoint exact component/endpoint/account/region.
- Collect representative provider references and timezone-anchored windows.
- Compare client phase timings with provider-side durations if supplied.
- Cross-check other cohorts, regions, or operations only where valid traffic/metrics exist.
- Inspect DNS/connect/TLS/pools/queues and internal changes.
- Ask vendor support about scope, request receipt, quotas, and account-specific status.
- Record facts/hypotheses/unknowns and next verification checks.

### 7.3. Avoid forcing both sources into one premature claim

You can report:

“Vendor public status currently reads Operational. Internal telemetry records payment authorization p99 breaching deadlines on production account M1, egress region A. We have not yet determined whether this is an account-specific provider issue or a client/network path issue; the vendor is checking attached request references.”

This statement is accurate: both vendor status and user impact are preserved, and causation remains open.

## 8. Red vendor status yet no internal impact seen

A vendor may announce an incident in a region/component you do not actively use or lack current traffic in.

### 8.1. Steps to take

- Determine exact component/region/account scope;
- Check architecture and dependency maps for usage of that component;
- Check live traffic, backup routes, and potentially exposed cohorts;
- Run bounded synthetic/read-only probes along relevant paths;
- Watch user SLIs, queues, and data states;
- Assess cascade risks and prepare runbook mitigations.

### 8.2. Never declare “unaffected” without traffic

Zero errors in an affected region may simply mean **zero observations**. During low traffic or standby states, record “no impact observed in current scope; coverage limited” rather than “unaffected.”

### 8.3. Prepare by blast radius

An unused primary component can still raise risk if it underpins failover, backups, auth, telemetry, or control planes. Check **criticality and transitive dependencies**, not only live traffic.

## 9. Timestamps, freshness, and update lag

Status data is useful only alongside **when it was observed and when it was updated**.

### 9.1. Distinct timestamps

| Timestamp | Meaning |
| --- | --- |
| Event occurred at | When vendor states event started/happened |
| Vendor published at | When status page posted the update |
| Vendor updated at | Last time status content actually changed |
| Retrieved at | When your system fetched the status |
| Observed at | When internal telemetry caught the signal |
| Ingested at | When data reached monitoring storage |
| Business completed at | When business operation finished |

Never treat `retrieved_at` as event time. Cached status APIs can return HTTP 200 long after vendor content stopped updating.

### 9.2. Time standards

Prefer ISO 8601 UTC or explicit offset timestamps, e.g.:

~~~text
event_started_at: 2026-12-01T03:00:00Z
vendor_published_at: 2026-12-01T03:07:00Z
retrieved_at: 2026-12-01T03:08:12Z
internal_observed_at: 2026-12-01T03:02:31Z
~~~

Timestamps above are illustrative. Record timezones/clock sources and account for skew across systems.

### 9.3. Freshness age

Compute data age at current time:

**Freshness age = now − source_updated_at**.

If `source_updated_at` is unavailable, track successful fetch timestamps clearly labeled as **retrieval freshness**, never event freshness. Never assume status is current simply because the API returned 200.

### 9.4. Two kinds of staleness

- **Stale status:** Vendor text stopped updating for a long stretch or feed stalled.
- **Stale internal telemetry:** Metrics/logs stopped ingesting; dashboards display frozen history.

Staleness on one side never refutes signals on the other. Dashboards should display freshness per source independently.

## 10. Polling status APIs and notification feeds

Where vendors expose status APIs/feeds, consumption must remain bounded and contract-compliant.

### 10.1. Polling design

- Use contract-appropriate polling intervals; never hammer endpoints.
- Honor rate limits, cache headers, ETag/Last-Modified, or cursors where supported.
- Apply backoff/jitter on status endpoint failures.
- Isolate timeouts and retry budgets for status polling.
- Distinguish API polling failure from actual vendor component health.
- Store source timestamps, retrieval timestamps, response codes, and data versions.
- Alert on stale/missing polls; never default component state to Operational.

### 10.2. Notification webhooks/feeds

When vendors push status events:

- Verify signatures/origins per contract;
- Persist events durably before ACKing where needed;
- Deduplicate by event ID;
- Handle out-of-order and duplicate updates;
- Retain raw events per retention policy, redacting if needed;
- Periodically reconcile against the status API/page to catch dropped events.

### 10.3. Never replace service monitoring with polling

Status APIs rarely capture user-facing journeys or account-specific faults. Pair status feeds with **RUM, synthetics, internal SLIs, logs/traces, and business data**.

## 11. Polling failure is not a vendor outage

If the status endpoint returns 5xx, DNS failures, or auth errors, causes include:

- Vendor's status page service failed (unrelated to data plane);
- Internal network/egress cannot reach the status host;
- Status API credentials/tokens expired;
- Rate limiting or proxy blocks;
- Feed schema changed;
- Client parser broke after an update.

Track **status source availability** separately from **vendor product health**. Never flip all components to Major Outage just because the polling agent lost access to the status page.

## 12. Sampling, sample counts, and statistical limits

“Operational” statuses or “0 errors” can rest on unrepresentative samples. Always check:

- How many logical operations/requests were measured?
- Which accounts/regions/cohorts did samples come from?
- Is sampling happening at clients, gateways, tracing, or the vendor?
- Are timed-out, cancelled, or abandoned requests excluded?
- Is there missing data or collector downtime?
- Is the aggregation window 1 minute, 5 minutes, or longer?
- Is the metric a mean, percentile, or threshold exceedance?

### 12.1. Never draw hard claims from tiny-sample p99s

With only a few requests per window, percentiles swing wildly. Report sample counts and lean on histograms/threshold exceedances, specific request examples, or longer windows per policy—without stretching windows so wide they blur incident onset.

### 12.2. Aggregation hides partial outages

Large healthy regions mask tiny broken POPs or tenants in global averages. Slice dashboards by **region, account/tenant, endpoint/method, client version, and operation type** where data volume and policy allow.

### 12.3. Never sum percentiles

Never add hop p99s to estimate journey p99, and never average regional p99s to estimate global p99. Use end-to-end traces/SLIs or properly merged histograms.

## 13. Detecting stale telemetry or sample loss

Dashboards look great when **fresh data stops arriving**. Treat freshness as an independent health signal during incidents.

### 13.1. Freshness checks

- Last successful scrape/poll;
- Last event/log ingest;
- Age of newest sample;
- Collector/agent health and queue backlogs;
- Expected vs. received series/partitions;
- Missing regions/tenants/endpoints;
- Clock sync and timestamp parsing errors;
- Dashboard query/cache refresh timestamps.

### 13.2. Distinguish zero from missing

**Zero errors** means measurements arrived and observed zero faults in scope. **No data** means blindness. Never render missing data as `0`; display `UNKNOWN`/`STALE` and fire telemetry pipeline alerts.

### 13.3. Independent sources

When a collector breaks, cross-check via independent telemetry: gateway counters, app logs, provider request lookups, synthetic probes, or business ledgers. Two dashboards reading the same broken collector are not independent sources.

### 13.4. Coordinated omission

A probe waiting for each reply before sending the next skips intervals when the system hangs, understating tail latency. Account for workload/measurement models, document sample generation, and never compare mismatched benchmark methodologies directly.

## 14. RUM, synthetics, and business telemetry

These three sources complement each other:

| Source | Strengths | Limits |
| --- | --- | --- |
| **RUM** | Real user experience, cohorts, browsers/devices/networks | Sampling, ad blockers, client clocks, privacy limits |
| **Synthetics** | Controlled probes comparing endpoints/regions on schedule | Never captures all traffic, accounts, or real data |
| **Business telemetry** | Final outcomes, logical operations, pending/duplicates | Can lag and requires business definitions |

### 14.1. Designing synthetic probes

Probes should:

- Target exact endpoints/operations under watch;
- Use read-only calls or test accounts/sandboxes when side effects exist;
- Enforce isolated rates, timeouts, deadlines, and budgets;
- Separate probe health from production user traffic;
- Run from meaningful regions without creating excessive load;
- Carry distinct correlation IDs isolated from real transactions;
- Track sample counts, last success, and last failure;
- Have named owners, schedules, expiries, and runbooks when failing.

### 14.2. Passing probes do not prove all customers succeed

A synthetic transaction may hit a test account or different POP from production merchants. Always note **probe scope**. Never use a passing synthetic to dismiss red RUM/SLIs.

### 14.3. Failing probes also do not prove vendor fault

Probes can fail from runner outages, DNS resolvers, expired test credentials, stale test data, or local networking. Inspect runner health, paths, and pre/post-dependency steps, classifying faults by phase.

## 15. Correlating vendor status with internal telemetry

Map fields across sources:

| Field | Vendor source | Internal source | Used for |
| --- | --- | --- | --- |
| Event time | Incident start/update timestamp | First observed / SLI breach | Aligning windows |
| Component | Component name | Dependency/endpoint mapping | Linking exact services |
| Region/POP | Vendor region/POP | Egress/client/workload region | Checking partial scope |
| Account | Merchant/project/tenant alias | Internal account mapping | Spotting account-specific issues |
| Request reference | Provider request ID | Operation/attempt/trace map | Tracing exact requests |
| State | Operational/degraded/monitoring | User SLIs/technical health | Cross-checking outcomes |
| Change | Vendor maintenance/deploy notice | Internal release/config event | Checking correlation |

### 15.1. Correlation is not causation

Two events sharing timestamps do not prove one caused the other. Vendor maintenance at 10:00 and internal latency rising at 10:01 is a strong clue to investigate—still check endpoints, regions, paths, and internal changes.

### 15.2. Before–during–after comparisons

Pick baselines with matching traffic types and cohorts across:

- Pre-incident;
- Onset window;
- Peak impact;
- Post-vendor mitigation;
- Post-internal mitigation;
- Recovery window.

Keep metric definitions, timezones, and sample scopes constant. If traffic mix shifted sharply, note why comparisons are indirect.

## 16. Dashboards tracking both vendor and user impact

Dashboards should place **both signal groups side by side**, never collapsing them into an opaque single health score.

### 16.1. Suggested layout

| Panel area | Contents |
| --- | --- |
| **Vendor status** | Component, incident ID, vendor state, source updated, retrieved at, status age |
| **Vendor scope** | Product, endpoint, account alias, region/POP, maintenance |
| **Customer impact** | Timely valid completion, affected logical operations, cohorts/regions |
| **Technical path** | DNS/connect/TLS, pool wait, upstream duration, 429/5xx/timeouts |
| **Tail latency** | p50/p95/p99, threshold exceedance, sample count/window |
| **Data state** | UNKNOWNs, pending, duplicates, callback and reconciliation age |
| **Capacity** | QPS, concurrency, quota/headroom, queue depth/oldest age |
| **Telemetry health** | Last ingest, scrape/poll success, missing series, source freshness |
| **Incident operations** | IC, Liaison, support case ID, last update, next checkpoint |

### 16.2. Essential filters

- Environment;
- Product/dependency;
- API version, endpoint, and method;
- Account/tenant alias;
- Client egress region and provider region/POP;
- Operation type;
- SDK/client version;
- Time window and source.

Never expose raw customer IDs or provider secrets as dashboard labels. Use policy-compliant aliases/pseudonymous dimensions.

### 16.3. Displaying status per source

Example:

| Source | Status | Freshness | Notes |
| --- | --- | --- | --- |
| Vendor public status | Operational | Updated 3 min ago | Public scope, not per-account |
| Vendor support case | Investigating | Updated 2 min ago | Tracing 8 provider references |
| Internal payment SLI | Degraded | 30 seconds | Region A, prepaid authorization |
| Internal traces | Elevated latency | 20 seconds | Normal pool wait, slow upstream span |
| Payment ledger | Pending/UNKNOWN | 45 seconds | 24 operations reconciling |

Values are illustrative. This layout prevents readers from confusing vendor status with your actual impact.

## 17. Multi-signal alerting

Good alerts combine **impact, technical symptoms, scope, and telemetry freshness**.

| Alert | Conceptual combined condition | Action |
| --- | --- | --- |
| User journey degraded | Timely completion drops with sufficient samples | On-call/IC assesses severity |
| Vendor incident overlaps | Vendor component incident matches scope/time window | Open/attach evidence to support case |
| Account-specific issue | One account/tenant fails while others look normal | Vendor Liaison checks quota/account |
| Partial region failure | One region/POP degrades while others stay healthy | Regional network/vendor check |
| Status feed stale | Source age/poll failures breach policy | Notify telemetry owner; never assume Operational |
| Business state risk | UNKNOWN/duplicates/queue age breach guardrails | Page Data/Business Owner |
| False recovery risk | HTTP errors fall alongside falling traffic/completions | Inspect circuits, drops, sample coverage |
| Unverified vendor mitigation | Vendor marks resolved while internal SLIs still fail | Keep incident/monitoring active, clarify scope |

### 17.1. Preventing alert storms

Group alerts sharing a dependency/incident, using conditional suppression and clear escalation. Never suppress hard alerts on duplicates/data integrity or lost critical telemetry just because a vendor declared an incident.

### 17.2. Alerts must be actionable

Include:

- Signal and metric;
- Scope and time window;
- Sample count/freshness;
- Runbook/action owner;
- Active vendor case if any;
- Question requiring an answer.

An alert saying only “vendor status changed” without component/scope/impact rarely gives responders enough to act.

## 18. Tracking state transitions through the lifecycle

A vendor incident commonly transitions through:

~~~mermaid
stateDiagram-v2
    [*] --> NoPublishedIncident
    NoPublishedIncident --> Investigating: Vendor publishes investigation
    Investigating --> Identified: Vendor states finding
    Identified --> Mitigating: Mitigation starts
    Mitigating --> Monitoring: Vendor monitors change
    Monitoring --> Resolved: Vendor closes incident
    Monitoring --> Investigating: Impact returns / new scope
    Resolved --> Investigating: Recurrence / reopened event
~~~

This depicts vendor-published state, not the consumer's recovery state machine. Internally you may remain **Investigating** after the vendor marks Resolved, or **Monitoring** before the vendor publishes anything.

### 18.1. Log transitions, not just the latest snapshot

At every transition, record:

- Source and component;
- Old/new state;
- Source event time and retrieved time;
- Incident/update ID;
- Scope text;
- What changed;
- Recorder;
- Internal impact at that instant;
- Decisions/next actions.

Snapshots alone cannot build timelines, measure disclosure lag, or explain why mitigation choices were made.

## 19. Monitoring and checkpoint cadence during incidents

Cadence depends on severity, volatility, and support tiers. No single polling or update interval fits every incident.

### 19.1. Two separate cadences

- **Telemetry cadence:** scrape/poll/event ingest per monitoring design and vendor contract.
- **Human update cadence:** when IC/Vendor Liaison briefs bridges, stakeholders, support cases, and customers.

Do not wait for status-page updates to brief internally when user impact climbs. Conversely, do not blast customer bulletins for every minor wording tweak on a vendor page lacking new impact.

### 19.2. Questions every checkpoint should answer

1. Is user impact rising, falling, or steady?
2. Are vendor status/sources fresh and matching scope?
3. Any new request references or findings?
4. How do internal technical paths and business states look?
5. Which mitigations are running, with what owners and risks?
6. Need escalation or severity adjustment?
7. When is the next checkpoint and who owns it?

### 19.3. When there is no new update

State “no material change observed” with window and source. Highlight what stays UNKNOWN and who is checking it. Never pad updates with fabricated ETAs or guessed causes.

## 20. Tracking multiple dependencies simultaneously

Services depend on cloud, DNS, identity, payments, messaging, databases, and observability. Monitor the **dependency graph**, not one status page.

### 20.1. Dependency matrix

| Dependency | Critical journey | Vendor source | Internal SLI | Shared failure domain | Owner |
| --- | --- | --- | --- | --- | --- |
| Identity | Login/sessions | Status + support | Login success/latency | DNS, KMS, SSO control plane | IAM |
| Payment | Checkout | Status + merchant portal | Timely payment completion | Egress, DNS, ledger | Payments |
| Messaging | Booking confirmation | Status + delivery API | Delivery/oldest age | Event bus, DNS | Messaging |
| Database | Booking/orders | Cloud health + DB metrics | Commit success/latency | Region, network, storage | Data |
| CDN/edge | Web/API access | POP status | RUM/TTFB | DNS, ISP, origin | Edge |
| Observability | Incident response | Monitoring vendor status | Freshness/coverage | SSO, network, collectors | SRE |

### 20.2. Shared dependencies

Two distinct vendors can share DNS, cloud regions, certificate authorities, network egress, or identity. When multiple components degrade together, inspect **common failure domains** before opening unrelated incidents—while still verifying correlation via timings and call paths.

### 20.3. Avoid letting one aggregate score mask risk

If one critical dependency turns red while five others stay green, an arithmetic average still looks healthy. Display per-dependency and per-journey status highlighting **criticality/impact**.

## 21. Workflow for monitoring vendor status during an incident

### 21.1. On detection

1. Open an internal incident based on user impact.
2. Identify dependency, product, endpoint, operation, account, region, and environment.
3. Inspect status page/feed and record source timestamp and retrieved timestamp.
4. Collect internal SLIs, phase timings, request references, and business state.
5. Separate facts, hypotheses, unknowns; verify telemetry freshness.
6. Assign Vendor Liaison; open/update support case per tier.
7. Set checkpoints for IC, vendor, and stakeholders.

### 21.2. During investigation

- Track vendor status transitions and support case updates;
- Track user SLIs/technical paths/data state independently;
- Version evidence updates and request references;
- Compare across regions/accounts/cohorts;
- Check maintenance/change notices;
- Escalate if impact climbs or response targets slip;
- Review proposed mitigations under internal authority.

### 21.3. When vendor reports mitigation

1. Record scope and timestamp of vendor change;
2. Verify internal technical path;
3. Verify business completions and state consistency;
4. Track backlogs, callbacks, queues, and pending transactions;
5. Monitor across a full stability window per SLO/runbook;
6. Brief stakeholders strictly within verified scope;
7. Transition incident state only when internal criteria pass.

### 21.4. When vendor closes the incident

Log the vendor incident/case ID and final state, yet keep watching:

- Pending/UNKNOWN operations;
- Webhooks/callbacks and settlements;
- DLQs/backlogs/oldest age;
- Tenants/regions lacking sufficient samples;
- Customer support tickets;
- Temporary workarounds and configs needing cleanup;
- Follow-up RCA/vendor report.

## 22. Decision matrix when two sources disagree

| Vendor status | Internal user SLI | Interpretation | Action |
| --- | --- | --- | --- |
| Operational | Healthy | No impact observed in current scope | Keep monitoring on cadence |
| Operational | Degraded | Possible account/endpoint/local path/latency/partial issue | Open/maintain investigation, send evidence |
| Degraded | Healthy | Vendor fault may sit outside your active traffic/scope | Assess blast radius, prepare and watch |
| Degraded | Degraded | Sources align to some degree | Coordinate incident, scope, and mitigation |
| Resolved | Degraded | Recovery incomplete on consumer or alternate scope | Keep incident/monitoring active; hunt backlogs/local bugs |
| Stale/Unavailable | Healthy | Lost vendor status; internal shows no impact yet | Mark vendor state UNKNOWN; keep internal watch |
| Stale/Unavailable | Degraded | Lost status source alongside live user impact | Increase independent checks, open support case |
| Maintenance | Degraded | Potentially related; cross-check window/scope | Verify change, request path, and impact |

### 22.1. Decision rules

- **Never downgrade severity solely because vendor status is green.**
- **Never declare vendor-wide severity solely because one internal cohort is red.**
- Never equate missing data with zero impact.
- Never wait for vendor root-cause confirmation to start safe internal mitigations.
- Explicitly document what is confirmed vs. still unclear.

## 23. Internal status communication format

Internal updates should show **what the vendor says, what our system sees, and what happens next**.

~~~text
DEPENDENCY STATUS UPDATE — INTERNAL
Incident ID: <INC-ID>
As of: <ISO 8601 timestamp + timezone>
Service/journey: <affected journey>

VENDOR VIEW:
- Provider/component: <name>
- Published status: <state>
- Source updated at: <timestamp>
- Retrieved at: <timestamp>
- Scope stated by vendor: <region/component/account if known>
- Support case: <case ID, owner, latest update>

OUR OBSERVATIONS:
- User SLI: <current vs baseline, window, sample count>
- Technical path: <latency/errors/phase>
- Affected scope: <account/tenant/region/operation>
- Data state: <pending/UNKNOWN/duplicate/backlog>
- Telemetry freshness: <last ingest and coverage>

FACTS / UNKNOWNS:
- Confirmed: <facts and source>
- Unknown: <questions and owner>
- Hypotheses: <clearly labeled>

ACTION:
- <internal mitigation and vendor request>
- Owner: <role>
- Next checkpoint: <timestamp + timezone>
~~~

## 24. Customer messaging when vendor status and impact diverge

Customers care about **how the service they use is behaving**, not internal vendor speculation.

### 24.1. When vendor status is green while a journey is impacted

~~~text
We are experiencing delays on a subset of <feature> operations
affecting <verified scope>.
Some requests may not complete within expected timeframes.
Our response team is checking processing paths and pending request statuses.
If your action is currently pending, please <approved lookup guidance>
before resubmitting to avoid duplicate operations.
We will share our next update at <time/channel>.
~~~

Never say the vendor has “no issues” or is “confirmed healthy” while customers face impact. Equally, never blame the vendor before causation is verified.

### 24.2. When vendor declares an incident yet internal impact is unobserved

~~~text
A third-party component provider is reporting an incident
within <vendor-published scope>.
Currently, we have observed no impact on <checked journeys/scope>.
Our operations team is monitoring affected paths closely and will update
if conditions change.
~~~

Use “observed no impact” scoped to what you checked—never promise future immunity.

### 24.3. When vendor marks resolved while backlogs persist

~~~text
The provider reports that the underlying component has been restored.
New operations are currently under verification; some earlier requests
remain in processing or reconciliation.
We will provide another update once the status of pending items is confirmed.
~~~

## 25. Tracking mitigation and recovery layer by layer

### 25.1. Mitigated

Impact dropped enough for users to finish most or key journeys. What may remain:

- Degraded/fallback modes;
- Select unrecovered accounts/regions;
- Pending transactions;
- Queue/callback backlogs;
- Quota caps or tail latency;
- Feature limits requiring customer notice.

### 25.2. Recovered

Critical journeys meet defined recovery criteria; data integrity, latency, capacity, and coverage pass checks. Any remaining backlogs need explicit impact scoping and owners rather than hiding behind “recovered.”

### 25.3. Closed

Incident closes once:

- Severity/impact updated and approved;
- User-facing states and communications settled;
- Pending/UNKNOWNs/backlogs resolved or backed by clear owners/plans;
- Temp workarounds have cleanup/expiry decisions;
- Vendor cases/reports linked;
- Timeline, decisions, actions, and postmortem scheduled;
- Emergency privileges and alert suppressions revoked per process.

### 25.4. Recovery checklist

- [ ] Vendor status/source updated for exact component/scope.
- [ ] Client/adapter path latency, timeouts, and 429/5xx stabilized.
- [ ] Timely user SLIs improved with representative samples.
- [ ] Affected accounts/tenants/regions/methods verified.
- [ ] UNKNOWN/pending transactions settled or assigned reconciliation owners.
- [ ] Callbacks, queues, DLQs, settlements, and delivery receipts checked.
- [ ] Zero new duplicates/data mismatches.
- [ ] Telemetry freshness and coverage adequate; missing data never shown as zero.
- [ ] Synthetics and RUM aligned with production scope.
- [ ] Workarounds/fallbacks reviewed, disabled, or kept with owner/expiry.
- [ ] Customers/stakeholders received accurate updates.
- [ ] Vendor case ID, status, follow-up report, and escalation history archived.

## 26. Dependency status tracking YAML sample

This YAML illustrates a **conceptual monitoring record**, not a mandatory vendor schema:

~~~yaml
dependency_status_record:
  version: "example-1.0"
  dependency_id: payment-provider-primary
  service_owner: payments-oncall
  vendor_liaison: vendor-duty

  vendor_source:
    type: status-api
    source_name: provider-status
    product: payment-authorization
    component: authorize-api
    environment: production
    account_alias: "<approved-account-alias>"
    region_scope:
      - region-a
    published_state: OPERATIONAL
    incident_reference: null
    source_updated_at: "2026-12-01T03:07:00Z"
    retrieved_at: "2026-12-01T03:08:12Z"
    retrieval_state: SUCCESS
    freshness_state: FRESH

  internal_observation:
    user_journey: prepaid-checkout
    state: DEGRADED
    timely_valid_completion: "<measured percentage and baseline>"
    p95_p99: "<metric references and window>"
    sample_count: "<count>"
    affected_scope:
      - production
      - region-a
      - prepaid-authorize
    unknown_operations: "<count and age>"
    telemetry_freshness: VERIFIED

  correlation:
    time_window_start: "2026-12-01T03:00:00Z"
    time_window_end: "2026-12-01T03:15:00Z"
    provider_request_map: "<secure evidence reference>"
    internal_trace_map: "<approved evidence reference>"
    clock_source: ntp-synchronized-gateway

  support_case:
    case_id: "<vendor-case-id>"
    priority: "<vendor-priority>"
    state: INVESTIGATING
    support_owner: "<vendor-role/reference>"
    last_update_at: "<timestamp>"
    next_checkpoint_at: "<timestamp>"

  incident:
    incident_id: "<internal-incident-id>"
    severity: "<internal-severity>"
    ic: "<role>"
    next_internal_checkpoint: "<timestamp>"
    facts:
      - "<observed fact with source>"
    hypotheses:
      - "<clearly labeled hypothesis>"
    unknowns:
      - "<question and owner>"

  governance:
    data_classification: "<approved classification>"
    evidence_channel: "<approved secure channel>"
    review_owner: "<role>"
    retention_policy: "<policy reference>"
~~~

States like `OPERATIONAL`/`DEGRADED`/`FRESH` are example labels requiring concrete system definitions. Never put secrets, PII, or live payloads in shared records. Illustrative timestamps do not depict real incidents.

## 27. Rules for automating status ingestion

Automating vendor status ingestion cuts manual work, yet buggy parsers/pollers cause **false green, false red, or stale state**.

### 27.1. Core principles

- Store raw source events/references per retention policy;
- Store source timestamps and retrieval timestamps separately;
- Validate schemas/versions and unknown enums;
- Handle duplicate/out-of-order events;
- Enforce timeouts, retry budgets, and jitter on pollers;
- Never revert status to Operational when polling fails;
- Mark UNKNOWN/STALE when feeds expire or payloads fail parsing;
- Track internal source URLs/IDs per policy without leaking credentials;
- Alert independently on ingestion pipeline failures;
- Maintain a manual lookup fallback when feeds/APIs break.

### 27.2. Unknown enums

If a vendor introduces a new state value, parsers must never default to Operational. Map to **`UNRECOGNIZED`/`UNKNOWN`**, preserve the controlled raw event, and alert the owner to update mappings—this is fail-safe status handling.

### 27.3. Out-of-order updates

A delayed `Monitoring` event can arrive after `Resolved`. Check vendor event IDs/versions/updated timestamps per contract so stale events never overwrite newer states. If ordering guarantees lack, reconcile via latest-state fetches.

### 27.4. Status feeds are inputs, not automatic triggers

Vendor status changes can trigger alerts or draft incidents. Never auto-failover, disable features, shift routing, or notify customers solely off a status label unless governed by approved policies, checks, authority, and stop conditions.

## 28. Runbook workflows for tracking vendor status

### 28.1. When a vendor incident notice arrives

1. Record source, event ID, published time, and retrieved time.
2. Identify component, product, region, account/tenant, and environment.
3. Check the dependency map for internal journeys using that component.
4. Inspect internal SLIs, RUM, synthetics, traces, queues, and business states.
5. Assess impact and open/link an incident if internal thresholds trigger.
6. Assign Vendor Liaison; open a case if account-specific checks are needed.
7. Set checkpoints, updaters, and appropriate messaging.

### 28.2. When user impact appears while vendor status stays green

1. Never downgrade severity solely for green status.
2. Check internal telemetry freshness and sample counts.
3. Narrow down account, endpoint, operation, region, and time window.
4. Inspect local paths ahead of the vendor: pools, DNS, TLS, egress, client SDKs.
5. Gather provider references and ask the vendor to confirm receipt/processing state.
6. Record hypotheses/unknowns without premature causal blame.
7. Run internal mitigations per runbooks and authority.

### 28.3. When vendor transitions to Resolved

1. Record source timestamp and resolved scope.
2. Compare vendor mitigation window against internal metrics.
3. Check user SLIs and business outcomes.
4. Check pending/UNKNOWNs, webhooks, queues, DLQs, and settlements.
5. Monitor across a full SLO stability window.
6. Update internal state: Monitoring, Recovered, or still Degraded per evidence.
7. Close incident per policy once residual work has clear owners/plans.

### 28.4. When status feeds go stale or unavailable

1. Log retrieval failure and last known source update.
2. Mark vendor state UNKNOWN/STALE—never turn green automatically.
3. Check status via an alternate verified channel if needed.
4. Rely on internal signals and support cases to keep evaluating impact.
5. Open a monitoring-pipeline incident if response capability degrades.
6. Assign an owner to restore ingestion with a recheck time.

## 29. Polling/alert policy sample

This YAML merely illustrates how to express policy:

~~~yaml
vendor_status_monitor:
  id: payment-provider-status
  version: "example-1.0"
  owner: reliability-oncall
  source:
    type: vendor-status-api
    component: payment-authorize
    environment: production
    account_alias: "<approved-alias>"

  polling:
    interval: "<contract-approved-interval>"
    timeout: "<bounded-timeout>"
    retry_budget: "<bounded-poll-retries>"
    backoff: exponential
    jitter: full
    respect_rate_limit: true
    use_etag_or_cursor_if_supported: true

  freshness:
    max_source_age: "<policy-threshold>"
    max_retrieval_age: "<policy-threshold>"
    on_stale: UNKNOWN
    on_poll_failure: UNKNOWN
    on_unknown_enum: UNRECOGNIZED

  internal_signals:
    - timely_valid_completion
    - client_p95_p99
    - timeout_429_5xx
    - account_region_scope
    - queue_oldest_age
    - pending_unknown_business_operations
    - telemetry_ingest_freshness

  alert_rules:
    - id: vendor-status-changed
      action: notify_dependency_owner
    - id: user-impact-with-vendor-green
      action: open_internal_investigation
    - id: vendor-feed-stale
      action: alert_monitoring_owner
    - id: business-state-risk
      action: page_data_business_owner

  automation_guardrails:
    status_change_can_open_incident: true
    status_change_can_failover_automatically: false
    status_change_can_close_internal_incident: false
    require_human_review_for_customer_notice: true
~~~

Placeholder values must be filled from contracts, SLOs, capacity, and policies. Never copy illustrative configs verbatim into production.

## 30. Bulletin template when evidence is incomplete

When vendor and internal sources disagree, clarify what is known vs. unconfirmed.

~~~text
STATUS: INVESTIGATING
As of: <timestamp + timezone>

VENDOR SOURCE:
<Provider status currently reports ...>
Source updated at: <timestamp>
Scope stated: <component/region if available>

INTERNAL OBSERVATION:
<We observe ... in journey/account/region>
Measurement window: <start/end>
Sample count: <count>
User impact: <measured impact>

WHAT IS CONFIRMED:
- <fact and source>

WHAT IS NOT YET CONFIRMED:
- <unknown and owner>

CURRENT ACTION:
- <internal mitigation / vendor request>

NEXT UPDATE:
<time + timezone + owner/channel>
~~~

### 30.1. Why this format helps

Readers immediately grasp what the vendor says, what your org sees, where they diverge, and who owns the next step—without inventing root causes or ETAs prematurely.

## 31. Scenario A — Vendor Operational while one merchant account is throttled

### 31.1. Context

Payment status page reports Operational. One production merchant account starts getting 429s and elevated latency while test accounts stay normal. Timely checkout completion falls in prepaid cards; COD stays fine.

### 31.2. Analysis

- Status pages reflect aggregate service health.
- Rate limits apply per merchant/API key/endpoint.
- Test accounts do not represent production merchants.
- 429s must be classified via response headers, `Retry-After`, and contracts.
- Compare logical operations, attempts, and user outcomes.

### 31.3. Actions

1. Verify account alias, endpoint, method, API version, and quota scope.
2. Pull request references for 429s and passing calls in the same window.
3. Ask the vendor to confirm rate-limit scope, quotas, and account events.
4. Curb retries/concurrency per policy; never rotate keys to dodge limits.
5. Track timely completion and UNKNOWN transactions.
6. Conclude scope only once vendor and internal evidence align.

## 32. Scenario B — Vendor reports Major Outage while some journeys work

### 32.1. Context

Vendor declares a Major Outage on a product component. Your system uses two API methods: `authorize` fails in region A, `status query` works, and region B lacks sufficient traffic.

### 32.2. Analysis

Never report “all payments down.” Separate:

- Which operations fail;
- Which operations work;
- Which regions have samples;
- Whether status queries can support reconciliation;
- Which pending transactions need state preservation;
- Whether failover to B meets readiness/capacity and data-safety checks.

### 32.3. Actions

Restrict traffic/operations per runbook, keep status queries running if contracts allow, track accounts/regions and pending states. Communicate that **a subset of payment functions is affected** inside verified scope rather than promising everything else works.

## 33. Scenario C — Vendor Resolved while callback backlog persists

### 33.1. Context

Provider marks the incident Resolved. New `authorize` calls normalize, yet the internal webhook queue still holds 3,000 events with an oldest age of 18 minutes. Some orders stay pending even though the provider approved them.

### 33.2. Analysis

Vendor status tracks component health under their definitions; callback backlogs sit inside your own data pipeline. Check:

- Did the provider emit all events?
- Did the webhook receiver accept and persist them?
- Which event IDs are duplicated/out-of-order?
- Are consumers hitting retries/DLQs?
- Did ledger/order states update?
- Do UNKNOWN operations need status queries?

### 33.3. Actions

Keep the incident open in Monitoring/Recovery; drain backlogs at bounded rates with deduplication and reconciliation. Never ACK/drop events just to empty queues. Close only once user/data states verify cleanly or remaining work holds clear policy owners/plans.

## 34. Scenario D — Stale status feed while the service may be fine

### 34.1. Context

Status API returns 401 due to an expired monitor token; the public status page remains reachable. Internal dashboards flip every component to Unknown. Synthetics and user SLIs show zero impact.

### 34.2. Actions

1. Record polling failure as a monitoring ingestion/auth issue.
2. Never infer a provider outage from a status API 401.
3. Check credential rotation and permissions per secret-management procedures.
4. Use public status/support updates as a limited interim reference.
5. Keep monitoring internal SLIs and synthetics.
6. Restore polling, confirm freshness, and log the telemetry gap.

This may be a **monitoring incident** impairing visibility, not automatically a service outage.

## 35. Scenario E — Red vendor status in a region with zero live traffic

### 35.1. Context

Vendor reports degradation in region B. Consumer currently sends production traffic only to region A; region B is standby with no recent synthetic probes.

### 35.2. Actions

- Record vendor scope and verify dependency maps;
- Assess whether failover paths rely on component B;
- Check readiness/capacity and run approved safe probes;
- Never conclude “no impact” without testing the backup path;
- Never shift traffic into a region reporting degradation;
- Update contingency risks for the IC and owners.

Zero current traffic only confirms no user impact observed yet—it never proves standby paths are safe.

## 36. Postmortem on status tracking quality

Postmortems should ask:

- Were status pages/feeds fetched and timestamped cleanly?
- Did anyone mistake vendor state for internal service health?
- Were product/account/region/endpoint scopes accurate?
- Were freshness/coverage and sample counts visible?
- Did RUM/synthetics/business telemetry fill blind spots?
- Did dashboards distinguish zero from missing data?
- Did stale-feed and business-impact alerts work?
- Were interim vendor updates misread as final RCA or recovery?
- Did incident timelines track vendor transitions alongside internal impact?
- Were vendor cases, request references, and reports linked?
- Were customer updates premature or overly delayed?
- Did any automation failover or close incidents off vendor status alone?

### 36.1. Verifiable action items

| Action | Owner | Acceptance criteria |
| --- | --- | --- |
| Add freshness age per vendor status source | Observability owner | Stale feeds flip to UNKNOWN, never green |
| Build paired vendor vs. user SLI dashboard | SRE/service owner | Tabletop reads scope, source time, and business impact cleanly |
| Add cohort segmentation | Product analytics owner | Catches partial region/account issues in tests |
| Auto-link provider refs to operations/traces | Integration owner | Drill traces request samples in both directions |
| Standardize recovery checklist | Incident management owner | Drills vendor Resolved with lingering backlogs |
| Audit support/status contacts | Vendor manager | Primary/alternate routes verified |

Actions must carry owners, due dates, completion evidence, and retests—never “check status pages more often.”

## 37. Competency acceptance checklist for vendor status monitoring

- [ ] Distinguished vendor component status, support case state, technical paths, and business/user states.
- [ ] Understood limits of public status pages, private account status, status APIs, support updates, and maintenance notices.
- [ ] Pinpointed exact product, component, endpoint/method, API version, account, tenant, region/POP, environment, and operation type.
- [ ] Recorded source event time, published/updated time, retrieved time, observed time, and timezones.
- [ ] Tracked separate freshness ages for vendor feeds and internal telemetry.
- [ ] Separated zero errors from no data/missing samples.
- [ ] Reported p50/p95/p99, sample counts, aggregation windows, cohorts, and limitations.
- [ ] Never added hop percentiles or averaged regional percentiles to infer journeys.
- [ ] Measured availability, latency, timely completion, correctness, completeness, capacity, and freshness.
- [ ] Paired RUM, synthetics, and business telemetry with clear scopes/limits.
- [ ] Enforced rates/deadlines/budgets on synthetic probes with zero unintended side effects.
- [ ] Joined business operation → attempt → trace/span → provider reference → final business state.
- [ ] Never confused internal trace IDs with provider request IDs or support case IDs.
- [ ] Cross-checked vendor status against account/endpoint/region-specific internal observations.
- [ ] Kept facts/hypotheses/unknowns separate; never inferred root cause from status labels.
- [ ] Dashboards show vendor state and internal impact side by side without collapsing into one score.
- [ ] Alerts include scope, samples, freshness, owners, runbooks, and concrete actions.
- [ ] Pollers/feeds obey rate limits, backoff, event dedup, schema versioning, and out-of-order updates.
- [ ] Failed/stale/unknown-enum status feeds never auto-default components to Operational.
- [ ] Vendor status transitions never auto-failover or close internal incidents without approved policies.
- [ ] Incident timelines log vendor transitions and internal impact independently.
- [ ] Maintained update cadences and owners across Vendor Liaison, IC, Technical Lead, Data Owner, and Communications.
- [ ] Verified vendor mitigations via user SLIs, data integrity, callbacks/queues, and coverage.
- [ ] Separated vendor mitigated, consumer recovered, support case resolved, and internal incident closed.
- [ ] Handoffs capture source timestamps, status scope, case IDs, evidence, unknowns, next checkpoints, and owners.
- [ ] Blameless postmortems track owned, dated, evidenced, retested actions.

**Key takeaway:** Vendor status tells you what the provider reports for the scope they monitor. Internal status tells you what your request paths and users experience. Keep both side by side, verify **scope, timestamps, freshness, samples, and business outcomes**, and link them via request references and timelines. Green status pages do not erase measured user impact; red status pages do not automatically prove every user is affected. Declare recovery only when **journeys finish on time, data is consistent, backlogs are cleared or owned, and telemetry is trustworthy**.

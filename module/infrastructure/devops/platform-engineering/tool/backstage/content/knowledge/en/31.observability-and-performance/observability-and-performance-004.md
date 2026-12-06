# Tracking Catalog Load Time, Page Render, and Task Completion

> **Chapter:** Observability and Performance  
> **Module:** DEVOPS_BACKSTAGE — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. Hands-on practice with plugin development, DevOps tool integration, identity management, and secure portal deployment.

## Objectives

A Developer Portal is only useful when developers can open pages, find the data they need, and complete self-service tasks within an acceptable time. Counting requests or entities alone does not tell you whether users are waiting on the catalog to load, experiencing page render bottlenecks, or seeing a Scaffolder task stall at an external step.

This lesson establishes observability for Backstage's three core journeys:

1. **Loading the Software Catalog:** time to query and display lists/entities, freshness status, and backend entity processing.
2. **Rendering pages:** time from navigation until the UI is actually usable, including frontend assets, APIs, and plugins.
3. **Completing tasks:** time from request submission until automation and external outcomes are verified.

Upon completion, learners will be able to:
- Define SLIs/SLOs for catalog load, page render, and task completion.
- Distinguish browser performance, backend latency, catalog processing, and Scaffolder execution.
- Design correlated events, metrics, and traces end-to-end across journeys.
- Measure p50/p90/p95, error rate, completion rate, freshness, and queue time.
- Build dashboards that isolate bottlenecks across frontend, backend, database, or external providers.
- Configure alerts based on user impact and error budgets.
- Test performance with synthetic monitoring, load testing, and production telemetry.
- Optimize performance while preserving ownership, permissions, security, and data quality.
- Avoid cardinality explosions and collecting unnecessary personal data.

## 1. Observing by Developer Journey

A journey typically traverses multiple components:

```mermaid
flowchart LR
    U[Developer browser] --> F[Backstage frontend]
    F --> API[Backstage backend APIs]
    API --> C[Catalog service]
    API --> S[Scaffolder service]
    API --> P[Plugin integrations]
    C --> DB[(PostgreSQL)]
    C --> G[Git / Entity providers]
    S --> W[Scaffolder workers]
    W --> R[Git provider]
    W --> CI[CI/CD]
    F --> D[TechDocs]
    API --> O[Logs / Metrics / Traces]
    F --> O
```

When a developer reports "Catalog loads slowly", the root cause may lie in:
- The browser downloading a large JavaScript bundle.
- The frontend rendering too many entities at once.
- Slow Catalog API queries.
- Exhausted database connection pool.
- Backlogged Catalog refresh or entity processing.
- Secondary plugins calling slow upstreams.
- High network latency between the browser and portal.

When a developer reports "Creating a service takes too long", a Scaffolder task may run for only a few minutes while waiting on workers, Git providers, approvals, or CI runners. Therefore, you cannot measure only the processing time of a single API request.

### 1.1. Three Timings to Measure Separately

| Journey | Start | End | Key metrics |
|---|---|---|---|
| Catalog load | User opens catalog/list/entity page | Required data is displayed and usable | Page-to-usable, API latency, render time |
| Page render | Navigation starts | Page reaches usable condition | LCP, INP, CLS, route transition |
| Task completion | User submits task | Outcome is verified | End-to-end duration, queue time, step duration, completion rate |

Each journey has multiple measurement layers. For example, a Catalog page may render quickly while displaying stale data because a provider refresh failed. A dashboard tracking only page latency will miss freshness issues.

### 1.2. Separating User Experience from System Health

- **User-facing SLI:** how long users wait to view a page or complete a task.
- **Service SLI:** API latency, error rate, queue depth, DB saturation.
- **Data SLI:** catalog freshness, entity processing errors, owner resolution.
- **Outcome SLI:** task completion, first-pass success, verified output.

These groups are related but not interchangeable. Backend APIs may return 200 quickly while the frontend remains slow due to rendering or JavaScript. The Scaffolder API may accept a task quickly while the task sits in the queue for too long.

## 2. Defining SLIs and SLOs

### 2.1. Service Level Indicator

An SLI is a quantitative measure of a service attribute. Before choosing dashboards, explicitly specify:
- Measurement subject: page, API, catalog refresh, or task.
- Start/end events.
- Population/denominator.
- Which request/task types are included.
- How retries, cancellations, and missing events are handled.
- Percentile or threshold.
- Data source and completeness.

Example SLIs:
- Percentage of Catalog pages usable within 2 seconds.
- p95 latency of the Catalog entity API.
- Percentage of entities with a successful refresh within the freshness window.
- Percentage of Scaffolder tasks completing successfully.
- p90 duration from submit to verified outcome.

### 2.2. Sample SLOs

The following targets are illustrative only for a medium-sized staging/production portal. Establish an actual baseline and agree with internal users before adopting them.

| SLI | Illustrative SLO | Window |
|---|---|---|
| Catalog list usable | 95% within 2.5 seconds | 28 days |
| Catalog entity API | 95% under 500 ms, 99% under 1.5 seconds | 28 days |
| Route/page usable | 95% within 3 seconds on supported device cohorts | 28 days |
| Catalog freshness | 99% of source entities refreshed within 30 minutes | 28 days |
| Scaffolder task completion | 95% of valid tasks completed within 10 minutes, excluding explicitly declared approvals | 28 days |
| Task success | 98% of eligible tasks do not fail due to platform errors | 28 days |

Do not copy these thresholds into production commitments without a baseline. A service-creation task with a CI pipeline naturally takes longer than a task that only registers a Component. SLOs must be defined per task type and complexity.

### 2.3. Error Budgets

If an availability/performance SLO is 99.5% over a window, the remaining allowance is the error budget. For latency SLOs, only requests exceeding the threshold consume budget per your chosen definition.

Use error budgets to:
- Decide when to prioritize reliability over adding features.
- Gate rollouts during performance regressions.
- Track the impact of plugin/template changes.
- Prevent SLOs from becoming reporting-only dashboards.

Do not apply a single SLO across all flows. Catalog browsing and service creation have different impacts.

## 3. Measuring Software Catalog Load Time

### 3.1. Catalog Load Has Multiple Milestones

For the Catalog list page:
1. Route navigation starts.
2. Frontend bundle/components are ready.
3. Catalog API request starts.
4. API response completes.
5. Frontend parses/normalizes data.
6. List renders.
7. Filters/search/sort are interactive.

For the Component detail page, measure separately:
- Core entity metadata.
- Relations/owner lookup.
- Dependency graph.
- Plugin cards/tabs.
- TechDocs link/content if loaded.
- Additional requests from integrations.

A page can display its header quickly while waiting a long time on a plugin tab. Define "usable" based on the actual actions users need, not just when the browser receives the first response.

### 3.2. Catalog SLIs

| Metric | Meaning | Layer |
|---|---|---|
| catalog.page.usable.duration | From navigation to usable list/entity | Browser |
| catalog.api.duration | Catalog API duration | Backend |
| catalog.api.error_rate | Error request ratio | Backend |
| catalog.entities.visible | Number of entities rendered in view | Browser/UI |
| catalog.query.result_count | Number of entities returned by API | Backend |
| catalog.refresh.duration | Duration of a refresh cycle | Backend/provider |
| catalog.refresh.last_success_age | Age of last successful refresh | Backend |
| catalog.processing.error_count | Entity processing errors | Backend |
| catalog.owner.unresolved_ratio | Ratio of unresolved owner references | Data quality |

These names are suggested metric names for organizational instrumentation, not guaranteed built-in metric names across all Backstage releases. Inspect your active plugin/version and instrument manually where needed.

### 3.3. API Latency and Pagination

Catalog queries can return many entities. Check:
- Are pagination/limits reasonable?
- Is the frontend requesting the entire catalog even though only one page is displayed?
- Are filters using supported query parameters properly?
- Does sorting make the query expensive?
- Are relations loaded repeatedly for each entity?
- Do plugin cards trigger N+1 API calls?
- Do database query plans have appropriate indexes?

Do not increase page size just to reduce request counts if doing so bloats responses and slows browser rendering. Measure total page-to-usable rather than counting requests alone.

### 3.4. Catalog Freshness and Processing

The Catalog typically ingests data from static locations, Git providers, or entity providers, then processes entities and relations. Refresh cycles can run asynchronously.

Monitor:
- Refresh schedules and refresh completions.
- Provider fetch duration/errors.
- Entity processing duration/errors.
- Number of pending/failed entities.
- Age of the most recent successful refresh.
- Number of stale entities or entities with unreachable sources.
- Owner/Group reference resolution.
- Percentage of entities valid per schema/policy.

Distinguish:
- **Catalog page latency:** how long it takes users to view data.
- **Catalog freshness:** how recent the data is.
- **Catalog processing latency:** how long it takes from when a provider detects a source change until the entity is usable.

APIs can be fast while freshness is poor. Conversely, data can be fresh while page rendering is slow. Build separate dashboards for all three.

### 3.5. Catalog Load Breakdown Example

Suppose p95 page-to-usable is 4.2 seconds:

| Component | p95 |
|---|---:|
| Browser navigation and app shell load | 1.1 seconds |
| Catalog API | 0.8 seconds |
| Client-side entity/relations processing | 0.5 seconds |
| List and filter rendering | 1.0 seconds |
| Plugin cards and secondary requests | 0.8 seconds |
| **Total** | **4.2 seconds** |

In this example, reducing API latency from 0.8 to 0.6 seconds yields only a minor gain. You need browser profiling to find render bottlenecks and check whether plugin cards load sequentially.

## 4. Measuring Page Render Time

### 4.1. Browser Performance Metrics

Use standard web performance metrics:

- **LCP (Largest Contentful Paint):** when the largest content element becomes visible.
- **INP (Interaction to Next Paint):** responsiveness latency for user interactions.
- **CLS (Cumulative Layout Shift):** amount of unexpected layout shifting.
- **TTFB (Time to First Byte):** time until the first byte arrives from the server.
- **FCP (First Contentful Paint):** when the first content appears.
- **Navigation/route duration:** duration of route transitions inside the SPA.

LCP, INP, and CLS describe different facets of experience. A page with good LCP can still suffer poor INP when filtering a large list.

### 4.2. Full Page Load vs. SPA Route Transition

Backstage is a web application with client-side navigation. Navigating from a fresh URL differs from switching routes inside an SPA:
- Full navigation has browser navigation timing.
- SPA route transitions require dedicated instrumentation at router/route boundaries.
- A component may render before API data arrives.
- A plugin tab may lazy-load when opened by the user.

Do not use the `window.load` event as the sole proxy for "page usable". That event may wait for non-essential assets or fire before critical data is displayed.

### 4.3. Defining Route Usable

Example for Catalog list:
- Route has resolved.
- Loading state has completed.
- List or empty state has rendered.
- Search/filter is interactive.
- No fatal frontend errors occurred.

For Component detail:
- Entity identity and core metadata are displayed.
- Owner link is resolved or shows a clear error state.
- Default tab content is usable.
- Non-essential plugins can load afterward.

Record a performance mark once the usable condition is met. Do not wait for every auxiliary plugin to finish if users can already work.

### 4.4. Sample Browser Instrumentation

Pseudocode example using the Performance API; attach it to the appropriate route/component lifecycle of your Backstage app version:

```javascript
const routeStartedAt = performance.now();

// Call when critical data has arrived and primary content has rendered.
function markCatalogUsable() {
  const duration = performance.now() - routeStartedAt;

  performance.measure("backstage.catalog.page.usable", {
    start: routeStartedAt,
    duration,
  });

  reportPerformance({
    name: "catalog.page.usable",
    durationMs: duration,
    route: "catalog",
  });
}
```

This is an illustrative example, not a built-in Backstage API. In production code, avoid emitting duplicate events when components re-render; use lifecycle/route state to mark once per navigation.

### 4.5. Resource Timing and Bundle Analysis

Monitor:
- JS/CSS bundle sizes and chunk loading.
- Font/image loading.
- API request waterfalls.
- Cache hit/miss rates.
- Main-thread long tasks.
- Memory growth across repeated route transitions.
- React re-renders and component counts during profiling.
- Plugin lazy-loading behavior.

Optimization techniques:
- Code splitting for plugins/tabs not needed on the initial route.
- Avoid rendering all entities simultaneously.
- Pagination/virtualization for large lists.
- Trim unnecessary frontend dependencies.
- Cache static assets with content hashes.
- Avoid duplicate API calls on component re-renders.
- Render skeletons/partial content so users can begin earlier.

Never optimize by removing ownership, permissions, or relationship data required by users.

## 5. Measuring Scaffolder Task Completion Time

### 5.1. Task Duration Is Not Just API Duration

When a developer submits a Software Template, the frontend may receive a task ID very quickly. Afterward, the task is queued and executes steps:
- Fetch skeleton.
- Render template values.
- Publish repository.
- Register catalog entity.
- Trigger CI/CD.
- Wait for pipeline.
- Build/publish TechDocs.

The submit API may take only 200 ms while the end-to-end task takes 8 minutes. Measure the full task lifecycle rather than only the task-creation endpoint.

### 5.2. Task Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Queued
    Queued --> Running
    Running --> WaitingExternal
    WaitingExternal --> Running
    Running --> Completed
    Running --> Failed
    Submitted --> Cancelled
    Queued --> Cancelled
    Running --> Cancelled
    Completed --> OutcomeVerified
```

States to distinguish:
- Submitted: user sends the request.
- Queued: task waits for a worker or concurrency slot.
- Running: backend is executing.
- WaitingExternal: waiting on Git provider, approval, or CI.
- Completed: Scaffolder steps finish.
- Failed/Cancelled: task ends unsuccessfully or is cancelled.
- OutcomeVerified: external outcome meets defined criteria.

Not every Backstage version or task store natively includes `WaitingExternal` or `OutcomeVerified` states. Dedicated events may be needed in your instrumentation layer. Map states from real data rather than faking labels onto built-in statuses.

### 5.3. Task SLIs

Measure:
- Submit API latency.
- Submit-to-queue duration.
- Queue wait duration.
- Worker execution duration.
- Per-step duration.
- External provider wait duration.
- Total elapsed time.
- Success/failure/cancel rate.
- Retry count.
- Outcome verification duration.

Formulas:

\[
T_{task} = t_{outcome\_verified} - t_{submitted}
\]

\[
T_{queue} = t_{started} - t_{queued}
\]

\[
T_{execution} = \sum_i (t_{step\_end_i} - t_{step\_start_i})
\]

If no outcome verification event exists, report Scaffolder execution time separately. Do not rename it to service-ready duration.

### 5.4. Task Breakdown Example

A `create-service` task taking 7 minutes 40 seconds:

| Phase | Duration |
|---|---:|
| Submit API | 0.2 seconds |
| Queue wait | 1 minute 30 seconds |
| Fetch/render skeleton | 20 seconds |
| Publish Git repository | 35 seconds |
| Catalog registration/processing | 45 seconds |
| CI queue + first build | 3 minutes 40 seconds |
| Outcome verification | 10 seconds |
| **Approximate total** | **7 minutes 40 seconds** |

The largest bottleneck is the CI queue + build, not the Scaffolder API. Looking only at request latency could lead the platform team to conclude tasks are fast while developers wait nearly 8 minutes.

### 5.5. Task Outcomes

Define per task type. Example for `create-service`:
- Repository exists and the default branch has content.
- `catalog-info.yaml` parses cleanly.
- Component is registered.
- Owner reference resolves.
- Initial pipeline meets chosen criteria.
- TechDocs is readable if part of the contract.

Task completion and verified outcome can be two distinct timestamps. If a pipeline triggers asynchronously after Scaffolder finishes, record the outcome when CI confirms.

## 6. Telemetry Design: Metrics, Logs, and Traces

### 6.1. Three Complementary Signals

| Signal | Question answered | Example |
|---|---|---|
| Metrics | How often does the issue occur and how long does it last? | p95 API latency, task failure rate |
| Logs | What happened in a specific execution? | Provider timeout, invalid entity |
| Traces | Where was time spent across a request/task? | Backend → database → Git provider |

Use metrics for dashboards/alerts, logs for detailed investigation, and traces to break down latency across services. Do not try to cram every piece of information into metric labels.

### 6.2. Metric Naming

Name consistently and include units:
- `backstage_catalog_api_duration_seconds` — histogram.
- `backstage_catalog_refresh_duration_seconds` — histogram.
- `backstage_catalog_refresh_total` — counter by outcome.
- `backstage_catalog_entities_processed_total` — counter by result.
- `backstage_page_usable_duration_seconds` — histogram from browser telemetry.
- `backstage_frontend_web_vital` — histogram or separate metrics per vital.
- `backstage_scaffolder_task_duration_seconds` — histogram.
- `backstage_scaffolder_task_total` — counter by task type/outcome.
- `backstage_scaffolder_queue_wait_seconds` — histogram.
- `backstage_plugin_request_duration_seconds` — histogram by plugin/upstream.

These follow a suggested convention. Before adopting them, inspect your current metric namespace to avoid collisions and ensure consistent units.

### 6.3. Cardinality

Do not use values that can be nearly unique per request/task as metric labels:
- User ID/email.
- Task ID.
- Full repository URL.
- Entity name if the catalog has tens of thousands of entities.
- Trace ID.
- Raw error message.

Use labels with bounded value sets:
- `task_type`: create_service, register_component, publish_docs.
- `outcome`: success, failure, cancelled.
- `stage`: queue, fetch, publish, register, verify.
- `environment`: staging, production.
- `plugin`: kubernetes, github, techdocs.
- `status_class`: 2xx, 4xx, 5xx.

Detailed IDs belong in logs/traces with appropriate retention and access control, not as labels on every time series.

### 6.4. Trace Context and Correlation

One journey can spawn multiple requests and background jobs. Record correlation attributes:
- Browser navigation/session trace where privacy policy permits.
- Backend request trace ID.
- Catalog refresh/provider run ID.
- Scaffolder task ID.
- Step ID.
- Git provider request ID if returned.
- CI pipeline run ID.
- TechDocs build ID.
- Release ID.

Not every external provider forwards W3C trace context. When trace context cannot propagate, store correlation mappings in structured logs or an event store.

### 6.5. Structured Logs

Example log containing no PII/secrets:

```json
{
  "timestamp": "2026-12-01T04:15:00Z",
  "level": "info",
  "event": "scaffolder.step.completed",
  "environment": "staging",
  "task_id": "task-7f31",
  "task_type": "create_service",
  "step_id": "publish",
  "duration_ms": 842,
  "outcome": "success",
  "release_id": "portal-2026.12.0",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

The task ID and trace ID shown here are sample data. If IDs can be linked to users, apply appropriate access control, retention, and pseudonymization.

## 7. Instrumentation Across Backstage Layers

### 7.1. Frontend

Record:
- Route navigation start/end.
- Page usable duration.
- Web Vitals.
- API request duration/errors.
- JavaScript exceptions.
- Long tasks/interaction delays if collected.
- Plugin panel load duration.

Send events through an authenticated/rate-limited telemetry endpoint. Sampling can be applied to RUM; critical errors should be retained at a higher rate. Never send form inputs, access tokens, or query strings containing sensitive data.

### 7.2. Backend

Monitor RED:
- Rate: request rate by route/API group.
- Errors: 4xx/5xx and exception rates.
- Duration: latency distribution.

Also monitor:
- CPU/memory.
- Node.js event loop delay.
- Heap/GC pressure.
- Database connection pool usage.
- Query duration and timeouts.
- Worker/queue depth.
- External request latency.
- Retries/backoff.
- Process restarts.

Do not alert on all 4xx responses if they represent expected validation or authorization errors. Distinguish client errors, platform errors, and dependency failures.

### 7.3. Catalog

Monitor:
- Provider fetch duration and failures.
- Refresh cycle duration.
- Entity processing duration.
- Entity count by kind as an inventory metric.
- Processing error count.
- Stale entity count.
- Owner resolution failures.
- Relation processing.
- Catalog API latency/errors.
- Database read/write latency.

Entity count provides load context, not a primary SLO. If entity count doubles, check whether query latency and frontend rendering grow proportionally.

### 7.4. Scaffolder

Monitor:
- Task submissions.
- Queue depth/oldest queued age.
- Tasks started/completed/failed/cancelled.
- Step duration and retries.
- Action/provider latency.
- Worker concurrency.
- Task outcome verification.
- Manual intervention if an event is defined for it.

Task type and step name labels should come from an allowlist. Never use user-entered strings as labels.

### 7.5. Plugin Integrations

Each plugin needs:
- Upstream request rate/error/duration.
- Timeout and retry counts.
- Cache hit ratio if caching is used.
- Credential/auth failures.
- Rate-limit responses.
- Dependency availability.
- UI panel load time.

A slow upstream plugin should not slow down the entire page when its content is non-essential. Use lazy loading, timeouts, circuit breakers, or graceful degradation as appropriate.

## 8. Dashboards for the Three Journeys

### 8.1. Catalog Dashboard

Suggested panels:
- Catalog list page-to-usable p50/p90/p95.
- Catalog API p50/p95/p99.
- API error rate.
- Result count/page size.
- Provider refresh duration.
- Age of last successful refresh.
- Entity processing errors.
- Owner unresolved ratio.
- Database pool/latency.

### 8.2. Page Performance Dashboard

- LCP/INP/CLS by route and device cohort.
- SPA route transition p50/p90.
- Page usable duration.
- JS error rate.
- Long task count.
- Bundle/resource load time.
- API waterfall/slow endpoints.
- Plugin panel load duration.
- Browser/device/network cohort sample counts.

### 8.3. Scaffolder Dashboard

- Task submissions/completions/failures/cancellations.
- End-to-end task duration by task type.
- Queue wait p50/p90.
- Per-step duration.
- Oldest queued task.
- External provider latency.
- First-pass success.
- Outcome verification rate.
- Overdue/unresolved task count.

### 8.4. Drill-Down Capabilities

Every dashboard should support drill-down by:
- Environment.
- Release version.
- Route/API group.
- Task type/template version.
- Plugin/upstream.
- Region/cluster where relevant.
- Time range.

Expose detailed IDs only to authorized viewers. Use aggregate dashboards for broader audiences and access-controlled logs/traces for investigation.

## 9. User-Impact Alerting

### 9.1. Alerts Must Be Actionable

A good alert answers:
- Which journey is impacted?
- How severe is the impact?
- When did it start?
- Were there recent release/config changes?
- What should the responder do?
- Which dashboard/runbook applies?

Example alerts:
- Catalog list p95 exceeds SLO for 10 minutes with sufficient sample volume.
- Catalog refresh fails consecutively and freshness exceeds threshold.
- Scaffolder queue oldest age exceeds 5 minutes.
- Task failure rate doubles over baseline and exceeds minimum sample count.
- LCP p75 increases after a new release.
- Plugin upstream timeouts exceed threshold while portal core remains healthy.

Thresholds are illustrative. Alerts must avoid noisy notifications caused by tiny sample sizes or low traffic.

### 9.2. Multi-Window Burn Rate

For SLOs with error budgets, use burn-rate alerts:
- A short window to catch severe incidents quickly.
- A long window to catch sustained degradation.
- Minimum sample/traffic conditions.
- Clear severity and owner.

Do not apply a single latency threshold across all routes. Catalog list, Component detail, and admin pages have different load profiles.

### 9.3. Distinguishing Alerts from Dashboards

Dashboards are for trend analysis. Alerts are for conditions requiring action. Do not create an alert for every metric simply because it can be measured. An alert without an owner or runbook typically creates noise.

## 10. Diagnosing Bottlenecks

### 10.1. Slow Catalog Page

Start from a trace or waterfall:
1. Inspect browser navigation and LCP.
2. Check bundle download/parse and long tasks.
3. Identify slow API requests.
4. Open backend traces to inspect DB/provider/plugin spans.
5. Check payload size and pagination.
6. Compare the same route against the previous release.
7. Determine whether the issue affects all users or only a specific cohort.

### 10.2. Poor Catalog Freshness Despite Fast Pages

Check:
- Provider schedule.
- Git API rate limits.
- Provider fetch errors.
- Entity processor exceptions.
- Database write contention.
- Refresh concurrency.
- Unreachable source locations.
- Retries/backoff and oldest pending refresh.

Do not immediately increase refresh frequency if upstream is rate-limited; that can worsen the issue.

### 10.3. Slow Page Render Despite Fast APIs

Check:
- Bundle size.
- Main-thread blocking.
- React re-renders.
- Oversized component trees.
- Rendering all entities without pagination.
- Multiple plugin panels initializing simultaneously.
- Blocking images/fonts/resources.
- Browser memory and device class.

Use a browser profiler and RUM to locate the actual bottleneck instead of simply scaling backend replicas.

### 10.4. Slow Scaffolder Tasks

Break down:
- High queue wait: insufficient workers/concurrency or provider limits.
- High fetch step: source repository/network.
- High publish step: Git provider latency/rate limits.
- High catalog register: entity ingestion/processing.
- High CI step: runner queue or build.
- High TechDocs step: builder/publisher.
- High retries: transient errors or idempotency issues.

Optimize the largest stage first. Do not raise concurrency indefinitely if the Git provider, CI runner, or database is the bottleneck.

## 11. PromQL Examples and Analytical Queries

The metrics below use proposed names. Implement matching instrumentation or map them to your system's actual metrics.

### 11.1. p95 Catalog API Latency

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(backstage_catalog_api_duration_seconds_bucket[5m])
  )
)
```

Use a bounded `route` label such as `entity_list`/`entity_by_ref`. Never use entity names or full URLs as labels.

### 11.2. Catalog API Error Ratio

```promql
sum(rate(backstage_catalog_api_requests_total{outcome="error"}[5m]))
/
sum(rate(backstage_catalog_api_requests_total[5m]))
```

When traffic is 0, the query may return no series. Dashboards must display "no data" distinctly rather than interpreting it as a 0 error rate.

### 11.3. Scaffolder Task p90

```promql
histogram_quantile(
  0.90,
  sum by (le, task_type) (
    rate(backstage_scaffolder_task_duration_seconds_bucket[15m])
  )
)
```

The duration metric must have a clear definition: execution duration or submit-to-verified-outcome. Use separate names/metrics if both are tracked.

### 11.4. Queue Depth and Oldest Age

Queue depth is the number of waiting tasks. Oldest age shows how long the oldest task has been waiting. The two complement each other:
- High depth for a few seconds can be normal during bursts.
- Continuously rising oldest age indicates an unprocessed backlog.

### 11.5. Catalog Freshness

You can export a gauge for the timestamp of the last successful refresh and compute its age:

```promql
time() - backstage_catalog_last_success_timestamp_seconds
```

The timestamp metric must only update when a refresh succeeds. Never update it when a refresh merely starts or when it fails.

## 12. Performance Testing

### 12.1. Baseline

Before optimizing:
- Select representative routes.
- Select catalog size and entity mix.
- Record browser/device/network profiles.
- Record backend replicas/resources.
- Record database size/connection pool.
- Record enabled plugin integrations.
- Measure p50/p90/p95 and error rate.
- Save the release/config revision.

Do not compare two test runs if one has 1,000 entities and the other has 100,000 entities without accounting for the difference.

### 12.2. Synthetic Checks

Build periodic journeys:
- Open Catalog list.
- Search for a known Component.
- Open Component detail.
- Open TechDocs.
- Run a safe sandbox task if policy allows.
- Verify outcome and clean up test resources.

Synthetic checks must use test accounts, synthetic data, and create no production side effects. Separate synthetic traffic from user traffic in metrics.

### 12.3. Load Testing

Scenarios:
- Concurrent users browsing the Catalog.
- Searching/filtering large entity sets.
- Opening Component details with many relations/plugin panels.
- Catalog refresh running concurrently with user traffic.
- Multiple Scaffolder tasks submitted simultaneously.
- Git provider rate limiting.
- Growing CI runner queues.
- Database connection pool near limits.

Measure:
- Latency distributions.
- Error rates.
- Queue depth.
- CPU/memory/event loop.
- DB pool and query latency.
- External dependency latency.
- Frontend Web Vitals.

Do not test only the happy path. Inject controlled dependency delays to verify whether the portal degrades gracefully.

### 12.4. Performance Budgets

Set budgets by route/task:
- Maximum bundle size.
- LCP/INP targets.
- Catalog API p95.
- Page-to-usable p95.
- Task queue wait p90.
- End-to-end completion p90.
- Error rate.
- Freshness lag.

Every budget needs an owner and an escalation process when exceeded. Budgets must never pressure teams into bypassing security or quality gates for speed.

## 13. Performance Optimization by Root Cause

### 13.1. Frontend

- Lazy-load non-essential plugin panels.
- Code-split by route.
- Paginate/virtualize long lists.
- Reduce unnecessary re-renders.
- Cache static assets with content hashes.
- Avoid duplicate API calls.
- Keep empty/loading/error states clear.
- Render primary content first and secondary content afterward.

### 13.2. Catalog and Backend

- Optimize queries/filters/pagination.
- Inspect DB query plans and indexes.
- Trim unnecessary payloads and relations.
- Tune provider refresh concurrency in a controlled manner.
- Track processor failures and retries.
- Cache safe read data with invalidation.
- Reduce N+1 calls between entities and plugin data.
- Set timeouts on external integrations.

### 13.3. Scaffolder

- Eliminate unnecessary sequential steps.
- Cache skeletons/dependencies when safe.
- Set worker concurrency according to provider capacity.
- Use backoff retries and idempotency.
- Run CI/TechDocs asynchronously when the task contract allows.
- Display progress and currently waiting steps.
- Never mark task outcome as successful before completion criteria are verified.

### 13.4. Plugin Integrations

- Lazy-load panels.
- Set per-upstream timeouts.
- Apply circuit breakers/graceful degradation.
- Cache read-only data with appropriate TTLs.
- Cap retries to prevent retry storms.
- Display stale/unavailable states clearly.
- Never allow auxiliary plugins to block Catalog core.

## 14. Security, Privacy, and Telemetry Reliability

Telemetry is also data that must be protected:
- Never send access tokens, cookies, Authorization headers, or secrets.
- Avoid capturing form contents and free-form inputs.
- Never put emails/user IDs into metric labels.
- Pseudonymize actors if task analytics require actor dimensions.
- Restrict access to traces/logs containing correlation IDs.
- Set retention according to purpose and regulations.
- Protect RUM ingestion endpoints from abuse.
- Enforce payload, rate, and schema limits.
- Scrub query strings or URL paths containing sensitive data.
- Audit analytics data exports.

Never log full Scaffolder request bodies. Template inputs can contain repository names, project details, or internal data.

### 14.1. Sampling

- Aggregate metrics are generally collected continuously.
- Traces can be sampled via head/tail policies.
- Error traces and slow traces may need higher retention rates.
- RUM can sample by cohort, but sample counts should be displayed.
- Synthetic events must be tagged separately.

Sampling must not completely drop rare but critical failures. Define policies and verify against bias.

### 14.2. Data Quality

Check for:
- Missing start/end events.
- Duplicate events.
- Out-of-order events.
- Clock skew.
- Histogram bucket/unit mismatches.
- Missing labels.
- Low sample sizes.
- Telemetry pipeline lag.
- Dashboard no-data handling.

Missing telemetry does not mean pages are fast or tasks succeeded. Dashboards must distinguish zero, no data, and query errors.

## 15. Slowness Remediation Runbooks

### 15.1. Catalog Page Latency Spike

1. Identify affected route, cohort, release, and start time.
2. Check LCP/page-to-usable.
3. Identify the slowest API or plugin panel.
4. Open backend traces and inspect DB/providers.
5. Check payload size and entity count.
6. Compare against the previous release/config.
7. If caused by a release regression, pause rollout or roll back per compatibility policy.
8. Record evidence and update owners.

### 15.2. Catalog Freshness Exceeding Threshold

1. Check last successful refresh.
2. Inspect provider errors and rate limits.
3. Check entity processing failures.
4. Check database saturation.
5. Identify failing sources/locations.
6. Adjust concurrency/backoff if appropriate.
7. Re-run refresh in a controlled way.
8. Verify entities and owner references after refresh.

### 15.3. Scaffolder Queue Backlog

1. Check queue depth and oldest queued age.
2. Check worker availability/concurrency.
3. Identify task types/steps occupying workers.
4. Check Git provider/CI rate limits.
5. Pause failing templates or actions if causing retry storms.
6. Scale workers in a controlled way if downstream has capacity.
7. Watch oldest age drop and completion rate recover.
8. Verify tasks did not run twice or create duplicate resources.

### 15.4. Plugin Slowing Down the Portal

1. Identify the specific panel/upstream.
2. Check timeouts, retries, and caching.
3. Temporarily disable the integration via feature flag/config if policy permits.
4. Verify Catalog core and login still work.
5. Investigate upstream and access permissions.
6. Re-enable only after health and latency meet thresholds.

## 16. Hands-On Exercises

### Exercise 1 — Measuring Catalog Page-to-Usable

- Choose a Catalog route.
- Define its usable state.
- Instrument navigation start and usable mark.
- Collect p50/p90/p95 in staging.
- Compare against Catalog API duration.
- Determine whether the browser or backend is the bottleneck.

**Deliverable:** SLI definition, dashboard panel, and an illustrative trace/profile.

### Exercise 2 — Separating Catalog Latency from Freshness

- Record Catalog API duration.
- Record provider refresh duration and last success timestamp.
- Simulate a slow or failing provider in staging.
- Verify the page still loads quickly while the freshness alert fires.
- Restore the provider and confirm freshness returns to normal.

**Deliverable:** Two independent SLIs and a provider failure runbook.

### Exercise 3 — Breaking Down a Scaffolder Task

- Choose the `create-service` template.
- Record submit, queue, step start/end, and outcome verification.
- Inject a controlled delay into the Git provider or CI sandbox.
- Identify which stage consumes the most time.
- Test task failure/retry and duplicate protection.

**Deliverable:** Task waterfall, p90 duration, and optimization recommendations.

### Exercise 4 — Finding Causes of Slow Page Render

- Use a browser performance profiler.
- Inspect bundle/resource timing and long tasks.
- Open a Component page with many plugin panels.
- Lazy-load a non-essential panel in an experimental branch.
- Compare LCP/INP/page-to-usable before and after.
- Verify functionality and permissions remain unchanged.

**Deliverable:** Profile evidence, performance budget, and comparison results.

### Exercise 5 — Alerts and Runbooks

- Set an SLO for the Catalog API or task queue.
- Create an alert when p95/oldest age exceeds threshold over a window with sufficient samples.
- Attach dashboard and runbook links.
- Inject dependency delay in staging.
- Verify the alert routes to the right owner, is actionable, and auto-clears on recovery.

**Deliverable:** Alert rule, test evidence, and runbook.

## 17. Acceptance Criteria

The lab is complete when:
- Catalog page-to-usable is measured independently of Catalog API latency.
- Catalog freshness and processing failures have dedicated SLIs.
- Browser page rendering includes LCP/INP/CLS or appropriate equivalent metrics.
- Scaffolder tracks queue wait, execution, per-step, and end-to-end outcome duration.
- Metrics have units and controlled label cardinality.
- Logs/traces have correlation without exposing unnecessary secrets/PII.
- Dashboards show sample counts, no-data handling, and cohorts.
- Alerts tie to user impact, owners, and runbooks.
- Synthetic/load tests cover slow dependencies and failures.
- Optimizations are verified with before/after measurements and quality guardrails.
- The portal continues protecting authentication, authorization, and owner metadata during optimization.

## 18. Common Mistakes

1. **Measuring only API latency.** Browser rendering or plugins may be slow; measure page-to-usable.
2. **Using `window.load` as page usable.** SPAs may be usable before or after this event; define route usable.
3. **Conflating Catalog freshness with page latency.** Stale data can load very quickly; measure freshness separately.
4. **Treating entity count as a performance metric.** Entity count is load/context; measure latency and outcomes.
5. **Assuming fast Scaffolder submit API means fast tasks.** Queues/steps/CI may wait much longer; measure end-to-end.
6. **Not breaking down step durations.** Leaves bottlenecks hidden; emit spans/events per stage.
7. **Measuring task completed instead of outcome verified.** Repositories or pipelines may not yet be usable; define outcomes per task type.
8. **Looking only at the mean.** Tail latency gets hidden; use p50/p90/p95.
9. **Adding workers without checking downstream.** Git/CI/databases can overload; scale around bottlenecks.
10. **Refreshing Catalog too frequently during provider rate limits.** Triggers retry storms; tune backoff/concurrency.
11. **Rendering all entities at once.** Blocks the browser main thread; paginate or virtualize.
12. **Letting auxiliary plugins block the main page.** Slow upstreams slow down the whole portal; lazy-load and degrade gracefully.
13. **Putting task ID/user ID in metric labels.** Cardinality spikes rapidly; keep IDs in logs/traces.
14. **Alerting on no data as zero.** Lost telemetry looks healthy; distinguish no data from query errors.
15. **Alerting on all 4xx responses.** Expected validation/permission denials create noise; classify errors.
16. **Skipping dependency outage testing.** Happy paths do not prove resilience; inject faults in staging.
17. **Letting sampling drop slow/error traces.** Makes rare bugs hard to investigate; apply policies that retain error/slow traces appropriately.
18. **Logging request bodies and tokens.** Can leak secrets or internal data; scrub and log only needed metadata.
19. **Optimizing speed by dropping permission/owner validation.** Introduces governance risks; keep quality/security guardrails.
20. **Omitting release/config revisions.** Prevents linking regressions to changes; tag telemetry with release IDs.

## 19. Self-Check Questions

**Question 1.** Why is it necessary to measure Catalog page-to-usable in addition to Catalog API latency?

*Answer hint:* The API only measures the backend response. The browser still downloads bundles, parses, renders, processes relations, and loads plugin panels before the user can interact.

**Question 2.** A Catalog page loads quickly, but the data is stale. Which metrics detect this?

*Answer hint:* Catalog freshness, last successful refresh age, provider fetch/processing duration, and stale entity ratio.

**Question 3.** What two aspects do LCP and INP reflect?

*Answer hint:* LCP reflects when the main large content becomes visible; INP reflects interaction responsiveness latency across the session.

**Question 4.** Why doesn't Scaffolder submit latency represent task completion time?

*Answer hint:* Submitting only creates the task. The task still queues, executes steps, waits on Git/CI, and requires outcome verification.

**Question 5.** When should you use metrics, logs, and traces?

*Answer hint:* Metrics track trends and drive alerts; logs explain specific events; traces break down latency across components.

**Question 6.** Why shouldn't task ID be used as a metric label?

*Answer hint:* Each task ID creates a new time series, sharply increasing cardinality and storage costs. Keep IDs in logs/traces.

**Question 7.** How do queue depth and oldest queued age differ?

*Answer hint:* Depth is the count of waiting tasks; oldest age is how long the oldest task has waited. Both are needed to distinguish brief bursts from sustained backlogs.

**Question 8.** Why must outcome verified be measured after Scaffolder reports completed?

*Answer hint:* Automation may finish before the repository, catalog owner, CI, or TechDocs reaches a usable state.

**Question 9.** When an upstream plugin is slow, what should be done to keep the portal usable?

*Answer hint:* Measure the plugin separately, set timeouts, lazy-load, cache appropriately, or degrade gracefully so auxiliary plugins do not block Catalog core.

**Question 10.** What conditions make an alert effective?

*Answer hint:* The alert reflects user impact, has sufficient samples, and includes an owner, severity, dashboard, and actionable runbook.

## Conclusion

To know whether Backstage works well for developers, measure the complete journey: whether the Catalog loads quickly and stays fresh, whether pages render to a usable state, and whether tasks complete with verified outcomes.

Separate browser metrics from backend APIs, Catalog freshness from page latency, and Scaffolder execution from end-to-end completion. Combine correlated metrics, logs, and traces; build journey-focused dashboards; alert on user impact; and test both slow dependencies and failures. Every optimization must be validated with before/after measurements while preserving security, access control, and metadata quality.

# Organizing Widgets, Investigation Links, and Dashboard Templates

A useful operational dashboard helps readers take the next step after spotting an anomaly. If error rates rise, they need to see where errors are concentrated, open traces or logs in the right scope, and record evidence for teammates. Widget placement, group naming, and investigation links work together to form that path.

This lesson guides organizing Datadog dashboards into purposeful groups, connecting widgets to investigative tools, and building templates reusable across multiple services. Examples use an inventory management API, moving from application signals to infrastructure and databases. Metric names, resources, and numbers in the scenario are illustrative data; they are not default metrics present in every Datadog account.

After this lesson, you will be able to:

- Arrange widgets in the sequence of questions asked during on-call shifts.
- Distinguish display groups, tabs, cloned dashboards, and Powerpacks.
- Design links that preserve service, environment, data groups, and appropriate timeframes.
- Reuse dashboard templates while still verifying query meaning, units, and scope.
- Hand off dashboards with investigation instructions clear enough for others to use.

## 1. Start from an Investigation Path

Suppose an on-call engineer receives an alert that the Inventory API is responding slowly. The dashboard should help answer in order:

1. What is the current impact: request volume, errors, latency?
2. Which scope is abnormal: region, endpoint, version?
3. Are symptoms inside application processing or a dependency?
4. Are any resources saturated or were there notable deployment changes?
5. Which detailed evidence must be opened to test hypotheses?

The first question needs a few readable widgets. The fifth needs a good link rather than dozens of tiny charts. A dashboard can hold both overview and details, provided readers see where to start and know when to switch to an Explorer.

```mermaid
flowchart TD
    A["Impact: requests, errors, latency"] --> B["Isolate: region, endpoint, version"]
    B --> C["Traces: which span holds the time?"]
    B --> D["Logs: which group has concrete errors?"]
    C --> E["Related dependencies and resources"]
    D --> E
    E --> F["Notebook: evidence, hypotheses, decisions"]
```

Arrows indicate the search path designed by the team. They do not mean placing two charts side by side in Datadog proves causality between them.

A practical test: for each key widget, the designer should be able to finish the sentence "If this value is abnormal, I will open ... to check ...". If you cannot fill in the blanks, reconsider the widget's purpose.

## 2. Every Widget Needs a Short Usage Description

A metric name is not enough to explain a chart. Before laying out widgets, document each widget's usage contract: what it measures, on which dataset, how it aggregates, and what decision it supports.

| Component | Question to answer | Example for Inventory API |
| --- | --- | --- |
| Purpose | What will the reader decide? | Do we need to isolate a slow endpoint? |
| Source | Metrics, logs, traces, or another source? | Distribution emitted by the application |
| Dataset | Which requests are included/excluded? | Completed HTTP requests of inventory-api |
| Scope | Which filters apply? | env, service, region |
| Calculation | Count, rate, percentile, sum, or average? | p95 of request processing duration |
| Unit | Base data and display unit? | Seconds, auto-formatted to ms when appropriate |
| Time | Follows dashboard or custom window? | Follows global timeframe |
| Group dimension | Grouping to compare what? | region or endpoint |
| Next action | Where to open, what to inspect? | Trace Explorer to inspect DB wait spans |
| Limitations | What does the value not tell you? | Does not measure browser-side time |

You do not need to put this entire table on screen. Details directly affecting reading belong in titles, notes, or the dashboard description. The rest can live in template documentation.

For instance, "p95 latency" is vague. "HTTP request duration p95 — server, seconds" specifies target and unit better. If a chart covers only inventory read endpoints, the title must state so instead of letting readers think it covers the whole API.

Datadog widgets allow choosing data sources, visualizations, units, timeframes, and adding context. These settings should be treated as part of the widget's meaning. [Widgets Documentation](https://docs.datadoghq.com/dashboards/widgets/)

## 3. Use Groups to Create Reading Steps

### 3.1. Group by Question or Action

A common layout separates CPU, RAM, logs, and traces into four blocks. That helps inventory data, yet someone debugging latency has to jump across blocks to test a single hypothesis.

Consider grouping by task:

| Group | Suggested content | When does the reader move on? |
| --- | --- | --- |
| Service impact | Request rate, error ratio, latency, scope notes | Impact symptoms appear or alert fires |
| Isolation | Breakdown by region, endpoint, version | Divergent group identified |
| Dependencies | Call times to database/cache/other APIs | Signs of dependency wait appear |
| Resources | CPU, memory, restarts, pools, or queues | Need to check saturation or capacity shortage |
| Evidence and actions | Explorer links, runbooks, Notebooks | Ready to verify hypotheses and record decisions |

This is an organizational pattern to adapt per system. Batch services may prioritize oldest-job age and backlog, while synchronous APIs prioritize errors and response times.

Place widgets testing the same hypothesis close together. For instance, "in-flight requests," "active connections," and "connection acquire wait time" form a pool investigation group. Placing CPU next to latency solely because both exist is rarely enough reason.

### 3.2. Create Group Widgets in Datadog

Group widgets keep related charts in one block with its own header and collapsible toggle. You can select multiple widgets via drag-select or Shift + click, choose Group, and edit the header name and style. Screenboards do not support placing widgets inside Groups. [Group Widget Documentation](https://docs.datadoghq.com/dashboards/widgets/group/)

Group names should state the reading step, such as "02 — Affected regions and endpoints." Avoid names like "Other," "More charts," or "Metrics 2," which give newcomers no clue when to open them.

Collapsing suits rarely needed detail. Never hide signals needed immediately during an on-call shift inside a hard-to-find group. If a group grows so long it takes multiple scrolls, consider splitting by question or moving deep details to another dashboard.

### 3.3. Distinguish Groups and Tabs

Groups place widgets side by side in one reading flow. Tabs switch between major content sections. For example:

- "Operations" tab holds impact, isolation, and investigation links.
- "Resources" tab holds runtime, container, and dependency groups.
- "Guide" tab holds metric meanings, usage rules, and docs.

Datadog supports creating tabs and moving widgets via Move to tab. Moving a Group carries its inner widgets along. [Tabs Configuration](https://docs.datadoghq.com/dashboards/configure/#tabs)

Tabs cannot fix a dashboard serving conflicting audiences. If one audience needs weekly business metrics while another debugs pods over minutes, two linked dashboards are usually easier to maintain than one oversized shared dashboard.

### 3.4. Establish a Consistent Visual Language

Use the same color for the same region across compared charts when configuration allows. Use readable titles and aliases while keeping enough info to identify which group each series represents.

Avoid letting red mean "region A" on one chart and "error" on the next without legends. Threshold markers need units and meaning, such as "Reference mark: 0.5 s," rather than an unlabeled horizontal line.

Align time axes across compared charts. If one widget intentionally uses "7 days" while the rest use "15 minutes," note it right on the widget or group. Readers need to recognize when they are comparing different contexts.

## 4. Template Dashboard: Inventory API — Operations and Investigation

### 4.1. Context and Scope

Inventory API serves inventory reads and updates. It runs in two regions and calls PostgreSQL and Redis. The team wants one dashboard to detect impact and navigate to the right investigative tools.

The template has shared selections:

| Variable | Expected tag | Sample values |
| --- | --- | --- |
| environment | env | prod, staging |
| application | service | inventory-api |
| location | region | ap-southeast-1, ap-northeast-1 |

Display variable names and tag keys need not match. Teams should document this mapping so maintainers understand queries. Never assume every database or container metric carries all three tags.

Each source needs its own scoping rule:

- Application metrics: filter API env, service, and region.
- Traces: select the matching API service/environment; use extra attributes only if collected.
- Logs: same service identity, though endpoint field names may differ from metrics.
- Infrastructure metrics: map from API to the workload or host set running the API.
- Database metrics: map from dependency to the actual database instance or cluster.

Placing them on one dashboard reflects architectural relationships. It does not synthesize missing tags or magically link every metric to requests.

### 4.2. Template Layout

```text
Inventory API — operations and investigation
Scope: environment | application | location
Description: owner, error meaning, timeframe, runbook path

[01 — Service impact]
Requests/s        Error ratio        HTTP duration p95
Requests and errors timeline         Latency timeline

[02 — Isolation]
Comparison by region              Notable endpoints
Note: inspect request counts too, not just ratios or percentiles

[03 — Dependencies and throughput capacity]
Client span duration by dependency
Active pool connections and wait time, if collected
Links to open traces or dependency dashboards

[04 — Workload resources]
CPU / memory / restarts in matching workload
Note: runtime data scope and limitations

[05 — Investigation entry points]
Error logs | Slow traces | Workload | Database | Runbook | Notebook
```

Every row need not hold the exact same number of widgets. Charts with many series need enough width for legends. A short critical note should be more prominent than a large decorative graphic.

The template does not assume a single "standard" definition of error. Before use, the team must define whether errors are HTTP 5xx, business failures, timeouts, or another set. Dividing business errors by total HTTP requests when one request can emit multiple business events no longer yields request error rate.

### 4.3. Widget Inventory and Next Steps

| ID | Widget | Question | Default scope | Action when abnormal |
| --- | --- | --- | --- | --- |
| W01 | Request rate | Did traffic change? | Follows shared variables | Inspect regions and endpoints |
| W02 | Error ratio | What is the failed request ratio? | Same request set as W01 | Open error logs/traces |
| W03 | HTTP duration p95 | Are server requests slow? | Same API and region | Open slow traces |
| W04 | Requests and errors over time | When did errors begin? | Global time | Zoom and check changes |
| W05 | Region comparison | Impact global or local? | Same env, service | Select region to investigate |
| W06 | Endpoints by traffic and errors | Which routes stand out? | Follows shared variables | Open matching resource or endpoint |
| W07 | Dependency latency | What is the API waiting on? | Selected service and env | Open sample trace then dependency |
| W08 | Pool or queue | Signs of internal resource wait? | Mapped to right runtime | Check config and concurrency |
| W09 | Workload resources | Saturation or restarts? | Workload running API | Open matching container/host |
| W10 | Notes and Links | Where does the reader go next? | Links with scope notes | Runbook and evidence capture |

W08 appears only if the relevant pool or queue is instrumented. An empty widget must never be named "Healthy pool" or anything implying there is no problem.

W05 also needs a clear design choice. If `location` selects a single region, a region-comparison chart may drop to one series. You can let it follow the variable and describe the behavior, or intentionally keep a widget comparing all regions titled "All regions — env and service only." Avoid silent exceptions.

### 4.4. Illustrative Queries

Suppose the application emits these metrics under a consistent data model:

| Illustrative metric | Expected type | Meaning |
| --- | --- | --- |
| lab.inventory.requests | COUNT | Completed HTTP request count |
| lab.inventory.failed_requests | COUNT | Completed requests classified as failed |
| lab.inventory.request_duration | DISTRIBUTION, unit seconds | Each value is one request's duration |

Failed requests are a subset of completed requests; each request is counted once in its corresponding metric. All three use tags env, service, region, and endpoint per team convention.

Example metric queries for request rate and error rate:

```text
a = sum:lab.inventory.requests{$environment,$application,$location}.as_rate()
b = sum:lab.inventory.failed_requests{$environment,$application,$location}.as_rate()

Per-point error ratio:
100 * b / a
```

COUNT expresses interval quantities while RATE expresses per-second amounts; modifiers must match how metrics are collected and how charts should read. [Type Modifiers Documentation](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

The window-wide error rate is total failed requests divided by total requests in the same window. Do not substitute a simple average of per-region or per-bucket ratios. If using a Query Value for the window-wide ratio, configure component aggregations per the definition and verify against known control data.

With a latency distribution where percentile queries are enabled, an illustrative query:

```text
p95:lab.inventory.request_duration{$environment,$application,$location}
```

Distributions support computing percentiles over the selected value set. Do not fabricate a "service-wide p95" by averaging per-pod p95s. [Distributions Documentation](https://docs.datadoghq.com/metrics/distributions/)

Here, examples illustrate query sources and semantics. Before using in a real account, swap metrics with actual available data and verify types, units, tags, and aggregations. Copying exact query syntax onto the wrong data model still yields misleading results.

### 4.5. Sample Notes and Links

A concise note for the impact group could read:

```markdown
**Scope:** Completed HTTP requests of Inventory API.
**Errors:** Requests classified as failed by the application per team convention.
**Latency:** Server-side duration, base unit seconds.
**Read next:** rising errors → error logs/traces; rising latency → slow traces.
**No data:** check scope and collection pipeline before drawing conclusions.
```

This note spares new on-call engineers from memorizing every design choice. When updating the error definition, update both query and description; changing only one breaks dashboard self-explanation.

## 5. Design Links as Part of Each Widget

### 5.1. Static Links vs. Context Links

Static links fit runbooks, ownership docs, or usage guides. Readers open the same document regardless of which series they clicked.

Context links fit actions like "Open logs for selected group" or "Open this host." They must carry context from the viewer's action to the target page.

For example, if the dashboard is viewing prod, region ap-northeast-1, and a reader clicks the inventory update endpoint, the target page should not reset to all services over the past hour. A link opening the right product while losing scope forces the on-call engineer to rebuild the question.

A good link has three parts:

| Part | Example | What to verify |
| --- | --- | --- |
| Investigation target | Logs, traces, workload, database | Does the target hold data supporting the hypothesis? |
| Passed context | env, service, region, endpoint | Do source and target fields share the same meaning? |
| Timeframe | Instant or incident window | Is it wide enough to inspect cause and effect? |

### 5.2. Default Link Behavior

Where applicable, default context links combine widget filters, template variables, and the clicked series group. For Timeseries or Heatmaps, default links use the data point's time bucket; other widgets use the widget's timeframe. [Context Links Documentation](https://docs.datadoghq.com/dashboards/guide/context-links/)

This directly impacts investigations. For instance, a narrow bucket captures only HTTP errors while database connection logs appeared moments earlier. An empty log view in that narrow window does not prove the app emitted no related logs.

After opening a link, check both the query and timeframe on the target page. If widening is needed, keep the investigated group intact, widen intentionally, and note the new range. Do not accidentally compare five-minute metrics with one-day logs as if they reflect the same event.

### 5.3. Pick Few Links and Name Them by Action

A latency widget might only need:

- "Slow traces in this scope."
- "Service dependencies."
- "Latency investigation runbook."

An error widget can prioritize error logs and error traces. You do not need every Datadog product linked on every widget. Short lists help readers spot the right path.

Labels like "Open" or "Details" do not tell readers what they will see. "Error logs — same scope" helps more, provided the link actually preserves the promised scope. If omitting endpoint deliberately because the target lacks that field, state the exception instead of pretending full filtering.

### 5.4. Add Custom Context Links

In the editor for widgets supporting this feature, open Context Links, set Label and URL; you can use the URL parameter builder. Common variables include:

| Variable | Data passed into link |
| --- | --- |
| `{{$environment}}` | Tag key and value pair from dashboard variable |
| `{{$environment.value}}` | Value only from dashboard variable |
| `{{region.value}}` | Region value of the clicked group, when query groups by it |
| `{{timestamp_start}}`, `{{timestamp_end}}` | Widget timeframe bounds |
| `{{tags}}` | Context combination per context link mechanics |

Datadog handles URL encoding for context links. [Context Links Config and Variables](https://docs.datadoghq.com/dashboards/guide/context-links/#context-links-variables)

Clearly distinguish `{{$location.value}}` from `{{region.value}}`: the former reads the dashboard selection named location; the latter reads region from the clicked data group. If the dashboard selects all regions while a reader clicks one specific series, these two context sources differ.

Do not invent tag names in arbitrary placeholders and assume they exist. Group values work only if the widget actually groups by that field. A query aggregating all hosts does not give you a single host identity to open.

### 5.5. Example Link to an Internal Investigation Page

Suppose an organization runs an internal custom page accepting these parameters:

| Internal page parameter | Team-designed convention |
| --- | --- |
| env | Environment name |
| service | API name |
| region | Clicked region |
| from_ms, to_ms | Two epoch-millisecond timestamps |
| source | Link origin name to assist investigation |

A URL template might be:

```text
https://investigate.example.invalid/inventory?env={{$environment.value}}&service={{$application.value}}&region={{region.value}}&from_ms={{timestamp_start}}&to_ms={{timestamp_end}}&source=datadog-dashboard
```

This illustrates a hypothetical internal page contract, not a standard Datadog API or Explorer URL. The destination page must be built to parse the parameters and time units properly. The `example.invalid` domain does not represent a real system.

In this sample, viewers pick one environment and one application; the widget groups by region. To support selecting multiple services or environments, teams must define list representation at the target. Never assume multi-value strings work like single identifiers.

Time in custom links uses widget time variables. Do not assume it matches the single-bucket interval of a default click on a Timeseries point. Verify actual behavior of the exact link type used.

### 5.6. Linking into Explorers: Start from a Working URL

For Datadog pages with many parameters, a controlled workflow is:

1. Open the target Explorer via UI and build a working query for one concrete case.
2. Set an appropriate timeframe and confirm the page returns expected data.
3. Copy the working URL into the link configuration.
4. Replace each fixed value with its corresponding context variable.
5. Click from the widget and verify query, groups, and timeframe at the destination.

Bootstrapping from a working URL is documented by Datadog for complex links. [Context Links — bootstrap with copy-paste](https://docs.datadoghq.com/dashboards/guide/context-links/#bootstrap-context-link-with-copy-paste)

Avoid guessing all path parameters for Logs, APM, or another product. A URL that opens yet silently drops invalid parameters can be riskier than a clear error because it creates the illusion of proper filtering.

## 6. Map Context Across Metrics, Logs, Traces, and Infrastructure

### 6.1. Same Name Does Not Guarantee Same Meaning

Application metrics carry normalized route endpoint tags such as `PUT /inventory/{sku}`. Logs might store `@http.route` or only concrete URLs. Traces may use resource names governed by instrumentation rules.

Do not drop a value straight into another field without checking. Specifically, concrete URLs with query strings do not equal normalized routes; querying with either can accidentally miss or broaden data.

A template mapping table should be concrete:

| Context | Dashboard source | Target source | Template decision |
| --- | --- | --- | --- |
| Environment | env | env | Keep identical after verifying unified tags |
| API service | service | service in logs/traces | Keep API name |
| Region | region | region or matching attribute | Pass only if target collects it |
| Endpoint | endpoint | route/resource | Requires translation rule; do not assume identical names |
| Workload | Service → workload | kube deployment or host scope | Use ownership mapping |
| Database | Identified dependency | DB instance/cluster | Open resource indicated by traces |

A multi-team template must state mandatory mappings and which parts adopting teams fill in. These are prerequisites for applying the template, not footnotes.

### 6.2. Do Not Use API Service to Filter Every Dependency

Suppose the API carries `service:inventory-api`, while PostgreSQL metrics use a distinct database identifier. Copying the API service filter onto every PostgreSQL widget can return empty results.

Design one of two clear paths:

- The API dashboard reveals which dependency to inspect, then links to an appropriately scoped database dashboard.
- A database group embedded in the API dashboard uses its own instance variable and documents the mapping from API to that instance.

Do not alter database metric service tags just to make a template look uniform. Tags should preserve the identity of the emitting component.

### 6.3. Empty Data Is an Investigation Branch

When a link opens with zero results, check in order:

1. Are you using the right account, site, and data permissions?
2. Is the timeframe too narrow or outside retained queryable data?
3. Did dashboard variables substitute to intended values?
4. Does the filter field exist in the target source with that exact syntax?
5. Does that source have different collection, sampling, or retention than overview metrics?

You do not need every step every time; this sequence separates lost scope from missing data. In particular, metric request counts may cover broader populations than sampled retained traces. Not finding a trace for a request group does not disprove the metric.

## 7. Reuse: Preset, Clone, Copy Widget, or Powerpack?

These four approaches solve different needs.

| Approach | Best when | Adopter's responsibility |
| --- | --- | --- |
| Dashboard preset | Quickly exploring an integration or feature | Verify actual data, units, and semantics |
| Clone dashboard | Wanting a new dashboard that evolves independently | Own configuration and maintain the copy |
| Copy widget | Pulling one specific chart into another reading flow | Adjust scope, timeframe, notes, and links |
| Powerpack | Wanting multiple dashboards to share a common knowledge block | Govern the shared definition and config inputs |

### 7.1. Start from a Preset or Similar Dashboard

Browsing integration dashboard presets helps discover available signals. Datadog also supports cloning into an unlinked copy of the source dashboard; you can copy/paste widgets between dashboards or export from product pages to dashboards. [Getting Started with Dashboards](https://docs.datadoghq.com/getting_started/dashboards/)

A sensible template adoption process:

1. Keep sections answering real operational questions.
2. Verify metrics actually exist in the target environment.
3. Remove widgets with no role in the investigation path.
4. Adjust scopes and data source mappings.
5. Check names, units, timeframes, and links after copying.
6. Record the new dashboard owner.

Cloning does not handle bulk content updates. If the platform team updates a reading rule on the source dashboard, do not expect cloned dashboards to receive the change automatically.

Similarly, copying a widget can carry fixed filters from the old dashboard. A nice staging chart does not become a prod chart merely by pasting it onto a dashboard titled prod.

### 7.2. Powerpacks Are Shared Reusable Widget Blocks

Powerpacks are packaged widget groups for reuse. Datadog provides built-in presets and organizations can build custom ones. You can create one from an existing Group; once saved, the source Group becomes an instance. Editing a Powerpack definition syncs to dashboards using it. Powerpacks are not supported on screenboards. [Powerpack Widget Documentation](https://docs.datadoghq.com/dashboards/widgets/powerpack/)

For example, the runtime team maintains a "JVM pool and resources" Powerpack. Inventory puts an instance on the API dashboard, and Catalog puts another on theirs. Each sets its relevant scope while the Powerpack owner maintains shared semantics and layout.

Convenience brings broader blast radius. Switching from "active connections" to "utilization percent" must update names, units, and reading guides together. A minor edit in a shared block can mislead on-call teams across services if meaning drifts.

### 7.3. Separate Instance Settings from Editing the Shared Definition

An instance can use its own filter config or be driven by dashboard template variables. Instance display choices are distinct from the shared definition. You can detach to break the link with the Powerpack. Before confirming updates, carefully review affected instances. [Using and updating Powerpacks](https://docs.datadoghq.com/dashboards/widgets/powerpack/#using-powerpacks)

Design example:

| Parameter | Recommended control | Reason |
| --- | --- | --- |
| environment | Shared dashboard variable | Switches prod/staging in sync with app panels |
| runtime_service | Instance value or explicit mapping | Runtime name may differ from API name |
| cluster | Instance value | Scopes block to known resources |
| location | Bind shared variable only if meaning matches | Avoids mixing app region and cluster region |

If one team needs deep changes to measurements or content for a unique model, evaluate building a separate block or detaching intentionally. A shared block packed with exception branches is harder to understand than a few focused blocks.

### 7.4. Document a Powerpack Enough for Others to Use

Shared blocks should explain their own data, inputs, and limits. Datadog docs recommend self-explanatory content via clear titles, Notes, and markers; good names, descriptions, and search tags help others discover Powerpacks. Configurable variables help users apply their scope. [Powerpack Design Best Practices](https://docs.datadoghq.com/dashboards/guide/powerpacks-best-practices/)

A team-written sample description could be:

```text
Name: API connection pool
Purpose: detect connection pool usage and wait time for a runtime.
Inputs: environment, runtime_service, pool_name.
Prerequisites: pool metrics collected with agreed units and tags.
Exceptions: do not infer database health solely from pool usage.
Read next: slow traces and related database dashboard.
Owner: runtime team.
```

This is a design description to adapt into appropriate UI fields and notes, not a payload sent directly to the API.

## 8. A Handoff-Ready Dashboard Building Process

### Step 1: Lock Down Entry Point and Primary Question

In the Inventory example, the entry point is an API error or latency alert. The dashboard does not try to answer everything about PostgreSQL, Redis, and Kubernetes. It routes to the right places when deep inspection is needed.

Write one purpose statement: "Used to assess Inventory API impact and isolate requests for investigation by environment, region, and endpoint."

### Step 2: Build the Impact Group First

Add requests, errors, and latency. Verify they use the same request population or document discrepancies. Add definition notes before building isolation panels.

Do not multiply an out-of-scope widget into many variants. Getting a small group right first cuts down rework later.

### Step 3: Add Meaningful Isolation Breakdowns

Pick one or two dimensions used routinely in incidents: region and endpoint in this example. For each dimension, show both impact severity and data scale.

An endpoint with a high error rate across two requests must be distinguished from one with thousands of failed requests. Dashboards should supply enough facts for on-call engineers to prioritize investigation order.

### Step 4: Add Clearly Mapped Dependencies and Resources

Only add groups where you know how to map from the API to the matching resource. Without a database mapping yet, provide links and instructions to find dependencies from traces first; never show every database in the org and call it "Inventory Databases."

### Step 5: Place Links Where Questions Arise

Put slow-trace links on the latency widget or dependency group. Put error-log links on the error widget. General runbooks belong in Notes and Links at the top.

A "Links" block at the bottom still helps, but it should not be the only way readers find the investigative target for a specific series.

### Step 6: Test Three Scope Selections

Test at minimum:

- One service and one region with data.
- All regions in one environment.
- One valid selection currently receiving no traffic.

The third tests No Data messaging and prevents turning missing data into healthy status. Also check whether fixed widgets or Powerpacks follow filters as designed.

### Step 7: Hand Off Ownership

Recipients must know who edits the dashboard, who owns Powerpacks, who manages collection pipelines, and which link points to the runbook. If multiple places manage configuration, designate one source of truth so UI edits are not overwritten on the next deploy.

## 9. End-to-End Investigation Scenario

### 9.1. Initial Observations

In the example, an on-call engineer opens the dashboard in prod, all regions, 30-minute range. They see:

| Observation | Illustrative data |
| --- | --- |
| Request rate | Near normal levels |
| Error ratio | Rose from approx. 0.2% to 1.6% |
| Duration p95 | Rose from approx. 180 ms to 950 ms |
| Region | ap-northeast-1 shows a sharper change |
| Endpoint | Inventory update route carries most new errors |

These observations justify prioritizing that region and endpoint. They do not yet reveal whether the cause is the database, pool, new code, or network trouble.

### 9.2. Open Traces from the Latency Group

The engineer selects the affected region and endpoint and opens the slow-traces link. Before inspecting spans, they check:

- Are service and environment correct on the target page?
- Does the timeframe include the latency increase?
- How is "slow" filtered on the target page?
- Which sample set do found traces represent and what are its limits?

A sample trace shows long duration before sending the query, inside the connection acquisition step. That points toward checking the pool. It is not yet enough to prove PostgreSQL queries themselves are slow.

### 9.3. Cross-Check Pool Group and Logs

In the same runtime scope, active connections sit near the limit and connection wait times rise. Error logs show timeout messages waiting for a connection.

If the initial log link opened a very narrow bucket, the engineer widens it by a few minutes around the event while keeping service and region intact. They record the new range in investigation notes so others can view the same context.

Now three signals align:

1. HTTP requests are slow.
2. Traces show waiting to acquire a connection.
3. Pool metrics and logs show slot exhaustion or rising wait times.

They identify the priority area to investigate. To choose remediation, the team still needs to inspect concurrency, pool configuration, connection lifetime, workload, and related app changes.

### 9.4. Check Deployment Changes

A deployment appears near onset. The engineer compares versions, checks changes in connection handling, and inspects remaining regions.

The deployment marker yields a testable hypothesis. Never write "deployment caused errors" merely because two lines sit close in time. Concurrent traffic shifts, background jobs, or database state changes may also be involved.

### 9.5. Record in a Notebook

An investigation record can follow this structure:

```text
Incident: Inventory API slow with rising errors in one region.
Observation window: record two absolute timestamps and timezone.
Scope: prod / inventory-api / specific region / update endpoint.
Observations: HTTP p95 rose, pool wait rose, connection-acquire timeout logs.
Hypothesis: change in connection lifecycle or concurrency.
Evidence: widget links, sample traces, logs, config, and deployment.
Unverified: why connections are not returning to the pool promptly.
Actions: record decisions and owners.
Outcome: compare errors, latency, and pool after actions.
```

Dashboards serve recurring observation. Notebooks hold the reasoning chain of a concrete investigation. When documenting, separate observed data, current inference, and executed actions.

## 10. Govern Templates to Prevent Drift Over Time

### 10.1. Templates Require Preconditions

A dashboard template should ship with an input checklist, such as:

- Request and error metrics share the same counted population.
- Latency units are confirmed.
- Filterable tags exist in the sources.
- API-to-workload and dependency mappings are populated.
- Explorer links are tested against real data.
- Owners of error definitions and shared blocks are clear.

If a team lacks pool metrics, they can drop the pool group or note it is uncollected. Never rename an unrelated metric to fill out the template.

Do not introduce a high-cardinality dimension just to link directly to individual requests from a dashboard. Summary dashboards usually isolate by service, region, and stable routes; per-request inspection belongs in traces/logs with appropriate IDs. Weigh investigative value against ingestion cost before adding tags.

### 10.2. Surface Exceptions Directly in the UI

Examples of visible exceptions:

| Exception | How to surface it |
| --- | --- |
| Widget compares all regions | Label "All regions — ignores location" |
| Database uses separate scope | Display instance and note mapping from API |
| Widget uses separate timeframe | Put timeframe in title or note |
| Logs cover only a subset | State relevant collection or filter conditions |
| Signal has update lag | Note source and caveats when debugging near-real-time |

Do not use generic disclaimers like "numbers may differ" instead of describing a known discrepancy.

### 10.3. Track Definition Changes

Changes requiring owner review include:

- Changing how failed requests are classified.
- Changing metric units or types.
- Changing tags or resource names in instrumentation.
- Changing routes between API and dependencies.
- Editing a shared Powerpack config.
- Changing URLs or queries on target pages.

A dashboard may keep drawing lines after such edits while its meaning shifts silently. Post-change checks should verify real investigation flows, not just whether widgets render.

Datadog provides Version history to view, restore, or clone dashboard versions. Importing dashboard JSON overwrites current dashboard contents, so use it within an explicit change-management workflow. [Dashboard Configuration](https://docs.datadoghq.com/dashboards/configure/)

### 10.4. Measure Effectiveness by User Tasks

A good template helps on-call engineers:

- Recognize the active scope.
- Spot abnormal groups without asking the author.
- Open relevant evidence.
- Understand when data is insufficient to conclude.
- Hand off the investigation thread.

Widget count or clone count does not capture these outcomes. When users repeatedly re-enter the same filters after clicking links, that signals the investigation path needs improvement.

## 11. Common Pitfalls and Fixes

| Symptom | Possible cause | Appropriate fix |
| --- | --- | --- |
| All charts sit on one long page | No question ordering | Group by action, split deep details |
| Groups named by source are hard to use | Viewers must stitch questions manually | Regroup by investigation step |
| Clicking logs loses selected region | Link fails to pass context | Verify group values and target mapping |
| Clicking series opens whole service | Uses only dashboard vars, drops clicked group | Choose context source per intent |
| Log link opens empty | Narrow range, wrong field, or missing data | Inspect timeframe and query before concluding |
| Clone uses staging metrics | Fixed filters copied over | Update scopes and test prod selection |
| Editing template leaves other dashboards unchanged | Dashboards are independent clones | Manage copies or use Powerpacks appropriately |
| Editing one block alters multiple dashboards | Editing a Powerpack definition | Assess update blast radius before saving |
| Using API service leaves database empty | API service is not database service | Use dependency mapping and separate scope |
| Side-by-side charts are hard to compare | Different time, units, or datasets | Clarify widget contracts and exceptions |
| Green color when zero requests | Missing data treated as healthy | Distinguish no data from normal traffic |
| Dashboard loses trust over time | Definitions changed without updating guides | Update queries, notes, and links together |

## 12. Hands-On Exercise

### Part A: Build the Reading Path

Use a service with existing data in a learning or sandbox environment. If using fabricated data, state so on the dashboard.

1. Write a one-line purpose statement.
2. Build an impact group with at most a few key metrics.
3. Build an isolation group along a dimension with investigative value.
4. Build a resource or dependency group with explicit mapping.
5. Add notes defining errors, latency, and No Data handling.

Expected deliverable: a dashboard someone else can read top-to-bottom and name the next step when errors or latency appear.

### Part B: Test Links

Pick a grouped widget and add or refine two links: one to detailed evidence and one to a runbook.

Record a test table:

| Test | Scope before click | Target expectation | Observed result |
| --- | --- | --- | --- |
| Single region | env, service, region | Preserves exact region | Fill in |
| All regions, click one series | env, service, series | Follows clicked group | Fill in |
| Short timeframe | Two concrete bounds | Target time understood | Fill in |
| No data | Valid scope, zero traffic | Clearly shows missing data | Fill in |

Do not mark a test passed merely because "the page opened." Inspect the query and timeframe on the target page.

### Part C: Apply Template to Another Service

Clone the dashboard or take an appropriate group into a second service's dashboard. List everything that must change: metrics, tags, runtime mappings, dependencies, runbooks, and owner.

If using Powerpacks, specify which filters are dashboard-controlled vs. instance-fixed. Describe one change worth syncing globally and one change meant only for the local dashboard.

### Part D: Hand Off a Scenario

Ask someone else to use the dashboard to answer:

- Which environment and service are they currently viewing?
- Which region or endpoint should be prioritized?
- Will they open traces or logs first, and why?
- Which data is still missing to confirm the cause?
- Where will they record evidence?

Mismatched answers usually point to descriptions, structures, or links needing clarification.

## 13. Self-Check Questions

1. When should a set of widgets be a Group, and when should it move to another tab or dashboard?
2. Why can a link opening the right Log Explorer still fail to help an investigation?
3. How do a dashboard `location` variable and a clicked series' `region` differ?
4. Why must you check timeframes after clicking a point on a Timeseries?
5. Do cloned dashboards receive updates from the source dashboard?
6. How does editing a Powerpack definition differ from changing an instance's own selection?
7. Why might an API service filter fail on database metrics?
8. What must a template document beyond layout and colors?

You have applied this lesson when a dashboard not only reveals anomalies but guides readers to evidence within an explicit scope. Template reusability comes from well-explained definitions and investigation paths paired with clear maintenance ownership.

# Evaluating extended panels by features, version, and maintenance cost

## 1. The problem: we need a special chart—should we install a plugin?

Suppose the `checkout` operations team already has a Grafana dashboard displaying RPS, HTTP 5xx error rate, and p95 latency. When error rates spike, the team wants to see a **service dependency diagram**: `checkout → payment → payment-gateway`, with connections labeled by traffic or error rate, and clicking a connection opening logs/traces for that exact time.

Several approaches exist:

1. Use **built-in visualizations** in Grafana, such as Time series, Table, Node graph, or another representation supported by your running Grafana version.
2. Install an **extended panel plugin** from the Grafana ecosystem for custom layouts or interactions.
3. Develop a **custom panel plugin**, taking full control over rendering and interactions.
4. Redesign the workflow: keep the dashboard minimal, and use **data links and Explore** to investigate rather than stuffing a complex diagram into one panel.

A plugin can render an eye-catching chart in a demo yet buckle under thousands of series, break during a Grafana upgrade, depend on an inactive maintainer, or demand permissions beyond organizational control. Therefore, selection criteria cannot stop at “it draws the right picture.”

This lesson belongs to the **Specialized Visualizations** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module focuses on designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; and using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

**Lesson goal:** learners build an evidence-based decision between built-in panels and extended panels grounded in **actual features, version compatibility, security, performance, operability, and total maintenance cost**.

After this lesson, you can:

- Distinguish built-in visualizations, panel plugins, data source plugins, and app plugins.
- Define functional requirements and **data frame shape** before evaluating plugins.
- Assess compatibility with **Grafana version, data sources, distribution mechanism, and plugin governance**.
- Screen risks around security, permissions, licensing, release cadence, and maintainer reliability.
- Estimate **total cost of ownership (TCO)** covering integration, testing, upgrades, and incident response.
- Run a **proof of concept (PoC)**, build a decision matrix, and prepare deployment/rollback plans.
- Preserve the metrics → logs → traces investigation flow even when using specialized visualizations.

> **Principle:** Choose the **simplest solution that accurately answers the operational question and stays maintainable across upgrades**, rather than assuming the panel with the flashiest graphics is best.

## 2. First, distinguish the exact type of “extension”

In Grafana, “plugin” covers several functional categories. Not every plugin adds a chart type.

| Option | What does it provide? | When appropriate? | Watch out for |
| --- | --- | --- | --- |
| **Built-in visualization** | Time series, Table, Stat, Heatmap, Geomap, Node graph… depending on version | Standard panels solve the question | Fewest external dependencies, still verify version features |
| **Panel plugin** | New visual style, layout, interaction, or feature inside a panel | Specialized need unmet by built-in panels | API, compatibility, signature, maintenance, permissions |
| **Data source plugin** | Connects to and queries a data backend | Backend lacks a native data source | Does not create specialized visualizations on its own |
| **App plugin** | Broad experience or application inside Grafana | Workflow spans more than one panel | Often multi-component and heavier to operate |
| **Custom-built panel plugin** | Bespoke drawing and UI logic for internal needs | Unique high-value requirement justifying code ownership | Dev team owns maintenance, testing, and security |
| **Dashboard + Explore + data links** | Links panels and investigation workflows | Actual need is drilldown, not bespoke graphics | Must preserve query context, variables, and time range |

Plugin types can stack; a specialized workflow may require **both a panel plugin and a data source plugin**, or depend on extra APIs/extensions. When evaluating, list the **entire dependency chain**, not just one panel name visible in the UI.

### 2.1. “Missing a color or icon” rarely justifies a plugin

If the need is simply threshold coloring, status text from 0/1/2, data links, renaming fields, or tables with long JSON, check **Value mappings, field overrides, transformations, Table cell types, and built-in features** first.

For example, monitoring scrape status by target may be solved by **Status history**. Seeing when p95 spiked usually needs **Time series**. Inspecting which spans a request traversed is often better served by the dedicated **Tempo trace waterfall** than a hand-crafted diagram.

### 2.2. A pretty panel cannot replace the observability foundation

A panel plugin is a **presentation layer**. It does not add missing instrumentation, generate missing trace IDs, make Prometheus data more complete, or fix Loki/Tempo retention and permissions.

Before picking a plugin, the foundational question must be: **“Does the data source actually provide the relationships and quantities the chart aims to show?”**

## 3. Turning visual wishes into testable requirements

Avoid vague requirements like “we need a modern, pretty dependency panel.” Specify **user tasks**, inputs, outputs, and verification criteria.

Example requirements for checkout:

| ID | Requirement | Verification method |
| --- | --- | --- |
| F1 | Display `checkout`, `payment`, `gateway` services and dependency edges | Nodes/edges match verified source data |
| F2 | Each edge displays RPS or a status from a defined measurement | Cross-check raw values in Explore |
| F3 | Clicking an edge opens related logs | Matches service/target, environment, and time range |
| F4 | Can jump from logs with `trace_id` to Tempo | Destination trace ID matches source record |
| F5 | Dashboard opens with Viewer permissions | Does not require edit/plugin-install rights |
| F6 | On missing data, displays “insufficient data” instead of turning green | Test missing/null/403/timeout states |
| F7 | 100 nodes/300 edges remain responsive within lab performance budget | Measure render time, memory, and interaction latency |
| F8 | Panel still works after Grafana upgrade and dashboard reload | Test target version in staging |

The node/edge counts and budget in F7 are **hypothetical PoC targets**, not default Grafana benchmarks.

### 3.1. Grouping requirements

- **Must-have:** non-negotiable for the goal; e.g., accurate data, viewer permissions, no leaked secrets.
- **Should-have:** helpful, workarounds acceptable; e.g., edge-group filtering.
- **Nice-to-have:** animations, custom icons, elaborate auto-layouts.
- **Non-functional:** compatibility, response time, maintainability, accessibility, exportability, recovery.

Separating tiers prevents picking a plugin for an impressive visual effect that **fails to solve incident investigation**.

### 3.2. Inputs and graphical semantics must align

| Visual form | Required data | Common mistake |
| --- | --- | --- |
| **Time series** | Timestamp + numeric series | Confusing sparse discrete values with continuous state |
| **Heatmap** | Distribution across groups/buckets over time | Reading colors as request counts when representing another density |
| **Sankey / flow** | Nodes, source, target, flow weights | Treating overlapping call chains as additive flows |
| **Topology / Node graph** | Node/edge lists with stable IDs | Inferring relationships from service names without data |
| **Flame graph** | Hierarchical/aggregated stack data in compatible format | Confusing a single request's trace waterfall with system-wide CPU profiles |
| **Specialized map** | Coordinate data and geographic metadata | Assigning fake locations or blindly inferring from IPs |
| **Logs/Table** | Event timestamp + message/fields | Forcing long log text into meaningless numbers |

**Conclusion:** data requirements matter more than plugin names. Without edge data, a network-drawing plugin cannot know which connections are real.

## 4. Evaluating rendering and interaction capabilities

Evaluate **features** against real operational scenarios, not catalog screenshots.

### 4.1. Displaying accurate data types and units

For any specialized plugin, check:

1. Does it accept **Time series**, **Table frames**, or **custom fields**?
2. Does it support multi-series queries and multiple queries with Ref IDs A/B/C?
3. Does it preserve labels like `service`, `environment`, `instance`, and needed metadata?
4. Are units—**seconds/milliseconds**, **0–1/0–100%**, requests/s, bytes—formatted accurately?
5. How are **Null, No data, NaN, and Inf** displayed?
6. Does it distinguish **last value**, **mean**, **peak**, and **sum over time**?
7. How does the chart behave when a source metric renames or adds a field?

A chart that fails to separate 0 from missing data can make a system with broken telemetry look “normal.” That is a semantic bug, not just a visual glitch.

### 4.2. Interactions supporting investigation

Useful interactions include:

- Hover/tooltip showing **raw value**, timestamp, and labels.
- Selecting a service/edge to open a detail dashboard or Explore.
- Filtering by environment/service without accidentally altering overall measurements.
- Highlighting failing objects while keeping surrounding relationships visible.
- Passing accurate time ranges when linking from panels using Relative time or Time shift.
- Preserving full trace IDs when jumping from logs to Tempo.
- Supporting keyboard navigation, readable labels, and status indicators beyond color alone.

**Never equate “clickable” with “accurate drilldown.”** A link that opens Grafana yet flips from `checkout-prod` to `checkout-staging`, or opens Loki on “Last 15m” instead of last week's incident window, is still a critical defect.

### 4.3. Choosing the right level of detail

A topology with hundreds of pods adds more noise than value on an overview dashboard. Define the right level:

- **Service-to-service** to understand overall dependencies.
- **Instance/pod** when investigating a specific target or rollout.
- **Endpoint/route** when errors concentrate on one API.
- **Trace** for a single request—never generalize all traffic from one trace.

Plugins may offer zoom and node grouping, yet **grouping rules** must still follow the operational question.

## 5. Checking “data accuracy before visual polish”: data frames and transformations

Grafana panels consume one or more **data frames** with fields, values, labels, and field configs. Plugins accept different shapes; some aggregate internally, while others demand exact field names.

Example for drawing service relationships:

```text
id     source     target          request_rate
e1     checkout   payment         120
e2     payment    payment-gateway 110
e3     checkout   inventory        75
```

This is a **conceptual data structure**. A specific plugin may expect `id`, `source`, `target`, or a different nodes/edges model. Do not assume this illustrative table loads directly into every plugin.

### 5.1. Example fetching edge data from Prometheus

Suppose instrumentation records client calls with `source_service` and `target_service` labels:

```promql
sum by (source_service, target_service) (
  rate(
    http_client_requests_total{
      environment="prod"
    }[5m]
  )
)
```

The output is **calls/s per service pair**, assuming the metric and labels exist. Feeding a topology/flow plugin may require:

1. Preserving both source/target labels.
2. Turning labels into fields via an appropriate transformation.
3. Creating stable edge IDs, not relying on row index.
4. Setting unit `requests/s` for weights and checking for negative/0/missing fields.
5. Reading the chosen plugin's input spec and comparing against actual **Panel inspect** output.

Never infer “unique user requests” from call rate when one request triggers multiple downstream calls; flow diagrams reflect **call traffic**, not necessarily end-user request counts.

### 5.2. Metrics and traces do not inherently share granularity

Prometheus provides aggregated numbers over labels/time. Loki provides log events/streams. Tempo provides traces and spans; one retrieved trace is not a stable time series representing all traffic.

To draw dependency diagrams from traces, verify the **service graph generator** or provided relationship dataset. Some deployments run span-to-metrics pipelines, yet **installing a panel plugin alone does not activate that pipeline**.

### 5.3. Inspecting transformations and joins carefully

- **Labels to fields:** converts labels to columns when the query retains labels.
- **Organize fields:** renames, reorders, and hides unnecessary fields.
- **Join by field:** valid only with a shared key and matching semantics.
- **Reduce:** drops the time dimension; pick Last/Mean/Max deliberately.
- **Add field from calculation:** creates derived fields within compatible data.

If a transformation strips `source` or `target`, the plugin may render empty. If Join keys solely on `service` when `service + environment` is required, the diagram can wire production into staging.

## 6. Version compatibility: verify before judging looks

A panel plugin built for one Grafana generation may not run reliably on your current Grafana version. Compatibility must be verified against **actual deployment configs**, not just “it installed.”

### 6.1. Versions to log on the evaluation sheet

| Component | Example record | Why needed? |
| --- | --- | --- |
| **Grafana server** | Exact environment version and patch | Runtime and APIs the plugin relies on |
| **Panel plugin** | ID, version, release source | Pinpoints exact artifact under evaluation |
| **Data source plugin** | Prometheus/Loki/Tempo or other plugin, version if applicable | Inputs and query capabilities |
| **Deployment** | Self-hosted, managed/Cloud, container/Kubernetes | Plugin installation rights and platform constraints |
| **Browser** | Organization-supported browsers | Rendering, fonts, WebGL/SVG if used |
| **Dashboard JSON schema** | Dashboard file and plugin-specific fields | Import/migration risk |
| **Plugin runtime/API** | Compatibility per author documentation | Legacy APIs may be removed |
| **License and release plan** | Applicable license, commercial support if any | Usage terms and support level |

Never guess version compatibility from a plugin's name. Check **metadata, compatibility ranges, release notes, and a test run on the target Grafana version**. Minimum version specs state expectations; they do not guarantee every interaction was tested with your data sources and dashboards.

### 6.2. Legacy plugins are strong screening red flags

Plugins relying on outdated frontend APIs, legacy frameworks, or unsupported install mechanisms risk breaking during Grafana upgrades. For example, a plugin built on older AngularJS technology is a **major compatibility red flag** to scrutinize closely, especially on modern Grafana versions.

Check concrete evidence:

- Does the plugin have recent releases supporting your current and target versions?
- Are there migration guides or open compatibility issues?
- Has the author marked it deprecated or end-of-life?
- Are binaries/packages, frontend bundles, and signatures compatible with your environment?
- Do saved plugin options inside dashboards survive upgrades cleanly?

“It renders on a developer's laptop” is not production-ready without testing in **staging mirroring the live environment**.

### 6.3. Signatures and plugin installation policies

Grafana uses **plugin signing and verification** to validate package provenance/integrity per platform policy. When evaluating third-party plugins:

1. Check whether the plugin is validly signed and permitted by governance.
2. Check distribution method: catalog, internal package repo, container image build, or controlled pipeline.
3. Never propose **disabling signature checks just for a quick PoC** in production.
4. For internal plugins, follow organizational signing/distribution workflows.
5. On managed Grafana services, check the **allowed plugin list** and installation eligibility first; never assume self-install access.

**A signature does not guarantee vulnerability-free code.** It is a supply-chain provenance/integrity control that must pair with security review and patching policies.

### 6.4. Version matrix to test

Build at least this matrix:

| Grafana | Plugin | Data source | Expected result |
| --- | --- | --- | --- |
| Current running version | Candidate plugin version | Current sources | All must-have use cases PASS |
| Upcoming staging upgrade version | Same plugin | Target sources | No panel/API errors |
| Upcoming staging upgrade version | Newer plugin version (if any) | Target sources | Old dashboards migrate cleanly |
| Supported rollback version | Rollback plugin version | Compatible sources | Imported dashboard still runs |

You don't need to test every hypothetical combination in the world—test the combinations **your organization actually runs and plans to roll out**.

## 7. Security and governance: plugins are code running inside dashboards

A panel plugin is not a passive image. It executes frontend code and can interact with data frames, dashboard context, links, and platform-exposed APIs.

### 7.1. Security checklist

- **Provenance:** publisher, official repo/package, verified signatures and checksums per policy.
- **Security maintenance:** vulnerability disclosure policy, dependency updates, issue response times.
- **License and terms:** commercial usage, redistribution, and support rights.
- **Permissions and data:** does the plugin read sensitive fields, exfiltrate data to external endpoints, or load third-party assets?
- **HTML/Markdown:** does the plugin safely render untrusted content like log messages?
- **Data links:** are targets controlled, with no tokens/passwords in URLs?
- **CSP, CORS, and network:** would it force relaxing existing browser/server controls?
- **RBAC/tenant isolation:** could viewers pivot from the dashboard to unauthorized data?
- **Auditability:** if something breaks, can you trace plugin version, config, and recovery steps?

If a plugin demands weakening security controls, adding an unmanaged proxy, or sending production data to unapproved external services, that can be an **automatic disqualifier** regardless of high feature scores.

### 7.2. Do not confuse filters with authorization

A dashboard variable `$environment` merely helps select query scope. It does not prevent a viewer from querying another environment unless backend permissions block it. Likewise, a field override “hiding” a token column is not data protection: the values may still reach the browser.

Extended plugins **must respect Grafana and data source permissions**, never bypassing authentication to “avoid 403 errors.”

### 7.3. Avoid plugins creating uncontrolled secondary data

Suppose a panel supports image exports, JSON downloads, or pushing data to an external endpoint. Verify:

- Could exports contain personal data or sensitive logs?
- Where is exported data stored, and for how long?
- Who can download it, and is there an audit trail?
- Are query strings or trace IDs sent to unapproved domains?

An “easy share” button is only helpful if it aligns with data policies and incident processes.

## 8. Performance: measure against real operational scenarios

A plugin may feel snappy with 10 nodes yet freeze the browser at 1,000 nodes and frequent refreshes. Separate **data-fetching cost** from **frontend rendering cost**.

```mermaid
flowchart LR
  A["Queries in Prometheus / Loki / Tempo"] --> B["Network and Grafana data source layer"]
  B --> C["Data frames + transformations"]
  C --> D["Panel plugin rendering"]
  D --> E["Browser: interact, hover, click, resize"]
```

### 8.1. Minimum measurements during PoC

| Metric | How to observe | Why important? |
| --- | --- | --- |
| **Query latency** | Query Inspector / source metrics | Separates slow queries from slow plugins |
| **Time to panel render** | Measure dashboard load in test environment | Directly affects on-call responders opening dashboards |
| **Interaction responsiveness** | Click/hover/zoom/filter at target node scale | Determines usability during live triage |
| **Browser CPU/memory** | Approved browser diagnostics | Prevents tab lag or crashes |
| **Load increase on refresh** | Compare refresh cadence and query volume | Avoids overloading backends |
| **Payload size** | Frames, series, nodes/edges, rows | Pinpoints bottlenecks |
| **No data/error resilience** | Trigger failed/timed-out queries | Panel must not show unexplained blank white space |
| **Resizing and multi-panel load** | Open production-like multi-panel dashboard | Never evaluate only a solo full-screen panel |

### 8.2. Testing across data scale tiers

An **illustrative** test load matrix:

| Tier | Nodes | Edges | Refresh | Goal |
| --- | ---: | ---: | --- | --- |
| Small | 10 | 20 | 60 seconds | Config and tooltips |
| Medium | 100 | 300 | 30 seconds | Daily on-call load |
| Large | 500 | 1.500 | 30 seconds | Behavior as system grows |

These are suggested test sizes; real limits depend on traffic, client hardware, internal SLAs, and query policies. A plugin passing the Small tier yet failing Medium should not be accepted for a dashboard expected to map 100 services.

### 8.3. Never trade data meaning for speed blindly

Trimming data to only top-RPS edges speeds up rendering, yet hides **low-traffic edges with severe errors**. Scope filters intentionally around the operational question and state explicitly when a chart shows only `top-N` by a specific criterion.

When downsampling or aggregating, test effects on spikes, missing-data indicators, and trace links. **Optimization must never silently alter measurement definitions.**

## 9. Plugin maturity and maintainability

Do not check only whether a plugin “can be downloaded.” Ask **who is accountable when it breaks?**

### 9.1. Signs of healthy maintenance

- Identifiable maintainer or publishing organization.
- Clear docs for installation, configuration, input data frames, and examples.
- Release notes and semantic versioning/migration guides where needed.
- Issue responsiveness aligned with team needs.
- Tests/CI or compatibility verification across supported Grafana versions.
- Vulnerability disclosure policy and dependency patching.
- Explicit license suited for intended use.
- Clear roadmap tracking Grafana API/plugin model changes.

GitHub stars or download counts cannot substitute for these criteria. Popularity is a hint; **support quality inside your environment** determines maintainability.

### 9.2. Warning signals

| Signal | Potential impact | Mitigation |
| --- | --- | --- |
| Stale releases, open compatibility issues | Breaks during Grafana upgrades | PoC on target version, require support commitment, or reject |
| Relies on legacy frontend APIs | Panel breaks when platform changes | Check deprecation/migration path |
| Undocumented data format | High integration and troubleshooting cost | Require examples or build verified spec |
| Unclear license/provenance | Legal and supply-chain risk | Block production use until clarified |
| Solo maintainer with no succession plan | Low bus factor | Consider owned internal fork or pick another option |
| Requires fragile external config | Environment drift and hard rollbacks | Put in IaC/provisioning and rehearse recovery |
| Fails to render when source returns null | Risk of masking telemetry outages | Test missing/error states; add fallback or reject |
| Calls external web services | Reliability and data-leak risk | Vet endpoints, contracts, retention, offline fallback |

### 9.3. Who takes ownership?

A production plugin requires:

- **Functional owner:** explains which operational questions the panel answers.
- **Technical owner:** manages installation, upgrades, rollbacks, and security checks.
- **Data owner:** maintains metric/log/trace definitions and field accuracy.
- **Incident procedure:** lists dependent dashboards, alert contacts, and fallback visualizations.

If “who fixes it when the dashboard stops rendering?” gets “don't know,” the plugin isn't ready for production.

## 10. Total cost of ownership: free plugins still have costs

**Zero download/install price does not mean zero TCO.** Evaluate the full lifecycle cost borne by the organization.

A simple model:

\[
TCO = C_{\text{license}} + C_{\text{integration}} + C_{\text{testing}} + C_{\text{operations}} + C_{\text{upgrades}} + C_{\text{incidents}} + C_{\text{exit}}
\]

Where:

- `C_license`: license/subscription/support fees, if any.
- `C_integration`: data normalization, transformations, panel setup, data links.
- `C_testing`: accuracy, performance, security, accessibility, and compatibility tests.
- `C_operations`: config management, monitoring, support, triage.
- `C_upgrades`: regression checks after Grafana/plugin/data source updates, fixing breaking changes.
- `C_incidents`: recovery effort when the plugin breaks or stops rendering.
- `C_exit`: migrating dashboards and displays elsewhere upon retirement.

### 10.1. Illustrative one-year cost comparison

Assume an internal labor rate of **50 USD/hour** (a training assumption, not market pricing), excluding licenses, infrastructure, or storage costs.

| Cost item | Built-in panel | Third-party panel |
| --- | ---: | ---: |
| Initial integration | 4 hours | 12 hours |
| Initial testing | 0 extra hours | 8 hours |
| Ongoing upkeep | 1 hr/mo × 12 = 12 hours | 4 hr/mo × 12 = 48 hours |
| Upgrade/incident buffer | 1 hour | 6 hours |
| **Total effort/year** | **17 hours** | **74 hours** |
| **Annual labor cost** | **850 USD** | **3,700 USD** |

All figures above **solely illustrate the calculation method**, not real benchmarks or product pricing. Production realities vary widely: built-in solutions still have upkeep, commercial plugins with strong vendor support can cut maintenance hours, and custom plugins can deliver value far exceeding cost.

Also weigh **opportunity cost**: if a panel cuts incident triage from 30 minutes to 5 minutes, measure that gain across representative incidents rather than one staged demo.

### 10.2. Quantifying benefits as well

| Expected benefit | Appropriate measurement |
| --- | --- |
| Faster drilldown | Time from anomalous panel to matching log/trace |
| Fewer environment mistakes | Frequency of links opening wrong service/env/time range |
| Faster dependency isolation | Share of shifts identifying affected service/edge accurately |
| Shorter onboarding | Time for newcomers to read dashboards and explain metrics |
| Fewer panels/tabs opened | Interaction steps in a triage scenario |
| Operational stability | Plugin error counts and recovery time post-upgrade |

Never measure value merely by node count or vibrant colors. **Reduced time and fewer errors in operational decisions** are what matter.

## 11. Two-tier selection: hard gates and weighted scoring matrix

A solid scoring matrix puts **disqualifying gates** first. Never let a plugin with unacceptable data or security risks “win” just for pretty visuals.

### 11.1. Tier 1 — Hard gates

A candidate must satisfy:

1. Can be legally installed/used within deployment model and organizational policy.
2. Compatible—or backed by a credible compatibility plan—with **current and upcoming Grafana versions**.
3. Requires no policy-violating signature or security bypasses.
4. Leaks no sensitive data; honors viewer permissions and tenant isolation.
5. Backed by real data and frame shapes needed for accurate rendering.
6. Never silently turns **No data** into “Healthy”.
7. Has clear ownership, rollback capability, or a fallback alternative.

If **any hard gate fails**, the option is disqualified from production regardless of Tier 2 score.

### 11.2. Tier 2 — Weighted scoring

Once past Tier 1, score each criterion from **1 (very weak) to 5 (very strong)**:

| Criterion | Weight | What is assessed |
| --- | ---: | --- |
| Feature & data fit | 25% | Accurately supports workflow and frame types? |
| Version compatibility | 20% | Runs cleanly on current, target upgrade, and data sources? |
| Security & governance | 15% | Provenance, permissions, license, sensitive data handling? |
| Performance & UX | 10% | Render speed, interactivity, data scale, accessibility? |
| Maintenance & ownership | 15% | Release cadence, tests, docs, clear maintainer? |
| Portability / replaceability | 10% | Export, fallback, low lock-in, recovery if removed? |
| Total cost of ownership | 5% | Realistic lifecycle TCO? |
| **Total** | **100%** | |

Formula:

\[
\text{Total score}/5 = \sum_i \frac{w_i \times s_i}{100}
\]

Where `w_i` is percentage weight and `s_i` is score 1–5. Higher totals indicate stronger fit **among options that passed all hard gates**.

### 11.3. Example scoring three options

Suppose in a PoC before full external verification, a team scores options as:

| Criterion (weight) | Native visualization | Third-party panel | Custom-built panel |
| --- | ---: | ---: | ---: |
| Functionality (25%) | 4 | 5 | 5 |
| Version compat (20%) | 5 | 3 | 2 |
| Security (15%) | 5 | 3 | 2 |
| Performance (10%) | 5 | 4 | 3 |
| Maintenance (15%) | 5 | 2 | 1 |
| Portability (10%) | 5 | 2 | 1 |
| Cost (5%) | 5 | 3 | 1 |
| **Weighted score / 5** | **4,75** | **3,35** | **2,55** |

These are **hypothetical scores to illustrate the method**, not ratings of any real plugin. Here, native visualization wins **provided it truly passes all hard gates**.

If native visualization **lacks a mandatory capability** such as a required graph interaction where workarounds are unacceptable, it is **eliminated at Tier 1**—its `4.75` score cannot override a hard gate failure.

### 11.4. Sensitivity to weights

An SRE team may weight security and maintenance higher; a geospatial analytics team may prioritize map interaction; teams restricted by Managed Grafana plugin allowlists face different constraints than self-hosted deployments. Therefore:

- **Publish weights before tallying results** to avoid gaming decisions.
- Document evidence behind every score rather than guessing by gut feel.
- When two options tie closely, extend the PoC around uncertain criteria instead of debating opinions.
- Separate **mandatory** from **optional** features so flashy extras never mask critical gaps.

## 12. PoC workflow: test with real data and target versions

**A PoC is not “install it and see a picture.”** It is a small experiment with explicit pass/fail criteria.

### 12.1. Pre-PoC setup

Document:

- **Use case:** who uses the panel, during which shifts, to make which decisions?
- **Grafana runtime:** version, deployment mode, auth, and plugin policy.
- **Plugin:** ID, source, version, license, docs, signer, release notes.
- **Data sources:** Prometheus/Loki/Tempo, UIDs, permissions, test time range.
- **Dataset:** one normal case, one error case, one missing-data case.
- **Baseline:** how many steps are needed using built-in panels alone?
- **Acceptance thresholds:** concrete targets for functionality, performance, and reliability.

Never test unvetted plugins directly with production admin credentials. Use **staging or an approved test environment** with simulated or policy-compliant sanitized data.

### 12.2. Suggested test suite

| Category | Test case | PASS when |
| --- | --- | --- |
| **Functional** | 3 services and 2–3 edges | All nodes/edges, names, and units render accurately |
| **Labels** | Two environments sharing service names | Never cross-connects prod and staging |
| **Missing data** | One edge lacks samples | Never renders as a healthy connection |
| **Magnitude** | Edges at RPS = 0, 5, 500 | Weights and tooltips use accurate units |
| **Drilldown** | Click two different edges | Target receives matching source/target/time range per edge |
| **Traces** | Log with `trace_id` | Opens exact Tempo trace when data exists |
| **Access** | Viewer restricted to one tenant | Clicking links cannot bypass tenant limits |
| **Performance** | Load up to target scale | Meets team render-time and memory budgets |
| **Compatibility** | Import dashboard on target version | Config preserved without blank panels |
| **Rollback** | Remove plugin in staging and switch to fallback | Critical on-call dashboard remains usable |

### 12.3. Comparing against baseline

Run the exact same scenario:

> “Identify which downstream service caused checkout 5xx to rise between 14:00–14:20, then open related logs and traces.”

Measure both paths:

- **A:** Time series + Table + Explore using existing data links.
- **B:** Extended topology/flow panel + drilldown.

Compare **time to resolution, click count, context errors, and newcomer clarity**. If B isn't faster than A or fails to add verifiable evidence, the case for adding a plugin weakens sharply.

### 12.4. Finalizing the PoC decision

The PoC report should record **PASS / FAIL / N/A** per requirement, known limits, plugin version, test date, environment, and owner. Never cover up a permission bug or time-range mismatch with a pretty chart screenshot.

## 13. Deployment, configuration, and upgrade lifecycle

Once selected, treat a plugin as a **production dashboard dependency**.

### 13.1. Components that must be version-managed

| Component | Recommended management | Purpose |
| --- | --- | --- |
| Grafana server/image | IaC or deployment config | Reproducible runtime |
| Plugin artifact/version | Image build, catalog, or controlled install pipeline | Prevents node version drift |
| Plugin configuration | Config/provisioning supported by plugin and Grafana | Environment recovery |
| Dashboard JSON | Git/version control and dashboard provisioning | Preserves panel types, options, targets |
| Data sources/UIDs | Provisioning or source config management | Prevents broken source references |
| Variables, data links | Dashboard JSON / related config | Preserves drilldown context |
| Rollback guide | Operations runbook | Recovery when upgrades fail |

Not every plugin supports identical **provisioning mechanisms** or stores all state inside dashboard JSON. Check **plugin and platform docs**. If a plugin stores extra resources outside dashboards, give those resources ownership and backups too.

### 13.2. Dashboard JSON references plugin types

Dashboards store visualization type IDs and plugin-specific options. Opening that dashboard where **the plugin isn't installed** yields visualization unavailable/unknown errors or unrendered panels depending on version.

Hence, **exporting dashboard JSON without the plugin artifact** is not a complete backup. Maintain a dependency inventory mapping which dashboards require which plugins, versions, and data sources.

### 13.3. Safe upgrade workflow

1. **Inventory:** list dashboards using the plugin and associated versions.
2. **Release review:** read Grafana/plugin/data source release notes for API changes.
3. **Staging:** stand up the target version combination.
4. **Regression tests:** query accuracy, null/No data, mappings, links, browsers, performance.
5. **Security review:** inspect updated packages, dependencies, and permissions.
6. **Deployment:** follow approved change-control with active monitoring.
7. **Post-deploy validation:** open critical dashboards as Viewer and check sample scenarios.
8. **Rollback on failure:** restore the prepared compatible Grafana/plugin/dashboard bundle.

**Do not roll back only the dashboard JSON** if the root cause sits in the runtime or plugin package; restore versions as a **compatible unit**.

### 13.4. Plan for plugin abandonment

An unmaintained plugin is a dependency requiring periodic review:

- Can we revert to a **native panel** without losing critical workflows?
- Can we swap in a better-maintained plugin?
- Would an internal fork be viable, and which team owns it?
- Can we keep intermediate data structures independent of proprietary schemas?
- Do on-call responders have documented fallback paths in Explore?

Drafting an **exit plan before deep coupling** is almost always cheaper than scrambling after a Grafana upgrade breaks panels.

## 14. Three real-world selection scenarios

### 14.1. Scenario A — Latency distribution heatmap

**Goal:** view request duration distribution by bucket over time and spot tail shifts.

**Candidates:** built-in Heatmap in your running Grafana version, or a third-party distribution chart plugin.

**Data:** structured histogram source, e.g., Prometheus buckets; for classic histograms, remember `le` represents cumulative bucket upper bounds.

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Pretty plugin colors do not mean bucket inputs are formatted properly. Verify the **format expected by Heatmap**, how cumulative buckets convert to per-bucket counts, `seconds` units, and query/transformation outputs. If built-in meets needs, installing a plugin purely for another color palette rarely justifies extra dependency overhead.

**Suggested decision:** try the built-in panel first; evaluate a plugin only for a **critical interaction/encoding requirement** unmet natively and confirmed via PoC.

### 14.2. Scenario B — Flow diagram `checkout → payment`

**Goal:** view dependencies and click a connector to investigate HTTP 5xx/latency.

**Candidates:** built-in Node graph, third-party Sankey/topology plugin, or a separate workflow-built diagram.

**Minimum data:** nodes/edges with stable IDs, source/target services, metrics, and environment labels. If metric sources lack these relationships, build **instrumentation/service-graph pipelines** before picking a renderer.

**Decision criteria:**

- Does native Node graph provide sufficient layout, tooltips, and click links?
- Does a new plugin add essential filtering, edge labels, grouping, or layouts?
- Do data frame conversions stay stable across Grafana upgrades?
- Do links to Loki/Tempo preserve exact service/time/trace?
- Does the diagram stay legible with 10x more edges?

If you only need dependency health checks, **Table + data links + Time series** costs far less. A topology plugin pays off only if it demonstrably cuts time-to-isolate during incidents.

### 14.3. Scenario C — Viewing traces and profiles

**Goal:** pinpoint the slowest span in a trace or CPU hotspots from a profiler.

Distinguish:

- **Trace waterfall** for **one specific trace** from Tempo, showing span start times and durations.
- **Flame graph** for **stack/profile data** when supported by source and Grafana.
- **Time series** for aggregated latency metrics across many requests.

A Flame graph plugin cannot turn log lines or p95 numbers into stack data. If the source doesn't emit profiles in the expected format, solve **data collection and transformation** first.

**Suggested decision:** use the built-in trace/profiling experience supported by your deployment first; add plugins only after validating inputs and specific analytical needs.

## 15. Troubleshooting when an extended panel fails: isolate the right layer

A blank panel can stem from **data**, **configuration**, or **plugin runtime**. Check in order instead of blaming “broken plugin” prematurely.

### 15.1. Inspection workflow

1. **Verify source:** run the query in Explore. Does data exist for that data source, time range, and labels?
2. **Verify data frame:** check Panel inspect / Table view if available; do field names/types/labels match the plugin's schema?
3. **Verify transformations:** did any step rename/drop source/target IDs, or did a join multiply rows?
4. **Verify options:** are data links, field mappings, units, and plugin-specific options saved and read cleanly?
5. **Verify version:** is the plugin ID/version installed and permitted? Are Grafana version/APIs compatible?
6. **Verify browser/runtime:** are there render errors, missing assets, or CSP/resource-loading blocks?
7. **Verify permissions:** do viewer and editor differ on data source, folder, or tenant access?
8. **Compare against baseline:** does the same data frame render in Table/Time series?
9. **Check staging:** did the failure begin right after an upgrade?
10. **Use fallback:** for on-call dashboards, switch to standard panels while the plugin is repaired.

### 15.2. Quick troubleshooting table

| Symptom | Common cause | Action |
| --- | --- | --- |
| Panel type missing | Plugin uninstalled/disallowed or wrong runtime | Check inventory, signature, deployment config |
| Panel opens blank | Empty query or frame doesn't match schema | Explore, inspect fields, fix transformations |
| Nodes show without edges | Missing source/target, unstable IDs, renamed fields | Inspect required input frame schema |
| Edge link opens wrong service | Pulling label from wrong row or hardcoded target | Test two distinct edges and inspect generated URLs |
| Metric shows wrong unit | Plugin ignores field config or query uses wrong scale | Compare raw values with tooltip/unit |
| No data colored as OK | Plugin/value mapping mishandles null | Remove unsafe default; keep Unknown |
| UI sluggish with many nodes | O(n²) layout/render or excessive edges | Measure frame/query/render; group/limit transparently |
| Stops rendering after upgrade | Breaking API change or outdated plugin | Staging regression, compatible upgrade, or rollback |
| Imported dashboard reports plugin missing | Target lacks matching plugin type/version | Add dependency or use fallback |
| Viewer sees 403 while Editor sees data | Differing data source/tenant permissions or link scope | Fix source permissions per policy; never embed tokens |
| Text/log causes render failure | Untrusted payload or wrong field type | Check sanitization and cell types |
| Works in PoC, loses config after deploy | Plugin options not durably managed | Move config into supported provisioning/IaC |
| License change restricts features | Updated terms or plugin edition | Audit license before upgrading |
| Unverified plugin appears after restore | Unpinned artifact; dashboard only saved type | Pin packages/versions/signatures in inventory |

## 16. Lab exercise: evaluating a topology panel for checkout

**Hypothetical context:** An organization runs Grafana with Prometheus, Loki, and Tempo. Operations wants to replace part of a metrics dashboard with a **dependency diagram** to investigate checkout failures faster.

**Lab task:** evaluate one **native option** and one **extended panel option** (only if permitted by the environment), build a decision matrix, and draft a rollback plan. Installing unapproved plugins is not required. If your environment forbids third-party plugins, use provided docs/demos and record **`N/A` for runtime checks that cannot run**, never faking test results.

### Step 1 — Define the question and baseline

Write the question: “When checkout 5xx increases, which dependency is affected and in how many steps can we open related logs/traces?”

Measure the baseline path: Error rate Time series → pick service/time → Loki Explore → log with trace ID → Tempo. Record step counts and potential context mistakes. Do not test against live incidents; use an approved lab dataset.

### Step 2 — Snapshot the environment with **configuration metadata**, not sensitive data

Record:

| Field | Lab value |
| --- | --- |
| Grafana version/deployment | … |
| Candidate native visualization | … |
| Candidate plugin ID/version/source | … |
| Plugin signature/trust policy | … |
| License and owner | … |
| Data source UID/types | … |
| Browser and performance budget | … |
| Dashboard UID and time range | … |

Never record tokens, passwords, or credentials in evaluation sheets.

### Step 3 — Check data shape

Test PromQL `http_client_requests_total` from Section 5.1 if real; otherwise use a fitting edge metric from your environment. Verify:

- Are source and target labels present?
- Are nodes/edges complete?
- Are timestamps, requests/s, and environment labels accurate?
- Could duplicate series cause double-counting?
- Are edges missing or targets absent?

Without relationship data, **you cannot score real-world plotting accuracy**; log missing instrumentation as a use-case blocker rather than installing a plugin to fix it.

### Step 4 — Test the native option

Use the appropriate built-in visualization in your Grafana version. Transform data into the schema that visualization expects, configure labels and data links, and test a `checkout → payment` path.

Record functional scores and honest limitations: layout may fall short of wishes, yet if drilldown already works accurately, it avoids introducing new dependencies.

### Step 5 — Test an approved extended panel

Run only if the plugin is organization-approved and the test environment is isolated safely.

1. Verify source/version/signature/license.
2. Install via approved staging workflow.
3. Feed the exact same dataset as the native option.
4. Test null/No data, hover, edge selection, and links.
5. Measure render and interaction times at 10/100/500 nodes if datasets/tests allow.
6. Test save/reload, import/export, and target Grafana upgrade version.
7. Document external dependencies and extra operational runbooks needed.

### Step 6 — Score hard gates and weighted matrix

Apply Section 11 tables. **Never use weighted points to push through an option that failed a security/version gate.** For any score below 5, note reasons and evidence (non-sensitive screenshots, test results, verified release notes).

### Step 7 — Plan deployment and fallback

If the plugin passes PoC:

- Pin Grafana/plugin/dashboard/config versions.
- Maintain a fallback dashboard using Table/Time series/Explore.
- Test viewer permissions, null/error states, and links on staging.
- Assign owner, failure detection, and rollback steps.
- Schedule compatibility reviews prior to every Grafana upgrade.

If the plugin fails, document the **do-not-deploy decision**, remaining native alternative, and revisit triggers.

### Step 8 — Decision report template

```text
Use case: Investigating checkout -> payment dependency
Environment: [Grafana version / deployment]
Data sources: [Prometheus/Loki/Tempo in target environment]
Native candidate: [name + verified capabilities]
Plugin candidate: [ID/version/source/license or N/A]

Hard gates:
- Data frame correctness: PASS / FAIL
- Version compatibility: PASS / FAIL / NOT TESTED
- Signature/security: PASS / FAIL
- Permissions and tenant isolation: PASS / FAIL
- Missing-data behavior: PASS / FAIL
- Owner and rollback: PASS / FAIL

Weighted scoring: [score table + evidence]
PoC observations: [queries, timings, links, performance]
TCO estimate: [assumptions + review period]

Decision: NATIVE / THIRD-PARTY / CUSTOM / DEFER
Reasons: [requirement fit + trade-offs]
Owner: [team]
Fallback: [how to open metrics/logs/traces if panel breaks]
Revisit when: [version upgrade / use-case shift / data source change]
```

**Completion criteria:** a reasoned, evidence-backed, repeatable decision; adopting a new plugin is not required for success.

## 17. Self-check questions

**Question 1.** A free plugin has a slick demo, yet lacks a maintainer and verified compatibility with your target Grafana version. Should it score 5/5 and go to production?

*Answer:* No. It must clear hard gates on version compatibility, security, and ownership. Zero license cost does not eliminate maintenance or incident risk.

**Question 2.** A dashboard JSON imports cleanly yet shows “plugin not found.” Is the JSON file alone enough to restore the dashboard?

*Answer:* No. Dashboards reference plugin types; you also need compatible plugin packages/versions (or a fallback), plus data sources and related configs.

**Question 3.** A plugin draws `checkout → payment` edges from a metric containing only checkout's total RPS, with no target label. Can the structure be trusted?

*Answer:* No. Relationship data is missing. You need genuine edge sources, such as properly instrumented client calls or service-graph metrics.

**Question 4.** A panel offers direct Loki links, yet drops the panel's time shift. Does it pass drilldown checks?

*Answer:* No. Destinations may open the wrong time period. Verify active data timeframes and passed URL parameters.

**Question 5.** A plugin scores 5/5 on features yet requires relaxing signature verification in violation of policy. Can the scoring matrix justify accepting that risk?

*Answer:* No. That is a disqualifying hard gate; either comply with policy or pick another option.

**Question 6.** Why compare an extended panel against native panels + Explore?

*Answer:* To prove the plugin adds real value to incident workflows rather than changing aesthetics while adding dependency risk.

**Question 7.** If a plugin lags at 500 nodes, is filtering down to the top 20 highest-volume edges always enough?

*Answer:* Not necessarily. Measure bottlenecks across query/transform/render, document filtering rules, and check whether low-traffic, high-error edges get hidden.

**Question 8.** Who owns accuracy of the error rate rendered by a plugin?

*Answer:* The data/metric/query owner verifies the measurement; the plugin owner ensures values/units render accurately. Correctness is a shared responsibility, not guaranteed automatically by the plugin.

## 18. Pre-approval checklist for extended panels

Use this list in technical review:

1. **Need:** does the plugin solve a task not reasonably achievable with built-in panels?
2. **Data model:** do input fields/labels/timestamps truly exist in the required schema?
3. **Semantics:** are units, aggregations, null/No data, 0, and errors preserved faithfully?
4. **Compatibility:** tested across current and upcoming Grafana/plugin/data source versions?
5. **Provenance:** do packages have verified sources, versions, and signatures per policy?
6. **License:** do usage and distribution comply with license terms?
7. **Security:** sends no sensitive info outward and requires no auth bypass?
8. **Permissions:** tested Viewer access and tenant isolation?
9. **Drilldown:** clicking two different objects opens matching service/time/trace?
10. **Usability:** legible during live on-call shifts, not just small demos?
11. **Accessibility:** clear labels, tooltips, and symbols rather than color alone?
12. **Performance:** measured query, transform, and browser render at target scale?
13. **Refresh:** sustains expected dashboard cadence without overloading backends?
14. **Maintenance:** assigned owner and schedule to track releases/issues/security?
15. **TCO:** accounts for integration, regression testing, upgrades, incidents, and exit?
16. **Distribution:** package/version pinned consistently across instances?
17. **Provisioning:** are dashboards, data sources, and plugin configs recoverable?
18. **Rollback:** rehearsed recovery or fallback dashboard?
19. **Evidence:** PoC sheet records PASS/FAIL/N/A, not just screenshots?
20. **Decision:** rationale for adopting or rejecting documented, with a review date?

## 19. Summary

**Extended panels** bring value when they enable **viewing and interacting with data** in ways built-in visualizations cannot adequately address. Still, evaluation must begin with **the operational question and available data**, pass hard gates on **version compatibility, security, permissions, and ownership**, and only then weigh benefits, performance, and total maintenance cost.

The right mindset is **native-first, evidence-first, maintainability-aware**: test standard panels, transformations, and Explore first; adopt third-party or custom-built panels only for verified needs; always test with real data frames, null/error states, realistic object counts, and your target production Grafana version. Finally, maintain inventories, provisioning, upgrade plans, and rollback procedures so dashboards keep guiding on-call responders from **metrics to logs and traces**, even if a UI dependency fails.

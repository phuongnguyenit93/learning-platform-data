# Using Text and Dashboard list to provide context and navigation

## Learning objectives

After this lesson, learners can:

- Explain why a Grafana dashboard needs **context and navigation paths** alongside metric, log, and trace charts.
- Use the **Text panel** to document dashboard goals, metric definitions, data scope, troubleshooting instructions, runbook links, and telemetry quality caveats.
- Use the **Dashboard list panel** to guide users to related dashboards via search, folders, tags, starred items, or recently viewed lists according to version capabilities.
- Distinguish Dashboard list from **dashboard links**, **panel links**, and **data links**, picking the right navigation mechanism for each task.
- Design a structured, usable “observability entry page” that leaks no sensitive data and creates no false impression about access permissions.
- Verify links, time ranges, dashboard variables, UIDs, permissions, and behavior when dashboards are managed via provisioning.

## 1. Dashboards are not just places to drop charts

When operating systems, dashboard viewers usually need to answer three questions in order:

1. **Which system and environment's data am I looking at?**
2. **What do these numbers mean, and what should I do when they look abnormal?**
3. **Which screen should I open to investigate deeper?**

A Time series can show HTTP 5xx rising and a Stat can flag high p95 latency, yet neither explains the **error definition**, **SLO**, **units**, **owner**, or **path to logs and traces**. Dashboards can also pack many links without showing which link to open first.

Grafana provides two helpful visualizations for this job:

- **Text panel:** displays author-written explanations and guidance, typically in Markdown or another mode supported by your version.
- **Dashboard list panel:** lists dashboards users can discover or open based on configured filter/list rules.

They do not replace PromQL/LogQL/TraceQL queries, yet turn scattered panels into **a decision-making flow**. In this Grafana dashboard design module for Prometheus, Loki, and Tempo, this is the UI layer bridging *signals* to *actions*.

## 2. Comparing Text panel and Dashboard list

| Aspect | Text panel | Dashboard list panel |
| --- | --- | --- |
| **Purpose** | Explain, guide, describe context | Discover and open related dashboards |
| **Primary data** | Author-entered content | Grafana dashboard metadata visible to the current viewer |
| **Typically shows** | SLI/SLO notes, runbooks, caveats, links, procedures | Dashboards filtered by search/tags/folder or personalized lists |
| **Dynamic behavior** | Mostly static text; some modes interpolate dashboard variables | Results change with existing dashboards, metadata, permissions, and viewer |
| **When to update** | When metric definitions, procedures, owners, or links change | When search/tag/folder strategy or list settings change |
| **What it cannot do** | Cannot execute runbooks or guarantee healthy telemetry | Cannot replace instructions or grant dashboard permissions |

A clean structure for an observability landing page:

~~~mermaid
flowchart TD
    A["Observability Overview Page"] --> B["Text: scope, SLOs, caveats, and runbook"]
    A --> C["Metrics: Error rate, traffic, latency"]
    A --> D["Dashboard list: related dashboards"]
    C --> E["Explore Prometheus: verify queries"]
    D --> F["Detailed checkout dashboard"]
    D --> G["Logs and traces dashboard"]
    F --> H["Explore Loki: logs by time/service"]
    G --> I["Explore Tempo: trace queries and trace ID"]
    B --> J["Runbook and on-call contact channel"]
~~~

What matters is that **users know when to read instructions, when to compare metrics, and when to jump to detail pages**. Never add Text or Dashboard list panels merely to fill empty grid space.

## 3. What information belongs in a Text panel

A Text panel delivers the most value when it helps viewers **interpret charts accurately** or take the **next operational step**.

### 3.1. System context and scope

A brief intro should state:

- Service: e.g., `checkout`.
- Environment: `production`, `staging`, or currently selected variable.
- Data sources: Prometheus for metrics, Loki for logs, Tempo for traces (if configured).
- Observation window: dashboard time picker; note explicitly if any panel overrides the time range.
- Audience: on-call responders, SREs, developers, or relevant ops teams.

Example:

~~~markdown
### Checkout – Production

This page monitors **traffic**, **HTTP 5xx rate**, and **p95 latency**
for checkout across the selected time range.

**Sources:** metrics from Prometheus; use the detail pages or Explore
to inspect logs in Loki and traces in Tempo.

**Note:** "No data" does not mean "zero errors".
~~~

This is illustrative text; on a live system, never claim data is production solely because the Text panel says so. Cross-check data source UIDs, variables, and query labels.

### 3.2. Metric definitions and units

A compact table helps prevent confusing **error count**, **error rate (speed)**, and **error percentage**:

| Metric | Meaning to explain | Do not confuse with |
| --- | --- | --- |
| Requests/s | Average requests per second over the rate window | Total requests across the entire dashboard window |
| HTTP 5xx/s | Rate of 5xx status requests per second | HTTP 5xx percentage |
| HTTP 5xx rate (%) | Share of 5xx over total requests in the same scope/window | Absolute failed request count |
| p95 latency | Estimated 95th percentile of processing duration from metrics/histograms | Average (mean) latency |
| Log lines containing timeout | Count of matching log lines from Loki | Count of unique timed-out requests |
| Trace duration | Duration of a stored trace or span | A full-traffic SLO when traces are sampled |

Text panels should summarize only essential definitions. Lengthy SLO methodology docs belong in a runbook/wiki; a reachable link beats a massive wall of text.

### 3.3. Runbook and incident response procedure

Responders need a concise answer to **“What is the next step?”**. For example:

~~~markdown
### When HTTP 5xx rises

1. Confirm **environment**, **service**, time range, and data source UID.
2. Compare Error rate (%) against Requests/s to gauge impact.
3. Open the detailed checkout dashboard to isolate route/instance.
4. Open logs for the same timeframe in Loki.
5. If logs contain a trace ID, open the trace in Tempo to inspect spans.

Runbook: [Checkout investigation guide](https://docs.example.invalid/runbooks/checkout)
~~~

`docs.example.invalid` is only a **placeholder demonstrating link syntax**, not a real internal site. In practice, replace it with a verified URL approved for sharing and access. The owning team should maintain runbook content; the Text panel provides the summary and link.

### 3.4. Data limitations and quality notes

Do not omit:

- Metrics may lag due to scrape intervals or remote write.
- Traces may be sampled; not every request has a trace.
- Log streams depend on labels, tenants, and retention periods.
- A query showing “No data” may stem from wrong time range/labels/source, not a healthy system.
- An SLO uses a defined window; green/yellow/red panel colors do not automatically fire alerts.

**Helpful context keeps users from drawing conclusions beyond the evidence.**

## 4. Authoring a Text panel in Markdown

In Grafana versions supporting the Text visualization, the editor typically offers **Markdown mode** and potentially **HTML or Code mode**. Exact tab names and options depend on version, security settings, and plugins.

For operational documentation, **Markdown** is usually the best starting point because:

- It is easy to read, edit, review, and store in dashboard-as-code.
- It supports headings, paragraphs, tables, lists, links, and emphasis.
- It avoids heavy reliance on custom HTML/CSS and sanitization policies.
- It suits concise operational guidance inside dashboards.

### 4.1. Recommended structure

A useful Text panel often has four short sections:

~~~markdown
### 1. Purpose
Monitor checkout errors and latency to detect user impact.

### 2. Scope
Service: checkout
Environment: production
Time: controlled by dashboard time picker

### 3. How to interpret
- HTTP 5xx rate (%) is over total requests in the same scope.
- p95 latency is a percentile, not an average.
- No data requires separate verification.

### 4. When anomalous
Open the detailed dashboard and runbook; then search related logs and trace IDs.
~~~

Do not paste an entire course into a Text panel. On an on-call screen, core guidance should be scannable without scrolling through long paragraphs.

### 4.2. Right-sized headings and tables

A Text panel is not meant to duplicate full technical specs:

| Do | Don't |
| --- | --- |
| Use a clear heading naming the subject | Use vague headings like “Info”, “Notes”, “Other” |
| Write 2–5 sentences explaining key measurements | Copy pages of raw API documentation |
| Use a 2–4 column table for units | Build ultra-wide tables causing horizontal scroll on laptops |
| Label runbook links with clear actions | Paste bare unannotated URLs |
| List owner and review date/process when available | Leave stale text nobody owns |

### 4.3. HTML and security considerations

Some setups allow HTML in Text panels, though Grafana enforces sanitization/security restrictions depending on configuration. **Never assume arbitrary HTML or embedded JavaScript will execute.** Never attempt to disable protections to inject scripts, login forms, or untrusted content into dashboards.

Common risks:

- Linking to spoofed or unapproved domains.
- Embedding URLs containing bearer tokens, cookies, API keys, or private info in query strings.
- Writing version-fragile HTML/CSS that breaks layouts.
- Rendering uncontrolled content that misleads viewers or introduces XSS risks under unsafe configs.

Prefer Markdown and links to access-controlled internal docs. If an organization requires complex HTML, conduct a security review and test on your exact Grafana version.

## 5. Dashboard variables inside text and links

Dashboards often use variables like `service`, `environment`, and `cluster`. Text panels may support variable interpolation in certain modes/versions; test what your actual visualization supports.

Illustrative example referencing variables:

~~~markdown
**Selected service:** $service
**Selected environment:** $environment
~~~

If Grafana interpolates variables in your Text panel mode, it renders as:

~~~text
Selected service: checkout
Selected environment: production
~~~

If the panel renders literal `$service` instead of interpolating, check syntax, content mode, and version support rather than assuming the panel carries context. Even when text interpolates “production,” verify the backend queries actually filter production.

### 5.1. Passing context when opening another dashboard

A link to another dashboard can include **time range** and variable values as Grafana-supported query parameters. Illustrative relative URL:

~~~text
/d/checkout-detail/checkout-detail?from=now-1h&to=now&var-service=checkout&var-environment=production
~~~

Where:

- `checkout-detail` in `/d/...` is an **illustrative UID**, not guaranteed to exist.
- `from` and `to` specify the time window in the example.
- `var-service` and `var-environment` must match **variable names declared in the target dashboard**.
- Relative URLs also depend on Grafana deployment, reverse proxy/subpath, and routing; never assume copying verbatim works everywhere.

In particular, a relative window like `now-1h` **does not preserve the exact historical incident window selected on the source dashboard**. To continue investigating at the exact minute of an incident, use Grafana's version-appropriate time-range/context transfer mechanism or verified interpolated timestamps.

### 5.2. Distinguishing variable passing from permissions

URL variables provide **data selection context**, not authorization. Link recipients still need:

1. Permission to view the target dashboard.
2. Grafana permission to use the referenced data source.
3. Backend permissions for the tenant or dataset authorized by their credentials.

Changing `var-environment=production` in a URL does not grant production access when permissions are properly configured.

### 5.3. Ensuring links don't send users to the wrong environment

A Text panel saying “Production Logs” that links to a staging logs dashboard causes major confusion. When renaming or moving dashboards, check UIDs, URLs, variable names, and permissions rather than just editing link labels.

If the target dashboard has no `service` variable, passing `var-service` won't filter as intended. Click the real link and verify the target title, filters, and returned data.

## 6. How does the Dashboard list panel work?

**Dashboard list** displays links to other dashboards. Instead of hand-writing every URL in Markdown, authors configure criteria that the list uses to select dashboards dynamically.

Example: an on-call engineer opens “Observability – Overview” and sees:

~~~text
Related dashboards
  Checkout – Service overview
  Checkout – API details
  Checkout – Logs and traces
  Payments – Dependency health
~~~

This list only illustrates the concept. Actual results depend on existing dashboards, metadata (titles, tags, folders), search criteria, and **the viewing user's permissions**.

### 6.1. Common list sources

| Option | Meaning | When useful |
| --- | --- | --- |
| **Search** | Find dashboards by title/query or supported filters | Catalog page for a service/team |
| **Tags** | Filter dashboards carrying specific tags | Group dashboards by `observability`, `checkout`, `production` |
| **Folder** | Scope or organize searched dashboards | Infrastructure team or checkout team dashboards |
| **Starred** | Dashboards favorited by the current viewer | Personal entry point to frequent pages |
| **Recently viewed** | Dashboards recently visited by the viewer | Quickly return to a page used earlier |

Option names, ability to combine folders/tags/queries, and source counts depend on Grafana version. Inspect the fields actually shown in your panel editor rather than assuming a fixed option list across versions.

### 6.2. Starred and Recently viewed are personal

**Starred** or **Recently viewed** can show completely different lists to two users opening the same dashboard. A team lead seeing 6 pages does not mean a new hire sees those 6 pages.

Therefore:

- Never use Starred as a **mandatory** catalog everyone must see identically.
- Never rely on Recently viewed to guide newcomers to pages they haven't visited yet.
- For shared team navigation, prefer **Search + folder/tags** or managed static links.
- Test with a fresh account or Viewer role to catch unexpectedly empty lists.

### 6.3. Dashboard list does not “scan” telemetry

The list panel enumerates **dashboards**, not Prometheus targets, log streams, or traces. It does not verify backend health or generate new dashboards from metrics. A broken dashboard with a bad data source UID still appears in the list until metadata/dashboards change or permissions filter it out.

**Seeing a dashboard listed** only proves the navigation link exists; open the destination and verify live panels/queries.

## 7. Designing metadata so Dashboard list stays useful

Dashboard list works well only when dashboards have consistent titles and metadata. An illustrative convention:

| Dashboard title | Folder | Illustrative tags | Role |
| --- | --- | --- | --- |
| Checkout – Overview | Applications | `checkout`, `overview`, `observability` | Overall status |
| Checkout – API endpoints | Applications | `checkout`, `api`, `observability` | Isolate route/instance |
| Checkout – Logs & Traces | Investigations | `checkout`, `drilldown`, `observability` | Investigation entry |
| Payments – Dependencies | Dependencies | `payments`, `dependency`, `observability` | Check backend dependencies |
| Infrastructure – Nodes | Infrastructure | `infrastructure`, `nodes`, `observability` | Investigate resources |

These folder/tag names are **suggested designs**, not guaranteed to exist in any specific Grafana instance.

### 7.1. Naming rules

Good titles name **subject + function**: “Checkout – API endpoints” beats “Dashboard 3.” With multiple environments, either encode the environment in the title or rely on variables and classification metadata—just keep it consistent and unmistakable.

Never put “Production” in the title of a dashboard that defaults to staging or mixes environments without clearly displaying an environment variable. Likewise, a dashboard filed under Applications is not guaranteed to query the right backend.

### 7.2. Tagging rules

Tags combine multiple classification dimensions, so enforce a **controlled vocabulary**:

- `observability` describes the purpose group.
- `checkout` names the service.
- `api` or `drilldown` specifies dashboard type.
- `production` only when the dashboard is genuinely scoped to production or org policy requires it.

Avoid uncoordinated variants like `Checkout`, `checkout-service`, and `check_out`, which cause tag filters to miss dashboards. Assign an owner to review tags when dashboards are created or provisioned.

### 7.3. Folders are not just visual labels

Folders also participate in organization management and dashboard permissions. Moving a dashboard to another folder can alter search results and viewer access. Test across user roles; never treat a Dashboard list entry as a way around destination folder permissions.

## 8. Workflow to configure Dashboard list

A typical Grafana workflow:

1. Open the navigation dashboard and enter **Edit dashboard** or add a panel.
2. Select **Dashboard list** from available visualizations.
3. Give it a clear title, e.g., **“Checkout investigation dashboards”** or **“System observability directory”**.
4. Select list mode(s): Search, Starred, Recently viewed, or other sources supported by your version.
5. If using Search, enter title query, tags, folder, or filters exposed by the editor.
6. Set maximum items, toggle headings, and adjust display options if available.
7. Preview results immediately in the panel; click through listed dashboards to test.
8. **Apply and Save dashboard**, then reopen in normal view mode.
9. Test using the actual account/role used by operators.

Menu names and options vary across versions, Grafana Cloud/OSS/Enterprise, and customized UIs. Treat only **explicitly selected and tested criteria** as active behavior.

### 8.1. Example: list scoped to the checkout service

Goal: from Overview, quickly open checkout's detailed dashboards.

Configuration:

| Field | Suggested setting |
| --- | --- |
| Panel title | Checkout – Related dashboards |
| Source | Search |
| Tags | `checkout` and/or `observability` per tested filter behavior |
| Folder | Applications/Investigations if needed and supported |
| Headings | Enabled if combining multiple list sources |
| Max items | Enough to fit without excessive page scrolling |
| Placement | Next to or below the “Investigation guide” Text panel |

**Note on tag filtering:** how multiple tags combine (AND vs OR, or exact query rules) differs across versions/options. Do not guess from field labels; test with one dashboard tagged only `checkout` and another tagged only `observability` to confirm exact matching behavior.

### 8.2. Example: personal page for on-call

On a personal dashboard, including **Starred** and **Recently viewed** helps responders jump back to active pages. Yet on an onboarding page for newcomers, both sections can appear empty.

The solution is combining:

- A **standard directory** panel using Search/folders/tags or curated links.
- A **recent/favorites** panel where supported.
- A Text panel explaining how to locate dashboards not yet in personal lists.

Never promote personal lists as the authoritative catalog of all mandatory organizational dashboards.

## 9. Dashboard list vs Dashboard links, Panel links, and Data links

Grafana offers multiple navigation mechanisms; picking the wrong one creates clutter or loses context.

| Mechanism | Attached where? | Best suited for |
| --- | --- | --- |
| **Dashboard list panel** | Visualization rendering a dashboard list | Providing a searchable/filtered dashboard directory |
| **Dashboard links** | Top-level links on the dashboard (per display config) | Jumping between a related set of pages |
| **Panel links** | Attached to a panel header/menu | Opening docs, dashboards, or pages tied to the whole panel |
| **Data links** | Bound to values, fields, or data points | Drilling down with the selected service, route, timestamp, or trace ID |
| **Text panel links** | Authored Markdown/HTML text | Runbooks, descriptions, or a few annotated static links |

For example, when HTTP 5xx spikes on `/payments`:

- **Dashboard list:** lets you locate “Checkout – API endpoints” in the directory.
- **Dashboard link:** opens a detail dashboard from the page's navigation bar.
- **Panel link:** opens a runbook or dashboard associated with the error-rate panel.
- **Data link:** opens the exact service/route and time window of the point clicked.
- **Text panel:** explains why to check logs before traces and links to the procedure.

**Dashboard list does not replace context-aware data links.** Clicking “Checkout – Logs & Traces” from a list does not automatically carry the route, trace ID, or zoomed time range under investigation. Verify parameter passing or choose another navigation mechanism when exact context matters.

## 10. Designing a complete observability navigation page

**Illustrative scenario:** An SRE team manages checkout, inventory, and payment. Responders usually start at “Services – Overview,” then drill into detail dashboards when HTTP 5xx, latency, or resource saturation shows anomalies.

### 10.1. Suggested layout

~~~text
┌───────────────────────────────────────────────────────────────┐
│ Text: What this page monitors, env, owner, No data caveat     │
├────────────────────────────────┬──────────────────────────────┤
│ Stat: HTTP 5xx (%)             │ Stat: p95 latency            │
│ Time series: Requests/s        │ Time series: Error rate      │
├────────────────────────────────┴──────────────────────────────┤
│ Text: If errors rise, check traffic, route, logs, and traces  │
├────────────────────────────────┬──────────────────────────────┤
│ Dashboard list: by service     │ Dashboard list: deep dives   │
│ - Checkout – Overview          │ - Checkout – API endpoints   │
│ - Inventory – Overview         │ - Checkout – Logs & Traces   │
│ - Payments – Overview          │ - Payments – Dependencies    │
└────────────────────────────────┴──────────────────────────────┘
~~~

This layout only illustrates spatial placement, not a pre-built dashboard. On narrow viewports, stacking the two lists vertically may prevent truncated titles.

### 10.2. Top Text panel content

~~~markdown
## Services – Observability Overview

**Purpose:** Quickly spot services with changes in traffic,
HTTP 5xx, and latency, then open detailed dashboards.

**Scope:** Draw conclusions only for the selected data and environment.
Red panel states indicate items to inspect; they do not automatically
mean an active alert fired.

**Missing data:** No data differs from 0 errors. Verify data source,
time range, labels, and telemetry before declaring the system healthy.

**When anomalous:** open the detail dashboard in the list below,
then use Explore Loki/Tempo for the same service and time range.
~~~

Include owner and real runbook links if provided by your organization. Never put passwords, credentials, or token-bearing endpoints in the text.

### 10.3. Dashboard list as a table of contents

In this example, one list can filter dashboards tagged `overview`, and the other tagged `drilldown`. Tags must be applied consistently on **target dashboards**, not merely typed into the list panel.

If a list appears empty:

1. Check whether target dashboards exist.
2. Check whether titles and tags/folders match search criteria.
3. Verify the viewer has permission to see target dashboards.
4. Check if the list source is Starred/Recently viewed instead of Search.
5. Check max-items limits or extra filters.

Never conclude “Grafana lost all dashboards” just because a list panel renders empty.

## 11. Navigating across metrics, logs, and traces

Text and Dashboard list help **investigators pick the right path**, while target dashboards and data sources must still be properly designed.

### 11.1. From Prometheus metrics

On the overview dashboard, a Prometheus panel might run:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",environment="production",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
~~~

This computes HTTP 5xx percentage when metrics/labels exist and the denominator is valid. When requests are zero or series are missing, results may be undefined or empty. The Text panel explains meanings and limits; Dashboard list routes users to the endpoints page to isolate causes.

### 11.2. To Loki logs

In Explore Loki or a logs dashboard, users can query:

~~~logql
{service_name="checkout", environment="production"} |= "error"
~~~

This is an illustrative query; real labels and messages may vary. If the target dashboard does not automatically inherit service/time-range variables, select them manually or configure context-passing links.

### 11.3. To Tempo traces

An investigation page can guide users to search traces by attributes:

~~~traceql
{ resource.service.name = "checkout" }
~~~

or open a **real `trace_id`** from a log/exemplar when linked fields are configured. Not every request has a trace due to sampling, instrumentation, or retention. Dashboard list only opens the target page; it cannot locate the specific trace a user is investigating on its own.

### 11.4. Verifiable investigation path

~~~mermaid
flowchart TD
    A["Overview: anomalous HTTP 5xx"] --> B["Text: read definitions and instructions"]
    B --> C["Dashboard list: Checkout – API endpoints"]
    C --> D["Per-route panel: isolate /payments"]
    D --> E["Explore Loki: logs for same service/time range"]
    E --> F{"Valid trace ID and Tempo access?"}
    F -->|Yes| G["Tempo trace view: inspect spans"]
    F -->|No| H["Check sampling, labels, pipeline, and other data"]
~~~

In real operations, preserve exact **environment, cluster, service, time range, tenant, and permissions** at every step. A link opening the right dashboard title pointed at staging won't help investigate production.

## 12. Access control and content safety

### 12.1. Having a link does not equal having permission

Dashboard list displays results within what Grafana permits the user to see; opening a target page still enforces folder/dashboard and data source/backend permissions. A Text panel containing a direct link grants no extra privileges to recipients.

Verify:

- Can Viewer accounts open the navigation dashboard?
- Do Viewers see the required items inside Dashboard list?
- Do links open target dashboards, or get denied?
- Can the target page query Prometheus/Loki/Tempo?
- Do backends enforce separate tenant/data permissions outside Grafana?

**Never use Dashboard list as a directory exposing sensitive system names to unauthorized groups.** Content and access control must be designed together.

### 12.2. Never put secrets or personal data in Text panels

Never write API tokens, passwords, cookies, private keys, or sensitive log/trace snippets into Markdown, links, or examples on shared dashboards. URLs containing `token=...` can leak via browser history, server logs, screenshots, or sharing.

A Text panel explaining incident response can point users to authorized tools; it must never become a secret store or list dangerous production commands.

### 12.3. Security notes when using HTML

Use custom HTML only when strictly required and approved by organizational policy. The ability to render HTML does not mean it is safe or permitted. Avoid embedding scripts and never try to bypass sanitization for interactivity instead of using Grafana-supported features.

## 13. Maintaining Text and Dashboard list in dashboard-as-code

In environments using **provisioning** or dashboard-as-code, Text panels and Dashboard lists are part of dashboard config managed alongside metric panels.

### 13.1. Text panels easily go stale

Runbook URLs move, team ownership shifts, and SLI definitions change from errors/s to error rate (%). If Text panels aren't updated in sync, instructions will **contradict the charts**.

A sensible maintenance routine:

1. Assign an owner to the dashboard and its documentation.
2. Review text whenever instrumentation, SLOs, permissions, or on-call procedures change.
3. Ensure labels, units, and thresholds cited in text match live queries.
4. Re-test runbook and target dashboard links.
5. If provisioned, update the managed source via workflow rather than editing in the UI only to be overwritten on the next sync.

### 13.2. Dashboard list depends on metadata

Dashboard list reduces manual URL upkeep by relying on **tags/folders/names and permissions**. When a team creates a new dashboard and forgets the `observability` tag, it won't show up. Deleting or moving dashboards between folders also alters list outputs.

Define rules for:

- Who maintains titles and tags.
- Which dashboards must appear on the overview page.
- Verification steps after folder or permission changes.
- Retiring deprecated dashboards so directories stay uncluttered.

### 13.3. Illustrative configuration snippet

Grafana dashboard JSON contains a `panels` array. Below is a minimal illustration of **both panel types** and basic fields—not a verified complete JSON ready to import into every version:

~~~json
{
  "panels": [
    {
      "type": "text",
      "title": "Instructions",
      "options": {
        "mode": "markdown",
        "content": "## Checkout\nMonitor HTTP 5xx and latency; open runbook when anomalous."
      }
    },
    {
      "type": "dashlist",
      "title": "Related dashboards"
    }
  ]
}
~~~

For Dashboard list, `options` structure and search/tag encoding vary by version/plugin. Build a sample panel in Grafana, use real exported JSON as your baseline, and review against the target deployment version. Never treat this abridged snippet as a complete provisioning config.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Text panel longer than the whole dashboard | Responders scroll past key info | Summarize; link long docs to runbook |
| Text says “production” while queries target staging | Wrong-environment conclusions | Verify UIDs, variables, and labels |
| Text describes HTTP 5xx/s as error rate (%) | Wrong unit and meaning | Match query definition and state formula |
| Runbook links point to dead URLs | Breaks incident workflow | Assign owner; audit links regularly |
| Unreviewed HTML or embedded secrets | Security exposure and breakage | Prefer Markdown; enforce sanitization |
| Dashboard list relies solely on Starred on onboarding page | Newcomers see an empty list | Use Search/folder/tags directory by default |
| Inconsistent tags across dashboards | List misses or mismatches pages | Standardize taxonomy and review metadata |
| Overly broad filters | Long list, hard to spot target pages | Scope by service, folder, or dashboard type |
| Overly narrow filters | Target dashboards missing | Verify dashboard presence and filter terms |
| Forgetting Viewer permissions | Authors see items; on-call sees none | Test with actual operator roles |
| Assuming listed dashboard = healthy backend | Target dashboard may show No data or errors | Open target; check data sources and queries |
| Assuming link to logs dashboard carries context | Must manually re-pick service/time range | Verify target variables and context passing |
| Copying dashboard URL with token | Credential leak | Use safe internal links without embedded secrets |
| Editing provisioned dashboard in UI without updating source | Changes get overwritten | Commit changes to the managed source |
| Duplicating identical navigation paths | Cluttered layout and higher maintenance | Divide roles across Text, Dashboard list, and data links |
| Placing Dashboard list at the bottom of a long page | Responders miss navigation | Place near overview or decision points |

## 15. Hands-on lab: building an on-call entry page

**Context:** A lab environment has Grafana, metric dashboards for checkout/inventory/payment, Loki logs, and Tempo traces. Learners have edit rights to a lab dashboard. If target dashboards don't exist yet, complete the design and mark untested links **`NOT TESTED`**.

### Part A — Build the Text panel

1. Open or create a lab overview dashboard per permissions.
2. Add a Text visualization; select Markdown mode if available.
3. Add heading “Services – Observability Overview”.
4. Briefly state purpose, scope, metrics/logs/traces sources, and how to read No data.
5. List at least three investigation steps when HTTP 5xx spikes.
6. Add a verified test runbook link or note clearly if unavailable.
7. If using dashboard variables in Text, change `service`/`environment` and verify whether interpolation works.

### Part B — Build the Dashboard list

8. Create or confirm metadata for at least three lab dashboards: Overview, API details, and Logs & Traces.
9. Add a Dashboard list panel titled “Related dashboards”.
10. Configure search by name/tags/folder supported by your Grafana version.
11. Confirm the list returns the expected dashboards.
12. Set item limits and headings for scannability.
13. Test Starred and Recently viewed if available; explain why two accounts can see different results.

### Part C — Verify the investigation journey

14. On Overview, identify a checkout HTTP 5xx panel with an explicit time range.
15. Open the detailed checkout dashboard from the list; verify the destination uses the right environment.
16. Open Explore Loki for the same window and service; check whether the `environment` filter carried over or needed re-selection.
17. If logs contain a trace ID and Tempo access exists, open the matching trace to verify.
18. Open the navigation dashboard as a Viewer or lab on-call role; record any links that are denied or hidden.
19. Save and reopen the dashboard to confirm Text and Dashboard list preserve content and behavior.

### Part D — Record results

| Check | Result to record |
| --- | --- |
| Text accurately explains metrics, logs, traces | PASS / FAIL / NOT TESTED |
| Runbook link opens and contains no secrets | PASS / FAIL / NOT TESTED |
| Dashboard list finds target dashboards | PASS / FAIL / NOT TESTED |
| Viewer sees required items | PASS / FAIL / NOT TESTED |
| Link opens right dashboard/backend/environment | PASS / FAIL / NOT TESTED |
| Time/variables passed or re-selected accurately | PASS / FAIL / NOT TESTED |
| Loki/Tempo drilldown works when data exists | PASS / FAIL / NOT TESTED |
| Changes persist after save | PASS / FAIL / NOT TESTED |

**Passing criteria:** the overview answers **“What is this data?”**, **“What do I do when it's abnormal?”**, and **“Which dashboard do I open next?”**. Learners distinguish link existence from verified permissions and live data, never marking unexecuted steps as PASS.

## 16. Pre-sharing checklist

- [ ] Text panel has clear title, service/environment scope, units, and purpose.
- [ ] Claims about data match real UIDs, queries, and labels.
- [ ] Runbook and on-call contacts (if any) are verified.
- [ ] No secrets, credentials, or sensitive user data appear.
- [ ] Dashboard list uses explicit selection rules, not relying solely on Starred/Recent for shared catalogs.
- [ ] Dashboard titles, tags, and folders stay consistent.
- [ ] Links open the right pages and environments; Viewer permissions tested.
- [ ] When preserving time range/variables is required, cross-page behavior is tested live.
- [ ] Paths exist from metrics to logs and traces, not just dashboard names.
- [ ] Text and Dashboard list remain readable on narrow screens.
- [ ] If provisioned, updates are committed to the managed source.
- [ ] Dashboard saved and reopened to verify.
- [ ] Untested steps are marked `NOT TESTED`, never claimed complete.

## 17. Takeaways

**Text panel helps viewers understand “what is being observed and what to do,” while Dashboard list helps them know “which dashboard to open next.”** One supplies **context**, the other **navigation**. Combining both turns a Grafana page from a collection of charts into an organized launchpad for incident investigation.

Keep text concise, accurate, and backed by runbooks and owners; keep Dashboard lists grounded in governed metadata, filters, and tested permissions. A link alone does not guarantee preserved time ranges, services, or query rights—responders still cross-check target dashboards and real telemetry in Prometheus, Loki, and Tempo. A well-built navigation page guides users to the **right source, right environment, right time, and right next step** without implying more than current evidence supports.

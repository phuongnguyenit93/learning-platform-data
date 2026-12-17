# Checking Data, Links, and Sensitive Information Before Sharing

## 1. Lesson Objectives

In the **Sharing and Access Control** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana helps operations teams design dashboards to query, visualize, and correlate **metrics**, **logs**, and **traces** from Prometheus, Loki, Tempo, or compatible sources. A dashboard can be invaluable during incident investigation yet accidentally expose internal services, customer data, trace attributes, query URLs, or an environment the recipient is unauthorized to view.

Sharing a dashboard is not simply copying a URL. Sharers must verify **who will receive it, what they are allowed to view, which data the sharing format retains, where links lead, and how long data copies persist**. These checks must happen **before** sending links, snapshots, images, CSVs, JSONs, or reports.

After this lesson, learners will be able to:

1. Distinguish **internal links**, externally shared dashboards, snapshots, embeds, and export formats.
2. Determine the data classification level of panels, variables, annotations, logs, traces, and exported content.
3. Inspect Prometheus/Loki/Tempo queries to prevent mixing environments, tenants, or identifying details.
4. Detect sensitive info across labels, log lines, span attributes, exemplars, text panels, and links.
5. Audit URLs, time ranges, variables, dashboard/panel UIDs, data links, and Explore destinations.
6. Explain why **dashboard view permissions** differ from **datasource/backend query permissions**.
7. Evaluate risks of public sharing modes, snapshots, and static copies (PDF/PNG/CSV/JSON).
8. Test with Viewer accounts and unauthorized accounts, never using Admin rights as a substitute.
9. Write review records, approval workflows, time limits, and revocation plans for shares.
10. Complete labs and acceptance checklists for both internal and external sharing scenarios.

> **Version note:** features and labels across Grafana OSS, Enterprise, and Cloud are not completely identical. External sharing, reporting, panel embedding, and datasource permissions carry differing support conditions. Verify your version/edition and organizational policy before applying. URLs, tenants, services, and data in this lesson are synthetic examples; never use real secrets or customer data in labs.

## 2. Safety Mindset: Sharing a Data Scope, Not Just a Screen

When sending a dashboard, senders often focus on the main chart. Yet recipients may also see **legends**, **hover tooltips**, **table rows**, **annotations**, **variable options**, **panel descriptions**, **paths**, or exported files.

### 2.1. Foundational Review Questions

1. **Who receives it?** Same-org teammates, other teams, contractors, customers, or the public Internet?
2. **What may they see?** One service/tenant, a whole cluster, history of one incident, or continuous operational metrics?
3. **Through which channel?** Authenticated internal link, externally shared link, snapshot, image, CSV, PDF, JSON, or report?
4. **What can the data reveal?** Customer names, IP addresses, routes containing IDs, business volume, transaction counts, internal architecture, trace baggage?
5. **Where do links go?** Same tenant, environment, and time range—or Explore/Tempo/Loki elsewhere?
6. **Can it be revoked?** Public links can be disabled, whereas downloaded PDFs/screenshots cannot be automatically retracted.

### 2.2. Three Distinct Control Layers

| Layer | Examples | What does it control? |
|---|---|---|
| **Permissions and data boundaries** | Folder permissions, datasource permissions, backend tenancy | Who can access and query which data |
| **Dashboard definition** | Selectors, variables, transformations, links, annotations | What set the dashboard queries/displays |
| **Distribution format** | Internal link, externally shared link, snapshot, PNG/PDF/CSV | Who receives data and in what form it persists |

Never use one layer to infer another. For instance, a `service="checkout"` panel filter **does not guarantee** users can query only that service from the datasource. Conversely, proper folder permissions cannot keep a publicly posted screenshot confidential.

### 2.3. Pre-Send Decision Flowchart

~~~mermaid
flowchart TD
    A[Dashboard sharing request] --> B[Identify recipient and purpose]
    B --> C[Classify data and scope]
    C --> D{Does recipient belong to org and hold permissions?}
    D -->|Yes| E[Check internal link, permissions, variables, and links]
    D -->|No| F[Check policy: may data leave the org?]
    F -->|No| G[Stop: find an approved data format]
    F -->|Yes| H[Pick proper channel, reduce/remove sensitive info]
    E --> I[Test with recipient permissions]
    H --> I
    I --> J{Are data, links, and scope all accurate?}
    J -->|No| K[Fix source, permissions, queries, or sharing method]
    K --> I
    J -->|Yes| L[Approve, set time limit, log decision]
    L --> M[Send and track revocation capability]
~~~

## 3. Comparing Grafana Sharing Formats

No single sharing method fits every case. In particular, **"permissioned link"** differs sharply from **"anyone with the link."**

| Format | Who can view? | Data potentially exposed | Special checks |
|---|---|---|---|
| **Internal dashboard/panel link** | Users with access to Grafana and relevant resources | Data that user is allowed to query; URLs may hold labels/variables | Viewer permissions, datasource/backend, query strings |
| **Externally shared dashboard — Anyone with the link** | Anyone holding the URL while active | Results of permitted queries on the dashboard | Public approval, scope, refresh, backend load, revocation |
| **Externally shared — specific people** | Invited recipients, if supported by feature/edition | Dashboard display data for the granted list | Preview status, email/cookie binding, per-viewer revocation |
| **Snapshot** | Anyone with the snapshot link; potentially public | Metric values and series names written into the snapshot | Any PII, storage location, expiry, deletion rights |
| **PDF/PNG/report** | Anyone receiving the file/image | Visible content, savable/forwardable | Recipients, watermarks/labels, retention, redaction |
| **CSV/data export** | Anyone holding the file | Can include values, columns, labels, and finer data than images | Inspect actual file, never trust UI-hidden columns |
| **Dashboard JSON export** | Anyone holding the JSON | Queries, datasource references, URLs, variables, text/link definitions | Review sources, endpoints, metadata, and literal values |
| **Panel embed** | Depends on auth/anonymous mode, edition, and config | Panel data rendered inside another website | Iframe origin, auth, cookies, CORS/CSP, permissions |

### 3.1. Internal Link

In Grafana, select **Share → Share internally** or the equivalent internal sharing action. Internal links usually require recipients to have appropriate **Viewer** access; **merely having the URL does not create permissions**. Depending on version, the menu offers **Lock time range** to convert relative ranges to absolute, plus **Shorten link**.

Shortened links are still URLs that can be forwarded and can point to sensitive data for authorized recipients. **Shortening is neither a security measure nor an authorization mechanism.**

### 3.2. Externally Shared Dashboard

Previously known as **Public dashboards**. With **Anyone with the link**, URL holders can view shared content without logging into the organization until sharing is paused or revoked. Externally shared dashboards operate in **read-only** mode; per Grafana docs, they run only saved dashboard queries without allowing arbitrary ad-hoc queries through the share surface.

That **does not make content safe for public release**: saved queries can still return confidential data, expose business scale, or incur backend costs. External sharing limitations can also keep certain panels from working like internal views; test independently before publishing.

### 3.3. Snapshot

Grafana snapshots strip queries and panel links while retaining **displayed values and series names**; anyone with the link can view them. Snapshots can reside on the instance or an external snapshot service when enabled. Never treat "strips sensitive query details" as proof that all data was anonymized.

### 3.4. Exports and Reports

PDF and reporting depend on edition/features; image exports may require an image renderer. JSON is a **dashboard definition**, whereas CSV is **exported query data**; their risk profiles differ. Even when exports are disconnected from Grafana, recipients can still open, save, or re-share contents.

### 3.5. Embedding Neither Breaks Nor Creates Permissions

Iframe panel embedding does not automatically make a panel public. In Grafana OSS/Enterprise, viewers normally still authenticate unless the instance enables anonymous access; Grafana Cloud does not support similar embed/anonymous options per sharing docs. Never turn on instance-wide anonymous access just to embed one panel without a risk review.

## 4. Inventorying and Classifying Data to Protect

Before clicking Share, list everything **directly visible or downloadable/exportable**. Observability data is not always "just technical numbers."

### 4.1. Illustrative Classification Tiers

| Illustrative tier | Examples | Sharing method |
|---|---|---|
| **Approved public** | Vetted aggregate service status | Consider external link after approval |
| **Internal** | Aggregate traffic by region, service names, deploy times | Internal link for authorized staff |
| **Restricted** | Per-tenant metrics, customer identifiers, order volume, trace IDs | Only groups with need/permissions and time bounds |
| **Confidential/strict** | Access tokens, session cookies, passwords, PII payloads, credentials | Never put in dashboards/shares/exports; handle via approved security tools |

This is an **illustrative model**, not a substitute for your organization's data classification policy. Some organizations treat topology, hostnames, or business metrics as restricted info.

### 4.2. Frequently Overlooked Locations

- **Panel titles/descriptions:** confidential project names, tenant names, customer IDs, or internal events.
- **Legends and hover tooltips:** `customer_id`, `account_id`, `pod`, `instance`, private IP labels.
- **Tables:** columns hidden in the UI yet still present in raw queries/CSVs in some setups.
- **Variables:** option lists exposing all tenants or service names even when only one is selected by default.
- **Annotations:** release ticket text, operator names, links to commits/tickets.
- **Loki log lines:** emails, tokens, authorization headers, order numbers, request bodies.
- **Tempo spans:** request/response attributes, `http.url`, `user.id`, baggage, exception stacks.
- **Exemplars:** trace IDs/correlation links leading to detailed data.
- **Links:** query parameters, Explore state, dashboard UIDs, internal URLs, external web links.
- **Exports:** JSON queries, CSV fields, rendered PDF/PNG content, and file metadata.

### 4.3. Data Minimization

Share only enough for the recipient to accomplish their goal. For example, if a customer needs service availability, **aggregated availability and incident duration** may suffice—without trace IDs, per-customer labels, or log lines.

Prefer **a dedicated dashboard built for sharing** with a bounded dataset instead of trying to hide columns on an internal operations dashboard built for broad-access SREs.

### 4.4. Redaction Is More Than UI Masking

Matching text color to the background, hiding legends via overrides, or cropping screenshots **are not access controls**. If sensitive data still sits in datasource/query responses, restrict it at the **source, tenant, query, and permission layers**. When sending files, produce vetted copies and inspect **the exported file itself**.

### 4.5. Content Approval Checklist

~~~text
Dashboard name / UID / folder:
Owner:
Sharing purpose:
Target recipients:
Data classification:
Prometheus / Loki / Tempo sources:
Permitted tenant/environment:
Panels, legends, tables to review:
Variables / annotations / text to review:
Link destinations / exports to review:
Proposed sharing format:
Approver:
Expiration date / revocation plan:
~~~

## 5. Checking Prometheus Metrics and Labels Before Sharing

Prometheus metrics carry labels identifying series. Labels aid debugging yet can also expose **customer names, systems, host addresses, or transaction details**.

### 5.1. Check Scope Directly in the Query

Suppose a lab dashboard may view only checkout in the `lab` environment:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    service="checkout"
  }[5m])
)
~~~

Omitting `environment="lab"` can merge staging and production (if the datasource holds both). **Aggregation** can obscure data origins; never infer "this dashboard is lab-only" from its title.

### 5.2. Inspect Labels, Not Just Values

In Explore or panel Inspect, inspect the real label set:

~~~promql
count by (environment, service) (
  http_requests_total
)
~~~

This illustrative query reveals label combinations in the current source. When a datasource holds multiple tenants, labels may not capture full access boundaries; tenancy often lives in **backend headers/tenant identifiers**. Never treat a label filter as a security control replacing backend tenant partitioning.

### 5.3. Keep High-Resolution Identifiers Out of Labels

Labels like `user_id`, `email`, `session_id`, `order_id`, or raw request paths containing IDs both risk data exposure and explode Prometheus cardinality. Substitute route templates like `/orders/{orderId}` at instrumentation, stick to permitted dimensions, and drop unnecessary data **before ingestion**.

### 5.4. Aggregation and Denominators

A panel saying "2% errors" might not clarify across which routes or environments it is computed. Before sharing, check:

- Do numerator and denominator share the same service, region, and environment?
- Do counter rates use an appropriate window?
- Does the panel allow `All` or multi-value selections?
- Are missing series/No data rendered as zero?
- Do legends/units expose labels or mislead readers?

Never aggregate across multiple customers and present the ratio as belonging to **one specific customer**.

### 5.5. Recording Rules and Metrics of Unclear Origin

When dashboards rely on recording rules, trace the rule definition and label population. An innocent-looking rule name does not prove it contains only public data. Until definition/ownership is verified, treat it as **unready for external sharing**.

## 6. Checking Loki Logs: One Line Can Expose Far More Than a Chart

Logs contain debugging detail and therefore carry higher sensitivity than aggregated metrics. A single log line can include `email`, full URLs, query strings, IPs, authorization headers, cookies, payment data, or stack traces holding user values.

### 6.1. Inspect Log Streams and Labels

Lab LogQL example:

~~~logql
{service_name="checkout", environment="lab"} |= "timeout"
~~~

Before sharing, confirm:

- `service_name` and `environment` match intended meanings; is tenancy backend-enforced?
- Do results include log lines from other services or namespaces?
- Are there text fields or labels carrying personal identifiers?
- Does log context/stack trace expose more than the recipient needs?
- Does retention differ between staging/prod in ways that might mislead viewers?

### 6.2. Do Not Treat Display Filters as Access Blocks

A LogQL query can filter and format output:

~~~logql
{service_name="checkout", environment="lab"}
| json
| level="error"
| line_format "level={{.level}} component={{.component}}"
~~~

This merely formats **data returned by this query**; it does not prove sensitive fields were deleted from log storage. If the datasource lets users run other queries, they can fetch raw lines within their permissions. To protect data, combine **source/ingestion redaction, backend tenancy, and query authorization**.

### 6.3. Raw Logs Differ from Log Counts

If the goal is merely showing error event counts, consider a **LogQL metric query**:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
~~~

The result is **log entries matching the filter over 5 minutes**, not automatically equal to failed HTTP requests. When sharing detailed log tables, review line by line and field by field; when sharing counts only, still review labels and filters.

### 6.4. Application-Emitted Log Data

Best practice is **never logging secrets in the first place**: audit serializers, logging middleware, HTTP header sanitization, request-body logging, and error formatting. Keys like `Authorization`, `Cookie`, `Set-Cookie`, `access_token`, `password`, and `api_key` need proper redaction; the exact list depends on your application schema.

Never assume sensitive data appears only under obvious key names. A token can hide inside free-text messages, raw URLs, exceptions, or query parameters.

### 6.5. Check Links from Dashboards to Logs Explore

A metrics data link can pass service/environment/time range into Loki Explore. If the link filters too loosely, viewers may inadvertently open **every stream in the namespace**. Test using a **Viewer with exact target permissions**, not just the author's view.

## 7. Checking Tempo Traces: Spans, Attributes, and Exemplars

Tempo stores multi-span traces holding service-to-service call relationships and request attributes. Well-instrumented, it is a powerful investigation tool; shared carelessly, it leaks internal endpoints, identifiers, or sensitive metadata.

### 7.1. Fields Requiring Review

| Location | Illustrative example | Risk |
|---|---|---|
| Resource attributes | `service.name`, `deployment.environment`, `host.name` | Topology, internal system names |
| Span attributes | `http.route`, `url.full`, `db.statement` | URLs with IDs, SQL statements with sensitive literals |
| Exception events | Stack traces, error messages | Payloads, paths, tokens inside exceptions |
| Baggage/context | Custom propagated fields | Personal/tenant IDs propagating across spans |
| Span links | Trace ID / span ID | Links into out-of-scope detailed traces |
| Search tags | `customer.id`, `session.id` | Identifiers searchable via queries |

Not every attribute is sensitive. Classify per actual policy and whether it suffices to infer identity, business activity, or internal architecture.

### 7.2. Illustrative TraceQL with Clear Scope

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "lab"
  && span:kind = server
}
~~~

Attribute names are illustrative. If your instrumentation uses different conventions, inspect real traces. Filtering environment in a query **never replaces** tenant permissions in the Tempo backend.

### 7.3. Do Not Generalize from One Trace to All Traffic

Trace storage is usually subject to sampling and retention. A Prometheus exemplar may point to one **representative** trace; one erroring trace does not prove every request failed. When sharing traces or span screenshots:

1. Verify the trace belongs to the approved incident and environment.
2. Expand and inspect all spans/attributes, not just top-level duration.
3. Hide or strip sensitive data **at the source/approved copy**, not just by shrinking the image.
4. Clearly note sampling, retention, and population caveats.
5. Check permissions when opening trace IDs in Tempo/Explore.

### 7.4. Trace-to-Logs and Trace-to-Metrics

Correlation links can pass trace IDs, services, and span tags to Loki or Prometheus. Evaluate **link destinations** as well:

- Does the Trace ID open the right Tempo tenant?
- Does the Loki query launched from a trace open more log streams than approved?
- Does the Prometheus link keep the right environment?
- Are sensitive raw attributes or identifiers embedded straight into URLs?

A "clean" metrics dashboard is still unsafe to share if recipients can click through to uncontrolled logs/traces.

## 8. Variables, Annotations, Panels, and Transformations

Charts are not the only elements requiring review. UI components and transformations can also leak details or expand query scope.

### 8.1. Dashboard Variables

Suppose an `environment` variable lists `lab`, `staging`, and `production`. An internal link may default to `lab`, yet recipients still see `production` in the dropdown if the variable query lists both and the datasource permits querying them.

Checks:

1. Do any variable option lists reveal tenants/services that must not appear?
2. Does the default value fit the recipient?
3. Do Multi-value and **All** widen scope beyond the sharing purpose?
4. Do variable queries target the right datasource UID and backend tenant?
5. Can chained variables escape scope once a viewer changes a parent variable?
6. Does a Text box variable inject raw user input into URLs or queries?

### 8.2. PromQL and `All`

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
~~~

The regex matcher `=~` works with many multi-value/All interpolations in Grafana, yet **does not turn `All` into a security boundary**. If both production and lab data sit in one source queryable by Viewers, they may read beyond the currently selected dashboard options.

### 8.3. Annotations and Operational Events

Annotations can hold deploy timestamps, release tags, ticket links, operator names, or incident descriptions. Review especially:

- User-created manual annotations.
- Annotation queries fetching from separate datasources.
- Tag-based annotations pulling events across multiple dashboards.
- Links to issue trackers or runbooks holding sensitive context.

A panel marker saying "Deployed by ..." can expose staff identities or internal project names in public images.

### 8.4. Text Panels and Variables in Descriptions

Text panels can contain direct URLs, Markdown links, HTML (per Grafana policy), or internal notes. Audit all text and link targets before sharing. Never embed secrets inside panels even if placed inside collapsed rows or conditional sections.

### 8.5. Transformations and Hidden Fields

Grafana transformations, overrides, or organize fields can hide columns in a Table, yet **visualization-layer hiding is not a permission boundary**. Appropriately privileged users can inspect underlying data via Inspect/Explore or export features.

For example, the source query returns both `customer_email` and `amount`, while the Table renders only `amount`. Before sharing externally, **drop `customer_email` from the permitted query/source**, rather than relying on Hide column.

### 8.6. Field Mappings and Units

Value mappings like "No data → Healthy," mismatched units, or using a `Max` reducer while titling the panel "current" can mislead recipients about incident severity. Reviewing data quality is also **preventing bad decisions**.

## 9. Checking Every URL Before Sending

Dashboard URLs carry variable selections, time ranges, navigation info, or query-string values. A seemingly harmless link can leak system context in chat channels, browser history, click trackers, or screenshots.

### 9.1. Illustrative URL Structure

~~~text
https://grafana.example.invalid/d/checkout-health/service-health
  ?orgId=1
  &from=2026-12-08T02:00:00.000Z
  &to=2026-12-08T03:00:00.000Z
  &var-environment=lab
  &var-service=checkout
~~~

This is an illustrative URL, not a live address to open. URLs can include `var-<name>` for dashboard variables and `from`/`to` for time ranges; exact representation varies by Grafana version and link state.

### 9.2. Link Checklist

| Component | Check | Risk if overlooked |
|---|---|---|
| Scheme/host | HTTPS, right target Grafana domain | Wrong site/instance sent |
| Dashboard UID | Right dashboard, not a different test/prod copy | Exposes unintended data |
| Organization | Org/tenant recipient holds access to | Opens wrong organization |
| `from`/`to` | Chosen incident window, timezone clear | Investigates wrong time |
| `var-environment` | Approved scope only | Mixes staging/prod |
| `var-service`/`var-cluster` | No confidential customer/host names | Leaks in URL/chat logs |
| `var-datasource` | Points to target source with right tenant | Charts show numbers from wrong source |
| Other query strings | No tokens, passwords, raw PII | Secret leak via link |
| Redirect targets | Does not jump outside allowlisted hosts | Sends data to third parties |
| Short links | Never treat as secret | Can be forwarded/copied |

### 9.3. Never Put Secrets in URLs

Never embed `api_key`, `Authorization`, session cookies, tokenized queries, basic auth, or raw customer identifiers in query parameters. URLs appear in browser history, server/proxy logs, and chat link-preview bots.

**Shortening links removes zero secret-exposure risk**: a short link still resolves to a URL holding unauthorized content or filters.

### 9.4. Checking Data Links to Other Sources

For a Time series with exemplars or data links:

1. Open the link from the **exact panel and data point**.
2. Confirm the link lands on the intended domain/Grafana org.
3. Verify the destination source (Prometheus/Loki/Tempo) and UID.
4. Confirm environment, service, tenant, and time range remain accurate.
5. Inspect the destination URL for sensitive values pulled from labels or fields.
6. Verify a recipient with target permissions can open it.
7. Return to the dashboard to confirm the investigation path remains logical.

Do not check only overview links: panels repeated by variables, hidden rows, table cells, and annotations can each carry distinct links.

### 9.5. Links for Historical Incidents

When sharing a resolved incident, use **Lock time range** where appropriate to convert relative time to absolute time. Sending `Last 15 minutes` a day later prevents teammates from seeing the event.

At the same time, absolute timestamps can reveal deployment times or sensitive outages. Weigh accuracy against data classification.

## 10. Layered Permission Checks

Grafana involves multiple permission scopes: organization roles, folders, dashboards, datasources, and backends. An Admin opening a link cleanly never proves recipients will access it properly and safely.

### 10.1. Folder and Dashboard Permissions

Per Grafana mechanics, **folder permissions** inherit downward to subfolders/resources. A user with higher rights on a parent folder normally cannot have rights downgraded solely via subfolder rules. When sharing, inspect effective `View`, `Edit`, and `Admin` permissions and their inheritance paths.

Example:

~~~text
Operations/                    (Team Ops: Edit)
  ├── Production/              (inherits Team Ops: Edit)
  │     └── checkout-health
  └── Training/                (inherits Team Ops: Edit)
        └── checkout-lab
~~~

This illustrates inheritance, not real config. **Do not expect downgrading permissions in Training to revoke Edit inherited from Operations**; redesign the folder permission layout if scopes must be separated.

### 10.2. Datasource Query Permissions

In Grafana Enterprise/Cloud, **data source permissions** restrict who can Query/Edit/Admin a datasource. Per Grafana docs, users within an organization can query organization datasources by default unless restricted. Therefore:

- Never assume "can view dashboard X only" guarantees "can query only X's data."
- Apply datasource permissions when supported by edition/features.
- Use backend authorization, tenant isolation, and data protections as required.
- Never mix multiple tenants into one broad datasource without proper query controls.

### 10.3. Backend/Tenancy Is the Real Security Boundary

Prometheus/Mimir, Loki, and Tempo can enforce independent auth, tenant headers, or backend policies. A dashboard variable `environment="lab"` **never replaces** rules governing who may query production.

In multi-tenant systems, mandatory tests include:

1. Account in tenant A sees required A data.
2. Account A cannot query tenant B data via any permitted path.
3. Data links do not accidentally point to a broader source accessible only to the dashboard author.
4. Unauthorized accounts receive clear blocks/denials without leaking data inside error messages.

### 10.4. Internal Sharing Grants No New Permissions

Sending an internal link **never** gives the recipient permissions. If they report Access denied, check folder/dashboard roles and datasource/backend policies. Never grant Admin as a "quick fix" when View or single-source Query is all they need.

### 10.5. Test with Representative Accounts

Never assume "Viewer" on two teams carries identical permissions, since folder inheritance, datasources, and tenants differ. Use a representative lab account or organization-approved test account matching **the recipient's exact permission set**. Also test **unauthorized** accounts to confirm denials trigger cleanly.

## 11. When Sharing Publicly: Assessing Added Risks and Limitations

Enable **Share externally → Anyone with the link** only when organizational policy permits and approvals exist. For production data, start from a dashboard purpose-built and vetted for public viewing rather than exposing the live operations dashboard directly.

### 11.1. Key Facts About Externally Shared Dashboards

Per current Grafana docs:

- **Anyone with the link** URLs can be opened by anyone possessing the link.
- The share is **read-only** and runs only queries saved in the dashboard, disallowing arbitrary query submission through the share surface.
- **Variables and queries containing variables are unsupported** in externally shared dashboards per documented limits.
- Exemplars are omitted from externally shared views.
- Limitations apply to **annotations**, frontend datasources, Grafana Live, library panels, and certain datasource types.
- Public sharing can increase query volume and load on datasources.

Consequently, an internal dashboard relying on `$service`, `$environment`, or `$datasource` may **break when shared externally**, even though it works internally. Never rely on variable dropdowns to bound public data: build a dedicated dashboard using **fixed, approved queries** and verify live behavior.

### 11.2. Special Risk from Annotations

Grafana docs warn that **tag-based annotation queries** can return matching annotations from **multiple dashboards within the same organization**, not just the shared dashboard. When published, annotations from non-public dashboards can leak.

Before enabling sharing:

1. Inspect every annotation query, tag, and datasource.
2. Unless strictly necessary, **disable annotation display** on public views.
3. If annotations are needed, restrict to approved sources/events and verify using an external unauthenticated link.
4. Never trust "dashboard X isn't public" to shield X's annotations from tag queries.

### 11.3. Sharing with Specific People

Depending on version/edition, Grafana Enterprise or Cloud offers **Only specific people** via email; documentation at writing lists this feature in **private preview**. Never write runbooks assuming every Grafana supports it or that invite flows are identical. Verify availability, link lifespan, cookie/browser binding, and revocation before adopting it.

When recipients need ongoing role-based access, an identity-provider/SSO-managed account with least privilege is generally easier to govern than open public links.

### 11.4. Mandatory Checklist Before "Anyone with the Link"

| Question | PASS when |
|---|---|
| Public approval obtained? | Owner and security/data owner approved per workflow |
| Dashboard holds only public-cleared data? | Every panel, legend, annotation, and text reviewed |
| Any unsupported variables/queries? | Removed or replaced by fixed-scope queries on a dedicated dashboard |
| Any raw logs/traces or internal links? | Removed or redesigned to expose zero internal details |
| Any unwanted external links? | Hosts/redirects checked and sensitive values stripped |
| Time range and retention reasonable? | Does not unintentionally expose out-of-scope history |
| Stop-sharing mechanism ready? | Pause/Revoke location and accountable person known |
| Query load/cost evaluated? | Queries, refresh intervals, and rate/caching capped appropriately |
| Tested unauthenticated? | Verified in a valid unauthenticated browser/test session |

### 11.5. Public Link Lifecycle

Grafana allows managing **Shared dashboards** with **Pause**, **Resume**, and **Revoke** actions on externally shared links where supported. Revoke promptly once no longer needed. Nevertheless, past viewers may retain screenshots, files, or copied text; **revoking the URL does not erase those copies**.

## 12. Snapshots, PDFs, PNGs, CSVs, and JSONs: Inspecting the Exported Artifact

Static copies are far easier to forward than authenticated links. Once a file leaves Grafana, folder permissions or datasource permissions **no longer directly govern anyone holding the file**.

### 12.1. Snapshot

Grafana snapshots strip queries and panel links while leaving displayed data and series names. Depending on config, snapshots store on the instance or an external snapshot service; anyone holding the link can view them.

**Checks:**

- Do series names contain customer/tenant/host identifiers?
- Does hover data/legend/annotations hold details hidden in static views?
- Do URLs or text panels leak unintended info?
- Where is the snapshot stored, who can reach it, and is external storage permitted?
- Are expiration or deletion steps configured?
- After expiration, must deletion be verified explicitly?

A snapshot is not an "anonymized dashboard." If real customer names sit in legends, stripping queries does not anonymize them.

### 12.2. PDF and PNG

PNGs/PDFs capture the entire rendered surface into a file. When exporting:

1. Set the right environment and time range.
2. Inspect every panel, especially Tables, legends, annotations, and error messages.
3. Inspect previews and **the exported file itself**, not just the browser dashboard.
4. Remove raw identifiers or produce an approved redacted copy.
5. Attach classification/owner labels when organizational policy requires.
6. Store and transmit over approved channels with defined file retention.

Never assume a generic filename like `grafana-report.pdf` makes contents safe. PDF/reporting capabilities vary by edition/configuration; never instruct self-enabling services without authorization.

### 12.3. CSV and Tabular Data

CSVs exported from panels/Inspect can carry labels, fields, timestamps, or raw data depending on export mode and transformations. A dashboard table may appear to "hide email," yet the CSV still needs inspection. To share aggregates, **query an aggregated dataset containing only permitted columns** and export that dataset.

Example shareable table:

~~~csv
time_window,service,http_5xx_ratio_percent
2026-12-08T02:00:00Z,checkout,1.2
2026-12-08T02:05:00Z,checkout,0.8
~~~

Values are synthetic. Never include `customer_email`, `session_id`, or raw trace IDs unless authorized.

### 12.4. JSON Export

Dashboard JSON can carry queries, datasource identifiers, URLs, variable defaults, annotation definitions, panel descriptions, and text. While lacking raw time series like CSV, it can still expose **architecture, metric names, tenant query patterns, and internal endpoints**.

If sharing a JSON template externally:

- Review the entire file and replace confidential values with approved placeholders.
- Never share literal credentials or tokens in fields/queries/URLs.
- Check the **Share dashboard with another instance** option on export, yet **never assume it automatically strips all sensitive details**.
- Test-import in a lab environment to verify portability and absence of out-of-scope internal references.

### 12.5. Scheduled Reports

Scheduled reporting can email fresh data **periodically** to a recipient list. That creates a long-lived leak channel if staff leave, mailing groups shift, or dashboards gain new sensitive fields.

Periodically audit **recipient lists, schedules, delivery channels, dashboard scope, and retention**.

### 12.6. Copies Cannot Be Fully Recalled

| Channel | Can future access be blocked? | Can all received copies be reclaimed? |
|---|---|---|
| Internal link | Usually yes via permission changes or deleting resource | No, if recipient captured/exported data |
| External link | Can pause/revoke per feature | Not guaranteed |
| Snapshot | Can delete/expire on supported storage | Not guaranteed |
| CSV/PDF/PNG/JSON | Can delete copy on managed channels | Not guaranteed for downloaded/forwarded copies |

**Principle:** share data only when you accept the risk of recipients keeping copies; revocation rights never replace upfront vetting.

## 13. Pre-Share Review Workflow

### 13.1. Seven-Gate Workflow

| Gate | Action | Output |
|---|---|---|
| **G1 — Purpose** | Define the question recipients need answered | Purpose and audience |
| **G2 — Classification** | Inventory panels, labels, logs, spans, annotations, exports | Data classification |
| **G3 — Scope** | Verify tenant, environment, service, range, and datasource UID | Scope statement |
| **G4 — Permissions** | Check folder/dashboard, datasource/backend, and real roles | Access matrix |
| **G5 — Links** | Verify URL params, dashboard/Explore/Tempo/Loki destinations | Link test evidence |
| **G6 — Sharing mode** | Check snapshot/export/public limits, retention, and redaction | Approved artifact or link |
| **G7 — Approval/test** | Test with exact persona; record owner/expiry/revoke | Go/No-go |

If any gate fails, **stop sharing**, fix the source, or pick a lower-risk format. Never let "urgency" override secret/PII protection rules.

### 13.2. Inspect All Reachable States

Test beyond default views:

1. Default variables and time range.
2. Multi-value/`All` selections.
3. Switching service/region/environment.
4. Opening hover tooltips, legends, and Table rows.
5. Opening annotations, repeated panels, and hidden/collapsed rows.
6. Clicking data links and panel links.
7. Opening panel Inspect/Explore when recipient roles allow it.
8. Exporting the exact planned format and reviewing the exported file.
9. Viewing as an authorized recipient and an unauthorized account (to test denials).

### 13.3. Re-Audit After Dashboard Changes

A dashboard approved today may become unsafe tomorrow if an author adds a Logs panel, annotation, or new variable. Whenever queries, datasources, labels, links, or permissions change, **re-review the sharing posture**, especially for public dashboards and scheduled reports.

### 13.4. Sample Approval Record

~~~text
Share review ID:
Dashboard title / UID / folder:
Owner / reviewer:
Audience / purpose:
Edition/version:
Classification:
Sources: Prometheus / Loki / Tempo / others:
Tenant/environment/service allowed:
Data fields/labels reviewed:
Variables/All behavior:
Annotations reviewed:
Links and destinations:
Share type: internal / external / snapshot / report / export
Access test role:
Public-view test required?:
Artifacts attached (redacted):
Findings and mitigations:
Approval: GO / NO-GO / NEEDS REVIEW
Expiration / review date:
Revoke owner / procedure:
~~~

Never put passwords, raw PII, tokens, or sensitive production data into this record. Store anonymized evidence per organizational workflows.

## 14. Lab A: Pre-Share Check for Internal Sharing

### 14.1. Goal and Environment

An on-call team needs to share the **Checkout health — Lab** dashboard with an internal support group so they see HTTP error ratio and p95 during a simulated incident. They do **not** need raw customer logs or traces holding sensitive details.

Prerequisites:

- Grafana lab with rights to create/edit a dashboard and a test folder.
- Prometheus datasource holding synthetic aggregate metrics or approved demo data.
- Loki/Tempo optional; if present, use logs/traces containing **zero real data**.
- One Viewer account matching the recipient and one unauthorized account.
- Learners do not need to enable external sharing or anonymous access.

### 14.2. Step 1 — Define Permitted Data

Permitted to share:

- Total request rate by service.
- Aggregate HTTP 5xx ratio by service.
- Aggregated p95 duration by route template.
- Approved incident window.

Do not share:

- Emails, customer/order/session identifiers.
- Raw log lines holding request contents.
- Traces with tokens/headers/PII.
- Hostnames/tenants outside lab scope.

### 14.3. Step 2 — Prepare Metric Queries

Example error ratio query using synthetic counters:

~~~promql
100 *
sum(rate(http_requests_total{
  environment="lab",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  environment="lab",
  service="checkout"
}[5m]))
~~~

Run only when metrics/labels exist in the lab. Verify denominator traffic and numerator series; never turn `No data` into `0` without investigating why.

### 14.4. Step 3 — Inventory Fields

In panel editor and Inspect:

1. Check queries and datasource UIDs.
2. Verify labels, units, legends, and tooltips.
3. Check all variable options (`service`, `environment`, `region`).
4. Inspect annotations and text panels.
5. Check data links to Logs/Tempo/Explore.
6. Verify whether recipients can open raw data or other sources under current permissions.

If a label contains customer identifiers, fix the source/query/permissions—never just drop it from the legend and call it protected.

### 14.5. Step 4 — Generate the Internal Link

1. Select environment `lab`, service `checkout`, and an absolute time range fitting the simulated incident.
2. Use **Share → Share internally**.
3. Check **Lock time range** if recipients must view the exact same interval.
4. Copy the link after auditing host, UID, `from/to`, and `var-...` parameters.
5. Send only via an organization-approved internal channel.

Verify all timestamps with explicit timezones; never assume `09:00` on the sender's laptop equals `09:00` for the recipient.

### 14.6. Step 5 — Test as Viewer

Log in with the Viewer test account or a separate session without Admin cookies. Confirm:

- Viewer opens the right dashboard without unauthorized editing rights.
- Values and time range match the reviewed version.
- Cannot view out-of-scope dashboards/tenants.
- Clicking log/trace links when Viewer lacks permissions yields clear denial, never falling back to Admin rights.
- An unauthorized account cannot view the dashboard via the internal link.

**Note:** if the Viewer holds broad datasource permissions, log that finding separately and escalate to administrators; opening the dashboard cleanly does not prove data boundaries are tight.

### 14.7. Pass Criteria

| Condition | PASS when |
|---|---|
| Scope | Checkout/lab and approved window only |
| Content | Zero PII/secrets in panels/legends/annotations |
| Links | Never cross into wrong environment/tenant |
| Viewer | Opens exact permitted capabilities |
| Unauthorized | Gains zero access from URL alone |
| Handoff | Includes owner and brief note on metric limitations |

**Outcome:** an internal link shareable safely under existing permissions alongside a verified review of data, links, and roles.

## 15. Lab B: Pre-Share Review for External Sharing

This is an **approval rehearsal**, not a request to expose live dashboards publicly. If the lab permits external sharing, test only on a dashboard using **purely synthetic aggregate data**, following full approval and immediate post-test revocation.

### 15.1. Prompt

A partner wants checkout availability status without an internal account. Someone suggests sharing the existing operations dashboard containing Prometheus metrics, Loki logs, Tempo traces, a `customer` variable, and deploy annotations.

**Question:** can you pick Anyone with the link and send it immediately?

**Answer:** **no**. The source dashboard holds data and features unfit for public release. It requires data owner/security approval, classification, a dedicated aggregated copy, query/link/annotation review, and a revocation plan.

### 15.2. Step 1 — Design a Dedicated External Dashboard

Create a copy with a distinct UID in a separate folder, limiting to:

- Approved aggregate service availability.
- Approved incident start/end and status.
- No raw Logs/TraceQL or Tempo exemplar links.
- No `customer` variables, per-tenant selectors, or unvetted annotations.
- No datasource variables allowing switches to raw production.
- No text/URLs exposing internal infrastructure or tokens.

Because external sharing may disallow variable-based queries, use **fixed-scope queries** bound to the proper datasource/tenant instead of relying on dropdown filters.

### 15.3. Step 2 — Check the Data Story

Suppose the dashboard shows only:

| Information | Permitted? | Caveat |
|---|---|---|
| Approved aggregate uptime percentage | Conditional | State formula, measurement period, and exclusions |
| Total HTTP 5xx ratio | Conditional | Do not label as % of failed customers |
| Server names and private IPs | No in lab example | Exposes topology |
| Raw logs with order IDs | No | Contains identifiers |
| Internal trace IDs/attributes | No | Leads to detailed requests |
| Org-wide deploy annotations | No | Can expose events from other dashboards |

Each item needs owner confirmation; "looks harmless" is insufficient for public release.

### 15.4. Step 3 — Check Limitations

If the instance supports external sharing, verify:

1. Dashboard does not depend on unsupported variables/variable queries.
2. Do not expect exemplars, frontend datasource panels, or library panels to behave like internal views.
3. Disable or audit annotations, especially tag-based queries.
4. Cap refresh frequency/time ranges and backend impact.
5. Know where to find Shared dashboards and **Pause/Revoke**.
6. Inspect the test URL unauthenticated to see exactly what outsiders see.

Never enable public mode if organizational policy prohibits it. In that case, complete the lab with a **design review and NO-GO decision**.

### 15.5. Step 4 — Approval and Time Bounds

Records must include:

- Business purpose and recipients.
- List of approved metrics/fields.
- Owner and security/data reviewers.
- Planned enablement date and review/revocation date.
- Accountable person monitoring public links and backend load.
- Response plan if exposure is discovered.

### 15.6. Step 5 — Acceptance and Revocation

If permitted to test external sharing on synthetic data:

1. Record the link and initial state.
2. Inspect content via an unauthenticated browser.
3. Confirm only approved aggregates appear.
4. Use Pause/Revoke after the lab.
5. Reopen the test link to confirm denial.
6. Record timestamp and actor completing revocation.

**Never use production data or real PII** in the lab; never create real public links without permission/approval.

### 15.7. Lab Outcomes

Valid outcomes include:

- **Conditional GO:** dashboard holds approved data only, supported version, valid share permissions, and clear rollback.
- **NO-GO:** cannot guarantee data, annotations, links, or permissions.
- **NEEDS REVIEW:** pending backend permissions, data owner sign-off, or version limit confirmation.

Never penalize learners who reach a well-justified **NO-GO**; that is a valid data-protection decision.

## 16. Lab C: Auditing Exported Files and Drill-Down Links

This lab models a common case: a team wants to send a screenshot to colleagues, yet viewers can also click from the dashboard into far richer traces.

### 16.1. Objective

Verify that content **viewed, exported, and reachable via links** all stay within permitted bounds—not just the initial screen.

### 16.2. Synthetic Dataset

Suppose the Grafana lab includes:

- Time series: checkout/lab request rate.
- Table: `time`, `service`, `status_code`, `account_reference` (synthetic).
- Loki logs containing synthetic `request_id`.
- Tempo traces carrying `resource.service.name`.
- A data link from the table to Logs Explore.

Lab values must never match real customer data.

### 16.3. Step 1 — Review Source Data

Check which fields the table query returns. If exporting an aggregate-only file, write a query returning only approved fields. Never use a Hide transformation on `account_reference` and assume the CSV is clean.

### 16.4. Step 2 — Test Exporting PNG/CSV/JSON

In supported environments:

1. Export an image or screenshot an approved view.
2. Open the actual exported file; check labels, tables, annotations, and text.
3. Export CSV from panel/Inspect if allowed; inspect headers and all fields.
4. Export lab dashboard JSON if needed; review query expressions, source UIDs, and URLs.
5. Classify each artifact as **SAFE / NEEDS REDACTION / DO NOT SHARE**.

Never store files with sensitive fields in an externally accessible folder or channel just to "check later."

### 16.5. Step 3 — Verify Links

- Click the link to Loki Explore and confirm service, environment, tenant, and time range.
- If opening a trace ID, check Tempo permissions and span attributes.
- Inspect the URL for unpermitted identifiers, tokens, or raw query text.
- Test the link as a Viewer matching the recipient.
- Confirm shortened links do not alter scope or redirect to unexpected hosts.

### 16.6. Step 4 — Fix and Re-Verify

If `account_reference` appears in the CSV, fix the query/source or build an aggregate-only dataset and **re-export**. If the Loki link opens overly broad logs, fix scope/permissions/data links and **retest as Viewer**. Never just crop a screenshot while ignoring other data channels.

### 16.7. Lab Outcomes

| Artifact / journey | Pass criteria |
|---|---|
| Screenshot/PNG | Zero PII, content/legends match scope |
| CSV | Permitted fields only, zero raw identifiers |
| JSON | Zero leaked secrets, URLs/queries reviewed |
| Internal link | Correct Grafana instance, role, time range |
| Loki drill-down | Correct stream and tenant, zero permission escalation |
| Tempo drill-down | Correct trace/tenant, attributes classified |
| Record | Reviewer, decision, and completed actions logged |

**Completion point:** learners must prove an exported artifact is **genuinely safe**, rather than assuming safety because the source dashboard looked fine.

## 17. Pre-Share Acceptance Testing Matrix

Use this matrix for consistent cross-team reviews. Match the environment and sharing target; **Not applicable** items require justification—never mark PASS untested.

| ID | Test scenario | Pass condition | Priority |
|---|---|---|---|
| S01 | Panel opens with default environment | Matches approved scope | Mandatory |
| S02 | Selecting All/multi-value | Does not expand data beyond purpose/permissions | Mandatory |
| S03 | Inspect legends and hover tooltips | Zero sensitive identifiers/secrets | Mandatory |
| S04 | Inspect Table/Inspect views | Zero raw fields exceeding recipient scope | Mandatory |
| S05 | Inspect annotations | Exposes no tickets/deploys/users/other dashboards | Mandatory |
| S06 | Inspect Loki logs | Right tenant, zero raw PII/tokens | Mandatory if present |
| S07 | Inspect Tempo traces | Right tenant, attributes/links classified | Mandatory if present |
| S08 | Inspect datasource UIDs | Every panel/variable targets right source/tenant | Mandatory |
| S09 | Inspect internal URLs | Host, org, UID, time range, vars accurate | Mandatory for internal links |
| S10 | Inspect data links | Logs/Tempo/dashboard targets preserve context | Mandatory if present |
| S11 | Authorized Viewer | Sees accurate data without needing Admin | Mandatory |
| S12 | Unauthorized user | Denied access via internal link | Mandatory |
| S13 | External public view | Public data only, zero out-of-scope annotations | Mandatory if public |
| S14 | Snapshot | Approved series/values only, expiry and storage clear | Mandatory if snapshot |
| S15 | CSV/PNG/PDF/JSON | Inspect every actual file; zero PII/secrets | Mandatory if exported |
| S16 | Link revocation | Owner, pause/revoke procedure, and test verified | Mandatory if external |
| S17 | Reporting recipients | Recipient list and delivery schedule approved | Mandatory if reported |
| S18 | Query load/cost | Causes no abnormal load or cost | Essential for external |
| S19 | No data/partial data | Not converted into misleading 0/healthy | Mandatory |
| S20 | Post-approval dashboard edits | Triggers re-review on new scope/queries/links | Mandatory |

### 17.1. Scoring Outcomes

| Status | Meaning |
|---|---|
| **PASS** | Evidence verified and meets conditions |
| **FAIL** | Evidence shows wrong data/links/permissions |
| **BLOCKED** | Lacking environment/permissions/data to verify |
| **N/A** | Not applicable to this sharing mode; justified |
| **NEEDS REVIEW** | Needs data owner/security or version capability check |

**GO/NO-GO rule:** Never GO if any mandatory safety criterion remains FAIL or BLOCKED. Minor visual polish issues can become internal follow-ups, whereas secrets, PII, wrong tenants, or public-access flaws **must be resolved before sharing**.

### 17.2. Store Evidence Safely

Never paste raw customer logs or tokens into review tickets. Record:

- Test case ID, date/time, dashboard UID/version.
- Role/test tenant and synthetic data source.
- Anonymized actual outcome.
- Issue origin (panel/link/query).
- Tester and required actions.

For `All` variables, document the exact permitted selection set and observed behavior; never write just "tested All."

### 17.3. Bidirectional Checks

Verify both **allow** and **deny**:

1. Authorized users open the right dashboards/sources.
2. Unauthorized users **cannot** open via direct URLs.
3. Users authorized on dashboard A do not thereby see unauthorized datasource/tenant B.
4. When the exact same URL is opened by two roles, outcomes reflect each role rather than showing identical data solely because the URL matches.

## 18. When Shared by Mistake: Handling and Revocation

The goal is **halting further exposure, documenting scope, and coordinating per incident response policy**—never quietly erasing traces.

### 18.1. Situations Requiring Response

- Pasting an internal link or CSV holding raw PII into a chat channel with outsiders.
- Enabling **Anyone with the link** on a dashboard still holding sensitive logs/traces.
- Publishing a snapshot containing customer identifiers in legends.
- A scheduled report emailing someone no longer authorized.
- A public dashboard's data link pointing to an unintended source/host.
- Discovering a variable or annotation exposes another tenant's data.

### 18.2. Recommended Steps

1. **Halt distribution:** stop forwarding links/artifacts; notify accountable leads.
2. **Revoke active access:** pause/revoke externally shared links or delete snapshots where supported; stop reports.
3. **Contain and scope:** which data, time range, URLs, recipients, permissions, and exposure duration.
4. **Report:** notify data owners/security/incident response per organizational procedures, preserving needed evidence without widening the leak.
5. **Handle secrets:** if tokens/passwords/API keys leaked, trigger **credential rotation/revocation** immediately.
6. **Fix root cause:** drop fields at source, adjust queries/permissions, tenant isolation, annotations, or links.
7. **Re-audit:** test with appropriate roles and unauthenticated browsers to confirm links fail and updated copies leak nothing.
8. **Postmortem:** fold lessons into checklists, CI/automation, and re-review triggers when dashboards change.

### 18.3. Never Claim "Safe Now" Simply Because the Link Returns 404

After revocation, the URL stops working, yet prior viewers could have taken screenshots, downloaded CSVs, copied logs, or re-shared files. Incident reports must separate:

- **Remaining live access** (whether locked down).
- **Previously accessed/distributed data** (uncertainty scope).
- **External copies** (cannot guarantee deletion).

### 18.4. Never Delete Audit Logs or Evidence Yourself

In sensitive incidents, follow organizational evidence-retention and reporting rules. Deleting dashboards/reports unrecorded makes determining who accessed what and when harder. Lab learners must never initiate queries against confidential data to "measure exposure" without authorization.

## 19. Troubleshooting: Symptoms and Checks

| Symptom | Hypothesis | Safe remediation |
|---|---|---|
| Internal link returns Access denied | Missing folder/dashboard/datasource/backend permissions | Check roles and inheritance; never grant Admin casually |
| Dashboard right yet trace opens wrong | Mismatched data link/Tempo UID/tenant | Check link, trace ID, tenant, and time range |
| URL contains email or token | Variable/query param picked up raw value | Stop sharing, strip field, rotate credentials if leaked |
| Snapshot still shows customers | Series names/tooltips retained identifiers | Delete snapshot, fix source/labels, publish vetted copy |
| PDF looks clean yet CSV has extra columns | UI hide/transforms did not remove exported fields | Check actual CSV, fix query/source or export sanitized dataset |
| Public dashboard shows No data | Unsupported variables, query vars, or datasources | Check limits; build dedicated dashboard with fixed scope |
| Public dashboard leaks strange deploy notes | Tag-based annotation query pulling from elsewhere | Disable/audit annotations and revoke if leaked |
| Recipient sees production despite lab link | `All` variable, default, or prod-bound datasource | Check selectors, datasource UID, and backend permissions |
| Short link sent yet wrong time shown | Relative range left unlocked | Use absolute time range, regenerate link, issue correction |
| Viewer reads sources outside dashboard | Overly broad datasource query permissions | Enforce source/tenant rights, not just folders |
| Report keeps sending after incident | Schedule/recipient list not halted | Stop report, audit recipients and sent copies |
| External queries spike backend load | Uncontrolled view rate/cache/refresh | Pause share, check monitoring/cost, enforce valid limits |
| Public link revoked yet images circulate | Recipients already copied/screenshotted | Follow incident policy; never promise recall of all copies |
| Panel No data interpreted as 0 errors | Missing telemetry or broken query | Separate missing/zero; check scrape/ingest health |
| Logs panel added post-approval | Scope changed without updating review | Pause sharing and re-review entire dashboard |
| Share externally missing | Edition/role/feature not enabled | Check docs and permissions; never attempt bypasses |

### 19.1. Workflow When Out-of-Scope Data Is Suspected

~~~mermaid
flowchart TD
    A[Suspicious link or panel spotted] --> B{Could it hold secrets/PII/wrong tenant?}
    B -->|Yes| C[Stop sharing, contact owner/security]
    B -->|Unclear| D[Inspect queries, variables, legends, and URL]
    D --> E{Verified safe?}
    E -->|No| C
    E -->|Yes| F[Test with recipient role]
    C --> G[Revoke sharing channel if needed]
    G --> H[Classify data and run incident workflow]
    H --> I[Fix source/permissions/links and re-review]
    F --> J[GO once all gates PASS]
    I --> J
~~~

The path to GO is valid **only after approved fixes and re-testing**. If an incident investigation is active, never close it merely because the dashboard renders fine.

## 20. Self-Check Exercises and Final Checklist

### Exercise A — Does an Internal Link Grant Permissions?

**Scenario:** an on-call engineer sends an internal dashboard link to a contractor. The contractor has no folder access or matching account.

**Question:** can they view it merely by knowing the URL?

**Answer:** not under standard internal linking. Recipients require valid permissions on the dashboard and underlying datasources. Never switch to a public link just to dodge Access denied.

### Exercise B — What Does a Shortened Link Hide?

**Scenario:** the full URL holds `var-customer` with an internal customer ID. A user shortens the link and assumes the identifier leak risk is gone.

**Answer:** wrong. Short links are not security measures; they still lead to the dashboard with controllable state/queries. Remove identifiers from shared data, fix source/scope, and audit before sending.

### Exercise C — Snapshot with "Hidden Queries"

**Scenario:** a snapshot stripped queries and panel links, yet the legend shows email addresses.

**Answer:** unsafe. Snapshots still publish visible metrics/series names, exposing the emails. Stop/delete the snapshot and create an approved aggregate/anonymized version.

### Exercise D — Hide Column

**Scenario:** a Table panel queries `customer_email` and uses a transformation to hide the column. The team wants to export CSV for a partner.

**Answer:** never assume the CSV is safe. Inspect the actual file and drop sensitive fields from the exported dataset/query/source; column hiding is not access control.

### Exercise E — Variable-Driven Queries

**Scenario:** an internal dashboard uses `$service`/`$environment`, and someone plans to turn on Anyone with the link.

**Answer:** externally shared dashboards restrict variables and queries containing variables. Build a dedicated shareable copy with fixed scope, test real behavior, and get public-sharing approval.

### Exercise F — Annotations Leaking from Another Dashboard

**Scenario:** an externally shared dashboard shows a deployment annotation from another project even though that dashboard is private.

**Answer:** likely a tag-based annotation query pulling matching annotations across org dashboards. Revoke if leaked, disable/review annotations, bound data, and retest before publishing.

### Exercise G — Trace IDs and Logs

**Scenario:** a metrics dashboard holds only overall error ratio, yet a data link from a point opens raw Loki logs holding personal info.

**Answer:** the dashboard is not safe for broad sharing. Inspect links, permissions, and backend tenancy; drop or adjust drill-downs, or restrict to properly authorized audiences. Never assume aggregated metrics protect linked destinations.

### Exercise H — Viewer Opens Dashboard Yet Queries Other Datasources

**Scenario:** a Viewer is restricted to the Checkout folder yet can open Explore and query a Prometheus holding many services.

**Answer:** folder/dashboard permissions do not automatically restrict all datasource queries. Evaluate edition-appropriate datasource permissions and backend tenant/authorization; enforce actual policy limits.

### Exercise I — Revoked External Link

**Scenario:** after revoking a public link, ops declares zero remaining risk because the URL returns an error.

**Answer:** premature. Recipients may have saved screenshots, CSVs, or data before revocation. Assess exposed scope, handle the incident, and rotate secrets if needed.

### Exercise J — Wrong Time Range in URL

**Scenario:** an on-call engineer sends a `Last 15 minutes` link illustrating a morning incident. Teammates open it next day and see no spike.

**Answer:** lock an absolute range when sharing historical events and state the timezone. Then re-verify URL/permissions with recipients.

### Exercise K — Comparing CSV and JSON

**Scenario:** a team claims "dashboard exports hold no real data, so JSON and CSV are equally safe."

**Answer:** false. JSON can carry queries, URLs, identifiers, and variables; CSV can carry values/labels/raw fields. Review every exported artifact's real contents before sending.

### Exercise L — Does No Data Mean Healthy?

**Scenario:** an HTTP errors panel returns no series while the Prometheus scrape target is down. Someone prepares to report "0% errors."

**Answer:** invalid. Missing data/telemetry is not zero. Check scrape/series health, time range, and denominators; report insufficient data rather than misinterpreting.

### Exercise M — GO or NO-GO?

**Scenario:** urgent request to send a public dashboard to a customer, while annotation tags remain unchecked and one LogQL panel displays raw logs.

**Answer:** **NO-GO** for that version. Build a scoped aggregate version, strip/vet logs and annotations, secure approval, and share via an approved channel.

### Exercise N — Admin Test Succeeded

**Scenario:** an Admin tests all links cleanly, yet a Viewer hits Access denied on Tempo.

**Answer:** that is a real Viewer permission/UX issue requiring verification. Never mark Admin tests as PASS or grant Admin to fix it. Check datasource permissions/backend access or provide an authorized investigation path for Viewers.

### Quick Checklist Before Clicking Share

**Purpose and data**

- [ ] Defined recipients, purpose, and appropriate sharing format.
- [ ] Obtained data classification and approval for external sharing.
- [ ] Audited labels, legends, tooltips, tables, text panels, and annotations.
- [ ] Prometheus queries measure only approved scope without mixing tenants/environments.
- [ ] Loki logs hold no secrets, PII, or out-of-scope raw request data.
- [ ] Tempo traces expose no sensitive attributes/baggage/exceptions.
- [ ] Neither UI hiding nor LogQL line formatting treated as security boundaries.

**Permissions and links**

- [ ] Folder/dashboard permission inheritance audited.
- [ ] Datasource/backend tenant permissions fit recipients.
- [ ] Tested with an equivalent Viewer and an unauthorized account.
- [ ] Link host, dashboard UID, `from/to`, `var-...`, and datasource accurate.
- [ ] Data links/annotations do not lead to out-of-scope content.
- [ ] Links hold no tokens, credentials, or disallowed identifiers.
- [ ] Short links not treated as security; time range locked if needed.

**Sharing format and artifacts**

- [ ] If external: public scope approved, variable/annotation limits and load/cost checked.
- [ ] If snapshot: visible values/series names, storage location, and expiry reviewed.
- [ ] If PNG/PDF/CSV/JSON: inspected contents of the **exported file**.
- [ ] If scheduled report: recipient list, schedule, and review date valid.
- [ ] Owner, approver, review date, and pause/revoke steps documented.
- [ ] PASS/FAIL/NEEDS REVIEW record complete with zero mandatory security failures remaining.

## 21. Official References

### Grafana Sharing and Publishing

- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): internal links, snapshots, PDF/PNG/JSON exports, and panel embedding.
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): public/external access, limitations, annotations, pausing, and revoking.
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): defining audience, scope, purpose, and dashboard governance.
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): links and passing variables/time ranges to targets.
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): sharing context across dashboards.

### Access Control and Data Protection

- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/): organization roles and permission scopes.
- [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): permission inheritance and View/Edit/Admin on folders/resources.
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): dashboard and folder permissions.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): datasource query permissions, Label Based Access Control, and admin config.
- [Grafana — Provisioning and secure JSON data](https://grafana.com/docs/grafana/latest/administration/provisioning/): storing credentials/secret settings appropriately.

### Metrics, Logs, and Traces

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): labels and time series.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming and label conventions.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): log stream selectors and filters.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): traces, spans, and attributes.
- [OpenTelemetry — Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/): principles for controlling sensitive data in telemetry pipelines.

**Key Takeaways:** **pre-share inspection must cover data, permissions, and link paths alike**. Internal links grant no permissions; externally shared dashboards and snapshots create public exposure surfaces; CSV/PDF/PNG/JSON files persist outside Grafana once sent. Audit **Prometheus labels, Loki logs, Tempo attributes, variables, annotations, exports, and data links**, enforce right tenants/sources, test with a real Viewer, and prepare revocation plans. Never treat filters, short links, hidden columns, or query-stripped snapshots as security controls. Share a dashboard only once both its contents and distribution method are approved for the allowed data scope.
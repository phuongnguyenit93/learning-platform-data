# Exporting Images, PDFs, or Reports by Edition and Supported Services

> **Chapter:** Sharing and Access Control  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, access control, and provisioning. This lesson focuses on exporting and distributing information from Grafana: PNG images, PDFs, downloadable data, and scheduled reports, while verifying edition, service plan, version, and image rendering infrastructure conditions.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **static image**, **PDF**, **scheduled report**, **CSV/data export**, **dashboard URL**, and **snapshot** by use case.
2. Explain why exporting images via a renderer does not mean the system has scheduled PDF report generation and delivery features.
3. Verify Grafana deployment type, edition, Cloud plan, license, version, and plugins before choosing a sharing workflow.
4. Describe the role of Grafana image renderer, plugin mode vs. remote rendering service, headless browser, and the callback path back to Grafana.
5. Analyze prerequisites for the renderer to load a dashboard: datasources, authentication, networking, fonts, viewport, time range, and resources.
6. Create an export request for a panel or dashboard specifying variables, time, access permissions, and units.
7. Evaluate when PDF/scheduled email reporting requires edition/plan features, and design fallback options when unsupported.
8. Distinguish dashboard read permissions while logged in from a recipient's ability to open static files sent via email.
9. Identify risks around tenant isolation, sensitive data, external recipients, screenshots, and data retention.
10. Troubleshoot common errors: blank images, missing Vietnamese fonts, No data queries, timeouts, Unauthorized, wrong callback URLs, and reports sent for the wrong time range.
11. Design acceptance criteria for images/PDFs/reports covering rendering quality, data accuracy, security, and reproducibility.
12. Practice exporting artifacts in a lab environment based on actually available capabilities; mark BLOCKED/NOT APPLICABLE when features are absent.

**Central Question:** "What needs to be shared, with whom, when, and in what format — and does the deployed Grafana instance actually support that export method safely and reproducibly?"

## 2. Six Output Types Commonly Lumped Together as "Dashboard Export"

When users say "export dashboard," first determine whether they need an image file, document, raw data, or a link to the live system.

| Format | What the recipient gets | Fresh data on reopen? | Capabilities to verify |
|---|---|---|---|
| **URL/dashboard link** | Interactive Grafana page | Yes, per query and time range | Grafana permissions, datasource, network |
| **PNG/JPEG image** | Pixels of a panel or dashboard at a point in time | No | Manual browser capture or image renderer |
| **PDF** | Document pages with rendered charts | No, unless regenerated | Browser Print to PDF or supported reporting/PDF capability |
| **Scheduled report** | Recurring email, link, attachment, or report body per config | Each delivery can use fresh data | Reporting feature per edition/plan, scheduler, and delivery |
| **CSV/data export** | Table/time-series data values | No; usable for further analysis | Panel/Explore data download and query permissions |
| **Snapshot** | Captured dashboard data/state per snapshot mechanism | Does not auto-update | Snapshot capability, security, and retention policies |

**These formats are not equivalent.** Images/PDFs can suit management reports; CSV suits numerical processing; URLs suit live investigation; snapshots have different security implications than login-protected dashboard links.

### 2.1. Choosing by Need

| Need | Reasonable choice | Notes |
|---|---|---|
| Attach incident evidence in a ticket | Panel PNG or short PDF | Lock absolute time range, record source and timestamp |
| Send weekly SLOs to management | PDF/email report if edition supports it | Approve recipients, schedule, timezone, and permissions |
| On-call engineer needs deeper investigation | Dashboard URL with variables/time | Do not replace link with an image since interactivity is lost |
| Verify figures and calculate externally | CSV/raw data export | Queries, transformations, units, and rounding |
| Illustrative documentation in a runbook | Image with sensitive info redacted | Images only reflect a single moment |
| Sharing outside Grafana | Only via approved channels | Do not default to public snapshots |

### 2.2. Final Outputs Must State Source and Time

An image lacking service name, environment, time range, or timezone is easily misread. A report sent to readers should answer:

- Which dashboard/panel is this?
- Which environment did the data come from?
- When were the metrics queried?
- Which time window was used?
- Did No data, stale, or query error states occur?
- What do the displayed values and units mean?

## 3. Edition, Service Plan, and Version Determine Export Capabilities

Grafana is deployed in multiple forms: self-managed, enterprise-licensed editions, or Grafana Cloud across various plans/services. Product names and feature entitlements can change across releases.

**Never conclude "every Grafana exports PDFs and sends scheduled reports" merely because a doc or video shows a Reporting button.**

### 3.1. Orientation Matrix

| Capability | Typical self-managed Grafana | Grafana with licensed reporting capability | Grafana Cloud |
|---|---|---|---|
| Dashboard links and access control | Usually available | Usually available | Usually available |
| Screenshots via user's browser | User-side capable | Capable | Capable |
| Backend-rendered image export | Requires checking/configuring image renderer and version | Requires integrated renderer or compatible service | Depends on plan, managed service capability, and environment |
| Manual Print to PDF from browser | Browser/policy dependent | Usable | Usable |
| Generate PDF report via Grafana feature | Do not assume present | Available if license/config/version allows | Depends on plan/edition and enabled features |
| Schedule and email reports | Do not assume present | Available if reporting/scheduler/delivery supported | Depends on plan and permissions |
| CSV data export | May exist in matching panel/Explore | May exist | May exist |
| Alert image attachments | Depends on renderer, notifier, rule, and version | Config dependent | Plan/config dependent |
| Snapshot | Capability and policy dependent | Capability and policy dependent | Capability and policy dependent |

This table is not a minimum-version list or entitlement guarantee. **Check the exact Grafana edition, version, license/plan, plugins, and product documentation of your running deployment** before acceptance.

### 3.2. Image Rendering Differs from Reporting

- **Image rendering:** generates a raster image from a panel or dashboard via an automated browser or supported mode.
- **Reporting:** manages templates/content, generation timing, PDF/formats, recipient lists, and delivery schedules if the feature exists.
- **Notification images:** embeds/attaches illustrative images into alert notifications per rule and contact point capabilities.

A working renderer does not turn Grafana OSS into a scheduled reporting system with full schedule and email management.

### 3.3. How to Record a Capability Inventory

| Field | Values to collect |
|---|---|
| Grafana deployment | Self-managed, licensed edition, or Cloud |
| Grafana version/build | Full version number, not just major |
| License/plan | Name and status of entitled features |
| Image renderer | Yes/no; plugin, remote service, or managed |
| Renderer version | Version compatible with Grafana server |
| Reporting UI/API | Present and user-permitted or not |
| Email/report delivery | Supported SMTP or delivery service |
| Panel/dashboard export | Actual UI action menus available |
| RBAC | Who can read, create, edit, and send reports |
| Datasource/plugin | Prometheus, Loki, Tempo, and per-source permissions |
| Limitations | Size limits, timeouts, recipient counts, schedules |

### 3.4. Distinguish "Feature Unavailable" from "Lacking Permission"

A Viewer may not see the reporting management menu even when the product includes reporting. Check simultaneously:

1. Is the feature entitled under the edition/plan?
2. Is the feature enabled and configured?
3. Does the account in use have the appropriate role/permission?
4. Are the datasources needed for rendering accessible?
5. Is the license valid and the deployment supported?

Do not elevate a user to Admin just for testing unless part of an approved lab procedure.

## 4. Before Exporting, Verify Data Quality

An image can look polished while reflecting a wrong query or stale data. Exporting only changes presentation; it is not metric validation.

### 4.1. Input Data Checklist

- Dashboard URL/UID is accurate.
- Correct service, cluster, region, and environment selected.
- Time range is confirmed.
- Query Inspector reports no errors.
- Prometheus targets have fresh samples.
- Loki/Tempo queries read the right tenant if used.
- Units, thresholds, and legends are not misleading.
- No data is not zero-filled to look Healthy.
- Timezone is explicitly stated.
- Annotations or deployment events provide necessary context.

### 4.2. Relative vs. Absolute Time

A "Last 1h" image taken at 09:00 differs from a "Last 1h" image taken at 10:00. For incident evidence, select an absolute range for reproducibility:

~~~text
From: 2026-12-08 09:00:00 UTC
To:   2026-12-08 10:00:00 UTC
Environment: lab
Service: checkout
Region: ap-southeast-1
~~~

Values are illustrative only; unrelated to real production data.

### 4.3. Multi-Panel Dashboards

Each panel can query independently and finish at slightly different times. On long reports or heavy dashboards, some panels may render after others. Verify completion, timestamps, and error states rather than assuming all panels form an atomic snapshot of the whole system.

## 5. Image Generation Flow via Grafana Image Renderer

The image renderer typically uses an automated/headless browser to visit the dashboard/panel, run the UI, and take a screenshot. Depending on version and deployment, the renderer can operate as a plugin or standalone rendering service; support/recommendation levels for certain modes may evolve over time.

~~~mermaid
sequenceDiagram
    participant User as Viewer or reporting system
    participant Graf as Grafana server
    participant Render as Image rendering service
    participant Data as Datasource/backends
    User->>Graf: Request image render with dashboard and context
    Graf->>Render: Send render job
    Render->>Graf: Visit callback URL and load dashboard/panel
    Graf->>Data: Query Prometheus/Loki/Tempo
    Data-->>Graf: Data and query status
    Graf-->>Render: Updated UI
    Render-->>Graf: PNG image and job status
    Graf-->>User: Image or render error
~~~

This is a conceptual architecture diagram. Exact query, authentication, and artifact delivery flows depend on the deployment.

### 5.1. Three Frequently Confused Technical Points

- **Grafana → renderer:** URL/service where Grafana dispatches render requests.
- **Renderer → Grafana:** callback/base URL used by Chromium inside the renderer to access Grafana.
- **Grafana → datasource:** query connections to Prometheus/Loki/Tempo; the renderer does not necessarily connect directly to each backend.

The renderer may render dashboards through Grafana and still fail if the callback URL is unreachable from the renderer container/service.

### 5.2. Image Renderer Plugin

Some versions/deployments support the renderer as a plugin. Check:

- Plugin ID, version, and compatibility requirements;
- Installation status, operational permissions, and plugin signing;
- Update workflow;
- Chromium dependencies, fonts, and OS/container support;
- CPU/RAM resources;
- Support status in the current version.

Do not assume plugin mode is best or remains supported across all versions.

### 5.3. Remote Rendering Service

A remote renderer is a standalone service Grafana calls to generate images. Benefits can include isolating Chromium resource usage from Grafana server and independent scaling, yet it requires:

- Necessary bidirectional networking;
- Authentication token or equivalent protection;
- Grafana callback URL reachable from the renderer;
- Internal DNS and TLS;
- Resource/concurrency budgets;
- Monitoring render failures;
- Proper image/version management.

**Never expose the renderer as an unprotected public endpoint.**

### 5.4. Managed Rendering

In some managed/Cloud services, the platform provides rendering mechanisms rather than requiring users to operate Chromium themselves. Check entitlements, configuration, limits, and actual UI. Do not attempt to install plugins onto a managed service if the plan disallows it.

## 6. Configuring the Rendering Service: Understand Rather Than Copy-Paste

A deployment using a remote renderer typically needs at least a path from Grafana to the renderer and a callback path back.

### 6.1. Configuration Model

Illustrative **structural example, not a complete production configuration**:

~~~ini
[rendering]
server_url = http://renderer.internal:8081/render
callback_url = http://grafana.internal:3000/
renderer_token = <MANAGED_SECRET>
~~~

Exact field names and settings must be verified against official docs for your exact Grafana/renderer version. In containers, environment variables may be used to pass equivalent values.

### 6.2. Explanation of Each Address

| Logical field | Accessed from | Purpose |
|---|---|---|
| Renderer server URL | Grafana server | Dispatch image render jobs |
| Grafana callback URL | Renderer/headless browser | Load dashboard/panel |
| Public Grafana URL | User browser | Open pages externally |
| Datasource endpoint | Grafana server/backend plugin | Query telemetry |
| Renderer authentication | Grafana and renderer | Protect render calls |

A URL reachable from your laptop is not necessarily reachable from the renderer container. In Kubernetes or Docker, `localhost` usually refers to the container itself, not another service.

### 6.3. Do Not Misuse `localhost`

Suppose Grafana runs in container A and the renderer in container B. If callback is set to `localhost:3000`, the renderer will try port 3000 **inside container B** and fail. Use a hostname resolvable by the renderer over the internal network.

### 6.4. Reverse Proxy and Subpaths

If Grafana is served under a subpath, e.g., `/grafana/`, the renderer may need matching callback URLs and Grafana `root_url`/`serve_from_sub_path` settings. Check redirects, cookies, TLS, and URL rewriting.

### 6.5. Secrets and Authentication

The renderer token must:

- Be generated and stored via a secret manager or approved secret mechanism;
- Never be hardcoded inside dashboard JSON or images;
- Never be logged publicly when debugging;
- Be rotated per policy;
- Restrict access paths to the renderer;
- Stay synchronized across relevant parties.

Never disable authentication just to work around an Unauthorized error.

### 6.6. Avoid Unsafe "Quick Fixes"

Do not casually disable TLS verification, enable anonymous admin, run the renderer with excessive privileges, or disable the browser sandbox. Major security changes must be reviewed and only performed if permitted under platform support guidelines.

## 7. Renderers Need Resources and Fonts for Quality Images

A headless browser can consume substantial CPU and RAM, especially on tall dashboards with many panels or queries.

### 7.1. Resources to Measure

- Renderer CPU and memory;
- Concurrent render jobs;
- Queue wait duration;
- Chromium startup duration;
- Dashboard load duration;
- Panel query durations;
- Image file size and dimensions;
- Timeout/error job ratio;
- Network latency to Grafana;
- Number of rendering service workers/replicas.

### 7.2. Vietnamese Fonts and Special Characters

If images/PDFs render Vietnamese diacritics as squares or garbled characters, check:

- Dashboard font family;
- Fonts installed on the image renderer/browser host;
- Locale/encoding;
- Font fallback and Unicode coverage;
- Service, region, and label names containing special characters;
- How PDF conversion embeds or rasterizes glyphs.

Do not "fix" this by stripping Vietnamese accents from dashboards unless the organization enforces a separate display standard.

### 7.3. Viewport Dimensions

An image captured with a narrow viewport can:

- Force panels to wrap onto multiple rows;
- Truncate labels or legends;
- Hide Table columns;
- Compress charts so thresholds become unreadable;
- Increase PDF page counts upon conversion.

Choose an appropriate resolution/aspect ratio and inspect both desktop views and the final file. Depending on rendering capabilities, width/height limits may apply or vary by version.

### 7.4. Overly Long Dashboards

A dashboard with dozens of panels can produce an extremely tall, resource-heavy, hard-to-read image. For management reporting, consider a shorter 5–10 panel report-specific layout answering core questions instead of cramming an entire runbook dashboard into one image.

## 8. Exporting a Single Panel Image: Common Case

A single panel image suits incident timelines, alert evidence, or summary slides. However, UI steps depend on Grafana version, visualization, and image rendering capabilities.

### 8.1. Conditional Manual Workflow

1. Open the dashboard and confirm time range and variables.
2. Verify the panel query returns data.
3. Open the panel/Share/Export menu per your UI.
4. If an image render/export option exists, select it and save the image.
5. If absent, verify renderer/edition or take a browser screenshot per policy.
6. Inspect the saved image; do not just check that the file exists.
7. Ensure titles, units, timestamps, and legends are readable.
8. Redact sensitive values before attaching to tickets/documents.

**Do not assume every panel always has an "Export PNG" button.** Some export actions depend on UI, plugin, or renderer versions.

### 8.2. Useful File Naming

~~~text
checkout-error-ratio_prod_ap-southeast-1_2026-12-08T0900Z-1000Z.png
~~~

Filenames should reflect service, environment, and absolute range. Avoid filesystem-hostile special characters and never put PII in filenames.

### 8.3. Accompanying Captions

Record metadata outside the image or in its caption:

| Field | Example |
|---|---|
| Dashboard UID | checkout-overview |
| Panel | HTTP 5xx ratio |
| Data source | Prometheus prod |
| Query/window | 5-minute rate |
| From–to | 09:00–10:00 UTC |
| Exported at | 10:05 UTC |
| Variables | service=checkout, region=ap-southeast-1 |
| Notes | Valid query; data fresh up to 10:04 UTC |

Do not expose internal datasource URLs or credentials in captions.

### 8.4. Static Images Lack Hover Tooltips

Detailed tooltips and drill-downs are no longer interactive. If further investigation is needed, attach an appropriately permissioned dashboard URL alongside the image.

## 9. Exporting a Full Dashboard as an Image

A full dashboard image works well for short reports if the layout fits. Do not confuse this with exporting dashboard JSON.

### 9.1. Two Different Approaches

- Server-side/managed rendering when provided by the platform;
- Capturing/printing from the user's browser, which depends on viewport and active login permissions.

### 9.2. Layout for Images

An operational dashboard may have many rows, collapsible sections, and interactive panels. Before capturing:

- Expand rows that must be visible;
- Choose a layout readable at the final file dimensions;
- Avoid overflowing legends;
- Use clear panel titles;
- Check Table pagination/scroll positions;
- Ensure no panels remain Loading;
- Ensure no overlays/menus obscure content;
- Keep the time range visible or add a caption;
- Remove unrelated panels if using a dedicated report dashboard.

### 9.3. Avoiding Clipped Dashboards

Do not assume a viewport capture equals the entire dashboard. If the tool captures only the visible viewport, use a supported full-page mechanism or switch to a licensed PDF/report builder; always check that the bottom of the dashboard actually appears.

### 9.4. Do Not Export "All Services" Indiscriminately

An `All` variable can multiply series counts and render duration. Scope variables to the recipient's needs; if exporting all services is required, use bounded layouts/aggregations and benchmark first.

## 10. Browser PDF vs. PDF Reporting Differences

A `.pdf` file extension does not reveal which mechanism generated it.

### 10.1. Browser Print to PDF

On the user's browser, printing to PDF can be used if policy permits:

1. Open the authorized dashboard.
2. Set absolute time range and variables.
3. Adjust browser layout appropriately.
4. Use browser Print/Save as PDF.
5. Check page breaks, table clipping, and fonts.
6. Store in an approved system.

Pros: requires no server reporting scheduler. Limits: cannot be scheduled automatically, depends on browser/viewport/print CSS, and pages can split or clip awkwardly.

### 10.2. PDF from Grafana Reporting Feature

When edition/plan entitles reporting, the system can support selecting dashboards, formats, recipients, schedules, or on-demand report generation. Exact options depend on the Grafana release.

Potential benefits include:

- More consistent report-oriented layout;
- Service-side file generation;
- Recurring schedules;
- Email distribution;
- Templates or orientation/page options;
- Management of report definitions.

Do not assume all items above exist or are licensed in every edition.

### 10.3. PDF Export and Scheduled Email Are Not the Same Permission

A user may be allowed to view a dashboard yet barred from creating report schedules or emailing outside the organization. Check separate permissions for reporting, recipient lists, scheduling, and file access.

### 10.4. Method Comparison

| Method | Primary action | Key limitations |
|---|---|---|
| Browser Save as PDF | User prints manually | Layout/viewport dependent, no scheduling |
| Manual image → PDF | Capture images and place in document | Rasterized text, zero interactivity |
| Grafana report/PDF feature | Generate PDF via entitled feature | Edition, version, rendering, permissions, email |
| Approved external reporting pipeline | Org-managed tool builds documents | Must run auth, security, versioning, scheduler yourself |

Never label a team-built browser screenshot script or manual workflow as "Grafana built-in reporting."

## 11. Designing Readable PDF Layouts

PDFs are commonly read on A4 or Letter pages; desktop dashboard layouts may not translate well.

### 11.1. A Short Operational Report

~~~text
Page 1: Goal + scope
  - SLO / Availability
  - Request rate, 5xx, p95
  - Time range and environment

Page 2: Change breakdown
  - Error breakdown by service/region
  - Deployment annotations
  - Top dependencies

Page 3: Deep investigation
  - Database pool/queue/timeout
  - Query latency and downstream errors
  - Link to interactive dashboard/runbook

Page 4: Conclusions
  - Observations
  - Hypotheses/evidence
  - Decisions, owner, and next actions
~~~

This is a suggested structure, not an automatic Grafana report format.

### 11.2. Preventing Panel Splitting Across Pages

When exporting:

- Check Portrait/Landscape orientation;
- Limit panels per page;
- Check whether legends/tables spill onto the next page;
- Keep titles paired with charts;
- Set sufficiently large fonts;
- Check footers/page counts and dashboard name if supported;
- Avoid exporting multi-thousand-row tables into unreadable PDFs.

### 11.3. Links Inside PDFs

Depending on the generation method, links may or may not remain clickable. Never promise that clicking a chart area inside a PDF opens Explore. When navigation is needed, supply clear text URLs/links and test in the target PDF viewer.

### 11.4. Report Titles Must Specify the Reporting Period

A report titled "Weekly Checkout Reliability" must specify the exact week, timezone, data cutoff timestamp, and environment scope. Never put "Last 7 days" without a generation timestamp, which makes later reading hard to reproduce.

## 12. Scheduled Reporting: Understanding Support Prerequisites

Scheduled reporting typically relies on edition/plan-entitled features and user permissions. It requires a scheduler, renderer, temporary storage, and a delivery mechanism.

### 12.1. Inputs to a Report Definition

| Component | Content |
|---|---|
| Report name | Weekly Checkout Reliability |
| Dashboard UID | checkout-overview |
| Recipients | Approved email group |
| Frequency | Weekly at chosen time |
| Timezone | Asia/Ho_Chi_Minh or UTC per policy |
| Time range | Reporting week or verified relative window |
| Variables | environment=prod, service=checkout |
| Format | PDF/attachment/inline depending on feature |
| Owner | Observability team |
| Access policy | Who can create, edit, view, receive report |
| Failure handling | How render/delivery errors and retries are logged |
| Retention | File/email retention period per policy |

Without these inputs, a scheduled report can produce a nicely formatted file for the wrong audience or wrong time window.

### 12.2. Schedule Timing and Timezones

If a report sends Monday at 09:00 Vietnam time, "Last 7d" may end at Monday 09:00 rather than covering a full calendar week. For Monday–Sunday weekly reporting, check calendar-based time range options in your version or an approved absolute-range workflow.

Schedules running around Daylight Saving Time transitions in other timezones can drift relative to UTC. Explicitly document timezone and window calculation.

### 12.3. Ingest Lag and Closing the Reporting Period

If logs/metrics arrive late, a report generated the instant a period closes can miss trailing points. Schedule delivery after a verified buffer delay, or mark "data through" based on freshness. Never pretend all dashboards synchronize atomically.

### 12.4. Auditing Recipients

Verify email lists and approved distribution groups. Static PDFs can remain in inboxes even after a recipient's Grafana permissions are revoked later.

### 12.5. Schedules Do Not Fix Broken Queries

If a dashboard query changes or a datasource goes down, the scheduler can still produce an error/No data file. Re-test reports after every dashboard, datasource, or license change.

## 13. Email/Report Delivery: Sensitive Information Leaving Grafana

This is a risk specific to reporting compared to dashboard links.

### 13.1. Dashboard URLs Require Auth; Emailed PDFs May Not

Once a recipient has a PDF/PNG file, they can view it without touching Grafana. Revoking dashboard view permissions does not delete already-sent files.

Therefore you must:

- Define who is authorized to receive the data;
- Restrict external recipients;
- Apply data classification;
- Redact PII/secrets;
- Consider encryption/approved sharing channels;
- Enforce retention and deletion policies;
- Control forwarding/sharing and auditing;
- Never attach sensitive production data to public mailing lists.

### 13.2. Delivery Mechanisms and Errors to Monitor

- SMTP or mail delivery integration;
- DNS/TLS/authentication to the mail service;
- Sender/recipient settings;
- Attachment size limits;
- Retry behavior;
- Bounces/rejections;
- Quota/rate limits;
- Report execution duration;
- Report schedule disabled or feature entitlement changed.

### 13.3. Report Job Success Does Not Guarantee Inbox Delivery

Distinguish:

1. Renderer generated the file successfully;
2. Reporting engine completed the job;
3. Email service accepted the message;
4. Recipient mailbox received it;
5. Recipient opened the file and verified accurate data.

Critical reports require evidence at each stage.

## 14. Alert Notification Images: Related, Yet Not Reporting

Grafana Alerting in supported configurations can attach illustrative panel images to notifications, depending on edition, version, renderer, linked annotations, and contact point.

### 14.1. Conceptual Conditions

- Alert rule has a valid dashboard/panel context;
- Image rendering is operational;
- Notification channel supports images or links per format;
- Contact point is configured;
- Permissions and tenant match;
- No sensitive data appears in the image;
- Renderer has capacity when multiple alerts fire simultaneously.

### 14.2. Do Not Assume Every Notification Includes a PNG

Some contact points only support image URLs, some support attachments, and some do not support images at all. Modes and limits vary. Inspect the channel, rule, and version instead of using the PDF reporting feature to explain alert images.

### 14.3. Alert Images Differ from Scheduled Snapshots

An alert image is evidence of a single alert state. A scheduled report is a periodically delivered artifact with a different scope. Do not use an alert image as a weekly summary if it does not represent the entire week.

## 15. Exporting CSV and Panel Data

When the goal is numerical analysis or recomputing SLOs, CSV can fit better than PDF.

### 15.1. CSV Is Not a Dashboard Image

CSV contains fields/time series/table rows—not layout, colors, thresholds, or interactivity. A panel with transformations can display different values than the raw query; depending on UI/version, options may exist to download raw data vs. transformed data.

### 15.2. CSV Review Workflow

1. Open a panel/Explore view containing data.
2. Choose Inspect/Data/Download if provided by the UI.
3. Explicitly note raw query vs. transformed result.
4. Record time range and query parameters.
5. Check timestamp timezone.
6. Check units and numeric types.
7. Check missing/null values.
8. Store CSV per allowed data classification.

### 15.3. Accuracy Verification Example

A Prometheus panel shows error ratio:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

The CSV value may read `0.034` while the panel displays `3.4%`. That can be the exact same quantity with different unit formatting, not necessarily an error. Clearly distinguish ratio vs. percentage.

### 15.4. CSV Also Carries Risks

Labels and log fields can hold sensitive data. Never distribute CSVs loaded with user IDs, sensitive hostnames, or raw log lines outside authorized boundaries.

## 16. Dashboard Snapshots Are Not a Default Substitute for PDFs

Some Grafana environments support creating snapshots to share point-in-time dashboard state/data. Mechanics, expiration, and access paths depend on the deployment.

### 16.1. Snapshots Can Contain Static Data

Snapshots do not auto-refresh like live dashboards and can hold data embedded into the artifact. Understand what data is stored, where, and who can open it.

### 16.2. Public Snapshot Risks

Public/external snapshots can be accessed outside standard dashboard RBAC. Never create public production snapshots without reviewing security policy, approval workflows, and what data leaves the perimeter.

### 16.3. Snapshots Do Not Replace the Investigation UI

When on-call engineers need fresh time ranges, service filters, or Loki/Tempo drill-downs, an authenticated dashboard URL serves a different purpose than a snapshot. Snapshots suit sharing fixed results within approved bounds.

## 17. Permissions: Who Can Export, View, Receive, and Distribute?

Exporting creates an artifact that can leave Grafana's interactive control plane. Therefore the role model must separate **read** rights from **distribution** rights.

### 17.1. Roles to Distinguish

| Logical role | Operational permissions to consider |
|---|---|
| Dashboard Viewer | View dashboards and permitted data |
| Dashboard Editor | Modify panels/queries within granted scope |
| Reporting Creator | Create report definitions if feature/permission supports |
| Reporting Scheduler/Admin | Manage schedules, recipients, and delivery if granted |
| Datasource Administrator | Manage credentials and datasource policies |
| Security/Compliance reviewer | Approve data scope and external distribution |

Actual role/permission names depend on Grafana edition/version and RBAC config. This table is a responsibility model, not hardcoded role names.

### 17.2. Do Not Treat the Export Button as Automatic Permission to Exfiltrate

If a dashboard holds sensitive production info, exporting and sending may require approval. The UI letting a user download an image does not mean they are authorized to forward the file.

### 17.3. Viewer Testing

Verify using the target user role:

- Can open the assigned dashboard;
- Queries return data for the right tenant;
- Export menus appear/disappear per policy;
- Datasource credentials are not exposed;
- Cannot publish reports to unauthorized recipients;
- Exported files contain no out-of-scope data.

### 17.4. Datasource Permissions Differ from Folder Permissions

Permission to open a folder does not guarantee permission to query every Prometheus/Loki/Tempo datasource. The renderer may load the dashboard while panels return Unauthorized/No data. Check both layers.

## 18. Tenancy, Variables, and Data Boundaries

Having a `tenant` or `environment` variable on a dashboard does not enforce security boundaries in the Grafana UI.

### 18.1. Common Mistake

A report runs with `var-environment=prod` and `var-service=checkout`, yet the primary datasource spans multiple tenants and the query omits a tenant filter. The resulting PDF can contain unintended out-of-scope data.

### 18.2. Items to Verify

- Organization and datasource tenant context;
- Backend query permissions;
- URL/datasource mapping during rendering;
- Variables hold real values;
- Avoid unrestricted `All`;
- Queries carry proper selectors;
- Log/trace filters target the right tenant;
- Report recipients are permitted to see all included results.

### 18.3. Multi-Signal Journeys

A Prometheus dashboard links to Loki/Tempo. When exported to image/PDF, links may lose interactivity. If a PDF embeds Explore URLs, verify no tokens, sensitive internal hosts, or unauthorized tenant queries leak.

### 18.4. Service Accounts for Automation

When using approved automation, grant the service account only required permissions. Never use long-lived personal Admin tokens. Manage and rotate secrets properly. Report-generation API automation requires rate-limiting and auditing policies.

## 19. Preserving Time, Timezone, and Variables During Export

One of the hardest bugs to spot is a properly formatted report covering the wrong time range.

### 19.1. Absolute Range for Incidents

When archiving incident evidence:

~~~text
Dashboard UID: checkout-overview
Service: checkout
Environment: prod
Region: ap-southeast-1
From: 2026-12-08T09:00:00Z
To: 2026-12-08T10:00:00Z
Timezone displayed: UTC
Exported at: 2026-12-08T10:07:00Z
~~~

Record both the range and the export timestamp to avoid ambiguity.

### 19.2. Relative Range for Recurring Reports

For daily reports, confirm when "Last 24h" resolves. If a schedule delays or retries, the same relative expression can evaluate different windows.

If the business requires fixed calendar periods, inspect report time-range/calendar options or use an approved absolute-range generation method.

### 19.3. Vietnam Timezone and UTC

`Asia/Ho_Chi_Minh` is UTC+07 without Daylight Saving Time. When comparing internal reports with UTC telemetry timestamps, state the display timezone clearly and avoid treating 00:00 local as 00:00 UTC.

### 19.4. Single/Multi/All Variables

A report with `service=checkout` differs from `service=All`. Verify:

- Variable values before render;
- Queries after interpolation;
- Datasource variable;
- Multi-value regex matchers;
- Include All behavior;
- Results in the exported file;
- Information scope recipients are permitted to receive.

### 19.5. Dynamic Dashboard State

Panels inside collapsed rows, table pagination, transformations, or chained dashboard variables can render differently than interactive user sessions. Test the exact exported state in your running Grafana version.

## 20. No Data, Loading, and Query Error States in Images/PDFs

An image does not tell the story behind an empty panel. Verify data accuracy before sending.

### 20.1. Four States That Cannot Be Conflated

| State | Meaning | Action before sending |
|---|---|---|
| Valid zero | Measured samples equal 0 | Keep as-is; explain units |
| No data | Query returned no records | Check schema/time/permissions |
| Stale | Old data or Last not null | Display freshness and check scraping |
| Query error | Datasource error, timeout, syntax | Fix or mark report failed |

### 20.2. Never Send a PDF with Broken Panels Without Explanation

A report with 8 panels where 3 are blank can mislead readers. Define acceptance criteria: how many panels must have data, how errors are reported, whether partial reports may be sent, and who gets alerted on failure.

### 20.3. Data Freshness

For metrics, check target health and sample timestamps. For logs/traces, check ingestion delay, retention, and query result freshness. A renderer loading an image cleanly against stale datasources still yields untrustworthy reports.

## 21. Troubleshooting the Renderer: Isolating the Exact Failure Point

| Symptom | Common cause | Check first |
|---|---|---|
| Render endpoint missing | Feature/plugin/service absent or different version | Capability matrix and plugin logs |
| Render request timeout | Heavy dashboard, renderer resource starvation, bad callback | Renderer logs, Grafana logs, query duration |
| Blank image or login screen | Callback URL, cookie/auth, proxy redirect | Browser reachability from renderer to Grafana |
| Render gets 401/403 | Renderer auth token, dashboard/datasource RBAC | Token config, permissions, audit |
| Render gets 404 | Wrong dashboard UID, route/subpath, or panel ID | Canonical URL and UID |
| Image missing panels | Viewport, collapsed rows, render completion | Layout/state and render logs |
| Broken Vietnamese fonts | Renderer host missing fonts | Rendering image fonts/locale |
| Clipped table | Viewport/PDF layout/scroll | Dimensions and layout |
| Only some panels No data | Datasource mapping, query, permissions | Explore/Query Inspector |
| Dashboard works in browser, fails in renderer | Browser and renderer have different network/auth contexts | Callback, DNS, TLS, proxy |
| Fails only under concurrent jobs | Concurrency/memory/CPU/queue | Resource limits and metrics |
| Alert notification missing image | Contact point/rule/renderer unsupported | Notification capability |
| Cloud report menu missing | Plan/role/feature not entitled | Entitlements, permissions |
| Email never arrives | Mail service, recipient, quota, bounce | Reporting job and delivery logs |
| PDF has wrong time range | Relative time resolved at runtime | Window/timezone/job execution |
| File holds wrong tenant data | Query/datasource/role/scope | Tenant policy and filters |
| Report breaks after upgrade | Plugin/backend/edition behavior changed | Version matrix, release notes, regression |

### 21.1. Proper Investigation Sequence

1. Identify the feature type: image rendering, reporting, print, CSV, or snapshot.
2. Verify the feature is supported and enabled.
3. Check Grafana server and renderer/plugin versions.
4. Open the dashboard in the UI with the same role/time range/variables.
5. Run queries in Explore.
6. Check renderer URL and callback networking.
7. Check logs and CPU/RAM health.
8. Check datasource and tenant permissions.
9. Confirm the final artifact contains valid data.
10. Re-run a smoke test with a small dashboard in the lab.

### 21.2. Start with One Simple Panel

If a full dashboard render fails, test a lightweight panel with a short Prometheus query in the lab. If the simple panel still fails, the cause likely lies in rendering infrastructure. If only the large dashboard fails, prioritize query cost, layout, timeout, and resource budget.

## 22. Monitoring the Renderer and Reporting Pipeline

Image-generation infrastructure is itself a service to operate. A failing job can strip images from reports or alerts even while live Grafana dashboards remain healthy.

### 22.1. Internal SLIs/SLOs for Rendering

Metrics to watch:

- Render success rate;
- Render job latency p50/p95;
- Queue wait;
- Timed-out jobs;
- CPU/memory utilization;
- Chromium crashes;
- Callback HTTP errors;
- PDF generation failures;
- Missed scheduled job executions;
- Email delivery failures;
- Attachment size violations.

Exact metric names vary by renderer service/edition; inspect your live exporter/monitoring setup.

### 22.2. Post-Change Testing

After upgrading Grafana, renderer images, datasource plugins, proxies, or auth:

- Test a single-panel PNG;
- Test a tall dashboard;
- Test Vietnamese fonts;
- Test callbacks across proxies/subpaths;
- Test PDF/scheduled reports if entitled;
- Test a recipient email delivery;
- Test Viewer permissions;
- Compare time ranges/variables;
- Check resource usage/latency.

### 22.3. Controlled Scaling

Do not endlessly increase render workers while metric backends are timing out. Higher renderer concurrency forces Grafana and Prometheus to serve heavy concurrent queries. Budget total query load and schedule deliveries outside peak hours.

## 23. Alternatives When Scheduled Reporting Is Unavailable

When an edition lacks scheduled reporting, alternatives can meet part of the need, provided you name them accurately.

### 23.1. Manual Options

- Share an authorized dashboard URL;
- Use browser Print to PDF;
- Save a PNG screenshot from the UI/browser if permitted;
- Download CSV data;
- Write a summary containing links and redacted screenshots.

Pros: minimal server feature dependencies. Limits: manual effort, inconsistent delivery timing, and human error.

### 23.2. External Automation If Permitted by Policy

You may build a custom report pipeline using approved tools/runners, in which case the team owns:

- Service accounts/RBAC;
- Headless browser runtime or report generator;
- Secret handling;
- Time-range consistency;
- Recipient authorization;
- Email delivery;
- Logging/auditing;
- Resource costs and retries;
- Regression testing after Grafana upgrades;
- File access control and security.

Never represent an external solution as Grafana built-in scheduled reporting.

### 23.3. Never Bypass License Limits

If a plan/edition feature is not entitled, do not attempt to bypass entitlements or call unsupported internal APIs. Choose entitled features, upgrade plans via formal channels, or use an approved independent workflow.

## 24. Dashboard Design Rules for Reporting

Incident response dashboards and PDF-recipient dashboards serve two different purposes.

### 24.1. Prioritize Clear Questions

A strong report may include:

- Availability and SLOs;
- Request rate;
- Error ratio;
- p95/p99 latency;
- Breakdown by region/service;
- Top dependencies;
- Change or incident notes;
- Data sources and time range;
- Link to the dashboard for deep investigation.

Do not include raw log lines or full traces in management PDFs unless they serve an actual decision.

### 24.2. Keep Panel Titles Informative

"Latency" is too vague. "Checkout HTTP server p95 (5-minute window, seconds)" is better because it states service, traffic type, measurement, and unit.

### 24.3. Preserve Information Normally Shown in Tooltips

PDF readers cannot hover. Legends, color mappings, target/SLO thresholds, and important annotations must be directly readable.

### 24.4. Use Bounded Tables

If a Table has many columns/rows:

- Filter scope;
- Show Top N with explanation;
- Do not fold "Other" into non-additive ratios;
- Preserve service/region groupings;
- Set units;
- Put complete datasets into controlled CSV exports if needed.

### 24.5. Avoid Overlapping Report Formats

If a dashboard has weekly reports, emailed PDFs, and snapshots running simultaneously, maintain a single source of truth for queries. Do not maintain three copies of the same metric with diverging formulas.

## 25. Export Method Selection Matrix

| Criterion | Live URL | Manual PNG | Manual PDF | Service-rendered PDF/report | CSV |
|---|---|---|---|---|---|
| Reads fresh data on access | Yes | No | No | No for generated file | No |
| Interactive | Yes | No | No or very limited | No or very limited | External analysis |
| Needs rendering service | No, beyond standard UI | Optional if browser screenshot | Optional if browser print | Depends on backend feature/mechanism | Optional |
| Automated schedule | Not from URL alone | No | No | Yes if capability entitled | Needs separate pipeline |
| Shareable outside Grafana | Authorized users only | Yes if policy permits | Yes if policy permits | Yes if policy permits | Yes if policy permits |
| Preserves time range easily | Via parameters | Must check | Must check | Must configure/test | Must record metadata |
| Easy to inspect query | Via Explore | Needs external URL/metadata | Needs URL/metadata | Needs report metadata | May need original query |
| Risk of static file forwarding | Not as attachment | Yes | Yes | Yes | Yes |

No method is universally "best"; choose based on permissions, interactivity, retention, and entitled capabilities.

## 26. Lab: Generating Images/PDFs and Checking Reporting Capabilities

### 26.1. Entry Prerequisites

- Grafana lab with at least one dashboard querying Prometheus or a compatible datasource;
- A Viewer account and an authorized configuration account if required by the lab;
- Knowledge of Grafana version/edition and renderer mode;
- One Time series panel and one Table panel;
- Non-sensitive lab data;
- Loki/Tempo optional for link testing.

**Never send reports containing production data to external test addresses outside the organization.**

### 26.2. Step A — Collect the Capability Matrix

Fill in fields:

| Item | Result |
|---|---|
| Grafana version/edition | Actual value |
| Cloud plan/license | Per authorized verification |
| Renderer | Plugin/remote/managed/none |
| Reporting UI | Yes/no/no permission |
| PDF generation | Available/BLOCKED/NOT APPLICABLE |
| Scheduled email | Available/BLOCKED/NOT APPLICABLE |
| Dashboard image export | Available/BLOCKED |
| CSV export | Available/BLOCKED |
| Viewer role | Lab role |
| Mail delivery | Yes/no/not tested |

If lacking permissions to view license or settings, record `BLOCKED: insufficient verification permissions`—do not guess.

### 26.3. Step B — Prepare a Simple Dashboard

Create a lab dashboard:

- Name: Checkout Report Lab;
- Scope: environment=lab, service=checkout;
- Time range: 1-hour absolute;
- Panel 1: Request rate or equivalent metric;
- Panel 2: Error ratio/latency if real metric exists;
- Panel 3: Summary metrics Table;
- Record the dashboard UID.

Example PromQL if the metric exists:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

If the metric does not exist, use an available lab metric and record its real name/semantics; do not fabricate data.

### 26.4. Step C — Check Datasource and Freshness

Open Explore with the same query, time range, and role. Confirm:

- Fresh samples exist;
- No query errors;
- Requests/second units are reasonable;
- Service filter is accurate;
- No data is not replaced by fake zero;
- Query duration is reasonable.

### 26.5. Step D — Capture a Panel

Try the UI image export action if available. If absent, take a browser screenshot per policy.

Record:

- Method;
- Grafana version;
- Panel ID/title;
- File type;
- Resolution;
- Time range;
- Service/environment;
- Font/legend quality.

**PASS:** image opens cleanly and shows accurate chart/labels/time range without sensitive information.

### 26.6. Step E — Manual PDF Export

In the lab, use browser Print to PDF if policy allows.

Check:

- Page count;
- Any clipped panels;
- Table displays enough columns;
- Vietnamese fonts;
- Legends;
- Title/service/time range;
- File opens in a PDF viewer.

**PASS:** PDF is readable and data aligns with the dashboard at export time.

### 26.7. Step F — Test Server-Side Renderer If Available

Only when a renderer is deployed/entitled:

1. Pick a lightweight panel.
2. Trigger render via a supported UI/workflow.
3. Verify the image generates cleanly.
4. Compare with browser screenshot.
5. Inspect rendering job logs/metrics if permitted.
6. Test with Viewer role.
7. Test a multi-panel dashboard if safe for load.

If it fails, record logs/symptoms without disabling security controls.

### 26.8. Step G — Scheduled Reporting If Entitled

If reporting capability and permissions exist:

1. Create a lab report;
2. Select dashboard UID and variables;
3. Pick a short schedule/permitted internal recipient;
4. Record timezone and time range;
5. Preview/test-send if supported;
6. Verify file and delivery;
7. Cancel/disable the lab schedule upon completion per policy.

If absent, mark NOT APPLICABLE or BLOCKED. Do not attempt to enable features via out-of-scope mechanisms.

### 26.9. Step H — Controlled Error Testing

In the lab, pick a panel missing a metric or a harmless broken query to observe how the renderer/PDF displays No data and query errors.

Never turn off datasources or break production solely for practice.

### 26.10. Step I — Security Checks

As Viewer:

- Can open the dashboard?
- Can export artifacts only per policy?
- Does the artifact contain other tenants?
- Are any links/tokens/PII exposed?
- Are report recipients restricted?
- Are files stored in the right location?

### 26.11. Step J — Conclusions

Report:

- Passing methods;
- BLOCKED/NOT APPLICABLE methods;
- Grafana edition/plan/version;
- Renderer deployment mode;
- Datasources and queries;
- Time range/variables;
- Exporter/recipient permissions;
- File quality;
- Errors and remediations;
- Post-lab artifact retention/cleanup.

## 27. Case Study: Dashboard Opens Normally Yet Renderer Returns Blank Images

### 27.1. Symptom

The on-call team opens the Checkout dashboard from laptops and sees all panels. However, the reporting system produces blank PNGs or screenshots of the login page. Users wrongly assume the Grafana query broke.

### 27.2. Hypothetical Context

- Grafana runs in container A.
- Remote renderer runs in container B.
- Laptop browsers access Grafana via `https://grafana.example.com`.
- Callback URL was configured as `http://localhost:3000/`.
- The renderer attempts to reach `localhost` inside container B itself.

### 27.3. Hypotheses

- Callback URL unreachable from renderer.
- Reverse proxy redirects to login page.
- Renderer auth token mismatch.
- DNS/TLS/subpath misconfiguration.
- Rendering service lacks fonts/resources.
- Heavy dashboard causes render timeout.
- Datasource permissions differ from browser session.

### 27.4. Remediation Workflow

1. Correlate Grafana logs and renderer logs.
2. Verify renderer service URL from Grafana.
3. Verify callback URL from the renderer's network namespace.
4. Check DNS/TLS/proxy redirects and authentication.
5. Check dashboard/panel UID.
6. Test a lightweight panel.
7. Test datasource queries under effective permissions.
8. Verify generated images contain data and labels.
9. Fix configuration under review; never disable security to bypass errors.
10. Re-run report smoke tests.

### 27.5. Accurate Conclusion

If rendering a lightweight panel still captures the login screen and logs show callback redirects, the root cause likely lies in render authentication/callback routing—**not** in PromQL. Prove it with actual requests/logs before changing config.

## 28. Case Study: PDF Sent with Wrong Data Scope

### 28.1. Symptom

A weekly report for checkout was sent to a broad group. The PDF displayed both production and staging data because `environment=All` was left over from a template dashboard. Recipients assumed the report covered production only.

### 28.2. Causes to Investigate

- Report definition did not pin the `environment` variable;
- Multi-value/All interpolated too broadly;
- Queries lacked an `environment` selector;
- Datasource points to a multi-environment dataset;
- Preview tested only by creator, not the scheduled report job;
- Recipient list broader than intended audience;
- File lacked explicit scope labels.

### 28.3. Remediation

1. Identify recipients and exposed data scope per security procedure.
2. Update the report definition to `environment=prod` if policy requires.
3. Fix queries/variables to prevent accidental `All`.
4. Run preview/test-send to an authorized internal recipient.
5. Add scope explicitly to PDF title and metadata.
6. Verify datasource/tenant permissions, not just UI variables.
7. Update report checklists before re-enabling the schedule.

### 28.4. Lesson

A PDF report escapes dashboard RBAC once delivered. Therefore "right data, right people" matters just as much as "file generated successfully."

## 29. Acceptance Matrix for Images, PDFs, and Reporting

| Test ID | Item | PASS when |
|---|---|---|
| E-01 | Capability | Edition/plan/version/role verified |
| E-02 | Image renderer | Service/plugin/managed mode valid and permitted |
| E-03 | Callback connectivity | Renderer loads Grafana via right host/subpath/auth |
| E-04 | Datasource mapping | Prometheus/Loki/Tempo match env/tenant |
| E-05 | Dashboard identity | Dashboard UID and panel ID accurate |
| E-06 | Time range | Absolute/relative meaningful and reproducible |
| E-07 | Timezone | Timezone stated and applied consistently |
| E-08 | Variables | Service, region, environment do not expand unexpectedly |
| E-09 | Metric semantics | Units, ratios, and quantiles accurate |
| E-10 | Data freshness | Stale samples not presented as current data |
| E-11 | No data/errors | No data/query errors not masked |
| E-12 | PNG quality | Unclipped, fonts/legends readable |
| E-13 | PDF layout | No confusing panel splits/truncation |
| E-14 | Report schedule | Schedule and reporting period accurate |
| E-15 | Email delivery | Test recipient receives valid file |
| E-16 | Recipients | Approved recipients only |
| E-17 | RBAC | Viewer/creator/report owner permissions accurate |
| E-18 | Tenancy | No out-of-scope data leakage |
| E-19 | Secrets/PII | Artifacts and URLs audited |
| E-20 | Renderer load | Timeout/concurrency/resources within budget |
| E-21 | Failure handling | Logs, retries/alerts exist on job failure |
| E-22 | Retention | Files kept/deleted per policy |
| E-23 | Upgrade regression | Re-tested after Grafana/plugin/renderer updates |
| E-24 | Runbook/link | Path back to live dashboard included |
| E-25 | Cleanup | Lab test report schedules removed |

Record PASS, FAIL, BLOCKED, or NOT APPLICABLE along with evidence. A PDF file existing on disk does not prove E-01 through E-25 passed.

## 30. Common Mistakes

| Mistake | Why dangerous | Fix |
|---|---|---|
| Equating image export with scheduled reporting | Having a renderer does not imply having a scheduler | Verify edition/plan |
| Treating browser Print to PDF as built-in PDF reporting | Lacks scheduling/recipient management | Name the workflow accurately |
| Testing only as Admin | Viewer/report roles may fail | Test using target roles |
| Using `localhost` for remote callback | Renderer hits its own container | Use valid service DNS/network routes |
| Disabling TLS/auth so rendering works | Opens vulnerabilities | Fix networking, tokens, certificates |
| Copying tokens into dashboard JSON | Exposes secrets | Use secret management |
| Leaving `All` in sensitive reports | Can expose multiple services/tenants | Pin scope, verify queries |
| Sending PDFs to wide mailing lists | Files leave RBAC | Audit recipients |
| Assuming revoking Grafana access deletes sent PDFs | Files persist externally | Retention/compliance |
| Omitting timezone | Misinterprets reporting period | Explicitly record UTC/local |
| Using relative time for incident replay | Each render shifts window | Select absolute time |
| Not inspecting exported images/PDFs | May be blank, clipped, or missing panels | Visually verify artifacts |
| Missing Vietnamese fonts | Text unreadable | Install fonts on renderer |
| Rendering dashboards with too many panels | Timeouts and resource spikes | Dedicated report scope/layout |
| Sending No data reports as Healthy | Masks telemetry outages | Data freshness/error gates |
| Checking only HTTP 200 on render jobs | Images may have wrong data | Cross-check queries and artifacts |
| Not monitoring mail delivery | Report generated yet never delivered | Test jobs, mail logs, recipients |
| Skipping tests after upgrades | Renderer/plugins may change | Regression test E-01 through E-25 |
| Treating snapshots as live dashboards | Static data and potentially public | Use authorized links for live views |
| Using PNGs instead of CSV for numerical analysis | Loses raw values/precision | Export data with metadata |

## 31. Self-Assessment Exercises

### Exercise A — Format Selection

One team needs to investigate an ongoing incident, while another only needs to review last week's completed SLO. Which team needs a live dashboard URL, and which can use a PDF? State the time and permission constraints.

### Exercise B — Edition and Plan

A self-managed Grafana shows Time series panels yet lacks a Reporting menu. Can you conclude the image renderer is broken? List the minimum factors to check.

### Exercise C — Renderer Networking

Grafana runs in container A, renderer in container B. Callback URL is `localhost:3000`. Why might the renderer fail to load Grafana even though your laptop opens it fine?

### Exercise D — Secrets

Someone proposes appending a bearer token to data links so the renderer skips login. Why is that unsafe? Propose a proper authentication approach.

### Exercise E — Time Windows

A report sends Monday at 09:00 Vietnam time with `Last 7d`. Does it necessarily cover a full Monday–Sunday calendar week? What must be verified?

### Exercise F — Wrong-Scope Image

A "Checkout errors" panel image was generated with `service=All`. Why might viewers draw false conclusions? What metadata must be added?

### Exercise G — Clipped PDF Table

A PDF contains a 30-column Table whose rightmost columns vanish. Name three ways to improve layout or use CSV appropriately.

### Exercise H — Fonts

A PNG shows Vietnamese titles with broken diacritics. Do you inspect fonts on the user's laptop or on the renderer first? Why?

### Exercise I — Alert Image

A contact point receives alert text without an image. List the dependencies to inspect before blaming reporting.

### Exercise J — Sharing Permissions

A PDF is sent to someone outside the team, and later their dashboard permissions are revoked. Does the PDF disappear from their mailbox? What are the security-process implications?

### Exercise K — No Data

A report has three No data panels while the summary banner shows green. Propose an acceptance rule to prevent misleading reports from going out.

### Exercise L — Performance

A 40-panel dashboard uses a 5-second refresh and multiple `All` selectors. Generating reports for 200 recipients at the same hour could cause what issues? How do you reduce load?

### Exercise M — Browser PDF vs. Reporting

Compare browser Print to PDF against edition-entitled PDF reporting across: scheduling, rendering, recipients, auditing, layout, and permissions.

### Exercise N — CSV

A CSV from PromQL shows an error ratio of `0.037` while the panel image displays `3.7%`. Is that necessarily a contradiction? Which formats/units should you verify?

### Exercise O — End-to-End Test

Write a test record containing dashboard UID, service, environment, from/to, Grafana version, renderer mode, file type, Viewer test outcome, and proof of accurate data.

## 32. Final Pre-Share Checklist

- [ ] Selected the right format: URL, image, PDF, scheduled report, CSV, or snapshot.
- [ ] Verified Grafana edition/plan, version, and feature entitlements.
- [ ] Recorded image renderer mode and version if used.
- [ ] Verified callback/network/auth between renderer and Grafana.
- [ ] Did not weaken security configs arbitrarily to make rendering succeed.
- [ ] Checked Grafana datasource UID and tenant scope.
- [ ] Dashboard UID and panel ID are correct.
- [ ] Service, environment, region, and variables are correct.
- [ ] Time range and timezone locked with metadata.
- [ ] Queries return no errors.
- [ ] Metric units and calculations are accurate.
- [ ] Data freshness checked.
- [ ] No data, stale, zero, and query errors distinguished.
- [ ] Artifact does not clip charts, legends, or tables.
- [ ] Vietnamese fonts and special characters are legible.
- [ ] PDF pages/layout are sensible.
- [ ] Report schedule targets the right period.
- [ ] Recipient list approved.
- [ ] Email/test delivery confirmed.
- [ ] Static files protected per data classification.
- [ ] No PII, passwords, API keys, or tokens in files/URLs.
- [ ] Viewer/report creator RBAC verified.
- [ ] No data leaked across tenants or environments.
- [ ] Renderer resources/concurrency within budget.
- [ ] Render/report/mail failure monitoring in place.
- [ ] Retry/escalation path defined when reports fail to send.
- [ ] Retention/cleanup policy established.
- [ ] Dashboard URL/runbook included for follow-up investigation.
- [ ] Re-tested after upgrades or plugin changes.
- [ ] Unavailable features marked BLOCKED/NOT APPLICABLE, never assumed supported.

## 33. Key Takeaways

**Grafana dashboard sharing offers multiple formats, yet support levels are not uniform.** Dashboard URLs preserve interactivity and Grafana permissions; PNG images and PDFs serve as static evidence; CSV retains raw values for analysis; snapshots carry their own sharing and retention policies; scheduled reports work only when edition/plan, version, roles, and supporting services genuinely provide them.

For server-side image rendering, inspect plugin/remote/managed renderer modes, callback networking, authentication, Chromium resources, fonts, and datasource permissions. For PDF/reporting, verify generation method, layout, schedule, recipients, reporting period, and email delivery. Always verify the final artifact shows **accurate data, accurate time, accurate service, and authorized recipients**, distinguish No data from zero, and include the dashboard URL so readers can return to live investigation when granted access.